# Collectors for Grouping, Partitioning, and Multi-Level Aggregation in Java 27

When processing data with Java Streams, real-world requirements go beyond filtering a list. Programs often need to generate reports such as **revenue by region**, **order counts by channel**, **pass/fail classification**, or **counts and sums per subgroup**. The `java.util.stream.Collectors` class provides collectors that can be **nested and composed** to express those aggregations with a statically typed API.

In Java 27, `groupingBy`, `partitioningBy`, `mapping`, `flatMapping`, `filtering`, `collectingAndThen`, `teeing`, and the statistical collectors are all **stable** APIs. This article uses only current features; `--enable-preview` is not required, and building lists via side effects in `forEach` is discouraged.

## 1. Core Mindset: From Stream to Nested Collectors

Example pipeline:

```java
Map<String, Long> countByRegion = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::region,
        Collectors.counting()
    ));
```

The data flow looks like:

```text
List<Sale>
   │ .stream()
   ▼
Stream<Sale>
   │ .collect(...)
   ▼
groupingBy(Sale::region, counting())
   │           │              │
   │           └─ pick key     └─ aggregate elements in each group
   ▼
Map<String, Long>
```

Here:

- `sales.stream()` creates a pipeline from the data source; the Stream itself **does not store** the result set.
- `collect(collector)` is a **terminal operation**: it consumes the Stream and returns a result. A consumed Stream cannot be reused; to compute another report, call `sales.stream()` again.
- `groupingBy(classifier)` selects a **group key** for each element using the `classifier` function.
- `groupingBy(classifier, downstream)` both groups and applies a **downstream collector** to aggregate the elements belonging to each group.
- `counting()` produces a `Long`; replacing it with `toList()`, `summingLong(...)`, or another nested collector changes the **value** type of the Map.

Conceptually, a `Collector<T, A, R>` consists of: a `supplier` creating an accumulation container, an `accumulator` accepting elements, a `combiner` merging two accumulation containers, and a `finisher` converting the accumulation container into the final result. Built-in collectors manage these details, including when the Stream runs in parallel. `A` is usually an internal type callers do not need to know.

### Main Tool Categories

| Problem | Collector | Common Result Shape |
| --- | --- | --- |
| Group elements with the same key | `groupingBy(key)` | `Map<K, List<T>>` |
| Group and count/sum | `groupingBy(key, downstream)` | `Map<K, D>` |
| Split in two by a condition | `partitioningBy(predicate)` | `Map<Boolean, List<T>>` |
| Split in two and compute statistics | `partitioningBy(predicate, downstream)` | `Map<Boolean, D>` |
| Transform element type inside groups | `mapping(mapper, downstream)` | E.g., `Map<K, Set<String>>` |
| Flatten multiple sub-elements inside groups | `flatMapping(mapper, downstream)` | E.g., `Map<K, Set<String>>` |
| Filter elements **inside** groups | `filtering(predicate, downstream)` | E.g., `Map<K, List<T>>` |
| Transform the final result of a downstream collector | `collectingAndThen(downstream, finisher)` | E.g., `Map<K, List<T>>` with unmodifiable lists |
| Compute two aggregations in one collector | `teeing(downstream1, downstream2, merger)` | E.g., `Map<K, Summary>` |
| Multi-level grouping | `groupingBy(key1, groupingBy(key2, downstream))` | `Map<K1, Map<K2, D>>` |

The key to multi-level reporting is that **the outer collector determines how groups are partitioned**, while **inner collectors determine what each group is aggregated into**.

## 2. Running Dataset and Runnable Java Example

To stay concrete, we use sales transactions with region (`region`), channel (`channel`), product (`product`), amount in the **smallest currency unit** (`amountCents`), and tags (`tags`). Using `long` in smallest units in the example avoids floating-point arithmetic issues when summing monetary amounts.

