# Constraint Check Timing and DBMS-Specific Limitations

Suppose a training management system has two tables: `departments` and `employees`. Every employee must belong to an existing department. The development team needs to import a new batch of data, yet the input file lists **employees before listing departments**.

If the database checks the foreign key immediately upon inserting an employee, the first command will fail. If the DBMS supports **deferring** checks until the end of the transaction, the application can insert employees first, insert departments second, and commit the transaction once all relationships are valid.

This is why knowing **which constraints exist** is still not enough. You also need to know **when constraints are checked**, **who controls that timing**, and **whether the DBMS in use supports the corresponding mechanism**.

This lesson belongs to the **Integrity Constraints** section of database fundamentals. Its content connects table design, primary/foreign keys, `CHECK`, and `UNIQUE` with SQL, transactions, concurrent access, data migrations, and operating across multiple DBMSs such as PostgreSQL, MySQL, SQLite, and SQL Server.

## 1. Learning Objectives

After this lesson, you can:

- Explain the difference between **immediate checking** and **deferred checking**.
- Distinguish check timing during **individual operation execution**, **SQL statement completion**, and **transaction confirmation via `COMMIT`**.
- Identify which constraint types can be deferred in PostgreSQL and critical limitations in MySQL, SQLite, and SQL Server.
- Understand why a succeeding `INSERT` does not guarantee a transaction with deferred constraints will `COMMIT` successfully.
- Design ingestion workflows, swapping unique values, and adding constraints to tables with legacy data.
- Handle integrity errors safely when multiple transactions run concurrently.

## 2. Review: What Do Integrity Constraints Protect?

An **integrity constraint** is a rule used by a database management system to reject or restrict changes that cause data to violate declared conditions.

| Constraint | Rule Typically Protected | Example |
|---|---|---|
| `PRIMARY KEY` | Each row has a unique identifier and key components are non-`NULL`. | Every student has a distinct `student_id`. |
| `UNIQUE` | No duplicate values or value combinations per DBMS comparison and `NULL` semantics. | Course code `course_code` must be unique. |
| `NOT NULL` | Attribute must have a value. | `employees.full_name` must not be missing. |
| `FOREIGN KEY` | Referenced value must have a valid relationship with a referenced key, per FK rules. | `employees.department_id` points to an existing department. |
| `CHECK` | Value/row must satisfy the declared validation expression. | `quantity > 0` or `price >= 0`. |

Example of a products table:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);
```

Here the DBMS prevents duplicate product codes, missing prices, and negative prices. However, the SQL above **does not tell the whole story about check timing**. When multiple update steps occur, the question is: does the system allow a **temporarily invalid state inside a transaction** while still ensuring the final state is valid?

Furthermore, constraints have limited scope. For instance, `CHECK (stock >= 0)` prevents storing negative stock, yet does not fully define ordering, reservation, payment, and refund workflows. Rules spanning multiple tables, points in time, or services require additional design.

## 3. Three Check Timings That Are Easily Confused

During transaction execution, distinguish at least three points:

1. **During statement execution:** the DBMS is processing specific rows or changes. Some checks occur immediately as the DBMS processes a row.
2. **At statement completion:** some DBMSs evaluate conditions once the state after the whole statement is determined.
3. **At transaction end:** deferrable constraints can wait until `COMMIT`; if invalid, the transaction is not confirmed.

```mermaid
sequenceDiagram
    participant App as Application
    participant DB as DBMS
    App->>DB: BEGIN
    App->>DB: First INSERT / UPDATE
    Note over DB: Immediate checks can occur here
    App->>DB: Second INSERT / UPDATE
    App->>DB: COMMIT
    Note over DB: Check deferred constraints
    alt All conditions valid
        DB-->>App: COMMIT succeeds
    else Violations remain
        DB-->>App: Error, transaction is not committed
    end
```

**Do not equate "immediate" with one identical check point across all DBMSs.** Under standard SQL semantics, many immediate checks are described at statement boundaries; yet engines may check earlier while processing rows. For example, PostgreSQL checks some **non-deferrable** `UNIQUE` constraints during row insertion or update rather than always waiting until statement end.

### 3.1. Immediate Checking

A constraint in **immediate** mode does not allow the application to complete a violating statement or operation under the semantics applied by the DBMS.

Imagine:

```text
BEGIN
  Insert employee referencing department_id = 10
  Insert department department_id = 10
