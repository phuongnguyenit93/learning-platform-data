# descendingSet and descendingIterator in NavigableSet

## 1. Two Different Needs When Reading in Reverse Order

Suppose a `NavigableSet<Integer>` currently has the order `[10, 20, 30, 40]`. We want to read from 40 down to 10. There are two needs:

- Only need a single reverse pass to print or process each element.
- Need to continue working with a set in reversed order: getting first/last, finding neighbors, creating ranges, or adding/removing elements.

`descendingIterator()` serves the first need, returning an `Iterator<E>`. `descendingSet()` serves the second need, returning a `NavigableSet<E>` that is a **reverse-order view** of the current set.

| Property | descendingSet() | descendingIterator() |
| --- | --- | --- |
| Return type | `NavigableSet<E>` | `Iterator<E>` |
| Purpose | Work with a set in reverse order | Traverse once in reverse order |
| Has `first`, `last`, `lower`, `subSet` | Yes | No |
| Has traversal position state | Each iterator created from the view has its own state | Yes |
| Independent data copy | No | No |
| Can mutate the backing set | Yes, if the view supports those operations | `remove()` can delete if supported |

Both methods are still used in modern Java. The examples in this lesson run on Java 17 or later and use `TreeSet` as the concrete implementation.

## 2. "Reverse" Means Reversing the Current Order

### 2.1. Order is not necessarily ascending numeric

A `TreeSet` uses natural ordering or a specified `Comparator`. `descendingSet()` reverses **that order**.

```text
Set in natural order:
[1, 2, 3]
Reversed view:
[3, 2, 1]

Set already using Comparator.reverseOrder():
[3, 2, 1]
Reversed view of this set:
[1, 2, 3]
```

Therefore, do not interpret the name `descending` as a promise that "numeric values always decrease". For people's names sorted by length and then alphabetically, it reverses that entire comparison rule.

Creating the view does not change the backing set's comparator or element positions. The backing set still has the same order when calling `iterator()`; only the view uses the opposite direction.

### 2.2. Two corresponding ways to traverse

For the same set s, the following two approaches have the same traversal order when data does not change:

```java
// Illustrative snippet where s is NavigableSet<E>.
Iterator<E> firstWay = s.descendingIterator();
Iterator<E> secondWay = s.descendingSet().iterator();
```

Each iterator is an object with its own state. Calling `next()` on the first iterator does not automatically advance the second iterator.

To traverse again from the beginning, create a new iterator. An exhausted iterator does not rewind automatically, and `Iterator` has no `previous()` operation like `ListIterator`.

The reverse-view and reverse-iterator contracts are described in the [NavigableSet API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableSet.html).

## 3. descendingSet Is a Linked View

### 3.1. One dataset, two observation directions

Consider:

```java
// Illustrative snippet, requires importing java.util.* or the corresponding types.
NavigableSet<Integer> base =
        new TreeSet<>(List.of(10, 20, 30, 40));
NavigableSet<Integer> descending = base.descendingSet();
```

The two variables do not represent two independent data stores:

```text
base                   descending
10 -> 20 -> 30 -> 40    40 -> 30 -> 20 -> 10
         same elements, two viewing orders
```

With `TreeSet`, changes are reflected across both sides:

| Operation | Effect |
| --- | --- |
| `descending.add(25)` | Backing set gets 25 in its sorted position |
| `base.remove(10)` | View no longer has 10 |
| `base.add(50)` | 50 appears first in the reverse view |
| `descending.clear()` | Removes all elements visible through this view from the backing set |

For a bounded reverse subset, `clear()` removes only elements within that subset's range, not every element of the backing set. It must still be treated as mutating shared data.

`add` is not a "insert at front of list" operation. An element is always placed according to the comparator, not by desired position or insertion time.

### 3.2. Reversing the view twice

`s.descendingSet().descendingSet()` has the same observable order and contents as s.

This is behavioral equivalence. Do not write code relying on the assumption that both expressions always have the same object identity under `==`. What matters is the order, elements, and linked relationship to the original data.

### 3.3. A view is not a snapshot

