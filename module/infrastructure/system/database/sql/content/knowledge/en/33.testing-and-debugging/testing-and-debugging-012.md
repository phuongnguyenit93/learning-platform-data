# Minimizing Failing Queries and Verifying Each CTE or Subquery

A complex SQL query can combine multiple CTEs, JOINs, subqueries, aggregations, window functions, and filters. When results are wrong or a statement errors out, reading the whole SQL block and guessing the cause wastes hours. A far better approach is **progressively minimizing the query, preserving the exact condition that reproduces the bug, and verifying each piece independently**.

The goal is not merely making the SQL shorter. You want the smallest possible reproducer that still triggers the issue, and then to pinpoint the exact faulty component:

- Which CTE produces wrong rows or unexpected data types?
- Which JOIN multiplies rows?
- Which subquery returns multiple rows where only a single scalar value is allowed?
- Which condition drops rows or handles NULLs differently than expected?
- Which `GROUP BY`, window function, or pagination order alters the result?
- Does the bug stem from data, schema, bind parameters, SQL dialect, or the query plan?

This lesson belongs to the **Testing and Debugging** chapter of the **Database SQL** module. It uses SQL and Java/JDBC examples while noting differences across PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, and SQLite.

> Examples use standard SQL idioms; certain functions, data types, set operators, row-limiting syntax, and temporary table creation vary by DBMS. Run them against a test database with an appropriate schema. Never run destructive experiments against production data.

## 1. What Is Query Reduction?

Query reduction is the systematic process of stripping away unnecessary parts while still reproducing the bug or wrong result under investigation.

Suppose the original query is 120 lines long with 7 CTEs and 4 subqueries. You want the smallest piece that still fails. You might start from:

```sql
WITH
base_orders AS (
    SELECT ...
),
eligible_customers AS (
    SELECT ...
),
item_totals AS (
    SELECT ...
),
payment_totals AS (
    SELECT ...
),
customer_summary AS (
    SELECT ...
),
ranked_customers AS (
    SELECT ...
),
final_rows AS (
    SELECT ...
)
SELECT ...
FROM final_rows;
```

After reduction, you may discover the bug sits in the JOIN between `item_totals` and `payment_totals`, or in a subquery inside the third CTE. You then have a compact reproducer to verify, fix, and turn into a regression test.

### 1.1. Three Distinct Goals

| Goal | Question Answered | How to Verify |
|---|---|---|
| Reproduce an error | What is the smallest SQL still failing? | Re-run with exact same parameters and data |
| Verify semantics | What row set does each CTE/subquery produce? | Direct `SELECT`, row counts, key & NULL checks |
| Diagnose performance | Which step is slow or resource-heavy? | `EXPLAIN`/actual plan, row counts, timings |

Do not mix these three goals. A query can return the right result slowly, or run fast while returning the wrong result. Reduction for logic bugs must preserve the wrong outcome; reduction for performance bugs must preserve workload scale and cardinality characteristics.

### 1.2. "Shorter" Does Not Mean "Equivalent"

Dropping a JOIN, predicate, or `DISTINCT` may stop reproducing the bug because you changed the query's semantics.

For instance, a bug might trigger only when a customer has two orders and each order has three detail lines. Reducing fixtures to one order with one line makes the multiplication vanish.

Therefore, after every removal or edit, re-run **the exact failing check**. If the failure disappears, revert that edit or try a different reduction that preserves the triggering condition.

## 2. Before Reducing: Capture a Reproducible Run

Do not start by deleting SQL. First capture solid evidence of the failing run.

### 2.1. Collect the SQL and Exact Parameters

Record:

- The exact SQL constructed by the application.
- Placeholder order and JDBC type of every bind parameter.
- Representative test values, redacting sensitive data.
- DBMS and version.
- JDBC driver and version.
- Relevant schema details: column types, `NULL`/`NOT NULL`, PK, FK, `UNIQUE`, indexes.
- Isolation level and transaction context.
- `SQLSTATE` / vendor error code if raised.
- Expected result vs. actual result.
- Data conditions that trigger the failure.

For example, two parameters may both print as `10` while one binds as `INTEGER` and the other as `VARCHAR`. Implicit casting can alter results or prevent index usage.

### 2.2. Preserve Parameter Types When Reproducing

```java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setTimestamp(2, Timestamp.from(fromInstant));
    ps.setTimestamp(3, Timestamp.from(toInstant));
    ps.setString(4, status);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read results for reconciliation.
        }
    }
}
```

When moving the query to an SQL console, preserve exact data types, timezones, and values. Never swap datetime parameters for arbitrary strings and then blame the application's query.

### 2.3. Keep a Consistent Data Snapshot

If underlying tables mutate during investigation, the original query run and individual CTE checks can see different data.

For accurate comparison:

- Use a test database with a fixed fixture.
- Or run steps inside one transaction/snapshot where supported by DBMS and isolation level.
- Record data timestamps or exact row IDs.
- Never compare results fetched at two different times and blame all differences on SQL logic.

### 2.4. State the Reproduction Criterion in One Sentence

Examples:

- "Query returns 8 rows when 4 rows were expected."
- "CTE `payment_totals` has two rows for the same `order_id`."
- "Scalar subquery errors because it returns more than one row."
- "March report drops orders dated on the last day of the month."
- "Query takes 9 seconds when a tenant has over 100,000 orders."

The sharper the criterion, the less likely reduction drifts off track.

## 3. Mapping CTE and Subquery Dependencies

CTEs frequently reference earlier CTEs. Sketch the dependency graph before slicing.

```sql
WITH
orders_in_range AS (
    SELECT order_id, customer_id, total_amount
    FROM orders
    WHERE tenant_id = ?
),
items_per_order AS (
    SELECT order_id, SUM(quantity) AS item_count
    FROM order_items
    GROUP BY order_id
),
payments_per_order AS (
    SELECT order_id, SUM(amount) AS paid_amount
    FROM payments
    GROUP BY order_id
),
customer_totals AS (
    SELECT
        o.customer_id,
        SUM(o.total_amount) AS order_total,
        SUM(p.paid_amount) AS paid_total
    FROM orders_in_range AS o
    LEFT JOIN payments_per_order AS p
      ON p.order_id = o.order_id
    GROUP BY o.customer_id
)
SELECT *
FROM customer_totals;
```

Dependency graph:

```text
orders ───────> orders_in_range ──────┐
                                      |
payments ─────> payments_per_order ───┼──> customer_totals ──> final SELECT
                                      |
order_items ──> items_per_order ──────┘
```

