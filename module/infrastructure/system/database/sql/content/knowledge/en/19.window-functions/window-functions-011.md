# Naming Windows with WINDOW When Supported

When a SQL query uses multiple **window functions**, we may end up repeating long clauses such as:

```sql
OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

Writing the same specification repeatedly is both hard to read and error-prone: if one function omits `order_id` or another forgets `ROWS`, two result columns can end up being computed over different windows.

In SQL DBMSs **that support the `WINDOW` clause**, we can **name a window** and then reference that name in `OVER` expressions.

PostgreSQL example:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    COUNT(*)    OVER w_customer AS customer_order_count
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

In this example:

- `WINDOW w_customer AS (...)` defines a **named window specification**.
- `OVER w_customer` uses that specification to compute `SUM` and `COUNT`.
- Each order **remains a result row**; naming a window does not collapse orders on its own.
- `w_customer` is only a **query-scoped name within the SQL statement**—it does not create a temporary table, view, or persisted data.

This lesson covers the syntax, placement of `WINDOW`, using one window across multiple functions, inheriting and extending windows, restrictions when `ORDER BY` or a frame is already present, the difference between `OVER w` and `OVER (w ...)`, and equivalent rewrites for DBMSs **that do not support named windows**.

The primary examples use **PostgreSQL**. The syntax has similarities with MySQL 8+, SQLite, and SQL Server 2022+ under compatible configurations, though extension/inheritance capabilities and version-specific limits must be verified in the target DBMS.

## 1. Review: What Is a Window in SQL?

A **window function** performs a calculation for each row based on **a set of related rows**. Unlike `GROUP BY`, which typically collapses rows into one row per group, window functions can preserve every detail row and append computed columns.

Common structure:

```sql
function_name(arguments) OVER (
    PARTITION BY partition_expression
    ORDER BY sort_expression
    ROWS BETWEEN frame_start AND frame_end
)
```

Each component serves a distinct role:

| Component | Purpose | Example |
| --- | --- | --- |
| `OVER` | Marks the calculation as a window function | `SUM(amount) OVER (...)` |
| `PARTITION BY` | Divides rows into independent partitions | Total amount per customer |
| `ORDER BY` inside `OVER` | Defines logical ordering within each partition | Earlier orders before later orders |
| **Frame** (`ROWS`, `RANGE`, `GROUPS` where supported) | Defines the subset of rows in the partition used by frame-dependent functions | Running total from start of partition to current row |
| Final query `ORDER BY` | Sorts the rows returned to the application | Display ordered by customer ID and order ID |

Not every window function requires all three components (`PARTITION BY`, `ORDER BY`, and frame). For example, `SUM(amount) OVER (PARTITION BY customer_id)` computes the total for the entire partition without requiring sorting.

### 1.1. What Is a Named Window?

Instead of writing the full specification inside every `OVER (...)`, we give it a name:

```sql
WINDOW w_customer AS (
    PARTITION BY customer_id
)
```

and use it:

```sql
SUM(amount) OVER w_customer
COUNT(*) OVER w_customer
AVG(amount) OVER w_customer
```

The name `w_customer` **represents the window specification**, not a specific function. Functions referencing `w_customer` share the window definition while performing different calculations.

## 2. Creating Consistent Sample Data

This lesson uses the `lesson_orders` table containing eight orders across three customers. Several orders share the same timestamp or the same amount to illustrate ranking, window frames, and peer rows.

On **PostgreSQL**, in your practice database:

```sql
CREATE TABLE lesson_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    order_status VARCHAR(20) NOT NULL
);

INSERT INTO lesson_orders
    (order_id, customer_id, ordered_at, amount, order_status)
VALUES
    (201, 1, '2026-10-01 09:00:00', 100, 'PAID'),
    (202, 1, '2026-10-03 10:00:00', 200, 'PAID'),
    (203, 1, '2026-10-03 10:00:00', 200, 'NEW'),
    (204, 2, '2026-10-02 08:00:00', 300, 'PAID'),
    (205, 2, '2026-10-05 11:00:00', 100, 'NEW'),
    (206, 2, '2026-10-06 13:00:00', 100, 'PAID'),
    (207, 3, '2026-10-04 17:00:00', 150, 'PAID'),
    (208, 3, '2026-10-07 10:00:00',  50, 'NEW');
```

Data displayed by order ID:

| order_id | customer_id | ordered_at | amount | order_status |
| ---: | ---: | --- | ---: | --- |
| 201 | 1 | 2026-10-01 09:00 | 100 | PAID |
| 202 | 1 | 2026-10-03 10:00 | 200 | PAID |
| 203 | 1 | 2026-10-03 10:00 | 200 | NEW |
| 204 | 2 | 2026-10-02 08:00 | 300 | PAID |
| 205 | 2 | 2026-10-05 11:00 | 100 | NEW |
| 206 | 2 | 2026-10-06 13:00 | 100 | PAID |
| 207 | 3 | 2026-10-04 17:00 | 150 | PAID |
| 208 | 3 | 2026-10-07 10:00 | 50 | NEW |

Key totals to keep in mind:

| customer_id | Order count | Total amount | PAID order amount |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 500 | 300 |
| 2 | 3 | 500 | 400 |
| 3 | 2 | 200 | 150 |
| **Entire table** | **8** | **1,200** | **850** |

Orders `202` and `203` share the same `ordered_at`; orders `205` and `206` share the same `amount`. These cases help clearly distinguish **ordering**, **peers**, **frames**, and **tie-breakers**.

## 3. Writing Windows Inline Inside OVER

Before naming a window, let us write a query using two functions with the same partitioning:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total,
    COUNT(*) OVER (
        PARTITION BY customer_id
    ) AS customer_order_count
FROM lesson_orders
ORDER BY customer_id, order_id;
```

Result:

| order_id | customer_id | amount | customer_total | customer_order_count |
| ---: | ---: | ---: | ---: | ---: |
| 201 | 1 | 100 | 500 | 3 |
| 202 | 1 | 200 | 500 | 3 |
| 203 | 1 | 200 | 500 | 3 |
| 204 | 2 | 300 | 500 | 3 |
| 205 | 2 | 100 | 500 | 3 |
| 206 | 2 | 100 | 500 | 3 |
| 207 | 3 | 150 | 200 | 2 |
| 208 | 3 | 50 | 200 | 2 |

The query is correct, but `PARTITION BY customer_id` is repeated twice. With five or ten calculations over the same window, the duplication grows longer and makes accidental divergence much easier.

## 4. Naming Windows with WINDOW

Rewriting the previous query with a **named window**:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    COUNT(*) OVER w_customer AS customer_order_count
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

**The result keeps the exact same eight rows and numbers as in section 3.**

### 4.1. Reading the Syntax Part by Part

```sql
WINDOW w_customer AS (PARTITION BY customer_id)
```

consists of:

- `WINDOW`: introduces the window declaration section.
- `w_customer`: the chosen name within this query.
- `AS`: binds the name to its definition.
- `(PARTITION BY customer_id)`: the window specification, containing neither `SUM` nor `COUNT`.

In `SELECT`:

```sql
SUM(amount) OVER w_customer
```

means: apply `SUM` as a window aggregate according to the `w_customer` specification.

### 4.2. Practical Benefits

- **Reduces SQL duplication:** defines the partitioning once.
- **Ensures specification-level consistency:** functions point to the exact same definition.
- **Enables meaningful naming:** `w_customer`, `w_by_time`, `w_running`.
- **Improves readability in multi-metric queries:** the `SELECT` list stays focused on what is being calculated.
- **Simplifies shared edits:** if every metric needs to switch to `(customer_id, order_status)` partitioning, you can update it in one place.

Note: **same window specification does not mean same calculation**. `SUM`, `AVG`, `ROW_NUMBER`, and `LAG` can use similar specifications while producing completely different types of results.

## 5. Position of the WINDOW Clause in a SQL Query

In PostgreSQL, the typical clause order is:

