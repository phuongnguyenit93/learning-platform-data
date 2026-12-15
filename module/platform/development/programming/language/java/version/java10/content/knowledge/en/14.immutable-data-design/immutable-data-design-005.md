# Handling Nested Collections and the Need for Deep Copying

## 1. The Problem to Solve

In Java, one collection can contain another collection, or contain objects with mutable state. Example:

~~~java
// Inside a method, with java.util.List and java.util.ArrayList imported.
var row = new ArrayList<>(List.of("A", "B"));
var table = new ArrayList<List<String>>();
table.add(row);
~~~

`table` has type `ArrayList<List<String>>`: an outer collection holding inner `List<String>` instances. To return a **read-only** table, many developers immediately write:

~~~java
List<List<String>> result = List.copyOf(table);
~~~

The statement is valid on **Java 10+**, yet it **only protects the structure of the outer list**. The inner list `row` is still a mutable `ArrayList`, and `result.get(0)` still points to that exact list. Consequently:

~~~java
row.add("C");

System.out.println(result); // [[A, B, C]]
~~~

**Core point:** `List.copyOf(table)` does not recursively invoke `List.copyOf` on each element. It creates an unmodifiable outer list, yet **does not deep-copy** element objects. Collection classes in `java.util` have no universal `deepCopy()` operation that knows how to clone arbitrary objects.

This belongs to **read-only data design**: before publishing a collection outside a method or class, you must determine **which layer needs mutation prevented** and **which state must remain unchanged after returning the result**.

This lesson uses APIs still supported on modern JDKs, especially `List.copyOf` and `Map.copyOf` (Java 10), `Collections.unmodifiable...`, records (Java 16+), and `Stream.toList()` (Java 16+). The complete program below targets **Java 17+**.

## 2. Distinguishing Four Protection Levels

| Level | Example | Effect When Mutating Source/Objects |
| --- | --- | --- |
| **Read-only live view** | `Collections.unmodifiableList(table)` | Disallows mutation through the view, yet the view reflects changes to `table` and inner elements |
| **Shallow snapshot of outer list** | `List.copyOf(table)` | Adding/removing inner lists from `table` after copying does not change the inner-list count in the copy; mutating a referenced inner list is still visible |
| **Layer-by-layer collection snapshot** | `table.stream().map(List::copyOf).toList()` | Both outer list and inner lists are unmodifiable; subsequent structural edits to source lists do not alter the snapshot |
| **Snapshot deep down to element data** | Creating new immutable value objects for each mutable object and collecting into unmodifiable lists | Shares no mutable state that external code can still alter, within the scope of the properly copied object graph |

**Do not conflate the terms:**

- *Unmodifiable* means mutators on the **received collection** are rejected; it does not assert that objects inside are also immutable.
- *Shallow copy* copies the **container and references** to elements, without automatically copying element state.
- *Defensive copy* is copying at the data ingress/egress boundary to prevent other code from unintentionally mutating your data.
- *Deep copy* in the full sense means copying **all mutable state** within the object graph scope that needs to be independent. This depends on the data model; no single Java collections call infers how to clone every class.
- *Immutable data* requires all observable state of an object to stay stable; a `record` or `final` reference by itself is not enough if it holds mutable objects inside.

If the innermost elements are `String` (immutable), a layer-by-layer list snapshot is usually sufficient. If elements are `Customer` objects with setters, snapshotting only the lists is not enough.

## 3. Common Mistake: Blocking Outer Edits While Exposing Inner Lists

Consider two-level data:

~~~java
var firstRow = new ArrayList<>(List.of("A", "B"));
var source = new ArrayList<List<String>>();
source.add(firstRow);

var outerCopy = List.copyOf(source);
~~~

After `outerCopy` is created:

~~~java
// Runtime error: outer list cannot be modified.
// outerCopy.add(List.of("X"));

// STILL VALID: inner list is an ArrayList and remains mutable.
outerCopy.get(0).add("C");

System.out.println(outerCopy); // [[A, B, C]]
~~~

`outerCopy.get(0).add("C")` does not modify the **outer list**. It retrieves the reference to the inner list and calls `add` on that mutable inner list itself. `List.copyOf` does not block this operation.

Other code can also keep the `firstRow` reference to mutate it:

~~~java
firstRow.set(0, "X");
System.out.println(outerCopy); // [[X, B, C]]
~~~

