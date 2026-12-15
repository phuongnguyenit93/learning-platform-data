# Relationship of List and Deque to SequencedCollection

Starting in Java 21, both `List` and `Deque` extend `SequencedCollection`. This interface standardizes how a collection with an encounter order is represented—having a first and last element, supporting operations at both ends, and providing a reverse-ordered view via `reversed()`.

`List` still retains index-based access; `Deque` still retains queue and stack operations at both ends. `SequencedCollection` creates the common intersection so APIs can work with both collection types without depending on a specific data structure.

## 1. Why did Java 21 add SequencedCollection?

Before Java 21, `List` and `Deque` both had an encounter order, but they sat in different branches of the Collections Framework. `List` describes a sequence of elements by position; `Deque` describes a double-ended queue and is also a `Queue`.

Because there was no common superinterface clearly expressing the concept of order, an API that wanted to accept an ordered collection often had to choose `List` even when it did not need index access, or choose `Collection` and document the ordering requirement separately.

Java 21 introduces three interfaces:

- `SequencedCollection<E>`: a collection with an encounter order.
- `SequencedSet<E>`: a set with an encounter order, combining the semantics of `Set` and `SequencedCollection`.
- `SequencedMap<K,V>`: a map with a defined encounter order of mappings.

This lesson focuses on the relationship between `List`, `Deque`, and `SequencedCollection`.

## 2. Position in the interface hierarchy

The inheritance relationships in Java 21 can be read through the following abbreviated declarations:

~~~java
public interface SequencedCollection<E> extends Collection<E> {
    // Six first/last default methods presented in the next section.
    SequencedCollection<E> reversed();
}

public interface List<E> extends SequencedCollection<E> {
    // List-specific operations:
    // get(index), add(index, element), set(index, element), listIterator(), ...
}

public interface Deque<E> extends Queue<E>, SequencedCollection<E> {
    // Deque-specific operations:
    // offerFirst/Last, pollFirst/Last, peekFirst/Last,
    // push, pop, descendingIterator, ...
}
~~~

Relationship diagram:

~~~text
Collection
├── SequencedCollection
│   ├── List
│   └── Deque
└── Queue
    └── Deque (same Deque interface as the branch above)
~~~

The diagram above only shows the relevant branches. More precisely, `Deque` extends both `Queue` and `SequencedCollection`; `Queue` is also a subinterface of `Collection`.

Points to remember:

- `List` has `SequencedCollection` as a direct superinterface.
- `Deque` also has `SequencedCollection` as a direct superinterface, while extending `Queue`.
- `ArrayList` is an implementation of `List`.
- `ArrayDeque` is an implementation of `Deque`.
- `LinkedList` implements both `List` and `Deque`, so it can be used in both roles.

`SequencedCollection` does not replace `List` or `Deque`. It adds a common abstraction to describe the ordering property that these two interfaces share.

## 3. Standardized first and last operations

`SequencedCollection` defines six operations for working with both ends:

| Method | Meaning |
|---|---|
| `addFirst(e)` | Adds an element at the beginning of encounter order |
| `addLast(e)` | Adds an element at the end of encounter order |
| `getFirst()` | Retrieves the first element without removing it |
| `getLast()` | Retrieves the last element without removing it |
| `removeFirst()` | Removes and returns the first element |
| `removeLast()` | Removes and returns the last element |

These are optional operations with respect to modifying the collection. An implementation that does not support modification, such as an unmodifiable list, may throw `UnsupportedOperationException` when add or remove operations are called.

If the collection is empty, `getFirst()`, `getLast()`, `removeFirst()`, and `removeLast()` throw `NoSuchElementException`. Therefore, if a collection might be empty, check `isEmpty()` before calling these methods.

### How List implements first/last operations

For `List`, the new methods correspond to index positions:

| Sequenced method | Corresponding List behavior |
|---|---|
| `addFirst(e)` | `add(0, e)` |
| `addLast(e)` | `add(e)` |
| `getFirst()` | `get(0)` |
| `getLast()` | `get(size() - 1)` |
| `removeFirst()` | `remove(0)` |
| `removeLast()` | `remove(size() - 1)` |