```sql
SELECT ...
FROM ...
WHERE ...
GROUP BY ...
HAVING ...
WINDOW window_name AS (window_specification)
ORDER BY ...
LIMIT ...;
```

Not every SQL query needs `WHERE`, `GROUP BY`, `HAVING`, or `LIMIT`. In standard queries, `WINDOW` appears **after filtering/grouping** and **before the final `ORDER BY`**.

Example:

```sql
SELECT
    customer_id,
    order_id,
    amount,
    ROW_NUMBER() OVER w_amount AS amount_position
FROM lesson_orders
WHERE amount >= 100
WINDOW w_amount AS (
    PARTITION BY customer_id
    ORDER BY amount DESC, order_id ASC
)
ORDER BY customer_id, amount_position;
```

`WHERE amount >= 100` filters the row set **before the window is applied**. The final `ORDER BY customer_id, amount_position` sorts the output rows.

### 5.1. Do Not Mix WINDOW Inside OVER

**Incorrect:**

```sql
-- Invalid syntax for declaring a named window:
SELECT
    SUM(amount) OVER WINDOW w_customer AS (...)
FROM lesson_orders;
```

**Correct:**

```sql
SELECT
    SUM(amount) OVER w_customer
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
);
```

`OVER` references a window, whereas `WINDOW` declares named windows at the query block level.

### 5.2. WINDOW Is a Clause, Not a Table

The name `w_customer` has no columns of its own and cannot be used like this:

```sql
-- Invalid usage: w_customer is not a table.
SELECT *
FROM w_customer;
```

Nor is it a relation alias that can be placed in a `JOIN` instead of a source table. It is solely the name of a **window specification** referenced where SQL allows window references.

## 6. OVER w vs. OVER (w ...): An Exact Distinction

This is the single most important distinction when learning named windows.

### 6.1. Using a Declared Window As-Is

Example:

```sql
SELECT
    order_id,
    SUM(amount) OVER w_customer AS customer_total
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
);
```

The syntax:

```sql
OVER w_customer
```

is a **direct reference** to the named window.

### 6.2. Using a Window as a Base and Extending Its Configuration

For example, wanting the same partitioning while ordering chronologically:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER (
        w_customer ORDER BY ordered_at, order_id
    ) AS chronological_number
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, chronological_number;
```

The expression:

```sql
OVER (w_customer ORDER BY ordered_at, order_id)
```

**builds on the `w_customer` definition** and **adds `ORDER BY`**. Since `w_customer` only contains `PARTITION BY`, adding an ordering clause is valid in PostgreSQL.

### 6.3. OVER (w) Should Not Be Treated as Strictly Identical to OVER w

In PostgreSQL, there are cases where:

```sql
OVER w_name
```

and:

```sql
OVER (w_name)
```

**do not behave identically with respect to referencing rules**, especially when the named window already contains a **frame clause**. `OVER (w_name)` parses as copying/modifying a window specification according to syntactic rules; PostgreSQL restricts copying a named window that already includes a frame. `OVER w_name` is the direct-reference form used in that situation.

Recommended style:

```sql
SELECT
    order_id,
    SUM(amount) OVER w_running AS running_total
FROM lesson_orders
WINDOW w_running AS (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
);
```

**Avoid blindly replacing** `OVER w_running` with `OVER (w_running)` in PostgreSQL when the base window already specifies a frame. In other DBMSs, exact syntax and referencing rules may differ.

## 7. One WINDOW, Multiple Aggregate Functions

A single partition definition can serve multiple calculations:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS total_amount,
    COUNT(*)    OVER w_customer AS number_of_orders,
    AVG(amount) OVER w_customer AS average_amount,
    MIN(amount) OVER w_customer AS smallest_amount,
    MAX(amount) OVER w_customer AS largest_amount
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

Results per customer:

| customer_id | total_amount | number_of_orders | average_amount | smallest_amount | largest_amount |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 500 | 3 | 166.67 (approx.) | 100 | 200 |
| 2 | 500 | 3 | 166.67 (approx.) | 100 | 300 |
| 3 | 200 | 2 | 100 | 50 | 150 |

These metrics are **repeated across every order** belonging to the corresponding customer. Row count does not decrease because a named window does not perform `GROUP BY`.

### 7.1. Sharing a Window Name Does Not Make Functions "Share Results"

`SUM` and `AVG` still represent distinct calculations even when sharing `OVER w_customer`. `WINDOW` is primarily a mechanism for **naming and reusing a logical specification**, not a guarantee that the engine computes every aggregate in a single pass or caches one shared output table.

The optimizer can often share sorts or execution structures across equivalent windows, but there is no guarantee that all DBMSs/versions will choose identical physical plans.

### 7.2. One Name Should Have One Clear Meaning

Meaningful naming prevents bugs:

- `w_customer` — all rows for a customer.
- `w_customer_time` — chronological order within a customer.
- `w_customer_running` — row-by-row running frame within a customer.
- `w_status` — orders sharing the same customer and status.

Avoid generic names like `w1`, `w2`, `w3` when a query has multiple windows and readers cannot easily tell what each one does.

## 8. Declaring Multiple Windows in the Same WINDOW Clause

A single SQL query can declare **multiple named windows** inside the same `WINDOW` clause, separated by commas:

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    SUM(amount) OVER w_customer_status AS customer_status_total,
    ROW_NUMBER() OVER w_amount_desc AS amount_position
FROM lesson_orders
WINDOW
    w_customer AS (
        PARTITION BY customer_id
    ),
    w_customer_status AS (
        PARTITION BY customer_id, order_status
    ),
    w_amount_desc AS (
        PARTITION BY customer_id
        ORDER BY amount DESC, order_id ASC
    )
ORDER BY customer_id, order_id;
```

These windows correspond to three questions:

1. **Total amount across all orders** for the customer.
2. **Total amount per status** for the customer.
3. **Order rank** by descending amount within the customer.

For example, for An:

| order_id | order_status | amount | customer_total | customer_status_total | amount_position |
| ---: | --- | ---: | ---: | ---: | ---: |
| 201 | PAID | 100 | 500 | 300 | 3 |
| 202 | PAID | 200 | 500 | 300 | 1 |
| 203 | NEW | 200 | 500 | 200 | 2 |

**Note:** the display order of the result rows was requested by the outermost `ORDER BY customer_id, order_id`; the `amount_position` value was computed according to `amount DESC, order_id ASC` inside its window.

### 8.1. You Do Not Need a Separate WINDOW Entry for Every Function

If three functions share the exact same definition, declare one name and reference it repeatedly.

If three functions need **three different partitions or orderings**, declare the appropriate windows or use a base window and extend it according to the rules.

## 9. Inheriting a Named Window to Reduce Duplication

In PostgreSQL, a named window can build upon a **previously declared window** within the `WINDOW` clause, subject to extension rules.

Example:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_time AS chronological_number
FROM lesson_orders
WINDOW
    w_customer AS (
        PARTITION BY customer_id
    ),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    )
ORDER BY customer_id, chronological_number;
```

The `w_time` window **inherits `PARTITION BY customer_id`** from `w_customer` and adds `ORDER BY ordered_at, order_id`.

### 9.1. Dependency Diagram

```text
w_customer
  PARTITION BY customer_id
       |
       +-- SUM(amount) OVER w_customer
       |
       +-- w_time
             ORDER BY ordered_at, order_id
                 |
                 +-- ROW_NUMBER() OVER w_time
```

Here `w_customer` is a **base specification**, not a temporary table or CTE.

### 9.2. Declare Base Windows Before Derived Windows

The readable and PostgreSQL-friendly pattern is:

```sql
WINDOW
    base_window AS (...),
    derived_window AS (base_window ...)
