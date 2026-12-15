# Views Linked to the Backing Set and Bounded Elements Within a Range

## 1. A Working Window Over the Same Data

Suppose a set of scores currently contains `[10, 20, 30, 40, 50]`. A feature only processes scores from 20 to 40, inclusive at both ends.

There are two different ways to organize the data:

- Create a separate set containing the scores currently within that range.
- Create a **view** that shows only the portion in the range, yet remains linked to the original set.

`NavigableSet`'s range methods serve the second approach. With `TreeSet`, the view is backed by the original data: changes in the backing set can appear in the view, and changes through the view can mutate the backing set itself. See the [TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html) contract.

Illustrative declaration inside a method:

```java
NavigableSet<Integer> scores =
        new TreeSet<>(List.of(10, 20, 30, 40, 50));
NavigableSet<Integer> window =
        scores.subSet(20, true, 40, true);
```

This snippet requires importing `NavigableSet`, `TreeSet`, and `List` from `java.util`.

The model to keep in mind is: **one stored dataset → multiple views → each view has a range rule → operations apply to shared data**. This behavior still applies in modern Java; the standalone example below uses Java 17 or later.

## 2. How Does Bidirectional Linking Manifest?

With `window` representing the closed interval `[20, 40]`:

| Operation | Observed effect |
| --- | --- |
| `scores.add(25)` | 25 appears in both backing set and window |
| `scores.add(60)` | 60 is in backing set, does not appear in window |
| `window.add(35)` | 35 is added to backing set |
| `window.remove(30)` | 30 is removed from backing set |
| `window.clear()` | Elements currently in [20, 40] are removed from backing set |

Creating a view does not add, remove, or copy elements on its own. If an application holds the `window` variable across multiple steps, the visible contents are not frozen at creation time.

You can visualize it as:

```text
scores: 10 | 20  25  30  35  40 | 50  60
            <---- window ---->
```

This is a data relationship, not something requiring a "sync view" call after every change. Nor are these two separate sets sending events to each other.

Bidirectional linking must be accounted for in function design. A function that accepts `window` and calls `clear()` can actually delete part of the data held elsewhere via `scores`.

## 3. A View's Range Is a Fixed Condition

In the example, the bound is always `20 ≤ score ≤ 40` in natural integer order. It does not change to "from the current first element to the current last element" after each operation.

If all contents of `window` are deleted:

- The view becomes empty.
- The condition `[20, 40]` remains intact.
- Adding 28 via the view is still valid and makes 28 appear in the backing set.
- Adding 45 via the view is still invalid, even though the view is empty.

Bounds also do not need to exist in the data. A view `[22, 38]` might initially contain only 30; if 25 is later added to the backing set, the view sees 25 as well.

The range affects queries too. If the backing set has 10 while the view contains only 22, `window.lower(22)` returns `null`; queries do not step outside the window to fetch 10.

## 4. Adding Out of Range Differs from Checking/Removing Out of Range

For a range view on `TreeSet<Integer>`, with valid integer arguments:

| Call on window=[20, 40] | Result |
| --- | --- |
| `window.contains(10)` | `false`, even though backing set has 10 |
| `window.remove(10)` | `false`, backing set keeps 10 |
| `window.add(45)` | Throws `IllegalArgumentException` |
| `window.add(20)` when 20 is present | `false`, because element already exists and is within range |

The key point is that **adding out of range is not a no-op**. The view does not widen its bounds to accept that element.

If an upper bound is exclusive, such as `subSet(20, true, 40, false)`, adding 40 is also out of range. This holds true even when 40 is already present in the backing set.

Range methods and boundary-inclusion flags are specified in [NavigableSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableSet.html). Here you must read both the bounds and the flags, not just compare the smallest/largest visible values.

## 5. Runnable Program: Tracking Base, View, and Copy

The program creates a modifiable view, a read-only wrapper around that view, and a separate copy. It deliberately tests out-of-range operations to observe exceptions.

Save file `LinkedSetViewDemo.java`:

