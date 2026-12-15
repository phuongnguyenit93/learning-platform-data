# Encounter order and the need for two-ended collection access

When working with a collection, element order can be an important part of the business logic. A task list needs to preserve execution order, a user set needs to maintain insertion order, and a queue needs to process elements at both ends. Before Java 21, ordered collection types provided different ways to access both ends, making shared code difficult to express through a unified abstraction.

Java 21 adds `SequencedCollection` and related interfaces to model collections that have a well-defined encounter order and support operations at both ends. This design makes it explicit in source code that element order is meaningful, while providing a common set of operations to read, add, remove, and view a collection in reverse order.

## Learning Objectives

After this lesson, you will be able to:

- Explain encounter order and distinguish it from sorted order or arbitrary order.
- Identify collection types that fit `SequencedCollection`.
- Understand why a common abstraction is needed for operations at the beginning and end of a collection.
- Use two-ended access operations and reversed views in Java 21 examples.
- Recognize the limitations of unmodifiable collections and collections whose order is determined by a comparator.

## 1. What is encounter order?

Encounter order is the order in which elements are traversed when a program iterates over a collection, such as with an enhanced `for` loop, an iterator, or stream operations that preserve encounter order such as `forEachOrdered`. For a collection with a defined encounter order, the program can predict which element is encountered earlier and which is encountered later.

Encounter order is not necessarily the order in which elements were added. It depends on the contract of the collection type:

| Collection type | Encounter order | Examples |
|---|---|---|
| List | Positional order of elements in the list | `ArrayList`, `LinkedList` |
| Deque | From the front of the deque to the back of the deque | `ArrayDeque`, `LinkedList` |
| Linked hash set | Linked order maintained by the set upon insertion | `LinkedHashSet` |
| Sorted set | Order determined by natural ordering or a comparator | `TreeSet` |
| Standard hash set | No guarantee of a stable encounter order | `HashSet` |

For example, `LinkedHashSet` maintains insertion order, whereas `TreeSet` maintains sorted order. Both have a well-defined traversal order, but the meaning of that order differs. With `HashSet`, a program should not rely on the order returned by its iterator because the contract of this type does not guarantee a specific encounter order.

Encounter order is useful when traversal order affects results or user experience, for example:

- Displaying processing steps in the exact sequence.
- Traversing events in the order they were recorded.
- Retrieving the first or last element of an ordered collection.
- Processing a queue from the front or the back depending on the strategy.
- Creating a reversed view without manually copying and reversing each element.

## 2. Why do we need an abstraction for both ends of a collection?

Collection types with encounter order already existed, but their capabilities for operating on both ends were inconsistent. `Deque` had methods such as `addFirst`, `addLast`, `getFirst`, and `removeLast`; `List` had index-based access; `SortedSet` had methods to get the smallest and largest elements according to sorted order. These abstractions addressed closely related needs with different APIs.

This caused inconvenience when a method wanted to accept multiple ordered collection types but only needed common operations such as:

- Reading the first and last elements.
- Adding an element at the beginning or end when supported by the concrete type.
- Removing the first or last element when the collection is modifiable.
- Traversing in the reverse direction.

If a parameter only has type `Collection<E>`, the type contract does not allow calling two-ended operations directly. If `List<E>` is used, the method cannot accept a `LinkedHashSet<E>` even though that set also has an encounter order. If `Deque<E>` is used, the method is restricted to deque structures.

`SequencedCollection<E>` solves this problem by directly representing the shared characteristic: a collection with a defined encounter order and standard operations for working with both ends. It does not require the collection to support random access by index.

## 3. The Sequenced Collections interface hierarchy in Java 21

Java 21 adds three core sequenced interfaces:

```mermaid
classDiagram
    Collection <|-- SequencedCollection
    SequencedCollection <|-- List
    SequencedCollection <|-- Deque
    SequencedCollection <|-- SequencedSet
    Set <|-- SequencedSet
    SequencedSet <|-- SortedSet
    Map <|-- SequencedMap
    class SequencedCollection {
      +addFirst(E)
      +addLast(E)
      +getFirst()
      +getLast()
      +removeFirst()
      +removeLast()
      +reversed()
    }
```

