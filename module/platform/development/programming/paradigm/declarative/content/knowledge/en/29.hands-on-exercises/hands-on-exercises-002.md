# Comparing SQL, Java Stream, and a Reference Result on the Same Dataset

In this hands-on exercise, you will express the same order filtering and aggregation requirement in both SQL and Java Stream, then compare both against an independently computed reference result. The goal is to verify whether two executors preserve identical semantics when encountering comparison thresholds, null values, non-matching statuses, ordering, and monetary arithmetic.

This is an exercise in declarative programming: SQL and Java Stream describe data filtering/transformation operations, while the database engine and Java runtime execute them through their own mechanisms. We fix a dataset and a contract, then check the results on both sides. Do not change conditions merely to force the outputs to match.

## 1. Objectives and Expected Outcomes

After this exercise, you will be able to:

- Write a single business predicate and express it in both SQL and Java Stream.
- Use the exact same data snapshot for both executors.
- Handle strict greater-than thresholds and null values consistently.
- Use DECIMAL and BigDecimal to avoid monetary arithmetic errors.
- Define clearly when result ordering matters.
- Reconcile both the detailed order list and per-customer aggregations.
- Distinguish semantic bugs from data, mapping, or environment issues.

## 2. Business Problem

An e-commerce system needs to retrieve paid orders with a total amount strictly greater than 500,000 VND. The detailed list is sorted by total amount descending; if two orders have the same total amount, sort by order ID ascending.

From the qualifying orders, the system further aggregates by customer:

- `order_count`: number of qualifying orders.
- `total_amount`: total amount of qualifying orders.

Exercise contract:

1. `status` must equal `PAID`.
2. `total` must be strictly greater than `500000.00` VND; equal to the threshold is excluded.
3. `total = NULL` does not satisfy the predicate and is excluded.
4. Money is calculated using exact decimals, not floating-point.
5. The detailed list is ordered by `total DESC, id ASC`.
6. The aggregated result is sorted by `customer_id ASC`.
7. Each qualifying order is counted exactly once; do not use `DISTINCT` to mask unintended duplicates.

## 3. Creating the Same Dataset

Use a simple schema:

| Column | Type | Meaning |
|---|---|---|
| id | VARCHAR | Order ID |
| customer_id | VARCHAR | Customer ID |
| status | VARCHAR | Order status |
| total | DECIMAL(12,2) | Total amount in VND, nullable |

The records intentionally include equal-to-threshold, below-threshold, null, other statuses, and two orders with the same total amount.

~~~sql
CREATE TABLE orders (
    id          VARCHAR(10) PRIMARY KEY,
    customer_id VARCHAR(10) NOT NULL,
    status      VARCHAR(20) NOT NULL,
    total       DECIMAL(12, 2)
);

INSERT INTO orders (id, customer_id, status, total) VALUES
    ('O-101', 'C-01', 'PAID',       750000.00),
    ('O-102', 'C-01', 'PAID',       500000.00),
    ('O-103', 'C-02', 'PENDING',    900000.00),
    ('O-104', 'C-02', 'PAID',      1200000.00),
    ('O-105', 'C-01', 'PAID',       500000.01),
    ('O-106', 'C-03', 'PAID',            NULL),
    ('O-107', 'C-03', 'CANCELLED', 1600000.00),
    ('O-108', 'C-04', 'PAID',            0.00),
    ('O-109', 'C-02', 'PAID',       750000.00);
~~~

If your database uses different syntax for decimal types or multi-row inserts, adjust the syntax while keeping the exact values and exact numeric types. Do not convert `total` to `FLOAT` or `DOUBLE`.

## 4. Creating the Reference Result Before Writing Both Executors

Read each row and apply the contract manually. This serves as a small oracle so you do not have to trust either implementation blindly during comparison.

