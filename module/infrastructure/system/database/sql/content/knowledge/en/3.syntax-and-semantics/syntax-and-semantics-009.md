# Multisets, DISTINCT, and Duplicate Semantics in SQL

In mathematics, a **set** never contains two identical elements. Yet when querying a relational database with SQL, results typically behave as a **multiset (also called a bag)**: the same value or identical result row can appear multiple times. SQL preserves those occurrences by default; the query author must explicitly request duplicate elimination when actually needed.

Understanding **bag semantics**, **`SELECT DISTINCT`**, and what duplicates represent is foundational for predicting result row counts, interpreting **`JOIN`** results, computing **`COUNT`/`SUM`** accurately, and distinguishing **`UNION`** from **`UNION ALL`**. This topic belongs to **Syntax and Semantics** in the **Database SQL** module: learning not just how statements are written, but precisely what they *mean*.

## 1. How Does a Set Differ from a Bag (Multiset)?

Consider two collections containing the letters A and B:

- **Set:** `{A, B}`. An element is counted only once, even if the input supplies A multiple times.
- **Bag:** `[A, A, B]`. A appears **twice**, while B appears **once**.

The number of times a value appears is called its **multiplicity**. We can write **m(v)** for the multiplicity of value **v** in a bag:

| Value | Multiplicity in bag `[A, A, B]` | Present in set `{A, B}`? |
| --- | ---: | --- |
| A | 2 | Yes, once |
| B | 1 | Yes, once |
| C | 0 | No |

In a multi-column bag, an "element" is an **entire result row**. Two rows are considered duplicates when all selected expressions across both rows are indistinguishable under SQL's duplicate-elimination rules.

For example, an orders table may have primary key **`order_id`**, yet a query selecting only **`customer_id`** returns the same customer ID multiple times if that customer placed multiple orders:

~~~sql
SELECT customer_id
FROM orders;
~~~

This does not mean the database stores duplicate customers. Multiple **distinct orders** can belong to the same customer. Duplicates arise from **projection**—keeping only a subset of columns from the original rows.

### Bag Semantics Is SQL's Default Behavior

~~~sql
SELECT ALL customer_id
FROM orders;
~~~

**`SELECT ALL`** retains all occurrences and is the default behavior:

~~~sql
SELECT customer_id
FROM orders;
~~~

These two queries are equivalent in the rows and multiplicities they return. **`ALL`** is rarely written explicitly in ordinary `SELECT` queries, yet knowing it exists clarifies the contrast with **`DISTINCT`**.

## 2. Creating Sample Data for Practice

The following examples use **PostgreSQL**. To run them independently of tables from other lessons, open a new session and create two **temporary tables** prefixed with **`bag_demo_`**. Temporary tables disappear automatically when the connection closes.

~~~sql
CREATE TEMP TABLE bag_demo_orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status      VARCHAR(20),
    amount      NUMERIC(12, 2) NOT NULL
);

INSERT INTO bag_demo_orders
    (order_id, customer_id, status, amount)
VALUES
    (1, 10, 'paid',    100000),
    (2, 10, 'paid',    120000),
    (3, 20, 'paid',    100000),
    (4, 30, 'pending',  50000),
    (5, 30, 'pending',  50000),
    (6, 40, NULL,     100000),
    (7, 40, NULL,     100000);

CREATE TEMP TABLE bag_demo_order_items (
    order_id   INTEGER NOT NULL REFERENCES bag_demo_orders(order_id),
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL,
    PRIMARY KEY (order_id, product_id)
);

INSERT INTO bag_demo_order_items
    (order_id, product_id, quantity)
VALUES
    (1, 101, 1),
    (1, 102, 2),
    (2, 101, 1),
    (3, 103, 1),
    (4, 102, 2),
    (5, 102, 1),
    (6, 104, 1),
    (7, 104, 1);
~~~

The dataset has **7 orders** and **8 line items**. Primary keys ensure each **`order_id`** is unique. Nonetheless, customer 10 has two orders, customer 30 has two orders, and customer 40 has two orders; **`status`** and **`amount`** values also repeat.

To observe a table that **literally stores identical rows** when no uniqueness constraint prevents them, create one more temporary table:

~~~sql
CREATE TEMP TABLE bag_demo_tags (
    tag TEXT
);

INSERT INTO bag_demo_tags (tag)
VALUES ('SQL'), ('SQL'), ('JOIN'), (NULL), (NULL);
~~~

