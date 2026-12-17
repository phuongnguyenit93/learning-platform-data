# Logical Processing Order and Clause Writing Order

When first learning SQL, learners often see queries starting with `SELECT`, followed by `FROM`, `WHERE`, `GROUP BY`, and `ORDER BY`. From that, it is very easy to assume that the database executes the steps **in the exact top-to-bottom order in which they are written**.

However, consider the question: **"Retrieve the two paid orders with the highest total amount, along with the customer name; consider only orders with a total of at least 150,000 VND."**

An SQL query for this requirement might be:

```sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id, c.customer_name
HAVING SUM(oi.quantity * oi.unit_price_vnd) >= 150000
ORDER BY total_vnd DESC, o.order_id ASC
LIMIT 2;
```

Why can `SUM(...)` in `SELECT` be computed even though **grouping** only appears in `GROUP BY` written further down? Why cannot `SUM(...) >= 150000` be placed in `WHERE`? And why does the alias `total_vnd` work in `ORDER BY` yet generally does not work in `WHERE`?

To answer this, we must distinguish **three orders**:

1. **Syntactic (writing) order:** the placement of clauses in a valid SQL statement.
2. **Logical query processing order:** a model explaining the *semantics* of the result, such as filtering rows before grouping.
3. **Physical execution order:** the actual plan chosen by the DBMS optimizer when running the SQL statement.

This is a lesson in the **SQL Foundations** chapter of **DATABASE_FUNDAMENTALS**. The content connects SQL to the relational model, keys and integrity constraints, normalization, concurrent access, indexes, and data warehouse querying/operations principles. The examples are designed for **PostgreSQL**; the logical order is an introductory conceptual model, while rules for aliases, pagination, and advanced features may differ across DBMSs.

## 1. Why Must We Distinguish the Three Orders?

SQL is a **declarative** query language: the author describes the data to retrieve, and the DBMS decides most of how to execute it. Two SQL queries written differently can still return the same result; the same SQL query can also be executed using different physical plans as row counts, indexes, or statistics change.

### 1.1. Writing Order

In a simple `SELECT` query, clauses are typically written according to this structure:

```sql
SELECT [DISTINCT] <columns_or_expressions>
FROM <source>
    [JOIN <other_source> ON <join_condition>]
[WHERE <row_condition>]
[GROUP BY <grouping_keys>]
[HAVING <group_condition>]
[ORDER BY <sort_keys>]
[LIMIT <row_count> OFFSET <rows_to_skip>];
```

The snippet above is a **syntax diagram**, not directly runnable SQL. Brackets `[ ]` indicate optional components; words inside `< >` are placeholders. Variants with `WITH`, window functions, `UNION`/`INTERSECT`/`EXCEPT`, and `FETCH` will be covered separately.

You cannot freely rearrange it into `WHERE ... FROM ... SELECT ...` and still consider it standard SQL. **Writing order is governed by SQL syntax.**

### 1.2. Logical Processing Order

To understand the **meaning** of the query, the introductory model typically envisions:

```text
FROM / JOIN / ON
    ↓
WHERE
    ↓
GROUP BY and aggregations
    ↓
HAVING
    ↓
SELECT (create output expressions)
    ↓
DISTINCT (if present)
    ↓
ORDER BY
    ↓
LIMIT / OFFSET
```

Most SQL mistakes among beginners stem from confusing **row-filtering conditions** with **group-filtering conditions**, or confusing a **result set** with **row ordering**.

### 1.3. Physical Execution Order

The PostgreSQL optimizer can:

- Use an index to find `paid` orders instead of scanning every order.
- Push safe filter predicates down into earlier access steps.
- Choose hash join, nested-loop join, or merge join depending on the plan.
- Reorder table joins when transformations preserve semantics.
- Choose hash aggregate or sort aggregate.
- Combine sorting with an efficient way to retrieve `LIMIT`.

Therefore, **the logical processing model is not a guarantee that the DBMS physically reads strictly from the FROM step to the LIMIT step**. It is a tool for explaining why a query is semantically valid or invalid. The optimizer is permitted to change algorithms and physical sequence **within the bounds of preserving results and language rules**.

### The Three Orders Side by Side

| Aspect | Question It Answers | Example |
| --- | --- | --- |
| **Syntactic** | "Where must I write the clause?" | Write `SELECT` before `FROM` |
| **Logical** | "Does the condition apply to rows or groups?" | `WHERE` filters rows before `GROUP BY`; `HAVING` filters groups |
| **Physical** | "Which algorithm and index does the DBMS use?" | Index scan, hash join, sort, aggregate |

Each category solves a distinct problem; learning properly requires keeping them separate.

## 2. Map of Writing Order and Processing Order

The following table applies to a basic `SELECT` query, without covering every advanced SQL feature:

| Clause | Position When **Written** | Role in **Logical Processing** |
| --- | ---: | --- |
| `SELECT` | 1 | Produces result expressions/columns after rows have been filtered and (if applicable) grouped |
| `FROM`, `JOIN ... ON` | 2 | Identifies source rows and join relationships; the starting point in the logical model |
| `WHERE` | 3 | Filters out rows that do not meet the condition |
| `GROUP BY` | 4 | Collects rows into groups |
| `HAVING` | 5 | Filters groups after evaluating aggregate conditions |
| `ORDER BY` | 6 | Determines the ordering of the result to be returned |
| `LIMIT`/`OFFSET` | 7 | Takes only a portion of the rows whose order has been determined |

If `DISTINCT` is present, it is written next to `SELECT` but means **removing duplicate result rows**. If **window functions** are present, window function evaluation is understood to occur after filtering/grouping/`HAVING` and before the final column selection and deduplication step in the commonly used explanation. Details will be in Section 12.

Overview diagram:

```mermaid
flowchart TD
    A["FROM / JOIN / ON<br/>Determine source rows"] --> B["WHERE<br/>Filter individual rows"]
    B --> C["GROUP BY<br/>Form groups and aggregate"]
    C --> D["HAVING<br/>Filter groups"]
    D --> W["Window functions (if any)<br/>Compute per partition and window order"]
    W --> E["SELECT<br/>Produce output column list"]
    E --> F["DISTINCT (if any)<br/>Remove duplicate result rows"]
    F --> G["ORDER BY<br/>Sort as requested"]
    G --> H["OFFSET / LIMIT / FETCH<br/>Select portion of result"]
```

**Limitation of the diagram:** it is a conceptual order for learning ordinary `SELECT` queries, not a complete formal model for all expressions, set operators, CTEs, advanced grouping sets, outer joins, or expressions with side effects. PostgreSQL also has specific expression evaluation rules and optimization mechanisms that can produce a different physical sequence. Do not use this diagram to infer that an expression is "guaranteed to be evaluated only after" some physical step.

## 3. Sample Data to Observe Each Stage

To avoid generic answers, let us create **four customers, seven orders, and seven order line items**. Two orders share the same highest total of 250,000 VND; one order has no line items yet; one customer has never placed an order. This lets us clearly observe `JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, and `LIMIT`.

The examples use PostgreSQL on a practice schema that does not already have tables with the same names.

### 3.1. Creating the Three Tables

```sql
CREATE TABLE customers (
    customer_id   BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL,
    city          TEXT NOT NULL
);

CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on  DATE NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('draft', 'paid', 'cancelled'))
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 2) NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Roles of the keys and constraints:**

- `customers.customer_id` and `orders.order_id` identify their respective rows.
- `orders.customer_id` is a foreign key referencing the customer.
- `order_items` has a composite primary key `(order_id, line_no)`, meaning each order cannot have two lines with the same line number.
- `NOT NULL` and `CHECK` protect required fields and value domains.
- `NUMERIC` is used for decimal currency in the example; real business logic needs rules for taxes, discounts, rounding, and currencies.

We intentionally do **not** create a `total_vnd` column in `orders`. The total amount is a **value derived from the order line items** and will be computed in SQL.

### 3.2. Customer Data

```sql
INSERT INTO customers (customer_id, customer_name, city)
VALUES
    (1, 'An',   'Hà Nội'),
    (2, 'Bình', 'Đà Nẵng'),
    (3, 'Chi',  'Hà Nội'),
    (4, 'Dũng', 'Huế');
```

