# `forEach`, `search`, and `reduce` on ConcurrentHashMap (Java 8+)

> **Topic:** ConcurrentHashMap. This lesson covers the current bulk operations of `java.util.concurrent.ConcurrentHashMap`: `forEach` for traversal, `search` for finding a result, `reduce` for combining data, along with `Keys`, `Values`, `Entries` variants and primitive reductions. These APIs were introduced in Java 8 and remain maintained in modern JDKs.

## 1. Objectives

After this lesson, you will know how to: choose bulk `forEach` over `Map.forEach` when controlling a parallelism threshold; use `search` with the **non-null = found** convention; use `reduce` with an associative/commutative combining function; handle `null` as a filter signal in transformers; pick a `parallelismThreshold`; avoid non-thread-safe side effects; understand weak consistency and avoid treating a bulk scan as a transactional snapshot; and verify runnable Java programs including empty-map cases.

## 2. ConcurrentHashMap fundamentals

`ConcurrentHashMap<K,V>` allows multiple threads to read and update concurrently without locking the entire map for every operation. Individual operations such as `get`, `put`, `replace`, `compute`, and `merge` have their own concurrency contracts. However, **a whole-map traversal/aggregation is not automatically an atomic transaction**.

```java
ConcurrentHashMap<String, Integer> map = new ConcurrentHashMap<>();
map.put("alpha", 10);
map.put("beta", 20);
map.put("gamma", 30);
map.put("delta", 40);
```

The tests with exact expected outputs below use a **map that is not modified while bulk operations run**. This is important: if a concurrent writer adds/removes/updates entries, traversal results may reflect a mix of states from multiple points in time.

### 2.1. No null keys or null values

`ConcurrentHashMap` does not allow `null` keys or values. Consequently, bulk `search` and mapped reductions can adopt the convention that `null` means **no contribution**.

```java
ConcurrentHashMap<String, Integer> values =
        new ConcurrentHashMap<>();

// values.put("missing", null); // NullPointerException.
```

If the application needs to represent a "no data yet" state, use a value object/enum with explicit states rather than using `null` as a valid mapping. `get(key) == null` means there is currently no mapping at that key.

### 2.2. Weakly consistent, not a snapshot

`ConcurrentHashMap`'s bulk operations have concurrent properties: they can proceed while other threads are updating the map. However, **there is no guarantee that all keys/values are observed at the same instant**. A `reduce` running amidst multiple puts/removes may reflect a combination of old and new values.

A `get(key)` returning non-null has a *happens-before* relationship with the corresponding insertion/update of that mapping; that does **not imply** a bulk operation produces a whole-map atomic snapshot. For financial ledgers, inventory totals requiring an exact cutoff, or logic demanding transactional consistency, choose a dedicated synchronization/snapshot mechanism.

## 3. Overview of the bulk method groups

| Task | Over key-value | Over keys | Over values | Over entries |
| --- | --- | --- | --- | --- |
| Traverse | `forEach` | `forEachKey` | `forEachValue` | `forEachEntry` |
| Search | `search` | `searchKeys` | `searchValues` | `searchEntries` |
| Combine | `reduce` | `reduceKeys` | `reduceValues` | `reduceEntries` |
| Primitive combine | `reduceToInt/Long/Double` | `reduceKeysTo...` | `reduceValuesTo...` | `reduceEntriesTo...` |

All of these bulk methods take `long parallelismThreshold` as their first parameter. They are not guaranteed to execute in parallel in every case, and they do not automatically create a snapshot of the map.

### 3.1. `parallelismThreshold`

`parallelismThreshold` is the **estimated** map size threshold for considering splitting the operation into parallel subtasks:

- `Long.MAX_VALUE`: suppresses all parallel splitting of the bulk operation.
- `1L`: allows maximal parallel splitting according to the library's execution mechanism.
- An intermediate value such as `10_000L`: attempts splitting when the estimated size is large enough.

This is **not the number of threads**, nor a fixed number of elements per worker. Parallel bulk operations use `ForkJoinPool.commonPool()`. Whether multiple threads collaborate depends on map size, callback weight, system resources, and pool parallelism. For small maps, scheduling overhead can outweigh the benefit; benchmark with real data/operations before optimizing.

## 4. forEach: safe mapping traversal

Distinguish the two overloads:

```java
map.forEach((key, value) -> {
    // forEach from Map, does not take a parallelism threshold.
});

map.forEach(1L, (key, value) -> {
    // Bulk forEach from ConcurrentHashMap, with threshold.
});
```

Bulk signature:

```java
void forEach(long parallelismThreshold,
             BiConsumer<? super K, ? super V> action);
```

The callback receives both key and value; the return type is `void`. Bulk traversal **guarantees no order**—not insertion order, alphabetical order, or `toString()` order. Do not assume the callback always runs on the main thread or on a single thread when threshold is 1.

### 4.1. Counting callbacks with LongAdder

```java
LongAdder counter = new LongAdder();
map.forEach(1L, (key, value) -> counter.increment());
long visited = counter.sum();
```

This snippet requires `java.util.concurrent.atomic.LongAdder`. On the quiescent sample map, `visited == 4`. If callbacks may run in parallel, do not use `int[] count={0}` and increment `count[0]++` — that has a data race. If the map is changing, the visit count is not a reliable snapshot count.

### 4.2. forEach with transformer, null means "skip"

Transformer overload:

```java
<U> void forEach(long parallelismThreshold,
        BiFunction<? super K, ? super V, ? extends U> transformer,
        Consumer<? super U> action);
```

If the transformer returns `null`, `action` is **not called** for that element. You can filter and transform before the callback without allocating an intermediate list.

```java
Set<String> highKeys = ConcurrentHashMap.<String>newKeySet();
map.forEach(1L,
        (key, value) -> value >= 30 ? key : null,
        highKeys::add);
```

The result set contains `delta` and `gamma`. `ConcurrentHashMap.newKeySet()` is suitable for callbacks that may run concurrently. To print results in order **after `forEach` returns**, build `new TreeSet<>(highKeys)`; never print directly inside the callback and assert log ordering.

### 4.3. forEachKey, forEachValue, forEachEntry

```java
map.forEachKey(1L, key -> {
    // Process key.
});

map.forEachValue(1L, value -> {
    // Process value.
});

map.forEachEntry(1L, entry -> {
    // entry.getKey(), entry.getValue().
});
```

This group has similar transformer overloads. `Map.Entry` instances in bulk operations do not support `setValue`; do not use an entry callback to mutate mappings directly. To update values per key, design a separate flow using atomic map methods such as `compute` or `merge`; do not rely on modifying during a bulk traversal.

## 5. search: returning a single non-null result

Signature:

```java
<U> U search(long parallelismThreshold,
        BiFunction<? super K, ? super V, ? extends U> searchFunction);
```

`searchFunction` returns:

- `null`: this element produced no result; continue searching.
- A **non-null** value: a matching result; the search may stop further processing and return that value.

```java
String found = map.search(1L,
        (key, value) -> value == 30 ? key : null);
// "gamma", because the condition matches only one entry.

String missing = map.search(1L,
        (key, value) -> value > 100 ? key : null);
// null.
```

If **multiple** elements match, which result is picked can vary depending on execution scheduling. `search` does not promise to find the first element by key order, the largest, or the smallest. Even once found, some parallel callbacks may have already started; **do not use a `search` callback to perform once-only side effects**.

If you already know the key, `map.get(key)` is usually more appropriate. If you need **all** matches, use traversal/collection into an appropriate synchronized structure instead of `search` (since `search` returns at most one value).

### 5.1. searchKeys, searchValues, searchEntries

```java
String foundKey = map.searchKeys(1L,
        key -> key.equals("alpha") ? key : null);

Integer foundValue = map.searchValues(1L,
        value -> value == 40 ? value : null);

String foundEntry = map.searchEntries(1L,
        entry -> entry.getValue() == 20
                ? entry.getKey() : null);
```

On the unchanged sample map, the results are `alpha`, `40`, and `beta`, respectively. `searchEntries` receives an entry, making it convenient to write conditions combining both key and value. Null still means "not found."

## 6. reduce: combining data into one result

A reduction can be thought of as two steps: (1) selecting/transforming contributing elements, (2) combining contributions. For parallel bulk reduction, the reducer must be:

- **Associative:** `combine(combine(a,b),c) == combine(a,combine(b,c))`.
- **Commutative:** `combine(a,b) == combine(b,a)`.