Key relationships:

- `List<E>` extends `SequencedCollection<E>`, because lists have positional order.
- `Deque<E>` extends `SequencedCollection<E>`, because deques have a front and a back.
- `SequencedSet<E>` extends both `SequencedCollection<E>` and `Set<E>`, because a sequenced set has an encounter order and contains no duplicate elements according to `Set` rules.
- `SortedSet<E>` extends `SequencedSet<E>`, because sorted order is also a well-defined encounter order.
- `SequencedMap<K, V>` is the corresponding abstraction for maps with a defined encounter order of entries; it is presented separately from collection operations.

Not every `Collection<E>` is a `SequencedCollection<E>`. For example, `HashSet` does not guarantee traversal order and cannot be assigned to a `SequencedCollection` variable merely because it implements `Collection`.

Familiar concrete classes such as `ArrayList`, `LinkedList`, `ArrayDeque`, `LinkedHashSet`, and `TreeSet` relate to the corresponding sequenced interfaces. When writing code against an abstraction, declare variables or parameters using the interface that expresses the exact contract the algorithm requires.

## 4. Common operations of SequencedCollection

`SequencedCollection<E>` defines operations at both ends:

| Method | Meaning |
|---|---|
| `addFirst(E)` | Adds an element at the first position in encounter order |
| `addLast(E)` | Adds an element at the last position in encounter order |
| `getFirst()` | Retrieves the first element without removing it |
| `getLast()` | Retrieves the last element without removing it |
| `removeFirst()` | Retrieves and removes the first element |
| `removeLast()` | Retrieves and removes the last element |
| `reversed()` | Returns a view with reversed encounter order |

These methods provide a unified way to express operations on both ends of a collection. Source code does not need to know whether the underlying collection is a list, deque, or sequenced set in order to call `getFirst()` or `getLast()`.

### 4.1. Example with List

Because `List` extends `SequencedCollection`, a list can be referenced through the new interface:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.SequencedCollection;

List<String> tasks = new ArrayList<>(List.of("compile", "test"));
SequencedCollection<String> sequence = tasks;

sequence.addFirst("clean");
sequence.addLast("package");

System.out.println(sequence.getFirst()); // clean
System.out.println(sequence.getLast());  // package

sequence.removeFirst();
sequence.removeLast();

System.out.println(sequence); // [compile, test]
```

The variable `sequence` uses the common abstraction, while the actual object remains an `ArrayList`. Operations at both ends are expressed clearly without needing to access index `0` or `size() - 1`.

### 4.2. Example with LinkedHashSet

`LinkedHashSet` maintains encounter order and implements `SequencedSet`, so it can use the same API:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

SequencedSet<String> names = new LinkedHashSet<>();
names.add("An");
names.add("Binh");
names.addLast("Dung");
names.addFirst("Chi");

System.out.println(names); // [Chi, An, Binh, Dung]
System.out.println(names.getFirst()); // Chi
System.out.println(names.getLast());  // Dung
```

The code can manipulate both ends of the set without converting the set into a list. The no-duplicates rule of `Set` is still preserved. With `SequencedSet`, if an element is already in the set, `addFirst` or `addLast` moves that element to the corresponding first or last position instead of creating a duplicate element.

### 4.3. Example with Deque

`Deque` already had two-ended operations and is now also a `SequencedCollection`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.SequencedCollection;

Deque<String> deque = new ArrayDeque<>();
SequencedCollection<String> sequence = deque;

sequence.addLast("job-1");
sequence.addLast("job-2");
sequence.addFirst("urgent");