### 3.3. Order Data

```sql
INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES
    (101, 1, DATE '2026-10-01', 'paid'),
    (102, 1, DATE '2026-10-02', 'draft'),
    (103, 2, DATE '2026-10-03', 'paid'),
    (104, 2, DATE '2026-10-04', 'cancelled'),
    (105, 3, DATE '2026-10-05', 'paid'),
    (106, 3, DATE '2026-10-06', 'draft'),
    (107, 2, DATE '2026-10-07', 'paid');
```

Students from earlier examples can be replaced with customers; the principles of the relational model and SQL remain unchanged. Here, **Dũng has no orders**, and **order 106 is a draft order with no line items**.

### 3.4. Order Line Item Data

```sql
INSERT INTO order_items (
    order_id, line_no, quantity, unit_price_vnd
) VALUES
    (101, 1, 2, 100000.00),
    (101, 2, 1,  50000.00),
    (102, 1, 1,  20000.00),
    (103, 1, 2,  80000.00),
    (104, 1, 1, 150000.00),
    (105, 1, 1, 100000.00),
    (107, 1, 1, 250000.00);
```

Manually calculated reference table:

| `order_id` | Customer | Status | Line Count | Line Total (VND) |
| ---: | --- | --- | ---: | ---: |
| 101 | An | paid | 2 | 250.000 |
| 102 | An | draft | 1 | 20.000 |
| 103 | Bình | paid | 1 | 160.000 |
| 104 | Bình | cancelled | 1 | 150.000 |
| 105 | Chi | paid | 1 | 100.000 |
| 106 | Chi | draft | 0 | 0 by convention if empty sum equals 0 |
| 107 | Bình | paid | 1 | 250.000 |

Verify a few baseline numbers:

- Customer count: **4**; order count: **7**; line item count: **7**.
- `paid` orders: **4** (101, 103, 105, 107).
- Total across `paid` orders: **760,000 VND**.
- Two orders tied for highest total: **101** and **107**, at **250,000 VND** each.
- Order 106 still exists as a row in `orders` but has no matching row in `order_items`.

All subsequent examples rely on this data unless explicitly noted as an operation inside a rolled-back transaction.

## 4. Central Example: Tracing Each Logical Step

Requirement: **"Retrieve the two paid orders with a total of at least 150,000 VND, sorted by total descending then order ID ascending; include the customer name."**

```sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id, c.customer_name
HAVING SUM(oi.quantity * oi.unit_price_vnd) >= 150000
ORDER BY total_vnd DESC, o.order_id ASC
LIMIT 2;
```

### 4.1. Stage 1 — `FROM` and `JOIN ... ON`

First, the logical model determines the rows combined from the three tables via the join conditions:

```sql
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
```

After two `INNER JOIN`s, order 106 **has no line items**, so it is no longer in the joined set. Order 101 has **two line items**, so it appears as **two rows** in the join result.

To inspect this step directly:

```sql
SELECT
    o.order_id,
    c.customer_name,
    o.status,
    oi.line_no,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
ORDER BY o.order_id, oi.line_no;
```

Result, **7 rows**:

| Order | Customer | Status | Line | Line Amount |
| ---: | --- | --- | ---: | ---: |
| 101 | An | paid | 1 | 200.000 |
| 101 | An | paid | 2 | 50.000 |
| 102 | An | draft | 1 | 20.000 |
| 103 | Bình | paid | 1 | 160.000 |
| 104 | Bình | cancelled | 1 | 150.000 |
| 105 | Chi | paid | 1 | 100.000 |
| 107 | Bình | paid | 1 | 250.000 |

**Important:** `JOIN` can **increase the row count** compared to the number of orders due to one-to-many relationships. Without clearly identifying "what one row after a JOIN represents," learners very easily miscalculate counts or totals.

### 4.2. Stage 2 — `WHERE` Filters Individual Rows

After forming the source rows, the condition:

```sql
WHERE o.status = 'paid'
```

keeps only rows belonging to orders 101, 103, 105, and 107. Because order 101 has two line items, the remaining rows from the JOIN number **5**, not 4.

| Order | Line | Line Amount |
| ---: | ---: | ---: |
| 101 | 1 | 200.000 |
| 101 | 2 | 50.000 |
| 103 | 1 | 160.000 |
| 105 | 1 | 100.000 |
| 107 | 1 | 250.000 |

At the point where `WHERE` is explained, **the per-order total groups have not yet been formed**. Therefore, `WHERE SUM(...) >= 150000` is not the valid way to express selecting groups with large totals.

### 4.3. Stage 3 — `GROUP BY` Groups Rows by Order

```sql
GROUP BY o.order_id, c.customer_name
```

The 5-row set is partitioned into **4 groups**:

- Group (101, An): two line items, total 250,000.
- Group (103, Bình): one line item, total 160,000.
- Group (105, Chi): one line item, total 100,000.
- Group (107, Bình): one line item, total 250,000.

Aggregate functions such as `SUM` are evaluated over **the rows belonging to each group**. Syntactically, `SELECT` still sits at the top of the query, but result semantics depend on how groups are defined after `FROM` and `WHERE`.

### 4.4. Stage 4 — `HAVING` Filters Groups

```sql
HAVING SUM(oi.quantity * oi.unit_price_vnd) >= 150000
```

Keeps only three groups:

| Order | Customer | Total |
| ---: | --- | ---: |
| 101 | An | 250.000 |
| 103 | Bình | 160.000 |
| 107 | Bình | 250.000 |

Order 105's group is eliminated because its total is only 100,000.

**Difference from `WHERE`:** `WHERE` evaluates conditions on individual rows **serving as input to grouping**; `HAVING` evaluates conditions **after groups are formed**.

### 4.5. Stage 5 — `SELECT` Produces Output Columns

```sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
```

The logical result at this stage has three columns: order ID, customer name, and total amount. `total_vnd` is an **alias for the output expression**, not a column automatically created on the `orders` table.

### 4.6. Stage 6 — `ORDER BY` Sorts

```sql
ORDER BY total_vnd DESC, o.order_id ASC
```

Orders 101 and 107 both have a total of 250,000, so a secondary criterion `order_id ASC` is needed for deterministic ordering: **101 before 107**. Order 103 with total 160,000 comes after.

### 4.7. Stage 7 — `LIMIT` Selects Row Count

```sql
LIMIT 2
```

At this point, only the first two rows in the established order are taken. Final result:

| `order_id` | `customer_name` | `total_vnd` |
| ---: | --- | ---: |
| 101 | An | 250.000 |
| 107 | Bình | 250.000 |

Placing `LIMIT 2` inside a subquery **before summing** would be a different question and could return wrong results. SQL does not "grab any two line items and then add them" when `LIMIT` is placed at the outermost level as above.

### 4.8. Row Count Summary Across Stages

| Logical Step | Row Unit at That Step | Row/Group Count |
| --- | --- | ---: |
| `FROM` + two `INNER JOIN`s | One line item joined with order and customer | 7 |
| `WHERE status='paid'` | One line item of a paid order | 5 |
| `GROUP BY order_id, customer_name` | One group per order | 4 groups |
| `HAVING SUM(...) >= 150000` | One group meeting the threshold | 3 groups |
| `SELECT` | One result row per remaining group | 3 |
| `ORDER BY` | Still 3 rows, with a defined order | 3 |
| `LIMIT 2` | Top two rows | **2** |

This table describes **semantics**. It does not assert that PostgreSQL actually materializes and writes all intermediate tables to disk at every step.

## 5. `JOIN ... ON` vs. `WHERE`: Misplacing One Condition Can Lose Rows

With a simple **`INNER JOIN`**, many predicates can be moved between `ON` and `WHERE` and still yield the same row set in appropriate cases. With an **`OUTER JOIN`**, however, you must not reason mechanically in that way.

Requirement: **"List every customer, including customers with no paid orders, along with their paid orders if any."**

### 5.1. Correct: Put the Condition in `ON` When Left Rows Must Be Preserved

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | customer_name | order_id |
| ---: | --- | ---: |
| 1 | An | 101 |
| 2 | Bình | 103 |
| 2 | Bình | 107 |
| 3 | Chi | 105 |
| 4 | Dũng | `NULL` |

