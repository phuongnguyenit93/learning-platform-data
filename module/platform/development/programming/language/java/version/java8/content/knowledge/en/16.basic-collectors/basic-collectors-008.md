# counting, summing, and averaging in Java Collectors

## 1. Lesson Goal

When processing data with Streams, three basic collector groups answer three common questions:

1. **`counting()`:** How many elements are there?
2. **`summingInt/Long/Double(mapper)`:** What is the sum of a numeric property across elements?
3. **`averagingInt/Long/Double(mapper)`:** What is the arithmetic mean of a numeric property?

They reside in `java.util.stream.Collectors` and are passed to the terminal operation `Stream.collect(...)`. All three groups remain standard APIs supported in modern Java and have existed since Java 8.

Business example: a list of orders has `quantity`, `revenue`, and `rating`. We can count orders, sum quantities, compute total revenue, and average ratings. When we want those metrics **per group**—such as by region—these collectors are especially useful as *downstream collectors* of `groupingBy`.

The difference from `Stream.count()` or `IntStream.sum()/average()` is that collectors can be **nested inside grouping operations** to compute metrics for each group, rather than producing only a single result for the entire stream.

## 2. API Table and Result Data Types

| Collector | Input Mapper | Result | Meaning |
| --- | --- | --- | --- |
| `Collectors.counting()` | No mapper needed | `Long` | Number of elements that passed the filter/transform steps before `collect`. |
| `Collectors.summingInt(mapper)` | `ToIntFunction<T>` | `Integer` | Sum of the `int` values produced by the mapper. |
| `Collectors.summingLong(mapper)` | `ToLongFunction<T>` | `Long` | Sum of the `long` values produced by the mapper. |
| `Collectors.summingDouble(mapper)` | `ToDoubleFunction<T>` | `Double` | Sum of the `double` values produced by the mapper. |
| `Collectors.averagingInt(mapper)` | `ToIntFunction<T>` | `Double` | Arithmetic mean of the `int` values. |
| `Collectors.averagingLong(mapper)` | `ToLongFunction<T>` | `Double` | Arithmetic mean of the `long` values. |
| `Collectors.averagingDouble(mapper)` | `ToDoubleFunction<T>` | `Double` | Arithmetic mean of the `double` values. |

**What is a mapper?** A mapper is a function turning an element of type `T` into a primitive numeric value, such as `Order::getQuantity` returning `int` or `Order::getRevenue` returning `long`. The collector applies the mapper to each incoming element and aggregates the resulting numbers.

**Notes on results:**

- `counting()` returns `Long`, not `Integer`. A `long` variable can receive this value via automatic unboxing.
- `summingInt` returns `Integer`, `summingLong` returns `Long`, and `summingDouble` returns `Double`.
- All three `averaging...` methods return `Double`, **even when the input values are `int` or `long`**. Do not declare the result variable as `int`.
- For an **empty stream**, `counting()` returns `0L`, `summingInt` returns `0`, `summingLong` returns `0L`, `summingDouble` returns `0.0`, and `averaging...` returns `0.0`.
- With `counting()`, each element remaining after `filter` counts as one unit. It does not automatically count distinct elements; if you want to count distinct values, place `distinct()` before the collector.

## 3. Example 1 — Counting, Summing, and Averaging on the Same List

