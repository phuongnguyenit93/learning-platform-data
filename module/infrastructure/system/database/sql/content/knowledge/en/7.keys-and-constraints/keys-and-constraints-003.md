# UNIQUE Constraints and Differences When Data Contains NULL in SQL

In a relational database, a table may need multiple rules enforcing **no duplicate values**. Each customer has a distinct code, each account has a distinct username, or within the same organization no two products may share the same internal code. SQL provides the **`UNIQUE`** constraint so that the database management system (DBMS) enforces such rules right where data is stored.

Things get interesting when a column allows **`NULL`**: if two rows both lack an email, do they violate `UNIQUE (email)`? What if a unique key has two columns and one column is `NULL`? The answer **depends on how the DBMS handles `NULL` in unique constraints** and sometimes also depends on configuration, version, and index type.

This lesson covers the semantics of `UNIQUE`, why `NULL` is not like an ordinary value, how to declare single-column and composite constraints, differences across PostgreSQL, MySQL, SQL Server, and Oracle, and design patterns when business rules require only entered values to be unique or also require missing values to be controlled. The main hands-on examples use **PostgreSQL**.

## 1. What Does UNIQUE Guarantee?

`UNIQUE` is an **integrity constraint** that prevents rows from having duplicate values on a specified column or set of columns, according to the DBMS's comparison rules. It can be declared with the table at creation time or added later using `ALTER TABLE`.

Example:

~~~sql
CREATE TABLE khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten VARCHAR(150) NOT NULL,
    email VARCHAR(255),
    CONSTRAINT uq_khach_hang_email UNIQUE (email)
);
~~~

In PostgreSQL, this statement has three distinct aspects:

- `id ... PRIMARY KEY`: each row has its own primary key, non-`NULL`.
- `email VARCHAR(255)`: a row **is allowed not to have an email yet** because `NOT NULL` is not declared.
- `CONSTRAINT uq_khach_hang_email UNIQUE (email)`: **non-`NULL` email values** cannot duplicate each other according to the column/index comparison rules.

A unique constraint belongs to the **table's schema**. Whether data is inserted via an API, a SQL script, an admin tool, or another service, the DBMS still checks the rule whenever write statements affect the relevant columns. This is critical when multiple programs share one database.

### 1.1. UNIQUE Differs from PRIMARY KEY

| Criterion | `PRIMARY KEY` | `UNIQUE` |
| --- | --- | --- |
| Purpose | Uniquely identifies each row | Guarantees uniqueness for one or more business values |
| Count per table | At most one primary key, which may span multiple columns | Can have multiple `UNIQUE` constraints |
| Allows `NULL`? | **No**, primary key columns must be `NOT NULL` | Can allow `NULL`; duplicate-`NULL` checking varies by DBMS |
| Example | `PRIMARY KEY (id)` | `UNIQUE (email)`, `UNIQUE (tenant_id, ma_san_pham)` |
| Enforcement mechanism | Usually backed by a unique index | Usually backed by a unique index |

A table can have a primary key `id` while also requiring `email`, `so_dien_thoai`, or the combination `(ma_to_chuc, ma_nhan_vien)` to be unique. A **surrogate primary key** (such as a UUID or auto-incrementing number) does not replace business uniqueness rules.

### 1.2. UNIQUE Is Not CHECK or DEFAULT

- `CHECK (gia >= 0)` validates a condition on the row being written; it does not compare values against other rows.
- `DEFAULT 'MOI'` supplies a default value when a column is omitted; it does not forbid two rows from both having `'MOI'`.
- `UNIQUE (email)` compares keys across rows to prevent duplicates according to DBMS semantics.
- `NOT NULL` prevents missing values; on its own it **does not forbid** two rows from having the same non-`NULL` value.

These constraints complement each other. If a value is both **mandatory** and **unique**, you typically need both `NOT NULL` and `UNIQUE` (or `PRIMARY KEY` if it is the primary key).

## 2. Understanding NULL Before Understanding UNIQUE

`NULL` is a marker meaning **no value or an unknown value** in the SQL model. It is not a special string value, not the number `0`, not `FALSE`, and not synonymous with the empty string `''` in PostgreSQL.

Suppose two customers have not provided an email:

| id | ho_ten | email |
| --- | --- | --- |
| 1 | An | `NULL` |
| 2 | Bình | `NULL` |

Both rows lacking an email **does not mean** the two people have the same email address. When querying:

~~~sql
SELECT NULL = NULL AS ket_qua;
~~~

In SQL, the ordinary comparison expression `NULL = NULL` evaluates to **`UNKNOWN`** (often displayed as `NULL`), not `TRUE`. Therefore, the query:

~~~sql
-- Does not find rows with NULL email as intended.
SELECT *
FROM khach_hang
WHERE email = NULL;
~~~

does not work as intended. You must use:

~~~sql
SELECT *
FROM khach_hang
WHERE email IS NULL;
~~~

Conversely:

~~~sql
SELECT *
FROM khach_hang
WHERE email IS NOT NULL;
~~~

selects only customers who already have an email.

### 2.1. "Unknown Whether Equal" vs. "Treated as Distinct"

In query comparisons, `NULL = NULL` does not yield `TRUE`. Yet when checking **uniqueness**, a DBMS needs a rule for handling keys containing `NULL`:

