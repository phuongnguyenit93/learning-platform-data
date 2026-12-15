# Reducing within a group with `Collectors.groupingBy` (Java 8)

> **Context:** **Data Grouping** topic in Java 8. `Collectors.reducing` is an official Java Stream API and remains usable on modern JDKs. This lesson covers only currently valid usage and principles; examples use Java 8 syntax and run on JDK 17+.

## 1. Learning outcomes

After this lesson, you can:

1. Explain why `reducing(...)` must be placed **in the downstream collector position** of `groupingBy(...)` to compute **one result per group**.
2. Read and choose correctly among the three overloads of `Collectors.reducing`: without identity, with identity, and with identity + mapper.
3. Write programs that compute **revenue, quantity, and maximum element per group** without first collecting all elements into a `List` and processing afterward.
4. Distinguish `Collectors.reducing(...)` from `Stream.reduce(...)` and from specialized collectors such as `summingLong` and `maxBy`.
5. Properly handle `Optional`, groups missing data, associativity of combining functions, and considerations when running parallel streams.

## 2. What does "reducing within a group" mean?

Suppose sales data consists of lines with `category`, `quantity`, and `unitPriceCents`. We want to know:

- What is the total value of the **Book** group?
- What is the total value of the **Toy** group?
- Which line has the highest line total in **each group**?

`groupingBy` determines the **group key** from each element. `reducing` produces **a separate aggregated value for each key**. The model is:

```text
Stream<OrderLine>
       |
       | classifier: OrderLine::category
       v
+---------------------+---------------------+
| Key "Book"          | Key "Toy"           |
| Book OrderLines     | Toy OrderLines      |
+----------+----------+----------+----------+
           |                     |
           v                     v
 downstream reducing       downstream reducing
           |                     |
           v                     v
       Book -> 6900            Toy -> 6400
           \_____________________/
                     |
           Map<String, Long>
```

At the API level, this is a **multi-level reduction**: the outer layer groups elements, and the inner layer reduces the values belonging to each group.

General form:

```java
Map<K, D> result = source.stream().collect(
        Collectors.groupingBy(
                element -> key,             // classifier: T -> K
                downstreamCollector         // per group T -> D
        )
);
```

When you want to choose the `Map` type, use the three-parameter overload of `groupingBy`:

```java
Map<K, D> result = source.stream().collect(
        Collectors.groupingBy(
                element -> key,
                TreeMap::new,                // mapFactory
                downstreamCollector
        )
);
```

`TreeMap` sorts keys in natural order. If you use only the two-parameter overload of `groupingBy`, do not assume a specific `Map` type or key iteration order created by the implementation.

### How does this differ from standard `groupingBy`?

```java
// Illustrative snippet: assuming List<OrderLine> lines exists.
Map<String, List<OrderLine>> groups = lines.stream().collect(
        Collectors.groupingBy(OrderLine::category));

// Each group is reduced directly during collect.
Map<String, Long> totals = lines.stream().collect(
        Collectors.groupingBy(
                OrderLine::category,
                Collectors.reducing(
                        0L,
                        OrderLine::lineTotalCents,
                        Long::sum)));
```

In the first case, the `Map` holds a **`List<OrderLine>`** per group. In the second case, the `Map` holds a **`Long` total line amount** per group. The latter avoids building group lists just to compute sums; this is especially useful when there are many groups, large datasets, or the result is a compact value.

## 3. Three overloads of `Collectors.reducing`

Each overload returns a `Collector` for use with `Stream.collect(...)` or as a downstream of `groupingBy`.

| Overload | Result type per group | When it fits |
| --- | --- | --- |
| `reducing(BinaryOperator<T> op)` | `Optional<T>` | Choosing min/max element with no natural identity |
| `reducing(T identity, BinaryOperator<T> op)` | `T` | Combining elements **already of the same type** as the result |
| `reducing(U identity, Function<T,U> mapper, BinaryOperator<U> op)` | `U` | Mapping each element of type `T` to type `U` and then combining |

In the third row, the table writes `Function<T,U>` for readability; the actual Java signature uses wildcards `Function<? super T, ? extends U>`. Each overload is analyzed below.

### 3.1. `reducing(op)` — no identity, `Optional<T>` result

Example finding the line with the **largest line total** in each group:

```java
Comparator<OrderLine> byTotal =
        Comparator.comparingLong(OrderLine::lineTotalCents);

Map<String, Optional<OrderLine>> largest = lines.stream().collect(
        Collectors.groupingBy(
                OrderLine::category,
                Collectors.reducing(BinaryOperator.maxBy(byTotal))));
```

- `BinaryOperator<OrderLine>` takes **two `OrderLine`s** and picks one `OrderLine` according to the comparator.
- Each group's result is `Optional<OrderLine>` because this overload has no neutral identity value valid for every case.
- A group absent from the data will **not have a key** in the `Map`; `Optional.empty()` is also a valid result when `reducing(op)` is used directly on an empty stream.
- If multiple values tie, the comparator must add a tie-breaker rule when business logic requires a deterministic choice. For example, you can use `thenComparing(OrderLine::name)` or a stable unique identifier.

If the goal is simply getting the largest element of each group, `Collectors.maxBy(comparator)` expresses intent more clearly and returns the same `Optional` type.

### 3.2. `reducing(identity, op)` — combining values already of the same type

Suppose you want to compute the total quantity per group, while each original element is `OrderLine`. First, `mapping` converts `OrderLine`s to `Integer`, and then `reducing` sums them:

```java
Map<String, Integer> quantities = lines.stream().collect(
        Collectors.groupingBy(
                OrderLine::category,
                Collectors.mapping(
                        OrderLine::quantity,
                        Collectors.reducing(0, Integer::sum))));
```

With the `mapping` downstream, elements reaching `reducing` are already `Integer`. `identity = 0` is the neutral element for addition, and `Integer::sum` is an associative combining operation.

Do not write `reducing(0, (sum, line) -> sum + line.quantity())` directly on `Stream<OrderLine>`: the two-parameter overload requires **identity, reduced elements, and result** to all have the same type `T`; here `Integer` and `OrderLine` are two different types.

### 3.3. `reducing(identity, mapper, op)` — combining after type transformation

This is usually the most direct form when used with `groupingBy`:

```java
Map<String, Long> revenue = lines.stream().collect(
        Collectors.groupingBy(
                OrderLine::category,
                Collectors.reducing(
                        0L,                         // U: Long
                        OrderLine::lineTotalCents,  // T -> U
                        Long::sum                   // U + U -> U
                )));
```

Where:

- `T = OrderLine`, `K = String`, `U = Long`.
- `identity` is `0L`, neutral for `Long::sum`.
- `mapper` is `OrderLine::lineTotalCents`; the line total equals quantity times unit price.
- `op` is `Long::sum`; it combines **two `Long`s**, including partial results when data is processed in parallel.

**Key distinction:** the three-parameter overload of **`Collectors.reducing(identity, mapper, op)`** differs from the three-parameter overload of **`Stream.reduce(identity, accumulator, combiner)`**:

| Property | `Collectors.reducing(identity, mapper, op)` | `Stream.reduce(identity, accumulator, combiner)` |
| --- | --- | --- |
| Where used? | Inside `collect` or as downstream of `groupingBy` | Called directly on a `Stream` |
| Second parameter | `Function<T,U>`: maps element to `U` | `BiFunction<U,T,U>`: combines partial result with element |
| Third parameter | `BinaryOperator<U>`: merges two mapped values | `BinaryOperator<U>`: merges two partial results |
| Return value | A `Collector<T,?,U>` | A value `U` |

Use syntax matching the API type; do not mistakenly pass a two-argument lambda to the `mapper` parameter of `Collectors.reducing`.

## 4. Complete Java example: three ways of reducing per group

Fixed dataset of five rows:

| Category | Item name | Quantity | Unit price (cents) | Line total (cents) |
| --- | --- | ---: | ---: | ---: |
| Book | Java Core | 2 | 1500 | 3000 |
| Toy | Puzzle | 3 | 1000 | 3000 |
| Book | Streams | 1 | 2400 | 2400 |
| Toy | Blocks | 2 | 1700 | 3400 |
| Book | Java Core | 1 | 1500 | 1500 |

In this lesson, units are **cents** (integers) to avoid binary floating-point representation errors from `double`. The program computes:

1. Revenue by `category` with `reducing(identity, mapper, op)`.
2. Total quantity by `category` with `mapping(..., reducing(identity, op))`.
3. Line with the largest total by `category` with `reducing(op)`.
4. Comparison of sequential vs. parallel results, plus empty-source verification.

