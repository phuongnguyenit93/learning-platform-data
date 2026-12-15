# Aggregating Order Data with Stream, Collector, and Comparator

**Topic:** Java 8 → Practice → Aggregating order data with Stream, collector, and Comparator.

In sales applications, order data often needs to be filtered by status, summed for revenue, grouped by customer/region/product, counted for quantities, queried for the largest order, and ranked by multiple criteria. Java 8 provides an API suite well suited for this work:

- **Stream** describes a data processing pipeline through steps such as `filter`, `map`, `flatMap`, `sorted`, and terminal operations.
- **Collector** describes how to accumulate elements into a list, map, aggregate metrics, or custom results.
- **Comparator** defines comparison ordering, including multi-criteria sorting such as descending revenue followed by ascending order ID.

This lab builds an order dataset containing line items, status, and creation date. From the same source, the program produces multiple reports: total paid revenue, revenue by customer, revenue/quantity by SKU, status distribution, order counts by region, and top 3 orders.

**All primary APIs used here have been available since Java 8 and remain current.** The complete program is Java 8 compatible; the explanation near the end distinguishes Stream/Collectors utilities added in Java 9, 10, 12, and 16 so you do not accidentally introduce newer APIs into a Java 8 target codebase.

## 1. Learning Objectives

After this lesson, you can:

1. Build a Stream pipeline from a list of orders.
2. Use `filter`, `map`, `flatMap`, `sorted`, `limit`, and `collect`.
3. Distinguish `map` from `flatMap` when an order contains multiple line items.
4. Understand the role of `Collector`, downstream collectors, and mutable reduction.
5. Use `groupingBy` to group by customer, status, region, and product.
6. Use `partitioningBy` to split data into two true/false groups.
7. Use `counting`, `summingInt`, `mapping`, `reducing`, `maxBy`, `minBy`, and `collectingAndThen`.
8. Use `toMap` with a merge function when keys collide.
9. Aggregate monetary amounts using `BigDecimal` instead of `double`.
10. Build a `Comparator` with single or multiple sort keys.
11. Sort by descending revenue and use order ID as a deterministic tie-breaker.
12. Handle `Optional` when querying min/max on potentially empty datasets.
13. Deliberately choose `TreeMap` or `EnumMap` when predictable output order is needed.
14. Avoid side effects, stream reuse, and parallel execution bugs.
15. Design tests for empty data, duplicate keys, null values, currency, and tie-breakers.

## 2. Problem Statement and Business Rules

We have a set of orders. Each order consists of:

- Order ID.
- Customer.
- Region.
- Status: `PAID`, `PENDING`, or `CANCELLED`.
- Order date.
- One or more line items.

Each line item has an SKU, quantity, and unit price. Line total is calculated as:

~~~text
lineTotal = unitPrice × quantity
~~~

Order total:

~~~text
orderTotal = sum(lineTotal of all lines in the order)
~~~

In this lesson, the revenue rules are:

- Only orders with status `PAID` are included in revenue.
- `PENDING` and `CANCELLED` orders still count toward order/status count reports, but are excluded from paid revenue.
- Do not add amounts across different currencies. The dataset uses a single currency so the example stays focused on Streams.
- Unit prices are entered as decimal strings to construct exact `BigDecimal` values.
- Line quantity must be greater than 0; an order must have at least one line.

These are the rules for this example. Production systems must explicitly define how to handle refunds, partial returns, taxes, shipping fees, discounts, currencies, and revenue recognition timing.

### 2.1. Input Data

| Order ID | Customer | Region | Status | Date | Line Items | Total |
|---|---|---|---|---|---|---:|
| O-100 | Alice | North | PAID | 2025-03-02 | Keyboard 1 × 80.00; Mouse 1 × 40.50 | 120.50 |
| O-101 | Bob | South | PAID | 2025-03-02 | Monitor 1 × 75.00 | 75.00 |
| O-102 | Alice | North | CANCELLED | 2025-03-03 | Mouse 1 × 40.00 | 40.00 |
| O-103 | Carol | North | PAID | 2025-03-04 | Keyboard 1 × 120.50 | 120.50 |
| O-104 | Bob | South | PAID | 2025-03-05 | Monitor 2 × 100.00 | 200.00 |
| O-105 | Alice | North | PAID | 2025-03-06 | Mouse 2 × 40.00 | 80.00 |
| O-106 | Carol | North | PENDING | 2025-03-07 | Mouse 1 × 30.00 | 30.00 |

Expected results:

- There are 7 orders, of which 5 are paid.
- Paid revenue is `596.00`.
- Revenue by customer: Alice `200.50`, Bob `275.00`, Carol `120.50`.
- Revenue by SKU: Keyboard `200.50`, Monitor `275.00`, Mouse `120.50`.
- Top 3 paid orders: O-104, O-100, O-103.
- Order count by region: North 5, South 2.

## 3. Stream Pipeline: Source, Intermediate Operations, and Terminal Operation

A Stream pipeline has three parts:

~~~text
Source
  |
  v
Intermediate operations
  filter -> map -> flatMap -> sorted -> limit
  |
  v
Terminal operation
  collect / count / reduce / max / min
  |
  v
Result
~~~

Example:

~~~java
List<Order> paid = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.toList());
~~~

- `orders.stream()` creates a Stream from the list.
- `filter` retains orders with status `PAID`.
- `collect` is a terminal operation that executes the pipeline and gathers the results into a `List`.

### 3.1. Intermediate operations are lazy

Steps like `filter`, `map`, `flatMap`, and `sorted` do not consume data when invoked. They describe the pipeline; the terminal operation triggers processing.

~~~java
Stream<Order> stream = orders.stream()
        .filter(Order::isPaid);

// No result List exists yet when declaring the stream.
List<Order> paid = stream.collect(Collectors.toList());
~~~

**A Stream is not a Collection.** A Stream does not provide random element access or element addition/removal. It describes aggregate processing over a data source.

### 3.2. A Stream should only be used once

Do not use the same Stream for two terminal operations:

~~~java
Stream<Order> stream = orders.stream();

long count = stream.count();

// Wrong: the stream has already been consumed.
List<Order> list = stream.collect(Collectors.toList());
~~~

If you need two results, create two pipelines from the source collection:

~~~java
long count = orders.stream().count();

List<Order> list = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.toList());
~~~

### 3.3. Do not mutate the source while the pipeline is running

