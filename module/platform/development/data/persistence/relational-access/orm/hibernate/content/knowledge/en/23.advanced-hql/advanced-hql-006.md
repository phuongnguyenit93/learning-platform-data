# Window Functions, Ranking, and Windowed Aggregation in HQL

## 1. Problem Statement: Computing Over Row Groups While Keeping Each Row

An order-management system needs to answer questions like:

- Where does each order rank by total amount among orders from the same customer?
- Should two orders with the same total amount share the same rank or not?
- How does a customer's cumulative total change after each order?
- What is the moving average of each customer's three most recent orders?
- How much does the current order differ from the previous order?
- How can we fetch the **two largest orders per customer** without running a separate query for every customer?

Traditional aggregation with `GROUP BY` collapses multiple rows into one row per group:

~~~hql
select o.customer.id, sum(o.totalAmount)
from PurchaseOrder o
where o.status = :paid
group by o.customer.id
~~~

The result shows each customer's total, yet **individual orders are gone**. When you need both the order ID and the customer's total in the same result set, you can use a **window function**:

~~~hql
select
    o.id,
    o.customer.id,
    o.totalAmount,
    sum(o.totalAmount) over (
        partition by o.customer.id
    )
from PurchaseOrder o
where o.status = :paid
~~~

Here, every `PurchaseOrder` remains as an output row. The `SUM OVER` expression computes the sum over the group of orders belonging to the same customer and attaches that value to each row.

**Core idea:** `GROUP BY` changes the granularity of the result; a window function computes over a related set of rows while normally preserving the granularity of the input rows.

This lesson belongs to the **Advanced HQL** chapter of the Hibernate ORM module. Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, and PostgreSQL. Window functions are a major extension of modern HQL; do not assume every JPQL provider or every Hibernate version supports all of this syntax. Verify against your project's actual Hibernate version and dialect.

### Learning Objectives

After this lesson, you will be able to:

1. Understand the semantics of `OVER`, `PARTITION BY`, `ORDER BY`, and window frames.
2. Distinguish `ROW_NUMBER`, `RANK`, and `DENSE_RANK` when values tie.
3. Use `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX` as windowed aggregates.
4. Compute running totals, moving averages, and each row's share of a group total.
5. Use `LAG`, `LEAD`, `FIRST_VALUE`, and `LAST_VALUE` to compare adjacent rows.
6. Fetch top-N per group with a nested query instead of loading everything into Java.
7. Understand logical evaluation order across `WHERE`, `GROUP BY`, `HAVING`, and window expressions.
8. Avoid row multiplication from collection joins, handle nulls, tie-breakers, and window frames.
9. Integrate HQL window functions with `EntityManager`, DTO/Tuple projections, and Spring Data.
10. Evaluate performance using generated SQL, `EXPLAIN ANALYZE`, and boundary-case tests.

## 2. Running Data Model

We use two entities, `Customer` and `PurchaseOrder`:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
}
~~~

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public Instant getCreatedAt() { return createdAt; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}

enum OrderStatus {
    DRAFT, PAID, CANCELLED
}
~~~

In a real Java project, each public top-level class lives in its own file. The examples assume corresponding database columns and completed migrations.

Sample data of paid orders:

| order_id | customer_id | created_at | total_amount |
|---:|---:|---|---:|
| 201 | 1 | 2026-11-10 | 100.00 |
| 202 | 1 | 2026-11-11 | 100.00 |
| 203 | 1 | 2026-11-12 | 60.00 |
| 301 | 2 | 2026-11-10 | 90.00 |
| 302 | 2 | 2026-11-12 | 40.00 |

In this section all orders are `PAID` so calculations are easy to verify. Real applications must explicitly decide whether to include `DRAFT`, `CANCELLED`, `REFUNDED`, or refund transactions. Never sum amounts across multiple currencies without explicit conversion rules and exchange-rate timestamps.

### 2.1. HQL Still Uses Entity and Attribute Names

Example:

~~~hql
select o.id, o.customer.id, o.totalAmount
from PurchaseOrder o
~~~

HQL uses `PurchaseOrder`, `customer`, `id`, and `totalAmount`, **not directly** table `purchase_orders` or column `total_amount`. Hibernate uses mapping metadata to emit SQL referencing physical tables and columns.

### 2.2. A Window Partition Is Not a Physical Database Partition

The word `PARTITION` in `OVER` simply means dividing the result set into **logical groups for calculation**. It does not create tables, alter PostgreSQL physical table partitioning, or relate directly to on-disk storage partitioning.

## 3. Syntax of `OVER`, `PARTITION BY`, and `ORDER BY`

General shape:

~~~hql
window_function(arguments) over (
    partition by <grouping-expression>
    order by <ordering-expression>
    <window-frame>
)
~~~

Depending on the function, `PARTITION BY`, `ORDER BY`, and frame clauses may be optional or behave differently. Not all functions use window frames the same way as `SUM` or `FIRST_VALUE`.

Example:

~~~hql
select
    o.id,
    o.customer.id,
    o.totalAmount,
    row_number() over (
        partition by o.customer.id
        order by o.createdAt asc, o.id asc
    )
from PurchaseOrder o
where o.status = :paid
~~~

Breakdown:

- **`row_number()`** assigns sequence numbers 1, 2, 3… within each partition.
- **`over (...)`** defines the row set visible to the function.
- **`partition by o.customer.id`** splits orders by customer.
- **`order by o.createdAt, o.id`** sets the ordering of orders within each customer.
- **`where o.status = :paid`** filters input rows before window evaluation.

### 3.1. What If `PARTITION BY` Is Omitted?

~~~hql
select
    o.id,
    row_number() over (order by o.createdAt, o.id)
from PurchaseOrder o
~~~

The entire filtered result set is treated as a single partition. Sequence numbers do not reset per customer.

### 3.2. What If `ORDER BY` Is Omitted?

~~~hql
select o.id,
       count(o.id) over (partition by o.customer.id)
from PurchaseOrder o
~~~

`COUNT` over an entire partition needs no order. Conversely, `ROW_NUMBER` without a deterministic order assigns unstable numbers. For ranking and sequence-dependent calculations, **specify an explicit `ORDER BY` with a tie-breaker**.

### 3.3. `ORDER BY` Inside `OVER` Differs from Query `ORDER BY`

~~~hql
select
    o.id,
    o.customer.id,
    row_number() over (
        partition by o.customer.id
        order by o.createdAt, o.id
    )
from PurchaseOrder o
where o.status = :paid
order by o.customer.id desc, o.createdAt desc
~~~

`ORDER BY` inside `OVER` controls numbering **within each customer**. `ORDER BY` at the end of the HQL query controls the **display order of returned rows**. The two orders need not match. Never assume `ROW_NUMBER` follows the final query display order if `ORDER BY` inside `OVER` is missing.

