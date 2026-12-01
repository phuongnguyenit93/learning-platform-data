# FOREIGN KEY and Referential Integrity

In a relational database, an order typically belongs to a customer, a line item belongs to an order, and each line item may reference a product. If the system allows storing `orders.customer_id = 999` when the customers table has no `customer_id = 999`, the data becomes **orphaned**: the application might display the order yet fail to find the customer who placed it.

**FOREIGN KEY** is a database-level constraint used to protect **referential integrity**. It requires the referencing value of a row in the **child table** to match an eligible referenced key in the **parent table**, except in `NULL` cases permitted by the constraint. When the parent table is updated or deleted from, a foreign key also specifies the action to take on referencing rows.

This lesson belongs to the **Keys and Constraints** chapter of Database SQL, using PostgreSQL as the primary hands-on context. Relational principles are general; syntax and options such as `DEFERRABLE`, `NOT VALID`, or foreign-key enforcement policies can vary by DBMS.

## 1. Why Is Referential Integrity Needed?

Suppose there are two tables:

| `customers` | | `orders` | |
| --- | --- | --- | --- |
| `customer_id` | `name` | `order_id` | `customer_id` |
| 1 | An | 101 | 1 |
| 2 | Bình | 102 | 2 |
| | | 103 | 999 |

Order `103` points to nonexistent customer `999`. If `customer_id` is only checked in application code, another write path (SQL script, scheduled job, migration, or another service) can still insert invalid data. Moreover, two transactions can modify the parent and child tables concurrently, making an application-level "`SELECT` then `INSERT`" check insufficient to guarantee data integrity.

