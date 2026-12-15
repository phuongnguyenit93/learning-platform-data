# Java 10 — List.copyOf: Element Order Follows Source Iteration Order

## Lesson Objectives

`List.copyOf(Collection<? extends E> source)` was introduced in **Java 10** to create an **unmodifiable** `List` from an existing collection. An important characteristic that is often misunderstood is that **the order of the result is precisely the iteration order of the source collection's elements at the time of copying**.

After this lesson, you will be able to:
1. Accurately explain the concept of **source iteration order** and how it differs from insertion order, sorted order, or an order you implicitly expect.
2. Predict the result of `List.copyOf` from `List`, `LinkedHashSet`, and `TreeSet`, and understand why you must not predict a fixed order from `HashSet`.
3. Distinguish a **structurally fixed** resulting list from a **view** into the original collection and from **deep immutability** of the element objects.
4. Choose how to make the order explicit before calling `copyOf` when application correctness depends on ordering.
5. Write examples and tests that enforce the collection's contract, avoiding assumptions that happen to pass on one JDK or a single run.

The lesson focuses on APIs and rules **still applicable on Java 17, Java 21, and modern JDKs**. Main examples use Java 17+; one Java 21 extension has its version level explicitly noted. No deprecated APIs or legacy mechanisms are needed.

## 1. The Official Contract of `List.copyOf`

Signature:

```java
static <E> List<E> copyOf(Collection<? extends E> coll)
```

This is an **API signature for reference**, not a method declaration you write yourself in your class.

Essential semantics:

- The input is a `Collection`, not necessarily a `List`.
- The output is a `List` that does not allow adding, removing, or replacing elements via structural/content-modifying list operations.
- The output contains the elements taken from the source collection **in the exact order in which that collection is iterated**.
- If, after copying, the source collection changes structurally (elements added/removed/reordered), the resulting list does not reflect those changes.
- The source collection and its elements must not be `null`; otherwise, `copyOf` throws `NullPointerException`.
- If the input is already a suitable unmodifiable list, the implementation may reuse the instance. **Do not rely on `==` to verify that a copy occurred.**

The ordering point is directly specified in Oracle's `List.copyOf` documentation: the result preserves the iteration order of the passed-in collection. This is an **API contract**, not merely incidental behavior of `ArrayList`.

### 1.1. Visualizing as an Element Sequence

Suppose the source collection's iterator yields in turn:

```text
"C"  ->  "A"  ->  "B"  ->  "A"
```

Then:

```text
List.copyOf(source) = ["C", "A", "B", "A"]
                       0    1    2    3
```

Conceptual formula: if valid iteration over the source yields `e0, e1, …, en-1`, then the resulting list has element `ei` at index `i`. No implicit sorting or deduplication step is performed by `List.copyOf`.

**Misinterpretation to avoid:** "Preserves order" **does not mean** "always in the order added to the collection," "always ascending," or "always identical across all runs." Only when the **source collection itself has an iteration order contract matching that order** does the copied list carry that corresponding guarantee.

### 1.2. "Iteration Order" and "Encounter Order"

`Iteration order` is the order in which a collection yields its elements when iterated. In stream processing, the term `encounter order` is also commonly used to express the order in which elements are supplied by the stream source when a defined order exists. For `List.copyOf`, stick to **the iterator/iteration contract of `Collection`**, without assuming every source has a meaningful order.

A `List` has positions from 0 to `size() - 1`, so iterating in list order is clear. A `Set`, on the other hand, may:
- Preserve insertion order (`LinkedHashSet`);
- Preserve order according to a comparator (`TreeSet`);
- Make no ordering commitment (`HashSet`, `Set.of`).

`List.copyOf` can create a `List` from **any** of the sources above, but the determinism of the resulting order depends on the source.

## 2. Comparison Table of Common Sources

