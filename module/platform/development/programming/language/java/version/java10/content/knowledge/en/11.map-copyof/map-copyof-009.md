# Restrictions on Changing Values Through `Map.Entry` When Using `Map.copyOf` (Java 10+)

## 1. Objective and Core Rule

`Map.copyOf(Map<? extends K, ? extends V>)` was added in **Java 10** to create a `Map` whose **key–value mappings cannot be modified** (*unmodifiable map*). This restriction applies not only to `map.put(...)`, `map.remove(...)`, or `map.replace(...)`, but also when attempting to **change a value through a `Map.Entry` obtained from `entrySet()`**.

Point to remember:

~~~java
Map<String, Integer> source = new HashMap<>();
source.put("Java", 10);

Map<String, Integer> frozen = Map.copyOf(source);
Map.Entry<String, Integer> entry = frozen.entrySet().iterator().next();

System.out.println(entry.getKey());   // Java
System.out.println(entry.getValue()); // 10

// entry.setValue(99); // Compiles, but at runtime:
// UnsupportedOperationException.
~~~

The snippet is illustrative and placed inside a method, requiring `import java.util.Map` and `import java.util.HashMap`. The set has only one entry so the result does not depend on iteration order. A standalone Java 17+ program is in section 8.

**Why does it still compile?** `Map.Entry<K,V>` defines the method `V setValue(V newValue)`, yet this is an **optional operation**. The static type `Map.Entry<String,Integer>` allows calling that method; the entry implementation returned from `Map.copyOf` rejects replacing the mapping at runtime with `UnsupportedOperationException`.

After this lesson, you will:
- Distinguish **`getKey()`/`getValue()` for reading** from **`setValue()` for replacing a mapping**.
- Understand why `Map.copyOf` also blocks modifications **going around via `entrySet()`**.
- Contrast with `Map.Entry` of a modifiable `HashMap`, and with `Collections.unmodifiableMap(...)`.
- Distinguish replacing a **value reference in the map** from mutating the **internal state of a mutable value object**.
- Know how to create a mutable copy when updates are needed and how to publish data safely.

The rules remain applicable in modern Java. The practical example uses JDK 17+ and clearly notes features specific to JDK 17.

## 2. What does `Map.Entry` represent?

Each entry represents **one key–value mapping pair** in `Map<K,V>`:

~~~java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 10);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    String key = entry.getKey();
    Integer value = entry.getValue();

    System.out.println(key + " = " + value); // An = 10
}
~~~

In `Map.Entry<K,V>`, the important methods are:

| Method | Purpose | On an entry of `Map.copyOf` |
| --- | --- | --- |
| `K getKey()` | Reads the entry's key | Allowed |
| `V getValue()` | Reads the value currently represented by the entry | Allowed |
| `V setValue(V newValue)` | Attempts to replace the value for the key; if supported, returns the old value | **Unsupported; throws `UnsupportedOperationException`** |
| `equals` / `hashCode` | Compares entries per the `Map.Entry` contract | Usable; does not change mappings |

A `Map.Entry` **is not automatically modifiable** simply because the interface declares `setValue`. An entry can be:
1. Connected to a mutable `Map` and support writing back a value;
2. Connected to an unmodifiable map, disallowing writes;
3. A standalone key–value object, unassociated with any map, either mutable or unmodifiable depending on how it was created.

Modifiability does not depend solely on generics `K,V`; it depends on the **specific contract and implementation**. Nor should you treat `Map.Entry` as "a cell address in the map" that can be manipulated arbitrarily outside an iterator's lifetime: for entries obtained from a mutable map's view, the API only guarantees a connection to the backing map during iteration and under documented conditions.

## 3. `Map.copyOf`: Cannot Modify Mappings via `entrySet()`

Create an unmodifiable map:

~~~java
Map<String, Integer> snapshot = Map.copyOf(source);
~~~

`snapshot` does not allow adding, removing, replacing values, or altering the mapping structure through its API. Thus the following operations are unsupported:

~~~java
// snapshot.put("An", 20);       // UnsupportedOperationException
// snapshot.remove("An");        // UnsupportedOperationException
// snapshot.replace("An", 20);   // UnsupportedOperationException
// snapshot.clear();             // UnsupportedOperationException
~~~

