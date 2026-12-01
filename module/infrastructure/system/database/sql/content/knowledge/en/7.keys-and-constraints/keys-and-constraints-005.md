# CHECK Constraints for Value Domains and Multi-Column Relationships in SQL

A SQL table needs more than columns and data types; it also needs **rules determining which records are allowed to exist**. For example, the fact that column `so_luong` is an integer does not mean every integer is valid: an order may require a quantity **greater than 0**. Similarly, two date columns for start date and end date may both have type `DATE`, yet the end date must **not be earlier than the start date**.

The **`CHECK`** constraint enables the database to enforce such rules whenever data is inserted or updated. `CHECK` can validate **a single column's value domain** or **the relationship between multiple columns in the same row**. It is a core part of the *keys and constraints* toolkit in relational database design.

This lesson uses **PostgreSQL** syntax for hands-on examples and highlights notable differences in MySQL/MariaDB, SQL Server, Oracle, and SQLite. Table names, data, and dates are examples for a learning environment.

## 1. What Is CHECK?

`CHECK` is a check constraint containing a boolean predicate expression. When a row is inserted or updated, the DBMS evaluates that expression to decide whether to accept the row.

Example:

~~~sql
CREATE TABLE san_pham_demo (
    id INTEGER PRIMARY KEY,
    ten VARCHAR(100) NOT NULL,
    gia NUMERIC(12, 2) NOT NULL,
    CONSTRAINT ck_san_pham_gia
        CHECK (gia >= 0)
);
~~~

Here, `gia` is an exact decimal number, while the constraint additionally requires that **the price be non-negative**.

~~~sql
-- Valid.
INSERT INTO san_pham_demo (id, ten, gia)
VALUES (1, 'Sách SQL', 120000);

-- Invalid: gia < 0.
INSERT INTO san_pham_demo (id, ten, gia)
VALUES (2, 'Bút', -5000);
~~~

When the second row is rejected, the table still exists and the previously valid row can still exist, depending on the transaction boundary in use. PostgreSQL typically raises a `check_violation` error with SQLSTATE `23514`; the name `ck_san_pham_gia` in the message identifies which rule was violated.

### 1.1. What Does CHECK Validate?

| Business Rule | Illustrative CHECK Expression |
|---|---|
| Quantity must be positive | `CHECK (so_luong > 0)` |
| Price is non-negative | `CHECK (gia >= 0)` |
| Score within 0–100 | `CHECK (diem BETWEEN 0 AND 100)` |
| Status belongs to an allowed list | `CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED'))` |
| Valid discount percentage | `CHECK (ty_le_giam >= 0 AND ty_le_giam <= 100)` |
| End date on or after start date | `CHECK (ngay_ket_thuc >= ngay_bat_dau)` |
| Discount does not exceed order value | `CHECK (giam_gia <= so_luong * don_gia)` |
| Paid order must have a payment date | `CHECK (trang_thai <> 'PAID' OR ngay_thanh_toan IS NOT NULL)` |

Some examples inspect a single column; the last ones compare multiple columns within **the same row**. `CHECK` is not meant to count data across other rows or look up reference tables.

### 1.2. How CHECK Differs from Other Constraints

| Constraint | Primary Responsibility | Example |
|---|---|---|
| `NOT NULL` | Requires a column to have a value | `email VARCHAR(255) NOT NULL` |
| `UNIQUE` | Forbids duplicate column or tuple values per DBMS semantics | `UNIQUE (email)` |
| `PRIMARY KEY` | Uniquely identifies each row, non-NULL | `PRIMARY KEY (id)` |
| `FOREIGN KEY` | Ensures a value references a valid key in another table | `FOREIGN KEY (khach_hang_id) REFERENCES khach_hang(id)` |
| `CHECK` | Validates a domain and intra-row relationship expression | `CHECK (gia >= 0)` |
| `DEFAULT` | Supplies a value when an insert omits the column | `DEFAULT 0` |

`CHECK` can express rules that data types or keys cannot guarantee on their own. However, use the right specialized constraint: **do not replace a foreign key with `CHECK`**, and do not try to use `CHECK` to replace `UNIQUE` across multiple rows.

## 2. Most Important Concept: CHECK and Three-Valued Logic

SQL has three outcomes when evaluating a predicate:

- **TRUE**: the expression holds.
- **FALSE**: the expression fails.
- **UNKNOWN**: whether it is true or false cannot be determined, usually due to `NULL`.

In PostgreSQL and many relational DBMSs, the `CHECK` rule is:

| Expression Result | Does the row pass CHECK? |
|---|---|
| TRUE | Yes |
| FALSE | **No** — violates CHECK |
| UNKNOWN / NULL | Yes, under standard CHECK semantics |

This is a very common point of confusion. `CHECK` **does not require the expression to always be TRUE**; it only rejects a row when the expression evaluates to **FALSE**. Therefore:

~~~sql
CREATE TABLE diem_demo (
    id INTEGER PRIMARY KEY,
    diem INTEGER CHECK (diem BETWEEN 0 AND 100)
);
~~~

The following statements illustrate:

~~~sql
INSERT INTO diem_demo VALUES (1, 80);    -- Valid: TRUE
INSERT INTO diem_demo VALUES (2, 150);   -- Rejected: FALSE
INSERT INTO diem_demo VALUES (3, NULL);  -- Valid: UNKNOWN
~~~

The expression `NULL BETWEEN 0 AND 100` evaluates to `UNKNOWN`, so `CHECK` does not reject the third row.

### 2.1. Add NOT NULL If a Value Is Mandatory

~~~sql
CREATE TABLE diem_bat_buoc (
    id INTEGER PRIMARY KEY,
    diem INTEGER NOT NULL
        CONSTRAINT ck_diem_bat_buoc
        CHECK (diem BETWEEN 0 AND 100)
);
~~~

The two constraints are independent:

1. `NOT NULL` rejects missing data.
2. `CHECK (diem BETWEEN 0 AND 100)` rejects out-of-range data.

For example, `diem = NULL` violates `NOT NULL`; `diem = 150` violates `CHECK`.

You could write `CHECK (diem IS NOT NULL AND diem BETWEEN 0 AND 100)` so the expression evaluates to FALSE on NULL, but using a separate `NOT NULL` is clearer and directly recognized by tools and optimizers.

### 2.2. Why Not Write CHECK (x = NULL)?

In standard SQL, the comparison `x = NULL` yields `UNKNOWN`, even when `x` itself is `NULL`. Hence:

~~~sql
-- Wrong intent: cannot enforce that x must be NULL this way.
CHECK (x = NULL)
~~~

does not express the intended rule. Use:

~~~sql
CHECK (x IS NULL)
~~~

if business rules genuinely require `x` to be `NULL`, or `NOT NULL` if business rules require `x` to have a value.

### 2.3. NULL in Multi-Column CHECKs

Example:

~~~sql
CHECK (ngay_ket_thuc >= ngay_bat_dau)
~~~

