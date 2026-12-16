# Converting Filtering, Sorting, and Aggregation Problems from Loops to Specifications

This hands-on exercise starts from a familiar imperative program: iterating through a list, checking each condition, adding matching elements to a result list, sorting manually, and accumulating totals manually. Then, we convert the same problem to SQL, Java Stream, and an illustrative query DSL.

The goal is not to replace every loop with a new API. The goal is to learn how to separate **the desired result** from **the mechanical steps to produce the result**, choose the right abstraction, and preserve semantics during conversion.

After this lesson, you will be able to:

- Identify filter, sort, projection, grouping, and aggregation in imperative code.
- Write the same requirement using SQL and Java Stream.
- Read a DSL specification and understand what the engine needs to execute.
- Verify results with small datasets, define tie-breakers, and handle NULLs.
- Recognize cases where an imperative loop remains the clearer choice.

## 1. Running Example

A store persists orders with the following attributes:

| Field | Type | Meaning |
|---|---|---|
| orderId | String | Order ID |
| customer | String | Customer |
| region | String | Region |
| status | Enum/String | Order status |
| total | Decimal | Total amount |
| orderedAt | Date | Order date |

We use the same dataset across all exercises:

| orderId | customer | region | status | total | orderedAt |
|---|---|---|---|---:|---|
| O-101 | An | HCM | PAID | 1.500 | 2026-04-01 |
| O-102 | Bình | HN | PENDING | 800 | 2026-04-02 |
| O-103 | Chi | HCM | PAID | 1.000 | 2026-04-02 |
| O-104 | Dũng | DN | CANCELLED | 2.200 | 2026-04-03 |
| O-105 | An | HCM | PAID | 700 | 2026-04-04 |
| O-106 | Hà | HN | PAID | 3.000 | 2026-04-05 |
| O-107 | Chi | HCM | REFUNDED | 1.200 | 2026-04-06 |
| O-108 | Bình | HN | PAID | 1.500 | 2026-04-07 |

Convention: amounts in the tables use a dot as the thousands separator; in code, we use exact decimals, for example `1500.00`. Do not use floating-point for adding money.

## 2. Initial Imperative Problem

Requirement: retrieve paid orders with a total amount of 1.000 or more, sorted by total amount descending; if totals are equal, sort by order ID ascending.

One way to write it using a loop:

~~~java
List<Order> selected = new ArrayList<>();

for (Order order : orders) {
    if (order.status() == Status.PAID
            && order.total().compareTo(new BigDecimal("1000")) >= 0) {
        selected.add(order);
    }
}

selected.sort(
    Comparator.comparing(Order::total)
        .reversed()
        .thenComparing(Order::orderId)
);
~~~

This code is correct, readable, and completely valid. However, the reader has to identify the intents manually:

- Row selection condition: status is PAID.
- Threshold condition: total >= 1.000.
- Ordering: total descending.
- Tie-breaker: orderId ascending.

When the problem adds grouping, distinct, projection, or multiple conditions, nested loops and accumulator variables can bury the intent in state-update details.

## 3. Decomposing Imperative Steps into Data Transformations

Let's label each part of the code snippet:

| Imperative code | Data meaning | Common abstraction |
|---|---|---|
| `if (predicate)` | Select rows matching a condition | Filter / WHERE |
| `selected.add(value)` | Collect matching rows | Collect |
| Create new object from fields | Select columns or transform records | Projection / SELECT / map |
| `sort(...)` | Define result order | ORDER BY / sorted |
| `sum += amount` | Compute sum | SUM / reduce |
| Map by key then sum | Partition into groups and aggregate | GROUP BY / groupingBy |
| Count inside a loop | Count elements | COUNT / counting |

This is the most important step when converting: describe the exact semantics first, then choose the syntax of SQL, Stream, or a DSL.

Not every loop can be replaced by a map/filter operation. Loops with order-dependent state, I/O, retries, or dynamic early termination may still require imperative control flow.

## 4. Preparing the Java Model

