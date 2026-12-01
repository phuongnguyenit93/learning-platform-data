# ALTER TABLE to Add, Modify, and Drop Columns in SQL

> **Topic:** Database SQL → Tables and Schemas  
> **Focus:** Using **ALTER TABLE** to evolve the structure of an existing table: **adding columns**, **renaming columns**, **changing column definitions**, and **dropping columns**. Also understanding the impacts on data, constraints, queries, applications, and real-world deployments.

## 1. Learning objectives

After this lesson, you can:

- Explain why **ALTER TABLE** belongs to DDL and distinguish structural changes from data changes via UPDATE.
- Add one or more columns and determine the effects of **NULL**, **DEFAULT**, and **NOT NULL** on existing and new data.
- Rename columns using **RENAME COLUMN** or the syntax appropriate to your DBMS.
- Distinguish **renaming a column** from **changing its data type, length, nullability, or default value**.
- Drop columns and recognize the risks of data loss and dependencies across keys, indexes, views, triggers, procedures, and application code.
- Read and write common ALTER TABLE variants in **PostgreSQL**, **MySQL**, **SQL Server**, **Oracle Database**, and **SQLite**.
- Design a migration workflow with data validation, recovery planning, and coordination across application versions.

## 2. What is ALTER TABLE?

A SQL table has two related aspects:

1. **Structure (schema):** the column list, data types, keys, constraints, default values, indexes, and dependent components.
2. **Data:** the rows currently stored in the table.

For example, a product table might consist of:

| Column | Planned type | Meaning |
|---|---|---|
| **ma_san_pham** | Integer | Product identifier key |
| **ten_san_pham** | String | Product name |
| **gia_ban** | Decimal | Current selling price |
| **ghi_chu_cu** | String | Notes from a legacy design |

An illustrative table definition:

~~~sql
CREATE TABLE san_pham (
    ma_san_pham INTEGER PRIMARY KEY,
    ten_san_pham VARCHAR(150) NOT NULL,
    gia_ban DECIMAL(12, 2) NOT NULL,
    ghi_chu_cu VARCHAR(500)
);
~~~

The syntax above is fairly familiar, though portability of data types, constraints, and alteration mechanisms still depends on the DBMS.

Suppose the table contains data:

| ma_san_pham | ten_san_pham | gia_ban | ghi_chu_cu |
|---:|---|---:|---|
| 101 | Mechanical keyboard | 850000.00 | Old batch |
| 102 | Wireless mouse | 320000.00 | NULL |
| 103 | Monitor | 4200000.00 | Inspect packaging |

As the system evolves, you want to:

- Add **ma_sku** for warehouse integration.
- Rename **gia_ban** to **don_gia** to standardize terminology.
- Expand the precision of the price column from **DECIMAL(12,2)** to **DECIMAL(14,2)**.
- Drop **ghi_chu_cu** because it is no longer used.

**ALTER TABLE** is the DDL command used to modify the definition of an existing table without rewriting the entire CREATE TABLE statement from scratch:

~~~sql
ALTER TABLE ten_bang
    thao_tac_thay_doi;
~~~

The exact structure of **thao_tac_thay_doi** varies by DBMS.

### 2.1. Comparing ALTER TABLE and UPDATE

| Statement | What does it change? | Example |
|---|---|---|
| **ALTER TABLE** | Table structure, column/constraint definitions | Add column **ma_sku** |
| **UPDATE** | Values within existing rows | Set **ma_sku = 'SP-101'** for one row |
| **INSERT** | Adds data rows | Insert a new product |
| **DELETE** | Removes data rows | Delete a product by ID |
| **DROP TABLE** | Removes the entire table, including structure and data | Drop table **san_pham** |

Example of two operations with different purposes:

~~~sql
-- Add a column to the structure.
ALTER TABLE san_pham
ADD COLUMN ma_sku VARCHAR(40);

-- Assign a value to an existing row.
UPDATE san_pham
SET ma_sku = 'SP-101'
WHERE ma_san_pham = 101;
~~~

In systems supporting **ADD COLUMN** syntax such as PostgreSQL, MySQL, and SQLite, the first statement alters the table definition; the second alters the data. **SQL Server and Oracle have their own ADD syntax variants**, covered in a later section.

### 2.2. Why does ALTER TABLE require caution?

An existing table may be read and written concurrently by applications. A structural change can cause:

- Old INSERT or SELECT statements to become incompatible.
- Existing data to fail new **NOT NULL**, **CHECK**, or data type rules.
- Foreign key constraints, indexes, views, or triggers to block the change.
- DDL to wait on locks, or acquire locks that degrade availability.
- The DBMS to scan or rewrite a large table.
- Dropping a column to make original data inaccessible from the table.
- An application deployment rollback to become incompatible with the changed schema.

Therefore, proficiency with ALTER TABLE means knowing both **the syntax** and **how to roll out the command when the table holds real data**.

## 3. Adding columns with ADD COLUMN

### 3.1. Basic case: adding a nullable column

Example for PostgreSQL, MySQL, and SQLite:

~~~sql
ALTER TABLE san_pham
ADD COLUMN ma_sku VARCHAR(40);
~~~

Purpose: create the new **ma_sku** column to store warehouse management codes.

After adding it, in query results existing rows will have **ma_sku = NULL** unless given another value by a default mechanism or data conversion:

| ma_san_pham | ten_san_pham | ma_sku |
|---:|---|---|
| 101 | Mechanical keyboard | NULL |
| 102 | Wireless mouse | NULL |
| 103 | Monitor | NULL |

Data can be populated after adding the column:

~~~sql
UPDATE san_pham
SET ma_sku = 'SP-101'
WHERE ma_san_pham = 101;

UPDATE san_pham
SET ma_sku = 'SP-102'
WHERE ma_san_pham = 102;
~~~

**Why should new columns usually allow NULL initially?** Because existing rows lack data for the new attribute, and currently running application versions may not know about that column yet. Adding a nullable column typically enables a gradual transition.

### 3.2. Adding a column with DEFAULT

If you want each new product to default to status **ACTIVE**:

~~~sql
ALTER TABLE san_pham
ADD COLUMN trang_thai VARCHAR(20) DEFAULT 'ACTIVE';
~~~

**DEFAULT** is the default value applied when an application INSERTs a row without specifying a value for that column, in contexts where the DBMS applies defaults.

Example:

~~~sql
INSERT INTO san_pham (
    ma_san_pham, ten_san_pham, gia_ban
)
VALUES (
    104, 'Laptop stand', 250000.00
);
~~~

When **trang_thai** has the corresponding default, the new row receives status **ACTIVE**. How default values are represented on **existing rows** after ADD may be handled by the DBMS via metadata or by physically updating/rewriting rows. Do not infer from a SELECT result that the DBMS actually rewrote every row physically.

