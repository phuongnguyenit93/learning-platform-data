# groupingBy and Downstream Collectors

In the Java Stream API, `Collectors.groupingBy` splits elements into multiple groups based on a **classification key** (*classifier*). Yet in real systems, "grouping data" is rarely the final step: we also want to **count elements**, **sum revenue**, **collect a list of IDs**, **pick the largest item**, or **produce a per-group report**. That is the role of a **downstream collector** — a collector executed on the elements belonging to **each individual group**.

This lesson belongs to the **Collector** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We will connect `groupingBy` with higher-order functions, composition, immutable data, callback purity, and the trade-offs when moving from loops mutating a `Map` to declarative Stream aggregations.

After this lesson, you can:

- Read and explain the three primary forms of `Collectors.groupingBy`.
- Distinguish **classifier** (decides the group key) from **downstream** (decides the result within each group).
- Use `counting`, `summingLong`, `mapping`, `filtering`, `flatMapping`, `maxBy`, `collectingAndThen`, `teeing`, and nested `groupingBy`.
- Understand when filtering **before** `groupingBy` differs from filtering **inside downstream**.
- Control key ordering, immutability, and collector behavior when using parallel streams.
- Avoid bugs involving `null` keys, shared state, numeric overflow, rounding, and guarantees the API does not provide.

## 1. Problem: Grouping Orders by Category

Suppose each order has an ID, category, status, and amount. We want a report by product category.

```java
enum Status {
    PAID, PENDING, CANCELLED
}

record Order(
        String id,
        String category,
        Status status,
        long amountVnd
) {}

List<Order> orders = List.of(
        new Order("O1", "BOOK", Status.PAID,      150_000),
        new Order("O2", "BOOK", Status.PAID,      100_000),
        new Order("O3", "BOOK", Status.PENDING,    50_000),
        new Order("O4", "TECH", Status.PAID,      400_000),
        new Order("O5", "TECH", Status.CANCELLED,  20_000),
        new Order("O6", "FOOD", Status.PENDING,    80_000),
        new Order("O7", "FOOD", Status.PAID,      120_000),
        new Order("O8", "TOYS", Status.PENDING,    70_000)
);
```

First, simply group orders with the same category:

```java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

Map<String, List<Order>> ordersByCategory = orders.stream()
        .collect(Collectors.groupingBy(Order::category));
```

In terms of content, the result contains:

| Category key | Order list |
| --- | --- |
| `BOOK` | `O1, O2, O3` |
| `FOOD` | `O6, O7` |
| `TECH` | `O4, O5` |
| `TOYS` | `O8` |

**Note:** the table displays keys in alphabetical order for readability; `groupingBy(classifier)` **does not guarantee iteration order of the `Map`'s keys**. Do not infer from a single console printout that keys always follow insertion or alphabetical order.

When you need to count orders instead of keeping `Order` lists, you do not have to group first and iterate over each list. You just swap **the collector inside each group**.

## 2. Mental Model: Classifier Outside, Downstream Inside

You can think of `groupingBy` as answering two questions:

1. **Which group does an element belong to?** Decided by the classifier function of type `Function<? super T, ? extends K>`.
2. **What are the elements inside each group aggregated into?** Decided by the downstream collector.

```mermaid
flowchart TD
    A["Stream<Order>"] --> B["classifier: Order::category"]
    B --> C["Group BOOK"]
    B --> D["Group FOOD"]
    B --> E["Group TECH"]
    B --> F["Group TOYS"]
    C --> G["separate downstream for BOOK"]
    D --> H["separate downstream for FOOD"]
    E --> I["separate downstream for TECH"]
    F --> J["separate downstream for TOYS"]
    G --> K["Map<Category, Result>"]
    H --> K
    I --> K
    J --> K
```

Conceptual shape:

```text
Stream<T>
   → classifier: T → K
   → split elements by K
   → downstream: multiple T in each K → D
   → Map<K, D>
```

Here `D` **does not have to be `List<T>`**. It can be `Long`, `Set<String>`, `Optional<Order>`, a summary record, or a nested `Map`.

