# Iteration Order and Limits on Preserving Source Ordering Properties When Using `Map.copyOf` (Java 10+)

## 1. Objective and Key Takeaway

`Map.copyOf(Map<? extends K, ? extends V> source)`, available since **Java 10**, creates an **unmodifiable** `Map<K,V>` containing the key–value mappings of the source map at the time of copying. However, **the API does not commit to preserving the iteration order of the source map**. Even when the source is a `TreeMap` sorted by a comparator, or a `LinkedHashMap` iterating in insertion order, `Map.copyOf` **does not guarantee** that the result iterates in that order.

```java
var source = new java.util.TreeMap<String, Integer>();
source.put("B", 2);
source.put("A", 1);
source.put("C", 3);

var copied = java.util.Map.copyOf(source);
System.out.println(copied.size());          // 3
System.out.println(copied.get("B"));       // 2

// Do NOT assume copied.keySet() will iterate as [A, B, C].
```

**Most important point:** `Map.copyOf` preserves **mapping content** under the `Map` contract; it is **not** a tool for preserving the **sort order** or **comparator** of a source `SortedMap`. Running on one JDK version and seeing the result "appear still sorted" does not create a contract that an application can rely on.

After this lesson, you will:

- Distinguish **iteration order** (encounter/iteration order), **key sorting**, **insertion order**, and **mapping content**.
- Know what `Map.copyOf` preserves and does not preserve.
- Understand the consequences when the source is a `TreeMap`, `SortedMap`, `NavigableMap`, `LinkedHashMap`, or `HashMap`.
- Choose how to create an **unmodifiable snapshot that preserves a comparator or insertion order**.
- Display or export ordered data deterministically without depending on the order of `Map.copyOf`.
- Watch out for pitfalls regarding `TreeMap` constructor overloads, comparators inconsistent with `equals`, `null`, aliasing, and mutable values.
- Compile/run a Java 17+ example whose stdout does not depend on JDK implementation details.

This lesson uses only Java rules that remain in effect. The core APIs work on Java 17 and modern Java versions.

## 2. What is the "iteration order of a map"?

The iteration order of a map is the sequence in which the iterators of its collection views—such as `keySet()`, `values()`, or `entrySet()`—return elements. That order may be **guaranteed** or **not guaranteed** by an implementation.

Example:

```java
for (var entry : map.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

Assume `map` has been declared. Which line is printed first depends on **the ordering contract of the specific implementation**, not just on whether `map` has the same mappings.

Three distinct situations:

- **Sorted by key:** `TreeMap` iterates according to the keys' natural ordering or a supplied `Comparator`.
- **Insertion order:** `LinkedHashMap` by default preserves the order in which keys were first inserted, unless configured or operated under a different ordering mode.
- **No order guaranteed:** `HashMap` does not promise a stable iteration order; maps from `Map.of`, `Map.ofEntries`, and `Map.copyOf` also do not commit to an iteration order.

`Map` has a content contract (`size`, `get`, `containsKey`, `equals`, `entrySet`), but **equality of mappings does not imply equality of iteration order**.

### Two maps can be `equals` yet have different orders

```java
var insertion = new java.util.LinkedHashMap<String, Integer>();
insertion.put("C", 3);
insertion.put("A", 1);
insertion.put("B", 2);

var sorted = new java.util.TreeMap<String, Integer>(insertion);

System.out.println(insertion.equals(sorted)); // true
System.out.println(insertion.keySet());        // [C, A, B]
System.out.println(sorted.keySet());           // [A, B, C]
```

`Map.equals` checks **key–value mappings**, and does not treat iteration order as a criterion. This explains why checking `Map.copyOf(source).equals(source)` can succeed even if the iteration order is completely different.

## 3. Current Contract of `Map.copyOf`

Signature:

```java
static <K, V> Map<K, V> copyOf(Map<? extends K, ? extends V> map)
```

According to the `java.util.Map` documentation, `Map.copyOf`:

1. Returns a map that **disallows adding, removing, or updating mappings** through its own API. For example, `put`, `remove`, `clear`, and `replace` are unsupported.
2. Takes the **current mappings in the source** at the time of the call. If the source changes its mappings afterward, the copy does not reflect those changes.
3. Does not accept `null` as the source argument, a key, or a value: invalid calls may throw `NullPointerException`.
4. **Does not commit to an iteration order** of the mappings, and that order may change.
5. Does not guarantee creating a new object when the source is already an unmodifiable map; the implementation may reuse the object.
6. Does not deep-copy mutable key/value objects: those may still be shared references.

**Do not infer further** that `Map.copyOf` has a specific sorting algorithm, always uses `HashMap`, always has a randomized order, or is guaranteed to scramble the source's order. The API simply **makes no promise about order**.

### Distinguishing "no guarantee" from "guaranteed to lose order"

When a copy appears to iterate in the same order as the source in the current run, that **can happen**. However, changing the JDK, element count, keys, or runtime conditions can produce a different order. Therefore, the accurate statement is:

> `Map.copyOf` **does not guarantee preservation of the source map's order**.

Do not state as an absolute rule that it **always** changes the order, because that is not what the API contract asserts.

## 4. `TreeMap` or `SortedMap` sources: sorted-map properties are not preserved

`TreeMap<K,V>` implements `NavigableMap`/`SortedMap` and maintains key order according to:

- **Natural ordering** when no comparator is provided; or
- A `Comparator<? super K>` specified by the caller.

Example of a `TreeMap` in reverse alphabetical order:

```java
java.util.SortedMap<String, Integer> source =
        new java.util.TreeMap<>(java.util.Comparator.reverseOrder());