| Source passed to `List.copyOf` | Source iteration order contract | Resulting list order |
|---|---|---|
| `ArrayList`, `LinkedList`, or `List.of` | By index in the list | **Exact element order of the list** |
| `LinkedHashSet` used in standard insertion order | By first insertion order of elements; re-inserting an existing element does not change order in the standard case | **Exact iteration order of `LinkedHashSet`** |
| `TreeSet` | By natural order or configured `Comparator` | **Exact order iterated by the sorted set** |
| `HashSet` | **No order guaranteed**, including stability over time | Preserves the order provided by the iterator during that copy, **but no fixed order is guaranteed upfront** |
| `Set.of(...)` | Iteration order is unspecified | Do not assert an order based solely on how `Set.of` arguments were written |
| `LinkedHashMap.values()` or `entrySet()` | By map iteration order (typically key insertion order for default `LinkedHashMap`) | Exact order of the collection view provided by the map |
| `HashMap.values()` | No meaningful order guaranteed | Do not infer key insertion order or alphabetical order |
| `TreeMap.values()` | By key order maintained by the map | List of values in key order; **not** automatically sorted by value |

**Note on `LinkedHashMap`:** it can be configured in access-order mode; in that case, iteration order is not necessarily key insertion order. Always rely on the contract and configuration of **the actual source**.

**Note on `TreeSet`:** a comparator may produce descending order or custom rules; `List.copyOf` does not "switch back to natural order." It preserves the order that the collection itself yields.

## 3. Simplest Case: Source Is a `List`

Suppose the source is an `ArrayList`:

```java
var source = new ArrayList<>(List.of("C", "A", "B", "A"));
var copy = List.copyOf(source);
```

This is a **code snippet**; it requires importing `java.util.ArrayList` and `java.util.List` and placing inside a method.

Result of `copy`:

```text
[C, A, B, A]
```

Key facts:

- The first element is still `"C"`, even though `"A"` would come first alphabetically.
- Both occurrences of `"A"` **remain** because `List` allows duplicate elements.
- Calling `copy.get(0)` returns `"C"`, and `copy.get(1)` returns `"A"`; `List.copyOf` does not create a set.
- After copying, if elements of `source` are added, removed, or reordered, the positions and count of elements in `copy` **do not change** accordingly.

Therefore, a requirement like "keep the given order for display" fits `List.copyOf` if the source is already a `List` in the right order. However, if the requirement is "display sorted ascending by name," sorting must be performed **before creating the result**, as `copyOf` does not do that itself.

## 4. Complete Java 17+ Example: Four Source Types and Verifying the Rules

Save as **`SourceOrderDemo.java`**:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.TreeSet;

