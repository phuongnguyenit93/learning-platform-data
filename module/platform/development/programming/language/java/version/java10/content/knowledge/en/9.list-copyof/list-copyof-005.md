# Effects of Adding, Removing, or Replacing Elements in the Source List After `List.copyOf`

**Objective:** Precisely understand what happens to the list returned by `List.copyOf(source)` when a programmer continues calling `add`, `remove`, `set`, reordering, or changing data through another reference to **the source list**.

Since **Java 10**, `List.copyOf(Collection<? extends E>)` creates an **unmodifiable** list containing the elements of the source collection in **iteration order at copy time**. Afterward, if the source changes, the resulting list **does not reflect those changes**. This rule still applies in modern Java versions.

Points to distinguish:

1. **Structural / element-reference changes to the source** — adding, removing, replacing elements, reordering: the copied list does not change.
2. **Changing internal state of a shared element object** — such as `StringBuilder.append`: the copy still holds a reference to that same object, so the observed value can change.
3. **Attempting to directly modify the copied list** — throws `UnsupportedOperationException`. This is runtime behavior, not a compile-time error.

## 1. The Snapshot Model: Taken Once, No Two-Way Sync

~~~java
import java.util.ArrayList;
import java.util.List;

// The following statements are placed inside a method:
var source = new ArrayList<>(List.of("A", "B"));
var snapshot = List.copyOf(source);

source.add("C");

System.out.println(source);   // [A, B, C]
System.out.println(snapshot); // [A, B]
~~~

At the moment `List.copyOf(source)` runs, `snapshot` records **two elements `"A"` and `"B"`**. Adding `"C"` affects only `source`. The copy does not observe changes to the source.

You can visualize the timeline:

| Time | Action on source | Source `source` | Copy `snapshot` |
| --- | --- | --- | --- |
| T0 | Initialization | `[A, B]` | Not yet created |
| T1 | `List.copyOf(source)` | `[A, B]` | `[A, B]` |
| T2 | `source.add("C")` | `[A, B, C]` | `[A, B]` |
| T3 | `source.remove("A")` | `[B, C]` | `[A, B]` |
| T4 | `source.set(0, "X")` | `[X, C]` | `[A, B]` |

**T1 is the point at which data is captured**, not the start of a synchronized link. Therefore, the size, positions, and list of element references in the snapshot do not change due to edits on the source.

This does not depend on whether the result is declared with `var snapshot` or `List<String> snapshot`. `var` only performs static type inference; the snapshot mechanism belongs to `List.copyOf`.

## 2. Adding Elements to the Source: The Copy Does Not Receive New Elements

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("An", "Binh"));

var snapshot = java.util.List.copyOf(source);
source.add("Chi");
source.add(0, "First");

System.out.println(source);   // [First, An, Binh, Chi]
System.out.println(snapshot); // [An, Binh]
System.out.println(snapshot.size()); // 2
~~~

Both ways of adding—`add(element)` at the end and `add(index, element)` at a specific index—change only the source list. `snapshot` does not contain `"Chi"` or `"First"`.

The source list might also be modified through another reference, such as `var alias = source; alias.add("Extra");`. That still does not add elements to the snapshot, because the snapshot does not rely on the same mutable list structure.

Do not confuse this with:

~~~java
// CANNOT add to snapshot:
snapshot.add("New"); // Throws UnsupportedOperationException at runtime
~~~

The line above **compiles** because the `List` interface declares `add`, but the object returned by `copyOf` does not permit modification.

## 3. Removing Elements from the Source: The Copy Does Not Lose Elements

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("A", "B", "A", "C"));

var snapshot = java.util.List.copyOf(source);

source.remove("A"); // Removes the first occurrence of "A"
source.remove(0);   // Removes the current first element of source

System.out.println(source);   // [A, C]
System.out.println(snapshot); // [A, B, A, C]
~~~

