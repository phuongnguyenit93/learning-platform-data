# CREATE, ALTER, and DROP: Forming and Changing Structure

A sales system starts with two tables: **Customers** and **Products**. As it grows, the system needs to add **Orders**, link orders to customers, add a positive-quantity constraint, and create an index to serve the list of newest orders. A few months later, the business requires adding an order source channel (web/store), changing product name length, and retiring an old report.

These changes concern **database structure**, not just row contents. In SQL, the three foundational commands are:

- `CREATE`: creates a new object such as a table, schema, index, or view.
- `ALTER`: modifies the definition of an existing object.
- `DROP`: removes an object's definition from the database, often causing loss of data stored in that object.

These are **DDL (Data Definition Language)** commands used to design and evolve data schemas. They directly affect keys, integrity constraints, query execution capability, transactions, access privileges, and DBMS operations.

This lesson belongs to the **SQL Foundations** chapter of the database fundamentals module. We will use an online store example, moving from **initial design**, **adding new requirements**, to **removing obsolete structures**. Detailed syntax is tied to **PostgreSQL**, while contrasting key differences in other DBMSs.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the roles of `CREATE`, `ALTER`, and `DROP` and distinguish them from `SELECT`, `INSERT`, `UPDATE`, and `DELETE`.
- Create tables with data types, `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, and `DEFAULT`.
- Create indexes and views, understanding that these two objects serve different purposes from tables.
- Add, rename, alter types, set defaults, and remove columns or constraints with `ALTER TABLE`.
- Assess the risks of `DROP`, dependency relationships, `IF EXISTS`, `RESTRICT`, and `CASCADE`.
- Explain why a schema change can break old data, SQL statements, APIs, or running applications.
- Plan a step-by-step **migration** with data verification, version compatibility, and recovery capability.

## 2. What Is DDL? Distinguishing Structure from Data

In SQL, statements are commonly grouped by purpose:

| Common Group | Role | Examples |
|---|---|---|
| **DDL** | Define and modify object structures. | `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`. |
| **DML** | Insert, update, and delete data rows. | `INSERT`, `UPDATE`, `DELETE`. |
| **Data Querying** | Read, combine, filter, and aggregate rows. | `SELECT`, `JOIN`, `GROUP BY`. |
| **Transaction Control** | Confirm or roll back changes per DBMS capability. | `BEGIN`, `COMMIT`, `ROLLBACK`. |
| **Privilege Management** | Grant or revoke privileges on objects. | `GRANT`, `REVOKE`. |

Group labels are common learning categories, not an identical syntactic contract across every management system.

Compare:

```sql
-- Change data in an existing row:
UPDATE products
SET product_name = 'Bình giữ nhiệt 750 ml'
WHERE product_id = 101;

-- Change the definition of the table (PostgreSQL):
ALTER TABLE products
ADD COLUMN description TEXT;
```

`UPDATE` changes a **value** in an existing column; `ALTER TABLE` adds **a column to the schema**. In practice, a migration may need both DDL and DML: **add a column**, **backfill historical data**, and then **tighten constraints**.

The three most important keywords to remember:

| Command | Does the object already exist? | Nature of the change |
|---|---|---|
| `CREATE` | Normally does not exist yet. | Creates a new structure. |
| `ALTER` | The target object must exist. | Modifies an existing structure. |
| `DROP` | An existing object to remove, unless conditional syntax is used. | Deletes the object definition; data and dependencies may be lost or affected. |

**DDL does not mean “commands that cannot lose data”.** `DROP TABLE` can remove both structure and data. `ALTER TABLE DROP COLUMN` can permanently remove values stored in that column. Changing a column type can also require data conversion and fail.

## 3. Preparing the Example: From Business Needs to Schema

The store wants to store:

1. **Customer**: unique customer code, name, contact email.
2. **Product**: unique SKU, name, current unit price, and active sales status.
3. **Order**: belongs to exactly one customer, has a status and creation timestamp.
4. **Order Item**: belongs to exactly one order and one product, containing quantity and locked-in unit price.

One customer can have many orders; one order has many line items; one product can appear in many different order lines.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"
    CUSTOMERS {
        bigint customer_id PK
        string customer_code UK
        string full_name
        string email
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        string product_name
        decimal current_price
        boolean is_active
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        string status
        datetime created_at
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price_at_order
    }
```

The diagram describes data meaning; **DDL materializes it into tables and constraints**. A line on an ERD does not substitute for a `FOREIGN KEY` in the DBMS.

### 3.1. Conventions of the Examples

The main SQL snippets in this lesson use **PostgreSQL**, a relational DBMS supporting table creation, constraints, indexes, and transactional DDL.

- Examples use a dedicated schema `shop_lab` to isolate practice from other application tables.
- ID columns use `BIGINT GENERATED ALWAYS AS IDENTITY` so PostgreSQL assigns values automatically.
- Order creation time uses `TIMESTAMPTZ` (a timestamp with time zone information as managed by PostgreSQL).
- `NUMERIC(12,2)` is used for unit prices as an **illustration**, not universally applicable to every currency by default.
- Statements intentionally causing errors or dropping objects should only be run in a **disposable test environment**.

This example is **not** a complete design for payments, inventory, promotions, or invoicing. We focus on how structures are formed and changed.

## 4. CREATE: Creating Schemas and Tables

### 4.1. CREATE SCHEMA: Placing Objects in a Namespace

PostgreSQL allows creating schemas to group objects:

```sql
-- PostgreSQL: create in a learning database.
CREATE SCHEMA shop_lab;
```

One database can have multiple schemas. In the example, `shop_lab.customers` means the `customers` table inside the `shop_lab` schema. This qualified name prevents ambiguity when multiple schemas have tables with the same name.

