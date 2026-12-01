# PRIMARY KEY, NOT NULL, and CHECK in Transaction Design

A transaction can be written correctly in terms of read and write ordering and still produce invalid data if the application does not enforce business rules where the data is stored. For example, two requests creating a customer with the same code, an update making inventory quantity negative, or a row containing a time interval whose end precedes its start.

`PRIMARY KEY`, `NOT NULL`, and `CHECK` are fundamental constraints for having the database enforce these rules. They play distinct roles: a primary key uniquely identifies a row, `NOT NULL` requires a value to be present, and `CHECK` verifies that an expression on the written row satisfies a condition. When placed appropriately, constraints protect data from every write path and work in concert with the DBMS's transaction mechanism.

This lesson explains how to choose among the three constraint types, how they operate when multiple transactions run concurrently, the limitations of `CHECK`, and how to combine constraints with atomic updates.

## 1. Where Do Constraints Protect Data?

An application often validates data before sending SQL statements. For example, a form may require that a customer code does not exist yet, quantity is greater than 0, and end date is after start date. These checks give users early feedback, but they are insufficient to guarantee correctness when multiple applications or transactions write concurrently.

Consider an account creation workflow:

```sql
-- T1
SELECT customer_id
FROM customer
WHERE email = 'mai@example.com';
-- No row

-- T2 runs concurrently and also finds no row
SELECT customer_id
FROM customer
WHERE email = 'mai@example.com';

-- Both applications conclude the email is available
INSERT INTO customer(email) VALUES ('mai@example.com');
```

Both checks can return empty results because neither transaction sees the other's uncommitted changes. Relying only on `SELECT` before `INSERT` allows both to attempt creating duplicate data.

Constraints live in the schema so the database validates at the point of write. Consequently, rules still apply whether data arrives from a web application, batch job, manual SQL statement, or another service. The application should still validate early to return clear messages, but constraints serve as the final barrier where the data resides.

## 2. PRIMARY KEY: Uniquely Identifying a Row

`PRIMARY KEY` identifies a row within a table. Primary key values must be unique and cannot be `NULL`. A table has only one primary key constraint, though that key may consist of one column or multiple columns.

Single-column primary key example:

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    email       VARCHAR(320) NOT NULL,
    full_name   VARCHAR(200) NOT NULL
);
```

Here `customer_id` identifies each customer. The database rejects inserting two rows with the same `customer_id`, even when two INSERT statements come from concurrent transactions.

### Composite Primary Keys

When a row is uniquely meaningful only within a group, multiple columns can form the primary key:

```sql
CREATE TABLE course_enrollment (
    course_id  BIGINT NOT NULL,
    student_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (course_id, student_id)
);
```

The composite primary key ensures a student has only one enrollment row per course. Two rows can share `course_id` or share `student_id`, but the pair of values must differ.

### How Does PRIMARY KEY Differ from UNIQUE?

`PRIMARY KEY` and `UNIQUE` both protect uniqueness, but their design roles differ:

| Characteristic | PRIMARY KEY | UNIQUE |
| --- | --- | --- |
| Number of constraints per table | One | Can be multiple |
| Duplicate values | Disallowed | Disallowed per constraint rules |
| NULL | Disallowed | NULL handling varies across DBMSs and index types |
| Common role | Primary row identity | Protecting additional business keys |

For example, `customer_id` can be the primary key while `email` has a unique constraint. If email is a business identifier that must be unique, declare the constraint rather than checking only in the application layer:

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    email       VARCHAR(320) NOT NULL UNIQUE,
    full_name   VARCHAR(200) NOT NULL
);
```

`UNIQUE` behavior when multiple `NULL` values exist differs across DBMSs. If business rules require every row to have an email and emails not to repeat, combine `NOT NULL` with `UNIQUE` to express the full rule.

### Choosing a Natural Key vs. Surrogate Key

A natural key uses data with business meaning, such as a country code or organization-assigned product code. A surrogate key is a value generated primarily for identification, such as an auto-incrementing integer or UUID.

A good primary key should be stable, independent of attributes that change frequently, and convenient for other tables to reference. Emails often change and are therefore usually better suited as a unique key than a primary key. You can use `customer_id` as the primary key and protect `email` with a unique constraint.

Do not casually change a primary key after referenced data exists. If a primary key changes, foreign keys and integrated systems may also have to be updated. A stable identifier makes transactions and inter-table relationships easier to manage.

## 3. NOT NULL: Required Presence of a Value