System.out.println(sequence.getFirst()); // urgent
System.out.println(sequence.getLast());  // job-2
```

This example shows that `SequencedCollection` can serve as a common reference type for different structures, even though their internal element storage differs.

## 5. Viewing a collection in reverse order

The `reversed()` method returns a view whose encounter order is the reverse of the original collection. This view allows iterating from the end to the beginning without creating a new collection just to reverse the order.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.SequencedCollection;

List<String> events = new ArrayList<>(List.of("created", "validated", "saved"));
SequencedCollection<String> newestFirst = events.reversed();

for (String event : newestFirst) {
    System.out.println(event);
}
```

The traversal output is:

```text
saved
validated
created
```

`reversed()` creates a view, not an independent copy. For a modifiable collection and a view that supports modification, changes made through the view are reflected in the original collection and vice versa. Therefore, if you only need to traverse in reverse order, you do not need to create `new ArrayList<>(...)` and then call `Collections.reverse(...)`.

### 5.1. Operating on the reversed view

The reversed view is still a sequenced collection. The first and last elements of the view are determined according to the reversed encounter order:

```java
List<String> steps = new ArrayList<>(List.of("one", "two", "three"));
SequencedCollection<String> reverse = steps.reversed();

System.out.println(reverse.getFirst()); // three
System.out.println(reverse.getLast());  // one

reverse.addFirst("zero-in-reverse");
System.out.println(steps); // [one, two, three, zero-in-reverse]
```

Adding an element to the beginning of the reversed view corresponds to adding an element to the end of the original collection. This keeps operations on the view consistent with the perspective the view presents.

### 5.2. When should you not use a reversed view?

A reversed view is very useful when you need to read or manipulate the same collection in reverse order. However, keep the following in mind:

- If you need an independent snapshot to store or pass to another component, create an explicit copy.
- If the original collection does not support modification, the view does not become modifiable either.
- If the implementation does not support a specific operation, calling that operation through the view can still throw `UnsupportedOperationException`.
- Do not modify the collection while iterating over the view if the implementation does not guarantee the concurrent modification behavior your program requires.

## 6. Ordered collections do not necessarily allow arbitrary placement at both ends

Encounter order defines the traversal order; it does not mean every collection lets callers arbitrarily decide which element goes first or last.

For example, `TreeSet` maintains order based on natural ordering or a comparator. An element's position is determined by the sorting rule. Therefore, even though `SortedSet` is a `SequencedSet`, operations that require inserting directly at the beginning or end—such as `addFirst` and `addLast`—do not fit the sorting contract, and the implementation may throw `UnsupportedOperationException`.

```java
import java.util.SequencedSet;
import java.util.TreeSet;

SequencedSet<Integer> scores = new TreeSet<>();
scores.add(30);
scores.add(10);
scores.add(20);

System.out.println(scores.getFirst()); // 10
System.out.println(scores.getLast());  // 30
```

`getFirst()` and `getLast()` still make sense because sorted order clearly defines both ends. However, you should not expect to force an arbitrary value to become the first element using `addFirst()` on a sorted set.

This highlights the difference between two needs:

- **Reading both ends:** needing to know which element is currently first or last in encounter order.
- **Controlling placement at both ends:** needing the ability to actively add or move an element to the beginning or end.

A common abstraction can provide unified method names, but implementations must still abide by their own ordering and mutability constraints.

## 7. Empty collections and collections that do not support modification

The access and removal methods at both ends behave as follows when the collection is empty:

| Method | When the collection is empty |
|---|---|
| `getFirst()` | Throws `NoSuchElementException` |
| `getLast()` | Throws `NoSuchElementException` |
| `removeFirst()` | Throws `NoSuchElementException` |
| `removeLast()` | Throws `NoSuchElementException` |

If a collection can be empty, check `isEmpty()` before calling these methods or handle the exception at an appropriate place. Do not assume these methods return `null` or `Optional`.

Mutating methods such as `addFirst`, `addLast`, `removeFirst`, and `removeLast` may not be supported by an unmodifiable collection or a view that disallows modification. In that case, the implementation throws `UnsupportedOperationException` according to the unsupported operation contract.

