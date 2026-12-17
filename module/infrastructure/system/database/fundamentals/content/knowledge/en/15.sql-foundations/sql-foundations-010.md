# Subqueries, EXISTS, and Common Table Expressions (CTEs): Introduction

> **Chapter:** SQL Foundations  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys and integrity constraints, normalization, core SQL, transactions, concurrency, indexing, and principles of selecting, joining, and operating on data.

## 1. When One Question Needs the Answer to Another Question

A sales system stores customers and orders in two separate tables. A manager asks:

- Which **paid** orders are larger than the **average value of paid orders**?
- Which customers have **at least one order**?
- Which customers have **no orders yet**?
- Which customers have a **paid total** of 200,000 or more?
- How can reports be written as readable steps instead of one long, hard-to-maintain SQL statement?
- If an exclusion list contains `NULL`, why can `NOT IN` produce surprising results?

To answer these, we often need an **intermediate result** and then use it in the next step. SQL provides three related tools:

1. **Subqueries**: a `SELECT` statement nested inside another SQL statement; it can return a single value, a single column of multiple rows, or a temporary relation within the query.
2. **`EXISTS` / `NOT EXISTS`**: checks **presence / absence** of rows matching a condition; usually well suited for expressing existential relationships.
3. **Common Table Expressions (CTEs)**: defines a named intermediate result via `WITH` for subsequent steps of **the same statement** to reference.

These three tools do not permanently create extra database tables. They are ways of **expressing queries**: the database management system (DBMS) builds an appropriate execution plan.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize and write subqueries in `SELECT`, `WHERE`, `HAVING`, and `FROM`.
2. Distinguish **uncorrelated** subqueries from **correlated subqueries**.
3. Distinguish **scalar** subqueries, single-column multi-row subqueries, and **derived tables**.
4. Use `IN`, `EXISTS`, and `NOT EXISTS` with accurate semantics, especially in the presence of `NULL`.
5. Explain why `EXISTS` is not the same as a `JOIN` returning every matching row.
6. Write CTEs with `WITH`, chain multiple CTEs, and understand their name scoping.
7. Recognize the structure of a recursive CTE using `WITH RECURSIVE`.
8. Test, inspect results, and evaluate performance without relying on absolute claims like “`EXISTS` is always faster than `IN`”.

## 2. Sample Dataset Used Throughout the Lesson

So results can be verified concretely, this lesson uses a small PostgreSQL dataset with four customers and five orders. Illustrative statements use PostgreSQL syntax; core ideas apply broadly, though some functions and syntax differ among DBMSs.

### 2.1. Creating the Customers Table

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    region_code VARCHAR(10) NOT NULL
);

INSERT INTO customers
    (customer_id, customer_name, region_code)
VALUES
    (1, 'An',   'BAC'),
    (2, 'Bình', 'NAM'),
    (3, 'Chi',  'BAC'),
    (4, 'Dũng', 'NAM');
```

| customer_id | customer_name | region_code |
|---:|---|---|
| 1 | An | BAC |
| 2 | Bình | NAM |
| 3 | Chi | BAC |
| 4 | Dũng | NAM |

### 2.2. Creating the Orders Table

```sql
CREATE TABLE sales_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELED')),
    created_on DATE NOT NULL
);

INSERT INTO sales_orders
    (order_id, customer_id, total_amount, status, created_on)
VALUES
    (101, 1, 120000.00, 'PAID',     DATE '2026-12-01'),
    (102, 1, 220000.00, 'DRAFT',    DATE '2026-12-03'),
    (103, 2,  60000.00, 'PAID',     DATE '2026-12-02'),
    (104, 2, 150000.00, 'PAID',     DATE '2026-12-04'),
    (105, 4,  30000.00, 'CANCELED', DATE '2026-12-05');
```

| order_id | customer_id | total_amount | status | created_on |
|---:|---:|---:|---|---|
| 101 | 1 | 120,000 | PAID | 2026-12-01 |
| 102 | 1 | 220,000 | DRAFT | 2026-12-03 |
| 103 | 2 | 60,000 | PAID | 2026-12-02 |
| 104 | 2 | 150,000 | PAID | 2026-12-04 |
| 105 | 4 | 30,000 | CANCELED | 2026-12-05 |

From this data:

- **An** has two orders, one of which is `PAID`.
- **Bình** has two orders, both `PAID`.
- **Chi** has no orders yet.
- **Dũng** has one `CANCELED` order and no `PAID` orders yet.

There are **5 orders** in total and **3 PAID orders**. The average amount of the three PAID orders is \((120000+60000+150000)/3=110000\). All following examples use this exact dataset unless explicitly noted as creating another table for illustration.

### 2.3. Identify the Result Grain Before Querying

A result row can represent:

- **An order**, e.g., finding orders above the average.
- **A customer**, e.g., finding customers with at least one paid order.
- **A customer group**, e.g., total amount per customer.
- **A global value**, e.g., average paid order value.

Determining the right **result grain** avoids unexpectedly multiplying rows when replacing subqueries with `JOIN`.

## 3. What Is a Subquery?

A **subquery** is a query expression nested inside an outer SQL statement. At a basic level, it is commonly enclosed in parentheses:

```sql
SELECT ...
FROM ...
WHERE some_column > (
    SELECT ...
    FROM ...
);
```

The **inner** query produces a value or set of values for the **outer** query to use. Depending on placement and operator, a subquery's output can be viewed as:

| Result Shape | Example Position | Used For What? |
|---|---|---|
| **Single value** (*scalar subquery*) | `SELECT`, comparison in `WHERE` | Comparing a number against an average |
| **Single column, multiple rows** | `IN (SELECT ...)` | Checking whether a value belongs to a set |
| **Multiple columns/rows** | `FROM (SELECT ...) AS x` | Creating a derived table to join/filter/aggregate further |
| **Row existence** | `EXISTS (SELECT ...)` | Checking whether at least one row satisfies a condition |

A subquery can be **uncorrelated** (uses no outer-query columns) or **correlated** (references columns from the outer query). Distinguish those two axes: an `EXISTS` subquery is often correlated, yet not every correlated subquery uses `EXISTS`.

### 3.1. Reading in Logical Order

With the example:

```sql
SELECT order_id, total_amount
FROM sales_orders
WHERE total_amount > (
    SELECT AVG(total_amount)
    FROM sales_orders
    WHERE status = 'PAID'
);
```

**Semantically**, we read:

1. The subquery computes the average of PAID orders, equal to **110,000**.
2. The outer query picks orders with `total_amount > 110000`.
3. Result includes orders **101, 102, 104**; order 102 still appears because the **outer** query has not filtered `status = 'PAID'`.

This does not mean the DBMS always physically runs the subquery first in that exact sequence. The optimizer can transform the plan whenever results remain equivalent.

### 3.2. Filters at Two Levels Have Two Responsibilities

To find **only PAID orders** larger than the **average of PAID orders**:

```sql
SELECT order_id, total_amount
FROM sales_orders
WHERE status = 'PAID'
  AND total_amount > (
      SELECT AVG(total_amount)
      FROM sales_orders
      WHERE status = 'PAID'
  )