If both dates are non-NULL, the condition checks ordering as intended. However, if `ngay_ket_thuc` is `NULL`, the comparison evaluates to `UNKNOWN` and the row **is allowed** to exist.

That may be **correct** if the end date is optional. If both dates are mandatory, put `NOT NULL` on both columns.

When designing a `CHECK`, ask: **"Which fields are allowed to be NULL? If one field is NULL, should the rule reject the row?"**

## 3. Column-Level vs. Table-Level CHECK Syntax

### 3.1. Column-Level CHECK Immediately After the Column

~~~sql
CREATE TABLE kho_demo (
    id INTEGER PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong >= 0),
    gia_nhap NUMERIC(12,2) NOT NULL CHECK (gia_nhap >= 0)
);
~~~

This form is concise and fits rules involving only one column.

### 3.2. Table-Level CHECK

~~~sql
CREATE TABLE kho_demo_co_ten (
    id INTEGER PRIMARY KEY,
    so_luong INTEGER NOT NULL,
    gia_nhap NUMERIC(12,2) NOT NULL,
    CONSTRAINT ck_kho_so_luong
        CHECK (so_luong >= 0),
    CONSTRAINT ck_kho_gia_nhap
        CHECK (gia_nhap >= 0)
);
~~~

Table-level constraints are explicitly named with `CONSTRAINT name`. Naming helps identify the rule in error messages and in `ALTER TABLE ... DROP CONSTRAINT` statements.

### 3.3. CHECK Comparing Multiple Columns

~~~sql
CREATE TABLE chuong_trinh_giam_gia (
    id INTEGER PRIMARY KEY,
    ngay_bat_dau DATE NOT NULL,
    ngay_ket_thuc DATE NOT NULL,
    ty_le_giam NUMERIC(5,2) NOT NULL,
    CONSTRAINT ck_ngay_chuong_trinh
        CHECK (ngay_ket_thuc >= ngay_bat_dau),
    CONSTRAINT ck_ty_le_giam
        CHECK (ty_le_giam BETWEEN 0 AND 100)
);
~~~

`ck_ngay_chuong_trinh` compares **two columns of the same row**. You do not need a foreign key just to verify that the end date is not before the start date.

~~~sql
-- Valid.
INSERT INTO chuong_trinh_giam_gia
    (id, ngay_bat_dau, ngay_ket_thuc, ty_le_giam)
VALUES (1, DATE '2026-11-01', DATE '2026-11-30', 15);

-- Rejected: end date is earlier than start date.
INSERT INTO chuong_trinh_giam_gia
    (id, ngay_bat_dau, ngay_ket_thuc, ty_le_giam)
VALUES (2, DATE '2026-11-30', DATE '2026-11-01', 15);
~~~

The rule reads: "**every row** in the table must have an end date not earlier than its start date."

## 4. Using CHECK to Constrain Value Domains

A *domain* is the set of business-permitted values for an attribute. Data types provide only an initial boundary: `INTEGER` accepts negative numbers, yet `so_luong` may need to be greater than 0.

### 4.1. Numeric Ranges and Boundaries

~~~sql
CREATE TABLE danh_gia_demo (
    id INTEGER PRIMARY KEY,
    diem INTEGER NOT NULL
        CHECK (diem BETWEEN 1 AND 5),
    ty_le NUMERIC(5,2) NOT NULL
        CHECK (ty_le >= 0 AND ty_le <= 100)
);
~~~

`BETWEEN 1 AND 5` is inclusive of **both 1 and 5**. It is equivalent to `diem >= 1 AND diem <= 5` when operands have compatible types and no NULLs are involved.

| `diem` Value | Valid? | Explanation |
|---:|---|---|
| 1 | Yes | Lower bound is inclusive |
| 3 | Yes | Within range |
| 5 | Yes | Upper bound is inclusive |
| 0 | No | Below 1 |
| 6 | No | Above 5 |
| NULL | No | Due to `NOT NULL` |

When constraining percentages or monetary amounts, pay attention to numeric types and precision. `NUMERIC(5,2)` controls numeric representation, while `CHECK` enforces the business rule.

### 4.2. List of Allowed States Using IN

~~~sql
CREATE TABLE ve_demo (
    id INTEGER PRIMARY KEY,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'NEW',
    CONSTRAINT ck_ve_trang_thai
        CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED'))
);
~~~

With this design, only the three listed states are allowed per DBMS string comparison rules.

~~~sql
INSERT INTO ve_demo (id, trang_thai)
VALUES (1, 'PAID');       -- Valid.

INSERT INTO ve_demo (id, trang_thai)
VALUES (2, 'REFUNDED');   -- Rejected unless CHECK is expanded.
~~~

An `IN (...)` list works well for a relatively small, stable set of states. If states carry many attributes of their own, change frequently, or require relational joins to a state table, use a lookup table with a `FOREIGN KEY`. Do not try to use `CHECK` to query another lookup table.

### 4.3. Constraining String Length or Format

~~~sql
CREATE TABLE ma_khuyen_mai_demo (
    id INTEGER PRIMARY KEY,
    ma VARCHAR(30) NOT NULL,
    CONSTRAINT ck_ma_khuyen_mai_khong_trong
        CHECK (char_length(trim(ma)) > 0)
);
~~~

This condition rejects empty strings or whitespace-only strings per PostgreSQL's `trim` behavior. `NOT NULL` alone does not reject the empty string `''`.

When you want to enforce a character pattern, PostgreSQL provides regular-expression operators:

~~~sql
CREATE TABLE ma_van_don_demo (
    id INTEGER PRIMARY KEY,
    ma VARCHAR(20) NOT NULL,
    CONSTRAINT ck_ma_van_don
        CHECK (ma ~ '^[A-Z]{2}-[0-9]{4}$')
);
~~~

For instance, `AB-1234` passes this expression, whereas `A-1234` does not. `~` is PostgreSQL regex syntax, not a SQL operator with identical syntax across all DBMSs. Pattern-based `CHECK`s only verify syntactic format by convention; they do not replace verifying whether a code was genuinely issued by an external system.

### 4.4. Distinguishing CHECK from ENUM Types or Reference Tables

There are three ways to model states:

- **CHECK + string type**: readable, suited to small and stable value sets.
- **DBMS-supported ENUM type**: allowed values live in a custom type definition; adding values and portability differ across engines.
- **Lookup table + FOREIGN KEY**: each state has its own row and can hold descriptions, display order, or metadata.

Do not assume one approach is best for every business domain. Consider how often states change, administrative permissions, JOIN needs, and DBMS portability.

## 5. CHECK for Multi-Column Relationships

This is where `CHECK` is especially valuable. Each individual value may look valid on its own, yet **the combination of values is invalid**.

### 5.1. Start Date and End Date

~~~sql
CREATE TABLE hop_dong_demo (
    id INTEGER PRIMARY KEY,
    ngay_bat_dau DATE NOT NULL,
    ngay_ket_thuc DATE,
    CONSTRAINT ck_hop_dong_thoi_han
        CHECK (ngay_ket_thuc IS NULL
               OR ngay_ket_thuc >= ngay_bat_dau)
);
~~~