Reasoning:

1. `LEFT JOIN` takes each customer as the preserved left side.
2. The `ON` condition determines **which paid orders match**.
3. If a customer has no paid orders, `LEFT JOIN` still produces a result row with SQL `NULL` for the order-side columns.

### 5.2. Different Meaning: Putting the Same Condition in `WHERE`

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'paid'
ORDER BY c.customer_id, o.order_id;
```

The result **no longer includes Dũng**. Because in the null-extended joined row, `o.status` is `NULL`; comparing `NULL = 'paid'` yields `UNKNOWN`, so `WHERE` eliminates the row.

This is not the DBMS "running in the wrong order," but **exact semantics**: `ON` specifies matching criteria during the join; `WHERE` applies filtering after the outer join result in the logical model.

### 5.3. A Subtler Trap: Having Orders, but No Paid Orders

A customer who only has `draft` orders must also appear for the question "every customer, with paid orders if any." Putting `status='paid'` in `ON` preserves that behavior.

If you replace `WHERE` with:

```sql
-- Not equivalent to filtering in ON in all situations:
-- WHERE o.status = 'paid' OR o.order_id IS NULL
```

a customer **who has a draft order but no paid order** can still be excluded: `LEFT JOIN` already matched the draft row, so it did not produce a null-extended row; then `WHERE` eliminates the draft row. Do not try to patch an outer join with `OR ... IS NULL` without analyzing all cases.

## 6. `WHERE` vs. `HAVING`: Filtering Rows or Filtering Groups?

Consider two seemingly similar requirements:

- **A:** "How many `paid` orders does each customer have?"
- **B:** "Only customers who have at least two `paid` orders."

A needs to filter **input rows** and then count; B needs to **filter groups after counting**.

### 6.1. Filtering Input Rows with `WHERE`

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_count
FROM orders AS o
WHERE o.status = 'paid'
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Result:

| customer_id | paid_count |
| ---: | ---: |
| 1 | 1 |
| 2 | 2 |
| 3 | 1 |

Dũng does not appear because he has no `orders` rows to form a group. To still show Dũng with 0, choose `customers` as the left table and use a conditional `LEFT JOIN` as in Section 5.

### 6.2. Filtering Groups with `HAVING`

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_count
FROM orders AS o
WHERE o.status = 'paid'
GROUP BY o.customer_id
HAVING COUNT(*) >= 2
ORDER BY o.customer_id;
```

The result contains only **Bình (customer_id=2, paid_count=2)**.

Do not write:

```sql
-- Invalid in PostgreSQL: aggregates are not allowed in WHERE at the same query level.
-- SELECT customer_id
-- FROM orders
-- WHERE COUNT(*) >= 2
-- GROUP BY customer_id;
```

`COUNT(*)` describes a property **of the group**, whereas `WHERE` filters **rows prior to grouping**.

### 6.3. Two Questions Producing Two Different Results

First question: **"Which customers have two or more orders overall, and within the result I only want to look at paid orders?"** Using `HAVING COUNT(*) >= 2` across all statuses before inspecting `paid` at an outer layer checks total order count.

Second question: **"Which customers have two or more paid orders?"** You must filter by status first, and only then count.

On the sample data:

- An has **2 total orders**, but only **1 paid order**.
- Bình has **3 total orders**, of which **2 are paid orders**.
- Chi has **2 total orders**, but only **1 paid order**.

If the goal is customers with **at least two paid orders**, only **Bình** qualifies. If the goal is customers with at least two orders **of any status**, An, Bình, and Chi all qualify. The difference stems from the **scope of rows being grouped**.

### 6.4. Aggregate `FILTER` in PostgreSQL

Another way to **keep all customers** and count separately by status is to use aggregate `FILTER`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS all_orders,
    COUNT(o.order_id) FILTER (WHERE o.status = 'paid')
        AS paid_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| Customer | all_orders | paid_orders |
| --- | ---: | ---: |
| An | 2 | 1 |
| Bình | 3 | 2 |
| Chi | 2 | 1 |
| Dũng | 0 | 0 |

Here, `FILTER (WHERE ...)` **selects which rows contribute to that specific aggregate**, rather than acting as a `WHERE` for the entire query. This is a clear way to express two counts with two different input sets. Support and syntax for aggregate `FILTER` must be checked against your DBMS.

## 7. `GROUP BY` Changes What "One Result Row" Means

Before `GROUP BY` in the order example, each row after joining could represent **one order line item**. After `GROUP BY order_id`, each result row represents **one order**.

We call that unit of detail the **grain**.

### 7.1. One Row per Order

```sql
SELECT
    oi.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM order_items AS oi
GROUP BY oi.order_id
ORDER BY oi.order_id;
```

There are **6 result rows** (101, 102, 103, 104, 105, 107), because order 106 has no line items.

### 7.2. One Row per Customer

```sql
SELECT
    o.customer_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS all_statuses_total_vnd
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Because status was not filtered, the result sums both `draft` and `cancelled` orders:

| Customer | Line Total Across All Statuses |
| --- | ---: |
| An | 270.000 |
| Bình | 560.000 |
| Chi | 100.000 |

Dũng does not appear because he has no orders. This is **not total paid revenue**; the sum accurately answers "total of all line items currently present in the sample data."

### 7.3. One Row per Customer, Including Non-Buying Customers

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
        AS all_statuses_total_vnd
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

The result adds **Dũng = 0**. `COALESCE` expresses the convention that the total for a customer with no line items is 0, without altering source data.

### 7.4. Why Can't You Select an Arbitrary Column From the Group?

An example that is invalid for the intended goal:

```sql
-- PostgreSQL will reject this because order_id is neither grouped nor aggregated
-- in this case.
-- SELECT customer_id, order_id, COUNT(*)
-- FROM orders
-- GROUP BY customer_id;
```

One customer has multiple orders, so there is no **single** unique `order_id` representing the customer group. If you want a list of order IDs per customer, you must specify an appropriate **list aggregation**, such as `array_agg` in PostgreSQL, or change the row grain to individual orders.

Some DBMSs support functional dependency inference rules or handle ungrouped columns differently. Beginners should prioritize **explicitly listing grouping columns** and aggregating expressions that genuinely require aggregation.

### 7.5. Do Not Confuse `GROUP BY` with `DISTINCT`

`GROUP BY city` can return one row per city, similar to `SELECT DISTINCT city` when retrieving only the city name. However, `GROUP BY` also lets you **compute aggregates per group**, whereas `DISTINCT` only **deduplicates output rows** in standard `SELECT` semantics.

```sql
-- One row per city, no aggregation.
SELECT DISTINCT city
FROM customers
ORDER BY city;

-- One row per city, with customer count.
SELECT city, COUNT(*) AS customer_count
FROM customers
GROUP BY city
ORDER BY customer_count DESC, city;
```

Hà Nội has 2 customers; Đà Nẵng and Huế each have 1.

## 8. `SELECT` Is Written First, Yet Aliases Are Not Available in Every Clause

This is the most confusing point in this lesson.

```sql
SELECT
    quantity * unit_price_vnd AS line_total_vnd
FROM order_items
WHERE line_total_vnd >= 100000;
```

In PostgreSQL, this query is **invalid**: `line_total_vnd` is an **alias declared in the `SELECT` list at the same query level**, not a source column name available to `WHERE`.

### 8.1. Approach 1 — Repeat the Expression in `WHERE`

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price_vnd AS line_total_vnd
FROM order_items
WHERE quantity * unit_price_vnd >= 100000
ORDER BY order_id, line_no;
```

Result:

| Order | Line | Line Amount |
| ---: | ---: | ---: |
| 101 | 1 | 200.000 |
| 103 | 1 | 160.000 |
| 104 | 1 | 150.000 |
| 105 | 1 | 100.000 |
| 107 | 1 | 250.000 |

Lines 101-2 (50,000) and 102-1 (20,000) are excluded.

### 8.2. Approach 2 — Put the Calculation in a Subquery

```sql
SELECT order_id, line_no, line_total_vnd
FROM (
    SELECT
        order_id,
        line_no,
        quantity * unit_price_vnd AS line_total_vnd
    FROM order_items
) AS lines_with_totals
WHERE line_total_vnd >= 100000
ORDER BY order_id, line_no;
```

