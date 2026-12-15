# SortedSet, NavigableSet, and Comparator-Determined Order

In Java 21, `SortedSet` and `NavigableSet` represent duplicate-free sets whose order is determined by natural ordering or a `Comparator`. Unlike `LinkedHashSet`, their order is not based on when elements were inserted. Each element is placed at the position determined by the comparison rules.

Starting in Java 21, `SortedSet` is also a `SequencedSet`. Therefore, a sorted set can provide both forward and reverse views while still preserving its sorting principle. This is important to remember when using two-ended APIs: `addFirst()` and `addLast()` cannot arbitrarily change positions in a sorted set, because doing so would violate the comparator-determined order.

## How Do SortedSet and NavigableSet Differ?

`SortedSet` extends `Set` and provides a stable iteration order according to a comparator. It includes basic operations such as retrieving the first/last elements and creating subsets by value range.

`NavigableSet` extends `SortedSet`, adding operations to find elements closest to a given value and range-view variants that allow specifying whether each bound is inclusive or exclusive.

| Interface | Key Capabilities | When Appropriate |
| --- | --- | --- |
| `Set` | Disallows duplicate elements according to implementation equality rules | Only uniqueness is needed, no ordering required |
| `SortedSet` | Iterates by natural ordering or comparator; retrieves first/last; creates range views | Need sorted order and basic range operations |
| `NavigableSet` | Has all capabilities of `SortedSet`, plus `lower`, `floor`, `ceiling`, `higher`, `pollFirst`, `pollLast`, and range views with inclusive bounds | Need to find neighboring elements or navigate by order |

`TreeSet` is a common implementation of `NavigableSet`. In Java 21, it is also a `SequencedSet`, so methods from these interfaces can be used through an appropriate reference type.

## Order Is Determined by Natural Ordering or Comparator

If no comparator is passed, a sorted set uses the elements' natural ordering. The element type usually must implement `Comparable`. For example, `Integer` is sorted in ascending numerical order:

```java
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> scores = new TreeSet<>();
scores.add(70);
scores.add(90);
scores.add(80);

System.out.println(scores); // [70, 80, 90]
```

If a different rule is needed, pass a `Comparator` to the constructor. The following example sorts scores in descending order:

```java
import java.util.Comparator;
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> scores = new TreeSet<>(Comparator.<Integer>reverseOrder());
scores.addAll(List.of(70, 90, 80));

System.out.println(scores); // [90, 80, 70]
System.out.println(scores.first()); // 90
System.out.println(scores.last());  // 70
```

`first()` and `last()` are always interpreted in the sorted set's order. When using a reversed comparator, the first element is the one that comes first according to the comparator, so it is not necessarily the smallest value in natural order.

With a custom comparator, the comparison result has the following meaning:

- Negative value: the first element comes before the second element.
- Value `0`: the two elements are considered to occupy the same position in the sorted set's order.
- Positive value: the first element comes after the second element.

For example, names can be sorted by length first, then alphabetically to distinguish names of the same length:

```java
import java.util.Comparator;
import java.util.List;
import java.util.SortedSet;
import java.util.TreeSet;

Comparator<String> byLengthThenName =
        Comparator.comparingInt(String::length)
                .thenComparing(Comparator.naturalOrder());

SortedSet<String> names = new TreeSet<>(byLengthThenName);
names.addAll(List.of("Lan", "An", "Binh", "Chi"));

System.out.println(names); // [An, Chi, Lan, Binh]
```

A comparator is part of the data rules, not merely presentation. Changing the comparator can change element positions, search results, range views, and even whether two values are treated as duplicates.

## Relationship Between Comparator and Set Uniqueness

With `TreeSet`, two elements are considered duplicates if the comparator returns `0` when comparing them. This can differ from `equals()`.

For example, `BigDecimal.compareTo()` considers `4.0` and `4.00` to have the same numeric value, whereas `BigDecimal.equals()` considers them different because of their different scales:

```java
import java.math.BigDecimal;
import java.util.TreeSet;

var values = new TreeSet<BigDecimal>();
values.add(new BigDecimal("4.0"));
values.add(new BigDecimal("4.00"));

System.out.println(values.size()); // 1
System.out.println(values.first()); // 4.0
```

The sorted set keeps only one element because `BigDecimal`'s natural ordering returns `0` for these two values. This is the correct behavior under `TreeSet`'s ordering rules, but since the comparator is inconsistent with `equals()`, this usage does not strictly conform to the general `Set` contract.

If the application needs to keep both representations, add a distinguishing criterion to the comparator or use another suitable collection. With strings, for instance, a case-insensitive comparator collapses `"An"` and `"AN"` into the same element. A tie-breaker can be added to distinguish them:

```java
import java.util.Comparator;
import java.util.TreeSet;

Comparator<String> caseInsensitiveThenExact =
        String.CASE_INSENSITIVE_ORDER.thenComparing(Comparator.naturalOrder());

var names = new TreeSet<>(caseInsensitiveThenExact);
names.add("An");
names.add("AN");

System.out.println(names.size()); // 2
```

Prefer a comparator consistent with `equals()` when a sorted set is used as a general `Set`. The comparator must also define a consistent, transitive ordering and must not change behavior while elements are stored in the tree. Do not mutate fields used for comparison while elements are inside a `TreeSet`, because the tree structure does not automatically re-sort after such changes.

## Navigation Operations of NavigableSet

`NavigableSet` provides four operations for finding elements close to a value:

| Method | Meaning in Comparator Order |
| --- | --- |
| `lower(e)` | Greatest element strictly preceding `e` |
| `floor(e)` | Greatest element preceding or equal to `e` |
| `ceiling(e)` | Least element following or equal to `e` |
| `higher(e)` | Least element strictly following `e` |

Example with natural numeric ordering:

```java
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> numbers = new TreeSet<>(
        List.of(10, 20, 30, 40, 50));

System.out.println(numbers.lower(30));   // 20
System.out.println(numbers.floor(30));   // 30
System.out.println(numbers.ceiling(31)); // 40
System.out.println(numbers.higher(30));  // 40
```

If no matching element exists, these methods return `null`. If you need to retrieve and simultaneously remove the first or last element in the current order, use `pollFirst()` or `pollLast()`:

```java
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> numbers = new TreeSet<>(List.of(10, 20, 30));

System.out.println(numbers.pollFirst()); // 10
System.out.println(numbers.pollLast());  // 30
System.out.println(numbers);             // [20]
```

First and last here are still based on the comparator. With a reversed comparator, `pollFirst()` retrieves the element that comes first in the reversed order.

## Creating Subsets by Value Range

`SortedSet` has `subSet(from, to)`, `headSet(to)`, and `tailSet(from)`. By the `SortedSet` contract, `subSet(from, to)` includes the lower bound and excludes the upper bound; `headSet(to)` excludes the upper bound; `tailSet(from)` includes the lower bound.

`NavigableSet` adds overloads allowing you to explicitly specify whether each bound is inclusive:

```java
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> numbers = new TreeSet<>(
        List.of(10, 20, 30, 40, 50));

NavigableSet<Integer> range = numbers.subSet(20, true, 40, false);
System.out.println(range); // [20, 30]

NavigableSet<Integer> upToThirty = numbers.headSet(30, true);
System.out.println(upToThirty); // [10, 20, 30]

NavigableSet<Integer> fromThirty = numbers.tailSet(30, false);
System.out.println(fromThirty); // [40, 50]
```

These subsets are views backed by the original set, not independent copies. Changes through the view are reflected in the original set if the operation falls within the valid range; changes to the original set are also visible through the view. Attempting to add an out-of-range element to the view may throw `IllegalArgumentException`.

Range bounds are always interpreted in comparator order. With a reversed comparator, the range `subSet(from, ..., to, ...)` must also be specified in that reversed direction; if `from` comes after `to` according to the comparator, the call will be invalid.

If independent data is needed, copy the elements from the view into another collection. Do not keep a view longer than the scope in which its boundary rules remain appropriate for application logic.