**A schema is not a database.** `CREATE SCHEMA` does not create a separate server or database. Permission scope, ownership, and object resolution vary by DBMS; do not rely casually on `search_path` when working in critical environments.

### 4.2. CREATE TABLE: Defining Columns and Constraints

Create the customers table:

```sql
-- PostgreSQL
CREATE TABLE shop_lab.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL UNIQUE,
    full_name VARCHAR(160) NOT NULL,
    email VARCHAR(254)
);
```

Analysis:

- `customer_id BIGINT`: 64-bit integer column as represented by PostgreSQL.
- `GENERATED ALWAYS AS IDENTITY`: the DBMS manages ID generation; do not arbitrarily supply IDs into this column.
- `PRIMARY KEY`: primary key, both unique and non-`NULL`.
- `customer_code VARCHAR(40) NOT NULL UNIQUE`: mandatory customer code, unique under the column's comparison rules.
- `full_name` must have a value.
- `email` does not declare `NOT NULL`, so it can be `NULL` in this illustrative design.

**Email is not necessarily the best primary key.** Email addresses can change; using `customer_id` as a stable identifier and `customer_code` as a business code with its own constraint keeps the two roles distinct.

Create the products table:

```sql
CREATE TABLE shop_lab.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    product_name VARCHAR(160) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
```

`current_price` cannot be negative thanks to `CHECK`. `is_active` has a **default value** of `TRUE` when an `INSERT` omits this column per `DEFAULT` semantics.

**`DEFAULT` does not mean the column can never be `NULL`.** If a column allows `NULL` and the application explicitly inserts `NULL`, an ordinary default does not replace that value. With `is_active`, `NOT NULL` additionally forbids `NULL`.

### 4.3. Foreign Keys Must Point to a Valid Key

Create the orders table:

```sql
CREATE TABLE shop_lab.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customers
        FOREIGN KEY (customer_id)
        REFERENCES shop_lab.customers(customer_id)
);
```

Constraint `fk_orders_customers` requires every non-`NULL` `customer_id` in an order to reference an existing customer; `NOT NULL` simultaneously prevents orders without a customer.

Create the order items table:

```sql
CREATE TABLE shop_lab.order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(12, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id)
        REFERENCES shop_lab.orders(order_id),
    FOREIGN KEY (product_id)
        REFERENCES shop_lab.products(product_id)
);
```

Here:

- The **composite** primary key `(order_id, line_no)` ensures one order cannot have two lines with the same line number.
- `line_no` can be 1 in different orders; only the `(order_id, line_no)` pair must be unique.
- `product_id` ensures the referenced product exists.
- `quantity > 0` prevents zero or negative quantities.
- `unit_price_at_order` preserves the line's price at order time, independent of subsequent changes to `current_price`.

**Nothing in this DDL forces every order to have at least one line item.** A `FOREIGN KEY` from child to parent prevents a child from referencing an invalid parent; it does not require every parent to have a child. The business rule “a confirmed order must have line items” must be handled separately.

### 4.4. Data Types and Integrity Must Be Chosen Together

| Attribute | Illustrative Type | Constraints | Reason |
|---|---|---|---|
| `customer_id` | `BIGINT` | `PRIMARY KEY`, identity | Technical identifier. |
| `customer_code` | `VARCHAR(40)` | `NOT NULL UNIQUE` | Business code. |
| `sku` | `VARCHAR(50)` | `NOT NULL UNIQUE` | Non-duplicate item code. |
| `current_price` | `NUMERIC(12,2)` | `NOT NULL CHECK (>= 0)` | Non-negative money per example rules. |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Status with default value. |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Order creation instant. |
| `quantity` | `INTEGER` | `NOT NULL CHECK (> 0)` | Positive integer quantity. |

Note two issues:

1. In SQL three-valued logic, `CHECK (quantity > 0)` **does not forbid `NULL` on its own** when the condition evaluates to `UNKNOWN`. Therefore, if quantity is required, you need **both `NOT NULL` and `CHECK`**.
2. A `UNIQUE` constraint on a nullable column behaves differently across DBMSs and configurations. Mandatory business codes should explicitly declare `NOT NULL` if missing codes are unacceptable.

## 5. What Other Objects Can CREATE Create?

`CREATE` is not only for tables. In PostgreSQL and many DBMSs, it also applies to schemas, views, indexes, sequences, functions, etc., though syntax and scope vary.

### 5.1. CREATE INDEX: Creating Access Paths for Queries

Applications often display a customer's 20 newest orders:

```sql
SELECT order_id, status, created_at
FROM shop_lab.orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

A candidate index in PostgreSQL:

```sql
CREATE INDEX idx_orders_customer_created
ON shop_lab.orders (customer_id, created_at DESC, order_id DESC);
```

Meaning of column order:

1. `customer_id` narrows down by customer.
2. `created_at DESC` serves sorting by newest timestamp.
3. `order_id DESC` provides deterministic ordering when multiple orders share the same timestamp.

**An index is not a foreign key.** An index normally only helps access/compare data efficiently; it does not enforce a valid relationship between two tables. A `UNIQUE INDEX` can enforce uniqueness per DBMS mechanisms, but you should not equate every management detail of `UNIQUE` constraints and indexes across products.

Indexes also carry **costs**: they consume disk space and must be updated on row inserts, updates, and deletes. Do not index every column just because someone might write `WHERE` on it.

### 5.2. CREATE VIEW: Defining a Named Query

A standard view is a **query stored as a schema object**, not a physical copy of data by default:

```sql
CREATE VIEW shop_lab.order_line_counts AS
SELECT o.order_id,
       o.customer_id,
       o.status,
       COUNT(oi.line_no) AS line_count
