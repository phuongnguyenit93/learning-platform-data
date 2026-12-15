# Modifications Through a Reversed View and Impact on the Original Collection

In Java 21, `reversed()` on `SequencedCollection`, `SequencedSet`, `SequencedMap`, and `List` returns a view with an encounter order reversed relative to the original object. This view is backed by the original collection or map. Therefore, if the implementation supports modification operations, changes made through the reverse view are written to the original data; changes made on the original data are also visible through the view.

The key point to remember when working with a reverse view is that **reversing the access direction does not create an independent copy**. This affects add, remove, update, iterator, stream, subview operations, and collection mutability. The Sequenced Collections API was standardized in Java 21 via [JEP 431](https://openjdk.org/jeps/431).

## 1. A Reverse View Is a Perspective Backed by the Original Collection

Example with `List`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("A", "B", "C"));
List<String> reversed = original.reversed();

System.out.println(original); // [A, B, C]
System.out.println(reversed); // [C, B, A]
```

Both variables refer to two perspectives of the same data. `original` has encounter order `[A, B, C]`; `reversed` observes the same elements in the order `[C, B, A]`.

Changes through the reverse view are reflected in the original collection:

```java
reversed.set(0, "X");
System.out.println(original); // [A, B, X]
System.out.println(reversed); // [X, B, A]
```

`set(0, "X")` updates the first element of the view, which is the last element of the original list. No new element is created; the same data position is observed from two opposite directions.

The reverse direction is also true:

```java
original.set(0, "Y");
System.out.println(original); // [Y, B, X]
System.out.println(reversed); // [X, B, Y]
```

If elements are added or removed through `original`, the size and contents observed through `reversed` change accordingly. Calling `reversed()` on a reverse view produces a view in the original order; do not rely on two calls returning the exact same object, and instead rely on the contract regarding encounter order and the backing relationship.

## 2. Two-Ended Operations Through the View Affect the Opposite End of the Original

On a reverse view, the front and back are swapped relative to the original collection. Therefore, operations at the front of the view correspond to operations at the back of the original, and vice versa.

Assume the initial state:

```text
original: [A, B, C]
reversed: [C, B, A]
```

| Operation on `reversed` | Effect on `original` | Result on `original` |
| --- | --- | --- |
| `getFirst()` | Gets last element | `C` |
| `getLast()` | Gets first element | `A` |
| `addFirst("X")` | Adds to end | `[A, B, C, X]` |
| `addLast("Y")` | Adds to front | `[Y, A, B, C]` |
| `removeFirst()` | Removes last element | `[A, B]` |
| `removeLast()` | Removes first element | `[B, C]` |

Full example:

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C"));
List<String> reversed = original.reversed();

reversed.addFirst("X");
System.out.println(original); // [A, B, C, X]

reversed.addLast("Y");
System.out.println(original); // [Y, A, B, C, X]

String removed = reversed.removeFirst();
System.out.println(removed);  // X
System.out.println(original); // [Y, A, B, C]
```

`getFirst()`, `getLast()`, `removeFirst()`, and `removeLast()` throw `NoSuchElementException` if the collection is empty. `addFirst()` and `addLast()` are modification operations; they may throw `UnsupportedOperationException` if the collection or implementation does not support insertion at that position.

## 3. Index-Based Operations on `List.reversed()`

Because `List.reversed()` returns a `List`, you can use `get(index)`, `set(index, element)`, `add(index, element)`, `remove(index)`, and `subList()` on the reverse view. Indices are calculated according to the view's order, not the original collection's order.

For an original list with `n` elements and valid index `i`:

- `get(i)`, `set(i, x)`, and `remove(i)` on the view correspond to position `n - 1 - i` in the original list.
- `add(i, x)` on the view inserts before the element currently at position `i` of the view; the corresponding insertion position in the original list is `n - i`.

Example:

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C", "D"));
List<String> reversed = original.reversed(); // [D, C, B, A]

System.out.println(reversed.get(1)); // C

reversed.set(1, "X");
System.out.println(original); // [A, B, X, D]

reversed.add(1, "Y");
System.out.println(reversed); // [D, Y, X, B, A]
System.out.println(original); // [A, B, X, Y, D]