source.put("A", 1);
source.put("C", 3);
source.put("B", 2);

System.out.println(source.keySet()); // [C, B, A]
```

If copied via:

```java
var copied = java.util.Map.copyOf(source);
```

then the static type of `copied` is `Map<String,Integer>`, not `SortedMap<String,Integer>`. You cannot rely on `copied.firstKey()` or `copied.comparator()`: those methods **do not belong to the `Map` interface**. Do not cast to `SortedMap` just because the source was a `TreeMap`; `Map.copyOf` does not guarantee that the result implements `SortedMap`.

**The mapping contents are still preserved** (e.g., `copied.get("A") == 1`), but:

- There is no longer the **`[C, B, A]` iteration-order contract** of `source`.
- There is no longer the **comparator contract** provided by `SortedMap`.
- There is no ordered query interface such as `firstKey`, `lastKey`, `headMap`, or `subMap` on the `Map` return type.
- You must not assume that the copy's iterator, `forEach`, or `toString()` reflects key order.

This is an **important limitation of `Map.copyOf`** when code relies on a sorted map.

## 5. `LinkedHashMap` sources: insertion order is not preserved either

An ordinary `LinkedHashMap` iterates in key insertion order:

```java
var source = new java.util.LinkedHashMap<String, Integer>();
source.put("C", 3);
source.put("A", 1);
source.put("B", 2);

System.out.println(source.keySet()); // [C, A, B]
```

However:

```java
var copy = java.util.Map.copyOf(source);
// Do NOT assert copy.keySet().toString().equals("[C, A, B]").
```

`Map.copyOf` does not carry over the "iterate in insertion order" contract, even though it carries over the exact three mappings. This can affect:

- CSV/JSON export or report generation when column/row order relies on iteration order.
- User interfaces intending to display items in entry order.
- Tests comparing `map.toString()` strings.
- Computations or tasks where an algorithm intentionally processes records in a before–after order.

**Check:** if code only calls `get(key)` and does not depend on iteration order, `Map.copyOf` can be a very good choice. If order is part of product behavior, a solution with an explicit ordering contract is needed.

## 6. `HashMap` sources: already has no fixed order

`HashMap` does not guarantee an iteration order. Calling `Map.copyOf(hashMap)` does not create a guaranteed iteration order either.

```java
var source = new java.util.HashMap<String, Integer>();
source.put("B", 2);
source.put("A", 1);