In the **outer query**, `line_total_vnd` is an **output column of the `lines_with_totals` source** and can be referenced in `WHERE`. This clearly illustrates **name resolution/scope**, rather than just a "runs later so it sees the alias" trick.

### 8.3. Approach 3 — Use a CTE to Name the Logical Result

```sql
WITH lines_with_totals AS (
    SELECT
        order_id,
        line_no,
        quantity * unit_price_vnd AS line_total_vnd
    FROM order_items
)
SELECT *
FROM lines_with_totals
WHERE line_total_vnd >= 100000
ORDER BY order_id, line_no;
```

A CTE gives a meaningful calculation a name so it can be read again in other SQL parts of the statement. **A CTE does not automatically force PostgreSQL to write a physical table to disk**; the optimizer can inline or materialize it depending on the expression and version.

### 8.4. `ORDER BY` Can Use Aliases

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price_vnd AS line_total_vnd
FROM order_items
ORDER BY line_total_vnd DESC, order_id ASC, line_no ASC;
```

PostgreSQL allows referencing **output column names** in `ORDER BY`. This is an SQL syntax/name-scoping rule; do not use it to infer that PostgreSQL literally executes a complete physical `SELECT` step first and only then evaluates every `ORDER BY`.

### 8.5. `GROUP BY` and `HAVING` Have Their Own Rules

In PostgreSQL, `GROUP BY` **can** use an output column name in some cases:

```sql
SELECT city AS residence_city, COUNT(*) AS customer_count
FROM customers
GROUP BY residence_city
ORDER BY residence_city;
```

However, you must not assume `HAVING` also accepts the `customer_count` alias from the same-level `SELECT`:

```sql
-- Invalid in PostgreSQL:
-- SELECT city, COUNT(*) AS customer_count
-- FROM customers
-- GROUP BY city
-- HAVING customer_count >= 2;
```

Write it properly:

```sql
SELECT city, COUNT(*) AS customer_count
FROM customers
GROUP BY city
HAVING COUNT(*) >= 2
ORDER BY city;
```

Result: **Hà Nội, 2 customers**.

**Note on DBMS differences:** some systems allow aliases in different positions than PostgreSQL. Do not assume alias rules are completely identical across MySQL, SQL Server, PostgreSQL, Oracle, and SQLite. When an alias shares the same name as a source column, `GROUP BY` and `ORDER BY` also have different name-resolution rules; use clear names and avoid ambiguity.

## 9. `DISTINCT` Is Written Next to `SELECT`, Yet Deduplicates After Creating Output Rows

In SQL, `SELECT` defaults to **multiset (bag)** semantics: multiple result rows can be identical in the selected columns.

Example:

```sql
SELECT customer_id
FROM orders
ORDER BY customer_id;
```

Result by values:

```text
1
1
2
2
2
3
3
```

If you only want **each customer ID once**, use:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

Result: **1, 2, 3**. Dũng (ID 4) is not in `orders`, so he does not appear.

### 9.1. `DISTINCT` Applies Across the Entire Tuple of Selected Values

```sql
SELECT DISTINCT customer_id, status
FROM orders
ORDER BY customer_id, status;
```

In the sample data, the distinct pairs are:

```text
(1, draft)
(1, paid)
(2, cancelled)
(2, paid)
(3, draft)
(3, paid)
```

The pair (2, paid) appears only once in the result, even though Bình has **two paid orders** (103, 107). `DISTINCT customer_id, status` does not mean "only one row per customer_id," because uniqueness is evaluated across **both columns**.

### 9.2. `DISTINCT` Does Not Fix a Broken `JOIN`

If you join multiple tables and accidentally duplicate rows, adding `DISTINCT` can make **the result look right** while hiding bugs in counts or aggregates. Check first:

- Which key joins the two tables?
- How many matching rows on the right side correspond to one row on the left side?
- Does one result row represent an order or a line item?
- Do you need to aggregate before joining two one-to-many relationships?

**`DISTINCT` removes duplicate rows in the output, not replacing `PRIMARY KEY` or `UNIQUE` to protect source data.**

### 9.3. `ORDER BY` with `DISTINCT` Has Additional Restrictions

In PostgreSQL, when using `SELECT DISTINCT`, expressions in `ORDER BY` must align with the output list per language rules (typically they must appear in the `SELECT` list). For instance, if you want **one unique customer ID** sorted by **most recent order date**, you must define how the latest date is computed rather than writing arbitrarily:

```sql
-- Incorrect for the requirement and rejected by PostgreSQL:
-- SELECT DISTINCT customer_id
-- FROM orders
-- ORDER BY ordered_on DESC;
```

Semantically correct:

```sql
SELECT
    customer_id,
    MAX(ordered_on) AS latest_order_date
FROM orders
GROUP BY customer_id
ORDER BY latest_order_date DESC, customer_id ASC;
```

When the question is "most recent order date per customer," `MAX(ordered_on)` clearly expresses the rule for picking the date.

## 10. `ORDER BY`, `LIMIT`, and `OFFSET`: Two Rules Different from Many Programming Languages

### 10.1. Without `ORDER BY`, Result Ordering Is Not Guaranteed

```sql
SELECT order_id
FROM orders;
```

Do not rely on PostgreSQL happening to return order IDs in ascending order in one run. Query plans, indexes, table updates, parallel execution, and other factors can change the order.

To get ascending order IDs:

```sql
SELECT order_id
FROM orders
ORDER BY order_id ASC;
```

To get the newest orders first, specify the date and a tie-breaker key:

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC;
```

### 10.2. `LIMIT` Depends on Ordering When Asking for "First", "Newest", or "Highest"

Example:

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC
LIMIT 3;
```

The result has IDs **107, 106, 105**, from newest date to oldest. If you only write `LIMIT 3`, that means "at most any 3 rows according to the execution plan," **not the 3 newest orders** by language guarantee.

### 10.3. Tie-Breakers Are Needed for Deterministic Results

Both orders 101 and 107 total **250,000**. The query:

```sql
WITH totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT order_id, total_vnd
FROM totals
ORDER BY total_vnd DESC
LIMIT 1;
```

does not guarantee choosing 101 or 107 in the event of a tie. If you need a single deterministic result **by rule**, add a tie-breaker:

```sql
WITH totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT order_id, total_vnd
FROM totals
ORDER BY total_vnd DESC, order_id ASC
LIMIT 1;
```

The result is **101**.

### 10.4. `OFFSET` Skips Rows According to the Defined Order

```sql
SELECT order_id
FROM orders
ORDER BY order_id ASC
LIMIT 3 OFFSET 2;
```

Since the IDs in order are `101,102,103,104,105,106,107`, the statement skips 101 and 102 and then takes **103,104,105**.

**Operational limitation:** `OFFSET`-based pagination can become inefficient when skipping very many rows. If data changes between page reads, a row can be duplicated or missed. Large applications can use **keyset pagination** and an appropriate snapshot policy.

### 10.5. `NULLS FIRST`/`NULLS LAST` Is Part of the Ordering

In PostgreSQL, you can control where `NULL` values sit when sorting:

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY total_vnd DESC NULLS LAST, o.order_id;
```

Here, order 106 with no line items has `SUM(...) IS NULL`, and `NULLS LAST` ensures it appears after orders that have totals. If you want **empty order = 0**, you should change the **business expression** using `COALESCE(SUM(...), 0)`; `NULL` sort placement does not replace that business rule.

PostgreSQL has different default `NULL` placement under `ASC` vs. `DESC`; do not assume all DBMSs share the same defaults. Write `NULLS FIRST/LAST` when display placement is explicitly required.

## 11. How `NULL` and Three-Valued Logic Affect the Stages

SQL `NULL` is not the number 0, an empty string, or an ordinary value you can compare using `= NULL`.

When a conditional expression evaluates to **`UNKNOWN`**, `WHERE` and `HAVING` do not retain that row/group the way `TRUE` is retained.

### 11.1. `WHERE` with `NULL`

```sql
SELECT
    NULL = NULL AS null_equality,
    NULL IS NULL AS null_test;
```