public class SourceOrderDemo {
    public static void main(String[] args) {
        // List: preserves both order and duplicate elements.
        var source = new ArrayList<>(List.of("C", "A", "B", "A"));
        var snapshot = List.copyOf(source);

        // Source changes later: snapshot does not change structurally.
        source.clear();
        source.add("D");
        System.out.println("listCopy=" + snapshot);
        System.out.println("sourceAfter=" + source);

        // LinkedHashSet: preserves first-insertion order, no duplicates.
        var insertionOrder = new LinkedHashSet<>(List.of("C", "A", "B"));
        System.out.println("linkedSetCopy=" + List.copyOf(insertionOrder));

        // TreeSet: iterates in natural order of String.
        var sorted = new TreeSet<>(List.of("C", "A", "B"));
        System.out.println("treeSetCopy=" + List.copyOf(sorted));

        // HashSet: do not test a specific order because the API makes no promise.
        var unordered = new HashSet<>(List.of("C", "A", "B"));
        var arbitraryOrder = List.copyOf(unordered);
        System.out.println("hashSetSize=" + arbitraryOrder.size());
        System.out.println("hashSetMembers="
                + arbitraryOrder.containsAll(List.of("A", "B", "C")));

        // Resulting list is unmodifiable.
        try {
            snapshot.add("E");
        } catch (UnsupportedOperationException ex) {
            System.out.println("unmodifiable=true");
        }

        // Null elements in the source are rejected.
        var withNull = new ArrayList<String>();
        withNull.add(null);
        try {
            List.copyOf(withNull);
        } catch (NullPointerException ex) {
            System.out.println("nullRejected=true");
        }
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 SourceOrderDemo.java
java SourceOrderDemo
```

**Exact stdout** of the program, without relying on random `HashSet` order:

```text
listCopy=[C, A, B, A]
sourceAfter=[D]
linkedSetCopy=[C, A, B]
treeSetCopy=[A, B, C]
hashSetSize=3
hashSetMembers=true
unmodifiable=true
nullRejected=true
```

Reading the output:

1. `source` starts as `[C, A, B, A]`. `snapshot` preserves both order and duplicates; even though the source changes to `[D]`, the snapshot list stays `[C, A, B, A]`.
2. `LinkedHashSet` iterates in insertion order, so the resulting list is `[C, A, B]`.
3. `TreeSet` with `String` and its natural comparator iterates `A`, `B`, `C`, so the result is `[A, B, C]`.
4. `HashSet` makes no ordering guarantee; the example only checks **size and element membership**, without comparing against a fixed order.
5. `snapshot.add(...)` is rejected with `UnsupportedOperationException`.
6. `List.copyOf` rejects a source with a `null` element with `NullPointerException`.

If you merely run `System.out.println(List.copyOf(new HashSet<>(...)))` on your machine, you might observe an order that looks stable; do not write tests or algorithms based on that coincidental observed result.

## 5. Why Doesn't `List.copyOf(HashSet)` Have a Reliable Order?

The statement "`List.copyOf` preserves the source's iteration order" **is still true** even for `HashSet`. However, the contract of `HashSet` does not define an iteration order, so no canonical sequence of elements exists for callers to predict.

Consider:

```java
var set = new HashSet<>(List.of("C", "A", "B"));
var result = List.copyOf(set);
```

This is a snippet that requires importing `HashSet` and `List`.

You can trust that `result` is a list containing the exact three elements `A`, `B`, `C` (and is unmodifiable), but **you should not assert** that the result must be `[C, A, B]` or `[A, B, C]`.

Reasons:
- `HashSet` is backed by a hash table; iterator order is not part of its public contract.
- Order can be affected by internal state, hash codes, table resizing, how the set was constructed, or the implementation/JDK.
- A copied list has stable positions once created; that **does not turn `HashSet`'s order into an order guaranteed by Java across runs**.

**Review rule:** if correctness depends on ordering, a `HashSet` source is a sign that the order must be made explicit before copying. Do not solve it by adding `List.copyOf` and hoping "converting to a List automatically gives insertion order."

### 5.1. Watch Out for `Set.copyOf` and `Set.of`

`List.copyOf`, `Set.copyOf`, and `List.of` are different APIs:

- `List.of(a, b, c)` has existed since **Java 9** and creates a list ordered exactly according to the supplied elements.
- `List.copyOf(collection)` has existed since **Java 10** and preserves the exact iteration order of the source collection; it allows equal elements to appear multiple times.
- `Set.copyOf(collection)` has existed since **Java 10** and creates an unmodifiable set; it **does not promise to preserve the order** of the source list and does not keep duplicates in the list sense.
- `Set.of(a, b, c)` has existed since **Java 9**; do not treat argument listing order as a guaranteed iterator order.

In particular:

```java
var first = List.of("C", "A", "B");
var copiedList = List.copyOf(first);             // [C, A, B]
var copiedSet = Set.copyOf(first);
var backToList = List.copyOf(copiedSet);         // Order not guaranteed
```

This is an illustrative snippet requiring `import java.util.List;` and `import java.util.Set;`.

Passing data through a `Set` that makes no ordering guarantee can **lose the original order information**. Calling `List.copyOf` in a later step cannot reconstruct an order that the source no longer guarantees.

## 6. To Get a Deterministic Order, Specify Order at the Source

`List.copyOf` is not a sorting method. When output must follow a specific rule, **sort or construct an ordered collection before copying**.

### 6.1. Preserving Insertion Order While Removing Duplicates

```java
var source = List.of("C", "A", "B", "A");
var uniqueByFirstAppearance = new LinkedHashSet<>(source);
var result = List.copyOf(uniqueByFirstAppearance);
// result: [C, A, B]
```

This is a snippet requiring imports of `List` and `LinkedHashSet`. `LinkedHashSet` handles **deduplication + keeping the first occurrence**. `List.copyOf` preserves the exact resulting iteration order provided by `LinkedHashSet`. The two steps have distinct roles.

### 6.2. Alphabetical Order While Keeping Duplicates

```java
var source = List.of("C", "A", "B", "A");
var sorted = new ArrayList<>(source);
sorted.sort(String::compareTo);
var result = List.copyOf(sorted);
// result: [A, A, B, C]
```

This is a snippet requiring imports of `List` and `ArrayList`. `sort` makes the ordering requirement explicit; `List.copyOf` freezes the list structure after sorting. Both `A` elements remain, unlike converting through a `TreeSet`.

If other rules are needed (descending, case-insensitive, by multiple business fields), pass an appropriate `Comparator` rather than defaulting to `String` comparison.

### 6.3. Ascending Order Without Duplicates

```java
var source = List.of("C", "A", "B", "A");
var sortedUnique = new TreeSet<>(source);
var result = List.copyOf(sortedUnique);
// result: [A, B, C]
```

This is a snippet requiring imports of `List` and `TreeSet`. `TreeSet` determines order and uniqueness by comparison; `List.copyOf` simply turns the existing iteration order into an unmodifiable list.

**Note:** `TreeSet`'s comparator determines when two elements are considered equal in position in the set. Do not use `TreeSet` "just to sort" if you need to keep all duplicate records.

### 6.4. If Order Does Not Matter, Do Not Create Unnecessary Expectations

When the goal is merely returning a set of unique labels, a `Set` may be an API type that expresses intent better than `List`. Converting a `HashSet` to a `List` just for a convenient return type can lead downstream code to accidentally rely on `get(0)` when that position has no real meaning.

Decide based on the **data contract**: whether order is meaningful, whether duplicates are allowed, and whether index access is needed.

## 7. Structural Snapshot Differs from an Unmodifiable View

This is an important distinction when saying `List.copyOf` "preserves order."

- `List.copyOf(source)` produces an unmodifiable list that **does not change upon subsequent modifications to the source collection**.
- `Collections.unmodifiableList(source)` creates a **view that cannot be modified through the view**, but when `source` itself changes, the view can **reflect** those changes.

Both APIs remain useful in modern Java, but their contracts differ. `Collections.unmodifiableList` does not by itself provide a snapshot independent of the source.

Standalone runnable example, save as **`SnapshotVsViewDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class SnapshotVsViewDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("B", "A"));
        var view = Collections.unmodifiableList(source);
        var copy = List.copyOf(source);

