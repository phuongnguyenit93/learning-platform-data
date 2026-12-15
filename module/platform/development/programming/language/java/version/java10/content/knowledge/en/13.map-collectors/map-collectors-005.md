# Choosing Which Value to Keep on Duplicate Keys in Map Collectors (Java 10+)

## 1. The Problem: Multiple Elements Mapping to the Same Key

When converting a `Stream<T>` into a `Map<K, V>` using `Collectors.toMap` or `Collectors.toUnmodifiableMap`, two distinct input records can produce **the same key**. A `Map` cannot hold two independent mappings for keys that are equal according to `equals`. Therefore, you must decide **which value to keep** or **how to combine the values**.

For example, a product list with multiple revisions sharing the same `sku`:

```java
record Product(String sku, int revision, String label) {}

var products = List.of(
        new Product("A", 1, "draft"),
        new Product("B", 1, "base"),
        new Product("A", 3, "final"),
        new Product("A", 2, "review")
);
```

This is an illustrative snippet; it requires `import java.util.List;` and `Product` declared in an allowed scope (such as inside a class or at top level). Because three records have `sku` equal to `"A"`, creating a `Map<String, String>` keyed by `Product::sku` must resolve the collision among `"draft"`, `"final"`, and `"review"`.

The design question is not merely "how do I avoid an exception?", but rather:

- Do you want to **keep the first record** in a defined order?
- Do you want to **keep the last record**?
- Do you want to pick the **record with the highest revision/timestamp**, regardless of order?
- Do you want to **merge** information, such as summing quantities or combining lists?
- Or are **duplicate keys a data error** that should stop processing rather than silently picking one?

Defining the policy before writing the collector prevents silent data bugs.

## 2. Omitting the Merge Function: Fails on Duplicate Keys by Default

The simple overload of `Collectors.toMap`:

```java
static <T, K, U> Collector<T, ?, Map<K, U>> toMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper)
```

This is an abbreviated API signature for study, not a method you define yourself.

`keyMapper` produces the key; `valueMapper` produces the value. If two keys are equal according to `Object.equals`, the collector **throws `IllegalStateException`** during `collect`.

```java
var products = List.of(
        new Product("A", 1, "draft"),
        new Product("A", 2, "review")
);

// Throws IllegalStateException during collect:
var bySku = products.stream().collect(
        Collectors.toMap(Product::sku, Product::label));
```

Requires `import java.util.stream.Collectors;` and the `Product` record from Section 1. Note:

- The error occurs **even when both values are identical**. The collision condition is **the key**, not "different values."
- For `String` keys, comparison uses `String.equals`: `"A"` equals `"A"`; `"A"` differs from `"a"` unless you normalize explicitly.
- If the key is a business object, `equals` and `hashCode` must obey their contract. Do not mutate fields affecting `hashCode` while the object serves as a Map key.

**This is sometimes the exact behavior you want:** if `transactionId` must be unique, letting the collector fail is better than arbitrarily keeping one row and hiding duplicates.

## 3. Three-Argument Overload: `mergeFunction` Defines Collision Handling

`Collectors.toMap` has the current overload:

```java
static <T, K, U> Collector<T, ?, Map<K, U>> toMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction)
```

`mergeFunction` takes **two `U` values** for the same key and returns the value to store after merging. Following the `Map.merge` contract used by the collector, you can read the two-parameter lambda as:

```java
(existingValue, incomingValue) -> mergedValue
```

In a **sequential collection from a stream with an encounter order**, `existingValue` is the value already accumulated for the key, and `incomingValue` is the newly arriving value. For instance:

```java
var bySku = products.stream().collect(
        Collectors.toMap(
                Product::sku,
                Product::label,
                (existing, incoming) -> existing));
```

With an ordered source list and sequential `stream()`, this keeps the value from the **first occurrence** for each key.

