# Java 10 – Map Collectors: Duplicate Keys and IllegalStateException

> **Scope:** Java 10 → **Map Collectors** → **Duplicate Keys and IllegalStateException**. This lesson explains `java.util.stream.Collectors.toMap`, `toUnmodifiableMap`, and handling duplicate keys using rules that still apply on Java 17+ and modern JDKs. `Collectors.toMap` has existed since Java 8; `Collectors.toUnmodifiableMap` was added in **Java 10**; `Collectors.toConcurrentMap` is also still used. Complete examples run with `javac --release 17`. `record` in the examples is an official feature since Java 16.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish **two different stream elements** from **two equal key values produced after running `keyMapper`**.
2. Explain why `Collectors.toMap(keyMapper, valueMapper)` throws **`IllegalStateException`** on duplicate keys, even when both values are identical.
3. Distinguish duplicate-key errors in `Collectors.toMap` from errors in `Map.of` and null errors.
4. Choose an overload with **`mergeFunction`** to resolve conflicts: summing, keeping first, keeping last, or selecting the best value.
5. Use `Collectors.groupingBy` when the requirement is to retain **all records** sharing a key rather than merging them into one.
6. Use `Collectors.toUnmodifiableMap` in Java 10+ and understand its distinct requirements regarding **null** and mutability.
7. Use `LinkedHashMap::new` when the result needs a meaningful iteration order, instead of relying on the default Map type.
8. Recognize risks in **parallel streams**, `toConcurrentMap`, non-associative merge operations, mutable keys, text normalization, and unordered sources.
9. Write tests aligned with the API contract without depending on exact error message wording or a specific JDK implementation.

## 2. Why Can a Map Collector Encounter Duplicate Keys?

A Stream provides elements `T`; the `toMap` collector uses two mappings:

~~~java
Collectors.toMap(keyMapper, valueMapper)
~~~

For each element:

- `keyMapper`: computes the key `K`.
- `valueMapper`: computes the value `U`.
- The collector must assemble **a `Map<K,U>`**, where each key maps to at most one value at a time.

A Map has no concept of "two independent entries sharing the same key according to `equals`." If two stream elements produce the same key, the collector must apply a **conflict policy**. With the two-argument overload, the default policy is **fail fast** rather than silently choosing one of the two values.

Example data:

| Source Element | `keyMapper` | `valueMapper` |
| --- | --- | --- |
| `Sale("A", 2)` | `"A"` | `2` |
| `Sale("B", 3)` | `"B"` | `3` |
| `Sale("A", 5)` | `"A"` | `5` |

The first and third elements both produce the key `"A"`. When the collector must combine them, the two-argument overload does not know whether to keep `2`, keep `5`, or sum them to `7`, so it throws `IllegalStateException`.

**Key point:** The error is determined by **the mapped key**, not simply by whether the source objects are `equals` to each other.

### 2.1. Minimal Program Demonstrating the Error

~~~java
import java.util.List;
import java.util.stream.Collectors;

class Example {
    record Sale(String sku, int quantity) {}

    static void run() {
        var input = List.of(
                new Sale("A", 2),
                new Sale("B", 3),
                new Sale("A", 5));

        // Throws IllegalStateException during collect:
        var result = input.stream().collect(
                Collectors.toMap(Sale::sku, Sale::quantity));
    }
}
~~~

This is an **illustrative snippet**, not a standalone main program. When `run()` executes, the terminal operation `collect` begins processing elements and detects the duplicate key. Creating the collector with `Collectors.toMap(...)` does not run the stream by itself; the exception is thrown **when collection actually executes**.

### 2.2. Two Identical Values Are Still Duplicate Keys

~~~java
var input = List.of(
        new Sale("A", 7),
        new Sale("A", 7));

// Still throws IllegalStateException:
var map = input.stream().collect(
        Collectors.toMap(Sale::sku, Sale::quantity));
~~~

There is no rule that "if `oldValue.equals(newValue)` then ignore." The two-argument overload **takes no merge function** and rejects duplicate keys even if both mapped values are identical. If business logic treats exact duplicates as valid, you must specify an explicit policy using the three-argument overload or validate the data beforehand.

## 3. How Are "Duplicate Keys" Actually Compared?

### 3.1. `equals` and `hashCode` of the Key

The collector compares keys according to the equality rules of the appropriate Map. For hash-based Maps, key objects must obey the Java contract:

- If `a.equals(b) == true`, then `a.hashCode() == b.hashCode()`.
- Equal hash codes are **not sufficient** to conclude two keys are equal; hash collisions must be resolved by equality.
- Do not mutate fields involved in `equals`/`hashCode` of a key after it has been placed into a hash-based Map.
- Do not treat reference identity `a == b` as synonymous with `equals`. Two `String` objects with different references can represent the same key by content.

~~~java
var key1 = new String("A");
var key2 = new String("A");
System.out.println(key1 == key2);      // false
System.out.println(key1.equals(key2)); // true
~~~

Even though these two Strings are not the same object, if they are produced by `keyMapper` for two elements, they are still treated as **duplicate keys**.

### 3.2. Keys Produced by a Normalization Function

~~~java
var names = List.of(" Ada ", "ada");

var counts = names.stream().collect(Collectors.toMap(
        name -> name.strip().toLowerCase(java.util.Locale.ROOT),
        name -> 1,
        Integer::sum));