The example uses Java records, an enum, and BigDecimal:

~~~java
enum Status {
    PAID, PENDING, CANCELLED, REFUNDED
}

record Order(
    String orderId,
    String customer,
    String region,
    Status status,
    BigDecimal total,
    LocalDate orderedAt
) {}
~~~

Creating the data:

~~~java
List<Order> orders = List.of(
    new Order("O-101", "An", "HCM", Status.PAID,
        new BigDecimal("1500"), LocalDate.parse("2026-04-01")),
    new Order("O-102", "Bình", "HN", Status.PENDING,
        new BigDecimal("800"), LocalDate.parse("2026-04-02")),
    new Order("O-103", "Chi", "HCM", Status.PAID,
        new BigDecimal("1000"), LocalDate.parse("2026-04-02")),
    new Order("O-104", "Dũng", "DN", Status.CANCELLED,
        new BigDecimal("2200"), LocalDate.parse("2026-04-03")),
    new Order("O-105", "An", "HCM", Status.PAID,
        new BigDecimal("700"), LocalDate.parse("2026-04-04")),
    new Order("O-106", "Hà", "HN", Status.PAID,
        new BigDecimal("3000"), LocalDate.parse("2026-04-05")),
    new Order("O-107", "Chi", "HCM", Status.REFUNDED,
        new BigDecimal("1200"), LocalDate.parse("2026-04-06")),
    new Order("O-108", "Bình", "HN", Status.PAID,
        new BigDecimal("1500"), LocalDate.parse("2026-04-07"))
);
~~~

Subsequent Java examples use corresponding imports from `java.util`, `java.util.stream`, `java.math`, and `java.time`. The code uses records and Stream.toList(), so it assumes Java 16 or later; for older Java versions, replace records with classes and use Collectors.toList().

## 5. Converting Filter and Sort to Java Stream

Declarative pipeline:

~~~java
BigDecimal minimum = new BigDecimal("1000");

List<Order> result = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .sorted(
        Comparator.comparing(Order::total)
            .reversed()
            .thenComparing(Order::orderId)
    )
    .toList();
~~~

Reading the pipeline from top to bottom:

1. Obtain a stream from orders.
2. Keep only PAID orders.
3. Keep only orders with total >= minimum.
4. Sort by total descending, then orderId ascending.
5. Collect the results into a List.

Result:

| Rank | orderId | customer | total |
|---:|---|---|---:|
| 1 | O-106 | Hà | 3.000 |
| 2 | O-101 | An | 1.500 |
| 3 | O-108 | Bình | 1.500 |
| 4 | O-103 | Chi | 1.000 |

There are 4 orders. The total amount of the result set is 7.000.

Note: A Stream pipeline is lazy until a terminal operation such as `toList()`, `collect()`, or `reduce()`. Intermediate operations describe transformations; the terminal operation triggers traversal of the data.

## 6. Same Requirement in SQL

Suppose the data resides in the `orders` table:

~~~sql
SELECT order_id, customer, region, status, total, ordered_at
FROM orders
WHERE status = 'PAID'
  AND total >= 1000
ORDER BY total DESC, order_id ASC;
~~~

SQL describes the set of rows and the order to return. The database optimizer chooses how to read the table, use indexes, join, or sort based on the schema, statistics, and cost model.

If the amount threshold comes from a request, bind parameters:

~~~sql
SELECT order_id, customer, total
FROM orders
WHERE status = ?
  AND total >= ?
ORDER BY total DESC, order_id ASC;
~~~

The status and minimum values are passed separately via a prepared statement. Do not concatenate input strings into SQL.

SQL and Java Stream can produce the same result on the same data, but their execution engines differ. SQL can usually push filtering/sorting down to the database; Java Stream processes objects already in the JVM. Choose where to process based on data locality, size, and data transfer cost.

## 7. Exercise 1 — Filtering and Sorting

**Basic objective**

From the given dataset, retrieve PAID orders with total >= 1.000 and sort by:

1. total descending.
2. If totals are equal, orderId ascending.

**Hands-on requirements**

- Write a loop version.
- Write a Java Stream version.
- Write an SQL version.
- Record the row count and the order of results.

**Verification answer**

The result has exactly four orders in the order O-106, O-101, O-108, O-103. The total amount is 7.000.

Common mistakes:

- Using `>` instead of `>=`, which drops O-103.
- Forgetting the status condition, which lets O-104 or O-107 slip in.
- Sorting only by total without a tie-breaker, leaving the order of the two 1.500 orders unguaranteed.
- Using `double` for money, which can introduce rounding errors when aggregating large datasets.

## 8. Exercise 2 — Taking the Top Three Orders

Extend Exercise 1: take only the three highest-priority orders in the same order.

Java Stream:

~~~java
List<Order> topThree = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .sorted(
        Comparator.comparing(Order::total)
            .reversed()
            .thenComparing(Order::orderId)
    )
    .limit(3)
    .toList();
~~~

SQL:

~~~sql
SELECT order_id, customer, total
FROM orders
WHERE status = 'PAID'
  AND total >= 1000
ORDER BY total DESC, order_id ASC
FETCH FIRST 3 ROWS ONLY;
~~~

Some databases use `LIMIT 3` instead of `FETCH FIRST`. Syntax depends on the dialect.

The result is O-106, O-101, and O-108. The tie-breaker is crucial: without a secondary sort key, the top 3 set can vary between runs when multiple rows tie.

## 9. Exercise 3 — Aggregating by Region

Requirement: keep only PAID orders, then group by region and compute:

- Number of orders in each region.
- Total amount of the orders in the region.

SQL:

~~~sql
SELECT
    region,
    COUNT(*) AS order_count,
    SUM(total) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY total_amount DESC, region ASC;
~~~

Result:

| region | order_count | total_amount |
|---|---:|---:|
| HN | 2 | 4.500 |
| HCM | 3 | 3.200 |

Region DN does not appear because it has no PAID orders. If regions without orders must also be displayed, there must be a `regions` table and a LEFT JOIN with the aggregated set, followed by COALESCE to turn missing values into 0.

Java Stream:

~~~java
Map<String, List<Order>> groups = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(Order::region));

Map<String, RegionSummary> summaries = new TreeMap<>();

groups.forEach((region, group) -> {
    BigDecimal sum = group.stream()
        .map(Order::total)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

    summaries.put(region, new RegionSummary(group.size(), sum));
});

List<Map.Entry<String, RegionSummary>> sortedSummaries =
    summaries.entrySet().stream()
        .sorted(
            Comparator.<Map.Entry<String, RegionSummary>, BigDecimal>
                comparing(entry -> entry.getValue().totalAmount())
                .reversed()
                .thenComparing(Map.Entry.comparingByKey())
        )
        .toList();
~~~

With the model:

~~~java
record RegionSummary(long orderCount, BigDecimal totalAmount) {}
~~~

This snippet uses groupingBy to express grouping. The final loop merely formats/puts group results into a map; if you want a purer pipeline, you can use a custom collector or `collectingAndThen`.

## 10. Exercise 4 — Customer Totals and HAVING

Requirements:

1. Count only PAID orders.
2. Group by customer.
3. Compute total amount per customer.
4. Keep only customers with a total amount of 2.000 or more.
5. Sort by total amount descending; if tied, by customer name ascending.

SQL:

~~~sql
SELECT
    customer,
    SUM(total) AS paid_total
FROM orders
WHERE status = 'PAID'
GROUP BY customer
HAVING SUM(total) >= 2000
ORDER BY paid_total DESC, customer ASC;
~~~

Grouping results before HAVING, after sorting:

| customer | paid_total |
|---|---:|
| Hà | 3.000 |
| An | 2.200 |
| Bình | 1.500 |
| Chi | 1.000 |

After HAVING:

| Rank | customer | paid_total |
|---:|---|---:|
| 1 | Hà | 3.000 |
| 2 | An | 2.200 |

