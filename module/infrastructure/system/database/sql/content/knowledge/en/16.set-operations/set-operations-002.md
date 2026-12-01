# UNION and UNION ALL in Combining Query Results

In SQL, sometimes the data you need to display does not live in a single table, but comes from **multiple queries with the same output structure**. For example, a system receives orders via a website and at physical stores; a report needs to merge orders from both channels into one list. Another application stores events partitioned by year or merges current data with historical data. In those cases, you need to **stack rows vertically**: the results of the second query are placed beneath the results of the first query.

Two essential operators in the **set operations** family are:

- **`UNION ALL`**: keeps **all rows** from every branch, including rows with duplicate values.
- **`UNION`**, typically equivalent to **`UNION DISTINCT`**: combines the branches and then **removes duplicate rows across all selected columns**.

A key principle to remember: a **duplicate row value** is not necessarily a **duplicated transaction**. Two independent orders can share the same date, same amount, and same status. Using `UNION` for a revenue report can silently drop a valid order, causing `SUM` and `COUNT` to be wrong; conversely, using `UNION ALL` when you truly need a deduplicated result set also fails the requirement. The choice must be based on **what a row represents and how records are uniquely identified**, not merely whether you want fewer or more rows.

This lesson belongs to the **Set Operations** chapter in Database SQL, covering syntax, column and data type compatibility rules, deduplication, result ordering, pagination, performance, source tagging, and common reporting pitfalls. The primary examples run on **PostgreSQL** using temporary tables; key differences across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite are explicitly noted.

## 1. Combining rows vertically vs. joining columns horizontally

Before writing SQL, determine whether your goal is **vertical concatenation** or **horizontal joining**.

```text
UNION / UNION ALL: adds rows

Result A               Result B              Combined
+------+-------+       +------+-------+     +------+-------+
| id   | amount|       | id   | amount|     | id   | amount|
+------+-------+       +------+-------+     +------+-------+
| 101  | 120   |       | 201  | 200   |     | 101  | 120   |
| 102  |  80   |       | 202  |  80   |     | 102  |  80   |
+------+-------+       +------+-------+     | 201  | 200   |
                                            | 202  |  80   |
                                            +------+-------+

JOIN: adds columns based on a relationship condition between rows

orders(order_id, customer_id)  JOIN  customers(customer_id, name)
                      ↓
            (order_id, customer_id, name)
```

`UNION`/`UNION ALL` does not use `ON` to match pairs of rows by key. They **stack result sets that have compatible structures**. `JOIN`, by contrast, pairs rows from sources according to a join predicate and can **multiply row counts** in one-to-many relationships.

| Question | Typically appropriate tool |
| --- | --- |
| Combine website orders and store orders into one list | `UNION ALL` or `UNION`, depending on duplicate policy |
| Attach customer names to each order | `JOIN` on customer key |
| Find customers who placed an order in either source | Can use `UNION` on lists of customer IDs |
| Find customers appearing in both sources | `INTERSECT` or appropriate `EXISTS`/JOIN condition |
| Find customers appearing only in source A | `EXCEPT`/`MINUS` or `NOT EXISTS` depending on DBMS |

In SQL, `SELECT` results generally allow **duplicate rows** (*bag/multiset semantics*). That is why `UNION` and `UNION ALL` behave differently, and report authors must deliberately choose between them.

## 2. Practice dataset: orders from two channels

Open a PostgreSQL session and create two independent temporary tables:

```sql
CREATE TEMP TABLE demo_web_orders (
    web_order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_date DATE NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status TEXT NOT NULL
);

CREATE TEMP TABLE demo_store_orders (
    store_order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_date DATE NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status TEXT NOT NULL
);

INSERT INTO demo_web_orders
    (web_order_id, customer_id, order_date, amount, status)
VALUES
    (101, 1, DATE '2026-09-01', 120.00, 'PAID'),
    (102, 2, DATE '2026-09-02',  80.00, 'PAID'),
    (103, 3, DATE '2026-09-03',  60.00, 'CANCELED'),
    (104, 1, DATE '2026-09-04', 120.00, 'PAID');

INSERT INTO demo_store_orders
    (store_order_id, customer_id, order_date, amount, status)
VALUES
    (101, 4, DATE '2026-09-01', 120.00, 'PAID'),
    (202, 2, DATE '2026-09-02',  80.00, 'PAID'),
    (203, 5, DATE '2026-09-05', 200.00, 'PAID'),
    (204, 3, DATE '2026-09-06',   0.00, 'REFUNDED');
```

Sample data:

| Channel | Channel-specific ID | customer_id | order_date | amount | status |
| --- | ---: | ---: | --- | ---: | --- |
| WEB | 101 | 1 | 2026-09-01 | 120.00 | PAID |
| WEB | 102 | 2 | 2026-09-02 | 80.00 | PAID |
| WEB | 103 | 3 | 2026-09-03 | 60.00 | CANCELED |
| WEB | 104 | 1 | 2026-09-04 | 120.00 | PAID |
| STORE | 101 | 4 | 2026-09-01 | 120.00 | PAID |
| STORE | 202 | 2 | 2026-09-02 | 80.00 | PAID |
| STORE | 203 | 5 | 2026-09-05 | 200.00 | PAID |
| STORE | 204 | 3 | 2026-09-06 | 0.00 | REFUNDED |

Two details are intentionally constructed:

1. **WEB 101 and STORE 101 are two different orders** that happen to have the same ID number across *the two systems*, the same date, and the same amount. Never treat `order_id = 101` as a globally unique key across both channels.
2. **WEB 102 and STORE 202** also share the same date, amount, and PAID status despite having different IDs. Once source-identifying columns are omitted, both orders look identical in the output.

Baseline totals for easy verification:

- WEB has **4 orders**, including **3 PAID** orders totaling **320.00** (`120 + 80 + 120`).
- STORE has **4 orders**, including **3 PAID** orders totaling **400.00** (`120 + 80 + 200`).
- Together, both channels have **8 real orders**, including **6 PAID** orders totaling **720.00**.

The fact that 120.00 or 80.00 appears multiple times **is not evidence of duplicate transactions that should be removed**. The goal when combining sources is to preserve every valid transaction.

## 3. UNION ALL: preserving all rows from both queries

First, select only PAID orders and combine them:

```sql
SELECT order_date, amount, status
FROM demo_web_orders
WHERE status = 'PAID'

UNION ALL

SELECT order_date, amount, status
FROM demo_store_orders
WHERE status = 'PAID'

ORDER BY order_date, amount;
```

The result contains **6 rows**, since each channel has three PAID orders:

| order_date | amount | status |
| --- | ---: | --- |
| 2026-09-01 | 120.00 | PAID |
| 2026-09-01 | 120.00 | PAID |
| 2026-09-02 | 80.00 | PAID |
| 2026-09-02 | 80.00 | PAID |
| 2026-09-04 | 120.00 | PAID |
| 2026-09-05 | 200.00 | PAID |

