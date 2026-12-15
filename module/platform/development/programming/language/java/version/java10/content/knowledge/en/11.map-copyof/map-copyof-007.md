# Restrictions on `put`, `remove`, `replace`, and Update Operations on `Map.copyOf` (Java 10+)

## 1. Understanding the Contract Properly: `Map.copyOf` Creates an Unmodifiable Map

`Map.copyOf(source)` was introduced in **Java 10** and remains a standard API in modern Java. It takes a source `Map` and returns an **unmodifiable Map** containing the source's key–value mappings at the time of copying. Afterward, structural changes or mapping-value replacements on the **source map** do not automatically update the copy.

~~~java
import java.util.HashMap;
import java.util.Map;

// Illustrative snippet placed inside a method:
var source = new HashMap<String, Integer>();
source.put("A", 1);
source.put("B", 2);

var readOnly = Map.copyOf(source); // Map<String, Integer>

System.out.println(readOnly.get("A")); // 1
~~~

**Core rule:** `readOnly` can be **read** using `get`, `containsKey`, `containsValue`, `size`, `isEmpty`, `forEach`, etc., but **its mapping set cannot be altered** using `put`, `remove`, `replace`, `clear`, `merge`, `compute...`, or other update methods.

If you attempt an update operation on the object returned by `Map.copyOf`, the API throws **`UnsupportedOperationException`**. This happens at **runtime**, not as a compile error: the variable has interface type `Map<K,V>`, and that interface still declares the update methods.

Do not confuse **unmodifiable map structure** with **deep immutability**. If a value or key is a mutable object, the internal state of those objects can still change; section 7 clarifies this.

## 2. Signature and Data Types

Abbreviated API signature:

~~~java
static <K, V> Map<K, V> copyOf(Map<? extends K, ? extends V> map)
~~~

This is an **illustrative library signature**, not a method you need to implement yourself. When using `Map.copyOf`, Java preserves compatible generic types for keys and values.

~~~java
Map<String, Integer> source = Map.of("A", 1, "B", 2);
var snapshot = Map.copyOf(source); // Map<String, Integer>
~~~

The value `snapshot` is not a mutable `HashMap` simply because `source` might be a `HashMap`. The inferred static type is `Map<String, Integer>`, and **the returned object itself does not support updates**, whether declared with `var` or explicitly typed as `Map<String,Integer>`.

`Map.copyOf` rejects a **`null` source, `null` keys, or `null` values** with `NullPointerException`. To keep the examples below focused on mutator restrictions, the sources always have non-`null` keys and values.

## 3. `put` and `putAll`: No Adding or Overwriting

### `put` cannot add a new key

~~~java
var prices = Map.copyOf(Map.of("book", 100));

// prices.put("pen", 20);
// Throws UnsupportedOperationException if executed.
~~~

You cannot assign an additional `"pen" -> 20` into this map. This differs from `HashMap`, where `put` can insert a new key.

### `put` also cannot overwrite an existing key's value

~~~java
var prices = Map.copyOf(Map.of("book", 100));

// prices.put("book", 150);
// Still throws UnsupportedOperationException.
~~~

The fact that key `"book"` already exists **does not create an exception allowing updates**. `put` is both an add method and a value-replacement method; both intents violate the `Map.copyOf` contract.

### `putAll` is also blocked

~~~java
var prices = Map.copyOf(Map.of("book", 100));

// prices.putAll(Map.of("pen", 20));
// Throws UnsupportedOperationException.
~~~

`putAll` is merely a way to add/overwrite multiple mappings; it is not a workaround to modify an unmodifiable map.

## 4. `remove`, `clear`: No Deleting Mappings

`Map` provides both key-based removal and conditional removal variants:

~~~java
var statuses = Map.copyOf(Map.of("A", 1, "B", 2));

// statuses.remove("A");     // UnsupportedOperationException
// statuses.remove("A", 1);  // UnsupportedOperationException
// statuses.clear();         // UnsupportedOperationException
~~~

- `remove(key)` requests removing the mapping for the key.
- `remove(key, value)` requests removing the mapping **only if** the current value matches.
- `clear()` requests removing all mappings.

These are all operations that alter map contents and are unsupported. Do not use `remove(key, value)` to bypass the restriction just because it is conditional.

**For other maps implementing the `Map` interface**, the specification has a nuance: some *destructive operations* may not throw `UnsupportedOperationException` if the call **would have no effect**. Therefore, **do not write business logic depending on whether a no-op call throws an exception**; the case addressed here is the map returned by `Map.copyOf`, where the contract of the unmodifiable map factory family disallows update mutators.

