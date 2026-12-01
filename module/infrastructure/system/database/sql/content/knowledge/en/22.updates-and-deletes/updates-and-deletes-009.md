# Previewing Target Row Sets with an Equivalent SELECT Before UPDATE and DELETE

When writing `UPDATE` or `DELETE`, the hardest and riskiest part is rarely the `SET` syntax or the `DELETE` keyword. It is identifying **exactly which rows will be affected**. A mistyped `=`, missing parentheses around `AND/OR`, an incomplete JOIN condition, or a flawed date range can cause the statement to modify or delete far more rows than intended.

The safe habit is to **run an equivalent `SELECT` to preview the target row set** before executing any data-modification statement. For UPDATE, beyond listing rows, inspect both **current values** and **projected post-update values**. For DELETE, inspect **primary keys**, **row counts**, **foreign key relationships**, and deletion consequences.

Example update command:

~~~sql
UPDATE don_hang
SET da_thong_bao = TRUE
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05';
~~~

Equivalent preview SELECT:

~~~sql
SELECT
    id,
    trang_thai,
    ngay_dat,
    da_thong_bao
FROM don_hang
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
ORDER BY id;
~~~

Both queries share the same **target table** and **filter conditions**. The SELECT only reads; it lets the author inspect before deciding to run UPDATE. Still, running a SELECT beforehand does not guarantee data stays unchanged until UPDATE runs, especially under concurrent users. That is why this lesson also covers transactions, `RETURNING` verification, and concurrency hazards.

This lesson belongs to the **Updates and Deletes** chapter of the **Database SQL** module. Examples use PostgreSQL with temporary tables in a practice environment to illustrate pre-check techniques without touching production data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Convert a single-table UPDATE/DELETE into a **preview SELECT** with the exact same selection predicates.
2. List **primary keys**, **old values**, and **projected new values**, count rows, and spot anomalous target sets.
3. Preview accurately when UPDATE/DELETE involves `JOIN`, `EXISTS`, `IN`, derived tables, or CTEs.
4. Distinguish **JOIN row count** from **distinct target row count**.
5. Spot common bugs involving `AND/OR`, `NULL`, date ranges, missing predicates, and multi-match `UPDATE ... FROM`.
6. Identify **FOREIGN KEY** constraints or cascading delete actions that can affect DELETE.
7. Combine `BEGIN`, `SELECT`, `UPDATE/DELETE ... RETURNING`, `COMMIT`, or `ROLLBACK` for controlled operations.
8. Explain why **a pre-check SELECT is not an absolute concurrency guarantee**, and when to lock rows or pin an ID list.
9. Apply the same mindset in Java/JDBC and across other DBMSs.

## 2. Thinking Workflow: From Mutation Statement to SELECT

Before any risky operation, answer four questions:

- **Which target table?** E.g., `don_hang` or `khach_hang`.
- **Which condition selects rows?** Keep `WHERE` logic, correlation predicates, and JOIN rules identical.
- **Which key identifies a row?** Usually PRIMARY KEY `id`; for composite keys, include all key columns.
- **What is the exact change?** For UPDATE, which column transitions from which value to which value; for DELETE, which rows vanish and what happens to linked records.

Basic flow:

~~~text
Step A: Define predicate used to select rows
                         │
                         ▼
Step B: SELECT id, key columns, projected values
                         │
                         ▼
Step C: COUNT(*) and compare ID set to expectations
                         │
                         ▼
Step D: Check FKs / permissions / business rules
                         │
                         ▼
Step E: BEGIN → UPDATE/DELETE → RETURNING
                         │
                    ┌────┴────┐
                    ▼         ▼
                 Right      Wrong
                    │         │
                 COMMIT    ROLLBACK
~~~

This is a practice workflow. In production systems, approval steps, audit logging, access checks, and row-count limits are typically added as well.

### 2.1. SELECT Is Observation, Not a Fake UPDATE

A SELECT mutates no data:

~~~sql
SELECT id, trang_thai
FROM don_hang
WHERE trang_thai = 'CANCELLED';
~~~

Whereas:

~~~sql
DELETE FROM don_hang
WHERE trang_thai = 'CANCELLED';
~~~

is a real deletion command. Even if you end the transaction with ROLLBACK, remember: **a DELETE executed inside a transaction is still a write operation**—it can acquire row locks, fire triggers, and consume resources before rolling back. When the goal is purely inspection, SELECT is the right step.

### 2.2. Do Not Look Only at Row Count

A SELECT returning three rows is not enough to prove business correctness: they could be **three different rows from the three expected**. Inspect identifying keys and business attributes such as customer, status, date, and amount.

At minimum, include:

~~~sql
SELECT
    id,
    khach_hang_id,
    trang_thai,
    ngay_dat
FROM don_hang
WHERE ...
ORDER BY id;
~~~

The `...` placeholder in general patterns marks where real conditions go, not runnable SQL.

## 3. PostgreSQL Practice Dataset

Examples use a customers table, an orders table, an order items table, and a regional priority policy table. Run them in a **test database** and within **the same session connection**.

All tables below are `TEMP TABLE`s. Illustrative UPDATE/DELETE blocks are wrapped in transactions with **ROLLBACK** to keep base data intact for subsequent sections.

### 3.1. Customers Table

~~~sql
CREATE TEMP TABLE pv_khach_hang (
    id INTEGER PRIMARY KEY,
    ho_ten TEXT NOT NULL,
    khu_vuc TEXT NOT NULL,
    trang_thai TEXT NOT NULL
        CHECK (trang_thai IN ('ACTIVE', 'INACTIVE'))
);

INSERT INTO pv_khach_hang
    (id, ho_ten, khu_vuc, trang_thai)
VALUES
    (1, 'An',   'BAC',   'ACTIVE'),
    (2, 'Bình', 'NAM',   'ACTIVE'),
    (3, 'Chi',  'BAC',   'ACTIVE'),
    (4, 'Dũng', 'TRUNG', 'INACTIVE'),
    (5, 'Hà',   'NAM',   'ACTIVE'),
    (6, 'Lan',  'NAM',   'INACTIVE'),
    (7, 'Minh', 'BAC',   'INACTIVE');
~~~

Customer **Minh** has no orders yet. This is useful when testing deleting an inactive customer with no dependent records.

### 3.2. Orders Table

~~~sql
CREATE TEMP TABLE pv_don_hang (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL
        REFERENCES pv_khach_hang(id),
    ngay_dat DATE NOT NULL,
    trang_thai TEXT NOT NULL
        CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED')),
    tong_tien NUMERIC(12,2) NOT NULL
        CHECK (tong_tien >= 0),
    da_thong_bao BOOLEAN NOT NULL DEFAULT FALSE,
    ghi_chu TEXT
);

INSERT INTO pv_don_hang
    (id, khach_hang_id, ngay_dat, trang_thai, tong_tien)
VALUES
    (101, 1, DATE '2026-10-01', 'NEW',       150000),
    (102, 1, DATE '2026-10-05', 'PAID',      240000),
    (103, 2, DATE '2026-10-03', 'NEW',       300000),
    (104, 2, DATE '2026-09-20', 'CANCELLED',  80000),
    (105, 3, DATE '2026-10-07', 'NEW',       120000),
    (106, 4, DATE '2026-08-10', 'CANCELLED',  50000),
    (107, 4, DATE '2026-10-09', 'PAID',      100000),
    (108, 5, DATE '2026-10-02', 'NEW',       250000),
    (109, 5, DATE '2026-10-11', 'CANCELLED', 180000),
    (110, 6, DATE '2026-09-01', 'CANCELLED',  70000),
    (111, 6, DATE '2026-10-12', 'NEW',        90000);
~~~

Initially, every `da_thong_bao = FALSE` and `ghi_chu = NULL` per table defaults.

### 3.3. Order Items Table

~~~sql
CREATE TEMP TABLE pv_chi_tiet_don (
    id INTEGER PRIMARY KEY,
    don_hang_id INTEGER NOT NULL
        REFERENCES pv_don_hang(id),
    ten_san_pham TEXT NOT NULL,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0)
);

INSERT INTO pv_chi_tiet_don
    (id, don_hang_id, ten_san_pham, so_luong)
VALUES
    (1001, 101, 'Sách SQL',  2),
    (1002, 101, 'Sổ tay',    1),
    (1003, 102, 'Sách SQL',  1),
    (1004, 103, 'Bút',       3),
    (1005, 103, 'Sổ tay',    1),
    (1006, 104, 'Bút',       1),
    (1007, 105, 'Sách SQL',  1),
    (1008, 106, 'Sổ tay',    1),
    (1009, 107, 'Bút',       2),
    (1010, 108, 'Sách SQL',  2),
    (1011, 109, 'Sổ tay',    1),
    (1012, 110, 'Bút',       1),
    (1013, 111, 'Sách SQL',  1);
~~~

PostgreSQL's default foreign key blocks deleting a parent order while referencing line items exist. This is an essential factor when **previewing DELETE**.

Relationships:

~~~text
pv_khach_hang (1) ──── (N) pv_don_hang
                               │
                               │ (1)
                               ▼
                         pv_chi_tiet_don (N)
~~~

### 3.4. Regional Priority Policy

~~~sql
CREATE TEMP TABLE pv_chinh_sach_vung (
    khu_vuc TEXT PRIMARY KEY,
    nguong_uu_tien NUMERIC(12,2) NOT NULL
        CHECK (nguong_uu_tien >= 0)
);

INSERT INTO pv_chinh_sach_vung
    (khu_vuc, nguong_uu_tien)
VALUES
    ('BAC',   100000),
    ('NAM',   200000),
    ('TRUNG', 120000);
~~~

