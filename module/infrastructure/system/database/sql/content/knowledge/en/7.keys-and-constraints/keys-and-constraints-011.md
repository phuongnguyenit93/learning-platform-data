# Naming, Adding, Dropping, and Inspecting Constraint Violation Errors

In a relational database, **constraints** enable the DBMS to reject changes that would cause data to violate declared rules. For instance, order IDs must not duplicate, an order must belong to an existing customer, purchase quantity must be greater than 0, and order status must stay within an allowed list.

Declaring a new constraint is only part of the job. When operating a real schema, we also need to **name constraints clearly**, **add constraints to tables that already hold data**, **drop or rename constraints when rules evolve**, and **read violation errors accurately** to handle them at the source. Notably, adding a constraint can fail if legacy data already violates it.

This lesson belongs to the **Keys and Constraints** chapter of the **Database SQL** module. Primary hands-on examples use **PostgreSQL 15+** with a dedicated schema named **constraint_lab**. The final sections highlight differences to watch out for in MySQL, SQL Server, and SQLite.

## 1. Hands-On Objectives

After this lesson, you will be able to:

1. Distinguish **PRIMARY KEY, UNIQUE, FOREIGN KEY, CHECK, and NOT NULL** constraints and the role of **DEFAULT**.
2. Name constraints following a consistent convention that is readable in error messages.
3. Declare constraints inside **CREATE TABLE** or add them later via **ALTER TABLE**.
4. Rename and drop constraints in a controlled manner.
5. Detect legacy rows violating a constraint, fix them, and validate compliance.
6. Look up installed constraints in database metadata.
7. Recognize common PostgreSQL **SQLSTATE** error codes and distinguish root causes of violations.

This is a lab using synthetic data. Only run schema-modifying statements inside a **dedicated practice database**; avoid running them directly on tables serving a live application.

## 2. What Types of Constraints Exist?

| Type | Purpose | Example | Violation Case |
| --- | --- | --- | --- |
| **PRIMARY KEY** | Uniquely identifies each row; cannot be NULL | orders.order_id | Inserting two orders with the same order_id |
| **UNIQUE** | Prevents duplicate values or value combinations | customers.email | Two customers sharing the same email |
| **FOREIGN KEY** | Ensures referenced values match a valid row in a parent table | orders.customer_id → customers.customer_id | Creating an order for a nonexistent customer |
| **CHECK** | Accepts only data satisfying a declared predicate | quantity > 0 | Inserting quantity equal to 0 |
| **NOT NULL** | Requires a column to have a value | customers.full_name | Inserting a NULL customer name |

**DEFAULT** often appears alongside constraints, yet it is a **rule supplying a value when omitted**, not a validity check equivalent to CHECK or FOREIGN KEY. Example:

~~~sql
status TEXT NOT NULL DEFAULT 'pending'
~~~

If `status` is omitted from `INSERT`, PostgreSQL uses `'pending'`. If `NULL` is explicitly inserted, **NOT NULL** still rejects it. `DEFAULT` does not automatically turn user-supplied `NULL` values into `'pending'`.

### PRIMARY KEY and UNIQUE Are Not Completely Identical

- A table can have **one PRIMARY KEY constraint**, consisting of one or more columns.
- A table can have **multiple UNIQUE constraints** on different columns or column combinations.
- Columns in a PRIMARY KEY must have values, so semantically they **cannot be NULL**.
- In PostgreSQL, standard UNIQUE allows **multiple NULLs** because NULL is not treated as equal to a known value under default uniqueness checking. PostgreSQL 15+ supports the **NULLS NOT DISTINCT** option when NULLs should be treated as duplicates.

Example of a composite primary key for order line items:

~~~sql
CONSTRAINT pk_order_items PRIMARY KEY (order_id, product_id)
~~~

It prevents a product from appearing on two separate rows within the same order, while still allowing that product to appear across many different orders.

### CHECK and NULL Are a Common Trap

In SQL, **CHECK** rejects a value only when the predicate evaluates to **FALSE**. If the expression evaluates to **UNKNOWN** because of NULL, PostgreSQL does not treat that as a CHECK violation:

~~~sql
price NUMERIC(12, 2) CHECK (price > 0)
~~~

The definition above **does not forbid `price = NULL`**. To require a price that is both present and greater than 0, write:

~~~sql
price NUMERIC(12, 2) NOT NULL
    CONSTRAINT ck_items_price_positive CHECK (price > 0)
~~~

In practice, the CHECK constraint name should describe the **rule**, while NOT NULL captures the **must have a value** requirement.

## 3. Naming Constraints Deliberately

If left unnamed, the DBMS auto-generates names such as **orders_customer_id_fkey** or **products_price_check**. Auto-generated names are valid, yet can shift when renaming tables, adding multiple checks, or migrating across SQL dialects.

When naming constraints explicitly, adopt a consistent convention:

| Suggested Prefix | Type | Examples |
| --- | --- | --- |
| **pk_** | PRIMARY KEY | pk_customers, pk_order_items |
| **uq_** | UNIQUE | uq_customers_email, uq_products_sku |
| **fk_** | FOREIGN KEY | fk_orders_customer, fk_order_items_product |
| **ck_** | CHECK | ck_items_quantity_positive, ck_orders_status |

Include the table name and a brief description of the column or rule. For instance, **fk_orders_customer** reads as "foreign key from orders to customer," while **ck_orders_status** clearly states the CHECK validates order status.