`NOT NULL` requires a column to have a value in every row. It fits data whose absence makes the row meaningless or prevents business rules from being evaluated.

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity   INTEGER NOT NULL,
    version    BIGINT NOT NULL DEFAULT 0
);
```

In this example, every inventory row must have a product ID, quantity, and version. `DEFAULT 0` supplies a value when an INSERT omits the `version` column; `NOT NULL` ensures the resulting value can never be NULL.

### NULL Is Not the Same as 0 or an Empty String

`NULL` represents an unknown, unprovided, or inapplicable value depending on context. It differs from:

- `0`: a known numeric value.
- `''`: an empty string.
- `FALSE`: a Boolean false value.
- A default value such as `0` or `'PENDING'`.

If inventory quantity must never be missing, use `NOT NULL`. If business rules allow an unknown quantity, clearly define how calculations and queries handle NULL.

### DEFAULT Does Not Replace NOT NULL

`DEFAULT` is applied when an INSERT omits the column or explicitly requests the default value. It does not automatically replace an explicitly passed NULL value.

```sql
CREATE TABLE task (
    task_id BIGINT PRIMARY KEY,
    status  VARCHAR(20) NOT NULL DEFAULT 'PENDING'
);
```

These two statements have different meanings:

```sql
-- Omit status: database uses DEFAULT 'PENDING'.
INSERT INTO task(task_id) VALUES (1);

-- Explicitly pass NULL: violates NOT NULL.
INSERT INTO task(task_id, status) VALUES (2, NULL);
```

Applications must not assume that having a DEFAULT means a column can never receive NULL. `NOT NULL` is the constraint that expresses a mandatory requirement.

### NOT NULL in Composite Keys and Foreign Keys

Columns in a primary key can never be NULL. For foreign keys, whether NULL is permitted is a separate design decision. If an order must belong to a customer, the `customer_id` column should be `NOT NULL` while also referencing the customer table's key:

```sql
CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer(customer_id)
);
```

The foreign key ensures a referenced value exists according to constraint rules; `NOT NULL` ensures the relationship cannot be left empty. The two constraints address two distinct conditions.

## 4. CHECK: Validating Conditions on a Single Row

`CHECK` requires a conditional expression not to evaluate to FALSE for an inserted or updated row. It is typically suited to rules determinable from the columns of that row itself.

Example:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity   INTEGER NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    CONSTRAINT ck_inventory_quantity CHECK (quantity >= 0),
    CONSTRAINT ck_inventory_price CHECK (unit_price >= 0)
);
```

These constraints enforce two rules:

- Inventory quantity must not be negative.
- Unit price must not be negative.

When the application sends an `UPDATE` setting `quantity = -5`, the database rejects the change because the new row violates `CHECK (quantity >= 0)`.

### CHECK Across Multiple Columns of the Same Row

A constraint can combine multiple columns:

```sql
CREATE TABLE reservation (
    reservation_id BIGINT PRIMARY KEY,
    start_time     TIMESTAMP NOT NULL,
    end_time       TIMESTAMP NOT NULL,
    guest_count    INTEGER NOT NULL,
    CONSTRAINT ck_reservation_time CHECK (start_time < end_time),
    CONSTRAINT ck_reservation_guests CHECK (guest_count > 0)
);
```

`CHECK (start_time < end_time)` ensures the end time is after the start time. `CHECK (guest_count > 0)` ensures guest count is positive.

You can use `IN`, comparisons, `BETWEEN`, arithmetic operators, or combined conditions:

```sql
CREATE TABLE payment (
    payment_id BIGINT PRIMARY KEY,
    amount     DECIMAL(12, 2) NOT NULL,
    status     VARCHAR(20) NOT NULL,
    CONSTRAINT ck_payment_amount CHECK (amount > 0),
    CONSTRAINT ck_payment_status
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

These expressions validate individual rows. They cannot by themselves guarantee that the sum of all payments for an order does not exceed the order total; that is a multi-row rule and requires a different synchronization design.

## 5. CHECK and NULL: An Easily Overlooked Detail

SQL uses three-valued logic: TRUE, FALSE, and UNKNOWN. When an expression compares against NULL, the result is typically UNKNOWN. In many DBMSs, a `CHECK` only rejects a row when the expression evaluates to FALSE; TRUE and UNKNOWN are accepted.

Example:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER,
    CONSTRAINT ck_quantity_nonnegative CHECK (quantity >= 0)
);
```