Example:

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "Binh", "Chi")
);

names.addFirst("Start");
names.addLast("End");

System.out.println(names.getFirst()); // Start
System.out.println(names.getLast());  // End

String first = names.removeFirst();
String last = names.removeLast();
~~~

`addFirst` inserts the new element at the first position without replacing the element currently there. `List` still allows duplicate elements if the list implementation allows them.

Index-based operations remain specific to `List`. `SequencedCollection` does not provide `get(int)`, `set(int, E)`, or `listIterator()`.

### How Deque implements first/last operations

`Deque` already had methods such as `addFirst`, `addLast`, `getFirst`, `getLast`, `removeFirst`, and `removeLast` before Java 21. Java 21 promotes these operations up to `SequencedCollection` so that other ordered collections can share the same API contract.

With `Deque`, the first and last positions are commonly referred to as head and tail:

~~~java
Deque<String> tasks = new ArrayDeque<>();

tasks.addFirst("Urgent");
tasks.addLast("Normal");

System.out.println(tasks.getFirst()); // Urgent
System.out.println(tasks.getLast());  // Normal

String urgent = tasks.removeFirst();
String normal = tasks.removeLast();
~~~

`Deque` also has specific methods such as `offerFirst`, `offerLast`, `pollFirst`, `pollLast`, `peekFirst`, `peekLast`, `push`, and `pop`. These methods are not part of `SequencedCollection` because they express specific queue/stack behavior.

## 4. Writing shared APIs for List and Deque

If a method only needs to read or operate on both ends of an ordered collection, its parameter can be declared as `SequencedCollection<E>`.

~~~java
static <E> void printEnds(SequencedCollection<E> elements) {
    if (elements.isEmpty()) {
        System.out.println("Collection is empty");
        return;
    }

    System.out.println("First: " + elements.getFirst());
    System.out.println("Last: " + elements.getLast());
}
~~~

Both `List` and `Deque` can be passed into this method:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
Deque<String> queue = new ArrayDeque<>(List.of("A", "B", "C"));

printEnds(names);
printEnds(queue);
~~~

Choose the parameter type based on the exact needs of the API:

| Need | Type to use |
|---|---|
| Only need encounter order and first/last operations | `SequencedCollection<E>` |
| Need index, `subList`, `ListIterator`, or List equality contract | `List<E>` |
| Need queue/stack, offer/poll/peek at both ends | `Deque<E>` |
| Do not need an encounter order guarantee | `Collection<E>` |

Using `SequencedCollection` reduces an API's coupling to a specific data structure. However, it neither guarantees that the collection is modifiable nor guarantees the time complexity of first/last operations.

## 5. reversed() returns a reverse-ordered view

`SequencedCollection` defines `reversed()` to provide a view with the reversed encounter order.

If the initial collection has order:

~~~text
A → B → C → D
~~~

then the reversed view has order:

~~~text
D → C → B → A
~~~

In the view:

- The first element is the last element of the original collection.
- The last element is the first element of the original collection.
- Successors and predecessors are reversed.
- Iterators, streams, and order-sensitive operations operate in the reverse direction.

`List` and `Deque` override this method with more specific return types:

~~~java
List<E> reversedList = list.reversed();
Deque<E> reversedDeque = deque.reversed();
~~~

This is a covariant return type: the return type preserves the ability to use operations specific to `List` or `Deque`, rather than returning only `SequencedCollection`.

Example with List:

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "Binh", "Chi")
);

List<String> reverseNames = names.reversed();

System.out.println(names);        // [An, Binh, Chi]
System.out.println(reverseNames); // [Chi, Binh, An]

System.out.println(reverseNames.getFirst()); // Chi
System.out.println(reverseNames.getLast());  // An
~~~

Example with Deque:

~~~java
Deque<Integer> numbers = new ArrayDeque<>(
    List.of(10, 20, 30)
);

Deque<Integer> reverseNumbers = numbers.reversed();

System.out.println(reverseNumbers); // [30, 20, 10]
System.out.println(reverseNumbers.getFirst()); // 30
~~~

