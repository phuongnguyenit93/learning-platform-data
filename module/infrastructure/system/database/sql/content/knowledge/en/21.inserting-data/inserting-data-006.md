# RETURNING, OUTPUT, and Post-INSERT Data Retrieval Mechanisms Across SQL Dialects

When an application inserts a customer, order, or event record into a database, `INSERT` means more than just “one row was saved.” The application often needs to know the **exact newly generated ID**, **database-assigned creation timestamp**, **default status**, **computed expression values**, or other fields from the newly persisted record.

Example:

~~~sql
INSERT INTO khach_hang (ten) VALUES ('An');
~~~

Suppose `id` is an auto-generated key and `trang_thai` has `DEFAULT 'MOI'`. After the statement runs, the program needs a result like:

~~~text
id = 1257
ten = 'An'
trang_thai = 'MOI'
tao_luc = <database-assigned timestamp>
~~~

**The number 1257 is purely illustrative:** in a real database, never predict an auto-generated ID from the existing row count or the previous record's ID.

Different DBMSs provide different mechanisms to return data from newly inserted rows:

- **PostgreSQL:** `INSERT ... RETURNING ...`.
- **SQL Server:** `INSERT ... OUTPUT INSERTED....` or `OUTPUT ... INTO ...`.
- **Oracle Database:** typically `INSERT ... RETURNING ... INTO ...` into PL/SQL variables or driver bind variables.
- **MariaDB:** supports `INSERT ... RETURNING` starting in version 10.5.
- **SQLite:** supports `RETURNING` starting in version 3.35.0.
- **MySQL:** in MySQL 8.4 `INSERT` syntax, `RETURNING` is not supported in that style; typically use **`LAST_INSERT_ID()`**, driver generated-key APIs, or re-query by a unique business key.

This lesson belongs to the **Inserting Data** chapter of Database SQL, so the focus is retrieving results **immediately after an INSERT**. Examples with `UPDATE`, `DELETE`, and `MERGE` are included where helpful to distinguish before/after values and dialect support boundaries.

## 1. Why Retrieve Data About the Newly Inserted Record?

An `INSERT` statement can populate several values **not sent directly by the application**.

| Value Source | Example | Why the Application Needs It Back |
| --- | --- | --- |
| Auto-generated ID | `IDENTITY`, `AUTO_INCREMENT`, sequence | Used as a foreign key for orders, addresses, or line items |
| `DEFAULT` value | `trang_thai = 'MOI'` | Displays the exact status accepted by the database |
| Database-assigned timestamp | `DEFAULT CURRENT_TIMESTAMP` | Avoids guessing time from the application clock |
| Database-generated UUID | `DEFAULT gen_random_uuid()` in PostgreSQL | Returns the new identifier in API responses |
| Normalized/computed values | Computed columns or applicable trigger logic | Reflects the exact values produced by the write |
| Business keys | `ma_yeu_cau`, `ma_don` | Correlates inputs with output rows in batch operations |

For example:

~~~mermaid
flowchart LR
    A["Application\nSends name and request key"] --> B["INSERT"]
    B --> C["Database\nGenerates ID, applies DEFAULT,\nchecks constraints"]
    C --> D["RETURNING / OUTPUT Result\nID, status, timestamp"]
    D --> E["Application\nReads exact generated key"]
~~~

When the database can return data from the write statement itself, you usually **do not need a separate `SELECT`** just to guess which record was created. However, receiving returned values does not mean the transaction has **`COMMIT`ted**; keep those two facts separate.

### 1.1. Three Concepts Often Confused

1. **Affected row count:** e.g., “1 row inserted”; reveals neither generated IDs nor timestamps.
2. **Generated key:** usually a single ID, retrievable via SQL or driver APIs.
3. **Returned row:** a set of columns/expressions from the affected row, including IDs, status, timestamps, and computed columns.

An API returning `affectedRows = 1` does not mean it returned `id`. Conversely, a `RETURNING` clause can return **multiple columns across multiple rows**.

### 1.2. Two Common Business Patterns

**Insert one customer, then create one order:**

~~~text
INSERT customer → capture actual khach_hang_id → INSERT order with that FK
~~~

**Insert multiple customers in one batch:**

~~~text
Send (ma_yeu_cau, ten) for multiple customers
→ receive multiple (ma_yeu_cau, id) rows
→ match results back to the original request records
~~~

In batch workflows, **input-to-output correlation** is often just as critical as obtaining the IDs.

## 2. PostgreSQL Practice Dataset

We will create two temporary tables modeling a customer–order relationship. Use the **same PostgreSQL session** across the examples; temporary tables disappear once the session ends.

