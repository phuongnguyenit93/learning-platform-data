# toMap: Handling Duplicate Keys and Choosing the Storage Structure

In Java's **Stream API**, `Collectors.toMap` turns a stream of elements into a **key → value** lookup structure. This transformation is very convenient when indexing products by code, mapping users by ID, or summing quantities by category. However, it carries two critical design decisions: **what to do when multiple elements produce the same key** and **which `Map` implementation to use to store the result**.

Those two decisions affect more than syntax. Without handling duplicate keys, `toMap` can throw `IllegalStateException`. Picking a "keep last record" policy without justification can silently discard important data. Assuming `HashMap` and relying on printed order can make the application behave unpredictably. And if a merge function depends on external state, switching to a parallel stream can produce unstable results.

In the **Collector** chapter of the **FUNCTIONAL_PROGRAMMING** module, we learn to treat `toMap` as a **contracted data fold/collection**: key-mapping rules, value-merging rules, storage structure, and side-effect boundaries must all be explicit. Examples use Java 8 as the baseline; newer APIs have their versions noted.

## Learning Objectives

After this lesson, you can:

1. Distinguish the overloads of `Collectors.toMap` and know precisely when duplicate keys cause failures.
2. Design policies to **reject**, **keep first**, **keep last**, **sum/combine**, or **retain all values** for duplicate keys.
3. Understand the difference between **duplicate keys by `equals`/`hashCode`**, duplicate keys created by normalization, and equivalent keys by `Comparator`.
4. Choose `HashMap`, `LinkedHashMap`, `TreeMap`, `ConcurrentHashMap`, or an unmodifiable Map according to requirements.
5. Evaluate `mergeFunction` with respect to associativity, purity, stream ordering, and parallel behavior.
6. Distinguish `toMap`, `groupingBy`, `toConcurrentMap`, and `toUnmodifiableMap`.
7. Control `null`, mutable keys/values, memory costs, and test edge cases.

## 1. Problem: Turning a Product List into a Lookup Table

Suppose each product has a `sku`, a name, and a stock count. We represent it with a read-only API-level data class, Java 8 compatible:

```java
import java.util.Objects;

final class Product {
    private final String sku;
    private final String name;
    private final int stock;

    Product(String sku, String name, int stock) {
        this.sku = Objects.requireNonNull(sku, "sku");
        this.name = Objects.requireNonNull(name, "name");
        if (stock < 0) {
            throw new IllegalArgumentException("Stock cannot be negative");
        }
        this.stock = stock;
    }

    String getSku()   { return sku; }
    String getName()  { return name; }
    int getStock()    { return stock; }
}
```

With distinct SKUs:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Product> products = Arrays.asList(
        new Product("SKU-A", "Bút", 12),
        new Product("SKU-B", "Sổ", 8)
);

Map<String, Product> bySku = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity()
        ));

System.out.println(bySku.get("SKU-A").getName()); // Bút
```

The parts here:

- `Product::getSku` is the **key mapper**: `Product → String`.
- `Function.identity()` is the **value mapper**: keeps the `Product` itself as the value.
- `toMap` builds `Map<String,Product>` and inserts each element under its corresponding key.

When the input has **two products with the same `sku`**, choosing which record to keep is no longer a technical detail; it is a **business decision**.

## 2. Overloads of `Collectors.toMap`

In Java 8 and later, the three common forms are:

```java
// 1. Only keyMapper and valueMapper:
toMap(keyMapper, valueMapper)

// 2. Specify how to merge on duplicate keys:
toMap(keyMapper, valueMapper, mergeFunction)

// 3. Specify both merge logic and Map factory:
toMap(keyMapper, valueMapper, mergeFunction, mapFactory)
```

Conceptual signatures:

```java
static <T, K, U> Collector<T, ?, Map<K, U>> toMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper
);

static <T, K, U> Collector<T, ?, Map<K, U>> toMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction
);

static <T, K, U, M extends Map<K, U>>
Collector<T, ?, M> toMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction,
        Supplier<M> mapFactory
);
```

These are **signatures illustrating types**, not code to drop directly into a Java class without `Collectors.` and necessary imports.

| Form | Duplicate keys | Choose Map type? | Result |
|---|---|---|---|
| Two parameters | Throws `IllegalStateException` | No | `Map<K,U>` |
| Three parameters | Calls `mergeFunction` | No | `Map<K,U>` |
| Four parameters | Calls `mergeFunction` | **Yes** | `M extends Map<K,U>` |

**Important:** the first two overloads do not promise a specific `Map` class, iteration order, synchronization, or mutability of the result. Do not build business logic around the fact that a current JDK version happens to use `HashMap` as observed.

## 3. Duplicate Keys: The Default Behavior of `toMap` Is to Fail

Consider the data:

```java
List<Product> duplicated = Arrays.asList(
        new Product("SKU-A", "Bút xanh", 10),
        new Product("SKU-A", "Bút đỏ", 5)
);
```

If using the two-argument form:

```java
Map<String, Product> invalid = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity()
        ));

