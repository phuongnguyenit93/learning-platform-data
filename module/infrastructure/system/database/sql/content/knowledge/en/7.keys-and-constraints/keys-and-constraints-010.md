# Immediate vs. Deferred Constraint Checking Across DBMSs

When designing SQL tables, we commonly add **integrity constraints** so data always obeys rules such as unique primary keys, foreign keys pointing to valid records, or non-negative quantities. Yet **when the DBMS checks a constraint** is just as important as the rule itself.

Some constraints are checked **immediately when a statement executes**; certain types can be configured to **defer checking until the transaction ends with `COMMIT`**. That distinction determines whether you can perform multi-step updates whose **intermediate state temporarily violates a constraint**, provided the final state is valid.

This lesson belongs to the **Keys and Constraints** chapter of the **Database SQL** module, using **PostgreSQL** for hands-on SQL examples and contrasting with **Oracle Database, SQLite, MySQL/MariaDB, and SQL Server**. Syntax and which constraints can be deferred differ across DBMSs, so always identify **the exact DBMS and version in use**.

> **Terminology note:** "Constraint checking" in the title refers to **when a constraint is verified**, not specifically to the constraint named `CHECK`. In PostgreSQL, `CHECK` is a constraint type that is always checked immediately; meanwhile certain `FOREIGN KEY`, `UNIQUE`, `PRIMARY KEY`, or `EXCLUDE` constraints can have their checking deferred.

## 1. Why Can Check Timing Change the Outcome?

Suppose there are tables `customers` and `orders`:

- `customers.customer_id` is the primary key.
- `orders.customer_id` is a foreign key that must point to a real customer.

You receive data containing a new customer with ID `100` and an order for that customer. Because an ingestion program processes records step by step, it might **insert the order before inserting the customer**:

```sql
-- Step 1: order references customer_id = 100.
INSERT INTO orders (order_id, customer_id)
VALUES (1, 100);

-- Step 2: customer 100 is created afterwards.
INSERT INTO customers (customer_id)
VALUES (100);
```

If the foreign key checks **immediately**, the first `INSERT` fails because customer `100` does not yet exist at the moment of checking.

If the foreign key is allowed to be **deferred** and is currently in deferred mode, the transaction can temporarily hold an order whose customer is not yet present, and then satisfy it in the next step. At `COMMIT`, the constraint must be **fully satisfied**; deferring does not allow invalid data to persist after the transaction finishes.

The idea can be visualized as:

```text
BEGIN
  │
  ├─ INSERT orders(customer_id = 100)
  │     ├─ IMMEDIATE: check → error (if customer 100 does not exist yet)
  │     └─ DEFERRED: accept temporarily, queue check for later
  │
  ├─ INSERT customers(customer_id = 100)
  │
  └─ COMMIT
        ├─ final state valid → commit transaction
        └─ final state invalid → reject COMMIT
```

In simple cases, inserting the customer before the order is clearer. Deferred constraints are especially useful when ingestion pipelines cannot easily reorder writes, when **circular references** exist, or when **swapping unique values** across rows.

## 2. Concepts to Distinguish

### 2.1. IMMEDIATE and DEFERRED Describe Check Timing

| Check Mode | Meaning | Consequence Inside a Transaction |
|---|---|---|
| **IMMEDIATE** | DBMS checks the constraint during/at the end of each statement, depending on constraint type and DBMS | A violating state cannot persist to the next statement |
| **DEFERRED** | DBMS can postpone verification until `COMMIT` or an explicit early check | Intermediate states may violate, but the final state must still be valid |

"Immediate checking" **does not always mean row-by-row**. For example, some DBMSs evaluate a constraint after the entire `UPDATE` statement finishes, whereas another constraint may be checked as each row is processed. This detail depends on the **DBMS and constraint type**.

In PostgreSQL, `NOT NULL` and `CHECK` are checked while inserting/updating rows; a `UNIQUE` constraint not declared `DEFERRABLE` can also detect duplicates immediately during the write operation. With a **`DEFERRABLE INITIALLY IMMEDIATE`** constraint, checking can occur at statement end; when switched to **`DEFERRED`**, checking moves to transaction end.

### 2.2. DEFERRABLE and INITIALLY Are Two Different Properties

When defining a constraint in PostgreSQL and certain other DBMSs, three options appear:

| Declaration | Can Switch to DEFERRED? | Default Mode at Transaction Start |
|---|---|---|
| `NOT DEFERRABLE` | No | Always checked immediately |
| `DEFERRABLE INITIALLY IMMEDIATE` | Yes | Immediate, but can be switched to deferred |
| `DEFERRABLE INITIALLY DEFERRED` | Yes | Deferred, but can be switched to immediate |

Keyword meanings:

- `DEFERRABLE`: **the constraint is permitted to be deferred** as supported by the DBMS.
- `NOT DEFERRABLE`: this constraint cannot be switched to deferred mode.
- `INITIALLY IMMEDIATE`: **starts every transaction** in immediate checking mode.
- `INITIALLY DEFERRED`: **starts every transaction** in deferred checking mode.
- `SET CONSTRAINTS`: changes the check timing of deferrable constraints **within the current transaction** on DBMSs that support it.

Declaring `DEFERRABLE` **does not automatically make a constraint deferred by default**; if `INITIALLY DEFERRED` is omitted, the default is normally `INITIALLY IMMEDIATE`.

### 2.3. Temporary Violations Differ from Invalid Final Data

Suppose a transaction inserts an order referencing a nonexistent customer, then inserts the customer:

- At the **intermediate step**, the foreign key is temporarily violated.
- In the **state right before `COMMIT`**, both rows exist so the foreign key is satisfied.
- With a foreign key configured as **DEFERRED**, the transaction can commit.

