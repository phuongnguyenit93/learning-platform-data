# Reversed View of SequencedSet

`SequencedSet` is a collection that both guarantees unique elements like `Set` and has a defined encounter order (iteration order) like `SequencedCollection`. In Java 21, this interface adds the `reversed()` method to provide a view whose order is the reverse of the original set.

A reversed view is useful when you need to iterate over data from newest to oldest, process the last element first, or display reverse order without creating a new set. However, it is important to clearly understand the difference between a view and a copy, how mutating data through the view works, and the specific behavior of implementations such as `LinkedHashSet` and `TreeSet`.

## 1. SequencedSet and Encounter Order

`SequencedSet<E>` belongs to the `java.util` package and was added in Java 21. This interface extends both `Set<E>` and `SequencedCollection<E>`.

A `SequencedSet` has two characteristics:

- **Contains no duplicate elements:** follows the `Set` contract.
- **Has a defined encounter order:** traversal operations observe elements from first to last.

For example, `LinkedHashSet` maintains insertion order:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class Main {
    public static void main(String[] args) {
        SequencedSet<String> names = new LinkedHashSet<>();

        names.add("An");
        names.add("Bình");
        names.add("Chi");

        System.out.println(names); // [An, Bình, Chi]
    }
}
```

In this example, the first element is `An` and the last element is `Chi`. Encounter order is an important part of how data is observed when iterating over the set.

Not every `Set` is a `SequencedSet`. For instance, the declared type `Set<E>` does not provide an encounter order contract. If you need to call `reversed()`, the variable must have type `SequencedSet<E>` or an appropriate subtype.

## 2. reversed() Creates a Reverse-Ordered View

Syntax:

```java
SequencedSet<E> reversed = original.reversed();
```

The `reversed()` method returns a `SequencedSet` whose encounter order is reversed compared to the original set:

- The last element of the original set becomes the first element of the view.
- The first element of the original set becomes the last element of the view.
- The relative order of elements in between is also reversed.

Example:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class Main {
    public static void main(String[] args) {
        SequencedSet<String> original = new LinkedHashSet<>();
        original.add("A");
        original.add("B");
        original.add("C");

        SequencedSet<String> reversed = original.reversed();

        System.out.println(original); // [A, B, C]
        System.out.println(reversed); // [C, B, A]
    }
}
```

Here, `reversed` is the reverse-ordered view of `original`. This perspective lets you process data from back to front without writing an index-counting loop or creating an intermediate list.

The return type is `SequencedSet<E>`, so the view preserves both contracts: encounter order and element uniqueness.

## 3. A View Differs from a Copy

A reversed view should not be mistaken for an independent copy. The `SequencedSet.reversed()` contract specifies that the view's order is the reverse of the original collection. If the implementation allows modifications through the view, those changes are written directly to the backing collection.

For `LinkedHashSet`, the Java 21 documentation explicitly specifies both directions: modifications to the view are propagated to the original set and modifications to the original set are reflected in the view.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class Main {
    public static void main(String[] args) {
        SequencedSet<String> original = new LinkedHashSet<>();
        original.add("A");
        original.add("B");
        original.add("C");

        SequencedSet<String> reversed = original.reversed();

        reversed.removeFirst();

        System.out.println(reversed); // [B, A]
        System.out.println(original); // [A, B]
    }
}
```

`removeFirst()` on the view removes the first element in the reversed order, which is the last element of the original set. Thus, `C` is removed from both perspectives.

Note one implementation-dependent point in the general interface contract: if the view supports modification, operations through the view are written to the backing collection, whereas whether direct modifications to the backing collection are reflected in the view may depend on the implementation. With `LinkedHashSet`, the documentation guarantees that changes to the original set are visible in the view and vice versa. When using another implementation, check its specific contract.

### 3.1. When an Independent Copy Is Needed

If you need a set with reversed order whose data structure is independent of the original set, create an explicit copy:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class Main {
    public static void main(String[] args) {
        SequencedSet<String> original = new LinkedHashSet<>();
        original.add("A");
        original.add("B");
        original.add("C");

        SequencedSet<String> reversedCopy =
                new LinkedHashSet<>(original.reversed());

        original.add("D");

        System.out.println(original);     // [A, B, C, D]
        System.out.println(reversedCopy); // [C, B, A]
    }
}
```

The `LinkedHashSet` constructor takes elements in the iterator order of the input collection. Because the input is the reversed view, the copy is created with order `[C, B, A]`. Afterwards, adding `D` to the original set does not alter the structure of the copy.

