# `SimpleImmutableEntry` and the Limits of Shallow Immutability in Java

`AbstractMap.SimpleImmutableEntry<K, V>` is a way to represent **a key–value pair with fixed references** in the Java Collections Framework. This API dates back to Java 6 and **remains supported in current JDKs**. The most important point: you cannot replace the key or reassign the value reference through `SimpleImmutableEntry`, yet **the objects that the key or value points to can still mutate**. Thus, the word “Immutable” does not mean deep immutability.

The examples use Java 17+ to study the original API while also applying modern methods that are useful today.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Create and use `SimpleImmutableEntry`; understand `getKey()`, `getValue()`, `setValue()`, `equals()`, and `hashCode()`.
2. Distinguish a standalone `Map.Entry` from an entry belonging to `map.entrySet()`.
3. Explain why a key–value pair that “cannot be reassigned” can still observe data mutations.
4. Create proper snapshots via **defensive copying** and compare with `Map.entry`, `Map.Entry.copyOf`, and `Map.ofEntries`.
5. Avoid bugs involving mutable keys, hash codes, state leaks, and cross-thread data sharing.

## 2. What Is `SimpleImmutableEntry` Really?

It is a `public static` nested class of `java.util.AbstractMap` implementing `Map.Entry<K, V>` and `Serializable`. There are two common constructors:

```java
new AbstractMap.SimpleImmutableEntry<>("language", "Java");
new AbstractMap.SimpleImmutableEntry<>(existingEntry);
```

The first constructor holds the received key and value **references**. The second reads `getKey()` and `getValue()` from an existing entry and stores those corresponding references; it **does not create a deep copy** of the inner objects. For instances created directly from this class, there is no live link to any `Map`.

| API / Property | Behavior to remember |
| --- | --- |
| `getKey()`, `getValue()` | Returns the key/value; if a reference type, returns the **exact stored reference**. |
| `setValue(newValue)` | **Always throws `UnsupportedOperationException`** in `SimpleImmutableEntry`'s implementation. |
| `equals(Object)` | Two `Map.Entry` instances are equal if their keys are equal and their values are equal by `equals`; same implementation class is not required. |
| `hashCode()` | Follows `Map.Entry` contract: key hash XOR value hash, treating `null` as 0. |
| `toString()` | Representation in `key=value` form. |
| `null` | `SimpleImmutableEntry` constructors accept `null` keys or values. |
| `Serializable` | The class implements `Serializable`; successful serialization also depends on the entire key/value object graph. |

Exact API note: `SimpleImmutableEntry` **is not a `final` class**. Objects instantiated directly from this class disallow reassigning references through its methods; however, a subclass could provide different behavior. When designing API contracts, do not assume every object declared as `SimpleImmutableEntry` is deeply immutable or necessarily shares the exact behavior of a direct instance.

### Standalone Entry vs. Map Entry

- `new SimpleImmutableEntry<>(k, v)` creates a standalone data pair; updating the mapping in an original `Map` later **does not change the references** inside this entry.
- `new SimpleImmutableEntry<>(mapEntry)` captures a snapshot **of the two references at creation time**; it does not continue reading directly from the map.
- An entry obtained while iterating `map.entrySet()` may be backed by the underlying map. Depending on implementation and context, `setValue` may update the map. Do not assume every `Map.Entry` is independent or supports `setValue`.
- If underlying data can mutate concurrently, capturing one entry pair **does not turn reading multiple elements into a consistent snapshot of the whole map**.

## 3. Runnable Example: Snapshot of One Mapping

Create file `EntrySnapshotDemo.java`:

```java
import java.util.AbstractMap;
import java.util.HashMap;
import java.util.Map;

public class EntrySnapshotDemo {
    public static void main(String[] args) {
        Map<String, Integer> config = new HashMap<>();
        config.put("timeout", 30);

        Map.Entry<String, Integer> snapshot =
                new AbstractMap.SimpleImmutableEntry<>(
                        "timeout", config.get("timeout"));

        config.put("timeout", 60);

        System.out.println("map=" + config.get("timeout"));
        System.out.println("snapshot=" + snapshot);
        System.out.println("same mapping="
                + snapshot.equals(Map.entry("timeout", 30)));

        try {
            snapshot.setValue(90);
        } catch (UnsupportedOperationException ex) {
            System.out.println("setValue=blocked");
        }
    }
}
```

Compile and run:

```bash
javac EntrySnapshotDemo.java
java EntrySnapshotDemo
```