COMMIT
```

If the foreign key is checked immediately on inserting the employee, the first command is rejected because department 10 does not yet exist. The DBMS **does not look ahead** to see that the next command will add that department.

The simplest way to avoid the error is **inserting the parent record before the child record**, if the workflow allows. When processing order cannot be changed or circular references exist, other mechanisms must be considered.

### 3.2. Deferred Checking

Some DBMSs allow declaring certain constraints as **deferrable**. When set to **deferred** mode, the constraint does not have to hold at every intermediate step, yet must hold at transaction confirmation time.

Example:

```text
BEGIN
  Defer FK check per DBMS mechanism
  Insert employee referencing department 10 (does not exist yet)
  Insert department 10
COMMIT -> valid because department 10 now exists
```

This **does not mean deleting the constraint or allowing bad data permanently**. The constraint remains active: it is merely checked at a later point.

If you forget to insert the department, `COMMIT` fails. A transaction can also fail at an intermediate step due to **non-deferrable** constraints, data-type errors, missing privileges, or conflicts with another transaction.

### 3.3. Deferrability vs. Current Deferred State Are Two Different Things

Important keywords in supporting DBMSs:

| Declaration or Command | Meaning |
|---|---|
| `NOT DEFERRABLE` | Constraint cannot be switched to deferred checking. |
| `DEFERRABLE INITIALLY IMMEDIATE` | Deferrable, but starts in immediate checking mode at transaction start. |
| `DEFERRABLE INITIALLY DEFERRED` | Deferrable and checked at transaction end by default. |
| `SET CONSTRAINTS ... DEFERRED` | Switches a deferrable constraint to deferred mode within the transaction, if supported by the DBMS. |
| `SET CONSTRAINTS ... IMMEDIATE` | Switches back to immediate mode; some DBMSs immediately check pending changes. |

Key takeaway: **declaring `DEFERRABLE` only creates the capability to defer**. Not every deferrable constraint is actually deferred in every transaction.

## 4. PostgreSQL Example: Deferring a Foreign Key Until COMMIT

PostgreSQL is a useful example because it directly supports `DEFERRABLE` syntax for several constraint types.

### 4.1. Declaring Tables and Constraints

```sql
-- PostgreSQL
CREATE TABLE departments (
    department_id BIGINT PRIMARY KEY,
    department_name TEXT NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
        DEFERRABLE INITIALLY IMMEDIATE
);
```

Constraint `fk_employee_department` is a **deferrable foreign key**, yet still defaults to **immediate**.

If you execute the transaction:

```sql
BEGIN;

INSERT INTO employees(employee_id, full_name, department_id)
VALUES (101, 'Mai Anh', 10);

INSERT INTO departments(department_id, department_name)
VALUES (10, 'Khoa Công nghệ thông tin');

COMMIT;
```

The first `INSERT` **is rejected** assuming department 10 does not yet exist. Wrapping statements in `BEGIN` and `COMMIT` does not automatically defer checks.

### 4.2. Enabling Deferred Checking for the Constraint

```sql
-- PostgreSQL: example run on initial data lacking IDs 10 and 101.
BEGIN;

SET CONSTRAINTS fk_employee_department DEFERRED;

INSERT INTO employees(employee_id, full_name, department_id)
VALUES (101, 'Mai Anh', 10);

INSERT INTO departments(department_id, department_name)
VALUES (10, 'Khoa Công nghệ thông tin');

COMMIT;
```

Expected result: the transaction can `COMMIT`, because by the final check time department `10` exists.

Step-by-step explanation:

1. `BEGIN` opens the transaction.
2. `SET CONSTRAINTS ... DEFERRED` switches the **already-deferrable constraint** to deferred mode for the current transaction.
3. Inserting the employee temporarily creates an unsatisfied reference.
4. Inserting the department makes the reference valid.
5. At `COMMIT`, the DBMS validates pending conditions and accepts the transaction only if no violations remain.

If you omit the department insert while keeping the remaining steps, `COMMIT` fails with a foreign key violation. **An `INSERT` returning success inside a transaction does not mean that data is durably committed.**

### 4.3. Switching Back to IMMEDIATE to Catch Errors Early

PostgreSQL allows switching check mode from `DEFERRED` back to `IMMEDIATE` mid-transaction. Pending changes are evaluated at the moment of the switch; if violations exist, the mode-switch command fails and the mode stays unchanged.

```sql
-- PostgreSQL: standalone snippet illustrating the semantics.
BEGIN;
SET CONSTRAINTS fk_employee_department DEFERRED;