**Distinguish carefully:** the parameters of `mergeFunction` are **the two values produced by `valueMapper`**, not the two input objects if `valueMapper` only extracts one field. If you need to compare `revision` between two `Product`s, have `valueMapper` return the `Product` itself (see Section 5).

## 4. Policy 1: Keep the First or Last Value

### 4.1. Keep first

```java
var firstBySku = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::label,
                (existing, incoming) -> existing));
```

With an ordered sequential list:

| SKU | Final Value in Map |
| --- | --- |
| `A` | `draft` |
| `B` | `base` |

On every subsequent occurrence of key `A`, the merge function picks `existing` and ignores `incoming`.

### 4.2. Keep last

```java
var lastBySku = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::label,
                (existing, incoming) -> incoming));
```

With input `A(draft), B(base), A(final), A(review)`, the result keeps:

- `A -> review`;
- `B -> base`.

This is the "**last wins**" rule based on the order elements enter collection. If updates in the source are not sorted chronologically, "arriving last in the stream" is **not synonymous** with "newest version."

### 4.3. Conditions for "first/last" to be meaningful

These two lambdas are straightforward when using a **sequential** `List.stream()` with a clear encounter order. However, if the source is unordered, you call `unordered()`, or you use a **concurrent, unordered collector** such as `toConcurrentMap` in a parallel pipeline, the notion of "first/last" in business time may no longer be stable.

Do not assume thread scheduling or completion order determines the "last record" in the way you intend. If you want the record with the most recent update time, **compare timestamp/revision** directly in the merge function instead of selecting by position.

## 5. Policy 2: Choose a Record by Criterion, Not Encounter Order

If you want to keep the record with the highest `revision`, you need to compare the full record:

```java
var newestBySku = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Function.identity(),
                BinaryOperator.maxBy(
                        Comparator.comparingInt(Product::revision))));
```

Requires `import java.util.function.Function;`, `import java.util.function.BinaryOperator;`, and `import java.util.Comparator;`.

Explanation:

- `Product::sku` produces the `String` key.
- `Function.identity()` sets the value to the **`Product`** itself, so the merge function can inspect `revision`.
- `BinaryOperator.maxBy` selects the greater record according to the comparator. If `A` has revisions `1`, `3`, and `2`, the retained value is the revision `3` record.
- If two records have **equal revisions**, the comparator above only compares revision and lacks an explicit business rule for deciding which one wins.

You can add a secondary criterion:

```java
var newestBySku = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Function.identity(),
                BinaryOperator.maxBy(
                        Comparator.comparingInt(Product::revision)
                                .thenComparing(Product::label))));
```

Using `label` as a tie-breaker in this example yields a more deterministic result. In practice, choose a **domain-appropriate and sufficiently distinguishing criterion**, such as timestamp plus a unique event ID, rather than arbitrarily sorting by display label text.

**Advantage:** a "max revision" rule is often much clearer than first/last when records arrive out of chronological order. With a consistent comparator and no unresolved significant ties, the outcome does not depend on element position in the stream the way "first wins" or "last wins" does.

## 6. Policy 3: Aggregate Instead of Discarding Values

Not every duplicate key should resolve by picking one record. When elements belong to the same business group, you can **combine their values**.

### 6.1. Counting records per key

```java
var counts = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                product -> 1,
                Integer::sum));
```

With sample data having three `A` records and two `B` records:

```text
A -> 3
B -> 2
```

`Integer::sum` is associative and commutative for count addition (within the numeric range used). It is the right choice when you want to **aggregate every record**, rather than picking one representative. For huge datasets that could exceed `int`, use an appropriate counting type such as `long`/`Long::sum`.

### 6.2. Concatenating strings or combinable values

```java
var labels = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::label,
                (a, b) -> a + " | " + b));
```

With an ordered sequential stream, labels for the same key can be joined in encounter order. However, this concatenation is **order-dependent**, because `"draft | review"` differs from `"review | draft"`. If using an unordered source or a concurrent collector, do not rely on concatenation order to produce a canonical string.

