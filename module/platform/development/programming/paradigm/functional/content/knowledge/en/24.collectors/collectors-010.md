# teeing to Compute Two Results in a Single Collection Pass

A sales report often requires **multiple metrics over the same dataset**: transaction count and total revenue, total amount and the largest transaction, or order count and the set of categories encountered. Writing each metric with a separate terminal operation may require creating two Streams and traversing the source twice. For a single-use source, that is not even possible.

Since **Java 12**, `Collectors.teeing` lets **each element** flow into **two downstream collectors** within **a single collection pass**, then merges the two results into one value.

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> prices = List.of(100, 200, 300);

String report = prices.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingInt(Integer::intValue),
        (count, sum) -> "Price count: " + count + ", total: " + sum
    )
);

System.out.println(report); // Price count: 3, total: 600
```

This is not merely a trick to avoid writing two loops. `teeing` directly demonstrates **composing aggregations** in functional programming: each collector describes how to accumulate one kind of result, and the merger function decides how to construct the final report. This lesson belongs to the **Collector** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting pure functions, higher-order functions, immutable data, associativity, recursive reasoning, and side effects to practical Java Stream API usage.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what `Collectors.teeing` is for and how it differs from two separate terminal operations.
2. Read the generic signature accurately: two downstream collectors share **the same input element type**, yet may return **two different result types**.
3. Use `counting`, `summingLong`, `maxBy`, `mapping`, and other collectors as downstreams.
4. Design a `merger` function taking two results and producing a **meaningful domain result type**.
5. Handle empty Streams, `Optional.empty()`, `null` data, and downstream/merger exceptions properly.
6. Combine `teeing` with `groupingBy`, `partitioningBy`, `filtering`, and `collectingAndThen`.
7. Distinguish a single source traversal from the cost of **two accumulation branches**.
8. Explain how accumulation and merging work in parallel Streams and the role of **associativity**.
9. Choose between `teeing`, `summarizingLong`, two `collect` calls, `reduce`, or a custom `Collector.of`.
10. Test report correctness, empty cases, and immutability/performance decisions.

## 2. Problem: Two Results Over One Source

Suppose we need a report of line count and total quantity. The direct way with a reusable list:

```java
import java.util.List;

List<Integer> quantities = List.of(2, 3, 5, 8);

long count = quantities.stream().count();
int total = quantities.stream()
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(count); // 4
System.out.println(total); // 18
```

This is valid because `quantities` is a `List` that can spawn multiple Streams. However, **two independent pipelines traversed the list twice**.

If the source is given directly as **one Stream object**, you cannot do the same:

```java
import java.util.stream.Stream;

Stream<Integer> once = Stream.of(2, 3, 5, 8);
long count = once.count();

// Invalid at runtime: Stream already consumed by count.
// int total = once.mapToInt(Integer::intValue).sum();
```

A Java Stream is a **single-use** pipeline. To extract two results from the same Stream, we must describe a **joint collection operation**, rather than running two terminal operations.

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

String summary = Stream.of(2, 3, 5, 8).collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingInt(Integer::intValue),
        (numberOfItems, sum) ->
            "count=" + numberOfItems + ", sum=" + sum
    )
);

System.out.println(summary); // count=4, sum=18
```

The single terminal `collect` processes one Stream and yields a report value holding both metrics.

## 3. `Collectors.teeing` Signature and Generic Meaning

Conceptually, the signature of `teeing` is:

```java
public static <T, R1, R2, R>
Collector<T, ?, R> teeing(
    Collector<? super T, ?, R1> downstream1,
    Collector<? super T, ?, R2> downstream2,
    BiFunction<? super R1, ? super R2, R> merger
);
```

Key type parameters:

| Type parameter | Meaning |
| --- | --- |
| `T` | Common input element type of both downstreams |
| `R1` | Finalized result type of the first downstream |
| `R2` | Finalized result type of the second downstream |
| `R` | Result type after `merger` combines `R1` and `R2` |

The two downstreams **do not have to** return the same result type:

```text
Stream<T>
   |
   v
Collector<T, ?, R1>  --> R1
   |
   +-- Collector<T, ?, R2> --> R2
                              |
                              v
                    BiFunction<R1,R2,R>
                              |
                              v
                              R
```

Read the diagram semantically: each element `T` is fed to **both collectors**, the two collectors produce their own results, and then `merger` transforms the pair of results into `R`. The diagram does not imply the second downstream must wait for the first to finish.

### Example with Two Different Result Types

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi");

String result = names.stream().collect(
    Collectors.teeing(
        Collectors.counting(),                        // Long
        Collectors.mapping(
            String::toUpperCase,
            Collectors.joining(" | ")
        ),                                            // String
        (count, joined) -> count + " names: " + joined // String
    )
);

System.out.println(result); // 3 names: AN | BÌNH | CHI
```

Here `R1` is `Long`, `R2` is `String`, and `R` is also `String` yet carries a combined report meaning.

## 4. Operational Model: Two Accumulators, One Collection Process

A Java collector consists of: accumulator creation (*supplier*), element ingestion (*accumulator*), accumulator merging (*combiner*), result finalization (*finisher*), and characteristics (*characteristics*).

`teeing` coordinates **two collectors** into one new collector. Picture the process as:

```mermaid
flowchart TB
  S["Stream<T>"] --> E["Each element T"]
  E --> A1["Accumulator of downstream 1"]
  E --> A2["Accumulator of downstream 2"]
  A1 --> R1["Finalized result R1"]
  A2 --> R2["Finalized result R2"]
  R1 --> M["merger(R1, R2)"]
  R2 --> M
  M --> OUT["Result R"]
```

For a sequential stream, the idea is close to this pseudocode:

```text
state1 = downstream1.supplier()
state2 = downstream2.supplier()

for each element in source:
    downstream1.accumulator(state1, element)
    downstream2.accumulator(state2, element)

