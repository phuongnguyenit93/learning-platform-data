# Locks Induced by Constraints, Indexes, and Foreign Keys

In a database transaction, an application might not write explicit locking statements such as `SELECT ... FOR UPDATE`, yet the database management system still must acquire locks to protect data integrity. These locks typically arise when checking constraints, looking up indexes, or maintaining foreign key relationships.

For example, when inserting an account whose email must be unique, the database must ensure no concurrent transaction inserts the same email. When inserting an order referencing a customer, the database must ensure the customer still exists at the time of the check. When deleting a customer, the database must determine whether any orders reference that customer. Each operation can create locks and wait times even though the SQL statement looks very simple.

Understanding these implicit locks helps explain common situations such as a hanging `INSERT`, an `UPDATE` waiting even without modifying the same row, a parent-row deletion blocked by child rows, or two transactions deadlocking while maintaining constraints.

## 1. What Are Induced Locks?

Locks in a transaction can be divided into two groups based on how they are requested:

- **Explicit locks:** requested directly by the application via locking statements or syntax, such as `SELECT ... FOR UPDATE`, `SELECT ... FOR SHARE`, or table-locking commands.
- **Locks induced by DBMS operations:** locks automatically acquired by the DBMS to enforce constraints, locate unique-key records, validate foreign keys, modify index entries, or protect a data range under the active isolation level.

Induced locks are still part of concurrency control. They can force other transactions to wait, participate in deadlock cycles, and are typically held until the transaction ends if they are transactional locks. Even without the application knowing internal lock names, those locks still affect concurrency.

### 1.1. Distinguishing Transactional Locks and Short-Term Internal Locks

Not every internal synchronization mechanism inside a DBMS is a transactional lock that an application observes as a lock wait.

- **Transactional locks** protect a record, index entry, or data range against conflicting changes. Many types of locks are held until `COMMIT` or `ROLLBACK`.
- **Latches or short-term internal locks** protect in-memory structures, such as an index page currently being updated. They typically persist only for a very brief duration to prevent two threads from corrupting physical structures.

When saying an index operation creates a lock, clarify whether you mean a transactional lock or an internal synchronization mechanism. Touching a B-tree page does not mean the entire page or the entire index is locked until the transaction ends.

### 1.2. Why Must the DBMS Acquire Locks Automatically?

A database must protect data invariants against concurrent execution schedules. If it only checked data when a statement started without coordinating with other transactions, two transactions could both observe a valid state and then both write a state violating a constraint.

Common invariants include:

- A value or combination of values must be unique.
- A foreign key value must reference an existing parent row.
- A parent row must not be deleted while child rows still reference it, unless cascading deletion is permitted.
- Index entries must accurately reflect inserted, updated, or deleted rows.
- Transactions at high isolation levels must not produce execution schedules violating the consistency rules promised by the DBMS.

The DBMS coordinates checking and writing data using locks, conflict detection, versioning mechanisms, or a combination thereof. Exact implementation depends on the database product, isolation level, index type, and execution plan.

## 2. Locks Induced by UNIQUE Constraints and Unique Indexes

A `UNIQUE` constraint ensures that no two rows in a column or combination of columns share the same key value under the index's comparison rules. To uphold that condition when multiple transactions write concurrently, the DBMS must also check uncommitted changes from other transactions.

### 2.1. Two Transactions Simultaneously Inserting the Same Unique Value

Suppose the `account` table has a unique index on `email`:

~~~sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);
~~~

Two sessions run nearly simultaneously:

**Transaction A**

~~~sql
BEGIN;

INSERT INTO account (id, email)
VALUES (101, 'linh@example.com');

-- Not yet COMMITted
~~~

**Transaction B**

~~~sql
BEGIN;

INSERT INTO account (id, email)
VALUES (102, 'linh@example.com');

-- May have to wait for Transaction A
~~~

When Transaction B checks the unique index, it encounters an index entry with the same key created by Transaction A whose final outcome is not yet known. If A executes `COMMIT`, B cannot insert the duplicate value and will receive a `UNIQUE` violation error. If A executes `ROLLBACK`, B can proceed and insert that value.

The key point is that B can be forced to wait even though A and B use two different `id` values. The conflict is on the `email` value in the unique index, not on the primary key `id`.