In PostgreSQL, the first expression yields SQL `NULL` (corresponding to `UNKNOWN` in predicate logic), while the second yields `TRUE`.

To find missing values, use:

```sql
WHERE some_column IS NULL
```

instead of:

```sql
-- Incorrect:
-- WHERE some_column = NULL
```

### 11.2. `COUNT(*)` vs. `COUNT(child.pk)` After `LEFT JOIN`

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS real_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Result:

| customer_id | joined_rows | real_orders |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 2 | 3 | 3 |
| 3 | 2 | 2 |
| 4 | 1 | 0 |

Dũng has **one null-extended joined row** in the `LEFT JOIN` result but **no real orders**. `COUNT(*)` counts the null-extended row; `COUNT(o.order_id)` does not count `NULL`.

### 11.3. `SUM` Over a Set With No Values

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS raw_total_vnd,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
        AS displayed_total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = 106
GROUP BY o.order_id;
```

Result:

| order_id | raw_total_vnd | displayed_total_vnd |
| ---: | --- | ---: |
| 106 | `NULL` | 0 |

**`COALESCE`** does not modify source data on its own. It simply produces a fallback value for the result expression according to the chosen rule.

### 11.4. `NOT IN` and `NULL`

`NOT IN` can yield surprising results when the right-hand set contains `NULL`. For "no matching association" problems, `NOT EXISTS` is usually easier to verify.

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **Dũng**. The query expresses **that no linked order row exists** and does not rely on assuming the child table's referencing column is non-nullable.

## 12. Where Do Window Functions Sit in Logical Order?

**Window functions** allow computing a value across **multiple rows within a window/partition**, while preserving each result row at the current detail level rather than collapsing them into one row per group like `GROUP BY`.

For example, take paid orders, compute each order's total first, and then rank them.

### 12.1. Compute Order Totals Then Use `RANK`

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    order_id,
    customer_id,
    total_vnd,
    RANK() OVER (ORDER BY total_vnd DESC) AS value_rank,
    ROW_NUMBER() OVER (
        ORDER BY total_vnd DESC, order_id ASC
    ) AS row_position
FROM paid_order_totals
ORDER BY row_position;
```

Result:

| Order | Customer | Total | value_rank | row_position |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 1 | 250.000 | 1 | 1 |
| 107 | 2 | 250.000 | 1 | 2 |
| 103 | 2 | 160.000 | 3 | 3 |
| 105 | 3 | 100.000 | 4 | 4 |

`RANK()` gives both tied orders rank 1 and skips rank 2; `ROW_NUMBER()` assigns a distinct position to each row based on the specified ordering.

### 12.2. Why Can't Window Functions Be Placed Directly in Same-Level `WHERE`?

In PostgreSQL, window functions cannot be used directly in `WHERE` or `HAVING` at the same query level:

```sql
-- Invalid in PostgreSQL:
-- SELECT order_id,
--        ROW_NUMBER() OVER (ORDER BY order_id) AS rn
-- FROM orders
-- WHERE ROW_NUMBER() OVER (ORDER BY order_id) <= 2;
```

To retrieve rows with `row_position <= 2`, compute the window in a subquery/CTE and filter in the outer query:

```sql
WITH numbered_orders AS (
    SELECT
        order_id,
        ordered_on,
        ROW_NUMBER() OVER (
            ORDER BY ordered_on DESC, order_id DESC
        ) AS row_position
    FROM orders
)
SELECT order_id, ordered_on, row_position
FROM numbered_orders
WHERE row_position <= 2
ORDER BY row_position;
```

Result: order 107 at position 1 and order 106 at position 2.

In the logical model, window functions are evaluated **after determining the remaining rows/groups from `WHERE`, `GROUP BY`, and `HAVING`**; therefore, a same-level `WHERE` predicate cannot depend on a window result computed at that same level.

### 12.3. `ORDER BY` Inside `OVER` Differs from Final `ORDER BY`

In:

```sql
SELECT
    order_id,
    ROW_NUMBER() OVER (ORDER BY ordered_on DESC, order_id DESC) AS rn
FROM orders
ORDER BY order_id ASC;
```

- `ORDER BY` **inside `OVER(...)`** determines the order used **to compute the window numbering**.
- Final **`ORDER BY`** determines **the display order of the result set**.

The two orders can differ and both remain valid. Without a final `ORDER BY`, even with `ROW_NUMBER() OVER (ORDER BY ...)`, **you must not assume rows are returned in window order**.

### 12.4. `QUALIFY` Is a Feature of Some Dialects, Not Standard PostgreSQL Syntax Here

Some analytical systems have a `QUALIFY` clause to filter by window function results. The examples learned here use a **CTE/outer query** because that is compatible with PostgreSQL as illustrated. Do not copy a `QUALIFY` query verbatim from another dialect and expect it to run on every DBMS.

## 13. Do `WITH` and Subqueries "Run First" Physically?

A CTE typically appears **syntactically before `SELECT`**:

```sql
WITH paid_orders AS (
    SELECT order_id, customer_id
    FROM orders
    WHERE status = 'paid'
)
SELECT p.order_id, c.customer_name
FROM paid_orders AS p
JOIN customers AS c
    ON c.customer_id = p.customer_id
ORDER BY p.order_id;
```

It helps name a meaningful intermediate result for use in the outer query.

However, from `WITH`'s position at the start of the query, you cannot conclude:

> "PostgreSQL always writes the entire CTE out to a temporary table before running SELECT."

Depending on the version, expressions, and usage, PostgreSQL may **inline** the CTE into the overall plan or **materialize** the result. Options such as `MATERIALIZED`/`NOT MATERIALIZED` also have their own rules. You should learn **the semantics of a CTE as a named relational expression**, rather than mistaking it for a fixed algorithmic commitment.

### 13.1. Subqueries Create a New Logical Scope

```sql
SELECT customer_id, order_count
FROM (
    SELECT customer_id, COUNT(*) AS order_count
    FROM orders
    GROUP BY customer_id
) AS counts
WHERE order_count >= 2
ORDER BY customer_id;
```

The result contains An, Bình, and Chi with IDs 1, 2, 3 and order counts 2, 3, 2. The `order_count` alias works in the `WHERE` of the **outer query** because at this level it is a column of the `counts` source.

This is a way to translate "filter on a value computed at an inner level" into two clear semantic layers, without needing to assume how the DBMS physically creates intermediate tables.

### 13.2. Some Expressions Can Be Transformed by the Optimizer

Consider two ways of writing:

```sql
-- Filter status inside a CTE.
WITH paid_orders AS (
    SELECT * FROM orders WHERE status = 'paid'
)
SELECT COUNT(*) FROM paid_orders;

-- Filter directly in the outer query.
SELECT COUNT(*) FROM orders WHERE status = 'paid';
```

Both statements produce the same result **4** on the sample data. However, that does not mean every CTE is always optimized identically, nor does it mean CTEs are always slower. Conclusions can only be drawn after inspecting the plan and measuring on the target workload.

## 14. Order of Set Operations and `ORDER BY`

SQL provides operators for combining result sets such as `UNION`, `UNION ALL`, `INTERSECT`, and `EXCEPT`. Conceptually, each branch supplies results for the set operator to combine; an outermost `ORDER BY` typically specifies **the order of the final result**.

Example:

```sql
SELECT customer_id
FROM orders
WHERE status = 'paid'

UNION

SELECT customer_id
FROM customers
WHERE city = 'Hà Nội'

ORDER BY customer_id;
```

Result: **1, 2, 3**. Customers with paid orders are `{1,2,3}`; customers in Hà Nội are `{1,3}`, so the union introduces no additional IDs.

If `UNION ALL` is used, duplicate rows are kept. Then the row count is not simply the number of distinct customer IDs.

### Why Shouldn't You Rely on `ORDER BY` Inside Individual Branches?

The ordering of one branch does not automatically dictate the ordering of the final combined result. If business logic requires "the two newest orders of group A and the two newest orders of group B combined," you need **subqueries with a limit and sort condition for each group**, along with a final `ORDER BY` to define the presentation order. You must make clear *whether the limit applies per branch or across the entire result*, as those are two different requirements.

### Parentheses Also Matter in Combinations