        source.add("C");

        System.out.println("view=" + view);
        System.out.println("copy=" + copy);
    }
}
```

```bash
javac --release 17 SnapshotVsViewDemo.java
java SnapshotVsViewDemo
```

```text
view=[B, A, C]
copy=[B, A]
```

With the view, adding `C` to the source causes `view` to see `C` as well. With `copyOf`, the resulting list retains the exact `[B, A]` structure obtained. If, after copying, the source is sorted or has elements removed, the positions in `copy` do not mutate correspondingly.

**Do not write a test `copy != source` to verify a snapshot.** If the source is already a suitable unmodifiable list, `copyOf` may reuse the instance; the important contract is content, order, and unmodifiability per the API rules, not object identity.

## 8. "Unmodifiable" Does Not Mean Deeply Immutable

`List.copyOf` does not deep-copy element objects. It holds **references to the elements**. If an element can mutate internally, that mutation is still observable through the resulting list.

Runnable example, save as **`MutableElementDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class MutableElementDemo {

    static final class Label {
        String value;

        Label(String value) {
            this.value = value;
        }

        @Override
        public String toString() {
            return value;
        }
    }

    public static void main(String[] args) {
        var item = new Label("old");
        var source = new ArrayList<>(List.of(item));
        var copy = List.copyOf(source);

        item.value = "new";
        source.add(new Label("another"));

        System.out.println("copy=" + copy);
        System.out.println("source=" + source);
        System.out.println("sameElement=" + (copy.get(0) == item));
    }
}
```

```bash
javac --release 17 MutableElementDemo.java
java MutableElementDemo
```

```text
copy=[new]
source=[new, another]
sameElement=true
```

The structure of `copy` still has **one element at index 0**; the object at that index is the same `item` instance, and its property changed from `"old"` to `"new"`. Meanwhile `source` received a second element. This does not violate the contract of `List.copyOf`.

When data requires a **completely immutable** snapshot, use immutable value objects or create appropriate copies of each element before passing them to `copyOf`. Copying elements depends on the data model; `List.copyOf` does not do it for you.

## 9. Notes When Using `List.copyOf` with `Stream` or `Map`

### 9.1. Results from a `Stream`

Suppose a stream iterates over ordered elements. On Java 17+, you can write:

```java
var source = List.of("C", "A", "B");
var ordered = source.stream()
        .sorted()
        .toList();
