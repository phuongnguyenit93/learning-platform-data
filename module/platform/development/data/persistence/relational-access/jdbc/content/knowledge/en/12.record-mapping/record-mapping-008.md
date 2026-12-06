# Reading Aggregated Data That Does Not Match the Source Table Model

## 1. When a query result is no longer a single table record

In Java applications using **JDBC**, mapping a `ResultSet` row does not have to produce an object shaped like a row of a database table. Reporting screens, dashboards, and analytics commonly need **aggregated data**: order counts, total revenue, averages, counts by status, or results combined across multiple tables.

Suppose the `orders` table has columns `order_id`, `customer_id`, `status`, and `total_amount`. A query might produce:

| customer_id | paid_order_count | total_paid_amount | average_paid_amount |
| ---: | ---: | ---: | ---: |
| 101 | 2 | 200.75 | 100.375 |
| 102 | 1 | 50.00 | 50.00 |

There is no `paid_order_count` or `average_paid_amount` column in the `orders` table. Each result row represents **a group of orders for one customer**, not a single specific order. Therefore, forcing this result into an `Order` class causes confusion about what the data means.

In JDBC, the right approach is to map the result into a **read-only object tailored to the query**, commonly called a *projection*, *DTO*, or *read model*:

```mermaid
flowchart LR
    A["orders table: many rows"] --> B["SQL WHERE / GROUP BY / aggregate"]
    B --> C["ResultSet: one row per group"]
    C --> D["CustomerRevenueSummary: result object"]
```

This mapping is independent of order write operations. Classes used to create or update a single order can keep their own model; classes used for reading reports hold only the fields the report requires.

## 2. Building sample data

To make the difference between source tables and aggregated results clear, consider two simple relational tables:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(16) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT ck_orders_non_negative
        CHECK (total_amount >= 0)
);

INSERT INTO customers (customer_id, customer_name)
VALUES
    (101, 'An'),
    (102, 'Binh'),
    (103, 'Chi');

INSERT INTO orders (order_id, customer_id, status, total_amount)
VALUES
    (1, 101, 'PAID', 120.50),
    (2, 101, 'PAID', 80.25),
    (3, 101, 'CANCELLED', 40.00),
    (4, 102, 'PAID', 50.00);
```

The example uses standard SQL with `DECIMAL` to represent money in exact decimal values. Constraint syntax details and numeric formatting may require adjustments depending on the DBMS.

From the data above:

- Customer **101** has two `PAID` orders totaling `200.75`; the `CANCELLED` order is excluded from paid revenue.
- Customer **102** has one `PAID` order worth `50.00`.
- Customer **103** has no orders yet; this is an important case when statistics must include all customers.

## 3. Producing one summary row per group with SQL

The following query returns the count, total, and average of paid orders, grouped by customer:

```sql
SELECT
    o.customer_id AS customer_id,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS total_paid_amount,
    AVG(o.total_amount) AS average_paid_amount
FROM orders o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
ORDER BY total_paid_amount DESC, o.customer_id ASC;
```

With the sample data, the result matches the two rows in section 1. Depending on the DBMS and display tool, `AVG` may be formatted with a different number of decimal places; customer 101's average is `200.75 / 2 = 100.375`.

Each clause in the query serves a distinct role:

| Clause / Expression | Role |
| --- | --- |
| `WHERE o.status = 'PAID'` | Filters source rows before aggregation |
| `GROUP BY o.customer_id` | Collapses multiple orders into one group per customer |
| `COUNT(*)` | Counts rows in each group |
| `SUM(o.total_amount)` | Sums monetary values in each group |
| `AVG(o.total_amount)` | Averages non-`NULL` values in each group |
| `AS paid_order_count` | Names the result column for clear mapping |
| `ORDER BY ...` | Establishes deterministic output order |

**Consequence of `GROUP BY`:** a customer can have many rows in `orders`, yet only one row in `ResultSet`. Columns not inside an aggregate function typically must belong to the grouping key or be functionally dependent on it in a way the DBMS recognizes; you cannot arbitrarily select `order_id` in the query above because a group can contain multiple `order_id`s.

### Filtering groups with `HAVING`

`WHERE` filters **rows before grouping**, whereas `HAVING` filters **groups after aggregation**. For example, returning only customers with at least two paid orders:

```sql
SELECT
    o.customer_id AS customer_id,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS total_paid_amount