Two identical-looking pairs of rows are preserved:

- Two rows `(2026-09-01, 120.00, PAID)` from WEB 101 and STORE 101.
- Two rows `(2026-09-02, 80.00, PAID)` from WEB 102 and STORE 202.

`UNION ALL` **does not invent new transactions** and does not remove duplicate rows: it preserves multiplicity from every branch. If one branch returns two identical rows, both can still appear in the final result.

### 3.1. Counting rows after UNION ALL

```sql
WITH paid_orders AS (
    SELECT order_date, amount, status
    FROM demo_web_orders
    WHERE status = 'PAID'

    UNION ALL

    SELECT order_date, amount, status
    FROM demo_store_orders
    WHERE status = 'PAID'
)
SELECT
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_total
FROM paid_orders;
```

The result matches the **actual row count from both channels**:

| paid_order_count | paid_total |
| ---: | ---: |
| 6 | 720.00 |

With `UNION ALL`, the result row count equals the **sum of row counts across the branches** (unless outer filtering/limiting is applied). Therefore, when each source row genuinely represents a valid transaction, `UNION ALL` is usually the right choice for the merge step before further aggregation.

## 4. UNION: removing rows that duplicate all selected values

Replace `UNION ALL` with `UNION`:

```sql
SELECT order_date, amount, status
FROM demo_web_orders
WHERE status = 'PAID'

UNION

SELECT order_date, amount, status
FROM demo_store_orders
WHERE status = 'PAID'

ORDER BY order_date, amount;
```

The result drops to only **4 rows**:

| order_date | amount | status |
| --- | ---: | --- |
| 2026-09-01 | 120.00 | PAID |
| 2026-09-02 | 80.00 | PAID |
| 2026-09-04 | 120.00 | PAID |
| 2026-09-05 | 200.00 | PAID |

Why? `UNION` evaluates **all three columns** `(order_date, amount, status)`; each distinct tuple is kept only once. It **does not know** that the two `(09-01, 120, PAID)` tuples came from two independent orders, nor does it check whether the tables actually contain duplicate transactions.

If you continue aggregating:

```sql
WITH paid_rows AS (
    SELECT order_date, amount, status
    FROM demo_web_orders
    WHERE status = 'PAID'

    UNION

    SELECT order_date, amount, status
    FROM demo_store_orders
    WHERE status = 'PAID'
)
SELECT
    COUNT(*) AS number_of_rows,
    SUM(amount) AS sum_of_amount
FROM paid_rows;
```

You get **4 rows** and **520.00**, lower than the true figures of 6 orders and 720.00. The missing **200.00** comes from collapsing two pairs of transactions that happened to share the same selected values.

**`UNION` removes duplicate rows based on the output shape, not by checking whether “this business record already exists”.**

### 4.1. UNION is equivalent to UNION DISTINCT

In DBMSs that support the syntax:

```sql
SELECT ...
UNION DISTINCT
SELECT ...
```

`UNION DISTINCT` explicitly expresses deduplication, whereas plain `UNION` already implies deduplication by default. To keep all rows, you must explicitly write **`UNION ALL`**. When writing multi-dialect SQL, `UNION` and `UNION ALL` are the most universally supported core forms.

### 4.2. What if a single branch has duplicate rows?

`UNION` also removes duplicate rows **within a single branch itself**, not just duplicates across two branches. For example:

```sql
SELECT 'A' AS source_label
UNION
SELECT 'A' AS source_label
UNION
SELECT 'B' AS source_label;
-- Two values: A, B.
```

```sql
SELECT 'A' AS source_label
UNION ALL
SELECT 'A' AS source_label
UNION ALL
SELECT 'B' AS source_label;
-- Three rows: A, A, B.
```

So never think of `UNION` as “just checking overlap between two tables and dropping boundary duplicates”; its deduplication scope is the **entire combined result set** across the merged branches.

## 5. Deduplication is based on all SELECT columns, not an implicit key

Watch how things change when adding the `customer_id` column:

```sql
SELECT customer_id, order_date, amount, status
FROM demo_web_orders
WHERE status = 'PAID'

UNION

SELECT customer_id, order_date, amount, status
FROM demo_store_orders
WHERE status = 'PAID'

ORDER BY order_date, amount, customer_id;
```

This time WEB 101 has `customer_id` 1 and STORE 101 has `customer_id` 4, so those two rows **no longer match across all four columns**. However, WEB 102 and STORE 202 both have `customer_id = 2`, the same date, amount, and status, so `UNION` still collapses them into one row. The result has **5 rows**.

Merely adding or removing one column in `SELECT` **changes `UNION`'s duplicate detection rule**. This is a dangerous characteristic if a reporting query uses `UNION` and someone later edits the column list.

### 5.1. All values must match to be considered a duplicate

Given:

```text
(customer_id=1, order_date=2026-09-01, amount=120)
(customer_id=4, order_date=2026-09-01, amount=120)
```

these two rows differ because of `customer_id`. If `SELECT` drops `customer_id`, the two rows become identical and get collapsed. SQL does not inspect the source tables' primary keys to decide what to keep or drop.

### 5.2. IDs from two sources can collide

If you write:

```sql
SELECT
    web_order_id AS order_id,
    order_date,
    amount,
    status
FROM demo_web_orders
WHERE status = 'PAID'

UNION

SELECT
    store_order_id,
    order_date,
    amount,
    status
FROM demo_store_orders
WHERE status = 'PAID';
```

WEB 101 and STORE 101 still share **the same order_id, date, amount, and status**, so one row will be dropped. Key `101` is only unique **within each table**, not across both systems combined. Never assume that “since I selected the ID, `UNION` won't accidentally drop transactions”.

A **proper source identification approach** is usually a composite key such as `(source_system, source_order_id)` or a purposefully generated and managed global identifier.

## 6. Tagging data sources to preserve each record's identity

When merging transactions from two channels, a safe and traceable approach is to attach a **source column**:

```sql
SELECT
    'WEB'::TEXT AS source_system,
    web_order_id AS source_order_id,
    customer_id,
    order_date,
    amount,
    status
FROM demo_web_orders

UNION ALL

SELECT
    'STORE'::TEXT AS source_system,
    store_order_id AS source_order_id,
    customer_id,
    order_date,
    amount,
    status
FROM demo_store_orders

ORDER BY source_system, source_order_id;
```

The result has **8 rows** matching the true number of orders, and the two ID 101 rows are distinguished by:

```text
(WEB, 101)   -> website order
(STORE, 101) -> store order
```

The pair `(source_system, source_order_id)` uniquely identifies each transaction provided each system guarantees its own IDs are unique. If data spans multiple tenants, versions, or event types, the business key may also require `tenant_id`, record type, or validity scope.

