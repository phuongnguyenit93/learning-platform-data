# Grouping with `groupingBy` and Downstream Collectors

## 1. Problem Statement and Learning Objectives

In the **DATA_PROCESSING** module, data pipelines typically begin with normalization, filtering, and transformation, and then **group** records to aggregate results. Using Java Collections and the Stream API, `Collectors.groupingBy(...)` solves problems such as: "How many orders are there per region?", "How much revenue does each product category bring in?", or "Which order IDs belong to each group?"

The key insight is that **`groupingBy` decides which group an element belongs to**, while the **downstream collector** decides **what each group accumulates and returns**. Understanding these two roles helps you design clean, strongly typed pipelines and avoid creating unnecessary intermediate lists.

After this lesson, you will be able to:

- Explain the roles of the *classifier* and *downstream collector* in `groupingBy`.
- Distinguish `groupingBy(classifier)` from `groupingBy(classifier, downstream)` and the `mapFactory` variant.
- Combine `counting`, `mapping`, `summingLong`, `summarizingLong`, `maxBy`, `filtering`, `flatMapping`, and nested `groupingBy`.
- Choose the right `Map<K, D>` result with respect to memory, ordering, correctness, and verifiability.

## 2. From Grouped Elements to Grouped Results

Consider a stream of orders. When passed only a classifier function, `groupingBy` defaults to gathering a **list of elements** per key:

```java
Map<String, List<Order>> ordersByRegion = orders.stream()
        .collect(Collectors.groupingBy(order -> order.region));
```

If you only need **order counts per region**, collecting a full `List<Order>` for each group is unnecessary:

```java
Map<String, Long> countByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                order -> order.region,
                Collectors.counting()
        ));
```

In this second example:

- `order -> order.region` is the **classifier**: it computes the `String` group key for each order.
- `Collectors.counting()` is the **downstream collector**: it counts the elements inside each group.
- The result is `Map<String, Long>`, differing from `Map<String, List<Order>>` in the first example.

```mermaid
flowchart LR
    A["Stream<Order>"] --> B["classifier: order.region"]
    B --> HN["Group HN"]
    B --> HCM["Group HCM"]
    B --> DN["Group DN"]
    HN --> C1["downstream: counting()"]
    HCM --> C2["downstream: counting()"]
    DN --> C3["downstream: counting()"]
    C1 --> R["Map<String, Long>"]
    C2 --> R
    C3 --> R
```

### Three Overloads to Remember

| Signature | Meaning | Typical Result Type |
| --- | --- | --- |
| `groupingBy(classifier)` | Groups elements; default downstream is equivalent to `toList()` | `Map<K, List<T>>` |
| `groupingBy(classifier, downstream)` | Groups elements and aggregates each group with downstream | `Map<K, D>` |
| `groupingBy(classifier, mapFactory, downstream)` | Specifies how to construct the outer `Map` holding groups | `M extends Map<K, D>` |

Here `T` is the input element type, `K` is the group key type, and `D` is the downstream result type. For instance, with `counting()`, `D = Long`; with `mapping(..., toSet())`, `D = Set<U>`.

**Note:** "downstream collector" refers to a collector **nested inside `groupingBy`**, not a second `collect()` call after the Stream has finished.

## 3. Runnable Example Dataset Compatible with Java 8

The following snippets use this order model. The entire illustration class compiles from **Java 8** onward; APIs introduced in Java 9 or later are noted explicitly where used.