// Throws IllegalStateException because two elements produce key "SKU-A".
```

Why does it throw by default? Without an explicit policy, Java **does not know** which product to retain. Automatic overwriting could cause the system to **lose data silently**. Throwing an error is appropriate if the contract states every key **must be unique**.

Do not write tests that depend on the exact **exception message text**: message wording has changed across JDK releases and must not be treated as a stable business protocol. Test the exception type or convert it into a typed domain error at the appropriate boundary.

### 3.1. How Is "Duplicate Key" Determined?

With standard hash structures, two keys are considered the same key under the `equals` and `hashCode` contract. Two distinct String objects with the same content are still one key:

```java
String first = new String("SKU-A");
String second = new String("SKU-A");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

You cannot rely on `==` between two key objects to decide duplication. Furthermore, when using another `Map` type such as `TreeMap` with a comparator, **key equivalence can be governed by the comparator**, analyzed in a later section.

### 3.2. Duplicate Keys Can Also Arise After Normalization

```java
import java.util.Locale;

List<Product> raw = Arrays.asList(
        new Product(" sku-a ", "Bút", 10),
        new Product("SKU-A", "Sổ", 5)
);

Map<String, Product> byNormalizedSku = raw.stream()
        .collect(Collectors.toMap(
                product -> product.getSku()
                        .trim()
                        .toUpperCase(Locale.ROOT),
                Function.identity()
        ));

// Both keys become "SKU-A" => IllegalStateException.
```

Normalization makes sense when the domain defines codes as case- or whitespace-insensitive. However, **normalization can collapse two distinct records into one logical key**, so the conflict policy must be decided with awareness of what normalization does.

## 4. Policy 1 — Reject Duplicate Keys

If `sku` is guaranteed unique by the data contract, keep the two-argument form to catch invalid sources:

```java
static Map<String, Product> indexUniqueProducts(
        List<Product> source
) {
    return source.stream().collect(Collectors.toMap(
            Product::getSku,
            Function.identity()
    ));
}
```

When a duplicate key is encountered, collection **fails**, returning no partial Map to the caller. From there, the data ingestion layer can decide to report an error, request data fixes, or log an incident.

### 4.1. Do Not Silently Turn Data Errors into "Keep Last Record"

Consider a transaction ledger where each ID must be unique: keeping the later record can wipe out vital information from the earlier one. If duplication violates integrity, **rejecting** is usually better than "guessing" intent.

### 4.2. If the Error Message Needs the Exact Duplicate Key

The `mergeFunction` of `toMap` receives **two values `U`**, not the key `K`. Therefore, do not assume you can access the key generally from its signature:

```java
// mergeFunction only sees firstValue, secondValue:
// (firstValue, secondValue) -> ...
```

If you want an error citing the specific key, you can:

- Check/normalize data via a validation step returning structured errors before building the Map.
- Use `groupingBy` to detect groups with more than one element when data and memory allow.
- Use a controlled iteration and `putIfAbsent` to report the specific key (see section 13).

Do not try to shoehorn application-wide reflection or state into a `mergeFunction` just to format a nicer error message.

## 5. Policy 2 — Keep the First Value

When the business rule says "the earlier record takes priority", supply a merge function:

```java
Map<String, Product> keepFirst = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first
        ));

System.out.println(keepFirst.get("SKU-A").getName());
// Bút xanh
```

The function `(first, ignored) -> first` means **once a key already has a value, keep the value that appeared earlier in merge order**. For a `List` source and an ordered Stream, this expresses priority by encounter order.

**Distinguish "first in the list" from "first in business time".** If input data has no fixed order or comes from a `Set` lacking encounter order guarantees, "first" can be unstable. If priority depends on creation timestamp, compare an **explicitly contracted timestamp field**, rather than inferring from arbitrary stream position.

### 5.1. Keep-First Is Associative but Not Commutative

For `chooseFirst(a,b) = a`:

\[
\operatorname{chooseFirst}(
  \operatorname{chooseFirst}(a,b),c)=a
\]

and:

\[
\operatorname{chooseFirst}(
  a,\operatorname{chooseFirst}(b,c))=a.
\]

Both groupings yield the same result, so this merge operation is **associative**. Yet swapping `a` and `b` changes the chosen value, so it is **not commutative**. Therefore, the contract on **encounter order** still matters.

## 6. Policy 3 — Keep the Last Value

If the rule says "the later record overwrites the earlier one", you can use:

```java
Map<String, Product> keepLast = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (ignored, last) -> last
        ));

System.out.println(keepLast.get("SKU-A").getName());
// Bút đỏ
```

Keep-last is also **associative**, yet **not commutative**. Like keep-first, it is only deterministic when data ordering is guaranteed by an appropriate contract.

### 6.1. "Latest" Does Not Necessarily Mean "Last in Stream"

If records should be selected by `updatedAt`, stream element order may not reflect update timestamps:

```java
// Conceptual example when Product has getter getUpdatedAt():
// (a, b) -> a.getUpdatedAt().isAfter(b.getUpdatedAt()) ? a : b
```

The snippet above is only conceptual, incomplete for **equal timestamps**. If the merge rule is "pick the latest", you need a **stable** tie-breaking rule so any grouping or execution order never yields surprising results. You can compare pairs `(updatedAt, uniqueId)` under a total order and select the maximum under that order.