Comments in these examples keep the code valid when assembled into a program; if uncommented, the statements **compile**, yet data-mutating methods are rejected at runtime.

The same immutability must hold when iterating `entrySet()`:

~~~java
for (var entry : snapshot.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue()); // Valid read
    // entry.setValue(99); // Throws UnsupportedOperationException
}
~~~

Why? If `entry.setValue(99)` were allowed to update the mapping in `snapshot`, users could break the unmodifiable map contract **even without calling `snapshot.put`**. Therefore, entries provided by `entrySet()` of this map disallow value replacement via `setValue`.

What about other modification paths through views?
- `snapshot.entrySet()` does not support removing entries to indirectly delete mappings.
- `snapshot.keySet()` cannot be used to delete keys in the snapshot.
- `snapshot.values()` cannot be used to delete values in order to modify mappings in the snapshot.
- Map mutator methods such as `put`, `putAll`, `replace`, `compute`, `merge` cannot turn a map from `Map.copyOf` into a modifiable one.

**Distinguishing compile time and runtime:** Java still allows writing `entry.setValue(v)` because the static type is `Map.Entry<K,V>`. The runtime error occurs because an optional operation is unsupported by the implementation, not because `setValue` disappeared from the interface.

## 4. Contrasting with `Map.Entry` of a Mutable `HashMap`

For an ordinary `HashMap`, entries obtained while iterating `entrySet()` **support `setValue`**, and that change **writes back to the source map**:

~~~java
Map<String, Integer> mutable = new HashMap<>();
mutable.put("An", 10);

for (var entry : mutable.entrySet()) {
    int oldValue = entry.setValue(15);
    System.out.println("old = " + oldValue); // old = 10
}
System.out.println(mutable.get("An")); // 15
~~~

Inside the loop:
- `entry.getKey()` is `"An"`.
- `entry.getValue()` is initially `10`.
- `entry.setValue(15)` is supported by `HashMap` and returns the old value `10`.
- `mutable.get("An")` afterward is `15`.

However, if this same logic is executed on the result of `Map.copyOf(mutable)`, `entry.setValue(15)` is **unsupported**.

### Do not retain an entry of a mutable map and use it arbitrarily after the map changes

The `Map.Entry` documentation specifies that the connection between an entry obtained from `entrySet()` and its backing map is only reliable during iteration; if the map has been modified after obtaining the entry (other than via `setValue` itself per contract), behavior involving that entry may be undefined per the specification.

Therefore prefer:

~~~java
for (var entry : mutable.entrySet()) {
    if (entry.getKey().equals("An")) {
        entry.setValue(15); // When the implementation allows
    }
}
~~~

Avoid caching an entry long-term and expecting it to stay synchronized across every map change. If you need to store a standalone key–value pair, see `Map.entry(...)` or `Map.Entry.copyOf(...)` (note version milestones in section 10).

## 5. Are `Map.copyOf` and `Collections.unmodifiableMap` the Same?

Both block updates through the map or entries they return, but their **relationship to the source data differs**.

~~~java
Map<String, Integer> source = new HashMap<>();
source.put("An", 10);

Map<String, Integer> snapshot = Map.copyOf(source);
Map<String, Integer> view = Collections.unmodifiableMap(source);

source.put("An", 20);

System.out.println(snapshot.get("An")); // 10
System.out.println(view.get("An"));     // 20
~~~

*Assume imports for `Map`, `HashMap`, `Collections`. This is an illustrative snippet inside a method.*

- **`Map.copyOf(source)`**: when `source` is an ordinary mutable `HashMap`, returns an unmodifiable map containing the mappings at call time. `source.put("An",20)` afterward does not update mappings in the snapshot.
- **`Collections.unmodifiableMap(source)`**: creates a **view** wrapping the source map. Code cannot modify through the view, yet when the source changes, reads through the view reflect the new mappings.
- **Entries of both results**: `entry.setValue(...)` cannot be used to replace mappings through either unmodifiable result.
- **Source**: can still be modified via the `source` variable if the underlying implementation supports it.

Quick table:

| Object | `put("An",30)` via that object | `entry.setValue(30)` via its `entrySet` | Does `source.put(...)` reflect in that object? |
| --- | --- | --- | --- |
| `source` is mutable `HashMap` | Yes | Yes, when using entry in a valid iteration | Yes |
| `Map.copyOf(source)` | No | No | No, for ordinary mutable sources |
| `Collections.unmodifiableMap(source)` | No | No | Yes, because it is a view |
| `new HashMap<>(snapshot)` | Yes | Yes, with entries of the `HashMap` copy | No |

Regardless of whether a map updates its mappings, a **value object with mutable state** can still be mutated; section 7 explains the difference.

## 6. If You Truly Need to Change Values, How Should You Do It?

### 6.1. Create a mutable copy

Instead of trying to bypass `Map.copyOf`, create a new modifiable map from the snapshot:

~~~java
Map<String, Integer> frozen = Map.of("An", 10);
Map<String, Integer> editable = new HashMap<>(frozen);

editable.put("An", 20);   // Allowed
System.out.println(frozen.get("An"));   // 10
System.out.println(editable.get("An")); // 20
~~~

If you want to use `entry.setValue`, iterate **`editable.entrySet()`**:

~~~java
for (var entry : editable.entrySet()) {
    if (entry.getKey().equals("An")) {
        entry.setValue(30);
    }
}
System.out.println(editable.get("An")); // 30
System.out.println(frozen.get("An"));   // 10
~~~

Creating a modifiable map and editing entries **does not affect the old snapshot**. These are two illustrative snippets that can be placed consecutively in a method, with corresponding imports.

When business logic needs to return a new map after editing:

~~~java
Map<String, Integer> modified = new HashMap<>(frozen);
modified.put("An", 99);
Map<String, Integer> newSnapshot = Map.copyOf(modified);
~~~

`newSnapshot` is a new mapping snapshot and disallows edits through the map API. `frozen` still holds the old mapping. Note that `new HashMap<>(frozen)` creates a **shallow copy** of key and value objects; if values are mutable, the maps may share those objects.

### 6.2. Use `replaceAll` / `compute` in the right place

If you need to compute new values for multiple keys, do so on a mutable map before creating the snapshot:

~~~java
var editable = new HashMap<String, Integer>();
editable.put("An", 10);
editable.put("Binh", 20);

editable.replaceAll((key, value) -> value + 5);
Map<String, Integer> result = Map.copyOf(editable);

System.out.println(result.get("An")); // 15
System.out.println(result.get("Binh")); // 25
~~~

Do not call `snapshot.replaceAll` or `snapshot.compute` expecting them to have edit permission because they use callbacks. These calls still aim to update mappings and are forbidden on an unmodifiable map.

### 6.3. Do not cast to guess the implementation class

~~~java
// HashMap<String, Integer> mutable = (HashMap<String, Integer>) frozen;
~~~

Do not assume a map returned by `Map.copyOf` is a `HashMap` or can be "unlocked" via casting. An invalid cast can throw `ClassCastException` and does not change the unmodifiable contract.

## 7. `setValue` Is Forbidden, Yet Value Objects May Still Be Mutable

This is a critical distinction between **replacing a mapping's value reference** and **mutating a value object's state**.

Suppose `Counter` has an `increase()` method:

~~~java
final class Counter {
    private int count;

    Counter(int count) {
        this.count = count;
    }

    void increase() {
        count++;
    }

    int get() {
        return count;
    }
}
~~~

*This is an illustrative type. The complete program in section 8 has a corresponding definition.*

~~~java
var counter = new Counter(5);
Map<String, Counter> source = new HashMap<>();
source.put("visits", counter);

Map<String, Counter> frozen = Map.copyOf(source);
counter.increase();

System.out.println(source.get("visits").get()); // 6
System.out.println(frozen.get("visits").get()); // 6
~~~

Here `source.get("visits")` and `frozen.get("visits")` point to the **same `Counter` object**. `Map.copyOf` copies mappings by reference, yet **does not deep-copy each value**.

Thus, the following can also succeed:

~~~java
frozen.get("visits").increase(); // Mutates Counter, not the mapping
~~~

Whereas ways of replacing the *entire value* are blocked:

~~~java
// frozen.put("visits", new Counter(100)); // UnsupportedOperationException

// for (var e : frozen.entrySet()) {
//     e.setValue(new Counter(100));       // UnsupportedOperationException
// }
~~~