ORDER BY order_id;
```

Only **101 (120,000)** and **104 (150,000)** remain.

Do not mistakenly assume a filter inside a subquery automatically applies to the outer query. Define the scope of each condition explicitly.

## 4. Scalar Subqueries

A scalar subquery must return **exactly one column** and is used where **a single value** is expected.

```sql
SELECT
    order_id,
    total_amount,
    (SELECT AVG(total_amount)
     FROM sales_orders
     WHERE status = 'PAID') AS average_paid_amount
FROM sales_orders
ORDER BY order_id;
```

On the sample data, every row displays the same `average_paid_amount = 110000`. This illustrates a subquery inside the `SELECT` list.

### 4.1. What Happens If a Scalar Subquery Returns Multiple Rows?

Invalid example for a scalar context:

```sql
-- PostgreSQL: errors because the subquery returns more than one row.
SELECT order_id
FROM sales_orders
WHERE total_amount = (
    SELECT total_amount
    FROM sales_orders
    WHERE status = 'PAID'
);
```

There are **three** PAID orders, so the subquery returns three values: `120000`, `60000`, `150000`. In PostgreSQL, a scalar `= (subquery)` expression requires at most one row; multiple rows cause an error rather than “picking one row randomly”.

How to fix depending on the question:

- **Comparing against an aggregate:** use `AVG`, `MIN`, or `MAX` when semantically fitting.
- **Comparing against a set of values:** use `IN (SELECT ...)` or `EXISTS`.
- **Picking one row by clear criteria:** use deterministic ordering and row-limiting syntax per DBMS.

Never blindly tack on `LIMIT 1` just to silence the error if you do not know **which row** is right for the business rule.

### 4.2. What If the Scalar Subquery Returns 0 Rows?

Under standard SQL semantics, a scalar subquery returning zero rows evaluates to `NULL`. Example:

```sql
SELECT
    (SELECT total_amount
     FROM sales_orders
     WHERE order_id = -999) AS missing_amount;
```

Result: `missing_amount = NULL`. Comparing `total_amount > NULL` yields **UNKNOWN**, and `WHERE` drops the row.

**Distinction:** an aggregate query without `GROUP BY` like `SELECT COUNT(*) FROM ... WHERE ...` still returns **one row** with `COUNT(*) = 0` when zero rows match. For `AVG(...)`, one row is still returned, yet the aggregated value is normally `NULL` when no non-NULL inputs exist.

### 4.3. Scalar Values in the WHERE Clause

Example fetching PAID orders larger than average:

```sql
SELECT o.order_id, o.total_amount
FROM sales_orders AS o
WHERE o.status = 'PAID'
  AND o.total_amount > (
      SELECT AVG(x.total_amount)
      FROM sales_orders AS x
      WHERE x.status = 'PAID'
  )
ORDER BY o.order_id;
```

Here the subquery **does not reference any column of `o`**. We call it an **uncorrelated subquery**.

## 5. Single-Column Multi-Row Subqueries with IN

When a subquery returns **a set of values** of compatible type, `IN` tests set membership.

Question: **which customers have at least one PAID order?**

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM sales_orders AS o
    WHERE o.status = 'PAID'
)
ORDER BY c.customer_id;
```

The subquery produces customer IDs **1, 2, 2**. Even though ID 2 appears twice, `IN` merely checks whether each customer's ID belongs to the set; it **does not multiply rows of `customers` by how many times an ID is returned**.

Result:

| customer_id | customer_name |
|---:|---|
| 1 | An |
| 2 | Bình |

### 5.1. IN Differs from JOIN in Returned Row Count

Writing an equijoin directly:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
JOIN sales_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

This produces **3 rows**: An once, Bình twice. Because Bình has **two PAID orders**, JOIN emits two pairs; `IN` only tests whether the customer's value is in the ID set.

If the question is **“which customers?”** and wants one row per customer, `IN`, `EXISTS`, or a `JOIN` with proper aggregation/deduplication is clearer. Never default to `JOIN` and slap on `DISTINCT` without defining the result unit.

### 5.2. You Do Not Need DISTINCT Inside the Subquery for IN to Work

```sql
SELECT customer_id
FROM customers
WHERE customer_id IN (
    SELECT customer_id
    FROM sales_orders
    WHERE status = 'PAID'
);
```

The subquery may return duplicate ID 2; the meaning “is it in the set?” does not change. The optimizer handles it accordingly. You may use `DISTINCT` when needed for another reason, yet it is **not mandatory** for `IN` correctness.

### 5.3. Use IN Only When Semantics Are Set Membership

“Get customers with PAID orders” fits `IN`. However, when you need **the total amount of each order**, `IN` alone is insufficient: query the orders table directly or `JOIN` to bring in the corresponding columns.

## 6. EXISTS: What Matters Is Having at Least One Row

`EXISTS (subquery)` is a **Boolean predicate** returning:

- **TRUE** if the subquery returns at least one row.
- **FALSE** if the subquery returns zero rows.

`EXISTS` does not return column values and **does not evaluate to UNKNOWN** merely because the subquery result is empty or contains `NULL`. Conditions **inside** the subquery still obey SQL three-valued logic.

### 6.1. Writing EXISTS to Find Customers with PAID Orders

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Result is again **An (1)** and **Bình (2)**.

How to read it:

> Keep customer `c` if **there exists at least one** order `o` such that the order's customer ID equals that customer's ID and status is PAID.

This is a **correlated subquery** because `o.customer_id = c.customer_id` references column `c.customer_id` from the outer query.

### 6.2. Why Do People Often Write SELECT 1 Inside EXISTS?

In the example:

```sql
EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
```

the value `1` **is not** an order ID and does not mean the DBMS must return the number 1. It is simply a convention stating **specific columns do not matter**; only row existence matters.

In many contexts, `SELECT *` or `SELECT NULL` carries the exact same existence meaning:

```sql
-- PostgreSQL: EXISTS is TRUE even when the SELECT expression is NULL,
-- as long as the inner query actually has at least one row.
SELECT EXISTS (
    SELECT NULL
    FROM sales_orders
    WHERE order_id = 101
) AS order_exists;
```