**Note:** without a fully deterministic ordering, a parallel stream will not turn an ambiguous policy into a correct one. Define what "latest" means first.

## 7. Policy 4 — Combine Values via a Business Operation

Many duplicate-key scenarios are **not errors**. If two rows with the same SKU represent stock quantities across two warehouses, we may want to **sum the quantities**:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Integer> stockBySku = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Product::getStock,
                Integer::sum
        ));

System.out.println(stockBySku.get("SKU-A")); // 15
```

`Product::getStock` is the value mapper `Product → Integer`; `Integer::sum` merges two stock quantities sharing a key. A `Map<String,Integer>` result fits far better than a Map holding just one `Product` when the domain truly wants total stock.

### 7.1. Associativity of Merging

For each key, multiple values may be merged under different parenthesizations, especially in parallel execution. We need an associative merge operation:

\[
\operatorname{merge}(\operatorname{merge}(a,b),c)
=\operatorname{merge}(a,\operatorname{merge}(b,c)).
\]

Java integer addition is associative under machine modular arithmetic; however, **`int` overflow can corrupt business stock totals**. If totals can grow large, consider `Long::sum` with `long` values, `Math.addExact` with an error policy, or `BigInteger` when arbitrary precision is genuinely required.

Example using `BigInteger`:

```java
import java.math.BigInteger;

Map<String, BigInteger> stockExact = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                p -> BigInteger.valueOf(p.getStock()),
                BigInteger::add
        ));
```

`BigInteger` is an immutable value type, so the merge returns a new value rather than mutating a shared accumulation object.

### 7.2. Merging Multi-Field Information

If multiple records aggregate into a report with total stock and row count, create an explicit composite value type:

```java
final class StockStats {
    final long totalStock;
    final long rowCount;

    StockStats(long totalStock, long rowCount) {
        this.totalStock = totalStock;
        this.rowCount = rowCount;
    }

    static StockStats from(Product product) {
        return new StockStats(product.getStock(), 1L);
    }

    static StockStats combine(StockStats a, StockStats b) {
        return new StockStats(
                a.totalStock + b.totalStock,
                a.rowCount + b.rowCount
        );
    }
}

Map<String, StockStats> statsBySku = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                StockStats::from,
                StockStats::combine
        ));
```

When both fields are summed independently, the merge is the product of two associative additions within a numeric range that does not break business contracts. Constructing a **new statistics value** avoids mutating a shared accumulator object.

### 7.3. Do Not Use a Law-Breaking Merge Operation

```java
Map<String, Integer> wrong = duplicated.parallelStream()
        .collect(Collectors.toMap(
                Product::getSku,
                Product::getStock,
                (a, b) -> a - b // Not associative.
        ));
```

Subtraction is not associative:

\[
(10-5)-2=3,\qquad 10-(5-2)=7.
\]

If grouping order changes, the result changes. Do not rely on one sequential run producing a "reasonable" number to conclude a collector works in parallel.

## 8. Policy 5 — Keep All Values Instead of Forcing One Choice

If a `sku` legitimately has multiple valid records and callers need **all records**, `toMap` is not always the answer.

Use `groupingBy`:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, List<Product>> productsBySku = duplicated.stream()
        .collect(Collectors.groupingBy(Product::getSku));

System.out.println(productsBySku.get("SKU-A").size()); // 2
```

`groupingBy` creates **a list for each key**. Here there is no conflict to resolve by picking a single value; the result faithfully models the **one key → many products** relationship.

### 8.1. Choosing an Ordered Map for `groupingBy`

```java
import java.util.LinkedHashMap;

Map<String, List<Product>> groupedInKeyOrder =
        duplicated.stream().collect(Collectors.groupingBy(
                Product::getSku,
                LinkedHashMap::new,
                Collectors.toList()
        ));
```

`LinkedHashMap` preserves iteration order by key insertion order in the sequential example. Note that `Collectors.toList()` **does not guarantee returning an unmodifiable list**; if an immutable snapshot is needed, copy at the return boundary.

### 8.2. When Does `toMap` Differ from `groupingBy`?

| Business intent | Usually suitable API |
|---|---|
| Each key **must be unique** | `toMap(key,value)`: duplicates fail |
| Each key takes **one record by policy** | `toMap(key,value,merge)` |
| Each key has **one aggregated value** | `toMap(key,value,combine)` or `groupingBy` with downstream |
| Each key has **multiple records to retain** | `groupingBy(key)` |
| Only need element count per group | `groupingBy(key, counting())` |

Example counting records per key:

```java
Map<String, Long> countBySku = duplicated.stream()
        .collect(Collectors.groupingBy(
                Product::getSku,
                Collectors.counting()
        ));

System.out.println(countBySku.get("SKU-A")); // 2
```

Choose the model **according to the data that must be stored**, not merely whichever method is shorter.

## 9. Choosing the Storage Structure with the Four-Argument Overload

When a specific Map implementation is required, use:

```java
Collectors.toMap(
        keyMapper,
        valueMapper,
        mergeFunction,
        mapFactory
)
```

`mapFactory` is a `Supplier<M>` responsible for creating **a fresh Map for accumulation**. In parallel processing, the collector may invoke the supplier multiple times to build intermediate containers. Therefore the supplier must never return **a shared mutable Map** across calls.

### 9.1. `HashMap`: Key Lookup, No Ordering Promise

```java
import java.util.HashMap;

Map<String, Product> hashed = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first,
                HashMap::new
        ));
```

`HashMap` usually fits when fast key lookup is needed without caring about iteration order. Under good hashing, lookup/insertion is roughly `O(1)` on average; actual cost depends on entry count, collisions, and resizing.

**Do not depend on the print order of a `HashMap`**, even if a small dataset seems to appear in the same order on your current machine.

### 9.2. `LinkedHashMap`: Preserving Key Insertion Order

```java
import java.util.LinkedHashMap;

Map<String, Product> ordered = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first,
                LinkedHashMap::new
        ));

System.out.println(ordered.keySet()); // [SKU-A, SKU-B]
```

`LinkedHashMap` in its default configuration iterates in **key insertion order**. With a `List` source and a sequential Stream, this fits when a report must preserve the order of **keys as first encountered**.

In an insertion-order `LinkedHashMap`, replacing the value of an existing key **does not move that key to the end**. Thus `(old,new) -> new` keeps the later record's value while keeping the key's position tied to its first insertion.

If the contract depends on ordering and uses `parallelStream`, check the collector, encounter order, and merge rules carefully; sequential execution is usually easier to reason about and test when order is central to the requirement.

### 9.3. `TreeMap`: Sorted Keys

```java
import java.util.TreeMap;

Map<String, Product> sorted = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first,
                TreeMap::new
        ));

System.out.println(sorted.keySet()); // [SKU-A, SKU-B]
```

`TreeMap` iterates in sorted key order: by natural order or a specified `Comparator`. Core operations typically have around `O(log k)` complexity for `k` keys, trading that for explicit sorted iteration order.

If reverse order is needed:

```java
Map<String, Product> reverseSorted = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (a, b) -> a,
                () -> new TreeMap<String, Product>(
                        java.util.Comparator.reverseOrder()
                )
        ));
```

Do not pick `TreeMap` just because it looks "more sophisticated". If the system mainly looks up by key and does not need sorted output, `HashMap` or `LinkedHashMap` can be simpler and faster.

### 9.4. Comparing Storage Choices

| Map type | Iteration order | Typical lookup/insert | Best fit |
|---|---|---|---|
| `HashMap` | Not guaranteed | Average near `O(1)` | Indexing, lookup, order-agnostic |
| `LinkedHashMap` | Insertion order, by default config | Average near `O(1)` | Exporting reports in key-encounter order |
| `TreeMap` | Sorted by comparator/natural order | Roughly `O(log k)` | Range queries on keys, sorted output |
| `ConcurrentHashMap` | No global iteration order | Designed for concurrent access | Maps needing concurrent access/updates |

These estimates reflect typical models, not latency guarantees for every key, environment, or contention scenario.

## 10. Subtlety: `TreeMap` Identifies Keys by `Comparator`

In `HashMap`, two logical keys are compared via `equals` and `hashCode`. `TreeMap`, by contrast, uses `compare(a,b) == 0` to decide whether two keys occupy the same position in the tree.

For example, a case-insensitive comparator:

```java
import java.util.TreeMap;

List<Product> mixedCase = Arrays.asList(
        new Product("sku-a", "Bút", 10),
        new Product("SKU-A", "Sổ", 5)
);

Map<String, Product> caseInsensitive = mixedCase.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first,
                () -> new TreeMap<String, Product>(
                        String.CASE_INSENSITIVE_ORDER
                )
        ));

System.out.println(caseInsensitive.size()); // 1
```

The two strings `"sku-a"` and `"SKU-A"` **are not equal under `String.equals`**, yet the comparator returns `0`. `TreeMap` considers them the same key for storage, so `mergeFunction` is applied.

### 10.1. Consistency with `equals` Contract

A comparator used in a sorted map should be **consistent with `equals`** if the structure is expected to follow the ordinary understanding of the `Map` contract. A `TreeMap` with an inconsistent comparator still functions per the comparator, yet its notion of "duplicate keys" will **differ** from collections using `equals`.

If the business wants case-insensitive codes, choose one of two approaches:

1. **Normalize keys in the key mapper**, such as `trim().toUpperCase(Locale.ROOT)`, then use `HashMap` or `LinkedHashMap`.
2. **Use an appropriate comparator** in `TreeMap` and publish the key-equivalence rule explicitly.

Do not mix incompatible equality policies across layers, as the same data could be treated as unique in one layer and duplicate in another.

### 10.2. Mutable Keys Are Risky Even If the Map Is Not Modified

If a key object has fields used in `equals`/`hashCode` or `compareTo` that are mutated after insertion into the Map, lookups can fail or lose the key. Prefer **immutable key types** like `String`, `UUID`, enums, or a value object designed to be immutable with proper comparison methods.

