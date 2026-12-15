# Impact of reversed on iterators, streams, and two-ended operations

In Java 21, `SequencedCollection.reversed()` returns a **view with the reversed encounter order** of the original collection. This view is backed by the original collection: changes seen through the view are reflected in the original collection and vice versa. Therefore, `reversed()` is very useful when you need to traverse or operate from back to front while keeping a single shared data source.

The impact of a reversed view is evident in three places: iterators follow the new order, streams receive the new encounter order, and operations at both ends map to the opposite end of the original collection. This is a standard Java 21 API belonging to [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431).

## 1. `reversed()` creates a view, it does not reverse the original data

`SequencedCollection<E>` defines the method:

```java
SequencedCollection<E> reversed();
```

For `List`, the method is overridden with return type `List<E>`; for `SequencedSet`, the return type is `SequencedSet<E>`. The returned view has the opposite encounter order of the original collection.

```java
import java.util.ArrayList;
import java.util.List;

List<String> tasks = new ArrayList<>(List.of("compile", "test", "package"));
List<String> reverseView = tasks.reversed();

System.out.println(tasks);       // [compile, test, package]
System.out.println(reverseView); // [package, test, compile]
```

The original collection still has the order `compile`, `test`, `package`. Only the perspective through `reverseView` is reversed. `reversed()` does not require creating an independent collection containing copies of the elements.

The view is backed by the original collection:

```java
reverseView.addFirst("deploy");

System.out.println(reverseView); // [deploy, package, test, compile]
System.out.println(tasks);       // [compile, test, package, deploy]
```

Changes through the view modify the original collection. Similarly, modifying the original collection will be reflected when reading the view. Calling `reversed()` on a reversed view returns a view in the original direction, per the API contract.

Do not confuse a view with a reversed copy. If you need an independent result to process or store, create a new collection from the view:

```java
List<String> reversedCopy = new ArrayList<>(tasks.reversed());
```

`reversedCopy` is a separate collection. Subsequent changes to `tasks` or its view do not automatically update this copy.

## 2. Impact on `iterator()` and loops

An iterator obtained from the reverse view traverses according to the view's encounter order—that is, from the last element of the original collection to the first element:

```java
List<String> tasks = new ArrayList<>(List.of("compile", "test", "package"));

for (String task : tasks.reversed()) {
    System.out.println(task);
}
```

Output:

```text
package
test
compile
```

The `for-each` loop uses the iterator of the traversed expression. Because the expression is the reverse view, the loop automatically receives the reverse order without computing indices or altering the original list's order.

### Iterators and removal operations

If the collection's iterator supports `remove()`, an iterator obtained from the reverse view can also remove the current element from the backing collection according to the implementation's contract:

```java
List<String> tasks = new ArrayList<>(List.of("compile", "test", "package"));

var iterator = tasks.reversed().iterator();
while (iterator.hasNext()) {
    String task = iterator.next();
    if (task.equals("test")) {
        iterator.remove();
    }
}

System.out.println(tasks); // [compile, package]
```

The element `test` is removed from the original collection because the reverse view is backed by `tasks`. Calling `remove()` still depends on the collection's modifiability; an iterator on a collection that does not support removal may throw `UnsupportedOperationException`.

Do not structurally modify the original collection through another access path while an iterator of the reverse view is active. With fail-fast implementations, structural modification outside the iterator is usually detected with `ConcurrentModificationException`; however, fail-fast is only a best-effort error-detection mechanism, not a synchronization guarantee or a guarantee to detect all modifications.

### `ListIterator` on the reverse view

Because `List.reversed()` returns a `List`, you can obtain a `ListIterator` on that view. Indices and traversal directions are interpreted according to the reversed list:

```java
List<String> tasks = new ArrayList<>(List.of("compile", "test", "package"));
List<String> reverseView = tasks.reversed();

var iterator = reverseView.listIterator();
System.out.println(iterator.next()); // package
System.out.println(iterator.next()); // test
System.out.println(iterator.previous()); // test
```

The iterator starts before the first element of the reverse view. Thus, the first `next()` returns the last element of the original list. `previous()` moves backward in the view's order, which means moving from the beginning toward the end of the original collection.

## 3. Impact on `stream()` and encounter order

A stream created from the reverse view inherits the view's encounter order. For an ordered collection, `reversed().stream()` processes elements in the opposite order of a stream created from the original collection:

```java
List<String> tasks = new ArrayList<>(List.of("compile", "test", "package"));

List<String> result = tasks.reversed()
        .stream()
        .map(String::toUpperCase)
        .toList();

System.out.println(result); // [PACKAGE, TEST, COMPILE]
```