However, if the customer is never inserted before `COMMIT`, the DBMS still detects the violation and refuses to commit the transaction. Deferring changes **when the error is detected**, not **the rule that must be satisfied**.

## 3. Which Constraints Can Be Deferred in PostgreSQL?

PostgreSQL supports `DEFERRABLE` on the following primary constraint types:

| Constraint Type | Can Be `DEFERRABLE` in PostgreSQL? | Example Use Case |
|---|---|---|
| `FOREIGN KEY` / `REFERENCES` | **Yes** | Inserting a child record before its parent record in one transaction |
| `UNIQUE` | **Yes** | Swapping two unique values across multiple `UPDATE` statements |
| `PRIMARY KEY` | **Yes** | Reordering key values in a workflow requiring deferred uniqueness checks |
| `EXCLUDE` | **Yes** | Operator-based exclusion rules against overlaps, often used with range types |
| `CHECK` | **No** | Checks like `price >= 0` must hold when writing rows |
| `NOT NULL` | **No** | Columns declared `NOT NULL` cannot temporarily hold `NULL` |

This is a **PostgreSQL-specific limitation**, not a universal rule across all DBMSs.

For example, in PostgreSQL:

```sql
-- Valid: foreign key is permitted to be deferred.
CONSTRAINT order_customer_fk
    FOREIGN KEY (customer_id)
    REFERENCES customers(customer_id)
    DEFERRABLE INITIALLY DEFERRED
```

Whereas the following idea is **invalid** in PostgreSQL:

```sql
-- Will not run: PostgreSQL does not support DEFERRABLE on CHECK.
CONSTRAINT positive_price
    CHECK (price >= 0)
    DEFERRABLE INITIALLY DEFERRED
```

If a problem seems to require "temporarily leaving quantity negative and fixing it before commit" on a table with a PostgreSQL `CHECK (quantity >= 0)`, even `SET CONSTRAINTS ALL DEFERRED` **will not defer that `CHECK`**.

## 4. PostgreSQL Hands-On: Immediate Foreign Keys

Examples from this section onward are for a **practice database** where you have table creation privileges. Create each table once; if re-running, use a fresh test database or drop tables created by this lesson. **Intentionally failing** snippets are marked separately so you do not accidentally run them inside scripts meant to succeed.

### 4.1. Preparing Two Tables

```sql
CREATE TABLE lesson99_customers_immediate (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE lesson99_orders_immediate (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    CONSTRAINT lesson99_orders_immediate_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES lesson99_customers_immediate(customer_id)
        NOT DEFERRABLE
);
```

`lesson99_orders_immediate` has a `NOT DEFERRABLE` foreign key. By default in PostgreSQL, omitting `DEFERRABLE` also makes a constraint non-deferrable.

### 4.2. Attempting Child-Before-Parent Insert: Intentional Error

Start a transaction:

```sql
BEGIN;

-- Intentional violation: customer_id = 100 does not exist yet.
INSERT INTO lesson99_orders_immediate (order_id, customer_id)
VALUES (1, 100);
```

PostgreSQL raises a foreign key error, typically looking like:

```text
ERROR: insert or update on table "lesson99_orders_immediate"
violates foreign key constraint "lesson99_orders_immediate_customer_fk"
DETAIL: Key (customer_id)=(100) is not present in table "lesson99_customers_immediate".
```

After the error, **the PostgreSQL transaction enters an aborted/error state**. In that session, run:

```sql
ROLLBACK;
```

You cannot simply insert the customer afterwards to "repair" an already-errored transaction without clearing the transaction error state first.

### 4.3. Using the Right Order with Immediate Constraints

```sql
BEGIN;

INSERT INTO lesson99_customers_immediate (customer_id, customer_name)
VALUES (100, 'Customer A');

INSERT INTO lesson99_orders_immediate (order_id, customer_id)
VALUES (1, 100);

COMMIT;

SELECT
    o.order_id,
    c.customer_name
FROM lesson99_orders_immediate AS o
JOIN lesson99_customers_immediate AS c
    ON c.customer_id = o.customer_id;
```

This time it succeeds because when the order is inserted, the customer already exists. **Ordering operations properly** is usually the simplest way to maintain data integrity when deferral is not genuinely needed.

## 5. PostgreSQL Hands-On: Deferrable Foreign Keys

### 5.1. Creating a DEFERRABLE INITIALLY DEFERRED Constraint

```sql
CREATE TABLE lesson99_customers_deferred (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE lesson99_orders_deferred (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    CONSTRAINT lesson99_orders_deferred_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES lesson99_customers_deferred(customer_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

The foreign key `lesson99_orders_deferred_customer_fk` is deferrable and defaults to **DEFERRED** at the start of every transaction.

### 5.2. Inserting Child Before Parent in the Same Transaction

```sql
BEGIN;

INSERT INTO lesson99_orders_deferred (order_id, customer_id)
VALUES (1, 200);

-- Here order 1 does not yet find customer 200;
-- only the deferred foreign key permits this intermediate state.

INSERT INTO lesson99_customers_deferred (customer_id, customer_name)
VALUES (200, 'Customer B');

COMMIT;

SELECT
    o.order_id,
    c.customer_name
FROM lesson99_orders_deferred AS o
JOIN lesson99_customers_deferred AS c
    ON c.customer_id = o.customer_id;
```

Final result: order `1` is linked to `Customer B`. The foreign key condition is satisfied before commit.

### 5.3. What If the Violation Is Not Fixed Before COMMIT?

This is an **intentionally failing example**; run it separately and expect PostgreSQL to reject the commit:

```sql
BEGIN;

