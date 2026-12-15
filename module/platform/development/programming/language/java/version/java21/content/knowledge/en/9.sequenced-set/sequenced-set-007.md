# Limitations of addFirst and addLast on Sorted Sets

Java 21 adds `SequencedSet<E>` to represent a collection that both contains no duplicate elements and has a defined iteration order. This interface extends `SequencedCollection<E>` and `Set<E>`, so it includes operations such as `addFirst`, `addLast`, `getFirst`, `getLast`, `removeFirst`, `removeLast`, and `reversed`.

However, not every `SequencedSet` allows actively placing an element at the beginning or end. With `SortedSet`, order is determined by natural ordering or a `Comparator`; therefore, `addFirst` and `addLast` always throw `UnsupportedOperationException`. This is an intentional limitation: an insertion operation cannot request an element to occupy a position contrary to the set's sorted order.

## 1. What Is SequencedSet?

`SequencedSet<E>` is an interface combining two properties:

- **Set:** elements are unique according to the implementation's equality rules.
- **SequencedCollection:** the collection has a defined encounter order, meaning the first element, last element, and iteration order can be determined.

In Java 21, the key interface relationships can be visualized as follows:

```mermaid
classDiagram
    Set <|-- SequencedSet
    SequencedCollection <|-- SequencedSet
    SequencedSet <|-- SortedSet
    SortedSet <|-- NavigableSet
    SequencedSet <|.. LinkedHashSet
    NavigableSet <|.. TreeSet
    NavigableSet <|.. ConcurrentSkipListSet
```

`LinkedHashSet` maintains insertion order. `SortedSet` and subtypes such as `NavigableSet` maintain order based on comparison. `TreeSet` and `ConcurrentSkipListSet` are familiar implementations of the sorted group.

One point to remember: `SequencedSet` does not turn every set into a list that can be arbitrarily ordered. It standardizes how to observe and operate on both ends of the encounter order; the implementation still decides how the encounter order is formed.

## 2. Two Different Kinds of Encounter Order

### Insertion Order with LinkedHashSet

`LinkedHashSet` preserves the order in which elements are added. When adding a new element with `add`, the element is placed at the end of the encounter order. Calling `add` with an existing element does not change that element's position.

Java 21 adds the ability to actively reposition elements using `addFirst` and `addLast`. If the element is already in the set, the implementation moves the element to the requested position.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

SequencedSet<String> tasks = new LinkedHashSet<>();
tasks.add("compile");
tasks.add("test");
tasks.add("package");

tasks.addFirst("clean");
System.out.println(tasks); // [clean, compile, test, package]

tasks.addLast("compile");
System.out.println(tasks); // [clean, test, package, compile]
```

`compile` is not duplicated. Calling `addLast("compile")` moves the existing element to the end. This is specific behavior of `LinkedHashSet` under the Java 21 contract.

### Sorted Order with SortedSet

`SortedSet` determines an element's position using natural ordering (`Comparable`) or a `Comparator` passed when creating the set. When `add` is called, the set automatically finds the right position according to that order.

```java
import java.util.SortedSet;
import java.util.TreeSet;

SortedSet<Integer> scores = new TreeSet<>();
scores.add(30);
scores.add(10);
scores.add(20);

System.out.println(scores);          // [10, 20, 30]
System.out.println(scores.getFirst()); // 10
System.out.println(scores.getLast());  // 30
```

Iteration order does not depend on the order of `add` calls. The smallest element in comparison order is always first, while the largest element in comparison order is last.

If a reversed comparator is used, the concepts of first and last reverse along with the comparator:

```java
import java.util.Comparator;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> descending =
        new TreeSet<>(Comparator.reverseOrder());

descending.add(10);
descending.add(30);
descending.add(20);