Exact output:

```text
map=60
snapshot=timeout=30
same mapping=true
setValue=blocked
```

**Why?** `snapshot` stores a reference to the `Integer` holding 30. The subsequent `config.put` replaces the mapping in the map without modifying the standalone entry. `Integer` has unmodifiable contents, making this a stable snapshot example. `equals` returns `true` even though the other object was created with `Map.entry`, because both represent the same mapping.

This **does not** prove that for all `K`/`V` types, `SimpleImmutableEntry` will preserve observable state afterward.

## 4. “Shallow Immutability” Is the Most Important Limitation

Suppose an entry holds an `ArrayList`. It prevents assigning another `List` via `setValue`, yet still returns the existing list via `getValue`. Both creator and consumer of the entry can mutate the **exact same object**.

Create file `ShallowEntryDemo.java`:

```java
import java.util.AbstractMap;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class ShallowEntryDemo {
    public static void main(String[] args) {
        List<String> tags = new ArrayList<>(List.of("core"));

        Map.Entry<String, List<String>> entry =
                new AbstractMap.SimpleImmutableEntry<>("module", tags);

        tags.add("security");
        System.out.println("after source change=" + entry.getValue());

        entry.getValue().add("java");
        System.out.println("source after entry change=" + tags);

        try {
            entry.setValue(List.of("replacement"));
        } catch (UnsupportedOperationException ex) {
            System.out.println("setValue=blocked");
        }
    }
}
```

Run:

```bash
javac ShallowEntryDemo.java
java ShallowEntryDemo
```

Exact output:

```text
after source change=[core, security]
source after entry change=[core, security, java]
setValue=blocked
```

These are three distinct phenomena:

1. `tags.add("security")` mutates the contents of the referenced object; `entry.getValue()` sees that change.
2. `entry.getValue().add("java")` directly mutates the shared object; the `tags` variable also sees the change.
3. `entry.setValue(...)` attempts to replace the value reference, so it is blocked.

**Keys face the same problem.** If a key is a `List` or an object whose `equals/hashCode` depends on mutable fields, changing the key's contents changes the entry's `equals` and `hashCode` results. When the entry or key is used in a `HashSet`/`HashMap`, this can break stable lookup assumptions. For content-based keys, prefer immutable data and never mutate it after placing it in a hash structure.

### Three Layers to Distinguish

- **Cannot reassign reference (unmodifiable entry):** direct `SimpleImmutableEntry` forbids `setValue`; the key also has no setter.
- **Shallow immutability:** the pair of references is fixed, but the state of the referenced objects can still change.
- **Immutability of the entire data graph:** every related piece of data must be designed immutable, properly copied, or have clear ownership management. Using `SimpleImmutableEntry` alone is **insufficient** to achieve this.

Wrapping a list in `Collections.unmodifiableList(source)` only creates a **view disallowing edits through the wrapper**, without locking the source: mutating `source` can still show up through the view. That is not an independent snapshot.

## 5. Creating a Safe Snapshot with Defensive Copying

For `List<String>`, an appropriate approach is taking a copy of the list at the API boundary, then storing an unmodifiable list in the entry. The example below uses `List.copyOf` (Java 10+) and `String`, whose contents cannot change.

Create file `DefensiveEntryDemo.java`:

```java
import java.util.AbstractMap;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class DefensiveEntryDemo {
    static Map.Entry<String, List<String>> snapshot(
            String key, List<String> source) {
        return new AbstractMap.SimpleImmutableEntry<>(
                key, List.copyOf(source));
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("read"));
        Map.Entry<String, List<String>> safe =
                snapshot("permissions", source);

        source.add("write");
        System.out.println("snapshot=" + safe.getValue());

        try {
            safe.getValue().add("delete");
        } catch (UnsupportedOperationException ex) {
            System.out.println("value=unmodifiable");
        }

        System.out.println("source=" + source);
    }
}
```

Run:

```bash
javac DefensiveEntryDemo.java
java DefensiveEntryDemo
```

Exact output:

```text
snapshot=[read]
value=unmodifiable
source=[read, write]
```

`List.copyOf(source)` creates an unmodifiable list and, when the source is a mutable `ArrayList` as here, decouples the list structure from the source. Subsequent `source.add` does not affect `safe.getValue()`. Attempting `add` on the list inside the entry is also blocked.

**Limitations of this approach:**