```java
import java.util.Collections;
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

public class LinkedSetViewDemo {
    public static void main(String[] args) {
        NavigableSet<Integer> scores =
                new TreeSet<>(List.of(10, 20, 30, 40, 50));
        NavigableSet<Integer> window =
                scores.subSet(20, true, 40, true);
        NavigableSet<Integer> readOnly =
                Collections.unmodifiableNavigableSet(window);
        NavigableSet<Integer> copy = new TreeSet<>(window);

        System.out.println("initial.view=" + window);
        System.out.println("view.contains.10="
                + window.contains(10));
        System.out.println("view.remove.10="
                + window.remove(10));
        System.out.println("base.still.has.10="
                + scores.contains(10));

        scores.add(25);
        System.out.println("view.after.base.add=" + window);
        System.out.println("readonly.after.base.add=" + readOnly);
        System.out.println("copy.after.base.add=" + copy);

        window.add(35);
        System.out.println("base.after.view.add=" + scores);
        window.remove(30);
        System.out.println("base.after.view.remove=" + scores);

        try {
            window.add(45);
        } catch (IllegalArgumentException ex) {
            System.out.println("outside.add=IllegalArgumentException");
        }

        try {
            readOnly.add(28);
        } catch (UnsupportedOperationException ex) {
            System.out.println("readonly.add=UnsupportedOperationException");
        }

        NavigableSet<Integer> inner =
                window.subSet(25, true, 35, true);
        inner.add(33);
        System.out.println("inner=" + inner);
        System.out.println("view.after.inner.add=" + window);

        window.clear();
        System.out.println("base.after.view.clear=" + scores);
        System.out.println("view.after.clear=" + window);
        System.out.println("copy.after.clear=" + copy);

        scores.add(22);
        scores.add(60);
        System.out.println("base.after.more=" + scores);
        System.out.println("view.after.more=" + window);
        System.out.println("view.lower.22=" + window.lower(22));

        scores.clear();
        window.add(28);
        System.out.println("base.restored.by.view=" + scores);
        System.out.println("view.restored=" + window);
        System.out.println("readonly.restored=" + readOnly);
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 LinkedSetViewDemo.java
java LinkedSetViewDemo
```

Stdout:

```text
initial.view=[20, 30, 40]
view.contains.10=false
view.remove.10=false
base.still.has.10=true
view.after.base.add=[20, 25, 30, 40]
readonly.after.base.add=[20, 25, 30, 40]
copy.after.base.add=[20, 30, 40]
base.after.view.add=[10, 20, 25, 30, 35, 40, 50]
base.after.view.remove=[10, 20, 25, 35, 40, 50]
outside.add=IllegalArgumentException
readonly.add=UnsupportedOperationException
inner=[25, 33, 35]
view.after.inner.add=[20, 25, 33, 35, 40]
base.after.view.clear=[10, 50]
view.after.clear=[]
copy.after.clear=[20, 30, 40]
base.after.more=[10, 22, 50, 60]
view.after.more=[22]
view.lower.22=null
base.restored.by.view=[28]
view.restored=[28]
readonly.restored=[28]
```

Key observations:

1. Checking/removing 10 via the view does not touch 10 in the backing set.
2. 25 added in the backing set appears immediately in both `window` and `readOnly`, but not in `copy`.
3. Adding 35 and removing 30 via the view mutates the backing set.
4. `clear()` deletes only the visible window; 10 and 50 remain in the backing set.
5. After the backing set is completely cleared, that same old view still works to add 28 within its range.

The two `catch` blocks serve to observe the contract in the example. In applications, validate mutation permissions and input conditions before making changes.

## 6. A Read-Only View Can Still Change What It Sees

`Collections.unmodifiableNavigableSet(window)` prevents mutations through that wrapper. It does not freeze the source set: when the source changes, readers still see the new data. See [Collections.unmodifiableNavigableSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableNavigableSet(java.util.NavigableSet)).

Distinguish three intents:

| Intent | Organization |
| --- | --- |
| Allow directly mutating part of the backing data | Use a range view |
| Allow reading only while continuing to see backing changes | Wrap the view with `unmodifiableNavigableSet` |
| Keep a separate set of elements at retrieval time | Create `new TreeSet<>(window)` |

