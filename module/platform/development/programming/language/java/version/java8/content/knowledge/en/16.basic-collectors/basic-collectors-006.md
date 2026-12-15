# Merge Function When Multiple Elements Share the Same Key

## 1. The Problem: Multiple Elements Produce the Same Key

When converting a `Stream<T>` into a `Map<K,V>`, each source element is mapped into a **key** and **value** pair. Real-world data often has repeated keys: multiple invoice lines with the same product SKU, multiple events for the same user, or multiple records sharing a group code. In such cases, the program must decide **which value to combine and by what rule**.

Example with three sales lines:

| SKU | Quantity | Desired Result |
| --- | ---: | --- |
| JAVA | 2 | |
| SQL | 1 | |
| JAVA | 3 | `{JAVA=5, SQL=1}` |

In Java Stream, the following code **does not automatically sum** quantities of rows sharing a key:

```java
Map<String, Integer> quantityBySku = sales.stream()
    .collect(Collectors.toMap(Sale::sku, Sale::quantity));
```

If two elements map to the same key, the `toMap(keyMapper, valueMapper)` form **throws `IllegalStateException`** during collection. In this example, two elements have the key `"JAVA"`. This is the intended behavior per the API contract, preventing silent data loss on duplicate keys.

> The short code snippets in this lesson use the `Sale` class and `sales` list declared in full in section 5. They illustrate the concepts; the program in section 5 can be compiled and run standalone.

## 2. `Collectors.toMap` with a Merge Function

Common form for handling duplicate keys:

```java
Collectors.toMap(keyMapper, valueMapper, mergeFunction)
```

Java generic signature:

```java
<T, K, U> Collector<T, ?, Map<K, U>> toMap(
    Function<? super T, ? extends K> keyMapper,
    Function<? super T, ? extends U> valueMapper,
    BinaryOperator<U> mergeFunction
)
```

- **`keyMapper`**: extracts the key `K` from each source element, e.g., `Sale::sku`.
- **`valueMapper`**: extracts the value `U` to store/merge, e.g., `Sale::quantity`.
- **`mergeFunction`**: takes **two values sharing the same key** and returns a single merged value of the same type `U`, e.g., `Integer::sum`. It **does not** receive the key `K`.

How to read the expression:

```java
Map<String, Integer> quantityBySku = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku,             // key: product SKU
        Sale::quantity,        // value: this line's quantity
        Integer::sum          // on same key: sum the two quantities
    ));
```

For a new key, `toMap` writes the value produced by `valueMapper`. When encountering the same key again, it invokes `mergeFunction` to combine the existing value with the new value, then stores the result for that key. The merge rule applies repeatedly if the key appears a third, fourth time, and so on.

A simple trace:

```text
JAVA -> 2
SQL  -> 1
JAVA -> 3   => merge(2, 3) = 5

Result: JAVA -> 5, SQL -> 1
```

Suppose `(existing, incoming) -> existing + incoming`. Both parameters are **values** corresponding to already-accumulated records/groups; in a parallel pipeline, `incoming` may be the result of a sub-group rather than strictly the next element in list order. Do not write rules that depend on the number of calls or invocation order of the merge function.

### 2.1. Four-Argument Form: Choosing the `Map` Type

```java
Map<String, Integer> quantityBySku = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku,
        Sale::quantity,
        Integer::sum,
        TreeMap::new
    ));
```

The fourth parameter `mapFactory` creates the target `Map`. For example, `TreeMap::new` produces keys sorted in natural order; `LinkedHashMap::new` is useful if you want to preserve key insertion order when collecting sequentially from an ordered source. When `mapFactory` is omitted, do not rely on the concrete `Map` class, mutability, or iteration order of the result.

**Choose the `Map` type based on business rules:** a `TreeMap` uses a comparator to determine key equivalence; a `HashMap` normally uses `equals/hashCode`. Two keys that display differently can still be treated as duplicates if key comparison treats them as equivalent.