```

Do not reverse the order and assume forward references to windows declared later will always be permitted. Dependency and syntax rules can be strict depending on the DBMS.

### 9.3. Why Not Just Copy the Full Definition?

You could declare two independent windows:

```sql
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_time AS (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    )
```

That approach is valid, though it repeats `PARTITION BY customer_id`. Inheritance shines when multiple windows share a **long common base** or when you want to express a clear **hierarchy of window layers**.

## 10. Multi-Layer Inheritance: Partition, Ordering, Frame

A complete example:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS full_partition_total,
    ROW_NUMBER() OVER w_time AS chronological_number,
    SUM(amount) OVER w_running AS running_total,
    SUM(amount) OVER w_full_ordered AS full_ordered_total
FROM lesson_orders
WINDOW
    w_customer AS (
        PARTITION BY customer_id
    ),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    ),
    w_running AS (
        w_time
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ),
    w_full_ordered AS (
        w_time
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    )
ORDER BY customer_id, chronological_number;
```

In PostgreSQL, when defining derived windows from `w_time`, make sure the base window **does not already contain a frame** when adding/specifying one.

Meaning of each name:

| Window | Partition | Order | Frame | Purpose |
| --- | --- | --- | --- | --- |
| `w_customer` | By customer | None | Whole partition | Customer totals, counts |
| `w_time` | By customer | Timestamp then order ID | Default per function context | Numbering and comparing orders in sequence |
| `w_running` | By customer | Timestamp then order ID | Start of partition to current row | Running total |
| `w_full_ordered` | By customer | Timestamp then order ID | Start to end of partition | Full customer total even with `ORDER BY` |

Representative results for customer 1:

| order_id | full_partition_total | chronological_number | running_total | full_ordered_total |
| ---: | ---: | ---: | ---: | ---: |
| 201 | 500 | 1 | 100 | 500 |
| 202 | 500 | 2 | 300 | 500 |
| 203 | 500 | 3 | 500 | 500 |

This is one of the most practical uses of `WINDOW`: having a **base specification** and then naming variants that differ only in their **frame** without repeating the entire `PARTITION BY`/`ORDER BY`.

## 11. Inheritance Limits: You Cannot Freely Override Every Component

Named window inheritance is not an arbitrary object-oriented override mechanism. In PostgreSQL, important restrictions apply.

### 11.1. Cannot Re-Declare PARTITION BY from the Base Window

Pattern to avoid:

```sql
-- PostgreSQL: invalid extension.
SELECT
    SUM(amount) OVER (
        w_customer PARTITION BY order_status
    )
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
);
```

`w_customer` already defines `PARTITION BY customer_id`. You cannot use an extension expression to replace it with `PARTITION BY order_status`.

If you need two independent partitions, declare two windows:

```sql
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_status AS (PARTITION BY order_status)
```

### 11.2. Cannot Add ORDER BY When the Base Already Has ORDER BY

Example:

```sql
-- PostgreSQL: cannot add a new ORDER BY to an already ordered window.
SELECT
    ROW_NUMBER() OVER (
        w_time ORDER BY amount DESC
    )
FROM lesson_orders
WINDOW w_time AS (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
);
```

If you want to sort by amount instead of timestamp, derive a separate window from a **partition-only** base:

```sql
SELECT
    order_id,
    ROW_NUMBER() OVER w_time AS time_position,
    ROW_NUMBER() OVER w_amount AS amount_position
FROM lesson_orders
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    ),
    w_amount AS (
        w_customer ORDER BY amount DESC, order_id ASC
    );
```

### 11.3. Cannot Arbitrarily Modify the Frame of a Base Window That Already Has a Frame

If `w_running` already contains:

```sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

you should not try to "inherit `w_running` and change the end bound to `UNBOUNDED FOLLOWING`" directly.

Instead, inherit from the **frameless `w_time`** to create two sibling windows:

```sql
WINDOW
    w_time AS (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    ),
    w_running AS (
        w_time
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ),
    w_full AS (
        w_time
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
    )
```

A maintainable design rule: **keep only shared components in the base, and declare variations in child windows**.

### 11.4. When Windows Have Completely Different Configurations

If one function partitions by `customer_id`, another by `order_status`, and a third by order month, do not force them into one inheritance chain. Windows can stay **independent**, as long as their names are clear and the query remains readable.

## 12. The Most Common Pitfall: ORDER BY Changes the Frame of SUM

Compare these two expressions:

```sql
SUM(amount) OVER (
    PARTITION BY customer_id
)
```

and:

```sql
SUM(amount) OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
)
```

They **do not automatically produce the same result per row**.

In PostgreSQL, for a window aggregate, when `ORDER BY` is present without an explicit frame clause, the default frame generally corresponds to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, which includes **peer rows tied on the ORDER BY keys**.

Therefore:

- Without `ORDER BY`: `SUM` computes the **entire customer partition total**.
- With `ORDER BY` and the default frame: `SUM` typically becomes a **running total** along the window order.

### 12.1. Pitfall When Naming an Ordered Window and Reusing It for Every SUM

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_time AS amount_up_to_current
FROM lesson_orders
WINDOW w_time AS (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
)
ORDER BY customer_id, ordered_at, order_id;
```

For customer 1:

| order_id | amount | amount_up_to_current |
| ---: | ---: | ---: |
| 201 | 100 | 100 |
| 202 | 200 | 300 |
| 203 | 200 | 500 |

If the author expected all three rows to show `500`, the mistake was choosing the wrong **window specification**, not a flaw in `SUM`.

### 12.2. Using Two Purpose-Built Windows

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    SUM(amount) OVER w_running AS running_total
FROM lesson_orders
WINDOW
    w_customer AS (
        PARTITION BY customer_id
    ),
    w_running AS (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )
ORDER BY customer_id, ordered_at, order_id;
```

The result for An gives `customer_total = 500` on all three orders, while `running_total` is `100, 300, 500`.

Naming them `w_customer` and `w_running` makes it clear that they **are not to be treated as the same window**.

## 13. ROWS, RANGE, and Peer Rows

In the sample table, orders `202` and `203` have the **same timestamp**.

If you use the window:

```sql
WINDOW w_time_only AS (
    PARTITION BY customer_id
    ORDER BY ordered_at
)
```

then the two orders sharing `ordered_at` are **peers** under that window ordering.

### 13.1. Default Frame with Timestamp-Only ORDER BY

```sql
SELECT
    order_id,
    amount,
    SUM(amount) OVER w_time_only AS total_by_time
FROM lesson_orders
WHERE customer_id = 1
WINDOW w_time_only AS (
    PARTITION BY customer_id
    ORDER BY ordered_at
)
ORDER BY ordered_at, order_id;
```

PostgreSQL result:

| order_id | amount | total_by_time |
| ---: | ---: | ---: |
| 201 | 100 | 100 |
| 202 | 200 | 500 |
| 203 | 200 | 500 |

Because the last two orders share the same timestamp, the default `RANGE` frame includes both at that timestamp.

### 13.2. ROWS Frame with a Tie-Breaker

```sql
SELECT
    order_id,
    amount,
    SUM(amount) OVER w_running AS running_total
