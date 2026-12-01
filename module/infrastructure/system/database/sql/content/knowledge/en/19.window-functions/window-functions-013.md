# Getting the Top Rows per Group with Deterministic Ordering

In SQL reporting, many requirements do not ask for "the first 10 rows of the entire table," but rather **the top one or top few rows within *each group***: each customer's latest order, the three best-selling products in each category, the highest-value transaction per account, or the two most recent articles per author.

The difficulty is not only partitioning into groups, but answering: **what defines "top", and what happens when two rows share the same sort criteria?** If you only write `ORDER BY created_at DESC`, two records sharing the same timestamp can swap positions across executions. A query that looks right on small data can pick different rows once indexes, execution plans, or row counts change.

**Window functions** are the ideal SQL tool for solving this problem. With `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)`, you number rows **independently inside each group** and then pick row 1 or rows 1 through N. When you want to retain **all tied rows**, you can use `RANK` or `DENSE_RANK` depending on the ranking definition the business needs.

This lesson uses PostgreSQL as the primary hands-on environment, provides a self-contained dataset, explains *deterministic ordering*, group boundaries, `NULL` handling, the difference between filtering before vs. after ranking, preserving empty groups, and dialect options across SQL Server, MySQL, SQLite, Oracle, and PostgreSQL.

## 1. What Does "Top Rows per Group" Mean?

Before writing SQL, define **three elements**:

1. **What is the group?** For example, each `customer_id` is a group, or each `(department_id, year)` pair is a group.
2. **What is the priority ordering?** Latest by `ordered_at`, largest by `amount`, `PAID` status prioritized first, or a combination of criteria?
3. **How should ties be handled?** Pick strictly **one** row using a tie-breaker key, or return **all** rows sharing the top priority?

| Question | Group Definition | "Top" Criterion | Rows per Group |
|---|---|---|---|
| Each customer's latest order | One `customer_id` | Timestamp descending | At most 1 |
| Each customer's three latest orders | One `customer_id` | Timestamp descending, ID tie-breaker | At most 3 |
| All orders sharing the latest timestamp | One `customer_id` | Timestamp descending only | May be more than 1 |
| Each customer's highest-value order | One `customer_id` | Amount descending | At most 1, or all tied amounts |
| Top two best-selling products per category per month | One category × month pair | Total quantity descending | At most 2, or more if keeping ties |

Do not confuse **"top row per group"** with **"top row across the entire table"**. This query:

```sql
SELECT *
FROM orders_demo
ORDER BY ordered_at DESC, order_id DESC
LIMIT 1;
```

returns only **the single latest order in the entire table**, not the latest order for **each customer**.

### 1.1. Output Granularity

If the orders table has multiple rows per customer, the unfiltered table has **one-row-per-order** granularity. After selecting `ROW_NUMBER = 1` per customer, the output granularity becomes **at most one row per customer who has orders**. With `ROW_NUMBER <= 2`, the output has **at most two rows per customer**.

The phrase **"at most"** matters: a customer with only one order cannot produce two rows; a customer with zero orders will not appear at all if the query starts from the orders table. To make **every customer appear** even without orders, you need an appropriate join starting from the customers table.

## 2. Sample Dataset: Customers and Orders with Matching Timestamps

The examples run on **PostgreSQL**. Create them in a dedicated practice database; never run create/delete/update commands against production data.

### 2.1. Defining Both Tables

```sql
CREATE TABLE customers_demo (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(50) NOT NULL
);

CREATE TABLE orders_demo (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers_demo(customer_id),
    ordered_at TIMESTAMP NOT NULL,
    amount NUMERIC(12, 2),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);
```

`order_id` is the primary key, so it **cannot repeat** across two orders. `ordered_at` is simply the recorded timestamp and may **repeat within the same customer**. `amount` is intentionally nullable to illustrate unknown amounts. `status` has three states.

### 2.2. Inserting Deterministic Sample Data

```sql
INSERT INTO customers_demo (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung'),
    (5, 'Em'),
    (6, 'Giang');

INSERT INTO orders_demo
    (order_id, customer_id, ordered_at, amount, status)
VALUES
    (101, 1, TIMESTAMP '2025-02-10 09:00:00', 120000.00, 'PAID'),
    (102, 1, TIMESTAMP '2025-02-12 10:00:00',  90000.00, 'PAID'),
    (103, 1, TIMESTAMP '2025-02-12 10:00:00', 150000.00, 'PAID'),
    (104, 2, TIMESTAMP '2025-01-21 09:00:00', 200000.00, 'PAID'),
    (105, 2, TIMESTAMP '2025-02-15 16:00:00',  50000.00, 'NEW'),
    (106, 2, TIMESTAMP '2025-02-15 16:00:00',  50000.00, 'PAID'),
    (107, 3, TIMESTAMP '2025-02-20 14:00:00',  80000.00, 'PAID'),
    (108, 3, TIMESTAMP '2025-02-19 08:30:00', 110000.00, 'PAID'),
    (109, 3, TIMESTAMP '2025-02-20 14:00:00',  80000.00, 'CANCELLED'),
    (110, 4, TIMESTAMP '2025-02-01 12:00:00',  70000.00, 'NEW'),
    (111, 4, TIMESTAMP '2025-02-01 12:00:00',  70000.00, 'PAID'),
    (112, 5, TIMESTAMP '2025-02-22 11:00:00',       NULL, 'PAID'),
    (113, 5, TIMESTAMP '2025-02-23 08:00:00',  40000.00, 'NEW'),
    (114, 5, TIMESTAMP '2025-02-23 08:00:00',  40000.00, 'PAID');
```

The source tables contain **6 customers** and **14 orders**. Customer **Giang [6]** has no orders yet. Several customers have orders recorded **at the exact same second**: An has 102 and 103; Binh has 105 and 106; Chi has 107 and 109; Dung has 110 and 111; Em has 113 and 114.

### 2.3. Reference Data Table for Result Verification

| Customer | order_id | ordered_at | amount | status |
|---|---:|---|---:|---|
| An (1) | 101 | 2025-02-10 09:00 | 120,000 | PAID |
| An (1) | 102 | 2025-02-12 10:00 | 90,000 | PAID |
| An (1) | 103 | 2025-02-12 10:00 | 150,000 | PAID |
| Binh (2) | 104 | 2025-01-21 09:00 | 200,000 | PAID |
| Binh (2) | 105 | 2025-02-15 16:00 | 50,000 | NEW |
| Binh (2) | 106 | 2025-02-15 16:00 | 50,000 | PAID |
| Chi (3) | 107 | 2025-02-20 14:00 | 80,000 | PAID |
| Chi (3) | 108 | 2025-02-19 08:30 | 110,000 | PAID |
| Chi (3) | 109 | 2025-02-20 14:00 | 80,000 | CANCELLED |
| Dung (4) | 110 | 2025-02-01 12:00 | 70,000 | NEW |
| Dung (4) | 111 | 2025-02-01 12:00 | 70,000 | PAID |
| Em (5) | 112 | 2025-02-22 11:00 | `NULL` | PAID |
| Em (5) | 113 | 2025-02-23 08:00 | 40,000 | NEW |
| Em (5) | 114 | 2025-02-23 08:00 | 40,000 | PAID |

This design intentionally includes key edge cases:

- Tied timestamps to show why a **tie-breaker key** is needed in `ORDER BY`.
- Tied amounts to contrast `ROW_NUMBER`, `RANK`, and `DENSE_RANK`.
- An order with `amount = NULL` to practice sorting unknown values.
- A customer with zero orders to illustrate **empty groups**.
- Statuses `NEW`, `PAID`, and `CANCELLED` to distinguish filtering before vs. after taking the latest row.

## 3. ROW_NUMBER: Independent Row Numbering per Group

Core syntax:

```sql
ROW_NUMBER() OVER (
    PARTITION BY group_key
    ORDER BY criterion_1, criterion_2, ...
)
```

Where:

- `PARTITION BY customer_id` splits orders into **independent groups per customer**.
- `ORDER BY ordered_at DESC` places newer orders first **within each group**.
- `ROW_NUMBER()` assigns **1, 2, 3, ...** inside each group following the window order.
- `ORDER BY order_id DESC` can be appended as a **tie-breaker** when two orders share the same timestamp.

### 3.1. Viewing Row Numbers Across All Orders

```sql
SELECT
    o.customer_id,
    o.order_id,
    o.ordered_at,
    ROW_NUMBER() OVER (
        PARTITION BY o.customer_id
        ORDER BY o.ordered_at DESC, o.order_id DESC
    ) AS rn
FROM orders_demo AS o
ORDER BY o.customer_id, rn;
```

Result:

| customer_id | order_id | ordered_at | rn |
|---:|---:|---|---:|
| 1 | 103 | 2025-02-12 10:00 | 1 |
| 1 | 102 | 2025-02-12 10:00 | 2 |
| 1 | 101 | 2025-02-10 09:00 | 3 |
| 2 | 106 | 2025-02-15 16:00 | 1 |
| 2 | 105 | 2025-02-15 16:00 | 2 |
| 2 | 104 | 2025-01-21 09:00 | 3 |
| 3 | 109 | 2025-02-20 14:00 | 1 |
| 3 | 107 | 2025-02-20 14:00 | 2 |
| 3 | 108 | 2025-02-19 08:30 | 3 |
| 4 | 111 | 2025-02-01 12:00 | 1 |
| 4 | 110 | 2025-02-01 12:00 | 2 |
| 5 | 114 | 2025-02-23 08:00 | 1 |
| 5 | 113 | 2025-02-23 08:00 | 2 |
| 5 | 112 | 2025-02-22 11:00 | 3 |

**Customer 6 does not appear**, because `orders_demo` has no orders for that customer. When `PARTITION BY` divides the 14 input rows into groups, it never invents groups for keys absent from the input.

### 3.2. Why Does ROW_NUMBER Still Assign Distinct Numbers When Timestamps Tie?

Look at An's two orders:

```text
102 — 2025-02-12 10:00
103 — 2025-02-12 10:00
```

If the window `ORDER BY` only lists `ordered_at DESC`, both rows are **tied on timestamp**, yet `ROW_NUMBER` must still assign 1 to one row and 2 to the other. **SQL gives no guarantee which row gets which number** when rows tie across the entire `ORDER BY` list.

Once we add:

```sql
ORDER BY ordered_at DESC, order_id DESC
```

the two rows no longer tie because `order_id` is a unique primary key. Order **103** comes before **102**. As a result, filtering `rn = 1` follows a **deterministic rule**.

**"Deterministic" does not mean a larger ID was necessarily created later in the real world.** The ID is simply an agreed technical tie-breaker when timestamps match. If the business needs exact real-world event order, the source data must include a reliable sequence column or monotonic event sequence within the appropriate scope.

## 4. Fetching One Latest Row per Customer

To fetch **each customer's latest order**, number rows inside a CTE and then filter `rn = 1` **in the outer query**:

```sql
WITH ranked_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.ordered_at,
        o.amount,
        o.status,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
)
SELECT
    customer_id,
    order_id,
    ordered_at,
    amount,
    status
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id;
```

Result:

| customer_id | order_id | ordered_at | amount | status |
|---:|---:|---|---:|---|
| 1 | 103 | 2025-02-12 10:00 | 150,000 | PAID |
| 2 | 106 | 2025-02-15 16:00 | 50,000 | PAID |
| 3 | 109 | 2025-02-20 14:00 | 80,000 | CANCELLED |
| 4 | 111 | 2025-02-01 12:00 | 70,000 | PAID |
| 5 | 114 | 2025-02-23 08:00 | 40,000 | PAID |

There are **5 rows**—exactly one row per customer **who has at least one order**. Giang does not appear.

### 4.1. Why Must the Filter on rn Sit in the Outer Query?

Most DBMSs forbid using window functions directly inside the same-level `WHERE` clause:

```sql
-- Invalid in PostgreSQL:
SELECT order_id, customer_id
FROM orders_demo
WHERE ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at DESC, order_id DESC
) = 1;
```

The reason lies in logical query processing order: `WHERE` filters input rows **before window functions are computed** within the same `SELECT` block. You cannot reference `rn` from a window function that has not yet been evaluated in the same-level `WHERE`.

Therefore, split the work into:

1. **Inner level**: compute `ROW_NUMBER` over the rows to rank.
2. **Outer level**: filter `rn = 1`, or `rn <= N`.

Besides a CTE, a **derived table** is equally valid:

```sql
SELECT x.customer_id, x.order_id, x.ordered_at
FROM (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM orders_demo
) AS x
WHERE x.rn = 1
ORDER BY x.customer_id;
```

CTEs make multi-step logic easier to name; derived tables are handy for short single-step wrappers. A CTE is not a permanent table and **is not automatically faster**; the execution plan depends on the DBMS.

### 4.2. Filtering rn = 1 Does Not Sort the Final Output

`ORDER BY` **inside `OVER(...)`** only controls how **each group is numbered**, without guaranteeing the final row order returned by the query.

The two clauses serve two separate purposes:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at DESC, order_id DESC
) AS rn
-- Determines which row receives rn = 1, rn = 2...