Now both mutations—via `outerCopy.get(0)` and via `firstRow`—affect the same object. The issue is not Java 10 syntax; the issue is **aliasing**: multiple references sharing the same mutable object.

### `Collections.unmodifiableList(source)` Is Also a Live View

~~~java
var source = new ArrayList<List<String>>();
var row = new ArrayList<>(List.of("A"));
source.add(row);

var view = Collections.unmodifiableList(source);
var outerCopy = List.copyOf(source);

source.add(new ArrayList<>(List.of("B")));
row.add("C");

System.out.println(view);      // [[A, C], [B]]
System.out.println(outerCopy); // [[A, C]]
~~~

- `view` reflects **adding a new inner list to `source`** because it is an unmodifiable view over the backing list `source`.
- `outerCopy` does not reflect the new inner list because it captured the outer structure at copy time.
- **Both** still see `row.add("C")` because both hold references to the mutable inner list.

Do not call `outerCopy` a deep copy just because it does not pick up a new inner list after `source.add(...)`.

## 4. How to Copy `List<List<String>>` Properly

When the innermost elements are `String` or an immutable type, you need to copy **each inner list**, then build an unmodifiable outer list:

~~~java
// Assumes input has type List<List<String>> and contains no nulls.
List<List<String>> snapshot = input.stream()
        .map(List::copyOf)
        .toList();
~~~

Step-by-step explanation:

1. `input.stream()` traverses the inner lists in the encounter order of the outer `List`.
2. `map(List::copyOf)` creates an **unmodifiable list** from the contents of each inner list. Subsequent element/order edits on **source** inner lists are not reflected in the captured inner lists.
3. `Stream.toList()` (Java 16+) creates an **unmodifiable outer list** and preserves encounter order if present.
4. Because the innermost elements are immutable `String`s, no innermost mutable object remains shared for mutation.

Example:

~~~java
// Inside a method, Java 17+.
var row = new ArrayList<>(List.of("A"));
var source = new ArrayList<List<String>>();
source.add(row);

var snapshot = source.stream()
        .map(List::copyOf)
        .toList();

row.add("B");
source.add(new ArrayList<>(List.of("C")));

System.out.println(source);   // [[A, B], [C]]
System.out.println(snapshot); // [[A]]
~~~

`snapshot` preserves the row count, row order, and contents of each row at the time the snapshot was taken. External code cannot call `snapshot.add(...)` or `snapshot.get(0).add(...)` to alter structure at either level.