### 6.1. When does UNION also keep all eight rows?

If you run `UNION` over enough columns including `source_system` and the source's unique ID, all eight rows are also preserved because no two rows match across **all columns**. Nevertheless, when sources already guarantee key uniqueness and there is no requirement to drop duplicate rows, `UNION ALL` still expresses the intent **merge without discarding data** more clearly while avoiding unnecessary deduplication work.

### 6.2. Preserving lineage helps debug ingestion errors

When an anomalous transaction is spotted, `source_system` and `source_order_id` help trace it back to its origin system. If you strip the source before aggregating, it is hard to tell whether a row came from the website, a physical store, or a historical backfill. In integrated data models, **provenance/lineage** is often just as important as amount or timestamp columns.

Do not construct a shared `order_id` solely by `CAST(id AS TEXT)`, because both systems can still emit identical ID strings. You can build a display key like `WEB:101` and `STORE:101`, though keeping separate source and ID columns is usually easier to validate and index.

## 7. Core rule: branches must have equal column counts

SQL matches columns **by position**, not by name. If the first branch returns three columns while the second returns two:

```sql
-- PostgreSQL: error because the two branches have different column counts.
SELECT web_order_id, order_date, amount
FROM demo_web_orders

UNION ALL

SELECT store_order_id, amount
FROM demo_store_orders;
```

The query lacks a uniform row structure to combine. The second branch must provide the exact same **three column positions**:

```sql
SELECT
    web_order_id AS source_order_id,
    order_date,
    amount
FROM demo_web_orders

UNION ALL

SELECT
    store_order_id,
    order_date,
    amount
FROM demo_store_orders;
```

This satisfies the **column count** requirement, though it is not yet enough to guarantee **semantic correctness**.

### 7.1. Positional matching: wrong semantics while SQL still runs

Two integer columns `customer_id` and `order_id` can easily be swapped:

```sql
-- Wrong logic, yet may not trigger a type error:
SELECT
    web_order_id AS source_order_id,
    customer_id
FROM demo_web_orders

UNION ALL

SELECT
    customer_id,        -- Wrong position: this is not order_id.
    store_order_id      -- Wrong position: this is not customer_id.
FROM demo_store_orders;
```

Because both positions have type `INTEGER`, the DBMS may not detect any error. The result includes rows from stores where `source_order_id` holds **customer IDs** and the second column holds **order IDs**.

Proactively **list the exact same column structure in the exact same order and meaning in every branch**. Define clear aliases in the first branch, then verify each position in the remaining branches against it.

### 7.2. Avoid SELECT * when UNIONing sources

```sql
-- Fragile because column count and order in the two tables may diverge.
SELECT *
FROM demo_web_orders

UNION ALL

SELECT *
FROM demo_store_orders;
```

The two sample tables have the same number of columns, so this may run on PostgreSQL. But if one table gets a new column such as `salesperson_id`, one side adds an internal column, or physical column ordering differs, `UNION` can fail or misalign values. Even when current structures match, `SELECT *` ties the **output contract to source schemas**.

When merging sources for APIs, reports, or persistent target tables, select columns explicitly and alias them according to a **unified output schema**.

## 8. Compatible data types: not every column can be UNIONed

Each **column position** across branches must have **compatible types so the DBMS can resolve a common result type**. Which types can be converted and how conversions behave vary across DBMSs.

Valid example in PostgreSQL:

```sql
SELECT
    web_order_id::BIGINT AS source_order_id,
    amount::NUMERIC(14, 2) AS amount
FROM demo_web_orders

UNION ALL

SELECT
    store_order_id::BIGINT,
    amount::NUMERIC(14, 2)
FROM demo_store_orders;
```

Both branches explicitly select `BIGINT` and `NUMERIC(14,2)`, making the expected output types clear to readers.

### 8.1. Incompatible types

```sql
-- PostgreSQL: cannot automatically merge DATE and NUMERIC
-- at the same position in this UNION.
SELECT order_date AS value
FROM demo_web_orders

UNION ALL

SELECT amount
FROM demo_store_orders;
```

The DBMS must resolve a single result column from `DATE` and `NUMERIC`. For types with no valid common coercion, the query raises an error. Do not “fix” this by casting both to `TEXT` when **one branch is a date and the other is a monetary amount**: the SQL may run, but the `value` column no longer holds a coherent business meaning.

### 8.2. Implicitly convertible types still deserve attention

One branch returning `INTEGER` and another returning `NUMERIC` can cause the DBMS to choose a wider numeric type. This is not necessarily an error, but it can affect how drivers map results, precision, comparisons, and performance.

Especially for currency amounts, dates, timestamps, timezones, and identifiers, choose the common type per your **data contract** rather than relying entirely on implicit casting.

```sql
SELECT
    'WEB'::TEXT AS source_system,
    web_order_id::BIGINT AS source_order_id,
    order_date::DATE AS order_date,
    amount::NUMERIC(14, 2) AS amount
FROM demo_web_orders

UNION ALL

SELECT
    'STORE'::TEXT,
    store_order_id::BIGINT,
    order_date::DATE,
    amount::NUMERIC(14, 2)
FROM demo_store_orders;
```

### 8.3. Adding a single-source column with a typed NULL

Suppose the website system has `coupon_code`, while stores do not yet have a corresponding field. A unified output structure can be written as:

```sql
-- Conceptual example: assuming web table has coupon_code TEXT.
SELECT
    'WEB'::TEXT AS source_system,
    web_order_id AS source_order_id,
    coupon_code::TEXT AS coupon_code
FROM web_orders_with_coupons

UNION ALL

SELECT
    'STORE'::TEXT,
    store_order_id,
    NULL::TEXT AS coupon_code
FROM demo_store_orders;
```

`NULL::TEXT` indicates the column has no data in the STORE branch while maintaining a text type. In long-lived SQL, document that `NULL` here means **missing/not applicable**, distinct from an empty string or a literal coupon code `'NULL'`.

`web_orders_with_coupons` is a **hypothetical table**, not part of the temporary dataset in Section 2. The goal is to illustrate how to design a common schema when two sources lack identical fields.

### 8.4. Never cast identifiers to numbers just to unify types

If source A has code `'000123'` and source B has code `'123'`, casting both to integers turns both codes into `123`. That can cause **false duplicates** under `UNION` or lose leading-zero information in the merged data. If leading zeros are part of the identifier, keep the column as text and standardize formatting according to your identifier policy.

## 9. Result column names: primarily determined by the first branch

When two branches use different aliases at the same position:

```sql
SELECT
    web_order_id AS source_order_id,
    amount AS order_amount
FROM demo_web_orders

UNION ALL

SELECT
    store_order_id AS store_id,
    amount AS store_total
FROM demo_store_orders;
```