`List.copyOf` **preserves duplicate elements and order of the source `List`** at copy time. In the example, the copy still has two `"A"` elements. Later removals on the source do not affect the copy, even if those removals delete the exact object that was previously also present in the copy.

Likewise, operations like `source.clear()`, `removeAll(...)`, `removeIf(...)`, or changes via the source's iterator (when the collection supports it) do not remove elements already recorded in the snapshot.

~~~java
source.clear();

System.out.println(source.isEmpty());   // true
System.out.println(snapshot.isEmpty()); // false
~~~

The source becoming empty does not make the already-copied list empty.

## 4. Replacing Elements with `set`: The Snapshot Keeps Old References

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("A", "B", "C"));

var snapshot = java.util.List.copyOf(source);

source.set(1, "NEW");

System.out.println(source);   // [A, NEW, C]
System.out.println(snapshot); // [A, B, C]
System.out.println(snapshot.get(1)); // B
~~~

`set(index, newValue)` replaces **the element reference at a position in the source list**. The copy does not update the reference at that position, so it keeps the original `"B"`.

This also holds when using bulk replacement operations on the source such as `replaceAll(...)`: the copy does not pick up new element references assigned into the source list.

**Note on data types:** `String` is an immutable type, so the example above is straightforward. For mutable elements, you must separate **replacing the object at a list position** from **modifying the state of the object itself that both lists reference**; section 6 explains this in detail.

## 5. Sorting or Reversing the Source: The Copy Keeps Original Order

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("C", "A", "B"));

var snapshot = java.util.List.copyOf(source);

java.util.Collections.sort(source);
java.util.Collections.reverse(source);

System.out.println(source);   // [C, B, A]
System.out.println(snapshot); // [C, A, B]
~~~

`List.copyOf` preserves **the source's iteration order at call time** and does not continue sorting along with the source. Subsequent `sort`, `reverse`, `swap`, or positional changes do not alter the snapshot's order.

If the source is a `Set` or a kind of `Collection` that does not promise iteration order, `List.copyOf(collection)` still records the order supplied by the iterator during copying; **do not assume insertion order or sorted order**. In this lesson, with an `ArrayList` source, the order is deterministic.

## 6. Important Limitation: Shallow Copy for Mutable Elements

**The snapshot list does not reflect structural source changes, but element objects can still be shared.** `List.copyOf` does not call `clone()` or create deep copies of each element.

~~~java
var item = new StringBuilder("old");
var source = new java.util.ArrayList<>(
        java.util.List.of(item));

var snapshot = java.util.List.copyOf(source);

// Modify internal STATE of the existing item object:
item.append("!");

System.out.println(source.get(0));   // old!
System.out.println(snapshot.get(0)); // old!
~~~

Both lists hold references to **the same `StringBuilder`**. `append("!")` mutates that object, so the representation seen through both lists changes together.

Now replace **the element at position 0 of the source**:

~~~java
source.set(0, new StringBuilder("new"));

System.out.println(source.get(0));   // new
System.out.println(snapshot.get(0)); // old!
~~~

This time `set` only changes the reference inside the source list. The snapshot still points to the old `StringBuilder` object containing `"old!"`.

Comparison table:

| Action | Changes elements/order of `snapshot`? | Can change the value read from a mutable element? |
| --- | --- | --- |
| `source.add(x)` | No | No, unless a shared object is mutated |
| `source.remove(x)` | No | No, unless a shared object is mutated |
| `source.set(i, x)` | No | Not due to `set`; snapshot keeps the old reference |
| `source.sort(...)` | No | Not due to reordering |
| `sharedItem.setSomething(...)` or `append(...)` | No | **Yes**, if the element is shared and the method mutates state |
| `snapshot.add(x)` / `snapshot.set(i, x)` | No: operation rejected | No, because the operation is rejected |

Therefore, claiming **"`List.copyOf` makes data completely immutable" is false** for mutable element objects. If deep immutability is needed, use immutable elements or defensively copy each object according to business requirements.