**DEFAULT is not NOT NULL.** In many DBMSs, an application can still explicitly insert NULL into a column that has a DEFAULT if the column is nullable:

~~~sql
-- Explicit NULL can be inserted when the column allows NULL.
INSERT INTO san_pham (
    ma_san_pham, ten_san_pham, gia_ban, trang_thai
)
VALUES (
    105, 'Desk mat', 99000.00, NULL
);
~~~

Thus, combine it with NOT NULL if the business forbids missing values.

### 3.3. Adding a NOT NULL column

When a table already contains rows, the following statement typically hits an issue:

~~~sql
-- Can fail when the table already has data,
-- because there is no value yet for moi_bat_buoc.
ALTER TABLE san_pham
ADD COLUMN moi_bat_buoc VARCHAR(30) NOT NULL;
~~~

Why? Every row in the table must have a valid value in the new column, yet existing rows do not have this attribute.

There are two rollout approaches depending on requirements and the DBMS.

**Approach A — With a business-valid default:**

~~~sql
-- PostgreSQL/MySQL syntax example.
ALTER TABLE san_pham
ADD COLUMN nguon_hang VARCHAR(20)
NOT NULL DEFAULT 'CHUA_XAC_DINH';
~~~

Choosing **CHUA_XAC_DINH** is valid only if it is an accepted business status. Never invent a dummy value just to "get past NOT NULL" when it distorts data meaning.

**Approach B — Add nullable, backfill data, then enforce NOT NULL:**

~~~sql
-- Step 1: add column.
ALTER TABLE san_pham
ADD COLUMN ma_sku VARCHAR(40);

-- Step 2: backfill existing data.
UPDATE san_pham
SET ma_sku = 'SP-' || CAST(ma_san_pham AS VARCHAR(20))
WHERE ma_sku IS NULL;

-- Step 3: enforce NOT NULL (PostgreSQL example).
ALTER TABLE san_pham
ALTER COLUMN ma_sku SET NOT NULL;
~~~

The example above uses the string concatenation operator **||** common in PostgreSQL; MySQL typically uses **CONCAT()** by default and SQL Server uses other string concatenation approaches. This is a **PostgreSQL-style scenario**, not verbatim SQL for every DBMS.

Before Step 3, verify that **all rows are populated and the application no longer writes NULL**. If backfilling in batches, handle conflicts with newly inserted rows during the migration window.

### 3.4. Adding multiple columns in one operation

Multi-column support and syntax vary:

~~~sql
-- PostgreSQL: multiple ADD COLUMN clauses in one ALTER TABLE.
ALTER TABLE san_pham
ADD COLUMN chieu_dai_mm INTEGER,
ADD COLUMN chieu_rong_mm INTEGER;
~~~

~~~sql
-- MySQL: repeated ADD COLUMN clauses.
ALTER TABLE san_pham
ADD COLUMN chieu_dai_mm INT,
ADD COLUMN chieu_rong_mm INT;
~~~

~~~sql
-- SQL Server: single ADD, followed by a list of column definitions.
ALTER TABLE dbo.san_pham
ADD chieu_dai_mm INT NULL,
    chieu_rong_mm INT NULL;
~~~

~~~sql
-- Oracle Database: group columns inside parentheses.
ALTER TABLE san_pham
ADD (
    chieu_dai_mm NUMBER(10),
    chieu_rong_mm NUMBER(10)
);
~~~

SQLite supports ADD COLUMN one statement at a time, and does not allow multiple ADD COLUMN clauses inside a single ALTER TABLE like PostgreSQL/MySQL. To add two columns, execute two separate ALTER TABLE statements under suitable conditions.

The examples with **chieu_dai_mm** and **chieu_rong_mm** are only for syntax comparison; do not execute them if your system has no dimension attributes.

## 4. ADD COLUMN syntax by DBMS

| DBMS | Common single-column add form |
|---|---|
| **PostgreSQL** | **ALTER TABLE bang ADD COLUMN cot kieu;** |
| **MySQL** | **ALTER TABLE bang ADD COLUMN cot kieu;** |
| **SQL Server** | **ALTER TABLE bang ADD cot kieu NULL;** |
| **Oracle Database** | **ALTER TABLE bang ADD (cot kieu);** |
| **SQLite** | **ALTER TABLE bang ADD COLUMN cot kieu;** |

Same requirement example: add a nullable **mo_ta** column.

**PostgreSQL**

~~~sql
ALTER TABLE san_pham
ADD COLUMN mo_ta VARCHAR(500);
~~~

**MySQL**

~~~sql
ALTER TABLE san_pham
ADD COLUMN mo_ta VARCHAR(500) NULL;
~~~

**SQL Server**

~~~sql
ALTER TABLE dbo.san_pham
ADD mo_ta NVARCHAR(500) NULL;
~~~

**Oracle Database**

~~~sql
ALTER TABLE san_pham
ADD (mo_ta VARCHAR2(500));
~~~

**SQLite**

~~~sql
ALTER TABLE san_pham
ADD COLUMN mo_ta TEXT;
~~~

On the surface, these statements express the same operation. Yet you must check data types (VARCHAR/VARCHAR2/NVARCHAR/TEXT), lengths, Unicode support, nullability, configuration, and DBMS version.

### 4.1. Special notes for ADD COLUMN in SQLite

SQLite's **ALTER TABLE** implementation and type system differ from many client-server DBMSs. Common ADD COLUMN restrictions include:

- Cannot directly add a new column with **PRIMARY KEY** or **UNIQUE** in an ADD COLUMN definition.
- A new **NOT NULL** column normally requires a non-NULL DEFAULT value.
- Certain DEFAULT expressions, such as **CURRENT_TIMESTAMP** or parenthesized expressions, cannot be used with ADD COLUMN the way they can in CREATE TABLE.
- A column with a **REFERENCES** constraint has specific requirements regarding defaults and foreign-key enforcement status.
- **CHECK**, generated columns, and validation of existing data are subject to version-specific limitations.

When a schema change falls outside those direct capabilities, SQLite typically requires **creating a new table, copying data, and replacing the old table** using the officially documented migration workflow.

## 5. Renaming columns: RENAME COLUMN

Renaming a column changes the **name used to access an attribute**, while the usual goal is to **preserve the stored values**.

Suppose the table has **gia_ban**, and the team standardizes on **don_gia**.

### 5.1. PostgreSQL

~~~sql
ALTER TABLE san_pham
RENAME COLUMN gia_ban TO don_gia;
~~~

### 5.2. MySQL

MySQL 8.0 and newer supports:

~~~sql
ALTER TABLE san_pham
RENAME COLUMN gia_ban TO don_gia;
~~~

Older MySQL environments commonly use **CHANGE COLUMN**, which requires restating the column definition:

~~~sql
-- MySQL: when using CHANGE COLUMN you must include the column type.
ALTER TABLE san_pham
CHANGE COLUMN gia_ban don_gia DECIMAL(12, 2) NOT NULL;
~~~

**Risk of CHANGE COLUMN:** if the old column also had DEFAULT, COMMENT, or other important attributes, omitting them when restating the definition can accidentally change the column's definition. Inspect the current structure first and copy every attribute you intend to keep.

### 5.3. Oracle Database

~~~sql
ALTER TABLE san_pham
RENAME COLUMN gia_ban TO don_gia;
~~~

Oracle supports RENAME COLUMN, subject to rules regarding dependencies on the column and related schema objects.

### 5.4. SQLite

Since SQLite 3.25.0, this syntax is supported:

~~~sql
ALTER TABLE san_pham
RENAME COLUMN gia_ban TO don_gia;
~~~

Modern versions can automatically update column name references inside certain trigger, view, and index definitions in the schema. However, if renaming introduces ambiguity or hits schema structural limits, the command can fail. Automatic rewriting inside the database **does not update SQL strings in application code**.

### 5.5. SQL Server

SQL Server commonly uses the **sp_rename** system stored procedure to rename a column:

~~~sql
EXEC sp_rename
    N'dbo.san_pham.gia_ban',
    N'don_gia',
    N'COLUMN';
~~~

In this example:

- **dbo** is the schema containing the table; replace with the actual schema if different.
- **san_pham.gia_ban** identifies the old column.
- **don_gia** is the new name, not a redefinition of the data type.
- **COLUMN** specifies that the target object being renamed is a column.

**Do not** run PostgreSQL-style **ALTER TABLE ... RENAME COLUMN** on SQL Server without checking: the standard renaming syntax differs.

### 5.6. Result after renaming

Assuming the rename succeeds:

~~~sql
SELECT
    ma_san_pham,
    ten_san_pham,
    don_gia
FROM san_pham;
~~~

The values 850000.00, 320000.00, and 4200000.00 remain the product prices. However, the old query:

~~~sql
SELECT gia_ban
FROM san_pham;
~~~

will fail because **gia_ban** is no longer a column on the table.

**Renaming a column usually preserves data, but does not guarantee compatibility for existing SQL queries, views, stored procedures, ORM mappings, reports, and data consumers.**

## 6. "Modifying a column" can also mean changing its type or attributes

Learners often confuse these operations:

| Need | Operation | Example |
|---|---|---|
| Change **name** | RENAME COLUMN / sp_rename / CHANGE COLUMN | gia_ban → don_gia |
| Change **data type** | ALTER COLUMN TYPE / MODIFY COLUMN / ALTER COLUMN / MODIFY | DECIMAL(12,2) → DECIMAL(14,2) |
| Change nullability | SET/DROP NOT NULL or redefine column | nullable → NOT NULL |
| Change default value | SET/DROP DEFAULT or alter constraint/default | DEFAULT 'DRAFT' → 'ACTIVE' |

Although all modify a column, these operations are not equivalent. Changing a type may require **validating or converting existing data**; renaming primarily affects name-based references.

## 7. Changing a column's data type or length

Suppose the selling price needs a wider range while keeping two decimal places.

### 7.1. PostgreSQL: ALTER COLUMN ... TYPE

~~~sql
ALTER TABLE san_pham
ALTER COLUMN gia_ban TYPE NUMERIC(14, 2);
~~~

If data conversion requires an explicit expression, PostgreSQL supports **USING**:

~~~sql
-- Example assuming cot_gia_van_ban holds valid numeric strings.
ALTER TABLE san_pham
ALTER COLUMN cot_gia_van_ban TYPE NUMERIC(14, 2)
USING cot_gia_van_ban::NUMERIC(14, 2);
~~~

**USING** specifies how to convert old data to the new type, but it fails if actual data cannot be converted. Detect and clean malformed values before running the migration.

### 7.2. MySQL: MODIFY COLUMN

~~~sql
ALTER TABLE san_pham
MODIFY COLUMN gia_ban DECIMAL(14, 2) NOT NULL;
~~~

**MODIFY COLUMN** restates the column definition, so check and retain all required attributes (NOT NULL, DEFAULT, COMMENT, and any other applicable properties). Do not treat a precision change as a simple find-and-replace of digits.

### 7.3. SQL Server: ALTER COLUMN

~~~sql
ALTER TABLE dbo.san_pham
ALTER COLUMN gia_ban DECIMAL(14, 2) NOT NULL;
~~~

Type and nullability must be specified to match the desired target state. Certain attributes, constraints, and dependencies can block direct ALTER COLUMN; handle them through a safe workflow.

### 7.4. Oracle Database: MODIFY

~~~sql
ALTER TABLE san_pham
MODIFY (gia_ban NUMBER(14, 2));
~~~

In Oracle, changing types or narrowing lengths on a column that already holds data is subject to important restrictions. Never assume increasing or decreasing length skips data and dependency checks. Types like **VARCHAR2**, **NUMBER**, and **DATE** have specific rules.

### 7.5. SQLite: changing types by rebuilding the table when needed

SQLite does not provide direct PostgreSQL-style **ALTER COLUMN TYPE** syntax for general type changes. For column definition edits where ALTER TABLE has limited support, you typically:

1. Create a new table with the target schema.
2. Transform and copy data from the old table.
3. Replace the old table with the new table in a transaction- and dependency-managed workflow.
4. Recreate related objects and verify integrity.

SQLite uses **type affinity** and dynamic typing, so changing the declared type string alone does not guarantee values already stored in the column are normalized to that type.

### 7.6. Widening and narrowing types carry different risk levels

Some examples:

- **VARCHAR(50) → VARCHAR(200)** is usually easier than narrowing.
- **VARCHAR(200) → VARCHAR(50)** may be rejected if strings longer than 50 length units (per DBMS rules) exist.
- **DECIMAL(12,2) → DECIMAL(14,2)** widens precision.
- **DECIMAL(14,2) → DECIMAL(8,2)** can cause numeric overflow or conversion errors.
- **VARCHAR → INTEGER** requires every existing value to be a valid integer per DBMS rules.
- **TIMESTAMP → DATE** can lose the time-of-day and related time zone components.
- Converting floating-point types to **DECIMAL** requires checking precision and rounding rules.

Example check before narrowing length:

~~~sql
-- Illustrative example: find name strings longer than 50 characters.
-- Length function depends on dialect.
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE CHAR_LENGTH(ten_san_pham) > 50;
~~~

PostgreSQL and MySQL support **CHAR_LENGTH**; SQL Server commonly uses **LEN** with different trailing-space rules; other DBMSs require matching functions and types. With Unicode and Vietnamese text, distinguish carefully between character length and byte length.

## 8. Changing NULL and DEFAULT after a column has been added