System.out.println(descending);             // [30, 20, 10]
System.out.println(descending.getFirst());  // 30
System.out.println(descending.getLast());   // 10
```

Thus, "first" and "last" of a `SortedSet` are determined by the comparator, not necessarily the smallest and largest in natural order.

## 3. Why Does SortedSet Not Support addFirst and addLast?

`addFirst(e)` requests element `e` to become the first element of the encounter order. `addLast(e)` requests it to become the last element. This requirement fits insertion-ordered collections, where position can be controlled independently of element value.

With `SortedSet`, an element's position is already determined by comparison. If the set is sorted in ascending order, a value greater than all existing elements must go at the end; a value smaller than all elements must go at the front. You cannot request an arbitrary value to stand at the front or back while keeping the sorting rules intact.

For that reason, the Java 21 specification mandates that both methods on `SortedSet` always throw `UnsupportedOperationException`:

```java
import java.util.SortedSet;
import java.util.TreeSet;

SortedSet<Integer> numbers = new TreeSet<>();
numbers.add(10);
numbers.add(20);
numbers.add(30);

numbers.add(5);       // Valid: automatically places 5 at the front in ascending order.
numbers.add(40);      // Valid: automatically places 40 at the end in ascending order.

try {
    numbers.addFirst(25);
} catch (UnsupportedOperationException ex) {
    System.out.println("addFirst is not supported by SortedSet");
}

try {
    numbers.addLast(25);
} catch (UnsupportedOperationException ex) {
    System.out.println("addLast is not supported by SortedSet");
}
```

The two calls `add(5)` and `add(40)` work normally because they delegate position selection to the comparator. The two calls `addFirst` and `addLast` request an explicit position, so they are rejected even if the passed element happens to have a value matching the front or end. According to the `SortedSet` API, the implementation of both methods always throws `UnsupportedOperationException`.

This limitation applies to sorted implementations such as `TreeSet` and `ConcurrentSkipListSet`. That an implementation supports normal add/remove operations or two-ended access does not mean it supports adding at an arbitrary chosen position.

## 4. Two-Ended Operations Still Usable on SortedSet

Not supporting `addFirst` and `addLast` does not mean `SortedSet` lacks support for other two-ended operations. In Java 21, the following methods have clear semantics on sorted sets:

| Method | Behavior on SortedSet |
|---|---|
| `getFirst()` | Returns the first element by comparator; corresponds to `first()` |
| `getLast()` | Returns the last element by comparator; corresponds to `last()` |
| `removeFirst()` | Removes and returns the first element; throws `NoSuchElementException` if empty |
| `removeLast()` | Removes and returns the last element; throws `NoSuchElementException` if empty |
| `reversed()` | Returns a view of the set with reversed comparison/iteration order |

With `NavigableSet`, `pollFirst()` and `pollLast()` are also available. These two methods return the first/last element and remove it; if the set is empty, they return `null` instead of throwing `NoSuchElementException`.

Example:

```java
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> values = new TreeSet<>();
values.add(40);
values.add(10);
values.add(30);

int smallest = values.getFirst(); // 10
int largest = values.getLast();   // 40

int removedSmallest = values.removeFirst(); // 10
Integer removedLargest = values.pollLast(); // 40

System.out.println(values); // [30]
```

These operations do not place a new element at an arbitrary position. They only read or remove the elements that the sorted order has already determined at either end.

## 5. reversed() Does Not Turn SortedSet into an Insertion-Ordered Set

`SequencedSet.reversed()` returns a view whose encounter order is the reverse of the original set. For `SortedSet`, this view retains sorted semantics, except the comparison order is reversed.

```java
NavigableSet<Integer> values = new TreeSet<>();
values.add(10);
values.add(20);
values.add(30);

NavigableSet<Integer> reverseView = values.reversed();

