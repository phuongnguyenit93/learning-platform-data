# partitioningBy to Split Data by a Condition

In a data processing program, we often need to split a list into **two groups based on the same true/false question**: paid vs. unpaid orders, transactions over a limit vs. under, passing vs. failing tests, or records ready to process vs. needing review. We could write two separate `filter` operations, yet that forces readers to mentally link the two conditions and may require traversing the data source twice.

The Java Stream API provides `Collectors.partitioningBy` to express this operation directly. It takes a `Predicate<T>` and collects elements into a `Map<Boolean, ...>`: key `true` holds elements satisfying the condition, and key `false` holds elements not satisfying it. By passing an additional **downstream collector**, each group need not be a list — it can be a count, sum, set of IDs, summary statistics, or another aggregate structure.

This lesson belongs to the **Collector** chapter in the **FUNCTIONAL_PROGRAMMING** module. The goal is to understand `partitioningBy` as a **binary partition**, connecting it to higher-order functions, `Predicate`, pure functions, folding (*fold/reduce*), and memory trade-offs. You will learn to choose between `partitioningBy`, `filter`, and `groupingBy`, understand the guarantee on the two Boolean keys, design semantically sound downstreams, and avoid relying on side effects or callback execution order.

> **Key idea:** `partitioningBy(predicate)` splits all elements into two sides of **the same condition**, returning a Map containing **both `true` and `false` keys** even when one side is empty. `partitioningBy(predicate, downstream)` keeps that split, while changing **how data is aggregated inside each side**.

## 1. Problem: One Dataset, Two Mutually Exclusive Groups

Suppose a sales system needs to process orders by payment status. We use a simple data model, storing amounts as `long` in the smallest currency unit to avoid floating-point numbers for money.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

record Order(
        String id,
        String customerId,
        long amountCents,
        boolean paid
) {
    Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(customerId, "customerId");
        if (id.isBlank() || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "Order ID and customer ID cannot be blank");
        }
        if (amountCents < 0) {
            throw new IllegalArgumentException(
                    "Amount cannot be negative");
        }
    }
}

List<Order> orders = List.of(
        new Order("O-101", "C-A", 120_000L, true),
        new Order("O-102", "C-B",  80_000L, false),
        new Order("O-103", "C-A",  50_000L, true),
        new Order("O-104", "C-C",       0L, false),
        new Order("O-105", "C-A", 200_000L, false)
);
~~~

This sample list will be reused in subsequent examples. Later snippets assume `Order`, the `orders` variable, and necessary imports are present; snippets can be placed inside `main` or a Java 17+ method.

Problem: produce **one result** containing both paid and unpaid orders.

~~~java
Map<Boolean, List<Order>> byPayment = orders.stream()
        .collect(Collectors.partitioningBy(Order::paid));

System.out.println(
        byPayment.get(true).stream().map(Order::id).toList()
);
// [O-101, O-103]

System.out.println(
        byPayment.get(false).stream().map(Order::id).toList()
);
// [O-102, O-104, O-105]
~~~

`Order::paid` is a *method reference*, equivalent to `order -> order.paid()`. Both match `Predicate<Order>`: taking an `Order` and returning `boolean`.

We avoid writing an `if` inside a loop to maintain two lists manually. Intent sits directly in the expression: **partition by true/false of the paid condition**.

## 2. Definition and Two Key Overloads

In `java.util.stream.Collectors`, there are two main overloads:

~~~java
static <T> Collector<T, ?, Map<Boolean, List<T>>>
partitioningBy(Predicate<? super T> predicate);

static <T, D, A> Collector<T, ?, Map<Boolean, D>>
partitioningBy(
        Predicate<? super T> predicate,
        Collector<? super T, A, D> downstream
);
~~~

These are **conceptual signatures** to explain types; when using them, call `Collectors.partitioningBy(...)` rather than reimplementing the two methods.

Parameters:

- `T`: source element type, such as `Order`.
- `Predicate<? super T>`: classification predicate, returning `true` or `false` for each element.
- `D`: result type of **each partition** when using a downstream collector.
- `A`: internal accumulation type of the downstream collector; usually omitted at the call site.
- Result: `Map<Boolean, List<T>>` without downstream, or `Map<Boolean, D>` with downstream.

Collection is triggered by the **terminal operation** `collect(...)`. `partitioningBy` produces a Collector object describing how to aggregate; it is not an intermediate operation returning a new `Stream`.

~~~java
import java.util.function.Predicate;
import java.util.stream.Collectors;

Predicate<Order> isPaid = Order::paid;

Map<Boolean, List<Order>> result = orders.stream()
        .collect(Collectors.partitioningBy(isPaid));
~~~