Example:

```java
Map<String, Long> countsByCategory = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));
```

The result type changes from `Map<String, List<Order>>` to `Map<String, Long>`:

```text
BOOK → 3
FOOD → 2
TECH → 2
TOYS → 1
```

`Order::category` still only handles **determining the group**. `Collectors.counting()` determines **how each group is aggregated**. Separating these two responsibilities is the core value of downstream collectors.

## 3. Three Primary Overloads of groupingBy

`Collectors.groupingBy` has three common forms:

| Call | Purpose | Result |
| --- | --- | --- |
| `groupingBy(classifier)` | Group into default lists | `Map<K, List<T>>` |
| `groupingBy(classifier, downstream)` | Choose collection operation per group | `Map<K, D>` |
| `groupingBy(classifier, mapFactory, downstream)` | Choose `Map` implementation and collection operation | `M extends Map<K, D>` |

Simplified generic signatures for clarity:

```java
// Form 1: List<T> per group.
groupingBy(Function<? super T, ? extends K> classifier)

// Form 2: downstream determines type D.
groupingBy(
    Function<? super T, ? extends K> classifier,
    Collector<? super T, A, D> downstream
)

// Form 3: specifies how to construct the Map holding groups.
groupingBy(
    Function<? super T, ? extends K> classifier,
    Supplier<M> mapFactory,
    Collector<? super T, A, D> downstream
)
```

These are **illustrative signatures omitting method-level generic parameters**, not verbatim compilable Java declarations. In the JDK, collectors define how to create accumulation state, accept elements, merge states, and produce results.

### 3.1. Default Form Equals Downstream toList

In ordinary use:

```java
Collectors.groupingBy(Order::category)
```

is semantically equivalent to:

```java
Collectors.groupingBy(
        Order::category,
        Collectors.toList()
)
```

Both collect each category's orders into a list. However, **`Collectors.toList()` does not guarantee the concrete class, mutability, or thread-safety of the resulting lists**. Do not rely on one JDK returning `ArrayList` as a business contract.

### 3.2. Selecting Key Iteration Order via mapFactory

If a report needs category keys in alphabetical order:

```java
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

Map<String, Long> sortedCounts = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                TreeMap::new,
                Collectors.counting()
        ));

System.out.println(sortedCounts);
// {BOOK=3, FOOD=2, TECH=2, TOYS=1}
```

`TreeMap::new` specifies a map structure ordered by key. If **key insertion order** is wanted during sequential collection, `LinkedHashMap::new` can be considered; yet first-seen key order is not necessarily a stable business rule if sources or processing modes change. When order matters, define the criterion explicitly.

`mapFactory` only determines **the outer map structure**. It does not automatically guarantee elements inside each group are sorted by any attribute; to achieve that, the downstream or a subsequent step must specify sorting.

## 4. counting: Counting Elements Within Each Group

`counting()` is a simple downstream collector:

```java
Map<String, Long> numberOfOrders = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));

System.out.println(numberOfOrders.get("BOOK")); // 3
System.out.println(numberOfOrders.get("TOYS")); // 1
```

Distinguish:

- `orders.stream().count()` counts **the entire Stream**, returning a `long`.
- `groupingBy(Order::category, counting())` counts **within each group**, returning `Map<String, Long>`.

`Long` appears because `counting()` returns an aggregated `Long` (boxed from `long`).

Do not express "order count per category" by building lists and calling `size()` on each list if you only needed counts in the first place. Using `counting` makes the output contract clearer and avoids retaining all element references in group lists.

## 5. summingLong and Statistical Collectors

Need total amount per category:

```java
Map<String, Long> totalAmountByCategory = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.summingLong(Order::amountVnd)
        ));
```

Sum across **all statuses**:

| Category | Total amount of all orders (VND) |
| --- | ---: |
| BOOK | 300.000 |
| FOOD | 200.000 |
| TECH | 420.000 |
| TOYS | 70.000 |

Note that this is **total order data value**, not **collected revenue**. If only `PAID` status counts as revenue, an appropriate filter condition is needed.