Create file **CollectorBasicsDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public class CollectorBasicsDemo {
    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(10, 20, 30, 40);

        long count = numbers.stream()
            .collect(Collectors.counting());

        int sumInt = numbers.stream()
            .collect(Collectors.summingInt(Integer::intValue));

        long sumLong = numbers.stream()
            .collect(Collectors.summingLong(Integer::longValue));

        double sumDouble = numbers.stream()
            .collect(Collectors.summingDouble(Integer::doubleValue));

        double averageInt = numbers.stream()
            .collect(Collectors.averagingInt(Integer::intValue));

        double averageLong = numbers.stream()
            .collect(Collectors.averagingLong(Integer::longValue));

        double averageDouble = numbers.stream()
            .collect(Collectors.averagingDouble(Integer::doubleValue));

        System.out.println("count=" + count);
        System.out.println("summingInt=" + sumInt);
        System.out.println("summingLong=" + sumLong);
        System.out.println("summingDouble=" + sumDouble);
        System.out.println("averagingInt=" + averageInt);
        System.out.println("averagingLong=" + averageLong);
        System.out.println("averagingDouble=" + averageDouble);
    }
}
```

Run with JDK 17 or higher (the code uses only APIs already available in Java 8):

```bash
javac CollectorBasicsDemo.java
java CollectorBasicsDemo
```

Output:

```text
count=4
summingInt=100
summingLong=100
summingDouble=100.0
averagingInt=25.0
averagingLong=25.0
averagingDouble=25.0
```

Step-by-step explanation:

1. `counting()` counts four elements, so the result is `4L`.
2. With `summingInt(Integer::intValue)`, each `Integer` element yields its `int` value and they are summed: `10 + 20 + 30 + 40 = 100`.
3. `summingLong` and `summingDouble` likewise sum values converted by the mapper to `long` or `double`; the return types are `Long` and `Double` respectively.
4. The three `averaging...` collectors divide the corresponding sum by the count of processed elements: `100 / 4 = 25.0`.
5. Each call to `numbers.stream()` creates a **new stream**. You cannot reuse the same stream after it has executed the terminal operation `collect`.

For `List<Integer>`, `Integer::intValue` is the natural mapper. For lists of business objects, the mapper is usually a method reference like `Sale::getQuantity` or a lambda `sale -> sale.getQuantity()`.

## 4. counting(): What Does It Count, and When to Use It?

### 4.1. Counting After filter and distinct

Suppose a list contains statuses `["OPEN", "CLOSED", "OPEN", "OPEN"]`:

```java
// Illustrative snippet; statuses variable is defined here.
java.util.List<String> statuses =
    java.util.Arrays.asList("OPEN", "CLOSED", "OPEN", "OPEN");

long openCount = statuses.stream()
    .filter("OPEN"::equals)
    .collect(java.util.stream.Collectors.counting()); // 3

long distinctStatuses = statuses.stream()
    .distinct()
    .collect(java.util.stream.Collectors.counting()); // 2