Functions passed into a Stream should not interfere with the source and should generally be stateless. Avoid adding/removing elements of `orders` inside `filter`, `map`, or `forEach` of that same pipeline.

Do not use side effects to replace a collector:

~~~java
// Avoid: mutating an external Map inside forEach.
Map<String, BigDecimal> totals = new HashMap<>();

orders.stream().forEach(order ->
        totals.merge(order.getCustomer(),
                order.getTotal(), BigDecimal::add));
~~~

Use `groupingBy` or `toMap` so the Stream manages accumulation, especially if it may run in parallel.

## 4. What is a Collector?

`Collector<T, A, R>` describes how to transform input elements of type `T` into a result `R`, via an intermediate accumulation container `A`.

A `Collector` consists of:

| Component | Role |
|---|---|
| `supplier` | Creates a new accumulation container |
| `accumulator` | Adds an element into the container |
| `combiner` | Merges two intermediate containers |
| `finisher` | Transforms the intermediate container into the final result |
| `characteristics` | Declares properties such as `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH` |

For example, `Collectors.toList()` accumulates elements into a `List`; `Collectors.groupingBy()` creates groups by key; `Collectors.counting()` counts elements; `Collectors.reducing()` combines values using an operation.

### 4.1. Common Collectors

| Collector | Result |
|---|---|
| `toList()` | List of elements |
| `toSet()` | Set of elements |
| `toCollection(...)` | Collection chosen by the application |
| `toMap(...)` | Map by key and value |
| `groupingBy(...)` | Grouped by classifier |
| `partitioningBy(...)` | Split into `true`/`false` groups |
| `counting()` | Element count |
| `summingInt(...)` | Sum of `int` values |
| `summingLong(...)` | Sum of `long` values |
| `mapping(...)` | Maps values then passes to a downstream collector |
| `reducing(...)` | Combines values with a `BinaryOperator` |
| `maxBy(...)`, `minBy(...)` | Maximum/minimum element by `Comparator` |
| `collectingAndThen(...)` | Runs a finisher after another collector |
| `joining(...)` | Joins strings |

The standard collectors above are Java 8 APIs, except for methods with separate version notes at the end.

### 4.2. Downstream Collectors

A collector can take another collector as its inner accumulation step. For example:

~~~java
Map<String, Long> countByCustomer = orders.stream()
        .collect(Collectors.groupingBy(
                Order::getCustomer,
                Collectors.counting()));
~~~

`groupingBy` determines the group key; `counting` counts the orders belonging to each key.

This is a very common way to structure reports: **the outer collector defines the groups, and the inner collector defines each group's result**.

## 5. Comparator: Building Sort Order

`Comparator<T>` defines how to compare two objects. It is used with `Stream.sorted`, `List.sort`, `Collections.sort`, `min`, `max`, and ordered data structures.

### 5.1. Comparing by a single key

~~~java
Comparator<Order> byDate =
        Comparator.comparing(Order::getOrderDate);

Comparator<Order> byAmount =
        Comparator.comparing(Order::getTotal);
~~~

`Comparator.comparing` accepts a key-extractor function. The key must have a natural ordering or be paired with an explicit `Comparator`.

### 5.2. Comparing integers with `comparingInt`

~~~java
Comparator<OrderLine> byQuantity =
        Comparator.comparingInt(OrderLine::getQuantity);
~~~

Use `comparingInt`, `comparingLong`, or `comparingDouble` for primitive keys. Do not subtract two numbers to build a `Comparator`:

~~~java
// Avoid: subtraction can overflow.
Comparator<Order> wrong =
        (a, b) -> (int) (a.getTotal().doubleValue()
                - b.getTotal().doubleValue());
~~~

For monetary amounts, use `BigDecimal.compareTo` via `Comparator.comparing(Order::getTotal)`.

### 5.3. Multi-criteria sorting

Suppose the requirement is:

1. Total amount descending.
2. If totals are equal, order ID ascending.

~~~java
Comparator<Order> topOrder =
        Comparator.comparing(Order::getTotal)
                .reversed()
                .thenComparing(Order::getId);
~~~

Meaning:

- `comparing(Order::getTotal)` orders by ascending total.
- `reversed()` reverses the total criterion to descending.
- `thenComparing(Order::getId)` adds an ascending secondary criterion when totals are tied.

**Where `reversed()` is called matters.** If called after chaining the secondary criterion, both primary and secondary orders are reversed:

~~~java
// Both total and id are descending.
Comparator<Order> descendingBoth =
        Comparator.comparing(Order::getTotal)
                .thenComparing(Order::getId)
                .reversed();
~~~

If the requirement is total descending and ID ascending, use the first form.

### 5.4. Handling `null` in comparison keys

If a property can be `null`, choose an explicit policy:

~~~java
Comparator<String> names =
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER);
~~~

`nullsLast` places `null` after other values; `nullsFirst` places `null` first. Do not let a `Comparator` accidentally throw `NullPointerException` when data is nullable and business logic requires a deterministic order.

### 5.5. `Comparator` and `equals`

A `Comparator` may treat two objects as equal in ordering (`compare(a,b)==0`) even if `a.equals(b)` is `false`. This is especially important for `TreeSet` and `TreeMap`: two elements or keys considered equal by the `Comparator` may be treated as occupying the same entry.

If unique order ranking is needed, add the order ID as a tie-breaker to distinguish orders with the same total.

### 5.6. `Stream.sorted` and `List.sort`

- `stream.sorted(comparator)` produces a sorted Stream; the source collection is not modified.
- `list.sort(comparator)` sorts the `List` in place.
- For Streams with an encounter order, `sorted` is a stable sort: elements with equal keys preserve their original relative order.
- If deterministic output order across runs is required, build a `Comparator` with sufficient criteria rather than relying on an incidental source Map order.

## 6. Complete Program: OrderAnalyticsDemo.java

The program below is compatible with **Java 8**. It uses regular classes instead of `record`, `Arrays.asList` instead of `List.of`, and `Collectors.toList()` instead of `Stream.toList()` so it runs on Java 8.