Table **`bag_demo_tags`** contains five rows, in which **`SQL`** appears twice and **`NULL`** appears twice. Without a `PRIMARY KEY` or `UNIQUE` constraint, the table allows these duplicates.

> Temporary tables exist only for the current session. If you close and reopen your session, run the setup block again before executing the examples below. If re-running within the same session, those temporary table names already exist; open a fresh session or drop the temporary tables you created.

## 3. Ordinary SELECT Retains Duplicates

Run:

~~~sql
SELECT customer_id
FROM bag_demo_orders
ORDER BY customer_id;
~~~

The result has **7 rows**:

| customer_id |
| ---: |
| 10 |
| 10 |
| 20 |
| 30 |
| 30 |
| 40 |
| 40 |

Although there are four distinct `customer_id` values, the query still returns seven rows because each source row produces one output row. **`ORDER BY`** only specifies sorting; it **does not remove duplicates**.

Next:

~~~sql
SELECT status
FROM bag_demo_orders;
~~~

The output contains **`paid`** three times, **`pending`** twice, and **`NULL`** twice. Row order is **not guaranteed** without `ORDER BY`, yet the multiplicity of each value remains unchanged.

**Two kinds of "duplicates" to distinguish:**

1. **Duplicates in source data:** multiple base rows that are identical across all relevant columns; for instance, two rows with `tag = 'SQL'` in `bag_demo_tags`.
2. **Duplicates in query results:** distinct base rows that share identical values across the `SELECT`ed columns; for instance, customer 10's two orders both yielding `10` when selecting `customer_id`.

In both cases, `SELECT` retains all occurrences by default.

## 4. DISTINCT Deduplicates Entire Output Rows

Add **`DISTINCT`** immediately after `SELECT`:

~~~sql
SELECT DISTINCT customer_id
FROM bag_demo_orders
ORDER BY customer_id;
~~~

Result:

| customer_id |
| ---: |
| 10 |
| 20 |
| 30 |
| 40 |

From the initial seven rows, the result shrinks to **four rows**, because each `customer_id` value is kept once.

### DISTINCT Evaluates the Combination of All SELECT Expressions

~~~sql
SELECT DISTINCT customer_id, status
FROM bag_demo_orders
ORDER BY customer_id;
~~~

Result:

| customer_id | status |
| ---: | --- |
| 10 | paid |
| 20 | paid |
| 30 | pending |
| 40 | NULL |

Here `DISTINCT` evaluates the **pair `(customer_id, status)`**. The pair `(10, paid)` appears twice in the input data yet yields only one row in the output. There is no "apply `DISTINCT` only to the first column" meaning in **`SELECT DISTINCT col1, col2`**.

Another example:

~~~sql
SELECT DISTINCT order_id, customer_id
FROM bag_demo_orders;
~~~

This query still returns **7 rows**: `order_id` is the primary key, so no two rows can be identical whenever the selected expressions include `order_id`. Using `DISTINCT` here does not reduce the row count.

### DISTINCT Applies After Output Expressions Are Produced

A simplified logical model for reading `SELECT`:

1. **FROM/JOIN:** identify sources and combine rows.
2. **WHERE:** filter rows satisfying the condition.
3. **GROUP BY/HAVING**, if present: form groups and filter groups.
4. **SELECT:** compute output expressions.
5. **DISTINCT**, if present: retain one occurrence for each distinct output row.
6. **ORDER BY**, **OFFSET/LIMIT**, if present: sort and limit output.

This is a **semantic order** for understanding results, not a promise about the query optimizer's physical execution order.

For example:

~~~sql
SELECT DISTINCT status
FROM bag_demo_orders
WHERE amount >= 100000;
~~~

Orders with `amount` below 100000 are filtered out first; `DISTINCT` operates only on the remaining `status` values. Changing `WHERE` changes the set of values `DISTINCT` sees.

## 5. NULL and "Indistinguishable" Semantics During Deduplication

`NULL` represents an unknown or missing value. In ordinary SQL conditional expressions, **`NULL = NULL`** does not evaluate to `TRUE`—it evaluates to **`UNKNOWN`**:

~~~sql
SELECT
    CAST(NULL AS INTEGER) = CAST(NULL AS INTEGER)
        AS ordinary_equal,
    CAST(NULL AS INTEGER) IS NOT DISTINCT FROM CAST(NULL AS INTEGER)
        AS null_safe_equal;