...
ORDER BY customer_id;
-- Determines final display order of returned rows.
```

For pagination or stable result checks, never omit the final `ORDER BY`.

## 5. Fetching the Top N Rows per Group

To get the **two latest orders per customer**, keep the ranking CTE and change the outer filter to:

```sql
WITH ranked_orders AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
)
SELECT customer_id, order_id, ordered_at, rn
FROM ranked_orders
WHERE rn <= 2
ORDER BY customer_id, rn;
```

Result:

| customer_id | order_id | rn |
|---:|---:|---:|
| 1 | 103 | 1 |
| 1 | 102 | 2 |
| 2 | 106 | 1 |
| 2 | 105 | 2 |
| 3 | 109 | 1 |
| 3 | 107 | 2 |
| 4 | 111 | 1 |
| 4 | 110 | 2 |
| 5 | 114 | 1 |
| 5 | 113 | 2 |

That produces **10 rows**: five customers with orders, each having at least two orders. In another dataset, a customer with only one order contributes **one** row rather than inventing dummy rows.

### 5.1. Top 3 and Top N

Simply change the threshold:

```sql
WHERE rn <= 3
```

When N is supplied by an application, pass N via a **query parameter** instead of concatenating SQL strings from user input. Also validate that N is positive and bounded if the UI should not return huge row counts.

### 5.2. Top N per Group vs. Table-Wide Pagination

`LIMIT 2` at the end of a query:

```sql
SELECT *
FROM orders_demo
ORDER BY ordered_at DESC, order_id DESC
LIMIT 2;
```

returns **two rows from the entire table**. By contrast, `WHERE rn <= 2` on a CTE partitioned by `customer_id` returns **up to two orders for *every* customer**.

To paginate *within each group*, you can filter a range such as `rn BETWEEN 3 AND 4`, provided you keep the exact same deterministic ordering. If rows change between page fetches, numbering can still shift; consider snapshot transactions or keyset pagination strategies if strict consistency is required.

## 6. Deterministic Ordering: How to Break Ties

This is the heart of the lesson. **An ordering is completely deterministic** when no two distinct rows remain tied across the entire `ORDER BY` list.

For example:

```sql
ORDER BY ordered_at DESC
```

cannot distinguish An's orders 102 and 103 because they share `ordered_at`.

Adding the primary key:

```sql
ORDER BY ordered_at DESC, order_id DESC
```

consistently selects **103** according to the documented rule.

### 6.1. Guidelines for Choosing a Tie-Breaker Key

A good tie-breaker should:

- Have well-defined values so two rows do not remain tied.
- Be **unique within the group**, or form a unique key together with earlier sort columns.
- Align with business rules: for example, prefer `PAID` orders over `NEW` orders, and only then break timestamp ties by highest ID.
- Never rely on arbitrary insertion order or physical table storage order.

| `ORDER BY` Specification | Fully Deterministic? | Reason |
|---|---|---|
| `ordered_at DESC` | No, on sample data | Multiple orders share the same timestamp |
| `ordered_at DESC, order_id DESC` | Yes, on sample table | `order_id` is a unique primary key |
| `amount DESC` | No | Equal amounts exist; `NULL` is present |
| `amount DESC NULLS LAST, order_id DESC` | Yes, on sample table | Explicit `NULL` rule and unique ID |
| `status ASC, ordered_at DESC` | Not guaranteed | Status and timestamp can both match |
| `status ASC, ordered_at DESC, order_id DESC` | Yes, on sample table | ID acts as final unique tie-breaker |

**Note on consistency:** a deterministic query does not guarantee two runs on **two different data snapshots** return the same rows. When a new order arrives, that new order can become #1. "Deterministic" here means **given the same dataset and the same comparison rules, the same rows are chosen**, not that data stays immutable forever.

### 6.2. Avoid Ambiguous Columns

If `order_id` is generated in a distributed fashion, a larger ID might **not** correspond to a later event time. Using `order_id DESC` as a tie-breaker is a **technical convention** that should be explicitly accepted or replaced with a reliable business sequence column.

In the example, `ordered_at` is a timezone-naive `TIMESTAMP`. In multi-region systems, clearly define whether timestamps are stored in UTC or local zones and choose appropriate types/timezones; every "latest" comparison must rest on one consistent time reference.

## 7. One Row or All Tied Rows? ROW_NUMBER, RANK, DENSE_RANK

Three common functions:

| Function | Numbering Behavior | When Appropriate? |
|---|---|---|
| `ROW_NUMBER()` | Always 1, 2, 3... per row; never repeats | Want **at most N rows** per group |
| `RANK()` | Tied rows receive the **same rank**, leaving gaps afterward | Want to keep tied rows with competition-style ranking |
| `DENSE_RANK()` | Tied rows share a number **without gaps** | Want the top **N distinct value/rank tiers** |

**Rows are considered peers (ties) when they match across every expression in the window's `ORDER BY`.** Including a unique `order_id` inside `ORDER BY` makes every row its own distinct peer group, which defeats `RANK`/`DENSE_RANK` when you actually want to keep tied timestamps or amounts.

### 7.1. Comparing Them on Tied Values

Look at customer Em's three orders:

| order_id | amount |
|---:|---:|
| 113 | 40,000 |
| 114 | 40,000 |
| 112 | `NULL` |

In PostgreSQL, we specify `NULLS LAST` so unknown amounts do not outrank known amounts:

```sql
SELECT
    order_id,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC NULLS LAST, order_id DESC
    ) AS row_no,
    RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC NULLS LAST
    ) AS sales_rank,
    DENSE_RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC NULLS LAST
    ) AS dense_sales_rank
FROM orders_demo
WHERE customer_id = 5
ORDER BY amount DESC NULLS LAST, order_id DESC;
```

Result:

| order_id | amount | row_no | sales_rank | dense_sales_rank |
|---:|---:|---:|---:|---:|
| 114 | 40,000 | 1 | 1 | 1 |
| 113 | 40,000 | 2 | 1 | 1 |
| 112 | `NULL` | 3 | 3 | 2 |

Explanation:

- `ROW_NUMBER` must pick one order first, so descending ID gives **114** #1 and **113** #2.
- `RANK` evaluates **only amount**, so 114 and 113 tie at rank 1; the next row jumps to rank **3**.
- `DENSE_RANK` also assigns rank 1 to both orders, while the next row receives rank **2** without skipping numbers.

Note: `NULL` values can count as peers with each other in window ranking according to the DBMS's comparison rules. Meanwhile `amount = NULL` in `WHERE` still does not evaluate to `TRUE`; those are two different contexts.

### 7.2. Fetching All Orders Sharing the Latest Timestamp

Requirement: **"all orders recorded at each customer's latest timestamp,"** even when multiple orders share that time. This is not "pick one row and break ties by ID."

```sql
WITH time_ranked AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        RANK() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC
        ) AS time_rank
    FROM orders_demo
)
SELECT customer_id, order_id, ordered_at
FROM time_ranked
WHERE time_rank = 1
ORDER BY customer_id, order_id DESC;
```

Result:

| customer_id | order_id |
|---:|---:|
| 1 | 103 |
| 1 | 102 |
| 2 | 106 |
| 2 | 105 |
| 3 | 109 |
| 3 | 107 |
| 4 | 111 |
| 4 | 110 |
| 5 | 114 |
| 5 | 113 |

The output has **10 rows**, because each customer has two orders tied at their latest timestamp in this sample dataset. `RANK() = 1` keeps every order **tied on timestamp**, without forcing a single winner.

**Crucial:** Do not add `order_id DESC` to `ORDER BY` **inside `RANK`** when your goal is keeping all same-timestamp orders. Doing so breaks the ties and collapses the result back to one row per customer. You can put `order_id DESC` in the **outer `ORDER BY`** to sort the kept rows deterministically.

### 7.3. Top 2 with RANK and DENSE_RANK vs. Top 2 with ROW_NUMBER

When someone asks for "**each customer's top 2 highest-value orders**", there are three possible interpretations:

1. **Strictly at most 2 orders**: `ROW_NUMBER() <= 2` with a unique tie-breaker.
2. **Orders ranked 1 or 2 in competition ranking, including ties**: `RANK() <= 2`.
3. **Orders within the two highest distinct price tiers, including all ties**: `DENSE_RANK() <= 2`.

For customer Binh with amounts `200,000, 50,000, 50,000`:

- `ROW_NUMBER <= 2` selects **104** and **106** when breaking ties with `order_id DESC`.
- `RANK <= 2` selects **104, 105, 106** because both 50,000 orders tie for rank 2.
- `DENSE_RANK <= 2` also selects **104, 105, 106** here, though it diverges from `RANK` whenever another tier follows a tied rank.

For customer Em, `RANK` and `DENSE_RANK` in section 7.1 show `NULL` at ranks 3 and 2 respectively. Thus `RANK <= 2` keeps only the two 40,000 orders, whereas `DENSE_RANK <= 2` would also keep the `NULL` row unless you **filter `amount IS NOT NULL`** upfront. For "highest amount" requirements, explicitly decide whether `NULL` counts as a rankable tier.

### 7.4. Table-Wide "WITH TIES" Does Not Partition Automatically

Some DBMSs support `FETCH FIRST N ROWS WITH TIES` or `TOP (N) WITH TIES` for top-N selection. Applied to a table-wide `SELECT`, they evaluate **the entire query set** by `ORDER BY`, not automatically "one group per customer."

To implement **top N per customer with ties**, explicitly partition with `PARTITION BY customer_id` and use `RANK`/`DENSE_RANK` as needed. Or apply `WITH TIES` inside a correlated `LATERAL`/`APPLY` subquery where supported, scoped to one customer per iteration.

## 8. Filtering Before vs. After Ranking: Two Different Questions

Distinguish clearly between:

- **"Each customer's latest PAID order"**: exclude non-`PAID` orders **before ranking**.
- **"Each customer's latest order, shown only if it is PAID"**: rank **all orders first**, then check the status of the winning latest row.

In our sample data, customer Chi's latest order is **109 CANCELLED**, while Chi's latest `PAID` order is **107**. The two questions yield different results.

### 8.1. Approach A — Rank After Filtering to PAID Orders

```sql
WITH ranked_paid AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
    WHERE o.status = 'PAID'
)
SELECT customer_id, order_id, ordered_at
FROM ranked_paid
WHERE rn = 1
ORDER BY customer_id;
```

Result:

| customer_id | order_id | Meaning |
|---:|---:|---|
| 1 | 103 | An's latest PAID order |
| 2 | 106 | Binh's latest PAID order |
| 3 | 107 | Chi's latest PAID order |
| 4 | 111 | Dung's latest PAID order |
| 5 | 114 | Em's latest PAID order |

Inside the CTE, `WHERE status = 'PAID'` removes order 109 before `ROW_NUMBER` runs; for Chi, 107 becomes #1.

### 8.2. Approach B — Pick the Latest Order Regardless of Status, Then Filter to PAID

```sql
WITH ranked_all AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.status,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
)
SELECT customer_id, order_id, status
FROM ranked_all
WHERE rn = 1
  AND status = 'PAID'