In PostgreSQL and many other DBMSs, the **output column names** of a `UNION` are determined by the **first SELECT branch**: `source_order_id`, `order_amount`. The aliases `store_id` and `store_total` in the second branch do not rename the final result columns.

This reinforces that `UNION` matches **positionally**: column 1 of the second branch flows into column 1 of the result, regardless of differing aliases.

**Best practice:** pick a shared list of meaningful aliases (`source_order_id`, `order_date`, `amount`, `status`) and repeat them in the same order across branches, rather than relying on the DBMS to reconcile names.

## 10. NULL and duplicate row detection rules

In standard comparison predicates:

```sql
NULL = NULL
```

evaluates to **UNKNOWN**, not `TRUE`. Yet during `UNION` **duplicate elimination**, rows with `NULL` at the same corresponding positions can still be treated as **indistinct**, keeping only one copy. This is deduplication semantics, not a simple `=` comparison in `WHERE`.

PostgreSQL examples:

```sql
SELECT NULL::TEXT AS label
UNION
SELECT NULL::TEXT AS label;
-- One row with label = NULL.
```

```sql
SELECT NULL::TEXT AS label
UNION ALL
SELECT NULL::TEXT AS label;
-- Two rows, both with label = NULL.
```

With two columns, if non-NULL values match and corresponding `NULL` positions match, `UNION` can collapse the rows:

```sql
SELECT 1 AS event_id, NULL::TEXT AS note
UNION
SELECT 1 AS event_id, NULL::TEXT AS note;
-- One row (1, NULL).
```

If they differ in even one non-NULL column:

```sql
SELECT 1 AS event_id, NULL::TEXT AS note
UNION
SELECT 2 AS event_id, NULL::TEXT AS note;
-- Two rows because event_id differs.
```

### 10.1. What does NULL mean when a source lacks a column?

If a source lacks `coupon_code` and always fills `NULL`, multiple records from that source can still be collapsed by `UNION` whenever **all other selected columns also match**. Padding with `NULL` to align structure is valid, but it does not automatically preserve individual events. For transactional data, you generally still need `source_system` and a source record ID.

### 10.2. Types, collations, and expressions can affect duplicates

Deduplication must determine **whether two values are considered equal** according to the DBMS's types and comparison rules. Case sensitivity, collation, whitespace, floating-point representation, timezones, or string normalization can cause similar-looking strings to compare as equal or distinct. Certain types like native `JSON` in PostgreSQL lack an equality operator suitable for `UNION` deduplication, whereas `jsonb` has its own comparison rules.

Consequently, for data that must be merged by **business key**, do not rely on “`UNION` will probably recognize duplicate records” just because display text looks alike. Define exact keys, normalization, and deduplication rules explicitly.

## 11. Result order: UNION does not guarantee which side comes first

A statement such as:

```sql
SELECT web_order_id AS source_order_id
FROM demo_web_orders

UNION ALL

SELECT store_order_id
FROM demo_store_orders;
```

**Does not guarantee** that WEB rows always precede STORE rows or that IDs are ascending/descending. Even if one execution happens to output “first branch then second branch”, execution plans or parallel execution can change the order in which rows reach the result.

Nor does `UNION` **guarantee** sorted output merely because the engine might use a Sort operator to remove duplicates. Output ordering is only guaranteed when an appropriate **trailing `ORDER BY`** is present.

### 11.1. ORDER BY after the entire combined operation

```sql
SELECT
    'WEB'::TEXT AS source_system,
    web_order_id AS source_order_id,
    order_date AS event_date,
    amount
FROM demo_web_orders

UNION ALL

SELECT
    'STORE'::TEXT,
    store_order_id,
    order_date,
    amount
FROM demo_store_orders

ORDER BY event_date DESC, source_system, source_order_id DESC;
```

The trailing `ORDER BY` sorts the **entire combined result set across both channels**. Including source system and source ID as tie-breakers gives every transaction a deterministic position when dates match.

When paginating, ensure the `ORDER BY` key is **sufficient to distinguish all rows** — for example, `(event_date DESC, source_system ASC, source_order_id DESC)` if `(source_system, source_order_id)` is unique. Without a deterministic tie-breaker, rows sharing the same `event_date` can swap places across runs.

### 11.2. ORDER BY directly on a UNION expression has restrictions

In PostgreSQL, an `ORDER BY` attached directly to a `UNION` result typically must reference **output column names or column positions**, rather than arbitrary complex expressions absent from the target list. For instance, you may need an outer wrapper if sorting by a new expression:

```sql
SELECT *
FROM (
    SELECT
        'WEB'::TEXT AS source_system,
        web_order_id AS source_order_id,
        order_date,
        amount
    FROM demo_web_orders

    UNION ALL

    SELECT
        'STORE'::TEXT,
        store_order_id,
        order_date,
        amount
    FROM demo_store_orders
) AS combined
ORDER BY ABS(combined.amount - 100) DESC,
         combined.source_system,
         combined.source_order_id;
```

The outer query is free to write `ORDER BY` expressions using columns of `combined`. If you only need to sort by columns already in the `SELECT` list, an outer query is usually unnecessary.

## 12. LIMIT/OFFSET and TOP N in combined results

If you want the **five newest orders across both channels**, `LIMIT` must be applied **after combining**:

```sql
SELECT
    'WEB'::TEXT AS source_system,
    web_order_id AS source_order_id,
    order_date
FROM demo_web_orders

UNION ALL

SELECT
    'STORE'::TEXT,
    store_order_id,
    order_date
FROM demo_store_orders

ORDER BY order_date DESC, source_system, source_order_id DESC
LIMIT 5;
```

This is a PostgreSQL query. `ORDER BY` determines the top five rows across **all 8 orders**, rather than picking five orders from each source.

### 12.1. Limiting each branch is a different problem

Suppose you want the **two newest website orders and the two newest store orders**, i.e., at most two per source:

```sql
(
    SELECT
        'WEB'::TEXT AS source_system,
        web_order_id AS source_order_id,
        order_date
    FROM demo_web_orders
    ORDER BY order_date DESC, web_order_id DESC
    LIMIT 2
)

UNION ALL

(
    SELECT
        'STORE'::TEXT AS source_system,
        store_order_id AS source_order_id,
        order_date
    FROM demo_store_orders
    ORDER BY order_date DESC, store_order_id DESC
    LIMIT 2
)

ORDER BY order_date DESC, source_system, source_order_id DESC;
```

Parentheses around each `SELECT` allow applying `ORDER BY`/`LIMIT` **to individual branches** in PostgreSQL. The result contains at most **4 rows** — two from each channel — which are then sorted together.

Compare the two intents:

- `UNION ALL ... ORDER BY ... LIMIT 2` at the end of the whole query: **two newest orders system-wide**.
- `(SELECT ... LIMIT 2) UNION ALL (SELECT ... LIMIT 2)`: **two newest orders per source**, up to four total.

Be careful not to place the limit at the wrong level, as it easily produces **no syntax error while failing business requirements**.

### 12.2. Do not paginate based on implicit ordering

If you only write:

```sql
... UNION ALL ... LIMIT 20 OFFSET 20
```

without a trailing `ORDER BY`, “page two” has no stable meaning. Pick an ordering with a unique tie-breaker. Even with a complete `ORDER BY`, `OFFSET` pagination across multiple calls can still duplicate or skip rows when data mutates between pages; for large, continuously updated lists, consider **keyset pagination** on result keys containing source and ID.

## 13. Placing UNION inside a CTE to aggregate multi-source data

A classic pattern is creating a unified logical relation first, then aggregating over it:

```sql
WITH unified_orders AS (
    SELECT
        'WEB'::TEXT AS source_system,
        web_order_id AS source_order_id,
        customer_id,
        order_date,
        amount,
        status
    FROM demo_web_orders

    UNION ALL

    SELECT
        'STORE'::TEXT,
        store_order_id,
        customer_id,
        order_date,
        amount,
        status
    FROM demo_store_orders
)
SELECT
    source_system,
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM unified_orders
GROUP BY source_system
ORDER BY source_system;
```

Result:

| source_system | all_orders | paid_orders | paid_amount |
| --- | ---: | ---: | ---: |
| STORE | 4 | 3 | 400.00 |
| WEB | 4 | 3 | 320.00 |

In PostgreSQL, `FILTER (WHERE ...)` is a concise way to perform conditional aggregation. In DBMSs that do not support `FILTER`, you can use `CASE`:

```sql
SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
```

to count PAID orders and:

```sql
SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END)
```

to sum PAID amounts, once you have verified whether `0` vs. `NULL` semantics match the data. `CASE` syntax has broader portability across dialects.

### 13.1. System-wide aggregation

```sql
WITH unified_orders AS (
    SELECT amount, status FROM demo_web_orders
    UNION ALL
    SELECT amount, status FROM demo_store_orders
)
SELECT
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM unified_orders;
```

Result: **8 orders**, **6 PAID**, **720.00** paid amount. Here `UNION ALL` is used because each row from both sources is a real order, and the business logic does not want to drop transactions that happen to share amount/status.

### 13.2. Outer WHERE vs. per-branch WHERE

You can filter for PAID status **after combining**:

```sql
WITH unified_orders AS (
    SELECT amount, status FROM demo_web_orders
    UNION ALL
    SELECT amount, status FROM demo_store_orders
)
SELECT COUNT(*) AS paid_orders
FROM unified_orders
WHERE status = 'PAID';
```

Or place the same condition in **both branches**:

```sql
SELECT amount, status
FROM demo_web_orders
WHERE status = 'PAID'

UNION ALL

SELECT amount, status
FROM demo_store_orders
WHERE status = 'PAID';
```

When the condition is identical, filtering before or after can be logically equivalent over `UNION ALL`. Optimizers can often push predicates down to the sources, though you should not assume a fixed physical plan. If actual filter criteria for WEB and STORE **differ** due to status policies, make them explicit per source and ensure the combined metric still measures the same concept.

## 14. UNION ALL after per-branch aggregation

Sometimes the system does not need to stream all detailed rows from both tables into an intermediate result; it only needs **total PAID orders and PAID amount per channel**.

```sql
WITH per_source AS (
    SELECT
        'WEB'::TEXT AS source_system,
        COUNT(*) FILTER (WHERE status = 'PAID') AS paid_count,
        SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
    FROM demo_web_orders

    UNION ALL

    SELECT
        'STORE'::TEXT,
        COUNT(*) FILTER (WHERE status = 'PAID'),
        SUM(amount) FILTER (WHERE status = 'PAID')
    FROM demo_store_orders
)
SELECT
    SUM(paid_count) AS paid_count,
    SUM(paid_amount) AS paid_amount
FROM per_source;
```

The result is still **6 PAID orders**, **720.00**.

### 14.1. Why still use UNION ALL for already-aggregated metrics?

Suppose both channels happen to have `paid_count = 3` and `paid_amount = 320.00`. If `UNION` only selects **those two metric columns** without the source label, one aggregated row would be eliminated as an exact duplicate, causing the outer `SUM` to **add only one channel**.

Even with `source_system`, each branch already represents an independent metric per source; `UNION ALL` still accurately expresses the intent to keep every source metric. There is no reason to run a `DISTINCT` over aggregated results and hope it never skews the grand total.

### 14.2. Conditions to standardize before summing

Two tables may use different status names, currency units, or event timestamps. For example:

- WEB uses `'PAID'`, while STORE uses `'SUCCESS'` for completed payment.
- WEB stores amounts in base currency units, while STORE stores cents or a foreign currency.
- One source records revenue at order creation, the other at payment settlement.
- One source includes canceled payment attempts and refund events.

`UNION` does not automatically know whether these values carry the same meaning. You must **standardize statuses, currency units, recognition timing, source codes, and deduplication policies** before merging KPIs. A query executing cleanly does not prove the numbers can be validly summed.

## 15. UNION is not a business-key deduplication tool

This is the critical distinction between **removing value-identical rows** and **selecting one representative record for an entity sharing the same key**.

Suppose a source contains two versions of order 101:

```text
order_id   updated_at            amount   status
101        2026-09-01 09:00      120      PENDING
101        2026-09-01 10:00      120      PAID
```

These two rows **do not match across all columns** because `updated_at` and `status` differ. `UNION` keeps both, even though a current-status report only wants the **single latest version for `order_id = 101`**.

Conversely, two distinct transactions sharing the same display attributes can be collapsed by `UNION`. Therefore, never use `UNION` as a “deduplicate by order_id” mechanism without explicitly defining key columns and record-selection rules.

### 15.1. Combine first, then pick the latest record per key

Suppose there are two history tables with matching output types, `orders_current_feed` and `orders_backfill_feed`, each having:

```text
source_system, source_order_id, updated_at, status, amount, ingestion_id
```

PostgreSQL SQL pattern:

```sql
WITH all_versions AS (
    SELECT
        source_system,
        source_order_id,
        updated_at,
        status,
        amount,
        ingestion_id
    FROM orders_current_feed

    UNION ALL

    SELECT
        source_system,
        source_order_id,
        updated_at,
        status,
        amount,
        ingestion_id
    FROM orders_backfill_feed
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, source_order_id
            ORDER BY updated_at DESC, ingestion_id DESC
        ) AS rn
    FROM all_versions
)
SELECT
    source_system,
    source_order_id,
    updated_at,
    status,
    amount
FROM ranked
WHERE rn = 1;
```