If you need a separate copy that cannot be structurally modified through the result, wrap the copy:

```java
NavigableSet<Integer> snapshot =
        Collections.unmodifiableNavigableSet(new TreeSet<>(window));
```

This is an illustrative snippet inside a method with the existing imports. `window` has type `NavigableSet<Integer>`, so the constructor accepting a sorted source preserves the source's ordering rule.

A structural copy is not a deep copy. If elements are mutable objects, both sets can still reference the same objects. Nor does a read-only wrapper make fields inside elements immutable.

## 7. Sub-Views Only Narrow Within Granted Bounds

The example program creates `inner=[25,35]` from `window=[20,40]`. Adding 33 via `inner` appears in both `window` and `scores`: layered views rest on shared data.

However, you cannot use a parent view to request a range outside its bounds. If you need `[10,45]`, you must start from an appropriate source set; requesting that range on `window` is rejected with `IllegalArgumentException`.

This rule checks the defined range, not just currently present elements. Even if the backing set contains no elements between 41 and 45, requesting to widen the upper bound from 40 to 45 is still invalid.

If the parent view excludes bound 40, a child view cannot turn 40 into an included bound. Therefore, when working across layers, preserve both boundary values and inclusion/exclusion flags.

A `descendingSet()` taken from a view also remains linked to the shared data; it reverses observation direction without creating a separate set or removing existing range bounds.

## 8. Mutating Data While Traversing

The fact that a view is linked to the backing set does not mean a running iterator can arbitrarily tolerate any change in the backing set.

With `TreeSet`, mutating structure during traversal via another access path can cause the iterator to report `ConcurrentModificationException`. This detection mechanism is not a cross-thread safety guarantee and should not be relied on as a program correctness condition.

If you need to remove the currently visited element, use the iterator of a set that supports removal:

```java
// Illustrative: window is a view over a modifiable TreeSet.
for (Iterator<Integer> it = window.iterator(); it.hasNext();) {
    int score = it.next();
    if (score < 30) {
        it.remove();
    }
}
```

This snippet requires importing `java.util.Iterator`. It removes elements below 30 belonging to the view, and removes them from the backing set as well. Under the [Iterator.remove](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html#remove()) contract, removal applies to the element just returned by `next()` and cannot be called twice for the same `next()` call.

Do not assume that a change in the backing set "outside the range being iterated" is always harmless to a specific implementation's iterator. If data must be mutated across multiple steps, keep traversal phases and mutation phases clearly separated.

## 9. Assumptions That Easily Break Business Logic

- **Deleting from a filtered result thinking it only deletes a temporary copy:** with a view, the backing data is affected. Name variables like `activeRangeView` or create a copy when independence is required.
- **Checking empty and thinking the view is defunct:** empty is just the current data state; bounds and linkage persist.
- **Using out-of-range add as a check that returns false:** violating bounds throws an exception; `false` from add generally indicates the element already exists.
- **Assuming a read-only wrapper is a data snapshot:** the wrapper still looks through a live source.
- **Assuming addAll is transactional:** adding multiple elements does not automatically mean all succeed or nothing changes. If an out-of-range element is encountered, do not assume prior changes were rolled back.
- **Assuming a view has its own synchronization:** shared data remains subject to the concurrency conditions of the source structure. Sharing a view does not solve multiple threads mutating the same set.

## 10. Practice

Create base `[5, 10, 15, 20, 25]` and view `[10,20)`:

1. Add 12 via the base and predict the view.
2. Remove 15 via the view and predict the base.
3. Call `view.remove(25)`: what is the return value, and does the base still have 25?
4. Is adding 20 via the view valid?
5. Make a copy of the view, then call `view.clear()`: what remains in each place?

Guide in exact operation order: (1) view becomes `[10,12,15]`; (2) base becomes `[5,10,12,20,25]`; (3) returns `false`, base keeps 25; (4) no, bound 20 is excluded; (5) copy retains `[10,12]`, base has `[5,20,25]`, view is empty.

Before passing a range result to another function, determine whether it is a view or a copy, whether the recipient is allowed to mutate it, and which elements the bounds permit.