INSERT INTO lesson99_orders_deferred (order_id, customer_id)
VALUES (2, 999);

-- Intentionally omit creating customer 999.
COMMIT; -- Foreign key error; transaction does not commit.
```

In PostgreSQL, when `COMMIT` fails due to a deferred constraint violation, the transaction is rolled back. Order row `2` is not committed. You must start a new transaction to run the corrected workflow.

Never conclude "no error at `INSERT` means the data is valid"; with deferred constraints, errors can surface **at the end of the transaction**, so applications must handle exceptions on `commit()`.

## 6. DEFERRABLE INITIALLY IMMEDIATE and SET CONSTRAINTS

A constraint can be declared **deferrable while still checking immediately by default**:

```sql
CREATE TABLE lesson99_customers_switchable (
    customer_id INTEGER PRIMARY KEY
);

CREATE TABLE lesson99_orders_switchable (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    CONSTRAINT lesson99_orders_switchable_fk
        FOREIGN KEY (customer_id)
        REFERENCES lesson99_customers_switchable(customer_id)
        DEFERRABLE INITIALLY IMMEDIATE
);
```

With this configuration, without switching modes, default behavior matches immediate checking.

### 6.1. Deferring with SET CONSTRAINTS Inside the Current Transaction

```sql
BEGIN;

SET CONSTRAINTS lesson99_orders_switchable_fk DEFERRED;

INSERT INTO lesson99_orders_switchable (order_id, customer_id)
VALUES (1, 300);

INSERT INTO lesson99_customers_switchable (customer_id)
VALUES (300);

COMMIT;
```

The foreign key switched to **DEFERRED** for this transaction. In the **next** transaction, `INITIALLY IMMEDIATE` takes effect again by default; `SET CONSTRAINTS` does not permanently alter table metadata.

General PostgreSQL syntax:

```sql
SET CONSTRAINTS { ALL | constraint_name [, ...] }
{ DEFERRED | IMMEDIATE };
```

- `ALL`: changes the mode of **all deferrable constraints** in scope.
- `constraint_name`: targets specific constraints; use clear names for readability, governance, and inspection.
- `DEFERRED`: checks at transaction end or when forced to check earlier.
- `IMMEDIATE`: forces immediate verification and checks subsequent operations immediately.

`SET CONSTRAINTS ALL DEFERRED` **does not make `CHECK`, `NOT NULL`, or `NOT DEFERRABLE` constraints deferred**. In PostgreSQL, running `SET CONSTRAINTS` outside an explicit transaction has no persistent effect on subsequent statements.

### 6.2. Forcing Immediate Verification Before COMMIT

`SET CONSTRAINTS ... IMMEDIATE` can act as an **explicit checkpoint**:

```sql
BEGIN;

SET CONSTRAINTS lesson99_orders_switchable_fk DEFERRED;

INSERT INTO lesson99_orders_switchable (order_id, customer_id)
VALUES (2, 301);

INSERT INTO lesson99_customers_switchable (customer_id)
VALUES (301);

-- Verify any deferred violations before COMMIT.
SET CONSTRAINTS lesson99_orders_switchable_fk IMMEDIATE;

COMMIT;
```

When switching from `DEFERRED` to `IMMEDIATE`, PostgreSQL **retroactively verifies all pending changes** right inside the `SET CONSTRAINTS` statement. If any violation remains, that statement fails; in a normal PostgreSQL transaction, you must `ROLLBACK` or roll back to a valid savepoint before continuing.

The following example **intentionally triggers an error at the forced check point**:

```sql
BEGIN;

SET CONSTRAINTS lesson99_orders_switchable_fk DEFERRED;

INSERT INTO lesson99_orders_switchable (order_id, customer_id)
VALUES (3, 888);

SET CONSTRAINTS lesson99_orders_switchable_fk IMMEDIATE;
-- Error: customer_id = 888 does not exist yet.
```

After observing the error message, run `ROLLBACK;` separately. Do not keep that failing snippet inside a script meant to run straight through to the end.

### 6.3. Constraint Name Resolution in SET CONSTRAINTS

In PostgreSQL, constraint names are not required to be globally unique across a database; identical names can exist on multiple tables. `SET CONSTRAINTS` uses names and `search_path` rules to find matching constraints, which could affect multiple same-named constraints in a schema.

In large systems, use descriptive names like `orders_customer_id_fk` rather than `fk1`. Schema-qualify when needed, and use `ALL` only when you genuinely intend to switch all deferrable constraints in the transaction.

## 7. Deferred UNIQUE Checks for Swapping Values

A classic use case is **swapping two values that must remain unique**. Suppose each person has a seat code, and each seat belongs to only one person:

| person_id | seat_code |
|---|---|
| 1 | `A01` |
| 2 | `A02` |

Requirement: swap seats between the two people inside one transaction.

### 7.1. Defining a Deferrable UNIQUE Constraint

```sql
CREATE TABLE lesson99_seat_assignments (
    person_id INTEGER PRIMARY KEY,
    seat_code VARCHAR(10) NOT NULL,
    CONSTRAINT lesson99_seat_code_unique
        UNIQUE (seat_code)
        DEFERRABLE INITIALLY DEFERRED
);

INSERT INTO lesson99_seat_assignments (person_id, seat_code)
VALUES
    (1, 'A01'),
    (2, 'A02');
```

Primary key `person_id` uses the default `NOT DEFERRABLE`, while `UNIQUE (seat_code)` is deferrable.

### 7.2. Swapping Across Two UPDATE Statements

```sql
BEGIN;

UPDATE lesson99_seat_assignments
SET seat_code = 'A02'
WHERE person_id = 1;

-- At this point A02 appears twice inside the transaction;
-- UNIQUE is deferred so it does not block the operation yet.