In this example, `items_per_order` is declared yet unused in `customer_totals`; it can be dropped immediately from a minimal reproducer if unrelated to the bug.

### 3.1. Establish Verification Order

1. Verify root CTEs that depend on no other CTEs.
2. Verify CTEs depending on a single root CTE.
3. Verify CTEs combining multiple CTEs.
4. Verify the final `SELECT`.
5. Verify subquery expressions nested inside each CTE.

You do not need to run the entire chain every time. Keep only the required upstream CTEs and replace the final `SELECT` with a targeted check.

### 3.2. CTEs Are Not Automatically Materialized Temp Tables

A CTE is a named query expression. Depending on engine, version, and query shape, the DBMS may inline, materialize, or rewrite it.

- Use CTEs to **separate logic and verify intermediate outputs**.
- Never blindly assume every CTE executes strictly once.
- Never treat a CTE boundary as a guaranteed optimization fence.
- Use execution plans to see how the DBMS actually executes it.

A CTE remains tremendously helpful for debugging even when the optimizer does not materialize a temporary table for it.
## 4. Step-by-Step Query Reduction Workflow

This workflow fits when a large query errors or returns wrong results.

### Step 1: Save the Original

Save a copy of the original query in a file or SQL editor. Record parameters, data types, timing, and error details. Never edit your only reference copy directly.

### Step 2: Classify the Failure

Initial classification:

- Parse / syntax error.
- Invalid table, column, or alias name.
- Data type / cast failure.
- Multi-row scalar subquery error.
- Constraint or privilege error.
- Query succeeds yet returns missing or extra rows.
- Wrong aggregate values.
- Correct output yet too slow.

Syntax errors reduce by stripping CTEs/expressions until the parser accepts the query. Logic bugs require keeping the triggering data and comparing intermediate outputs. Performance bugs require preserving realistic cardinalities and distributions.

### Step 3: Replace the Final SELECT with a Simple Inspection

Instead of reading all final columns and calculations, inspect row counts:

```sql
WITH
base_rows AS (
    SELECT ...
),
filtered_rows AS (
    SELECT ...
    FROM base_rows
)
SELECT COUNT(*) AS row_count
FROM filtered_rows;
```

Then inspect sample rows:

```sql
WITH
base_rows AS (
    SELECT ...
),
filtered_rows AS (
    SELECT ...
    FROM base_rows
)
SELECT *
FROM filtered_rows
ORDER BY primary_key
FETCH FIRST 20 ROWS ONLY;
```

Row-limiting syntax varies across DBMSs: PostgreSQL/MySQL typically use `LIMIT`, SQL Server has `TOP`/`OFFSET FETCH`, and modern Oracle supports `FETCH FIRST`.

### Step 4: Trim Projections While Keeping the Suspect Expression

If the error involves a missing column or bad cast, dropping unrelated projected columns sharpens focus—just never delete the failing expression itself.

```sql
SELECT
    order_id,
    customer_id,
    CAST(total_amount AS DECIMAL(12,2)) AS total_amount
FROM source_orders;
```

If the `CAST` fails, keep the `CAST` and trim other columns.

### Step 5: Remove JOINs One at a Time

When removing a single JOIN:

1. Record row count before and after.
2. Check whether the join key is unique.
3. Check for orphan rows or NULL keys.
4. Re-run the failure criterion.
5. If the bug disappears, that JOIN or its interaction is essential to the bug.

Never remove all JOINs at once—doing so hides which JOIN multiplied or dropped rows.

### Step 6: Narrow Predicates and Datasets

You can scope down to one tenant, one date window, or a small set of IDs—just retain the data characteristics that trigger the bug.

For example, if the bug stems from duplicate keys, keep at least two rows with the same key. If division by zero fails, keep a row with a zero denominator. If fan-out fails, keep enough child rows to reproduce multiplication.

### Step 7: Isolate Individual CTEs

Keep upstream dependencies and `SELECT` directly from the CTE under inspection:

```sql
WITH
source_rows AS (
    SELECT ...
),
normalized_rows AS (
    SELECT ...
    FROM source_rows
)
SELECT *
FROM normalized_rows;
```

If `normalized_rows` is already wrong, stop worrying about downstream CTEs. If it is right, advance to the next CTE.

### Step 8: Isolate Subqueries

Extract a subquery into a standalone query using a concrete correlation key and parameters. Check whether it returns 0, 1, or multiple rows; inspect NULLs and duplicates.

### Step 9: Save the Minimal Reproducer

Remove everything unnecessary that is not needed to reproduce the bug. Save it alongside the smallest fixture that triggers it. That reproducer drives both the fix and the test.

### Step 10: Re-Verify the Original Query

After fixing the faulty component, run the minimal reproducer, the full original query, regression tests with edge cases, and the execution plan if performance was involved.

## 5. Verifying a Standalone CTE

Suppose a query contains:

```sql
WITH active_orders AS (
    SELECT order_id, customer_id, created_at, total_amount
    FROM orders
    WHERE status = 'CONFIRMED'
      AND created_at >= ?
),
large_orders AS (
    SELECT order_id, customer_id, total_amount
    FROM active_orders
    WHERE total_amount >= 1000000
)
SELECT *
FROM large_orders;
```

### 5.1. Check Each CTE's Row Count

```sql
WITH active_orders AS (
    SELECT order_id, customer_id, created_at, total_amount
    FROM orders
    WHERE status = 'CONFIRMED'
      AND created_at >= ?
)
SELECT COUNT(*) AS active_order_count
FROM active_orders;
```

Then check the second CTE:

```sql
WITH active_orders AS (
    SELECT order_id, customer_id, created_at, total_amount
    FROM orders
    WHERE status = 'CONFIRMED'
      AND created_at >= ?
),
large_orders AS (
    SELECT order_id, customer_id, total_amount
    FROM active_orders
    WHERE total_amount >= 1000000
)
SELECT COUNT(*) AS large_order_count
FROM large_orders;
```

Counts must align with business rules and fixtures. If a count shifts unexpectedly, check predicates, NULLs, data types, and parameter values.

### 5.2. Check Keys and Duplicates

If `order_id` must be unique inside the CTE:

```sql
WITH active_orders AS (
    SELECT order_id, customer_id
    FROM orders
    WHERE status = 'CONFIRMED'
)
SELECT order_id, COUNT(*) AS occurrences
FROM active_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

If this returns rows, either the uniqueness assumption is false or an internal JOIN multiplied rows. Never rush to add `DISTINCT` to hide the symptom; find the duplicate source first.

### 5.3. Check NULLs

```sql
WITH active_orders AS (
    SELECT order_id, customer_id, total_amount
    FROM orders
    WHERE status = 'CONFIRMED'
)
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END) AS null_customer_ids,
    SUM(CASE WHEN total_amount IS NULL THEN 1 ELSE 0 END) AS null_amounts
FROM active_orders;
```

NULLs can make predicates, aggregates, and JOINs behave unexpectedly. For example, `total_amount >= 1000000` drops rows with NULL `total_amount` because the predicate yields UNKNOWN, not TRUE.

### 5.4. Check Min/Max and Value Ranges

```sql
WITH active_orders AS (
    SELECT order_id, total_amount, created_at
    FROM orders
    WHERE status = 'CONFIRMED'
)
SELECT
    MIN(total_amount) AS min_amount,
    MAX(total_amount) AS max_amount,
    MIN(created_at) AS first_order,
    MAX(created_at) AS last_order
FROM active_orders;
```

This quickly flags out-of-range values, shifted timestamps, or extreme outliers.

## 6. Verifying a Chain of CTEs in Order

Suppose we need total customer spend across confirmed orders:

```sql
WITH
confirmed_orders AS (
    SELECT order_id, customer_id, total_amount
    FROM orders
    WHERE tenant_id = ?
      AND status = 'CONFIRMED'
),
order_payments AS (
    SELECT order_id, SUM(amount) AS paid_amount
    FROM payments
    WHERE payment_status = 'SETTLED'
    GROUP BY order_id
),
order_balances AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.total_amount,
        COALESCE(p.paid_amount, 0) AS paid_amount,
        o.total_amount - COALESCE(p.paid_amount, 0) AS balance
    FROM confirmed_orders AS o
    LEFT JOIN order_payments AS p
      ON p.order_id = o.order_id
),
customer_totals AS (
    SELECT
        customer_id,
        SUM(total_amount) AS ordered_total,
        SUM(paid_amount) AS paid_total,
        SUM(balance) AS balance_total
    FROM order_balances
    GROUP BY customer_id
)
SELECT *
FROM customer_totals;
```

Verify in dependency order:

1. `confirmed_orders`: is each row one order? Is `order_id` unique?
2. `order_payments`: is there at most one row per `order_id`? Were any payment statuses wrongly excluded?
3. `order_balances`: does `LEFT JOIN` keep every order without multiplying rows?
4. `customer_totals`: do customer sums match the sum of `order_balances`?
5. Final `SELECT`: do ordering, filters, pagination, or extra joins alter results?

### 6.1. Run One CTE with Only Its Dependencies

If CTE `c` depends on `a` and `b`, keep `a` and `b` and `SELECT` from `c`. Omit all downstream CTEs.

```sql
WITH
a AS (
    SELECT ...
),
b AS (
    SELECT ...
),
c AS (
    SELECT ...
    FROM a
    JOIN b ON ...
)
SELECT *
FROM c;
```

This preserves the exact context and parameters of the CTE being tested.

### 6.2. Check Invariants Between Steps

An invariant is a property that must hold after a step. For example:

- `confirmed_orders`: one row per `order_id`.
- `order_payments`: at most one row per `order_id` after `GROUP BY`.
- `order_balances`: row count equals `confirmed_orders` row count.
- `customer_totals`: one row per `customer_id`.

Check via `COUNT`, `GROUP BY`/`HAVING`, and key comparisons. The moment an invariant breaks, focus on that CTE instead of staring at final calculations.
## 7. Reducing and Verifying JOINs

JOINs are a frequent source of extra rows and inflated aggregates.

### 7.1. Spot Fan-Out

Suppose:

- An order has 2 order items.
- The order has 3 payments.
- You JOIN `order_items` and `payments` directly on `order_id`.

The output has `2 × 3 = 6` rows for that order. Summing `quantity` or payment `amount` inflates both totals.

Bug-prone query:

```sql
SELECT
    o.order_id,
    SUM(i.quantity) AS item_quantity,
    SUM(p.amount) AS paid_amount
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
JOIN payments AS p
  ON p.order_id = o.order_id
GROUP BY o.order_id;
```

### 7.2. Check Cardinality Before Fixing

```sql
SELECT order_id, COUNT(*) AS item_rows
FROM order_items
GROUP BY order_id
HAVING COUNT(*) > 1;
```

```sql
SELECT order_id, COUNT(*) AS payment_rows
FROM payments
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Then check joined row count:

```sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
JOIN payments AS p
  ON p.order_id = o.order_id
GROUP BY o.order_id;
```

### 7.3. Aggregate Separately Before JOINing

```sql
WITH
item_totals AS (
    SELECT order_id, SUM(quantity) AS item_quantity
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id, SUM(amount) AS paid_amount
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    i.item_quantity,
    p.paid_amount
FROM orders AS o
LEFT JOIN item_totals AS i
  ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
  ON p.order_id = o.order_id;
```

Each aggregated CTE has at most one row per `order_id`, preventing cross-multiplication across detail lines.

### 7.4. INNER JOIN and LEFT JOIN Are Not Equivalent

Switching `INNER JOIN` to `LEFT JOIN` to "keep all rows" changes semantics. Conversely, placing a right-table filter in `WHERE` turns `LEFT JOIN` into `INNER JOIN`-like behavior:

```sql
-- Orders without payments are dropped because p.status is NULL.
SELECT o.order_id, p.amount
FROM orders AS o
LEFT JOIN payments AS p
  ON p.order_id = o.order_id
WHERE p.status = 'SETTLED';
```

To preserve orders without payments and join only settled payments, move the predicate into `ON`:

```sql
SELECT o.order_id, p.amount
FROM orders AS o
LEFT JOIN payments AS p
  ON p.order_id = o.order_id
 AND p.status = 'SETTLED';
```

During reduction, never move predicates between `ON` and `WHERE` without recognizing you may be altering the bug itself.

## 8. Reducing and Verifying Subqueries

Different subquery forms follow different rules.

### 8.1. Scalar Subqueries

A scalar subquery is used where a single value is expected:

```sql
SELECT
    o.order_id,
    (
        SELECT p.amount
        FROM payments AS p
        WHERE p.order_id = o.order_id
    ) AS payment_amount
FROM orders AS o;
```

This is valid only if each order has at most one matching payment. If it returns multiple rows, most DBMSs raise a "scalar subquery returns more than one row" error.

Check independently:

```sql
SELECT order_id, COUNT(*) AS payment_count
FROM payments
GROUP BY order_id
HAVING COUNT(*) > 1;
```

If multiple payments are allowed, decide explicitly whether the business wants the sum, latest payment, or a specific payment type. Using an aggregate:

```sql
SELECT
    o.order_id,
    (
        SELECT SUM(p.amount)
        FROM payments AS p
        WHERE p.order_id = o.order_id
    ) AS paid_total
FROM orders AS o;
```

Never slap `MAX(amount)` on merely to silence the multi-row error when the business actually requires the total paid.

### 8.2. EXISTS and NOT EXISTS

`EXISTS` checks whether at least one matching row exists:

```sql
SELECT o.order_id
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM payments AS p
    WHERE p.order_id = o.order_id
      AND p.status = 'SETTLED'
);
```

Verify the subquery by running it for a specific order:

```sql
SELECT p.payment_id, p.amount, p.status
FROM payments AS p
WHERE p.order_id = 1001
  AND p.status = 'SETTLED';
```

Then check whether that order appears in the `EXISTS` output. `EXISTS` only checks presence; duplicates inside the subquery do not multiply outer rows the way a `JOIN` does.

### 8.3. NOT IN and NULL

A classic logic bug:

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
);
```

If the subquery yields any NULL, `NOT IN` evaluates to UNKNOWN for non-matching rows, returning empty or incomplete results unexpectedly.

Check for NULLs in the subquery set:

```sql
SELECT COUNT(*) AS null_ids
FROM blocked_customers
WHERE customer_id IS NULL;
```

When the intent is "no matching blocked row exists," `NOT EXISTS` expresses it more cleanly:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

Still, `NOT IN` and `NOT EXISTS` are not identical when outer NULLs exist and semantics differ. Confirm NULL behavior before replacing.

### 8.4. Derived Tables

A subquery in `FROM` creates a derived table:

```sql
SELECT summary.customer_id, summary.order_total
FROM (
    SELECT customer_id, SUM(total_amount) AS order_total
    FROM orders
    GROUP BY customer_id
) AS summary
WHERE summary.order_total > 1000000;
```

To debug, run the inner query by itself:

```sql
SELECT customer_id, SUM(total_amount) AS order_total
FROM orders
GROUP BY customer_id;
```

Then inspect outer predicates. If the inner query is right while the outer query fails, inspect outer filters, types, aliases, and pagination.

### 8.5. Correlated Subqueries

A correlated subquery references columns from the outer query:

```sql
SELECT
    c.customer_id,
    (
        SELECT COUNT(*)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM customers AS c;
```

To verify, pick one concrete customer and run the inner query for that ID. Compare its count against the outer query result.

When rewriting a correlated subquery into a `JOIN`/`GROUP BY` for speed, re-verify:

- Do customers with zero orders still appear?
- Was `COUNT(*)` or `COUNT(column)` used?
- Does the JOIN duplicate customers?
- Are NULL keys handled identically?
- Are filters placed properly in `ON` vs. `WHERE`?

## 9. Verifying GROUP BY, Aggregates, and Window Functions

### 9.1. Aggregates Can Hide Duplicates

When a query returns the wrong total, do not inspect only the final number. Inspect the input rows before `GROUP BY`:

```sql
SELECT
    order_id,
    payment_id,
    amount
FROM payments
WHERE order_id = 1001
ORDER BY payment_id;
```

Count rows and sum by hand on a small fixture to verify the aggregate. If a pre-`GROUP BY` JOIN multiplied rows, `SUM` reflects that multiplied row set.

### 9.2. GROUP BY Changes Granularity

Ask clearly what each output row represents: a payment, an order, a customer, a day, or a customer-month?

If CTE A has grain one row per order and CTE B has grain one row per payment, joining them and then running `GROUP BY customer` may require pre-aggregating each to a compatible grain first.

### 9.3. Window Functions Do Not Reduce Row Counts

Example:

```sql
SELECT
    order_id,
    customer_id,
    created_at,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC, order_id DESC
    ) AS row_num
FROM orders;
```

Window functions attach computed values across a window while keeping every input row. To keep only the latest row, filter the window result in an outer query:

```sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS row_num
    FROM orders
)
SELECT *
FROM ranked_orders
WHERE row_num = 1;
```

When debugging, inspect all rows and `row_num` before filtering. Add a secondary key to `ORDER BY` so ties remain deterministic.

### 9.4. HAVING Differs from WHERE

- `WHERE` filters rows before `GROUP BY`.
- `HAVING` filters groups after aggregation.

Moving conditions between them alters results. Isolate each predicate and verify both input row counts and output group counts.
## 10. Verifying NULLs, Data Types, and Conversions

A CTE can return unexpected outputs even with completely valid syntax.

### 10.1. NULL Does Not Equal NULL

```sql
WHERE customer_id = NULL
```

This never matches NULL rows. Use:

```sql
WHERE customer_id IS NULL
```

Verify `NOT NULL` and `IS NOT NULL` assumptions at every stage.

### 10.2. COALESCE Changes Aggregate Semantics

```sql
SELECT
    SUM(amount) AS raw_total,
    SUM(COALESCE(amount, 0)) AS total_with_zero
FROM payments;
```

`SUM` skips NULLs; `COALESCE` replaces NULL with 0 prior to summing. Both expressions may match numerically on partial-NULL inputs while differing when all values are NULL or when distinguishing "no data" from "zero total."

### 10.3. Implicit Casts and Precision

Check:

- `INTEGER` vs. `BIGINT`.
- `DECIMAL`/`NUMERIC` precision and scale.
- `FLOAT` vs. exact decimals.
- `DATE` vs. `TIMESTAMP`.
- Timezone-aware vs. naive timestamps.
- `VARCHAR`/`NVARCHAR` and collations.
- Numeric strings containing invalid characters.

When suspecting a cast bug, isolate just the column and conversion:

```sql
SELECT
    raw_amount,
    CAST(raw_amount AS DECIMAL(12,2)) AS parsed_amount
FROM staging_payments;
```

A single bad row can fail the entire query. Locate that row in fixtures or test with `TRY_CAST`/`SAFE_CAST` where supported and appropriate.

### 10.4. Timezones and Date Ranges

This condition:

```sql
WHERE created_at BETWEEN '2026-03-01' AND '2026-03-31'
```

can miss almost all of March 31 if the column is a timestamp and `'2026-03-31'` parses as `00:00:00` at the start of the 31st. Half-open intervals are clearer:

```sql
WHERE created_at >= ?
  AND created_at < ?
