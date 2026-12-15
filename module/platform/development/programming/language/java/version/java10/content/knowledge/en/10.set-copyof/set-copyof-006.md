# Set.copyOf: Iteration Order Is Not Guaranteed

## 1. Key Concepts

`Set.copyOf(Collection<? extends E> coll)` is a static method on `java.util.Set`, added in **Java 10** and still supported in modern Java. The method takes a collection and creates an **unmodifiable** result containing the distinct elements of that collection.

**Important limitation to remember:** `Set.copyOf` **does not guarantee element iteration order**, even when the input collection has a deterministic order.

~~~java
// Illustrative snippet inside a method, requires import java.util.*
var source = new LinkedHashSet<>(List.of("pear", "apple", "banana"));
var copy = Set.copyOf(source);

System.out.println(copy.size());            // 3
System.out.println(copy.contains("apple")); // true

// DO NOT assume the following line always prints "[pear, apple, banana]":
// System.out.println(copy);
~~~

The source `LinkedHashSet` iterates in insertion order, yet **there is no Java rule guaranteeing `Set.copyOf` iterates in that order**. On one JDK build, the output might happen to match the source order; on another JDK build or another run, the order may change. This does not mean `Set.copyOf` is broken, because its contract protects **membership**, not **iteration order**.

Distinguish three requirements:

- **Set membership:** `copy.contains("apple")` and `copy.size()` reflect the distinct elements; order is irrelevant.
- **Iteration order:** `iterator()`, `for-each` loops, certain stream operations, and `toString()` observe element order; the copied Set makes no order commitment.
- **Modifiability:** `copy.add(...)` or `copy.remove(...)` is rejected with `UnsupportedOperationException`. "Unmodifiable" does not mean "ordered".

This is not a deprecated legacy API. Both the Java 17 and Java 27 Javadoc specifications state that the iteration order of unmodifiable Sets is **unspecified and is subject to change**.

## 2. Contract of `Set.copyOf`: What Is and Isn't Included?

API signature:

~~~java
static <E> Set<E> copyOf(Collection<? extends E> coll)
~~~

This is only an **illustrative signature**; a normal program calls `Set.copyOf(...)` rather than defining the line above.

| Property | Guarantee / Limitation |
| --- | --- |
| Return type | Unmodifiable `Set<E>` |
| Iteration order | **Not guaranteed** and subject to change |
| Duplicate elements under `equals` | One representative per equivalence group; no duplicates in the set |
| Can the source be a `List`? | Yes, because the parameter is `Collection` |
| `null` source or element? | No; throws `NullPointerException` |
| Mutable source adds or removes after copying | Does not alter membership of the already created result |
| Mutable element objects | References may be shared; not a deep copy |
| Does every `copyOf` definitely allocate a new object? | No; a suitable unmodifiable Set may be reused |
| Does `Set.copyOf` sort automatically? | No guarantee of sorting or comparator |

Order-independent example:

~~~java
var copy = Set.copyOf(List.of("C", "A", "B"));
System.out.println(copy.size());                 // 3
System.out.println(copy.contains("A"));          // true
System.out.println(copy.equals(Set.of("B", "C", "A"))); // true
~~~

`Set.equals` compares membership, **not iterator order**. Two sets with different iteration orders are still equal if they contain the same elements.

### Immutability and Snapshot Independence

~~~java
// Illustrated inside a method.
var source = new LinkedHashSet<>(List.of("A", "B"));
var copy = Set.copyOf(source);
source.add("C");

System.out.println(source.contains("C")); // true
System.out.println(copy.contains("C"));   // false
~~~

`Set.copyOf` is not a live view over `source`. The result records membership at the time of copying, so adding elements to `source` later is not reflected in `copy`. However, if an element is a mutable object and its state is modified through another reference, values observed in the set can still change; changing fields governing `equals`/`hashCode` can even cause inconsistent lookups.

## 3. Comparison with Ordered Set Classes

Not **every** `Set` is "unordered". The exact contract depends on the API and implementation:

| Type / Creation Method | Iteration Order Contract |
| --- | --- |
| `LinkedHashSet` | Typically insertion order |
| `TreeSet` | Natural ordering or comparator |
| `HashSet` | No order guaranteed |
| `Set.of(...)` | No order guaranteed |
| `Set.copyOf(...)` | **No order guaranteed**, does not inherit source's contract |
| `Collections.unmodifiableSet(linkedHashSet)` | A view: iterates in the backing `LinkedHashSet`'s order |
| `Collections.unmodifiableSortedSet(treeSet)` | A view: iterates in the backing `SortedSet`'s order |

### Copying from `LinkedHashSet`

~~~java
// With import java.util.*.
var source = new LinkedHashSet<>(List.of("C", "A", "B"));
var copy = Set.copyOf(source);

System.out.println(new ArrayList<>(source)); // [C, A, B]
// Do not assert copy.toString() is also [C, A, B].
~~~

### Copying from `TreeSet`

~~~java
var sortedSource = new TreeSet<>(List.of("C", "A", "B"));
var copy = Set.copyOf(sortedSource);

System.out.println(new ArrayList<>(sortedSource)); // [A, B, C]
System.out.println(copy.size());                    // 3
~~~

The source `TreeSet` is sorted. The `Set.copyOf` result is still a Set without any promise to iterate according to that comparator; nor does it declare itself a `SortedSet` or retain the source's comparator.

**Common mistake:** thinking "copy" means preserving every property of the source implementation. `Set.copyOf` provides an **unmodifiable copy of membership**, not a copy of the `LinkedHashSet` or `TreeSet` class.

## 4. Why Does `Set.copyOf` Differ from `List.copyOf`?

`List.copyOf` (also from Java 10) creates an unmodifiable list that **preserves the source collection's iteration order at copy time** and keeps all duplicate occurrences. `Set.copyOf` keeps distinct values and makes no order guarantee.

~~~java
var data = List.of("C", "A", "B", "A");

var listCopy = List.copyOf(data);
var setCopy = Set.copyOf(data);

System.out.println(listCopy);      // [C, A, B, A]
System.out.println(setCopy.size()); // 3
~~~

Calling `listCopy.get(0)` is meaningful: the list's first element is `"C"`. Calling `setCopy.iterator().next()` and calling that the first element of the **original data** is wrong: the set copy has no guaranteed order.

If the input is a collection that itself has no guaranteed iteration order (such as `HashSet`), `List.copyOf` still captures the iterator order **at copy time**, though the source's order can differ across runs. To obtain a truly stable order, read data from a reliably ordered source or sort explicitly.

### Duplicate Handling Also Differs

~~~java
var source = List.of("A", "B", "A");
var setCopy = Set.copyOf(source);
var listCopy = List.copyOf(source);

System.out.println(setCopy.size());  // 2
System.out.println(listCopy.size()); // 3
~~~

`Set.copyOf` does not fail on duplicates from a list: it keeps one representative per equivalence group. Do not confuse it with `Set.of("A", "A")`, which throws `IllegalArgumentException` for duplicate direct arguments.

## 5. Calls That Easily Introduce Accidental Order Dependence

### 5.1. `for-each`, `iterator`

~~~java
var copied = Set.copyOf(List.of("pending", "active", "closed"));

// The lines below are valid, but print order is not promised:
// for (var item : copied) {
//     System.out.println(item);
// }
~~~

`for-each` obtains `copied`'s iterator. Do not use it to determine priority order from the source set. Likewise, `copied.iterator().next()` only retrieves the first element of the current iterator, **not** necessarily the first inserted record or the smallest value.

### 5.2. `findFirst()` and Stream Results

~~~java
var copied = Set.copyOf(List.of("C", "A", "B"));

// Do not treat copied.stream().findFirst() as the first value of the original list.
~~~

A stream without a guaranteed encounter order cannot supply a fixed, meaningful "first element" of the source. If the smallest element is needed:

~~~java
var smallest = copied.stream().min(String::compareTo).orElseThrow();
System.out.println(smallest); // A
~~~