~~~

In PostgreSQL, **`ordinary_equal`** is `NULL` (`UNKNOWN`), whereas **`null_safe_equal`** is `TRUE`.

However, when **`DISTINCT`** eliminates duplicates, SQL treats `NULL` values in the same column position as **indistinguishable**. Therefore:

~~~sql
SELECT DISTINCT tag
FROM bag_demo_tags;
~~~

The result contains exactly **three distinct values under `DISTINCT` rules**: **`'SQL'`**, **`'JOIN'`**, and **one `NULL`**. Two `NULL` rows produce a single `NULL` row in the output. With multiple columns, deduplication considers the entire tuple; for example, **`(10, NULL)`** and **`(10, NULL)`** merge, whereas **`(10, NULL)`** and **`(20, NULL)`** do not.

This same rule appears in **`GROUP BY`** and set operations like **`UNION`**. It does not alter three-valued logic in `WHERE`; to filter for `NULL`, continue using:

~~~sql
SELECT *
FROM bag_demo_orders
WHERE status IS NULL;
~~~

**Note:** how **`UNIQUE`** constraints handle multiple `NULL` values can differ across DBMSs and constraint options. Never infer `UNIQUE` constraint behavior solely from `DISTINCT` rules.

## 6. COUNT, SUM, and DISTINCT Inside Aggregate Functions

**`SELECT DISTINCT`** and **`COUNT(DISTINCT ...)`** perform two different tasks:

- **`SELECT DISTINCT`** removes duplicate rows from the **`SELECT` output**.
- **`COUNT(DISTINCT expression)`** counts the number of **non-`NULL`, distinct `expression` values** within the aggregate's input.

Example:

~~~sql
SELECT
    COUNT(*) AS all_rows,
    COUNT(status) AS non_null_status_rows,
    COUNT(DISTINCT status) AS unique_non_null_statuses,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM bag_demo_orders;
~~~

| all_rows | non_null_status_rows | unique_non_null_statuses | unique_customers |
| ---: | ---: | ---: | ---: |
| 7 | 5 | 2 | 4 |

Explanation:

- **`COUNT(*) = 7`**: counts every row, including rows with `NULL`.
- **`COUNT(status) = 5`**: skips the two rows where `status` is `NULL`, yet **still counts every occurrence** of `paid` and `pending`.
- **`COUNT(DISTINCT status) = 2`**: there are two non-`NULL` statuses (`paid` and `pending`).
- **`COUNT(DISTINCT customer_id) = 4`**: four distinct customers placed orders.

Another comparison:

~~~sql
SELECT
    SUM(amount) AS sum_all_amount,
    SUM(DISTINCT amount) AS sum_distinct_amount
FROM bag_demo_orders;
~~~

| sum_all_amount | sum_distinct_amount |
| ---: | ---: |
| 620000 | 270000 |

**`SUM(amount)`** sums all seven orders. **`SUM(DISTINCT amount)`** adds only the distinct amounts **`50000 + 100000 + 120000`**, counting each value once regardless of how many orders share that amount. Consequently, **`SUM(DISTINCT amount)` is usually not the right fix when a `JOIN` multiplies rows in a revenue calculation**. Two completely valid orders can have identical amounts and still need to be summed twice.

When grouping is present, `DISTINCT` inside an aggregate function is evaluated **within each group**:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    COUNT(DISTINCT amount) AS different_amount_count,
    SUM(amount) AS total_amount
FROM bag_demo_orders
GROUP BY customer_id
ORDER BY customer_id;
~~~

Customer **40** has **two orders** both worth 100000, so **`order_count = 2`**, **`different_amount_count = 1`**, and **`total_amount = 200000`**. This shows that "two equal values" does not mean "one transaction."

## 7. How Are GROUP BY and DISTINCT Similar, and How Do They Differ?

Both queries below produce a unique list of `customer_id`s:

~~~sql
SELECT DISTINCT customer_id
FROM bag_demo_orders;
~~~

~~~sql
SELECT customer_id
FROM bag_demo_orders
GROUP BY customer_id;
~~~

Yet their primary purposes differ:

| Characteristic | DISTINCT | GROUP BY |
| --- | --- | --- |
| Typical question | "What are the distinct output rows?" | "What are the summary metrics for each group?" |
| Handling `NULL` | Duplicate `NULL`s merge | Rows sharing `NULL` grouping keys are placed into one group |
| Aggregate functions | `DISTINCT` can be used inside aggregate arguments | Typically paired with `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` |
| Output when selecting only grouping columns | One row per distinct tuple | One row per distinct tuple |

For example, to count how many orders have each status:

~~~sql
SELECT status, COUNT(*) AS order_count
FROM bag_demo_orders
GROUP BY status
ORDER BY status NULLS LAST;
~~~

The result is **`paid = 3`**, **`pending = 2`**, **`NULL = 2`**. **`SELECT DISTINCT status`** can only list the status values, whereas `COUNT` per group tells you their multiplicities.

**`GROUP BY`** is not a drop-in replacement for every use of `DISTINCT`. When you need **one representative row** from rows that differ in `order_id`/`amount`, you must specify *which row to pick*; grouping by `customer_id` and arbitrarily picking an `order_id` is forbidden in standard SQL.

## 8. How Can a JOIN Increase Row Multiplicity?

**`JOIN`** does not deduplicate automatically. Each row from the left table pairs with **every** matching row in the right table. Hence a `JOIN` result can have more rows than either input table.

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.amount,
    i.product_id,
    i.quantity
FROM bag_demo_orders AS o
JOIN bag_demo_order_items AS i
    ON i.order_id = o.order_id
ORDER BY o.order_id, i.product_id;
~~~

Order **1** has two products (101 and 102), so order 1's columns from `orders` appear **twice** in the `JOIN` output. Orders 2–7 each have one line item, giving **8 rows** total.

If you omit `product_id` and `quantity` from the `SELECT` list:

~~~sql
SELECT o.order_id, o.customer_id, o.amount
FROM bag_demo_orders AS o
JOIN bag_demo_order_items AS i
    ON i.order_id = o.order_id
ORDER BY o.order_id;
~~~

The result still has **8 rows**. In it, **`(1, 10, 100000)`** appears **twice**, because `DISTINCT` was not requested. Those identical rows originated from **two distinct line items**.

### Why Is Summing Amounts After a JOIN Easily Wrong?

~~~sql
SELECT SUM(o.amount) AS possibly_overcounted
FROM bag_demo_orders AS o
JOIN bag_demo_order_items AS i
    ON i.order_id = o.order_id;
~~~

This query adds **order 1's `amount` twice** because it has two products. On the sample data, the sum is **720000**, whereas the true sum of the seven orders is **620000**.

Do not try to fix this by writing **`SUM(DISTINCT o.amount)`**: orders 1, 3, 6, and 7 all have `amount = 100000` and must each be counted separately. The right fix depends on what you want to measure:

**Total amount across orders, without joining the line-item table:**

~~~sql
SELECT SUM(amount) AS total_amount
FROM bag_demo_orders;
~~~

**Total amount of orders that have at least one line item:**

~~~sql
SELECT SUM(o.amount) AS total_amount
FROM bag_demo_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM bag_demo_order_items AS i
    WHERE i.order_id = o.order_id
);
~~~

**`EXISTS`** checks for matching rows without multiplying order occurrences. If your goal is to sum from actual line items, compute **quantity × unit price stored on each line item**, then group at the right level; never sum an order-level total repeatedly per line item.

### COUNT(*) vs. COUNT(DISTINCT key) After a JOIN

~~~sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT o.order_id) AS distinct_orders
FROM bag_demo_orders AS o
JOIN bag_demo_order_items AS i
    ON i.order_id = o.order_id;
~~~

| joined_rows | distinct_orders |
| ---: | ---: |
| 8 | 7 |

These answer two different questions: how many **joined row pairs** matched, and how many **distinct orders appeared after joining**. `COUNT(DISTINCT key)` is very useful for the second question; it does not automatically make sums over parent-row attributes accurate.

## 9. UNION and UNION ALL: Two Ways to Combine Results

To combine results from two queries with matching column counts and compatible data types, SQL provides **`UNION`** and **`UNION ALL`**.

~~~sql
SELECT customer_id
FROM bag_demo_orders
WHERE status = 'paid'

UNION ALL

SELECT customer_id
FROM bag_demo_orders
WHERE amount >= 100000;
~~~

The first branch returns **`[10, 10, 20]`**. The second branch returns **`[10, 10, 20, 40, 40]`**. **`UNION ALL`** keeps all occurrences from both branches, returning **8 rows** with multiplicities:

| customer_id | Count in UNION ALL |
| ---: | ---: |
| 10 | 4 |
| 20 | 2 |
| 40 | 2 |

Replacing **`UNION ALL`** with **`UNION`** leaves only **three values**: `10`, `20`, `40`. **`UNION`** removes duplicate rows across the combined result by default; you can think of it as equivalent to **`UNION DISTINCT`**.

| Operator | Duplicate Handling |
| --- | --- |
| UNION ALL | Keeps every occurrence from both branches |
| UNION (DISTINCT) | Keeps each distinct row only once |

**Without `ORDER BY`, never assume result order** from `UNION` or `UNION ALL`, regardless of the order in which branches are written. When combined output must be sorted, place an appropriate `ORDER BY` at the end of the combined query.

### Multiplicities in Set Operations

Under bag semantics, we can analyze these operations through the multiplicity of a value `x`. Let **a** and **b** be the multiplicities of `x` in the two inputs:

| Operation | Output Multiplicity of `x` |
| --- | --- |
| UNION ALL | `a + b` |
| UNION | `1` if `a + b > 0`, otherwise `0` |
| INTERSECT ALL | `min(a, b)` |
| INTERSECT | `1` if both `a` and `b > 0`, otherwise `0` |
| EXCEPT ALL | `max(a − b, 0)` |
| EXCEPT | `1` if `a > 0` and `b = 0`, otherwise `0` |

For example, given **`A = [A, A, B]`** and **`B = [A, C]`**:

- **`UNION ALL`** gives `[A, A, A, B, C]`.
- **`UNION`** gives `[A, B, C]`.
- **`INTERSECT ALL`** gives `[A]`.
- **`EXCEPT ALL`** gives `[A, B]`.

PostgreSQL supports **`INTERSECT ALL`** and **`EXCEPT ALL`**. Support and syntax for these two variants can differ in other DBMSs; consult your engine's documentation.

Example running `INTERSECT ALL` in PostgreSQL:

~~~sql
WITH
    left_input(x) AS (VALUES ('A'), ('A'), ('B')),
    right_input(x) AS (VALUES ('A'), ('C'))
SELECT x FROM left_input
INTERSECT ALL
SELECT x FROM right_input;
~~~

The result contains only one `A` row, because the left branch has two `A`s while the right branch has only one `A`. For default **`UNION`**, **`INTERSECT`**, and **`EXCEPT`**, duplicate rows (including matching `NULL`s) follow set-distinctness rules.

## 10. Interpreting Bag Semantics Operation by Operation

We can summarize how SQL operators affect multiplicities as follows:

| SQL Operation | How Is Multiplicity Handled? |
| --- | --- |
| `FROM` a single table | Each row appears with its multiplicity in the base input |
| `WHERE` | Rows evaluating to `TRUE` keep their multiplicity; others are dropped |
| `SELECT` expressions/columns | Distinct source rows may project to the same output row, summing their multiplicities |
| `INNER JOIN` | Each matching pair produces one row; multiple pairs can yield identical outputs |
| `UNION ALL` | Adds multiplicities from both inputs |
| `DISTINCT` | Reduces every multiplicity greater than `0` to `1` |
| `GROUP BY` | Emits one output row per grouping-key tuple; aggregates read all rows in each group |

Expressed concisely, let **m_R(r)** be the number of times row `r` appears in input `R`. For a projection selecting columns `X`, the multiplicity of output row `x` is:

\[
m_{\pi_X(R)}(x)
=\sum_{\{r:\,\pi_X(r)=x\}}m_R(r).
\]

In plain words: **sum the multiplicities of all source rows that project to the same result row** when keeping only columns `X`. This explains how duplicates can emerge even when the base table has a primary key.

With `INNER JOIN`, each pair of rows satisfying the join condition contributes a corresponding occurrence. For instance, if a key has **2 rows** in table A and **3 rows** in table B, joining on that key produces **2 × 3 = 6 rows** for that key. That is a consequence of matching pairs, not a bug in `JOIN`.

### Is SQL Always a Bag?

No. SQL lets you choose the semantics appropriate for each operation:

- A plain `SELECT` preserves duplicates.
- `SELECT DISTINCT` and `UNION` remove duplicates by default.
- `GROUP BY` collapses rows sharing grouping keys prior to aggregation.
- A table with a `PRIMARY KEY` prevents duplicate rows at the key level, yet projection or `JOIN` can still introduce duplicates in query output.