Result: `TRUE`. Some specialized subquery syntaxes may impose rules on the SELECT list; at an introductory level, `SELECT 1` is familiar and readable.

### 6.3. EXISTS Does Not Require Retrieving All Inner Columns

If the goal is “does an order exist?”, you **do not need** to carry `order_id`, `total_amount`, or `status` of every order into the result. `EXISTS` expresses **existence checking** cleanly, matching the *semi-join* concept in query theory.

Some DBMSs use a *semi join* plan or equivalent rewrite. However, **never claim the DBMS physically executes a separate inner query per customer** or always short-circuits the way you imagine: execution strategy is chosen by the optimizer.

## 7. NOT EXISTS: Finding Entities Without Related Rows

`NOT EXISTS` is the negation of existence checking: it returns TRUE when the subquery has **zero rows** satisfying the condition.

### 7.1. Customers Who Have Never Placed Any Order

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **Chi (3)**. Dũng has no PAID orders, yet still has **CANCELED order 105**, so Dũng does not belong to “never placed any order”.

### 7.2. Customers Without Any PAID Order

Just adjust the inner condition:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Result: **Chi (3)** and **Dũng (4)**.

The difference lies in **how a related row is defined**:

- `NOT EXISTS` over all orders → customers **without any orders at all**.
- `NOT EXISTS` with `PAID` only → customers **without any paid orders**.

### 7.3. Reading NOT EXISTS Without Confusing Negation

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
```

Do not read this as “there exists a non-PAID order”. This SQL means:

> **There does not exist any PAID order for this customer.**

Two different statements:

- **Has no PAID order**: true for Chi and Dũng.
- **Has a non-PAID order**: true for An (DRAFT) and Dũng (CANCELED), false for Chi.

Distinguishing negation **outside EXISTS** from negation **inside the inner predicate** prevents major logic bugs.

## 8. The NULL Trap of NOT IN and Using NOT EXISTS

One of the most common SQL bugs is using `NOT IN` on a list containing `NULL`. In SQL, ordinary comparisons with `NULL` return `UNKNOWN`.

To illustrate, create an independent exclusion table:

```sql
CREATE TABLE campaign_exclusions (
    customer_id INTEGER,
    reason VARCHAR(100) NOT NULL
);

INSERT INTO campaign_exclusions (customer_id, reason)
VALUES
    (2,    'Không gửi chiến dịch'),
    (NULL, 'Chưa xác định khách hàng');
```

**Assumption:** `customer_id` is nullable to illustrate missing data. In real designs, if every exclusion must reference a known customer, consider `NOT NULL` and an FK per business rules.

### 8.1. NOT IN with NULL

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT e.customer_id
    FROM campaign_exclusions AS e
)
ORDER BY c.customer_id;
```

With the sample data, this query **returns zero rows**.

Why?

- For Bình (ID 2), the list contains 2; `2 NOT IN (2, NULL)` is FALSE.
- For An (ID 1), 1 does not match 2, yet comparing against the `NULL` element leaves it undecided; `1 NOT IN (2, NULL)` evaluates to UNKNOWN.
- Likewise Chi (3) and Dũng (4) evaluate to UNKNOWN.
- `WHERE` keeps only TRUE; it drops both FALSE and UNKNOWN.

The DBMS did not “forget” the remaining customers. The query carries three-valued logic semantics unlike the naive intuition “ID not in the list of numbers I see”.

### 8.2. NOT EXISTS Avoids the NULL Issue in the Lookup Table

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM campaign_exclusions AS e
    WHERE e.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **An (1), Chi (3), Dũng (4)**.

The row `e.customer_id = NULL` does not match any known customer ID, so it cannot produce a row satisfying `e.customer_id = c.customer_id`. `EXISTS` evaluates to FALSE when no row matches, and `NOT EXISTS` flips it to TRUE.

### 8.3. If You Still Want to Use NOT IN

Because `customers.customer_id` is a non-`NULL` primary key, you can filter `NULL` out of the subquery:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT e.customer_id
    FROM campaign_exclusions AS e
    WHERE e.customer_id IS NOT NULL
)
ORDER BY c.customer_id;
```

The result is also **1, 3, 4**.

However, when **the left-side column is also nullable**, or the meaning of “no related row” is subtle, re-evaluate the semantics carefully. `NOT EXISTS` usually expresses **no matching record exists** more directly. Never turn that into a dogma that “`NOT EXISTS` is always faster than every form of `NOT IN`”; performance is a separate question.

### 8.4. Summary Truth Table

| Expression | Logical Result |
|---|---|
| `1 IN (1, NULL)` | TRUE |
| `3 IN (1, NULL)` | UNKNOWN |
| `1 NOT IN (1, NULL)` | FALSE |
| `3 NOT IN (1, NULL)` | UNKNOWN |
| `EXISTS (SELECT 1 WHERE 1 = 1)` | TRUE |
| `EXISTS (SELECT 1 WHERE 1 = 2)` | FALSE |
| `NOT EXISTS (SELECT 1 WHERE 1 = 2)` | TRUE |

This table uses PostgreSQL semantics. For `SELECT` statements without `FROM`, some DBMSs require specific syntax, yet the underlying rules of `EXISTS`, `NOT EXISTS`, and three-valued logic remain essential to understand.

## 9. Correlated Subqueries

A correlated subquery contains **at least one reference to the outer query**. Example:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM sales_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM customers AS c
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_count |
|---:|---|---:|
| 1 | An | 2 |
| 2 | Bình | 2 |
| 3 | Chi | 0 |
| 4 | Dũng | 1 |

The subquery uses `c.customer_id` from the outer query, so the count **semantically** depends on the customer currently being considered.

### 9.1. Alias Scope and Reading

- `c` is the customer alias in the outer query.
- `o` is the order alias valid only inside the subquery.
- `o.customer_id = c.customer_id` is the **correlation predicate**.
- `COUNT(*)` without `GROUP BY` returns **one row containing the count**, including 0.

Using distinct aliases at each level avoids mistaken column references. Never reuse the same alias `o` in both outer query and subquery if doing so makes the SQL confusing.

### 9.2. Finding Orders Larger Than That Customer's Own Average

```sql
SELECT o.order_id, o.customer_id, o.total_amount
FROM sales_orders AS o
WHERE o.total_amount > (
    SELECT AVG(x.total_amount)
    FROM sales_orders AS x
    WHERE x.customer_id = o.customer_id
)
ORDER BY o.order_id;
```

Customer-by-customer breakdown:

- An: two orders 120,000 and 220,000; average **170,000** → order **102** exceeds average.
- Bình: two orders 60,000 and 150,000; average **105,000** → order **104** exceeds average.
- Dũng: one order 30,000; average also 30,000 → not greater.
- Chi has no orders, so no outer row exists to check.

Result: **order_id 102 and 104**.

Here the subquery cannot be treated as **one global average** across all customers, because it references `o.customer_id` of the current row. The optimizer may still transform it into a grouped join/aggregation plan if beneficial.

### 9.3. Correlated Does Not Mean Slow in Every Case

Correlated phrasing **can** lead to repeated lookups or computations under some plans; however, modern DBMSs can decorrelate into semi-joins, anti-joins, or hash joins depending on the query. Evaluate performance using real data, indexes, and `EXPLAIN`, not just by spotting an outer column reference.

## 10. Subqueries in FROM: Derived Tables

A subquery in `FROM` is treated as a row source with output columns. You generally must give it an **alias** for clean referencing and cross-DBMS compatibility.

Example counting orders per customer in an intermediate result:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(s.order_count, 0) AS order_count
FROM customers AS c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS order_count
    FROM sales_orders
    GROUP BY customer_id
) AS s
    ON s.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Result: **2, 2, 0, 1** for An, Bình, Chi, Dũng.

### 10.1. Why Use LEFT JOIN and COALESCE?

Derived table `s` only has rows for customers **who have orders**: IDs 1, 2, and 4. Chi (ID 3) does not appear in `s`.

- `LEFT JOIN` keeps every `customers` row.
- For Chi, columns of `s` are `NULL` in the outer join result.
- `COALESCE(s.order_count, 0)` displays 0 per the rule “no orders means count is 0”.

Using `INNER JOIN` instead of `LEFT JOIN` would make Chi disappear—which might be right or wrong depending on the report requirement.

### 10.2. How Does a Derived Table Differ from a Physical Table?

`(SELECT ... GROUP BY ...) AS s` is a **temporary source within the current SQL statement**, not a `CREATE TABLE`. It has no independent lifecycle after the statement finishes. The optimizer executes the steps according to an appropriate plan without necessarily materializing the entire derived table.

### 10.3. When Should You Use a Derived Table?

- Need to pre-aggregate before joining to avoid multiplying row counts.
- Need to name calculated columns before filtering on them.
- Need to limit one query layer before further filtering/aggregation.
- Want to clarify “what each intermediate result row represents”.

When nesting gets too deep, named CTEs usually make SQL easier to read.

## 11. Subqueries in HAVING

`HAVING` filters **groups** after `GROUP BY` per query semantics. A subquery can supply a global threshold to compare against each group's aggregate value.

Question: which customers have a **total value across all orders**, regardless of status, greater than the **average single order value**?

```sql
SELECT
    o.customer_id,
    SUM(o.total_amount) AS customer_total