For lists of `String`, `Integer`, or records whose entire state is immutable, the result can generally be treated as effectively immutable at the observed content level. However, do not conclude that every record is automatically deeply immutable: a record can still hold references to mutable objects.

## 7. Comparison with `Collections.unmodifiableList(source)`

Both approaches **prevent the receiver from modifying directly**, but react differently when **the source** changes:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

// Inside a method:
var source = new ArrayList<>(List.of("A", "B"));

var view = Collections.unmodifiableList(source);
var snapshot = List.copyOf(source);

source.add("C");
source.set(0, "X");

System.out.println(source);   // [X, B, C]
System.out.println(view);     // [X, B, C]
System.out.println(snapshot); // [A, B]
~~~

- `Collections.unmodifiableList(source)` creates an **unmodifiable view** wrapping the source. Calling `view.add(...)` is rejected, but edits made through `source` are still **visible through the view**.
- `List.copyOf(source)` creates an **unmodifiable snapshot** of the source's structure at call time. Subsequent modifications to `source` do not appear in the snapshot.

Do not use `Collections.unmodifiableList` when the goal is a snapshot independent of a mutable source, and do not expect `List.copyOf` to update continuously like a view.

**Note when the source is already an unmodifiable list:** `List.copyOf` is permitted to reuse a suitable instance instead of always allocating a new object. Thus you should not check `snapshot != source` to determine whether the copy is correct. The contract to verify is **content and unmodifiability**, not identity.

## 8. Complete Program Verifying Each Case