FROM orders o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
HAVING COUNT(*) >= 2;
```

The sample result contains only customer **101**. When the threshold comes from application input, pass it as a `PreparedStatement` `?` parameter instead of concatenating into SQL strings.

## 4. Designing a Java record tailored to the aggregated result

With Java 16 or newer, you can use a `record` to describe summary results without writing getters, constructors, or equality methods manually:

```java
import java.math.BigDecimal;

public record CustomerRevenueSummary(
        long customerId,
        long paidOrderCount,
        BigDecimal totalPaidAmount,
        BigDecimal averagePaidAmount
) {}
```

Data types are chosen based on **the query's result columns**, not the full structure of the source table:

| SQL result column | Record field | Reason |
| --- | --- | --- |
| `customer_id` | `long customerId` | Customer identifier, assuming non-`NULL` foreign key |
| `COUNT(*)` | `long paidOrderCount` | Counts can exceed the `int` range |
| `SUM(DECIMAL)` | `BigDecimal totalPaidAmount` | Preserves decimal precision of money |
| `AVG(DECIMAL)` | `BigDecimal averagePaidAmount` | Average can have more decimal digits than original amounts |

`CustomerRevenueSummary` **does not contain** `orderId`, `status`, or columns belonging solely to an individual order, because those have no single meaning per group. It is a read-only model shaped for the statistics view; do not implement `save(summary)` as though it were a row of the `orders` table.

`BigDecimal` suits monetary amounts and many decimal aggregations. Avoid `double` for money when exact decimal arithmetic is needed. Rounding `averagePaidAmount`, if required, must follow explicit business rules—such as rounding mode and decimal places—rather than silently rounding inside the mapping layer.

## 5. Mapping `ResultSet` to a record using JDBC

The following repository class uses `DataSource` to acquire a connection, `PreparedStatement` to bind status and threshold parameters, and reads each result row into a `CustomerRevenueSummary`. The example targets Java 17+ for `record` and SQL text blocks.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class CustomerRevenueRepository {
    private final DataSource dataSource;

    public CustomerRevenueRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<CustomerRevenueSummary> findPaidRevenue(
            int minimumPaidOrders) throws SQLException {
        if (minimumPaidOrders < 1) {
            throw new IllegalArgumentException(
                    "minimumPaidOrders must be greater than or equal to 1");
        }

        String sql = """
                SELECT
                    o.customer_id AS customer_id,
                    COUNT(*) AS paid_order_count,
                    SUM(o.total_amount) AS total_paid_amount,
                    AVG(o.total_amount) AS average_paid_amount
                FROM orders o
                WHERE o.status = ?
                GROUP BY o.customer_id
                HAVING COUNT(*) >= ?
                ORDER BY total_paid_amount DESC, o.customer_id ASC
                """;

        List<CustomerRevenueSummary> summaries = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, "PAID");
            statement.setLong(2, minimumPaidOrders);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    long customerId = rs.getLong("customer_id");
                    long paidOrderCount = rs.getLong("paid_order_count");
                    BigDecimal totalPaidAmount =
                            rs.getBigDecimal("total_paid_amount");
                    BigDecimal averagePaidAmount =
                            rs.getBigDecimal("average_paid_amount");

                    summaries.add(new CustomerRevenueSummary(
                            customerId,
                            paidOrderCount,
                            totalPaidAmount,
                            averagePaidAmount));
                }
            }
        }
        return summaries;
    }
}
```

Usage example once a matching `dataSource` is configured:

```java
CustomerRevenueRepository repository =
        new CustomerRevenueRepository(dataSource);

List<CustomerRevenueSummary> rows = repository.findPaidRevenue(1);

for (CustomerRevenueSummary row : rows) {
    System.out.printf(
            "customer=%d, orders=%d, total=%s, average=%s%n",
            row.customerId(),
            row.paidOrderCount(),
            row.totalPaidAmount(),
            row.averagePaidAmount());
}
```

Principles to maintain when reading results:

1. **Use stable column aliases.** `rs.getLong("paid_order_count")` reads the result name defined by `AS`. That name need not match any existing table column. Reading by column label keeps code far clearer than positional indices `1`, `2`, `3` when queries contain many expressions.
2. **Use the right read types.** `COUNT(*)` should be read with `getLong`; `SUM/AVG` over `DECIMAL` should generally be read with `getBigDecimal`. Exact expression types also depend on DBMS and driver.
3. **Never assume results always contain rows.** For `GROUP BY` queries, when no group meets the criteria, `ResultSet` is empty and the method above returns an empty list.
4. **Close all resources.** `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` on completion or when `SQLException` occurs. With a connection pool, closing `Connection` returns it to the pool.
5. **Keep SQL parameterized.** `setString` and `setLong` handle the status filter and `HAVING` threshold; never concatenate input data into SQL.

In this example, `orders.customer_id` and `orders.total_amount` are both `NOT NULL`. Therefore, every group that exists has non-`NULL` `SUM` and `AVG`. If an actual schema allows `NULL`, handle missing values using reference types such as `Long`/`BigDecimal`, appropriate `getObject(...)` calls, or `rs.wasNull()` checks after primitive getters.

## 6. Distinguishing `COUNT`, `SUM`, and empty result sets

In SQL, aggregate functions follow different `NULL` rules:

| Expression | Meaning | When no rows match |
| --- | --- | --- |
| `COUNT(*)` | Counts all rows | `0` |
| `COUNT(total_amount)` | Counts rows where `total_amount` is non-`NULL` | `0` |
| `COUNT(DISTINCT customer_id)` | Counts distinct non-`NULL` customer values | `0` |
| `SUM(total_amount)` | Sums non-`NULL` values | `NULL` |
| `AVG(total_amount)` | Averages non-`NULL` values | `NULL` |
| `MIN/MAX(total_amount)` | Minimum/maximum among present values | `NULL` |

This must be understood alongside **query shape**:

```sql
-- Without GROUP BY: still returns one row,
-- even when the filter matches zero orders.
SELECT
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM orders
WHERE status = 'UNKNOWN';
-- order_count = 0, total_amount = NULL
```

Conversely, the same filter with `GROUP BY customer_id` returns **zero rows** when there are no groups. The two cases must be mapped differently:

- **One overall summary row:** can use a `record` containing a count and a nullable `BigDecimal`, or default `SUM` to 0 via `COALESCE` if the domain desires that.
- **Multiple rows per group:** return `List<CustomerRevenueSummary>`; an empty list when no group matches.

Do not mechanically convert every `NULL` to 0. For instance, zero revenue makes sense for a customer with no orders, whereas the **average** of an empty set should usually be represented as "no data" rather than `0`.

## 7. Including groups with no data: `LEFT JOIN`

The query in section 3 starts from `orders`, so customer **103** does not appear. If a report requires all customers—including those who have not purchased yet—start from `customers` and `LEFT JOIN` orders:

```sql
SELECT
    c.customer_id AS customer_id,
    c.customer_name AS customer_name,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_paid_amount
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id ASC;
```

Expected result:

| customer_id | customer_name | paid_order_count | total_paid_amount |
| ---: | --- | ---: | ---: |
| 101 | An | 2 | 200.75 |
| 102 | Binh | 1 | 50.00 |
| 103 | Chi | 0 | 0 |

Three important details:

1. **`COUNT(o.order_id)` instead of `COUNT(*)`:** `LEFT JOIN` produces a padded row containing `NULL`s when no matching order exists. `COUNT(*)` would count that padded row as 1; `COUNT(o.order_id)` counts only real orders because `order_id` is non-`NULL` on matched rows.
2. **`COALESCE(SUM(...), 0)`:** converts a `NULL` sum for a zero-order group to 0 if report rules call for showing zero revenue.
3. **Status condition inside `ON`:** placing `o.status = 'PAID'` in `WHERE` in this query would discard rows without orders, making customer 103 vanish from the report.

When result columns also include `customer_name`, define a new result type, such as:

```java
import java.math.BigDecimal;

public record CustomerPaidOverview(
        long customerId,
        String customerName,
        long paidOrderCount,
        BigDecimal totalPaidAmount
) {}
```

Mapping from `ResultSet` changes accordingly:

```java
CustomerPaidOverview overview = new CustomerPaidOverview(
        rs.getLong("customer_id"),
        rs.getString("customer_name"),
        rs.getLong("paid_order_count"),
        rs.getBigDecimal("total_paid_amount"));
```

The snippet above illustrates the mapping **inside the `ResultSet` loop** for the `LEFT JOIN` query; it is not a standalone complete program.

## 8. Be careful when aggregating across multiple relationships

A serious source of reporting bugs is **row duplication after JOIN**. Suppose an `order_items` table is added later, where each order can have multiple line items. The following query risks doubling or multiplying revenue:

```sql
-- INCORRECT if total revenue is taken from orders.total_amount
-- and an order has multiple order_items.
SELECT
    o.customer_id,
    COUNT(*) AS row_count,
    SUM(o.total_amount) AS wrong_revenue
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.customer_id;
```

If an order worth `120.50` has three product lines, `SUM(o.total_amount)` in this query can add `120.50` **three times**. `COUNT(DISTINCT o.order_id)` can fix the order count, yet it **does not** automatically fix an inflated `SUM`.

One solution is to pre-aggregate the child table to **one row per order** before joining back to `orders`:

```sql
WITH item_counts AS (
    SELECT
        order_id,
        COUNT(*) AS line_count
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.customer_id AS customer_id,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS total_paid_amount,
    SUM(COALESCE(ic.line_count, 0)) AS total_item_lines
FROM orders o
LEFT JOIN item_counts ic ON ic.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.customer_id;
```

Here, `item_counts` has at most one row per `order_id`. Thus, the `LEFT JOIN` does not multiply `orders` rows; `COUNT(*)` and `SUM(o.total_amount)` remain computed per order. This extended example assumes the system has an `order_items(order_id, ...)` table.

If revenue must be calculated from line-item details instead of an order-level stored total, define the authoritative data source, discount/tax/refund policies, and aggregate line amounts at the proper granularity before summing. A query producing business-wrong totals can still be read and mapped by JDBC without raising any error.

## 9. Aliases, result types, and metadata of computed columns

In complex queries, a `ResultSet` may contain:

- **Source columns:** e.g., `o.customer_id`.
- **Aggregated columns:** `SUM(o.total_amount)`, `COUNT(*)`.
- **Expressions:** `COALESCE(..., 0)`, `CASE WHEN ... END`.
- **Joined columns from another table:** e.g., `c.customer_name`.

Do not assume a Java class must mirror the column names and column count of a single table. The mapping contract is **the `SELECT` result's column list**, including labels, types, and data semantics.

When you need to inspect this contract, examine `ResultSetMetaData`:

```java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public final class ResultSetColumnInspector {
    private ResultSetColumnInspector() {}

    public static void describeColumns(ResultSet rs) throws SQLException {
        ResultSetMetaData metadata = rs.getMetaData();

        for (int column = 1; column <= metadata.getColumnCount(); column++) {
            System.out.printf(
                    "%s: SQL type=%s, Java class=%s%n",
                    metadata.getColumnLabel(column),
                    metadata.getColumnTypeName(column),
                    metadata.getColumnClassName(column));
        }
    }
}
```