### 8.1. Adding a NOT NULL constraint after backfilling data

A typical sequence:

~~~sql
-- PostgreSQL example.
ALTER TABLE san_pham
ADD COLUMN ma_sku VARCHAR(40);

UPDATE san_pham
SET ma_sku = 'SP-' || CAST(ma_san_pham AS VARCHAR(20))
WHERE ma_sku IS NULL;

ALTER TABLE san_pham
ALTER COLUMN ma_sku SET NOT NULL;
~~~

On large tables, a full-table **UPDATE** can create long transactions, heavy WAL/redo log volume, lock contention, and system slowdowns. Backfills often need batching; however, do not blindly insert a generic batching pattern into examples without knowing the actual keys, data, and volume.

Syntax for changing nullability:

| DBMS | Common syntax |
|---|---|
| PostgreSQL | **ALTER COLUMN cot SET NOT NULL** or **DROP NOT NULL** |
| MySQL | **MODIFY COLUMN cot kieu NOT NULL** or **... NULL** |
| SQL Server | **ALTER COLUMN cot kieu NOT NULL** or **... NULL** |
| Oracle | **MODIFY (cot NOT NULL)** or suitable redefinition |
| SQLite | Usually requires table rebuild to alter existing column attributes |

Changing from **nullable** to **NOT NULL** **tightens a constraint**. The DBMS must verify existing data complies; if any NULL remains, the migration cannot complete.

### 8.2. Changing default values

**PostgreSQL:**

~~~sql
ALTER TABLE san_pham
ALTER COLUMN trang_thai SET DEFAULT 'ACTIVE';
~~~

Drop default value:

~~~sql
ALTER TABLE san_pham
ALTER COLUMN trang_thai DROP DEFAULT;
~~~

**MySQL:** supports **ALTER COLUMN ... SET DEFAULT** or **DROP DEFAULT** in supported versions, as well as modifying definitions via MODIFY COLUMN.

~~~sql
ALTER TABLE san_pham
ALTER COLUMN trang_thai SET DEFAULT 'ACTIVE';
~~~

**Oracle Database:** typically uses MODIFY:

~~~sql
ALTER TABLE san_pham
MODIFY (trang_thai DEFAULT 'ACTIVE');
~~~

**SQL Server:** DEFAULT values are typically bound to a **default constraint**; you may need to drop the existing constraint before creating a new default:

~~~sql
-- When no other default constraint exists on the column:
ALTER TABLE dbo.san_pham
ADD CONSTRAINT DF_san_pham_trang_thai
DEFAULT 'ACTIVE' FOR trang_thai;
~~~

Example dropping a constraint by known name:

~~~sql
ALTER TABLE dbo.san_pham
DROP CONSTRAINT DF_san_pham_trang_thai;
~~~

In real systems, verify the constraint exists, its actual name, and dependencies before modifying it.

**SQLite:** has no general ALTER COLUMN SET DEFAULT syntax for an existing column; schema changes typically use the table-rebuild workflow.

**Changing DEFAULT does not automatically update all existing data.** If old rows must change, write an explicit **UPDATE** with a clear scope.

## 9. Dropping columns with DROP COLUMN

### 9.1. Dropping an unused column

Suppose **ghi_chu_cu** has been moved elsewhere or is no longer needed.

~~~sql
ALTER TABLE san_pham
DROP COLUMN ghi_chu_cu;
~~~

**DROP COLUMN** is supported across PostgreSQL, MySQL, SQL Server, Oracle Database, and modern SQLite, with differences in prerequisites, locking, dependencies, and physical cleanup.

After dropping, the query:

~~~sql
SELECT ghi_chu_cu
FROM san_pham;
~~~

is no longer valid.

### 9.2. Data consequences

Dropping a column can cause **irreversible loss of access to the original data**, and depending on the DBMS may reclaim physical data immediately or during a later internal phase. In all cases, applications should never assume old values can be recovered by running a reverse ALTER TABLE.

If you need to restore the column:

~~~sql
ALTER TABLE san_pham
ADD COLUMN ghi_chu_cu VARCHAR(500);
~~~

this command only **recreates a column with the same name**; it **does not restore** the deleted values like "Old batch" or "Inspect packaging." Recovering data requires a separately saved copy or an appropriate backup/restore mechanism.

### 9.3. Dependent objects that can block DROP

A column may be referenced by:

- **PRIMARY KEY** or **UNIQUE**.
- **FOREIGN KEY** in the same table or from another table.
- **CHECK constraints**, **DEFAULT constraints**.
- **INDEX**, expression indexes, generated/computed columns.
- **VIEW**, **MATERIALIZED VIEW**, stored procedures, triggers.
- **PARTITION KEY**, physical storage properties, or DBMS-specific configurations.
- SQL code, ORM mappings, reports, sync jobs, or external ETL tools.

Never assume **DROP COLUMN** will automatically clean up all dependencies. Depending on the DBMS, the command may be rejected, require dropping dependencies first, or offer explicit behavior flags.

For example, PostgreSQL offers **CASCADE** with DROP COLUMN:

~~~sql
-- Syntax illustration only: may also drop dependent objects.
ALTER TABLE san_pham
DROP COLUMN ghi_chu_cu CASCADE;
~~~

**CASCADE can silently remove additional dependent objects**, so do not use it as a knee-jerk fix for errors. Identify exact dependencies and consequences before permitting the change.

### 9.4. SQLite and DROP COLUMN

SQLite has supported **DROP COLUMN** since version **3.35.0**, under specific restrictions. A column cannot be dropped directly if it is used in structures such as primary keys, UNIQUE constraints, indexes, foreign keys, CHECK expressions, generated columns, triggers, or views under specific dependency rules.

If DROP COLUMN cannot execute, redesign the table and related objects using SQLite's official table-rebuild migration process.

### 9.5. Safe column-removal sequence

In systems where multiple application versions run concurrently, a safe rollout typically follows:

1. **Stop referencing the column** in reads, writes, reports, and related jobs.
2. **Deploy the application version** that no longer depends on that column.
3. **Observe in production** to confirm old services/jobs have finished or rotated out.
4. **Back up any data to retain** and prepare a recovery plan.
5. **Check dependencies inside the DBMS** and assess potential lock duration/modes.
6. **Execute DROP COLUMN** via a controlled migration.
7. **Verify post-change**: business queries, constraints, remaining data, and application health.

For critical columns or large datasets, schedule deployment appropriately and keep a recovery plan ready before execution.

## 10. Comparison table of ADD, RENAME, MODIFY, and DROP across DBMSs

