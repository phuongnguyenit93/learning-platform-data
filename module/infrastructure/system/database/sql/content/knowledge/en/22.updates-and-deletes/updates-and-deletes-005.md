# Conditional DELETE and Checking Affected Rows

Deleting data is one of the SQL operations requiring the strictest control. When running `DELETE`, the database can remove records currently used by applications, trigger foreign key constraints, cascade-delete related rows, or alter report outcomes. A missing `WHERE` clause or a mistyped date comparison operator can delete far more rows than intended.

Therefore, **"Conditional DELETE and checking affected rows"** is not merely memorizing `DELETE FROM ... WHERE ...` syntax. You need to know how to:

- Identify the **exact set of rows** allowed to be deleted by business rules.
- Use `SELECT` to preview and count candidates before acting.
- Test inside a **transaction**, observe which rows are actually deleted, and use `ROLLBACK` when needed.
- Distinguish **rows matching the condition**, **rows directly deleted from the target table**, and **related rows affected via constraints or triggers**.
- Use `RETURNING`, `OUTPUT`, driver-reported affected row counts, or DBMS-specific functions/variables.
- Handle `AND`/`OR`, `NULL`, subqueries, foreign keys, batch deletes, and concurrently modified data.
- Know when to use **hard delete**, **soft delete**, or **not delete at all**.

Main examples run on **PostgreSQL** using reproducible practice data. Later sections compare SQL Server, MySQL, SQLite, and Oracle, since DBMSs do not share identical syntax or row-count reporting mechanisms.

> **Guiding principle:** Run `DELETE` only after clearly confirming the target table, `WHERE` rule, list of keys to be deleted, and verification method. Statements in this lesson are intended for a dedicated practice database, never executed directly against production data.

## 1. How Does Conditional DELETE Work?

Basic syntax:

```sql
DELETE FROM table_name
WHERE condition;
```

SQL evaluates the `WHERE` condition against rows of the **target table**. Rows where the condition evaluates to `TRUE` are selected for deletion; rows yielding `FALSE` or `UNKNOWN` are not selected by that condition. If the table has triggers, foreign keys, or additional rules, execution must also obey those mechanisms.

Example:

```sql
DELETE FROM orders_demo
WHERE status = 'CANCELLED';
```

This statement requests deleting **all orders with status `CANCELLED`** in `orders_demo`, regardless of order date or customer. To delete only orders canceled **before a cutoff date**, add a predicate:

```sql
DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01';
```

Two predicates joined by `AND` mean a row must **simultaneously** have status `CANCELLED` **and** an order date earlier than July 1, 2025 to be selected.

### 1.1. WHERE Defines Deletion Scope

| Statement | Meaning |
|---|---|
| `DELETE FROM orders_demo WHERE order_id = 103` | Deletes order ID 103 if it exists |
| `DELETE FROM orders_demo WHERE customer_id = 2` | Deletes all orders of customer 2 |
| `DELETE FROM orders_demo WHERE status = 'CANCELLED'` | Deletes all canceled orders |
| `DELETE FROM orders_demo WHERE status = 'CANCELLED' AND ordered_on < DATE '2025-07-01'` | Deletes only canceled orders before the cutoff |
| `DELETE FROM orders_demo` | **Deletes all rows** in the table, unless blocked by constraints |

**Warning:** `DELETE FROM orders_demo;` has no `WHERE`. If executed successfully, it deletes every row in the target table. It is **not** equivalent to "nothing to delete." Throughout this lesson, all business deletion examples include explicit predicates.

### 1.2. DELETE Differs from SELECT and UPDATE

- `SELECT` only reads and returns matching rows; it deletes nothing.
- `UPDATE ... SET ... WHERE ...` modifies values of existing rows.
- `DELETE FROM ... WHERE ...` removes matching rows from the table.

Do not use `DELETE` if business requirements only call for hiding records from screens or changing record status. Those cases are often better served by `UPDATE` or **soft delete**, explained later.

## 2. Sample Data Used Throughout

We create three tables:

1. `customers_demo`: customer list.
2. `orders_demo`: orders; this will be the **target table** of the primary `DELETE` examples.
3. `order_notes_demo`: order notes; has an `ON DELETE CASCADE` foreign key to observe cascading deletions.

Structure:

```text
customers_demo
  customer_id (PK)
       |
       | 1 customer - many orders
       v
orders_demo
  order_id (PK)
  customer_id (FK)
       |
       | 1 order - many notes
       v
order_notes_demo
  note_id (PK)
  order_id (FK ON DELETE CASCADE)
```

### 2.1. Creating Tables in PostgreSQL

```sql
CREATE TABLE customers_demo (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE orders_demo (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers_demo(customer_id),
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    ordered_on DATE NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
);

CREATE TABLE order_notes_demo (
    note_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES orders_demo(order_id)
        ON DELETE CASCADE,
    note_text TEXT NOT NULL
);
```

`PRIMARY KEY`, `NOT NULL`, and `CHECK` constraints give the sample data clear identifying keys and valid statuses. `order_notes_demo.order_id` references `orders_demo.order_id`: when an order is successfully deleted, PostgreSQL automatically deletes notes referencing that order due to `ON DELETE CASCADE`.

**Important:** not every foreign key has `ON DELETE CASCADE`. With `RESTRICT` or `NO ACTION`, deleting a parent row while child rows still reference it will be rejected. We compare these in section 9.

### 2.2. Loading Customers

```sql
INSERT INTO customers_demo (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung'),
    (5, 'Em');
```

### 2.3. Loading Orders

```sql
INSERT INTO orders_demo
    (order_id, customer_id, status, ordered_on, amount)
VALUES
    (101, 1, 'NEW',       DATE '2025-06-01', 100.00),
    (102, 1, 'PAID',      DATE '2025-06-02', 120.00),
    (103, 2, 'CANCELLED', DATE '2025-01-05',  80.00),
    (104, 2, 'CANCELLED', DATE '2025-06-25',  70.00),
    (105, 3, 'CANCELLED', DATE '2025-07-01',  50.00),
    (106, 3, 'PAID',      DATE '2025-05-10', 200.00),
    (107, 4, 'NEW',       DATE '2025-06-15',  90.00),
    (108, 4, 'CANCELLED', DATE '2025-03-01',  30.00),
    (109, 5, 'CANCELLED', DATE '2025-06-30',  40.00),
    (110, 5, 'CANCELLED', DATE '2025-04-12',  60.00),
    (111, 2, 'NEW',       DATE '2025-08-01', 110.00),
    (112, 4, 'CANCELLED', DATE '2025-01-15',  20.00);
```

### 2.4. Loading Notes

```sql
INSERT INTO order_notes_demo (note_id, order_id, note_text)
VALUES
    (301, 103, 'Customer requested cancellation'),
    (302, 103, 'Cancellation confirmed'),
    (303, 110, 'Cancelled before packing'),
    (304, 105, 'Cancelled on cutoff date');
```

### 2.5. Inspecting Source Data

| order_id | customer_id | status | ordered_on | amount | Note Count |
|---:|---:|---|---|---:|---:|
| 101 | 1 | NEW | 2025-06-01 | 100.00 | 0 |
| 102 | 1 | PAID | 2025-06-02 | 120.00 | 0 |
| 103 | 2 | CANCELLED | 2025-01-05 | 80.00 | 2 |
| 104 | 2 | CANCELLED | 2025-06-25 | 70.00 | 0 |
| 105 | 3 | CANCELLED | 2025-07-01 | 50.00 | 1 |
| 106 | 3 | PAID | 2025-05-10 | 200.00 | 0 |
| 107 | 4 | NEW | 2025-06-15 | 90.00 | 0 |
| 108 | 4 | CANCELLED | 2025-03-01 | 30.00 | 0 |
| 109 | 5 | CANCELLED | 2025-06-30 | 40.00 | 0 |
| 110 | 5 | CANCELLED | 2025-04-12 | 60.00 | 1 |
| 111 | 2 | NEW | 2025-08-01 | 110.00 | 0 |
| 112 | 4 | CANCELLED | 2025-01-15 | 20.00 | 0 |

