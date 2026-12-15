# Structurally Independent Copy vs. View of Source Data

## 1. The Problem: Both Are "Read-Only" Collections, but Does the Data Change with the Source?

A program often creates a modifiable `List`, `Set`, or `Map` to gather data, then hands it to another part of the code with read-only access. There are **two distinct contracts** to tell apart:

- **Unmodifiable copy, structurally independent** (*unmodifiable snapshot*): the set of elements, list order, or key–value mappings are captured when the copy is created. Subsequent additions, removals, or replacements in the **source** collection do not change the structure of the copy.
- **Unmodifiable view**: the recipient cannot call mutating operations through the view, but the view still reads data from the **underlying** collection. If another piece of code modifies the underlying collection, the results read through the view may change accordingly.

Example from Java 10 to modern JDKs:

~~~java
// Illustrative snippet placed inside a method, with java.util.* imported.
List<String> source = new ArrayList<>(List.of("A", "B"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
~~~

Both `view` and `snapshot` reject `add`, `remove`, or `set` through themselves. The difference is that **the view reflects changes from the source**, whereas **the snapshot keeps the captured structure**.

**Scope to understand clearly:** "structurally independent" is not synonymous with deep-copying every element object. If an element is a modifiable object and both the source and the copy hold references to that object, object state changes can still be seen in both. This will be illustrated separately in Section 6.

This lesson focuses on still-supported APIs: `List.copyOf`, `Set.copyOf`, `Map.copyOf` (added in Java 10), along with the `Collections.unmodifiable...` methods (views remain valid APIs with clear use cases). Internal Java mechanisms or deprecated APIs are not needed.

## 2. Four Concepts That Must Be Separated

**(1) Modifiable collection**

~~~java
var source = new ArrayList<>(List.of("A", "B"));
source.add("C");
source.set(0, "X");
source.remove("B");
~~~

`ArrayList` allows changing the count and elements through public methods, provided the API's conditions are met.

**(2) Unmodifiable view**

~~~java
List<String> view = Collections.unmodifiableList(source);
~~~

`view.add("D")` is rejected with `UnsupportedOperationException`. However, `source.add("D")` can still succeed and cause `view` to read `"D"`. A wrapper does not mean the underlying data has been frozen.

**(3) Unmodifiable snapshot**

~~~java
List<String> snapshot = List.copyOf(source);
~~~

`snapshot` disallows modification through its API, and `source.add("D")` or `source.remove("A")` after the copy is created does not change the positions or elements captured in `snapshot`. The copy may hold **references** to the same element objects.

**(4) Deeply immutable data**

A collection only truly holds **deeply immutable content** if the objects you care about inside it also have immutable state or are copied/frozen under an appropriate contract. `List.copyOf` by itself does **not** deep-copy the object tree.

Both "unmodifiable" approaches prevent users from calling structural modification operations through the returned result. They differ in whether **external changes** affect the data the reader sees.

## 3. Snapshot-Creating APIs Since Java 10

| Method | Source parameter | Result | Notes |
| --- | --- | --- | --- |
| `List.copyOf(Collection<? extends E>)` | Any valid `Collection` | Unmodifiable `List<E>`, preserving the source's iteration order when copied | Allows duplicate elements; does not accept `null` |
| `Set.copyOf(Collection<? extends E>)` | A `Collection`, including `List` | Unmodifiable `Set<E>`, no duplicate elements per `equals` | If the source has duplicates, keeps an arbitrary element from each duplicate group; resulting iteration order is not guaranteed |
| `Map.copyOf(Map<? extends K, ? extends V>)` | A `Map` | Unmodifiable `Map<K,V>` containing the mappings at creation time | Does not accept `null` keys or values; do not rely on resulting iteration order |

All three methods carry `Since: 10` in the current Java SE Javadoc. They work on Java 17+ and modern JDKs under the API contract.

### Snapshot for List

~~~java
// Snippet inside a method.
var mutable = new ArrayList<>(List.of("Java", "Kotlin"));
var snapshot = List.copyOf(mutable);

mutable.set(0, "JDK");
mutable.add("Scala");

System.out.println(mutable);  // [JDK, Kotlin, Scala]
System.out.println(snapshot); // [Java, Kotlin]
~~~

`List.copyOf` records elements in **the iteration order** of the input collection; for `ArrayList`, that is list order. Subsequent `set` as well as `add` operations on `mutable` do not change the positions in `snapshot`.

### Snapshot for Set

~~~java
// Do not print the Set directly because iteration order should not be relied upon.
var mutable = new LinkedHashSet<>(List.of("A", "B"));
var snapshot = Set.copyOf(mutable);

mutable.add("C");
System.out.println(mutable.contains("C"));  // true
System.out.println(snapshot.contains("C")); // false
System.out.println(snapshot.size());        // 2
~~~

`Set.copyOf` records **the set of elements**, with no guarantee of preserving the order of the input `LinkedHashSet`. If the application requires deterministic ordering, choose an appropriate return structure and contract instead of guessing the order of `Set.copyOf`.

### Snapshot for Map

~~~java
// Snippet inside a method, using import java.util.*.
var mutable = new LinkedHashMap<String, Integer>();
mutable.put("Java", 10);
var snapshot = Map.copyOf(mutable);

mutable.put("Java", 17);
mutable.put("Kotlin", 2);

System.out.println(mutable.get("Java"));          // 17
System.out.println(snapshot.get("Java"));         // 10
System.out.println(snapshot.containsKey("Kotlin")); // false
~~~

`Map.copyOf` records key–value mappings. Modifying a key's value or adding a new key in `mutable` does not change `snapshot`'s entries. Do not use `snapshot.toString()` to infer key order because the result does not guarantee the iteration order of the source `LinkedHashMap`.

## 4. The `Collections.unmodifiable...` Views

The Java Collections Framework also provides:

~~~java
Collections.unmodifiableList(list);
Collections.unmodifiableSet(set);
Collections.unmodifiableMap(map);
Collections.unmodifiableCollection(collection);
~~~

These methods create **a read view** wrapping the source collection. When calling `view.get(...)`, `view.contains(...)`, `view.size()`, or `view.get(key)`, results are read through the underlying collection per the wrapper's contract. Callers cannot modify it using mutator methods on the view, but code holding the original `list`/`set`/`map` reference can still modify it.

~~~java
// Illustrative snippet.
var source = new ArrayList<>(List.of("A"));
var view = Collections.unmodifiableList(source);

source.add("B");
System.out.println(view); // [A, B]

source.remove("A");
System.out.println(view); // [B]
~~~

**What makes a view useful?** When a component wants to provide a read window into **the current state** while retaining full control to update internal data. Recipients can read new changes through the view after the source updates. That is the right behavior when the product needs to observe changing data.

**What makes a view dangerous if misunderstood?** A caller receives a "read-only collection" and assumes it is a stable snapshot for processing, caching, reporting, or consistency checks. If the source owner changes it, the view will read different data. With multiple threads, appropriate synchronization on the source is also required; the `unmodifiable...` wrapper does not turn a mutable collection into a thread-safe one.

### Direct Comparison

| Scenario | `Collections.unmodifiableList(source)` | `List.copyOf(source)` |
| --- | --- | --- |
| Can `result.add(...)` be called? | No | No |
| Source calls `source.add(...)` afterward | View sees the new element | Snapshot does not have the new element |
| Source calls `source.set(...)` afterward | View sees the new value at the position | Snapshot keeps the original element reference at that position |
| Source calls `source.remove(...)` afterward | View reflects the removal | Snapshot keeps the original structure |
| Element is a mutable object and is modified | Changes can be seen | Changes can still be seen, due to shallow copy |
| `null` source or `null` element? | Wrapper reflects source data if that collection allows it | `List.copyOf` rejects `null` source or `null` elements |
| Used to publish "current data" | Suitable when a live view is desired | Must be called again to get a new snapshot |
| Used as a stable structure for a single pass | Stability not guaranteed if source keeps changing | Structurally suitable once created |

For `Set` and `Map`, the equivalent rules apply: `Collections.unmodifiableSet(sourceSet)` and `Collections.unmodifiableMap(sourceMap)` are **views**, while `Set.copyOf` and `Map.copyOf` are **structural snapshots** when the source is mutable.

## 5. Before–After Example: Preventing Unintended Mutation Exposure

Suppose a class stores feature names that outsiders may only read:

~~~java
// Illustrative example inside class FeatureFlags.
private final List<String> flags = new ArrayList<>();

public List<String> getFlagsView() {
    return Collections.unmodifiableList(flags);
}

public List<String> getFlagsSnapshot() {
    return List.copyOf(flags);
}
~~~

This is **a class-member snippet**, not a complete Java file. Both methods have the explicit return type `List<String>`, but different contracts.

- `getFlagsView()`: if the class internally mutates `flags` by adding or removing elements, external code holding the view will see the changes on subsequent reads. Even without calling `add` on the view, outsiders do not have a stable snapshot.
- `getFlagsSnapshot()`: the elements and length of the returned snapshot list do not change when `flags` is modified. To get new data, the caller must obtain another snapshot.
- `private final` only forbids **reassigning the `flags` field variable**, not `flags.add(...)` or `flags.remove(...)`. Adding `final` to the reference does not create a snapshot.

If the goal is "the result of a computation will not change structure after handoff," using a snapshot is the clear contract. If the goal is "track the latest updated state," a view can be appropriate, but this must be reflected in the API name/documentation and synchronization must be handled when multiple threads exist.

### Copying First and Then Wrapping in a View Also Creates a Structural Snapshot

`copyOf` is not the only way to create an independent structure. An example that remains valid today:

~~~java
List<String> snapshot = Collections.unmodifiableList(
        new ArrayList<>(source)
);
~~~

With `source` as a modifiable list, `new ArrayList<>(source)` creates a **new collection**, and then `unmodifiableList` prevents modification through the wrapper. Because the new backing list is not exposed outside this snippet, changes to the **original source** do not affect the structure of the result.

Unlike `List.copyOf`, this approach can keep `null` elements if the input `ArrayList` contains `null`; however, it is still a **shallow copy**, not a deep copy. In cases where data contains no `null` and only an unmodifiable snapshot is needed, `List.copyOf(source)` is shorter and expresses intent better.

**Distinguishing the result:** `new ArrayList<>(source)` by itself is only a **modifiable** copy. To prevent the recipient from modifying it, wrap the new copy in a view or use `List.copyOf`.

## 6. Shallow Copy: Element Objects Can Still Change

The core point of **"structurally independent"**: only the container/references and element layout of the collection are independent. Element objects do not automatically become immutable.

~~~java
// Illustrative code snippet inside the same class, containing the following declarations.
static class Item {
    String name;

    Item(String name) {
        this.name = name;
    }
}

// Inside a method:
var item = new Item("Ban đầu");
var source = new ArrayList<Item>();
source.add(item);

var snapshot = List.copyOf(source);

item.name = "Đã đổi";
source.clear();

System.out.println(snapshot.size());    // 1
System.out.println(snapshot.get(0).name); // Đã đổi
~~~

- `source.clear()` empties the source collection, yet `snapshot.size()` remains `1`: the copy is **structurally** independent.
- `item.name = "Đã đổi"` modifies the same object that `snapshot.get(0)` references. The copy sees the new name: **there is no deep copy**.
- `snapshot.set(0, new Item(...))` is invalid at runtime and throws `UnsupportedOperationException`, but modifying state *inside `Item`* does not go through a list mutator, so the wrapper cannot prevent it.

The same applies to `Map.copyOf` if a **value** is a mutable object. The new map holds independent mappings, but may point to the same value object that other code is mutating. For **mutable keys**, changing fields that affect `equals` or `hashCode` can even break map/set lookup assumptions; prefer immutable keys.

### What If Deeply Immutable Data Is Needed?

You can separate data into truly immutable objects. For example, `record Item(String name) {}` carries immutable `String` data; if a record contains only immutable components, a structural snapshot is usually sufficient for stable reading.

~~~java
// Java 17+, illustrative record snippet at class/file level.
record Item(String name) {}
~~~

**However, records do not automatically deep-copy every field**: a record containing a `List<String>` may still hold a mutable list passed in if the constructor does not take a copy. For multi-layered mutable objects, you must proactively copy or freeze child data at structure creation time and design components so mutable references do not leak.

Do not use the fact that `snapshot` does not change when printed in a `String` example to claim that `List.copyOf` performs a deep copy. `String` is inherently immutable, so a `String` example does not expose the shared-reference issue.

## 7. Complete Java 17+ Program: Seeing Snapshot and View Clearly

Save the file as **`SnapshotVsViewDemo.java`**. The program uses still-supported public APIs and intentionally prints ordered properties or individual values so the output does not depend on the iteration order of `Set.copyOf` or `Map.copyOf`.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class SnapshotVsViewDemo {
    static final class Box {
        private String label;

        Box(String label) {
            this.label = label;
        }

        void rename(String newLabel) {
            this.label = newLabel;
        }

        String label() {
            return label;
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("red", "blue"));
        List<String> view = Collections.unmodifiableList(source);
        List<String> snapshot = List.copyOf(source);

        source.set(0, "green");
        source.add("gold");

        System.out.println("source=" + source);
        System.out.println("view=" + view);
        System.out.println("snapshot=" + snapshot);

        source.remove("blue");
        System.out.println("viewAfterRemove=" + view);
        System.out.println("snapshotAfterRemove=" + snapshot);

        var box = new Box("v1");
        var boxes = new ArrayList<Box>();
        boxes.add(box);
        var boxCopy = List.copyOf(boxes);

        box.rename("v2");
        boxes.clear();
        System.out.println("boxCopySize=" + boxCopy.size());
        System.out.println("boxCopyElement=" + boxCopy.get(0).label());

        var setSource = new LinkedHashSet<>(List.of("a", "b"));
        Set<String> setView = Collections.unmodifiableSet(setSource);
        Set<String> setCopy = Set.copyOf(setSource);
        setSource.add("c");
        System.out.println("setViewSize=" + setView.size());
        System.out.println("setCopyHasC=" + setCopy.contains("c"));

        var mapSource = new LinkedHashMap<String, Integer>();
        mapSource.put("a", 1);
        Map<String, Integer> mapView = Collections.unmodifiableMap(mapSource);
        Map<String, Integer> mapCopy = Map.copyOf(mapSource);
        mapSource.put("a", 9);
        mapSource.put("b", 2);
        System.out.println("mapViewA=" + mapView.get("a"));
        System.out.println("mapCopyA=" + mapCopy.get("a"));
        System.out.println("mapCopyHasB=" + mapCopy.containsKey("b"));

        try {
            snapshot.add("new");
        } catch (UnsupportedOperationException expected) {
            System.out.println("snapshotMutable=false");
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 SnapshotVsViewDemo.java
java SnapshotVsViewDemo
~~~

**Exact stdout:**

~~~text
source=[green, blue, gold]
view=[green, blue, gold]
snapshot=[red, blue]
viewAfterRemove=[green, gold]
snapshotAfterRemove=[red, blue]
boxCopySize=1
boxCopyElement=v2
setViewSize=3
setCopyHasC=false
mapViewA=9
mapCopyA=1
mapCopyHasB=false
snapshotMutable=false
~~~

### Output Analysis

1. At the time `List.copyOf(source)` was called, the source list had `[red, blue]`. After `set` and `add`, the source and view are both `[green, blue, gold]`, while the snapshot remains `[red, blue]`.
2. `source.remove("blue")` leaves the view with `[green, gold]`. The snapshot keeps `[red, blue]` because removing from the source does not affect the copy's structure.
3. `Box` is a mutable element. `box.rename("v2")` changes the state of the object referenced by both the source and the snapshot. After `boxes.clear()`, the snapshot still has one element with label `v2`.
4. `Set.copyOf` does not reflect `"c"` added afterward; the `Set` view reflects the new size. The program does not print the whole set, avoiding reliance on an unguaranteed iteration order.
5. `Map.copyOf` keeps the mapping `"a" → 1` and does not have `"b"`. The map view reads value `9` from the modified source.
6. Calling `snapshot.add("new")` raises `UnsupportedOperationException`; the program catches the exception to demonstrate that the snapshot does not allow structural modification through this reference.

All output comes from sequential operations on a single thread; the example makes no assumptions about behavior when the source collection is modified concurrently by multiple threads.

## 8. Contract Limitations of `copyOf` to Know

### 8.1. Nulls Are Not Supported

~~~java
// The following calls do NOT succeed; they illustrate exceptions, not sequential execution.
List.copyOf(java.util.Arrays.asList("A", null)); // NullPointerException
Set.copyOf(java.util.Arrays.asList("A", null));  // NullPointerException

Map<String, Integer> nullable = new java.util.HashMap<>();
nullable.put("A", null);
Map.copyOf(nullable);                           // NullPointerException
~~~

`List.copyOf` and `Set.copyOf` also reject a `null` source argument, and `Map.copyOf` rejects a `null` source map or `null` keys/values. The example uses `Arrays.asList` solely to create data containing `null`; this is not a standalone program. If input data is allowed to contain null, decide on a policy: filter, reject with an error, normalize, or choose a different structure; do not silently alter data if the contract does not allow it.

### 8.2. Duplicate Element Counts

- `List.copyOf` preserves duplicate occurrences of elements in the input's iteration order.
- `Set.copyOf` accepts a `Collection` input containing multiple equal elements and keeps only one representative for each duplicate group under `equals`. If distinct instances are equal under `equals`, do not assume which instance is kept.
- `Set.of("A", "A")` is a **different** method: passing duplicate elements throws `IllegalArgumentException`. Do not equate `Set.of` with `Set.copyOf`.
- `Map.copyOf` takes a `Map`; by nature a `Map` cannot simultaneously have two entries with the same key under its key criteria. Do not invent a "duplicate key merge rule" for `Map.copyOf`.

~~~java
// VALID:
var repeated = List.of("A", "A", "B");
var listCopy = List.copyOf(repeated);  // size() == 3
var setCopy = Set.copyOf(repeated);    // size() == 2

System.out.println(listCopy.size()); // 3
System.out.println(setCopy.size());  // 2
~~~

Do not depend on the displayed order of `setCopy`. If the application needs ordering, use an abstraction that fulfills that requirement.

### 8.3. No Guarantee of Allocating a New Object on Every Call

~~~java
// Illustrative snippet inside a method.
var original = List.of("A", "B");
var copy = List.copyOf(original);
System.out.println(original.equals(copy)); // true
~~~

`copyOf` may **reuse an already unmodifiable collection** instead of always allocating a new physical copy. The Javadoc and Oracle guides explicitly note that if the input is already unmodifiable, copying may not be necessary. Therefore:

- Do not write logic based on `original == copy` or `original != copy`.
- Do not use the identity of these collections as a key for caching or deduplication based only on "this is a new copy."
- Do not use the returned objects in identity-based synchronization; unmodifiable collections from these factories are specified as value-based.

The contract to rely on is **content and unmodifiability**, not always getting a new object address. When the source is truly mutable, `copyOf` provides a result that does not reflect subsequent structural modifications to the source.

### 8.4. Snapshots Do Not Automatically Guarantee Atomicity During Concurrent Source Updates

`List.copyOf(source)`, `Set.copyOf(source)`, and `Map.copyOf(source)` are **not** concurrent "transactional freezes" for arbitrary mutable collection implementations. If multiple threads mutate the source while a copy is being created, you must not assume the snapshot represents a consistent point-in-time state in a transactional sense. Depending on the implementation, exceptions or results violating your assumptions may occur.

When a consistent snapshot is needed, synchronize properly with writers, use data/collections suited to your concurrency requirements, or take the snapshot at a point when the source is not being modified. Once created, container unmodifiability does not protect the state of **mutable elements** from changes by other threads.

### 8.5. Element Object Mutability Is Independent of Container Mutators

Even when `snapshot.add(...)` throws `UnsupportedOperationException`, `snapshot.get(0).setName(...)` can still execute if the object at that position allows modification. If an object is used as a key in a map/set and fields participating in `equals/hashCode` are mutated, queries such as `contains` or `get` may no longer behave as intended. For true data stability, prefer immutable value objects or copy elements individually.

## 9. Choosing an API Based on Needs

| Practical need | Usually suitable choice | Reason |
| --- | --- | --- |
| Return a computed list that does not change after being returned | `List.copyOf(source)` | Does not reflect subsequent structural changes to `source` |
| Return a finalized set of permission codes / feature flags | `Set.copyOf(source)` | Independent membership set, unmodifiable through the result |
| Return a key–value configuration table at a point in time | `Map.copyOf(source)` | Structurally independent mappings after copy time |
| Provide read access that stays up to date with an internal collection | `Collections.unmodifiableList(source)` or Set/Map variants | Live view, reads through the backing collection |
| Need an unmodifiable result that allows `null` elements | Consider `Collections.unmodifiableList(new ArrayList<>(source))` if the contract accepts null | Captures structure in a new collection, then wraps it as unmodifiable |
| Need a copy that can continue to be modified | `new ArrayList<>(source)`, `new HashSet<>(source)`, `new HashMap<>(source)` | New collection that still supports modification |
| Need a snapshot containing mutable objects whose state cannot be changed | Copy/normalize each element into an immutable type before creating the final collection | `copyOf` is not a deep copy |
| Need a consistent data view/snapshot across multiple threads | Design synchronization or an appropriate concurrency data model | `unmodifiable` does not replace concurrency management |

**Do not confuse with `List.of`, `Set.of`, `Map.of`:** these factories create unmodifiable collections directly from the elements/entries you provide. They are useful for known values and have existed since Java 9; `copyOf` (Java 10) is designed to obtain an unmodifiable collection from an **existing collection/map**. All remain valid APIs.

A snapshot-creating method should normally expose its return type via an interface, for example:

~~~java
public static List<String> namesSnapshot(List<String> source) {
    return List.copyOf(source);
}
~~~

This is an **illustrative method**, placed inside a class. The `List<String>` signature tells callers the type contract; the name and documentation should clarify that it is a structural snapshot and whether the elements are immutable.

## 10. Common Mistakes

**Mistake 1: "`Collections.unmodifiableList(source)` is a copy."** Wrong: it is a view, so `source.add(...)` can cause the result to differ. If structural independence is needed, create an actual copy.

**Mistake 2: "`List.copyOf(source)` deep-copies elements."** Wrong: for mutable objects, the copy can still point to the same objects. If an object's state changes, reads will reflect that change.

**Mistake 3: "If a collection is unmodifiable, all objects inside are immutable too."** Wrong: unmodifiable is a contract on **container** mutating APIs; it does not force every element to be immutable.

**Mistake 4: "A snapshot must have a different reference from the source."** Wrong: when the source is already unmodifiable, the method may return an appropriate existing instance; do not use `==` to define a snapshot.

**Mistake 5: "Copies of `LinkedHashSet`/`LinkedHashMap` always preserve print order."** Wrong: `Set.copyOf`/`Map.copyOf` do not promise to preserve the encounter/iteration order of the source implementation. If tests only check membership, use `contains`/`get`/`size` instead of comparing `toString()` of the set/map.

**Mistake 6: "`Set.copyOf` on a list with duplicates throws an error like `Set.of`."** Wrong: `Set.copyOf` keeps a representative of equal groups, whereas `Set.of` rejects duplicate arguments.

**Mistake 7: "`copyOf` accepts anything, including null."** Wrong: these methods reject `null` by contract. Define your data policy before taking a snapshot.

**Mistake 8: "An unmodifiable view is thread-safe."** Wrong: if the underlying collection is modified from another thread without proper synchronization, a view does not eliminate race conditions. Even a container snapshot does not make mutable element objects thread-safe.

**Mistake 9: "A snapshot will receive new data when the source is updated."** Wrong: a new snapshot must be created for subsequent structural changes. If live change tracking is needed, explicitly design a live view or an appropriate subscription mechanism.

## 11. Comprehension Check Exercises

**Question 1.** With `var source = new ArrayList<>(List.of("A")); var view = Collections.unmodifiableList(source); var copy = List.copyOf(source); source.add("B");`, what are the values of `view` and `copy`?

Answer: `view` is `[A, B]`, `copy` remains `[A]`. The view reads through the source; the snapshot captured the structure before `add`.

**Question 2.** After `List.copyOf(source)`, what happens if `copy.add("C")` is called?

Answer: `UnsupportedOperationException`. The `copyOf` method returns a list that cannot be modified through the returned reference.

**Question 3.** A `Box` in `List.copyOf` has a mutable field. If `box.name` is modified after creating the list copy, does `copy.get(0).name` change?

Answer: The new value can be seen if both the source and the copy hold the same `Box` reference; `copyOf` is a shallow copy of elements, not a copy of each object's state.

**Question 4.** Does `Set.copyOf(List.of("A", "A", "B"))` throw a duplicate error?

Answer: No. The result has two distinct elements under `equals`. `Set.of("A", "A", "B")` is the call that is rejected for duplicates.

**Question 5.** If `List<String> original = List.of("A"); List<String> copy = List.copyOf(original);`, can we assert `original != copy`?

Answer: No. With an already unmodifiable source, the implementation may reuse the instance. Check content and the API contract, not identity.

**Question 6.** Why is `List.copyOf(source)` insufficient to guarantee a deeply immutable multithreaded configuration?

Answer: It only guarantees that the list structure cannot be modified through the result and that subsequent structural changes to the source are not reflected in the copied list. If elements remain mutable or the snapshot is taken while the source is updated without synchronization, consistency assumptions can still be broken.

## 12. Checklist When Designing a Read-Only API

1. **State the requirement accurately:** should users see new changes from the source, or do they want data at a stable point in time?
2. **If a snapshot is needed**, prefer `List.copyOf`/`Set.copyOf`/`Map.copyOf` for valid, non-`null` data. Carefully check duplicate element and ordering rules for `Set`/`Map`.
3. **If a live view is needed**, use `Collections.unmodifiable...` and clearly document that it is a view; do not let callers mistake it for an independent copy.
4. **Evaluate inner objects:** are there mutable elements/keys/values? Do individual elements need defensive copies to avoid leaking state?
5. **Evaluate timing and concurrency:** can the source be modified during the copy? If so, design a consistent snapshot point rather than relying solely on the `copyOf` method name.
6. **Check inputs:** `null`, duplicates, iteration order requirements, serializability, and specific API contracts.
7. **Check outputs:** write tests that modify the source collection after obtaining the result, then verify the snapshot keeps its structure while the view reflects changes; if elements are mutable, try changing element state to understand shallow-copy limits.
8. **Compile and run against the actual target**, e.g., `javac --release 17` when the application runs on Java 17; do not rely on private implementation classes or incidental ordering.

## 13. Official Sources and Still-Valid Knowledge

- [Oracle JDK 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): dedicated guidance on unmodifiable copies from `copyOf`, the possibility of sharing mutable element references, and comparison with `Collections.unmodifiable...` views.
- [Oracle Java SE 27 — List API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): `List.copyOf` contract, element order, `null`, non-reflection of source changes, and notes on object identity.
- [Oracle Java SE 27 — Set API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): `Set.copyOf`, duplicate handling, `null`, and unguaranteed order.
- [Oracle Java SE 27 — Map API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): `Map.copyOf` with entries, `null` keys/values, and independence from source changes.
- [Oracle Java SE 25 — Collections API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `unmodifiableList`, `unmodifiableSet`, and `unmodifiableMap` as unmodifiable views.
- [Oracle Java SE 25 — Collection API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): official description of unmodifiable views, backing collections, and how source changes can be observed through a view.

**Key takeaway:** `copyOf` is used to create a collection that is **unmodifiable and structurally independent** from a mutable source collection; `Collections.unmodifiable...` is a **read-only view** over underlying data. Neither automatically creates a deep copy of elements. Choose based on whether you need to see new state or hold a stable snapshot, and separately design the immutability of inner data when needed.