System.out.println(counts.get("ada")); // 2
~~~

In the example, the original strings differ, but after `strip()` and lowercasing with `Locale.ROOT`, both yield key `"ada"`. This is a **duplicate after `keyMapper`**, not simply "two duplicate source objects."

`String.strip()` was introduced in Java 11; this example targets Java 17+. When Unicode normalization is needed, additional rules (NFC, locale, business ID) may apply; define them clearly and apply them consistently across ingestion, storage, and read paths.

### 3.3. Records May Not Be Equal, Yet `keyMapper` Still Collides

~~~java
record Product(String sku, long revision) {}

var data = List.of(
        new Product("p1", 1),
        new Product("p1", 2));

System.out.println(data.get(0).equals(data.get(1))); // false

// Still has duplicate key "p1":
// data.stream().collect(Collectors.toMap(Product::sku, Product::revision));
~~~

Records compare **all components** by default; two records with different revisions are not equal. Yet `Product::sku` selects a key based solely on SKU, so the two elements still collide on the same key. That is why `stream.distinct()` before `toMap` **does not reliably** prevent the error: `distinct()` relies on `equals` of the element *before* mapping to the key, whereas `toMap` relies on the selected key.

## 4. What Does `IllegalStateException` from `toMap` Mean?

For the overload:

~~~java
toMap(Function<? super T, ? extends K> keyMapper,
      Function<? super T, ? extends U> valueMapper)
~~~

The Java SE API specifies: if the mapped keys contain duplicates according to `Object.equals`, the collector throws `IllegalStateException` during collection. It does not silently overwrite, discard the later element, or sum values.

In modern JDKs, the message often resembles:

~~~text
Duplicate key A (attempted merging values 2 and 5)
~~~

**Do not assert the exact message text**: the wording, value order, stack trace details, and specific implementation are not a contract for business logic to rely on. What is specified is the **exception type** when duplicate keys occur in an overload without a merge function.

### 4.1. Where Should the Error Be Caught?

If duplicate keys represent **invalid data**, allow `IllegalStateException` to propagate to an appropriate handling boundary, or translate it into a domain error containing specific input details. Do not wrap a broad `IllegalStateException` catch and assume every failure came from duplicates: other parts of the pipeline could throw the same exception type.

Example for **explaining the error during experimentation**:

~~~java
try {
    input.stream().collect(
            Collectors.toMap(Sale::sku, Sale::quantity));
} catch (IllegalStateException expected) {
    System.out.println("duplicate key detected");
}
~~~

In production APIs, decide whether duplicates should be a domain error with a clear error code, or a valid case requiring merging. If you need to report **which key collided and at which positions**, a collector's `mergeFunction` only receives **two values**, not the key directly; you can validate keys via an explicit step or carry the key inside the value object to build detailed diagnostics.

### 4.2. Do Not Confuse with `Map.of`

~~~java
// Throws IllegalArgumentException when creating the Map:
Map.of("A", 1, "A", 2);
~~~

`Map.of` takes key/value pairs and rejects duplicate keys with `IllegalArgumentException`. `Collectors.toMap(keyMapper, valueMapper)` rejects duplicate keys during collection with `IllegalStateException`. The two APIs operate in different contexts; do not catch one exception type assuming it covers the other API.

## 5. Resolving Duplicates with the `mergeFunction` Overload

Choose:

~~~java
Collectors.toMap(keyMapper, valueMapper, mergeFunction)
~~~

Here `mergeFunction` has type `BinaryOperator<U>`, receiving **the existing value mapped to the key** and **the new value**, and deciding the resulting value. The contract uses the Map merge mechanism; when two elements produce the same key, this function resolves the conflict.

### 5.1. Summing Quantities

~~~java
var totals = sales.stream().collect(Collectors.toMap(
        Sale::sku,
        Sale::quantity,
        Integer::sum));

System.out.println(totals.get("A")); // 7
System.out.println(totals.get("B")); // 3
~~~

With source `A→2`, `B→3`, `A→5`, `Integer::sum` adds the quantities for the same key. This policy makes sense for total sales/quantities when records are line items, and does not make sense if quantity is a "latest state" where only one record should be kept.

Because `Integer::sum` is associative and commutative under 32-bit modulo addition, it is much more suitable than order-dependent merges in parallel processing; however, remember that **`int` can overflow**. For large totals, consider `long`, `Math.addExact`, or `BigInteger` depending on business needs.

### 5.2. Keeping the First Record – `first wins`

~~~java
var first = sales.stream().collect(Collectors.toMap(
        Sale::sku,
        java.util.function.Function.identity(),
        (existing, incoming) -> existing));
~~~

`Function.identity()` keeps the `Sale` object itself as the value. With a **sequential stream having a defined encounter order**, the first occurrence of key `A` is the `revision=1` record, and `existing` is retained when later records arrive.

Important:

- `first wins` means first in the **defined encounter order** of the source/pipeline; a `HashSet`, unordered stream, or unordered `toConcurrentMap` does not provide the same guarantee.
- The merge function is a **value** logic rule and does not require changing `Sale`'s `equals`.
- For database results, only rely on "first" if the query has an explicit ordering (e.g., `ORDER BY`); do not rely on arbitrary order.
- If you want both to keep the first record and preserve key iteration order, use the four-argument overload with `LinkedHashMap::new` (see Section 7).