## 3. Choosing the Appropriate Merge Strategy

A merge function is a **business rule**. The hard part is not the lambda syntax, but choosing the right meaning for multiple records with the same key.

| Requirement on Duplicate Key | Merge Function | Meaning |
| --- | --- | --- |
| Sum quantities | `Integer::sum` or `Long::sum` | Total quantity for the same code. |
| Sum money accurately | `BigDecimal::add` | Total monetary amount for the same code, if `valueMapper` returns `BigDecimal`. |
| Keep largest number | `Integer::max` or `BigDecimal::max` | Maximum value in the group. |
| Keep smallest number | `Integer::min` or `BigDecimal::min` | Minimum value in the group. |
| Keep left merged value | `(left, right) -> left` | Picks left according to how groups are combined. |
| Pick right value | `(left, right) -> right` | Picks right according to how groups are combined. |
| Treat duplicate keys as a business error | Lambda throwing an exception with a clear message | Do not silently merge records that must be unique. |

### 3.1. Summing Quantities and Revenue

```java
Map<String, Integer> units = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku, Sale::quantity, Integer::sum
    ));

Map<String, BigDecimal> revenue = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku, Sale::revenue, BigDecimal::add
    ));
```

If there are multiple `JAVA` lines, total quantity is the sum of `quantity`; revenue is the sum of `quantity × unitPrice` for **each line**, rather than multiplying total quantity by an arbitrary unit price when price can vary across lines. `BigDecimal` is suited for decimal monetary additions; construct it from a string rather than a `double` with representation error.

### 3.2. Keeping One Record or Picking the Best Record

```java
Map<String, Sale> chooseLeft = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku, Function.identity(), (left, right) -> left
    ));

Map<String, Sale> chooseRight = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku, Function.identity(), (left, right) -> right
    ));
```

`Function.identity()` keeps the input record itself as the `Map` value. In a sequential pipeline with a deterministic encounter order, those two lambdas express choosing the left/right side during merging. **Do not use "right" as the definition of "newest record"** unless the data already follows a chronological order or version policy: a record traversed later is not guaranteed to have been created later.

If the requirement is to pick the highest value, express it directly with a meaningful operation:

```java
Map<String, BigDecimal> maxPrice = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku, Sale::unitPrice, BigDecimal::max
    ));
```

If you need "the record with the most recent update time", store the timestamp in the value and compare timestamps when merging. You should also define how to break ties when two records share the same timestamp (e.g., comparing by unique ID) so the result is unambiguous; `(a, b) -> b` alone does not solve that requirement.

### 3.3. When Duplicate Keys Must Report an Error

If SKU must be unique in the input, summing or overwriting hides data discrepancies. Use the `toMap` form without a merge function to detect `IllegalStateException`, or build a validation step that can report **the exact duplicate SKU** before saving. A merge function only receives two **values**, so it does not inherently know the conflicting key.

## 4. How Are Duplicate Keys Determined?

### 4.1. The Key Produced by `keyMapper` Determines Collisions

Suppose the input has `"java"`, `"JAVA"`, and `" Java "`. If business rules treat these as the same SKU, normalize **intentionally** inside `keyMapper`:

```java
Map<String, Integer> units = sales.stream()
    .collect(Collectors.toMap(
        sale -> sale.sku().trim().toUpperCase(Locale.ROOT),
        Sale::quantity,
        Integer::sum
    ));
```

`Locale.ROOT` is useful for normalizing identifier codes independently of display language. Normalize only when business rules genuinely treat case/whitespace differences as insignificant; some systems treat code `"a"` as distinct from `"A"`. Validate blank or invalid codes before aggregating.

With `HashMap`, two keys equal by `equals` (and having matching `hashCode`) collide. With `TreeMap`, equivalence depends on the comparator/natural ordering. Do not treat display strings as proof that two key objects are distinct.

