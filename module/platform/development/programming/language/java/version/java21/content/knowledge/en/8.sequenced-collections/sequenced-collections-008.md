# Optional operations and `UnsupportedOperationException`

## 1. Sequenced Collections does not mean modifiable collections

Java 21 introduces the `SequencedCollection`, `SequencedSet`, and `SequencedMap` interfaces to describe collections that have a clear **encounter order** and support accessing elements at both ends according to that order. These interfaces provide operations such as `getFirst()`, `getLast()`, `addFirst()`, `addLast()`, `removeFirst()`, `removeLast()`, or `putFirst()` and `putLast()`.

The fact that an object implements `SequencedCollection` or `SequencedMap` only indicates that it has an order and provides an ordered API. It **does not guarantee that every mutating operation is supported**. An implementation may allow reading while disallowing adding, removing, or repositioning elements. This is why Java Collections APIs use the concept of an *optional operation*.

For example, both a modifiable `ArrayList` and a list created by `List.of(...)` are `List` instances, and thus also `SequencedCollection` instances. However, they have different mutability capabilities:

```java
List<String> editable = new ArrayList<>(List.of("A", "B"));
editable.addFirst("START"); // Supported

List<String> readOnly = List.of("A", "B");
readOnly.addFirst("START"); // Throws UnsupportedOperationException
```

To use first/last operations properly, check the contract of the concrete implementation rather than looking only at the interface type.

## 2. What is an optional operation?

An optional operation is an operation that an interface contract allows an implementation not to support. If unsupported, the implementation can throw `UnsupportedOperationException` (UOE) when a caller requests that operation.

In the Collections Framework, mutating operations are typically optional operations. For example, on `Collection`, there are `add`, `remove`, `addAll`, `removeAll`, `retainAll`, `clear`, and removal through an iterator. With the sequenced interfaces, the additional operations that modify order or content at both ends can also be optional operations.

| Interface | Operations that may be optional | Meaning |
|---|---|---|
| `SequencedCollection` | `addFirst`, `addLast`, `removeFirst`, `removeLast` | Add or remove elements at the beginning/end of encounter order |
| `SequencedSet` | `addFirst`, `addLast`, and inherited removal operations | Add/remove elements affecting the set and its order |
| `SequencedMap` | `putFirst`, `putLast`, `pollFirstEntry`, `pollLastEntry` | Add/update entries at the beginning/end or retrieve and remove entries at both ends |
| Collection views | `add`, `remove`, `clear`, `Iterator.remove`, and other mutating operations | Depends on whether the view allows modifying the backing collection |

Not every method in these interfaces is an optional operation. Query methods such as `getFirst()`, `getLast()`, `firstEntry()`, and `lastEntry()` do not mutate the collection. They normally return the first or last element/entry; if the collection is empty, `getFirst()` and `getLast()` throw `NoSuchElementException`, whereas `firstEntry()` and `lastEntry()` on `SequencedMap` return `null`.

## 3. What does `UnsupportedOperationException` indicate?

`UnsupportedOperationException` is an unchecked exception in Java that extends `RuntimeException`. It indicates that the target object does not support the requested operation. Because it is an unchecked exception, methods do not need to declare UOE in `throws` and callers are not required to catch it.

Example:

```java
SequencedCollection<String> values = List.of("first", "second");

System.out.println(values.getFirst()); // first
values.addLast("third");               // UnsupportedOperationException
```

Reading elements remains valid; adding elements is not supported by this unmodifiable list. UOE does not mean the entire object is unusable—only that the specific operation is unsupported by the implementation.

### 3.1. Distinguishing UOE from data-state exceptions

Do not confuse UOE with other exceptions:

| Exception | Typical meaning | Example |
|---|---|---|
| `UnsupportedOperationException` | Implementation does not support the operation | Calling `addFirst` on a sequenced collection that disallows addition |
| `NoSuchElementException` | No element to retrieve/remove for an operation requiring an existing element | Calling `getFirst()` on an empty collection |
| `NullPointerException` | `null` input is not accepted by the implementation | Adding a `null` key or element to a collection that disallows null |
| `ClassCastException` | Value type is incompatible with the collection's type constraints | Adding an incompatible object to a collection with runtime type checking |

A collection may support `removeFirst()` yet throw `NoSuchElementException` when empty. Another collection may not support removal and throw UOE for that operation. Because the causes differ, the handling differs as well.

## 4. Mutability of `SequencedCollection`

`SequencedCollection` adds first/last methods for ordered collections:

- `getFirst()` and `getLast()` read elements at both ends.
- `addFirst(element)` and `addLast(element)` add elements at both ends if supported by the implementation.
- `removeFirst()` and `removeLast()` retrieve and remove elements at both ends if supported by the implementation.
- `reversed()` returns a view with reversed encounter order.

Example with a modifiable list:

```java
List<String> tasks = new ArrayList<>(List.of("review", "build"));

tasks.addFirst("prepare");
tasks.addLast("release");

System.out.println(tasks);           // [prepare, review, build, release]
System.out.println(tasks.getFirst()); // prepare
System.out.println(tasks.getLast());  // release

String first = tasks.removeFirst();
String last = tasks.removeLast();
```

The operations above modify the list's contents. With an implementation that does not support addition or removal, the corresponding method may throw UOE.

### 4.1. First/last operations are not necessarily supported uniformly

Whether each operation is supported depends on the collection structure. For example, `SortedSet` is a sequenced set, but its order is determined by natural ordering or a comparator. Callers cannot force an element to the beginning/end if doing so violates the sorted order. Therefore, `addFirst()` and `addLast()` are provided on `SortedSet` as unsupported operations that throw UOE.

```java
SequencedSet<Integer> sorted = new TreeSet<>();
sorted.add(10); // Supported
sorted.add(5);  // Supported; order is still decided by the comparator

sorted.addFirst(20); // UnsupportedOperationException
sorted.addLast(30);  // UnsupportedOperationException
```

`TreeSet` still allows adding/removing per the `Set` contract, but it does not let callers control first/last positions contrary to the sorted order. This is an example of an implementation supporting some mutating operations while rejecting others.

## 5. Optional operations on `SequencedMap`

`SequencedMap` provides an API for working with entries at the beginning/end of encounter order:

- `firstEntry()` and `lastEntry()` read the first/last entry without removing it.
- `pollFirstEntry()` and `pollLastEntry()` retrieve and remove the first/last entry if the implementation supports removal.
- `putFirst(key, value)` and `putLast(key, value)` place an entry at the beginning/end if the implementation supports order control.
- `reversed()` creates a map view with reversed entry order.
- `sequencedKeySet()`, `sequencedValues()`, and `sequencedEntrySet()` provide the corresponding ordered views.

Example with `LinkedHashMap`:

```java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();

scores.putLast("An", 8);
scores.putLast("Binh", 9);
scores.putFirst("Chi", 10);

System.out.println(scores.firstEntry()); // Chi=10
System.out.println(scores.lastEntry());  // Binh=9

var reverseView = scores.reversed();
System.out.println(reverseView);         // Binh, An, Chi

var removed = scores.pollFirstEntry();   // Retrieves and removes Chi=10
```

`LinkedHashMap` maintains encounter order and supports operations that position entries at both ends. Conversely, `SortedMap` determines order by a comparator or natural ordering; `putFirst()` and `putLast()` are unsupported because they would run counter to the defined order.

```java
SequencedMap<String, Integer> sortedMap = new TreeMap<>();
sortedMap.put("B", 2); // Supported
sortedMap.put("A", 1); // Supported; ordered by key

sortedMap.putFirst("Z", 26); // UnsupportedOperationException
sortedMap.putLast("C", 3);   // UnsupportedOperationException
```

Normal `put` operations remain supported. Only operations that intentionally try to place an entry at a first/last position against the sorted order are rejected.

## 6. `reversed()` is a view, not an independent copy

`reversed()` returns a view whose encounter order is the reverse of the original collection or map. It does not create a new copy by default. Supported modifications through the view can affect the backing collection and vice versa.

```java
List<String> original = new ArrayList<>(List.of("A", "B", "C"));
var reversed = original.reversed();

System.out.println(reversed); // [C, B, A]

reversed.addFirst("D");
System.out.println(original); // [A, B, C, D]
```

`addFirst("D")` on the reversed view corresponds to adding at the end of the original collection. If the backing collection does not support the add operation, the reversed view cannot make that operation supported either.

For maps, `reversed()` is also a view with reversed entry order. `putFirst` on the reversed view corresponds to placing the entry at the end of the original map if the implementation supports that operation.

Do not treat `reversed()` as an immutable snapshot mechanism. If you need an independent copy, create a new collection from the view and explicitly choose whether it is modifiable.

## 7. Unmodifiable collections and rejected operations

Java provides factories such as `List.of(...)`, `Set.of(...)`, `Map.of(...)`, `List.copyOf(...)`, and wrappers in `Collections` to create collections that cannot be modified through the returned API. Java 21 adds wrappers for the sequenced interfaces, such as `Collections.unmodifiableSequencedCollection(...)`, `Collections.unmodifiableSequencedSet(...)`, and `Collections.unmodifiableSequencedMap(...)`.

Example:

```java
List<String> source = new ArrayList<>(List.of("draft", "published"));
SequencedCollection<String> view =
        Collections.unmodifiableSequencedCollection(source);

System.out.println(view.getFirst()); // draft
view.addLast("archived");           // UnsupportedOperationException
```

The wrapper allows reading through the view while rejecting operations that mutate the collection through that view.

### 7.1. Unmodifiable view vs. immutable value

These two concepts are related but not identical:

| Kind | Characteristics | Examples |
|---|---|---|
| Unmodifiable view | Cannot be modified through the view; changes to the backing collection may still be visible | `Collections.unmodifiableSequencedCollection(source)` |
| Unmodifiable collection created from factory/copy | Provides no way to structurally modify the collection through the returned API; no caller-held backing collection updates it | `List.of(...)`, `List.copyOf(...)` |

Example of a view reflecting changes from the backing collection:

```java
List<String> source = new ArrayList<>(List.of("A", "B"));
SequencedCollection<String> view =
        Collections.unmodifiableSequencedCollection(source);

source.addFirst("START");
System.out.println(view); // [START, A, B]
```

The view prevents callers from adding or removing elements through `view`, yet the owner can still mutate `source`. Thus, if state must be protected from all external modifications, access to the backing collection must also be controlled.

In addition, unmodifiable collections typically only guarantee that the collection structure cannot be changed through its API. If the contained elements are mutable objects, the state of those elements can still change. This is shallow immutability, not deep immutability of the entire object graph.

## 8. How to handle `UnsupportedOperationException`

When receiving a `SequencedCollection` or `SequencedMap` from other code, you cannot rely solely on the interface type to conclude that mutating operations will succeed. There are several safe design approaches:

1. **Specify the input contract clearly**: if a method needs to add/remove elements, clearly document that the passed collection must support the corresponding operations.
2. **Create a modifiable copy when private ownership is needed**: use `new ArrayList<>(source)` or `new LinkedHashMap<>(source)` and mutate the copy.
3. **Return an unmodifiable type when only providing read-only data**: use `List.copyOf`, `Collections.unmodifiableSequencedCollection`, or the corresponding wrapper.
4. **Use a structure suited to the ordering**: if you need first/last control, choose an implementation supporting updatable order such as `ArrayList`, `LinkedList`, `LinkedHashSet`, or `LinkedHashMap`; if you need sorted order, use `TreeSet`/`TreeMap` and do not call first/last positioning operations.
5. **Do not use exceptions to probe capability**: understand the implementation's contract and design the API around mutability requirements up front.

Example of creating a modifiable copy before adding an element:

```java
static <E> List<E> withMarker(SequencedCollection<E> input, E marker) {
    List<E> result = new ArrayList<>(input);
    result.addFirst(marker);
    return result;
}
```

This method does not attempt to modify the collection passed by the caller. It creates a new, privately owned list and adds the marker at the beginning. This approach is appropriate when an API only needs to produce a new result and is not required to update the source collection.

### 8.1. Should you catch `UnsupportedOperationException`?

Only catch UOE when the program has a valid fallback for the case where the implementation does not support the operation. For example, an adapter might fall back to creating a copy if in-place mutation is purely an optimization. Do not catch UOE broadly and ignore it, because a critical operation may have failed to run and leave program state inconsistent.

```java
// Avoid: hiding a failed update.
try {
    collection.addLast(value);
} catch (UnsupportedOperationException ignored) {
    // Ignoring this makes callers assume value was added.
}
```

If the operation is mandatory, let the error propagate or switch to a well-defined strategy, such as creating and returning a new copy.

## 9. Things to check before calling an operation

| Question | Reason |
|---|---|
| Does the collection have a clear encounter order? | First/last operations depend on that order |
| Does the implementation support add/remove? | Mutator methods may be optional operations |
| Is the order fixed by a comparator? | `SortedSet`/`SortedMap` do not allow forcing arbitrary first/last positions |
| Is the object a mutable collection, an unmodifiable view, or an unmodifiable collection? | Determines which operations can succeed and whether changes reflect through views |
| Is the collection shared across multiple components? | Mutations can affect other callers; clear ownership and synchronization must be defined |
| Is the collection empty? | Methods requiring elements such as `getFirst`/`removeFirst` may throw `NoSuchElementException` |

Do not infer mutability solely from `SequencedCollection`, `SequencedSet`, or `SequencedMap`. Rely on the contract of the actual implementation, wrapper, and view in use.

## 10. Official references

- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): first/last operations, `reversed()`, and optional operations.
- [Java SE 21 API — `SequencedSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html): sequenced set and positioning operations.
- [Java SE 21 API — `SequencedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html): first/last entry operations and sequenced views.
- [Java SE 21 API — `SortedSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html) and [`SortedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedMap.html): unsupported first/last operations when order is determined by sorting.
- [Java SE 21 API — `Collections`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html): unmodifiable wrappers for sequenced collections, sets, and maps.
- [Java SE 21 API — `UnsupportedOperationException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/UnsupportedOperationException.html): meaning of the exception when an operation is not supported.

When using Sequenced Collections, clearly distinguish query operations from mutating operations. The interfaces provide a unified way to work with order, whereas the ability to add, remove, or move elements depends on the implementation. `UnsupportedOperationException` is the signal that a specific operation is not supported; design contracts and collection ownership explicitly to avoid relying on unguaranteed mutability.