### 5.3. Keeping the Last Record – `last wins`

~~~java
var last = sales.stream().collect(Collectors.toMap(
        Sale::sku,
        java.util.function.Function.identity(),
        (existing, incoming) -> incoming));
~~~

In an ordered sequential stream, the later `A` replaces the earlier `A`. This makes sense if the source is already ordered by a "later record takes precedence" rule and you want the latest value by **source order**, not by timestamp.

Do not assume "last in stream" equals "latest by time." If the source is reverse-sorted or contains late-arriving events, `last wins` does not mean the newest record. When a version/time field exists, select using that field.

### 5.4. Choosing the Record with the Higher Version

~~~java
var newest = sales.stream().collect(Collectors.toMap(
        Sale::sku,
        java.util.function.Function.identity(),
        (a, b) -> a.revision() >= b.revision() ? a : b));
~~~

This is a **max revision** policy. On equal revisions, the pattern above keeps `a`; if source order is unstable, tie outcomes can depend on processing order. For order-independent determinism, add a clear tie-breaker (such as a unique ID, preferred source, or conflict rejection) and keep the merge function properly associative.

### 5.5. When Merge Returns `null`

According to `Map.merge`, if the remapping function returns `null`, the existing mapping **is removed**:

~~~java
var result = List.of("P", "P").stream().collect(
        Collectors.toMap(
                java.util.function.Function.identity(),
                value -> 1,
                (existing, incoming) -> null));

System.out.println(result.containsKey("P")); // false
~~~

Do not confuse `null` as the **merge result** with a `null` value produced directly by `valueMapper`: those are two different situations. Removing the mapping when merge returns null can cause surprising behavior if the key appears a third time: the third occurrence can re-insert the mapping. Do not use this tactic as a "drop all duplicates" rule unless you have modeled the full rule set.

## 6. If You Need to Keep **Every** Duplicate Record, Use `groupingBy`

Suppose `A` has two records and you need to analyze both rather than keeping only one representative:

~~~java
var grouped = sales.stream().collect(
        Collectors.groupingBy(
                Sale::sku,
                java.util.LinkedHashMap::new,
                Collectors.toList()));

System.out.println(grouped.get("A").size()); // 2
~~~

The result has logical shape `Map<String,List<Sale>>`, so each key holds a **list** of records. `groupingBy` does not throw simply because two elements produce the same group key, unlike the `toMap` overload without a merger.

This is not the same contract as `Map<String,Sale>` or `Map<String,Integer>`:

- `toMap` fits when you truly want **one value per key** with an explicit conflict policy.
- `groupingBy` fits when every element in a group matters.
- `groupingBy(..., counting())` or `summingInt(...)` fits when per-group statistics are needed.
- If you want an unmodifiable collection result, you must design an appropriate snapshot step; `groupingBy` does not guarantee returning an immutable Map or Lists.

### 6.1. Why Isn't `distinct()` a Universal Cure?

~~~java
record Sale(String sku, int quantity, int revision) {}

var input = List.of(
        new Sale("A", 2, 1),
        new Sale("A", 5, 2));
~~~

The two records differ in quantity/revision, so default `equals` returns `false`. Thus `input.stream().distinct()` retains both. If followed immediately by `Collectors.toMap(Sale::sku, Sale::quantity)`, `keyMapper` still produces two `"A"` keys and throws an exception.

To deduplicate by `sku`, **choose a key and merge policy** or group by SKU. Do not expect `distinct()` to infer domain relationships.

## 7. The Four-Argument Overload and the Role of `mapFactory`

Signature:

~~~java
toMap(keyMapper, valueMapper, mergeFunction, mapFactory)
~~~

`mapFactory` supplies the target Map, for example `LinkedHashMap::new`:

~~~java
var orderedFirst = sales.stream().collect(Collectors.toMap(
        Sale::sku,
        java.util.function.Function.identity(),
        (existing, incoming) -> existing,
        java.util.LinkedHashMap::new));
~~~

With a sequential stream having a stable order, `LinkedHashMap` iterates keys by **insertion order** by default. If key `A` is seen first and then `B`, the second occurrence of `A` does not move key `A` to the end.

~~~java
System.out.println(new java.util.ArrayList<>(orderedFirst.keySet()));
// [A, B]
~~~

**Distinguish the two policies:**

- Keeping the **value** via `first wins` or `last wins` is the job of `mergeFunction`.
- Keeping the **key iteration order** of the Map is the job of `mapFactory` and source order. `LinkedHashMap` does not make a collector automatically handle duplicates the way you want if `mergeFunction` is missing.

The two- or three-argument overloads of `toMap` do not guarantee the Map implementation type, mutability, serializability, or thread-safety of the returned Map. On a given OpenJDK build you often observe `HashMap`, but do not write APIs assuming the result is always `HashMap` or always preserves encounter order. When a specific structure is required, use the four-argument overload.

### 7.1. `TreeMap`/Comparator Can Change the "Notion of Duplicate"

If you supply a `TreeMap` with a custom `Comparator` as `mapFactory`, "same key" equivalence in the Map can be determined by comparator comparison rather than `equals` as `HashMap` uses. For instance, a case-insensitive comparator treats `"A"` and `"a"` as the same key.

