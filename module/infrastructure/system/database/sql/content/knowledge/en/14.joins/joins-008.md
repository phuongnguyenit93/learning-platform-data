# Multi-Column JOINs and Non-Equi Join Conditions

In SQL, a table join condition does not have to be just `a.id = b.id`. Real-world data often requires **multiple columns matching simultaneously**, such as a `(tenant_id, order_id)` pair, or checking **non-equality** relationships, such as "order date falls within a price list's validity window", "value falls inside a discount tier", "two time intervals overlap", or "fetch the most recent record before a point in time".

If you omit one column of a composite key, an order from tenant A can accidentally join with line items from tenant B. If you use the wrong boundary operator, a price change date can match **two** price versions. If you move a right-table filter from `ON` to `WHERE` in a `LEFT JOIN`, orders without matching lines can vanish from the report.

This lesson belongs to **Database SQL → Table Joins**, focusing on expressing, reading, and verifying the correctness of **multi-column `JOIN`s and non-equality `JOIN` conditions** (*non-equi joins*). Directly runnable examples primarily use **PostgreSQL**; general SQL principles and DBMS differences are clearly distinguished.

## 1. A Join Condition Is a Logical Expression

Common structure:

```sql
SELECT ...
FROM table_a AS a
JOIN table_b AS b
  ON join_condition;
```

`ON join_condition` is a **conditional expression**, not restricted to a single equality comparison.

Examples:

```sql
-- Joining on two equal columns
ON a.tenant_id = b.tenant_id
AND a.order_id  = b.order_id

-- Joining on one equal column and a value range
ON a.tenant_id = b.tenant_id
AND a.order_date >= b.valid_from
AND a.order_date <  b.valid_to

-- Joining on a greater-than-or-equal condition
ON a.amount >= b.minimum_amount

-- Joining on a compound multi-rule condition
ON a.category = b.category
AND a.amount >= b.minimum_amount
AND (a.amount < b.maximum_amount OR b.maximum_amount IS NULL)
```

In SQL, the `ON` condition is evaluated under three-valued logic: **TRUE**, **FALSE**, **UNKNOWN**. A row pair counts as a match when the join condition is **TRUE**. `FALSE` or `UNKNOWN` does not produce a match.

**Two questions you must always answer:**

1. **By what criteria do rows match?** That is the content of the `ON` condition.
2. **If a row does not match, should it still be kept?** That decides the join type: `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, or `FULL JOIN`.

The same condition with different `JOIN` types can produce different result sets.

## 2. Practice Data: Multi-Tenant Orders and Effective-Dated Price Lists

The examples below use PostgreSQL with three temporary tables modeling a single ordering system:

- `join_orders_lab`: each order is identified by **two columns** `(tenant_id, order_id)`.
- `join_lines_lab`: product line items belonging to orders; intentionally includes orphan lines with no matching order to observe `JOIN` behavior.
- `join_prices_lab`: price lists with validity intervals; the same product can have multiple price versions.

Run the statements in **one practice PostgreSQL connection**. A `TEMP TABLE` is session-scoped; if a table name already exists in the same session, open a new session or rename tables before re-running.

### 2.1. Orders Table

```sql
CREATE TEMP TABLE join_orders_lab (
    tenant_id     TEXT NOT NULL,
    order_id      INTEGER NOT NULL,
    customer_name TEXT NOT NULL,
    ordered_on    DATE NOT NULL,
    order_status  TEXT NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);

INSERT INTO join_orders_lab
    (tenant_id, order_id, customer_name, ordered_on, order_status)
VALUES
    ('T1', 101, 'An',    DATE '2026-04-10', 'PAID'),
    ('T1', 102, 'Bình',  DATE '2026-04-15', 'PAID'),
    ('T1', 104, 'Hà',    DATE '2026-05-02', 'CANCELLED'),
    ('T2', 101, 'Cường', DATE '2026-04-12', 'PAID'),
    ('T2', 103, 'Dung',  DATE '2026-05-03', 'PENDING'),
    ('T3', 105, 'Linh',  DATE '2026-04-05', 'PAID');
```

Notice: **`order_id = 101` appears in both T1 and T2**. This is not a duplicate key because the table's primary key is the **pair `(tenant_id, order_id)`**, not `order_id` alone.

### 2.2. Line Items Table

```sql
CREATE TEMP TABLE join_lines_lab (
    line_id   INTEGER PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    order_id  INTEGER NOT NULL,
    sku       TEXT NOT NULL,
    quantity  INTEGER NOT NULL CHECK (quantity > 0)
);

INSERT INTO join_lines_lab
    (line_id, tenant_id, order_id, sku, quantity)
VALUES
    (1, 'T1', 101, 'P01', 2),
    (2, 'T1', 101, 'P02', 1),
    (3, 'T1', 102, 'P01', 3),
    (4, 'T2', 101, 'P01', 1),
    (5, 'T2', 103, 'P02', 2),
    (6, 'T1', 999, 'P01', 1),
    (7, 'T2', 999, 'P09', 1),
    (8, 'T1', 104, 'P02', 1);
