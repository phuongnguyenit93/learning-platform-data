# CREATE SCHEMA, CREATE TABLE, and Object Organization in SQL

When building a relational database, we need to decide not only **which tables store the data**, but also **which object group each table belongs to**, **how tables reference one another**, **which rules must always hold**, and **who has permission to use them**. Two foundational Data Definition Language (DDL) statements are:

- `CREATE SCHEMA`: creates a **schema**, i.e., a namespace for organizing objects in database management systems that support it.
- `CREATE TABLE`: creates a **table**, defining columns, data types, keys, constraints, and certain storage attributes.

This lesson uses **PostgreSQL** as the primary DBMS for practical examples. The concepts of tables and namespaces also appear in SQL Server, Oracle, MySQL/MariaDB, and SQLite, but the meaning of the word "schema" and table creation syntax are **not completely uniform**. The comparison at the end helps you avoid confusion when switching DBMSs.

## 1. How do database, schema, table, and column differ?

In PostgreSQL, we can visualize it as follows:

~~~text
PostgreSQL Server
├── Database: ung_dung
│   ├── Schema: ban_hang
│   │   ├── Table: khach_hang
│   │   │   ├── Column: id
│   │   │   ├── Column: ho_ten
│   │   │   └── Column: email
│   │   ├── Table: san_pham
│   │   ├── Table: don_hang
│   │   └── View: v_don_hang
│   └── Schema: nhan_su
│       └── Table: nhan_vien
└── Database: bao_cao
    └── Schema: public
~~~

| Component | Role | Example |
|---|---|---|
| **Database** | Contains schemas and objects of a database | `ung_dung` |
| **Schema** | Namespace grouping related objects within a database | `ban_hang` |
| **Table** | Structure storing data in rows and columns | `ban_hang.khach_hang` |
| **Column** | Named attribute with a data type for each record | `email VARCHAR(255)` |
| **Row** | A record containing values corresponding to the columns | Customer An |
| **Constraint** | Rule that data must comply with | `PRIMARY KEY`, `CHECK` |
| **Index** | Structure supporting search, sorting, or constraint enforcement | Index on `email` |
| **View** | Named query that can be accessed like a logical table | `ban_hang.v_don_hang` |

**A PostgreSQL database can contain multiple schemas.** A schema is not a separate database and does not create an independent server or storage area on its own. Tables belonging to different schemas in the same database can be joined together, have cross-schema foreign keys, and participate in the same transaction when permissions allow.

### 1.1. Why not put all tables in a single schema?

When a system is small with only a few tables, grouping might seem unnecessary. However, as the system grows, there may be two tables with the same name `lich_su` serving two different departments:

~~~text
ban_hang.lich_su
nhan_su.lich_su
~~~

Grouping with schemas helps:

1. **Avoid name collisions** between data groups.
2. **Distinguish business domains** of tables without inferring them from short names.
3. **Manage permissions** for creating and accessing objects by namespace.
4. **Organize migrations, backups, administration, and documentation** more clearly.
5. **Define responsibilities** across development teams in a shared database.

A schema is only one part of security. Having access to a schema does not mean being able to view every table inside it. Separating schemas also does not automatically isolate data between applications the way separate databases, servers, or security policies do.

### 1.2. Two common meanings of the word "schema"

The term *schema* can refer to:

- **Schema in the data modeling sense**: the overall design consisting of tables, columns, keys, and relationships.
- **Schema in the SQL namespace sense**: a named object created with `CREATE SCHEMA` in DBMSs such as PostgreSQL.

When hearing "change the schema," you need to clarify whether the speaker means `ALTER TABLE` to modify structure or `CREATE/ALTER SCHEMA` to manage a namespace.

## 2. CREATE SCHEMA: creating a schema

### 2.1. Basic PostgreSQL syntax

~~~sql
CREATE SCHEMA ban_hang;
~~~

This statement creates a namespace named `ban_hang` inside the **currently connected database**. It does not create `khach_hang`, `don_hang`, or any data tables yet.

If you need to avoid an error when recreating an existing schema, PostgreSQL supports:

~~~sql
CREATE SCHEMA IF NOT EXISTS ban_hang;
~~~

`IF NOT EXISTS` means skipping the creation step if a schema with the same name already exists. It **does not check whether that schema has the right owner, permissions, or list of tables**. Therefore, in real-world systems, `IF NOT EXISTS` should not be treated as a complete migration mechanism.

### 2.2. Schema owner

A schema has an owner; you can specify the owning role at creation time if the role already exists and the executor has appropriate privileges:

~~~sql
-- Run only if the app_owner role already exists and the executor has appropriate privileges.
CREATE SCHEMA ban_hang AUTHORIZATION app_owner;
~~~

The schema owner has privileges to manage the schema according to PostgreSQL rules. However, **the owner of a schema and the owner of each individual table can be different roles**. Creating a table in a schema does not mean the table is always assigned to the role that owns the schema.

Normally, to create a schema, a role needs the appropriate `CREATE` privilege at the database level. To create tables inside a schema, a role needs the `CREATE` privilege on the schema (or equivalent administrative privileges).

### 2.3. The default `public` schema

In PostgreSQL, `public` usually already exists in a new database. A statement without a schema specified:

~~~sql
CREATE TABLE vi_du (
    id INTEGER PRIMARY KEY
);
~~~

will create the table in the target schema chosen by PostgreSQL via `search_path` and session privileges, which is **usually** `public` in a simple configuration. However, do not assume every machine sets `public` as the current schema.

Explicitly specifying the schema is clearer:

~~~sql
CREATE TABLE public.vi_du (
    id INTEGER PRIMARY KEY
);
~~~

### 2.4. Checking a schema

Using standard SQL metadata information:

~~~sql
SELECT schema_name
FROM information_schema.schemata
WHERE schema_name = 'ban_hang';
~~~