A NEW order can be flagged priority if `tong_tien >= nguong_uu_tien` for the customer's region. The policy table has **exactly one row per region** via PRIMARY KEY, so joining by region never multiplies rows from duplicate policies.

### 3.5. Sample Data Reference

| Order ID | Customer | Region | Date | Status | Amount |
|---:|---|---|---|---|---:|
| 101 | An | BAC | 10/01 | NEW | 150000 |
| 102 | An | BAC | 10/05 | PAID | 240000 |
| 103 | Bình | NAM | 10/03 | NEW | 300000 |
| 104 | Bình | NAM | 09/20 | CANCELLED | 80000 |
| 105 | Chi | BAC | 10/07 | NEW | 120000 |
| 106 | Dũng | TRUNG | 08/10 | CANCELLED | 50000 |
| 107 | Dũng | TRUNG | 10/09 | PAID | 100000 |
| 108 | Hà | NAM | 10/02 | NEW | 250000 |
| 109 | Hà | NAM | 10/11 | CANCELLED | 180000 |
| 110 | Lan | NAM | 09/01 | CANCELLED | 70000 |
| 111 | Lan | NAM | 10/12 | NEW | 90000 |

Overview:

- **7 customers**; customer Minh (ID 7) has no orders yet.
- **11 orders**: 5 NEW, 2 PAID, 4 CANCELLED.
- **13 line items**: orders 101 and 103 have two lines; all others have one line.
- CANCELLED orders **before 2026-10-01**: 104, 106, 110.
- NEW orders **before 2026-10-05**: 101, 103, 108.
- NEW orders meeting regional priority threshold: 101, 103, 105, 108.

These numbers are expected outputs for the fixed dataset. They help you verify results while studying, not a reason to hardcode IDs in production apps.

## 4. Pattern 1: Previewing a Simple UPDATE

Requirement: mark as notified **NEW orders placed before 2026-10-05** that have not yet been notified.

### 4.1. Write the Equivalent SELECT First

~~~sql
SELECT
    id,
    khach_hang_id,
    ngay_dat,
    trang_thai,
    da_thong_bao
FROM pv_don_hang
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
ORDER BY id;
~~~

Result:

| id | khach_hang_id | ngay_dat | trang_thai | da_thong_bao |
|---:|---:|---|---|---|
| 101 | 1 | 2026-10-01 | NEW | false |
| 103 | 2 | 2026-10-03 | NEW | false |
| 108 | 5 | 2026-10-02 | NEW | false |

**Three target rows**, IDs 101, 103, 108.

### 4.2. Count the Target Set Accurately

~~~sql
SELECT COUNT(*) AS so_don_du_kien
FROM pv_don_hang
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE;
~~~

Result: `3`.

Combining a **key-listing SELECT** and **`SELECT COUNT(*)`** answers both "which exact orders?" and "how many orders?".

### 4.3. UPDATE with the Exact Same Conditions

~~~sql
UPDATE pv_don_hang
SET da_thong_bao = TRUE
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE;
~~~

To preserve initial sample data, later sections wrap UPDATE inside a transaction with ROLLBACK. If you ran the UPDATE above outside a transaction with auto-commit enabled, the initial data changed; recreate the temporary tables or reset before comparing subsequent examples.

### 4.4. Rules for Converting UPDATE into SELECT

| Part of UPDATE | Preview SELECT |
|---|---|
| `UPDATE pv_don_hang` | `FROM pv_don_hang` |
| `SET da_thong_bao = TRUE` | Display old column and projected new value |
| `WHERE trang_thai = ...` | Keep identical predicates in WHERE |
| No write-order requirement | `ORDER BY id` to compare preview results easily |

Add `ORDER BY` to SELECT strictly for human inspection; never assume UPDATE processes rows in that order.

## 5. Previewing Both Old and New Values

When updating multiple columns or conditional expressions, do not inspect IDs alone. Display **expected before/after states**.

### 5.1. Updating Multiple Rows to the Same Value

~~~sql
SELECT
    id,
    ngay_dat,
    da_thong_bao AS da_thong_bao_cu,
    TRUE AS da_thong_bao_du_kien
FROM pv_don_hang
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
ORDER BY id;
~~~

The `da_thong_bao_du_kien` column is just a **constant in the SELECT output**. The database has not modified any rows yet.

### 5.2. Updating with Conditional Expressions

Suppose notes should be set as:

- NEW orders with `tong_tien >= 200000` receive `'UU_TIEN'`.
- Remaining NEW orders receive `'THUONG'`.

Preview SELECT:

~~~sql
SELECT
    id,
    tong_tien,
    ghi_chu AS ghi_chu_cu,
    CASE
        WHEN tong_tien >= 200000 THEN 'UU_TIEN'
        ELSE 'THUONG'
    END AS ghi_chu_moi_du_kien
FROM pv_don_hang
WHERE trang_thai = 'NEW'
ORDER BY id;
~~~

Result:

| id | tong_tien | ghi_chu_cu | ghi_chu_moi_du_kien |
|---:|---:|---|---|
| 101 | 150000 | NULL | THUONG |
| 103 | 300000 | NULL | UU_TIEN |
| 105 | 120000 | NULL | THUONG |
| 108 | 250000 | NULL | UU_TIEN |
| 111 | 90000 | NULL | THUONG |

Corresponding UPDATE:

~~~sql
UPDATE pv_don_hang
SET ghi_chu = CASE
    WHEN tong_tien >= 200000 THEN 'UU_TIEN'
    ELSE 'THUONG'
END
WHERE trang_thai = 'NEW';
~~~

**Keep both predicates and expressions identical.** If SELECT tests threshold 200000 while UPDATE uses 250000, the preview no longer reflects the actual mutation.

### 5.3. Multiple Columns at Once

An UPDATE can reset two columns:

~~~sql
UPDATE pv_don_hang
SET
    da_thong_bao = FALSE,
    ghi_chu = NULL
WHERE trang_thai = 'CANCELLED';
~~~

Corresponding pre-check SELECT:

~~~sql
SELECT
    id,
    trang_thai,
    da_thong_bao AS thong_bao_cu,
    FALSE AS thong_bao_moi,
    ghi_chu AS ghi_chu_cu,
    NULL::TEXT AS ghi_chu_moi
FROM pv_don_hang
WHERE trang_thai = 'CANCELLED'
ORDER BY id;
~~~

This SELECT lets the operator see how **both columns** will change, not just how many orders are touched.

## 6. Previewing with SELECT Inside a Transaction, Then RETURNING

In PostgreSQL, `RETURNING` retrieves rows actually updated or deleted. Combine pre-checking with `RETURNING` to compare the **expected set** against the **affected set**.

### 6.1. Safe Practice with ROLLBACK

~~~sql
BEGIN;

-- Step 1: preview.
SELECT
    id,
    trang_thai,
    ngay_dat,
    da_thong_bao
FROM pv_don_hang
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
ORDER BY id;

-- Step 2: execute update inside transaction.
UPDATE pv_don_hang
SET da_thong_bao = TRUE
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
RETURNING id, ngay_dat, trang_thai, da_thong_bao;

-- Step 3: practice observation only; discard changes.
ROLLBACK;
~~~

On the untouched sample data, the initial SELECT lists 101, 103, 108; `RETURNING` returns those same IDs with `da_thong_bao = true`. ROLLBACK undoes the UPDATE so subsequent examples still see the base dataset.

**Never think of ROLLBACK as a property of SELECT.** UPDATE actually ran and staged changes inside the transaction; ROLLBACK restores pre-transaction state for rollback-capable actions.

### 6.2. When to Use COMMIT?

In real operations, `COMMIT` only when:

- The user or job is authorized to modify data.
- The target set matches business requirements.
- Affected row counts and key sets make sense.
- Other checks, including constraints and domain checks, succeed.

If any check fails, roll back or abort per the defined workflow.

### 6.3. RETURNING Does Not Guarantee You Selected the Right Rows

`RETURNING` reports rows **actually touched** by the command; it does not know your original business intent. An UPDATE missing WHERE will return lots of rows, yet it is still a severe bug.

Therefore, inspect **before running**, rather than hoping to catch errors only after RETURNING.

## 7. Pattern 2: Previewing a Simple DELETE

Requirement: delete customers that are **INACTIVE and have no orders at all**.

### 7.1. Preview SELECT with NOT EXISTS

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    kh.khu_vuc,
    kh.trang_thai
FROM pv_khach_hang AS kh
WHERE kh.trang_thai = 'INACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM pv_don_hang AS dh
      WHERE dh.khach_hang_id = kh.id
  )
ORDER BY kh.id;
~~~

Single result:

| id | ho_ten | khu_vuc | trang_thai |
|---:|---|---|---|
| 7 | Minh | BAC | INACTIVE |

Dũng and Lan are both INACTIVE, yet still have orders, so they are **excluded from deletion**.

### 7.2. DELETE with the Same Condition

~~~sql
BEGIN;

DELETE FROM pv_khach_hang AS kh
WHERE kh.trang_thai = 'INACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM pv_don_hang AS dh
      WHERE dh.khach_hang_id = kh.id
  )
RETURNING kh.id, kh.ho_ten;

ROLLBACK;
~~~

On the untouched dataset, DELETE returns one row (Minh). ROLLBACK keeps Minh for remaining exercises.

### 7.3. Why Not DELETE All INACTIVE Customers?

~~~sql
-- Dangerous and may violate FOREIGN KEY:
DELETE FROM pv_khach_hang
WHERE trang_thai = 'INACTIVE';
~~~

This selects Dũng, Lan, and Minh. Because Dũng and Lan have referencing orders, the database rejects deleting those parent rows if FK constraints disallow it. Still, relying on FK errors to "protect" you from an overly broad delete predicate is unsafe thinking. Always **define the exact set in WHERE**.