```

Two rows `line_id = 6, 7` have `order_id = 999` and no corresponding order. For this exercise, `join_lines_lab` **declares no foreign key** so we can keep examples of unmatched child rows; production systems generally require appropriate data integrity policies.

### 2.3. Effective-Dated Price Table

```sql
CREATE TEMP TABLE join_prices_lab (
    price_id   INTEGER PRIMARY KEY,
    tenant_id  TEXT NOT NULL,
    sku        TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to   DATE,
    unit_price NUMERIC(12, 2) NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO join_prices_lab
    (price_id, tenant_id, sku, valid_from, valid_to, unit_price)
VALUES
    (1, 'T1', 'P01', DATE '2026-01-01', DATE '2026-04-15', 10.00),
    (2, 'T1', 'P01', DATE '2026-04-15', NULL,              12.00),
    (3, 'T1', 'P02', DATE '2026-01-01', NULL,              30.00),
    (4, 'T2', 'P01', DATE '2026-01-01', NULL,              20.00),
    (5, 'T2', 'P02', DATE '2026-01-01', DATE '2026-05-01', 30.00),
    (6, 'T2', 'P02', DATE '2026-05-01', NULL,              35.00);
```

Conventions for the price table:

- `valid_from` is the **inclusive start date**, included in the interval.
- `valid_to` is the **exclusive end date**, **not** included in the interval.
- `valid_to IS NULL` means **no end-date limit yet** under the example's data contract.

The notation **`[valid_from, valid_to)`** is a *half-open* interval: inclusive on the left, exclusive on the right. It allows consecutive price versions to share a boundary date without overlapping effective dates.

## 3. Multi-Column JOIN: Matching the Full Composite Key

### 3.1. Joining Properly on tenant_id and order_id

```sql
SELECT
    o.tenant_id,
    o.order_id,
    o.customer_name,
    l.line_id,
    l.sku,
    l.quantity
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
ORDER BY o.tenant_id, o.order_id, l.line_id;
```

The result includes rows satisfying **both** conditions:

| tenant_id | order_id | customer_name | line_id | sku | quantity |
| --- | ---: | --- | ---: | --- | ---: |
| T1 | 101 | An | 1 | P01 | 2 |
| T1 | 101 | An | 2 | P02 | 1 |
| T1 | 102 | Bình | 3 | P01 | 3 |
| T1 | 104 | Hà | 8 | P02 | 1 |
| T2 | 101 | Cường | 4 | P01 | 1 |
| T2 | 103 | Dung | 5 | P02 | 2 |

- Order T1–101 matches two lines: 1 and 2.
- Order T2–101 matches only line 4.
- Order T3–105 has no line items, so it does not appear in `INNER JOIN`.
- Lines 6 and 7 have no matching parent order, so they do not appear.

**Combining conditions with `AND` means every condition must be true for the same pair of rows.**

### 3.2. What Happens If You Join Only on order_id?

```sql
-- Intentionally missing tenant_id condition: DO NOT use on multi-tenant data
SELECT o.tenant_id AS order_tenant,
       l.tenant_id AS line_tenant,
       o.order_id,
       l.line_id
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.order_id = l.order_id
ORDER BY o.order_id, o.tenant_id, l.line_id;
```

Because `order_id = 101` exists in both T1 and T2, each order also matches line items from the other tenant:

- Order **T1–101** gets paired with **T2–101 / line 4**.
- Order **T2–101** gets paired with **T1–101 / lines 1, 2**.

This is a **data-mismatch bug**, not just a performance issue. In multi-tenant applications, omitting `tenant_id` in a join condition can leak data from another scope into results; proper constraints, access controls, and query predicates must all be designed together.

### 3.3. A Composite Key Differs from Independent Filters

The condition:

```sql
ON o.tenant_id = l.tenant_id
AND o.order_id = l.order_id
```

means "**the tenant/order pair of both tables must match together**". It does not mean "either tenant matches or order matches". Avoid writing:

```sql
-- Wrong if the relationship requires matching the key pair:
ON o.tenant_id = l.tenant_id
OR o.order_id = l.order_id
```

`OR` admits many row pairs that are not the same order, potentially causing huge result blowups. Use `OR` only when the business rule genuinely allows **either of two alternative relationships** and you have accounted for one row matching multiple branches.

## 4. USING for Multiple Columns and Its Limitations

When two tables share **identical column names** and the relationship uses pure equality per column pair, PostgreSQL supports:

```sql
SELECT tenant_id,
       order_id,
       o.customer_name,
       l.line_id,
       l.sku
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
USING (tenant_id, order_id)
ORDER BY tenant_id, order_id, line_id;
```

`USING (tenant_id, order_id)` expresses equality between the identically named columns of both tables. In PostgreSQL, `JOIN ... USING` projects shared columns as **coalesced merged columns**, rather than two copies of `tenant_id` and two copies of `order_id` as `SELECT *` with `ON` does.

Comparison:

```sql
-- Composite key expressed using USING
JOIN join_lines_lab AS l
USING (tenant_id, order_id)

-- Composite key expressed using ON
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
```

`USING` **cannot replace `ON`** when comparing differently named columns or non-equality conditions:

```sql
-- ON is required to express time-based comparison
JOIN join_prices_lab AS p
  ON p.tenant_id = l.tenant_id
 AND p.sku = l.sku
 AND o.ordered_on >= p.valid_from
```

Do not use `NATURAL JOIN` to automatically join on every identically named column: if the schema changes or two columns share a name with different meanings, results can silently break.

## 5. What Is a Non-Equi Join Condition?

A **non-equi join** is a join whose condition does not rely solely on `=`. Common comparisons include `<`, `<=`, `>`, `>=`, `<>`; they can also include `BETWEEN`, range checks, string operators, functions, or DBMS-specific operators.

For example, suppose one table holds score bands and another holds customer points. We want to find the band containing each customer's points:

```sql
WITH scores(customer_id, points) AS (
    VALUES
        (1, 45),
        (2, 50),
        (3, 99),
        (4, 100),
        (5, NULL::INTEGER)
),
levels(level_name, min_points, max_points) AS (
    VALUES
        ('bronze',   0,  50),
        ('silver',  50, 100),
        ('gold',   100, 1000000)
)
SELECT s.customer_id,
       s.points,
       l.level_name
FROM scores AS s
LEFT JOIN levels AS l
  ON s.points >= l.min_points
 AND s.points <  l.max_points
ORDER BY s.customer_id;
```

Result:

| customer_id | points | level_name |
| ---: | ---: | --- |
| 1 | 45 | bronze |
| 2 | 50 | silver |
| 3 | 99 | silver |
| 4 | 100 | gold |
| 5 | `NULL` | `NULL` |

There is no shared key column between the two tables. The condition `points >= min_points AND points < max_points` identifies the band containing the value, while `LEFT JOIN` keeps customer 5 even when no level can be determined.

### Half-Open [min, max) vs. BETWEEN

In SQL, `BETWEEN lower AND upper` normally **includes both endpoints**:

```sql
s.points BETWEEN l.min_points AND l.max_points
```

This is equivalent to:

```sql
s.points >= l.min_points
AND s.points <= l.max_points
```

If two adjacent tiers were `[0,50]` and `[50,100]` using `BETWEEN`, a score of **50** would match **both**. Hence, when intervals are designed sequentially without boundary overlap, using **`>= min` and `< max`** is easier to control.

**It is not that `BETWEEN` is always wrong:** it fits when both endpoints are genuinely inclusive under the data contract, such as closed date ranges designed not to overlap.

## 6. Joining an Effective-Dated Price List: Both Multi-Column and Inequality

This is the central example combining both techniques:

1. Same tenant.
2. Same product SKU.
3. Order date **on or after price start date**.
4. Order date **strictly before price end date**, or the price record has no end date yet.

```sql
SELECT
    o.tenant_id,
    o.order_id,
    o.ordered_on,
    l.line_id,
    l.sku,
    l.quantity,
    p.price_id,
    p.unit_price,
    l.quantity * p.unit_price AS line_amount
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
LEFT JOIN join_prices_lab AS p
  ON p.tenant_id = l.tenant_id
 AND p.sku       = l.sku
 AND o.ordered_on >= p.valid_from
 AND (
      o.ordered_on < p.valid_to
      OR p.valid_to IS NULL
 )
ORDER BY o.tenant_id, o.order_id, l.line_id;
```

Result on the sample data:

| tenant | order_id | line_id | sku | ordered_on | price_id | unit_price | line_amount |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: |
| T1 | 101 | 1 | P01 | 2026-04-10 | 1 | 10.00 | 20.00 |
| T1 | 101 | 2 | P02 | 2026-04-10 | 3 | 30.00 | 30.00 |
| T1 | 102 | 3 | P01 | 2026-04-15 | 2 | 12.00 | 36.00 |
| T1 | 104 | 8 | P02 | 2026-05-02 | 3 | 30.00 | 30.00 |
| T2 | 101 | 4 | P01 | 2026-04-12 | 4 | 20.00 | 20.00 |
| T2 | 103 | 5 | P02 | 2026-05-03 | 6 | 35.00 | 70.00 |

**Key boundary:** order **T1–102** on exactly `2026-04-15` picks price version `price_id = 2`, because the old price has `valid_to = '2026-04-15'` and the right boundary is exclusive. Similarly, order **T2–103** on `2026-05-03` picks price `35.00` from the version starting `2026-05-01`.

Choosing `LEFT JOIN` with the price table lets the line item still appear if **no valid price is found**; `unit_price` and `line_amount` become `NULL`. If the application requires every line to have a price, you can use `INNER JOIN` to take only priced lines **or** keep `LEFT JOIN` and flag missing prices in a status column. Do not silently drop lines from a revenue report if missing prices represent a data-quality issue that needs attention.

### When valid_to Is NULL

The condition:

```sql
o.ordered_on < p.valid_to OR p.valid_to IS NULL
```

is wrapped in parentheses because it is **one part of the price-validity rule**, not an independent `OR` branch for the entire join. When `valid_to` is `NULL`, `o.ordered_on < p.valid_to` returns UNKNOWN; `p.valid_to IS NULL` returns TRUE, so the parenthesized condition evaluates to TRUE.

Without parentheses:

```sql
-- Bug: OR bypasses tenant, sku, and valid_from conditions
ON p.tenant_id = l.tenant_id
AND p.sku = l.sku
AND o.ordered_on >= p.valid_from
AND o.ordered_on < p.valid_to
OR p.valid_to IS NULL
```

SQL binds `AND` tighter than `OR`, equivalent to:

```text
(matching tenant
 AND matching sku
 AND date >= valid_from
 AND date < valid_to)
OR valid_to IS NULL
```

This can match **every open-ended price row** to every line item, even across different tenants or products. It is one of the most dangerous non-equi join bugs.

## 7. Detecting Overlapping Validity Intervals

A date-based `JOIN` can produce **multiple price rows** for the same line item if the price table contains overlapping intervals.

For instance, suppose a product has two intervals:

```text
Price A: [2026-04-01, 2026-04-20)
Price B: [2026-04-10, 2026-05-01)
                    ↑
        2026-04-15 belongs to both A and B
```

When joining on `2026-04-15`, both price records satisfy the condition. SQL does not automatically pick "the newer one" or "the cheaper one". When two rows match, the result normally contains **two rows**.

The overlap condition for two half-open intervals `[start_a,end_a)` and `[start_b,end_b)` with finite ends is:

\[
start_a < end_b \quad\text{and}\quad start_b < end_a
\]

You can detect overlapping interval pairs in the price table using a **self join**:

```sql
SELECT
    a.tenant_id,
    a.sku,
    a.price_id AS first_price_id,
    b.price_id AS second_price_id
FROM join_prices_lab AS a
JOIN join_prices_lab AS b
  ON a.tenant_id = b.tenant_id
 AND a.sku       = b.sku
 AND a.price_id  < b.price_id
 AND (a.valid_to IS NULL OR b.valid_from < a.valid_to)
 AND (b.valid_to IS NULL OR a.valid_from < b.valid_to)
ORDER BY a.tenant_id, a.sku, a.price_id, b.price_id;
```

On the initial sample dataset, the query returns zero rows because the versions were designed not to overlap.

Condition explanation:

- `a.price_id < b.price_id` returns each **distinct pair once**, without comparing a price row to itself.
- The two date conditions detect intervals that **genuinely overlap**, treating `NULL` as no upper bound.
- `<` is used instead of `<=` because two half-open intervals that merely **touch at a boundary** do not overlap.

This condition assumes `valid_from` is non-`NULL`, `valid_to` (when present) exceeds `valid_from`, and `NULL` denotes an unbounded end. If data can contain invalid intervals or uses closed endpoints, the formula must be adjusted.

### Preventing Overlaps Rather Than Just Detecting Them

For effective-dated price tables, you can adopt one or more safeguards:

- Clearly define the `[valid_from, valid_to)` interval contract.
- Use constraints to forbid `valid_to <= valid_from`.
- Enforce **non-overlapping intervals** in write workflows.
- Use DBMS interval constraints where appropriate; PostgreSQL provides `daterange`/`tsrange` types and exclusion constraints, though those require deliberate schema design.
- If multiple valid rows are allowed under a priority policy, specify the tie-breaking selection algorithm clearly (which version wins, and how ties on start dates are resolved).

Do not mechanically patch duplicate results with `SELECT DISTINCT`: it hides the symptom while still risking wrong prices and wrong totals.

## 8. ON and WHERE Cannot Be Swapped Arbitrarily in OUTER JOINs

This is the core difference between **"matching criteria"** and **"result-retention criteria"**.

### 8.1. INNER JOIN: Simple Filters Can Usually Move

With `INNER JOIN`, these two queries are generally equivalent in **result set** when predicates are standard deterministic SQL expressions:

```sql
-- Condition in ON
SELECT o.tenant_id, o.order_id, l.line_id
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
 AND l.quantity >= 2;
```

```sql
-- Same condition in WHERE of INNER JOIN
SELECT o.tenant_id, o.order_id, l.line_id
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
WHERE l.quantity >= 2;
```

Both keep only line items with `quantity >= 2` that match a parent order by the key pair. On our sample data, those are **lines 1, 3, 5**.

Still, keep **key-matching relationships** in `ON` and **report filters** in `WHERE` whenever possible so readers can easily follow intent. Exceptions can occur with non-pure expressions, functions with side effects, or optimizer behaviors; do not treat moving predicates as a blind rewrite rule for all SQL.

### 8.2. LEFT JOIN: Conditions in ON Preserve Unmatched Rows

```sql
SELECT
    o.tenant_id,
    o.order_id,
    l.line_id,
    l.quantity
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
 AND l.quantity >= 2
ORDER BY o.tenant_id, o.order_id, l.line_id;
```

The condition `l.quantity >= 2` allows only lines with sufficient quantity to **match onto an order**. Every left-side order is still kept, even with no qualifying lines; in that case `l.line_id` and `l.quantity` are `NULL`.

On the sample data:

- T1–101 matches line 1 (`quantity = 2`); line 2 is excluded from the match.
- T1–102 matches line 3 (`quantity = 3`).
- T2–103 matches line 5 (`quantity = 2`).
- T1–104, T2–101, and T3–105 still have result rows, with `NULL` on the `l` side.

### 8.3. Moving a Right-Table Condition to WHERE Can Drop Left Rows

```sql
SELECT
    o.tenant_id,
    o.order_id,
    l.line_id,
    l.quantity
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
WHERE l.quantity >= 2
ORDER BY o.tenant_id, o.order_id, l.line_id;
```

Rows without matches or with `quantity < 2` are dropped after the join. In this example, only **3 rows remain: lines 1, 3, 5**.

Comparison table:

| Placement of `l.quantity >= 2` | Keeps orders without lines ≥ 2? | Meaning |
| --- | --- | --- |
| `LEFT JOIN ... ON ... AND l.quantity >= 2` | Yes | Keep all orders, attaching qualifying lines |
| `LEFT JOIN ... ON ... WHERE l.quantity >= 2` | No | Keep only orders/lines that have qualifying lines |

This rule is especially critical when `ON` contains date-range comparisons or version bounds: moving the predicate to `WHERE` can wipe out rows **missing a price list** that the business needed to detect.

### 8.4. To Find Unmatched Rows, Check a Non-Null Key or Use NOT EXISTS

Find orders **without any line items yet**:

```sql
SELECT o.tenant_id, o.order_id
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
WHERE l.line_id IS NULL
ORDER BY o.tenant_id, o.order_id;
```

The result is **T3–105**. `line_id` is the non-`NULL` primary key of the line items table, so `l.line_id IS NULL` after `LEFT JOIN` means no matching row exists.

Equivalent expression using `NOT EXISTS`:

```sql
SELECT o.tenant_id, o.order_id
FROM join_orders_lab AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM join_lines_lab AS l
    WHERE l.tenant_id = o.tenant_id
      AND l.order_id  = o.order_id
)
ORDER BY o.tenant_id, o.order_id;
```

`NOT EXISTS` often communicates intent more clearly when the goal is "**no qualifying row exists**" and avoids duplicating left rows when multiple right rows match. It can also be used with inequality conditions.

## 9. Time-Based Filters in ON and WHERE

A frequent requirement:

> Retrieve **all orders**, with line items if any, using only the price list effective on the order date.

To avoid losing orders that lack line items or lack prices, reason through each `LEFT JOIN` level:

```sql
SELECT
    o.tenant_id,
    o.order_id,
    l.line_id,
    l.sku,
    p.unit_price
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
LEFT JOIN join_prices_lab AS p
  ON p.tenant_id = l.tenant_id
 AND p.sku       = l.sku
 AND o.ordered_on >= p.valid_from
 AND (o.ordered_on < p.valid_to OR p.valid_to IS NULL)
