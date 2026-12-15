# Threshold and Range Lookups with NavigableSet and NavigableMap in Java

When a system must find the **nearest threshold**, **events near a timestamp**, or **data between two bounds**, iterating through an entire `List`/`Map` and filtering manually can be both slow and error-prone around **boundary inclusion/exclusion** rules. The Java Collections Framework provides two specialized interfaces:

- **`NavigableSet<E>`**: a set of **comparator-unique**, sorted elements that supports finding the closest element before/after a threshold, range queries, and reverse iteration.
- **`NavigableMap<K,V>`**: a key → value mapping in which **keys are sorted**, supporting retrieving the entry with the nearest key before/after a threshold, key-range queries, reverse iteration, and obtaining a `NavigableSet<K>` view of the keys.

This lesson belongs to the **Hands-on Practice** group, focusing directly on the topic **"Threshold and range lookups with NavigableSet and NavigableMap"**. All APIs and usage patterns below apply to **Java 17+ and Java SE 26**; outdated collection tricks or confusion with APIs lacking equivalent contracts are avoided.

A complete **`NavigableRangeDemo.java`** program was **compiled with `javac --release 17 -encoding UTF-8` and run successfully on the workspace JDK, achieving 67/67 PASS checks**. It uses `TreeSet<Integer>` for score thresholds, `TreeMap<Integer,String>` for a service tier table, `TreeMap<LocalDate,Integer>` for daily data, and `ConcurrentSkipListMap` to illustrate a structure supporting concurrent access. The checks cover strict/inclusive boundaries, half-open intervals, live/backed views, descending navigation, snapshot entries, `null`, comparators, mutation, and exceptions — without any database, external libraries, or network connections.

## 1. Learning Outcomes

After this lesson, you can:

1. Choose `NavigableSet` or `NavigableMap` based on the data model: only keys/scores needed, or keys paired with values.
2. Distinguish `lower`, `floor`, `ceiling`, and `higher` in both `Set` and `Map`.
3. Understand how `*Entry` differs from `*Key` in `NavigableMap`; handle `null` when no candidate exists.
4. Query ranges with `subSet`/`subMap`, `headSet`/`headMap`, and `tailSet`/`tailMap`.
5. Use the `fromInclusive` and `toInclusive` boolean pair to prevent off-by-one errors.
6. Apply **half-open `[from, to)`** intervals to date and event data.
7. Remember that `descendingSet`/`descendingMap` creates a **view with reversed ordering**, so the meaning of `floor/ceiling` and the order of range parameters flip according to the comparator.
8. Distinguish a **view backed by the underlying collection** from an **independent copy**.
9. Know that `pollFirst/pollLast` and `pollFirstEntry/pollLastEntry` **remove** data.
10. Know how `first/last/firstKey/lastKey` handle an empty set/map differently from `firstEntry/pollFirst`.
11. Understand that `NavigableMap` navigation entries are **snapshot mappings** and do not modify the map via `entry.setValue`.
12. Know that `navigableKeySet()` is a key view that can remove mappings but cannot add standalone keys.
13. Choose a comparator with a contract consistent with equality; understand how `String.CASE_INSENSITIVE_ORDER` collapses keys differing in letter case.
14. Distinguish non-thread-safe `TreeSet/TreeMap` from `ConcurrentSkipListSet/ConcurrentSkipListMap` with concurrent access.
15. Handle `null` values differently from "key absent", and avoid `null` keys in natural-order trees.
16. Write boundary tests: below min, equal to threshold, between two thresholds, above max, empty range, reversed range, and out-of-bounds mutation.
17. Run and explain the 67 assertions of the hands-on program.

## 2. Understanding Sort Order Before Searching Thresholds

`TreeSet` and `TreeMap` implement `NavigableSet` and `NavigableMap`, respectively. Elements/keys are ordered by:

- **Natural ordering**: objects implementing `Comparable`, such as `Integer`, `String`, `LocalDate`.
- **Custom comparator**: a `Comparator<? super T>` passed to the constructor.

Score threshold data example:

```text
[10, 20, 35, 50, 80]
                 ^
               score=42
floor(42)   -> 35
ceiling(42) -> 50
```

With `TreeSet<Integer>`, natural order is ascending. However, if created with `TreeSet<>(Comparator.reverseOrder())`, threshold lookup methods follow the **reversed comparator order**. Terms like "greater than/less than" in `NavigableSet` and `NavigableMap` are interpreted according to the **collection's ordering**, not necessarily ascending numeric or chronological order.

### 2.1. Uniqueness Based on the Comparator

`TreeSet` keeps only one element per equivalence class where `compare(a,b)==0`; `TreeMap` treats two keys as equivalent if the comparator considers them equal. Therefore:

```java
NavigableSet<String> users =
        new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

users.add("Alpha");
boolean inserted = users.add("ALPHA"); // false
```

This is a **code snippet** demonstrating the intentional behavior of a case-insensitive comparator. `"Alpha".equals("ALPHA")` is `false`, yet the comparator treats them as equal; this ordering is inconsistent with `equals`, which can produce results that differ from the intuitive `Set`/`Map` contract. If business identifiers must actually distinguish letter case, **do not use a case-insensitive comparator** for identifier keys.

### 2.2. Time Characteristics

For `TreeSet`/`TreeMap`, basic operations such as `add/put`, `remove`, and `contains/get` are documented with **O(log n)** cost. Finding a boundary position in a tree is more efficient than scanning an unsorted collection. When **iterating over k elements** of a range view, cost remains proportional to the number of elements actually traversed.

Do not promise O(log n) for every operation across all implementations, because `NavigableSet`/`NavigableMap` are **interfaces**, not strictly red-black trees. `ConcurrentSkipListMap` has different performance and concurrency characteristics; `descending` views may also be less optimal than ascending views on some implementations.

## 3. Threshold Lookup Methods on NavigableSet

Suppose:

```java
NavigableSet<Integer> scores =
        new TreeSet<>(List.of(10, 20, 35, 50, 80));
```

In `NavigableSet<E>`:

| API | Condition under Set ordering | Result for target `35` |
| --- | --- | --- |
| `lower(35)` | Greatest element **strictly less than** 35: `< 35`. | 20 |
| `floor(35)` | Greatest element **≤ 35**. | 35 |
| `ceiling(35)` | Least element **≥ 35**. | 35 |
| `higher(35)` | Least element **strictly greater than** 35: `> 35`. | 50 |

**Strict** is `lower/higher`; **inclusive** is `floor/ceiling`.

### 3.1. When the Target Does Not Exist in the Set

For example, looking up score 34:

```java
Integer below = scores.floor(34);  // 20
Integer above = scores.ceiling(34); // 35
```

If no matching candidate exists, the methods return `null`:

```java
scores.lower(10);  // null: no score lower than min.
scores.higher(80); // null: no score higher than max.
```

These are **code snippets** without imports/`main`. Do not write:

```java
int tier = scores.floor(-1); // NullPointerException when unboxing null.
```

If the requirement is "find the tier less than or equal to the current value", write:

```java
Integer eligible = scores.floor(inputScore);
if (eligible == null) {
    // No valid tier; return an explicit business result.
} else {
    // Use eligible; avoid defaulting to a threshold 0 outside the data.
}
```

The lesson's actual verification checks confirm `scores.lower(10)==null` and `scores.higher(80)==null`.

