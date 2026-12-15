# getFirst, getLast, and behavior on empty collections

Java 21 adds `SequencedCollection<E>` to the Collections Framework to represent collections that have a **well-defined traversal order** and can be accessed from both ends. The two methods `getFirst()` and `getLast()` retrieve the first or last element according to the collection's encounter order. If the collection is empty, both throw `NoSuchElementException`.

These methods only read the element; they do not remove or modify the collection. They are suitable when a program needs to retrieve an element at one end and wants to express that intent directly instead of computing indices manually. However, only ordered types such as `List`, `Deque`, and `SequencedSet` expose this API via their corresponding declared types; they cannot be called directly on every `Collection` or `Set`.

## 1. SequencedCollection and encounter order

`SequencedCollection<E>` is an interface in `java.util`, introduced in Java 21. It extends `Collection<E>` and `Iterable<E>`, and specifies that the collection has a clear encounter order from the first element to the last element.

Related interfaces:

- `List<E>`: order by position in the list.
- `Deque<E>`: order from the deque's front (head) to its back (tail).
- `SequencedSet<E>`: a set with no duplicate elements but a well-defined traversal order.
- `SortedSet<E>` and `NavigableSet<E>`: order determined by sorting rules or a comparator.

Therefore, the meaning of "first" and "last" depends on the collection being used. With `ArrayList`, the first element is the element at index 0. With `LinkedHashSet`, it is the first element according to the maintained encounter order. With `TreeSet`, the first and last elements follow the sorted order, typically the smallest and largest according to the comparator.

Not every `Collection` has such an order. For instance, `HashSet` does not implement `SequencedSet`; its traversal order should not be relied upon to determine the first or last element.

## 2. Signature and contract of getFirst/getLast

The two methods have the signatures:

```java
E getFirst();
E getLast();
```

- `getFirst()` returns the first element in encounter order.
- `getLast()` returns the last element in encounter order.
- If the collection is empty, both throw `NoSuchElementException`.
- Neither method removes the element or changes the order of the collection.

These are read methods, not operations that take elements out of the collection. If you need to retrieve and simultaneously remove the element at the beginning or end, the corresponding API is `removeFirst()` or `removeLast()`; remove methods may not be supported by unmodifiable collections or collections that do not support removal.

Example with `List`:

```java
import java.util.ArrayList;
import java.util.List;

public class GetEndsDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

        System.out.println(names.getFirst()); // An
        System.out.println(names.getLast());  // Chi
        System.out.println(names);            // [An, Binh, Chi]
    }
}
```

`getFirst()` and `getLast()` do not require the list to be mutable. For example, `List.of("An", "Binh")` is an unmodifiable list, yet these two read methods can still be called on it.

## 3. Behavior when the collection is empty

The empty case is explicitly specified: `getFirst()` and `getLast()` throw `java.util.NoSuchElementException`. This is an unchecked exception, so the compiler does not require declaring `throws` or writing `catch`; the program must proactively decide how to handle it.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.NoSuchElementException;

public class EmptyListDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();

        try {
            System.out.println(names.getFirst());
        } catch (NoSuchElementException exception) {
            System.out.println("List has no first element yet");
        }

        try {
            System.out.println(names.getLast());
        } catch (NoSuchElementException exception) {
            System.out.println("List has no last element yet");
        }
    }
}
```

Output:

```text
List has no first element yet
List has no last element yet
```

If an empty collection is a normal state in the business flow, check `isEmpty()` before calling:

```java
static void printEnds(List<String> values) {
    if (values.isEmpty()) {
        System.out.println("List is empty");
        return;
    }

    System.out.println("First: " + values.getFirst());
    System.out.println("Last: " + values.getLast());
}
```

If an empty collection represents a violation of an input precondition, you can let `NoSuchElementException` propagate or translate it into a more domain-meaningful exception at an appropriate boundary. Do not catch overly broad `Exception` just to hide the empty-collection case.

### Distinguishing from get(index)

With `List`, you can retrieve the first and last elements by index:

```java
List<String> names = new ArrayList<>();