ORDER BY customer_id;
```

Result: customers **1 → 103, 2 → 106, 4 → 111, 5 → 114**. Customer **3** disappears because their selected latest order is **109 CANCELLED**.

The difference lies in **which rows enter the ranking**, not in how `ROW_NUMBER` works. When reading a reporting spec, verify whether each condition belongs **before** or **after** selecting the top row.

### 8.3. Date Filters Raise the Same Issue

"Each customer's latest order *in February*" requires filtering the date range **inside the CTE before ranking**. "Each customer's latest order *if it occurred in February*" requires ranking all orders first and checking the date in the outer query.

```sql
-- Pattern: filter to the target month first, then find the latest.
WITH ranked_feb AS (
    SELECT
        o.customer_id,
        o.order_id,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
    WHERE o.ordered_at >= TIMESTAMP '2025-02-01 00:00:00'
      AND o.ordered_at <  TIMESTAMP '2025-03-01 00:00:00'
)
SELECT customer_id, order_id
FROM ranked_feb
WHERE rn = 1
ORDER BY customer_id;
```

Using a **half-open** interval `>= start of month` and `< start of next month` avoids missing timestamps with fractional seconds late on the last day of the month. This example uses `TIMESTAMP` to match the sample table column type.

## 9. Preserving Customers with Zero Orders: LEFT JOIN After Ranking

If the requirement says **"One row per customer, with their latest order if any"**, you must start from the list of **all customers**. Ranking the orders table alone and filtering `rn = 1` drops Giang.

Recommended pattern:

```sql
WITH ranked_orders AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        o.status,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
)
SELECT
    c.customer_id,
    c.customer_name,
    r.order_id AS latest_order_id,
    r.status AS latest_status
FROM customers_demo AS c
LEFT JOIN ranked_orders AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | latest_order_id | latest_status |
|---:|---|---:|---|
| 1 | An | 103 | PAID |
| 2 | Binh | 106 | PAID |
| 3 | Chi | 109 | CANCELLED |
| 4 | Dung | 111 | PAID |
| 5 | Em | 114 | PAID |
| 6 | Giang | `NULL` | `NULL` |

Customer Giang has no orders so columns from `ranked_orders` are `NULL`, while Giang's customer row is preserved by `LEFT JOIN`.

### 9.1. Put rn = 1 in ON, Not in WHERE

Compare:

```sql
-- Preserves customers without orders:
LEFT JOIN ranked_orders AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
```

versus:

```sql
-- Drops customers without orders:
LEFT JOIN ranked_orders AS r
    ON r.customer_id = c.customer_id
WHERE r.rn = 1
```

In the second version, Giang's row has `r.rn = NULL`, so `r.rn = 1` evaluates to `UNKNOWN` and `WHERE` filters the row out. `LEFT JOIN` preserved the unmatched customer, only for the post-join `WHERE` clause to discard it.

This is a classic bug when reporting a **complete catalog of categories, employees, or customers** alongside each item's "latest" related record.

### 9.2. Do Not Recklessly LEFT JOIN Before Ranking

While you could number rows over `customers LEFT JOIN orders`, a customer with no orders produces a **padded row with `NULL` order columns**, and `ROW_NUMBER` would assign `1` to that placeholder row—making it look deceptively like a real order unless handled carefully.

Separating **ranking real orders** first and then **`LEFT JOIN`ing** to customers keeps roles crystal clear:

- `orders_demo`: contains only real orders.
- `ranked_orders`: at most one winning order per customer after `rn = 1`.
- `customers_demo`: determines the complete set of customers to display.

## 10. Multi-Tier Business Priority Using CASE Inside ORDER BY

Sometimes "top" is not strictly the newest timestamp. Example:

> For each customer, prioritize a `PAID` order if one exists; among `PAID` orders pick the latest; if none is `PAID`, pick `NEW`; otherwise pick `CANCELLED`.

We can encode **status priority** directly in the window's `ORDER BY`:

```sql
WITH preferred AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.status,
        o.ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY
                CASE o.status
                    WHEN 'PAID' THEN 1
                    WHEN 'NEW' THEN 2
                    WHEN 'CANCELLED' THEN 3
                    ELSE 4
                END ASC,
                o.ordered_at DESC,
                o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
)
SELECT customer_id, order_id, status
FROM preferred
WHERE rn = 1
ORDER BY customer_id;
```

Result: **1 → 103 PAID; 2 → 106 PAID; 3 → 107 PAID; 4 → 111 PAID; 5 → 114 PAID**.

For customer Chi, the query does **not** choose order 109 CANCELLED even though it matches order 107's timestamp and has a larger ID. The `CASE` puts `PAID` ahead of every other status before comparing timestamps and IDs.

**Expression order is critical.**

```sql
ORDER BY priority ASC, ordered_at DESC, order_id DESC
```

means **status priority first**, then newest **within the same priority tier**. Reversing it to `ORDER BY ordered_at DESC, priority ASC, order_id DESC` makes timestamp outweigh status. Those two versions answer two different requirements.