Precedence and associativity of `UNION`, `INTERSECT`, and `EXCEPT` follow SQL rules; they may differ from what quick left-to-right reading suggests. When a long expression contains multiple set operators, use **parentheses to clarify intent** and test the output rather than guessing.

## 15. Logical Order Is Not Physical Order: Observing with `EXPLAIN`

Consider the query counting `paid` orders per customer:

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY paid_count DESC, customer_id;
```

In the logical model:

1. Take rows from `orders`.
2. Keep rows with `status='paid'`.
3. Group by `customer_id`.
4. Compute `COUNT(*)`.
5. Produce output and sort.

However, PostgreSQL can optimize reading, grouping, and sorting paths based on statistics and indexes. Inspect the estimated plan with:

```sql
EXPLAIN
SELECT
    customer_id,
    COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY paid_count DESC, customer_id;
```

### 15.1. Plan Nodes You May Encounter

| PostgreSQL Plan Node | General Role |
| --- | --- |
| `Seq Scan` | Sequential table scan |
| `Index Scan` / `Index Only Scan` | Read via an index under allowed conditions |
| `Hash Join` | Join using a hash table under appropriate conditions |
| `Nested Loop` | Loop join over source rows and suitable access paths |
| `Merge Join` | Join on data sorted by the join key |
| `HashAggregate` / `GroupAggregate` | Compute aggregates by group |
| `Sort` | Sort |
| `Limit` | Limit returned rows |
| `WindowAgg` | Process certain window functions |

Node names are not the entire semantics of a query, and **a node can appear above or below another node in a plan tree**. The DBMS is not required to place "a FROM node first and a SELECT node afterward" matching how SQL is written.

### 15.2. `EXPLAIN ANALYZE` and Actual Data

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY paid_count DESC, customer_id;
```

`ANALYZE` runs the query to measure actual timing and row counts. For the lesson's `SELECT` queries, this is fine in a practice environment. However, if you run `EXPLAIN ANALYZE UPDATE ...`, PostgreSQL **actually executes the write statement**; you must use a test environment or an appropriate transaction/rollback.

### 15.3. Indexes Do Not Change Condition Meaning

Example:

```sql
CREATE INDEX idx_orders_status_customer
ON orders (status, customer_id);
```

After creating the index, the query `WHERE status='paid'` **still has the exact same meaning**. PostgreSQL may choose to use the index or not; with only seven orders, a sequential scan may be cheaper.

**Key point:** logical order helps **reason about results**. `EXPLAIN` and operational metrics help **understand execution cost**. Do not substitute one for the other.

### 15.4. Do Not Equate Physical Efficiency with Logical Correctness

A query that miscalculates total amount because a `JOIN` multiplies rows can still be optimized extremely well by the DBMS. A fast plan does not make a wrong calculation right. Before adding indexes, verify:

- Is the input row set right?
- Are conditions correctly placed in `ON` vs. `WHERE`?
- What does each row after JOIN represent?
- Is `GROUP BY` at the right grain?
- Do `HAVING` and `ORDER BY` reflect the requirement accurately?
- Does `LIMIT` have a tie-breaker and deterministic ordering?

## 16. Exceptions and Limitations of Simple "Logical Order"

An introductory lesson needs a memorable tool, but you must also understand **it does not explain every SQL statement**.

### 16.1. `HAVING` Can Appear Without `GROUP BY`

In many cases, a query with an aggregate and no `GROUP BY` is treated as **a single group over the entire input row set**.

```sql
SELECT COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
HAVING COUNT(*) >= 4;
```

The result is one row containing `4`. If `HAVING COUNT(*) >= 5`, the result is **0 rows** by group condition, not one row with value 0. When aggregating over an empty set, semantics of functions like `COUNT` and `SUM` must also be distinguished.

### 16.2. `GROUP BY` and `HAVING` Are Not Required in Every Query

A statement like:

```sql
SELECT order_id, status
FROM orders
WHERE status='paid'
ORDER BY order_id;
```

needs no grouping; the `GROUP BY`/`HAVING` part of the diagram does not apply. Learners should not think every query must "pass through" a virtual grouping table.

### 16.3. Window Functions Have Specific Semantics and Constraints

Window functions are permitted in specific SQL positions such as the `SELECT` list and `ORDER BY` per PostgreSQL rules, rather than freely in every expression. When both `GROUP BY` and a window function are present, **the window sees the rows/groups remaining after aggregation**, not implicitly the individual source rows that were collapsed away.

### 16.4. `DISTINCT ON` Is a PostgreSQL-Specific Feature

PostgreSQL provides `DISTINCT ON (...)` syntax to pick one row per key group according to an `ORDER BY` rule, such as getting the latest order per customer. However, this is **not** portable syntax across all DBMSs.

```sql
SELECT DISTINCT ON (customer_id)
    customer_id, order_id, ordered_on
FROM orders
ORDER BY customer_id, ordered_on DESC, order_id DESC;
```

Result: An–102, Bình–107, Chi–106. Dũng has no orders and does not appear.

**In PostgreSQL, the `DISTINCT ON` expressions must match the leading `ORDER BY` expressions per the feature's rules.** The ordering within each group determines which row is selected; lacking a tie-breaker makes row selection unstable if rows share identical sort keys.

### 16.5. Do Not Assume `SELECT` Expressions Always Evaluate at a Fixed Physical "Moment"

The optimizer is entitled to reorder safe transformations; certain expressions follow specific rules regarding scope, types, and volatility. **Do not use the "SELECT is step 5" model to write code relying on side effects or function call order.** SQL queries should be expressed via clear relations and expressions; details regarding functions with side effects or volatility must follow DBMS documentation.

### 16.6. Ordering Between Reads Does Not Guarantee a Same-Point-in-Time Snapshot

Two executions of the same `SELECT` query can return different data because **another transaction committed changes**. This concerns transaction isolation/snapshots, **not merely** `ORDER BY` or logical clause order. When a report requires a consistent snapshot across multiple SQL statements, choose an appropriate transaction and isolation level.

## 17. Expressing a Requirement Correctly by Splitting into Query Layers

There is no need to cram everything into one long `SELECT`. An effective approach is:

1. **Identify the output row unit (grain).**
2. **Select source data and join strategy.**
3. **Filter rows prior to aggregation.**
4. **Aggregate at the exact required unit.**
5. **Filter the aggregated result.**
6. **Rank or compute window calculations if needed.**
7. **Select output columns, sort, and paginate.**

Example requirement: **"One row per customer, including non-buyers; compute total from paid orders; show only customers with a total of at least 200,000 VND, sorted by total descending."**

Because **one customer has many orders** and **one order has many line items**, an easy-to-follow method is computing `paid` totals per customer in a CTE and then joining back to `customers`:

```sql
WITH paid_totals AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS paid_total_vnd
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.paid_total_vnd, 0) AS paid_total_vnd
FROM customers AS c
LEFT JOIN paid_totals AS t
    ON t.customer_id = c.customer_id
WHERE COALESCE(t.paid_total_vnd, 0) >= 200000
ORDER BY paid_total_vnd DESC, c.customer_id;
```

Result:

| customer_id | customer_name | paid_total_vnd |
| ---: | --- | ---: |
| 2 | Bình | 410.000 |
| 1 | An | 250.000 |

Chi only has 100,000; Dũng has no orders so his total is 0; neither meets the threshold.

### Why Can the Outermost `WHERE` Filter the Total?

In the outer query, `t.paid_total_vnd` is a **column of the `paid_totals` source**; the aggregation was already defined **inside the CTE**. Therefore, `WHERE COALESCE(t.paid_total_vnd,0) >= 200000` is valid at the **outer query level**.

Inside the CTE, if you want to filter groups with total >= 200,000 right where `SUM` is computed, you could use `HAVING`, though doing so only creates rows for qualifying customers. If you need to display **every customer including 0 or small totals**, be careful not to eliminate them too early. Condition placement determines meaning.

### An Example Keeping All Customers Instead of Filtering by Threshold

```sql
WITH paid_totals AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS paid_total_vnd
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.paid_total_vnd, 0) AS paid_total_vnd
FROM customers AS c
LEFT JOIN paid_totals AS t
    ON t.customer_id = c.customer_id
ORDER BY paid_total_vnd DESC, c.customer_id;
```