### 3.2. Finding the "Next Tier" Differs from Finding the "Current Tier"

For `score = 35`:

- `floor(35) == 35`: highest threshold not exceeding the score.
- `lower(35) == 20`: previous threshold **strictly lower**.
- `ceiling(35) == 35`: lowest threshold not below the score.
- `higher(35) == 50`: next threshold **strictly higher**.

In tiered business logic, do not substitute `ceiling` for `higher` when you truly mean the "next tier" and the score already matches a threshold.

## 4. NavigableSet: Querying a Range

`NavigableSet` provides overloads with explicit inclusive flags:

```java
NavigableSet<E> subSet(
        E fromElement, boolean fromInclusive,
        E toElement, boolean toInclusive);

NavigableSet<E> headSet(E toElement, boolean inclusive);
NavigableSet<E> tailSet(E fromElement, boolean inclusive);
```

These are generic illustrative signatures, not a separately compilable Java file. Meaning:

- `subSet(from, true, to, false)` selects **`[from, to)`**.
- `subSet(from, true, to, true)` selects **`[from, to]`**.
- `headSet(to, false)` selects all elements **`< to`**.
- `headSet(to, true)` selects all elements **`≤ to`**.
- `tailSet(from, false)` selects all elements **`> from`**.
- `tailSet(from, true)` selects all elements **`≥ from`**.

### 4.1. Bounds and Sample Results

Source data `[10,20,35,50,80]`:

| Query | Result |
| --- | --- |
| `subSet(20,true,50,false)` | `[20,35]` |
| `subSet(20,true,50,true)` | `[20,35,50]` |
| `headSet(35,false)` | `[10,20]` |
| `tailSet(35,false)` | `[50,80]` |
| `subSet(35,true,35,true)` | `[35]` |
| `subSet(35,true,35,false)` | `[]` |

Equal endpoints are **not an error by default**; they yield an empty set unless both bounds are inclusive and the element is present. Conversely, a `from` **greater than `to` according to the comparator** causes `IllegalArgumentException`.

### 4.2. A Live View, Not a Copy

`NavigableSet<Integer> window = scores.subSet(20,true,50,false)` returns a **view backed by `scores`**:

```java
NavigableSet<Integer> window =
        scores.subSet(20, true, 50, false);

scores.add(40); // window sees 40.
window.remove(35); // scores also loses 35.
window.add(30); // scores now contains 30.
```

Each operation mutates the **same underlying data**. The view has no independent cache or copy. If you attempt `window.add(99)`, `TreeSet` throws `IllegalArgumentException` because 99 falls outside the view's bounds.

**Specifically:** modifying the backing map/set while iterating a view's iterator may trigger `ConcurrentModificationException` (best-effort fail-fast), or undefined results per the view Javadoc. Do not perform concurrent structural modification during `for-each` on `TreeSet/TreeMap`. If you must mutate during traversal, check the `Iterator.remove` contract, collect keys to remove afterward, or choose an appropriate concurrent implementation.

### 4.3. Copies and Read-Only Views

If you need an independent snapshot at query time:

```java
NavigableSet<Integer> copy = new TreeSet<>(window);
```

`copy` does not reflect subsequent changes to `scores`. If you need a **read-only copy**:

```java
NavigableSet<Integer> frozen =
        Collections.unmodifiableNavigableSet(
                new TreeSet<>(window));
```

These are illustrative snippets. `Collections.unmodifiableNavigableSet(window)` **only blocks mutation through the wrapper**, while the backing view can still change via `scores`. To capture a true snapshot, **copy first and then wrap as unmodifiable**.

## 5. Reversed Set: descendingSet

`scores.descendingSet()` returns a **view with a reversed comparator**, not a separate reverse-sorted list.

With `scores=[10,20,35,50,80]`:

```text
Ascending:  [10, 20, 35, 50, 80]
Descending: [80, 50, 35, 20, 10]
```

Common pitfall:

```java
NavigableSet<Integer> descending = scores.descendingSet();

descending.floor(36);   // 50 under the reversed comparator.
descending.ceiling(36); // 35 under the reversed comparator.
```

In `descending`, `floor` means **the greatest element not exceeding 36 under the reverse comparator**, which is 50 in numeric order. `ceiling` flips similarly. **Do not use `descendingSet.floor` as an arithmetic floor**.

### 5.1. Bounds Also Flip

To retrieve 80, 50, 35 in descending order:

```java
descending.subSet(80, true, 35, true); // [80,50,35]
```

Under the descending comparator, **80 comes before 35**, so this is a valid bound order. `descending.subSet(35,true,80,true)` is reversed relative to the view's comparator and throws `IllegalArgumentException`.

### 5.2. pollFirst Mutates the Data

`descending.pollFirst()` retrieves and **removes the first element in the view**, which is **80** in this example; `scores` also loses 80. On the ascending set, `scores.pollLast()` removes the largest remaining element.

By contrast, `first()`/`last()` **only inspect**; when the set is empty they throw `NoSuchElementException`. `pollFirst()/pollLast()` return `null` when empty. Distinguish read-only lookups from mutations in production logic.

## 6. NavigableMap: Threshold and Value Lookups

When each threshold is associated with **a rule or value label**, use `NavigableMap<K,V>` instead of just `NavigableSet`:

```java
NavigableMap<Integer, String> tiers = new TreeMap<>();

tiers.put(0, "START");
tiers.put(100, "PLUS");
tiers.put(250, "PRO");
tiers.put(500, "ELITE");
```

Business question: **"Which achieved service tier does score 180 qualify for?"**

```java
Map.Entry<Integer, String> eligible = tiers.floorEntry(180);
// Key=100; Value="PLUS".
```

`floorEntry` returns the entry with the **greatest key ≤ 180**. From there, business logic picks `PLUS`. To get the upcoming threshold, `ceilingEntry(180)` returns `250 → PRO`.

### 6.1. Method Table with Corresponding Semantics

| NavigableMap method | Key comparison | When looking up 180 |
| --- | --- | --- |
| `lowerKey(key)` | Greatest key `< key`. | 100 |
| `floorKey(key)` | Greatest key `≤ key`. | 100 |
| `ceilingKey(key)` | Least key `≥ key`. | 250 |
| `higherKey(key)` | Least key `> key`. | 250 |
| `lowerEntry(key)` | Key–value pair at nearest key `< key`. | `100=PLUS` |
| `floorEntry(key)` | Pair at nearest key `≤ key`. | `100=PLUS` |
| `ceilingEntry(key)` | Pair at nearest key `≥ key`. | `250=PRO` |
| `higherEntry(key)` | Pair at nearest key `> key`. | `250=PRO` |

Here, looking up `key=180` happens to make `lower==floor` and `higher==ceiling` because 180 is absent from the map. When the key **equals a threshold**, the difference becomes clear:

- `tiers.lowerKey(100) == 0`.
- `tiers.floorKey(100) == 100`.
- `tiers.ceilingKey(100) == 100`.
- `tiers.higherKey(100) == 250`.

### 6.2. When to Choose *Key vs *Entry?

- Need only the **milestone/key**: `floorKey`, `ceilingKey`.
- Need the **milestone plus payload** (plan name, tax rate, limit): `floorEntry`, `ceilingEntry`.
- Need the **first/last record**: `firstEntry`, `lastEntry`.
- Need to **remove and retrieve** the first/last record: `pollFirstEntry`, `pollLastEntry`.