### 10.1. Prioritizing Complete Records

When ingesting records from multiple sources, an application might prefer rows where a key column is **non-`NULL`** first and break ties by recency:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY
        CASE WHEN amount IS NULL THEN 1 ELSE 0 END,
        ordered_at DESC,
        order_id DESC
) AS rn
```

This means "**prefer an order with a known amount**", **not** "newest order regardless of amount." Customer Em happens to have order 112 with `NULL` amount earlier than 114, so both rules pick 114 on the sample data; on other data, they can pick different rows.

## 11. NULL Values in Ranking Criteria

In the query "each customer's highest-amount order", `amount` can be `NULL`:

```sql
WITH most_expensive AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.amount,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.amount DESC NULLS LAST, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
)
SELECT customer_id, order_id, amount
FROM most_expensive
WHERE rn = 1
ORDER BY customer_id;
```

Result:

| customer_id | order_id | amount |
|---:|---:|---:|
| 1 | 103 | 150,000 |
| 2 | 104 | 200,000 |
| 3 | 108 | 110,000 |
| 4 | 111 | 70,000 |
| 5 | 114 | 40,000 |

In PostgreSQL, writing `ORDER BY amount DESC` **without `NULLS LAST`** places `NULL` **before** known numbers by default in descending sorts. That would falsely pick Em's order 112 as the "highest amount" simply because its amount is unknown.

Therefore, for min/max top-row queries, explicitly decide:

1. Should `NULL` be **excluded completely** or participate in ranking?
2. If participating, should `NULL` sort **first or last**?
3. If a group contains **only `NULL`s**, should it return a `NULL` row or no row?

### 11.1. Excluding NULL from the Ranked Set

If business rules only consider known amounts:

```sql
WITH ranked_known_amounts AS (
    SELECT
        customer_id,
        order_id,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY amount DESC, order_id DESC
        ) AS rn
    FROM orders_demo
    WHERE amount IS NOT NULL
)
SELECT customer_id, order_id, amount
FROM ranked_known_amounts
WHERE rn = 1
ORDER BY customer_id;
```

This query skips orders with `amount = NULL`. If a customer has **only** unknown-amount orders, that customer **has no candidates** and disappears when querying from the orders table. To retain such customers with "no valid amount yet", `LEFT JOIN` from the customers table as in section 9.

**`NULLS FIRST/LAST` syntax is not supported uniformly across all DBMSs.** A more portable alternative is:

```sql
ORDER BY
    CASE WHEN amount IS NULL THEN 1 ELSE 0 END ASC,
    amount DESC,
    order_id DESC
```

Apply the same `NULL` handling rule consistently across every query for a given workflow, or screens and reports may pick different winners.

## 12. FIRST_VALUE and MAX Do Not Return the Whole Top Row by Themselves

Beginners often think "to get the latest order, use `MAX(ordered_at)`." However:

```sql
SELECT customer_id, MAX(ordered_at) AS newest_time
FROM orders_demo
GROUP BY customer_id;
```

returns only the **latest timestamp**, not a **unique order row**. If a customer has two orders at that timestamp, joining back to fetch the order:

```sql
SELECT o.*
FROM orders_demo AS o
JOIN (
    SELECT customer_id, MAX(ordered_at) AS newest_time
    FROM orders_demo
    GROUP BY customer_id
) AS m
    ON m.customer_id = o.customer_id
   AND m.newest_time = o.ordered_at;
```

returns **both orders sharing the latest timestamp** for each customer in our sample dataset, rather than strictly one row. That is valid if the requirement asks to **keep all timestamp ties**; if you need only one order, you still need a tie-breaker rule.

### 12.1. FIRST_VALUE Returns One Value Without Removing Rows

`FIRST_VALUE` is a window function returning the value from the first row in the window frame:

```sql
SELECT
    customer_id,
    order_id,
    FIRST_VALUE(order_id) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at DESC, order_id DESC
    ) AS latest_order_id
FROM orders_demo
ORDER BY customer_id, order_id;
```

The output still has **14 rows**, because `FIRST_VALUE` **does not reduce row count**. It repeats the group's `latest_order_id` on every order belonging to that group. For An, all three order rows display `latest_order_id = 103`.

When you only want one row per customer, `ROW_NUMBER` filtered by `rn = 1` (or another top-N construct) is usually clearer. `FIRST_VALUE` shines when you want to **retain all detail rows** while displaying the top row's value alongside each one.

### 12.2. Do Not Arbitrarily Mix MAX with Other Columns

A query like:

```sql
-- Fails the "latest row" goal in PostgreSQL:
SELECT customer_id, MAX(ordered_at), order_id
FROM orders_demo
GROUP BY customer_id;
```

is invalid in PostgreSQL because `order_id` is neither grouped nor aggregated. Adding `MAX(order_id)` also **does not guarantee it came from the row with `MAX(ordered_at)`** on general data. Two independent `MAX` calls can pull values from **two different rows**.

When the requirement genuinely needs "the entire top row across multiple criteria," **rank rows before filtering** rather than stitching together independent aggregates.

## 13. PostgreSQL: DISTINCT ON — A Concise Way to Pick One Row per Group

PostgreSQL offers `DISTINCT ON`, which is convenient when you want **a single row per group key** under a specific sort order:

```sql
SELECT DISTINCT ON (customer_id)
    customer_id,
    order_id,
    ordered_at,
    status
FROM orders_demo
ORDER BY customer_id, ordered_at DESC, order_id DESC;
```

Result selects **103, 106, 109, 111, 114** — identical to the `ROW_NUMBER = 1` query in section 4.

How it works:

- `DISTINCT ON (customer_id)` keeps the **first row** in each set sharing `customer_id`.
- `ORDER BY customer_id, ordered_at DESC, order_id DESC` determines which row comes first in each set.
- `order_id DESC` breaks ties when two rows share the same timestamp.

### 13.1. Rules for Safe DISTINCT ON Usage

PostgreSQL requires the `DISTINCT ON` expressions to match the leftmost expressions in `ORDER BY`. For instance:

```sql
SELECT DISTINCT ON (customer_id) ...
ORDER BY customer_id, ordered_at DESC, order_id DESC;
```

Never omit `ORDER BY` and expect the retained row to be the latest: without an explicit order, which row comes "first" in each group **is undefined from a business perspective**.

`DISTINCT ON` **is not standard SQL supported broadly** across MySQL, SQL Server, and SQLite. For cross-engine code, `ROW_NUMBER` inside a CTE is usually the more portable idiom.

### 13.2. DISTINCT ON and Tied Rows

`DISTINCT ON` **always keeps exactly one row per group**, never all rows sharing the top timestamp. If you want to keep **every row tied on latest timestamp**, use `RANK = 1` or another construct with explicit tie semantics.

## 14. PostgreSQL: LEFT JOIN LATERAL with ORDER BY ... LIMIT 1

Another approach: for **each customer**, run a correlated subquery fetching only that customer's latest order. PostgreSQL supports `LATERAL`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    latest.order_id,
    latest.ordered_at,
    latest.status
FROM customers_demo AS c
LEFT JOIN LATERAL (
    SELECT
        o.order_id,
        o.ordered_at,
        o.status
    FROM orders_demo AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS latest ON TRUE
ORDER BY c.customer_id;
```

Result:

- An → 103.
- Binh → 106.
- Chi → 109.
- Dung → 111.
- Em → 114.
- Giang → `NULL` in the order columns.