If there are `filter`, `map`, or `flatMap` steps before `collect`, `partitioningBy` sees only **the elements reaching the collector** and applies the predicate to the element type at that point.

## 3. Mathematical Model: Partitioning by a Predicate

Given an input set or sequence \(X\) and predicate \(p:X\rightarrow\{\text{false},\text{true}\}\), we have:

\[
X_{\text{true}}=\{x\in X\mid p(x)\},\qquad
X_{\text{false}}=\{x\in X\mid \neg p(x)\}.
\]

The two groups satisfy:

\[
X_{\text{true}}\cap X_{\text{false}}=\varnothing,\qquad
X_{\text{true}}\cup X_{\text{false}}=X.
\]

Under **element multiplicity** in a sequence or list, each input element is placed into exactly one side per the predicate result. If the list contains two value-equal objects, `partitioningBy(...)` with downstream `toList()` retains **both occurrences**, without automatically deduplicating.

~~~text
orders
   |
   | paid(order)?
   |
   +---- true  ----> [O-101, O-103]
   |
   +---- false ----> [O-102, O-104, O-105]
                           |
                           v
                 Map<Boolean, List<Order>>
~~~

Regarding **encounter order**, on an ordered sequential Stream like `List.stream()`, standard `toList` results preserve encounter order within each partition. However, **iteration order over the two Map keys** is not guaranteed: never write logic assuming `false` always iterates before `true`, or vice versa.

The partitioning model requires the predicate to genuinely express a deterministic question for an element. If the predicate reads constantly changing global state, "the set satisfying the condition" ceases to have a stable definition, weakening set-law reasoning.

## 4. Crucial Guarantee: Both `true` and `false` Are Always Present

The most easily overlooked difference of `partitioningBy` is that **the returned Map always has entries for both Boolean keys**, even when one group contains zero elements.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, List<Integer>> onlyPositive = List.of(2, 4, 6)
        .stream()
        .collect(Collectors.partitioningBy(n -> n > 0));

System.out.println(onlyPositive.containsKey(true));  // true
System.out.println(onlyPositive.containsKey(false)); // true
System.out.println(onlyPositive.get(false));         // []
~~~

Even with an empty Stream:

~~~java
Map<Boolean, List<String>> empty = List.<String>of()
        .stream()
        .collect(Collectors.partitioningBy(
                s -> s.length() > 3
        ));

System.out.println(empty.keySet().size()); // 2
System.out.println(empty.get(true));       // []
System.out.println(empty.get(false));      // []
~~~

This lets you represent both sides directly without manually inserting missing keys after collection.

However, distinguish **both keys always present** from **Map mutability**. `Collectors` documentation does not promise a concrete Map class, mutability, serializability, or thread safety of the returned Map. Do not build production logic on an internal JDK implementation class.

### When Downstream Returns a Result Other Than a List

The two-key guarantee still applies when using the downstream overload. Yet the value of an empty group depends on **the downstream collector**: `counting()` yields `0L`; `toList()` yields an empty list; `maxBy(...)` yields `Optional.empty()`; `summarizingLong(...)` yields statistics with `count = 0`.

Therefore, "both keys present" **does not mean** every downstream returns the same default value.

## 5. Comparing Against Two `filter` Calls

Another way to split data is:

~~~java
List<Order> paidOrders = orders.stream()
        .filter(Order::paid)
        .toList();

List<Order> unpaidOrders = orders.stream()
        .filter(order -> !order.paid())
        .toList();
~~~

This is valid when the source can create new Streams. However, two points require consideration:

1. With a `List` source, there are **two pipelines**, typically traversing the data once per filter.
2. With a single-use source such as a file-reading Stream, you cannot invoke two terminal operations on **the same Stream object**.

`partitioningBy` expresses both sides in **one collection operation**:

~~~java
Map<Boolean, List<Order>> both = orders.stream()
        .collect(Collectors.partitioningBy(Order::paid));
~~~

| Need | `filter` | `partitioningBy` |
| --- | --- | --- |
| Need only the matching group | Suitable and direct | Unnecessarily builds the other group |
| Need both groups | Two filters or a manual loop | Expressed in one collector |
| Single-use source | One filter pipeline consumes the source | One pipeline produces both results |
| Must keep every element in one group | Must manually ensure conditions are exact negations | Provides both branches from the same predicate |
| Need only an early match | `filter(...).findFirst()` can short-circuit | `partitioningBy` with `toList` collects all elements reaching it |
| Need counts/aggregations for both groups | Two passes or custom design | Pass a downstream collector |

If you only need **one group** and can short-circuit, `filter` is usually simpler and cheaper. `partitioningBy` is not a mechanical replacement for every `filter`.

## 6. Comparing Against `groupingBy`