A foreign key constraint moves that rule into the database itself:

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
```

When the constraint is active, the DBMS checks for the existence of the parent value within the transaction context and also handles updates or deletions that could break the relationship.

**A foreign key protects the existence of a relationship; it does not automatically prove every business rule.** For example, a customer that exists but has a locked account still satisfies the reference check; a business rule like "only accept orders from active customers" requires separate logic and constraints.

### Key Concepts Before Writing SQL

| Concept | Meaning |
| --- | --- |
| **Parent / referenced table** | Table containing the referenced key, e.g., `customers` |
| **Child / referencing table** | Table containing the foreign key columns, e.g., `orders` |
| **Primary key** | Unique, non-`NULL` identifier of a row |
| **Candidate / unique key** | Column set guaranteed unique and eligible as a reference target depending on the DBMS |
| **FOREIGN KEY constraint** | Rule requiring child columns to reference a parent column set |
| **Referential action** | Action when a parent key is updated or deleted: reject, cascade, set `NULL`, or set default |

A single table can be both a **child** of one table and a **parent** of another. For instance, `orders` references `customers` while being referenced by `order_items`.

## 2. Setting Up the Practice Schema

The store example uses four tables:

```mermaid
erDiagram
    customers ||--o{ orders : "places"
    orders ||--o{ order_items : "contains"
    products ||--o{ order_items : "ordered in"
    customers {
        bigint customer_id PK
        text full_name
        text email UK
    }
    orders {
        bigint order_id PK
        bigint customer_id FK
        text status
    }
    products {
        bigint product_id PK
        text product_name
    }
    order_items {
        bigint order_id PK,FK
        bigint product_id PK,FK
        integer quantity
    }
```

In this model:

- One customer can have **0 or many** orders; each order must belong to **exactly one** customer.
- One order can have many line items; in this illustrative schema, each line item must belong to an order.
- One product can be purchased in many orders; each line item references one product.
- `order_items` has a composite primary key `(order_id, product_id)` so a product does not appear on two separate rows in the same order.

### 2.1. Defining Tables with Clearly Named Foreign Keys

Run the following statements in a test PostgreSQL database. Fixed IDs are used for predictable results; auto-generated IDs are a separate topic and do not alter foreign-key semantics.

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id   BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    unit_price   NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status      TEXT NOT NULL CHECK (
        status IN ('pending', 'paid', 'cancelled')
    ),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
        ON UPDATE NO ACTION
        ON DELETE RESTRICT
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id)
        REFERENCES products(product_id)
        ON DELETE RESTRICT
);
```

Examine each part of:

```sql
CONSTRAINT fk_orders_customer
    FOREIGN KEY (customer_id)
    REFERENCES customers(customer_id)
    ON DELETE RESTRICT
```

- `CONSTRAINT fk_orders_customer` names the constraint for readable logs, metadata queries, and migrations.
- `FOREIGN KEY (customer_id)` specifies the **child table** column.
- `REFERENCES customers(customer_id)` specifies the referenced column in the **parent table**.
- `ON DELETE RESTRICT` requires rejecting parent row deletion if child rows still reference it.
- `ON UPDATE` governs changes to **the key value in the parent table**, not arbitrary updates to other parent columns.

`orders.customer_id` is marked `NOT NULL` because business rules require every order to have a customer. A foreign key **does not automatically make a child column `NOT NULL`**.

### 2.2. Inserting Valid Data

```sql
INSERT INTO customers (customer_id, full_name, email) VALUES
    (1, 'An',   'an@example.test'),
    (2, 'Binh', 'binh@example.test'),
    (3, 'Chi',  'chi@example.test');

INSERT INTO products (product_id, product_name, unit_price) VALUES
    (10, 'SQL Book', 50.00),
    (11, 'Course', 100.00);

INSERT INTO orders (order_id, customer_id, status) VALUES
    (101, 1, 'paid'),
    (102, 1, 'pending'),
    (103, 2, 'paid');

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price)
VALUES
    (101, 10, 2, 50.00),
    (101, 11, 1, 100.00),
    (103, 10, 1, 50.00);
```

This data respects all relationships: every `orders.customer_id` exists in `customers`; every `order_items.order_id` exists in `orders`; and every `order_items.product_id` exists in `products`.

## 3. What Does a Foreign Key Guarantee on INSERT and UPDATE?

### 3.1. INSERT with a Valid Reference

```sql
INSERT INTO orders (order_id, customer_id, status)
VALUES (104, 3, 'pending');
```

This succeeds because customer `3` exists, even though customer `3` had no prior orders. A foreign key allows many child rows to reference the same parent row; it **does not create a uniqueness constraint on the child column**.

### 3.2. INSERT Creating an Orphaned Reference

The statement below **intentionally causes an error**; run it individually during practice:

```sql
INSERT INTO orders (order_id, customer_id, status)
VALUES (105, 999, 'pending');
```

PostgreSQL reports a foreign key constraint violation, typically SQLSTATE `23503` (`foreign_key_violation`): `customer_id = 999` does not exist in `customers`. Row `105` is not saved.

If you are inside an explicit transaction, after a standard SQL error PostgreSQL's transaction enters an aborted state and requires `ROLLBACK`, or rolling back to an appropriate `SAVEPOINT`, before continuing.

### 3.3. UPDATE on a Foreign Key Column Must Also Be Valid

```sql
-- Valid: reassign order 102 from customer 1 to customer 2.
UPDATE orders
SET customer_id = 2
WHERE order_id = 102;
```

```sql
-- Intentionally causes an error: customer 888 does not exist.
UPDATE orders
SET customer_id = 888
WHERE order_id = 102;
```

The constraint is checked not only on inserts, but also when updating referencing data. Some checks happen at statement end or at a later constraint-check point in the transaction, depending on constraint type.

### 3.4. Insert the Parent Row Before the Child Row

With a standard immediately-checked foreign key:

```sql
BEGIN;

INSERT INTO customers (customer_id, full_name, email)
VALUES (4, 'Dung', 'dung@example.test');

INSERT INTO orders (order_id, customer_id, status)
VALUES (106, 4, 'pending');

COMMIT;
```

This order is valid. If you specify customer `4` before creating the parent record and the constraint checks immediately, the child `INSERT` fails. Later sections show how **`DEFERRABLE`** constraints can temporarily invert this order within an appropriate transaction.

## 4. What Does a Foreign Key Not Do Automatically?

Many design errors stem from assuming properties that do not belong to `FOREIGN KEY`.

| Common Assumption | Reality |
| --- | --- |
| Foreign key prevents the child column from being `NULL` | Only when `NOT NULL` or a specific `MATCH` rule is present; a standard FK can allow `NULL` |
| Foreign key guarantees child column uniqueness | Multiple child rows can reference the same parent |
| Foreign key automatically creates an index on the child column | PostgreSQL **does not auto-create an index** on the referencing column just for an FK |
| Foreign key automatically deletes children when the parent is deleted | Only when configured with `ON DELETE CASCADE`; default is usually `NO ACTION` |
| Foreign key checks "customer is active" | It checks existence of the parent link, not arbitrary business status |
| Foreign key auto-creates missing parent rows | FK rejects invalid references; it does not fabricate missing rows |
| Foreign key makes tables join automatically | FK is a constraint; combining data in queries still requires `JOIN` |
| Having an FK guarantees every write succeeds | Writes must still satisfy `CHECK`, `UNIQUE`, `NOT NULL`, triggers, and other rules |

A column named `customer_id` **is not automatically a foreign key**. It becomes referentially enforced only when the schema defines the corresponding `FOREIGN KEY`.

## 5. What Happens When Deleting a Parent Row?

Suppose you try to delete customer `1` while orders `101` and `102` belong to that customer. The DBMS must protect the relationship.

```sql
-- Intentionally causes an error with fk_orders_customer ON DELETE RESTRICT:
DELETE FROM customers
WHERE customer_id = 1;
```

`RESTRICT` rejects the operation because referencing child rows remain. Conversely, deleting customer `3` could succeed if no orders reference it; however, after the `INSERT` exercises in Section 3 you may have created orders `104`/`106` for customers `3`/`4`. Inspect current data before predicting whether a `DELETE` will succeed.

Referential actions are declared separately for:

- `ON DELETE ...`: when **the parent row is deleted**.
- `ON UPDATE ...`: when **the referenced key column in the parent changes**.

### 5.1. Five Common Referential Actions in PostgreSQL

| Action | When Parent Key Is Deleted or Changed | Suitable Scenario |
| --- | --- | --- |
| `NO ACTION` | Raises a violation if invalid references remain when the constraint is checked | Default; can combine with deferred checking when the constraint allows it |
| `RESTRICT` | Prevents changing/deleting the parent key while references exist; cannot be deferred | Relationship must be preserved; child records must be handled first |
| `CASCADE` | Deletes child rows on parent delete, or updates child FK on parent key update | Child data lifecycle or key depends directly on the parent |
| `SET NULL` | Sets the child foreign key column to `NULL` | Relationship is optional and the child column allows `NULL` |
| `SET DEFAULT` | Sets the child foreign key column to its `DEFAULT` value | A valid default key exists by intentional design |

**`NO ACTION` and `RESTRICT` usually behave identically in simple statements**, but differ in deferrability. `NO ACTION` can wait until the constraint check point if the constraint is declared `DEFERRABLE` and currently in deferred mode. `RESTRICT` cannot be deferred this way in PostgreSQL.

### 5.2. `CASCADE`: Deleting Children with the Parent Lifecycle

The `order_items` table uses:

```sql
FOREIGN KEY (order_id)
REFERENCES orders(order_id)
ON DELETE CASCADE
```

If order `101` is deleted, the line items of that order are deleted as well:

```sql
-- Example previewing the impact in a transaction, then rolling back.
BEGIN;

SELECT * FROM order_items WHERE order_id = 101;

DELETE FROM orders WHERE order_id = 101;

SELECT * FROM order_items WHERE order_id = 101;
-- No rows remain inside this transaction.

ROLLBACK;
```

`ROLLBACK` restores both the order and its line items in this example. Cascading happens synchronously within the scope of the statement/transaction, not as a background "delete later" job.

**Choose `CASCADE` based on data lifecycle ownership.** An order's line items usually have no meaning if the order itself is deleted, so cascading can make sense for `orders → order_items`. Conversely, automatically deleting all historical orders when deleting a customer can violate retention/audit requirements. In that case, use `RESTRICT`, deactivate the customer, or design an explicit retention policy.

A single `DELETE` on a parent with multi-level cascades can wipe out **many tables and many rows**. In real systems, trace the full dependency graph and affected row counts before enabling it.

### 5.3. `SET NULL`: Keep the Child, Clear the Link

Standalone example with a notes table where an assignee is optional:

```sql
CREATE TABLE support_agents (
    agent_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE support_notes (
    note_id BIGINT PRIMARY KEY,
    assigned_agent_id BIGINT NULL,
    note_text TEXT NOT NULL,
    CONSTRAINT fk_notes_agent
        FOREIGN KEY (assigned_agent_id)
        REFERENCES support_agents(agent_id)
        ON DELETE SET NULL
);

INSERT INTO support_agents VALUES (10, 'Agent A');
INSERT INTO support_notes VALUES
    (1001, 10, 'Needs action'),
    (1002, NULL, 'Unassigned');

DELETE FROM support_agents WHERE agent_id = 10;

SELECT note_id, assigned_agent_id FROM support_notes;
```

Result: note `1001` still exists, with `assigned_agent_id` set to `NULL`; note `1002` is unchanged.

If `assigned_agent_id` were declared `NOT NULL`, deleting a parent under `SET NULL` would fail against the `NOT NULL` constraint. Thus, the referential action must be compatible with whether the relationship is mandatory or optional.

### 5.4. `SET DEFAULT`: The Default Value Must Actually Exist

Suppose entries can fall back to an existing "uncategorized" group:

```sql
CREATE TABLE category_groups (
    group_id INTEGER PRIMARY KEY,
    group_name TEXT NOT NULL
);

CREATE TABLE catalog_entries (
    entry_id INTEGER PRIMARY KEY,
    group_id INTEGER NOT NULL DEFAULT 0,
    title TEXT NOT NULL,
    CONSTRAINT fk_catalog_group
        FOREIGN KEY (group_id)
        REFERENCES category_groups(group_id)
        ON DELETE SET DEFAULT
);

INSERT INTO category_groups VALUES
    (0, 'Uncategorized'),
    (1, 'Group to delete');

INSERT INTO catalog_entries VALUES
    (11, 1, 'Document A');

DELETE FROM category_groups WHERE group_id = 1;
```

When group `1` is deleted, `catalog_entries.group_id` is set to `0`. This succeeds because **a parent row with key `0` already exists**.

If `DEFAULT 0` is set while the parent table has no key `0`, `SET DEFAULT` cannot produce a valid reference and fails with a `FOREIGN KEY` error. Default values have no "special privilege" to bypass constraints.

In PostgreSQL, `ON DELETE SET NULL` has extended syntax allowing you to specify a subset of columns to set to `NULL` in a composite foreign key; do not assume that syntax and behavior exist in every DBMS. For `ON UPDATE`, verify exact version support.

## 6. Updating a Primary Key or Referenced Key

Most systems should treat technical primary keys as **immutable**, never changing them arbitrarily after creation. However, sometimes the referenced key is a mutable business code such as `country_code` or a category code.

### 6.1. `ON UPDATE RESTRICT` or `NO ACTION`

If child tables still hold the old key and the action rejects updates, changing the parent key is forbidden from leaving orphaned child rows.

```sql
-- Per the initial orders schema:
-- fk_orders_customer uses ON UPDATE NO ACTION.
UPDATE customers
SET customer_id = 900
WHERE customer_id = 1;
-- Raises an error if orders referencing customer_id = 1 still exist.
```

You can update in sequence inside a transaction if constraint modes allow it, though designing immutable technical keys is usually preferable.

### 6.2. `ON UPDATE CASCADE`

Example where department code is used as the key:

```sql
CREATE TABLE departments (
    department_code TEXT PRIMARY KEY,
    department_name TEXT NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    department_code TEXT NOT NULL,
    CONSTRAINT fk_employees_department
        FOREIGN KEY (department_code)
        REFERENCES departments(department_code)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

INSERT INTO departments VALUES ('ENG', 'Engineering');
INSERT INTO employees VALUES (1, 'ENG');

UPDATE departments
SET department_code = 'TECH'
WHERE department_code = 'ENG';

SELECT employee_id, department_code FROM employees;
```

Result: employee `1` is updated to `department_code = 'TECH'` by `ON UPDATE CASCADE`.

Cascading updates on a business key can be useful, yet changing the key of a heavily referenced parent row can touch a huge number of child records. If business codes change often, using an **immutable surrogate key** as the FK avoids cascade update costs.

## 7. Which Keys Can a Foreign Key Reference?

Typically, a foreign key references a **`PRIMARY KEY`** or a column set guaranteed **`UNIQUE`** under the DBMS's requirements.

### 7.1. Referencing a Unique Key Other Than the Primary Key

PostgreSQL allows foreign keys to reference columns with an appropriate unique constraint (or valid non-partial unique index):

```sql
CREATE TABLE currencies (
    currency_id BIGINT PRIMARY KEY,
    currency_code CHAR(3) NOT NULL UNIQUE,
    currency_name TEXT NOT NULL
);

CREATE TABLE price_lists (
    price_list_id BIGINT PRIMARY KEY,
    currency_code CHAR(3) NOT NULL,
    CONSTRAINT fk_price_lists_currency
        FOREIGN KEY (currency_code)
        REFERENCES currencies(currency_code)
);

INSERT INTO currencies VALUES
    (1, 'VND', 'Vietnamese dong'),
    (2, 'USD', 'US dollar');

INSERT INTO price_lists VALUES (10, 'VND');
```

`price_lists.currency_code` references `currencies.currency_code`, even though the parent table's primary key is `currency_id`.

In real designs, international codes may have normalization workflows and extra constraints. The core takeaway is that the target **does not have to be the PK**, but it must be a qualifying unique key.

### 7.2. Do Not Arbitrarily Reference a Non-Unique Column

```sql
CREATE TABLE cities (
    city_id BIGINT PRIMARY KEY,
    city_name TEXT NOT NULL
);
```

If multiple cities share the same name, `city_name` does not uniquely identify a parent row. A foreign key `REFERENCES cities(city_name)` will be rejected in PostgreSQL without a valid unique key on that column.

Do not add `UNIQUE(city_name)` just to make the `FOREIGN KEY` DDL compile if the domain allows duplicate city names. Reference `city_id` or a genuinely unique code instead.

### 7.3. Data Types Must Support Compatible Comparisons

A foreign key requires compatible comparison semantics between child and target columns. Do not assume a `TEXT` code like `'00123'` can safely reference an `INTEGER 123`.

If identifiers have leading zeros, coercing them to numbers can collapse distinct codes into one. Align types, collations, and key normalization rules before creating an FK.

## 8. Composite Foreign Keys and `NULL` Rules

A relationship can be based on **multiple columns**. For instance, a warehouse bin is identified by `(warehouse_id, bin_code)`.

```sql
CREATE TABLE warehouse_bins (
    warehouse_id INTEGER NOT NULL,
    bin_code TEXT NOT NULL,
    label TEXT NOT NULL,
    CONSTRAINT pk_warehouse_bins
        PRIMARY KEY (warehouse_id, bin_code)
);

CREATE TABLE stock_positions (
    stock_id BIGINT PRIMARY KEY,
    warehouse_id INTEGER,
    bin_code TEXT,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    CONSTRAINT fk_stock_bin
        FOREIGN KEY (warehouse_id, bin_code)
        REFERENCES warehouse_bins(warehouse_id, bin_code)
);
```

A child row like `(warehouse_id = 2, bin_code = 'A01')` must match **a single parent row having that exact pair**; it is not satisfied by `warehouse_id = 2` on one parent row and `bin_code = 'A01'` on another.

### 8.1. `MATCH SIMPLE`: The Common Default

In PostgreSQL, composite foreign keys default to `MATCH SIMPLE`. If **any column in the foreign key tuple is `NULL`**, the child row is exempt from matching a parent row, provided other individual constraints are satisfied.

Example with `stock_positions`:

```sql
INSERT INTO stock_positions
    (stock_id, warehouse_id, bin_code, quantity)
VALUES
    (1, NULL, NULL, 0),
    (2, 5, NULL, 0);
```

Both rows can be accepted by a `MATCH SIMPLE` FK (assuming no other constraints forbid them), even if `warehouse_id = 5` does not exist in the parent table. The `(5, NULL)` case is sometimes a **modeling gap**: part of the key is filled in while the rest is missing.

### 8.2. `MATCH FULL`: Either All NULL or All Present

If you want to forbid partially missing composite foreign keys, declare `MATCH FULL`:

```sql
CREATE TABLE stock_positions_strict (
    stock_id BIGINT PRIMARY KEY,
    warehouse_id INTEGER,
    bin_code TEXT,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    CONSTRAINT fk_stock_bin_full
        FOREIGN KEY (warehouse_id, bin_code)
        REFERENCES warehouse_bins(warehouse_id, bin_code)
        MATCH FULL
);
```

With `MATCH FULL`:

- `(NULL, NULL)` is permitted because the entire key tuple is `NULL`.
- `(5, NULL)` and `(NULL, 'A01')` are rejected because only **part** of the key tuple is `NULL`.
- `(5, 'A01')` is permitted only if the parent table has that exact `(5, 'A01')` pair.

If the relationship is always mandatory, combine with `NOT NULL` on **every column** of the foreign key; `MATCH FULL` alone still allows all columns together to be `NULL`.

### 8.3. Column Count and Order Must Match

```sql
FOREIGN KEY (warehouse_id, bin_code)
REFERENCES warehouse_bins (warehouse_id, bin_code)
```

Both column lists must have the same count and correspond in declared order. You cannot arbitrarily pair `warehouse_id` on the child with `bin_code` on the parent just because names or types look similar.

## 9. One-to-Many, One-to-One, and Many-to-Many Relationships

### 9.1. One-to-Many

`orders.customer_id` is a **non-unique** FK. Multiple orders for one customer are valid.

```text
customers(1)  ←  orders(101)
              ←  orders(102)
```

### 9.2. One-to-One

If each customer has at most one supplementary profile, the FK can also serve as the PK:

```sql
CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY,
    avatar_url TEXT,
    CONSTRAINT fk_profile_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
        ON DELETE CASCADE
);
```

`PRIMARY KEY(customer_id)` prevents two profiles from referencing the same customer; `FOREIGN KEY` guarantees that customer exists. This models "each customer has **at most** one profile"; the FK does not force **every customer to have a profile**. If existence is required on both sides, use business/transactional mechanisms or another design.

### 9.3. Many-to-Many via a Junction Table

A student can take many courses and a course can have many students:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_name TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, course_id),
    CONSTRAINT fk_enrollments_student
        FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_enrollments_course
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE CASCADE
);
```

Two separate FKs ensure both the **student** and the **course** exist; the composite PK prevents duplicate enrollment of the same pair. Cascading deletes the **enrollment** row—it does not delete the student when a course is deleted or vice versa. Choose cascade based on the junction record's lifecycle, not merely to reduce SQL statements.

## 10. Immediate vs. Deferred Checking with `DEFERRABLE`

By default, FK constraints in PostgreSQL are `NOT DEFERRABLE`, meaning you cannot postpone checking until the end of the transaction.

In certain cases, you want to **temporarily hold a not-yet-existing reference** during a multi-step process, as long as all relationships are valid by the final check point. PostgreSQL supports declaring `DEFERRABLE` with `NO ACTION`.

### 10.1. Example: Inserting Child Before Parent in One Transaction

```sql
CREATE TABLE deferred_parents (
    parent_id BIGINT PRIMARY KEY
);

CREATE TABLE deferred_children (
    child_id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL,
    CONSTRAINT fk_deferred_child_parent
        FOREIGN KEY (parent_id)
        REFERENCES deferred_parents(parent_id)
        ON DELETE NO ACTION
        DEFERRABLE INITIALLY DEFERRED
);
```

`DEFERRABLE INITIALLY DEFERRED` allows FK validation to wait until `COMMIT`:

```sql
BEGIN;

-- parent_id = 900 does not exist yet temporarily.
INSERT INTO deferred_children (child_id, parent_id)
VALUES (1, 900);

-- Complete the relationship before commit.
INSERT INTO deferred_parents (parent_id)
VALUES (900);

COMMIT;
```

The transaction can commit because by the final check point, the parent key exists. If the parent `INSERT` were omitted, `COMMIT` would be rejected due to an FK violation.

### 10.2. Controlling When Checks Happen

Two common initial modes:

- `DEFERRABLE INITIALLY IMMEDIATE`: can be switched to deferred, but checks immediately by default.
- `DEFERRABLE INITIALLY DEFERRED`: defaults to checking at transaction end, and can be switched to immediate.

Inside a transaction, PostgreSQL supports:

```sql
SET CONSTRAINTS fk_deferred_child_parent DEFERRED;
-- Or:
SET CONSTRAINTS fk_deferred_child_parent IMMEDIATE;
```

`SET CONSTRAINTS ... IMMEDIATE` triggers checking of any pending violations and raises an error if data is not yet valid.

**Key difference:** `RESTRICT` cannot be deferred like `NO ACTION`; do not replace `NO ACTION` with `RESTRICT` in examples requiring deferral. Cascade and set-value actions also have their own firing rules—not every FK side effect waits until commit.

Deferred checking is helpful when loading complex relational graphs, but should be used deliberately: it allows an inconsistent intermediate window within the transaction, and errors can surface **late at `COMMIT`**.

## 11. JOIN Queries and Foreign Keys Have Different Roles

A foreign key defines an **existence constraint**, whereas `JOIN` defines **how rows are combined in a query result**.

```sql
SELECT
    o.order_id,
    c.full_name,
    o.status
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Even with an FK, the query author must still specify the join condition when pulling data from two tables. The FK eliminates **nonexistent customer references** in enforced data; it does not make the database automatically "pull" customer names into `SELECT`.

### 11.1. `INNER JOIN` Does Not Show Customers Without Orders

```sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

`LEFT JOIN` retains customers with no orders yet, placing `NULL` in the `orders` columns of those result rows. Seeing `NULL` on the right side of a `LEFT JOIN` **is not an FK violation**: it is a synthetic join result row, not an `orders` record containing an orphaned foreign key.

### 11.2. FK Does Not Prevent Row Multiplication in One-to-Many Joins

If a customer has two orders, joining `customers` to `orders` yields two rows for that customer. That is completely faithful to the relationship. To count customers, specify the right aggregation grain—such as `COUNT(DISTINCT c.customer_id)` or grouping by customer; do not use `DISTINCT` as a band-aid to hide a poorly understood `JOIN`.

## 12. Migrating Legacy Data: Finding and Resolving Orphans Before VALIDATE

Legacy systems may have stored data before an FK existed. When adding a new constraint, child rows without a parent will cause validation to fail.

Suppose a legacy import table exists:

```sql
CREATE TABLE legacy_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NULL,
    note_text TEXT
);