result1 = downstream1.finisher(state1)
result2 = downstream2.finisher(state2)
result = merger(result1, result2)
```

This is a **mental model**, not JDK implementation code. In a parallel environment, multiple pairs of local accumulators and `combiner` steps can run before producing the final result.

### One Traversal Does Not Mean Only One Computation

`teeing` does not magically collapse two computations into one:

- Every input element is supplied to **both downstreams**.
- Each downstream can run its own checks, mappings, or updates.
- Memory consumption depends on **both accumulators**.
- `merger` runs **after both downstream results have finished**, not after every element.

The main advantages are **a single source traversal and clearly expressing joint processing over the same elements**, not necessarily halving CPU time.

## 5. Running Example: Immutable Transaction Report

Suppose an application stores a list of validated transactions. We use a simple immutable class so examples do not depend on `record`:

```java
import java.util.Objects;

final class Sale {
    private final String id;
    private final String category;
    private final long amountVnd;
    private final boolean paid;

    Sale(String id, String category, long amountVnd, boolean paid) {
        this.id = Objects.requireNonNull(id, "id");
        this.category = Objects.requireNonNull(category, "category");
        if (id.isBlank() || category.isBlank()) {
            throw new IllegalArgumentException("Blank id or category");
        }
        if (amountVnd < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        this.amountVnd = amountVnd;
        this.paid = paid;
    }

    String id() { return id; }
    String category() { return category; }
    long amountVnd() { return amountVnd; }
    boolean paid() { return paid; }
}
```

`String.isBlank()` is from Java 11; `teeing` requires Java 12+, so this fits the minimum version of the lesson.

An immutable report type:

```java
final class SalesSummary {
    private final long count;
    private final long revenueVnd;

    SalesSummary(long count, long revenueVnd) {
        this.count = count;
        this.revenueVnd = revenueVnd;
    }

    long count() { return count; }
    long revenueVnd() { return revenueVnd; }

    @Override
    public String toString() {
        return "SalesSummary(count=" + count
            + ", revenueVnd=" + revenueVnd + ")";
    }
}
```

Illustrative data:

```java
import java.util.List;

List<Sale> sales = List.of(
    new Sale("S-01", "Sách", 100_000L, true),
    new Sale("S-02", "Bút",   30_000L, true),
    new Sale("S-03", "Sách", 200_000L, false),
    new Sale("S-04", "Bút",   50_000L, true)
);
```

Note: the model validates only **non-negative** amounts. It does not guard against `long` addition overflow, nor does it model taxes, refunds, or multi-currency data. For real financial problems, specify value bounds and arithmetic policies as well.

## 6. First Problem: Counting and Summing Revenue

Now use `teeing` to obtain **transaction count** and **total amount** in one `collect`:

```java
import java.util.stream.Collectors;

SalesSummary all = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    )
);

System.out.println(all);
// SalesSummary(count=4, revenueVnd=380000)
```

Analysis:

- `Collectors.counting()`: counts elements, result is `Long`.
- `Collectors.summingLong(Sale::amountVnd)`: extracts `long` from each `Sale` and sums, result is `Long`.
- `SalesSummary::new` acts as `BiFunction<Long,Long,SalesSummary>` by context: Java unboxes both arguments to invoke the `long` constructor.
- The whole expression `sales.stream().collect(...)` returns `SalesSummary`.

### Name Fields According to Semantics

`count` is not "customer count" if one customer can make multiple purchases. `revenueVnd` in the example is the sum of `amountVnd` across **all transactions**, including `paid=false`. If business logic counts only paid transactions, place filtering in the right spot.

### Counting Only Paid Transactions

```java
SalesSummary paidOnly = sales.stream()
    .filter(Sale::paid)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    ));

System.out.println(paidOnly);
// SalesSummary(count=3, revenueVnd=180000)
```

`filter` sits **before** `teeing`: both downstreams receive exactly the elements passing `paid`.

## 7. Standalone Compilable Example

To avoid relying on disconnected snippets, below is a complete Java program demonstrating the same idea:

```java
import java.util.List;
import java.util.stream.Collectors;

public class TeeingDemo {
    static final class Sale {
        private final long amount;
        private final boolean paid;

        Sale(long amount, boolean paid) {
            if (amount < 0) throw new IllegalArgumentException();
            this.amount = amount;
            this.paid = paid;
        }

        long amount() { return amount; }
        boolean paid() { return paid; }
    }

    static final class Summary {
        final long count;
        final long total;

        Summary(long count, long total) {
            this.count = count;
            this.total = total;
        }

        @Override
        public String toString() {
            return "Summary(" + count + ", " + total + ")";
        }
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale(100, true),
            new Sale(200, false),
            new Sale(300, true)
        );

        Summary paid = sales.stream()
            .filter(Sale::paid)
            .collect(Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Sale::amount),
                Summary::new
            ));

        System.out.println(paid); // Summary(2, 400)
    }
}
```

**Version requirement:** `Collectors.teeing` is available from **Java 12**. `List.of` is from Java 9, so this program runs on Java 12+ without requiring `record` or `Stream.toList` from later versions.

## 8. Merger: Where Meaningful Result Types Are Constructed

The final function of `teeing` does not have to return a string or a two-element array. Create a **domain-meaningful output type**.

```java
import java.util.function.BiFunction;

BiFunction<Long, Long, SalesSummary> merge =
    (count, total) -> new SalesSummary(count, total);
```

This function has the form:

\[
merge : (R_1, R_2) \rightarrow R
\]

For two accumulations, the general model:

\[
\operatorname{teeing}(C_1,C_2,merge)
\]

combines the two results `R1`, `R2` into `R`.

### When to Use a Record?

If the project uses Java 16+, the result type can be written more concisely:

```java
// Java 16+.
record SalesSummaryRecord(long count, long revenueVnd) {}

