# Inspecting Tables, Columns, and Constraints with INFORMATION_SCHEMA

When working with an existing database, we frequently need to answer questions such as:

- Which **schemas** and **tables** exist in the database?
- Which **columns** does the `customer` table have, what are their data types, and which columns allow `NULL`?
- Which column is the **primary key (`PRIMARY KEY`)** or belongs to a **UNIQUE** constraint?
- Which table and column does a **foreign key (`FOREIGN KEY`)** reference?
- Which **CHECK** rules are currently enforced?
- Does a table or column exist before running an administrative operation or migration?

You do not need to read all the business data to find those answers. Many relational database management systems provide **`INFORMATION_SCHEMA`**: a collection of *system views* for querying **metadata** with SQL.

This lesson explains how to read and join the core `INFORMATION_SCHEMA` views to inspect **tables, columns, and constraints**. Practical examples use PostgreSQL; differences with MySQL, SQL Server, Oracle, and SQLite are clarified in later sections.

## 1. What is INFORMATION_SCHEMA?

**Metadata** is "data describing data." For instance, table names, column names, data types, nullability, and foreign key names are metadata, whereas customer names, emails, and order amounts are business data.

`INFORMATION_SCHEMA` is part of the standard SQL model, exposing descriptive information about database objects as tables/views queryable with `SELECT`.

Example:

```sql
SELECT table_schema, table_name, table_type
FROM information_schema.tables
ORDER BY table_schema, table_name;
```

This query reads the **list of tables and views**, not the contents of any rows stored inside those tables.

### 1.1. Conceptual layers

```mermaid
flowchart TB
    A["Database / Catalog"]
    B["Schema"]
    C["Table customer"]
    D["Columns customer_id, email, full_name"]
    E["Constraints PRIMARY KEY, UNIQUE, CHECK"]
    F["Table purchase_order"]
    G["Foreign key to customer"]

    A --> B
    B --> C
    B --> F
    C --> D
    C --> E
    F --> G
    G -. "References" .-> C
    H["INFORMATION_SCHEMA"] -. "Describes metadata" .-> B
    H -. "Describes metadata" .-> C
    H -. "Describes metadata" .-> D
    H -. "Describes metadata" .-> E
    H -. "Describes metadata" .-> G
```

In general:

| Concept | Role |
| --- | --- |
| **Catalog** | Scope of a collection of schemas recognized by the DBMS; in many DBMSs tied to a database, though organization varies. |
| **Schema** | Namespace containing tables, views, and related objects. |
| **Table** | Data structure organized into rows and columns. |
| **Column** | Table attribute with a name, ordinal position, data type, and rules. |
| **Constraint** | Rule preserving data validity: primary keys, foreign keys, uniqueness, check conditions. |
| **INFORMATION_SCHEMA** | Interface for querying metadata via SQL, usually reflecting objects visible to the current account. |

In PostgreSQL, `information_schema` is a **built-in schema** housing these metadata views. You can query it with qualified names such as `information_schema.columns`.

### 1.2. Why use INFORMATION_SCHEMA?

Main advantages:

1. **Easy discovery:** metadata can be read with familiar `SELECT` syntax.
2. **Relatively standardized:** many metadata view and column names come from the SQL standard.
3. **Convenient for tooling:** useful for schema inspection, documentation, migration preconditions, or displaying data structures.
4. **Respects authorization:** many views only expose objects the user has permission to access or view metadata for.

However, "standardized" **does not mean every DBMS implements it identically**. Some DBMSs omit certain views, add custom extension columns, or expose richer metadata through internal system catalogs.

## 2. Essential INFORMATION_SCHEMA views

The following views are particularly useful:

| View | Used to inspect |
| --- | --- |
| `information_schema.schemata` | Schemas visible within the current catalog/database scope. |
| `information_schema.tables` | Tables and views, along with schema, name, and type. |
| `information_schema.columns` | Columns: position, data type, `NULL` allowance, default value, and other attributes. |
| `information_schema.table_constraints` | Table-level constraints such as `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and `CHECK`. |
| `information_schema.key_column_usage` | Columns participating in key constraints, including column position within the key. |
| `information_schema.constraint_column_usage` | Columns referenced or used by constraints; check semantics per constraint type and DBMS. |
| `information_schema.referential_constraints` | Foreign key referential rules such as `UPDATE_RULE` and `DELETE_RULE`. |
| `information_schema.check_constraints` | Condition expressions of `CHECK` constraints. |
| `information_schema.views` | View metadata, such as the view definition when permitted. |

**No single view contains all information.** To determine which columns make up a foreign key and which key they reference, you normally **JOIN** multiple metadata views on constraint identifiers.

Many views share columns such as:

```text
table_catalog
table_schema
table_name

constraint_catalog
constraint_schema
constraint_name
```

These identify objects unambiguously because two different schemas can contain tables with the same name. When joining metadata, match on all identifying key columns rather than joining only on `table_name` or `constraint_name`.

## 3. Creating a sample schema for practice

The statements in this section target **PostgreSQL**. If you do not have permission to create schemas, replace `catalog_demo` with an assigned schema and adjust object names accordingly.

We create schema `catalog_demo` with two tables:

- `customer`: customers, with a primary key, unique email, and status constraint.
- `purchase_order`: orders, with a primary key, unique order number, non-negative total amount, and a foreign key to customers.

```sql
CREATE SCHEMA catalog_demo;