INSERT INTO legacy_orders VALUES
    (501, 1, 'Valid'),
    (502, 999, 'Nonexistent customer'),
    (503, NULL, 'No customer assigned');
```

### 12.1. Finding Records Without a Matching Parent Row

```sql
SELECT l.order_id, l.customer_id
FROM legacy_orders AS l
LEFT JOIN customers AS c
    ON c.customer_id = l.customer_id
WHERE l.customer_id IS NOT NULL
  AND c.customer_id IS NULL
ORDER BY l.order_id;
```

Result: order `502` references `customer_id = 999`.

You can also use `NOT EXISTS`:

```sql
SELECT l.order_id, l.customer_id
FROM legacy_orders AS l
WHERE l.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_id = l.customer_id
  );
```

Both queries **skip `NULL` foreign keys** because in this design the foreign key is optional. If every order must have a customer, add `NOT NULL` after resolving missing data and confirming business rules.

### 12.2. Adding the Constraint After Data Is Clean

The standard approach is to verify zero orphans remain and then add the FK:

```sql
-- Run only once data is valid.
ALTER TABLE legacy_orders
ADD CONSTRAINT fk_legacy_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
ON DELETE RESTRICT;
```

PostgreSQL validates existing rows when creating the constraint normally. If `customer_id = 999` still exists, the `ALTER TABLE` fails.

### 12.3. PostgreSQL `NOT VALID` and `VALIDATE CONSTRAINT`

For large tables, PostgreSQL provides an incremental workflow:

```sql
ALTER TABLE legacy_orders
ADD CONSTRAINT fk_legacy_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
NOT VALID;
```

`NOT VALID` lets you add the constraint without **scanning and validating all existing rows** upfront. It still enforces FK protection for all new inserts and relevant updates after creation; it does **not** disable the FK entirely.

Once old violating rows have been resolved, validate the full table:

```sql
ALTER TABLE legacy_orders
VALIDATE CONSTRAINT fk_legacy_orders_customer;
```

If orphans remain, validation fails and the constraint stays unmarked as validated for historical data.

Never automatically overwrite `customer_id = 999` with `NULL` or delete row `502` without a data-remediation policy. You may need to restore the customer from source records, map IDs, link to a verified record, or quarantine bad rows for reconciliation.

For large data migrations, `NOT VALID`/`VALIDATE CONSTRAINT` reduces lock duration during initial constraint creation, yet commands still take locks and affect system load. Execute according to a planned migration runbook rather than assuming operations are "lock-free."

## 13. Indexing Foreign Keys and Performance Impact

To check whether a parent key exists, PostgreSQL uses a qualifying unique target, typically backed by a `PRIMARY KEY` or `UNIQUE` index.

However, PostgreSQL **does not automatically create an index on the child column when declaring a FOREIGN KEY**.

Consider the relationship:

```text
customers(customer_id PRIMARY KEY)
       ↓