For a value below min, `tiers.floorEntry(-1) == null`; for a value above max, `tiers.ceilingEntry(999) == null`. Do not dereference `.getValue()` when the entry is `null`.

### 6.3. Business Policy Must Be Explicit Outside the Structure

`floorEntry` only performs ordered lookup; it does not decide business validity. If an order has a negative score and no threshold is `≤ score`:

- You may return a validation error.
- You may report "not eligible".
- You may apply an explicitly configured fallback rule.

**Never silently default to threshold 0 or `firstEntry` unless the requirements permit it.** Returning no candidate from the data structure is valid information that must be handled.

## 7. NavigableMap: Querying Key Ranges

`NavigableMap` supports:

```java
NavigableMap<K, V> subMap(
        K fromKey, boolean fromInclusive,
        K toKey, boolean toInclusive);

NavigableMap<K, V> headMap(K toKey, boolean inclusive);
NavigableMap<K, V> tailMap(K fromKey, boolean inclusive);
```

These are generic illustrative signatures.

Suppose `tiers` has keys `[0,100,250,500]`:

```java
NavigableMap<Integer, String> middle =
        tiers.subMap(100, true, 500, false);
```

`middle` initially contains keys 100 and 250, **excluding 500**. This is a **live backed view**:

```java
tiers.put(350, "PREMIUM");   // middle sees 350.
middle.put(400, "BUSINESS"); // tiers sees 400.
middle.remove(250);         // tiers also loses key 250.
```

`middle.put(900, "...")` throws `IllegalArgumentException`; 900 is out of range. Modifying `tiers` while another thread iterates `middle` without synchronization is unsafe because `TreeMap` provides no thread safety.

### 7.1. Two Parameters or Four Parameters?

`SortedMap.subMap(from, to)`/`SortedSet.subSet(from,to)` default to **from inclusive, to exclusive**. With `NavigableMap` and `NavigableSet`, use the 4-argument boolean overloads when you want explicit boundary clarity, especially when combining multiple rules.

`subMap(100,true,100,true)` contains at most the entry with key 100 (if it exists), whereas `subMap(100,true,100,false)` creates an empty view.

If `fromKey > toKey` under the comparator, `IllegalArgumentException` is thrown. Do not accidentally swap the two endpoints and assume the method will sort them automatically.

### 7.2. Key Set View from a Map

`tiers.navigableKeySet()` returns a `NavigableSet<K>` view of the map's keys:

```java
NavigableSet<Integer> keys = tiers.navigableKeySet();
keys.remove(350); // Also removes mapping 350 in tiers.
```

`keys.add(123)` has no accompanying value `V`, so **adding keys is unsupported** and throws `UnsupportedOperationException` on `TreeMap`. Never add a new key by mutating the key view; call `tiers.put(key,value)`.

`tiers.descendingKeySet()` returns the key view in reverse order. When you only need keys, there is no need to convert `Map.Entry` items to a list and sort manually.

## 8. NavigableMap Entries: Snapshots Differ from Backed Views

The `NavigableMap` Javadoc specifies that the methods:

```text
lowerEntry, floorEntry, ceilingEntry, higherEntry,
firstEntry, lastEntry, pollFirstEntry, pollLastEntry
```

return a **`Map.Entry` snapshot of the mapping at the time of the call**, and do not allow updating the underlying map via the optional `Map.Entry.setValue`.

Verified example:

```java
Map.Entry<Integer, String> snapshot = tiers.floorEntry(400);

tiers.put(400, "BUSINESS_NEW");
// snapshot.getValue() is still "BUSINESS"
// tiers.get(400) is "BUSINESS_NEW"
```

With `TreeMap`, calling `snapshot.setValue("INVALID")` throws `UnsupportedOperationException`. To update the actual value, use:

```java
tiers.put(snapshot.getKey(), "BUSINESS_NEW");
```

Distinguish:

- **`subMap`** is a backed view: sees and affects the original map.
- **`navigableKeySet`** is a backed view: removing a key removes the mapping.
- **`descendingMap`** is a backed view: changes the viewing order of the data.
- **`floorEntry/firstEntry`** is a snapshot entry: not a live mutable handle.

When using an `entrySet()` iterator, the resulting `Map.Entry` has an implementation-dependent contract; **do not assume** every entry is editable just because it is a `Map.Entry`.

### 8.1. A Null Value Does Not Mean the Key Is Absent

`TreeMap` with natural ordering allows **null values** (though not `null` keys in the example). After:

```java
tiers.put(400, null);

boolean exists = tiers.containsKey(400); // true
String value = tiers.get(400);           // null
```

`tiers.get(400)==null` can mean **key 400 exists with a null value** or the key does not exist. To distinguish them, use `containsKey` or `floorEntry(400)` and check the key/entry.

`Map.Entry<Integer,String> nearest = tiers.floorEntry(400)` is still **non-null** when an entry with `key=400` exists and its value is `null`.

Do not confuse `null` returned by navigation methods when **no entry exists** with `null` as the **value of a real entry**.

## 9. Time-Series Problem: Half-Open Date Ranges

Suppose daily transaction counts are:

```text
2026-10-01 -> 10
2026-10-03 -> 30
2026-10-05 -> 50
2026-10-09 -> 90
2026-10-13 -> 130
```

Use `TreeMap<LocalDate,Integer>` because `LocalDate` has chronological natural ordering. To retrieve from 2026-10-03 **inclusive** up to before 2026-10-13:

```java
NavigableMap<LocalDate,Integer> window =
        timeline.subMap(
                LocalDate.of(2026, 10, 3), true,
                LocalDate.of(2026, 10, 13), false);
```

The result contains **03, 05, 09**, excluding 13. Standard notation: **`[startInclusive, endExclusive)`**.

### 9.1. Why Are Half-Open Intervals Useful?

- Two adjacent windows `[01,13)` and `[13,20)` **never double-count day 13**.
- Easy to chain/split processing batches or date-based pagination.
- Clearly expresses "from the start of day A to before the start of day B".
- Avoids `"23:59:59.999"` calculations that easily break on precision and timezones.

For **absolute timestamps**, use `Instant` or another appropriate time type, and determine the timezone for business cutoffs before converting. `LocalDate` suits **calendar-date** data and is not itself a UTC timestamp.

### 9.2. Looking Up Events Near a Timestamp

If there is no entry for 10/04, but 10/03 and 10/05 exist:

```java
timeline.floorEntry(LocalDate.of(2026, 10, 4));
// Returns entry 2026-10-03 -> 30.

timeline.ceilingEntry(LocalDate.of(2026, 10, 4));
// Returns entry 2026-10-05 -> 50.
```

An application can use `floorEntry` for **last-known-value** at or before the target, and `ceilingEntry` for the next record at or after the target. Only apply last-known-value when business rules permit; do not treat stale data as current without justification.

### 9.3. Live Date Range

If `timeline.put(2026-10-07,70)` runs after creating the view, `window` will see day 07. If `window.remove(2026-10-05)` runs, the original map also loses day 05.

To freeze a dataset for a report:

```java
NavigableMap<LocalDate,Integer> snapshot =
        new TreeMap<>(window);
```