```

Bind month-start and next-month-start instants with proper types and timezones. During reduction, preserve the application's exact parameter types and timezone.

## 11. Comparing Results Between Two Steps

When you suspect an intermediate CTE altered the row set, compare outputs using keys or set operations.

### 11.1. EXCEPT to Find Rows Present on Only One Side

On DBMSs supporting the syntax:

```sql
WITH
expected AS (
    SELECT order_id, customer_id, total_amount
    FROM expected_orders
),
actual AS (
    SELECT order_id, customer_id, total_amount
    FROM actual_orders
)
SELECT * FROM expected
EXCEPT
SELECT * FROM actual;
```

Then reverse the direction to catch extra rows in `actual`. SQL Server, PostgreSQL, Oracle, and SQLite support set-difference operators per their syntax/versions; MySQL may need anti-join/`NOT EXISTS` depending on version.

### 11.2. EXCEPT Can Ignore Duplicates

Standard `EXCEPT` is a set operator and removes duplicates. When the bug involves row multiplicity, compare via `GROUP BY` across all columns:

```sql
SELECT
    order_id,
    customer_id,
    total_amount,
    COUNT(*) AS occurrences
FROM actual_result
GROUP BY order_id, customer_id, total_amount
HAVING COUNT(*) > 1;
```

Or `GROUP BY` both sets and compare occurrence counts. Never conclude two results match simply because plain `EXCEPT` returned zero rows.

### 11.3. Comparing by Business Key

When each row has a unique key, compare `expected` and `actual` by key to reveal:

- Missing rows.
- Extra rows.
- Same key with differing values.
- Duplicate rows.

Use key joins with dialect-appropriate null-safe comparisons. Never rely solely on checksums/hashes when you need to identify exact differing rows.

## 12. Building the Minimal Fixture That Preserves the Bug

A good reproducer uses the fewest tables, rows, and columns necessary to trigger the exact failure.

For example, a fan-out bug needs only:

```sql
CREATE TABLE test_orders (
    order_id INTEGER PRIMARY KEY
);

CREATE TABLE test_items (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL
);

CREATE TABLE test_payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    amount DECIMAL(10,2) NOT NULL
);

INSERT INTO test_orders VALUES (1);
INSERT INTO test_items VALUES (11, 1, 2);
INSERT INTO test_items VALUES (12, 1, 3);
INSERT INTO test_payments VALUES (21, 1, 100.00);
INSERT INTO test_payments VALUES (22, 1, 50.00);
```

Buggy query:

```sql
SELECT
    o.order_id,
    SUM(i.quantity) AS total_quantity,
    SUM(p.amount) AS total_paid
FROM test_orders AS o
JOIN test_items AS i
  ON i.order_id = o.order_id
JOIN test_payments AS p
  ON p.order_id = o.order_id
GROUP BY o.order_id;
```

The output shows `quantity = 10` and `payment = 300`, whereas the right answer is `5` and `150`. A tiny fixture exposes the cause immediately without needing production data.

### 12.1. Keep Boundary Data

Fixtures need rows that expose the issue:

- Zero child rows.
- Multiple child rows.
- NULL values.
- Duplicate keys where permitted by schema.
- Boundary timestamps.
- Zero or negative values if possible in staging.
- Accented strings or special characters.
- Rows from another tenant to test tenant filters.
- Two tied values to test tie-breakers.

You do not need every case stuffed into one fixture. Separate tiny fixtures per bug are easier to read.

### 12.2. Use Transactions to Clean Up Test Data

Where the DBMS supports rolling back DML inside a transaction:

```sql
BEGIN;

-- Create test data and run reproducer.

ROLLBACK;
```

DDL can trigger implicit commits or roll back differently across DBMSs. Verify behavior before relying on transactions for cleanup. Rollback support for DDL varies across SQLite, SQL Server, PostgreSQL, Oracle, and MySQL by engine and statement.

## 13. Reducing by Systematically Dropping Predicates

When a query returns wrong rows, test conditions individually:

```sql
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
  AND created_at < ?
  AND total_amount > 0
```

Keep a tracking table:

| Attempt | Change | Still Reproduces? | Notes |
|---:|---|---|---|
| 0 | Original query | Yes | Baseline |
| 1 | Drop `total_amount` condition | Yes/No | Record outcome |
| 2 | Drop `status` | Yes/No | Record outcome |
| 3 | Restrict to one tenant | Yes/No | Keep failing tenant |
| 4 | Narrow date window | Yes/No | Keep boundary rows |

If predicates are independent, binary search cuts attempts down. For interdependent predicates, drop one at a time and re-test. Never strip tenant or authorization filters on live data just to make debugging easier.

### 13.1. Do Not Move ON Conditions to WHERE While Reducing

Join placement carries semantic meaning. Moving a predicate from `ON` to `WHERE` turns a `LEFT JOIN` into `INNER JOIN`-like behavior. Log any such move as a separate experiment.

### 13.2. Do Not Drop ORDER BY When Bugs Involve Pagination

When a query uses `LIMIT`/`OFFSET`/`FETCH`, ordering dictates which rows land on each page. Dropping `ORDER BY` can make the bug vanish because the selected subset shifts.

Keep a deterministic `ORDER BY` with a unique tie-breaker.
## 14. Reducing Subqueries Without Losing Correlation

A common mistake is pasting an inner query into an SQL editor while forgetting outer query references.

Example:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = ?
);
```

When testing standalone, substitute `c.customer_id` with a concrete ID and bind the exact status:

```sql
SELECT 1
FROM orders AS o
WHERE o.customer_id = 1001
  AND o.status = 'CONFIRMED';
```

If the inner query looks right for customer 1001 yet the outer query drops that customer, inspect aliases, correlation predicates, data types, and remaining outer filters.

### 14.1. Check Whether Subqueries Return Multiple Rows

```sql
SELECT COUNT(*)
FROM (
    SELECT ...
) AS candidate_rows;
```

For scalar subqueries, count must not exceed 1 per correlation key. When picking one row, use an explicit rule like `MAX`/`MIN` or `ORDER BY + FETCH FIRST`/`LIMIT`; never grab an arbitrary first row without deterministic ordering.

### 14.2. Verify Correlation Keys

An alias mistake can silently turn a correlated subquery into an uncorrelated one or compare the wrong columns:

- Does `o.customer_id = c.customer_id` reference the right aliases?
- Was `tenant_id` mixed up?
- Is a tenant filter missing on the child table?
- Do both sides share compatible types?
- Can NULLs appear in the key?

