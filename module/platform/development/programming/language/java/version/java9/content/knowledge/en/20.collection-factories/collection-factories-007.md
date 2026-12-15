# List Ordering and Ordering Guarantees of Set and Map

## 1. Ordering Is Part of the Data Type Contract

Collections in Java do not share the same guarantee regarding iteration order over elements.

- **List** represents an ordered sequence. Each element has a position, can be accessed by index, and can appear multiple times.
- **Set** represents a collection of unique elements. The `Set` interface does not guarantee a common iteration order across all implementations.
- **Map** maps keys to values. The `Map` interface does not guarantee a common iteration order for keys, values, or entries; ordering depends on the concrete implementation.

Three concepts should be distinguished:

1. **Encounter order:** the order in which an iterator or traversal operation yields elements.
2. **Insertion order:** the order in which elements or keys were first added.
3. **Sorted order:** the order determined by natural ordering or a `Comparator`.

A collection may preserve insertion order, sort via a comparator, or offer no ordering guarantee at all. Do not infer ordering merely from the output of a single run.

## 2. List: Always Ordered by Position

The `List` contract defines an ordered sequence. Elements are accessed by index from 0 to `size() - 1`; adding, removing, or sorting operations can change positions. Lists allow duplicate elements.

```java
List<String> colors = List.of("red", "blue", "red");

System.out.println(colors.get(0));
System.out.println(colors);
```

Output:

```text
red
[red, blue, red]
```

`List.of` was added in Java 9. It creates an unmodifiable list, preserves the exact order of passed arguments, and permits duplicate elements; it rejects `null`. Unmodifiability does not eliminate List ordering.

Common implementations:

- `ArrayList` maintains order by index and is generally suitable when fast random access is needed.
- `LinkedList` also maintains positional order, though index access requires traversing nodes.
- `List.of` and `List.copyOf` create unmodifiable lists preserving element order from the source or arguments.

When sorting is needed, use `List.sort(comparator)` or `Collections.sort(list, comparator)`. List sorting is stable: elements considered equal by the comparator retain their relative order from before sorting. Calling sort actively changes the order of a mutable list.

## 3. Set: Interface Does Not Guarantee a General Order

`Set` does not allow two elements equal under the Set's `equals` rule to coexist. However, this interface does not prescribe a general iteration order. To get a specific order, choose an implementation with an appropriate contract.

### HashSet: no guaranteed iteration order

`HashSet` uses a hash table to store elements. It does not guarantee iteration order; the order may change when the table structure changes, when elements are added/removed, or across runs. Output that appears stable during testing is not an API guarantee.

Use `HashSet` when you need a deduplicated set and do not depend on ordering. Do not write tests or business logic assuming the first element of the iterator is a fixed value.

### LinkedHashSet: preserves insertion order

`LinkedHashSet` maintains iteration order according to the order elements were first added. Re-adding an existing element does not move it to the end. If an element is removed and then re-added, it is added at the end of the new order.

```java
Set<String> names = new LinkedHashSet<>();
names.add("blue");
names.add("red");
names.add("blue");
names.add("green");

System.out.println(names);
```

Output:

```text
[blue, red, green]
```

Use `LinkedHashSet` when you need to remove duplicates while still iterating in insertion order.

### TreeSet: maintains sorted order

`TreeSet` maintains elements according to natural ordering or a provided `Comparator`. The iterator traverses in ascending order of that rule.

```java
Set<String> names = new TreeSet<>(
        List.of("blue", "red", "green")
);

System.out.println(names);
```

Output:

```text
[blue, green, red]
```

With `TreeSet`, a result of `compare(a, b) == 0` treats two elements as duplicates according to the set's ordering, even if `a.equals(b)` does not return `true`. The Comparator should be consistent with `equals` if full compliance with the general `Set` contract is desired.

### Other Set factories and implementations

- `Set.of` (Java 9) creates an unmodifiable set and rejects `null` and duplicate elements. Iteration order of sets created by the factory method is not guaranteed.
- `Set.copyOf` (Java 10) creates an unmodifiable set; do not rely on the iteration order of the result.
- `EnumSet` iterates elements in the declaration order of the enum constants, not insertion order.