FROM sales_orders AS o
GROUP BY o.customer_id
HAVING SUM(o.total_amount) > (
    SELECT AVG(x.total_amount)
    FROM sales_orders AS x
)
ORDER BY o.customer_id;
```

All five orders sum to 580,000, so the **average single order** is 116,000. Customer totals:

- An: 120,000 + 220,000 = **340,000**.
- Bình: 60,000 + 150,000 = **210,000**.
- Dũng: 30,000.
- Chi has no orders and therefore **no group** in this query.

Result: **customers 1 and 2**.

Do not confuse **average per order** (116,000) with **average total per customer**. The two metrics differ in grouping and unit.

### 11.1. When to Filter in WHERE vs. HAVING?

- `WHERE` filters input rows **before logical aggregation**.
- `HAVING` filters groups **after logical aggregation**.

If only PAID orders are counted, put `WHERE o.status = 'PAID'` in the outer query and verify whether the threshold definition in the subquery must also adjust.

Queries with aggregates and no `GROUP BY` can also use `HAVING` depending on DBMS and syntax; at an introductory level, master the standard grouped model first.

## 12. What Is a CTE? Naming a Query Step

A **Common Table Expression (CTE)** is a named query expression usually written at the top of a statement with `WITH`:

```sql
WITH some_name AS (
    SELECT ...
)
SELECT ...
FROM some_name;
```

You can think of a CTE as a **named step** when expressing a question. That name is scoped **only to the statement containing WITH**; it does not create a permanent table.

CTEs help:

1. Break a large query into steps with clear meaning.
2. Name filtered or pre-aggregated input sets.
3. Avoid reading deeply nested parentheses of derived tables.
4. Reuse an intermediate result by name within the statement when semantically appropriate.
5. Write recursive queries in supporting DBMSs.

**A CTE is not automatically a fast cache, physical temporary table, or performance booster.** Optimization, inlining, or materialization depend on the DBMS, version, and query shape.

### 12.1. Simple CTE: PAID Orders

```sql
WITH paid_orders AS (
    SELECT order_id, customer_id, total_amount
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT order_id, customer_id, total_amount
FROM paid_orders
ORDER BY order_id;
```

Result: orders **101, 103, 104**.

Read in two steps:

1. `paid_orders` is the set of orders with status PAID.
2. The final query returns the needed columns from that set.

This CTE does nothing that direct `WHERE status='PAID'` couldn't write. Its value lies in **organizing logic** as questions grow larger.

### 12.2. CTEs Can Specify Explicit Column Names

```sql
WITH paid_stats(paid_order_count, paid_total) AS (
    SELECT COUNT(*), COALESCE(SUM(total_amount), 0)
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT paid_order_count, paid_total
FROM paid_stats;
```

Result: **paid_order_count = 3**, **paid_total = 330000**.

A column list after `paid_stats(...)` is handy when naming outputs centrally. Otherwise, we normally use column aliases inside the CTE's `SELECT`.

## 13. Chaining Multiple CTEs into a Readable Analytical Flow

Question: for **every customer**, show **PAID order count** and **PAID total amount**; customers without PAID orders must show 0.

Split into two CTEs:

```sql
WITH paid_orders AS (
    SELECT customer_id, total_amount
    FROM sales_orders
    WHERE status = 'PAID'
),
paid_by_customer AS (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count,
        SUM(total_amount) AS paid_total
    FROM paid_orders
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(p.paid_order_count, 0) AS paid_order_count,
    COALESCE(p.paid_total, 0) AS paid_total
FROM customers AS c
LEFT JOIN paid_by_customer AS p
       ON p.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | paid_order_count | paid_total |
|---:|---|---:|---:|
| 1 | An | 1 | 120,000 |
| 2 | Bình | 2 | 210,000 |
| 3 | Chi | 0 | 0 |
| 4 | Dũng | 0 | 0 |

### 13.1. Role of Each Step

- **`paid_orders`:** keeps only paid orders and needed columns.
- **`paid_by_customer`:** aggregates by customer ID, producing **one row** per customer with PAID orders.
- **Final query:** uses customers as the base set, `LEFT JOIN`s the aggregated CTE, and turns `NULL` into 0 per report definition.

The condition `status = 'PAID'` appears only in the first step; subsequent steps operate directly on the named set.

### 13.2. Declaration Order and Dependencies

In **non-recursive** CTEs, a CTE can normally reference any CTE declared **before** it. Here, `paid_by_customer` reads `paid_orders`.

Never imagine declared CTEs live for the entire session. A subsequent SQL statement cannot reference `paid_orders` unless it redefines the name or a real object with that name exists.

### 13.3. Derived Table or CTE?

Both can express the exact same transformation. For simple queries, a `FROM` derived table may be concise enough; for multiple named steps with dependencies, `WITH` is usually easier to inspect. Pick whichever makes **intent clearest** and has good **measured performance**, rather than following slogans.

## 14. CTEs and Aggregation: Preventing Duplicate Multiplication After JOIN

A common bug is joining multiple **one-to-many** relationships and then letting `SUM` multiply across matched pairs. CTEs help lock down **the right data grain** before joining.

Suppose the system expands to include line items and payment events. If an order has three line items and two payment events, joining both child tables straight to orders creates **3 × 2 = 6 rows** for one order. Summing `line_amount` over that joined output risks double-counting.

A clean way to express the intent:

```sql
-- Conceptual design example: order_items and payment_events
-- must exist in a system with that matching schema.
WITH item_totals AS (
    SELECT order_id, SUM(line_amount) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id, SUM(paid_amount) AS paid_total
    FROM payment_events
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.item_total, 0) AS item_total,
    COALESCE(p.paid_total, 0) AS paid_total
FROM sales_orders AS o
LEFT JOIN item_totals AS i ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p ON p.order_id = o.order_id;
```

**Note:** this illustrates query architecture when two child tables exist, and is not meant to run directly on the small dataset in section 2. Both `item_totals` and `payment_totals` are aggregated to **one row per order** before joining, preventing cross-multiplication between the two 1:N tables.

### 14.1. Using a CTE Does Not Automatically Deduplicate

If a CTE returns multiple rows for the same `order_id`, subsequent JOINs will still multiply rows. What matters is the **grain** and **key of the intermediate result**, not merely writing the keyword `WITH`.

### 14.2. CTEs Help Verify Steps Independently

When debugging, you can run just the `SELECT` inside one CTE, check row counts and aggregate values, and then assemble the full query. This helps debug multi-layer reports, provided checks run against the same data state as the final query.

## 15. Combining CTEs with EXISTS and NOT EXISTS

CTEs and `EXISTS` do not compete with each other. A CTE **names a data source**, while `EXISTS` **tests existence** against that source.

Example: find customers **without PAID orders**, defining PAID orders in one place:

```sql
WITH paid_orders AS (
    SELECT customer_id, order_id
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM paid_orders AS p
    WHERE p.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **Chi (3)** and **Dũng (4)**.

Here:

- `paid_orders` is a non-recursive CTE.
- The subquery inside `NOT EXISTS` is **correlated** because it references `c.customer_id`.
- `NOT EXISTS` checks that no matching PAID row exists in the CTE.

A CTE does not turn `NOT EXISTS` into a different operation; it simply separates the source definition from the final question.

### 15.1. Expressing “All Orders Are Paid” Must Watch Out for Empty Sets

Requirement: **customers who have orders and all of their orders are PAID**.

We can express this as:

1. **There exists at least one order** for the customer.
2. **There does not exist any non-PAID order** for the customer.

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status <> 'PAID'
)
ORDER BY c.customer_id;
```

Result: **Bình (2)**.

**Why is the first `EXISTS` needed?** Writing only `NOT EXISTS (non-PAID order)` would also match Chi (who has no orders)—because **no non-PAID order exists** for Chi. In mathematical logic, universal quantification over an empty set holds (*vacuous truth*). “Has at least one order and all are paid” must state both clauses explicitly.

In the example, `status` is `NOT NULL`. If status allowed `NULL`, `status <> 'PAID'` would not catch NULL; you must explicitly decide whether “unknown status” counts as unpaid.

## 16. Recursive CTEs: Reading Iterative Structures

A **non-recursive** CTE merely names an intermediate step. A **recursive** CTE builds results iteratively by repeatedly feeding previously produced rows into subsequent steps.

In PostgreSQL, syntax begins with `WITH RECURSIVE`. The simplest example generates numbers from 1 to 5:

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 1

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 5
)
SELECT n
FROM numbers
ORDER BY n;
```

Result:

| n |
|---:|
| 1 |
| 2 |
| 3 |
| 4 |
| 5 |

### 16.1. Two Parts of a Recursive CTE

- **Anchor member:** `SELECT 1` initializes the first row.
- **Recursive member:** `SELECT n + 1 FROM numbers WHERE n < 5` generates subsequent values from prior rows during recursive evaluation.
- `UNION ALL` combines rows from both parts per recursive query rules.
- **Termination condition:** `n < 5` prevents infinite generation.

This is a **bounded iterative model**, often used for org charts, hierarchical categories, or bounded link graphs.

### 16.2. Preventing Infinite Loops in Recursive CTEs

Removing `WHERE n < 5` in the example would generate values until hitting resource limits, data-type overflow, or DBMS safeguards. Always establish:

1. A business-valid termination condition.
2. Whether cycles can appear in the data.
3. Whether depth limits or visited-path cycle detection are required.
4. Whether the DBMS enforces recursion limits or has specific syntax.

An outer `LIMIT` **is not a universally reliable safeguard** against runaway recursive queries, especially if sorting or JOINs force the system to generate huge intermediate sets before limiting.

### 16.3. When to Study Deeper

This lesson introduces only the basic structure. When building employee–manager trees or parent–child categories, study further:

- Computing level order and depth.
- Detecting and handling cycles.
- Querying ancestors/descendants.
- Differences between `UNION` and `UNION ALL` regarding deduplication.
- Whether the DBMS guarantees/does not guarantee output order.

**Compatibility note:** SQL Server supports recursive CTEs without the `RECURSIVE` keyword used by PostgreSQL; SQLite supports `WITH RECURSIVE` in modern versions. Check target DBMS docs before copying syntax.

## 17. Subqueries, CTEs, and JOINs: Choosing by Intent

A requirement can often be expressed in multiple ways. Choose based on **semantics, readability, and execution plan**, not shortest SQL line count.

| Question | Usually Clear Expression | Why |
|---|---|---|
| Which orders exceed average? | Scalar subquery in `WHERE` | Needs one shared threshold |
| Which customers have PAID orders? | `EXISTS` or `IN` | Only checking related-record presence |
| Which customers have no orders? | `NOT EXISTS` | Direct negation of existence |
| Show each order with customer name | `JOIN` | Need column data from both tables |
| PAID total per customer including unpaid customers | Derived table/CTE aggregation + `LEFT JOIN` | Lock one row per customer before joining |
| Multiple named filtering/aggregation steps | `WITH` | Organizes logic and eases verification |
| Multi-level parent–child hierarchies | Recursive CTE or suitable mechanism | Iterative traversal along links |

**No single approach always wins on performance.** Two different SQL statements can compile to identical plans in the DBMS; conversely, a multi-step CTE may be materialized or inlined differently across versions and contexts.

### 17.1. Performance of IN vs. EXISTS

A rule-of-thumb myth claims “`EXISTS` is always faster than `IN`”. That statement is **oversimplified**. Given equivalent predicates and matching types, many DBMSs optimize both into a semi-join. Choose based on:

- Whether the question compares **a value against a set** or asks **whether related records exist**.
- Whether `NULL` values or empty sets can occur.
- Whether filters and join columns are clear.
- What actual plans and data reveal.

For negation, `NOT EXISTS` is usually **clearer semantically and safer** when subsets might contain `NULL`, though outer columns and constraints must still be checked.

### 17.2. Performance of CTEs

In PostgreSQL, CTE handling has evolved across versions: non-recursive, side-effect-free CTEs can be **inlined into the outer query** in many situations, while others may be materialized. PostgreSQL also supports `MATERIALIZED` / `NOT MATERIALIZED` hints where appropriate.

At an introductory level, remember:

- `WITH` **does not guarantee** creating a temporary table that makes reuse faster.
- Referencing a CTE multiple times **does not inherently** share the same cost across all DBMSs.
- Recursive CTEs follow different evaluation rules from regular CTEs.
- Use `EXPLAIN`, statistics, and representative data to verify whenever performance matters.

## 18. Query Optimization: Keys, Indexes, Row Counts, and EXPLAIN

### 18.1. Correlated Predicates Can Be Supported by Indexes

The `EXISTS` examples use:

```sql
WHERE o.customer_id = c.customer_id
  AND o.status = 'PAID'
```

In PostgreSQL, a suitable index might be:

```sql
CREATE INDEX idx_sales_orders_customer_status
    ON sales_orders (customer_id, status);
```

This index **can** help locate orders for a customer in a specific status. Yet on a sample table with just five orders, the optimizer may prefer a sequential scan as cheaper. Never assume creating an index forces every `EXISTS` to use it.

### 18.2. COUNT and EXISTS Have Different Goals

```sql
-- Question: does at least one order exist?
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
```

differs from:

```sql
-- Question: how many orders exist exactly?
SELECT COUNT(*)
FROM sales_orders AS o
WHERE o.customer_id = c.customer_id
```

If you only need **yes/no**, `EXISTS` is more direct. If you actually need the count, use `COUNT`. Avoid forcing the DB to compute full counts merely out of a `COUNT(*) > 0` habit, though final performance judgments should inspect real plans.

### 18.3. Observing Plans with EXPLAIN

```sql
EXPLAIN
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

PostgreSQL may show nodes like `Seq Scan`, `Index Scan`, `Hash Join`, or equivalent join forms depending on statistics/settings. **Do not predict a single fixed plan** across all environments.

`EXPLAIN ANALYZE` actually executes the query to measure it; on read-only `SELECT`s in test environments this is generally safe, whereas on data-modifying statements it creates real effects. When inspecting live production systems, follow proper procedures and permissions.

### 18.4. Signs to Review a Query

- The SQL produces unexpectedly large row counts after `JOIN`.
- A scalar subquery returns multiple rows and throws an error.
- `EXISTS` lacks a correlation predicate, keeping or dropping all customers uniformly.
- `NOT IN` operates on a column containing `NULL`.
- A CTE hides an aggregation operating at the wrong grain.
- Too many nested subquery layers hinder verification.
- Indexes on foreign keys or key filter columns haven't been evaluated.
- A recursive CTE lacks termination conditions or cycle handling.

Verify **business correctness** first before tuning execution plans.

## 19. Security, Scope, and Maintainability

### 19.1. Subqueries Do Not Replace Authorization

An `EXISTS` query can confirm “a customer has orders”, yet **does not prove the current user has permission to view those orders**. APIs must authenticate identity, enforce scope, and apply security filters before returning data.

### 19.2. Use Parameters Instead of Concatenating SQL Strings

If an API receives `customer_id` from a user, pass it via **query parameters** per driver/DBMS syntax:

```sql
-- PostgreSQL prepared statement; $1 is an integer parameter.
PREPARE paid_orders_for_customer(INTEGER) AS
SELECT order_id, total_amount
FROM sales_orders
WHERE customer_id = $1
  AND status = 'PAID';

EXECUTE paid_orders_for_customer(1);
```

Avoid concatenating external strings directly into SQL; UI validation **never replaces** parameterized queries or authorization checks.

### 19.3. Do Not Treat Existence Checks as Business Locks

Suppose backend code checks:

```sql
SELECT EXISTS (
    SELECT 1
    FROM customers
    WHERE customer_id = 10
);
```

Even if TRUE returns, another write can update or delete data before the backend inserts a referencing record, depending on transactions. **FOREIGN KEY** is what enforces referential integrity at write time, and appropriate transactions/locks guard other concurrent invariants.

Similarly, checking `NOT EXISTS` before enrolling in a course **does not replace** a `UNIQUE` constraint preventing duplicate enrollments when two requests run concurrently.

### 19.4. CTEs Do Not Persist Across Multiple Statements

Example:

```sql
WITH paid_orders AS (
    SELECT * FROM sales_orders WHERE status = 'PAID'
)
SELECT COUNT(*) FROM paid_orders;
```

CTE `paid_orders` exists only within **that single statement**. If you need a reusable object across subsequent SQL statements, consider a `VIEW`, `MATERIALIZED VIEW`, temporary table, or permanent table, each with its own lifecycle and freshness semantics. Do not equate them with `WITH`.

## 20. Common Mistakes and How to Fix Them

**“A subquery always runs once before the outer query.”** Not always. Correlated queries logically depend on outer values; the optimizer can rewrite the plan. Separate **semantics** from **execution strategy**.

**“Using `=` with a multi-row subquery is fine.”** In scalar context, multiple rows error or are invalid depending on the DBMS. Use `IN`/`EXISTS` when testing against a set, or ensure the subquery yields one value.

**“`IN` makes customers repeat per order.”** No. `IN` checks membership; JOIN produces one output pair per matching row.

**“`EXISTS` checks that the SELECTed value is non-NULL.”** Wrong. It checks **whether at least one row exists**, regardless of what expression is selected in normal cases.

**“`NOT EXISTS` means having an unpaid order.”** Wrong. `NOT EXISTS (PAID order)` means **zero PAID orders exist**; it also holds for customers with no orders at all.

**“`NOT IN` always returns the logical complement of `IN`.”** With `NULL`, `UNKNOWN` causes rows to drop out. Consider `NOT EXISTS` or filtering NULL explicitly per business rules.

**“A named query in WITH is a physical table.”** CTEs have statement scope, not `CREATE TABLE` persistence or mandatory caching.

**“Using WITH is guaranteed faster than a subquery in FROM.”** No. The optimizer may inline or materialize either differently; measure plans, duration, and resources.

**“CTEs don't need column aliases because everyone knows the formula.”** Across multi-step analyses, name metrics and grain explicitly to avoid mixing `COUNT(*)` with `SUM(quantity)` or customer totals with per-order averages.

**“Recursive CTEs can omit a stopping condition.”** Wrong. Termination conditions, cycle detection, and resource limits are essential.

**“`COUNT(*) = 0` and `NOT EXISTS` work identically everywhere.”** They can express the same existence test in simple contexts, yet evaluation, optimization, and predicate scoping differ. Do not swap mechanically when grouping, `HAVING`, or multi-level references are present.

**“Rows without PAID orders should always be excluded from PAID total reports.”** Not necessarily. If **all customers** are requested, use `LEFT JOIN` and `COALESCE` to show 0 per report definition.

**“A customer with zero orders passing NOT EXISTS means bad data.”** No. Negating existence over an empty set is TRUE; add an explicit existence clause if at least one element is required.

**“Two similar-looking queries must have identical output and speed.”** SQL depends on NULLs, duplicates, filter scopes, data types, indexes, DBMS, and transaction state. Check edge cases before evaluating performance.

## 21. Practice Exercises

Use the three tables `customers`, `sales_orders`, and `campaign_exclusions` from earlier sections. Answers assume data has not been modified after setup.

### Exercise 1. Identifying Uncorrelated Subqueries

```sql
SELECT order_id
FROM sales_orders
WHERE total_amount > (
    SELECT AVG(total_amount)
    FROM sales_orders
);
```

**Question:** Is the subquery correlated? What is the average threshold?

*Answer:* **Uncorrelated** because it does not reference the outer table. Total of five orders is 580,000 so average is **116,000**. Orders exceeding the threshold are **101, 102, 104**.

### Exercise 2. Only PAID Orders Greater Than PAID Average

Write the SQL and predict the resulting IDs.

*Reference answer:*

```sql
SELECT order_id
FROM sales_orders
WHERE status = 'PAID'
  AND total_amount > (
      SELECT AVG(total_amount)
      FROM sales_orders
      WHERE status = 'PAID'
  )
ORDER BY order_id;
```

Result: **101, 104** because PAID average = **110,000**.

### Exercise 3. Multi-Row Scalar Subquery

Why is this statement inappropriate?

```sql
SELECT order_id
FROM sales_orders
WHERE total_amount = (
    SELECT total_amount
    FROM sales_orders
    WHERE status = 'PAID'
);
```

*Answer:* The subquery returns three PAID rows, while scalar `= (subquery)` requires at most one value. To test whether total equals **one of the PAID values**, use `IN`; to compare against an average threshold, use `AVG`.

### Exercise 4. IN vs. JOIN

```sql
SELECT customer_id, customer_name
FROM customers
WHERE customer_id IN (
    SELECT customer_id
    FROM sales_orders
    WHERE status = 'PAID'
);
```

**Question:** How many customers return, and does Bình repeat?

*Answer:* **Two customers: An and Bình**, one row each from `customers`. The subquery has Bình's ID twice, yet `IN` does not multiply outer rows.

### Exercise 5. Reading Correlated EXISTS

```sql
SELECT customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'CANCELED'
);
```

**Question:** Which name is returned?

*Answer:* **Dũng**, because only Dũng has a CANCELED order (105).

### Exercise 6. Customers with Zero Orders

Write a query using `NOT EXISTS` and state the result.

*Answer:*

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **Chi (3)**.

### Exercise 7. Customers Without PAID Orders

Add `o.status = 'PAID'` to the subquery of Exercise 6. How does the result change?

*Answer:* **Chi (3)** and **Dũng (4)** because neither has a PAID order.

### Exercise 8. The NOT IN Trap with NULL

The exclusion table contains customer IDs `2` and `NULL`. Why does:

```sql
WHERE c.customer_id NOT IN (
    SELECT customer_id
    FROM campaign_exclusions
)
```

fail to return An (1)?

*Answer:* `1 <> 2` is TRUE yet `1 <> NULL` is UNKNOWN, making `NOT IN` evaluate to UNKNOWN; `WHERE` drops the row. Use correlated `NOT EXISTS` on the ID or filter `NULL` in the subquery if semantically appropriate.

### Exercise 9. Correlated Subquery in SELECT

Write a `SELECT` returning customer name and their **order count**.

*Answer:*

```sql
SELECT
    c.customer_name,
    (SELECT COUNT(*)
     FROM sales_orders AS o
     WHERE o.customer_id = c.customer_id) AS order_count
FROM customers AS c
ORDER BY c.customer_id;
```

Counts are **2, 2, 0, 1** for An, Bình, Chi, Dũng.

### Exercise 10. Larger Than Customer's Own Average

```sql
SELECT o.order_id
FROM sales_orders AS o
WHERE o.total_amount > (
    SELECT AVG(x.total_amount)
    FROM sales_orders AS x
    WHERE x.customer_id = o.customer_id
)
ORDER BY o.order_id;
```

**Question:** Which orders are returned?

*Answer:* **102 and 104**. An averages 170,000, Bình averages 105,000, Dũng averages 30,000.

### Exercise 11. Derived Table and Customers Without Orders

If you use `INNER JOIN` instead of `LEFT JOIN` when joining `customers` to a derived table counting orders per customer, who disappears?

*Answer:* **Chi**, because the derived table has no group for customer ID 3. Use `LEFT JOIN` and `COALESCE(order_count, 0)` if all four customers must appear.

### Exercise 12. A Readable CTE

Write a CTE named `paid_orders` containing PAID orders, then select `order_id` ascending.

*Answer:*

```sql
WITH paid_orders AS (
    SELECT order_id
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT order_id
FROM paid_orders
ORDER BY order_id;
```

Result: **101, 103, 104**.

### Exercise 13. PAID Total per Customer

CTE `paid_by_customer` aggregates `SUM(total_amount)` of PAID orders by `customer_id`. `LEFT JOIN` with `customers`. What are the amounts for An, Bình, Chi, Dũng?

*Answer:* **120,000; 210,000; 0; 0**, using `COALESCE` to display 0 for customers without a PAID group. Do not include An's 220,000 DRAFT order in PAID totals.

### Exercise 14. HAVING with a Subquery Threshold

A query groups orders by `customer_id` and keeps groups with `SUM(total_amount) > (SELECT AVG(total_amount) FROM sales_orders)`. Which customer IDs appear?

*Answer:* **1 and 2** because their totals are 340,000 and 210,000, exceeding the 116,000 single-order average; Dũng has 30,000, and Chi has no group.

### Exercise 15. Logic for “All Orders Paid”

If you write only `NOT EXISTS (orders with status <> 'PAID')`, will Chi be returned? To require **at least one order and all orders PAID**, how do you fix it?

*Answer:* **Chi is still returned** with `NOT EXISTS` alone, because Chi has no violating orders. Add `EXISTS (any order)`. On this data, only **Bình** satisfies both.

### Exercise 16. Distinguishing EXISTS from Selected Values

```sql
SELECT EXISTS (
    SELECT NULL
    FROM sales_orders
    WHERE order_id = 101
);
```

**Question:** Does it return TRUE or FALSE?

*Answer:* **TRUE**, because the subquery returns one row even though the SELECT expression is `NULL`. `EXISTS` checks row existence, not selected expression values.

### Exercise 17. Recursive CTE Generating a Sequence

Complete the recursive part to generate numbers 1, 2, 3, 4:

```sql
WITH RECURSIVE seq(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM seq
    WHERE ...
)
SELECT n FROM seq ORDER BY n;
```

*Answer:* Fill in `n < 4`. Anchor produces 1; recursive step generates 2, 3, 4 and terminates.

### Exercise 18. IN vs. EXISTS Performance

A colleague says: “Switching every `IN` to `EXISTS` definitely speeds things up.” How should you respond?

*Suggested answer:* `IN` and `EXISTS` optimize to similar plans in many cases, while choice depends on set membership vs. existence semantics, NULLs, and correlation. Measure with `EXPLAIN`, indexes, and real data; there is no universal faster rule.

### Exercise 19. Do CTEs Survive to the Next SQL Statement?

After:

```sql
WITH paid_orders AS (
    SELECT * FROM sales_orders WHERE status = 'PAID'
)
SELECT COUNT(*) FROM paid_orders;
```

we run a standalone `SELECT * FROM paid_orders;`. Is it guaranteed to work?

*Answer:* **No**. A CTE lives only within the statement defining it. Unless a real table/view with that name exists, the next SQL statement cannot find that relation.

### Exercise 20. Read the Requirement Before Rushing to Write SQL

Requirement: “Customers with high-value orders”. What remains ambiguous before choosing subquery, EXISTS, JOIN, or CTE?

*Suggested answer:* Does “high value” exceed a fixed amount, system-wide average, or the customer's own average? Only PAID orders or all statuses? Return **one row per customer** or **all large orders**? Any time window, currency, or cancelled-order rules? Lock down **result unit, formula, and scope** first, then pick syntax.

## 22. Checklist for Writing Subqueries, EXISTS, and CTEs

- [ ] Defined **what one final result row represents**.
- [ ] Identified whether the subquery needs to return **a single value, a value set, or multiple columns/rows**.
- [ ] If using a scalar subquery, accounted for **0 or more than 1 row**.
- [ ] Distinguished **uncorrelated** from **correlated** subqueries; outer/inner column aliases are unambiguous.
- [ ] `EXISTS`/`NOT EXISTS` inspects the exact **related record type** described by business logic.
- [ ] Checked `NULL` effects in `IN`, `NOT IN`, and comparisons.
- [ ] Did not write `NOT EXISTS (false condition)` when intending “there exists a false condition”.
- [ ] Checked **empty sets** when requirements contain “every”, “all”, or “at least one”.
- [ ] When using aggregating derived tables/CTEs, verified **keys and grain** of intermediate results.
- [ ] Chose `LEFT JOIN`/`INNER JOIN` based on preserving unmatched rows.
- [ ] Used `COALESCE` to turn NULL into 0 only when matching the metric definition.
- [ ] Named CTEs meaningfully, scoped to one statement, without treating them as physical tables.
- [ ] If using recursive CTEs, included termination condition and cycle/resource safeguards.
- [ ] Tested zero-match, multi-match, NULL, and duplicate data cases.
- [ ] For slow queries, inspected `EXPLAIN`, indexes, statistics, and actual row counts.
- [ ] Used parameterized queries, enforced authorization, and did not treat `EXISTS` checks as substitutes for DB constraints.

## 23. Key Takeaways

- **Subqueries** are `SELECT` queries nested inside another SQL statement, usable in `SELECT`, `WHERE`, `HAVING`, `FROM`, and more.
- **Scalar subqueries** fit single-value slots; **`IN`** checks value membership in a set, while **`EXISTS`** checks whether at least one row exists.
- **Correlated subqueries** reference attributes of the outer query; use clear aliases to avoid scope confusion.
- **`EXISTS`** returns TRUE/FALSE by row existence; **`NOT EXISTS`** expresses the absence of matching rows.
- **`NOT IN` with `NULL`** easily produces UNKNOWN and drops unintended rows. Define NULL semantics explicitly or use `NOT EXISTS` appropriately.
- **CTEs** are named query expressions via `WITH` scoped to **one statement**; they organize multi-step queries without guaranteeing speedup or physical materialization.
- **Recursive CTEs** consist of anchor, recursive member, and stopping condition; suitable for bounded iterative/tree models when safely designed.
- **JOIN, subquery, EXISTS, and CTE** are not mutually exclusive tools. Choose by result grain and intent: fetching columns, testing membership, testing existence, or structuring computation steps.
- **Correctness precedes optimization**: verify row counts, groups, NULLs, empty sets, and expected outputs; then measure execution plans and add indexes as needed.
- **DBMS constraints and authorization remain mandatory**. Running an `EXISTS` check prior to a write does not prevent race conditions or replace `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and proper transactions.

Knowing how to use subqueries, `EXISTS`, `NOT EXISTS`, and CTEs helps you translate multi-step business questions into SQL that is **clear in intent, verifiable, and maintainable**. This lays the foundation for advanced querying, reporting, data analytics, and SQL optimization in database management systems.