~~~sql
CREATE TEMP TABLE khach_hang_ret (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_yeu_cau TEXT NOT NULL UNIQUE,
    ten TEXT NOT NULL,
    email TEXT,
    trang_thai TEXT NOT NULL DEFAULT 'MOI'
        CHECK (trang_thai IN ('MOI', 'DA_XAC_MINH', 'TAM_KHOA')),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    da_xac_minh BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TEMP TABLE don_hang_ret (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL
        REFERENCES khach_hang_ret(id),
    ma_don TEXT NOT NULL UNIQUE,
    gia_tri NUMERIC(12, 2) NOT NULL
        CHECK (gia_tri >= 0),
    trang_thai TEXT NOT NULL DEFAULT 'MOI',
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Key columns:

| Column | Role | Value Source |
| --- | --- | --- |
| `khach_hang_ret.id` | Internal primary key | `GENERATED ALWAYS AS IDENTITY` |
| `khach_hang_ret.ma_yeu_cau` | Unique input correlation key | Sent by application |
| `khach_hang_ret.ten` | Customer name | Sent by application |
| `khach_hang_ret.trang_thai` | Initial status | `DEFAULT 'MOI'` when omitted |
| `khach_hang_ret.tao_luc` | Creation timestamp | `DEFAULT CURRENT_TIMESTAMP` |
| `khach_hang_ret.da_xac_minh` | Verification flag | `DEFAULT FALSE` |
| `don_hang_ret.khach_hang_id` | Foreign key | Captured from newly inserted customer ID |
| `don_hang_ret.id` | Order primary key | `IDENTITY` |

`ma_yeu_cau` is used for **correlation and illustrating uniqueness**. It does not replace a full application idempotency mechanism; real systems must define uniqueness scope, key lifetime, and how repeated requests with differing payloads are handled.

**Note on sample outputs:** IDs and timestamps below are generated at runtime by the database, so this lesson describes **column names, row counts, and semantic meaning** rather than assuming IDs start at 1 or timestamps are fixed.

## 3. PostgreSQL: Basic INSERT ... RETURNING

Common syntax:

~~~sql
INSERT INTO ten_bang (cot_1, cot_2, ...)
VALUES (gia_tri_1, gia_tri_2, ...)
RETURNING cot_a, cot_b, ...;
~~~

Example:

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten, email)
VALUES ('REQ-KH-001', 'An', 'an@example.test')
RETURNING
    id,
    ma_yeu_cau,
    ten,
    trang_thai,
    tao_luc,
    da_xac_minh;
~~~

This returns **one row** corresponding to the newly inserted customer, containing:

~~~text
id            = <database-generated ID>
ma_yeu_cau    = REQ-KH-001
ten           = An
trang_thai    = MOI
tao_luc       = <database-assigned TIMESTAMPTZ>
da_xac_minh   = false
~~~

**Effect of `RETURNING`:** the statement both writes data and **returns a result set of the affected rows**, sparing the application from guessing IDs or issuing a separate `SELECT` just to read default values.

### 3.1. RETURNING * vs. Column Lists

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-KH-002', 'Binh')
RETURNING *;
~~~

`RETURNING *` returns **every output column of the target table**, which is handy during practice. In production APIs, list columns explicitly:

~~~sql
RETURNING id, ma_yeu_cau, trang_thai, tao_luc
~~~

Why: it trims network payload, avoids accidentally exposing internal or sensitive columns, and keeps response contracts stable if new columns are added later.

### 3.2. Expressions and Aliases in RETURNING

PostgreSQL's `RETURNING` supports an expression list just like `SELECT`:

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-KH-003', 'Chi')
RETURNING
    id,
    upper(ten) AS ten_viet_hoa,
    (id::text || ':' || ma_yeu_cau) AS ma_tham_chieu,
    CASE
        WHEN da_xac_minh THEN 'DA_XAC_MINH'
        ELSE 'CHUA_XAC_MINH'
    END AS tinh_trang;
~~~

Expressions only produce **columns in the returned result set**. For instance, `ten_viet_hoa` does not overwrite the stored name in uppercase; updating physical columns requires explicit write logic.

### 3.3. RETURNING Is Not a Standalone SELECT

`RETURNING` is a **clause of the executing `INSERT` statement**:

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-KH-004', 'Dung')
RETURNING id;
~~~

Do not write:

~~~sql
-- Invalid syntax:
-- INSERT ...;
-- RETURNING id;
~~~

And do not place `RETURNING` arbitrarily between `VALUES`, `ON CONFLICT`, and other clauses. In PostgreSQL `INSERT`, `RETURNING` goes at the **end of the `INSERT` statement**.

## 4. RETURNING with DEFAULT, IDENTITY, NULL, and Timestamps

Most values retrieved after `INSERT` come from **schema rules**.

### 4.1. Omitting Columns So the Database Applies DEFAULT

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-KH-005', 'Em')
RETURNING
    id,
    trang_thai,
    tao_luc,
    da_xac_minh;
~~~

`trang_thai` returns `'MOI'`, `da_xac_minh` returns `FALSE`, `tao_luc` holds the database-assigned timestamp, and `id` is the newly generated `IDENTITY` key.

You can also specify `DEFAULT` explicitly:

~~~sql
INSERT INTO khach_hang_ret
    (ma_yeu_cau, ten, trang_thai, da_xac_minh)
VALUES
    ('REQ-KH-006', 'Giang', DEFAULT, DEFAULT)
RETURNING id, trang_thai, da_xac_minh;
~~~

For these columns, omitting them and passing `DEFAULT` produce equivalent effects.

### 4.2. NULL Does Not Mean DEFAULT

These two statements **behave differently**:

~~~sql
-- Uses default:
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-KH-007', 'Ha')
RETURNING trang_thai;

-- Rejected by NOT NULL if executed:
-- INSERT INTO khach_hang_ret (ma_yeu_cau, ten, trang_thai)
-- VALUES ('REQ-KH-008', 'Hai', NULL);
~~~

When an application **explicitly passes `NULL`**, the database does not convert it to `DEFAULT 'MOI'` just because a default exists. On nullable columns, passing `NULL` stores `NULL`; on `NOT NULL` columns, the insert fails.

Therefore, when designing DTOs or ORMs, distinguish clearly between an **omitted** field and a field **explicitly sent as `null`**.

### 4.3. IDENTITY Does Not Guarantee Contiguity

`GENERATED ALWAYS AS IDENTITY` lets the database manage keys. Sequence-generated numbers can **skip values** on failed transactions, rollbacks, contention, caching, or sequence settings.

Never write code like:

~~~sql
-- Unsafe and incorrect:
-- SELECT MAX(id) + 1 FROM khach_hang_ret;
-- INSERT INTO khach_hang_ret (id, ...) VALUES (<guessed_value>, ...);
~~~

`MAX(id)+1` is not a valid way to obtain or generate keys and causes race conditions under concurrent inserts. Let the database allocate auto-generated keys and retrieve them through the proper mechanism.

### 4.4. CURRENT_TIMESTAMP vs. Actual Write Moment

In PostgreSQL, `CURRENT_TIMESTAMP` reflects the **start time of the current transaction**. If one transaction executes multiple `INSERT`s at different moments, all rows can share the same `tao_luc` under this default. If you need the wall-clock time at evaluation, PostgreSQL offers `clock_timestamp()` with different semantics.

`RETURNING tao_luc` retrieves **the exact value stored per the column's definition**. Do not assume the timestamp always marks packet arrival or differs for every row.

## 5. PostgreSQL: Inserting Multiple Rows and Returning Multiple Rows

For a multi-row `INSERT ... VALUES`:

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES
    ('REQ-BATCH-001', 'Hong'),
    ('REQ-BATCH-002', 'Lan'),
    ('REQ-BATCH-003', 'Minh')
RETURNING
    id,
    ma_yeu_cau,
    ten,
    trang_thai;
~~~

This returns **three rows** if all three succeed. Each row carries the ID and columns of one newly inserted customer.

### 5.1. Do Not Match IDs to Inputs by Returned Position

Suppose the client sent:

~~~text
Input 0: REQ-BATCH-001 / Hong
Input 1: REQ-BATCH-002 / Lan
Input 2: REQ-BATCH-003 / Minh
~~~

Never assume that:

~~~text
Output[0] always corresponds to Input[0]
Output[1] always corresponds to Input[1]
Output[2] always corresponds to Input[2]
~~~

**Returned row order is not a guaranteed mapping contract across all `INSERT` forms, execution plans, and DBMSs.** Especially when driven by `INSERT ... SELECT`, filtering, or conflict resolution, positional matching is unreliable.

In our example, correlate by the **unique `ma_yeu_cau`**:

| Input Data | Column to Match Output Row | Data Extracted from Output |
| --- | --- | --- |
| `REQ-BATCH-001` | `ma_yeu_cau` | Actual `id` and `trang_thai` |
| `REQ-BATCH-002` | `ma_yeu_cau` | Actual `id` and `trang_thai` |
| `REQ-BATCH-003` | `ma_yeu_cau` | Actual `id` and `trang_thai` |

Ideally, the correlation key carries a **unique constraint** or a design-guaranteed mapping. Never correlate by `ten`: multiple customers can share a name.

### 5.2. Mismatch Between Input Count and Returned Row Count

A statement can return **fewer output rows than inputs**—for example, when using `ON CONFLICT DO NOTHING` in PostgreSQL. Never write code asserting “100 inputs always yield 100 IDs” if duplicates may be skipped.

Determine **which inputs were inserted, updated, or skipped** based on your conflict policy and correlation key.

### 5.3. INSERT ... SELECT Also Supports RETURNING

~~~sql
WITH nguon (ma_yeu_cau, ten) AS (
    VALUES
        ('REQ-SRC-001', 'Ngan'),
        ('REQ-SRC-002', 'Phuc')
)
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
SELECT ma_yeu_cau, ten
FROM nguon
RETURNING id, ma_yeu_cau, ten;
~~~

`RETURNING` outputs rows inserted into the **target table**, not a raw copy of the source table. In PostgreSQL, `RETURNING` on a standard `INSERT` references **target table columns**. If you need an input request token echoed back, persist it intentionally in a target column like `ma_yeu_cau`.

## 6. PostgreSQL: Combining ON CONFLICT with RETURNING

In applications with `UNIQUE` constraints, requests may be retried. PostgreSQL provides `ON CONFLICT`.

### 6.1. DO NOTHING: No Insert Means No RETURNING Row

Customer `REQ-KH-001` was already inserted in Section 3:

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-KH-001', 'An')
ON CONFLICT (ma_yeu_cau) DO NOTHING
RETURNING id, ma_yeu_cau;
~~~

If the unique key already exists, the statement **inserts nothing**; `RETURNING` returns **0 rows**. It does not automatically return the ID of the existing conflicting row.

The application must distinguish:

- **One row returned:** the insert created the record on this attempt.
- **Zero rows returned:** skipped due to conflict; follow explicit lookup logic if the existing ID is still needed.

Never call an empty `ResultSet` “the database lost the ID.”

### 6.2. DO UPDATE: Returns Inserted or Updated Rows

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-KH-001', 'An Moi')
ON CONFLICT (ma_yeu_cau)
DO UPDATE SET ten = EXCLUDED.ten
RETURNING id, ma_yeu_cau, ten, trang_thai;
~~~

If the row already exists, its name is **updated** and `RETURNING` outputs the post-update values per PostgreSQL semantics.

However:

> Never use `DO UPDATE` mechanically just to “fetch the old ID.”

Updating can fire triggers, log audits, take locks, touch timestamps, or trigger side effects. In an idempotent system, explicitly define how **identical retry payloads**, **conflicting changed payloads**, and existing-ID lookups are handled.

### 6.3. DO UPDATE ... WHERE May Return Zero Rows

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-KH-001', 'An Moi Hon')
ON CONFLICT (ma_yeu_cau)
DO UPDATE SET ten = EXCLUDED.ten
WHERE khach_hang_ret.ten IS DISTINCT FROM EXCLUDED.ten
RETURNING id, ma_yeu_cau, ten;
~~~

If the `WHERE` condition on the update branch is **not satisfied**, the row may be locked for conflict resolution yet **not updated**, so no row appears in `RETURNING`.

This is another reason output row count does not always equal input row count.

### 6.4. Proper Idempotency Design

A typical pattern is:

1. Generate a **unique request key** (client-supplied or server-preallocated) ensuring retries of the same logical action carry the same key.
2. Enforce/write through a database `UNIQUE` constraint.
3. If the key already exists, **verify the payload** and return the stored result or reject mismatched retries per policy.
4. Do not assume a single `ON CONFLICT DO NOTHING RETURNING` handles all concurrency alone; re-reading results may require transactions, appropriate isolation, or locking.

## 7. PostgreSQL: Capturing Customer ID to Create an Order

A classic use case is capturing a parent row's ID to insert child rows.

### 7.1. Two INSERT Statements in One Transaction

In application code:

~~~text
BEGIN
INSERT customer ... RETURNING id
Read id from result
INSERT order ... (khach_hang_id = captured id)
COMMIT
~~~

An application-managed variable depends on the driver. **Never** fetch `MAX(id)`, and **never** fetch the “last row in the table” with an unconstrained `SELECT`.

Advantage: clear step-by-step control, easy to use in APIs. Key requirement: use the **same transaction and connection** across steps that must stay atomic.

### 7.2. PostgreSQL: Data-Modifying CTE Passing ID Directly to the Next INSERT

PostgreSQL lets one SQL statement combine both operations via `WITH` and `RETURNING`:

~~~sql
WITH
khach_moi AS (
    INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
    VALUES ('REQ-CHA-001', 'Quynh')
    RETURNING id AS khach_hang_id, ma_yeu_cau
),
don_moi AS (
    INSERT INTO don_hang_ret
        (khach_hang_id, ma_don, gia_tri)
    SELECT
        khach_hang_id,
        'DON-GHEP-001',
        250000
    FROM khach_moi
    RETURNING
        id AS don_hang_id,
        khach_hang_id,
        ma_don,
        trang_thai,
        tao_luc
)
SELECT
    k.khach_hang_id,
    k.ma_yeu_cau,
    d.don_hang_id,
    d.ma_don,
    d.trang_thai,
    d.tao_luc
FROM khach_moi AS k
JOIN don_moi AS d
    ON d.khach_hang_id = k.khach_hang_id;
~~~

**Data flow:**

~~~mermaid
flowchart TD
    A["INSERT khach_hang_ret"] --> B["RETURNING khach_hang_id"]
    B --> C["INSERT don_hang_ret\nreceives FK from khach_moi"]
    C --> D["RETURNING don_hang_id, ma_don"]
    B --> E["SELECT parent + child result"]
    D --> E
~~~

Here, data flows between the two DML parts through the **CTE's `RETURNING` output**, not an arbitrary query against the newly modified target table.

**Advanced PostgreSQL note:** data-modifying CTEs follow specific execution and snapshot rules; DML sub-branches must not modify the same target row concurrently, and physical execution order across branches cannot be relied upon outside explicit `RETURNING` data dependencies. For complex business workflows, a multi-statement transaction is often clearer.

### 7.3. Why Can't This Pattern Be Copied Verbatim to SQLite?

SQLite supports `INSERT ... RETURNING`, yet **does not allow using a DML `RETURNING` clause as a CTE/table input to another `SELECT` or `INSERT`** the way PostgreSQL data-modifying CTEs do. Issue sequential statements on the **same connection and transaction** via application code instead, or structure queries as SQLite supports.

**Sharing the keyword `RETURNING` does not mean DML-with-`WITH` composition works identically across DBMSs.**

## 8. PostgreSQL: RETURNING Also Works for UPDATE and DELETE

Even though this lesson focuses on inserting data, understanding this distinction keeps “newly inserted rows” separate from “modified rows.”

### 8.1. UPDATE ... RETURNING

~~~sql
UPDATE khach_hang_ret
SET trang_thai = 'DA_XAC_MINH',
    da_xac_minh = TRUE
WHERE ma_yeu_cau = 'REQ-KH-001'
RETURNING id, ma_yeu_cau, trang_thai, da_xac_minh;
~~~

`RETURNING` here outputs the **new values of the updated row**. If `WHERE` matches nothing, it returns **0 rows**.

### 8.2. DELETE ... RETURNING

~~~sql
DELETE FROM khach_hang_ret
WHERE ma_yeu_cau = 'REQ-KH-007'
RETURNING id, ma_yeu_cau, ten;
~~~

`DELETE ... RETURNING` returns data from the **row just deleted**, not post-delete values (since the row no longer exists).

In real environments, verify keys, permissions, and `WHERE` predicates. Never run `DELETE` examples against production data without understanding foreign keys, cascades, and business consequences.

### 8.3. Newer PostgreSQL Versions and MERGE

Modern PostgreSQL also supports `RETURNING` on `MERGE` in applicable releases. Some recent releases support referencing **old and new values** directly in `RETURNING`, though exact syntax and availability depend on **server version**.

For standard inserts, the safe, readable pattern remains:

~~~sql
INSERT INTO ... VALUES (...)
RETURNING id, cot_mac_dinh, cot_thoi_gian;
~~~

Do not copy `OLD`/`NEW` syntax from newer PostgreSQL docs onto an older server without verifying its version.

## 9. SQL Server: OUTPUT INSERTED Instead of RETURNING

SQL Server uses **`OUTPUT`** to return data from rows affected by `INSERT`, `UPDATE`, `DELETE`, or `MERGE`. For `INSERT`, post-operation values are referenced using the **`INSERTED.`** prefix.

### 9.1. Illustrative T-SQL Table

The snippet below is **SQL Server** syntax—do not run it directly on PostgreSQL:

~~~sql
CREATE TABLE dbo.KhachHangOutputDemo (
    Id BIGINT IDENTITY(1,1) PRIMARY KEY,
    MaYeuCau NVARCHAR(40) NOT NULL UNIQUE,
    Ten NVARCHAR(100) NOT NULL,
    TrangThai NVARCHAR(20) NOT NULL
        CONSTRAINT DF_KhachHangDemo_TrangThai DEFAULT N'MOI',
    TaoLuc DATETIME2(3) NOT NULL
        CONSTRAINT DF_KhachHangDemo_TaoLuc DEFAULT SYSUTCDATETIME()
);
~~~

`Id` is generated by `IDENTITY(1,1)`, `TrangThai` defaults to `N'MOI'`, and `TaoLuc` uses SQL Server's `SYSUTCDATETIME()`.

### 9.2. INSERT ... OUTPUT INSERTED...

~~~sql
INSERT INTO dbo.KhachHangOutputDemo (MaYeuCau, Ten)
OUTPUT
    INSERTED.Id,
    INSERTED.MaYeuCau,
    INSERTED.TrangThai,
    INSERTED.TaoLuc
VALUES (N'REQ-SQL-001', N'An');
~~~

How to read it:

- `INSERT INTO ... (MaYeuCau, Ten)`: specifies target table and written columns.
- `OUTPUT INSERTED.Id, ...`: requests columns of the **newly inserted row**.
- `VALUES (...)`: input values.

**Syntax order to remember:** in SQL Server, `OUTPUT` goes **before `VALUES` or the `INSERT` data source**, not after `VALUES` like PostgreSQL's `RETURNING`.

Compare the two equivalent statements:

~~~sql
-- PostgreSQL:
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-PG-X', 'An')
RETURNING id, trang_thai;
~~~

~~~sql
-- SQL Server:
INSERT INTO dbo.KhachHangOutputDemo (MaYeuCau, Ten)
OUTPUT INSERTED.Id, INSERTED.TrangThai
VALUES (N'REQ-MS-X', N'An');
~~~

They serve a similar goal, yet **differ in column naming, clause placement, and trigger interaction**.

### 9.3. OUTPUT INSERTED.* vs. Column Lists

SQL Server supports outputting all columns via `INSERTED.*`. In real APIs, however, return only what is needed:

~~~sql
OUTPUT INSERTED.Id, INSERTED.TrangThai
~~~

Returning the entire row adds unnecessary network traffic and can leak fields the caller should not see. A DML statement should not become an automatic leak of personal data simply because `OUTPUT INSERTED.*` is convenient.

## 10. SQL Server: OUTPUT INTO Saves Results into a Table Variable

Besides streaming a result set straight to the client, SQL Server can route `OUTPUT` into a **table variable** or permitted target table:

~~~sql
DECLARE @KetQua TABLE (
    Id BIGINT,
    MaYeuCau NVARCHAR(40),
    TrangThai NVARCHAR(20),
    TaoLuc DATETIME2(3)
);

INSERT INTO dbo.KhachHangOutputDemo (MaYeuCau, Ten)
OUTPUT
    INSERTED.Id,
    INSERTED.MaYeuCau,
    INSERTED.TrangThai,
    INSERTED.TaoLuc
INTO @KetQua (Id, MaYeuCau, TrangThai, TaoLuc)
VALUES (N'REQ-SQL-002', N'Binh');

SELECT Id, MaYeuCau, TrangThai, TaoLuc
FROM @KetQua;
~~~

`@KetQua` is a **table variable scoped to the T-SQL batch**, not a new permanent customer table. It can be queried, filtered, or joined with other datasets in T-SQL.

### 10.1. Triggers: Important Caveat When Using OUTPUT

Per SQL Server rules, if the target table has an **enabled trigger for that DML operation**, bare **`OUTPUT` without `INTO`** is generally rejected. **`OUTPUT ... INTO`** is commonly used to capture output in that situation, though the `INTO` target itself has restrictions on triggers, constraints, and object types.

Another critical distinction: in SQL Server, `OUTPUT INSERTED` reflects the row **after the DML operation but before triggers fire**. If a trigger subsequently modifies the row, **`OUTPUT` does not automatically capture the final post-trigger snapshot**.

Do not assume SQL Server's `OUTPUT` and PostgreSQL's `RETURNING` execute in the exact same order relative to triggers.

### 10.2. OUTPUT Can Emit Rows Even If the Statement Fails

SQL Server documentation warns that `OUTPUT` may stream rows to the client even if the statement encounters an error and rolls back. Therefore:

**Treat `OUTPUT` data as a committed result only after the entire statement and transaction have been confirmed successful.**

Never forward an ID downstream or return “created successfully” merely because the driver read an `OUTPUT` row before the statement errored out.

## 11. SQL Server: INSERTED and DELETED in UPDATE and DELETE

SQL Server distinguishes two virtual row images:

- **`INSERTED`**: new values after insert/update.
- **`DELETED`**: old values before update or delete.

`UPDATE` example:

~~~sql
UPDATE dbo.KhachHangOutputDemo
SET TrangThai = N'DA_XAC_MINH'
OUTPUT
    DELETED.Id,
    DELETED.TrangThai AS TrangThaiCu,
    INSERTED.TrangThai AS TrangThaiMoi
WHERE MaYeuCau = N'REQ-SQL-001';
~~~

During `UPDATE`, capturing both before and after values is great for auditing. For `DELETE`:

~~~sql
DELETE FROM dbo.KhachHangOutputDemo
OUTPUT DELETED.Id, DELETED.MaYeuCau
WHERE MaYeuCau = N'REQ-SQL-002';
~~~

`DELETED` here gives the values **just before the row was removed**.

### 11.1. OUTPUT in Multi-Row Operations

~~~sql
INSERT INTO dbo.KhachHangOutputDemo (MaYeuCau, Ten)
OUTPUT INSERTED.Id, INSERTED.MaYeuCau
VALUES
    (N'REQ-SQL-B1', N'Chi'),
    (N'REQ-SQL-B2', N'Dung');
~~~

SQL Server **does not guarantee the order of modified rows or `OUTPUT` rows** matches the order in the input list. To correlate records, use the unique `MaYeuCau` persisted in the target table—never zip two arrays by index.

Specifically with `INSERT ... SELECT`, `OUTPUT` on a regular `INSERT` references valid `INSERTED` columns; do not assume every column from the source `SELECT` is directly accessible in `OUTPUT`. If a correlation token is needed, ensure it is stored or mapped explicitly.

## 12. SQL Server: SCOPE_IDENTITY, @@IDENTITY, and IDENT_CURRENT

When you only need **a single identity value** from an `INSERT`, SQL Server also provides utility functions:

~~~sql
INSERT INTO dbo.KhachHangOutputDemo (MaYeuCau, Ten)
VALUES (N'REQ-SQL-003', N'Em');

SELECT CAST(SCOPE_IDENTITY() AS BIGINT) AS IdVuaSinh;
~~~

`SCOPE_IDENTITY()` returns the most recent identity value created within the **same session and same scope** (e.g., same batch or stored procedure per SQL Server scoping rules).

| Mechanism | Scope | Risk If Misused |
| --- | --- | --- |
| `OUTPUT INSERTED.Id` | Rows directly affected by the DML statement | Watch triggers, ordering, errors, and transactions |
| `SCOPE_IDENTITY()` | Latest identity in same session and scope | Single scalar only; does not return multiple columns/batch IDs |
| `@@IDENTITY` | Latest identity in session, across scopes | Can return an ID generated inside a trigger on another table |
| `IDENT_CURRENT('dbo.Table')` | Current identity of named table, **session-independent** | Affected by other sessions; never use to identify your request's row |

For APIs returning multiple columns or inserting multiple rows, `OUTPUT INSERTED....` expresses intent far more clearly than a scalar identity function.

**Never use `@@IDENTITY` or `IDENT_CURRENT` as a general-purpose way to fetch the ID of an `INSERT` you just ran.** Their scoping semantics fail under triggers and concurrent connections.

## 13. Oracle Database: RETURNING ... INTO

Oracle uses **`RETURNING ... INTO ...`** to bind DML outputs into **PL/SQL variables** or **client/driver bind variables**. It is not the PostgreSQL pattern of “append `RETURNING id` and get a tabular result set.”

### 13.1. Illustrative Oracle Table

~~~sql
CREATE TABLE khach_hang_oracle_demo (
    id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_yeu_cau VARCHAR2(40) NOT NULL UNIQUE,
    ten VARCHAR2(100) NOT NULL,
    trang_thai VARCHAR2(20) DEFAULT 'MOI' NOT NULL,
    tao_luc TIMESTAMP WITH TIME ZONE
        DEFAULT SYSTIMESTAMP NOT NULL
);
~~~

This syntax is for **Oracle**—do not run it verbatim on PostgreSQL, MySQL, or SQL Server.

### 13.2. Capturing Values into PL/SQL Variables

~~~sql
SET SERVEROUTPUT ON

DECLARE
    v_id khach_hang_oracle_demo.id%TYPE;
    v_trang_thai khach_hang_oracle_demo.trang_thai%TYPE;
BEGIN
    INSERT INTO khach_hang_oracle_demo (ma_yeu_cau, ten)
    VALUES ('REQ-ORA-001', 'An')
    RETURNING id, trang_thai INTO v_id, v_trang_thai;

    DBMS_OUTPUT.PUT_LINE(
        'ID=' || v_id || ', TrangThai=' || v_trang_thai
    );
END;
/
~~~

Explanation:

1. `DECLARE` defines two variables to hold the ID and status.
2. `INSERT ... VALUES` creates the row.
3. `RETURNING id, trang_thai INTO v_id, v_trang_thai` assigns returned values into those variables.
4. `DBMS_OUTPUT.PUT_LINE` prints output in tools supporting `DBMS_OUTPUT`.

`SET SERVEROUTPUT ON` is a directive for certain **Oracle SQL clients** like SQL*Plus/SQLcl, **not standard SQL inside a PL/SQL block**. The trailing `/` is also a block-execution delimiter for those tools. In application drivers, values are bound and retrieved differently.

### 13.3. RETURNING into Application Bind Variables

General pattern:

~~~sql
INSERT INTO khach_hang_oracle_demo (ma_yeu_cau, ten)
VALUES (:ma_yeu_cau, :ten)
RETURNING id INTO :id_moi;
~~~

The application must **register and bind `:id_moi` as an OUT parameter** via the Oracle driver API. Do not treat it like a pre-existing worksheet variable.

### 13.4. Multiple Rows: BULK COLLECT INTO Where Appropriate

In PL/SQL, a multi-row DML statement can use `RETURNING ... BULK COLLECT INTO` to populate a collection:

~~~sql
DECLARE
    TYPE t_ids IS TABLE OF khach_hang_oracle_demo.id%TYPE;
    v_ids t_ids;
BEGIN
    UPDATE khach_hang_oracle_demo
    SET trang_thai = 'DA_XAC_MINH'
    WHERE ma_yeu_cau LIKE 'REQ-ORA-%'
    RETURNING id BULK COLLECT INTO v_ids;

    FOR i IN 1 .. v_ids.COUNT LOOP
        DBMS_OUTPUT.PUT_LINE('ID=' || v_ids(i));
    END LOOP;
END;
/
~~~

This is a **multi-row `UPDATE` example illustrating bulk output syntax**, not advice to mass-update customers by prefix in production.

Oracle has specific rules and constraints across **static DML, dynamic SQL, `FORALL`, bind variables, and `BULK COLLECT`**. Never assume PostgreSQL-style `INSERT ... VALUES (...), (...) RETURNING` works identically across Oracle versions.

### 13.5. What If Zero Rows Are Returned?

When DML affects zero rows, `RETURNING INTO` variables are not populated with a valid ID. In PL/SQL, check **`SQL%ROWCOUNT`** after DML to detect how many rows were affected and handle zero-row outcomes.

**General rule:** use output variables only when DML actually succeeded with the expected row count.

## 14. MySQL: LAST_INSERT_ID and Generated Keys

MySQL must be distinguished carefully from MariaDB. In MySQL 8.4, do not write:

~~~sql
-- Not standard INSERT syntax in MySQL 8.4:
-- INSERT INTO khach_mysql (ten) VALUES ('An') RETURNING id;
~~~

Instead, MySQL relies on **`AUTO_INCREMENT`** and `LAST_INSERT_ID()`.

### 14.1. Illustrative MySQL Table

~~~sql
CREATE TABLE khach_mysql_demo (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    ma_yeu_cau VARCHAR(40) NOT NULL UNIQUE,
    ten VARCHAR(100) NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'MOI',
    tao_luc DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
);
~~~

### 14.2. Insert One Row and Retrieve the ID

~~~sql
INSERT INTO khach_mysql_demo (ma_yeu_cau, ten)
VALUES ('REQ-MY-001', 'An');

SELECT LAST_INSERT_ID() AS id_moi;
~~~

`LAST_INSERT_ID()` returns the first `AUTO_INCREMENT` value successfully generated by the most recent insert that produced such a value **on that same connection**, per MySQL rules.

**Crucial requirement:** read it on the **exact same connection** that ran `INSERT`. With connection pools, never return the connection to the pool and borrow an arbitrary connection to run `SELECT LAST_INSERT_ID()`.

### 14.3. Fetching Defaults via SELECT by ID

With `LAST_INSERT_ID()` alone, the application knows the ID, yet may still need the defaulted status and timestamp:

~~~sql
INSERT INTO khach_mysql_demo (ma_yeu_cau, ten)
VALUES ('REQ-MY-002', 'Binh');

SELECT
    id,
    ma_yeu_cau,
    trang_thai,
    tao_luc
FROM khach_mysql_demo
WHERE id = LAST_INSERT_ID();
~~~

An extra `SELECT` can be necessary here because **`LAST_INSERT_ID()` returns only the generated key**, not a full result set like `RETURNING id, trang_thai, tao_luc`.

In multi-step transactions, save the retrieved ID into an application variable immediately and use that variable for reading or writing child tables. Do not rely on `LAST_INSERT_ID()` after subsequent inserts on the same connection if they could overwrite it per MySQL semantics.

### 14.4. LAST_INSERT_ID vs. MAX(id)

`LAST_INSERT_ID()` is **connection-scoped**: inserts by other connections do not alter your connection's value.

By contrast:

~~~sql
-- Do not use to identify the current request's row:
-- SELECT MAX(id) FROM khach_mysql_demo;
~~~

`MAX(id)` reads the largest ID visible in the table per isolation level. In concurrent systems, there is **no guarantee** it belongs to your request.

### 14.5. Multi-Row Inserts Do Not Return All IDs via LAST_INSERT_ID

~~~sql
INSERT INTO khach_mysql_demo (ma_yeu_cau, ten)
VALUES
    ('REQ-MY-B1', 'Chi'),
    ('REQ-MY-B2', 'Dung'),
    ('REQ-MY-B3', 'Em');

SELECT LAST_INSERT_ID() AS id_dau_tien;
~~~

For a multi-row insert, `LAST_INSERT_ID()` gives only **the first auto-generated value**, **not a list of all three IDs**.

Never assume the three IDs are guaranteed to be `id_dau_tien`, `id_dau_tien+1`, `id_dau_tien+2` across all configurations. Allocation rules, conflicts, triggers, insert modes, and concurrency can break that assumption.

To correlate each input, query back by the **persisted unique request key** or use the driver's **generated keys** API if supported—verifying that your driver genuinely returns the **complete list** and clear correlation.

### 14.6. Failed INSERTs and LAST_INSERT_ID

If `INSERT` fails, never treat `LAST_INSERT_ID()` as a valid ID for the failed insert: it may reflect stale prior state rather than a successful write.

After a manual `ROLLBACK`, `LAST_INSERT_ID()` on the connection **does not automatically revert** to its pre-transaction value either. An ID generated before rollback does not prove the row still exists.

**MySQL takeaway:** check DML success, stay on the same connection, capture the key promptly, and verify transaction commit.

## 15. MariaDB: INSERT ... RETURNING

**MariaDB is not merely another name for MySQL** across all DML syntax. MariaDB has supported `INSERT ... RETURNING` since **MariaDB 10.5.0**.

MariaDB example:

~~~sql
CREATE TABLE khach_mariadb_demo (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    ma_yeu_cau VARCHAR(40) NOT NULL UNIQUE,
    ten VARCHAR(100) NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'MOI'
);

INSERT INTO khach_mariadb_demo (ma_yeu_cau, ten)
VALUES ('REQ-MARIA-001', 'An')
RETURNING id, ma_yeu_cau, trang_thai;
~~~

On supporting versions, this returns the inserted row's columns, including the `AUTO_INCREMENT` ID and defaults.

### 15.1. Multi-Row INSERT

~~~sql
INSERT INTO khach_mariadb_demo (ma_yeu_cau, ten)
VALUES
    ('REQ-MARIA-B1', 'Binh'),
    ('REQ-MARIA-B2', 'Chi')
RETURNING id, ma_yeu_cau, ten;
~~~

Correlate outputs using a **business key**, not solely returned row order.

**Important:** `RETURNING` support for `UPDATE`, `DELETE`, and other extensions **varies across MariaDB releases**. When porting applications, check exact server versions and statements rather than assuming all DML shares identical `RETURNING` support.

## 16. SQLite: RETURNING Since Version 3.35

SQLite added `RETURNING` in version **3.35.0 (March 2021)**. Post-`INSERT` retrieval syntax looks similar to PostgreSQL:

~~~sql
CREATE TABLE khach_sqlite_demo (
    id INTEGER PRIMARY KEY,
    ma_yeu_cau TEXT NOT NULL UNIQUE,
    ten TEXT NOT NULL,
    trang_thai TEXT NOT NULL DEFAULT 'MOI',
    tao_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO khach_sqlite_demo (ma_yeu_cau, ten)
VALUES ('REQ-SQLITE-001', 'An')
RETURNING id, ma_yeu_cau, trang_thai, tao_luc;
~~~

SQLite returns one or more rows affected by the write.

### 16.1. Important Differences from PostgreSQL

- SQLite does not allow a DML `RETURNING` statement to act as a **subquery/CTE table source** feeding another `SELECT` or `INSERT` the way PostgreSQL does.
- Output row order of `RETURNING` is **not guaranteed**.
- `RETURNING` values exclude **subsequent changes made by `AFTER` triggers** on the row.
- Restrictions apply to `RETURNING` inside triggers, virtual tables, and certain expressions; check your SQLite version's docs.

Consequently, PostgreSQL code like:

~~~sql
-- Do not copy verbatim to SQLite:
-- WITH tao_khach AS (
--     INSERT INTO khach (...) VALUES (...)
--     RETURNING id
-- )
-- INSERT INTO don (...) SELECT id FROM tao_khach;
~~~

cannot be ported directly. In SQLite, execute sequential statements on the **same connection and transaction** from application code.

### 16.2. last_insert_rowid Is Not Equivalent to RETURNING

SQLite also provides an API/SQL function for the most recent rowid inserted on a connection, yet it **does not return multiple columns of the inserted row** like `RETURNING`. On SQLite 3.35+, `RETURNING` is usually more direct when defaults are needed; account for table structure, triggers, and how your driver reads result sets.

## 17. Dialect Comparison Table

| DBMS | Post-INSERT Result Mechanism | What Is Typically Returned | Key Caveats |
| --- | --- | --- | --- |
| **PostgreSQL** | `INSERT ... RETURNING id, ...` | Result set of inserted rows | Pairs with `ON CONFLICT`; supports DML CTEs with specific rules |
| **SQL Server** | `INSERT ... OUTPUT INSERTED.Id, ... VALUES ...` | Result set or `OUTPUT INTO` | `OUTPUT` precedes `VALUES`; watch triggers and output ordering |
| **Oracle** | `INSERT ... RETURNING id INTO :out_id` | PL/SQL variable / OUT bind | `INTO` differs from tabular result sets; bulk has separate rules |
| **MySQL 8.4** | `INSERT` then `LAST_INSERT_ID()` or driver API | `AUTO_INCREMENT` ID | Must reuse same connection; multi-row returns only first ID via function |
| **MariaDB 10.5+** | `INSERT ... RETURNING ...` | Result set of inserted rows | Syntax diverges from MySQL |
| **SQLite 3.35+** | `INSERT ... RETURNING ...` | Result set of inserted rows | Cannot use `RETURNING` as a table in PostgreSQL-style DML CTEs |

### 17.1. Brief Side-by-Side Syntax

**PostgreSQL:**

~~~sql
INSERT INTO bang (ten)
VALUES ('An')
RETURNING id, trang_thai;
~~~

**SQL Server:**

~~~sql
INSERT INTO bang (ten)
OUTPUT INSERTED.id, INSERTED.trang_thai
VALUES (N'An');
~~~

**Oracle with OUT bind:**

~~~sql
INSERT INTO bang (ten)
VALUES (:ten)
RETURNING id, trang_thai INTO :id_moi, :trang_thai_moi;
~~~

**MySQL:**

~~~sql
INSERT INTO bang (ten) VALUES ('An');
SELECT LAST_INSERT_ID() AS id_moi;
~~~

**MariaDB / SQLite on supporting versions:**

~~~sql
INSERT INTO bang (ten)
VALUES ('An')
RETURNING id, trang_thai;
~~~

These snippets illustrate **clause placement and semantics** only, assuming matching columns exist per DBMS. Do not copy table names, string prefixes, identity syntax, or bind placeholders verbatim across engines.

## 18. Batch INSERTs: Need Per-Input Results, Not Just Inserted Rows

Multi-row inserts are where **correlation mistakes** happen most often.

Suppose an API receives:

| request_key | ten |
| --- | --- |
| `r-001` | An |
| `r-002` | Binh |
| `r-003` | Chi |

The application expects:

| request_key | generated_id | status |
| --- | --- | --- |
| `r-001` | Matching ID | Succeeded / skipped / failed |
| `r-002` | Matching ID | Succeeded / skipped / failed |
| `r-003` | Matching ID | Succeeded / skipped / failed |

A bare `RETURNING id` only lists **which IDs were returned**, not which input each ID belongs to. Whenever inputs can be filtered or collide on conflicts, persist a **correlation key**.

### 18.1. Store request_key Alongside Target Data

In PostgreSQL:

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES
    ('r-001', 'An'),
    ('r-002', 'Binh'),
    ('r-003', 'Chi')
ON CONFLICT (ma_yeu_cau) DO NOTHING
RETURNING ma_yeu_cau, id;
~~~

If `r-002` already exists, this returns only `r-001` and `r-003` (assuming those two inserted). The application uses `ma_yeu_cau` to see **which inputs created new rows**, then handles skipped inputs per policy.

### 18.2. Auto-Generated Order Is Not a Correlation Key

Never use the formula:

~~~text
generated_id[i] = first_generated_id + i
~~~

as a general rule. Even if IDs in a simple test look sequential, sequence allocation, conflicts, and concurrency break that assumption in real batch inserts.

### 18.3. Return Other Actual Persisted Columns

To capture timestamps and statuses too, list them in `RETURNING`/`OUTPUT`, or re-query by unique key where the DBMS lacks equivalent syntax:

~~~sql
-- PostgreSQL
RETURNING ma_yeu_cau, id, trang_thai, tao_luc;
~~~

In MySQL, you can run a `SELECT` over the list of **unique `ma_yeu_cau` values** after `INSERT`, provided you verify the write succeeded, respect transaction boundaries, and account for pre-existing records. That trades an extra round-trip and visibility checks compared to direct `RETURNING`.

## 19. Concurrency, Transactions, and Atomicity

A DML return clause cuts extra queries, yet **does not solve concurrency and transaction management by itself**.

### 19.1. Returned Data Does Not Mean COMMITted

In PostgreSQL:

~~~sql
BEGIN;

INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-ROLLBACK-001', 'Test Customer')
RETURNING id, ma_yeu_cau;

ROLLBACK;
~~~

`INSERT` returns an ID while running inside the transaction, yet **`ROLLBACK` discards the row**. Sequence numbers may remain consumed; seeing a returned ID does not prove the row survives rollback.

Never fire a “payment complete” notification or irreversible external event **just because an ID came back before `COMMIT`**. For cross-system integration, consider a **transactional outbox** or consistency-controlled event publishing.

### 19.2. Keep the Same Connection for Session-Scoped ID Functions

With MySQL `LAST_INSERT_ID()` and connection-scoped “last inserted ID” APIs, preserve the **exact session/connection**. PostgreSQL `RETURNING` and SQL Server `OUTPUT` return data directly within the statement result, reducing reliance on a separate ID lookup—yet applications must still manage transactions across subsequent steps.

### 19.3. Avoid Guessing Rows with ORDER BY id DESC LIMIT 1

~~~sql
-- Wrong if used to find the row you just inserted:
-- SELECT id FROM khach_hang_ret ORDER BY id DESC LIMIT 1;
~~~

In multi-session systems, another connection may insert a record right before your query runs; even without concurrency, the highest ID is not guaranteed to be “the current request's row.”

Use instead:

- **`RETURNING`** result set on the `INSERT` itself;
- **`OUTPUT INSERTED`** in SQL Server;
- **`RETURNING INTO`** / OUT bind in Oracle;
- **`LAST_INSERT_ID()` on the same connection** for appropriate MySQL inserts;
- An **explicit unique key** to re-read when needed.

### 19.4. Handling a Failed INSERT

If `INSERT` violates `UNIQUE`, `NOT NULL`, `CHECK`, foreign keys, or aborts with an error, the application must never treat stale IDs or row counts as a successful result.

In PostgreSQL, any SQL error inside a transaction puts the transaction into an aborted state requiring rollback or rollback to a savepoint before continuing. In other DBMSs, behavior varies by error type, transaction mode, and driver.

Sound execution flow:

~~~text
Start transaction if the workflow spans multiple statements
Execute INSERT with key-retrieval mechanism
Check for errors and validate returned row count / output
Execute dependent statements inside the same transaction
COMMIT successfully
Only then confirm success externally
~~~

## 20. Triggers, Computed Columns, and the “Final Value”

A subtle question is **when returned values are captured relative to triggers**.

| Case | Note |
| --- | --- |
| PostgreSQL `RETURNING` | Typically reflects the row after **`BEFORE` row triggers**; does not automatically capture later edits performed separately by `AFTER` triggers |
| SQL Server `OUTPUT INSERTED` | Documented as reflecting values after DML but **before triggers**; bare `OUTPUT` has restrictions when triggers are enabled on target |
| SQLite `RETURNING` | Does **not** reflect subsequent changes applied by `AFTER` triggers |
| Oracle `RETURNING INTO` | Check trigger type, firing timing, and DML semantics; do not equate blindly with SQL Server |
| MySQL `LAST_INSERT_ID()` | Key-retrieval mechanism only; gives no snapshot of post-trigger columns |

Business scenario: a table defaults `trang_thai='MOI'`, while a trigger normalizes or adjusts certain columns. Before building an API claiming to return the “final state,” distinguish:

1. Values written by `INSERT` itself;
2. Values adjusted by **`BEFORE` triggers** prior to storage;
3. Extra edits applied by **`AFTER` triggers** or downstream jobs;
4. Final `COMMIT`ted state, which may depend on later statements.

If the API contract requires the **settled state after all side effects**, a single `RETURNING` clause is not always enough. You may need to re-query by key at the right point under appropriate transaction/concurrency controls.

### 20.1. DEFAULT and Generated/Computed Columns

When a column is computed by the database, `RETURNING` or `OUTPUT` is a convenient way to inspect the computed result at write time:

~~~sql
-- PostgreSQL: standalone example with a stored generated column.
CREATE TEMP TABLE chi_tiet_tinh_tien_ret (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12,2) NOT NULL CHECK (don_gia >= 0),
    thanh_tien NUMERIC(14,2)
        GENERATED ALWAYS AS (so_luong * don_gia) STORED
);

INSERT INTO chi_tiet_tinh_tien_ret (so_luong, don_gia)
VALUES (3, 125000)
RETURNING id, so_luong, don_gia, thanh_tien;
~~~

`thanh_tien` returns **375000.00** per its expression. The application avoids duplicating the formula just to know the line total alongside the ID. In real schemas, account carefully for rounding, numeric precision, taxes, discounts, and currency rules.

## 21. JDBC and Drivers: How Application APIs Receive Values

Not only does SQL vary—**how drivers surface results** varies too. Verify support for your exact database and driver versions.

### 21.1. JDBC with PostgreSQL RETURNING

Java example using `PreparedStatement` to retrieve ID and status, where `?` are **bind parameters**:

~~~java
String sql = """
    INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
    VALUES (?, ?)
    RETURNING id, trang_thai
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "REQ-JDBC-PG-001");
    ps.setString(2, "Java Customer");

    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            throw new SQLException("No RETURNING row returned");
        }

        long id = rs.getLong("id");
        String trangThai = rs.getString("trang_thai");
        // Use id and trangThai inside the current transaction.
    }
}
~~~

`executeQuery()` fits when the SQL actually returns a **`ResultSet`**. Do not assume every driver lets you call `executeUpdate()` and still read `RETURNING` rows; match the method to your driver and statement.

### 21.2. JDBC with Generated Keys

Another approach asks the driver for **generated keys**:

~~~java
String sql = """
    INSERT INTO khach_mysql_demo (ma_yeu_cau, ten)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "REQ-JDBC-MY-001");
    ps.setString(2, "Java Customer");

    int affectedRows = ps.executeUpdate();
    if (affectedRows != 1) {
        throw new SQLException("Did not insert exactly one row");
    }

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("Driver did not return generated key");
        }
        long id = keys.getLong(1);
        // Use the ID returned by the driver.
    }
}
~~~