UPDATE lesson99_seat_assignments
SET seat_code = 'A01'
WHERE person_id = 2;

-- Both seat codes are unique again before COMMIT.
COMMIT;

SELECT person_id, seat_code
FROM lesson99_seat_assignments
ORDER BY person_id;
```

Final result:

| person_id | seat_code |
|---|---|
| 1 | `A02` |
| 2 | `A01` |

If `UNIQUE (seat_code)` were **NOT DEFERRABLE**, the first update would fail immediately because `A02` is already held by person 2.

Deferral is a handy tool, though not the only way: you can also redesign the update (e.g., single-statement conditional update) or use an intermediate value depending on data types and business rules. Pay attention to engine support and concurrency behavior under simultaneous transactions.

### 7.3. Caveat with UPSERT and ON CONFLICT in PostgreSQL

An important limitation: **a `DEFERRABLE` constraint cannot be used as the conflict arbiter for `INSERT ... ON CONFLICT` in PostgreSQL**.

A statement like the following cannot use `lesson99_seat_code_unique` as its conflict target:

```sql
-- Cannot use a DEFERRABLE UNIQUE constraint as an ON CONFLICT arbiter.
INSERT INTO lesson99_seat_assignments (person_id, seat_code)
VALUES (3, 'A02')
ON CONFLICT (seat_code) DO NOTHING;
```

If an application workflow needs `ON CONFLICT` on a column set, use a non-deferrable constraint/unique index compatible with `ON CONFLICT` or redesign the operation. Do not mark every unique key `DEFERRABLE` just for "flexibility."

## 8. CHECK and NOT NULL Remain Immediate in PostgreSQL

Consider a products table requiring a non-negative price:

```sql
CREATE TABLE lesson99_products (
    product_id INTEGER PRIMARY KEY,
    price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT lesson99_price_nonnegative
        CHECK (price >= 0)
);

INSERT INTO lesson99_products (product_id, price)
VALUES (1, 100000.00);
```

If you try:

```sql
BEGIN;

SET CONSTRAINTS ALL DEFERRED;

UPDATE lesson99_products
SET price = -100.00
WHERE product_id = 1;
-- PostgreSQL fails immediately at UPDATE, despite SET CONSTRAINTS ALL DEFERRED.
```

When the error occurs, run `ROLLBACK;`. You cannot "wait until the next `UPDATE` to fix the price" because PostgreSQL **does not allow deferring `CHECK`**.

Similarly, a `NOT NULL` column `price` cannot temporarily receive `NULL` and be populated later before commit. Neither constraint type has valid `DEFERRABLE` syntax in PostgreSQL.

### 8.1. CHECK and Three-Valued Logic

In SQL, `CHECK (price >= 0)` is satisfied whenever the expression evaluates to **TRUE or UNKNOWN**. If `price` is `NULL`, `NULL >= 0` yields `UNKNOWN`, so `CHECK` alone does not forbid missing values. That is why the example also specifies:

```sql
price NUMERIC(12, 2) NOT NULL,
CONSTRAINT lesson99_price_nonnegative CHECK (price >= 0)
```

`CHECK` validates the allowed range while `NOT NULL` forbids missing values; the two constraints complement each other.

### 8.2. Does Changing Business Logic Make CHECK Deferrable?

No. If a problem genuinely requires allowing an intermediate state outside a threshold, **redesign the workflow or data model** (such as a staging table, a business status column, an atomic single-statement update, or application-level workflow checks) rather than assuming `SET CONSTRAINTS` can defer any condition.

Disabling constraints to bypass errors is a completely different data-safety trade-off, **not equivalent** to deferring a constraint inside a transaction.

## 9. FOREIGN KEY: NO ACTION Differs from RESTRICT

Two referential actions often confused:

- `NO ACTION`: in principle, requires references to be valid **when the constraint is checked**. If the constraint is deferrable, a temporary violation can be resolved before check time.
- `RESTRICT`: immediately rejects deleting/updating a referenced parent key if child rows still reference it. In PostgreSQL, `RESTRICT` checking **cannot be deferred** the way `NO ACTION` can.

Example PostgreSQL foreign key definition with `NO ACTION`:

```sql
CREATE TABLE lesson99_parent_no_action (
    parent_id INTEGER PRIMARY KEY
);

CREATE TABLE lesson99_child_no_action (
    child_id INTEGER PRIMARY KEY,
    parent_id INTEGER NOT NULL,
    CONSTRAINT lesson99_child_no_action_fk
        FOREIGN KEY (parent_id)
        REFERENCES lesson99_parent_no_action(parent_id)
        ON DELETE NO ACTION
        DEFERRABLE INITIALLY DEFERRED
);

INSERT INTO lesson99_parent_no_action (parent_id)
VALUES (10);

INSERT INTO lesson99_child_no_action (child_id, parent_id)
VALUES (1, 10);
```

You can execute the following sequence in one transaction:

```sql
BEGIN;

DELETE FROM lesson99_parent_no_action
WHERE parent_id = 10;

-- Inside the transaction, child 1 temporarily points to deleted parent 10.

INSERT INTO lesson99_parent_no_action (parent_id)
VALUES (10);