This scenario shows that uniqueness cannot be implemented merely via a `SELECT` check before `INSERT`. An application-tier pattern like the following is unsafe under concurrent transactions:

~~~sql
SELECT 1
FROM account
WHERE email = 'linh@example.com';

-- Only INSERT if no row was found
INSERT INTO account (id, email)
VALUES (102, 'linh@example.com');
~~~

Two transactions can both run the `SELECT`, both find no row, and both run `INSERT`. The database `UNIQUE` constraint is the final line of defense. Applications should perform atomic write operations and handle errors or conflict branches according to business policy.

### 2.2. Updating a Unique Key

Conflicts do not occur only on `INSERT`. When an `UPDATE` modifies the value of a unique column, the DBMS must check the new value and ensure no other row claims that value.

~~~sql
UPDATE account
SET email = 'new@example.com'
WHERE id = 101;
~~~

If another transaction is holding or creating the value `new@example.com`, the statement may have to wait. If the value is already used by another row, the statement fails with a `UNIQUE` violation.

When a statement updates multiple rows, the new unique values for every row can trigger checks and locks. Therefore, a bulk `UPDATE` can wait on an index even when target rows do not overlap by primary key.

### 2.3. Multi-Column UNIQUE Constraints

For a multi-column unique index, the unit checked is the combination of values in the index's column order:

~~~sql
CREATE UNIQUE INDEX uq_membership
ON membership (organization_id, user_id);
~~~

Two rows with the same `user_id` but different `organization_id` values can still be valid. Conversely, two transactions inserting the same `(organization_id, user_id)` pair can conflict at the unique index.

When investigating lock waits, inspect the full index definition. Looking at only one column in an `INSERT` statement can lead to wrong conclusions about the cause of conflict.

### 2.4. Rules for NULL

How a `UNIQUE` index handles `NULL` varies across DBMSs and may have specific options. Many DBMSs allow multiple rows with `NULL` in a `UNIQUE` column because `NULL` is not considered equal to another `NULL` under default rules. Some DBMSs or configurations may apply different rules.

Do not assume that two `NULL` values definitely conflict or definitely do not conflict. Check the behavior of the DBMS in use and the actual index definition.

### 2.5. UPSERT Can Still Wait on Locks

Syntaxes such as PostgreSQL's `INSERT ... ON CONFLICT` or MySQL's `INSERT ... ON DUPLICATE KEY UPDATE` handle conflicts within a single atomic operation. They do not eliminate the need to check the unique index.

PostgreSQL example:

~~~sql
INSERT INTO account (id, email)
VALUES (102, 'linh@example.com')
ON CONFLICT (email)
DO UPDATE SET email = EXCLUDED.email;
~~~

If another transaction is creating or modifying a row with the same unique key, the statement may still have to wait. The `DO UPDATE` branch can also acquire a lock on the conflicting row. `UPSERT` avoids the gap between check and write at the application tier, but does not mean the operation is always non-blocking.

## 3. Locks Induced by Foreign Keys

A foreign key ensures values in a child table reference a valid row in a parent table. When writing or deleting data, the DBMS must coordinate between both sides of the relationship.

Consider two tables:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer(id)
);
~~~

`customer` is the parent table; `orders` is the child table. Every `orders.customer_id` must reference an existing `customer.id` according to the constraint rules.

### 3.1. Inserting or Changing a Foreign Key on a Child Row

When inserting an order, the DBMS must confirm that the referenced customer exists:

~~~sql
INSERT INTO orders (id, customer_id)
VALUES (5001, 42);
~~~

This check must coordinate with transactions modifying or deleting the `customer` row with `id = 42`. If it merely read that the parent row existed and ignored lock state, another transaction could delete the parent row before the child-row insert finished, corrupting referential integrity.

Therefore, the DBMS typically acquires a protective lock on the parent row during the check. In PostgreSQL, foreign key checks typically use a row lock equivalent to `KEY SHARE` on the referenced row. In InnoDB, foreign key checks can acquire a shared lock on the relevant index record. Lock names and compatibility details vary across DBMSs.

If another transaction is deleting the parent row or changing the referenced key in a conflicting operation, the `INSERT` on the child table may have to wait. The reverse is also true: a transaction inserting a child row can cause a parent-row deletion to wait or fail.