var copy = java.util.Map.copyOf(source);
System.out.println(copy.size());  // 2
System.out.println(copy.get("A")); // 1
```

Do not infer:

- Because `HashMap` currently prints `[A, B]`, `Map.copyOf` will print that way.
- Because `Map.copyOf` "copies", it preserves each entry's iterator position.
- Because the orders matched in a single test run, the program can rely on that order as business data.

If a new order is needed, **explicitly decide** whether to sort by key or preserve the sequence of a source with a reliable encounter order.

## 7. Comparison Table of Options

| Option | Can mappings be modified through returned reference? | Preserves a contracted iteration order? | Do later source modifications affect the result? |
| --- | --- | --- | --- |
| `Map.copyOf(source)` | No | **No** | Does not affect the mapping set; mutable key/value objects are a separate matter |
| `Collections.unmodifiableMap(source)` | Not through the view | Follows the order of the **backing map** at iteration time | **Yes**, because it is a live view |
| `Collections.unmodifiableMap(new LinkedHashMap<>(source))` | Not through the view | **Yes**, in the entry iteration order when creating the `LinkedHashMap` copy | Does not affect mappings if the backing copy is not exposed |
| `Collections.unmodifiableSortedMap(new TreeMap<>(sortedSource))` | Not through the view | **Yes**, according to the source `SortedMap`'s comparator if the right constructor is chosen | Does not affect mappings if the backing copy is not exposed |
| `Collections.unmodifiableNavigableMap(new TreeMap<>(sortedSource))` | Not through the view | **Yes**, along with `NavigableMap` navigation APIs | Does not affect mappings if the backing copy is not exposed |
| `new TreeMap<>(source)` | **Yes** | Sorted by natural ordering or comparator depending on constructor | Does not affect mappings in the copy; this is a mutable map |
| `new LinkedHashMap<>(source)` | **Yes** | Follows iteration order during copying; typically preserves insertion order from a source `LinkedHashMap` | Does not affect mappings in the copy; this is a mutable map |

The table refers to **mapping membership**. If values are `StringBuilder`, mutable entities/beans, or keys contain mutable fields, mutating object state through aliases can still alter the data observed in copy/view results.

## 8. Need an unmodifiable snapshot **and** to keep the comparator? Use a `TreeMap` copy + wrapper

If business requirements demand:

1. Retaining mappings at a point in time;
2. Preventing callers from adding/removing/replacing mappings;
3. Iterating according to the **exact comparator** of the source `SortedMap`;

then you can create an **independent `TreeMap` copy** and wrap it with `Collections.unmodifiableSortedMap`.

```java
static <K, V> java.util.SortedMap<K, V> sortedSnapshot(
        java.util.SortedMap<K, V> source) {
    var copy = new java.util.TreeMap<K, V>(source);
    return java.util.Collections.unmodifiableSortedMap(copy);
}
```

This is an **illustrative method placed inside a Java class**; a full runnable version is verified in section 13.

**Why does it work?**

- `new TreeMap<K,V>(source)` with an argument statically typed as `SortedMap` selects the `TreeMap(SortedMap)` constructor, retaining the **source's comparator** (or natural ordering if the comparator is `null`), and copies the mappings.
- `Collections.unmodifiableSortedMap(copy)` returns a view that prevents callers from modifying through the returned reference, while providing `SortedMap` methods such as `comparator()`, `firstKey()`, and `lastKey()`.
- `copy` is a local variable that is **not returned or leaked outside**. When `source` changes structure later, the returned result keeps the copied mappings.
- The wrapper is a **view of `copy`**, not some mysterious "deep immutable" type. If anyone still holds a reference to `copy`, they can mutate it; that is why the backing copy must not be leaked.

For `lowerEntry`, `ceilingKey`, `descendingMap`, or navigation APIs, you can wrap with `Collections.unmodifiableNavigableMap`:

```java
static <K, V> java.util.NavigableMap<K, V> navigableSnapshot(
        java.util.SortedMap<K, V> source) {
    var copy = new java.util.TreeMap<K, V>(source);
    return java.util.Collections.unmodifiableNavigableMap(copy);
}
```

**Do not use `Map.copyOf` in place of these two wrappers** if the comparator and `SortedMap`/`NavigableMap` APIs are part of the contract.

### Comparison with a live view

```java
var view = java.util.Collections.unmodifiableSortedMap(source);
```

`view` preserves `source`'s sortedness and blocks direct edits through the view, yet **does not create a snapshot**: if other code mutates `source`, the view reflects those changes. The right approach depends on whether you need a **live view** or a **snapshot**.

## 9. `TreeMap` constructor overload trap: `Map` and `SortedMap` are two different constructors

`TreeMap` has two related constructors:

```java
new TreeMap<K, V>(Map<? extends K, ? extends V> source)
new TreeMap<K, V>(SortedMap<K, ? extends V> source)
```

They are **not synonymous**:

- The constructor taking `Map` creates a `TreeMap` sorted by the **natural ordering of keys**, without automatically taking the source's custom comparator.
- The constructor taking `SortedMap` copies the mappings and uses the **exact order/comparator** of the source `SortedMap`.

Example:

```java
java.util.SortedMap<String, Integer> descending =
        new java.util.TreeMap<>(java.util.Comparator.reverseOrder());
descending.put("A", 1);
descending.put("B", 2);

// Preserves reverse comparator:
var sameOrder = new java.util.TreeMap<String, Integer>(descending);
System.out.println(sameOrder.firstKey()); // B