- **`NULLS DISTINCT`**: treats `NULL` values as distinct **for the purpose of duplicate checking in `UNIQUE`**; multiple rows missing a value can coexist.
- **`NULLS NOT DISTINCT`**: treats `NULL` as matching `NULL` **for the purpose of duplicate checking in `UNIQUE`**; rows with the same tuple of values, including `NULL` positions, conflict.

These two modes are **rules of uniqueness checking**; they do not change the result of the `=` operator in SQL queries. PostgreSQL 15 and later allow explicitly declaring `NULLS NOT DISTINCT` on a unique constraint or unique index.

## 3. PostgreSQL: Standard UNIQUE Allows Multiple NULLs

In PostgreSQL, by default a `UNIQUE` constraint treats `NULL` values as **distinct**. Thus multiple customers without an email **do not violate** `UNIQUE (email)`.

Create a standalone test table:

~~~sql
CREATE TABLE email_thu_nghiem (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT,
    CONSTRAINT uq_email_thu_nghiem UNIQUE (email)
);

INSERT INTO email_thu_nghiem (email)
VALUES
    ('an@example.com'),
    (NULL),
    (NULL),
    ('binh@example.com');

SELECT id, email
FROM email_thu_nghiem
ORDER BY id;
~~~

Sample output on the newly created table:

| id | email |
| --- | --- |
| 1 | `an@example.com` |
| 2 | `NULL` |
| 3 | `NULL` |
| 4 | `binh@example.com` |

Both `NULL` rows are valid. Conversely, the following statement **is rejected** because the email already exists:

~~~sql
-- Intentionally illustrates the violation case:
-- INSERT INTO email_thu_nghiem (email)
-- VALUES ('an@example.com');
~~~

PostgreSQL typically returns `duplicate key value violates unique constraint` with SQLSTATE **`23505`**. When handling this in an application, rely on the error code and constraint name rather than hardcoding exact message text matching.

### 3.1. Updates Can Also Violate UNIQUE

Constraints are not checked only on `INSERT`. An `UPDATE` can turn two previously different values into a duplicate:

~~~sql
-- Row id = 4 currently has binh@example.com.
-- Changing it to an already existing value -> UNIQUE error:
-- UPDATE email_thu_nghiem
-- SET email = 'an@example.com'
-- WHERE id = 4;
~~~

Meanwhile:

~~~sql
UPDATE email_thu_nghiem
SET email = NULL
WHERE id = 4;
~~~

is valid under PostgreSQL defaults, because multiple rows may still have `NULL` after the update.

### 3.2. DISTINCT, GROUP BY, and UNIQUE Have Separate Semantics

A common point of confusion: default `UNIQUE` allows multiple `NULL`s, yet `SELECT DISTINCT` normally outputs only **one** `NULL` in the result; `GROUP BY email` also groups all `NULL` rows into **one group**.

~~~sql
SELECT DISTINCT email
FROM email_thu_nghiem;

SELECT email, COUNT(*) AS so_hang
FROM email_thu_nghiem
GROUP BY email;
~~~

Therefore, if `GROUP BY` reports multiple `NULL` rows, you cannot conclude that the table violates PostgreSQL's default `UNIQUE (email)`. **Query grouping and uniqueness rules are two different contexts.**

Also note: `COUNT(email)` ignores `NULL`; `COUNT(*)` counts rows with `NULL` as well. These two count functions return different results when values are missing.

## 4. Multi-Column UNIQUE: Composite Keys and NULL Cases

A unique constraint can apply to a **combination of columns**, also called a *composite UNIQUE*. It does not mean each individual column must be unique.

For example, each organization manages its own product codes:

~~~sql
CREATE TABLE san_pham_theo_to_chuc (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    to_chuc_id BIGINT NOT NULL,
    ma_san_pham VARCHAR(50) NOT NULL,
    ten VARCHAR(150) NOT NULL,
    CONSTRAINT uq_to_chuc_ma_san_pham
        UNIQUE (to_chuc_id, ma_san_pham)
);

INSERT INTO san_pham_theo_to_chuc
    (to_chuc_id, ma_san_pham, ten)
VALUES
    (10, 'SP001', 'Ban phim'),
    (20, 'SP001', 'Ban phim'),
    (10, 'SP002', 'Chuot');
~~~

All three rows are valid: `SP001` appears in **two different organizations**. However:

~~~sql
-- Duplicate tuple (to_chuc_id, ma_san_pham) = (10, 'SP001'):
-- INSERT INTO san_pham_theo_to_chuc
--     (to_chuc_id, ma_san_pham, ten)
-- VALUES (10, 'SP001', 'Ban phim khac');
~~~

is rejected.

### 4.1. What Happens If One Component of a Composite Key Is NULL?

Consider another table where the product code may still be missing:

~~~sql
CREATE TABLE ma_san_pham_tuy_chon (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    to_chuc_id BIGINT NOT NULL,
    ma_san_pham VARCHAR(50),
    CONSTRAINT uq_to_chuc_ma_tuy_chon
        UNIQUE (to_chuc_id, ma_san_pham)
);

INSERT INTO ma_san_pham_tuy_chon
    (to_chuc_id, ma_san_pham)
VALUES
    (10, NULL),
    (10, NULL),
    (10, 'SP001'),
    (20, 'SP001');
~~~

