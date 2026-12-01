# Distinguishing Data Constraints from Supporting Indexes

In relational databases, **constraints** and **indexes** frequently appear side by side. When you create a `PRIMARY KEY` or `UNIQUE`, many DBMSs automatically create an index to enforce non-duplication. As a result, SQL newcomers easily conclude that "constraints and indexes are the same thing." In reality, they answer **two different questions**:

- **Constraint:** *What data is allowed to exist in the table?* It expresses an integrity rule and can reject an `INSERT`, `UPDATE`, or `DELETE` that would violate the rule.
- **Index:** *How can rows be searched, joined, filtered, or sorted more efficiently?* It is a data-access structure maintained by the DBMS as the table changes.

There is an **area of overlap**: a **unique index** is both an access structure and **prevents duplicate values along the index key**. A `PRIMARY KEY` or `UNIQUE` constraint in PostgreSQL is normally backed by a unique B-tree index. However, `CHECK` and `FOREIGN KEY` do not imply the presence of an index, and an index usually cannot replace those integrity rules.

This lesson belongs to the **Keys and Constraints** chapter of Database SQL, focusing on how to design, read, and verify this distinction. Hands-on examples use **PostgreSQL**; the final section highlights important differences in MySQL and SQLite.

## 1. Mental Model: Data Rules vs. Access Paths

Imagine a sales system with three tables:

```text
customers
  customer_id (PK)
  email (UNIQUE)
  full_name (NOT NULL)
       │
       │ 1 customer can have many orders
       ▼
orders
  order_id (PK)
  customer_id (FK → customers.customer_id)
  total_amount (CHECK >= 0)
  placed_at
       │
       │ 1 order can have many product lines
       ▼
order_items
  order_id (FK → orders.order_id)
  line_no
  quantity (CHECK > 0)
  (PK: order_id, line_no)
```

In this model:

- **`customers.customer_id` is the primary key:** cannot be empty, cannot duplicate; each customer has one identifier.
- **`customers.email` has a unique constraint:** no two customers may share the same email under the applicable comparison rules. `NULL` handling and case sensitivity must be considered separately.
- **`orders.customer_id` is a foreign key:** every customer ID on an order must point to an existing customer, per the declared constraint policy.
- **`orders.total_amount >= 0` is a validity condition:** negative amounts cannot be stored when the constraint enforces it.
- **An index on `orders(customer_id, placed_at)`** can speed up finding a customer's orders by date. By itself, a normal index **does not require the customer to exist** and **does not prevent negative amounts**.

One way to separate responsibilities:

```text
Business / integrity requirements
          │
          ▼
PRIMARY KEY • UNIQUE • FOREIGN KEY • CHECK • NOT NULL
          │
          │ checked by the DBMS when data changes
          ▼
Valid table states allowed to exist

Query / access-path requirements
          │
          ▼
CREATE INDEX • B-tree / other index structures
          │
          │ considered by the optimizer when running queries
          ▼
Reduces read, filter, join, or sort work when appropriate
```

Knowing which category a question belongs to prevents two mistakes: creating only indexes while forgetting data rules, or creating only constraints and assuming all related queries already have the indexes needed to run fast.

## 2. A Data Constraint Is a Contract on Table State

A **constraint** is declared in the schema and forms part of the rules governing data. Whenever a data-modifying operation would leave a constraint unsatisfied, the DBMS rejects the operation or transaction at the applicable check point.

| Constraint | What Must Hold? | Auto-Creates an Index in PostgreSQL? |
|---|---|---|
| `PRIMARY KEY` | A column set uniquely identifies each row; key columns cannot be `NULL` | **Yes**, backed by a unique B-tree index |
| `UNIQUE` | Key value tuples must not duplicate per `NULL`-handling rules | **Yes**, backed by a unique B-tree index |
| `FOREIGN KEY` | Referencing value must have a matching parent row or satisfy `NULL` rules | **Does not auto-create an index on child-side FK columns** |
| `CHECK` | Check expression must not evaluate to `FALSE` | **No** |
| `NOT NULL` | Column must hold a non-`NULL` value | **No** |

### 2.1. `PRIMARY KEY`: Row Identification

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

Here, each row must have a non-`NULL` `customer_id` that does not duplicate any other row. A table normally has at most **one `PRIMARY KEY` constraint**, though the primary key can span **multiple columns**.

In PostgreSQL, declaring a `PRIMARY KEY` causes the engine to create a **unique B-tree index** on the key columns unless a suitable backing index is supplied. That index enforces uniqueness and can also serve key-based lookups. That is why inspecting a table's indexes typically shows an index tied to the primary key.