Besides `summingLong`, there is also:

```java
import java.util.LongSummaryStatistics;

Map<String, LongSummaryStatistics> stats = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.summarizingLong(Order::amountVnd)
        ));

LongSummaryStatistics bookStats = stats.get("BOOK");

System.out.println(bookStats.getCount()); // 3
System.out.println(bookStats.getSum());   // 300000
System.out.println(bookStats.getMin());   // 50000
System.out.println(bookStats.getMax());   // 150000
```

`summarizingLong` gathers `count`, `sum`, `min`, `max`, `average`. `LongSummaryStatistics` carries mutable accumulation state, so it is not a deeply immutable record. If an API must publish an immutable snapshot, convert the result into a domain value type.

**Limitation:** `summingLong` and statistics use `long`; sums can overflow if the data domain exceeds representation bounds. For money, interest, or complex taxes, define units and rounding rules, possibly using `BigDecimal` and a suitable collector instead of defaulting to `double`.

## 6. mapping: Changing Element Type Inside Each Group

Suppose we do not want to store the entire `Order` and only need a list of **order IDs** per category.

```java
Map<String, List<String>> idsByCategory = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.mapping(
                        Order::id,
                        Collectors.toList()
                )
        ));
```

Reading from outside in:

1. `Order::category` classifies `Order` into a category.
2. Within each category, `Order::id` transforms an `Order` into a `String`.
3. `toList()` collects each category's `String` values into a list.

Semantically equivalent values:

```text
BOOK → [O1, O2, O3]
FOOD → [O6, O7]
TECH → [O4, O5]
TOYS → [O8]
```

A variant taking unique IDs:

```java
import java.util.Set;

Map<String, Set<String>> distinctIds = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.mapping(
                        Order::id,
                        Collectors.toSet()
                )
        ));
```

`toSet()` does not promise iteration order or a concrete implementation class. If encounter order must be preserved in an ordered sequential pipeline, choose `toCollection(LinkedHashSet::new)`; if output lists must follow a business order, sort explicitly by the required criterion instead of relying on `Set` order.

**Distinguish `Stream.map` from downstream `mapping`:**

```java
// map outside: changes the whole Stream before grouping.
// After this step, category is lost if only String ID is kept.
// orders.stream().map(Order::id).collect(groupingBy(...))

// mapping inside group: classifier can still read Order.
orders.stream().collect(
        Collectors.groupingBy(
                Order::category,
                Collectors.mapping(Order::id, Collectors.toList())
        )
);
```

Placing `mapping` as a downstream is especially useful when group keys are computed from the original record while each group's result needs a **different type**.

## 7. filtering: Filtering Inside Each Group vs. Filtering Before Grouping

This distinction must be understood carefully.

We need a list of **paid** order IDs per category.

### 7.1. Filtering Before groupingBy

```java
Map<String, List<String>> paidOnlyCategories = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.mapping(
                        Order::id,
                        Collectors.toList()
                )
        ));
```

Here, non-`PAID` elements are discarded **before grouping**. Category `TOYS` only has a `PENDING` order, so it **does not appear in the map**.

### 7.2. Filtering Using Downstream filtering

```java
Map<String, List<String>> paidIdsIncludingEmptyGroups =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.filtering(
                        order -> order.status() == Status.PAID,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList()
                        )
                )
        ));
```

Then:

| Category | Paid order IDs |
| --- | --- |
| BOOK | `[O1, O2]` |
| FOOD | `[O7]` |
| TECH | `[O4]` |
| TOYS | `[]` |

Because **the classifier still sees O8 and creates group TOYS before downstream filters**, this group stays in the map even though zero elements pass `filtering`.

The difference:

| Filter before grouping | `filtering` in downstream |
| --- | --- |
| Does not create a group if all its elements are excluded beforehand | Preserves groups encountered by classifier; downstream may yield an empty result |
| Suitable when only groups with matching elements are wanted | Suitable when the report must retain all categories present in the source |
| Fewer elements flow through `groupingBy` | Every element still gets classified before downstream filtering |

