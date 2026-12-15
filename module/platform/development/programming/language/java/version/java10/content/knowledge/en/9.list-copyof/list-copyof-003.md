# `List.copyOf`: Preserving Duplicate Elements in a List

## 1. Key Takeaway

`List.copyOf(Collection<? extends E> source)` is a static method on `java.util.List`, introduced in **Java 10** and still supported on modern JDKs. The method creates an **unmodifiable** list containing the elements of the input collection in **iteration order** at the time the copy is taken.

**Core point of this lesson:** if the source has equal elements appearing multiple times, `List.copyOf` **preserves all of those occurrences**. It does not call `distinct()`, does not turn a list into a set, and does not merge elements simply because `equals` returns `true`.

~~~java
// Illustrative snippet inside a method; requires importing java.util.List.
var original = List.of("A", "B", "A", "A");
var copy = List.copyOf(original);

System.out.println(copy);       // [A, B, A, A]
System.out.println(copy.size()); // 4
~~~

In this example, the string `"A"` appears **3 times** in both the source and the copy. If `Set.copyOf(original)` were used instead of `List.copyOf(original)`, the resulting set would have only **2 distinct values** (`"A"` and `"B"`), because `Set` has a contract of containing no duplicate elements.

The two concepts **"unmodifiable"** and **"no duplicate elements"** are completely independent:

- **Unmodifiable:** cannot add, remove, or replace elements through the resulting list.
- **Duplicates allowed:** multiple positions can hold equal values; `size()` counts all positions.
- **Ordered:** positions `0`, `1`, ... of the result correspond to the element iteration order when copying.

Do not use `Set.copyOf` merely to "make a read-only collection" if business requirements mandate preserving the occurrence count of each item.

## 2. Why Does `List` Keep Duplicate Elements While `Set` Does Not?

Under the Collections Framework contracts:

- A `List<E>` is an **ordered sequence**. Different positions are allowed to contain elements that are equal under `equals`. Methods such as `get(index)`, `indexOf`, and `lastIndexOf` reflect position, not value-merging operations.
- A `Set<E>` models a **set of unique elements** under its equality contract (typically based on `equals`). A set does not represent "one value appeared 3 times" using 3 slots.
- A `Map<K,V>` models a key–value mapping. It does not hold two equal keys as two independent entries, so a map copy is not a tool for counting how many times a value appeared.

Therefore, even though `List.copyOf` and `Set.copyOf` were both introduced in Java 10 to create unmodifiable collections, **they have different contracts regarding duplicate elements**.

| Expression | Duplicate-element outcome | Notes |
| --- | --- | --- |
| `List.copyOf(List.of("A", "A", "B"))` | Keeps `["A", "A", "B"]` | Preserves all three positions and order |
| `List.of("A", "A", "B")` | Keeps `["A", "A", "B"]` | Direct list factory, since Java 9 |
| `Set.copyOf(List.of("A", "A", "B"))` | Leaves 2 distinct elements | Resulting iteration order not guaranteed |
| `Set.of("A", "A", "B")` | Throws `IllegalArgumentException` | Direct set factory rejects duplicate arguments |
| `List.copyOf(Set.of("A", "B"))` | Has 2 elements | Source set already contained no duplicates; order depends on source Set iterator |

**Note:** `Set.copyOf` does **not** throw `IllegalArgumentException` when passed a collection containing duplicate values. It keeps one representative element from each duplicate group. By contrast, `Set.of("A", "A")` rejects the call due to duplicate arguments. These are two APIs with different contracts; do not infer one API's behavior from the other.

## 3. What Does "Preserving Duplicates" Mean Specifically?

### 3.1. Preserving Exact Occurrence Counts

~~~java
// Illustrative snippet.
var events = List.of("LOGIN", "LOGIN", "LOGOUT", "LOGIN");
var snapshot = List.copyOf(events);

System.out.println(snapshot.size()); // 4
System.out.println(java.util.Collections.frequency(snapshot, "LOGIN")); // 3
~~~

`snapshot.size()` is the number of **elements/positions**: `4`. `Collections.frequency(snapshot, "LOGIN")` is the number of times an element equal to `"LOGIN"` appears: `3`. Because `List.copyOf` preserves duplicates, both figures accurately reflect the source at copy time.

If each record represents one event occurrence, automatically merging duplicates would produce the wrong total event count. Using a list is the right contract when repeated occurrences are meaningful.

### 3.2. Preserving Positions and Iteration Order