**Practical guidelines:**

1. Use lowercase and underscores to avoid needing double quotes around identifiers.
2. Keep names descriptive yet concise; PostgreSQL's default identifier limit is **63 bytes**, so overly long names get truncated.
3. Avoid generic names like **constraint1**, **check_valid**, or **fk_id**.
4. Standardize on one convention project-wide; many migration tools must reference constraint names **exactly**.
5. Do not assume every DBMS shares the same name-uniqueness scope. In PostgreSQL, constraint names can be reused on other tables, yet some constraints create indexes, and **index names must fit schema-wide naming scope**. Including the table name avoids collisions.

In PostgreSQL, unquoted identifiers are folded to lowercase. For example, **CK_Orders_Status** and **ck_orders_status** without quotes refer to the same identifier. If you declare a case-sensitive name with double quotes, all subsequent management commands must keep quoting it identically—which is rarely necessary for this lesson.

## 4. Creating a Practice Dataset with Named Constraints

Create a practice database and connect to it. Inside that database, run the following SQL block **once**. The example uses a dedicated schema to avoid colliding with table names from earlier lessons:

~~~sql
CREATE SCHEMA constraint_lab;

CREATE TABLE constraint_lab.customers (
    customer_id INTEGER NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email),
    CONSTRAINT ck_customers_name_nonempty
        CHECK (LENGTH(BTRIM(full_name)) > 0)
);

CREATE TABLE constraint_lab.products (
    product_id INTEGER NOT NULL,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku UNIQUE (sku),
    CONSTRAINT ck_products_price_nonnegative
        CHECK (unit_price >= 0)
);