**Important limitation:** downstream `filtering` does not create groups for a category **completely absent from the source**. If a report must always include all preconfigured categories, populate missing keys after collection or design a separate category source.

## 8. flatMapping: Flattening Sub-Elements Within Each Group

Each product can have multiple tags. We want to gather all tags by category:

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

record Product(
        String category,
        List<String> tags
) {}

List<Product> products = List.of(
        new Product("BOOK", List.of("learning", "java")),
        new Product("BOOK", List.of("java", "beginner")),
        new Product("TECH", List.of("hardware"))
);

Map<String, Set<String>> tagsByCategory = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                Collectors.flatMapping(
                        product -> product.tags().stream(),
                        Collectors.toSet()
                )
        ));
```

Set-theoretic result:

```text
BOOK → {learning, java, beginner}
TECH → {hardware}
```

Do not treat the display order of `Set` as a guarantee. `flatMapping` takes a function mapping **one element to a sub-Stream**, and feeds every value from that sub-Stream into the next downstream collector.

Distinguish two cases:

- `mapping(Product::tags, toList())` produces `List<List<String>>` per category.
- `flatMapping(p -> p.tags().stream(), toSet())` produces `Set<String>` without nested list layers.

If the method creating sub-Streams opens I/O resources, consider resource lifecycles. The example above uses `List.stream()`, so there are no external resources to close.

## 9. Nested groupingBy: Two Levels of Classification

Sometimes a report is needed **by category and then by status**. This is multi-dimensional grouping:

```java
Map<String, Map<Status, Long>> byCategoryAndStatus =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.groupingBy(
                        Order::status,
                        Collectors.counting()
                )
        ));
```

Example partial result:

```text
BOOK → {PAID=2, PENDING=1}
FOOD → {PAID=1, PENDING=1}
TECH → {PAID=1, CANCELLED=1}
TOYS → {PENDING=1}
```

Reading from outside in:

1. Outer level creates groups by `category`.
2. For each category group, downstream groups again by `status`.
3. For each (`category`, `status`) key pair, innermost downstream counts orders.

Note there is **no `CANCELLED` key inside the BOOK group** when no matching order exists; `groupingBy` does not automatically create groups for enum values that never appeared.

If every status needs a count even when `0`, build a final report from `Status.values()` using `getOrDefault` or design an appropriate result structure.

Nested `groupingBy` makes the type `Map<K1, Map<K2, D>>` longer, yet accurately expresses multi-dimensional problems. For presentation or complex APIs, you can convert the nested map into a report record type rather than coupling every layer to map structures.

## 10. maxBy/minBy: Picking a Representative Element for Each Group

A report wants **the order with the largest amount** in each category:

```java
import java.util.Comparator;
import java.util.Optional;

Map<String, Optional<Order>> largestOrderByCategory =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.maxBy(
                        Comparator.comparingLong(Order::amountVnd)
                )
        ));
```

`maxBy` returns `Optional<Order>` per group per the downstream contract. With default `groupingBy`, a group is created only when an element exists, so encountered groups are typically non-empty. Still, **`Optional` must be handled properly**; especially if combined with `filtering` causing a group to become empty, `maxBy` can return `Optional.empty()`.

If two orders have equal amounts, add a tie-breaker when business rules require deterministic results:

```java
Comparator<Order> byAmountThenId =
        Comparator.comparingLong(Order::amountVnd)
                  .thenComparing(Order::id);

Map<String, Optional<Order>> chosen = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.maxBy(byAmountThenId)
        ));
```

`maxBy` selects an order by comparator without knowing what "best order" means on its own. The selection criterion is a **business rule** that should be named and tested if significant.

## 11. collectingAndThen: Finalizing the Downstream Result

Sometimes a downstream's result must be **transformed upon completion**. `collectingAndThen(downstream, finisher)` does this:

```java
Map<String, List<String>> immutableIdsByCategory =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.collectingAndThen(
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList()
                        ),
                        List::copyOf
                )
        ));