To check whether a key is present, use `containsKey` or `get` per application semantics, instead of calling `remove` as a check.

## 5. `replace` and `replaceAll`: No Replacing Values

`Map` has three common ways to replace values:

~~~java
var counts = Map.copyOf(Map.of("A", 1, "B", 2));

// counts.replace("A", 10);
// counts.replace("A", 1, 10);
// counts.replaceAll((key, value) -> value + 1);
~~~

All of these calls are mutators and are rejected with `UnsupportedOperationException` when executed on an unmodifiable map.

| Method | Purpose on a mutable map | On a `copyOf` map |
| --- | --- | --- |
| `replace(key, newValue)` | Replaces value if key exists | Unsupported |
| `replace(key, oldValue, newValue)` | Replaces when current value matches `oldValue` | Unsupported |
| `replaceAll((k, v) -> ...)` | Computes and reassigns values for mappings | Unsupported |

Just because `replaceAll` takes a lambda does not make it a read operation: the function is used to **produce new values assigned into the map**, so it has update semantics.

If you need to compute new values for display **without modifying the map**, iterate with `forEach` or build a new result map:

~~~java
var original = Map.copyOf(Map.of("A", 1, "B", 2));

original.forEach((key, value) ->
        System.out.println(key + ":" + (value + 1)));

// Create a new mutable copy if you need to store transformed values:
var adjusted = new java.util.HashMap<>(original);
adjusted.replaceAll((key, value) -> value + 1);

var published = Map.copyOf(adjusted);
~~~

Note: `forEach` above prints in **no guaranteed order** because `Map.copyOf` does not commit to an iteration order. This snippet only illustrates the API, not fixed `stdout` in the lesson.

## 6. Other Mutators: `putIfAbsent`, `compute*`, `merge`

Besides `put`/`remove`/`replace`, modern Java has methods that conditionally update or recompute mappings.

~~~java
var stock = Map.copyOf(Map.of("A", 1, "B", 2));

// stock.putIfAbsent("C", 3);                // Unsupported
// stock.computeIfAbsent("C", key -> 3);    // Unsupported
// stock.computeIfPresent("A", (k, v) -> v + 1); // Unsupported
// stock.compute("A", (k, v) -> v + 1);     // Unsupported
// stock.merge("A", 5, Integer::sum);       // Unsupported
~~~

Meaning of these APIs when used on a mutable map:

- **`putIfAbsent`:** inserts when no suitable mapping is present yet.
- **`computeIfAbsent`:** computes and sets a value when no suitable existing value is present.
- **`computeIfPresent`:** recomputes and updates the value when the key currently maps to a suitable value.
- **`compute`:** recomputes a mapping, potentially adding, replacing, or removing depending on the return value.
- **`merge`:** combines a new value with an existing value; may replace or remove the mapping.

All of them are **update methods**, even though they look like computations. Do not use `computeIfAbsent` on a `Map.copyOf` instance expecting it to serve as an appendable cache. To build a mutable cache, design a different data structure, such as a `HashMap`/`ConcurrentHashMap` depending on concurrency needs, rather than trying to strip unmodifiability from the copy.

**Do not assume the lambda always executes before the error occurs.** In some implementations, the operation may be rejected immediately upon invocation, before the callback even runs. Therefore, do not place important side effects inside the remapping function expecting them to run even on an unmodifiable map.

## 7. Cannot Modify Indirectly via `entrySet`, `keySet`, `values`

The view accessor methods still work for **reading**:

~~~java
var catalog = Map.copyOf(Map.of("A", 1, "B", 2));

System.out.println(catalog.keySet().contains("A")); // true
System.out.println(catalog.values().contains(2));   // true
System.out.println(catalog.entrySet().size());      // 2
~~~

However, you cannot find a backdoor to update through the views:

~~~java
var catalog = Map.copyOf(Map.of("A", 1, "B", 2));

// catalog.keySet().remove("A"); // Cannot remove via keySet
// catalog.values().remove(1);   // Cannot remove via values
// catalog.entrySet().remove(Map.entry("A", 1)); // Cannot remove entry
~~~

A `Map.Entry<K,V>` represents a key–value pair. On a modifiable map, some entries may allow `setValue`. On entries supplied by `entrySet` of `Map.copyOf`, modification is also rejected:

~~~java
var catalog = Map.copyOf(Map.of("A", 1, "B", 2));

var firstEntry = catalog.entrySet().iterator().next();