Creating `descending` today and adding elements to `base` later will change the contents read from the view. If you need to preserve results at a point in time, make a copy under controlled data access conditions.

Options:

```java
// Illustrative snippet: descending has type NavigableSet<Integer>.
NavigableSet<Integer> setCopy = new TreeSet<>(descending);
List<Integer> listCopy = new ArrayList<>(descending);
```

In the first statement, the constructor taking `SortedSet` is chosen because `NavigableSet` extends `SortedSet`; the copy preserves the source's order/comparator. The second statement preserves the traversal order at copy time in a list.

If the source is only declared as type `Collection`, the `TreeSet(Collection)` constructor is contracted to use natural ordering. When you want to state the comparator explicitly and avoid depending on the static type at the call site:

```java
// Illustrative snippet creating an independent set, keeping the source's comparator.
NavigableSet<Integer> setCopy =
        new TreeSet<>(descending.comparator());
setCopy.addAll(descending);
```

A structural copy is a shallow copy: if elements are mutable objects, both structures still hold references to the same objects. Nor is a copy automatically immutable.

## 4. Operations on the View Must Be Read in the New Order

### 4.1. first and last

With ascending backing set `[10, 20, 30, 40]`:

```text
base.first()       -> 10
base.last()        -> 40
descending.first() -> 40
descending.last()  -> 10
```

On an empty set, `first()` and `last()` throw `NoSuchElementException`. Having a view does not fabricate a dummy first/last element.

### 4.2. Navigation also reverses direction

With values `[10, 20, 30, 40]`, on the reverse view:

```text
descending.lower(30)  -> 40
descending.higher(30) -> 20
```

Under the reversed comparator, 40 comes before 30 and 20 comes after 30. Do not carry over the ascending set's numeric smaller/larger intuition unchanged. The equality-acceptance rules of `floor` and `ceiling` remain the same, but the search side is relative to the new order.

### 4.3. Ranges also follow the reversed comparator

Suppose the view currently has:

```text
[50, 40, 30, 25, 20]
```

To get the segment from 40 up to before 20 in this order:

```java
// Illustrative snippet in a context with variable descending.
NavigableSet<Integer> window =
        descending.subSet(40, true, 20, false);
```

The result is `[40, 30, 25]`. The start includes 40, and the end excludes 20.

Conversely, `descending.subSet(20, true, 40, false)` passes the two bounds in the wrong order for the view's comparator, so `TreeSet` throws `IllegalArgumentException`.

Similarly, `headSet` means the segment before a target in the active order; `tailSet` means the segment from the target onward. On a descending view, "before" can be numbers greater than the target. Write out the observed order before choosing the two range bounds.

## 5. descendingIterator: Single-Pass Lifecycle

### 5.1. hasNext and next

Traversal pattern:

```java
// Illustrative snippet, s is NavigableSet<Integer>.
Iterator<Integer> iterator = s.descendingIterator();
while (iterator.hasNext()) {
    Integer value = iterator.next();
    System.out.println(value);
}
```

- `hasNext()` asks whether any elements remain to be fetched.
- `next()` fetches the next element in reverse direction and advances the position.
- `next()` when exhausted throws `NoSuchElementException`.

An empty set still produces an iterator; `hasNext()` returns `false`. There is no need to call `next()` to check emptiness.

An iterator is a one-way traversal tool. It does not re-sort data on its own, does not store all results into a list, and does not support indexed access.

### 5.2. Removing the current element during traversal

`TreeSet`'s iterator supports `remove()`. After a `next()` call, call `remove()` to delete the element just returned:

```java
// Illustrative snippet with a TreeSet referenced via s.
Iterator<Integer> iterator = s.descendingIterator();
while (iterator.hasNext()) {
    int value = iterator.next();
    if (value >= 40) {
        iterator.remove();
    }
}
```

This removal affects the backing set and related views. Do not replace it with `s.remove(value)` directly inside the loop and expect the iterator to adjust automatically.

With `TreeSet`'s iterator, calling `remove()` before `next()`, or calling it twice for the same `next()` result, causes `IllegalStateException`. On a non-modifiable implementation or wrapper, removal may be unsupported and throw `UnsupportedOperationException`. Mutability must be checked against the contract of the actual set, not solely from the `NavigableSet` type.

