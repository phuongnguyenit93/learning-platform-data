# Combining Data and Aggregating Conceptually

## 1. A Business Question May Require Multiple Tables

A Java order-management application typically stores **customers**, **orders**, and **order lines** in separate tables. Splitting tables models relationships and avoids duplicating information: a customer's name does not need to be copied onto every line item, and a single order can contain many products.

When rendering a "Customers and Paid Order Revenue" page, the application must answer three questions at once:

1. **Which customers** belong to the currently logged-in organization?
2. **Which orders** belong to each customer and meet the paid condition?
3. **How many orders and what total amount** apply to each customer?

This is the problem of **combining data (JOIN)** and **aggregating data (aggregation)**. In SQL, JOIN constructs a row set representing relationships between sources; functions like `COUNT`, `SUM`, and `AVG` combine multiple rows into group-level information.

Without care, the application can:

- Omit customers with no orders by picking the wrong JOIN type.
- Count the same order multiple times after joining order lines.
- Return wrong total amounts even though every individual SQL query executes without errors.
- Filter out other tenants' data in Java after already loading it into memory.
- Paginate over **JOIN result rows** instead of over **customers or orders**.
- Fire a subquery for each parent row and cause N+1 queries.

This lesson belongs to the **Querying and Pagination** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is to understand the semantics of joining and aggregating before optimizing, while seeing how they relate to schema design, persistence boundaries in Java, data security, consistency, and performance.

> **Foundational question before every query:** "What **single entity** does one row in the final result represent — one customer, one order, one line item, or one summary group?" Without knowing the **granularity**, queries easily miscount or over-sum.

## 2. Set-Based Thinking Instead of Iterating Element-by-Element in Java

In object-oriented code, newcomers often think like this:

```text
Fetch list of customers
  -> for each customer: find paid orders
      -> for each order: find order lines
          -> sum amounts, count orders
```

This approach is easy to follow at small scale, but it can generate **N+1 queries**: one SELECT for customers, plus one SELECT per customer, and then one per order. Relational databases excel at **set-based** operations:

```text
Source A (customers) --JOIN by key--> Source B (orders)
                                           |
                                      WHERE / ON
                                           |
                                       GROUP BY
                                           |
                                     COUNT / SUM
                                           |
                                  ORDER BY / LIMIT
                                           |
                                       Java DTO
```

SQL expresses **the conditions and desired result**, while the query optimizer decides execution details such as indexes, hash joins, or nested loops. The Java application remains critical for authenticating tenants, defining use cases, managing transactions, mapping DTOs, handling errors, and deciding whether aggregated data is fresh enough.

**A single SQL statement is not automatically the fastest.** A JOIN producing millions of rows or an aggregation scanning an entire table can still be expensive. However, you should start with **the right result model and set-based query**, then measure and tune rather than pulling everything into the JVM.

## 3. Sample Dataset to Practice on PostgreSQL

We use three tables belonging to a single or multiple tenants:

- `demo_customers`: each row is a customer.
- `demo_orders`: each row is an order belonging to a customer.
- `demo_order_lines`: each row is a product line belonging to an order.

Each table has `tenant_id`. Composite keys express relationships within tenant boundaries, preventing a line item of one tenant from referencing an order of another tenant.

```sql
-- Run only in a learning/disposable database.
CREATE TABLE demo_customers (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE demo_orders (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total NUMERIC(18, 2) NOT NULL CHECK (total >= 0),
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES demo_customers(tenant_id, id)
);

CREATE TABLE demo_order_lines (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES demo_orders(tenant_id, id)
);
```

### Creating Fixtures with Easy-to-Verify Results

```sql
INSERT INTO demo_customers(tenant_id, id, display_name)
VALUES
    (1, 101, 'An'),
    (1, 102, 'Binh'),
    (1, 103, 'Chi'),
    (2, 201, 'Dung');

INSERT INTO demo_orders(
    tenant_id, id, customer_id, status, total, created_at
)
VALUES
    (1, 1001, 101, 'PAID', 120.00, '2026-01-10T09:00:00Z'),
    (1, 1002, 101, 'NEW',   50.00, '2026-01-11T09:00:00Z'),
    (1, 1003, 102, 'PAID',  90.00, '2026-01-12T09:00:00Z'),
    (2, 2001, 201, 'PAID',  99.00, '2026-01-13T09:00:00Z');

INSERT INTO demo_order_lines(
    tenant_id, id, order_id, sku, quantity, unit_price
)
VALUES
    (1, 1101, 1001, 'BOOK',    2, 50.00),
    (1, 1102, 1001, 'PEN',     1, 20.00),
    (1, 1201, 1002, 'BAG',     1, 50.00),
    (1, 1301, 1003, 'MUG',     3, 30.00),
    (2, 2101, 2001, 'BOOK',    1, 99.00);
```

These amounts are **hypothetical figures for practicing queries**. Taxes, coupons, shipping, refunds, and exchange rates are not modeled. In real business logic, define what `total` means before using it in reports.

To trace results, keep **tenant 1**'s dataset in mind:

| Customer | Order | Status | Order total | Line count |
| --- | --- | --- | ---: | ---: |
| An (101) | 1001 | PAID | 120 | 2 |
| An (101) | 1002 | NEW | 50 | 1 |
| Binh (102) | 1003 | PAID | 90 | 1 |
| Chi (103) | *None* | — | — | 0 |

Customer `Dung` and order `2001` belong to **tenant 2**, so they do not appear in tenant 1's report.

## 4. Understanding the "Granularity" of Each Result

Before joining or grouping, define what a row means:

| Dataset | One row represents | Example identifying key |
| --- | --- | --- |
| `demo_customers` | One customer within a tenant | `(tenant_id, id)` |
| `demo_orders` | One order within a tenant | `(tenant_id, id)` |
| `demo_order_lines` | One product line within a tenant | `(tenant_id, id)` |
| Customers JOIN orders | One matching customer–order pair | May have multiple rows per customer |
| Orders JOIN order lines | One matching order–line pair | May have multiple rows per order |
| GROUP BY customer report | One customer group | `(tenant_id, customer_id)` |

Between customers and orders is a **one-to-many** relationship: one customer can have many orders. Between orders and line items is also **one-to-many**. When joining, the database normally produces one row for **each matching pair**, rather than automatically limiting to "one row per customer."

This is not necessarily erroneous duplicate data. For An, two rows from joining customers and orders are accurate because the customer actually has two orders. Problems arise only when a report **requires exactly one row per customer** and we forget to aggregate or eliminate fan-out.