ORDER BY o.tenant_id, o.order_id, l.line_id;
```

For a line item without a price, `p.unit_price` is `NULL`, yet the order/line row remains. For order T3–105 with no line items, both `l` and `p` columns are `NULL`.

If you add:

```sql
WHERE p.unit_price > 0
```

every unpriced row is dropped because `NULL > 0` evaluates to UNKNOWN. When you need to catch rows missing prices, do not apply such a filter and then assume the dataset is complete.

You can output a status column:

```sql
SELECT o.tenant_id, o.order_id, l.line_id,
       CASE
           WHEN l.line_id IS NULL THEN 'no_line'
           WHEN p.price_id IS NULL THEN 'missing_price'
           ELSE 'priced'
       END AS join_status
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
LEFT JOIN join_prices_lab AS p
  ON p.tenant_id = l.tenant_id
 AND p.sku = l.sku
 AND o.ordered_on >= p.valid_from
 AND (o.ordered_on < p.valid_to OR p.valid_to IS NULL)
ORDER BY o.tenant_id, o.order_id, l.line_id;
```

The status column distinguishes **no line item** from **has line item but missing price**. Our sample data currently has no valid child line missing a price; in real data with that case, the `missing_price` branch detects it.

## 10. Joining on Overlapping Time Intervals

Another kind of non-equi join does not ask "which interval contains this timestamp?" but **"do two intervals overlap?"**.

For instance, identifying a work shift that overlaps a maintenance window. Under half-open interval conventions, two intervals `[a_start,a_end)` and `[b_start,b_end)` genuinely overlap when:

```sql
a.start_at < b.end_at
AND b.start_at < a.end_at
```

Practice on date intervals without creating permanent tables:

```sql
WITH shifts(shift_id, start_on, end_on) AS (
    VALUES
        (1, DATE '2026-06-01', DATE '2026-06-04'),
        (2, DATE '2026-06-04', DATE '2026-06-07'),
        (3, DATE '2026-06-06', DATE '2026-06-09')
),
maintenance(maintenance_id, start_on, end_on) AS (
    VALUES
        (10, DATE '2026-06-03', DATE '2026-06-05'),
        (11, DATE '2026-06-09', DATE '2026-06-10')
)
SELECT
    s.shift_id,
    m.maintenance_id
