# `Map.Entry.comparingByKey()` and `Map.Entry.comparingByValue()` (Java 8+)

In Java, when you need to **sort the key–value pairs of a `Map<K,V>`**, you typically obtain `map.entrySet()` and use `Stream.sorted(...)` with a `Comparator<Map.Entry<K,V>>`. Rather than writing verbose lambdas like `(a,b) -> a.getKey().compareTo(b.getKey())`, Java 8 provides four built-in factory methods on `Map.Entry`: two groups—**`comparingByKey`** and **`comparingByValue`**—each with an overload using natural order and an overload taking a custom `Comparator`.

The two API groups address different requirements:

- **`Map.Entry.comparingByKey(...)`:** compares two entries by their **keys**.
- **`Map.Entry.comparingByValue(...)`:** compares two entries by their **values**.

Key point: **the Comparator only specifies ordering between entries; it does not reorder the underlying `Map` structure itself**. To obtain the sorted result, you need a terminal operation such as `collect(toList())` or collecting the entries into a `LinkedHashMap` in the new order.

The methods in this article **have existed since Java 8 and remain supported in modern JDKs**. The complete program uses Java 8 APIs and can be compiled and run with JDK 17+.

## 1. Why must you use `entrySet()`?

A `Map<K,V>` consists of mappings: each mapping is a **`Map.Entry<K,V>`** with `getKey()` and `getValue()`. Common views:

| Call | Result elements | When to use |
| --- | --- | --- |
| `map.keySet()` | Keys `K` only | Iterating, searching, or sorting **keys** without needing values |
| `map.values()` | Values `V` only | Processing values without needing to know which keys they belong to |
| `map.entrySet()` | `Map.Entry<K,V>` | Keeping both key and value together, needing to sort by either criterion |
| `map.entrySet().stream()` | `Stream<Map.Entry<K,V>>` | Building a pipeline to process and sort entries |

Example:

```java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("gamma", 80);
scores.put("alpha", 95);
scores.put("beta", 80);
scores.put("delta", 60);
```

Here `Map.Entry<String,Integer>` is a pair such as `gamma=80`. To sort entries by score while still knowing who each score belongs to, **`scores.values().stream()` is insufficient**, because it loses the association with the key. Use `scores.entrySet().stream()`.

**Note on iteration order:** `LinkedHashMap` iterates by insertion order by default (`gamma`, `alpha`, `beta`, `delta`). `HashMap` makes no guarantee on iteration order; `TreeMap` sorts by key, not by value. These differences matter greatly when **multiple entries share the same score**.

## 2. Four overloads: signatures and contracts

`Map.Entry` is a nested interface inside `java.util.Map`; `comparingByKey` and `comparingByValue` are **static methods**, not methods on an individual entry instance.

Below are the generic signatures (reformatted from the API):

```java
// (1) Compare keys in natural order:
static <K extends Comparable<? super K>, V>
Comparator<Map.Entry<K, V>> comparingByKey();

// (2) Compare keys using a custom comparator:
static <K, V>
Comparator<Map.Entry<K, V>> comparingByKey(Comparator<? super K> cmp);

// (3) Compare values in natural order:
static <K, V extends Comparable<? super V>>
Comparator<Map.Entry<K, V>> comparingByValue();

// (4) Compare values using a custom comparator:
static <K, V>
Comparator<Map.Entry<K, V>> comparingByValue(Comparator<? super V> cmp);
```

Summary table:

| Factory | Criterion | Type constraint | Example |
| --- | --- | --- | --- |
| `comparingByKey()` | Key ascending by natural order | `K` must be `Comparable` | `String` keys A–Z, `Integer` small–large |
| `comparingByKey(cmp)` | Key by `cmp` | Does not require `K` to implement `Comparable` | Keys descending, case-insensitive |
| `comparingByValue()` | Value ascending by natural order | `V` must be `Comparable` | Scores ascending |
| `comparingByValue(cmp)` | Value by `cmp` | Does not require `V` to implement `Comparable` | Scores descending, nulls last |

**No-argument `comparingByKey()` and `comparingByValue()`** use natural order—the ordering defined by `Comparable.compareTo(...)`. They throw `NullPointerException` if comparing an entry whose respective key or value is `null`.

With the comparator-taking overloads, you are **responsible for choosing an appropriate comparator**. For instance, to accept null values, pass `Comparator.nullsFirst(...)` or `Comparator.nullsLast(...)` in the right place; `Comparator.naturalOrder()` alone does not handle null.

## 3. Sorting by key with `comparingByKey`

### 3.1. Keys ascending in natural order

```java
List<Map.Entry<String, Integer>> byKey = scores.entrySet().stream()
    .sorted(Map.Entry.comparingByKey())
    .collect(Collectors.toList());
```

