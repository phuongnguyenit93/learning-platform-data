# Object Dependencies and the Impact of Schema Changes

## 1. A small change can affect many components

In a relational database, a **schema** describes data structures: tables, columns, data types, keys, constraints, indexes, views, and related objects. An object rarely exists in complete isolation. One table may be referenced by another table's foreign key; a column may appear in views, indexes, query predicates, stored procedures, or reports.

An **object dependency** is a relationship in which one object or component requires the existence, structure, or specific behavior of another object to continue functioning correctly.

For example, an application has a `customers` table with a `full_name` column. The team wants to rename the column to `display_name`. A single `ALTER TABLE` statement can affect:

- Views reading customer names.
- SQL queries in APIs, batch jobs, reports, or mobile apps.
- ORM/JPA mappings declaring the `full_name` column name.
- Indexes, triggers, constraints, or functions referencing the column.
- Data sync pipelines, CDC (change data capture), and analytics tables.
- Older application versions still running during deployment.

A database management system (DBMS) can detect and block **some** changes that break dependencies registered in its metadata, yet it cannot guarantee detecting every reference living outside the database.

**Lesson goal:** understand how dependencies form, distinguish DBMS-known dependencies from application-layer dependencies, predict the impact of DDL, and build a safe, verifiable schema-change workflow.

## 2. Example schema: customers and orders

The following examples favor **PostgreSQL** because of its clear support for `CREATE SCHEMA`, dependency types, and metadata inspection tools. The concepts apply to SQL Server, MySQL/MariaDB, Oracle, and SQLite, though DDL syntax, transaction management, and dependency behavior may differ.

Create a dedicated practice schema:

~~~sql
CREATE SCHEMA shop;

CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES shop.customers (customer_id)
        ON DELETE RESTRICT
);

CREATE INDEX idx_orders_customer_id
    ON shop.orders (customer_id);

CREATE VIEW shop.customer_order_totals AS
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_spent
FROM shop.customers AS c
LEFT JOIN shop.orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name;
~~~

Insert sample data:

~~~sql
INSERT INTO shop.customers (full_name, email)
VALUES
    ('An', 'an@example.test'),
    ('Binh', 'binh@example.test');

INSERT INTO shop.orders (customer_id, total_amount)
SELECT customer_id, 750000
FROM shop.customers
WHERE email = 'an@example.test';

SELECT customer_id, full_name, order_count, total_spent
FROM shop.customer_order_totals
ORDER BY customer_id;
~~~

In this example:

- `customers.customer_id` is the primary key and the referenced key.
- `orders.customer_id` is a foreign key pointing to `customers.customer_id`.
- `fk_orders_customer` is the constraint protecting referential integrity.
- `idx_orders_customer_id` is an index supporting customer-related queries and operations on the orders table.
- `customer_order_totals` is a view depending on the tables and columns used in its `SELECT` query.
- Application code querying `customer_order_totals` also depends on the view's **output column interface**.

**Note:** PostgreSQL automatically creates indexes for primary keys and `UNIQUE` constraints, but does not automatically create an index on **the referencing column of a foreign key** (`orders.customer_id`). Hence this example creates that index explicitly.

## 3. Reading a dependency graph

Key relationships can be drawn as a directed graph: **an object at the tail of an arrow depends on the object at the head of the arrow**.

~~~text
shop.customer_order_totals (VIEW)
        |                       |
        v                       v
shop.customers             shop.orders
  | customer_id                 | customer_id
  | full_name                   | total_amount
  |                             |
  +<---- FK fk_orders_customer -+
                                |
                  idx_orders_customer_id
                  (INDEX on orders.customer_id)

Application / ORM / API / reports / ETL
       |           |          |
       +-----------+----------+
                   v
        Table, column, view, or
        result format in use
~~~

The diagram above illustrates the concepts, not an exhaustive dump of PostgreSQL metadata. When analyzing a change, ask in two directions:

1. **Upstream:** which objects or columns does the current object rely on?
2. **Downstream:** which objects, queries, or systems rely on the object or column about to change?

A view depends on base tables, while a report depends on the view. Dropping a column in a base table can cascade impacts across multiple layers.

## 4. Types of dependencies to recognize