| ID | Status | Total (VND) | Decision | Reason |
|---|---|---:|---|---|
| O-101 | PAID | 750,000.00 | Keep | Paid and greater than threshold |
| O-102 | PAID | 500,000.00 | Exclude | Equal to threshold, not greater |
| O-103 | PENDING | 900,000.00 | Exclude | Status is not PAID |
| O-104 | PAID | 1,200,000.00 | Keep | Qualifying |
| O-105 | PAID | 500,000.01 | Keep | Exceeds threshold by 0.01 |
| O-106 | PAID | NULL | Exclude | No value to compare |
| O-107 | CANCELLED | 1,600,000.00 | Exclude | Status is not PAID |
| O-108 | PAID | 0.00 | Exclude | Below threshold |
| O-109 | PAID | 750,000.00 | Keep | Qualifying |

Detailed list after sorting:

| Rank | ID | Customer | Total (VND) |
|---:|---|---|---:|
| 1 | O-104 | C-02 | 1,200,000.00 |
| 2 | O-101 | C-01 | 750,000.00 |
| 3 | O-109 | C-02 | 750,000.00 |
| 4 | O-105 | C-01 | 500,000.01 |

Orders O-101 and O-109 have the same total amount, so tie-breaking by `id` ascending places O-101 before O-109.

Reference aggregation result:

| Customer | Order count | Total amount (VND) |
|---|---:|---:|
| C-01 | 2 | 1,250,000.01 |
| C-02 | 2 | 1,950,000.00 |

Customers C-03 and C-04 do not appear because they have no qualifying orders. Do not create zero-sum groups for customers without matching orders.

## 5. Implementing in SQL

First, retrieve the detailed list:

~~~sql
SELECT id, customer_id, total
FROM orders
WHERE status = 'PAID'
  AND total > CAST(500000.00 AS DECIMAL(12, 2))
ORDER BY total DESC, id ASC;
~~~

The greater-than threshold condition with `total IS NULL` evaluates to `UNKNOWN` under SQL's three-valued logic. The `WHERE` clause only retains rows whose condition is `TRUE`, so O-106 is excluded. This matches the exercise contract.

Next, aggregate over the same predicate:

~~~sql
WITH qualifying_orders AS (
    SELECT customer_id, total
    FROM orders
    WHERE status = 'PAID'
      AND total > CAST(500000.00 AS DECIMAL(12, 2))
)
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total) AS total_amount
FROM qualifying_orders
GROUP BY customer_id
ORDER BY customer_id ASC;
~~~

Do not add `DISTINCT`: each qualifying order row contributes once to `COUNT` and `SUM`. If rows are duplicated by a join in an extended version of the exercise, fix the root cause of duplication according to the data relationships and grain rather than arbitrarily applying `DISTINCT`.

## 6. Implementing in Java Stream

Use `BigDecimal` for `total`. The following example uses records and `Stream.toList()`, suitable for Java 16 and later.

~~~java
import java.math.BigDecimal;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

enum Status {
    PAID, PENDING, CANCELLED
}

record Order(
    String id,
    String customerId,
    Status status,
    BigDecimal total
) {}

record CustomerSummary(
    String customerId,
    long orderCount,
    BigDecimal totalAmount
) {}

BigDecimal threshold = new BigDecimal("500000.00");

List<Order> qualifyingOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order ->
        order.total() != null
            && order.total().compareTo(threshold) > 0
    )
    .sorted(
        Comparator.comparing(Order::total)
            .reversed()
            .thenComparing(Order::id)
    )
    .toList();

Map<String, List<Order>> byCustomer =
    qualifyingOrders.stream().collect(
        Collectors.groupingBy(
            Order::customerId,
            TreeMap::new,
            Collectors.toList()
        )
    );

List<CustomerSummary> summaries = byCustomer.entrySet().stream()
    .map(entry -> new CustomerSummary(
        entry.getKey(),
        entry.getValue().size(),
        entry.getValue().stream()
            .map(Order::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add)
    ))
    .toList();
~~~

`compareTo(threshold) > 0` checks whether the numeric value is strictly greater than the threshold. Do not use `double`, and do not use `BigDecimal.equals()` for threshold comparison because `equals()` also considers scale (`500000.0` and `500000.00` may not be equal according to `equals`). Null is explicitly filtered out so `compareTo` is never called on a null value.

With Java 8 or 11, replace records with immutable POJOs and replace `Stream.toList()` with `collect(Collectors.toList())`. The comparator must still preserve the `id ASC` tie-breaker.

## 7. Comparing Both Executors Against the Oracle