## 11. `null` Keys and Values: Must Have an Explicit Policy

`toMap` is not a safe place to "just return `null` and figure it out later". Many implementations and overloads use mechanisms that reject `null` values, and `mapFactory` may pick a Map type that also rejects `null` keys.

### 11.1. Value Mapper Returning `null`

```java
// Do not use:
// Collectors.toMap(
//     Product::getSku,
//     product -> null
// )
```

For `Collectors.toMap` in standard JDKs, a value mapper returning `null` can throw `NullPointerException`. Design data so **values have explicit meaning**; do not assume that because a particular `Map` permits null values, the collector accepts them too.

If values may be absent, common options include:

- **Filter** out missing elements if omitting them is a valid contract.
- Return a type representing **a missing value** such as `Optional<V>` at an appropriate boundary, with a rule never to use raw `null` as the map value.
- Separate invalid cases into a validation step returning structured errors before collection.

### 11.2. Key Mapper Returning `null`

`HashMap` can hold one null key, yet **not all Maps** allow it. `TreeMap` with natural comparator and `ConcurrentHashMap` are examples to watch; `toUnmodifiableMap` also rejects null.

The `Collectors.toMap` API does not guarantee every Map choice supports null keys. Thus, to keep code stable across `mapFactory` changes, it is best **not to produce null keys**:

```java
Map<String, Product> safe = products.stream()
        .filter(product -> product.getSku() != null)
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity()
        ));
```

In our `Product` example, the constructor already verifies `sku` is non-null, so this `filter` is redundant for that data; it merely illustrates the boundary check. With real data, dropping elements with null keys **may lose data**, so filter only if business rules permit; otherwise report an explicit error.

### 11.3. `mergeFunction` Returning `null` Has Special Semantics

In collectors that use `Map.merge` to resolve duplicate values, **returning `null` from the merge function can remove the existing entry**:

```java
// Do not use when intending to "store null":
// (previous, current) -> null
```

This is not a way to store a `key → null` entry. After the entry is removed, a subsequent element with the same key can recreate the entry. To represent "cancelled" or "non-existent value", choose a **value type with an explicit tag**, rather than exploiting `null` as an implicit control code.

## 12. Parallel Streams and the `mergeFunction` Contract

During parallel collection, data partitions may be collected into multiple intermediate Maps and then **combined**. Merge operations that depend on call count, thread order, or external state can yield erratic results.

### 12.1. Merge Function Should Be Pure

A good merge function:

```java
java.util.function.BinaryOperator<BigInteger> combineStock =
        BigInteger::add;
```

Given the same two values, it returns the same result, never mutates the source, and has no side effects. `BigInteger` addition is mathematically associative.

A risky merge function:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

java.util.function.BinaryOperator<Integer> unstable =
        (a, b) -> {
            counter.incrementAndGet(); // Side effect.
            return a + b;
        };
```

If you log, assign sequence numbers, write invoices, or send emails inside `mergeFunction`, the call count and schedule can depend on partitioning and data structure. **Do not use it as a side-effect hook expected to run exactly once.**

### 12.2. Associativity Is Required; Commutativity Not Always

With an **encounter-ordered** source, keep-first or keep-last can produce results according to element encounter order when the collector respects ordered Stream contracts. However, if business meaning must not vary with order, pick a **commutative** merge or build a clear comparison/tie-break rule.

| Merge function | Associative? | Commutative? | Meaning |
|---|---|---|---|
| `Integer::sum` | Yes in modular `int` | Yes | Add two quantities |
| `(a,b) -> a` | Yes | No | Keep earlier |
| `(a,b) -> b` | Yes | No | Keep later |
| `Integer::max` | Yes | Yes | Take larger number |
| `(a,b) -> a-b` | **No** | No | Law-breaking merge |
| String `String::concat` | Yes | No | Concatenate in order |

**Associativity** ensures changing grouping does not alter the value. **Commutativity** ensures swapping the two operands does not alter the value. When records have timestamps or priorities, select the maximum under a stable comparator instead of relying on "arrived last".

### 12.3. Do Not Share One Intermediate Map Across Workers

Mistake:

```java
Map<String, Integer> shared = new java.util.HashMap<>();

// Anti-pattern — DO NOT use:
// Collectors.toMap(
//     Product::getSku,
//     Product::getStock,
//     Integer::sum,
//     () -> shared
// )
```

The collector's `Supplier` can be called multiple times. Returning **the same HashMap** breaks independence between partial containers and can lead to races or merging data with itself.

Choose `HashMap::new`, `LinkedHashMap::new`, or `TreeMap::new` so each supplier call returns **a fresh instance**.

## 13. When You Must Report the Specific Duplicate Key: Validate at the Boundary

Sometimes the requirement is "if there is a duplicate code, report that exact code" rather than receiving a generic `IllegalStateException`. For sequential data needing explicit error control, you can write a dedicated loop:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

static Map<String, Product> indexOrFail(List<Product> products) {
    Map<String, Product> result = new LinkedHashMap<>();

    for (Product product : products) {
        String key = product.getSku();

        if (result.containsKey(key)) {
            throw new IllegalArgumentException(
                    "Duplicate product code: " + key
            );
        }

        result.put(key, product);
    }

    return result;
}
```