With multiple values per key, the right model is often **`Map<K, List<V>>`** instead of joining into a `String` or arbitrarily keeping one record. See `Collectors.groupingBy` in Section 10.

## 7. An Easily Missed Detail: `mergeFunction` Follows `Map.merge`

The Javadoc states that `toMap`'s merge function is used according to the `Map.merge` contract. Therefore:

- `existing` is the value already present for the key in the accumulating Map.
- `incoming` is the new value supplied by `valueMapper`.
- If the remapping function **returns `null`**, `Map.merge` **removes the current mapping** instead of "keeping existing" or "ignoring incoming."

Example:

```java
var removed = List.of("A", "A").stream()
        .collect(Collectors.toMap(
                Function.identity(),
                Function.identity(),
                (oldValue, newValue) -> null));

// removed.isEmpty() == true
```

This snippet requires `java.util.List`, `Collectors`, and `Function`. It is an example illustrating the mechanism, **not a recommended way to exclude invalid elements**. If key `A` appears a third time after being removed, it can be inserted again. When you want to drop data by rule, use `filter` before collecting or perform a merge with explicit semantics.

**Avoid side effects inside `mergeFunction`.** Do not mutate an external Map, increment a shared counter, write files, or depend on how many times the function is invoked. Pipelines may process and combine partial results using varying strategies, especially with parallel streams. Keep merge operations **pure, easy to test, and associative** whenever possible.

## 8. `Collectors.toUnmodifiableMap`: Handling Collisions with an Unmodifiable Result (Java 10)

Java 10 added `Collectors.toUnmodifiableMap`. Two important overloads:

```java
Collectors.toUnmodifiableMap(keyMapper, valueMapper)
Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)
```

They follow duplicate-key logic similar to `toMap`:

1. **Without `mergeFunction`:** encountering equal keys throws `IllegalStateException`.
2. **With `mergeFunction`:** values of elements sharing a key are merged using the provided function.
3. **Result is an unmodifiable Map:** mutators such as `put` and `remove` are unsupported.
4. **Null keys and values are disallowed:** if `keyMapper` or `valueMapper` returns `null`, the collector throws `NullPointerException`.
5. **Iteration order is not guaranteed:** do not assert that the result prints in encounter order or uses a specific Map class.

Example keeping the last record seen in an ordered sequential stream:

```java
var immutableLatestSeen = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::sku,
                Product::label,
                (existing, incoming) -> incoming));

// immutableLatestSeen.put("A", "other"); // compiles, but
// throws UnsupportedOperationException at runtime
```

If you require "an unmodifiable result keeping only the value chosen by revision," you can combine both:

```java
var unmodifiableNewest = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::sku,
                Function.identity(),
                BinaryOperator.maxBy(
                        Comparator.comparingInt(Product::revision)
                                .thenComparing(Product::label))));
```

**Do not use `Collectors.toMap` (which has no mutability guarantee)** and assume the result is always a mutable `HashMap`. The `toMap` API does not guarantee implementation type, mutability, serializability, or thread-safety. When an unmodifiable Map **by contract** is desired, `toUnmodifiableMap` is the direct method introduced in Java 10.

## 9. If You Need Key Iteration Order, Use the `mapFactory` Overload

The three-argument `toMap` lets you pick a value on duplicate keys, but **does not specify the Map implementation or iteration order**. The four-argument overload adds `mapFactory` to choose the target Map:

```java
var firstBySkuInOrder = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::label,
                (existing, incoming) -> existing,
                LinkedHashMap::new));
```

With `products` as a `List` and sequential `stream()`, `LinkedHashMap` preserves **first-insertion key order** by default. On the sample data, if `A` appears before `B`, then:

```text
firstBySkuInOrder.keySet() -> [A, B]
```

Requires `import java.util.LinkedHashMap;`. `LinkedHashMap` differs from `HashMap`: iteration order is defined by its default insertion-order mode. Merging to replace the value of an existing key **does not count as a new key insertion**, so the key's position is not moved to the end in this mode.