The self-contained program below demonstrates single-level grouping, binary partitioning, two-level aggregation, collecting tag sets, and using `teeing`. Save it as `SalesCollectorsDemo.java`:

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class SalesCollectorsDemo {

    record Sale(
        String region,
        String channel,
        String product,
        String customer,
        long amountCents,
        List<String> tags
    ) {}

    record Summary(long count, long totalCents) {}

    static List<Sale> sampleSales() {
        return List.of(
            new Sale("North", "WEB",   "Book", "An",   12_000, List.of("new", "member")),
            new Sale("North", "STORE", "Pen",  "Binh",  3_000, List.of("office")),
            new Sale("South", "WEB",   "Book", "Chi",   8_000, List.of("new", "gift")),
            new Sale("South", "WEB",   "Bag",  "Dung", 20_000, List.of("gift")),
            new Sale("North", "WEB",   "Pen",  "An",    5_000, List.of("office", "member")),
            new Sale("South", "STORE", "Pen",  "Chi",   4_000, List.of("office"))
        );
    }

    public static void main(String[] args) {
        List<Sale> sales = sampleSales();

        Map<String, Long> countByRegion = sales.stream().collect(
            Collectors.groupingBy(Sale::region, Collectors.counting())
        );

        Map<Boolean, Long> highValueCount = sales.stream().collect(
            Collectors.partitioningBy(
                sale -> sale.amountCents() >= 10_000,
                Collectors.counting()
            )
        );

        Map<String, Map<String, Summary>> regionChannel = sales.stream().collect(
            Collectors.groupingBy(
                Sale::region,
                TreeMap::new,
                Collectors.groupingBy(
                    Sale::channel,
                    TreeMap::new,
                    Collectors.teeing(
                        Collectors.counting(),
                        Collectors.summingLong(Sale::amountCents),
                        Summary::new
                    )
                )
            )
        );

        Map<String, Set<String>> tagsByRegion = sales.stream().collect(
            Collectors.groupingBy(
                Sale::region,
                TreeMap::new,
                Collectors.flatMapping(
                    sale -> sale.tags().stream(),
                    Collectors.toCollection(TreeSet::new)
                )
            )
        );

        System.out.println("North count = " + countByRegion.get("North"));
        System.out.println("South count = " + countByRegion.get("South"));
        System.out.println("High value = " + highValueCount.get(true));
        System.out.println("Other value = " + highValueCount.get(false));
        System.out.println("Report = " + regionChannel);
        System.out.println("Tags = " + tagsByRegion);
    }
}
```

Output (Maps requiring deterministic display order use `TreeMap`):

```text
North count = 3
South count = 3
High value = 2
Other value = 4
Report = {North={STORE=Summary[count=1, totalCents=3000], WEB=Summary[count=2, totalCents=17000]}, South={STORE=Summary[count=1, totalCents=4000], WEB=Summary[count=2, totalCents=28000]}}
Tags = {North=[member, new, office], South=[gift, new, office]}
```

The grand total is `52_000` cents. Short snippets in later sections reuse `Sale`, `Summary`, `sampleSales()`, and the `sales` variable from this example; place those snippets inside `main` or a method with corresponding data—**do not** paste them all into a file as independent top-level declarations.

## 3. groupingBy: Grouping by a Key

### 3.1. Short Form: Grouping into Lists

```java
Map<String, List<Sale>> byRegion = sales.stream()
    .collect(Collectors.groupingBy(Sale::region));

System.out.println(byRegion.get("North").size()); // 3
System.out.println(byRegion.get("South").size()); // 3
```

`groupingBy(Sale::region)` is roughly equivalent to `groupingBy(Sale::region, toList())`. For each key, the Map holds a list of transactions belonging to that key.

Data types:

- Input: `Stream<Sale>`.
- Key: `String` returned by `Sale::region`.
- Result: `Map<String, List<Sale>>`.

There are **no guarantees** regarding implementation type, mutability, iteration order, serializability, or thread safety of the Map/List returned by the default overload. Do not write business logic depending on them "usually being `HashMap` or `ArrayList`."

If the Stream is empty, `groupingBy` yields an empty Map: it does not pre-create keys for `North`, `South`, or any group with no elements.

### 3.2. Grouping and Counting or Summing by Key

If you do not need to retain full transactions, use statistical downstream collectors to reduce memory usage:

```java
Map<String, Long> ordersByRegion = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.counting()
    )
);

Map<String, Long> revenueByRegion = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.summingLong(Sale::amountCents)
    )
);