reversed.remove(0);
System.out.println(original); // [A, B, X, Y]
```

This indexing rule explains why `add(i, x)` does not use the `n - 1 - i` formula: adding inserts at a position between elements, whereas `get`, `set`, and `remove` operate on an existing element.

`subList(fromIndex, toIndex)` on a reverse view is also a view. If modifications are made through the sublist and that operation is supported, changes affect the reverse view and the original collection. Follow the `List.subList` rule: avoid structurally modifying the original list through another access path while using the sublist.

## 4. Other Modification Operations Also Write to the Original Data

A reverse view does not only reflect two-ended operations. Every modification operation supported by the view affects the backing collection according to the view's encounter order:

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C", "D"));
List<String> reversed = original.reversed(); // [D, C, B, A]

reversed.remove("C");
System.out.println(original); // [A, B, D]

reversed.replaceAll(String::toLowerCase);
System.out.println(original); // [a, b, d]

reversed.sort(String.CASE_INSENSITIVE_ORDER);
System.out.println(reversed); // [a, b, d]
System.out.println(original); // [d, b, a]
```

In the example, `remove` removes the element from the original, `replaceAll` updates each element of the original, and `sort` sorts according to the reverse view's order and thereby alters the encounter order seen from the original list.

Methods such as `clear()`, `removeIf()`, `removeAll()`, and `retainAll()` also modify the backing collection if the implementation supports those operations. Always interpret the called operation according to the view's order; the final result in the original collection may look different because the observation direction is reversed.

## 5. Impact Through Iterators and Streams

The iterator of a reverse view traverses elements in the reversed encounter order. If the iterator supports `remove()`, that operation removes the corresponding element from the original collection:

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C"));

var iterator = original.reversed().iterator();
while (iterator.hasNext()) {
    if (iterator.next().equals("B")) {
        iterator.remove();
    }
}

System.out.println(original); // [A, C]
```

Avoid structurally modifying the original collection through another access path while a reverse view's iterator is active. With fail-fast implementations, some modifications outside the iterator can cause the iterator to throw `ConcurrentModificationException`; fail-fast is only a best-effort detection mechanism, not a synchronization guarantee or a guarantee that every modification will be detected.

A stream created from a reverse view has the view's encounter order. Therefore, order-dependent operations such as `findFirst()`, `limit()`, and `skip()` start from the last element of the original collection. `toList()` creates an independent, unmodifiable result list; modifying the result list has no effect back on the source.

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C"));

String last = original.reversed().stream().findFirst().orElse("empty");
List<String> snapshot = original.reversed().stream().toList();

System.out.println(last);     // C
System.out.println(snapshot); // [C, B, A]
```

`stream()` does not create a snapshot at invocation time. Do not modify the source or reverse view while the stream pipeline is executing, unless there is an explicit contract for doing so. With parallel streams, `forEach()` does not guarantee acting in encounter order; use `forEachOrdered()` when reverse order is required by the program.

## 6. Impact with `SequencedSet`

`SequencedSet.reversed()` returns a `SequencedSet` view with reversed order while preserving element uniqueness. Adding or removing through the view is reflected in the original set if the implementation supports that operation.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

SequencedSet<String> original = new LinkedHashSet<>();
original.add("compile");
original.add("test");
original.add("package");

SequencedSet<String> reversed = original.reversed();
reversed.addFirst("deploy");

System.out.println(reversed); // [deploy, package, test, compile]
System.out.println(original); // [compile, test, package, deploy]
```

`addFirst(e)` and `addLast(e)` on a sequenced set obey `Set` uniqueness: if `e` is already present, it is moved to the front or back of the encounter order instead of creating a duplicate element. On a reverse view, moving an element to the front of the view corresponds to moving it to the back of the original set. Not all implementations support arbitrary positioning; `LinkedHashSet` supports `addFirst`/`addLast`, whereas `TreeSet` sorts by comparator and throws `UnsupportedOperationException` for arbitrary front/back positioning operations.

## 7. Impact with `SequencedMap`

`SequencedMap.reversed()` returns a reverse-ordered view backed by the original map. Changing values or order through the view affects the original map. The ordered views `sequencedKeySet()`, `sequencedValues()`, and `sequencedEntrySet()` also observe the reversed encounter order.

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String, Integer> original = new LinkedHashMap<>();
original.put("An", 8);
original.put("Binh", 9);
original.put("Chi", 10);

SequencedMap<String, Integer> reversed = original.reversed();
reversed.putFirst("Dung", 7);
reversed.put("An", 11);

System.out.println(reversed.sequencedKeySet()); // [Dung, Chi, Binh, An]
System.out.println(original); // {An=11, Binh=9, Chi=10, Dung=7}
```

`putFirst` on the reverse view positions the entry at the front of the view, which is the end of the original map. Updating the value for key `An` through the view also updates that key's mapping in the original map. Operations `firstEntry`, `lastEntry`, `pollFirstEntry`, and `pollLastEntry` are also interpreted in the view's encounter order; poll operations remove the corresponding mapping from the original map.