SalesSummaryRecord report = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummaryRecord::new
    )
);
```

`record` cleanly models a value by its components and supplies accessors/`equals`/`hashCode`. However, if a component is a mutable list or bean, `record` does not make it deeply immutable. Above, both `long` components are primitives, so no mutable reference leaks.

### Merger Should Be Simple and Side-Effect-Free

```java
// Prefer: construct a result value.
(count, total) -> new SalesSummary(count, total)
```

Do not rely on a merger to write transactions to a database, send emails, or mutate shared state. Collection is for computation; I/O should happen afterward at a controllable boundary. `teeing` itself does not enforce purity on the merger or downstreams; that is the designer's choice.

## 9. Two Distinct Results: Total Amount and Largest Transaction

`teeing` is more compelling than count + sum when the two downstreams have **different result structures**.

```java
import java.util.Comparator;
import java.util.Optional;
import java.util.stream.Collectors;

final class RevenueAndLargest {
    private final long totalVnd;
    private final Optional<Sale> largestSale;

    RevenueAndLargest(long totalVnd, Optional<Sale> largestSale) {
        this.totalVnd = totalVnd;
        this.largestSale = largestSale;
    }

    long totalVnd() { return totalVnd; }
    Optional<Sale> largestSale() { return largestSale; }
}

RevenueAndLargest report = sales.stream().collect(
    Collectors.teeing(
        Collectors.summingLong(Sale::amountVnd),
        Collectors.maxBy(
            Comparator.comparingLong(Sale::amountVnd)
        ),
        RevenueAndLargest::new
    )
);
```

In this example:

- Downstream 1 produces a `Long` total revenue.
- Downstream 2 produces an `Optional<Sale>` because the transaction set may be empty.
- Merger constructs `RevenueAndLargest` and **preserves the possibility of no largest transaction**.

### Why Keep `Optional<Sale>`?

If the Stream is empty, `summingLong` returns `0L` while `maxBy` returns `Optional.empty()`. A good report type explicitly expresses **no largest transaction**, instead of fabricating a dummy transaction with ID `"UNKNOWN"`.

```java
RevenueAndLargest empty = List.<Sale>of().stream().collect(
    Collectors.teeing(
        Collectors.summingLong(Sale::amountVnd),
        Collectors.maxBy(
            Comparator.comparingLong(Sale::amountVnd)
        ),
        RevenueAndLargest::new
    )
);

System.out.println(empty.totalVnd());               // 0
System.out.println(empty.largestSale().isPresent()); // false
```

Never call `optional.get()` unconditionally inside a merger if the dataset can be empty.

## 10. Computing Min and Max in the Same Collection

Another intuitive example is producing a numeric range:

```java
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

final class Range<T> {
    final Optional<T> min;
    final Optional<T> max;

    Range(Optional<T> min, Optional<T> max) {
        this.min = min;
        this.max = max;
    }
}

Range<Integer> range = List.of(8, 3, 12, 5).stream().collect(
    Collectors.teeing(
        Collectors.minBy(Comparator.<Integer>naturalOrder()),
        Collectors.maxBy(Comparator.<Integer>naturalOrder()),
        Range::new
    )
);

System.out.println(range.min.orElseThrow()); // 3
System.out.println(range.max.orElseThrow()); // 12
```

If the list is empty, both `Optional`s are empty. Using `Optional<T>` accurately represents the result domain of `min` and `max`.

### Simpler Alternatives Exist for Numeric Data

If the goal is merely `count`, `sum`, `min`, `max`, `average` over the same `int` or `long` property, `summarizingInt`/`summarizingLong` or primitive stream `summaryStatistics` can be **cleaner and use fewer accumulators**:

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics stats = IntStream.of(8, 3, 12, 5)
    .summaryStatistics();

System.out.println(stats.getMin()); // 3
System.out.println(stats.getMax()); // 12
```

Choose `teeing` when two results **differ in semantics or require two distinct downstreams**, not merely because `teeing` syntax is newer.

## 11. Why `teeing` Is Not Always Better Than `summarizingLong`

From `Sale`, suppose we need transaction count and total amount. We can write:

```java
import java.util.LongSummaryStatistics;
import java.util.stream.Collectors;

LongSummaryStatistics stats = sales.stream()
    .collect(Collectors.summarizingLong(Sale::amountVnd));

System.out.println(stats.getCount()); // 4
System.out.println(stats.getSum());   // 380000
```

`summarizingLong` already uses **one shared accumulator** for statistics over **the same numeric extractor**. When only count and sum are needed, using it can be simpler than `teeing(counting(), summingLong(...), ...)`.

Yet there are differences in **output type**:

- `summarizingLong` returns `LongSummaryStatistics`, a **mutable** accumulator.
- `teeing` can return an immutable `SalesSummary` directly, fitting the domain contract.
- `summarizingLong` also computes min, max, and average, even if callers do not use them.
- Two completely different calculations, such as total amount and the largest transaction, cannot generally be replaced by a single statistics collector.

You can use `collectingAndThen` to turn mutable statistics into a domain value:

```java
SalesSummary summary = sales.stream().collect(
    Collectors.collectingAndThen(
        Collectors.summarizingLong(Sale::amountVnd),
        stats -> new SalesSummary(
            stats.getCount(),
            stats.getSum()
        )
    )
);
```

**Selection rule:** When a specialized collector already fits the task, prefer the clearer API. `teeing` is a flexible composition tool, not necessarily optimal for every metric pair.

## 12. Filter Once Before `teeing` or Filter Each Branch?

This is an important design distinction.

### Filtering Before: Both Downstreams See the Same Subset

```java
SalesSummary paid = sales.stream()
    .filter(Sale::paid)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    ));
```

Both `count` and `revenueVnd` include only paid `Sale`s.

### Filtering in Downstream: The Two Results Can Use Different Subsets

`Collectors.filtering` has existed since **Java 9**. It forwards only matching elements to its inner collector:

```java
import java.util.stream.Collectors;

final class TotalCountAndPaidRevenue {
    final long allCount;
    final long paidRevenueVnd;

    TotalCountAndPaidRevenue(long allCount, long paidRevenueVnd) {
        this.allCount = allCount;
        this.paidRevenueVnd = paidRevenueVnd;
    }
}

TotalCountAndPaidRevenue mixed = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.filtering(
            Sale::paid,
            Collectors.summingLong(Sale::amountVnd)
        ),
        TotalCountAndPaidRevenue::new
    )
);

System.out.println(mixed.allCount);       // 4
System.out.println(mixed.paidRevenueVnd); // 180000
```

This makes sense: **count all transactions**, yet only sum money from paid transactions. If `filter(Sale::paid)` sat before `teeing`, `allCount` would no longer count all transactions.

### Do Not Confuse "Same Source" with "Same Filter Policy"

Every element entering `teeing` is delivered to **both outer downstreams**. However, each downstream can apply `filtering` or `mapping` to choose which elements enter its own sub-accumulator. That is a major reason `teeing` is more expressive than a single `summarizingLong`.

## 13. Combining `teeing` with `groupingBy`

When you need **a set of metrics per group**, place `teeing` as the downstream of `groupingBy`:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, SalesSummary> byCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountVnd),
            SalesSummary::new
        )
    ));

System.out.println(byCategory.get("Sách"));
// SalesSummary(count=2, revenueVnd=300000)

System.out.println(byCategory.get("Bút"));
// SalesSummary(count=2, revenueVnd=80000)
```

Model:

```text
Stream<Sale>
  |
  +-- groupingBy(category)
         |
         +-- "Sách" -> teeing(count, sum) -> SalesSummary
         |
         +-- "Bút"  -> teeing(count, sum) -> SalesSummary
```

**Note:** `Collectors.groupingBy` by default returns a `Map` whose immutability, key order, and implementation are not guaranteed as an immutable business API. If a stable result is needed in the core, create a copy or an appropriate data model after `collect`.

### Unseen Groups Do Not Automatically Receive Empty Reports

In the example, `byCategory.get("Quần áo")` returns `null` because no such group existed. This differs from `partitioningBy`, where results are fixed to two Boolean keys.

If business logic requires **every defined category**, including categories with zero transactions, add a policy to backfill empty groups from a trusted category list.

## 14. Combining `teeing` with `partitioningBy`

For a two-branch true/false classification, you can produce reports for paid and unpaid transactions:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, SalesSummary> byPaid = sales.stream()
    .collect(Collectors.partitioningBy(
        Sale::paid,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountVnd),
            SalesSummary::new
        )
    ));

System.out.println(byPaid.get(true));
// SalesSummary(count=3, revenueVnd=180000)

System.out.println(byPaid.get(false));
// SalesSummary(count=1, revenueVnd=200000)
```

`partitioningBy` provides results for both `true` and `false` keys, even if one branch has no elements. With downstream `teeing(counting(), summingLong(...),...)`, an empty branch gets `count=0, revenueVnd=0`.

### Two Reports per Branch vs. Two Reports Over the Same Set

- `teeing(C1, C2, merge)`: **two aggregations** over a shared input.
- `partitioningBy(predicate, downstream)`: **splits elements into two** Boolean groups, then aggregates within each group.
- `partitioningBy(predicate, teeing(...))`: **each group** receives two aggregations.

Do not substitute them carelessly, because their results carry different meanings.

## 15. Combining with `mapping` and `joining`

`teeing` can produce two fundamentally different results: a number and a formatted display string.

```java
import java.util.stream.Collectors;

final class CategoryAndCount {
    final long count;
    final String categoriesText;

    CategoryAndCount(long count, String categoriesText) {
        this.count = count;
        this.categoriesText = categoriesText;
    }
}

CategoryAndCount report = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            Sale::category,
            Collectors.joining(", ")
        ),
        CategoryAndCount::new
    )
);

System.out.println(report.count);          // 4
System.out.println(report.categoriesText);
// Sách, Bút, Sách, Bút
```

`mapping` extracts each `Sale`'s category `String`, and `joining` concatenates strings in the encounter order of an ordered source like `List` in the sequential example.

### If a Deduplicated Set of Categories Is Needed

```java
import java.util.Set;
import java.util.stream.Collectors;

final class CountAndCategories {
    final long count;
    final Set<String> categories;

    CountAndCategories(long count, Set<String> categories) {
        this.count = count;
        this.categories = Set.copyOf(categories);
    }
}

CountAndCategories result = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            Sale::category,
            Collectors.toSet()
        ),
        CountAndCategories::new
    )
);
```

`Set.copyOf` (Java 10+) prevents the result from exposing the mutable set created by the collector; the `String` elements are immutable. `toSet`/`Set.copyOf` does not guarantee a fixed iteration order, so do not rely on it for reports requiring stable display order.

## 16. A Single-Use Source

`teeing` is especially useful when callers **only have a provided Stream**:

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

static SalesSummary collectSales(Stream<Sale> source) {
    return source.collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    ));
}
```

If an API accepts `Stream<Sale>`, it cannot call `source.count()` and then go back for `source.collect(...)`. `teeing` enables **producing both results in one terminal operation**.

### One Pass Does Not Guarantee One I/O Read Always Succeeds

If elements come from a file, database, or socket, using `teeing` does not automatically create a transaction, consistent snapshot, retry, or source validation. External reads are effects requiring their own contracts.

With resource-holding Streams, use `try-with-resources` when the source requires closing:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;
import java.util.stream.Collectors;
import java.util.stream.Stream;

static final class LineStatistics {
    final long lineCount;
    final long characterCount;

    LineStatistics(long lineCount, long characterCount) {
        this.lineCount = lineCount;
        this.characterCount = characterCount;
    }
}

static LineStatistics collectFromLines(Path path)
        throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
            .filter(s -> !s.isBlank())
            .collect(Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(String::length),
                LineStatistics::new
            ));
    }
}
```

Here `LineStatistics.lineCount` counts non-blank lines after filtering, while `characterCount` sums Java `String.length()` across those lines (UTF-16 code units, not necessarily user-perceived characters). These illustrative `static` declarations belong inside a Java class. A well-named result type avoids confusing character counts with revenue or financial figures.