Save as **`OrderAnalyticsDemo.java`**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class OrderAnalyticsDemo {
    enum Status {
        PAID, PENDING, CANCELLED
    }

    static final class OrderLine {
        private final String sku;
        private final int quantity;
        private final BigDecimal unitPrice;

        OrderLine(String sku, int quantity, String unitPrice) {
            this.sku = Objects.requireNonNull(sku);

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }

            this.quantity = quantity;
            this.unitPrice = new BigDecimal(unitPrice);

            if (this.unitPrice.signum() < 0) {
                throw new IllegalArgumentException(
                        "unitPrice must not be negative");
            }
        }

        String getSku() {
            return sku;
        }

        int getQuantity() {
            return quantity;
        }

        BigDecimal getLineTotal() {
            return unitPrice.multiply(
                    BigDecimal.valueOf(quantity));
        }
    }

    static final class Order {
        private final String id;
        private final String customer;
        private final String region;
        private final Status status;
        private final LocalDate orderDate;
        private final List<OrderLine> lines;
        private final BigDecimal total;

        Order(String id, String customer, String region,
              Status status, LocalDate orderDate,
              OrderLine... lines) {

            this.id = Objects.requireNonNull(id);
            this.customer = Objects.requireNonNull(customer);
            this.region = Objects.requireNonNull(region);
            this.status = Objects.requireNonNull(status);
            this.orderDate = Objects.requireNonNull(orderDate);

            if (lines == null || lines.length == 0) {
                throw new IllegalArgumentException(
                        "order must contain at least one line");
            }

            this.lines = Collections.unmodifiableList(
                    new ArrayList<>(Arrays.asList(lines)));

            this.total = this.lines.stream()
                    .map(OrderLine::getLineTotal)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
        }

        String getId() {
            return id;
        }

        String getCustomer() {
            return customer;
        }

        String getRegion() {
            return region;
        }

        Status getStatus() {
            return status;
        }

        LocalDate getOrderDate() {
            return orderDate;
        }

        List<OrderLine> getLines() {
            return lines;
        }

        BigDecimal getTotal() {
            return total;
        }

        boolean isPaid() {
            return status == Status.PAID;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
            new Order("O-100", "Alice", "North", Status.PAID,
                LocalDate.of(2025, 3, 2),
                new OrderLine("Keyboard", 1, "80.00"),
                new OrderLine("Mouse", 1, "40.50")),

            new Order("O-101", "Bob", "South", Status.PAID,
                LocalDate.of(2025, 3, 2),
                new OrderLine("Monitor", 1, "75.00")),

            new Order("O-102", "Alice", "North", Status.CANCELLED,
                LocalDate.of(2025, 3, 3),
                new OrderLine("Mouse", 1, "40.00")),

            new Order("O-103", "Carol", "North", Status.PAID,
                LocalDate.of(2025, 3, 4),
                new OrderLine("Keyboard", 1, "120.50")),

            new Order("O-104", "Bob", "South", Status.PAID,
                LocalDate.of(2025, 3, 5),
                new OrderLine("Monitor", 2, "100.00")),

            new Order("O-105", "Alice", "North", Status.PAID,
                LocalDate.of(2025, 3, 6),
                new OrderLine("Mouse", 2, "40.00")),

            new Order("O-106", "Carol", "North", Status.PENDING,
                LocalDate.of(2025, 3, 7),
                new OrderLine("Mouse", 1, "30.00"))
        );

        // 1. Filter paid orders.
        List<Order> paid = orders.stream()
                .filter(Order::isPaid)
                .collect(Collectors.toList());

        // 2. Sum paid revenue with BigDecimal.
        BigDecimal paidRevenue = paid.stream()
                .map(Order::getTotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        // 3. Count orders by status.
        Map<Status, Long> countsByStatus = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::getStatus,
                        () -> new EnumMap<>(Status.class),
                        Collectors.counting()));

        // 4. Total revenue by customer.
        Map<String, BigDecimal> revenueByCustomer = paid.stream()
                .collect(Collectors.groupingBy(
                        Order::getCustomer,
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Order::getTotal,
                                BigDecimal::add)));

        // 5. Partition paid orders vs remaining orders.
        Map<Boolean, BigDecimal> paidSplit = orders.stream()
                .collect(Collectors.partitioningBy(
                        Order::isPaid,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Order::getTotal,
                                BigDecimal::add)));

        // 6. Flatten order lines and compute revenue by SKU.
        Map<String, BigDecimal> revenueBySku = paid.stream()
                .flatMap(order -> order.getLines().stream())
                .collect(Collectors.groupingBy(
                        OrderLine::getSku,
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                OrderLine::getLineTotal,
                                BigDecimal::add)));

        // 7. Compute quantity sold by SKU.
        Map<String, Integer> quantityBySku = paid.stream()
                .flatMap(order -> order.getLines().stream())
                .collect(Collectors.groupingBy(
                        OrderLine::getSku,
                        TreeMap::new,
                        Collectors.summingInt(
                                OrderLine::getQuantity)));

        // 8. Rank by total descending, order ID ascending.
        Comparator<Order> topOrder =
                Comparator.comparing(Order::getTotal)
                        .reversed()
                        .thenComparing(Order::getId);

        List<Order> topThree = paid.stream()
                .sorted(topOrder)
                .limit(3)
                .collect(Collectors.toList());

        String topIds = topThree.stream()
                .map(Order::getId)
                .collect(Collectors.joining(","));

        // 9. Same customer report using toMap + merge.
        Map<String, BigDecimal> revenueByCustomerWithMerge =
                paid.stream().collect(Collectors.toMap(
                        Order::getCustomer,
                        Order::getTotal,
                        BigDecimal::add,
                        TreeMap::new));

        // 10. Average order value; sample data has at least one PAID order.
        BigDecimal averagePaid = paidRevenue.divide(
                BigDecimal.valueOf(paid.size()),
                2,
                RoundingMode.HALF_UP);

        // 11. Find paid order with the largest total.
        Optional<Order> mostExpensive = paid.stream()
                .max(Comparator.comparing(Order::getTotal)
                        .thenComparing(Order::getId));

        // 12. Count orders by region.
        Map<String, Long> countByRegion = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::getRegion,
                        TreeMap::new,
                        Collectors.counting()));

        System.out.println("orderCount=" + orders.size());
        System.out.println("paidCount=" + paid.size());
        System.out.println("paidRevenue=" + paidRevenue);
        System.out.println("countsByStatus=" + countsByStatus);
        System.out.println("revenueByCustomer=" + revenueByCustomer);
        System.out.println("paidVsOther=" + paidSplit);
        System.out.println("revenueBySku=" + revenueBySku);
        System.out.println("quantityBySku=" + quantityBySku);
        System.out.println("top3=" + topIds);
        System.out.println("averagePaid=" + averagePaid);
        System.out.println("mostExpensivePaid="
                + mostExpensive.get().getId());
        System.out.println("countByRegion=" + countByRegion);
        System.out.println("toMapMatchesGrouping="
                + revenueByCustomer.equals(
                        revenueByCustomerWithMerge));
    }
}
~~~