After the snapshot is created, `source.put("visits", new Counter(100))` changes the **source's** value reference; the snapshot still points to the old `Counter` object. This behavior differs from directly mutating the state of the old `Counter` shared between both maps.

**Note on mutable keys:** Mutating key fields that `equals()` or `hashCode()` depend on can make lookups unreliable in hash-using maps. An unmodifiable map does not automatically make keys or values deeply immutable; use keys with stable equality/`hashCode`.

If the API requires externally unchangeable data, do not rely solely on `Map.copyOf`; choose immutable value objects, or make a **defensive/deep copy** of the mutable state needing isolation before publishing the map.

## 8. Complete Java 17+ Example: Verifying the Restrictions

Create the file **MapCopyOfEntryDemo.java**:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

public class MapCopyOfEntryDemo {
    static final class Counter {
        private int count;

        Counter(int count) {
            this.count = count;
        }

        void add(int amount) {
            count += amount;
        }

        int get() {
            return count;
        }
    }

    public static void main(String[] args) {
        Map<String, Integer> source = new LinkedHashMap<>();
        source.put("basic", 10);
        source.put("pro", 20);

        Map<String, Integer> snapshot = Map.copyOf(source);
        Map<String, Integer> view = Collections.unmodifiableMap(source);

        // Snapshot entries only allow reading, not replacing values.
        for (var entry : snapshot.entrySet()) {
            if (entry.getKey().equals("basic")) {
                System.out.println("snapshot entry = "
                        + entry.getKey() + ":" + entry.getValue());
                try {
                    entry.setValue(99);
                } catch (UnsupportedOperationException ex) {
                    System.out.println("snapshot entry.setValue = blocked");
                }
            }
        }
        System.out.println("snapshot basic = " + snapshot.get("basic"));

        // Source updates mappings; snapshot is unchanged, view reflects source.
        source.put("basic", 11);
        source.put("new", 30);
        source.remove("pro");
        System.out.println("source basic = " + source.get("basic"));
        System.out.println("snapshot basic after source update = "
                + snapshot.get("basic"));
        System.out.println("snapshot retains pro = "
                + snapshot.containsKey("pro"));
        System.out.println("snapshot has new = "
                + snapshot.containsKey("new"));

        // Entries of mutable LinkedHashMap support setValue.
        for (var entry : source.entrySet()) {
            if (entry.getKey().equals("basic")) {
                int previous = entry.setValue(12);
                System.out.println("source entry.setValue previous = " + previous);
            }
        }
        System.out.println("source basic after entry update = "
                + source.get("basic"));
        System.out.println("snapshot basic after entry update = "
                + snapshot.get("basic"));

        // Unmodifiable view must also block edits through entry.
        for (var entry : view.entrySet()) {
            if (entry.getKey().equals("basic")) {
                try {
                    entry.setValue(100);
                } catch (UnsupportedOperationException ex) {
                    System.out.println("view entry.setValue = blocked");
                }
            }
        }

        // Cannot remove mappings via iterator of snapshot.entrySet().
        Iterator<Map.Entry<String, Integer>> iterator =
                snapshot.entrySet().iterator();
        iterator.next();
        try {
            iterator.remove();
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot iterator.remove = blocked");
        }

        // Create mutable copy and edit via Entry of that copy.
        Map<String, Integer> editable = new HashMap<>(snapshot);
        for (var entry : editable.entrySet()) {
            if (entry.getKey().equals("basic")) {
                int previous = entry.setValue(99);
                System.out.println("editable entry.setValue previous = " + previous);
            }
        }
        System.out.println("editable basic = " + editable.get("basic"));
        System.out.println("snapshot basic after editable update = "
                + snapshot.get("basic"));

        // Unmodifiable map still shares a mutable value object.
        var counter = new Counter(5);
        Map<String, Counter> counterSource = new HashMap<>();
        counterSource.put("visits", counter);
        Map<String, Counter> counterSnapshot = Map.copyOf(counterSource);

        System.out.println("same counter value reference = "
                + (counterSource.get("visits")
                    == counterSnapshot.get("visits")));

        counterSnapshot.get("visits").add(2);
        System.out.println("counter source = "
                + counterSource.get("visits").get());
        System.out.println("counter snapshot = "
                + counterSnapshot.get("visits").get());

        for (var entry : counterSnapshot.entrySet()) {
            try {
                entry.setValue(new Counter(100));
            } catch (UnsupportedOperationException ex) {
                System.out.println("counter entry.setValue = blocked");
            }
        }

        counterSource.put("visits", new Counter(100));
        System.out.println("counter source after replacement = "
                + counterSource.get("visits").get());
        System.out.println("counter snapshot after replacement = "
                + counterSnapshot.get("visits").get());

        // JDK 17+: Map.Entry.copyOf creates an independent entry, unlinked from source.
        Map<String, Integer> one = new HashMap<>();
        one.put("score", 3);
        Map.Entry<String, Integer> independent =
                Map.Entry.copyOf(one.entrySet().iterator().next());
        one.put("score", 4);
        System.out.println("independent entry value = "
                + independent.getValue());
        System.out.println("source entry value = " + one.get("score"));
        try {
            independent.setValue(5);
        } catch (UnsupportedOperationException ex) {
            System.out.println("independent entry.setValue = blocked");
        }
    }
}
~~~