```

After `filter`, only three `OPEN` elements reach the collector. After `distinct`, the stream has only two distinct values left, so `counting()` returns `2`. If the stream still contains `null`, `counting()` still counts `null` as an element; filtering or removing `null` must be specified separately.

### 4.2. Comparing counting() with Stream.count()

If you only need a count across the entire stream:

```java
// Illustrative snippet for the numbers variable in example 1.
long count = numbers.stream().count();
```

This is more direct and usually easier to read than `numbers.stream().collect(Collectors.counting())`. In particular, `Stream.count()` can exploit size metadata of the source and pipeline in some cases for optimization.

**Choose `Collectors.counting()` when it serves as a downstream collector of `groupingBy`, `partitioningBy`, or another composite collector**, such as counting orders in each region. This is the main reason `counting()` is so useful even though `Stream` already has `count()`.

## 5. summingInt, summingLong, summingDouble

All three `summing...` methods require a **mapper**; they do not automatically know which numeric field to extract from input objects.

- **`summingInt(Sale::getQuantity)`:** suitable when summing quantities whose total is guaranteed to stay within `int` range.
- **`summingLong(Sale::getRevenue)`:** suitable when revenue or cumulative quantities are modeled as `long`, especially when the sum may exceed `Integer.MAX_VALUE`.
- **`summingDouble(Sale::getRating)`:** suitable for real-valued measurements such as scores, temperatures, or quantities where floating-point error is acceptable.

The mapper must produce numeric values meaningful for aggregation. For example, if there are canceled orders, filter them out before `collect`, or encode the business rule in the mapper. Do not assume every record has valid data.

**A sum is not automatically exact monetary arithmetic.** The `double` type uses binary representation and suffers rounding errors. When decimal precision per accounting rules is required, use `BigDecimal` with `reduce(BigDecimal.ZERO, BigDecimal::add)` or a collector designed for `BigDecimal`; there is no built-in `Collectors.summingBigDecimal`.

## 6. averagingInt, averagingLong, averagingDouble

All three compute the **arithmetic mean** of the mapper values across elements delivered to the collector:

```text
average = sum of extracted values / number of extracted elements
```

This is a **per-element average**, not a weighted average. For example, given two orders with `rating = 5` and `rating = 3`, `averagingDouble` gives `4.0` even if the first order had 100 items and the second had 1 item. If business rules call for *average weighted by item count*, you must define the formula weighted sum divided by total weight yourself.

### Why Return Double?

An arithmetic mean can be fractional even when inputs are integers. For instance, `1` and `2` have an average of `1.5`. Therefore, `averagingInt`/`averagingLong` do not return `Integer`/`Long`.

### When Is a 0.0 Result Easily Misunderstood?

The `averaging...` collector returns `0.0` for an empty stream. Yet `0.0` can also be the valid mean of real data, such as `[-1, 1]`. If the application must distinguish **"no data"** from **"mean equals 0"**, retain a count as well, use primitive stream `average()` returning `OptionalDouble`, or use `summarizingInt/Long/Double` to obtain both count and average at once.

## 7. Example 2 — Using Downstream Collectors with groupingBy

This is an important real-world scenario: **the same collectors, computed separately per group**. The following example has four transactions across two regions. To make stdout group order stable and easy to compare, the example uses `TreeMap::new` as the map supplier for `groupingBy`.

Create file **SalesGroupingDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class SalesGroupingDemo {
    static final class Sale {
        private final String region;
        private final int quantity;
        private final long revenue;
        private final double rating;

        Sale(String region, int quantity, long revenue, double rating) {
            this.region = region;
            this.quantity = quantity;
            this.revenue = revenue;
            this.rating = rating;
        }

        String getRegion() {
            return region;
        }

        int getQuantity() {
            return quantity;
        }

        long getRevenue() {
            return revenue;
        }

        double getRating() {
            return rating;
        }
    }

    public static void main(String[] args) {
        List<Sale> sales = Arrays.asList(
            new Sale("North", 2, 100L, 4.0),
            new Sale("South", 3, 200L, 5.0),
            new Sale("North", 5, 300L, 3.0),
            new Sale("South", 1, 100L, 4.0)
        );

        Map<String, Long> countByRegion = sales.stream()
            .collect(Collectors.groupingBy(
                Sale::getRegion,
                TreeMap::new,
                Collectors.counting()
            ));

        Map<String, Integer> quantityByRegion = sales.stream()
            .collect(Collectors.groupingBy(
                Sale::getRegion,
                TreeMap::new,
                Collectors.summingInt(Sale::getQuantity)
            ));

        Map<String, Long> revenueByRegion = sales.stream()
            .collect(Collectors.groupingBy(
                Sale::getRegion,
                TreeMap::new,
                Collectors.summingLong(Sale::getRevenue)
            ));

        Map<String, Double> ratingByRegion = sales.stream()
            .collect(Collectors.groupingBy(
                Sale::getRegion,
                TreeMap::new,
                Collectors.averagingDouble(Sale::getRating)
            ));

        System.out.println("count=" + countByRegion);
        System.out.println("quantity=" + quantityByRegion);
        System.out.println("revenue=" + revenueByRegion);
        System.out.println("rating=" + ratingByRegion);
    }
}
```

```bash
javac SalesGroupingDemo.java
java SalesGroupingDemo
```

Output:

```text
count={North=2, South=2}
quantity={North=7, South=4}
revenue={North=400, South=300}
rating={North=3.5, South=4.5}
```

**How to read the output:**

- `countByRegion`: each region has **2 transactions**, independent of the item count in each transaction.
- `quantityByRegion`: `North = 2 + 5 = 7` and `South = 3 + 1 = 4`.
- `revenueByRegion`: `North = 100 + 300 = 400` and `South = 200 + 100 = 300`.
- `ratingByRegion`: average **by transaction count**: `North = (4.0 + 3.0) / 2 = 3.5`, `South = (5.0 + 4.0) / 2 = 4.5`.

`groupingBy` creates a group for each `region` key value. For each group, the downstream collector aggregates the elements belonging to that group. When using the default overload `groupingBy(classifier, downstream)`, do not rely on `Map` iteration order; using `TreeMap::new` above makes output key order predictable.