FROM shop_lab.orders AS o
LEFT JOIN shop_lab.order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.customer_id, o.status;
```

Querying the view:

```sql
SELECT order_id, line_count
FROM shop_lab.order_line_counts
WHERE customer_id = :customer_id;
```

`LEFT JOIN` preserves orders without lines; `COUNT(oi.line_no)` returns `0` for orders with no lines. Using `COUNT(*)` directly after `LEFT JOIN` would still count an empty order as 1 due to the preserved left-side row.

**Views differ from materialized views.** Materialized views or summary tables can store results physically depending on the DBMS and require a refresh mechanism, rather than updating automatically like a regular query view.

### 5.3. CREATE TABLE AS Does Not Replace CREATE TABLE with Constraints

PostgreSQL supports:

```sql
-- Illustrative example: create a test table from a SELECT result.
CREATE TABLE shop_lab.active_products_copy AS
SELECT product_id, sku, product_name, current_price
FROM shop_lab.products
WHERE is_active = TRUE;
```

This creates a table from a query, useful for ad-hoc experiments or data processing. However, **never assume all primary keys, foreign keys, CHECKs, DEFAULTs, and indexes of the source table are copied** to the target table. If the new table is a long-lived business table, you must explicitly redefine the constraints needed to protect it.

In the example, `active_products_copy` is a separate table and **does not auto-sync** when `products` receives new data.

## 6. Creating Sample Data to Verify the Structure

After running the `CREATE TABLE` statements successfully, you can insert illustrative data into the test database:

```sql
INSERT INTO shop_lab.customers (customer_code, full_name, email)
VALUES ('KH-001', 'Nguyễn Minh An', 'an@example.test');

INSERT INTO shop_lab.products (sku, product_name, current_price)
VALUES
    ('SP-001', 'Bình giữ nhiệt', 250000.00),
    ('SP-002', 'Túi giữ nhiệt', 180000.00);