Java Stream:

~~~java
Map<String, BigDecimal> paidTotals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::customer,
        Collectors.mapping(
            Order::total,
            Collectors.reducing(BigDecimal.ZERO, BigDecimal::add)
        )
    ));

List<Map.Entry<String, BigDecimal>> qualifyingCustomers =
    paidTotals.entrySet().stream()
        .filter(entry ->
            entry.getValue().compareTo(new BigDecimal("2000")) >= 0
        )
        .sorted(
            Map.Entry.<String, BigDecimal>comparingByValue()
                .reversed()
                .thenComparing(Map.Entry.comparingByKey())
        )
        .toList();
~~~

Distinguishing WHERE and HAVING:

- WHERE filters individual rows before grouping.
- HAVING filters groups after aggregation.

Putting the group total condition into WHERE changes the meaning of the query.

## 11. Exercise 5 — Writing a DSL Specification

Suppose the application has an illustrative DSL:

~~~text
FROM orders
WHERE status == "PAID" AND total >= 1000
SELECT orderId, customer, total
ORDER BY total DESC, orderId ASC
LIMIT 3
~~~

This specification describes:

- The data source `orders`.
- The predicate to satisfy.
- The fields to return.
- The result order.
- The maximum number of rows.

This is a hypothetical syntax for learning expression; it is not standard syntax of SQL, Java, or any existing DSL.

**Practice**

1. Mark which parts are structure: FROM, WHERE, SELECT, ORDER BY, LIMIT.
2. Mark which parts are values: PAID, 1000, and 3.
3. Identify which fields/operators must be allowed by the schema registry.
4. Write the corresponding AST.
5. State the steps the engine must perform before execution.

Conceptual AST:

~~~text
Query
├── Source(orders)
├── Filter
│   └── And
│       ├── Equal(Field(status), String("PAID"))
│       └── GreaterOrEqual(Field(total), Number(1000))
├── Project(orderId, customer, total)
├── Sort(total DESC, orderId ASC)
└── Limit(3)
~~~

The engine needs to validate the source and fields, type-check literals/operators, check read permissions, build a plan, bind values, and execute within a resource budget. Never turn the entire source text into SQL by string concatenation.

## 12. Exercise 6 — Choosing the Right Transformation

For each imperative snippet, identify the corresponding abstraction:

**A.**

~~~java
if (order.status() == Status.PAID) {
    selected.add(order);
}
~~~

Answer: filter/WHERE.

**B.**

~~~java
sum = sum.add(order.total());
~~~

Answer: SUM/reduce, though the scope of data being summed must be determined.

**C.**

~~~java
totalsByCustomer.merge(
    order.customer(),
    order.total(),
    BigDecimal::add
);
~~~

Answer: GROUP BY customer combined with SUM(total).

**D.**

~~~java
Comparator.comparing(Order::total).reversed()
~~~

Answer: ORDER BY total DESC.

**E.**

~~~java
if (total.compareTo(threshold) >= 0) { ... }
~~~

Answer: predicate `total >= threshold`; it can be filter/WHERE or HAVING depending on whether `total` is a per-row value or an aggregate result.

## 13. Building Your Own Imperative Version for Aggregation

Write a loop to compute the PAID total per customer:

~~~java
Map<String, BigDecimal> totals = new HashMap<>();

for (Order order : orders) {
    if (order.status() == Status.PAID) {
        totals.merge(
            order.customer(),
            order.total(),
            BigDecimal::add
        );
    }
}
~~~

Then compare it with the Stream version in Exercise 4.

Answer:

- Which version makes the filter condition clearer?
- Which version makes it easier to add another transformation step?
- Which version is easier to debug step by step?
- Is it necessary to preserve key order in the map?
- If the dataset is very large and resides in a database, where should aggregation happen?

There is no absolute answer. Stream helps describe a pipeline in the JVM; loops can be easier to follow when stateful logic is involved; SQL is usually appropriate when data resides in a database and can be aggregated close to storage.