The four variables are computed from **four independent streams** (four passes over `sales`). For large datasets needing multiple metrics at once, `summarizingInt/Long/Double` or a custom composite collector can avoid re-traversing the data. Optimizing is not mandatory when the dataset is small and separate expressions are clearer.

**An absent group differs from a group with value 0:** if all records for `East` were filtered out before `groupingBy`, the resulting `Map` normally has no `East` key. That differs from an empty stream where calling `summingInt` directly returns 0.

## 8. Example 3 — Empty Input and Difference from OptionalDouble

Create file **EmptyCollectorsDemo.java**:

```java
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

public class EmptyCollectorsDemo {
    public static void main(String[] args) {
        List<Integer> empty = Collections.emptyList();

        long count = empty.stream()
            .collect(Collectors.counting());

        int sum = empty.stream()
            .collect(Collectors.summingInt(Integer::intValue));

        double average = empty.stream()
            .collect(Collectors.averagingInt(Integer::intValue));

        System.out.println("count=" + count);
        System.out.println("sum=" + sum);
        System.out.println("average=" + average);

        System.out.println("primitiveAverage=" +
            empty.stream().mapToInt(Integer::intValue).average());
    }
}
```

```bash
javac EmptyCollectorsDemo.java
java EmptyCollectorsDemo
```

Output:

```text
count=0
sum=0
average=0.0
primitiveAverage=OptionalDouble.empty
```

Here, `Collectors.averagingInt` defines a default result of `0.0` when there are no elements. By contrast, `IntStream.average()` returns `OptionalDouble.empty`, forcing the caller to handle the no-data case explicitly. Both are valid, serving two different API design choices.

For example, reports should consider both `count` and `average` columns so that a `0.0` from an empty group is not presented as a real score.

## 9. When You Need Multiple Metrics at Once: summarizingInt/Long/Double

`Collectors.summarizingInt(mapper)` provides an `IntSummaryStatistics` containing `count`, `sum`, `min`, `max`, and `average` in a single collection pass. Two analogous variants are `summarizingLong` and `summarizingDouble`.

Create file **SummaryAndOverflowDemo.java**:

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.stream.Collectors;