Therefore, for portable results, ensure the comparator is **consistent with `equals`** if the API expects standard Map semantics, or clearly document the domain comparator and test its behavior. Do not confuse duplicate errors from **key mapping** with changing the key identity strategy in the Map implementation.

## 8. Java 10: `Collectors.toUnmodifiableMap` and Duplicate Keys

Java 10 provides two important overloads:

~~~java
Collectors.toUnmodifiableMap(keyMapper, valueMapper)
Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)
~~~

Comparison:

| Case | Two-arg `toMap` | Two-arg `toUnmodifiableMap` |
| --- | --- | --- |
| Duplicate key from `keyMapper` | `IllegalStateException` | `IllegalStateException` |
| Can provide a merge function? | Yes, via 3-arg / 4-arg overloads | Yes, via 3-arg overload |
| Guaranteed unmodifiable result? | **Not guaranteed** | **Yes** |
| Guaranteed iteration order? | **No** | **No** |
| Allows null keys/values in output? | Do not rely on implementation behavior for nulls; validate explicitly | **No**; `NullPointerException` |
| When to use? | Creating a Map for APIs not requiring immutability or needing a supplier | Publishing an unmodifiable-structure snapshot directly from a pipeline |

### 8.1. Without a merge function: still throws `IllegalStateException`

~~~java
// Two records with duplicate SKU "A" → IllegalStateException
var frozen = sales.stream().collect(
        Collectors.toUnmodifiableMap(
                Sale::sku, Sale::quantity));
~~~

Unmodifiability does **not** automatically resolve key conflicts.

### 8.2. With a merge function: aggregates and returns an unmodifiable Map

~~~java
var frozenTotals = sales.stream().collect(
        Collectors.toUnmodifiableMap(
                Sale::sku, Sale::quantity, Integer::sum));

System.out.println(frozenTotals.get("A")); // 7
// frozenTotals.put("C", 1); // Compiles, but throws UnsupportedOperationException at runtime
~~~

When you need aggregated values and want to block mapping modifications after collection, this is the appropriate API on Java 10+. It does not deep-copy mutable key/value objects; it only protects **the mapping structure**.

### 8.3. `null` Must Be Distinguished from Duplicate Keys

`Collectors.toUnmodifiableMap` **rejects both null keys and null values**. If `keyMapper` or `valueMapper` returns `null`, the Javadoc specifies `NullPointerException`. Do not describe this situation as a "duplicate-key IllegalStateException," because the root cause and fix are different.

~~~java
var source = List.of("ok", "bad");

// Throws NullPointerException because valueMapper returns null for "bad":
// source.stream().collect(Collectors.toUnmodifiableMap(
//     java.util.function.Function.identity(),
//     value -> value.equals("bad") ? null : value));
~~~

If null carries domain meaning, validate or map it to a type representing that state (such as a value object or `Optional` at an appropriate boundary) **before** collecting into an unmodifiable Map. With regular `toMap`, null behavior may depend on the Map implementation or execution path; do not write code relying on it allowing nulls.

### 8.4. Do Not Confuse `Collectors.toUnmodifiableMap` with `Map.copyOf`

- `toUnmodifiableMap` turns **a stream of elements** into a Map using `keyMapper`, `valueMapper`, and an optional merger.
- `Map.copyOf(existingMap)` takes **an existing Map**. At that point, a valid Map already cannot contain two entries with the same key, because earlier `put` calls resolved them by some rule.
- Thus, `Map.copyOf` cannot "recover" duplicate records that were overwritten while building the Map, whereas `toUnmodifiableMap` can detect or handle them right inside the stream.

## 9. Multi-Threading and Parallel Streams

### 9.1. `toMap` Is Not a Concurrent Collector

In the Javadoc, `toMap` is not a concurrent collector. With parallel streams, the combiner must merge intermediate Maps; merging keys from one Map into another can incur overhead.

~~~java
var totals = sales.parallelStream().collect(
        Collectors.toMap(
                Sale::sku,
                Sale::quantity,
                Integer::sum));
~~~

With an associative, side-effect-free summation policy, the per-key sum remains consistent. However, if the merge depends on order, timing, external state, or side effects, partitioning and combining Maps can produce confusing results and lose determinism. Do not parallelize merely because the dataset looks "large"; measure with realistic workloads.

### 9.2. `toConcurrentMap` Is a Concurrent and Unordered Collector

~~~java
var concurrentTotals = sales.parallelStream().collect(
        Collectors.toConcurrentMap(
                Sale::sku,
                Sale::quantity,
                Integer::sum));
~~~

`toConcurrentMap` returns a `ConcurrentMap` by contract, fitting certain parallel workloads. However, the **two-argument** overload `toConcurrentMap(keyMapper, valueMapper)` still throws `IllegalStateException` on duplicate keys; you still need the merger overload when duplicates are valid.

**Very important:** `toConcurrentMap` is defined as a **concurrent, unordered collector**. Do not use a merger like `(old, next) -> old` or `(old, next) -> next` and promise "first/last in input order" in an unordered/concurrent pipeline. If business logic genuinely requires order, process sequentially from a source with a clear encounter order, or select by an order-independent key/version.

### 9.3. Merge Functions Should Be Associative, Pure, and Unsurprising

With a collector that may combine partial results, an appropriate merge should:

- Be **associative** when consistent results are required regardless of partitioning.
- Not mutate shared mutable state or depend on callback invocation counts.
- Perform no I/O, event emission, or database writes inside the merger.
- If unordered/parallel, use a **commutative** merge or deterministic tie-breaker when results must not depend on encounter order.
- If values are mutable, avoid mutating an existing value object in place that another thread might be accessing; return a new value object instead if needed.

Subtraction is not associative: `(10 - 3) - 2` differs from `10 - (3 - 2)`. A merge like `(a,b)->a-b` is therefore dangerous for predictable outcomes in a parallel stream. Choose an aggregation rule that fits the algebra of the data.

## 10. Diagnosing Duplicate-Key Errors in Real Applications

### 10.1. Common Causes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Two users collide into one key | `keyMapper` only uses display name, not a unique ID | Choose a genuinely unique ID |
| Error after trim/lowercase | Two distinct inputs normalize to the same key | Define canonicalization and merge/reject explicitly |
| Different records share a key | `distinct()` compares whole records, while `keyMapper` extracts one field | Group or merge by that field |
| Error when two values are identical | Two-argument overload still rejects duplicate keys | Choose an "identical allowed" rule, merger, or validate |
| Works in dev, fails in prod | Prod dataset has real duplicates or a different stream source | Reproduce with anonymized sample data |
| Fails only in parallel pipeline | Duplicates exist and/or unsafe merger with different processing order | Use associative policies, inspect input, test both sequential and parallel |
| Error from `toUnmodifiableMap` on null value | `NullPointerException`, not a duplicate-key exception | Validate nulls and mapper outputs |
| Error because key has mutable fields | Key hash/equality changes while stored in Map | Use immutable keys |
| Results vary across runs | `first/last wins` on an unordered source | Define source order or an order-independent comparator |

### 10.2. Finding Offending Keys Before Building the Map

If you need to detect duplicate keys and report the exact offending items, group **by the same `keyMapper`** and check group sizes:

~~~java
var bySku = sales.stream().collect(
        Collectors.groupingBy(Sale::sku));

var duplicateKeys = bySku.entrySet().stream()
        .filter(entry -> entry.getValue().size() > 1)
        .map(java.util.Map.Entry::getKey)
        .sorted()
        .toList();

System.out.println(duplicateKeys); // [A] with the lesson's data
~~~

Here `groupingBy` is used as a **validation step**, not because the final return type must be `Map<String,List<Sale>>`. This retains all records for detailed error reporting, at the cost of extra memory and computation. For large inputs or fail-fast reporting on the first duplicate, you can loop using `Map.putIfAbsent` and report the key/position directly (ensuring consistent input data and policy).

### 10.3. Using an Explicit Loop for Domain Errors with Specific Keys

~~~java
var index = new java.util.LinkedHashMap<String, Sale>();
for (var sale : sales) {
    var previous = index.putIfAbsent(sale.sku(), sale);
    if (previous != null) {
        throw new IllegalArgumentException(
                "Duplicate SKU: " + sale.sku());
    }
}
~~~

This snippet is **illustrative inside a method having `sales` and record `Sale`**, not a standalone main. It throws a domain error `IllegalArgumentException` with the explicit key; exception choice depends on your API. `putIfAbsent` only matches the "mapping already exists" rule when values are non-null, like the `Sale` record here. If null values are permitted and an existing key still counts as a duplicate, use `containsKey` with an explicit policy.

### 10.4. Do Not Catch the Exception and Silently Return an Empty Map

~~~java
// Anti-pattern, do not apply:
// try { return stream.collect(toMap(...)); }
// catch (IllegalStateException ignored) { return Map.of(); }
~~~

This hides lost data and misleads callers into thinking there was no data. Depending on requirements, either:

- Reject the input and return an error with a message/record index;
- Choose a genuinely appropriate merge function;
- Group the records and return all of them;
- Clean/normalize the source and log data errors in a controlled manner.

Never turn an important data issue into a "successful" empty Map.

## 11. Complete Tested Java 17+ Example

The following program verifies `IllegalStateException` for both collectors without a merger, and demonstrates duplicate-handling policies. It **does not directly print a default `HashMap`** or unstable exception messages, so the stdout below is reliable on Java 17+.