**Contrast with table-wide `LIMIT 1`:** the `LATERAL` subquery references `c.customer_id` from the **current customer row**, giving each customer their own scoped `LIMIT 1` lookup.

### 14.1. When to Use LATERAL

`ROW_NUMBER` fits ranking many rows across a full result set. `LEFT JOIN LATERAL` can be particularly effective when:

- The outer query filters to **a small set of specific customers**.
- A supporting index allows reading orders by `customer_id` in descending order.
- You want to retain customers who have no orders.
- You want one or a few correlated rows per parent without scanning and ranking every order globally.

PostgreSQL index example:

```sql
CREATE INDEX idx_orders_customer_time_id
ON orders_demo (customer_id, ordered_at DESC, order_id DESC);
```

A matching index can let the DBMS locate each customer's top order without sorting all correlated rows. Still, there is no universal rule that **`LATERAL` is always faster than `ROW_NUMBER`**; with many customers, differing table sizes, and varying selectivity, the optimal plan depends on the workload.

### 14.2. LATERAL for Top 2

Simply change `LIMIT 1` to `LIMIT 2`:

```sql
SELECT c.customer_id, c.customer_name, top_orders.order_id
FROM customers_demo AS c
LEFT JOIN LATERAL (
    SELECT o.order_id
    FROM orders_demo AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 2
) AS top_orders ON TRUE
ORDER BY c.customer_id, top_orders.order_id DESC;
```

Customers with at least two orders contribute two rows; customer Giang still produces **one row with `order_id = NULL`** because this is a `LEFT JOIN LATERAL`. If you only want real orders and wish to omit empty groups, use an inner `JOIN LATERAL` or filter appropriately instead of mistaking a preserved outer row for a real order.

## 15. SQL Server, MySQL, SQLite, and Oracle

The `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` pattern is widely supported across modern DBMSs, though CTE syntax, top-1 alternatives, and `NULL` ordering vary slightly.

| DBMS | Window Functions | Alternative Top-1-per-Group Options | Notes |
|---|---|---|---|
| **PostgreSQL** | `ROW_NUMBER`, `RANK`, `DENSE_RANK` | `DISTINCT ON`, `LATERAL ... LIMIT 1` | Supports `NULLS FIRST/LAST`; index and array syntax differ from others |
| **SQL Server** | `ROW_NUMBER() OVER(...)` | `CROSS APPLY`/`OUTER APPLY` + `TOP (1)` | CTEs often written `;WITH` after preceding statements; does not use `LIMIT` |
| **MySQL 8.0+** | `ROW_NUMBER`/`RANK`/`DENSE_RANK` | CTE/derived table; some correlated options depending on version | Lacks PostgreSQL `DISTINCT ON`; `NULLS LAST` differs from PostgreSQL |
| **SQLite 3.25.0+** | Window functions | CTE/derived table; correlated subquery where needed | Window support since 3.25.0; syntax and performance vary by version |
| **Oracle Database** | Analytic window functions | `ROW_NUMBER` in inline view/CTE, `FETCH FIRST` where applicable | `ROWNUM` does not directly compute top N per group; has its own `NULL` defaults |

### 15.1. SQL Server: ROW_NUMBER and OUTER APPLY

Ranking with a CTE:

```sql
-- SQL Server
;WITH ranked_orders AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        o.status,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM dbo.orders_demo AS o
)
SELECT customer_id, order_id, ordered_at, status
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id;
```

`;WITH` ensures any preceding statement in the T-SQL batch is terminated. `ROW_NUMBER` requires `ORDER BY` inside `OVER`; include a unique key to avoid non-deterministic ties.

SQL Server's closest equivalent to `LEFT JOIN LATERAL`:

```sql
-- SQL Server
SELECT
    c.customer_id,
    c.customer_name,
    latest.order_id,
    latest.status
FROM dbo.customers_demo AS c
OUTER APPLY (
    SELECT TOP (1)
        o.order_id,
        o.status
    FROM dbo.orders_demo AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
) AS latest
ORDER BY c.customer_id;
```

`OUTER APPLY` keeps customers without orders just like `LEFT JOIN LATERAL`; `CROSS APPLY` keeps only customers with matching child rows. `TOP (1)` applies **inside each customer's correlated subquery**, not globally across the table.

### 15.2. MySQL 8.0+: CTE and ROW_NUMBER

```sql
-- MySQL 8.0+
WITH ranked_orders AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
)
SELECT customer_id, order_id, ordered_at
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id;
```

The idea matches PostgreSQL. However, do not copy PostgreSQL's `DISTINCT ON` or `NULLS LAST` verbatim into MySQL. To place `NULL` last in a descending sort, you can use:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY
        (amount IS NULL) ASC,
        amount DESC,
        order_id DESC
) AS rn
```

`(amount IS NULL)` yields a sortable boolean value; `FALSE` comes before `TRUE` under MySQL's numeric representation. For cross-DBMS portability, prefer `CASE WHEN amount IS NULL THEN 1 ELSE 0 END` to make the rule explicit.

### 15.3. SQLite: ROW_NUMBER in a CTE

On SQLite with window function support:

```sql
-- SQLite 3.25.0+
WITH ranked_orders AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM orders_demo
)
SELECT customer_id, order_id, ordered_at
FROM ranked_orders
WHERE rn <= 2
ORDER BY customer_id, rn;
```

SQLite does not enforce a strict timestamp column type like PostgreSQL: datetimes may be stored as ISO-8601 text, Julian days, or Unix epochs. If sorting datetime text strings, **standardize format and timezone** so lexicographical order matches chronological order. Indexes still help depending on the query plan.

### 15.4. Oracle Database: Analytic ROW_NUMBER

```sql
-- Oracle
SELECT customer_id, order_id, ordered_at
FROM (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo o
)
WHERE rn = 1
ORDER BY customer_id;
```

Oracle calls `ROW_NUMBER` an *analytic function*, using the same windowing concept. Filtering `ROWNUM <= 1` in an outer query does not automatically mean "one row per customer"; it limits **the entire result set**. Partitioning requires `PARTITION BY` or an equivalent correlated structure.

### 15.5. QUALIFY in Supporting Engines

Analytics platforms such as BigQuery, Snowflake, and DuckDB offer the `QUALIFY` clause to **filter window function results directly**, avoiding a CTE wrapper just to filter `rn`:

```sql
-- Illustrative syntax on engines supporting QUALIFY;
-- do not use verbatim in PostgreSQL.
SELECT
    customer_id,
    order_id,
    ordered_at
FROM orders_demo
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at DESC, order_id DESC
) = 1;
```

`QUALIFY` is not uniformly present across all DBMSs and versions. Since this lesson focuses on portable techniques, **CTE/derived table + outer `WHERE rn = 1`** remains the foundational pattern.

## 16. Performance and Index Design

Picking top rows per group usually involves **sorting by group key and intra-group order**. On large tables, that cost can be substantial.

### 16.1. Indexes Matching PARTITION BY and ORDER BY

For the window:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at DESC, order_id DESC
)
```

a useful index in PostgreSQL can be:

```sql
CREATE INDEX idx_orders_customer_time_id
ON orders_demo (customer_id, ordered_at DESC, order_id DESC);
```

The index key starts with `customer_id`, followed by the exact order in which each customer's orders are scanned. Depending on plan shape and selectivity, the DBMS can use the index to avoid sorting or quickly locate top rows.