In the PostgreSQL command-line program `psql`, you can use:

~~~text
\dn
~~~

`\dn` is a `psql` meta-command, **not a SQL statement**; other SQL tools may not understand it. In graphical interfaces, look under Schemas beneath the connected database.

## 3. CREATE TABLE: declaring tables and columns

General structure:

~~~sql
CREATE TABLE ten_schema.ten_bang (
    ten_cot_1 kieu_du_lieu [rang_buoc_cot],
    ten_cot_2 kieu_du_lieu [rang_buoc_cot],
    ...
    [rang_buoc_muc_bang]
);
~~~

In PostgreSQL, create the customer table as follows:

~~~sql
CREATE TABLE ban_hang.khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    ngay_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Explanation:

| Definition | Meaning |
|---|---|
| `ban_hang.khach_hang` | Table named `khach_hang` belonging to schema `ban_hang` |
| `id BIGINT` | Large integer used as an identifier |
| `GENERATED ALWAYS AS IDENTITY` | PostgreSQL automatically assigns an identifier value on normal inserts |
| `PRIMARY KEY` | Unique and non-NULL ID |
| `ho_ten VARCHAR(100) NOT NULL` | Required name, maximum length of 100 characters |
| `email ... UNIQUE` | Required email, unique according to DBMS comparison rules |
| `TIMESTAMPTZ` | Timestamp with time zone semantics in PostgreSQL |
| `DEFAULT CURRENT_TIMESTAMP` | Uses the current transaction timestamp when the column is omitted |

`GENERATED ALWAYS AS IDENTITY` does not mean IDs must be strictly contiguous: a sequence can have gaps after errors or transaction rollbacks. PostgreSQL also has `GENERATED BY DEFAULT AS IDENTITY` and the legacy `SERIAL` declaration; they have different rules when users pass an explicit ID.

`CREATE TABLE` only creates the **structure**. A new table is usually empty; to add rows of data, you must use `INSERT` or another data loading method.

### 3.1. Inserting and reading data

~~~sql
INSERT INTO ban_hang.khach_hang (ho_ten, email)
VALUES
    ('An', 'an@example.test'),
    ('Bình', 'binh@example.test')
RETURNING id, ho_ten, email;
~~~

`RETURNING` is PostgreSQL syntax that returns the values of inserted rows, which is especially useful for auto-generated IDs. In a new test database, IDs might be 1 and 2; in other environments, do not guess IDs by sequence order.

~~~sql
SELECT id, ho_ten, email
FROM ban_hang.khach_hang
ORDER BY id;
~~~

Example output:

| id | ho_ten | email |
|---:|---|---|
| 1 | An | an@example.test |
| 2 | Bình | binh@example.test |

This is an illustrative result assuming IDs start at 1; the actual IDs returned by the server are the authoritative values.

### 3.2. Data types affect correctness

| Need | PostgreSQL type example | Meaning |
|---|---|---|
| Integer | `INTEGER`, `BIGINT` | Counts, numeric codes |
| Short bounded text | `VARCHAR(150)` | Names, codes, labels |
| Long text | `TEXT` | Descriptions, notes |
| Exact decimal | `NUMERIC(12,2)` | Prices and monetary amounts with exact precision |
| Date | `DATE` | Date only |
| Date and time | `TIMESTAMP`, `TIMESTAMPTZ` | Date and time with different semantics |
| Boolean | `BOOLEAN` | TRUE, FALSE, and NULL if the column allows it |

A field representing a monetary amount should not be stored as a `VARCHAR` string if arithmetic calculations, numeric comparisons, and non-negative constraints are needed. Before choosing `NUMERIC(12,2)`, you also need to understand the value range and currency unit of the business domain.

## 4. Defining constraints directly in CREATE TABLE

A table storing data needs to express at least the basic rules.

### 4.1. PRIMARY KEY, UNIQUE, NOT NULL, DEFAULT, and CHECK

~~~sql
CREATE TABLE ban_hang.san_pham (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    sku VARCHAR(40) NOT NULL,
    ten VARCHAR(150) NOT NULL,
    gia_niem_yet NUMERIC(12,2) NOT NULL,
    dang_ban BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_san_pham PRIMARY KEY (id),
    CONSTRAINT uq_san_pham_sku UNIQUE (sku),
    CONSTRAINT ck_san_pham_gia CHECK (gia_niem_yet >= 0)
);
~~~

How these constraints work:

- **`PRIMARY KEY`**: uniquely identifies each row; a table has only one PK constraint, though the key may consist of multiple columns.
- **`UNIQUE`**: guarantees uniqueness of a column or column combination according to DBMS rules. How multiple NULL values are handled differs across systems and configurations.
- **`NOT NULL`**: requires the column to have a value and not be NULL.
- **`DEFAULT`**: supplies a value when the column is omitted in an insert or when the DEFAULT keyword is used; it does not block an explicit NULL by itself.
- **`CHECK`**: requires the expression not to evaluate to FALSE; if a NULL value results in UNKNOWN, CHECK may still allow it, so `NOT NULL` is needed when a value is required.

Naming constraints like `pk_san_pham`, `uq_san_pham_sku`, and `ck_san_pham_gia` makes them easy to identify in error messages or migrations.

Testing invalid data:

~~~sql
-- Rejected due to CHECK violation: price cannot be negative.
INSERT INTO ban_hang.san_pham (sku, ten, gia_niem_yet)
VALUES ('LOI-01', 'Product with negative price', -1000);
~~~

A failed statement does not drop the table; the record is not inserted. If running inside an open PostgreSQL transaction, an error can put the transaction into an aborted state requiring a rollback before continuing.

### 4.2. Foreign keys express relationships

An order belongs to a customer. We create the `don_hang` table after `khach_hang`:

~~~sql
CREATE TABLE ban_hang.don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    ngay_dat TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'NEW',
    CONSTRAINT fk_don_hang_khach_hang
        FOREIGN KEY (khach_hang_id)
        REFERENCES ban_hang.khach_hang(id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_don_hang_trang_thai
        CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED'))
);
~~~

`FOREIGN KEY` ensures every `khach_hang_id` must point to a matching key in the customer table. Because of `NOT NULL`, every order must have a customer. `ON DELETE RESTRICT` prevents deleting a customer while referencing orders still exist.

**The table name in the `REFERENCES` clause should be schema-qualified** in scripts that need unambiguous scope:

~~~sql
REFERENCES ban_hang.khach_hang(id)
~~~

If you only write `REFERENCES khach_hang(id)`, PostgreSQL uses name-lookup rules and the object creation environment, which can cause confusion when tables share the same name across multiple schemas.

### 4.3. Composite primary keys and junction tables

An order can have multiple products, and a product can appear in multiple orders. We use `chi_tiet_don_hang`:

~~~sql
CREATE TABLE ban_hang.chi_tiet_don_hang (
    don_hang_id BIGINT NOT NULL,
    san_pham_id BIGINT NOT NULL,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12,2) NOT NULL CHECK (don_gia >= 0),
    CONSTRAINT pk_chi_tiet_don_hang
        PRIMARY KEY (don_hang_id, san_pham_id),
    CONSTRAINT fk_chi_tiet_don_hang_don
        FOREIGN KEY (don_hang_id)
        REFERENCES ban_hang.don_hang(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_chi_tiet_don_hang_san_pham
        FOREIGN KEY (san_pham_id)
        REFERENCES ban_hang.san_pham(id)
        ON DELETE RESTRICT
);
~~~

`PRIMARY KEY (don_hang_id, san_pham_id)` specifies that **the key pair must be unique**. Each individual column can repeat. This design fits when each product is consolidated into a single line item per order. If the business allows the same product to appear on multiple lines of one order, change how rows are identified accordingly.

`don_gia` stores the price at the time of sale. If you only looked up the product's current `gia_niem_yet`, the system could miscalculate totals for older orders.

### 4.4. Entity-relationship diagram among the tables