This snippet illustrates **JDBC against the MySQL table** from Section 14.1, assuming a supporting driver version. Do not treat `getGeneratedKeys()` as a universal way to fetch **all defaulted columns** after `INSERT`. Batch behavior, multi-column keys, and column names vary by driver.

### 21.3. Batch Inserts in JDBC

When using `addBatch()`/`executeBatch()`, many drivers support `getGeneratedKeys()`, yet **never infer from the generic API that you will always get one ID per input in exact input order**.

Check:

- Does your driver return generated keys for batches?
- Can triggers or upserts cause affected row counts to differ from inputs?
- Are batch failures atomic or partial?
- Is there a correlation key tying each ID back to its input?
- Does the transaction roll back when part of a batch fails?

If your contract requires “each input gets its exact individual outcome,” consider correlation keys, staging tables, or controlled chunking with per-row status reporting.

### 21.4. Always Bind Parameters, Never Concatenate User Input into SQL

Never build `INSERT` strings by concatenating unvalidated customer names, emails, or request keys. `RETURNING`/`OUTPUT` **do not eliminate SQL injection**; always use prepared statements, bind variables, or safe DBMS APIs.

## 22. Performance Tuning and Cost of Returning Data

### 22.1. Benefits and Limits of a Single Round-Trip

A statement like:

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-SPEED-001', 'Fast Customer')
RETURNING id, trang_thai;
~~~