Save the file with exact name **`DuplicateKeyCollectorDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class DuplicateKeyCollectorDemo {
    record Sale(String sku, int quantity, int revision) {}

    public static void main(String[] args) {
        var sales = List.of(
                new Sale("A", 2, 1),
                new Sale("B", 3, 1),
                new Sale("A", 5, 2));

        try {
            sales.stream().collect(Collectors.toMap(
                    Sale::sku, Sale::quantity));
        } catch (IllegalStateException expected) {
            System.out.println("duplicate-toMap=IllegalStateException");
        }

        var identical = List.of(
                new Sale("X", 7, 1),
                new Sale("X", 7, 2));
        try {
            identical.stream().collect(Collectors.toMap(
                    Sale::sku, Sale::quantity));
        } catch (IllegalStateException expected) {
            System.out.println("equal-values-still-duplicate=true");
        }

        var totals = sales.stream().collect(Collectors.toMap(
                Sale::sku, Sale::quantity, Integer::sum));
        System.out.println("totals-A=" + totals.get("A"));
        System.out.println("totals-B=" + totals.get("B"));

        var first = sales.stream().collect(Collectors.toMap(
                Sale::sku,
                Function.identity(),
                (existing, incoming) -> existing,
                LinkedHashMap::new));
        var last = sales.stream().collect(Collectors.toMap(
                Sale::sku,
                Function.identity(),
                (existing, incoming) -> incoming,
                LinkedHashMap::new));
        System.out.println("first-A-revision=" + first.get("A").revision());
        System.out.println("last-A-revision=" + last.get("A").revision());
        System.out.println("ordered-keys=" + new ArrayList<>(first.keySet()));

        var grouped = sales.stream().collect(Collectors.groupingBy(
                Sale::sku, LinkedHashMap::new, Collectors.toList()));
        System.out.println("grouped-A-size=" + grouped.get("A").size());

        try {
            sales.stream().collect(Collectors.toUnmodifiableMap(
                    Sale::sku, Sale::quantity));
        } catch (IllegalStateException expected) {
            System.out.println("duplicate-unmodifiable=IllegalStateException");
        }

        var frozen = sales.stream().collect(Collectors.toUnmodifiableMap(
                Sale::sku, Sale::quantity, Integer::sum));
        System.out.println("frozen-A=" + frozen.get("A"));
        try {
            frozen.put("C", 1);
        } catch (UnsupportedOperationException expected) {
            System.out.println("frozen-write=blocked");
        }

        try {
            List.of("ok", "bad").stream().collect(
                    Collectors.toUnmodifiableMap(
                            Function.identity(),
                            value -> value.equals("bad") ? null : value));
        } catch (NullPointerException expected) {
            System.out.println("unmodifiable-null-value=rejected");
        }

        try {
            List.of("A", "B").stream().collect(
                    Collectors.toUnmodifiableMap(
                            value -> value.equals("B") ? null : value,
                            Function.identity()));
        } catch (NullPointerException expected) {
            System.out.println("unmodifiable-null-key=rejected");
        }

        var normalized = List.of(" Ada ", "ada").stream()
                .map(value -> value.strip().toLowerCase(Locale.ROOT))
                .collect(Collectors.toMap(
                        Function.identity(), value -> 1, Integer::sum));
        System.out.println("normalized-ada-count=" + normalized.get("ada"));

        var concurrent = sales.parallelStream().collect(
                Collectors.toConcurrentMap(
                        Sale::sku, Sale::quantity, Integer::sum));
        System.out.println("concurrent-A=" + concurrent.get("A"));

        var removed = List.of("P", "P").stream()
                .collect(Collectors.toMap(
                        Function.identity(), value -> 1,
                        (existing, incoming) -> null));
        System.out.println("null-merge-removes-key=" + !removed.containsKey("P"));
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac --release 17 DuplicateKeyCollectorDemo.java
java DuplicateKeyCollectorDemo
~~~

**Exact stdout** (compiled and run successfully):

~~~text
duplicate-toMap=IllegalStateException
equal-values-still-duplicate=true
totals-A=7
totals-B=3
first-A-revision=1
last-A-revision=2
ordered-keys=[A, B]
grouped-A-size=2
duplicate-unmodifiable=IllegalStateException
frozen-A=7
frozen-write=blocked
unmodifiable-null-value=rejected
unmodifiable-null-key=rejected
normalized-ada-count=2
concurrent-A=7
null-merge-removes-key=true
~~~

### 11.1. Explanation of Each Output Group

- The first two lines prove **duplicate keys** cause the two-argument `toMap` overload to throw `IllegalStateException` whether values differ or are identical.
- `totals-A=7` is the result of `2+5`; `totals-B=3` because SKU B has only one record.
- `first-A-revision=1` and `last-A-revision=2` confirm the two value selection policies in an **ordered sequential stream**.
- `ordered-keys=[A, B]` comes from `LinkedHashMap::new`, not an ordering guaranteed by default `toMap`.
- `grouped-A-size=2` because `groupingBy` retains both `Sale` records in group A.
- `duplicate-unmodifiable=IllegalStateException` shows that Java 10 `toUnmodifiableMap` does not automatically merge duplicate keys.
- `frozen-A=7` and `frozen-write=blocked`: merging succeeds and produces a structurally unmodifiable Map.
- The two `unmodifiable-null-...` lines verify that null keys and null values trigger `NullPointerException`, separate from duplicate-key exceptions.
- `normalized-ada-count=2` shows two initially different strings colliding after normalization.
- `concurrent-A=7` verifies aggregation with `toConcurrentMap`, without checking order in the concurrent Map.
- `null-merge-removes-key=true` illustrates that a `null` return from the remapping function removes the existing mapping per `Map.merge`.

### 11.2. Limitations to Understand

This runnable code is not a benchmark. It cannot prove that every merger is safe in parallel streams, that every data source has an encounter order, or that exception messages are identical across JDKs. The program focuses on **the contracts**: duplicate keys on overloads without a merger, deterministic policies, unmodifiable Maps, and null restrictions.

## 12. Quick Selection Table: Which Requirement, Which Collector?

| Business Requirement | Approach | Result |
| --- | --- | --- |
| Keys must be unique; duplicates are errors | `toMap(keyMapper, valueMapper)` | Throws `IllegalStateException` on duplicates |
| Unique keys; want an unmodifiable Map | `toUnmodifiableMap(keyMapper, valueMapper)` | Throws `IllegalStateException` on duplicates, rejects nulls |
| Rows with the same key should be summed | `toMap(..., Integer::sum)` or `toUnmodifiableMap(..., Integer::sum)` | One total per key |
| Keep the first record in an ordered sequential stream | `toMap(..., (old, next) -> old)` | One selected value per key |
| Keep the last record in an ordered sequential stream | `toMap(..., (old, next) -> next)` | One selected value per key |
| Choose highest version | `toMap(..., mergeByVersion)` | One winning record per rule |
| Keep all elements for each key | `groupingBy(keyMapper)` | `Map<K,List<T>>` |
| Need key insertion order | `toMap(..., merger, LinkedHashMap::new)` | Map iterates in insertion order |
| Multi-core, unordered per-key aggregation | `toConcurrentMap(..., associativeMerger)` | ConcurrentMap; no first/last promise |
| Duplicate data needs rich contextual error message | Pre-validate via grouping/loop | Reports key, index, record per domain |
| Source is an already-built Map | `Map.copyOf(existingMap)` if snapshot needed | No longer possible to detect duplicates overwritten earlier |

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Same key means `toMap` automatically keeps the later one" | Actually throws `IllegalStateException` in 2-arg overload | Choose an explicit merger |
| "Values are equal so duplicates are ignored" | Still throws an error | Choose a deduplication rule or validate |
| "`distinct()` prevents all duplicate-key errors" | It uses source object equality, not `keyMapper` | Use a key-based policy |
| "`HashMap` can store two entries with the same key" | A Map cannot have two independent mappings for one key | Use `groupingBy` if multiple values are needed |
| "`Map.of` and `toMap` throw the same exception" | `Map.of` duplicate key → `IllegalArgumentException` | Catch the exception appropriate for the API |
| "`toUnmodifiableMap` needs no merge because it is immutable" | Still throws `IllegalStateException` on duplicate keys | Add a merger or reject |
| "Null always means duplicate key" | Null in `toUnmodifiableMap` → `NullPointerException` | Validate keys/values |
| "`toMap` always returns a mutable `HashMap`" | API does not guarantee type/mutability | Use an explicit supplier if needed |
| "Keep first/last in a concurrent unordered stream" | Order is unstable relative to input | Use ordered sequential or a priority rule |
| "Merger can emit an event on every invocation" | Callback may run while combining partial results; side effects are hard to control | Keep the merger pure |
| "Returning null from merger means ignore the new item" | `Map.merge` removes the existing mapping | Return `old` if you want to keep the old value |
| "Only change `hashCode` to deduplicate" | Violates the `equals`/`hashCode` contract | Design immutable keys with proper equality |
| "No need to inspect `keyMapper` because source objects are unique" | Multiple unique objects can still produce the same key | Check canonicalization and key domain |
| "Catch all `IllegalStateException` and return an empty Map" | Hides data errors and may swallow unrelated exceptions | Handle at the proper business boundary |
| "Sort by name and take last to mean latest" | Name order is not version/time order | Select by version/timestamp with a tie-breaker |
| "Tested parallel once so it is deterministic" | One schedule does not test all combination trees | Reason about associativity and test thoroughly |

## 14. Self-Check Exercises and Answers

**Exercise 1.** What happens in `List.of("A", "A").stream().collect(Collectors.toMap(Function.identity(), value -> 1))`?

**Answer:** Throws `IllegalStateException` because two elements produce the same key `"A"`. Both values being `1` does not change that.

**Exercise 2.** Does `Map.of("A",1,"A",2)` throw the same exception?

**Answer:** No. `Map.of` rejects duplicate keys with `IllegalArgumentException`.

**Exercise 3.** Given `Sale(A,2)` and `Sale(A,5)`, which overload yields `A→7`?

**Answer:** `Collectors.toMap(Sale::sku, Sale::quantity, Integer::sum)`; the resulting value for A is 7.

**Exercise 4.** To keep the first record of SKU A from an ordered `List` source, what merger should you write?

**Answer:** `(existing, incoming) -> existing` on a sequential stream with a clear encounter order. If the source is unordered, "first" is not well-defined for business logic.

**Exercise 5.** To keep the last record of SKU A, what merger should you write?

**Answer:** `(existing, incoming) -> incoming` on an ordered sequential stream. Do not call it "latest by version" if ordering is not based on revision.

**Exercise 6.** Why doesn't `stream.distinct()` eliminate `Product("p1",1)` and `Product("p1",2)` before `toMap(Product::sku,...)`?

**Answer:** Record equality includes revision, so they are not equal; `keyMapper` only picks SKU, so they collide during Map creation.

**Exercise 7.** When does `List.of(" Ada ", "ada")` produce duplicate keys?

**Answer:** When `keyMapper` normalizes (e.g., trim/strip then lowercase with `Locale.ROOT`) so both become `"ada"`.

**Exercise 8.** To keep all `Sale`s with SKU A, should you choose `toMap` or `groupingBy`?

**Answer:** `groupingBy(Sale::sku)` if you need `Map<String,List<Sale>>`; `toMap` only keeps one value per key when given a merger.

**Exercise 9.** Does Java 10's `toUnmodifiableMap` eliminate duplicate-key errors?

**Answer:** No. The two-argument overload throws `IllegalStateException`; the three-argument overload accepts a merger to resolve conflicts.

**Exercise 10.** What error can `toUnmodifiableMap` throw when `valueMapper` returns null?

**Answer:** `NullPointerException` because this collector forbids null keys/values; it is not a duplicate-key error.

**Exercise 11.** After `toMap(..., Integer::sum)`, is the result guaranteed to always be a mutable `HashMap`?

**Answer:** No; Java SE does not guarantee the implementation, mutability, serializability, or thread safety of the Map returned by regular `toMap`. If you need a specific Map type, use the four-argument overload.

**Exercise 12.** To iterate keys in first-insertion order, what should you use?

**Answer:** `Collectors.toMap(keyMapper, valueMapper, mergeFunction, LinkedHashMap::new)` on a source with a clear encounter order.

**Exercise 13.** Does `toConcurrentMap` support duplicate keys with a merger?

**Answer:** Yes. Use the `toConcurrentMap(keyMapper,valueMapper,mergeFunction)` overload. The two-argument overload still rejects duplicates; the concurrent collector is unordered, so do not promise first/last by input order.

**Exercise 14.** What happens if `mergeFunction` returns `null` on a duplicate key?

**Answer:** Under `Map.merge` mechanics, the mapping is removed. This is not "keep existing"; if the key appears again later, it can be re-added.

**Exercise 15.** If records have versions, why is max revision usually better than first/last?

**Answer:** Because first/last depends on source order, whereas picking the highest version follows the business criterion. A tie-breaker is needed for equal versions.

**Exercise 16.** Should you assert the exact text of `IllegalStateException.getMessage()` in portable tests?

**Answer:** No. Check the exception type and behavior; the specific message text may vary across implementations/JDKs.

**Exercise 17.** If you want to show the offending key along with both source records to fix bad data, does `toMap`'s merger receive the key directly?

**Answer:** No; the merger receives two **values**. Validate beforehand using `groupingBy` or a loop by key, or carry key info inside the value to produce proper diagnostics.

**Exercise 18.** Why is the merge `(a,b)->a-b` not a good choice for a parallel pipeline?

**Answer:** Subtraction is not associative; the result depends on grouping and merge order. Use an associative/pure merge operation or process sequentially as required.

## 15. Production Code Checklist

Before choosing a map collector, check in order:

1. **What is the key?** Does `keyMapper` use a unique ID or an easily duplicated display name?
2. **Can normalization introduce collisions?** Case-folding, trimming, Unicode normalization, versions, tenant IDs?
3. **Are duplicates an error or valid?** If an error, does the domain message need to include the key/position?
4. **If duplicates are valid, what is the merger?** Sum, first, last, max version, tie-breaker, or keep all?
5. **Is the source ordered?** If not, do not choose first/last without defining an additional policy.
6. **Do you need all records?** If so, use `groupingBy`.
7. **Do you need an unmodifiable Map?** Choose `toUnmodifiableMap` or create a snapshot once finished; understand null restrictions.
8. **Can keys/values be null?** Validate upfront; do not blame every NPE on duplicate keys.
9. **Do you need insertion order or a specific implementation?** Use the overload with `mapFactory` such as `LinkedHashMap::new`.
10. **Are you using a parallel/concurrent collector?** The merger must be appropriately associative, side-effect-free, and order-independent if the collector is unordered.
11. **Are keys mutable?** Ensure `equals`/`hashCode` remain stable while the key is in the Map.
12. **Do tests verify the right API contract?** Check data, exception types, and policies without relying on `HashMap` output order or exact message strings.
13. **Is there excessive copying or re-collecting?** For large pipelines, measure CPU/memory with realistic workloads instead of guessing optimizations.

## 16. Official Documentation Sources

1. [Java SE 17 – Collectors](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html): two/three/four-argument `toMap` overloads, duplicate key → `IllegalStateException`, merger and `mapFactory`, `groupingBy`, and `toConcurrentMap`.
2. [Java SE 25 – Collectors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): modern contract, `toUnmodifiableMap` (Since 10), null restrictions, and duplicate behavior.
3. [Oracle – Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): explains `toUnmodifiableMap`, duplicate keys, and merge functions.
4. [Java SE 17 – Map.merge](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#merge(K,V,java.util.function.BiFunction)): remapping function behavior, especially null return removing mappings.
5. [Java SE 17 – LinkedHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/LinkedHashMap.html): insertion order and semantics of updating an existing key's value.
6. [Java SE 17 – Stream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html): encounter order, `distinct`, parallel streams, and terminal operations.
7. [Java SE 17 – Object.equals/hashCode](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Object.html): key equality and the hash code contract.
8. [OpenJDK – JEP 269](https://openjdk.org/jeps/269): unmodifiable collection factories introduced in Java 9, helping distinguish `Map.of` from collectors.
9. [OpenJDK – JEP 286](https://openjdk.org/jeps/286): local-variable type inference `var` from Java 10, used in the examples.
10. [Java SE 17 – Collectors.toUnmodifiableMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableMap(java.util.function.Function,java.util.function.Function)): overload introduced in Java 10 and fail-on-duplicate mechanism.

**Conclusion:** With `Collectors.toMap(keyMapper,valueMapper)` and `Collectors.toUnmodifiableMap(keyMapper,valueMapper)`, **duplicate keys after `keyMapper` result in `IllegalStateException`**, even when both values are identical. If duplicates are valid, you must define an explicit merger; if all records must be kept, use `groupingBy`. Choose Map types, ordering, and null/concurrency semantics based on the **API contract**, avoiding reliance on implementation details or unguaranteed ordering.