### 5.3. External modifications during traversal

`TreeSet`'s iterator is fail-fast: a structural modification outside the iterator, including via another view, can be detected with `ConcurrentModificationException`.

Incorrect example of coordinating operations:

```java
// Faulty illustrative snippet; do not use as a handling pattern.
Iterator<Integer> iterator = base.descendingIterator();
while (iterator.hasNext()) {
    int value = iterator.next();
    if (value == 40) {
        base.add(45); // Structural modification outside the iterator.
    }
}
```

Fail-fast is a best-effort bug-detection mechanism, not a synchronization lock or a guarantee that every modification throws at the exact same moment. Do not use the presence or absence of this exception to prove a program is thread-safe. See iterator and synchronization contracts in the [TreeSet API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html).

If you want to traverse and modify in multiple ways, typical options are removing only via the iterator, collecting changes to apply afterward, or traversing an appropriate copy. Each approach has different semantics regarding what data is observed.

## 6. Complete Program

Save as **DescendingSetDemo.java**. The `collect` helper only gathers one iterator pass into a list for convenient printing and comparison; `descendingIterator()` itself does not create this list.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Iterator;
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

public class DescendingSetDemo {
    static <E> List<E> collect(Iterator<E> iterator) {
        List<E> result = new ArrayList<>();
        while (iterator.hasNext()) result.add(iterator.next());
        return result;
    }