### 3.2. Deleting a Parent Row

Suppose Transaction A is inserting an order referencing `customer.id = 42`. Simultaneously, Transaction B wants to delete that customer:

**Transaction A**

~~~sql
BEGIN;

INSERT INTO orders (id, customer_id)
VALUES (5001, 42);

-- Not yet COMMITted
~~~

**Transaction B**

~~~sql
BEGIN;

DELETE FROM customer
WHERE id = 42;
~~~

The two operations have a dependency because both affect foreign key validity. Depending on timing and the DBMS, B may have to wait for A to finish. Afterward:

- If A executes `COMMIT` and the constraint uses `RESTRICT` or `NO ACTION`, B cannot delete customer 42 while referencing `orders` rows still exist.
- If A executes `ROLLBACK`, B can delete the parent row if no other references remain.
- If the constraint uses `ON DELETE CASCADE`, deleting the parent row can cascade into deleting child rows. Affected child rows also need to be checked and locked according to the DBMS mechanism.

For `ON DELETE SET NULL` or `SET DEFAULT`, the DBMS must update the corresponding child rows. Those updates can also induce locks, check additional constraints, and wait on transactions accessing the child rows.

### 3.3. Updating a Referenced Key

Changing a primary key or unique key value in the parent table also affects foreign keys:

~~~sql
UPDATE customer
SET id = 43
WHERE id = 42;
~~~

If child rows reference `id = 42`, the outcome depends on the constraint's `ON UPDATE` action. With `RESTRICT` or `NO ACTION`, the operation can be rejected. With `CASCADE`, the DBMS updates the foreign key in child rows. Cascading updates can touch many rows and indexes, increasing lock count and lock hold duration.

In common database design, parent row identifiers are kept stable. If a business attribute can change, consider using a surrogate key rather than using the mutable attribute directly as the referenced key across many tables.

### 3.4. Indexes on the Child Table Side

To check whether a parent row has referencing child rows, the DBMS needs to look up matching values in the child table. An index on the foreign key column helps locate these rows quickly:

~~~sql
CREATE INDEX idx_orders_customer_id
ON orders (customer_id);
~~~

Automatic index creation behavior differs:

- PostgreSQL requires the referenced key in the parent table to have an appropriate index, typically `PRIMARY KEY` or `UNIQUE`. PostgreSQL does not automatically create indexes on foreign key columns in the child table.
- InnoDB requires an appropriate index on the child table side and can automatically create that index if a suitable one does not already exist.

Missing an index on the child table side can force parent-row deletes or updates to scan far more data. In InnoDB, the range of records and index gaps locked during scanning can also become much broader, depending on the isolation level and execution plan. An appropriate index typically reduces search time, the number of records inspected, and the risk of blocking unrelated transactions.

An index does not eliminate the need for foreign key checks. It enables the DBMS to locate the rows requiring checks much more efficiently.

## 4. Indexes and Lock Scope

Indexes do not serve read queries alone. On `INSERT`, `UPDATE`, or `DELETE`, the DBMS must maintain the corresponding index structures. This can create conflicts at index entries, data rows, or lock ranges, depending on the DBMS and statement.

### 4.1. Inserting, Modifying, and Deleting Index Entries

Suppose the `account` table has:

~~~sql
CREATE INDEX idx_account_status
ON account (status);
~~~

When inserting a row, the DBMS must add a new entry to the index. When modifying `status`, the DBMS must remove or invalidate the old entry and create an entry reflecting the new value. When deleting a row, related index entries must also be handled.

These changes are typically performed within the same transaction as the data row change. If an operation touches an index entry that conflicts with another transaction, it may have to wait. However, do not infer that every `INSERT` or `UPDATE` holds an exclusive lock on the entire index. Lock scope depends on the index type, MVCC implementation, isolation level, and chosen access path.

An `UPDATE` on an unindexed column may still require a row lock to protect data. An `UPDATE` on an indexed column also requires maintaining the relevant index entry. If the column has a unique index, checking the new value can create additional wait points as described in the `UNIQUE` section.

### 4.2. Record Locks and Range Locks in InnoDB

InnoDB uses indexes to implement many locking operations. When a locking or data-modifying statement scans an index, the scope of locked records depends on the index entries found and the isolation level.