**There is no guarantee** that every `ROW_NUMBER` query uses the index or gets faster with another index; indexes also add write overhead and storage cost. Inspect `EXPLAIN` and benchmark on representative data.

### 16.2. When Only a Few Groups Are Needed

If the application only needs the latest order for **ten viewed customers**, `LATERAL ... LIMIT 1` or `OUTER APPLY TOP (1)` can probe the index per customer. If you need top 1 across **millions of customers**, the best plan may differ. Never optimize purely by query text length.

### 16.3. Avoid Fetching Unnecessary Columns

Inside the ranking CTE, select only the columns needed for filtering and display; `SELECT *` on wide tables inflates intermediate data moved through sort/window operators. If extra details are needed only for the winning rows, separate stages cleanly by grain.

### 16.4. Deterministic Results Under Concurrent Writes

Even with a unique `ORDER BY` key, back-to-back queries can return different results due to **newly inserted rows, updated timestamps, or deleted rows** in flight. When generating reports requiring a consistent snapshot, use transactions and an isolation level appropriate for your DBMS and application.

Never use `ROW_NUMBER` to assign **permanent IDs** to stored records: window row numbers depend on dataset contents, filters, and ordering, so they shift whenever data changes. Rely on real primary keys for identity.

## 17. Common Mistakes

### Mistake 1 — Using Table-Wide LIMIT 1

`ORDER BY ordered_at DESC LIMIT 1` fetches just one order from the entire table. To get one order per customer, partition with `PARTITION BY customer_id` or run a correlated per-customer lookup.

### Mistake 2 — Forgetting PARTITION BY

`ROW_NUMBER() OVER (ORDER BY ordered_at DESC)` numbers rows across **one table-wide window**, never resetting for each customer. Filtering `rn = 1` then yields only a single row overall.

### Mistake 3 — Sorting Only by Timestamp When Ties Exist

`ROW_NUMBER` still assigns numbers to timestamp-tied rows, yet **gives no guarantee which row gets 1**. Add a unique per-group tie-breaker, such as `order_id DESC`.

### Mistake 4 — Adding a Unique Key to RANK and Losing Ties

If you want **all orders sharing the latest timestamp**, use `RANK` with `ORDER BY ordered_at DESC`. Adding `order_id DESC` inside `RANK`'s window breaks those timestamp ties, shrinking `RANK = 1` back down to one row per customer.

### Mistake 5 — Placing ROW_NUMBER Inside Same-Level WHERE

`WHERE ROW_NUMBER() OVER (...) = 1` is invalid in PostgreSQL and most DBMSs. Compute `rn` inside a CTE/derived table and filter in the outer query, or use `QUALIFY` where supported.

### Mistake 6 — Confusing Window ORDER BY with Result ORDER BY

`ORDER BY` inside `OVER(...)` sets intra-group ranking order, without guaranteeing final output order. Add a trailing `ORDER BY` when deterministic presentation order matters.

### Mistake 7 — Filtering Status at the Wrong Stage

"Latest PAID order" requires filtering `PAID` **before** ranking; "latest order if it is PAID" requires ranking **first**, then checking status. On our sample dataset, customer Chi proves this contrast.

### Mistake 8 — Using WHERE rn = 1 After LEFT JOIN and Losing Empty Groups

Rows for customers without orders have `rn = NULL`; `WHERE rn = 1` discards them. To preserve all customers, put `rn = 1` in the `ON` clause or pre-filter a top-1 CTE before `LEFT JOIN`ing.

### Mistake 9 — Assuming RANK <= N Always Returns at Most N Rows

Tied rows share the same `RANK`, so `RANK <= 2` can return **three or more** rows in a group. Choose `ROW_NUMBER <= N` for a hard cap of N rows; choose `RANK`/`DENSE_RANK` when ties must be retained under explicit rules.

### Mistake 10 — Thinking MAX(timestamp) Uniquely Identifies One Row

`MAX(ordered_at)` only yields the greatest timestamp. Multiple orders may share that timestamp, causing a join-back to return multiple rows. Nor does `MAX(order_id)` necessarily come from the same row as `MAX(ordered_at)` in general.

### Mistake 11 — Letting NULL Sort First When Seeking the Maximum

In PostgreSQL, `ORDER BY amount DESC` puts `NULL` first by default. Use explicit `NULLS LAST`, a `CASE` expression, or `WHERE amount IS NOT NULL` before ranking.

### Mistake 12 — Assuming DISTINCT Automatically Picks the Latest Order

`SELECT DISTINCT customer_id, order_id, ordered_at` only deduplicates identical full tuples—it does not pick top 1 per customer. PostgreSQL's `DISTINCT ON` is a separate construct requiring a matching `ORDER BY`.

### Mistake 13 — Treating ROW_NUMBER as a Persisted Record ID

Ranking numbers shift as rows are inserted, updated, or deleted; they belong to **selecting rows within a query**, not replacing primary keys like `order_id`.

### Mistake 14 — Picking "Top Rows" Without Defining Business Criteria

Terms like "best order," "latest record," or "top product" require explicit **priority rules** and **tie-breaking rules**. SQL cannot guess whether `PAID` status or higher amount outweighs recency unless specified explicitly.

## 18. Practice Exercises

Use the exact `customers_demo` and `orders_demo` tables from section 2. Each exercise states a goal and expected output so you can verify with SQL.

### Exercise 1 — Latest Order per Customer

Write a query returning **at most one order per customer who has orders**, prioritizing newest timestamp and breaking ties with `order_id DESC`:

```sql
WITH ranked AS (
    SELECT
        customer_id,
        order_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM orders_demo
)
SELECT customer_id, order_id
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

**Solution:** `(1,103)`, `(2,106)`, `(3,109)`, `(4,111)`, `(5,114)`.

### Exercise 2 — Two Latest Orders per Customer

Change `rn = 1` to `rn <= 2`. Predict row count and order IDs.

**Solution:** 10 rows. Per customer: **103,102**; **106,105**; **109,107**; **111,110**; **114,113**.

### Exercise 3 — All Orders at Each Customer's Latest Timestamp

Write `RANK() OVER (PARTITION BY customer_id ORDER BY ordered_at DESC)` and filter `time_rank = 1`.

**Solution:** each customer from 1 through 5 has two orders sharing their latest timestamp, producing **10 rows**. Explain why `order_id` must not be added to `RANK`'s `ORDER BY` for this requirement.

### Exercise 4 — Latest PAID Order Only

Rank **after filtering `status = 'PAID'`**. Predict customer Chi's winning order.

**Solution:** `1→103, 2→106, 3→107, 4→111, 5→114`. Chi gets **107** because 109 is `CANCELLED`.

### Exercise 5 — Latest Order If It Is PAID

Rank **all orders** first, then filter `rn = 1 AND status = 'PAID'` in the outer query.

**Solution:** `1→103, 2→106, 4→111, 5→114`; customer Chi does not appear because their latest order 109 is `CANCELLED`. Compare with Exercise 4.

### Exercise 6 — Include Customers Without Orders

Starting from `customers_demo`, `LEFT JOIN` a CTE with `ROW_NUMBER` to get one latest order for **every customer**. Put `rn = 1` inside `ON`.

**Solution:** **6 rows**; customer Giang has `latest_order_id = NULL`, not treated as having a real order.

### Exercise 7 — Highest-Amount Order per Customer

Sort by `amount DESC NULLS LAST, order_id DESC` and pick `rn = 1`.

**Solution:** `1→103` (150,000), `2→104` (200,000), `3→108` (110,000), `4→111` (70,000), `5→114` (40,000). Without `NULLS LAST` in PostgreSQL, customer Em risks selecting the `NULL`-amount row.

### Exercise 8 — Comparing ROW_NUMBER, RANK, DENSE_RANK

For customer Em with amounts `40,000, 40,000, NULL`, apply all three functions following section 7.1.

**Solution:** `ROW_NUMBER` by amount and ID gives `114→1, 113→2, 112→3`; `RANK` by amount gives `114→1, 113→1, 112→3`; `DENSE_RANK` gives `114→1, 113→1, 112→2`.

### Exercise 9 — Prioritize Status, Then Timestamp

Write `ROW_NUMBER` with:

```sql
ORDER BY
    CASE status
        WHEN 'PAID' THEN 1
        WHEN 'NEW' THEN 2
        WHEN 'CANCELLED' THEN 3
        ELSE 4
    END,
    ordered_at DESC,
    order_id DESC