In **default PostgreSQL**, all four rows are valid:

- `(10, NULL)` can repeat because the key pair has a `NULL` component.
- `(10, 'SP001')` and `(20, 'SP001')` differ in `to_chuc_id`.
- A second `(10, 'SP001')` row is rejected because **both non-`NULL` components match**.

PostgreSQL's default `NULLS DISTINCT` rule also permits two tuples `(NULL, 'SP001')` if the first column allows `NULL`. As long as at least one position among the compared keys is `NULL`, multiple tuples that look identical when printed can coexist without conflicting under the default rule.

**Do not infer from this example that every DBMS permits repeating `(10, NULL)`.** SQL Server and Oracle have important differences analyzed in the next section.

### 4.2. UNIQUE (A, B) Is Not Equivalent to UNIQUE (A) and UNIQUE (B)

~~~sql
CONSTRAINT uq_cung_cap UNIQUE (nha_cung_cap_id, ma_hang)
~~~

only requires the **pair of values** to be unique. If instead you declare:

~~~sql
UNIQUE (nha_cung_cap_id),
UNIQUE (ma_hang)
~~~

then each supplier can appear in only one row, and each item code can appear in only one row across the entire table—a completely different rule, usually wrong for a product catalog. The scope of uniqueness must come from **business requirements**, not just from "how many columns the table has."

## 5. Differences Across PostgreSQL, MySQL, SQL Server, and Oracle

This must be checked carefully when migrating schemas or connecting applications to another DBMS. The clearest comparison example is a nullable `email` column with a `UNIQUE` constraint.

| DBMS | UNIQUE on a **single nullable column** | Composite UNIQUE if one component is NULL | How to meet alternative requirements |
| --- | --- | --- | --- |
| **PostgreSQL** | Default allows **multiple `NULL`s** | Default allows repeating key tuples if a component is `NULL` | PostgreSQL **15+**: `UNIQUE NULLS NOT DISTINCT`; or use a conditional unique index |
| **MySQL (InnoDB)** | Allows **multiple `NULL`s** | Can repeat tuples containing `NULL` per unique index rules | Design with `NOT NULL`, a generated column/expression with appropriate rules, or additional logic |
| **SQL Server** | Standard `UNIQUE` constraint/index allows only **one `NULL`** in a single-column key | Two key tuples are considered duplicates if corresponding components match, including `NULL` positions | **Filtered unique index** `WHERE email IS NOT NULL` to allow multiple `NULL`s |
| **Oracle Database** | Allows **multiple `NULL`s** in a single-column key | For a composite key that is **partially `NULL`**, matching non-`NULL` values can cause a violation; all-`NULL` tuples can repeat | Evaluate composite key rules specifically; use function-based indexes or alternative design as needed |

All rows above describe typical behaviors of the named DBMSs; configuration and version can still affect other aspects such as collation, expression index syntax, and conditional keys/indexes. **`NULL` behavior in `UNIQUE` is DBMS-specific—never test on PostgreSQL and assume it applies identically to SQL Server or Oracle.**

### 5.1. PostgreSQL: The NULLS NOT DISTINCT Option Since Version 15

PostgreSQL 15 and later support:

~~~sql
CREATE TABLE ma_dinh_danh_pg15 (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_ngoai TEXT,
    CONSTRAINT uq_ma_ngoai
        UNIQUE NULLS NOT DISTINCT (ma_ngoai)
);
~~~

With this constraint:

~~~sql
INSERT INTO ma_dinh_danh_pg15 (ma_ngoai)
VALUES (NULL);                -- Succeeds.

-- Attempting to insert a second NULL:
-- INSERT INTO ma_dinh_danh_pg15 (ma_ngoai)
-- VALUES (NULL);             -- Violates uq_ma_ngoai.
~~~

PostgreSQL now treats `NULL` values as **not distinct for detecting uniqueness conflicts**. Similarly, with:

~~~sql
CREATE TABLE ma_kep_pg15 (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    to_chuc_id BIGINT,
    ma_noi_bo TEXT,
    CONSTRAINT uq_ma_kep_pg15
        UNIQUE NULLS NOT DISTINCT (to_chuc_id, ma_noi_bo)
);
~~~

two rows with `(10, NULL)` will conflict; two rows with `(NULL, 'SP001')` will also conflict; two rows with `(NULL, NULL)` will also conflict. However, `(10, NULL)` and `(20, NULL)` remain distinct because `to_chuc_id` differs.

The same rule can be expressed using a **unique index**:

~~~sql
CREATE UNIQUE INDEX ux_ma_ngoai_null_khong_phan_biet
ON ma_san_pham_tuy_chon (ma_san_pham)
NULLS NOT DISTINCT;
~~~

This statement only illustrates the syntax on an existing table: if the table already contains multiple `NULL`s or duplicates under the new rule, index creation will fail. Do not run this immediately after the `ma_san_pham_tuy_chon` example that inserted multiple `NULL`s without cleaning up the data first. Before PostgreSQL 15, this `NULLS NOT DISTINCT` syntax does not exist; other solutions must be used when business rules require it.

### 5.2. MySQL: Multiple NULLs Are Accepted

MySQL 8.0 example:

~~~sql
CREATE TABLE email_mysql (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NULL,
    CONSTRAINT uq_email_mysql UNIQUE (email)
);