### 4.2. You Must Define a `null` Data Policy

`Map.merge` requires **a non-`null` new value**. Because `Collectors.toMap` with a merge function follows `Map.merge` rules, do not let `valueMapper` return `null` expecting it to be skipped automatically; it can throw `NullPointerException`. Whether `null` keys are accepted depends on the `Map` type and collector; `TreeMap` with natural ordering and `ConcurrentHashMap` reject `null` keys. It is best to validate, filter, or replace missing values according to business rules **before** `collect`.

Returning `null` from a merge function also **does not mean "keep unchanged"**: per the `Map.merge` contract, it can remove the mapping for the key being merged. If you want to ignore the new value, return `existing` (a non-`null` value), not `null`.

## 5. Complete Program: Processing Multiple Sales Lines with the Same SKU

The example demonstrates four semantically distinct choices: throwing on duplicate keys, summing quantities, summing revenue, and picking the highest unit price. It also compares `Collectors.toMap` with `Map.merge` when updating a map directly. The program uses **Java 8 APIs and Java 8–compatible syntax**, and runs on JDK 17+.

Create file **MergeFunctionDemo.java**:

```java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class MergeFunctionDemo {
    static final class Sale {
        private final String sku;
        private final int quantity;
        private final BigDecimal unitPrice;

        Sale(String sku, int quantity, String unitPrice) {
            this.sku = sku;
            this.quantity = quantity;
            this.unitPrice = new BigDecimal(unitPrice);
        }

        String sku() { return sku; }
        int quantity() { return quantity; }
        BigDecimal unitPrice() { return unitPrice; }

        BigDecimal revenue() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public static void main(String[] args) {
        List<Sale> sales = Arrays.asList(
            new Sale("JAVA", 2, "120.00"),
            new Sale("SQL", 1, "90.00"),
            new Sale("JAVA", 3, "120.00"),
            new Sale("API", 2, "50.00"),
            new Sale("JAVA", 1, "130.00")
        );

        try {
            sales.stream().collect(Collectors.toMap(
                Sale::sku, Sale::quantity
            ));
        } catch (IllegalStateException duplicateKey) {
            System.out.println("Khong co merge: loi trung khoa");
        }

        Map<String, Integer> quantityBySku = sales.stream()
            .collect(Collectors.toMap(
                Sale::sku,
                Sale::quantity,
                Integer::sum,
                TreeMap::new
            ));

        Map<String, BigDecimal> revenueBySku = sales.stream()
            .collect(Collectors.toMap(
                Sale::sku,
                Sale::revenue,
                BigDecimal::add,
                TreeMap::new
            ));

        Map<String, BigDecimal> maxPriceBySku = sales.stream()
            .collect(Collectors.toMap(
                Sale::sku,
                Sale::unitPrice,
                BigDecimal::max,
                TreeMap::new
            ));

        Map<String, Long> countBySku = sales.stream()
            .collect(Collectors.groupingBy(
                Sale::sku,
                TreeMap::new,
                Collectors.counting()
            ));

        Map<String, Integer> quantityByMerge = new TreeMap<>();
        for (Sale sale : sales) {
            quantityByMerge.merge(sale.sku(), sale.quantity(), Integer::sum);
        }

        System.out.println("So luong theo SKU: " + quantityBySku);
        System.out.println("Doanh thu theo SKU: " + revenueBySku);
        System.out.println("Gia lon nhat theo SKU: " + maxPriceBySku);
        System.out.println("So dong theo SKU: " + countBySku);
        System.out.println("Map.merge: " + quantityByMerge);
    }
}
```

Compile and run in the directory containing the file:

```bash
javac -encoding UTF-8 MergeFunctionDemo.java
java MergeFunctionDemo
```

**Exact stdout:**