```

**Solution:** customer Chi gets **107 PAID** instead of **109 CANCELLED**. Explain how the `ORDER BY` expression list encodes **business priority order**.

### Exercise 10 — PostgreSQL DISTINCT ON

Rewrite Exercise 1 using:

```sql
SELECT DISTINCT ON (customer_id)
    customer_id, order_id, ordered_at
FROM orders_demo
ORDER BY customer_id, ordered_at DESC, order_id DESC;
```

**Solution:** selects the exact same IDs **103, 106, 109, 111, 114**. Contrast `DISTINCT ON` with standard `SELECT DISTINCT` and note that it is PostgreSQL-specific syntax.

### Exercise 11 — Latest Order via LATERAL

Write a `LEFT JOIN LATERAL` from `customers_demo` to a correlated subquery on `orders_demo` per customer, ordered by `ordered_at DESC, order_id DESC` with `LIMIT 1`.

**Solution:** 6 rows—the 5 customers with orders as in Exercise 1 plus Giang with `NULL` order columns. Changing to `JOIN LATERAL` drops Giang.

### Exercise 12 — Top 2 Amounts Keeping All Ties

Compare:

```sql
-- Part of the CTE:
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY amount DESC NULLS LAST, order_id DESC
) AS row_no,

RANK() OVER (
    PARTITION BY customer_id
    ORDER BY amount DESC NULLS LAST
) AS sales_rank
```

For customer Binh with `200,000, 50,000, 50,000`, `row_no <= 2` keeps **104 and 106**, whereas `sales_rank <= 2` keeps **104, 105, and 106**.

### Exercise 13 — Each Month per Customer

Requirement: fetch **each customer's latest order within each month**, without merging January and February. In PostgreSQL:

```sql
WITH ranked_months AS (
    SELECT
        o.customer_id,
        DATE_TRUNC('month', o.ordered_at)::DATE AS month_start,
        o.order_id,
        ROW_NUMBER() OVER (
            PARTITION BY
                o.customer_id,
                DATE_TRUNC('month', o.ordered_at)::DATE
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM orders_demo AS o
)
SELECT customer_id, month_start, order_id
FROM ranked_months
WHERE rn = 1
ORDER BY customer_id, month_start;
```

**Solution:** customer Binh gets **two rows**: month 1 → order **104**, month 2 → order **106**. The remaining customers with orders only ordered in a single month in the sample data, so each gets one row. Partitioning only by `customer_id` would lose Binh's January row because both months would share one partition.

### Exercise 14 — Spot Determinism Issues

Given:

```sql
SELECT customer_id, order_id,
       ROW_NUMBER() OVER (
           PARTITION BY customer_id
           ORDER BY ordered_at DESC
       ) AS rn
FROM orders_demo;
```

Explain two issues:

1. Why is it uncertain whether An's order **102** or **103** receives `rn = 1`?
2. Why is the **final** row display order also unguaranteed?

**Solution:** `ordered_at` cannot distinguish orders sharing the same timestamp, and the query lacks an outermost `ORDER BY`. Add `order_id DESC` inside `OVER` for deterministic ranking, and add an outer `ORDER BY customer_id, rn` for stable display order.

## 19. Quick Reference Table

| Goal | Tool | Notes |
|---|---|---|
| Top 1 row per group | `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` then `WHERE rn = 1` | Include a unique tie-breaker key |
| Top N rows per group | `ROW_NUMBER` then `WHERE rn <= N` | At most N rows per group |
| All rows tied for first place | `RANK() ... = 1` | Omit unique tie-breaker inside `RANK` when preserving ties |
| Top N ranks with gaps | `RANK() <= N` | Can exceed N rows |
| Top N consecutive rank tiers | `DENSE_RANK() <= N` | Can exceed N rows |
| Latest PAID order only | Filter `PAID` **before** window | Different from filtering after selecting the latest |
| All customers including zero-order ones | Rank orders then `LEFT JOIN` customers, `rn = 1` in `ON` | Do not put `WHERE rn = 1` after left join |
| One row per group in PostgreSQL | `DISTINCT ON (key) ... ORDER BY key, priority, unique_id` | PostgreSQL-specific syntax |
| Correlated top 1 in PostgreSQL | `LEFT JOIN LATERAL (... ORDER BY ... LIMIT 1)` | Effective with a matching index |
| Correlated top 1 in SQL Server | `OUTER APPLY (SELECT TOP (1) ... ORDER BY ...)` | Preserves empty groups |
| Put `NULL` last when picking largest | `NULLS LAST` or `CASE WHEN col IS NULL ...` | Syntax and defaults depend on DBMS |
| See top row's value while keeping all rows | `FIRST_VALUE(...) OVER (...)` | Does not reduce row count |
| Pick only top 1 table-wide | `ORDER BY ... LIMIT 1`/`TOP (1)` | Does not mean top 1 per group |

## Conclusion

To **retrieve top rows per group with deterministic ordering**, begin by defining the **group key**, **priority ordering**, and **tie-breaking rule**:

- `PARTITION BY` splits rows into independent groups.
- `ORDER BY` inside the window decides which rows come first **within each group**; add a **unique** tie-breaker key whenever a single deterministic winner is needed.
- `ROW_NUMBER` with `WHERE rn = 1`/`rn <= N` selects **at most one or N rows per group**.
- `RANK` and `DENSE_RANK` serve requirements that keep **tied rows**, differing in how subsequent ranks are numbered.
- CTEs or derived tables let you filter on row numbers in an **outer query level**; a final `ORDER BY` remains necessary for deterministic display ordering.
- `LEFT JOIN` starting from the reference/customers table preserves groups with **zero matching records**.
- Filtering **before** vs. **after** ranking alters business meaning, and `NULL` ordering must be stated explicitly.

`ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` is the foundational and most portable pattern. PostgreSQL additionally offers `DISTINCT ON` and `LATERAL`; SQL Server offers `OUTER APPLY`; analytics platforms may support `QUALIFY`. Whichever approach you pick, the core discipline stays the same: **define "top" explicitly, decide whether ties are kept or broken, and specify how many rows each group may return**. Once those three points are unambiguous, query results become verifiable rather than dependent on incidental execution plans.