// firstEntry.setValue(99); // UnsupportedOperationException.
~~~

Do not use `Iterator.remove()` on a view of an unmodifiable map to remove an element. The `keySet` set, `entrySet` set, and `values` collection do not allow altering the map they represent.

**Distinguish clearly:** `entry.getValue()` **returns the value for reading** and remains supported; `entry.setValue(...)` **replaces the mapping's value** and is rejected. When the value is a mutable object, calling a method that mutates **the object's internal state** is a different matter — section 9.

## 8. Complete Program: Testing Each Operation and Observing `UnsupportedOperationException`

Save the file **`MapCopyOfMutatorsDemo.java`**:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public class MapCopyOfMutatorsDemo {

    private static void attempt(String name, Runnable operation) {
        try {
            operation.run();
            System.out.println(name + "=unexpected");
        } catch (UnsupportedOperationException ex) {
            System.out.println(name + "=blocked");
        }
    }

    public static void main(String[] args) {
        var source = new LinkedHashMap<String, Integer>();
        source.put("A", 1);
        source.put("B", 2);

        var snapshot = Map.copyOf(source);

        System.out.println("initialSize=" + snapshot.size());
        System.out.println("initialA=" + snapshot.get("A"));

        // These operations modify SOURCE, not SNAPSHOT.
        source.put("A", 10);
        source.remove("B");
        source.put("C", 3);

        System.out.println("sourceA=" + source.get("A"));
        System.out.println("sourceHasB=" + source.containsKey("B"));
        System.out.println("snapshotA=" + snapshot.get("A"));
        System.out.println("snapshotHasB=" + snapshot.containsKey("B"));
        System.out.println("snapshotHasC=" + snapshot.containsKey("C"));

        // Try mutators on snapshot.
        attempt("put", () -> snapshot.put("C", 3));
        attempt("putIfAbsent", () -> snapshot.putIfAbsent("C", 3));
        attempt("putAll", () -> snapshot.putAll(Map.of("C", 3)));
        attempt("remove", () -> snapshot.remove("A"));
        attempt("remove2", () -> snapshot.remove("A", 1));
        attempt("replace", () -> snapshot.replace("A", 7));
        attempt("replace3", () -> snapshot.replace("A", 1, 7));
        attempt("replaceAll",
                () -> snapshot.replaceAll((key, value) -> value + 1));
        attempt("computeIfAbsent",
                () -> snapshot.computeIfAbsent("C", key -> 3));
        attempt("computeIfPresent",
                () -> snapshot.computeIfPresent(
                        "A", (key, value) -> value + 1));
        attempt("compute",
                () -> snapshot.compute(
                        "A", (key, value) -> value + 1));
        attempt("merge",
                () -> snapshot.merge("A", 5, Integer::sum));
        attempt("clear", () -> snapshot.clear());

        // Modifying via views and Map.Entry is also blocked.
        attempt("entrySet.setValue",
                () -> snapshot.entrySet().iterator().next().setValue(6));
        attempt("keySet.remove",
                () -> snapshot.keySet().remove("A"));
        attempt("values.remove",
                () -> snapshot.values().remove(1));
        attempt("entrySet.remove",
                () -> snapshot.entrySet().remove(Map.entry("A", 1)));

        System.out.println("finalSize=" + snapshot.size());
        System.out.println("finalA=" + snapshot.get("A"));
    }
}
~~~

Compile and run with **JDK 17+**; the features used in the example are compatible with **Java 10 and later**:

~~~bash
javac MapCopyOfMutatorsDemo.java
java MapCopyOfMutatorsDemo
~~~

Verified `stdout`:

~~~text
initialSize=2
initialA=1
sourceA=10
sourceHasB=false
snapshotA=1
snapshotHasB=true
snapshotHasC=false
put=blocked
putIfAbsent=blocked
putAll=blocked
remove=blocked
remove2=blocked
replace=blocked
replace3=blocked
replaceAll=blocked
computeIfAbsent=blocked
computeIfPresent=blocked
compute=blocked
merge=blocked
clear=blocked
entrySet.setValue=blocked
keySet.remove=blocked
values.remove=blocked
entrySet.remove=blocked
finalSize=2
finalA=1
~~~

Each `...=blocked` line indicates the method threw `UnsupportedOperationException` and was caught by `attempt`. There is no `...=unexpected` line because no update operation succeeded in the example.

The data remains unchanged as of the snapshot time: `"A"` has value `1`, `"B"` is still present, and `"C"` is absent. The program **does not print the entire map**, so it does not depend on the unguaranteed iteration order of `Map.copyOf`.