`reversed()` returns a view, not a requirement to create an independent copy. If the view supports modification, operations through the view are written through to the backing collection. Whether direct modifications to the backing collection are reflected in the view depends on the implementation.

If you need an independent copy in reverse order, create a new collection from the view:

~~~java
List<String> reversedCopy = new ArrayList<>(names.reversed());
~~~

Distinguish between:

- `names.reversed()`: creates a reverse-ordered view.
- `new ArrayList<>(names.reversed())`: creates a new list containing the elements in reverse order.

## 6. What reversed() means for both interfaces

### For List

The reversed view is still a `List`, so index operations are interpreted according to the new order:

~~~java
List<String> values = new ArrayList<>(
    List.of("A", "B", "C")
);

List<String> reverse = values.reversed();

System.out.println(reverse.get(0)); // C
System.out.println(reverse.get(1)); // B
System.out.println(reverse.get(2)); // A
~~~

First/last operations also swap direction accordingly. For example, `reverse.addFirst("X")` adds the element at the beginning of the view—which is the end of the original list—if the implementation supports modification.

### For Deque

The reversed view is still a `Deque`. Head and tail concepts are swapped in the view. Thus, `getFirst()` on the view returns the last element of the original deque; `addFirst` on the view corresponds to adding to the opposite end of the original deque.

`Deque` already had `descendingIterator()` for reverse traversal. `reversed()` provides a fuller view: beyond reverse traversal, it also allows using first/last, queue, and stack operations in reverse order if supported by the implementation.

## 7. Mutability and implementation limitations

The fact that a collection implements `SequencedCollection` does not mean every operation can modify the collection.

For example, `List.of` returns a list that does not support modification:

~~~java
List<String> fixed = List.of("An", "Binh", "Chi");

System.out.println(fixed.getFirst()); // An
System.out.println(fixed.getLast());  // Chi

// Throws UnsupportedOperationException
fixed.addFirst("Start");
~~~

First/last read methods still work. Add/remove methods are optional operations and may throw `UnsupportedOperationException`.

In addition, `SequencedCollection` only standardizes ordering semantics and two-ended operations. It does not guarantee complexity:

- Adding at the beginning of an `ArrayList` typically requires shifting existing elements.
- `ArrayDeque` is designed for operations at both ends.
- `LinkedList` implements both `List` and `Deque`, but index-based access does not have the random-access characteristics of `ArrayList`.

Choose an implementation based on actual workload and API contract, rather than inferring performance solely from the `SequencedCollection` type.

## 8. Compatibility points to remember

- Both `List` and `Deque` already had encounter order before Java 21; Java 21 standardizes that shared property via `SequencedCollection`.
- The new first/last methods on `List` were added as default methods, so `List` implementations can inherit behavior based on existing index operations.
- `Deque` continues to keep its queue and stack contracts. `SequencedCollection` does not replace `Queue` and does not add `offer`, `poll`, or `peek` methods.
- `reversed()` returns a view with covariant return types on `List` and `Deque`.
- `SequencedCollection` does not redefine `equals` and `hashCode`. Equality semantics remain determined by the concrete subinterface; `List` compares by content and order, whereas `Set` has its own equality contract.

## 9. API design checklist

- [ ] Use `SequencedCollection` if the API only needs a collection with encounter order and two-ended operations.
- [ ] Use `List` if index access or list-specific operations are needed.
- [ ] Use `Deque` if queue/stack behavior or offer/poll/peek operations are needed.
- [ ] Check for an empty collection before calling `getFirst`, `getLast`, `removeFirst`, or `removeLast`.
- [ ] Verify whether the implementation supports modification before calling add/remove operations.
- [ ] Use `reversed()` when a reverse-ordered view is needed; create a new collection if an independent copy is needed.
- [ ] Do not infer the performance of first/last operations solely from the `SequencedCollection` type.

## Official References

- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API — List](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html)
- [Java SE 21 API — Deque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Deque.html)
- [Java SE 21 API — ArrayList](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayList.html)
- [Java SE 21 API — ArrayDeque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayDeque.html)
- [JEP 431: Sequenced Collections](https://openjdk.org/jeps/431)
- [Oracle Java 21 Core Libraries — Creating Sequenced Collections, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html)