Map views are also backed by the map. For example, removing a key through `reversed.sequencedKeySet()` removes the corresponding mapping from the original map if the operation is supported. Do not call `stream()` directly on a `SequencedMap`; stream one of its sequenced views instead.

## 8. Mutability, Unmodifiable Views, and Snapshots

`reversed()` does not change the mutability of a collection. If the original collection supports modification operations, the reverse view can support the same operations; if the original collection is unmodifiable, modification operations through the reverse view will fail.

Example with an unmodifiable collection:

```java
import java.util.List;

List<String> fixed = List.of("A", "B", "C");
List<String> reversed = fixed.reversed();

System.out.println(reversed); // [C, B, A]
reversed.addFirst("X");       // UnsupportedOperationException
```

If an unmodifiable wrapper is placed around a mutable collection, the wrapper and its reverse view disallow modifications through the view, yet can still reflect changes made on the backing collection through another reference:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>(List.of("A", "B", "C"));
List<String> protectedView = Collections.unmodifiableList(backing.reversed());

backing.add("D");
System.out.println(protectedView); // [D, C, B, A]
// protectedView.add("X"); // UnsupportedOperationException
```

`protectedView` prevents callers from modifying through that view itself, but it is not an independent snapshot. To obtain an unmodifiable copy detached from the source, use `List.copyOf()`:

```java
List<String> snapshot = List.copyOf(backing.reversed());
```

`List.copyOf()` creates an unmodifiable list in the encounter order at call time and throws `NullPointerException` if the source contains a `null` element. If a mutable copy is needed or `null` must be preserved, use `new ArrayList<>(backing.reversed())`.

| Creation approach | Reflects changes from backing collection? | Modifiable through result? |
| --- | --- | --- |
| `original.reversed()` | Yes | Yes, if the backing collection supports the corresponding operation. |
| `Collections.unmodifiableList(original.reversed())` | Yes | Not through the wrapper. |
| `List.copyOf(original.reversed())` | No | No. |
| `new ArrayList<>(original.reversed())` | No | Yes. |

## 9. Synchronization and Safety When Sharing

A reverse view does not automatically add synchronization to a collection. If multiple threads access the backing collection concurrently, follow the synchronization policy of the original implementation. Do not treat creating a reverse view as a way to make a collection thread-safe.

While iterating a view, avoid structurally modifying the backing collection from another reference. If elements need to be removed during iteration, use `Iterator.remove()` when supported by the iterator. If additions or structural changes are needed, finish the traversal before making changes, or choose a collection with an appropriate concurrency contract.

For `Collections.synchronizedList`, the API documentation requires synchronizing on the list wrapper when iterating via iterator, spliterator, or stream. When using the reverse view of this wrapper, maintain the synchronization mechanism specified by the wrapper's documentation and do not assume the reverse view creates a new lock that is safe for all accesses.

## 10. Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Thinking `reversed()` creates a copy | The API returns a view backed by the original collection. | Use `new ArrayList<>(view)` or `List.copyOf(view)` if a snapshot is needed. |
| Modifying the view and seeing the original collection change | Both perspectives share data. | This is expected behavior; use a copy if independence is needed. |
| Calling `addFirst()` on the view and seeing the element appear at the end of the original list | Front of the view corresponds to back of the original. | Translate front/back according to the view's direction. |
| Indices on the reverse list give unexpected results | Indices are computed from the start of the view. | Use `n - 1 - i` for element access and `n - i` for insertion position. |
| Reverse view does not allow adding or removing | The original collection or specific operation does not support modification. | Check mutability and the implementation's contract. |
| Unmodifiable wrapper still changes when source changes | The wrapper forbids modification through the wrapper, yet remains a live view of the backing collection. | Create a snapshot with `List.copyOf()` if independence is needed. |
| Iterator throws `ConcurrentModificationException` | The collection was structurally modified outside the iterator during traversal. | Use `iterator.remove()` if appropriate, or modify after traversal completes. |
| Thinking a reverse view makes a collection thread-safe | Views do not alter the synchronization policy of the backing collection. | Use proper synchronization or an appropriate concurrent collection. |

## 11. Official References

- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): reverse-ordered view contract, backing relationship, and two-ended operations.
- [Java SE 21 API — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): `List.reversed()` behavior, indexing, and list operations.
- [Java SE 21 API — `SequencedSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html): ordering, uniqueness, and element positioning operations.
- [Java SE 21 API — `SequencedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html): reverse view, map views, and two-ended operations.
- [Java SE 21 API — `Collections`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html): unmodifiable wrappers and synchronized wrappers.
- [Java SE 21 API — `Stream`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html): encounter order, `findFirst`, `forEachOrdered`, and `toList()`.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): design goals and Sequenced Collections API in Java 21.