If you need an **unmodifiable Map result** that still preserves `LinkedHashMap` iteration order, wrap a fresh application-owned Map:

```java
var mutableOrdered = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::label,
                (a, b) -> b,
                LinkedHashMap::new));

Map<String, String> orderedReadOnly =
        Collections.unmodifiableMap(new LinkedHashMap<>(mutableOrdered));
```

This is an **unmodifiable view over a private `LinkedHashMap` copy**, preserving the backing map's iteration order guarantee. It differs from `toUnmodifiableMap`: do not switch directly to `Map.copyOf` expecting order to be preserved, as `Map.copyOf` does not guarantee iteration order.

## 10. When to Use `groupingBy` Instead of Picking One Value?

If each key needs to retain **all** records, "keep first," "keep last," or "max revision" will discard information. Use:

```java
Map<String, List<Product>> allBySku = products.stream()
        .collect(Collectors.groupingBy(Product::sku));
```

Records with `sku = "A"` are placed together in the corresponding list. This fits business cases needing:

- Display of the full change history.
- Version analysis or data auditing.
- Multi-step downstream aggregations.
- Retaining records to make a decision after inspecting everything.

If you want to **pick a single value** by an explicit rule, `toMap` with a merge function is usually more direct. If you want **each key mapped to a collection**, `groupingBy` expresses the result structure more clearly.

There is no "one-size-fits-all" solution: first determine whether **duplicate keys are errors or valid data to process**.

## 11. Duplicate Keys Are Determined by `equals`, Not Because Strings Look Similar

`Collectors.toMap` evaluates collisions using key equality in the Map. For `String`:

```java
var keys = List.of("JAVA", "java", "Java");

var caseSensitive = keys.stream()
        .collect(Collectors.toMap(
                Function.identity(),
                String::length));
// Produces 3 distinct keys because String.equals is case-sensitive.

var normalized = keys.stream()
        .collect(Collectors.toMap(
                s -> s.toLowerCase(java.util.Locale.ROOT),
                Function.identity(),
                (existing, incoming) -> existing));
```

`normalized` has only **one key `"java"`**, because `keyMapper` normalized all three strings before placing them in the Map.

Decide on normalization before picking a merge policy:

- Does business logic distinguish `"ABC"` from `"abc"`?
- Could whitespace trimming, Unicode normalization, or case folding collapse two genuinely distinct IDs into one?
- Are `equals`/`hashCode` of the key object stable?
- If keys collide after normalization, should it fail or merge?

Avoid picking `(a,b) -> a` arbitrarily just to "silence" collisions caused by a flawed key design. A merge function only handles the aftermath of duplicate keys; it does not decide whether **the key definition rule** is right or wrong.

## 12. Parallel Streams: Positional Selection vs. Criterion-Based Selection

With parallel streams, the collector can create intermediate Maps and combine them. Thus, a good merge function should be **associative**: merging `(a,b)` and then `c` yields an equivalent result to merging `a` with `(b,c)` for the problem domain.

Typically suitable examples:

- `Integer::sum` or `Long::sum` to sum quantities (mind numeric bounds).
- `Integer::max` or `BinaryOperator.maxBy(comparator)` to choose the maximum value under a well-defined criterion.
- Merge rules operating on immutable values, free of side effects, and independent of the system clock.

**Keeping "first/last" by encounter order** is an order-dependent decision. In an ordered sequential stream, this policy is easy to reason about. When using an unordered source or `toConcurrentMap` — a **concurrent, unordered collector** — there is no basis for treating merge order as "earliest/latest record" in business terms.

If you genuinely want the **chronologically latest** record, use a `timestamp`/`revision` field with an explicit tie-breaker instead of relying on which thread finishes first.

If you genuinely want **the first position in the source list**, you can attach a sequence index to each element and take the minimum by index. This preserves positional meaning without implicitly depending on execution scheduling.