## 4. `ROW_NUMBER`: Unique Sequence Number per Row in a Group

~~~hql
select
    o.customer.id,
    o.id,
    o.totalAmount,
    row_number() over (
        partition by o.customer.id
        order by o.totalAmount desc, o.id asc
    )
from PurchaseOrder o
where o.status = :paid
order by o.customer.id, o.totalAmount desc, o.id
~~~

Illustrative output:

| customer_id | order_id | amount | row_number |
|---:|---:|---:|---:|
| 1 | 201 | 100.00 | 1 |
| 1 | 202 | 100.00 | 2 |
| 1 | 203 | 60.00 | 3 |
| 2 | 301 | 90.00 | 1 |
| 2 | 302 | 40.00 | 2 |

`ROW_NUMBER` distinguishes **every row**, even when `totalAmount` values tie. Adding `o.id` to `ORDER BY` gives the two 100.00 orders a deterministic order. Omitting `o.id` allows two equal-amount orders to swap places between runs.

`ROW_NUMBER` fits when you want to:

- Pick the latest record in each group.
- Number events within an account.
- Take exactly N rows under an ordering rule.
- Deduplicate records by a business key once you define which row wins.

**Note:** `ROW_NUMBER` is computed at query time; it is not a persistent entity ID, does not replace `@Id`, and shifts as rows are added or modified.

## 5. `RANK` and `DENSE_RANK`: Handling Ties

Not every report wants two transactions with the same amount to receive different ranks.

~~~hql
select
    o.customer.id,
    o.id,
    o.totalAmount,
    rank() over (
        partition by o.customer.id
        order by o.totalAmount desc
    ),
    dense_rank() over (
        partition by o.customer.id
        order by o.totalAmount desc
    )
from PurchaseOrder o
where o.status = :paid
order by o.customer.id, o.totalAmount desc, o.id
~~~

For customer 1:

| order_id | amount | rank | dense_rank |
|---:|---:|---:|---:|
| 201 | 100.00 | 1 | 1 |
| 202 | 100.00 | 1 | 1 |
| 203 | 60.00 | 3 | 2 |

Differences:

- **`ROW_NUMBER`:** 1, 2, 3 — no ties.
- **`RANK`:** 1, 1, 3 — ties share rank and skip rank 2.
- **`DENSE_RANK`:** 1, 1, 2 — ties share rank without gaps in the ranking sequence.

Orders 201 and 202 are peers (sharing the same `ORDER BY` value in the `RANK` window) because both have `totalAmount = 100.00`.

### 5.1. A Critical Logic Bug: Including ID in `RANK`'s `ORDER BY`

If you write:

~~~hql
rank() over (
    partition by o.customer.id
    order by o.totalAmount desc, o.id
)
~~~

since `o.id` is unique, two orders with equal amounts are **no longer peers** for that ranking. The output becomes 1, 2, 3 instead of 1, 1, 3.

Choose semantics first:

- Want **ties by amount**: sort only by `o.totalAmount` inside `RANK`/`DENSE_RANK`.
- Want **exactly N rows**: use `ROW_NUMBER` with `o.id` tie-breaker.
- Want **ties by amount plus stable row ordering**: keep the window `ORDER BY` on amount alone, and add `o.id` to the outer query `ORDER BY`.

### 5.2. Top N by Rank Can Exceed N Rows

For amounts 100, 100, 60:

- `ROW_NUMBER <= 2`: exactly two rows.
- `RANK <= 2`: two 100 rows; rank 3 is excluded.
- `DENSE_RANK <= 2`: **three rows**, because it takes the top two distinct value tiers, including 60.

Thus, "top 2" must specify **two rows**, **top two rank positions**, or **top two distinct values**.

### 5.3. Other Ranking/Distribution Functions

Many databases and modern Hibernate HQL also support analytic functions such as `NTILE`, `PERCENT_RANK`, and `CUME_DIST`. For example, `NTILE(4)` splits partition rows into four roughly equal ordered buckets; `PERCENT_RANK`/`CUME_DIST` express relative position in a distribution.

These are useful for percentile bands or report bucketing. Distinguish statistical distribution metrics from business ranking rules, and verify return types and syntax on your Hibernate version and dialect.

## 6. Windowed Aggregates: `SUM`, `COUNT`, `AVG`, `MIN`, and `MAX`

`GROUP BY` collapses rows:

~~~hql
select o.customer.id, sum(o.totalAmount)
from PurchaseOrder o
where o.status = :paid
group by o.customer.id
~~~

Whereas a windowed aggregate keeps the individual orders:

~~~hql
select
    o.id,
    o.customer.id,
    o.totalAmount,
    sum(o.totalAmount) over (
        partition by o.customer.id
    ),
    count(o.id) over (
        partition by o.customer.id
    ),
    avg(o.totalAmount) over (
        partition by o.customer.id
    )
from PurchaseOrder o
where o.status = :paid
order by o.customer.id, o.id
~~~

For customer 1 with three orders (100, 100, 60):

| order_id | amount | total_by_customer | order_count | avg_amount |
|---:|---:|---:|---:|---:|
| 201 | 100.00 | 260.00 | 3 | 86.67… |
| 202 | 100.00 | 260.00 | 3 | 86.67… |
| 203 | 60.00 | 260.00 | 3 | 86.67… |

Every row receives the metrics of its partition. `COUNT(o.id)` counts rows with non-null IDs; since entity IDs are non-null, it matches the number of orders surviving `WHERE` and `JOIN`.

### 6.1. `MIN`/`MAX` Over a Partition

~~~hql
select
    o.id,
    o.totalAmount,
    min(o.totalAmount) over (partition by o.customer.id),
    max(o.totalAmount) over (partition by o.customer.id)
from PurchaseOrder o
where o.status = :paid
~~~

Useful when displaying each order alongside the customer's smallest and largest order amounts.

### 6.2. An Order's Share of the Customer's Total

~~~hql
select
    o.id,
    o.totalAmount,
    o.totalAmount / nullif(
        sum(o.totalAmount) over (
            partition by o.customer.id
        ), 0
    )
from PurchaseOrder o
where o.status = :paid
~~~

This computes `amount / customer total`. `NULLIF` prevents division by zero. Division return types and precision must be confirmed for your numeric mapping and dialect. If a percentage is needed for display, multiply by 100 and round in the DTO or query per business rules.

### 6.3. Nulls in Aggregates

Most aggregates like `SUM`/`AVG` ignore `NULL` values; `COUNT(expression)` counts only non-null values. If all values in a partition are `NULL`, `SUM`/`AVG` return `NULL`, while `COUNT(expression)` returns `0`. With the non-null `totalAmount` schema in our example this does not happen, yet reports on optional fields must apply `COALESCE` intentionally.