System.out.println(revenueByRegion.get("North")); // 20000
System.out.println(revenueByRegion.get("South")); // 32000
```

With `counting()`, each group accumulates into a `Long`. With `summingLong`, each group is summed by the value of `amountCents`.

These are two `collect` calls on **two fresh Streams** created from the same `sales` source. A single Stream instance cannot be used for two terminal operations.

### 3.3. Specifying Map Type and Display Order

Three-argument overload:

```java
Map<String, Long> sortedRevenue = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        TreeMap::new,
        Collectors.summingLong(Sale::amountCents)
    )
);
```

`TreeMap::new` selects a `Map` whose keys are sorted by natural ordering; it **does not sort elements inside each group's List**. When you need keys ordered by first appearance in a sequential stream with encounter order, you can use `LinkedHashMap::new`.

General form:

```java
groupingBy(classifier, mapFactory, downstream)
```

Here `mapFactory` supplies a new Map, and `downstream` produces the value at each key. Choose `TreeMap` when keys need comparison/sorting; `EnumMap` when keys are an appropriate enum; `LinkedHashMap` when you need key order matching first appearance in encounter order. Do not assume the default overload has a deterministic key order.

### 3.4. Handling Null Keys and Normalizing Data

In the JDK's `Collectors.groupingBy` implementation, a `null` classification result is rejected: `NullPointerException` can occur even if some Map types normally allow null keys.

If data may lack a region, **normalize before grouping**:

```java
Map<String, Long> safeCounts = sales.stream().collect(
    Collectors.groupingBy(
        sale -> sale.region() == null ? "UNKNOWN" : sale.region(),
        Collectors.counting()
    )
);
```

With untrusted data, also consider `strip()` and casing rules. For instance, `"North"`, `" north "`, and `"NORTH"` are three distinct keys without normalization. Ensure normalization is a pure function with no side effects on source records.

## 4. partitioningBy: Splitting by a Boolean Condition

`partitioningBy(predicate)` splits elements into two groups:

- Key `true` for elements satisfying the predicate.
- Key `false` for elements not satisfying it.

```java
Map<Boolean, List<Sale>> byAmount = sales.stream().collect(
    Collectors.partitioningBy(sale -> sale.amountCents() >= 10_000)
);

System.out.println(byAmount.get(true).size());  // 2
System.out.println(byAmount.get(false).size()); // 4
```

Unlike `groupingBy(sale -> predicate.test(sale))`, **partitioningBy always returns both `true` and `false` keys**, even when one side has zero elements.

```java
Map<Boolean, List<Integer>> emptyPartition =
    java.util.stream.Stream.<Integer>empty()
        .collect(Collectors.partitioningBy(n -> n > 0));

System.out.println(emptyPartition.get(true));  // []
System.out.println(emptyPartition.get(false)); // []
```

By contrast, `groupingBy(n -> n > 0)` on an empty Stream returns a Map **with no keys at all**.

### 4.1. Partitioning Then Aggregating

```java
Map<Boolean, Long> counts = sales.stream().collect(
    Collectors.partitioningBy(
        sale -> sale.amountCents() >= 10_000,
        Collectors.counting()
    )
);

Map<Boolean, Long> amounts = sales.stream().collect(
    Collectors.partitioningBy(
        sale -> sale.amountCents() >= 10_000,
        Collectors.summingLong(Sale::amountCents)
    )
);

System.out.println(counts.get(true));  // 2
System.out.println(counts.get(false)); // 4
System.out.println(amounts.get(true)); // 32000
System.out.println(amounts.get(false)); // 20000
```

With the downstream overload, both keys still always exist. If one side has no data, its value is the **downstream collector's result on empty input**: for instance, `counting()` produces `0L`, `toList()` produces an empty list, and `summingLong(...)` produces `0L`.

### 4.2. Partitioning While Extracting Only Required Fields

```java
Map<Boolean, List<String>> productsByAmount = sales.stream().collect(
    Collectors.partitioningBy(
        sale -> sale.amountCents() >= 10_000,
        Collectors.mapping(Sale::product, Collectors.toList())
    )
);

// true  → [Book, Bag]
// false → [Pen, Book, Pen, Pen]
```

Use `partitioningBy` when the condition is genuinely binary. If there are three or more groups such as `NEW`, `PAID`, `CANCELLED`, use `groupingBy` with an enum/status rather than nesting hard-to-read Boolean Maps.

## 5. Downstream Collectors: mapping, flatMapping, and filtering

These collectors do not directly decide the **group key**; they transform data **after elements have been classified** before passing them to a deeper collector.

### 5.1. mapping: Transforming Sale to a Field

```java
Map<String, List<String>> productsByRegion = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.mapping(
            Sale::product,
            Collectors.toList()
        )
    )
);
```

A version that deduplicates product names:

```java
Map<String, Set<String>> productTypes = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.mapping(Sale::product, Collectors.toSet())
    )
);
```

In these results, the Map values are no longer lists of `Sale`; they are lists/sets of `String`. `toSet()` does not guarantee iteration order. If you want lexicographical order:

```java
Map<String, Set<String>> sortedProductTypes = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.mapping(
            Sale::product,
            Collectors.toCollection(TreeSet::new)
        )
    )
);
```

### 5.2. flatMapping: One Element Producing Multiple Sub-Elements

Each `Sale` contains `List<String> tags`. Using `mapping(Sale::tags, toList())` would produce `Map<String, List<List<String>>>`; each tag list remains nested inside.

To gather **all tags** in each region into a single `Set`:

```java
Map<String, Set<String>> tagsByRegion = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.flatMapping(
            sale -> sale.tags().stream(),
            Collectors.toSet()
        )
    )
);
```

`flatMapping` invokes `Sale -> Stream<String>` for each element, feeding 0..n tag elements into the downstream collector. After use, each sub-stream is closed by `flatMapping`. Return `Stream.empty()` when there are no sub-elements, or ensure `tags` is an empty list; `null` is specified to be treated as an empty Stream, though you should not rely on it to mask bad data.

**Note:** `flatMapping` differs from the `sales.stream().flatMap(...)` pipeline. Calling `flatMap` **before** `groupingBy` loses the `region` information after flattening unless you explicitly carry the key along. Downstream `flatMapping` keeps the outer groups intact.

### 5.3. filtering: Filtering *Inside* Groups While Preserving Groups

Suppose we keep only transactions with `amountCents >= 20_000`. In the sample data, the `STORE` channel has transactions, **none of which meet the threshold**:

```java
Map<String, List<Sale>> keepGroups = sales.stream().collect(
    Collectors.groupingBy(
        Sale::channel,
        Collectors.filtering(
            sale -> sale.amountCents() >= 20_000,
            Collectors.toList()
        )
    )
);

