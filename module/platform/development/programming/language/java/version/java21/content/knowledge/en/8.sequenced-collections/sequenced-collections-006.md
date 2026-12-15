# reversed as a reverse-ordered view

Java 21 adds `reversed()` for ordered collections through the `SequencedCollection`, `SequencedSet`, and `SequencedMap` hierarchy. This method provides a *view* whose encounter order is the reverse of the original collection. The view shares data with the original collection: changes seen through the view are also reflected in the original collection and vice versa.

The key point is that `reversed()` does not require reversing the stored data or creating an independent copy. It provides a way to access the same collection in reverse order. This understanding helps you use first/last APIs, iterate over data, process streams, and work with ordered maps consistently.

## 1. reversed() in Sequenced Collections

Java 21 defines three main interfaces to represent ordered collections:

- `SequencedCollection<E>` extends `Collection<E>`, providing a well-defined encounter order and operations at both ends such as `getFirst()`, `getLast()`, `addFirst()`, `addLast()`, `removeFirst()`, `removeLast()`, along with `reversed()`.
- `SequencedSet<E>` extends `Set<E>` and `SequencedCollection<E>`, preserving element uniqueness while maintaining an encounter order.
- `SequencedMap<K, V>` extends `Map<K, V>`, providing an encounter order for mappings and first/last operations such as `firstEntry()`, `lastEntry()`, `putFirst()`, `putLast()`, `pollFirstEntry()`, `pollLastEntry()`, along with `reversed()`.

Specialized interfaces declare `reversed()` with a more specific return type:

| Declared type | Return type of `reversed()` |
|---|---|
| `SequencedCollection<E>` | `SequencedCollection<E>` |
| `List<E>` | `List<E>` |
| `SequencedSet<E>` | `SequencedSet<E>` |
| `SequencedMap<K, V>` | `SequencedMap<K, V>` |

For example, a variable of type `List<String>` still receives a `List<String>` when calling `reversed()`, because `List` provides a covariant return type. If a collection is only held in a variable of type `Collection<String>`, the `reversed()` method is not present on that declared type; an appropriate sequenced type must be used.

## 2. reversed() returns a view, not a copy

Example with `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
List<String> reverseView = names.reversed();

System.out.println(names);       // [An, Binh, Chi]
System.out.println(reverseView); // [Chi, Binh, An]
```

Both variables refer to two views of the same data. `names` keeps the original encounter order; `reverseView` presents the encounter order in the opposite direction.

Because this is a view supported by the backing collection, changes made through one side are reflected on the other:

```java
reverseView.addFirst("Dung");

System.out.println(reverseView); // [Dung, Chi, Binh, An]
System.out.println(names);       // [An, Binh, Chi, Dung]

names.removeLast();

System.out.println(names);       // [An, Binh, Chi]
System.out.println(reverseView); // [Chi, Binh, An]
```

`addFirst("Dung")` adds the element to the beginning of the reversed view, which is the end of the original list. Similarly, `removeLast()` on the original list removes the last element of the original list, so the corresponding element also disappears from the end of the reversed view.

If the original collection supports modification, the view also supports modification according to that collection's contract. If the original collection does not support modification, the view cannot be used to bypass that restriction; unsupported optional operations may throw `UnsupportedOperationException`. `reversed()` does not turn an unmodifiable collection into a modifiable one.

## 3. Understanding the mapping between the two ends of the view and the original collection

For a list with encounter order:

```text
Original list: first  -> A -> B -> C <- last
Reversed view: first  -> C -> B -> A <- last
```

Operations at the beginning and end of the view correspond to the opposite end of the original collection:

| Operation on the reversed view | Corresponding effect on the original list |
|---|---|
| `getFirst()` | Reads the last element of the original list |
| `getLast()` | Reads the first element of the original list |
| `addFirst(value)` | Adds to the end of the original list |
| `addLast(value)` | Adds to the beginning of the original list |
| `removeFirst()` | Removes the last element of the original list |
| `removeLast()` | Removes the first element of the original list |

Example:

```java
List<String> tasks = new ArrayList<>(List.of("compile", "test", "package"));
List<String> newestFirst = tasks.reversed();

System.out.println(newestFirst.getFirst()); // package
newestFirst.addLast("prepare-release");

System.out.println(tasks); // [prepare-release, compile, test, package]
```

`addLast` on the view adds the element to the end of the order presented by the view. Because that order is the reverse of the original list, the new element appears at the beginning of the original list.

For `List`, index-based operations also observe the view's order. The element at index `0` in the reversed list is the last element of the original list; the last index of the view corresponds to the first element of the original list. Index-based add, replace, or remove operations follow the positional rules of the list view.

## 4. Iterating and creating streams in reverse order

Iterators and traversal operations on the view use the view's encounter order. Therefore, you can iterate from the last element to the first without manually writing an index loop or copying and reversing the list.

```java
List<String> steps = List.of("read", "validate", "save");

for (String step : steps.reversed()) {
    System.out.println(step);
}
// save
// validate
// read
```

A stream created from the view also observes the view's order:

```java
List<String> reverseSteps = steps.reversed().stream().toList();
System.out.println(reverseSteps); // [save, validate, read]
```

In this example, `toList()` creates an unmodifiable result list from the stream; the resulting list is a separate object. That does not change the nature of `steps.reversed()`: `reversed()` itself returns a view, while the terminal operation `toList()` creates the separate collected result.

## 5. reversed() with SequencedSet

`SequencedSet` is a set with a well-defined encounter order. Ordered implementations such as `LinkedHashSet` can provide a reversed view via `reversed()`.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

SequencedSet<String> roles = new LinkedHashSet<>();
roles.add("viewer");
roles.add("editor");
roles.add("admin");

SequencedSet<String> reverseRoles = roles.reversed();

System.out.println(reverseRoles); // [admin, editor, viewer]
```

The view still preserves the set's element uniqueness rule. If a non-existent element is added to the beginning of the view, that element is added to the end of the original set's order:

```java
reverseRoles.addFirst("owner");

System.out.println(reverseRoles); // [owner, admin, editor, viewer]
System.out.println(roles);        // [viewer, editor, admin, owner]
```

`reversed()` only reverses the encounter order; it does not turn an unordered set into an ordered set. For example, `HashSet` does not implement `SequencedSet`, so you cannot call `reversed()` on a variable of type `HashSet` or plain `Set` just to view a reverse order. Use an implementation that satisfies the sequenced contract if ordering is a requirement of your program.

## 6. reversed() with SequencedMap

`SequencedMap<K, V>` represents a map with an encounter order for mappings. `reversed()` returns a view with the reversed mapping order. The view and the original map share mappings, so updating or removing mappings through the view is reflected in the original map.

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);
scores.put("Chi", 10);

SequencedMap<String, Integer> newestScores = scores.reversed();

System.out.println(newestScores.firstEntry()); // Chi=10
System.out.println(newestScores.lastEntry());  // An=8
```

First/last operations on the reversed view correspond to the opposite end of the original map:

```java
newestScores.putFirst("Dung", 7);

System.out.println(newestScores.firstEntry()); // Dung=7
System.out.println(scores.lastEntry());         // Dung=7

newestScores.pollFirstEntry();

System.out.println(scores.containsKey("Dung")); // false
```

`putFirst` on the view places the mapping at the beginning of the view's order, which corresponds to the end of the original map's order. `pollFirstEntry` on the view retrieves and removes the first mapping of the view, thereby also removing the last mapping of the original map.

When you need to iterate separately over keys, values, or entries in the reversed encounter order, use the ordered views of `SequencedMap`:

```java
for (String key : newestScores.sequencedKeySet()) {
    System.out.println(key);
}

for (Integer score : newestScores.sequencedValues()) {
    System.out.println(score);
}
```

`sequencedKeySet()`, `sequencedValues()`, and `sequencedEntrySet()` reflect the order of the corresponding map. For `newestScores`, that order is the reverse of `scores`.

`HashMap` does not guarantee an encounter order and does not implement `SequencedMap`, so you cannot use `reversed()` to obtain a meaningful reverse order on a regular `HashMap`. When order is part of the data requirements, choose an implementation with a sequenced contract, such as `LinkedHashMap`.