Initial totals:

- `orders_demo` has **12 rows**.
- `order_notes_demo` has **4 rows**.
- There are **7 `CANCELLED` orders**: 103, 104, 105, 108, 109, 110, 112.
- Among them, **6 orders were canceled before 2025-07-01**: **103, 104, 108, 109, 110, 112**.
- Order **105** was canceled **on 2025-07-01 itself**, so it does not match `ordered_on < DATE '2025-07-01'`.
- Orders 103 and 110 have **3 notes** total, which will be cascade-deleted if both parent orders are deleted.

These numbers serve as **expected practice outcomes**, helping verify affected row counts and identities after `DELETE`.

## 3. Conditional DELETE Patterns with WHERE

Suppose the illustrative policy is:

> Delete only canceled orders placed **before 2025-07-01**; keep all other orders.

Statement:

```sql
DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01';
```

In the sample data, **6 orders match**: 103, 104, 108, 109, 110, 112.

### 3.1. Reading the Condition Piece by Piece

```sql
WHERE status = 'CANCELLED'
```

keeps only canceled orders. In the initial data, there are 7 orders.

```sql
AND ordered_on < DATE '2025-07-01'
```

keeps orders strictly before the cutoff date, excluding order 105 on the boundary date. The final set has 6.

### 3.2. `<` Differs from `<=`

Compare:

| Date Condition | Order 105 on 2025-07-01 | `CANCELLED` Orders Selected |
|---|---|---:|
| `ordered_on < DATE '2025-07-01'` | No | 6 |
| `ordered_on <= DATE '2025-07-01'` | Yes | 7 |

A single `=` character changes deletion scope. When specifying date cutoffs, state explicitly whether the policy means **"before,"** **"through end of day,"** or **"from date."**

If the column stores **date and time** (e.g., `TIMESTAMP`), deleting everything **before July** should normally use the range:

```sql
WHERE ordered_at < TIMESTAMP '2025-07-01 00:00:00'
```

rather than comparing equal to a single date or relying on `23:59:59`, which can miss fractional seconds. In multi-timezone systems, define cutoff instants in the business timezone.

### 3.3. AND and OR Require Parentheses

Suppose you want to delete **orders canceled before July** OR **specific order 111**:

```sql
WHERE
    (
        status = 'CANCELLED'
        AND ordered_on < DATE '2025-07-01'
    )
    OR order_id = 111
```

Result is the 6 old canceled orders **plus 111**, totaling 7. If you write:

```sql
WHERE
    status = 'CANCELLED'
    AND (
        ordered_on < DATE '2025-07-01'
        OR order_id = 111
    )
```

then order 111 is still **not** selected because its status is `NEW`, not `CANCELLED`. The result drops back to 6 orders.

SQL evaluates `AND` before `OR` when parentheses are omitted. For delete operations, always use **parentheses to state intent explicitly** rather than forcing maintainers to infer precedence.

### 3.4. Key-Based Conditions Provide Tight Isolation

When you know the exact record ID to delete:

```sql
DELETE FROM orders_demo
WHERE order_id = 103;
```

Because `order_id` is the primary key, this deletes **at most one row from `orders_demo`**. If ID 103 does not exist, it deletes 0 rows.

Filtering by primary key is usually safer than a broad predicate, yet you must still verify **the ID belongs to the right business entity** and isn't mixed up between test and production environments.

## 4. Previewing the Exact Row Set Before DELETE

Before deleting, replace **only the command verb** with `SELECT` while keeping the exact business predicate.

### 4.1. Listing Rows Expected to Be Deleted

```sql
SELECT
    order_id,
    customer_id,
    status,
    ordered_on,
    amount
FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01'
ORDER BY ordered_on, order_id;
```

Result:

| order_id | customer_id | status | ordered_on |
|---:|---:|---|---|
| 103 | 2 | CANCELLED | 2025-01-05 |
| 112 | 4 | CANCELLED | 2025-01-15 |
| 108 | 4 | CANCELLED | 2025-03-01 |
| 110 | 5 | CANCELLED | 2025-04-12 |
| 104 | 2 | CANCELLED | 2025-06-25 |
| 109 | 5 | CANCELLED | 2025-06-30 |

Inspect the list of **primary keys**, not just the count. A condition can accidentally pick **6 wrong rows** while still matching the expected count. An ID list catches scope bugs.

### 4.2. Counting Before Deleting

```sql
SELECT COUNT(*) AS candidate_count
FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01';
-- 6
```

`COUNT(*)` is the **candidate count at the moment the query reads**. No rows have been deleted yet because this is only a `SELECT`.

### 4.3. Do Not Treat a Preview SELECT as an Absolute Guarantee

If another session is inserting, updating, or deleting orders, the candidate set can **change between the preview and the `DELETE`**. In PostgreSQL under the common `READ COMMITTED` isolation level, two separate statements see different snapshots.

Therefore, a sound workflow includes:

1. Use `SELECT` to verify the condition and candidate set.
2. Use a **transaction** for risky deletions.
3. Check the **actual outcome of `DELETE`**, not just the earlier `SELECT` count.
4. When business rules demand deleting **an exact confirmed set of keys**, use an appropriate locking/snapshot strategy or locked candidate key list, and test under realistic concurrency.

## 5. Safe Practice Using BEGIN, RETURNING, and ROLLBACK

PostgreSQL supports explicit transactions:

```sql
BEGIN;

-- SELECT, DELETE, SELECT to observe inside the same transaction.

ROLLBACK;
```

When `ROLLBACK` runs before `COMMIT`, the transaction's data changes are undone. This lets you test deletions on sample data and return it to its initial state.

### 5.1. Deleting and Returning Deleted Rows

```sql
BEGIN;

DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01'
RETURNING
    order_id,
    customer_id,
    status,
    ordered_on,
    amount;

ROLLBACK;
```

PostgreSQL's `RETURNING` returns **the target-table rows that were actually deleted**. In this example it returns **6 rows**, with IDs **103, 104, 108, 109, 110, 112**.

The returned columns hold the deleted rows' values, helpful for inspecting IDs and fields right as rows leave the table. **Do not assume `RETURNING` row order**: if you need output sorted by date or ID, sort in the application or wrap it in a CTE and `ORDER BY` the outer result.

In `psql` or similar SQL tools, PostgreSQL also displays a command tag like:

```text
DELETE 6
```

The 6 here is the **number of rows directly deleted from `orders_demo`** reported by `DELETE`. Notes cascade-deleted by `ON DELETE CASCADE` **do not increase this count to 9**.

### 5.2. Observing Remaining Rows Inside the Same Transaction

```sql
BEGIN;

SELECT COUNT(*) AS orders_before
FROM orders_demo;
-- 12

DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01'
RETURNING order_id;
-- 6 IDs

SELECT COUNT(*) AS orders_after
FROM orders_demo;
-- 6

SELECT COUNT(*) AS notes_after
FROM order_notes_demo;
-- 1

ROLLBACK;
```

Inside the transaction, after deletion succeeds:

- Orders drop from **12** to **6 rows**.
- Notes drop from **4** to **1 row**: note 304 on order 105, because order 105 was not deleted.
- Notes 301 and 302 on order 103 and note 303 on order 110 were deleted **via `ON DELETE CASCADE`**.
- After `ROLLBACK`, orders and notes return to **12 and 4 rows**.