System.out.println(keepGroups.containsKey("STORE")); // true
System.out.println(keepGroups.get("STORE").size());    // 0
System.out.println(keepGroups.get("WEB").size());      // 1
```

Meanwhile:

```java
Map<String, List<Sale>> dropGroups = sales.stream()
    .filter(sale -> sale.amountCents() >= 20_000)
    .collect(Collectors.groupingBy(Sale::channel));

System.out.println(dropGroups.containsKey("STORE")); // false
```

The difference is crucial for reporting: **`stream.filter(...)` before grouping drops groups with no remaining elements**; whereas **downstream `Collectors.filtering(...)` creates an empty value for groups that had input elements even if none passed the filter**.

Of course, if a key never appeared in the input data at all, `groupingBy` still **does not create** that key automatically. To report a fixed set of all regions/channels, populate default entries from a business catalog after aggregation.

### 5.4. collectingAndThen: Transforming the Final Result

When you want each group to return a list that **forbids adding/removing/modifying via the List API**:

```java
Map<String, List<Sale>> stableGroups = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.collectingAndThen(
            Collectors.toList(),
            List::copyOf
        )
    )
);
```

`collectingAndThen(downstream, finisher)` runs a final transformation step on **each group's downstream result**. `List.copyOf` creates a structurally unmodifiable list; it rejects `null` elements. If `Sale` or objects inside it are mutable, `List.copyOf` still provides only **shallow immutability**, not freezing the entire object graph.

Do not confuse:

- `Collectors.toList()`: documentation does not guarantee the concrete List type or whether it is mutable.
- `Collectors.toUnmodifiableList()`: creates an unmodifiable list and rejects null elements.
- `Stream.toList()`: is a **different terminal operation**, not a downstream collector passed directly into `groupingBy`.
- `Collectors.toCollection(ArrayList::new)`: when you need to specify a concrete mutable collection.

## 6. Aggregating Numeric Metrics by Group

Depending on requirements, you do not need to store lists for every key. Statistical collectors accumulate much smaller summaries.

| Collector | Result | Use Case |
| --- | --- | --- |
| `counting()` | `Long` | Number of records in the group |
| `summingInt(mapper)` | `Integer` | Sum of an int field |
| `summingLong(mapper)` | `Long` | Sum of a long field |
| `summingDouble(mapper)` | `Double` | Sum of double values |
| `averagingInt/Long/Double(mapper)` | `Double` | Average, equal to `0.0` if the group is empty |
| `summarizingInt/Long/Double(mapper)` | `Int/Long/DoubleSummaryStatistics` | Count, sum, min, max, average in one object |
| `minBy(comparator)` / `maxBy(comparator)` | `Optional<T>` | Minimum/maximum element of each group |
| `reducing(identity, mapper, op)` | Reduction value type | Reduces data with an associative operation, e.g., adding `BigDecimal` |

### 6.1. Counting, Summing, and Averaging by Region

```java
Map<String, Long> counts = sales.stream().collect(
    Collectors.groupingBy(Sale::region, Collectors.counting())
);

Map<String, Long> totals = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.summingLong(Sale::amountCents)
    )
);

Map<String, Double> averages = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.averagingLong(Sale::amountCents)
    )
);

// North: count=3, total=20000, average≈6666.67
// South: count=3, total=32000, average≈10666.67
```

`averagingLong` returns `Double`. For monetary values, averages and amounts must be rounded per business rules; do not mistake a `double` result for an exact currency figure. `summingLong` also risks `long` overflow if value ranges are huge; validate input bounds or choose an appropriate numeric type.

### 6.2. summarizingLong: Multiple Metrics in One Pass

```java
Map<String, java.util.LongSummaryStatistics> stats = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.summarizingLong(Sale::amountCents)
    )
);