Common concepts include:

- **Record lock:** locks a specific index record.
- **Gap lock:** locks a gap between index records, preventing other transactions from inserting new values into that gap in applicable scenarios.
- **Next-key lock:** combines a record lock on an index record and a gap lock on the gap immediately preceding that record.

For example, a table has an index on `amount` with values 10, 20, 40. A range-locking query may need to protect the matched entries and adjacent gaps to prevent inserts from altering results under the active isolation level.

~~~sql
START TRANSACTION;

SELECT *
FROM payment
WHERE amount >= 20 AND amount < 40
FOR UPDATE;
~~~

In InnoDB at `REPEATABLE READ`, a range-locking query can acquire next-key locks on the scanned index entries. Another transaction trying to insert a value within the locked range may have to wait, even though it is not updating any existing row.

This is why an `INSERT` is sometimes blocked by a transaction running `SELECT ... FOR UPDATE` over a data range. The two transactions are not trying to modify the same existing row; the conflict occurs in the protected index range.

At `READ COMMITTED`, InnoDB typically reduces gap locking for ordinary index lookups and scans, though important exceptions remain, such as foreign key checks and duplicate-key checks. Do not predict lock scope from the SQL text alone; consider the isolation level, the index used, and the execution plan.

### 4.3. PostgreSQL and Range Locking

PostgreSQL uses MVCC to allow transactions to read data versions matching their snapshot. Under `READ COMMITTED` and `REPEATABLE READ`, an ordinary `SELECT` does not acquire row locks merely to read data. Row locks typically appear during explicit locking statements or when `INSERT`, `UPDATE`, `DELETE`, and constraint checks must protect data.

PostgreSQL does not use gap locks in the way InnoDB commonly does under `REPEATABLE READ`. Nevertheless, PostgreSQL still has index locking, row locking, and serializability protection mechanisms at `SERIALIZABLE`.

At `SERIALIZABLE`, PostgreSQL uses Serializable Snapshot Isolation (SSI). The DBMS tracks read/write dependencies via predicate locks, typically shown with type `SIReadLock`. These tracking locks do not act as ordinary blocking locks; they help detect execution schedules that risk violating serializability. A transaction may be aborted with a serialization failure error, and the application must retry the transaction according to an appropriate policy.

Therefore, when inspecting range-lock information, distinguish locks that block other transactions from dependency-tracking locks used for `SERIALIZABLE`.

### 4.4. Execution Plans Affect Lock Scope

The same SQL statement can produce different lock scopes if the DBMS chooses a different index or scan plan.

For example:

~~~sql
UPDATE orders
SET status = 'PROCESSING'
WHERE customer_id = 42;
~~~

If an appropriate index exists on `customer_id`, the DBMS can locate the rows to update more directly. If an index is missing, the DBMS may have to scan many rows. In InnoDB, the range of records scanned and locked can be significantly larger for update statements or locking queries.

This does not mean adding indexes is always beneficial. Every index adds write overhead, storage space, and index maintenance work. Create indexes based on query predicates, foreign keys, and actual access patterns.

## 5. CHECK Constraints and Other Constraints

Not every constraint creates the same type of lock.

`NOT NULL` and ordinary `CHECK` constraints validate values of the row currently being inserted or updated:

~~~sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    price DECIMAL(12, 2) NOT NULL,
    stock INT NOT NULL CHECK (stock >= 0)
);
~~~

When updating `stock`, the DBMS verifies the new value is non-negative. The `UPDATE` operation already needs to protect the updated row; the `CHECK` itself does not necessarily have to lock other rows.

Distinguish single-row conditions from business rules spanning multiple rows. For example, requiring that the total allocated amount not exceed a project's budget is a cross-row rule. An ordinary `CHECK` cannot enforce that rule by inspecting only the current row's value.

If you need to protect a cross-row rule, consider:

- Expressing the rule with `UNIQUE`, `FOREIGN KEY`, or `EXCLUDE` constraints if the data model fits.
- Using an aggregate or parent representative row for transactions to lock and update atomically.
- Running transactions at `SERIALIZABLE` and being prepared to retry on serialization failures.
- Using triggers or transactional procedures with explicit concurrency design, avoiding a bare `SELECT` check followed by `INSERT`/`UPDATE`.