orders(customer_id FOREIGN KEY)
```

When deleting or changing a customer's key, the database must find `orders` rows referencing that customer. If `orders` has millions of rows and lacks an index on `orders.customer_id`, checking or executing the referential action may scan a vast number of rows.

You can create child-side indexes:

```sql
CREATE INDEX idx_orders_customer_id
    ON orders(customer_id);

CREATE INDEX idx_order_items_product_id
    ON order_items(product_id);
```

Why does the example add an index for `order_items.product_id`? The composite primary key `(order_id, product_id)` already created an index with `order_id` as its leading column, which helps look up rows by `order_id`. Yet queries filtering only by `product_id` may need a dedicated index on `product_id`, especially when deleting/modifying products or frequently querying line items by product.

### When Should You Create an Index?

- The FK is on a large child table and parent keys are frequently deleted or updated.
- The application frequently `JOIN`s or filters on the foreign key column.
- Cascading operations may touch large numbers of child records.
- Actual analysis shows child-side lookup cost is significant.

Indexes carry storage and write-maintenance costs. On small tables, extra indexes may offer little real benefit. Use `EXPLAIN`/`EXPLAIN ANALYZE` in a suitable environment to evaluate; do not blindly index every column by rote formula.

## 14. Referential Integrity in Concurrent Transactions

Referential checking is not merely running `SELECT 1 FROM parents WHERE id = ?` before every write. When two transactions operate concurrently, verification also involves locking and isolation levels.

A theoretical scenario:

```text
Transaction A                         Transaction B
-------------                         -------------
Check that customer 1 exists
                                      Delete customer 1