### 6.1. Compile and Run

On JDK 8:

~~~bash
javac -encoding UTF-8 OrderAnalyticsDemo.java
java OrderAnalyticsDemo
~~~

If using a newer JDK and wanting to verify Java 8 source/API compatibility:

~~~bash
javac --release 8 -encoding UTF-8 OrderAnalyticsDemo.java
java OrderAnalyticsDemo
~~~

`--release 8` requires a modern JDK compiler that supports this option; it checks both the source language level and the Java 8 API surface.

### 6.2. Verified Stdout

~~~text
orderCount=7
paidCount=5
paidRevenue=596.00
countsByStatus={PAID=5, PENDING=1, CANCELLED=1}
revenueByCustomer={Alice=200.50, Bob=275.00, Carol=120.50}
paidVsOther={false=70.00, true=596.00}
revenueBySku={Keyboard=200.50, Monitor=275.00, Mouse=120.50}
quantityBySku={Keyboard=2, Monitor=3, Mouse=3}
top3=O-104,O-100,O-103
averagePaid=119.20
mostExpensivePaid=O-104
countByRegion={North=5, South=2}
toMapMatchesGrouping=true
~~~

**This output was verified on JDK 24.0.2 and compiled cleanly under `--release 8`.** Monetary values use `BigDecimal`, without converting through `double`.

## 7. Analyzing Each Report in the Program

### 7.1. Filtering paid orders

~~~java
List<Order> paid = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.toList());
~~~

`filter` takes a `Predicate` and keeps only elements yielding `true`. `Order::isPaid` is equivalent to:

~~~java
order -> order.isPaid()
~~~

Using a method reference keeps the expression concise and highlights the business rule. `paid` is a new result list; the original `orders` list is unmodified.

### 7.2. Summing total revenue with `reduce`

~~~java
BigDecimal paidRevenue = paid.stream()
        .map(Order::getTotal)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Process:

1. `map` converts each `Order` into `BigDecimal total`.
2. `reduce` starts from `BigDecimal.ZERO`.
3. `BigDecimal::add` adds the values sequentially.
4. If the Stream is empty, the result is still `BigDecimal.ZERO`.

**Why not use `Collectors.summingDouble`?** `double` uses binary representation and cannot represent every decimal fraction exactly. For money, use `BigDecimal` and define an explicit scale/rounding policy.

### 7.3. Counting by status with `groupingBy` + `counting`

~~~java
Map<Status, Long> countsByStatus = orders.stream()
        .collect(Collectors.groupingBy(
                Order::getStatus,
                () -> new EnumMap<>(Status.class),
                Collectors.counting()));
~~~

There are three arguments:

- Classifier: `Order::getStatus` selects the group key.
- Map factory: `() -> new EnumMap<>(Status.class)` creates a Map ordered by enum declaration.
- Downstream: `Collectors.counting()` counts elements in each group.

If no Map factory is needed, you can write the shorter form:

~~~java
Map<Status, Long> counts = orders.stream()
        .collect(Collectors.groupingBy(
                Order::getStatus,
                Collectors.counting()));
~~~

When no map factory is specified, **do not assume the Map implementation or iteration order**. Choose `EnumMap`, `TreeMap`, or `LinkedHashMap` when the result contract requires a specific type or order.

### 7.4. Revenue by customer with `groupingBy` + `reducing`

~~~java
Map<String, BigDecimal> revenueByCustomer =
        paid.stream().collect(Collectors.groupingBy(
                Order::getCustomer,
                TreeMap::new,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Order::getTotal,
                        BigDecimal::add)));
~~~

How to read it:

- Group orders by customer name.
- Use `TreeMap` so the output displays in alphabetical name order.
- For each group, map each order to its total.
- Use `BigDecimal.add` to sum orders within the group.

`reducing(identity, mapper, op)` is very useful when the type to aggregate lacks a dedicated collector.

**In production, group by a stable customer ID** instead of display name, because names can collide or change.

### 7.5. `partitioningBy`: two true/false groups

~~~java
Map<Boolean, BigDecimal> paidSplit = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::isPaid,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Order::getTotal,
                        BigDecimal::add)));
~~~

`partitioningBy` splits data according to a `Predicate`:

- Key `true`: paid orders.
- Key `false`: orders that are not `PAID`.

Unlike `groupingBy`, the key of `partitioningBy` is always `Boolean`. The partitioning collector creates both `true` and `false` entries, even when one group has no elements.

### 7.6. `flatMap`: from orders to line items

An order has multiple line items. Calling `map` on `Order::getLines` yields a Stream of Lists:

~~~java
Stream<List<OrderLine>> nested = paid.stream()
        .map(Order::getLines);
~~~

To process all line items as a single flat stream, use `flatMap`:

~~~java
Stream<OrderLine> allLines = paid.stream()
        .flatMap(order -> order.getLines().stream());
~~~

Visually:

~~~text
O-100 -> [Keyboard, Mouse]
O-101 -> [Monitor]
O-103 -> [Keyboard]

flatMap
  |
  v
[Keyboard, Mouse, Monitor, Keyboard]
~~~

Then group by SKU:

~~~java
Map<String, BigDecimal> revenueBySku = paid.stream()
        .flatMap(order -> order.getLines().stream())
        .collect(Collectors.groupingBy(
                OrderLine::getSku,
                TreeMap::new,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        OrderLine::getLineTotal,
                        BigDecimal::add)));
~~~

This is a common pattern when aggregating parent-child data: order → line items, invoice → details, department → employees, article → tags.

### 7.7. Counting quantity sold by SKU

~~~java
Map<String, Integer> quantityBySku = paid.stream()
        .flatMap(order -> order.getLines().stream())
        .collect(Collectors.groupingBy(
                OrderLine::getSku,
                TreeMap::new,
                Collectors.summingInt(
                        OrderLine::getQuantity)));
~~~

`summingInt` takes a `ToIntFunction` and returns an `int` sum. If total quantity might exceed `int` range, use `summingLong` and the `long` data type.

### 7.8. Top 3 orders

~~~java
Comparator<Order> topOrder =
        Comparator.comparing(Order::getTotal)
                .reversed()
                .thenComparing(Order::getId);