returns the two needed columns in the **same insert call**, avoiding a second query just to fetch ID/status.

Still, there is no rule saying “`RETURNING` is always faster than every alternative”:

- Returning huge row counts or large BLOB/JSON columns increases network transfer.
- `RETURNING *` can cost more resources than returning just ID and two needed fields.
- Triggers, indexes, constraint checks, and conflict resolution still carry overhead.
- ORMs may issue additional statements for entity synchronization, lazy loading, or cascades.
- Database and driver behavior varies by dialect and version.

### 22.2. Do Not Blindly Replace SELECT with RETURNING

If the task is to **read all orders of a customer**, `RETURNING` is the wrong tool because it only covers rows touched by that DML statement. Use `SELECT` for reads; use `RETURNING`/`OUTPUT` to inspect results of a write.

If you need a before/after report on unmodified data, write a read query rather than running dummy updates and rolling them back just for output.

### 22.3. EXPLAIN and Measurement

In PostgreSQL, you can inspect the execution plan of `INSERT ... RETURNING`. Remember that `EXPLAIN ANALYZE` **actually executes the statement**; for writes, run it inside a controlled transaction with `ROLLBACK`, keeping in mind sequences and external side effects outside transaction rollback.

Pattern:

~~~sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('REQ-EXPLAIN-001', 'Measured Customer')
RETURNING id, trang_thai;