```

Here:

1. `mapping` extracts IDs from orders in the group.
2. `toList` gathers IDs into a list.
3. `List.copyOf` builds an **unmodifiable** list from the group's result.

The final lists are snapshots of immutable `String` references, fitting value-oriented data design. `List.copyOf` does not deep-copy mutable objects if `String` were replaced by another type.

**The outer `Map` itself is not yet guaranteed immutable** just because its values are unmodifiable lists. If a snapshot of the entire report is needed, apply `Map.copyOf(immutableIdsByCategory)` at the outer boundary, provided special key iteration order does not need preservation. `Map.copyOf` does not promise to preserve iteration order from `TreeMap` or `LinkedHashMap`.

Also, `List.copyOf` rejects `null` elements. In the example, order IDs are assumed non-null after input validation.

## 12. teeing: Producing a Multi-Metric Report in One Collection

For a business report, we may want **both order count and paid-order revenue** for each category.

Java 12+ provides `Collectors.teeing` to feed the same stream of elements into **two downstream collectors**, then merge the two results using a function:

```java
record CategorySummary(
        long orderCount,
        long paidRevenueVnd
) {}
```

Diagram:

```mermaid
flowchart TD
    A["Orders of one category"] --> B["teeing"]
    B --> C["counting: all orders"]
    B --> D["filtering PAID → summingLong"]
    C --> E["CategorySummary"]
    D --> E
```

Composition:

```java
Map<String, CategorySummary> summaryByCategory =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.teeing(
                        Collectors.counting(),
                        Collectors.filtering(
                                order -> order.status() == Status.PAID,
                                Collectors.summingLong(Order::amountVnd)
                        ),
                        CategorySummary::new
                )
        ));
```

Generated data:

| Category | Orders (all statuses) | Revenue from PAID orders (VND) |
| --- | ---: | ---: |
| BOOK | 3 | 250.000 |
| FOOD | 2 | 120.000 |
| TECH | 2 | 400.000 |
| TOYS | 1 | 0 |

Notice that group TOYS still has `orderCount = 1` despite having no paid orders; downstream `filtering` feeds `0` into `summingLong`'s result for that group.

`teeing` is useful when **two independent aggregations over the same group elements** must be combined into one meaningful object. As the number of metrics grows, avoid nesting `teeing` endlessly if readability suffers. Consider a dedicated collector or a domain accumulator with explicit invariants, contracts, and tests.

**Note:** In the example, the name `paidRevenueVnd` assumes `PAID` status corresponds to recognizable revenue. Real accounting rules may require subtracting refunds, taxes, fees, or using different recognition timing; design according to real requirements.

## 13. Complete Java 17 Program

The snippet below combines the learned techniques into a standalone program. Save as `GroupingByDownstreamDemo.java` and run in a Java 17+ environment.

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupingByDownstreamDemo {

    enum Status { PAID, PENDING, CANCELLED }

    record Order(
            String id,
            String category,
            Status status,
            long amountVnd
    ) {}

    record CategorySummary(
            long orderCount,
            long paidRevenueVnd
    ) {}

    static boolean isPaid(Order order) {
        return order.status() == Status.PAID;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O1", "BOOK", Status.PAID,      150_000),
                new Order("O2", "BOOK", Status.PAID,      100_000),
                new Order("O3", "BOOK", Status.PENDING,    50_000),
                new Order("O4", "TECH", Status.PAID,      400_000),
                new Order("O5", "TECH", Status.CANCELLED,  20_000),
                new Order("O6", "FOOD", Status.PENDING,    80_000),
                new Order("O7", "FOOD", Status.PAID,      120_000),
                new Order("O8", "TOYS", Status.PENDING,    70_000)
        );

        // 1. Count all orders per category.
        Map<String, Long> counts = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::category,
                        TreeMap::new,
                        Collectors.counting()
                ));

        // 2. Keep all categories, but collect only PAID order IDs.
        Map<String, List<String>> paidIds = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::category,
                        TreeMap::new,
                        Collectors.filtering(
                                GroupingByDownstreamDemo::isPaid,
                                Collectors.mapping(
                                        Order::id,
                                        Collectors.toList()
                                )
                        )
                ));

        // 3. Two metrics per group, then build an immutable record.
        Map<String, CategorySummary> summaries = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::category,
                        TreeMap::new,
                        Collectors.teeing(
                                Collectors.counting(),
                                Collectors.filtering(
                                        GroupingByDownstreamDemo::isPaid,
                                        Collectors.summingLong(
                                                Order::amountVnd
                                        )
                                ),
                                CategorySummary::new
                        )
                ));

        System.out.println("Counts = " + counts);
        System.out.println("Paid IDs = " + paidIds);
        System.out.println("TOYS = " + summaries.get("TOYS"));
        System.out.println("BOOK = " + summaries.get("BOOK"));
    }
}
```

