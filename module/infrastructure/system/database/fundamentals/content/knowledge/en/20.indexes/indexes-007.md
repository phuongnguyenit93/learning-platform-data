# Unique Indexes and Their Relationship to Unique Constraints

## Learning Objectives

After this lesson, learners can:

1. Explain how **unique constraints** and **unique indexes** prevent duplicate key values.
2. Distinguish the schema-level role of declaring integrity rules from the index structure used to enforce them and accelerate lookups.
3. Understand the relationship among `UNIQUE`, `PRIMARY KEY`, and unique B-tree indexes in PostgreSQL.
4. Analyze `NULL` rules, composite keys, normalization expressions, and partial unique indexes.
5. Choose between a constraint and a unique index for rules such as case-insensitive emails or allowing only one active record.
6. Handle existing duplicate data, concurrent writes, `ON CONFLICT`, and safe deployment of unique indexes.

This lesson belongs to the **Indexes** chapter of the `DATABASE_FUNDAMENTALS` module. Indexes help the DBMS locate data efficiently; unique indexes also protect data uniqueness. The content uses **PostgreSQL** as the primary illustrative DBMS. Other DBMSs may differ in `NULL` handling, index types, syntax, and deferred constraint checking support.

## 1. The Problem: Which Data Is Allowed to Duplicate?

Suppose a system manages user accounts. Each account has:

| ma_nguoi_dung | email | ten_hien_thi |
| ---: | --- | --- |
| 101 | an@example.com | Nguyễn An |
| 102 | binh@example.com | Trần Bình |
| 103 | chi@example.com | Lê Chi |

Email is used for sign-in. If two users share the same email, the system might authenticate the wrong account, send notifications to the wrong person, or create inconsistencies across tables.

Checking for duplicates in the application UI is insufficient. Two registration requests can arrive nearly simultaneously:

1. Request A checks that the email does not yet exist.
2. Request B also checks and sees the email does not exist.
3. Both insert an account.

If the database lacks protection, both records could be saved. The rule "email must be unique" must be enforced **directly at the database**, where write operations are coordinated.

Two common tools are:

- **UNIQUE constraint:** declares an integrity rule requiring a column's value or combination of column values to be unique.
- **Unique index:** an index structure that verifies key uniqueness when inserting or updating data.

In PostgreSQL, these two concepts are closely linked, yet are not completely interchangeable in every scenario.

## 2. What Is a UNIQUE Constraint?

A **UNIQUE constraint** is a table-level constraint requiring values of a column or combination of columns not to repeat according to the DBMS's comparison rules.

```sql
CREATE TABLE nguoi_dung (
    ma_nguoi_dung BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    ten_hien_thi TEXT NOT NULL,
    CONSTRAINT uq_nguoi_dung_email UNIQUE (email)
);
```

Here:

- `PRIMARY KEY` ensures `ma_nguoi_dung` is unique and not `NULL`.
- `UNIQUE (email)` ensures no two rows share the same email value under applicable comparison rules.
- `NOT NULL` requires `email` to have a value.
- The name `uq_nguoi_dung_email` helps identify the constraint in error messages and schema maintenance.

`UNIQUE` does not automatically mean a column must have a value. If a column allows `NULL`, `NULL` handling must be understood separately in section 5.

### 2.1. UNIQUE on a single column

```sql
CREATE TABLE ma_nhan_vien (
    ma_nhan_vien BIGINT PRIMARY KEY,
    ma_so_thue VARCHAR(30) UNIQUE
);
```

No two rows may have the same non-`NULL` `ma_so_thue` under PostgreSQL's default rules. However, multiple rows with `ma_so_thue IS NULL` can still exist.

### 2.2. UNIQUE across multiple columns

A uniqueness constraint can apply to a **combination** of multiple columns:

```sql
CREATE TABLE dang_ky_hoc (
    ma_sinh_vien BIGINT NOT NULL,
    ma_hoc_phan VARCHAR(20) NOT NULL,
    hoc_ky VARCHAR(20) NOT NULL,
    ngay_dang_ky DATE NOT NULL,
    CONSTRAINT uq_sinh_vien_hoc_phan_ky
        UNIQUE (ma_sinh_vien, ma_hoc_phan, hoc_ky)
);
```