## 9. Mutating the Source Map and Mutating Value State: Two Separate Issues

### Modifying the source map after copying does not alter mappings in the snapshot

~~~java
var source = new java.util.HashMap<String, Integer>();
source.put("A", 1);

var snapshot = Map.copyOf(source); // A -> 1

source.put("A", 9);
source.put("B", 2);
source.remove("A");

System.out.println(snapshot.get("A"));          // 1
System.out.println(snapshot.containsKey("B"));  // false
~~~

`Map.copyOf` stores a **structural copy of the mappings**. Operations on `source` may succeed if the source is mutable, but they do not make `snapshot` change on its own. To capture the source's state after updates, you must **call `Map.copyOf(source)` again**.

### The copy is unmodifiable, yet still a shallow copy

~~~java
var box = new StringBuilder("old");
var source = new java.util.HashMap<String, StringBuilder>();
source.put("A", box);

var snapshot = Map.copyOf(source);

box.append("!");
System.out.println(snapshot.get("A")); // old!

source.put("A", new StringBuilder("new"));
System.out.println(snapshot.get("A")); // Still old!
~~~

At the `box.append("!")` line, both source and snapshot reference the **exact same `StringBuilder` object**, so state observable through `snapshot` changes. That is **not** `Map.put` or `Map.replace`, nor does it change the reference held by the snapshot's key–value pair.

After `source.put("A", new StringBuilder("new"))`, the source holds a **new reference**, while the snapshot still holds the **old reference** containing `old!`.

**For mutable keys:** strictly avoid mutating key state that affects `equals` or `hashCode` after using it as a map key. Doing so can break lookups or violate application assumptions; `Map.copyOf` does not lock key state itself.

### If deep immutability is needed

With mutable `List<String>` values, you can make unmodifiable copies at **each data level**:

~~~java
var source = new java.util.HashMap<String, java.util.List<String>>();
source.put("group", new java.util.ArrayList<>(
        java.util.List.of("A", "B")));

var frozenValues = new java.util.HashMap<String, java.util.List<String>>();

source.forEach((key, value) ->
        frozenValues.put(key, java.util.List.copyOf(value)));

var published = java.util.Map.copyOf(frozenValues);
~~~

`published` disallows modifying mappings; each `List` value also disallows structural modification. In this example, `String` is immutable, so these two levels meet common needs. For child objects that are still mutable, you must evaluate further deep-copy requirements.

## 10. Need to Update Data? Use an Intermediate Mutable Copy and Create a New Snapshot

Common design pattern: **build/update on a mutable map**, then publish an independent read-only copy.

~~~java
import java.util.HashMap;
import java.util.Map;

// Assume published is a Map<String, Integer> created with Map.copyOf:
var editable = new HashMap<>(published);

editable.put("C", 3);
editable.remove("B");
editable.replace("A", 10);

var nextSnapshot = Map.copyOf(editable);
~~~

`published` remains the previous snapshot; `nextSnapshot` reflects the mappings after edits. This is useful when you want to **encapsulate new state** without letting readers hold a mutable reference to published data.

Point to remember: `new HashMap<>(published)` creates a **mutable copy of the mapping structure**; it is also a **shallow copy**, not deep-cloning each key/value.

If the application needs continuous updates within the same map, **do not use `Map.copyOf` as a mutable store**. Keep a `HashMap` or compatible map for the component responsible for updates; use `Map.copyOf` at the boundary where an unmodifiable read-only copy is needed.

## 11. Distinguishing from an Unmodifiable View

`Collections.unmodifiableMap(source)` also blocks direct edits **through the view**, yet **reflects source changes** because it wraps the same source map.

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

// Placed inside a method:
var source = new HashMap<String, Integer>();
source.put("A", 1);

var view = Collections.unmodifiableMap(source);
var snapshot = Map.copyOf(source);

source.put("A", 7);
source.put("B", 2);

System.out.println(view.get("A"));               // 7
System.out.println(snapshot.get("A"));           // 1
System.out.println(view.containsKey("B"));        // true
System.out.println(snapshot.containsKey("B"));    // false
~~~

Both `view.put(...)` and `snapshot.put(...)` are unsupported, yet how data **is observed after the source changes** differs.

**Choose `Map.copyOf`** when you want a point-in-time data snapshot. **Choose `Collections.unmodifiableMap`** when you intentionally want recipients to see live source state changes without being able to mutate through the view itself.

## 12. Notes: `null`, Ordering, Identity, and Concurrency