FROM lesson_orders
WHERE customer_id = 1
WINDOW w_running AS (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
ORDER BY ordered_at, order_id;
```

Result: `100, 300, 500` for orders `201, 202, 203`.

### 13.3. Why Frame Accuracy Matters in Window Names

A generic name like `w_time` can obscure the difference between:

- Ordering by **timestamp** and grouping orders sharing the same timestamp.
- Ordering **transaction by transaction**, with a tie-breaker key.
- Total across the **entire customer** despite an ordering clause.
- Total **from the beginning up to the current row**.

If a report tracks cumulative totals per individual order, choose a name like `w_running_rows` or `w_transaction_sequence`. If a report tracks cumulative totals per timestamp bucket, a name like `w_time_peers` describes it better.

**A window name is part of your semantic documentation**, not merely a keystroke shortcut.

## 14. Named Windows for ROW_NUMBER, RANK, and DENSE_RANK

Beyond aggregates, `WINDOW` is helpful when multiple ranking functions share the same `PARTITION BY` and `ORDER BY`.

Example ranking orders by amount within each customer:

```sql
SELECT
    customer_id,
    order_id,
    amount,
    ROW_NUMBER() OVER w_amount AS row_number_value,
    RANK()       OVER w_amount AS rank_value,
    DENSE_RANK() OVER w_amount AS dense_rank_value
FROM lesson_orders
WINDOW w_amount AS (
    PARTITION BY customer_id
    ORDER BY amount DESC
)
ORDER BY customer_id, amount DESC, order_id;
```

When `ORDER BY` inside `w_amount` contains only `amount`, orders with equal amounts are **peers**.

- `RANK` assigns the same rank to tied orders.
- `DENSE_RANK` assigns the same rank without leaving gaps between amount tiers.
- `ROW_NUMBER` still assigns sequential numbers to each row among peers; however, when sorting only by `amount`, the exact order among equal-amount rows is **not guaranteed to be deterministic**.

### 14.1. Need Deterministic Ordering? Split the Windows

If you want `ROW_NUMBER` to break ties deterministically by `order_id`, while `RANK` still ties equal `amount` values:

```sql
SELECT
    customer_id,
    order_id,
    amount,
    ROW_NUMBER() OVER w_amount_unique AS rn,
    RANK() OVER w_amount_peers AS amount_rank,
    DENSE_RANK() OVER w_amount_peers AS amount_dense_rank
FROM lesson_orders
WINDOW
    w_customer AS (
        PARTITION BY customer_id
    ),
    w_amount_unique AS (
        w_customer ORDER BY amount DESC, order_id ASC
    ),
    w_amount_peers AS (
        w_customer ORDER BY amount DESC
    )
ORDER BY customer_id, amount DESC, order_id;
```

Representative result:

| customer_id | order_id | amount | rn | amount_rank | amount_dense_rank |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 202 | 200 | 1 | 1 | 1 |
| 1 | 203 | 200 | 2 | 1 | 1 |
| 1 | 201 | 100 | 3 | 3 | 2 |
| 2 | 204 | 300 | 1 | 1 | 1 |
| 2 | 205 | 100 | 2 | 2 | 2 |
| 2 | 206 | 100 | 3 | 2 | 2 |
| 3 | 207 | 150 | 1 | 1 | 1 |
| 3 | 208 | 50 | 2 | 2 | 2 |

**Warning:** If you add `order_id ASC` to the window used by `RANK`, orders with the same amount but different IDs will **no longer tie** across the full window key. This is a practical reason to use **two separate window names** rather than forcing every function onto one name.

## 15. Named Windows for LAG and LEAD

`LAG` and `LEAD` return values from preceding or following rows according to the ordering within a partition.

Example:

```sql
SELECT
    customer_id,
    order_id,
    ordered_at,
    amount,
    LAG(order_id) OVER w_time AS previous_order_id,
    LAG(amount)   OVER w_time AS previous_amount,
    LEAD(order_id) OVER w_time AS next_order_id
FROM lesson_orders
WINDOW w_time AS (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
)
ORDER BY customer_id, ordered_at, order_id;
```

For customer 1:

| order_id | previous_order_id | previous_amount | next_order_id |
| ---: | ---: | ---: | ---: |
| 201 | `NULL` | `NULL` | 202 |
| 202 | 201 | 100 | 203 |
| 203 | 202 | 200 | `NULL` |

Sharing `w_time` guarantees that all functions interpret **"previous/next" under the exact same ordering**.

### 15.1. LAG and LEAD Are Not Like Running SUM

For `LAG`/`LEAD`, the `ORDER BY` inside `OVER` is the essential element for identifying prior and subsequent rows. A `ROWS BETWEEN ...` frame does not govern `LAG`/`LEAD` the same way it governs `SUM`. Therefore, name the window containing **partition + ordering**, and only define frame variants when a function actually needs a frame.

### 15.2. Do Not Omit Tie-Breakers

Orders `202` and `203` share the same timestamp. If `w_time` only used `ORDER BY ordered_at`, which order is "previous" between them is undefined by time alone. Include `order_id` if business logic requires a unique transaction sequence.

## 16. FIRST_VALUE and LAST_VALUE: Frames Still Matter

An ordered named window is very convenient for `FIRST_VALUE` and `LAST_VALUE`, but you must watch the **frame**.

Suppose each order for a customer needs the **latest order ID for that customer ordered by (ordered_at, order_id)**:

```sql
SELECT
    customer_id,
    order_id,
    FIRST_VALUE(order_id) OVER w_full AS earliest_order_id,
    LAST_VALUE(order_id) OVER w_full AS latest_order_id
FROM lesson_orders
WINDOW w_full AS (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
    ROWS BETWEEN UNBOUNDED PRECEDING
         AND UNBOUNDED FOLLOWING
)
ORDER BY customer_id, order_id;
```

Result:

| customer_id | order_id | earliest_order_id | latest_order_id |
| ---: | ---: | ---: | ---: |
| 1 | 201 | 201 | 203 |
| 1 | 202 | 201 | 203 |
| 1 | 203 | 201 | 203 |
| 2 | 204 | 204 | 206 |
| 2 | 205 | 204 | 206 |
| 2 | 206 | 204 | 206 |
| 3 | 207 | 207 | 208 |
| 3 | 208 | 207 | 208 |

`UNBOUNDED FOLLOWING` extends the frame to the **end of the partition**. Using the default frame that stops at the current row or current peer would cause `LAST_VALUE` to return something **different** from the "end of the entire partition".

Naming it `w_full` clarifies that it has a **full-partition frame**, not merely a bare ordering window.

## 17. Combining WINDOW with GROUP BY

The `WINDOW` clause is not limited to detail-level queries. It also works when the SQL query already uses `GROUP BY`.

For example, compute **total spending per customer**, then rank customers by their totals:

```sql
SELECT
    customer_id,
    SUM(amount) AS customer_total,
    RANK() OVER w_spending AS spending_rank
FROM lesson_orders
GROUP BY customer_id
WINDOW w_spending AS (
    ORDER BY SUM(amount) DESC
)
ORDER BY spending_rank, customer_id;
```

Result:

| customer_id | customer_total | spending_rank |
| ---: | ---: | ---: |
| 1 | 500 | 1 |
| 2 | 500 | 1 |
| 3 | 200 | 3 |

### 17.1. Two Distinct Evaluation Levels

- `GROUP BY customer_id`: collapses eight orders into **three customer rows**.
- `SUM(amount)`: computes totals at the customer level.
- `RANK() OVER w_spending`: ranks the **three grouped rows** by `SUM(amount)`.
- `WINDOW w_spending AS (ORDER BY SUM(amount) DESC)`: names the ordering used by the ranking function at the grouped level.

The window operates on **the rows remaining after grouping/HAVING**, rather than going back to rank the eight raw source orders.

### 17.2. CTEs Avoid Repeating Aggregate Expressions

If you want to name `customer_total` and reference it inside the window specification, use a CTE:

```sql
WITH totals AS (
    SELECT
        customer_id,
        SUM(amount) AS customer_total
    FROM lesson_orders
    GROUP BY customer_id
)
SELECT
    customer_id,
    customer_total,
    RANK() OVER w_spending AS spending_rank
FROM totals
WINDOW w_spending AS (
    ORDER BY customer_total DESC
)
ORDER BY spending_rank, customer_id;
```

`customer_total` is a column **output by the `totals` CTE**, so referencing it in the outer query's window is valid.

Conversely, an alias created in the **same-level `SELECT` list** generally cannot be referenced directly inside `WINDOW (...)` at that same level in PostgreSQL. If you hit an unrecognized alias error, move the expression into a CTE or derived table and place the window in the outer query.

## 18. Filtering Data Before the Window vs. Filtering Window Results

Goal: inspect only `PAID` orders and compute each customer's `PAID` total.

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    amount,
    SUM(amount) OVER w_customer AS paid_total
FROM lesson_orders
WHERE order_status = 'PAID'
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

The result contains only `PAID` orders. Customer totals are:

- Customer 1: `300`.
- Customer 2: `400`.
- Customer 3: `150`.

### 18.1. WHERE Runs Before Window Semantics

`WHERE order_status = 'PAID'` filters rows **before** the window receives its input set. Thus `SUM(amount) OVER w_customer` in this query only sums paid orders.

If you want to **keep NEW orders as well** while showing each customer's PAID total, do not filter them out with `WHERE` like this.

### 18.2. Keeping All Orders While Computing a Conditional Window Sum

In PostgreSQL:

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    amount,
    SUM(amount) FILTER (
        WHERE order_status = 'PAID'
    ) OVER w_customer AS paid_total
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

The result **retains all eight rows**, with `paid_total` equal to `300`, `400`, and `150` for each customer respectively.

A more portable approach:

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    amount,
    SUM(
        CASE
            WHEN order_status = 'PAID' THEN amount
            ELSE 0
        END
    ) OVER w_customer AS paid_total
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

`FILTER` on window aggregates is not supported as widely across DBMSs as in PostgreSQL. Using `SUM(CASE ...)` is preferable when portability is needed.

### 18.3. Named Windows Do Not Remember Filtered-Out Rows

`WINDOW w_customer AS (PARTITION BY customer_id)` only defines how to partition **the current row set**. It does not snapshot all customer orders prior to `WHERE`, nor does it allow a window to "reach past" a same-level filter to see excluded rows.

If you need datasets with different filtering scopes, structure them with appropriate CTEs/subqueries or conditional aggregation.

## 19. Filtering Top N by a Named Window: Use a CTE

Window functions cannot be referenced directly in a same-level `WHERE` clause in PostgreSQL:

```sql
-- Invalid in PostgreSQL.
SELECT order_id, customer_id
FROM lesson_orders
WHERE ROW_NUMBER() OVER w_amount = 1
WINDOW w_amount AS (
    PARTITION BY customer_id
    ORDER BY amount DESC, order_id ASC
);
```

Compute it in a CTE instead:

```sql
WITH ranked AS (
    SELECT
        order_id,
        customer_id,
        amount,
        ROW_NUMBER() OVER w_amount AS rn
    FROM lesson_orders
    WINDOW w_amount AS (
        PARTITION BY customer_id
        ORDER BY amount DESC, order_id ASC
    )
)
SELECT
    customer_id,
    order_id,
    amount
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

Result:

| customer_id | order_id | amount |
| ---: | ---: | ---: |
| 1 | 202 | 200 |
| 2 | 204 | 300 |
| 3 | 207 | 150 |

**Key distinction:**

- `WINDOW` defines the ordering used for `ROW_NUMBER`.
- The `ranked` CTE materializes **`rn` as an actual column in the intermediate result**.
- The outer query `WHERE rn = 1` filters **the column value computed in the previous step**.

### 19.1. Does a WINDOW Name Escape Outside a CTE?

No. The name `w_amount` exists **only within the SELECT block where it is declared**. In the outer query, you can use the `rn` column exposed by the CTE, but **you cannot automatically use `OVER w_amount`** unless you re-declare the named window in the outer query itself.

Mental model:

```text
SELECT block inside CTE:
    WINDOW w_amount AS (...)
    ROW_NUMBER() OVER w_amount AS rn
             |
             v
Outer SELECT block:
    uses rn as a CTE column
    does not automatically inherit the name w_amount
```

This is a key difference from a view or stored table: a named window is a **SQL-query-scoped specification name**, not a database-wide object.

## 20. WINDOW in Subqueries and Name Scoping

Every `SELECT` block has its own scope for window names.

Example:

```sql
SELECT
    x.customer_id,
    x.order_id,
    x.customer_total
FROM (
    SELECT
        customer_id,
        order_id,
        SUM(amount) OVER w_customer AS customer_total
    FROM lesson_orders
    WINDOW w_customer AS (
        PARTITION BY customer_id
    )
) AS x
ORDER BY x.customer_id, x.order_id;
```

The outer query only sees the **columns returned by subquery `x`**. It cannot see `w_customer`.

### 20.1. Can the Same Name Be Reused in Another SELECT Block?

You can declare the same window name in two independent SELECT blocks because names resolve within **each block's own scope**. However, that does not mean the two definitions are linked or kept synchronized.

When multiple SQL queries need the exact same specification, the solution is usually managed **SQL code** reuse or creating an appropriate view for the completed calculation. `WINDOW` does not create a shared "window object" accessible from arbitrary statements.

### 20.2. A Named Window Cannot Be Used as a JOIN Relation Source

A statement like:

```sql
SELECT *
FROM lesson_orders AS o
JOIN w_customer AS w ON ...;
```

is meaningless if `w_customer` is merely a name declared in a `WINDOW` clause. To join data, use a table, derived table, CTE, view, or other valid relational source.

## 21. Using Named Windows in the Final Query ORDER BY

In PostgreSQL, window functions are permitted in `SELECT` and in `ORDER BY` where valid. You can compute a rank using a named window and sort the output by its alias:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    ROW_NUMBER() OVER w_amount AS amount_position
FROM lesson_orders
WINDOW w_amount AS (
    PARTITION BY customer_id
    ORDER BY amount DESC, order_id ASC
)
ORDER BY customer_id, amount_position;
```

Each customer's rows appear in `amount_position = 1, 2, ...` order.

### 21.1. Distinguishing Three Kinds of "Sorting"

A single analytical SQL query can involve:

1. `ORDER BY` inside `w_amount`: **logical** ordering to determine `ROW_NUMBER`.
2. `ORDER BY` inside **another window**: establishing a different calculation order, such as chronological order.
3. Outermost `ORDER BY`: sorting the **output rows returned to the caller**.

`WINDOW` does not automatically turn a window's `ORDER BY` into the sort order of the final result set. Without a final `ORDER BY`, visible output row order can vary depending on the execution plan.

### 21.2. Do Not Rely on a Later-Defined SELECT Alias Inside an Earlier Window

For instance, if you compute a formula:

```sql
amount * 1.1 AS adjusted_amount
```

and write `ORDER BY adjusted_amount` inside a named window in the same SELECT, PostgreSQL typically rejects referencing the alias `adjusted_amount` in that scope. Instead, you can:

- Repeat the expression `amount * 1.1` inside the window specification.
- Or compute the formula inside a CTE first so `adjusted_amount` becomes an input column to the outer SELECT.

A CTE is usually cleaner when the formula is long and reused in several places.

## 22. Named WINDOWS and Frame-Dependent Functions

Not all window functions use frames in the same way.

| Function Group | Examples | How Does the Frame Matter? |
| --- | --- | --- |
| Window aggregate | `SUM`, `AVG`, `COUNT`, `MIN`, `MAX` | The frame determines which rows are aggregated, when a frame applies. |
| Navigation/value | `FIRST_VALUE`, `LAST_VALUE`, `NTH_VALUE` | Often frame-dependent; default frames can produce surprising results. |
| Offset | `LAG`, `LEAD` | Driven by partition and ordering; does not use frames like `SUM`. |
| Ranking | `ROW_NUMBER`, `RANK`, `DENSE_RANK` | Driven primarily by partition and ordering; frames do not govern ranking the way running totals work. |

This is why you **should not put a frame into a general-purpose named window shared by all functions** unless you do so intentionally.

### 22.1. Practical Design Uses a Frameless Base Window

```sql
WINDOW
    w_customer AS (
        PARTITION BY customer_id
    ),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    ),
    w_running AS (
        w_time ROWS BETWEEN UNBOUNDED PRECEDING
                        AND CURRENT ROW
    ),
    w_entire AS (
        w_time ROWS BETWEEN UNBOUNDED PRECEDING
                        AND UNBOUNDED FOLLOWING
    )
