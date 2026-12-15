# Iteration Order of Resulting `Map`s When Using Collectors in Java 10+

*Parent topic: Map Collectors. This lesson explains the iteration order of keys, values, and entries after using `Collectors.toMap`, `groupingBy`, and Map-creating Collectors, along with how to choose an implementation matching your application contract. Complete examples use Java 17 or later; the API rules continue to apply in modern Java.*

## 1. Objectives and Core Principles

After this lesson, you will be able to:

1. Distinguish **Stream source encounter order** from **resulting Map iteration order**.
2. Explain why `stream.collect(Collectors.toMap(...))` or `groupingBy(...)` **does not automatically preserve source element order**.
3. Choose `LinkedHashMap` to iterate in key insertion order, or `TreeMap` to iterate in sorted key order.
4. Use the overloads `toMap(keyMapper, valueMapper, mergeFunction, mapFactory)` and `groupingBy(classifier, mapFactory, downstream)`.
5. Understand duplicate keys, `merge` functions, and how first occurrence affects key order in an insertion-order Map.
6. Recognize Collectors that do not guarantee Map order, including `toUnmodifiableMap`, `groupingByConcurrent`, and `partitioningBy`.
7. Preserve ordering when exporting JSON, reports, logs, UI data, or APIs, while avoiding reliance on unguaranteed order.
8. Write deterministic tests that do not depend on an accidental order observed on a development machine.

**Key takeaway:** An ordered Stream **does not mean** a Map created by a Collector has the same iteration order as the Stream. Map iteration order depends on **the contract of the returned Map implementation**, not just upstream processing. When order is a real requirement, **select an appropriate Map at `collect` time** or **sort explicitly at output time**.

## 2. Two Different Concepts of "Order"

### 2.1. Stream encounter order

A source such as `List.of("B", "A", "C")` has a defined iteration order. `list.stream()` creates a Stream with encounter order `B, A, C`. Some operations preserve that order; `sorted()` actively establishes a new order; `unordered()` allows dropping the encounter-order constraint.

```java
// Illustrative snippet inside a method:
var keys = java.util.List.of("B", "A", "C");
var orderedStream = keys.stream(); // Encounter order: B, A, C
```

Stream order describes the **logical sequence of elements in the pipeline**, not a Map that has already been constructed.

### 2.2. Map iteration order

A Map has three views:

- `map.keySet()`: the set of keys.
- `map.values()`: the collection of values corresponding to the mappings.
- `map.entrySet()`: the set of key–value pairs.

When iterating these views with `for-each` or an iterator, order follows **the Map implementation's contract**. Three familiar examples:

| Map Implementation | Guaranteed Iteration Order | Purpose |
| --- | --- | --- |
| `HashMap` | **No guaranteed order** | Fits lookups when order is not required |
| `LinkedHashMap` (default) | **Key insertion order** | Fits displaying keys by first appearance |
| `TreeMap` | **Key order** by natural ordering or Comparator | Fits reports / key-sorted output |

`Map<K,V>` is an interface; merely because a variable is declared as `Map<String,Integer>`, you **cannot infer** it has insertion order or ascending order. Check the concrete implementation or factory contract.

**Do not treat a single `Map.toString()` printout as proof.** `HashMap` may happen to print the same order across multiple runs, yet the API makes no such promise. Order can change with key count, Java version, hash structure, or how the Map was built.

## 3. Do Default Collectors Guarantee Order?

The two simple overloads:

```java
Collectors.toMap(keyMapper, valueMapper)

Collectors.groupingBy(classifier)
```

are very common factories. Their contract **does not guarantee the concrete Map type, iteration order, mutability, serializability, or thread-safety of the resulting Map**. Do not assume that because your current JDK implementation usually returns a `HashMap`, you can write code depending on that exact class or a particular hash order.

Example:

```java
// Illustrative snippet, assuming sales is List<Sale>:
var amountsByRegion = sales.stream()
        .collect(java.util.stream.Collectors.toMap(
                Sale::region,
                Sale::cents));
```

`amountsByRegion` is a Map from region keys to corresponding amounts (assuming no duplicate keys). However, the order of `amountsByRegion.keySet()` is not guaranteed by this overload. Ordering in `sales` is **not sufficient** to determine the Map's order.

### 3.1. Quick Table of Map Collectors