INSERT INTO email_mysql (email)
VALUES (NULL), (NULL), ('an@example.com');
~~~

Normally all three rows are valid in MySQL/InnoDB. A non-null email that is inserted twice will conflict. With a multi-column unique index, a `NULL` column in the key tuple usually allows tuples with `NULL` components to appear multiple times.

MySQL also has its own rules for **collation**, string comparison, index prefix length, and data types, so two emails differing only in letter case may still be considered equal under a case-insensitive collation. **Whether multiple `NULL`s are permitted** and **whether two strings are considered equal** are two separate concerns.

### 5.3. SQL Server: Standard UNIQUE Accepts Only One NULL

SQL Server example:

~~~sql
CREATE TABLE dbo.email_sqlserver (
    id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    email NVARCHAR(255) NULL,
    CONSTRAINT uq_email_sqlserver UNIQUE (email)
);

INSERT INTO dbo.email_sqlserver (email)
VALUES (NULL);       -- Succeeds.

-- A second NULL will violate UNIQUE:
-- INSERT INTO dbo.email_sqlserver (email)
-- VALUES (NULL);
~~~

This behavior differs from PostgreSQL/MySQL for standard constraints. When the business rule is "**email may be missing for many people, but any entered email must be unique**," SQL Server commonly uses a **filtered unique index**:

~~~sql
CREATE TABLE dbo.email_tuy_chon_sqlserver (
    id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    email NVARCHAR(255) NULL
);

CREATE UNIQUE INDEX ux_email_da_nhap
ON dbo.email_tuy_chon_sqlserver (email)
WHERE email IS NOT NULL;

INSERT INTO dbo.email_tuy_chon_sqlserver (email)
VALUES (NULL), (NULL), (N'an@example.com');
~~~

The index only includes/enforces rows satisfying `WHERE email IS NOT NULL`, so multiple `NULL` rows do not conflict. Entered email values still must be unique. This is a **filtered unique index**, not a `UNIQUE` constraint syntax with a `WHERE` clause.

For composite keys in SQL Server, if two rows share the same `(to_chuc_id, ma_noi_bo)` tuple—even `(10, NULL)`—they can still conflict under a standard `UNIQUE` constraint. To exclude certain missing-value cases, you must design the index filter predicate to match the exact requirement.

### 5.4. Oracle: Watch Composite Keys with NULL and Empty Strings

In Oracle, a **single-column** `UNIQUE` allows multiple rows with `NULL`. However, when a **unique key consists of multiple columns**, cases where only part of the key tuple is `NULL` require attention:

- Two **all-`NULL`** key tuples are not considered duplicates under a standard unique constraint.
- If the **non-`NULL` components match** in a composite key that has `NULL` in the remaining positions, Oracle may treat that as a uniqueness violation. For example, two tuples `(10, NULL)` sharing `10` should not be assumed valid as in default PostgreSQL.

Another critical difference: for common character string types today, Oracle treats **the empty string `''` as `NULL`**. Consequently, when checking a unique constraint on an email or text code, an application passing `''` can behave like missing data, whereas PostgreSQL distinguishes `''` from `NULL`.

Oracle example:

~~~sql
CREATE TABLE email_oracle (
    id NUMBER(19) GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR2(255),
    CONSTRAINT uq_email_oracle UNIQUE (email)
);
~~~

When designing a shared schema between Oracle and another DBMS, specifically check **nullable composite keys** and **empty string rules**. Translating data type syntax without reviewing semantics can cause the application to get different results on the same logical dataset.

## 6. Choosing UNIQUE Rules Based on Business Meaning

Before writing DDL, answer: **is a missing value allowed; if allowed, how many records may omit it; and which rows define the uniqueness scope?**

### 6.1. Case A: Mandatory Value and Must Be Unique

For example, every account must have a username and duplicates are forbidden:

~~~sql
CREATE TABLE tai_khoan_dang_nhap (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten_dang_nhap VARCHAR(80) NOT NULL,
    CONSTRAINT uq_ten_dang_nhap UNIQUE (ten_dang_nhap)
);
~~~

Because of `NOT NULL`, the question of whether multiple `NULL`s are permitted no longer arises. `UNIQUE` prevents duplicate usernames per DBMS comparison rules. If usernames must be case-insensitive, you also need to define the corresponding normalization/collation rule or expression index.

### 6.2. Case B: Multiple Rows May Lack a Value, but Entered Values Must Be Unique

For example, email is optional information:

| Email | How many rows can be stored? |
| --- | --- |
| `NULL` | Multiple rows allowed |
| `an@example.com` | At most one row within the defined scope |
| `binh@example.com` | At most one row within the defined scope |

Implementation:

- **PostgreSQL/MySQL:** standard `UNIQUE (email)` satisfies most of these requirements.
- **Oracle, single-column key:** standard `UNIQUE (email)` allows multiple `NULL`s; remember to handle empty strings.
- **SQL Server:** use a **filtered unique index `WHERE email IS NOT NULL`**.

If you want all rows lacking an email to be saved, do not convert `NULL` into a constant string like `'chua_co_email'` and put `UNIQUE` on it: that constant will collide as soon as a second customer has no email. Using a sentinel value also risks colliding with real data and degrades the meaning of the column.

### 6.3. Case C: NULL Is Allowed, but At Most One Row May Be NULL

This is the **opposite rule** from Case B:

| Email | How many rows can be stored? |
| --- | --- |
| `NULL` | At most one row |
| Each specific email | At most one row |

In PostgreSQL 15+:

~~~sql
CREATE TABLE ma_duy_nhat_ke_ca_thieu (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_ngoai TEXT,
    CONSTRAINT uq_ma_ke_ca_null
        UNIQUE NULLS NOT DISTINCT (ma_ngoai)
);
~~~

SQL Server behaves closely to this requirement for a standard **single-column** `UNIQUE` constraint. MySQL and Oracle should not be assumed to share this behavior: if you need "at most one missing value," you must design an expression constraint/index, data structure, or enforcement mechanism appropriate to the DBMS.

If the business truly **does not allow missing values**, a simpler and clearer solution is `NOT NULL UNIQUE` rather than allowing one `NULL` row.

### 6.4. Case D: Unique per Organization, Not System-Wide

A multi-tenant application may allow two different organizations to both use employee code `NV001`, while forbidding duplicates within a single organization:

~~~sql
CREATE TABLE nhan_vien_theo_to_chuc (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    to_chuc_id BIGINT NOT NULL,
    ma_nhan_vien VARCHAR(30) NOT NULL,
    ho_ten TEXT NOT NULL,
    CONSTRAINT uq_nhan_vien_theo_to_chuc
        UNIQUE (to_chuc_id, ma_nhan_vien)
);
~~~

Set `to_chuc_id NOT NULL` and `ma_nhan_vien NOT NULL` to establish a clear boundary: each `(to_chuc_id, ma_nhan_vien)` pair must be unique. If `ma_nhan_vien` is actually allowed to be missing, revisit the DBMS-specific `NULL` rules.

### 6.5. Case E: Only Active Records Must Be Unique

Many systems use *soft delete*: logically deleted data stays in the table to preserve history. For example, a deactivated account's email might be reusable by a new active account, while duplicates are forbidden among **active accounts**.

PostgreSQL supports a **partial unique index**:

~~~sql
CREATE TABLE tai_khoan_co_lich_su (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT,
    xoa_luc TIMESTAMPTZ
);

CREATE UNIQUE INDEX ux_email_tai_khoan_dang_hoat_dong
ON tai_khoan_co_lich_su (email)
WHERE xoa_luc IS NULL
  AND email IS NOT NULL;
~~~

Here:

- Two **active** records (`xoa_luc IS NULL`) with the same non-`NULL` email will conflict.
- **Soft-deleted** records (`xoa_luc IS NOT NULL`) do not participate in this index's check.
- Multiple active records without an email are permitted because the index predicate excludes `email IS NULL`.

Look closely at the business requirement: if an email **must not be reused** even after soft deletion, a conditional index like the above does not satisfy it. When historical records must also remain unique, keep the constraint across the whole table or choose a different history-storage model.

SQL Server also supports **filtered indexes** with a similar goal and T-SQL-compatible predicate syntax. Other DBMSs may require generated columns, function-based indexes, or an alternative design; never assume every DBMS supports `CREATE UNIQUE INDEX ... WHERE ...` verbatim.

## 7. Letter Case, Whitespace, and Data Normalization Affecting UNIQUE

`UNIQUE (email)` checks **whether two values are considered equal by the DBMS**, not the full business semantics of emails, phone numbers, or business identifiers.

For example:

~~~text
an@example.com
An@Example.com
 an@example.com
an@example.com 
~~~

These strings may be treated as duplicates or distinct depending on **collation**, string comparison rules, and application normalization. Some DBMSs/collations are case-insensitive; others are case-sensitive. Leading/trailing whitespace, Unicode, and character comparison rules must also be considered.

### 7.1. UNIQUE on Raw Values Is Not "Unique After Normalization"

In PostgreSQL, if business rules require comparing emails **case-insensitively**, you can use a unique expression index:

~~~sql
CREATE TABLE lien_he (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT
);

CREATE UNIQUE INDEX ux_lien_he_email_khong_phan_biet_hoa_thuong
ON lien_he (lower(email))
WHERE email IS NOT NULL;
~~~

This example places the uniqueness rule on the result of `lower(email)`, so two values differing only in letter case per the function/collation rules will conflict. This is a **unique index on an expression**, not simply `UNIQUE (email)` on the raw column.

If leading/trailing whitespace must also be stripped, consider an expression like `lower(btrim(email))` or normalize values **before storing** them in a column with clear rules. Determine the business rule first: for email, the local part before `@` has subtleties under standards; depending on the system, lowercasing the entire email may be an account-handling policy rather than a universal rule for every valid address.

### 7.2. UNIQUE Does Not Validate "Proper Format"

A string `'khong-phai-email'` can be **unique** while still not being a valid email. `UNIQUE` does not replace format validation. Other constraints or the application layer must validate value domains, lengths, normalization rules, and usage permissions.

Similarly, `UNIQUE (so_dien_thoai)` does not automatically recognize that `'0901234567'`, `'+84901234567'`, and `'84 901 234 567'` may map to the same phone number. Values must be normalized according to well-founded rules before enforcing uniqueness.

### 7.3. NULL, Empty Strings, and Whitespace-Only Strings

In PostgreSQL:

~~~sql
SELECT
    NULL IS NULL AS gia_tri_thieu,
    '' IS NULL AS chuoi_rong_la_null,
    '   ' IS NULL AS chuoi_khoang_trang_la_null;
~~~

The boolean results are `TRUE`, `FALSE`, and `FALSE`, respectively. Therefore a default `email TEXT UNIQUE` column can hold **multiple `NULL`s**, but normally cannot hold multiple identical empty strings `''` under standard comparison rules. If the application uses `''` to represent "no email," the first empty string may succeed while the second is rejected.

In Oracle, empty strings are normally treated as `NULL`, causing the same input data to produce different outcomes. Input rules should clearly define whether **missing values pass `NULL`, or users are required to enter a valid value**.

## 8. Checking for Duplicates Before Adding UNIQUE to an Existing Table

When adding a constraint to a table that already contains data, the DBMS must verify that **existing rows** do not violate the new rule. You cannot just add `UNIQUE` and hope old duplicates will fix themselves.

PostgreSQL example for adding uniqueness to an email column:

~~~sql
SELECT
    email,
    COUNT(*) AS so_lan
FROM khach_hang
WHERE email IS NOT NULL
GROUP BY email
HAVING COUNT(*) > 1
ORDER BY so_lan DESC, email;
~~~

This query selects only **non-`NULL`** emails, which is appropriate for finding duplicate values that would violate PostgreSQL's default `UNIQUE (email)`. Returning no rows does not guarantee index creation will succeed in every circumstance (it also depends on collation rules, concurrent data modifications, expression definitions, or system state), but it is a useful data profiling step.

If using `UNIQUE NULLS NOT DISTINCT (email)`, you must also check **the count of `NULL` rows**:

~~~sql
SELECT COUNT(*) AS so_hang_email_null
FROM khach_hang
WHERE email IS NULL;
~~~

If there is **more than one** `NULL` row, you cannot immediately add a `NULLS NOT DISTINCT` constraint on that column while keeping all those rows unchanged.

After resolving data according to business rules, you can add the constraint:

~~~sql
ALTER TABLE khach_hang
ADD CONSTRAINT uq_email_khach_hang_moi UNIQUE (email);
~~~

**Note on the example:** the `khach_hang` table from the beginning already had `uq_khach_hang_email`. The `ALTER TABLE` statement above is only a syntax example for **a table without an equivalent constraint yet**; you do not need to create a duplicate constraint on the same table that already declared it.

For large tables, creating or validating a constraint can consume significant resources and acquire locks to varying degrees depending on the DBMS. PostgreSQL provides an option to build a unique index with `CONCURRENTLY` under specific deployment conditions, but that is a migration/operations topic; do not apply it without planning based solely on a learning example.

### 8.1. Resolving Duplicate Data Is a Business Decision

If you discover two customers sharing the same email, do not arbitrarily delete one row just to "get past" the `UNIQUE` creation command. You must determine:

- Are the two rows duplicate records to merge, or two valid entities sharing an address?
- If merging, how will foreign keys, transactions, history, and access permissions be reassigned?
- Does email need to be unique system-wide, or only within an organization?
- Should a shared contact email be separated from a login email?

Adding the right constraint prevents bad data in the future, but existing data must be reconciled in line with business policy first.

## 9. UNIQUE in a Concurrent Transaction Environment

A common error-prone pattern in application development:

~~~text
Transaction A: SELECT to check that the email does not exist yet
Transaction B: SELECT to check that the email does not exist yet
Transaction A: INSERT that email
Transaction B: INSERT that email
~~~

Both initial check queries may see "not found." If the application relies solely on a pre-check in code before inserting, that is a **race condition**. A database-level unique constraint is the line of defense ensuring no two conflicting values are both committed under the `UNIQUE` rule.

In PostgreSQL, you can use:

~~~sql
INSERT INTO email_thu_nghiem (email)
VALUES ('an@example.com')
ON CONFLICT (email) DO NOTHING
RETURNING id, email;
~~~

If that email already exists, the statement **does not insert a new row** and `RETURNING` returns no inserted row; it does not automatically return the ID of the pre-existing row. If email is `NULL`, under PostgreSQL's default unique index, multiple `NULL`s **are not a conflict**, so `ON CONFLICT` will not stop inserting a new `NULL` row.

Applications can use `ON CONFLICT DO UPDATE` when business logic calls for updating an existing record, but the condition and allowed columns must be explicitly defined. Never automatically overwrite someone else's data just because it shares a value treated as unique.

### 9.1. When the Database Reports a Uniqueness Error

If not using `ON CONFLICT` or an equivalent mechanism, the application must:

1. Catch the unique-violation error reported by the DBMS/driver;
2. Identify which constraint was violated (e.g., email, organization code);
3. Return a clear business error or execute an appropriate retry policy;
4. Handle transaction state according to the DBMS's rules.

In PostgreSQL, a failing statement inside a transaction can put the transaction into an **aborted/error state**, requiring a rollback (or appropriate savepoint handling) before continuing. Do not assume that after a `23505` error you can keep running subsequent statements and commit the transaction normally.

**Especially with `NULL`:** a `UNIQUE` constraint only guards values considered conflicting. If the DBMS defaults to allowing multiple `NULL`s, the application cannot rely on unique-violation errors to enforce "at most one record without an email." You must choose the right constraint/index at design time.

## 10. Are a UNIQUE Constraint and a UNIQUE Index the Same?