## 5. INNER JOIN: Taking Only Matching Related Pairs

`INNER JOIN` takes pairs of rows from two sources that satisfy the `ON` condition:

```sql
SELECT c.id AS customer_id,
       c.display_name,
       o.id AS order_id,
       o.status,
       o.total
FROM demo_customers AS c
INNER JOIN demo_orders AS o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
WHERE c.tenant_id = 1
ORDER BY c.id, o.id;
```

Expected result:

| customer_id | display_name | order_id | status | total |
| ---: | --- | ---: | --- | ---: |
| 101 | An | 1001 | PAID | 120 |
| 101 | An | 1002 | NEW | 50 |
| 102 | Binh | 1003 | PAID | 90 |

**Chi does not appear** because she has no matching orders. `INNER JOIN` can be shortened to `JOIN` in SQL; the meaning here is identical.

### The `ON` Condition Must Contain the Full Relationship

`o.customer_id = c.id` is insufficient if customer IDs are only unique **within a tenant**. The full condition needs `o.tenant_id = c.tenant_id` as well. If the tenant condition is omitted and two organizations both have a customer with `id = 101`, the JOIN can cross-match data and leak information.

Never use `ON 1=1` or omit the join condition hoping a `WHERE` filter in Java will fix it later: that risks a **Cartesian product**—where intermediate rows can approach the product of the two sources' row counts.

### JOIN Does Not Mean "Merging Objects"

SQL returns rows. An ORM or JDBC code can map those rows into flat objects, or assemble them into a customer object containing a list of orders. That is a mapping-layer decision, **not something SQL infers automatically**. Clarify whether the API wants multiple flat rows or parent–child objects.

## 6. LEFT JOIN: Keeping Customers Without Orders

If the screen must display **every customer** along with order counts, `INNER JOIN` will drop Chi. Use `LEFT JOIN`:

```sql
SELECT c.id AS customer_id,
       c.display_name,
       o.id AS order_id,
       o.status
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
WHERE c.tenant_id = 1
ORDER BY c.id, o.id;
```

Result:

| customer_id | display_name | order_id | status |
| ---: | --- | ---: | --- |
| 101 | An | 1001 | PAID |
| 101 | An | 1002 | NEW |
| 102 | Binh | 1003 | PAID |
| 103 | Chi | NULL | NULL |

For Chi, the columns from the right source (`o`) are `NULL` due to **no matching row**. This differs from "having an order whose status is null"; in the sample schema, `status` is non-null, making it easier to distinguish.

**LEFT JOIN means:** keep every row from the left source **at least once**, attaching matching rows from the right if found; if no right row matches, pad those columns with `NULL`.

### Are JOIN NULLs and Stored NULLs the Same Concept?

No. A stored `NULL` can represent an unknown or absent value in the data model. In a `LEFT JOIN`, `NULL` in right-side columns also signifies **no matching relationship was found**. Answer "is there a right-side row?" using a **non-null key** on the right side, such as `o.id`, rather than assuming every `NULL` value carries the same meaning.

## 7. Classic Trap: Filtering in WHERE Drops LEFT JOIN Rows

Suppose we want **all customers** alongside their **paid orders**.

Common mistake:

```sql
SELECT c.id, c.display_name, o.id AS order_id
FROM demo_customers c
LEFT JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
WHERE c.tenant_id = 1
  AND o.status = 'PAID';
```

The `o.status = 'PAID'` condition in `WHERE` eliminates the "Chi + NULL" row because comparing against `NULL` does not evaluate to TRUE. With the sample data, only An and Binh remain. The business meaning accidentally shifted to "customers who have a PAID order," no longer "all customers."

Place conditions restricting **which right-side rows qualify to match** inside `ON`:

```sql
SELECT c.id, c.display_name, o.id AS paid_order_id
FROM demo_customers c
LEFT JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
   AND o.status = 'PAID'
WHERE c.tenant_id = 1
ORDER BY c.id;
```

Then:

| Customer | paid_order_id |
| --- | ---: |
| An | 1001 |
| Binh | 1003 |
| Chi | NULL |

Not **every** condition of a `LEFT JOIN` belongs in `ON`: predicates filtering the **left source** like `c.tenant_id = 1` belong properly in `WHERE`. The distinction lies in whether a condition **on the right source** is allowed to eliminate unmatched left rows.

## 8. Which JOIN Type Should You Choose?

| Need | Typically suitable choice | Reason |
| --- | --- | --- |
| Only orders with valid customers | `INNER JOIN` | Only matching pairs matter |
| List all customers even without purchases | `LEFT JOIN` | Preserves rows from the left source |
| List all orders even without line items | `LEFT JOIN` from orders to lines | Allows line counts of 0 |
| Find customers with **at least one** PAID order | `EXISTS` or appropriate JOIN | Only checks relationship presence, avoids multiplying rows |
| Find customers with **no** PAID orders | `NOT EXISTS` or appropriate anti-join | Expresses absence condition |
| Combine values without key relationships | `CROSS JOIN` when intentional | Generates all pairs; row count can grow rapidly |

Example `EXISTS` to find customers who have made a purchase:

```sql
SELECT c.id, c.display_name
FROM demo_customers c
WHERE c.tenant_id = 1
  AND EXISTS (
      SELECT 1
      FROM demo_orders o
      WHERE o.tenant_id = c.tenant_id
        AND o.customer_id = c.id
        AND o.status = 'PAID'
  )
ORDER BY c.id;
```

`EXISTS` does not need to emit one row per order. Conversely, using `JOIN` followed by `DISTINCT c.id` can also produce a distinct list of customers, though semantically it **forms pairs first and deduplicates afterward**. The optimizer may pick a good plan in both cases; prefer the expression that clearly states the business question and inspect the query plan.

Example customers without paid orders:

```sql
SELECT c.id, c.display_name
FROM demo_customers c
WHERE c.tenant_id = 1
  AND NOT EXISTS (
      SELECT 1
      FROM demo_orders o
      WHERE o.tenant_id = c.tenant_id
        AND o.customer_id = c.id
        AND o.status = 'PAID'
  )
ORDER BY c.id;
-- Expected: Chi; a customer with only NEW orders also matches.
```

Avoid casually rewriting `NOT EXISTS` as `NOT IN` when the child column can be `NULL` without understanding SQL three-valued logic. In many relational "no matching record exists" problems, `NOT EXISTS` is easier to get right.