Compile and run in the directory containing the file using **JDK 17 or later**:

~~~bash
javac MapCopyOfEntryDemo.java
java MapCopyOfEntryDemo
~~~

**Exact output:**

~~~text
snapshot entry = basic:10
snapshot entry.setValue = blocked
snapshot basic = 10
source basic = 11
snapshot basic after source update = 10
snapshot retains pro = true
snapshot has new = false
source entry.setValue previous = 11
source basic after entry update = 12
snapshot basic after entry update = 10
view entry.setValue = blocked
snapshot iterator.remove = blocked
editable entry.setValue previous = 10
editable basic = 99
snapshot basic after editable update = 10
same counter value reference = true
counter source = 7
counter snapshot = 7
counter entry.setValue = blocked
counter source after replacement = 100
counter snapshot after replacement = 7
independent entry value = 3
source entry value = 4
independent entry.setValue = blocked
~~~

### Why is the output reliable?

1. `snapshot.entrySet()` can iterate in any order; the program **finds the entry with key `basic`** before printing, without predicting `Map.copyOf`'s order.
2. `snapshot.entry.setValue(99)` is blocked. The value of `snapshot.get("basic")` stays `10`.
3. `source.put/remove` and `entry.setValue` of `LinkedHashMap` only affect the source; the snapshot keeps the initial mappings.
4. The `Collections.unmodifiableMap(source)` view blocks writing through entries even though the source itself is mutable; writes can still happen via `source`.
5. The iterator of `snapshot.entrySet()` does not support `remove()`, protecting mappings from indirect deletion.
6. `editable` is a new `HashMap`, so `editable`'s entries allow `setValue` inside the loop while `snapshot` remains unchanged.
7. `Counter` is a shared mutable object: calling `add(2)` via `counterSnapshot.get` mutates **object state**, not the mapping. Hence both maps see `7`.
8. `counterSource.put(..., new Counter(100))` changes the **value reference in the source**, without changing the reference held by the snapshot.
9. `Map.Entry.copyOf` at the end is a **Java 17** feature, not a feature introduced in Java 10. It creates an entry decoupled from the source map; changing the source from `3` to `4` does not change `independent`, and `setValue` on the independent entry is also blocked.

No external libraries are used; stdout does not depend on the iteration order of `HashMap` or `Map.copyOf`.

## 9. `Map.entry`, `Map.Entry.copyOf`, `SimpleEntry`: Do Not Confuse with `Map.copyOf` Entries

These APIs all create or represent key–value pairs, yet have different contracts:

| API / creation method | Origin | Is `setValue` allowed? | Writes back to the map in use? |
| --- | --- | --- | --- |
| `snapshot.entrySet()` with `snapshot = Map.copyOf(source)` | Entry of an unmodifiable map | No | No |
| `mutable.entrySet()` with `mutable` as `HashMap` | Entry in a mutable map's view | Yes, under valid conditions | Yes |
| `Collections.unmodifiableMap(source).entrySet()` | Entry of an unmodifiable view | No | Not through the view |
| `Map.entry(key, value)` (Java 9+) | Standalone, unmodifiable entry | No | No |
| `Map.Entry.copyOf(entry)` (Java 17+) | Standalone, unmodifiable entry copy | No | No |
| `new AbstractMap.SimpleEntry<>(key,value)` | Standalone, mutable entry | Yes | No, unless code uses the result itself to update a map |
| `new AbstractMap.SimpleImmutableEntry<>(key,value)` | Standalone, unmodifiable entry | No | No |

