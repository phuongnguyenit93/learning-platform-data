# Entry Snapshots from Two-Ended Operations and Value Updating Capabilities

In Java 21, `SequencedMap` provides `firstEntry()`, `lastEntry()`, `pollFirstEntry()`, and `pollLastEntry()` to read or retrieve mappings at both ends of the encounter order. An important point is that all four methods return a `Map.Entry` snapshot taken at the time of the call. This snapshot is not a connected entry for updating the map via `setValue()`.

To update a mapping's value, use the map's update methods such as `put()`, `replace()`, `compute()`, or `merge()`. There is another case: entries obtained while iterating over `entrySet()` or `sequencedEntrySet()` can update the map via `setValue()` if the implementation supports it, though you should not rely on that connection after the loop finishes.

## 1. SequencedMap and Operations at Both Ends

`SequencedMap<K,V>` is a `Map<K,V>` with a well-defined encounter order. This order applies to mappings (key-value pairs), enabling access to the first/last mapping, inserting mappings at both ends, and iterating in reverse order.

For example, given a map with order:

~~~text
first                                  last
  |                                      |
  v                                      v
[("A", 10), ("B", 20), ("C", 30), ("D", 40)]
~~~

Java 21 provides the following primary methods:

| Method | Behavior | Is the map modified? |
|---|---|---|
| `firstEntry()` | Returns the first mapping | No |
| `lastEntry()` | Returns the last mapping | No |
| `pollFirstEntry()` | Removes and returns the first mapping | Yes |
| `pollLastEntry()` | Removes and returns the last mapping | Yes |
| `putFirst(key, value)` | Inserts or updates the mapping and places it at the beginning | Yes |
| `putLast(key, value)` | Inserts or updates the mapping and places it at the end | Yes |

The four read/poll entry methods return `null` if the map is empty. The two `poll*` methods are optional operations: implementations that do not support removal may throw `UnsupportedOperationException`.

## 2. What Is an Entry Snapshot?

A snapshot is a `Map.Entry` object representing the key and value of a mapping at the moment the method is called. It retains that key-value pair for the caller to read, even if the map later changes or the mapping is removed.

`firstEntry()`, `lastEntry()`, `pollFirstEntry()`, and `pollLastEntry()` all return snapshots. A snapshot does not support updating the mapping in the map through `setValue()`.

Example with `LinkedHashMap`:

~~~java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();

scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);

Map.Entry<String, Integer> first = scores.firstEntry();

System.out.println(first.getKey());   // An
System.out.println(first.getValue()); // 8
~~~

`first` is a snapshot of the mapping `An -> 8`. If the map is updated afterward:

~~~java
scores.put("An", 10);

System.out.println(scores.get("An")); // 10
System.out.println(first.getValue()); // 8
~~~

The snapshot still holds the value recorded when `firstEntry()` was called. It does not automatically become a new entry for the `An -> 10` mapping.

Calling `setValue()` on a snapshot is not a way to update the map:

~~~java
Map.Entry<String, Integer> first = scores.firstEntry();

// Updating the scores mapping is not supported:
first.setValue(11); // Throws UnsupportedOperationException
~~~

The Java 21 contract specifies that snapshots do not support mutating the map via `setValue()`. You should not rely on a specific implementation hoping this operation will update the map.

## 3. Distinguishing first/last from pollFirst/pollLast

The two groups of methods share the fact that both return snapshots, but differ in their effect on the map:

- `firstEntry()` and `lastEntry()` only read the mapping at the beginning or end.
- `pollFirstEntry()` and `pollLastEntry()` remove the corresponding mapping from the map and return a snapshot of the removed mapping.

Example:

~~~java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();

scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);

Map.Entry<String, Integer> removed = scores.pollFirstEntry();

System.out.println(removed);       // An=8
System.out.println(scores);        // {Bình=9, Chi=7}
System.out.println(removed.getValue()); // 8
~~~

After `pollFirstEntry()` returns, the mapping `An -> 8` has been removed from the map. The snapshot can still be used to read the extracted key and value. Calling `removed.setValue(...)` cannot re-add or modify the mapping in the map either.