## 7. Window Frames: Not Every Row in the Partition Is Included

`PARTITION BY` defines groups, `ORDER BY` defines order, and the **window frame** defines the specific subset of rows relative to the current row used by frame-aware functions.

Form:

~~~hql
over (
    partition by o.customer.id
    order by o.createdAt, o.id
    rows between unbounded preceding and current row
)
~~~

Common keywords:

| Element | Meaning |
|---|---|
| `ROWS` | Frame measured by physical row offset from the current row |
| `RANGE` | Frame measured by value/order and peer groups per SQL rules |
| `GROUPS` | Frame measured by peer groups in the ordering |
| `UNBOUNDED PRECEDING` | From the start of the partition |
| `n PRECEDING` | `n` rows/groups/value units prior, depending on frame unit |
| `CURRENT ROW` | At the current row/peer group, depending on frame unit |
| `n FOLLOWING` | Following the current row |
| `UNBOUNDED FOLLOWING` | Through the end of the partition |

Not all databases/dialects support all frame units or offset types equally. The example uses `ROWS` because it is clear and matches row-by-row calculations.

### 7.1. Surprising Default Frame Rules

When a window specifies `ORDER BY` without an explicit frame, many databases apply a default frame equivalent to:

~~~sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

`CURRENT ROW` in `RANGE` normally includes all peers sharing the same `ORDER BY` value. Thus, if two orders share the same `createdAt` or `totalAmount`, a running `SUM` can **jump across multiple rows at once**. To accumulate strictly row by row in a stable order, declare **`ROWS`** explicitly and add an ID tie-breaker.

### 7.2. How Do `ROWS` and `RANGE` Differ?

Suppose a customer's orders share a date:

| id | created_at | amount |
|---:|---|---:|
| 201 | 2026-11-10 | 100 |
| 202 | 2026-11-10 | 50 |
| 203 | 2026-11-11 | 80 |

If `ORDER BY` uses only `createdAt`:

- `ROWS UNBOUNDED PRECEDING AND CURRENT ROW` may accumulate 100, 150, 230 depending on execution order among peers; without a tie-breaker, the order of the two Nov 10 rows is unstable.
- `RANGE UNBOUNDED PRECEDING AND CURRENT ROW` gives **150 on both Nov 10 rows**, because both rows are peers under `createdAt`.

For a reproducible per-order running total, use `ORDER BY createdAt, id` with `ROWS`. To compute per **day** as a business unit, `GROUP BY` day first and then apply a window over daily totals.

## 8. Running Totals: Cumulative Amount Over Time

~~~hql
select
    o.customer.id,
    o.id,
    o.createdAt,
    o.totalAmount,
    sum(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt asc, o.id asc
        rows between unbounded preceding and current row
    )
from PurchaseOrder o
where o.status = :paid
order by o.customer.id, o.createdAt, o.id
~~~

For customer 1:

| order_id | amount | running_total |
|---:|---:|---:|
| 201 | 100.00 | 100.00 |
| 202 | 100.00 | 200.00 |
| 203 | 60.00 | 260.00 |

For customer 2, the total resets:

| order_id | amount | running_total |
|---:|---:|---:|
| 301 | 90.00 | 90.00 |
| 302 | 40.00 | 130.00 |

### 8.1. Omitting `PARTITION BY` for a System-Wide Running Total

~~~hql
sum(o.totalAmount) over (
    order by o.createdAt, o.id
    rows between unbounded preceding and current row
)
~~~

This creates a cumulative series across the **entire matching row set**, never resetting per customer.

### 8.2. Monthly Totals Differ from Per-Order Totals

If a dashboard needs monthly totals followed by a cumulative sum across months, you must first **aggregate data to the monthly grain**. You cannot label a per-order running total as a "monthly total" simply because `createdAt` is formatted by month.

Strategy:

1. Group orders by customer + month to compute `monthlyAmount`.
2. Run `SUM(monthlyAmount) OVER (PARTITION BY customer ORDER BY month)` on the grouped result.

This can be expressed via a CTE/derived query on supporting HQL versions, or native SQL to clarify PostgreSQL's `date_trunc` expression and month data types.

## 9. Moving Averages: Average of the Last N Rows

To compute the average of the three most recent orders **including the current order**:

~~~hql
select
    o.id,
    o.customer.id,
    o.totalAmount,
    avg(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
        rows between 2 preceding and current row
    )
from PurchaseOrder o
where o.status = :paid
~~~

For a customer with sequential order amounts 100, 50, 80, 70:

| Order # | Amount | Frame average |
|---:|---:|---:|
| 1 | 100 | 100.00 |
| 2 | 50 | 75.00 |
| 3 | 80 | 76.67… |
| 4 | 70 | 66.67… |

At the 4th order, the frame holds the last three orders (50, 80, 70), yielding an average of 66.67…

**`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`** means the last three ordered rows, **not the last three days**. If a customer places ten orders on one day, the frame still covers three orders, not all orders across three days.

### 9.1. Need a True Time-Based Sliding Window?

If the requirement is "total amount in the seven days preceding the order," that is a **time-interval** frame, not a row count. Consider a `RANGE` frame with an interval on supporting databases, or an alternative query/aggregate, depending on Hibernate version and dialect. Never replace "seven days" with `ROWS 6 PRECEDING` when daily order counts vary.

### 9.2. Moving Average After Filtering

If `WHERE` keeps only `PAID` orders, the moving average sees **adjacent `PAID` orders**, skipping `DRAFT`/`CANCELLED`. If you want the window computed over all orders while displaying only `PAID` rows, nest the query: compute the window in the inner query and filter output in the outer query. This is a crucial semantic distinction.

## 10. `LAG` and `LEAD`: Comparing Previous and Next Rows

`LAG` reads an expression from a preceding row in the partition order; `LEAD` reads from a following row.

~~~hql
select
    o.customer.id,
    o.id,
    o.totalAmount,
    lag(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
    ),
    lead(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
    )
from PurchaseOrder o
where o.status = :paid
order by o.customer.id, o.createdAt, o.id
~~~

Customer 1:

| order_id | amount | previous_amount | next_amount |
|---:|---:|---:|---:|
| 201 | 100.00 | NULL | 100.00 |
| 202 | 100.00 | 100.00 | 60.00 |
| 203 | 60.00 | 100.00 | NULL |

The first row has no preceding row and the last row has no following row, so those results can be `NULL`.

### 10.1. Difference from the Previous Order

~~~hql
select
    o.id,
    o.totalAmount,
    o.totalAmount - lag(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
    )
from PurchaseOrder o
where o.status = :paid
~~~