Do not use subtraction or order-dependent string concatenation as a reducer when deterministic results are required. Non-overflowing integer addition and min/max under a total order are simple choices. Handle overflow for large sums and note that floating-point addition is not strictly associative due to rounding.

### 6.1. reduceValues without a transformer

```java
Integer sum = map.reduceValues(1L, Integer::sum);
// 10 + 20 + 30 + 40 = 100.
```

Object reduction signature for values:

```java
V reduceValues(long parallelismThreshold,
               BiFunction<? super V, ? super V, ? extends V> reducer);
```

There is no fixed accumulation order; only use order-independent reducers. On an empty map, this method returns `null`, rather than returning 0 automatically.

### 6.2. reduce(key,value) and filtering with null

```java
Integer sumAtLeast20 = map.reduce(
        1L,
        (key, value) -> value >= 20 ? value : null,
        Integer::sum);
// 20 + 30 + 40 = 90.
```

Conceptual signature:

```java
<U> U reduce(long parallelismThreshold,
        BiFunction<? super K, ? super V, ? extends U> transformer,
        BiFunction<? super U, ? super U, ? extends U> reducer);
```

If the transformer returns `null`, that element **does not contribute** to the reduction. For object reductions, `null` also signals **no contributions**, such as an empty map or when all mappings are filtered out.

### 6.3. reduceValues with a transformer

```java
Integer highSum = map.reduceValues(
        1L,
        value -> value >= 30 ? value : null,
        Integer::sum);
// 30 + 40 = 70.
```

If only values are needed, `reduceValues` states intent more clearly than the key/value variant.

### 6.4. reduceKeys and reduceEntries

```java
String lexicographicSmallest = map.reduceKeys(
        1L,
        (left, right) -> left.compareTo(right) <= 0
                ? left : right);
// "alpha".
```

For entries, take the entry with the largest value. If there are **equal values**, define a tie-break so the reducer remains order-independent:

```java
Map.Entry<String, Integer> maxEntry = map.reduceEntries(1L,
        (a, b) -> {
            int c = Integer.compare(a.getValue(), b.getValue());
            if (c > 0) return a;
            if (c < 0) return b;
            return a.getKey().compareTo(b.getKey()) >= 0 ? a : b;
        });
// delta=40 in the example map.
```

A reducer choosing max by `(value,key)` is associative and commutative when the comparator is consistent. Do not call `setValue` on the entry returned by a bulk operation.

## 7. Primitive reductions and identity basis

Forms like `reduceValuesToInt`, `reduceValuesToLong`, `reduceToLong`, `reduceEntriesToDouble`, etc. take a primitive-returning transformer, a `basis`, and a reducer.

```java
long totalLong = map.reduceValuesToLong(
        1L, Integer::longValue, 0L, Long::sum);
// 100.

long filteredLong = map.reduceToLong(
        1L,
        (key, value) -> value >= 20 ? value.longValue() : 0L,
        0L, Long::sum);
// 90.
```

`basis` must be the **identity** of the reducer: it may be used across multiple parallel subtasks. Do not assume `basis` is added **only once** at the start of the computation.

| Combining operation | Correct basis | Wrong example |
| --- | --- | --- |
| Sum `a+b` | 0 / 0L / 0.0 | 1 corrupts the sum |
| Product `a*b` | 1 | 0 forces the result to 0 |
| Min | MAX_VALUE | 0 when all values are positive |
| Max | MIN_VALUE | 0 when all values are negative |

With primitive transformers, **there is no null**; to skip an element in addition, return the identity (0). With object reductions, return `null` to skip. With `double`, floating-point addition can have small discrepancies depending on reduction order; do not use it for accounting money calculations requiring exact precision.

### 7.1. Empty map: object and primitive differ

```java
ConcurrentHashMap<String,Integer> empty =
        new ConcurrentHashMap<>();

Integer noValue = empty.reduceValues(1L, Integer::sum);
// null.

long zero = empty.reduceValuesToLong(
        1L, Integer::longValue, 0L, Long::sum);
// 0.
```

Do not equate `null` with 0 if business policy needs to distinguish "no records at all" from "sum equals 0."


## 8. Complete self-checking Java 8 program