```

Usage:

- `LAG(amount) OVER w_time`.
- `ROW_NUMBER() OVER w_time`.
- `SUM(amount) OVER w_running`.
- `LAST_VALUE(order_id) OVER w_entire`.
- `SUM(amount) OVER w_customer` for unordered customer totals.

Each name captures the **exact level of specification** required by its formula.

## 23. WINDOW and NULL

The `WINDOW` clause only organizes the specification. All `NULL` semantics of window functions behave identically to writing `OVER (...)` inline.

### 23.1. NULL in PARTITION BY

If a partitioning column allows `NULL`, rows with `NULL` in that column are grouped together into one partition for windowing purposes according to `PARTITION BY` semantics.

Hypothetical example with an `optional_orders` table having a nullable `customer_id`:

```sql
SELECT
    order_id,
    customer_id,
    COUNT(*) OVER w_customer AS count_in_partition
FROM optional_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
);
```

Orders where `customer_id IS NULL` are counted in the same partition. This differs from `customer_id = NULL` in `WHERE`, which does not evaluate to `TRUE`.

### 23.2. NULL in ORDER BY

When sorting by a nullable column, `NULL` placement can vary across DBMSs or according to `NULLS FIRST/LAST` options.

In PostgreSQL:

```sql
WINDOW w_sort AS (
    PARTITION BY customer_id
    ORDER BY ordered_at ASC NULLS LAST, order_id ASC
)
```

If business logic wants orders missing a timestamp to appear last, state the rule explicitly. On DBMSs that do not support `NULLS LAST` with that syntax, you can use a `CASE` expression in `ORDER BY` or the dialect's equivalent syntax.

### 23.3. NULL in Window Aggregates

`SUM(amount) OVER w_customer` typically ignores `amount IS NULL` values. `COUNT(amount)` counts non-NULL `amount` values, whereas `COUNT(*)` counts all rows in the frame/partition.

If all relevant values are NULL, `SUM` can return NULL. Naming the window does not make `SUM` automatically return 0. If business logic requires 0, wrap it with `COALESCE` where appropriate.

## 24. Named WINDOW Does Not Replace GROUP BY or Subqueries

A common misconception:

> "Once I declare `WINDOW w_customer AS (PARTITION BY customer_id)`, I no longer need `GROUP BY customer_id`."

This is **false** when the requirement asks for **one row per customer**.

### 24.1. GROUP BY Returns Group-Level Rows

```sql
SELECT
    customer_id,
    SUM(amount) AS customer_total