With `quantity = -1`, the expression is FALSE so the row is rejected. With `quantity = 5`, the expression is TRUE so the row is accepted. However, with `quantity = NULL`, `NULL >= 0` evaluates to UNKNOWN; in mainstream DBMSs, CHECK does not reject this value.

If quantity is mandatory, combine both constraints:

```sql
quantity INTEGER NOT NULL,
CONSTRAINT ck_quantity_nonnegative CHECK (quantity >= 0)
```

The same applies to status:

```sql
CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
```

If `status` is NULL, the expression can evaluate to UNKNOWN and CHECK does not substitute for `NOT NULL`. Therefore, separate the two requirements into two explicit constraints:

```sql
status VARCHAR(20) NOT NULL,
CONSTRAINT ck_status CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
```

When designing a CHECK that might encounter NULL, ask all three cases: what if the expression evaluates to TRUE, what if FALSE, and what if UNKNOWN? If UNKNOWN is invalid per business rules, add `NOT NULL` or write the expression to handle NULL explicitly.

## 6. When Are Constraints Checked Within a Transaction?

Constraints are checked during data modification. Depending on the constraint type and DBMS, validation may happen immediately when a statement modifies a row or be deferred until the end of the transaction if the constraint and engine support deferrability.

### Immediately Checked Constraints

Most `NOT NULL` and `CHECK` constraints are checked as each INSERT/UPDATE executes. Example:

```sql
BEGIN;

UPDATE inventory
SET quantity = -1
WHERE product_id = 501;
-- CHECK (quantity >= 0) is violated.

ROLLBACK;
```

If the new value violates the constraint, the database raises an error. The transaction cannot treat that statement as a successful update. How the transaction proceeds after an error depends on the DBMS; some systems mark the transaction in an aborted state until rollback, while others allow statement-level handling or savepoints. Applications must handle this according to the specific driver and database.

### Deferred Constraints

Some DBMSs allow certain constraint types to be declared `DEFERRABLE`, validating at the end of the transaction rather than after every individual statement. This is useful when a transaction must pass through an intermediate state that temporarily violates a rule while the final state is valid. Deferrability support and which constraint types can be deferred vary across products; do not assume every `PRIMARY KEY`, `NOT NULL`, or `CHECK` can be deferred.

Illustrative example with a deferrable unique constraint on a DBMS supporting this syntax:

```sql
-- PostgreSQL-style illustrative syntax.
CREATE TABLE display_order (
    item_id BIGINT PRIMARY KEY,
    position INTEGER NOT NULL,
    CONSTRAINT uq_display_position
        UNIQUE (position)
        DEFERRABLE INITIALLY DEFERRED
);

BEGIN;

-- Positions of two items can be swapped within the same transaction.
UPDATE display_order SET position = 2 WHERE item_id = 1;
UPDATE display_order SET position = 1 WHERE item_id = 2;

COMMIT;
```

In this example, the unique constraint is checked at the end of the transaction as configured by deferred mode, allowing intermediate steps with temporarily duplicate positions. This syntax is not portable SQL across every DBMS. If the system does not support deferred constraints for the needed rule, design an appropriate update sequence or intermediate numbering scheme.

### Checking Constraints at COMMIT

If a deferred constraint is violated at commit time, the commit fails. The application must handle the error as an incomplete transaction; it must never return success to the user just because the preceding statements finished running.

## 7. Constraints and Transactions Under Concurrent Writes

Constraints do not merely validate data sequentially. The DBMS must coordinate validation with locks, indexes, and concurrency control to protect uniqueness and validity when multiple transactions write concurrently.

### Two Transactions Inserting the Same Primary Key

Suppose `customer_id = 900` does not exist yet. T1 and T2 concurrently attempt INSERT:

```sql
-- T1
BEGIN;
INSERT INTO customer(customer_id, email, full_name)
VALUES (900, 'a@example.com', 'An');

-- T2 runs concurrently
BEGIN;
INSERT INTO customer(customer_id, email, full_name)
VALUES (900, 'b@example.com', 'Binh');
```

The database must prevent two rows from having primary key 900. One transaction may wait for the other's outcome. If T1 commits, T2 is rejected due to duplicate key; if T1 rolls back, T2 can proceed and insert successfully depending on engine behavior.

Crucially, there is no need to rely on a pre-INSERT `SELECT` checking the ID to protect uniqueness. The database's primary key and unique index coordinate even transactions that cannot yet see each other's changes.