This is a shallow copy: the two sets have separate structures, but they may still reference the same element objects. If elements are mutable objects, changes to an object's internal state can still be observed through both sets.

## 4. Two-Ended Operations on the Reversed View

Two-ended methods on the view are interpreted according to the reversed order. With an implementation that supports modification such as `LinkedHashSet`, operating on one end of the view corresponds to the opposite end of the original set.

| Operation on reversed view | Corresponding effect on original set |
|---|---|
| `getFirst()` | Reads the last element of the original set |
| `getLast()` | Reads the first element of the original set |
| `addFirst(e)` | Moves/adds `e` to the end of the original set |
| `addLast(e)` | Moves/adds `e` to the beginning of the original set |
| `removeFirst()` | Removes the last element of the original set |
| `removeLast()` | Removes the first element of the original set |

Example:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class Main {
    public static void main(String[] args) {
        SequencedSet<String> original = new LinkedHashSet<>();
        original.add("A");
        original.add("B");
        original.add("C");

        SequencedSet<String> reversed = original.reversed();

        reversed.addFirst("D");

        System.out.println(reversed); // [D, C, B, A]
        System.out.println(original); // [A, B, C, D]

        reversed.addLast("B");

        System.out.println(reversed); // [D, C, A, B]
        System.out.println(original); // [B, A, C, D]
    }
}
```

The call `reversed.addFirst("D")` places `D` at the front of the view, corresponding to the end of the original set. In the next call, `B` already exists; `reversed.addLast("B")` moves it to the end of the view, corresponding to the front of the original set.

The mappings above describe the ordering semantics. Actual mutability still depends on whether the implementation supports that operation.

## 5. Uniqueness and Moving Elements in LinkedHashSet

A notable feature of `LinkedHashSet` in Java 21 is that `addFirst` and `addLast` can change the position of an existing element.

This differs from `add(E)`: if an element is already in `LinkedHashSet`, calling `add` again does not change the encounter order. In contrast:

- `addFirst(e)` ensures `e` is the first element; if already present, it is moved to the front.
- `addLast(e)` ensures `e` is the last element; if already present, it is moved to the end.

This rule also applies when operating through the reversed view, except the front/end positions are interpreted in the view's order.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class Main {
    public static void main(String[] args) {
        SequencedSet<String> original = new LinkedHashSet<>();
        original.add("A");
        original.add("B");
        original.add("C");

        SequencedSet<String> reversed = original.reversed();
        reversed.addFirst("A");

        System.out.println(reversed); // [A, C, B]
        System.out.println(original); // [B, C, A]
    }
}
```

Element `A` is already in the set. Moving it to the front of the reversed view corresponds to moving it to the end of the original set. The set still contains only one `A` element, because `SequencedSet` maintains uniqueness.

Do not generalize this element-moving behavior to every implementation of `SequencedSet`. This is behavior supported by `LinkedHashSet` and specifically documented for that class.

## 6. Iterating and Processing Data in Reverse Order

A reversed view reverses the order for encounter-order-sensitive operations. You can use enhanced `for`, `forEach`, an iterator, or the Stream API directly on the view.

Iteration example:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class Main {
    public static void main(String[] args) {
        SequencedSet<String> recentFiles = new LinkedHashSet<>();
        recentFiles.add("report.csv");
        recentFiles.add("summary.pdf");
        recentFiles.add("diagram.png");

        for (String file : recentFiles.reversed()) {
            System.out.println(file);
        }
    }
}
```

Output:

```text
diagram.png
summary.pdf
report.csv
```

You can create a stream following the reversed encounter order:

```java
recentFiles.reversed()
        .stream()
        .forEachOrdered(System.out::println);
```

Use `forEachOrdered` when you need to preserve encounter order in a stream terminal operation. With parallel processing, `forEach` does not guarantee that actions execute in encounter order.

## 7. reversed View of SortedSet and TreeSet

`SortedSet` and `TreeSet` also belong to the `SequencedSet` hierarchy. However, their order is determined by natural ordering or a `Comparator`, rather than insertion order.

For a sorted set, `reversed()` provides a view ordered in reverse of the current sorting order. Example:

```java
import java.util.SequencedSet;
import java.util.SortedSet;
import java.util.TreeSet;