This code is called while `ResultSet` is open—for instance, right after `executeQuery()`. `getColumnLabel` returns the label defined with `AS` when the driver supports the standard; `getColumnName` does not always match the label for expressions. Driver type information is useful for diagnostics, yet exact names and types can vary across DBMSs or expressions, especially for `COUNT`, `SUM`, and `AVG`.

Therefore, for important reports, define **explicit aliases** and specify expected Java types right at the mapping boundary instead of relying on `SELECT *` or calling `getObject` with arbitrary casts.

## 10. Testing results and considering performance

### Functional testing

With the data from section 2, these scenarios help catch mapping and SQL bugs:

| Scenario | Expectation |
| --- | --- |
| `findPaidRevenue(1)` | Two objects: customer 101 has 2 orders totaling 200.75; customer 102 has 1 order totaling 50.00 |
| `findPaidRevenue(2)` | Only customer 101 remains |
| `findPaidRevenue(3)` | Empty list |
| Overall summary query with no matching orders | `COUNT(*) = 0`, `SUM(...) = NULL` |
| `LEFT JOIN` query across all customers | Customer 103 appears with order count 0, total 0 |
| An order with multiple `order_items` | Revenue is not summed multiple times due to JOIN |
| Monetary amounts with fractional digits | `BigDecimal` preserves exact values; never goes through `double` |

When comparing `BigDecimal`, distinguish `equals` from `compareTo`: `new BigDecimal("50.0").equals(new BigDecimal("50.00"))` is `false` due to differing scale, whereas `compareTo(...) == 0` tests numerical equality. Which comparison is appropriate depends on formatting and business requirements.

### Performance and consistency

1. **Let the DBMS aggregate before sending over JDBC.** For a report needing only a few dozen groups, letting the DB aggregate is usually far more efficient than pulling all `orders` rows into Java to sum manually. Actual speed still depends on filters, indexes, group counts, and execution plans.
2. **Put row filters in `WHERE` when appropriate, group filters in `HAVING`.** Filtering early reduces the rows entering aggregation, while preserving business intent and `LEFT JOIN` semantics.
3. **Design indexes around real queries.** For example, a report filtering by `status` and grouping by `customer_id` may benefit from an appropriate index; use `EXPLAIN`/execution plans from the DBMS to decide rather than guessing.
4. **Paginate after grouping with deterministic sorting.** Paginating source data before `GROUP BY` corrupts totals; `LIMIT/OFFSET`, `FETCH FIRST`, or equivalent syntax depends on the DBMS. Always include a tie-breaker in `ORDER BY`, such as `customer_id`.
5. **Watch transactions when reports run multiple queries.** If total group count, the group list, and charts are read in separate statements, data can change between reads. You may need a read-only transaction with an appropriate DBMS isolation level to guarantee a consistent snapshot.
6. **Watch numeric limits and result sizes.** Aggregating over huge row counts can overflow a numeric type or produce a massive result set. Choose SQL/Java types with sufficient capacity and consider batching or streaming if statistics span many groups.

## 11. Distinguishing `GROUP BY` from window functions

`GROUP BY` collapses source rows into **one row per group**. By contrast, a window function such as `SUM(...) OVER (PARTITION BY ...)` computes group metrics while **preserving every source row**:

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.total_amount,
    SUM(o.total_amount) OVER (
        PARTITION BY o.customer_id
    ) AS customer_total
FROM orders o
WHERE o.status = 'PAID'
ORDER BY o.customer_id, o.order_id;
```

This query returns **one row per order**, accompanied by the customer's total paid amount; it fits an order-list screen displaying an extra summary metric. In that case, define a distinct projection—such as `OrderWithCustomerTotal`—because the result shape differs from `CustomerRevenueSummary`.

**Takeaway:** In JDBC, the unit to map is **each row of the `ResultSet` produced by the query**, not by default a row of a source table. Determine the right aggregation granularity, choose appropriate aliases and return types, build dedicated DTOs/records for read use cases, handle `NULL`s and JOINs carefully, and use `PreparedStatement` and `ResultSet` to receive results accurately, safely, and testably.
