# Map Suppliers and Ordering Requirements in Java Stream Collectors

**Parent topic:** Basic Collectors. **Applies to:** modern JDKs, including Java 17 and above. The overloads of `Collectors.toMap` and `Collectors.groupingBy` taking a map supplier have existed since Java 8 and remain supported. The complete examples below compile with Java 17+; `record` and `List.of` are merely modern sample-data syntax.

The goal of this lesson is to **choose the right Map type during collection** and express ordering conditions accurately: source element order, key first-seen order, sorted key order, or element order within each group.

## 1. First, Distinguish the Kinds of Ordering

Suppose the data source is a list of transactions with group codes in order `B, A, B, C`.

| Business Requirement | Desired Order | Suitable Structure |
| --- | --- | --- |
| Iterate groups by **first-seen key** | `B, A, C` | `LinkedHashMap` in insertion-order mode |
| Iterate groups **by ascending key** | `A, B, C` | `TreeMap` |
| Iterate enum keys by **enum declaration order** | Per enum constant declaration | `EnumMap` |
| Preserve record order **within each group** | E.g., group B has 20 then 30 | Ordered downstream such as `toList()` |
| Order does not matter | No required order | Default collector or another suitable map |

Different concepts:

- **Stream encounter order**: the logical order in which elements flow through the pipeline. For `List.stream()`, order follows the list; for sources like `HashSet`, you must not assume a deterministic encounter order.
- **Map iteration order**: the order observed from `entrySet()`, `keySet()`, and `forEach(...)`. `LinkedHashMap` preserves key insertion order by default, `TreeMap` sorts by key; `HashMap` promises no order.
- **Order in downstream collection**: `Map<String, List<T>>` has both outer key order and inner `List` element order. `mapFactory` only controls the outer map.
- **Order when exporting to JSON/UI**: once data leaves Java, verify the serializer and consumer; Java Map iteration order does not automatically guarantee display order across all platforms.

**Key takeaway:** `LinkedHashMap` does not sort keys; it remembers the order keys were inserted into the map. If the source lacks a deterministic order, using `LinkedHashMap` does not invent a reproducible business order.

## 2. What Is a Map Supplier?

A `Supplier<M>` is a zero-argument function that creates a new `M` instance. In a Collector, `mapFactory` (often called a *map supplier*) selects the map implementation **that the collector uses to accumulate results**.

### 2.1. `Collectors.toMap` with a Map Supplier

General form:

```java
Collectors.toMap(
        keyMapper,       // Converts an element T to key K
        valueMapper,     // Converts an element T to value U
        mergeFunction,   // Handles multiple elements yielding the same key
        mapFactory       // Creates a new, empty Map<K, U>
)
```

Typical example:

```java
Collectors.toMap(
        Sale::category,
        Sale::amount,
        Integer::sum,
        LinkedHashMap::new
)
```

`LinkedHashMap::new` corresponds to a supplier creating `new LinkedHashMap<>()`. When the key already exists, `Integer::sum` adds the values; if you use `toMap(keyMapper, valueMapper)` without a merge function and encounter a duplicate key, collection throws `IllegalStateException`. **There is no three-argument overload `(keyMapper, valueMapper, mapFactory)`**; to pass a map supplier to `toMap`, all four arguments are required.

### 2.2. `Collectors.groupingBy` with a Map Supplier

General form:

```java
Collectors.groupingBy(
        classifier,      // T -> group key K
        mapFactory,      // Supplier<M extends Map<K,D>>
        downstream       // Collector producing value D for each group
)
```

Example:

```java
Collectors.groupingBy(
        Sale::category,
        LinkedHashMap::new,
        Collectors.counting()
)
```

`mapFactory` selects the map **holding the group keys**; `downstream` decides what each key maps to (list, sum, count, set...). The `groupingBy(classifier)` and `groupingBy(classifier, downstream)` overloads do not allow controlling the map implementation via a supplier.

### 2.3. The Supplier Contract

