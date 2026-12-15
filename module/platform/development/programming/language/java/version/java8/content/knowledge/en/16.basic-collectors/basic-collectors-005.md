# `Collectors.toMap` and Duplicate Key Errors in Java Stream

`Collectors.toMap` turns elements in a `Stream<T>` into **key → value** pairs and gathers them into a `Map<K,V>`. Unlike a `List`, a `Map` cannot hold two separate mappings with the same key under the map's key-comparison rules. Therefore, before using `toMap`, you must answer: **are the keys truly unique, and if duplicates occur, what should the business logic do?**

This is foundational knowledge for **Basic Collectors** in Java 8, and still applies to the modern Stream API. The complete examples below are Java 8 compatible and run on JDK 17+.

## 1. How Does `toMap` Work?

Basic form:

~~~java
Map<K, V> result = source.stream().collect(
    Collectors.toMap(
        item -> key,     // keyMapper: extracts key K from element T
        item -> value    // valueMapper: extracts value V from element T
    )
);
~~~

- **`keyMapper`** runs on each input element to produce a key `K`, such as a product ID, user ID, or order ID.
- **`valueMapper`** produces the value `V` for that key, such as quantity, name, or the element itself via `Function.identity()`.
- The collector builds the map; if **two elements produce a duplicate key**, the two-argument form has no way to resolve it and throws `IllegalStateException`.
- `toMap` is terminal collection via `collect(...)`. Unlike simply declaring `filter` or `map`, calling `collect` consumes the stream.

Example with unique keys:

~~~java
Map<String, Integer> lengths = Stream.of("Java", "SQL")
    .collect(Collectors.toMap(
        Function.identity(),
        String::length
    ));
// Lookup: lengths.get("Java") == 4; lengths.get("SQL") == 3.
~~~

This is an **illustrative snippet**, requiring imports for `java.util.Map`, `java.util.function.Function`, `java.util.stream.Collectors`, and `java.util.stream.Stream` if used separately. Do not infer map iteration order from the two-argument `toMap` form: the concrete map type and iteration order **are not guaranteed by the API**.

## 2. Duplicate Key Errors: Causes and Recognition

Example:

~~~java
List<String> names = Arrays.asList("An", "Bình", "An");

Map<String, Integer> lengths = names.stream()
    .collect(Collectors.toMap(
        Function.identity(),
        String::length
    )); // IllegalStateException because key "An" appears twice.
~~~

Two keys can collide because:

1. **The data genuinely has records with the same ID**, such as two order lines with the same `productId`.
2. **The key-mapping function loses information**, e.g., `String::length` maps multiple distinct names to the same length.
3. **Key normalization**, e.g., `trim().toLowerCase(Locale.ROOT)` turns `" Java "` and `"java"` into the same key `"java"`.
4. **The map's comparison rules**, e.g., `TreeMap` with `String.CASE_INSENSITIVE_ORDER` treats `"a"` and `"A"` as equivalent keys.

In hash-based maps like `HashMap`, two valid keys are treated as the same when `equals` determines they are equal; `hashCode` must be consistent with `equals`. **A mere hash collision does not make two distinct keys equal**: if they share a hash code while `equals` returns `false`, the map still keeps both.

In `TreeMap`, ordering and key equivalence rely on the comparator (`compare(a,b) == 0`), which can differ from `equals` if the comparator is inconsistent with `equals`. Choose a key mechanism matching your business rules rather than relying on implementation details.

Note: do not inspect the **error message text** of `IllegalStateException` in program logic, because wording can vary across JDK versions. Check the exception type and fix the duplicate-key policy.

## 3. Three `Collectors.toMap` Overloads You Need to Know

### 3.1. Two Arguments: Requiring Unique Keys

~~~java
Collectors.toMap(keyMapper, valueMapper)
~~~

Use when keys **must be unique** and encountering a duplicate indicates invalid data. `IllegalStateException` helps catch assumption violations early rather than silently dropping a data row.

Suitable cases: converting a user list guaranteed to have unique `userId` into `Map<Id, User>`; building an index from validated codes; loading configuration entries with non-duplicate keys into a map.

If data can legitimately contain duplicates by design, choose one of the policies in the next sections.

### 3.2. Three Arguments: Defining How Values Merge

~~~java
Collectors.toMap(keyMapper, valueMapper, mergeFunction)
~~~

`mergeFunction` has type `BinaryOperator<V>`, accepting **two values `V` sharing the same key**, without directly receiving the key `K`. For instance, summing quantities of lines sharing a product code:

~~~java
Map<String, Integer> quantityBySku = orderLines.stream()
    .collect(Collectors.toMap(
        OrderLine::getSku,
        OrderLine::getQuantity,
        Integer::sum
    ));