### 2.2. `UNIQUE`: Uniqueness of a Business Value

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE
);
```

`UNIQUE(username)` states the rule: no two accounts may use the same username under the column's comparison semantics. PostgreSQL creates a unique index to back this constraint.

A table can declare multiple `UNIQUE` constraints, unlike `PRIMARY KEY` (only one). A table can use a technical key like `account_id` as its primary key while still protecting business keys like `username` or `(tenant_id, external_id)` with `UNIQUE`.

**Note on `NULL`:** in PostgreSQL, `UNIQUE` by default allows multiple rows with `NULL` in the unique key, because `NULL`s are treated as **distinct** for this constraint. To forbid empty values, add `NOT NULL`. Since PostgreSQL 15, `UNIQUE NULLS NOT DISTINCT (...)` is available to treat `NULL` values as equal when checking uniqueness. `NULL` behavior in unique constraints varies across DBMSs.

### 2.3. `FOREIGN KEY`: Enforcing Referential Relationships

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

An order can only reference a real customer in `customers`. Attempting to insert a nonexistent `customer_id` is rejected by the foreign key constraint.

**Merely creating an index on `orders.customer_id` does not provide referential integrity.** An index knows which values exist in `orders`, yet does not verify whether each value appears in `customers`. A foreign key requires an explicitly declared referential rule.

In PostgreSQL, the referenced columns in the parent table must have a primary key, an eligible non-deferrable unique constraint, or a qualifying non-partial unique index. However, **the child side does not get an automatic index solely from having a foreign key**. This is an important distinction when designing queries and parent delete/update operations.

### 2.4. `CHECK`: Blocking Values That Violate an Expression

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    price NUMERIC(12, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    CONSTRAINT ck_products_price_nonnegative CHECK (price >= 0),
    CONSTRAINT ck_products_stock_nonnegative CHECK (stock_quantity >= 0)
);
```

`CHECK` validates **data conditions**, not access paths. A B-tree index on `price` can help find products by price range, yet **it does not make negative prices invalid**. To forbid negative prices, you need `CHECK (price >= 0)`.

In PostgreSQL, `CHECK` passes if the expression evaluates to `TRUE` **or `UNKNOWN` from `NULL`**; only `FALSE` rejects the row. Therefore:

```sql
-- This CHECK alone is not enough to forbid NULL.
price NUMERIC(12, 2) CHECK (price >= 0)

-- To forbid both NULL and negative numbers:
price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
```

Normally `CHECK` should express conditions on the single row being written; do not try to use it for cross-table lookups instead of `FOREIGN KEY`, or for complex multi-row rules.

## 3. An Index Is an Access-Support Structure with Maintenance Cost

An index is like a book's index: instead of reading every page to find a topic, the system can follow an organized lookup structure.

Example:

```sql
CREATE INDEX idx_orders_customer_placed
    ON orders (customer_id, placed_at);
```

This multi-column B-tree index can support queries such as:

```sql
SELECT order_id, placed_at
FROM orders
WHERE customer_id = 42
ORDER BY placed_at DESC;
```

With a sufficiently large table and up-to-date statistics, the optimizer can use the index to narrow the rows read or assist ordering. However, **`CREATE INDEX` does not force PostgreSQL to use the index for every query**: if the table is small, most rows match the filter, or a full scan is cheaper, the DBMS may choose a `Seq Scan`.

Indexes carry costs:

- Require **storage space** and buffer-cache memory.
- Must be **updated when data changes**; adding too many indexes can slow down `INSERT`, `UPDATE`, and `DELETE`.
- Require maintenance and accurate statistics; no single set of indexes is optimal for every query.
- Multi-column indexes have **column order**; `ON orders(customer_id, placed_at)` is not identical to `ON orders(placed_at, customer_id)` in how it supports lookups.

A regular index by default **allows duplicate key values**. A `customer_id` column in `orders` must permit many orders for the same customer, so a child-side index supporting a foreign key is usually **not a unique index**.

## 4. The Overlap: `UNIQUE` Constraints vs. Unique Indexes

How can an index enforce uniqueness?

```sql
CREATE UNIQUE INDEX ux_accounts_username
    ON accounts (username);
```

Unlike a plain `CREATE INDEX`, `CREATE UNIQUE INDEX` in PostgreSQL rejects any insert or update that would produce **duplicate index keys** under the applicable comparison rules. This is an example of an index **enforcing integrity**.

However, distinguish the **mechanism** from **schema intent**:

```sql
-- Expresses a business rule in the table definition.
CREATE TABLE members (
    member_id BIGINT PRIMARY KEY,
    member_code TEXT NOT NULL,
    CONSTRAINT uq_members_member_code UNIQUE (member_code)
);

-- Query-serving index; adds no new uniqueness rule.
CREATE INDEX idx_members_member_code
    ON members (member_code);
```

