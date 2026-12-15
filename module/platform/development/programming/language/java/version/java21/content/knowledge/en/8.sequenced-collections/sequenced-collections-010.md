# Replacing first/last element handling code with intent-expressing APIs

Java 21 adds `SequencedCollection<E>` and two-ended APIs so source code can directly express the intent to retrieve, add, or remove an element at the beginning or end of a collection with an encounter order. Instead of manually using index `0`, `size() - 1`, or iterating through an iterator to find the last element, you can use `getFirst()` and `getLast()` when the data type supports them.

Refactoring should preserve the program's exact semantics: the collection must have a well-defined order; empty-state behavior must be handled; and read operations must be distinguished from retrieve-and-remove operations. Older APIs such as `List.get(index)` remain valid and are not deprecated. Convert only when the new style clarifies intent and matches the collection type.

## 1. Verify an ordered collection before refactoring

`getFirst()` and `getLast()` are defined on `SequencedCollection<E>`. In Java 21, the following familiar types support the sequenced API:

- `List<E>`: order by position in the list.
- `Deque<E>`: order from head to tail.
- `SequencedSet<E>`: a set with no duplicates and a defined encounter order.
- `SortedSet<E>` and `NavigableSet<E>`: order by natural ordering or a comparator.

Not every `Collection` or `Set` has a well-defined order. For example, `HashSet` does not implement `SequencedSet`, so calling for a first or last element has no stable meaning. If business logic requires the smallest or largest element, use a sorting-order API such as `SortedSet.first()`/`last()` or comparator-based min/max lookup, rather than treating an arbitrary encounter order as a business order.

The declared type also determines which APIs the compiler allows you to call. An object that is actually a `LinkedHashSet` but declared as `Set<E>` will not have `getFirst()`/`getLast()` on its static type. When a method contract requires ordering, declare the parameter or variable with an appropriate `SequencedCollection<E>` or `SequencedSet<E>` type.

## 2. Replacing index-based first/last access on List

Legacy code often uses `get(0)` to read the first element and `get(size() - 1)` to read the last element:

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

String first = names.get(0);
String last = names.get(names.size() - 1);
```

In Java 21, intent can be expressed more clearly:

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

String first = names.getFirst();
String last = names.getLast();
```

Both approaches read the elements and leave the list unchanged. `getFirst()`/`getLast()` do not sort the list, nor do they guarantee that the first element is the smallest or the last element is the largest; they simply use the current position in encounter order.

### Exception behavior change on an empty list

This is an important detail to examine when refactoring. On an empty list:

| Old approach | Result when empty | Java 21 approach |
|---|---|---|
| `list.get(0)` | `IndexOutOfBoundsException` | `list.getFirst()` throws `NoSuchElementException` |
| `list.get(list.size() - 1)` | `IndexOutOfBoundsException` | `list.getLast()` throws `NoSuchElementException` |

If an empty collection is a normal state, check `isEmpty()` before retrieving an element:

```java
static void printLast(List<String> values) {
    if (values.isEmpty()) {
        System.out.println("No data yet");
        return;
    }

    System.out.println(values.getLast());
}
```

If the list is required to have elements, you can let `NoSuchElementException` represent the precondition violation or translate it into a domain exception at an appropriate boundary. Do not keep an old `catch (IndexOutOfBoundsException)` assuming the new API throws the same exception type.

## 3. Replacing iterator traversal to get the first/last element

Some code obtains the first element via `iterator().next()`:

```java
Collection<String> values = getValues();
String first = values.iterator().next();
```

This only makes sense when the collection has an encounter order that the program genuinely intends to rely on. For an ordered collection, express that requirement via the `SequencedCollection` type:

```java
static String firstValue(SequencedCollection<String> values) {
    if (values.isEmpty()) {
        return "(empty)";
    }
    return values.getFirst();
}
```

Obtaining the last element by traversing the entire iterator is usually more verbose:

```java
static <E> E lastByIteration(Iterable<E> values) {
    E last = null;
    for (E value : values) {
        last = value;
    }
    return last;
}
```