FROM shifts AS s
JOIN maintenance AS m
  ON s.start_on < m.end_on
 AND m.start_on < s.end_on
ORDER BY s.shift_id, m.maintenance_id;
```

The result is two pairs: **(1,10)** and **(2,10)**.

- Shift 1 `[06-01,06-04)` overlaps maintenance 10 `[06-03,06-05)`.
- Shift 2 `[06-04,06-07)` also overlaps maintenance 10.
- Shift 3 ends `06-09` and maintenance 11 starts `06-09`; the two intervals **touch at the boundary without overlapping** under half-open conventions.

In real systems using `TIMESTAMP` or `TIMESTAMPTZ`, define instant semantics, time zones, boundary inclusivity, and `NULL` endpoint handling. Being off by one `<` vs. `<=` can cause double-booking or missed overlaps.

### PostgreSQL-Specific Range Operators

PostgreSQL provides `daterange`, `tsrange`, `tstzrange` types and the overlap operator `&&`. Illustrative example:

```sql
SELECT
    daterange(DATE '2026-06-01', DATE '2026-06-04', '[)')
    &&
    daterange(DATE '2026-06-03', DATE '2026-06-05', '[)')
    AS overlaps;
```

The result is `TRUE`. This is a **PostgreSQL-specific** feature, not portable SQL syntax. The `<` comparisons above remain a clear, widely portable starting point.

## 11. Greater-Than / Less-Than JOINs and the Risk of Generating Many Pairs

Consider two sets:

```sql
WITH thresholds(minimum_score) AS (
    VALUES (20), (50), (80)
),
students(student_id, score) AS (
    VALUES (1, 30), (2, 60), (3, 90)
)
SELECT
    s.student_id,
    s.score,
    t.minimum_score
