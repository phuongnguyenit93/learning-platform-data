# Reversed View and Ordering Relationships Between a Map and Its Views

In Java 21, `SequencedMap<K, V>` provides `reversed()` to obtain a **view with a reversed encounter order** of the map. This view is directly linked to the original map: supported changes on one side are reflected on the other. `reversed()` neither creates a copy nor re-sorts the data.

The reversed order affects how first/last mappings and the key, value, and entry views are observed. For example, `reversed.firstEntry()` corresponds to the last mapping of the original map; `reversed.putFirst(...)` places the mapping at the beginning of the reversed view, which is the end of the original map. Understanding this relationship helps use `SequencedMap` consistently without manually copying or reversing a list of mappings.

## 1. What Is a Reversed View?

`SequencedMap<K, V>` belongs to `java.util` and represents a map with a well-defined encounter order. The method:

```java
SequencedMap<K, V> reversed();
```

returns a map view whose encounter order is the reverse of the original map. If the original map has the order `A, B, C`, the reversed view observes the order `C, B, A`.

Key points:

- The view and the original map reflect the same set of mappings.
- Supported changes through the view are reflected in the original map, and changes to the original map are reflected in the view.
- Creating the view does not copy mappings and does not change the order of the original map.
- Read and modification operations on the view obey the capabilities of the backing map. If the backing map does not permit modification, the view does not become mutable either.
- Calling `reversed()` on another map view reverses the encounter order direction of the current view. Reversing twice yields the same observable order as the original map; do not rely on the two references having the same object identity.

## 2. Example with LinkedHashMap

`LinkedHashMap` in its default mode preserves the insertion order of mappings, making it well-suited for observing the relationship between a map and its reversed view:

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

public class ReversedMapDemo {
    public static void main(String[] args) {
        SequencedMap<String, Integer> map = new LinkedHashMap<>();
        map.put("A", 1);
        map.put("B", 2);
        map.put("C", 3);

        SequencedMap<String, Integer> reversed = map.reversed();

        System.out.println(map.sequencedKeySet());
        System.out.println(reversed.sequencedKeySet());
        System.out.println(map.firstEntry());
        System.out.println(reversed.firstEntry());
    }
}
```

Output:

```text
[A, B, C]
[C, B, A]
A=1
C=3
```

The original map still preserves the encounter order `A, B, C`. The reversed view simply presents the same mappings in the direction `C, B, A`. There is no need to create `new LinkedHashMap<>(...)` or manually reverse a list of keys to get reverse order.

## 3. Relationship Between Two-Ended Operations

When viewed through the reversed view, the two ends swap positions:

| Operation on reversed view | Corresponding mapping in original map |
|---|---|
| `reversed.firstEntry()` | `map.lastEntry()` |
| `reversed.lastEntry()` | `map.firstEntry()` |
| `reversed.pollFirstEntry()` | Retrieves and removes the last mapping of the original map |
| `reversed.pollLastEntry()` | Retrieves and removes the first mapping of the original map |
| `reversed.putFirst(key, value)` | Places mapping at the end of the original map |
| `reversed.putLast(key, value)` | Places mapping at the beginning of the original map |

The positional mapping of `putFirst`/`putLast` describes the direction of the view. However, the contract does not define two-ended positioning behavior on a sorted map such as `TreeMap`; do not use these operations to try to alter an order determined by a comparator.

Example of reading both ends:

```java
SequencedMap<String, Integer> map = new LinkedHashMap<>();
map.put("first", 10);
map.put("middle", 20);
map.put("last", 30);

SequencedMap<String, Integer> reversed = map.reversed();

System.out.println(map.firstEntry());       // first=10
System.out.println(map.lastEntry());        // last=30
System.out.println(reversed.firstEntry());  // last=30
System.out.println(reversed.lastEntry());   // first=10
```

`poll` operations remove mappings from the backing map. Therefore, calling `reversed.pollFirstEntry()` also reduces the number of mappings in `map`; this is not a read-only operation.

## 4. Modifying Order Through the Reversed View

With maps that support positioning mappings at both ends, such as `LinkedHashMap`, modifications made through the reversed view are reflected on the original map. Example:

```java
SequencedMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

SequencedMap<String, Integer> reversed = map.reversed();

reversed.putFirst("D", 4);
System.out.println(reversed.sequencedKeySet()); // [D, C, B, A]
System.out.println(map.sequencedKeySet());      // [A, B, C, D]

reversed.putLast("Z", 0);
System.out.println(reversed.sequencedKeySet()); // [D, C, B, A, Z]
System.out.println(map.sequencedKeySet());      // [Z, A, B, C, D]
```

`putFirst` and `putLast` place the mapping at the beginning or end according to the encounter order of the receiver object. Because `reversed` has the opposite direction, its beginning is the end of the original map and its end is the beginning of the original map.

If the key already exists, `LinkedHashMap.putFirst`/`putLast` replaces the value according to the call and repositions the mapping at the corresponding end if needed. Do not apply this positioning behavior to sorted maps such as `TreeMap`: the `SequencedMap` contract does not specify positioning behavior for `putFirst`/`putLast` on sorted maps because their order is determined by a comparator.

## 5. Relationship with sequencedKeySet, sequencedValues, and sequencedEntrySet

`SequencedMap` provides three sequenced views for accessing keys, values, and entries separately in the same encounter order as the map:

| Method | Return type | Contents and order |
|---|---|---|
| `sequencedKeySet()` | `SequencedSet<K>` | Keys in the map's encounter order |
| `sequencedValues()` | `SequencedCollection<V>` | Values in the map's encounter order |
| `sequencedEntrySet()` | `SequencedSet<Map.Entry<K, V>>` | Mappings as entries in the map's encounter order |

These views are linked to the backing map. When obtained from a reversed view, the encounter order of each view is reversed accordingly:

```java
SequencedMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