## 9. Aggregation: From Many Rows to One Summary

Common aggregate functions:

| Function | Meaning | Note |
| --- | --- | --- |
| `COUNT(*)` | Number of rows in the group | Counts rows even if other columns contain NULL |
| `COUNT(column)` | Number of rows where `column` is non-null | Differs from `COUNT(*)` with nullable columns or LEFT JOIN |
| `COUNT(DISTINCT column)` | Number of distinct non-null values in the column | May incur extra deduplication cost |
| `SUM(column)` | Sum of non-null values | Returns NULL if no matching rows exist |
| `AVG(column)` | Average of non-null values | Must not be equated with average of averages when weights differ |
| `MIN(column)` / `MAX(column)` | Smallest/largest non-null value | Requires understanding data types and collation |

On the orders table **before joining order lines**:

```sql
SELECT status,
       COUNT(*) AS order_count,
       SUM(total) AS total_amount,
       AVG(total) AS average_amount
FROM demo_orders
WHERE tenant_id = 1
GROUP BY status
ORDER BY status;
```

Expected result:

| status | order_count | total_amount | average_amount |
| --- | ---: | ---: | ---: |
| NEW | 1 | 50 | 50 |
| PAID | 2 | 210 | 105 |

**GROUP BY status** changes granularity from **one row = one order** to **one row = one status within the filtered set**. The alias `total_amount` sums across orders in each group; if only paid revenue is wanted, constrain status and clarify refund rules as well.

### SQL Aggregating the Entire Set Without GROUP BY

```sql
SELECT COUNT(*) AS paid_orders,
       COALESCE(SUM(total), 0) AS paid_amount
FROM demo_orders
WHERE tenant_id = 1 AND status = 'PAID';
-- Expected: 2 orders; total 210.
```

When `GROUP BY` is absent and only aggregates are used, the query aggregates the entire selected set into **one logical group**; standard aggregates return one row even if zero orders match.

## 10. COUNT(*) and COUNT(o.id) Differ After LEFT JOIN

Consider querying from customers to orders:

```sql
SELECT c.id AS customer_id,
       c.display_name,
       COUNT(*) AS joined_rows,
       COUNT(o.id) AS actual_orders
FROM demo_customers c
LEFT JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
WHERE c.tenant_id = 1
GROUP BY c.tenant_id, c.id, c.display_name
ORDER BY c.id;
```

Result:

| Customer | joined_rows | actual_orders |
| --- | ---: | ---: |
| An | 2 | 2 |
| Binh | 1 | 1 |
| Chi | 1 | 0 |

Why does Chi have `joined_rows = 1`? `LEFT JOIN` still produces **one row** for Chi with `o.id = NULL`, so `COUNT(*)` counts 1. Meanwhile, `COUNT(o.id)` skips NULL and returns 0.

**Practical rule:** When counting **existing child rows** after a `LEFT JOIN`, typically use `COUNT(child.primary_key)`. Do not use `COUNT(*)` if the question is "how many orders does this customer have?"

## 11. GROUP BY Customer: Counting Orders and Summing Amounts Correctly

Goal: each customer in tenant 1 has **one row**, showing the count and total amount of paid orders:

```sql
SELECT c.id AS customer_id,
       c.display_name,
       COUNT(o.id) AS paid_order_count,
       COALESCE(SUM(o.total), 0) AS paid_total
FROM demo_customers c
LEFT JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
   AND o.status = 'PAID'
WHERE c.tenant_id = 1
GROUP BY c.tenant_id, c.id, c.display_name
ORDER BY paid_total DESC, c.id ASC;
```

Result:

| customer_id | display_name | paid_order_count | paid_total |
| ---: | --- | ---: | ---: |
| 101 | An | 1 | 120 |
| 102 | Binh | 1 | 90 |
| 103 | Chi | 0 | 0 |

Step-by-step reasoning:

1. `FROM demo_customers c` retrieves the customer set.
2. `LEFT JOIN ... o.status = 'PAID'` joins **only PAID orders**, while keeping customers without PAID orders.
3. `WHERE c.tenant_id = 1` restricts to the authorized organization.
4. `GROUP BY ... c.id ...` groups all matched rows per customer.
5. `COUNT(o.id)` counts paid orders accurately.
6. `SUM(o.total)` sums amounts per order; `COALESCE(..., 0)` converts the null sum for customers without orders to 0.
7. `ORDER BY paid_total DESC, c.id ASC` sorts with a secondary key for stability.

In a real model, the name `paid_total` is accurate only if `total` is truly the business amount to sum, paid orders are not refunded outside the model, and all orders share the same currency. If orders have different currencies, **never add multiple currencies directly** without conversion rules or policy.

## 12. WHERE and HAVING: Filtering Rows vs. Filtering Groups

`WHERE` filters **input rows before grouping**, whereas `HAVING` filters **groups after aggregates have been computed**.

For example, finding customers with at least two orders in tenant 1, regardless of status:

```sql
SELECT c.id,
       c.display_name,
       COUNT(o.id) AS order_count
FROM demo_customers c
LEFT JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
WHERE c.tenant_id = 1
GROUP BY c.tenant_id, c.id, c.display_name
HAVING COUNT(o.id) >= 2
ORDER BY c.id;
-- Expected: only An (2 orders).
```

If you want customers with **at least two PAID orders**, add `o.status = 'PAID'` to `ON` before aggregating; with the current fixture, no customer qualifies.

A mental diagram:

```text
WHERE  -> question about each row: "Does this order belong to tenant 1 and PAID?"
GROUP  -> cluster rows by key: "Which customer do these orders belong to?"
HAVING -> question about a group: "Does this customer have >= 2 orders?"
```

Do not put `COUNT(o.id) >= 2` inside `WHERE` at the same query level, because it is an aggregate condition on groups. An exception is when you already aggregated inside a subquery/CTE; the outer SQL layer can then use `WHERE` on the result column produced by the inner query.

## 13. A One-to-Many JOIN Can Corrupt Sums

This is a critical bug to recognize when combining **JOIN and SUM**.

Suppose you want the total order amount for An. If you JOIN customer → order → order lines and sum `o.total`:

```sql
-- WRONG in business meaning if each order should be summed exactly once.
SELECT c.id AS customer_id,
       COUNT(o.id) AS naive_order_count,
       SUM(o.total) AS naive_orders_total
FROM demo_customers c
JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
JOIN demo_order_lines l
    ON l.tenant_id = o.tenant_id
   AND l.order_id = o.id
WHERE c.tenant_id = 1 AND c.id = 101
GROUP BY c.id;
```