**Important:** even though `AbstractMap.SimpleEntry` allows `setValue`, it only mutates **the standalone entry object**; it does not alter a random `HashMap` having the same key–value pair. Meanwhile, an entry obtained from `mutable.entrySet()` during iteration, if supported by the implementation, can **write through** to the original map.

### Small example: `Map.entry` vs. `SimpleEntry`

~~~java
Map.Entry<String, Integer> fixed = Map.entry("An", 10);
// fixed.setValue(20); // UnsupportedOperationException

var local = new AbstractMap.SimpleEntry<>("An", 10);
int old = local.setValue(20); // Returns 10
System.out.println(old);               // 10
System.out.println(local.getValue());  // 20
~~~

The illustrative snippet requires `import java.util.Map`, `java.util.AbstractMap`. `local` is not an entry obtained from a specific map; updating `local` does not automatically update other maps.

## 10. What Differs Between Key, Value, and Mapping?

With a `Map<String, Counter>`, clearly separate three data layers:

~~~text
Map:
  "visits"  ───────► Counter(count=5)
      |                    |
     key              value object
      \____________________/
             mapping
~~~

- **Replacing a mapping:** associating `"visits"` with a different `Counter`. On a mutable map, use `put`, `replace`, or `entry.setValue` when supported. On `Map.copyOf`, this is prohibited.
- **Mutating the existing value object:** calling `get("visits").add(2)` to change `count` on the same object. This can succeed despite an unmodifiable map, if the value object permits mutation and the caller has access.
- **Mutating a mutable key:** especially dangerous if it affects `equals`/`hashCode`. An unmodifiable map does not protect key objects either.

Immutability of **key–value relationships** does not imply deep immutability of **referenced objects**. Therefore, do not declare `Map.copyOf` to be *deeply immutable* if values are entities with setters.

If a truly independent value snapshot is needed, use immutable value objects or defensive copies. For instance, with `Counter` having a `get()` method:

~~~java
Map<String, Integer> numericSnapshot = new HashMap<>();
sourceCounters.forEach((key, counter) ->
        numericSnapshot.put(key, counter.get()));

Map<String, Integer> published = Map.copyOf(numericSnapshot);
~~~

This is an **illustrative snippet** assuming `sourceCounters` has type `Map<String, Counter>`, and keys are `String`. `Integer` values are immutable, so mutating the original `Counter` state after creating the snapshot does not automatically change the published numbers. If the source is being modified concurrently, separate synchronization or a consistent snapshot mechanism is needed; `Map.copyOf` is not a thread-safe transaction over an entire object graph.

## 11. Common Mistakes

**Mistake 1 — "`Map.Entry` always has `setValue`, so an unmodifiable map can still be edited through an entry."**  
No. `setValue` is an **optional** operation. On entries of `Map.copyOf`, it is blocked with `UnsupportedOperationException`.

**Mistake 2 — "`snapshot.put` is blocked, yet `snapshot.entrySet().iterator().next().setValue` will succeed."**  
No. Every mapping update path through the returned API must uphold the snapshot's unmodifiable contract.

**Mistake 3 — "`Collections.unmodifiableMap(source)` is a snapshot copy."**  
No. It is a view of the source; when the source map changes, reads through the view can reflect the new mappings. However, entries in the view still cannot be used to write back through the view.

**Mistake 4 — "`Map.copyOf` always deep-copies values."**  
No. It stores references to existing key/value objects; if a value is mutable, state changes can be observed through the snapshot.

**Mistake 5 — "`new HashMap<>(snapshot)` makes mutable values independent."**  
No. It creates a new map structure, yet still shares the same value objects. If state isolation is required, you must copy the mutable elements, not just copy the map.

**Mistake 6 — "`Map.Entry.copyOf` is a Java 10 feature like `Map.copyOf`."**  
No. `Map.Entry.copyOf` was introduced in **Java 17**. When writing code targeting Java 10, do not use this API; you can use `Map.entry(k,v)` to create a standalone unmodifiable entry (Java 9+) if appropriate.