FROM lesson_orders
GROUP BY customer_id
ORDER BY customer_id;
```

Returns **3 rows**: `(1,500)`, `(2,500)`, `(3,200)`.

### 24.2. WINDOW Preserves Detail-Level Rows

```sql
SELECT
    order_id,
    customer_id,
    SUM(amount) OVER w_customer AS customer_total
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

Returns **8 rows** — every order is preserved.

### 24.3. Subqueries and CTEs Can Combine with WINDOW

```sql
WITH totals AS (
    SELECT customer_id, SUM(amount) AS customer_total
    FROM lesson_orders
    GROUP BY customer_id
)
SELECT
    customer_id,
    customer_total,
    RANK() OVER w_spending AS spending_rank
FROM totals
WINDOW w_spending AS (
    ORDER BY customer_total DESC
)
ORDER BY spending_rank, customer_id;
```

Returns **3 customer rows**, ranked by total amount. Here:

- The CTE names the customer-level totals set.
- `GROUP BY` performs the aggregation.
- `WINDOW` names the ordering used by `RANK`.

These tools **work together**, rather than replacing one another 1-to-1.

## 25. Does WINDOW Make Queries Faster?

**You cannot assume a speedup merely from naming a window.** These two SQL statements:

```sql
SUM(amount) OVER (PARTITION BY customer_id)
COUNT(*) OVER (PARTITION BY customer_id)
```

and:

```sql
SUM(amount) OVER w_customer
COUNT(*) OVER w_customer
WINDOW w_customer AS (PARTITION BY customer_id)
```

describe the same two calculations over the same specification. Switching from **repeated inline specs** to a **named spec** primarily improves **readability, consistency against logic drift, and maintainability**.

### 25.1. Optimizers Can Recognize Identical Windows

Many DBMSs can optimize window functions with compatible specifications, such as sharing a single sort pass. Naming a window makes shared specs obvious to human readers, but it is not a promise that the engine scans the data only once.

If two window functions have:

- Different partition keys.
- Different sort keys.
- Different frames.
- Different input filters or grouping levels.

their physical costs can differ significantly; sharing a name cannot force inherently different computations to become identical.

### 25.2. Inspect the Execution Plan Instead of Guessing

In PostgreSQL:

```sql
EXPLAIN
SELECT
    order_id,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_time AS chronological_number
FROM lesson_orders
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    );
```

The plan shows how the engine chooses sorts, window aggregation nodes, and other steps in the current environment. For complex queries, you can use `EXPLAIN ANALYZE` in a safe environment to inspect runtime metrics; note that it **actually executes the SQL query**.

### 25.3. When Should You Optimize the Query Rather Than Just Renaming Windows?

If window calculations over millions of orders run slowly, check:

- Indexes on filter, partition, and sort keys.
- Whether you are selecting **too many rows or columns**.
- Whether a one-to-many `JOIN` is multiplying rows before the window runs.
- Whether multiple windows require incompatible `ORDER BY` keys.
- Whether valid source filtering can happen earlier.
- Which frames are used and whether they cause heavy computation.
- Whether a customer-level aggregate can be computed before joining.

`WINDOW` helps **organize** calculations; it does not replace data design and execution plan tuning.

## 26. Support Across SQL DBMSs

The `WINDOW` clause and **named windows** syntax are not available across every engine or every version.

| DBMS | Notable Support Status | Usage Guidance |
| --- | --- | --- |
| **PostgreSQL** | Supports `WINDOW ... AS (...)`, `OVER window_name`, and named window extension with specific rules | Primary environment for this lesson's examples |
| **MySQL 8.0+** | Supports window functions and named windows via `WINDOW`; check version docs for inheritance/extension limits | Can use `WINDOW w AS (...)`; verify specific extension syntax |
| **SQLite 3.25.0+** | Supports window functions and `WINDOW`; also supports *window chaining* with restrictions | Supports naming and valid base-spec inheritance |
| **SQL Server 2022 (16.x)+** | Supports `WINDOW` clause; requires an appropriate database compatibility level, typically **160 or higher** | Do not rely on named windows as a built-in feature on SQL Server 2019 or older |
| **Oracle Database** | Long-standing support for analytic/window functions; **named `WINDOW` clause support varies by release** | On versions without support, repeat `OVER (...)` or restructure the query |
| **Other systems** | May support `QUALIFY`, `WINDOW`, various chaining rules, or other limits | Consult the documentation for your exact DBMS and release |

**Key takeaway:** Having `ROW_NUMBER() OVER (...)` **does not automatically imply** that the DBMS also supports `WINDOW w AS (...)`. These are two related feature levels that do not overlap completely.

### 26.1. PostgreSQL

Standard example for this lesson:

```sql
SELECT
    order_id,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_order AS rn
FROM lesson_orders
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_order AS (
        w_customer ORDER BY ordered_at, order_id
    )
ORDER BY order_id;
```

PostgreSQL lets named windows be referenced directly or used as bases under the rules described above, particularly regarding `PARTITION BY`, `ORDER BY`, and frames.

### 26.2. MySQL 8.0+

MySQL 8.0 supports similar syntax:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_amount AS amount_position
FROM lesson_orders
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_amount AS (
        w_customer ORDER BY amount DESC, order_id ASC
    )
ORDER BY customer_id, amount_position;
```

If running on MySQL older than 8.0, verify window function support; you cannot simply rewrite `WINDOW` into another clause to get full window function support if the engine itself lacks `OVER`.

### 26.3. SQLite

SQLite supports named windows:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_time AS sequence_number
FROM lesson_orders
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    )
ORDER BY customer_id, sequence_number;
```

SQLite supports **window chaining**, but the base window in an inheritance chain must not contain a frame if the derived definition adds one; nor may a new `PARTITION BY` be introduced in the extension when chaining rules require reusing the base partitioning.