java.util.LongSummaryStatistics north = stats.get("North");
System.out.println(north.getCount());   // 3
System.out.println(north.getSum());     // 20000
System.out.println(north.getMin());     // 3000
System.out.println(north.getMax());     // 12000
System.out.println(north.getAverage()); // 6666.666...
```

`LongSummaryStatistics` is a statistical container suited when you simultaneously need count, min/max, sum, and average. When a collection is empty, statistics min/max values hold sentinel defaults per specification; do not present sentinels as "real transaction values." Check `getCount() == 0` before displaying min/max.

### 6.3. maxBy/minBy: Finding the Standout Record in Each Group

```java
Map<String, java.util.Optional<Sale>> largestSale = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.maxBy(
            java.util.Comparator.comparingLong(Sale::amountCents)
        )
    )
);

System.out.println(
    largestSale.get("South").orElseThrow().product()
); // Bag
```

`maxBy` produces `Optional<Sale>` because the collector can also be used on an empty group (for instance, nested inside `filtering`). If you want the largest record when **guaranteed non-empty**, use `orElseThrow()`; otherwise handle `Optional.empty()` explicitly.

### 6.4. Adding BigDecimal with reducing When Exact Decimals Are Required

In real financial applications, monetary amounts may be stored as `BigDecimal` rather than `long` smallest units. In that case use `reducing`:

```java
record Payment(String region, java.math.BigDecimal amount) {}

List<Payment> payments = List.of(
    new Payment("North", new java.math.BigDecimal("19.95")),
    new Payment("North", new java.math.BigDecimal("5.05")),
    new Payment("South", new java.math.BigDecimal("7.50"))
);

Map<String, java.math.BigDecimal> amountByRegion = payments.stream().collect(
    Collectors.groupingBy(
        Payment::region,
        Collectors.reducing(
            java.math.BigDecimal.ZERO,
            Payment::amount,
            java.math.BigDecimal::add
        )
    )
);

System.out.println(amountByRegion.get("North")); // 25.00
```

`reducing(identity, mapper, op)` uses the `ZERO` identity and associative addition. `BigDecimal::add` returns a new object; avoid adding as `double` and then converting to `BigDecimal` if monetary precision must be preserved. In production systems, currency, scale, and rounding rules must be explicitly defined.

## 7. Combining Two Aggregations Simultaneously with teeing

`Collectors.teeing(first, second, merger)` distributes **each element** to two collectors and uses `merger` to combine the two final results. `teeing` has been an official API since Java 12, so use it directly in Java 27.

Example: within the same group, simultaneously **count orders** and **sum amounts**:

```java
record Summary(long count, long totalCents) {}

Map<String, Summary> overview = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountCents),
            Summary::new
        )
    )
);

System.out.println(overview.get("North")); // Summary[count=3, totalCents=20000]
```

Explanation:

- `counting()` produces a `Long`.
- `summingLong(Sale::amountCents)` produces a `Long`.
- `Summary::new` constructs a summary record from both values.
- Each region key maps to **one** `Summary` result, avoiding sub-maps for two separate metrics.

`teeing` is helpful when two computations run independently over the same input, though it does not inherently outperform every alternative. For metrics of the same kind already provided by `summarizingLong` (count/sum/min/max/average), consider `summarizingLong` first to avoid overly complex structures.

**Note:** if `Summary` validates inputs in its constructor, validation happens when the results are merged. For an empty group created by `filtering` or `partitioningBy`, `teeing`'s downstream collectors also produce empty-input results: `counting() -> 0L` and `summingLong(...) -> 0L`.

## 8. Multi-Level Grouping: Nesting groupingBy Inside groupingBy

A single grouping level may not be enough. For a **region → channel → total revenue** report, nest collectors:

```java
Map<String, Map<String, Long>> revenueByRegionAndChannel =
    sales.stream().collect(
        Collectors.groupingBy(
            Sale::region,
            Collectors.groupingBy(
                Sale::channel,
                Collectors.summingLong(Sale::amountCents)
            )
        )
    );

System.out.println(revenueByRegionAndChannel.get("North").get("WEB"));   // 17000
System.out.println(revenueByRegionAndChannel.get("North").get("STORE")); // 3000
System.out.println(revenueByRegionAndChannel.get("South").get("WEB"));   // 28000
System.out.println(revenueByRegionAndChannel.get("South").get("STORE")); // 4000
```

From outer to inner:

1. `groupingBy(Sale::region, ...)` creates one key per region.
2. `groupingBy(Sale::channel, ...)` creates an inner map for each channel within a region.
3. `summingLong(...)` sums transactions belonging to the `(region, channel)` pair.

The result type mirrors the report structure:

```text
Map<String, Map<String, Long>>
    region ──────┘  └── channel └── total cents