| Task | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Add column | **ADD COLUMN** | **ADD COLUMN** | **ADD** | **ADD (cot kieu)** | **ADD COLUMN** |
| Rename column | **RENAME COLUMN ... TO** | **RENAME COLUMN ... TO** in modern versions; or **CHANGE COLUMN** | **sp_rename** | **RENAME COLUMN ... TO** | **RENAME COLUMN ... TO** since 3.25.0 |
| Change data type | **ALTER COLUMN ... TYPE** | **MODIFY COLUMN** or **CHANGE COLUMN** | **ALTER COLUMN** | **MODIFY (...)** | Usually rebuild table |
| Change NULL/NOT NULL | **ALTER COLUMN SET/DROP NOT NULL** | **MODIFY COLUMN** | **ALTER COLUMN** | **MODIFY (...)** | Usually rebuild table |
| Change DEFAULT | **ALTER COLUMN SET/DROP DEFAULT** | **ALTER COLUMN SET/DROP DEFAULT** or **MODIFY** | Usually via DEFAULT constraint | **MODIFY (... DEFAULT ...)** | Usually rebuild table |
| Drop column | **DROP COLUMN** | **DROP COLUMN** | **DROP COLUMN** | **DROP COLUMN** | **DROP COLUMN** since 3.35.0 |

**Note:** this table lists common patterns; exact capabilities also depend on **version, table type, existing data, indexes/constraints, storage engine, and configuration**. Identical keywords do not guarantee identical locking, runtime, or transactional behavior.

## 11. End-to-end scenario: evolving the products table in PostgreSQL

This section uses **PostgreSQL** as the example environment so the commands form a consistent workflow. Do not apply verbatim across all DBMSs.

### 11.1. Initial state

~~~sql
CREATE TABLE san_pham (
    ma_san_pham INTEGER PRIMARY KEY,
    ten_san_pham VARCHAR(150) NOT NULL,
    gia_ban NUMERIC(12, 2) NOT NULL,
    ghi_chu_cu VARCHAR(500)
);
~~~

Data:

~~~sql
INSERT INTO san_pham (
    ma_san_pham, ten_san_pham, gia_ban, ghi_chu_cu
)
VALUES
    (101, 'Mechanical keyboard', 850000.00, 'Old batch'),
    (102, 'Wireless mouse', 320000.00, NULL),
    (103, 'Monitor', 4200000.00, 'Inspect packaging');
~~~

### 11.2. Step 1 — Add nullable SKU code

~~~sql
ALTER TABLE san_pham
ADD COLUMN ma_sku VARCHAR(40);
~~~

Purpose: change structure without immediately forcing existing rows to already have an SKU.

### 11.3. Step 2 — Backfill SKU codes for existing rows

~~~sql
UPDATE san_pham
SET ma_sku = 'SP-' || CAST(ma_san_pham AS VARCHAR(20))
WHERE ma_sku IS NULL;
~~~

With the sample data, the three products receive SKUs **SP-101**, **SP-102**, and **SP-103**.

**Assumption to understand:** generating codes from ma_san_pham is only an illustrative rule; if a business has a real SKU standard, use the real rule, check uniqueness, and never invent arbitrary codes.

### 11.4. Step 3 — Tighten to NOT NULL

After verifying every row has an SKU and all new write paths assign an SKU:

~~~sql
ALTER TABLE san_pham
ALTER COLUMN ma_sku SET NOT NULL;
~~~

This command may need to scan the table or validate the constraint. On large tables, assess lock impact and execution cost.

### 11.5. Step 4 — Widen the monetary type

~~~sql
ALTER TABLE san_pham
ALTER COLUMN gia_ban TYPE NUMERIC(14, 2);
~~~

Purpose: allow larger monetary amounts in the future. Physical impact and whether a table rewrite occurs depend on the specific type conversion and PostgreSQL version.

### 11.6. Step 5 — Rename the price column

~~~sql
ALTER TABLE san_pham
RENAME COLUMN gia_ban TO don_gia;
~~~

Once renamed, applications must access the column as **don_gia** or through a prepared compatibility layer. Do not run this while an older application version that only knows **gia_ban** is still running.

### 11.7. Step 6 — Drop legacy notes once no dependencies remain

~~~sql
ALTER TABLE san_pham
DROP COLUMN ghi_chu_cu;
~~~

**Run only when** the ghi_chu_cu data no longer needs to be kept in this table, retention requirements are satisfied, and no applications or dependencies still use it.

### 11.8. Expected final structure

| Column | Planned type | Attributes |
|---|---|---|
| **ma_san_pham** | INTEGER | PRIMARY KEY |
| **ten_san_pham** | VARCHAR(150) | NOT NULL |
| **don_gia** | NUMERIC(14,2) | NOT NULL |
| **ma_sku** | VARCHAR(40) | NOT NULL |

Query matching the new structure:

~~~sql
SELECT
    ma_san_pham,
    ten_san_pham,
    ma_sku,
    don_gia
FROM san_pham
ORDER BY ma_san_pham;
~~~

This scenario is designed for learning on a small table. In active production applications, **adding columns**, **backfilling data**, **updating code**, **renaming**, and **dropping columns** usually need to be separated into controlled deployments.

## 12. The biggest challenge: compatibility between old applications and the new schema

Suppose a system has two application versions:

- **Version A** runs **SELECT gia_ban FROM san_pham**.
- **Version B** uses the name **don_gia**.

If you rename **gia_ban → don_gia** directly in the database while A is still live, A can immediately break. A syntactically valid schema migration does not prove a deployment will succeed without downtime.

### 12.1. The Expand → Migrate → Contract rollout pattern

An approach to use when renaming a column in a system where every component cannot be updated simultaneously:

**Expand — widen the schema:**

~~~sql
-- PostgreSQL example; allow both old and new columns to coexist.
ALTER TABLE san_pham
ADD COLUMN don_gia NUMERIC(14, 2);
~~~

Here **gia_ban** still exists so the old application keeps working.

**Migrate — migrate data and application code:**

~~~sql
UPDATE san_pham
SET don_gia = gia_ban
WHERE don_gia IS NULL;
~~~

The new application starts reading **don_gia** once valid data is populated. During the transition period, design a mechanism to **keep both columns consistent** if new prices are written or updated: for instance, updating both columns in the same transaction, using a compatibility layer, or an appropriate DBMS sync mechanism.

**Contract — narrow the schema:**

After all services read/write the new column and data consistency is verified, consider:

~~~sql
ALTER TABLE san_pham
ALTER COLUMN don_gia SET NOT NULL;

-- Only when no dependencies remain.
ALTER TABLE san_pham
DROP COLUMN gia_ban;
~~~

**Benefit:** application versions can transition gradually.  
**Trade-off:** during the overlap period, the system must manage dual writes to prevent the two columns from diverging.

### 12.2. Do not equate RENAME with "add new column then drop old column"

**RENAME COLUMN** renames an existing column; its usual goal is to keep the data and its attributes intact.