### 7.4. Actual DELETE Row Count

A DELETE may affect **0 rows** if no matching records exist. When an operator expects to delete a customer and gets 0, that may signal a wrong ID or newly arrived orders. Never assume "no SQL error" means the business goal succeeded.

## 8. Pattern 3: Equivalent SELECT for UPDATE with JOIN

Requirement: set `ghi_chu = 'CAN_UU_TIEN'` for orders that are:

- Status **NEW**.
- Total amount **at or above the customer region's priority threshold**.

The threshold lives in another table; we must JOIN customers and regional policies.

### 8.1. Pre-Check SELECT with the Same JOIN Chain

~~~sql
SELECT
    dh.id AS don_hang_id,
    kh.ho_ten,
    kh.khu_vuc,
    dh.trang_thai,
    dh.tong_tien,
    cs.nguong_uu_tien,
    dh.ghi_chu AS ghi_chu_cu,
    'CAN_UU_TIEN' AS ghi_chu_moi
FROM pv_don_hang AS dh
JOIN pv_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
JOIN pv_chinh_sach_vung AS cs
    ON cs.khu_vuc = kh.khu_vuc
WHERE dh.trang_thai = 'NEW'
  AND dh.tong_tien >= cs.nguong_uu_tien
ORDER BY dh.id;
~~~

Result:

| ID | Customer | Region | Total | Threshold | New Note |
|---:|---|---|---:|---:|---|
| 101 | An | BAC | 150000 | 100000 | CAN_UU_TIEN |
| 103 | Bình | NAM | 300000 | 200000 | CAN_UU_TIEN |
| 105 | Chi | BAC | 120000 | 100000 | CAN_UU_TIEN |
| 108 | Hà | NAM | 250000 | 200000 | CAN_UU_TIEN |

Order 111 is NEW, yet has only 90000 in NAM (below 200000), so it is excluded.

### 8.2. Equivalent PostgreSQL UPDATE ... FROM

~~~sql
BEGIN;

UPDATE pv_don_hang AS dh
SET ghi_chu = 'CAN_UU_TIEN'
FROM pv_khach_hang AS kh
JOIN pv_chinh_sach_vung AS cs
    ON cs.khu_vuc = kh.khu_vuc
WHERE dh.khach_hang_id = kh.id
  AND dh.trang_thai = 'NEW'
  AND dh.tong_tien >= cs.nguong_uu_tien
RETURNING
    dh.id,
    dh.trang_thai,
    dh.tong_tien,
    dh.ghi_chu;

ROLLBACK;
~~~

Key point: `dh` is **the table being updated**. In PostgreSQL's `UPDATE ... FROM` syntax, the link from the target table to source tables goes inside `WHERE`:

~~~sql
dh.khach_hang_id = kh.id
~~~

In the preview SELECT, we wrote the equivalent link using `JOIN ... ON`. Forgetting this join predicate in UPDATE can expand scope disastrously.

### 8.3. Source JOINs Must Guarantee Proper Match Cardinality

The policy table has PRIMARY KEY `khu_vuc`, so each customer matches at most one policy. If you JOIN another table having multiple rows per order, the preview SELECT returns **multiple rows with the same order ID**.

In UPDATE FROM, if a target row matches **multiple source rows**, which source row supplies SET values is nondeterministic for business intent. Guarantee one source row per target when SET depends on source columns, or aggregate / define a deterministic selection rule.

## 9. Distinguishing JOIN Row Count from Target Row Count

Consider the SELECT:

~~~sql
SELECT
    dh.id AS don_hang_id,
    ct.id AS dong_don_id
FROM pv_don_hang AS dh
JOIN pv_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.id IN (101, 103)
ORDER BY dh.id, ct.id;
~~~

The result has **4 rows**:

| don_hang_id | dong_don_id |
|---:|---:|
| 101 | 1001 |
| 101 | 1002 |
| 103 | 1004 |
| 103 | 1005 |

Yet there are only **2 target orders**: 101 and 103.

If the UPDATE target is **the orders table**, seeing 4 JOIN rows must not be mistaken for updating 4 order rows. Target row 101 matches two line items, yet remains a single `pv_don_hang` row.

### 9.1. Counting Distinct Target Keys

~~~sql
SELECT
    COUNT(*) AS so_dong_join,
    COUNT(DISTINCT dh.id) AS so_don_muc_tieu
FROM pv_don_hang AS dh
JOIN pv_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.id IN (101, 103);
~~~

Result:

| so_dong_join | so_don_muc_tieu |
|---:|---:|
| 4 | 2 |

### 9.2. SELECT DISTINCT to Inspect the Exact Target Set

~~~sql
SELECT DISTINCT
    dh.id,
    dh.trang_thai,
    dh.ghi_chu
FROM pv_don_hang AS dh
JOIN pv_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.id IN (101, 103)
ORDER BY dh.id;
~~~

Returns exactly two IDs. `DISTINCT` during inspection removes JOIN duplicates, yet **does not resolve multi-row source ambiguity** if an UPDATE picks an arbitrary value across different rows.

### 9.3. Use EXISTS When Only Asking "Does Any Matching Detail Exist?"

Example updating orders containing at least one product named Sách SQL:

~~~sql
SELECT
    dh.id,
    dh.trang_thai
FROM pv_don_hang AS dh
WHERE EXISTS (
    SELECT 1
    FROM pv_chi_tiet_don AS ct
    WHERE ct.don_hang_id = dh.id
      AND ct.ten_san_pham = 'Sách SQL'
)
ORDER BY dh.id;
~~~

Each order appears at most once because `EXISTS` only tests existence. When UPDATE only checks presence/absence without pulling values from child rows, `EXISTS` controls target granularity better than a raw JOIN.

### 9.4. Never Pick an Arbitrary Source Row

Suppose an order has two line items with different quantities and you write `UPDATE ... FROM ct SET ghi_chu = ct.so_luong::TEXT` without specifying which row to pick. The resulting note depends on whichever source row the executor encounters.

If the requirement is the **total quantity of the order**, aggregate first:

~~~sql
SELECT
    don_hang_id,
    SUM(so_luong) AS tong_so_luong
FROM pv_chi_tiet_don
GROUP BY don_hang_id;
~~~

Then JOIN that **one-row-per-order** summary into UPDATE. Only then is the source value properly defined.

## 10. Pattern 4: Updating Based on Child-Table Aggregation

Requirement: for NEW orders whose **total line-item quantity is 3 or more**, set `ghi_chu` to `'DON_NHIEU_HANG'`.

### 10.1. Compute the Summary Source First

~~~sql
SELECT
    don_hang_id,
    SUM(so_luong) AS tong_so_luong
FROM pv_chi_tiet_don
GROUP BY don_hang_id
ORDER BY don_hang_id;
~~~

Examples:

- Order 101 has 2 + 1 = **3** units.
- Order 103 has 3 + 1 = **4** units.
- Order 108 has **2** units.

### 10.2. Pre-Check SELECT with One Row per Order

~~~sql
WITH so_luong_theo_don AS (
    SELECT
        don_hang_id,
        SUM(so_luong) AS tong_so_luong
    FROM pv_chi_tiet_don
    GROUP BY don_hang_id
)
SELECT
    dh.id,
    dh.trang_thai,
    sl.tong_so_luong,
    dh.ghi_chu AS ghi_chu_cu,
    'DON_NHIEU_HANG' AS ghi_chu_moi
FROM pv_don_hang AS dh
JOIN so_luong_theo_don AS sl
    ON sl.don_hang_id = dh.id
WHERE dh.trang_thai = 'NEW'
  AND sl.tong_so_luong >= 3
ORDER BY dh.id;
~~~

Result: two orders, **101** and **103**.

### 10.3. UPDATE Using the Same Source and Predicates

~~~sql
BEGIN;

WITH so_luong_theo_don AS (
    SELECT
        don_hang_id,
        SUM(so_luong) AS tong_so_luong
    FROM pv_chi_tiet_don
    GROUP BY don_hang_id
)
UPDATE pv_don_hang AS dh
SET ghi_chu = 'DON_NHIEU_HANG'
FROM so_luong_theo_don AS sl
WHERE sl.don_hang_id = dh.id
  AND dh.trang_thai = 'NEW'
  AND sl.tong_so_luong >= 3
RETURNING dh.id, dh.ghi_chu;

ROLLBACK;
~~~

`so_luong_theo_don` has **at most one row per order** due to GROUP BY on `don_hang_id`. This avoids ambiguous source multiplicity in UPDATE FROM.

### 10.4. Alternative Using EXISTS or IN

If you only need to check whether total quantity meets the threshold:

~~~sql
SELECT dh.id
FROM pv_don_hang AS dh
WHERE dh.trang_thai = 'NEW'
  AND dh.id IN (
      SELECT ct.don_hang_id
      FROM pv_chi_tiet_don AS ct
      GROUP BY ct.don_hang_id
      HAVING SUM(ct.so_luong) >= 3
  )
ORDER BY dh.id;
~~~

The ID set is still 101 and 103. When converting to UPDATE, keep the matching `IN` predicate; whichever style is clearer depends on complexity and needed columns.

## 11. Equivalent SELECT for DELETE ... USING

PostgreSQL supports `DELETE ... USING` to delete from one table based on conditions in other tables.

Example requirement: delete **line items of orders CANCELLED before 2026-10-01**. This step may be required before deleting parent orders due to FKs.

### 11.1. Pre-Check SELECT with the Exact JOIN

~~~sql
SELECT
    ct.id AS dong_don_id,
    ct.don_hang_id,
    dh.trang_thai,
    dh.ngay_dat,
    ct.ten_san_pham,
    ct.so_luong