ROLLBACK;
~~~

Do not treat `ROLLBACK` as “zero side effects”: sequences, external systems, and certain operations do not revert like row data. Avoid running write experiments in production.

## 23. Permissions and Sensitive Data

Having `INSERT` privilege **does not automatically mean** the caller may read every column of the table via `RETURNING *`.

For example, PostgreSQL can require **`SELECT` privilege on columns referenced in `RETURNING`** in addition to write privileges. Design table/column grants appropriately for the application role.

Minimal-column pattern:

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten, email)
VALUES ('REQ-PUBLIC-001', 'Public Customer', 'public@example.test')
RETURNING id, ma_yeu_cau, trang_thai;
~~~

Do not return `email` merely because the table has an email column if the API only needs ID and status.

In multi-tenant systems, identification and authorization may require composite keys like `(to_chuc_id, ma_yeu_cau)`; an auto-generated ID **is never proof that a caller is authorized to access** that row. Security must be enforced through dedicated access control, authentication, tenant scoping, and data policies.

## 24. Common Mistakes When Retrieving Data After INSERT

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Using PostgreSQL `RETURNING` on MySQL | Syntax error in standard MySQL | Use `LAST_INSERT_ID()` / generated keys or MySQL equivalent |
| Placing `OUTPUT` after `VALUES` in SQL Server | Invalid T-SQL syntax placement | Write `INSERT ... OUTPUT INSERTED... VALUES ...` |
| Writing `RETURNING id` without `INTO` in Oracle | Does not match Oracle PL/SQL/bind semantics | Use `RETURNING id INTO :id_moi` with OUT bind |
| Assuming MariaDB and MySQL share `INSERT RETURNING` | Fails when switching engines | Verify exact DBMS and version |
| Reading only affected row count and guessing ID | No ID returned | Use `RETURNING`/`OUTPUT`/generated keys |
| Running `SELECT MAX(id)` after `INSERT` | May pick up another session's row ID | Retrieve ID from statement/connection mechanism |
| Running `LAST_INSERT_ID()` on a different connection | Returns unrelated value | Reuse the exact connection and transaction |
| Assuming `LAST_INSERT_ID()` returns all batch IDs | Returns only the first per MySQL semantics | Use correlation keys or full driver support |
| Matching batch results by output array index | Assigns wrong IDs to inputs | Return unique correlation key alongside ID |
| Using `DO NOTHING RETURNING` expecting always one row | Skipped conflicts return 0 rows | Handle zero-row branch explicitly |
| Using `DO UPDATE` solely to get the old ID | Triggers updates, audits, and locks | Design idempotency and re-query by unique key |
| Exposing `RETURNING *` over APIs | Leaks internal fields / bloats payload | Select only needed columns and check privileges |
| Treating a returned ID as committed success | Rollback deletes row even if ID was allocated | Verify transaction commit |
| Skipping error checks after SQL Server `OUTPUT` | May consume output from rolled-back DML | Trust output only after statement and transaction succeed |
| Assuming `RETURNING` reflects all `AFTER` triggers | Misses post-write trigger changes | Know trigger timing and re-query when required |
| Passing `NULL` instead of omitting a `DEFAULT` column | Stores `NULL` or fails `NOT NULL` | Distinguish omitted, `DEFAULT`, and `NULL` |
| Treating DML `RETURNING` as a CTE across all DBMSs | SQLite/Oracle/MySQL lack PostgreSQL DML CTEs | Choose transaction and API flow per engine |
| Confusing `RETURNING id` with `RETURNING *` | Missing default columns needed by API | Specify exact output column list |