```java
import java.util.*;
import java.util.stream.Collectors;

public class GroupingByDemo {
    static final class Order {
        final String id;
        final String region;
        final String category;
        final long amountVnd;
        final boolean paid;
        final List<String> tags;

        Order(String id, String region, String category,
              long amountVnd, boolean paid, List<String> tags) {
            this.id = id;
            this.region = region;
            this.category = category;
            this.amountVnd = amountVnd;
            this.paid = paid;
            this.tags = tags;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("A1", "HN",  "BOOK", 120_000, true,  Arrays.asList("sale", "vip")),
                new Order("A2", "HCM", "TECH", 400_000, false, Arrays.asList("new")),
                new Order("A3", "HN",  "TECH", 250_000, true,  Arrays.asList("vip")),
                new Order("A4", "HCM", "BOOK",  80_000, true,  Arrays.asList("sale")),
                new Order("A5", "HN",  "BOOK",  50_000, false, Arrays.asList("new")),
                new Order("A6", "DN",  "BOOK",  45_000, false, Arrays.asList("new"))
        );

        Map<String, Long> countByRegion = orders.stream()
                .collect(Collectors.groupingBy(
                        o -> o.region,
                        Collectors.counting()
                ));
        System.out.println(countByRegion); // Example: {HCM=2, DN=1, HN=3}
    }
}
```

The short snippets in the sections below assume they are placed **inside `main`**, after initializing the `orders` variable above. When adding snippets using `Stream`, `Optional`, or `LongSummaryStatistics`, add the corresponding imports; `java.util.*` already covers the required collection and statistics types.

From the sample data, the baseline reference results are:

| Region | Orders | Total Value All Orders (VND) | Paid Orders | Total Paid Value (VND) |
| --- | ---: | ---: | ---: | ---: |
| `HN` | 3 | 420,000 | 2 | 370,000 |
| `HCM` | 2 | 480,000 | 1 | 80,000 |
| `DN` | 1 | 45,000 | 0 | 0 |

Key iteration order of the default `HashMap` is **not guaranteed**. When verifying results, compare by keys and values rather than relying on the string order of `Map.toString()`.

## 4. Choosing a Downstream Collector by Aggregation Goal

### 4.1. Counting Elements with `counting()`

```java
Map<String, Long> counts = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.counting()
        ));

System.out.println(counts.get("HN"));  // 3
System.out.println(counts.get("HCM")); // 2
System.out.println(counts.get("DN"));  // 1
```

`counting()` returns `Long`, so the map type is `Map<String, Long>`. If you only need per-group counts, this uses less memory than `groupingBy(classifier)` followed by calling `size()` on each list.

### 4.2. Extracting an Element Property with `mapping()`

Instead of retaining full orders, collect only order IDs:

```java
Map<String, List<String>> idsByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.mapping(o -> o.id, Collectors.toList())
        ));

// HN -> [A1, A3, A5]; HCM -> [A2, A4]; DN -> [A6]
```

`mapping(mapper, downstream)` **transforms each element inside a group and forwards it** to the downstream collector. To collect unique product categories in alphabetical order:

```java
Map<String, Set<String>> categoriesByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.mapping(
                        o -> o.category,
                        Collectors.toCollection(TreeSet::new)
                )
        ));

// HN -> [BOOK, TECH]; HCM -> [BOOK, TECH]; DN -> [BOOK]
```

`toCollection(TreeSet::new)` ensures **values within each group** are sorted in natural order, whereas **group key** order still depends on the outer `Map` type.

### 4.3. Summing and Summarizing with `summingLong()` and `summarizingLong()`

```java
Map<String, Long> totalAmountByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.summingLong(o -> o.amountVnd)
        ));

System.out.println(totalAmountByRegion.get("HN")); // 420000
```

When you need several statistics at once, `summarizingLong()` returns a `LongSummaryStatistics` object containing `count`, `sum`, `min`, `max`, and `average`:

```java
Map<String, LongSummaryStatistics> statsByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.summarizingLong(o -> o.amountVnd)
        ));

LongSummaryStatistics hn = statsByRegion.get("HN");
System.out.println(hn.getCount());   // 3
System.out.println(hn.getSum());     // 420000
System.out.println(hn.getMin());     // 50000
System.out.println(hn.getMax());     // 250000
System.out.println(hn.getAverage()); // 140000.0
```

Here `amountVnd` is an integer in VND for illustration. In financial systems, choose an appropriate monetary representation (e.g., `BigDecimal` for decimal amounts) and guard against overflow when summing `long`.