This constraint allows the same student to enroll in multiple courses and allows multiple students to enroll in the same course. It only forbids **duplicating the entire triple** `(ma_sinh_vien, ma_hoc_phan, hoc_ky)`.

| ma_sinh_vien | ma_hoc_phan | hoc_ky | Valid? |
| ---: | --- | --- | --- |
| 101 | DB101 | 2026-1 | Yes. |
| 101 | NET102 | 2026-1 | Yes — different course. |
| 102 | DB101 | 2026-1 | Yes — different student. |
| 101 | DB101 | 2026-2 | Yes — different term. |
| 101 | DB101 | 2026-1 | No — all three values duplicate. |

Do not confuse `UNIQUE (a, b)` with `UNIQUE (a)` and `UNIQUE (b)`. A composite constraint only ensures the **pair** does not repeat; individual columns can still repeat.

## 3. What Is a Unique Index?

A **unique index** is an index checked by the DBMS to guarantee index keys do not duplicate per system rules. In PostgreSQL, a unique B-tree index can be created directly:

```sql
CREATE TABLE khach_hang (
    ma_khach BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    ten_khach TEXT NOT NULL
);

CREATE UNIQUE INDEX ux_khach_hang_email
ON khach_hang (email);
```

From the moment the index is successfully created, PostgreSQL rejects any `INSERT` or `UPDATE` that would produce a duplicate email.

A unique index can also be used for email lookups. Besides enforcing uniqueness, it serves as an access path helping the DBMS locate matching rows.

### 3.1. UNIQUE constraints in PostgreSQL are enforced by unique indexes

When declaring:

```sql
CREATE TABLE tai_khoan (
    ma_tk BIGINT PRIMARY KEY,
    so_dinh_danh VARCHAR(30),
    CONSTRAINT uq_tai_khoan_so_dinh_danh
        UNIQUE (so_dinh_danh)
);
```

PostgreSQL automatically creates a **unique B-tree index** to enforce the unique constraint. Therefore, there is no need to create an identical extra unique index on the same column just to "speed it up" or "protect it further."

You can inspect the constraint:

```sql
SELECT
    conname,
    contype,
    condeferrable,
    condeferred
FROM pg_constraint
WHERE conrelid = 'tai_khoan'::regclass
ORDER BY conname;
```