INSERT order with customer_id = 1
```

If the application only checks on its own without an FK, an invalid state can arise depending on commit order and isolation level. With an enforced FK, the database coordinates the necessary checks and locks to prevent committing a constraint-violating reference.

In PostgreSQL, FK checks can acquire locks related to parent rows, causing parent key deletes/updates to wait on other transactions. Therefore:

- **Lock waits** between child inserts and parent deletes/updates under contention can be normal behavior.
- A transaction can fail with a **deadlock** or **timeout** if concurrent flows acquire locks in inconsistent orders.
- Keep transactions short, access tables in a consistent order, maintain appropriate indexes, and handle retries in the application layer for retryable errors.
- Do not disable FKs just to reduce contention errors; diagnose lock ordering and transaction patterns instead.

**An FK keeps committed data referentially valid**, yet it does not make every concurrent combination of operations automatically business-correct. For instance, two orders with the same business code still need `UNIQUE(order_code)`.

## 15. Foreign Keys and Business Lifecycle: Soft Delete, Tenants, and Authorization

### 15.1. Soft Delete Does Not Trigger `ON DELETE`

If the system "deletes" a customer by updating a row:

```sql
UPDATE customers
SET full_name = '[Deactivated]'
WHERE customer_id = 2;
```

that is a normal column `UPDATE`, not a `DELETE` of the parent row and not a change to `customer_id`. `ON DELETE CASCADE` or `ON DELETE RESTRICT` **is not triggered by this kind of soft delete**.

In real systems, soft delete typically uses columns like `deleted_at` or `is_deleted`. An FK still allows orders to reference a soft-deleted parent because the parent row still exists. If business rules forbid creating new orders for deactivated customers, enforce that separately at the application layer or via specialized constraints/transactions.

### 15.2. FK Does Not Replace Authorization

An FK only answers: "Does the referenced parent row exist?" It does not answer: "Is the current user allowed to see this parent row?" Queries, APIs, and security policies must still enforce access control on actual data.

### 15.3. Composite Foreign Keys Prevent Cross-Tenant References

In a multi-tenant model, you may need to guarantee that an order only references a customer belonging to the same tenant.

Example:

```sql
CREATE TABLE tenant_customers (
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    full_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE tenant_orders (
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    CONSTRAINT fk_tenant_order_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES tenant_customers(tenant_id, customer_id)
);
```

A row `tenant_orders(tenant_id = 10, customer_id = 7)` is only valid if customer `(10, 7)` exists. It **cannot** reference customer `(20, 7)` from another tenant.

This constraint protects cross-key consistency; the application must still verify the caller is authorized to act within `tenant_id = 10`. Multi-tenant designs must combine FKs, unique keys, tenant filtering, authorization, and transactions.

## 16. Self-Referencing Foreign Keys and Cyclic Relationships

A table can reference itself—for example, each employee has a manager who is also an employee.

```sql
CREATE TABLE staff (
    staff_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT NULL,
    CONSTRAINT fk_staff_manager
        FOREIGN KEY (manager_id)
        REFERENCES staff(staff_id)
        ON DELETE SET NULL
);

INSERT INTO staff (staff_id, full_name, manager_id)
VALUES
    (1, 'Director', NULL),
    (2, 'Leader', 1),
    (3, 'Developer', 2);
```

`manager_id = NULL` indicates no manager assigned. Deleting `staff_id = 2` under `SET NULL` leaves `staff_id = 3` intact with its manager link cleared.

### Self-Referencing FKs Do Not Prevent Business Cycles

Two employees could be updated to manage each other as long as both IDs exist:

```text
staff 2 → manager 3
staff 3 → manager 2
```

Every reference is FK-valid, yet the org chart contains a **cycle**. If business rules require an acyclic tree structure, you must add a dedicated cycle-prevention mechanism. An FK guarantees **the target exists**, not that the reference graph is acyclic.

Mutually referencing tables with circular FKs are also cases that may require transactions, `DEFERRABLE`, and carefully planned insertion order.

## 17. Design Limitations of FOREIGN KEY

### 17.1. Standard FKs Cannot Polymorphically Reference Multiple Tables

Suppose you design a table:

```text
comments(
  target_type = 'order' or 'product',
  target_id = ...
)
```

and wish for a single FK to automatically reference `orders` when `target_type = 'order'` and `products` when `target_type = 'product'`. A standard FK **cannot dynamically switch target tables based on a column value**.

You can design per-entity junction tables, a shared supertype parent table, or another suitable pattern. If you rely on `target_type`/`target_id` without a true FK, you need an alternative integrity strategy and must accept its added complexity.

### 17.2. Do Not Expect FKs Across Databases or Services

In PostgreSQL, standard FKs operate between tables inside **the same database**; you cannot simply write `REFERENCES` to create an FK to another PostgreSQL database or an external API. Other DBMSs have their own scopes and limits, and standard FKs do not enforce integrity across independent microservices.

If one service stores `customer_id` while another service owns the customers table, decide whether to accept soft references or implement synchronization, events, existence checks, and compensating actions on change. Do not call it a database FK when it is really just a matching column name.

### 17.3. Does Not Substitute for Other Data Rules

- `UNIQUE` prevents duplicate business keys.
- `CHECK` bounds single-row values, such as `quantity > 0`.
- `NOT NULL` requires mandatory presence.
- FK maintains links to existing parent rows.
- Rules such as "only `paid` orders may issue invoices" require dedicated business modeling and controls.

Desired consistency comes from combining constraints; no single `FOREIGN KEY` replaces them all.

## 18. Notable Differences Across DBMSs

Not every engine supports all of the PostgreSQL options shown above.

| DBMS | Key FK Notes |
| --- | --- |
| **PostgreSQL** | Supports `DEFERRABLE`, `MATCH FULL`, `NOT VALID`/`VALIDATE CONSTRAINT`, and `CASCADE`/`SET NULL`/`SET DEFAULT`/`NO ACTION`/`RESTRICT`. Does not auto-index child columns. |
| **MySQL/InnoDB** | Enforces FKs on supporting engines (InnoDB); requires appropriate indexes and InnoDB may auto-create a child index if missing. Does not support PostgreSQL-style deferred checking; `NO ACTION` behaves like `RESTRICT` in practice. `SET DEFAULT` is not supported as an FK action in InnoDB. |
| **SQL Server** | Supports `ON DELETE`/`ON UPDATE` (`NO ACTION`, `CASCADE`, `SET NULL`, `SET DEFAULT`), but has no PostgreSQL-style `DEFERRABLE` transaction checking. Can create unchecked constraints with `WITH NOCHECK`; pay attention to trusted/untrusted state in operations. |
| **Oracle Database** | Supports foreign keys and `DEFERRABLE` constraints; `ON DELETE CASCADE` and `ON DELETE SET NULL` are common options. Do not assume Oracle supports `ON UPDATE CASCADE` with PostgreSQL syntax. |
| **SQLite** | Requires enabling FK enforcement per connection via `PRAGMA foreign_keys = ON` on supported builds, usually outside a transaction. Supports referential actions and deferred constraints with its own syntax. |

SQLite example:

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE parent (
    id INTEGER PRIMARY KEY
);

CREATE TABLE child (
    id INTEGER PRIMARY KEY,
    parent_id INTEGER REFERENCES parent(id)
);

INSERT INTO child (id, parent_id) VALUES (1, 999);
-- With foreign_keys ON, rejected if parent 999 does not exist.
```

**Especially important for SQLite:** Declaring `REFERENCES` in DDL is not enough to conclude every connection is enforcing FKs. The application or connection library must ensure the pragma is enabled properly. Changing `PRAGMA foreign_keys` while a transaction is open does not toggle enforcement on/off mid-transaction.

The same business intent may require different DDL when migrating to another DBMS. Check engine version, storage engine, and migration tooling before reusing statements verbatim.

## 19. How Should Applications Handle FK Errors?

When the database rejects an `INSERT`, `UPDATE`, or `DELETE` due to an FK, the application should treat it as a **data integrity violation**, not a transient glitch to ignore.

Example with Java JDBC when creating an order:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public class OrderRepository {
    public void createOrder(
            Connection connection,
            long orderId,
            long customerId
    ) throws SQLException {
        String sql = """
            INSERT INTO orders (order_id, customer_id, status)
            VALUES (?, ?, 'pending')
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            statement.setLong(2, customerId);
            statement.executeUpdate();
        }
    }
}
```

If the customer does not exist, PostgreSQL typically returns SQLSTATE `23503`. The service layer can translate this into an appropriate message—such as "referenced customer does not exist"—while logging the constraint identifier and diagnostic details for investigation.

Do not catch every `SQLException` and silently insert a dummy customer or delete related orders without a business requirement. When creating an order and its line items in a single transaction, an FK error should roll back related changes and return a clear error to the caller.

### Error Messages Pinpoint Where the Link Broke

In PostgreSQL, error messages typically include the constraint name (e.g., `fk_orders_customer`), related table, and missing referenced value. Meaningful constraint names speed up diagnosis. In production, however, limit raw details exposed to end users to avoid leaking schema internals or sensitive data.

## 20. Practice Exercises

Exercises use the `customers`, `orders`, `products`, and `order_items` schema from the start of the lesson. If you ran data-modifying commands in earlier sections, reset the test database to the expected state or predict outputs based on the current state.

### Exercise 1 — Inserting an Order for a Nonexistent Customer

```sql
INSERT INTO orders (order_id, customer_id, status)
VALUES (201, 404, 'pending');
```

**Question:** What happens when customer `404` does not exist in `customers`?

**Answer:** Rejected by `fk_orders_customer`; PostgreSQL typically returns `23503`. Takeaway: an FK does not auto-create missing customers.

### Exercise 2 — Deleting an Order That Has Line Items

```sql
BEGIN;

DELETE FROM orders WHERE order_id = 101;

SELECT * FROM order_items WHERE order_id = 101;

ROLLBACK;
```

**Answer:** Inside the transaction, line items belonging to order `101` are deleted due to `ON DELETE CASCADE`. After `ROLLBACK`, both the order and its line items are restored. Not every FK relationship cascades: this is the action explicitly declared for `fk_order_items_order`.

### Exercise 3 — Deleting a Customer Who Has Orders

```sql
DELETE FROM customers WHERE customer_id = 1;
```

**Answer:** Rejected if any orders still reference customer `1`, because `fk_orders_customer` specifies `ON DELETE RESTRICT`. Do not assume `CASCADE` from `orders` to `order_items` automatically lets you delete `customers`; cascade scope applies per individual FK.

### Exercise 4 — Nullable Foreign Key?

Create an optional contact table:

```sql
CREATE TABLE tickets (
    ticket_id BIGINT PRIMARY KEY,
    customer_id BIGINT NULL REFERENCES customers(customer_id),
    summary TEXT NOT NULL
);

INSERT INTO tickets VALUES (1, NULL, 'Unidentified customer');
```

**Answer:** The `INSERT` is valid because `customer_id` is `NULL` and the relationship is optional. If every ticket must belong to a customer, add `NOT NULL` when designing the column.

### Exercise 5 — Composite Foreign Key and MATCH FULL

Given `warehouse_bins` with parent key `(5, 'A01')`, predict the outcome:

| Child FK Value | `MATCH SIMPLE` | `MATCH FULL` |
| --- | --- | --- |
| `(5, 'A01')` | Valid | Valid |
| `(5, 'B99')` | Error if parent lacks this pair | Error if parent lacks this pair |
| `(5, NULL)` | Permitted by FK | Not permitted |
| `(NULL, NULL)` | Permitted by FK | Permitted by FK |

**Explanation:** `MATCH FULL` requires either all FK columns to be `NULL`, or all columns to have values matching a parent row. Individual `NOT NULL` constraints on columns may reject some rows in the table for separate reasons.

### Exercise 6 — Adding an FK to Legacy Data with Orphans

`legacy_orders` has row `(order_id = 502, customer_id = 999)`. Write a query to find orphans.

**Suggested answer:**

```sql
SELECT l.order_id, l.customer_id
FROM legacy_orders AS l
WHERE l.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_id = l.customer_id
  );
```

The next step is verifying data sources and remediation rules; never arbitrarily delete records just to pass validation.

### Exercise 7 — One-to-One or One-to-Many?

`customer_profiles.customer_id` is both a PK and an FK to `customers.customer_id`. Can you store two profiles with the same `customer_id = 1`?

**Answer:** No, because the **`PRIMARY KEY`** on `customer_profiles` prevents duplicates. If there were only an FK without a PK or `UNIQUE` on `customer_id` in the profiles table, multiple profile rows referencing the same customer could be saved.

### Exercise 8 — Why Is a Child-Side Index Needed?

Table `orders` has millions of rows and `customers` is small. What kind of data scan is deleting a customer likely to trigger if `orders(customer_id)` has no index?

**Answer:** The database may have to scan many rows in `orders` to detect orders referencing that customer or execute cascade actions. An index on the child-side foreign key usually makes lookups by `customer_id` much faster; still check actual workload and execution plans.

### Exercise 9 — Does an FK Prevent Management Cycles?

Table `staff` has `manager_id` referencing `staff_id`. Employee A manages B, and then A is updated to report to B. Both IDs exist. Does the FK report an error?

**Answer:** Normally no: both references point to existing rows. Forbidding organizational cycles requires separate tree/graph validation beyond FK checks.

### Exercise 10 — Choosing Delete Actions

Propose an appropriate action for each relationship and explain the business rule:

| Relationship | A Reasonable Choice | Reason |
| --- | --- | --- |
| Order → order line items | `ON DELETE CASCADE` | Line items depend on the order's lifecycle, if deleting orders is allowed |
| Customer → paid orders | `ON DELETE RESTRICT` | Transaction history must be preserved; consider soft delete for customers |
| Employee → assigned notes | `ON DELETE SET NULL` | Notes still need to remain when an employee leaves the system |
| Category → products | `RESTRICT` or `SET NULL` | Depends on whether products can exist independently and whether categories can be removed |

**There is no single right action for every system.** Design must reflect record lifecycles and retention requirements.

## 21. How to Reason About and Design FOREIGN KEYs

When asked to link two tables, answer in order:

1. **What relationship exists between the two record types?** Identify parent and child from data semantics.
2. **How many parent rows does each child row reference?** A single key, a composite key, or a junction table for many-to-many?
3. **Is the target key genuinely unique?** Use a PK or qualifying `UNIQUE` key; never force a non-unique column to be `UNIQUE` just to make DDL run.
4. **Is the relationship mandatory or optional?** Use `NOT NULL` and the matching `MATCH` rule accordingly.
5. **When the parent is deleted, do children still make sense?** Choose `RESTRICT`/`NO ACTION`, `CASCADE`, `SET NULL`, or `SET DEFAULT` based on business rules.
6. **Can the parent key change?** If yes, consider `ON UPDATE CASCADE` or design a stable surrogate key.
7. **Are there multi-step transactions or legacy data imports?** Account for insertion order, `DEFERRABLE`, orphaned data, `NOT VALID`, and validation.
8. **How large is the child table?** Consider appropriate indexes so parent operations and `JOIN`s do not scan excessive rows.
9. **Are there rules beyond "parent exists"?** Active status, tenant isolation, authorization, cycle prevention, history, and auditing may all need separate mechanisms.
10. **Does your DBMS and version support that syntax?** Do not assume every engine implements `MATCH FULL`, `DEFERRABLE`, or `SET DEFAULT` identically to PostgreSQL.

The result of good design is that **orphaned child rows cannot be stored** in committed data, while update and delete behavior is decided explicitly before deployment. `FOREIGN KEY` is a crucial database-level integrity barrier; to keep a system business-correct, pair it with primary keys, `UNIQUE`, `NOT NULL`, `CHECK`, transactions, indexes, and data lifecycle rules.