For each customer's first order, the difference is `NULL`. If business rules treat the initial delta as 0, apply `COALESCE` deliberately; never automatically equate `NULL` with zero when `NULL` signifies "no prior period."

### 10.2. `LAG`/`LEAD` Differ from Java `List.get(index - 1)`

The database evaluates them after query filtering and grouping. It avoids pulling full order histories to Java for sorting. For large datasets, pushing neighbor comparisons to the database is beneficial, though the database may still need to sort partitions.

## 11. `FIRST_VALUE` and `LAST_VALUE`: Understanding Frames Is Mandatory

`FIRST_VALUE` returns the value from the first row in the frame; `LAST_VALUE` returns the value from the last row in the frame.

~~~hql
select
    o.id,
    first_value(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
        rows between unbounded preceding and unbounded following
    ),
    last_value(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
        rows between unbounded preceding and unbounded following
    )
from PurchaseOrder o
where o.status = :paid
~~~

The frame spans from the start to the end of the partition so `LAST_VALUE` represents the **last order's value**, not the current order.

### 11.1. The `LAST_VALUE` Default-Frame Trap

If you write:

~~~hql
last_value(o.totalAmount) over (
    partition by o.customer.id
    order by o.createdAt, o.id
)
~~~

the default frame ends at the current row/peer group. Consequently, `LAST_VALUE` usually returns the value of **the current row or its last peer**, rather than the final order in the whole partition.

To fetch the partition's final value, declare a frame ending with `UNBOUNDED FOLLOWING` where supported by the database/dialect.

### 11.2. `FIRST_VALUE` Is Not Synonymous with `MIN`

`FIRST_VALUE(o.totalAmount)` ordered by `createdAt` returns the amount of the chronologically first order. `MIN(o.totalAmount)` returns the smallest amount. The two values can differ. Choose the function matching business semantics, not interchangeably merely because both produce one number per group.

## 12. Logical Query Processing Order Matters

A conceptual model for a `SELECT` query:

~~~text
FROM / JOIN
    ↓
WHERE
    ↓
GROUP BY / Aggregate / HAVING
    ↓
Window expressions
    ↓
SELECT / DISTINCT
    ↓
Outer ORDER BY
    ↓
OFFSET / FETCH / LIMIT
~~~

This is the **logical order for reasoning about results**, not the physical step-by-step plan an optimizer must execute.

Implications:

- `WHERE` determines which rows enter partitions.
- `GROUP BY`, if present, alters the granularity of rows fed into window functions.
- Window expressions are normally disallowed directly inside `WHERE` of **the same query block**.
- Outer `ORDER BY` orders displayed output; it does not determine `ORDER BY` inside `OVER`.
- Outer `LIMIT`/`OFFSET` happens after window expressions in the query block are evaluated per SQL semantics, meaning the database does not necessarily compute windows over only N displayed rows.

### 12.1. You Cannot Filter `ROW_NUMBER` Directly in the Same-Level `WHERE`

Invalid in a standard query block:

~~~hql
select o
from PurchaseOrder o
where row_number() over (
    partition by o.customer.id
    order by o.totalAmount desc
) <= 2
~~~

Window functions cannot appear in `WHERE` at the same level. Use a **subquery/derived table or CTE**: compute `ROW_NUMBER` in the inner layer and filter the computed value in the outer layer.

## 13. Top N per Group with an HQL Derived Query

Requirement: get **exactly the two largest `PAID` orders per customer**. If two orders tie on amount, use ascending ID as a tie-breaker to pick exactly two rows.

A modern HQL form using a derived root:

~~~hql
select
    ranked.customerId,
    ranked.orderId,
    ranked.amount,
    ranked.rowPos
from (
    select
        o.customer.id as customerId,
        o.id as orderId,
        o.totalAmount as amount,
        row_number() over (
            partition by o.customer.id
            order by o.totalAmount desc, o.id asc
        ) as rowPos
    from PurchaseOrder o
    where o.status = :paid
) ranked
where ranked.rowPos <= :topN
order by ranked.customerId, ranked.rowPos
~~~

This is an **extended HQL** feature, not a JPQL query guaranteed portable across all providers. Support for derived roots in `FROM` and window expressions depends on the Hibernate version; verify on your application version.

Output with `topN = 2`:

| customer_id | order_id | amount | row_pos |
|---:|---:|---:|---:|
| 1 | 201 | 100.00 | 1 |
| 1 | 202 | 100.00 | 2 |
| 2 | 301 | 90.00 | 1 |
| 2 | 302 | 40.00 | 2 |

### 13.1. Why Not Load Everything into Java and Group/Sort?

Naive approach:

~~~java
List<PurchaseOrder> allPaidOrders = repository.findAllPaid();

Map<Long, List<PurchaseOrder>> topTwo = allPaidOrders.stream()
    .collect(Collectors.groupingBy(o -> o.getCustomer().getId(),
        Collectors.collectingAndThen(
            Collectors.toList(),
            list -> list.stream()
                .sorted(Comparator.comparing(
                    PurchaseOrder::getTotalAmount).reversed())
                .limit(2)
                .toList()
        )));
~~~

This loads every `PAID` order, potentially creating a huge heap graph and firing extra lazy queries for customers. Across millions of orders, pushing top-N-per-group to the database is far more sensible.

### 13.2. Distinguishing Top-N by Row Position vs. Top-N by Rank

To **include all tied top orders**, use `RANK` or `DENSE_RANK` in the inner layer instead of `ROW_NUMBER`. Row counts can then exceed N. Business rules must pick:

- **`ROW_NUMBER <= N`**: at most N rows per group.
- **`RANK <= N`**: positional rank with gaps on ties.
- **`DENSE_RANK <= N`**: N distinct value tiers/ranks, potentially returning more than N rows.

Do not include ID in `RANK`'s window `ORDER BY` if ties by amount must be preserved; include ID only in the outer `ORDER BY` to keep display order stable.

### 13.3. Equivalent SQL When a Native Query Is Needed

PostgreSQL:

~~~sql
SELECT customer_id, order_id, amount, row_pos
FROM (
    SELECT
        o.customer_id,
        o.id AS order_id,
        o.total_amount AS amount,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.total_amount DESC, o.id ASC
        ) AS row_pos
    FROM purchase_orders o
    WHERE o.status = 'PAID'
) ranked
WHERE ranked.row_pos <= 2
ORDER BY customer_id, row_pos;
~~~

Native SQL uses physical table and column names. If your HQL version lacks derived-root or required window syntax, native queries are a clean option; bind parameters, map results properly, and test against the target dialect.

## 14. `GROUP BY` Before Windowing: Two-Level Aggregation

Suppose you want:

1. Total amount per **status** for each customer.
2. Total amount across **all statuses** for that customer on each aggregated row.