`Collectors.groupingBy` uses a classification function, whereas `partitioningBy` is the special case of grouping **by a Boolean condition**.

~~~java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

Map<Boolean, List<Order>> grouped = orders.stream()
        .collect(Collectors.groupingBy(Order::paid));

Map<Boolean, List<Order>> partitioned = orders.stream()
        .collect(Collectors.partitioningBy(Order::paid));
~~~

With `orders` containing both paid and unpaid orders, both results hold corresponding groups. Yet **when one side is missing**, the difference is critical.

~~~java
List<Order> allPaid = List.of(
        new Order("O-201", "C-X", 100L, true)
);

var groupedPaid = allPaid.stream()
        .collect(Collectors.groupingBy(Order::paid));

var partitionedPaid = allPaid.stream()
        .collect(Collectors.partitioningBy(Order::paid));

System.out.println(groupedPaid.containsKey(false));     // false
System.out.println(partitionedPaid.containsKey(false)); // true
System.out.println(partitionedPaid.get(false));         // []
~~~

`groupingBy` creates groups only for keys **actually appearing** in the source, whereas `partitioningBy` always creates both Boolean mappings.

| Criterion | `groupingBy(classifier)` | `partitioningBy(predicate)` |
| --- | --- | --- |
| Input function | `T -> K` | `T -> boolean` |
| Key count | Depends on data/classification | Exactly two Boolean keys |
| Empty groups | Never creates unseen keys | Always includes empty group when needed |
| Splitting > 2 states | Suitable | Not directly suitable |
| Downstream collector | Yes | Yes |
| Map class/mutability guarantees | None by default | None by default |

If an order has statuses `NEW`, `PAID`, `CANCELLED`, and `REFUNDED`, do not force everything into a `paid` predicate if business logic must distinguish all four states. Use `groupingBy(Order::status)` with an appropriate status type.

## 7. Using `counting()` to Count Each Group Without Storing Every Element

The downstream overload lets you replace `List<Order>` with a count:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, Long> counts = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.counting()
        ));

System.out.println(counts.get(true));  // 2
System.out.println(counts.get(false)); // 3
~~~

Result:

~~~text
true  -> 2L  (paid)
false -> 3L  (unpaid)
~~~

With an empty source, `counting()` returns `0L` on both sides:

~~~java
var zeroCounts = List.<Order>of().stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.counting()
        ));

System.out.println(zeroCounts.get(true));  // 0
System.out.println(zeroCounts.get(false)); // 0
~~~

This is an important **memory** shift: if you only need two counts, you avoid storing a list of all orders for each side.

We can view the aggregation logic as a fold:

\[
c_{\text{true}}=\sum_{x\in X}[p(x)],\qquad
c_{\text{false}}=\sum_{x\in X}[\,\neg p(x)\,].
\]

Where \([P]\) equals \(1\) when \(P\) is true and \(0\) when false. For an input of \(N\) elements with none dropped before the collector:

\[
c_{\text{true}}+c_{\text{false}}=N.
\]

This is a **good invariant to test** when using `partitioningBy`.

## 8. `summingLong`: Aggregating Money by Condition

If we need total revenue of paid orders and total value of unpaid orders, we can use downstream `summingLong`.

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, Long> amounts = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.summingLong(Order::amountCents)
        ));

System.out.println(amounts.get(true));  // 170000
System.out.println(amounts.get(false)); // 280000
~~~

With sample data:

~~~text
Paid:       120000 + 50000 = 170000
Unpaid:     80000 + 0 + 200000 = 280000
Both sides total:                450000
~~~

`summingLong` uses `long` addition; if the sum exceeds the `long` range, overflow can occur. For large financial systems or guaranteed exact arithmetic, consider `BigInteger` or `BigDecimal` per domain units/contracts and a collector with a matching merge operation.

**Do not call the sum of unpaid orders collected revenue.** Partitioning separates the two semantics, yet naming the report and interpreting metrics remain business responsibilities.

### Empty Input in Summing

Downstream `summingLong` starts from initial sum `0`. Hence when a side is empty, the sum returns `0L`. This makes sense for addition, yet when business logic must distinguish "no data" from "transactions totaling 0", pair it with a **count** or an appropriate `Optional` type.

## 9. `summarizingLong`: Multiple Statistics per Group

When you simultaneously need count, sum, min, max, and average, downstream `summarizingLong` returns `LongSummaryStatistics`.

~~~java
import java.util.LongSummaryStatistics;
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, LongSummaryStatistics> stats = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.summarizingLong(Order::amountCents)
        ));

LongSummaryStatistics paidStats = stats.get(true);