Some constraints such as PostgreSQL exclusion constraints must check for conflicts across values or ranges. The check mechanism may use an index and coordinate with writing transactions. Thus, not every constraint can be equated with a simple `CHECK`.

## 6. Check Timing and Lock Hold Duration

Induced locks can appear at several points in time:

1. When a statement begins locating rows or index entries to modify.
2. When checking unique values or validating foreign keys.
3. When cascading updates to child rows.
4. When checking constraints deferred until the end of the statement or end of the transaction.
5. When `COMMIT` validates changes and completes remaining checks.

Some constraints can be declared `DEFERRABLE` in DBMSs that support it. With deferred constraints, validation may occur later than when the write statement runs. This changes when errors surface and can change how long transactions must wait. Do not assume every constraint is validated strictly at the instant each `INSERT` or `UPDATE` runs.

For transactional locks, lock acquisition time and lock release time are two separate moments. Many row locks and index locks are held until `COMMIT` or `ROLLBACK`. Consequently, a statement that has already finished running can still hold locks and continue blocking other transactions if the enclosing transaction has not ended.

Example:

~~~sql
BEGIN;

UPDATE customer
SET name = 'Linh Nguyen'
WHERE id = 42;

-- The UPDATE statement has finished, but the transaction has not ended.
-- Necessary locks may still be held here.

-- Other application processing...

COMMIT;
~~~

If the application calls external services, waits for user input, or processes large payloads while the transaction remains open, lock hold duration grows. This increases the probability of waits and deadlocks.

## 7. Deadlocks from Induced Locks

Deadlocks occur when transactions form a wait cycle: each transaction holds a resource another transaction needs, so none can proceed.

Locks induced by indexes and foreign keys can participate in cycles even when the application uses no explicit locking statements.

### 7.1. Two Transactions Updating Rows in Opposite Orders

Suppose two parent rows have `id = 1` and `id = 2`. One workflow updates row 1 then row 2; the other updates row 2 then row 1.

**Transaction A**

~~~sql
BEGIN;
UPDATE customer SET name = 'A1' WHERE id = 1;
-- Next wants to update id = 2
~~~

**Transaction B**

~~~sql
BEGIN;
UPDATE customer SET name = 'B2' WHERE id = 2;
-- Next wants to update id = 1
~~~

If A holds the lock on row 1 and waits for row 2, while B holds the lock on row 2 and waits for row 1, the DBMS detects a deadlock and chooses one transaction as the victim to roll back. The application must handle the error and can retry the entire transaction.

### 7.2. Deadlocks via Foreign Keys and Indexes

One transaction may lock a parent row and then update child rows. Another transaction may start from a child row, validate the foreign key, and need a lock on the parent row. If the two transactions traverse resources in different orders, they can form a wait cycle.

Exact details depend on the statements, `ON DELETE`/`ON UPDATE` actions, index types, and how the DBMS implements constraint checks. Do not conclude a deadlock comes solely from two transactions touching the same table; inspect the full chain of held and waited resources.

### 7.3. Reducing Deadlock Risk

Several practical guidelines:

- Standardize resource access order across business flows. For instance, always process parent rows before child rows or always process rows in ascending primary key order.
- Keep transactions short. Perform processing that does not need transactional consistency outside `BEGIN`/`COMMIT`.
- Create appropriate indexes for update predicates and foreign key columns to narrow scan scope.
- Avoid bulk updates in unstable orders when multiple transactions may touch the same dataset.
- Handle deadlocks at the application tier by retrying the entire transaction when receiving a retryable error type. Limit retry counts and use appropriate backoff.
- Do not retry only the final statement if earlier statements were already rolled back with the transaction.

Deadlocks are situations the DBMS must resolve to guarantee progress. The design goal is to reduce frequency, minimize affected transactions, and ensure clean application recovery.

## 8. Combined Example: Deleting a Customer and Inserting an Order

Revisit the `customer` and `orders` relationship. Suppose an index `orders(customer_id)` exists and the foreign key uses `ON DELETE RESTRICT`.

One transaction inserts an order:

~~~sql
BEGIN;

INSERT INTO orders (id, customer_id)
VALUES (7001, 42);

-- Not yet COMMITted
~~~

Another transaction deletes the customer:

~~~sql
BEGIN;