- `List.copyOf` **rejects `null` elements**. Choose an appropriate data policy before copying.
- `List.copyOf` does not clone individual elements. With `List<MutableObject>`, the new list keeps the **same element references**; mutations to individual element states still leak through.
- If the key is also a mutable object, treat the key similarly: create an immutable representation or defensive copy for the key.
- With nested structures (`List<List<T>>`, object trees, maps containing DTOs with setters, etc.), decide explicitly which layers of data must be copied or converted to immutable types.
- Holding references via `SimpleImmutableEntry` does not automatically provide synchronization or safety when multiple threads concurrently read/write a mutable object.

### When Is a Record More Useful Than a Key–Value Pair?

If two values carry domain meaning, a type with clear field names is usually more readable than `getKey()`/`getValue()`. The illustrative snippet below is a **member code snippet**, suitable inside a Java 17+ class:

```java
record AccessPolicy(String role, List<String> permissions) {
    AccessPolicy {
        permissions = List.copyOf(permissions);
    }
}
```

The constructor performs a defensive copy so the permission list contents cannot be modified through an external alias, provided each element is an immutable `String`. The `record` keyword itself **does not deep-copy** mutable components; without `List.copyOf`, a record suffers from the same shallow immutability issue.

## 6. Modern Alternatives: Choosing the Right Tool for the Purpose

| Option | Since Java | Characteristics | When to use |
| --- | --- | --- | --- |
| `new AbstractMap.SimpleImmutableEntry<>(k, v)` | 6 | Standalone entry, `setValue` blocked, accepts `null`, `Serializable`; referenced data remains shallow. | Need a standalone `Map.Entry`, possibly needing `null` or a contract for a concrete implementation type. |
| `Map.entry(k, v)` | 9 | Creates an unmodifiable entry, **rejects `null`**, not `Serializable`; value-based object. | Writing concise key–value pairs, especially when preparing arguments for `Map.ofEntries`. |
| `Map.Entry.copyOf(entry)` | 17 | Creates an equivalent standalone entry, rejects `null` for entry/key/value; may reuse a suitable input entry. | Detaching a mapping from a map-obtained entry without retaining its implementation type. |
| `Map.of(k, v)` / `Map.ofEntries(...)` | 9 | Creates a **map forbidding additions, removals, edits**, rejects `null` keys/values; still does not deep-clone mutable data. | Need a whole unmodifiable map rather than a single entry. |
| `Map.copyOf(existingMap)` | 10 | Creates an unmodifiable map from existing mappings, rejects `null`; does not deep-copy keys/values. | Need a snapshot of the map structure with compliant elements. |
| `new AbstractMap.SimpleEntry<>(k, v)` | 6 | Standalone entry that **permits `setValue`**. | Truly need to replace the value reference in a standalone pair. |

Some easily overlooked differences:

- `Map.entry` and `Map.Entry.copyOf` return unmodifiable entries, yet **still only hold references** to keys/values; they do not cure mutable objects.
- `Map.ofEntries` extracts keys/values from the entries to build the map; the resulting map **does not store the input entry objects themselves**. Mutating a passed-in `SimpleEntry` does not mutate the map.
- Do not use `Map.entry` if data may be `null`; `SimpleImmutableEntry` permits `null`, whereas the modern map factories above generally forbid it.
- When snapshotting `entrySet()`, you can use `map.entrySet().stream().map(Map.Entry::copyOf).toList()` in Java 17+ to detach **mappings** from the source map. Mutable keys/values inside remain shared; snapshotting a map undergoing concurrent modifications still requires its own synchronization/consistency strategy.
- Do not rely on the **identity** of `Map.entry` objects (e.g., `==`, `synchronized(entry)`) because the API specifies them as value-based objects.

## 7. `equals`, `hashCode`, and Practical Consequences

Under the `Map.Entry` contract, comparing mapping pairs relies on `equals` of **both key and value**; the hash formula is:

```text
entryHash = (key == null ? 0 : key.hashCode())
          ^ (value == null ? 0 : value.hashCode())
```

The `^` symbol is integer bitwise XOR. Benefit: entries from different implementations can still be equal if they share the same mapping. Downside: when mutable contents of a key or value affect `hashCode`, the entry's own hash can also change even though `setValue` was never called.

Example situation to avoid: placing a `SimpleImmutableEntry<List<String>, Integer>` with an `ArrayList` key into a `HashSet` and then mutating elements of the key. `ArrayList.hashCode()` depends on contents, so the hash structure may fail to locate the element in its expected bucket. Do not rely on `contains` or `remove` results after this kind of mutation.