FROM students AS s
JOIN thresholds AS t
  ON s.score >= t.minimum_score
ORDER BY s.student_id, t.minimum_score;
```

Result:

| student_id | score | minimum_score |
| ---: | ---: | ---: |
| 1 | 30 | 20 |
| 2 | 60 | 20 |
| 2 | 60 | 50 |
| 3 | 90 | 20 |
| 3 | 90 | 50 |
| 3 | 90 | 80 |

One student can satisfy **multiple thresholds at once**. `JOIN` does not automatically pick only the highest threshold.

If the goal is **"get the highest threshold each student reached"**, you can aggregate:

```sql
WITH thresholds(minimum_score) AS (
    VALUES (20), (50), (80)
),
students(student_id, score) AS (
    VALUES (1, 30), (2, 60), (3, 90)
)
SELECT s.student_id,
       MAX(t.minimum_score) AS highest_reached_threshold
FROM students AS s
LEFT JOIN thresholds AS t
  ON s.score >= t.minimum_score
GROUP BY s.student_id
ORDER BY s.student_id;
```

The highest thresholds are **20, 50, 80**. Using `LEFT JOIN` keeps students who meet no threshold with a `NULL` result.

**Rule:** non-equi joins frequently create **one-to-many** or **many-to-many** relationships. Before running `SUM` or `COUNT` on the result, determine how many target rows a single source row is allowed to match.

## 12. Selecting One Best-Matching Record Instead of All Matches

A common problem is the *as-of join*: for each event, find the configuration or record whose effective timestamp is the latest one **not exceeding the event timestamp**.

Suppose a configuration table has multiple versions **without `valid_to`**, storing only `effective_from`:

```sql
WITH events(event_id, occurred_on) AS (
    VALUES
        (1, DATE '2026-04-10'),
        (2, DATE '2026-04-15'),
        (3, DATE '2026-05-03')
),
config_versions(version_id, effective_from, rate) AS (
    VALUES
        (1, DATE '2026-01-01', 0.05::NUMERIC),
        (2, DATE '2026-04-15', 0.08::NUMERIC),
        (3, DATE '2026-05-01', 0.10::NUMERIC)
)
SELECT e.event_id,
       e.occurred_on,
       c.version_id,
       c.rate
FROM events AS e
LEFT JOIN LATERAL (
    SELECT v.version_id, v.rate
    FROM config_versions AS v
    WHERE v.effective_from <= e.occurred_on
    ORDER BY v.effective_from DESC, v.version_id DESC
    LIMIT 1
) AS c ON TRUE
ORDER BY e.event_id;
```

Result:

| event_id | occurred_on | version_id | rate |
| ---: | --- | ---: | ---: |
| 1 | 2026-04-10 | 1 | 0.05 |
| 2 | 2026-04-15 | 2 | 0.08 |
| 3 | 2026-05-03 | 3 | 0.10 |

Explanation:

- `v.effective_from <= e.occurred_on` is a **non-equality** condition.
- `LATERAL` lets the subquery reference the current row `e`.
- `ORDER BY v.effective_from DESC, v.version_id DESC LIMIT 1` picks the single latest version; the second criterion breaks ties if multiple versions share the same date.
- `LEFT JOIN ... ON TRUE` preserves events that have no prior version; `c` columns are `NULL` in that case.

This example is **PostgreSQL-specific** (though `LATERAL` is supported in several other systems). SQL Server commonly uses `OUTER APPLY` for this pattern; other DBMSs can use `ROW_NUMBER` window functions or subqueries depending on syntax.

Never use `LIMIT 1` without `ORDER BY`: when multiple records match, the chosen row can be non-deterministic.

## 13. NULLs in Multi-Column Join Conditions

Under ordinary equality:

```sql
a.optional_code = b.optional_code
```

if one or both values are `NULL`, the comparison evaluates to **UNKNOWN**, not TRUE. Thus, two rows both having `optional_code IS NULL` **do not match** under `=` alone.

Example:

```sql
WITH a(id, code) AS (
    VALUES (1, NULL::TEXT), (2, 'X'::TEXT)
),
b(id, code) AS (
    VALUES (10, NULL::TEXT), (20, 'X'::TEXT)
)
SELECT a.id AS a_id,
       b.id AS b_id
FROM a
JOIN b ON a.code = b.code
ORDER BY a.id, b.id;
```

The result contains only **(2,20)**.

### Treating Two NULLs as Matching

PostgreSQL supports `IS NOT DISTINCT FROM`:

```sql
WITH a(id, code) AS (
    VALUES (1, NULL::TEXT), (2, 'X'::TEXT)
),
b(id, code) AS (
    VALUES (10, NULL::TEXT), (20, 'X'::TEXT)
)
SELECT a.id AS a_id,
       b.id AS b_id
FROM a
JOIN b
  ON a.code IS NOT DISTINCT FROM b.code
ORDER BY a.id, b.id;
```

The result includes **(1,10)** and **(2,20)**.

This operator returns TRUE for two `NULL` values; it is useful if the business **explicitly specifies** "two missing codes belong to the same group". However, if `NULL` means "unknown code", matching two rows with unknown codes can corrupt data.

An alternative, explicit though verbose formulation:

```sql
ON (
     a.code = b.code
     OR (a.code IS NULL AND b.code IS NULL)
   )