With `scores` from Section 1, the output is:

```text
[alpha=95, beta=80, delta=60, gamma=80]
```

This is `String` natural order (on the ASCII lowercase keys in the example). It is **not** linguistic ordering for every locale. When data contains Vietnamese diacritics, Unicode characters, or case-sensitivity rules, consider a comparator matching product requirements.

### 3.2. Keys descending

Use the comparator overload:

```java
List<Map.Entry<String, Integer>> byKeyDescending =
    scores.entrySet().stream()
        .sorted(Map.Entry.comparingByKey(Comparator.reverseOrder()))
        .collect(Collectors.toList());
```

Output:

```text
[gamma=80, delta=60, beta=80, alpha=95]
```

An equivalent way to write this is taking the natural comparator and calling `reversed()`:

```java
Comparator<Map.Entry<String, Integer>> keyDescending =
    Map.Entry.<String, Integer>comparingByKey().reversed();
```

Specifying the explicit type witness `<String, Integer>` sometimes helps compiler generic type inference when chaining `reversed()`/`thenComparing(...)`.

### 3.3. Comparing keys by a custom rule

For instance, if keys have mixed case and the problem wants to group **comparison order** case-insensitively:

```java
Comparator<Map.Entry<String, Integer>> ignoreCase =
    Map.Entry.comparingByKey(String.CASE_INSENSITIVE_ORDER);
```

**Note:** the comparator changes only how **entries are sorted**; it does not collapse `"Java"` and `"java"` into a single key inside a `HashMap`. Both entries can coexist and compare equal to `0`; if a unique ordering is needed, add a secondary condition:

```java
Comparator<Map.Entry<String, Integer>> ignoreCaseThenExact =
    Map.Entry.<String, Integer>comparingByKey(
            String.CASE_INSENSITIVE_ORDER)
        .thenComparing(Map.Entry.comparingByKey());
```

For names with diacritics and linguistic ordering, consider `java.text.Collator` with an explicitly selected `Locale`, rather than assuming `String` natural order matches Vietnamese alphabetical order. The comparator should be designed and tested with real data.

## 4. Sorting by value with `comparingByValue`

### 4.1. Scores ascending

```java
List<Map.Entry<String, Integer>> byValue =
    scores.entrySet().stream()
        .sorted(Map.Entry.comparingByValue())
        .collect(Collectors.toList());
```

Output from the `LinkedHashMap` in Section 1:

```text
[delta=60, gamma=80, beta=80, alpha=95]
```

For `Integer`, natural order is numerically ascending. Both `gamma=80` and `beta=80` have equal values; the relative order `gamma` before `beta` here comes from `LinkedHashMap`'s **encounter order** and `Stream.sorted`'s **stability** on an ordered stream, not from `comparingByValue` sorting secondary keys on its own.

### 4.2. Scores descending

```java
List<Map.Entry<String, Integer>> descending =
    scores.entrySet().stream()
        .sorted(Map.Entry.comparingByValue(Comparator.reverseOrder()))
        .collect(Collectors.toList());
```

Output:

```text
[alpha=95, gamma=80, beta=80, delta=60]
```

For natural-order values, you can also write:

```java
Comparator<Map.Entry<String, Integer>> byValueDesc =
    Map.Entry.<String, Integer>comparingByValue().reversed();
```

Both approaches reverse the order **by value**. When scores tie, neither automatically establishes a secondary sort criterion by key.

**Note on null values:** `Comparator.reverseOrder()` does not handle null. To sort descending while placing null **last**, use `Map.Entry.comparingByValue(Comparator.nullsLast(Comparator.reverseOrder()))`, rather than simply `comparingByValue().reversed()` on a source containing null.

### 4.3. Values are objects not implementing `Comparable`

Suppose `Map<String, Product>` where `Product` has `int getPrice()` yet does not implement `Comparable<Product>`. The no-arg `comparingByValue()` overload **cannot be used** because `V` has no natural order. The right way is passing a comparator for `Product`:

```java
Comparator<Map.Entry<String, Product>> byProductPrice =
    Map.Entry.comparingByValue(
        Comparator.comparingInt(Product::getPrice));
```

The snippet above is **illustrative only**: an actual `Product` class and `getPrice()` are required. The key point is that `comparingByValue(cmp)` can sort any value object as long as you supply a suitable comparison order. Likewise, `comparingByKey(cmp)` works for keys that do not implement `Comparable`.

## 5. Combining secondary criteria with `thenComparing`

Sorting only by score may be insufficient for a **leaderboard requiring deterministic results**. For example, two people have score 80: `gamma` and `beta`. If the input is a `HashMap`, encounter order is unguaranteed; if the input is a `LinkedHashMap`, stable sorting keeps insertion order, which may not be the desired business rule.

