# INSERT, UPDATE, DELETE: Declarativity Paired with Data-Mutating Effects

SQL is commonly introduced as a declarative language because the author describes **which data to query or which data state to change**, while the database management system chooses the execution plan. This characteristic is not limited to `SELECT`. `INSERT`, `UPDATE`, and `DELETE` also allow describing changes over sets of records rather than writing manual loops to read and modify row by row.

However, DML (Data Manipulation Language) has an essential nuance: a statement both describes a target dataset and produces observable side effects. An `UPDATE` can change the state of thousands of rows; a `DELETE` can trigger foreign key constraints or triggers; an `INSERT` can create data that alters the results of subsequent queries. Therefore, you need to understand declarative semantics alongside impact scope, transactions, concurrency, and side-effect control.

## 1. DML Remains Declarative

### Describing the Set of Records to Modify

Suppose we need to raise the selling price of products in a category by 5%. We can directly describe the target set of rows to update:

```sql
UPDATE products
SET price = price * 1.05
WHERE category_id = :category_id
  AND active = TRUE;
```

The author specifies the target table, the new-value expression, and the row selection condition. The database decides how to locate matching rows, whether to use an index, in what order to read/write data pages, and which physical plan to execute. We do not write a loop fetching each product, multiplying the price, and saving each row manually.

A conceptually corresponding imperative version might look like:

```text
for each product in products:
    if product.category_id == category_id and product.active:
        product.price = product.price * 1.05
        save(product)
```

The two forms differ substantially in abstraction level. SQL expresses the condition and transformation over a dataset; the engine handles locating rows and performing updates. The imperative form explicitly prescribes iteration, checking, and saving order. Even so, SQL still performs real writes; declarativity does not eliminate side effects.

### Transformations Over Sets

With `INSERT`, we specify rows to add. With `UPDATE`, we specify the row set and new values. With `DELETE`, we specify the row set to remove. Scope can be one row, many rows, or zero rows.

| Statement | Described Intent | Primary Effect |
|---|---|---|
| `INSERT` | Rows and values to place into a table | Creates new rows |
| `UPDATE` | Rows to select and new-value expressions | Modifies existing rows |
| `DELETE` | Rows selected to remove from a table | Deletes rows from table |

One DML statement can affect many rows in a single logical operation. The result does not depend on internal row traversal order, unless specific command or DBMS semantics dictate otherwise. Do not rely on the physical order of rows in a table.

### Declarative Does Not Mean Pure

A pure expression computes results from inputs without altering external state. DML is not pure computation: it mutates database state. `UPDATE` can fire triggers; `DELETE` can cascade; `INSERT` can violate unique constraints; any statement can wait on locks or fail due to concurrency conflicts.

Therefore, treat DML as **a declarative description of a change with side effects**. We benefit from describing target sets and letting the engine optimize execution, while still managing transaction boundaries, write permissions, and downstream consequences.

## 2. INSERT: Describing Rows to Create

### INSERT with a Values List

The basic form of `INSERT` explicitly names the table, columns, and corresponding values:

```sql
INSERT INTO customers (customer_id, full_name, status)
VALUES (:customer_id, :full_name, 'ACTIVE');
```

Naming the column list decouples the statement from physical column ordering in the table. Parameters like `:customer_id` and `:full_name` should be bound via prepared statements; never concatenate user input directly into SQL strings.

One statement can insert multiple rows:

```sql
INSERT INTO product_tags (product_id, tag)
VALUES
  (101, 'featured'),
  (102, 'sale'),
  (103, 'new');
```

This is a multi-row insert statement. Multi-tuple values syntax is widely supported, though exact limits on row counts and parameters depend on the DBMS.

### INSERT ... SELECT

When new data is derived from existing data, use `INSERT ... SELECT`:

```sql
INSERT INTO archived_orders (order_id, customer_id, total_amount, archived_at)
SELECT order_id, customer_id, total_amount, CURRENT_TIMESTAMP
FROM orders
WHERE status = 'COMPLETED'
  AND completed_at < :cutoff_time;
```

This statement describes the set of rows to copy into an archive table. The engine executes the source query and write operation using an appropriate plan. Verify that data types, column counts, and column meanings align on both sides.

If the goal is moving rows from one table to another and deleting the source, wrap both operations in a transaction. Running only the `INSERT` above without deleting the source is a copy; if a move is needed, the workflow must define deletion timing and conditions to avoid losing or duplicating data.

