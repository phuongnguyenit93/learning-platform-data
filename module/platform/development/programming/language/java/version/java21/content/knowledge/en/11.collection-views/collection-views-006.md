# Creating a Sequenced Set with `Collections.newSequencedSetFromMap`

## 1. Purpose of `newSequencedSetFromMap`

Java 21 adds `Collections.newSequencedSetFromMap(SequencedMap<E, Boolean> map)` to create a **`SequencedSet` backed by a `SequencedMap`**. The set uses the map's keys as elements and stores `Boolean.TRUE` as the corresponding value. The set's encounter order is derived from the order of the keys in the map.

This factory is useful when an application needs the properties of a set (no duplicate elements according to the map's key rules) while wanting to control element ordering through a sequenced map.

Basic example:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.SequencedMap;
import java.util.SequencedSet;

static SequencedSet<String> createTags() {
    SequencedMap<String, Boolean> backing = new LinkedHashMap<>();
    return Collections.newSequencedSetFromMap(backing);
}
```

`LinkedHashMap` maintains encounter order and supports operations that position entries at the front or back. The returned set can therefore use `SequencedSet` methods, including `addFirst`, `addLast`, `getFirst`, `getLast`, and `reversed`.

## 2. Backing Map Contract

`newSequencedSetFromMap` has several important requirements:

1. The argument must be a non-null `SequencedMap<E, Boolean>`.
2. The map must be empty at the time the factory is called. If the map is not empty, the factory throws `IllegalArgumentException`.
3. The returned set uses the passed-in map as backing storage; the factory does not create an independent copy of the map.
4. Set elements are stored as keys, with the corresponding value `Boolean.TRUE`.
5. After the factory returns, you should not access the backing map directly. Operate through the `SequencedSet` to keep the set and map contracts consistent.

Valid example:

```java
SequencedMap<String, Boolean> backing = new LinkedHashMap<>();
SequencedSet<String> tags =
        Collections.newSequencedSetFromMap(backing);

tags.add("java");
tags.add("collections");
```

Invalid example because the map already contains an entry:

```java
SequencedMap<String, Boolean> backing = new LinkedHashMap<>();
backing.put("java", Boolean.TRUE);

SequencedSet<String> tags =
        Collections.newSequencedSetFromMap(backing); // IllegalArgumentException
```

The factory requires an empty map so it starts with an empty set and controls all mappings created afterward. Do not use the factory as a way to convert a map that already contains data into a set; if data needs to be transferred, create a new backing map and add the desired keys through the set.

### 2.1. Do Not Use the Backing Map After Creating the Set

Even though the map variable may still remain in scope, the API documentation recommends not accessing the map directly after passing it into the factory. Modifying the map through an alias can cause mappings to violate the conventions used by the set.

For example, do not write:

```java
SequencedMap<String, Boolean> backing = new LinkedHashMap<>();
SequencedSet<String> tags =
        Collections.newSequencedSetFromMap(backing);

backing.put("manual", Boolean.FALSE); // Do not manipulate the backing map directly
```

Only retain and share the `SequencedSet` reference after creation. If you need to encapsulate set creation, place the factory call in a dedicated method and do not let the backing map escape:

```java
static SequencedSet<String> newOrderedTags() {
    SequencedMap<String, Boolean> backing = new LinkedHashMap<>();
    return Collections.newSequencedSetFromMap(backing);
}
```

## 3. Encounter Order of the Set

A set created from a map inherits the key ordering of the backing map. Therefore, choosing the map implementation determines how the set maintains its order.

```java
SequencedSet<String> tags = newOrderedTags();

tags.addLast("backend");
tags.addLast("java");
tags.addFirst("important");

System.out.println(tags);
// [important, backend, java]
System.out.println(tags.getFirst()); // important
System.out.println(tags.getLast());  // java
```

With `LinkedHashMap` as the backing map, order can be controlled via front/back addition operations. Ordinary `add` adds a new element according to the map's encounter order policy; `addFirst` and `addLast` explicitly express the target position.

`SequencedSet` is still a `Set`. Therefore, ordering affects iteration and front/back operations, but `Set` equality rules do not turn into order-based comparison. Two sets with the same elements can still be equal even if their encounter orders differ.

## 4. `reversed()` Creates a Reverse-Ordered View

Because the factory returns a `SequencedSet`, you can call `reversed()` to obtain a view with an encounter order reversed relative to the original set:

```java
SequencedSet<String> tags = newOrderedTags();
tags.addLast("A");
tags.addLast("B");
tags.addLast("C");

SequencedSet<String> reverseView = tags.reversed();
System.out.println(reverseView); // [C, B, A]

reverseView.addFirst("D");
System.out.println(tags);        // [A, B, C, D]
```

`reversed()` returns a view linked to the original set, not a copy. Operations on the view are reflected in the original set according to the corresponding ordering perspective. In the example, adding `D` to the front of the reversed view corresponds to adding `D` to the end of the original set.

If an independent set is needed, create a new backing map and add elements from the view into the new set. Do not confuse a reversed view with a snapshot.

## 5. Choosing a Backing Map

Not every `SequencedMap` allows changing its encounter order. Choose the map according to the set's requirements.

| Backing map | Resulting set order | Behavior with front/back operations |
|---|---|---|
| `LinkedHashMap` | Order maintained by insertion/access and positioning operations | Supports `addFirst`/`addLast` via the backing map |
| `TreeMap` | Order by natural key ordering or comparator | `addFirst`/`addLast` are not supported; throws `UnsupportedOperationException` |
| Unmodifiable `SequencedMap` | Preserves order of source map | Mutating set operations are not supported |

### 5.1. Using `LinkedHashMap` When Custom Ordering Is Needed

This is the appropriate choice when the application needs to control element ordering:

```java
static SequencedSet<String> newLinkedSequencedSet() {
    return Collections.newSequencedSetFromMap(new LinkedHashMap<>());
}

SequencedSet<String> recent = newLinkedSequencedSet();
recent.addLast("file-a");
recent.addLast("file-b");
recent.addFirst("pinned-file");
```

### 5.2. Using `TreeMap` When Order Must Be Sorted

`TreeMap` also implements `SequencedMap`, because `SortedMap` in Java 21 has an encounter order determined by its comparator. However, this order is determined by the keys. `SortedMap`'s `putFirst` and `putLast` operations are not supported, so `addFirst` and `addLast` on a set backed by `TreeMap` also cannot be used to force positions.

```java
SequencedSet<String> sortedNames =
        Collections.newSequencedSetFromMap(new TreeMap<>());

sortedNames.add("Charlie");
sortedNames.add("An");
sortedNames.add("Binh");

System.out.println(sortedNames); // [An, Binh, Charlie]

sortedNames.addFirst("Duy"); // UnsupportedOperationException
```

Ordinary `add` continues to work and order is maintained by key. If front/back positions need to be decided by the application, use `LinkedHashMap` instead of a sorted map.

## 6. Mutability and `UnsupportedOperationException`

The factory does not automatically make the backing map mutable. Whether set operations are supported depends on the map passed in.

- With a mutable backing map like `LinkedHashMap`, adding and removing elements are supported; front/back positioning operations are also supported.
- With a sorted backing map like `TreeMap`, normal adding/removing are supported, while front/back positioning is unsupported.
- With an unmodifiable backing map, operations that mutate the set can throw `UnsupportedOperationException`.

Example using an unmodifiable backing map:

```java
SequencedMap<String, Boolean> readOnlyMap =
        Collections.unmodifiableSequencedMap(new LinkedHashMap<>());

SequencedSet<String> readOnlySet =
        Collections.newSequencedSetFromMap(readOnlyMap);

System.out.println(readOnlySet.isEmpty()); // true
readOnlySet.add("java");                  // UnsupportedOperationException
```

The set can be created because the backing map is empty and has the right type, yet elements cannot be added through the set because the map disallows modification.

## 7. Key Constraints and Uniqueness

Because the set uses map keys to store elements, the key rules of the backing map also apply to the set:

- Whether `null` is accepted depends on the map. `LinkedHashMap` allows one `null` key; `TreeMap` with natural ordering does not accept `null` keys.
- Duplicate key rules depend on how the map determines whether two keys are equivalent. For hash-based maps, this is based on `equals` and `hashCode`; for sorted maps, the comparator or natural ordering determines position and equivalence.
- If using a comparator, ensure the comparator is consistent with `equals` to preserve the general expectations of the `Set` contract.

For example, with `LinkedHashMap`, adding the same element a second time does not create a second element:

```java
SequencedSet<String> values = newOrderedTags();

boolean first = values.add("java");
boolean second = values.add("java");

System.out.println(first);  // true
System.out.println(second); // false
System.out.println(values); // [java]
```

The factory does not alter key equality rules. Choose a backing map with semantics matching how the application defines two elements as equal.

## 8. Comparison with `newSetFromMap`

`Collections.newSetFromMap(Map<E, Boolean>)` is a factory available since earlier Java versions for creating a `Set` backed by a `Map`. The new factory `newSequencedSetFromMap(SequencedMap<E, Boolean>)` serves cases that also require an encounter order contract and the `SequencedSet` API.

| Factory | Input type | Result type | When to use |
|---|---|---|---|
| `Collections.newSetFromMap(map)` | `Map<E, Boolean>` | `Set<E>` | Need a map-backed set without needing the sequenced API |
| `Collections.newSequencedSetFromMap(map)` | `SequencedMap<E, Boolean>` | `SequencedSet<E>` | Need a map-backed set and need encounter order plus front/back operations |

`newSetFromMap` remains a valid API; it is not deprecated. When the application requires a sequenced set, use the new factory so the return type accurately expresses the required capability.

## 9. Design Considerations

1. **Pass an empty map**: do not use a backing map that already contains data.
2. **Do not access the map directly after calling the factory**: operate through the set to preserve storage conventions.
3. **Choose the implementation with the right ordering**: use `LinkedHashMap` when encounter order control is needed; use `TreeMap` when sorted order is the primary requirement.
4. **Check mutability**: the factory does not guarantee that the backing map is mutable.
5. **Understand views**: `reversed()` returns a linked view, not a copy.
6. **Verify key semantics**: nullability, equality, and comparator behavior come from the backing map.
7. **Do not confuse the set with a map**: callers work with elements; `Boolean.TRUE` is strictly an internal representation detail.

## 10. Official References

- [Java SE 21 API — `Collections.newSequencedSetFromMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#newSequencedSetFromMap(java.util.SequencedMap)): factory contract, empty-map requirement, and backing relationship.
- [Java SE 21 API — `SequencedSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html): encounter order, front/back operations, and reversed view.
- [Java SE 21 API — `SequencedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html): entry ordering and map positioning operations.
- [Java SE 21 API — `LinkedHashMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html): map implementation maintaining encounter order.
- [Java SE 21 API — `TreeMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html): key-sorted map and positioning operation restrictions.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): goals and design of sequenced collections introduced in Java 21.

`Collections.newSequencedSetFromMap` creates an ordered set by using the keys of a sequenced map as elements. The map must be empty when calling the factory and should not be accessed directly afterward. To control front/back positions, choose a backing map like `LinkedHashMap`; if using a sorted map or an unmodifiable map, the corresponding positioning or mutation operations will not be supported.