System.out.println(paidStats.getCount());   // 2
System.out.println(paidStats.getSum());     // 170000
System.out.println(paidStats.getMin());     // 50000
System.out.println(paidStats.getMax());     // 120000
System.out.println(paidStats.getAverage()); // 85000.0
~~~

Sample result table:

| Partition | Orders | Sum (cents) | Min | Max |
| --- | ---: | ---: | ---: | ---: |
| `true` | 2 | 170.000 | 50.000 | 120.000 |
| `false` | 3 | 280.000 | 0 | 200.000 |

For a partition **with zero elements**, `LongSummaryStatistics.getCount()` returns `0`, `getAverage()` returns `0.0`, while `getMin()` and `getMax()` carry **special initial sentinel values** of the statistics class, not real observations. Always check `getCount() > 0` before displaying min/max as meaningful values.

Additionally, `LongSummaryStatistics` is a mutable accumulation object via its methods. If an immutable snapshot is needed for sharing, copy the metrics into a `record` or dedicated report value.

## 10. `mapping`: Extracting Just the Fields Needed for Collection

Sometimes the goal is not retaining whole `Order` objects, only the order IDs on each side. We can combine `partitioningBy` with `Collectors.mapping`.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, List<String>> ids = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.mapping(
                        Order::id,
                        Collectors.toList()
                )
        ));

System.out.println(ids.get(true));  // [O-101, O-103]
System.out.println(ids.get(false)); // [O-102, O-104, O-105]
~~~

General form:

\[
\operatorname{partitioningBy}(p,\operatorname{mapping}(f,d))
\]

meaning **split by predicate `p` first, then transform elements in each partition via `f` and collect with downstream `d`**.

If using `toSet()` instead of `toList()`:

~~~java
import java.util.Set;

Map<Boolean, Set<String>> customerIds = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.mapping(
                        Order::customerId,
                        Collectors.toSet()
                )
        ));
~~~

then the result retains **unique customer IDs** per side. With `toSet`, do not rely on iteration order; the Set implementation and mutability also have no general guarantees from `Collectors.toSet`.

## 11. Downstream `filtering` vs. Upstream `filter`

Java 9 added `Collectors.filtering(predicate, downstream)`, enabling filtering **inside each group**. The distinction from `Stream.filter` before the collector is important.

### Filtering Before Partitioning

~~~java
Map<Boolean, List<Order>> nonZeroOnly = orders.stream()
        .filter(order -> order.amountCents() > 0)
        .collect(Collectors.partitioningBy(Order::paid));
~~~

Order `O-104` with amount `0` is removed **before** splitting into groups. Both sides still exist, yet no longer contain all original orders.

### Partitioning First, Filtering Inside Each Group

~~~java
Map<Boolean, List<Order>> positiveInPartitions = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.filtering(
                        order -> order.amountCents() > 0,
                        Collectors.toList()
                )
        ));
~~~

For `partitioningBy` with the same dataset and the same filter condition, element results can match upstream filtering. Yet **the processing model differs**:

~~~text
upstream filter
  source -> drop elements -> partitioningBy -> two groups

downstream filtering
  source -> partitioningBy -> each group applies filter -> two-group result
~~~

The difference matters even more when downstream uses `groupingBy`: upstream filtering can **drop the grouping key completely**, whereas `Collectors.filtering` inside `groupingBy` preserves encountered keys with **empty result groups**. With `partitioningBy`, both keys are always created anyway, so the main benefit is **expressing per-partition processing policy** and combining with other downstreams.

**Do not confuse `filtering` with the partitioning predicate.** `Order::paid` decides the `true` or `false` side; the predicate inside `filtering` decides which elements are kept in **that side's downstream result**.

## 12. `groupingBy` Nested Inside `partitioningBy`

If two classification layers are needed — for instance, first splitting paid/unpaid orders, then grouping by customer ID — use downstream `groupingBy`.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, Map<String, List<Order>>> byPaymentAndCustomer =
        orders.stream()
              .collect(Collectors.partitioningBy(
                      Order::paid,
                      Collectors.groupingBy(Order::customerId)
              ));
~~~

Semantic result:

~~~text
true:
  C-A -> [O-101, O-103]

false:
  C-B -> [O-102]
  C-C -> [O-104]
  C-A -> [O-105]
~~~

You can retrieve paid orders for customer `C-A`:

~~~java
List<Order> paidByA = byPaymentAndCustomer.get(true)
        .getOrDefault("C-A", List.of());
~~~

Note: **the outer Map** always has both `true`/`false` keys, yet **the inner Map** produced by `groupingBy` only contains customer IDs that actually appeared on that side. If there are no paid orders, `byPaymentAndCustomer.get(true)` is an empty Map.

A design question to ask: **are two Map levels genuinely needed?** If you only need `Map<CustomerId, List<Order>>`, a single `groupingBy` may be simpler. Nested structures are helpful when UI/reports genuinely present two levels.