System.out.println(values);      // [10, 20, 30]
System.out.println(reverseView); // [30, 20, 10]
System.out.println(reverseView.getFirst()); // 30
```

`reverseView` is a view attached to the original set, not an independent copy. Supported modifications through the view affect the original set. Because the view is still a `SortedSet`, `addFirst` and `addLast` on the view are also unsupported.

If the goal is solely to iterate in reverse order, use `reversed()` instead of copying data and manually reversing it. If you want to control insertion order or move an element to the front/end, choose an insertion-ordered collection such as `LinkedHashSet`.

## 6. SequencedSet Does Not Imply Customizable Order

The name `SequencedSet` emphasizes that the set has a defined encounter order. It does not guarantee that every implementation allows modifying the encounter order.

| Implementation | How Encounter Order Is Determined | `addFirst` / `addLast` |
|---|---|---|
| `LinkedHashSet` | Insertion order, repositionable via two-ended APIs | Supported |
| `TreeSet` | Natural ordering or comparator | Always throws `UnsupportedOperationException` |
| `ConcurrentSkipListSet` | Natural ordering or comparator | Always throws `UnsupportedOperationException` |
| Unmodifiable `SequencedSet` view | Preserves the backing set's order | Mutating operations throw `UnsupportedOperationException` |

The two-ended add methods are optional operations in the `SequencedCollection` contract. Therefore, having a variable typed as `SequencedSet<E>` that compiles with `addFirst` or `addLast` does not guarantee that the concrete implementation supports them at runtime.

Furthermore, `Set.equals` and `Set.hashCode` do not consider encounter order. Two `SequencedSet` instances with the same elements are still equal under the `Set` contract, even if their iteration orders differ. Do not use `equals()` to check order; if order needs to be compared, iterate and compare elements one by one.

## 7. Choosing the Right Set Type for Your Requirements

**Use LinkedHashSet when:**

- You need to remove duplicate elements and preserve insertion order.
- You need to move an existing element to the front or end.
- You need a reverse view to iterate from the newest element to the oldest element.

**Use TreeSet or a SortedSet when:**

- You need to maintain order by value or by a business comparator.
- You need operations to find the nearest element, retrieve the smallest/largest element, or query by range.
- You accept that positions are determined by comparison order and cannot be placed arbitrarily with `addFirst`/`addLast`.

For example, an action-history list needing newest/oldest order and the ability to bring an item to the front may fit `LinkedHashSet`. Conversely, a set of product codes needing to stay ordered ascending by code should use `TreeSet` with natural ordering or an appropriate comparator.

If a requirement needs both key-based sorting and independent manual ordering, split the two concepts into two structures or explicitly represent the sort key in the comparator. Do not try to use `addFirst`/`addLast` to override the order that `SortedSet` commits to maintaining.

## 8. Notes When Using a Comparator

`SortedSet` determines position and uniqueness via `compareTo` or `Comparator.compare`. If the comparison returns `0`, the set treats the two elements as having the same sort position and does not keep both as distinct elements.

For `SortedSet` to properly obey the general `Set` contract, the comparison order should be consistent with `equals`. If the comparator treats two objects as equal while `equals` considers them different, the set still behaves according to the comparator, but may violate general `Set` expectations.

This also affects determining the first/last elements. `getFirst()` and `getLast()` reflect the comparator, not when elements were added. When changing a comparator or choosing a new one, review the business meaning of both ends of the set.

## 9. Conclusion

`SequencedSet` in Java 21 combines `Set` uniqueness with a defined encounter order. `LinkedHashSet` preserves insertion order and supports `addFirst`/`addLast`, including moving existing elements. `SortedSet` maintains order by natural ordering or a comparator, so the two explicit-position add methods always throw `UnsupportedOperationException`.

With sorted sets, use `add` so the comparator determines positions automatically; use `getFirst`, `getLast`, `removeFirst`, `removeLast`, or `reversed()` to work with both ends in the established order. When insertion positions need to be changed actively, choose `LinkedHashSet` or a data structure with controllable encounter order.

## References

- [JEP 431: Sequenced Collections](https://openjdk.org/jeps/431) — design of the Sequenced Collections interfaces introduced in Java 21.
- [Java SE 21 API — SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html) — contract of a set with encounter order and `reversed()`.
- [Java SE 21 API — SortedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html) — rules for `addFirst`/`addLast`, comparator order, and two-ended operations.
- [Java SE 21 API — LinkedHashSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashSet.html) — insertion order and element-moving behavior with `addFirst`/`addLast`.
- [Java SE 21 API — TreeSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html) — tree-based `NavigableSet` implementation and sorted ordering.
- [Oracle Java 21 — Creating Sequenced Collections, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html) — explains the difference between LinkedHashSet and SortedSet in two-ended add operations.