```text
Khong co merge: loi trung khoa
So luong theo SKU: {API=2, JAVA=6, SQL=1}
Doanh thu theo SKU: {API=100.00, JAVA=730.00, SQL=90.00}
Gia lon nhat theo SKU: {API=50.00, JAVA=130.00, SQL=90.00}
So dong theo SKU: {API=1, JAVA=3, SQL=1}
Map.merge: {API=2, JAVA=6, SQL=1}
```

Analysis:

1. **Without a merge function:** SKU `JAVA` appears three times so two-argument `toMap` throws `IllegalStateException`. The program catches the exception for demonstration without printing the message text, as messages can vary by JDK version.
2. **Summing quantities:** `JAVA` has `2 + 3 + 1 = 6`; `SQL=1`, `API=2`.
3. **Summing revenue:** `JAVA = 2 × 120.00 + 3 × 120.00 + 1 × 130.00 = 730.00`. This is why `Sale::revenue` is used instead of aggregating price first and multiplying afterward.
4. **Finding maximum price:** the three unit prices for `JAVA` are `120.00`, `120.00`, and `130.00`, so the result is `130.00`.
5. **Counting lines:** `groupingBy(..., counting())` tells how many rows each SKU has; it returns `Long`, distinct from total `quantity`.
6. **Verifiable output:** `TreeMap::new` prints keys in order `API`, `JAVA`, `SQL`; the output does not depend on `HashMap` iteration order.
7. **`Map.merge`:** the loop mutates an existing `Map`, whereas `Collectors.toMap` builds a `Map` from a stream; with `Integer::sum`, both produce the same total quantities.

## 6. Choosing `toMap`, `groupingBy`, or `Map.merge`

| Goal | Suitable API | Reason |
| --- | --- | --- |
| Merge each key into one value via sum/max/min | `Collectors.toMap(key, value, merge)` | Concise and explicitly shows the merge operation. |
| Control `Map` type and key order explicitly | `Collectors.toMap(key, value, merge, mapFactory)` | `TreeMap` or `LinkedHashMap` when ordering is explicitly required. |
| Keep **all** rows sharing a key | `Collectors.groupingBy(key)` | Returns `Map<K,List<T>>` without manually merging lists. |
| Count occurrences by key | `Collectors.groupingBy(key, counting())` | Clearly expresses element count rather than sum of values. |
| Group and aggregate with a downstream collector | `groupingBy(key, summingInt/mapping/reducing/...)` | Easy to extend to many kinds of aggregations. |
| Already have a `Map` and receive row-by-row updates | `map.merge(key, value, remappingFunction)` | Updates an existing structure directly. |

Example when you need to **keep all** lines sharing an SKU so a user can open order history:

```java
Map<String, List<Sale>> salesBySku = sales.stream()
    .collect(Collectors.groupingBy(Sale::sku));
```

Do not abuse `toMap` with a merge function creating lots of `ArrayList`s, merging, and mutating those lists. `groupingBy` is already built for grouping elements.

Another collector if you only want to count:

```java
Map<String, Long> countBySku = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::sku,
        Collectors.counting()
    ));
```

When the requirement is a count per SKU, this expression is clearer than forcing every operation into `toMap`.

**`Map.merge` is a related API with a different role:** the `Map` object already exists, and `merge` inserts or combines a value for a key. This method **mutates the `Map`**. When using an ordinary `HashMap`, do not let multiple threads write to it concurrently without synchronization. If the remapping function returns `null`, the mapping can be removed. Do not modify the `Map` being processed from inside the remapping function.

## 7. Correctness of the Merge Function

### 7.1. The Merge Rule Should Be Associative

When a stream may run in parallel, elements can be merged within subgroups before subgroups are combined. For the aggregated result to stay consistent, the merge operation must be **associative**:

```text
merge(merge(a, b), c) = merge(a, merge(b, c))
```

For example, `Integer::sum`, `BigDecimal::add`, and `Integer::max` match their corresponding mathematical semantics. By contrast:

```java
(a, b) -> (a + b) / 2
```