```

Do not blindly write:

```sql
ON COALESCE(a.code, 'UNKNOWN') = COALESCE(b.code, 'UNKNOWN')
```

if `'UNKNOWN'` could appear as a real code. In that case, a `NULL` would falsely match `'UNKNOWN'`. Applying a function to a column can also interfere with index usage.

### NULL in Range Conditions

In a non-equi join:

```sql
ON a.date_value >= b.valid_from
AND a.date_value < b.valid_to
```

if `b.valid_to IS NULL`, the second condition is UNKNOWN, so the row pair fails to match. To make `NULL` mean "no end date", **state that rule explicitly**:

```sql
AND (a.date_value < b.valid_to OR b.valid_to IS NULL)
```

Do not assume every `NULL` end-date column means "infinity"; in another system it might mean "unknown", and handling must follow the data contract.

## 14. Counting Join Results: Left Rows vs. Matched Pairs

A valid `JOIN` condition can still return more rows than expected due to one-to-many relationships.

Example:

```sql
SELECT
    o.tenant_id,
    o.order_id,
    COUNT(l.line_id) AS matched_line_count
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
GROUP BY o.tenant_id, o.order_id
ORDER BY o.tenant_id, o.order_id;
```

Result:

| tenant_id | order_id | matched_line_count |
| --- | ---: | ---: |
| T1 | 101 | 2 |
| T1 | 102 | 1 |
| T1 | 104 | 1 |
| T2 | 101 | 1 |
| T2 | 103 | 1 |
| T3 | 105 | 0 |

`COUNT(l.line_id)` counts **actually matched line items**. With `COUNT(*)`, order T3–105 would show `COUNT(*) = 1` because `LEFT JOIN` emits one preserved left row with `NULL` in `l`'s columns.

### Watch Out When Computing SUM After a Multi-Match JOIN

Suppose you join orders, line items, and **two** price records match the same line. One line item becomes two result rows; if you run:

```sql
SUM(l.quantity * p.unit_price)
```

the amount can be **doubled or summed across two prices**, depending on the data. Before aggregating, determine:

- **How many** valid price records can a single line item match?
- Is there an overlap constraint or a single-version selection rule?
- Are the records distinct detail lines or duplicates from an under-constrained join condition?
- Is `SUM` computed at the line, order, or group level?

`DISTINCT` is not a general fix: two real line items can share identical quantity and price yet must both be counted.

## 15. Performance of Multi-Column and Non-Equi Joins

Multi-column `JOIN`s can leverage indexes and data statistics when designed properly. Yet there is no universal "just add an index and it's fast" rule; inspect actual queries, row counts, selectivity, data distribution, and optimizer plans.

### 15.1. Multi-Column Indexes for Composite Keys

When `tenant_id` and `order_id` are frequently joined together:

```sql
-- Illustrative example; not required for the lab exercise
CREATE INDEX ON join_lines_lab (tenant_id, order_id);
```

In `join_orders_lab`, `PRIMARY KEY (tenant_id, order_id)` already creates a structure enforcing uniqueness and supporting key lookups in PostgreSQL. The line items table lacks a foreign key for demonstration; in a real system, add a composite foreign key:

```sql
-- Structural sketch for a real system:
-- FOREIGN KEY (tenant_id, order_id)
-- REFERENCES orders (tenant_id, order_id)
```

Do not apply that foreign key directly to `join_lines_lab` while the sample data intentionally includes two orphan lines without parent orders, as the constraint would reject the demo data.

**Column order in a composite index** determines which filter predicates benefit; for example, index `(tenant_id, order_id)` and `(order_id, tenant_id)` are not equivalent across all query plans. Choose column order based on `WHERE`, `JOIN`, and common access patterns.

### 15.2. Combining Equality and Inequality

A price-table case:

```sql
ON p.tenant_id = l.tenant_id
AND p.sku = l.sku
AND p.valid_from <= o.ordered_on
```

can pair well with an index like:

```sql
-- Example index design direction in PostgreSQL
CREATE INDEX ON join_prices_lab (tenant_id, sku, valid_from);
```

Equality columns narrow the candidate set effectively first, and then the date condition narrows it further. However, `valid_to IS NULL OR ...`, number of price versions, interval overlaps, and the optimizer's join algorithm choice all affect performance. Do not claim this index is always optimal for every dataset.

### 15.3. Candidate Sets Can Become Huge

A simple condition:

```sql
ON a.value < b.value
```

can produce vast numbers of row pairs, especially when no equality key restricts candidates. Two tables of `n` and `m` rows can generate up to `n × m` pairs before applying the condition; a large enough result consumes heavy memory, CPU, and network time.

For queries seeking "one best match", consider `LATERAL`, `ROW_NUMBER`, or appropriate aggregation instead of fetching all pairs and filtering in the application.

### 15.4. Inspecting Plans with EXPLAIN

In PostgreSQL, you can run:

```sql
EXPLAIN
SELECT o.tenant_id, o.order_id, l.line_id
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id;
```

`EXPLAIN` shows the estimated plan—such as hash join, merge join, or nested loop—depending on statistics and data size. On a tiny temporary dataset, PostgreSQL may reasonably pick a sequential scan; do not infer from a small example that the query cannot be optimized at scale.

`EXPLAIN ANALYZE` actually executes the query to gather runtime metrics; use it only when safe for the statement type and environment.

## 16. Differences Across SQL Database Systems

| Feature | PostgreSQL | Notes when porting |
| --- | --- | --- |
| `JOIN ... ON a.x=b.x AND a.y=b.y` | Supported | Universal SQL foundational semantics |
| Inequalities in `ON` | Supports `<`, `<=`, `>`, `>=`, and boolean expressions | Standard; optimizer and indexing differ |
| `USING (col1,col2)` | Supported, merges matching column names in output | SQL Server lacks standard `JOIN ... USING`; use `ON` |
| `IS NOT DISTINCT FROM` | Supports NULL-safe comparison | MySQL uses `<=>`; `IS [NOT] DISTINCT FROM` support depends on engine/version |
| Range types and `&&` | Has `daterange`, `tsrange`, `tstzrange` | Not portable SQL syntax |
| `JOIN LATERAL` | Supports correlated subqueries in `FROM` | SQL Server uses `CROSS APPLY`/`OUTER APPLY`; others vary in syntax and limits |
| `LIMIT 1` in subqueries | Supported | SQL Server uses `TOP (1)`; some systems use `FETCH FIRST 1 ROW ONLY` |
| Multi-column indexes | Supported | Index types, column order, statistics, and optimization vary by DBMS |

Particularly for date and time types:

- `DATE` fits when business resolution is **day-level**.
- `TIMESTAMP` and `TIMESTAMPTZ` need clear rules on instants, time zones, and interval bounds.
- When prices update mid-day, storing only `DATE` cannot distinguish two versions on the same day.
- `<`/`<=` comparisons on time intervals should consistently agree on whether endpoints are inclusive.

## 17. Common Mistakes in Multi-Column and Non-Equi Joins

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| T1 order matched with T2 line item | Joined only on `order_id`, omitting `tenant_id` | Join on the full composite key scoped to the data |
| Result explodes when adding `OR` | `OR` allows unrelated pairs; missing parentheses | Parenthesize conditions and verify each `OR` branch |
| One date matches two price versions | Used `BETWEEN` or `<= valid_to` on touching intervals | Adopt `[from,to)` convention with `>=` and `<` |
| Line item repeats after joining price table | Overlapping price intervals or incomplete join key | Audit price data, tenant/sku keys, and validity windows |
| `LEFT JOIN` drops orders lacking qualifying lines | Right-table predicate placed in `WHERE` | Put matching predicates in `ON` to preserve all orders |
| `COUNT(*)` returns 1 for order with no lines | `LEFT JOIN` emits one preserved left row | Count a non-`NULL` key column from the right table |
| `NULL` fails to match `NULL` on optional key | `=` returns UNKNOWN with `NULL` | Decide whether `IS NOT DISTINCT FROM` is actually wanted |
| Open-ended `valid_to IS NULL` prices fail to match | `date < NULL` evaluates to UNKNOWN | Write the "no end date" rule explicitly |
| Total amount doubles | One source row matched multiple right records | Verify uniqueness and resolve overlaps before summing |
| Wanted latest record but JOIN returns all history | Inequality matched every historical record | Use `LATERAL`/window/aggregation with explicit selection rule |
| `NOT IN` drops unexpected rows when `NULL` present | Three-valued logic with `NULL` | Prefer `NOT EXISTS` for "no matching record exists" |
| Non-equi query runs too slowly | Huge candidate pairs, missing equality keys or indexes | Narrow candidates, check cardinality and `EXPLAIN` |

## 18. Self-Practice Exercises

Use the temporary tables `join_orders_lab`, `join_lines_lab`, and `join_prices_lab` from Section 2 in PostgreSQL. For each exercise, predict the **output row count** and check for tenant mismatches or line-item duplication.

### Exercise 1. Joining on a Composite Key

Return `tenant_id`, `order_id`, `customer_name`, `line_id`, and `sku` for line items matching a parent order on **both `tenant_id` and `order_id`**. Sort by `tenant_id`, `order_id`, `line_id`.

Question: why does `T1–101` have two rows while `T2–101` has only one row?

### Exercise 2. Observing a JOIN Missing Tenant

Try joining only on `order_id`. Use two aliased columns `order_tenant` and `line_tenant` to spot rows with differing tenants. Write a `WHERE` condition to isolate tenant-mismatched rows.

### Exercise 3. Keeping Orders Without Line Items

Write a `LEFT JOIN` returning all orders and their matched line count `COUNT(l.line_id)`. Which order has a count of 0?

### Exercise 4. Comparing Conditions in ON vs. WHERE

Filter line items with `quantity >= 2`. Write two `LEFT JOIN` queries:

1. Put `l.quantity >= 2` in `ON`.
2. Put `l.quantity >= 2` in `WHERE`.

Explain why the result row counts differ.

### Exercise 5. Price List at Order Date

Join orders to line items on the key pair, then join the price table by tenant, sku, and `[valid_from, valid_to)`. Return `tenant_id`, `order_id`, `sku`, `quantity`, `unit_price`, `line_amount`.

What should the price of `T1–102 / P01` be? Why is the old price not used?

### Exercise 6. Computing Totals per Order

From the price-joined result, compute `SUM(quantity * unit_price)` for each order that has line items. Make sure not to merge order T1–101 with T2–101.

### Exercise 7. Finding Orphan Line Items

Use `NOT EXISTS` with **both key conditions** to list `line_id` of line items belonging to no order. How many such rows exist?

### Exercise 8. Detecting Overlapping Price Intervals

Self-join `join_prices_lab` to find two rows with the same tenant, same sku, and overlapping `[valid_from, valid_to)` intervals. Do not compare a price row with itself; return each pair once. Does the query return anything on the sample dataset?

### Exercise 9. Classifying into Score Bands

Use three bands `[0,50)`, `[50,100)`, `[100,1000000)` and scores 49, 50, 100. Use a non-equi join to assign each score to its band. Explain why `BETWEEN` on those boundaries would cause overlap.

### Exercise 10. Finding the Highest Threshold

Given thresholds `20, 50, 80` and students with scores `30, 60, 90`, return **one highest threshold** per student rather than all reached thresholds. You may use `MAX` over matched rows.

### Exercise 11. NULL in an Optional Key Column

Given two sets of codes `[NULL, 'X']` and `[NULL, 'X']`, compare joining via `a.code = b.code` vs. `a.code IS NOT DISTINCT FROM b.code`. In what situation should two `NULL` codes not be treated as a match?

### Exercise 12. As-of Join

A config table has effective dates `2026-01-01`, `2026-04-15`, and `2026-05-01`. For events on `2026-04-10`, `2026-04-15`, and `2026-05-03`, fetch **the latest version effective on or before the event date**. Use PostgreSQL's `LEFT JOIN LATERAL` and `ORDER BY ... DESC LIMIT 1`.

## 19. Suggested Solutions

### Exercise 1

```sql
SELECT o.tenant_id, o.order_id, o.customer_name,
       l.line_id, l.sku
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
ORDER BY o.tenant_id, o.order_id, l.line_id;
```

There are **6** matching rows. Order `T1–101` has two line items (1, 2); `T2–101` has only line 4.

### Exercise 2

```sql
SELECT o.tenant_id AS order_tenant,
       l.tenant_id AS line_tenant,
       o.order_id,
       l.line_id
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.order_id = l.order_id
WHERE o.tenant_id <> l.tenant_id
ORDER BY o.order_id, o.tenant_id, l.line_id;
```

The query catches three tenant-mismatched pairs: T1–101 with line 4, and T2–101 with line 1 and line 2.

### Exercise 3

```sql
SELECT o.tenant_id, o.order_id,
       COUNT(l.line_id) AS line_count
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
GROUP BY o.tenant_id, o.order_id
ORDER BY o.tenant_id, o.order_id;
```

Order **T3–105** has `line_count = 0`. Do not use `COUNT(*)` to count right-side rows in this case.

### Exercise 4

Condition in `ON`:

```sql
SELECT o.tenant_id, o.order_id, l.line_id
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
 AND l.quantity >= 2;