```

To create an order without guessing the newly generated ID, PostgreSQL supports `INSERT ... RETURNING`:

```sql
INSERT INTO shop_lab.orders (customer_id, status)
SELECT customer_id, 'DRAFT'
FROM shop_lab.customers
WHERE customer_code = 'KH-001'
RETURNING order_id;
```

Suppose `order_id = 1` is returned in a fresh learning environment. You can then insert a line item using the actual returned ID and look up `product_id` by SKU:

```sql
-- Assume :new_order_id is the ID returned by RETURNING.
INSERT INTO shop_lab.order_items (
    order_id, line_no, product_id, quantity, unit_price_at_order
)
SELECT :new_order_id, 1, product_id, 2, current_price
FROM shop_lab.products
WHERE sku = 'SP-001';
```

This example illustrates **how FKs force an order item to point to an existing order and product**. Production systems must also validate accepted pricing, inventory, permissions, and transactions. Do not treat `current_price` at an arbitrary instant as a locked-in price without a price-locking policy.

Tests need clear expected outcomes:

| Test | Expected Outcome | Mechanism |
|---|---|---|
| Insert two customers with the same `customer_code` | Rejected. | `UNIQUE` |
| Insert order for a `customer_id` absent from customers | Rejected. | `FOREIGN KEY` |
| Insert line item with `quantity = 0` | Rejected. | `CHECK` |
| Insert two lines with the same `(order_id, line_no)` | Rejected. | Composite primary key |
| Omit `is_active` when inserting product | Assigned `TRUE`. | `DEFAULT` |
| Insert `NULL` email in customers | Allowed by sample schema. | Column lacks `NOT NULL` |

Run **intentional failure cases inside separate test transactions**. A constraint error can put an open PostgreSQL transaction into a state requiring rollback before continuing; do not let negative tests corrupt subsequent tests.

## 7. ALTER TABLE: Changing Structure as the Business Evolves

After three months of operation, the store wants to know whether an order came from the **website**, **in-store counter**, or was imported from a legacy system. The development team wants to add `source_channel` to `orders`.

### 7.1. ADD COLUMN: Adding a New Attribute

```sql
-- PostgreSQL
ALTER TABLE shop_lab.orders
ADD COLUMN source_channel VARCHAR(20);
```

The new column **allows `NULL`** by default because `NOT NULL` was not specified. For existing rows, the unprovided value is usually `NULL`; the application must decide how to populate historical data.

A simple approach on a small test dataset:

```sql
UPDATE shop_lab.orders
SET source_channel = 'LEGACY'
WHERE source_channel IS NULL;
```

However, `LEGACY` must have **business meaning**. If you do not know where old orders originated, writing `LEGACY` means “order entered before feature launch”, and **does not prove** it came from a specific sales channel.

On large tables, a full-table `UPDATE` can generate heavy write logs, locks, replication lag, and I/O pressure. Production migrations often require batched backfills, progress monitoring, and a rollback plan.

### 7.2. ALTER COLUMN SET NOT NULL: Tightening Data Requirements

Once old rows have valid values and **all new order-creation paths are also writing `source_channel`**, you can tighten the rule:

```sql
ALTER TABLE shop_lab.orders
ALTER COLUMN source_channel SET NOT NULL;
```

**Do not add `NOT NULL` immediately while the table has unpopulated old rows**, as validation will fail. On large tables, verifying that a column has no remaining `NULL`s can consume significant resources; lock duration details depend on DBMS and version.

To check beforehand:

```sql
SELECT COUNT(*) AS missing_source_channel
FROM shop_lab.orders
WHERE source_channel IS NULL;
```

Only when the result is **0** and the application has mechanisms preventing new `NULL`s will setting `NOT NULL` meet expectations.

### 7.3. ADD CONSTRAINT: Adding Value Rules

You can restrict values for the order channel:

```sql
ALTER TABLE shop_lab.orders
ADD CONSTRAINT chk_orders_source_channel
CHECK (source_channel IN ('WEB', 'STORE', 'LEGACY'));
```

The `CHECK` constraint validates values against the declared list. Because the column is already `NOT NULL`, missing values are no longer allowed. If the column previously allowed `NULL`, `CHECK (source_channel IN (...))` would evaluate to `UNKNOWN` for `NULL` and **would not block NULLs on its own** under SQL `CHECK` semantics.

**Note:** a new constraint may need to validate existing data. If the table contains `source_channel = 'MOBILE'` but the list omits `MOBILE`, adding `CHECK` will fail. You must then decide whether `MOBILE` is bad data or the enum/list model is missing a valid value, rather than blindly rewriting data.

### 7.4. ALTER COLUMN SET DEFAULT: Setting Values for Future INSERTs

If all new orders without an explicit channel originate from the website per API contract, you can set:

```sql
ALTER TABLE shop_lab.orders
ALTER COLUMN source_channel SET DEFAULT 'WEB';
```

**DEFAULT generally applies only to new inserts when no value is provided**, not as a backfill for old `NULL` rows. Nor does it mean every future order necessarily came from the website; store APIs must explicitly write `STORE`.

To remove a default value:

```sql
ALTER TABLE shop_lab.orders
ALTER COLUMN source_channel DROP DEFAULT;
```

Setting a wrong `DEFAULT` can **mask application bugs**: orders failing to send a channel will silently receive `WEB` even if they came from another source. Choosing a default must be based on business meaning, not just “to stop INSERT from failing”.

### 7.5. ALTER COLUMN TYPE: Changing Type or Length

Suppose the initial model limited product names to `VARCHAR(160)` but now needs up to 200 characters:

```sql
-- PostgreSQL
ALTER TABLE shop_lab.products
ALTER COLUMN product_name TYPE VARCHAR(200);
```

Increasing a length limit can be relatively simple in some cases, but **never assume every type change is cheap or lock-free**.

Example converting a text column to numeric:

```sql
-- PostgreSQL: illustrates type conversion syntax with USING only.
-- Do not apply when existing data cannot be converted to numbers.
ALTER TABLE shop_lab.products
ALTER COLUMN product_name TYPE INTEGER
USING product_name::INTEGER;
```

This statement **will fail on sample data** because names like `'Bình giữ nhiệt'` cannot be cast to an integer. It merely illustrates that type conversion may require a `USING` expression and **real data must be compatible**. Do not run it to alter the products table in practice. For risky type changes, create a new column, write conversion rules, backfill, and reconcile before replacing the old column.

### 7.6. RENAME: Changing Names Without Changing Data Meaning

PostgreSQL supports:

```sql
-- Standalone example: rename a column.
ALTER TABLE shop_lab.customers
RENAME COLUMN full_name TO display_name;
```

This command changes the column name in the schema, but **applications still running `SELECT full_name` will not update themselves automatically**. ORMs, APIs, views, custom SQL, reports, or scripts may break; how views/triggers handle dependencies also depends on the DBMS.

Therefore, on a system serving multiple application versions, **direct renaming** can be unsafe. You may need an expand–migrate–contract strategy as described later.

**The `ALTER` snippets in this lesson illustrate individual techniques; not all are meant to be run sequentially as a single deployment script.** If you have already renamed `full_name` to `display_name`, subsequent examples referencing `full_name` will need corresponding adjustments.

## 8. ALTER TABLE with Keys, Relationships, and Dependencies

### 8.1. Adding a Foreign Key When the Table Already Has Data

A legacy system has a `shipments` table storing `order_id` without an FK yet. When wanting to add the relationship:

```sql
-- Assume table shop_lab.shipments(order_id, ...) already exists.
ALTER TABLE shop_lab.shipments
ADD CONSTRAINT fk_shipments_orders
FOREIGN KEY (order_id)
REFERENCES shop_lab.orders(order_id);
```

The DBMS must guarantee no `shipments.order_id` points to a non-existent order (except permitted `NULL` cases). If orphan data exists, adding the FK may be rejected.

Before changing the schema, you can run a reconciliation query:

```sql
SELECT s.order_id
FROM shop_lab.shipments AS s
LEFT JOIN shop_lab.orders AS o
    ON o.order_id = s.order_id
WHERE s.order_id IS NOT NULL
  AND o.order_id IS NULL;
```

**This example assumes a `shipments` table already exists**; do not run it on the four-table sample schema from section 4 without creating that table first. The point is recognizing the need to inspect **existing data** before adding new constraints.

### 8.2. PostgreSQL: NOT VALID and VALIDATE CONSTRAINT

For certain constraint types such as **`CHECK` and `FOREIGN KEY`**, PostgreSQL supports adding a constraint as **`NOT VALID`** and then validating historical data in a separate step:

```sql
-- PostgreSQL: example for existing source_channel.
ALTER TABLE shop_lab.orders
ADD CONSTRAINT chk_orders_channel_staged
CHECK (source_channel IN ('WEB', 'STORE', 'LEGACY'))
NOT VALID;