Common requirement: **score descending; on equal scores, key ascending**.

```java
Comparator<Map.Entry<String, Integer>> ranking =
    Map.Entry.<String, Integer>comparingByValue()
        .reversed()
        .thenComparing(Map.Entry.comparingByKey());

List<Map.Entry<String, Integer>> ranked =
    scores.entrySet().stream()
        .sorted(ranking)
        .collect(Collectors.toList());
```

Output:

```text
[alpha=95, beta=80, gamma=80, delta=60]
```

Reading step by step:

1. `comparingByValue()`: ascending score comparator.
2. `reversed()`: flips to descending score.
3. `thenComparing(comparingByKey())`: if scores tie, sort keys ascending.

**Where you call `reversed()` is critical.** If you reverse the entire comparator *after adding* `thenComparing`, the secondary condition is reversed too:

```java
// Watch out: reverses BOTH score order AND secondary key order.
Comparator<Map.Entry<String, Integer>> bothReversed =
    Map.Entry.<String, Integer>comparingByValue()
        .thenComparing(Map.Entry.comparingByKey())
        .reversed();
```

This example yields descending scores, yet when two scores match, **keys also descend**. For descending score and ascending key, reverse the score comparator **before** `thenComparing`, as in `ranking`.

### Stable `sorted` does not mean automatic tie resolution

Per the `Stream.sorted(comparator)` contract:

- For an **ordered stream**, sorting is **stable**: elements considered equal by the comparator keep their pre-sort relative order.
- For an **unordered stream**, Java **does not guarantee stability**.
- `LinkedHashMap.entrySet().stream()` has a deterministic iteration order per the map; `HashMap.entrySet().stream()` has no guaranteed encounter order. Thus, tie order using `comparingByValue()` alone may be unstable depending on the source.
- Write an **explicit tie-breaker** for reports, paginated APIs, snapshot tests, and data needing business-defined deterministic sorting.

**The secondary condition must also distinguish elements sufficiently if you want a completely deterministic total order.** For instance, using `String.CASE_INSENSITIVE_ORDER` in the secondary criterion can still treat two keys differing in case as equal. Add another comparison criterion if that distinction matters.

## 6. `null` keys or values: comparison rules must be explicit

Some maps such as `HashMap` and `LinkedHashMap` allow `null` values. With the natural comparator:

```java
Map<String, Integer> ratings = new LinkedHashMap<>();
ratings.put("x", null);
ratings.put("y", 2);
ratings.put("z", 1);

// Can throw NullPointerException when sorting needs to compare null:
// ratings.entrySet().stream()
//     .sorted(Map.Entry.comparingByValue())
//     .collect(Collectors.toList());
```

Decide explicitly whether null goes **first or last**, and pass a null-aware comparator:

```java
List<Map.Entry<String, Integer>> nullsLast =
    ratings.entrySet().stream()
        .sorted(Map.Entry.comparingByValue(
            Comparator.nullsLast(Comparator.naturalOrder())))
        .collect(Collectors.toList());
```

Output:

```text
[z=1, y=2, x=null]
```

Some variations:

```java
// Null first, numbers ascending:
Map.Entry.comparingByValue(
    Comparator.nullsFirst(Comparator.<Integer>naturalOrder()));

// Null last, numbers descending:
Map.Entry.comparingByValue(
    Comparator.nullsLast(Comparator.<Integer>reverseOrder()));

// Null first, numbers descending:
Map.Entry.comparingByValue(
    Comparator.nullsFirst(Comparator.<Integer>reverseOrder()));
```

These lines are **illustrative comparator expressions**, not a standalone runnable program.

### Null keys and `comparingByKey`

`HashMap` / `LinkedHashMap` can hold a **`null` key**. `Map.Entry.comparingByKey()` using natural order **does not support comparing null keys**; if a comparison touches null, it throws `NullPointerException`. You can write:

```java
Comparator<Map.Entry<String, Integer>> nullableKeys =
    Map.Entry.comparingByKey(
        Comparator.nullsFirst(Comparator.naturalOrder()));
```

This makes sense only if **the source map itself permits null keys**. `ConcurrentHashMap` rejects null keys/values; `Map.of(...)` (Java 9+) also rejects null. Do not bake the assumption "every Map can contain null" into your design.

### Do not rely on a small test not throwing an error

A collection containing exactly **one** entry with null may never perform any comparisons inside `sorted`, so the program throws no exception in that test. That **does not** make the natural comparator null-safe. Specify null handling right in the comparator and test with at least two elements.

## 7. Sort into `List<Map.Entry<K,V>>` or a new `Map`?

### 7.1. When only displaying a ranked list

