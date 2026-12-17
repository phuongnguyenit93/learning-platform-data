# System Catalogs and Inspecting Database Structure

You have just inherited a database without complete documentation. Before writing queries, you need to know **which tables exist, what columns each table holds, which keys link the tables, which indexes exist, and where a view pulls its data from**. How do you find those answers without manually opening every table or guessing from column names?

Database management systems (DBMSs) maintain **metadata**—data describing the structure, objects, and certain operational properties of the database itself. This information is exposed through the **system catalog**, **metadata views**, and structure-inspection tools.

In the **Schema Objects** chapter of the **DATABASE_FUNDAMENTALS** module, we learn how to use metadata to understand relational schemas, inspect keys and integrity constraints, support SQL development, normalization, application integration, and database change management. The focus is on **querying accurately and interpreting what metadata can—and cannot—tell us**.

**After this lesson, learners can:**

1. Distinguish business data from metadata, system catalogs, and `information_schema`.
2. Look up schemas, tables, views, columns, data types, and `NULL` allowability.
3. Identify primary keys, unique keys, foreign keys, indexes, and view definitions.
4. Recognize key differences across PostgreSQL, MySQL, SQLite, and SQL Server.
5. Use metadata to verify migrations, investigate query errors, and document schemas without mistaking metadata for live business data or a complete security mechanism.

In-depth examples use **PostgreSQL** and a dedicated practice schema. Queries against `information_schema` are widely applicable, yet metadata table names, columns, visibility scope, and feature coverage are **not identical across DBMSs**.

## 1. How Do Business Data and Metadata Differ?

Suppose an `orders` table contains order 1001 for customer 42. That is **business data**: it describes a transaction.

Meanwhile, the following statements are **metadata**:

- The database contains a table named `orders`.
- The table has a `BIGINT` column `order_id` and a `BIGINT` column `customer_id`.
- `order_id` is the primary key; `customer_id` is a foreign key referencing `customers.customer_id`.
- `ordered_at` is a timestamp column that cannot be `NULL`.
- There is an index on `(customer_id, ordered_at)`.
- There is a view `v_order_lines` combining data from `orders`, `order_items`, and `products`.

| Question type | Where should you look? | Example |
| --- | --- | --- |
| “Which customer owns order 1001?” | **Business data table** | `SELECT customer_id FROM orders WHERE order_id = 1001`. |
| “What columns does `orders` have?” | **Column metadata** | `information_schema.columns`. |
| “What is the primary key of `orders`?” | **Constraint metadata** | `information_schema.table_constraints` and `key_column_usage`. |
| “Which table does `orders` reference?” | **Foreign key catalog** | PostgreSQL `pg_constraint` or equivalent metadata view. |
| “Which indexes exist on `orders`?” | **Index catalog** | PostgreSQL `pg_indexes`. |
| “What is the view's definition?” | **View metadata** | `information_schema.views` or `pg_get_viewdef`. |
| “How many actual rows are in `orders`?” | **Data query or statistics** | `SELECT COUNT(*)`; catalog stats are usually estimates. |

**Important distinction:** metadata describes **structure and partial administrative state**. It does not explain all business semantics: a column named `status` does not by itself tell you what every status code means, who is allowed to change it, or how long history must be retained.

## 2. How Is the System Catalog Organized?

A DBMS needs to track which objects exist and what depends on what. It stores details on tables, columns, types, constraints, views, indexes, functions, privileges, and other objects in its own internal manner.

PostgreSQL exposes two useful sets of interfaces:

- **`information_schema`:** a set of metadata views built around the SQL standard, suited for portable basic structure-inspection queries.
- **`pg_catalog`:** PostgreSQL-specific system tables/views and functions, exposing richer details about objects, constraint definitions, indexes, materialized views, partitions, and product-specific features.

```mermaid
flowchart TD
    A["DDL: CREATE / ALTER / DROP"] --> B["Schema objects and DBMS metadata"]
    B --> C["information_schema: SQL-oriented metadata interface"]
    B --> D["pg_catalog: PostgreSQL catalog"]
    C --> E["Structure inspection queries"]
    D --> E
    E --> F["Documentation, migrations, apps, verification"]
    G["DML: INSERT / UPDATE / DELETE"] --> H["Business data inside tables"]
    H --> I["SELECT: data and reporting"]
```

The diagram separates **structural changes via DDL** from **data row changes via DML**. Catalogs can also hold operational attributes/estimates updated outside DDL; the diagram is a conceptual illustration, not a detailed depiction of internal catalog logging and management.

### 2.1. Database, schema, and object names

In PostgreSQL, a **database** can contain multiple **schemas**; a schema is a namespace for objects like tables and views. Example:

```text
Database: training_db
  └─ Schema: training_store
       ├─ customers
       ├─ products
       ├─ orders
       ├─ order_items
       └─ v_order_lines
```

Two schemas can both contain a table named `orders`:

```text
training_store.orders
archive.orders
```

Therefore, when reading metadata, **filtering only by `table_name = 'orders'` may not be enough**; you must verify the right database and schema. In PostgreSQL, connections target one specific database; qualified names usually take the form `schema.object`, rather than always `database.schema.object` as in some other DBMSs.

### 2.2. Search path and unqualified names

PostgreSQL uses `search_path` to locate objects when a statement omits a schema prefix:

```sql
SELECT current_database(), current_schema(), current_user;
SHOW search_path;
```

If you write `SELECT * FROM orders`, which table is read depends on which schema is resolved along the search path. To be certain we inspect this lesson's exact objects, hands-on queries use **`training_store.orders`**.

**Never assume the default schema is always `public`** or that two sessions share the same `search_path`. Schema names, databases, users, and privileges can differ across development, staging, and production.

## 3. Illustrative Schema: Naming Before Querying

This example is designed to include tables, primary keys, foreign keys, composite keys, check constraints, indexes, and a view.

**Run the DDL and sample data only in a practice database.** `CREATE SCHEMA`/`CREATE TABLE` creates real database objects; never run them against production just to test.