This is a **small imperative shell with a clear responsibility**, while normalization/validation can still be factored into pure functions. There is no need to force every operation into `toMap` if another approach expresses **a better error contract**.

The example above returns a mutable `LinkedHashMap`. If callers must not modify the result, in Java 10+ you can return:

```java
return Map.copyOf(result);
```

however `Map.copyOf` **does not guarantee preserving `LinkedHashMap` iteration order** and rejects `null`. If you need both insertion order and mutation protection on the result, use a private copy:

```java
return java.util.Collections.unmodifiableMap(
        new LinkedHashMap<>(result)
);
```

You must still consider **immutability of `Product` objects** and consistency requirements if the source can be concurrently modified.

### 13.1. Turning Errors into a Result Type at the Application Boundary

If key duplication is an **expected** data error, you can choose `Result<Map<K,V>, DuplicateKeyError>` or `Either` (custom or from a suitable library) to encode failure in the signature. This avoids relying on `try/catch` for normal business flow.

Conversely, if duplicate keys violate an internal "must never happen" invariant, throwing an exception to flag a programming error or corrupted data can be appropriate. Choose based on **the system's contract**, not personal syntax preference.

## 14. `toConcurrentMap` When a Concurrent Collector Is Needed

Java also provides the `Collectors.toConcurrentMap` family, designed to collect into a **`ConcurrentMap`**:

```java
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

ConcurrentMap<String, Integer> parallelStock =
        duplicated.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        Product::getSku,
                        Product::getStock,
                        Integer::sum
                ));

System.out.println(parallelStock.get("SKU-A")); // 15
```

Key differences:

- `toConcurrentMap` creates a **concurrent, unordered collector**. In parallel mode, workers can accumulate into a concurrent structure per the collector contract.
- When duplicate keys exist, a merge policy is still needed.
- With `ConcurrentHashMap` (the typical implementation), `null` is rejected for both keys and values.
- Returning `ConcurrentMap` does not make multi-step business operations (reading and updating multiple keys) atomic.
- **Unordered** means no guarantee of preferring "the earlier record" by encounter order when deciding keep-first/keep-last.

Therefore, with duplicate keys and a "keep first/keep last" policy, `toConcurrentMap` is usually **unsuitable** if users require source-order priority. **Order-insensitive** merges such as sum, min, or max are much better candidates.

### 14.1. Four-Argument Overload of `toConcurrentMap`

```java
ConcurrentMap<String, Integer> explicitConcurrent =
        duplicated.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        Product::getSku,
                        Product::getStock,
                        Integer::sum,
                        java.util.concurrent.ConcurrentHashMap::new
                ));
```

The supplier must return an appropriate `ConcurrentMap` type, not an ordinary `HashMap`.

**Do not use `toConcurrentMap` just because the Stream has `parallel()`.** `toMap` can still collect in parallel using intermediate Maps and merging them; when key count is small and merges are frequent, the two designs have different costs. Measure on real data rather than assuming the concurrent version is always faster.

## 15. `toUnmodifiableMap` and the Limits of "Immutability"

Since **Java 10**, `Collectors.toUnmodifiableMap` provides a result disallowing modification through the returned Map:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Product> readonly = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getSku,
                Function.identity()
        ));

// readonly.put("SKU-C", new Product("SKU-C", "Tẩy", 2));
// Throws UnsupportedOperationException.
```

Like two-argument `toMap`, duplicate keys throw `IllegalStateException`; an overload accepting `mergeFunction` exists if duplicates are allowed. `toUnmodifiableMap` also **rejects null keys and null values**.

### 15.1. Unmodifiable Map Differs from Deep Immutability

A Map that forbids `put` or `remove` can still hold mutable value objects. If a `Product` had setters, mutating that object via another reference would still be visible through the Map.

In our `Product` class at the start, fields are `final` with no setters, and field types are `String` and `int`. Thus that data is stable across the described API. For value types holding a `List` or mutable object, apply **defensive copying** to the appropriate depth.

### 15.2. Creating an Unmodifiable Snapshot in Java 8

`Collectors.toUnmodifiableMap` was not yet in Java 8. You can collect into an owned Map, then wrap a copy:

```java
Map<String, Product> mutable = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (a, b) -> a,
                LinkedHashMap::new
        ));

Map<String, Product> readonlySnapshot =
        java.util.Collections.unmodifiableMap(
                new LinkedHashMap<>(mutable)
        );