A window name is **not an object stored in the SQLite database**; it exists only for the duration of the running SQL query.

### 26.4. SQL Server 2022 and Later

SQL Server 2022 (16.x) added the `WINDOW` clause. Check the **database compatibility level** — typically **160 or higher** is required for this feature.

T-SQL example on a supported environment:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_time AS chronological_number
FROM dbo.lesson_orders
WINDOW
    w_customer AS (
        PARTITION BY customer_id
    ),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    )
ORDER BY customer_id, chronological_number;
```

On SQL Server 2019 or databases without the required compatibility level enabled, the `WINDOW` clause can be invalid even though `ROW_NUMBER() OVER (...)` works fine.

On older versions, use the **inline specification inside each `OVER (...)`** pattern shown in section 27.

### 26.5. Oracle Database and Systems with Varying Support

Many Oracle releases include full **analytic functions** such as `ROW_NUMBER`, `RANK`, `LAG`, and `SUM(...) OVER (...)`, but you should not assume every Oracle version supports the exact `WINDOW window_name AS (...)` clause.

Queries using inline `OVER (...)` directly tend to be more portable across older Oracle releases and other DBMSs that support window functions without named windows.

If your target environment supports named windows in a newer release, consult the official documentation for that exact **version/release** to confirm syntax and inheritance limits.

## 27. Writing Equivalent Queries When a DBMS Lacks WINDOW Support

Suppose you need customer total amount and chronological order sequence.

**Version using named windows:**

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_time AS chronological_number
FROM lesson_orders
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    )
ORDER BY customer_id, order_id;
```

**Version without needing the WINDOW clause:**

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    ) AS chronological_number
FROM lesson_orders
ORDER BY customer_id, order_id;
```

Both statements express the exact same semantics on DBMSs that support the corresponding functions and `OVER` syntax.

### 27.1. What Changes?

Only **how the specification is organized**:

- The first version uses the names `w_customer`, `w_time`.
- The second version writes `PARTITION BY` and `ORDER BY` directly inside each `OVER (...)`.

No temporary tables are needed, no data changes are needed, and there is no need to emulate a named window with a `JOIN`.

### 27.2. What If an Expression Is Very Long?

If you have to repeat an intermediate column formula across multiple window specifications, you can create a CTE holding that formula and reference it in the outer windows:

```sql
WITH normalized AS (
    SELECT
        order_id,
        customer_id,
        ordered_at,
        amount,
        CASE
            WHEN order_status = 'PAID' THEN amount
            ELSE 0
        END AS paid_amount
    FROM lesson_orders
)
SELECT
    order_id,
    customer_id,
    SUM(paid_amount) OVER (
        PARTITION BY customer_id
    ) AS paid_total,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    ) AS chronological_number
FROM normalized
ORDER BY customer_id, chronological_number;
```

A CTE lets you name **computed values**, while a named window lets you name **partition/order/frame specifications**. They solve two different problems.

## 28. Common Syntax and Logic Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using `WINDOW` as a table in `FROM` | A window name is only a specification, not a relation | Use a table, CTE, derived table, or view |
| Placing `WINDOW` before `WHERE` or after the outermost `ORDER BY` | Invalid clause position in PostgreSQL syntax | Place after `HAVING`/`GROUP BY` (if present) and before the final `ORDER BY` |
| Writing `OVER WINDOW w AS (...)` | Declaration placed in the wrong position | Write `OVER w` and declare `WINDOW w AS (...)` |
| Using an undeclared `w` inside a SELECT block | Window names are block-scoped | Declare `WINDOW w AS (...)` in the same block |
| Trying to reuse a CTE's `WINDOW` name in the outer query | A CTE exports columns, not window names | Re-declare `WINDOW` or expose the computed column |
| Attempting to add `PARTITION BY` onto a base that already partitions | Named window extension restriction | Create an independent window |
| Attempting to add `ORDER BY` onto an already ordered base | Cannot override ordering via inheritance that way | Derive two sorting branches from a partition-only base |
| Attempting to change the frame of a window that already has a frame | Inheritance and copying restriction | Inherit from a **frameless** base |
| Using `OVER (w)` on a base that has a frame in PostgreSQL | Not strictly equivalent to direct reference | Use `OVER w` |
| Using `SUM(amount) OVER w_ordered` expecting full-partition totals | Ordered windows with default frames typically compute running totals | Use an unordered window or a full-partition frame |
| Sharing an ID-ordered window between `ROW_NUMBER` and `RANK` while expecting ties by amount | A unique ID breaks peer groups | Use a window with ID for `ROW_NUMBER`, and an amount-only window for `RANK` |
| Assuming `ORDER BY` inside `WINDOW` controls output display order | It controls window calculation order | Add an outermost `ORDER BY` to the SQL query |
| Using a window function inside a same-level `WHERE` in PostgreSQL | `WHERE` is logically evaluated before windows | Use a CTE/derived table and filter in the outer query |
| Referencing a same-level SELECT alias inside `WINDOW` | The alias is not in scope there | Move the expression into a CTE/derived table |
| Using `WINDOW` on older SQL Server versions | Not supported in every version | Use `OVER (...)` inline or upgrade compatibility/environment |
| Treating `WINDOW` as a mandatory optimization switch | Does not guarantee a better execution plan | Use it for clarity, and measure with `EXPLAIN` when needed |

## 29. Practice Exercises with Solutions

All exercises below use `lesson_orders` from section 2 and PostgreSQL syntax.

### Exercise 1. Name a Customer Partition

**Requirement:** Display each order along with the customer's total amount and order count without repeating `PARTITION BY customer_id`.

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER w_customer AS customer_total,
    COUNT(*) OVER w_customer AS order_count
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

**Solution:** eight rows; customer 1 total/count is `500/3`, customer 2 is `500/3`, customer 3 is `200/2`.

### Exercise 2. Name a Chronological Ordering Window

**Requirement:** Number each customer's orders in ascending chronological order; if timestamps match, lower `order_id` comes first.

```sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER w_time AS chronological_number
FROM lesson_orders
WINDOW w_time AS (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
)
ORDER BY customer_id, chronological_number;
```

**Solution:** customer 1 has `201 → 1`, `202 → 2`, `203 → 3`; customer 2 has `204 → 1`, `205 → 2`, `206 → 3`; customer 3 has `207 → 1`, `208 → 2`.

### Exercise 3. Share a Window Between LAG and LEAD

```sql
SELECT
    order_id,
    customer_id,
    LAG(order_id) OVER w_time AS previous_id,
    LEAD(order_id) OVER w_time AS next_id
FROM lesson_orders
WINDOW w_time AS (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
)
ORDER BY customer_id, ordered_at, order_id;
```

**Solution:** for customer 1, `201` has previous `NULL`/next `202`; `202` has previous `201`/next `203`; `203` has previous `202`/next `NULL`.

### Exercise 4. Inherit a Partition Window to Add Ordering

```sql
SELECT
    order_id,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_time AS rn
FROM lesson_orders
WINDOW
    w_customer AS (
        PARTITION BY customer_id
    ),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    )
ORDER BY customer_id, rn;
```

**Solution:** `w_time` inherits `PARTITION BY customer_id` and adds `ORDER BY`. `SUM` uses `w_customer`, so it gives the **full customer total**, not a running total.

### Exercise 5. Specify a Running Total Frame

```sql
SELECT
    customer_id,
    order_id,
    amount,
    SUM(amount) OVER w_running AS running_total
FROM lesson_orders
WINDOW
    w_time AS (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    ),
    w_running AS (
        w_time ROWS BETWEEN UNBOUNDED PRECEDING
                        AND CURRENT ROW
    )
ORDER BY customer_id, ordered_at, order_id;
```

**Solution:** customer 1 has running totals `100, 300, 500`; customer 2 has `300, 400, 500`; customer 3 has `150, 200`.

### Exercise 6. Spot the Difference Between RANGE and ROWS

```sql
SELECT
    order_id,
    SUM(amount) OVER w_time_only AS running_total