public class SummaryAndOverflowDemo {
    public static void main(String[] args) {
        List<Integer> values = Arrays.asList(10, 20, 30);

        IntSummaryStatistics stats = values.parallelStream()
            .collect(Collectors.summarizingInt(Integer::intValue));

        System.out.println("summaryCount=" + stats.getCount());
        System.out.println("summarySum=" + stats.getSum());
        System.out.println("summaryMin=" + stats.getMin());
        System.out.println("summaryMax=" + stats.getMax());
        System.out.println("summaryAverage=" + stats.getAverage());

        List<Integer> large = Arrays.asList(Integer.MAX_VALUE, 1);

        System.out.println("intOverflow=" +
            large.stream().collect(
                Collectors.summingInt(Integer::intValue)));

        System.out.println("longSum=" +
            large.stream().collect(
                Collectors.summingLong(Integer::longValue)));
    }
}
```

```bash
javac SummaryAndOverflowDemo.java
java SummaryAndOverflowDemo
```

Output:

```text
summaryCount=3
summarySum=60
summaryMin=10
summaryMax=30
summaryAverage=20.0
intOverflow=-2147483648
longSum=2147483648
```

**Explanation:**

- `IntSummaryStatistics.getCount()` returns `long` and `getSum()` also returns `long`. This can be preferable to `summingInt` when the sum of `int` values exceeds `int` range.
- Adding `Integer.MAX_VALUE` (2,147,483,647) and `1` exceeds `int`, so `summingInt` overflows to `-2147483648` per Java integer rules.
- `summingLong(Integer::longValue)` reads `long` values directly from the mapper, so the sum stays `2147483648` in this example.
- **`long` also has limits**: `summingLong`, `averagingLong`, or `long` sums in statistics can overflow if accumulated values exceed `long` range. Do not assume `long` can never overflow.
- `IntSummaryStatistics` holds internal mutable state to aggregate data. That **does not** make `collect` wrong with parallel streams: the collection mechanism manages intermediate containers per its contract. However, a single `IntSummaryStatistics` object itself is not inherently thread-safe if shared and called via `accept` directly from multiple threads.

If your data is already an `IntStream`, consider `IntStream.summaryStatistics()` to obtain the same type without calling `collect(Collectors.summarizingInt(...))`.

## 10. Notes on Numeric Precision and Business Data

### 10.1. Integer Overflow

`summingInt` returns `Integer`, so large sums can overflow. Choose `summingLong` whenever a sum could exceed `Integer.MAX_VALUE`. For huge `long` data or problems requiring exact arithmetic beyond `long`, use a more suitable numeric type or algorithm, such as `BigInteger`/`BigDecimal`. Do not wait for an overflowed result to discover an error.

### 10.2. Floating-Point Error and NaN

`summingDouble` and `averagingDouble` rely on adding `double` numbers. Sums/averages can suffer rounding errors; element accumulation order—especially in parallel collection—can affect the least-significant digits. The collector does not guarantee exact decimal arithmetic.

If a mapper produces `Double.NaN` or summation produces `NaN`, the resulting sum/average can be `NaN`. Infinite values must also be handled by business rules rather than treated as ordinary measurements.

### 10.3. Unweighted Average

`averagingDouble(Product::getUnitPrice)` computes an average **with equal weight per record**. It is not `total revenue / total units` when records have different quantities. For a weighted average, explicitly define the formula—such as `sum(quantity * unitPrice) / sum(quantity)`—handle zero total weight, and pick a sufficiently precise numeric type.

### 10.4. Handling Money: BigDecimal

Java does not provide a built-in `summingBigDecimal` collector. For decimal monetary amounts, reduce with `BigDecimal::add` and define explicit rounding rules for averages.

Create file **MoneyDemo.java**:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Arrays;
import java.util.List;

public class MoneyDemo {
    public static void main(String[] args) {
        List<BigDecimal> amounts = Arrays.asList(
            new BigDecimal("10.25"),
            new BigDecimal("0.75")
        );

        BigDecimal total = amounts.stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal average = total.divide(
            BigDecimal.valueOf(amounts.size()),
            2,
            RoundingMode.HALF_UP
        );

        System.out.println("total=" + total);
        System.out.println("average=" + average);
    }
}
```

```bash
javac MoneyDemo.java
java MoneyDemo
```

Output:

```text
total=11.00
average=5.50
```

In this example, the list already has two elements so the denominator is non-zero. With real data, check for an empty list before dividing. Also prefer constructing `BigDecimal` from decimal strings or suitable integer values rather than `new BigDecimal(0.1)` when exact decimal money values must be preserved.

## 11. Choosing a Collector or a Direct Terminal Operation?

| Requirement | Approach to Consider | Why |
| --- | --- | --- |
| Only count elements of a stream | `stream.count()` | Clear intent; no collector needed. |
| Count elements per group | `groupingBy(key, counting())` | Each key receives its own count. |
| Sum `int` on a stream already converted to primitive | `intStream.sum()` | Concise, avoids boxing of the collector result. |
| Sum a numeric field per group | `groupingBy(key, summingLong(mapper))` | Mapper picks field to sum; results grouped by key. |
| Average with an explicit "no data" signal | `intStream.average()` | Returns `OptionalDouble`; emptiness is explicit. |
| Average per group | `groupingBy(key, averagingDouble(mapper))` | Easily nested in a grouping collector. |
| Count, sum, min, max, average at once | `summarizingInt/Long/Double(mapper)` | Collects all five metrics in one collection pass. |
| Total money needing decimal accuracy | `reduce(BigDecimal.ZERO, BigDecimal::add)` | Avoids converting currency to `double`. |

**On performance and parallelism:** these collectors work with sequential or parallel Streams and do not require mutating an external sum variable. However, `parallelStream()` is not guaranteed to be faster; splitting, combining, and data-structure overhead can outweigh simple counting/summing work. Prefer readable code and optimize only after measuring.

**On null:** `counting()` counts `null` elements if they remain in the stream; meanwhile a mapper such as `Integer::intValue` throws `NullPointerException` on `null`. Data with missing numeric fields needs an explicit business rule: filter records, substitute a valid value, or report invalid data. Do not automatically treat "missing score" as `0` when computing an average if that distorts the meaning.

