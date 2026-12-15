# AbstractMap.SimpleEntry and Updating Values in Java

## 1. Why Is SimpleEntry Needed?

`java.util.AbstractMap.SimpleEntry<K, V>` is a `static` nested class of `AbstractMap` that implements `Map.Entry<K, V>`. Each instance holds a key–value pair. The value can be changed via `setValue(V newValue)`, whereas the key has no setter. The class was added in Java 6 and **remains supported in modern Java**, suitable when you need a standalone, updatable key–value pair.

**Immediate distinction to make:** `SimpleEntry` has no link to any `Map`, even when constructed using the constructor accepting a `Map.Entry`. Modifying a `SimpleEntry`'s value does not automatically update the source map. Conversely, modifying an entry while iterating `map.entrySet()` can update the map directly if the implementation supports it.

Lesson objectives:
- Construct `SimpleEntry` with generics and use `getKey()`, `getValue()`, `setValue()`.
- Know the exact return value of `setValue` and what does not change.
- Distinguish a `SimpleEntry` copy from an entry belonging to a map view.
- Understand `equals`, `hashCode`, mutability, and select appropriate modern APIs.

## 2. API to Know

```java
import java.util.AbstractMap;
import java.util.Map;

Map.Entry<String, Integer> entry =
        new AbstractMap.SimpleEntry<>("threshold", 10);
```

| Member | Behavior |
| --- | --- |
| `SimpleEntry(K key, V value)` | Creates an independent pair from key and value. |
| `SimpleEntry(Map.Entry<? extends K, ? extends V> entry)` | Creates a copy of the key/value pair at call time; not linked to any map. |
| `K getKey()` | Returns the key held since initialization. |
| `V getValue()` | Returns the entry's current value. |
| `V setValue(V newValue)` | Replaces the value and **returns the old value**. |
| `equals` / `hashCode` | Compares by key and value, adhering to the `Map.Entry` contract. |
| `toString()` | Returns a readable string such as `threshold=10`. |

The statement `V old = entry.setValue(next);` has two simultaneous effects: `old` holds the **value before the update**, while `entry.getValue()` returns the **new value**. `setValue` does not return the entry and does not modify the key. `K` and `V` are generic type parameters, so use `Integer` instead of the primitive type `int`.

`SimpleEntry` permits `null` for keys or values; calling `setValue(null)` is also valid. That does not mean every kind of `Map` accepts `null`.

## 3. Example: Updating Value and Retrieving the Old Value

Create file `SimpleEntryBasics.java`:

```java
import java.util.AbstractMap;

public class SimpleEntryBasics {
    public static void main(String[] args) {
        AbstractMap.SimpleEntry<String, Integer> quota =
                new AbstractMap.SimpleEntry<>("quota", 10);

        System.out.println(quota.getKey() + "=" + quota.getValue());

        Integer oldValue = quota.setValue(15);

        System.out.println("old=" + oldValue);
        System.out.println("new=" + quota.getValue());
        System.out.println("key=" + quota.getKey());
    }
}
```

Compile and run on JDK 17+:

```bash
javac SimpleEntryBasics.java
java SimpleEntryBasics
```

Output:

```text
quota=10
old=10
new=15
key=quota
```

Initially the pair has value `10`; after `setValue(15)`, the entry holds `15` while `oldValue` holds `10`. The key stays `"quota"` across both reads.

Case where the old value is `null`:

```java
AbstractMap.SimpleEntry<String, Integer> item =
        new AbstractMap.SimpleEntry<>("limit", null);
Integer previous = item.setValue(0); // previous == null
// item.getValue() == 0
```

This is an illustrative snippet meant inside a method or JShell, not a standalone program class.

## 4. SimpleEntry Does Not Update the Source Map

### 4.1. Copy Constructor Creates a Detached Entry

Create file `DetachedEntryDemo.java`:

```java
import java.util.AbstractMap;
import java.util.HashMap;
import java.util.Map;

public class DetachedEntryDemo {
    public static void main(String[] args) {
        Map<String, Integer> source = new HashMap<>();
        source.put("cpu", 10);

        Map.Entry<String, Integer> mapEntry =
                source.entrySet().iterator().next();
        AbstractMap.SimpleEntry<String, Integer> copy =
                new AbstractMap.SimpleEntry<>(mapEntry);

        copy.setValue(20);
        System.out.println("map=" + source.get("cpu")
                + ", entry=" + copy.getValue());

        source.put("cpu", 30);
        System.out.println("map=" + source.get("cpu")
                + ", entry=" + copy.getValue());
    }
}
```