In this example, `uq_members_member_code` already caused PostgreSQL to create a backing unique index. Creating an additional `idx_members_member_code` on the same column list, comparison rules, and scope is usually **redundant**; it does not make uniqueness "stronger," and only adds storage and write overhead.

**Practical differences between the two approaches:**

| Criterion | `UNIQUE` Constraint | `CREATE UNIQUE INDEX` |
|---|---|---|
| Primary intent | Declares a data rule in the table schema | Creates an index structure that enforces uniqueness |
| Does PostgreSQL create a backing index? | Yes | The command itself creates the index |
| Declared in `CREATE TABLE` / `ALTER TABLE ... ADD CONSTRAINT` | Yes | Usually a separate index statement |
| Partial filter condition (`WHERE`) | Not directly supported in standard `UNIQUE` constraint syntax | Can create a **partial unique index** |
| Key on an expression such as `lower(email)` | Standard constraint requires columns | Can create an **expression unique index** |
| Metadata in `pg_constraint` | Yes | A standalone unique index normally does not appear as a `UNIQUE` constraint |
| Usable as a `FOREIGN KEY` target | Yes, if meeting type/deferrability rules | In PostgreSQL, qualifying **non-partial** column unique indexes can be used; partial/expression indexes cannot replace standard referenced keys |

In PostgreSQL, an existing unique index can be promoted to back a `PRIMARY KEY`/`UNIQUE` constraint when meeting `ALTER TABLE ... ADD CONSTRAINT ... USING INDEX` rules. That does not mean every unique index is automatically recorded as a table constraint.

### 4.1. Partial Unique Index: Uniqueness Within a Subset

Business rule: **active accounts cannot share an email, while soft-deleted accounts may retain their old email**.

```sql
CREATE TABLE app_users (
    user_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL,
    deleted_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX ux_app_users_active_email
    ON app_users (lower(email))
    WHERE deleted_at IS NULL;
```

The index includes only rows with `deleted_at IS NULL` and uses `lower(email)` for case-insensitive duplicate checking per PostgreSQL's behavior. Thus `Alice@example.com` and `alice@example.com` cannot coexist among active rows under that expression. Soft-deleted rows are excluded from the index.

**Important distinction:** this is a **partial unique expression index**, not a standard `UNIQUE(email)` constraint. It is very useful for conditional uniqueness, yet you cannot simply call it "adding a `UNIQUE` constraint" and expect foreign-key referencing or `pg_constraint` metadata to behave identically.

Real-world email handling requires specifying normalization, collation, and case-sensitivity policies; `lower(...)` merely illustrates how an index applies an expression.

### 4.2. `UNIQUE NULLS NOT DISTINCT`: When `NULL`s Must Also Conflict

PostgreSQL 15+ allows:

```sql
CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    booking_code TEXT,
    CONSTRAINT uq_reservations_code UNIQUE NULLS NOT DISTINCT (booking_code)
);
```

Under this constraint, there cannot be **two rows both with `booking_code = NULL`**. With PostgreSQL's standard `UNIQUE (booking_code)`, multiple `NULL`s are permitted. If `NULL` is not needed at all on the code column, a more direct and readable requirement is `booking_code TEXT NOT NULL UNIQUE`.

## 5. Primary Keys and Their Supporting Indexes

Consider two declarations:

```sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    category_name TEXT NOT NULL
);

CREATE TABLE category_labels (
    category_id BIGINT NOT NULL,
    language_code CHAR(2) NOT NULL,
    label_text TEXT NOT NULL,
    CONSTRAINT pk_category_labels PRIMARY KEY (category_id, language_code)
);
```

`categories` uses a **single-column** primary key. `category_labels` uses a **two-column composite** primary key, because each category can have multiple translations, yet the same category and language code must not appear twice.

PostgreSQL creates a unique index for both keys. With the composite key `(category_id, language_code)`, column order affects how useful the index is for queries:

```sql
-- Matches the leading column of the composite key index, usually favorable:
SELECT *
FROM category_labels
WHERE category_id = 10;

-- Filtering only on the second column may need a separate index depending on data/queries:
SELECT *
FROM category_labels
WHERE language_code = 'vi';
```

Never create another index identical to the primary key just because you query frequently by primary key: **the primary key's backing index already exists**. At the same time, having a composite primary key index **does not guarantee every single-column filter query is already optimized**.

## 6. Foreign Keys Do Not Auto-Create Child-Side Indexes in PostgreSQL

This is one of the easiest points to misunderstand when reading relational schemas.

Suppose `customers` is the parent table and `orders` is the child table:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    placed_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0)
);
```

After running `CREATE TABLE` above, PostgreSQL already has indexes backing `customers.customer_id` and `orders.order_id` because they are primary keys. However, **there is no automatic index on `orders.customer_id`** from the `REFERENCES` declaration.

If the application frequently lists a customer's orders or deletes/updates customers, consider:

```sql
CREATE INDEX idx_orders_customer_id
    ON orders (customer_id);