**Mistake 7 — "`Map.copyOf` allows `null` keys or values like `HashMap`."**  
No. `Map.copyOf` rejects `null` keys/values, throwing `NullPointerException`. Validate input data and choose how to represent missing state.

**Mistake 8 — "You can rely on the order of entries in `snapshot.entrySet()`."**  
No. `Map.copyOf` makes no commitment to iteration order. If an example or algorithm needs order, access by key or sort via a structure with an appropriate ordering contract.

**Mistake 9 — "An unmodifiable map guarantees thread safety for all mutable values."**  
No. Unmodifiable mappings and safety when multiple threads concurrently read/write value objects are different properties. Use immutable data design or synchronization mechanisms matching your requirements.

## 12. Self-Check Questions

**1. Given `Map<String,Integer> frozen = Map.copyOf(source);`. Does `frozen.entrySet().iterator().next().setValue(99)` compile? Does it run successfully?**

It **compiles**, because `Map.Entry` declares `setValue`. However, entries returned from an unmodifiable map **do not support** replacing values; calling it throws `UnsupportedOperationException`.

**2. Why can `HashMap.entrySet()` allow `setValue` while `Map.copyOf(...).entrySet()` does not?**

Writing through `setValue` depends on the implementation/backing map. Entries of a mutable `HashMap` support write-through during valid iteration; entries of `Map.copyOf` must preserve the unmodifiable map contract.

**3. If `source.put("An",20)` is modified after calling `Map.copyOf(source)` on a mutable `HashMap` source, does the snapshot change to `20`?**

No. The snapshot retains the mappings at creation time, not a view tracking later changes in the source.

**4. If using `Collections.unmodifiableMap(source)`, can you modify values through `view.entrySet()`?**

No. The unmodifiable view blocks changes through entries, yet the holder of `source` can still call `source.put(...)`, and the view will see the new mapping.

**5. Why can `frozen.get("visits").add(2)` succeed even though `entry.setValue(new Counter(...))` fails?**

The first statement mutates the **state of the referenced `Counter` object**, without replacing the mapping in the map. The second attempts to replace the value object bound to the key, violating the unmodifiable contract.

**6. How can you allow editing data without changing the old snapshot?**

Create a new mutable map, such as `new HashMap<>(snapshot)`, edit the new map's mappings, and then optionally call `Map.copyOf(newMap)` to publish a new snapshot. If mutable value objects must be isolated, deep-copy those values as well.

**7. How do `Map.entry(k,v)`, `Map.Entry.copyOf(e)`, and `new AbstractMap.SimpleEntry<>(k,v)` differ?**

The first two create standalone **unmodifiable** entries (`Map.Entry.copyOf` requires Java 17+). `SimpleEntry` creates a standalone **mutable** entry. They do not automatically write back to any map simply because the key–value pair matches.

**8. Why should you not keep an entry from `HashMap.entrySet()` long after modifying the original map?**

The `Map.Entry` contract only guarantees connection to the backing map during iteration and has restrictions once the map has been modified outside `setValue`. Do not treat that entry as a durable handle into the map.

## 13. Lesson Takeaways

1. **`Map.copyOf` (Java 10+) creates an unmodifiable map**, whose mappings cannot be changed via `put`, `replace`, **or `Map.Entry.setValue`**.
2. **`Map.Entry.setValue` is an optional operation**: existing on the interface does not mean every entry supports it.
3. Entries from a mutable `HashMap.entrySet()` can write through during valid iteration; entries from `Map.copyOf` cannot.
4. **`Collections.unmodifiableMap` is a view**, which also blocks `setValue` via entries yet reflects changes made through the source map.
5. **Unmodifiable mappings do not mean immutable values**: state of shared mutable value objects can still change.
6. When edits are needed, **create a mutable map copy**; when state isolation or safe data publication is needed, use defensive copies or immutable value objects.

**Applicable official references:**
- [Java SE 17 — `Map.copyOf(Map)` and Unmodifiable Maps](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)).
- [Java SE 17 — `Map.Entry.setValue(V)` and `Map.Entry.copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.Entry.html).
- [Java SE 17 — `Collections.unmodifiableMap(Map)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map)).
- [Java SE 17 — `AbstractMap.SimpleEntry`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/AbstractMap.SimpleEntry.html).