```bash
javac DetachedEntryDemo.java
java DetachedEntryDemo
```

```text
map=10, entry=20
map=30, entry=20
```

Modifying `copy` does not touch `source`. Later `source.put("cpu", 30)` does not update `copy` either. The `SimpleEntry(existingEntry)` constructor only creates an **independent copy**.

Note that the copy is a **shallow copy**: Java copies references to the key and value without deep-cloning the objects' contents. If the value is an object with mutable state, the copy and the map may point to that same object. *Replacing the value with `setValue`* differs from *mutating the contents of the existing value object*.

### 4.2. Updating Mappings in a Map Using Map APIs

If the goal is to modify a populated map, typically use `put`, `replace`, `computeIfPresent`, or `replaceAll`. While directly iterating `entrySet()` of a mutable map, `entry.setValue` can also update the map.

Create file `UpdateMapDemo.java`:

```java
import java.util.LinkedHashMap;
import java.util.Map;

public class UpdateMapDemo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new LinkedHashMap<>();
        scores.put("An", 5);
        scores.put("Binh", 7);

        for (Map.Entry<String, Integer> entry : scores.entrySet()) {
            entry.setValue(entry.getValue() + 1);
        }

        System.out.println(scores);
    }
}
```

```bash
javac UpdateMapDemo.java
java UpdateMapDemo
```

```text
{An=6, Binh=8}
```

The entries in the loop belong to `scores`'s view, and `LinkedHashMap` supports updating values; therefore both real mappings change.

**Do not generalize this behavior to every `Map.Entry`.** Under Java's contract, `Map.Entry.setValue` is an optional operation: immutable entries may throw `UnsupportedOperationException`. For entries obtained by iterating `entrySet()`, the link to the map is guaranteed only during iteration; do not retain that entry for later use and assume it stays synchronized with the map. If the map is modified after obtaining the entry—other than via allowed `setValue` calls during iteration—the entry's behavior may be undefined.

### 4.3. Quick Selection Rules

- **Need to mutate a temporary standalone pair:** `new SimpleEntry<>(key, value)` and `setValue(...)`.
- **Need to edit a copy of a mapping:** `new SimpleEntry<>(someMapEntry)` and edit the copy.
- **Need to change data in a `Map`:** `map.put(key, value)`, `replace`, `computeIfPresent`, or update the entry inside an iteration loop if the map supports it.
- **Need a fixed read-only pair:** consider `Map.entry(key, value)` in Java 9+.

## 5. Application Example: Editable List of Key–Value Pairs

A processing pipeline may build a list of values awaiting transformation. When this list is not an actual map, `SimpleEntry` stores independent pairs and permits updating values in place.

Create file `PendingUpdatesDemo.java`:

```java
import java.util.AbstractMap;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class PendingUpdatesDemo {
    public static void main(String[] args) {
        List<Map.Entry<String, Integer>> pending = new ArrayList<>();
        pending.add(new AbstractMap.SimpleEntry<>("min", 2));
        pending.add(new AbstractMap.SimpleEntry<>("max", 8));

        for (Map.Entry<String, Integer> item : pending) {
            item.setValue(item.getValue() * 2);
        }

        for (Map.Entry<String, Integer> item : pending) {
            System.out.println(item.getKey() + "=" + item.getValue());
        }
    }
}
```

```bash
javac PendingUpdatesDemo.java
java PendingUpdatesDemo
```

```text
min=4
max=16
```

Each element is stored under the `Map.Entry` interface type but implemented by `SimpleEntry`, so `setValue` works. If the application only needs to read, prefer immutable data to avoid unintended mutations.

## 6. equals, hashCode, and the Impact of Mutable Values

Two `Map.Entry` instances are considered equal if both key and value are equal under `equals` (accounting for `null`); they do not need to be the same implementation class. An entry's `hashCode` combines the hashes of its key and value. Therefore, **changing the value can change `equals` and `hashCode`**.

Create file `EntryEqualityDemo.java`:

```java
import java.util.AbstractMap;
import java.util.Map;

public class EntryEqualityDemo {
    public static void main(String[] args) {
        var mutable = new AbstractMap.SimpleEntry<>("mode", "safe");
        Map.Entry<String, String> fixed = Map.entry("mode", "safe");

        System.out.println(mutable.equals(fixed));

        mutable.setValue("fast");
        System.out.println(mutable.equals(fixed));
    }
}
```

```bash
javac EntryEqualityDemo.java
java EntryEqualityDemo
```

```text
true
false
```

**Do not change a `SimpleEntry`'s value while it serves as a key in a `HashMap` or an element of a `HashSet`.** Hash-based structures rely on stable hashes while an element is in the collection; mutating the value can cause lookups/removals to behave unexpectedly. If a hash key type is needed, use an immutable representation.

## 7. Comparison with Alternatives Still Appropriate Today

| Case | Suitable API | Characteristics |
| --- | --- | --- |
| Standalone pair, value must be mutable | `AbstractMap.SimpleEntry<K,V>` | `setValue` replaces the value and returns the old value. |
| Standalone pair, value need not change | `AbstractMap.SimpleImmutableEntry<K,V>` | Does not support `setValue`. |
| Concise fixed pair in Java 9+ | `Map.entry(k, v)` | Immutable, disallows `null`, `setValue` throws `UnsupportedOperationException`. |
| Two or more fields with domain meaning | A `record` / class with clear field names | E.g., `record Price(String sku, int cents) {}`. |
| Replacing a mapping's value in a Map | `Map.put` / `replace` / `computeIfPresent` / `replaceAll` | Modifies the map under the implementation's constraints. |

`Map.entry` returns an unmodifiable entry; do not use it when `setValue` is needed. A map created with `Map.of(...)` likewise forbids modifying mappings. `SimpleEntry` can hold a `null` value, whereas `Map.entry` accepts neither `null` keys nor `null` values.

Do not treat `SimpleEntry` as a replacement for every two-field data structure: if each field carries distinct business meaning, a `record` or properly named class is usually easier to read and maintain.

## 8. Common Pitfalls

1. **Misunderstanding the return value.** `old = entry.setValue(newValue)` stores the *old value* in `old`; get the new value via `entry.getValue()`.
2. **Mistakenly thinking SimpleEntry is bound to a map.** Copying from `map.entrySet()` creates no live link; mutating the copy does not alter the map.
3. **Assuming every entry is modifiable.** The `Map.Entry` interface lets implementations reject `setValue`; verify the entry type and map mutability.
4. **Trying to change the key.** `SimpleEntry` has no `setKey`. Create a new entry; if managing a map, replace the mapping via the map's API.
5. **Changing the value after inserting into a HashSet/HashMap as a key.** Changing `hashCode` breaks expected behavior in hash-based structures.
6. **Confusing shallow copy with deep copy.** Mutable values are copied by reference, not cloned.
7. **Using it as thread-safe data.** `SimpleEntry` itself provides no synchronization. If multiple threads read/write the same entry, proper synchronization or another data structure is required.
8. **Putting `null` without a convention.** `SimpleEntry` allows `null`, but permitting it should be an explicit design decision.

## 9. Self-Check Questions

**1.** Given `new SimpleEntry<>("size", 3)`, after `int before = entry.setValue(5)`, what are `before` and `entry.getValue()`?

**Answer:** `before == 3` and `entry.getValue() == 5`.

**2.** You create a `SimpleEntry` from `map.entrySet().iterator().next()`, then call `copy.setValue(100)`. Does the source map change automatically?

**Answer:** No. `copy` is an independent entry. Update the map using `Map` APIs or through a map-view entry when supported.

**3.** Need a fixed `("port", 8080)` pair in Java 17+, with no `null` used. Which API can you choose?

**Answer:** `Map.entry("port", 8080)`; do not call `setValue` on that entry.

## 10. Official References

- [Oracle API — AbstractMap.SimpleEntry](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/AbstractMap.SimpleEntry.html): constructors, `setValue`, `equals`, and map independence.
- [Oracle API — Map.Entry](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.Entry.html): `Map.Entry` contract, `entrySet()` binding limits, optional `setValue` operation.
- [Oracle API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): mapping update operations and `Map.entry`.