## 25. Practice Exercises with Solutions

The PostgreSQL exercises use the temporary tables `khach_hang_ret` and `don_hang_ret` created in Section 2 unless another dialect is specified. Use **fresh request keys** when re-running to avoid unique-key errors. Actual IDs and timestamps are decided by the database.

### Exercise 1. Insert a Customer and Retrieve ID

**Task:** Insert customer “Phuong” with code `BT-KH-01`, returning the new ID and default status.

**Solution:**

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('BT-KH-01', 'Phuong')
RETURNING id, ma_yeu_cau, trang_thai;
~~~

On success, returns **one row** with `trang_thai = 'MOI'`; `id` depends on sequence state.

### Exercise 2. Capture Database-Assigned Creation Time

**Task:** Do not send timestamp from application; return the timestamp assigned by the database.

**Solution:**

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('BT-KH-02', 'Quang')
RETURNING id, tao_luc;
~~~

`tao_luc` comes from `DEFAULT CURRENT_TIMESTAMP`. Do not substitute an application-side clock reading when the requirement specifies the database-persisted timestamp.

### Exercise 3. Does RETURNING Modify the Table?

**Question:** Does `RETURNING upper(ten) AS ten_hoa` change the `ten` column stored in the table to uppercase?

**Solution:** **No.** That is an **output expression only**. To store uppercase in `ten`, transform the value before insertion, run an `UPDATE`, or use a proper normalization rule.