If read-only is required, wrap a **separate copy** with `Collections.unmodifiableNavigableMap(new TreeMap<>(window))`. Do not expect `Collections.unmodifiableNavigableMap(window)` to stay unchanged if another component mutates the backing `timeline`.

## 10. Reversing a NavigableMap

`descendingMap()` returns a view with **reversed ordering**. If ascending keys are `0,100,350,400,500`, the descending key set is `500,400,350,100,0`.

Often forgotten: when calling `subMap` on a **descending map**, the two endpoints must match the **order of the active comparator**:

```java
NavigableMap<Integer,String> desc = tiers.descendingMap();

NavigableMap<Integer,String> highFirst =
        desc.subMap(500, true, 100, false);
```

The retrieved keys lie in the numeric interval `(100,500]`, but are **traversed in descending order**. To flip back from `desc` to ascending, call `desc.descendingMap()`, which is a view in the original order without copying data.

Do not assume `desc.floorKey(175)` matches `tiers.floorKey(175)`. `floor/higher/ceiling/lower` all follow the **current comparator ordering**, including a reversed comparator.

## 11. TreeMap, TreeSet, and Concurrent Data

`TreeMap` and `TreeSet` perform well for ordered lookups on a single thread or under external synchronization, but they are **not synchronized by default**. If multiple threads access the collection and at least one mutates it, an explicit thread-safety strategy is required.

### 11.1. Multiple Writers/Readers

Current implementations:

- `ConcurrentSkipListSet<E>`: sorted/navigable set supporting concurrent access.
- `ConcurrentSkipListMap<K,V>`: sorted/navigable map supporting concurrent access.

`ConcurrentSkipListMap` supports `floorKey`, `ceilingEntry`, and `subMap` via the interface while allowing multi-threaded access. However:

- Iterators are **weakly consistent**, not synchronized snapshots of the entire collection.
- Multiple consecutive operations do not automatically form an atomic transaction; invariants must be analyzed.
- **Null keys/values are disallowed**.
- Some bulk operations are not guaranteed to be atomic across concurrent modifications.
- Descending views may be slower than ascending views in skip-list implementations.
- On `ConcurrentSkipListSet`, `size()` may require traversal and does not necessarily reflect a stable snapshot under concurrent writes.

Do not just put `Concurrent` in the class name and assume an entire range-read and multi-record update has become atomic. If consistent reporting is needed, design snapshotting/locking/versioning at the appropriate layer.

### 11.2. Synchronized Wrappers Still Have Limitations

You can use `Collections.synchronizedSortedMap` or `Collections.synchronizedSortedSet` when basic operations need wrapper-level synchronization, but iterating views/iterators still requires manual locking on the wrapper. For high concurrency with sorted queries, `ConcurrentSkipListMap/Set` is typically worth evaluating.

Do not write:

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

and treat it as atomic in a multi-threaded application. Even on a thread-safe map, a **check-then-act** sequence has a race; consider `putIfAbsent`/`compute` or transactional mechanisms as needed.

## 12. Complete Java 17+ Program: NavigableRangeDemo.java

The program divides its tests into four groups:

1. **`NavigableSet<Integer>`**: 29 checks covering natural order, strict/inclusive, half-open ranges, view mutations, reversed comparator, poll, and exceptions.
2. **`NavigableMap<Integer,String>`**: 23 checks covering thresholds, map views, snapshot entries, key sets, null values, and empty maps.
3. **`NavigableMap<LocalDate,Integer>`**: 11 checks covering date ranges, floor/ceiling, descending, boundaries, and live mutations.
4. **Comparator + `ConcurrentSkipListMap`**: 4 checks covering comparator-equals inconsistency and concurrent navigable contracts.

In total **67 PASS checks**, with no random numbers or network dependencies. The Java code uses `List.of`, `Map.entry`, and generics, compatible with `--release 17`. No Java 21+ APIs are used to preserve compatibility.

### 12.1. Full Source

**File:** `NavigableRangeDemo.java` — saved as UTF-8:

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.NavigableSet;
import java.util.NoSuchElementException;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentSkipListMap;

public final class NavigableRangeDemo {
    private static int count;

    private static void check(String label, boolean actual) {
        if (!actual) throw new AssertionError(label);
        count++;
        System.out.println(label + "=PASS");
    }

    private static boolean throwsType(
            Class<? extends Throwable> type, Runnable runnable) {
        try {
            runnable.run();
            return false;
        } catch (Throwable ex) {
            return type.isInstance(ex);
        }
    }

    private static <T> List<T> ordered(Iterable<T> source) {
        List<T> result = new ArrayList<>();
        for (T item : source) result.add(item);
        return result;
    }

    private static LocalDate day(int dayOfMonth) {
        return LocalDate.of(2026, 10, dayOfMonth);
    }