-- After fixing/reconciling historical data:
ALTER TABLE shop_lab.orders
VALIDATE CONSTRAINT chk_orders_channel_staged;
```

Key points:

- `NOT VALID` avoids validating all existing rows during the constraint-creation step under this mechanism.
- **Newly inserted/updated rows must still satisfy the constraint** per PostgreSQL behavior; it does not “turn off checking”.
- `VALIDATE CONSTRAINT` scans/verifies prior data and can fail if violations remain.
- `NOT VALID` **does not mean `DEFERRABLE`**. One concept concerns **validating existing data upon deployment**, while the other concerns **checking timing within a transaction**.

Only apply `NOT VALID` to constraint types and PostgreSQL versions that genuinely support it. Never assume every `PRIMARY KEY` or `UNIQUE` can be created with the same syntax.

**Practice note:** section 7.3 already added a similar `CHECK`. This block is an **alternative for phased migrations**; you do not necessarily want a duplicate constraint if the previous one already exists and is validated.

### 8.3. Dropping a Constraint Does Not Mean Data Remains Safe

PostgreSQL example:

```sql
ALTER TABLE shop_lab.orders
DROP CONSTRAINT chk_orders_source_channel;
```

This command should only run after confirming a new rule replaces it or the business no longer requires the old rule. Once the constraint is dropped, **future writes can insert data that was previously forbidden** if no other protection exists.

Being able to run `ALTER` does not mean the operation is a sound migration. Constraint changes must be reviewed alongside APIs, existing data, and business rules.

## 9. DROP: Removing Objects and Understanding Consequences

### 9.1. DROP TABLE Is Not DELETE

These three operations are different:

```sql
-- Delete selected rows while keeping table structure:
DELETE FROM shop_lab.order_items
WHERE order_id = :order_id;

-- PostgreSQL: delete all rows in table, keeping definition:
TRUNCATE TABLE shop_lab.order_items;

-- Remove the table object itself:
DROP TABLE shop_lab.order_items;
```

| Operation | What Is Deleted? | Does the Table Still Exist? | Notes |
|---|---|---|---|
| `DELETE ... WHERE` | Rows matching the condition. | Yes. | FK constraints, triggers, logs, and transactions per DBMS. |
| `DELETE` without `WHERE` | All rows in the table. | Yes. | Still a row-deletion operation; can be very expensive on large tables. |
| `TRUNCATE TABLE` | All rows via DBMS-specific mechanism. | Yes. | Differs from `DELETE` in locks, triggers, FKs, and transactions; not rollback-capable by default everywhere. |
| `DROP TABLE` | Table definition and data stored in the table. | No. | Can entail loss of indexes, constraints, and impact dependent objects. |

**`DROP` can destroy data.** Never use it to “delete a few wrong orders” or as a substitute for `DELETE ... WHERE`.

### 9.2. DROP IF EXISTS: Avoids Missing-Object Errors, Does Not Guarantee Safety

PostgreSQL example:

```sql
DROP VIEW IF EXISTS shop_lab.order_line_counts;
DROP INDEX IF EXISTS shop_lab.idx_orders_customer_created;
```

`IF EXISTS` avoids errors when an object does not exist in DBMSs/syntax that support it. However:

- It **does not verify** the existing object has the expected definition.
- If the object does exist, the command still **deletes it for real**.
- It does not create backups or check that applications have stopped using the object.
- With `DROP TABLE IF EXISTS`, a production table holding real data can still be wiped if executed in the wrong database/schema.

Thus `IF EXISTS` addresses **existence conditions**, not data protection.

### 9.3. Dependencies Between Objects: RESTRICT and CASCADE

Suppose `shop_lab.orders` is referenced by `order_items` via an FK.

```sql
-- PostgreSQL: example of dependency behavior.
DROP TABLE shop_lab.orders RESTRICT;
```

With the sample schema/data, this operation is blocked because dependent objects remain, unless related dependencies have been handled. In PostgreSQL, `RESTRICT` is the default behavior for many `DROP` statements.

Conversely:

```sql
-- DANGEROUS: only to understand syntax, DO NOT run on data to keep.
DROP TABLE shop_lab.orders CASCADE;
```

`CASCADE` lets the DBMS **remove dependent objects within the scope defined by the DBMS**, such as referencing FK constraints or dependent views. **Do not conclude that it necessarily deletes the entire child table**: in PostgreSQL, cases exist where the child table stays while its dependent constraint is dropped. That can silently break integrity guarantees the application relies on.

Before `DROP`, inventory related **FKs, views, functions, triggers, indexes, applications, reports, and privileges**. Adding `CASCADE` just “to make the command run” is a major risk.

### 9.4. DROP COLUMN: Removing Partial Structure Still Loses Data

```sql
-- PostgreSQL: only use after verifying the column is truly no longer needed.
ALTER TABLE shop_lab.customers
DROP COLUMN email;
```

The `email` column will no longer exist in the table. Email values from previous rows **are no longer queryable from this column**. If an application or view still depends on it, the command may fail or require handling dependencies per DBMS rules.

When retiring a column, you should usually:

1. Stop new writes to the column or maintain compatible dual writes per plan.
2. Switch all read paths, reports, and APIs to the new structure.
3. Verify data has been migrated/reconciled.
4. Keep a valid recovery plan before dropping.
5. **Only DROP COLUMN after the compatibility phase has ended.**

### 9.5. Cleaning Up a Practice Environment in Dependency Order

Once you finish practicing on a **disposable test schema**, clean up in order from dependent objects to root objects:

```sql
-- PostgreSQL: ONLY use on disposable practice data.
DROP VIEW IF EXISTS shop_lab.order_line_counts;
DROP TABLE IF EXISTS shop_lab.active_products_copy;

DROP TABLE IF EXISTS shop_lab.order_items;
DROP TABLE IF EXISTS shop_lab.orders;
DROP TABLE IF EXISTS shop_lab.products;
DROP TABLE IF EXISTS shop_lab.customers;