List<Order> topThree = paid.stream()
        .sorted(topOrder)
        .limit(3)
        .collect(Collectors.toList());
~~~

Process:

1. Filter `PAID` before ranking.
2. Sort by total descending.
3. If totals are equal, sort by order ID ascending.
4. Take at most three elements.

Without `thenComparing(Order::getId)`, the order of orders with equal totals can depend on input order. For reports, APIs, or tests requiring stable results, define a tie-breaker.

### 7.9. Finding the largest order

~~~java
Optional<Order> mostExpensive = paid.stream()
        .max(Comparator.comparing(Order::getTotal)
                .thenComparing(Order::getId));
~~~

`max` returns `Optional<Order>` because the Stream might be empty. In the demo program, the sample data has at least one `PAID` order, so `get()` can be called to print the result.

In production code, handle the empty case explicitly:

~~~java
mostExpensive.ifPresent(order ->
        System.out.println(order.getId()));
~~~

Or:

~~~java
Order selected = mostExpensive.orElseThrow(
        () -> new IllegalStateException(
                "No paid order found"));
~~~

Do not call `Optional.get()` without knowing a value is present.

### 7.10. Using `toMap` with a merge function

Another way to compute revenue by customer:

~~~java
Map<String, BigDecimal> revenueByCustomer =
        paid.stream().collect(Collectors.toMap(
                Order::getCustomer,
                Order::getTotal,
                BigDecimal::add,
                TreeMap::new));
~~~

Parameters:

1. Key mapper: customer.
2. Value mapper: order total.
3. Merge function: add amounts when a customer appears multiple times.
4. Map factory: create a `TreeMap`.

If you use the two-mapper overload and a key collides, `toMap` throws `IllegalStateException`. The merge function must reflect actual business semantics when multiple elements share a key.

**Do not mechanically use `BigDecimal::add` as the merge function for every Map.** For quantity maps, you might use `Integer::sum`; for picking the latest record, you need a comparator or timestamp; for unique order IDs, a duplicate key may be a data error that should be rejected.

## 8. Advanced Collectors for Order Reporting

### 8.1. `mapping`: grouping by customer while keeping only order IDs

~~~java
Map<String, List<String>> orderIdsByCustomer =
        orders.stream().collect(Collectors.groupingBy(
                Order::getCustomer,
                TreeMap::new,
                Collectors.mapping(
                        Order::getId,
                        Collectors.toList())));
~~~

`mapping` transforms each `Order` into a `String id` before the downstream `toList()` accumulates it.

### 8.2. Nested grouping: region then status

~~~java
Map<String, Map<Status, Long>> countByRegionAndStatus =
        orders.stream().collect(Collectors.groupingBy(
                Order::getRegion,
                TreeMap::new,
                Collectors.groupingBy(
                        Order::getStatus,
                        () -> new EnumMap<>(Status.class),
                        Collectors.counting())));
~~~

The result has the structure:

~~~text
North
  PAID      -> 3
  PENDING   -> 1
  CANCELLED -> 1

South
  PAID      -> 2
~~~

Nested grouping is useful for multi-dimensional reports: region → status, month → customer, store → product category.

### 8.3. Counting orders by month

~~~java
Map<YearMonth, Long> ordersByMonth = orders.stream()
        .collect(Collectors.groupingBy(
                order -> YearMonth.from(order.getOrderDate()),
                TreeMap::new,
                Collectors.counting()));
~~~

`YearMonth` is well suited for grouping by month/year without manually formatting strings like `"2025-03"`. `TreeMap` displays months in chronological order.

Required import:

~~~java
import java.time.YearMonth;
~~~

### 8.4. Finding the largest order per customer

~~~java
Map<String, Optional<Order>> largestOrderByCustomer =
        paid.stream().collect(Collectors.groupingBy(
                Order::getCustomer,
                TreeMap::new,
                Collectors.maxBy(
                        Comparator.comparing(Order::getTotal)
                                .thenComparing(Order::getId))));
~~~

`maxBy` is a downstream collector. Each customer group has an `Optional<Order>` to represent the case of an empty group; with `groupingBy` on a populated source, each created key will have at least one element.

### 8.5. `collectingAndThen`: finalizing after collecting

If you want the resulting list to be unmodifiable:

~~~java
List<Order> immutableTopThree = paid.stream()
        .sorted(topOrder)
        .limit(3)
        .collect(Collectors.collectingAndThen(
                Collectors.toList(),
                Collections::unmodifiableList));
~~~

`collectingAndThen` runs a finisher after a downstream collector. In the example, `toList()` creates the list, and `Collections.unmodifiableList` wraps it in an unmodifiable view.

If an independent immutable copy is needed, choose an appropriate copying mechanism; `unmodifiableList` is a wrapper and does not deep-copy elements.

### 8.6. Computing average monetary value

There is no `averagingBigDecimal` in standard `Collectors`. Compute the sum and count, then divide according to a scale/rounding policy:

~~~java
BigDecimal average = paidRevenue.divide(
        BigDecimal.valueOf(paid.size()),
        2,
        RoundingMode.HALF_UP);
~~~

Only perform division when `paid.size() > 0`. For datasets that may be empty, return `Optional<BigDecimal>` or define an explicit empty result.

`HALF_UP` here is the business rule chosen for the example. No single rounding mode fits every currency or business domain.

## 9. `BigDecimal` in Order Aggregation

For prices, taxes, and money:

~~~java
BigDecimal price = new BigDecimal("19.90");
BigDecimal quantity = BigDecimal.valueOf(3);
BigDecimal lineTotal = price.multiply(quantity);
~~~

Do not use:

~~~java
BigDecimal wrong = new BigDecimal(19.90);
~~~

The constructor taking `double` converts the exact binary floating-point value to `BigDecimal`, which can create unexpectedly long representations. Use decimal strings, or `BigDecimal.valueOf` if the input truly comes from a `double` with appropriate semantics.

### 9.1. `equals` and `compareTo`

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

System.out.println(a.equals(b));
System.out.println(a.compareTo(b) == 0);
~~~

Stdout:

~~~text
false
true
~~~

`equals` checks scale as well; `compareTo` compares numeric value. When ranking monetary amounts, `Comparator.comparing(Order::getTotal)` uses `BigDecimal`'s natural ordering, which is based on `compareTo`.

### 9.2. Do not add different currencies together