CREATE TABLE catalog_demo.customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',

    CONSTRAINT pk_customer
        PRIMARY KEY (customer_id),
    CONSTRAINT uq_customer_email
        UNIQUE (email),
    CONSTRAINT ck_customer_status
        CHECK (status IN ('ACTIVE', 'INACTIVE'))
);

CREATE TABLE catalog_demo.purchase_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(32) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_purchase_order
        PRIMARY KEY (order_id),
    CONSTRAINT uq_purchase_order_number
        UNIQUE (order_number),
    CONSTRAINT ck_purchase_order_total
        CHECK (total_amount >= 0),
    CONSTRAINT fk_purchase_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES catalog_demo.customer (customer_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);
```

This lesson focuses on **structure inspection**, so no `INSERT` records are needed. Immediately after the two `CREATE TABLE` commands, metadata about tables and constraints is ready to query.

Entity-relationship diagram:

```mermaid
erDiagram
    customer ||--o{ purchase_order : "has"
    customer {
        BIGINT customer_id PK
        VARCHAR full_name
        VARCHAR email UK
        VARCHAR status
    }
    purchase_order {
        BIGINT order_id PK
        BIGINT customer_id FK
        VARCHAR order_number UK
        NUMERIC total_amount
        TIMESTAMPTZ placed_at
    }
```

Each customer can have many orders. Each order references one customer via `purchase_order.customer_id`.

> All statements in the following sections only **read metadata**; they do not create, modify, or delete data. In the practice example, the schema/table creation above is a separate setup step.

## 4. Inspecting schemas with INFORMATION_SCHEMA.SCHEMATA

To list visible schemas:

```sql
SELECT
    catalog_name,
    schema_name,
    schema_owner
FROM information_schema.schemata
ORDER BY schema_name;
```

To focus only on the sample schema:

```sql
SELECT
    catalog_name,
    schema_name,
    schema_owner
FROM information_schema.schemata
WHERE schema_name = 'catalog_demo';
```

In PostgreSQL, the second query typically returns one row with `schema_name = 'catalog_demo'` if the schema was created and the session has sufficient privileges to see it.

**Distinction:** a **schema** is not necessarily a standalone **database**. In PostgreSQL, one database can hold multiple schemas, such as `public` and `catalog_demo`. `catalog_name` indicates the catalog/database the metadata belongs to as exposed by the DBMS.

When a tool reports "schema not found," verify the **connected database/catalog**, account, and permissions before concluding the schema does not exist.

## 5. Listing tables with INFORMATION_SCHEMA.TABLES

### 5.1. Listing tables in a schema

```sql
SELECT
    table_catalog,
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema = 'catalog_demo'
ORDER BY table_name;
```

Expected content:

| table_schema | table_name | table_type |
| --- | --- | --- |
| catalog_demo | customer | BASE TABLE |
| catalog_demo | purchase_order | BASE TABLE |

`table_type` describes the object type. In many DBMSs, common values are:

- `BASE TABLE`: a regular data table.
- `VIEW`: a view, i.e., a predefined logical query result.

Other types can appear depending on DBMS and version. Do not assume only these two values exist in every system.

### 5.2. Finding base tables only

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'catalog_demo'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

This helps when documenting data-storing tables while excluding views. If a tool also needs views, omit the `table_type` filter or query the matching type.

### 5.3. Checking whether a table exists

In PostgreSQL and DBMSs supporting `EXISTS` with similar syntax:

```sql
SELECT EXISTS (
    SELECT 1
    FROM information_schema.tables
    WHERE table_schema = 'catalog_demo'
      AND table_name = 'customer'
      AND table_type = 'BASE TABLE'
) AS customer_visible;
```

Returns `TRUE` if the metadata view contains a matching row. The column alias `customer_visible` is chosen deliberately: **the result reflects metadata visibility for the current account**, not a global guarantee that the object does not exist elsewhere.

### 5.4. Searching tables by name prefix

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'catalog_demo'
  AND table_name LIKE 'purchase%'
ORDER BY table_name;
```

When filtering by name, remember that case folding, identifier quoting, and string comparison rules differ across DBMSs. For instance, in PostgreSQL, objects created with unquoted names are stored in lowercase in the catalog.

## 6. Inspecting columns with INFORMATION_SCHEMA.COLUMNS

This is the most frequently used view when inspecting a "table definition."

```sql
SELECT
    ordinal_position,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'catalog_demo'
  AND table_name = 'customer'
ORDER BY ordinal_position;
```

Column meanings:

| Metadata | Meaning |
| --- | --- |
| `ordinal_position` | Declared position of the column in the table, starting at 1. |
| `column_name` | Column name. |
| `data_type` | Data type presented via the metadata interface. |
| `is_nullable` | `YES` or `NO`: whether the column can hold `NULL` according to metadata. |
| `column_default` | Default expression exposed by the DBMS, if any; formatting varies across DBMSs. |

For `customer`, the columns appear in order:

| ordinal_position | column_name | is_nullable |
| ---: | --- | --- |
| 1 | customer_id | NO |
| 2 | full_name | NO |
| 3 | email | NO |
| 4 | status | NO |

In this example all columns disallow `NULL`; `customer_id` is an identity/primary key, and the remaining columns are declared `NOT NULL`.

### 6.1. Checking string lengths and numeric precision

To display more detailed data type information:

```sql
SELECT
    table_name,
    column_name,
    data_type,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'catalog_demo'
ORDER BY table_name, ordinal_position;
```

Examples:

- `full_name VARCHAR(100)`: `character_maximum_length` is `100`.
- `email VARCHAR(255)`: `character_maximum_length` is `255`.
- `total_amount NUMERIC(12, 2)`: `numeric_precision` is `12` and `numeric_scale` is `2`.
- Fields not applicable to a given type normally return `NULL` in metadata.

**Never rely on `data_type` alone to reconstruct a full column DDL statement.** Parameterized types, enums, domains, arrays, identity/generated columns, or DBMS-specific types may require extra metadata columns or native catalogs.

### 6.2. Checking columns with default values

```sql
SELECT
    column_name,
    column_default
FROM information_schema.columns
WHERE table_schema = 'catalog_demo'
  AND table_name = 'customer'
ORDER BY ordinal_position;
```

For example, `status` has a default expression corresponding to `'ACTIVE'`. How a DBMS formats literals, type casts, or functions in `column_default` may differ from the original DDL statement.

**Distinguish two meanings of `NULL`:**

- `columns.column_default IS NULL`: metadata reports no default expression for that column.
- `NULL` inside a data row: that record has no defined value in that column.

These are two different layers of information. A column having no default does not mean all rows in that column are `NULL`.

### 6.3. Identifying identity columns in PostgreSQL

PostgreSQL can expose additional metadata for identity columns:

```sql
SELECT
    column_name,
    data_type,
    is_identity,
    identity_generation
FROM information_schema.columns
WHERE table_schema = 'catalog_demo'
  AND table_name = 'customer'
ORDER BY ordinal_position;
```

For `customer_id BIGINT GENERATED ALWAYS AS IDENTITY`, `is_identity` is expected to be `YES` and `identity_generation` is `ALWAYS`.

Depending on column type and DBMS version, identity/auto-increment properties may live in different metadata columns. Do not infer "auto-incrementing" solely from `column_default`.

### 6.4. Checking whether a column appears in metadata

```sql
SELECT EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_schema = 'catalog_demo'
      AND table_name = 'purchase_order'
      AND column_name = 'total_amount'
) AS total_amount_visible;
```

This check is handy in schema inspection tools or migration preconditions. However, do not rely on a standalone check and blindly run DDL afterward while ignoring **race conditions**: another session might modify the structure between the check and the DDL statement.

## 7. Inspecting table constraints

A constraint is a rule the DBMS enforces to protect data validity. For our sample tables:

- `PRIMARY KEY`: primary key uniquely identifying each row.
- `UNIQUE`: values or tuples must be unique per DBMS rules.
- `FOREIGN KEY`: values must reference a valid key in the referenced table.
- `CHECK`: data must satisfy the declared predicate under SQL's three-valued logic.

### 7.1. Constraint list: TABLE_CONSTRAINTS

```sql
SELECT
    table_schema,
    table_name,
    constraint_name,
    constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'catalog_demo'
ORDER BY table_name, constraint_type, constraint_name;
```

Expected rows include:

| table_name | constraint_name | constraint_type |
| --- | --- | --- |
| customer | pk_customer | PRIMARY KEY |
| customer | uq_customer_email | UNIQUE |
| customer | ck_customer_status | CHECK |
| purchase_order | pk_purchase_order | PRIMARY KEY |
| purchase_order | uq_purchase_order_number | UNIQUE |
| purchase_order | fk_purchase_order_customer | FOREIGN KEY |
| purchase_order | ck_purchase_order_total | CHECK |

Exact ordering in output follows `ORDER BY` and the DBMS's string collation rules.

### 7.2. TABLE_CONSTRAINTS does not list all columns

`table_constraints` primarily tells you **which constraints exist on which table and of what type**. To see which columns belong to a primary key, UNIQUE, or foreign key, join with `key_column_usage`.

For `NOT NULL`, the clearest portable check is `information_schema.columns.is_nullable`. Do not assume every `NOT NULL` constraint appears as its own separate row alongside `PRIMARY KEY` in `table_constraints` across every DBMS and version.

## 8. Inspecting primary key and UNIQUE columns

### 8.1. What is KEY_COLUMN_USAGE?

`information_schema.key_column_usage` commonly contains:

| Metadata | Meaning |
| --- | --- |
| `constraint_catalog`, `constraint_schema`, `constraint_name` | Constraint identifier. |
| `table_catalog`, `table_schema`, `table_name` | Table owning the constrained column. |
| `column_name` | Column participating in the key constraint. |
| `ordinal_position` | Position of the column within the key constraint. |
| `position_in_unique_constraint` | For foreign keys: position of the matching column in the referenced unique key, when populated by the DBMS. |

A **two-column** primary key produces two metadata rows in `key_column_usage`. Therefore always read `ordinal_position`, not just column names.

### 8.2. Listing PRIMARY KEY and UNIQUE columns

```sql
SELECT
    tc.table_schema,
    tc.table_name,
    tc.constraint_name,
    tc.constraint_type,
    kcu.column_name,
    kcu.ordinal_position
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
    ON kcu.constraint_catalog = tc.constraint_catalog
   AND kcu.constraint_schema = tc.constraint_schema
   AND kcu.constraint_name = tc.constraint_name
   AND kcu.table_catalog = tc.table_catalog
   AND kcu.table_schema = tc.table_schema
   AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'catalog_demo'
  AND tc.constraint_type IN ('PRIMARY KEY', 'UNIQUE')
ORDER BY
    tc.table_name,
    tc.constraint_type,
    tc.constraint_name,
    kcu.ordinal_position;
```

Output shows:

- `customer.pk_customer` consists of `customer_id`.
- `customer.uq_customer_email` consists of `email`.
- `purchase_order.pk_purchase_order` consists of `order_id`.
- `purchase_order.uq_purchase_order_number` consists of `order_number`.

**Why join on so many identifier columns?** Constraint names are not guaranteed to be globally unique across an entire database in every DBMS and scope. Joining solely on `constraint_name` can mismatch constraints from different tables or schemas. Using full catalog/schema/constraint name and owning table keeps the query accurate and readable.

### 8.3. Getting only the primary key of one table

```sql
SELECT
    kcu.column_name,
    kcu.ordinal_position
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
    ON kcu.constraint_catalog = tc.constraint_catalog
   AND kcu.constraint_schema = tc.constraint_schema
   AND kcu.constraint_name = tc.constraint_name
   AND kcu.table_catalog = tc.table_catalog
   AND kcu.table_schema = tc.table_schema
   AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'catalog_demo'
  AND tc.table_name = 'purchase_order'
  AND tc.constraint_type = 'PRIMARY KEY'
ORDER BY kcu.ordinal_position;
```

Expected result returns one key column: `order_id`.

If a table uses a composite primary key, such as `(region_code, account_no)`, the query returns **two rows in exact key order**. That order is vital when constructing composite keys or analyzing corresponding foreign keys.

## 9. Inspecting foreign keys and referenced tables

A foreign key has two sides:

- **Referencing side (child table):** `purchase_order`, column `customer_id`.
- **Referenced side (parent table):** `customer`, column `customer_id`.

Beyond table and column names, you may need to inspect delete/update behavior on the parent key, such as `ON DELETE RESTRICT` or `ON UPDATE CASCADE`.

### 9.1. Views to combine

- `table_constraints` identifies `FOREIGN KEY`.
- `key_column_usage` provides the child table's column(s) in the constraint.
- `referential_constraints` identifies the referenced unique constraint name and update/delete rules.
- `key_column_usage` for the parent key identifies the matching column(s) on the parent table.

A PostgreSQL query joining all four relationships:

```sql
SELECT
    fk.table_schema AS child_schema,
    fk.table_name AS child_table,
    fk.constraint_name AS fk_name,
    fk_col.column_name AS child_column,
    parent_col.table_schema AS parent_schema,
    parent_col.table_name AS parent_table,
    parent_col.column_name AS parent_column,
    rc.update_rule,
    rc.delete_rule
FROM information_schema.table_constraints AS fk
JOIN information_schema.key_column_usage AS fk_col
    ON fk_col.constraint_catalog = fk.constraint_catalog
   AND fk_col.constraint_schema = fk.constraint_schema
   AND fk_col.constraint_name = fk.constraint_name
   AND fk_col.table_catalog = fk.table_catalog
   AND fk_col.table_schema = fk.table_schema
   AND fk_col.table_name = fk.table_name
JOIN information_schema.referential_constraints AS rc
    ON rc.constraint_catalog = fk.constraint_catalog
   AND rc.constraint_schema = fk.constraint_schema
   AND rc.constraint_name = fk.constraint_name
JOIN information_schema.key_column_usage AS parent_col
    ON parent_col.constraint_catalog = rc.unique_constraint_catalog
   AND parent_col.constraint_schema = rc.unique_constraint_schema
   AND parent_col.constraint_name = rc.unique_constraint_name
   AND parent_col.ordinal_position = fk_col.position_in_unique_constraint
WHERE fk.constraint_type = 'FOREIGN KEY'
  AND fk.table_schema = 'catalog_demo'
ORDER BY
    fk.table_name,
    fk.constraint_name,
    fk_col.ordinal_position;
```

For our sample, a matching row looks like:

| child_table | child_column | parent_table | parent_column | update_rule | delete_rule |
| --- | --- | --- | --- | --- | --- |
| purchase_order | customer_id | customer | customer_id | CASCADE | RESTRICT |

`update_rule` and `delete_rule` display the declared actions; DBMSs can also report values like `NO ACTION`, `SET NULL`, or `SET DEFAULT` depending on supported features and syntax.

**Key point:** `position_in_unique_constraint` pairs **each child column with its exact corresponding parent column** when a foreign key spans multiple columns. Joining child and parent solely on constraint names without matching column position would multiply rows or mispair columns.

### 9.2. Reading delete and update rules

Given:

```sql
FOREIGN KEY (customer_id)
    REFERENCES catalog_demo.customer (customer_id)
    ON UPDATE CASCADE
    ON DELETE RESTRICT
```

Meaning:

- `ON UPDATE CASCADE`: when a referenced key value in the parent table updates validly, the DBMS updates the matching foreign key values in the child table.
- `ON DELETE RESTRICT`: forbids deleting a parent row while matching referencing child rows exist.

Common rules include `CASCADE`, `RESTRICT`, `NO ACTION`, `SET NULL`, and `SET DEFAULT`. Exact behavior, constraint checking timing, and deferrability vary across DBMSs.

### 9.3. Why not simply JOIN with CONSTRAINT_COLUMN_USAGE?

`constraint_column_usage` is useful for seeing columns used by a constraint. However, for multi-column foreign keys, directly joining **all child columns** in `key_column_usage` with **all referenced columns** in `constraint_column_usage` solely by constraint name produces a **Cartesian product of columns**, corrupting the pairings.

For composite foreign keys, you need the **positional alignment** in `key_column_usage` or DBMS-specific foreign-key metadata. Section 9.1's query shows how to rely on `position_in_unique_constraint` in PostgreSQL.

## 10. Inspecting CHECK constraints

`CHECK` constraints ensure data satisfies an expression, such as non-negative amounts or statuses within an allowed set.

`information_schema.check_constraints` provides `check_clause`, the condition expression exposed by the DBMS.

```sql
SELECT
    tc.table_schema,
    tc.table_name,
    tc.constraint_name,
    cc.check_clause
FROM information_schema.table_constraints AS tc
JOIN information_schema.check_constraints AS cc
    ON cc.constraint_catalog = tc.constraint_catalog
   AND cc.constraint_schema = tc.constraint_schema
   AND cc.constraint_name = tc.constraint_name
WHERE tc.table_schema = 'catalog_demo'
  AND tc.constraint_type = 'CHECK'
ORDER BY tc.table_name, tc.constraint_name;
```

For our sample data, the constraints to observe are:

- `ck_customer_status`: checks `status IN ('ACTIVE', 'INACTIVE')`.
- `ck_purchase_order_total`: checks `total_amount >= 0`.

How the DBMS formats the expression may add parentheses or type casts. Never compare `check_clause` verbatim as a raw string against the original DDL statement, because identical expressions can be normalized differently.

**Note on `CHECK` and `NULL`:** In SQL, `CHECK` normally rejects only `FALSE`; `UNKNOWN` resulting from `NULL` is accepted. If a value is required, add `NOT NULL` alongside `CHECK`.

For example, `purchase_order` declares both `total_amount NUMERIC(12, 2) NOT NULL` and `CHECK (total_amount >= 0)` to block both `NULL` and negative numbers.

## 11. Composite keys: why does column order matter so much?

Consider an extended PostgreSQL example:

```sql
CREATE TABLE catalog_demo.region_account (
    region_code CHAR(2) NOT NULL,
    account_no INTEGER NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    CONSTRAINT pk_region_account
        PRIMARY KEY (region_code, account_no)
);

CREATE TABLE catalog_demo.account_invoice (
    invoice_no BIGINT PRIMARY KEY,
    region_code CHAR(2) NOT NULL,
    account_no INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    CONSTRAINT fk_invoice_account
        FOREIGN KEY (region_code, account_no)
        REFERENCES catalog_demo.region_account (region_code, account_no)
);
```

The primary key has **two columns**:

```text
(region_code, account_no)
      1           2
```

The foreign key likewise has two columns aligned by position. The pairs must be:

| Child column | Position in FK | Parent column |
| --- | ---: | --- |
| account_invoice.region_code | 1 | region_account.region_code |
| account_invoice.account_no | 2 | region_account.account_no |

Re-running the query from Section 9.1 adds rows for `fk_invoice_account`. The essential part is matching `fk_col.position_in_unique_constraint` with `parent_col.ordinal_position`. Without that join condition, the result would incorrectly produce:

```text
region_code -> region_code
region_code -> account_no   (wrong)
account_no  -> region_code  (wrong)
account_no  -> account_no
```

In many introspection tasks, "reading all column names" is not enough; you must **preserve column order and exact column pairings** of each constraint.

## 12. Combining TABLES and COLUMNS to document a schema

A common task is exporting a table/column catalog for a schema. Join `tables` with `columns` on full catalog, schema, and table names:

```sql
SELECT
    t.table_schema,
    t.table_name,
    t.table_type,
    c.ordinal_position,
    c.column_name,
    c.data_type,
    c.is_nullable,
    c.column_default
FROM information_schema.tables AS t
JOIN information_schema.columns AS c
    ON c.table_catalog = t.table_catalog
   AND c.table_schema = t.table_schema
   AND c.table_name = t.table_name
WHERE t.table_schema = 'catalog_demo'
  AND t.table_type = 'BASE TABLE'
ORDER BY
    t.table_name,
    c.ordinal_position;
```

This yields **one row per column** alongside its owning table. It serves as the basis for:

- Building data dictionary tables.
- Generating technical documentation or table specification sheets.
- Detecting nullable columns or missing default rules.
- Producing schema-diff reports between two environments after normalizing and comparing metadata appropriately.

When joining constraints as well, remember the **one table – many columns – many constraints** multiplicity: joining everything at once easily **multiplies rows**. Query each metadata group separately and assemble them in the reporting layer by object key.

## 13. Mapping UNIQUE constraints to individual columns

Suppose you want to answer "is email declared unique?" Read `UNIQUE` constraints and their columns specifically:

```sql
SELECT
    tc.table_name,
    tc.constraint_name,
    kcu.column_name
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
    ON kcu.constraint_catalog = tc.constraint_catalog
   AND kcu.constraint_schema = tc.constraint_schema
   AND kcu.constraint_name = tc.constraint_name
   AND kcu.table_catalog = tc.table_catalog
   AND kcu.table_schema = tc.table_schema
   AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'catalog_demo'
  AND tc.table_name = 'customer'
  AND tc.constraint_type = 'UNIQUE'
ORDER BY tc.constraint_name, kcu.ordinal_position;
```

The matching result is `uq_customer_email` on column `email`.

If a UNIQUE constraint spans multiple columns, such as `UNIQUE (tenant_id, external_id)`, each column gets its own metadata row. Do not misread that as "each column individually is unique"; **only the combination of columns** is constrained to be unique.

Also distinguish:

- **UNIQUE constraint**: data integrity rule, queryable via `table_constraints`.
- **Unique index**: an index structure that may be created independently depending on the DBMS. Not every unique index appears as a UNIQUE constraint in `INFORMATION_SCHEMA`.

To inventory **all indexes**, query each DBMS's native index metadata, not just `table_constraints`.

## 14. FAQ: Does INFORMATION_SCHEMA tell you everything?

No. `INFORMATION_SCHEMA` is a standardized interface for a large portion of metadata, yet many critical details are **DBMS-specific**.

| Need | Does INFORMATION_SCHEMA fit? | When more is needed |
| --- | --- | --- |
| List tables and views | Yes, usually via `tables` | Native catalogs if special object types are needed |
| Read column list and types | Yes, via `columns` | Domains, enums, arrays, collations, or custom attributes |
| Identify primary/foreign keys | Yes, by joining constraint views | Native metadata for full engine-specific details |
| Inspect CHECK expressions | Yes, if the DBMS exposes `check_constraints` | Native catalogs for status/extra properties |
| Exact row count statistics | Not its primary purpose | `COUNT(*)` on the table or engine stats (often approximate) |
| Data size on disk | Usually no | DBMS-specific functions/catalogs |
| Complete index details | Not fully normalized in the views above | DBMS catalog/index metadata |
| Triggers, partitions, tablespaces, comments, fine-grained grants | May be missing or inconsistent | Native system views and official docs |
| Exact original DDL to recreate a table | Not guaranteed | DBMS schema/DDL dump tools |

For example, in **PostgreSQL**, to list indexes:

```sql
-- PostgreSQL-specific: not INFORMATION_SCHEMA
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'catalog_demo'
ORDER BY tablename, indexname;
```

`pg_catalog` is PostgreSQL's system catalog and contains details not exposed through `INFORMATION_SCHEMA`. The `psql` client also provides convenience commands like `\d catalog_demo.customer`, though `\d` is a **psql command**, not standard SQL.

## 15. Differences across PostgreSQL, MySQL, SQL Server, and other DBMSs

### 15.1. PostgreSQL

- `information_schema` provides many SQL-standard views and is widely used for common metadata.
- PostgreSQL also has `pg_catalog` for detailed inspection: indexes, types, triggers, partitions, comments, constraints, and engine-specific objects.
- The schema defaults to `public` when tables are created without a schema and `search_path` points there; other schemas may apply depending on configuration.
- Rows in `information_schema` depend on privileges and object visibility.
- Table creation and constraint query examples in this lesson use PostgreSQL.

### 15.2. MySQL

MySQL exposes an `INFORMATION_SCHEMA` metadata database with views such as `SCHEMATA`, `TABLES`, `COLUMNS`, `TABLE_CONSTRAINTS`, `KEY_COLUMN_USAGE`, and `REFERENTIAL_CONSTRAINTS`.

Differences:

- In MySQL, **schema** and **database** are treated nearly interchangeably when naming table namespaces.
- `TABLE_SCHEMA` is normally the database name.
- Dedicated metadata views exist, such as `INFORMATION_SCHEMA.STATISTICS` for indexes.
- Extension columns like `COLUMN_TYPE` and `EXTRA` are helpful for inspecting exact types and `AUTO_INCREMENT`.
- CHECK constraint implementation and enforcement depend on MySQL version; do not assume older versions enforce CHECK like modern MySQL.

MySQL example filtering columns by database:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    column_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'shop_db'
ORDER BY table_name, ordinal_position;
```

`column_type` here is a MySQL-specific metadata column, **not a portable column across all DBMSs**.

### 15.3. Microsoft SQL Server

SQL Server supports a set of `INFORMATION_SCHEMA` views such as `TABLES`, `COLUMNS`, and `TABLE_CONSTRAINTS`. However, SQL Server documentation and admin tools generally prefer **catalog views** in the `sys` schema when fuller metadata is needed.

Examples of engine-specific views:

```sql
-- SQL Server-specific
SELECT name, object_id
FROM sys.tables;

SELECT name, object_id
FROM sys.foreign_keys;
```

Do not treat SQL Server's `INFORMATION_SCHEMA` views as reflecting **every feature and property** of SQL Server objects. Pay attention to the common `dbo` schema and the distinction between schema name and database name.

### 15.4. Oracle Database

Oracle uses **data dictionary views** such as:

```text
USER_TABLES
ALL_TABLES
ALL_TAB_COLUMNS
ALL_CONSTRAINTS
ALL_CONS_COLUMNS
DBA_TABLES
```

`USER_*`, `ALL_*`, and `DBA_*` differ in privilege scope and visible objects. Oracle does not provide the same `INFORMATION_SCHEMA` interface as PostgreSQL/MySQL such that the queries in this lesson can be copied verbatim.

### 15.5. SQLite

SQLite **does not have a PostgreSQL-style `INFORMATION_SCHEMA` view set**. Metadata is normally queried via `sqlite_schema` and `PRAGMA` commands:

```sql
-- SQLite: table names and original SQL definitions
SELECT name, type, sql
FROM sqlite_schema
WHERE type IN ('table', 'view')
ORDER BY name;

-- SQLite: column details
PRAGMA table_info('customer');

-- SQLite: foreign key details
PRAGMA foreign_key_list('purchase_order');
```

`PRAGMA table_info` omits certain column kinds such as generated or hidden columns; `PRAGMA table_xinfo` reveals them when needed.

### 15.6. Quick comparison table

| DBMS | Standard INFORMATION_SCHEMA lookup | Common specialized metadata |
| --- | --- | --- |
| PostgreSQL | Yes | `pg_catalog`, catalog functions, `psql` |
| MySQL | Yes | Extended tables/columns in `INFORMATION_SCHEMA`, other system metadata |
| SQL Server | Yes, but does not cover every feature | `sys.tables`, `sys.columns`, `sys.foreign_keys`, `sys.indexes` |
| Oracle Database | Does not use the same INFORMATION_SCHEMA views as the examples above | `USER_*`, `ALL_*`, `DBA_*` |
| SQLite | No | `sqlite_schema`, `PRAGMA` |

When building multi-DBMS tooling, build an abstraction layer for common needs and add per-driver/engine handlers for specialized metadata.

## 16. Common mistakes when querying metadata

### 16.1. Filtering only by table name and forgetting schema

```sql
-- Ambiguous if multiple schemas have a table with the same name:
SELECT *
FROM information_schema.columns
WHERE table_name = 'customer';
```

This query can return columns from several `customer` tables across different schemas.

Clearer version:

```sql
SELECT
    table_schema,
    table_name,
    column_name
FROM information_schema.columns
WHERE table_schema = 'catalog_demo'
  AND table_name = 'customer'
ORDER BY ordinal_position;
```

### 16.2. Joining solely on constraint_name

Two objects can share identical constraint names in different scopes. Joining only on name while omitting catalog, schema, and table can mismatch rows.

Use the **full identifiers provided by the views** according to each constraint type's semantics; for multi-column foreign keys, also match column positions.

### 16.3. Concluding a table does not exist just because it is missing from results

Metadata can be filtered by privileges. Verify:

- Are you connected to the right database/catalog?
- Is the schema name exact?
- Does the account have permission to see the object?
- Is the object a table, view, or another type?
- Was the object created with quoted identifiers and special casing?

An empty result from `INFORMATION_SCHEMA` means "no object found **via this view in the current context**"; it does not prove the object does not exist anywhere on the server.

### 16.4. Confusing `is_nullable` with a CHECK constraint

`is_nullable = 'NO'` tells you metadata marks the column as disallowing `NULL`. Meanwhile, `CHECK` describes a conditional expression. Do not treat `NOT NULL` and `CHECK` expressions as identical constraint rows in `table_constraints`.

### 16.5. Assuming ordinal_position is a permanent column ID

`ordinal_position` indicates the **current position** of a column in metadata. It is useful for displaying columns in declared order, but it is not a stable long-term key for columns. Schema alterations can affect column order or existence depending on the DBMS.

### 16.6. Treating INFORMATION_SCHEMA output as raw original DDL

Metadata returns DBMS-normalized representations; `column_default` and `check_clause` may format expressions differently from the original statement. To export schemas for full recreation, use an engine-appropriate dump/schema-export tool.

### 16.7. Interpolating metadata table names directly into dynamic SQL

Reading table names from `information_schema.tables` **does not automatically make SQL string concatenation safe**. If generating dynamic statements from object names, quote identifiers properly using your driver/DBMS rules and validate against allowed object names. Bind parameters work for **values**, not directly as identifier syntax in most SQL drivers.

Example metadata filter where bind parameters work:

```sql
-- The ? placeholder is a common illustration in JDBC.
SELECT table_name
FROM information_schema.tables
WHERE table_schema = ?
  AND table_type = 'BASE TABLE';
```

The schema value can be passed as a bind parameter, whereas a table name used in `SELECT ... FROM ten_bang` must be handled as an identifier with appropriate API/quoting.

## 17. Practice: exploring the entire sample schema

Execute the schema setup in Section 3, then complete each task below.

### Exercise 1. List all tables in the schema

```sql
SELECT table_name, table_type
FROM information_schema.tables
WHERE table_schema = 'catalog_demo'
ORDER BY table_name;
```

**Expected:** `customer` and `purchase_order` as `BASE TABLE`. If you also ran the composite-key section in Section 11, `region_account` and `account_invoice` appear as well.

### Exercise 2. Find columns declared NOT NULL

```sql
SELECT table_name, column_name
FROM information_schema.columns
WHERE table_schema = 'catalog_demo'
  AND is_nullable = 'NO'
ORDER BY table_name, ordinal_position;
```

**Meaning:** lists columns that metadata reports as disallowing `NULL`, including primary keys and columns with non-null rules.

### Exercise 3. Identify the primary key of purchase_order

```sql
SELECT kcu.column_name
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
    ON kcu.constraint_catalog = tc.constraint_catalog
   AND kcu.constraint_schema = tc.constraint_schema
   AND kcu.constraint_name = tc.constraint_name
   AND kcu.table_catalog = tc.table_catalog
   AND kcu.table_schema = tc.table_schema
   AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'catalog_demo'
  AND tc.table_name = 'purchase_order'
  AND tc.constraint_type = 'PRIMARY KEY'
ORDER BY kcu.ordinal_position;
```

**Expected:** `order_id`.

### Exercise 4. List foreign key names in the schema

```sql
SELECT
    table_name,
    constraint_name
FROM information_schema.table_constraints
WHERE table_schema = 'catalog_demo'
  AND constraint_type = 'FOREIGN KEY'
ORDER BY table_name, constraint_name;
```

**Expected after Section 3:** `fk_purchase_order_customer` on `purchase_order`. If you also created Section 11's tables, `fk_invoice_account` also appears.

### Exercise 5. Find the CHECK constraint related to total_amount

```sql
SELECT
    tc.constraint_name,
    cc.check_clause
FROM information_schema.table_constraints AS tc
JOIN information_schema.check_constraints AS cc
    ON cc.constraint_catalog = tc.constraint_catalog
   AND cc.constraint_schema = tc.constraint_schema
   AND cc.constraint_name = tc.constraint_name
WHERE tc.table_schema = 'catalog_demo'
  AND tc.table_name = 'purchase_order'
  AND tc.constraint_type = 'CHECK'
ORDER BY tc.constraint_name;
```

**Expected:** one constraint named `ck_purchase_order_total` with a condition corresponding to `total_amount >= 0`.

### Exercise 6. Detect UNIQUE constraints on a column

**Requirement:** write a query listing the `UNIQUE` constraint name and participating column(s) on `customer`.

**Solution:** use the query in Section 13. The expected result is `uq_customer_email` on column `email`.

### Exercise 7. Verify composite key column order

After running the DDL in Section 11, use the `PRIMARY KEY` query from Section 8.2 filtered by `table_name = 'region_account'`.

**Expected result to verify:**

| ordinal_position | column_name |
| ---: | --- |
| 1 | region_code |
| 2 | account_no |

Then apply the `FOREIGN KEY` query from Section 9.1 for `fk_invoice_account` and observe the two matching child/parent column pairs.

## 18. Quick reference query patterns

| What you want to know | Main view(s) | Conditions / notes |
| --- | --- | --- |
| Which schemas exist? | `schemata` | Check catalog and privileges |
| Which tables are in a schema? | `tables` | `WHERE table_schema = ...` |
| Only regular physical tables? | `tables` | `table_type = 'BASE TABLE'` |
| Which columns does a table have? | `columns` | Filter `table_schema` + `table_name`; sort by `ordinal_position` |
| Can a column be `NULL`? | `columns` | Read `is_nullable` |
| Does a column have a default? | `columns` | Read `column_default` |
| Which constraints exist on a table? | `table_constraints` | Filter schema/table |
| Which columns belong to PK/UNIQUE? | `table_constraints` + `key_column_usage` | Preserve `ordinal_position` |
| Which column does an FK reference? | `table_constraints` + `key_column_usage` + `referential_constraints` and parent key | Match full identifiers and column positions |
| How does an FK handle delete/update? | `referential_constraints` | Check `delete_rule`, `update_rule` |
| What does a CHECK constraint check? | `table_constraints` + `check_constraints` | Read `check_clause` |
| Indexes, triggers, and engine-specific details? | DBMS native metadata | PostgreSQL `pg_catalog`, SQL Server `sys`, etc. |

When inspecting an unfamiliar SQL system's structure, an effective workflow is starting with **`schemata` → `tables` → `columns`**, and only then diving into **`table_constraints`**, **`key_column_usage`**, **`referential_constraints`**, and **`check_constraints`**. Always specify the exact catalog/schema, preserve composite key column ordering, and distinguish **information visible through metadata** from **the DBMS's complete internal state**. This approach lets you explore schemas systematically without reading business data from every table.