```

When `mutable` changes later, `readonlySnapshot`'s structure **does not change** thanks to its separate backing copy. By contrast, `Collections.unmodifiableMap(mutable)` creates only a **live view**, which reflects changes to `mutable`.

**Note:** `toUnmodifiableMap` has no `mapFactory` overload to choose `LinkedHashMap`, and promises no specific iteration order. If you want both "unmodifiable" and "insertion-order iteration", build the specific Map first and wrap a copy as shown above.

## 16. Performance, Memory, and Trade-Offs

With `n` elements and `k` distinct keys, `toMap` typically needs `O(k)` memory for entries (excluding the size of existing value objects). Yet merge and `mapFactory` choices significantly affect real work:

| Need | Typically suitable choice | Trade-off |
|---|---|---|
| Index by key, order-agnostic | `HashMap` | No guaranteed iteration order |
| Iterate in key-encounter order | `LinkedHashMap` | Extra overhead to track order |
| Always sort keys | `TreeMap` | Operations typically `O(log k)` |
| Need all records per key | `groupingBy` | Stores `O(n)` element references |
| Sum/count by key on parallel data | `toMap`/`toConcurrentMap` with valid merge | Split/merge overhead, contention, unordered |
| Unmodifiable result | `toUnmodifiableMap` or wrapped copy | Mind Java version, `null`, order, elements |

### 16.1. Do Not Measure Performance by Expression Brevity

Three-argument `toMap` is shorter than a loop, yet not automatically faster. `LinkedHashMap` uses extra memory for order links. `TreeMap` gives sorted keys directly, yet insertion has different complexity than a hash map. Parallel collectors can spend effort merging many intermediate Maps.

For small datasets or one-off operations, **readability and correctness** usually matter more than unmeasured micro-optimizations. For large streams, measure latency, allocations, and contention on representative data.

### 16.2. Do Not Treat `HashMap` as Proof of Stable Order

Seeing a Map come out in input order on one JDK version is not a guarantee. If UI, report exports, or snapshot tests depend on order, then:

- Choose `LinkedHashMap` for insertion order;
- Choose `TreeMap` for sorted key order;
- Or sort explicitly at the export step.

Do not weaken a test to "accept random order" if business rules require a deterministic order.

## 17. Testing the Contract of `toMap`

Test critical paths, not just happy-path data:

1. **No duplicate keys:** every entry is created properly.
2. **Duplicate keys present:** reject/first/last/merge policy works as specified.
3. **Key normalization:** do different input spellings collide as required?
4. **Ordering:** if insertion or sorted order is promised, does iteration match?
5. **Empty source:** result is an empty Map, never unexpectedly `null`.
6. **Null and bad data:** handled per contract without silently dropping data.
7. **Parallel:** merge operations obey laws; results are schedule-independent when required.
8. **Immutability:** if the Map is declared read-only, mutations are rejected and source changes do not leak structural state.

### 17.1. Testing Default Duplicate-Key Rejection

```java
boolean duplicateRejected = false;

try {
    duplicated.stream().collect(Collectors.toMap(
            Product::getSku,
            Function.identity()
    ));
} catch (IllegalStateException expected) {
    duplicateRejected = true;
}

if (!duplicateRejected) {
    throw new AssertionError("Duplicate key was not rejected");
}
```

### 17.2. Testing the Merge Policy

```java
Map<String, Integer> stock = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Product::getStock,
                Integer::sum
        ));

if (stock.size() != 1 || stock.get("SKU-A") != 15) {
    throw new AssertionError("Total by SKU is wrong");
}
```

Here `stock.get("SKU-A") != 15` compares after **unboxing** against an `int` literal; safe in this specific case because the key is known to exist. In production code where keys might be absent, handle missing values before unboxing to avoid `NullPointerException`.

### 17.3. Testing Explicit Order

```java
List<String> orderedKeys = new java.util.ArrayList<>(
        ordered.keySet()
);

if (!orderedKeys.equals(Arrays.asList("SKU-A", "SKU-B"))) {
    throw new AssertionError("Key insertion order not preserved");
}
```

Run this assertion only against an API with **a genuine ordering contract** (such as `LinkedHashMap`), not on an unspecified `toMap`.

### 17.4. Testing Merge Associativity on Sample Data

```java
java.util.function.BinaryOperator<Integer> merge =
        Integer::sum;

int a = 5;
int b = 3;
int c = 2;

int left = merge.apply(merge.apply(a, b), c);
int right = merge.apply(a, merge.apply(b, c));