### 4.4. Selecting the Maximum Element with `maxBy()`

```java
Map<String, Optional<Order>> highestOrderByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.maxBy(Comparator.comparingLong(o -> o.amountVnd))
        ));

highestOrderByRegion.get("HN")
        .ifPresent(order -> System.out.println(order.id)); // A3
```

Each group's value is `Optional<Order>` because `maxBy` may collect over an empty set. With plain `groupingBy`, each key is created by at least one element; however, when combined with downstream `filtering`, a group's downstream input can be empty. Avoid calling `get()` on `Optional` without checking first.

## 5. Two-Level Grouping with Nested `groupingBy`

The requirement "Count orders by **region**, then by **product category**" needs two classifiers:

```java
Map<String, Map<String, Long>> countByRegionAndCategory =
        orders.stream().collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.groupingBy(
                        o -> o.category,
                        Collectors.counting()
                )
        ));

System.out.println(countByRegionAndCategory.get("HN").get("BOOK")); // 2
System.out.println(countByRegionAndCategory.get("HN").get("TECH")); // 1
```

The resulting structure is:

```text
HN
  BOOK -> 2
  TECH -> 1
HCM
  BOOK -> 1
  TECH -> 1
DN
  BOOK -> 1
```

The stream is grouped by `region` at the outer level; inside each region, the downstream groups by `category` and counts. Nesting too many levels of `Map<K1, Map<K2, ...>>` hurts readability; consider a strongly typed composite key or a result DTO class for complex reports.

## 6. Filtering Outside vs. Filtering Inside Downstream: Different Key Sets

Suppose you only want to count **paid** orders. There are two valid approaches, but their result semantics differ.

**Approach A — Filter before grouping (Java 8+):**

```java
Map<String, Long> paidOnly = orders.stream()
        .filter(o -> o.paid)
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.counting()
        ));

// HN=2, HCM=1; no DN key
```

Group `DN` disappears completely because no order satisfies `paid`.

**Approach B — Group all orders, filter inside each group (Java 9+):**

```java
Map<String, Long> paidCountForEveryRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.filtering(
                        o -> o.paid,
                        Collectors.counting()
                )
        ));

// HN=2, HCM=1, DN=0
```

With `Collectors.filtering(predicate, downstream)`, the outer classifier sees **every** order and creates all groups; the predicate only decides which elements pass into the downstream collector. Hence `DN` still exists with `0L`.

| Goal | Choice |
| --- | --- |
| Only regions that have paid orders | `stream.filter(...).collect(groupingBy(...))` |
| Report every region present in input, even with 0 paid orders | `groupingBy(..., filtering(...))` |

Similarly, if you need paid revenue **while still showing every region**, combine:

```java
Map<String, Long> paidAmountForEveryRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.filtering(
                        o -> o.paid,
                        Collectors.summingLong(o -> o.amountVnd)
                )
        ));

// HN=370000, HCM=80000, DN=0
```

## 7. Flattening Multi-Valued Properties with `flatMapping()` (Java 9+)

Each order has a list of `tags`. Using `mapping(o -> o.tags, toList())` gives each group a `List<List<String>>`. To **combine all tags** and remove duplicates, use `flatMapping`:

```java
Map<String, Set<String>> tagsByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.flatMapping(
                        o -> o.tags.stream(),
                        Collectors.toCollection(TreeSet::new)
                )
        ));

// HN  -> [new, sale, vip]
// HCM -> [new, sale]
// DN  -> [new]
```

`flatMapping(mapper, downstream)` accepts a mapper returning a `Stream<U>`, extracts the `U` elements, and feeds them to the downstream collector. Substreams returned by the mapper are closed by `flatMapping` after processing. If a mapper opens I/O resources, you must still design resource ownership and read-error handling properly.

Difference:

- `mapping`: each `Order` produces **one value** (e.g., an order ID).
- `flatMapping`: each `Order` produces **zero or more values** (e.g., the order's tag list).

## 8. Customizing the Group Map with `mapFactory`

By default, `groupingBy` **does not guarantee the concrete `Map` type or key iteration order**. When a deliberate order is required, use the three-argument overload:

```java
Map<String, Long> byFirstAppearance = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                LinkedHashMap::new,
                Collectors.counting()
        ));
// On the sample sequential stream: keys appear in order HN, HCM, DN

Map<String, Long> byAlphabeticalRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                TreeMap::new,
                Collectors.counting()
        ));
// Keys sorted in natural order: DN, HCM, HN
```

`mapFactory` controls the **outer map's structure**. To sort **values inside each group**, choose an appropriate downstream such as `toCollection(TreeSet::new)` or sort after collecting. `TreeMap` by default requires comparable keys; for custom keys, pass an appropriate comparator when constructing the map.

## 9. Advanced Downstream Combinations and Read-Only Results

`Collectors.collectingAndThen(downstream, finisher)` runs a finishing step **after** each group's downstream collector finishes.

For example, returning per-region order ID lists that callers cannot add to or remove from:

```java
Map<String, List<String>> immutableIdsByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.collectingAndThen(
                        Collectors.mapping(o -> o.id, Collectors.toList()),
                        Collections::unmodifiableList
                )
        ));

// immutableIdsByRegion.get("HN").add("A7");
// -> UnsupportedOperationException
```

Note: `Collections.unmodifiableList(...)` creates an **unmodifiable view** over a list; this example is safe against additions/removals because the list was freshly created and never exposed elsewhere. If elements themselves are mutable objects, those elements do not automatically become immutable.

You can also use `Collectors.reducing(...)` or `Collectors.teeing(...)` (Java 12+) to compute multiple aggregations in one collection pass. However, when `counting`, `summingLong`, or `summarizingLong` already fits the need, they are usually clearer than a custom downstream.

## 10. Choosing Collectors and Complexity

| Problem | Recommended Downstream | Value `D` in `Map<K, D>` |
| --- | --- | --- |
| Keep all group elements | `toList()` | `List<T>` |
| Count elements | `counting()` | `Long` |
| Sum long integers | `summingLong(mapper)` | `Long` |
| Count, sum, min, max, average | `summarizingLong(mapper)` | `LongSummaryStatistics` |
| Extract one field | `mapping(mapper, toList())` | `List<U>` |
| Deduplicate values | `mapping(mapper, toSet())` | `Set<U>` |
| Find maximum element | `maxBy(comparator)` | `Optional<T>` |
| Count after filtering inside group | `filtering(predicate, counting())` | `Long` |
| Flatten a list per element | `flatMapping(mapper, toSet())` | `Set<U>` |
| Sub-group by another criterion | `groupingBy(otherClassifier, counting())` | `Map<K2, Long>` |

With `n` elements and `k` distinct group keys, if the classifier and accumulation step take constant time, running a sequential pipeline with hash structures typically takes expected time near `O(n)`:

- `groupingBy(..., counting())` retains summary state around `O(k)`.
- `groupingBy(..., toList())` retains references to all collected elements, around `O(n + k)`.
- If each group stores distinct value sets or multiple grouping levels, memory also depends on the number of distinct values/keys.

These are design estimates, not API speed guarantees. A key with **high cardinality** can make the aggregated map large even when using only `counting()`.

For **batch** processing, collecting all groups in memory must fit the input size. The Java Stream API does not turn `groupingBy` into time-windowed, long-lived stateful, or multi-machine distributed aggregation. **Real-time streaming** or distributed workloads require dedicated designs for windows, state, backpressure, data partitioning, and error handling.

## 11. Common Mistakes

### 11.1. Expecting the Classifier to Return a `null` Key

`Collectors.groupingBy(...)` rejects classifiers returning `null`, throwing `NullPointerException`. Normalize keys before grouping:

```java
Map<String, Long> countByNormalizedRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> (o.region == null || o.region.trim().isEmpty())
                        ? "UNKNOWN"
                        : o.region.trim().toUpperCase(Locale.ROOT),
                Collectors.counting()
        ));
```

Normalization also prevents `"HN"`, `" hn "`, and `"hn"` from splitting into three separate groups in real-world data.

### 11.2. Misinterpreting `0` vs. Absent Keys

With `filter` before grouping, a group with no valid elements has **no key** in the map. With downstream `filtering`, the key may exist with statistic `0`. Depending on reporting requirements, the two carry different meanings. When reading from a `Map`, `map.get(key)` may return `null`; `map.getOrDefault(key, 0L)` merely supplies a fallback value without adding the key to the map.

### 11.3. Assuming Results Always Have a Fixed Order

Do not rely on the order of a default `Map`, nor rely on `toSet()` to preserve element order. Use `LinkedHashMap`, `TreeMap`, `TreeSet`, or an explicit sort when deterministic ordering is required.

### 11.4. Mutating External State Inside a Classifier or Mapper

A classifier should be **deterministic and side-effect-free**. Incrementing an external counter or mutating `Order` inside `o -> o.region` makes pipelines hard to verify and breaks under parallel execution. Use downstream collectors to accumulate rather than manually updating a shared `HashMap` inside `forEach`.

### 11.5. Assuming `parallelStream()` Is Always Faster

`groupingBy` can run on parallel Streams, but merging sub-maps incurs overhead. `groupingByConcurrent` is another option suited for concurrent accumulation, yet it is **unordered** and must not be used when per-group element order matters. Benchmark on real data and verify both the collector and results before optimizing with parallelism.

### 11.6. Confusing `groupingBy` with `toMap` and `partitioningBy`

- `groupingBy`: multiple elements may share **the same key**; the downstream accumulates them into one group result.
- `toMap`: maps each element to a key–value pair; duplicate keys throw an exception in the overload without a merge function.
- `partitioningBy(predicate, downstream)`: splits into exactly **two boolean groups**, `true` / `false`; often cleaner than `groupingBy(o -> o.paid)` for a single true/false condition. The `partitioningBy` map always contains both keys even when one side has zero elements.

## 12. Workflow for Applying This in a Data Pipeline

Suppose you need an end-of-day report: paid revenue by region, where input regions may have mixed case/whitespace.

```java
Map<String, Long> paidRevenueByRegion = orders.stream()
        .filter(o -> o.paid)
        .collect(Collectors.groupingBy(
                o -> (o.region == null || o.region.trim().isEmpty())
                        ? "UNKNOWN"
                        : o.region.trim().toUpperCase(Locale.ROOT),
                Collectors.summingLong(o -> o.amountVnd)
        ));

System.out.println(paidRevenueByRegion.get("HN"));  // 370000
System.out.println(paidRevenueByRegion.get("HCM")); // 80000
System.out.println(paidRevenueByRegion.containsKey("DN")); // false
```

This pipeline executes every step: **filter** paid orders → **normalize group key** → **group** by region → **aggregate** revenue. If the report must display all regions with `0` revenue, move the paid condition into `Collectors.filtering(...)` as shown in Section 6.

When designing a real aggregation, answer these questions in order:

1. **What is the group key?** Define the classifier, normalization rules, and missing-data handling.
2. **What should each group return?** Choose `List`, count, sum, summary statistics, set, max element, or nested map.
3. **Filter before or inside the group?** Decide whether empty groups must appear with a default value.
4. **What ordering is needed?** Choose `mapFactory` for keys and an appropriate downstream for values.
5. **Does data fit in memory?** Prefer aggregated statistics over retaining all elements whenever possible.
6. **How will you verify it?** Reconcile results per key, including `0`-valued groups, `null` inputs, duplicate keys, and large totals.

**Key takeaway:** `groupingBy` answers **"which group does an element belong to?"**, while the downstream collector answers **"what result does each group produce?"**. Combining both properly expresses complex data aggregations clearly and verifiably using the Java Stream API.