Thus, the accurate statement is that **SQL uses bag semantics by default for many query operations while providing operators to switch to set semantics when needed**.

## 11. When You Need One Representative Row per Group

A common real-world request is: "get the **single order** with the largest `amount` for each customer, along with that order's `order_id`." This is **not** simple duplicate removal. Orders for the same customer differ in `order_id` or `amount`; plain `DISTINCT` has no way to know which order you want to keep.

### Common Portable Approach: `ROW_NUMBER()`

~~~sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY amount DESC, order_id DESC
        ) AS rn
    FROM bag_demo_orders
)
SELECT customer_id, order_id, amount
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id;
~~~

**`PARTITION BY customer_id`** splits orders into partitions per customer. Within each partition, **`ORDER BY amount DESC, order_id DESC`** defines priority: highest amount first, breaking ties deterministically by largest `order_id`. **`ROW_NUMBER() = 1`** keeps exactly one representative order per customer.

### PostgreSQL-Specific Syntax: `DISTINCT ON`

PostgreSQL provides **`DISTINCT ON`**:

~~~sql
SELECT DISTINCT ON (customer_id)
    customer_id, order_id, amount
FROM bag_demo_orders
ORDER BY customer_id, amount DESC, order_id DESC;
~~~

Unlike standard `SELECT DISTINCT`, **`DISTINCT ON (customer_id)`** keeps the first row for each `customer_id` according to `ORDER BY`. In PostgreSQL, the `DISTINCT ON` expressions must match the leading `ORDER BY` expressions. Without sufficiently specific sorting, "the first row" can be non-deterministic. **`DISTINCT ON` is not universal standard SQL across DBMSs**; when portability matters, prefer `ROW_NUMBER()`.

### Use `GROUP BY` When You Only Need Summary Metrics

If you do not need a representative `order_id` and only want **each customer's highest order amount**, write:

~~~sql
SELECT
    customer_id,
    MAX(amount) AS max_order_amount
FROM bag_demo_orders
GROUP BY customer_id
ORDER BY customer_id;
~~~

Choose among `DISTINCT`, `GROUP BY`, and `ROW_NUMBER()` based on **what the question means**, not merely because all three can return fewer rows.

## 12. DISTINCT, ORDER BY, and LIMIT

Deduplication **does not imply sorting**. If you need an ascending list of customer IDs:

~~~sql
SELECT DISTINCT customer_id
FROM bag_demo_orders
ORDER BY customer_id ASC;
~~~

If adding `LIMIT`:

~~~sql
SELECT DISTINCT customer_id
FROM bag_demo_orders
ORDER BY customer_id ASC
LIMIT 2;
~~~

The result is **10** and **20**. If you omit `ORDER BY`, SQL makes no guarantee about which two values appear first. This is especially important for pagination.

In PostgreSQL, with **`SELECT DISTINCT`**, any expression used in `ORDER BY` must appear in the `SELECT` list. For instance, to list each `customer_id` once sorted by their largest order, express the requirement with `GROUP BY`:

~~~sql
SELECT
    customer_id,
    MAX(amount) AS largest_order_amount
FROM bag_demo_orders
GROUP BY customer_id
ORDER BY largest_order_amount DESC, customer_id ASC;
~~~

Adding **`amount`** directly to `SELECT DISTINCT` just to `ORDER BY amount` changes the deduplication key to **`(customer_id, amount)`**; a customer with multiple order amounts will then appear multiple times. That is a **semantic change**, not just a display tweak.

## 13. Processing Cost and Choosing the Right Tool

To execute `DISTINCT`, the DBMS typically must identify identical rows via mechanisms like **sorting** or **hash tables**. This work can consume significant CPU, memory, and time on large inputs. The query optimizer can sometimes skip the work if keys or constraints already prove uniqueness.

Therefore, do not sprinkle `DISTINCT` into every query out of habit. Determine first:

1. **What is the unit of output?** Does each row represent a customer, an order, a line item, or a value combination?
2. **Why do repeated occurrences exist?** True duplicate source rows, projection dropping a key, or a one-to-many / many-to-many `JOIN`?
3. **Should multiplicities be preserved?** Counting transactions, units sold, or total revenue usually requires keeping exact multiplicities.
4. **Do you need one representative per criterion?** If so, define `ORDER BY` and use `ROW_NUMBER()`/`DISTINCT ON` instead of plain `DISTINCT`.