Use `List<Map.Entry<K,V>>`:

```java
List<Map.Entry<String, Integer>> ranked =
    scores.entrySet().stream()
        .sorted(ranking)
        .collect(Collectors.toList());
```

Every entry still provides `getKey()` and `getValue()`, convenient for displaying leaderboards, exporting data, or taking top-N.

**However:** entries collected directly from `map.entrySet()` may be objects **backed by the original map**. Do not assume that holding onto this `List<Map.Entry<...>>` long-term turns it into an independent immutable data copy; see Section 9 on snapshots.

### 7.2. When wanting a new map iterating in sorted value order

Use `LinkedHashMap` as the target after sorting:

```java
Map<String, Integer> rankedMap = scores.entrySet().stream()
    .sorted(ranking)
    .collect(Collectors.toMap(
        Map.Entry::getKey,
        Map.Entry::getValue,
        (left, right) -> left,
        LinkedHashMap::new
    ));
```

Result when iterating `rankedMap`:

```text
{alpha=95, beta=80, gamma=80, delta=60}
```

Here:

- `sorted(ranking)` orders the **entries** first.
- `Map.Entry::getKey` and `Map.Entry::getValue` extract keys/values to populate the new map.
- `(left, right) -> left` is the **merge function** for the four-argument `toMap` overload. When sourcing directly from a normal `Map`'s `entrySet()`, keys are already unique; this lambda simply satisfies the API signature, **not a universal business duplicate-handling rule**.
- `LinkedHashMap::new` ensures the resulting map iterates in **insertion order**, thus reflecting the sorted stream's order when the pipeline preserves sequential order.

**Do not replace `LinkedHashMap::new` with `HashMap::new` if result order is required.** `Collectors.toMap(...)` without a map factory likewise does not guarantee insertion order.

### 7.3. Why not use `TreeMap` to sort by value?

`TreeMap<K,V>` always organizes mappings by **key `K`**, using `Comparator<? super K>` or `K`'s natural order. You cannot pass `Map.Entry.comparingByValue()` as the comparator of a `TreeMap<String,Integer>`: it compares **`Map.Entry`**, not `String` keys.

Do not write a `TreeMap` comparator that looks up `map.get(key)` to compare by **values** of another map:

- Values can change, invalidating the tree structure invariant.
- Two keys sharing the same value would compare equal (`compare == 0`), causing one key to be treated as a duplicate of the other.
- A comparator depending on external data cannot easily uphold a consistent contract.

If you want a ranking by value: **sort `entrySet()` into a list** or insert sorted entries into a `LinkedHashMap`. If you want a map ordered by key: use `TreeMap` with a **key** comparator.

## 8. Taking top-N, min/max, and complexity guidelines

### Top-N by value

```java
List<Map.Entry<String, Integer>> top2 =
    scores.entrySet().stream()
        .sorted(ranking)
        .limit(2)
        .collect(Collectors.toList());
// [alpha=95, beta=80]
```

Put `limit(2)` **after `sorted(ranking)`**. Limiting beforehand only inspects the first few entries from the source and can miss better values.

The tie-breaker in `ranking` ensures deterministic results when two entries tie on score at the top-N boundary.

### Finding only a single maximum/minimum entry

There is no need to sort the entire list if you only need one extremum:

```java
Optional<Map.Entry<String, Integer>> highest =
    scores.entrySet().stream()
        .max(Map.Entry.comparingByValue());

Optional<Map.Entry<String, Integer>> lowest =
    scores.entrySet().stream()
        .min(Map.Entry.comparingByValue());
```

For the sample map, `highest` is `alpha=95` and `lowest` is `delta=60`. The `Optional` is empty when the map is empty. If there are **multiple tied extrema**, do not assume a value-only comparator picks the business-desired entry; provide an explicit tie-breaker or handle all entries sharing that value.

**Typical costs:**

| Operation | Typical cost for `n` entries | When suitable |
| --- | --- | --- |
| `stream().max/min(comparator)` | Around `O(n)` comparisons | Only a single extremum is needed |
| `stream().sorted(comparator).collect(toList())` | Around `O(n log n)`, requires storing order | All sorted entries are needed |
| `sorted(...).limit(k)` | Typically still pays for sorting the whole source | Small/medium data, prioritizing clarity |
| Collecting into `LinkedHashMap` after sorting | Adds map allocation and memory cost | Continuing to use the `Map` API with sorted iteration order |
| Priority queue for top-k | Can achieve around `O(n log k)` | Huge datasets, small `k`, verified optimization need |

These are standard algorithmic assessments, **not absolute JVM or collector guarantees**. For small datasets, readable code usually outweighs premature optimization. For large datasets or expensive comparators, benchmark with representative data.