And inspect indexes:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'tai_khoan'
ORDER BY indexname;
```

The output shows the primary-key index and the unique index backing `uq_tai_khoan_so_dinh_danh`. The physical name of the PostgreSQL-created index may follow the constraint name; applications should not hardcode assumptions about auto-generated naming conventions.

### 3.2. Related yet not identical

| Criterion | UNIQUE constraint | Standalone unique index |
| --- | --- | --- |
| Declarative intent | States a table integrity rule. | Creates an index structure enforcing uniqueness. |
| PostgreSQL implementation | Auto-creates a unique B-tree index. | The index itself enforces uniqueness. |
| Lookup | Backing index can serve queries. | Can serve queries. |
| Composite keys | Yes. | Yes. |
| Expressions like `lower(email)` | Cannot be declared directly via standard constraint syntax. | Can create a unique expression index. |
| Unique only when condition holds | Not available via standard constraint syntax. | Can create a partial unique index. |
| Deferred checking in PostgreSQL | Can be declared `DEFERRABLE`. | Standalone unique indexes cannot be deferred. |
| Metadata | Recorded as a constraint in `pg_constraint`. | Recorded in index metadata, not as a standalone constraint. |

**Selection rule:** if the rule is uniqueness on one or more plain columns across all rows, usually declare a `UNIQUE` constraint to express data semantics clearly. If the rule requires an expression or applies only to a subset of rows, use an appropriate unique index.

## 4. How Do PRIMARY KEY and UNIQUE Differ?

`PRIMARY KEY` and `UNIQUE` both enforce uniqueness, yet their meanings differ:

| Property | PRIMARY KEY | UNIQUE |
| --- | --- | --- |
| Purpose | Primary row identifier key. | Additional uniqueness rules. |
| Count per table | At most one primary key. | Can have multiple unique constraints. |
| `NULL` | `NULL` is disallowed. | By default PostgreSQL allows multiple `NULL`s under `NULLS DISTINCT`. |
| Can be multi-column | Yes. | Yes. |
| Can be referenced by foreign keys | Yes. | Yes, if DBMS referencing requirements are met. |

For example, a user has an internal ID as primary key, while both email and national ID are unique:

```sql
CREATE TABLE tai_khoan_nguoi_dung (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    so_dinh_danh VARCHAR(30),
    CONSTRAINT uq_tk_email UNIQUE (email),
    CONSTRAINT uq_tk_so_dinh_danh UNIQUE (so_dinh_danh)
);
```

A table can have only one primary key, yet can have multiple unique constraints for distinct business attributes.

## 5. NULL in UNIQUE: Understand DBMS Policy

`NULL` represents an unknown or absent value in SQL semantics; it is not the same as empty string `''` or zero `0`.

In PostgreSQL, unique constraints and unique indexes by default follow **NULLS DISTINCT**: two `NULL` values are treated as distinct when checking uniqueness. Hence multiple rows may contain `NULL` in a unique column.

### 5.1. Example: multiple NULL rows remain valid

```sql
CREATE TABLE nhan_vien_demo (
    ma_nv BIGINT PRIMARY KEY,
    ma_the VARCHAR(30) UNIQUE
);

INSERT INTO nhan_vien_demo (ma_nv, ma_the) VALUES
    (1, 'THE-001'),
    (2, NULL),
    (3, NULL);
```

Under PostgreSQL defaults, all three rows are valid:

- `'THE-001'` appears only once.
- Rows 2 and 3 do not yet have a card code.
- Two `NULL`s are not considered duplicate values under default rules.

However, inserting another row with `ma_the = 'THE-001'` will be rejected.

### 5.2. Allowing at most one NULL: NULLS NOT DISTINCT

Since PostgreSQL 15, you can specify that `NULL` values be treated as identical during uniqueness checks:

```sql
CREATE TABLE ho_so_demo (
    ma_ho_so BIGINT PRIMARY KEY,
    ma_thue VARCHAR(30),
    CONSTRAINT uq_ho_so_ma_thue
        UNIQUE NULLS NOT DISTINCT (ma_thue)
);
```

With this definition:

- One row with `ma_thue = NULL` is allowed.
- A second row with `ma_thue = NULL` is rejected.
- Distinct non-null `ma_thue` values remain valid.

When using a standalone unique index, PostgreSQL also supports the corresponding syntax:

```sql
CREATE UNIQUE INDEX ux_ho_so_ma_thue
ON ho_so_demo (ma_thue)
NULLS NOT DISTINCT;
```

Do not run both structure-creation examples on the same table if it already has an equivalent constraint. These are two separate illustrative approaches.

### 5.3. Composite UNIQUE and NULL

```sql
CREATE TABLE lien_he_demo (
    ma_lien_he BIGINT PRIMARY KEY,
    ma_khach BIGINT NOT NULL,
    loai_lien_he VARCHAR(20),
    gia_tri VARCHAR(100),
    UNIQUE (ma_khach, loai_lien_he, gia_tri)
);
```

Under the default `NULLS DISTINCT` rule, rows having one or more `NULL` components in a composite key can coexist even if remaining components match. If business rules require uniqueness even when a component is missing, consider `NULLS NOT DISTINCT`, `NOT NULL`, or remodeling the data.

**DBMS note:** `NULL` handling in unique constraints/indexes differs across DBMSs. When migrating schemas, never assume every DBMS uses the exact same rule.

## 6. Unique Indexes on Expressions

Sometimes uniqueness does not apply directly to raw column values. For example, emails may need case-insensitive comparison according to application normalization rules.

If you only create:

```sql
CREATE UNIQUE INDEX ux_email_raw
ON nguoi_dung (email);
```

then `An@example.com` and `an@example.com` are two distinct strings under default comparison for that type/collation; both can coexist.

In PostgreSQL, you can create a unique expression index:

```sql
CREATE TABLE nguoi_dung_email (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL
);