A handy diagnostic query to locate repeated values:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS occurrences
FROM bag_demo_orders
GROUP BY customer_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, customer_id;
~~~

The output shows customers **10, 30, and 40** each have two orders. That is a valid business relationship, not necessarily dirty data.

When a relationship multiplies rows due to an under-constrained `JOIN`, inspect the **keys and `JOIN` conditions** rather than hiding abnormal results with `DISTINCT`. If the goal is merely checking whether related rows exist, **`EXISTS`** usually expresses intent more accurately than `JOIN` + `DISTINCT`.

## 14. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "If a table has a `PRIMARY KEY`, queries cannot return duplicates." | `PRIMARY KEY` enforces uniqueness at the key level. Dropping the key in `SELECT` or joining tables can still produce duplicate output rows. |
| "`SELECT DISTINCT a, b` deduplicates only `a`." | `DISTINCT` evaluates the **entire pair `(a, b)`**. |
| "`ORDER BY` sorts and removes duplicates." | `ORDER BY` only sorts; use `DISTINCT` or an appropriate operation to remove duplicates. |
| "`DISTINCT` drops `NULL`." | `SELECT DISTINCT` retains **one `NULL`** per matching tuple; `COUNT(DISTINCT col)` **does not count `NULL`**. |
| "`COUNT(col)` and `COUNT(*)` are always equal." | `COUNT(col)` skips rows where `col` is `NULL`; `COUNT(*)` counts all rows. |
| "A `JOIN` adding rows means corrupted duplicate data." | `JOIN` emits one row per **matching pair**; one-to-many and many-to-many relationships naturally multiply rows. |
| "`SUM(DISTINCT amount)` fixes doubled revenue." | It also drops equal amounts from genuinely distinct transactions, corrupting the sum. |
| "`UNION` and `UNION ALL` are equivalent." | `UNION` removes duplicates; `UNION ALL` retains all occurrences. |
| "`LIMIT` picks the first rows in insertion order." | Without an `ORDER BY`, result order is never guaranteed. |
| "`DISTINCT` picks each customer's newest row." | `DISTINCT` has no time-based representative selection rule; use `ROW_NUMBER()` or `DISTINCT ON` with explicit ordering. |

## 15. Reinforcement Practice

Use the three temporary tables created in Section 2 to write these queries yourself:

1. List each **`status`** once. Observe how `NULL` appears and compare the output with **`COUNT(DISTINCT status)`**.
2. Count the number of **distinct `customer_id`s** in `bag_demo_orders`, and compare with **`COUNT(*)`**.
3. Count orders per customer and keep only customers with **at least two orders**.
4. `JOIN` `bag_demo_orders` with `bag_demo_order_items` and explain why **`COUNT(*) = 8`** while **`COUNT(DISTINCT order_id) = 7`**.
5. Compute total **`amount`** across orders in two ways: directly from `bag_demo_orders` and after joining `bag_demo_order_items`. Explain the discrepancy.
6. Build one `customer_id` list for `paid` orders and one for orders with `amount >= 100000`. Combine with `UNION ALL`, then `UNION`, and explain why the row count changes.
7. From `bag_demo_tags`, compare the row counts returned by **`SELECT tag`** and **`SELECT DISTINCT tag`**. Pay attention to the two `NULL` rows.
8. Retrieve **the single highest-amount order per customer**, breaking ties in favor of the larger `order_id`. Compare `ROW_NUMBER()` results with PostgreSQL's `DISTINCT ON` syntax.
9. Write a query returning **each `customer_id` once**, sorted by **that customer's total `amount` descending**. Explain why `GROUP BY` and `SUM` are appropriate.

### Takeaways to Apply

In SQL, a row appearing multiple times can represent real business meaning: multiple orders by the same customer, multiple products on the same order, or multiple transactions with the same amount. **`SELECT` preserves multiplicities by default; `DISTINCT` reduces each distinct output row to one occurrence; `GROUP BY` aggregates by grouping keys; `JOIN` emits one occurrence per matching pair; `UNION ALL` sums occurrences while `UNION` removes duplicates by default.** Only when you clearly identify the unit of data and the query goal do you know when to preserve duplicates and when to eliminate them.