This design clearly expresses:

- Start date is mandatory.
- End date may be undetermined.
- If an end date is provided, it must be on or after the start date.

Examples:

| ngay_bat_dau | ngay_ket_thuc | Valid? |
|---|---|---|
| 2026-01-01 | 2026-12-31 | Yes |
| 2026-01-01 | 2026-01-01 | Yes |
| 2026-06-01 | 2026-05-31 | No |
| 2026-01-01 | NULL | Yes |

Because `ngay_bat_dau` has `NOT NULL`, cases with a missing start date cannot occur. If business rules require both dates to be present together or absent together, a different expression is needed.

### 5.2. Two Columns Both NULL or Both Present

Suppose scheduling is optional: if scheduled, **both** start time and end time must be present, and end time must be after start time.

~~~sql
CREATE TABLE lich_hen_demo (
    id INTEGER PRIMARY KEY,
    bat_dau_luc TIMESTAMP,
    ket_thuc_luc TIMESTAMP,
    CONSTRAINT ck_lich_hen_cap_thoi_diem
        CHECK (
            (bat_dau_luc IS NULL AND ket_thuc_luc IS NULL)
            OR
            (bat_dau_luc IS NOT NULL
             AND ket_thuc_luc IS NOT NULL
             AND ket_thuc_luc > bat_dau_luc)
        )
);
~~~

| bat_dau_luc | ket_thuc_luc | Valid? |
|---|---|---|
| NULL | NULL | Yes — not yet scheduled |
| 09:00 | 10:00 same day | Yes |
| 09:00 | 09:00 same day | No |
| 10:00 | 09:00 same day | No |
| 09:00 | NULL | No |
| NULL | 10:00 | No |

Writing `IS NULL` and `IS NOT NULL` explicitly prevents `UNKNOWN` from accidentally slipping past `CHECK`. This enforces **completeness of a group of columns**.

### 5.3. Discount Amount Not Exceeding Gross Total

~~~sql
CREATE TABLE dong_hang_demo (
    id INTEGER PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12,2) NOT NULL CHECK (don_gia >= 0),
    giam_gia NUMERIC(12,2) NOT NULL DEFAULT 0,
    CONSTRAINT ck_dong_hang_giam_gia
        CHECK (giam_gia >= 0
               AND giam_gia <= so_luong * don_gia)
);
~~~

Suppose `so_luong = 2` and `don_gia = 100000`, so the gross total is `200000`. Then `giam_gia = 50000` is valid, while `giam_gia = 250000` is rejected.

The `CHECK` condition is re-evaluated whenever **any referenced column changes**. For example, reducing quantity from 2 to 1 while keeping a discount of 150000 makes the row invalid and the `UPDATE` is rejected.

If the total amount were stored as a derived column, consider a *generated column* or computing it at query time rather than maintaining redundant values that can drift out of sync. `CHECK` guards relationships, but does not compute or update values for you.

### 5.4. "If A Then B" Conditions

Example: **an order with status PAID must have a payment date**.

~~~sql
CREATE TABLE thanh_toan_demo (
    id INTEGER PRIMARY KEY,
    trang_thai VARCHAR(20) NOT NULL
        CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED')),
    ngay_thanh_toan DATE,
    CONSTRAINT ck_paid_can_ngay
        CHECK (
            trang_thai <> 'PAID'
            OR ngay_thanh_toan IS NOT NULL
        )
);
~~~

This is the logical form of material implication:

\[
A \Rightarrow B \equiv \neg A \lor B
\]

Where A is "`trang_thai = 'PAID'`", and B is "`ngay_thanh_toan IS NOT NULL`".

| trang_thai | ngay_thanh_toan | Valid? |
|---|---|---|
| NEW | NULL | Yes |
| NEW | 2026-11-10 | Yes under the current rule |
| PAID | 2026-11-10 | Yes |
| PAID | NULL | **No** |
| CANCELLED | NULL | Yes |

Notice that the `CHECK` above **enforces only a one-way condition**: `PAID` requires a date, whereas having a date does not force the status to be `PAID`. If business rules require **two-way equivalence**, use the stronger rule:

~~~sql
CONSTRAINT ck_paid_iff_ngay
CHECK (
    (trang_thai = 'PAID' AND ngay_thanh_toan IS NOT NULL)
    OR
    (trang_thai <> 'PAID' AND ngay_thanh_toan IS NULL)
)
~~~

This is a **constraint clause to place inside `CREATE`/`ALTER TABLE`**, not a standalone SQL statement. Because `trang_thai` is `NOT NULL`, comparisons with `'PAID'` never yield `UNKNOWN`.

### 5.5. Exactly One of Two Columns Must Have a Value

Suppose a contact needs **either an email or a phone number, but not both at once**:

~~~sql
CREATE TABLE kenh_lien_he_demo (
    id INTEGER PRIMARY KEY,
    email VARCHAR(255),
    dien_thoai VARCHAR(30),
    CONSTRAINT ck_chon_dung_mot_kenh
        CHECK (
            (email IS NOT NULL AND dien_thoai IS NULL)
            OR
            (email IS NULL AND dien_thoai IS NOT NULL)
        )
);
~~~

| email | dien_thoai | Valid? |
|---|---|---|
| 'a@example.test' | NULL | Yes |
| NULL | '0900000000' | Yes |
| NULL | NULL | No |
| 'a@example.test' | '0900000000' | No |

This is an **XOR (exclusive OR)** relationship. If only **at least one** of the two columns must be present and having both is allowed, use:

~~~sql
CHECK (email IS NOT NULL OR dien_thoai IS NOT NULL)
~~~

If you only use `IS NOT NULL`, the empty string `''` is still treated as present in PostgreSQL. When empty/whitespace strings must also be excluded, combine with string-content rules.

### 5.6. Rules Depending on a Discriminator Column

Suppose customers have two types: `PERSONAL` and `BUSINESS`. Only businesses must have a tax ID; individuals do not use this column.

~~~sql
CREATE TABLE khach_hang_loai_demo (
    id INTEGER PRIMARY KEY,
    loai VARCHAR(20) NOT NULL
        CHECK (loai IN ('PERSONAL', 'BUSINESS')),
    ma_so_thue VARCHAR(30),
    CONSTRAINT ck_ma_so_thue_theo_loai
        CHECK (
            (loai = 'BUSINESS' AND ma_so_thue IS NOT NULL)
            OR
            (loai = 'PERSONAL' AND ma_so_thue IS NULL)
        )
);
~~~

A business with a tax ID will be valid; a business without one will be rejected. An individual with a tax ID is also rejected **under this lesson's hypothetical model**. If real business rules allow individuals to have tax IDs, change the rule rather than rigidly copying the example.

The same rule can be written using `CASE`:

~~~sql
CONSTRAINT ck_ma_so_thue_theo_loai
CHECK (
    CASE
        WHEN loai = 'BUSINESS'
            THEN ma_so_thue IS NOT NULL
        ELSE ma_so_thue IS NULL
    END
)
~~~

These are two ways of expressing **the same requirement in this example**; choose whichever is easiest for readers to understand. For more complex rules, multiple independent `CHECK`s with clear names are usually easier to maintain than one very long expression.

## 6. Complete Hands-On Table Set: Orders

This section uses PostgreSQL. Run it in a **test database** that does not yet have a `check_lab` schema; do not create or drop these objects in a system containing data you need to preserve.

### 6.1. Creating the Schema and Table

~~~sql
CREATE SCHEMA check_lab;

CREATE TABLE check_lab.don_hang (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    ma_don VARCHAR(30) NOT NULL UNIQUE,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'NEW',
    so_luong INTEGER NOT NULL,
    don_gia NUMERIC(12,2) NOT NULL,
    giam_gia NUMERIC(12,2) NOT NULL DEFAULT 0,
    ngay_dat DATE NOT NULL,
    ngay_giao DATE,
    ngay_thanh_toan DATE,

    CONSTRAINT ck_don_trang_thai
        CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED')),

    CONSTRAINT ck_don_so_luong
        CHECK (so_luong > 0),

    CONSTRAINT ck_don_don_gia
        CHECK (don_gia >= 0),

    CONSTRAINT ck_don_giam_gia
        CHECK (giam_gia >= 0
               AND giam_gia <= so_luong * don_gia),

    CONSTRAINT ck_don_ngay_giao
        CHECK (ngay_giao IS NULL
               OR ngay_giao >= ngay_dat),

    CONSTRAINT ck_don_paid
        CHECK (trang_thai <> 'PAID'
               OR ngay_thanh_toan IS NOT NULL)
);
~~~

This table has the following layers of protection:

1. `PRIMARY KEY` guarantees a unique ID.
2. `UNIQUE` guarantees distinct order codes.
3. `NOT NULL` requires core fields.
4. `CHECK` constrains status, quantity, and price.
5. Multi-column `CHECK`s enforce discount limits and date ordering.
6. Conditional `CHECK` ensures `PAID` orders have a payment date.

### 6.2. Valid Data

~~~sql
INSERT INTO check_lab.don_hang (
    ma_don, trang_thai, so_luong, don_gia, giam_gia,
    ngay_dat, ngay_giao, ngay_thanh_toan
)
VALUES
    (
        'DH-001', 'NEW', 2, 120000, 10000,
        DATE '2026-11-10', NULL, NULL
    ),
    (
        'DH-002', 'PAID', 1, 30000, 0,
        DATE '2026-11-11', DATE '2026-11-13',
        DATE '2026-11-11'
    ),
    (
        'DH-003', 'CANCELLED', 3, 15000, 0,
        DATE '2026-11-12', NULL, NULL
    );
~~~

Inspect the data and net totals after discount:

~~~sql
SELECT
    ma_don,
    trang_thai,
    so_luong,
    don_gia,
    giam_gia,
    so_luong * don_gia - giam_gia AS thanh_tien,
    ngay_dat,
    ngay_giao,
    ngay_thanh_toan
FROM check_lab.don_hang
ORDER BY ma_don;
~~~

| ma_don | trang_thai | so_luong | don_gia | giam_gia | thanh_tien |
|---|---|---:|---:|---:|---:|
| DH-001 | NEW | 2 | 120000 | 10000 | 230000 |
| DH-002 | PAID | 1 | 30000 | 0 | 30000 |
| DH-003 | CANCELLED | 3 | 15000 | 0 | 45000 |

The `CANCELLED` row still shows a `thanh_tien` computed from the numeric columns: this query demonstrates arithmetic, **not that the customer actually owes money on a cancelled order**. If you need rules for revenue or refund calculation, model them explicitly per business rules.

### 6.3. Observing Errors for Each Constraint

Run **each statement individually in autocommit mode** or explicitly use transactions/savepoints, because an error inside a PostgreSQL transaction causes subsequent statements to be rejected until rollback.

~~~sql
-- Domain violation: so_luong must be > 0.
INSERT INTO check_lab.don_hang
    (ma_don, so_luong, don_gia, ngay_dat)
VALUES ('DH-BAD-QTY', 0, 10000, DATE '2026-11-14');
~~~

~~~sql
-- Multi-column relationship violation: discount exceeds 2 * 10000.
INSERT INTO check_lab.don_hang
    (ma_don, so_luong, don_gia, giam_gia, ngay_dat)
VALUES ('DH-BAD-DISCOUNT', 2, 10000, 30000, DATE '2026-11-14');
~~~

~~~sql
-- Violates rule that PAID orders must have a payment date.
INSERT INTO check_lab.don_hang
    (ma_don, trang_thai, so_luong, don_gia, ngay_dat)
VALUES ('DH-BAD-PAID', 'PAID', 1, 10000, DATE '2026-11-14');
~~~

~~~sql
-- Date ordering violation.
INSERT INTO check_lab.don_hang
    (ma_don, so_luong, don_gia, ngay_dat, ngay_giao)
VALUES (
    'DH-BAD-DATE', 1, 10000,
    DATE '2026-11-14', DATE '2026-11-12'
);
~~~

PostgreSQL reports a `CHECK` violation and will name `ck_don_so_luong`, `ck_don_giam_gia`, `ck_don_paid`, or `ck_don_ngay_giao` accordingly. None of the failing statements will add an invalid row to the table.

### 6.4. CHECK Is Also Evaluated on UPDATE

~~~sql
-- Valid: delivery date is not before order date.
UPDATE check_lab.don_hang
SET ngay_giao = DATE '2026-11-12'
WHERE ma_don = 'DH-001';
~~~

Then:

~~~sql
-- Rejected: delivery date is earlier than order date.
UPDATE check_lab.don_hang
SET ngay_giao = DATE '2026-11-09'
WHERE ma_don = 'DH-001';
~~~

`CHECK` guards **the final state of the row after each checked statement**, not only initial inserts. When updating multiple interdependent columns of **the same row in an `UPDATE`**, put all valid final values together in one statement:

~~~sql
UPDATE check_lab.don_hang
SET trang_thai = 'PAID',
    ngay_thanh_toan = DATE '2026-11-12'
WHERE ma_don = 'DH-001';
~~~

This statement is valid. Conversely, an `UPDATE` that only changes `trang_thai` to `'PAID'` while `ngay_thanh_toan` is `NULL` will be rejected; you cannot rely on "the next statement will fill in the date" to let a row temporarily exist in a `CHECK`-violating state.

### 6.5. What If One Statement Modifies Many Rows?

~~~sql
-- Demonstrates the risk: if the result produces any row violating CHECK,
-- PostgreSQL rejects the entire statement.
UPDATE check_lab.don_hang
SET giam_gia = 999999;
~~~