    public static void main(String[] args) {
        NavigableSet<Integer> base =
                new TreeSet<>(List.of(10, 20, 30, 40));
        NavigableSet<Integer> descending = base.descendingSet();
        System.out.println("Base: " + base);
        System.out.println("View: " + descending);
        System.out.println("Descending iterator: " +
                collect(base.descendingIterator()));
        System.out.println("View iterator: " +
                collect(descending.iterator()));

        descending.add(25);
        System.out.println("After view.add(25): " + base);
        base.remove(10);
        base.add(50);
        System.out.println("After base changes: " + descending);
        System.out.println("View first/last: " +
                descending.first() + "/" + descending.last());

        NavigableSet<Integer> window =
                descending.subSet(40, true, 20, false);
        System.out.println("View range: " + window);
        System.out.println("View lower(30): " + descending.lower(30));
        System.out.println("View higher(30): " + descending.higher(30));
        try {
            descending.subSet(20, true, 40, false);
        } catch (IllegalArgumentException ex) {
            System.out.println("Ascending bounds rejected");
        }

        Iterator<Integer> iterator = base.descendingIterator();
        while (iterator.hasNext()) {
            int value = iterator.next();
            if (value >= 40) iterator.remove();
        }
        System.out.println("After iterator.remove: " + base);
        System.out.println("View after removal: " + descending);

        NavigableSet<Integer> setCopy = new TreeSet<>(descending);
        List<Integer> listCopy = new ArrayList<>(descending);
        base.add(35);
        System.out.println("Live view: " + descending);
        System.out.println("Set copy: " + setCopy);
        System.out.println("List copy: " + listCopy);
        System.out.println("Double descending: " +
                descending.descendingSet());

        NavigableSet<Integer> alreadyDescending =
                new TreeSet<>(Comparator.reverseOrder());
        alreadyDescending.addAll(List.of(1, 2, 3));
        System.out.println("Reverse comparator base: " + alreadyDescending);
        System.out.println("Reverse of that: " +
                alreadyDescending.descendingSet());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 DescendingSetDemo.java
java DescendingSetDemo
```

Standard output:

```text
Base: [10, 20, 30, 40]
View: [40, 30, 20, 10]
Descending iterator: [40, 30, 20, 10]
View iterator: [40, 30, 20, 10]
After view.add(25): [10, 20, 25, 30, 40]
After base changes: [50, 40, 30, 25, 20]
View first/last: 50/20
View range: [40, 30, 25]
View lower(30): 40
View higher(30): 25
Ascending bounds rejected
After iterator.remove: [20, 25, 30]
View after removal: [30, 25, 20]
Live view: [35, 30, 25, 20]
Set copy: [30, 25, 20]
List copy: [30, 25, 20]
Double descending: [20, 25, 30, 35]
Reverse comparator base: [3, 2, 1]
Reverse of that: [1, 2, 3]
```

Points to verify:

1. Both initial iterators yield the same reverse order.
2. Adding through the view adds the element to the backing set; modifying the backing set changes the view.
3. The range on the view uses start 40 before end 20.
4. Removing via the iterator updates both the backing set and the view.
5. Neither copy receives element 35 added afterward.
6. Reversing a set that already uses a reverse comparator yields ascending numeric order.

## 7. Costs and Application Choices

With `TreeSet`, the view shares the underlying data tree without copying and re-sorting all n elements. Creating an iterator also does not mean materializing a reversed list of n elements. Iterating the entire tree via an iterator takes O(n) time; lookups or insertions/deletions on the tree still rely on the balanced tree structure.

Do not assume every `NavigableSet` implementation has the same internal cost or that both directions always have identical speed. When bidirectional performance matters, measure with the specific implementation and data volume.

Copying into an `ArrayList` requires O(n) memory for references; copying into a set requires additional storage structure. A linked view saves copying, yet it retains a connection to the backing set and observes changes made to the backing set.

Choose by need:

| Need | Suitable approach |
| --- | --- |
| Print larger IDs first once | `descendingIterator()` |
| Loop with for-each in reverse direction | `for (E value : s.descendingSet())` |
| Find first/last or a range in reverse order | `descendingSet()` |
| Keep exported report results independent of later set edits | Create a copy, ensuring copying happens on stable data |
| Read only the k largest current elements | Reverse iterator with a counter k, when base order is ascending |
| Repeatedly retrieve and remove elements from one end | Pick the appropriate endpoint poll operation; that mutates data, unlike traversal |

If data can be mutated concurrently, copying also requires coordination; a copy constructor does not automatically lock the source set. `TreeSet` is not inherently safe for multi-threaded access with mutations.

The set keeps only unique elements according to comparison order. If you need a ranking with multiple entries sharing the same score, do not accidentally use a score-only comparator and lose the other entries. The set's uniqueness rule still holds when viewed in reverse.

## 8. Common Mistakes

| Mistake | Consequence or fix |
| --- | --- |
| Treating `descendingSet` as a copy | Adding/removing on one side changes the other side |
| Treating a reverse iterator as a `ListIterator` | No `previous`, no indexed access |
| Re-traversing with an exhausted iterator | Create a new iterator for a new pass |
| Calling `next` without knowing if data remains | Use `hasNext` first |
| Calling `remove` twice after one `next` | Violates the iterator lifecycle |
| Modifying `base` while a view's iterator is running | May trigger concurrent modification detection |
| Using ascending bounds on a descending view | The two bounds may violate comparator order |
| Thinking `lower` always gives a smaller number | Read relations according to the view's comparator |
| Using `==` to test double reversal | Rely on behavior/order, not object identity |
| Copying under an unsuitable source type and losing the comparator | Choose the constructor explicitly or pass the comparator |

## 9. Practice

1. With ascending set `[2, 5, 8]`, create a reverse view and a reverse iterator. Both passes must produce `8, 5, 2`.
2. Add 6 through the view. The backing set must become `[2, 5, 6, 8]`; the view must become `[8, 6, 5, 2]`.
3. On that view, create `subSet(8, true, 5, false)`. The result must be `[8, 6]`. Explain why swapping the two bounds is no longer valid.
4. Use a reverse iterator to remove numbers greater than 5. The final backing set must be `[2, 5]`, without needing to catch `ConcurrentModificationException` to finish the operation.
5. Create a copy in reverse order before deleting. After deleting from the original data, verify the copy retains the old contents and state the "shallow copy" limitation if elements are mutable objects.
6. Create two fresh iterators from the same set, pull one element with the first iterator, then pull one element with the second iterator. Both must start at the same reversed end without sharing position.

Determine whether you need **a view of the set** or **a single traversal pass**, then verify comparator order and mutation permissions. Those three factors determine the proper use of `descendingSet()` and `descendingIterator()`.