// If the variable is only declared as Map, the Map constructor uses natural order:
java.util.Map<String, Integer> asMap = descending;
var naturalOrder = new java.util.TreeMap<String, Integer>(asMap);
System.out.println(naturalOrder.firstKey()); // A
```

**The static type of the argument at the call site** determines which overload is selected; do not conclude solely from the runtime class of `descending`.

If the input data is only typed as `Map` and you want to use a specific comparator, pass the comparator explicitly:

```java
var copied = new java.util.TreeMap<String, Integer>(
        java.util.Comparator.reverseOrder());
copied.putAll(asMap);
```

In that case, the caller is responsible for choosing a comparator appropriate for the key domain and business requirements.

## 10. Need to keep insertion order? Copy to `LinkedHashMap` then wrap

If the source has a reliable encounter order, especially a default `LinkedHashMap`, you can create an independent snapshot:

```java
static <K, V> java.util.Map<K, V> insertionOrderSnapshot(
        java.util.Map<K, V> source) {
    var copy = new java.util.LinkedHashMap<K, V>(source);
    return java.util.Collections.unmodifiableMap(copy);
}
```

Example:

```java
var original = new java.util.LinkedHashMap<String, Integer>();
original.put("C", 3);
original.put("A", 1);
original.put("B", 2);

var snapshot = insertionOrderSnapshot(original);
System.out.println(snapshot.keySet()); // [C, A, B]
```

**Limitation:** the `LinkedHashMap` constructor takes a `Map` and iterates over that `Map`'s entries; it preserves the **order observed at copy time**, rather than "recovering" historical insertion order from a `HashMap` that has no ordering contract. If the source does not guarantee order, the copy may iterate stably in the order it happened to obtain, but that initial order **is not a reliable business order**.

If a different encounter order is needed (such as chronological before–after priority), you must define the rule and sort the data beforehand or record it in an appropriately ordered structure.

### Why not just use `Collections.unmodifiableMap(original)`?

`Collections.unmodifiableMap(original)` is a **live view**. If `original.put("D", 4)` is called afterward, the view will reflect the `D` mapping. When you need a snapshot of both order and content at the current moment, **copy first, wrap second** is the key difference.

## 11. Only need ordered output, not an ordered map itself?

When you already have `Map.copyOf(source)` and the goal is simply **printing**, **exporting reports**, or **displaying** in a deterministic order, you can produce a sorted entry stream:

```java
var copy = java.util.Map.copyOf(source);

var lines = copy.entrySet().stream()
        .sorted(java.util.Map.Entry.comparingByKey())
        .map(e -> e.getKey() + "=" + e.getValue())
        .toList();

System.out.println(lines);
```

This is an illustrative snippet with `source` as `Map<String,Integer>` and `String` keys having natural ordering. The result `lines` is ordered by key, **independent of** `copy`'s iterator. `Stream.toList()` exists since Java 16; this example targets Java 17+.

If keys do not have natural ordering or you want a custom comparator:

```java
var lines = copy.entrySet().stream()
        .sorted(java.util.Map.Entry.comparingByKey(
                java.util.Comparator.reverseOrder()))
        .map(e -> e.getKey() + "=" + e.getValue())
        .toList();
```

This approach **only sorts the result when reading**; it does not turn `copy` into a `SortedMap` and does not guarantee that `copy.entrySet().iterator()` is sorted. For frequent ordered queries and key-range operations, a `SortedMap` snapshot is more suitable.

### Watch out for non-comparable keys

Natural `Map.Entry.comparingByKey()` requires keys with an appropriate `Comparable`. If keys are a class without natural ordering, supply an explicit, public comparator to avoid `ClassCastException` at runtime.

## 12. Other Limitations When Preserving Data and Order

### 12.1. `null` is not accepted by `Map.copyOf`

```java
var source = new java.util.HashMap<String, Integer>();
source.put("A", null);

// Map.copyOf(source); // Throws NullPointerException
```

Some source maps such as `HashMap` or `TreeMap` may allow `null` values. `Map.copyOf` **does not** allow **`null` keys or values**. Therefore, do not refactor automatically without knowing the data contract.

`Collections.unmodifiableMap(new LinkedHashMap<>(source))` or `Collections.unmodifiableSortedMap(new TreeMap<>(sortedSource))` can preserve `null` values if the backing map permits; that is a **functional difference**, not just an ordering difference.

### 12.2. `Map.copyOf` is not a deep copy

```java
var builder = new StringBuilder("A");
var source = java.util.Map.of("key", builder);
var copy = java.util.Map.copyOf(source);