With the sample data, that discount exceeds the gross total for multiple rows. In PostgreSQL, a multi-row update statement is atomic: if `CHECK` fails, **no partial update from that statement is committed**. This is one reason to enforce integrity rules in the database instead of checking rows one by one only in the UI.

## 7. Adding CHECK to an Existing Table

In real systems, you often encounter tables that already hold data and later need tighter constraints.

### 7.1. ALTER TABLE ADD CONSTRAINT

Suppose table `nhan_vien_demo` already has column `luong`:

~~~sql
CREATE TABLE nhan_vien_demo (
    id INTEGER PRIMARY KEY,
    luong NUMERIC(12,2)
);
~~~

To add a non-negative salary rule:

~~~sql
ALTER TABLE nhan_vien_demo
ADD CONSTRAINT ck_nhan_vien_luong
CHECK (luong >= 0);
~~~

Because `luong` does not yet have `NOT NULL`, `NULL` is still accepted. If business rules require salary to be mandatory, you can add `NOT NULL` after handling any missing values:

~~~sql
ALTER TABLE nhan_vien_demo
ALTER COLUMN luong SET NOT NULL;
~~~

### 7.2. When Existing Data Already Violates the Rule

Example:

~~~sql
INSERT INTO nhan_vien_demo (id, luong)
VALUES (1, 12000000), (2, -100000);
~~~

If you add the `CHECK` while the table still contains a negative-salary row, standard constraint creation in PostgreSQL fails. You need to find and resolve old records according to business rules before applying the `CHECK`.

Diagnostic query for this example:

~~~sql
SELECT id, luong
FROM nhan_vien_demo
WHERE luong < 0;
~~~

If `NULL` is also disallowed, also check:

~~~sql
SELECT id, luong
FROM nhan_vien_demo
WHERE luong IS NULL;
~~~

Do not mechanically overwrite negative numbers with `0` without knowing whether they were data-entry mistakes, adjustments, or another business rule. Confirm the semantics before migrating.

### 7.3. PostgreSQL: NOT VALID and VALIDATE CONSTRAINT

For large tables, PostgreSQL allows adding a `CHECK` without **scanning and verifying all existing rows** during creation:

~~~sql
ALTER TABLE nhan_vien_demo
ADD CONSTRAINT ck_nhan_vien_luong
CHECK (luong >= 0) NOT VALID;
~~~

After adding with `NOT VALID`:

- **Pre-existing** data may still violate the constraint.
- **Newly inserted** rows and **updated** rows must obey the `CHECK`.
- The constraint is not yet marked as validated for the entire table.

Once old rows have been cleaned up, run:

~~~sql
ALTER TABLE nhan_vien_demo
VALIDATE CONSTRAINT ck_nhan_vien_luong;
~~~

If violating rows remain, validation fails and cleanup must continue. Using `NOT VALID` is a PostgreSQL migration mechanism; **it does not disable `CHECK` for new writes**.

Note for this example: pick **one** way to add the constraint—either directly as in Section 7.1, **or** with `NOT VALID` as in Section 7.3. Do not run both with the same name on a table that already has that constraint, or you will hit a duplicate constraint name error.

### 7.4. Changing or Dropping an Existing CHECK

In PostgreSQL, when a `CHECK` expression needs to be modified, a common approach is a controlled migration to **drop the old constraint and add the new constraint**:

~~~sql
-- Example only, when changing the allowed salary range.
ALTER TABLE nhan_vien_demo
DROP CONSTRAINT ck_nhan_vien_luong;

ALTER TABLE nhan_vien_demo
ADD CONSTRAINT ck_nhan_vien_luong
CHECK (luong BETWEEN 0 AND 1000000000);
~~~

In production, consider executing the appropriate steps inside a transaction, verifying data beforehand, and avoiding a window where invalid writes could slip in. Changing a `CHECK` can affect existing application `INSERT`/`UPDATE` statements.

If you only want to rename a constraint while keeping the rule, PostgreSQL also supports:

~~~sql
ALTER TABLE nhan_vien_demo
RENAME CONSTRAINT ck_nhan_vien_luong
TO ck_nhan_vien_luong_hop_le;
~~~

Never rename or relax a rule just because an error occurred: examine the offending record and business goal first.

## 8. CHECK Cannot Replace Every Integrity Rule

A standard `CHECK` is evaluated on **a single row**. Some requirements require reading other rows, coordinating across concurrent transactions, or comparing multiple rows; that is not the appropriate role for `CHECK`.

### 8.1. Do Not Use CHECK to Look Up Data in Another Table

Example requirement: "`don_hang.khach_hang_id` must point to an existing customer."

That is the job of `FOREIGN KEY`:

~~~sql
CREATE TABLE khach_hang_fk_demo (
    id INTEGER PRIMARY KEY,
    ten VARCHAR(100) NOT NULL
);

CREATE TABLE don_hang_fk_demo (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL,
    CONSTRAINT fk_don_khach
        FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang_fk_demo(id)
);
~~~

Do not try to write `CHECK (EXISTS (SELECT ...))` in PostgreSQL: `CHECK` does not support subqueries referencing other tables in that manner. Even if a system permits calling a user-defined function from `CHECK`, having that function read data outside the row creates consistency issues when related rows change.

### 8.2. Do Not Use CHECK to Prevent Duplicates Across Rows

Requirement: "emails must not duplicate" is the job of `UNIQUE`:

~~~sql
CREATE TABLE nguoi_dung_unique_demo (
    id INTEGER PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);
~~~

`CHECK` only sees the current row's condition, so it cannot guarantee a new email does not match another row.

### 8.3. Do Not Use CHECK to Limit Row Counts per Group

Example: "each department may have at most 10 employees." This condition requires **counting other rows** and can be affected by concurrent writes. You need an appropriate control mechanism: locked transactions, triggers, a specialized data model, or application-level coordination with proper concurrency guarantees. A row-level `CHECK` cannot directly express "COUNT per department does not exceed 10."

### 8.4. Do Not Use CHECK to Compare Against Continuously Changing Time

A common idea:

~~~sql
-- Do not put a time-varying rule into a static CHECK constraint.
CHECK (ngay_het_han >= CURRENT_DATE)
~~~

Suppose the condition passes today; tomorrow the row can become "expired" without anyone updating the row. `CHECK` is typically evaluated **when data is written**, not continuously re-evaluated as time passes. PostgreSQL also assumes `CHECK` expressions are immutable with respect to the row's data for integrity purposes. Predicates depending on current time, session settings, or external state can cause inconsistencies.

If the requirement is "at creation time, expiration date must not be in the past," validate at the operation point, or use a trigger/appropriate mechanism when the database must enforce it with controlled timing. To know **whether a record is currently expired**, querying `ngay_het_han < CURRENT_DATE` is a read-time question—not something requiring daily `CHECK` updates.

### 8.5. Do Not Hide Out-of-Row Conditions Inside Custom Functions