This is a two-granularity problem: first group by `(customer, status)`, then apply a window over the grouped rows.

Illustrative PostgreSQL SQL:

~~~sql
WITH grouped AS (
    SELECT
        customer_id,
        status,
        SUM(total_amount) AS subtotal
    FROM purchase_orders
    GROUP BY customer_id, status
)
SELECT
    customer_id,
    status,
    subtotal,
    SUM(subtotal) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM grouped
ORDER BY customer_id, status;
~~~

Modern HQL can express the same problem using a derived query or CTE when supported by the version:

~~~hql
select
    grouped.customerId,
    grouped.orderStatus,
    grouped.subtotal,
    sum(grouped.subtotal) over (
        partition by grouped.customerId
    )
from (
    select
        o.customer.id as customerId,
        o.status as orderStatus,
        sum(o.totalAmount) as subtotal
    from PurchaseOrder o
    group by o.customer.id, o.status
) grouped
order by grouped.customerId, grouped.orderStatus
~~~

Notes:

- The outer window `SUM` operates on **aggregated rows**, not directly on individual `PurchaseOrder` rows.
- If only `PAID` orders should count, place the filter at the semantically right layer.
- To compute each status's share, divide `subtotal` by `customerTotal`.
- HQL extensions for derived tables/CTEs vary by Hibernate version; do not assume native SQL and HQL syntax are always interchangeable.

### 14.1. Do Not Confuse the Two Aggregation Forms

~~~hql
sum(o.totalAmount) over (partition by o.customer.id)
~~~

returns the customer's total on **every order row**.

~~~hql
select o.customer.id, sum(o.totalAmount)
from PurchaseOrder o
group by o.customer.id
~~~

returns **one row per customer**. Choose based on the granularity required by the report.

## 15. Parameters, `WHERE` Predicates, and Time-Range Business Logic

A query running over a time range:

~~~hql
select
    o.id,
    o.customer.id,
    sum(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
        rows between unbounded preceding and current row
    )
from PurchaseOrder o
where o.status = :paid
  and o.createdAt >= :fromTime
  and o.createdAt < :toTime
~~~

This is a running total **solely within the selected time window**, because `WHERE` filters rows before window evaluation. It is **not** a cumulative lifetime total from the customer's very first order if `fromTime` falls mid-history.

If a report displays November orders yet requires running totals starting from each customer's earliest order, evaluate the window over the full relevant history in an inner query, and **apply the display date filter in the outer query**. Avoid giving both calculations the same name `cumulativeAmount`.

### 15.1. Binding Named Parameters

~~~java
List<Tuple> result = entityManager.createQuery("""
    select
        o.id as orderId,
        o.totalAmount as amount,
        sum(o.totalAmount) over (
            partition by o.customer.id
            order by o.createdAt, o.id
            rows between unbounded preceding and current row
        ) as runningAmount
    from PurchaseOrder o
    where o.status = :paid
      and o.createdAt >= :fromTime
      and o.createdAt < :toTime
    order by o.customer.id, o.createdAt, o.id
    """, Tuple.class)
    .setParameter("paid", OrderStatus.PAID)
    .setParameter("fromTime", fromTime)
    .setParameter("toTime", toTime)
    .getResultList();
~~~

HQL uses attribute names; Hibernate binds enum and `Instant` parameters per mapping. Never concatenate user parameters into the HQL string.

### 15.2. Multi-Tenancy and Access Scope

In multi-tenant datasets, tenant predicates must apply **before windowing** to prevent mixing other tenants' data into partitions. Partition by `customerId` alone only if IDs are unique within the queried scope. A partition key may need both `tenantId` and `customerId`:

~~~hql
partition by o.tenantId, o.customer.id
~~~

This example assumes `PurchaseOrder` has a persistent `tenantId` attribute. Beyond calculation, the service still needs full authorization and tenant isolation; `PARTITION BY` is not an access-control mechanism.

## 16. Integrating with `EntityManager` and DTO/`Tuple`

Window queries typically select multiple scalar expressions, so returning DTOs instead of full entity graphs is standard.

### 16.1. Typed `Tuple`

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.Tuple;
import java.math.BigDecimal;
import java.util.List;

List<Tuple> rows = entityManager.createQuery("""
    select
        o.id as orderId,
        o.customer.id as customerId,
        o.totalAmount as amount,
        row_number() over (
            partition by o.customer.id
            order by o.createdAt, o.id
        ) as rowNo,
        sum(o.totalAmount) over (
            partition by o.customer.id
            order by o.createdAt, o.id
            rows between unbounded preceding and current row
        ) as runningAmount
    from PurchaseOrder o
    where o.status = :paid
    order by o.customer.id, o.createdAt, o.id
    """, Tuple.class)
    .setParameter("paid", OrderStatus.PAID)
    .getResultList();

for (Tuple row : rows) {
    Long orderId = row.get("orderId", Long.class);
    Long customerId = row.get("customerId", Long.class);
    BigDecimal amount = row.get("amount", BigDecimal.class);
    Long rowNo = row.get("rowNo", Long.class);
    BigDecimal running = row.get("runningAmount", BigDecimal.class);
}
~~~

The Java type Hibernate returns for each function depends on the function signature, expression mapping, and dialect. `ROW_NUMBER` commonly uses a wide integer type like `Long`; before defining production DTOs, confirm the typed result on your Hibernate version.

### 16.2. Constructor Projection

A DTO:

~~~java
package com.example.shop.dto;

import java.math.BigDecimal;

public record OrderRunningTotal(
    Long orderId,
    Long customerId,
    BigDecimal amount,
    Long sequenceNo,
    BigDecimal runningAmount
) {}
~~~

HQL:

~~~hql
select new com.example.shop.dto.OrderRunningTotal(
    o.id,
    o.customer.id,
    o.totalAmount,
    row_number() over (
        partition by o.customer.id
        order by o.createdAt, o.id
    ),
    sum(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
        rows between unbounded preceding and current row
    )
)
from PurchaseOrder o
where o.status = :paid
~~~

Constructor expressions require expression order and types to match the DTO constructor. If a dialect returns an unexpected numeric type or fails to infer a function type, adjust the query/mapping and verify at runtime rather than performing blind Java casts.

### 16.3. Spring Service and Read-Only Transactions

~~~java
@Service
public class OrderAnalyticsService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<OrderRunningTotal> findRunningTotals() {
        return entityManager.createQuery("""
            select new com.example.shop.dto.OrderRunningTotal(
                o.id,
                o.customer.id,
                o.totalAmount,
                row_number() over (
                    partition by o.customer.id
                    order by o.createdAt, o.id
                ),
                sum(o.totalAmount) over (
                    partition by o.customer.id
                    order by o.createdAt, o.id
                    rows between unbounded preceding and current row
                )
            )
            from PurchaseOrder o
            where o.status = :status
            order by o.customer.id, o.createdAt, o.id
            """, OrderRunningTotal.class)
            .setParameter("status", OrderStatus.PAID)
            .getResultList();
    }
}
~~~