Here `min` uses a comparator to pick the result, independent of iteration order. For a potentially empty set, handle the empty `Optional` case.

### 5.3. `toString()`, CSV, JSON, Cache Keys

~~~java
var copied = Set.copyOf(List.of("B", "A", "C"));
String csv = String.join(",", copied); // "B,A,C" is not guaranteed.
~~~

`String.join` iterates over `copied`'s elements. If this string is used as a cache key, report, API output, or snapshot test, order differences can make the system hard to reproduce even when membership has not changed.

**Do not write** assertions comparing `copied.toString()` against a string with an assumed order. Test membership using `equals`, `contains`, and `size`, or convert to a structure with an appropriate sorting rule.

### 5.4. Converting to `ArrayList` After Copying Does Not Restore Order

~~~java
var input = List.of("C", "A", "B");
var copy = Set.copyOf(input);
var asList = new ArrayList<>(copy);
~~~

`asList` merely records `copy`'s iterator; it does not restore the original `C, A, B` order. To keep encounter order, preserve it before calling `Set.copyOf`, or sort explicitly if a comparator exists.

## 6. Right Ways to Produce Ordered Results

### Approach A — Need Only Membership, but Want Sorted Display

~~~java
var copy = Set.copyOf(List.of("pear", "apple", "banana"));
var sorted = new TreeSet<>(copy);
System.out.println(sorted); // [apple, banana, pear]
~~~

`TreeSet<String>` uses `String`'s natural ordering. For custom objects, an appropriate `Comparable` or `Comparator` is needed. Alternatively:

~~~java
var sortedList = copy.stream().sorted().toList();
System.out.println(sortedList); // [apple, banana, pear]
~~~

`Stream.toList()` (since Java 16) returns an unmodifiable list; `sorted()` establishes natural ordering in this example. Even though the input is an unordered Set, the output is explicitly sorted.

### Approach B — Need Uniqueness While Preserving First-Seen Order of a List

~~~java
var source = List.of("C", "A", "C", "B", "A");
var uniqueInOrder = List.copyOf(new LinkedHashSet<>(source));

System.out.println(uniqueInOrder); // [C, A, B]
~~~

`LinkedHashSet` removes duplicates while preserving the order of first appearance of distinct values. `List.copyOf` preserves `LinkedHashSet`'s iterator order and returns an **ordered unmodifiable List**, rather than a Set. If the API accepts a list, this expresses both uniqueness and order clearly. **Do not** replace this with `Set.copyOf(new LinkedHashSet<>(source))` expecting order to remain.

### Approach C — Need an Unmodifiable Set Type That Still Keeps Insertion Order

~~~java
Set<String> ordered = Collections.unmodifiableSet(
        new LinkedHashSet<>(List.of("C", "A", "B"))
);

System.out.println(new ArrayList<>(ordered)); // [C, A, B]
~~~

This is an **unmodifiable view over a brand-new `LinkedHashSet`**. Provided no other reference to this backing set escapes for mutation, the result is a structural snapshot independent of the earlier source collection, along with `LinkedHashSet`'s iterator order contract. Note that the wrapper is still a *view* of the backing set; if the backing set is mutated via an alias elsewhere, the view reflects the change.

Do not confuse with:

~~~java
var source = new LinkedHashSet<>(List.of("C", "A", "B"));
var liveView = Collections.unmodifiableSet(source);
source.add("D");

System.out.println(new ArrayList<>(liveView)); // [C, A, B, D]
~~~

In the second example, the wrapper looks directly at the mutable source, so it is not an independent snapshot.

### Approach D — Need a `SortedSet` with a Comparator

~~~java
var source = new TreeSet<>(List.of("C", "A", "B"));
var sortedSnapshot = Collections.unmodifiableSortedSet(
        new TreeSet<>(source)
);

System.out.println(new ArrayList<>(sortedSnapshot)); // [A, B, C]
~~~

`TreeSet` maintains comparison order, while the wrapper blocks modifications through the result. If the application needs a custom comparator, select and retain that comparator; when copying, ensure the constructor/creation path actually uses the required comparator.