is **not** how to compute the **average of the entire group**: the result depends on how elements were grouped and ignores group weights. If you need an average per key, use `groupingBy(key, averagingInt(...))` or track `sum/count` with appropriate arithmetic.

**Associativity is not the same as commutativity**. For addition and maximum, swapping operands does not change the meaning; however, a keep-left/keep-right policy depends on how groups are combined. Do not rely on merge-function call order in unordered/concurrent pipelines, and do not use left/right selection to infer business chronology when no timestamp is present.

### 7.2. Avoid Side Effects, Numeric Overflow, and Rounding Errors

- Keep the merge function **side-effect-free**: do not increment global variables, do not log to rely on call counts, and do not mutate the source data being traversed.
- `Integer::sum` can overflow `int` for large totals. If business logic must detect overflow, consider `Math.addExact` or design an appropriate `long`/`BigInteger` domain type.
- For money, choose `BigDecimal` and business-defined rounding rules; if summing and dividing for an average, decide `scale`/`RoundingMode`.
- The merge function should return a **non-`null`** result, not mutate the target `Map`, and not depend on execution order.
- If input elements may contain blank codes, unexpected negative quantities, or missing prices, **validate against domain rules** before aggregating; a merge function cannot automatically fix bad input data.

### 7.3. Parallel Does Not Automatically Mean Faster

The collector from `Collectors.toMap` is not a concurrent collector. On a parallel stream, the combiner step must merge keys across temporary `Map` instances, which adds overhead. When order is unnecessary and the merge is genuinely suited for concurrent execution, `Collectors.toConcurrentMap` provides forms accepting a merge function and returning a `ConcurrentMap`. However, a concurrent collector's result may have no encounter order, `null` keys/values are unsupported by `ConcurrentHashMap`, and the merge must still satisfy the contract. Use parallelism when data size and benchmarks prove a benefit; prefer a verifiable sequential version first.

## 8. Common Mistakes and Quick Self-Check

1. **Forgetting the merge function:** `toMap(key, value)` throws `IllegalStateException` on repeated keys. Choose a merge policy or confirm data must be unique.
2. **Using `(old, next) -> next` to infer "latest":** processing order differs from creation time; compare timestamps/versions if that is the requirement.
3. **Summing at the wrong level:** total revenue per SKU must sum **each line's** revenue when unit prices vary, rather than taking one unit price times total quantity.
4. **Trusting default `Map` order:** use `TreeMap`/`LinkedHashMap` with appropriate contracts when stable ordering is required.
5. **Letting `valueMapper` return `null`:** do not treat that as skipping data; validate/filter missing data per policy before `toMap`.
6. **Returning `null` from the merge function:** `Map.merge` can remove the mapping.
7. **Merging with a non-associative operation:** results can vary under parallel execution or different grouping splits.
8. **Using `toMap` to hold multiple elements:** if you need `Map<K,List<T>>`, start with `groupingBy`.
9. **Relying on side effects:** do not share mutable lists or counters across lambdas.

Quick self-check:

- What do rows `("A", 2)`, `("B", 3)`, `("A", 4)` produce through `toMap(code, quantity, Integer::sum)`? **Answer:** `A → 6, B → 3` (key order depends on `Map` type).
- If `Integer::sum` is replaced by `Integer::max`, what is the value for `A`? **Answer:** `4`.
- If you want both rows for `A` to display details, what should you use? **Answer:** `groupingBy(code)` to obtain `Map<K,List<T>>`.
- If two records share an SKU with different update times, does `(left,right)->right` always pick the latest one? **Answer:** No; you must define chronological ordering/tie-breaking and compare accordingly.

## 9. Official API References

These mechanisms belong to the Stream/Collections APIs still used across current JDK releases:

- [`Collectors.toMap`, `groupingBy`, `toConcurrentMap` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html).
- [`Map.merge` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html).
- [`Stream` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html).