## 13. `maxBy` and the Meaning of an Empty Partition

To find the highest-value order on each side, use `Collectors.maxBy`.

~~~java
import java.util.Comparator;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

Map<Boolean, Optional<Order>> highest = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.maxBy(
                        Comparator.comparingLong(Order::amountCents)
                )
        ));

System.out.println(highest.get(true).map(Order::id));
// Optional[O-101]

System.out.println(highest.get(false).map(Order::id));
// Optional[O-105]
~~~

In the example:

- The paid partition has `O-101` worth 120,000, greater than `O-103` worth 50,000.
- The unpaid partition has `O-105` worth 200,000, greater than the other two.

With an empty input:

~~~java
var emptyMax = List.<Order>of().stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.maxBy(
                        Comparator.comparingLong(Order::amountCents)
                )
        ));

System.out.println(emptyMax.get(true));  // Optional.empty
System.out.println(emptyMax.get(false)); // Optional.empty
~~~

This is a far more accurate representation than a non-existent "default order". **Never call `get()` on an empty Optional** without checking. Use `map`, `ifPresent`, `orElse`, or `orElseGet` per business contract.

If multiple orders have equal amounts, the comparator has not defined a unique choice by ID. For clear rules, add a secondary criterion:

~~~java
Comparator<Order> byAmountThenId =
        Comparator.comparingLong(Order::amountCents)
                  .thenComparing(Order::id);
~~~

For ordered or parallel pipelines, an explicit tie-breaking rule prevents results from relying on an implicit choice unspecified by business rules.

## 14. Immutability of the Map and Result Lists

A common misconception is assuming the Map returned by `partitioningBy` must be mutable. **Collector documentation guarantees neither a specific Map class nor mutability of the result**, and downstream `Collectors.toList()` likewise promises no concrete List class with fixed mutability.

Therefore, do not design around operations like:

~~~java
// Do not rely on this being guaranteed across all implementations:
// byPayment.get(true).add(new Order(...));
// byPayment.put(true, otherList);
~~~

When an unmodifiable snapshot is needed to pass between application layers, create an explicit immutable result:

~~~java
import java.util.List;
import java.util.Map;

Map<Boolean, List<Order>> snapshot = Map.of(
        true,  List.copyOf(byPayment.get(true)),
        false, List.copyOf(byPayment.get(false))
);
~~~

Here:

- `Map.of` creates an API-unmodifiable Map.
- `List.copyOf` creates an API-unmodifiable list.
- `Order` is a `record` holding only `String`, `long`, and `boolean`, so sample data has no nested mutable objects.

If real elements contain a `List` or mutable objects, **`List.copyOf` does not deep-copy elements**. You must control references, use defensive copies, or apply an appropriate deep-immutability model.

`Map.of` and `List.copyOf` also reject `null`; if a domain permits `null` elements, another data policy is needed. With `Order` already validated in its constructor, the snapshot above is reasonable.

## 15. When a Stream Has a Resource Source: collect Does Not Auto-Close

`partitioningBy` runs inside `Stream.collect`, yet **terminal operations do not guarantee closing a Stream backed by a file or directory**. If reading records from a file, close the Stream with `try-with-resources`.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

static Map<Boolean, List<String>> partitionLines(
        Path path
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.collect(
                Collectors.partitioningBy(String::isBlank)
        );
    }
}
~~~

The resulting Map has two keys:

~~~text
true  -> blank lines or whitespace-only lines
false -> non-blank lines
~~~

Upon leaving `try`, the file Stream is closed. An I/O error on open can be a checked `IOException`; errors during lazy line traversal can surface as `UncheckedIOException`. Handle both error stages at the appropriate boundary.

Remember also that a `Stream` is **one-shot**: once `collect` has run, you cannot call `collect` again on the same object. If another partition is needed, open a new Stream or collect into a List when memory allows.

### Choosing Labels for Map<Boolean, ...>

At the UI boundary, you can convert data into a `record` with named fields such as `matched`/`unmatched`, `paid`/`unpaid`, or `passed`/`failed`. That is usually clearer than passing raw `true`/`false` keys through every layer of the system.

## 16. Pure Functions and Side Effects in Predicates

A `Predicate<T>` has functional type `T -> boolean`, yet Java **does not automatically verify** whether a callback is pure. A predicate can still log, increment a counter, read a clock, or mutate shared state.

Example **not to use** for business partitioning decisions:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Map<Boolean, List<Order>> unstable = orders.stream()
        .collect(Collectors.partitioningBy(order ->
                calls.incrementAndGet() % 2 == 0
        ));
~~~