Run SQL and Java on the exact same dataset, snapshot, and threshold. The expected results must match the reference tables:

**Detailed list**

| Position | Expected ID | Expected total |
|---:|---|---:|
| 1 | O-104 | 1,200,000.00 |
| 2 | O-101 | 750,000.00 |
| 3 | O-109 | 750,000.00 |
| 4 | O-105 | 500,000.01 |

**Aggregation**

| Customer | Expected count | Expected total |
|---|---:|---:|
| C-01 | 2 | 1,250,000.01 |
| C-02 | 2 | 1,950,000.00 |

If the detailed list is right but the aggregation is wrong, inspect the group/reduce step. If both SQL and Java are wrong in the same way, revisit the oracle and contract; differential agreement alone does not prove both are correct.

## 8. Creating an Independent Reference Evaluator

In this small exercise, the decision table in Section 4 is the reference oracle. If you want to automate the oracle, write a simple loop separate from the SQL query and Stream pipeline:

~~~java
import java.util.ArrayList;

List<Order> reference = new ArrayList<>();

for (Order order : orders) {
    if (order.status() != Status.PAID) {
        continue;
    }
    if (order.total() == null) {
        continue;
    }
    if (order.total().compareTo(threshold) <= 0) {
        continue;
    }
    reference.add(order);
}

reference.sort(
    Comparator.comparing(Order::total)
        .reversed()
        .thenComparing(Order::id)
);
~~~

This is an intentionally simple reference implementation. It helps verify SQL and Stream, though it is not completely semantically independent because it still translates the contract into Java. Therefore, keep the manually computed result table as a golden fixture and review boundary cases.

## 9. Writing Assertions Instead of Just Inspecting Output

Example assertions using JUnit:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

List<String> actualIds = qualifyingOrders.stream()
    .map(Order::id)
    .toList();

assertEquals(
    List.of("O-104", "O-101", "O-109", "O-105"),
    actualIds
);

assertEquals(2, summaries.size());
assertEquals("C-01", summaries.get(0).customerId());
assertEquals(2L, summaries.get(0).orderCount());
assertEquals(
    0,
    new BigDecimal("1250000.01")
        .compareTo(summaries.get(0).totalAmount())
);
assertEquals("C-02", summaries.get(1).customerId());
assertEquals(2L, summaries.get(1).orderCount());
assertEquals(
    0,
    new BigDecimal("1950000.00")
        .compareTo(summaries.get(1).totalAmount())
);
~~~

This is a JUnit 5 example; place the code inside a test method and project fixture. Compare monetary amounts with `compareTo()` when the contract specifies numeric equality. For SQL integration tests, read the result set and map it into the same canonical result model before asserting.

## 10. Mandatory Boundary Test Cases

| Case | Modified input | Result to verify |
|---|---|---|
| Exact threshold | O-102 = 500000.00 | Excluded due to strict greater-than |
| Smallest above threshold | O-105 = 500000.01 | Kept |
| Null | O-106 total = NULL | Excluded in both SQL and Java |
| Wrong status | O-103 PENDING | Excluded despite large total |
| Cancelled | O-107 CANCELLED | Excluded despite large total |
| Two equal totals | O-101 and O-109 | O-101 comes first by ID |
| Zero total | O-108 | Excluded |
| Customer with no qualifying orders | C-03, C-04 | Absent from aggregation |

Additional cases to expand coverage:

- Add a qualifying order for C-01 and check that count/sum increment properly.
- Add an order with a very large `total` near the maximum precision of `DECIMAL`.
- Use a `total` with a different scale but the same numeric value, e.g., `750000.0`.
- Re-run the same query against an unchanged dataset snapshot and verify deterministic results.
- Remove `ORDER BY` from SQL, then compare as a bag/multiset rather than a sequence; do not assume the database preserves arbitrary order.

## 11. Verifying NULL Semantics

SQL represents comparisons with `NULL` using `UNKNOWN`. For example:

~~~sql
SELECT NULL > 500000.00;
~~~

The result is `UNKNOWN`, not `TRUE` or `FALSE`. In `WHERE`, rows are kept only when the predicate evaluates to `TRUE`.