FROM pv_chi_tiet_don AS ct
JOIN pv_don_hang AS dh
    ON dh.id = ct.don_hang_id
WHERE dh.trang_thai = 'CANCELLED'
  AND dh.ngay_dat < DATE '2026-10-01'
ORDER BY ct.id;
~~~

Result:

| dong_don_id | don_hang_id | trang_thai | ngay_dat |
|---:|---:|---|---|
| 1006 | 104 | CANCELLED | 2026-09-20 |
| 1008 | 106 | CANCELLED | 2026-08-10 |
| 1012 | 110 | CANCELLED | 2026-09-01 |

There are **3 line items** belonging to the three old orders.

### 11.2. Equivalent DELETE ... USING

~~~sql
BEGIN;

DELETE FROM pv_chi_tiet_don AS ct
USING pv_don_hang AS dh
WHERE ct.don_hang_id = dh.id
  AND dh.trang_thai = 'CANCELLED'
  AND dh.ngay_dat < DATE '2026-10-01'
RETURNING ct.id, ct.don_hang_id;

ROLLBACK;
~~~

The pre-check SELECT uses `JOIN ... ON`, while DELETE USING places the join condition:

~~~sql
ct.don_hang_id = dh.id
~~~

in `WHERE`. Omitting it lets the date/status condition on orders turn **every line item** into a deletion candidate whenever at least one qualifying order exists—a catastrophic bug.

### 11.3. Target Key Is the Key of the Deleted Table

Here the **target table is `pv_chi_tiet_don`**, not `pv_don_hang`. Therefore, the pre-check list must focus on `ct.id` and child row counts, even though the filter predicates inspect the orders table.

Counting `COUNT(DISTINCT dh.id)` tells you the number of **parent orders**, not the number of **line items deleted**. For a child-table DELETE, count by `ct.id`.

## 12. Before Deleting a Parent Table, Check Referential Constraints

Requirement: delete the three old CANCELLED orders: 104, 106, 110.

### 12.1. Preview SELECT on the Parent Table

~~~sql
SELECT
    dh.id,
    dh.khach_hang_id,
    dh.ngay_dat,
    dh.trang_thai,
    dh.tong_tien
FROM pv_don_hang AS dh
WHERE dh.trang_thai = 'CANCELLED'
  AND dh.ngay_dat < DATE '2026-10-01'
ORDER BY dh.id;
~~~

Result: **104, 106, 110**.

### 12.2. Preview Referencing Child Row Counts

~~~sql
SELECT
    dh.id AS don_hang_id,
    COUNT(ct.id) AS so_dong_chi_tiet
FROM pv_don_hang AS dh
LEFT JOIN pv_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.trang_thai = 'CANCELLED'
  AND dh.ngay_dat < DATE '2026-10-01'
GROUP BY dh.id
ORDER BY dh.id;
~~~

In the sample data, each target order has **one line item**. Because `pv_chi_tiet_don`'s FK does not specify `ON DELETE CASCADE`, deleting parent orders directly first is rejected while child lines remain.

### 12.3. Deleting Children Then Parent in One Transaction

~~~sql
BEGIN;

-- Pre-check parent orders.
SELECT dh.id, dh.trang_thai, dh.ngay_dat
FROM pv_don_hang AS dh
WHERE dh.trang_thai = 'CANCELLED'
  AND dh.ngay_dat < DATE '2026-10-01'
ORDER BY dh.id
FOR UPDATE;

-- Step 1: delete child items of those orders.
DELETE FROM pv_chi_tiet_don AS ct
USING pv_don_hang AS dh
WHERE ct.don_hang_id = dh.id
  AND dh.trang_thai = 'CANCELLED'
  AND dh.ngay_dat < DATE '2026-10-01'
RETURNING ct.id, ct.don_hang_id;

-- Step 2: delete the corresponding parent orders.
DELETE FROM pv_don_hang AS dh
WHERE dh.trang_thai = 'CANCELLED'
  AND dh.ngay_dat < DATE '2026-10-01'
RETURNING dh.id, dh.khach_hang_id;

-- Lesson simulation only; keep original data intact.
ROLLBACK;
~~~

With no concurrent operations on the sample data, step 1 temporarily deletes lines 1006, 1008, 1012; step 2 temporarily deletes orders 104, 106, 110; ROLLBACK restores them all.

**Note:** `FOR UPDATE` locks the found parent rows in PostgreSQL, but never treat it as an absolute guarantee that the entire affected set is immune to all concurrent transactions. Coordinating complex deletions requires evaluating FK locks, isolation levels, lock ordering, and competing writers.

### 12.4. What If ON DELETE CASCADE Were Enabled?

If the child FK were defined with `ON DELETE CASCADE`, deleting parent orders automatically deletes linked child items. In that case, previewing only **the three parent orders** is insufficient to show full consequences. Inspect **how many child rows will cascade-delete**, other dependent tables, and triggers.

In the practice schema, the FK does not cascade automatically; **never assume** cascade happens just because tables have a parent–child link.

### 12.5. Sometimes Only Soft-Delete Marking Is Appropriate

Many systems must retain order history. Instead of physical DELETE:

~~~sql
UPDATE pv_don_hang
SET ghi_chu = 'LUU_TRU'
WHERE trang_thai = 'CANCELLED'
  AND ngay_dat < DATE '2026-10-01';
~~~

You must still preview with SELECT, check row counts, and verify authorization. Moreover, updating a note does not build a full **soft delete** system; real applications define deletion status columns, timestamps, actors, read filters, and dedicated constraints.

## 13. SELECT with EXISTS and NOT EXISTS

Existence predicates shine when the goal is **"has at least one related record"** or **"has no related records."**

### 13.1. Customers with PAID Orders

~~~sql
SELECT
    kh.id,
    kh.ho_ten
FROM pv_khach_hang AS kh
WHERE EXISTS (
    SELECT 1
    FROM pv_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.trang_thai = 'PAID'
)
ORDER BY kh.id;
~~~

Result: customers **An** (ID 1) and **Dũng** (ID 4).

If updating customers based on this condition, `EXISTS` never duplicates An or Dũng regardless of how many PAID orders they have. Keep the UPDATE condition identical to SELECT, e.g., setting a verified flag on a customers table that has such a column.

### 13.2. INACTIVE Customers with No Orders

Seen in section 7:

~~~sql
WHERE kh.trang_thai = 'INACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM pv_don_hang AS dh
      WHERE dh.khach_hang_id = kh.id
  )
~~~

Result is strictly Minh.

### 13.3. Why Be Careful with NOT IN?

Standalone example:

~~~sql
SELECT a.id
FROM (VALUES (1), (2), (3)) AS a(id)
WHERE a.id NOT IN (
    SELECT b.id
    FROM (VALUES (1), (NULL::INTEGER)) AS b(id)
)
ORDER BY a.id;
~~~

Result: **zero rows**, because NULL in the subset turns comparisons against non-matching values into UNKNOWN.

Correlated `NOT EXISTS` expresses "no matching record" much more reliably whenever the source can contain NULL. Never replace `NOT EXISTS` with `NOT IN` without confirming all expressions are guaranteed NOT NULL.

## 14. AND, OR, and Parentheses: Pre-Checks Catch Accidental Scope Expansion

Requirement: select **CANCELLED orders before 10/01**. Right condition:

~~~sql
WHERE trang_thai = 'CANCELLED'
  AND ngay_dat < DATE '2026-10-01'
~~~

Yet the following means something else:

~~~sql
WHERE trang_thai = 'CANCELLED'
  AND ngay_dat < DATE '2026-10-01'
  OR khach_hang_id = 4
~~~

By SQL operator precedence, `AND` binds tighter than `OR`, making it equivalent to:

~~~sql
WHERE (
    trang_thai = 'CANCELLED'
    AND ngay_dat < DATE '2026-10-01'
)
OR khach_hang_id = 4
~~~

It selects **104, 106, 110** plus **107**, because 107 belongs to customer 4 even though it is PAID and dated 10/09.

### 14.1. When Intent Is Customer 4 AND Old CANCELLED

If business wants only old CANCELLED orders **of customer 4**, write:

~~~sql
WHERE trang_thai = 'CANCELLED'
  AND ngay_dat < DATE '2026-10-01'
  AND khach_hang_id = 4
~~~

Result is only **106**.

### 14.2. Seeing Clearly Why Each Row Was Selected

~~~sql
SELECT
    id,
    khach_hang_id,
    trang_thai,
    ngay_dat,
    (
        trang_thai = 'CANCELLED'
        AND ngay_dat < DATE '2026-10-01'
    ) AS thoa_nhom_huy_cu,
    (khach_hang_id = 4) AS thoa_khach_4
FROM pv_don_hang
WHERE (
    trang_thai = 'CANCELLED'
    AND ngay_dat < DATE '2026-10-01'
)
OR khach_hang_id = 4
ORDER BY id;
~~~

The two boolean columns reveal immediately that **107 matched via the second branch**. This is a great preview technique for complex multi-branch conditions.

## 15. NULL and Conditions That Don't Match as Expected

SQL uses three-valued logic: TRUE, FALSE, and UNKNOWN. In WHERE, only rows evaluating to **TRUE** are kept.

### 15.1. Do Not Use = NULL

Wrong:

~~~sql
SELECT id, ghi_chu
FROM pv_don_hang
WHERE ghi_chu = NULL;
~~~

Comparing against NULL yields UNKNOWN, so it fails to pick rows with NULL notes as intended.

Right:

~~~sql
SELECT id, ghi_chu
FROM pv_don_hang
WHERE ghi_chu IS NULL
ORDER BY id;
~~~

On the freshly created data, this returns **11 orders**, since every `ghi_chu` starts as NULL.

### 15.2. Updating NULL Rows Requires the Exact Same Predicate