The two concepts are related but not identical:

| Concept | Primary Role | Example |
| --- | --- | --- |
| **UNIQUE constraint** | Integrity rule declared in the table schema | `CONSTRAINT uq_email UNIQUE (email)` |
| **UNIQUE index** | Unique index structure supporting key checks; may support expressions/filters depending on DBMS | `CREATE UNIQUE INDEX ... ON ... (lower(email))` |

In PostgreSQL, declaring a `UNIQUE` constraint automatically creates a B-tree unique index to enforce the rule. There is no need to create an additional equivalent unique index on the same column just to "be extra sure": duplication adds no new rule and can increase storage and write overhead.

However, a unique index can express requirements that standard constraint syntax cannot easily state, such as:

~~~sql
-- Enforce uniqueness only for non-null emails of non-soft-deleted accounts.
CREATE UNIQUE INDEX ux_email_hoat_dong
ON tai_khoan_co_lich_su (email)
WHERE xoa_luc IS NULL AND email IS NOT NULL;

-- Compare emails after converting to lowercase.
CREATE UNIQUE INDEX ux_email_lower
ON lien_he (lower(email))
WHERE email IS NOT NULL;
~~~

Not every DBMS has the same feature set, optimizer index usage, or foreign-key referencing rules for unique indexes. **The primary design consideration remains the business integrity rule and the DBMS mechanism enforcing it**, not merely whether it is called an "index" or a "constraint."

### 10.1. Deferrable UNIQUE Constraints

Some DBMSs, including PostgreSQL and Oracle, support **deferrable** unique constraints depending on syntax and configuration. This allows certain checks to be deferred until the end of a transaction, which is useful when swapping unique values between two rows within the same transaction.

PostgreSQL example:

~~~sql
CREATE TABLE vi_tri_xep_hang (
    id BIGINT PRIMARY KEY,
    vi_tri INTEGER NOT NULL,
    CONSTRAINT uq_vi_tri
        UNIQUE (vi_tri) DEFERRABLE INITIALLY IMMEDIATE
);
~~~

If an application needs a transaction to temporarily hold duplicate values between intermediate steps while returning the whole dataset to a valid state by the end, it can explicitly defer checking the constraint via `SET CONSTRAINTS` in PostgreSQL. This capability depends on the DBMS, constraint type, and enforcement method; **never assume every `UNIQUE` constraint is automatically deferrable**. In PostgreSQL, a deferrable unique constraint cannot be used as an arbiter for `INSERT ... ON CONFLICT`, so design accordingly when using UPSERT.

## 11. Common Misconceptions and Correct Understanding

| Common Misconception | Accurate Understanding |
| --- | --- |
| "UNIQUE always forbids two NULLs." | False if generalized: PostgreSQL/MySQL/Oracle with single-column keys usually allow multiple `NULL`s; SQL Server by default allows only one. |
| "NULL = NULL is TRUE." | Ordinary comparisons return `UNKNOWN`. `UNIQUE` conflict rules are a separate mechanism. |
| "In a composite UNIQUE, NULL always allows duplicates." | Not true for all DBMSs; Oracle and SQL Server must be evaluated separately. |
| "UNIQUE (A, B) means A and B are each individually unique." | It requires the **combination (A, B)** to be unique under DBMS semantics. |
| "PRIMARY KEY and UNIQUE behave the same regarding NULL." | `PRIMARY KEY` forbids `NULL`; `UNIQUE` may allow it. |
| "UNIQUE prevents empty strings the same way as NULL." | Empty strings and `NULL` differ in many DBMSs; Oracle has its own behavior. |
| "UNIQUE automatically lowercases emails." | It compares according to data type/collation/index; explicit normalization rules are needed. |
| "Checking with SELECT before INSERT prevents duplicates." | Susceptible to race conditions under concurrent transactions; a DB constraint is required. |
| "ON CONFLICT prevents all duplicate NULL rows." | It only handles conflicts actually detected by the underlying unique index/constraint. |
| "Changing DEFAULT or adding NOT NULL is like UNIQUE." | `DEFAULT`, `NOT NULL`, and `UNIQUE` serve different purposes. |
| "Adding UNIQUE to an old table automatically fixes duplicates." | The DBMS rejects constraint creation if existing data violates the condition. |

## 12. Practice Exercises with Solutions

### Exercise 1: Predicting INSERTs into a Nullable UNIQUE in PostgreSQL

Create table:

~~~sql
CREATE TABLE bai_tap_email (
    id INTEGER PRIMARY KEY,
    email TEXT UNIQUE
);
~~~

Given the statements:

~~~sql
INSERT INTO bai_tap_email VALUES (1, NULL);
INSERT INTO bai_tap_email VALUES (2, NULL);
INSERT INTO bai_tap_email VALUES (3, 'a@example.com');
-- INSERT INTO bai_tap_email VALUES (4, 'a@example.com');
~~~

**Question:** Which statements are valid?

**Solution:** The first three statements are valid in default PostgreSQL. The fourth statement (commented out) violates `UNIQUE (email)` because `'a@example.com'` already exists. Two `NULL`s do not conflict under the default rule.

### Exercise 2: Unknown Code, but Only One "Missing" Entry Allowed

Requirement: column `ma_tham_chieu` allows `NULL`, yet there cannot be **two rows both having `NULL`**. Define the table in PostgreSQL 15+.