PostgreSQL allows `CHECK` to call certain functions, but the engine treats `CHECK` as a stable expression over the row's values. If a function reads another table, depends on external state, or later changes behavior, already-stored rows may violate the rule without PostgreSQL automatically re-checking them.

Whenever modifying the body of a function used in a `CHECK`, plan data re-validation and constraint management carefully, especially across backup/restore. Rules depending only on current-row columns and clearly deterministic functions are much safer and easier to reason about.

### 8.6. CHECK Is Not a Transaction-Wide Rule

In PostgreSQL, `CHECK` is not a constraint type that can be marked `DEFERRABLE` to wait until `COMMIT` like some other constraints. A row must satisfy `CHECK` at the moment the statement is checked.

If two interdependent columns must change together, update them **in a single statement** to a valid final state. If a workflow genuinely requires passing through an intermediate violating state across separate statements, redesign the workflow or constraint mechanism accordingly; do not assume `SET CONSTRAINTS ALL DEFERRED` defers PostgreSQL `CHECK`s.

## 9. Enforcing CHECK in a Multi-Application Environment

### 9.1. Why Application Validation Alone Is Not Enough

A web app may validate quantity before sending an `INSERT`:

~~~text
Form/UI checks so_luong > 0
            ↓
API checks so_luong > 0
            ↓
Database CHECK (so_luong > 0)
~~~

Many write paths may exist: web app, data import jobs, operational scripts, other APIs, admin tools. Database `CHECK` protects the rule even when one write path lacks the same validation logic.

However, having only the database reject bad data does not provide a good user experience. The application should still return clear messages—such as "Quantity must be greater than 0"—while properly handling database exceptions.

### 9.2. CHECK Works with UPDATE and Bulk Writes

Not only `INSERT`, an `UPDATE` must also satisfy `CHECK`. In PostgreSQL, if a multi-row write statement causes at least one row to violate a constraint, the statement is rejected and no partial update from that statement is applied.

Depending on each DBMS's bulk-load mode, batch ingestion may use special mechanisms; verify that constraints remain enforced and no check-bypass flags are active. When verifying data quality, never assume an import "succeeded cleanly" without checking warnings and constraint validation settings.

### 9.3. CHECK and Transactions

PostgreSQL example:

~~~sql
BEGIN;

UPDATE check_lab.don_hang
SET trang_thai = 'PAID'
WHERE ma_don = 'DH-003';

-- Row DH-003 has NULL ngay_thanh_toan:
-- UPDATE fails due to ck_don_paid.

ROLLBACK;
~~~

An error inside a PostgreSQL transaction typically puts the transaction into an aborted state, and you must `ROLLBACK` (or roll back to an appropriate savepoint) to continue working.

For statements in this lesson that are meant to fail, execute each one separately or use savepoints if you want to inspect multiple errors in one session.

### 9.4. Avoid Overloading CHECK into Unreadable Expressions

A giant `CHECK` combining many unrelated rules is hard to diagnose and hard to maintain. If rules can be separated independently, use distinctly named constraints:

~~~sql
CONSTRAINT ck_gia CHECK (gia >= 0),
CONSTRAINT ck_so_luong CHECK (so_luong > 0),
CONSTRAINT ck_giam_gia
    CHECK (giam_gia >= 0 AND giam_gia <= gia * so_luong)
~~~

These are **clauses to declare inside `CREATE TABLE`**, not standalone SQL. Splitting them makes it immediately clear which exact rule was violated.

## 10. Reading and Investigating CHECK Errors

Example when a write statement breaks a rule in PostgreSQL:

~~~text
ERROR: new row for relation "don_hang" violates check constraint "ck_don_giam_gia"
DETAIL: Failing row contains (...)
SQLSTATE: 23514
~~~

Not every client displays the full `DETAIL` or `SQLSTATE`. You may need to expand error details in your IDE or SQL client.

When encountering an error:

1. **Identify which constraint failed** from the error message and constraint name.
2. **Read the CHECK definition** to understand the valid range/condition.
3. **Inspect the input columns** and prior row values if it was an `UPDATE`.
4. **Check for NULLs, boundary values, and units** (e.g., 0–1 vs. 0–100 for percentages).
5. **Fix the data or business logic** per agreed rules; only alter the `CHECK` if the business rule itself truly changed.
6. **Check transaction state**: an earlier error can cause subsequent statements to be rejected because the transaction is already aborted.

### 10.1. Inspecting Constraint Definitions in PostgreSQL

The catalog query below retrieves all `CHECK` constraints on a sample table:

~~~sql
SELECT
    c.conname AS ten_rang_buoc,
    pg_get_constraintdef(c.oid) AS dinh_nghia
FROM pg_constraint AS c
JOIN pg_class AS t
    ON t.oid = c.conrelid
JOIN pg_namespace AS n
    ON n.oid = t.relnamespace
WHERE n.nspname = 'check_lab'
  AND t.relname = 'don_hang'
  AND c.contype = 'c'
ORDER BY c.conname;
~~~

This uses PostgreSQL-specific system catalogs. In `psql`, the meta-command:

~~~text
\d check_lab.don_hang
~~~

also shows columns and constraints. `\d` is not standard SQL, so it will not run in every DB client.

### 10.2. Distinguishing CHECK Errors from Other Constraint Errors

| Scenario Example | Constraint Usually Reporting the Error |
|---|---|
| `so_luong = -1` | CHECK |
| `so_luong = NULL` on a NOT NULL column | NOT NULL |
| Two rows have the same `ma_don` | UNIQUE |
| Two rows have the same `id` | PRIMARY KEY |
| `khach_hang_id` points to a nonexistent ID | FOREIGN KEY |
| Numeric column receives a non-numeric string | Type conversion error before CHECK evaluation |

Do not assume "invalid value" always means a `CHECK` error. The constraint name and error code tell you the exact validation layer involved.

## 11. CHECK Across SQL DBMSs

The logic-based semantics of `CHECK` are widespread, yet **support levels and specialized syntax depend on DBMS, version, and operating mode**.

| DBMS | Common Declaration Syntax | Notes |
|---|---|---|
| **PostgreSQL** | `CHECK (bieu_thuc)`, `CONSTRAINT ten CHECK (...)` | Supports column/table CHECKs; offers `NOT VALID` and `VALIDATE CONSTRAINT` |
| **MySQL** | `CHECK (bieu_thuc)` | Enforced normally only since MySQL **8.0.16**; older versions may parse and ignore it |
| **MariaDB** | `CHECK (bieu_thuc)` | Check enforcement depends on version; verify your exact version, especially on older systems |
| **SQL Server** | `CONSTRAINT ten CHECK (bieu_thuc)` | Supports `WITH CHECK`/`WITH NOCHECK` and constraint trust state |
| **Oracle** | `CONSTRAINT ten CHECK (bieu_thuc)` | Supports CHECK; has ENABLE/DISABLE and VALIDATE/NOVALIDATE options |
| **SQLite** | `CHECK (bieu_thuc)` in CREATE TABLE | CHECK is normally enforced, though pragmas can disable it; altering constraints on old tables typically requires rebuilding the table |