builder.append("B");
System.out.println(copy.get("key")); // AB
```

The mapping set holds a reference to the `StringBuilder` object. Mappings cannot be added/removed/replaced through `copy`, yet the **value object** can still be mutated. The same applies to `TreeMap` or `LinkedHashMap` snapshot solutions if you only copy references.

If the requirement is a **completely stable value snapshot**, convert each mutable value into an immutable value object or an appropriate defensive copy.

### 12.3. Be careful with mutable keys

`Map`s rely on the key's `equals/hashCode` contract for lookup. If a key changes fields used in `equals/hashCode` after being placed into the map, lookups can behave unexpectedly. `Map.copyOf` does not freeze keys.

With `TreeMap`, a mutable key affecting the comparator can break the tree's ordering invariants. To preserve stable sortedness, use keys that are immutable with respect to the comparison criteria.

### 12.4. Not automatically thread-safe

An unmodifiable map disallows modifying mappings through the returned reference; it does not automatically make **mutable value objects** thread-safe, and an unmodifiable **view** over a concurrently modified backing map still requires proper coordination. Deep immutability and safe publication are separate concerns.

### 12.5. `Map.copyOf` may return the same instance

If the source is already a suitable unmodifiable map, the JDK may not create a new object. Therefore, do not use `==` or identity hash code to infer how it copied the data. Care about the **structural immutability contract**, not implementation identity.

### 12.6. A comparator may treat two `equals`-distinct keys as equivalent

`TreeMap` uses `Comparator.compare(k1,k2)==0` as the key-equivalence condition in its sorted structure. If a comparator is **inconsistent with `equals`**, converting from a `Map` containing two keys distinct under `equals` into a `TreeMap` can **merge away a mapping**.

Example:

```java
var source = java.util.Map.of("A", 1, "a", 2); // two Strings distinct under equals

var caseInsensitive = new java.util.TreeMap<String, Integer>(
        String.CASE_INSENSITIVE_ORDER);
caseInsensitive.putAll(source);
System.out.println(source.size());          // 2
System.out.println(caseInsensitive.size()); // 1
```

Do not assume converting to a sorted map with an arbitrary comparator is **100% content-equivalent**. Before converting, know whether the comparator distinguishes all keys that business logic treats as distinct.

### 12.7. Newer ordered APIs do not automatically "upgrade" `Map.copyOf`

In modern Java versions, `SequencedMap` can describe the encounter order of certain maps and provide order-oriented APIs. However, `Map.copyOf` still only has a contract returning a `Map` with no guaranteed iteration order. If a project requires order, choose the right interface and implementation with appropriate guarantees; do not infer that because Java has `SequencedMap`, `Map.copyOf` preserves order automatically.

## 13. Standalone Java 17+ Example Whose Stdout Does Not Depend on `Map.copyOf` Order

Create the file **`MapCopyOrderingDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.SortedMap;
import java.util.TreeMap;

public class MapCopyOrderingDemo {
    static <K, V> SortedMap<K, V> sortedSnapshot(SortedMap<K, V> source) {
        var copy = new TreeMap<K, V>(source);
        return Collections.unmodifiableSortedMap(copy);
    }

    static <K, V> Map<K, V> insertionSnapshot(Map<K, V> source) {
        var copy = new LinkedHashMap<K, V>(source);
        return Collections.unmodifiableMap(copy);
    }