## 14. A Pipeline Does Not Mean Every Operation Is Lazy

Java Stream is generally lazy in intermediate operations, but operations like `sorted` need to see the entire input before emitting the final result. `limit` after `sorted` does not mean reading only the first three rows.

Example:

~~~java
orders.stream()
    .filter(predicate)
    .sorted(comparator)
    .limit(3)
    .toList();
~~~

To know the top 3 according to a general comparator, `sorted` usually needs to sort the entire filtered set. A database optimizer can use a top-N sort or an appropriate index; Java Stream does not automatically have the same optimization capability.

When only the min/max or top-k is needed on very large datasets, consider an appropriate algorithm instead of sorting everything by default.

## 15. Nulls, Missing Values, and Invalid Data

The sample dataset has no null totals, but real-world systems can encounter:

- `total = NULL` in the database.
- Missing `customer`.
- `status` having a value outside the current enum.
- Negative `total` due to refunds or adjustments.

In SQL, comparing `NULL >= 1000` yields UNKNOWN; WHERE only keeps rows where the predicate is TRUE. In Java, calling `compareTo` on null throws a NullPointerException if unhandled.

Decide the semantics upfront:

- Reject records missing `total`?
- Skip those records?
- Treat null as 0?
- Separate into an "unset value" group?

Do not let SQL and Java accidentally behave differently. If null carries business meaning, model and test it explicitly.

## 16. Ordering, Tie-Breakers, and Reproducibility

A result set without ORDER BY has no guaranteed order in SQL. A stream may preserve encounter order with certain sources and operations, but you should not rely on the arbitrary order of a HashMap.

To make top-N results reproducible:

- Define a primary sort key.
- Add a unique tie-breaker, such as `orderId`.
- Specify collation/case sensitivity for strings.
- If paginating, use a stable order and consider keyset pagination.

A good declarative specification must describe every condition that affects the observable result.

## 17. When to Use SQL, Java Stream, or a Loop?

| Situation | Usually appropriate choice | Reason |
|---|---|---|
| Data is in a relational database | SQL | Filter, join, and aggregate close to storage |
| Data is already in the JVM | Java Stream or loop | No database round-trip needed |
| Pure map/filter/reduce pipeline | Java Stream | Clear transformation intent |
| Complex stateful logic, break/continue, or multiple side effects | Loop | Explicit control flow, easier state management |
| Users need to describe conditions themselves | DSL with constrained grammar | Can validate and control capabilities |
| Group aggregation needed in a large database | SQL GROUP BY | Database can use indexes, parallelism, and optimizer |

Do not load an entire large table into the JVM just to filter with Stream if the database can filter and aggregate effectively. Conversely, there is no need to send a small in-memory list back to the database just to sort it.

## 18. Side Effects in a Pipeline

Avoid shared mutable state in Streams:

~~~java
List<Order> selected = new ArrayList<>();

orders.parallelStream().forEach(order -> {
    if (order.status() == Status.PAID) {
        selected.add(order);
    }
});
~~~

This snippet is unsafe because multiple threads can modify the ArrayList concurrently. Use filter/collect instead:

~~~java
List<Order> selected = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
~~~

Even with sequential Streams, side effects inside map/filter make pipelines hard to test and sensitive to changes in execution strategy. Prefer pure functions; perform database writes, event publishing, or service calls at clear boundaries.

## 19. Verifying Results with Small Tests

Write tests for invariants:

- Every result has status PAID.
- Every result has total >= 1.000.
- Results are properly sorted.
- No duplicate `orderId` if input has no duplicates.
- Total amount of results equals 7.000.
- Result count equals 4.

Example:

~~~java
assertEquals(4, result.size());
assertEquals(
    List.of("O-106", "O-101", "O-108", "O-103"),
    result.stream().map(Order::orderId).toList()
);
assertEquals(
    new BigDecimal("7000"),
    result.stream()
        .map(Order::total)
        .reduce(BigDecimal.ZERO, BigDecimal::add)
);
~~~