Expected output:

```text
Counts = {BOOK=3, FOOD=2, TECH=2, TOYS=1}
Paid IDs = {BOOK=[O1, O2], FOOD=[O7], TECH=[O4], TOYS=[]}
TOYS = CategorySummary[orderCount=1, paidRevenueVnd=0]
BOOK = CategorySummary[orderCount=3, paidRevenueVnd=250000]
```

These are **three independent computations** on the same `List<Order>`; each call to `orders.stream()` creates a fresh Stream. Never reuse a consumed Stream.

In this code, `TreeMap::new` makes key iteration order predictable alphabetically. ID lists in the example come from a sequential `List` source; if switching to parallel or changing collector types, always rely on appropriate encounter-order contracts rather than accidental console output.

## 14. How Does `groupingBy` Differ from `partitioningBy`?

`partitioningBy(Predicate<T>, downstream)` splits data into **two boolean groups** based on a condition:

```java
Map<Boolean, Long> byPaymentState = orders.stream()
        .collect(Collectors.partitioningBy(
                order -> order.status() == Status.PAID,
                Collectors.counting()
        ));

System.out.println(byPaymentState.get(true));  // 4
System.out.println(byPaymentState.get(false)); // 4
```

Key differences:

| `groupingBy` | `partitioningBy` |
| --- | --- |
| Keys decided by classifier, can have many values | Keys have type `Boolean`: `true` and `false` |
| Creates a group only when an element produces that key | Result always has both `true` and `false` keys, even if one side is empty |
| Fits classifying by category, status, region | Fits splitting by a true/false condition |
| Can be nested multi-dimensionally | Can use downstream to aggregate both sides |

If you only need to separate "paid orders" and "unpaid orders", `partitioningBy` expresses the intent directly. If grouping across three statuses `PAID`, `PENDING`, `CANCELLED`, `groupingBy(Order::status, downstream)` is more appropriate.

## 15. Purity, Mutable Accumulators, and Parallel Streams

A Collector can use **internal mutable state** to accumulate data. That does not conflict with functional design as long as the state is managed under the collector contract and never leaks into user callbacks. Keep **classifiers** and mapper/predicate functions pure, avoiding mutating the source or shared state.

Pattern to avoid:

```java
import java.util.HashMap;

Map<String, Long> externalCounts = new HashMap<>();

// Unsafe when running in parallel, and mixes side effects into the pipeline.
orders.parallelStream().forEach(order ->
        externalCounts.merge(order.category(), 1L, Long::sum)
);
```

`HashMap` is not safe for concurrent writes from multiple threads. Even if replaced by `ConcurrentHashMap`, the business logic still relies on **an external mutable result variable**, making composition and testing harder.

Preferred expression:

```java
Map<String, Long> safeCounts = orders.parallelStream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));
```

The Collector coordinates accumulation and merging of partial results per contract. Ordinary `groupingBy` **is not a concurrent collector**: in parallel mode, it may need to merge intermediate maps, which can be costly with many groups.

If the problem suits parallel grouping without needing encounter order, consider:

```java
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Long> concurrentCounts =
        orders.parallelStream()
              .collect(Collectors.groupingByConcurrent(
                      Order::category,
                      Collectors.counting()
              ));
```