This snippet is also ambiguous between an empty iterable and an iterable whose last element is null. If the input has an encounter-order contract, change the parameter type to `SequencedCollection<E>` and handle the empty state explicitly:

```java
import java.util.NoSuchElementException;
import java.util.SequencedCollection;

static <E> E lastValue(SequencedCollection<E> values) {
    if (values.isEmpty()) {
        throw new NoSuchElementException("Collection is empty");
    }
    return values.getLast();
}
```

The new code distinguishes an empty collection from a potentially null last element. Concrete performance still depends on the implementation; do not claim every `getLast()` always has O(1) complexity. The direct benefit of refactoring is expressing the requirement accurately and avoiding handwritten boundary loops.

## 4. Choosing get, peek, or remove for Deque

`Deque<E>` already had `getFirst()` and `getLast()` before Java 21. When refactoring deque code, the goal is to pick the method matching the desired behavior:

| Intent | API | When deque is empty |
|---|---|---|
| Read the first element | `getFirst()` | Throws `NoSuchElementException` |
| Read the last element | `getLast()` | Throws `NoSuchElementException` |
| Read first, tolerating no element | `peekFirst()` | Returns `null` |
| Read last, tolerating no element | `peekLast()` | Returns `null` |
| Retrieve and remove the first element | `removeFirst()` | Throws `NoSuchElementException` |
| Retrieve and remove the last element | `removeLast()` | Throws `NoSuchElementException` |
| Retrieve and remove first, tolerating empty deque | `pollFirst()` | Returns `null` |
| Retrieve and remove last, tolerating empty deque | `pollLast()` | Returns `null` |

The `Deque` contract recommends that implementations reject null elements so that null can serve as the sentinel indicating an empty deque. However, if an implementation allows null, a null result from `peek` or `poll` can be ambiguous between an empty deque and a null first/last element; check that implementation's policy.

For example, if you only want to inspect the next task without removing it from the deque:

```java
Deque<String> tasks = new ArrayDeque<>();
tasks.addLast("compile");
tasks.addLast("test");

String next = tasks.peekFirst();
System.out.println(next);        // compile
System.out.println(tasks.size()); // 2
```

If processing a task requires removing it from the queue, use `pollFirst()` or `removeFirst()` depending on the empty-state contract. Do not replace a `pollFirst()` call with `getFirst()` simply because both access the head of the deque: doing so changes both the removal behavior and the empty-state behavior.

## 5. Replacing first/last handling on ordered Sets

Before Java 21, code using `LinkedHashSet` sometimes had to obtain an iterator or convert the set into a list to access the first or last element. Java 21 provides `SequencedSet<E>` to express two-ended ordering directly:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

SequencedSet<String> tags = new LinkedHashSet<>();
tags.add("java");
tags.add("collections");
tags.add("jdk21");

String first = tags.getFirst();
String last = tags.getLast();
```

If existing code declares the variable as `Set<String>`, consider updating the declared type when order is part of the contract:

```java
// Set type does not expose two-ended access APIs.
Set<String> oldTags = new LinkedHashSet<>();

// Sequenced type explicitly expresses the encounter-order requirement.
SequencedSet<String> orderedTags = new LinkedHashSet<>();
```

Do not turn a `HashSet` into a `SequencedSet` via casting. `HashSet` does not implement this interface and does not guarantee an encounter order. If insertion order is needed, use `LinkedHashSet`; if sorted order is needed, use `TreeSet`/`SortedSet` under the appropriate contract.

## 6. Using SequencedCollection in shared APIs

If a function only needs to read both ends and may receive a list, deque, or sequenced set, declare the parameter with the common interface:

```java
import java.util.SequencedCollection;