- **Each invocation must return a new, empty map capable of adding/merging entries.** The collector may call the supplier multiple times, especially when collecting from a parallel stream.
- **Do not return a shared instance**, such as `() -> sharedMap`: the container is used to accumulate and combine results; reusing one instance breaks semantics and risks data races or mixed results.
- **Do not return an unmodifiable map** such as `Map.of()` or `Collections.emptyMap()`. The collector needs to update entries during computation.
- A supplier does not magically make a map thread-safe; `LinkedHashMap` and `TreeMap` remain ordinary non-synchronized maps.

## 3. Complete Example: First-Seen Key Order and Sorted Key Order

Create file **`MapSupplierDemo.java`**:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class MapSupplierDemo {
    record Sale(String category, int amount) {}

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("B", 20),
                new Sale("A", 10),
                new Sale("B", 30),
                new Sale("C", 40)
        );

        LinkedHashMap<String, Integer> firstSeen = sales.stream()
                .collect(Collectors.toMap(
                        Sale::category,
                        Sale::amount,
                        Integer::sum,
                        LinkedHashMap::new
                ));
        System.out.println("First seen: " + firstSeen);

        TreeMap<String, Integer> sortedKeys = sales.stream()
                .collect(Collectors.toMap(
                        Sale::category,
                        Sale::amount,
                        Integer::sum,
                        TreeMap::new
                ));
        System.out.println("Sorted keys: " + sortedKeys);

        LinkedHashMap<String, List<Integer>> grouped = sales.stream()
                .collect(Collectors.groupingBy(
                        Sale::category,
                        LinkedHashMap::new,
                        Collectors.mapping(Sale::amount, Collectors.toList())
                ));
        System.out.println("Groups: " + grouped);

        LinkedHashMap<String, Long> counts = sales.stream()
                .collect(Collectors.groupingBy(
                        Sale::category,
                        LinkedHashMap::new,
                        Collectors.counting()
                ));
        System.out.println("Counts: " + counts);
    }
}
```

Run:

```bash
javac --release 17 MapSupplierDemo.java
java MapSupplierDemo
```

**Exact stdout:**

```text
First seen: {B=50, A=10, C=40}
Sorted keys: {A=10, B=50, C=40}
Groups: {B=[20, 30], A=[10], C=[40]}
Counts: {B=2, A=1, C=1}
```

Interpretation:

1. `List` supplies encounter order `B → A → B → C`; `LinkedHashMap` inserts `B`, `A`, then `C` in first-seen order. The second occurrence of `B` raises `B`'s value from 20 to 50 without **moving key B to the end**.
2. `TreeMap` receives the same entries yet iterates keys in natural order `A, B, C`. It ignores that `B` appeared first.
3. `grouped` preserves **group key** order by first occurrence and **value order within each group** from the source: `B=[20, 30]`.
4. `counting()` is a downstream collector returning `Long`, so the result type is `LinkedHashMap<String, Long>`. The supplier does not control the count value type.

`toMap` has no default supplier guaranteeing map type or iteration order. When order matters, declare the supplier explicitly; when order is not required, you can choose a simpler overload.

## 4. Quick Reference: `LinkedHashMap`, `TreeMap`, `EnumMap`

| Map Type | Iteration Order | Complexity / Notes | When to Use |
| --- | --- | --- | --- |
| `LinkedHashMap` | Insertion order with default constructor | Average lookup/insert near `O(1)`; extra memory for links | Keep first-seen key order |
| `TreeMap` | Natural ordering or `Comparator` | Basic map operations `O(log n)` | Keys need explicit ascending/descending order |
| `EnumMap` | Enum constant declaration order | Only for enum keys; efficient for fixed finite keys | Reports by fixed priority/status levels |
| `HashMap` | No guaranteed order | Suitable when order is unneeded | General-purpose collection |

### 4.1. `LinkedHashMap`: Insertion Order vs. Access Order

`LinkedHashMap::new` creates a map ordered by **key insertion order**. Updating the value of an existing key via `put`/`merge` does not reposition the key. A different constructor taking `accessOrder=true` orders by access order, where accesses/updates can move entries; that is not the right choice when your goal is preserving initial insertion order.

### 4.2. `TreeMap`: The Comparator Defines Key Uniqueness

`TreeMap::new` requires keys to have natural ordering. For custom key types or custom order, pass a comparator when constructing the map:

```java
Collectors.toMap(
        item -> item,
        String::length,
        Integer::sum,
        () -> new TreeMap<>(String.CASE_INSENSITIVE_ORDER)
)
```

This is a **collector expression snippet** used inside `stream.collect(...)` on a `String` stream, not a complete program. With a case-insensitive comparator, `"java"` and `"JAVA"` compare as 0 and are treated by `TreeMap` as one logical key. Therefore, choose a comparator reflecting your true definition of unique keys; a comparator inconsistent with `equals` can make map behavior diverge from ordinary equality expectations.

### 4.3. `EnumMap`: By Enum Declaration, Not Appearance Order

Create file **`EnumMapDemo.java`**:

```java
import java.util.EnumMap;
import java.util.List;
import java.util.stream.Collectors;