var snapshot = List.copyOf(ordered);
// [A, B, C]
```

`Stream.toList()` has existed since **Java 16**, whereas `List.copyOf` is from Java 10. Here `sorted()` is what creates the ascending order; `copyOf` merely preserves that order. `toList()` already returns an unmodifiable list, so `copyOf` may be unnecessary unless there is a specific requirement during data normalization.

If starting from a stream source **with no encounter order**, do not infer that merely calling `toList()` will automatically match insertion order. Use a meaningful sorting step if the algorithm requires deterministic order.

### 9.2. Results from `Map.values()`

`Map.values()` is a collection view; the view's iteration order depends on the map:

```java
var map = new LinkedHashMap<String, Integer>();
map.put("C", 30);
map.put("A", 10);
map.put("B", 20);
var values = List.copyOf(map.values());
// values: [30, 10, 20] because default LinkedHashMap iterates in key insertion order.
```

This is a snippet requiring `import java.util.LinkedHashMap;` and `import java.util.List;`.

If you change `LinkedHashMap` to `HashMap`, **do not** assert that `values` will still be `[30, 10, 20]`. If you use `TreeMap`, the values are iterated in sorted key order, not automatically sorted by the values 10, 20, 30 unless the keys reflect that.

Additionally, `map.values()` can contain duplicate values and `List.copyOf` preserves duplicates; however, a map may allow `null` values, in which case `List.copyOf` will throw `NullPointerException`. Verify source data before copying.

## 10. Java 21+: Reverse Iteration with `SequencedCollection`

Java 21 added interfaces supporting collections with a sequential encounter order (`SequencedCollection`, `SequencedSet`) and order-related operations, including `reversed()`. This lets you create a **reverse-iteration view** on supported collection types.

The following example **requires Java 21+**; it is not an original Java 10 feature aside from the `List.copyOf` call:

File: **`ReverseOrder21.java`**

```java
import java.util.LinkedHashSet;
import java.util.List;

public class ReverseOrder21 {
    public static void main(String[] args) {
        var ordered = new LinkedHashSet<>(List.of("A", "B", "C"));
        var reversedCopy = List.copyOf(ordered.reversed());

        System.out.println("reversed=" + reversedCopy);
    }
}
```

```bash
javac --release 21 ReverseOrder21.java
java ReverseOrder21
```

```text
reversed=[C, B, A]
```

At copy time, `ordered.reversed()` provides a view whose iteration order is `C, B, A`. `List.copyOf` preserves that exact iteration order. If `ordered` is later modified, the structure of `reversedCopy` remains unchanged. Note: a project targeting Java 17 can use its own appropriate construction or sorting approach rather than relying on Java 21's `reversed()`.

## 11. Limitations Affecting Order and Correctness

### 11.1. Do Not Copy While the Source Is Being Modified Concurrently Without Coordination

`List.copyOf` is not a transactional operation guaranteeing an **atomic point-in-time** observation across all collection types. If another thread concurrently adds, removes, or sorts the source without proper coordination:
- Iterators of some collections may detect the change and throw `ConcurrentModificationException` under fail-fast semantics;
- Other iterators may have weakly consistent semantics;
- You should not assume the resulting list necessarily represents a consistent point-in-time state that you expect.

**Convention:** if a consistent snapshot is required across multiple threads, ensure the source is stable during copying via synchronization or use a data design / concurrent collection that meets the requirement. Do not rely on "not seeing an exception" to conclude it is safe.

### 11.2. `null` and Duplicate Elements

- Both `List.copyOf(null)` and `List.copyOf` from a collection containing a `null` element are disallowed by contract (throwing `NullPointerException`).
- A `List` source can have duplicate elements; `List.copyOf` **does not deduplicate**.
- A `Set` source by contract is a set of distinct elements; if converting from `List` to `Set` before copying, duplicate elements may be removed **at the Set creation step**, not by `List.copyOf`.
- `List.copyOf` does not automatically remove elements by comparator or sort by hash code.

### 11.3. Do Not Depend on Concrete Implementation or Identity

The result type promised by the API is an unmodifiable `List<E>`. A given JDK may use memory-optimized internal classes or return the same instance of an unmodifiable list. Do not:
- Test the concrete class name of the result;
- Compare identity with `==` to verify copying;
- Assume the resulting list is always newly allocated;
- Cast to `ArrayList` or rely on a mutable implementation.

### 11.4. Be Careful When Elements Have State Affecting `equals`/`hashCode`

The position of a reference inside `List.copyOf` itself does not change, but if an element object has fields affecting `equals` or its `toString` representation, displayed data or comparison results may differ after the element is modified. Therefore, "order is preserved" refers to the order of iterated references/elements, **not** a promise that internal element contents cannot change.

## 12. Guide to Testing Order According to Contract

When writing unit tests, separate **guaranteed order** from **unguaranteed order**.

### Test 1 — List Source with Clear Order

```java
var source = List.of("C", "A", "B", "A");
var result = List.copyOf(source);