### 3.1. Create the schema and four tables

```sql
CREATE SCHEMA training_store;

CREATE TABLE training_store.customers (
    customer_id BIGINT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(254),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email)
);

CREATE TABLE training_store.products (
    product_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    product_name VARCHAR(160) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku UNIQUE (sku),
    CONSTRAINT ck_products_price CHECK (current_price >= 0)
);

CREATE TABLE training_store.orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES training_store.customers(customer_id),
    CONSTRAINT ck_orders_status
        CHECK (status IN ('draft', 'confirmed', 'cancelled'))
);

CREATE TABLE training_store.order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id)
        REFERENCES training_store.orders(order_id),
    CONSTRAINT fk_items_product
        FOREIGN KEY (product_id)
        REFERENCES training_store.products(product_id),
    CONSTRAINT ck_items_line_no CHECK (line_no > 0),
    CONSTRAINT ck_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_items_price CHECK (unit_price >= 0)
);
```

An order can contain many line items; the pair `(order_id, line_no)` identifies a line item. Each line points to a product. `unit_price` is the **line transaction price**, whereas `products.current_price` is the current catalog price. These constraints align with relational modeling, keys, normalization, and SQL fundamentals in this module.

### 3.2. Add an index, a view, and a comment

```sql
CREATE INDEX idx_orders_customer_time
ON training_store.orders(customer_id, ordered_at DESC);

CREATE VIEW training_store.v_order_lines AS
SELECT
    o.order_id,
    o.customer_id,
    o.ordered_at,
    oi.line_no,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price
FROM training_store.orders AS o
JOIN training_store.order_items AS oi
    ON oi.order_id = o.order_id
JOIN training_store.products AS p
    ON p.product_id = oi.product_id;

COMMENT ON COLUMN training_store.order_items.unit_price
IS 'Giá được ghi nhận trên từng dòng đơn tại thời điểm bán';
```

`idx_orders_customer_time` is an index supporting queries by customer and time, **not** a foreign key. `v_order_lines` is an ordinary view encapsulating joins; it does not persist its own durable copy of results.

### 3.3. A bit of sample data to illustrate semantics

```sql
INSERT INTO training_store.customers
    (customer_id, full_name, email)
VALUES (42, 'Lan', 'lan@example.test');

INSERT INTO training_store.products
    (product_id, sku, product_name, current_price)
VALUES (7, 'BOOK-DB01', 'CSDL căn bản', 120000.00);

INSERT INTO training_store.orders
    (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 42, TIMESTAMPTZ '2026-12-10 09:00:00+07', 'confirmed');

INSERT INTO training_store.order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (1001, 1, 7, 2, 120000.00);
```