For example, `List.of(...)` creates an unmodifiable list:

```java
import java.util.List;
import java.util.SequencedCollection;

SequencedCollection<String> fixed = List.of("a", "b", "c");

System.out.println(fixed.getFirst()); // a
System.out.println(fixed.getLast());  // c
System.out.println(fixed.reversed()); // [c, b, a]

// fixed.addFirst("start"); // UnsupportedOperationException
```

Reading operations and creating views remain useful even when the collection is unmodifiable. Having an encounter order and being modifiable are two distinct properties.

## 8. Choosing the right abstraction in an API

When designing a method that accepts a collection, choose the parameter type that matches the exact behavior the method requires:

| Need | Parameter type to consider |
|---|---|
| Only iterating and performing general collection operations | `Collection<E>` |
| Requiring encounter order and operations at both ends | `SequencedCollection<E>` |
| Requiring order and guaranteeing no duplicate elements | `SequencedSet<E>` |
| Requiring specific double-ended queue behavior | `Deque<E>` |
| Requiring index-based access and list-specific operations | `List<E>` |
| Requiring order determined by a comparator | `SortedSet<E>` or `NavigableSet<E>` |

For example, a function that only needs to read the first and last elements can accept `SequencedCollection`:

```java
static <E> void printEnds(SequencedCollection<E> values) {
    if (values.isEmpty()) {
        System.out.println("empty");
        return;
    }

    System.out.println("first=" + values.getFirst());
    System.out.println("last=" + values.getLast());
}
```

This function can accept `ArrayList`, `LinkedList`, `ArrayDeque`, or `LinkedHashSet` without separate overloads, as long as the concrete type satisfies the `SequencedCollection` contract.

If a method is read-only, clearly document in the API docs that it does not mutate its input. The `SequencedCollection` type itself does not imply that a collection is immutable or mutable; modifiability still depends on the actual object.

## 9. Selection and usage workflow

When working with an ordered collection, determine the following in order:

1. **What does the order mean?** Is it insertion order, list position, comparator order, or deque processing order?
2. **Do you need operations at both ends?** If you only need traversal, `Collection` or an existing abstraction may already suffice. If you need both ends, consider `SequencedCollection`.
3. **Do you need to guarantee no duplicates?** If so, use `SequencedSet` or an appropriate subtype.
4. **Do you need to change positions?** Check whether the implementation supports `addFirst` and `addLast`; sorted collections may not allow arbitrary positioning.
5. **Can the collection be empty or unmodifiable?** Decide how to handle `NoSuchElementException` and `UnsupportedOperationException`.
6. **Do you need a view or a snapshot?** Use `reversed()` when you need a reverse view of the same collection; create a copy when you need independent data.

## 10. Design principles

- Use `SequencedCollection` when an algorithm requires encounter order and operations at both ends.
- Do not infer encounter order from incidental observations of an implementation like `HashSet`.
- Distinguish insertion order from comparator-determined order.
- Use `reversed()` to view the same collection in reverse order; remember that it is a view.
- Check for an empty collection before calling `getFirst`, `getLast`, `removeFirst`, or `removeLast` if the input may be empty.
- Check modifiability before calling add or remove operations.
- Only choose a broader abstraction when the algorithm's contract truly needs it; use `List`, `Deque`, or `SequencedSet` when behaviors specific to those types are required.

Sequenced Collections allow encounter order and two-ended operations to be expressed through a unified API. When the right abstraction is chosen, algorithms can work with multiple collection structures while keeping the meaning of order, mutability limits, and each implementation's behavior clear.

## References

- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): encounter order, two-ended operations, and reverse-ordered view.
- [Java SE 21 API — `SequencedSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html): sequenced contract for `Set`.
- [Java SE 21 API — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): relationship between `List` and `SequencedCollection`.
- [Java SE 21 API — `Deque`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Deque.html): double-ended collection and front-to-back deque order.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): design goals and sequenced interfaces introduced in Java 21.