```

**Why is a child-table index useful when deleting a parent row?** When a customer is deleted or has its referenced key modified, the database must locate orders pointing to that customer to verify `FOREIGN KEY` rules or perform referential actions. If `orders` is large and lacks an access path on `customer_id`, locating related rows can be expensive.

In PostgreSQL, a child-side index is an **optimization decision**, not a prerequisite for the foreign key to function. The foreign key enforces references even without this index. Other DBMSs may auto-create or require one; the final section covers those differences.

### 6.1. FK Declaration Order Does Not Dictate How Data Is Deleted

A foreign key can specify referential actions:

```sql
CREATE TABLE order_notes (
    note_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    content TEXT NOT NULL,
    CONSTRAINT fk_order_notes_order
        FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
        ON DELETE CASCADE
);
```

`ON DELETE CASCADE` means deleting an `orders` row also deletes `order_notes` rows referencing that order. This rule belongs to the **foreign key**, not to an index on `order_notes.order_id`.

If `ON DELETE ...` is omitted, PostgreSQL defaults to `NO ACTION`. Deleting a parent row while child rows still reference it violates the constraint at check time. `CASCADE` deletes data, so choose it only when business rules call for it—not as a query speedup trick.

### 6.2. Indexes Do Not Replace Referential Actions

| Goal | Database Mechanism | Related Index |
|---|---|---|
| No order points to a nonexistent customer | `FOREIGN KEY` | Parent key index supports lookup; child index optional per workload |
| Block customer deletion while orders exist | FK with appropriate delete action | Child index can speed up finding referencing rows |
| Delete order notes when order is deleted | `ON DELETE CASCADE` | Child index can improve efficiency |
| List a customer's orders chronologically | Query with `WHERE`/`ORDER BY` | Composite index `(customer_id, placed_at)` may fit |

Common principle: **correctness rules belong to constraints; access paths belong to indexes**. They complement each other rather than duplicating each other.

## 7. `CHECK`, `NOT NULL`, and Filtered Indexes Are Three Different Things

A rule "active products must have a positive price" can be written as:

```sql
CREATE TABLE catalog_items (
    item_id BIGINT PRIMARY KEY,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT ck_catalog_items_active_price
        CHECK (NOT is_active OR price > 0)
);
```

The `CHECK` constraint requires: if `is_active = TRUE`, `price` must be greater than 0; if inactive, positive price is not required. Because both `is_active` and `price` are `NOT NULL`, there is no `UNKNOWN` case from these two columns.

To speed up querying "active items by price," you can add a partial index:

```sql
CREATE INDEX idx_catalog_items_active_price
    ON catalog_items (price)
    WHERE is_active = TRUE;
```

This index stores only active rows, optimizing queries filtering on that exact predicate:

```sql
SELECT item_id, price
FROM catalog_items
WHERE is_active = TRUE
  AND price BETWEEN 100000 AND 500000;
```

**Never assume a partial index with `WHERE is_active = TRUE` automatically blocks zero or negative prices.** Without `CHECK`, an active item with a negative price would simply be indexed normally. Conversely, having `CHECK` without the index still protects data integrity, only potentially running large filtered queries more slowly.

## 8. Complete Hands-On Walkthrough in PostgreSQL

This example uses **temporary tables** to avoid altering existing business tables. Open a fresh practice SQL session, ensure you have temporary table privileges, and connect to PostgreSQL. `CREATE TEMP TABLE` and system catalogs `pg_constraint`/`pg_indexes` here are PostgreSQL-specific.

### 8.1. Creating Tables with Named Constraints

```sql
CREATE TEMP TABLE lab_customers (
    customer_id INTEGER,
    email TEXT NOT NULL,
    full_name TEXT NOT NULL,
    CONSTRAINT pk_lab_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_lab_customers_email UNIQUE (email)
);

CREATE TEMP TABLE lab_orders (
    order_id INTEGER,
    customer_id INTEGER NOT NULL,
    placed_at DATE NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    CONSTRAINT pk_lab_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_lab_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES lab_customers(customer_id),
    CONSTRAINT ck_lab_orders_amount CHECK (total_amount >= 0)
);
```

After creation succeeds, you have:

- `pk_lab_customers`, `pk_lab_orders`: protect primary keys and are backed by unique indexes.
- `uq_lab_customers_email`: protects email uniqueness and is backed by a unique index.
- `fk_lab_orders_customer`: requires each order's customer ID to reference the parent table.
- `ck_lab_orders_amount`: disallows negative totals.
- `NOT NULL` declarations: forbid empty values in the specified columns.

### 8.2. Inserting Valid Data

```sql
INSERT INTO lab_customers (customer_id, email, full_name)
VALUES
    (1, 'an@example.test', 'An'),
    (2, 'binh@example.test', 'Bình'),
    (3, 'chi@example.test', 'Chi');