## 9. `Map.Entry` may be tied to the source map: understand snapshots

`map.entrySet()` is a **view** of the map. Per the `Map.Entry` contract, entries obtained during iteration can remain backed by the underlying map; using them beyond the iteration lifecycle or after the map is modified can yield implementation-dependent, unguaranteed behavior.

Therefore:

- `sorted(...)` **does not mutate the original map**. It creates a new ordered pipeline; a terminal operation materializes the result.
- `collect(toList())` holds **entry references**, without copying keys and values on its own.
- Never mutate the map being traversed from a `Comparator`, `peek`, or stream callback. Doing so violates the Stream API's **non-interference** requirement and can throw `ConcurrentModificationException` or yield corrupted results.
- If you must keep the sorted list **independent of the map's lifecycle**, copy the key–value pairs.

Creating an entry snapshot using pre-Java 8 APIs:

```java
List<Map.Entry<String, Integer>> snapshot =
    scores.entrySet().stream()
        .map(AbstractMap.SimpleImmutableEntry::new)
        .sorted(Map.Entry.comparingByKey())
        .collect(Collectors.toList());
```

`AbstractMap.SimpleImmutableEntry` stores each entry's key/value pair in an object disallowing `setValue`; reading `getValue()` is detached from the backing map. Because the example uses `String` and `Integer` (both immutable), the snapshot suffices for reporting.

**This snapshot is only a shallow copy:** if the value is a mutable object (such as a `List`) and is still modified via an external reference, the value's contents can change. For deep immutability, copy or design the value type accordingly.

Since **Java 17**, there is also:

```java
// Java 17+, do not use this line when compiling for Java 8:
List<Map.Entry<String, Integer>> snapshot17 =
    scores.entrySet().stream()
        .map(Map.Entry::copyOf)
        .collect(Collectors.toList());
```

`Map.Entry.copyOf` creates an independent, unmodifiable entry, yet **disallows null keys/values**. It is a modern option when targeting JDK 17+ and null constraints fit. The main example in this article uses `SimpleImmutableEntry` for Java 8 compatibility.

## 10. Contract-compliant Comparators: avoiding unpredictable results

A Comparator must define a sensible, consistent ordering. For two elements `a`, `b`:

- Negative result: `a` precedes `b`.
- 0 result: comparator considers the two elements equal on that criterion.
- Positive result: `a` follows `b`.

It must satisfy **sign antisymmetry**, **transitivity**, and **comparison consistency** per `Comparator`. A broken comparator can cause unstable sort results or throw `IllegalArgumentException` in certain implementations.

### Do not subtract numbers to compare

Avoid:

```java
// Potential int overflow bug:
// (a, b) -> a.getValue() - b.getValue()
```

Two large `int` values can overflow, giving the wrong sign. Use a standard API:

```java
Comparator<Map.Entry<String, Integer>> safe =
    Map.Entry.comparingByValue(Integer::compare);
```

Or more simply `Map.Entry.comparingByValue()` if `Integer` is non-null.

### Floating-point comparison and precision

For `Double`, `Double.compare` has special rules for `NaN`, `+0.0`, and `-0.0`. For money or decimals requiring exactness, `BigDecimal` is generally more appropriate than `double` depending on business needs. Note that `BigDecimal.compareTo` treats `1.0` and `1.00` as equal even though `equals` differs. **Sorting an entry list** with a comparator returning 0 still keeps all entries; however, if such a comparator governs **keys in `TreeMap/TreeSet`**, two values comparing equal to 0 may be treated as the same key/element.

### Comparisons depending on mutable data

Do not write a comparator that reads a mutable state variable or makes network/database calls on each comparison. If data changes during sorting, the comparator can yield inconsistent results. Precompute sort values or use stable snapshots.

### Generic typing issues

Syntax such as:

```java
Map.Entry.<String, Integer>comparingByValue()
```

explicitly supplies the two type parameters to the static generic method. It is especially helpful when chaining `reversed()` or `thenComparing(...)` and the compiler lacks enough context for type inference. Do not use raw type `Map.Entry` or unchecked casts just to make a comparator compile.

## 11. `sorted`, encounter order, and parallel streams

`sorted(comparator)` is a **stateful intermediate operation**: producing a global order typically requires buffering many/all elements before downstream consumption. It is not necessarily cheap on large data.

- For a source with encounter order (e.g., `LinkedHashMap.entrySet()` or a `List`), `sorted` is **stable** by contract.
- For `HashMap.entrySet()`, do not rely on initial order when the comparator compares two entries as equal.
- With **parallel streams**, `sorted` can still produce results conforming to the comparator and encounter order as promised by the API, yet coordination/sorting overhead can be high; do not assume parallel execution is automatically faster.
- `parallelStream().sorted(...).forEach(...)` can print in non-deterministic order because `forEach` does not preserve encounter order. If actions genuinely must run in sorted order, use `forEachOrdered(...)` or `collect(toList())` and iterate sequentially.
- If you simply want a deterministically ordered leaderboard on a moderate dataset, `entrySet().stream().sorted(...).collect(toList())` is usually readable and easy to test.

