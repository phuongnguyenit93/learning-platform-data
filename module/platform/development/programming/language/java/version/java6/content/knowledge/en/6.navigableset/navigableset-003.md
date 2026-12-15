# first, last, pollFirst, and pollLast in NavigableSet

## 1. Reading Endpoints or Removing Them from the Set?

`NavigableSet<E>` is an ordered set that supports lookups by ordering relationship and operations at both ends. The four methods in this lesson serve a practical question: **do you need to inspect the first/last element, or retrieve and remove it for processing?**

For example, a set of IDs currently ordered as `[10, 20, 30, 40]`:

- View the ID at the front while keeping data intact: use `first()`.
- View the ID at the end while keeping data intact: use `last()`.
- Retrieve the ID at the front and simultaneously remove it from the set: use `pollFirst()`.
- Retrieve the ID at the end and simultaneously remove it from the set: use `pollLast()`.

"First" and "last" are determined by the **ordering of the set or view in use**, not by when elements were added.

`first()` and `last()` are inherited from `SortedSet`; `pollFirst()` and `pollLast()` belong to the `NavigableSet` contract. These methods still apply in current Java. See [SortedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html) and [NavigableSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

## 2. Distinction Table to Remember

| Method | When elements exist | Removes element? | When empty |
| --- | --- | --- | --- |
| `first()` | Returns first element in current order | No | Throws `NoSuchElementException` |
| `last()` | Returns last element in current order | No | Throws `NoSuchElementException` |
| `pollFirst()` | Returns first element in current order | Yes | Returns `null` |
| `pollLast()` | Returns last element in current order | Yes | Returns `null` |

All return type `E`; the core differences lie in the side effect on the set and how the empty state is represented. The table follows the contracts at [SortedSet.first/last](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html) and [NavigableSet.pollFirst/pollLast](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

A way to choose by intent:

- "The set must have data here; I only need to peek at an endpoint": `first` or `last`.
- "If data exists, take it out; running out of data is normal": `pollFirst` or `pollLast`.
- "It might be empty, but I only want to inspect without removing": check emptiness then read under controlled access; do not substitute `poll` because it mutates data.

## 3. Sort Order Determines First and Last

With `TreeSet<Integer>` using natural order, smaller numbers precede larger ones. If you add `40, 10, 30, 20`, `first()` returns 10 and `last()` returns 40.

With `Comparator.reverseOrder()`, 40 comes before 30, then 20, 10. Then `first()` returns 40 and `last()` returns 10. Therefore, do not memorize "first is always the smallest number" without specifying **according to which order**.

For business objects, a comparator can sort by due date, priority level, or another key. "First" is then the object standing first under that rule. Design the comparison rule before using endpoint methods to decide which task is processed next. See [the role of Comparator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Comparator.html).

This is also a `Set`: not a list keeping all duplicates or a queue ordered by arrival time. When two values are considered equal by the comparator, `TreeSet` keeps only one representative. If different tasks with the same priority must all be retained, the comparison rule needs to distinguish them appropriately while ensuring consistency with `equals`. See [TreeSet ordering and uniqueness rules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html).

## 4. Complete Example Running on Java 17+

Save file `NavigableSetEndsDemo.java`:

```java
import java.util.Comparator;
import java.util.List;
import java.util.NavigableSet;
import java.util.NoSuchElementException;
import java.util.TreeSet;

public class NavigableSetEndsDemo {
    private static void showEmptyRead(NavigableSet<Integer> set,
                                      boolean readFirst) {
        String name = readFirst ? "first" : "last";
        try {
            Integer value = readFirst ? set.first() : set.last();
            System.out.println("empty " + name + "=" + value);
        } catch (NoSuchElementException ex) {
            System.out.println("empty " + name + "=NoSuchElementException");
        }
    }

    public static void main(String[] args) {
        NavigableSet<Integer> numbers =
                new TreeSet<>(List.of(40, 10, 30, 20, 20));

        System.out.println("initial=" + numbers);
        System.out.println("first=" + numbers.first());
        System.out.println("last=" + numbers.last());
        System.out.println("after reads=" + numbers);
        System.out.println("pollFirst=" + numbers.pollFirst());
        System.out.println("pollLast=" + numbers.pollLast());
        System.out.println("remaining=" + numbers);

        Integer value;
        while ((value = numbers.pollFirst()) != null) {
            System.out.println("drain=" + value);
        }
        System.out.println("empty pollFirst=" + numbers.pollFirst());
        System.out.println("empty pollLast=" + numbers.pollLast());
        showEmptyRead(numbers, true);
        showEmptyRead(numbers, false);

        NavigableSet<Integer> single = new TreeSet<>(List.of(7));
        System.out.println("single first/last="
                + single.first() + "/" + single.last());
        System.out.println("single size=" + single.size());
        System.out.println("single pollFirst=" + single.pollFirst());
        System.out.println("single pollLast=" + single.pollLast());

        NavigableSet<Integer> base = new TreeSet<>(List.of(10, 20, 30));
        NavigableSet<Integer> descending = base.descendingSet();
        System.out.println("descending=" + descending);
        System.out.println("descending first=" + descending.first());
        System.out.println("descending last=" + descending.last());
        System.out.println("descending pollFirst=" + descending.pollFirst());
        System.out.println("base after pollFirst=" + base);
        System.out.println("descending pollLast=" + descending.pollLast());
        System.out.println("base after pollLast=" + base);

        NavigableSet<Integer> reversed =
                new TreeSet<>(Comparator.reverseOrder());
        reversed.addAll(List.of(10, 20, 30));
        System.out.println("reverse comparator=" + reversed);
        System.out.println("reverse first/last="
                + reversed.first() + "/" + reversed.last());
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 NavigableSetEndsDemo.java
java NavigableSetEndsDemo
```

Output:

```text
initial=[10, 20, 30, 40]
first=10
last=40
after reads=[10, 20, 30, 40]
pollFirst=10
pollLast=40
remaining=[20, 30]
drain=20
drain=30
empty pollFirst=null
empty pollLast=null
empty first=NoSuchElementException
empty last=NoSuchElementException
single first/last=7/7
single size=1
single pollFirst=7
single pollLast=null
descending=[30, 20, 10]
descending first=30
descending last=10
descending pollFirst=30
base after pollFirst=[10, 20]
descending pollLast=10
base after pollLast=[20]
reverse comparator=[30, 20, 10]
reverse first/last=30/10
```

## 5. Reading the Output Across State Changes

### first and last only observe

After calling `first()` and `last()`, the set remains `[10, 20, 30, 40]`. No element is consumed.

This is useful when displaying both ends of a data range or checking existing bounds. Calling them repeatedly in a single-threaded program that does not modify the set returns the same endpoints.

### pollFirst and pollLast mutate

After `pollFirst()`, 10 is returned and the data becomes `[20, 30, 40]`. A subsequent `pollLast()` returns 40, leaving `[20, 30]`.

Do not call `pollFirst()` just to print a value for testing if you still want to preserve the data. Ignoring the return value does not cancel the removal effect.

### When there is only one element

With `[7]`, both `first()` and `last()` return 7; size stays 1. This is the **same single element**, not two positions holding two copies.

After `pollFirst()`, the set is empty; the next `pollLast()` returns `null`. Reversing the two operations causes the first poll-last to receive 7 and the next poll-first to receive `null`.

### Draining loop until empty

The program uses:

```java
Integer value;
while ((value = numbers.pollFirst()) != null) {
    System.out.println("drain=" + value);
}
```

Each iteration removes one element and processes the element just received. For a set of numbers containing no `null`, the loop stops once drained; when finished, the original data has been consumed.

If you only want to iterate while preserving data, use a regular traversal loop. Do not use the loop above as a way to "read a list".

## 6. descendingSet Reverses First/Last Meaning and Shares Data

`base.descendingSet()` creates a reverse-order view, not an independent copy. In the example, `base` sees `[10, 20, 30]`, while `descending` sees `[30, 20, 10]`.

Therefore:

- `descending.first()` is 30.
- `descending.last()` is 10.
- `descending.pollFirst()` removes 30; `base` also loses 30.
- The next `descending.pollLast()` removes 10; `base` has only 20 left.

This view is where the operation is actually invoked; you must consider its order when reading "first" and "last". The reverse-view contract is described at [NavigableSet.descendingSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

If you need to test polling endpoints while keeping the original set intact, create a copy with the same order first. Illustrative example, assuming `source` is `NavigableSet<Integer>`:

```java
NavigableSet<Integer> copy = new TreeSet<>(source);
Integer removedFromCopy = copy.pollFirst();
// source is not modified by operations on copy.
```

The `TreeSet` constructor accepting `SortedSet` preserves the same order as the source. This is a structural copy; element objects themselves may still be shared. See [TreeSet constructors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html).

## 7. Handling Empty Sets and null Correctly

### Avoid auto-unboxing before checking

The following snippet can throw `NullPointerException` when the set is empty:

```java
// numbers is NavigableSet<Integer>.
int value = numbers.pollFirst();
```

The cause is that `pollFirst()` returns an `Integer` whose value is `null`, and Java then attempts to auto-unbox it to `int`. Keep the reference type to check:

```java
Integer value = numbers.pollFirst();
if (value != null) {
    int actualNumber = value;
    // Process actualNumber.
}
```

Do not assign a fake number like `-1` to represent empty if `-1` can also be valid data.

### Do not assume every NavigableSet forbids null

The example in this lesson uses `TreeSet<Integer>` in natural order with non-null data. A `TreeSet` configured with a comparator that accepts `null` can behave differently. The `NavigableSet` API notes the ambiguity of return values when an implementation permits `null` elements. See [notes on null](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

If a set permits `null`, a "poll until null is returned" loop can stop right after retrieving the `null` element itself, while other elements remain. In a design using `null` as the empty signal, enforce a clear rule that the data contains no nulls.

## 8. Common Mistakes When Applying

### Treating first as the first element added

`NavigableSet` uses a sorting rule. To preserve arrival order and duplicate elements, use a structure suited to that requirement; switching from `first` to `pollFirst` does not change the nature of the set.

### Splitting "read then remove" when you actually want to poll

Illustrative code:

```java
Integer next = numbers.first();
numbers.remove(next);
```

In a single-threaded situation where data is non-empty and not modified in between, this achieves the goal of taking the first element. However, it expresses the intent across two operations and requires separate empty-handling. When you want to retrieve and remove an endpoint with `null` indicating empty, `pollFirst()` is more direct.

Do not infer from the name `poll` that every implementation is thread-safe. `TreeSet` is not self-synchronized; if threads share it and any thread modifies data, an appropriate coordination mechanism is required. Checking `isEmpty()` then calling `first()` also does not turn two calls into an atomic operation. See [TreeSet synchronization rules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html).

### Polling and removing during a for-each loop

Do not call `pollFirst()` or `pollLast()` to mutate the same `TreeSet` directly inside a for-each loop over it and expect the iterator to remain valid. If the goal is to consume elements one by one until empty, use a draining loop as in the example; if removing conditionally during traversal, use an approach compatible with the iterator or a conditional-removal API.

### Forgetting mutation permissions

`first` and `last` are read operations. `pollFirst` and `pollLast` are mutating operations; do not assume a read-only set or view supports them. Check the contract of the concrete object before calling removal operations.

## 9. Self-Check and Practice

1. For the natural-order set `[2, 5, 9]`, call `first()`, `pollLast()`, and `last()` in sequence. The returned values are 2, 9, and 5 respectively; the final set is `[2, 5]`.
2. With the same data but using a reverse comparator, predict the results before running. Explain based on position in the comparator order, not merely numeric magnitude.
3. Create a `descendingSet`, drain all elements using `pollFirst()`, then inspect the backing set. Explain why the backing set is also empty.
4. Write tests for three cases: empty set, single-element set, and multi-element set. For `first/last`, verify data stays unchanged; for `pollFirst/pollLast`, check both the return value and the remaining contents.
5. Modify the program to print elements in order without removing them. Verify that size before and after does not change.