**This is a hypothetical model example**, not the temporary tables created in Section 2. `ROW_NUMBER()` picks **one row** per `(source_system, source_order_id)` key ordered by update time and tie-breaker `ingestion_id`.

To avoid nondeterministic results, `ORDER BY updated_at DESC, ingestion_id DESC` must uniquely order rows within each partition, or else an explicit tie-breaking rule must be defined. If you need to preserve change history, **never blindly apply `rn = 1`** because that discards valid historical versions.

### 15.2. Using PostgreSQL's DISTINCT ON when appropriate

PostgreSQL also offers its proprietary `DISTINCT ON (keys)` syntax to pick one row per key when paired with a matching `ORDER BY`:

```sql
SELECT DISTINCT ON (source_system, source_order_id)
    source_system,
    source_order_id,
    updated_at,
    status,
    amount
FROM all_versions
ORDER BY
    source_system,
    source_order_id,
    updated_at DESC,
    ingestion_id DESC;
```

This example assumes `all_versions` is a CTE/source table defined in the **same query**, not an automatically existing database object. `DISTINCT ON` is not standard SQL available in every system; `ROW_NUMBER()` is usually more portable across dialects.

What matters is that **deduplication rules by key and version are written explicitly**, rather than leaving it to `UNION` to drop rows that happen to share identical values.

## 16. UNION compared to other set operations

Within set operations:

| Operator | Question | Basic semantics |
| --- | --- | --- |
| `UNION` | Which rows appear in **at least one** source, once per distinct row? | Combines and deduplicates full rows |
| `UNION ALL` | Which rows appear across sources, keeping **every occurrence**? | Combines while preserving multiplicity |
| `INTERSECT` | Which rows appear in **both** results? | Takes the common overlap |
| `EXCEPT` (Oracle traditionally uses `MINUS` in relevant versions) | Which rows appear in result A but **not** in B? | Takes the set difference |

Simple examples in PostgreSQL:

```sql
SELECT 1 AS x
UNION
SELECT 2 AS x;
-- 1, 2
```

```sql
SELECT 1 AS x
INTERSECT
SELECT 1 AS x;
-- 1
```

```sql
SELECT 1 AS x
EXCEPT
SELECT 1 AS x;
-- No rows.
```

These operators share the same column-structure compatibility requirements, but serve different purposes. `UNION` is **not** a relational join by key, and `UNION ALL` **does not mean** selecting only rows present in both sources.

### 16.1. Parentheses and association order

When mixing multiple operators, use **parentheses** to express grouping clearly:

```sql
(
    SELECT customer_id FROM demo_web_orders
    UNION
    SELECT customer_id FROM demo_store_orders
)
INTERSECT
SELECT customer_id FROM demo_web_orders;
```

In many dialects, `INTERSECT` has different precedence from `UNION`/`EXCEPT`; therefore, do not rely on memorizing precedence for complex queries. Writing parentheses makes it explicit which sets are unioned, intersected, or subtracted.

### 16.2. Combining UNION and UNION ALL in the same statement

```sql
SELECT 1 AS x
UNION ALL
SELECT 1 AS x
UNION
SELECT 2 AS x;
```

The result depends on **grouping structure and the `DISTINCT` rule at the `UNION` position**; when you need to preserve multiplicity in one part while deduplicating another, split into CTEs or use parentheses to express the exact intent.

**Never assume having `UNION ALL` in one segment keeps the whole final query undeduplicated**, or that having `UNION` in one segment deduplicates every subsequent operation — each operator applies to the inputs defined by the syntax.

## 17. Performance: why does UNION ALL usually do less work than UNION?

Semantically, `UNION ALL` can **append** rows from its branches without checking which rows are duplicates. `UNION` must perform an additional **deduplication step** over the output columns, usually via one of these mechanisms:

- Sorting (*Sort*) rows and removing adjacent duplicates;
- Hashing (*Hash*) row keys to track distinct values;
- Other optimizer plan transformations, depending on data and DBMS.

For large datasets or wide rows, duplicate checking can require extra CPU, memory, sort/hash operations, and temporary disk spill when memory is exhausted.

**Do not conclude `UNION ALL` is always faster in every specific query.** Optimizers have many rewrite strategies, and total runtime also depends on sources, `JOIN`s, `WHERE` filters, row counts, indexes, and data transfer. However, if business logic **requires keeping all rows**, adding `UNION DISTINCT` is semantically unhelpful and can introduce overhead.

### 17.1. Reading EXPLAIN in PostgreSQL

```sql
EXPLAIN
SELECT order_date, amount, status
FROM demo_web_orders
UNION ALL
SELECT order_date, amount, status
FROM demo_store_orders;
```

```sql
EXPLAIN
SELECT order_date, amount, status
FROM demo_web_orders
UNION
SELECT order_date, amount, status
FROM demo_store_orders;
```

In PostgreSQL, you may see an **Append** plan for `UNION ALL`, while `UNION` may add **HashAggregate** or **Sort/Unique** for deduplication. Exact plans vary by version, row counts, column types, and cost estimates; you will not always see those exact node names.

When you want to measure `SELECT` execution:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    'WEB'::TEXT AS source_system,
    web_order_id AS source_order_id,
    amount
FROM demo_web_orders
UNION ALL
SELECT
    'STORE'::TEXT,
    store_order_id,
    amount
FROM demo_store_orders;
```

`EXPLAIN ANALYZE` **actually executes the `SELECT` query** and reports row counts, timings, and buffers; measure on representative data. Two sample tables with only a few rows are insufficient to draw performance conclusions for tens of millions of transactions.

### 17.2. Selecting the right columns reduces deduplication cost

If `UNION` must compare every output column, carrying large JSON or huge text columns can increase cost, or certain types may not support the equality comparison needed for deduplication. Never use `SELECT *` just to “include everything”; select only the columns required by the contract.

However, **dropping columns can alter `UNION`'s meaning**: with fewer columns, more rows become identical and get eliminated. If KPIs require transaction-level records, preserve **proper identifiers** or use `UNION ALL` and deduplicate by key.

### 17.3. Indexes do not replace business rules

An index on `order_date` can speed up branch filtering and sorting; an index on ID helps trace source records. But an index **does not make `UNION` magically know** whether two orders with the same amount are the same transaction. Deduplication choices belong to **output semantics**, not index tuning.

## 18. Syntax comparison across DBMSs

`UNION` and `UNION ALL` are ubiquitous in SQL, though type names, row-limiting syntax, and some `ORDER BY` rules differ:

| DBMS | Combining | Dialect-specific syntax notes |
| --- | --- | --- |
| **PostgreSQL** | `UNION`, `UNION ALL` | Supports `::type`, `LIMIT`/`FETCH`; trailing `ORDER BY` restricts arbitrary expressions directly after set op |
| **MySQL** | `UNION`, `UNION ALL` | Commonly uses `LIMIT`; supports `UNION DISTINCT`; watch column names, inferred types, and collation |
| **SQL Server** | `UNION`, `UNION ALL` | Uses `CAST`/`CONVERT`, `TOP` or `OFFSET ... FETCH` with `ORDER BY`; does not use `LIMIT` like PostgreSQL |
| **Oracle Database** | `UNION`, `UNION ALL` | Uses `NUMBER`, `VARCHAR2`, `DATE`; row-limiting via `FETCH FIRST` in supported versions; type-group coercion has strict rules |
| **SQLite** | `UNION`, `UNION ALL` | Dynamic typing; still requires matching column counts; comparison/affinity rules have quirks |

SQL Server example:

```sql
SELECT
    CAST('WEB' AS VARCHAR(10)) AS source_system,
    web_order_id AS source_order_id,
    order_date,
    amount