**ADD new column → UPDATE → DROP old column** creates a brand-new column with a new definition. This workflow helps with version compatibility or complex type changes, yet also requires migrating attributes such as:

- NOT NULL and DEFAULT.
- UNIQUE, CHECK, FOREIGN KEY.
- Indexes and index membership.
- Column privileges, statistics, comments, and collation.
- Triggers, views, and computed/generated expressions.
- Concurrent write logic during the transition window.

Never assume a new column automatically inherits all properties of the old column.

## 13. DDL inside transactions: no single rule fits every DBMS

A common instinct is to wrap every ALTER TABLE between **BEGIN** and **ROLLBACK**, assuming any error will undo all changes.

In reality:

- **PostgreSQL** allows many standard DDL commands inside transactions and can roll them back, though certain special commands cannot run inside a transaction block.
- **MySQL** performs implicit commits around many DDL statements, even though some operations support **atomic DDL** in MySQL's own sense; do not equate atomic DDL with an application's ability to ROLLBACK an entire migration script.
- **Oracle Database** typically performs implicit commits around DDL; multiple ALTER TABLE commands cannot be treated as one application-controlled transaction like in PostgreSQL.
- **SQL Server** allows many DDL statements inside explicit transactions, subject to specific restrictions, exceptions, locking impact, and version rules.
- **SQLite** supports schema changes inside transactions in SQLite's model; however, ALTER TABLE syntax limitations still apply.

Therefore, **migration rollback** behavior must be evaluated on the exact target DBMS. A "DOWN" SQL file that re-adds a dropped column **cannot restore lost data**.

### 13.1. Do not confuse atomic with online

Two distinct concepts:

- **Atomic:** the operation succeeds completely or fails without leaving the schema partially applied under the supported mechanism.
- **Online:** other read/write operations continue running with acceptable disruption.

An ALTER TABLE can be atomic while still acquiring heavy locks, waiting on other transactions, or stalling the application. Conversely, online execution depends conditionally on change type, engine, version, and configuration.

### 13.2. Locks and execution duration

Some alterations only update metadata; others must scan the table, validate constraints, or rewrite data. On large tables, impacts can include:

- Waiting on schema or object locks.
- Blocking read/write queries for a period of time.
- Increased CPU, I/O, logging, and temporary storage usage.
- Slowing down replication or downstream synchronization.
- Triggering timeouts or exceeding application SLA limits.

**Never infer from the short syntax of ALTER TABLE that an operation is always "fast" or "lock-free."** Consult your DBMS's online DDL/locking documentation and benchmark on realistic data sizes.

## 14. Versioned migration management

In larger projects, schemas are commonly managed like source code using migration files and tools such as **Flyway** or **Liquibase**, or equivalent framework mechanisms.

Example sequence:

~~~text
V001__create_san_pham.sql
V002__add_ma_sku_nullable.sql
V003__backfill_ma_sku.sql
V004__require_ma_sku.sql
V005__add_don_gia.sql
V006__backfill_don_gia.sql
V007__remove_gia_ban_after_cutover.sql
~~~

Filenames are illustrative only: exact naming conventions, ordering, and execution depend on the migration tool.

### 14.1. Forward migrations and recoverability

An **up migration** moves toward the new schema; a **down migration**, if present, attempts to move backward. Yet not every operation is cleanly reversible.

| Operation | Can structure be reversed? | Is data preserved automatically? |
|---|---|---|
| ADD COLUMN | Can DROP COLUMN | Values written into the new column are lost if dropped |
| RENAME COLUMN | Can rename back | Usually preserves values, subject to apps/schema |
| Widen VARCHAR | Can try narrowing | No if new values exceed the old limit |
| Change numeric/string type | May need reverse cast | Lossless conversion is not guaranteed |
| DROP COLUMN | Can re-ADD column name | No; old values require backups or prior copies |

A proper rollback strategy must consider **data**, **deployed application versions**, **dependent objects**, and **version compatibility**, rather than merely reversing ALTER TABLE order.

### 14.2. Why avoid running manual ALTER TABLE per environment?

If a developer edits the schema directly in development without recording a migration, staging or production can drift out of sync—leading to "works on my machine" failures.

Managing schemas through migrations helps:

- Document who changed what and why.
- Apply the same sequence of changes in deterministic order.
- Validate changes on staging environments.
- Detect schema drift and deployment errors.
- Coordinate database changes alongside application releases.

Still, migration tools do not guarantee safety on their own: the SQL statements, real data, and deployment order must still be engineered properly.

## 15. Pre- and post-ALTER TABLE checks

### 15.1. Inspect the current definition

Never guess column types from column names. Check the actual schema via system catalogs, admin tools, or inspect commands.

Example:

~~~sql
-- PostgreSQL: query metadata via information_schema.
SELECT
    column_name,
    data_type,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'san_pham'
ORDER BY ordinal_position;
~~~