-- Relationship is restored before COMMIT.
COMMIT;
```

With `ON DELETE RESTRICT`, the initial `DELETE` is normally blocked immediately in PostgreSQL even if the constraint is declared `DEFERRABLE`, because `RESTRICT` mandates checking when the parent is deleted.

Actions such as `CASCADE`, `SET NULL`, and `SET DEFAULT` also apply **data-modification side effects** when the triggering statement runs; do not assume "everything waits until `COMMIT`." Whether **integrity checking** can be deferred and when **referential actions** execute are two separate topics to verify in DBMS documentation.

## 10. Circular References Between Two Tables

Sometimes two tables reference each other. For example, a `departments` table has `lead_employee_id` and an `employees` table has `department_id`:

- Every employee belongs to a department.
- Every department has a department lead employee.
- Initially, neither table has any rows.

If both foreign keys are mandatory and checked immediately, you hit a chicken-and-egg problem where you cannot insert the first row without violating one of the two foreign keys.

In PostgreSQL, both tables can be created with deferrable foreign keys. Minimal example:

```sql
CREATE TABLE lesson99_departments_cycle (
    department_id INTEGER PRIMARY KEY,
    lead_employee_id INTEGER NOT NULL
);

CREATE TABLE lesson99_employees_cycle (
    employee_id INTEGER PRIMARY KEY,
    department_id INTEGER NOT NULL,
    CONSTRAINT lesson99_employee_department_fk
        FOREIGN KEY (department_id)
        REFERENCES lesson99_departments_cycle(department_id)
        DEFERRABLE INITIALLY DEFERRED
);

ALTER TABLE lesson99_departments_cycle
    ADD CONSTRAINT lesson99_department_lead_fk
    FOREIGN KEY (lead_employee_id)
    REFERENCES lesson99_employees_cycle(employee_id)
    DEFERRABLE INITIALLY DEFERRED;
```

Both tables have foreign keys, and by creating `departments` first and then using `ALTER TABLE` to add the foreign key back to `employees`, we avoid referencing a table that does not exist yet at definition time.

Now insert both rows in **one transaction**:

```sql
BEGIN;

INSERT INTO lesson99_departments_cycle (
    department_id, lead_employee_id
)
VALUES (1, 10);

INSERT INTO lesson99_employees_cycle (
    employee_id, department_id
)
VALUES (10, 1);

COMMIT;
```

Both references are valid at commit time. This is a classic scenario where deferral is genuinely useful.

However, **circular references are also a signal to review the data model**: are mandatory links really required in both directions? Can you assign the department lead after creating the department, use an explicitly modeled nullable column during setup, or extract the assignment relationship into a separate table? Deferred constraints support a sound design, but do not replace data modeling.

## 11. What Is the Scope of SET CONSTRAINTS?

### 11.1. Current Transaction Only

In PostgreSQL:

```sql
BEGIN;
SET CONSTRAINTS ALL DEFERRED;
-- SQL operations inside the transaction...
COMMIT;
```

In the next transaction, each constraint starts again according to its declared `INITIALLY IMMEDIATE` or `INITIALLY DEFERRED` attribute. `SET CONSTRAINTS` **does not permanently alter metadata**.

Running `SET CONSTRAINTS` outside an explicit transaction causes PostgreSQL to emit a warning and does not keep subsequent statements in deferred mode. For child-before-parent inserts, wrap the related steps inside the same `BEGIN ... COMMIT`.

### 11.2. Only Deferrable Constraints Change

`SET CONSTRAINTS ALL DEFERRED` does not mean every constraint in the database is temporarily disabled. Only constraints declared **`DEFERRABLE`** in supported categories switch mode.

### 11.3. COMMIT Can Become the Point Where Errors Surface

In applications with multi-step writes, a deferred constraint violation may be raised at `COMMIT`, **not at the initial `INSERT` or `UPDATE` that introduced the temporary violation**.

With Java JDBC, that can be an exception thrown by `Connection.commit()`:

```java
try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);

    try {
        // Run INSERT/UPDATE statements on the same connection.
        // DEFERRABLE constraints may not be fully verified yet.

        conn.commit(); // Can still throw SQLException here.
    } catch (SQLException error) {
        conn.rollback();
        throw error;
    }
}
```

This is a **simplified pattern**: production code must also handle errors during rollback/close, and a transaction manager may handle commits instead of manual JDBC calls. The key point is that **succeeding write statements do not guarantee `commit()` will succeed** when constraints are deferred.

### 11.4. Does Not Alter Transaction Isolation Rules

Deferring constraints **does not allow other transactions to see uncommitted data**. Transaction isolation rules still apply.

On the other hand, concurrent transactions may contend for locks or wait on each other when checking foreign or unique keys. Deferring checks may push some conflicts to the end of the transaction; it **does not eliminate deadlocks, race conditions, or verification cost**. Keep transactions short, order operations sensibly, and handle commit errors.

## 12. Inspecting Constraint Properties in PostgreSQL

To inspect the constraints declared on `lesson99_orders_switchable`, query PostgreSQL's catalog:

```sql
SELECT
    conname AS constraint_name,
    contype AS constraint_type,
    condeferrable AS is_deferrable,
    condeferred AS initially_deferred,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'lesson99_orders_switchable'::regclass
