# Schema Object Lifecycles and Dependencies

## 1. A Small Change Can Ripple Across the Entire System

A sales platform stores orders in `shop.orders`. The application also adds:

- A **view** `shop.order_summary` to display order and customer details.
- A **materialized view** `shop.daily_order_totals` to aggregate reporting data.
- An **index** to look up orders by customer and timestamp.
- A **trigger** calling a function to stamp modification times.
- A **foreign key** from order line items to orders.

After some time, the development team wants to change the structure of `orders`. Looking at one table in isolation, adding or renaming a column looks simple. Yet the change can impact views, application queries, triggers, functions, reports, and deployment pipelines.

Dropping a table with too broad a command may cause the DBMS to wipe out dependent objects as well. Renaming a column without checking application code leaves programs referencing the old name and failing at runtime. Creating a view before its source tables exist fails deployment due to wrong creation order.

This is the problem of **schema object lifecycles and dependencies**.

In the **Schema Objects** chapter of the **DATABASE_FUNDAMENTALS** course, this lesson helps learners understand that a database is not merely a collection of tables. A system comprises many objects with interdependencies and distinct lifecycles.

**After this lesson, learners can:**

1. Distinguish databases, schemas, and objects residing within schemas.
2. Recognize common objects including tables, views, materialized views, indexes, constraints, sequences, functions, procedures, triggers, types, and extensions.
3. Explain direct and indirect dependencies between objects.
4. Determine the order for creating, altering, deprecating, and dropping objects.
5. Distinguish `DROP ... RESTRICT` from `DROP ... CASCADE`, understanding the risks of cascading drops.
6. Use PostgreSQL catalogs to inspect part of the dependency graph.
7. Design phased migrations that preserve compatibility with running applications.
8. Manage ownership, access privileges, and recoverability during schema changes.

Statements in this lesson use **PostgreSQL**. Object and dependency concepts apply across many DBMSs, though catalog names, DDL behavior, syntax, and dependency tracking granularity vary by product.

---

## 2. Database, Schema, and Schema Object

### 2.1. Three conceptual layers

In PostgreSQL, you can picture:

- **Database:** a connected database within a PostgreSQL cluster.
- **Schema:** a *namespace* inside a database, used to group and disambiguate objects.
- **Schema object:** an object created and managed within a database/schema, such as a table, view, sequence, function, or type.

Example:

```text
database: learning_shop
    schema: shop
        table: customers
        table: orders
        table: order_items
        view: order_summary
        sequence: ...
        function: set_updated_at()
        trigger: trg_orders_updated_at
    schema: reporting
        materialized view: daily_order_totals
```

A database can hold multiple schemas. Two schemas can contain objects with the same simple name without conflict—for example, `shop.orders` and `archive.orders` are two distinct tables.

**Do not confuse schemas with databases:** creating a new schema does not create a new database. Schemas organize namespaces and permissions within the same database.

### 2.2. Qualified names and search_path

A qualified name typically looks like:

```sql
SELECT *
FROM shop.orders;
```

If the schema prefix is omitted:

```sql
SELECT *
FROM orders;
```

PostgreSQL looks up objects along the session's `search_path`. If multiple schemas in the path contain a table with that name, the first match wins. That is convenient for short interactive queries, yet risky across multi-schema deployments.

Inspect the current search path:

```sql
SHOW search_path;
```

And set it temporarily for a session:

```sql
SET search_path TO shop, public;
```

In deployment scripts, migrations, and critical queries, schema-qualified names like `shop.orders` make intent clear, especially when multiple schemas exist.

### 2.3. Not every database concept is the same kind of schema object

A **data row** inside a table is not an independent schema object like a table or view. Conversely, tables, columns, keys, indexes, and triggers are structural components managed by the DBMS in metadata.

Also distinguish:

- **Schema object:** defined inside the database schema.
- **Database role/user:** identity and permissions, not a business data table.
- **Transaction:** execution scope for operations, not a schema object.
- **SQL statement:** an execution command, which does not necessarily create a persistent object.

## 3. Common Types of Schema Objects

### 3.1. Tables and partitioned tables

A **table** stores data in rows and columns. Tables typically include:

- Column data types.
- Primary key, unique, foreign key, and check constraints.
- Indexes.
- Defaults, identity, or generated columns.
- Triggers and access privileges.

Example:

```sql
CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

A **partitioned table** splits data logically into partitions by a partition key. The parent table defines the shared schema; partitions store subsets of rows. Partitions depend structurally on the parent table, and altering or dropping partitions requires considering data as well as associated indexes and constraints.

### 3.2. Views

A **view** stores a query definition. In PostgreSQL, an ordinary view does not permanently store all query results; querying a view resolves against its underlying source tables/objects.

```sql
CREATE VIEW shop.customer_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.full_name,
    o.created_at,
    o.status
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
```

A view depends on the objects referenced in its definition. If a source table or column changes, the DBMS may reject the change due to view dependencies, or the view's behavior must be checked depending on the modification.

### 3.3. Materialized views

A **materialized view** stores query results as of creation or refresh time. It fits expensive aggregate reports that accept a defined update lag.

```sql
CREATE MATERIALIZED VIEW reporting.daily_order_totals AS
SELECT
    (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS order_date,
    COUNT(*) AS order_count,
    SUM(total_vnd) AS total_vnd
FROM shop.orders
GROUP BY (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
```

Refresh stored results:

```sql
REFRESH MATERIALIZED VIEW reporting.daily_order_totals;
```

A materialized view's definition depends on its sources, while its computed results are stored separately. When source tables change, materialized view contents **do not update instantaneously**; a refresh or rebuild workflow is required.

### 3.4. Indexes

An **index** is a structure supporting search, joins, or sorting. Example:

```sql
CREATE INDEX idx_orders_customer_created
ON shop.orders(customer_id, created_at DESC);
```

An index depends on its table and the indexed columns/expressions. Dropping the table drops its indexes automatically; you do not need to drop each index beforehand.

Indexes add write overhead and storage cost. Create them based on real queries and execution plans.

### 3.5. Constraints

Constraints protect data integrity:

- `PRIMARY KEY`: uniquely identifies rows and forbids NULL.
- `UNIQUE`: prevents duplicate values or value pairs.
- `FOREIGN KEY`: ensures references point to valid rows.
- `CHECK`: validates row conditions.
- `NOT NULL`: forbids missing values.

Example:

```sql
ALTER TABLE shop.orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES shop.customers(customer_id);
```

Constraints have lifecycles tied to their tables and referenced columns. Before changing column types or dropping columns, check constraints using those columns.

### 3.6. Sequences and identity columns

A **sequence** generates numeric values on demand. `IDENTITY` columns in PostgreSQL use an internal sequence to supply values.

```sql
CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL
);
```

Identity relieves applications from picking IDs manually. Sequences have their own lifecycle yet can be owned by a column; when the owning column or table is dropped, the dependent sequence is handled per DBMS rules.

Do not equate sequences with business tables: a sequence dispenses numbers, not full product records.

### 3.7. Functions and procedures

A **function** can be invoked in expressions or queries and declares a return type. A **procedure** is invoked with `CALL` and follows its own execution rules.

Function example:

```sql
CREATE FUNCTION shop.order_line_total(
    p_quantity INTEGER,
    p_unit_price NUMERIC
)
RETURNS NUMERIC
LANGUAGE SQL
IMMUTABLE
AS $$
    SELECT p_quantity * p_unit_price;
$$;
```

Functions can be invoked by triggers, views, or queries. Altering signatures, return types, or behavior can affect dependent objects and calling apps.

### 3.8. Triggers

A **trigger** is a rule that executes automatically on table/view events (e.g., INSERT, UPDATE, DELETE, or DDL events depending on DBMS).

Triggers in PostgreSQL attach to a table or view and call a trigger function:

```sql
CREATE FUNCTION shop.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_orders_updated_at
BEFORE UPDATE ON shop.orders
FOR EACH ROW
EXECUTE FUNCTION shop.set_updated_at();
```

A trigger depends on both its target table and the trigger function it calls. Triggers can obscure write behavior if operators only read the application's `UPDATE` statement; document and test triggers as part of the schema.

### 3.9. Types, domains, and enums

PostgreSQL allows custom data types, domains, and enums.

```sql
CREATE DOMAIN shop.positive_quantity AS INTEGER
CHECK (VALUE > 0);

CREATE TYPE shop.order_status AS ENUM (
    'OPEN',
    'CONFIRMED',
    'CANCELLED'
);
```

Domains reuse value-domain checks; enums restrict values to an explicit list of labels. Columns using types/domains create dependencies: altering or dropping them can impact many tables, functions, and views.

### 3.10. Extensions

An **extension** packages objects and capabilities installed as a unit in PostgreSQL—for example, providing data types, functions, or operators.

Extensions have their own metadata and upgrade flows. Do not manually drop individual objects owned by an extension without understanding how the extension manages them; install, upgrade, or remove extensions via `CREATE EXTENSION`, `ALTER EXTENSION`, or `DROP EXTENSION`.

---

## 4. The Dependency Graph: What Needs What?

### 4.1. What is a dependency?

Object **A depends on B** when A requires B to be defined, validated, executed, or kept valid under DBMS rules.

Examples:

- A view references tables.
- A foreign key on a child table references a key on a parent table.
- An index belongs to a table.
- A trigger attaches to a table and invokes a function.
- A column uses a custom data type.
- A materialized view pulls data from source tables.

Dependencies form a directed graph. If `A → B` means “A depends on B,” creation generally requires **creating B before A**, while deletion generally requires **handling A before B** or deliberately choosing a cascading drop.

### 4.2. Illustrative diagram

```mermaid
flowchart BT
    C["shop.customers"]
    P["shop.products"]
    O["shop.orders"]
    I["shop.order_items"]
    V["shop.customer_orders (view)"]
    M["reporting.daily_order_totals"]
    F["shop.set_updated_at()"]
    T["trg_orders_updated_at"]
    X["idx_orders_customer_created"]

    C --> O
    O --> I
    P --> I
    C --> V
    O --> V
    O --> M
    O --> T
    F --> T
    O --> X
```

In this diagram, arrows point from **source object** to **dependent object**. Thus, creation generally follows arrow direction, whereas removal proceeds in reverse from consumers back toward sources.

This diagram is conceptual; real dependency graphs also involve schemas, types, sequences, functions, rules, constraints, extensions, and column-level dependencies.

### 4.3. Direct and indirect dependencies

- **Direct:** `customer_orders` references `customers`.
- **Indirect:** a report queries a view; the view queries a table; the table uses a domain.
- **Dependency chains:** altering a root object can ripple across multiple layers above it.
- **Circular dependencies:** A needs B while B also needs A. Some cycles can be created in steps, via deferred constraint checks or post-creation `ALTER` statements; still, cycles complicate deployment ordering.

Before dropping a table, checking only immediate views is not enough; inspect indirect dependencies and external applications too.

### 4.4. DBMS-tracked dependencies vs. all application dependencies

PostgreSQL tracks many inter-object relationships in its internal catalogs. Yet not every textual reference or runtime behavior is visible to catalogs.

Examples:

- A view defined with standard SQL allows the DBMS to track table/column dependencies.
- Dynamic SQL concatenated from strings inside a function resolves only at runtime; the DBMS cannot always know in advance which tables it will access.
- External apps reference views or functions via ORMs, config files, job schedulers, or source code; database catalogs do not know about those callers.

**Never treat catalog query results as the sole list of consumers.** Before migrating, check application code, batch jobs, BI reports, permissions, and integrations.

---

## 5. Lifecycle of a Schema Object

Lifecycles can be managed through these operational stages:

```mermaid
flowchart LR
    A["Proposed / Designed"]
    B["Created and Tested"]
    C["In Use"]
    D["Deprecated"]
    E["Consumers Migrated"]
    F["Controlled Removal"]
    A --> B --> C --> D --> E --> F
    D --> C
```

This is a **governance workflow maintained by the team**, not an automatic state machine assigned by PostgreSQL.

### 5.1. Proposal and design

Before creating an object, determine:

- Business purpose of the object.
- Schema and qualified name.
- Owner and access privileges.
- Prerequisite source objects.
- Objects/apps that will depend on it.
- Data rules and test cases.
- Rollback or recovery strategy if deployment fails.

Avoid creating views or functions “just in case”; every persistent object adds maintenance surface.

### 5.2. Creation and verification

Create objects in dependency order:

1. Required schemas and types/domains.
2. Base tables and keys.
3. Constraints, sequences/identities, and appropriate indexes.
4. Required functions.
5. Triggers calling those functions.
6. Views and materialized views.
7. Access grants and consumer rollout.

Exact ordering varies by design; some objects can be created in one migration or with deferred references. The core rule is **source objects must be ready before objects that need them**.

### 5.3. Operation and evolution

During active use, an object may need:

- Adding or changing columns.
- Adding constraints.
- Creating indexes.
- Updating view definitions.
- Upgrading functions or extensions.
- Transferring ownership or adjusting grants.
- Migrating data to a replacement object.

Structural changes must consider both **current consumers** and **upcoming consumers**. A migration that succeeds at the DDL level can still break running applications if code and schema become incompatible.

### 5.4. Deprecation

Before dropping an actively used object, deprecate it and migrate consumers:

- Announce the replacement object or API.
- Update applications, reports, jobs, and documentation.
- Monitor remaining usage.
- Set a sunset date.
- Keep a rollback plan in case the new consumer path has bugs.

PostgreSQL has no built-in product-level “deprecated” flag. Deprecation is an engineering policy enforced through migrations, docs, permissions, and telemetry.

### 5.5. Removal and archival

Drop an object only after verifying:

- Zero remaining active consumers.
- Required data has been backed up or archived per policy.
- Dependencies have been resolved.
- An owner and rollback/restore plan exist.
- The drop command targets only the intended scope.

**Dropping an object does not delete data from every replica, backup, or downstream system.** Account for full data lifecycles, retention rules, and compliance.

---

## 6. Creating Objects in Dependency Order

### 6.1. A layered implementation example

Start with schemas and core tables:

```sql
CREATE SCHEMA shop;
CREATE SCHEMA reporting;

CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL
);

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES shop.customers(customer_id),
    status TEXT NOT NULL
        CHECK (status IN ('OPEN', 'CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE shop.order_items (
    order_id BIGINT NOT NULL REFERENCES shop.orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES shop.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Here:

- `shop.orders` depends on `shop.customers` via an FK.
- `shop.order_items` depends on `shop.orders` and `shop.products`.
- Composite key `(order_id, line_no)` identifies line items within each order.

Hence, during ordered creation, customers and products must exist before orders; orders and products must exist before order items.

### 6.2. Create indexes based on known queries

```sql
CREATE INDEX idx_orders_customer_created
ON shop.orders(customer_id, created_at DESC);

CREATE INDEX idx_order_items_product
ON shop.order_items(product_id);
```

Indexes attach to specific tables. Use consistent naming conventions so they are easy to recognize in migrations and catalogs.

Do not create indexes without a query justification; unnecessary indexes consume storage and slow down `INSERT`/`UPDATE`/`DELETE`.

### 6.3. Create function, then trigger

`orders` has `updated_at`; we want to stamp it automatically on updates:

```sql
CREATE FUNCTION shop.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_orders_updated_at
BEFORE UPDATE ON shop.orders
FOR EACH ROW
EXECUTE FUNCTION shop.set_updated_at();
```

The function must exist before creating the trigger referencing it. The trigger binds to `orders`. This is a direct dependency chain.

### 6.4. Create views and materialized views

```sql
CREATE VIEW shop.order_summary AS
SELECT
    o.order_id,
    o.status,
    o.created_at,
    c.customer_id,
    c.full_name AS customer_name
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;

CREATE MATERIALIZED VIEW reporting.daily_order_counts AS
SELECT
    (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS order_date,
    COUNT(*) AS order_count
FROM shop.orders
GROUP BY (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
```

Create views after their source tables. Materialized views also rely on source queries while persisting computed output. When order data changes, refresh according to reporting policy.

### 6.5. Creation order diagram

```mermaid
flowchart TD
    S["CREATE SCHEMA"]
    C["CREATE customers / products"]
    O["CREATE orders"]
    I["CREATE order_items"]
    X["CREATE indexes"]
    F["CREATE trigger function"]
    T["CREATE trigger"]
    V["CREATE view"]
    M["CREATE materialized view"]
    S --> C --> O --> I
    O --> X
    I --> X
    O --> F --> T
    O --> V
    C --> V
    O --> M
```

The diagram shows common dependency ordering; not every group must follow a single linear sequence. The key requirement is that **source objects exist before objects depending on them**.

---

## 7. Modifying Objects: ALTER, REPLACE, and Compatibility Limits

### 7.1. Adding columns is usually more compatible than dropping or renaming

Example: adding an external reference code:

```sql
ALTER TABLE shop.orders
ADD COLUMN external_reference TEXT;
```

This is generally an additive change: older consumers that do not read the new column keep working. However, adding a `NOT NULL` column without a default on populated tables, or adding an expensive default expression, requires checking PostgreSQL version, table size, and rollout mechanics.

### 7.2. Renaming columns can break consumers

```sql
ALTER TABLE shop.orders
RENAME COLUMN external_reference TO source_reference;
```

After renaming, application queries referencing `external_reference` fail. While the DBMS updates internal catalog references tracked by object/column ID, **plain-text column names in application code do not rewrite themselves**.

Renames should use a compatibility workflow: add the new column, transition writes/reads, backfill, verify, and only then drop the old column when zero-downtime is required.

### 7.3. CREATE OR REPLACE VIEW

PostgreSQL supports:

```sql
CREATE OR REPLACE VIEW shop.order_summary AS
SELECT
    o.order_id,
    o.status,
    o.created_at,
    c.customer_id,
    c.full_name AS customer_name
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
```

This updates the existing view definition within allowed limits. In PostgreSQL, existing output columns must preserve matching order, names, and types; new columns may be appended at the end where supported. Never assume `CREATE OR REPLACE VIEW` lets you freely rename, drop, or reorder existing output columns.

For incompatible output changes, plan consumer migrations—such as creating a new versioned view, migrating consumers, and dropping the old view afterward.

### 7.4. Modifying functions

Functions are identified by name and signature (argument list/types). You can update the body with `CREATE OR REPLACE FUNCTION` when keeping a compatible signature:

```sql
CREATE OR REPLACE FUNCTION shop.order_line_total(
    p_quantity INTEGER,
    p_unit_price NUMERIC
)
RETURNS NUMERIC
LANGUAGE SQL
IMMUTABLE
AS $$
    SELECT p_quantity * p_unit_price;
$$;
```

Changing return types or parameter signatures may require creating a new function or dropping and recreating along a dependency plan. Functions can be called by views, triggers, or applications; audit all callers.

### 7.5. Changing data types and adding constraints

Example changing a column type:

```sql
ALTER TABLE shop.order_items
ALTER COLUMN quantity TYPE BIGINT
USING quantity::BIGINT;
```

Evaluate existing values, cast semantics, indexes, views, functions, and application types. A syntactically valid cast does not guarantee domain correctness.

Adding constraints on populated tables:

```sql
ALTER TABLE shop.order_items
ADD CONSTRAINT ck_order_items_quantity_positive
CHECK (quantity > 0) NOT VALID;

ALTER TABLE shop.order_items
VALIDATE CONSTRAINT ck_order_items_quantity_positive;
```

In PostgreSQL, `NOT VALID` on eligible constraints like FKs and CHECKs defers full historical validation on existing rows while enforcing the rule on new/updated writes per DBMS rules. `VALIDATE CONSTRAINT` then scans and validates existing rows. Check support for specific constraint types and PostgreSQL versions.

---

## 8. DROP: RESTRICT and CASCADE

Dropping objects requires the clearest understanding of dependencies.

### 8.1. DROP ... RESTRICT

```sql
DROP TABLE shop.customers RESTRICT;
```

`RESTRICT` refuses to drop the object if dependent objects still exist that would become invalid. This is the typical default in PostgreSQL when neither option is specified.

If `shop.orders` holds an FK referencing `shop.customers`, or a view depends on it, PostgreSQL rejects the drop and lists the blocking dependencies.

Do not treat that error as an annoyance to “force past”; it is a safeguard signaling that consumers and transition steps need review.

### 8.2. DROP ... CASCADE

```sql
DROP TABLE shop.customers CASCADE;
```

`CASCADE` drops the target object along with all dependent objects the DBMS determines must be removed. Exact effects depend on dependency types:

- Dependent views may be dropped.
- Dependent FK constraints may be dropped.
- Other dependent objects may be dropped transitively.

For instance, dropping a referenced parent table drops **the FK constraint on the child table**, without necessarily deleting the child table itself. Read DBMS notices carefully to know exactly what gets cascaded.

**Never use CASCADE solely because RESTRICT failed.** First inspect every dependent object and decide whether it must be preserved, migrated, or intentionally dropped.

### 8.3. Indexes and constraints owned by a table

When dropping a table, indexes and constraints belonging to that table itself are normally removed automatically with the table lifecycle. You do not need to manually drop each index/PK/constraint first.

This differs from independent objects referencing the table, such as views or FKs on other tables. Distinguish **table-owned components** from **external dependent objects**.

### 8.4. IF EXISTS does not replace dependency checks

```sql
DROP VIEW IF EXISTS shop.order_summary;
```

`IF EXISTS` merely avoids an error if the object is absent. It **does not** mean dropping the object is safe for business logic, nor does it bypass dependencies. `CASCADE` still carries its full behavior if specified.

In migrations, overusing `IF EXISTS` can hide schema drift where an environment diverges from expectations. Use it only as part of intentionally designed and tested idempotent workflows.

---

## 9. Inspecting Dependencies with PostgreSQL Catalogs

### 9.1. Why use catalogs?

PostgreSQL records metadata about tables, columns, constraints, functions, triggers, indexes, schemas, and dependencies in system catalogs. `information_schema` views offer a standardized perspective, yet do not surface every PostgreSQL-specific detail.

Catalogs help when:

- Auditing objects before dropping or renaming.
- Checking which views and constraints reference a table.
- Inventorying functions and triggers.
- Generating dependency diagrams.
- Verifying post-migration state.

Catalogs do not list consumers inside application source code, config files, or dynamic SQL strings.

### 9.2. Listing tables in schemas

```sql
SELECT
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema IN ('shop', 'reporting')
ORDER BY table_schema, table_name;
```

This lists tables and views visible to the current role; it omits object types such as functions, triggers, or sequences.

### 9.3. Inspecting columns and data types

```sql
SELECT
    table_schema,
    table_name,
    ordinal_position,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'shop'
ORDER BY table_name, ordinal_position;
```

This verifies table structural contracts. During migrations, capture before/after snapshots to diff changes.

### 9.4. Listing foreign keys

```sql
SELECT
    ns_src.nspname AS table_schema,
    src.relname AS table_name,
    con.conname AS constraint_name,
    src_col.attname AS column_name,
    ns_ref.nspname AS referenced_schema,
    ref.relname AS referenced_table,
    ref_col.attname AS referenced_column,
    cols.ord AS column_position
FROM pg_constraint AS con
JOIN pg_class AS src
  ON src.oid = con.conrelid
JOIN pg_namespace AS ns_src
  ON ns_src.oid = src.relnamespace
JOIN pg_class AS ref
  ON ref.oid = con.confrelid
JOIN pg_namespace AS ns_ref
  ON ns_ref.oid = ref.relnamespace
JOIN LATERAL unnest(con.conkey) WITH ORDINALITY AS cols(attnum, ord)
  ON TRUE
JOIN LATERAL unnest(con.confkey) WITH ORDINALITY AS refs(attnum, ord)
  ON refs.ord = cols.ord
JOIN pg_attribute AS src_col
  ON src_col.attrelid = src.oid
 AND src_col.attnum = cols.attnum
 AND NOT src_col.attisdropped
JOIN pg_attribute AS ref_col
  ON ref_col.attrelid = ref.oid
 AND ref_col.attnum = refs.attnum
 AND NOT ref_col.attisdropped
WHERE con.contype = 'f'
  AND ns_src.nspname = 'shop'
ORDER BY src.relname, con.conname, cols.ord;
```

Results reveal which table references which and preserve exact column pairing order, even for composite FKs. Because it queries PostgreSQL catalogs directly, it is less portable than `information_schema` views.

### 9.5. Listing triggers and called functions

```sql
SELECT
    event_object_schema,
    event_object_table,
    trigger_name,
    action_timing,
    event_manipulation,
    action_statement
FROM information_schema.triggers
WHERE event_object_schema = 'shop'
ORDER BY event_object_table, trigger_name;
```

`action_statement` shows which function a trigger calls. Still, detailed inspection of PostgreSQL functions and triggers may require system catalogs and appropriate privileges.

### 9.6. Inspecting direct dependencies with pg_depend

PostgreSQL's `pg_depend` catalog records inter-object dependencies. Helper functions render readable object descriptions:

```sql
SELECT
    pg_describe_object(d.classid, d.objid, d.objsubid)
        AS dependent_object,
    pg_describe_object(d.refclassid, d.refobjid, d.refobjsubid)
        AS referenced_object,
    d.deptype
FROM pg_depend AS d
WHERE d.refclassid = 'pg_class'::regclass
  AND d.refobjid = 'shop.orders'::regclass
ORDER BY dependent_object;
```

Results show direct catalog dependencies referencing `shop.orders`, including views/rules, constraints, or related internal objects; descriptions vary by object and dependency type.

Common `deptype` codes in PostgreSQL:

| Code | General meaning |
| --- | --- |
| `n` | Normal dependency: standard dependent object |
| `a` | Automatic dependency: object automatically handled when owning object is dropped |
| `i` | Internal dependency: tightly coupled internal sub-object |
| `e` | Extension dependency: object belonging to an extension |

These are general summaries, not an exhaustive reference of every dependency type or drop rule. Consult version-specific PostgreSQL docs before acting on specific dependency types.

**Limitation:** this query is not a full recursive graph traversal. It lists direct catalog rows referencing the target table; indirect dependencies and unrecorded references must be investigated separately.

### 9.7. Listing views in a schema

```sql
SELECT
    schemaname,
    viewname,
    definition
FROM pg_views
WHERE schemaname = 'shop'
ORDER BY viewname;
```

Reading definitions identifies source tables and columns. Materialized views have their own catalog/view; distinguish ordinary views from materialized views because storage and refresh semantics differ.

---

## 10. Safe Schema Evolution While Applications Are Running

### 10.1. Expand – migrate – contract

A common strategy rolls out breaking schema changes across three phases:

```mermaid
flowchart LR
    A["EXPAND<br/>Add new structure, keep old structure"]
    B["MIGRATE<br/>Switch consumers, backfill, reconcile"]
    C["CONTRACT<br/>Stop using and drop old structure"]
    A --> B --> C
```

**Expand:**

- Add new columns/tables/views.
- Retain old structures so running apps stay compatible.
- Add indexes/constraints safely for data scale.
- Deploy code capable of reading/writing new and old structures as needed.

**Migrate:**

- Backfill historical data.
- Switch consumers to the new structure.
- Verify row counts, NULLs, discrepancies, and query results.
- Monitor errors and rollback readiness.

**Contract:**

- Confirm zero consumers still use the old structure.
- Stop writing to the old structure.
- Drop obsolete columns/tables/views in a separate migration.
- Use `CASCADE` only when dependencies are fully understood and intentional.

### 10.2. Example: phased column rename

Suppose `orders.external_reference` must be renamed to `source_reference`.

A compatible rollout can follow:

1. Add `source_reference`.
2. Update the application to dual-write both columns during transition, or write one authoritative source with clear trigger/sync logic.
3. Backfill historical rows.
4. Reconcile both columns and switch read consumers to the new column.
5. Monitor to ensure no queries still reference the old column.
6. Drop the old column in a later migration.

Avoid leaving both columns as independent write sources for long; they risk drifting apart. Establish **one authoritative source of truth** during transition with clear sync rules.

### 10.3. Adding FKs on large tables

On large tables, adding an FK requires scanning existing data and can disrupt live traffic. PostgreSQL supports a phased rollout using `NOT VALID` followed by `VALIDATE CONSTRAINT`:

```sql
ALTER TABLE shop.order_items
ADD CONSTRAINT fk_order_items_product
FOREIGN KEY (product_id)
REFERENCES shop.products(product_id)
NOT VALID;

ALTER TABLE shop.order_items
VALIDATE CONSTRAINT fk_order_items_product;
```

Before using this, verify existing data, PostgreSQL version, lock duration, and live load. `NOT VALID` does not skip validation on new writes; it defers checking all pre-existing rows per PostgreSQL rules.

### 10.4. Creating indexes on live tables

PostgreSQL supports:

```sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON shop.orders(created_at);
```

`CONCURRENTLY` avoids holding locks that block concurrent `INSERT`/`UPDATE`/`DELETE` while building the index, though it takes longer and has constraints. Notably, `CREATE INDEX CONCURRENTLY` cannot run inside a standard transaction block.

Consequently, not every migration can be wrapped wholesale in `BEGIN ... COMMIT`. Migration tooling must support running non-transactional steps where required.

---

## 11. Dependencies and Rollback Ordering

### 11.1. Creation and deletion order are usually opposites

If `view A` depends on `table B`, normally:

- Create B before A.
- When dropping, drop A before B—or use `CASCADE` if cascading deletion is explicitly approved.

If a trigger depends on a function, the function must exist before creating the trigger. When removing, drop the trigger before the function if nothing else uses the function.

### 11.2. Migration rollbacks are not always mechanical reverse DROPs

A migration lifecycle might:

- Add a column and backfill data.
- Cut the app over to the new column.
- Accumulate new writes over several days.
- Drop the old column afterward.

Simply executing `DROP COLUMN` in reverse would destroy newly written data. Rollbacks need **data restoration or reverse-sync plans** if reverting to an older release.

Some changes are inherently irreversible (e.g., dropping data or lossy conversions). Maintain backups, **compensating migrations**, and clear points of no return.

### 11.3. Transactional DDL and exceptions

PostgreSQL supports transactional DDL for many statements, letting related schema changes commit or roll back atomically.

Still, certain commands cannot run inside transaction blocks, such as `CREATE INDEX CONCURRENTLY`. Long-running or lock-heavy operations may also need separate handling.

**Never claim “all DDL is transactional” or “every migration can always roll back.”** Verify each statement and DBMS version.

---

## 12. Ownership and Access Privileges Are Part of the Lifecycle

### 12.1. Owner vs. privileges

The **owner** is the role owning an object with management authority per PostgreSQL rules. **Privileges** are rights granted to other roles, such as `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or `EXECUTE`.

Example:

```sql
GRANT USAGE ON SCHEMA shop TO app_reader;
GRANT SELECT ON shop.orders TO app_reader;
GRANT SELECT ON shop.order_items TO app_reader;

GRANT USAGE ON SCHEMA shop TO app_writer;
GRANT SELECT, INSERT, UPDATE ON shop.orders TO app_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON shop.order_items TO app_writer;
```

`USAGE` on a schema permits resolving object names within that schema per granted object privileges; it does not automatically grant `SELECT` on every table. Schema and object privileges must be managed distinctly.

### 12.2. Default privileges

Newly created objects in a schema do not automatically inherit every grant assigned to older objects. Configure default privileges for the object-creating role:

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE app_owner
IN SCHEMA shop
GRANT SELECT ON TABLES TO app_reader;
```

Default privileges bind to a specific **creator role** and schema; do not assume one role's defaults apply automatically to objects created by other roles.

### 12.3. Changing owners or dropping roles

Every object has an owner. Before transferring ownership, adjusting grants, or dropping a role, check:

- Which objects does the role own?
- Does it own schemas, functions, sequences, or extensions?
- Are existing grants still needed?
- Which applications or jobs connect as this role?

PostgreSQL refuses to drop a role that still owns objects or holds privileges/dependencies; transfer ownership or clean up grants intentionally first. Avoid broad commands like `DROP OWNED` without a full inventory because their blast radius can extend far beyond a single table.

### 12.4. Securing search_path and functions

Functions run with invoker or definer privileges as declared. `SECURITY DEFINER` functions require special care around privileges, `search_path`, and object resolution to prevent spoofing objects via untrusted schemas.

A secure function needs:

- Dedicated least-privilege owner.
- Controlled schema placement.
- Fully qualified object names or a pinned safe `search_path`.
- No untrusted roles allowed to create objects in schemas appearing in sensitive search paths.
- Tests covering call privileges and data access boundaries.

This ties object lifecycles directly to security and operations.

---

## 13. Hard-to-See Dependencies

### 13.1. Dynamic SQL in functions

Example:

```sql
CREATE FUNCTION shop.read_table_by_name(p_table TEXT)
RETURNS SETOF RECORD
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT * FROM ' || quote_ident(p_table);
END;
$$;
```

This function picks the target table at runtime. The DBMS cannot pre-register every potential table as a static catalog dependency.

Besides hidden dependencies, constructing object names from inputs requires strict allowlisting/schema checks and authorization. `quote_ident` safely quotes syntax, yet **does not** verify whether the caller is authorized to read arbitrary tables.

### 13.2. String-based function bodies

In PostgreSQL, many functions store their bodies as text strings. Dependencies on objects referenced inside string bodies are not always tracked as thoroughly as view dependencies. SQL-standard function bodies parsed at creation time where supported can exhibit different dependency tracking.

Therefore, before modifying tables or functions, search function source code, batch jobs, and application codebases—do not rely solely on `pg_depend`.

### 13.3. Object names stored outside the database

An external job scheduler might run:

```text
REFRESH MATERIALIZED VIEW reporting.daily_order_counts;
```

The DBMS has no visibility into external scheduler configs. Dropping the materialized view may succeed without catalog dependency errors, only for the next scheduled job to fail.

Similarly, ORMs, BI dashboards, notebooks, SQL scripts, and ETL pipelines embed table and view names in code or config.

### 13.4. Data-level dependencies differ from schema dependencies

A report can depend on the **business meaning** of data rather than a direct schema link. For example, a revenue report filters `PAID` orders without directly referencing a payments table because records were synced elsewhere.

That is domain dependency / data lineage. Managing it requires data catalogs, metric docs, owners, and tests—not just DBMS metadata.

---

## 14. Managing Migrations and Schema Versions

### 14.1. Migrations are versioned changes

A migration should document:

- Unique ID / version.
- Goal and rationale.
- Objects added, modified, or dropped.
- Execution order.
- Preconditions and postconditions.
- Verification steps.
- Lock/data risks.
- Rollback or recovery plan.

Illustrative migration names:

```text
V001__create_shop_schema.sql
V002__add_order_status.sql
V003__create_order_summary_view.sql
V004__add_orders_customer_created_index.sql
V005__deprecate_old_order_view.sql
```

This naming scheme is illustrative, not mandatory for PostgreSQL or specific migration tools.

### 14.2. Never casually edit already-applied migrations

If `V002` already ran in an environment, modifying `V002` in source control causes fresh environments to diverge from existing ones. Always add a new migration for fixes; migration tools often store checksums specifically to detect altered applied files.

### 14.3. Schema drift

**Schema drift** occurs when live database structure diverges from migration code or expected definitions:

- One environment has an ad-hoc column added manually.
- Production is missing an index.
- A constraint was disabled or left unvalidated.
- A view was edited directly without a migration.
- Function versions differ across environments.

Compare metadata regularly and route all DDL through controlled migrations; avoid ad-hoc manual production edits as a routine path.

### 14.4. Pre/post-migration verification template

A practical checklist:

1. Verify connected database, schema, and role.
2. Check current migration version.
3. Inventory affected objects and dependencies.
4. Check existing data for keys, NULLs, and duplicates.
5. Execute migrations in order within lock budgets.
6. Verify structure, constraints, indexes, views, triggers, and grants.
7. Run sample business queries.
8. Monitor application errors, query latency, and replication lag.
9. Record outcomes and update documentation.

---

## 15. Example: Replacing an Old View with a New View

Suppose the application uses `shop.order_summary`, and we want to add `customer_email`.

### 15.1. Check the current definition

```sql
SELECT schemaname, viewname, definition
FROM pg_views
WHERE schemaname = 'shop'
  AND viewname = 'order_summary';
```

Read the definition and identify consumers before making changes.

### 15.2. Compatible replacement

If appending a column at the end satisfies `CREATE OR REPLACE VIEW` rules:

```sql
CREATE OR REPLACE VIEW shop.order_summary AS
SELECT
    o.order_id,
    o.status,
    o.created_at,
    c.customer_id,
    c.full_name AS customer_name,
    c.email AS customer_email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
```

Existing consumers selecting explicit column names continue working. Consumers using `SELECT *` or positional column counts must still be checked.

### 15.3. Incompatible changes

If you need to rename or drop old columns, create a versioned view:

```sql
CREATE VIEW shop.order_summary_v2 AS
SELECT
    o.order_id,
    o.status AS order_status,
    o.created_at,
    c.customer_id,
    c.full_name AS customer_name,
    c.email AS customer_email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
```

Migrate consumers to `order_summary_v2`, monitor usage of the old view, and drop the old view only once no dependencies remain. Renaming the old view to an archive name can help in some workflows, provided dependencies and grants are reviewed.

---

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating schemas as databases | Mismanaging namespaces and permissions | Distinguish databases, schemas, and objects |
| Thinking tables are the entire schema | Overlooking views, indexes, functions, triggers, types | Inventory all relevant object types |
| Creating views before source tables | DDL fails due to missing dependencies | Create sources first, consumers second |
| Dropping tables with CASCADE to “clean up fast” | Unintentionally drops dependent views/constraints/objects | Inspect dependencies and try RESTRICT first |
| Assuming RESTRICT catches every app reference | Dynamic SQL/jobs/ORMs are invisible to catalogs | Audit source code, schedulers, and data lineage |
| Renaming columns without migrating consumers | Existing apps fail at runtime | Use expand–migrate–contract |
| Assuming CREATE OR REPLACE VIEW alters any column freely | Output column compatibility restrictions apply | Use a versioned view for breaking changes |
| Dropping functions called by triggers | Triggers or writes fail | Inspect and remove triggers/consumers in order |
| Forgetting to refresh materialized views | Reports show stale data | Set refresh schedules, SLAs, and reconciliation |
| Assuming FKs auto-create child indexes | Queries/deletes/updates may be slow | Evaluate dedicated indexes per workload |
| Dropping a role while it still owns objects | Command fails or impacts many objects | Inventory and transfer ownership/grants first |
| Using IF EXISTS to mask schema drift | Migrations overlook environment divergence | Verify state before and after migrations |
| Editing old already-applied migrations | Environments end up with different schemas | Create a new versioned migration |
| Assuming all DDL rolls back | Some commands have transaction restrictions | Check each statement and deployment plan |
| Skipping checks on external database consumers | Jobs or apps fail after drops | Audit consumers and dependency docs |
| Assuming CASCADE deletes all linked tables | Misunderstanding actual cascade scope | Read specific dependencies and DBMS notices |
| Backing up tables only, skipping functions/views/schemas | Restores cannot recreate app behavior | Back up/restore full schemas, metadata, and configs |

---

## 17. Applied Exercises

### Exercise 1 — Classify objects

A system contains `customers`, `orders`, `order_summary`, `idx_orders_created`, `set_updated_at()`, and `trg_orders_updated_at`.

**Task:** Classify each object and describe what depends on what.

**Hint:**

- `customers`, `orders`: tables.
- `order_summary`: view.
- `idx_orders_created`: index on `orders`.
- `set_updated_at()`: function.
- `trg_orders_updated_at`: trigger attached to `orders` calling the function.

### Exercise 2 — Determine creation order

A view joins tables A and B; table B has an FK referencing table C; a trigger on A calls function F.

**Task:** Propose a basic creation order.

**Hint:** Create required schemas/types first; create C then B; create A; create F before the trigger; finally create the trigger and view once source tables exist. If circular dependencies exist, split into steps or redesign.

### Exercise 3 — RESTRICT or CASCADE?

Table `customers` is referenced by an FK on `orders` and read by view `customer_orders`.

**Questions:** What happens with `DROP TABLE customers RESTRICT`? Which objects could `CASCADE` affect?

**Hint:** RESTRICT rejects the drop while dependencies exist. CASCADE can drop the dependent view and FK constraint; dropping the FK does not delete the `orders` table itself. Confirm exact notices from the DBMS.

### Exercise 4 — Appending a column to a view

An app runs `SELECT order_id, status FROM shop.order_summary`. The team wants to append `customer_email` at the end of the view.

**Task:** Why might `CREATE OR REPLACE VIEW` fit better than drop/recreate? Which consumers still need checking?

**Hint:** Keeping existing columns with identical names, order, and types while appending at the end fits PostgreSQL's rules. Consumers using `SELECT *`, serializers, or positional column contracts still require checking.

### Exercise 5 — Is the dependency catalog sufficient?

A function builds dynamic SQL from a table-name parameter. `pg_depend` does not list the specific tables it will access.

**Questions:** Why? What else must be audited?

**Hint:** Table names resolve only at runtime, so catalogs cannot know all runtime inputs. Audit function source code, callers, configs, permissions, and jobs; enforce object name allowlists.

### Exercise 6 — Zero-downtime column rename

An app needs to rename `external_reference` to `source_reference` while multiple app versions run concurrently.

**Task:** Propose an expand–migrate–contract workflow.

**Hint:** Add the new column, deploy compatible code with one clear write authority, backfill, reconcile, switch read consumers, monitor, then drop the old column in a separate migration.

### Exercise 7 — Stale materialized view

`orders` received new orders, yet reports from `daily_order_counts` have not changed.

**Questions:** Is this necessarily a dependency bug? What action is needed and what should be checked?

**Hint:** Materialized views store results as of the last refresh, so data may simply be unrefreshed. Run refresh per schedule/workflow; check definition, privileges, refresh timing, and acceptable lag.

### Exercise 8 — Triggers and functions

An `UPDATE` on `orders` fails after the trigger function's signature changed.

**Task:** Explain the dependency chain and how to deploy changes safely.

**Hint:** The trigger invokes the function with a matching signature; altering the signature can break the trigger. Create a new versioned function or update the trigger in a controlled migration, testing before retiring the old function.

### Exercise 9 — Indexes and FKs

`order_items` has an FK `product_id` referencing `products`, yet queries filtering line items by `product_id` are slow.

**Questions:** Why might the FK not have created an index on `order_items`? What should be done?

**Hint:** PostgreSQL does not auto-index referencing columns just for having an FK. Measure the workload and create an index on `order_items(product_id)` if warranted.

### Exercise 10 — Schema cleanup and backups

The team wants to drop an old schema after migrating the application to a new schema.

**Task:** List minimum checks before dropping.

**Hint:** Inventory objects and dependencies, app/job/BI consumers, data retention needs, grants/owners, migration state, backup/restore readiness, drop cascade impacts, and rollback plan.

---

## 18. Pre-Schema-Change Self-Check Table

| Question | Required evidence |
| --- | --- |
| Which database/schema does the object belong to? | Qualified name and confirmed environment |
| What owner and privileges does it have? | Owning role, grants, default privileges |
| Which objects does it depend on? | Dependency catalog and related code/consumers |
| Which objects depend on it? | Views, FKs, triggers, functions, jobs, and reports |
| Is the change backward-compatible with old consumers? | API/SQL contracts, application tests |
| Does the DDL require special locks or transaction handling? | Duration estimate and command prerequisites |
| Does existing data satisfy new constraints? | Checks for NULLs, duplicates, orphan FKs, value domains |
| Is there a versioned migration? | Script, order, checksum, and applied history |
| Is there a rollback/restore plan? | Backups, compensating migrations, point-of-no-return notes |
| Are post-migration checks defined? | Objects, grants, queries, data, performance |
| Are deprecated objects handled? | Consumers migrated and telemetry confirmed |
| Do derived objects need refresh/rebuild? | Refresh schedule, reconciliation, and SLA |

---

## 19. Key Takeaways

A live database is **an ecosystem of interdependent objects**, not an isolated pile of tables.

- A **schema** is a namespace; **schema objects** include tables, views, materialized views, indexes, constraints, sequences, functions, triggers, types, and many other components.
- **Dependencies** capture which objects require which others. Create sources before consumers; when removing, handle consumers before sources or use `CASCADE` deliberately.
- **RESTRICT** guards against dropping objects with DBMS-tracked dependencies; **CASCADE** transitively removes dependent objects/constraints. Neither replaces checking external database consumers.
- **Catalogs** inspect metadata yet miss dynamic SQL, application code, jobs, and BI references.
- **Safe migrations** typically follow expand–migrate–contract, verifying data, permissions, locks, compatibility, and recoverability.
- **Object lifecycles** require ownership, access control, documentation, testing, deprecation, and controlled removal.

Understanding schema object lifecycles and dependencies enables learners to design, evolve, and operate databases safely. This forms the bridge connecting relational models, SQL, keys, and integrity constraints with transactions, concurrency, indexing, backups, and data warehouse operations in **DATABASE_FUNDAMENTALS**.