CREATE TABLE constraint_lab.orders (
    order_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES constraint_lab.customers (customer_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_orders_status
        CHECK (status IN ('pending', 'paid', 'completed', 'cancelled'))
);

CREATE TABLE constraint_lab.order_items (
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id)
        REFERENCES constraint_lab.orders (order_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_items_product
        FOREIGN KEY (product_id)
        REFERENCES constraint_lab.products (product_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_items_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_items_price_nonnegative CHECK (unit_price >= 0)
);
~~~

Worth noting: the **products** table intentionally **does not yet have a CHECK on `stock_quantity`**, even though that column is already NOT NULL. We will add this constraint later to demonstrate handling violating legacy data.

Insert sample data in dependency order: parent tables first, child tables second.

~~~sql
INSERT INTO constraint_lab.customers
    (customer_id, full_name, email, phone)
VALUES
    (1, 'Nguyễn An', 'an@example.test', '0900000001'),
    (2, 'Trần Bình', 'binh@example.test', NULL),
    (3, 'Lê Chi', 'chi@example.test', '0900000003');

INSERT INTO constraint_lab.products
    (product_id, sku, product_name, unit_price, stock_quantity)
VALUES
    (101, 'SKU-101', 'Keyboard', 850000, 20),
    (102, 'SKU-102', 'Mouse', 250000, 50),
    (103, 'SKU-103', 'Headphones', 500000, 0);

INSERT INTO constraint_lab.orders
    (order_id, customer_id, status, placed_at)
VALUES
    (1001, 1, 'paid', '2026-02-01 09:00:00+07'),
    (1002, 2, 'pending', '2026-02-02 10:00:00+07');

INSERT INTO constraint_lab.order_items
    (order_id, product_id, quantity, unit_price)
VALUES
    (1001, 101, 1, 850000),
    (1001, 102, 2, 250000),
    (1002, 103, 1, 500000);
~~~

Emails in the **example.test** domain are illustrative only. The dataset has **3 customers, 3 products, 2 orders, and 3 line items**. A small dataset makes it easy to see exactly which constraint blocks a given operation.

### Distinguishing Column-Level and Table-Level Constraints

A single column can declare CHECK right after its data type:

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

Or use a named table-level constraint:

~~~sql
quantity INTEGER NOT NULL,
CONSTRAINT ck_items_quantity_positive CHECK (quantity > 0)
~~~

Both forms enforce the exact same condition. The table-level form is generally more convenient when you want **explicit naming**, expressions spanning **multiple columns**, or management via ALTER TABLE.

Multi-column constraints, such as a composite PRIMARY KEY, must list the full combination:

~~~sql
CONSTRAINT pk_order_items PRIMARY KEY (order_id, product_id)
~~~

In PostgreSQL 15–17, **NOT NULL** is managed as a column attribute, normally added or removed via **ALTER COLUMN ... SET/DROP NOT NULL** rather than using the ADD/DROP CONSTRAINT syntax used for CHECK, UNIQUE, or FOREIGN KEY.

## 5. Looking Up Existing Constraint Names and Definitions

Never guess constraint names from old messages or assumptions. Inspect current metadata before running ALTER TABLE.

### 5.1. Querying INFORMATION_SCHEMA

~~~sql
SELECT
    table_name,
    constraint_name,
    constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'constraint_lab'
ORDER BY table_name, constraint_type, constraint_name;
~~~

This query lists core constraints such as **PRIMARY KEY**, **UNIQUE**, **FOREIGN KEY**, and **CHECK** exposed by `INFORMATION_SCHEMA`. Scope and details also depend on the DBMS and the connected account's privileges.

To see which columns participate in key constraints:

~~~sql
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
 AND kcu.table_catalog = tc.table_catalog
 AND kcu.table_schema = tc.table_schema
 AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'constraint_lab'
ORDER BY tc.table_name, tc.constraint_name, kcu.ordinal_position;
~~~

**CHECK** constraints do not necessarily have rows in **key_column_usage** the way primary or foreign keys do. Hence this query is best suited for inspecting key-column constraints; to view **CHECK expressions**, use the dedicated query in the next subsection.

### 5.2. Viewing Actual Definitions in PostgreSQL

~~~sql
SELECT
    tbl.relname AS table_name,
    c.conname AS constraint_name,
    c.contype AS constraint_kind,
    c.convalidated AS is_validated,
    pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint AS c
JOIN pg_class AS tbl
    ON tbl.oid = c.conrelid
JOIN pg_namespace AS ns
    ON ns.oid = tbl.relnamespace
WHERE ns.nspname = 'constraint_lab'
ORDER BY tbl.relname, c.conname;
~~~

In PostgreSQL's catalog, **contype** is a type code: **p** = PRIMARY KEY, **u** = UNIQUE, **f** = FOREIGN KEY, **c** = CHECK, plus other supported types. **convalidated** indicates whether the constraint has been verified against legacy data; this field is especially useful for **CHECK/FK constraints added with NOT VALID**.

To inspect mandatory columns:

~~~sql
SELECT
    table_name,
    column_name,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'constraint_lab'
ORDER BY table_name, ordinal_position;
~~~

**`is_nullable = 'NO'`** indicates the column disallows NULL according to metadata. Never search only `pg_constraint` in PostgreSQL 15–17 for NOT NULL and conclude a column has no NULL enforcement.

In **psql**, the utility command:

~~~text
\d constraint_lab.orders
~~~

shows columns, keys, indexes, and constraints right in the terminal. This is a **psql command**, not standard SQL; do not paste it into a Query Tool that only accepts SQL statements.

## 6. Adding CHECK to a Table That Already Has Data

Suppose a new requirement arrives: **`stock_quantity` must not be negative**. Because `products` currently lacks this CHECK, you can add it:

~~~sql
ALTER TABLE constraint_lab.products
ADD CONSTRAINT ck_products_stock_nonnegative
CHECK (stock_quantity >= 0);
~~~

If all existing rows are valid, the command succeeds. Thereafter, any `INSERT` or `UPDATE` attempting to set negative inventory is blocked.

### 6.1. When Legacy Data Already Violates the Rule: ADD CONSTRAINT Fails

To demonstrate a migration hitting bad data, start this section from the state **before creating the `stock_quantity` CHECK**, then intentionally set negative stock:

~~~sql
UPDATE constraint_lab.products
SET stock_quantity = -3
WHERE product_id = 102;
~~~

Now:

~~~sql
SELECT product_id, sku, stock_quantity
FROM constraint_lab.products
WHERE stock_quantity < 0;
~~~

returns product **102**. If you try:

~~~sql
ALTER TABLE constraint_lab.products
ADD CONSTRAINT ck_products_stock_nonnegative
CHECK (stock_quantity >= 0);
~~~

PostgreSQL rejects it because the table currently has at least one violating row. **No new constraint was added by that failing command.** If your execution tool wraps statements in a transaction, handle the aborted transaction before running the next step.

In practice, **find and fix violating records first**, then add the constraint so the DBMS validates the entire dataset:

~~~sql
UPDATE constraint_lab.products
SET stock_quantity = 0
WHERE stock_quantity < 0;

ALTER TABLE constraint_lab.products
ADD CONSTRAINT ck_products_stock_nonnegative
CHECK (stock_quantity >= 0);
~~~

Here, changing `-3` to `0` **is purely a sample data fix decision**. In a real system, negative inventory may reflect backorders or inventory discrepancies, so investigate before modifying values.

### 6.2. NOT VALID and VALIDATE CONSTRAINT

PostgreSQL allows adding **CHECK** and **FOREIGN KEY** constraints to large tables in two phases:

1. **ADD CONSTRAINT ... NOT VALID:** creates the constraint without scanning and validating all existing rows upfront.
2. **VALIDATE CONSTRAINT:** checks existing rows; marks the constraint valid only when zero violations remain.

The following example **replaces** the "fix first then ADD" path above; do not run it if a constraint with the same name already exists. Starting with `stock_quantity = -3` and no CHECK yet:

~~~sql
ALTER TABLE constraint_lab.products
ADD CONSTRAINT ck_products_stock_nonnegative
CHECK (stock_quantity >= 0) NOT VALID;
~~~

This command can succeed even while record 102 still holds negative `stock_quantity`. However, the constraint **is already active for newly inserted data and updated rows**. **NOT VALID does not mean checks are disabled for new changes.**

Try validating immediately:

~~~sql
ALTER TABLE constraint_lab.products
VALIDATE CONSTRAINT ck_products_stock_nonnegative;
~~~

Validation fails while violating rows remain. After fixing the row:

~~~sql
UPDATE constraint_lab.products
SET stock_quantity = 0
WHERE product_id = 102;

ALTER TABLE constraint_lab.products
VALIDATE CONSTRAINT ck_products_stock_nonnegative;
~~~

Now `convalidated` in `pg_constraint` becomes **TRUE**.

~~~sql
SELECT c.conname, c.convalidated
FROM pg_constraint AS c
JOIN pg_class AS t ON t.oid = c.conrelid
JOIN pg_namespace AS n ON n.oid = t.relnamespace
WHERE n.nspname = 'constraint_lab'
  AND t.relname = 'products'
  AND c.conname = 'ck_products_stock_nonnegative';
~~~

**Note:** in PostgreSQL, adding **UNIQUE** and **PRIMARY KEY** does not have the same `NOT VALID` option as CHECK/FK. For large tables needing UNIQUE, another migration path is building a **unique index** in a controlled way and then attaching it as a constraint once satisfied; never apply `NOT VALID` blindly to every constraint type.

## 7. Adding UNIQUE and FOREIGN KEY via ALTER TABLE

### 7.1. Adding UNIQUE to a New Column

Suppose you need to store a partner-system customer code, though not every customer has one yet:

~~~sql
ALTER TABLE constraint_lab.customers
ADD COLUMN external_code TEXT;

UPDATE constraint_lab.customers
SET external_code = 'EXT-001'
WHERE customer_id = 1;

UPDATE constraint_lab.customers
SET external_code = 'EXT-002'
WHERE customer_id = 2;

ALTER TABLE constraint_lab.customers
ADD CONSTRAINT uq_customers_external_code UNIQUE (external_code);
~~~

Thereafter, two customers **cannot both have `external_code = 'EXT-001'`**. Customers without a code yet can leave it NULL. PostgreSQL's standard UNIQUE allows multiple NULLs; if business rules forbid multiple NULLs, use an appropriate rule such as **UNIQUE NULLS NOT DISTINCT** on PostgreSQL 15+ or combine with a mandatory constraint.

Before adding UNIQUE to a column that already contains data, check for duplicate values:

~~~sql
SELECT external_code, COUNT(*) AS occurrences
FROM constraint_lab.customers
WHERE external_code IS NOT NULL
GROUP BY external_code
HAVING COUNT(*) > 1;
~~~

If the query returns rows, investigate and resolve duplicates before adding UNIQUE.

### 7.2. Adding a FOREIGN KEY After the Table Already Exists

Create a customer notes table initially without a foreign key to demonstrate adding one later:

~~~sql
CREATE TABLE constraint_lab.customer_notes (
    note_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    note_text TEXT NOT NULL,
    CONSTRAINT pk_customer_notes PRIMARY KEY (note_id)
);

INSERT INTO constraint_lab.customer_notes
    (note_id, customer_id, note_text)
VALUES
    (1, 1, 'Priority customer'),
    (2, 999, 'Nonexistent customer ID');
~~~

Customer **999 does not exist**. Attempting to add a normal foreign key:

~~~sql
ALTER TABLE constraint_lab.customer_notes
ADD CONSTRAINT fk_customer_notes_customer
FOREIGN KEY (customer_id)
REFERENCES constraint_lab.customers (customer_id);
~~~

PostgreSQL rejects this because existing data contains a referential violation. You can locate orphaned rows:

~~~sql
SELECT n.note_id, n.customer_id
FROM constraint_lab.customer_notes AS n
LEFT JOIN constraint_lab.customers AS c
    ON c.customer_id = n.customer_id
WHERE c.customer_id IS NULL;
~~~

If using the two-phase strategy, add the foreign key as **NOT VALID** first:

~~~sql
ALTER TABLE constraint_lab.customer_notes
ADD CONSTRAINT fk_customer_notes_customer
FOREIGN KEY (customer_id)
REFERENCES constraint_lab.customers (customer_id)
NOT VALID;
~~~

Then fix the invalid sample note by reassigning it to a real customer ID (purely to simulate data cleanup):

~~~sql
UPDATE constraint_lab.customer_notes
SET customer_id = 3
WHERE note_id = 2;

ALTER TABLE constraint_lab.customer_notes
VALIDATE CONSTRAINT fk_customer_notes_customer;
~~~

This follows the exact same **add, clean legacy data, validate** principle as CHECK. Determine the right business relationship before assigning a real customer ID; never randomly assign a customer in production data.

### 7.3. Adding and Dropping NOT NULL

In PostgreSQL 15–17, NOT NULL is normally managed at the column-attribute level:

~~~sql
ALTER TABLE constraint_lab.customer_notes
ADD COLUMN note_category TEXT;

UPDATE constraint_lab.customer_notes
SET note_category = 'general'
WHERE note_category IS NULL;

ALTER TABLE constraint_lab.customer_notes
ALTER COLUMN note_category SET NOT NULL;
~~~

If any `note_category` remains NULL, `SET NOT NULL` fails. When business rules change and the column may omit values:

~~~sql
ALTER TABLE constraint_lab.customer_notes
ALTER COLUMN note_category DROP NOT NULL;
~~~

**`ALTER COLUMN ... DROP NOT NULL`** only removes the non-NULL requirement; it does not delete existing data and does not automatically remove any other CHECK constraints that might forbid NULL.

## 8. Renaming, Dropping, and Restoring Constraints

### 8.1. Renaming: RENAME CONSTRAINT

PostgreSQL supports renaming an existing constraint:

~~~sql
ALTER TABLE constraint_lab.products
RENAME CONSTRAINT ck_products_stock_nonnegative
TO ck_products_stock_min_zero;
~~~

Renaming **does not alter the check expression** `stock_quantity >= 0`. It renames the object so metadata and error messages match the new naming convention. If migrations, monitoring code, or documentation reference the old name, update those references too.

### 8.2. Dropping: DROP CONSTRAINT

~~~sql
ALTER TABLE constraint_lab.products
DROP CONSTRAINT ck_products_stock_min_zero;
~~~

After dropping, the DBMS **no longer checks this constraint** when new data is written. Other CHECKs, keys, and NOT NULL remain active. `DROP CONSTRAINT` does not delete data rows merely because they were once checked by that constraint.

To avoid an error if the constraint does not exist:

~~~sql
ALTER TABLE constraint_lab.products
DROP CONSTRAINT IF EXISTS ck_products_stock_min_zero;
~~~

In PostgreSQL, `DROP CONSTRAINT` defaults to **RESTRICT** behavior when dependent objects exist; using **CASCADE** may drop dependent objects as well. Never add `CASCADE` just to "make the command go through" without knowing what objects will be affected.

### 8.3. Restoring CHECK After the Drop Example

~~~sql
ALTER TABLE constraint_lab.products
ADD CONSTRAINT ck_products_stock_nonnegative
CHECK (stock_quantity >= 0);
~~~

This succeeds only if current stock quantities are non-negative. After restoring, the name returns to the original convention.

### 8.4. Dropping Primary Keys, Foreign Keys, or UNIQUE Requires Checking Dependencies

Do not drop **pk_customers** while orders still reference `customers.customer_id`: altering the parent key affects child foreign keys. Likewise, never drop **fk_orders_customer** in a live transactional system just to insert an order with no customer.

Example **for syntax illustration only**—do not execute on an active dataset without a migration plan:

~~~sql
-- Syntax illustration; may break integrity protection:
ALTER TABLE constraint_lab.orders
DROP CONSTRAINT fk_orders_customer;
~~~

If a constraint truly must be replaced, plan parent/child table changes, evaluate locking and execution time, and verify the new constraint is validated after data cleanup.

## 9. Identifying Violations Using PostgreSQL SQLSTATE Codes

PostgreSQL emits **5-character SQLSTATE error codes**. Integrity violations belong to **class 23** (*integrity constraint violation*).

| SQLSTATE | Common Name in PostgreSQL | Common Cause |
| --- | --- | --- |
| **23505** | unique_violation | Duplicate PRIMARY KEY or UNIQUE |
| **23503** | foreign_key_violation | FK points to a nonexistent parent row, or deleting/updating a referenced parent row |
| **23514** | check_violation | Data causes a CHECK predicate to evaluate to FALSE |
| **23502** | not_null_violation | Inserting or updating NULL into a NOT NULL column |
| **23P01** | exclusion_violation | Violating a PostgreSQL EXCLUDE constraint |

**23505** covers both PRIMARY KEY and UNIQUE violations. Hence the error code alone **is not enough to tell which constraint failed**; also inspect the **constraint name** and table/column details.

A PostgreSQL message for a duplicate email typically looks like:

~~~text
ERROR:  duplicate key value violates unique constraint "uq_customers_email"
DETAIL: Key (email)=(an@example.test) already exists.
SQLSTATE: 23505
~~~

Formatting varies by **psql**, pgAdmin, driver library, or server version. The key details to inspect are **SQLSTATE**, **constraint name**, **DETAIL**, and the offending values.

### 9.1. UNIQUE: Intentionally Inserting a Duplicate Email

~~~sql
-- Expect error 23505 on uq_customers_email.
INSERT INTO constraint_lab.customers
    (customer_id, full_name, email)
VALUES
    (99, 'Test customer', 'an@example.test');
~~~

`customer_id = 99` does not exist yet, so the error observed is **duplicate email**, not PRIMARY KEY. Customer 99 is not inserted.

### 9.2. PRIMARY KEY: Intentionally Inserting a Duplicate Order ID

~~~sql
-- Expect error 23505 on pk_orders.
INSERT INTO constraint_lab.orders
    (order_id, customer_id, status)
VALUES
    (1001, 1, 'paid');
~~~

ID **1001** already exists. Examples 9.1 and 9.2 both produce SQLSTATE 23505 yet report **different constraint names**, thanks to naming constraints upfront.

### 9.3. FOREIGN KEY: Nonexistent Customer ID

~~~sql
-- Expect error 23503 on fk_orders_customer.
INSERT INTO constraint_lab.orders
    (order_id, customer_id, status)
VALUES
    (1099, 999, 'pending');
~~~

Order 1099 references `customer_id = 999`, which does not exist in `customers`. This is a **referential relationship** error, not a data type error.

Another example in the same error class:

~~~sql
-- Expect error 23503: customer 1 is referenced by order 1001.
DELETE FROM constraint_lab.customers
WHERE customer_id = 1;
~~~

The **ON DELETE RESTRICT** rule prevents deleting a customer still referenced by orders. Deletion rules could be defined differently (CASCADE, SET NULL, NO ACTION...) depending on business needs; never assume every FK has identical delete behavior.

### 9.4. CHECK: Status Outside the Allowed List

~~~sql
-- Expect error 23514 on ck_orders_status.
INSERT INTO constraint_lab.orders
    (order_id, customer_id, status)
VALUES
    (1098, 1, 'returned');
~~~

Because CHECK allows only **pending, paid, completed, cancelled**, `'returned'` is rejected. If the business now supports a returned status, the long-term fix is **updating the status model and constraint** via a proper migration, rather than substituting a misleading string.

### 9.5. CHECK: Invalid Quantity

~~~sql
-- Expect error 23514 on ck_items_quantity_positive.
INSERT INTO constraint_lab.order_items
    (order_id, product_id, quantity, unit_price)
VALUES
    (1002, 102, 0, 250000);
~~~

The key pair **(1002, 102)** does not exist yet, so this example isolates **CHECK quantity > 0**. Using an existing key pair would trigger PRIMARY KEY first; keep **each test case violating one rule at a time** to observe causes clearly.

### 9.6. NOT NULL: Omitting Customer Name

~~~sql
-- Expect error 23502 on column full_name.
INSERT INTO constraint_lab.customers
    (customer_id, full_name, email)
VALUES
    (98, NULL, 'new@example.test');
~~~

In PostgreSQL 15–17, the error message names column **full_name** even though NOT NULL was not declared with a constraint name like CHECK. It is still an integrity constraint violation.

### 9.7. Using Transactions and SAVEPOINTs When Testing Errors

When a statement fails **inside `BEGIN ... COMMIT`** in PostgreSQL, the transaction enters an aborted state. Subsequent statements will not run normally until you issue **ROLLBACK** or an appropriate **ROLLBACK TO SAVEPOINT**.

To test an individual error and keep going in the same transaction, proceed step by step:

~~~sql
BEGIN;
SAVEPOINT before_test;

-- Run an intentionally failing INSERT from one of the examples above.
-- When it fails, execute the next statement to recover to the savepoint:
ROLLBACK TO SAVEPOINT before_test;

-- You can then create another savepoint and test another error.
ROLLBACK;
~~~

These lines show the **sequence of operations**, not a self-failing script: run the failing INSERT **between `SAVEPOINT` and `ROLLBACK TO SAVEPOINT`**, then continue intentionally. If your SQL client halts the entire batch on error (e.g., stop-on-error mode), run each statement separately. The final **ROLLBACK** discards the test transaction's changes.

Without an explicit transaction when the tool runs in **autocommit** mode, a failing INSERT normally aborts only that statement; subsequent statements can still run.

## 10. Checking Violating Rows Before Adding Constraints

In real migrations, turn the **planned constraint definition** into a **violation-detection query**, then resolve each group.

| Planned Constraint | Detection Query |
| --- | --- |
| stock_quantity >= 0 | WHERE stock_quantity < 0 |
| email NOT NULL | WHERE email IS NULL |
| UNIQUE(email) | GROUP BY email HAVING COUNT(*) > 1, handling NULL per UNIQUE rules |
| FK orders.customer_id → customers.customer_id | LEFT JOIN customers, filter rows with no matching customer |
| status IN (...) | WHERE status NOT IN (...) OR status IS NULL if NULL is also disallowed |

Example finding negative stock:

~~~sql
SELECT product_id, sku, stock_quantity
FROM constraint_lab.products
WHERE stock_quantity < 0;
~~~

Example finding duplicate emails before adding UNIQUE:

~~~sql
SELECT email, COUNT(*) AS duplicate_count
FROM constraint_lab.customers
WHERE email IS NOT NULL
GROUP BY email
HAVING COUNT(*) > 1;
~~~

Example finding orders referencing nonexistent customers:

~~~sql
SELECT o.order_id, o.customer_id
FROM constraint_lab.orders AS o
LEFT JOIN constraint_lab.customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
~~~

These detection queries do not replace constraints: they provide only a **point-in-time snapshot**. After checking, another transaction can still insert bad data before the protection is active. Plan the migration so data cannot drift unexpectedly between auditing and applying the constraint.

### NOT NULL and UNIQUE Must Match Exact NULL Semantics

A column with CHECK:

~~~sql
CHECK (discount_percent BETWEEN 0 AND 100)
~~~

can still accept NULL because the predicate yields UNKNOWN. If `discount_percent` is mandatory, add NOT NULL. On a nullable UNIQUE column, having multiple NULL rows can be **valid** under PostgreSQL defaults. Therefore, any "duplicate" check query must match the exact semantics of the constraint being added.

## 11. Updating Constraints When Business Rules Change

Suppose orders add a **returned** status. For an existing `IN`-list CHECK, PostgreSQL does not provide an in-place edit of the CHECK expression like editing text. A clean approach is **replacing the old constraint with the new one**:

~~~sql
BEGIN;

ALTER TABLE constraint_lab.orders
DROP CONSTRAINT ck_orders_status;

ALTER TABLE constraint_lab.orders
ADD CONSTRAINT ck_orders_status
CHECK (status IN (
    'pending',
    'paid',
    'completed',
    'cancelled',
    'returned'
));

COMMIT;
~~~

In PostgreSQL, schema changes like these participate in transactions. If adding the new CHECK fails and the transaction rolls back, dropping the old constraint in the same transaction also rolls back. Wrapping in a transaction prevents an unprotected gap while updating rules, yet **`ALTER TABLE` can acquire table locks** and impact concurrent traffic. Plan carefully for large tables.

If you only want to **rename** to align conventions, `RENAME CONSTRAINT` suffices; no need to DROP and re-ADD.

### Should You Temporarily Drop Constraints to Import Data?

In a test environment, dropping a constraint can help reproduce an invalid-data scenario. In production operations, removing safeguards just to "push an import through" risks creating orphaned rows, duplicate codes, or negative quantities. Better solutions are **fixing the source data, ingestion logic, or write order** so constraints continue protecting the database.

A planned exception is PostgreSQL's two-phase migration with **NOT VALID/VALIDATE**, which still enforces new changes while allowing controlled cleanup of legacy rows.

## 12. Understanding Foreign Key Behavior on Insert, Delete, or Update

With a foreign key:

~~~sql
CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES constraint_lab.customers(customer_id)
ON DELETE RESTRICT
~~~

distinguish at least two error directions:

1. **Inserting/updating child:** `order.customer_id` has no matching record in `customers`.
2. **Deleting/updating parent:** the customer is referenced by orders and the referential rule forbids the operation.

Common options for parent deletion actions:

| Rule | General Meaning |
| --- | --- |
| **RESTRICT** | Blocks deleting parent row while child rows reference it |
| **NO ACTION** | Rejects if violations remain at check time; can differ from RESTRICT when deferred |
| **CASCADE** | Deletes referencing child rows when parent is deleted |
| **SET NULL** | Sets child referencing column to NULL if column design allows it |
| **SET DEFAULT** | Sets child referencing column to its default value; that value must satisfy the FK |

**CASCADE** does not mean "safer"; it can delete vast amounts of related data. **SET NULL** is invalid if the child column is NOT NULL. Choose rules according to the application's data lifecycle.

### Immediate vs. Deferrable Constraints

In PostgreSQL, certain constraints (especially **FOREIGN KEY**, plus some forms of UNIQUE/PRIMARY KEY) can be declared **DEFERRABLE**. When in deferred mode, checking moves to the end of the transaction.

~~~sql
-- Illustrative syntax for a new FK:
CONSTRAINT fk_example_parent
FOREIGN KEY (parent_id)
REFERENCES parent_table(parent_id)
DEFERRABLE INITIALLY DEFERRED
~~~

**CHECK** and **NOT NULL** do not share the same deferral mechanism as FKs in PostgreSQL. Understand check timing to explain why an error fires immediately at INSERT versus only at COMMIT. In this lesson, FKs are created in the default **non-deferrable** mode.

## 13. SQL Dialect Limits and Differences

The primary examples above use PostgreSQL. Most concepts behind PRIMARY KEY, UNIQUE, FOREIGN KEY, and CHECK exist across RDBMSs, yet constraint management commands **are not identical**.

| DBMS | Notable Details for Adding / Dropping / Checking |
| --- | --- |
| **PostgreSQL 15+** | `ALTER TABLE ... ADD/DROP/RENAME CONSTRAINT`; CHECK/FK support `NOT VALID` and `VALIDATE CONSTRAINT`; errors use SQLSTATE class 23 |
| **MySQL 8.0** | `DROP FOREIGN KEY`, `DROP CHECK`, and index-backed UNIQUE syntax differ; CHECK enforcement changed historically, enforced starting in MySQL 8.0.16 |
| **SQL Server** | `ADD/DROP CONSTRAINT` via `ALTER TABLE`; has specific `ENABLE/DISABLE` and `CHECK/NOCHECK` states; distinguish *trusted* vs. untrusted constraints |
| **SQLite** | Direct `ALTER TABLE` support for adding/dropping constraints is limited; many changes require creating a new table, copying data, swapping tables, and recreating dependents |

For example, you **cannot treat** the PostgreSQL statement:

~~~sql
ALTER TABLE constraint_lab.products
DROP CONSTRAINT ck_products_stock_nonnegative;
~~~

as drop-in syntax for dropping a CHECK constraint on MySQL, SQLite, or SQL Server. Multi-engine migrations require dialect-specific branches, version checks, and matching transaction/locking handling.

### Naming Constraints Makes Cross-Engine Migrations Easier to Control

The **pk_**, **uq_**, **fk_**, **ck_** convention works conceptually across many engines. Still, **identifier length limits, name-uniqueness scopes, naming syntax, and backing index names** vary. Keep names short, meaningful, and explicitly defined in migration scripts instead of relying on auto-generated DBMS names.

## 14. Handling Constraint Errors in Applications

Constraints are the final line of defense in the database. Applications should still validate inputs early for clear feedback, yet application validation **cannot replace** UNIQUE/FK/CHECK/NOT NULL because multiple requests can arrive concurrently.

Consider two concurrent processes:

1. Process A checks that email **an@example.test** does not exist.
2. Process B also checks that the email does not exist.
3. Both attempt to INSERT.
4. Database **UNIQUE** allows only a valid final state; one request must be handled as a duplicate email.

This is why applications must never assume "since SELECT checked it, INSERT is guaranteed to succeed."

In PostgreSQL, when catching driver errors, prefer **SQLSTATE** and structured error metadata over matching raw message strings. For example, in Java/JDBC, **`SQLException.getSQLState()`** provides the SQLSTATE code. The constraint name can also be extracted via driver-specific APIs when supported.

| SQLSTATE | Business Response Direction |
| --- | --- |
| 23505 | A required-unique value already exists; identify the relevant field |
| 23503 | Invalid referenced key or record is still referenced elsewhere |
| 23514 | A check rule was violated; review allowed value domain |
| 23502 | Missing mandatory field |

Never return raw database messages to end users if they expose internal table names or sensitive data. Log technical details internally while showing friendly UI messages such as "Email is already in use" or "Product does not exist."

**Constraint names bridge technical errors to business rules.** For example, `23505` + **uq_customers_email** lets the application identify a duplicate email, whereas `23505` + **pk_orders** points to a completely different issue.

## 15. Safe Procedure for Changing Constraints on Populated Tables

A sound workflow typically follows:

1. **State the rule in plain language.** E.g., "Stock quantity must be non-negative."
2. **Choose the right constraint type.** CHECK for intra-row expressions, FK for relationships, UNIQUE for uniqueness, NOT NULL for mandatory fields.
3. **Pick a consistent name.** E.g., `ck_products_stock_nonnegative`.
4. **Audit legacy data.** Write a SELECT to find violating rows and decide business-valid remediation.
5. **Plan the migration and table locking.** In PostgreSQL, use `NOT VALID`/`VALIDATE` for CHECK/FK when appropriate.
6. **Add or update the constraint.** Verify dialect syntax and operation order.
7. **Re-read metadata.** Confirm name, definition, and validation status reflect the change.
8. **Monitor live write errors.** Use SQLSTATE and constraint names to classify and fix root causes.

A new constraint is only truly effective once **existing data is clean** and **new changes remain continuously enforced**.

## 16. Practice Exercises

The exercises below use the **constraint_lab** schema created in Section 4. For intentionally failing cases, run them in an isolated environment; use `SAVEPOINT` or reset sample data as needed.

1. Use `INFORMATION_SCHEMA` to list all constraints on **constraint_lab.orders**. Which names are PRIMARY KEY, FOREIGN KEY, and CHECK?
2. Query `pg_constraint` to view the definitions of **ck_orders_status** and **fk_orders_customer**.
3. Add CHECK **`stock_quantity >= 0`** to `products` named **ck_products_stock_nonnegative**.
4. Before adding the CHECK in Exercise 3, intentionally update product 102's `stock_quantity` to `-3`. Explain why a normal `ADD CONSTRAINT` fails. Then practice the **`NOT VALID` → fix data → `VALIDATE`** path.
5. Add column **`external_code`** to `customers`, assign two distinct codes, then create **uq_customers_external_code**. Predict what happens if a third customer receives an already-used code.
6. Create `customer_notes`, insert a note referencing `customer_id = 999`, and try adding the FK. Write a `LEFT JOIN` query to find the orphan row; fix the data and validate the constraint.
7. Rename the `stock_quantity` CHECK to **ck_products_stock_min_zero**, inspect metadata, then rename it back to the original name.
8. Drop the `stock_quantity` CHECK on the **practice table**, try updating a negative quantity, then clean the data and re-add the CHECK. Explain why dropping constraints on production tables requires careful planning.
9. Try inserting a customer with a **duplicate email**, an order with a **nonexistent `customer_id`**, and a line item with **`quantity = 0`**. Record the corresponding SQLSTATE and constraint name for each.
10. Try inserting a customer with **`full_name = NULL`**. Compare the error message with inserting a string of spaces.
11. Run a `DELETE` on a customer who has orders. Read the FK error message and explain the role of **ON DELETE RESTRICT**.
12. Update the status CHECK to add **`'returned'`** inside a transaction. Read metadata before and after the change.
13. Explain why **`CHECK (unit_price >= 0)`** does not necessarily exclude `NULL` and when `NOT NULL` must also be added.
14. Research another DBMS you use besides PostgreSQL: how do **DROP CHECK**, **DROP FOREIGN KEY**, and validating new constraints differ?

## 17. Self-Check Questions

**Question 1:** What happens if you create a UNIQUE constraint while existing data has two identical emails?

**Answer:** Creating UNIQUE normally fails because existing rows violate it. You must detect and resolve duplicates before adding the constraint.

**Question 2:** Does `CHECK (stock_quantity >= 0) NOT VALID` allow updating a row to `stock_quantity = -5`?

**Answer:** **No.** In PostgreSQL, `NOT VALID` skips scanning all existing data at creation time; new or updated rows must still satisfy the CHECK.

**Question 3:** Is SQLSTATE `23505` enough to conclude the error is a duplicate email?

**Answer:** **No.** That code also covers PRIMARY KEY and other UNIQUE violations. You also need the constraint name and table/column context.

**Question 4:** Does dropping a constraint automatically delete data currently in the table?

**Answer:** **No.** Dropping a constraint only removes that enforcement check (aside from schema-object dependencies if using `CASCADE`). Table data rows are not deleted simply because of `DROP CONSTRAINT`.

**Question 5:** Can you use PostgreSQL's `DROP CONSTRAINT` syntax to drop every type of constraint on SQLite?

**Answer:** **No.** SQLite has `ALTER TABLE` limitations; several changes require rebuilding the table.

**Question 6:** Why name constraints explicitly instead of letting the DBMS auto-generate names?

**Answer:** Stable, meaningful names make errors readable, migrations reliable, metadata easy to query, and rules sharing the same error code easy to tell apart.

## 18. Core Takeaways

**Constraints are the data-validity contract enforced at the database layer.** Naming them with **pk_/uq_/fk_/ck_** makes that contract readable and maintainable. **`CREATE TABLE`** defines constraints upfront; **`ALTER TABLE ADD/DROP/RENAME CONSTRAINT`** evolves schemas as requirements grow, while **`SET/DROP NOT NULL`** manages column mandatory presence in PostgreSQL 15–17.

When adding constraints to populated tables, always inspect **existing data**, especially for CHECK, FK, and UNIQUE. PostgreSQL supports **`NOT VALID` followed by `VALIDATE CONSTRAINT`** for staged rollouts on certain constraint types. When a write fails, inspect **SQLSTATE**, **constraint name**, and error details to fix the root cause—never drop a constraint merely to hide data problems.