If you need to put the mapping back into the map, use the snapshot's key and value with an appropriate map method:

~~~java
scores.putFirst(removed.getKey(), removed.getValue());
~~~

The code above adds the mapping back to the front if the implementation supports `putFirst`. It is a new operation on the map, not an edit to the snapshot.

## 4. Updating Values Using Map Methods

To change the value associated with a key, use `Map`'s update APIs. This approach has a clear contract and does not depend on whether a `Map.Entry` is connected to the map.

### put and replace

~~~java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();

scores.put("An", 8);
scores.put("Bình", 9);

Map.Entry<String, Integer> first = scores.firstEntry();

// Update mapping by key:
scores.put(first.getKey(), 10);

// Or only replace when the key already exists:
scores.replace(first.getKey(), 11);

System.out.println(scores.get("An")); // 11
~~~

`put(key, value)` inserts the mapping if the key is absent or replaces the value if the key already exists. `replace(key, value)` only replaces the value when the key already exists. These methods modify the mapping in the map; snapshots obtained earlier still retain the data from when they were created.

### compute and merge

Use `compute` when the new value depends on the key and current value:

~~~java
scores.compute("An", (key, oldValue) ->
    oldValue == null ? 1 : oldValue + 1
);
~~~

Use `merge` when you want to combine a new value with an existing value:

~~~java
scores.merge("Bình", 2, Integer::sum);
~~~

### replaceAll

`replaceAll` updates the values of mappings in encounter order:

~~~java
scores.replaceAll((key, value) -> value + 1);
~~~

These operations update the map directly. They are the right choice when the goal is to change values, whereas `firstEntry()` and `lastEntry()` only provide read-only snapshots.

## 5. putFirst and putLast: Updating Value Along with Position Change

`SequencedMap` has `putFirst(key, value)` and `putLast(key, value)`. These two methods are not merely aliases for `put`: upon normal completion, the specified mapping sits at the beginning or end of the encounter order.

With insertion-ordered maps such as `LinkedHashMap`, if the key already exists, `putFirst` or `putLast` can update the value while moving the mapping to the requested position:

~~~java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();

scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);

scores.putFirst("Chi", 10);

System.out.println(scores);
// {Chi=10, An=8, Bình=9}
~~~

`Chi` is updated to `10` and moved to the front. If you only want to update the value without explicitly requesting the first/last position, use `put`, `replace`, `compute`, or `merge`.

Not every `SequencedMap` can place mappings at arbitrary positions. For implementations whose order is determined by a comparator, such as `TreeMap`, `putFirst` and `putLast` throw `UnsupportedOperationException` because positions must follow sorted order.

## 6. Is an Entry Obtained from sequencedEntrySet the Same as a Snapshot?

`sequencedEntrySet()` returns a `SequencedSet<Map.Entry<K,V>>` view of the mappings in encounter order. This view is connected to the map: supported modifications through the view are reflected in the map and vice versa.

However, you must distinguish the view from individual `Map.Entry` objects obtained from the view.

When iterating over `entrySet()` or `sequencedEntrySet()`, the received entries are connected to the map during iteration. If the implementation supports `setValue()`, calling that method during iteration updates the corresponding mapping's value:

~~~java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();

scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);

for (Map.Entry<String, Integer> entry : scores.sequencedEntrySet()) {
    if (entry.getKey().equals("Bình")) {
        entry.setValue(10);
    }
}

System.out.println(scores.get("Bình")); // 10
~~~

This example uses `LinkedHashMap`, an implementation that permits updating values through an entry during iteration.

However, the `SequencedMap` contract does not guarantee that every entry obtained from a view remains connected to the map after the loop ends. Nor does it specify that `setValue()` on an entry retrieved via `sequencedEntrySet().getFirst()` is guaranteed to update the map or guaranteed to throw an exception. That behavior depends on the implementation.

Therefore:

- Use `setValue()` during iteration if the map's implementation and contract permit it.
- Use `put`, `replace`, `compute`, or `merge` if you need to explicitly update the map after obtaining an entry.
- Do not assume an entry obtained from `sequencedEntrySet().getFirst()` is equivalent to a `firstEntry()` snapshot.
- Do not retain an entry from an iterator to use as a long-lived update handle after the iterator has finished.

## 7. Snapshots Are Shallow, Not Deep Copies of Value Objects

A `Map.Entry` snapshot records the key and value at the time of the call. It does not mean Java deep-copies the object referenced by the value.

For example, a map storing a `List<String>`:

~~~java
SequencedMap<String, List<String>> groups = new LinkedHashMap<>();
List<String> members = new ArrayList<>(List.of("An", "Bình"));

groups.put("backend", members);

Map.Entry<String, List<String>> snapshot = groups.firstEntry();
~~~

The snapshot does not allow replacing the mapping via `setValue()`. However, `snapshot.getValue()` still references the exact same list object stored by the map. Therefore, if the value object is mutable:

~~~java
snapshot.getValue().add("Chi");

System.out.println(groups.get("backend")); // [An, Bình, Chi]
~~~

The map still holds the same `backend -> members` mapping; the contents of the list object changed. This is a state mutation of the value object, not a replacement of the mapping's value.

If you need a snapshot that is also independent of value contents, you must create an appropriate copy for the data type yourself. With nested objects, shallow-copying an outer collection may not produce a deep copy.

## 8. Choosing an API by Goal

| Goal | Appropriate approach |
|---|---|
| Read first/last mapping without removing | `firstEntry()` / `lastEntry()` |
| Retrieve and remove first/last mapping | `pollFirstEntry()` / `pollLastEntry()` |
| Update value by key | `put()` / `replace()` |
| Compute new value from current value | `compute()` / `merge()` |
| Update all mappings | `replaceAll()` |
| Update value during iteration | `Map.Entry.setValue()` if supported by implementation |
| Update value while moving mapping to front/back | `putFirst()` / `putLast()` if supported by implementation |
| Read mappings in encounter order as a view | `sequencedEntrySet()` |

A safe procedure when you need to update the mapping at the front of the map:

~~~java
Map.Entry<String, Integer> first = scores.firstEntry();

if (first != null) {
    scores.replace(
        first.getKey(),
        first.getValue() + 1
    );
}
~~~

Here `firstEntry()` is only used to read the key and value; `replace()` is the operation that updates the mapping. Check for `null` because an empty map has no first entry.

If multiple threads access the map concurrently, do not treat the pair of reading a snapshot and updating by key as an atomic transaction. Use synchronization or a concurrent implementation suited to the application's consistency requirements.

## 9. Checklist When Working with Map.Entry

- [ ] Identify whether the entry came from `firstEntry`, `lastEntry`, `pollFirstEntry`, or `pollLastEntry`.
- [ ] Treat these four methods as snapshots; do not use `setValue()` to update the map.
- [ ] Remember that `poll*Entry()` removes the mapping, whereas `firstEntry()` and `lastEntry()` only read.
- [ ] Check for `null` before accessing the entry because an empty map returns `null`.
- [ ] Use `put`, `replace`, `compute`, or `merge` to update values by key.
- [ ] Only use `setValue()` on an entry during iteration when supported by the implementation.
- [ ] Do not assume an entry obtained from `sequencedEntrySet().getFirst()` has the same contract as `firstEntry()`.
- [ ] Distinguish a mapping snapshot from a deep copy of the value object.
- [ ] Only use `putFirst`/`putLast` when you also want to change the encounter-order position and the implementation supports that operation.

## Official References

- [Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Java SE 21 API — Map.Entry](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.Entry.html)
- [Java SE 21 API — Map](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html)
- [Java SE 21 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html)
- [Java SE 21 API — TreeMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html)
- [Oracle Java 21 Core Libraries — Creating Sequenced Collections, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html)
- [JEP 431: Sequenced Collections](https://openjdk.org/jeps/431)