static <E> void reportEnds(SequencedCollection<E> values) {
    if (values.isEmpty()) {
        System.out.println("No elements");
        return;
    }

    System.out.println("First: " + values.getFirst());
    System.out.println("Last: " + values.getLast());
}
```

This parameter type expresses the exact requirement: the input must have an encounter order and support access at both ends. A `Collection<E>` parameter cannot provide that guarantee. If the function needs to modify order or add/remove at either end, consider mutability and the corresponding methods; a sequenced interface does not by itself guarantee that the implementation is modifiable.

## 7. Do not replace everything with getFirst/getLast

The new APIs do not replace every element-access operation:

| Need | Suitable approach |
|---|---|
| Get an element at an arbitrary position in a `List` | `list.get(index)` |
| Get the first/last element in encounter order | `getFirst()` / `getLast()` |
| Get the smallest/largest value by comparator | `min`/`max` with comparator or `SortedSet` APIs |
| Get an arbitrary element from an unordered collection | Define business logic clearly; do not assume stable first/last elements |
| Read deque head and receive null when empty | `peekFirst()` |
| Retrieve and remove first/last | `removeFirst()` / `removeLast()` or `pollFirst()` / `pollLast()` |
| Get the first element of a stream in encounter order | `stream.findFirst()` if an `Optional` result is needed and the stream has an encounter order |

`Stream.findFirst()` returns `Optional<T>` and has different semantics from `getFirst()`: it does not modify the collection, requires handling an Optional, and cannot represent a null element; if the selected element is null, the method throws `NullPointerException`. If the stream lacks an encounter order, the chosen element is not guaranteed to follow a stable order. Do not mechanically convert `findFirst()` into `getFirst()` if the Optional contract or stream source is part of the design.

## 8. Notes on null and empty state

`getFirst()` and `getLast()` on `SequencedCollection` throw `NoSuchElementException` when the collection is empty. If the implementation allows null, these methods can still return null when the first or last element is actually null. Therefore, do not use a null return value as a general indicator of an empty collection.

```java
List<String> values = new ArrayList<>();
values.add(null);

System.out.println(values.isEmpty()); // false
System.out.println(values.getFirst()); // null
```

If an optional result must be represented with `Optional`, ensure the element is non-null before using `Optional.of(...)`. `Optional.ofNullable(...)` collapses both states—"no element" and "a null element exists"—into the same `Optional.empty()`, so use it only when the business logic accepts losing that distinction.

## 9. Safe refactoring workflow

When replacing legacy code, follow these steps in order:

1. Identify the runtime type and declared type of the collection; check whether it has a well-defined encounter order.
2. Determine whether the intent is reading, optional reading, or retrieving and removing an element.
3. Replace `get(0)`/`get(size() - 1)` or first/last loops with sequenced APIs if the type is suitable.
4. Review empty-collection behavior: ensure `IndexOutOfBoundsException`, `NoSuchElementException`, or `null` values are handled properly.
5. Review the collection's null-element policy and modifiability.
6. Keep `get(index)` when arbitrary positional access is needed; do not switch to two-ended APIs if the intent differs.

Pre-Java 21 APIs remain valid and have not been removed. The goal is to choose methods whose names accurately convey the operation and use declared types that reflect the data's ordering contract.

## 10. Post-refactoring checklist

- The collection type guarantees encounter order and exposes two-ended APIs.
- `getFirst()`/`getLast()` are not used on variables typed only as non-sequenced `Collection` or `Set`.
- `HashSet` is not assumed to have stable first/last elements.
- Read (`get`), optional read (`peek`), and retrieve-with-removal (`remove`/`poll`) are clearly distinguished.
- Exception handling for empty collections has been updated.
- Empty collections are distinguished from null elements when the implementation allows null.
- Not all implementations are assumed to have the same complexity for first/last operations.
- Index APIs are kept when arbitrary positions are genuinely needed.
- `get(index)` or older APIs are not treated as obsolete or deprecated merely because sequenced APIs exist.

Use sequenced APIs when an operation genuinely targets the beginning or end of a collection with an encounter order. This style clarifies intent, reduces boilerplate, and makes the ordering contract, empty-state handling, and removal semantics visible directly in the called API.