~~~java
// Illustrative snippet.
var copied = List.copyOf(List.of("A", "B", "A", "C", "A"));

System.out.println(copied.get(0));      // A
System.out.println(copied.get(2));      // A
System.out.println(copied.indexOf("A"));     // 0
System.out.println(copied.lastIndexOf("A")); // 4
~~~

There are three elements equal to `"A"` at indices `0`, `2`, and `4`. `get` returns the element at an index; `indexOf` returns the first position, and `lastIndexOf` returns the last position. There is no step that "picks one representative element" as with a set.

### 3.3. Value Equality Does Not Mean Same Object Reference

For `String`, two elements with the same content `"A"` are considered equal by `equals`. With custom object types, two **distinct** instances can still be equal under `equals` if the class implements value-based equality.

`List.copyOf` still keeps **both occurrences** in the list, regardless of whether the two positions point to the same instance or to two objects with equal values. The copy **does not deep-copy** element objects; this is clarified in section 7.

Example of a source containing two distinct objects considered equal:

~~~java
// Java 17+, record automatically provides equals based on components.
record Tag(String value) {}

// Inside a method:
var first = new Tag("A");
var second = new Tag("A");

var source = List.of(first, second);
var copy = List.copyOf(source);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
System.out.println(copy.size());          // 2
~~~

These are **separate illustrative snippets**, not a standalone file; `record Tag` and the calling code must be placed in appropriate Java scopes. The result `size() == 2` shows that duplicates in the sense of value equality are still preserved.

## 4. Preserving Duplicate Elements When Copying from a Mutable Source

When the source is an `ArrayList`, you can modify the source before or after taking the snapshot. `List.copyOf` captures the structure at call time; **subsequent structural changes to the source do not change the copy**.

~~~java
// Requires importing java.util.ArrayList and java.util.List.
var source = new ArrayList<>(List.of("A", "B", "A"));
var snapshot = List.copyOf(source);

source.set(0, "X");
source.add("A");
source.remove("B");

System.out.println(source);   // [X, A, A, A]
System.out.println(snapshot); // [A, B, A]
~~~

Explanation:
1. Snapshot records the three positions `A, B, A` (in which `A` appears twice).
2. `source.set(0, "X")` replaces the first element **in the source**.
3. `source.add("A")` adds a new occurrence of `A` to the source.
4. `source.remove("B")` removes an element in the source.
5. Snapshot still has the three elements `A, B, A` with the same duplicate count and positions as when created.

**Do not equate a snapshot with a live view.** Example:

~~~java
// Illustrative snippet.
var source = new ArrayList<>(List.of("A", "A"));
var view = java.util.Collections.unmodifiableList(source);
var snapshot = List.copyOf(source);

source.add("A");

System.out.println(view);     // [A, A, A]
System.out.println(snapshot); // [A, A]
~~~

`Collections.unmodifiableList(source)` wraps the original collection to provide an **unmodifiable view**. When the source changes, the view can reflect the new state. `List.copyOf(source)` creates a structural copy that does not reflect changes made to a mutable source after the copy was taken.

Therefore, to "preserve occurrence counts at the time of finalizing the result," choose a snapshot; to "read the current list without allowing modifications through the read API," a live view may be suitable if that is the clear intent.

## 5. "Unmodifiable" Does Not Mean "Automatically Deduplicating"

`List.copyOf` rejects operations that alter the structure of the resulting list, including `add`, `remove`, `set`, and `clear`. That **places no constraint whatsoever** that data inside the list must contain only unique values.

~~~java
// Illustrative snippet.
var copy = List.copyOf(List.of("A", "A"));

System.out.println(copy.size()); // 2

// If executed, the call below throws UnsupportedOperationException:
// copy.add("B");
~~~

`copyOf` returns an **unmodifiable** list, but the data it contains can already have duplicates. Both occurrences are preserved, regardless of whether the copy was taken from a mutable or immutable source.

Another confusion is using `distinct()` in a stream before calling `List.copyOf`:

~~~java
// Illustrative snippet, Java 17+.
var data = List.of("A", "B", "A", "A");
var unique = data.stream().distinct().toList();

System.out.println(unique); // [A, B]
~~~

`Stream.distinct()` **explicitly removes duplicates** based on `equals`. With an ordered stream such as a stream from a `List`, the result of `distinct()` is stable in encounter order: it keeps the first occurrence of each equal group. `Stream.toList()` (Java 16+) collects the result into an unmodifiable list. It is `distinct()` that drops the duplicate occurrences, **not `List.copyOf`**.