```

Condition in `WHERE`:

```sql
SELECT o.tenant_id, o.order_id, l.line_id
FROM join_orders_lab AS o
LEFT JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
WHERE l.quantity >= 2;
```

The first keeps **all 6 orders** (one row per order in this dataset after matching); the second leaves only **3 rows** with `line_id = 1, 3, 5`.

### Exercise 5

```sql
SELECT o.tenant_id, o.order_id,
       l.sku, l.quantity,
       p.unit_price,
       l.quantity * p.unit_price AS line_amount
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id  = l.order_id
LEFT JOIN join_prices_lab AS p
  ON p.tenant_id = l.tenant_id
 AND p.sku = l.sku
 AND o.ordered_on >= p.valid_from
 AND (o.ordered_on < p.valid_to OR p.valid_to IS NULL)
ORDER BY o.tenant_id, o.order_id, l.line_id;
```

`T1–102 / P01` on `2026-04-15` has price **12.00** because the previous version ended **exclusively** on that date.

### Exercise 6

```sql
SELECT o.tenant_id, o.order_id,
       SUM(l.quantity * p.unit_price) AS order_total
FROM join_orders_lab AS o
JOIN join_lines_lab AS l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
LEFT JOIN join_prices_lab AS p
  ON p.tenant_id = l.tenant_id
 AND p.sku = l.sku
 AND o.ordered_on >= p.valid_from
 AND (o.ordered_on < p.valid_to OR p.valid_to IS NULL)