If data contains VND, USD, and EUR, do not group solely by customer and sum amounts directly. Group by both customer and currency, or convert using an explicit exchange rate and rate timestamp definition.

Two-dimensional grouping example:

~~~java
Map<String, Map<String, BigDecimal>> revenueByCustomerAndCurrency =
        orders.stream().filter(Order::isPaid)
                .collect(Collectors.groupingBy(
                        Order::getCustomer,
                        TreeMap::new,
                        Collectors.groupingBy(
                                Order::getCurrency,
                                TreeMap::new,
                                Collectors.reducing(
                                        BigDecimal.ZERO,
                                        Order::getTotal,
                                        BigDecimal::add))));
~~~

This snippet is an extended example: the `Order` model must have `getCurrency()` and valid currency codes. Do not copy it directly into the main program unless the class declares that property.

### 9.3. Rounding must happen at the right layer

Do not arbitrarily round every line before summing if the business contract requires summing first and rounding the total. Conversely, if tax regulations require per-line rounding, follow that rule.

Keep separate:

- Input precision.
- Storage scale.
- Per-line rounding.
- Order-total rounding.
- Report/display rounding.

Streams and Collectors only perform the operations supplied to them; they do not decide currency policy on their own.

## 10. Empty Data, `null`, and Duplicate Keys

### 10.1. Empty Stream

Terminal operations behave differently:

- `count()` returns `0`.
- `collect(toList())` returns an empty list.
- `reduce(identity, op)` returns `identity`.
- `max`/`min` return `Optional.empty()`.
- `findFirst`/`findAny` return `Optional.empty()`.

Example:

~~~java
Optional<Order> highest = Collections.<Order>emptyList()
        .stream()
        .max(Comparator.comparing(Order::getTotal));

System.out.println(highest.isPresent());
~~~

Stdout:

~~~text
false
~~~

### 10.2. `null` in the source

Do not let `null` enter the pipeline and hope the collector handles it automatically.

~~~java
List<Order> validOrders = ordersWithNulls.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.toList());
~~~

If a property such as `customer` can be `null`, define an explicit policy:

- Filter out invalid orders.
- Assign an `"UNKNOWN"` group if the domain allows it.
- Or reject the data at the validation boundary.

`groupingBy` must not receive a classifier that returns `null`; normalize or check before grouping.

### 10.3. Duplicate keys in `toMap`

~~~java
Map<String, Order> byCustomer = orders.stream()
        .collect(Collectors.toMap(
                Order::getCustomer,
                order -> order));
~~~

If a customer has multiple orders, keys collide and the overload without a merge function throws `IllegalStateException`.

To keep the latest order:

~~~java
Map<String, Order> latestByCustomer = orders.stream()
        .collect(Collectors.toMap(
                Order::getCustomer,
                order -> order,
                (left, right) ->
                        left.getOrderDate().isAfter(
                                right.getOrderDate())
                                ? left : right));
~~~

If two orders share the same date, this example picks `right`; if a result independent of source order is needed, add a tie-breaker using an exact timestamp or order ID.

### 10.4. `toList` guarantees no specific List type

`Collectors.toList()` makes no guarantee about the exact `List` type, mutability, serializability, or thread safety. If a specific `ArrayList` is required:

~~~java
List<Order> mutable = orders.stream()
        .collect(Collectors.toCollection(ArrayList::new));
~~~

If an unmodifiable list is needed, use `collectingAndThen` as shown earlier or an unmodifiable API appropriate for the Java version.

## 11. Performance and Parallel Streams

### 11.1. Do not assume parallel is faster

~~~java
Map<String, BigDecimal> totals = orders.parallelStream()
        .collect(Collectors.groupingBy(
                Order::getCustomer,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Order::getTotal,
                        BigDecimal::add)));
~~~

`groupingBy` in parallel may create multiple intermediate Maps and merge them. For small datasets or high key cardinality, the combine cost can outweigh parallel gains.

Start with a sequential stream. Switch to parallel only after measuring the actual workload and confirming the collector and logic are suitable.

### 11.2. `groupingByConcurrent`

If encounter order is not needed and concurrent grouping is desired, consider:

~~~java
ConcurrentMap<String, Long> counts =
        orders.parallelStream()
                .collect(Collectors.groupingByConcurrent(
                        Order::getCustomer,
                        Collectors.counting()));
~~~

Requires importing `ConcurrentMap`. `groupingByConcurrent` returns a concurrent map and has different ordering semantics from `groupingBy`. Do not use it when output ordering is part of the contract.

### 11.3. Do not share external mutable accumulators

Do not use an external `ArrayList` or `HashMap` and mutate it directly from `parallelStream().forEach(...)`. Collectors are designed so the framework manages intermediate containers and combining steps.

### 11.4. Keep side effects outside the pipeline

Do not send emails, write to databases, call APIs, or mutate order status inside `map`/`filter` just while building a report. These actions can execute in different orders or threads when the pipeline changes or runs in parallel.

Streams are suited for **transforming and aggregating data**. Side-effecting tasks need their own execution flow and transaction/error policy.

## 12. API Versions to Distinguish

| API | First Version | Notes |
|---|---:|---|
| Stream, `filter`, `map`, `flatMap`, `sorted`, `collect` | Java 8 | Core pipeline |
| `Collectors.groupingBy`, `partitioningBy`, `mapping`, `reducing`, `toMap` | Java 8 | Used in this lesson |
| `Comparator.comparing`, `thenComparing`, `reversed`, `nullsFirst`, `nullsLast` | Java 8 | Used in this lesson |
| `Collectors.filtering`, `Collectors.flatMapping` | Java 9 | Additional downstream collectors |
| `Collectors.toUnmodifiableList/Set/Map` | Java 10 | Unmodifiable result collections |
| `Collectors.teeing` | Java 12 | Combines two downstream collectors |
| `Stream.toList()` | Java 16 | Returns an unmodifiable List |
| `mapMulti` | Java 16 | Alternative to some `flatMap` cases |

The main lab does not require APIs newer than Java 8. When working in a Java 8 project, continue using `collect(Collectors.toList())`, `groupingBy`, `mapping`, `flatMap`, and Java 8 `Comparator` methods.

### 12.1. `teeing` in Java 12+

When needing to aggregate two results from the same Stream pipeline, Java 12+ provides `Collectors.teeing`. The snippet below assumes a model with `getTotal()`:

~~~java
// Java 12+
Map<String, String> summary = orders.stream()
        .collect(Collectors.teeing(
                Collectors.counting(),
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Order::getTotal,
                        BigDecimal::add),
                (count, total) ->
                        "count=" + count + ",total=" + total));
~~~

`teeing` takes two downstream collectors and a merger. This is an additional API; do not put it in Java 8 source code.

## 13. Common Mistakes When Aggregating Orders

1. **Forgetting to filter status before computing revenue.** `PENDING` or `CANCELLED` orders may be added by mistake.
2. **Using `map` instead of `flatMap` for line items.** The result is a Stream of Lists rather than a Stream of individual `OrderLine`s.
3. **Using `double` for money.** Can introduce decimal precision errors.
4. **Using `new BigDecimal(double)`.** Converts the binary floating-point value verbatim.
5. **Using `summingDouble` for revenue.** Unsuitable when exact monetary calculation is required.
6. **Using default `groupingBy` and assuming the Map is ordered.** Choose a map factory when order matters.
7. **Using `toMap` without a merge function when keys can collide.** Collector throws `IllegalStateException`.
8. **Using the wrong merge function for business logic.** Not every duplicate key should be summed.
9. **Multi-criteria sorting with `reversed()` in the wrong place.** Can accidentally reverse the tie-breaker too.
10. **Comparator using subtraction.** Can overflow on large integers.
11. **Comparator without a tie-breaker.** Top-N reports can become non-deterministic when primary keys tie.
12. **Calling `Optional.get()` when empty.** Can throw `NoSuchElementException`.
13. **Dividing to compute an average when count is 0.** Must check first.
14. **Reusing a Stream.** A Stream is consumed after a terminal operation.
15. **Mutating the source during pipeline execution.** Can cause errors or undefined results.
16. **Using side effects in `map`/`filter`.** Makes pipelines unpredictable and unsafe for parallel execution.
17. **Using `parallelStream` merely because data is large.** Must measure combine cost and overhead.
18. **Not distinguishing `Collectors.toList()` from `Stream.toList()`.** They differ in Java version and mutability guarantees.
19. **Grouping by display name instead of a stable ID.** Duplicate names or renames corrupt aggregations.
20. **Adding multiple currencies into a single sum.** Must group or convert currencies first.
21. **Not defining refund/cancellation rules.** Revenue reports can be wrong even if Stream code is correct.
22. **Not checking for empty/`null` data.** Can cause collector failures or wrong business results.
23. **Using `peek` to execute business logic.** `peek` is primarily for observing pipelines; do not rely on its side effects.
24. **Recomputing order totals repeatedly across multiple collectors.** If calculation is expensive, consider storing an immutable value or creating an appropriate projection/summary.
25. **Not testing data with tied totals.** Fails to catch tie-breaker bugs.
26. **Not checking for duplicate IDs.** Can mask data-quality bugs when using `toMap` merge.

## 14. Testing Aggregation Results

A report should be verified with concrete expected values, not just by eyeballing output that looks plausible.

For this lesson's dataset:

~~~java
if (orders.size() != 7) {
    throw new AssertionError("order count");
}

if (paid.size() != 5) {
    throw new AssertionError("paid count");
}

if (paidRevenue.compareTo(
        new BigDecimal("596.00")) != 0) {
    throw new AssertionError("paid revenue");
}

if (!"O-104,O-100,O-103".equals(topIds)) {
    throw new AssertionError("top three");
}
~~~

Use `compareTo` when checking monetary amounts if scale is not part of the contract. If scale is required, check `scale()` separately or use `equals` against an expected value with exact scale.

### 14.1. Test Suite to Include

| Case | Expectation |
|---|---|
| No orders | Empty list, count 0, total `BigDecimal.ZERO` |
| All orders `PAID` | Revenue equals sum of all orders |
| No `PAID` orders | No average division; `Optional` max is empty |
| Multiple orders for same customer | Customer total summed accurately |
| Multiple lines with same SKU | SKU revenue and quantity summed accurately |
| Two orders with equal totals | ID tie-breaker determines order |
| Duplicate order ID | Error or merge per defined policy |
| `null` customer | Validation/filter/group as `"UNKNOWN"` per contract |
| Amounts with different scales | Compared per `BigDecimal` policy |
| `PENDING`/`CANCELLED` orders | Excluded from `PAID` revenue |
| Multiple currencies | Not summed together without conversion |
| Dates across multiple months | Grouped accurately by `YearMonth` |

### 14.2. Cross-Checking Consistency Between Two Aggregation Approaches

In the program, `revenueByCustomer` uses `groupingBy + reducing`; `revenueByCustomerWithMerge` uses `toMap + merge`.

~~~java
boolean same = revenueByCustomer.equals(
        revenueByCustomerWithMerge);
~~~

Stdout:

~~~text
toMapMatchesGrouping=true
~~~

This is a useful cross-check when two implementations exist for the same report. In a real test suite, separate expected values into a test fixture so both implementations cannot share the same business bug.

## 15. Checklist When Writing Order Reports

- [ ] Defined which statuses count toward revenue.
- [ ] Identified the data source: order header vs. order lines.
- [ ] Order total is computed from line items under clear rules.
- [ ] Monetary values use `BigDecimal`.
- [ ] Scale and rounding mode are defined.
- [ ] Different currencies are not summed without conversion.
- [ ] Validation exists for quantity, price, customer ID, and order ID.
- [ ] Data is filtered by the right status before aggregating.
- [ ] `flatMap` is used when expanding orders into line items.
- [ ] Downstream collectors match the desired result types.
- [ ] `TreeMap`/`EnumMap` is used when deterministic iteration order is needed.
- [ ] A merge function handles duplicate keys when business rules allow them.
- [ ] A tie-breaker exists for ranking reports.
- [ ] `Optional` is handled when the source is empty.
- [ ] Averages never divide by zero.
- [ ] Streams are never reused.
- [ ] Source collections are never modified inside pipelines.
- [ ] Side effects are not used inside intermediate operations.
- [ ] Measured before switching to parallel streams.
- [ ] Tested empty orders, cancelled orders, pending orders, duplicate keys, and boundary values.
- [ ] Documented the Java baseline to avoid calling APIs newer than the target runtime.

## 16. Practice Exercises

### Exercise 1 — Total Revenue by Customer

Create a `Map<String, BigDecimal>` of total paid revenue by customer. Use `groupingBy` and `reducing`.

### Exercise 2 — Order Count by Status