INSERT INTO lab_orders (order_id, customer_id, placed_at, total_amount)
VALUES
    (101, 1, DATE '2026-11-01', 150000),
    (102, 1, DATE '2026-11-04', 250000),
    (103, 2, DATE '2026-11-03', 100000);

SELECT o.order_id, c.full_name, o.total_amount
FROM lab_orders AS o
JOIN lab_customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

The result has three valid orders: orders 101 and 102 for An; order 103 for Bình. Chi has no orders yet. The child table successfully referenced existing keys in the parent table.

### 8.3. Observing Indexes Auto-Created by Constraints

PostgreSQL provides the `pg_indexes` view. Because our practice tables are temporary, fetch the current temp schema name with `pg_my_temp_schema()`:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = (
    SELECT nspname
    FROM pg_namespace
    WHERE oid = pg_my_temp_schema()
)
AND tablename IN ('lab_customers', 'lab_orders')
ORDER BY tablename, indexname;
```

At this point, the typical indexes correspond to `pk_lab_customers`, `uq_lab_customers_email`, and `pk_lab_orders`. **No separate index was auto-created on `lab_orders(customer_id)` just because of the foreign key.** Displayed index names match the constraint names in the schema.

To inspect **constraints in metadata**:

```sql
SELECT
    conrelid::regclass AS table_name,
    conname,
    contype,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid IN (
    'lab_customers'::regclass,
    'lab_orders'::regclass
)
ORDER BY conrelid::regclass::text, conname;
```

`contype` in PostgreSQL uses codes such as `p` (primary key), `u` (unique), `f` (foreign key), and `c` (check). `NOT NULL` in common PostgreSQL versions is represented in column metadata rather than a `pg_constraint` row like `CHECK`. Therefore, **never conclude a column lacks `NOT NULL` just because no matching `contype` row appears here**. To inspect column nullability, query `information_schema.columns` or use `psql`'s `\d` meta-command.

### 8.4. Adding an Index to Support Queries by Customer

```sql
CREATE INDEX idx_lab_orders_customer_date
    ON lab_orders (customer_id, placed_at);

SELECT order_id, customer_id, placed_at
FROM lab_orders
WHERE customer_id = 1
ORDER BY placed_at DESC;
```

Customer 1's query returns order 102 (Nov 4) then order 101 (Nov 1). The new index can support this query pattern; it adds no new restriction on `customer_id` values.

To observe the optimizer's chosen plan:

```sql
EXPLAIN
SELECT order_id, customer_id, placed_at
FROM lab_orders
WHERE customer_id = 1
ORDER BY placed_at DESC;
```

Because the table has only three rows, PostgreSQL **may still choose a sequential scan**. That is not evidence that the index is wrong or broken; the optimizer simply estimates a full scan is cheaper on tiny tables. Never force query plans just to demonstrate that an index "must be used."

### 8.5. Operations Rejected by Constraints

Try **each statement individually** in your practice session to observe the error messages. The statements are commented out below to avoid aborting an entire script:

```sql
-- Duplicate primary key:
-- INSERT INTO lab_customers (customer_id, email, full_name)
-- VALUES (1, 'another@example.test', 'Another person');

-- Duplicate UNIQUE(email):
-- INSERT INTO lab_customers (customer_id, email, full_name)
-- VALUES (4, 'an@example.test', 'Second An');

-- NOT NULL violation:
-- INSERT INTO lab_customers (customer_id, email, full_name)
-- VALUES (4, NULL, 'Customer without email');

-- FOREIGN KEY violation: customer 999 does not exist:
-- INSERT INTO lab_orders (order_id, customer_id, placed_at, total_amount)
-- VALUES (104, 999, DATE '2026-11-05', 50000);

-- CHECK violation: negative amount:
-- INSERT INTO lab_orders (order_id, customer_id, placed_at, total_amount)
-- VALUES (105, 1, DATE '2026-11-05', -10000);
```

These operations are rejected by **constraints**, not because the query planner lacked an index. A failing `INSERT` in PostgreSQL puts an explicit transaction into an error state until `ROLLBACK` or rolling back to a `SAVEPOINT`; in a test session with autocommit enabled, running one statement at a time is easier to observe.

### 8.6. Proving a Regular Index Does Not Enforce Uniqueness

Create a temp table without `UNIQUE` on `label`, then add a **regular index**:

```sql
CREATE TEMP TABLE lab_tags (
    tag_id INTEGER PRIMARY KEY,
    label TEXT NOT NULL
);

CREATE INDEX idx_lab_tags_label
    ON lab_tags (label);

INSERT INTO lab_tags (tag_id, label)
VALUES (1, 'SQL'), (2, 'SQL');