`groupingByConcurrent` is a concurrent, unordered collector returning `ConcurrentMap`. That does not mean the resulting `Map` will have stable key order, or that element lists inside each group will preserve encounter order when using downstream `toList`.

**Important:** Do not share a mutable `ArrayList` or `HashMap` across parallel callbacks expecting `groupingByConcurrent` to fix it. Use appropriate collectors and avoid side effects in classifiers and downstream mappers/predicates.

### 15.1. There Is No Default "Parallel Is Faster" Rule

Performance depends on element count, key distribution, classifier cost, group count, downstream characteristics, and map merge costs. With small data or a few heavily populated groups, coordination overhead can outweigh benefits.

When optimizing, verify whether ordering and sequential dependencies are genuinely optional, then **measure with representative data**. Do not enable `parallelStream` merely because the Stream API supports it.

## 16. Error Boundaries and Data Invariants

### 16.1. Classifier Must Not Return Null

In standard `Collectors.groupingBy` implementations, a `null` key returned by the classifier is rejected with `NullPointerException`. Do not assume that because `HashMap` allows a null key, `groupingBy` must accept one too.

```java
// Avoid if Order.category() can be null:
// groupingBy(Order::category)
```

If business rules permit unclassified records, define an explicit policy:

```java
Map<String, Long> withUnknownCategory = orders.stream()
        .collect(Collectors.groupingBy(
                order -> order.category() == null
                        ? "UNKNOWN"
                        : order.category(),
                Collectors.counting()
        ));
```

Choosing `"UNKNOWN"` is just an example; in a real application ensure it cannot collide with a valid category, or use a key type like an enum/record to represent absence.

### 16.2. Downstream Does Not Automatically Validate Data

`summingLong(Order::amountVnd)` does not check negative amounts, overflow, payment status, or currency types. Those invariants must be enforced at data-creation boundaries or inside an aggregation with an appropriate contract.

If `status`, `id`, or `category` comes from unvalidated JSON, parse and validate before grouping. Java `record` prevents fields from being reassigned after construction, yet does not automatically enforce business rules or deep immutability of components.

### 16.3. Do Not Mutate Group Keys During Collection

If a classifier reads a mutable property that another thread can modify during processing, an element may be placed into an unexpected group. Prefer **immutable snapshots** before running the pipeline or coordinate clear data ownership.

### 16.4. Empty Group and Non-Existent Group Are Two Different States

A Map lacking `"TOYS"` differs from a map containing `"TOYS" → []` or `"TOYS" → 0L`. This distinction matters in reports:

- Missing key may mean **the source never contained that category**.
- Key with an empty list may mean **the category appeared, yet no orders passed the downstream filter**.
- Key with sum `0` may mean **the group existed, yet the aggregated value is 0**.

Do not use `getOrDefault` to hide all three cases if business logic must distinguish them.

## 17. Common Mistakes

**"groupingBy always returns Map<K, List<T>>."** Only the overload without a downstream returns default lists. With a downstream, values can be `Long`, `Set`, `Optional`, `Map`, or a report type.

**"Downstream mapping and map at the start of the pipeline are always identical."** Not necessarily. An outer mapper can drop data needed by the classifier; downstream mapping runs inside groups while keeping the classifier on the original element.

**"Filtering before groupingBy equals downstream filtering."** They differ in whether a group whose elements are all filtered out **disappears** or **remains with an empty result**.

**"Collectors.toList() always returns a mutable ArrayList."** The API guarantees neither list class nor mutability. If specific properties are needed, choose a collector or finisher expressing that intent explicitly.

**"Default Map always preserves category order."** There is no key-order guarantee. Use a `mapFactory` like `TreeMap::new` if deterministic key ordering is required.

**"List.copyOf in downstream makes the entire Map immutable."** It only creates unmodifiable lists inside each value; the outer map still needs its own immutability boundary if promised.

**"groupingBy automatically creates all statuses or categories."** No. It only creates groups for keys encountered by the classifier. Default keys require an initialization/backfill rule.