DELETE FROM customer
WHERE id = 42;
~~~

The DBMS must protect the validity of the relationship across both operations. The order-inserting transaction must confirm that customer 42 exists and protect that reference while the transaction remains active. The customer-deleting transaction must determine whether any referencing `orders` rows exist.

Possible outcomes include:

| Status of Order-Inserting Transaction | Possible Outcome of Delete Transaction |
|---|---|
| Order transaction `COMMIT`s | Delete is rejected because referencing child rows exist |
| Order transaction `ROLLBACK`s | Delete can proceed if no other references remain |
| Order transaction has not ended | Delete may have to wait on locks or the check outcome of that transaction |

If the constraint is changed to `ON DELETE CASCADE`, business behavior changes: deleting the customer can delete the associated orders. In that case, the DBMS must also process those child rows, their indexes, and any downstream constraints. `CASCADE` is not a fix for lock waits; it changes the scope of affected data.

## 9. Observing and Diagnosing Lock Waits

When a statement hangs, identify which transaction is waiting, which transaction is blocking, and what the contended resource is. Looking only at the blocked transaction's SQL statement is usually insufficient, because the root cause may lie in a separate transaction opened earlier.

### 9.1. PostgreSQL

You can inspect active sessions, transaction start times, and blocking sessions:

~~~sql
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

The `pg_blocking_pids` function helps locate the PIDs blocking a session:

~~~sql
SELECT
    pid AS blocked_pid,
    pg_blocking_pids(pid) AS blocking_pids,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;
~~~

Lock details can be inspected in `pg_locks`:

~~~sql
SELECT
    locktype,
    mode,
    granted,
    relation::regclass AS relation,
    page,
    tuple,
    transactionid,
    pid
FROM pg_locks
WHERE pid IN (
    SELECT pid
    FROM pg_stat_activity
    WHERE datname = current_database()
)
ORDER BY pid, granted;
~~~

Not every induced lock appears as a simple row lock. For instance, a transaction may wait on another transaction's transaction ID when checking version or index conflicts. Combine `pg_stat_activity`, `pg_locks`, `pg_blocking_pids`, and deadlock logs to reconstruct the wait chain.

### 9.2. MySQL InnoDB

In MySQL, currently held locks and waiting lock requests can be inspected via Performance Schema:

~~~sql
SELECT *
FROM performance_schema.data_locks;
~~~

~~~sql
SELECT *
FROM performance_schema.data_lock_waits;
~~~

To view InnoDB diagnostic information, use:

~~~sql
SHOW ENGINE INNODB STATUS;
~~~

The `TRANSACTIONS` and `LATEST DETECTED DEADLOCK` sections are typically useful when investigating waiting transactions or the most recent deadlock. Exact details depend on the MySQL version and Performance Schema configuration.

When investigating InnoDB, also check the isolation level, the index used by the statement, and the `EXPLAIN` plan. This information helps explain why a query with a narrow predicate ends up scanning or locking a broad range.

### 9.3. Practical Investigation Workflow

You can follow this sequence:

1. Identify the waiting statement and session. Record start time, wait duration, and wait event type.
2. Find the blocking transaction. Inspect its most recent statement and transaction start time; the current statement might not be the one that acquired the lock.
3. Identify the involved table, row, index, or data range. Cross-reference `UNIQUE`, `FOREIGN KEY`, `CHECK`, and index definitions.
4. Check the execution plan and isolation level. A broad scan or a next-key lock may explain the wait scope.
5. Check the dependency chain if multiple transactions are involved. If transactions wait in a cycle, inspect deadlock logs or the DBMS's detector output.
6. Tune indexes, access ordering, or transaction duration; then observe under the same load pattern to confirm impact.

Do not merely increase lock timeouts to mask the issue. Timeouts help an application escape prolonged waits, but do not fix the underlying conflict.

## 10. Designing to Reduce Lock Waits

### 10.1. Design Proper Constraints in the Database

Use `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` to protect data invariants where all transactions can be controlled. Pre-checking in the application tier can improve messages or user experience, but cannot replace atomic constraints in the database.

For cross-row rules, choose a mechanism that genuinely enforces the rule under concurrent execution. A `SELECT` checking totals or counts before writing can suffer from race conditions.