DROP SCHEMA IF EXISTS shop_lab;
```

If you added other tables to `shop_lab` or changed dependencies, the order above may need adjusting. **Never run `DROP SCHEMA ... CASCADE` without reviewing every object that will be affected.**

## 10. ALTER, DROP, and Differences Across Management Systems

Although SQL has standard syntax, **DDL depends heavily on the DBMS, version, and storage engine**. Do not copy PostgreSQL commands into MySQL, SQL Server, or SQLite expecting identical results.

| Aspect | PostgreSQL | MySQL (especially InnoDB) | SQL Server | SQLite |
|---|---|---|---|---|
| ID generation | `GENERATED ... AS IDENTITY`, sequences. | `AUTO_INCREMENT` commonly. | `IDENTITY` commonly. | `INTEGER PRIMARY KEY` tied to rowid in standard rowid tables. |
| Column type change | `ALTER COLUMN ... TYPE ...`; `USING` when needed. | Often uses `MODIFY COLUMN` or `CHANGE COLUMN` per MySQL syntax. | `ALTER COLUMN` with SQL Server syntax. | Some changes have no direct command and require rebuilding the table. |
| Indexes | `CREATE INDEX`; supports concurrent variants. | Supports `CREATE INDEX` and index alterations per engine/version. | Has `CREATE INDEX` and online options depending on version/edition. | Has `CREATE INDEX`; rules and features differ. |
| Transactional DDL | Many ordinary DDLs support rollback; exceptions exist. | Many DDLs cause implicit commit, though atomic DDL exists for some operations. | Many DDLs can participate in transactions with specific limits. | DDL can typically participate in transactions, with feature limits. |
| Large table changes | May require table locks, scans/rewrites, or specialized migration techniques. | Algorithm/lock depends on ALTER type and engine. | Locks/restructuring duration and online capability depend on operation. | Many change types require creating a new table and copying data. |

### 10.1. PostgreSQL: Transactional DDL Does Not Mean Every Command Is Transactional

Example:

```sql
-- PostgreSQL: illustration on a test table.
BEGIN;

ALTER TABLE shop_lab.products
ADD COLUMN internal_note TEXT;

ROLLBACK;
```

For ordinary transaction-safe `ALTER` commands, `ROLLBACK` can revert the structural change. However, **not every DDL statement is allowed inside a `BEGIN ... COMMIT` block**. For instance, PostgreSQL's `CREATE INDEX CONCURRENTLY` cannot run inside a normal transaction block.

Moreover, DDL may take table locks and block other reads/writes while running. **Being rollback-capable does not mean zero operational impact.**

### 10.2. MySQL: Implicit Commit Differs from Atomic DDL

Some DDL commands in MySQL trigger an implicit commit of the current transaction before or after the operation according to product rules. MySQL provides **atomic DDL** for certain operations/engines, aiding consistency on errors or crashes, but that **does not mean DDL commands can roll back alongside application DML**.

Hence, a schema-change plan must check:

- MySQL version and storage engine.
- Whether the `ALTER TABLE` supports **INSTANT/INPLACE/COPY** or equivalent mechanisms.
- How long locks are held, and whether latency spikes or write stalls occur.
- What the actual rollback plan is if the migration completes but the new application fails.

### 10.3. SQLite: Column Changes Have Specific Limitations

SQLite supports several common `ALTER TABLE` operations such as renaming tables, renaming columns, adding columns, and in supported versions dropping columns. However, complex changes to constraints or data types may require **rebuilding the table**:

1. Create a new table with the desired structure.
2. Copy/transform data with verification.
3. Swap out the old table following SQLite's recommended procedure.
4. Verify FKs, indexes, triggers, views, and integrity.

Do not treat “changing one word in `CREATE TABLE`” as a completed migration; data, constraints, and dependent objects must all be transferred properly.

## 11. Safe Migrations: Expand, Migrate, Contract

In systems with multiple application versions running simultaneously, **changing structure abruptly** can break queries from older versions. A common strategy is **expand–migrate–contract**.

### 11.1. Example: Replacing Column `full_name` with `display_name`

If you merely run:

```sql
ALTER TABLE shop_lab.customers
RENAME COLUMN full_name TO display_name;
```

older applications still using `full_name` can immediately fail when the new schema ships.

Instead, a multi-step migration can look like:

**Step A — Expand:** add the new column without deleting the old column yet.

```sql
ALTER TABLE shop_lab.customers
ADD COLUMN display_name VARCHAR(160);
```

**Step B — Backfill old data:** copy values for existing rows.

```sql
UPDATE shop_lab.customers
SET display_name = full_name
WHERE display_name IS NULL;
```

**Step C — Compatibility phase:** the new application must ensure **every name change is consistently reflected in both columns** during the transition window. This can use a unified transactional write path, verified triggers, or appropriate application versioning.

**Step D — Switch reads:** update APIs, ORMs, views, reports, and applications to read `display_name`; run discrepancy checks, especially if concurrent writes happened during backfill.

**Step E — Tighten constraints:**

```sql
ALTER TABLE shop_lab.customers
ALTER COLUMN display_name SET NOT NULL;
```

**Step F — Contract:** only when **every consumer** no longer depends on `full_name`, drop the old column:

```sql
-- Only run after verifying all transition criteria are met.
ALTER TABLE shop_lab.customers
DROP COLUMN full_name;
```

This is a **multi-release plan**, not a single command guaranteeing compatibility. For large tables, backfill must be batched, monitored, and account for concurrent writes.

### 11.2. When Do We Need Transactions, Locks, Backups, and Rollbacks?

Before deploying an important DDL change, identify:

- **Locked resources:** which tables, what lock types, and whether essential queries are blocked?
- **Storage and I/O:** does changing column type rewrite the table or rebuild indexes?
- **Old data:** are there `NULL`s, duplicates, or invalid references that will cause new constraints to fail?
- **Compatibility:** will old app instances still run while new instances roll out?
- **Rollback mechanism:** can the DDL transaction roll back, or must a reverse migration or backup restore be prepared?
- **Replication lag:** can replicas/warehouses keep up with the schema and data updates?
- **Privileges:** does the deployment account have sufficient schema permissions without using higher privileges than needed?
- **Monitoring window:** are error rates, lock waits, CPU/I/O, and query times checked after the change?

For potentially data-destructive operations like `DROP COLUMN`, **tested backups and restore capability** matter far more than having `ROLLBACK` on paper.

### 11.3. Do Not Confuse Idempotency with Correct Schema Verification

`CREATE TABLE IF NOT EXISTS` can be helpful where syntax is supported, but if a table with the same name already exists with **a different structure than expected**, this clause does not automatically compare all columns, types, and constraints.

Similarly, `DROP TABLE IF EXISTS` only handles the missing-table case; if the table exists, it is still dropped.

Therefore, **every migration needs versioning, preconditions, and postcondition verification**. Migration tools normally record a history of executed versions. Do not repeatedly run “create if not exists” statements and assume the schema is definitely correct.

## 12. Checking DDL Results via Metadata and Test Queries

### 12.1. Verifying Existing Columns

PostgreSQL supports querying `information_schema` to inspect column metadata:

```sql
SELECT column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'shop_lab'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