## 4. Map: Ordering Depends on Implementation

`Map` is not a List of key-value pairs. The `Map` interface does not guarantee a general iteration order. The order observed through `keySet()`, `values()`, and `entrySet()` follows the iteration rules of the specific map.

### HashMap: no guaranteed key order

`HashMap` does not guarantee iteration order of keys or entries. Do not rely on the order that appears when printing a map, even when data is small or the order seems unchanged across a few runs.

Use `HashMap` when key lookup is needed and no specific iteration order is required.

### LinkedHashMap: insertion order or access order

By default, `LinkedHashMap` preserves the order in which keys were first inserted. Updating the value of an existing key does not change that key's position.

The constructor with `accessOrder = true` switches the map to access-order mode. Eligible accesses, such as `get`, move the accessed entry to the end of the order. This mode is useful when building least-recently-used (LRU) caches.

```java
Map<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);

cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.get("A");

System.out.println(cache.keySet());
```

Output:

```text
[B, C, A]
```

Entry A was accessed after B and C, so it moved to the end. If only insertion order is needed, use the default constructor of `LinkedHashMap`.

### TreeMap: sorted by key

`TreeMap` maintains keys according to natural ordering or a `Comparator`. The `keySet()` and `entrySet()` views iterate in that key order.

```java
Map<String, Integer> scores = new TreeMap<>();
scores.put("third", 3);
scores.put("first", 1);
scores.put("second", 2);

System.out.println(scores);
```

Output:

```text
{first=1, second=2, third=3}
```

Similar to `TreeSet`, a comparator returning 0 for two keys causes TreeMap to treat them as the same key slot. A comparator inconsistent with `equals` can cause map behavior to differ from typical expectations of the `Map` contract.

### EnumMap and factory methods

- `EnumMap` iterates keys in the declaration order of the enum constants.
- `Map.of` and `Map.ofEntries` (Java 9) create unmodifiable maps. Iteration order is not guaranteed.
- `Map.copyOf` (Java 10) creates an unmodifiable map; iteration order of the result is likewise not guaranteed.

Do not use `Map.of`, `Map.ofEntries`, or `Map.copyOf` when business logic requires insertion order or sorted order. Choose `LinkedHashMap` or `TreeMap` as needed.

## 5. Comprehensive Example with Deterministic Output

The following program demonstrates List, Sets, and Maps with concrete ordering. For `HashSet`, the example only checks size and membership; it does not print iterator order because that order is not guaranteed.

```java
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class CollectionOrderDemo {
    public static void main(String[] args) {
        List<String> list = List.of("red", "blue", "red");
        System.out.println("List = " + list);

        Set<String> hashSet = new HashSet<>(list);
        System.out.println("HashSet size = " + hashSet.size());
        System.out.println("HashSet contains blue = "
                + hashSet.contains("blue"));

        Set<String> insertionOrder = new LinkedHashSet<>();
        insertionOrder.add("blue");
        insertionOrder.add("red");
        insertionOrder.add("blue");
        insertionOrder.add("green");
        System.out.println("LinkedHashSet = " + insertionOrder);

        Set<String> sortedSet = new TreeSet<>(insertionOrder);
        System.out.println("TreeSet = " + sortedSet);

        Map<String, Integer> insertionMap = new LinkedHashMap<>();
        insertionMap.put("third", 3);
        insertionMap.put("first", 1);
        insertionMap.put("second", 2);
        System.out.println("LinkedHashMap = " + insertionMap);

        Map<String, Integer> sortedMap = new TreeMap<>(insertionMap);
        System.out.println("TreeMap = " + sortedMap);

        Map<String, Integer> accessOrder =
                new LinkedHashMap<>(16, 0.75f, true);
        accessOrder.put("A", 1);
        accessOrder.put("B", 2);
        accessOrder.put("C", 3);
        accessOrder.get("A");
        System.out.println("Access-order keys = "
                + accessOrder.keySet());
    }
}
```