~~~mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : dat
    DON_HANG ||--o{ CHI_TIET_DON_HANG : chua
    SAN_PHAM ||--o{ CHI_TIET_DON_HANG : xuat_hien
    KHACH_HANG {
        bigint id PK
        varchar ho_ten
        varchar email UK
    }
    DON_HANG {
        bigint id PK
        bigint khach_hang_id FK
        timestamptz ngay_dat
    }
    SAN_PHAM {
        bigint id PK
        varchar sku UK
        numeric gia_niem_yet
    }
    CHI_TIET_DON_HANG {
        bigint don_hang_id PK,FK
        bigint san_pham_id PK,FK
        integer so_luong
        numeric don_gia
    }
~~~

A one-to-many relationship is represented by a foreign key on the **many side**. A many-to-many relationship between orders and products is split into two one-to-many relationships through the detail table.

## 5. Inserting and reading data across multiple tables in the same schema

Add products:

~~~sql
INSERT INTO ban_hang.san_pham (sku, ten, gia_niem_yet)
VALUES
    ('SQL-01', 'SQL Book', 120000),
    ('NOTE-02', 'Notebook', 30000)
RETURNING id, sku, ten;
~~~

Create an order for customer An without guessing IDs:

~~~sql
INSERT INTO ban_hang.don_hang (khach_hang_id)
SELECT id
FROM ban_hang.khach_hang
WHERE email = 'an@example.test'
RETURNING id, khach_hang_id, trang_thai;
~~~

Because `email` has `UNIQUE` and An exists in the sample data, this statement inserts one order. If no matching customer exists, `INSERT ... SELECT` may succeed with 0 rows inserted. Capture the **actual ID** from `RETURNING` for subsequent operations.

For example, assuming the statement just returned `id = 1` for the order and product SQL-01 also has `id = 1`, you can run:

~~~sql
-- Use the exact ID received from RETURNING; do not assume every database returns 1.
INSERT INTO ban_hang.chi_tiet_don_hang
    (don_hang_id, san_pham_id, so_luong, don_gia)
VALUES (1, 1, 2, 120000);
~~~

To eliminate ID assumptions in the example, you can use a query based on email and SKU in a test database containing only one order for An:

~~~sql
INSERT INTO ban_hang.chi_tiet_don_hang
    (don_hang_id, san_pham_id, so_luong, don_gia)
SELECT dh.id, sp.id, 2, 120000
FROM ban_hang.don_hang AS dh
JOIN ban_hang.khach_hang AS kh
    ON kh.id = dh.khach_hang_id
CROSS JOIN ban_hang.san_pham AS sp
WHERE kh.email = 'an@example.test'
  AND sp.sku = 'SQL-01';
~~~

**Choose only one of the two ways to insert the order detail**; if you run both to create the same key pair, the second statement will violate the composite PK. In a real system with many orders for the same customer, the second query could select multiple orders, so you need the exact newly created order ID or a business key that uniquely identifies the target order.

Query joining multiple tables:

~~~sql
SELECT
    dh.id AS ma_don,
    kh.ho_ten,
    sp.ten AS ten_san_pham,
    ct.so_luong,
    ct.don_gia,
    ct.so_luong * ct.don_gia AS thanh_tien
FROM ban_hang.don_hang AS dh
JOIN ban_hang.khach_hang AS kh
    ON kh.id = dh.khach_hang_id
JOIN ban_hang.chi_tiet_don_hang AS ct
    ON ct.don_hang_id = dh.id
JOIN ban_hang.san_pham AS sp
    ON sp.id = ct.san_pham_id
ORDER BY dh.id, sp.id;
~~~

The result has one row for SQL Book with quantity 2 and line total 240000 in the sample data. Qualified names like `ban_hang.don_hang` clearly specify which schema each object belongs to; foreign keys and `JOIN` conditions specify which rows relate to which.

## 6. Object creation order and dependencies

When creating a table with an FK, the referenced table must already exist and have a suitable key. A sensible order for the sales system is:

~~~text
CREATE SCHEMA ban_hang
         ↓
CREATE TABLE ban_hang.khach_hang
CREATE TABLE ban_hang.san_pham
         ↓
CREATE TABLE ban_hang.don_hang
         ↓
CREATE TABLE ban_hang.chi_tiet_don_hang
         ↓
CREATE INDEX / CREATE VIEW
         ↓
INSERT data / run queries
~~~

You can create multiple independent parent tables first and then child tables according to dependencies. If there is a circular relationship or when importing historical data, you sometimes need to create the tables first and add foreign keys later with `ALTER TABLE`.

Example syntax for adding an FK after table creation:

~~~sql
-- Syntax example only; do not run on the lesson's don_hang table
-- because the FK to khach_hang was already defined in CREATE TABLE.
ALTER TABLE ban_hang.don_hang
ADD CONSTRAINT fk_don_hang_khach_hang_moi
FOREIGN KEY (khach_hang_id)
REFERENCES ban_hang.khach_hang(id);
~~~

Adding a constraint to a table that already contains data can fail if existing rows violate it. You should not omit FKs just to make a table-creation script run; instead, understand dependencies and plan the DDL order.

## 7. Qualified names and search_path in PostgreSQL

### 7.1. Schema-qualified names and unqualified names

This statement explicitly specifies the table:

~~~sql
SELECT * FROM ban_hang.khach_hang;
~~~

Whereas the following only gives a short name:

~~~sql
SELECT * FROM khach_hang;
~~~

For short names, PostgreSQL uses `search_path` to resolve object names across configured schemas.

Check the current session:

~~~sql
SHOW search_path;
SELECT current_schema();
~~~

Try changing it for the connection session:

~~~sql
SET search_path TO ban_hang, public;

SELECT * FROM khach_hang;

RESET search_path;
~~~

When `ban_hang` is searched first, the name `khach_hang` normally resolves to `ban_hang.khach_hang` if the object exists and the role has the required privileges. Keep in mind that `search_path` can be set at multiple levels (role, database, session), so an unqualified SQL statement may behave differently across environments.

### 7.2. Table name collisions between two schemas

Suppose both exist:

~~~text
ban_hang.lich_su
nhan_su.lich_su
~~~

`SELECT * FROM lich_su` depends on which table `search_path` finds first. If you need to be certain you are reading sales history:

~~~sql
SELECT * FROM ban_hang.lich_su;
~~~

This is just a naming example; the statement will only run if the table `ban_hang.lich_su` has actually been created.

**Recommendation:** use fully qualified `schema.table` names in DDL, migration scripts, and queries that require clear scope. Short names are useful when an application has a consistent and tightly managed `search_path` policy.

### 7.3. Permission and safety notes for search_path

A schema on the search path might contain objects created by another role. If an untrusted role has `CREATE` privileges on a schema searched earlier, unqualified name resolution can be affected. PostgreSQL also uses name resolution rules for several object types besides tables.

For sensitive operations, high-privilege functions, or critical migrations, explicitly set `search_path` and control creation privileges in schemas appearing on the search path.

## 8. Organizing other objects alongside tables

A schema can contain tables, views, indexes, sequences, functions, procedures, types, and other objects according to DBMS rules. Each object type plays its own role.

### 8.1. VIEW: naming a query

~~~sql
CREATE VIEW ban_hang.v_don_hang AS
SELECT
    dh.id AS ma_don,
    kh.ho_ten,
    dh.ngay_dat,
    dh.trang_thai
FROM ban_hang.don_hang AS dh
JOIN ban_hang.khach_hang AS kh
    ON kh.id = dh.khach_hang_id;
~~~

Then query it:

~~~sql
SELECT *
FROM ban_hang.v_don_hang
ORDER BY ma_don;
~~~

A regular view stores a query definition; it **does not automatically create a persistent copy of the data** like a table built with `CREATE TABLE AS SELECT`. Access permissions and updatability through a view depend on the DBMS, the view definition, and related configuration.

### 8.2. INDEX: speeding up appropriate lookups

~~~sql
CREATE INDEX idx_don_hang_khach_hang_id
ON ban_hang.don_hang (khach_hang_id);
~~~

An index can be useful for finding orders by customer and joining on `khach_hang_id`. PostgreSQL creates indexes to enforce `PRIMARY KEY` and `UNIQUE`, but **does not automatically create an index for every referencing foreign key column**.

Indexes also increase write and storage overhead. When data volume grows, evaluate real queries using `EXPLAIN` or `EXPLAIN ANALYZE` rather than adding indexes indiscriminately.

### 8.3. Sequences and Identity columns

~~~sql
CREATE TABLE ban_hang.nhom_san_pham (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten VARCHAR(100) NOT NULL
);
~~~

In PostgreSQL, an identity column is backed by a sequence that dispenses numbers. IDs can have gaps and are neither a wall-clock timer nor an absolute business sequence number.

### 8.4. COMMENT helps document metadata

~~~sql
COMMENT ON SCHEMA ban_hang
IS 'Data supporting sales operations';

COMMENT ON TABLE ban_hang.don_hang
IS 'General information for a sales order';

COMMENT ON COLUMN ban_hang.don_hang.trang_thai
IS 'NEW: new; PAID: paid; CANCELLED: cancelled';
~~~

Comments help readers or tools understand purpose, but they do not replace `CHECK` or actual business validation.

## 9. Schema permissions and object permissions

In PostgreSQL, a role that wants to read a table in a schema typically needs at least:

- Permission to use the namespace, such as `USAGE ON SCHEMA`.
- `SELECT` permission on the table being read (or equivalent administrative privileges).

Assuming the role `bao_cao_reader` already exists:

~~~sql
GRANT USAGE ON SCHEMA ban_hang
TO bao_cao_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA ban_hang
TO bao_cao_reader;
~~~

| Privilege | Meaning |
|---|---|
| `USAGE ON SCHEMA` | Allows accessing/resolving objects in the schema when object-level privileges exist |
| `CREATE ON SCHEMA` | Allows creating objects in the schema under DBMS conditions |
| `SELECT ON TABLE` | Read table data |
| `INSERT/UPDATE/DELETE ON TABLE` | Insert, update, or delete data respectively |
| Owner | Administer objects one owns according to DBMS rules |

`USAGE` alone does not allow reading tables; `SELECT` on a table alone may also be insufficient without `USAGE` on the namespace. This separates responsibilities across user groups.

**Note:** `GRANT SELECT ON ALL TABLES IN SCHEMA` applies to tables existing at the time the grant is issued. To set default privileges for tables created in the future by a specific role, PostgreSQL provides `ALTER DEFAULT PRIVILEGES`:

~~~sql
-- Roles app_owner and bao_cao_reader must exist; appropriate privileges are required.
ALTER DEFAULT PRIVILEGES FOR ROLE app_owner
IN SCHEMA ban_hang
GRANT SELECT ON TABLES TO bao_cao_reader;
~~~

Default privileges are tied to the role creating the objects. If future migrations use a different role to create tables, the configuration above may not apply. Manage the table-creating role and new privileges as part of your deployment process.

## 10. Inspecting the list of tables, columns, and constraints

After running DDL, know how to inspect metadata rather than guessing from names.

### 10.1. Viewing tables in a schema

~~~sql
SELECT
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema = 'ban_hang'
ORDER BY table_name;
~~~

To view only base tables, excluding views:

~~~sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'ban_hang'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
~~~

Metadata may only display objects that the current role has permission to see.

### 10.2. Viewing column definitions

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'ban_hang'
  AND table_name = 'don_hang'
ORDER BY ordinal_position;
~~~

This reveals each column's data type, nullability, and default values reflected in metadata. To confirm foreign keys, inspect actual constraints via `information_schema.table_constraints`, `key_column_usage`, or PostgreSQL catalogs; a column name like `khach_hang_id` by itself does not prove an FK exists.

### 10.3. psql-specific commands

~~~text
\dn
\dt ban_hang.*
\d ban_hang.don_hang
\dv ban_hang.*
~~~

These commands respectively show schemas, tables, detailed table descriptions, and views. They work directly only in `psql` or environments supporting matching meta-commands; they are not standard SQL.

## 11. Common forms of CREATE TABLE

### 11.1. Standard CREATE TABLE

~~~sql
CREATE TABLE ban_hang.phan_loai (
    id INTEGER PRIMARY KEY,
    ten VARCHAR(100) NOT NULL
);
~~~

The table is created empty, with explicitly declared constraints. This is the basic way to create business tables.

### 11.2. CREATE TABLE AS SELECT

~~~sql
CREATE TABLE ban_hang.bao_cao_san_pham AS
SELECT sku, ten, gia_niem_yet
FROM ban_hang.san_pham
WHERE dang_ban = TRUE;
~~~

This creates a **new table containing data from the SELECT result at creation time**. Do not confuse it with a `VIEW`:

- The new table does not automatically update with the source table.
- PK, FK, UNIQUE, and indexes from the source table are **not automatically copied**.
- Columns and data types depend on the SELECT expressions.

If you only want the structure of a SELECT result without data rows:

~~~sql
CREATE TABLE ban_hang.bao_cao_san_pham_rong AS
SELECT sku, ten, gia_niem_yet
FROM ban_hang.san_pham
WHERE FALSE;
~~~

### 11.3. CREATE TABLE ... LIKE

~~~sql
CREATE TABLE ban_hang.san_pham_mau (
    LIKE ban_hang.san_pham
        INCLUDING DEFAULTS
        INCLUDING CONSTRAINTS
        INCLUDING IDENTITY
);
~~~

`LIKE` can copy many structural attributes according to `INCLUDING` options. Do not assume every constraint, index, identity, comment, and other behavior is copied by default. Check the exact list of options and the resulting definition.

### 11.4. Temporary tables (TEMP TABLE)

~~~sql
CREATE TEMP TABLE tam_ket_qua (
    id INTEGER,
    gia_tri NUMERIC(12,2)
);
~~~

In PostgreSQL, a temporary table exists at the session scope with `ON COMMIT` options affecting data/objects when a transaction ends. Temporary tables use a system-managed temporary schema; they do not belong to `ban_hang` just because you want to group them by business domain.

If a SQL tool opens a different connection, a temporary table from the previous session may not be visible.

### 11.5. IF NOT EXISTS with tables

~~~sql
CREATE TABLE IF NOT EXISTS ban_hang.cau_hinh (
    ma VARCHAR(50) PRIMARY KEY,
    gia_tri TEXT
);
~~~

If an object with the same name already exists, PostgreSQL can skip creating a new one. However, `IF NOT EXISTS` **does not verify whether the existing table matches the structure just written**. A proper migration must specify the column and constraint changes to perform.

## 12. Modifying tables after creation: ALTER TABLE

Systems evolve over time, so table structures may also need to change.

### 12.1. Adding a column

~~~sql
ALTER TABLE ban_hang.khach_hang
ADD COLUMN so_dien_thoai VARCHAR(20);
~~~

The new column allows NULL by default because there is no `NOT NULL`. Existing rows that do not yet have a phone number satisfy this condition.

If you need to make it required later, plan to update existing data before adding `NOT NULL` so the migration does not fail on existing NULL rows.

### 12.2. Adding CHECK later

~~~sql
ALTER TABLE ban_hang.khach_hang
ADD CONSTRAINT ck_khach_hang_email_khong_rong
CHECK (char_length(trim(email)) > 0);
~~~

If existing data violates the rule, PostgreSQL can reject adding the constraint. The condition above only ensures that the email has non-whitespace characters; it does not validate every rule of an email address.

### 12.3. Renaming a column or schema

~~~sql
-- Structural change example: do not run if you want to keep running queries using ho_ten.
ALTER TABLE ban_hang.khach_hang
RENAME COLUMN ho_ten TO ten_day_du;
~~~

Renaming a column means SQL statements outside the database referencing `ho_ten` must be updated. For a schema:

~~~sql
-- Syntax example; do not run on the lesson dataset.
ALTER SCHEMA ban_hang RENAME TO kinh_doanh;
~~~

Renaming a schema can break SQL that hardcodes the `ban_hang.` prefix in applications, migrations, or reports. When changing structure in production systems, manage versioning and compatibility carefully.

## 13. Transactions and DDL

In PostgreSQL, many DDL operations can run inside a transaction and be rolled back:

~~~sql
BEGIN;

CREATE SCHEMA thu_nghiem;
CREATE TABLE thu_nghiem.mau (
    id INTEGER PRIMARY KEY,
    ghi_chu TEXT
);

ROLLBACK;
~~~

After `ROLLBACK`, the schema and table created inside the transaction are no longer kept. This is useful when modifying multiple objects together and needing to undo everything if a problem occurs.

However, **not every DBMS rolls back DDL like PostgreSQL**. Some DDL statements in MySQL or Oracle can auto-commit or have different transaction semantics. Do not carry this assumption verbatim to other systems.

### 13.1. One failed statement does not mean all earlier statements failed

If the client has autocommit enabled and runs:

~~~sql
CREATE TABLE ban_hang.kiem_tra (
    id INTEGER PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0)
);

INSERT INTO ban_hang.kiem_tra (id, so_luong)
VALUES (1, -1);
~~~

The first statement may have already created the table; the second is rejected by `CHECK`. When inspecting actual state, examine each statement and open transaction. If both statements are in the same transaction and it is then rolled back, the new table can also be undone.

## 14. Dropping objects: DROP TABLE and DROP SCHEMA

### 14.1. Dropping a table

~~~sql
DROP TABLE ban_hang.kiem_tra;
~~~

`DROP TABLE` removes the table and its data if it succeeds. If dependent objects exist, PostgreSQL may block the operation or require an explicit choice.

### 14.2. Dropping a schema that contains objects

~~~sql
DROP SCHEMA ban_hang;
~~~

PostgreSQL defaults to restrictive handling (equivalent to `RESTRICT`). If the schema still contains tables or views, the statement raises an error.

~~~sql
DROP SCHEMA ban_hang RESTRICT;
~~~

This explicitly enforces dropping only when no dependent objects remain to prevent accidental removal.

### 14.3. Understand CASCADE before using it

~~~sql
-- Illustrative syntax: do not run on a schema containing data you want to keep.
DROP SCHEMA ban_hang CASCADE;
~~~

`CASCADE` drops objects contained in the schema along with dependent objects according to PostgreSQL rules, including some dependencies outside that schema. This is a broad operation; use it only after checking dependencies and ensuring an appropriate data retention plan.

### 14.4. Table teardown order

In a test database containing only this lesson's sample objects, with no external dependencies, you can clean up in child-table → parent-table order:

~~~sql
DROP VIEW IF EXISTS ban_hang.v_don_hang;
DROP TABLE IF EXISTS ban_hang.chi_tiet_don_hang;
DROP TABLE IF EXISTS ban_hang.don_hang;
DROP TABLE IF EXISTS ban_hang.san_pham_mau;
DROP TABLE IF EXISTS ban_hang.bao_cao_san_pham_rong;
DROP TABLE IF EXISTS ban_hang.bao_cao_san_pham;
DROP TABLE IF EXISTS ban_hang.nhom_san_pham;
DROP TABLE IF EXISTS ban_hang.phan_loai;
DROP TABLE IF EXISTS ban_hang.cau_hinh;
DROP TABLE IF EXISTS ban_hang.san_pham;
DROP TABLE IF EXISTS ban_hang.khach_hang;
DROP SCHEMA IF EXISTS ban_hang;
~~~

**Run this only in a fresh practice environment that you control.** If the schema has other tables or dependencies, the final step may fail because the schema is not empty; that is safer than using `CASCADE` indiscriminately.

## 15. Naming and grouping objects

A consistent convention makes structures easier to read:

| Object | Illustrative name |
|---|---|
| Schema | `ban_hang`, `nhan_su`, `bao_cao` |
| Table | `khach_hang`, `don_hang`, `san_pham` |
| Junction table | `chi_tiet_don_hang` |
| PK | `id` or a clear composite key |
| FK | `khach_hang_id`, `don_hang_id` |
| Unique constraint | `uq_san_pham_sku` |
| Foreign key constraint | `fk_don_hang_khach_hang` |
| Check constraint | `ck_san_pham_gia` |
| Index | `idx_don_hang_khach_hang_id` |
| View | `v_don_hang` |

This is a helpful convention, **not a mandatory SQL standard**. A project may use a different naming style, but it should remain consistent and easy to understand.

### 15.1. Unquoted identifiers and double-quoted identifiers

PostgreSQL folds unquoted identifiers to lowercase. For example:

~~~sql
CREATE TABLE ban_hang.ViDu (
    id INTEGER
);
~~~

creates a table whose actual name is `ban_hang.vidu`. Conversely:

~~~sql
CREATE TABLE ban_hang."ViDu" (
    id INTEGER
);
~~~

creates a case-sensitive name, which usually must be written exactly as `"ViDu"` when referenced.

Therefore, the most maintainable approach is **lowercase, snake_case, no spaces, and avoiding SQL keywords**. Double quotes for identifiers differ from single quotes for string literals:

~~~sql
-- Column name
SELECT "email" FROM ban_hang.khach_hang;

-- String literal
SELECT * FROM ban_hang.khach_hang
WHERE email = 'an@example.test';
~~~

### 15.2. When should you split schemas?

You can split by:

~~~text
ung_dung
├── ban_hang
│   ├── khach_hang
│   ├── don_hang
│   └── san_pham
├── nhan_su
│   ├── nhan_vien
│   └── phong_ban
└── bao_cao
    └── views for readers
~~~

The appropriate granularity depends on business domains, ownership, permissions, deployment needs, and how the database is used. Creating a separate schema for every single table can make management and permission assignment harder without a clear reason.

## 16. Differences across SQL DBMSs

### 16.1. Quick comparison

| DBMS | Meaning of CREATE SCHEMA | Common qualified table name |
|---|---|---|
| **PostgreSQL** | Creates a namespace inside the current database | `schema.table` |
| **SQL Server** | Creates an object namespace within a database | `schema.table` or `database.schema.table` |
| **MySQL/MariaDB** | `CREATE SCHEMA` is a synonym for `CREATE DATABASE` | `database.table` |
| **Oracle** | A schema is tied to the user owning objects, not an arbitrary namespace like PostgreSQL | `schema.table` |
| **SQLite** | No `CREATE SCHEMA` in the PostgreSQL sense; has `main`, `temp`, and attached databases | `database_alias.table` |

### 16.2. PostgreSQL

~~~sql
CREATE SCHEMA ban_hang;

CREATE TABLE ban_hang.khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten VARCHAR(100) NOT NULL
);
~~~