### 11.1. PostgreSQL

~~~sql
CREATE TABLE pg_check_demo (
    id INTEGER PRIMARY KEY,
    gia NUMERIC(12,2) NOT NULL,
    so_luong INTEGER NOT NULL,
    CONSTRAINT ck_pg_gia CHECK (gia >= 0),
    CONSTRAINT ck_pg_so_luong CHECK (so_luong > 0)
);
~~~

These rules are checked on `INSERT` and `UPDATE`. Nullable columns need explicit attention because `UNKNOWN` is not rejected by `CHECK`. PostgreSQL does not support subqueries inside `CHECK` to reference other rows or tables.

### 11.2. MySQL and MariaDB

Example on MySQL 8.0.16+:

~~~sql
CREATE TABLE mysql_check_demo (
    id INT PRIMARY KEY,
    so_luong INT NOT NULL,
    gia DECIMAL(12,2) NOT NULL,
    CONSTRAINT ck_mysql_so_luong CHECK (so_luong > 0),
    CONSTRAINT ck_mysql_gia CHECK (gia >= 0)
);
~~~

On very old MySQL versions, `CHECK` clauses may parse cleanly yet **not be enforced**; testing an invalid insert in a test environment verifies actual enforcement on your version. MySQL/MariaDB also have specific restrictions on which expressions are allowed inside `CHECK`.

In systems with special SQL modes or configurations, do not confuse `CHECK` with implicit type-conversion rules (such as converting strings to numbers). Checking post-conversion data can behave differently from what you expect given the raw input.

### 11.3. SQL Server

~~~sql
CREATE TABLE dbo.sqlserver_check_demo (
    id INT PRIMARY KEY,
    so_luong INT NOT NULL,
    gia DECIMAL(12,2) NOT NULL,
    CONSTRAINT ck_ss_so_luong CHECK (so_luong > 0),
    CONSTRAINT ck_ss_gia CHECK (gia >= 0)
);
~~~

SQL Server supports multi-column relationship checks:

~~~sql
CREATE TABLE dbo.ky_han_demo (
    id INT PRIMARY KEY,
    bat_dau DATE NOT NULL,
    ket_thuc DATE NOT NULL,
    CONSTRAINT ck_ss_ky_han CHECK (ket_thuc >= bat_dau)
);
~~~

SQL Server can have `CHECK` constraints in a **disabled** or **not trusted** state if options like `WITH NOCHECK` were used when handling legacy data. That affects enforcement and whether the optimizer can trust the constraint. Administrators must inspect actual constraint state before assuming all data is valid.

### 11.4. Oracle

~~~sql
CREATE TABLE oracle_check_demo (
    id NUMBER(10) PRIMARY KEY,
    so_luong NUMBER(10) NOT NULL,
    gia NUMBER(12,2) NOT NULL,
    CONSTRAINT ck_oracle_so_luong CHECK (so_luong > 0),
    CONSTRAINT ck_oracle_gia CHECK (gia >= 0)
);
~~~

Oracle supports multi-column `CHECK`s within the same row and provides management options such as `ENABLE`/`DISABLE` and `VALIDATE`/`NOVALIDATE` depending on version and syntax. `CHECK` cannot replace a foreign key when confirming a record exists in another table.

Note that Oracle SQL historically treats empty strings differently from PostgreSQL, so when writing `CHECK`s on string columns, verify the behavior of your actual version and column type.

### 11.5. SQLite

~~~sql
CREATE TABLE sqlite_check_demo (
    id INTEGER PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    gia NUMERIC NOT NULL CHECK (gia >= 0)
);
~~~

SQLite has a more flexible type system than many DBMSs and does not offer every `ALTER TABLE ... ADD CONSTRAINT` syntax available in PostgreSQL. When changing a `CHECK` on an existing table, the usual procedure is to create a new table with the new constraint, copy data, handle related FKs/indexes/triggers, and swap tables inside a transaction as supported by SQLite.

SQLite also has `PRAGMA ignore_check_constraints`, which can bypass `CHECK` enforcement when enabled. If inspecting a SQLite database that appears to accept constraint-violating data, check the table definition, runtime pragmas, and pre-existing data.

### 11.6. Do Not Copy Engine-Specific Syntax Verbatim to Another DBMS

The following details are not necessarily portable:

- PostgreSQL's `~` regex operator.
- PostgreSQL's `NOT VALID` and `VALIDATE CONSTRAINT`.
- SQL Server's `WITH NOCHECK`.
- `NUMERIC`, `DECIMAL` type names and implicit conversion behavior.
- `NULL` and empty-string handling.
- Adding or modifying `CHECK` via `ALTER TABLE`.
- Whether constraints can be disabled during data ingestion.

On a new DBMS, verify the version and test rules in a staging/test database before applying migrations.

## 12. Designing CHECK from Business Rules Instead of Arbitrary Conditions

A syntactically valid expression is not necessarily semantically right.

### 12.1. Define Boundaries Before Writing Expressions

Suppose a review score is on a 0–100 scale:

- If 0 and 100 are allowed, use `BETWEEN 0 AND 100`.
- If the score must be strictly greater than 0, use `diem > 0 AND diem <= 100`.
- If an ungraded score is allowed, the column can be nullable.
- If a score is mandatory, add `NOT NULL`.

"0 points" is different from "not graded yet," so do not mechanically substitute `0` for `NULL`.

### 12.2. Name Constraints to Reflect the Rule

A name like `ck_don_giam_gia` makes it immediately obvious that an error involves discounts. A name like `check1` or `constraint_123` is hard to trace when a table has many rules.

Some projects use naming conventions such as:

~~~text
ck_<table>_<meaning>
ck_don_hang_so_luong_duong
ck_don_hang_giam_gia_hop_le
ck_hop_dong_thoi_han
~~~

Naming conventions are optional, but keeping one consistent convention across a project helps.

### 12.3. Keep Units and Formulas Consistent

If `ty_le_giam` is stored as a **0–100 percentage**, the right `CHECK` is `BETWEEN 0 AND 100`. If stored as a **0–1 fraction**, the `CHECK` must be `BETWEEN 0 AND 1`. Both are valid as long as they are used consistently across database, application, and reports.

If an expression compares monetary amounts:

~~~sql
CHECK (giam_gia <= so_luong * don_gia)
~~~

ensure `giam_gia` and `don_gia` share the same currency and unit. `CHECK` cannot automatically detect two amounts in different currencies if you only store plain numbers.

### 12.4. Coordinate Dependencies When Changing State

Suppose the `PAID` rule requires a payment date. A state-transition operation should update the relevant fields together:

~~~sql
UPDATE check_lab.don_hang
SET trang_thai = 'PAID',
    ngay_thanh_toan = CURRENT_DATE
WHERE ma_don = 'DH-003';
~~~