### Two Transactions Updating the Same Row with CHECK

Suppose inventory must not become negative:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL,
    CONSTRAINT ck_inventory_quantity CHECK (quantity >= 0)
);
```

Two transactions both want to deduct inventory. A safe pattern is placing the quantity condition directly inside the UPDATE statement:

```sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;
```

If current quantity is insufficient, the statement updates no rows. `CHECK (quantity >= 0)` acts as an additional safety layer so no write path can ever store a negative quantity. Because both transactions update the same row, the database's concurrency control coordinates the write conflict; exact waiting or error behavior depends on the engine and isolation level.

The application still needs to check the affected row count. If it is 0, the product may not exist or stock may be insufficient. If those two cases must be distinguished, re-read within an appropriate transaction or return a clear business result.

## 8. CHECK Does Not Replace Multi-Row Constraints

`CHECK` is generally designed to validate an expression on the single row being inserted or updated. Do not treat it as if it automatically locks or safely checks other rows in the table.

For example, the rule "total booked seats must not exceed capacity" might be checked with:

```sql
SELECT SUM(guest_count)
FROM reservation
WHERE room_id = 7;
```

However, two transactions can read the same old sum and insert two different new rows. A CHECK on each reservation row knows nothing about the sum of other rows, so it cannot enforce capacity on its own.

Similarly, `CHECK (start_time < end_time)` protects the time ordering of each individual reservation, but does not prevent two different reservations from having overlapping time ranges. `CHECK (on_call IN (TRUE, FALSE))` validates a doctor's status value, but does not guarantee at least one doctor remains on call.

For multi-row invariants, consider:

- `UNIQUE` or primary key if the rule is essentially uniqueness of a business key.
- An exclusion constraint if the DBMS supports non-overlapping constraints on ranges.
- An aggregate row or guard row that all participating transactions update within the same transaction.
- Range/predicate locks or `SERIALIZABLE` isolation level when a rule depends on a set of rows and cannot be expressed with simple constraints.

Triggers also do not automatically solve concurrency issues. If a trigger computes a sum from a snapshot and allows two transactions to insert concurrently, it can hit the exact same race condition. Appropriate locking or isolation must be designed inside that mechanism.

## 9. Designing Transactions Combined with Constraints

A well-designed transaction typically has three layers of protection:

1. **Application input validation:** provides early, user-friendly feedback.
2. **Conditional statements:** reduces race conditions by placing simple business conditions into `WHERE` or atomic operations.
3. **Database constraints:** protects stored state regardless of other write paths or application bugs.

Order processing example:

```sql
CREATE TABLE order_line (
    order_line_id BIGINT PRIMARY KEY,
    order_id      BIGINT NOT NULL,
    product_id    BIGINT NOT NULL,
    quantity      INTEGER NOT NULL,
    unit_price    DECIMAL(12, 2) NOT NULL,
    CONSTRAINT ck_order_line_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_line_price CHECK (unit_price >= 0)
);
```

An order creation transaction can execute:

```sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'PENDING');

UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;

-- If not exactly 1 row updated: rollback due to insufficient stock.

INSERT INTO order_line(
    order_line_id, order_id, product_id, quantity, unit_price
)
VALUES (
    :line_id, :order_id, :product_id, :requested, :unit_price
);