### The Source Can Fail Mid-Way

If reading elements fails before the Stream finishes, `collect` can throw an exception; **there is no guarantee of a complete partial report**. Do not treat partially accumulated results as "success" if data is missing; the boundary layer needs error-handling or retry rules, accounting even for sources that changed between attempts.

## 17. Handling Empty Streams and Optionals

A common pitfall is pairing a collector that always yields a value with one returning `Optional`.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

Optional<Integer> greatest = List.<Integer>of().stream()
    .collect(Collectors.maxBy(
        Comparator.<Integer>naturalOrder()
    ));

System.out.println(greatest.isPresent()); // false
```

If you write `teeing(counting(), maxBy(...), (count,max) -> max.get())`, an empty Stream throws `NoSuchElementException`.

### Option 1: Keep Optional in the Result Type

```java
final class CountAndMax {
    final long count;
    final Optional<Integer> max;

    CountAndMax(long count, Optional<Integer> max) {
        this.count = count;
        this.max = max;
    }
}

CountAndMax report = List.<Integer>of().stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.maxBy(Comparator.<Integer>naturalOrder()),
        CountAndMax::new
    )
);

System.out.println(report.count);           // 0
System.out.println(report.max.isPresent()); // false
```

### Option 2: Define a Business Fallback

If the UI contract specifies showing a dash when no value exists:

```java
String display = List.<Integer>of().stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.maxBy(Comparator.<Integer>naturalOrder()),
        (count, max) ->
            count + " items; max: "
                + max.map(String::valueOf).orElse("—")
    )
);
```

This is strictly a **display fallback**, never claiming "the maximum of an empty set equals 0".

### Merger Does Not Run Branches as Fallbacks

`teeing` does not mean "try collector 1; on error fall back to collector 2". **Both downstreams run during the same collection pass**. If either branch throws, the whole `collect` can fail; merger is not an error-recovery mechanism.

## 18. `null`, Data Errors, and Out-of-Domain Cases

`teeing` does not eliminate `null` risks:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> values = Arrays.asList(10, null, 20);

// May throw NullPointerException inside downstream summingInt:
// values.stream().collect(Collectors.teeing(
//     Collectors.counting(),
//     Collectors.summingInt(Integer::intValue),
//     (count, sum) -> count + ":" + sum
// ));
```

In this example:

- `counting` can count the null element.
- `summingInt(Integer::intValue)` cannot invoke `intValue()` on null.
- If one downstream fails, `teeing` produces no valid report as a whole.

### Dropping Null Before Splitting into Both Branches

```java
import java.util.Objects;
import java.util.stream.Collectors;

String report = values.stream()
    .filter(Objects::nonNull)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingInt(Integer::intValue),
        (count, sum) -> count + ":" + sum
    ));

System.out.println(report); // 2:30
```

This expresses "count and sum only non-null elements". Yet if business logic wants to **count missing elements too** while summing present numbers, use separate policies:

```java
String mixed = values.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.filtering(
            Objects::nonNull,
            Collectors.summingInt(Integer::intValue)
        ),
        (count, sum) -> count + ":" + sum
    )
);

System.out.println(mixed); // 3:30
```

**Key point:** The subset processed by each branch can differ if a downstream applies `filtering`. Missing-data rules should be declared explicitly rather than hidden inside collect syntax.

## 19. Arithmetic Correctness: Overflow and Monetary Values

`Collectors.summingInt` and `Collectors.summingLong` can overflow their respective numeric types. `teeing` does not change that.

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

long correctForExample = Stream.of(
    1_500_000_000, 1_500_000_000
).collect(Collectors.summingLong(Integer::longValue));

System.out.println(correctForExample); // 3000000000
```

Using `summingInt`, the sum would fall outside `int` range.

### Widen Before Multiplying

```java
long squareSum = Stream.of(50_000, 60_000).collect(
    Collectors.summingLong(n -> (long) n * n)
);

System.out.println(squareSum); // 6100000000
```

Writing `n -> n * n` and widening afterward would already overflow `int`. Specify the type of **the arithmetic expression**, not just the collector's result type.

### `long` Also Has Bounds

Even `summingLong` can overflow if monetary amounts or quantities exceed `long`. For monetary totals needing arbitrary precision, use `BigDecimal`:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Collectors;

List<BigDecimal> amounts = List.of(
    new BigDecimal("1.25"),
    new BigDecimal("2.50")
);

BigDecimal total = amounts.stream().collect(
    Collectors.reducing(
        BigDecimal.ZERO,
        BigDecimal::add
    )
);

System.out.println(total); // 3.75
```

In a real application, to use `teeing` with decimal money, place `reducing(BigDecimal.ZERO, ...)` as one downstream and another collector on the other branch.

**Do not choose `averagingDouble` for exact money** just because it pairs easily with `teeing`. Arithmetic contracts and rounding rules must be defined per business domain.

## 20. Immutability of Results and Data Sources

A collector may use **internal** mutable state, yet the merger should return a **stable value** to the application core when the report flows through further steps.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

final class ReportWithIds {
    final long count;
    final List<String> ids;

    ReportWithIds(long count, List<String> ids) {
        this.count = count;
        this.ids = List.copyOf(ids);
    }
}

ReportWithIds report = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            Sale::id,
            Collectors.toList()
        ),
        ReportWithIds::new
    )
);
```

`Collectors.toList()` does not guarantee the returned list is immutable. `ReportWithIds` **copies** the list via `List.copyOf`, preventing callers from mutating the list structure stored in the report.

### `List.copyOf` Does Not Deep-Copy

If the list held mutable `Sale` objects, `List.copyOf` protects only **collection structure**, not fields inside each `Sale`. In the example, `ids` contains immutable `String`s and `Sale` is immutable, so extracting IDs is safe.

### Keep Report Names Semantically Accurate

An aggregate named `SalesSummary` should accurately represent line count, revenue, filtering policy, and units. Never name `count` "customerCount" if the input is transactions; never reuse `revenueVnd` for character counts if you want maintainable APIs.

## 21. Behavior Under Parallel Execution

`teeing` can be used with parallel Streams:

```java
import java.util.List;
import java.util.stream.Collectors;