| Requirement | Choice |
| --- | --- |
| Unmodifiable, only care about membership | `Set.copyOf(source)` |
| Unmodifiable, preserve order and duplicates | `List.copyOf(source)` if source has a reliable iterator order |
| Unique, preserve first-seen order | `List.copyOf(new LinkedHashSet<>(source))` |
| Unmodifiable Set, preserve insertion order | `Collections.unmodifiableSet(new LinkedHashSet<>(source))` |
| Set with comparison order | `Collections.unmodifiableSortedSet(new TreeSet<>(source))` |
| Sorted list of values from a Set | `set.stream().sorted().toList()` |

## 7. Complete Java 17+ Program and Reliable Stdout

The following example avoids directly printing the order of `Set.copyOf`. It tests membership, structural snapshots, live views, duplicates, `null`, and results that are **intentionally** sorted or insertion-order-preserving.

Save with the exact filename **`SetCopyOfIterationDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

public class SetCopyOfIterationDemo {
    public static void main(String[] args) {
        var source = new LinkedHashSet<>(
                List.of("pear", "apple", "banana")
        );

        var copy = Set.copyOf(source);

        System.out.println("sourceOrder=" + new ArrayList<>(source));
        System.out.println("copySize=" + copy.size());
        System.out.println("copyHasApple=" + copy.contains("apple"));
        System.out.println("equalAsSet="
                + copy.equals(Set.of("banana", "pear", "apple")));
        System.out.println("copySorted=" + new TreeSet<>(copy));

        var orderedList = List.copyOf(source);
        Set<String> orderedSetSnapshot = Collections.unmodifiableSet(
                new LinkedHashSet<>(source)
        );
        Set<String> liveView = Collections.unmodifiableSet(source);

        source.add("date");

        System.out.println("sourceAfterAdd=" + new ArrayList<>(source));
        System.out.println("copyHasDate=" + copy.contains("date"));
        System.out.println("liveViewHasDate=" + liveView.contains("date"));
        System.out.println("orderedListAfterAdd=" + orderedList);
        System.out.println("orderedSetAfterAdd="
                + new ArrayList<>(orderedSetSnapshot));

        var unique = Set.copyOf(List.of("x", "y", "x"));
        System.out.println("duplicatesSize=" + unique.size());
        System.out.println("duplicatesHaveX=" + unique.contains("x"));

        try {
            copy.add("new");
        } catch (UnsupportedOperationException expected) {
            System.out.println("copyImmutable=true");
        }

        try {
            Set.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }
    }
}
~~~

Compile and run with JDK 17 or newer supporting `--release 17`:

~~~bash
javac --release 17 SetCopyOfIterationDemo.java
java SetCopyOfIterationDemo
~~~

**Exact stdout:**

~~~text
sourceOrder=[pear, apple, banana]
copySize=3
copyHasApple=true
equalAsSet=true
copySorted=[apple, banana, pear]
sourceAfterAdd=[pear, apple, banana, date]
copyHasDate=false
liveViewHasDate=true
orderedListAfterAdd=[pear, apple, banana]
orderedSetAfterAdd=[pear, apple, banana]
duplicatesSize=2
duplicatesHaveX=true
copyImmutable=true
nullRejected=true
~~~

### Why Are All Lines Deterministic?

1. `source` is a `LinkedHashSet`, so `new ArrayList<>(source)` initially has the order `pear, apple, banana`.
2. `copy` has three elements; `copy.contains("apple")` is `true`, and `Set.equals` compares membership so it does not depend on iteration order.
3. `new TreeSet<>(copy)` explicitly sorts by `String`, yielding `[apple, banana, pear]`.
4. `orderedList` and `orderedSetSnapshot` were created **before** `"date"` was added to `source`; they keep their original structure.
5. `liveView` reads `source` directly, so it sees `"date"`; `copy` and the snapshots do not see elements added after copying.
6. `Set.copyOf(List.of("x", "y", "x"))` merges duplicates; membership of `x` remains `true` and the size is 2.
7. Calling `copy.add("new")` throws `UnsupportedOperationException`. A source containing `null` causes `Set.copyOf` to throw `NullPointerException`; both exceptions are caught so the program finishes.

Not a single line of stdout depends on the randomized iteration order of an unmodifiable Set.

## 8. Watch Out for Duplicates, Null, and Mutable Objects

### Duplicates Under `equals`

~~~java
var source = List.of("A", "B", "A");
var copy = Set.copyOf(source);

System.out.println(copy.size());        // 2
System.out.println(copy.contains("B")); // true
~~~

If the source contains **multiple distinct objects that are equal under `equals`**, `Set.copyOf` retains only one representative per duplicate group, and **does not guarantee choosing the first or last object**. If business logic needs "keep the earliest record" or "keep the latest record", perform that selection explicitly in your algorithm before returning the result.

`Set.of("A", "A")` is a different API: it throws `IllegalArgumentException` on duplicate arguments rather than deduplicating like `Set.copyOf`.

### Null

~~~java
// Calls illustrating runtime errors:
Set.copyOf(null); // NullPointerException
Set.copyOf(java.util.Arrays.asList("A", null)); // NullPointerException
~~~

`Set.copyOf` rejects both a `null` source and `null` elements. Do not conclude that `null` elements will be filtered out like duplicates. If input can contain `null`, an explicit input-handling policy is required.

### Mutable Elements

Holding a mutable object in `Set.copyOf` does not make the object immutable. If the object's state changes after copying, it is still the same object. In particular, mutating fields that affect `equals`/`hashCode` of an element in a set can make hash-based lookups unstable.

For keys, IDs, or value objects used in sets, prefer types with immutable equality or copy/normalize elements if a deeply immutable snapshot is required. This is a limitation of **shallow copy**, not a limitation specific to iteration order.

### Identity and Concurrency

- Do not treat `copy == source` or `copy != source` as a contract: `Set.copyOf` may reuse a suitable unmodifiable input.
- An unmodifiable set does not automatically take a safe transactional snapshot if the source collection is being **modified concurrently** by another thread; coordinate appropriately when snapshotting data.
- Do not use the object identity of returned factory collections for synchronization or business rules. Unmodifiable collection factories are specified with value-based semantics.

## 9. Why Might Different Orders Appear Across Runs?

Oracle's **Creating Unmodifiable Lists, Sets, and Maps** guide has a "Randomized Iteration Order" section explaining that giving unmodifiable Sets/Maps a changing iteration order is intentional to help developers detect improper reliance on order.

Put accurately:

- You may see different orders across multiple JVM launches or across JDK versions.
- **There is no rule** that the order must change on *every* run. Two identical runs do not constitute a guarantee.
- Do not infer from hash codes, private implementations, or OS details that `Set.copyOf` "always iterates in order X".
- Do not lump all Sets together: `LinkedHashSet` has insertion iteration order, `TreeSet` has comparator order, while `Set.copyOf` has no guaranteed order.
- The order specification—not the `toString()` output observed on one machine—is the basis for writing APIs and tests.

Example when ordered CSV is needed:

~~~java
var data = List.of("pending", "active", "closed");

String byEncounter = String.join(
        ",", new LinkedHashSet<>(data)
);
String alphabetical = String.join(
        ",", new TreeSet<>(data)
);

System.out.println(byEncounter);  // pending,active,closed
System.out.println(alphabetical); // active,closed,pending
~~~

Here, **`LinkedHashSet`** or **`TreeSet`** governs the order. Do not rely on `String.join(",", Set.copyOf(data))`, because it lacks an order contract suitable for deterministic output.

## 10. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Assuming `Set.copyOf(linkedHashSet)` always keeps insertion order | The Set copy contract makes no such promise | Use `List.copyOf(new LinkedHashSet<>(source))` or an unmodifiable `LinkedHashSet` snapshot |
| Assuming `Set.copyOf(treeSet)` keeps sort order | The result is not declared as a `SortedSet` | Use a `TreeSet`/sorted wrapper or sort explicitly |
| Comparing `set.toString()` against a specific order | `toString()` iterates via the iterator | Compare membership with `Set.equals` |
| Using `set.iterator().next()` as the first inserted element | There is no "first" in the Set copy contract | Maintain a list/ordered set from the start |
| Using `new ArrayList<>(Set.copyOf(source))` to preserve source order | Only copies the set copy's iterator | Preserve order beforehand, or sort afterward via comparator |
| Using `Set.copyOf` expecting duplicates to remain | A Set only holds distinct values | Use a `List` when occurrence counts matter |
| Thinking `Set.copyOf` throws `IllegalArgumentException` for duplicates | That rule belongs to `Set.of` | `Set.copyOf` collapses duplicates |
| Thinking a Set copy accepts `null` | `Set.copyOf` rejects `null` | Handle `null` before copying |
| Thinking `Collections.unmodifiableSet(source)` is a snapshot | It is a view over `source`; source edits appear in the view | Copy the backing set before wrapping |
| Thinking unmodifiable means element objects are immutable | Does not deep-copy elements | Use immutable elements or defensive copies when needed |

## 11. Self-Assessment

**Question 1.** Does `Set.copyOf(new LinkedHashSet<>(List.of("B", "A")))` guarantee that the iterator yields B before A?

**Answer:** No. `LinkedHashSet` has insertion order, but `Set.copyOf` does not preserve that guarantee.

**Question 2.** Can `Set.copyOf(List.of("B", "A"))` be tested using `equals(Set.of("A", "B"))`?

**Answer:** Yes. `Set.equals` is order-independent, and both sets have the same membership.

**Question 3.** Does `new ArrayList<>(Set.copyOf(list))` restore the original order of `list`?

**Answer:** No. It only captures the set copy's iterator order, which is not guaranteed.

**Question 4.** Which approach both deduplicates and preserves the first occurrence order of a source List?

**Answer:** `List.copyOf(new LinkedHashSet<>(sourceList))`, provided the input contains no `null` and already has a reliable order.

**Question 5.** If an unmodifiable Set with insertion order is needed, what can be used?

**Answer:** `Collections.unmodifiableSet(new LinkedHashSet<>(source))` when the backing copy is not leaked; unlike `Collections.unmodifiableSet(source)` if `source` remains mutable elsewhere.

**Question 6.** Does `Set.copyOf(List.of("A", "A", "B"))` throw a duplicate error?

**Answer:** No. The result has two distinct values. `Set.of("A", "A", "B")` is the one that throws `IllegalArgumentException`.

**Question 7.** Does `Set.copyOf` guarantee that the order changes on every JVM startup?

**Answer:** No. The API only states iteration order is unspecified and subject to change. There is no promise that order changes on any schedule.

**Question 8.** Does `Set.copyOf` allow `null` elements?

**Answer:** No. A source containing `null` or a `null` source itself causes `NullPointerException`.

## 12. Current Official Sources

- [Oracle Java SE 27 — Set](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): unmodifiable Set characteristics, iteration order "unspecified and is subject to change", and `Set.copyOf` API.
- [Oracle Java SE 17 — Set.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): contract and `Since: 10` milestone.
- [Oracle JDK 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): creating unmodifiable copies and explaining randomized iteration order.
- [Oracle Java SE 17 — LinkedHashSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/LinkedHashSet.html): insertion order.
- [Oracle Java SE 17 — TreeSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/TreeSet.html): sorted set and comparator.
- [Oracle Java SE 17 — List.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): preserving input iteration order into an unmodifiable list.
- [Oracle Java SE 17 — Collections.unmodifiableSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableSet(java.util.Set)): unmodifiable view over a backing set.
- [Dev.java — Collection Factory Methods](https://dev.java/learn/api/collections-and-streams/collections-framework/factory-methods/): current usage of factory methods.

**Takeaway:** `Set.copyOf` only guarantees an **unmodifiable set of distinct elements**; it **does not promise iteration order**. When a problem requires a fixed order, pick the right `LinkedHashSet`, `TreeSet`, an order-preserving `List`, or an explicit sort operation.