This is a namespace inside the currently connected database. Different schemas in the same database can use the same table names.

### 16.3. SQL Server

~~~sql
CREATE SCHEMA ban_hang;
GO

CREATE TABLE ban_hang.khach_hang (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    ten NVARCHAR(100) NOT NULL
);
GO
~~~

In SQL Server, `dbo` is a commonly seen schema. `GO` is a **batch separator for tools** like SSMS/sqlcmd, not a T-SQL statement sent directly to the database engine. Client libraries that do not understand `GO` typically need to send each batch separately. SQL Server supports multipart names such as `TenDatabase.ban_hang.khach_hang` subject to its own resolution and permission rules.

### 16.4. MySQL and MariaDB

~~~sql
-- CREATE SCHEMA is a synonym for CREATE DATABASE in MySQL.
CREATE SCHEMA ban_hang;

CREATE TABLE ban_hang.khach_hang (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    ten VARCHAR(100) NOT NULL
);
~~~

Here `ban_hang` is a **database**, not a subgroup of a database like in PostgreSQL. Auto-incrementing IDs use `AUTO_INCREMENT` rather than PostgreSQL's `GENERATED ALWAYS AS IDENTITY` syntax.

### 16.5. Oracle

In Oracle, a schema is tied to a **user**. A user owns the tables belonging to their schema. For example, when connected as an appropriate user:

~~~sql
CREATE TABLE khach_hang (
    id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten VARCHAR2(100) NOT NULL
);
~~~

Another user with access privileges can reference the table as `TEN_SCHEMA.KHACH_HANG`. Creating users/schemas is a separate administrative step. Oracle has `CREATE SCHEMA AUTHORIZATION ...` for executing a group of object-creation statements in an existing user's schema; it should not be understood as creating an arbitrary namespace like PostgreSQL.

Oracle also differs in data types, privilege management, and DDL commit semantics.

### 16.6. SQLite

SQLite does not have `CREATE SCHEMA` as a namespace like PostgreSQL. Within a database file:

~~~sql
CREATE TABLE khach_hang (
    id INTEGER PRIMARY KEY,
    ten TEXT NOT NULL
);
~~~

SQLite has `main`, `temp`, and can `ATTACH` additional database files:

~~~sql
ATTACH DATABASE 'ban_hang.db' AS ban_hang;

CREATE TABLE ban_hang.khach_hang (
    id INTEGER PRIMARY KEY,
    ten TEXT NOT NULL
);
~~~

Here `ban_hang` is the **alias of the attached database file**. Seeing the syntax `ban_hang.khach_hang` does not mean it shares PostgreSQL's schema semantics.

### 16.7. What to check when migrating DBMSs?