SalesSummary parallel = sales.parallelStream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    )
);

System.out.println(parallel);
// SalesSummary(count=4, revenueVnd=380000)
```

Conceptually, data chunks can be accumulated in local state containers and then merged by the downstream **combiner**s. `teeing` coordinates **both combiners** accordingly. When both downstreams obey the collector contract and data is not mutated unexpectedly, the combined result remains valid under the published semantics.

### Collectors Must Satisfy Combination Laws

A valid collector must support splitting and merging state while producing equivalent results per contract, especially in parallel. For example, a collector counting/summing `long` merges two partitions via addition.

Conversely, non-associative order-dependent operations like **sequential subtraction**, or a combiner arbitrarily swapping partitions, can make the result depend on partitioning.

With `double`, floating-point arithmetic is not bit-for-bit associative like real numbers, so altering addition order can alter result bits. Do not apply real-number algebra unconditionally to machine arithmetic.

### Characteristics of the Resulting Collector

Under the `Collectors.teeing` contract:

- The resulting collector has `CONCURRENT` **if both downstreams are `CONCURRENT`**.
- It has `UNORDERED` **if both downstreams are `UNORDERED`**.
- It does not have `IDENTITY_FINISH`: both downstreams must finish and then `merger` runs to produce the final result.

Never attach `CONCURRENT` to a collector with an unthread-safe mutable accumulator. Java Streams can use separate accumulators during parallel collection; that differs from multiple threads mutating one shared accumulator.

### Parallel Is Not Automatically Faster

Both downstreams carry cost. Splitting and merging accumulators in parallel also carries overhead. For a few dozen or hundred elements, `parallelStream()` can be slower. Optimize only based on dataset size, workload type, and real measurements; and avoid lambdas with side effects on shared state.

## 22. How Does `teeing` Differ from `reduce` and Custom Collectors?

`reduce` aggregates a stream via an associative operator and identity value, such as summing numbers:

```java
import java.util.List;

int total = List.of(2, 3, 5).stream()
    .reduce(0, Integer::sum);

System.out.println(total); // 10
```

`teeing` is needed when you want **two downstream results** and then combine them, possibly with two different data types.

### A Custom Collector Can Be Used Instead

You can define an accumulator holding both count and sum:

```java
import java.util.stream.Collector;

final class MutableCounter {
    long count;
    long sum;

    void add(Sale sale) {
        count++;
        sum += sale.amountVnd();
    }

    MutableCounter merge(MutableCounter other) {
        count += other.count;
        sum += other.sum;
        return this;
    }

    SalesSummary finish() {
        return new SalesSummary(count, sum);
    }
}

Collector<Sale, MutableCounter, SalesSummary> collector =
    Collector.of(
        MutableCounter::new,
        MutableCounter::add,
        MutableCounter::merge,
        MutableCounter::finish
    );

SalesSummary custom = sales.stream().collect(collector);
```

The custom collector keeps count and sum in **one unified state** and lets the designer control updates. However, it requires writing a mutable class, accumulator, combiner, and finisher.

### When to Choose Which Approach?

| Need | Usually clearer choice |
| --- | --- |
| Summing a stream of numbers | `sum`, `summingLong`, or `reduce` |
| Count, sum, min, max, average of the same number | `summarizingLong` or `summaryStatistics` |
| Two **distinctly typed** aggregations with existing collectors | `Collectors.teeing` |
| Group and compute two metrics per group | `groupingBy(..., teeing(...))` |
| Need a custom accumulator, reduced allocation, or tightly coupled metrics | `Collector.of` when justified |
| Small reusable collection, two very simple independent reports | Two separate `collect` calls can also be fine |
| Single-pass Stream source | `teeing` or one custom collector computing all needed results |

**Not every two-metric problem requires `teeing`**. Choose the tool yielding readable contracts, controlled correctness, and fitting cost.

## 23. Execution Timing and Side-Effect Management

`Collectors.teeing(...)` **creates a collector object**; it does not traverse data by itself. Elements are processed when a terminal operation like `stream.collect(...)` executes.

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

var collector = Collectors.teeing(
    Collectors.counting(),
    Collectors.summingInt(Integer::intValue),
    (count, sum) -> count + ":" + sum
);

// Only builds the collection specification: no elements processed yet.
String result = Stream.of(1, 2, 3).collect(collector);
System.out.println(result); // 3:6
```

Conversely, if an upstream `map` makes network calls or mutates an external list, `teeing` does not make those operations safe. Distinguish:

- **Computation description**: building the pipeline and collector.
- **Execution**: terminal operation triggering source traversal, downstream callbacks, and merger.
- **Effects**: any action logging, mutating state, or communicating externally during execution.

To reason well in functional style, favor callbacks that do not mutate shared state, use immutable inputs, and keep contracted I/O at boundaries.

### Pitfall of Using Merger for I/O

`merger` is a function constructing **the collected result**. It is not a transaction manager or a retry handler. Calling external services inside the merger lets infrastructure errors abort the whole terminal operation and makes statistics hard to test.

Better: compute `SalesSummary` first, then dispatch the report via a service in a subsequent orchestration step. That way the computation can be tested without I/O.

## 24. Java Versions and Alternatives

`Collectors.teeing` was introduced in **Java 12**.

Other APIs appeared in different versions:

| API | Supported version |
| --- | --- |
| Stream API, `Collectors.counting`/`summingLong`/`groupingBy` | Java 8 |
| `Collectors.mapping` and `collectingAndThen` | Java 8 |
| `Collectors.filtering` | Java 9 |
| `List.of` | Java 9 |
| `Set.copyOf`, `List.copyOf` | Java 10 |
| `String.isBlank` | Java 11 |
| `Collectors.teeing` | Java 12 |
| `record` as a standard feature | Java 16 |