SELECT tag_id, label
FROM lab_tags
ORDER BY tag_id;
```

Both rows have `label = 'SQL'` and both are accepted. The index speeds up searching by `label`, yet does not forbid duplicates. To forbid duplicate labels, you need a uniqueness rule:

```sql
-- The following command will fail because the table already has two duplicate 'SQL' values.
-- ALTER TABLE lab_tags
-- ADD CONSTRAINT uq_lab_tags_label UNIQUE (label);
```

To apply the constraint, you must first **clean up duplicate data per business rules**; adding a `UNIQUE` constraint does not "auto-fix" existing duplicates. This is an important distinction when retrofitting constraints onto populated tables.

### 8.7. Wrapping Up the Lab

PostgreSQL `TEMP` tables belong to the current session and are dropped when the session ends. To drop them immediately inside the session:

```sql
DROP TABLE IF EXISTS lab_tags;
DROP TABLE IF EXISTS lab_orders;
DROP TABLE IF EXISTS lab_customers;
```

Dropping child tables before parent tables avoids referential dependency conflicts. Practicing in a dedicated database also keeps temporary-table experiments distinct from long-lived application schema changes.

## 9. Constraint Check Timing and Transactions

Constraints define data rules, while **when** the DBMS checks them affects how transactions execute.

Normally, constraints are checked when statements execute. PostgreSQL allows **certain** `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and `EXCLUDE` constraints to be declared `DEFERRABLE` so checking can be postponed until transaction commit; `NOT NULL` and `CHECK` cannot be deferred under this mechanism.

Structure example:

```sql
CREATE TEMP TABLE lab_departments (
    department_id INTEGER PRIMARY KEY
);

CREATE TEMP TABLE lab_employees (
    employee_id INTEGER PRIMARY KEY,
    department_id INTEGER,
    CONSTRAINT fk_lab_employees_department
        FOREIGN KEY (department_id)
        REFERENCES lab_departments(department_id)
        DEFERRABLE INITIALLY DEFERRED
);

BEGIN;

INSERT INTO lab_employees (employee_id, department_id)
VALUES (1, 20);

INSERT INTO lab_departments (department_id)
VALUES (20);

COMMIT;
```

By `COMMIT`, `department_id = 20` exists in the parent table, so the transaction commits. If the parent row were not added, the foreign key check at commit time would fail. Declaring `DEFERRABLE` is a **constraint check-timing choice**, not an index optimization; suitable indexes remain an independent concern.

Never assume a standalone `UNIQUE INDEX` has the full deferrability behavior of a `DEFERRABLE` `UNIQUE` constraint in PostgreSQL.

## 10. When Should You Add Indexes to Columns That Already Have Constraints?

Some practical decisions:

| Column or Relationship | What Already Exists from the Constraint? | Should You Add an Index? |
|---|---|---|
| `customers.customer_id PRIMARY KEY` | Unique B-tree index on the primary key | **Usually no** need to add an identical index |
| `customers.email UNIQUE` | Unique B-tree index on email | **Usually no** need to add an identical index |
| `orders.order_id PRIMARY KEY` | Unique B-tree index on order ID | **Usually no** need to add an identical index |
| `orders.customer_id FOREIGN KEY` | Referential rule, **no auto-created child index in PostgreSQL** | **Consider adding** if frequently joined, filtered by customer, or parent rows are deleted/updated |
| `orders.total_amount CHECK >= 0` | Data validity condition, no index | Add only if queries need filtering/sorting by amount, not to enforce `CHECK` |
| `orders(placed_at)` | Not necessarily constrained | Add if frequently querying date ranges and benefit justifies cost |
| `order_items(order_id, line_no) PRIMARY KEY` | Composite key index in this column order | Often suffices for `order_id` lookups; evaluate separate needs for filtering on `line_no` alone |

Some design principles:

1. **Declare constraints from business rules**, even when tables are small and optimization is not yet needed. If a rule must always hold, enforce it where the data lives.
2. **Inspect existing indexes** before adding new ones. Primary and unique constraints already create backing indexes, so avoid duplicating the exact same key.
3. **Design indexes around real query patterns**: `WHERE` predicates, `JOIN`s, `ORDER BY`, selectivity, and column order.
4. **Account for write overhead**: every additional index adds maintenance cost when table rows change.
5. **Use `EXPLAIN` and representative data** when tuning, rather than guessing from index names or testing on tables with a handful of rows.
6. **Separate physical structures from logical rules**: indexes can be rebuilt, renamed, or swapped; business invariants must be expressed clearly with constraints or appropriate integrity mechanisms.

## 11. Common Design Mistakes

### Mistake 1: "An index exists, so data cannot duplicate"

```sql
CREATE INDEX idx_accounts_username ON accounts(username);
```