This example combines all three groups—`forEach`, `search`, and `reduce`—including key/value/entry variants, primitive reductions, and an empty map. The map is **not written to while bulk operations run**, so expected values are stable. Because callback order is not guaranteed, set results are sorted with `TreeSet` **after `forEach` completes**. The max-entry reducer uses a key tie-breaker so it does not depend on combination order.

Create the file **`BulkMapDemo.java`** with the following content:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;
import java.util.Set;
import java.util.TreeSet;
import java.util.Map;
import java.util.Arrays;

public class BulkMapDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map = new ConcurrentHashMap<>();
        map.put("alpha", 10);
        map.put("beta", 20);
        map.put("gamma", 30);
        map.put("delta", 40);

        LongAdder visits = new LongAdder();
        map.forEach(1L, (key, value) -> visits.increment());

        Set<String> highKeys = ConcurrentHashMap.<String>newKeySet();
        map.forEach(1L,
                (key, value) -> value >= 30 ? key : null,
                highKeys::add);

        String found = map.search(1L,
                (key, value) -> value == 30 ? key : null);
        String notFound = map.search(1L,
                (key, value) -> value > 100 ? key : null);
        String foundKey = map.searchKeys(1L,
                key -> key.equals("alpha") ? key : null);
        Integer foundValue = map.searchValues(1L,
                value -> value == 40 ? value : null);
        String foundEntry = map.searchEntries(1L,
                entry -> entry.getValue() == 20 ? entry.getKey() : null);

        Integer total = map.reduceValues(1L, Integer::sum);
        Integer subtotal = map.reduce(1L,
                (key, value) -> value >= 20 ? value : null,
                Integer::sum);
        Integer transformed = map.reduceValues(1L,
                value -> value >= 30 ? value : null,
                Integer::sum);
        long totalLong = map.reduceValuesToLong(1L,
                Integer::longValue, 0L, Long::sum);
        long filteredLong = map.reduceToLong(1L,
                (key, value) -> value >= 20 ? value.longValue() : 0L,
                0L, Long::sum);
        String lexicographicKey = map.reduceKeys(1L,
                (x, y) -> x.compareTo(y) <= 0 ? x : y);

        Map.Entry<String, Integer> maxEntry = map.reduceEntries(1L,
                (a, b) -> {
                    int byValue = Integer.compare(
                            a.getValue(), b.getValue());
                    if (byValue > 0) return a;
                    if (byValue < 0) return b;
                    return a.getKey().compareTo(b.getKey()) >= 0 ? a : b;
                });

        AtomicInteger keyVisits = new AtomicInteger();
        AtomicInteger valueVisits = new AtomicInteger();
        AtomicInteger entryVisits = new AtomicInteger();
        map.forEachKey(1L, key -> keyVisits.incrementAndGet());
        map.forEachValue(1L, value -> valueVisits.incrementAndGet());
        map.forEachEntry(1L, entry -> entryVisits.incrementAndGet());

        LongAdder sequentialVisits = new LongAdder();
        map.forEach(Long.MAX_VALUE,
                (key, value) -> sequentialVisits.increment());

        ConcurrentHashMap<String, Integer> empty =
                new ConcurrentHashMap<>();
        Integer emptyReduced = empty.reduceValues(1L, Integer::sum);
        long emptyPrimitive = empty.reduceValuesToLong(1L,
                Integer::longValue, 0L, Long::sum);

        System.out.println("forEach count: " + visits.sum());
        System.out.println("transformed forEach >=30: "
                + new TreeSet<>(highKeys));
        System.out.println("search value 30: " + found);
        System.out.println("search none: " + notFound);
        System.out.println("search keys/values/entries: "
                + foundKey + "/" + foundValue + "/" + foundEntry);
        System.out.println("reduceValues sum: " + total);
        System.out.println("reduce filtered >=20: " + subtotal);
        System.out.println("reduceValues filtered >=30: " + transformed);
        System.out.println("reduceValuesToLong sum: " + totalLong);
        System.out.println("reduceToLong filtered >=20: " + filteredLong);
        System.out.println("reduceKeys lexicographic min: " + lexicographicKey);
        System.out.println("reduceEntries max: " + maxEntry.getKey()
                + "=" + maxEntry.getValue());
        System.out.println("key/value/entry visits: "
                + keyVisits.get() + "/" + valueVisits.get()
                + "/" + entryVisits.get());
        System.out.println("threshold MAX visits: "
                + sequentialVisits.sum());
        System.out.println("empty object/primitive reduction: "
                + emptyReduced + "/" + emptyPrimitive);

        if (visits.sum() != 4
                || !highKeys.equals(new TreeSet<>(
                        Arrays.asList("gamma", "delta")))
                || !"gamma".equals(found) || notFound != null
                || !"alpha".equals(foundKey) || foundValue != 40
                || !"beta".equals(foundEntry)
                || total != 100 || subtotal != 90 || transformed != 70
                || totalLong != 100L || filteredLong != 90L
                || !"alpha".equals(lexicographicKey)
                || !"delta".equals(maxEntry.getKey())
                || maxEntry.getValue() != 40
                || keyVisits.get() != 4 || valueVisits.get() != 4
                || entryVisits.get() != 4
                || sequentialVisits.sum() != 4
                || emptyReduced != null || emptyPrimitive != 0L) {
            throw new AssertionError("Bulk operations mismatch");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ in Java 8 compatibility mode:

```bash
javac --release 8 BulkMapDemo.java
java BulkMapDemo
```

**Test output on OpenJDK 24:**


```text
forEach count: 4
transformed forEach >=30: [delta, gamma]
search value 30: gamma
search none: null
search keys/values/entries: alpha/40/beta
reduceValues sum: 100
reduce filtered >=20: 90
reduceValues filtered >=30: 70
reduceValuesToLong sum: 100
reduceToLong filtered >=20: 90
reduceKeys lexicographic min: alpha
reduceEntries max: delta=40
key/value/entry visits: 4/4/4
threshold MAX visits: 4
empty object/primitive reduction: null/0
Checks passed.
```

Each line is printed after the corresponding bulk operation has returned; therefore, the output does not depend on callback order. `LongAdder`/`AtomicInteger` are safe when callbacks run in parallel. `search` has only one matching entry per condition, avoiding nondeterminism from multiple valid matches. The program checks output using `AssertionError` on mismatch rather than relying on Java `assert`, which can be disabled.

## 9. Notes when using on a map being updated concurrently

### 9.1. Counters, sums, and search under concurrent writes

Suppose thread A traverses/sums, while thread B executes:

```java
map.put("epsilon", 50);
map.remove("beta");
map.replace("gamma", 35);
```

This is an **illustrative snippet** and should not be pasted directly into the deterministic test above. In a live situation, a bulk operation may have observed some values before the writer changed them and other values after. The result is **not required** to equal either the pre-update sum or the post-update sum.

Even `mappingCount()` or `size()` during concurrent writes should not be treated as an absolute transactional snapshot for audit logic. If the application needs consistent calculation at a cutoff point, use business-layer synchronization, a safely built snapshot, or a store supporting transactions; `ConcurrentHashMap` itself does not provide atomic whole-map scans.

### 9.2. Do not modify the map itself inside a bulk callback

Bulk operations are designed for functions that are generally **order-independent** and **low-state-impact**. Having a callback modify the map itself makes traversed contents and results hard to determine, and can cause contention and business bugs. If per-key updates are needed, use `compute`, `computeIfPresent`, or `merge` per the per-mapping atomic contract in a separate, clearly designed workflow.

### 9.3. Search does not guarantee "only one callback finds a match"

When multiple results can satisfy the condition, `search` only **returns one** non-null result, yet multiple `searchFunction` calls may already have run across subtasks. Do not attach "send notification, deduct money, delete data" to `searchFunction` hoping to act on only one result. Separate the selection step from the side-effect step, with re-validation if data may have changed.

### 9.4. Reductions must be mathematically sound

Do not use reducers like `(a,b)->a-b` or `(a,b)->a+"/"+b` if you want a result independent of parallel order. When finding a max/min entry, specify a consistent tie-break rule. For primitive basis, use the **identity**, not an arbitrary default value. For currency, do not use `double` reduction expecting exact decimal precision across combination orders; use exact monetary representations and suitable consistency mechanisms.

### 9.5. Performance does not automatically improve with a small threshold

With four mappings and a callback that only increments a counter, spawning subtasks can be more expensive than sequential traversal. `1L` in the demo is meant for **practicing the parallel API**, not as a performance recommendation. On large datasets, compare `Long.MAX_VALUE`, `1L`, and a few intermediate thresholds using realistic workload benchmarks. Manage load on `ForkJoinPool.commonPool` and avoid long blocking I/O callbacks without a dedicated concurrency strategy.

## 10. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Assuming `forEach(1L,...)` always runs concurrently | No guarantee on actual thread count | Use threshold to tune, measure performance |
| Asserting order of callback output | `ConcurrentHashMap` has no stable iteration order | Collect into a thread-safe structure, sort afterward |
| Calling `ArrayList.add` from parallel callbacks | Race/corruption because `ArrayList` is not thread-safe | Concurrent collection or safe merging |
| Incrementing an `int` via `count++` in a callback | Lost updates | `LongAdder` / `AtomicInteger` |
| Using `search` to return the "first" record | No deterministic order | Pick using a reducer/total order if needed |
| Using a `searchFunction` with side effects | Multiple invocations may already have run | Pure search function, side effects afterward |
| Assuming `search` encounters null values in the map | `ConcurrentHashMap` forbids null values | Null is only a sentinel |
| Using subtraction or string concatenation in parallel reduce | Result depends on order | Associative + commutative reducer |
| Using basis 1 for sum | Basis may be applied in multiple subtasks | Use identity 0 |
| Calling `reduceValues` on an empty map and unboxing | May throw `NullPointerException` | Check for null or use primitive reduction |
| Assuming the map stays unchanged throughout bulk traversal | No atomic snapshot when writers run | Synchronize/snapshot at the appropriate layer |
| Calling `entry.setValue` in bulk entry operations | Not supported | Use separate atomic map update methods |
| Assuming `search` cancels all other work immediately | Other callbacks may already have started | Do not rely on side effects / exactly-once |
| Assuming parallel is always faster than sequential | Overhead, contention / commonPool | Benchmark and choose threshold |

## 11. Exercises with answers

**Exercise 1.** Count mappings of a quiescent map using bulk `forEach` with threshold 1? — Use `LongAdder` inside `map.forEach(1L,(k,v)->adder.increment())`, and read `adder.sum()` after the operation finishes.

**Exercise 2.** Find the key with value 30 in the sample map? — `map.search(1L,(k,v)->v==30?k:null)` returns `gamma`.

**Exercise 3.** If two entries both match `search`, which entry is returned? — Any available non-null result; order is not guaranteed.

**Exercise 4.** Sum the values 10, 20, 30, 40? — `map.reduceValues(1L,Integer::sum)` returns 100 when the map is not modified.

**Exercise 5.** Sum only values ≥ 20? — `map.reduce(1L,(k,v)->v>=20?v:null,Integer::sum)` returns 90; `null` skips elements in object reduction.

**Exercise 6.** Why does primitive reduce use basis 0 for sum? — 0 is the identity; the basis may appear in each subtask and must not alter the sum.

**Exercise 7.** What is the result of `empty.reduceValues(1L,Integer::sum)`? — `null`; whereas primitive reduce with basis 0 returns 0.

**Exercise 8.** What if you want the max entry when values tie? — Add a key tie-breaker with a consistent comparator so the reducer stays associative/commutative.

**Exercise 9.** What does `Long.MAX_VALUE` as the threshold parameter mean? — Suppresses parallel splitting; it does **not** mean `Long.MAX_VALUE` threads are needed.

**Exercise 10.** When a writer updates during `reduce`, must the sum match a whole-map snapshot? — No; if business consistency is required, choose a dedicated coordination solution.

## 12. Official documentation, still applicable

- [Oracle Java SE 26 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): bulk operations contract, `parallelismThreshold`, null filtering, forEach/search/reduce overloads, weak consistency, and `Map.Entry.setValue` restriction.
- [Oracle Java SE 26 — LongAdder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): efficient counter under concurrent updates.
- [Oracle Java SE 26 — ForkJoinPool](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): parallel execution mechanism and the common pool.
- [Oracle Java SE 8 — ConcurrentHashMap](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ConcurrentHashMap.html): confirms the bulk operations family has existed since Java 8.

**Summary:** `forEach` traverses without ordering guarantees; `search` returns **one** non-null result; `reduce` combines data with an order-independent reducer. Use `parallelismThreshold`, null sentinels, identity basis, and thread-safe callbacks properly. When the map has concurrent writes, **do not treat bulk results as an atomic snapshot**.