**Do not confuse:** `UNORDERED` on `toConcurrentMap` differs from regular `toMap`. Both can be used with parallel streams, yet they have different concurrency and ordering contracts. Check the exact collector you use instead of assuming all Map collectors are concurrent/unordered.

## 13. Notes on `null` and Merge Results

For `Collectors.toUnmodifiableMap`, the Javadoc explicitly specifies:

- `keyMapper` returns `null` → `NullPointerException`.
- `valueMapper` returns `null` → `NullPointerException`.
- `mergeFunction` itself is `null` (instead of a function) → `NullPointerException` when constructing the collector.

`Collectors.toMap` makes no general promise that `null` values are always valid: the three-argument overload uses `Map.merge`, where the new value passed to merge **must not be `null`**. Do not extrapolate from `HashMap` directly permitting `null` to conclude every Map collector accepts `null`.

If data can contain missing values, choose an explicit policy:

```java
var cleaned = products.stream()
        .filter(p -> p.sku() != null && p.label() != null)
        .collect(Collectors.toUnmodifiableMap(
                Product::sku,
                Product::label,
                (existing, incoming) -> incoming));
```

This is merely an example policy that **excludes elements missing a key/value**. If `null` has domain significance (such as distinguishing "no key" from "key with undetermined value"), do not silently filter it out; design a different representation, use a wrapper such as `Optional` where appropriate, or construct the Map with an explicitly managed contract.

Do not use `return null` from a merge function as a way to "discard the duplicate record" if you want to keep the key: under `Map.merge`, doing so can **remove the mapping**, allowing a later element to re-insert the key.

## 14. Complete Java 17+ Example — Multiple Policies on the Same Data