The predicate above does not inspect order data; instead it groups by **how many times the callback was called**. Output depends on execution schedule; if using a parallel stream, semantics become even harder to control. It does not express a stable domain condition.

Write instead:

~~~java
Map<Boolean, List<Order>> stable = orders.stream()
        .collect(Collectors.partitioningBy(
                order -> order.amountCents() >= 100_000L
        ));
~~~

This condition reads an immutable field of `Order` and compares against a fixed threshold. The same `Order` will always receive the same answer for that threshold.

**Do not assume "exactly one predicate call per element" as a contract to trigger side effects.** What matters for a collector is **the classification result**, not the count or order in which callbacks run under a particular schedule. Java Streams also have optimization, short-circuit, and parallel rules that make relying on side effects inside callbacks especially fragile.

### A Predicate Can Capture a Configuration Value

~~~java
import java.util.function.Predicate;

long thresholdCents = 100_000L;

Predicate<Order> highValue =
        order -> order.amountCents() >= thresholdCents;

Map<Boolean, List<Order>> highVsLow = orders.stream()
        .collect(Collectors.partitioningBy(highValue));
~~~

`thresholdCents` is an *effectively final* local variable so the lambda can capture it. With the same threshold value, classification remains deterministic.

If the threshold must come from a database or clock, **read it at the I/O boundary beforehand**, then pass it as explicit data into the grouping function. Never let the predicate re-query unstable configuration on every order.

## 17. Parallel Streams and Downstream Collectors

`partitioningBy` can be used with a parallel stream:

~~~java
Map<Boolean, Long> parallelCounts = orders.parallelStream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.counting()
        ));
~~~

The Java Stream framework can split the source into chunks, collect partial results, and **combine** them according to the Collector contract. This does not mean the resulting Map is a `ConcurrentMap` or that predicate callbacks execute in encounter order.

Several key points:

1. **The predicate should have no side effects and not depend on shared mutable state.**
2. With `partitioningBy` using a suitable standard downstream, parallel collection yields correct results under Collector semantics; no need to manually update the result Map from multiple threads.
3. If downstream is a custom Collector, ensure `supplier`, `accumulator`, `combiner`, and Collector characteristics obey combination laws.
4. Parallel Streams are not guaranteed faster on small datasets or cheap predicates.
5. If downstream must preserve list order on an ordered Stream, coordinating results can add overhead.

**Do not confuse `groupingByConcurrent` with `partitioningBy`:** `partitioningBy` has no standard `partitioningByConcurrent` overload. When very high-volume concurrent updates are needed, measure and consider another collector or an explicitly coordinated algorithm rather than assuming the `Boolean` Map returned by a collector is thread-safe.

### Practical Costs

With \(N\) elements and a predicate costing \(P\) per element, classification costs roughly \(O(N\cdot P)\). Accumulation depends on the downstream:

| Downstream | Conceptual auxiliary memory |
| --- | --- |
| `toList()` | \(O(N)\) to hold collected elements |
| `counting()` | \(O(1)\) for two counters, excluding parallel execution overhead |
| `summingLong()` | \(O(1)\) for two sums, excluding overhead |
| `summarizingLong()` | \(O(1)\) for two statistics objects, excluding overhead |
| `mapping(..., toSet())` | Proportional to distinct retained values |
| nested `groupingBy(...)` | Proportional to group counts per side and downstream structure |

The table describes basic algorithmic costs in sequential mode and a typical implementation; allocation/combiner/parallel costs also depend on the JVM, collector, and source properties.

## 18. When the Problem Is Not Truly Binary

`partitioningBy` has only **two Boolean outcomes**. If the domain has three independent states, such as order states `PAID`, `UNPAID`, `REFUNDED`, splitting by `paid` can lose refund information.

A clearer model:

~~~java
enum PaymentState {
    PAID, UNPAID, REFUNDED
}

record PaymentRecord(
        String id,
        PaymentState state
) {}

List<PaymentRecord> records = List.of(
        new PaymentRecord("P-1", PaymentState.PAID),
        new PaymentRecord("P-2", PaymentState.UNPAID),
        new PaymentRecord("P-3", PaymentState.REFUNDED)
);

Map<PaymentState, List<PaymentRecord>> byState =
        records.stream()
                .collect(Collectors.groupingBy(
                        PaymentRecord::state
                ));
~~~

`groupingBy` fits classifiers with more than two values. If **all enum states must be present**, even when no matching records exist, design an explicit initialization/classification step or use an appropriate Map; `groupingBy` by itself creates only keys that appeared.

Another need is **data validation**, e.g., failing both quantity and product-code checks. Splitting into valid/invalid via `partitioningBy` does not automatically preserve **the reasons for invalidity**. If errors must be reported in detail, use `Result<T,E>`, `Validation`, or a structure carrying error codes before deciding how to group.