Result: Bình 410,000, An 250,000, Chi 100,000, Dũng 0. **Keeping the same CTE structure while removing the outer condition** changes the result set to match the new requirement.

## 18. Proof by Short Counterexamples

Consider four plausible-sounding ideas that easily go wrong:

### 18.1. "To get the two largest orders, just take the top two line items"

False, because an order can have multiple line items. Order 101 has two lines (200,000 and 50,000); you must **aggregate per order first** and then pick the two largest orders, not pick the two largest line items.

### 18.2. "`HAVING` is always just like `WHERE`, only written later"

False, because `HAVING` inspects **groups**, while `WHERE` inspects **rows**. Aggregating after eliminating rows changes counts and sums. For instance, An has 2 total orders but only 1 `paid` order; changing the position or layer of a condition can change the meaning.

### 18.3. "Having `ORDER BY` inside a window function means the result is already sorted"

False. `ROW_NUMBER() OVER (ORDER BY ordered_on DESC)` defines the order for **numbering**, not a guarantee of **result set** ordering. A final `ORDER BY` is needed when display ordering is required.

### 18.4. "The DBMS runs SELECT after FROM, so SELECT aliases certainly cannot be used in ORDER BY"

False. SQL's name-resolution rules allow output aliases in `ORDER BY` in PostgreSQL. The logical model helps understand semantics, **not serve as a single rule from which to deduce every scoping rule**.

## 19. Table of SQL Errors Related to Clause Order

| Mistake | What Happens | How to Understand/Fix |
| --- | --- | --- |
| Writing `WHERE` before `FROM` | Syntax error | Follow syntactic order |
| Using `WHERE SUM(...) > ...` at the same level | Invalid | Use `HAVING` or an outer query layer |
| Using a `SELECT` alias in same-level `WHERE` | PostgreSQL cannot find the column name | Repeat the expression or use a subquery/CTE |
| `HAVING paid_count > 1` with alias from same `SELECT` | Invalid in PostgreSQL | `HAVING COUNT(*) > 1` |
| Moving a right-side `LEFT JOIN` predicate down to `WHERE` | Can drop unmatched left rows | Put matching predicates in `ON` when appropriate |
| `COUNT(*)` after `LEFT JOIN` to count child rows | Can count a null-extended row as 1 | `COUNT(child.pk)` |
| Putting `LIMIT` before the intended aggregation | Aggregates over only a subset of rows | Aggregate completely, then limit the output |
| Omitting `ORDER BY` when using `LIMIT` | Does not reliably pick "newest/largest" | Sort explicitly first |
| Sorting only by values that can tie | Ordering of tied rows is unstable | Add a tie-breaker key |
| Using `DISTINCT` to patch a row-multiplying JOIN bug | Can mask wrong sums or wrong grain | Check keys, grain, and join conditions |
| `SELECT customer_id, order_id, COUNT(*) GROUP BY customer_id` | `order_id` is not determined per group | Group by more columns or aggregate it per business logic |
| Using `ORDER BY` inside a CTE and assuming outer output keeps that order | Does not guarantee outer output ordering | Put `ORDER BY` at the outermost level |
| Using a window function in same-level `WHERE` | Invalid in PostgreSQL | Compute the window in a CTE/subquery |
| Thinking `GROUP BY` is a physical step always preceding sorting | Not necessarily | Inspect `EXPLAIN`; distinguish logical vs. physical |
| Thinking `EXPLAIN ANALYZE` only observes write statements | It actually executes the statement | Test on safe data or inside a transaction |
| Forgetting `NULL` in predicates | `UNKNOWN` can drop rows unexpectedly | Use `IS NULL`, `COALESCE`, and verify logic |

## 20. Practice Exercises with Answers

The exercises below use **the exact data from Section 3**. All results assume no write operations altered the data. When working through them, note *what one result row represents* and distinguish row-filtering conditions from group-filtering conditions.

### Exercise 1 — Ordering Clauses Correctly

Given the keywords `HAVING`, `SELECT`, `FROM`, `WHERE`, `ORDER BY`, `GROUP BY`, arrange them in **writing order** and **logical order**.

**Answer:**

```text
Writing order:
SELECT → FROM → WHERE → GROUP BY → HAVING → ORDER BY

Logical model:
FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY
```

If a query has no grouping, omit the inapplicable `GROUP BY`/`HAVING` part.

### Exercise 2 — Counting Rows After a Join

```sql
SELECT o.order_id, oi.line_no
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id;
```

How many rows are returned? Why doesn't it equal the number of orders?

**Answer:** **7 rows**. Order 101 has two line items so it produces two rows; order 106 has no line items so it does not appear. The total row count equals the number of validly joined line items.

### Exercise 3 — Filtering Before Grouping

```sql
SELECT customer_id, COUNT(*) AS n
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY customer_id;
```

Predict the result.

**Answer:** `(1,1)`, `(2,2)`, `(3,1)`. Dũng has no order rows and does not appear.

### Exercise 4 — Using `HAVING`

**Requirement:** only customers with **two or more paid orders**, returning ID and count.

**Answer:**

```sql
SELECT customer_id, COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
```

Result: **customer_id=2, paid_count=2**.

### Exercise 5 — Fixing an Out-of-Scope Alias

This snippet errors in PostgreSQL:

```sql
-- SELECT quantity * unit_price_vnd AS total
-- FROM order_items
-- WHERE total >= 150000;
```

Fix it by repeating the expression and by using a CTE.

**Answer:** with the first approach, use `WHERE quantity * unit_price_vnd >= 150000`. With the second approach, create `WITH line_totals AS (SELECT ..., quantity * unit_price_vnd AS total FROM order_items)` and then `SELECT ... FROM line_totals WHERE total >= 150000`. The condition at the **outer level** references a column of the source.

### Exercise 6 — `LEFT JOIN` and Condition Placement

Request every customer, with `paid` orders if any. Write two queries: the status condition in `ON` vs. in `WHERE`. Which customer disappears in the second query?

**Answer:** use the queries from Section 5. Putting `o.status='paid'` in `ON` keeps Dũng with `o.order_id = NULL`; putting it in `WHERE` eliminates Dũng.

### Exercise 7 — Counting Orders Correctly Including Customers Without Orders

```sql
SELECT c.customer_id, COUNT(*) AS n
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id=c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Why is Dũng's result 1, and how do you fix it?

**Answer:** the null-extended row is still counted by `COUNT(*)`. Change it to `COUNT(o.order_id)`. Correct counts by customer ID: **2, 3, 2, 0**.

### Exercise 8 — Computing the Total for Order 106

Write a query returning `raw_total_vnd` and `display_total_vnd` for order 106. Why do they differ?

**Answer:** use `SUM(...)` and `COALESCE(SUM(...),0)` on a `LEFT JOIN` as in Section 11. `raw_total_vnd` is `NULL` due to having no line item values, whereas `display_total_vnd` is 0 by the chosen convention.

### Exercise 9 — Top Two Paid Orders

**Requirement:** total per `paid` order, sorted descending then by order ID ascending, returning only two rows.

**Answer:**

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN order_items AS oi ON oi.order_id=o.order_id
WHERE o.status='paid'
GROUP BY o.order_id
ORDER BY total_vnd DESC, o.order_id ASC
LIMIT 2;
```

Result: **101 and 107**, both totaling **250,000**.

### Exercise 10 — `DISTINCT` vs. `GROUP BY`

Count the number of customers **who have placed at least one order** in two ways: `COUNT(DISTINCT ...)` and `GROUP BY` followed by counting groups in an outer query.

**Answer Approach 1:**

```sql
SELECT COUNT(DISTINCT customer_id) AS customer_count
FROM orders;
```

Result: **3**.

**Answer Approach 2:**

```sql
SELECT COUNT(*) AS customer_count
FROM (
    SELECT customer_id
    FROM orders
    GROUP BY customer_id
) AS unique_customers;
```

The result is also **3**. Both ways answer this requirement, though that does not mean `DISTINCT` and `GROUP BY` are interchangeable in every aggregate query.

### Exercise 11 — Distinguishing `ON` Filters from Outer `WHERE`