    public static void main(String[] args) {
        NavigableSet<Integer> scores =
                new TreeSet<>(List.of(10, 20, 35, 50, 80));
        check("setNaturalOrder",
                ordered(scores).equals(List.of(10, 20, 35, 50, 80)));
        check("setFloorExact", scores.floor(35) == 35);
        check("setLowerStrict", scores.lower(35) == 20);
        check("setCeilingExact", scores.ceiling(35) == 35);
        check("setHigherStrict", scores.higher(35) == 50);
        check("setFloorBetween", scores.floor(34) == 20);
        check("setCeilingBetween", scores.ceiling(34) == 35);
        check("setBelowMinIsNull", scores.lower(10) == null);
        check("setAboveMaxIsNull", scores.higher(80) == null);

        NavigableSet<Integer> window =
                scores.subSet(20, true, 50, false);
        check("setHalfOpenRange",
                ordered(window).equals(List.of(20, 35)));
        check("setClosedRange",
                ordered(scores.subSet(20, true, 50, true))
                        .equals(List.of(20, 35, 50)));
        check("setHeadExclusive",
                ordered(scores.headSet(35, false))
                        .equals(List.of(10, 20)));
        check("setTailExclusive",
                ordered(scores.tailSet(35, false))
                        .equals(List.of(50, 80)));
        check("setEqualClosedSingleton",
                ordered(scores.subSet(35, true, 35, true))
                        .equals(List.of(35)));
        check("setEqualHalfOpenEmpty",
                scores.subSet(35, true, 35, false).isEmpty());

        NavigableSet<Integer> descending = scores.descendingSet();
        check("setDescendingView",
                ordered(descending).equals(List.of(80, 50, 35, 20, 10)));
        check("setDescendingFloorUsesComparator",
                descending.floor(36) == 50);
        check("setDescendingCeilingUsesComparator",
                descending.ceiling(36) == 35);
        check("setDescendingRangeReverseBounds",
                ordered(descending.subSet(80, true, 35, true))
                        .equals(List.of(80, 50, 35)));
        check("setDescendingWrongOrderRejected",
                throwsType(IllegalArgumentException.class,
                        () -> descending.subSet(35, true, 80, true)));

        scores.add(40);
        check("setViewSeesBackingInsert",
                ordered(window).equals(List.of(20, 35, 40)));
        window.remove(35);
        check("setViewRemovalChangesBacking", !scores.contains(35));
        window.add(30);
        check("setViewInsertChangesBacking", scores.contains(30));
        check("setOutOfRangeInsertRejected",
                throwsType(IllegalArgumentException.class,
                        () -> window.add(99)));
        check("setDescendingPollFirstRemovesLargest",
                descending.pollFirst() == 80 && !scores.contains(80));
        check("setPollLastRemovesLargestRemaining",
                scores.pollLast() == 50 && !scores.contains(50));
        check("setEmptyPollReturnsNull",
                new TreeSet<Integer>().pollFirst() == null);
        check("setEmptyFirstThrows",
                throwsType(NoSuchElementException.class,
                        () -> new TreeSet<Integer>().first()));
        check("setNaturalNullRejected",
                throwsType(NullPointerException.class,
                        () -> scores.floor(null)));

        NavigableMap<Integer, String> tiers = new TreeMap<>();
        tiers.put(0, "START");
        tiers.put(100, "PLUS");
        tiers.put(250, "PRO");
        tiers.put(500, "ELITE");
        check("mapFloorThreshold",
                tiers.floorEntry(180).equals(Map.entry(100, "PLUS")));
        check("mapCeilingThreshold",
                tiers.ceilingEntry(180).equals(Map.entry(250, "PRO")));
        check("mapLowerStrict", tiers.lowerKey(100) == 0);
        check("mapHigherStrict", tiers.higherKey(100) == 250);
        check("mapFloorExact",
                tiers.floorEntry(250).equals(Map.entry(250, "PRO")));
        check("mapBelowMinimumNull", tiers.floorEntry(-1) == null);
        check("mapAboveMaximumNull", tiers.ceilingEntry(999) == null);
        check("mapFirstAndLast",
                tiers.firstKey() == 0 && tiers.lastKey() == 500);

        NavigableMap<Integer, String> subMap =
                tiers.subMap(100, true, 500, false);
        check("mapHalfOpenRange",
                ordered(subMap.navigableKeySet())
                        .equals(List.of(100, 250)));
        tiers.put(350, "PREMIUM");
        check("mapViewSeesBackingInsert", subMap.containsKey(350));
        subMap.put(400, "BUSINESS");
        check("mapViewInsertChangesBacking",
                "BUSINESS".equals(tiers.get(400)));
        check("mapOutOfRangeInsertRejected",
                throwsType(IllegalArgumentException.class,
                        () -> subMap.put(900, "INVALID")));
        subMap.remove(250);
        check("mapViewRemovalChangesBacking", !tiers.containsKey(250));

        NavigableMap<Integer, String> reverseTiers =
                tiers.descendingMap();
        check("mapDescendingOrder",
                ordered(reverseTiers.navigableKeySet())
                        .equals(List.of(500, 400, 350, 100, 0)));
        check("mapDescendingSubMapReverseBounds",
                ordered(reverseTiers.subMap(500, true, 100, false)
                        .navigableKeySet())
                        .equals(List.of(500, 400, 350)));
        check("mapKeySetRemoveChangesBacking",
                tiers.navigableKeySet().remove(350)
                        && !tiers.containsKey(350));
        check("mapKeySetCannotAdd",
                throwsType(UnsupportedOperationException.class,
                        () -> tiers.navigableKeySet().add(123)));

        Map.Entry<Integer, String> snapshot = tiers.floorEntry(400);
        tiers.put(400, "BUSINESS_NEW");
        check("mapNavigationEntryIsSnapshot",
                "BUSINESS".equals(snapshot.getValue())
                        && "BUSINESS_NEW".equals(tiers.get(400)));
        check("mapNavigationEntrySetValueUnsupported",
                throwsType(UnsupportedOperationException.class,
                        () -> snapshot.setValue("INVALID")));
        tiers.put(400, null);
        check("mapNullValueVsAbsent",
                tiers.containsKey(400) && tiers.get(400) == null
                        && tiers.floorEntry(400).getKey() == 400);
        check("mapNaturalNullKeyRejected",
                throwsType(NullPointerException.class,
                        () -> tiers.floorKey(null)));
        check("mapEmptyFirstEntryReturnsNull",
                new TreeMap<Integer, String>().firstEntry() == null);
        check("mapEmptyFirstKeyThrows",
                throwsType(NoSuchElementException.class,
                        () -> new TreeMap<Integer, String>().firstKey()));

        NavigableMap<LocalDate, Integer> timeline = new TreeMap<>();
        timeline.put(day(1), 10);
        timeline.put(day(3), 30);
        timeline.put(day(5), 50);
        timeline.put(day(9), 90);
        timeline.put(day(13), 130);

        NavigableMap<LocalDate, Integer> days =
                timeline.subMap(day(3), true, day(13), false);
        check("dateRangeHalfOpen",
                ordered(days.navigableKeySet())
                        .equals(List.of(day(3), day(5), day(9))));
        check("dateFloor",
                timeline.floorEntry(day(4)).getKey().equals(day(3)));
        check("dateCeiling",
                timeline.ceilingEntry(day(4)).getKey().equals(day(5)));
        check("dateDescendingOrder",
                ordered(timeline.descendingKeySet())
                        .equals(List.of(day(13), day(9), day(5),
                                day(3), day(1))));
        check("dateDescendingRange",
                ordered(timeline.descendingMap()
                        .subMap(day(13), true, day(3), false)
                        .navigableKeySet())
                        .equals(List.of(day(13), day(9), day(5))));
        check("dateAscendingWrongOrderRejected",
                throwsType(IllegalArgumentException.class,
                        () -> timeline.subMap(day(13), true,
                                day(3), true)));

        timeline.put(day(7), 70);
        check("dateRangeLiveInsert",
                ordered(days.navigableKeySet())
                        .equals(List.of(day(3), day(5),
                                day(7), day(9))));
        days.remove(day(5));
        check("dateRangeRemovalChangesOriginal",
                !timeline.containsKey(day(5)));
        check("dateRangeOutOfRangePutRejected",
                throwsType(IllegalArgumentException.class,
                        () -> days.put(day(1), 999)));
        check("dateHeadExclusive",
                ordered(timeline.headMap(day(9), false)
                        .navigableKeySet())
                        .equals(List.of(day(1), day(3), day(7))));
        check("dateTailInclusive",
                ordered(timeline.tailMap(day(9), true)
                        .navigableKeySet())
                        .equals(List.of(day(9), day(13))));

        NavigableSet<String> caseInsensitive =
                new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
        check("comparatorCanCollapseDistinctEquals",
                caseInsensitive.add("Alpha")
                        && !caseInsensitive.add("ALPHA")
                        && caseInsensitive.size() == 1);

        NavigableMap<Integer, String> concurrent =
                new ConcurrentSkipListMap<>();
        concurrent.put(10, "TEN");
        concurrent.put(30, "THIRTY");
        check("concurrentNavigableFloor",
                concurrent.floorKey(20) == 10);
        NavigableMap<Integer, String> concurrentRange =
                concurrent.subMap(10, true, 30, false);
        concurrent.put(20, "TWENTY");
        check("concurrentRangeLiveView",
                concurrentRange.containsKey(20));
        check("concurrentRejectsNullValue",
                throwsType(NullPointerException.class,
                        () -> concurrent.put(40, null)));

        System.out.println("checks=" + count + "/" + count);
    }
}
```

**Note on source:** `throwsType` is only a helper to check the **exact exception type**; catching `Throwable` is confined to the test helper and is not a recommended error-handling pattern for business code. In real applications, catch appropriate checked/runtime exceptions and preserve the root cause.

### 12.2. Run Commands

```bash
javac --release 17 -encoding UTF-8 NavigableRangeDemo.java
java NavigableRangeDemo
```

`java.util`, `java.time`, and `java.util.concurrent` belong to the standard **`java.base`** module; no external libraries or `--add-opens` are needed. The code requires no database, creates no files, and opens no network connections.

### 12.3. Verified Exact Stdout

```text
setNaturalOrder=PASS
setFloorExact=PASS
setLowerStrict=PASS
setCeilingExact=PASS
setHigherStrict=PASS
setFloorBetween=PASS
setCeilingBetween=PASS
setBelowMinIsNull=PASS
setAboveMaxIsNull=PASS
setHalfOpenRange=PASS
setClosedRange=PASS
setHeadExclusive=PASS
setTailExclusive=PASS
setEqualClosedSingleton=PASS
setEqualHalfOpenEmpty=PASS
setDescendingView=PASS
setDescendingFloorUsesComparator=PASS
setDescendingCeilingUsesComparator=PASS
setDescendingRangeReverseBounds=PASS
setDescendingWrongOrderRejected=PASS
setViewSeesBackingInsert=PASS
setViewRemovalChangesBacking=PASS
setViewInsertChangesBacking=PASS
setOutOfRangeInsertRejected=PASS
setDescendingPollFirstRemovesLargest=PASS
setPollLastRemovesLargestRemaining=PASS
setEmptyPollReturnsNull=PASS
setEmptyFirstThrows=PASS
setNaturalNullRejected=PASS
mapFloorThreshold=PASS
mapCeilingThreshold=PASS
mapLowerStrict=PASS
mapHigherStrict=PASS
mapFloorExact=PASS
mapBelowMinimumNull=PASS
mapAboveMaximumNull=PASS
mapFirstAndLast=PASS
mapHalfOpenRange=PASS
mapViewSeesBackingInsert=PASS
mapViewInsertChangesBacking=PASS
mapOutOfRangeInsertRejected=PASS
mapViewRemovalChangesBacking=PASS
mapDescendingOrder=PASS
mapDescendingSubMapReverseBounds=PASS
mapKeySetRemoveChangesBacking=PASS
mapKeySetCannotAdd=PASS
mapNavigationEntryIsSnapshot=PASS
mapNavigationEntrySetValueUnsupported=PASS
mapNullValueVsAbsent=PASS
mapNaturalNullKeyRejected=PASS
mapEmptyFirstEntryReturnsNull=PASS
mapEmptyFirstKeyThrows=PASS
dateRangeHalfOpen=PASS
dateFloor=PASS
dateCeiling=PASS
dateDescendingOrder=PASS
dateDescendingRange=PASS
dateAscendingWrongOrderRejected=PASS
dateRangeLiveInsert=PASS
dateRangeRemovalChangesOriginal=PASS
dateRangeOutOfRangePutRejected=PASS
dateHeadExclusive=PASS
dateTailInclusive=PASS
comparatorCanCollapseDistinctEquals=PASS
concurrentNavigableFloor=PASS
concurrentRangeLiveView=PASS
concurrentRejectsNullValue=PASS
checks=67/67
```

There are **67 PASS assertion labels and one summary line**. No identity hashes, dynamic timestamps, or environment data are printed, so stdout is deterministic for this test run. A JDK may emit additional output outside stdout if run with special flags; the default command above uses no extra flags.

## 13. Explaining the Test Groups

### 13.1. Set: Checks 1–29

Starting from `[10,20,35,50,80]`:

- `setFloorExact/setLowerStrict/setCeilingExact/setHigherStrict` verify the difference between inclusivity and strictness at the exact threshold.
- `setFloorBetween/setCeilingBetween` verify an absent target (34).
- `setBelowMinIsNull/setAboveMaxIsNull` verify when no matching element exists.
- `setHalfOpenRange/setClosedRange/setHeadExclusive/setTailExclusive` ensure exact bounds without accidentally including extra elements.
- `setEqualClosedSingleton/setEqualHalfOpenEmpty` catch equal-endpoint edge cases.
- `setDescendingView` and `setDescendingFloorUsesComparator/setDescendingCeilingUsesComparator` demonstrate that reversed ordering **affects `floor`/`ceiling` semantics**.
- `setDescendingRangeReverseBounds/setDescendingWrongOrderRejected` test `subSet` arguments under a reversed comparator.
- `setViewSeesBackingInsert/setViewRemovalChangesBacking/setViewInsertChangesBacking` prove bidirectional backed views.
- `setOutOfRangeInsertRejected` protects view bounds.
- `setDescendingPollFirstRemovesLargest/setPollLastRemovesLargestRemaining` demonstrate that `poll` mutates the set.
- `setEmptyPollReturnsNull/setEmptyFirstThrows` distinguish empty collection behaviors.
- `setNaturalNullRejected` confirms natural-order `TreeSet<Integer>` rejects `null` queries.

### 13.2. Map: Checks 30–52

- `mapFloorThreshold/mapCeilingThreshold`: selects `PLUS` for score 180 and `PRO` as the next threshold.
- `mapLowerStrict/mapHigherStrict/mapFloorExact`: strict/inclusive behavior when the key equals a threshold.
- `mapBelowMinimumNull/mapAboveMaximumNull`: boundary checks.
- `mapFirstAndLast`: first and last keys.
- `mapHalfOpenRange`: only keys in `[100,500)`.
- `mapViewSeesBackingInsert/mapViewInsertChangesBacking/mapViewRemovalChangesBacking`: view linked to the backing map.
- `mapOutOfRangeInsertRejected`: view rejects putting keys outside bounds.
- `mapDescendingOrder/mapDescendingSubMapReverseBounds`: range under a reverse comparator.
- `mapKeySetRemoveChangesBacking` and `mapKeySetCannotAdd`: key set view supports `remove`, not `add`.
- `mapNavigationEntryIsSnapshot/mapNavigationEntrySetValueUnsupported`: entry returned by `floorEntry` is a snapshot, not a mutable map handle.
- `mapNullValueVsAbsent`: an existing key with a `null` value is still a real mapping.
- `mapNaturalNullKeyRejected`: natural-order `TreeMap` rejects `null` keys.
- `mapEmptyFirstEntryReturnsNull/mapEmptyFirstKeyThrows`: empty map `firstEntry` vs `firstKey` difference.

### 13.3. Date Data: Checks 53–63

- `dateRangeHalfOpen`: only days 03, 05, 09 in `[03,13)`.
- `dateFloor/dateCeiling`: look up the record immediately before/after day 04.
- `dateDescendingOrder/dateDescendingRange`: reversed date ordering and reversed bounds.
- `dateAscendingWrongOrderRejected`: ascending map range from day 13 down to 03 is invalid.
- `dateRangeLiveInsert/dateRangeRemovalChangesOriginal`: changes via backing map or view are visible immediately.
- `dateRangeOutOfRangePutRejected`: cannot insert day 01 through a window starting at 03.
- `dateHeadExclusive/dateTailInclusive`: two separate single-sided boundary styles.

### 13.4. Comparator and Concurrent: Checks 64–67

- `comparatorCanCollapseDistinctEquals`: case-insensitive comparator treats `"Alpha"` and `"ALPHA"` as the same position.
- `concurrentNavigableFloor`: `ConcurrentSkipListMap` still supports key navigation.
- `concurrentRangeLiveView`: concurrent map returns a range view backed by the underlying data.
- `concurrentRejectsNullValue`: rejects `null` values.

The `ConcurrentSkipListMap` checks here are **not a multi-threaded load test**; they only verify method contracts and behavior in a single JVM/thread. Separate concurrency/atomicity tests are needed if an application has multiple writers.

## 14. Real-World Problem Models and API Selection

### 14.1. Fee or Discount Tier Lookup by Threshold

Data:

```text
0   -> START
100 -> PLUS
250 -> PRO
500 -> ELITE
```

Looking up score 180:

```java
Map.Entry<Integer,String> tier = tiers.floorEntry(180);
String packageName = tier == null ? "NOT_ELIGIBLE" : tier.getValue();
```

This is a snippet; `"NOT_ELIGIBLE"` is only an illustrative policy and must match system rules. To find the distance to the next tier:

```java
Integer nextThreshold = tiers.higherKey(180); // 250.
```

If score is 250 and you want the next tier, `higherKey(250)` yields 500; do not use `ceilingKey(250)` because that returns 250 again.

### 14.2. Time-Based History Queries

`NavigableMap<LocalDate,Event>` can return events over a date range:

```java
NavigableMap<LocalDate, Event> result =
        eventMap.subMap(startInclusive, true, endExclusive, false);