### Exercise 4. DEFAULT vs. NULL

**Question:** Why is this statement rejected?

~~~sql
-- INSERT INTO khach_hang_ret
--     (ma_yeu_cau, ten, trang_thai)
-- VALUES ('BT-KH-04', 'Son', NULL);
~~~

**Solution:** `trang_thai` has `NOT NULL`; passing explicit `NULL` does not trigger `DEFAULT 'MOI'`. **Omit the column** or write `DEFAULT` to use the default value.

### Exercise 5. Insert Three Customers and Correlate Properly

**Task:** Insert three customers, returning IDs and request keys for application correlation.

**Solution:**

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES
    ('BT-B1', 'An'),
    ('BT-B2', 'Binh'),
    ('BT-B3', 'Chi')
RETURNING ma_yeu_cau, id, trang_thai;
~~~

Correlate using `ma_yeu_cau`. Never rely on the order of the three output rows or assume contiguous IDs.

### Exercise 6. ON CONFLICT DO NOTHING

**Task:** Retry inserting `BT-B1`, leaving the existing row untouched if present; return the ID **only if actually inserted**.

**Solution:**

~~~sql
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
VALUES ('BT-B1', 'An')
ON CONFLICT (ma_yeu_cau) DO NOTHING
RETURNING id, ma_yeu_cau;
~~~

If `BT-B1` already exists, **no row is returned by `RETURNING`**. That does not mean the old row is missing.

### Exercise 7. INSERT ... SELECT ... RETURNING

**Task:** Use a source CTE to insert two customers and retrieve their actual IDs.

**Solution:**

~~~sql
WITH nguon (ma_yeu_cau, ten) AS (
    VALUES
        ('BT-SRC-01', 'Trang'),
        ('BT-SRC-02', 'Van')
)
INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
SELECT ma_yeu_cau, ten
FROM nguon
RETURNING id, ma_yeu_cau;
~~~

Returns two rows if both succeed. `ma_yeu_cau` from the target table correlates each row.

### Exercise 8. Insert Parent Then Child

**Task:** In PostgreSQL, add a customer and create an order referencing the new ID in a single SQL statement using a data-modifying CTE.

**Solution:**

~~~sql
WITH khach_moi AS (
    INSERT INTO khach_hang_ret (ma_yeu_cau, ten)
    VALUES ('BT-CHA-01', 'Parent Customer')
    RETURNING id
)
INSERT INTO don_hang_ret
    (khach_hang_id, ma_don, gia_tri)
SELECT
    id, 'BT-DON-01', 150000
FROM khach_moi
RETURNING id AS don_hang_id, khach_hang_id, ma_don;
~~~

Only the customer ID generated by the first `INSERT` flows into the order's `khach_hang_id`. No `MAX(id)` or guessing needed.

### Exercise 9. SQL Server OUTPUT

**Task:** Write a SQL Server `INSERT` to return the ID and creation timestamp after writing.

**T-SQL Solution:**

~~~sql
INSERT INTO dbo.KhachHangOutputDemo (MaYeuCau, Ten)
OUTPUT INSERTED.Id, INSERTED.TaoLuc
VALUES (N'BT-SQL-01', N'Huong');
~~~

`OUTPUT` precedes `VALUES`. This is SQL Server syntax and does not run on PostgreSQL.

### Exercise 10. SQL Server OUTPUT INTO with Triggers

**Task:** Save the newly inserted row's ID into a table variable and read it back.

**Solution:**

~~~sql
DECLARE @IdMoi TABLE (Id BIGINT);