## 19. Testing Partitioning Semantics Properly

Testing `partitioningBy` should inspect **the relationship between both groups**, not just a single output list.

With valid input and a pure predicate, you can verify:

- The Map has exact two keys `true` and `false`.
- Every input element lands on the side matching the predicate.
- No input element is lost or duplicated by the `toList()` partitioning step itself.
- The sum of both list sizes equals the source size.
- With downstream `counting()`, the sum of both counts equals the number of elements reaching the collector.
- With an empty source or single-sided input, both keys still appear.
- With downstream `maxBy`, an empty side returns `Optional.empty()`.
- Tests do not rely on Map key iteration order or predicate side effects.

Quick test example:

~~~java
Map<Boolean, List<Order>> groups = orders.stream()
        .collect(Collectors.partitioningBy(Order::paid));

assert groups.containsKey(true);
assert groups.containsKey(false);

assert groups.get(true).size()
        + groups.get(false).size() == orders.size();

assert groups.get(true).stream().allMatch(Order::paid);
assert groups.get(false).stream().noneMatch(Order::paid);
~~~

Java `assert` requires enabling assertions at runtime, e.g., flag `-ea`. In production tests, use JUnit and an appropriate assertion library. Property testing across randomly generated lists (*property-based testing*) is especially suited for verifying partition invariants.

### Watch Out for Duplicate Elements

If the source list contains two identical `Order` rows, `partitioningBy(..., toList())` preserves **both occurrences**. Do not test by converting the two lists into `Set` if business logic requires preserving multiplicity.

If deduplication is actually needed, choose `distinct()` or downstream `toSet()` per **data equality rules**, accepting that this may alter result semantics.

## 20. Common Design Mistakes

| Misconception | Correct understanding |
| --- | --- |
| "`partitioningBy` creates groups only for Boolean values encountered." | It always provides **both** `true`/`false` keys, even if one side is empty. |
| "`partitioningBy` and `groupingBy(Boolean)` are completely identical." | `groupingBy` can omit an unseen key. |
| "Whenever one group is needed, always use `partitioningBy`." | `filter` is more direct if only one side is needed, especially with short-circuiting. |
| "The returned List is freely mutable." | Mutability and List/Map implementation have no general API guarantee. |
| "A `Map<Boolean,...>` always orders keys false then true." | Not guaranteed. |
| "`counting` still stores all elements of each group." | Unnecessary; downstream can accumulate just two counters. |
| "`maxBy` on an empty group returns a dummy element." | It returns `Optional.empty()`. |
| "The predicate can freely increment a global counter." | Classification conditions must be stable, independent of side effects or scheduling. |
| "`partitioningBy` runs in parallel automatically." | It is a Collector; parallelism depends on the Stream and runtime. |
| "The resulting map is automatically a `ConcurrentMap`." | No such guarantee. |
| "The `false` group always means invalid data." | `false` merely means the predicate did not hold; semantics are business-defined. |
| "Catching all errors and turning them into `false` is right." | Loses error causes; use explicit error types when needed. |
| "After `collect`, you can reuse the same Stream." | Streams are one-shot; create a new Stream if needed. |
| "Terminal `collect` automatically closes files." | No; closeable sources must be managed with `try-with-resources`. |
| "`partitioningBy` works only for in-memory data." | Works on Streams from files or other sources, provided lifecycles are managed. |

## 21. Workflow for Choosing a Collector on Real Problems

When faced with "split data by a condition", ask:

1. **Are there exactly two opposing groups?** If yes, `partitioningBy` is a strong candidate. If multiple states, consider `groupingBy` or a domain sum type.
2. **Are both sides needed?** If only matching elements are needed, `filter` is usually simpler.
3. **Must elements be retained?** If only counts, sums, or statistics are needed, use `counting`, `summingLong`, `summarizingLong` to avoid large intermediate lists.
4. **What should each side's value be?** List of objects, set of IDs, Map by customer, statistics, or maximum element? Pick the matching downstream.
5. **Is the classification condition stable?** Pass thresholds/configuration into a pure predicate; avoid reading clocks or shared variables per call.
6. **Does the source have encounter order?** If UI needs order inside each list, check source and downstream contracts; never rely on Map key order.
7. **Is immutability or cross-layer sharing needed?** Copy/wrap results per an explicit contract; do not assume Maps or Lists are mutable or immutable by default.
8. **Must the source be closed?** If backed by a file, directory, or connection, wrap the entire terminal operation in `try-with-resources`.
9. **Are there risks of overflow, bad data, or concurrency?** Handle numeric bounds and domain errors separately; do not treat collectors as transaction or synchronization mechanisms.
10. **Did you test empty groups?** Check downstream output in each case, especially min/max statistics and Optionals.