The result verifies whether `source_channel` exists, is `NOT NULL`, and has any default. Some PostgreSQL-specific details (such as identity or index properties) require inspecting additional metadata.

### 12.2. Verifying Constraint Types

```sql
SELECT constraint_name, constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'shop_lab'
  AND table_name = 'orders'
ORDER BY constraint_name;
```

Common types: `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`. Checking constraint names confirms whether the migration added the object, yet **merely listing names does not prove the constraint has the exact right expression**. To verify thoroughly, inspect the exact definition or test valid/invalid values.

In PostgreSQL's `psql` client, `\d shop_lab.orders` displays the table description, but `\d` is a **`psql` client meta-command**, not standard SQL sent directly to the DBMS.

### 12.3. Verifying Behavior with Sample Data and Negative Cases

After `ALTER`, you should have at least:

- One **valid** insert/update case that is accepted.
- One case **violating CHECK/UNIQUE/FK/NOT NULL** that is rejected for the expected reason.
- One old query and one new query both running cleanly during the compatibility phase.
- One historical data case containing `NULL`, malformed data, or duplicates being detected.
- One query-plan check when adding/removing important indexes.
- One data-verification check after a rollback or reverse migration.

**“`ALTER TABLE` returned success” does not prove the application works properly.** What matters is reads, writes, constraints, and API contracts after the change.

## 13. Common Mistakes When Using CREATE, ALTER, and DROP

| Mistake | Consequence | Prevention |
|---|---|---|
| Defining ID without `PRIMARY KEY`. | Duplicate ID records possible. | Declare the key and test duplicates. |
| Using `CHECK (quantity > 0)` while forgetting `NOT NULL`. | May unexpectedly accept `NULL`. | Use both `NOT NULL` and `CHECK` when required. |
| Adding an FK to an existing table without reconciling data. | Migration fails due to orphan rows. | Inspect data, clean beforehand, or use staged migration. |
| Adding a `NOT NULL` column while old rows lack values. | Validation or deployment fails. | Add nullable column, backfill, update app, then tighten. |
| Renaming a column while old apps still run. | Queries and APIs fail. | Use expand–migrate–contract. |
| Changing type without checking if data converts. | Type-cast errors, data loss, or table blocking. | Test on a copy and define conversion/reconciliation rules. |
| Using `DEFAULT` expecting it to fix old data. | Old rows may stay `NULL`. | Backfill explicitly, verify before `SET NOT NULL`. |
| Creating too many indexes. | Wastes space, slows writes, increases maintenance. | Select based on workload and `EXPLAIN`. |
| Using `DROP TABLE` to delete a few wrong rows. | Loses the entire table and data. | Use `DELETE ... WHERE` when appropriate and check row counts. |
| Seeing `CASCADE` makes a command run so adding it blindly. | Can lose views, constraints, or unexpected dependencies. | Inventory dependencies, review impact scope. |
| Believing `IF EXISTS` means safe. | Still deletes real objects if present. | Verify environment, schema name, backups, and approvals. |
| Assuming DDL rolls back like DML on every DBMS. | Cannot undo as planned. | Check DBMS/engine, test rollback, and prepare recovery plan. |
| Running DDL on production without checking locks. | Blocks traffic or spikes application errors. | Test on representative data/load, pick suitable rollout method. |
| Using `CREATE TABLE AS SELECT` as a full structural copy. | Loses necessary PK/FK/UNIQUE and defaults. | Declare and verify constraints and indexes separately. |

## 14. Checklist for Deploying a Structural Change

Before a migration, complete this checklist:

1. **Purpose:** changing business rules or only optimizing queries?
2. **Target:** right database, schema, table, and column? Is there an isolated test environment?
3. **Definition:** are data types, lengths, `NULL`ability, defaults, and PK/FK/UNIQUE/CHECK appropriate?
4. **Existing data:** checked for duplicates, orphan data, unconvertible types, value ranges, and `NULL`s?
5. **Applications:** how will queries, ORMs, APIs, workers, reports, and sync jobs be affected?
6. **Release order:** need to add columns first, backfill, and only later update apps / drop old columns?
7. **Cost:** will DDL scan/rewrite the table, rebuild indexes, hold long locks, or lag replicas?
8. **Permissions and security:** which role runs DDL; could the new structure expose data?
9. **Recovery:** tested rollback/reverse migration or backup restore?
10. **Verification:** checked schema metadata, positive/negative SQL cases, and post-change latency?

Mental flowchart for a change:

```mermaid
flowchart TD
    A["Need structural change"] --> B["Define target schema and constraints"]
    B --> C["Check existing data, apps, and dependencies"]
    C --> D{"Compatible with running version?"}
    D -->|"Not yet"| E["Expand schema and deploy compatibility"]
    E --> F["Backfill, reconcile, test"]
    D -->|"Yes"| F
    F --> G["Tighten constraints, add/adjust indexes as needed"]
    G --> H["Switch all read/write paths"]
    H --> I{"Post-checks pass?"}
    I -->|"Not yet"| J["Stop, recover/handle per plan"]
    I -->|"Pass"| K["Contract old structure in appropriate release"]
```