if (!result.equals(List.of("C", "A", "B", "A"))) {
    throw new AssertionError("Wrong order");
}
```

This is a **code snippet** requiring `import java.util.List` and placement in a method. Use `List.equals` to check **count, order, and values**.

### Test 2 — `LinkedHashSet` Source with Insertion Order

```java
var source = new LinkedHashSet<>(List.of("C", "A", "B"));
var result = List.copyOf(source);

if (!result.equals(List.of("C", "A", "B"))) {
    throw new AssertionError("Insertion order was lost");
}
```

Requires importing `List` and `LinkedHashSet`; order is guaranteed by the source collection, so this assertion is valid.

### Test 3 — `TreeSet` Source with Defined Comparator

```java
var source = new TreeSet<>(List.of("C", "A", "B"));
var result = List.copyOf(source);

if (!result.equals(List.of("A", "B", "C"))) {
    throw new AssertionError("Sorted order was lost");
}
```

Requires importing `List` and `TreeSet`; the iteration order of `TreeSet` is guaranteed.

### Test 4 — `HashSet` Source That Promises No Order

**Do not write:**

```java
var source = new HashSet<>(List.of("C", "A", "B"));
var result = List.copyOf(source);
// Do not assert result.equals(List.of("A", "B", "C")).
```

Instead, if order genuinely does not matter, check members and count:

```java
if (result.size() != 3 || !result.containsAll(List.of("A", "B", "C"))) {
    throw new AssertionError("Unexpected members");
}
```

These snippets belong inside a method and require importing `HashSet` and `List`.

If business requirements demand a fixed order, **change the design** to establish order from the start (`LinkedHashSet`, `TreeSet`, or sorting a list) and then test that exact order.

### Test 5 — Snapshot Unchanged When Source Changes

```java
var source = new ArrayList<>(List.of("B", "A"));
var result = List.copyOf(source);
source.add("C");