~~~

If `SKU1` has quantities `2` and `3`, the map stores `SKU1 → 5`. That is **business aggregation**, not "dropping duplicate rows."

Common policies:

~~~java
(first, later) -> first   // keep existing value in encounter order on a sequential stream
(first, later) -> later   // take newly seen value on a sequential stream
Integer::sum             // sum quantities
Integer::max             // keep larger number
~~~

Choose `first` or `later` only when business logic genuinely allows discarding data. If "latest" means greatest update timestamp, use a time-based comparator (e.g., `BinaryOperator.maxBy(...)` with explicit criteria); **do not equate "arrived later in stream" with "updated more recently"**.

The merge function should be side-effect-free, not mutate the source, and be *associative* so results do not depend on how sub-parts are merged in a parallel stream. With `(a,b)->a` or `(a,b)->b`, "first/last" semantics are only well-defined when the source has a deterministic encounter order; do not assume order from an unordered source like `HashSet`.

### 3.3. Four Arguments: Specifying the Target Map Type

~~~java
Collectors.toMap(keyMapper, valueMapper, mergeFunction, mapFactory)
~~~

`mapFactory` supplies the concrete map type:

~~~java
Map<String, Integer> totals = orderLines.stream()
    .collect(Collectors.toMap(
        OrderLine::getSku,
        OrderLine::getQuantity,
        Integer::sum,
        LinkedHashMap::new
    ));
~~~

`LinkedHashMap` preserves **key insertion order** by default. If the source is a `List` and the sequential stream is ordered, the key iteration order in the result matches first-seen key order. Merging a value for an existing key does not turn that key into a new entry in an insertion-order `LinkedHashMap`.

To sort keys by natural order, pass `TreeMap::new` if keys are comparable; or use supplier `() -> new TreeMap<>(comparator)` when a custom comparator is needed. With `TreeMap`, remember the comparator also decides when two keys are considered equivalent.

The three- and four-argument forms still require an appropriate merge policy; `mapFactory` **does not resolve duplicate keys on its own**.

## 4. Choosing the Right Duplicate-Key Policy

| Business Requirement | Usage | Result |
| --- | --- | --- |
| Code must be unique | `toMap(keyMapper, valueMapper)` | Detects duplicate keys via exception. |
| Multiple rows with same code need **quantity summed** | `toMap(key, quantity, Integer::sum)` | One key, total quantity. |
| Keep only the first record in input order | `toMap(key, value, (a,b)->a)` | One key, first value. |
| Keep only the last record in input order | `toMap(key, value, (a,b)->b)` | One key, last value. |
| Need to keep **all records** sharing a key | `groupingBy(key)` / `mapping(...)` | One key, list of values. |
| Need to iterate keys in appearance order | `toMap(..., LinkedHashMap::new)` | Map preserving key insertion order. |
| Need to iterate keys in sorted order | `toMap(..., TreeMap::new)` | Map with ordered keys, by comparator/natural order. |

**Do not use a "keep first" merge just to silence the error** if duplicate records represent data that must be stored, investigated, or flagged. That risks silent data loss.

### When You Need to Keep All Values: `groupingBy`

~~~java
Map<String, List<OrderLine>> linesBySku = orderLines.stream()
    .collect(Collectors.groupingBy(OrderLine::getSku));
~~~

Each key `sku` maps to all lines with that code. If you only need the list of quantities:

~~~java
Map<String, List<Integer>> quantitiesBySku = orderLines.stream()
    .collect(Collectors.groupingBy(
        OrderLine::getSku,
        Collectors.mapping(
            OrderLine::getQuantity,
            Collectors.toList()
        )
    ));
~~~

Core distinction: `toMap` produces **one value `V` per key**; `groupingBy` can produce **a group of elements/values per key**. When you want a sum per group, both `groupingBy(..., summingInt(...))` and `toMap(..., Integer::sum)` can work; choose whichever expresses intent most clearly.

## 5. Complete Example: Detecting Duplicates, Merging, Keeping Rows, Grouping

Save the following code as **`ToMapDuplicateKeyDemo.java`**. Uses the Java 8 Stream API, compiles and runs on JDK 17+.