Requirement: set `ghi_chu = 'CHUA_GHI_CHU'` for orders missing a note.

Preview:

~~~sql
SELECT
    id,
    ghi_chu AS ghi_chu_cu,
    'CHUA_GHI_CHU' AS ghi_chu_moi
FROM pv_don_hang
WHERE ghi_chu IS NULL
ORDER BY id;
~~~

UPDATE:

~~~sql
UPDATE pv_don_hang
SET ghi_chu = 'CHUA_GHI_CHU'
WHERE ghi_chu IS NULL;
~~~

If UPDATE mistakenly used `ghi_chu = NULL`, it would affect **0 rows** despite the pre-check SELECT returning 11. This reinforces the core rule: **use the exact same predicate**.

### 15.3. IS DISTINCT FROM in PostgreSQL

For NULL-safe comparisons, PostgreSQL offers:

~~~sql
a IS DISTINCT FROM b
~~~

Unlike ordinary `a <> b`, `IS DISTINCT FROM` evaluates to TRUE/FALSE by treating NULL as a distinct comparable value. Example:

~~~sql
SELECT
    id,
    ghi_chu
FROM pv_don_hang
WHERE ghi_chu IS DISTINCT FROM 'CAN_UU_TIEN'
ORDER BY id;
~~~

On initial data with NULL notes, this selects all orders. This style is useful when you **only want to UPDATE rows whose current value differs from the target value**, including NULL-to-text transitions.

### 15.4. Idempotency Does Not Replace Pre-Checking

A repeated command:

~~~sql
UPDATE pv_don_hang
SET da_thong_bao = TRUE
WHERE trang_thai = 'NEW';
~~~

will match five rows on both the first and second runs even when they are already TRUE, unless the predicate checks the old value. To touch only rows **actually needing a change**:

~~~sql
WHERE trang_thai = 'NEW'
  AND da_thong_bao = FALSE
~~~

Some DBMSs/drivers distinguish matched vs. actually changed rows in affected-row reports; never rely on that instead of writing tight predicates.

## 16. Time Boundaries: DATE, TIMESTAMP, and Half-Open Intervals

A pre-check SELECT with buggy date bounds will lead to an equally buggy UPDATE/DELETE.

### 16.1. "Before Date" Differs from "Through End of Date"

~~~sql
-- Before 10/05: excludes 10/05.
WHERE ngay_dat < DATE '2026-10-05'
~~~

~~~sql
-- From 10/01 through end of 10/05 on a DATE column.
WHERE ngay_dat >= DATE '2026-10-01'
  AND ngay_dat <= DATE '2026-10-05'
~~~

For a `DATE` column, `<= DATE '2026-10-05'` includes Oct 5. Yet if the column is a TIMESTAMP with hours/minutes/seconds, comparing against a DATE implicitly cast to midnight misses the rest of that day.

### 16.2. Half-Open Intervals for Timestamps

Safe pattern for time ranges:

~~~sql
WHERE tao_luc >= TIMESTAMP '2026-10-01 00:00:00'
  AND tao_luc <  TIMESTAMP '2026-11-01 00:00:00'
~~~

This means **from the start of 10/01 up to before the start of 11/01**. No guessing millisecond or microsecond precision at the end of Oct 31.

### 16.3. Timezones Are Part of Requirements

If `TIMESTAMPTZ` stores instants and reporting defines months in Vietnam local time, establish the **business timezone** before constructing bounds. Never use an ambiguous UTC boundary and call it "before local midnight."

In our sample data, `ngay_dat` is pure DATE, avoiding more complex timezone conversions.

## 17. ORDER BY and LIMIT in SELECT Are Only for Previewing

A quick peek:

~~~sql
SELECT id, trang_thai, ngay_dat
FROM pv_don_hang
WHERE trang_thai = 'NEW'
ORDER BY id
LIMIT 2;
~~~

displays **two of the five NEW orders**. It **does not prove** an UPDATE with the same WHERE will touch only two rows.

If the DML statement is:

~~~sql
UPDATE pv_don_hang
SET ghi_chu = 'XEM_XET'
WHERE trang_thai = 'NEW';
~~~

then on the base data, the target is **5 orders**, not 2.

### 17.1. Avoid LIMIT in Final Pre-Checks

For critical writes:

1. Count the **entire set** with COUNT.
2. List keys or export a controlled review list.
3. If too large to display at once, paginate strictly for **browsing**, while still knowing the total target ID count.
4. Enforce actual bounds **via predicates in UPDATE/DELETE**, never relying on a SELECT-only LIMIT.

### 17.2. PostgreSQL UPDATE/DELETE and LIMIT

PostgreSQL does not support direct `UPDATE ... LIMIT n` or `DELETE ... LIMIT n` as standard syntax. To modify a small subset, pick IDs inside a CTE and update by ID. Still, for safety under concurrency, evaluate ID selection, stable ordering, row locks, and concurrent data shifts.

Conceptual example **only illustrating the idea**, not a copy-paste production deletion template:

~~~sql
WITH muc_tieu AS (
    SELECT id
    FROM pv_don_hang
    WHERE trang_thai = 'NEW'
    ORDER BY ngay_dat, id
    LIMIT 2
)
SELECT dh.*
FROM pv_don_hang AS dh
JOIN muc_tieu AS mt
    ON mt.id = dh.id
ORDER BY dh.ngay_dat, dh.id;
~~~

The CTE identifies **the two previewed IDs**. When actually updating, use that same ID set and ensure deterministic row selection inside a transaction; never run a `SELECT LIMIT` preview and then execute an UPDATE with a broader WHERE.

### 17.3. Do Not Confuse Display Order with Update/Delete Order

`ORDER BY` on an outer SELECT helps humans read results. Relational UPDATE/DELETE does not guarantee processing rows in that order unless explicitly documented by the DBMS for a specific feature.

## 18. Preview SELECT vs. Concurrently Changing Data

A SELECT run at 10:00 and an UPDATE run at 10:01 are not guaranteed to see identical data.

### 18.1. Risk Scenario

~~~text
Connection A: SELECT NEW orders before 10/05
              → sees 101, 103, 108

Connection B: changes order 103 from NEW to PAID and COMMITs

Connection A: UPDATE ... WHERE trang_thai = 'NEW'
              AND ngay_dat < 10/05
              → may affect only 101, 108
~~~

Both SELECT and UPDATE were valid for the data at **each statement's own execution time**, yet the final set differs from the preview.

### 18.2. READ COMMITTED: Each Statement Can See a Different Snapshot

In PostgreSQL under the default `READ COMMITTED` isolation level, statements in the same transaction see newer committed snapshots whenever other transactions commit in between.

Thus:

~~~sql
BEGIN;
SELECT ...;
UPDATE ...;
COMMIT;
~~~

**does not automatically guarantee** SELECT and UPDATE see the exact same row set just because they share a transaction.

### 18.3. SELECT FOR UPDATE to Lock Selected Rows

When you need to inspect and then mutate the exact existing rows, lock them in a transaction:

~~~sql
BEGIN;

SELECT
    id,
    trang_thai,
    ngay_dat,
    da_thong_bao
FROM pv_don_hang
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
ORDER BY id
FOR UPDATE;

UPDATE pv_don_hang
SET da_thong_bao = TRUE
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
RETURNING id;

ROLLBACK;
~~~

`FOR UPDATE` acquires row locks on rows found by SELECT, blocking other transactions from modifying or deleting those exact rows until the transaction ends.

**However:** locking found rows does not lock **newly inserted rows that later match the predicate**. Another transaction could insert a new NEW order or alter another row into eligibility. If UPDATE must touch **strictly the approved ID list**, design around a pinned ID list and appropriate concurrency controls.

### 18.4. Pinning the Approved ID List

The application can capture approved keys `{101, 103, 108}` and then execute:

~~~sql
BEGIN;

UPDATE pv_don_hang
SET da_thong_bao = TRUE
WHERE id IN (101, 103, 108)
  AND trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
RETURNING id;

ROLLBACK;
~~~

This statement **never touches IDs outside the list**, even if new ones become eligible. Re-checking predicates inside UPDATE prevents overwriting an ID whose status changed.

If one ID stopped qualifying, UPDATE returns fewer than three rows. The application must **compare the `RETURNING` ID set against the approved set**, then roll back, request re-approval, or handle per business rules.

This example uses known sample IDs. In real apps, **parameterize the ID list** rather than concatenating user input strings.

### 18.5. Higher Isolation Levels Carry Costs Too

`REPEATABLE READ` or `SERIALIZABLE` in PostgreSQL provides stronger snapshot guarantees or conflict detection, yet introduces serialization/retry errors and does not replace ID pinning, constraints, permissions, or business predicates.

Do not switch every query to SERIALIZABLE solely for a preview SELECT problem. Understand your required isolation level and contention profile.

### 18.6. Never Hold Locks While Waiting for Human Approval

If a user opens a preview screen and reads it for several minutes, holding an open transaction with `FOR UPDATE` causes long locks and slows down other operations.

A common architecture is:

1. Run SELECT to build a **preview** for user review outside any long write transaction.
2. When the user confirms, open a fresh transaction.
3. Re-check/lock the intended IDs and predicates right before writing.
4. If data shifted, prompt re-review instead of silently acting on a different set.
5. Execute UPDATE/DELETE, reconcile RETURNING, then COMMIT or ROLLBACK.

No single strategy fits every app; choose based on consistency needs and risk.

## 19. Comparing Target Sets by ID and RETURNING

A valuable verification technique saves the **target key set** from SELECT and compares it against the **actually modified key set**.

In the old NEW orders notification task:

~~~text
Expected: {101, 103, 108}
Actual:   {101, 103, 108}
→ Sets match.
~~~

But if:

~~~text
Expected: {101, 103, 108}
Actual:   {101, 108}
→ Missing 103; investigate before committing.
~~~

### 19.1. Matching COUNT Is Not Enough

Two sets:

~~~text
Expected: {101, 103, 108}
Actual:   {101, 105, 108}
~~~

both have **3 rows**, yet **differ on one ID**. For critical operations, compare **key sets**, not just row counts.

### 19.2. In PostgreSQL, RETURNING Gives Actually Affected Keys

~~~sql
UPDATE pv_don_hang
SET da_thong_bao = TRUE
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
RETURNING id;
~~~

Returns each updated row's ID. For DELETE:

~~~sql
DELETE FROM pv_khach_hang AS kh
WHERE kh.id = 7
  AND kh.trang_thai = 'INACTIVE'
  AND NOT EXISTS (
      SELECT 1 FROM pv_don_hang AS dh
      WHERE dh.khach_hang_id = kh.id
  )
RETURNING kh.id;
~~~

returns the deleted customer ID. In practice runs, wrap in a transaction and roll back when simulating.

### 19.3. Old vs. New Values Depend on the DBMS

In PostgreSQL, `UPDATE ... RETURNING` is commonly used to return **post-UPDATE row values**. To see prior values, use a pre-check SELECT, a snapshot CTE, or version-appropriate auditing mechanisms.

In SQL Server, `OUTPUT` provides logical tables `deleted` and `inserted` for old/new values using T-SQL syntax. Never copy `OUTPUT deleted...` into PostgreSQL assuming identical behavior.

## 20. For Composite Primary Keys, Inspect All Key Columns

Some tables have no single `id` column. For example, a junction table:

~~~sql
CREATE TEMP TABLE pv_dang_ky (
    sinh_vien_id INTEGER NOT NULL,
    khoa_hoc_id INTEGER NOT NULL,
    trang_thai TEXT NOT NULL,
    PRIMARY KEY (sinh_vien_id, khoa_hoc_id)
);

INSERT INTO pv_dang_ky
    (sinh_vien_id, khoa_hoc_id, trang_thai)
VALUES
    (1, 100, 'PENDING'),
    (1, 200, 'ACTIVE'),
    (2, 100, 'PENDING');
~~~

Requirement: delete PENDING enrollments for student 1:

~~~sql
SELECT
    sinh_vien_id,
    khoa_hoc_id,
    trang_thai
FROM pv_dang_ky
WHERE sinh_vien_id = 1
  AND trang_thai = 'PENDING'
ORDER BY khoa_hoc_id;
~~~

Result: key pair **(1, 100)**.

Corresponding DELETE:

~~~sql
BEGIN;

DELETE FROM pv_dang_ky
WHERE sinh_vien_id = 1
  AND trang_thai = 'PENDING'
RETURNING sinh_vien_id, khoa_hoc_id;

ROLLBACK;
~~~

Here **a row's key is the pair `(sinh_vien_id, khoa_hoc_id)`**. Inspecting only `sinh_vien_id = 1` does not uniquely identify which enrollment is deleted.

## 21. Using CTEs to Name Target Sets

When predicates grow complex, a CTE separates **target identification** from **change projection**.

### 21.1. Preview SELECT with a CTE

~~~sql
WITH muc_tieu AS (
    SELECT
        dh.id,
        dh.trang_thai,
        dh.ngay_dat,
        dh.da_thong_bao
    FROM pv_don_hang AS dh
    WHERE dh.trang_thai = 'NEW'
      AND dh.ngay_dat < DATE '2026-10-05'
      AND dh.da_thong_bao = FALSE
)
SELECT
    id,
    trang_thai,
    ngay_dat,
    da_thong_bao AS gia_tri_cu,
    TRUE AS gia_tri_moi
FROM muc_tieu
ORDER BY id;
~~~

Result: 101, 103, 108.

### 21.2. Using the ID-Set CTE in UPDATE

~~~sql
BEGIN;

WITH muc_tieu AS (
    SELECT id
    FROM pv_don_hang
    WHERE trang_thai = 'NEW'
      AND ngay_dat < DATE '2026-10-05'
      AND da_thong_bao = FALSE
)
UPDATE pv_don_hang AS dh
SET da_thong_bao = TRUE
FROM muc_tieu AS mt
WHERE dh.id = mt.id
RETURNING dh.id, dh.da_thong_bao;

ROLLBACK;
~~~

The idea is **explicitly naming the target ID set**. Here the CTE has one row per ID because it selects the primary key directly from the orders table.

### 21.3. Do Not Confuse "Same-Named CTE" with a Fixed Cross-Statement Snapshot

If you run a SELECT with `WITH muc_tieu AS (...)`, and then an UPDATE in **another statement** declaring a CTE with the same name, the two statements can still see different data under concurrency.

A CTE exists only within its single statement and never freezes rows from an earlier run. To pin an approved list across steps, store IDs in the application or a staging table and enforce proper transactions, locks, or isolation levels.

## 22. Pre-Check SELECT Before Bulk Modifying an ID List

Sometimes requirements already specify an explicit list of IDs approved by an authorized user. Keep that exact ID list in both SELECT and DML.

For example, the user approved only orders 101 and 103:

~~~sql
SELECT
    id,
    trang_thai,
    ghi_chu
FROM pv_don_hang
WHERE id IN (101, 103)
ORDER BY id;
~~~

Then:

~~~sql
BEGIN;

UPDATE pv_don_hang
SET ghi_chu = 'DA_DUYET'
WHERE id IN (101, 103)
  AND trang_thai = 'NEW'
RETURNING id, ghi_chu;

ROLLBACK;
~~~

`trang_thai = 'NEW'` in UPDATE acts as a **re-validation guard**. If an order changed state after the preview screen, the statement skips it—generally much safer than forcing an update onto an order that has already transitioned to PAID or CANCELLED.

### 22.1. SELECT Must Also Reflect Extra Guards

To make the pre-check screen match UPDATE as closely as possible, SELECT should use:

~~~sql
SELECT id, trang_thai, ghi_chu
FROM pv_don_hang
WHERE id IN (101, 103)
  AND trang_thai = 'NEW'
ORDER BY id;
~~~

If SELECT filters only IDs while UPDATE also checks status, preview counts and affected counts can diverge even with zero concurrency. **Every predicate affecting the target set belongs in the pre-check.**

### 22.2. User-Supplied ID Lists Must Be Parameterized

In applications, never concatenate raw text like:

~~~text
"WHERE id IN (" + userSuppliedString + ")"
~~~

into SQL. Use prepared statements, array parameters, controlled temp tables, or framework bindings to pass keys safely, and authorize each ID.

## 23. SELECT Has a JOIN, Yet Which Table Gets Deleted?

A SELECT query can read both orders and line items:

~~~sql
SELECT
    dh.id AS don_hang_id,
    ct.id AS dong_don_id
FROM pv_don_hang AS dh
JOIN pv_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.trang_thai = 'CANCELLED'
ORDER BY dh.id, ct.id;
~~~

By itself, that does not specify whether you intend to delete **parent orders** or **child lines**.

- `DELETE FROM pv_don_hang`: targets **dh.id**; check FKs/cascades.
- `DELETE FROM pv_chi_tiet_don`: targets **ct.id**; parent orders stay intact.
- Two DELETEs in a transaction: removes both levels when business rules allow and order is right.

In real tooling, pre-check UIs should state explicitly:

~~~text
Affected table: pv_chi_tiet_don
Projected child rows to delete: 3
Belonging to orders: 104, 106, 110
Parent orders table: untouched in this statement
~~~

instead of displaying just "3 records" without naming which table owns them.

## 24. Java/JDBC Practice: Sharing Predicates and Parameters

In Java applications, a frequent bug source is having **the preview SELECT** and **the confirmation UPDATE** built in two separate places whose conditions drift apart.

### 24.1. Share the Same Predicate Definition

Example using `PreparedStatement` with two parameters `trang_thai`, `ngay_dat`, plus the unnotified flag:

~~~java
String predicate = """
    trang_thai = ?
    AND ngay_dat < ?
    AND da_thong_bao = FALSE
    """;

String previewSql = """
    SELECT id, khach_hang_id, ngay_dat, da_thong_bao
    FROM pv_don_hang
    WHERE
    """ + predicate + " ORDER BY id";

String updateSql = """
    UPDATE pv_don_hang
    SET da_thong_bao = TRUE
    WHERE
    """ + predicate + " RETURNING id";
~~~

This is illustrative code, not an automatic security mechanism. `predicate` is a **developer-defined constant SQL fragment**, never raw user input. Data values are still bound via JDBC parameters.

### 24.2. Bind the Same Parameters

~~~java
import java.sql.Date;
import java.sql.PreparedStatement;

static void bindTarget(
        PreparedStatement ps
) throws java.sql.SQLException {
    ps.setString(1, "NEW");
    ps.setDate(2, Date.valueOf("2026-10-05"));
}
~~~

When `previewSql` and `updateSql` share the same predicate and `?` placeholder order, you eliminate the risk of SELECT checking NEW orders before 10/05 while UPDATE checks a different date or status.

### 24.3. Collect the ID Set Before Executing

Short Java/JDBC pattern:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Date;
import java.util.HashSet;
import java.util.Set;

static Set<Integer> previewIds(
        Connection conn
) throws SQLException {
    String sql = """
        SELECT id
        FROM pv_don_hang
        WHERE trang_thai = ?
          AND ngay_dat < ?
          AND da_thong_bao = FALSE
        ORDER BY id
        """;

    Set<Integer> result = new HashSet<>();

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setString(1, "NEW");
        ps.setDate(2, Date.valueOf("2026-10-05"));

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                result.add(rs.getInt("id"));
            }
        }
    }
    return result;
}
~~~