This lets you observe real impact without persisting changes.

**Note:** Never run `COMMIT` if you only meant to test `DELETE` and restore afterward. Once a transaction commits, a subsequent `ROLLBACK` **does not undo** the completed transaction. Recovery then depends on backups, history/temporal tables, or pre-planned restore mechanisms.

### 5.3. BEGIN/ROLLBACK Provides Control, Not Validation of Intent

A transaction does not know whether business logic is right or wrong. If `DELETE` targets the wrong 6 rows and you `COMMIT`, transaction atomicity does not make the outcome correct. You must still verify the deleted keys and returned results before deciding to commit.

Additionally, not every action outside the database is undone by rollback: for example, notifications sent via API, files deleted externally, or non-transactional side effects of an integration. Cross-system workflows require dedicated coordination mechanisms.

## 6. Checking Deleted Row Counts Directly in SQL

### 6.1. Using a CTE Containing DELETE ... RETURNING in PostgreSQL

Sometimes you just need a count or want to summarize deleted rows. PostgreSQL lets you place `DELETE ... RETURNING` inside a **data-modifying CTE**:

```sql
BEGIN;

WITH deleted_orders AS (
    DELETE FROM orders_demo
    WHERE status = 'CANCELLED'
      AND ordered_on < DATE '2025-07-01'
    RETURNING order_id, customer_id, amount
)
SELECT
    COUNT(*) AS deleted_count,
    COALESCE(SUM(amount), 0) AS deleted_amount_total
FROM deleted_orders;

ROLLBACK;
```

Result:

| deleted_count | deleted_amount_total |
|---:|---:|
| 6 | 300.00 |

The sum 300 equals 80 + 70 + 30 + 40 + 60 + 20. In this example `deleted_orders` **is not read-only**: the CTE actually executes `DELETE` and passes the deleted rows via `RETURNING` to the outer `SELECT`.

**Do not port this pattern verbatim to every DBMS.** PostgreSQL supports data-modifying CTEs, whereas SQL Server, MySQL, SQLite, and Oracle have different restrictions/syntax and may not allow `WITH deleted AS (DELETE ... RETURNING ...) SELECT ...`.

### 6.2. Using RETURNING to Check Identities, Not Just Counts

Getting the right count **is not enough** for critical deletions. You may need the list:

```sql
BEGIN;

WITH deleted_orders AS (
    DELETE FROM orders_demo
    WHERE status = 'CANCELLED'
      AND ordered_on < DATE '2025-07-01'
    RETURNING order_id, ordered_on
)
SELECT order_id, ordered_on
FROM deleted_orders
ORDER BY ordered_on, order_id;

ROLLBACK;
```

The sorted result is **103, 112, 108, 110, 104, 109**, matching the preview query. Comparing actually deleted IDs against expected IDs catches shifting conditions or concurrent changes between steps.

### 6.3. Affected Row Count as a Business Signal

Suppose the application needs to **delete exactly one order**:

```sql
DELETE FROM orders_demo
WHERE order_id = 103
  AND status = 'CANCELLED';
```

Three outcomes deserve distinction:

| Target Rows Deleted | Possible Meaning |
|---:|---|
| 1 | Matched the condition and successfully deleted one order |
| 0 | ID does not exist, status is no longer `CANCELLED`, or a rule/trigger affected the outcome |
| Greater than 1 | Impossible with primary key `order_id` in the sample table; if a query uses a non-unique key, re-check immediately |

**0** is not necessarily a SQL error. A valid `DELETE` can delete 0 rows. For "delete if still present," 0 may be acceptable. For "must delete exactly one record," 0 must be handled as a **conflict / state change** or not-found error.

### 6.4. Do Not Rely Solely on Subtracting Before and After COUNTs

In the practice transaction, `COUNT(*)` went from 12 to 6, showing a difference of 6. Under concurrent access, however, other sessions can insert or delete rows in the table. The difference `COUNT(before) - COUNT(after)` does not necessarily equal the number of rows **your `DELETE` directly removed**.

To measure the impact of **one statement**, rely on the count reported by the statement/driver or `RETURNING`/`OUTPUT`. When identities matter, record the deleted keys. Querying total table counts before and after is only a supplementary observation.

## 7. Conditional Deletion Involving Other Tables

Many deletion rules depend on **related tables**. For example, delete only old `CANCELLED` orders **that have no notes**, or delete only notes belonging to orders canceled before a cutoff.

### 7.1. DELETE with EXISTS

Suppose you need to delete **notes of orders canceled before July**, without deleting the orders themselves:

```sql
BEGIN;

DELETE FROM order_notes_demo AS n
WHERE EXISTS (
    SELECT 1
    FROM orders_demo AS o
    WHERE o.order_id = n.order_id
      AND o.status = 'CANCELLED'
      AND o.ordered_on < DATE '2025-07-01'
)
RETURNING n.note_id, n.order_id;

ROLLBACK;
```

Result is **3 notes**: 301, 302, 303.

For each note row, `EXISTS` asks "is there a related order canceled before the cutoff date?". The statement deletes only from **`order_notes_demo`**, leaving order records intact. If an order has multiple notes, each matching note is its own target row.

### 7.2. DELETE with NOT EXISTS

Another rule: **delete old canceled orders only if they have no related notes**.

```sql
BEGIN;

DELETE FROM orders_demo AS o
WHERE o.status = 'CANCELLED'
  AND o.ordered_on < DATE '2025-07-01'
  AND NOT EXISTS (
      SELECT 1
      FROM order_notes_demo AS n
      WHERE n.order_id = o.order_id
  )
RETURNING o.order_id;

ROLLBACK;
```

Result is **4 orders**: **104, 108, 109, 112**. Orders 103 and 110 are excluded because they have notes. Order 105 fails the date predicate.

This is a **different business rule** from deleting 6 orders in section 3; never treat it as merely "an alternative syntax" for the same operation.

**`NOT IN` trap:** if a subquery in `NOT IN` returns any `NULL` value, the negated condition evaluates to `UNKNOWN` and skips rows you expected to find. Correlated `NOT EXISTS` expresses missing related rows directly and makes `NULL` semantics easier to control.

### 7.3. PostgreSQL DELETE ... USING

PostgreSQL lets you reference another source table via `USING`. Example deleting notes of old `CANCELLED` orders:

```sql
BEGIN;

DELETE FROM order_notes_demo AS n
USING orders_demo AS o
WHERE o.order_id = n.order_id
  AND o.status = 'CANCELLED'
  AND o.ordered_on < DATE '2025-07-01'
RETURNING n.note_id, n.order_id;

ROLLBACK;
```

Result is still **3 notes** (301, 302, 303).

Do not misread `USING orders_demo AS o` as deleting `orders_demo` too. The target table sits immediately after `DELETE FROM`—here, `order_notes_demo AS n`. `orders_demo` merely supplies join predicates.

### 7.4. One Target Row Matching Multiple Source Rows Still Counts Once

Suppose we delete **old canceled orders that have at least one note**:

```sql
BEGIN;

DELETE FROM orders_demo AS o
USING order_notes_demo AS n
WHERE n.order_id = o.order_id
  AND o.status = 'CANCELLED'
  AND o.ordered_on < DATE '2025-07-01'
RETURNING o.order_id;

ROLLBACK;
```

Order 103 has **two notes** (301, 302); order 110 has **one note** (303). Joining creates **three order–note pairs**, yet `DELETE` removes only **the two target orders 103 and 110**. A target row is never deleted multiple times just because it joins with multiple source rows.