    public static void main(String[] args) {
        var insertion = new LinkedHashMap<String, Integer>();
        insertion.put("C", 3);
        insertion.put("A", 1);
        insertion.put("B", 2);

        var plainCopy = Map.copyOf(insertion);
        System.out.println("sourceKeys=" + insertion.keySet());
        System.out.println("copyEqualsSource=" + plainCopy.equals(insertion));
        System.out.println("copySize=" + plainCopy.size());
        System.out.println("copyHasA=" + plainCopy.containsKey("A"));

        var sortedLines = plainCopy.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .map(e -> e.getKey() + "=" + e.getValue())
                .toList();
        System.out.println("copySortedLines=" + sortedLines);

        var stableInsertion = insertionSnapshot(insertion);
        insertion.put("D", 4);
        System.out.println("sourceAfterAdd=" + insertion.keySet());
        System.out.println("copyHasD=" + plainCopy.containsKey("D"));
        System.out.println("insertionSnapshotKeys=" + stableInsertion.keySet());

        SortedMap<String, Integer> descending =
                new TreeMap<>(Comparator.reverseOrder());
        descending.put("A", 1);
        descending.put("C", 3);
        descending.put("B", 2);

        var sortedCopy = Map.copyOf(descending);
        var stableSorted = sortedSnapshot(descending);
        System.out.println("sortedSourceKeys=" + descending.keySet());
        System.out.println("sortedCopyEquals=" + sortedCopy.equals(descending));
        System.out.println("sortedSnapshotKeys=" + stableSorted.keySet());
        System.out.println("sortedSnapshotFirst=" + stableSorted.firstKey());

        descending.put("D", 4);
        System.out.println("sortedSourceAfterAdd=" + descending.keySet());
        System.out.println("sortedCopyHasD=" + sortedCopy.containsKey("D"));
        System.out.println("sortedSnapshotAfterAdd=" + stableSorted.keySet());

        var liveView = Collections.unmodifiableSortedMap(descending);
        descending.put("E", 5);
        System.out.println("liveViewKeys=" + liveView.keySet());

        Map<String, Integer> asMap = descending;
        var naturalCopy = new TreeMap<String, Integer>(asMap);
        System.out.println("naturalCopyFirst=" + naturalCopy.firstKey());

        try {
            stableSorted.put("Z", 99);
        } catch (UnsupportedOperationException expected) {
            System.out.println("sortedSnapshotUnmodifiable=true");
        }

        var nullable = new HashMap<String, Integer>();
        nullable.put("X", null);
        try {
            Map.copyOf(nullable);
        } catch (NullPointerException expected) {
            System.out.println("copyRejectsNullValue=true");
        }

        var colliding = Map.of("A", 1, "a", 2);
        var caseInsensitive = new TreeMap<String, Integer>(
                String.CASE_INSENSITIVE_ORDER);
        caseInsensitive.putAll(colliding);
        System.out.println("caseSensitiveCount=" + colliding.size());
        System.out.println("caseInsensitiveCount=" + caseInsensitive.size());

        var value = new StringBuilder("v1");
        var valueCopy = Map.copyOf(Map.of("K", value));
        value.append("X");
        System.out.println("mutableValue=" + valueCopy.get("K"));
    }
}
```

Compile/run commands (JDK 17 or later):

```bash
javac --release 17 -encoding UTF-8 MapCopyOrderingDemo.java
java MapCopyOrderingDemo
```

**Exact stdout:**

```text
sourceKeys=[C, A, B]
copyEqualsSource=true
copySize=3
copyHasA=true
copySortedLines=[A=1, B=2, C=3]
sourceAfterAdd=[C, A, B, D]
copyHasD=false
insertionSnapshotKeys=[C, A, B]
sortedSourceKeys=[C, B, A]
sortedCopyEquals=true
sortedSnapshotKeys=[C, B, A]
sortedSnapshotFirst=C
sortedSourceAfterAdd=[D, C, B, A]
sortedCopyHasD=false
sortedSnapshotAfterAdd=[C, B, A]
liveViewKeys=[E, D, C, B, A]
naturalCopyFirst=A
sortedSnapshotUnmodifiable=true
copyRejectsNullValue=true
caseSensitiveCount=2
caseInsensitiveCount=1
mutableValue=v1X
```

### Example analysis

1. `insertion` maintains insertion order `[C, A, B]`. `Map.copyOf(insertion)` has the same mappings and size, **yet the program intentionally does not print `plainCopy.keySet()` because the API does not commit to its order**.
2. `sortedLines` sorts via `Map.Entry.comparingByKey()` before printing, so the order `[A=1, B=2, C=3]` is deterministic.
3. `stableInsertion` copies into a `LinkedHashMap` and wraps with `unmodifiableMap`; adding `D` to the source does not change the snapshot.
4. `descending` is a `SortedMap` with `Comparator.reverseOrder()`. `stableSorted` uses the `TreeMap(SortedMap)` constructor, so it still iterates `[C, B, A]` and `firstKey()` returns `C`.
5. `sortedCopy` from `Map.copyOf` **still has mappings equal to the source at copy time**, but you must not assume it has `firstKey`, a comparator, or a particular iteration order.
6. `liveView` reflects the `E` change in the backing `descending`, unlike the `stableSorted` snapshot.
7. `naturalCopy` receives a variable statically typed as `Map`, so the `TreeMap(Map)` constructor sorts naturally and `firstKey()` returns `A`.
8. `stableSorted.put` is blocked; `Map.copyOf` rejects `null` values.
9. The case-insensitive comparator merges keys `"A"` and `"a"`, illustrating the risk when a comparator is inconsistent with `equals`.
10. `valueCopy` still points to the shared `StringBuilder`, showing there is no deep copy even though mappings cannot be modified.

No line of output relies on the unguaranteed iteration order of `Map.copyOf` or `HashMap`.

## 14. Common Mistakes and Fixes

### Mistake A: "The source is a `TreeMap`, so the `copyOf` result is automatically still sorted"

```java
SortedMap<String, Integer> source = new TreeMap<>();
source.put("B", 2);
source.put("A", 1);