The method returns the **ID set** rather than just COUNT, enabling key-set reconciliation.

### 24.4. On Confirmation, Re-Check Instead of Trusting an Old Snapshot

In real apps, the UI receives a preview and the user clicks confirm later. Open a transaction, run a fresh check on the approved IDs, run the conditional UPDATE, and compare the actual ID set.

Mental flow:

~~~text
Approved IDs = {101, 103, 108}
          │
          ▼
Start transaction
          │
          ▼
SELECT those IDs + check status/version
          │
          ▼
UPDATE ... WHERE id IN (Approved IDs)
             AND business predicates still hold
RETURNING id
          │
          ▼
Compare RETURNING set with Approved set
          │
      ┌───┴────┐
      ▼        ▼
    Match    Mismatch
      │        │
    COMMIT   ROLLBACK and report data changed
~~~

For high-value operations, use **optimistic locking** with a version column, `SELECT FOR UPDATE`, or other schema constraints. Never hold a locked transaction open waiting for user interaction.

### 24.5. Checking Returned Row Counts

With PostgreSQL JDBC, `UPDATE ... RETURNING id` can be executed and read via `executeQuery()` as a result set. Other DBMSs/drivers have their own RETURNING/OUTPUT APIs and syntax.

Without RETURNING, `executeUpdate()` returns affected rows per driver semantics. Remember that comparing counts misses swapped IDs; for critical operations, recording and reconciling keys remains worthwhile.

## 25. Syntax Differences by DBMS

The concept **"preview with SELECT, apply the same conditions in DML"** is universal. However, `UPDATE ... FROM`, `DELETE ... USING`, and returning modified rows differ across DBMSs.

| DBMS | Multi-Source UPDATE/DELETE | Observing Affected Rows |
|---|---|---|
| **PostgreSQL** | `UPDATE ... FROM`, `DELETE ... USING` | `RETURNING` |
| **MySQL** | `UPDATE ... JOIN`; multi-table DELETE syntax | `ROW_COUNT()`/affected rows; no general PostgreSQL-style `RETURNING` |
| **MariaDB** | UPDATE JOIN and DELETE variants | Supports `RETURNING` variants on newer versions; verify by statement type |
| **SQL Server** | `UPDATE ... FROM`, T-SQL DELETE with FROM/JOIN | `OUTPUT inserted...` and `OUTPUT deleted...` |
| **Oracle** | Correlated predicates, `MERGE`, version-dependent update forms | `RETURNING ... INTO` in appropriate contexts |
| **Modern SQLite** | `UPDATE ... FROM` in newer versions; DELETE with subqueries | `RETURNING` in supporting versions |

### 25.1. PostgreSQL: SELECT and UPDATE FROM

~~~sql
-- Preview.
SELECT dh.id, kh.khu_vuc
FROM pv_don_hang AS dh
JOIN pv_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
WHERE dh.trang_thai = 'NEW'
  AND kh.khu_vuc = 'BAC';

-- Corresponding UPDATE.
UPDATE pv_don_hang AS dh
SET ghi_chu = 'KHACH_BAC'
FROM pv_khach_hang AS kh
WHERE kh.id = dh.khach_hang_id
  AND dh.trang_thai = 'NEW'
  AND kh.khu_vuc = 'BAC'
RETURNING dh.id;
~~~

Both must retain `kh.id = dh.khach_hang_id` and the regional scope. Running this UPDATE outside a rolled-back transaction mutates data; execute only on temporary practice tables or when intentionally writing.

### 25.2. MySQL: UPDATE JOIN

MySQL syntax pattern assuming tables `don_hang` and `khach_hang`:

~~~sql
UPDATE don_hang AS dh
JOIN khach_hang AS kh
    ON kh.id = dh.khach_hang_id
SET dh.ghi_chu = 'KHACH_BAC'
WHERE dh.trang_thai = 'NEW'
  AND kh.khu_vuc = 'BAC';
~~~

The pre-check SELECT uses the same JOIN and WHERE. MySQL differs from PostgreSQL in clause placement and join structure; never copy `UPDATE ... FROM` verbatim to MySQL.

### 25.3. SQL Server: OUTPUT for Old and New Values

T-SQL example with hypothetical table `dbo.DonHang`:

~~~sql
UPDATE dbo.DonHang
SET DaThongBao = 1
OUTPUT
    DELETED.Id,
    DELETED.DaThongBao AS GiaTriCu,
    INSERTED.DaThongBao AS GiaTriMoi
WHERE TrangThai = 'NEW'
  AND NgayDat < '2026-10-05'
  AND DaThongBao = 0;
~~~

`DELETED` and `INSERTED` are T-SQL OUTPUT logical pseudo-tables, **not** PostgreSQL's `pv_don_hang` table. Verify trigger-related OUTPUT restrictions per version and schema.

### 25.4. MySQL and SQL Server Have Separate LIMIT/TOP Syntax

Some DBMSs support variants limiting updated or deleted rows, yet **never treat `LIMIT 2` as a safe substitute for predicates** without stable ordering/keys and proper filters.

A pre-check SELECT aims to identify the **exact set of keys** affected, not merely cap an arbitrary count.

### 25.5. Oracle and SQLite

Oracle typically uses correlated `EXISTS`, `MERGE`, or version-supported update forms, along with `RETURNING INTO` in appropriate contexts. Modern SQLite supports `RETURNING`, though it has no multi-table DELETE syntax like PostgreSQL's `DELETE USING`.

**More portable than syntax is the discipline:** express the predicate in SELECT, check keys and counts, then run DML in your target DBMS's dialect.

## 26. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| UPDATE/DELETE missing WHERE | Can modify/delete entire table | Always verify predicates and ID set first |
| Running only `SELECT COUNT(*)` | Knows row count, not which rows | List PKs and business columns |
| SELECT has LIMIT while DML does not | Underestimates blast radius | Count full set; inspect all target keys |
| SELECT and DML use different predicates | Modifies un-previewed rows | Share predicates and parameterize |
| WHERE with `AND/OR` missing parentheses | Includes unintended rows | Add parentheses matching business intent |
| Writing `= NULL` | Fails to match NULL rows | Use `IS NULL` or `IS DISTINCT FROM` |
| Using NOT IN when subquery has NULL | Unexpected empty set | Use `NOT EXISTS` / handle NULL explicitly |
| SELECT JOIN returns multiple rows per target | Miscounts UPDATE/DELETE targets | Count `DISTINCT` target table keys |
| UPDATE FROM has multiple sources per target | Nondeterministic SET value | Enforce unique key or aggregate one row per key |
| Forgetting join predicate in UPDATE FROM / DELETE USING | Unintended mass mutation | Compare SELECT `JOIN/ON` with DML `WHERE` |
| Previewing only parent rows before DELETE | Overlooks FKs, cascades, triggers | Inspect child tables and constraints |
| Deleting parent with child FKs | FK error or unintended cascade | Confirm policies and order/transactions |
| Long gap between SELECT and UPDATE | Row set shifts under concurrency | Re-check, lock appropriately, pin approved IDs |
| Assuming BEGIN freezes snapshots | READ COMMITTED sees newer commits | Choose proper isolation level/locks |
| Treating SELECT ORDER BY as delete order | DML does not guarantee execution order | Never rely on display order |
| Comparing only RETURNING COUNT | Different ID sets can share the same count | Compare key sets when accuracy matters |
| Committing before reconciling | Hard to undo mistakes | Verify inside transaction before COMMIT |
| Using production rollback as a default "preview" | Triggers/locks/resources still affected | Prefer read-only pre-check SELECTs; test writes safely |
| Trusting FKs to enforce ownership | FKs only check relation existence | Enforce authorization and business checks |
| Using wrong end-date inclusive check | Misses late-day timestamps | Use half-open time intervals |

## 27. Practice Exercises with Solutions

Exercises use `pv_khach_hang`, `pv_don_hang`, `pv_chi_tiet_don`, and `pv_chinh_sach_vung` from section 3. Mutating exercises are wrapped in transactions ending with `ROLLBACK` so subsequent exercises stay unaffected.

### Exercise 1. Preview Old NEW Orders

**Prompt:** list NEW orders before 2026-10-05 not yet notified. Include ID, date, status, and notification flag.

~~~sql
SELECT id, ngay_dat, trang_thai, da_thong_bao
FROM pv_don_hang
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
ORDER BY id;
~~~

**Answer:** IDs **101, 103, 108**, 3 orders total.

### Exercise 2. Write the Matching UPDATE and Roll Back

~~~sql
BEGIN;

UPDATE pv_don_hang
SET da_thong_bao = TRUE
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
RETURNING id, da_thong_bao;

ROLLBACK;
~~~

**Answer:** RETURNING returns 3 IDs (101, 103, 108) with flag TRUE; ROLLBACK restores FALSE.

### Exercise 3. Preview SELECT with New CASE Values

**Prompt:** for NEW orders, new note is UU_TIEN if 200000 or higher, else THUONG.

~~~sql
SELECT
    id,
    tong_tien,
    ghi_chu AS ghi_chu_cu,
    CASE WHEN tong_tien >= 200000
         THEN 'UU_TIEN'
         ELSE 'THUONG'
    END AS ghi_chu_moi
FROM pv_don_hang
WHERE trang_thai = 'NEW'
ORDER BY id;
~~~

**Answer:** 103 and 108 get UU_TIEN; 101, 105, 111 get THUONG.

### Exercise 4. Count Target Rows Accurately Under JOIN

~~~sql
SELECT
    COUNT(*) AS so_dong_join,
    COUNT(DISTINCT dh.id) AS so_don
FROM pv_don_hang AS dh
JOIN pv_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.id IN (101, 103);
~~~