**A comparator with an explicit tie-breaker** is more trustworthy than relying on accidental `HashMap` encounter order. When output feeds a paginated API, stability across two queries also depends on **whether the source data changed**, not solely on the comparator.

## 12. Complete Java program and verified output

Create file **`EntryComparatorsDemo.java`**. The program uses Java 8 APIs, runs on JDK 17+, and demonstrates:

1. Comparing entries by key ascending/descending.
2. Comparing entries by value ascending/descending.
3. Tie-breaking rule **value descending, key ascending**.
4. Taking top-2.
5. Creating a `LinkedHashMap` iterating in ranked order.
6. Sorting `null` values last.
7. Copying independent entries with `SimpleImmutableEntry`.
8. Confirming the original map is unchanged.

```java
import java.util.*;
import java.util.stream.Collectors;

public class EntryComparatorsDemo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new LinkedHashMap<>();
        scores.put("gamma", 80);
        scores.put("alpha", 95);
        scores.put("beta", 80);
        scores.put("delta", 60);

        List<Map.Entry<String, Integer>> byKey = scores.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .collect(Collectors.toList());

        List<Map.Entry<String, Integer>> byKeyDescending =
                scores.entrySet().stream()
                    .sorted(Map.Entry.comparingByKey(Comparator.reverseOrder()))
                    .collect(Collectors.toList());

        List<Map.Entry<String, Integer>> byValue = scores.entrySet().stream()
                .sorted(Map.Entry.comparingByValue())
                .collect(Collectors.toList());

        List<Map.Entry<String, Integer>> byValueDescending =
                scores.entrySet().stream()
                    .sorted(Map.Entry.comparingByValue(Comparator.reverseOrder()))
                    .collect(Collectors.toList());

        Comparator<Map.Entry<String, Integer>> ranking =
                Map.Entry.<String, Integer>comparingByValue()
                    .reversed()
                    .thenComparing(Map.Entry.comparingByKey());

        List<Map.Entry<String, Integer>> byRank = scores.entrySet().stream()
                .sorted(ranking)
                .collect(Collectors.toList());

        List<Map.Entry<String, Integer>> top2 = scores.entrySet().stream()
                .sorted(ranking)
                .limit(2)
                .collect(Collectors.toList());

        LinkedHashMap<String, Integer> sortedMap = scores.entrySet().stream()
                .sorted(ranking)
                .collect(Collectors.toMap(
                        Map.Entry::getKey,
                        Map.Entry::getValue,
                        (left, right) -> left,
                        LinkedHashMap::new));

        Map<String, Integer> nullable = new LinkedHashMap<>();
        nullable.put("x", null);
        nullable.put("y", 2);
        nullable.put("z", 1);

        List<Map.Entry<String, Integer>> nullsLast =
                nullable.entrySet().stream()
                    .sorted(Map.Entry.comparingByValue(
                            Comparator.nullsLast(Comparator.naturalOrder())))
                    .collect(Collectors.toList());

        List<Map.Entry<String, Integer>> snapshot = scores.entrySet().stream()
                .map(AbstractMap.SimpleImmutableEntry::new)
                .sorted(Map.Entry.comparingByKey())
                .collect(Collectors.toList());

        System.out.println("original map: " + scores);
        System.out.println("by key: " + byKey);
        System.out.println("by key descending: " + byKeyDescending);
        System.out.println("by value: " + byValue);
        System.out.println("by value descending: " + byValueDescending);
        System.out.println("by value desc, key asc: " + byRank);
        System.out.println("top 2: " + top2);
        System.out.println("ranked LinkedHashMap: " + sortedMap);
        System.out.println("nulls last: " + nullsLast);
        System.out.println("snapshot: " + snapshot);
        System.out.println("original unchanged: " + scores);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 EntryComparatorsDemo.java
java EntryComparatorsDemo
```

Expected output:

```text
original map: {gamma=80, alpha=95, beta=80, delta=60}
by key: [alpha=95, beta=80, delta=60, gamma=80]
by key descending: [gamma=80, delta=60, beta=80, alpha=95]
by value: [delta=60, gamma=80, beta=80, alpha=95]
by value descending: [alpha=95, gamma=80, beta=80, delta=60]
by value desc, key asc: [alpha=95, beta=80, gamma=80, delta=60]
top 2: [alpha=95, beta=80]
ranked LinkedHashMap: {alpha=95, beta=80, gamma=80, delta=60}
nulls last: [z=1, y=2, x=null]
snapshot: [alpha=95, beta=80, delta=60, gamma=80]
original unchanged: {gamma=80, alpha=95, beta=80, delta=60}
```