## 15. Self-Check Exercises

**Scenario 1 — Creating a unique product code.** The store wants each product to have a mandatory, non-duplicate `sku`. Is `sku VARCHAR(50)` alone enough?

**Hint:** not yet. You need `NOT NULL UNIQUE`, while also agreeing on string comparison rules and SKU normalization rules.

**Scenario 2 — Adding a column to an existing table.** The `orders` table has 10 million rows. The dev team wants to add `source_channel NOT NULL` but doesn't know the origin of old orders. What should be done first?

**Hint:** clarify the business meaning of historical values, add a nullable column, update the app, and run verified batched backfills; only set `NOT NULL` once data and new write paths comply.

**Scenario 3 — Does DEFAULT fix history?** After adding `source_channel`, the DBA runs `ALTER COLUMN source_channel SET DEFAULT 'WEB'`. Do old `NULL` rows automatically become `'WEB'`?

**Hint:** not under normal default semantics. You need `UPDATE`/backfill or an intentional migration mechanism.

**Scenario 4 — CHECK is not enough.** `quantity INTEGER CHECK (quantity > 0)` still accepts `NULL` in DBMSs following SQL `CHECK` semantics. Why?

**Hint:** `NULL > 0` is `UNKNOWN`, not `FALSE`; add `NOT NULL` if quantity is mandatory.

**Scenario 5 — Referenced table.** Table `orders` is still referenced by `order_items`. What must be checked before running `DROP TABLE orders`?

**Hint:** inventory FKs, views, triggers, indexes, and applications; the command may be blocked. Do not add `CASCADE` just to force deletion, as it can drop unintended dependencies.

**Scenario 6 — DROP vs. DELETE.** You want to delete one mistakenly entered order while keeping the table and other orders. Is `DROP TABLE orders` appropriate?

**Hint:** no. Determine how business rules allow deleting/cancelling orders; for physical row deletion, use conditional `DELETE` and handle FKs/transactions properly.

**Scenario 7 — Copied table missing keys.** The analytics team uses `CREATE TABLE ... AS SELECT` to copy products. The new table lacks PK and UNIQUE from the original table. Is this a DBMS bug?

**Hint:** not necessarily. `CREATE TABLE AS` creates a table from query results and does not copy all constraints and indexes by default. Define them separately.

**Scenario 8 — Renaming a column.** Old APIs still use `customers.full_name`; the new team wants `display_name`. Should you run `RENAME COLUMN` directly in production without updating the API?

**Hint:** no. Use a compatibility plan such as adding the new column, backfilling, syncing writes, switching reads, and dropping the old column only when no consumers remain.

**Scenario 9 — Duplicate index.** `UNIQUE(sku)` already exists, and a new team creates another B-tree index on `sku` without measuring queries. Is it guaranteed to be faster?

**Hint:** no. `UNIQUE` normally already has a supporting index for the constraint; a second index may merely increase storage and write overhead. Check plans and workloads first.

**Scenario 10 — Changing VARCHAR to INTEGER.** `product_name` contains `'Bình giữ nhiệt'`. Will converting directly to `INTEGER` work?

**Hint:** no. The data cannot be converted to numbers. Clarify the goal of changing type, evaluate each value, and use a new column/migration if a valid conversion rule exists.

**Scenario 11 — IF EXISTS and accidental drop.** A script runs `DROP TABLE IF EXISTS shop_lab.products` against a database containing real data by mistake. Does `IF EXISTS` prevent losing the table?

**Hint:** no. It only avoids an error when the table is absent; if the table exists, it still drops it. Protect environments and migration execution privileges.

**Scenario 12 — DDL in transactions.** A team uses PostgreSQL and MySQL. They assume every `CREATE`/`ALTER` can roll back inside `BEGIN ... ROLLBACK` identically. What is the risk?

**Hint:** high risk. PostgreSQL supports transactional DDL for many ordinary commands with exceptions; MySQL triggers implicit commits on many DDLs. Check the exact DBMS, version, command type, and recovery strategy.

**Scenario 13 — New constraint on old data.** `orders` already has `source_channel = 'MOBILE'`. The team plans to add `CHECK (source_channel IN ('WEB','STORE'))`. How should this be handled?

**Hint:** verify whether `MOBILE` is a valid value or bad data. If valid, add it to the allowed domain; if bad data, plan a data fix. Do not force the constraint through by disabling checks and leaving invalid rows behind.

**Scenario 14 — CREATE INDEX and availability.** An index is needed on a very large table receiving heavy writes. Is writing syntactically valid `CREATE INDEX` enough to avoid disruption?

**Hint:** no. Evaluate locks, build duration, I/O load, and online/concurrent index creation features of the DBMS. PostgreSQL has `CREATE INDEX CONCURRENTLY` with its own limitations; it cannot run inside a transaction block.

## Summary

**`CREATE` builds structure, `ALTER` modifies structure, `DROP` removes structure.** These three DDL commands are the foundation for turning a relational model into tables with keys, constraints, and query-supporting objects.

However, **correct syntax is only the first step**. A good `CREATE TABLE` reflects cardinality, keys, and value domains; a good `ALTER TABLE` considers historical data, legacy apps, and operational cost; a proper `DROP` confirms data-loss scope and all dependencies.

In real systems, treat every schema change as **a verified migration**: target design, data reconciliation, compatible rollout, testing, impact measurement, and a recovery plan. This approach lets a database continue evolving while protecting integrity and application availability.