The example assumes imports for `Service`, `PersistenceContext`, `Transactional`, and `EntityManager`. Returning DTOs avoids accidentally triggering lazy loading in the web layer. `readOnly = true` is a framework-dependent transaction/flush optimization hint, not a guarantee of database-level write prohibition in all configurations.

### 16.4. Return Only Necessary Data

When a use case needs only scalar reports, selecting `PurchaseOrder` entities and mapping in Java increases memory and first-level cache pressure. Constructor projections/`Tuple` avoid hydrating entities. Still, window query results can remain very large; restrict by filters, dates, tenants, or use batching/streaming as appropriate.

## 17. Compatibility Across Hibernate, JPQL, and Database Dialects

Distinguish the layers:

| Layer | Role |
|---|---|
| HQL parser and semantic model | Recognizes entities, attributes, functions, and `OVER` |
| Hibernate SQL AST/translator | Translates window expressions into dialect-supported SQL |
| JDBC | Binds parameters, fetches result rows |
| PostgreSQL | Executes window functions, sorts partitions, computes aggregates |
| Jakarta Persistence API | Creates `Query`/`TypedQuery`, manages results and transactions |

HQL window functions are a feature of **modern Hibernate ORM, especially the 6.x line**. Standard JPQL in commonly used Jakarta Persistence versions should not be assumed to support all of HQL's window and derived-table syntax. Do not write such queries expecting seamless provider switching without changes.

### 17.1. When to Use HQL?

HQL fits when:

- The project is committed to Hibernate.
- You want queries expressed over entities/associations rather than table names.
- Window functions and derived roots are supported by the target Hibernate version.
- Generated SQL shape is clear, tested, and has a sound execution plan.

### 17.2. When to Use Native SQL?

Native SQL is worth considering when:

- You need PostgreSQL-specific frames, `FILTER`, `NULL` treatment, or functions not expressible in your HQL version.
- You need materialized CTEs, optimizer hints, or specialized analytical processing.
- Complex analytical queries are tuned directly in SQL by the database team.

Native queries use physical table and column names. When returning DTOs, provide explicit result mappings/constructor projections; do not expect native SQL to understand entity property paths.

### 17.3. H2 Does Not Always Represent PostgreSQL

Integration tests for window SQL should run on the actual production DB/dialect, such as PostgreSQL via Testcontainers. H2 may accept partial syntax yet differ on `ORDER BY NULL`, frames, data types, and functions. Passing tests on H2 does not prove an HQL query produces valid SQL on PostgreSQL.

## 18. Window Functions Differ from Hibernate Collection Fetching

The word "window" in SQL analytics is unrelated to UI pagination windows, and `OVER` is not `FETCH JOIN`.

A query:

~~~hql
select
    o.id,
    count(o.id) over (partition by o.customer.id)
from PurchaseOrder o
~~~

remains a scalar query on `PurchaseOrder`. It does not instruct Hibernate to load `o.items` or `o.customer.orders`.

If you introduce a collection join:

~~~hql
select
    o.id,
    count(o.id) over (partition by o.customer.id)
from PurchaseOrder o
join o.items i
~~~

each `Order` appears multiple times before window evaluation, making `COUNT` and ranking **semantically wrong**. For example, an order with 5 items yields 5 input rows; `count(o.id) over` counts 5 instead of 1 order.

### 18.1. How to Avoid Multiplying Window Inputs

- Query only the `PurchaseOrder` root when calculations are at order grain.
- To filter orders by item existence, use `EXISTS` instead of a multiplying `JOIN`.
- If a `JOIN` is needed for an item-level report, treat the grain as item and compute windows at item grain.
- To aggregate items up to order level, `GROUP BY` first in a nested query, then window over the order-level rows.

**Rule:** window functions never fix wrong cardinality caused by a `JOIN`. Before choosing `PARTITION BY`, define **what entity or event each input row represents**.

### 18.2. Why Not Combine Collection Fetch Joins and Pagination Just to Rank?

A query fetch-joining `items` while paginating `PurchaseOrder` can force Hibernate to load all joined rows and paginate in memory. Window functions do not solve this. If you only need top-N/ranks, use scalar projections; if you need child collections for N orders, fetch the N order IDs first, then fetch associations in a second query.

## 19. Data Bounds and Execution Cost

Window functions usually sort by `PARTITION BY` and `ORDER BY`. On huge datasets, the database may sort many rows, consume memory, and spill to disk.

Factors making queries slow:

- Missing selective time/status/tenant filters.
- `PARTITION BY` on keys with huge partitions.
- `ORDER BY` on complex expressions or unindexed columns.
- Multiple distinct window definitions forcing the optimizer to sort repeatedly.
- Collection `JOIN`s multiplying rows before windowing.
- Returning millions of rows to the application and mapping unnecessary DTOs.
- Nested top-N-per-group queries ranking vast numbers of rows before filtering.

### 19.1. Indexes Supporting Window Queries

If running totals frequently partition by customer and order chronologically:

~~~sql
CREATE INDEX idx_orders_customer_created_id
ON purchase_orders(customer_id, created_at, id);
~~~

If queries filter `PAID` orders and the database narrows by status:

~~~sql
CREATE INDEX idx_orders_status_customer_created_id
ON purchase_orders(status, customer_id, created_at, id);
~~~

For ranking by amount:

~~~sql
CREATE INDEX idx_orders_customer_amount_id
ON purchase_orders(customer_id, total_amount DESC, id);
~~~

Do not create all three indexes out of habit; every index adds `INSERT`/`UPDATE` overhead and storage cost. Choose based on frequent queries, data distribution, selectivity, and real execution plans.

### 19.2. Indexes Do Not Make Every Window Query O(small N)

Indexes let the database read in order and skip sorts, yet computing ranks or totals across **all orders of every customer** can still scan many rows. Fetching top-2 per group via `ROW_NUMBER` does not automatically translate into "read only the top two index entries per partition" under every plan.

To reduce work:

- Filter early by tenant/status/date when business rules allow.
- Select only attributes required for the report.
- Restrict the parent set if a clear subset applies.
- Use scheduled summary tables or materialized views for heavy reports tolerating slight staleness.
- Build dedicated read models or pre-aggregations for high-traffic dashboards.

### 19.3. Pagination After Windowing

~~~hql
select
    o.id,
    row_number() over (
        partition by o.customer.id
        order by o.createdAt, o.id
    )
from PurchaseOrder o
order by o.id
~~~