Java has no three-valued Boolean in `Predicate<Order>`. This exercise chooses the semantics where null does not satisfy the condition, so it uses the guard `order.total() != null`. If your DSL requires preserving `UNKNOWN` separately for use in `NOT`/`OR` or projections, a `TRUE`/`FALSE`/`UNKNOWN` result type is needed instead of coercing null to false in every expression.

## 12. Verifying Bag Semantics and Duplicates

SQL defaults to bag semantics: if a join or source produces two rows with identical selected columns, both may appear. Java Stream on a `List` also preserves every input element; grouping and reduce process each element.

In this dataset, `id` is the primary key and each order appears once. To test duplicates, create a dedicated fixture with two output rows that have identical selected columns yet represent two distinct valid orders. If the contract specifies bag semantics, both must be retained. Use `DISTINCT` or `Set` only when the specification explicitly requires deduplication.

## 13. Verifying Snapshot Consistency

Never run SQL before updating the dataset, then run Java after the data has changed, and conclude that the two executors differ. Both sides must receive the exact same input snapshot:

~~~text
Dataset snapshot S1
       |
       +----> SQL executor ----> SQL result
       |
       +----> Java evaluator --> Java result
       |
       +----> Reference oracle -> Expected result
~~~

In database integration tests, you can use isolated transactions/fixtures or a dedicated test database. For Java, load the exact same values from the fixture. Record the threshold, schema version, and input snapshot so failures are reproducible.

## 14. Distinguishing Semantic Bugs from Environment Issues

When the two results differ, check in order:

1. Are the dataset and threshold identical?
2. Is SQL running against the right schema and database?
3. Is `total` truly `DECIMAL`, not `FLOAT`/`DOUBLE`?
4. Do both sides use the strict greater-than operator?
5. Is null mapped to zero or skipped by an adapter?
6. Does Java use `BigDecimal.compareTo()`?
7. Do SQL and Java share the same tie-break ordering?
8. Did a join duplicate rows, or did the Java collection drop elements?
9. Did a transaction or cache cause the two sides to read different snapshots?
10. Was the aggregation computed over the exact same set of qualifying orders?

Record the minimal failing input and place expected vs. actual side by side. Never alter the expected output to make tests pass without first confirming whether the contract or source data was wrong.

## 15. Extension Exercises

Once both executors match, try the following changes:

**A. Change the predicate**

Change `total > 500000.00` to `total >= 500000.00`. Predict which order gets added before running. Update the oracle, then re-run both SQL and Java.

**B. Add a time condition**

Include only orders created within a time range. Use `Instant`/timestamp with an explicit timezone; define a half-open interval `[start, end)` so both backends handle boundaries consistently.

**C. Add discount**

Filter by `netTotal = total - discount`. Define null policy, scale, and rounding before writing code. Do not let SQL and Java silently apply different default rounding modes.

**D. Run in parallel**

Try Java parallel stream. Predicates and accumulators must be pure and thread-safe; the output must still satisfy the contract. If ordering is part of the contract, perform the final sort using the same comparator.

**E. Test multiple database backends**

Run the same SQL on different production dialects. Verify `DECIMAL`, `NULL`, collation, and `ORDER BY` behavior with integration tests; do not infer equivalence from the SQL string alone.

## 16. Completion Criteria

The hands-on exercise is complete when:

- SQL returns the exact four orders in the exact order.
- Java Stream returns the exact four orders in the exact order.
- Both exclude O-102, O-103, O-106, O-107, and O-108.
- Aggregation for C-01 is 2 orders, totaling 1,250,000.01 VND.
- Aggregation for C-02 is 2 orders, totaling 1,950,000.00 VND.
- No empty groups appear for C-03 or C-04.
- Money is calculated with `DECIMAL`/`BigDecimal`.
- Boundary, null, and tie-break tests all pass.
- Results are reconciled against the same dataset snapshot.

Upon completion, you will have verified a declarative specification across two different executors and a reference oracle. The key lesson is not just writing SQL and Stream to yield the same list, but defining semantics upfront for thresholds, nulls, decimals, duplicates, ordering, and snapshots. Those rules form the contract that lets you swap executors without silently altering business outcomes.
