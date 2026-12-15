# Entry Snapshots and Value Mutation Limits in NavigableMap

## 1. Map.Entry Is Not Always a Map Update Handle

A `Map.Entry<K, V>` represents a key–value pair. When receiving an entry from a map, it is easy to assume calling `setValue` will change the value in the map. That **depends on the origin and contract of the entry**, not solely on the `Map.Entry` type.

With `NavigableMap`, mapping-lookup methods return a snapshot of a mapping at the time of the call:

- `lowerEntry`, `floorEntry`, `ceilingEntry`, `higherEntry`.
- `firstEntry`, `lastEntry`.
- `pollFirstEntry`, `pollLastEntry`.

These entries must not be used to modify the backing mapping via `setValue`. On `TreeMap`, that call throws `UnsupportedOperationException`. This is the current API contract, not a legacy Java limitation. See [NavigableMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

Three questions must be separated:

1. Is the entry still backed by the map?
2. Can the value reference be replaced through the entry?
3. Can the object referenced by the value mutate on its own?

These three answers do not necessarily match.

## 2. What Does a Mapping Snapshot Mean?

### 2.1. Capturing a Reference Pair at a Point in Time

Suppose the map contains:

```text
10 -> "alpha"
20 -> "beta"
```

We call `floorEntry(15)` and receive entry `10=alpha`. Then:

```java
// Illustrative snippet; names is NavigableMap<Integer, String>.
names.put(10, "alpha-new");
```

Observed result:

```text
Held entry:      10=alpha
Current mapping: 10=alpha-new
```

The held entry is not a view that automatically updates after `put`. It continues to hold the key and value reference captured when the result was returned.

With V being an immutable `String`, this is very easy to see. However, the word "snapshot" does not automatically imply every object was deep-copied; that aspect will be analyzed separately.

### 2.2. A Snapshot Does Not Keep the Mapping Alive

If the map deletes key 10, the retrieved entry can still represent `10=alpha`. It is observed data, not proof that key 10 is still in the map.

Entries from `pollFirstEntry` or `pollLastEntry` illustrate this even more clearly: the method returns the selected mapping **and removes that mapping from the map**. The entry still exists in the caller's variable, while the mapping has been removed from the structure.

You cannot call `setValue` on a polled entry to "put it back". To re-insert it, you must perform an explicit map operation, and you must evaluate the current map state and business rules.

### 2.3. A Single Mapping Snapshot Is Not a Snapshot of the Whole Map

Fetching two entries in two separate calls does not automatically produce a consistent dataset from the same instant if the map can change between calls.

A snapshot also does not reserve the key, lock the value, or grant update rights to the recipient. It simply describes the result of that single observation under the implementation's contract.

## 3. Why Does setValue Exist Yet Still Cannot Be Called?

`setValue(V)` is an **optional** operation on the `Map.Entry` interface. The presence of a method on a type does not mean every object of that type supports mutation.

```java
// Illustrative snippet with an entry from TreeMap.floorEntry.
Map.Entry<Integer, String> saved = names.floorEntry(15);
if (saved != null) {
    saved.setValue("changed"); // UnsupportedOperationException.
}
```

Do not catch this exception and treat that as a normal update workflow. Choose the appropriate API from the start.

Distinguish common cases:

| Entry source | Link to map | setValue capability |
| --- | --- | --- |
| Navigation entry of `TreeMap` | Snapshot detached from current mapping | Not supported |
| Entry from `TreeMap.entrySet()` iterator during valid iteration | Backed within the iterator contract | Supports changing value in map |
| `new AbstractMap.SimpleEntry<>(source)` | Standalone object, unlinked from source map | Value can be changed on the standalone copy |
| `new AbstractMap.SimpleImmutableEntry<>(source)` | Standalone object, unlinked from source map | Not supported |
| Entry from another map or wrapper | Must check specific contract | Do not guess from type name |

`Map.Entry` has no `setKey`. Changing a key is a different operation on the map, usually requiring appropriate removal/insertion while preserving ordering rules; it is not done via a setter on an entry.

## 4. Updating Through the Map: Choosing the Exact Semantics

### 4.1. put: Create or Replace the Mapping at a Key

After selecting an entry:

```java
// Illustrative snippet, run under controlled access to names.
Map.Entry<Integer, String> selected = names.floorEntry(15);
if (selected != null) {
    names.put(selected.getKey(), "replacement");
}
```

The modification occurs on the map, not through the entry. If the key was removed before the `put`, `put` can recreate the mapping. That may be right or wrong depending on requirements.

If you want to "modify only if the key is still present", `replace(key, newValue)` expresses that requirement closer than `put`. The return value of this `replace` form can be null, so you must consider null-value policy if interpreting the return value.

### 4.2. replace with expectedValue: Do Not Overwrite If the Value Already Changed

If you only want to replace when the current mapping still has a value equal to the observed value:

```java
// Illustrative snippet in a single-threaded or suitably synchronized context.
Map.Entry<Integer, String> selected = names.floorEntry(15);
if (selected != null) {
    boolean changed = names.replace(
            selected.getKey(), selected.getValue(), "replacement");
    System.out.println(changed);
}
```

The three-argument form returns a boolean. It compares values using the `Map`'s equality semantics rather than requiring the two references to be the same object.

In the program below, the old entry stores `alpha` while the mapping has become `via-iterator`, so conditional replacement with the old value returns false.

Limits to understand:

- It checks the value at the **selected key**; it does not check whether that key is still the right result for `floorEntry(15)` if a new key was inserted.
- A current value equal to `expectedValue` does not prove there were no intermediate changes.
- On `TreeMap`, do not assume `replace` or a select-then-replace sequence is safe against concurrent modification by multiple threads. Access must be controlled per the concrete structure's contract.

A snapshot tells you what was seen; it is not a version number or a complete optimistic locking mechanism.

### 4.3. Replacing via entrySet Iterator Within Valid Scope

With `TreeMap`, values can be replaced while iterating over the entry set:

```java
// Illustrative snippet.
for (Map.Entry<Integer, String> entry : names.entrySet()) {
    if (entry.getKey() == 10) {
        entry.setValue("via-iterator");
    }
}
```

This is an entry from a different source than `floorEntry`. Replacing the value via `setValue` is supported by `TreeMap`; the loop itself does not add or remove keys.

Do not retain an entry from an iterator and rely on it remaining backed after the loop ends or after other map modifications. The `Map.Entry` contract limits the backing relationship to the duration of valid iteration. Entries obtained via streams, `toArray`, or bulk copying of the entry set must also not be assumed to retain the same backing behavior. See [Map.Entry API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.Entry.html).

If you need to pass data to another layer or keep it long-term, create an independent pair with a clear contract.

## 5. A Modifiable Copy Does Not Mean Modifiable Source Map

Create an independent pair:

```java
// Illustrative snippet.
Map.Entry<Integer, String> copy =
        new AbstractMap.SimpleEntry<>(saved);
copy.setValue("copy-only");
```

Then:

```text
copy has value "copy-only".
saved does not have its value reference changed.
source map does not have its mapping changed.
```

`SimpleEntry` is a standalone pair with a modifiable value and no link to the source map. The copy constructor taking an entry does not turn it into a map handle. This contract is documented in the [SimpleEntry API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/AbstractMap.SimpleEntry.html).

If the need is to compose intermediate data and later decide to save, a standalone copy can be useful. Saving into the map must still be an explicit operation checking necessary conditions at save time.

## 6. Shallow Snapshots and Internal Mutation of Values

### 6.1. Two Layers of References

With `NavigableMap<Integer, List<String>>`:

```text
map[1] ----+
          +--> ArrayList ["A"]
saved.V --+
```

The snapshot holds the same reference to the list. If you call:

```java
// Illustrative snippet with mutableValues having a mapping at key 1.
mutableValues.get(1).add("B");
```

Both the map and `saved` can observe `["A", "B"]`. We did not call `saved.setValue`, yet we mutated **the object that the value points to**.

If we replace the mapping with a new list:

```java
// Illustrative snippet.
mutableValues.put(1, new ArrayList<>(List.of("X")));
```

Now:

```text
map[1] -----> ArrayList ["X"]

saved.V ----> ArrayList ["A", "B"]
```

Mutating an object's contents and replacing the value reference in the map are two different things.

### 6.2. Producing Data with Appropriate Isolation

With a list containing immutable `String` elements, you can snapshot the list structure:

```java
// Illustrative snippet.
List<String> valueCopy = List.copyOf(savedListEntry.getValue());
Map.Entry<Integer, List<String>> copy =
        new AbstractMap.SimpleImmutableEntry<>(
                savedListEntry.getKey(), valueCopy);
```

Afterward, structural changes to the original list do not change `valueCopy`. However, if elements inside the list are mutable objects, `List.copyOf` still only copies references to them. It does not deep-copy the entire object graph.

`List.copyOf` also rejects a null source or null elements. The snapshotting strategy must fit the data domain rather than being applied mechanically.

If keys are also mutable, a snapshot can share the key object itself. Trying to mutate the key object through `getKey()` is not a valid way to change a key in the map; it can also break the tree's ordering assumptions. Use immutable keys.

### 6.3. An Unmodifiable Reference Pair Differs from Deep Immutability

`SimpleImmutableEntry` does not support changing the value via `setValue` and is unlinked from the map, yet the key/value objects inside may still be mutable. The class name is not a promise of deep copying or freezing all data. See [SimpleImmutableEntry API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/AbstractMap.SimpleImmutableEntry.html).

To pass a reliable result across layers, design explicit, immutable value types when appropriate, rather than merely wrapping a mutable value in an unmodifiable entry.

## 7. Nulls and Entry-Creation Factories

A null entry and a null value are two different situations:

- `floorEntry` can return null if no key satisfies the condition.
- `TreeMap` can contain a mapping with a null value and still return a non-null entry.

Always check the entry before calling `getKey` or `getValue`.

When creating an independent pair:

- `Map.entry(key, value)` rejects null keys and null values.
- `Map.Entry.copyOf(entry)` creates an entry detached from the map and also rejects null components.
- `AbstractMap.SimpleImmutableEntry` can be used to hold a pair with null components under an appropriate data policy.

Do not switch to another factory just for a shorter name while overlooking null policy. None of these options perform a deep copy of key/value objects either.

## 8. Complete Program

Save as **EntrySnapshotDemo.java**. The program runs on Java 17 or later. It intentionally contrasts navigation snapshots, iterator entries, standalone copies, conditional replacement, poll, and mutable values.

```java
import java.util.AbstractMap;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public class EntrySnapshotDemo {
    public static void main(String[] args) {
        NavigableMap<Integer, String> names = new TreeMap<>();
        names.put(10, "alpha");
        names.put(20, "beta");

        Map.Entry<Integer, String> saved = names.floorEntry(15);
        System.out.println("Saved: " + saved);
        names.put(10, "alpha-new");
        System.out.println("Saved after put: " + saved);
        System.out.println("Current: " + names.get(10));
        try {
            saved.setValue("via-snapshot");
        } catch (UnsupportedOperationException ex) {
            System.out.println("Snapshot setValue rejected");
        }

        for (Map.Entry<Integer, String> entry : names.entrySet()) {
            if (entry.getKey() == 10) entry.setValue("via-iterator");
        }
        System.out.println("After iterator setValue: " + names);

        Map.Entry<Integer, String> independent =
                new AbstractMap.SimpleEntry<>(saved);
        independent.setValue("copy-only");
        System.out.println("Mutable copy: " + independent);
        System.out.println("Map after copy change: " + names.get(10));

        boolean staleReplace =
                names.replace(saved.getKey(), saved.getValue(), "attempt");
        System.out.println("Replace with stale value: " + staleReplace);
        Map.Entry<Integer, String> current = names.floorEntry(15);
        boolean freshReplace =
                names.replace(current.getKey(), current.getValue(), "confirmed");
        System.out.println("Replace with current value: " + freshReplace);
        System.out.println("Map after replace: " + names);

        Map.Entry<Integer, String> removed = names.pollFirstEntry();
        System.out.println("Polled snapshot: " + removed);
        System.out.println("Key still exists: " +
                names.containsKey(removed.getKey()));

        NavigableMap<Integer, List<String>> mutableValues = new TreeMap<>();
        mutableValues.put(1, new ArrayList<>(List.of("A")));
        Map.Entry<Integer, List<String>> shallow =
                mutableValues.firstEntry();
        mutableValues.get(1).add("B");
        System.out.println("Shared value after add: " + shallow.getValue());
        mutableValues.put(1, new ArrayList<>(List.of("X")));
        System.out.println("Saved after replacing list: " + shallow.getValue());
        System.out.println("Current list: " + mutableValues.get(1));

        List<String> copiedValue = List.copyOf(shallow.getValue());
        Map.Entry<Integer, List<String>> isolated =
                new AbstractMap.SimpleImmutableEntry<>(
                        shallow.getKey(), copiedValue);
        shallow.getValue().add("C");
        System.out.println("Original shared list: " + shallow.getValue());
        System.out.println("Copied value: " + isolated.getValue());

        NavigableMap<Integer, String> nullable = new TreeMap<>();
        nullable.put(5, null);
        Map.Entry<Integer, String> withNull = nullable.firstEntry();
        Map.Entry<Integer, String> nullSafeCopy =
                new AbstractMap.SimpleImmutableEntry<>(withNull);
        System.out.println("Null value snapshot: " + nullSafeCopy);
        try {
            Map.entry(withNull.getKey(), withNull.getValue());
        } catch (NullPointerException ex) {
            System.out.println("Map.entry rejects null");
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 EntrySnapshotDemo.java
java EntrySnapshotDemo
```

Expected output:

```text
Saved: 10=alpha
Saved after put: 10=alpha
Current: alpha-new
Snapshot setValue rejected
After iterator setValue: {10=via-iterator, 20=beta}
Mutable copy: 10=copy-only
Map after copy change: via-iterator
Replace with stale value: false
Replace with current value: true
Map after replace: {10=confirmed, 20=beta}
Polled snapshot: 10=confirmed
Key still exists: false
Shared value after add: [A, B]
Saved after replacing list: [A, B]
Current list: [X]
Original shared list: [A, B, C]
Copied value: [A, B]
Null value snapshot: 5=null
Map.entry rejects null
```

The `Saved after put` line proves the entry does not update automatically when the mapping is replaced. The `After iterator setValue` line proves entry origin determines mutability. The two list lines prove the limits of a shallow snapshot.

## 9. How to Choose When Designing Methods That Return Results

| Need | Choice and limit |
| --- | --- |
| Read a selected mapping | Keep the navigation entry; understand it may differ from the current map later |
| Modify the current mapping at a key | Use the map API, choosing `put`/`replace` as required |
| Modify values while iterating a `TreeMap` | Use a valid `entrySet` iterator and supported `setValue` |
| Hold an intermediate pair with a modifiable value | `SimpleEntry`, unlinked from source map |
| Hold a pair whose value reference cannot be changed | `SimpleImmutableEntry` or a factory matching null policy |
| Snapshot data for independent use | Copy or use immutable types for all contents needing isolation |
| Update only if the observed state is still valid | Check business condition/version and use appropriate synchronization |

If an API only wants to publish "selected key and display information", it can return a dedicated record instead of making callers guess the `Map.Entry` contract. However, a record holding a mutable value still requires a copying or ownership policy; changing the wrapper class does not solve data sharing by itself.

## 10. Common Mistakes and Exercises

| Mistake | Consequence |
| --- | --- |
| Seeing `setValue` on the interface and calling it on any entry | `UnsupportedOperationException` |
| Treating a snapshot as a view updating with `put` | Reading stale data while thinking it is current |
| Editing a `SimpleEntry` copy and expecting the map to change | Only the copy changes |
| Treating unsupported `setValue` as an immutable value | The mutable object inside can still be mutated |
| Copying a list without considering inner elements | Mutable elements remain unisolated |
| Keeping an iterator entry as a long-lived update handle | Exceeds the backing contract |
| Updating with `put` after a key was removed | Can unintentionally recreate the mapping |
| Using a snapshot as proof of no concurrent changes | No automatic versioning or ownership |
| Switching entry factories while forgetting nulls | Fails on valid data in domains permitting nulls |

Self-check exercises:

1. Create map `{5=A, 10=B}`, retrieve `floorEntry(7)`, then replace the mapping at key 5 with C. The old entry must still represent A, while a new query represents C.
2. Try `setValue` on a navigation entry and on an entry obtained inside a `TreeMap` `entrySet` loop. Explain why the two results differ despite sharing the `Map.Entry` type.
3. Create a `SimpleEntry` from an old entry and change its value to D. Prove that the map is not modified.
4. With a value that is an `ArrayList` containing `"A"`, add `"B"` via the reference retrieved from the map, then replace the map entry with list `["X"]`. Predict what the snapshot sees after each step.
5. Use the three-argument `replace` with a stale value. It must return false when the current mapping holds a different value, under the example's single-threaded access.
6. Create a mapping with a null value and capture it using `SimpleImmutableEntry`. Try `Map.entry` on the same pair and explain their differing null policies.

When working with an entry, identify its origin, its degree of backing by the map, and the mutability of each referenced object. A snapshot of a mapping has exact meaning only when those three aspects are clearly understood.