- **`null`:** `Map.copyOf` disallows a `null` source, `null` keys, or `null` values. Such cases throw `NullPointerException` during copying. Do not use `Map.copyOf` to filter out nulls automatically; normalize or reject inputs intentionally.
- **Ordering:** the returned map makes no commitment to iteration order. Even if the source is a `LinkedHashMap` or `TreeMap`, do not assert the order of `entrySet()` or `toString()` on the snapshot as a contract.
- **Reference:** `Map.copyOf` may reuse an already suitably unmodifiable map object; it does not guarantee always creating a new instance. Do not rely on `==` to infer "copy" semantics.
- **Concurrency:** `Map.copyOf` does not automatically provide an atomic snapshot if another thread mutates the source while copying. When consistency is required, synchronize the read/copy process or use a data architecture with appropriate guarantees.
- **Mutable objects:** you cannot treat a copied map as deeply immutable or automatically thread-safe just because `put` cannot be called; inner keys/values can still be mutated elsewhere.

## 13. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`Map.copyOf` returns a new map to keep calling `put` on." | It returns an **unmodifiable** map; to edit, use an intermediate mutable copy. |
| "Conditional `replace` is allowed." | All mutators are unsupported on the result map. |
| "`computeIfAbsent` only reads if the key is already present." | It is still an **update method**, not a dedicated read API. |
| "Cannot `put`, but can `entry.setValue`." | `entrySet()` also disallows changing mappings. |
| "`keySet().remove`/`values().remove` is a valid workaround." | Cannot remove mappings through views of an unmodifiable map. |
| "Calling `source.put` updates the copy." | No; the snapshot does not reflect subsequent source mapping changes. |
| "A `StringBuilder` value inside the map cannot have its contents changed." | Mutable element state can change; the copy is only shallow. |
| "Unmodifiable means Java forbids calling mutators at compile time." | The methods exist on the `Map` interface; the object throws `UnsupportedOperationException` at runtime. |

## 14. Self-Check Exercises

Given the following map:

~~~java
var source = new java.util.HashMap<String, Integer>();
source.put("X", 10);
source.put("Y", 20);

var copy = java.util.Map.copyOf(source);
~~~

**Question A.** After running `source.put("X", 99); source.remove("Y");`, what are the two expressions `copy.get("X")` and `copy.containsKey("Y")`?

**Answer:** `10` and `true`. The copy does not reflect changes to the source after creation.

**Question B.** Among the expressions below, which ones modify the map successfully?

~~~java
// copy.put("Z", 30);
// copy.remove("X");
// copy.replace("X", 50);
// copy.merge("X", 5, Integer::sum);
// copy.keySet().remove("X");
// copy.entrySet().iterator().next().setValue(0);
~~~

**Answer:** None of the update operations are allowed. When executed on a map returned by `Map.copyOf`, these attempted operations are rejected; do not use them to edit a snapshot.

**Question C.** To get a new result with `"X" -> 99`, `"Z" -> 30`, and without `"Y"`, how do you do it?

~~~java
var editable = new java.util.HashMap<>(copy);
editable.put("X", 99);
editable.put("Z", 30);
editable.remove("Y");

var updated = java.util.Map.copyOf(editable);
~~~

**Answer:** Use a separate mutable map and call `Map.copyOf` to publish the new version. The `copy` variable is not modified.

## 15. Summary

- `Map.copyOf` (**Java 10+**) returns an **unmodifiable map**.
- **`put`, `putAll`, `putIfAbsent`, `remove`, `clear`, `replace`, `replaceAll`, `compute`, `computeIfAbsent`, `computeIfPresent`, and `merge`** cannot be used to update the copy.
- You cannot bypass the restriction via `entrySet().iterator().next().setValue(...)`, `keySet().remove(...)`, or `values().remove(...)`.
- **Read** calls like `get`, `containsKey`, `size`, `forEach` remain valid.
- **Modifying the source after copying** does not alter mappings in the snapshot. **Mutating the state of mutable keys or values** is a separate issue because this is a shallow copy.
- When updates are needed, **create a new mutable map, modify it, and call `Map.copyOf` again** to produce a new snapshot.

### Official References

- [Java SE 26 — `Map.copyOf(Map)` and Unmodifiable Maps](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): unmodifiable contract, mutator exceptions, and snapshot semantics.
- [Java SE 26 — `Map.Entry.setValue`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.Entry.html#setValue(V)): value replacement API and exception when unsupported.
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): guide to using unmodifiable factories and copies.