```

### 8.1. Two Levels with Multiple Metrics Per Leaf Group

Nest `teeing` at the leaf level:

```java
Map<String, Map<String, Summary>> detailed = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        TreeMap::new,
        Collectors.groupingBy(
            Sale::channel,
            TreeMap::new,
            Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Sale::amountCents),
                Summary::new
            )
        )
    )
);
```

The outer Map is regions, the inner Map is channels, and `Summary` holds the metrics for each pair. `TreeMap::new` at **each level** provides deterministic key ordering by natural order. Putting a map factory only at the outer level does not imply the inner Map is also sorted.

### 8.2. Combining groupingBy with partitioningBy

Requirement: within each region, split transactions into **high/low value** and count them:

```java
Map<String, Map<Boolean, Long>> tierCounts = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.partitioningBy(
            sale -> sale.amountCents() >= 10_000,
            Collectors.counting()
        )
    )
);

System.out.println(tierCounts.get("North").get(true));  // 1
System.out.println(tierCounts.get("North").get(false)); // 2
System.out.println(tierCounts.get("South").get(true));  // 1
System.out.println(tierCounts.get("South").get(false)); // 2
```

Nice property: any region **present** in the source will have **both** `true` and `false` entries in its inner Map, even if one side is 0. However, a region completely absent from the source will not appear in the outer Map unless added separately.

### 8.3. When Is Nesting Too Deep?

Each grouping level lengthens the type, e.g., `Map<K1, Map<K2, Map<K3, Summary>>>`. This is fine if the business structure is genuinely hierarchical. If callers struggle with multiple nulls or must serialize to a stable API/JSON format, consider:

- Using a **composite key** record, e.g., `record RegionChannel(String region, String channel) {}`, and `groupingBy(s -> new RegionChannel(s.region(), s.channel()), downstream)`.
- Defining named report records instead of three or four nested Maps.
- Aggregating once and mapping results to report DTOs tailored to the presentation layer.

Choosing flat versus nested grouping is an output-model design decision, not a limitation of `Collectors`.

## 9. Distinguishing groupingBy from toMap on Duplicate Keys

`groupingBy` is designed for **multiple elements sharing the same key**; the per-key collector decides how to accumulate them:

```java
Map<String, Long> countsByProduct = sales.stream().collect(
    Collectors.groupingBy(Sale::product, Collectors.counting())
);
// Book = 2, Pen = 3, Bag = 1
```

Conversely, two-argument `Collectors.toMap(keyMapper, valueMapper)` requires unique keys. If the data has two `Sale` records with `product = "Book"`, the following throws `IllegalStateException`:

```java
// THROWS IllegalStateException due to duplicate product
Map<String, Long> invalid = sales.stream().collect(
    Collectors.toMap(Sale::product, Sale::amountCents)
);
```

If the goal is to combine values for duplicate keys, pass a **merge function**:

```java
Map<String, Long> amountsByProduct = sales.stream().collect(
    Collectors.toMap(
        Sale::product,
        Sale::amountCents,
        Long::sum
    )
);
```

Still, for general **grouped reporting**, `groupingBy(..., summingLong(...))` is usually more intuitive and extends naturally to multiple levels, whereas `toMap` fits well when you already have key/value pairs and a clear duplicate-key policy.

## 10. What to Know About Ordering, Immutability, and Nulls

### 10.1. Element Order Is Not Map Key Order

Default `groupingBy` does not guarantee Map key iteration order. For a sequential Stream with encounter order, use `LinkedHashMap::new` if you need keys in order of first appearance:

```java
Map<String, List<Sale>> orderedGroups = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        java.util.LinkedHashMap::new,
        Collectors.toList()
    )
);
```

The `List` created by `toList()` follows the **encounter order** of an ordered input Stream. However, `Map` key order and element order inside each `List` are two independent properties. If you want each group sorted by business criteria, use `collectingAndThen` with `List.copyOf(list.stream().sorted(...).toList())` or explicitly sort a new mutable list.

### 10.2. Do Not Assume Returned Maps and Lists Are Mutable

The Java SE 27 `Collectors` documentation explicitly states that many collectors do not guarantee collection type, mutability, serializability, or thread-safety of results. If you must guarantee **unmodifiable** results, create an intentional snapshot:

```java
Map<String, List<Sale>> immutableListsByRegion = sales.stream().collect(
    Collectors.groupingBy(
        Sale::region,
        Collectors.collectingAndThen(
            Collectors.toList(),
            List::copyOf
        )
    )
);

Map<String, List<Sale>> immutableMapAndLists =
    Map.copyOf(immutableListsByRegion);