Clarifying easily confused details:

- `original map` keeps insertion order `gamma`, `alpha`, `beta`, `delta`; pipeline sorting does not alter `scores`.
- `by key` and `by key descending` show two ways of comparing `String` keys.
- `by value` keeps `gamma=80` before `beta=80` because the input is a `LinkedHashMap` with encounter order, and `sorted` is stable on ordered streams.
- `by value descending` also keeps `gamma` before `beta` on tied scores. It does not automatically compare secondary keys.
- `by value desc, key asc` explicitly puts `beta` before `gamma` via the secondary `comparingByKey()` condition.
- `ranked LinkedHashMap` is a **new** map whose iteration order matches the ranking; `TreeMap` cannot achieve this value ordering.
- `nulls last` uses a custom comparator, avoiding applying natural comparison to a null value.
- `snapshot` uses `SimpleImmutableEntry` to detach entries from the backing map for safer long-lived storage/reading; for mutable values, a deep copy should still be considered.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `comparingByKey()` when intending to rank by score | Sorts only by key | Use `comparingByValue()` |
| Calling `comparingByValue()` on `map.values().stream()` | Comparator expects `Map.Entry`, not `V` | Use `map.entrySet().stream()` |
| Thinking `sorted(...)` reorders the source map | Stream pipelines do not mutate the source map | Collect into a new list/map as appropriate |
| Collecting into `HashMap` and expecting sorted iteration order | `HashMap` guarantees no iteration order | Use `LinkedHashMap::new` when insertion order must be preserved |
| Using `TreeMap` to sort by value | `TreeMap` sorts by **key** | Sort `entrySet()` by value |
| Using `comparingByValue()` with null values | Natural comparator does not handle null | `Comparator.nullsFirst/Last` in the comparator overload |
| Reversing the whole comparator after `thenComparing` when intending to reverse only the primary criterion | Reverses the secondary criterion too | Reverse the primary comparator **before** adding the secondary criterion |
| Using `HashMap` and trusting tie order of `sorted(comparingByValue())` to be stable | Source is unordered; stability is not guaranteed | Add `thenComparing(comparingByKey())` |
| Comparing numbers by subtraction `a-b` | Can overflow, wrong order | `Integer.compare` or standard comparator |
| Comparing non-`Comparable` values with the no-arg overload | Generic bound fails to compile | Supply a comparator for the value type |
| Holding `Map.Entry` from entrySet long-term and mutating the backing map | Entries are tied to the source; behavior is unguaranteed | Snapshot via `SimpleImmutableEntry` / `Map.Entry.copyOf` (Java 17+) |
| Using `Map.Entry.copyOf` with null keys or values | Java 17+ API rejects null | Use `SimpleImmutableEntry` with an explicit null policy |
| Putting `limit(k)` before `sorted` | Top-k may be wrong by inspecting only the first k entries | `sorted(...).limit(k)` |
| Sorting the entire map when only one maximum is needed | Wastes memory and comparisons | `stream().max(comparator)` |
| Using `forEach` on a parallel sorted stream and expecting ordered output | `forEach` does not preserve encounter order | `forEachOrdered` or collect to a list |
| Mutating data/keys/values inside a comparator | Inconsistent comparisons, bugs, or exceptions | Side-effect-free comparator over stable data |
| Using a `Comparator` lacking a tie-breaker in a paginated API | Tied entries can shift positions between requests | Use a tie-breaker and consistent source data |
| Using a custom comparator without testing transitivity | Sort may be inconsistent | Check the `Comparator` contract and boundary cases |

## 14. Practice exercises with solutions

### Exercise 1. Sort keys first, values follow

Given:

```java
Map<String, Integer> m = new LinkedHashMap<>();
m.put("c", 3);
m.put("a", 2);
m.put("b", 1);
```

Sort entries by **key ascending**.

**Answer:**

```java
List<Map.Entry<String, Integer>> result = m.entrySet().stream()
    .sorted(Map.Entry.comparingByKey())
    .collect(Collectors.toList());
// [a=2, b=1, c=3]
```

### Exercise 2. Rank value descending, key ascending on ties

Given:

```java
Map<String, Integer> points = new LinkedHashMap<>();
points.put("z", 5);
points.put("b", 8);
points.put("a", 8);
```

**Answer:**