SequencedMap<String, Integer> reversed = map.reversed();

System.out.println(map.sequencedKeySet());
System.out.println(reversed.sequencedKeySet());

System.out.println(map.sequencedValues());
System.out.println(reversed.sequencedValues());

System.out.println(map.sequencedEntrySet());
System.out.println(reversed.sequencedEntrySet());
```

Sample output:

```text
[A, B, C]
[C, B, A]
[1, 2, 3]
[3, 2, 1]
[A=1, B=2, C=3]
[C=3, B=2, A=1]
```

The familiar `keySet()`, `values()`, and `entrySet()` methods still return the general `Set` or `Collection` types. If you need to explicitly express two-ended APIs and encounter order in the declared type, use the corresponding sequenced methods.

## 6. Modifying the Map Through Views and Mutability Limits

Sequenced views reflect the backing map. For example, removing a key through the key set removes the corresponding mapping from the map:

```java
SequencedMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

SequencedMap<String, Integer> reversed = map.reversed();
reversed.sequencedKeySet().remove("B");

System.out.println(map); // {A=1, C=3}
```

Removal operations through a view only succeed if the backing map supports modification. Views do not turn an immutable map into a modifiable map. Furthermore, not every view supports adding elements: for instance, adding a standalone key to a key set or adding a value directly to a values collection cannot specify a corresponding mapping and is therefore typically unsupported.

If you need an independent reversed map, you can create a new map and copy the mappings in the desired order. Clearly distinguish the two needs:

- `reversed()`: a reversed view linked to the original map; does not copy data.
- Creating a new map and copying mappings: an independent structure that occupies its own memory and does not automatically synchronize changes with the original map.

Only create a copy when the application needs a snapshot or an independent lifecycle. If you only need to iterate from end to beginning, the reversed view is usually the more direct approach.

## 7. Reversed View with LinkedHashMap and TreeMap

### LinkedHashMap

With an insertion-order `LinkedHashMap`, the reversed view reverses the mapping insertion order. If the map is configured with access-order, the view reverses the current encounter order, including order changes caused by access operations. Therefore, you should not interpret `reversed()` as "reversing the initial insertion order" under all configurations.

### TreeMap

`TreeMap` maintains mappings in key order defined by natural ordering or a comparator. The reversed view presents the inverse of that order, similar to a descending view. Example:

```java
import java.util.SequencedMap;
import java.util.TreeMap;

SequencedMap<Integer, String> sorted = new TreeMap<>();
sorted.put(10, "Low");
sorted.put(20, "Normal");
sorted.put(30, "High");

SequencedMap<Integer, String> descending = sorted.reversed();

System.out.println(sorted.sequencedKeySet());     // [10, 20, 30]
System.out.println(descending.sequencedKeySet()); // [30, 20, 10]
```

This is a view in the reversed comparator direction, not an operation that changes the comparator or re-sorts a copy. Because `TreeMap` is a sorted map, do not rely on `putFirst`/`putLast` to override positions arbitrarily; the order is still governed by the sorting rules.

## 8. Common Errors and How to Handle Them

| Situation | Cause | How to handle |
|---|---|---|
| Thinking `reversed()` reversed the original map | Confusing a reversed view with an operation that mutates map order | Remember the original map keeps its encounter order; only the view has the reversed observation direction |
| Changes through the view do not appear in the original map | Operating on a manually created copy, or the backing map does not support modification | Determine whether the object is a backed view or a copy, and check mutability |
| `reversed.firstEntry()` differs from `map.firstEntry()` | The start of the reversed view corresponds to the end of the original map | Cross-check both ends using the mapping table |
| Calling `putFirst`/`putLast` on TreeMap does not change order as expected | A sorted map determines encounter order by comparator; two-ended positioning behavior is unspecified | Change keys/comparator as required or use an appropriate insertion-order map |
| Key/value/entry view has the opposite order from expected | Reading from a reversed map view | Check whether the view was obtained from the original map or the reversed view before processing |
| `UnsupportedOperationException` when modifying through a view | Backing map or view does not support modification operations | Use an appropriate mutable map or create a copy if an independent structure is needed |
| Loop encounters unexpected changes | Map is modified while iterating over the view | Avoid structural modifications during iteration, or use appropriate synchronization |

## 9. Checklist When Using Reversed Views

- Confirm the map implements `SequencedMap` and has a clear encounter order.
- Remember `reversed()` creates a backed view, not a copy, and does not reverse the original map in place.
- Flip first/last directions when operating through a reversed view.
- Interpret `putFirst`/`putLast` according to the view's direction; avoid relying on them with sorted maps.
- Use `sequencedKeySet()`, `sequencedValues()`, and `sequencedEntrySet()` when you need views with sequenced APIs.
- Remember that supported modifications or removals through a view affect the original map.
- Check the mutability of the backing map; a reversed view does not extend modification permissions.
- Choose an independent copy instead of a view when you need a snapshot unaffected by later changes.

`SequencedMap.reversed()` provides an inverted perspective over the same mappings. The reversed relationship applies consistently to entries at both ends, positioning operations, and key/value/entry views. Once you distinguish a backed view from a copy and understand the implementation's encounter order, you can handle two-ended ordering without building auxiliary data structures.