When porting DDL, check:

1. Does `CREATE SCHEMA` create a namespace or a database?
2. Which syntax does an auto-generated ID column use?
3. What components make up a fully qualified table name?
4. How are `CHECK`, `UNIQUE`, `FOREIGN KEY`, and NULL behaviors supported?
5. Can DDL run inside a transaction and be rolled back?
6. How do identifier quoting, case sensitivity, default schemas, and access privileges work?
7. Are `IF NOT EXISTS`, `CREATE TABLE AS`, and `LIKE` supported in the same way?

Do not copy a PostgreSQL script verbatim to SQL Server or MySQL by only swapping a few data type names.

## 17. Common errors when working with schemas and tables

| Situation | Common cause | Resolution |
|---|---|---|
| `schema "ban_hang" does not exist` | Schema not created yet or name typo | Check schemas and run `CREATE SCHEMA` when appropriate |
| `relation already exists` | Table/object with the same name already exists | Inspect current definition and use a proper migration |
| `permission denied for schema` | Role lacks required privileges on the namespace | Check `USAGE/CREATE` and owner |
| `permission denied for database` | Missing database-level privilege | Identify the operation and grant corresponding privilege |
| `relation does not exist` on short-name SELECT | Table is in another schema or `search_path` is not set appropriately | Use `schema.table` and check `SHOW search_path` |
| Cannot create FK | Referenced table/key does not exist yet or is incompatible | Create the parent table and key constraint first |
| INSERT violates `NOT NULL` | Passing NULL or omitting a required column with no default | Provide a valid value |
| INSERT violates `CHECK` | Value is outside the valid domain | Fix source data and verify business rules |
| `DROP SCHEMA` fails | Schema still has objects/dependencies | Check object list; clean up intentionally |
| Name `"ViDu"` not found via `vidu` | Quoted identifier is case-sensitive | Use standard lowercase naming or quote accurately |