```java
Comparator<Map.Entry<String, Integer>> cmp =
    Map.Entry.<String, Integer>comparingByValue()
        .reversed()
        .thenComparing(Map.Entry.comparingByKey());

List<Map.Entry<String, Integer>> result = points.entrySet().stream()
    .sorted(cmp)
    .collect(Collectors.toList());
// [a=8, b=8, z=5]
```

If you used only `comparingByValue(Comparator.reverseOrder())`, the order of the two score-8 entries would follow encounter order on an ordered source, or be unguaranteed on an unordered source; it would not necessarily be A–Z by key.

### Exercise 3. Put null last

Given a map containing `A → null`, `B → 4`, `C → 1`. Sort by value ascending, null last.

**Answer:**

```java
List<Map.Entry<String, Integer>> result = m.entrySet().stream()
    .sorted(Map.Entry.comparingByValue(
        Comparator.nullsLast(Comparator.naturalOrder())))
    .collect(Collectors.toList());
// For m containing A=null, B=4, C=1: [C=1, B=4, A=null]
```

In this snippet, `m` refers to a map holding the new data from the prompt, not the variable `m` from Exercise 1.

### Exercise 4. Map after sorting by value

Can you call `new TreeMap<>(someMap)` to sort mappings by value?

**No.** `TreeMap` organizes by **key order**. Sort `entrySet()` by value into a `List<Map.Entry<...>>`. If you also need a `Map` whose iteration order matches the sorted list, collect with `Collectors.toMap(..., LinkedHashMap::new)`.

### Exercise 5. Entry copy safe for longer storage

Why might `scores.entrySet().stream().sorted(...).collect(toList())` not create an independent snapshot?

**Answer:** `entrySet()` is a view backed by the source map; `Map.Entry` instances may maintain ties to the map and be affected when the map changes. Copy entries using `new AbstractMap.SimpleImmutableEntry<>(entry)` in Java 8 or `Map.Entry.copyOf(entry)` (Java 17+, rejects null). Remember that copying the entry does not deep-copy mutable value objects.

### Exercise 6. Sort or max?

You need to find the single highest-value entry from millions of mappings. Is sorting everything and taking the first entry necessary?

**No** if only a single extremum is needed. `entrySet().stream().max(Map.Entry.comparingByValue())` is simpler and typically less costly. If ties exist and you want the smallest key, design a comparator/tie-breaker matching the exact desired rule instead of accepting an arbitrary tied entry.

## 15. Application checklist

- [ ] Are you sorting **entries** (`map.entrySet()`) or do you actually just need standalone keys/values?
- [ ] Is the primary criterion **key** or **value**?
- [ ] Does natural order match the data type and linguistic/locale rules?
- [ ] Do you need **descending** order? Use `Comparator.reverseOrder()` or `reversed()` in the right position.
- [ ] Are there `null` keys/values? Have you applied `nullsFirst/nullsLast` explicitly?
- [ ] On tied values, did you add a **tie-breaker** for reproducible results?
- [ ] Are you accidentally relying on `HashMap`'s unguaranteed iteration order?
- [ ] Do you want to leave the original map untouched? `sorted` only creates a sorted result, not mutating the map.
- [ ] Should the output be a `List<Map.Entry>`, a new `LinkedHashMap`, or just a single `min/max`?
- [ ] If collecting sorted entries into a `Map`, did you specify `LinkedHashMap::new`?
- [ ] Are you misusing `TreeMap` to try to sort by value?
- [ ] Does the comparator uphold its contract and avoid numeric overflow?
- [ ] Are you retaining backing-map entries beyond iteration or across map mutations? Do you need a snapshot?
- [ ] With parallel streams, does printing/iterating the output require encounter order?
- [ ] Have you tested empty maps, single-entry maps, duplicate values, nulls, mixed-case data, and top-N at tie boundaries?

**Takeaway:** `comparingByKey(...)` sorts entries **by key**, `comparingByValue(...)` sorts **by value**. For clear ranking order, combine `reversed()` and `thenComparing(...)` at the proper positions; for a resulting map that preserves the sorted order, collect into a `LinkedHashMap`. These APIs are the standard modern approach—clear and safe once null contracts, tie-breakers, and data ownership are settled upfront.

### Official API documentation

- [`Map.Entry` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.Entry.html): all four `comparingByKey`/`comparingByValue` overloads and `Map.Entry.copyOf`.
- [`Comparator` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): `reverseOrder`, `naturalOrder`, `nullsFirst`, `nullsLast`, `thenComparing`, and the comparator contract.
- [`Stream.sorted` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): stability for ordered streams, no stability guarantee for unordered streams.
- [`Map.entrySet` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html): entry-set view and backing-map coupling rules.
- [`LinkedHashMap` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/LinkedHashMap.html): insertion order and iteration order.
- [`Collectors.toMap` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): overload taking a merge function and map factory.