Predict the row count:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id=c.customer_id AND o.status='paid';
```

**Answer:** **5 rows** (An–101; Bình–103 and 107; Chi–105; Dũng–`NULL`). Do not rely on row order without `ORDER BY`.

### Exercise 12 — Ranking Ties

Across `paid` orders, what rank does `RANK() OVER (ORDER BY total_vnd DESC)` assign to the two 250,000 orders? What rank does order 160,000 get?

**Answer:** both tied orders receive rank **1**, and the 160,000 order receives rank **3**. With `DENSE_RANK()`, the 160,000 order receives rank **2**. `ROW_NUMBER()` assigns distinct positions if we add a tie-breaking sort key.

### Exercise 13 — Why Can't Window Functions Be Used Directly in `WHERE`?

Write a query returning the two newest orders using `ROW_NUMBER()`, without using `LIMIT` directly.

**Answer:**

```sql
WITH ordered_orders AS (
    SELECT
        order_id,
        ROW_NUMBER() OVER (
            ORDER BY ordered_on DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT order_id, rn
FROM ordered_orders
WHERE rn <= 2
ORDER BY rn;
```

Result: `(107,1)`, `(106,2)`. The window is computed inside the CTE; the outer `WHERE` simply filters the generated column.

### Exercise 14 — Identifying Row Grain When Joining Multiple Tables

Requirement: "what is each customer's total amount for **paid orders**?", including Dũng.

**Answer:**

```sql
WITH paid_customer_totals AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id=o.order_id
    WHERE o.status='paid'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    COALESCE(p.total_vnd,0) AS paid_total_vnd
FROM customers AS c
LEFT JOIN paid_customer_totals AS p
    ON p.customer_id=c.customer_id
ORDER BY c.customer_id;
```

Result: An **250,000**, Bình **410,000**, Chi **100,000**, Dũng **0**. The CTE collapses to one row per customer before joining, avoiding having to reason over multiple line items per order in the outer query.

### Exercise 15 — Distinguishing Logical `ORDER BY` from Physical Plan

Run `EXPLAIN` on:

```sql
EXPLAIN
SELECT order_id
FROM orders
WHERE status='paid'
ORDER BY ordered_on DESC, order_id DESC
LIMIT 2;
```

Questions: Is the DBMS **forced** to use a separate `Sort` node? Can you rely on physical order if you remove `ORDER BY`?

**Suggested answer:** a separate `Sort` node is not mandatory; if an index or scan path permits, the optimizer may fetch data already in an appropriate order. Removing `ORDER BY` removes the guarantee of getting the two "newest" orders. Semantic correctness does not depend on plan node names.

### Exercise 16 — Combining `HAVING` and `LIMIT`

**Requirement:** customers with two or more orders **of any status**, sorted by order count descending then customer ID ascending, returning at most two customers.

**Answer:**

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY order_count DESC, customer_id ASC
LIMIT 2;
```

Result: **Bình (3 orders)**, followed by **An (2 orders)**. Chi also has 2 orders but ranks behind An due to a higher customer ID, so `LIMIT 2` excludes Chi. **HAVING** keeps the three groups An/Bình/Chi first; **ORDER BY** sorts them; only then does **LIMIT** pick two.

### Exercise 17 — Identifying the Bug in a Solution

A learner wants "each customer with at least two paid orders" and writes:

```sql
SELECT customer_id, COUNT(*) AS n
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
```

Why does this fail the requirement even though the SQL runs validly?

**Answer:** the query counts **all statuses**, not only `paid`. It will return An, Bình, and Chi. You must add `WHERE status='paid'` before `GROUP BY`; after that, only Bình meets two paid orders.

### Exercise 18 — Explaining a Query from Outer to Inner Layers

```sql
WITH recent_paid AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.ordered_on
    FROM orders AS o
    WHERE o.status='paid'
)
SELECT
    c.customer_name,
    COUNT(r.order_id) AS paid_count
FROM customers AS c
LEFT JOIN recent_paid AS r
    ON r.customer_id=c.customer_id
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(r.order_id) >= 1
ORDER BY paid_count DESC, c.customer_id;
```

Explain each layer, not just the keyword order.

**Answer:** The CTE produces a logical source containing the four paid orders. The outer query preserves customers via `LEFT JOIN`, groups by each customer and counts paid orders, then `HAVING` retains only groups with at least one order, and `ORDER BY` sorts descending by order count. Result: **Bình 2**, **An 1**, **Chi 1**. Dũng is filtered out by `HAVING` despite having been preserved by `LEFT JOIN`.

## 21. Checklist When Writing and Analyzing a `SELECT` Statement

Before concluding that an SQL result is right, ask yourself:

- [ ] **What does each result row represent?** One order, one line item, one customer, or one customer–day group?
- [ ] Are clauses written in the valid **syntactic order**?
- [ ] Have the tables in `FROM` and join keys in `JOIN ... ON` been identified properly?
- [ ] Is there a `LEFT JOIN`? Should right-side conditions be placed in `ON` to preserve unmatched rows?
- [ ] Is `WHERE` filtering **source rows** according to the right business scope?
- [ ] Is `GROUP BY` grouping at the right **grain**?
- [ ] Do `SUM`, `COUNT`, and `AVG` expressions inspect the intended rows and handle `NULL` properly?
- [ ] Are predicates on aggregated results placed in `HAVING` or an **outer query**?
- [ ] Is a `SELECT` alias used out of scope in same-level `WHERE`/`HAVING`?
- [ ] Is `DISTINCT` genuinely needed to deduplicate output, or is it hiding a JOIN bug?
- [ ] When using window functions, have you distinguished `ORDER BY` inside `OVER` from the final `ORDER BY`?
- [ ] When asking for "highest", "newest", or "first", is there an explicit **`ORDER BY` and tie-breaker** before `LIMIT`?
- [ ] If paginating, have you considered data mutations and the cost of `OFFSET`?
- [ ] Have you handled `NULL` and three-valued logic instead of comparing with `= NULL`?
- [ ] Have you tested cases with **0, 1, and many** linked rows as well as tied sort values?
- [ ] Have you distinguished the **logical model explaining semantics** from the **optimizer's physical plan**?
- [ ] Once the query is correct, have you used `EXPLAIN` and workload metrics to evaluate performance if needed?
- [ ] Have you verified syntax and rules for aliases, window functions, and `LIMIT` against your **actual DBMS**?

## 22. Summary

**Writing order** is the structure SQL requires when expressing a query:

```text
SELECT → FROM/JOIN → WHERE → GROUP BY → HAVING → ORDER BY → LIMIT
```

**Logical processing order** is commonly used to explain results:

```text
FROM/JOIN/ON → WHERE → GROUP BY/aggregate → HAVING
→ window functions (if any) → SELECT → DISTINCT
→ ORDER BY → OFFSET/LIMIT
```

**Physical execution order** is optimized by PostgreSQL/the DBMS based on data, indexes, statistics, and cost; it does not have to match the logical diagram verbatim.

Five key takeaways:

1. **`FROM` and `JOIN` define the source rows.** Before aggregation, one-to-many JOINs can cause one entity to appear in multiple rows.
2. **`WHERE` filters rows; `HAVING` filters groups.** Misplacing a condition can alter counts, totals, or drop left-side rows from a `LEFT JOIN`.
3. **Aliases have name-scoping rules.** `ORDER BY` can use output aliases in PostgreSQL; same-level `WHERE`/`HAVING` do not automatically recognize `SELECT` aliases. Subqueries/CTEs create a new scope.
4. **`ORDER BY` expresses result ordering, and `LIMIT` selects logically after it.** Without explicit ordering, "top two rows" does not mean "two largest rows"; on ties, add a tie-breaker.
5. **Semantic correctness and good performance are two separate checks.** Use logical order to reason about results; use `EXPLAIN` and real measurements to understand plans.

The most useful question when reading an SQL statement is not "which line does the computer execute first?", but **"at each clause, what do the current row set or group set mean, and how will this condition alter the desired result?"**. Being able to answer that question helps learners write clear SQL, avoid grouping and joining bugs, and build a solid foundation for learning query optimization, indexes, transactions, and data analytics.