Subsequent **metadata** lookup queries rely primarily on **DDL**, and do not require these `INSERT` statements to discover table names, columns, keys, or views. The `INSERT`s simply help illustrate the difference between structure and data.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : includes
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
    CUSTOMERS {
        bigint customer_id PK
        string full_name
        string email UK
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz ordered_at
        string status
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        decimal current_price
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
```

## 4. information_schema: Inspecting Structure via the SQL Interface

`information_schema` is a group of SQL-standard-oriented metadata views. It is especially helpful for basic questions: **which schemas exist, which tables/views are exposed, what columns exist, and what constraints apply**.

Do not assume every view or column in `information_schema` is complete and identical across all DBMSs. Non-standard features, vendor-specific objects, and permission-based visibility rules can make results differ.

### 4.1. Listing visible schemas

```sql
SELECT schema_name
FROM information_schema.schemata
WHERE schema_name = 'training_store';
```

If the schema was created and the connected user has metadata visibility, the result returns one row `training_store`. If the query returns zero rows, **that alone does not prove the schema does not exist**: you might be connected to the wrong database, lack visibility permissions, or be on a different DBMS.

### 4.2. Listing tables and views in a schema

```sql
SELECT
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema = 'training_store'
ORDER BY table_name;
```

In PostgreSQL, with the sample DDL and sufficient privileges, expected objects are:

| table_schema | table_name | table_type |
| --- | --- | --- |
| training_store | customers | BASE TABLE |
| training_store | order_items | BASE TABLE |
| training_store | orders | BASE TABLE |
| training_store | products | BASE TABLE |
| training_store | v_order_lines | VIEW |

`table_type` distinguishes **base tables** from **ordinary views** in this interface. Objects like **materialized views**, partitioned tables, foreign tables, or extension objects may appear differently or require product-specific catalogs.

To list only tables:

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'training_store'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

### 4.3. Why filter by schema too?

Suppose an `archive` schema also contains an `orders` table. The query:

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'orders';
```

can return multiple rows. Filtering by `table_name` without `table_schema` can lead you to inspect the wrong structure or generate SQL against the wrong object.

**Good habit:** verify `current_database()`, target schema, object name, and permissions before drawing conclusions.

## 5. Looking Up Columns, Data Types, Nullability, and DEFAULTs

This is one of the most useful introspection queries:

```sql
SELECT
    ordinal_position,
    column_name,
    data_type,
    is_nullable,
    column_default,
    character_maximum_length,
    numeric_precision,
    numeric_scale
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

Abbreviated example output:

| Position | Column | Metadata type | Nullable |
| ---: | --- | --- | --- |
| 1 | order_id | bigint | NO |
| 2 | customer_id | bigint | NO |
| 3 | ordered_at | timestamp with time zone | NO |
| 4 | status | character varying | NO |

`ordinal_position` is the **column definition order in the metadata interface**, not data row order. `is_nullable = 'NO'` indicates the column forbids `NULL` per visible metadata; it does not prove all values in the column are **business-valid**.

### 5.1. Reading column metadata fields

| Metadata field | Main meaning | Caution |
| --- | --- | --- |
| `column_name` | Attribute name on the table/view. | Watch casing and quoted identifiers depending on DBMS. |
| `ordinal_position` | Column position in reported structure. | Does not identify rows; avoid selecting columns by ordinal position when a durable contract is needed. |
| `data_type` | Data type description in the metadata view. | May say `USER-DEFINED` or a generic form lacking full custom type details. |
| `is_nullable` | Whether the column allows `NULL` per metadata. | Does not replace inspecting `CHECK` constraints and table rules. |
| `column_default` | Default expression if declared. | Does not mean existing rows or all writes actually used that expression. |
| `character_maximum_length` | Maximum length when applicable to the type. | Can be `NULL` for inapplicable types. |
| `numeric_precision`, `numeric_scale` | Precision and scale where applicable. | Numeric syntax and actual ranges depend on the DBMS. |

### 5.2. Custom types and generated columns

In PostgreSQL, to inspect the **underlying catalog type name**, include `udt_schema` and `udt_name`:

```sql
SELECT
    column_name, data_type, udt_schema, udt_name,
    is_identity, is_generated
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

Columns like `is_identity` and `is_generated` exist in modern PostgreSQL versions, yet do not assume every DBMS reports identity/generated columns identically. For `ENUM`, `DOMAIN`, `ARRAY`, or user-defined types, `data_type` alone may not suffice to reconstruct exact DDL.

**Do not infer `order_id` auto-increments** merely because it is an integer primary key. In this example, IDs are supplied explicitly; a primary key **does not generate values automatically** unless an identity, sequence, default, or equivalent mechanism is defined.

### 5.3. Why not run SELECT * on a table to guess its structure?

`SELECT * FROM training_store.orders` returns **data rows**, which may be huge, sensitive, or empty; it does not clearly show `NOT NULL`, foreign keys, default expressions, indexes, or dependencies.

`information_schema.columns` inspects structure **without reading actual order rows**. That is a better choice when writing documentation, auditing privileges, or exploring databases with sensitive data.

## 6. Inspecting Primary Keys, UNIQUE, and Other Constraints

In relational schemas, **keys and constraints** express many assumptions about data validity. Looking at column names alone is not enough to know which columns form keys.

### 6.1. Listing table constraints

```sql
SELECT
    table_schema,
    table_name,
    constraint_name,
    constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'training_store'
ORDER BY table_name, constraint_type, constraint_name;
```

With the sample DDL, you will see names such as:

| Table | Constraint | Type |
| --- | --- | --- |
| customers | pk_customers | PRIMARY KEY |
| customers | uq_customers_email | UNIQUE |
| products | pk_products | PRIMARY KEY |
| products | uq_products_sku | UNIQUE |
| products | ck_products_price | CHECK |
| orders | pk_orders | PRIMARY KEY |
| orders | fk_orders_customer | FOREIGN KEY |
| orders | ck_orders_status | CHECK |
| order_items | pk_order_items | PRIMARY KEY |
| order_items | fk_items_order | FOREIGN KEY |
| order_items | fk_items_product | FOREIGN KEY |

This table is an **illustrative excerpt**; it does not list every `CHECK` on `order_items` or additional DBMS-generated/represented constraints. Run the actual query to see the full list in your environment.

### 6.2. Identifying columns of PRIMARY KEY and UNIQUE constraints

```sql
SELECT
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
 AND kcu.table_schema = tc.table_schema
 AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'training_store'
  AND tc.constraint_type IN ('PRIMARY KEY', 'UNIQUE')
ORDER BY
    tc.table_name,
    tc.constraint_name,
    kcu.ordinal_position;
```

Notable point: `order_items` has a **composite primary key** of two columns:

```text
pk_order_items:
  1. order_id
  2. line_no
```

`ordinal_position` in `key_column_usage` describes **the column's position within the key constraint**, not row order in the table. Never treat `line_no` alone as a global line-item identifier; per the DDL, it is meaningful only together with `order_id`.

### 6.3. CHECK constraints can hold expressions

`information_schema.check_constraints` exposes check expressions where supported by the DBMS:

```sql
SELECT
    cc.constraint_schema,
    cc.constraint_name,
    cc.check_clause
FROM information_schema.check_constraints AS cc
WHERE cc.constraint_schema = 'training_store'
ORDER BY cc.constraint_name;
```

For example, `ck_orders_status` restricts `status` to three codes. Yet `CHECK` does not tell you whether an order may transition from `confirmed` back to `draft`, who is authorized to change status, or whether a confirmed order must have at least one line item.

**Warning:** `NOT NULL` may be surfaced through column metadata or another catalog mechanism; never rely solely on `table_constraints` to conclude a column allows `NULL`.

## 7. Inspecting Foreign Keys and Reference Directions

Foreign keys are where metadata reveals the **relational graph actually enforced by the DBMS**.

In our sample schema:

```text
orders.customer_id              → customers.customer_id
order_items.order_id            → orders.order_id
order_items.product_id          → products.product_id
```

To generate an ER diagram automatically, you need **child table, FK columns, parent table, referenced columns**, and for composite keys, **the exact column pairing order**.

### 7.1. Reading standard metadata views

Relevant views include:

- `information_schema.table_constraints`: finds `FOREIGN KEY` constraints.
- `information_schema.key_column_usage`: finds columns on the constrained side.
- `information_schema.referential_constraints`: links FKs to referenced unique constraints, including update/delete rules.
- `information_schema.constraint_column_usage`: lists columns referenced/participating in constraints within supported scope.

When **pairing each FK column to its exact referenced parent column** for composite keys, joining carelessly on `constraint_name` or `column_name` alone can yield wrong matches. Constraint names are scoped to schema/catalog; some views expose the referenced column position via fields like `position_in_unique_constraint`, though support varies by DBMS.

### 7.2. PostgreSQL: viewing FK definitions via pg_catalog

In PostgreSQL, `pg_constraint` stores constraints, with `contype = 'f'` indicating foreign keys.

```sql
SELECT
    n.nspname AS child_schema,
    child.relname AS child_table,
    con.conname AS foreign_key_name,
    parent_ns.nspname AS parent_schema,
    parent.relname AS parent_table,
    pg_get_constraintdef(con.oid) AS definition
FROM pg_catalog.pg_constraint AS con
JOIN pg_catalog.pg_class AS child
    ON child.oid = con.conrelid
JOIN pg_catalog.pg_namespace AS n
    ON n.oid = child.relnamespace
JOIN pg_catalog.pg_class AS parent
    ON parent.oid = con.confrelid
JOIN pg_catalog.pg_namespace AS parent_ns
    ON parent_ns.oid = parent.relnamespace
WHERE con.contype = 'f'
  AND n.nspname = 'training_store'
ORDER BY child.relname, con.conname;
```

Abbreviated output includes:

| child_table | foreign_key_name | parent_table | Main definition |
| --- | --- | --- | --- |
| orders | fk_orders_customer | customers | `FOREIGN KEY (customer_id) REFERENCES ...customers(customer_id)` |
| order_items | fk_items_order | orders | `FOREIGN KEY (order_id) REFERENCES ...orders(order_id)` |
| order_items | fk_items_product | products | `FOREIGN KEY (product_id) REFERENCES ...products(product_id)` |

`pg_get_constraintdef` is a **PostgreSQL-specific function** that formats readable constraint definitions. No identical function name exists across every DBMS.

### 7.3. Multi-column foreign keys

Suppose a business identifies customers by `(store_id, customer_no)`. A two-column FK must preserve column mapping order rather than assuming “two columns with matching names”:

```sql
CREATE TABLE training_store.store_customers (
    store_id BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    PRIMARY KEY (store_id, customer_no)
);

CREATE TABLE training_store.store_orders (
    store_id BIGINT NOT NULL,
    order_no BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    PRIMARY KEY (store_id, order_no),
    FOREIGN KEY (store_id, customer_no)
        REFERENCES training_store.store_customers
            (store_id, customer_no)
);
```

This is a **standalone extension example** beyond the four-table schema in section 3; if you run it too, table/FK listing queries from earlier sections will naturally include these extra objects.

In PostgreSQL, `pg_constraint.conkey` and `confkey` store attribute numbers on both sides. You can expand them in exact positional order with a deeper catalog query:

```sql
SELECT
    c.conname AS fk_name,
    src.relname AS child_table,
    ca.attname AS child_column,
    dst.relname AS parent_table,
    pa.attname AS parent_column,
    cols.position AS column_position
FROM pg_catalog.pg_constraint AS c
JOIN pg_catalog.pg_class AS src ON src.oid = c.conrelid
JOIN pg_catalog.pg_namespace AS ns
    ON ns.oid = src.relnamespace
JOIN pg_catalog.pg_class AS dst ON dst.oid = c.confrelid
JOIN LATERAL unnest(c.conkey, c.confkey)
    WITH ORDINALITY AS cols(child_attnum, parent_attnum, position)
    ON TRUE
JOIN pg_catalog.pg_attribute AS ca
    ON ca.attrelid = c.conrelid AND ca.attnum = cols.child_attnum
JOIN pg_catalog.pg_attribute AS pa
    ON pa.attrelid = c.confrelid AND pa.attnum = cols.parent_attnum
WHERE c.contype = 'f'
  AND ns.nspname = 'training_store'
ORDER BY src.relname, c.conname, cols.position;
```

For `store_orders`'s composite FK, the result maps position 1 `store_id → store_id` and position 2 `customer_no → customer_no`. This is a **PostgreSQL-specific query**, not portable SQL; beginners can start with `pg_get_constraintdef` and dive into detailed catalogs when building automated diagram generators.

### 7.4. FKs do not capture every business rule

The catalog knows FKs exist, yet cannot tell you:

- Can a locked customer account still place an order?
- Must a confirmed order have at least one line item?
- Can an order be reassigned to another customer after payment?

Those are business rules that may live in services, transactions, triggers, or other layers. **Constraint metadata is only part of the data contract.**

## 8. Inspecting Indexes: Do Not Confuse Them with Keys and Constraints

An *index* helps the DBMS organize access paths for queries. In PostgreSQL, you can inspect them via `pg_catalog.pg_indexes`:

```sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'training_store'
ORDER BY tablename, indexname;
```

In our sample schema, we expect to see indexes backing PK/UNIQUE constraints plus our explicit index:

```text
idx_orders_customer_time
  ON training_store.orders(customer_id, ordered_at DESC)
```

PostgreSQL typically builds unique indexes behind `PRIMARY KEY` and `UNIQUE` constraints. However:

- **Regular indexes** are not themselves primary key or foreign key constraints.
- **Child-side foreign key columns** do not automatically receive indexes in PostgreSQL.
- A **unique index** can enforce conditional/expression uniqueness, yet not every unique index equals a standard table `UNIQUE` constraint.
- Indexes can span multiple columns, descending order, expressions, partial predicates, or included columns depending on DBMS features.

### 8.1. Relating index design to real queries

Suppose the application frequently runs:

```sql
SELECT order_id, ordered_at, status
FROM training_store.orders
WHERE customer_id = 42
ORDER BY ordered_at DESC;
```

`idx_orders_customer_time` may help, though there is no guarantee it is always chosen. For small tables or low-selectivity filters, the DBMS may choose a sequential table scan.

**Metadata answers “which indexes exist?”—not “which indexes are actively effective?”** Performance evaluation requires execution plans like `EXPLAIN` and reliable runtime metrics.

### 8.2. Index usage statistics differ from structural metadata

PostgreSQL provides statistics views such as `pg_stat_user_indexes`, yet activity counters are affected by stats resets, workload shifts, versions, and DBMS measurement mechanics. A low scan count over one window does not prove an index is useless: it might enforce a unique constraint or serve infrequent yet critical queries.

Never drop an index solely because of one number seen in a catalog or stats view.

## 9. Inspecting Views, Materialized Views, and Specialized Objects

### 9.1. information_schema.views

```sql
SELECT
    table_schema,
    table_name,
    view_definition
FROM information_schema.views
WHERE table_schema = 'training_store'
ORDER BY table_name;
```

In our example, `v_order_lines` is an ordinary view. Visibility of `view_definition` can depend on privileges and how the DBMS exposes definitions, so **never treat `NULL` or empty results as proof that a view has no query**.

### 9.2. PostgreSQL: pg_views and pg_get_viewdef

```sql
SELECT schemaname, viewname, definition
FROM pg_catalog.pg_views
WHERE schemaname = 'training_store'
ORDER BY viewname;
```

Or invoke the function:

```sql
SELECT pg_catalog.pg_get_viewdef(
    'training_store.v_order_lines'::regclass,
    true
) AS view_sql;
```

`pg_get_viewdef` returns a formatted representation of the view definition. The DBMS may canonicalize it (adding parentheses, aliases, casts, etc.), so it will not necessarily match the original `CREATE VIEW` **character for character**.

For migration management, keep **version-controlled DDL** in your project repository and use catalogs to verify live database state; do not treat text reconstructed from the catalog as an exact copy of original migration files.

### 9.3. Materialized views and PostgreSQL-specific objects

PostgreSQL exposes `pg_catalog.pg_matviews` for materialized views:

```sql
SELECT
    schemaname,
    matviewname,
    ispopulated,
    definition
FROM pg_catalog.pg_matviews
WHERE schemaname = 'training_store'
ORDER BY matviewname;
```

Our sample schema **created no materialized view**, so this query returns zero rows. `ispopulated` indicates whether the materialized view has been populated per PostgreSQL rules; it does not indicate whether its contents are still fresh relative to source tables.

Other object types may require dedicated catalogs such as `pg_sequences`, `pg_trigger`, `pg_proc`, `pg_policies`, or administrative views. **`information_schema.tables` does not cover every PostgreSQL object type.**

## 10. Inspecting Comments, Object Identifiers, and Dependencies

### 10.1. COMMENT ON and technical documentation

Earlier we declared:

```sql
COMMENT ON COLUMN training_store.order_items.unit_price
IS 'Giá được ghi nhận trên từng dòng đơn tại thời điểm bán';
```

To read column comments in PostgreSQL via the catalog:

```sql
SELECT
    a.attname AS column_name,
    pg_catalog.col_description(a.attrelid, a.attnum) AS comment
FROM pg_catalog.pg_attribute AS a
WHERE a.attrelid = 'training_store.order_items'::regclass
  AND a.attnum > 0
  AND NOT a.attisdropped
ORDER BY a.attnum;
```

Only `unit_price` has a comment in the sample DDL; other columns return `NULL` because no `COMMENT ON` was issued for them. In PostgreSQL, `regclass` resolves an object name to its catalog identifier, avoiding manual OID lookups.

To document an entire system, you can attach comments describing business meaning, units, retention policies, and data owners—remembering that **COMMENT is not a data validation constraint** and does not automatically update external documentation portals.

### 10.2. OIDs, names, and stable identifiers

In PostgreSQL catalogs, many objects carry an **OID** as an internal identifier within a database. OIDs link catalog tables together, yet **should never be used as global business IDs or stable cross-environment exchange IDs**.

A migration script creating `training_store.orders` in environment A and environment B will assign different OIDs. Administrative tooling should match by **schema, object name, object type, and structure**, never assuming OIDs match across databases.

### 10.3. Dependencies when changing structure

View `v_order_lines` depends on columns of `orders`, `order_items`, and `products`. If you rename or drop a column referenced by the view, the DBMS may reject the change or require updating dependent objects.

Never run `DROP ... CASCADE` simply to bypass dependency errors without inventorying impacted objects first: it can remove additional views, constraints, or objects unintentionally.

## 11. Visual Tools and psql Meta-Commands

You do not have to write catalog `SELECT` queries manually every time you inspect structure. Admin GUIs typically list **Tables, Columns, Constraints, Indexes, Views**.

With **psql** (PostgreSQL's CLI tool):

| psql command | Purpose |
| --- | --- |
| `\conninfo` | Show current connection details. |
| `\dn` | List schemas. |
| `\dt training_store.*` | List tables matching pattern in schema. |
| `\dv training_store.*` | List ordinary views matching pattern. |
| `\di training_store.*` | List indexes matching pattern. |
| `\d training_store.orders` | Inspect columns, keys, and structural info. |
| `\d+ training_store.orders` | Detailed inspection, potentially including stats/size and extra metadata. |
| `\d training_store.v_order_lines` | Inspect view structure. |

**Commands starting with `\` are psql meta-commands**, not standard SQL sent directly to the DBMS. Pasting `\d` into a JDBC driver, ORM, or SQL editor that does not interpret psql meta-commands will fail.

### 11.1. When to use GUI/CLI vs. catalog queries?

- **GUI/psql:** fast for ad-hoc manual inspection of a single table or object.
- **`information_schema`:** convenient for reusable metadata reports, column inventories, documentation generation, and partial portability.
- **`pg_catalog`:** needed for PostgreSQL specifics such as indexes, composite FKs, expressions, materialized views, or advanced attributes.
- **Version-controlled DDL:** essential source for knowing **intended changes** and controlled change history.

No single tool replaces all others; combine them based on the question.

## 12. Quick Comparison Across DBMSs

Metadata exists across DBMSs, yet **catalog layouts and inspection tools differ**.

| DBMS | Common metadata interfaces | Notes |
| --- | --- | --- |
| **PostgreSQL** | `information_schema`, `pg_catalog`, psql `\d` | `pg_catalog` provides rich specifics; permissions and versions affect output. |
| **MySQL** | `information_schema`, `SHOW CREATE TABLE`, `SHOW INDEX`, `DESCRIBE` | “Database” and “schema” are nearly synonymous in MySQL; some metadata columns and storage engines differ from PostgreSQL. |
| **SQLite** | `sqlite_schema` (formerly `sqlite_master`), `PRAGMA` commands | Lacks PostgreSQL-style schema namespaces; structure is inspected via stored SQL and PRAGMAs. |
| **SQL Server** | `sys.tables`, `sys.columns`, `sys.foreign_keys`, `sys.indexes`, `INFORMATION_SCHEMA` | `sys.*` catalogs are generally richer for SQL Server specifics; database/schema/identifiers follow SQL Server rules. |

### 12.1. MySQL

Example listing columns:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

MySQL-specific inspection commands, assuming a `training_store` database already contains an `orders` table:

```sql
SHOW CREATE TABLE training_store.orders;
SHOW INDEX FROM training_store.orders;
DESCRIBE training_store.orders;
```

**Do not run section 3's PostgreSQL DDL verbatim on MySQL**: it uses `TIMESTAMPTZ`, schema declarations, and type/syntax differences. The snippets above illustrate **a MySQL environment with matching tables already created**.

### 12.2. SQLite

SQLite has a system table `sqlite_schema` describing objects in the current database:

```sql
SELECT type, name, tbl_name, sql
FROM sqlite_schema
WHERE name NOT LIKE 'sqlite_%'
ORDER BY type, name;
```

For an existing `orders` table in SQLite, you can inspect:

```sql
PRAGMA table_info('orders');
PRAGMA foreign_key_list('orders');
PRAGMA index_list('orders');
```

`PRAGMA table_info` displays normal columns. For generated or hidden columns on certain tables, `PRAGMA table_xinfo` provides fuller details. `PRAGMA index_info`/`index_xinfo` reveal index components in SQLite.

**Do not confuse “declared foreign keys” with “enforced foreign keys” in SQLite.** FK enforcement depends on the connection's `PRAGMA foreign_keys` setting and build/version support:

```sql
PRAGMA foreign_keys;
```

SQLite does not support multi-schema namespaces the way PostgreSQL does; a connection can have `main`, `temp`, and `ATTACH`ed databases, which follow SQLite's own model.

### 12.3. SQL Server

Example T-SQL listing table columns by schema:

```sql
SELECT
    s.name AS schema_name,
    t.name AS table_name,
    c.column_id,
    c.name AS column_name,
    ty.name AS type_name,
    c.is_nullable
FROM sys.tables AS t
JOIN sys.schemas AS s
    ON s.schema_id = t.schema_id
JOIN sys.columns AS c
    ON c.object_id = t.object_id
JOIN sys.types AS ty
    ON ty.user_type_id = c.user_type_id
WHERE s.name = N'dbo'
  AND t.name = N'orders'
ORDER BY c.column_id;
```

In SQL Server, metadata visibility is also governed by permissions; an empty catalog query result **does not necessarily** prove an object does not exist.

**General rule:** before running a catalog query found online, confirm **DBMS, version, connected database/schema, and current privileges**.

## 13. Metadata Permissions and Security

Inspecting structure normally avoids reading customer rows, yet **metadata itself can be sensitive**: column names like `password_hash` or `personal_id`, authorization structures, table relationships, or internal naming can expose business design details.

### 13.1. Lookup results depend on the connected role

In PostgreSQL, many `information_schema` views only list objects/columns for which the current role holds relevant privileges. `pg_catalog` may apply different visibility rules, with certain fields restricted for security reasons.

Hence, if:

```sql
SELECT *
FROM information_schema.tables
WHERE table_schema = 'training_store';
```

**returns zero rows**, possible causes include:

- The schema/table does not exist yet.
- You connected to the wrong database.
- Wrong casing or schema name.
- The current role lacks visibility in that metadata view.
- The object is of a type not listed by that view.

Never conclude “the database is empty” from a single metadata query.

### 13.2. Metadata read access does not equal data read access

You can know a table named `customers` exists without being allowed to read customer rows inside it. Conversely, view permissions may allow reading filtered data without granting direct table access, depending on DBMS and setup.

Keep authorization questions separate:

1. Who can **see object names/structures**?
2. Who can **SELECT data**?
3. Who can **INSERT/UPDATE/DELETE**?
4. Are there **row-level security**, tenant rules, or sensitive-column filters?

Never use catalogs to “bypass” user permissions. Automated schema docs must also follow publication and access policies.

### 13.3. User-supplied object names must be handled safely

Metadata lookup examples typically filter names as **string literals**:

```sql
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
```

When building introspection tools accepting user input, use **parameterization** for filter values. For dynamic DDL needing to embed **identifiers** like schema/table/column names into SQL, never concatenate raw input strings; use proper identifier-quoting functions or dedicated DBMS APIs and validate against an allowlist of allowed objects.

`information_schema` helps read structured metadata; it **does not automatically prevent SQL injection** in application code around it.

## 14. Metadata and Schema Migration Management

A common scenario: development already has a `channel` column on `orders`, while staging does not. Use metadata to verify actual state instead of guessing.

### 14.1. Inspecting before altering

```sql
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
  AND column_name = 'channel';
```

With the sample DDL, this returns **0 rows** because `channel` does not exist yet.

Suppose the migration is approved:

```sql
ALTER TABLE training_store.orders
ADD COLUMN channel VARCHAR(20);
```

After running cleanly, querying again returns one row for `channel`, type `character varying`, nullable per this DDL.

**Note:** `ALTER TABLE` actually modifies the schema; never run it just to inspect. On large tables in live systems, DDL can acquire locks or take time; evaluate an appropriate migration strategy.

### 14.2. Checking more than column existence

Two environments that both have `channel` can still differ in:

- Data type and length.
- `NOT NULL`, `DEFAULT`, `CHECK`.
- Related indexes, unique constraints, or FKs.
- Dependent views and functions.
- Whether historical rows have been backfilled.
- Permissions and operational policies.

Therefore, thorough migration verification compares **objects, attributes, constraints, and key dependencies**, not just table/column counts.

### 14.3. Metadata shows actual state; migrations express intended changes

| Source | Best answers which question? | Limitation |
| --- | --- | --- |
| Version-controlled migration files | “What changes did we **intend** to deploy, in what order?” | Files might not have run yet or might have failed. |
| DBMS metadata | “What **currently exists** in the connected database?” | Does not explain business rationale or change history. |
| Deployment/test logs | “How were changes applied and verified?” | May lack details if monitoring/logging is incomplete. |

A solid workflow combines all three: read migrations, verify catalogs, run app tests, and monitor before/after deployment.

### 14.4. Documentation generation and ORMs: metadata helps, but is not enough

Tools can read metadata to generate ER diagrams, migration diffs, source types, or ORM mappings. Still:

- Foreign keys show **enforced relationships**, not all business rules.
- `NUMERIC(12,2)` does not tell you the currency.
- `created_at` does not prove timezone semantics, event time vs. ingestion time.
- Absence of a catalog FK **does not prove** two tables are unrelated in the domain; the link may be enforced outside the DBMS or missing a constraint.

Auto-generated docs should be **enriched with domain meanings and data policies** from system owners.

## 15. Practical Workflow: Investigating a Missing Table/Column Error

Suppose an application reports errors like:

```text
relation "orders" does not exist
```

or:

```text
column "order_status" does not exist
```

Instead of renaming things by guesswork, check in order:

1. **Verify connection:** which database and role are active?
2. **Check schema / search path:** is the table in `training_store` or another schema?
3. **List objects:** query `information_schema.tables` or psql `\dt`.
4. **Inspect columns:** query `information_schema.columns` for the exact schema and table.
5. **Compare against application SQL:** does the table use `status` or `order_status`, wrong table alias, or casing differences?
6. **Check migrations:** was the column actually deployed to this environment?
7. **Check permissions:** could the object exist while the connected role cannot see or access it?
8. **Only after identifying root cause**, fix the SQL, permissions, or migration appropriately.

Useful PostgreSQL diagnostic queries:

```sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema_name,
    current_user AS role_name;

SHOW search_path;

SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_name = 'orders'
ORDER BY table_schema;

SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

**Watch uppercase names:** PostgreSQL folds **unquoted** identifiers to lowercase. A table created as `"Orders"` differs from `orders`. Introspection tools must preserve exact names and quote identifiers when generating SQL.

## 16. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “Metadata is the same as table row data.” | Metadata describes structure/objects; business data describes domain entities and transactions. |
| “`information_schema` has identical details in every DBMS.” | Support level, columns, and visibility differ; vendor features require vendor catalogs. |
| “`SELECT * FROM orders` is the best way to see structure.” | It fetches rows, which can be large/sensitive, and omits constraints and indexes. |
| “If a table is missing from `information_schema`, it doesn't exist.” | Could be wrong database/schema, insufficient privileges, or an object type not exposed by that view. |
| “A foreign key is an index.” | FK is a referential constraint; an index is an access structure. |
| “PostgreSQL automatically indexes every FK.” | Child-side FK columns are not guaranteed to get automatic indexes. |
| “`BIGINT PRIMARY KEY` auto-generates IDs.” | PK prevents duplicates and `NULL`; auto-generation requires separate configuration. |
| “`ordinal_position` is the row display number.” | It is the column position in table metadata or key constraints, not row identity. |
| “Any column ending in `_id` is definitely an FK.” | Must verify actual constraints in the catalog. |
| “For a two-column FK, matching column names is enough.” | Must verify exact column pairing and position order across child and parent. |
| “`pg_get_viewdef` is a verbatim copy of the migration file.” | It renders the DBMS's reconstructed definition, which may reformat the original SQL. |
| “Materialized views always hold the newest data.” | They may need refreshing and can lag behind source data. |
| “`pg_class.reltuples` gives exact row counts.” | It is an estimated statistic and may be stale; exact snapshot counts require appropriate queries. |
| “Same table name means identical objects across environments.” | Depends on database, schema, privileges, quoting, and actual structure. |
| “The catalog documents all business rules.” | Many rules live outside the DBMS and require separate documentation. |
| “Catalog names do not matter for security.” | Metadata can reveal sensitive structure; control permissions, exposure, and access. |

## 17. Practical Exercises with Solutions

Exercises refer to the **four-table schema in section 3**; composite FKs in section 7.3 are a separate extension. Some ask for PostgreSQL queries; others ask you to choose the right metadata mechanism.

### Exercise 1 — Classify data vs. metadata

Given two statements: “Order 1001 has `status = 'confirmed'`” and “Column `orders.status` is `VARCHAR(20) NOT NULL`.” Which describes business data, and which describes metadata?

**Answer:** The first is **business row data**; the second is **structural metadata** for the column.

### Exercise 2 — List tables in a schema

Write SQL using `information_schema` to list base tables in `training_store` ordered by name.

**Answer:**

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'training_store'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

Before running the extra example in section 7.3, expected names are `customers`, `order_items`, `orders`, and `products`, assuming sufficient visibility privileges.

### Exercise 3 — List columns in definition order

Write a query retrieving name, type, and nullability for all columns of `training_store.order_items`.

**Answer:**

```sql
SELECT ordinal_position, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'order_items'
ORDER BY ordinal_position;
```

### Exercise 4 — Spot a composite primary key

What is the primary key of `order_items`? Is `line_no` alone unique across the entire table?

**Answer:** The primary key is **`(order_id, line_no)`**. `line_no` only needs to be unique **within each order**, so multiple orders can all have `line_no = 1`.

### Exercise 5 — Find foreign key constraint names

Write SQL to find FK constraints in the `training_store` schema using `information_schema.table_constraints`.

**Answer:**

```sql
SELECT table_name, constraint_name
FROM information_schema.table_constraints
WHERE table_schema = 'training_store'
  AND constraint_type = 'FOREIGN KEY'
ORDER BY table_name, constraint_name;
```

On the base schema, results include `fk_items_order`, `fk_items_product`, and `fk_orders_customer`. Use `pg_constraint` or related metadata views to inspect full referenced tables and columns.

### Exercise 6 — Do FKs auto-create indexes?

Someone claims, “Because `FOREIGN KEY (orders.customer_id)` exists, PostgreSQL definitely created an index on `orders.customer_id`.” True or false?

**Answer:** False. FKs enforce referential integrity; PostgreSQL does not automatically create indexes on **child-side FK columns**. In our example, `idx_orders_customer_time` was created explicitly to support customer-and-time queries.

### Exercise 7 — Inspect indexes in PostgreSQL

Write a query to retrieve index names and definitions for the `orders` table.

**Answer:**

```sql
SELECT indexname, indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'training_store'
  AND tablename = 'orders'
ORDER BY indexname;
```

Results include the PK backing index and the custom `idx_orders_customer_time`.

### Exercise 8 — Where does a view get its definition?

You need to inspect the defining query of `v_order_lines` in PostgreSQL. Provide an appropriate query.

**Answer:**

```sql
SELECT pg_catalog.pg_get_viewdef(
    'training_store.v_order_lines'::regclass, true
) AS view_sql;
```

Alternatively, query `pg_catalog.pg_views.definition` by schema and view name.

### Exercise 9 — Does a column have a DEFAULT?

Write a query checking `column_default` of `customers.created_at`.

**Answer:**

```sql
SELECT column_name, column_default
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'customers'
  AND column_name = 'created_at';
```

The column was declared `DEFAULT CURRENT_TIMESTAMP`; the DBMS may display the default expression in canonicalized form.

### Exercise 10 — Table missing from results

`information_schema.tables` does not return `training_store.orders`. List at least three possibilities before concluding the table was dropped.

**Answer:** You might be connected to the **wrong database**, checking the **wrong schema or name/casing**, connected as a role **lacking visibility** to that object, or dealing with an **object type** not exposed by that view. Verify connection, permissions, and the proper catalog.

### Exercise 11 — PostgreSQL vs. psql

Is `\d+ training_store.orders` standard SQL or a tool command? Can it be run in a JDBC `PreparedStatement`?

**Answer:** It is a **psql meta-command**, not standard SQL. Do not send it verbatim through JDBC as a SQL query; use `information_schema`/`pg_catalog` queries instead.

### Exercise 12 — How does SQLite differ?

If the application uses SQLite instead of PostgreSQL, can you query `pg_catalog.pg_indexes` to inspect indexes?

**Answer:** No. SQLite uses `sqlite_schema` and `PRAGMA` commands such as `index_list` and `index_info`/`index_xinfo`. You should also check `PRAGMA foreign_keys` to verify whether FK enforcement is enabled for the connection.

### Exercise 13 — Metadata vs. exact row counts

An application wants the exact number of rows in `orders` at the query's snapshot. Should it read catalog row estimates directly as an exact answer?

**Answer:** No. Statistics such as `pg_class.reltuples` can be stale or approximate. For exact snapshot counts, run an appropriate `COUNT(*)` query accepting the execution cost; on very large tables, weigh precision vs. timeliness needs.

### Exercise 14 — Verifying a migration

Before adding a `channel` column to `orders`, which metadata should you check? After the migration, what besides column name existence must be verified?

**Answer:** Query `information_schema.columns` filtering by exact `table_schema`, `table_name`, and `column_name`. Post-migration, verify **type, nullability, default, related constraints/indexes, dependent objects, and application read/write behavior**—not just the column name row.

### Exercise 15 — Does the catalog know business workflows?

The catalog shows `orders.status` is `VARCHAR(20)` with a `CHECK` restricting three values. Can you infer who is authorized to transition from `confirmed` to `cancelled`?

**Answer:** No. The catalog captures part of the data constraints, not **authorization**, transition guards, refund deadlines, or business workflows. Consult specifications and check relevant application/DBMS controls.

## 18. Checklist for Exploring a Database Structure

When approaching an unfamiliar system:

1. **Confirm your connection:** verify DBMS, version, database, role, and schema / search path.
2. **List schemas and objects:** which tables, views, materialized views, or specialized objects exist?
3. **Inspect columns:** names, ordinal position, types, lengths, `NULL`, defaults, identity/generated flags.
4. **Inspect constraints:** PK, UNIQUE, FK, CHECK; for composite FKs, record exact column mappings.
5. **Map relationships:** identify referencing/referenced sides, identifier scopes, and multiplicities based on domain rules.
6. **Inspect indexes:** names, columns/sort order, unique/partial/expression definitions; do not mistake indexes for FKs.
7. **Inspect views and dependencies:** which tables/columns feed views, and what aggregation or update limits apply?
8. **Check permissions and visibility:** are results filtered by role? Do you need safe read-only metadata privileges?
9. **Check migration history:** were objects deployed consistently in this environment?
10. **Cross-check with actual data when needed:** metadata does not replace `SELECT` or statistical checks on real data content.
11. **Evaluate performance with evidence:** execution plans and operational metrics, not merely the existence of indexes.
12. **Add domain documentation:** business purpose, units, retention policies, ownership, effective dates, and data stewards.

## Key Takeaways

**The system catalog is the DBMS's source of metadata about database objects and structures.** `information_schema` supports SQL-oriented inspection queries; `pg_catalog` exposes PostgreSQL-specific details; systems like MySQL, SQLite, and SQL Server offer their own interfaces and tools.

To understand a relational schema, identify the **right database/schema**, inspect **tables and columns**, and examine **primary keys, foreign keys, constraints, indexes, and view definitions**. Never mistake a `_id` suffix for a declared FK; never treat an index as a foreign key; never treat column position as row identity; and never infer **all business rules** from metadata alone.

**Metadata tells you how the database was defined—it does not by itself prove the entire business system operates correctly.** Combine it with version-controlled migrations, authorization, testing, business documentation, and live data observation to design, connect, and operate reliable data stores.