Because An has:

- Order 1001 with total **120**, containing **2 order lines** ⇒ JOIN produces two rows both carrying `o.total = 120`.
- Order 1002 with total **50**, containing **1 order line** ⇒ JOIN produces one row carrying `o.total = 50`.

Wrong result: `naive_order_count = 3` and `naive_orders_total = 120 + 120 + 50 = 290`.

Whereas the true values are **2 orders** and an order total of **170**.

Granularity diagram:

```text
Before joining order lines:
  O1001(total=120)    O1002(total=50)

After joining order lines:
  O1001 + L1101 -> total=120
  O1001 + L1102 -> total=120
  O1002 + L1201 -> total=50

SUM(o.total) after JOIN = 290  <-- double-counted!
```

This is **row multiplication / fan-out**. SQL did not miscalculate; the query asked to sum over a result set containing multiple rows per order.

### COUNT(DISTINCT) Only Solves Part of It

`COUNT(DISTINCT o.id)` can return the right count of 2 **distinct orders** in this case, but `SUM(DISTINCT o.total)` is **not** a valid general total-amount formula. If two valid orders both happen to have a total of 50, `SUM(DISTINCT o.total)` adds 50 only once.

**Do not fix row-multiplication bugs with `DISTINCT` on monetary amounts.** Aggregate at the proper granularity or avoid row-multiplying JOINs when child data is unneeded.

## 14. How to Fix It: Compute Each Metric at the Right Granularity

### Approach A: Do Not Join Order Lines If Only Order Totals Are Needed

To get stored order totals from `demo_orders` per customer, the query in section 11 suffices. **Do not join extra child tables unrelated to the calculation.**

### Approach B: Pre-Aggregate Order Lines to One Row per Order First

When you need both the stored order total and the **sum of line items** to reconcile:

```sql
WITH line_summary AS (
    SELECT l.tenant_id,
           l.order_id,
           COUNT(*) AS line_count,
           SUM(l.quantity::numeric * l.unit_price) AS lines_subtotal
    FROM demo_order_lines l
    GROUP BY l.tenant_id, l.order_id
)
SELECT o.tenant_id,
       o.id AS order_id,
       o.status,
       o.total AS stored_order_total,
       COALESCE(s.line_count, 0) AS line_count,
       COALESCE(s.lines_subtotal, 0) AS lines_subtotal
FROM demo_orders o
LEFT JOIN line_summary s
    ON s.tenant_id = o.tenant_id
   AND s.order_id = o.id
WHERE o.tenant_id = 1
ORDER BY o.id;
```

`line_summary` has exactly **one row per (tenant_id, order_id)**. Joining it to `demo_orders` no longer multiplies an order by its line count.

Sample output:

| order_id | stored_order_total | line_count | lines_subtotal |
| ---: | ---: | ---: | ---: |
| 1001 | 120 | 2 | 120 |
| 1002 | 50 | 1 | 50 |
| 1003 | 90 | 1 | 90 |

### Approach C: Aggregate at Two Levels When a Report Needs Multiple Levels

Suppose a report requires each customer's order count, total order amount, and total line count:

```sql
WITH per_order AS (
    SELECT o.tenant_id,
           o.id AS order_id,
           o.customer_id,
           o.total,
           COUNT(l.id) AS line_count
    FROM demo_orders o
    LEFT JOIN demo_order_lines l
        ON l.tenant_id = o.tenant_id
       AND l.order_id = o.id
    WHERE o.tenant_id = 1
    GROUP BY o.tenant_id, o.id, o.customer_id, o.total
)
SELECT c.id AS customer_id,
       c.display_name,
       COUNT(p.order_id) AS order_count,
       COALESCE(SUM(p.total), 0) AS total_amount,
       COALESCE(SUM(p.line_count), 0) AS total_lines
FROM demo_customers c
LEFT JOIN per_order p
    ON p.tenant_id = c.tenant_id
   AND p.customer_id = c.id
WHERE c.tenant_id = 1
GROUP BY c.tenant_id, c.id, c.display_name
ORDER BY c.id;
```

In `per_order`, the data is **collapsed to one row per order**. The outer query then aggregates to **one row per customer**. This avoids summing `total` multiple times while keeping customer Chi who has no orders.

**Performance note:** The CTE above is a readable SQL pattern; PostgreSQL may optimize/inline it differently depending on version and contents. On large tables, check `EXPLAIN` to decide whether to filter the order set earlier, add indexes, or paginate first.

## 15. Line-Item Sums Do Not Automatically Equal Paid Amounts

`SUM(l.quantity * l.unit_price)` equals `o.total` in our sample data. Yet that is merely a **fixture simplification**:

```text
Line items value (subtotal) = Σ(quantity × unit_price)
Total payable may equal =
    subtotal
  - discount
  + shipping
  + tax
  - refund / credit adjustments per business definition
```

If the system also supports "partially paid" states, multiple currencies, or refunds, the two fields might never be expected to match. Never infer accounting rules from a JOIN query.

For money, use `NUMERIC/DECIMAL` at the required precision in SQL and `BigDecimal` in Java. Define rounding rules, currency, and conversion timing at **business boundaries**, rather than silently converting to `double` inside a DTO.

## 16. SQL Logical Processing Order Explains Many Bugs

A query can be pictured in **logical evaluation order**, not necessarily the physical order the engine must execute:

```text
FROM / JOIN
    -> ON (join condition)
    -> WHERE (filter rows)
    -> GROUP BY (form groups)
    -> HAVING (filter groups)
    -> SELECT (select/compute output expressions)
    -> DISTINCT (if requested)
    -> ORDER BY (sort results)
    -> LIMIT / OFFSET (cap result slice)
```

This order explains why:

- `WHERE` cannot directly filter `COUNT` results at the same aggregation level, because groups have not yet formed at that step.
- `HAVING` can check `COUNT(*) >= 2`, because groups have already been computed.
- `LEFT JOIN` can lose left-source rows when `WHERE` excludes rows whose right side is `NULL`.
- `ORDER BY` must establish order before `LIMIT`; otherwise, "top 20 customers" has no stable meaning.
- `LIMIT` after a JOIN can cap **multiplied rows** rather than parent objects.