public class EnumMapDemo {
    enum Priority { LOW, MEDIUM, HIGH }
    record Job(Priority priority, String title) {}

    public static void main(String[] args) {
        List<Job> jobs = List.of(
                new Job(Priority.HIGH, "Backup"),
                new Job(Priority.LOW, "Cleanup"),
                new Job(Priority.HIGH, "Deploy")
        );

        EnumMap<Priority, Long> counts = jobs.stream()
                .collect(Collectors.groupingBy(
                        Job::priority,
                        () -> new EnumMap<>(Priority.class),
                        Collectors.counting()
                ));
        System.out.println(counts);
    }
}
```

Run `javac --release 17 EnumMapDemo.java`, then `java EnumMapDemo`:

```text
{LOW=1, HIGH=2}
```

Even though the input encountered `HIGH` first, the map iterates `LOW` before `HIGH` per the enum declaration. `MEDIUM` is absent because no elements fell into that group. `EnumMap` forbids `null` keys, and the supplier must specify the enum class when constructing an empty map.

## 5. Handling Duplicate Keys While Preserving Key Position

These are two **independent** questions:

- Which value wins when multiple elements share a key?
- Where does that key sit when iterating the map?

With four-argument `toMap`, `mergeFunction` handles the first question; `mapFactory` decides the second. Policies can be:

```java
(existing, incoming) -> existing  // Keep existing value
(existing, incoming) -> incoming  // Take newer value
Integer::sum                      // Sum values
```

These expressions illustrate `BinaryOperator<U>`. For a **sequential stream with encounter order**, "existing" and "newer" match element processing order. For parallel reduction, the merge function must be associative and must not rely on shared state; never infer logical order from thread completion timing.

Create file **`DuplicateKeyDemo.java`**:

```java
import java.util.LinkedHashMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class DuplicateKeyDemo {
    public static void main(String[] args) {
        LinkedHashMap<String, String> latest =
                Stream.of("A=old", "B=x", "A=new")
                        .collect(Collectors.toMap(
                                item -> item.substring(0, 1),
                                item -> item.substring(2),
                                (existing, incoming) -> incoming,
                                LinkedHashMap::new
                        ));
        System.out.println(latest);
    }
}
```

Run `javac --release 17 DuplicateKeyDemo.java` and `java DuplicateKeyDemo`:

```text
{A=new, B=x}
```

`A` stays ahead of `B` because it was inserted first; its value updates from `old` to `new` according to the merge policy. Calling `Collectors.toMap(k, v)` on two `A` elements would throw `IllegalStateException` due to the duplicate key. Do not treat `LinkedHashMap` as an "automatic fix" for duplicate keys.

## 6. `groupingBy`: Outer Map Order and Downstream Structure

Choosing `LinkedHashMap::new` in `groupingBy` preserves group key order by insertion order, yet **does not directly control the list/set inside each group**.

Practical cases:

- **Duplicates possible and all must be kept:** `Collectors.toList()` or `toCollection(ArrayList::new)`. With a sequential ordered source, each list reflects source element order for that group.
- **Want unique elements per group while preserving order:** `Collectors.toCollection(LinkedHashSet::new)` combined with `mapping(...)` when needed.
- **Only need counts:** `Collectors.counting()`.
- **Only need sums:** `Collectors.summingInt(...)`.
- **Need map keys in sorted order:** change the outer map supplier to `TreeMap::new`.
- **Need elements inside each group sorted:** sort the source with an appropriate comparator before collecting, or transform each group after collecting; use `TreeSet` if business rules allow deduplicating by the comparator.

Illustrative **snippet inside `MapSupplierDemo.main`**, using the `sales` variable from section 3:

```java
var uniqueAmounts = sales.stream()
        .collect(Collectors.groupingBy(
                Sale::category,
                LinkedHashMap::new,
                Collectors.mapping(
                        Sale::amount,
                        Collectors.toCollection(java.util.LinkedHashSet::new)
                )
        ));