### Default and Generated Values

Some columns have `DEFAULT` values, identity/sequences, or DBMS-generated values. To use defaults, omit those columns from the `INSERT` list or use the `DEFAULT` keyword where supported by the dialect in that context.

```sql
INSERT INTO audit_events (event_type, actor_id)
VALUES ('CUSTOMER_CREATED', :actor_id);
```

Here, omitted columns may receive default values, generated values, or `NULL` depending on the schema. Do not assume omitted columns always receive `NULL`; read the schema and constraint definitions.

### Upsert: Insert New or Handle Key Conflicts

Some business logic requires "insert if absent, update if present". This is commonly called upsert. Syntax differs across DBMSs. PostgreSQL example:

```sql
INSERT INTO customer_preferences (customer_id, language_code)
VALUES (:customer_id, :language_code)
ON CONFLICT (customer_id)
DO UPDATE SET language_code = EXCLUDED.language_code;
```

`ON CONFLICT` here relies on the specified unique constraint/index. Other DBMSs use different syntax, such as `MERGE` or `ON DUPLICATE KEY UPDATE`; do not copy statements verbatim between dialects without verifying semantics.

Upsert does not automatically resolve every business conflict. Specify which fields are overwritten, which are preserved, how stale versions are handled, and whether updates should happen only when source data is newer. Also verify trigger effects and affected row counts.

## 3. UPDATE: Selecting Rows and Describing New Values

### WHERE Defines the Scope of Impact

An `UPDATE` typically has three parts:

1. The table to modify.
2. Assignment expressions for each column.
3. A `WHERE` condition specifying which rows are updated.

Example:

```sql
UPDATE orders
SET status = 'EXPIRED',
    updated_at = CURRENT_TIMESTAMP
WHERE status = 'PENDING'
  AND expires_at < CURRENT_TIMESTAMP;
```

The intent is transitioning expired pending orders to an expired state. The statement does not request updating every row; the filter determines the exact target set. Omitting `WHERE` instructs the DBMS to update every row in the table using the `SET` expressions.

Conditions must reflect business policy, not merely convenient filters. For example, `status = 'PENDING'` prevents overwriting paid or cancelled orders. If rules also depend on record versions, add `version = :expected_version` to avoid overwriting newer changes from another process.

### Updating Based on Current Values

`SET` expressions can reference a row's existing values:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
```

Stock checking and subtraction occur within the same statement. If remaining stock is less than requested quantity, zero rows are updated. The application must check the affected row count to know whether the operation succeeded as intended.

This is usually safer than reading the quantity into the application, computing the new number, and writing it back, because a separate read-compute-write cycle can see inventory altered by another transaction in between. Even so, locking behavior and isolation still depend on the DBMS; understand isolation levels and handle conflicts appropriately.

### UPDATE from Other Data

Some DBMSs support `UPDATE ... FROM` or join syntax inside `UPDATE`; syntax and semantics vary. A more portable expression when appropriate uses a correlated subquery:

```sql
UPDATE products p
SET price = (
    SELECT pr.new_price
    FROM price_updates pr
    WHERE pr.product_id = p.product_id
)
WHERE EXISTS (
    SELECT 1
    FROM price_updates pr
    WHERE pr.product_id = p.product_id
);
```

This example assumes `price_updates` has at most one row per `product_id`. If the subquery returns multiple rows, many DBMSs will error out. If the source can contain multiple prices, the specification must define how to pick one row, such as newest version with a deterministic tie-breaker. Never rely on an arbitrary row.

### NULL Values in UPDATE

Assigning `NULL` is a distinct change with specific meaning:

```sql
UPDATE customers
SET phone_number = NULL
WHERE customer_id = :customer_id;
```

This statement removes the stored phone number from the column (if the schema allows null). It is not the same as assigning an empty string `''`, the string `'NULL'`, or leaving the value unchanged. If the column has `NOT NULL`, the statement can fail. Specifications must distinguish "clearing information", "unknown information", and "user provided no change".

## 4. DELETE: Describing the Set of Rows to Remove

### Conditional DELETE

Example deleting expired login sessions:

```sql
DELETE FROM sessions
WHERE expires_at < CURRENT_TIMESTAMP;
```

`WHERE` identifies the set of rows to delete. Omitting the condition deletes every row in the table. Therefore, delete conditions require extra review, especially when executed on production data or via automated schedules.

### Deletions Involving Foreign Keys

A row may be referenced by another table. On deletion, the DBMS can:

- Reject the operation due to a foreign key violation.
- Delete child rows if the constraint is declared `ON DELETE CASCADE`.
- Set child foreign keys to `NULL` if declared `ON DELETE SET NULL`.
- Apply another behavior per constraint configuration or triggers.

Consequently, `DELETE FROM customers WHERE customer_id = ...` can affect data in other tables. Before using cascades, understand the blast radius and verify retention, auditing, and privacy policies allow it.

### DELETE and Soft Delete

Many systems avoid immediate physical deletion and instead mark records as deleted:

```sql
UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP,
    status = 'DELETED'