INSERT INTO dbo.KhachHangOutputDemo (MaYeuCau, Ten)
OUTPUT INSERTED.Id INTO @IdMoi (Id)
VALUES (N'BT-SQL-02', N'Khanh');

SELECT Id FROM @IdMoi;
~~~

This is the `OUTPUT INTO` pattern; if the target table has triggers, check SQL Server restrictions and remember `OUTPUT` excludes changes made later by triggers.

### Exercise 11. Oracle RETURNING INTO

**Task:** Write Oracle PL/SQL to insert a customer and capture the ID into a variable.

**Solution:**

~~~sql
DECLARE
    v_id khach_hang_oracle_demo.id%TYPE;
BEGIN
    INSERT INTO khach_hang_oracle_demo (ma_yeu_cau, ten)
    VALUES ('BT-ORA-01', 'Linh')
    RETURNING id INTO v_id;

    DBMS_OUTPUT.PUT_LINE('ID=' || v_id);
END;
/
~~~

In applications, bind an OUT parameter `:id_moi` via the Oracle driver instead of a local PL/SQL variable.

### Exercise 12. MySQL Retrieving AUTO_INCREMENT

**Task:** Insert one customer and retrieve the auto-generated ID in MySQL.

**Solution:**

~~~sql
INSERT INTO khach_mysql_demo (ma_yeu_cau, ten)
VALUES ('BT-MY-01', 'Mai');

SELECT LAST_INSERT_ID() AS id_moi;
~~~

Both statements must execute on the **same connection**. Never substitute `MAX(id)` for `LAST_INSERT_ID()`.

### Exercise 13. Can MySQL Batch Retrieve Every ID via LAST_INSERT_ID?

**Question:** After `INSERT ... VALUES (...), (...), (...)`, does `SELECT LAST_INSERT_ID()` return three rows of IDs?

**Solution:** **No.** It returns **one scalar value**, typically the **first** auto-generated ID of the multi-row insert per MySQL rules. Use driver generated-keys support or re-query by unique request key if you need per-input IDs.

### Exercise 14. SQLite RETURNING with Multiple Rows

**Task:** Insert two SQLite customers and retrieve `id` and `ma_yeu_cau`.

**Solution:**

~~~sql
INSERT INTO khach_sqlite_demo (ma_yeu_cau, ten)
VALUES
    ('BT-SQLITE-01', 'Nam'),
    ('BT-SQLITE-02', 'Oanh')
RETURNING id, ma_yeu_cau;
~~~

Requires SQLite 3.35+. Do not correlate by output row order; use `ma_yeu_cau`.

### Exercise 15. MariaDB vs. MySQL

**Question:** Why does `INSERT ... RETURNING` run on MariaDB 10.5+ yet cannot be treated as equivalent syntax on MySQL 8.4?

**Solution:** MariaDB and MySQL have **divergent feature roadmaps**. MariaDB supports `INSERT ... RETURNING`, while MySQL 8.4 typically uses `LAST_INSERT_ID()` or driver APIs for IDs. Always check the **exact DBMS and version**, not just the label “SQL.”

### Exercise 16. Transaction Rollback

**Task:** Explain why receiving `RETURNING id` immediately before `ROLLBACK` does not mean the row was persisted.

**Solution:** `RETURNING` reports data produced by the DML statement **during execution**, whereas `ROLLBACK` cancels the row. Sequence gaps left behind are normal. Only confirm business success after the **transaction commits** and all checks pass.

### Exercise 17. Trigger Modifications After INSERT

**Question:** Does SQL Server's `OUTPUT INSERTED.TrangThai` automatically reflect edits made afterward by an `AFTER` trigger?

**Solution:** **No.** Per SQL Server semantics, `OUTPUT` reflects row values after DML but before triggers. If an API requires the final post-trigger state, design the read step and transaction timing accordingly.

### Exercise 18. Designing a Create-Customer Endpoint

**Task:** A customer-creation endpoint must return `id`, `ma_yeu_cau`, `trang_thai`, and `tao_luc`. Propose the mechanism per DBMS and two safety rules.

**Suggested Solution:**

| Engine | Mechanism |
| --- | --- |
| PostgreSQL | `INSERT ... RETURNING id, ma_yeu_cau, trang_thai, tao_luc` |
| SQL Server | `INSERT ... OUTPUT INSERTED.Id, INSERTED.MaYeuCau, INSERTED.TrangThai, INSERTED.TaoLuc VALUES ...` |
| Oracle | `RETURNING ... INTO` with OUT bind / PL/SQL |
| MariaDB 10.5+ | `INSERT ... RETURNING ...` |
| SQLite 3.35+ | `INSERT ... RETURNING ...` |
| MySQL | `INSERT` + generated ID on same connection, then `SELECT` needed columns by ID or unique key |

Two safety rules to uphold: **(1)** bind inputs safely and include a unique correlation key, and **(2)** confirm creation only after both the statement and transaction succeed. If triggers or post-write hooks exist, verify whether returned values represent the final state promised by the API contract.

## 26. Checklist for Designing “Create and Return Record” Features

Before implementing in application code, answer:

1. **What is the actual DBMS and version?** PostgreSQL, SQL Server, Oracle, MySQL, MariaDB, and SQLite do not share identical syntax.
2. **What needs to be returned?** Only ID, or also timestamps, status, computed columns, and request key?
3. **Who generates the key?** Database identity/auto-increment, sequence, database UUID, client UUID, or business key?
4. **Single row or multiple rows?** If multiple, which key correlates input to output, and how are conflicts handled?
5. **Are there `DEFAULT`, `NOT NULL`, `CHECK`, or triggers?** Do returned values reflect the right stage of the workflow?
6. **Is it a multi-step transaction?** If child tables follow, ensure the entire transaction is handled atomically.
7. **How does the driver read results?** `ResultSet`, generated keys, OUT binds, or table variables?
8. **Are permissions scoped to the returned columns?** Avoid overusing `RETURNING *` or `OUTPUT INSERTED.*`.
9. **What if zero rows are returned?** Handle `DO NOTHING` conflicts, unmet update conditions, and errors explicitly.
10. **If re-querying is required, which key is used?** Never `MAX(id)`; use the captured ID or unique business key within the right transaction/connection.

## 27. Official References

Syntax details and restrictions depend on server version. In production, always verify against your active DBMS documentation:

- **PostgreSQL:** [INSERT and RETURNING](https://www.postgresql.org/docs/current/sql-insert.html), [Returning Data from Modified Rows](https://www.postgresql.org/docs/current/dml-returning.html).
- **SQL Server:** [OUTPUT clause (Transact-SQL)](https://learn.microsoft.com/en-us/sql/t-sql/queries/output-clause-transact-sql).
- **Oracle Database:** [RETURNING INTO Clause (PL/SQL)](https://docs.oracle.com/en/database/oracle/oracle-database/26/lnpls/RETURNING-INTO-clause.html) and [Bulk SQL and Bulk Binding](https://docs.oracle.com/en/database/oracle/oracle-database/26/lnpls/bulk-sql-and-bulk-binding.html).
- **MySQL:** [INSERT Statement — MySQL 8.4](https://dev.mysql.com/doc/refman/8.4/en/insert.html), [LAST_INSERT_ID — MySQL 8.4](https://dev.mysql.com/doc/refman/8.4/en/information-functions.html).
- **MariaDB:** [INSERT ... RETURNING](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/insertreturning).
- **SQLite:** [RETURNING clause](https://www.sqlite.org/lang_returning.html).

## 28. Conclusion

`RETURNING`, `OUTPUT`, and equivalent mechanisms solve the same core need: **knowing exactly what values the database created right after an insert**. They are indispensable for auto-generated keys, `DEFAULT` values, creation timestamps, foreign keys for child tables, and resource-creation APIs.

Key takeaways:

- **PostgreSQL:** `INSERT ... RETURNING id, ...` returns newly inserted rows and supports rich expressions/columns.
- **SQL Server:** `INSERT ... OUTPUT INSERTED.Id, ... VALUES ...`; use `OUTPUT ... INTO` when staging intermediate results and watch trigger constraints.
- **Oracle:** `RETURNING ... INTO` binds values into PL/SQL variables or OUT binds; multi-row operations use dedicated bulk mechanisms.
- **MySQL:** `LAST_INSERT_ID()` is a connection-scoped mechanism for `AUTO_INCREMENT` keys; it is not equivalent to a full `RETURNING` result set, especially for multi-row inserts.
- **MariaDB and SQLite:** support `INSERT ... RETURNING` in applicable versions, though without PostgreSQL's full data-modifying CTE composition.
- **Batching:** include a correlation key like `ma_yeu_cau` to match each input to its output; never depend on output order or sequential ID increments.
- **Transactions:** a returned ID does not prove the row `COMMIT`ted; always handle errors, rollbacks, and concurrency.
- **Triggers and privileges:** output is not necessarily the final post-trigger state; select only necessary columns and guard sensitive data.

**Golden rule:** never ask the database “what is the largest ID right now?” to guess your newly inserted ID. Use the **result-return mechanism tied directly to your `INSERT`**, or a generated-key / unique-key lookup tailored to your **exact DBMS, version, connection, and transaction**.