```

The result has group keys in an insertion-ordered `LinkedHashMap`, while each group holds a `LinkedHashSet` preserving first-seen values and deduplicating by equality. Do not replace a list with a set if all records must be retained.

**Note:** `groupingBy(classifier, toList())` specifies a list downstream but **does not specify a mapFactory**. That the map happens to print in a particular order on your machine is not an API guarantee of key iteration order.

## 7. Source Data and Order-Preservation Requirements

### 7.1. The Source Must Have a Clear Encounter Order

With `List`, `stream()` traverses in the list's encounter order. With an unordered source (such as `HashSet`), `LinkedHashMap` still records **insertion order**, yet that order may not match expectations and is unstable. Calling `unordered()` also allows the pipeline to ignore encounter-order constraints.

If business logic wants keys sorted alphabetically by name: use `TreeMap`. If business logic wants keys in "user-selected order": record that order in the source (such as a list) and then collect into a `LinkedHashMap`.

### 7.2. `sorted()` and `TreeMap` Are Different

- `stream.sorted(comparator)` sorts **elements** before collection; it can change both element order inside group lists and the order in which keys are encountered.
- `TreeMap` sorts **keys in the map**; it does not alter the positions of objects inside downstream lists.
- A `LinkedHashMap` fed from a `sorted(...)` stream preserves the order of **keys inserted after sorting**, not element order before sorting.

If you only need sorted keys, `TreeMap` expresses intent more directly than sorting the entire source dataset merely to change key order.

### 7.3. Parallel Streams and Determinism

`toMap`/`groupingBy` with an ordinary mapFactory are not concurrent collectors: the runtime may create multiple temporary maps and invoke the combiner to merge them. `LinkedHashMap::new` does not mean "thread-safe map" and does not turn `collect` into concurrent inserts by multiple threads into a single shared instance.

`groupingByConcurrent` and `toConcurrentMap` are **unordered** collectors; they are unsuitable when key order and downstream element feed order are mandatory. For ordered data, standard collectors may incur extra coordination/merging overhead in parallel. If performance matters, benchmark before choosing parallel.

Do not use `parallelStream().forEach(sharedLinkedHashMap::put)` to build an ordered map: `forEach` in parallel makes no ordering guarantees and ordinary maps are unsafe for concurrent mutation. Also do not use task completion timing to infer encounter order.

## 8. When You Need an Unmodifiable Result That Still Preserves Iteration Order

`Collectors.toUnmodifiableMap(...)` (Java 10+), `Map.of(...)`, and `Map.copyOf(...)` do not guarantee iteration order. `Map.copyOf(linkedHashMap)` copies entries into an unmodifiable map, **not a map guaranteed to keep insertion order**.

If you need an independent snapshot that forbids modification through the returned reference while still iterating keys in insertion order in Java 17+, you can use:

```java
Map<String, Integer> orderedReadOnly =
        java.util.Collections.unmodifiableMap(
                new java.util.LinkedHashMap<>(firstSeen)
        );