class Main {
    public static void main(String[] args) {
        SortedSet<Integer> numbers = new TreeSet<>();
        numbers.add(2);
        numbers.add(5);
        numbers.add(9);

        SequencedSet<Integer> descending = numbers.reversed();

        System.out.println(numbers);   // [2, 5, 9]
        System.out.println(descending); // [9, 5, 2]
    }
}
```

With `TreeSet`, the reversed view follows the reversed comparison order. When adding an element with `add`, its position is determined by the comparator, not an arbitrary position chosen by the caller.

Therefore, `SortedSet` does not support `addFirst` and `addLast`; these two methods throw `UnsupportedOperationException` because forcing an element to either end could violate the sorted order. Do not apply `LinkedHashSet` element-moving examples to `TreeSet`.

## 8. equals and hashCode Do Not Consider Encounter Order

Even though `SequencedSet` has a defined iteration order, the `equals` and `hashCode` contracts still follow `Set`. Two sets containing the same elements are equal regardless of encounter order.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class Main {
    public static void main(String[] args) {
        SequencedSet<String> first = new LinkedHashSet<>();
        first.add("A");
        first.add("B");
        first.add("C");

        SequencedSet<String> second = new LinkedHashSet<>();
        second.add("C");
        second.add("B");
        second.add("A");

        System.out.println(first);          // [A, B, C]
        System.out.println(second);         // [C, B, A]
        System.out.println(first.equals(second)); // true
    }
}
```

The two sets have different display orders, yet `equals` returns `true` because they have the same set of elements. If business requirements need to compare order as well, switch to a structure with an order-sensitive equality contract, such as `List`, or write a custom encounter-order comparison.

## 9. Mutability, Synchronization, and Iterator Limitations

Not every reversed view allows modification. If the original set does not support add/remove operations, the corresponding view may also reject mutating operations with `UnsupportedOperationException`.

In addition, `LinkedHashSet` is not synchronized. A reversed view does not add thread safety on its own. If multiple threads access the set concurrently and at least one thread modifies it, the program needs an appropriate synchronization mechanism.

While iterating over the set or view, avoid structurally modifying the set through another reference at the same time. The iterator of `LinkedHashSet` is fail-fast and may throw `ConcurrentModificationException` when it detects structural modification outside the iterator. This is a best-effort error-detection mechanism, not a synchronization mechanism, and must not be relied upon to ensure correctness across threads.

## 10. Common Mistakes

| Issue | Cause | How to Handle |
|---|---|---|
| Calling `reversed()` on a variable typed only as `Set` | `Set` does not commit to encounter order and does not declare this method | Use an appropriate implementation or declare the type as `SequencedSet` |
| Thinking the reversed view is a copy | Confusing a view with an independent collection | Create `new LinkedHashSet<>(original.reversed())` if a copy is needed |
| Assuming every change on the original set always appears in every reversed view | Reflection of changes may depend on the implementation | Check the contract; LinkedHashSet guarantees two-way synchronization |
| Adding a duplicate element with `addFirst` and expecting a second copy | Set does not allow duplicate elements | With LinkedHashSet, the existing element is moved to the requested position |
| Using `addFirst` or `addLast` on TreeSet | Order is controlled by the comparator | Use `add` to insert according to the sorted order |
| Comparing two sets and expecting order to affect `equals` | Set equality ignores encounter order | Use List or a separate order comparison |
| Assuming a reversed view is thread-safe | The view does not add synchronization on its own | Synchronize access and modification on the backing collection consistently |

## 11. How to Apply in Java 21

When you need to process a `SequencedSet` in reverse order, choose the approach based on your goal:

1. Use `reversed()` to iterate or read data from back to front without creating a new collection.
2. Use operations directly on the view if the implementation supports modification and you want to mutate the original collection through the view.
3. Create a new `LinkedHashSet` from the reversed view if you need an independent structure with reversed order.
4. Distinguish the behavior of `LinkedHashSet` from `SortedSet`: a linked set allows positioning elements at both ends, whereas a sorted set preserves comparator order.
5. Do not rely on encounter order when using `Set`'s `equals` or `hashCode`.
6. Review mutability and synchronization if the collection is shared across multiple parts of the application.

`reversed()` lets Java 21 handle reverse order directly on a `SequencedSet`. Understanding views, uniqueness, per-implementation semantics, and Set equality helps avoid unnecessary copies while keeping data behavior aligned with the program's intent.

## References

- [Oracle Java SE 21 API — SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html)
- [Oracle Java SE 21 API — LinkedHashSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashSet.html)
- [Oracle Java SE 21 API — SortedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html)
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