Create the file `DuplicateKeyPolicyDemo.java`:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class DuplicateKeyPolicyDemo {
    record Product(String sku, int revision, String label) { }

    static void checkFailure(String label, Runnable task) {
        try {
            task.run();
            System.out.println(label + "=none");
        } catch (IllegalStateException | UnsupportedOperationException
                | NullPointerException ex) {
            System.out.println(label + "=" + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        var products = List.of(
                new Product("A", 1, "draft"),
                new Product("B", 1, "base"),
                new Product("A", 3, "final"),
                new Product("A", 2, "review"),
                new Product("B", 2, "updated")
        );

        checkFailure("withoutMerge", () ->
                products.stream().collect(
                        Collectors.toMap(Product::sku, Product::label))
        );

        var first = products.stream().collect(Collectors.toMap(
                Product::sku, Product::label,
                (current, incoming) -> current));

        var last = products.stream().collect(Collectors.toMap(
                Product::sku, Product::label,
                (current, incoming) -> incoming));

        var latest = products.stream().collect(Collectors.toMap(
                Product::sku, Function.identity(),
                BinaryOperator.maxBy(
                        Comparator.comparingInt(Product::revision)
                                .thenComparing(Product::label))));

        var counts = products.stream().collect(Collectors.toMap(
                Product::sku, p -> 1, Integer::sum));

        var ordered = products.stream().collect(Collectors.toMap(
                Product::sku, Product::label,
                (current, incoming) -> current,
                LinkedHashMap::new));

        var immutable = products.stream().collect(
                Collectors.toUnmodifiableMap(
                        Product::sku, Product::label,
                        (current, incoming) -> incoming));

        System.out.println("first=" + new TreeMap<>(first));
        System.out.println("last=" + new TreeMap<>(last));
        System.out.println("latestRevision="
                + new TreeMap<>(latest).get("A").revision());
        System.out.println("counts=" + new TreeMap<>(counts));
        System.out.println("orderedKeys="
                + new ArrayList<>(ordered.keySet()));
        System.out.println("unmodifiable=" + new TreeMap<>(immutable));

        checkFailure("modify", () -> immutable.put("Z", "new"));
        checkFailure("nullValue", () -> Stream.of("X").collect(
                Collectors.toUnmodifiableMap(
                        Function.identity(),
                        s -> (String) null)));
    }
}
```

Run:

```bash
javac DuplicateKeyPolicyDemo.java
java DuplicateKeyPolicyDemo
```

Output:

```text
withoutMerge=IllegalStateException
first={A=draft, B=base}
last={A=review, B=updated}
latestRevision=3
counts={A=3, B=2}
orderedKeys=[A, B]
unmodifiable={A=review, B=updated}
modify=UnsupportedOperationException
nullValue=NullPointerException
```

**Explanation:**

1. `withoutMerge` throws `IllegalStateException` because key `"A"` appears multiple times, even though every record is syntactically valid.
2. `first` keeps `A=draft` and `B=base` from the first occurrence in the ordered sequential stream.
3. `last` keeps `A=review` and `B=updated`, the values at the last occurrence of each key.
4. `latestRevision=3` differs from `last`: version `A=final` has the highest revision, even though it does not appear last in the list. This illustrates why "last seen" is not the same as "latest version."
5. `counts` does not discard duplicates; instead it sums counts for `A`/`B` via addition.
6. `orderedKeys=[A, B]` because the target Map was created with `LinkedHashMap::new` on a stream with encounter order.
7. `immutable` uses the merge overload of `toUnmodifiableMap`, resolving collisions and producing an unmodifiable Map.
8. `nullValue` is rejected because `toUnmodifiableMap` does not accept null values produced by mappers.

**Why is the output deterministic?** The example wraps Maps **without guaranteed iteration order** in `new TreeMap<>(...)`, instead of directly printing a `HashMap` or `toUnmodifiableMap` result. Only `ordered` is printed via `LinkedHashMap.keySet()` because the Map type and ordered sequential source guarantee key insertion order.

## 15. Common Pitfalls

| Situation | What Is Wrong? | How to Handle |
| --- | --- | --- |
| `Collectors.toMap(keyMapper, valueMapper)` when keys may repeat | Throws `IllegalStateException` by default | If duplicates are valid, provide `mergeFunction`; if invalid, keep fail-fast behavior |
| `(a, b) -> a` to "keep the latest record" | Only keeps the already-accumulated value; ignores revision/timestamp | Select using a comparator/metadata |
| `(a, b) -> b` on unordered data claiming "latest" | Merge order is not business time | Use timestamp/revision fields and tie-breaking |
| `(a, b) -> null` to "skip the new record" | `Map.merge` treats null as **removing the mapping** | Use `(a, b) -> a` or `filter` as needed |
| Using `Collectors.toMap(...)` and expecting a `HashMap` always | API does not guarantee implementation | Use the `mapFactory` overload when a specific type is needed |
| Wanting an unmodifiable Map, taking `toMap`, and assuming it cannot be modified | `toMap` API does not guarantee mutability | Use `toUnmodifiableMap` (Java 10+) |
| Wanting key order preserved while using `toUnmodifiableMap` | Iteration order is not guaranteed | Use `LinkedHashMap::new` and an unmodifiable wrapper if needed |
| `toUnmodifiableMap` with `null` keys/values | Javadoc forbids null | Check data policy and filter/validate |
| Picking one record when business requires all records | Data loss due to merging | Use `groupingBy` to produce `Map<K, List<T>>` |
| Assuming `Integer::sum` is safe for data exceeding `int` | Can overflow | Choose an appropriate numeric type/accumulator |
| Relying on `Map.toString()` to compare test results | Map order is not always fixed | Compare via `Map.equals` or sort when displaying |

## 16. Self-Check Exercises

Given the following list and assuming imports from `java.util`/`java.util.stream`:

```java
record Entry(String key, int priority, String value) {}

var entries = List.of(
        new Entry("A", 2, "older"),
        new Entry("B", 1, "only"),
        new Entry("A", 5, "newer"),
        new Entry("A", 3, "middle")
);
```

**Question 1:** What happens if you call `toMap(Entry::key, Entry::value)`?

**Answer:** Throws `IllegalStateException` because key `A` is duplicated. All four entries being valid objects does not prevent the collision error.

**Question 2:** In an ordered sequential stream, which values do `(a,b)->a` and `(a,b)->b` pick for `A`?

**Answer:** Keep first yields `A=older`; keep last yields `A=middle`. Neither automatically inspects `priority`.

**Question 3:** To choose `A=newer` because `priority=5`, what do you need to do?

**Answer:** Have `valueMapper` return the full `Entry`, then use `BinaryOperator.maxBy(Comparator.comparingInt(Entry::priority))` or a comparator with an appropriate tie-breaker. Returning only `Entry::value` loses the priority needed for comparison.

**Question 4:** To keep all entries for `A`?

**Answer:** Use `Collectors.groupingBy(Entry::key)` to get `Map<String, List<Entry>>`, rather than choosing a single representative.

**Question 5:** To get an unmodifiable Map result with a merge function and no nulls?

**Answer:** Use `Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)`. This is the standard overload since Java 10, though duplicate keys still must be handled according to business rules.

## 17. Checklist When Deciding Which Value to Keep

1. **Are duplicate keys valid data or an error?** If an error, let two-argument `toMap` throw `IllegalStateException`.
2. **If duplicates are valid, should the winner be chosen by encounter order or business criteria?** Do not conflate the two concepts.
3. **Does `valueMapper` retain enough information for comparison?** If `revision` is needed, do not map down to just a label.
4. **Does the comparator resolve ties unambiguously?** Account for distinct records that share equal revisions.
5. **Does the source have a well-defined order?** If not, avoid "first wins/last wins" based on implicit order.
6. **Will a parallel or concurrent collector be used?** Keep merges pure and associative; order-based requirements need explicit selection criteria.
7. **Is a Map iteration order required?** `LinkedHashMap::new` in the four-argument overload fits ordered sequential streams.
8. **Is an unmodifiable Map needed?** Use `toUnmodifiableMap` (watching out for nulls), or build a specialized Map and wrap it in a read-only view if custom ordering is required.
9. **Must all values for a key be preserved?** Consider `groupingBy` instead of merging down to one value.
10. **Do tests depend on iteration order?** Compare using `Map.equals` or build a `TreeMap`/`LinkedHashMap` with an explicit order contract.

## Conclusion

When multiple Stream elements produce the same Map key, **you must explicitly design the collision rule**. `Collectors.toMap` without a merge function throws an error — ideal when keys must be unique. If duplicate keys are normal data, the overload with `mergeFunction` lets you **keep the existing value, keep the incoming value, select by revision/timestamp, or aggregate**. Since Java 10, `Collectors.toUnmodifiableMap` offers the same capability when an unmodifiable result is needed.

**Keeping first/last** requires understanding encounter order; **choosing by criterion** requires a business-accurate comparator and tie-breaker; **keeping all** calls for `groupingBy`. Avoid merge functions with side effects, unintended null results, and assumptions about Map type or order not guaranteed by the API.

## Official References

- [Java SE 26 — `Collectors.toMap` and `Collectors.toUnmodifiableMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): overloads, duplicate key handling, `mergeFunction`, `mapFactory`, null constraints, and resulting Maps.
- [Java SE 26 — `Map.merge`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#merge(K,V,java.util.function.BiFunction)): value merging mechanics and the case where returning null removes the mapping.
- [Java SE 26 — `LinkedHashMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/LinkedHashMap.html): stable insertion order for Maps selected via `mapFactory`.
- [Java SE 26 — `Collectors.groupingBy`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#groupingBy(java.util.function.Function)): retaining all elements corresponding to a key.
- [Java SE 26 — `Collectors.toConcurrentMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toConcurrentMap(java.util.function.Function,java.util.function.Function,java.util.function.BinaryOperator)): differences when a concurrent, unordered collector is needed.