```

`Map.copyOf` rejects null keys/values and produces an unmodifiable map, but **does not guarantee key iteration order** like `TreeMap` or `LinkedHashMap`. Also, collection immutability is only **shallow**: if an element inside holds a mutable object, that object's state can still change.

### 10.3. Nulls and Empty Cases

- `groupingBy` on an empty source: empty Map.
- `groupingBy` when the classifier returns null: the JDK implementation rejects null keys (`NullPointerException`).
- `partitioningBy` on an empty source: Map **contains both** `false` and `true`, each holding the downstream collector's empty-input result.
- `Collectors.toUnmodifiableList()`, `List.copyOf(...)`, and `Map.copyOf(...)` enforce appropriate null-rejection rules; do not use them on data whose nulls have not been handled.
- `minBy/maxBy` and collector `reducing(BinaryOperator)` use `Optional` to express absence of a result; do not call `get()` or `orElseThrow()` without checking valid preconditions.

## 11. Parallel Streams and groupingByConcurrent

Standard `groupingBy` is **not a concurrent collector**, even though it can be used on `parallelStream()`. Under parallel execution, the framework can accumulate into multiple independent containers and merge Maps via the `combiner`. When the number of groups is large, merge overhead can be significant.

`groupingByConcurrent` returns a `ConcurrentMap` and is a `CONCURRENT`, `UNORDERED` collector; suitable when:

- Data volume and work per element are large enough to justify trying parallel streams.
- Preserving encounter order inside result lists is unnecessary.
- The classifier and downstream collector are side-effect-free, and input data is not mutated concurrently.

```java
java.util.concurrent.ConcurrentMap<String, Long> counts =
    sales.parallelStream().collect(
        Collectors.groupingByConcurrent(
            Sale::region,
            Collectors.counting()
        )
    );