```

This is a **code snippet requiring `Event`, `eventMap`, and parameters in the application**, not standalone compilable code. For multiple events on the same day, a `TreeMap<LocalDate,Event>` holds **only one value per date key**; to store multiple events per day, use `Map<LocalDate,List<Event>>` or a composite key `(timestamp, eventId)` with a consistent comparator.

### 14.3. Finding Observations Before/After a Timestamp

For sensor/price readings:

- `floorEntry(t)` finds the sample at or before `t`.
- `ceilingEntry(t)` finds the sample at or after `t`.
- `subMap(from,true,to,false)` selects history in the range.

Data quality checks are still required: the prior sample may be too old, a missing value may not mean 0, and the range may be empty. `NavigableMap` does not compute interpolation or time-weighted averages automatically.

### 14.4. Overlapping Threshold Intervals?

`NavigableMap` organizes data by **a single ordered key**, so it does not fully represent multi-dimensional overlapping intervals via `floorEntry` alone. For instance, if one rule applies from 100 to 300 and another from 200 to 500, you need an interval structure, rule precedence, or an appropriate database rather than assuming `floorEntry` gives "all applicable rules."

### 14.5. Priority Queue by Ordered Key

`TreeMap<Integer,List<Job>>` can retrieve the highest/lowest key, yet `pollFirstEntry()/pollLastEntry()` **removes the entire mapping** at that key; if one key holds multiple jobs, handling must be explicit. In concurrent environments, proper atomic operations and policies are needed; do not treat `TreeMap` as a thread-safe priority queue.

## 15. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Using `lower` instead of `floor` when score exactly matches 100. | Picks lower tier. | `floorKey/Entry` when equality is allowed. |
| Using `ceiling` instead of `higher` for "next tier". | Returns current tier again. | `higher` for strictly greater. |
| Assuming `floor` is always ascending numeric. | Wrong on `descendingSet/Map`. | Interpret according to current comparator. |
| Not checking `null` from `floor/ceiling`. | NPE/unboxing or wrong fallback. | Null-check and explicit policy. |
| Using `subMap(start,end)` thinking end is inclusive. | Missing or double-counted boundary. | Use boolean overloads, `[start,end)`. |
| Swapping from/to in the wrong order. | `IllegalArgumentException`. | Order bounds by collection/view comparator. |
| Using `headMap` instead of `tailMap`. | Selects wrong side of threshold. | Check `<` vs `≥` first. |
| Thinking `subMap` is an independent copy. | Mutating view removes original data. | Copy with `new TreeMap<>(view)` if needed. |
| Removing via `navigableKeySet` thinking the map is unaffected. | Deletes real mapping. | Only remove intentionally. |
| Calling `navigableKeySet().add(key)`. | `UnsupportedOperationException`. | `map.put(key,value)`. |
| Using `pollFirstEntry` just to read. | Deletes first entry from map. | `firstEntry` to read. |
| Reading `firstKey` on an empty map. | `NoSuchElementException`. | `firstEntry()==null` or check `isEmpty`. |
| Thinking `floorEntry` is a live entry. | `setValue` fails; snapshot becomes stale. | `map.put(entry.getKey(),newValue)`. |
| Using `map.get(k)==null` to prove key absence. | Wrong if `TreeMap` stores `null` values. | `containsKey(k)`. |
| Calling `floorKey(null)` on natural-order `TreeMap`. | NPE. | Do not use `null` keys. |
| Comparator inconsistent with equality. | Distinct keys/elements get collapsed. | Align comparator with business identity. |
| Putting duplicate timestamp keys in a `Map` expecting all events kept. | Old value gets overwritten. | Composite key or list values. |
| Modifying `TreeMap` during iterator traversal without sync. | Exception or undefined behavior. | Separate mutation phase or use proper concurrency design. |
| Thinking `ConcurrentSkipListMap` performs multi-step range transactions automatically. | Races/inconsistent reports. | Snapshotting/versioning/locking as needed. |
| Using `Collections.unmodifiableNavigableMap(view)` as a snapshot. | Wrapper changes when backing map changes. | Copy first, then wrap read-only. |
| Assuming O(log n) for any query + scan of k entries. | Underestimates latency. | Account for scanning k results too. |

## 16. Production Test Matrix

For a tier-selection API using `floorEntry(score)`:

| Case | Sample Input | Expected |
| --- | --- | --- |
| Below min | `-1` | No entry; explicit fallback policy. |
| Equal to min | `0` | START. |
| Between thresholds | `180` | PLUS (threshold 100). |
| Equal to threshold | `250` | PRO. |
| Above max | `999` | ELITE (if policy is highest achieved tier). |
| Empty map | No tiers | `floorEntry` returns `null`. |
| Missing value | Key exists with `null` value | Do not confuse with absent key. |
| Reverse comparator | Descending map | Re-verify `floor/ceiling` by comparator. |

For date-range queries:

| Case | Start/End | Expected |
| --- | --- | --- |
| Standard range | `[03,13)` | Days 03, 05, 09; excludes 13. |
| Equal endpoints, both inclusive | `[03,03]` | Only day 03 if present. |
| Equal endpoints, end exclusive | `[03,03)` | Empty. |
| Reversed bounds | `from > to` | `IllegalArgumentException` per comparator. |
| No data points | Range contains no keys | Empty view, not `null`. |
| Backing mutation | Put day 07 after creating view | View immediately sees 07. |
| Out-of-bounds put via view | Put day 01 into `[03,13)` | `IllegalArgumentException`. |
| Snapshot | Copy before backing changes | Copy preserves data at creation time. |

**Distinguishing unit tests from integration tests:** The 67 assertions in this lesson run entirely in memory; they verify Java Collections Framework behavior and do not replace integration tests for database consistency, timezone policy, end-to-end latency, or real application concurrency races.

## 17. Extension Exercises

**A — Threshold lookup.** From `[10,20,35,50,80]`, record results of `lower(35)`, `floor(35)`, `ceiling(35)`, and `higher(35)`; explain strict vs inclusive.

**B — Nonexistent target.** Try `floor(34)` and `ceiling(34)`; distinguish "no exact key" from "no candidate".

**C — Min/max boundaries.** Try `lower(10)`, `higher(80)`, `floor(-100)`, `ceiling(1000)`, and write proper null-handling.

**D — Half-open interval.** Write `subSet(20,true,50,false)` and verify 50 is excluded.

**E — Equal endpoints.** Try `subSet(35,true,35,true)` and `subSet(35,true,35,false)`.

**F — Live view.** Create a view then add 40 to the base; afterward remove 35 through the view. Observe two-way updates.

**G — Bound protection.** Try `window.add(99)` and observe `IllegalArgumentException`; do not catch and silently write out of range.

**H — Descending semantics.** Use `descendingSet.floor(36)` and `descendingSet.ceiling(36)`; explain why they flip relative to the natural-order set.

**I — Reverse range.** Create `descendingSet.subSet(80,true,35,true)` and compare with `subSet(35,true,80,true)`.

**J — Mutating poll.** Compare `first()`, `pollFirst()`, `last()`, and `pollLast()` before and after mutation.

**K — Map tier.** Use `floorEntry(180)` to select `PLUS` and `higherEntry(180)` to get the next tier.

**L — Entry snapshot.** Save `floorEntry(400)`, replace the value of key 400 in the base map; explain why the captured entry does not change.

**M — Key set view.** Remove a key via `navigableKeySet` and inspect the base map; try `add` and explain the exception.

**N — Null value.** Put a `null` value for key 400 in the map, and compare `get`, `containsKey`, and `floorEntry`.

**O — Date range.** Use `LocalDate` and `subMap(start,true,end,false)`, verifying the end date is excluded.

**P — Report copy.** Use `new TreeMap<>(range)` to create a snapshot, mutate the backing map, and compare the two maps.

**Q — Comparator identity.** Use a case-insensitive comparator and keys `Alpha/ALPHA`; explain why only one key is kept.

**R — Concurrency.** Compare `TreeMap` with `ConcurrentSkipListMap` regarding weakly consistent iterators, null values, and atomicity of compound operations.

**S — Data pagination.** Design an API to export keys in `[start,end)` with a record-count cap, avoiding materializing a huge map all at once.

**T — Production.** Write a collection selection runbook based on key count, access patterns, write frequency, concurrency, and snapshot consistency requirements.

## 18. Self-Check Questions

**1. How does `NavigableSet` differ from `Set`?** — It is ordered and supports nearest-element lookups and range views.

**2. How does `NavigableMap` differ from `HashMap`?** — Keys are ordered, supporting `floor/ceiling` and `subMap/descendingMap`.

**3. How do `lower` and `floor` differ?** — `lower` is `<`, `floor` is `≤` according to the comparator.

**4. How do `ceiling` and `higher` differ?** — `ceiling` is `≥`, `higher` is `>` according to the comparator.

**5. If no candidate exists, what does `floor` return?** — `null` (for natural-order `TreeSet/TreeMap` as in the lesson).

**6. Does `floor` include a key equal to the threshold?** — Yes.

**7. Does default `subMap(from,to)` include the end?** — No, it defaults to `[from,to)`.

**8. What interval is `subSet(from,true,to,true)`?** — `[from,to]`.

**9. What happens if `from` is greater than `to`?** — `IllegalArgumentException` under the map/set ordering.

**10. Is `subMap` an independent copy or a view?** — A view backed by the map; modifying through the view can change the base.

**11. Can you put a key outside the range through `subMap`?** — No, the `TreeMap` view throws `IllegalArgumentException`.

**12. Does `descendingMap` flip the meaning of `floor/ceiling`?** — Yes, relations follow the reverse comparator.

**13. In what order does a descending `subMap` take endpoints?** — According to the reversed comparator of the descending map.

**14. Can you call `navigableKeySet.add(key)`?** — No, the key set view has no value to create a mapping.

**15. What does `navigableKeySet.remove(key)` do?** — Removes the original mapping.

**16. Does `floorEntry` return a mutable reference that always reflects the map?** — No, a navigation entry is a snapshot; `setValue` does not update the underlying map.

**17. How does `firstKey` on an empty map differ from `firstEntry`?** — `firstKey` throws `NoSuchElementException`; `firstEntry` returns `null`.

**18. Does `pollFirstEntry` remove the entry?** — Yes.

**19. Should you use `map.get(k)==null` to prove a key is absent?** — No, `TreeMap` can store `null` values; use `containsKey`.

**20. Are `TreeMap/TreeSet` thread-safe by default?** — No.

**21. Does `ConcurrentSkipListMap` allow `null` values?** — No.

**22. Is a `ConcurrentSkipListMap` iterator an atomic snapshot?** — No, it is weakly consistent.

**23. Does the comparator affect key uniqueness?** — Yes, `compare(a,b)==0` causes `TreeSet/TreeMap` to treat them as the same key/element.

**24. What should you use to query history from day 03 to before day 13?** — `subMap(day03,true,day13,false)`.

**25. How do you get an independent snapshot from a range view?** — Copy using `new TreeMap<>(view)` or `new TreeSet<>(view)` and optionally wrap as unmodifiable.

**26. How many conditions did the exercise verify?** — **67/67 PASS** with code compiled targeting Java 17.

## 19. Current Official Documentation

- [Oracle Java SE 26 — NavigableSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/NavigableSet.html): `lower/floor/ceiling/higher`, `subSet/headSet/tailSet`, views, descending, and poll.
- [Oracle Java SE 26 — NavigableMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/NavigableMap.html): `*Key/*Entry`, entry snapshots, bounds, key views, `descendingMap`, first/poll entries.
- [Oracle Java SE 26 — TreeSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html): `TreeMap`-backed implementation, basic O(log n), comparator/equals, and thread-safety.
- [Oracle Java SE 26 — TreeMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeMap.html): sorted map operations, backed `subMap` views, `null`, and concurrency contracts.
- [Oracle Java SE 26 — Comparator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): total ordering and consistency with `equals`.
- [Oracle Java SE 26 — ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html): concurrent sorted map, weakly consistent iterators, and no `null` values.
- [Oracle Java SE 26 — ConcurrentSkipListSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentSkipListSet.html): concurrent navigable set, weakly consistent iterators, `size` considerations.
- [Oracle Java SE 26 — Collections](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html): unmodifiable/synchronized wrappers and usage.
- [Oracle Java SE 26 — LocalDate](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html): immutable date-only type and natural ordering.
- [Oracle Java SE 17 — NavigableSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/NavigableSet.html): API used in the Java 17 example.
- [Oracle Java SE 17 — NavigableMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/NavigableMap.html): API used in the Java 17 example.

**Summary:** Use **`NavigableSet`** when you only need ordered milestones, and **`NavigableMap`** when milestones carry associated data. Pick the right **strict/inclusive** methods, express intervals explicitly as **`[from,to)`**, remember **`subSet/subMap` are live views**, and understand that **reverse ordering flips both `floor/ceiling` and bound ordering**. Handle `null`/empty/map entry snapshots carefully, avoid comparators that break equality assumptions, and pick an appropriate concurrent structure when multiple threads are involved. The lesson's Java 17+ example passed **67/67 checks**, from threshold lookups to date ranges and view mutations.