In other DBMSs, **INFORMATION_SCHEMA** or system catalogs differ in structure and completeness. Oracle commonly uses **USER_TAB_COLUMNS**/**ALL_TAB_COLUMNS**; SQLite provides **PRAGMA table_info(...)** and related commands; SQL Server provides **sys.columns**, **sys.types**, and **sys.default_constraints**. Use only commands matching your target DBMS.

### 15.2. Check data before tightening to NOT NULL

~~~sql
SELECT COUNT(*) AS so_dong_thieu_sku
FROM san_pham
WHERE ma_sku IS NULL;
~~~

If the count is non-zero, resolve missing data before applying NOT NULL.

### 15.3. Check values before narrowing types

For example, before narrowing a price column from a larger range to a smaller one:

~~~sql
SELECT
    MIN(gia_ban) AS gia_nho_nhat,
    MAX(gia_ban) AS gia_lon_nhat,
    COUNT(*) AS so_dong
FROM san_pham;
~~~

Goal: understand actual value boundaries before changing precision/scale. When converting strings to numbers, also check invalid formats, decimal conventions, separators, and empty strings.

### 15.4. Check dependent objects

Before RENAME/DROP/ALTER COLUMN, check:

- Primary keys, foreign keys, UNIQUE, CHECK, DEFAULT.
- Indexes and expression indexes.
- Views, triggers, procedures, functions, generated columns.
- Dynamic SQL in applications, reporting systems, ETL pipelines, scheduled jobs.
- Column-level permissions or column-level security policies (if any).
- Replication, CDC, and schema-reading consumers (if applicable).

**Specifically:** many column name references live inside SQL strings in application code and do not appear as internal database dependencies. System catalogs cannot find every place that needs updating.

### 15.5. Post-migration verification

After a successful change:

~~~sql
-- Example after adding SKU and renaming gia_ban to don_gia.
SELECT
    ma_san_pham,
    ten_san_pham,
    ma_sku,
    don_gia
FROM san_pham
ORDER BY ma_san_pham;
~~~

Confirm:

1. Column list and data types match requirements.
2. Row count did not change unexpectedly.
3. Remaining old column data is intact and new column data is populated per rules.
4. NOT NULL/UNIQUE/CHECK/FK constraints actually enforce rules.
5. Applications can read and write against the new schema.
6. No jobs or legacy code still touch renamed/dropped columns.
7. Query latency and lock behavior remain within acceptable limits.

## 16. Common mistakes

### 16.1. Adding a required column without knowing how to populate old rows

~~~sql
-- Can fail on a table that already contains data.
ALTER TABLE san_pham
ADD COLUMN phan_loai VARCHAR(20) NOT NULL;
~~~

**Cause:** existing rows have no value.  
**Resolution:** provide a business-valid default, or add nullable → backfill → enforce NOT NULL.

### 16.2. Confusing DEFAULT with updating all old rows

~~~sql
ALTER TABLE san_pham
ADD COLUMN trang_thai VARCHAR(20) DEFAULT 'ACTIVE';
~~~

Do not conclude that this executed a physical UPDATE across every existing row. The DBMS may optimize storage representation, and semantics for pre-existing data must be verified per version. If old data states must change based on business conditions, run an explicit UPDATE step.

### 16.3. Renaming a column while applications still use the old name

~~~sql
ALTER TABLE san_pham
RENAME COLUMN gia_ban TO don_gia;
~~~

The command can succeed while APIs or reports still send **SELECT gia_ban** and fail. Coordinate application versions or use a multi-stage rollout strategy.

### 16.4. Changing types without checking existing data

~~~sql
-- Example that can fail or lose precision.
ALTER TABLE san_pham
ALTER COLUMN gia_ban TYPE NUMERIC(8, 2);
~~~

With large values exceeding the new range, the operation may be rejected. Changing precision/scale can round or alter numbers per DBMS rules. Verify data and business requirements first.

### 16.5. Dropping a column to force past dependency errors

~~~sql
-- Do not use CASCADE reflexively.
ALTER TABLE san_pham
DROP COLUMN ghi_chu_cu CASCADE;
~~~

CASCADE can impact many objects. If DROP fails because a column has dependencies, locate and address those dependencies deliberately.

### 16.6. Assuming re-adding a column restores its data

~~~sql
ALTER TABLE san_pham DROP COLUMN ghi_chu_cu;
ALTER TABLE san_pham ADD COLUMN ghi_chu_cu VARCHAR(500);
~~~

These two statements leave the final schema with a column of the same name, but **the original ghi_chu_cu data is no longer in the re-added column**.

### 16.7. Ignoring syntax differences

~~~sql
-- Do not apply this verbatim to every DBMS.
ALTER TABLE san_pham
ALTER COLUMN gia_ban TYPE NUMERIC(14, 2);
~~~

This is PostgreSQL syntax. MySQL normally requires **MODIFY COLUMN**; SQL Server uses **ALTER COLUMN** without TYPE in that position; Oracle uses **MODIFY**; SQLite restricts direct type changes.

### 16.8. Assuming ALTER TABLE on large tables is always fast

Even when syntax looks simple, an alteration may lock the table or require scanning/rewriting large amounts of data. Before deploying, evaluate actual duration, DBMS version, and relevant online DDL features.

### 16.9. Ignoring concurrent writes during backfill

While an **UPDATE** populates a new column, another service may insert records missing the new value or update the old column. Without coordinating write paths, tightening to NOT NULL or cutting over applications can cause errors or divergent data.

## 17. Practice exercises

The exercises below use the **san_pham** table with this initial structure:

~~~sql
CREATE TABLE san_pham (
    ma_san_pham INTEGER PRIMARY KEY,
    ten_san_pham VARCHAR(150) NOT NULL,
    gia_ban DECIMAL(12, 2) NOT NULL,
    ghi_chu_cu VARCHAR(500)
);
~~~

Unless stated otherwise, write using **PostgreSQL** syntax so statements can be compared within a consistent dialect.

### Exercise 1 — Add a nullable column

Add column **nha_san_xuat** with type VARCHAR(100), allowing NULL.

<details>
<summary>Suggested answer</summary>

~~~sql
ALTER TABLE san_pham
ADD COLUMN nha_san_xuat VARCHAR(100);
~~~

Existing rows have no manufacturer data yet, so they read as NULL.

</details>

### Exercise 2 — Add a column with DEFAULT and NOT NULL

Add column **dang_ban** to indicate whether a product is actively sold, using BOOLEAN, defaulting to TRUE, and disallowing NULL (in PostgreSQL).

<details>
<summary>Suggested answer</summary>

~~~sql
ALTER TABLE san_pham
ADD COLUMN dang_ban BOOLEAN NOT NULL DEFAULT TRUE;
~~~

Confirm TRUE is the right business default for existing products. Other DBMSs may represent booleans with different types or syntax.

</details>

### Exercise 3 — Rename a column

Rename **ten_san_pham** to **ten_hien_thi**.

<details>
<summary>Suggested answer</summary>

~~~sql
ALTER TABLE san_pham
RENAME COLUMN ten_san_pham TO ten_hien_thi;
~~~

If legacy applications still query the old name, plan a compatibility approach or coordinate deployments.

</details>

### Exercise 4 — Change column length

Widen the product name column from VARCHAR(150) to VARCHAR(300) in PostgreSQL, assuming it is still named **ten_san_pham**.

<details>
<summary>Suggested answer</summary>

~~~sql
ALTER TABLE san_pham
ALTER COLUMN ten_san_pham TYPE VARCHAR(300);
~~~

If you already completed Exercise 3 on the same database, the column is now named **ten_hien_thi**, so substitute that name. Exercises can be run on separate schema copies to avoid order dependencies.

</details>

### Exercise 5 — Add a required column to a populated table

The table currently holds 10,000 products. You need to add a NOT NULL **ma_sku** column with no single business-valid default. Describe the required steps.

<details>
<summary>Suggested answer</summary>

1. Add **ma_sku** with an appropriate type, allowing NULL.
2. Determine how to generate valid, consistent, non-duplicate SKUs per business rules.
3. Backfill existing rows, potentially in batches to reduce load on large tables.
4. Update all application write paths so new products receive an SKU.
5. Verify no NULLs remain and check required constraints such as UNIQUE.
6. Enforce NOT NULL on the target DBMS once data is verified.

Illustrative PostgreSQL statement sequence:

~~~sql
ALTER TABLE san_pham ADD COLUMN ma_sku VARCHAR(40);

-- The UPDATE step needs the business's real SKU-generation rule.

SELECT COUNT(*) AS so_dong_thieu
FROM san_pham
WHERE ma_sku IS NULL;

ALTER TABLE san_pham
ALTER COLUMN ma_sku SET NOT NULL;
~~~

Run SET NOT NULL only when missing rows equal 0 and new write paths are ready.

</details>

### Exercise 6 — Drop a column

The table no longer uses **ghi_chu_cu**. Write the SQL to drop the column in PostgreSQL and explain what to check before running it.

<details>
<summary>Suggested answer</summary>

~~~sql
ALTER TABLE san_pham
DROP COLUMN ghi_chu_cu;
~~~

Before running, check database dependencies and application code, confirm whether the data must be retained, ensure an appropriate copy/backup exists, and evaluate lock duration and rollout timing. Re-adding the column later does not restore old values.

</details>

### Exercise 7 — Translate syntax across DBMSs

Write the command to rename **gia_ban** to **don_gia** in SQL Server.

<details>
<summary>Suggested answer</summary>

~~~sql
EXEC sp_rename
    N'dbo.san_pham.gia_ban',
    N'don_gia',
    N'COLUMN';
~~~

Verify the table's schema and inspect objects or SQL code still referencing **gia_ban**.

</details>

### Exercise 8 — Distinguish renaming from changing types

A colleague runs:

~~~sql
ALTER TABLE san_pham
RENAME COLUMN gia_ban TO don_gia;
~~~

and concludes "the column is now DECIMAL(14,2)." Is that correct?

<details>
<summary>Suggested answer</summary>

No. **RENAME COLUMN** only renames the column. Changing type or precision/scale in PostgreSQL requires a separate operation:

~~~sql
ALTER TABLE san_pham
ALTER COLUMN don_gia TYPE NUMERIC(14, 2);
~~~

You must still inspect data and dependencies before changing the type.

</details>

### Exercise 9 — Why can't you simply roll back after DROP?

You drop **ghi_chu_cu** and then try to roll back by running ADD COLUMN with the same name. Does that restore the old notes?

<details>
<summary>Suggested answer</summary>

No. ADD creates a new empty column and has no mechanism to repopulate values deleted from the old column. Restoring data requires a backup, a pre-drop data copy, or another prepared recovery mechanism.

</details>

### Exercise 10 — Plan a zero-downtime migration

An old API reads **gia_ban**, while a new API will read **don_gia**. Can you rename the column directly while both versions are live? Propose a rollout strategy.

<details>
<summary>Suggested answer</summary>

Do not rename directly while the old API does not support the new name. Use the **Expand → Migrate → Contract** pattern:

1. Add a nullable **don_gia** column.
2. Backfill data and keep **gia_ban** and **don_gia** synchronized during the transition period.
3. Deploy the new API and verify all read/write flows.
4. Confirm nothing depends on **gia_ban** anymore.
5. Tighten new constraints and drop the old column in a separate migration once data is safe.

Also evaluate performance, consistency, and rollback steps on the actual DBMS.

</details>

## 18. Frequently asked questions

### Can I ADD COLUMN to a table with millions of rows?

Yes, depending on the DBMS and column definition being added. However, lock levels, table rewrites, default/constraint checks, and execution times vary dramatically. Check your exact DBMS's online/instant DDL capabilities, test on realistic data, and plan the deployment.

### Can I add a NOT NULL column without a DEFAULT?

On an **empty table**, many DBMSs allow it. On a **populated table**, forcing existing rows to satisfy NOT NULL generally cannot succeed immediately without a way to supply values. Common solutions are providing a valid default or adding nullable first, backfilling, and then enforcing NOT NULL.

### Does RENAME COLUMN lose data?

The intent of RENAME COLUMN is to rename the column, normally keeping its values intact. However, the operation can break name-based references in application code or dependent objects. Test and roll out compatibly.

### Is changing VARCHAR(50) to VARCHAR(200) always safe?

Widening a limit is usually simpler than narrowing, yet you must still consider constraints, indexes, dependencies, locks, and DBMS execution mechanics. "Safety" in production also depends on execution cost and application compatibility.

### Does DROP COLUMN delete the whole table?

No. **DROP COLUMN** removes one column from the table definition; **DROP TABLE** removes the table object itself. Still, dropping a column can lose that column's data and impact dependent objects.

### Can I combine all ADD, RENAME, and DROP operations into one ALTER TABLE?

Some DBMSs allow multiple changes in one statement; others impose specific syntax or restrictions. When a migration contains steps that depend on prior states, splitting steps clearly makes control and error diagnosis easier. Never assume a combined SQL statement runs across all DBMSs.

### Can I use IF EXISTS / IF NOT EXISTS to make migrations repeatable?

Some DBMSs support **IF EXISTS** or **IF NOT EXISTS** in certain ALTER TABLE variants, though not uniformly. Even when available, **"column already exists" does not prove its type, default, or constraints are correct**. Migration tools should track schema versions and verify definitions rather than merely ignoring name-collision errors.

## 19. Takeaways

- **ALTER TABLE** is a DDL command that modifies the structure of an existing table; **UPDATE** modifies values inside rows.
- **ADD COLUMN** extends a table. When adding a NOT NULL column to a populated table, handle values for both existing rows and new write paths.
- **DEFAULT** defines default values where the DBMS applies them; **it does not replace NOT NULL** and must not be confused with an intentional backfill of existing rows.
- **RENAME COLUMN** renames a column; **ALTER/MODIFY COLUMN** changes type, length, or attributes. These are different operations.
- **DROP COLUMN** can lose data and break objects or applications depending on the column. Re-adding the column does not restore old values.
- **PostgreSQL, MySQL, SQL Server, Oracle, and SQLite differ in ALTER TABLE syntax and capabilities.** Always verify against your exact DBMS and version.
- For live systems, consider **expand schema → backfill data and update apps → tighten constraints or drop legacy columns** across multiple migrations.
- Always check **current schema, real data, dependencies, lock behavior, rollback plans, and post-deployment application health**.

### Reference documentation by version

When applying commands to a specific DBMS, consult the corresponding official documentation:

- **PostgreSQL Documentation:** *ALTER TABLE*, *Data Definition*, *Constraints*, *Explicit Locking*.
- **MySQL Reference Manual:** *ALTER TABLE Statement*, *InnoDB and Online DDL*, *Data Type Syntax*.
- **Microsoft Learn (Transact-SQL):** *ALTER TABLE*, *ALTER TABLE ... ALTER COLUMN*, *sp_rename*, *Default Constraints*.
- **Oracle Database SQL Language Reference:** *ALTER TABLE*, *Modifying Table Columns*, *Renaming Columns*.
- **SQLite Documentation:** *ALTER TABLE*, *Making Other Kinds of Table Schema Changes*, *CREATE TABLE*.
- **Flyway / Liquibase documentation:** versioned schema change management, migration history, and deployment workflows.

The commands in this lesson are learning examples. In real operations, **DBMS version, data types, table structure, row count, and dependencies** determine whether a command is valid and safe.