System.out.println(counts.get("North")); // 3
```

Distinguish carefully:

- Returning a `ConcurrentMap` does not mean every `List`/value object inside is thread-safe for arbitrary concurrent mutation afterward; the Javadoc **does not guarantee thread safety of Lists** returned when the downstream collector is `toList()`.
- `groupingByConcurrent` is specified as **unordered**. With list results, encounter order of elements within each group may no longer be preserved.
- Parallel is not automatically faster; partitioning, synchronization, merging overhead, and small dataset sizes can make it slower than sequential streams.
- For pipelines where input ordering matters, keep sequential `groupingBy` or enforce ordering when building the output. Do not force every report to be concurrent just to use more CPUs.

In parallel pipelines, avoid external accumulators such as `HashMap` or `ArrayList` mutated inside `forEach`. Use `collect` with an appropriate collector so the Stream framework manages accumulation and merging.

## 12. Performance and Practical Collector Selection

With `n` elements, grouping/counting by one key generally requires inspecting each element once, though actual cost depends on hash/comparison functions, number of groups, and downstream collectors.

| Design | Resource Impact | When Appropriate |
| --- | --- | --- |
| `groupingBy(key)` → `Map<K, List<T>>` | Retains references to all `n` elements across Lists | Need to access elements in each group again |
| `groupingBy(key, counting())` | Primarily holds `O(g)` result state for `g` groups | Only counts are needed |
| `groupingBy(key, summingLong(...))` | Primarily holds `O(g)` sum state | Only totals are needed |
| `groupingBy(key, summarizingLong(...))` | Holds one statistics object per group | Need min/max/count/sum/average |
| `groupingBy(key, groupingBy(key2, downstream))` | State grows with actual key pairs and downstream | Multi-dimensional reports |
| `partitioningBy(predicate, downstream)` | Fixed two groups; cost depends on downstream | Pass/fail reports |
| `teeing(a, b, merger)` | Maintains accumulation state for **both** downstreams | Need to combine two independent statistics |
| `groupingByConcurrent(...)` | Has synchronization/scheduling overhead; order unguaranteed | Large datasets where benchmarks prove a win |

The `O(g)` notation here merely illustrates growth **with respect to group count**, not an exact byte bound across every implementation or JVM.

A Stream collected into a Map/List normally requires finite input to complete and can consume substantial memory. When reading massive datasets, consider batch aggregation, or use a database/distributed compute engine when the problem exceeds application heap limits.

**Recommended approach:** for most business reporting, start with a sequential Stream, define clear keys and result types, and run real benchmarks before switching to `parallelStream`. Avoid building intermediate Maps when a nested collector already describes the report.

## 13. Common Mistakes and Fixes

| Error/Symptom | Cause | Fix |
| --- | --- | --- |
| `NullPointerException` during `groupingBy` | Classifier returns a null key | Normalize keys or reject missing data before grouping |
| `Map.get("STORE") == null` after filtering | Used `stream.filter` before `groupingBy`, dropping the group | Use downstream `Collectors.filtering` to retain groups that had input elements |
| Report missing a region with zero data entirely | `groupingBy` does not create unseen groups | Initialize/fill keys from a business catalog afterward |
| `partitioningBy` still has two keys on an empty Stream | That is the API contract, not a bug | Handle both `true` and `false`, including empty downstream results |
| Confusing `Map<String,List<List<String>>>` with `Map<String,Set<String>>` | `mapping` keeps nested sub-lists | Use `flatMapping` followed by `toSet`/`toCollection` |
| Resulting `List` is unmodifiable on one JDK | `Collectors.toList()` does not guarantee mutability | Use `toCollection(ArrayList::new)` for mutable, or `toUnmodifiableList` for immutable |
| Map key order changes | Default `groupingBy` does not guarantee key order | Use `TreeMap::new` or `LinkedHashMap::new` in the three-argument overload |
| `toMap` throws `IllegalStateException` | Duplicate keys without a merge function | Use `groupingBy` or `toMap(..., mergeFunction)` |
| Unexpected `long` total | Overflow or bad input data | Validate range, choose `BigDecimal`/appropriate numeric type |
| `Optional.get()` throws exception after `maxBy` | Downstream had no elements to choose from | Handle `Optional.empty()` or prove the group is non-empty |
| `parallelStream` speed is inconsistent | Merge overhead, synchronization, group count, JVM load | Benchmark and avoid defaulting to parallel |
| Concurrent modification errors on lists in `groupingByConcurrent` | Outer `ConcurrentMap` does not make inner `List` thread-safe | Process results after collecting and do not mutate values from multiple threads |
| Monetary rounding/fraction errors | Using `double` as exact currency | Use smallest currency units or `BigDecimal` with clear rounding rules |
| Calling `collect` twice on the same Stream | The Stream was consumed on the first call | Create a fresh Stream from the source for each terminal operation |

## 14. Self-Check Exercises and Checklist

Given the 6 transactions in `sampleSales()`, compute these by hand before running the program:

1. `groupingBy(Sale::product, counting())` should give counts: Book = **2**, Pen = **3**, Bag = **1**.
2. `groupingBy(Sale::region, summingLong(Sale::amountCents))`: North = **20_000**, South = **32_000**.
3. `partitioningBy(s -> s.amountCents() >= 10_000, counting())`: true = **2**, false = **4**.
4. `groupingBy(Sale::region, groupingBy(Sale::channel, summingLong(...)))`: North/WEB = **17_000**, North/STORE = **3_000**, South/WEB = **28_000**, South/STORE = **4_000**.
5. `groupingBy(Sale::channel, filtering(s -> s.amountCents() >= 20_000, toList()))` must still have key `STORE` with an empty List.

Checklist before using collectors in production:

- **Choose the right split:** multiple keys → `groupingBy`; binary condition → `partitioningBy`.
- **Keep output data minimal:** need original elements → `toList`; need only metrics → `counting`/`summingLong`/`summarizingLong`.
- **Separate transformation kinds:** `mapping` produces one new element; `flatMapping` produces zero or more elements; `filtering` filters elements **after group assignment**.
- **Design Map type and order:** if key order matters, specify `mapFactory`; do not rely on the default implementation.
- **Handle nulls/empty groups:** classifiers should not return null; distinguish absent groups from existing groups whose elements failed downstream `filtering`.
- **Model multi-level reports intentionally:** nest `groupingBy` judiciously; use records for summary values or composite keys when structures get complex.
- **Control mutability:** do not assume `Collectors.toList()` is always mutable; if an unmodifiable snapshot is required, create it with an explicit API.
- **Use exact arithmetic:** for money, use `BigDecimal` or smallest units, checking value ranges and rounding.
- **Keep collectors side-effect-free:** avoid mutating external state or assuming execution order, especially in parallel.
- **Measure before optimizing:** `groupingByConcurrent` is only an option when order does not matter and benchmarks confirm a benefit.

## Official References

- [`Collectors` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html) — `groupingBy`, `partitioningBy`, `mapping`, `flatMapping`, `filtering`, `reducing`, `teeing`, and statistical collectors.
- [`Collector<T,A,R>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collector.html) — supplier/accumulator/combiner/finisher, characteristics, and parallel requirements.
- [`Stream<T>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — `collect` terminal operation, `toList()`, and pipeline consumption rules.
- [`java.util.stream` package — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html) — pipelines, encounter order, and concurrent reduction.
- [`LongSummaryStatistics` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/LongSummaryStatistics.html) — count/sum/min/max/average statistics.
- [`Map` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html) — Map contracts and `Map.copyOf`.