| Type | Example | Does the DBMS know about it? | Risk when changed |
| --- | --- | --- | --- |
| Foreign key | `orders.customer_id` references `customers.customer_id` | Usually yes, via constraint catalogs | Dropping/modifying key breaks referential integrity |
| View | `customer_order_totals` reads `customers.full_name` | Usually yes, depending on DBMS and view type | View fails to create/run or changes output columns |
| Index | `idx_orders_customer_id` on `orders.customer_id` | Yes | Index gets dropped, becomes obsolete, or changes performance |
| Constraint | `CHECK (total_amount >= 0)`, `UNIQUE(email)` | Yes | Invalid data or failing writes |
| Generated / default / sequence | Identity, generated columns, default expressions | Yes or partially, depending on DBMS | Key generation or column computation breaks |
| Trigger / function / stored procedure | Audit logging, totals, validation logic | Static dependencies may be tracked; dynamic SQL is hard to detect | Errors appear only at runtime |
| Application / ORM | `@Column(name = "full_name")`, backend SQL queries | Usually **no** | Query failures, deserialization bugs, write errors |
| ETL, CDC, reports, BI | Pipelines reading `full_name` | Usually **no** | Broken pipelines, wrong numbers, schema drift |
| Access permissions | `GRANT SELECT` on tables/columns/views | Metadata exists, though behavior depends on system | Apps or roles lose read access |
| Backups, replicas, external integrations | Consumers expecting a schema format | Only partially known, mostly outside catalogs | Sync or restore fails expectations |

Distinguish **structural dependencies** from **behavioral dependencies**:

- Structural dependency: a foreign key requires a referenced key; a view is declared using a specific column. The DBMS can record these directly.
- Behavioral dependency: application code expects a result field named `full_name`; a report assumes `email` is never `NULL`; an app expects the query to stay fast. The DBMS usually lacks the information to enforce those expectations.

For example, changing only the count or types of columns returned by `SELECT *` can remain completely valid SQL, yet break application code reading columns by position or alter JSON serializer output. The DBMS cannot infer that as a business bug.

## 5. Impact of each type of schema change

Not all changes carry the same risk. Consider common DDL operations:

| Change | Impact to evaluate |
| --- | --- |
| Add a nullable column | Usually low impact on queries listing columns; can affect `SELECT *`, positional `INSERT ... VALUES`, schema sync, and models |
| Add a `NOT NULL` column | Existing rows lack values; requires a valid default/backfill or staged rollout |
| Rename a column | Views/triggers may be auto-updated or blocked by the DBMS; old SQL, DTOs, ORMs, and reports can break |
| Change a column's type | Existing data may fail conversion; value compatibility, indexes, constraints, locks, and performance change |
| Drop a column | Column data is lost and references break; hard to recover without a copy |
| Drop a table | Breaks foreign keys, views, reports, applications; data is lost |
| Add/modify a foreign key | Existing data must be valid; writes/deletes may fail or cost more |
| Add `UNIQUE` | Fails if duplicates exist; previously valid inserts/updates may now be rejected |
| Add/modify `CHECK` | Historical data and future writes may violate it |
| Create/drop an index | Impacts read/write speed, storage, and locking; does not necessarily change logical output |
| Modify a view | May alter output column names, types, or order; downstream view users are affected |
| Rename/drop a schema | All schema-qualified identifiers and related permissions must be checked |

From a compatibility perspective, there are three categories:

- **Backward compatible:** changes where running application versions can still read/write with preserved meaning. Adding a nullable column is often a candidate, though never blindly safe with `SELECT *` or positional inserts.
- **Requires coordinated transition:** e.g., renaming columns, splitting tables, changing keys, changing types. Requires a phase where both structures coexist or data migrates.
- **Clearly breaking:** dropping columns/tables, tightening constraints while invalid data exists, unconvertible type changes.

Assessments must consider **schema, existing data, and live application versions**, not DDL syntax alone.

## 6. RESTRICT, CASCADE, and DBMS-managed dependencies

In PostgreSQL, dropping an object can hit dependencies recorded in the system catalog. By default, many `DROP` commands follow **`RESTRICT`**: refusing the drop when protected dependent objects exist.

The following examples are solely for understanding behavior in a **test database**—never apply them directly to production:

~~~sql
-- In PostgreSQL: view customer_order_totals depends on full_name.
-- The DBMS rejects dropping the column while that view still depends on it.
ALTER TABLE shop.customers
DROP COLUMN full_name RESTRICT;
~~~

Adding `CASCADE` tells PostgreSQL to also drop **corresponding dependent objects**, such as views:

~~~sql
-- Illustrates a dangerous side effect; do not run if you want to keep the view!
ALTER TABLE shop.customers
DROP COLUMN full_name CASCADE;
~~~

Key points:

- `CASCADE` does not mean "update all references to stay compatible"; it typically **drops dependent objects** managed by the DBMS.
- `CASCADE` does not touch Java code, ORM mappings, dashboards, or ETL jobs outside the DBMS.
- Some internal dependencies, such as indexes tied strictly to a column, may be dropped automatically by the DBMS when dropping the column even without `CASCADE`; exact scope depends on the DBMS.
- `ON DELETE CASCADE` on a **foreign key** is a different mechanism: it governs **deleting data rows** when a parent row is deleted, not dropping schema objects. Never confuse the two `CASCADE` concepts.

Another notable operation is renaming a column:

~~~sql
-- Illustration in PostgreSQL:
ALTER TABLE shop.customers
RENAME COLUMN full_name TO display_name;
~~~

PostgreSQL can automatically update catalog-tracked references inside a view so the view keeps running; however, **the output column name exposed by the view may still retain the old name**. Application code querying `shop.customers.full_name` directly will fail after the rename. Other DBMSs may require editing/rebuilding views or handle dependencies differently.

Therefore, **a DDL statement succeeding does not prove all consumers remain compatible**.

## 7. Discovering dependencies before making changes

Combine **DBMS metadata** with searching for references in source code and external systems.

### 7.1. Inspecting column structures and constraints

`information_schema` provides a standardized metadata interface across many SQL engines, though support levels and permission filtering differ.

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'shop'
  AND table_name = 'customers'
ORDER BY ordinal_position;
~~~

Find tables referencing `shop.customers` in PostgreSQL via the system catalog:

~~~sql
SELECT
    con.conname AS foreign_key_name,
    con.conrelid::regclass AS referencing_table,
    con.confrelid::regclass AS referenced_table
FROM pg_constraint AS con
WHERE con.contype = 'f'
  AND con.confrelid = 'shop.customers'::regclass
ORDER BY referencing_table::text, foreign_key_name;
~~~

On our sample schema, this query identifies `fk_orders_customer` from `shop.orders` to `shop.customers`.

### 7.2. Finding dependent views

In PostgreSQL, find views referencing a table via metadata:

~~~sql
SELECT
    view_schema,
    view_name,
    table_schema,
    table_name
FROM information_schema.view_table_usage
WHERE table_schema = 'shop'
  AND table_name = 'customers'
ORDER BY view_schema, view_name;
~~~

Results depend on permissions/ownership and the metadata scope visible to the current account; never treat an empty list from a low-privilege user as proof that no dependencies exist.

To read a specific view's definition in PostgreSQL:

~~~sql
SELECT pg_get_viewdef('shop.customer_order_totals'::regclass, TRUE);
~~~

PostgreSQL offers catalogs such as `pg_depend`, `pg_rewrite`, `pg_constraint`, `pg_class`, `pg_attribute`, and `pg_trigger` for deeper analysis. However, `pg_depend` stores many internal dependency types and requires understanding `deptype`, OIDs, and rewrite rules; do not treat a plain column-name text filter or simple catalog join as a complete dependency map.

DBMS admin tools often provide "Dependencies / Dependents," "View Definition," "Referenced by" panels, or dedicated system queries. These supplement metadata inspection, yet you must still search the application layer.

### 7.3. Finding references unknown to the DBMS

For example, when planning to rename `full_name` to `display_name`, search application source, tests, scripts, and configs for:

~~~text
full_name
customers.full_name
SELECT *
INSERT INTO customers VALUES (...)
@Column(name = "full_name")
"full_name" in DTO / serializer / API contract
field name in forms, reports, dashboards, ETL, BI
CDC mapping definition or analytics tables
~~~

Dynamically constructed SQL, queries inside stored procedures, or configs in another service may not show up in a single-repository string search.

For multi-application systems, maintain an inventory of **consumers** and active versions: backends, workers, mobile apps, reports, public APIs, batch jobs, CDC, replicas, and partner integrations. Checking query logs and live traffic helps uncover poorly documented access paths.

### 7.4. Building an impact map

Before altering a critical column, write down an impact matrix:

| Component | Depends on | Required change | How to verify |
| --- | --- | --- | --- |
| `shop.customer_order_totals` | `customers.full_name` | Switch to new column or create a v2 view | Inspect definition, query view |
| Profile read API | SQL and JSON customer name | Update query/mapping, preserve API contract if needed | Integration/API tests |
| Customer batch writer | `INSERT`/`UPDATE` on `full_name` | Write both columns during transition | Run job on test data |
| Revenue dashboard | View or BI schema | Switch data source/alias | Reconcile numbers |
| CDC/warehouse | Column list, event schema | Update mapping and test replay | Verify events & target data |
| Old app versions | Old column | Keep old column until old versions drain | Monitor traffic/deployments |

## 8. Safe changes with the Expand → Migrate → Contract pattern

Suppose `customers.full_name` must be renamed to `display_name` in a continuously running system. Renaming directly would break older running apps. A multi-phase rollout lets both application versions operate safely during transition.

### Phase A — Expand: add compatible new structure

Add the new **nullable** column:

~~~sql
ALTER TABLE shop.customers
ADD COLUMN display_name TEXT;
~~~

At this point `full_name` and the old view still exist. Old application code does not need immediate changes.

Do not rush to run:

~~~sql
-- Unsuitable without existing data or a valid DEFAULT:
ALTER TABLE shop.customers
ADD COLUMN display_name TEXT NOT NULL;
~~~

On a populated table, existing rows lack `display_name`, so the operation fails. `DEFAULT` can help in certain changes, but never invent dummy values just to satisfy a constraint.

### Phase B — Migrate: backfill data and upgrade applications

Backfill existing data:

~~~sql
UPDATE shop.customers
SET display_name = full_name
WHERE display_name IS NULL;
~~~

On large tables, a single full-table `UPDATE` generates heavy write I/O, WAL/redo logs, and locks. Consider batching by primary key with progress and lag monitoring. The single statement above fits learning on a small table.

During the transition window, **applications writing or updating records must maintain both columns** until no old consumers remain. Illustrative statement:

~~~sql
UPDATE shop.customers
SET
    full_name = 'An Nguyen',
    display_name = 'An Nguyen'
WHERE customer_id = 1;
~~~

Some teams use temporary triggers or a shared data-access layer to synchronize both columns. Whichever method you choose, establish which column is authoritative if they ever differ and avoid overwriting newer writes with stale backfill data.

During this phase you can also add a **versioned view** for consumers to adopt gradually while keeping the old view intact:

~~~sql
CREATE VIEW shop.customer_order_totals_v2 AS
SELECT
    c.customer_id,
    c.display_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_spent
FROM shop.customers AS c
LEFT JOIN shop.orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.display_name;
~~~

Old consumers keep reading `shop.customer_order_totals`, while new consumers adopt `shop.customer_order_totals_v2` with `display_name`. This is an example of **versioning a data interface**.

Note that PostgreSQL does not allow `CREATE OR REPLACE VIEW` to arbitrarily rename existing output columns at the same positions; creating a new v2 view avoids breaking the old view's contract.

### Phase C — Verify data and tighten constraints

Once all writers populate `display_name` and backfill finishes, check for missing or mismatched values:

~~~sql
SELECT COUNT(*) AS missing_display_name
FROM shop.customers
WHERE display_name IS NULL;

SELECT COUNT(*) AS inconsistent_names
FROM shop.customers
WHERE display_name IS DISTINCT FROM full_name;
~~~

Both queries should return `0` under our sync rule. If discrepancies appear, investigate root causes rather than arbitrarily picking one side as truth.

Once data is guaranteed non-`NULL` and all writers uphold that invariant, tighten the constraint:

~~~sql
ALTER TABLE shop.customers
ALTER COLUMN display_name SET NOT NULL;
~~~

On large tables, tightening a constraint may scan the table or acquire significant locks. PostgreSQL offers staged techniques (such as `CHECK ... NOT VALID` followed by `VALIDATE CONSTRAINT` where appropriate), though constraint optimization, lock types, and runtimes depend on the exact version and DDL. Test on representative data and deployment tools before applying.

### Phase D — Contract: remove legacy structure when no dependencies remain

Only after every app, report, job, and view has switched to the new column should you remove the old structure. In our sample schema, the old view still uses `full_name`, so drop it first:

~~~sql
-- Illustrates cleanup AFTER all consumers have migrated:
DROP VIEW shop.customer_order_totals;

ALTER TABLE shop.customers
DROP COLUMN full_name;
~~~