**Java 10 equivalent** (without Java 16's `Stream.toList()`):

~~~java
List<List<String>> snapshot = List.copyOf(
        input.stream()
                .map(List::copyOf)
                .collect(java.util.stream.Collectors.toList())
);
~~~

`Collectors.toList()` by itself makes no promise about whether the returned list is modifiable, but `List.copyOf(...)` on the outside ensures the outer snapshot is unmodifiable. `List.copyOf` in the mapper ensures each inner list is unmodifiable. The first form is shorter if the project runs Java 17+.

### Use a Named Method for a Clear Contract

~~~java
// Placed inside a class; Java 17+.
static List<List<String>> copyTable(List<? extends List<String>> source) {
    return source.stream()
            .map(List::copyOf)
            .toList();
}
~~~

The signature `List<? extends List<String>>` allows accepting suitable subtypes of inner lists; the return type is `List<List<String>>`. The name `copyTable` only expresses an operation over **two list levels**; it should not promise to deep-copy arbitrary objects if the element type later changes from `String` to a mutable class.

## 5. Maps Containing Lists: Values Must Also Be Copied

A very common real-world case:

~~~java
var names = new ArrayList<>(List.of("Mai"));
var source = new HashMap<String, List<String>>();
source.put("team", names);
~~~

Writing only:

~~~java
var outerMapCopy = Map.copyOf(source);
~~~

produces an **unmodifiable** Map independent of adding/removing entries in the source Map. However, **the value is still the same `names` list**:

~~~java
names.add("Lan");

System.out.println(outerMapCopy.get("team")); // [Mai, Lan]
~~~

You cannot call `outerMapCopy.put("other", ...)`, yet you can call `outerMapCopy.get("team").add("X")` if that value is an `ArrayList`. This is a frequent flaw in APIs of type `Map<String,List<String>>`.

### Snapshotting Both the Map and Value Lists

~~~java
// Placed inside a class; Java 17+.
static Map<String, List<String>> copyMapOfLists(
        Map<String, ? extends List<String>> source
) {
    var copied = new HashMap<String, List<String>>();
    source.forEach((key, values) -> copied.put(key, List.copyOf(values)));
    return Map.copyOf(copied);
}
~~~

- `List.copyOf(values)` snapshots each value list.
- The intermediate `HashMap` is used only to build the new mappings.
- `Map.copyOf(copied)` creates an unmodifiable result Map.
- **Subsequent** changes via `source.put(...)` or `values.add(...)` do not alter the snapshot's structure.
- There is no guarantee on **Map iteration order** from `Map.copyOf`. If the result requires deterministic key order, use a separate ordered strategy (section 9).

Stream-based version if appropriate for the project:

~~~java
// Illustrative snippet inside a class, importing java.util.stream.Collectors.
static Map<String, List<String>> copyMapOfListsStream(
        Map<String, ? extends List<String>> source
) {
    return source.entrySet().stream()
            .collect(Collectors.toUnmodifiableMap(
                    Map.Entry::getKey,
                    entry -> List.copyOf(entry.getValue())
            ));
}
~~~

`Collectors.toUnmodifiableMap` has existed since Java 10. The source map already guarantees each key is unique, so the two-mapper overload fits here. It disallows null keys/values and also does not guarantee iteration order; `List.copyOf` in the value mapper rejects null inner lists or null elements.

If you need **all values** for each key, keep the lists as shown rather than using a merger that picks one value and loses information when aggregating from a stream with duplicate keys. If aggregating from individual records, define the grouping policy first and then snapshot the resulting lists.

## 6. Sets Containing Mutable Objects and Objects Used as Keys

A `Set.copyOf` from Java 10 creates an unmodifiable set, yet only protects the element-set structure. If an element is a mutable object, it can still be modified.

~~~java
// Illustrative class, can be placed inside the class containing main.
static final class MutableProduct {
    String code;

    MutableProduct(String code) {
        this.code = code;
    }
}
~~~

~~~java
// Inside a method.
var item = new MutableProduct("A");
var source = new HashSet<MutableProduct>();
source.add(item);
var copy = Set.copyOf(source);

item.code = "B"; // The object is still mutable.
~~~

In this example, `MutableProduct` **does not override `equals/hashCode`**, so changing `code` does not alter the default identity-based equality. However, if a real class uses `code` to compute `equals/hashCode`, modifying that field while the object is already inside a `HashSet`/`Map` can make `contains`/`get` lookups behave unexpectedly.

**Recommendation:** Set elements and Map keys should have stable equality/hash codes throughout their lifetime as keys/elements. For snapshots needing immutable data, consider converting them into **immutable value objects** instead of only snapshotting the outer Set/Map.

Another note: `Set.copyOf` **does not guarantee iteration order**, even if the input is a `LinkedHashSet` or `TreeSet`. It also applies deduplication rules by `equals`. Therefore, “deep copying” here must be kept distinct from **ordering** and **duplicate-element policies**.

## 7. If Inner Objects Are Mutable: State Must Be Copied Down to That Level

Suppose the element type is not `String` but a class with setters:

~~~java
// Class member snippet.
static final class MutableItem {
    private String label;

    MutableItem(String label) {
        this.label = label;
    }

    void rename(String newLabel) {
        this.label = newLabel;
    }

    String label() {
        return label;
    }
}
~~~

Writing:

~~~java
var snapshot = source.stream()
        .map(List::copyOf)
        .toList();
~~~

with `source` of type `List<List<MutableItem>>` **still only snapshots two collection levels**, creating no new copy of each `MutableItem`. If original code still holds a reference to `MutableItem` and calls `rename`, the label read from `snapshot` will change.

### Converting to Immutable Value Objects

With Java 17, you can use a simple `record`:

~~~java
// Illustrative record at class/file level; do not place the raw declaration inside main.
record ItemView(String label) {}
~~~

`String` is immutable, so `ItemView` above holds no reference to other mutable state (assuming no external mechanism alters contents). We can snapshot the element state too:

~~~java
// Inside a method, assuming source has type List<List<MutableItem>>.
List<List<ItemView>> snapshot = source.stream()
        .map(group -> group.stream()
                .map(item -> new ItemView(item.label()))
                .toList())
        .toList();
~~~

Layers protected:

1. **Element object:** `new ItemView(item.label())` captures the current `label` value in a new object.
2. **Inner list:** `group.stream()...toList()` creates an unmodifiable list holding the new `ItemView` instances.
3. **Outer list:** `source.stream()...toList()` creates an unmodifiable outer list.

~~~java
// Assuming item is the original MutableItem.
item.rename("After snapshot");

// Every created ItemView still stores the old label.
~~~

For complex object graphs with circular references, shared objects, mutable subfields, or non-copyable resources, “deep copy” requires **custom design**: deciding whether to preserve or break aliases, handling cycles, external resources, performance, and synchronization conditions. No `List.copyOf` method does that automatically.

### Records Are Not Automatically Deeply Immutable

~~~java
// Illustrative record that has NOT yet implemented defensive copying.
record UnsafeRows(List<String> values) {}
~~~

The `values` field in the record is `final`, yet the `List` object stored in it can still be a mutable `ArrayList`. Anyone holding a reference to the input list can call `add`; the `values()` accessor also returns that list reference. `record` does not automatically create copies and does not make mutable elements immutable.

When using a record as a read DTO/state, clarify the defensive strategy in its constructor and (when needed) accessor.

## 8. Defensive Copying Right at the Class or Record Boundary

When a class accepts nested data and needs to protect invariants, **snapshot mutable layers right inside the constructor** rather than doing it only at call sites.

### Record Copying a Two-Level List

~~~java
// Illustrative record at class/file level, runnable on Java 17+.
record Catalog(List<List<String>> groups) {
    Catalog {
        groups = groups.stream()
                .map(List::copyOf)
                .toList();
    }
}
~~~

In a record's **compact canonical constructor**, the `groups` parameter can be reassigned to the snapshot; Java uses the final parameter value to initialize the component field. Because both list levels are now unmodifiable and `String` is immutable, the `groups()` accessor can return that structure without leaking mutable lists.

~~~java
// Inside a method, Java 17+.
var row = new ArrayList<>(List.of("A"));
var input = new ArrayList<List<String>>();
input.add(row);

var catalog = new Catalog(input);

row.add("B");
input.clear();

System.out.println(catalog.groups()); // [[A]]
~~~

**Why is copying only in the constructor enough in this example?** Because every state-storing layer has been made unmodifiable, and the final elements are immutable `String`s. If the record held `byte[]` or `List<MutableItem>`, snapshotting only the list would not make elements immutable; deeper state capture and possibly accessor protection would be needed.

### Constructor and Accessor When Elements Remain Mutable

If a record component is a `byte[]` array, that array remains mutable even though the field is `final`. One defensive approach is to **clone both on receipt and on return**:

~~~java
// Illustrative record at class level, Java 17+.
record BinaryPayload(byte[] bytes) {
    BinaryPayload {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

- The constructor clones the input array, so subsequent caller edits to the original array do not alter the payload.
- The accessor clones on return, so callers cannot mutate the internal array through the array they receive.
- If the array holds mutable objects (not primitive `byte`), `clone()` only copies **the outer array**, so inner objects still need handling if deep immutability is desired.

This is a clear example of why **every layer** must be evaluated rather than assuming “it's a record, so it's safe by default.”

## 9. Complete Java 17+ Program and Exact Stdout

The program demonstrates four cases: live view, shallow copy, two-level List snapshot, Map with List values snapshot, and deep snapshot down to element objects. It also verifies record defensive copying and resistance to mutation at both levels.

Save the file **`NestedReadOnlyDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class NestedReadOnlyDemo {

    static final class MutableItem {
        private String label;

        MutableItem(String label) {
            this.label = label;
        }

        void rename(String newLabel) {
            this.label = newLabel;
        }

        String label() {
            return label;
        }
    }

    record ItemView(String label) {}

    record Catalog(List<List<String>> groups) {
        Catalog {
            groups = groups.stream()
                    .map(List::copyOf)
                    .toList();
        }
    }

    static List<List<String>> copyTwoLevels(
            List<? extends List<String>> source
    ) {
        return source.stream()
                .map(List::copyOf)
                .toList();
    }

    static Map<String, List<String>> copyMapOfLists(
            Map<String, ? extends List<String>> source
    ) {
        var copied = new HashMap<String, List<String>>();
        source.forEach((key, values) ->
                copied.put(key, List.copyOf(values)));
        return Map.copyOf(copied);
    }

    public static void main(String[] args) {
        var row = new ArrayList<>(List.of("A", "B"));
        var source = new ArrayList<List<String>>();
        source.add(row);

        var liveView = Collections.unmodifiableList(source);
        var outerOnly = List.copyOf(source);
        var twoLevels = copyTwoLevels(source);

        row.add("C");
        source.add(new ArrayList<>(List.of("Z")));

        System.out.println("source=" + source);
        System.out.println("liveView=" + liveView);
        System.out.println("outerOnly=" + outerOnly);
        System.out.println("twoLevels=" + twoLevels);
        System.out.println("outerSameInner=" + (outerOnly.get(0) == row));
        System.out.println("twoLevelsSameInner=" + (twoLevels.get(0) == row));

        var names = new ArrayList<>(List.of("Mai"));
        var grouped = new LinkedHashMap<String, List<String>>();
        grouped.put("team", names);

        var mapOuterOnly = Map.copyOf(grouped);
        var mapTwoLevels = copyMapOfLists(grouped);

        names.add("Lan");
        grouped.put("new", List.of("X"));

        System.out.println("mapOuterValue=" + mapOuterOnly.get("team"));
        System.out.println("mapTwoLevelsValue=" + mapTwoLevels.get("team"));
        System.out.println("mapTwoLevelsHasNew=" + mapTwoLevels.containsKey("new"));

        var item = new MutableItem("old");
        var group = new ArrayList<MutableItem>();
        group.add(item);
        var mutableGroups = new ArrayList<List<MutableItem>>();
        mutableGroups.add(group);

        var copiedContainers = mutableGroups.stream()
                .map(List::copyOf)
                .toList();

        var valueSnapshot = mutableGroups.stream()
                .map(g -> g.stream()
                        .map(e -> new ItemView(e.label()))
                        .toList())
                .toList();

        item.rename("new");

        System.out.println("copiedMutable=" +
                copiedContainers.get(0).get(0).label());
        System.out.println("valueSnapshot=" +
                valueSnapshot.get(0).get(0).label());

        var recordInner = new ArrayList<>(List.of("v1"));
        var recordInput = new ArrayList<List<String>>();
        recordInput.add(recordInner);

        var catalog = new Catalog(recordInput);
        recordInner.add("v2");
        recordInput.clear();

        System.out.println("catalog=" + catalog.groups());

        try {
            twoLevels.get(0).add("D");
        } catch (UnsupportedOperationException expected) {
            System.out.println("innerMutationBlocked=true");
        }

        try {
            twoLevels.add(List.of("D"));
        } catch (UnsupportedOperationException expected) {
            System.out.println("outerMutationBlocked=true");
        }

        var containsNullGroup = new ArrayList<List<String>>();
        containsNullGroup.add(null);

        try {
            copyTwoLevels(containsNullGroup);
        } catch (NullPointerException expected) {
            System.out.println("nullGroupRejected=true");
        }
    }
}
~~~

Compile and run with a JDK supporting Java 17:

~~~bash
javac --release 17 NestedReadOnlyDemo.java
java NestedReadOnlyDemo
~~~

**Exact stdout** (independent of HashMap iteration order):

~~~text
source=[[A, B, C], [Z]]
liveView=[[A, B, C], [Z]]
outerOnly=[[A, B, C]]
twoLevels=[[A, B]]
outerSameInner=true
twoLevelsSameInner=false
mapOuterValue=[Mai, Lan]
mapTwoLevelsValue=[Mai]
mapTwoLevelsHasNew=false
copiedMutable=new
valueSnapshot=old
catalog=[[v1]]
innerMutationBlocked=true
outerMutationBlocked=true
nullGroupRejected=true
~~~

### Explanation of Results

1. `liveView` is a view over `source` itself: after adding inner list `[Z]`, the view sees the new row; editing `row` makes the view show `C`.
2. `outerOnly` is `List.copyOf(source)` created **before** source modifications, so it has only one row, yet that row is still the old `row` object and has become `[A,B,C]`.
3. `twoLevels` copies each inner list and then snapshots the outer list. It stays `[[A,B]]` and does not share the mutable inner list reference (`twoLevelsSameInner=false`).
4. `mapOuterOnly` is `Map.copyOf(grouped)`, so it holds the same `names` value list and sees `"Lan"`. `mapTwoLevels` copied the value with `List.copyOf`, so it remains `[Mai]`. Adding key `new` to the source is not reflected in the Map snapshot.
5. `copiedContainers` only copied the containers of `MutableItem`, so it sees the new label `new`. `valueSnapshot` created a new `ItemView` storing `"old"`, so it does not change upon `item.rename(...)`.
6. `Catalog` captures two levels in its compact constructor. Even though the inner list is edited and the outer input list is cleared afterward, `catalog.groups()` remains `[[v1]]`.
7. Both `add` calls on `twoLevels` and its inner list are rejected with `UnsupportedOperationException`.
8. `List.copyOf(null)` when the mapper encounters **a null inner list** causes snapshot creation to throw `NullPointerException`, which is caught to print `nullGroupRejected=true`.

The program does not create a universal deep copy for arbitrary object graphs; it only illustrates **copying deeply enough for a specific data type**. The value objects hold only `String`, so their state remains unchanged after snapshotting.

## 10. Nulls, Duplicates, Ordering, and Special Cases

### Nulls at Multiple Levels

`List.copyOf` rejects a `null` source and `null` elements. When used with `List<List<String>>`:

- If **the outer list is null**, `source.stream()` itself causes `NullPointerException`.
- If **an inner list is null**, `map(List::copyOf)` causes `NullPointerException` when calling `List.copyOf(null)`.
- If **an element inside an inner list is null**, `List.copyOf(innerList)` causes `NullPointerException`.
- `Map.copyOf` also rejects a null source Map, null keys, and null values.

~~~java
// Snippet illustrating runtime error; do not place inline in a running program.
var inner = new ArrayList<String>();
inner.add("A");
inner.add(null);

var source = new ArrayList<List<String>>();
source.add(inner);

// Throws NullPointerException because an inner list contains null:
var snapshot = source.stream().map(List::copyOf).toList();
~~~

If null carries business meaning that must be preserved, a different snapshot design is required. For instance, `Collections.unmodifiableList(new ArrayList<>(source))` allows keeping nulls in the source when `ArrayList` supports them, yet only creates a **single-level structural snapshot**; each layer must be copied accordingly and shallow-copy limits understood.

Do not silently strip out nulls during snapshotting if callers expect to retain an “unknown/not entered” state. First choose the null policy, then choose the API.

### Duplicates

`List.copyOf` preserves all duplicate elements and iterator order. If a nested list has the same inner list appearing twice, layer-by-layer copying still creates **two positions** without removing duplicates. However, it may create two separate unmodifiable inner lists that are equal via `equals`. If the program must preserve **aliasing relationships** (“two positions must point to the exact same object”) in a deep copy, a memoization table of already-copied objects is needed; a simple `map(List::copyOf)` does not promise preserving such an identity graph.

`Set.copyOf`, on the other hand, removes duplicates under the Set contract and does not guarantee iterator order. Only use `Set` when the data semantics represent membership, not order or multiplicity.

### Ordering

`List.copyOf` preserves the iteration order of the source collection when creating the list. For outer and inner lists, the layer-by-layer copy above preserves row/column order if both sources have reliable ordering. However, `Map.copyOf` and `Set.copyOf` do not guarantee preserving insertion order of `LinkedHashMap`/`LinkedHashSet`.

If fixed-order JSON/CSV export is required, use ordered lists, a Map backed by a copied `LinkedHashMap` wrapped in an unmodifiable view, or sort with a comparator before exporting; do not rely on `toString()` of copied Maps/Sets.

### Identity and Whether New Allocation Actually Occurs

`List.copyOf`/`Map.copyOf` may reuse a source that is already suitably unmodifiable; do not base business conditions on `source != snapshot` or `source == snapshot`. These collection factories have value-based contracts. In the example with a **mutable `ArrayList` source**, `List.copyOf(row)` creates structurally independent contents, yet there is no reason to check the internal class of the copied list.

### Data Shared Across Multiple Branches and Reference Cycles

In complex object graphs, reference cycles can cause naive recursive copy algorithms to loop infinitely. If an object is referenced from multiple branches, creating separate copies per branch can unintentionally break an intended “shared object” relationship. An intentional deep copy must define scope, handle cycles/aliases, track already-copied objects if needed, and especially avoid mechanically copying resources such as sockets or file handles.

**Do not** treat Java serialization or `Cloneable` as “the standard deep-copy mechanism for every object.” Implementing `clone()` may still produce a shallow copy; serialization requires specific conditions/design and can introduce security and compatibility issues. When immutable objects are needed, constructing data as explicit value objects is usually easier to control.

## 11. Concurrency and Snapshot Consistency

An unmodifiable snapshot **does not automatically guarantee** that the entire source data was captured at **one atomic instant** if other threads are modifying the source during copying.

Risky example:

~~~java
// Do not use this unsynchronized pattern to snapshot a source structure
// being modified concurrently by another thread:
var snapshot = mutableRows.stream()
        .map(List::copyOf)
        .toList();
~~~

If modifications happen between copying rows, some rows may reflect the new state while others show the old state; streams/iterators may even throw errors depending on the implementation. Unmodifiability of the result **after creation** does not fix inconsistency **during creation**.

Solutions depending on application model:

- Ensure the source is not modified while creating the snapshot, using locks/synchronization respected by both writers and readers.
- Use versioned immutable data (`immutable state`) and swap the entire reference to the new version, so readers observe a stable version.
- For large data pipelines, define transaction/snapshot boundaries and consistency before picking data structures.
- If mutable elements are shared and continue to be mutated, **element state** must be copied under an appropriate consistency mechanism, not merely locking the outer collection.

Do not assume that `Collections.synchronizedList` on one level automatically solves mutations on inner lists. Synchronization must cover all relevant state.

## 12. Common Mistakes and Fixes

| Mistake/Assumption | Why Is It a Problem? | How to Address |
| --- | --- | --- |
| `List.copyOf(listOfLists)` is a deep copy | Only the outer list is unmodifiable; inner lists still share references | Copy each inner list: `stream().map(List::copyOf).toList()` |
| `Collections.unmodifiableList(list)` creates a snapshot | It is a live view over the backing list | Create a new container before wrapping, or use `List.copyOf` |
| `Map.copyOf(mapOfLists)` makes value lists unmodifiable | Values are objects; copying the Map does not copy values | `List.copyOf` each value before `Map.copyOf` |
| A `record` is deeply immutable even if it holds `ArrayList` or `byte[]` | Final fields do not make referenced objects immutable | Defensive copy in constructor; protect accessor if mutable objects remain |
| `source.stream().map(List::copyOf).toList()` handles `MutableItem` | Only copies lists, does not copy `Item` objects | Copy/transform each item into an immutable value object |
| Copying a `Set` preserves insertion order | `Set.copyOf` does not guarantee order | Keep an ordered list or build a snapshot based on a suitable LinkedHashSet/TreeSet |
| `snapshot.get(0).add(...)` still works after copying | Works if inner list wasn't copied; rejected if it was copied | Test both outer mutators and inner mutators |
| A copy must have a different identity from the source | Factory may reuse an unmodifiable source | Rely on content contract, not identity |
| Nulls in inner lists are preserved automatically | `List.copyOf` rejects null on every call | Define an explicit null policy and pick a matching copy strategy |
| Unmodifiable snapshots are automatically thread-safe | Capturing may race with writer threads | Design consistent synchronization/snapshotting |
| Deep copy is always the best choice | Carries CPU/memory cost and can break useful aliases/cycles | Copy deeply enough for requirements and ownership boundaries |
| Use `==` to check whether two lists have the same data | Identity differs from value equality | Use `equals` to compare contents; manage aliases separately when needed |

## 13. Design Checklist and Exercises

### Checklist Before Publishing Read-Only Data

1. **Map out the nested structure:** is it `List<List<String>>`, `Map<K,List<V>>`, `List<MutableItem>`, an array in a record, or an object graph with cycles?
2. **Mark every mutable layer:** outer list, inner lists, map values, elements, and references to them held elsewhere.
3. **Define the required contract:** only block modification through the API, structural snapshot isolation, or value immutability too?
4. **Copy at the right layers:** `List.copyOf`/`Map.copyOf` for containers; iterate nested collections to copy further; create new value objects if mutable elements need frozen state.
5. **Do not lose data semantics:** consider `null`, duplicates, iteration order, comparators, and alias relationships per actual needs.
6. **Place defensive copies at boundaries:** constructors, factories, or data-returning methods should protect invariants; avoid pushing defensive obligations onto every caller.
7. **Test mutation paths from both sides:** mutate outer source, inner lists, and element objects; also test mutators on outer and inner snapshots.
8. **Be careful with concurrency:** choose a consistent capture point. One copy call is not a transaction.
9. **Consider performance:** for deep/large data, quantify how much copying is actually needed; already-immutable data can be shared safely within the contract.
10. **Check target JDK:** `List.copyOf`/`Map.copyOf` are from Java 10; records and `Stream.toList()` used in the program are from Java 16, so the example requires Java 17+.

### Self-Assessment Questions

**Question 1.** Does `var nested = List.copyOf(listOfMutableLists);` prevent `nested.get(0).add("A")`?

**Answer:** Not necessarily, because the inner list may still be a mutable list retained from the source. `List.copyOf` only makes the outer list unmodifiable.

**Question 2.** Once both list levels are copied via `source.stream().map(List::copyOf).toList()`, can `snapshot.get(0).add(...)` mutate it?

**Answer:** No. `List.copyOf` on each inner list rejects mutators, and `Stream.toList()` on the outer list also returns an unmodifiable list.

**Question 3.** Does copying two levels of `List<List<MutableItem>>` make `MutableItem` objects immutable?

**Answer:** Not yet. Both list levels are unmodifiable, yet element objects can still be mutated through another reference.

**Question 4.** Does `Map.copyOf(mapOfLists)` keep value-list contents unchanged when someone calls `listValue.add(...)`?

**Answer:** No. The copied Map keeps values referencing the same list objects, so changes to those lists' contents remain visible.

**Question 5.** For `record Catalog(List<List<String>> groups)`, is simply defining the record without copying safe?

**Answer:** Not if inputs contain mutable outer/inner lists. Both levels must be captured in the constructor, or an immutable sharing model with a clear contract must be used.

**Question 6.** Why does `byte[]` inside a record require handling in both the constructor and the accessor?

**Answer:** Arrays are mutable; if only the input is cloned while the accessor returns the internal array, callers can still mutate that array. Cloning on receipt and on return reduces state leaks.

**Question 7.** If a nested source is updated from multiple threads, does `map(List::copyOf)` automatically produce a consistent concurrent snapshot?

**Answer:** No. A synchronization mechanism or versioned immutable data model is needed to obtain a consistent snapshot.

**Question 8.** Should you deep-copy an entire object graph regardless of requirements?

**Answer:** No. Deep copying has cost and can alter alias identity/cycles; identify the mutable data boundaries requiring isolation, then choose an appropriate copying strategy.

## 14. Current Official Documentation

- [Oracle Java SE 25 — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable list snapshot, input order, null, and limits with mutable elements.
- [Oracle Java SE 26 — `Map.copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): unmodifiable Map, entry independence from source mutations, yet mutable keys/values can change state.
- [Oracle Java SE 25 — `Collection`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): rules for unmodifiable collections and why unmodifiable does not mean immutable if elements are mutable.
- [Dev.java — Using Records to Model Immutable Data](https://dev.java/learn/using-record-to-model-immutable-data/): defensive copying in constructors/accessors when a record has mutable components.
- [Oracle Java SE 17 — `Stream.toList`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#toList()): collects stream into an unmodifiable list in encounter order; available since Java 16.
- [Oracle Java SE 17 — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): live view over the original list; distinguish from snapshots.
- [Oracle Java SE 17 — `Collectors.toUnmodifiableMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableMap(java.util.function.Function,java.util.function.Function)): collector creating an unmodifiable Map when transforming an entry stream.
- [Oracle Java SE 17 — `Set.copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): deduplicated membership and unguaranteed iteration order.

**Conclusion:** read-only collections **are not deep copies by default**. With `List<List<String>>`, capture **each `List`** if a two-level stable snapshot is needed; with `Map<K,List<V>>`, capture both the Map and the value lists; with mutable objects at deeper levels, create immutable states/value objects or corresponding defensive copies. Data protection must cover **all mutable references that could still be modified from outside**, not merely the outer container's `add` method.