Adding `setMaxResults(20)` limits returned rows, **not guaranteeing the database only numbers 20 rows**. Inspect the plan: `ORDER BY`/windowing may require processing extensive data before `LIMIT` takes effect.

If you only need a paginated list, avoid unnecessary wide windows. If you need top-N per group, use a derived root with an explicit rank filter rather than outer paging.

## 20. Inspecting Real SQL and Interpreting Execution Plans

### 20.1. Logging Configuration While Learning

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Enable bind `TRACE` only in secure environments because it can expose customer details or transaction data. Never leave sensitive parameter logging enabled by default in production.

HQL:

~~~hql
select
    o.id,
    sum(o.totalAmount) over (
        partition by o.customer.id
        order by o.createdAt, o.id
        rows between unbounded preceding and current row
    )
from PurchaseOrder o
where o.status = :status
~~~

Illustrative SQL:

~~~sql
SELECT
    o.id,
    SUM(o.total_amount) OVER (
        PARTITION BY o.customer_id
        ORDER BY o.created_at, o.id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )
FROM purchase_orders o
WHERE o.status = ?;
~~~

Key difference: HQL uses entity properties `totalAmount`, `customer.id`, `createdAt`; SQL uses columns `total_amount`, `customer_id`, `created_at`. Real SQL may include additional joins, aliases, or type conversions depending on mapping.