## SortedSet in Java 21 Is a SequencedSet, but Disallows Setting Front/End Manually

Java 21 brings ordered collections into the unified `SequencedCollection` model. `SortedSet` extends `SequencedSet`, so methods such as `getFirst()`, `getLast()`, and `reversed()` can be used alongside existing sorting APIs.

```java
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> numbers = new TreeSet<>(List.of(10, 20, 30));

System.out.println(numbers.getFirst()); // 10
System.out.println(numbers.getLast());  // 30
System.out.println(numbers.reversed()); // [30, 20, 10]
```

`reversed()` returns a reverse-ordered view, without creating a new independent tree. The comparator of the reversed view also reflects the reversed sorting direction. Valid changes made through the view are reflected in the original set.

However, `SortedSet` does not allow arbitrarily inserting an element at the front or end using `addFirst()` or `addLast()`. These methods throw `UnsupportedOperationException` because element positions must be determined by natural ordering or the comparator. `TreeSet` follows that rule as well.

```java
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> numbers = new TreeSet<>(List.of(10, 20, 30));

numbers.add(25); // Valid: 25 is placed according to comparator order.
// Each of the following calls, if run individually, throws UnsupportedOperationException:
// numbers.addFirst(5);
// numbers.addLast(40);
```

Even when `5` is currently the smallest or `40` is currently the largest, two-ended positioning operations should not be used. A sorted set guarantees positions via its comparator, so use `add()` and let the structure determine the position. If business logic requires manually changing order by access or update time, consider `LinkedHashSet` instead of `TreeSet`.

## Null and Comparator

With natural ordering, `TreeSet` cannot compare `null` and typically throws `NullPointerException` when adding this value. A custom comparator can define how to order `null`, but this should only be done if `null` is genuinely a valid value in the model. Even if the comparator supports `null`, navigation methods return `null` when no element is found, so a `null` result can make it hard to distinguish between a null element and a missing result. In many applications, rejecting `null` inputs is the clearer choice.

## When Should You Choose SortedSet or NavigableSet?

| Need | Suitable Choice |
| --- | --- |
| Only need deduplication, no order needed | `HashSet` |
| Need insertion-order iteration and moving elements at both ends | `LinkedHashSet` / `SequencedSet` |
| Need deduplication and sorting by comparator | `SortedSet`, commonly `TreeSet` |
| Need neighboring-element lookup, lower/higher elements, or inclusive ranges | `NavigableSet` |
| Need duplicate elements or index-based access | `List` |

Choose a sorted set when ordering is an inherent property of the data, such as rankings, timestamps, or codes sorted by business rules. If ordering merely reflects the most recent addition or update, an insertion-order-based sequenced set is usually more appropriate.

## Adoption Workflow in Java 21 Projects

1. **Determine the meaning of order.** Is order determined by a comparator or by insertion/update time?
2. **Choose the interface.** Use `SortedSet` for ordering and basic ranges; use `NavigableSet` if neighboring-element lookup or detailed boundary operations are needed.
3. **Choose the comparator.** Decide between natural ordering or a custom comparator; use `thenComparing()` if a tie-breaker is needed.
4. **Verify equality.** Ensure the comparator does not unintentionally treat two objects that differ under `equals()` as the same element, unless that is an intentional business rule.
5. **Use range views carefully.** Remember that `subSet`, `headSet`, `tailSet`, and `reversed()` return views backed by the original set.
6. **Do not force positions manually.** For sorted sets, use `add()`; `addFirst()` and `addLast()` are unsupported because the comparator determines positions.
7. **Compile targeting Java 21.** `SortedSet` is a `SequencedSet` starting in Java 21, allowing `getFirst()`, `getLast()`, and `reversed()` alongside existing sorting APIs.

`SortedSet` and `NavigableSet` fit when element order must reflect a consistent comparison rule. Java 21 integrates them with the Sequenced Collections model to provide uniform first, last, and reversed views. Nevertheless, order remains determined by the comparator; use `add()` to insert elements and only use `addFirst()`/`addLast()` with sequenced sets that allow positional control.