WHERE customer_id = :customer_id
  AND deleted_at IS NULL;
```

This is commonly called soft delete. Data stays present for recovery, auditing, or preserving links. However, every read query must know whether to filter `deleted_at IS NULL`. Without consistency, soft-deleted data can leak into reports or subsequent processing.

Soft delete does not automatically satisfy every data-deletion policy. If policies mandate true erasure or anonymization, implement proper deletion/anonymization workflows covering related data, replicas, logs, and retention periods.

### DELETE Differs from TRUNCATE

`DELETE` is DML removing rows conditionally. `TRUNCATE` is a different command, often categorized as DDL or administrative data management depending on the DBMS. `TRUNCATE` typically removes all table data quickly and has distinct rules regarding triggers, identity columns, locks, and rollback capability. Do not replace `DELETE` with `TRUNCATE` merely for speed; verify dialect behavior and exact goals.

## 5. Side Effects and Data Constraints

### Constraints Protect Invariants

Schemas can define rules preventing invalid states:

- `PRIMARY KEY` guarantees unique, non-null primary keys.
- `UNIQUE` restricts duplication across one or more columns.
- `NOT NULL` requires columns to hold values.
- `CHECK` validates row-level conditions.
- `FOREIGN KEY` maintains valid referential relationships.

Example:

```sql
CREATE TABLE inventory (
  product_id BIGINT PRIMARY KEY,
  available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0)
);
```

With this constraint in place, an `UPDATE` driving available stock negative is rejected. Constraints provide data-layer protection applying across all applications writing to the table. Do not rely solely on UI or service-layer checks, since other write paths can bypass them.

### Triggers and Indirect Changes

Triggers can fire when `INSERT`, `UPDATE`, or `DELETE` occurs—for example, logging audit history, updating summary tables, or enforcing policies. Consequently, the row count directly affected by a statement does not necessarily equal the total rows or side effects produced across the database.

Triggers can help enforce database-level invariants, yet they also obscure DML behavior if logic is scattered. Document which triggers exist, whether they mutate other tables, which functions they call, and whether they extend lock duration.

Do not use triggers to silently perform external side effects unmanaged by transactions, such as sending emails directly. If the transaction rolls back after the email is sent, the system ends up in an inconsistent state. The transactional outbox pattern is usually safer: write the event to an outbox table within the same transaction, then after commit a worker reads and dispatches messages with retry/idempotency handling.

### RETURNING or OUTPUT to Observe Changed Rows

Some DBMSs support returning data from newly modified rows:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING'
RETURNING order_id, status, updated_at;
```

`RETURNING` is supported in DBMSs like PostgreSQL; SQL Server uses its own `OUTPUT` syntax. Check your dialect before using it. Returned rows let the application see which rows actually changed and obtain post-update values without a separate re-query step.

In DBMSs lacking this syntax, inspect affected row counts or query inside the same transaction as needed. Note that affected row count and rows whose values actually changed can differ by DBMS and configuration.

## 6. Transactions: Grouping Changes Into a Single Unit

### Why Transactions Are Needed

Suppose we transfer 500,000 VND from account A to B. The work involves two updates:

```sql
UPDATE accounts
SET balance = balance - 500000
WHERE account_id = :source_id
  AND balance >= 500000;

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = :destination_id;
```

If updating account A succeeds while updating B fails, data becomes imbalanced unless both statements sit inside the same transaction. Transactions group them into one unit: either both commit or both roll back.

```sql
BEGIN;

UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;

-- Application verifies exactly one source row was updated.
-- Otherwise, ROLLBACK and do not proceed.

UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :destination_id;

COMMIT;
```