ORDER BY conname;
```

In the result:

- `conname`: constraint name.
- `contype`: constraint type code, such as `p` (primary key), `u` (unique), `f` (foreign key), `c` (check), `x` (exclusion).
- `condeferrable`: whether the constraint is deferrable.
- `condeferred`: whether it **starts** in deferred mode by default.
- `pg_get_constraintdef(oid)`: reconstructs the constraint definition in PostgreSQL syntax.

**Note:** `condeferred` shows the **declared initial attribute** in the catalog, not a live view of temporary `SET CONSTRAINTS` overrides inside the current transaction.

When running in `psql`, you can also use the describe meta-command:

```text
\d lesson99_orders_switchable
```

`\d` is a **`psql` client** command, not standard SQL to send over JDBC.

## 13. Differences Across DBMSs

Even though "foreign key" and "unique constraint" exist everywhere, deferrability differs significantly.

| DBMS | Defer FK? | Defer UNIQUE/PK? | Typical Mechanism |
|---|---|---|---|
| **PostgreSQL** | Yes, if declared `DEFERRABLE` | Yes, if declared `DEFERRABLE` | `DEFERRABLE INITIALLY ...`, `SET CONSTRAINTS` |
| **Oracle Database** | Yes, for constraints declared `DEFERRABLE` | Yes, for constraints declared `DEFERRABLE` | `DEFERRABLE INITIALLY ...` and `SET CONSTRAINT(S)` |
| **SQLite** | Yes, per FK declaration or transaction pragma | Standard `UNIQUE`/`PRIMARY KEY` lacks comparable deferral | `DEFERRABLE INITIALLY DEFERRED` on FKs; `PRAGMA defer_foreign_keys` |
| **MySQL/MariaDB** | No equivalent transaction-deferred FK mechanism | No PostgreSQL-style deferred UNIQUE/PK | Checked during modification execution; order operations instead |
| **SQL Server** | No `DEFERRABLE ... INITIALLY DEFERRED` syntax like PostgreSQL | No equivalent deferred UNIQUE/PK | Statement-level checking and T-SQL constraint semantics |

This table compares **common deferrability capabilities**, not every internal engine edge case. Within a DBMS, behavior also depends on constraint type, referential action, constraint state, and product version.

### 13.1. Oracle Database

Oracle supports **`DEFERRABLE`** and **`INITIALLY IMMEDIATE`/`INITIALLY DEFERRED`**, allowing eligible constraints to be checked at the end of a transaction.

Oracle-style foreign key declaration example:

```sql
CREATE TABLE lesson99_ora_parent (
    parent_id NUMBER PRIMARY KEY
);