If the data is needed for frequency counting, ordering, or auditing, do not put `distinct()` into the pipeline before copying merely because you want an unmodifiable result.

## 6. Complete Java 17+ Program

The following example directly demonstrates preserving duplicates, indices, frequency, structural independence, comparison with `Set.copyOf`, null handling, and shallow copying with mutable objects. The program uses only public, currently supported APIs.

Save the file with the exact name **`ListCopyOfDuplicatesDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Set;

public class ListCopyOfDuplicatesDemo {

    static final class Box {
        private String value;

        Box(String value) {
            this.value = value;
        }

        void rename(String value) {
            this.value = value;
        }

        String value() {
            return value;
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B", "A", "A"));
        var snapshot = List.copyOf(source);

        System.out.println("snapshot=" + snapshot);
        System.out.println("snapshotSize=" + snapshot.size());
        System.out.println("countA=" + Collections.frequency(snapshot, "A"));
        System.out.println("firstA=" + snapshot.indexOf("A"));
        System.out.println("lastA=" + snapshot.lastIndexOf("A"));

        source.set(0, "X");
        source.add("C");
        source.remove(2);

        System.out.println("sourceAfterEdit=" + source);
        System.out.println("snapshotAfterEdit=" + snapshot);

        var setCopy = Set.copyOf(snapshot);
        System.out.println("setSize=" + setCopy.size());

        var uniqueOrdered = snapshot.stream().distinct().toList();
        System.out.println("uniqueOrdered=" + uniqueOrdered);

        var box = new Box("old");
        var boxSource = new ArrayList<Box>();
        boxSource.add(box);
        boxSource.add(box);
        var boxCopy = List.copyOf(boxSource);

        boxSource.clear();
        box.rename("new");

        System.out.println("boxCopySize=" + boxCopy.size());
        System.out.println("boxValues="
                + boxCopy.get(0).value() + "," + boxCopy.get(1).value());
        System.out.println("sameObject="
                + (boxCopy.get(0) == boxCopy.get(1)));

        try {
            snapshot.add("Z");
        } catch (UnsupportedOperationException expected) {
            System.out.println("mutationRejected=true");
        }

        try {
            List.copyOf(Arrays.asList("A", null));
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }
    }
}
~~~

Compile with JDK 17 or later targeting Java 17 and run:

~~~bash
javac --release 17 ListCopyOfDuplicatesDemo.java
java ListCopyOfDuplicatesDemo
~~~

**Exact stdout:**

~~~text
snapshot=[A, B, A, A]
snapshotSize=4
countA=3
firstA=0
lastA=3
sourceAfterEdit=[X, B, A, C]
snapshotAfterEdit=[A, B, A, A]
setSize=2
uniqueOrdered=[A, B]
boxCopySize=2
boxValues=new,new
sameObject=true
mutationRejected=true
nullRejected=true
~~~

### Explaining Why the Output Looks Like This

1. `source` starts with `[A, B, A, A]`. `List.copyOf` keeps **4 positions**, three of which equal `"A"`.
2. `Collections.frequency(snapshot, "A")` returns `3`; `indexOf` returns `0` and `lastIndexOf` returns `3`.
3. The source undergoes `set(0, "X")` then `add("C")`: temporarily becoming `[X, B, A, A, C]`. `remove(2)` removes an occurrence of `A` at index `2`, leaving the final source as `[X, B, A, C]`; the snapshot remains `[A, B, A, A]`.
4. `Set.copyOf(snapshot)` has only 2 distinct elements left. The program prints `size()` rather than the whole set, because the iteration order of the resulting set is not guaranteed.
5. `snapshot.stream().distinct().toList()` produces `[A, B]` because the stream has an encounter order from the list and `distinct` keeps the first occurrence of each value.
6. `boxSource` inserts **the same `Box`** into the list twice. `List.copyOf` keeps both positions. After `boxSource.clear()`, the snapshot still has 2 elements; after `box.rename("new")`, both positions show `new` and `==` returns `true`. This demonstrates **shallow** copying, not deep copying.
7. `snapshot.add("Z")` throws `UnsupportedOperationException`, so it prints `mutationRejected=true`.
8. `List.copyOf(Arrays.asList("A", null))` throws `NullPointerException`: null elements are not accepted. Catching the exception lets the program run to completion.

There are no uncommented failing snippets inside the complete program. The printed output does not depend on arbitrary iteration order of a set or map.

## 7. Keeping Duplicates Does Not Mean Automatic Deep Copying

`List.copyOf` copies **the slots holding element references**; it has no contract to create a new copy of each object. With mutable objects, two issues are separate:

- **Slot count does not change:** after creating the copied list, adding/removing elements in the source list does not change `copy.size()` or the copy's slot order.
- **Object state can still change:** if `copy.get(i)` points to the same object held by other code, mutating that object can change the values observed through the copy, even though nobody added, removed, or replaced slots in the copy.

Example of one object repeated **twice by identity**:

~~~java
// Assuming the Box class and value() method are already defined.
var box = new Box("A");
var source = new ArrayList<Box>();
source.add(box);
source.add(box);

var copy = List.copyOf(source);
box.rename("B");

System.out.println(copy.size());          // 2
System.out.println(copy.get(0).value());  // B
System.out.println(copy.get(1).value());  // B
~~~

**Bottom line:** `List.copyOf` does not collapse duplicates just because two positions reference the same object. It keeps both positions. However, mutating one object causes both positions to observe the same new state.

With objects implementing value-based `equals`, two distinct yet equal instances also occupy two positions in the list. If a completely stable list is needed for long-term storage, use immutable value objects, or explicitly deep-copy element data as required. `record` is useful for shallowly immutable data models, but **does not automatically make every referenced component inside it immutable**.

## 8. Limitations Unrelated to Duplicates That You Should Know

### 8.1. A `null` Source or `null` Element Is Rejected

~~~java
// The following calls cause NullPointerException (illustrative error examples only).
List.copyOf(null);

var withNull = new java.util.ArrayList<String>();
withNull.add("A");
withNull.add(null);
List.copyOf(withNull);
~~~

Mutable lists like `ArrayList` can contain null, whereas `List.copyOf` does not accept null. **Allowing duplicates does not mean allowing null**. A string appearing two, three, or more times is valid; a null element is not.

To preserve nulls while still creating an unmodifiable list from a mutable source, you can use a wrapper over a copy:

~~~java
// Illustrative snippet inside a method.
var source = new java.util.ArrayList<String>();
source.add("A");
source.add(null);
source.add("A");

var result = java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(source)
);
System.out.println(result); // [A, null, A]
~~~

In this example, `new ArrayList<>(source)` creates a separate structure (which can hold null), and `Collections.unmodifiableList(...)` wraps the new copy to reject modifications through the result. This is still a shallow copy, not a deep copy. Do not use `List.copyOf` if the contract strictly requires preserving null elements.

### 8.2. Input Does Not Have to Be a `List`

The signature `List.copyOf(Collection<? extends E>)` accepts any suitable `Collection`, not just `List`:

~~~java
// VALID, standalone example inside a method.
var source = new java.util.LinkedHashSet<>(List.of("A", "B"));
var copy = List.copyOf(source);
System.out.println(copy); // [A, B]
~~~

`LinkedHashSet` iterates in insertion order, so the illustrative result is `[A, B]`. However, because the source `Set` contains no duplicates, `List.copyOf` cannot "restore" duplicate occurrences that were already lost earlier. If the input is a `HashSet` with an unspecified iteration order, do not rely on the printed order of `List.copyOf`.

**Exact rule:** `List.copyOf` preserves occurrences **according to the input collection's iterator**. It does not recover source data that was already deduplicated beforehand, nor does it sort elements on its own.

### 8.3. Not Required to Allocate a New Instance

~~~java
// Illustrative snippet.
var fixed = List.of("A", "A");
var copy = List.copyOf(fixed);
System.out.println(fixed.equals(copy)); // true
~~~

If the source is already a suitable unmodifiable list, `List.copyOf` **may return the same instance** or an equivalent one. Do not base logic on assuming `copy != fixed`, nor rely on `copy == fixed` to infer whether duplicates exist or not.

Lists from the `List.of` and `List.copyOf` factories are **value-based**; treat equal values as interchangeable, and avoid using identity as a logic key or synchronization lock. The contract of `copyOf` concerns data and unmodifiability, not always creating a new object.

### 8.4. Concurrent Modification of the Source While Copying

The snapshot and duplicate-count examples above assume the source is not concurrently modified while `List.copyOf` is reading elements. This is **not** a transactional, atomic snapshot operation for arbitrary mutable collections.

If another thread modifies the source during copying without proper synchronization, you cannot guarantee that the copy's counts or elements match a consistent point in time, and exceptions or implementation-dependent behavior may occur. When exact counts of each event must be captured, apply synchronization or lifecycle/concurrency control appropriate for the source data.

### 8.5. Generic Types and `var` Do Not Change Duplicates

~~~java
// Illustrative snippet:
List<String> explicit = List.copyOf(List.of("A", "A"));
var inferred = List.copyOf(List.of("A", "A"));
~~~

Both `explicit` and `inferred` have static type `List<String>`; both retain two occurrences of `"A"`. `var` (Java 10+) only infers the local variable type from the initializer expression and does not change the semantics of `List.copyOf`. Duplicate count is a property of the data and the list contract.

## 9. When Business Logic Genuinely Needs to Merge Duplicates

Sometimes the requirement is a **list of unique values**, rather than a snapshot preserving every occurrence. Apply deduplication **explicitly** before building the result:

~~~java
// Ordered stream from a List, Java 17+.
var source = List.of("A", "B", "A", "C", "B");

var keepAll = List.copyOf(source);
var unique = source.stream().distinct().toList();

System.out.println(keepAll); // [A, B, A, C, B]
System.out.println(unique);  // [A, B, C]
~~~

`distinct()` is the right choice when you need to preserve the first-appearance order on an **ordered stream**. For sources with no guaranteed encounter order, do not guess element order after `distinct`.

If you only care about membership (present/absent) and not order or occurrence counts, you can use `Set.copyOf(source)`. Do not use a `Set` when you still need indices, ordering, or repetition counts. With a source containing multiple distinct instances that are equal under `equals`, `Set.copyOf` may keep **an arbitrary representative**; if you need to prefer the first instance under an explicit rule, you must choose an appropriate processing rule yourself.

### Data Needing Occurrence Counts

If the problem is "how many times did each value appear?", do not deduplicate and lose the counts. Keep the full list to count, or aggregate into a frequency map before publishing the result:

~~~java
// Illustration inside a method.
var logs = List.of("A", "B", "A", "A");
var counts = new java.util.LinkedHashMap<String, Integer>();

for (var log : logs) {
    counts.merge(log, 1, Integer::sum);
}

System.out.println(counts); // {A=3, B=1}
~~~

`LinkedHashMap` is used so the example prints in insertion order. This is an **intentional aggregation**, not a behavior of `List.copyOf`. You can publish a snapshot of the map via `Map.copyOf(counts)` if needed, bearing in mind that a copied Map does not guarantee preserving iteration order while the Map holds the frequency information.

## 10. Common Mistakes and Fixes

| Incorrect claim or usage | Why is it wrong? | Correct approach |
| --- | --- | --- |
| "`List.copyOf` automatically removes duplicate elements" | Lists allow duplicates and `copyOf` keeps elements in iteration order. | Check `size`/`frequency` after copying; use `distinct` only when deduplication is desired. |
| "With `List.copyOf`, the count of `A` is always 1" | It has no unique-key or unique-element rule. | If the source has 3 `A`s, the copied list also has 3 `A` slots. |
| "`Set.copyOf` and `List.copyOf` keep the same count" | Set merges equal elements; List does not. | Choose the structure matching the contract. |
| "`Set.copyOf(list)` throws an error if the list has duplicates" | For `Set.copyOf`, duplicates are collapsed by keeping a representative; `Set.of` is what rejects duplicate arguments. | Distinguish `copyOf` and `of` on Set. |
| "Since the snapshot keeps duplicates, the copy can be modified" | `copyOf` returns an unmodifiable list. | Edit the mutable source before finalizing, or use a separate mutable copy. |
| "Adding a duplicate to the source adds it to an existing snapshot" | `List.copyOf` is not a live view. | Take a new snapshot when fresh data is needed. |
| "Two equal positions prove there is one object or two objects" | Value equality (`equals`) and identity (`==`) are separate concepts. | Use the appropriate equals/identity contract; `copyOf` does not deep-copy elements. |
| "`List.copyOf` can hold `null` if the source has multiple nulls" | `List.copyOf` rejects every null element. | Clean up nulls per contract or use another snapshot style that allows null. |
| "`copyOf` always creates a different instance" | It may reuse an unmodifiable input. | Do not rely on the identity of the result. |
| "Using `var` makes the list deduplicate" | `var` is only local variable type inference. | Understand the semantics of `List.copyOf(...)`, not the declaration keyword. |

## 11. Choosing in Real-World Projects

**Choose `List.copyOf(source)` when:**

1. Every occurrence is meaningful data: events, operation history, invoice line items, batch items, or priority sequences.
2. You need to preserve **iteration order** and each element's position, even when elements are equal.
3. You want to publish an unmodifiable result that is **structurally** independent of source changes happening after finalizing.
4. The source and elements are non-null, or a null-handling policy has already been applied before calling.
5. You understand the shallow-copy limitation if elements are objects with mutable state.

**Choose another approach when:**

- The requirement is **unique** values: `stream().distinct()` when maintaining ordered-stream order is needed, or `Set.copyOf` when only membership matters without indices/counts.
- The requirement is counting occurrences: keep the full list to count, or aggregate into a frequency map.
- The requirement is a live view observing source edits: `Collections.unmodifiableList(source)` has a different meaning from a copy.
- The requirement is a copy that **can still be modified**: `new ArrayList<>(source)` is a sensible choice for a mutable copy.
- The requirement is **deeply immutable** data: build immutable value objects or copy elements as needed before creating the snapshot.
- The requirement allows `null` as a meaningful element: consider a mutable copy supporting null wrapped in `Collections.unmodifiableList`, if consistent with the contract.

### Code Review Checklist

- [ ] Is the occurrence count of each value meaningful?
- [ ] Does the result need to preserve original order/positions?
- [ ] Is the source a list with duplicates or a set that already deduplicated beforehand?
- [ ] Is there any `distinct()`, `Set.copyOf`, or aggregation step accidentally dropping data?
- [ ] Can the source collection or any element be null?
- [ ] Can the source be modified after copying, or modified concurrently during copying?
- [ ] Do elements have mutable state requiring deeper snapshot handling?
- [ ] Are there tests confirming duplicates, order, unmodifiability, and structural snapshot independence?

## 12. Self-Check Exercises

**Question 1.** How many elements does `List.copyOf(List.of("A", "B", "A"))` have?

**Answer:** 3, in the order `[A, B, A]`; `"A"` appears twice.

**Question 2.** How many elements does `Set.copyOf(List.of("A", "B", "A"))` have? Does it throw an error?

**Answer:** 2 distinct elements, no error merely for duplicates; do not rely on the set's printed order.

**Question 3.** What about `Set.of("A", "A")`?

**Answer:** Throws `IllegalArgumentException` due to equal arguments.

**Question 4.** If `source = new ArrayList<>(List.of("A", "A")); copy = List.copyOf(source); source.add("A");`, how many elements does `copy` have?

**Answer:** 2. `copy` does not reflect adding a duplicate element to the source after the snapshot was taken.

**Question 5.** A source has two positions referencing the same `Box` object. How many positions remain after `List.copyOf`? If the object is modified, does the copy see the change?

**Answer:** Still 2 positions; both can observe the object's new state due to shallow copying, even though the copy's structure does not change.

**Question 6.** Does `List.copyOf(Arrays.asList("A", null, "A"))` keep two `"A"`s and one `null`?

**Answer:** It produces no result; it throws `NullPointerException` because of the `null` element. Duplicate `"A"` itself causes no error.

**Question 7.** Does `var x = List.copyOf(List.of("A", "A"));` behave differently regarding duplicates compared to `List<String> x = ...`?

**Answer:** No. Both have static type `List<String>` and data `[A, A]`. `var` has nothing to do with uniqueness.

**Question 8.** From an event list `[LOGIN, LOGIN, LOGOUT]`, should you use `Set.copyOf` just to return a read-only result?

**Answer:** No, if you need to preserve both `LOGIN` events. Use `List.copyOf` to maintain occurrence counts and order.

## 13. Authoritative Official Sources

- [Java SE 21 API — List.copyOf](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): explicitly states returning an unmodifiable list containing elements in iteration order, not reflecting source modifications, and rejecting null; `Since: 10`.
- [Java SE 26 API — List](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): the modern List contract still allows duplicate elements and `List.copyOf` remains supported.
- [Java SE 21 API — Set.copyOf](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): rules for handling duplicates, null, and Collection input data.
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-immutable-lists-sets-and-maps.html): explains differences between `List` and `Set`, `of` and `copyOf` factories, and unmodifiable snapshots.
- [Dev.java — Creating and Processing Data with Collection Factory Methods](https://dev.java/learn/api/collections-and-streams/collections-framework/factory-methods/): demonstrates current collection factories, especially `copyOf` on Java 10+.
- [Java SE 17 API — Collections.frequency](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#frequency(java.util.Collection,java.lang.Object)): how to count element occurrences without deduplicating.

**One-sentence takeaway:** `List.copyOf` creates an **unmodifiable list that still allows duplicate elements**, preserving their counts and order from the source iterator; only intentional operations like `distinct()` or converting to a `Set` remove duplicates.