This outlines the flow; retrieving row counts, error handling, and transaction syntax depend on driver/DBMS. Applications must verify affected row counts after each step and roll back if a business condition is not satisfied.

### ACID and Isolation Levels

Transactions are typically described via four ACID properties:

- **Atomicity:** changes inside a transaction apply all-or-nothing.
- **Consistency:** a transaction transitions data from one valid state to another according to defined invariants.
- **Isolation:** concurrent transactions cannot observe one another in ways violating the chosen isolation level.
- **Durability:** once committed successfully, changes persist per DBMS guarantees.

Isolation levels affect dirty reads, non-repeatable reads, phantoms, and other anomalies. `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, and snapshot mechanisms differ across DBMSs. Never assume an isolation level name guarantees identical behavior across every database.

### Locks and Concurrency Conflicts

Two transactions can try to update the same row simultaneously. The DBMS may lock rows, detect write conflicts, or require one transaction to retry. When designing DML, consider:

- Does the `WHERE` scope target the right rows and leverage indexes?
- Does any transaction hold locks for too long?
- Can rows be updated in a consistent order to reduce deadlocks?
- Upon deadlock or serialization failure, does the application safely retry the entire transaction?
- Is optimistic locking via a `version` column needed?

Optimistic locking example:

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1
WHERE document_id = :document_id
  AND version = :expected_version;
```

If zero rows are updated, the version changed or the record no longer exists. The application can reload and prompt conflict resolution instead of overwriting newer data.

## 7. Side Effects, Retries, and Idempotency

### Not Every DML Operation Is Safe to Rerun

An operation is idempotent if executing it multiple times with the same request produces the same final state as executing it once. For example, setting `status = 'EXPIRED'` on the same row set can be state-idempotent; yet `balance = balance - :amount` is not idempotent because every rerun subtracts again.

| Operation | Potentially Idempotent? | Conditions or Risks |
|---|---|---|
| `SET status = 'CANCELLED'` | Usually yes | Verify whether triggers/audit logs write extra entries per run |
| `SET quantity = quantity - 1` | No | Each rerun keeps decrementing |
| `INSERT` a record | Not by default | Can create duplicates without a unique key or idempotency key |
| `DELETE` with same condition | Usually idempotent on remaining rows | Triggers, cascades, and audits can cause other side effects |
| Upsert by stable key | Possibly | Must define update behavior and side effects |

When an application loses its connection after sending a command, it may not know whether the server committed. Retrying a non-idempotent command can duplicate side effects. Therefore, design idempotency keys or processed-request tracking tables for critical mutations.

### Conditional Updates to Guard Against Duplicate Processing

Example: transitioning an order from `PENDING` to `PAID` only once:

```sql
UPDATE orders
SET status = 'PAID',
    paid_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id
  AND status = 'PENDING';
```

If the statement reruns after status is already `PAID`, it matches no rows. The application must distinguish "already processed previously" from "order not found" or "invalid status" by checking status and request IDs. Status conditions prevent duplicate updates, though they do not replace a complete idempotency design.

### Side Effects Outside the Database

An SQL transaction does not automatically encompass sending emails, calling APIs, or writing to an independent system. If an application commits data and then fails to send a notification, or sends a notification before rolling back the transaction, cross-system state can diverge.

The outbox pattern partly solves this by recording business changes and outbound messages in the same transaction. A worker reads the outbox after commit and dispatches messages; consumers should process idempotently because messages may be redelivered. This coordinates declarative DML, transactions, and asynchronous processing.

## 8. Safe Workflow for Writing DML

Before mutating data, follow this workflow:

### Step 1: Write Business Conditions First

Identify which rows are allowed to change, what current status must hold, how new values are calculated, and any exceptions. Explicitly include tenant, organization, owner, or permission scope if tables hold multi-tenant data.

### Step 2: Preview the Target Row Set

Before `UPDATE` or `DELETE`, run a `SELECT` with the exact `WHERE` condition to inspect the projected target rows:

```sql
SELECT order_id, status, expires_at
FROM orders
WHERE status = 'PENDING'
  AND expires_at < :cutoff_time;
```

Compare counts and sample records against expectations. This preview does not eliminate race conditions: data can change before DML executes. For critical operations, use transactions, locks, or in-statement state guards.

### Step 3: Use Parameters and Least Privilege