## 7. Distinguishing reversed() from Collections.reverse() and a reversed copy

The following three approaches have different purposes and effects:

| Approach | Result | Modifies the original collection? |
|---|---|---|
| `list.reversed()` | Returns a view with reversed encounter order | Does not reverse the original data; the view shares data with the original |
| `Collections.reverse(list)` | Reverses the element order directly in the passed list | Yes, modifies the original list in place |
| Create a new list and reverse or collect from the view | Creates an independent result collection | Does not change the order of the original list |

Example using `reversed()`:

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C"));
List<String> view = original.reversed();

System.out.println(original); // [A, B, C]
System.out.println(view);     // [C, B, A]
```

Example using `Collections.reverse()`:

```java
import java.util.Collections;

List<String> original = new ArrayList<>(List.of("A", "B", "C"));
Collections.reverse(original);

System.out.println(original); // [C, B, A]
```

`Collections.reverse()` alters the order inside the passed list and does not return a view. It requires the list to be modifiable. Conversely, `reversed()` allows reading and operating on the reverse order through a view that respects the modifiability of the backing collection.

If an independent copy in reverse order is needed, you can collect from the view:

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C"));
List<String> copy = new ArrayList<>(original.reversed());

copy.add("D");

System.out.println(copy);     // [C, B, A, D]
System.out.println(original); // [A, B, C]
```

Here, `new ArrayList<>(...)` creates a copy. Structural changes on `copy` do not affect `original`.

## 8. Limitations and considerations when using a reversed view

**The view shares data.** Do not hold onto a view assuming it is a snapshot taken at the moment `reversed()` was called. If the original collection changes, the view observes the new state in reverse order. Likewise, modifications through the view affect the original collection.

**Modifiability depends on the backing collection.** `reversed()` does not guarantee that every mutating operation is supported. Optional operations such as add or remove may throw `UnsupportedOperationException` if the backing collection does not support them.

**Does not add thread safety.** The view does not create synchronization mechanisms or guarantee safety when multiple threads modify the collection concurrently. Follow the synchronization rules and modification constraints of the original implementation.

**Do not assume complexity or identity.** The API guarantees view semantics and reversed order; you should not infer that every implementation has the same operation cost or that `reversed().reversed()` must return the exact same object under `==` comparison. Reversing twice restores the encounter order to the original direction, but you should not rely on view object identity.

**The declared type must support the API.** `reversed()` belongs to the sequenced interfaces. A variable typed only as `Collection`, `Set`, or `Map` does not expose this method. Declare or convert data to an appropriate type with a sequenced contract; do not cast arbitrarily if the actual object does not implement that interface.

**A meaningful order must be guaranteed up front.** Use `reversed()` when the collection already has a defined encounter order. It only reverses the order provided by the implementation; it does not sort by value, does not create a chronological order, and does not replace sorting.

## 9. Choosing the right approach

| Need | Suitable approach |
|---|---|
| Iterate a list from back to front while keeping the original list | `list.reversed()` |
| Get the last element of a list as the first element | `list.reversed().getFirst()` or `list.getLast()` |
| Add/remove at the beginning of the reversed view | Use `addFirst`/`removeFirst` on the view; corresponds to the end of the original collection |
| Iterate an ordered set in reverse | `sequencedSet.reversed()` |
| Iterate mappings from back to front | `sequencedMap.reversed()` |
| Reverse the original list in place | `Collections.reverse(list)` |
| Obtain an independent reversed result | Create a new collection from `list.reversed()` |

When choosing, clearly determine whether you need a temporary perspective or a new data structure. A view is appropriate when accessing the same data in reverse; a copy is appropriate when you need a snapshot or want to modify the result without affecting the source.

## Conclusion

In Java 21, `reversed()` provides a view with reversed encounter order for `SequencedCollection`, `SequencedSet`, `SequencedMap`, and specialized types such as `List`. The view shares data with the backing collection, so changes are reflected bidirectionally; first/last operations also swap positions accordingly. Use a view when you need to traverse or operate in reverse order while working with the same collection, and create a separate copy when independent data is needed.

## References

- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API — SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html)
- [Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Java SE 21 API — List](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html)
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