FROM dbo.web_orders

UNION ALL

SELECT
    CAST('STORE' AS VARCHAR(10)),
    store_order_id,
    order_date,
    amount
FROM dbo.store_orders

ORDER BY order_date DESC, source_system, source_order_id DESC;
```

`dbo.web_orders` and `dbo.store_orders` are **hypothetical SQL Server tables**, not the PostgreSQL temporary tables from Section 2. The `CAST` for source labels, aliases, and `ORDER BY` syntax fits T-SQL in this case.

Oracle example:

```sql
SELECT 'WEB' AS source_system,
       web_order_id AS source_order_id,
       order_date,
       amount
FROM web_orders
UNION ALL
SELECT 'STORE',
       store_order_id,
       order_date,
       amount
FROM store_orders
ORDER BY order_date DESC, source_system, source_order_id DESC;
```

To run the Oracle example, the corresponding tables and column types must be created in Oracle. When migrating across systems, verify **whether `DATE` includes time, timezones, numeric types, and string/`NULL` rules**, rather than merely renaming tables.

### 18.1. Row limits at the end of UNION across systems

If you want 10 rows after combining and sorting:

- PostgreSQL/MySQL/SQLite typically use `ORDER BY ... LIMIT 10`.
- Modern Oracle can use `ORDER BY ... FETCH FIRST 10 ROWS ONLY`.
- SQL Server typically uses `ORDER BY ... OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY`, or structures the query appropriately with `TOP (10)`.

`TOP (10)` cannot simply be appended to the **outermost** `UNION` in every T-SQL form; if you need `TOP` over the entire combined result, wrap the `UNION` in a CTE or derived table and put `SELECT TOP` on the outside for clarity. Similarly, when each branch needs its own limit, check the target DBMS's parenthesis and subquery rules.

### 18.2. Type compatibility differs across DBMSs

PostgreSQL, SQL Server, Oracle, MySQL, and SQLite have varying degrees of implicit type coercion. Some `UNION` operations between text and numeric types may be rejected by one system yet inferred by another. When data involves **identifiers, currency, dates, and statuses**, explicit `CAST` in each branch helps avoid subtle discrepancies, though you still need to check for **actual convertibility and potential data loss**.

## 19. Data and security risks when combining multiple sources

Because `UNION` brings data from multiple sources into a single result set, applications must maintain consistent security and semantic rules:

1. **Access scope:** every branch must filter by the required access permissions/tenant. A `UNION ALL` where one branch includes a tenant filter and another omits it can leak data.
2. **Source identification:** include `source_system`, `tenant_id` where applicable, and `source_record_id` to prevent colliding IDs across systems.
3. **Currencies and units:** never add VND and USD, or dollars and cents, without explicit conversion rules and exchange rate timestamps.
4. **Business statuses:** PAID, COMPLETED, SETTLED, and REFUNDED may not be equivalent; standardize before aggregating KPIs.
5. **NULLs or missing columns:** supply typed `NULL`s, distinguishing not applicable from unknown and from zero.
6. **Sync-induced duplicates:** if the same transaction arrives via two pipelines, base your deduplication policy on **source key and version**, not on all columns happening to match.

### 19.1. Per-branch authorization pattern

```sql
-- Illustration: assuming both tables contain tenant_id.
SELECT
    'WEB' AS source_system,
    web_order_id AS source_order_id,
    tenant_id,
    amount
FROM web_orders
WHERE tenant_id = :authorized_tenant_id

UNION ALL

SELECT
    'STORE',
    store_order_id,
    tenant_id,
    amount