### 20.2. PostgreSQL `EXPLAIN ANALYZE`

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.id,
    SUM(o.total_amount) OVER (
        PARTITION BY o.customer_id
        ORDER BY o.created_at, o.id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM purchase_orders o
WHERE o.status = 'PAID'
ORDER BY o.customer_id, o.created_at, o.id;
~~~

Observe:

- `WindowAgg` node executing the window operation.
- Whether `Sort` or `Incremental Sort` appears.
- Actual rows, loops, and estimated rows.
- Buffers hit/read; whether temp/disk spills occur.
- Total execution time and returned row count.
- Whether index scans align with filters and `ORDER BY`.

`EXPLAIN ANALYZE` actually executes the `SELECT` query; run it only against appropriate data per environment policies. SQL window functions can consume significant database memory even when the application receives only a few scalar columns.

### 20.3. Hibernate Statistics Do Not Measure Full Window Cost

Hibernate Statistics report statement counts, entity loads, and query executions, yet **do not capture Sort/`WindowAgg` duration or intermediate row counts** inside the database. To optimize thoroughly, combine Hibernate SQL logs with PostgreSQL `EXPLAIN`, `pg_stat_statements`/DB metrics, and endpoint latency.

## 21. Common Errors When Writing HQL Window Functions

| Symptom | Cause | Resolution |
|---|---|---|
| Parser does not recognize `OVER` | Unsupported Hibernate version/HQL syntax | Check version; upgrade or use native SQL |
| Using table name `purchase_orders` in HQL | HQL queries entities, not physical tables | Use `PurchaseOrder` |
| Using `total_amount` in HQL | Confusing column name with persistent attribute | Use `o.totalAmount` |
| `ROW_NUMBER` varies between runs | `ORDER BY` lacks tie-breaker | Add `o.id` to `ROW_NUMBER` `ORDER BY` |
| `RANK` produces no ties despite equal amounts | ID included in `RANK`'s `ORDER BY` | Put only tie-defining keys in window rank |
| `RANK` jumps from 1 to 3 | Expected semantics when two rows tie at 1 | Use `DENSE_RANK` for gapless ranks |
| Running total jumps across multiple rows | Default `RANGE` frame includes peer group | Specify `ROWS` and deterministic order |
| `LAST_VALUE` always equals current row value | Frame ends at current row/peers | Use `UNBOUNDED FOLLOWING` for partition end |
| `CANCELLED` orders included in customer sum | Wrong `WHERE`/business filter | Filter input set properly before windowing |
| Other customers' totals mixed together | `PARTITION BY` missing tenant/customer key | Specify right partition keys and authorization |
| Window `COUNT` exceeds real order count | Collection `JOIN` multiplied order rows | Use root query/`EXISTS` or pre-aggregate |
| Window rejected in `WHERE` | Windows disallowed in `WHERE` of same block | Use derived query/CTE and outer filter |
| Top-2 returns too many rows | Used `DENSE_RANK`/`RANK` instead of `ROW_NUMBER` | Clarify top-N semantics |
| HQL DTO query throws constructor mismatch | Types/aliases/constructor disagree | Verify typed results and Java DTO |
| Query slow despite `LIMIT 20` | Window/Sort processes many rows before `LIMIT` | Narrow source, add indexes, inspect plan |
| Native SQL runs, yet HQL fails to parse | DB-specific syntax outside HQL grammar | Use version-supported HQL or native query |
| Monthly running total omits prior months | `WHERE` filters before windowing | Window full history inside, filter display outside |

## 22. Testing Window Functions on Intentional Datasets

Do not test solely with one order per customer. Boundary cases expose differences across functions:

| Case | What to verify |
|---|---|
| Customer A has 100, 100, 60 | `ROW_NUMBER`=1,2,3; `RANK`=1,1,3; `DENSE_RANK`=1,1,2 |
| Customer B has 90, 40 | Ranks reset to 1 |
| Two orders with same `createdAt` | Deterministic order via ID tie-breaker |
| Customer with no orders | Absent in `PurchaseOrder`-rooted query unless outer-joining from `Customer` |
| Single-row partition | `COUNT`=1, `LAG`/`LEAD` can be `NULL` |
| Moving `AVG` with fewer than N rows | Frame includes only existing rows |
| `LAST_VALUE` | Full-partition frame returns actual last row |
| `CANCELLED` order present | Filter excludes/includes rows before windowing |
| Order with multiple `OrderItem`s | Does not double-count when analyzing at order level |
| Multi-tenant | Partitioning and filters do not mix tenant data |
| Large numerics and precision | Sums do not overflow or round unexpectedly |
| `NULL` amount or `NULL` timestamp if nullable | Explicit null handling and sort ordering |

### 22.1. Integration Test with PostgreSQL

Skeleton:

~~~java
@SpringBootTest
class HqlWindowFunctionIntegrationTest {
    @Autowired EntityManagerFactory emf;

    @Test
    void ranksOrdersWithinEachCustomer() {
        // Arrange: persist customer 1 with amounts 100, 100, 60.
        // Persist customer 2 with amounts 90, 40.
        // Commit fixture and open a fresh EntityManager.

        // Act: run HQL selecting ROW_NUMBER, RANK, DENSE_RANK.

        // Assert:
        // - Customer 1: row numbers 1, 2, 3.
        // - Customer 1: rank 1, 1, 3; dense rank 1, 1, 2.
        // - Customer 2: ranks restart at 1.
        // - Results do not depend on INSERT order beyond ORDER BY.
    }
}
~~~

This skeleton requires appropriate imports, fixtures, and transactions. Use PostgreSQL Testcontainers or a real production-representative database to test Hibernate's translator and window frames; do not assume H2 behaves identically.

### 22.2. Testing Running Totals

For customer 1 with chronological orders 100, 100, 60:

~~~text
expected running totals = [100.00, 200.00, 260.00]
~~~

Insert a `CANCELLED` order in between and verify whether it should be counted. If HQL filters `PAID` in `WHERE`, the `CANCELLED` order must not enter any window sum in that query.

### 22.3. Testing Two-Layer Filtering

Run two queries:

1. Date `WHERE` inside the same query block as the window.
2. Window computed in a derived query over full history, date `WHERE` in the outer query.

Assert that the running total differs on the first displayed order of the period. This is a common business bug introduced when reports are optimized or UI filters are added without clarifying semantics.

### 22.4. Testing Top-N with Tied Data

With two 100 orders and a third 60 order:

- `ROW_NUMBER <= 2` must return exactly two rows.
- `DENSE_RANK <= 2` must return all three rows.

This is not a SQL bug; it reflects two distinct definitions of "top 2." Tests must match the chosen business rule.

## 23. Comprehensive Practice Exercises

### Exercise A — Basic Ranking

1. Seed at least three customers, each with 3–5 `PAID` orders.
2. Give one customer two orders with identical `totalAmount`.
3. Write HQL selecting `ROW_NUMBER`, `RANK`, and `DENSE_RANK` ordered by `totalAmount DESC`.
4. Explain why two equal-amount orders tie in `RANK` but not in `ROW_NUMBER`.
5. Add `o.id` to `ROW_NUMBER`'s `ORDER BY`, omitting it from `RANK` to preserve ties.

### Exercise B — Partition Aggregation

1. Compute `SUM`/`COUNT`/`AVG` per customer while keeping every order row.
2. Compare against `GROUP BY`, which returns one row per customer.
3. Compute `amount / customerTotal` using `NULLIF` to guard against zero division.
4. Verify totals differ per customer and do not leak across tenants.

### Exercise C — Running Totals and Moving Averages

1. Compute `SUM` over `createdAt`/`id` with `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.
2. Create two orders with identical `createdAt`; remove the ID tie-breaker and observe nondeterminism.
3. Compare `ROWS` vs. `RANGE` when two rows share the same sort key.
4. Compute the 3-order moving `AVG` via `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`.
5. Explain how this differs from "last three days."

### Exercise D — `LAG`, `LEAD`, and `LAST_VALUE`

1. Return the previous and next order amounts within the same customer.
2. Compute the delta from `previousAmount`.
3. Inspect `NULL` on the first and last rows.
4. Run `LAST_VALUE` with and without a full-partition frame.
5. Explain why `FIRST_VALUE` is not equivalent to `MIN`.

### Exercise E — Top N per Group

1. Write a derived HQL query computing `ROW_NUMBER` in the inner query.
2. Filter `rowPos <= :topN` in the outer query.
3. Switch to `DENSE_RANK` to observe tied behavior.
4. Compare with loading all orders into Java and streaming/grouping/sorting.
5. Inspect the execution plan, DB rows processed, and application memory.

### Exercise F — `GROUP BY` Followed by `WINDOW`

1. Group orders by customer/status to compute `subtotal`.
2. Use windowed `SUM` over subtotals to compute the customer total.
3. Compute each status's percentage share of the total.
4. Compare semantics with windowing over raw orders.
5. If your HQL version lacks the needed derived root/CTE, write equivalent native SQL and document why.

### Exercise G — Testing and Optimization

1. Enable Hibernate SQL logging in the test environment.
2. Run `EXPLAIN ANALYZE` for running totals and top-N.
3. Add an index on `(customer_id, created_at, id)` and observe the plan.
4. Seed one customer with many orders to observe large-partition cost.
5. Try joining `OrderItem` before windowing and identify why `COUNT` breaks.
6. Switch to `EXISTS` or pre-aggregation and verify correct results.

## 24. Design Checklist for a Window Function Report

Before shipping an HQL analytics query to production, answer:

1. **What is the input grain?** Does one row represent an `Order`, `OrderItem`, `Customer`, or monthly total?
2. **What is the partition key?** Customer, tenant, status, month, or a combination?
3. **What is the sort order?** Is there a tie-breaker stabilizing `ROW_NUMBER`/`LAG`/`LEAD`?
4. **Do ties matter?** Should you use `ROW_NUMBER`, `RANK`, or `DENSE_RANK`?
5. **Is the frame the full partition or a sliding range?** How do `ROWS`/`RANGE`/`GROUPS` differ here?
6. **Does `WHERE` filter before or after windowing?** Could it unintentionally alter cumulative sums?
7. **Does a collection join multiply rows?** Is the query calculating at Order or Item grain?
8. **Are there `NULL`s, currencies, or refunds needing special handling?**
9. **Is output scalar/DTO or entity?** Avoid hydrating unneeded graphs.
10. **Do your Hibernate version and dialect support the syntax?** Tested on the real DB?
11. **Is data volume huge?** Are proper filters, indexes, read models, or pre-aggregations in place?
12. **Have SQL plans and p95/p99 latencies been verified?** Never extrapolate solely from tiny datasets.

## 25. Key Principles to Remember

Window functions compute over related rows without automatically collapsing them into a single row like `GROUP BY`.

- **`OVER`** establishes the window context.
- **`PARTITION BY`** splits data into independent logical groups.
- **`ORDER BY` inside `OVER`** governs ordering for ranking and sequential calculations.
- **`ROWS`/`RANGE`/`GROUPS` frames** define which rows participate in frame-aware calculations.
- **`ROW_NUMBER`** numbers every row sequentially; **`RANK`** ties with gaps; **`DENSE_RANK`** ties without gaps.
- **`SUM`/`AVG`/`COUNT OVER`** compute partition metrics while keeping every input row.
- **`LAG`/`LEAD`** compare against previous/next rows; **`LAST_VALUE`** requires an explicit full frame to get the partition's last value.
- **Top-N per group** usually requires ranking in an inner query and filtering in an outer query.
- **`WHERE` and `JOIN`** determine which rows enter the window; filtering at the wrong layer or joining at the wrong granularity corrupts the entire result.
- **Modern Hibernate HQL** translates window expressions over entity mappings into database SQL, yet still requires verification against your version, dialect, and execution plans.

An effective mental model for designing HQL window queries is: **define what one row represents, which key groups it, how it is ordered, which rows the calculation sees, and what grain the output must keep**. When those five points are clear, you can run rankings, running totals, and moving averages directly in the database while avoiding loading entire histories into Java memory for manual calculation.