Proper practice: if you need to use an entry as an element in a `HashSet` or a key in a `HashMap`, keep all data participating in `equals/hashCode` stable for the entire duration of storage.

## 8. API Design Checklist

Before returning a `SimpleImmutableEntry` from a method or storing it in a collection, self-check:

1. **Purpose:** do you need a standalone `Map.Entry` pair, an unmodifiable `Map`, or a `record` with clearer field names?
2. **Data types:** are key and value immutable like `String`, `Integer`, `LocalDate`, or mutable like `List`, `Map`, arrays, DTOs with setters?
3. **Copying:** are there aliases from the caller or elsewhere that might mutate the data after the entry is created? If so, perform defensive copying at the proper boundary.
4. **Nested elements:** is copying the container sufficient, or are elements inside still mutable?
5. **Hash/equality:** can data change while the entry resides in a hash-based structure?
6. **Concurrency:** are threads sharing mutable objects? If so, design synchronization and data ownership rather than relying on the class name.
7. **Null/serialization:** are `null` values or Java serialization required? Pick constructor/factory according to actual contract rather than guessing.
8. **Origin of the entry:** did the entry come from `entrySet()` or get created independently? Do you need a snapshot to drop dependence on the backing map?

## 9. Common Mistakes and Fixes

**Mistake 1 – “`setValue` is blocked, so `getValue()` is safe too.”** False if the value is a mutable type. Reading/writing fields or adding elements to the value is still possible. **Fix:** use immutable values, proper defensive copying, or an explicit ownership contract.

**Mistake 2 – “`new SimpleImmutableEntry<>(existingEntry)` is a deep copy.”** False: it only captures two references. **Fix:** copy keys/values yourself, especially nested object graphs.

**Mistake 3 – “Any `Map.Entry` supports `setValue`.”** False: `setValue` is an optional operation and some entries are not attached to a map. **Fix:** only call it when the specific entry's contract permits it.

**Mistake 4 – “A standalone entry is a read-only map.”** False: an entry is only a single pair; `SimpleImmutableEntry` does not contain a whole map. **Fix:** use `Map.of`/`Map.ofEntries`/`Map.copyOf` for an unmodifiable map.

**Mistake 5 – “`record`, `List.copyOf`, or `Map.copyOf` automatically guarantee deep immutability.”** False when internal elements hold mutable state. **Fix:** design an immutable domain model, copy at each necessary level, and test aliasing scenarios.

**Mistake 6 – “An entry with fixed references is inherently thread-safe.”** False if the referenced objects mutate concurrently. **Fix:** share immutable object graphs, appropriate immutable snapshots, or synchronize according to the processing model.

## 10. Knowledge Self-Check

**Question 1.** Create `var x = new AbstractMap.SimpleImmutableEntry<>("k", new ArrayList<>(List.of("a")));`. Will `x.setValue(new ArrayList<>())` work? What about `x.getValue().add("b")`?

**Answer:** `setValue` throws `UnsupportedOperationException`; `add` succeeds because the initial value is a mutable `ArrayList`. Afterward, `x.getValue()` contains `["a", "b"]`.

**Question 2.** Why does `new SimpleImmutableEntry<>(entryFromMap)` not automatically create a deeply immutable snapshot?

**Answer:** the constructor only retains the `getKey()/getValue()` references at call time. It detaches from the original map's mapping, but referenced mutable objects remain shared and can still change.

**Question 3.** If you need to return a permission list as a key–value pair and want callers unable to modify either the list structure or the permissions, how should you handle it?

**Answer:** with permissions represented as `String`, use `List.copyOf(source)` for the value, choose an immutable key, and then create the entry. With mutable element objects, you must create immutable representations or copy each element appropriately; copying the list alone is not enough.

## Official References

- [`AbstractMap.SimpleImmutableEntry` — JDK 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/AbstractMap.SimpleImmutableEntry.html)
- [`Map.Entry` — JDK 25 API, including `copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.Entry.html)
- [`Map` — JDK 26 API, `entry`, `ofEntries`, `copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html)
- [Creating Unmodifiable Lists, Sets, and Maps — Oracle](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html)

**Takeaway:** `SimpleImmutableEntry` fixes the **pair of references** in a direct instance; it does not automatically freeze the state of referenced objects. Snapshot quality depends on immutability and proper copying of **both the key and the value**.