These commands remove the old interface and the old column's data; run them only after completing dependency audits and data-recovery checks. If any other dependent object remains, the DBMS may reject `DROP COLUMN`.

Complete transition flow:

~~~text
Old version:
customers(full_name)
    |
    +--> old view, old API

EXPAND:
customers(full_name, display_name NULL)
    |
    +--> old API still works

MIGRATE:
backfill + writers write both columns
    |
    +--> old view, v2 view
    +--> consumers switch to display_name one by one

VALIDATE:
verify data, eliminate write gaps, add NOT NULL when ready

CONTRACT:
confirm old consumers have stopped
    |
    +--> drop old view, drop full_name
    +--> only new contract remains
~~~

In rolling deployments, never begin `CONTRACT` as soon as the first new instance goes live; older instances, queue workers, mobile clients, or partners may still be using the old schema.

## 9. Backward compatibility, forward compatibility, and data contracts

**Backward compatibility** in schema rollouts typically means older application versions continue working against the new schema for a transition period. **Forward compatibility** means new components can operate against the prior schema when required by the rollout plan.

Practical questions:

- Can an old app instance still `INSERT` after a new column is added?
- Can the new app read records created before backfill completed?
- Will a job re-run with an older binary fail because it references a dropped column?
- Must an API's JSON property name stay unchanged even if the physical DB column changes?
- Should a view serve as a **stable interface** shielding consumers from underlying table refactors?

**Database column names do not have to match API field names.** For instance, you can rename `full_name` to `display_name` in the database while still serving `"fullName"` in JSON per the API contract, provided adapters/mappings are updated consistently. That provides a valuable isolation layer between storage schemas and consumers.

Conversely, using `SELECT *` in an API can alter returned columns whenever a table gains a column. Prefer explicitly listing public columns:

~~~sql
SELECT customer_id, full_name, email
FROM shop.customers
WHERE customer_id = 1;
~~~

After schema changes, update mappings intentionally; never let internal storage changes silently alter public interfaces.

## 10. Impact on data and integrity

### 10.1. Changing data types can lose information

A statement like:

~~~sql
-- Illustrative only: PostgreSQL may require casts and data validation.
ALTER TABLE shop.customers
ALTER COLUMN full_name TYPE VARCHAR(20);
~~~

risks failing on names longer than 20 characters or violating business requirements. Type changes can force the DBMS to rewrite the table, rebuild indexes, or hold locks for an extended period.

Before narrowing a size limit, inspect actual data:

~~~sql
SELECT
    MAX(CHAR_LENGTH(full_name)) AS max_length,
    COUNT(*) FILTER (WHERE CHAR_LENGTH(full_name) > 20) AS too_long_count
FROM shop.customers;
~~~

`FILTER` here is modern PostgreSQL/SQL syntax not supported by every DBMS. A widely portable alternative is `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`.

### 10.2. New constraints can fail on existing data

Suppose emails must now be unique. Existing data might contain duplicate emails, causing immediate `UNIQUE` creation to fail:

~~~sql
SELECT
    email,
    COUNT(*) AS duplicate_count
FROM shop.customers
WHERE email IS NOT NULL
GROUP BY email
HAVING COUNT(*) > 1;
~~~

Clean duplicates first before adding the constraint. Similarly, adding `FOREIGN KEY` requires checking orphan rows; adding `NOT NULL` requires resolving missing values; adding `CHECK` requires auditing existing rows and future write paths.

### 10.3. Changing primary keys has wide ripple effects

Changing `customers.customer_id` affects foreign keys in `orders` and any other child tables. Changing primary keys typically ripples into referenced data, indexes, APIs, cache keys, URLs, event IDs, and analytical tables.

In particular, a **surrogate key** already distributed across multiple systems cannot easily be "renamed or renumbered" with a single DDL command. It requires an old–new ID mapping table or a migration strategy preserving cross-system integrity.

## 11. Impact on transactions, locking, and performance

Logically valid DDL can still cause operational outages on large tables or under heavy concurrent traffic.

| Risk | Example | What to monitor |
| --- | --- | --- |
| DDL locking | `ALTER TABLE` waits on open transactions | Lock waits, lock hold duration, timeouts |
| Table scan or rewrite | Changing column type, adding constraints, or backfilling | Duration, I/O, WAL/redo volume, disk space |
| Query plan regression | Dropping an index, changing types, adding predicates | `EXPLAIN`, latency, CPU |
| Higher write overhead | Adding indexes, constraints, triggers | Insert/update throughput and latency |
| Replication lag | Heavy DDL or backfill flooding replicas/CDC | Replication lag, backlog |
| Old vs. new app contention | One version writes only old column, another reads only new | Divergent data, read/write errors |
| Difficult recovery | Dropping a column destroys data | Backups/PITR, recovery runbooks |