FROM lesson_orders
WHERE customer_id = 1
WINDOW w_time_only AS (
    ORDER BY ordered_at
)
ORDER BY ordered_at, order_id;
```

**Question:** Why does order `202` already show `500`?

**Solution:** `202` and `203` are peers because they share `ordered_at`. With the default `RANGE` frame in PostgreSQL, the sum at that timestamp includes both orders. To get a per-order running total `100,300,500`, use `ROWS` with a deterministic ordering such as adding `order_id`.

### Exercise 7. Inherit to Create Two Different Frames

**Requirement:** One window computes a running total, and one computes the full-partition total despite ordering.

```sql
SELECT
    order_id,
    customer_id,
    SUM(amount) OVER w_running AS running_total,
    SUM(amount) OVER w_full AS full_total
FROM lesson_orders
WINDOW
    w_time AS (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    ),
    w_running AS (
        w_time ROWS BETWEEN UNBOUNDED PRECEDING
                        AND CURRENT ROW
    ),
    w_full AS (
        w_time ROWS BETWEEN UNBOUNDED PRECEDING
                        AND UNBOUNDED FOLLOWING
    )
ORDER BY customer_id, ordered_at, order_id;
```

**Solution:** customer 1 has `running_total = 100,300,500` while `full_total = 500` on every order. Customer 2 has `300,400,500` and total `500`; customer 3 has `150,200` and total `200`.

### Exercise 8. Preserve Ties by Amount

**Requirement:** `ROW_NUMBER` must be deterministic by order ID; `RANK` must tie when amounts are equal.

```sql
SELECT
    customer_id,
    order_id,
    amount,
    ROW_NUMBER() OVER w_unique AS rn,
    RANK() OVER w_peers AS amount_rank
FROM lesson_orders
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_unique AS (
        w_customer ORDER BY amount DESC, order_id ASC
    ),
    w_peers AS (
        w_customer ORDER BY amount DESC
    )
ORDER BY customer_id, amount DESC, order_id;
```

**Solution:** customer 1 has `rn = 1,2,3` and `amount_rank = 1,1,3` across orders `202,203,201`.

### Exercise 9. Filter the Largest Order per Customer

```sql
WITH ranked AS (
    SELECT
        order_id,
        customer_id,
        amount,
        ROW_NUMBER() OVER w_amount AS rn
    FROM lesson_orders
    WINDOW w_amount AS (
        PARTITION BY customer_id
        ORDER BY amount DESC, order_id ASC
    )
)
SELECT customer_id, order_id, amount
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

**Solution:** customer 1 → order `202` amount `200`; customer 2 → order `204` amount `300`; customer 3 → order `207` amount `150`.

### Exercise 10. Why Cannot a Same-SELECT Alias Be Used Inside WINDOW?

Idea:

```sql
-- Invalid as intended in PostgreSQL:
SELECT
    amount * 1.1 AS adjusted_amount,
    RANK() OVER w_adjusted AS adjusted_rank
FROM lesson_orders
WINDOW w_adjusted AS (
    ORDER BY adjusted_amount DESC
);
```

**Hint for fixing with a CTE:**

```sql
WITH adjusted AS (
    SELECT
        order_id,
        customer_id,
        amount * 1.1 AS adjusted_amount
    FROM lesson_orders
)
SELECT
    order_id,
    adjusted_amount,
    RANK() OVER w_adjusted AS adjusted_rank
FROM adjusted
WINDOW w_adjusted AS (
    ORDER BY adjusted_amount DESC
)
ORDER BY adjusted_rank, order_id;
```

**Solution:** `adjusted_amount` is an **input column** to the outer query, so referencing it in that level's window definition is allowed.

### Exercise 11. Does WINDOW Change the Row Count?

```sql
SELECT
    order_id,
    customer_id,
    SUM(amount) OVER w_customer AS customer_total
FROM lesson_orders
WINDOW w_customer AS (PARTITION BY customer_id);
```

**Solution:** still **8 rows**. To get one row per customer:

```sql
SELECT customer_id, SUM(amount) AS customer_total
FROM lesson_orders
GROUP BY customer_id
ORDER BY customer_id;
```

which returns **3 rows**. `WINDOW` is a way to name windows, not an aggregation clause that collapses groups into one row each.

### Exercise 12. No WINDOW Support: How to Rewrite?

Rewrite:

```sql
SELECT
    order_id,
    SUM(amount) OVER w_customer AS customer_total,
    ROW_NUMBER() OVER w_time AS rn
FROM lesson_orders
WINDOW
    w_customer AS (PARTITION BY customer_id),
    w_time AS (
        w_customer ORDER BY ordered_at, order_id
    );
```

into:

```sql
SELECT
    order_id,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    ) AS rn
FROM lesson_orders;
```

**Solution:** the computed values are equivalent. If a deterministic display order is needed, add a final `ORDER BY` to **both** versions.

### Exercise 13. Rank Customers by Total Spending

```sql
WITH customer_totals AS (
    SELECT
        customer_id,
        SUM(amount) AS total_amount
    FROM lesson_orders
    GROUP BY customer_id
)
SELECT
    customer_id,
    total_amount,
    RANK() OVER w_total AS spending_rank
FROM customer_totals
WINDOW w_total AS (
    ORDER BY total_amount DESC
)
ORDER BY spending_rank, customer_id;
```

**Solution:** customers 1 and 2 tie with total `500` at rank 1; customer 3 has total `200`, rank 3.

### Exercise 14. Compute PAID Total While Keeping NEW Orders

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    SUM(
        CASE
            WHEN order_status = 'PAID' THEN amount
            ELSE 0
        END
    ) OVER w_customer AS paid_total
FROM lesson_orders
WINDOW w_customer AS (
    PARTITION BY customer_id
)
ORDER BY customer_id, order_id;
```

**Solution:** all eight orders appear; `paid_total` is `300`, `400`, or `150` per customer. If you add `WHERE order_status='PAID'`, the `NEW` orders are **excluded from the result**, which fails the requirement.

## 30. Workflow for Using WINDOW in Real Queries

When a SQL query has multiple window functions, follow these steps:

1. **Determine the output granularity:** one row per order or per customer? If grouping is needed, use `GROUP BY`/CTE at the right stage.
2. **List the window calculations:** customer total, order count, rank, running total, previous row value.
3. **Factor out specification parts:** which partitions are shared, which orderings are shared, and which frames differ?
4. **Choose semantic names:** `w_customer`, `w_time`, `w_running`, `w_full` instead of `w1`, `w2`.
5. **Share a frameless base** whenever you need multiple ordering or frame variants.
6. **Respect inheritance rules:** do not override a base window's `PARTITION BY`, `ORDER BY`, or frame when the DBMS disallows it.
7. **Remember that ORDER BY affects window SUM/AVG:** verify running totals versus full-partition totals.
8. **Distinguish peer rows:** `RANK` may need ties by amount, whereas `ROW_NUMBER` needs a tie-breaker key for determinism.
9. **Compute in a CTE if filtering on window results:** same-level `WHERE` cannot directly use window functions in PostgreSQL.
10. **Keep track of name scope:** a named window exists only in its `SELECT` block; it is not a persisted object.
11. **Check dialect and version:** `OVER` support does not imply `WINDOW` support; SQL Server 2022 requires the right compatibility level.
12. **Measure performance when needed:** naming improves maintainability; it does not replace indexing and query plan tuning.

**Key takeaway:** `WINDOW name AS (...)` is a way to **name a window specification** when supported by the DBMS. Use `OVER name` for a direct reference; use `OVER (name ...)` or derived named windows when extending a base where permitted by the DBMS. Named windows make SQL concise, consistent, and easier to extend, yet they **do not create new data, do not change row counts, do not replace `GROUP BY`, and do not automatically optimize performance**. Understanding the exact **partition, ordering, frame, and name scope** of each calculation remains what matters most.