Operations that depend on encounter order also count from the start of the reverse view:

```java
String first = tasks.reversed().stream().findFirst().orElse("empty");
List<String> firstTwo = tasks.reversed().stream().limit(2).toList();
List<String> afterFirst = tasks.reversed().stream().skip(1).toList();
```

With the initial data `[compile, test, package]`:

- `findFirst()` returns `package`, which is the last element of the original collection.
- `limit(2)` takes `package` and `test`.
- `skip(1)` skips `package`, leaving `test` and `compile`.

`findAny()` makes no guarantee to pick the first element in encounter order; do not use it when you need the last element of the original collection. If you require the first element in the reverse direction, use `findFirst()` on the reverse view.

### Sequential and parallel streams

A stream from the reverse view remains an ordered stream if the source has an encounter order. With sequential streams, ordered operations follow this encounter order. With parallel streams, if actions must be observed in the exact reverse order, use `forEachOrdered()`:

```java
tasks.reversed()
        .parallelStream()
        .forEachOrdered(System.out::println);
```

`forEach()` on a parallel stream does not guarantee executing the action in encounter order. If order matters, do not replace `forEachOrdered()` with `forEach()`.

Operations such as `sorted()` can establish a new encounter order via a comparator; `unordered()` removes the encounter order constraint. After these operations, you should not assume the result still retains the initial reversed order. `toList()` creates a result list according to the stream's encounter order; that result list is independent of the reverse view and is unmodifiable.

A stream is not a data copy created immediately when `stream()` is called. A stream pipeline executes when a terminal operation runs. Avoid modifying the original collection or the reverse view while the pipeline is executing; this constitutes interference with the data source and results may be undefined under the stream contract.

## 4. Mapping two-ended operations

On a reverse view, the concepts of first and last are swapped relative to the original collection. Therefore, an operation at the beginning of the view corresponds to an operation at the end of the original collection, and vice versa.

Suppose the original collection has encounter order:

```text
original:    [A, B, C]
reversed:    [C, B, A]
```

Two-ended methods map as follows:

| Operation on reverse view | Equivalent on original collection | Meaning |
| --- | --- | --- |
| `getFirst()` | `getLast()` | Retrieves the last element of the original. |
| `getLast()` | `getFirst()` | Retrieves the first element of the original. |
| `addFirst(x)` | `addLast(x)` | Adds `x` to the end of the original. |
| `addLast(x)` | `addFirst(x)` | Adds `x` to the beginning of the original. |
| `removeFirst()` | `removeLast()` | Removes the last element of the original. |
| `removeLast()` | `removeFirst()` | Removes the first element of the original. |

Example with `List`:

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C"));
List<String> reversed = original.reversed();

System.out.println(reversed.getFirst()); // C
System.out.println(reversed.getLast());  // A

reversed.addFirst("X");
System.out.println(original); // [A, B, C, X]

reversed.addLast("Y");
System.out.println(original); // [Y, A, B, C, X]

System.out.println(reversed.removeFirst()); // X
System.out.println(original);                // [Y, A, B, C]

System.out.println(reversed.removeLast()); // Y
System.out.println(original);               // [A, B, C]
```

This mapping makes it easy to write algorithms from a first/last perspective without manually converting indices. Remember that `addFirst` and `addLast` are optional operations depending on the implementation; if the collection does not support insertion at the requested position, they may throw `UnsupportedOperationException`. For instance, a collection whose order is determined by a comparator may not allow arbitrary insertion at the beginning or end.

Retrieval and removal operations at both ends also have rules for empty collections: `getFirst()`, `getLast()`, `removeFirst()`, and `removeLast()` throw `NoSuchElementException` when there are no elements. If a collection can be empty, check `isEmpty()` beforehand or choose error handling appropriate to your application's contract.

## 5. Impact on `SequencedSet`

`SequencedSet` combines `Set` semantics with an encounter order accessible from both ends. `reversed()` returns a `SequencedSet` view in reverse order while preserving element uniqueness.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

SequencedSet<String> steps = new LinkedHashSet<>();
steps.add("compile");
steps.add("test");
steps.add("package");

SequencedSet<String> reverseSteps = steps.reversed();
System.out.println(reverseSteps); // [package, test, compile]
```

The iterator and stream of `reverseSteps` traverse in the order `package`, `test`, `compile`. The `getFirst()`/`getLast()` and `removeFirst()`/`removeLast()` operations also swap ends just as with `SequencedCollection`.