| Collector | Automatically Guarantees Map Iteration Order? | Notes |
| --- | --- | --- |
| `toMap(keyMapper, valueMapper)` | No | Duplicate keys throw `IllegalStateException` |
| `toMap(keyMapper, valueMapper, mergeFunction)` | No | Handles duplicate keys, does not pick Map type |
| `toMap(..., mapFactory)` | Follows the Map created by factory | Use `LinkedHashMap::new` or `TreeMap::new` |
| `groupingBy(classifier)` | No | Default group Map makes no order guarantee |
| `groupingBy(classifier, downstream)` | No | Downstream does not alter Map key order contract |
| `groupingBy(classifier, mapFactory, downstream)` | Follows the Map created by factory | Can explicitly control group Map order |
| `partitioningBy(predicate)` | Does not guarantee order of the two keys | Access via `get(true)`/`get(false)` |
| `toUnmodifiableMap(...)` | No order guarantee | Unmodifiable, but not an insertion-order Map |
| `toConcurrentMap(...)` | No encounter-order guarantee | Concurrent/unordered collector |
| `groupingByConcurrent(...)` | No encounter-order guarantee | Concurrent/unordered collector |

**Unmodifiability** and **iteration order** are independent properties. An unmodifiable Map can still lack a key order guarantee; a mutable Map like `LinkedHashMap` can guarantee insertion order.

## 4. Choosing `LinkedHashMap` in `Collectors.toMap`

Overload allowing you to specify the implementation:

```java
public static <T,K,U,M extends Map<K,U>>
Collector<T,?,M> toMap(
        Function<? super T,? extends K> keyMapper,
        Function<? super T,? extends U> valueMapper,
        BinaryOperator<U> mergeFunction,
        Supplier<M> mapFactory)
```

This is an **abbreviated API signature for presentation**, not a standalone Java program. The `mapFactory` parameter creates the Map used to accumulate results. If you want to iterate in order of each key's first appearance in a sequential Stream with a clear encounter order, use `LinkedHashMap::new`.

```java
var ordered = sales.stream().collect(
        java.util.stream.Collectors.toMap(
                Sale::region,
                Sale::cents,
                (first, second) -> second,
                java.util.LinkedHashMap::new));
```

Meaning:

- `Sale::region` produces the key.
- `Sale::cents` produces the value.
- `(first, second) -> second` chooses the later value on duplicate keys; this is an **example policy**, not the Collector's default.
- `LinkedHashMap::new` creates a Map with key insertion order.
- When a key has appeared earlier, updating its value in a standard insertion-order `LinkedHashMap` **does not move the key to the end**.

Do not mistake `mapFactory` for a sorting function: `LinkedHashMap` **does not sort**. It preserves insertion order, so you must know the order in which the source feeds keys.

## 5. Choosing `TreeMap` When Sorted Key Order Is Needed

If the requirement is always to output keys in sorted order regardless of source appearance order, choose `TreeMap::new` (or supply an appropriate Comparator):

```java
var bySortedKey = sales.stream().collect(
        java.util.stream.Collectors.toMap(
                Sale::region,
                Sale::cents,
                (first, second) -> second,
                java.util.TreeMap::new));
```

For `String` keys, `TreeMap` uses natural ordering by default. `B`, `A`, `C` from the source will iterate as `A`, `B`, `C`. `TreeMap` is not a Map that "preserves input order"; it has **key order determined by Comparator / natural ordering**.

Notes:

1. Keys must be comparable via natural ordering, or the Map must have an explicit Comparator; do not pass `TreeMap::new` for non-comparable key types.
2. The Comparator defines **key equivalence** in a sorted map: if `compare(a,b)==0`, `TreeMap` treats them as the same key under Map rules. Avoid Comparators inconsistent with `equals` if that would surprise business logic.
3. Iterating in key order is **different** from sorting by value. If you need to sort by amount or multiple fields, extract an entry list and sort it with an entry Comparator.

## 6. Complete Program: Comparing Source-Ordered Map and Key-Sorted Map