Save the file **`ListSourceChangesDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class ListSourceChangesDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B", "A"));
        var snapshot = List.copyOf(source);
        var view = Collections.unmodifiableList(source);

        System.out.println("initial=" + snapshot);

        // 1. Add to source.
        source.add("C");
        System.out.println("afterAdd=" + source);
        System.out.println("snapshotAfterAdd=" + snapshot);

        // 2. Remove element from source.
        source.remove("B");
        System.out.println("afterRemove=" + source);

        // 3. Replace element at a position in source.
        source.set(0, "X");
        System.out.println("afterSet=" + source);

        // 4. Reorder source.
        Collections.swap(source, 0, 2);
        System.out.println("afterSwap=" + source);
        System.out.println("snapshotFinal=" + snapshot);
        System.out.println("viewFinal=" + view);

        // 5. Cannot modify snapshot directly.
        try {
            snapshot.add("Z");
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshotAdd=blocked");
        }
        try {
            snapshot.set(0, "Y");
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshotSet=blocked");
        }

        // 6. Shallow copy: shares mutable object, does not share
        // list structure.
        var item = new StringBuilder("old");
        var objectSource = new ArrayList<>(List.of(item));
        var shallow = List.copyOf(objectSource);

        item.append("!");
        System.out.println("mutableElement=" + shallow.get(0));

        objectSource.set(0, new StringBuilder("new"));
        System.out.println(
                "afterObjectReplaceSnapshot=" + shallow.get(0));
        System.out.println(
                "afterObjectReplaceSource=" + objectSource.get(0));

        // 7. List.copyOf does not accept null elements.
        try {
            List.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException ex) {
            System.out.println("null=blocked");
        }
    }
}
~~~

Compile and run with **JDK 17+** (the APIs and syntax in the code are compatible with Java 10 and later):

~~~bash
javac ListSourceChangesDemo.java
java ListSourceChangesDemo
~~~

**Exact `stdout` output:**

~~~text
initial=[A, B, A]
afterAdd=[A, B, A, C]
snapshotAfterAdd=[A, B, A]
afterRemove=[A, A, C]
afterSet=[X, A, C]
afterSwap=[C, A, X]
snapshotFinal=[A, B, A]
viewFinal=[C, A, X]
snapshotAdd=blocked
snapshotSet=blocked
mutableElement=old!
afterObjectReplaceSnapshot=old!
afterObjectReplaceSource=new
null=blocked
~~~

How to read it:

1. `snapshot` always keeps the three elements `[A, B, A]` and **preserves duplicates**, regardless of additions, removals, replacements, or reordering on the source.
2. `view` reflects the final state of the source `[C, A, X]` because it is only an unmodifiable view.
3. Direct `add`/`set` calls on `snapshot` throw `UnsupportedOperationException`; the program catches the exceptions to continue.
4. The old `StringBuilder` is referenced by `snapshot`, so after `append` it shows `old!`. Replacing the element in `objectSource` with a new object does not switch `snapshot` to the new object.
5. Having `null` in the source at the time of `List.copyOf` causes `NullPointerException`.

The output does not depend on unspecified iteration order: the main source is an `ArrayList` with a known order.

## 9. Creating a New Copy After the Source Changes

`List.copyOf` **does not automatically refresh an old snapshot**. If you want to capture the new state, call it again:

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("A", "B"));

var first = java.util.List.copyOf(source); // [A, B]

source.add("C");

var second = java.util.List.copyOf(source); // [A, B, C]

System.out.println(first);  // [A, B]
System.out.println(second); // [A, B, C]
~~~

`first` and `second` capture **two different points in time**. Creating the second snapshot does not change the first snapshot.

When code needs to publish a new list every time data updates, it can keep different snapshots and pick which one to use. Avoid calling `copyOf` repeatedly inside every loop merely to read when the data does not need a fresh snapshot, because repeatedly copying a mutable source introduces unnecessary overhead.

## 10. Practical Issues: `null`, Duplicates, Source Types, and Consistency

### `null` Source or `null` Element

~~~java
// The following snippets illustrate invalid cases:
// List.copyOf(null); // NullPointerException
// List.copyOf(Arrays.asList("A", null)); // NullPointerException
~~~

The method does not accept a **`null` source collection** or **any `null` element** at call time. If `null` is added to the source **after** a valid snapshot was already created, the old snapshot does not suddenly contain `null`; however, a new call to `List.copyOf(source)` will fail while the source still has a null element.

### Duplicate Elements and Order

`List.copyOf` keeps all elements (including equal elements), in the exact iteration order of the source at copy time. There is no deduplication step like `Set`. Therefore, later changes to the source that increase or decrease an element's occurrence count **do not** alter the occurrence counts in an older snapshot.

If the input is a `Collection` with an unstable iteration order, the snapshot order reflects the actual order of that copy pass. For applications needing deterministic sorting, convert to a clearly ordered source before calling `copyOf`.

### Concurrent Changes While Copying

The snapshot commitment here applies when the source is copied in a valid, stable state. `List.copyOf` **is not a multithreaded synchronization tool**. If another thread concurrently edits the source while `copyOf` is iterating, do not assume you will get an atomic/consistent snapshot; behavior depends on the collection and its concurrent-access rules.

When a consistent snapshot is needed in a multithreaded environment, synchronize source access under a shared protocol or choose an appropriate data structure / snapshot mechanism. Once created, the unmodifiable list itself still **does not make mutable element objects thread-safe**.

## 11. Applying It to Protect Data in APIs

If a constructor accepts a list from outside and keeps the reference directly, the caller can continue mutating that list and affect the class's internal state. `List.copyOf` is an appropriate **defensive copy** choice when you only need to capture the list structure and the elements are immutable.

~~~java
import java.util.List;

public final class CourseCatalog {
    private final List<String> courses;

    public CourseCatalog(List<String> input) {
        // Capture at object construction time.
        this.courses = List.copyOf(input);
    }

    public List<String> courses() {
        return courses; // Prevent callers from modifying directly.
    }
}
~~~

This is a **standalone example class without a `main` method**. Suppose an `ArrayList<String>` is passed to the constructor, and afterward `input.add(...)`, `input.remove(...)`, or `input.set(...)` is called; the `courses` field does not change due to those operations. Furthermore, callers receiving the result from `courses()` cannot modify the list via `add`/`set`.

With `String`, element immutability supports the data-protection goal. If courses are stored in mutable objects like a `Course` with setters, `List.copyOf` does not prevent those setters from changing observed state. In that case, consider designing immutable elements or copying each object individually.

## 12. Common Mistakes and Fixes

| Misconception / error | Reality | How to handle |
| --- | --- | --- |
| "Adding to source makes the snapshot get the new element." | False, the snapshot keeps its creation-time state. | Create a new snapshot when fresh state is needed. |
| "`source.remove` or `source.clear` drops elements in the snapshot." | False, snapshot structure is independent. | Distinguish source and copy. |
| "`source.set(i, x)` replaces the element at the same index in the snapshot." | False, snapshot keeps the old reference. | Identify capture time and stored references. |
| "Once `List.copyOf` is called, every observed value is deeply immutable." | False for mutable elements. | Use immutable elements or deep defensive copies. |
| "`List.copyOf` is identical to `Collections.unmodifiableList(source)`." | No: a view tracks the source, a snapshot does not track source edits. | Choose API based on needing live updates vs. a snapshot. |
| "`List.copyOf` always allocates a new object." | Not guaranteed; a suitable instance may be reused. | Do not depend on `==`; verify behavior. |
| "You can add `null` to a snapshot." | No: copying a source with null throws NPE, and modifying the snapshot is blocked. | Check/remove null before copying, or choose a suitable data model. |
| "A snapshot can be created consistently even while multiple threads edit source concurrently." | No such general guarantee exists. | Synchronize source access/copying. |

## 13. Self-Check Exercises

### Exercise 1 — Determine Values After Operations

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("red", "green", "blue"));
var copy = java.util.List.copyOf(source);

source.add("yellow");
source.remove("green");
source.set(0, "black");

System.out.println(source);
System.out.println(copy);
~~~

**Answer:** `source` prints `[black, blue, yellow]`; `copy` prints `[red, green, blue]`. Removing, adding, and replacing on the source do not affect the copy.

### Exercise 2 — Mutable State and Reference Replacement

~~~java
var builder = new StringBuilder("A");
var source = new java.util.ArrayList<>(
        java.util.List.of(builder));
var copy = java.util.List.copyOf(source);

builder.append("B");
source.set(0, new StringBuilder("C"));

System.out.println(source.get(0));
System.out.println(copy.get(0));
~~~

**Answer:** `source` prints `C`, and `copy` prints `AB`. The copy still holds the old object, and that old object's contents were modified beforehand.

### Exercise 3 — Choosing the Right Tool

An API needs to return the state as of query time, even if the caller retains the original list and continues updating it. **Should you choose `List.copyOf` or `Collections.unmodifiableList(source)`?**

**Answer:** Choose `List.copyOf(source)` (assuming the source is valid and copying occurs safely) to capture a snapshot. `Collections.unmodifiableList` is a view reflecting changes from the source, so it does not satisfy the requirement of "state as of query time."

## 14. Takeaways

- `List.copyOf(source)` captures elements **in iteration order and with exact occurrence counts at call time**.
- **Subsequent `add`, `remove`, `set`, `sort`, `clear`, or structural edits via another reference to the source do not change the snapshot**.
- To capture updated source data, **call `List.copyOf` again** to create a snapshot at the new point in time.
- `List.copyOf` returns a list that **cannot be directly modified** (mutators throw `UnsupportedOperationException`).
- **A structural snapshot does not mean a deep copy**: mutable element objects can still change state.
- **`Collections.unmodifiableList(source)` is a view**, which can reflect source changes; do not confuse it with a snapshot.
- Avoid assumptions about identity, `null` acceptance, or concurrency safety that the API does not promise.

### Official References

- [Java SE 26 — `List.copyOf(Collection)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): contract of not reflecting subsequent source modifications; rejects null; `Since: 10`.
- [Oracle — Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html): distinguishes unmodifiable copies from unmodifiable views in API design.