A common pitfall is "just DROP the table and recreate it whenever there is an error." That can cause data loss and break dependencies. For tables in use, write clear migrations, verify existing data, and use `ALTER TABLE` when changes are needed.

## 18. Independent practice: creating a library schema

The exercises below run in a **PostgreSQL test database that does not yet have the `thu_vien_demo` schema**. Avoid running on production databases or someone else's schema.

### Exercise 1. Create a schema and two tables

Requirements:

- Create schema `thu_vien_demo`.
- Table `tac_gia` with an auto-incrementing ID, required name, and unique email.
- Table `sach` with an auto-incrementing ID, required title, optional publication year, and a foreign key to the author.
- One author can write many books; one book must reference one author.

~~~sql
CREATE SCHEMA thu_vien_demo;

CREATE TABLE thu_vien_demo.tac_gia (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE
);

CREATE TABLE thu_vien_demo.sach (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tac_gia_id BIGINT NOT NULL,
    ten VARCHAR(150) NOT NULL,
    nam_xuat_ban INTEGER,
    CONSTRAINT ck_sach_nam
        CHECK (nam_xuat_ban BETWEEN 1400 AND 2100),
    CONSTRAINT fk_sach_tac_gia
        FOREIGN KEY (tac_gia_id)
        REFERENCES thu_vien_demo.tac_gia(id)
        ON DELETE RESTRICT
);
~~~

`email` and `nam_xuat_ban` can be NULL under this design. The year range 1400–2100 is an **exercise-specific assumption**, not a rule applicable to every library.

### Exercise 2. Insert data using a key looked up from the parent table

~~~sql
INSERT INTO thu_vien_demo.tac_gia (ho_ten, email)
VALUES ('Author A', 'tacgiaa@example.test')
RETURNING id;

INSERT INTO thu_vien_demo.sach (tac_gia_id, ten, nam_xuat_ban)
SELECT id, 'Introduction to SQL', 2025
FROM thu_vien_demo.tac_gia
WHERE email = 'tacgiaa@example.test'
RETURNING id, tac_gia_id, ten;
~~~

No need to guess the author ID. Because `email` has `UNIQUE` and the author was inserted, the statement inserts one book. If no matching author exists, `INSERT ... SELECT` inserts 0 rows.

### Exercise 3. JOIN two tables using fully qualified names

~~~sql
SELECT
    s.ten AS ten_sach,
    tg.ho_ten AS tac_gia,
    s.nam_xuat_ban
FROM thu_vien_demo.sach AS s
JOIN thu_vien_demo.tac_gia AS tg
    ON tg.id = s.tac_gia_id
ORDER BY s.id;
~~~

Expected output:

| ten_sach | tac_gia | nam_xuat_ban |
|---|---|---:|
| Introduction to SQL | Author A | 2025 |

### Exercise 4. Test an invalid foreign key

~~~sql
-- Assume no author with id 999999 exists.
INSERT INTO thu_vien_demo.sach (tac_gia_id, ten, nam_xuat_ban)
VALUES (999999, 'Book without author', 2026);
~~~

The statement is rejected because it references a nonexistent author. Explain why `FOREIGN KEY` prevents "orphan" data, instead of removing the FK just to make the command run.

### Exercise 5. Inspect metadata

~~~sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'thu_vien_demo'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
~~~

Expected output includes `sach` and `tac_gia`. With `psql`, try:

~~~text
\d thu_vien_demo.sach
~~~

and observe the `fk_sach_tac_gia` constraint.

### Exercise 6. Clean up the practice schema in the proper order

Only in a self-managed test environment:

~~~sql
DROP TABLE thu_vien_demo.sach;
DROP TABLE thu_vien_demo.tac_gia;
DROP SCHEMA thu_vien_demo;
~~~

The child table `sach` is dropped first so no FK continues referencing the parent table. If other objects remain in the schema, the last command cannot drop the schema as empty under the exercise's assumptions.

## 19. Takeaways

When creating a new part of a system, ask these questions in order:

1. **Which database am I connected to?** Is this an environment where creating/modifying data is allowed?
2. **Which schema will the objects belong to?** Does that schema already exist with the right owner and privileges?
3. **What entity does each table represent?** Are the columns, data types, and default values appropriate?
4. **What is the table's primary key?** Are there other `UNIQUE` rules to enforce?
5. **How are the tables related?** Which tables are parent tables, child tables, and junction tables?
6. **Where should constraints be placed?** `NOT NULL`, `CHECK`, `FOREIGN KEY`, delete policies?
7. **Are names in queries schema-qualified?** Do they depend on `search_path`?
8. **Who is allowed to read, create, or modify tables?** Are schema-level and object-level privileges appropriate?
9. **How will the structure be upgraded and cleaned up?** Are there migrations, dependency ordering, and a data retention plan?

`CREATE SCHEMA` helps organize namespaces, while `CREATE TABLE` declares data structures. When used together with fully qualified names, appropriate data types, keys, constraints, and clear permissions, you build a SQL foundation that is readable, extensible, and well-controlled.