Create the file **`MapOrderDemo.java`**:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class MapOrderDemo {
    record Sale(String region, int cents) {}

    public static void main(String[] args) {
        var sales = List.of(
                new Sale("South", 10),
                new Sale("North", 20),
                new Sale("East", 30));

        var inputOrdered = sales.stream().collect(
                Collectors.toMap(
                        Sale::region,
                        Sale::cents,
                        (first, second) -> second,
                        LinkedHashMap::new));

        var byKey = sales.stream().collect(
                Collectors.toMap(
                        Sale::region,
                        Sale::cents,
                        (first, second) -> second,
                        TreeMap::new));

        var unspecified = sales.stream().collect(
                Collectors.toMap(Sale::region, Sale::cents));

        System.out.println("input-keys="
                + new ArrayList<>(inputOrdered.keySet()));
        System.out.println("input-values="
                + new ArrayList<>(inputOrdered.values()));
        System.out.println("sorted-keys="
                + new ArrayList<>(byKey.keySet()));
        System.out.println("default-size=" + unspecified.size());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 MapOrderDemo.java
java MapOrderDemo
```

Stdout:

```text
input-keys=[South, North, East]
input-values=[10, 20, 30]
sorted-keys=[East, North, South]
default-size=3
```

**Why not print `unspecified.keySet()` as expected output?** Its order is not guaranteed by the Collector, so a test asserting fixed output order would be misleading. We only verify mapping count via `size()` for the default Collector form.

From the program:

- `sales` is a List ordered `South, North, East`.
- `inputOrdered` uses `LinkedHashMap`, so `keySet`/`values`/`entrySet` iterate in insertion order.
- `byKey` uses `TreeMap`, so `keySet` iterates in sorted key order `East, North, South`.
- `unspecified` has the right mappings, yet makes no order promise from the short `toMap` overload.
- `var` only infers the result type; it neither creates nor guarantees order. With a factory, the variable's concrete type can be inferred as `LinkedHashMap<...>` or `TreeMap<...>` per the generic signature.

## 7. Duplicate Keys, Merge Functions, and Insertion Order

Real-world sources often have multiple elements producing the same key. The `toMap(keyMapper, valueMapper)` overload **throws `IllegalStateException` on duplicate keys**; it does not automatically keep the first or last element.

To handle duplicates, a `mergeFunction` is required. If key insertion order is also needed, use the four-argument overload:

```java
var totals = sales.stream().collect(
        java.util.stream.Collectors.toMap(
                Sale::region,
                Sale::cents,
                Integer::sum,
                java.util.LinkedHashMap::new));
```

`Integer::sum` sums values sharing a key, regardless of how many times the element repeats. In an insertion-order `LinkedHashMap`, the key retains the position of its **first appearance**, even when its value is updated later.

Create the file **`MergeOrderDemo.java`**:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.stream.Collectors;

public class MergeOrderDemo {
    record Sale(String region, int cents) {}

    public static void main(String[] args) {
        var sales = List.of(
                new Sale("South", 10),
                new Sale("North", 20),
                new Sale("South", 5),
                new Sale("East", 7));

        var totals = sales.stream().collect(
                Collectors.toMap(
                        Sale::region,
                        Sale::cents,
                        Integer::sum,
                        LinkedHashMap::new));

        System.out.println("keys="
                + new ArrayList<>(totals.keySet()));
        System.out.println("totals="
                + new ArrayList<>(totals.values()));
        System.out.println("south=" + totals.get("South"));
    }
}
```

Run:

```bash
javac --release 17 MergeOrderDemo.java
java MergeOrderDemo
```

Stdout:

```text
keys=[South, North, East]
totals=[15, 20, 7]
south=15
```

The second `South` element only updates the value of key `South` from 10 to 15; the key **does not move to the end**, so the order remains `South, North, East`.

### 7.1. Key order and value merge rules are two separate decisions

For repeated keys, you might want:

- Sum totals: `Integer::sum`.
- Keep first value: `(first, later) -> first`.
- Keep last value: `(first, later) -> later`.
- Fail on duplicates: omit `mergeFunction` in the short overload, or validate explicitly.

**Do not use a merge function with side effects** (mutating external variables, updating shared Lists, incrementing unsynchronized counters). In parallel streams, the collector can merge partitions in multiple steps; the merge function must satisfy associativity under the reduction contract. Order-sensitive aggregations cannot simply be switched to parallel/unordered while expecting sequential output.

### 7.2. Warning on access-order `LinkedHashMap`

`new LinkedHashMap<>()` uses **insertion-order** by default. However, the constructor `LinkedHashMap(initialCapacity, loadFactor, true)` creates an **access-order** Map: even reading `get(key)` can move the accessed mapping to the end of iteration order.

Therefore, do not assume every `LinkedHashMap` is insertion-ordered if the factory or constructor is changed. With `LinkedHashMap::new` above, the default constructor is used, so insertion order remains stable when no special reordering operations are present.

## 8. `groupingBy`: Group Key Order Is Not Automatically Guaranteed

`Collectors.groupingBy(classifier)` classifies elements into a Map from group keys to Lists of elements, yet **does not guarantee Map key order**. If you call:

```java
var byCity = people.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Person::city));
```

the Map mappings are correct, while `byCity.keySet()` order is not guaranteed. Even if `Person` objects in the source List appear as `HN, SG, HN, DN`, you cannot expect the output group order to be `HN, SG, DN`.

To preserve the order of **first appearance of each group**, use the overload accepting `mapFactory`:

```java
var grouped = people.stream().collect(
        java.util.stream.Collectors.groupingBy(
                Person::city,
                java.util.LinkedHashMap::new,
                java.util.stream.Collectors.mapping(
                        Person::name,
                        java.util.stream.Collectors.toList())));
```

General signature:

```java
public static <T,K,D,A,M extends Map<K,D>>
Collector<T,?,M> groupingBy(
        Function<? super T,? extends K> classifier,
        Supplier<M> mapFactory,
        Collector<? super T,A,D> downstream)
```

`mapFactory` controls the Map type holding the **groups**. `downstream` determines the contents of each group (List of names, Set, sum, count...). The two are **not the same**: changing downstream from `toList()` to `toSet()` does not automatically turn the Map into a `LinkedHashMap` or sort the group keys.

## 9. Complete Program: Grouping in First-Seen Order

Create **`GroupingOrderDemo.java`**:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.stream.Collectors;

public class GroupingOrderDemo {
    record Person(String name, String city) {}

    public static void main(String[] args) {
        var people = List.of(
                new Person("An", "HN"),
                new Person("Binh", "SG"),
                new Person("Chi", "HN"),
                new Person("Dung", "DN"));

        var grouped = people.stream().collect(
                Collectors.groupingBy(
                        Person::city,
                        LinkedHashMap::new,
                        Collectors.mapping(
                                Person::name,
                                Collectors.toList())));

        System.out.println("group-keys="
                + new ArrayList<>(grouped.keySet()));
        System.out.println("HN=" + grouped.get("HN"));
        System.out.println("SG=" + grouped.get("SG"));
        System.out.println("DN=" + grouped.get("DN"));
    }
}
```

Run:

```bash
javac --release 17 GroupingOrderDemo.java
java GroupingOrderDemo
```

Stdout:

```text
group-keys=[HN, SG, DN]
HN=[An, Chi]
SG=[Binh]
DN=[Dung]
```

Reading the result at two levels:

1. **Map level:** group `HN` appears first, then `SG`, then `DN`. `LinkedHashMap::new` preserves group insertion order in a sequential pipeline with encounter order.
2. **List level inside each group:** `Collectors.mapping(Person::name, Collectors.toList())` stores the names belonging to the group. With a sequential ordered List source, `HN` has `[An, Chi]` in encounter order.

If you need group keys in alphabetical order, swap `LinkedHashMap::new` for `TreeMap::new`. Then group order is `DN, HN, SG` (under String natural ordering), rather than first-seen order. Element order *inside* each group is a separate decision depending on the downstream Collector and input order.

### 9.1. Grouping with a sorted Map

```java
// Illustrative snippet inside a method:
var sortedGroups = people.stream().collect(
        Collectors.groupingBy(
                Person::city,
                java.util.TreeMap::new,
                Collectors.mapping(
                        Person::name,
                        Collectors.toList())));
```

`sortedGroups.keySet()` iterates in natural ordering of group keys. If city names need a custom order such as `SG` before `HN`, provide an explicit Comparator/ordering logic rather than expecting `TreeMap` to infer business priority.

## 10. What Order Do `keySet`, `values`, and `entrySet` Share?

For an insertion-order `LinkedHashMap` with three mappings:

```text
South -> 15
North -> 20
East  -> 7
```

all three views iterate consistently following the Map's mapping order:

- `keySet()`: `South, North, East`.
- `values()`: `15, 20, 7` corresponding to the keys above.
- `entrySet()`: `South=15, North=20, East=7`.

With `TreeMap`, all three views follow **sorted key order**. With Maps that do not guarantee order, do not infer view order from the names `values` or `entrySet`.

To print mappings explicitly:

```java
for (var entry : totals.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

When `totals` is the insertion-order `LinkedHashMap` from `MergeOrderDemo`, this loop's output has the key order described above. If the same code receives an arbitrary `Map` from another API, do not assume that order is fixed.

**Note on views:** `keySet()`, `values()`, and `entrySet()` are typically views backed by the Map. Do not modify the Map concurrently while iterating (especially from multiple threads) without proper synchronization; avoid writing code whose correctness relies on fail-fast behavior.

## 11. Unmodifiable Does Not Mean Order-Preserving: `toUnmodifiableMap` and `Map.copyOf`

`Collectors.toUnmodifiableMap(...)` (since Java 10) creates a Map that **does not support modification** and rejects `null` keys/values. However, it **has no contract to preserve the iteration order of the input Stream**.

```java
// Illustrative snippet inside a method:
var result = sales.stream().collect(
        java.util.stream.Collectors.toUnmodifiableMap(
                Sale::region,
                Sale::cents));
// Do not rely on the order of result.keySet().
```

If keys collide, the two-argument overload of `toUnmodifiableMap` throws `IllegalStateException`; the overload with a merge function resolves collisions according to your rule. Neither turns the Map into an insertion-order Map.

Related notes:

- `Map.of(...)` and `Map.ofEntries(...)` do not promise iteration order matching argument order.
- `Map.copyOf(orderedMap)` returns an unmodifiable Map, yet **does not guarantee preserving `orderedMap`'s iteration order**.
- Do not assert a specific String output from Maps created by these factories. Some JDKs intentionally randomize iteration order across runs to expose invalid order assumptions.

When a contract requires **both unmodifiability and preserving insertion order**, make both requirements explicit.

### 11.1. An unmodifiable snapshot that preserves insertion order

```java
var orderedMap = sales.stream().collect(
        java.util.stream.Collectors.toMap(
                Sale::region,
                Sale::cents,
                (first, second) -> second,
                java.util.LinkedHashMap::new));

var readonlySnapshot = java.util.Collections.unmodifiableMap(
        new java.util.LinkedHashMap<>(orderedMap));
```

`readonlySnapshot` is an unmodifiable view of **a fresh `LinkedHashMap` copy**. It preserves the mapping order from `orderedMap` at copy time and does not reflect later additions/removals on `orderedMap`.

Distinguish from:

```java
var readonlyView = java.util.Collections.unmodifiableMap(orderedMap);
```

`readonlyView` **does not copy** `orderedMap`; it only blocks mutation through the view and reflects changes to the backing Map. When structural independence is required, wrap `new LinkedHashMap<>(orderedMap)` instead of directly wrapping the mutable source.

**Limitation:** Even in an unmodifiable snapshot, key/value objects inside may still be mutable. For mutable keys participating in `equals/hashCode`, mutating key state can make lookups unreliable. `unmodifiableMap` is neither a deep copy nor automatic thread-safety.

## 12. Complete Program: Snapshot and View

Create **`ReadonlyOrderDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

public class ReadonlyOrderDemo {
    public static void main(String[] args) {
        var source = new LinkedHashMap<String, Integer>();
        source.put("B", 2);
        source.put("A", 1);

        var readonlySnapshot = Collections.unmodifiableMap(
                new LinkedHashMap<>(source));
        var readonlyView = Collections.unmodifiableMap(source);

        source.put("C", 3);

        System.out.println("snapshot="
                + new ArrayList<>(readonlySnapshot.keySet()));
        System.out.println("view="
                + new ArrayList<>(readonlyView.keySet()));

        try {
            readonlySnapshot.put("D", 4);
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot-write-blocked=true");
        }

        var copy = Map.copyOf(source);
        System.out.println("copy-size=" + copy.size());
    }
}
```

Run:

```bash
javac --release 17 ReadonlyOrderDemo.java
java ReadonlyOrderDemo
```

Stdout:

```text
snapshot=[B, A]
view=[B, A, C]
snapshot-write-blocked=true
copy-size=3
```

Why only print `copy.size()`? `Map.copyOf(source)` does not guarantee order, so the lesson avoids hardcoding `copy.keySet()` output. The program demonstrates clearly:

1. `source` is a mutable `LinkedHashMap` with insertion order.
2. `readonlySnapshot` is structurally independent of subsequent `put` calls on `source`.
3. `readonlyView` is affected by changes to `source`, even though the view itself does not support `put`.
4. `Map.copyOf` produces an unmodifiable result, yet should not be relied upon to enforce insertion order.

## 13. Key-Ordered Maps for Special Domain Data

Beyond `LinkedHashMap` and `TreeMap`, other Map types are sometimes better suited:

- **`EnumMap`:** keys are an enum; iteration follows enum constant declaration order, regardless of input record order. For status enum → count maps, this is a clean and memory-efficient choice.
- **`ConcurrentSkipListMap`:** provides a concurrent sorted map by natural ordering or Comparator; can be used as `mapFactory` in certain concurrent collectors when sorted keys and appropriate concurrency are both needed.
- **Access-order `LinkedHashMap`:** useful in certain LRU caches, yet order changes on key access. Do not choose this variant if the application needs a historical record ordered by first appearance.

`EnumMap` example (illustrative snippet inside a class):

```java
enum State { NEW, ACTIVE, CLOSED }

var counts = new java.util.EnumMap<State, Integer>(State.class);
counts.put(State.CLOSED, 2);
counts.put(State.NEW, 1);
counts.put(State.ACTIVE, 5);

// counts.keySet() iterates: NEW, ACTIVE, CLOSED
```

Enum ordering is part of `EnumMap`'s contract; it is not imposed by `Collectors.groupingBy`.

## 14. Parallel Streams, `unordered`, and Concurrent Collectors

### 14.1. Stream order and Map order differ even when sequential

In sequential `List.stream()`, encounter order is clear. Even so, using `toMap`/`groupingBy` overloads without a `mapFactory` leaves **the resulting Map with no order guarantee**.

### 14.2. With parallel streams, partition merging must also be considered

`parallelStream()` can run processing across multiple worker threads. Collectors like `toMap` and `groupingBy` can create intermediate Maps and **merge** them. Never treat the printed order of a single run as a contract across all configurations, especially when the pipeline is marked `unordered()`, the source has no encounter order, or a concurrent/unordered Collector is used.

When insertion order is a **business requirement** needing predictability:

1. Prefer a source with a clear encounter order, such as a `List` or sorted Stream.
2. Use a **sequential** pipeline and `LinkedHashMap::new` as `mapFactory` to record key insertion order from the source.
3. Or choose `TreeMap` if sorted key order is actually all that is needed.
4. Or sort into a result list at the output boundary.
5. Never use side effects to write into a shared `LinkedHashMap` from `parallel().forEach(...)`: that risks race conditions and gives no reliable insertion order.
6. If parallelism is truly required, carefully verify `CONCURRENT`, `UNORDERED`, Collector contracts, and test with concrete data; do not assume calling `parallel()` automatically improves performance.

### 14.3. `groupingByConcurrent` and `toConcurrentMap`

The `groupingByConcurrent` and `toConcurrentMap` collectors are specified as **concurrent** and **unordered**. Therefore, do not use them to guarantee **first-seen key order**. Even if the source is an ordered `List`, the accumulation order of elements within each group's list is not guaranteed to match a sequential pipeline.

```java
// Illustrative snippet with people as List<Person>:
var groups = people.parallelStream()
        .collect(java.util.stream.Collectors.groupingByConcurrent(
                Person::city));
```

`groups` is a `ConcurrentMap` of groups, yet it carries no contract that "the first group key is the city of the first element." If **sorted key order** is required, an appropriate concurrent sorted map (e.g., via factory `ConcurrentSkipListMap::new`) can handle the Map level; however, element order inside each group still depends on the downstream collector and pipeline characteristics.

## 15. The `partitioningBy` Case: Two Keys Without Needing Iteration Order

`Collectors.partitioningBy(predicate)` creates a Map with two keys `Boolean.FALSE` and `Boolean.TRUE`, always containing mappings for both (an empty partition has an empty List). Yet it makes no guarantee about the iteration order of the Map or List implementation.

If code needs to process the true/false groups, read **by key**:

```java
// Illustrative snippet inside a method:
var partitions = people.stream()
        .collect(java.util.stream.Collectors.partitioningBy(
                person -> person.name().length() >= 4));

var longNames = partitions.get(true);
var shortNames = partitions.get(false);
```

Do not build a UI iterating `for (var group : partitions.entrySet())` assuming `false` always precedes `true` or vice versa. If display order of the two groups is required, construct an explicit desired key list such as `List.of(false, true)` and look up `partitions.get(key)`.

## 16. Sorting on Export Instead of Forcing Every Map to Be Ordered

A Map can be designed for optimal lookup, with sorting required only when generating a report. In that case, stream the Map's entries and sort for output:

```java
// Assuming anyMap is an existing Map<String, Integer>:
var sortedEntries = anyMap.entrySet().stream()
        .sorted(java.util.Map.Entry.comparingByKey())
        .toList();

for (var entry : sortedEntries) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

When keys are comparable, `comparingByKey()` yields ascending key order. You can supply a custom Comparator if the domain uses a different order.

If you need **descending order by value**, choose the corresponding comparison, including a key tie-breaker so the output is completely deterministic:

```java
// Illustrative snippet: anyMap has String keys and Integer values
var byValueThenKey = anyMap.entrySet().stream()
        .sorted(java.util.Comparator
                .<java.util.Map.Entry<String, Integer>, Integer>
                        comparing(java.util.Map.Entry::getValue)
                .reversed()
                .thenComparing(java.util.Map.Entry::getKey))
        .toList();
```

This is an illustrative snippet showing a comparator with explicit generic types, not a standalone program. Sorting entries **does not mutate the original Map**; it produces an entry list in the requested order. If mutable values or keys are modified concurrently during export, data consistency still has to be managed properly.

**Do not use `Map.toString()` as a stable ordered serialization format.** If the system requires deterministic JSON or wire formatting, define the export order explicitly and use a serializer with the corresponding contract.

## 17. Nulls, Duplicates, and Placing Constraints Properly

Ordering is not the only risk with Map collectors. Keep in mind:

- `toMap(keyMapper, valueMapper)` throws `IllegalStateException` on duplicate keys. Use a merge function if duplicates are valid, or validate if duplicates are errors.
- `toUnmodifiableMap` forbids `null` keys/values and throws `NullPointerException` if a mapper returns null.
- `groupingBy` does not accept a classifier returning a `null` key under this collector's contract in modern JDKs; handle missing data per domain policy before grouping.
- When the Map implementation is `TreeMap` with natural ordering, keys must be comparable; do not pass an incompatible key type.
- A key object whose `equals`/`hashCode` depends on mutable data can break lookups if modified after insertion into the Map. `LinkedHashMap` and `TreeMap` do not protect mutable data inside key objects either.
- Before calling `Map.copyOf`, ensure the Map contains no `null` keys/values; making a Map unmodifiable does not sanitize data.

Do not make an ordered example "work" by silently dropping duplicate keys or discarding incomplete records. **Data handling policy** and **display ordering policy** must be chosen independently.

## 18. Common Misconceptions and Corrections

| Misconception | Reality and Fix |
| --- | --- |
| "The input Stream is a List, so `toMap` preserves order." | Default overloads make no Map order guarantee; use `LinkedHashMap::new` when needed |
| "`HashMap` usually prints A, B, C, so it is sorted." | That is an accidental observation, not a contract |
| "`groupingBy` preserves group order." | Not guaranteed by default; use an appropriate `mapFactory` |
| "`TreeMap` copies source order." | `TreeMap` sorts keys, not first-appearance order |
| "`LinkedHashMap` sorts by value automatically." | It preserves key insertion order; to sort by value, sort entries separately |
| "Duplicate keys move the key to the end." | In insertion-order `LinkedHashMap`, updating a value leaves key position unchanged |
| "`toUnmodifiableMap` is unmodifiable so it preserves order." | Unmodifiable differs from ordered; there is no order guarantee |
| "`Map.copyOf(linkedHashMap)` preserves linked map order." | No order preservation contract; wrap a copied `LinkedHashMap` in `unmodifiableMap` when needed |
| "`Collections.unmodifiableMap(source)` is a snapshot." | It is a view; changes to the backing Map can still be seen |
| "`groupingByConcurrent` preserves List order because the source is ordered." | Concurrent/unordered collectors make no encounter-order guarantee |
| "`partitioningBy` definitely prints false then true." | No Boolean iteration order is guaranteed |
| "`Map.entrySet` has an order independent of the Map." | Views follow the iteration characteristics of the Map implementation |
| "`var` lets type inference decide order." | `var` only infers types; it creates no order contract |
| "Switching any collector to parallel is faster." | Map collectors incur merge overhead; benchmark and check ordering/concurrency |

## 19. Exercises with Answers

### Exercise 1 — Ordered input with default Map

```java
var words = java.util.List.of("C", "A", "B");
var map = words.stream().collect(
        java.util.stream.Collectors.toMap(
                s -> s, String::length));
```

Can you guarantee `map.keySet()` iterates `C, A, B`?

**Answer:** **No.** The List source has an encounter order, but this `toMap` overload makes no promise about the Map's order. The logical result type is `Map<String,Integer>` with three mappings, and iteration order is not guaranteed by contract.

### Exercise 2 — Preserving first-seen key order

Modify Exercise 1 so `keySet` is `[C, A, B]` in sequential processing.

**Answer:**

```java
var map = words.stream().collect(
        java.util.stream.Collectors.toMap(
                s -> s,
                String::length,
                (oldValue, newValue) -> newValue,
                java.util.LinkedHashMap::new));
```

Select insertion-order `LinkedHashMap` via `mapFactory`. The merge function only takes effect if duplicate keys exist.

### Exercise 3 — Key-sorted order

How do you get `[C, A, B]` to iterate as `[A, B, C]`?

**Answer:** pass `TreeMap::new` as `mapFactory` when keys are comparable, or sort `entrySet()`/`keySet()` on export.

### Exercise 4 — Do duplicate keys change position?

Source: `South=10`, `North=20`, `South=5`. Collector uses `Integer::sum` and `LinkedHashMap::new`. Result?

**Answer:** The Map has keys in order `[South, North]`, with values `South=15`, `North=20`. The second `South` updates the value without moving the key to the end.

### Exercise 5 — `groupingBy` and group order

Given people in cities `HN, SG, HN, DN`, why does `groupingBy(Person::city)` not guarantee group order `HN, SG, DN`?

**Answer:** The Collector does not guarantee the Map implementation/order. Use `groupingBy(Person::city, LinkedHashMap::new, toList())` when groups must be in first-seen order (in an ordered sequential pipeline), or `TreeMap::new` for sorted keys.

### Exercise 6 — Unmodifiable Map

```java
var ordered = new java.util.LinkedHashMap<String, Integer>();
ordered.put("B", 2);
ordered.put("A", 1);
var result = java.util.Map.copyOf(ordered);
```

Is `result` guaranteed to iterate `B, A`?

**Answer:** No. `Map.copyOf` makes no promise to preserve source order. If an unmodifiable copy preserving insertion order is required, use `Collections.unmodifiableMap(new LinkedHashMap<>(ordered))`.

### Exercise 7 — View vs. snapshot

After creating `view = Collections.unmodifiableMap(original)` and `snapshot = Collections.unmodifiableMap(new LinkedHashMap<>(original))`, code inserts a key into `original`. Which one's data can change?

**Answer:** `view` reflects changes in the backing Map; `snapshot` does not change structurally because it was copied beforehand. Neither permits mutation through its own API.

### Exercise 8 — Concurrent Map

Why shouldn't you use `groupingByConcurrent(...)` to build a report requiring groups in first-seen order?

**Answer:** It is a concurrent and unordered collector, making no encounter-order guarantee. Use a sequential pipeline with an insertion-order `mapFactory`, or sort the output as required.

### Exercise 9 — Testing against the right contract

You want to assert a Map has mappings `A -> 1, B -> 2`, where order does not matter. Should you assert the string `"{A=1, B=2}"`?

**Answer:** No. Compare by mappings, such as `Map.of("A", 1, "B", 2).equals(actual)`. Only assert `new ArrayList<>(map.keySet())` when order is part of a contract backed by an appropriate Map implementation.

## 20. Design Checklist for Map Collectors

Before finalizing code, ask:

1. **Is ordering a business requirement or only for presentation?** If only needed on export, you can sort entries right at the output boundary.
2. **Do you need first-seen order or sorted-key order?** Pick `LinkedHashMap` or `TreeMap` accordingly.
3. **Does the Stream source actually have an encounter order?** Lists do, while many other sources may not; `unordered()` pipelines can drop ordering.
4. **Which Collector is being used?** `toMap`, `groupingBy`, `partitioningBy`, `toUnmodifiableMap`, and concurrent collectors have distinct contracts.
5. **Is there a `mapFactory` overload?** Choose the exact overload to specify the Map class.
6. **Can keys collide?** Choose a business-appropriate merge function; do not leave the outcome to an unstated rule.
7. **Do you need an unmodifiable Map?** Distinguish views from snapshots and account for mutability of key/value objects.
8. **Will it run in parallel?** Do not rely on side effects or thread order; check unordered/concurrent characteristics.
9. **Are order-less Map/Set factories used afterward?** `Map.copyOf` or `toUnmodifiableMap` can drop the desired iteration-order guarantee.
10. **Do tests assert at the right level?** Compare mappings if order doesn't matter; compare key/entry lists when order is guaranteed by contract.
11. **What happens if keys or values are mutated?** Mutable keys can break lookups; an unmodifiable Map does not mean immutable elements.
12. **Can readers tell why order matters here?** Names like `ordersByFirstSeenRegion` or a brief comment clarify why `LinkedHashMap::new` was chosen over the shorter collector.

**Summary:** A Map-producing Collector does not automatically guarantee iteration order just because the source has an encounter order. `Collectors.toMap` and `groupingBy` make no default guarantee about the resulting Map's order; when order is needed, choose `LinkedHashMap::new` to preserve key insertion order in a sequential pipeline, or `TreeMap::new` to sort keys. `Map.copyOf` and `toUnmodifiableMap` make Maps unmodifiable without guaranteeing iteration order. Distinguishing input element order, Map key order, and element order inside each group helps write code with clear contracts that is easy to test and independent of accidental JDK behavior.