**"groupingBy allows null keys because HashMap does."** Do not assume that. Proactively handle missing keys or invalid inputs.

**"groupingByConcurrent preserves List order in parallel."** No. The concurrent collector is unordered; use only when ordering is not a business requirement.

**"Downstream can write directly to external state in parallel."** Do not do this. Let the collector manage accumulation state, keeping callbacks pure or under an explicit concurrency contract.

**"summingLong is always safe for money."** No. `long` can overflow and it does not handle rounding rules, refunds, or taxes.

## 18. Practice Exercises

### Exercise 1 — Reading Result Types

Given:

```java
Map<String, Long> a = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));

Map<String, List<String>> b = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.mapping(Order::id, Collectors.toList())
        ));
```

Explain why the two `groupingBy` calls use **the same classifier** yet have **two different value types**. Propose variable names reflecting each result's meaning.

### Exercise 2 — Filter Before or Filter After?

From the order dataset at the start of the lesson, produce:

1. A Map containing only categories with **at least one PAID order**.
2. A Map containing **all encountered categories**, each value being the list of PAID order IDs, including empty lists.

**Hint:** (1) use Stream `filter` before `groupingBy`; (2) use `Collectors.filtering` nested inside `groupingBy`. Category `TOYS` is absent in (1) yet has value `[]` in (2).

### Exercise 3 — Two-Dimensional Report

Write a collector returning `Map<String, Map<Status, Long>>` to count orders by category and then by status. Predict the result for group BOOK. Explain why absent statuses do not automatically get a `0` key.

**Hint:** `groupingBy(Order::category, groupingBy(Order::status, counting()))`. BOOK has `PAID=2` and `PENDING=1`.

### Exercise 4 — Ordered List of IDs

Requirement: return a list of order IDs for each category, with **keys in alphabetical order** and **IDs inside each group in alphabetical order**, regardless of input order. Where do you use `TreeMap::new` and how do you sort the IDs? You may use `collectingAndThen(mapping(..., toList()), list -> list.stream().sorted().toList())`, or design the downstream using an appropriate ordered structure.

### Exercise 5 — Creating an Immutable Report

From `groupingBy(Order::category, mapping(Order::id, toList()))`, build a report snapshot where callers cannot mutate the map or the ID lists. State the difference between `List.copyOf` for values and `Map.copyOf` for the outer map. If alphabetical key order is required, propose how to freeze a `TreeMap` via a copy and unmodifiable view.

### Exercise 6 — Choosing Downstream Collectors by Need

You need the following reports: order count per category, PAID revenue, unique IDs, largest order, and `count/sum/min/max` stats. Match each with the right downstream from `counting`, `filtering` + `summingLong`, `mapping` + `toSet`, `maxBy`, `summarizingLong`. State the corresponding Java return types.

### Exercise 7 — Checking Parallel Limits

A team proposes replacing all `groupingBy` with `groupingByConcurrent` because "Parallel Streams are always faster". Analyze the acceptable conditions: order unnecessary, pure classifier, callbacks never mutate shared state, sufficiently large data, and benchmarked. Give a business requirement where encounter order **should not** be abandoned.

### Self-Check Question

**If using `groupingBy(classifier, filtering(predicate, toList()))` and every element of a key fails the predicate, does that key exist?**

**Yes**, if the classifier encountered at least one element for that key: downstream creates an empty list for that group. However, if the key never appeared in the source at all, `groupingBy` **does not add** that key.

## 19. Summary

`Collectors.groupingBy` solves the **"classify by which key?"** part; the downstream collector solves the **"compute what from each group's elements?"** part. These two pieces compose to count, sum, pick extrema, transform values, filter within groups, or build multi-level reports without manually writing `Map`-updating loops.

To apply them cleanly in functional style, keep classifiers and callbacks well-defined, prefer immutable inputs, understand the difference between **an empty group** and **a non-existent group**, and choose collectors matching ordering, immutability, and performance needs. Downstream collectors express **the structure of aggregation**, while the correctness of business policies and side effects still needs to be designed at the proper boundaries.