// When elements exist:
String first = names.get(0);
String last = names.get(names.size() - 1);
```

However, when the list is empty, `get(0)` or an invalid last index throws `IndexOutOfBoundsException`. In contrast, `getFirst()` and `getLast()` directly express the intent to access both ends and have a contract to throw `NoSuchElementException` when empty. Choose the API matching the intended semantics and handle exceptions according to its contract.

## 4. Distinguishing an empty collection from a null first/last element

Not every collection forbids `null`. For example, `ArrayList` allows storing `null`. When a list has `null` as its first element, `getFirst()` returns `null`; that does not mean the list is empty.

```java
List<String> values = new ArrayList<>();
values.add(null);

System.out.println(values.isEmpty()); // false
System.out.println(values.getFirst()); // null
```

Therefore, do not use a `null` result from `getFirst()` or `getLast()` as a general indicator of an empty collection. Check `isEmpty()` if you need to distinguish the two states. For collections that disallow null, a null result cannot be a valid element under that implementation's contract.

If a business API needs to return `Optional<E>`, only use `Optional.of(values.getFirst())` after verifying that the collection is non-empty and ensuring the element is non-null. `Optional` cannot represent the state "an element exists, and that element is null"; therefore, define a clear null policy before converting the result to `Optional`.

## 5. Using with List, Deque, and SequencedSet

### List

`List` in Java 21 inherits from `SequencedCollection`, so any variable declared with type `List<E>` can call `getFirst()` and `getLast()`:

```java
List<Integer> scores = new ArrayList<>(List.of(7, 8, 9));

int lowestPosition = scores.getFirst(); // 7: element at the beginning of the list
int latestPosition = scores.getLast();  // 9: element at the end of the list
```

The two variable names in the example only illustrate position; `getFirst()` does not automatically determine the smallest value and `getLast()` does not automatically determine the largest value. They simply follow the existing order of the list.

### Deque

`Deque<E>` already had `getFirst()` and `getLast()` in earlier Java versions; in Java 21, `Deque` is also a `SequencedCollection`. Both methods read the head and tail and throw `NoSuchElementException` if the deque is empty.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

Deque<String> tasks = new ArrayDeque<>(List.of("compile", "test", "package"));

System.out.println(tasks.getFirst()); // compile (head)
System.out.println(tasks.getLast());  // package (tail)
```

With `Deque`, `peekFirst()` and `peekLast()` are also available. The `peek` methods return `null` if the deque is empty, whereas `getFirst()` and `getLast()` throw `NoSuchElementException`. Standard `Deque` implementations do not allow null elements, so a null value from `peek` can be used to recognize an empty deque under `Deque`'s contract.

### SequencedSet

`SequencedSet<E>` combines the uniqueness of `Set` with a well-defined encounter order. For example, `LinkedHashSet` preserves encounter order according to the insertion order of new elements:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

SequencedSet<String> tags = new LinkedHashSet<>();
tags.add("java");
tags.add("collections");
tags.add("jdk21");

System.out.println(tags.getFirst()); // java
System.out.println(tags.getLast());  // jdk21
```

If a variable is declared only as `Set<String>`, the compiler will not allow calling `getFirst()` because `Set` does not expose the sequenced API. When two-ended operations are needed, declare the type as `SequencedSet<String>` or `SequencedCollection<String>` and ensure the implementation actually supports that contract.

## 6. Working through the SequencedCollection type

When a method needs to accept multiple kinds of ordered collections, declare the parameter as `SequencedCollection<E>` instead of tying it specifically to `List<E>` or `Deque<E>`:

```java
import java.util.SequencedCollection;