COMMIT;
```

In practice, appropriate primary keys, foreign keys, NOT NULL, and CHECK constraints are also needed for `orders` and `inventory`. If any operation fails, the application rolls back the transaction so it neither creates an order without deducting inventory nor deducts inventory without an order line.

Constraints on `order_line` protect the detail rows; the transaction ensures related changes succeed together or are aborted together. If there are multiple product lines, the application must update inventory for each product within the same transaction and handle conflicts consistently.

## 10. Naming and Managing Constraints

Give constraints meaningful names so database errors are easier to diagnose:

```sql
CREATE TABLE payment (
    payment_id BIGINT PRIMARY KEY,
    order_id   BIGINT NOT NULL,
    amount     DECIMAL(12, 2) NOT NULL,
    status     VARCHAR(20) NOT NULL,
    CONSTRAINT ck_payment_amount_positive CHECK (amount > 0),
    CONSTRAINT ck_payment_status_allowed
        CHECK (status IN ('PENDING', 'PAID', 'FAILED'))
);
```

A name like `ck_payment_amount_positive` indicates which constraint was violated. When handling errors in the application, rely on error codes or constraint names provided by the driver/database rather than parsing free-form message strings when possible.

When adding a constraint to a table with existing data, legacy rows may fail the new rule. The migration must inspect existing data, repair or remove invalid records per business decision, and only then enable the constraint. Some DBMSs provide staged options to check or validate constraints; syntax and locking levels during ALTER TABLE vary across engines.

Do not drop a constraint just to let a migration or batch job pass. If business rules change, update the constraint in a new schema version and update related write flows in a controlled process.

## 11. DBMS Differences to Watch Out For

All three constraint types exist in most relational DBMSs, yet syntax for generated keys, NULL handling in unique constraints, check timing, and deferrability can differ.

| Topic | What to check |
| --- | --- |
| PRIMARY KEY | How values are auto-generated (`IDENTITY`, sequence, auto-increment, or other mechanisms); data type and index limits |
| UNIQUE | How multiple NULL values are handled; whether conditional/filtered unique indexes are supported |
| NOT NULL | How migrations add the constraint to columns containing NULLs; lock levels during schema changes |
| CHECK | Whether the version enforces CHECK or only parses it; supported expressions; how UNKNOWN/NULL is evaluated |
| Deferrable constraints | Which constraint types can be deferred and syntax for commit-time checking |
| Constraint errors | Error codes, constraint names, and transaction state after a statement fails |

For example, MySQL only enforces CHECK constraints in versions that support full enforcement (MySQL 8.0.16 onward); older versions may parse but ignore CHECK. If an application runs across multiple versions or engines, verify actual enforcement through documentation and integration tests.

## 12. Testing Procedure for Constraints and Transactions

Tests should verify valid data, invalid data, and two competing transactions.

### Testing PRIMARY KEY and UNIQUE

1. Insert a row with a new primary key and confirm success.
2. Insert the same primary key again and confirm the database rejects it.
3. If there is a unique constraint on email, try inserting two rows with the same email.
4. Open two transactions to concurrently insert the same business key; confirm only one transaction can ultimately create the unique value.
5. Verify the application translates duplicate/unique errors into an appropriate response.

### Testing NOT NULL

1. Insert a row with all required values.
2. Omit a column with DEFAULT and verify the default value is used.
3. Explicitly pass NULL to a NOT NULL column and verify it is rejected.
4. Attempt to update a required column to NULL.

### Testing CHECK

1. Insert a row with a valid boundary value, such as `quantity = 0` if allowed by rules.
2. Insert a violating value, such as `quantity = -1`, and confirm rejection.
3. Try passing NULL to verify the NOT NULL combination behaves as designed.
4. Update a valid row to an invalid value.
5. Test multi-column expressions, such as `start_time < end_time`.

### Testing Transactions Upon Constraint Errors

1. Begin a transaction.
2. Perform a valid change.
3. Perform a subsequent change that intentionally violates a constraint.
4. Observe the transaction state according to engine and driver behavior.
5. Roll back or roll back to a savepoint as designed.
6. Re-read data in a new transaction to confirm no partial changes remain.

### Testing Race Conditions

1. Open two independent connections.
2. Have both check a business key that does not exist yet.
3. Have both INSERT the same key.
4. Control commit/rollback timing for each transaction.
5. Verify the constraint prevents duplicate state regardless of execution order.

Do not test only sequentially over a single connection. Concurrency bugs often surface only when two connections execute operations nearly simultaneously.

## 13. Key Takeaways

- `PRIMARY KEY` uniquely identifies a row and disallows NULL; a primary key can span multiple columns.
- `UNIQUE` protects additional business keys; NULL handling differs across DBMSs, so pair with `NOT NULL` when a value is mandatory.
- `NOT NULL` requires a column to have a value. `DEFAULT` only supplies a value when the column is omitted; it does not replace `NOT NULL`.
- `CHECK` enforces an expression on the row being written. Under SQL three-valued logic, UNKNOWN from NULL is typically not rejected by CHECK, so use NOT NULL when a value is required.
- Constraints are checked during writes or at commit if the constraint type and DBMS support deferral.
- Databases coordinate primary key/unique checks with concurrency control to prevent two transactions from creating duplicate values.
- A single-row CHECK does not automatically enforce `COUNT`, `SUM`, non-overlapping ranges, or invariants spanning multiple rows.
- Transactions group related changes; if one operation violates a constraint, the application must handle the error and roll back per DBMS semantics.
- Application input checks improve user experience, while database constraints protect data across every write path.