var copy = Map.copyOf(source);
// copy.firstKey(); // Compile error: Map type has no firstKey
```

**Fix:** if you need a sorted snapshot, choose `Collections.unmodifiableSortedMap(new TreeMap<>(source))` with the source declared as `SortedMap`; if you only need ordered printing, sort a stream.

### Mistake B: "`Map.copyOf` preserves the insertion order of `LinkedHashMap`"

```java
var source = new LinkedHashMap<String, Integer>();
source.put("B", 2);
source.put("A", 1);

var copy = Map.copyOf(source);
// Do not assert copy.keySet() prints [B, A].
```

**Fix:** `Collections.unmodifiableMap(new LinkedHashMap<>(source))` when an insertion-ordered snapshot is needed.

### Mistake C: "`Collections.unmodifiableSortedMap(source)` is a snapshot"

```java
var source = new TreeMap<String, Integer>();
var view = Collections.unmodifiableSortedMap(source);
source.put("A", 1); // view sees A
```

**Fix:** copy into a new `TreeMap` before wrapping, without exposing the backing copy.

### Mistake D: "`new TreeMap<>(map)` will always keep the original comparator"

False if the overload takes an argument of **static type `Map`**. The `TreeMap(Map)` constructor sorts by natural ordering. To preserve the comparator, use `TreeMap(SortedMap)` or create `TreeMap` with an explicit comparator.

### Mistake E: Tests comparing `Map.copyOf(source).toString()`

String comparison tests depending on iteration order can fail after upgrading the JDK while the code is still correct.

**Fix:** compare `Map.equals`, `get`, `size`, and `containsKey` for content. If order is required, use a structure with a contract or sort intentionally before asserting.

### Mistake F: Choosing a comparator that accidentally merges keys

If a comparator returns `0` for two keys that differ under `equals`, `TreeMap` may keep only one of the two mappings.

**Fix:** use a comparator **consistent with `equals`** if the system must keep all mappings intact, or explicitly document comparator-based key merging as a business rule.

### Mistake G: Confusing "cannot modify map" with "cannot modify values"

`Map.copyOf`, `Collections.unmodifiableMap`, and `Collections.unmodifiableSortedMap` do not freeze mutable values. If a deep snapshot is needed, convert values to immutable types or copy defensively.

### Mistake H: Forgetting `null` values in the source map

A `TreeMap`/`HashMap` containing `null` values can work fine, yet `Map.copyOf` will throw `NullPointerException`. Choose the API and null policy according to product requirements, not just ordering.

## 15. Checklist When Reviewing `Map.copyOf(source)`

Evaluate from business requirements, not from incidental order in a debugger:

1. **Does the application need to iterate in a specific order?** Natural order, custom comparator, insertion order, or doesn't matter?
2. **Does the source guarantee an order?** `TreeMap`, `LinkedHashMap`, and `HashMap` differ; `Map.copyOf` does not automatically forward that guarantee.
3. **Is the `SortedMap`/`NavigableMap` API needed?** If so, `Map.copyOf` does not satisfy the interface contract.
4. **Do you need a snapshot or a live view?** A structural snapshot and a live wrapper are two different needs.
5. **If copying into `TreeMap`, which overload is chosen?** `TreeMap(Map)` vs. `TreeMap(SortedMap)`; is the comparator preserved?
6. **Is the comparator consistent with `equals`?** If not, keys "distinct in the original map" may be merged.
7. **Does the source have `null`?** `Map.copyOf` rejects null keys/values; wrappers over other maps may have a different contract.
8. **Are keys and values mutable?** Copying mappings is not a deep copy.
9. **Can the result be modified through an alias to the backing map?** When using a wrapper, only return a wrapper over an unexposed copy.
10. **Do tests check values or check order?** For `Map.copyOf`, only check content; if order is needed, check a map or result that is intentionally ordered.
11. **Is concurrent access possible?** An unmodifiable view does not replace synchronization when the backing map or mutable values can change.
12. **Is copying actually needed?** If you only want to protect mappings from caller modification and order does not matter, `Map.copyOf` is clean and clear.

## 16. Self-Check Exercises

**Question 1.** A `TreeMap<String,Integer>` iterates in ascending key order. Must `Map.copyOf(tree)` iterate in ascending order?

**Question 2.** `Map.copyOf(tree).equals(tree)` is `true`. Can you conclude the iterator orders are also identical?

**Question 3.** When you need a read-only snapshot that preserves a `SortedMap`'s comparator, which structure should you use?

**Question 4.** Why is `Collections.unmodifiableSortedMap(source)` not yet a snapshot if `source` can still be modified?

**Question 5.** Given a `LinkedHashMap` with `C, A, B` inserted, how do you return an unmodifiable map iterating in that exact order without being affected when source changes?

**Question 6.** How do `new TreeMap<>(someMap)` and `new TreeMap<>(someSortedMap)` differ regarding comparators?

**Question 7.** When you only want to export an A–Z report from `Map.copyOf(source)`, do you need to rebuild the whole map?

**Question 8.** If a case-insensitive comparator disagrees with `String.equals`, can mappings be lost when converting to `TreeMap`?

**Question 9.** What happens with `Map.copyOf` from a `HashMap` containing a `null` value?

**Question 10.** Does `Map.copyOf(Map.of("K", new StringBuilder("A")))` make the `StringBuilder` immutable?

**Answers:**

1. No. The `Map.copyOf` contract does not guarantee encounter order, even for a sorted `TreeMap` source.
2. No. `Map.equals` compares mappings; iteration order does not participate in the equality check.
3. Copy using `new TreeMap<>(sortedSource)` with an argument of **static type `SortedMap`**, then return `Collections.unmodifiableSortedMap(copy)`; or `unmodifiableNavigableMap` when navigation APIs are needed.
4. Because the wrapper is a live view; modifying the backing `source` still appears in the view.
5. `Collections.unmodifiableMap(new LinkedHashMap<>(source))` from a source with the desired encounter order; do not expose the backing copy.
6. The `TreeMap(Map)` constructor uses natural ordering; `TreeMap(SortedMap)` preserves the source's comparator/order.
7. No. Use `copy.entrySet().stream().sorted(Map.Entry.comparingByKey())` and map to lines; that orders at **output time**, without changing the map.
8. Yes. If the comparator treats two `equals`-distinct keys as equivalent (`compare==0`), `TreeMap` keeps only one mapping for the group.
9. Throws `NullPointerException`; handle/choose a null policy before copying.
10. No. Mappings cannot be modified, yet the value object remains mutable and the reference may be shared.

## 17. Summary and Current Official Java Sources

- **`Map.copyOf` (Java 10+) preserves mappings, without committing to iteration order.**
- A `TreeMap`/`SortedMap` source with a comparator **does not** automatically make the `Map.copyOf` result a sorted map.
- A `LinkedHashMap` source with insertion order **does not** force `Map.copyOf` to preserve that order.
- Want an **unmodifiable sorted snapshot**: create a new `TreeMap` from an **explicitly typed `SortedMap`**, wrapped with `Collections.unmodifiableSortedMap` or `Collections.unmodifiableNavigableMap`.
- Want an **unmodifiable insertion-order snapshot**: create a `LinkedHashMap` copy and wrap it with `Collections.unmodifiableMap`.
- Only need ordered output: **sort the entry stream** before outputting, without relying on `Map.copyOf`'s iterator.
- Evaluate **live view vs. snapshot**, constructor overloads, comparator consistency, `null`, mutable keys/values, and tests that do not depend on unguaranteed ordering.

Official documentation, still in effect:

1. [Java SE 27 API — `Map.copyOf` and Unmodifiable Maps](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): rules on unspecified iteration order, `null`, mapping snapshots, and unmodifiability.
2. [Java SE 27 API — `TreeMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/TreeMap.html): `Map` vs. `SortedMap` constructors and comparators.
3. [Java SE 27 API — `Collections.unmodifiableSortedMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html#unmodifiableSortedMap(java.util.SortedMap)): view wrapper with a sorted map contract.
4. [Java SE 27 API — `Collections.unmodifiableNavigableMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html#unmodifiableNavigableMap(java.util.NavigableMap)): navigation APIs over an unmodifiable view.
5. [Java SE 27 API — `LinkedHashMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/LinkedHashMap.html): encounter order and conversion constructor.
6. [Java SE 27 API — `SortedMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SortedMap.html): sorted map interface, `firstKey`, `lastKey`, and comparator.