This statement **does not** prevent duplicate usernames. Use `UNIQUE(username)` or an appropriate unique index to enforce uniqueness.

### Mistake 2: "A foreign key exists, so lookups by parent ID will be fast"

```sql
FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
```

In PostgreSQL, this does not automatically create an index on `orders.customer_id`. Queries filtering on that column may need an explicit index depending on data volume and query frequency.

### Mistake 3: "`CHECK(price >= 0)` blocks `NULL`"

`CHECK` evaluates to `UNKNOWN` on `NULL`, which PostgreSQL allows. If unknown prices are forbidden, use `NOT NULL` **and** `CHECK(price >= 0)`.

### Mistake 4: "Adding an index on every column is always better"

Indexes can speed up reads yet increase storage and write overhead; actual benefit depends on queries. Choose indexes based on real workloads rather than a "one index per column" rule.

### Mistake 5: "A partial unique index can replace a primary key"

```sql
CREATE UNIQUE INDEX ux_active_users_email
    ON app_users(lower(email))
    WHERE deleted_at IS NULL;
```

Only active rows are checked for expression uniqueness; this is not a unique identifier for **every row** in the table. If you need a primary key or a target for foreign keys, declare an explicit identifier design.

### Mistake 6: "Both tables share the same ID data type, so the relationship is guaranteed"

Having both `orders.customer_id` and `customers.customer_id` as `BIGINT` does not stop nonexistent IDs from being inserted. **Type compatibility** does not replace `FOREIGN KEY`.

### Mistake 7: "A unique constraint always forbids two `NULL`s"

In default PostgreSQL, multiple `NULL`s can appear in a `UNIQUE` column; add `NOT NULL` if values are mandatory, or use `NULLS NOT DISTINCT` when `NULL`s should collide (PostgreSQL 15+).

### Mistake 8: "Creating `UNIQUE` on a table with duplicates will automatically merge them"

The DBMS rejects adding the constraint if existing data violates it; you must decide how to remove, merge, or fix duplicate rows according to business rules beforehand.

## 12. Differences to Note Across PostgreSQL, MySQL, and SQLite

SQL shares many core principles, yet automatic index creation, `NULL` handling, and foreign key enforcement differ across engines:

| Topic | PostgreSQL | MySQL (InnoDB) | SQLite |
|---|---|---|---|
| `PRIMARY KEY` / `UNIQUE` | Creates a backing unique index | Uses indexes to enforce uniqueness; details depend on storage engine | Uses internal indexes for uniqueness; `INTEGER PRIMARY KEY` has special rowid behavior on standard rowid tables |
| Index on **child-side** FK columns | **Not auto-created** when declaring an FK | InnoDB requires a suitable index; may auto-create one if missing | **Not auto-created**; usually evaluate explicitly |
| Foreign key enforcement | Enforced per constraint | InnoDB enforces FKs when supported | Must ensure `PRAGMA foreign_keys = ON` per connection if not enabled by default |
| `CHECK` | Enforced; `UNKNOWN`/`NULL` does not violate CHECK | Modern MySQL versions enforce CHECK; older versions differed | Enforced depending on version and settings |
| Unique with `NULL` | Multiple `NULL`s by default; PostgreSQL 15+ supports `NULLS NOT DISTINCT` | Multiple `NULL` values are usually allowed in unique indexes | Usually allows multiple `NULL`s |
| Partial / expression unique indexes | Supports both partial and expression indexes | Capabilities and syntax vary by version; not identical to PostgreSQL | Supports partial/expression indexes in corresponding versions |

### 12.1. MySQL InnoDB: Do Not Mechanically Assume FKs Have No Index

In InnoDB, a foreign key requires a supporting index on the child table; if no suitable index exists yet, InnoDB may create one automatically. This **differs from PostgreSQL**. When transferring knowledge from one engine to another, inspect existing indexes rather than assuming another engine's rule applies.

Some MySQL DDL statements perform an implicit commit; when adding or dropping constraints or indexes on real data, never assume `ROLLBACK` undoes every schema change.

### 12.2. SQLite: Declaring an FK Is Not Enough If Enforcement Is Off

SQLite configures `PRAGMA foreign_keys` **per connection**. When using SQLite in an application or learning environment, check:

```sql
PRAGMA foreign_keys;
PRAGMA foreign_keys = ON;
PRAGMA foreign_keys;
```

Changing this setting must happen outside an open transaction to take effect as intended. Child-side indexes on referencing keys remain an important performance decision.

### 12.3. Do Not Force One `UNIQUE NULL` Rule Across Every Engine

Handling of one or multiple `NULL`s in a unique constraint varies across DBMSs. In PostgreSQL, default `UNIQUE` allows multiple `NULL`s; if a column must have a value, state `NOT NULL` directly. Before migrating schemas between databases, test the target engine's behavior with `NULL`s, composite keys, and conditional unique indexes.