if (!result.equals(List.of("B", "A"))) {
    throw new AssertionError("Copy must not track source modifications");
}
```

Requires importing `ArrayList` and `List`. Testing **content** is more appropriate than testing object identity.

## 13. Common Misconceptions

| Error-prone claim | Correct understanding |
|---|---|
| "`List.copyOf` always sorts output alphabetically." | No, it preserves source iteration order. |
| "`List.copyOf` always preserves collection insertion order." | Only when the source's iterator has an insertion-order contract. |
| "Using `HashSet` and copying to a List recovers insertion order." | No, `HashSet` does not guarantee iteration order. |
| "Using a `TreeSet` source and copying keeps original insertion order." | No; `TreeSet` iterates by comparator/natural order. |
| "`List.copyOf` removes duplicate elements." | No; lists can contain duplicates. If converted through a set beforehand, the set is what removed duplicates. |
| "The copied list changes when items are added to the source." | No: the resulting structure does not follow post-copy source changes. |
| "An unmodifiable list means elements are also immutable." | No: element objects can still be mutable. |
| "`Collections.unmodifiableList(source)` and `List.copyOf(source)` are the same kind of snapshot." | No: the first is a view, while `copyOf` does not reflect subsequent structural source modifications. |
| "If running `List.copyOf(hashSet)` multiple times yields the same result, Java guarantees that order." | No: that is only an observation under specific conditions. |
| "The result of `copyOf` is always a new object." | No: a suitable unmodifiable list may be reused. |
| "`List.copyOf` automatically solves thread safety when the source changes concurrently." | No: access to the source must be coordinated according to consistency requirements. |

## 14. Self-Check Questions

**Question 1.** What order does `List.copyOf(List.of("C", "A", "B"))` produce?

**Answer:** `[C, A, B]`. A `List` iterates in index order from start to end.

**Question 2.** `var set = new LinkedHashSet<>(List.of("C", "A", "B"));` followed by `List.copyOf(set)` gives what order?

**Answer:** `[C, A, B]`; a standard `LinkedHashSet` iterates in first-insertion order.

**Question 3.** Why does `List.copyOf(new TreeSet<>(List.of("C", "A", "B")))` produce `[A, B, C]`?

**Answer:** `TreeSet` sorts and iterates in the natural order of strings; `copyOf` preserves that order.

**Question 4.** If the source is a `HashSet` containing `A`, `B`, `C`, can you assert the first element is `A`?

**Answer:** No. `HashSet` does not guarantee iteration order; do not rely on index 0.

**Question 5.** Does a source list `[A, B, A]` still have two `A` elements after `List.copyOf`?

**Answer:** Yes. `List.copyOf` does not deduplicate.

**Question 6.** A mutable source list with order `[B, A]` is copied, then `C` is added to the source. Does the copied result become `[B, A, C]`?

**Answer:** No, the result remains `[B, A]` in structure and positions.

**Question 7.** An element object changes a property after copying. Can the resulting list show the new property value?

**Answer:** Yes. The copied list holds references to objects; it does not deep-copy element contents.

**Question 8.** To get an ascending list that still keeps duplicate elements, should you use `TreeSet` followed by `List.copyOf`?

**Answer:** Not if duplicates must be kept. Sort a list first, then call `List.copyOf`; `TreeSet` is a set and can drop duplicate elements.

**Question 9.** Why shouldn't you assert `List.copyOf(aSet) == aSet` or `!=` to verify copying?

**Answer:** Using identity does not express the API contract, and `copyOf` may reuse a suitable unmodifiable list instance. Test content, order, and unmodifiability as appropriate.

**Question 10.** With data being added/removed from another thread during copying, is the result guaranteed to be a strictly atomic snapshot?

**Answer:** There is no such general guarantee for every `Collection`. Synchronization design or choosing a source with an appropriate consistency contract is required.

## 15. Official Reference Documentation

- [Oracle Java SE 21 — `List.copyOf`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): specifies **source iteration order**, `null`, not reflecting source changes, and possible instance reuse. `Since: 10`.
- [Oracle Java SE 21 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-immutable-lists-sets-and-maps.html): how to use `copyOf` and the difference between source collections and unmodifiable results.
- [Oracle Java SE 21 — `LinkedHashSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashSet.html): iteration order follows insertion order in standard configuration.
- [Oracle Java SE 21 — `HashSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HashSet.html): **no iteration order guarantee**.
- [Oracle Java SE 21 — `TreeSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html): sorts and iterates by natural order or comparator.
- [Oracle Java SE 21 — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): `reversed()` API, an extension from Java 21.
- [OpenJDK JEP 269 — Convenience Factory Methods for Collections](https://openjdk.org/jeps/269): background on collection factories added in Java 9; distinguishing `List.of` from Java 10's `List.copyOf`.

**Remember:** `List.copyOf` **preserves element order exactly as the source collection is iterated at copy time**, produces an unmodifiable list, and does not reflect subsequent structural changes to the source. To obtain results in insertion or ascending order, choose **a source with the matching iteration contract** or **sort before copying**. Do not rely on `HashSet` order, and do not confuse a structural snapshot with deep immutability.