**Whether DDL is transactional is a major difference across DBMSs.** PostgreSQL supports many DDL operations inside transactions, with some exceptions and varying lock levels. MySQL normally performs implicit commits on many DDL statements; SQL Server, Oracle, and SQLite each have their own rules. Never write `BEGIN; ALTER TABLE ...; ROLLBACK;` assuming rollback always reverts schemas on every DBMS.

For large datasets, determine upfront: does the operation take an exclusive lock, can it run online, can it be batched, and is there enough disk/log headroom for the migration? "Online DDL" capabilities vary by DBMS, version, engine, and change type; there is no single universal rule.

## 12. Portability across database management systems

Schema dependency concepts are shared, yet DBMSs execute DDL differently:

| Topic | Differences to watch |
| --- | --- |
| `ALTER TABLE` | Support for rename, drop, type changes, defaults, and multi-action statements varies |
| `DROP ... CASCADE` / `RESTRICT` | Syntax and dependent-removal behavior differ across engines |
| Views | How definitions are stored, reference updates on rename, `CREATE OR REPLACE`, and materialized views differ |
| Foreign keys | DDL behavior, constraint checks, backing indexes, and cascade handling differ |
| Indexes | Online/concurrent creation, index types, expression indexes, and locking differ |
| DDL transactions | Rollback vs. implicit-commit support varies |
| Metadata | `information_schema` covers only a subset; native system catalogs vary per DBMS |
| Column order, data types | Some engines restrict type changes or require table rebuilds |
| Permissions | Owners, roles, schemas, default privileges, and grant behavior differ |

For example, in PostgreSQL, `ALTER TABLE ... RENAME COLUMN` can automatically update references inside views. In other engines, renaming or altering source structure can invalidate views, requiring metadata refreshes or explicit definition updates. Always test against **your exact target DBMS and version**, never extrapolating from another engine.

In many cases SQLite's `ALTER TABLE` is more restricted than PostgreSQL's, and certain changes require a "create new table → copy data → rename table" workflow while carefully preserving indexes, triggers, foreign keys, and data. Newer SQLite versions support more operations; consult docs for your target version.

## 13. Workflow for deploying a schema migration

For changes with dependencies, a migration does not end when the DDL statement succeeds. Tie the process to data contracts and application deployment cycles.

### Step 1 — Define the change and scope

Describe "before → after," for example:

~~~text
Before: customers.full_name TEXT NOT NULL
After:  customers.display_name TEXT NOT NULL

Data: customer names are preserved
Application: compatible with two versions during transition
API: keep public JSON field unchanged unless contract change was announced
~~~

### Step 2 — Inventory metadata and consumers

Read tables, indexes, constraints, views, triggers, functions, grants, and queries from system catalogs; search references in source code, old migrations, reports, CDC, jobs, other apps, and permission configs. Document the owner of each consumer and its upgrade plan.

### Step 3 — Audit baseline data

Count rows, measure `NULL`s, duplicates, values exceeding type bounds, and constraints at risk of failing. Test against representative data size and distribution; tiny dev tables hide real production costs.

### Step 4 — Write ordered migrations

Use a migration tool such as Flyway/Liquibase or your existing migration framework to version DDL in source control. Keep migrations ordered, repeatable, and code-reviewed like application changes. Never edit a migration already applied to multiple environments when immutable history is required; add a new corrective migration instead.

### Step 5 — Coordinate deployment sequence

For interface-breaking changes, deploy using `Expand → Migrate → Contract`. Move to contracting legacy structure only after confirming zero consumers still rely on it. Set error thresholds, maintenance windows, or traffic-routing safeguards as needed.

### Step 6 — Verify and prepare recovery

Verify resulting schema, data, read/write behavior across app versions, views, privileges, query plans, error logs, and external consumers. For data-destructive changes, DDL rollback is not always sufficient; prepare backups, snapshots, PITR, or a forward-fix strategy. Test recovery on realistic infrastructure before running destructive changes.

## 14. Two easily misunderstood scenarios

### Scenario A — "Adding a new column is always safe"

Suppose:

~~~sql
ALTER TABLE shop.orders
ADD COLUMN coupon_code TEXT;
~~~

For queries with explicit column lists, this is usually compatible. Yet an older application might run:

~~~sql
INSERT INTO shop.orders VALUES (...);
~~~

or read:

~~~sql
SELECT * FROM shop.orders;
~~~

Without a column list on `INSERT`, positional value counts/meanings no longer match the table structure. `SELECT *` adds an extra column to output, breaking positional mappers, CSV exports, data contracts, or ETL targets. Thus adding a nullable column is **generally lower risk**, yet still requires checking how applications consume the schema.

### Scenario B — "If the DBMS raises no error, consumers still work"

Renaming `full_name` to `display_name` may update catalogs cleanly and leave an old view runnable. Yet an existing Java SQL query:

~~~sql
SELECT full_name
FROM shop.customers
WHERE customer_id = ?;
~~~

will fail once `full_name` is gone. Similarly, a report may still query a view yet expect a different column alias. The DBMS only enforces dependencies **it manages**, without knowing full API or application contracts.

## 15. Practice exercises

Practice with the `shop` schema in a test environment. Each exercise can run independently on a database reset to Section 2 to avoid cross-exercise interference.

### Exercise 1 — Draw a dependency graph

An app has `products(product_id, price)`, `order_items(product_id, quantity)`, view `sales_summary` computing `SUM(price * quantity)`, and a dashboard reading `sales_summary`. List the dependency edges, then predict what happens if `products.price` is dropped.

**Hint:** the view depends on `products.price` and `order_items` data; the dashboard depends on the view's output. If the view is a DBMS-tracked dependency, dropping the column will either be blocked or drop the view under cascade. The dashboard can break even if the DDL completes.

### Exercise 2 — Choose a deployment plan

You need to rename `customers.full_name` to `display_name` in a system running multiple backend versions concurrently. Choose between:

A. Rename the column immediately in one `ALTER TABLE` statement and deploy the new app afterward.

B. Add the new column, dual-write data, backfill, upgrade consumers, add constraints, and only then drop the old column.

**Answer:** B fits systems with concurrent versions. A is only viable when you have confirmed all consumers upgrade synchronously or during a controlled downtime window.

### Exercise 3 — Find referencing foreign keys

Write a PostgreSQL query finding foreign keys referencing `shop.customers` and returning child table names.

~~~sql
SELECT
    con.conname AS foreign_key_name,
    con.conrelid::regclass AS child_table
FROM pg_constraint AS con
WHERE con.contype = 'f'
  AND con.confrelid = 'shop.customers'::regclass;
~~~

Expected output includes `fk_orders_customer` and table `shop.orders`.

### Exercise 4 — Distinguish two kinds of CASCADE

Contrast:

~~~sql
-- Controls deletion of related DATA ROWS:
FOREIGN KEY (customer_id)
REFERENCES shop.customers(customer_id)
ON DELETE CASCADE
~~~

with:

~~~sql
-- Controls removal of dependent OBJECTS in DDL:
DROP TABLE shop.customers CASCADE;
~~~

**Answer:** the first deletes child rows per foreign-key rules whenever a parent row is deleted. The second is a structural DDL operation that can remove DBMS-managed dependent objects depending on dependency type. The two mechanisms differ in scope and risk.

### Exercise 5 — Predict two potential failures

Suppose you add `phone TEXT NOT NULL` to a populated `customers` table while an older API uses `INSERT INTO customers VALUES (...)`. Name two reasons the deployment could fail.

**Answer:** (1) existing rows lack `phone`, so adding `NOT NULL` without an appropriate default or backfill fails; (2) positional `INSERT` in the old app no longer matches the column count or order. Fix via a multi-phase migration: add a nullable column or meaningful default, backfill, update apps to use explicit column lists, and tighten constraints only after data is ready.

## Conclusion

**Object dependencies** connect tables, columns, foreign keys, indexes, views, functions, and external database consumers. A DBMS can protect dependencies recorded in its catalog, yet cannot automatically update every API, ORM mapping, report, or pipeline. Safe schema evolution requires mapping impact, understanding `RESTRICT`/`CASCADE` and cross-DBMS differences, auditing data and locks, and coordinating rollouts via `Expand → Migrate → Contract` whenever multi-version compatibility is needed. A migration's correctness is determined by **the data and behavior of the entire system after the change**, not merely whether `ALTER TABLE` succeeded.