Test each inner predicate independently.

## 15. Recursive CTEs: Verify Anchor and Recursive Members Separately

A recursive CTE has two parts:

- Anchor member: generates the initial row set.
- Recursive member: derives subsequent rows from prior iterations.

Common pattern:

```sql
WITH RECURSIVE org_tree AS (
    SELECT employee_id, manager_id, 0 AS depth
    FROM employees
    WHERE employee_id = ?

    UNION ALL

    SELECT e.employee_id, e.manager_id, t.depth + 1
    FROM employees AS e
    JOIN org_tree AS t
      ON e.manager_id = t.employee_id
)
SELECT *
FROM org_tree;
```

`WITH RECURSIVE` syntax differs in SQL Server (which uses recursive CTEs without the `RECURSIVE` keyword), and recursion depth limits vary by DBMS.

### 15.1. Verify the Anchor

Run the anchor `SELECT` standalone. Confirm:

- Exact root node(s)?
- Any duplicates?
- Proper starting depth?
- Proper tenant/organization predicates?

### 15.2. Verify the Recursive Member

Run one join step from the anchor, then another step if needed. Check:

- Is the join key pointing in the right direction?
- Are there cycles in the data?
- Is there a termination condition?
- Are there duplicates via multiple paths?
- Does depth/level increment accurately?

### 15.3. Cap Recursion Depth While Debugging

Use your DBMS's recursion limit mechanism or add a depth guard inside the recursive member. Never cap only the outer `SELECT` if the recursive CTE keeps generating runaway rows upstream.

When a recursive query loops endlessly, check for cycles and termination predicates before raising recursion limits.

## 16. Distinguishing Logic Bugs from Query Plan Bugs

Once every CTE and subquery produces the right rows, a query may still be slow. Then inspect the execution plan.

### 16.1. EXPLAIN

Each DBMS provides plan tools:

- PostgreSQL: `EXPLAIN`, `EXPLAIN (ANALYZE, BUFFERS)`.
- MySQL: `EXPLAIN`, `EXPLAIN ANALYZE` by version.
- MariaDB: `EXPLAIN`, `ANALYZE` by version.
- SQL Server: actual execution plans, `STATISTICS IO/TIME`.
- Oracle: execution plans and runtime statistics.
- SQLite: `EXPLAIN QUERY PLAN`.

Actual plans execute the query and consume resources; run only in appropriate environments, especially for DML.

### 16.2. Compare Estimated Rows vs. Actual Rows

If the optimizer estimates 10 rows when 1 million actually flow, join orders and access paths suffer. Check statistics, data skew, predicates, parameter sensitivity, and indexes.

### 16.3. CTEs Do Not Always Materialize

DBMSs inline or materialize CTEs depending on query shape and version. Never add a CTE expecting it to force execution order deterministically. Read the actual plan instead of guessing from SQL syntax.

### 16.4. Never Use EXPLAIN to Prove Result Correctness

Plans describe how the DBMS intends or executed a query—not whether business logic is right. Use fixtures and result comparisons for correctness; use plans for performance.

## 17. DBMS Differences When Reducing Queries

| DBMS | Points to Watch |
|---|---|
| PostgreSQL | CTEs may inline or materialize per shape/version; `EXPLAIN ANALYZE` executes the query |
| MySQL | CTEs supported in modern versions; derived tables/CTEs may merge or materialize |
| MariaDB | CTE/derived-table behavior and `EXPLAIN` vary by version; inspect actual plans |
| SQL Server | CTEs are not materialized tables; recursive CTEs and `TOP`/`OFFSET` have specific rules |
| Oracle | Subquery factoring can be transformed by the optimizer; inspect plans and hints carefully |
| SQLite | CTEs support materialization hints in newer versions; inspect via `EXPLAIN QUERY PLAN` |

Never debug a query on a different SQL dialect and draw production conclusions from it. Match production DBMS, version, and driver whenever possible.

## 18. Reducing Queries from a Java/JDBC Application

When a bug only reproduces from Java:

### 18.1. Log SQL Templates and Bind Metadata

Log the SQL template, placeholder positions, JDBC types, and redacted test values. Never paste values directly into SQL text for re-execution while ignoring bind types.

### 18.2. Inspect Parameter Binding

```java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setString(2, status);
    ps.setTimestamp(3, Timestamp.from(start));
    ps.setTimestamp(4, Timestamp.from(end));

    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

If code swaps placeholder positions—e.g., binding `status` into `tenantId`—the query may still run while returning wrong rows. Write tests asserting bind order and parameter types.

### 18.3. Compare SQL Console vs. Application Context

If a query works in an SQL console yet fails from Java, compare:

- Connection/session timezone.
- Current schema / `search_path`.
- Database user/role.
- Transaction isolation.
- Parameter types and values.
- Collation/NLS settings.
- Session variables.
- Autocommit and transaction boundaries.
- DBMS/driver versions.
- Prepared statement behavior.

Never copy SQL text alone while ignoring session context.

### 18.4. Use Repository Integration Tests with Fixtures

Write an integration test running the query through the real repository and driver with a small fixture, asserting row counts and values. This catches binding, mapping, and dialect bugs missed by manual SQL runs.

## 19. When Queries Use Dynamic SQL

Some queries assemble filters, sorts, or columns dynamically. When reducing, log the **final SQL** and the origin of every fragment.

- Bind all values with parameters.
- Select identifiers/keywords strictly from allowlists.
- Log which optional fragments were toggled on or off.
- Never interpolate raw client input into SQL.
- Test combinations of filters that generate distinct query shapes.

Example selecting sort columns from an allowlist:

```java
String sortColumn = switch (requestedSort) {
    case "created" -> "created_at";
    case "amount" -> "total_amount";
    case "id" -> "order_id";
    default -> throw new IllegalArgumentException("Unsupported sort");
};

String sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE tenant_id = ?
    ORDER BY %s
    """.formatted(sortColumn);
```

Only code-controlled fragments enter SQL structure; `tenant_id` remains bound. When debugging, log the exact `sortColumn` chosen so the query reproduces cleanly.
## 20. Verifying Results with Fixtures and Assertions

Do not eyeball only the first few rows. Write repeatable assertions.

Example conditions that must hold:

- Each order appears at most once in the order-level CTE.
- Each customer has one row in the customer summary.
- Paid total does not exceed valid payment total where required by domain.
- Zero rows belong to other tenants.
- Zero rows have invalid quantities.
- Start date is included and end date is excluded per contract.
- Row counts before and after JOINs align with cardinality.

SQL assertion example:

```sql
WITH candidate AS (
    SELECT order_id, customer_id
    FROM ...
)
SELECT order_id, COUNT(*)
FROM candidate
GROUP BY order_id
HAVING COUNT(*) > 1;
```

An empty result proves the uniqueness invariant on the current fixture. Run across multiple fixtures to cover boundary cases.

### 20.1. Cross-Check Totals

If a CTE sums payments, compare it against an independent query directly on `payments` with the exact same filter. Both sides must agree on what constitutes a "valid payment" and read the same data snapshot.

### 20.2. Check for Missing Keys

Use an anti-join or `NOT EXISTS` to find source rows missing from downstream results:

```sql
SELECT o.order_id
FROM confirmed_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM order_balances AS b
    WHERE b.order_id = o.order_id
);
```

If no orders should be lost, this must return zero rows.

## 21. Documenting the Reduction Process

A concise log lets teammates reproduce the issue without retracing every manual step.

| Field | Contents |
|---|---|
| Query ID | Query / repository method name |
| DBMS/version | Engine and version |
| Driver/version | JDBC driver |
| Input | Parameter types and fixture IDs |
| Baseline | Initial output or error code |
| Reduction | Parts removed or changed |
| Observation | Counts, duplicates, NULLs, errors |
| Root cause candidate | CTE / JOIN / subquery / predicate |
| Minimal reproducer | Minimal SQL + DDL/fixture |
| Regression test | Test name and outcome |

Never paste raw customer data or secrets into debug logs.

## 22. Common Mistakes

| Mistake | Consequence | Better Approach |
|---|---|---|
| Deleting many CTEs at once | Loses reproduction condition | Remove one step at a time and re-run |
| Inspecting only final SELECT | Cannot tell which CTE went wrong | `SELECT` each CTE directly |
| Adding DISTINCT to mask duplicates | Hides fan-out and breaks aggregates | Inspect JOIN cardinality |
| Running subquery standalone without correlation | Debug output diverges from original | Substitute correlation key with concrete ID |
| Dropping ORDER BY with pagination | Page row set shifts unpredictably | Keep deterministic sort and tie-breaker |
| Replacing parameters with wrong-type literals | Fails to reproduce bind bugs | Preserve JDBC types and values |
| Running each CTE on different snapshots | Data drifts between steps | Fixed fixture or single snapshot |
| Assuming CTEs always materialize | Misreads execution plans | Inspect actual DBMS/version plan |
| Using EXPLAIN alone to verify correctness | Plans do not prove business logic | Use fixtures and assertions |
| Comparing via EXCEPT while ignoring duplicates | Misses differing occurrence counts | Compare multiplicity |
| Turning LEFT JOIN into INNER JOIN while reducing | Drops unmatched rows | Preserve join semantics |
| Moving ON predicates to WHERE | Changes outer join results | Test separately and document |
| Shrinking fixtures past fan-out threshold | Bug vanishes artificially | Preserve bug-triggering cardinality |
| Dropping tenant filter on live data | Risk of cross-tenant data exposure | Use isolated fixtures |
| Checking only top 10 rows | Misses errors further down | Counts, key checks, and full fixtures |
| Editing the query before saving a reproducer | Cannot prove root cause later | Save baseline and fixture first |

## 23. Complete Practical Workflow

When a multi-CTE query fails:

1. Save the original SQL, parameters, bind types, DBMS/version, and error.
2. Create a reproducible fixture or snapshot.
3. Write a concrete assertion: wrong count, duplicate, missing row, wrong value, or timeout.
4. Sketch the CTE dependency graph.
5. Verify root CTEs using `SELECT`, `COUNT`, NULL, and duplicate checks.
6. Walk the dependency order, verifying each CTE in turn.
7. Isolate each subquery while preserving correlation keys and parameters.
8. Verify JOIN cardinality, `ON`/`WHERE`, NULLs, and data grain.
9. Verify `GROUP BY`/windows/pagination once intermediate sets are clean.
10. Drop unrelated predicates/CTEs/columns one by one, re-running the assertion after each edit.
11. Save the smallest minimal reproducer.
12. Fix the root cause, then run both the reproducer and the original query.
13. Write a regression test covering edge cases.
14. For performance bugs, inspect the actual plan under realistic workload scale.
15. Document the root cause and verification steps.

### 23.1. Decision Flowchart

```text
Failing query or wrong result
          |
          v
Reproducible with fixed inputs?
      |               |
     No              Yes
      |               |
Capture binds,     Classify failure
schema, snapshot       |
                      v
             Draw CTE dependency graph
                      |
                      v
             Verify root CTEs
                      |
                      v
             Verify each CTE in order
                      |
                      v
             Isolate each subquery
                      |
                      v
             Check JOINs / cardinality
                      |
                      v
             Build minimal reproducer
                      |
                      v
             Fix + regression test
                      |
                      v
             Run original query / inspect plan
```

## 24. Practice Exercises with Answers

### Exercise 1. Query Has Six CTEs and Returns the Wrong Total

**Question:** where do you start debugging?

**Answer:** save the baseline, draw the dependency graph, and `SELECT` directly from each CTE in dependency order. Compare counts, keys, and aggregates to locate the first faulty CTE.

### Exercise 2. Root CTE Returns 100 Rows, Next CTE Returns 20

**Question:** is that automatically a bug?

**Answer:** no. The downstream CTE may legitimately filter 80 rows per business rules. Inspect the predicates and excluded rows rather than assuming from counts alone.

### Exercise 3. JOIN Doubles Payment Totals

**Scenario:** an order has two items and two payments.

**Answer:** joining detail tables creates four rows. Aggregate items and payments separately per order before joining; verify cardinality.

### Exercise 4. Scalar Subquery Reports Multiple Rows

**Question:** what do you check?

**Answer:** run the inner query with a concrete correlation key and count rows. Decide whether to aggregate, filter, or pick one row via `ORDER BY` with a tie-breaker; never blindly slap `LIMIT` on.

### Exercise 5. NOT IN Returns Empty

**Scenario:** subquery contains a NULL `customer_id`.

**Answer:** NULL can turn `NOT IN` into UNKNOWN. Check for NULLs and consider `NOT EXISTS` if it matches the intended semantics.

### Exercise 6. EXISTS and JOIN Return Different Row Counts

**Answer:** `EXISTS` checks only existence and never multiplies outer rows from subquery duplicates; `JOIN` can produce multiple rows per outer row.

### Exercise 7. LEFT JOIN Drops Orders Without Payments

**Scenario:** condition on `p.status` placed in `WHERE`.

**Answer:** rows without payments have NULL `p.status`, so `WHERE` filters them out. To keep those orders, move appropriate predicates into `ON`.

### Exercise 8. CTE Contains Duplicate order_id

**Question:** should you add `DISTINCT` right away?

**Answer:** no. Inspect the JOIN and duplicate source first; `DISTINCT` can hide broken cardinality or leave aggregates wrong.

### Exercise 9. Query Fails Only for a Large Tenant

**Answer:** preserve that tenant's cardinality and skew in fixtures. For performance bugs, use workload-representative data and actual execution plans; tiny fixtures will not suffice.

### Exercise 10. Query Works in Console Yet Fails in JDBC

**Answer:** compare bind order/types/values, timezones, schema/`search_path`, roles, isolation levels, autocommit, session settings, and driver versions.

### Exercise 11. Standalone Subquery Is Right, Outer Query Still Wrong

**Answer:** inspect correlation predicates, aliases, outer filters, key types, and tenant filters.

### Exercise 12. EXCEPT Finds No Differences Yet Row Counts Differ

**Answer:** standard `EXCEPT` removes duplicates. Compare multiplicity using `GROUP BY` across all columns or keys with `COUNT(*)`.

### Exercise 13. Window Function Returns More Rows Than Expected

**Answer:** window functions preserve all input rows. Filter `row_number` in an outer query when you only want the top row per group.

### Exercise 14. Final Result Misses the Last Day of the Month

**Answer:** check `DATE`/`TIMESTAMP` types, timezones, and bounds. Use half-open intervals `[month_start, next_month_start)` with proper bind types.

### Exercise 15. CTE Is Right Alone Yet Full Query Fails

**Answer:** inspect JOINs/aggregates/predicates in downstream CTEs or the final `SELECT`; also confirm both runs read the same data snapshot.

### Exercise 16. Recursive CTE Loops Forever

**Answer:** inspect cycles, termination predicates, anchor, and recursive members; add a DBMS-appropriate recursion depth cap while debugging.

### Exercise 17. Dropping ORDER BY Makes the Bug Disappear

**Answer:** with pagination, ordering determines which rows land on each page. Keep a deterministic `ORDER BY` with a tie-breaker while reducing.

### Exercise 18. Query Fails on CAST

**Answer:** keep the `CAST` expression and narrow input rows to find the unparseable value. Check types/precision and `TRY_CAST`/`SAFE_CAST` where supported.

### Exercise 19. CTE Appears to Execute Multiple Times

**Question:** is a CTE a materialized temporary table?

**Answer:** not by default. Optimizers can inline or materialize depending on DBMS and version. Inspect the execution plan.

### Exercise 20. Finding Which CTE Makes the Query Slow

**Answer:** inspect the actual plan for operator row estimates vs. actuals, I/O, spills, and join strategies. CTEs organize logic; plans reveal actual execution.

### Exercise 21. Reduced Fixture Stops Reproducing the Bug

**Answer:** you stripped a necessary condition. Check triggering characteristics such as duplicates, NULLs, fan-out, boundary values, or cardinality, and restore the minimal subset needed.

### Exercise 22. Aggregate Differs from Source Total

**Answer:** inspect input rows feeding the aggregate, fan-out JOINs, predicates, NULLs, grain, and snapshots; reconcile with an independent query under identical filters.

### Exercise 23. Should You Remove the Tenant Predicate to Simplify Debugging?

**Answer:** never on real data. Build an isolated fixture and keep the tenant predicate; never turn debugging into cross-tenant access.

### Exercise 24. SQL Server Reports a CTE Syntax Error After Reduction

**Answer:** check for a semicolon before `WITH` in SQL Server batches and verify CTE aliases; syntax differs across dialects.

### Exercise 25. Query Has Four Nested Subqueries

**Answer:** peel from the inside out. Run the innermost query with a fixed correlation key, verify cardinality and NULLs, then add outer layers incrementally.

### Exercise 26. What Next After Fixing the Query?

**Answer:** run the minimal reproducer, the original query, integration tests with boundary fixtures, and inspect the actual plan if performance-related. Keep the regression test to prevent recurrence.

## 25. Official Documentation References

Syntax and optimizer behavior depend on DBMS and version:

- **PostgreSQL — WITH Queries (CTE):** https://www.postgresql.org/docs/current/queries-with.html
- **PostgreSQL — EXPLAIN:** https://www.postgresql.org/docs/current/sql-explain.html
- **PostgreSQL — Subquery Expressions:** https://www.postgresql.org/docs/current/functions-subquery.html
- **MySQL — WITH (Common Table Expressions):** https://dev.mysql.com/doc/refman/8.4/en/with.html
- **MySQL — EXPLAIN:** https://dev.mysql.com/doc/refman/8.4/en/explain.html
- **MariaDB — WITH / Common Table Expressions:** https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/selecting-data/common-table-expressions
- **SQL Server — WITH common_table_expression:** https://learn.microsoft.com/en-us/sql/t-sql/queries/with-common-table-expression-transact-sql
- **SQL Server — Execution Plans:** https://learn.microsoft.com/en-us/sql/relational-databases/performance/execution-plans
- **Oracle — SELECT:** https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/SELECT.html
- **Oracle — EXPLAIN PLAN:** https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/EXPLAIN-PLAN.html
- **SQLite — WITH Clause:** https://www.sqlite.org/lang_with.html
- **SQLite — EXPLAIN QUERY PLAN:** https://www.sqlite.org/eqp.html
- **Java JDBC — PreparedStatement:** https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html

## Conclusion

Query reduction is a controlled investigative technique:

- Capture the original SQL, parameters, schema, DBMS, and reproduction conditions before editing.
- Sketch the dependency graph and verify each CTE in order.
- Isolate subqueries while preserving correlation keys, parameter types, and semantics.
- Verify cardinality, duplicates, NULLs, JOINs, aggregates, windows, and pagination.
- Use the smallest fixture that still reproduces the bug; compare both values and multiplicities.
- Use execution plans to investigate performance, not as a substitute for verifying result correctness.
- After fixing, re-run the reproducer, full query, and regression tests.

**Most important rule: change only one intentional piece per reduction step, then re-run the exact failing assertion.** That pinpoints the very first CTE or subquery that corrupts the result instead of guessing blindly at the outermost SQL statement.