**One solution:**

~~~sql
CREATE TABLE bai_tap_ma_tham_chieu (
    id INTEGER PRIMARY KEY,
    ma_tham_chieu TEXT,
    CONSTRAINT uq_ma_tham_chieu
        UNIQUE NULLS NOT DISTINCT (ma_tham_chieu)
);
~~~

If the business actually requires **every row to have a code**, replacing it with `ma_tham_chieu TEXT NOT NULL UNIQUE` expresses the intent more clearly.

### Exercise 3: Composite Key with NULL

In PostgreSQL, a table has:

~~~sql
CREATE TABLE bai_tap_kep (
    id INTEGER PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    ma TEXT,
    UNIQUE (to_chuc_id, ma)
);
~~~

Can you insert `(10, NULL)`, `(10, NULL)`, `(10, 'A')`, `(10, 'A')` in order?

**Solution:** Both `(10, NULL)` tuples are valid under PostgreSQL defaults. The first `(10, 'A')` is valid; the second violates `UNIQUE (to_chuc_id, ma)`. If `UNIQUE NULLS NOT DISTINCT` were used in PostgreSQL 15+, the second `(10, NULL)` would also be rejected.

### Exercise 4: SQL Server with Optional Email

Requirement: allow storing many customers who have not entered an email, while forbidding two identical emails. Write the primary mechanism in SQL Server.

**Solution:**

~~~sql
CREATE TABLE dbo.bai_tap_email_tuy_chon (
    id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    email NVARCHAR(255) NULL
);

CREATE UNIQUE INDEX ux_email_tuy_chon
ON dbo.bai_tap_email_tuy_chon (email)
WHERE email IS NOT NULL;
~~~

SQL Server's standard `UNIQUE (email)` **does not** satisfy the "multiple `NULL`s" requirement above, because it normally allows only one `NULL` per single-column key.

### Exercise 5: Uniqueness for Non-Soft-Deleted Records

In PostgreSQL, a `tai_khoan` table has `email TEXT` and `xoa_luc TIMESTAMPTZ` (`NULL` means still active). Allow soft-deleted accounts to retain their old email, but forbid two active accounts from using the same non-null email.

**Solution:**

~~~sql
CREATE TABLE bai_tap_tai_khoan (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT,
    xoa_luc TIMESTAMPTZ
);

CREATE UNIQUE INDEX ux_bai_tap_email_hoat_dong
ON bai_tap_tai_khoan (email)
WHERE xoa_luc IS NULL AND email IS NOT NULL;
~~~

This is a conditional (partial) unique index. If emails must be compared case-insensitively, the requirement also needs a normalization rule or an appropriate expression index.

### Exercise 6: Why Is UNIQUE Needed If SELECT Already Checks?

Two concurrent account-creation requests both check `SELECT 1 FROM tai_khoan WHERE email = ...` and both see no email yet. Is an application-layer check sufficient?

**Solution:** No. The `SELECT` result can already be stale by the time another transaction writes that value. A `UNIQUE` constraint in the database detects conflicts on write; the application still needs to catch errors, return appropriate messages, and manage transactions/retries according to business logic.

### Exercise 7: Interpreting Aggregate Counts of NULLs

Suppose a PostgreSQL table has `email UNIQUE` with values: `NULL`, `NULL`, `'a@example.com'`. Can the query:

~~~sql
SELECT email, COUNT(*) AS so_luong
FROM bai_tap_email
GROUP BY email;
~~~

return a `NULL` group with `so_luong = 2`?

**Solution:** Yes, if those values are stored in the table. `GROUP BY` collects `NULL`s into one group; default PostgreSQL `UNIQUE` still allows multiple `NULL`s. The two behaviors do not contradict each other.

## 13. Summary of How to Choose the Right Rule

Before adding `UNIQUE`, state the business requirement in a complete sentence and then choose the mechanism:

| Requirement | Mechanism to Consider |
| --- | --- |
| Mandatory value and no duplicates | `NOT NULL` combined with `UNIQUE`, or `PRIMARY KEY` for the primary key |
| Missing value allowed in multiple rows; entered values must be unique | Standard `UNIQUE` in PostgreSQL/MySQL/Oracle (single-column key); filtered index in SQL Server |
| At most one row with `NULL` and no duplicate entered values | PostgreSQL 15+ `UNIQUE NULLS NOT DISTINCT`; standard `UNIQUE` for single-column key in SQL Server; other mechanisms in other DBMSs |
| Code only needs to be unique within an organization | `UNIQUE (to_chuc_id, ma)`; review nullable columns |
| Only active rows must be unique | Partial/filtered unique index when supported by the DBMS |
| No duplicates after case normalization | Consistent normalization rule, appropriate collation, or unique expression index |
| Table already has data | Profile duplicates using the **exact** rule to be applied, clean data first, then deploy the constraint/index |

**Key takeaway:** `UNIQUE` protects uniqueness, but does not by itself define what "missing value" means in the business domain. With `NULL`, an apparently identical schema can accept different datasets across PostgreSQL, MySQL, SQL Server, and Oracle. Reliable design requires specifying **uniqueness scope, `NULL` handling, string comparison rules, and record lifecycle state**, and only then selecting the appropriate `UNIQUE` constraint or unique index.