Due to `ON DELETE CASCADE`, **three notes** on those two orders are also cascade-deleted. Distinguish carefully:

- **3 joined pairs** in the join logic.
- **2 `orders_demo` rows directly deleted** (count reported by `DELETE`).
- **3 `order_notes_demo` rows deleted via foreign key**.

Never confuse `JOIN` row count with deleted target row count.

### 7.5. DELETE Based on an ID List with IN

When a subquery determines the set of IDs to delete:

```sql
BEGIN;

DELETE FROM orders_demo
WHERE order_id IN (
    SELECT order_id
    FROM orders_demo
    WHERE status = 'CANCELLED'
      AND ordered_on < DATE '2025-07-01'
)
RETURNING order_id;

ROLLBACK;
```

In PostgreSQL this selects the same 6 orders, though looping back through the same table is unnecessary when predicates sit directly on the target table. It illustrates `IN (subquery)` syntax; other DBMSs may restrict **reading and modifying the same table** in a single statement.

In practice, `IN` fits better when the key list comes from **another table or process**. For simple predicates on the target table itself, writing `WHERE status = ... AND ordered_on < ...` directly is clearer.

## 8. NULL and Three-Valued Logic in DELETE

A `WHERE` clause in `DELETE` follows the same three-valued logic as `SELECT`:

- `TRUE`: row is selected for deletion.
- `FALSE`: not selected.
- `UNKNOWN`: also not selected.

For instance, suppose a table has a nullable `cancelled_at` column. The statement:

```sql
DELETE FROM some_table
WHERE cancelled_at < DATE '2025-07-01';
```

**does not delete** rows where `cancelled_at = NULL`, because comparing against `NULL` yields `UNKNOWN`.

If policy genuinely requires deleting rows with unknown dates too, express it explicitly:

```sql
-- Illustrative intent only; think carefully before deleting rows missing dates.
DELETE FROM some_table
WHERE cancelled_at < DATE '2025-07-01'
   OR cancelled_at IS NULL;
```

In many systems, **missing dates** should go to a review queue rather than being auto-deleted. Expanding a predicate with `OR ... IS NULL` is a business decision, not a routine syntax fix.

### 8.1. Use IS NULL, Never = NULL

```sql
-- Wrong intent:
WHERE cancelled_at = NULL

-- Correct for finding missing values:
WHERE cancelled_at IS NULL
```

Never use `= NULL` or `<> NULL` to select rows for deletion.

### 8.2. Status Strings Also Require Exact Data

In the sample table `status` is text constrained to `NEW`, `PAID`, `CANCELLED`. The condition:

```sql
WHERE status = 'CANCELLED'
```

does not automatically match `'cancelled'`, `' CANCELLED '`, or other status codes across all DBMSs. Matching depends on data, collation, and normalization rules. If staging tables have unnormalized statuses, detect and clean them systematically instead of loosely widening delete predicates.

### 8.3. NOT IN and NULL Values in the Subquery

```sql
-- Pattern that can fail when the subquery returns NULL:
WHERE order_id NOT IN (
    SELECT maybe_order_id
    FROM another_table
)
```