**Answer:** 4 JOIN rows, yet only 2 target orders.

### Exercise 5. UPDATE by Regional Threshold

**Prompt:** write a preview SELECT for NEW orders meeting their region's policy threshold.

~~~sql
SELECT
    dh.id,
    dh.tong_tien,
    kh.khu_vuc,
    cs.nguong_uu_tien
FROM pv_don_hang AS dh
JOIN pv_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
JOIN pv_chinh_sach_vung AS cs
    ON cs.khu_vuc = kh.khu_vuc
WHERE dh.trang_thai = 'NEW'
  AND dh.tong_tien >= cs.nguong_uu_tien
ORDER BY dh.id;
~~~

**Answer:** 101, 103, 105, 108. Order 111 misses the NAM threshold.

### Exercise 6. Find Customers Safe to Delete Without Losing Orders

~~~sql
SELECT kh.id, kh.ho_ten
FROM pv_khach_hang AS kh
WHERE kh.trang_thai = 'INACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM pv_don_hang AS dh
      WHERE dh.khach_hang_id = kh.id
  )
ORDER BY kh.id;
~~~

**Answer:** only Minh (ID 7). Dũng and Lan still have orders, so they are excluded.

### Exercise 7. DELETE Orderless Customer Inside a Transaction

~~~sql
BEGIN;

DELETE FROM pv_khach_hang AS kh
WHERE kh.trang_thai = 'INACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM pv_don_hang AS dh
      WHERE dh.khach_hang_id = kh.id
  )
RETURNING kh.id, kh.ho_ten;

ROLLBACK;
~~~

**Answer:** RETURNING returns Minh; after ROLLBACK, Minh still exists.

### Exercise 8. Preview Old CANCELLED Orders

~~~sql
SELECT id, ngay_dat, trang_thai
FROM pv_don_hang
WHERE trang_thai = 'CANCELLED'
  AND ngay_dat < DATE '2026-10-01'
ORDER BY id;
~~~

**Answer:** 104, 106, 110. Order 109 is also CANCELLED, but dated 10/11, so it is excluded.

### Exercise 9. Why Can't the Three Old Orders Be Deleted Directly?

**Prompt:** orders 104, 106, 110 have line items. The schema uses a non-CASCADE FK. What happens on direct deletion?

**Answer:** PostgreSQL rejects deleting parents while referencing children exist. Review and decide deletion policy: delete child lines before parents inside a transaction if business permits, or archive/soft-delete. Never drop FK constraints just to rush a delete.

### Exercise 10. Preview Child Lines to Delete

~~~sql
SELECT
    ct.id AS dong_don_id,
    ct.don_hang_id,
    dh.ngay_dat
FROM pv_chi_tiet_don AS ct
JOIN pv_don_hang AS dh
    ON dh.id = ct.don_hang_id
WHERE dh.trang_thai = 'CANCELLED'
  AND dh.ngay_dat < DATE '2026-10-01'
ORDER BY ct.id;
~~~

**Answer:** line 1006 of order 104, line 1008 of order 106, line 1012 of order 110.

### Exercise 11. Spot the AND/OR Bug

**Prompt:** which IDs does this SELECT pick?

~~~sql
SELECT id
FROM pv_don_hang
WHERE trang_thai = 'CANCELLED'
  AND ngay_dat < DATE '2026-10-01'
  OR khach_hang_id = 4
ORDER BY id;
~~~

**Answer:** **104, 106, 107, 110**. Order 107 is PAID, yet belongs to customer 4 so the OR branch pulls it in. To get only old CANCELLED orders of customer 4, change OR to AND, leaving only 106.

### Exercise 12. Find Orders with NULL Notes

~~~sql
SELECT id, ghi_chu
FROM pv_don_hang
WHERE ghi_chu IS NULL
ORDER BY id;
~~~

**Answer:** 11 orders if no committed UPDATE has run. `ghi_chu = NULL` is not equivalent.

### Exercise 13. Preview Orders with Total Quantity At Least 3

~~~sql
WITH tong_so_luong AS (
    SELECT don_hang_id, SUM(so_luong) AS so_luong
    FROM pv_chi_tiet_don
    GROUP BY don_hang_id
)
SELECT dh.id, sl.so_luong
FROM pv_don_hang AS dh
JOIN tong_so_luong AS sl
    ON sl.don_hang_id = dh.id
WHERE dh.trang_thai = 'NEW'
  AND sl.so_luong >= 3
ORDER BY dh.id;
~~~

**Answer:** 101 has total quantity 3; 103 has total quantity 4.

### Exercise 14. Why Doesn't SELECT LIMIT 2 Protect UPDATE?

**Prompt:** you run SELECT on NEW orders with LIMIT 2, then run `UPDATE WHERE trang_thai = 'NEW'`. Does UPDATE affect only two orders?

**Answer:** no. On the base dataset, that WHERE matches **5 NEW orders** (101, 103, 105, 108, 111). LIMIT in SELECT only caps displayed rows. If only two approved IDs should change, pass that exact ID list or equivalent targeting logic to DML.

### Exercise 15. Compare Key Sets Instead of Just COUNT

**Prompt:** pre-check SELECT returned `{101, 103, 108}`; post-UPDATE RETURNING gave `{101, 105, 108}`. Can you COMMIT because both have three rows?

**Answer:** no. Both sets have the same count, yet differ between ID 103 and ID 105—the target set shifted. Roll back or investigate and re-approve per policy.

### Exercise 16. Keep Identical WHERE Before and After

**Prompt:** preview SELECT used:

~~~sql
WHERE trang_thai = 'NEW'
  AND ngay_dat < DATE '2026-10-05'
  AND da_thong_bao = FALSE
~~~

but UPDATE used only:

~~~sql
WHERE trang_thai = 'NEW'
~~~

**Answer:** UPDATE expands scope from 3 orders to 5 orders on the base data. Keep identical predicates, verify any new policy, and reconcile with RETURNING.

### Exercise 17. Customers with PAID Orders Using EXISTS

~~~sql
SELECT kh.id, kh.ho_ten
FROM pv_khach_hang AS kh
WHERE EXISTS (
    SELECT 1
    FROM pv_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.trang_thai = 'PAID'
)
ORDER BY kh.id;
~~~

**Answer:** An and Dũng. `EXISTS` does not duplicate customers based on matching order count.

### Exercise 18. Comprehensive Scenario

**Requirement:** before deleting old CANCELLED orders, the ops team must answer:

- How many orders will be deleted?
- Which IDs?
- How many related line items exist?
- Must children be deleted first?
- What if execution results differ from approval?

**Solution:** SELECT parent orders with CANCELLED status and date before 10/01 → **3 orders: 104, 106, 110**. JOIN line items and count by `ct.id` → **3 child lines: 1006, 1008, 1012**. Because FKs do not cascade, either adopt a policy to delete children before parents or avoid physical deletion. Execute inside a transaction, verify RETURNING/ID set, and roll back if data shifted unexpectedly; never commit solely because counts matched.

## 28. Pre-Execution Checklist for UPDATE/DELETE

Before running any multi-row DML statement, verify:

1. **Right database, schema, and environment?** Never confuse test with production.
2. **Right target table?** With multi-table JOINs, confirm which table actually gets updated/deleted.
3. **Is WHERE present and semantically exact?** Especially AND/OR, NULL, parentheses, and date bounds.
4. **Did the pre-check SELECT use the exact same predicate?** Do not rely on a merely similar query.
5. **Were primary keys listed?** Row count alone is insufficient.
6. **Were critical business columns inspected?** Status, customer, timestamps, amounts.
7. **For UPDATE, were projected new values calculated?** Especially for CASE and arithmetic formulas.
8. **For JOIN, did you distinguish JOIN row count from target row count?**
9. **Does each target row have a unique update source?** Avoid multi-match UPDATE FROM.
10. **For DELETE, were FKs, cascades, and child tables checked?**
11. **Did a SELECT LIMIT hide part of the dataset?** Count the full set first.
12. **Is there concurrency risk between preview and write?**
13. **Should the approved ID list be pinned or rows locked?**
14. **Are transaction, RETURNING, and COMMIT/ROLLBACK rules ready?**
15. **If actual counts or ID sets diverge from expectations, will the system abort?**
16. **Are authorization and audit logging in place?** FKs do not replace access control.
17. **Should soft delete be used instead of hard delete?**
18. **If using a DBMS other than PostgreSQL, have DML syntax and driver behavior been verified?**

## 29. Summary

**Previewing target row sets with an equivalent SELECT** is a simple habit with massive impact on data-modification safety.

- For **UPDATE**, run SELECT with the same WHERE to verify **IDs, old values, and projected new values**.
- For **DELETE**, run SELECT with the same predicates to see **which keys will disappear**, then check **foreign keys, child rows, and cascades**.
- For **UPDATE FROM / DELETE USING**, preserve exact join predicates and inspect **keys of the target table**, never confusing JOIN row counts with affected target rows.
- For complex conditions, use **EXISTS, derived tables, or CTEs** to express target sets cleanly without letting SELECT and DML predicates diverge.
- **Matching COUNT is not enough**: two different ID sets can share the same count. When precision matters, reconcile key lists against RETURNING output.
- A pre-UPDATE/DELETE SELECT **does not freeze data** under concurrency. Strict workflows require transactions, locking, re-checking, and/or pinned approved ID lists.
- `BEGIN` and `ROLLBACK` aid safe practice and write control, yet never replace pre-check SELECT inspection and business approval.

Build the habit: **preview SELECT → verify keys and counts → confirm predicates → UPDATE/DELETE in transaction → reconcile RETURNING → COMMIT or ROLLBACK**. Once these steps become second nature, updates and deletes become transparent, controllable, and far less risky.