In this example, using `CURRENT_DATE` to **assign the date at update time** is completely different from putting `CURRENT_DATE` inside a `CHECK` constraint for continuous date comparison. Once saved, `CHECK` only needs to verify that the payment date is not `NULL`.

## 13. Self-Practice Exercises

The exercises below can be run in a PostgreSQL test database. To avoid colliding with tables from earlier sections, each exercise uses distinct table names.

### Exercise 1. Checking Scores and NULL

Given the table:

~~~sql
CREATE TABLE bai1_diem (
    id INTEGER PRIMARY KEY,
    diem INTEGER CHECK (diem BETWEEN 0 AND 10)
);
~~~

Predict which statements are valid:

~~~sql
INSERT INTO bai1_diem VALUES (1, 0);
INSERT INTO bai1_diem VALUES (2, 10);
INSERT INTO bai1_diem VALUES (3, 11);
INSERT INTO bai1_diem VALUES (4, NULL);
~~~

**Answer:** rows 1 and 2 are valid because `BETWEEN` is inclusive of both bounds; row 3 violates `CHECK`; row 4 is still valid because `CHECK` evaluates to `UNKNOWN` on `NULL`. To reject row 4, add `NOT NULL`.

### Exercise 2. Optional Time Window

An event has columns `bat_dau_luc` and `ket_thuc_luc`. Requirement: either both are `NULL` (not yet scheduled), or both have values and end time is strictly later than start time.

Write the table with `CHECK`.

**Solution:**

~~~sql
CREATE TABLE bai2_su_kien (
    id INTEGER PRIMARY KEY,
    bat_dau_luc TIMESTAMP,
    ket_thuc_luc TIMESTAMP,
    CONSTRAINT ck_bai2_cap_thoi_gian
        CHECK (
            (bat_dau_luc IS NULL AND ket_thuc_luc IS NULL)
            OR
            (bat_dau_luc IS NOT NULL
             AND ket_thuc_luc IS NOT NULL
             AND ket_thuc_luc > bat_dau_luc)
        )
);
~~~

If one column has a value and the other is `NULL`, both `OR` branches evaluate to FALSE and the row is rejected.

### Exercise 3. Exactly One Payment Method

An order is paid either by bank transfer or in cash. Both `ma_giao_dich` and `so_bien_lai_tien_mat` are nullable. Ensure **exactly one** column has a value.

**Solution:**

~~~sql
CREATE TABLE bai3_thanh_toan (
    id INTEGER PRIMARY KEY,
    ma_giao_dich VARCHAR(60),
    so_bien_lai_tien_mat VARCHAR(60),
    CONSTRAINT ck_bai3_mot_phuong_thuc
        CHECK (
            (ma_giao_dich IS NOT NULL
             AND so_bien_lai_tien_mat IS NULL)
            OR
            (ma_giao_dich IS NULL
             AND so_bien_lai_tien_mat IS NOT NULL)
        )
);
~~~

If business rules allow an order where no payment method has been chosen yet, adjust the rule rather than keeping an "exactly one" `CHECK`.

### Exercise 4. Two-Way (Biconditional) Constraint

A record has `trang_thai` in `'DRAFT'` or `'APPROVED'` and a nullable `ngay_duyet`. Rule: **APPROVED if and only if `ngay_duyet` has a value**.

**Solution:**

~~~sql
CREATE TABLE bai4_ho_so (
    id INTEGER PRIMARY KEY,
    trang_thai VARCHAR(20) NOT NULL
        CHECK (trang_thai IN ('DRAFT', 'APPROVED')),
    ngay_duyet DATE,
    CONSTRAINT ck_bai4_trang_thai_ngay
        CHECK (
            (trang_thai = 'APPROVED'
             AND ngay_duyet IS NOT NULL)
            OR
            (trang_thai = 'DRAFT'
             AND ngay_duyet IS NULL)
        )
);
~~~

`NOT NULL` and `IN` on `trang_thai` ensure status comparisons never yield `UNKNOWN`.

### Exercise 5. Finding the Bug in a CHECK

Consider the declaration:

~~~sql
CREATE TABLE bai5_san_pham (
    id INTEGER PRIMARY KEY,
    so_luong INTEGER,
    CHECK (so_luong >= 0)
);
~~~

The business requirement is "quantity must be a **non-negative integer, never missing**." Does this table satisfy it?

**Answer:** No. `so_luong = NULL` is still accepted because `CHECK` does not reject `UNKNOWN`. Fix the column to `so_luong INTEGER NOT NULL CHECK (so_luong >= 0)`.

### Exercise 6. Choosing CHECK, UNIQUE, or FOREIGN KEY

Identify the appropriate constraint:

| Requirement | Appropriate Constraint |
|---|---|
| Product price is non-negative | CHECK |
| Customer email has no duplicates | UNIQUE |
| Every order references an existing customer | FOREIGN KEY |
| Order ID is unique and non-NULL | PRIMARY KEY |
| End date is not before start date | CHECK |
| Tax ID required for business customers | Multi-column CHECK, with NOT NULL on the type column |
| A department has at most 10 employees | Cannot be enforced by row-level CHECK; needs another mechanism |

The goal is not to use `CHECK` for everything, but to pick the constraint that best expresses the rule.

### Exercise 7. Detecting Legacy Violations Before Migration

A legacy table has nullable `so_luong` and `gia`. You need to add `NOT NULL`, `CHECK (so_luong > 0)`, and `CHECK (gia >= 0)`. Find invalid rows first.

**Solution:**

~~~sql
-- Assumes table ton_kho_cu(id, so_luong, gia) already exists.
SELECT id, so_luong, gia
FROM ton_kho_cu
WHERE so_luong IS NULL
   OR so_luong <= 0
   OR gia IS NULL
   OR gia < 0;
~~~

This query targets a hypothetical table; create the table or substitute the real name before running. After finding violating rows, decide on a business-valid cleanup before adding the constraints.

## 14. Key Takeaways

**`CHECK` enforces data rules that can be verified from the values of a single row.** It is ideal for bounding quantities, prices, scores, and statuses, as well as checking intra-row relationships like "end date not before start date," "discount does not exceed total," "PAID order must have a payment date," or "only one of two fields may be supplied."

Remember four core principles:

1. **CHECK rejects FALSE, yet normally accepts UNKNOWN.** Use `NOT NULL` and explicit `NULL` checks whenever business rules require presence.
2. **CHECK is enforced on INSERT and UPDATE**, so multi-column relationships must be valid after every checked statement.
3. **CHECK does not replace PRIMARY KEY, UNIQUE, or FOREIGN KEY**, and is unsuitable for rules requiring reading multiple rows, querying other tables, or comparing against continuously advancing time.
4. **CHECK syntax and enforcement depend on DBMS and version**; pay special attention to older MySQL versions, constraint-bypass options, and the procedure for adding constraints to tables with existing data.

When `CHECK` constraints are placed carefully and named clearly, the database becomes a consistent layer of protection for your data, even when multiple applications and tools write to it concurrently.