If a project is locked to Java 8 or 11, standard `Collectors.teeing` is unavailable. Options include:

1. On a re-traversable `List`, run two independent terminal operations and combine results.
2. Use `summarizingInt`/`summarizingLong` if it satisfies the need.
3. Write `Collector.of` with an accumulator holding both metrics.
4. Use a compatibility library providing a similar combinator, if project dependencies permit.

### Java 8 Example: Two Metrics in One Custom Collector

`Collector.of` has existed since Java 8; the `MutableCounter` example from earlier works once any Java 9+ APIs are replaced as needed. Writing a tailored collector requires neither modifying the source nor adding external libraries.

However, backport only when genuinely required. Do not build a complex generic combinator framework just to mimic `teeing` for a simple count/sum pair.

## 25. Testing Correct Values and Boundaries

A collector must be tested for **result semantics**, not just "runs without crashing".

### Cases to Test

- Single-element list: each downstream receives that exact element.
- Multi-element list: count and sum match, filter policy matches.
- Empty list: `count=0`, `sum=0`, `maxBy` returns `Optional.empty()`.
- `null` values: skip vs. reject policy is clear.
- Negative/special numbers: per contract; e.g., `Sale` forbids negatives.
- `int`/`long` overflow: choose appropriate numeric types; never assume `summingLong` is universally safe.
- Grouped collection: per-category reports match.
- `partitioningBy`: both Boolean branches match, including empty branch.
- Parallel: produces equivalent result when collector and arithmetic permit.
- Output data: no mutable lists leak when report requires immutability.

### JUnit 5 Example