~~~java
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ToMapDuplicateKeyDemo {

    static final class OrderLine {
        private final String sku;
        private final String product;
        private final int quantity;

        OrderLine(String sku, String product, int quantity) {
            this.sku = sku;
            this.product = product;
            this.quantity = quantity;
        }

        String getSku() {
            return sku;
        }

        String getProduct() {
            return product;
        }

        int getQuantity() {
            return quantity;
        }
    }

    public static void main(String[] args) {
        List<OrderLine> lines = Arrays.asList(
                new OrderLine("SKU1", "Bút", 2),
                new OrderLine("SKU2", "Vở", 1),
                new OrderLine("SKU1", "Bút xanh", 3)
        );

        try {
            lines.stream().collect(Collectors.toMap(
                    OrderLine::getSku,
                    OrderLine::getQuantity
            ));
            System.out.println("unexpected success");
        } catch (IllegalStateException ex) {
            // Do not depend on JDK-specific exception messages.
            System.out.println("duplicate = IllegalStateException");
        }

        Map<String, Integer> totals = lines.stream()
                .collect(Collectors.toMap(
                        OrderLine::getSku,
                        OrderLine::getQuantity,
                        Integer::sum,
                        LinkedHashMap::new
                ));

        Map<String, String> firstProducts = lines.stream()
                .collect(Collectors.toMap(
                        OrderLine::getSku,
                        OrderLine::getProduct,
                        (first, later) -> first,
                        LinkedHashMap::new
                ));

        Map<String, String> lastProducts = lines.stream()
                .collect(Collectors.toMap(
                        OrderLine::getSku,
                        OrderLine::getProduct,
                        (first, later) -> later,
                        LinkedHashMap::new
                ));

        Map<String, List<String>> allProducts = lines.stream()
                .collect(Collectors.groupingBy(
                        OrderLine::getSku,
                        LinkedHashMap::new,
                        Collectors.mapping(
                                OrderLine::getProduct,
                                Collectors.toList()
                        )
                ));

        List<String> rawTags = Arrays.asList(" Java ", "java", "SQL");
        Map<String, Integer> normalizedLengths = rawTags.stream()
                .collect(Collectors.toMap(
                        tag -> tag.trim().toLowerCase(Locale.ROOT),
                        tag -> tag.trim().length(),
                        Integer::sum,
                        LinkedHashMap::new
                ));

        Map<String, Integer> unique = Stream.of("a", "bb")
                .collect(Collectors.toMap(
                        Function.identity(),
                        String::length
                ));

        System.out.println("totals = " + totals);
        System.out.println("firstProducts = " + firstProducts);
        System.out.println("lastProducts = " + lastProducts);
        System.out.println("allProducts = " + allProducts);
        System.out.println("normalizedLengths = " + normalizedLengths);
        System.out.println("unique[a] = " + unique.get("a"));
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac -encoding UTF-8 ToMapDuplicateKeyDemo.java
java ToMapDuplicateKeyDemo
~~~

**Exact output:**

~~~text
duplicate = IllegalStateException
totals = {SKU1=5, SKU2=1}
firstProducts = {SKU1=Bút, SKU2=Vở}
lastProducts = {SKU1=Bút xanh, SKU2=Vở}
allProducts = {SKU1=[Bút, Bút xanh], SKU2=[Vở]}
normalizedLengths = {java=8, sql=3}
unique[a] = 1
~~~

Analysis:

1. **No merge passed**: `SKU1` appears twice so `toMap` throws `IllegalStateException`. The example only prints the error type, avoiding dependence on JDK message wording.
2. **Aggregation**: `Integer::sum` turns quantities `2` and `3` into `5`.
3. **Keep first / keep last**: `firstProducts` has `"Bút"`, `lastProducts` has `"Bút xanh"`. Both **discard one value**; only suitable if business rules permit.
4. **Keep all**: `groupingBy` combined with `mapping` produces the list of two product names for `SKU1`.
5. **Normalized keys**: `" Java "` and `"java"` both become `"java"`; `4 + 4 = 8`. `Locale.ROOT` ensures case conversion does not depend on the machine's default locale.
6. **Not relying on default map order**: `unique.get("a")` looks up by key, independent of which map class the collector returns.
7. **Deterministic print order**: all maps printed in full use `LinkedHashMap::new` and are built from a sequential stream with the encounter order of a `List`.

## 6. Why Are Duplicate Keys Not Always a Data Error?

Distinguish between **entity keys** and **aggregation keys**:

- If `userId` must be unique in a user list, duplicate `userId` records may be an error to catch. The two-argument `toMap` form is a reasonable choice.
- If the same `sku` appears on multiple order lines, duplicate keys are **normal**. Merging by summing quantities or grouping the lines is the right approach.
- If using a person's name as the key, two people with the same name are not the same person. Switch to a proper identifier (e.g., user ID) rather than picking one arbitrarily.
- If email/username is normalized before keying, verify normalization rules against system policy; do not assume all differences in casing, whitespace, or Unicode represent the same identifier.

In real applications, **choosing the right key** is often more important than choosing an overload. Fixing an error by changing `keyMapper` to fit the domain can be better than adding a merge function to hide a bug.

## 7. Edge Cases Requiring Careful Handling

### 7.1. `null` Values

Standard `toMap` **is not a reliable way to collect `null` values**: in current JDKs, a `valueMapper` returning `null` can throw `NullPointerException`. Do not implicitly turn `null` into `Map` entries.

~~~java
// Illustrates risk only, do not use for potentially null data:
Map<String, String> map = items.stream()
    .collect(Collectors.toMap(Item::getId, Item::getOptionalLabel));
~~~

The snippet above is **not standalone**: `Item` and `items` are definitions from a separate program. If `getOptionalLabel()` can return `null`, make a business decision: filter out those records; convert to a meaningful default value; or design a result type representing absence, such as `Optional` in the value mapper when appropriate.

For **`null` keys**, acceptance depends on the map type and implementation; do not write logic relying on an overload happening to accept null. Validate/normalize keys; with `groupingBy`, `null` keys are also commonly rejected. `Collectors.toUnmodifiableMap` (Java 10+) **forbids both null keys and null values**; it also throws on duplicate keys if no merge is supplied.

### 7.2. `mergeFunction` Returning `null`

In collectors with a merge function, merging relies on behavior equivalent to `Map.merge`: returning `null` from the remapping function can **remove an existing mapping**. That is not a way to represent "store null for duplicate keys." Avoid returning `null` unless deletion is intentionally designed and tested.

### 7.3. Return Map Type and Order

The `toMap(key, value)` and `toMap(key, value, merge)` forms do not promise to return a `HashMap` or preserve encounter order. Use `mapFactory` when the output contract requires `LinkedHashMap`, `TreeMap`, or a specific map type. Remember that map order and stream order are two separate concerns.

### 7.4. `parallelStream()` and Merging

`toMap` is a **non-concurrent** collector; when run in parallel, partial maps may need to be merged by the combiner, incurring overhead. Do not switch to `parallelStream` merely for large counts without measuring. If you genuinely need a concurrent collector and do not need encounter order, consider `Collectors.toConcurrentMap` with an appropriate merge policy, while accepting `ConcurrentMap` semantics and testing thoroughly.

A `mergeFunction` that depends on external state, thread order, or mutable objects can produce unstable results. In particular, the notion of "latest record" must be defined by a **data attribute**, such as `updatedAt`, not by which thread happens to run last.

### 7.5. Cost and Integer Overflow

`toMap` generally accumulates one element at a time; with a hash map and good hashing, insertion/lookup is expected near `O(1)` per element, depending on hash quality, key count, and merge cost. Near-`O(n)` time is a typical estimate, not an absolute guarantee. `TreeMap` typically costs `O(log k)` per operation across `k` keys.

When summing quantities, `Integer::sum` can overflow `int`. For large totals, choose `long`, `BigInteger`, or overflow checks suited to the data domain. Syntactically valid duplicate merging does not automatically guarantee business correctness.

## 8. Checklist Before Using `toMap`

1. **Choose the key**: does `keyMapper` uniquely identify the intended entity, or deliberately group multiple rows together?
2. **Define duplicate handling**: fail with an error, sum/combine values, pick by priority rule, or keep all?
3. **Choose the collector**: `toMap` for one value per key; `groupingBy` when grouping multiple values.
4. **Check normalized keys**: `trim`/`lowercase`/rounding/field-concatenation can introduce new collisions.
5. **Check `null`**: clearly decide how records missing keys or values should be handled.
6. **Check ordering**: if key insertion order is needed, use an ordered source and `LinkedHashMap::new`; if key-sorted order is needed, use `TreeMap` with an appropriate comparator.
7. **Check merge**: stateless, associative when parallelism may be used, and free of unintended data loss.
8. **Test edge cases**: empty stream, duplicate keys with equal/different values, differing casing, null keys, null values, numeric overflow, and unordered sources.
9. **Do not assert on exception text**: rely only on exception type or explicit business validation.

**Core takeaway:** two-argument `Collectors.toMap` **rejects duplicate keys** with `IllegalStateException`. Having duplicate keys is not automatically a bug: the right fix is an explicit business policy — **fail fast, merge with the right operation, select a record by rule, or use `groupingBy` to retain all data**.

## Standard References

- [Oracle Java API — `Collectors`: three `toMap` overloads, `groupingBy`, and `toConcurrentMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java API — `Map.merge`, null rules, and merging](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html)
- [Oracle Java API — `LinkedHashMap` and key insertion order](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html)