## 22. Practice Exercises

**Exercise 1 — two basic groups.** Given `List.of(1,2,3,4,5,6)`, use `partitioningBy(n -> n % 2 == 0)`. Write the values at `true` and `false`, preserving multiplicity.

**Exercise 2 — empty source.** Use `partitioningBy` on an empty `Stream<String>`. How many keys does the result have? What is each value with the default `toList` downstream?

**Exercise 3 — counting orders.** Use `Order::paid` with `Collectors.counting()` to compute paid and unpaid order counts from the sample list. Verify the sum of both counts equals total orders.

**Exercise 4 — summing amounts.** Use `Collectors.summingLong(Order::amountCents)` under `partitioningBy`. Compute totals on both sides and explain why the unpaid total cannot be called collected revenue.

**Exercise 5 — two filters or one partition?** If you only need the first paid order, is `filter(Order::paid).findFirst()` or `partitioningBy(Order::paid)` better? Why?

**Exercise 6 — comparing with groupingBy.** Build a List containing only `paid = true` orders. Compare `groupingBy(Order::paid)` and `partitioningBy(Order::paid)` regarding presence of the `false` key.

**Exercise 7 — collecting IDs only.** Write `partitioningBy(Order::paid, mapping(Order::id, toList()))`. What is the result type? If `toList()` is replaced by `toSet()`, what changes?

**Exercise 8 — empty statistics.** Use `summarizingLong` for a partition with no orders. What are `count` and `average`? Why should `min`/`max` not be displayed when `count = 0`?

**Exercise 9 — largest result.** Use `maxBy(Comparator.comparingLong(Order::amountCents))` to get the highest-amount order per side. What is the downstream type? How is an empty group represented?

**Exercise 10 — two-level classification.** Split orders by `paid`, then group by `customerId`. Write the nested Map type and explain when a two-level structure is worth using.

**Exercise 11 — predicate with side effects.** A predicate uses `AtomicInteger.incrementAndGet() % 2 == 0`. Why does it fail to describe a stable business group? In parallel execution, what becomes even harder to predict?

**Exercise 12 — immutable result.** Once you have `Map<Boolean,List<Order>>`, build a snapshot where callers cannot mutate the Map or List structures via the API. State the limitation of `List.copyOf` with mutable elements.

**Exercise 13 — file source.** Write a function splitting blank/non-blank lines from `Files.lines(path)` using `partitioningBy(String::isBlank)`, using `try-with-resources`. Why is `collect` alone insufficient to ensure the file closes?

**Exercise 14 — multi-state.** A `PaymentState` has `PAID`, `UNPAID`, `REFUNDED`. Should you use `partitioningBy` or `groupingBy` if a report must retain all three states? If unseen enum keys must still be present, what additional rule is needed?

**Exercise 15 — checking invariants.** Write a test for partitioning integers by parity. Verify every element in `true` is even, every element in `false` is odd, and the sum of both list lengths equals source length. What changes if `filter(n -> n > 0)` precedes the collector?

**Reference hints:** Ex 1: `true=[2,4,6]`, `false=[1,3,5]`. Ex 2: always two keys and two empty lists. Ex 3: `2` and `3`. Ex 4: `170000` and `280000` cents. Ex 5: `filter().findFirst()` because only one side is needed and it can short-circuit. Ex 6: `groupingBy` can omit `false`, `partitioningBy` always has it. Ex 7: `Map<Boolean,List<String>>`; Set removes duplicates and promises no order. Ex 8: `count=0`, `average=0.0`; min/max have no valid observation. Ex 9: `Map<Boolean,Optional<Order>>`. Ex 10: `Map<Boolean,Map<String,List<Order>>>`. Ex 11: depends on call count/schedule; impure. Ex 12: `Map.of(true,List.copyOf(...),false,List.copyOf(...))`; does not deep-copy. Ex 13: close source Stream via `try`. Ex 14: `groupingBy(PaymentRecord::state)`, adding an initialization step for missing keys if required. Ex 15: total equals elements actually **reaching the collector**, not necessarily source elements before `filter`.

---

**Key takeaways:** `Collectors.partitioningBy` is the Java Stream tool for **partitioning by a Boolean predicate**. It places every element into the `true` or `false` side and **always supplies both keys**, even when one side is empty. With a downstream collector, you can replace lists with counts, sums, statistics, ID sets, or nested group structures. Use `filter` when only one side is needed, use `groupingBy` when the domain has more than two categories, and always keep predicates stable and free of side effects. `partitioningBy` is a collection operation; it **does not automatically guarantee deep immutability, result mutability, resource management, or parallel execution** — those contracts must be designed explicitly at system boundaries.