This is a **logical semantics** model, not a claim that PostgreSQL always reads tables/groups in this exact CPU sequence. The query planner may push filters down, reorder joins, use indexes, and rewrite equivalents to save work while preserving SQL semantics.

## 17. Pagination Limits Which Granularity?

Like JOINs, pagination requires clarifying what a row represents.

### Paginating Aggregated Customers

If each result row is **one customer** with a count of PAID orders, you can paginate **after aggregating**:

```sql
SELECT c.id AS customer_id,
       c.display_name,
       COUNT(o.id) AS paid_order_count
FROM demo_customers c
LEFT JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
   AND o.status = 'PAID'
WHERE c.tenant_id = 1
GROUP BY c.tenant_id, c.id, c.display_name
ORDER BY paid_order_count DESC, c.id ASC
LIMIT 2 OFFSET 0;
```

Because `GROUP BY` creates **one row per customer**, `LIMIT 2` caps at two customers. The sample data has three customers, so the next page (offset 2) contains one customer.

However, to compute order totals across all customers, the database may still have to read and aggregate many rows before picking the top two groups. Limiting **returned** rows differs from limiting **work processed**.

### Paginating Orders Then Joining Order Lines: The LIMIT Trap

```sql
-- DANGEROUS if the goal is exactly 2 orders, each with all of its line items.
SELECT o.id, l.id AS line_id
FROM demo_orders o
LEFT JOIN demo_order_lines l
    ON l.tenant_id = o.tenant_id
   AND l.order_id = o.id
WHERE o.tenant_id = 1
ORDER BY o.created_at DESC, o.id DESC
LIMIT 2;
```

If an order has multiple lines, `LIMIT 2` applies to **two joined rows**, not necessarily two orders; it even risks slicing an order's lines in half. This is a structural bug that cannot be fixed by arbitrarily increasing `LIMIT`.

## 18. Paginate Parent First, Fetch Children Afterward

A common solution for a page of **2 orders with complete line items** is to select the order set first and then JOIN:

```sql
WITH page_orders AS (
    SELECT tenant_id, id, customer_id, status, total, created_at
    FROM demo_orders
    WHERE tenant_id = 1
    ORDER BY created_at DESC, id DESC
    LIMIT 2 OFFSET 0
)
SELECT p.id AS order_id,
       p.status,
       p.total,
       l.id AS line_id,
       l.sku,
       l.quantity,
       l.unit_price
FROM page_orders p
LEFT JOIN demo_order_lines l
    ON l.tenant_id = p.tenant_id
   AND l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.id ASC;
```

`page_orders` has already picked **two orders** in newest-first order. The outer JOIN may return more than two rows because each order has multiple lines, yet the **order boundary** is never truncated at the line level.

The Java application can group rows by `order_id` into DTOs:

```text
OrderDto
  id: 1003
  status: PAID
  lines: [MUG]

OrderDto
  id: 1002
  status: NEW
  lines: [BAG]
```

In this fixture, the two newest orders are 1003 then 1002. If a page included order 1001, the JOIN would return **two rows** for that order; the mapper must merge them into one `OrderDto` with two lines.

### Two Queries Instead of One JOIN Can Also Make Sense

1. Query a page of order IDs from `demo_orders`.
2. Query order lines with `WHERE tenant_id = ? AND order_id IN (...)`.
3. Group order lines by `order_id` in Java, assembling DTOs in **the first page's ID order**.

The SQL count stays at two rather than `1 + N`. If child relationships are large or multiple independent collections are needed, two queries can avoid **Cartesian-style row multiplication** caused by fetch-joining multiple collections.

Do not assume `IN (ids)` preserves the input ID order: to preserve page order, use an appropriate `ORDER BY` or re-sort after grouping.

## 19. GROUP BY and Aggregate Conditions Affect Pagination

The following two requirements are **not equivalent**:

1. **A page of customers**, each displaying their total paid orders.
2. **A page of 20 paid orders**, then displaying customer statistics within that page.

In (1), aggregation occurs over the entire matching order set, and then **customers** are capped. In (2), at most 20 orders are selected first, so per-customer sums represent **page totals**, not full historical totals.

Common mistake:

```sql
-- Aggregates only the 2 newest orders, NOT all orders.
WITH recent_orders AS (
    SELECT tenant_id, customer_id, total
    FROM demo_orders
    WHERE tenant_id = 1
    ORDER BY created_at DESC, id DESC
    LIMIT 2
)
SELECT customer_id, SUM(total) AS total_in_recent_page
FROM recent_orders
GROUP BY customer_id;
```

The name `total_in_recent_page` intentionally clarifies granularity and scope. If the UI labels it "Lifetime Spend," this query is misleading.

**Verification question:** Is the sum computed over **all qualifying orders** or **pre-paginated orders**? The order of filtering, aggregating, and paginating is part of the **metric definition**, not merely optimization.

## 20. Group Count and Row Count Are Two Different Numbers

Suppose an API returns a page of customer totals. You might need:

- `totalOrders`: number of paid orders.
- `totalCustomers`: number of customers with or without orders as required.
- `totalGroups`: number of groups produced by `GROUP BY`.

They differ. For tenant 1:

- There are **3 customers**.
- There are **3 orders** across all statuses, **2 PAID orders**.
- There are **2 customers with at least one PAID order**.
- There are **3 customer groups** if using `LEFT JOIN` to retain Chi.

If the report page has one row per customer, the total page count should be based on **the number of qualifying customer groups**, not the number of orders or joined rows.

Example counting **customers with PAID orders**:

```sql
SELECT COUNT(*) AS paid_customer_count
FROM demo_customers c
WHERE c.tenant_id = 1
  AND EXISTS (
      SELECT 1
      FROM demo_orders o
      WHERE o.tenant_id = c.tenant_id
        AND o.customer_id = c.id
        AND o.status = 'PAID'
  );
-- Expected: 2.
```

If the page displays customers without purchases too, the total number of groups is the tenant's customer count (3), not 2. The API's `COUNT` condition must match **the exact object set being paginated**.

## 21. Tenant Boundaries and SQL Injection Must Not Be Deferred to Java

In a multi-tenant system, a query is only valid if it preserves the read scope:

```sql
SELECT c.id, c.display_name, COUNT(o.id) AS order_count
FROM demo_customers c
LEFT JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
WHERE c.tenant_id = :authenticated_tenant_id
GROUP BY c.tenant_id, c.id, c.display_name
ORDER BY c.id;
```