if (left != right) {
    throw new AssertionError("Merge is not associative");
}
```

Testing a few sample inputs **does not prove a law for all values**. For critical rules, combine with **property-based testing** and reasoning about value domains, overflow, `null` handling, and tie-breaking rules.

## 18. Design Checklist Before Choosing a Collector

Before using `Collectors.toMap` in a public API or critical data pipeline, ask yourself:

1. **What is the key?** Is it immutable, nullable, or in need of normalization?
2. **What counts as a duplicate?** By `equals`/`hashCode` or by a custom comparator?
3. **Are duplicates valid?** If not, fail fast rather than hiding them.
4. **If valid, what should be kept?** Earlier record, later record, maximum record, aggregate, or all records?
5. **Is result ordering needed?** Insertion order, sorted keys, or order-agnostic?
6. **Which Map type fits?** `HashMap`, `LinkedHashMap`, `TreeMap`, `ConcurrentMap`, or read-only?
7. **Does `mergeFunction` obey the laws?** Associative, pure, thread-independent, and never unexpectedly returning null?
8. **Are there nulls or mutable values?** Where is validation or defensive copying needed?
9. **Is `parallelStream` used?** Must the result be independent of execution schedule?
10. **Does another API model the problem better?** `groupingBy`, `counting`, a validation loop, or a dedicated index?

A good collection expression lets readers understand **the key/value relationship and conflict policy** directly from the signature, variable names, and declared rules. Data correctness matters more than shaving off a few lines of code.

## 19. Self-Check Exercises

**Question 1.** Why does `Collectors.toMap(Product::getSku, Function.identity())` throw an exception if two products share the same SKU?

**Question 2.** Write a `toMap` keeping the **earlier** product on duplicate keys; write the variant keeping the **later** product.

**Question 3.** If two rows with the same SKU represent inventory across two locations, should you use `(a,b)->a`, `(a,b)->b`, or `Integer::sum`? Why?

**Question 4.** Why is "keep the product at the end of the Stream" not necessarily equivalent to "keep the most recently updated product"?

**Question 5.** Choose the collector for the scenario where **all records for each SKU must be retained**. What should the result type be?

**Question 6.** What are the four parameters of `toMap` used for? Name a supplier that preserves key insertion order.

**Question 7.** How do `HashMap` and `LinkedHashMap` differ if the application must export a list ordered by when each SKU was first seen?

**Question 8.** Using `TreeMap` with `String.CASE_INSENSITIVE_ORDER`, are keys `"abc"` and `"ABC"` treated as duplicates? Why?

**Question 9.** If `mergeFunction` returns `null` on a duplicate key under `Map.merge` mechanics, is the result an entry with a null value?

**Question 10.** Why is `() -> sharedHashMap` a dangerous supplier for a parallel `toMap` collector?

**Question 11.** Does `Collectors.toMap` guarantee Map iteration order? If keys must be sorted, what should you choose?

**Question 12.** Distinguish `toMap`, `toConcurrentMap`, and `toUnmodifiableMap` by concurrency, ordering, and mutability.

**Question 13.** Why is `(a,b) -> a-b` an unsuitable merge function when results must be stable across groupings?

**Question 14.** An unmodifiable Map holds `MutableProduct` objects. If another place calls `setStock`, is that Map deeply immutable?

**Question 15.** If an API must report the exact duplicate key using a domain error, why is a validation step or a `containsKey` loop sometimes clearer than a `mergeFunction`?

<details>
<summary>Suggested Answers</summary>

1. The two-argument form has no merge policy; when `keyMapper` produces an existing key, the collector rejects it with `IllegalStateException`.
2. Keep first: `toMap(Product::getSku, identity(), (a,b)->a)`. Keep last: `toMap(Product::getSku, identity(), (a,b)->b)`. Mind encounter order.
3. Use `Integer::sum` if the business model genuinely wants the sum of the two quantities; check limits and overflow.
4. Stream element order does not necessarily reflect the `updatedAt` field. Compare timestamps with a stable tie-breaking rule.
5. `groupingBy(Product::getSku)` returns `Map<String,List<Product>>`.
6. Adds `mapFactory` to pick the Map implementation; `LinkedHashMap::new` preserves key insertion order when applicable.
7. `HashMap` promises no order, `LinkedHashMap` preserves insertion order by default; use `LinkedHashMap` when ordering is part of the contract.
8. Yes. `TreeMap` treats comparator returning `0` as the same key; this comparator ignores case differences.
9. No. In `Map.merge`, `null` from the remapping function means deleting the current mapping.
10. The supplier may be called multiple times during parallel execution; returning the same Map destroys isolation between intermediate containers and risks races/data corruption.
11. No. Use the four-argument overload with `TreeMap::new` or sort explicitly before exporting.
12. `toMap` is a regular Map collector without order/mutability promises; `toConcurrentMap` is a concurrent, unordered collector producing a ConcurrentMap; `toUnmodifiableMap` (Java 10+) returns an unmodifiable Map and rejects null.
13. Because `(a-b)-c` generally differs from `a-(b-c)`, so the merge is not associative.
14. No. The Map structure is unmodifiable, yet element state can still change; an immutable value snapshot is needed.
15. `mergeFunction` only receives two values, not the key. An explicit check can report the exact SKU and implement a clearer error policy.

</details>

## Key Takeaways

- `Collectors.toMap` requires a **key mapper** and a **value mapper**; if keys duplicate without a merge function, the collector **throws an error**.
- Duplicate keys are a **business decision**: reject, keep first, keep last, combine values, or use `groupingBy` to retain all.
- The **four-argument** overload lets you choose `mapFactory`: `HashMap` for lookup, `LinkedHashMap` for insertion order, `TreeMap` for sorted keys.
- Keys are treated as duplicates according to the **equality rule of the chosen Map**; `TreeMap` can treat two `equals`-unequal keys as equivalent via its comparator.
- A merge function must be **pure and associative** for stable merging; to be order-independent, it also needs an order-insensitive policy.
- `toConcurrentMap` differs from `toMap` in its concurrent/unordered mechanism; `toUnmodifiableMap` returns an unmodifiable Map, **without making elements deeply immutable**.
- Do not rely on `null` or accidental `HashMap` order; publish explicit contracts for **keys, values, errors, order, and mutability**.