GROUP BY o.tenant_id, o.order_id
ORDER BY o.tenant_id, o.order_id;
```

Result on sample data:

| tenant_id | order_id | order_total |
| --- | ---: | ---: |
| T1 | 101 | 50.00 |
| T1 | 102 | 36.00 |
| T1 | 104 | 30.00 |
| T2 | 101 | 20.00 |
| T2 | 103 | 70.00 |

Note: this sums **all orders that have line items**, including `CANCELLED` and `PENDING`, to practice the join. If recognized revenue is required, filter business statuses separately. Also, `SUM` ignores `NULL`, so if lines lack prices, report a missing-data status rather than assuming the sum is complete.

### Exercise 7

```sql
SELECT l.line_id, l.tenant_id, l.order_id
FROM join_lines_lab AS l
WHERE NOT EXISTS (
    SELECT 1
    FROM join_orders_lab AS o
    WHERE o.tenant_id = l.tenant_id
      AND o.order_id = l.order_id
)
ORDER BY l.line_id;
```

The result is **line 6 and line 7**.

### Exercise 8

```sql
SELECT a.price_id, b.price_id
FROM join_prices_lab AS a
JOIN join_prices_lab AS b
  ON a.tenant_id = b.tenant_id
 AND a.sku = b.sku
 AND a.price_id < b.price_id
 AND (a.valid_to IS NULL OR b.valid_from < a.valid_to)
 AND (b.valid_to IS NULL OR a.valid_from < b.valid_to)
ORDER BY a.price_id, b.price_id;
```

Zero pairs on the initial dataset.

### Exercise 9

```sql
WITH points(point_id, score) AS (
    VALUES (1, 49), (2, 50), (3, 100)
),
bands(band, low, high) AS (
    VALUES
        ('low', 0, 50),
        ('medium', 50, 100),
        ('high', 100, 1000000)
)
SELECT p.point_id, p.score, b.band
FROM points AS p
JOIN bands AS b
  ON p.score >= b.low
 AND p.score < b.high
ORDER BY p.point_id;
```

The scores fall into `low`, `medium`, and `high`, respectively. `BETWEEN low AND high` includes the upper endpoint, so scores 50 and 100 would match two adjacent bands.

### Exercise 10

```sql
WITH students(student_id, score) AS (
    VALUES (1, 30), (2, 60), (3, 90)
),
thresholds(minimum_score) AS (
    VALUES (20), (50), (80)
)
SELECT s.student_id,
       MAX(t.minimum_score) AS highest_threshold
FROM students AS s
LEFT JOIN thresholds AS t
  ON s.score >= t.minimum_score
GROUP BY s.student_id
ORDER BY s.student_id;
```

The highest thresholds are `20, 50, 80`, respectively.

### Exercise 11

`a.code = b.code` matches only `'X'` because `NULL = NULL` is UNKNOWN. `a.code IS NOT DISTINCT FROM b.code` also matches the `NULL/NULL` pair. Do not match two `NULL`s when they represent **unknown** codes, because "both unknown" does not prove they belong to the same entity.

### Exercise 12

```sql
WITH events(event_id, occurred_on) AS (
    VALUES
        (1, DATE '2026-04-10'),
        (2, DATE '2026-04-15'),
        (3, DATE '2026-05-03')
),
config_versions(version_id, effective_from, rate) AS (
    VALUES
        (1, DATE '2026-01-01', 0.05::NUMERIC),
        (2, DATE '2026-04-15', 0.08::NUMERIC),
        (3, DATE '2026-05-01', 0.10::NUMERIC)
)
SELECT e.event_id, e.occurred_on,
       c.version_id, c.rate
FROM events AS e
LEFT JOIN LATERAL (
    SELECT v.version_id, v.rate
    FROM config_versions AS v
    WHERE v.effective_from <= e.occurred_on
    ORDER BY v.effective_from DESC, v.version_id DESC
    LIMIT 1
) AS c ON TRUE
ORDER BY e.event_id;
```

The selected versions are `1, 2, 3` for the three events, respectively.

## 20. How to Think Before Writing a Complex JOIN

Instead of starting with syntax, clarify the **data contract and expected row counts**:

1. **How is each row identified?** One `id` column, a `(tenant_id, id)` pair, or even more columns?
2. **Does the relationship require all key columns to match together?** If so, express it with `AND` conditions in `ON`.
3. **Are there value or time conditions?** Such as exceeding a threshold, falling in a range, interval overlap, or point-in-time validity.
4. **Do intervals include start/end boundaries?** Choose `BETWEEN` or `>=`/`<` per the exact rule; avoid boundary ambiguity.
5. **What does `NULL` mean?** Unknown, not applicable, or unbounded end? Handle `NULL` strictly per the data contract, never treating it as a match automatically.
6. **If no record matches, should the source row be kept?** Choose `INNER JOIN` vs. `LEFT JOIN` before placing predicates in `ON` or `WHERE`.
7. **At most how many target rows should one source row match?** If expecting one price row yet the query returns two, find the cause before aggregating.
8. **Do you need to pick a single best match?** For multi-version relationships, specify priority and tie-breaking criteria.
9. **Do you need to check for missing relationships?** `NOT EXISTS` or `LEFT JOIN ... IS NULL` on a non-`NULL` key may fit.
10. **Once semantics are right, how is performance?** Use indexes and `EXPLAIN` suited to the DBMS, data size, and distribution.

The most important takeaway: **multi-column `JOIN`s preserve relationship identity; non-equi joins express value or temporal rules; and the `JOIN` type plus `ON`/`WHERE` placement decides which rows survive.** Only when all three are right is the joined output trustworthy for downstream filtering, aggregation, and reporting.