**Save all the code below as `GroupReducingDemo.java`:**

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.function.BinaryOperator;
import java.util.stream.Collectors;

public class GroupReducingDemo {
    static final class OrderLine {
        private final String category;
        private final String name;
        private final int quantity;
        private final long unitPriceCents;

        OrderLine(String category, String name, int quantity,
                  long unitPriceCents) {
            this.category = category;
            this.name = name;
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        String category() { return category; }
        String name() { return name; }
        int quantity() { return quantity; }

        long lineTotalCents() {
            return Math.multiplyExact((long) quantity, unitPriceCents);
        }

        @Override
        public String toString() {
            return name + " (" + lineTotalCents() + " cents)";
        }
    }

    public static void main(String[] args) {
        List<OrderLine> lines = Arrays.asList(
                new OrderLine("Book", "Java Core", 2, 1500),
                new OrderLine("Toy", "Puzzle", 3, 1000),
                new OrderLine("Book", "Streams", 1, 2400),
                new OrderLine("Toy", "Blocks", 2, 1700),
                new OrderLine("Book", "Java Core", 1, 1500));

        // (1) OrderLine -> Long -> sum(Long) per category.
        Map<String, Long> revenueByCategory = lines.stream().collect(
                Collectors.groupingBy(
                        OrderLine::category,
                        TreeMap::new,
                        Collectors.reducing(
                                0L, OrderLine::lineTotalCents, Long::sum)));

        // (2) OrderLine -> Integer via mapping, then reducing.
        Map<String, Integer> quantityByCategory = lines.stream().collect(
                Collectors.groupingBy(
                        OrderLine::category,
                        TreeMap::new,
                        Collectors.mapping(
                                OrderLine::quantity,
                                Collectors.reducing(0, Integer::sum))));

        // (3) No identity: at most one OrderLine/group, wrapped in Optional.
        Comparator<OrderLine> byLineTotal = Comparator
                .comparingLong(OrderLine::lineTotalCents)
                .thenComparing(OrderLine::name);

        Map<String, Optional<OrderLine>> largestByCategory =
                lines.stream().collect(Collectors.groupingBy(
                        OrderLine::category,
                        TreeMap::new,
                        Collectors.reducing(BinaryOperator.maxBy(byLineTotal))));

        Map<String, String> largestLabels = new TreeMap<>();
        largestByCategory.forEach((category, item) ->
                largestLabels.put(
                        category, item.map(OrderLine::toString).orElse("none")));

        // Each collect uses a NEW stream.
        Map<String, Long> parallelRevenue = lines.parallelStream().collect(
                Collectors.groupingBy(
                        OrderLine::category,
                        TreeMap::new,
                        Collectors.reducing(
                                0L, OrderLine::lineTotalCents, Long::sum)));

        Map<String, Long> emptyGroups =
                Collections.<OrderLine>emptyList().stream().collect(
                        Collectors.groupingBy(
                                OrderLine::category,
                                TreeMap::new,
                                Collectors.reducing(
                                        0L, OrderLine::lineTotalCents, Long::sum)));

        System.out.println("Revenue (cents): " + revenueByCategory);
        System.out.println("Quantities: " + quantityByCategory);
        System.out.println("Largest lines: " + largestLabels);
        System.out.println("Parallel equal: "
                + revenueByCategory.equals(parallelRevenue));
        System.out.println("Empty groups: " + emptyGroups);

        if (!Long.valueOf(6900L).equals(revenueByCategory.get("Book"))
                || !Long.valueOf(6400L).equals(revenueByCategory.get("Toy"))
                || !Integer.valueOf(4).equals(quantityByCategory.get("Book"))
                || !Integer.valueOf(5).equals(quantityByCategory.get("Toy"))
                || !"Java Core (3000 cents)".equals(largestLabels.get("Book"))
                || !"Blocks (3400 cents)".equals(largestLabels.get("Toy"))
                || !revenueByCategory.equals(parallelRevenue)
                || !emptyGroups.isEmpty()) {
            throw new AssertionError("Wrong grouped reducing result");
        }

        System.out.println("Checks passed.");
    }
}
```

Compile and run with JDK 17+; `--release 8` verifies the example uses Java 8–compatible APIs/syntax:

```bash
javac --release 8 GroupReducingDemo.java
java GroupReducingDemo
```

**Expected stdout (calculations and execution verified on OpenJDK 24):**

```text
Revenue (cents): {Book=6900, Toy=6400}
Quantities: {Book=4, Toy=5}
Largest lines: {Book=Java Core (3000 cents), Toy=Blocks (3400 cents)}
Parallel equal: true
Empty groups: {}
Checks passed.
```

Because `TreeMap::new` is used, the **key** order (`Book` then `Toy`) in the printed output is fixed in lexicographical order. Aggregated results do not depend on the actual execution order of individual `parallelStream()` tasks.

## 5. Computing each group by hand to grasp the essence

### 5.1. Book revenue

The three `Book` lines have totals:

```text
Java Core  = 2 × 1500 = 3000
Streams    = 1 × 2400 = 2400
Java Core  = 1 × 1500 = 1500
Book total = 0 + 3000 + 2400 + 1500 = 6900
```

`Toy` data:

```text
Puzzle     = 3 × 1000 = 3000
Blocks     = 2 × 1700 = 3400
Toy total  = 0 + 3000 + 3400 = 6400
```

Each group starts with its own `0L` identity for that group's reduction. Revenue from the Book group never bleeds into the Toy group.

### 5.2. Total quantity

`Book` has `2 + 1 + 1 = 4` units; `Toy` has `3 + 2 = 5`. Because `mapping(OrderLine::quantity, ...)` converts lines to `Integer`, `reducing(0, Integer::sum)` has everything it needs to sum quantities without knowing the structure of `OrderLine`.

### 5.3. Largest line by line total

- `Book`: `Java Core` quantity 2, total 3000, greater than 2400 and 1500.
- `Toy`: `Blocks` total 3400, greater than `Puzzle` total 3000.

`reducing(BinaryOperator.maxBy(byLineTotal))` retains a single `OrderLine` satisfying the comparator per group, without creating a list of top candidates. `thenComparing(OrderLine::name)` handles ties in line total with different names: the name later in lexicographical order is chosen. If business rules require determinism down to individual records, include a unique identifier in the comparator.

## 6. Empty groups, identity, and `Optional`

These are three distinct points that are easy to confuse:

**A. No element has key `"Book"`**

`groupingBy` does not create a `Book` group on its own. Thus the result may **lack the key** `Book`, rather than defaulting to `Book=0` or `Book=Optional.empty()`.

```java
long bookRevenue = revenueByCategory.getOrDefault("Book", 0L);
```

Only use `0L` as a default when business logic treats "no transactions" as equivalent to "zero revenue"; if missing data must be distinguished, check `containsKey`.

**B. Entire input is empty**

`Collections.<OrderLine>emptyList().stream()` with `groupingBy` returns an **empty Map** `{}`. The `reducing` identity does not generate any group keys on its own.

**C. A `reducing(op)` collector run directly on an empty stream**

```java
Optional<Integer> maximum = Stream.<Integer>empty()
        .collect(Collectors.reducing(Integer::max));
// maximum.isPresent() == false
```

The no-identity overload returns `Optional.empty()` when there are no elements. When used inside a group actually created by `groupingBy`, that group has at least one input element, so the `Optional` normally has a value provided data/combiner do not contain `null`. Keep the `Optional` type per its contract instead of calling `get()` unchecked.

## 7. Rules that keep reducing correct in parallel execution

When `parallelStream()` processes data, the Stream may split the source into segments, compute partial results, and combine them. For the `Book` group, a hypothetical split is:

```text
Branch A: 3000 + 2400 = 5400
Branch B: 1500
Combine:  5400 + 1500 = 6900
```

Another execution might evaluate `3000 + (2400 + 1500)`, still yielding `6900` because addition is associative. The number of splits and execution order are not guaranteed.

A valid reducing operation must satisfy:

1. **Neutral identity:** for `op`, `op(identity, x) = op(x, identity) = x`. For instance, `0L` for addition, `1L` for multiplication (when semantically appropriate).
2. **Associativity:** `op(op(a,b),c) = op(a,op(b,c))`. Integer addition satisfies this; subtraction does not.
3. **Pure/stateless functions, non-interfering:** `mapper` and `op` must not modify input collections or rely on external mutable state to determine results.
4. **Compatible value types and identity:** mapper output must belong to `U`, and `op` must genuinely combine two `U`s into a `U`. Do not pick an identity like a "100 surcharge" expecting it to be added only once regardless of branch splits.

**Identity counterexample:**

```java
// WRONG: 100L is not an identity element for addition.
Collectors.reducing(100L, OrderLine::lineTotalCents, Long::sum)
```

In a sequential run, every group gets +100 added; when split/merged in parallel execution, the identity may participate in multiple partial results and introduce larger discrepancies. If a flat fee must be added **per group**, reduce with `0L` first and apply the fee once **after** obtaining each group's sum.

**Combining function counterexample:**

```java
// WRONG if the goal is summation: subtraction is not associative.
Collectors.reducing(0L, OrderLine::lineTotalCents, (a, b) -> a - b)
```

Do not try to use `synchronized` or `AtomicLong` to "fix" a reduction that violates algebraic laws. Synchronization mechanisms cannot repair an invalid combining operation.

**For real monetary values:** `long` represents cents accurately within 64-bit integer range, yet `Long::sum` can still **overflow** if sums become huge. When decimal/multi-currency amounts are required, standardize currency units, rounding rules, and use `BigDecimal` or integers with overflow checking (`Math.addExact`), depending on business requirements. Do not use `double` for exact monetary units.

## 8. Combining reducing with other downstream collectors

### 8.1. Reducing inside two levels of grouping

When you want **revenue by category and then by item name**:

```java
Map<String, Map<String, Long>> nested = lines.stream().collect(
        Collectors.groupingBy(
                OrderLine::category,
                Collectors.groupingBy(
                        OrderLine::name,
                        Collectors.reducing(
                                0L, OrderLine::lineTotalCents, Long::sum))));
```

Result by values:

```text
Book:
  Java Core -> 4500
  Streams   -> 2400
Toy:
  Puzzle    -> 3000
  Blocks    -> 3400
```

This is an **illustrative snippet** using the `OrderLine` class and `lines` variable from the main example. Two levels of `groupingBy` may produce `Map`s with unspecified key order if no `mapFactory` is provided, yet the sum values are still accurate. No intermediate `Map<String, List<OrderLine>>` is needed.

### 8.2. Transforming `Optional` results into application types

`Collectors.collectingAndThen` lets you convert a downstream's result after reduction completes:

```java
Map<String, String> mostExpensiveName = lines.stream().collect(
        Collectors.groupingBy(
                OrderLine::category,
                Collectors.collectingAndThen(
                        Collectors.reducing(BinaryOperator.maxBy(byLineTotal)),
                        optional -> optional.map(OrderLine::name)
                                            .orElse("none"))));
```

Because a group exists only when elements are present, the `"none"` case rarely occurs in this valid dataset; still, handling `Optional` per the API contract is good practice. Do not assume missing keys in the `Map` will be added with value `"none"`.

### 8.3. When `reducing` is not the best choice

Java provides specialized, more concise collectors for common reductions:

| Needed per group | Preferred downstream |
| --- | --- |
| Integer sum | `summingInt` / `summingLong` |
| Element count | `counting` |
| Min/max by comparator | `minBy` / `maxBy` |
| Count, sum, min, max, average stats | `summarizingInt` / `summarizingLong` |
| Average | `averagingInt` / `averagingLong` |
| Joining strings with delimiter | `mapping(..., joining(...))` |
| List/set | `toList` / `toSet` (Java 8 collectors) |

Concise example of revenue per group:

```java
Map<String, Long> revenue = lines.stream().collect(
        Collectors.groupingBy(
                OrderLine::category,
                Collectors.summingLong(OrderLine::lineTotalCents)));
```

Specialized collectors can reduce boxing and express business intent more clearly. Use `reducing` when learning the general mechanism, combining with a custom associative operation, or expressing a map-reduce step lacking a dedicated collector.

**Easily confused names:** `Collectors.toList()` is a collector available since Java 8. `Stream.toList()` is an API added in a newer Java version; the examples here avoid it to preserve Java 8 compatibility.

## 9. Common production mistakes

| Mistake | What happens | How to handle |
| --- | --- | --- |
| Using `groupingBy(classifier)` and looping all `List`s just to get sums | Allocates unnecessary intermediate lists | Pass `summingLong` or `reducing` downstream |
| Writing `Collectors.reducing(0, (sum, line) -> ...)` for `OrderLine` | Type mismatch on two-argument overload | Use `reducing(0, mapper, op)` overload or `mapping` first |
| Using `null` as a group key | Can throw `NullPointerException` in `groupingBy` | Normalize keys or map missing values to an explicit `"unknown"` value beforehand |
| Calling `map.get("Book")` and treating `null` as `0` | Confuses absent group with zero-sum group | Use `containsKey` or `getOrDefault` per business rules |
| Ignoring `Optional` and calling `get()` unchecked | Can throw `NoSuchElementException` | Use `map`, `orElse`, `orElseThrow` as required |
| Wrong identity (e.g., 100 for addition) | Incorrect across multiple groups/branches | Use neutral identity; apply fees/adjustments afterward |
| Non-associative combiner | Result depends on how data is split | Fix the combining function; never rely on call order |
| Merging by mutating a shared `ArrayList` | Risks races and corrupt results | Use `toList` collector or `collect` per contract |
| Calling `parallelStream` blindly for speed | Map splitting/merging overhead can cost more | Benchmark on real workloads and hardware |
| Relying on `HashMap` print order | Flaky tests and logs | Use `TreeMap::new` when key ordering is needed |

### Do you need `groupingByConcurrent`?

`Collectors.groupingByConcurrent` serves certain parallel collection scenarios where encounter order is unneeded; it is a valid current API. However, it is **not a default drop-in replacement** for `groupingBy`:

- Output groups do not share the ordering guarantees of `TreeMap`.
- Problems requiring deterministic order or order-sensitive downstream state need separate consideration.
- Efficiency depends on key distribution, worker contention, mapper/combiner cost, and dataset size.

For most small or medium reporting tasks, start with `stream()` and a simple collector, and switch to parallel only after proving correctness and measuring performance.

## 10. Practice exercises and verification

**Exercise 1.** Using the table in Section 4, compute by hand:

- Total amount per category.
- Total quantity per category.
- Line with the largest total per category.

Compare with the stdout shown. Explain why `Book=6900` even though `Book` only has 4 units.

**Exercise 2.** Add `new OrderLine("Book", "Testing", 2, 500)` to the data. What does Book's total revenue become? Does Book's highest-total line change? (Answer: `7900`; it remains `Java Core` with total `3000`.)

**Exercise 3.** Change the revenue-summing downstream to `Collectors.summingLong(OrderLine::lineTotalCents)`. Do the per-group results change? (No, given identical data and numeric bounds.)

**Exercise 4.** Write a `Map<String, Long>` computing **revenue by item name** instead of category by changing the classifier to `OrderLine::name`. `Java Core` totals `4500` because the two lines with the same name are merged.

**Exercise 5.** Put `reducing(100L, mapper, Long::sum)` and compare sequential vs. parallel results. Explain using the identity rule why this cannot be used to add a surcharge exactly once.

**End-of-lesson self-check:**

1. Why can `Collectors.reducing(identity, mapper, op)` accept `Stream<OrderLine>` yet return `Long`?
2. Why does `groupingBy(..., reducing(op))` produce `Map<K, Optional<T>>`?
3. When the source is empty, why does `groupingBy(..., reducing(0L, ...))` return `{}` instead of generating `{"Book": 0}`?
4. When summing line totals, which three properties keep the result independent of branch splitting?
5. When do `summingLong` or `maxBy` express intent more clearly than `reducing`?

**Answer hints:** (1) `mapper` converts type `T` to `U` before combining; (2) the no-identity overload must represent the case of zero elements; (3) `groupingBy` creates keys only for keys observed in data; (4) neutral identity, associative combiner, and stateless/non-interfering functions; (5) when only standard summing or extrema are needed.

## Valid standard references

- [Oracle Java SE 25 — `Collectors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): three overloads of `reducing`, `groupingBy`, `mapping`, `summingLong`, `maxBy`, `collectingAndThen`.
- [Oracle Java SE 25 — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `collect` and `reduce`, differences between accumulator/combiner and terminal reduction.
- [Oracle Java SE 25 — `java.util.stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): reduction, ordering, associativity, parallel/concurrent collectors.
- [Java 8 — `Collectors`](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/Collectors.html): reference for the original Java 8 API.

**Core takeaway:** `groupingBy` partitions elements by key; **downstream `reducing` computes one value per key**. Choosing the right overload, identity, mapper, and combining function makes results clear, accurate in both sequential and parallel runs, and free of unnecessary group lists.