Save the source code in `CollectionOrderDemo.java`, then compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all CollectionOrderDemo.java
java CollectionOrderDemo
```

Output:

```text
List = [red, blue, red]
HashSet size = 2
HashSet contains blue = true
LinkedHashSet = [blue, red, green]
TreeSet = [blue, green, red]
LinkedHashMap = {third=3, first=1, second=2}
TreeMap = {first=1, second=2, third=3}
Access-order keys = [B, C, A]
```

## 6. Sequenced Collections in Java 21

Since Java 21, Java has added the `SequencedCollection`, `SequencedSet`, and `SequencedMap` interfaces to describe collections with a well-defined encounter order and provide operations at both ends.

These interfaces add operations such as:

- `getFirst()` and `getLast()` to read the first/last elements.
- `addFirst(...)` and `addLast(...)` on types that support modification.
- `reversed()` to obtain a view in the reverse of the encounter order.

`List` is a `SequencedCollection`; `SequencedSet` describes a Set with an encounter order; `SequencedMap` describes an ordered Map and its corresponding views. `LinkedHashSet` and `LinkedHashMap` implement these sequenced interfaces in Java 21 and later.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

public class SequencedCollectionsDemo {
    public static void main(String[] args) {
        SequencedSet<String> names = new LinkedHashSet<>();
        names.addFirst("Ada");
        names.addLast("Grace");
        names.addLast("Linus");

        System.out.println(names.getFirst());
        System.out.println(names.getLast());
        System.out.println(names.reversed());
    }
}
```

Compile with Java 21 or later:

```bash
javac --release 21 -Xlint:all SequencedCollectionsDemo.java
java SequencedCollectionsDemo
```

Output:

```text
Ada
Linus
[Linus, Grace, Ada]
```

Sequenced Collections standardize how to operate on the front, back, and reversed view. They do not make any arbitrary Set or Map inherently ordered; an implementation must still provide an encounter order to implement the sequenced contract.

## 7. Ordering in Streams and When to Control It

A Stream can carry an encounter order from its data source. A Stream created from a typical List has an encounter order matching the List's order. A Stream from a source without guaranteed order, such as HashSet, does not create a stable order on its own.

For a stream with an encounter order, `forEachOrdered` requires processing in that order, even when the pipeline runs in parallel. `forEach` does not guarantee preserving encounter order during parallel processing. If ordering is a business requirement, choose an appropriate source and terminal operation instead of relying on thread scheduling.

If a specific order is needed for the result, you can sort explicitly using `sorted()` or `sorted(comparator)`. Sorting a stream establishes order for elements passing through that step; it does not alter the source collection.

## 8. Choosing an Implementation by Requirement

| Requirement | Suitable type | Guarantee |
|---|---|---|
| Indexed sequence, duplicates allowed | `List` / `ArrayList` | Positional order |
| No duplicates, no ordering needed | `HashSet` | No guaranteed iteration order |
| No duplicates, preserve insertion order | `LinkedHashSet` | Insertion order |
| No duplicates, sorting needed | `TreeSet` | Natural/comparator order |
| Key lookup, no ordering needed | `HashMap` | No guaranteed iteration order |
| Map preserving insertion order | `LinkedHashMap` | Insertion order |
| Map preserving access order | `LinkedHashMap` with `accessOrder=true` | Access order |
| Map sorted by key | `TreeMap` | Key order |
| Keys/elements are enums | `EnumMap` / `EnumSet` | Enum declaration order |

## 9. Code Review Checklist

1. Does the logic genuinely depend on iteration order, or does it only need membership/lookup?
2. If ordering is needed, does the contract of the interface or concrete implementation guarantee it?
3. Is the code accidentally relying on the current output order of HashSet or HashMap?
4. Is the requirement insertion order, access order, or sorted order?
5. For TreeSet/TreeMap, is the comparator consistent with `equals` and does it define a valid total ordering?
6. Are `Set.of` or `Map.of` factory methods being used where ordering is required?
7. Does the Stream have an encounter order, and are `forEachOrdered` or `sorted` needed?
8. If using Sequenced Collections, is the runtime environment Java 21 or later?

Rely on the contract of the interface and implementation in use. List has positional ordering; Set and Map only have a specific order when the chosen implementation or API guarantees it.