`:authenticated_tenant_id` is an illustrative named parameter; in raw JDBC use `?`. **The tenant value** must come from an authenticated and authorized session/identity, never trusting a self-declared `tenantId` in the URL or request body.

Rules:

1. Use bind parameters for tenant, status, page limits, and filter values.
2. In JOINs between tenant-keyed tables, join on **both tenant and business/foreign keys**.
3. Never bring rows from another tenant into the JVM and filter afterward with `Stream.filter()`.
4. In two-step queries (parent then children), enforce tenant scoping on the second query as well.
5. Never concatenate client-supplied `ORDER BY` column names; use an API allowlist.
6. Never treat `COUNT` or `SUM` as "low risk" just because they return numbers: an unscoped count can leak another organization's activity volume.
7. If the system uses Row-Level Security (RLS), test actual role/session configurations and policies; RLS complements rather than removes application-level authorization design.

## 22. Java/JDBC: Returning Reports as DTOs Instead of Loading Full Entities

A repository can return the exact statistics the API needs, rather than returning all orders and summing in a Java loop.

Java 17 example with `DataSource` and `PreparedStatement`:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class CustomerReportRepository {
    private final DataSource dataSource;

    public record CustomerSpendRow(
            long customerId,
            String displayName,
            long paidOrderCount,
            BigDecimal paidTotal) {}

    public CustomerReportRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<CustomerSpendRow> findPaidSummary(
            long authenticatedTenantId, int maxCustomers)
            throws SQLException {
        if (authenticatedTenantId <= 0
                || maxCustomers < 1 || maxCustomers > 100) {
            throw new IllegalArgumentException("Invalid report scope");
        }

        String sql = """
            SELECT c.id AS customer_id,
                   c.display_name,
                   COUNT(o.id) AS paid_order_count,
                   COALESCE(SUM(o.total), 0) AS paid_total
            FROM demo_customers c
            LEFT JOIN demo_orders o
                ON o.tenant_id = c.tenant_id
               AND o.customer_id = c.id
               AND o.status = 'PAID'
            WHERE c.tenant_id = ?
            GROUP BY c.tenant_id, c.id, c.display_name
            ORDER BY paid_total DESC, c.id ASC
            LIMIT ?
            """;

        List<CustomerSpendRow> rows = new ArrayList<>();
        try (Connection conn = dataSource.getConnection();
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setLong(1, authenticatedTenantId);
            stmt.setInt(2, maxCustomers);

            try (ResultSet rs = stmt.executeQuery()) {
                while (rs.next()) {
                    rows.add(new CustomerSpendRow(
                        rs.getLong("customer_id"),
                        rs.getString("display_name"),
                        rs.getLong("paid_order_count"),
                        rs.getBigDecimal("paid_total")));
                }
            }
        }
        return List.copyOf(rows);
    }
}
```

What the code demonstrates:

- `DataSource` manages connections; `try-with-resources` closes connection/statement/result set even on error.
- `PreparedStatement` binds tenant and page limit values; Java never builds SQL predicates from untrusted strings.
- The database performs `JOIN + GROUP BY + SUM + ORDER BY + LIMIT`; Java simply maps each result row into a DTO.
- `BigDecimal` suits `NUMERIC` money values better than `double`.
- There is no per-customer query loop, avoiding one form of N+1.
- The result set contains at most 100 **customer groups**, regardless of how many orders exist in the database.

On large datasets, `LIMIT 100` **does not guarantee** the DB reads only 100 orders; aggregation may still need to examine all qualifying tenant orders before sorting groups. Inspect the plan, add indexes, or design materialized summary reports if the product requires it.

**Limitations:** This is a report-read example; it does not implement cursor pagination or multi-SELECT snapshot transactions. The API layer must resolve tenant from authentication, enforce timeouts, authorization, and freshness. Do not assume calling `Connection.setReadOnly(true)` automatically routes queries to a read replica.

## 23. JOIN and GROUP BY in JPA/Hibernate

JPA supports JPQL to join entity relationships and produce projections. Assuming mappings for `CustomerEntity.orders` and `OrderEntity.status/total`, we can write:

```java
public record CustomerSummary(
        Long customerId,
        String name,
        Long paidOrders,
        java.math.BigDecimal paidTotal) {}
```

Illustrative JPQL once entity mappings, package names, and constructor expressions are properly configured:

```java
List<CustomerSummary> results = entityManager.createQuery(
        """
        SELECT new com.example.api.CustomerSummary(
            c.id, c.displayName,
            COUNT(o.id), COALESCE(SUM(o.total), 0)
        )
        FROM CustomerEntity c
        LEFT JOIN c.orders o ON o.status = 'PAID'
        WHERE c.tenantId = :tenantId
        GROUP BY c.id, c.displayName
        ORDER BY COUNT(o.id) DESC, c.id ASC
        """,
        CustomerSummary.class)
    .setParameter("tenantId", authenticatedTenantId)
    .setMaxResults(100)
    .getResultList();
```

This example is an **educational fragment**, not a standalone Java class: `CustomerEntity`, `CustomerSummary`, `entityManager`, and the `com.example.api` package must exist in the project; the types of `c.id`/`COUNT`/`SUM` must match the DTO constructor. Support for `JOIN ... ON` in JPQL and how providers compile the query depend on mappings, Jakarta Persistence, and ORM version.

### Do Not Use `JOIN FETCH` When You Only Need COUNT/SUM

`JOIN FETCH` is meant for loading entity associations (per a fetch plan), not as a "turbo button" for aggregates. If a report only needs one DTO per customer, SQL/JPQL projections avoid loading the entire entity graph and avoid N+1 caused by serializers touching lazy relations.

Likewise, `EAGER` does not guarantee the ORM emits only one SELECT; an ill-suited fetch plan can load unnecessary relationships. It is better to define **the exact granularity and required fields** right in the query design.

## 24. Query Plans, Indexes, and Execution Cost

Logically correct JOINs and aggregates can still run slowly on large data or without suitable indexes. Candidate indexes for the sample schema:

```sql
CREATE INDEX ix_demo_orders_tenant_customer
ON demo_orders(tenant_id, customer_id);

CREATE INDEX ix_demo_orders_tenant_status_customer
ON demo_orders(tenant_id, status, customer_id);

CREATE INDEX ix_demo_orders_tenant_recent
ON demo_orders(tenant_id, created_at DESC, id DESC);