`addFirst()` and `addLast()` still obey `Set` uniqueness rules: if the element is already present, it is moved to the corresponding first or last position instead of being added a second time. Support for inserting at the beginning/end depends on the implementation. For example, `LinkedHashSet` supports these operations; `TreeSet` orders elements by comparator, so it does not support arbitrary positioning and throws `UnsupportedOperationException` when `addFirst()` or `addLast()` is called.

## 6. Impact on `SequencedMap`

`SequencedMap` is not a `Collection`, so `stream()` cannot be called directly on a map. However, `SequencedMap.reversed()` also creates a reverse-ordered view. The ordered views of the map—such as `sequencedKeySet()`, `sequencedValues()`, and `sequencedEntrySet()`—can be iterated or streamed in reverse order:

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);
scores.put("Chi", 10);

SequencedMap<String, Integer> reverseScores = scores.reversed();

System.out.println(reverseScores.sequencedKeySet()); // [Chi, Binh, An]
reverseScores.sequencedEntrySet().stream()
        .forEachOrdered(System.out::println);
```

The reversed view of the map is backed by the original map, so modifying the map through the view reflects in the original map. First/last operations on the map also swap sides accordingly: `firstEntry()` on the reversed view corresponds to the last entry of the original map; `putFirst()` on the reversed view positions the entry at the end of the original map. Specific map operations also obey the key and implementation rules of the map.

## 7. Modifiability limits and traversal safety

`reversed()` provides another perspective on the same data. It does not turn a mutable collection into an immutable one or vice versa:

- If the original collection allows modification and the corresponding operation is supported, the reverse view can reflect those changes.
- If the original collection is unmodifiable, mutating operations through the reverse view can also throw `UnsupportedOperationException`.
- If a specific operation is not supported by the implementation, do not assume all two-ended operations work merely because `reversed()` returns a view.
- Do not structurally modify the backing collection from another thread or access path while iterating over the view, unless the implementation has an explicit concurrency contract.

If you need a stable result for long-term processing, create an explicit copy:

```java
List<String> snapshot = List.copyOf(tasks.reversed());
```

`List.copyOf()` creates an unmodifiable list containing the elements in the encounter order at the time of copying; it is no longer a view linked to `tasks` and will throw `NullPointerException` if the source contains a `null` element. If you need a mutable copy or need to preserve `null` elements, use `new ArrayList<>(tasks.reversed())`.

## 8. Common errors

| Symptom | Cause | How to handle |
| --- | --- | --- |
| Thinking `reversed()` reverses the original collection directly | The method returns a reverse view backed by the original collection. | Use the view to read/operate in reverse; create a copy if independent data is needed. |
| Iterating the reverse view expecting the original's first element to appear first | Iterators follow the encounter order of the view. | Remember that the original's last element is the view's first element. |
| `findFirst()` returns the last element of the original collection | `findFirst()` takes the first element according to the source stream's encounter order. | This is the expected behavior of a reverse view; use the original stream if you need the original first element. |
| Parallel `forEach()` prints out of reverse order | `forEach()` does not guarantee encounter order in parallel streams. | Use `forEachOrdered()` if observable order is required. |
| Changes through the view also change the original collection | The view and the original collection share backing data. | Create a copy with `new ArrayList<>(view)` or `List.copyOf(view)` if isolation is required. |
| `addFirst()`/`addLast()` throws `UnsupportedOperationException` | The implementation does not support insertion at ends or the collection disallows modification. | Check the contract and modifiability of the implementation in use. |
| Calling `getFirst()` or `removeFirst()` on an empty collection | These operations require the collection to have elements. | Check `isEmpty()` beforehand or handle `NoSuchElementException`. |
| Modifying the original collection while a reverse iterator is running | The iterator may be invalidated; fail-fast is only best-effort. | Use `iterator.remove()` if supported or finish the iteration before modifying the collection. |

## 9. Official references

- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): contract for reverse-ordered views, encounter order, and two-ended operations.
- [Java SE 21 API — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): return type and behavior of `List.reversed()`.
- [Java SE 21 API — `SequencedSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html): reverse view and element-positioning operations of sequenced sets.
- [Java SE 21 API — `SequencedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html): reverse view, ordered views, and two-ended map operations.
- [Java SE 21 API — `Stream`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html): encounter order, `findFirst`, `forEachOrdered`, parallel streams, and operations that lose or alter ordering.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): design goals and sequenced collections APIs introduced in Java 21.