FROM store_orders
WHERE tenant_id = :authorized_tenant_id;
```

Table names and the `:authorized_tenant_id` placeholder are **illustrative SQL patterns only**; actual parameter syntax depends on the driver/ORM/DBMS. Tenant filtering must be enforced server-side alongside proper authorization controls, not merely trusting a client-supplied `tenant_id`.

**`UNION` is not an authorization mechanism.** It merely combines the data returned by the queries as written. Ensure each branch retrieves only the rows the caller is permitted to see.

## 20. Common mistakes when using UNION and UNION ALL

| Misconception or mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| `UNION` and `UNION ALL` return the same row count | `UNION` removes duplicates; `ALL` keeps every occurrence | Determine whether deduplication is genuinely needed |
| `UNION` deduplicates by source `PRIMARY KEY` | `UNION` does not inspect keys; it compares **all output columns** | Preserve source keys, or deduplicate explicitly by business key |
| Two orders with the same amount/date are one order | Two independent transactions can have identical display fields | Keep source and transaction identifiers |
| `UNION` always keeps one order ID across two separate systems | IDs can collide across sources | Use a composite key `(source, source_id)` |
| `UNION ALL` removes transactions ingested twice during sync | `ALL` keeps all rows and multiplicities | Deduplicate by origin key and version rules |
| Having the same column **names** in both branches is enough | Matching is **by position**; count and types must be compatible | List columns in the exact same order in every branch |
| `SELECT *` is always fine when two tables look similar | Schema changes or differing column order can break/corrupt | Select columns explicitly |
| A `UNION` of `DATE` and `NUMERIC` just needs both cast to `TEXT` | Can destroy column semantics | Design a semantically coherent output schema |
| Aliases in the second branch rename the final columns | Output names usually come from the first branch | Define consistent aliases in the first `SELECT` |
| `UNION` automatically sorts rows or keeps branch A before B | No ordering guarantee without a trailing `ORDER BY` | Use explicit `ORDER BY` with deterministic tie-breakers |
| `LIMIT 5` after `UNION` takes 5 from each source | It limits the final combined result to 5 | Limit individual branches in subqueries/parentheses when needed |
| `UNION` treats `NULL` like `NULL = NULL` in `WHERE` | Set operation deduplication has its own `NULL` rule | Verify multiplicities and `NULL`s with concrete examples |
| Using `UNION` on KPIs “to keep it clean” | Can drop valid transactions and understate totals | Usually use `UNION ALL` for independent events |
| `UNION ALL` must be slower because it returns more rows | `UNION`'s `DISTINCT` step can incur sort/hash cost; measure first | Pick the right semantics, use `EXPLAIN` when tuning |
| Using `UNION` alone to fix duplicate `order_id` imports | Same `order_id` with different `status` still keeps multiple versions | Use `ROW_NUMBER`/`DISTINCT ON` by key and ordering |
| Filtering `tenant_id` in only one branch is enough | The other branch can still leak data | Enforce authorization filters on every source |

## 21. Practice exercises

Use the two temporary tables `demo_web_orders` and `demo_store_orders` from Section 2. **Predict the row count and total amount before running each query.**

### Exercise 1 — Basic UNION ALL

Write an SQL query combining PAID orders from both channels, returning only `order_date`, `amount`, and `status` via `UNION ALL`. Sort by date ascending and amount ascending. How many rows are returned? Which values appear twice?

Hint: **6 rows**; `(09-01, 120, PAID)` and `(09-02, 80, PAID)` appear twice.

### Exercise 2 — Switch to UNION

Replace `UNION ALL` in Exercise 1 with `UNION`. How many rows are returned and what is the total `amount`? Why is **4 rows, 520.00** not the actual order count/revenue across both channels?

### Exercise 3 — Add the customer_id column

Add `customer_id` to both branches of the `UNION` query from Exercise 2. Which pairs of rows remain identical or become distinct? Why does the row count increase from **4** to **5**? Explain based on full-column deduplication rules, not source primary keys.

### Exercise 4 — Colliding ID keys across two sources

WEB 101 and STORE 101 share the same ID number. Write a query combining `order_id`, `order_date`, `amount`, and `status` with `UNION` and predict what happens to the two 101 orders. Then add `source_system` with values `'WEB'` and `'STORE'` to preserve both identities.

### Exercise 5 — Define a common output schema

Use `UNION ALL` to produce the following six columns in exact order:

```text
source_system, source_order_id, customer_id, order_date, amount, status
```

Write full aliases in the first branch, match columns in the second branch, and sort by `order_date DESC`, then by source and ID. Why avoid `SELECT *`?

### Exercise 6 — Wrong column order

A developer writes the WEB branch as `(web_order_id, customer_id)` but the STORE branch as `(customer_id, store_order_id)`. Why might the query execute while outputting semantically wrong column data? Fix the ordering and give an example of a bug that could occur at the API layer if left unfixed.

### Exercise 7 — NULL and deduplication

Compare:

```sql
SELECT NULL::TEXT AS note
UNION
SELECT NULL::TEXT AS note;
```

with:

```sql
SELECT NULL::TEXT AS note
UNION ALL
SELECT NULL::TEXT AS note;
```

How do the row counts differ? Why can't you explain `UNION`'s behavior simply by saying `NULL = NULL` returns `TRUE`?

### Exercise 8 — LIMIT after UNION vs. LIMIT per branch

Write a query returning the **3 newest orders system-wide**. Then write another query returning the **2 newest orders per channel**, combining and sorting the result. Why are these two different requirements? Which `ORDER BY` tie-breaker keys should be added to avoid unstable ordering when dates match?

### Exercise 9 — COUNT and SUM after UNION ALL

Create a CTE combining both full tables with `UNION ALL` and return `all_orders`, `paid_orders`, and `paid_amount`. The result must be **8, 6, 720.00**. Also write a report with `GROUP BY source_system` to verify WEB = **4/3/320** and STORE = **4/3/400**.

### Exercise 10 — True sync duplicates

An order is ingested from two feeds with the same `(source_system, source_order_id)` but different `updated_at` and `status`. If you only want the latest version, why do neither `UNION` nor `UNION ALL` solve this problem on their own? Design a query using `UNION ALL` first, followed by `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY updated_at DESC, ingestion_id DESC)` filtered by `rn = 1`.

### Exercise 11 — Combining pre-aggregated metrics

Suppose two branches have already computed `paid_count` and `paid_amount`. Write a `UNION ALL` of the two per-source summary rows, then an outer `SELECT` summing those columns. What happens if both sources have identical numbers and you switch to `UNION` **without carrying `source_system`**?

### Exercise 12 — Dialect translation

Write a `UNION ALL` query over an equivalent order schema in PostgreSQL, SQL Server, and Oracle. Compare how source labels are cast, numeric types, and how to limit to at most 10 rows after `ORDER BY`. Why can't you copy PostgreSQL's `LIMIT 10` verbatim into SQL Server?

### Exercise 13 — Authorization problem

An API uses `UNION ALL` over `tenant_web_orders` and `tenant_store_orders`, but only the WEB branch has `WHERE tenant_id = ?`. What could happen? Rewrite the query to enforce the tenant condition in **both branches**, with the parameter supplied by the backend based on user permissions.

### Exercise 14 — Distinguishing UNION and JOIN

To pair `order_id` from orders with `customer_name` from the customers table, which tool is appropriate? To merge order lists from two similarly structured tables, which tool is appropriate? If you `JOIN` one order with three line items, how does row multiplicity differ from `UNION ALL`ing three separate events?

## 22. Summary: get the semantics right before optimizing

```text
Source A                 Source B
    |                        |
    +-- Normalize schema ----+
            |
            v
   Same column count, same order,
   same meaning and compatible types
            |
            v
  Does the goal require keeping all records?
            |
            +---- YES ---> UNION ALL
            |              |
            |              +-- Keep source + source_id
            |              +-- GROUP BY/SUM/COUNT at proper grain
            |
            +---- NO  ---> Clearly define "duplicate"
                           |
                           +-- Duplicate across all output columns?
                           |        -> UNION
                           |
                           +-- Duplicate by key, multiple versions?
                                    -> UNION ALL then
                                       ROW_NUMBER/dedup logic
            |
            v
    ORDER BY/LIMIT at the right level,
    per-branch authorization, and
    inspect plans when tuning
```

**`UNION ALL` preserves all rows; `UNION` deduplicates across all output columns.** Neither operator knows on its own whether a row is a legitimate transaction or an accidental duplicate. If your task is to combine independent events or transactions from multiple sources, `UNION ALL` paired with **source identification** is usually the clearest starting point. If your task is to retrieve a set of distinct values, `UNION` may fit; if you want one version per business key, you need a dedicated record-selection step.

When writing SQL, **align column counts, positions, types, and meanings across every branch**, avoid relying on `SELECT *` or implicit ordering, and distinguish row stacking from `JOIN`. Before using results to count or sum money, define whether each row represents **a transaction, a customer, a version, or just a combination of values**. Only when multiplicity and data semantics are right will tuning `UNION` vs. `UNION ALL` yield trustworthy results.