Assuming `Sale`, `SalesSummary`, and test fixtures from the lesson:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class TeeingTest {
    private static SalesSummary collect(List<Sale> sales) {
        return sales.stream().collect(Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountVnd),
            SalesSummary::new
        ));
    }

    @Test
    void countsAndSumsInOneCollection() {
        List<Sale> input = List.of(
            new Sale("A", "Books", 100, true),
            new Sale("B", "Books", 200, false)
        );

        SalesSummary report = collect(input);
        assertEquals(2, report.count());
        assertEquals(300, report.revenueVnd());
    }

    @Test
    void emptySourceHasNeutralCountAndSum() {
        SalesSummary report = collect(List.of());
        assertEquals(0, report.count());
        assertEquals(0, report.revenueVnd());
    }

    @Test
    void parallelHasSameExactIntegerResult() {
        List<Sale> input = List.of(
            new Sale("A", "Books", 100, true),
            new Sale("B", "Books", 200, false)
        );

        SalesSummary result = input.parallelStream().collect(
            Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Sale::amountVnd),
                SalesSummary::new
            )
        );

        assertEquals(2, result.count());
        assertEquals(300, result.revenueVnd());
    }
}
```

This is an **illustrative test sample** using JUnit 5 (a test dependency outside Java SE). It does not replace domain Content QA, integration testing, or full-system performance benchmarks.

### Do Not Test Using Side Effects Inside Accumulators

Do not count log prints from `peek` or side-effecting callbacks to "prove" every element was touched exactly once under all Stream optimizations and execution modes. Test **result values and data contracts**; when source traversal counts must be measured, use purposeful benchmarks/instrumentation while remembering pipelines may optimize.

## 26. Common Misconceptions and Pitfalls

| Misconception | What to remember | Better approach |
| --- | --- | --- |
| "`teeing` runs two independent Streams" | Both downstreams share the source in one collect | Specify a single terminal operation |
| "`teeing` runs only one operation per element" | Each element is fed to both downstreams | Account for the cost of both accumulators |
| "`teeing` automatically beats `summarizingLong`" | Summarizing computes those stats in one accumulator | Pick the specialized collector when sufficient |
| "Both downstreams must return the same type" | `R1` and `R2` can differ | Use `merger` to create a meaningful `R` type |
| "`maxBy` always has a result" | Empty Stream yields `Optional.empty()` | Retain Optional or define an explicit fallback |
| "`teeing` drops `null` automatically" | Downstream mappers can throw NPE | Validate/filter per contract |
| "Upstream `filter` and downstream `filtering` are identical" | Upstream applies to both; downstream applies to that branch | Place policy at the right layer |
| "`groupingBy` auto-generates reports for all categories" | Only categories present appear | Backfill empty groups if required |
| "`partitioningBy` only includes encountered Boolean keys" | Both Boolean keys are always present | Handle empty branch reports |
| "`teeing` always preserves display order" | Depends on source/collectors and `UNORDERED` | Choose ordered collectors/collections explicitly |
| "Merger runs after every element" | Merger combines two completed results | Do not put per-element updates in merger |
| "Parallel collection into a shared list is safe" | Custom accumulators may not be thread-safe | Follow supplier/accumulator/combiner rules |
| "`summingLong` never overflows" | `long` is still finite | Use `BigInteger`/`BigDecimal` when needed |
| "`toList` output is always immutable" | `Collectors.toList()` makes no immutability promise | Build snapshots per contract |
| "Use `teeing` on Java 8" | Standard API appeared in Java 12 | Use summarizing or another collector |
| "One source pass guarantees atomic I/O reads" | Not a transaction or source snapshot | Define I/O and error boundaries |
| "Collectors replace business policy" | Types/collectors do not decide metric meaning | Define data, units, and filtering explicitly |

## 27. Decision Flow for Whether to Use `teeing`

When facing "compute two results at once", ask:

1. **Do both results come from the same stream of elements?** If not, `teeing` may not fit.
2. **Is the source re-traversable?** With a single-use `Stream`, joint collection has clear value.
3. **Does a specialized collector already exist?** `summarizingLong` may suffice for count/sum/min/max/average over one attribute.
4. **Do both branches share the same filter policy?** Use `filter` beforehand if identical, downstream `filtering` if different.
5. **Do downstreams retain large data?** Two `toList()` downstreams can consume nearly double the retained memory.
6. **Can a result be absent?** Check `maxBy`/`minBy` and `Optional` for empty inputs.
7. **Is the merger's return type domain-meaningful?** Prefer named report classes/records over `Object[]` arrays.
8. **Are there side effects in callbacks?** If so, separate them or specify lifecycle/coordination explicitly.
9. **Is parallel execution allowed?** Collectors, combiners, and arithmetic must satisfy associativity contracts.
10. **What Java version is targeted?** `teeing` requires Java 12+.
11. **Is high numeric precision needed?** `long`/`double` do not fit every money/numeric domain.
12. **Is there a justified optimization need?** Measure before writing overly complex custom collectors.

## 28. Practice Exercises

### Exercise 1 — Explaining Single-Pass Collection

Why can the snippet below compute two values from the same `Stream`?

```java
String result = java.util.stream.Stream.of(2, 3, 5).collect(
    java.util.stream.Collectors.teeing(
        java.util.stream.Collectors.counting(),
        java.util.stream.Collectors.summingInt(Integer::intValue),
        (count, sum) -> count + ":" + sum
    )
);
```

**Answer:** `teeing` creates a composed collector. Within one `collect` terminal operation, elements are supplied to both downstreams; each downstream's final result goes to the merger. Output is `"3:10"`, without reusing a consumed Stream.

### Exercise 2 — Predicting Types

With `Collectors.teeing(counting(), joining(", "), (count,text) -> ...)` used on `Stream<String>`, what can `R1`, `R2`, and the output type be?

**Answer:** `R1` is `Long`, `R2` is `String`, and `R` is determined by the merger: it can be `String` or a custom report type. The two downstreams do not need the same result type.

### Exercise 3 — Empty Stream and Max

Why can writing `max.get()` in a merger fail?

**Answer:** `maxBy` returns `Optional.empty()` on an empty source. Calling `get()` unconditionally throws `NoSuchElementException`. Keep Optional in the report or provide a business-defined fallback.

### Exercise 4 — Two Filter Policies

A system needs to **count all transactions**, yet only **sum paid transactions**. Is placing `filter(Sale::paid)` before `teeing` correct?

**Answer:** No, because then `count` would count only paid transactions. Use `teeing(counting(), filtering(Sale::paid, summingLong(Sale::amountVnd)), ...)` so each downstream enforces its intended policy.

### Exercise 5 — Grouped Report

Describe how to obtain `Map<String, SalesSummary>` where each key is a category and each value holds count and sum.

**Answer:** Use `groupingBy(Sale::category, teeing(counting(), summingLong(Sale::amountVnd), SalesSummary::new))`. Groups arise from data; absent categories do not automatically get values.

### Exercise 6 — Boolean Branches

With `partitioningBy(Sale::paid, teeing(...))`, if there are zero unpaid transactions, does the `Map` have a value for key `false`?

**Answer:** Yes. `partitioningBy` populates both Boolean keys; the empty branch's downstream with counting/summingLong yields count/sum equal to 0.

### Exercise 7 — Picking a Simpler API

If count, sum, min, and max of the same `long` attribute are needed, must you nest two or three layers of `teeing`?

**Answer:** No. `Collectors.summarizingLong` provides all those metrics in one accumulator. If an immutable report is needed, use `collectingAndThen` to transform the result.

### Exercise 8 — Overflow

Given two elements `1_500_000_000`, does `summingInt` return an accurate sum of 3 billion?

**Answer:** No. `int` cannot hold 3 billion, so the sum overflows. Use `summingLong(Integer::longValue)` if `long` suffices; for larger values, use exact arithmetic suited to the domain.

### Exercise 9 — Should the Merger Write to a Database?

A team wants to send an email directly inside `(count,sum) -> {...}` of `teeing`. Why is this design hard to control?

**Answer:** It mixes data collection with I/O, making testing and exception/retry handling harder. It is better to return a `SalesSummary` and send the email in an orchestration step with its own contract.

### Exercise 10 — Java 11

A project runs Java 11 and needs two metrics over one Stream. Can it call Java SE's `Collectors.teeing`?

**Answer:** No, the API arrived in Java 12. You can use `summarizingLong` if suitable, write `Collector.of`, or run two passes on a re-traversable collection; never reuse the same Stream object.

### Exercise 11 — Result Order

Does `teeing(counting(), mapping(Sale::category, toSet()), ...)` guarantee the category set iterates in element-encounter order?

**Answer:** No. `toSet` promises no iteration order. If a report needs ordering, select a collector and data structure with explicit ordering contracts and test accordingly.

### Exercise 12 — Parallelism and Combiners

A custom collector shares one global mutable `ArrayList` as its accumulator across all threads and is passed into `teeing`. Is switching to `parallelStream` safe?

**Answer:** Not by default. Collectors must create and manage state per concurrency and combiner rules; mutating an unprotected shared list risks data races. `teeing` does not fix a broken child collector.

## 29. Summary

**`Collectors.teeing` (Java 12+) is a composed collector**: each source element is delivered to two downstream collectors, and the two finalized results (which may have different types) are passed to a `BiFunction` to construct the final report. It lets you **compute two results in one terminal operation** and is especially useful when the input is a single-use Stream.

However, `teeing` does not mean only one computation occurs: both downstreams still perform their own work, may hold separate memory, throw errors, or use accumulations unsuitable for parallel execution. For statistics over the same numeric field, `summarizingLong`/`summaryStatistics` can be simpler. For potentially missing results, keep `Optional` or define fallbacks; for bad data, establish `null`/validation policies before collection; for money, watch `long` overflow and precision.

In functional design, the best use is picking **two aggregations with clear contracts**, merging them into a **business-meaningful result value**, keeping callbacks free of unintended side effects, and placing I/O at system boundaries. **A single pass over the source is a practical benefit; correctness, data semantics, and maintainability are what determine whether `teeing` should be used.**