CREATE UNIQUE INDEX ux_nguoi_dung_email_lower
ON nguoi_dung_email (lower(email));
```

Then two values yielding the same `lower(email)` cannot coexist. For instance, `An@example.com` and `an@example.com` conflict on the index expression.

### 6.1. Why isn't this a regular UNIQUE constraint?

`UNIQUE (email)` syntax applies to columns; PostgreSQL does not allow writing a standard constraint directly over `lower(email)` in the same way. A unique expression index addresses this case directly.

Expressions used in PostgreSQL indexes must satisfy **IMMUTABLE** requirements: output must remain constant for identical inputs per the function's contract. Functions depending on current time or external mutable state cannot be used arbitrarily.

### 6.2. Data normalization is a business decision

`lower(email)` is an illustrative example, not a universal email normalization rule for all languages and systems. Agree on:

- Should leading/trailing whitespace be trimmed?
- Should Unicode normalization be applied?
- Should the local-part be case-sensitive per system requirements?
- Do comparison rules depend on collation?

If the application uses a dedicated normalization rule, define it clearly and ensure both writes and lookups apply the exact same rule.

## 7. Partial Unique Indexes: Unique Only When Condition Holds

Some rules apply only to **a subset of rows**. For instance, a system retains soft-deleted email records, yet allows at most one active account per email.

```sql
CREATE TABLE tai_khoan_email (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    da_xoa BOOLEAN NOT NULL DEFAULT FALSE
);
```

Creating `UNIQUE (email)` would let soft-deleted emails occupy the value and block new accounts from reusing it. If uniqueness is required only for active accounts, PostgreSQL can use a **partial unique index**:

```sql
CREATE UNIQUE INDEX ux_tai_khoan_email_dang_hoat_dong
ON tai_khoan_email (lower(email))
WHERE da_xoa = FALSE;
```

Meaning:

- Rows with `da_xoa = FALSE` must have unique emails after applying `lower`.
- Rows with `da_xoa = TRUE` do not belong to this index and are not constrained by it.
- Changing a row from deleted to active will be rejected if another active account already uses that email.

Partial unique indexes are powerful tools for expressing "at most one active record per key in a group."

### 7.1. Partial unique indexes differ from UNIQUE constraints

A standard `UNIQUE` constraint applies to every row in the table. It has no `WHERE` clause to restrict to a subset. A partial unique index is a **standalone unique index**, not a regular unique constraint.

Another example: each user has at most one active login session:

```sql
CREATE TABLE phien_dang_nhap (
    ma_phien BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_nguoi_dung BIGINT NOT NULL,
    thoi_diem_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    da_ket_thuc BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE UNIQUE INDEX ux_mot_phien_hien_hanh_moi_nguoi
ON phien_dang_nhap (ma_nguoi_dung)
WHERE da_ket_thuc = FALSE;
```

A user can have many ended sessions, yet cannot have two active sessions simultaneously.

## 8. Unique Indexes and Concurrent Writes

Never verify uniqueness solely via a `SELECT` inside the application:

```sql
SELECT 1
FROM nguoi_dung_email
WHERE lower(email) = lower('an@example.com');
```

If no row is found, the application might assume the email is available. Yet another transaction could insert that email right after the check.

The following flow is unsafe without a unique constraint/index:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT does email exist?
    DB-->>A: Not found
    B->>DB: SELECT does email exist?
    DB-->>B: Not found
    A->>DB: INSERT email
    B->>DB: INSERT same email
    Note over DB: Without unique enforcement, duplicates can be stored
```

A unique index puts enforcement in the database layer. When two transactions concurrently insert the same key:

- The DBMS coordinates index key verification.
- One operation may have to wait for the other transaction to finish.
- If the first transaction commits the duplicate value, the waiting operation fails with a unique violation error.
- If the first transaction rolls back, the waiting operation can proceed and succeed if no conflict remains.

Thus, a unique index is both a lookup structure and an **integrity barrier against race conditions**.

## 9. Handling Conflicts with INSERT ... ON CONFLICT

PostgreSQL supports `ON CONFLICT` to handle inserts that conflict with a matching unique constraint or unique index.

### 9.1. Ignore duplicate records

```sql
INSERT INTO nguoi_dung_email (email)
VALUES ('an@example.com')
ON CONFLICT DO NOTHING;
```

If the key conflicts with a unique constraint/index, PostgreSQL skips inserting the new row and raises no unique violation error for cases handled by `DO NOTHING`. The application still needs to know whether a row was actually inserted if business logic depends on that outcome.

### 9.2. Update when the key already exists

```sql
CREATE TABLE danh_ba (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    ten_hien_thi TEXT NOT NULL,
    cap_nhat_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO danh_ba (email, ten_hien_thi)
VALUES ('an@example.com', 'Nguyễn An')
ON CONFLICT (email)
DO UPDATE SET
    ten_hien_thi = EXCLUDED.ten_hien_thi,
    cap_nhat_luc = CURRENT_TIMESTAMP;
```

`EXCLUDED` represents the proposed row to insert. This is the **upsert** pattern: insert if absent, update if the corresponding unique key exists. Specify the right conflict target to avoid catching unintended conflicts.

### 9.3. Conflict target with partial unique indexes

With a partial unique index, PostgreSQL may require specifying the matching predicate for index inference:

```sql
INSERT INTO tai_khoan_email (email, da_xoa)
VALUES ('an@example.com', FALSE)
ON CONFLICT (lower(email)) WHERE da_xoa = FALSE
DO NOTHING;
```

The expression and predicate in the conflict target must match the target unique index. This syntax is PostgreSQL-specific; test against your exact deployment version.

## 10. Deferrable Unique Constraints in PostgreSQL

PostgreSQL allows certain unique constraints to be declared `DEFERRABLE`, meaning uniqueness checks can be postponed until the end of the transaction or until explicitly requested.

Example swapping two display positions:

```sql
CREATE TABLE muc_hien_thi (
    id BIGINT PRIMARY KEY,
    vi_tri INTEGER NOT NULL,
    CONSTRAINT uq_muc_hien_thi_vi_tri
        UNIQUE (vi_tri)
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO muc_hien_thi (id, vi_tri) VALUES
    (1, 1),
    (2, 2);
```

Changing position 1 to 2 directly before changing position 2 to 1 would violate the unique constraint at the intermediate step. Checks can be deferred:

```sql
BEGIN;

SET CONSTRAINTS uq_muc_hien_thi_vi_tri DEFERRED;

UPDATE muc_hien_thi
SET vi_tri = 2
WHERE id = 1;

UPDATE muc_hien_thi
SET vi_tri = 1
WHERE id = 2;

COMMIT;
```

At transaction end, the final values are unique, so commit succeeds.

**Key difference:** standalone unique indexes do not have the `DEFERRABLE` property; index uniqueness checks happen during statement execution. When deferral is needed, use a deferrable constraint and design operations accordingly.

Not all constraints can be deferred in PostgreSQL; for example, `CHECK` and `NOT NULL` are not deferrable constraints. Consult documentation for your PostgreSQL version when using this feature.

## 11. When to Use a UNIQUE Constraint vs. a Unique Index

| Situation | Usually suitable choice | Reason |
| --- | --- | --- |
| Secondary identifier unique across all rows | `UNIQUE` constraint | Directly expresses table integrity rules. |
| Composite pair `(ma_khach, ma_ngoai_he_thong)` must be unique | Composite `UNIQUE` constraint | Rule applies to all rows and plain columns. |
| Email unique after `lower(email)` normalization | Unique expression index | Rule applies to an expression, not raw values. |
| Only one active record per user | Partial unique index | Rule applies only when predicate holds. |
| Must defer checking until transaction commit | Deferrable `UNIQUE` constraint | Standalone unique indexes do not support deferral. |
| Need unique index for lookups without a named constraint | Standalone unique index | Still enforces uniqueness and serves queries. |

**Recommendation:** prefer constraints when expressing standard table-wide data rules. Choose standalone unique indexes when expressions, partial conditions, or specific physical index attributes are needed. Avoid creating both a constraint and a duplicate unique index on the same keys without a clear reason.

## 12. Adding a UNIQUE Constraint to a Table with Existing Data

When adding a uniqueness rule to an active table, first locate and resolve duplicate data. Otherwise, constraint/index creation will fail.

### 12.1. Finding duplicate value groups

```sql
SELECT
    email,
    COUNT(*) AS so_hang
FROM nguoi_dung_email
GROUP BY email
HAVING COUNT(*) > 1
ORDER BY so_hang DESC, email;
```

If the rule is case-insensitive, inspect the exact expression:

```sql
SELECT
    lower(email) AS email_chuan_hoa,
    COUNT(*) AS so_hang
FROM nguoi_dung_email
GROUP BY lower(email)
HAVING COUNT(*) > 1
ORDER BY so_hang DESC, email_chuan_hoa;
```

Never delete duplicates automatically without a business rule specifying which record is canonical, which needs merging, or what history must be preserved.

### 12.2. Adding a unique constraint

After resolving duplicate data:

```sql
ALTER TABLE nguoi_dung_email
ADD CONSTRAINT uq_nguoi_dung_email
UNIQUE (email);
```

PostgreSQL builds the required unique index. If duplicate data arrives during deployment, the command can fail; plan for locks, deployment windows, and error handling.

### 12.3. Creating a unique index concurrently

For large tables, PostgreSQL supports:

```sql
CREATE UNIQUE INDEX CONCURRENTLY ux_nguoi_dung_email
ON nguoi_dung_email (email);
```

`CONCURRENTLY` reduces write blocking compared to regular index creation, though the build process is more complex, requires multiple scans, and may wait on older transactions. This command **cannot run inside a transaction block**.

If duplicate data exists or conflicts arise during build, the command can fail and leave an index in an invalid state. Check index validity and drop invalid indexes before retrying.

### 12.4. Attaching a qualifying unique index as a constraint

PostgreSQL can attach an existing matching unique index to a table as a constraint using `USING INDEX`:

```sql
ALTER TABLE nguoi_dung_email
ADD CONSTRAINT uq_nguoi_dung_email
UNIQUE USING INDEX ux_nguoi_dung_email;
```

The index must satisfy PostgreSQL's requirements, such as being an eligible unique B-tree index on the constraint's columns; partial indexes and expression indexes cannot be converted into standard unique constraints this way.

Specific rollout procedures must be tested on your PostgreSQL version and real schema, especially when tables are large or the system has live write traffic.

## 13. Dropping and Maintenance

If the unique index was created standalone:

```sql
DROP INDEX ux_khach_hang_email;
```

If the index was auto-created to back a unique constraint, drop the **constraint**:

```sql
ALTER TABLE nguoi_dung
DROP CONSTRAINT uq_nguoi_dung_email;
```

PostgreSQL automatically removes the backing index for that constraint. You cannot arbitrarily run `DROP INDEX` on a constraint's backing index while bypassing constraint removal.

Before dropping any unique constraint/index, verify:

- Does the application rely on that uniqueness?
- Does `ON CONFLICT` use this constraint/index as a conflict target?
- Do foreign keys or other objects depend on that uniqueness?
- Is there an alternative protection mechanism before removing the index?

Removing unique enforcement can immediately allow duplicate data if the system keeps receiving writes.

## 14. Limitations of UNIQUE and Unique Indexes

A unique constraint/index enforces only **the comparison rule defined by the index keys**. It does not inherently understand arbitrary business rules.

Examples:

- "One person may have at most three accounts" is a multi-row counting rule, not single-value uniqueness.
- "No two appointments for the same doctor may overlap in time" requires range constraints or an appropriate mechanism; uniqueness on start timestamp alone is insufficient.
- "Email is unique within a tenant" requires composite uniqueness `(tenant_id, email)` or matching expression/partial indexes.
- "Codes must be unique after custom Unicode normalization" requires explicitly defining normalization and collation, rather than assuming `lower()` covers everything.

PostgreSQL offers other tools such as exclusion constraints for certain non-overlapping rules. Rules spanning multiple tables or complex conditions may require transaction design, explicit locking, or appropriate isolation levels.

## 15. Comprehensive Lab

The following examples use PostgreSQL in a test database/schema. Never run `DROP TABLE` on production data.

### Step 1 — Create table and unique constraint

```sql
CREATE TABLE san_pham_demo (
    ma_sp BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_nha_cung_cap BIGINT NOT NULL,
    ma_ngoai_he_thong VARCHAR(40) NOT NULL,
    ten_sp TEXT NOT NULL,
    CONSTRAINT uq_sp_nha_cung_cap_ma_ngoai
        UNIQUE (ma_nha_cung_cap, ma_ngoai_he_thong)
);
```

### Step 2 — Insert valid data

```sql
INSERT INTO san_pham_demo
    (ma_nha_cung_cap, ma_ngoai_he_thong, ten_sp)
VALUES
    (10, 'A-001', 'Keyboard'),
    (10, 'A-002', 'Mouse'),
    (20, 'A-001', 'Monitor');
```

Code `'A-001'` is allowed for both suppliers 10 and 20 because the **combination** `(ma_nha_cung_cap, ma_ngoai_he_thong)` differs.

### Step 3 — Attempt duplicate combination insert

```sql
INSERT INTO san_pham_demo
    (ma_nha_cung_cap, ma_ngoai_he_thong, ten_sp)
VALUES
    (10, 'A-001', 'Keyboard alternate edition');
```

PostgreSQL rejects it because the key combination already exists.

### Step 4 — Insert same code for another supplier

```sql
INSERT INTO san_pham_demo
    (ma_nha_cung_cap, ma_ngoai_he_thong, ten_sp)
VALUES
    (30, 'A-001', 'Hard drive');
```

Valid because supplier 30 does not yet have code `'A-001'`.

### Step 5 — Inspect constraints and indexes

```sql
SELECT conname, contype, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'san_pham_demo'::regclass
ORDER BY conname;

SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'san_pham_demo'
ORDER BY indexname;
```

Compare:

- The primary key has a backing unique index.
- The composite unique constraint has a backing unique index.
- No identical extra index is needed on the same key combination.

## 16. Common Mistakes

**Mistake 1 — "UNIQUE constraints and unique indexes are completely unrelated."**  
No. In PostgreSQL, unique constraints are implemented via unique B-tree indexes; main differences lie in declarative intent and specialized capabilities of standalone indexes.

**Mistake 2 — "Adding PRIMARY KEY and also UNIQUE on the same column is safer."**  
Unnecessary if enforcing the same rule. It creates duplicate indexes, adding write cost and storage.

**Mistake 3 — "UNIQUE always means the column is NOT NULL."**  
No. In PostgreSQL, unique constraints by default allow multiple `NULL`s; add `NOT NULL` explicitly if values are mandatory.

**Mistake 4 — "UNIQUE(a,b) forbids a or b from repeating individually."**  
No. It only forbids the `(a,b)` pair from repeating.

**Mistake 5 — "Running a SELECT check before INSERT is enough."**  
No. Two concurrent transactions can both observe absence. Database-level unique enforcement is the true safeguard.

**Mistake 6 — "Unique indexes only serve speed."**  
No. They also reject duplicate keys on writes.

**Mistake 7 — "A partial unique index is equivalent to a UNIQUE constraint for all rows."**  
No. A partial index applies only to rows satisfying its predicate.

**Mistake 8 — "A unique index on email automatically ignores letter case."**  
Not by default. Choose appropriate collation, expressions, or normalization rules.

**Mistake 9 — "Every unique index can be deferred until COMMIT."**  
No. PostgreSQL supports deferral only for unique constraints declared `DEFERRABLE`; standalone unique indexes lack this mode.

**Mistake 10 — "CREATE UNIQUE INDEX CONCURRENTLY runs inside a transaction."**  
No. PostgreSQL disallows running it inside a transaction block.

**Mistake 11 — "If creating a unique index fails, nothing is left behind."**  
No. An invalid index can remain after certain concurrent index build failures; check and clean up before retrying.

**Mistake 12 — "All DBMSs handle NULL in UNIQUE like PostgreSQL."**  
No. Check documentation and test behavior on the target DBMS.

## 17. Self-Check Exercises

**Question 1.** What is the core difference between `UNIQUE (email)` and `PRIMARY KEY (email)`?

*Suggested answer:* A primary key is both unique and non-`NULL` and serves as the table's sole primary identifier; a unique constraint is an additional uniqueness rule and by default in PostgreSQL allows multiple `NULL`s.

**Question 2.** An enrollment table has `UNIQUE (ma_sv, ma_hp, hoc_ky)`. Can two different students enroll in the same course in the same term?

*Suggested answer:* Yes, because the key combination differs on `ma_sv`.

**Question 3.** Does PostgreSQL by default allow two rows with `email = NULL` when a column only has `UNIQUE(email)`?

*Suggested answer:* Yes. Default `NULLS DISTINCT` prevents `NULL`s from being treated as duplicates; if unwanted, use `NOT NULL` or `NULLS NOT DISTINCT` depending on requirements.

**Question 4.** How do you prevent `An@example.com` and `an@example.com` from coexisting in PostgreSQL?

*Suggested answer:* Create a unique expression index on `lower(email)` if it matches the application's normalization policy.

**Question 5.** A soft-delete system requires each email to have at most one active account. Which tool should be used?

*Suggested answer:* A partial unique index on `lower(email)` with predicate `WHERE da_xoa = FALSE`.

**Question 6.** Why is checking `SELECT` before `INSERT` insufficient to guarantee uniqueness?

*Suggested answer:* Two concurrent transactions can both see no existing row and then both insert; a database-level unique index/constraint must enforce the check.

**Question 7.** When should you choose a unique constraint over a standalone unique index?

*Suggested answer:* When the uniqueness rule applies to all rows across one or more regular columns and should be clearly declared in the schema.

**Question 8.** When is a standalone unique index needed?

*Suggested answer:* When uniqueness is required over an expression or only a subset of rows, such as `lower(email)` or a partial index.

**Question 9.** Why is a `DEFERRABLE` unique constraint helpful when swapping two unique values?

*Suggested answer:* Checking can be deferred to transaction end, permitting temporary intermediate duplicates while requiring the final state to be unique.

**Question 10.** In PostgreSQL, can `CREATE UNIQUE INDEX CONCURRENTLY` run inside `BEGIN ... COMMIT`?

*Suggested answer:* No. It must run outside a transaction block.

**Question 11.** Does a composite unique index `(tenant_id, email)` guarantee emails are unique across the whole system?

*Suggested answer:* No. It only ensures email uniqueness within each tenant; two different tenants can use the same email.

**Question 12.** If `CREATE UNIQUE INDEX CONCURRENTLY` fails, what must be done before retrying?

*Suggested answer:* Inspect index status, identify and clean up duplicate data, drop the invalid index if one remains, and only then retry.

## Summary

A **UNIQUE constraint** expresses an integrity rule requiring a column or combination of columns not to duplicate; in PostgreSQL, this constraint is enforced by a **unique B-tree index**. A **standalone unique index** also prevents duplicate keys and serves lookups, while supporting more flexible rules such as uniqueness on expressions or across row subsets.

When designing, distinguish `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, composite keys, and `NULL` policies; never rely on application-side duplicate checks to guard against concurrent writes. Choose constraints for regular data rules, choose partial or expression unique indexes when business rules demand them, and plan duplicate cleanup before deploying onto active tables. Proper uniqueness design lets the database safeguard integrity even when multiple applications and transactions write concurrently.