```

This is a **snippet inside `MapSupplierDemo.main`**, using `firstSeen` from section 3; import `java.util.Map` or use the fully qualified type name. `new LinkedHashMap<>(firstSeen)` captures an ordered copy; `unmodifiableMap` creates a read-only view through the result variable. If you skip the copy step and call `unmodifiableMap(firstSeen)`, changes made via the original mutable reference can still show through. If values are mutable lists/objects, the wrapper **does not make values deeply immutable**.

## 9. Common Mistakes

1. **Relying on default `HashMap`:** `toMap(keyMapper, valueMapper)` and `groupingBy(classifier)` promise neither Map class nor iteration order; supply a factory when order is a requirement.
2. **Confusing "insertion order" with "sorted order":** `LinkedHashMap` follows insertion; `TreeMap` follows a comparator. Updating a value does not move the key's position in a default `LinkedHashMap`.
3. **Forgetting `mergeFunction` on duplicate keys:** `toMap(k, v)` throws `IllegalStateException`; write an explicit keep/sum/merge policy.
4. **Putting the supplier in the wrong position:** four arguments for `toMap`, three arguments for `groupingBy` when providing a `mapFactory`.
5. **Reusing an existing map in the supplier:** can violate the fresh empty container requirement and cause races in parallel.
6. **Using an unmodifiable map to collect:** `Map.of()`/`emptyMap()` reject inserting keys.
7. **Getting key order right but group contents wrong:** the supplier controls the outer map; the downstream collector and encounter order control values inside each group.
8. **Unordered input while demanding stable output:** establish/sort source order first or use a sorted map.
9. **Ignoring `TreeMap` key comparison rules:** a comparator treating `compare(a,b)==0` considers keys duplicates in the map; choose a comparator consistent with business rules.
10. **Assuming `null` is always accepted:** `groupingBy` rejects a classifier returning `null`; `toMap` can throw `NullPointerException` if a mapped value is `null` due to merge mechanics, and `TreeMap`/`EnumMap` have their own restrictions. Sanitize input data.
11. **Assuming an ordered map keeps its order across `Map.copyOf` or JSON serialization:** check the contract of the method and receiving system.
12. **Thinking a map supplier makes a parallel collector concurrent:** the chosen map implementation and collector characteristics are two separate things.

## 10. Checklist for Choosing an Ordered Collector

Before writing a map-collecting pipeline, determine:

1. **Which key, which value?** Choose `toMap` when each key gets one combined value, or `groupingBy` when a downstream collector must process each group.
2. **Which order is wanted?** First-seen → `LinkedHashMap`; sorted keys → `TreeMap`; enum declaration → `EnumMap`.
3. **Does the source guarantee encounter order?** If not, do not rely on insertion order to manufacture a business order.
4. **Can keys repeat?** With `toMap`, define the merge policy upfront.
5. **Do elements within each group need ordering or uniqueness?** Choose the right downstream list/set.
6. **Does the result need to be read-only?** If so, preserve order via a `LinkedHashMap` copy and an appropriate wrapper rather than assuming `Map.copyOf` preserves order.
7. **Will it run in parallel?** Check associativity of the merger, collector characteristics, and overhead; never share a mutable map manually across threads.

## 11. Practice Exercises

1. Given a list with keys `C, A, C, B`, in what order will `Collectors.toMap(..., Integer::sum, LinkedHashMap::new)` print keys? When `C` is added a second time, does key `C` change position?
2. To get an outer map in **ascending key order** while each group still keeps records in source order, which supplier and downstream should you pass to `groupingBy`?
3. Why does `Collectors.groupingBy(type, LinkedHashMap::new, counting())` not take a merge function like `toMap`?
4. How are two strings that differ by `equals` yet compare equal under a `TreeMap` comparator handled during collection?
5. If you need an unmodifiable map that preserves insertion order, why is `Map.copyOf` not sufficient?

**Suggested answers:** (1) `C, A, B`; `C`'s position does not change in an insertion-order map. (2) `TreeMap::new` and `toList()`. (3) `groupingBy` accumulates each group automatically via its downstream collector. (4) `TreeMap` treats them as the same key per the comparator, so an appropriate merge policy is needed. (5) The `Map.copyOf` API does not guarantee iteration order.

**Takeaway:** `mapFactory` selects **the Map implementation and iteration semantics**; resulting order also depends on **source encounter order**, **`mergeFunction`**, and **downstream collector**. Be clear on which kind of ordering must be preserved before picking a supplier.

## Official API References

- `Collectors.toMap`, `Collectors.groupingBy`, `Collectors.groupingByConcurrent`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html
- `LinkedHashMap` (insertion order/access order): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html
- `TreeMap` and comparator: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html
- `EnumMap` and enum declaration order: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html
- `Map`, `Map.copyOf`, and iteration order: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html