INSERT INTO employees(employee_id, full_name, department_id)
VALUES (102, 'Quốc Bình', 9999);

-- If department 9999 does not exist, the statement below fails:
SET CONSTRAINTS fk_employee_department IMMEDIATE;

-- After an error, handle the transaction according to DBMS state.
ROLLBACK;
```

This technique can be helpful when an application wants to catch errors at a **deliberate checkpoint before `COMMIT`**, though it does not replace handling all errors at `COMMIT` or other constraints.

### 4.4. No Need to Defer If Write Order Is Appropriate

With the same data, the simpler approach is usually:

```sql
BEGIN;

INSERT INTO departments(department_id, department_name)
VALUES (10, 'Khoa Công nghệ thông tin');

INSERT INTO employees(employee_id, full_name, department_id)
VALUES (101, 'Mai Anh', 10);

COMMIT;
```

**Parent-first, child-second** order avoids creating invalid referential states in the first place. Prefer this approach when ingestion pipelines and architecture permit. **Deferring constraints is a tool for specific needs, not a default requirement for every foreign key.**

## 5. PostgreSQL Example: Swapping Two UNIQUE Values

A seating application has a `seat_assignments` table where each user holds one seat and each seat is assigned to at most one user.

### 5.1. Creating a Deferrable Unique Key

```sql
-- PostgreSQL
CREATE TABLE seat_assignments (
    user_id BIGINT PRIMARY KEY,
    seat_no INTEGER NOT NULL,
    CONSTRAINT uq_seat_no UNIQUE (seat_no)
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO seat_assignments(user_id, seat_no)
VALUES (1, 101), (2, 102);
```

Initial state:

| user_id | seat_no |
|---:|---:|
| 1 | 101 |
| 2 | 102 |

Requirement: **swap the two users**, moving user `1` to seat `102` and user `2` to seat `101`.

If user 1 is updated before freeing seat 102, an immediately checked `UNIQUE` constraint blocks the first statement because seat 102 still belongs to user 2.

### 5.2. Deferring UNIQUE Within a Transaction

```sql
-- PostgreSQL
BEGIN;
SET CONSTRAINTS uq_seat_no DEFERRED;

UPDATE seat_assignments
SET seat_no = 102
WHERE user_id = 1;

UPDATE seat_assignments
SET seat_no = 101
WHERE user_id = 2;

COMMIT;
```

Between the two statements, transaction-scoped data **temporarily duplicates seat 102**. Yet at `COMMIT`, the final state is:

| user_id | seat_no |
|---:|---:|
| 1 | 102 |
| 2 | 101 |

The transaction succeeds because `UNIQUE` is satisfied at check time.

**Limitation:** this relies on the DBMS permitting `UNIQUE DEFERRABLE`. Do not copy the exact SQL to MySQL, SQLite, or SQL Server assuming equivalent support.

### 5.3. Why Not Use DEFERRABLE for Every UNIQUE?

Deferred constraints carry trade-offs in error handling, optimization, and compatibility with other features. For example, in PostgreSQL, **a unique constraint declared deferrable cannot serve as an arbiter for `INSERT ... ON CONFLICT DO UPDATE`** under that upsert mechanism.

For account codes, SKUs, or normally updated keys, a non-deferrable `UNIQUE` is often preferable. If values must be swapped without deferrable constraints, design another workflow—such as a safely managed temporary value or altering how identifiers are modeled—and carefully test constraints at every step.

## 6. Constraints That Are Not Always Deferrable

### 6.1. Do Not Extrapolate FOREIGN KEY Deferrability to CHECK and NOT NULL

In **PostgreSQL**, constraint types that can be declared `DEFERRABLE` are **`UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and `EXCLUDE`**. **`NOT NULL` and `CHECK` do not support the same deferral mechanism**: they are checked immediately when rows are inserted or updated rather than queued until `COMMIT`.

Example:

```sql
-- PostgreSQL: CHECK and NOT NULL are checked immediately.
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);
```

You cannot expect:

```text
BEGIN
  UPDATE inventory SET available = -5 ...
  UPDATE inventory SET available = 0 ...
COMMIT
```

to succeed merely because the final state is non-negative. The first statement violates `CHECK` and is rejected immediately per PostgreSQL behavior.

Within a single transaction, you can instead **compute in the application and write the valid final value**, or use a single update statement that avoids invalid intermediate values.

### 6.2. CHECK Encountering NULL: UNKNOWN Is Not FALSE

Consider:

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

If `quantity` is `NULL`, the expression `quantity > 0` yields logical `UNKNOWN`. Under standard SQL `CHECK` semantics, the constraint **does not reject a value merely for `UNKNOWN`**; it rejects when the expression is `FALSE`.

If `quantity` is mandatory data, add `NOT NULL`:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Thus **when a check runs** and **what counts as a violation** are two separate questions. Deferring or not deferring cannot fix a constraint written with wrong business logic.

### 6.3. NULL, Collation, and Uniqueness Vary by DBMS

A `UNIQUE` column can often accept **multiple `NULL` values** across many DBMSs, though the number of allowed `NULL`s and available options differ by product. For instance:

- PostgreSQL by default treats `NULL`s as distinct for many unique constraints; in supporting versions, `UNIQUE NULLS NOT DISTINCT` can be chosen.
- MySQL and SQLite commonly allow multiple `NULL`s in a `UNIQUE` column.
- SQL Server has different semantics from many systems when a `UNIQUE` column allows `NULL`; filtered indexes are sometimes needed to achieve desired rules.

Besides `NULL`, **collation** affects whether two strings like `Hoa` and `hoa` are treated as duplicates. Uniqueness depends not only on check timing, but also on **how "equality" is defined**.

## 7. FOREIGN KEY, ON DELETE, and Check Timing

### 7.1. NO ACTION and RESTRICT Are Not Always Identical

In foreign key definitions, common `ON DELETE`/`ON UPDATE` actions include:

| Action | Idea |
|---|---|
| `NO ACTION` | Does not automatically alter related rows; if references are invalid at check time, the operation/transaction must fail. |
| `RESTRICT` | Blocks operations that break a valid reference at the timing enforced by the DBMS; in some DBMSs this mechanism cannot be deferred. |
| `CASCADE` | When the parent record is modified/deleted per configured action, related child records are updated/deleted accordingly. |
| `SET NULL` | Sets the child table's foreign key to `NULL` if the column and other constraints allow. |
| `SET DEFAULT` | Sets an appropriate default value if supported by the DBMS and the new value satisfies the foreign key. |

In **PostgreSQL**, `NO ACTION` can be deferred if the foreign key is declared deferrable and placed in deferred mode; `RESTRICT` is not deferred in that way. In **MySQL InnoDB**, `NO ACTION` is effectively handled immediately like `RESTRICT` because deferred foreign key checks are not supported.

Therefore, never assume these two action names behave identically on every product. Verify **both the referential action type and FK deferrability**.

### 7.2. NULL References in FOREIGN KEY

For a single-column foreign key, if the referencing column allows `NULL`, a row holding `NULL` normally **is not required to match a parent row**.

```sql
CREATE TABLE tickets (
    ticket_id BIGINT PRIMARY KEY,
    assigned_employee_id BIGINT NULL,
    FOREIGN KEY (assigned_employee_id)
        REFERENCES employees(employee_id)
);
```

An unassigned ticket can have `assigned_employee_id = NULL`. If business rules require tickets to always have an assignee, add `NOT NULL` or use an appropriate status model.

Composite foreign keys have additional rules for `NULL` components (such as `MATCH SIMPLE` or variants); **support levels vary by DBMS**. Do not extrapolate from a single-column example to all multi-column foreign keys.

## 8. Comparing Limitations Across Database Systems

There is no uniform set of `DEFERRABLE` capabilities across all SQL DBMSs. The table below focuses on critical behavior when selecting an implementation approach; examples should be verified against **actual version, storage engine, and configuration**.

| DBMS | Defer FOREIGN KEY Checks Until COMMIT? | Defer UNIQUE/PK? | Points to Note |
|---|---|---|---|
| **PostgreSQL** | Yes, when FK is declared `DEFERRABLE` and in the right mode. | Yes, with deferrable `UNIQUE`/`PRIMARY KEY`. | `CHECK`, `NOT NULL` are non-deferrable; `SET CONSTRAINTS` switches mode within a transaction. |
| **MySQL (InnoDB)** | Does not support SQL-standard deferred FKs. | Does not support equivalent `UNIQUE/PK DEFERRABLE`. | FKs are checked immediately; `CHECK` is actually enforced starting in MySQL 8.0.16+. |
| **SQLite** | Yes, if FK checking is enabled and the FK is declared deferred or uses appropriate deferral controls. | Does not support PostgreSQL-equivalent `UNIQUE/PK DEFERRABLE`. | `PRAGMA foreign_keys` is per-connection; timing of enabling the pragma is critical. |
| **SQL Server** | No SQL-standard `DEFERRABLE INITIALLY DEFERRED` mechanism. | No equivalent `UNIQUE/PK DEFERRABLE`. | Has enable/disable and constraint-trust states; these are **not** deferral to COMMIT. |

### 8.1. PostgreSQL: Inspecting Deferrability from the Catalog

After creating a table, metadata can be inspected:

```sql
-- PostgreSQL: example with the employees table created above.
SELECT conname,
       contype,
       condeferrable,
       condeferred,
       convalidated
FROM pg_constraint
WHERE conrelid = 'employees'::regclass
ORDER BY conname;
```

Important columns:

- `condeferrable`: whether the constraint **can** be deferred.
- `condeferred`: whether the **initial** mode is set to deferred; does not reflect the live mode of arbitrary active transactions.
- `convalidated`: whether the constraint has been **validated against existing data**.
- `contype`: constraint type, with codes depending on the catalog and version.

Do not rely solely on constraint names or assume every FK in PostgreSQL is deferrable. **Deferrability must be declared when creating the constraint**, or altered via DBMS-supported `ALTER TABLE` syntax if needed.

### 8.2. MySQL (InnoDB): Toggling FK Checks Is Not Deferral

In MySQL InnoDB, standard foreign keys are checked during data modification and have no standard `SET CONSTRAINTS ... DEFERRED` mode.

MySQL has a `foreign_key_checks` variable to enable or disable foreign key checking in certain administrative contexts. **Disabling checks is not equivalent to deferring until `COMMIT`**:

- Invalid data can be written while checks are disabled.
- **Re-enabling checks does not automatically scan and validate data inserted while checks were off.**
- As a result, FK-violating rows can remain afterward.

Therefore, disabling checks should not be treated as a normal implementation pattern for business transaction flows. For batch ingestion, prefer **parent-before-child ordering**, staging tables, source validation, and controlled transition workflows.

### 8.3. SQLite: FKs Depend on Per-Connection Configuration

SQLite supports declaring deferrable foreign keys, such as:

```sql
-- SQLite: example declaring a deferred foreign key.
CREATE TABLE team_members (
    member_id INTEGER PRIMARY KEY,
    team_id INTEGER NOT NULL,
    FOREIGN KEY (team_id)
        REFERENCES teams(team_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

The SQL above assumes `teams(team_id)` was already created with a suitable key. **Declaring `DEFERRABLE` alone is not enough** if FK checking is turned off on the active connection.

Before starting a transaction, verify the setting:

```sql
-- SQLite: run outside a transaction.
PRAGMA foreign_keys = ON;
PRAGMA foreign_keys;
```

SQLite applies `PRAGMA foreign_keys` per connection; the default value can vary by build/configuration. Attempting to change this setting inside an open transaction **does not take effect as expected**, so enable it properly before opening a transaction and verify the returned value.

SQLite also provides `PRAGMA defer_foreign_keys` in supporting versions to defer FK checks within the scope of one transaction. This **does not make `UNIQUE` or `CHECK` deferred**. Additionally, `RESTRICT` actions can trigger errors immediately when modifying related rows, even in certain cases where the FK is declared deferred.

When auditing existing data, `PRAGMA foreign_key_check` can detect FK violations; understand its output and confirm the connection is checking the intended database file.

### 8.4. SQL Server: Disable/Untrusted Differs from Deferral

SQL Server supports many constraint types and can enable/disable or change checking status on certain constraints. During administrative operations, a constraint can become **untrusted** if legacy data has not been validated as SQL Server requires.

Key distinction:

- **Deferred check:** permits invalid intermediate states while still requiring validity before transaction confirmation.
- **Disabling or skipping validation of old data:** can leave violating data in place and fail to re-verify automatically when re-enabled under certain modes.

These are two completely different policies and should not be substituted for one another merely because "neither raises an error immediately".

## 9. Adding Constraints to Tables with Existing Data: Checking Present vs. Future

Another operational question is: **when adding a constraint to a table holding millions of records, does the DBMS check all historical data immediately?**

Consider an `invoices` table holding invoices from past years. The team wants to add a non-negative total rule:

```sql
-- Standard example; assumes table invoices and total_amount already exist.
ALTER TABLE invoices
ADD CONSTRAINT chk_invoice_total_nonnegative
CHECK (total_amount >= 0);
```

Depending on the DBMS, adding the constraint may require **scanning existing data**, holding certain locks, and failing if negative invoices exist. Runtime and online capability depend on DBMS, constraint type, table size, and version.

### 9.1. PostgreSQL: NOT VALID and VALIDATE CONSTRAINT

For certain constraint types like **`CHECK` and `FOREIGN KEY`**, PostgreSQL supports adding the constraint as **`NOT VALID`**, and then validating old data in a separate step:

```sql
-- PostgreSQL: illustrated on an existing invoices table.
ALTER TABLE invoices
ADD CONSTRAINT chk_invoice_total_nonnegative
CHECK (total_amount >= 0) NOT VALID;

-- After auditing and fixing invalid legacy rows:
ALTER TABLE invoices
VALIDATE CONSTRAINT chk_invoice_total_nonnegative;
```

Meaning:

1. `ADD ... NOT VALID` does not perform an immediate validation scan of all old rows like the standard addition.
2. **Newly added or updated rows afterward still must obey the constraint**, under PostgreSQL's supported semantics; this is not "disabling all checks".
3. `VALIDATE CONSTRAINT` checks old data, and fails if violating rows remain.
4. Once validation succeeds, constraint metadata is marked as checked across existing data.

**This is not `DEFERRABLE` mode.** `NOT VALID` concerns **whether existing data is checked when deploying the constraint**; `DEFERRED` concerns **check timing inside a transaction**. They are completely different concepts.

Important note: you cannot blindly apply `NOT VALID` directly to all forms of `PRIMARY KEY` and `UNIQUE` in PostgreSQL. For those constraints, migration strategies may need separate index builds, duplicate checks, and constraint attachment via supported `ALTER TABLE` capabilities.

### 9.2. Safe Constraint-Addition Process

For large tables, a general workflow is:

1. **Audit existing data:** find duplicate rows, missing values, orphaned foreign keys, or out-of-range values.
2. **Define business rules and fixes:** restore parent keys, adjust data, or handle approved exceptions.
3. **Choose DBMS deployment strategy:** direct constraint creation, `NOT VALID` rollout, pre-built indexes, or batched migrations where technology allows.
4. **Stop new bad data:** ensure active write paths obey the rule, avoiding fixing old data while new errors keep arriving.
5. **Validate historical data:** run verification and measure impact on live user traffic.
6. **Post-deployment checks:** constraint metadata status, query plans, application errors, latency, and rollback readiness.

Creating or validating constraints can cause table locks, I/O, and CPU overhead. **Never run a migration on millions of rows during peak hours just because the SQL statement looks short.**

## 10. How Does Check Timing Affect Transactions and Concurrent Access?

### 10.1. Deferring Checks Does Not Avoid Contention

Suppose two transactions both try to insert `sku = 'SP-100'` into a table with `UNIQUE`. Even if the constraint is deferred, both transactions **cannot commit in a state violating uniqueness**.

One transaction will wait, fail at confirmation, or fail earlier, depending on DBMS mechanisms. **Deferred constraints do not guarantee `COMMIT` always succeeds**, nor do they eliminate lock waits, deadlocks, or transaction retry requirements.

In PostgreSQL, SQLSTATE codes such as `23505` (`unique_violation`), `23503` (`foreign_key_violation`), `23514` (`check_violation`), and `23502` (`not_null_violation`) help applications distinguish integrity errors. Other DBMSs have their own error codes; do not treat all errors as a single "duplicate data" case.

### 10.2. Table Constraints Do Not Protect All Multi-Row Rules Alone

Suppose inventory holds 1 unit of a product. Two buyers order simultaneously, each reading stock `1` before updating. A `CHECK (stock >= 0)` does not completely replace an anti-overselling workflow.

One approach in a DBMS with appropriate transactional semantics is a **conditional update**:

```sql
UPDATE products
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;
```

The application must verify `:quantity` is a positive integer, check the **updated row count**, and create the order within the same appropriate transaction scope. If 0 rows are updated, handle it as out-of-stock/product-not-found instead of proceeding to create a confirmed order.

For rules like "total booked seats must not exceed class capacity", DBMSs do not always allow expressing them directly via `CHECK` referencing multiple rows or tables. You may need **alternative data models, atomic updates, locking, triggers, or appropriate transaction isolation levels**.

### 10.3. Application Pre-Checks Can Still Hit Race Conditions

Unsafe pattern if relying solely on application checks:

```text
Application A: SELECT check if sku SP-100 exists -> not yet
Application B: SELECT check if sku SP-100 exists -> not yet
Application A: INSERT sku SP-100
Application B: INSERT sku SP-100
```

If the DBMS has a proper `UNIQUE` constraint on `sku`, at least one operation/transaction will fail or undergo conflict handling per DBMS semantics, protecting uniqueness. **Never replace a DBMS constraint with a pre-check `SELECT`.**

Application checks remain useful for friendly messages; yet the DBMS must enforce critical integrity conditions within its managed data scope.

### 10.4. COMMIT Errors and Double-Processing Risks

When constraints are deferred, an application may see two `INSERT` statements succeed and then receive an error at `COMMIT`. Therefore:

- **Only report business success after the transaction commits successfully.**
- Do not emit "order created" events or irreversible payment confirmations before ensuring required consistency.
- If a network timeout happens right at `COMMIT`, the application may not know whether the transaction completed; design **idempotency keys**, status queries, and safe retry flows.
- If events must accompany data, consider the **transactional outbox** pattern within a transaction-capable DBMS, publishing events after durable writes.

Deferring constraints inside **one DBMS** also does not create ACID transactions across payment gateways, email providers, or multiple independent databases. Each layer's scope and guarantees must be documented clearly.

## 11. Common Conceptual Errors

| Incorrect Claim | Accurate Understanding |
|---|---|
| "With `BEGIN`, all constraints are checked only at `COMMIT`." | Only deferrable constraints currently set to `DEFERRED` follow that deferred checking behavior. |
| "`DEFERRABLE` means currently deferred." | `DEFERRABLE` allows switching; `INITIALLY IMMEDIATE` still begins in immediate checking mode. |
| "If `INSERT` succeeds, the record is definitely valid and durable." | Deferred checks may still run at `COMMIT`, and before commit data is not durably confirmed. |
| "`SET CONSTRAINTS` can defer all `CHECK` and `NOT NULL` constraints." | PostgreSQL does not support deferring those two types; other DBMSs have their own limits. |
| "MySQL can disable `foreign_key_checks`, so it supports deferred FKs." | Disabling checks lets invalid data be stored; re-enabling does not automatically validate legacy data. |
| "`NOT VALID` and `DEFERRABLE` are two ways to write the same feature." | `NOT VALID` governs validating legacy data on constraint rollout; `DEFERRABLE` governs check timing inside a transaction. |
| "`CHECK(quantity > 0)` definitely forbids `NULL`." | `CHECK` can treat `UNKNOWN` as valid; use `NOT NULL` if data is mandatory. |
| "`NO ACTION` and `RESTRICT` always have identical timing." | Differences appear in PostgreSQL, SQLite, and other systems; inspect actual system documentation. |
| "Constraints guarantee integrity across all services." | DBMS constraints primarily protect data within their managed scope, not external systems. |

## 12. Checklist When Designing and Deploying Constraints

Before introducing a constraint into a system, answer in order:

1. **Business definition:** what is the true rule? For example, "SKU unique system-wide" differs from "SKU unique within a warehouse".
2. **Data scope:** does the rule apply to one column, one row, multiple rows, multiple tables, or multiple services?
3. **Constraint type:** use `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, or `CHECK`? Is a combination needed?
4. **Value semantics:** do `NULL`, collation, data types, and units of measure affect the condition?
5. **Check timing:** is it needed immediately per statement, or is there a legitimate business reason to permit temporary intermediate states?
6. **DBMS capability:** does the product/version support deferrable behavior for **that constraint type**? Are there differences by storage engine or connection settings?
7. **Write patterns:** can operation order be arranged to avoid needing deferral? Are transactions and locks needed to prevent race conditions?
8. **Rollout on legacy data:** does it scan millions of rows? Are `NOT VALID`, staged validation, or online migration tools available?
9. **Failure scenarios:** what does the app do if errors happen at `INSERT`, `UPDATE`, `SET CONSTRAINTS`, or `COMMIT`? Does it report success prematurely?
10. **Operations and verification:** have violations, concurrency, latency, rollbacks, and post-upgrade DBMS behaviors been tested?

Good constraint design must be **strict enough to reject invalid states**, yet also have **workflows to modify valid data** without requiring uncontrolled disabling of checks.

## 13. Scenario Self-Check

**Scenario 1 — Child inserted before parent.** PostgreSQL has a `DEFERRABLE INITIALLY IMMEDIATE` foreign key. The application opens a transaction, inserts an employee referencing a nonexistent department, and then inserts the department, without calling `SET CONSTRAINTS`. Does it succeed?

**Hint:** assuming the department does not yet exist, the employee insert fails because the FK is in immediate state. Insert the department first, or switch the deferrable FK to deferred inside the transaction.

**Scenario 2 — Missing parent data.** A transaction defers the FK, inserts an employee referencing department 9000, and never creates department 9000. The `INSERT` command reports success. What happens at `COMMIT`?

**Hint:** `COMMIT` fails due to the remaining foreign key violation; data is not committed.

**Scenario 3 — Swapping seats.** Two users hold seats 101 and 102. Developers want to update the first user to seat 102 first, then the second user to seat 101. What must be checked before relying on `UNIQUE DEFERRABLE`?

**Hint:** does the DBMS support `UNIQUE DEFERRABLE`, was the constraint declared deferrable, did the transaction actually switch it to deferred, and are final changes valid? With MySQL/SQLite/SQL Server a different strategy is needed.

**Scenario 4 — Negative CHECK then corrected.** PostgreSQL has `CHECK (available >= 0)`. Inside a transaction, the application wants to temporarily set `available = -3` and then raise it to `0` before `COMMIT`. Is this allowed?

**Hint:** not under PostgreSQL's CHECK mechanism; the statement writing a negative state is rejected immediately. Design update operations to avoid invalid intermediate values.

**Scenario 5 — MySQL and legacy data.** An administrator turns off `foreign_key_checks` to import child rows without parents, then turns it back on. Can you state with certainty that all FKs in the imported data are valid?

**Hint:** no. Re-enabling does not scan all data inserted while checks were off. Audit references, clean data, and use safe ingestion workflows.

**Scenario 6 — SQLite multiple connections.** Connection A enabled `PRAGMA foreign_keys = ON`. Is Connection B opened later from a pool guaranteed to have FK checking enabled in the same state?

**Hint:** do not assume so. SQLite's FK setting is scoped **per connection**, and must be set/verified at initialization of each connection before starting transactions.

**Scenario 7 — NOT VALID.** PostgreSQL adds `CHECK (total_amount >= 0) NOT VALID` on an invoices table holding legacy data. Are new invoices allowed to record negative totals before running `VALIDATE CONSTRAINT`?

**Hint:** no. The new constraint still applies to new data or updated rows per PostgreSQL rules; `NOT VALID` primarily defers the validation scan over all historical data.

**Scenario 8 — UNIQUE meeting NULL.** An `email` column has `UNIQUE` while allowing `NULL`. Can you conclude with certainty that every DBMS allows at most one `NULL` row?

**Hint:** no. `NULL` rules in unique constraints differ across DBMSs and optional features. Choose `NOT NULL`, `UNIQUE`, and missing-value policies based on business rules.

**Scenario 9 — App confirms success prematurely.** A transaction uses a deferred FK. After `INSERT` succeeds, the application sends a "registered" email and only then runs `COMMIT`, and `COMMIT` fails. Where is the bug?

**Hint:** the external side effect occurred **before the transaction was confirmed**. Reorder steps or design an outbox/idempotency flow, avoiding business success notifications prior to durable data commit.

**Scenario 10 — Switching NO ACTION to RESTRICT.** A team assumes both keywords are always equivalent and replaces `NO ACTION` with `RESTRICT` on a deferrable FK. Can behavior change?

**Hint:** yes, it can. For example, PostgreSQL allows deferring `NO ACTION` checks on eligible FKs, whereas `RESTRICT` does not defer in that way. Consult DBMS documentation and test real parent updates/deletes.

## Summary

**Integrity constraints** determine whether a data state is valid; **constraint check timing** determines when the DBMS must detect and reject invalid states. With immediate constraints, errors can happen during the statement or at statement boundaries depending on constraint type/DBMS. With supported deferred constraints, a transaction can hold temporarily invalid intermediate states yet **must satisfy constraints at confirmation**.

**Deferrable capabilities are not identical across all database systems.** PostgreSQL allows deferring certain keys and referential constraints; MySQL InnoDB does not provide the same mechanism; SQLite supports deferred FKs under proper configuration; SQL Server has constraint-state management mechanisms rather than SQL-standard deferrable syntax.

When designing systems, clearly distinguish **deferring checks within a transaction**, **skipping validation of legacy data during constraint rollout**, and **disabling checks completely**. Alongside keys, `NULL`, transactions, indexes, and concurrency controls, choosing **the right check timing on the right DBMS** is foundational for both protecting data and deploying changes safely.