CREATE INDEX ix_demo_lines_tenant_order
ON demo_order_lines(tenant_id, order_id);
```

**Do not create all of these indexes unconditionally** in a real system: redundant indexes increase disk usage, WAL traffic, and write overhead. Choose based on query frequency, selectivity, JOIN plans, rows per tenant, statistics freshness, and production load.

To inspect how PostgreSQL expects to execute the query:

```sql
-- Run in an environment with test/authorized data.
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.id,
       COUNT(o.id) AS paid_orders,
       COALESCE(SUM(o.total), 0) AS paid_total
FROM demo_customers c
LEFT JOIN demo_orders o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.id
   AND o.status = 'PAID'
WHERE c.tenant_id = 1
GROUP BY c.tenant_id, c.id
ORDER BY c.id;
```

When reading the plan, inspect:

- **Estimated/actual rows:** do row counts after JOIN and after GROUP BY match expectations?
- **Join strategy:** nested loop, hash join, or merge join; choice depends on row counts and indexes.
- **Aggregate strategy:** hash aggregate or group aggregate; are sorts or hashes using heavy memory?
- **Buffers and I/O:** how much data is read, and are there spills or temp files?
- **Sort and LIMIT:** how many groups does the database sort before returning the page?
- **Execution time:** separate DB time from network transfer and Java DTO construction.

`EXPLAIN ANALYZE` **executes the query** to measure it. Even for an illustrative `SELECT`, reading still consumes CPU/I/O; avoid running heavy analysis on an unauthorized production primary. **Fewer SQL queries** does not automatically mean **fewer rows or less work**, just as fewer lines of Java code do not prove an algorithm is optimal.

## 25. Consistency of Aggregated Results

A report may consist of **two queries**:

1. SELECT a page of customers with `paid_total`.
2. SELECT the group count to compute total pages.

In PostgreSQL `READ COMMITTED`, two ordinary `SELECT` statements have per-statement snapshots. If a new order commits between them, the page and the group count/total amount **can reflect two different points in time**.

Choices depending on requirements:

- **Near-real-time dashboard:** tolerate minor drift, disclose freshness, and handle UI cleanly.
- **Financial/period-close report:** use an appropriate snapshot/transaction isolation or business-finalized snapshot data.
- **Read replica:** may lag behind the primary; a `SUM` on a replica does not automatically equal what just committed on the primary.
- **Materialized view/precomputed summary:** lowers read cost, but requires refresh, invalidation, reconciliation strategies, and explicit lag disclosure.

If you need **the same snapshot across multiple queries within one handling pass**, a PostgreSQL `REPEATABLE READ` transaction can fit; however, holding long transactions incurs MVCC/connection costs and should not be used to preserve a snapshot across ordinary multi-request HTTP browsing.

**SQL-accurate aggregation is not automatically business-accurate if the underlying data is inconsistent**, such as a paid order whose refund event has not yet been applied. Verify authoritative data boundaries and transaction/outbox behavior when building critical metrics.

## 26. Common Design Mistakes

1. **Joining customers and orders while forgetting customers without orders.** Using `INNER JOIN` when the screen asks for all customers omits Chi.
2. **Accidentally filtering the right table of a `LEFT JOIN` in `WHERE`.** Putting `o.status = 'PAID'` in WHERE drops customers with no orders.
3. **Using `COUNT(*)` to count children after a LEFT JOIN.** Customers without orders still have one NULL-padded row.
4. **Using `SUM(o.total)` after joining order lines.** An order with multiple lines gets summed multiple times.
5. **Using `SUM(DISTINCT o.total)` to patch row multiplication.** Two distinct orders with the same total amount get counted only once.
6. **Grouping by too many columns, changing granularity.** Wanting one row per customer while also grouping by `o.id` produces multiple rows per customer.
7. **Omitting the tenant condition when joining composite keys.** Risks cross-matching data or cross-organization leaks.
8. **Confusing `WHERE` with `HAVING`.** Group predicates must be evaluated after grouping rows.
9. **Using `LIMIT` on a parent–child JOIN to paginate parents.** Joined row count does not equal parent count.
10. **Filtering/paginating after loading everything into Java.** Causes N+1, excess data transfer, and heap pressure.
11. **Using `COUNT(*)` of orders as the number of customer groups.** Order count and customer count are not at the same granularity.
12. **Lacking a deterministic `ORDER BY` before paginating.** Pages can omit or duplicate rows when order is indeterminate.
13. **Summing different currencies or statuses that do not represent "revenue."** SQL adds numbers accurately while the business metric remains wrong.
14. **Assuming `COALESCE(SUM(...), 0)` brings missing groups into existence.** It only replaces NULL on **an already-existing result row**; you still need LEFT JOIN to retain customers without orders.
15. **Believing one JOIN query is always faster than two queries.** Large fan-out, sorting/aggregation, and network bytes can make a single query very costly.
16. **Assuming aggregates can be served from cache/replicas without defining freshness.** Reports can diverge from the primary right after commit.
17. **Using `SELECT *` in reports.** Fetches unneeded columns, creates schema coupling, and obscures granularity.
18. **Assuming equal row counts mean identical data.** In tests, verify business keys, exact aggregates, and tenant scope, not just `COUNT(*)`.

## 27. Guided Practice: Step-by-Step from JOIN to Report

**Step 1 — Inspect raw data.** Run:

```sql
SELECT id, display_name FROM demo_customers
WHERE tenant_id = 1 ORDER BY id;

SELECT id, customer_id, status, total FROM demo_orders
WHERE tenant_id = 1 ORDER BY id;