## 12. Common Mistakes

1. **Confusing `counting()` with distinct counting:** `counting()` counts every element reaching the collector, including duplicates. If the goal is counting unique values, use `distinct()` or a suitable `Set`.
2. **Using `summingInt` for potentially very large totals:** `Integer` is bounded; analyze the domain first and pick `summingLong` or a larger numeric type when needed.
3. **Thinking `averagingInt` returns an integer:** the result is `Double`; e.g., `1` and `2` yield `1.5`.
4. **Thinking `averaging...` returns an Optional:** the collector returns `Double` and yields `0.0` on empty input; primitive stream `average()` is the one returning `OptionalDouble`.
5. **Using `double` for money and expecting exact decimals:** `double` is unsuitable where exact accounting rules apply; consider `BigDecimal`.
6. **Using `averaging...` to compute a weighted average:** the collector counts each element equally, unaware of quantity or revenue weights.
7. **Calling `collect` multiple times on the same Stream instance:** the Stream is consumed after a terminal operation; create a new stream from the source for another computation.
8. **Mutating an external collection inside a mapper or custom collector:** side effects and shared mutable state can break under parallel streams; use compliant collectors or write a custom collector with valid supplier/accumulator/combiner.
9. **Trusting `HashMap` iteration order from `groupingBy`:** the collector does not guarantee a specific `Map` iteration order. When explicit key order is needed, use the overload taking `TreeMap::new` or sort at presentation time.
10. **Failing to handle groups with missing data:** an empty stream yields `0` or `0.0`; however, a group absent after `groupingBy` usually has no entry in the `Map`. Distinguish these two cases in reports.

## 13. Self-Check

**Question 1:** What type and value does `Arrays.asList(2, 4, 6).stream().collect(Collectors.averagingInt(Integer::intValue))` return?

**Answer:** `Double` with value `4.0`, because `(2 + 4 + 6) / 3 = 4.0`.

**Question 2:** `counting()` returns `0L` when empty; what does `averagingDouble(...)` return?

**Answer:** `0.0` (type `Double`), **not** `OptionalDouble.empty` and not `NaN` per this collector's contract.

**Question 3:** Why use `Collectors.counting()` inside `groupingBy` instead of calling `count()` on each group manually?

**Answer:** `counting()` is a downstream collector, so the Stream API can automatically group and count elements per key in a single collect operation.

**Question 4:** What is `Integer.MAX_VALUE + 1` if computed with `summingInt`? What should be done to avoid the wrong result in this example?

**Answer:** The result overflows to `-2147483648`; switching to `summingLong(Integer::longValue)` produces `2147483648` for this input.

**Question 5:** When should you switch to `summarizingInt`?

**Answer:** When you want `count`, `sum`, `min`, `max`, and `average` simultaneously for the same numeric field in a single collection pass.

**Question 6:** Two groups `A` and `B` have values `[10, 20]` and `[100]` respectively. What is the arithmetic mean of all three values? Can you average the two group averages?

**Answer:** The sum `130` divided by `3` is approximately `43.333...`. A simple average of the two group averages `15` and `100` gives `57.5` and is **wrong** because the groups have different sizes. You must use sums and counts (or a count-weighted average) when combining results across groups.

## API References

- [Oracle Java SE 25 — `Collectors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html) — signatures and contracts of `counting`, `summing...`, `averaging...`, and `summarizing...`.
- [Oracle Java SE 25 — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html) — terminal operations `collect`, `count`, and Stream processing rules.
- [Oracle Java SE 25 — `IntSummaryStatistics`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IntSummaryStatistics.html) — statistics for count, sum, min, max, and average.
- [Dev.java — Using a Collector as a Terminal Operation](https://dev.java/learn/using-a-collector-as-a-terminal-operation/) — official explanation of summary and statistical collectors.

**Takeaway:** `counting` counts elements; `summing...` sums numeric properties; `averaging...` computes the arithmetic mean and returns `Double`. They are especially useful when combined with `groupingBy`. Always verify numeric type bounds, empty data, precision, and the exact meaning of an average before using them in business reports.