CREATE TABLE lesson99_ora_child (
    child_id NUMBER PRIMARY KEY,
    parent_id NUMBER,
    CONSTRAINT lesson99_ora_child_fk
        FOREIGN KEY (parent_id)
        REFERENCES lesson99_ora_parent(parent_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

You can switch deferrable constraint modes inside a transaction with Oracle's `SET CONSTRAINTS` syntax. Oracle also has `ENABLE/DISABLE` and `VALIDATE/NOVALIDATE` states for enforcement/validation, which serve a **different purpose** from immediate vs. deferred checking.

One memorable difference: many Oracle DDL statements like `CREATE TABLE` perform an **implicit commit**. Never take PostgreSQL examples that mix `CREATE TABLE` with `ROLLBACK` and assume DDL rolls back the same way in Oracle.

### 13.2. SQLite: Deferred FKs Require Foreign Key Enforcement Enabled

SQLite supports **deferred foreign keys**, with several important caveats:

1. Enable foreign key checking for the **active connection** using `PRAGMA foreign_keys = ON;` **outside a transaction**. Do not rely on environment defaults.
2. Inside `CREATE TABLE`, a `DEFERRABLE INITIALLY DEFERRED` foreign key is allowed to be temporarily violated until `COMMIT` within an explicit transaction.
3. SQLite has no PostgreSQL-equivalent `SET CONSTRAINTS ... DEFERRED/IMMEDIATE` to toggle individual FKs mid-transaction.
4. `PRAGMA defer_foreign_keys = ON;` defers foreign key checks for the **entire transaction**; this setting resets automatically after `COMMIT` or `ROLLBACK`.
5. `RESTRICT` actions can still fail immediately on parent modification/deletion even when the FK is declared deferred.

SQLite example:

```sql
-- Run before BEGIN; toggling foreign_keys inside a transaction
-- does not change enforcement mode.
PRAGMA foreign_keys = ON;

CREATE TABLE lesson99_sqlite_parent (
    parent_id INTEGER PRIMARY KEY
);

CREATE TABLE lesson99_sqlite_child (
    child_id INTEGER PRIMARY KEY,
    parent_id INTEGER NOT NULL,
    FOREIGN KEY (parent_id)
        REFERENCES lesson99_sqlite_parent(parent_id)
        DEFERRABLE INITIALLY DEFERRED
);

BEGIN;

INSERT INTO lesson99_sqlite_child (child_id, parent_id)
VALUES (1, 500);

INSERT INTO lesson99_sqlite_parent (parent_id)
VALUES (500);

COMMIT;
```

An important error-handling difference: when SQLite's `COMMIT` fails because a deferred FK is still violated, **the transaction may remain open** so you can fix the data and retry `COMMIT`. In PostgreSQL, a `COMMIT` failing due to a constraint normally aborts/rolls back the transaction. Never write generic cross-DBMS transaction error-handling code without accounting for this rule.

**Do not confuse SQLite's `BEGIN DEFERRED` with deferred constraints.** `BEGIN DEFERRED` controls **when read/write locks are acquired for the transaction**, not constraint deferral.

### 13.3. MySQL/MariaDB: No PostgreSQL-Style Transaction-Deferred FKs

In MySQL/MariaDB, standard foreign keys must be satisfied as changes are processed. Inserting a child row referencing a nonexistent parent fails immediately; there is no `SET CONSTRAINTS ... DEFERRED` syntax to insert the parent later in the same transaction like in PostgreSQL.

You may sometimes encounter:

```sql
-- MySQL: this toggles foreign key checking on/off,
-- it is NOT a deferred constraint.
SET FOREIGN_KEY_CHECKS = 0;
```

This statement **disables foreign key checking within its scope**, rather than "deferring until commit and then verifying validity." When `FOREIGN_KEY_CHECKS` is turned back on, MySQL does not retroactively scan all rows inserted while it was off. Therefore, do not use it as a routine substitute for deferred constraints.

When importing data, order inserts parent-before-child; if disabling checks is genuinely unavoidable in a controlled migration, follow up with explicit verification and remediation queries.

### 13.4. SQL Server: No Equivalent DEFERRABLE Mechanism

SQL Server supports `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and `CHECK`, yet does not support PostgreSQL-style `DEFERRABLE INITIALLY DEFERRED` for FKs or unique constraints.

In T-SQL, `NOCHECK` can be used to **disable checking** of a constraint during administrative data operations. However, a disabled or untrusted constraint is **not** a deferred constraint that auto-verifies at `COMMIT`. Using `NOCHECK` can allow invalid data in and prevent the query optimizer from trusting the constraint.

For multi-row updates needing key or uniqueness swaps, design operation ordering, safe temporary values, or alternative modeling rather than expecting `SET CONSTRAINTS`.

## 14. Deferring a Constraint Is Not Disabling It

Three behaviors are often confused:

| Behavior | Is the Constraint Still Enforced? | When Are Violations Detected? | Risk |
|---|---|---|---|
| **Immediate** | Yes | During / at the end of the SQL statement, depending on type | Rejects operations with violating intermediate states early |
| **Deferred** | Yes | At transaction end or when forced earlier | Errors may surface at `COMMIT` and roll back the work |
| **Disabled / bypass checks** | Not enforced normally while disabled | May not be detected automatically | Invalid data can persist even after the process finishes |

Do not use "disable FK" or "disable constraint" flags as a default workaround for data-loading order. Deferred constraints are a **controlled** option: they still require every integrity rule to hold when the transaction commits.

## 15. When to Choose Immediate vs. Deferred Checking

### Prefer Immediate Checking When

- `INSERT`/`UPDATE` statements can be easily ordered according to key dependencies.
- You want errors caught close to the statement that caused them.
- Operations do not require temporarily violating intermediate states.
- Your DBMS does not support deferring that constraint type.

### Consider Deferred Checking When

- Circular references must be inserted within a single transaction.
- `UNIQUE` values must be swapped across multiple statements while ending in a valid state.
- An import/sync workflow creates temporarily incomplete intermediate states that are resolved before commit.
- A workflow needs a `SET CONSTRAINTS ... IMMEDIATE` checkpoint after several steps before committing.

Even when deferral is available, weigh **maintainability** and **commit-time verification cost**. Long transactions hold locks longer, and debugging becomes harder when an error surfaces only after thousands of statements. Do not treat deferral as a cure-all for every data-ordering problem.

## 16. Common Mistakes

### Mistake 1: Thinking DEFERRABLE Automatically Means DEFERRED

```sql
-- Initial default is still IMMEDIATE.
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
DEFERRABLE
```

If you want deferral by default, declare `DEFERRABLE INITIALLY DEFERRED`. If you only want deferral inside specific transactions, declare `DEFERRABLE INITIALLY IMMEDIATE` and run `SET CONSTRAINTS ... DEFERRED` inside the transaction.

### Mistake 2: Thinking SET CONSTRAINTS ALL DEFERRED Defers CHECK and NOT NULL

In PostgreSQL, `CHECK` and `NOT NULL` remain immediate. Running `SET CONSTRAINTS ALL DEFERRED` will not let `UPDATE price = -10` bypass `CHECK (price >= 0)`.

### Mistake 3: Forgetting to Open an Explicit Transaction

If a client runs statements in auto-commit mode and you insert a child before its parent, the transaction commits immediately after the first `INSERT`. The deferred constraint is checked at that implicit commit and fails. Keep related steps inside **one explicit transaction**.

### Mistake 4: Failing to Handle Errors at COMMIT

Applications that only wrap `INSERT` in `try/catch` while ignoring `COMMIT` can miss where deferred constraints actually report violations. Design exception handling and rollback logic according to your DBMS and driver behavior.

### Mistake 5: Using ON DELETE RESTRICT and Expecting SET CONSTRAINTS to Defer It

In PostgreSQL, `RESTRICT` is an immediate blocking action and cannot be deferred like `NO ACTION`. Distinguish **referential actions** from **check deferrability**.

### Mistake 6: Treating Toggle Flags as Equivalent to Deferred Constraints

MySQL's `SET FOREIGN_KEY_CHECKS = 0` or SQL Server's `NOCHECK` is not equivalent to a deferred constraint: neither guarantees verification at transaction end like PostgreSQL's `DEFERRABLE`.

### Mistake 7: Reordering Transaction Statements While Forgetting Other Key Dependencies

Even when one FK is deferred, other constraints such as `NOT NULL`, `CHECK`, or non-deferrable unique constraints can still cause a statement to fail. Account for **all relevant constraints**, not just the one you just altered.

## 17. Practice Exercises with Solutions

### Exercise 1. Distinguishing DEFERRABLE and INITIALLY

Given the constraint:

```sql
CONSTRAINT lesson99_fk
    FOREIGN KEY (parent_id)
    REFERENCES parent_table(parent_id)
    DEFERRABLE INITIALLY IMMEDIATE
```

Questions:

1. Can it be switched to `DEFERRED` inside a transaction?
2. If `SET CONSTRAINTS` is not run, when is the constraint checked?
3. After a transaction switches it to `DEFERRED` and commits, what mode does the next transaction start in?

**Answers:** (1) Yes. (2) Immediately by default. (3) The new transaction starts in `IMMEDIATE` again as declared.

### Exercise 2. Predicting the Outcome of a Transaction

Table `lesson99_orders_deferred` has a `DEFERRABLE INITIALLY DEFERRED` FK to `lesson99_customers_deferred`. Assuming both tables are empty, run:

```sql
BEGIN;

INSERT INTO lesson99_orders_deferred (order_id, customer_id)
VALUES (10, 777);

INSERT INTO lesson99_customers_deferred (customer_id, customer_name)
VALUES (777, 'Customer C');

COMMIT;
```

**Answer:** The transaction commits successfully because by the final check point, customer `777` exists. If the customer insert were omitted, `COMMIT` would fail.

### Exercise 3. Recognizing PostgreSQL Limits

In PostgreSQL, which of the following constraints **cannot** be declared `DEFERRABLE`?

- A. `FOREIGN KEY`
- B. `UNIQUE`
- C. `CHECK`
- D. `EXCLUDE`

**Answer:** C. `CHECK` does not support deferrability in PostgreSQL. `NOT NULL` does not support it either.

### Exercise 4. Fixing a Seat-Swap Error

You need to swap two seat codes across two `UPDATE` statements. Each seat must remain unique. What approach works in PostgreSQL if you want to execute it in two steps within one transaction?

**Suggested answer:** declare `UNIQUE (seat_code) DEFERRABLE INITIALLY DEFERRED`, then run both `UPDATE`s inside a single `BEGIN ... COMMIT` as in Section 7. If the constraint is `INITIALLY IMMEDIATE` and `DEFERRABLE`, switch it to `DEFERRED` before updating.

### Exercise 5. Tracing an Error from SET CONSTRAINTS IMMEDIATE

```sql
BEGIN;

SET CONSTRAINTS lesson99_orders_switchable_fk DEFERRED;

INSERT INTO lesson99_orders_switchable (order_id, customer_id)
VALUES (20, 9999);

SET CONSTRAINTS lesson99_orders_switchable_fk IMMEDIATE;
```

Assume customer `9999` does not exist. **Where does the error occur?**

**Answer:** The `INSERT` succeeds because the constraint is deferred; the error occurs at `SET CONSTRAINTS ... IMMEDIATE` because PostgreSQL immediately checks all pending changes. If testing this, run `ROLLBACK;` after the error.

### Exercise 6. Comparing DBMSs

Classify each statement as true or false:

1. SQLite requires verifying the connection's FK enforcement setting before relying on FK constraints.
2. MySQL `FOREIGN_KEY_CHECKS = 0` is equivalent to `DEFERRABLE INITIALLY DEFERRED`.
3. SQLite's `BEGIN DEFERRED` definitely makes all FKs deferred.
4. PostgreSQL can defer a `PRIMARY KEY` declared `DEFERRABLE`.
5. SQL Server supports PostgreSQL's `SET CONSTRAINTS ALL DEFERRED` verbatim.

**Answers:** (1) True; (2) False; (3) False; (4) True; (5) False.

### Exercise 7. Choosing a Solution for a Real Scenario

An HR import system has two tables: `departments` requires a department head existing in `employees`, and `employees` requires a department existing in `departments`. The application must create a new department and its department head in **one transaction**.

**Hint:** Review the mandatory relationship design. If the circular reference is a genuine requirement and your DBMS supports it, use `DEFERRABLE INITIALLY DEFERRED` FKs to insert both records and commit once the final state is valid. If your DBMS does not support it, adjust the model or ingestion workflow so each step is valid—such as assigning the department head after creating the base records via an explicitly designed nullable relationship.

## 18. Summary

- **IMMEDIATE** checks constraints at statement execution per DBMS rules; **DEFERRED** allows checking later, typically at `COMMIT`.
- **`DEFERRABLE` is the ability to be deferred**, while **`INITIALLY IMMEDIATE/DEFERRED` sets the starting mode of each transaction**.
- In **PostgreSQL**, `FOREIGN KEY`, `UNIQUE`, `PRIMARY KEY`, and `EXCLUDE` can be deferred; `CHECK` and `NOT NULL` cannot.
- **`SET CONSTRAINTS`** changes check timing within the current transaction; switching back to `IMMEDIATE` also forces verification of any deferred violations.
- **Deferring is not bypassing:** a violation remaining at transaction end still causes `COMMIT` to fail.
- **DBMSs differ:** Oracle supports deferrable constraints; SQLite supports deferred FKs (remember `PRAGMA foreign_keys`); MySQL/MariaDB and SQL Server lack PostgreSQL-style deferred FK/unique mechanisms.
- **Toggling constraint checks off/on** is not a safe substitute for deferral; understand its impact on data integrity.
- When applications use deferred constraints, **catch and handle errors at `COMMIT`**, and verify transaction boundaries and all remaining constraints.

Whenever you see a workflow that "inserts related child data first and fills in parent data later," ask three questions: **Does the DBMS support deferring this constraint type; is the constraint declared `DEFERRABLE`; and are all steps inside the same transaction so the final state is valid before `COMMIT`?** Answering those three questions leads to the right solution instead of disabling data protection mechanisms.

## References

- [PostgreSQL — SET CONSTRAINTS](https://www.postgresql.org/docs/current/sql-set-constraints.html): `IMMEDIATE`/`DEFERRED` modes, how to switch them, and check timing.
- [PostgreSQL — CREATE TABLE](https://www.postgresql.org/docs/current/sql-createtable.html): constraint types supporting `DEFERRABLE` and `ON CONFLICT` limitations.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): foreign keys, `NO ACTION`, `RESTRICT`, and referential actions.
- [SQLite — Foreign Key Support](https://www.sqlite.org/foreignkeys.html): immediate/deferred foreign keys, `RESTRICT`, and `COMMIT` handling.
- [SQLite — PRAGMA statements](https://www.sqlite.org/pragma.html): `foreign_keys` and `defer_foreign_keys`.
- [Oracle Database — Constraint Syntax](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/constraint.html): `DEFERRABLE`, `INITIALLY`, and constraint states.