Bind input values instead of concatenating SQL strings. Use database accounts with minimum required privileges. For bulk administrative tasks, bound environment, schema, and time window. If the DBMS uses row-level security, understand the active policies.

### Step 4: Choose Transaction Boundaries

Group changes that must succeed or fail together. Keep transactions short to minimize lock contention. Never wait on user interaction or slow external service calls while holding a transaction open.

### Step 5: Verify Post-Statement Results

Check affected row counts, returned data via `RETURNING`/`OUTPUT` if available, and key invariants. Never treat a statement completing without errors as proof that the expected number of rows changed.

### Step 6: Handle Errors and Retry Intentionally

Distinguish data errors, constraint violations, deadlocks, timeouts, and disconnects with unknown commit status. Retry only when the operation is safely repeatable or protected by an idempotency key. For serialization failures, typically retry the entire transaction per application policy.

### Step 7: Log and Observe

Log essential metadata such as request ID, operation type, affected row count, and execution duration. Avoid logging sensitive data or full row payloads. Monitor lock wait times, deadlocks, retry counts, and batch sizes to spot operational issues.

## 9. Testing DML and Edge Cases

A DML test suite should cover at least:

- Target sets with 0 rows, 1 row, and many rows.
- Values equal to thresholds and immediately on both sides of boundaries.
- Nullable columns, defaults, unique keys, and foreign keys.
- Duplicate data, key conflicts, and upserts.
- Two concurrent transactions updating the same row.
- Triggers, cascades, and related tables.
- Mid-flight rollbacks and failures after sending a request with unknown commit status.
- Retrying the same request to verify idempotency.
- Large datasets to measure runtime, locking, and execution plans.

Tests can run against a test database with representative data. Some DBMSs allow opening a transaction, running statements, and issuing `ROLLBACK` to observe effects; however, do not assume every external side effect or every statement type rolls back. Test triggers, sequences, messages, and external integrations separately.

For bulk `UPDATE` and `DELETE`, inspect query plans and indexes supporting `WHERE` conditions. A short declarative statement can still trigger full table scans, hold extensive locks, or generate massive transaction logs. If batching is required, define batch ordering and resume logic so no rows are skipped or double-processed.

## 10. Common Misconceptions

**"Declarative SQL only reads data."** False. `INSERT`, `UPDATE`, and `DELETE` describe changes over sets and let the engine choose how to execute them.

**"An UPDATE statement always modifies just one row."** False. If conditions match multiple rows, all matching rows can be updated.

**"Omitting WHERE just uses a default update."** False. `UPDATE` without `WHERE` mutates every row in the table; `DELETE` without `WHERE` removes every row.

**"Statement success means business success."** False. A statement can succeed while affecting 0 rows, or modifying a different row count than expected. Check row counts, returned data, and invariants.

**"Transactions prevent all concurrency errors."** False. Isolation levels and locking mechanisms determine which anomalies can occur; deadlocks and serialization failures still require handling.

**"Every statement can be retried after a timeout."** False. The client may not know whether the transaction committed. Non-idempotent statements can repeat side effects.

**"DELETE removes rows only from the named table."** Not always. Foreign key cascades and triggers can affect other tables.

**"Soft delete is equivalent to deleting data."** False. Records still exist and require dedicated filtering, archival, recovery, or physical deletion policies.

## 11. Self-Check Questions

1. Why is `UPDATE ... WHERE ...` still a declarative expression even though it changes database state?
2. What is the difference between `INSERT ... VALUES` and `INSERT ... SELECT`? When is each used?
3. Why should the condition `available_quantity >= :quantity` sit directly inside the inventory-decrementing `UPDATE` statement?
4. If deleting a customer causes child rows to be deleted via cascade, where is this consequence defined and what must be checked?
5. Why must two money-transfer updates sit in the same transaction? At which step must affected row counts be verified?
6. An `UPDATE` returns 0 rows. What possible causes exist, and how should the application distinguish them?
7. Why can retrying `balance = balance - :amount` cause a business error? How do idempotency keys help?
8. When does `RETURNING` or `OUTPUT` avoid a separate re-read step? What dialect differences apply?
9. How do triggers and transactional outbox differ when emitting notifications after data writes?

When writing DML, clearly specify the target row set, transformation, invariants to uphold, and transaction boundaries. The engine can optimize how execution happens, yet change correctness still hinges on conditions, constraints, concurrency, and how the application handles side effects.