A single `NULL` in the subquery can turn `NOT IN` into `UNKNOWN` even when an ID matches none of the known values. For "no related row exists," write:

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM another_table AS x
    WHERE x.maybe_order_id = orders_demo.order_id
)
```

**However,** `NOT EXISTS` is right only when "no matching row exists" is genuinely the authorized delete rule. Never mechanically swap `NOT IN` in a risky delete without verifying data and key semantics.

## 9. Foreign Keys, ON DELETE CASCADE, and Indirect Row Counts

Foreign key constraints can determine whether a `DELETE` succeeds or fails, and can propagate effects across multiple tables.

### 9.1. Common Foreign Key Behaviors

| Child Table Foreign Key Action | Effect When Deleting Parent Row |
|---|---|
| `ON DELETE CASCADE` | Automatically deletes child rows referencing the parent |
| `ON DELETE SET NULL` | Sets child foreign key column to `NULL` if column nullability allows |
| `ON DELETE RESTRICT` | Rejects parent deletion if referencing children exist |
| `ON DELETE NO ACTION` | Checks constraint per DBMS rules; in some engines, checks can be deferred if declared appropriately |
| `ON DELETE SET DEFAULT` | Resets foreign key to default value if schema and constraints allow |

Never assume foreign keys default to `CASCADE`. The `order_notes_demo` table in this lesson **explicitly** declared `ON DELETE CASCADE`.

### 9.2. A Single DELETE Can Affect Multiple Tables

Consider the statement deleting 6 old orders:

```sql
DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01';
```

On the initial data:

| Table | Rows Before | Rows After | Reduction |
|---|---:|---:|---:|
| `orders_demo` | 12 | 6 | 6 |
| `order_notes_demo` | 4 | 1 | 3 |

**The statement reports 6 rows directly deleted from the orders table**, not 9, because the three notes are cascading side effects of the foreign key. The "affected rows" count shown in a SQL tool is **not always the total change across the entire system**.

Beyond foreign keys, there may also be:

- **Triggers** writing audit logs, deleting, or updating other tables.
- **Security/permission policies** restricting operations.
- **Partitioning** or specialized storage behavior.
- **Related records in external systems** that the database does not automatically track or protect.

In production systems, map out all table relationships before deleting.

### 9.3. When Foreign Keys Block Deletion

If `order_notes_demo.order_id` were configured as `ON DELETE RESTRICT`, attempting to delete order 103 while notes exist would raise a **foreign key constraint error** and abort the operation. Never blindly drop constraints or wipe child rows just to force `DELETE` through.

Clarify the business rule: should notes be deleted, must history be preserved, or should the order simply transition to `ARCHIVED`? Foreign keys are protecting referential integrity.

## 10. Checking Affected Rows from an Application

Many applications run SQL via drivers. Beyond database `RETURNING`, drivers typically provide an API reporting **rows directly changed by the DML statement**.

### 10.1. JDBC: PreparedStatement.executeUpdate()

Java example using JDBC and a configured `DataSource` (illustrative snippet; connection setup omitted):

```java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public class OrderCleanup {
    public static void deleteOldCancelledOrders(DataSource dataSource)
            throws SQLException {

        String sql = """
            DELETE FROM orders_demo
            WHERE status = ?
              AND ordered_on < ?
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setString(1, "CANCELLED");
                ps.setDate(2, Date.valueOf("2025-07-01"));

                int affectedRows = ps.executeUpdate();

                // Value 6 is only the expectation for the practice dataset.
                if (affectedRows != 6) {
                    throw new IllegalStateException(
                        "Unexpected deleted rows: " + affectedRows
                    );
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                connection.rollback();
                throw error;
            }
        }
    }
}
```

Explanation:

1. `PreparedStatement` binds both filter values as **parameters**, preventing SQL string concatenation and enforcing data types.
2. `executeUpdate()` returns an `int` representing **rows directly affected** by `DELETE` on supporting drivers.
3. The practice scenario expects **6**. If the count differs, the code throws, enters `catch`, and calls `rollback`.
4. Only when there are no errors and the count matches expectations does `commit` run.
5. `try-with-resources` closes the statement and connection afterward.

**Never hardcode `affectedRows == 6` in production systems.** 6 only matches this sample dataset's initial state. In production, expectations might be "at most 100 rows," "exactly 1 row by ID," or the locked key count from a prior step. Rules must come from business requirements.

### 10.2. Why Check affectedRows Before COMMIT?

If more rows were deleted than expected and the app **already committed**, catching the mistake post-commit cannot be fixed by `rollback()`. Checking and deciding **inside the transaction before commit** preserves the ability to abort cleanly.

Remember also: checking count **does not verify row identities**. For strict safeguards, return deleted IDs or reconcile against a confirmed candidate key set.

### 10.3. JDBC and RETURNING Differ from Regular executeUpdate

PostgreSQL:

```sql
DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01'
RETURNING order_id;
```

is a `DELETE` that **returns a row set**. When running via PostgreSQL JDBC, you generally need a `ResultSet`-handling API such as `executeQuery()` or `execute()` suited to `RETURNING` statements, reading through all returned IDs rather than assuming `executeUpdate()` as for non-returning DML. Some drivers reject `executeUpdate()` when SQL returns result rows.

Conceptual example:

```java
String sql = """
    DELETE FROM orders_demo
    WHERE status = ?
      AND ordered_on < ?
    RETURNING order_id
    """;

// Inside an open transaction:
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "CANCELLED");
    ps.setDate(2, Date.valueOf("2025-07-01"));

    int returnedIds = 0;
    try (var rs = ps.executeQuery()) {
        while (rs.next()) {
            int deletedOrderId = rs.getInt("order_id");
            // Record ID to compare against expected set or for auditing.
            returnedIds++;
        }
    }

    // Verify returnedIds, then commit/rollback per application rules.
}
```

This snippet assumes an active `connection` and transaction; it illustrates **reading deleted row IDs**, not a complete application program. Handle transactions and exceptions as in the prior example.

**Do not write logs outside the database expecting rollback to undo them.** If audit logs must be atomic with deletion, store audit records inside the same database transaction or use an equivalently reliable pattern.

## 11. Batch Deletes to Control Row Volume

Deleting huge volumes in one statement creates long transactions, holds locks for extended periods, and generates heavy version-storage overhead. For periodic cleanup of old data, many systems use **batch deletes**.

### 11.1. PostgreSQL Has No Direct DELETE ... LIMIT

Do not write:

```sql
-- Not standard PostgreSQL DELETE syntax:
DELETE FROM orders_demo
WHERE status = 'CANCELLED'
LIMIT 2;
```

Instead, select a **bounded key set** and delete by key:

```sql
BEGIN;

WITH batch AS (
    SELECT order_id
    FROM orders_demo
    WHERE status = 'CANCELLED'
      AND ordered_on < DATE '2025-07-01'
    ORDER BY ordered_on, order_id
    LIMIT 2
)
DELETE FROM orders_demo AS o
USING batch AS b
WHERE o.order_id = b.order_id
RETURNING o.order_id, o.ordered_on;

ROLLBACK;
```

On the sample data, the first batch selects **103 (Jan 05)** and **112 (Jan 15)**, the two oldest canceled orders in the candidate set.

`ORDER BY ordered_on, order_id` inside the CTE determines **which two keys are picked**, not the order PostgreSQL emits `RETURNING` rows. `order_id` breaks ties when two orders share a date.

### 11.2. Row-Locked Deletes in Multi-Worker Environments

PostgreSQL can also use `FOR UPDATE SKIP LOCKED` when multiple workers pull cleanup jobs concurrently:

```sql
BEGIN;

WITH batch AS (
    SELECT order_id
    FROM orders_demo
    WHERE status = 'CANCELLED'
      AND ordered_on < DATE '2025-07-01'
    ORDER BY ordered_on, order_id
    LIMIT 2
    FOR UPDATE SKIP LOCKED
)
DELETE FROM orders_demo AS o
USING batch AS b
WHERE o.order_id = b.order_id
RETURNING o.order_id;

COMMIT;
```

This is an **advanced pattern**. `SKIP LOCKED` skips rows locked by other transactions, fitting certain work-queue scenarios. However, the batch grabbed may **not be strictly the two oldest overall** if leading rows are currently locked. Never apply it mechanically to processes requiring strict global ordering or a complete snapshot.

In production code, each batch needs error handling, row count checks, controlled retries, rate/load throttling, and progress tracking if needed. Running `COMMIT` in the second snippet **persists changes**, so use it only where cleanup is authorized; in practice sessions, swap `COMMIT` for `ROLLBACK`.

### 11.3. Multi-Batch Deletion Is Not a Single Atomic Transaction

If an application commits after each batch, batch 1 remains deleted even if batch 3 fails. That is reasonable for maintenance tasks, but differs from an **"all-or-nothing cleanup"** requirement.

Choose a strategy matching business needs:

- Single transaction: stronger atomicity, though potentially very heavy.
- Per-batch commits: reduces lock duration, requiring resumability and progress checks.
- Partition drop or archive: often ideal when data is partitioned by time and retention policies apply to whole partitions.

Never conflate `DELETE` with `TRUNCATE` or `DROP TABLE`: they differ in scope, `WHERE` support, constraints, and transactional behavior, and are not simple substitutes for conditional deletes.

## 12. Affected Row Counts Across SQL Dialects

**Common semantics:** specify target table and deletion filter, then read how many rows the DML statement directly changed. Syntax for retrieving row lists or counts differs across DBMSs and versions.

### 12.1. PostgreSQL: RETURNING and Command Tag

```sql
BEGIN;

DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01'
RETURNING order_id, status;

ROLLBACK;
```

PostgreSQL returns deleted rows via `RETURNING` and command tag `DELETE 6` on the sample data. Inside **PL/pgSQL** functions/blocks, you can also read the prior SQL statement's row count with `GET DIAGNOSTICS ... = ROW_COUNT`:

```sql
-- Illustrative PL/pgSQL block;
-- wrap in an outer transaction if ROLLBACK is needed.
DO $$
DECLARE
    deleted_count BIGINT;
BEGIN
    DELETE FROM orders_demo
    WHERE status = 'CANCELLED'
      AND ordered_on < DATE '2025-07-01';

    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RAISE NOTICE 'Deleted order rows: %', deleted_count;
END
$$;
```

Running the `DO` block **actually deletes data**. To test without keeping changes, wrap it with `BEGIN;` before and `ROLLBACK;` after on the same connection/transaction. `ROW_COUNT` reads the previous statement's count per PL/pgSQL rules; capture it **immediately after `DELETE`** before another SQL statement overwrites the diagnostic state.

### 12.2. SQL Server: OUTPUT and @@ROWCOUNT

SQL Server uses `OUTPUT deleted.column` to return columns of deleted rows:

```sql
-- SQL Server
BEGIN TRANSACTION;

DELETE o
OUTPUT deleted.order_id, deleted.status
FROM dbo.orders_demo AS o
WHERE o.status = 'CANCELLED'
  AND o.ordered_on < '2025-07-01';

SELECT @@ROWCOUNT AS affected_rows;

ROLLBACK TRANSACTION;
```

`OUTPUT` returns deleted rows. `@@ROWCOUNT` reflects rows affected by the **immediately preceding SQL statement** in that context; read or save it **immediately after `DELETE`**. Running a `SELECT` or other statement beforehand will overwrite it.

Saving the count immediately:

```sql
DELETE FROM dbo.orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < '2025-07-01';

DECLARE @deleted_count INT = @@ROWCOUNT;
SELECT @deleted_count AS affected_rows;
```

The second snippet only illustrates reading the count; it deletes permanently if run outside a test transaction. SQL Server also supports `DELETE ... FROM ... JOIN ...` forms, though syntax differs from PostgreSQL's `DELETE ... USING`.

### 12.3. MySQL: ROW_COUNT() and DELETE ... LIMIT

MySQL uses `ROW_COUNT()` to inspect rows affected by the preceding statement:

```sql
-- MySQL with a transactional engine such as InnoDB
START TRANSACTION;

DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < '2025-07-01';

SELECT ROW_COUNT() AS affected_rows;

ROLLBACK;
```

On equivalent sample data, the expected value is **6**. Call `ROW_COUNT()` **immediately after `DELETE`**; any intervening statement alters the reported value.

MySQL supports `ORDER BY` and `LIMIT` on certain **single-table DELETE** statements:

```sql
-- MySQL: delete at most 2 matching orders
DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < '2025-07-01'
ORDER BY ordered_on, order_id
LIMIT 2;
```

Do not copy `DELETE ... LIMIT` to PostgreSQL because syntax and support differ. MySQL **multi-table** deletes have their own syntax and limitations.

Mainstream MySQL lacks a general `DELETE ... RETURNING` equivalent to PostgreSQL; if deleted IDs are needed, the application must lock/capture the ID list first inside a transaction and verify identities appropriately.

### 12.4. SQLite: RETURNING and changes()

Starting in **3.35.0**, SQLite supports `RETURNING`:

```sql
-- Modern SQLite (RETURNING since 3.35.0)
BEGIN;

DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < '2025-07-01'
RETURNING order_id;

SELECT changes() AS affected_rows;

ROLLBACK;
```

In client drivers/APIs, **consume the entire `RETURNING` result set** before issuing another statement on the same statement/connection per API rules. `changes()` counts rows **directly** modified by the most recent statement on that connection, excluding indirect trigger or foreign-key actions.

SQLite generally requires enabling `PRAGMA foreign_keys = ON` before the transaction for foreign key constraints to be enforced; otherwise, `ON DELETE CASCADE` in the schema **will not execute**. Thus cascaded note counts in SQLite depend on actual connection settings.

### 12.5. Oracle: SQL%ROWCOUNT in PL/SQL

Oracle PL/SQL provides the `SQL%ROWCOUNT` attribute for the number of rows affected by the most recent implicit SQL statement:

```sql
-- Oracle PL/SQL, demonstrating delete and rollback.
BEGIN
    DELETE FROM orders_demo
    WHERE status = 'CANCELLED'
      AND ordered_on < DATE '2025-07-01';

    DBMS_OUTPUT.PUT_LINE(
        'Deleted order rows: ' || SQL%ROWCOUNT
    );

    ROLLBACK;
END;
/
```

In Oracle, `RETURNING ... INTO` retrieves changed row data in appropriate contexts, differing from PostgreSQL's result-set `RETURNING`. When deleting multiple rows and collecting IDs in PL/SQL, you need multi-value collection syntax such as `BULK COLLECT`. Never assume standalone `DELETE ... RETURNING order_id` returns a PostgreSQL-style result set in Oracle.

### 12.6. Quick Comparison Table

| DBMS | View Deleted Row Identities | Read Affected Row Count of DELETE |
|---|---|---|
| PostgreSQL | `DELETE ... RETURNING ...` | Command tag `DELETE n`; in PL/pgSQL use `GET DIAGNOSTICS ... ROW_COUNT` |
| SQL Server | `OUTPUT deleted.col` | `@@ROWCOUNT` immediately after statement |
| MySQL | Usually requires app/transaction key capture and verification | `ROW_COUNT()` immediately after statement |
| SQLite | `RETURNING` since 3.35.0 | `changes()` on connection |
| Oracle | `RETURNING ... INTO` with PL/SQL/API structures | `SQL%ROWCOUNT` in PL/SQL |
| JDBC (supporting drivers) | `ResultSet` when SQL returns rows | `PreparedStatement.executeUpdate()` for non-returning DML |

Distinguish carefully among **direct target rows**, **`RETURNING`/`OUTPUT` result rows**, **cascade-deleted child rows**, and **indirectly impacted business rows**. They can differ even when every mechanism behaves properly.

## 13. Concurrency, Locking, and Before/After Checks

In multi-user environments, a row can transition from `CANCELLED` to another status between read and delete. The `WHERE` predicate during deletion acts as an important guard:

```sql
DELETE FROM orders_demo
WHERE order_id = 103
  AND status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01';
```

If order 103 changed status or its date no longer qualifies by execution time, affected rows become **0**, preventing accidental deletion of a record someone else just updated.

### 13.1. Optimistic Concurrency via Row Count

A common pattern:

1. Application reads a row and its current status.
2. User confirms deletion **provided status hasn't changed**.
3. `DELETE` filters by both key and status/version:

```sql
DELETE FROM orders_demo
WHERE order_id = 103
  AND status = 'CANCELLED';
```

4. If deleted rows equal **1**, the condition held.
5. If deleted rows equal **0**, the application handles not-found or concurrent state change.

Systems with a `row_version` column can also include the read version in `WHERE` to block stale-version deletes. The sample `orders_demo` table **lacks** that column; the example checks status rather than full version locking.

### 13.2. Checking Only Counts Can Miss Identity Shifts

Suppose preview finds 6 orders; then one order stops qualifying while another order starts qualifying. The subsequent `DELETE` still deletes **6 rows**, yet **the ID set differs from the preview**.

Thus when policy demands **the exact confirmed set of keys**, lock and preserve that key set inside a suitable transaction/locking strategy rather than merely checking `COUNT = 6`. `RETURNING order_id` records which rows were actually removed.

### 13.3. Locking Candidates Inside a Transaction When Needed

In PostgreSQL, you can lock previewed rows:

```sql
BEGIN;

SELECT order_id, status, ordered_on
FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01'
ORDER BY ordered_on, order_id
FOR UPDATE;

-- Evaluate the ID set, then execute deletion in the same transaction.
-- DELETE ... WHERE order_id IN (... confirmed keys ...)

ROLLBACK;
```

`FOR UPDATE` protects **already-locked rows** from concurrent modifications per PostgreSQL locking rules. However, it **does not automatically block newly inserted matching rows** or all phantom phenomena across every isolation level. When guaranteeing an invariant candidate set, evaluate isolation levels, key locking, predicate design, and concurrent writers.

Do not hold transactions open while waiting for a user confirmation screen; long-lived locks block other transactions. Confirmation and execution flows must balance consistency with lock duration.

## 14. Hard Delete, Soft Delete, and Data Archiving

`DELETE` performs a **hard delete** from the current table. In many systems, "stop showing this" **does not mean permission to delete permanently**:

- Paid orders may need retention for reconciliation and audits.
- Change history may belong in event/audit tables.
- Systems have data retention schedules and privacy/erasure regulations.
- Records may still be referenced by other tables or integrated services.

### 14.1. Soft Delete via UPDATE

Example on a **hypothetical** schema having a `deleted_at` column:

```sql
-- Illustrative only; sample table orders_demo has no deleted_at column.
UPDATE orders_demo
SET deleted_at = CURRENT_TIMESTAMP
WHERE order_id = 103
  AND deleted_at IS NULL;
```

The record remains in place, and applications apply:

```sql
WHERE deleted_at IS NULL
```

to display only active records. This preserves history, but introduces new requirements: every read query must filter consistently, unique constraints for non-deleted rows need careful design, storage continues growing, and soft delete **does not satisfy legal erasure obligations** when true deletion is mandated.

### 14.2. Archiving Before Deleting

An archiving workflow might:

1. Identify qualifying records.
2. Copy retained data to an archive store per verification rules.
3. Verify counts, keys, and integrity.
4. Delete from the source table within the authorized scope.
5. Log timestamp, actor/job, policy, and outcome.

Never treat `INSERT into archive` followed by `DELETE from source` as atomic **unless both operations sit inside an appropriate transactional mechanism**. For high-volume tables, partition archiving/dropping or asynchronous pipelines may need dedicated design.

## 15. Common Mistakes with DELETE and Affected Row Counts

### Mistake 1 — Forgetting WHERE

`DELETE FROM orders_demo;` tries to wipe every row. This is the most severe scoping mistake. Before executing, verify the statement carries the proper business predicates.

### Mistake 2 — Using <= Instead of <

`ordered_on <= DATE '2025-07-01'` includes order 105 on the cutoff date; `ordered_on < DATE '2025-07-01'` excludes it. Express boundaries accurately.

### Mistake 3 — Using OR Without Parentheses

`status = 'CANCELLED' AND ordered_on < cutoff OR customer_id = 2` can select **all orders of customer 2**, including active ones. Add parentheses and test with `SELECT` first.

### Mistake 4 — Counting Before, Skipping Checks After DELETE

`SELECT COUNT(*) = 6` does not prove the later delete touches 6 rows, especially under concurrent edits. Check the statement's reported count and `RETURNING`/`OUTPUT` when needed.

### Mistake 5 — Right Count, Wrong IDs

Two sets of 6 rows might not contain the same 6 IDs. For risky deletes, inspect **row identities** rather than counts alone.

### Mistake 6 — Confusing DELETE n with Total Cascaded Rows

Deleting 6 old orders may cascade-delete 3 notes; PostgreSQL still reports `DELETE 6` for the orders table. Never assume cascaded child rows are included in the parent delete count.

### Mistake 7 — Assuming a 3-Row JOIN Deletes 3 Orders

Order 103 has two notes and order 110 has one. `DELETE orders USING notes` deletes **2 target orders**, even though the join forms **3 order–note pairs**. Join pair count does not equal deleted target row count.

### Mistake 8 — Assuming DELETE 0 Is Always an Error

`DELETE` affecting 0 rows can be completely valid: rows were already deleted or changed status. Systems must define when 0 is acceptable versus a conflict.

### Mistake 9 — Using = NULL

`WHERE some_col = NULL` never matches missing values. Use `IS NULL`, and decide whether rows with missing values should be deleted or queued for review.

### Mistake 10 — Using NOT IN with a Subquery Containing NULL

`NOT IN` containing `NULL` can evaluate to `UNKNOWN`, failing to delete rows you intended to match. Use `NOT EXISTS` or filter `NULL` out of the subquery once business semantics are clear.

### Mistake 11 — Reading Affected Row Count Too Late

SQL Server's `@@ROWCOUNT` and MySQL's `ROW_COUNT()` must be read **immediately after the target DML statement**, before another statement overwrites them. SQLite's `changes()` also has specific statement/connection scope.

### Mistake 12 — Calling JDBC executeUpdate on a RETURNING Statement

`DELETE ... RETURNING` produces a result set; in PostgreSQL JDBC, use a `ResultSet`-returning API. For non-returning `DELETE`, `executeUpdate()` directly returns the affected row count.

### Mistake 13 — Thinking ROLLBACK Works After COMMIT

Once committed, a later rollback cannot undo the finished transaction. Verify IDs and counts before committing.

### Mistake 14 — Replacing DELETE with TRUNCATE for Speed

`TRUNCATE` operates at the **whole-table or partition level**, lacks a `WHERE` clause, and differs in locking, triggers, foreign keys, identity reset, and transactional behavior depending on DBMS. Never swap them without analyzing scope and impact.

### Mistake 15 — Ignoring Child Tables or Triggers

`ON DELETE CASCADE` can remove additional data; `RESTRICT`/`NO ACTION` can fail the delete. Understand all relationships and triggers before running cleanup.

### Mistake 16 — Hard Deleting When Only Hiding Is Needed

For paid orders or critical history, archiving or soft deleting may be required instead of hard deletion. Choose based on retention policies and regulations.

### Mistake 17 — Batch Deleting Without a Deterministic Key Order

`LIMIT 2` without stable ordering picks arbitrary candidates. Use `ORDER BY` with a tie-breaker key when selecting batches, and manage concurrent writers.

### Mistake 18 — Assuming Every DBMS Shares the Same Syntax

PostgreSQL uses `DELETE ... RETURNING` and `DELETE ... USING`; SQL Server uses `OUTPUT deleted...`; MySQL uses `ROW_COUNT()` and certain forms of `DELETE ... ORDER BY ... LIMIT`; SQLite uses `changes()`; Oracle uses `SQL%ROWCOUNT`. Write for your exact dialect and version.

## 16. Practice Exercises

Exercises below use the dataset from section 2 unless alternate assumptions are stated. **Each exercise is an independent scenario** starting from the initial table state. For `DELETE` commands, wrap practice runs in `BEGIN ... ROLLBACK` so you do not need to reload data between exercises.

### Exercise 1 — Select Exact Delete Candidates

Requirement: find all `CANCELLED` orders before `DATE '2025-07-01'` **without deleting yet**. Write a `SELECT` with `ORDER BY ordered_on, order_id`.

```sql
SELECT order_id, ordered_on
FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01'
ORDER BY ordered_on, order_id;
```

**Answer:** `103, 112, 108, 110, 104, 109` in chronological order; **6 rows** total.

### Exercise 2 — Conditional Delete and RETURNING

Write the delete for Exercise 1's candidate set, returning `order_id` and `status` with `RETURNING`.

```sql
BEGIN;

DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01'
RETURNING order_id, status;

ROLLBACK;
```

**Answer:** deletes **6 order rows** in the transaction; `ROLLBACK` restores them.

### Exercise 3 — Date Comparison Operator

Replace `ordered_on < DATE '2025-07-01'` with `ordered_on <= DATE '2025-07-01'`.

**Answer:** matching `CANCELLED` orders rise from **6 to 7**; order **105** is now included because it lies on the boundary date.

### Exercise 4 — Counting and Checking Before/After in a Transaction

Inside one transaction, run:

```sql
BEGIN;

SELECT COUNT(*) AS before_count FROM orders_demo;

DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < DATE '2025-07-01';

SELECT COUNT(*) AS after_count FROM orders_demo;
SELECT COUNT(*) AS notes_after FROM order_notes_demo;

ROLLBACK;
```

**Answer:** orders drop from **12 to 6**, notes drop from **4 to 1** in the transaction. Why is the deleted orders count 6 rather than 9 even though 3 notes cascaded?

### Exercise 5 — Delete Exactly One Order by ID and Status

```sql
BEGIN;

DELETE FROM orders_demo
WHERE order_id = 103
  AND status = 'CANCELLED'
RETURNING order_id;

ROLLBACK;
```

**Answer:** one order row `103`. Changing it to `order_id = 103 AND status = 'PAID'` deletes **0 rows**.

### Exercise 6 — AND, OR, and Parentheses

Compare two conditions:

```sql
-- A
WHERE status = 'CANCELLED'
  AND (ordered_on < DATE '2025-07-01' OR order_id = 111)

-- B
WHERE (status = 'CANCELLED'
       AND ordered_on < DATE '2025-07-01')
   OR order_id = 111
```

**Answer:** A selects **6 orders**, because 111 is not `CANCELLED`; B selects **7 orders** because it includes ID 111 regardless of status.

### Exercise 7 — Which CANCELLED Orders Does Customer 2 Have?

Write a `DELETE` filtering `customer_id = 2 AND status = 'CANCELLED'`, returning IDs.

**Answer:** orders **103 and 104**, **2 rows** total. Customer 2's order 111 has `status = 'NEW'` and is excluded.

### Exercise 8 — Delete Only Old Orders Without Notes

Use `NOT EXISTS` against `order_notes_demo`:

```sql
BEGIN;

DELETE FROM orders_demo AS o
WHERE o.status = 'CANCELLED'
  AND o.ordered_on < DATE '2025-07-01'
  AND NOT EXISTS (
      SELECT 1
      FROM order_notes_demo AS n
      WHERE n.order_id = o.order_id
  )
RETURNING o.order_id;

ROLLBACK;
```

**Answer:** **104, 108, 109, 112**, **4 orders** total. Orders 103 and 110 have notes, so they fail `NOT EXISTS`.

### Exercise 9 — Delete Notes, Keep Orders

Use `DELETE FROM order_notes_demo` with `EXISTS` or `USING` to delete only notes belonging to `CANCELLED` orders before July.

**Answer:** notes **301, 302, 303** are directly deleted; no orders are deleted from `orders_demo`.

### Exercise 10 — JOIN Row Count Differs from DELETE Row Count

Write:

```sql
BEGIN;

DELETE FROM orders_demo AS o
USING order_notes_demo AS n
WHERE o.order_id = n.order_id
  AND o.status = 'CANCELLED'
  AND o.ordered_on < DATE '2025-07-01'
RETURNING o.order_id;

ROLLBACK;
```

**Answer:** returns **2 orders**: 103 and 110. The join forms 3 order–note pairs, yet each target order row is deleted only once.

### Exercise 11 — Counting with a Data-Modifying CTE

Write `WITH deleted AS (DELETE ... RETURNING amount) SELECT COUNT(*), SUM(amount) FROM deleted` in PostgreSQL.

**Answer:** **deleted_count = 6**, **SUM(amount) = 300.00** on the initial data. The statement actually deletes rows, so wrap it in a rolled-back transaction while practicing.

### Exercise 12 — Batch-Deleting the Two Oldest Orders

In PostgreSQL, select `order_id` with `ORDER BY ordered_on, order_id LIMIT 2` in a CTE, then delete with `USING`.

**Answer:** **103 and 112** are the two oldest `CANCELLED` orders before 2025-07-01. If batch deletes are committed, subsequent runs pick remaining qualifying orders in order.

### Exercise 13 — SQL Server Returning IDs and Row Count

Port Exercise 2 to SQL Server using `OUTPUT deleted.order_id` and `@@ROWCOUNT`.

**Guiding Answer:**

```sql
BEGIN TRANSACTION;

DELETE FROM dbo.orders_demo
OUTPUT deleted.order_id
WHERE status = 'CANCELLED'
  AND ordered_on < '2025-07-01';

SELECT @@ROWCOUNT AS affected_rows;
ROLLBACK TRANSACTION;
```

Expects **6 rows**; `@@ROWCOUNT` must be read immediately after `DELETE`.

### Exercise 14 — MySQL Returning Row Count

In MySQL with an equivalent schema and transactional engine, use:

```sql
START TRANSACTION;

DELETE FROM orders_demo
WHERE status = 'CANCELLED'
  AND ordered_on < '2025-07-01';

SELECT ROW_COUNT() AS affected_rows;
ROLLBACK;
```

**Answer:** expects **6**. Do not write PostgreSQL's `RETURNING` assuming all MySQL versions support it.

### Exercise 15 — Handling Affected Rows = 0

Suppose the app runs:

```sql
DELETE FROM orders_demo
WHERE order_id = 999
  AND status = 'CANCELLED';
```

**Answer:** deletes **0 rows** because ID 999 does not exist in the sample data. For "delete if present," 0 may be acceptable. If the operation must affect exactly one row, the application should report "not found or status changed," rather than treating it as a SQL syntax error.

### Exercise 16 — Choosing Hard Delete or Soft Delete?

A system must retain `PAID` orders for years for auditing, while hiding them from operational screens. Should you `DELETE` them immediately or mark them hidden?

**Guiding Answer:** normally do not hard delete merely to hide rows from UI views. Use an archive/soft-delete status and display filters while complying with applicable retention and data-protection policies.

### Exercise 17 — Checking Identities When Counts Match

Before deleting, a preview query returns 6 IDs. Another transaction modifies data so `DELETE` still reports 6 rows, yet one deleted ID differs from the expected set. Can you conclude the operation was safe because the count was 6?

**Answer:** **no**. Check row identities—for instance with `RETURNING order_id`—and use appropriate transactions/locking/snapshots when the exact confirmed key set must be deleted.

### Exercise 18 — Designing a Scheduled Cleanup Workflow

Suppose every night you need to delete expired `CANCELLED` orders, at most 500 per batch. Propose the steps:

**Guiding Answer:** define retention policy; preview predicates/keys with `SELECT`; select batches with stable `ORDER BY`; execute inside a transaction; read affected count and deleted IDs; decide commit/rollback; record progress and audits appropriately; handle foreign keys, errors, and retries; and stop when no candidates remain. Assess cascading-delete impact and avoid long-running transactions.

## 17. Quick Reference Table

| Goal | SQL Pattern / Mechanism | Key Point |
|---|---|---|
| Conditional delete | `DELETE FROM table WHERE predicate` | Never omit `WHERE` unintentionally |
| Preview | `SELECT ... WHERE same predicate` | Check both IDs and counts |
| Count candidates | `SELECT COUNT(*) ... WHERE ...` | Not yet the deleted count |
| Test and revert | `BEGIN; DELETE ...; ROLLBACK;` | Rollback must happen before commit |
| Return deleted IDs in PostgreSQL | `DELETE ... RETURNING id` | Row order is not guaranteed |
| Count via PostgreSQL CTE | `WITH deleted AS (DELETE ... RETURNING ...) SELECT COUNT(*)` | The CTE itself executes the delete |
| Delete by relationship | `EXISTS`, `NOT EXISTS`, `DELETE ... USING` | Table after `DELETE FROM` is the target |
| Check affected rows | JDBC `executeUpdate()`, PostgreSQL command tag | Usually direct target rows only |
| Read count in SQL Server | `@@ROWCOUNT` | Read immediately after DML |
| Read count in MySQL | `ROW_COUNT()` | Read immediately after DML |
| Read count in SQLite | `changes()` | Excludes indirect cascade effects |
| Read count in Oracle PL/SQL | `SQL%ROWCOUNT` | Read immediately after target SQL |
| Foreign key `CASCADE` | Auto-deletes child rows | Not added to parent DELETE row count |
| Foreign key `RESTRICT/NO ACTION` | May block parent delete | Verify constraints and business rules |
| Batch delete | Select ordered keys then DELETE | Check batching, locks, retries, transactions |
| Prevent deleting concurrently modified rows | `WHERE id = ? AND status/version = ?` | 0 rows can signal stale state |
| Hide record only | `UPDATE` status / `deleted_at` | Hard delete not mandatory |

## Conclusion

A conditional `DELETE` is safe only when you **know exactly which rows are authorized for deletion and verify the actual outcome**.

- `WHERE` defines deletion scope; check date operators, `AND`/`OR` parentheses, `NULL`, and relationship predicates.
- Before deleting, run `SELECT` with the same predicates to inspect **IDs, counts, and candidate data**.
- In PostgreSQL, `DELETE ... RETURNING` reveals exact deleted target rows; `BEGIN ... ROLLBACK` lets you observe and undo inside a test transaction.
- Distinguish **preview match count**, **directly deleted rows**, **cascade-deleted related rows**, and **total business impact**.
- In applications, use affected-row APIs or DBMS-specific mechanisms like `@@ROWCOUNT`, `ROW_COUNT()`, `changes()`, and `SQL%ROWCOUNT`. When identities are required, use `RETURNING`/`OUTPUT` or equivalents.
- An expected row count is a useful signal, **not a substitute for checking IDs**, especially under concurrency.
- For large datasets or retention requirements, consider batching, foreign keys, auditing, soft deletes, and appropriate transactions.

The single most important habit is treating deletion as a workflow: **define predicates → preview → controlled delete → verify counts and identities → commit or rollback**. Following each step clearly prevents hard-to-recover data loss in production SQL systems.