Use `groupingBy(Order::getStatus, counting())`. Choose `EnumMap` so statuses follow enum order.

### Exercise 3 — Order Count by Region

Use `TreeMap` and `counting`. Compare the result with the default Map.

### Exercise 4 — Revenue by SKU

Use `flatMap` to flatten `OrderLine`s, then `groupingBy` SKU and `reducing` `BigDecimal`.

### Exercise 5 — Product Quantity by SKU

Use `summingInt`. Test a product appearing across multiple orders.

### Exercise 6 — Top 5 Orders

Sort by total descending, order ID ascending, then take 5 orders. Add two orders with equal totals to test the tie-breaker.

### Exercise 7 — Customer with Highest Revenue

Build a revenue-by-customer Map then use `entrySet().stream().max(...)`. Handle `Optional` when there is no data.

### Exercise 8 — Monthly Statistics

Use `YearMonth.from(order.getOrderDate())` to group order counts by month.

### Exercise 9 — Group by Region and Status

Use nested `groupingBy` to produce `Map<Region, Map<Status, Long>>`.

### Exercise 10 — Duplicate Keys in `toMap`

Try `toMap(Order::getCustomer, order -> order)` with multiple orders for the same customer. Observe the exception; then add a merge function picking the latest order.

### Exercise 11 — Exact Average

Compute average revenue per customer using `BigDecimal`. Define scale and rounding mode. Test an empty group.

### Exercise 12 — Null Customer

Create a record with a `null` customer. Build validation or a `"UNKNOWN"` grouping policy before calling `groupingBy`.

### Exercise 13 — Multi-Currency

Add a currency attribute. Group by customer and currency before summing.

### Exercise 14 — Parallel Collector

Run sequential and parallel on a large dataset. Compare results, runtime, and combine cost. Do not assume parallel is always faster.

### Exercise 15 — Immutable Report

Use `collectingAndThen` to create an unmodifiable list of top orders. Verify that `add` throws `UnsupportedOperationException`.

## 17. Review Questions and Answers

**1. What are the parts of a Stream pipeline?** — Source, intermediate operations, and terminal operation.

**2. Do intermediate operations execute immediately?** — No, they are lazy until a terminal operation is invoked.

**3. Can a Stream be reused after `collect`?** — No; a Stream is single-use.

**4. What does `filter` do?** — Retains elements that satisfy a `Predicate`.

**5. What does `map` do?** — Maps each element to another value.

**6. How does `flatMap` differ from `map`?** — `flatMap` flattens nested sub-streams into a single Stream.

**7. What are the main components of a Collector?** — Supplier, accumulator, combiner, finisher, and characteristics.

**8. What is `groupingBy` used for?** — Grouping elements by a classifier.

**9. What is a downstream collector?** — A collector that processes elements within each group.

**10. What type does `counting()` return?** — `Long`.

**11. What key type does `partitioningBy` use?** — `Boolean` (`true`/`false`).

**12. When is `mapping` used?** — When transforming elements before passing them into a downstream collector.

**13. What does `reducing(identity, mapper, op)` do?** — Maps elements and combines them using a binary operation and an identity value.

**14. What happens with `toMap` without a merge function when keys collide?** — Throws `IllegalStateException`.

**15. What does `Comparator.comparing` do?** — Creates a `Comparator` based on an extracted sort key.

**16. When is `thenComparing` used?** — When a secondary criterion is needed if the preceding criterion is tied.

**17. What does `reversed()` reverse?** — Reverses the order imposed by the current `Comparator`.

**18. Why add order ID to a top-orders Comparator?** — To give the result a deterministic tie-breaker.

**19. What does `max` return?** — `Optional<T>`.

**20. Why use `BigDecimal` for money?** — To avoid binary floating-point representation errors of `double`.

**21. How do `BigDecimal.equals` and `compareTo` differ?** — `equals` checks scale; `compareTo` compares numeric value.

**22. Why is `summingDouble` unsuitable for exact money?** — Because it uses `double`.

**23. How does `TreeMap` help in reports?** — Maintains key ordering by Comparator or natural order.

**24. What is `EnumMap` suited for?** — Keys that are `enum` constants.

**25. Does `Collectors.toList()` guarantee a mutable List?** — No; it makes no guarantee on implementation or mutability.

**26. Which Java version introduced `Stream.toList()`?** — Java 16.

**27. Which Java version introduced `Collectors.teeing`?** — Java 12.

**28. Should you modify the source collection inside `filter`/`map`?** — No.

**29. Should you use parallel streams by default for large data?** — No; measure and evaluate collector and combine costs first.

**30. How do you aggregate line items across multiple orders?** — `flatMap(Order::getLines...)` then group/reduce by SKU.

## 18. Summary

**Stream describes how to process data; Collector describes how to accumulate results; Comparator describes comparison order.** Combining these three APIs lets you build clear, testable order reports.

Key takeaways:

1. Filter statuses before computing revenue.
2. Use `map` to transform one element; use `flatMap` to flatten nested child data.
3. Use `groupingBy` to create groups and downstream collectors to aggregate each group.
4. Use `partitioningBy` for two `true`/`false` groups.
5. Use `counting`, `summingInt`, `mapping`, `reducing`, `maxBy`, and `collectingAndThen` according to the desired output.
6. Use `toMap` with a merge function when duplicate keys are valid.
7. Use `BigDecimal` for money and define a rounding policy.
8. Use `Comparator.comparing`, `reversed`, and `thenComparing` to build multi-criteria sorting.
9. Handle `Optional`, `null`, empty data, and duplicate keys explicitly.
10. Do not assume a `Map` is ordered without choosing an appropriate map factory.
11. Do not use side effects or mutate the source inside a pipeline.
12. Switch to parallel only after measuring actual performance.
13. Check the Java baseline before using APIs newer than Java 8.

### Maintained Official Documentation

- [Oracle Java SE 26 — Stream API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 26 — Collectors: groupingBy, partitioningBy, reducing, mapping, toMap, and downstream collectors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java SE 26 — Collector: mutable reduction and characteristics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html)
- [Oracle Java SE 26 — Comparator: comparing, reversed, thenComparing, nullsFirst, and nullsLast](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html)
- [Oracle Java SE 26 — BigDecimal: exact decimal arithmetic, compareTo, equals, and rounding](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html)
- [Oracle Java SE 26 — Map: key uniqueness, merge, and map ordering contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html)
- [Java Language Specification — Lambda Expressions and Method References](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html)