static <E> void printFirstAndLast(SequencedCollection<E> values) {
    if (values.isEmpty()) {
        System.out.println("Collection is empty");
        return;
    }

    E first = values.getFirst();
    E last = values.getLast();

    System.out.println("First: " + first);
    System.out.println("Last: " + last);
}
```

This method can accept an appropriate `List`, `Deque`, or `SequencedSet`. It does not accept an arbitrary `Collection`, because `Collection` does not guarantee an encounter order.

If the collection can be modified concurrently by another thread, checking `isEmpty()` and then calling `getFirst()` is not an atomic operation. State can change between the two calls. For data shared across multiple threads, use synchronization mechanisms or concurrency APIs appropriate for the implementation; do not rely on a check-then-access pair as an atomic guarantee.

## 7. Relationship between getFirst/getLast and reversed()

`SequencedCollection` provides `reversed()` to obtain a view with the reversed encounter order of the original collection. Because both ends are swapped, the first element of the reversed view is the last element of the original collection:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.SequencedCollection;

List<String> values = new ArrayList<>(List.of("A", "B", "C"));
SequencedCollection<String> reversed = values.reversed();

System.out.println(values.getFirst());    // A
System.out.println(values.getLast());     // C
System.out.println(reversed.getFirst());  // C
System.out.println(reversed.getLast());   // A
```

`reversed()` returns a reverse-ordered view, not a re-sorted copy. For implementations that allow modifying the view, changes through the view may be written directly to the original collection. If you only need to retrieve the last element, calling `getLast()` directly is usually clearer than creating a reversed view and then calling `getFirst()`.

## 8. Common errors and how to handle them

| Situation | Cause | How to handle |
|---|---|---|
| `NoSuchElementException` at `getFirst()` | Collection is currently empty | Check `isEmpty()` or handle the exception per business contract |
| `NoSuchElementException` at `getLast()` | No last element because collection is empty | Check collection before accessing |
| `cannot find symbol: getFirst()` | Variable declared as non-sequenced `Collection` or `Set`, or compiling with JDK prior to 21 | Use an appropriate `List`, `Deque`, `SequencedSet`, or `SequencedCollection` type and JDK 21 |
| Receiving `null` even though collection is non-empty | First/last element is actually null and implementation allows null | Use `isEmpty()` to distinguish an empty collection from a null element |
| Getting the wrong "first" element | Assuming an order that the implementation does not guarantee | Choose an implementation with a defined encounter order and declare it via a sequenced interface |
| `UnsupportedOperationException` when calling first/last operation | Calling a mutating method like `removeFirst()` on a collection that does not support removal | Use `getFirst()` if only reading; check modifiability before removing |

Note: `getFirst()` and `getLast()` are read operations. If you encounter `UnsupportedOperationException`, check whether the code is actually calling `removeFirst()`, `removeLast()`, or another mutating operation. Unmodifiable collections still allow reading both ends.

## 9. Checklist when using getFirst/getLast

- Variable has a declared type supporting `SequencedCollection`, such as `List`, `Deque`, or `SequencedSet`.
- Encounter order of the concrete implementation is understood.
- Whether the collection can be empty has been determined.
- `NoSuchElementException` is handled or `isEmpty()` is checked when an empty collection is a valid state.
- `null` is not used as an empty-collection indicator if the implementation permits null elements.
- `getFirst()`/`getLast()` are used for reading only; `removeFirst()`/`removeLast()` are used when retrieving and removing.
- `isEmpty()` followed by `getFirst()` is not assumed to be atomic when other threads modify the collection.
- `reversed()` is used when a reverse-encounter-order view is needed, avoiding unnecessary copies.

`getFirst()` and `getLast()` provide uniform two-ended access for collections with an encounter order in Java 21. The most important point on an empty collection is that both methods throw `NoSuchElementException`; if a collection permits null, a null return value may still be a real element. Understanding sequenced types, encounter order, and null contracts helps you choose the right access pattern and handle boundary cases properly.