Testing invariants is usually more durable than asserting only a debug string or an implementation detail.

## 20. Final Synthesis Exercise

Design a revenue report per customer for April 2026:

1. Include only PAID orders.
2. Include only dates from 2026-04-01 up to before 2026-05-01.
3. Group by customer.
4. Compute order count and total amount.
5. Keep only customers with at least two orders.
6. Sort by total amount descending, then customer name ascending.

**SQL Hint**

~~~sql
SELECT
    customer,
    COUNT(*) AS order_count,
    SUM(total) AS paid_total
FROM orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-04-01'
  AND ordered_at < DATE '2026-05-01'
GROUP BY customer
HAVING COUNT(*) >= 2
ORDER BY paid_total DESC, customer ASC;
~~~

Groups before HAVING, after sorting:

| customer | order_count | paid_total |
|---|---:|---:|
| Hà | 1 | 3.000 |
| An | 2 | 2.200 |
| Bình | 1 | 1.500 |
| Chi | 1 | 1.000 |

After `HAVING COUNT(*) >= 2`, only the following remains:

| customer | order_count | paid_total |
|---|---:|---:|
| An | 2 | 2.200 |

**Java Stream Hint**

You can filter status/date, group by customer, create a summary with count and sum, filter count >= 2, and then sort by sum DESC and customer ASC. Use LocalDate for date comparisons and BigDecimal for adding money.

## 21. Sample Java Solution for the Final Synthesis Exercise

~~~java
record CustomerSummary(
    long orderCount,
    BigDecimal paidTotal
) {}

Map<String, List<Order>> byCustomer = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> !order.orderedAt().isBefore(
        LocalDate.parse("2026-04-01")
    ))
    .filter(order -> order.orderedAt().isBefore(
        LocalDate.parse("2026-05-01")
    ))
    .collect(Collectors.groupingBy(Order::customer));

List<Map.Entry<String, CustomerSummary>> report =
    byCustomer.entrySet().stream()
        .map(entry -> {
            List<Order> group = entry.getValue();
            BigDecimal sum = group.stream()
                .map(Order::total)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            return Map.entry(
                entry.getKey(),
                new CustomerSummary(group.size(), sum)
            );
        })
        .filter(entry -> entry.getValue().orderCount() >= 2)
        .sorted(
            Comparator.<Map.Entry<String, CustomerSummary>, BigDecimal>
                comparing(entry -> entry.getValue().paidTotal())
                .reversed()
                .thenComparing(Map.Entry.comparingByKey())
        )
        .toList();
~~~

With the sample dataset, the report contains only An. The code prioritizes readability; in a real application, you can encapsulate the aggregation in a dedicated collector or an SQL query to avoid materializing entire groups in the JVM.

## 22. Self-Assessment

Before finishing, answer for yourself:

1. How does Filter differ from HAVING?
2. Why does top-N need a tie-breaker?
3. Why does Java Stream not equate to a database query optimizer?
4. Why should `double` not be used for adding money?
5. When is an imperative loop easier to understand than Stream?
6. If users provide filter conditions, why should the DSL be parsed into an AST instead of running `eval`?
7. When should aggregation run in the database instead of loading data into the JVM?

You have completed the lesson when you can write the same requirement using a loop, SQL, and Java Stream, explain why the results match, and identify the assumptions to check when data has NULLs, unstable ordering, or side effects.

## Key Takeaways

Converting from loops to specifications begins by identifying filter, projection, sort, grouping, and aggregation. SQL describes results over data in a database; Java Stream describes pipelines over data in the JVM; a DSL lets users express structure within a controlled grammar. Preserve semantics for thresholds, NULLs, currency, grouping, and ordering; add tie-breakers for top-N; use small tests to verify results. Declarative code clarifies what to achieve, while the engine still decides how to execute it. Choose the abstraction based on data location, scale, optimization capabilities, and side-effect complexity.