### 10.2. Create Indexes for Foreign Keys and Write Predicates

Pay special attention to indexes on the child table side. When deleting or changing a parent row key, the DBMS needs to find related child rows. An appropriate index reduces the number of rows scanned and lock hold time.

Also index frequently used `UPDATE`/`DELETE` predicates. If a statement targets only a small subset of rows yet must scan most of the table, lock scope and execution time can grow significantly.

### 10.3. Keep Transactions Short and Ordered

Open transactions immediately before operations requiring atomicity, and `COMMIT` early once complete. Avoid holding transactions during network waits, external service calls, user input waits, or large file processing.

If a workflow needs to update multiple tables, define a stable access order and apply it consistently across all paths. This reduces the chance of two transactions acquiring the same resources in opposite orders.

### 10.4. Choose Isolation Levels According to Requirements

Higher isolation levels protect complex read/write rules, but also increase the likelihood that transactions wait or are aborted to preserve serializability. Lower isolation levels can increase throughput, but must not bypass data constraints.

Choose the isolation level based on the business invariants to protect, the specific DBMS behavior, and the application's retry capability. Do not alter isolation levels just to eliminate a wait without understanding the conflict mechanism.

### 10.5. Handle Conflict Errors and Retries Properly

Applications should distinguish errors such as `UNIQUE` violations, `FOREIGN KEY` violations, lock timeouts, deadlocks, and serialization failures. They carry different business meanings:

- A `UNIQUE` violation usually means the value is already in use; the application can report a duplicate or run a conflict-handling branch.
- A `FOREIGN KEY` violation usually means the referenced row does not exist or cannot be deleted in the current state.
- Deadlocks and serialization failures can usually trigger a full-transaction retry if business logic permits.
- Lock timeouts require a dedicated policy: return an error, retry with bounds, or enqueue work.

When retrying, ensure external side effects are idempotent or properly coordinated. Do not send emails, charge payments, or emit irreversible events multiple times just because a transaction was retried.

## 11. Common Misconceptions

**"If you don't use `SELECT FOR UPDATE`, you can't encounter lock waits."**  
False. `UNIQUE`, `FOREIGN KEY`, write operations, and isolation-level protection mechanisms can automatically acquire locks or wait on conflicts.

**"Two transactions updating two different rows definitely cannot conflict."**  
False. They may write the same unique value, affect parent/child rows together, or touch an overlapping locked index range.

**"Having indexes eliminates lock waits."**  
False. Indexes speed up data lookups and can narrow scan scope, but `UNIQUE` indexes and foreign key checks are precisely where several necessary conflicts arise.

**"Foreign keys are only checked on `INSERT` into the child table."**  
False. Updating foreign keys, deleting parent rows, updating referenced keys, and `CASCADE` actions can all require checking or modifying data on both sides.

**"Once a statement finishes running, its locks are released."**  
False for many transactional locks. Locks can be held until `COMMIT` or `ROLLBACK`.

**"All DBMSs perform range locking the same way."**  
False. InnoDB has record locks, gap locks, and next-key locks in applicable cases. PostgreSQL uses MVCC and has its own SSI mechanism; InnoDB's range-locking model cannot be applied directly to PostgreSQL.

**"Increasing timeout solves deadlocks."**  
False. A deadlock is a wait cycle; the DBMS typically detects it and aborts one transaction to break the cycle. Increasing timeouts does not eliminate that cycle.

## 12. How to Reason When Encountering a Lock Wait

When an `INSERT`, `UPDATE`, or `DELETE` statement is blocked, ask these questions in order:

- Does the statement write to a `UNIQUE` column or column combination?
- Does the statement insert or modify a `FOREIGN KEY` value?
- Is another transaction deleting or modifying the referenced parent row?
- Is a `CASCADE` action causing many child rows to be updated or deleted?
- Is the statement scanning an index across a wide range?
- Which isolation level is the DBMS using, and does that level create range locks or dependency tracking?
- How long has the lock-holding transaction been open, and what else is it doing before `COMMIT`?

The answers help distinguish waits caused by genuine data conflicts from waits caused by overly broad scan scopes or long-running transactions holding locks too long. From there, you can pick the right fix: fix input data, adjust constraints, add indexes, change update ordering, shorten transactions, or design proper retry logic.