SELECT id, order_id, quantity, unit_price FROM demo_order_lines
WHERE tenant_id = 1 ORDER BY id;
```

Expected: **3 customers, 3 orders, and 4 order lines** for tenant 1.

**Step 2 — INNER JOIN customers with orders.** Observe An appears twice and Chi does not appear.

**Step 3 — LEFT JOIN customers with orders.** Verify Chi appears with `o.id` as NULL.

**Step 4 — Count orders per customer.** Compare `COUNT(*)` with `COUNT(o.id)`. Explain why Chi shows 1 and 0.

**Step 5 — Aggregate PAID orders by customer.** Put the status condition in `ON`; results should be An 120, Binh 90, Chi 0.

**Step 6 — Intentionally trigger a fan-out bug.** Also join `demo_order_lines`, run `SUM(o.total)` for An, and observe the wrong total 290 instead of 170.

**Step 7 — Fix by matching granularity.** Remove the line-item join or pre-aggregate per order first; verify total 170.

**Step 8 — Paginate by the right object.** Try `LIMIT 2` after `GROUP BY` customer and compare it to `LIMIT 2` directly on an order–line JOIN.

**Step 9 — Bring results into Java.** Map to a DTO with `PreparedStatement`, enforcing page-size caps and tenant from authentication.

**Step 10 — Test correctness and performance.** Assert row counts, totals, tenant isolation, ordering, query plan, behavior when new orders arrive, and impact on larger datasets.

For further practice, design a report by `SKU` or `day` and always write down upfront: **grouping key, granularity, filter conditions, included statuses, missing-row handling, and page ordering**.

## 28. Self-Check Exercises

**Question 1.** For tenant 1, how many rows does `INNER JOIN` of customers and orders return? Why is Chi missing?

**Question 2.** How many rows does `LEFT JOIN` of customers and orders return? What is `order_id` on Chi's row?

**Question 3.** With `LEFT JOIN`, why is `COUNT(*)` equal to 1 for Chi while `COUNT(o.id)` is 0?

**Question 4.** To get every customer with **only PAID orders**, should `o.status = 'PAID'` go in `ON` or `WHERE`? Why?

**Question 5.** Explain the meaning of `GROUP BY status` on tenant 1's orders table. How many groups are produced?

**Question 6.** What is the total amount of `PAID` orders for tenant 1, and how many orders have that status?

**Question 7.** Why does An's `SUM(o.total)` become 290 when also joining `demo_order_lines`? What is the true total of An's two orders?

**Question 8.** Should you use `SUM(DISTINCT o.total)` to fix the total in Question 7? Give a counterexample.

**Question 9.** How does `HAVING COUNT(o.id) >= 2` differ from `WHERE o.status = 'PAID'`?

**Question 10.** Write the SQL structure to keep customers without orders and return `paid_total = 0` for them.

**Question 11.** An order has 10 line items. Does `LEFT JOIN` of orders and lines followed by `LIMIT 5` guarantee returning that complete order with all 10 lines?

**Question 12.** A page displays 20 customers with their total spend; to paginate **customers**, should `LIMIT` apply at the joined-row level or the customer-group level?

**Question 13.** In a `JOIN`, the condition has `o.customer_id = c.id` but omits `o.tenant_id = c.tenant_id`. What is the risk?

**Question 14.** To find customers **with no PAID orders**, what semantic advantage does `NOT EXISTS` have over joining and filtering/deduplicating?

**Question 15.** A report sums order totals after taking `LIMIT 20` most recent orders. Is that metric the lifetime total?

**Question 16.** If each result page has one row per customer, why shouldn't you use `COUNT(*) FROM demo_orders` to compute the page count?

**Question 17.** Why doesn't `COALESCE(SUM(o.total), 0)` bring back a customer dropped by an `INNER JOIN`?

**Question 18.** A report returns 120 for An at T1; the customer just paid a new order on the primary, yet the report reading a read replica at T2 still shows 120. Is that definitely a `SUM` bug?

**Question 19.** In JDBC, why use `PreparedStatement` and `BigDecimal` for a report involving tenant and total amounts?

**Question 20.** If a report spans 10,000 orders but returns only 20 groups, does `LIMIT 20` guarantee the DB reads only 20 orders? What tool should you use to inspect actual work?

### Suggested Answers

1. **3 rows**: An has two orders, Binh has one; Chi has no orders so she does not match INNER JOIN.
2. **4 rows**: two for An, one for Binh, and one for Chi with `order_id = NULL`.
3. `COUNT(*)` counts the "Chi + NULL" row created by LEFT JOIN; `COUNT(o.id)` does not count NULLs.
4. **In `ON`** so customers without PAID orders are kept; putting it in WHERE drops rows whose right side is NULL.
5. Groups tenant 1's orders into **2 groups**: `NEW` and `PAID`.
6. **2 PAID orders**, totaling **210** (= 120 + 90).
7. Order 1001 has 2 lines, repeating 120 twice; adding order 1002's 50 gives 290; true total is **170**.
8. **No.** If two distinct orders both have `total = 50`, `SUM(DISTINCT total)` counts 50 only once.
9. `WHERE` filters rows before grouping; `HAVING` filters groups based on computed aggregate values.
10. `FROM customers c LEFT JOIN orders o ON ... AND o.status='PAID' WHERE c.tenant_id=? GROUP BY c.id...`, using `COUNT(o.id)` and `COALESCE(SUM(o.total),0)`.
11. **No.** LIMIT applies to joined rows and may return only 5 of the 10 lines of a single order.
12. Apply `LIMIT` **after grouping by customer**, or select the customer page first and compute aggregates for that customer set.
13. It can cross-match data across tenants when IDs are not globally unique; this is both a correctness bug and a security flaw.
14. `NOT EXISTS` directly expresses "no qualifying relationship exists," without multiplying rows across multiple orders.
15. **No.** That is the sum over the **20 orders in the slice**; the metric scope must be stated clearly.
16. One customer can have multiple orders; order row count differs from paginated customer group count.
17. `COALESCE` only replaces NULL on an **existing result row**; INNER JOIN already eliminated customers with no orders beforehand.
18. **Not necessarily.** The read replica may not have replayed the commit yet; verify the read source, lag, and read-your-writes contract.
19. `PreparedStatement` safely binds tenant/filter values, and `BigDecimal` preserves decimal precision of `NUMERIC` for monetary calculations.
20. **No.** The DB may have to join/aggregate many rows before limiting groups; use `EXPLAIN (ANALYZE, BUFFERS)` and measure rows/buffers/latency.

## Conclusion

**JOIN** answers "which pieces of data relate to each other?", while **GROUP BY and aggregate functions** answer "what metrics should be computed over which groups?". When combining them, the most crucial factor is **the granularity of each row**: a customer, an order, a line item, or a report group. Getting granularity wrong leads to double-counting, over-summing, and broken pagination even when SQL has no syntax errors.

In **DATA_PERSISTENCE_FUNDAMENTALS**, always clarify **relationship keys, tenant scope, JOIN type, predicate placement, GROUP BY keys, COUNT/SUM semantics, NULL handling, and LIMIT granularity** before passing results to Java. Select only needed columns, prefer DTO projections, use set-based SQL to prevent N+1, maintain appropriate transaction/freshness boundaries, and verify with sample data and query plans. Only with a solid conceptual grasp of joins and aggregations can you design practical queries, pagination, and persistence optimizations without altering business meaning.