## 13. Self-Practice Exercises

To make each answer clear, separate **the data rule to enforce** from **the queries that must run fast**.

### Exercise 1 — Classifying Responsibilities

Determine whether to declare a **constraint**, an **index**, or **both**:

1. Every product must have a unique `sku`.
2. Order lists must filter quickly by `customer_id` and sort by `placed_at`.
3. Every order line has `quantity > 0`.
4. Every `order_items.order_id` must reference an existing order.
5. Product lists priced between 100,000–500,000 must respond quickly on a very large table.

### Exercise 2 — Predicting Created Indexes

In PostgreSQL, create tables:

```sql
CREATE TABLE departments (
    department_id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE
);

CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    department_id INTEGER NOT NULL
        REFERENCES departments(department_id)
);
```

Which indexes typically already exist? Is any index on `employees.department_id` created **just because** of the foreign key?

### Exercise 3 — Conditions with `NULL`

With column `score INTEGER CHECK (score >= 0)`, will `NULL` be rejected in PostgreSQL? Write the column declaration if it should accept only non-negative integers and **must have a value**.

### Exercise 4 — Composite Keys and Queries

Table `order_items` has `PRIMARY KEY(order_id, line_no)`. Write a query to retrieve all line items of one order sorted by `line_no`. How can the primary key's backing index help? If you need to find all rows with `line_no = 1` across **all orders**, is that composite index necessarily sufficient?

### Exercise 5 — An Index Does Not Mean `UNIQUE`

Consider:

```sql
CREATE TABLE labels (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL
);
CREATE INDEX idx_labels_label ON labels(label);
```

Can two rows with different `id`s and the same `label` be inserted? How must the schema change to prevent duplicates?

### Exercise 6 — Customers and Orders

Table `orders` has `FOREIGN KEY(customer_id) REFERENCES customers(customer_id)` and is commonly queried by customer and order date. Propose a suitable index, explain whether that index can replace the FK, and explain why adding indexes can make `INSERT`/`UPDATE` more expensive.

<details>
<summary>Solution Hints</summary>

**Exercise 1:** (1) `UNIQUE` plus `NOT NULL` if SKU is mandatory; PostgreSQL auto-creates a backing unique index. (2) Index `(customer_id, placed_at)` matching the query pattern. (3) `CHECK (quantity > 0)` combined with `NOT NULL` if quantity is mandatory. (4) `FOREIGN KEY`; adding a child-side index is a separate optimization choice. (5) Consider an index on `price` based on query patterns and data distribution; a constraint is only needed for a validity rule like `CHECK(price >= 0)`.

**Exercise 2:** Unique indexes normally exist backing `departments.department_id`, `departments.code`, and `employees.employee_id`. PostgreSQL does not auto-create an index on `employees.department_id` solely because of `REFERENCES`.

**Exercise 3:** `NULL` does not violate `CHECK` in PostgreSQL because the expression evaluates to `UNKNOWN`. Correct declaration:

```sql
score INTEGER NOT NULL CHECK (score >= 0)
```

**Exercise 4:**

```sql
SELECT order_id, line_no, quantity
FROM order_items
WHERE order_id = 123
ORDER BY line_no;
```

The primary key index `(order_id, line_no)` can help because the predicate filters on the leading column. If querying only `line_no = 1` across the entire table, effectiveness depends on structure and data; a separate index on `line_no` may be needed.

**Exercise 5:** Two rows with the same `label` can still be inserted because a regular index does not forbid duplicates. Add `UNIQUE(label)` or an appropriate unique index after resolving any existing duplicates.

**Exercise 6:**

```sql
CREATE INDEX idx_orders_customer_placed
ON orders(customer_id, placed_at);
```

This index speeds up lookups by customer and timestamp, yet does not verify that the parent row exists. `FOREIGN KEY` is still required for integrity; every table modification must also maintain the index, adding write overhead.

</details>

## 14. Concluding Principles for Schema Design

When defining a table, perform two independent design passes:

1. **Data integrity pass:** identify the primary key, unique business keys, mandatory columns, referential relationships, and validity conditions. Use `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `FOREIGN KEY`, and `CHECK` accurately for data rules; never treat a regular index as proof of data validity.
2. **Access-path pass:** review which queries need support, which indexes already exist from primary/unique keys, whether child-side foreign keys need dedicated indexes, and what column order fits best. Add indexes only when read benefits outweigh write and storage costs.

**Constraints protect correctness; indexes support access.** Some indexes—especially unique indexes—also enforce non-duplication and serve as backing structures for constraints. Understanding this intersection keeps SQL schemas valid, avoids redundant indexes, and pinpoints where performance optimization truly belongs.
