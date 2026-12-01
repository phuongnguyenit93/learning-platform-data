# Transactional DDL, Temporary Tables, and Post-Error Behavior

## 1. Why Can DDL Make Transactions Behave Differently From What You Expect?

In applications, transactions normally group multiple data modifications together:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42;

INSERT INTO order_items(order_id, product_id, quantity)
VALUES (9001, 42, 1);

COMMIT;
```

If any step fails before `COMMIT`, the application rolls back so no half-finished state remains.

During schema deployments or migrations, however, applications also run DDL:

```sql
ALTER TABLE orders ADD COLUMN source_code TEXT;
CREATE INDEX orders_source_code_idx ON orders(source_code);
CREATE TABLE migration_audit (...);
```

Not every DBMS handles these statements identically inside a transaction. Some allow rolling back most DDL; some automatically commit the active transaction before and/or after DDL; and some provide crash-safe atomic DDL while still disallowing transaction rollback.

Three distinct concepts must be separated:

1. **Transactional DDL:** schema changes can participate in a transaction and roll back with it within the scope supported by the DBMS.
2. **Implicit commit:** the DBMS automatically commits the open transaction upon encountering certain DDL statements.
3. **Atomic DDL / crash-safe DDL:** a DDL operation is guaranteed to complete wholly or leave no half-built state after a server crash, yet this does not mean you can `ROLLBACK` it after the statement succeeds.

Another related topic is **temporary tables**. Temporary tables can be scoped to a transaction, session, connection, or stored procedure; behavior also varies across DBMSs.

This lesson compares PostgreSQL, MySQL, SQL Server, Oracle, and SQLite. Its goal is to predict database state accurately after `COMMIT`, `ROLLBACK`, DDL errors, DML errors, and connection pool returns.

---

## 2. Distinguishing DDL, DML, and Transaction Control

| Category | Examples | Purpose |
| --- | --- | --- |
| DDL | `CREATE`, `ALTER`, `DROP`, `TRUNCATE` | Define or modify object structure |
| DML | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `MERGE` | Read and modify data |
| Transaction control | `BEGIN`, `COMMIT`, `ROLLBACK`, `SAVEPOINT` | Control transaction boundaries |
| Session control | `SET`, `USE`, `PRAGMA` depending on DBMS | Change session context or configuration |
| Administrative | `VACUUM`, `CREATE DATABASE`, backup/restore depending on DBMS | System administration and maintenance |

This grouping is conceptual; each DBMS classifies specific commands and transaction rules differently.

### 2.1. DDL Modifies Schemas

Example:

```sql
CREATE TABLE app.audit_events (
    event_id BIGINT PRIMARY KEY,
    event_type TEXT NOT NULL
);
```

DDL affects metadata, catalogs, locks, and running queries referencing those objects.

### 2.2. DML Modifies Rows

```sql
UPDATE app.orders
SET order_status = 'PAID'
WHERE order_id = 9001;
```

DML normally participates in transactions. Still, autocommit, isolation levels, triggers, constraints, and storage engines influence execution.

### 2.3. TRUNCATE Requires Special Attention

`TRUNCATE` is often categorized as DDL or a table-emptying command depending on DBMS docs. It is not equivalent to `DELETE` in triggers, logging, identity/sequence resets, locking, or transaction semantics.

Never guess rollback behavior solely from command names.

---

## 3. What Do Transactions Protect?

Transactions are commonly described using ACID:

- **Atomicity:** a transaction commits as a single unit; rollback discards transactional changes within that transaction.
- **Consistency:** a transaction moves data from one invariant-satisfying state to another.
- **Isolation:** concurrent transactions are coordinated per isolation level.
- **Durability:** committed data persists per system durability guarantees.

When asking "is DDL transactional?", the concrete question is:

> Do schema changes belong inside the current transaction's atomicity unit?

Not all DDL statements across all DBMSs share the same answer.

### 3.1. DML Rollback Example

```sql
BEGIN;

UPDATE app.accounts
SET balance = balance - 100
WHERE account_id = 1;

UPDATE app.accounts
SET balance = balance + 100
WHERE account_id = 2;

ROLLBACK;
```

If both `UPDATE`s run in the same transactional engine, `ROLLBACK` cancels both changes.

### 3.2. DDL Can Sit Outside Transactions

In DBMSs that implicitly commit on DDL, a `CREATE TABLE` statement commits preceding DML. A `ROLLBACK` issued after DDL cannot restore state prior to the implicit commit.

### 3.3. Atomic Does Not Mean Transactional

Suppose a server crashes mid-way through creating an index:

- **Atomic DDL** guarantees recovery leaves no half-created index under engine guarantees.
- **Transactional DDL** allows a user to actively roll back a successful DDL statement before the enclosing transaction commits.

These two guarantees address completely different moments in time.

---

## 4. Shared Test Model

To compare behaviors, use a simple table:

```sql
CREATE TABLE demo_accounts (
    account_id INTEGER PRIMARY KEY,
    owner_name VARCHAR(100) NOT NULL,
    balance DECIMAL(12,2) NOT NULL
);

INSERT INTO demo_accounts(account_id, owner_name, balance)
VALUES
    (1, 'An', 1000.00),
    (2, 'Bình', 500.00);
```

And a schema-modifying DDL statement:

```sql
ALTER TABLE demo_accounts
ADD COLUMN account_note VARCHAR(100);
```

Across DBMSs, syntax for identity, schema, and transactions differs. This template illustrates the concept, not a migration runnable verbatim on every engine.

### 4.1. Questions When Testing

Before running tests, record:

- Both account balances.
- Does `account_note` exist yet?
- Are any temporary tables present in the session?
- Is autocommit on or off?
- Has a transaction started?
- Is the connection a fresh session or reused from a pool?

After each step, verify these states from an appropriate connection.

### 4.2. Never Use a Single Session to Check Every Outcome

Temporary tables are normally visible only inside the session that created them. Checking from a second connection can falsely suggest the table does not exist.

Conversely, DDL that triggered an implicit commit makes permanent changes visible to other sessions immediately.

---

## 5. PostgreSQL: Most Standard DDL Can Roll Back

PostgreSQL supports transactional DDL for most standard schema commands.

Example:

```sql
BEGIN;

CREATE TABLE demo_ddl_rollback (
    id INTEGER PRIMARY KEY,
    note TEXT
);

INSERT INTO demo_ddl_rollback(id, note)
VALUES (1, 'created inside transaction');

ROLLBACK;
```

After `ROLLBACK`, `demo_ddl_rollback` does not exist. Both table creation and the `INSERT` rolled back together.

### 5.1. ALTER TABLE Is Also Normally Transactional

```sql
BEGIN;

ALTER TABLE demo_accounts
ADD COLUMN migration_marker TEXT;

ROLLBACK;
```

After rollback, `migration_marker` is not present.

### 5.2. Standard CREATE INDEX

```sql
BEGIN;

CREATE INDEX demo_accounts_owner_idx
ON demo_accounts(owner_name);

ROLLBACK;
```

Standard index creation runs inside the transaction and can roll back.

### 5.3. Transactional DDL Still Acquires Locks

`ALTER TABLE` often requires strong table locks. Transactions hold locks until `COMMIT`/`ROLLBACK`, blocking queries or other migrations.

A long DDL transaction can cause:

- Queries piling up waiting on locks.
- Subsequent migrations queuing behind it.
- Connection pool exhaustion.
- Deadlocks or timeouts.
- Extended deployment windows.

Transactional DDL enables rollback, yet does not eliminate locking costs or workload impact.

### 5.4. Some PostgreSQL Commands Cannot Run Inside a Transaction Block

Not every PostgreSQL command is transactional. Certain administrative commands are disallowed inside a transaction block depending on version and command. Notable examples:

- `CREATE DATABASE` / `DROP DATABASE`.
- `CREATE TABLESPACE` / `DROP TABLESPACE`.
- `VACUUM` (excluding specific version behaviors/variants).
- `CREATE INDEX CONCURRENTLY`.
- `DROP INDEX CONCURRENTLY`.
- `REINDEX CONCURRENTLY`.

Before authoring migrations, consult exact version docs for each command.

### 5.5. CREATE INDEX CONCURRENTLY Is a Special Case

```sql
CREATE INDEX CONCURRENTLY demo_accounts_owner_idx
ON demo_accounts(owner_name);
```

PostgreSQL forbids running `CREATE INDEX CONCURRENTLY` inside a transaction block. Migration tools must mark that migration or step as non-transactional where supported.

If it fails mid-way, an `INVALID` index can remain behind, requiring inspection and cleanup before retrying. Never assume a failure leaves the database untouched.

### 5.6. SAVEPOINT and DDL

Standard transactional DDL can participate in `SAVEPOINT`s:

```sql
BEGIN;

SAVEPOINT before_schema_change;

ALTER TABLE demo_accounts
ADD COLUMN temporary_flag BOOLEAN;

ROLLBACK TO SAVEPOINT before_schema_change;

COMMIT;
```

After `COMMIT`, `temporary_flag` does not exist because it rolled back to the savepoint, while the outer transaction commits cleanly.

Never apply this pattern to commands forbidden inside transaction blocks.

---

## 6. MySQL: DDL Typically Causes Implicit Commits

MySQL has a major quirk: many DDL statements trigger an **implicit commit**.

Example on an InnoDB table:

```sql
START TRANSACTION;

UPDATE demo_accounts
SET balance = balance - 100
WHERE account_id = 1;

ALTER TABLE demo_accounts
ADD COLUMN account_note VARCHAR(100);

ROLLBACK;
```

For DDL statements in the implicit-commit group, any open transaction is committed before the statement executes; some statements also commit upon completion per MySQL rules.

Thus the `UPDATE` before `ALTER TABLE` has already committed before `ROLLBACK` runs. `ROLLBACK` cannot restore the original balance.

### 6.1. Implicit Commit Does Not Guarantee DDL Succeeds

If `ALTER TABLE` fails, you still need to know when the implicit commit happened and whether the DDL is atomic/crash-safe in your engine and version.

Never assume "if the command failed, everything before it rolled back automatically."

### 6.2. MySQL 8.0 Atomic DDL Does Not Make DDL Transactional

MySQL 8.0 supports atomic DDL for many operations on supported storage engines/objects. Atomic DDL ensures dictionary and storage metadata updates are crash-safe within supported scope.

However, the DDL statement still triggers an implicit commit. You cannot run a successful `ALTER TABLE` and then `ROLLBACK` to undo it like a normal InnoDB `UPDATE`.

### 6.3. Special Implicit-Commit Exceptions

MySQL has notable exceptions such as `CREATE TEMPORARY TABLE` and `DROP TEMPORARY TABLE`: they do not trigger an implicit commit like normal DDL, yet creating or dropping a temporary table **cannot be rolled back**.

This illustrates why two questions must stay separate:

- Does it cause an implicit commit?
- Can the operation itself roll back?

### 6.4. TRUNCATE TABLE

In MySQL, `TRUNCATE TABLE` generally causes an implicit commit and cannot roll back like transactional InnoDB `DELETE`.

When deleting rows inside a transaction that must support rollback, use a filtered `DELETE` after evaluating triggers, foreign keys, and performance.

### 6.5. DDL and Storage Engines

DML atomicity depends on the storage engine. InnoDB supports transactions; other engines behave differently. Never assume every MySQL table shares identical transaction guarantees.

### 6.6. Check Version and Engine

Before writing MySQL migrations, check:

```sql
SELECT VERSION();

SHOW TABLE STATUS LIKE 'demo_accounts';
```

Pay close attention to MySQL version, storage engine, and the exact DDL command being executed.

---

## 7. SQL Server: Many DDL Statements Participate in Transactions

SQL Server supports transactions for many DDL operations.

Example:

```sql
BEGIN TRANSACTION;

CREATE TABLE dbo.demo_ddl_rollback (
    id INT PRIMARY KEY,
    note NVARCHAR(100)
);

INSERT INTO dbo.demo_ddl_rollback(id, note)
VALUES (1, N'created inside transaction');

ROLLBACK TRANSACTION;
```

For supported transactional DDL, both the table and rows roll back.

### 7.1. ALTER TABLE Inside a Transaction

```sql
BEGIN TRANSACTION;

ALTER TABLE dbo.demo_accounts
ADD account_note NVARCHAR(100);

ROLLBACK TRANSACTION;
```

The schema change rolls back under normal conditions.

### 7.2. Not All Admin Commands Run in Transactions

Commands such as `CREATE DATABASE`, `ALTER DATABASE`, or `DROP DATABASE` have transaction restrictions. Certain maintenance, backup, and restore commands also have separate rules.

Always check the list of transaction-capable statements in your SQL Server version.

### 7.3. XACT_STATE and In-Transaction Errors

SQL Server can place a transaction into an uncommittable state after an error depending on error type and settings.

```sql
BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE dbo.demo_accounts
    SET balance = balance - 100
    WHERE account_id = 1;

    -- A statement that may fail
    INSERT INTO dbo.demo_accounts(account_id, owner_name, balance)
    VALUES (1, N'Duplicate', 10);

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
```

`XACT_STATE`:

- `1`: active, committable transaction.
- `-1`: active, uncommittable (doomed) transaction; can only roll back completely.
- `0`: no active transaction.

`TRY/CATCH` ensures clean rollback on failure; exact behavior also depends on `XACT_ABORT` and error severity.

### 7.4. SET XACT_ABORT

```sql
SET XACT_ABORT ON;
```

For many runtime errors, this makes SQL Server roll back the entire transaction rather than just the failing statement. Still, it does not unify compile errors, connection drops, or disallowed admin commands into identical behavior.

### 7.5. Transactional DDL Still Holds Locks

`ALTER TABLE`, `CREATE INDEX`, and schema changes acquire schema-modification locks (`Sch-M`), blocking concurrent queries. Long transactions extend lock duration.

---

## 8. Oracle: DDL Implicitly Commits Before and After

Oracle follows a major rule: most DDL implicitly commits the current transaction **before executing**, and commits again after succeeding.

Example:

```sql
UPDATE demo_accounts
SET balance = balance - 100
WHERE account_id = 1;

CREATE TABLE demo_ddl_test (
    id NUMBER PRIMARY KEY
);

ROLLBACK;
```

The `UPDATE` before `CREATE TABLE` was committed by the pre-DDL implicit commit. A subsequent `ROLLBACK` cannot restore the original balance.

### 8.1. DDL Does Not Roll Back Like DML

Once `CREATE TABLE` succeeds, the DDL is committed under Oracle rules. A subsequent `ROLLBACK` does not drop the new table.

### 8.2. What If DDL Fails?

The implicit commit **before** DDL may still have committed preceding DML even if the DDL statement itself fails. Never run uncommitted DML followed by DDL assuming you can roll everything back if the DDL errors.

### 8.3. DDL Commits Upon Success

Oracle's typical execution sequence:

1. Commit any active transaction before DDL.
2. Execute the DDL statement.
3. If DDL succeeds, commit the DDL change.

Verify nuances per Oracle docs for specific DDL types/errors, and never rely on `ROLLBACK` to undo DDL.

### 8.4. SAVEPOINTs Do Not Survive Implicit Commits

```sql
SAVEPOINT before_ddl;

ALTER TABLE demo_accounts
ADD account_note VARCHAR2(100);

ROLLBACK TO before_ddl;
```

You cannot roll back to a savepoint across an implicit-commit DDL; prior savepoints are invalidated once committed.

### 8.5. Separate DML and DDL Transactions

In Oracle, migrations are designed as independent DDL steps with pre/post verification and dedicated compensating procedures. Never mix uncommitted DML with DDL if you still need to roll back that DML.

---

## 9. SQLite: DDL Normally Participates in Transactions

SQLite supports transactions for most common schema operations including `CREATE TABLE`, `ALTER TABLE`, and `DROP TABLE`.

Example:

```sql
BEGIN;

CREATE TABLE demo_ddl_rollback (
    id INTEGER PRIMARY KEY,
    note TEXT
);

INSERT INTO demo_ddl_rollback(id, note)
VALUES (1, 'created inside transaction');

ROLLBACK;
```

After rollback, neither the table nor its row exists.

### 9.1. SAVEPOINT

SQLite supports savepoints:

```sql
BEGIN;

SAVEPOINT before_change;

ALTER TABLE demo_accounts
ADD COLUMN account_note TEXT;

ROLLBACK TO before_change;

RELEASE before_change;

COMMIT;
```

Schema changes roll back to the savepoint under supported conditions.

### 9.2. Locking and Writer Concurrency

SQLite uses its own locking/transaction model. DDL requires a write lock and can raise `SQLITE_BUSY` if another connection holds an incompatible lock.

A `SQLITE_BUSY` error does not automatically mean the schema changed. Always inspect transaction and connection state.

### 9.3. PRAGMA and Special Commands

Not all `PRAGMA` statements share identical transaction semantics. Configuration changes or journal mode switches have specific restrictions. Never assume every SQLite command is transactional just because `CREATE TABLE` is.

### 9.4. Foreign Keys

Enabling or disabling foreign-key enforcement follows connection/transaction rules. For instance, `PRAGMA foreign_keys` normally cannot take effect mid-transaction. Configure it at the proper time per connection.

---

## 10. Transactional DDL Comparison Table

| DBMS | Standard DDL | DDL and Implicit Commit | Important Notes |
| --- | --- | --- | --- |
| PostgreSQL | Most `CREATE`/`ALTER`/`DROP` can roll back | No general implicit commit rule like MySQL/Oracle | Some commands forbidden in transactions, e.g., `CREATE INDEX CONCURRENTLY` |
| MySQL | Most DDL does not roll back like DML | Many DDL statements cause implicit commit | Atomic DDL is not transactional DDL; temp table DDL is a special exception |
| SQL Server | Many DDL statements participate in transactions | No universal DDL implicit commit rule | Some database/admin commands disallowed in transactions; `XACT_STATE` matters |
| Oracle | DDL normally auto-commits | Commits before and after successful DDL | Cannot roll back DDL via standard transactions |
| SQLite | Most DDL can roll back | No general implicit commit for standard `CREATE`/`ALTER`/`DROP` | `PRAGMA` and special commands have separate rules |

**Never apply a blanket "transactional DDL" label to every command in a DBMS.** Check each statement, version, and storage engine individually.

---

## 11. What Are Temporary Tables?

A temporary table has a specialized lifecycle or visibility scope, commonly used for intermediate data within a session or transaction.

Common use cases:

- A list of IDs processed during a single request.
- Intermediate steps of a multi-stage report.
- Staging data before `MERGE` or `UPDATE`.
- Filtered keys from an import file.
- Working tables for batching.

A temporary table supports columns, indexes, and constraints much like a regular table, yet **its lifetime, visibility scope, and storage** depend on the DBMS.

### 11.1. Temporary Tables vs. CTEs

A CTE:

```sql
WITH recent_orders AS (
    SELECT *
    FROM orders
    WHERE created_at >= CURRENT_DATE - INTERVAL '7 days'
)
SELECT *
FROM recent_orders;
```

lives strictly within one statement. It has no session-level lifetime.

A temporary table is a named object referenced across multiple statements within its permitted scope.

### 11.2. Temporary Tables vs. Permanent Staging Tables

Permanent staging tables can be shared across sessions/workers, though they require job/request partitioning, cleanup, permissions, and isolation.

Temporary tables isolate names and data per session cleanly, yet are unsuitable for distributed multi-worker jobs or pooled connections that switch sessions.

---

## 12. PostgreSQL Temporary Tables

PostgreSQL supports:

```sql
CREATE TEMPORARY TABLE temp_selected_customers (
    customer_id BIGINT PRIMARY KEY,
    reason TEXT
);
```

`TEMP` and `TEMPORARY` are equivalent when creating temporary tables.

### 12.1. Session Scope

PostgreSQL temporary tables are visible only inside the session that created them. Other sessions cannot see or access them.

```sql
INSERT INTO temp_selected_customers(customer_id, reason)
VALUES (1, 'manual review');

SELECT *
FROM temp_selected_customers;
```

### 12.2. ON COMMIT PRESERVE ROWS

This is the default behavior:

```sql
CREATE TEMP TABLE temp_keep (
    id INTEGER
)
ON COMMIT PRESERVE ROWS;
```

When a transaction commits, rows remain in the temporary table until the session ends or the table is dropped/truncated.

### 12.3. ON COMMIT DELETE ROWS

```sql
CREATE TEMP TABLE temp_clear (
    id INTEGER
)
ON COMMIT DELETE ROWS;
```

After `COMMIT`, all rows are deleted while the table definition remains in the session.

### 12.4. ON COMMIT DROP

```sql
CREATE TEMP TABLE temp_one_tx (
    id INTEGER
)
ON COMMIT DROP;
```

After transaction commit, the temporary table is dropped. If created inside a transaction that rolls back, creation rolls back too under PostgreSQL transactional DDL.

### 12.5. Pattern Using ON COMMIT DELETE ROWS

```sql
BEGIN;

CREATE TEMP TABLE temp_order_ids (
    order_id BIGINT
) ON COMMIT DELETE ROWS;

INSERT INTO temp_order_ids(order_id)
VALUES (1001), (1002);

SELECT o.*
FROM orders AS o
JOIN temp_order_ids AS t USING (order_id);

COMMIT;
```

After `COMMIT`, `temp_order_ids` still exists in the session, but is empty.

### 12.6. Temporary Schemas

PostgreSQL places temporary relations in a session-specific temp schema. A temporary table can shadow a permanent table of the same name when name resolution checks the temp schema first.

To prevent mistakes, schema-qualify permanent tables in critical queries and avoid ambiguous temporary table names.

### 12.7. Indexes and Constraints

You can create indexes and constraints on temporary tables; their lifetimes match the temporary table.

If temporary data is large, indexing speeds up subsequent joins at the cost of load/build time. Measure on realistic workloads.

---

## 13. MySQL Temporary Tables

MySQL syntax:

```sql
CREATE TEMPORARY TABLE temp_selected_customers (
    customer_id BIGINT PRIMARY KEY,
    reason VARCHAR(100)
);
```

### 13.1. Session/Connection Scope

Temporary tables are visible only in the creating session and drop automatically when the session closes.

Two connections can simultaneously create `temp_selected_customers` without collision because scopes are isolated per session.

### 13.2. Shadowing Permanent Tables

If a permanent table shares the same name in the database, the session's temporary table shadows it during name resolution.

This can redirect queries unexpectedly onto the temporary table. Use distinct temporary prefixes and manage sessions carefully.

### 13.3. Temporary Table DDL and Rollback Are Separate Issues

MySQL exempts `CREATE TEMPORARY TABLE` and `DROP TEMPORARY TABLE` from causing an implicit commit like ordinary DDL.

However, creating or dropping a temporary table still does not roll back like transactional DDL. Example:

```sql
START TRANSACTION;

CREATE TEMPORARY TABLE temp_demo (
    id INT
);

ROLLBACK;
```

`ROLLBACK` does not necessarily remove the created temporary table. Verify state inside the same session.

### 13.4. Temporary Table Data and Storage Engines

DML on temporary tables depends on storage-engine transaction semantics. InnoDB temporary tables support transactional data rollbacks per engine rules; that still does not make `CREATE`/`DROP TEMPORARY TABLE` rollbackable.

### 13.5. Indexes

MySQL supports indexes and primary keys on temporary tables. Add indexes only when queries benefit; avoid excessive indexing for write-once, scan-once tables.

### 13.6. Connection Pools

When a request returns a connection to a pool, the underlying session is often reused. Temporary tables can survive across requests if the physical connection stays open.

Explicitly drop/clean up temporary tables or configure pool session resets. Never assume logical `close()` terminates the physical database session.

---

## 14. SQL Server Temporary Tables

SQL Server has two common forms.

### 14.1. Local Temporary Tables: #name

```sql
CREATE TABLE #selected_customers (
    customer_id BIGINT PRIMARY KEY,
    reason NVARCHAR(100)
);
```

Names begin with one `#`. Local temporary tables are generally visible only to the creating session; SQL Server stores metadata/data in `tempdb` and cleans them up per lifecycle rules.

### 14.2. Global Temporary Tables: ##name

```sql
CREATE TABLE ##shared_work (
    customer_id BIGINT,
    worker_name NVARCHAR(100)
);
```

Names begin with `##`. Global temporary tables are visible to other sessions; lifetime depends on the creating session and active referencing sessions per SQL Server rules.

Never use global temp tables as shared queues without designing concurrency, permissions, and cleanup.

### 14.3. Scope Inside Stored Procedures

A local temp table created inside a stored procedure normally drops when the procedure exits. A temp table created in an outer scope remains accessible to nested inner procedures per scoping rules.

This helps multi-step procedures, though names and scopes must be controlled across nested calls.

### 14.4. Transactions with Temp Tables

SQL Server supports transactions for many operations on temporary tables, including DML and standard DDL.

Example:

```sql
CREATE TABLE #temp_demo(id INT);

BEGIN TRANSACTION;

INSERT INTO #temp_demo(id) VALUES (1);

ROLLBACK TRANSACTION;

SELECT * FROM #temp_demo;
```

The temp table still exists in the session, while the `INSERT` inside the transaction rolled back.

### 14.5. Connection Pooling

A local temp table can linger on a physical session held in a connection pool. Drivers/pools may reset some session state upon return, yet you should never rely blindly on every pool config cleaning up all session objects.

Use clean naming, drop/clean up explicitly in `finally`/transactions, and test pool behavior.

---

## 15. Oracle Global Temporary Tables (GTT)

Oracle provides **Global Temporary Tables**. The table name and definition persist as permanent database objects, while row data is isolated per session or transaction.

Example:

```sql
CREATE GLOBAL TEMPORARY TABLE temp_selected_customers (
    customer_id NUMBER PRIMARY KEY,
    reason VARCHAR2(100)
)
ON COMMIT DELETE ROWS;
```

### 15.1. ON COMMIT DELETE ROWS

The session's rows are cleared upon transaction commit. The table definition persists.

### 15.2. ON COMMIT PRESERVE ROWS

```sql
CREATE GLOBAL TEMPORARY TABLE temp_keep_rows (
    id NUMBER
)
ON COMMIT PRESERVE ROWS;
```

Rows stay visible in the session across commits until the session ends or rows are deleted.

### 15.3. "Global" Does Not Mean Shared Data

A Global Temporary Table has a **global definition**, yet private per-session data. Session A cannot see temporary rows inserted by Session B.

### 15.4. DDL Creating a GTT Still Triggers Implicit Commit

`CREATE GLOBAL TEMPORARY TABLE` is DDL. It obeys Oracle's implicit commit rules; never mix it into a DML transaction expecting to roll everything back.

### 15.5. Indexes and Constraints

Indexes can be created on GTTs, with index entries scoped alongside the temporary data. Check limits and rules for indexes and constraints in your Oracle version.

### 15.6. Private Temporary Tables

Oracle 18c+ introduced Private Temporary Tables with dedicated naming and lifetimes, typically requiring a configured prefix (commonly `ORA$PTT_`).

Definitions can have transaction or session duration depending on Oracle syntax. This feature differs from traditional GTTs and depends on version.

---

## 16. SQLite Temporary Tables

SQLite supports:

```sql
CREATE TEMP TABLE selected_customers (
    customer_id INTEGER PRIMARY KEY,
    reason TEXT
);
```

`TEMP`/`TEMPORARY` creates the table inside the connection's `temp` database.

### 16.1. Connection Scope

Temporary tables exist only within the connection that created them. Other connections cannot see them.

When the connection closes, temporary tables are cleaned up with the connection's `temp` database.

### 16.2. No Server-Side Global Temp Tables

SQLite has no server-side global temporary tables like SQL Server. The `temp` database belongs strictly to the connection.

### 16.3. Transactions

`CREATE TEMP TABLE` and normal SQLite DDL can participate in transactions. If created inside a transaction that rolls back, the table creation rolls back too.

### 16.4. Connection Pools

If a connection is reused, temporary tables remain attached to that connection after a request finishes unless dropped. Clean up before returning connections to a pool or enforce reset hooks.

### 16.5. Temp Store

SQLite may keep temporary data in memory or on disk depending on compile options, `PRAGMA temp_store`, and size. Never assume temporary tables live solely in RAM.

---

## 17. Temporary Table Comparison Table

| DBMS | Typical Syntax | Data Scope | Behavior After COMMIT | Auto-Cleanup |
| --- | --- | --- | --- | --- |
| PostgreSQL | `CREATE TEMP TABLE` | Session | `PRESERVE` default; `DELETE ROWS`; `DROP` per `ON COMMIT` | On session end or `DROP` |
| MySQL | `CREATE TEMPORARY TABLE` | Session/connection | Data follows engine transactions; create/drop doesn't roll back | When session closes |
| SQL Server | `CREATE TABLE #x` / `##x` | Local session; global multi-session | Table and data follow transactions/scope | Local by scope/session; global by lifecycle/refs |
| Oracle | `CREATE GLOBAL TEMPORARY TABLE` | Session-private data | `DELETE ROWS` or `PRESERVE ROWS` | Data per tx/session; definition persists |
| SQLite | `CREATE TEMP TABLE` | Connection | Table/data persist until drop/close unless DDL rolled back | When connection closes |

**Do not stop at the word `TEMPORARY`.** Ask separately how long the definition lives, how long the data lives, which sessions see it, and how `COMMIT`/`ROLLBACK` affect each.

---

## 18. Four Distinct Lifetimes to Separate

Every temporary table poses four independent questions:

1. **Definition lifetime:** how long does the table schema definition exist?
2. **Data lifetime:** how long do rows inside the table remain?
3. **Visibility scope:** which sessions or connections can see it?
4. **Transaction behavior:** how do `COMMIT` and `ROLLBACK` affect both DDL and DML?

Examples:

- PostgreSQL `ON COMMIT DELETE ROWS`: definition persists for the session; rows clear on commit.
- Oracle GTT `ON COMMIT PRESERVE ROWS`: table definition persists permanently in the database; session-private rows survive commit.
- MySQL `TEMPORARY TABLE`: session-scoped definition, yet `CREATE`/`DROP` cannot roll back even though they skip standard implicit commit.
- SQL Server `#temp`: local to session/procedure scope; DML can roll back.
- SQLite `TEMP`: connection-scoped definition; DDL participates in transactions.

Asking only "does the temp table disappear on commit?" misses half the semantics.

---

## 19. Connection Pools and Temporary Tables: A Subtle Bug Source

Web applications normally borrow connections from a pool:

```java
try (Connection connection = dataSource.getConnection()) {
    // Execute queries
}
```

`Connection.close()` on a pooled connection typically returns the logical handle to the pool rather than closing the physical database session immediately.

### 19.1. Failure Scenario

1. Request A borrows physical connection C1.
2. A creates temporary table `temp_work`.
3. A returns C1 to the pool without dropping it.
4. Request B borrows the same physical connection C1.
5. B finds `temp_work` still present, possibly with leftover rows.
6. B crashes with "table already exists" or reads stale data.

### 19.2. Mitigations

- Create and drop temp tables within an explicitly managed scope.
- Use clear naming conventions avoiding collisions.
- Truncate/clear temp data before reuse if reusing intentionally.
- Run rollback/commit and cleanup inside `finally` blocks.
- Understand your pool/driver's session-reset behavior.
- Run integration tests with a real connection pool, not just one standalone connection.

### 19.3. Never Rely Solely on close()

Never assume calling `Connection.close()` drops temp tables on the physical session if the pool simply returns idle connections to a pool list.

### 19.4. Never Clean Up While Later Queries Still Need the Data

If a temp table feeds subsequent queries in the same transaction, dropping it too early breaks those queries. Tie temp-table lifetimes accurately to workflow boundaries.

---

## 20. Post-Error Behavior: Never Assume Every DBMS Rolls Back Identically

When the third statement in a migration fails, the final state depends on:

- Is DDL transactional?
- Did an implicit commit occur earlier?
- Is autocommit on or off?
- Did the error happen before or after a commit point?
- Is DDL atomic/crash-safe?
- Which session owns temporary tables?
- Is temporary data transaction-bound?
- Did the client drop the connection before receiving the commit response?

### 20.1. PostgreSQL Transactional DDL

For transaction-capable DDL, if any statement errors inside a transaction, the transaction enters an aborted state. Subsequent statements fail until you `ROLLBACK` or roll back to a prior savepoint.

### 20.2. MySQL Implicit Commit

DDL may have committed earlier DML already. If DDL succeeds and a later step errors, `ROLLBACK` cannot undo the already-committed DDL.

### 20.3. Oracle Implicit Commit

DML before DDL may already have committed before DDL ran. If DDL succeeds, it commits; if DDL fails, DML committed prior to DDL still cannot roll back.

### 20.4. SQL Server

Errors can leave a transaction active, doomed, or auto-rolled back depending on error severity, `XACT_ABORT`, and settings. Check `XACT_STATE()` and `@@TRANCOUNT`—never guess.

### 20.5. SQLite

If an error happens inside a transaction, either only the failing statement rolls back or the whole transaction rolls back depending on error type. Check the SQLite error code and transaction state; never assume every error rolls back the entire transaction automatically.

---

## 21. Autocommit: A Frequently Misunderstood Boundary

JDBC normally enables autocommit by default on newly opened `Connection`s per the JDBC spec.

When autocommit is on, each statement commits as its own transaction per driver/DBMS behavior, excluding transaction-control commands and special cases.

### 21.1. Disable Autocommit to Manage Transactions

```java
connection.setAutoCommit(false);

try {
    // Multiple SQL statements
    connection.commit();
} catch (SQLException ex) {
    connection.rollback();
    throw ex;
}
```

### 21.2. Implicit-Commit DDL Can Break Code Assumptions

If your code:

1. Disables autocommit.
2. Updates a row.
3. Runs MySQL/Oracle DDL triggering an implicit commit.
4. Hits an error in a later step.
5. Calls `connection.rollback()`.

then `rollback()` cannot undo the DML that was implicitly committed before the DDL.

### 21.3. Never Toggle Autocommit Manually Inside a Transaction Framework

If Spring, JTA, or an ORM manages transactions, calling `setAutoCommit` directly can break transaction boundaries or throw errors. Let the transaction manager control boundaries.

### 21.4. Autocommit State After Pool Reset

Pools may reset connection flags upon return. Never rely on leftover state from prior requests; verify transaction manager and pool configuration.

---

## 22. SAVEPOINTs and Limits by DBMS

`SAVEPOINT` creates a rollback point inside an active transaction.

PostgreSQL/SQLite and compatible engines:

```sql
BEGIN;

UPDATE demo_accounts
SET balance = balance - 100
WHERE account_id = 1;

SAVEPOINT after_debit;

UPDATE demo_accounts
SET balance = balance + 100
WHERE account_id = 2;

ROLLBACK TO SAVEPOINT after_debit;

COMMIT;
```

After `COMMIT`, only changes before the savepoint persist.

### 22.1. Savepoints Cannot Cross Implicit Commits

In MySQL and Oracle, if DDL causes an implicit commit, earlier savepoints are cleared along with the committed transaction. You can no longer roll back to them.

### 22.2. SQL Server Savepoints

SQL Server uses:

```sql
SAVE TRANSACTION after_debit;
ROLLBACK TRANSACTION after_debit;
```

Names and syntax differ from PostgreSQL. When a transaction is doomed (`XACT_STATE() = -1`), rolling back to a savepoint is disallowed; you must roll back the entire transaction.

### 22.3. Savepoints Are Not Independent Transactions

Savepoints do not commit data and do not create independent nested transactions with separate durability. The outermost `COMMIT`/`ROLLBACK` determines final durability.

---

## 23. Locking and DDL Concurrency

DDL typically acquires metadata/schema locks. While one transaction holds the lock, other queries or DDL statements queue behind it.

### 23.1. PostgreSQL

`ALTER TABLE` can require strong locks (`ACCESS EXCLUSIVE`), held until transaction end. Long-running DDL transactions stall other queries.

### 23.2. MySQL

DDL requires metadata locks (`MDL`). An open transaction reading or writing the table holds an MDL that blocks `ALTER TABLE`; conversely, a waiting DDL request can block new queries behind it.

### 23.3. SQL Server

Schema modification locks (`Sch-M`) block queries referencing the object. Online index operations reduce contention yet do not eliminate all locking.

### 23.4. Oracle

DDL and DML have dedicated metadata/lock behaviors; implicit commit on DDL does not mean schema changes bypass locks.

### 23.5. SQLite

SQLite permits only one writer at a time under its journal/WAL locking model; schema changes acquire write locks and can fail with `SQLITE_BUSY`.

### 23.6. Strategies

- Keep migrations short.
- Run heavy DDL during low-traffic windows when appropriate.
- Set lock timeouts explicitly.
- Monitor long-running or idle-in-transaction sessions.
- Estimate index-build and table-rewrite durations.
- Use online/concurrent operations where supported and understand their limits.
- Never run heavy DDL from ordinary web request handlers.

---

## 24. Migration Failing Mid-Way: Step-by-Step Walkthrough

Suppose a migration has three steps:

```sql
ALTER TABLE app.orders
ADD COLUMN source_code TEXT;

UPDATE app.orders
SET source_code = 'legacy'
WHERE source_code IS NULL;

CREATE INDEX orders_source_code_idx
ON app.orders(source_code);
```

What happens if `CREATE INDEX` fails?

### 24.1. PostgreSQL Inside One Transaction

```sql
BEGIN;

ALTER TABLE app.orders
ADD COLUMN source_code TEXT;

UPDATE app.orders
SET source_code = 'legacy'
WHERE source_code IS NULL;

CREATE INDEX orders_source_code_idx
ON app.orders(source_code);

COMMIT;
```

If standard `CREATE INDEX` fails, the transaction enters an aborted state; rollback removes the new column, updated rows, and index together.

If using `CREATE INDEX CONCURRENTLY`, it cannot run inside a transaction block; split the step out and plan recovery explicitly.

### 24.2. MySQL

`ALTER TABLE` implicitly commits. Any earlier DML commits beforehand; the subsequent `UPDATE` commits per autocommit/transaction settings; `CREATE INDEX` is DDL and triggers another implicit commit.

When index creation fails, the column already exists and backfill rows may already be committed. Recovery must inspect the catalog and resume from actual state.

### 24.3. Oracle

`ALTER TABLE` triggers implicit commit. The column exists, the subsequent DML runs in its own transaction, and `CREATE INDEX` commits again. Index failure does not remove the added column.

### 24.4. SQL Server

If all three steps execute inside a supporting transaction and error handling rolls back the entire transaction, both schema and DML revert cleanly—subject to `XACT_ABORT`, DDL command rules, and error severity.

### 24.5. SQLite

Standard DDL and DML steps can execute in one transaction. When an error triggers a full transaction rollback, earlier schema and data changes revert together.

### 24.6. Lesson

**You cannot design one identical rollback strategy for migrations across every DBMS.** You must know whether DDL implicitly commits, is transactional, or includes commands forbidden inside transactions.

---

## 25. Idempotency and Migration Ledgers

Migration runners typically track applied migrations in a ledger table:

```sql
CREATE TABLE schema_migrations (
    version VARCHAR(100) PRIMARY KEY,
    checksum VARCHAR(128) NOT NULL,
    applied_at TIMESTAMP NOT NULL
);
```

Once a migration finishes per runner rules, it records the version.

### 25.1. Never Mark a Migration Applied Before All Steps Complete

If the ledger records the version before DDL finishes, subsequent runs will skip a half-applied migration.

### 25.2. Non-Transactional DDL Produces Partial States

On MySQL or Oracle, a migration may execute several DDL statements and fail on a later step. Even if the ledger does not record success, the next run cannot assume the database is back at its starting state.

### 25.3. Idempotency Is More Than Adding IF NOT EXISTS

For example:

```sql
ALTER TABLE app.orders
ADD COLUMN IF NOT EXISTS source_code TEXT;
```

avoids an error if the column already exists in PostgreSQL. However, it does not verify that the existing column has the expected type, nullability, default, or backfilled data.

### 25.4. Inspect Actual State

Before re-running:

- Does the column exist?
- Does its type match?
- Does the index exist and is it valid?
- Do constraints match expected definitions?
- How far did backfilling progress?
- Did the migration ledger record the version?
- Are writers already writing into the new schema?

### 25.5. Checksums and Immutable Migrations

Migration tools store checksums to detect edits to previously applied files. Never modify an already-applied migration file without following the tool's explicit checksum/version repair workflow.

---

## 26. Expand–Migrate–Contract for Safe Schema Rollouts

Production schema changes can be split into phases.

### Phase 1 — Expand

Add the new structure compatibly alongside old code:

```sql
ALTER TABLE app.orders
ADD COLUMN source_code TEXT;
```

Depending on DBMS, check whether this requires online/instant/in-place options or locks for your version.

### Phase 2 — Migrate / Backfill

Backfill existing data in batches:

```sql
UPDATE app.orders
SET source_code = 'legacy'
WHERE source_code IS NULL;
```

On large tables, batch updates, track progress, and avoid giant transactions when workload forbids long locks.

### Phase 3 — Switch Application

Deploy updated application code reading and writing `source_code`. Controlled dual-read/dual-write periods and consistency checks may be required.

### Phase 4 — Contract

Once all legacy instances stop referencing old structures, drop obsolete columns, indexes, or constraints:

```sql
ALTER TABLE app.orders
DROP COLUMN old_source;
```

This is a destructive schema operation; ensure backups, dependency checks, and rollback plans are ready.

### 26.1. Why Not Do Everything in One Migration?

Multiple application instances run different versions during rollouts. Dropping an old column before all old binaries shut down breaks live traffic.

### 26.2. Application Rollback Differs From Database Rollback

You can roll back an application binary, yet redeploying old code cannot restore dropped columns or deleted data.

Maintain backward compatibility and separate data-recovery plans.

---

## 27. DDL in Migration Tools: Transaction Policies

Migration frameworks typically offer per-migration or per-statement transaction toggles.

Conceptual example:

```text
Migration A:
  transactional = true
  - ALTER TABLE ...
  - UPDATE ...

Migration B:
  transactional = false
  - CREATE INDEX CONCURRENTLY ...
```

Exact flag names depend on the tool; this is a conceptual illustration.

### 27.1. PostgreSQL

Mark migrations containing `CREATE INDEX CONCURRENTLY` as non-transactional if the migration tool requires it. Other steps can stay transactional.

### 27.2. MySQL

Never rely on a migration runner's `transactional` flag to make `ALTER TABLE` transactional. The runner opens a transaction, yet the MySQL server still implicitly commits on DDL.

### 27.3. Oracle

Separate DDL from DML that needs rollback. Migration runners cannot force standard Oracle DDL to roll back with DML.

### 27.4. SQL Server / SQLite

You can leverage transactional DDL within supported limits, while still accounting for special non-transactional commands and doomed-transaction states.

### 27.5. Runner and Database Must Share One Contract

Migration tools may update ledgers in separate transactions or use advisory/metadata locks. Read both the tool's documentation and DBMS docs together; never assume the runner magically resolves partial DDL states.

---

## 28. DDL and Autocommit in JDBC

Java example:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (Statement st = connection.createStatement()) {
        st.execute("""
            CREATE TABLE app.migration_demo (
                id BIGINT PRIMARY KEY
            )
            """);

        connection.commit();
    } catch (SQLException ex) {
        connection.rollback();
        throw ex;
    }
}
```

### 28.1. PostgreSQL

Standard transaction-capable DDL rolls back cleanly. Still, disallowed commands cannot run inside a transaction block; JDBC `setAutoCommit(false)` does not override server limits.

### 28.2. MySQL / Oracle

Implicit-commit DDL commits the open transaction. Calling `rollback()` inside `catch` cannot undo DML committed prior to DDL.

### 28.3. SQL Server

DDL is normally transactional, though errors can doom the transaction; check transaction state and `XACT_ABORT`.

### 28.4. SQLite

Standard DDL rolls back inside transactions; handle lock/constraint errors per driver and transaction state.

### 28.5. Never Surprise Your Transaction Manager

With Spring `@Transactional`, JTA, or an ORM, never inject implicit-commit DDL into DML workflows without knowing how the framework reacts when the DBMS commits behind its back.

---

## 29. Temporary Tables in JDBC: Keep the Same Connection

A common bug:

1. Connection A creates a temporary table.
2. The application closes A.
3. The application opens Connection B.
4. Queries the temporary table on B.
5. The database reports "table does not exist."

Temporary tables are normally bound to a session/connection, so Connection B is a different session.

### 29.1. Correct: Hold the Same Connection

```java
try (Connection connection = dataSource.getConnection()) {
    try (Statement st = connection.createStatement()) {
        st.execute("""
            CREATE TEMP TABLE temp_ids (
                id BIGINT PRIMARY KEY
            )
            """);
    }

    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO temp_ids(id) VALUES (?)")) {
        ps.setLong(1, 10L);
        ps.executeUpdate();
    }

    try (Statement st = connection.createStatement();
         ResultSet rs = st.executeQuery(
             "SELECT id FROM temp_ids")) {
        while (rs.next()) {
            System.out.println(rs.getLong(1));
        }
    }
}
```

`CREATE TEMP TABLE` here fits PostgreSQL/SQLite/MySQL-like dialects (MySQL uses `TEMPORARY`), while types and DDL must be adapted for SQL Server/Oracle.

### 29.2. If Repositories Acquire Separate Connections

A `createTempTable` method acquiring its own connection and `queryTempTable` acquiring another connection will not see the same temporary table.

When multiple repository methods share a temporary table, pass the transaction-bound connection through the framework or manage transactions explicitly.

### 29.3. ORMs May Swap Connections

If ORM connection release modes or transaction boundaries change, temporary tables can vanish mid-flow. Test with production pool and ORM settings.

---

## 30. Temporary Tables at Scale: Indexes, Statistics, and Cleanup

Temporary tables are not free.

### 30.1. Indexes

If a temporary table holds millions of IDs joined repeatedly, indexing helps. For a few dozen rows scanned once, index creation costs more than it saves.

### 30.2. Statistics

Optimizers rely on statistics to pick plans. How and when statistics are gathered on temporary tables varies across DBMSs.

### 30.3. Cleanup

- `DROP` when finished.
- `DELETE`/`TRUNCATE` rows per DBMS semantics.
- Avoid holding sessions with huge temp tables idle in pools unnecessarily.
- Monitor `tempdb`/temp tablespaces/temp files and quotas.
- Watch for open transactions pinning temp storage or locks.

### 30.4. Do Not Use Temp Tables to Evade Durable Data Modeling

If multiple workers share job state, a permanent staging table with `job_id`, `tenant_id`, `status`, `created_at`, and a retention cleanup policy is a better fit.

---

## 31. Are Temporary Tables Private Storage?

Temporary tables isolate rows per session, yet should not automatically be treated as a secure vault for secrets.

Consider:

- Read permissions on `tempdb`/temp tablespaces.
- WAL, redo, and transaction logs.
- Backups and crash recovery artifacts.
- Temp files spilled to disk.
- Session reuse through connection pools.
- SQL query logging and tracing.
- Users/roles able to create shadowing objects.
- Access via routines or views.

For sensitive data, apply proper access policies, masking, retention, and encryption. `TEMP` does not mean "never written to disk" or "unreadable."

---

## 32. TRUNCATE, DELETE, and DROP: Differences in Failure Handling

Three commonly confused commands:

| Command | Effect | Can It Roll Back? |
| --- | --- | --- |
| `DELETE FROM table` | Deletes rows matching predicate | Depends on DBMS/engine/transaction |
| `TRUNCATE TABLE` | Empties table per DBMS semantics | Varies dramatically across DBMSs |
| `DROP TABLE` | Removes table object | Transactional in some DBMSs, implicit commit in others |

### 32.1. PostgreSQL

Standard `DELETE`, `TRUNCATE`, and `DROP TABLE` can all participate in transactions and roll back.

### 32.2. MySQL

`DELETE` on InnoDB rolls back. `TRUNCATE` and `DROP TABLE` are DDL causing implicit commits and do not roll back like DML.

### 32.3. SQL Server

`DELETE`, `TRUNCATE TABLE`, and `DROP TABLE` can participate in transactions normally; permissions, foreign keys, replication, and table types may impose limits.

### 32.4. Oracle

`DELETE` rolls back before `COMMIT`. `TRUNCATE` and `DROP TABLE` are DDL with implicit commits; standard `ROLLBACK` cannot undo them.

### 32.5. SQLite

`DELETE` and transaction-supported schema/table operations can roll back. Check individual statements, journal modes, and locking.

**Never replace `DELETE` with `TRUNCATE` just "for speed" if your workflow requires rollback.**

---

## 33. DDL Errors and Connection State

After an `SQLException`, a connection may be:

- Still inside an active transaction.
- Inside an aborted/doomed transaction.
- Already implicitly committed.
- Closed or disconnected.
- Ambiguous as to whether the server committed or the client merely lost the response.

### 33.1. PostgreSQL Aborted Transactions

After any error inside a PostgreSQL transaction, subsequent statements fail until `ROLLBACK` or rolling back to a savepoint.

```sql
BEGIN;

SELECT 1 / 0;

SELECT 2; -- Transaction remains in aborted state

ROLLBACK;
```

### 33.2. SQL Server Transaction State

Check `XACT_STATE()` and `@@TRANCOUNT` to determine whether a transaction exists and remains committable.

### 33.3. MySQL / Oracle Implicit Commits

After DDL, earlier transactions may already be committed. Calling `connection.rollback()` cannot undo committed work.

### 33.4. Disconnection During COMMIT

If a client sends `COMMIT` and the connection drops before receiving the response, the outcome is ambiguous to the client: the server may have committed while the reply was lost.

Critical migrations and data workflows need idempotency, ledgers, and server-state verification after reconnect.

---

## 34. Building a Recovery Plan After a Failed Migration

A recovery runbook typically includes:

### Step 1 — Stop the Migration Runner

Never let automated retries keep running blindly before inspecting schema state.

### Step 2 — Record Database and Version Context

- DBMS and exact version.
- Current database/schema.
- Migration version and checksum.
- Connection and session settings.
- Full error message, `SQLState`, and vendor error code.

### Step 3 — Inspect Actual Catalog State

Check catalogs and schemas:

- Do target tables/columns exist?
- Are indexes present and valid/usable?
- Were constraints created?
- Do temporary tables linger in sessions?
- How far did backfill updates get?
- Did the ledger record the migration?

### Step 4 — Determine Commit Boundaries

Identify which statements implicitly committed, which were transactional, which ran under autocommit, and which ledger updates succeeded.

### Step 5 — Choose Resume, Repair, or Rollback

- **Resume:** partial state is valid and remaining steps are safe to run.
- **Repair:** fix drift via a new controlled migration.
- **Rollback:** only when the DBMS and data permit true rollback.
- **Restore:** when data/schema cannot be repaired via compensating migrations.

### Step 6 — Verify Data and Application Compatibility

Ensure running code matches actual schema state. Never deploy binaries expecting columns or indexes that do not exist yet.

### Step 7 — Record the Outcome

Migration ledgers, audit logs, and incident records must reflect true final state—never mark a partial run as succeeded.

---

## 35. Compensating Migrations: Fixing Forward with New Changes

For non-rollbackable DDL, you normally need a **compensating migration** rather than `ROLLBACK`.

For example, MySQL/Oracle already added a column:

```sql
ALTER TABLE app.orders
ADD COLUMN source_code VARCHAR(50);
```

If reverting is chosen, a new migration can run:

```sql
ALTER TABLE app.orders
DROP COLUMN source_code;
```

Do this only when:

- The column holds no data that must be kept.
- Applications no longer read or write the column.
- No views, indexes, triggers, or constraints depend on it.
- Backups and recovery plans are verified.

### 35.1. Not Every Change Has an Inverse

If a migration normalized values, dropped an old column, or merged rows, a reverse migration cannot restore the original data.

### 35.2. Back Up Data Before Destructive DDL

Before destructive `DROP`/`ALTER` statements, take verifiable snapshots/exports and test restoration procedures.

### 35.3. Rolling Forward Is Often Safer

In production, adding a clean forward-fix migration is usually clearer than hacking an already partially executed migration file. Always base the decision on actual catalog state and backward compatibility.

---

## 36. Online DDL and Minimizing Downtime

Several DBMSs offer online, concurrent, or in-place DDL options to reduce blocking.

PostgreSQL example:

```sql
CREATE INDEX CONCURRENTLY orders_created_at_idx
ON app.orders(created_at);
```

MySQL offers algorithm and lock clauses on supported `ALTER TABLE`s:

```sql
ALTER TABLE app.orders
ADD INDEX orders_created_at_idx(created_at),
ALGORITHM=INPLACE,
LOCK=NONE;
```

Availability and preconditions depend on version, storage engine, alteration type, and table structure. SQL Server provides online index operations depending on edition/version/index type; Oracle offers extensive online DDL options; SQLite has different constraints.

### 36.1. Online Does Not Mean Zero Locks

Even online operations can take brief locks at start/end, acquire metadata locks, consume temp space, or spike I/O and CPU.

### 36.2. Concurrent Does Not Mean Transactional

PostgreSQL `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block. Never confuse `CONCURRENTLY` with "can roll back."

### 36.3. Pre-Flight Checks

- Engine version and edition.
- Table and index types.
- Disk headroom.
- Estimated build duration.
- Lock timeouts.
- Replica lag.
- WAL/binlog/redo volume.
- Cleanup plan for invalid/failed indexes.
- Deployment window and rollback plan.

---

## 37. Temp Table vs. CTE vs. Permanent Staging Table

| Criterion | CTE | Temporary Table | Permanent Staging |
| --- | --- | --- | --- |
| Scope | Single statement | Session/connection/transaction per DBMS | Across sessions and jobs |
| Intermediate storage | Within query execution; optimizer decides | Dedicated temp object | Durable table object |
| Reused across statements | Not directly | Yes | Yes |
| Dedicated indexes | Not like a table | Possible | Yes |
| Shared across workers | No | Usually no (except global temp) | Yes, with locks/job scoping |
| Cleanup | End of statement | End of scope/session or explicit | Requires job/retention policy |
| Permissions | Source object permissions | Temp/DBMS privileges | Table, tenant, and job permissions |
| Best fit | Short multi-step queries | Session-scoped intermediate data | ETL, long workflows, multi-worker jobs |

### 37.1. Choose a CTE When

- Logic spans only a single query.
- You want to organize a query into readable steps.
- Results do not need reuse across multiple statements.

### 37.2. Choose a Temporary Table When

- Intermediate results must persist across multiple statements.
- Data belongs strictly to one session/connection.
- You need indexes or incremental updates on intermediate rows.
- You can guarantee keeping the same connection and proper cleanup.

### 37.3. Choose a Permanent Staging Table When

- Multiple workers must access the same dataset.
- Long jobs must resume after process restarts.
- Audits, progress tracking, and retries are required.
- Connections can change between workflow steps.
- Per-job permissions, retention, and cleanup are required.

---

## 38. Cross-Database DDL Migration Design Checklist

Before deploying, answer:

1. What are the exact DBMS and version?
2. Which storage engine is in use?
3. Is the DDL statement transactional?
4. Does it trigger implicit commits before or after?
5. Is atomic DDL supported?
6. Is the statement forbidden inside transaction blocks?
7. What is the JDBC/framework autocommit state?
8. Does the transaction manager account for DBMS implicit commits?
9. What locks does the DDL require?
10. Are online/concurrent options available?
11. Is there a risk of full table rewrites or long index builds?
12. Can the migration be safely re-run?
13. If step N fails, what exact schema state remains?
14. When does the migration ledger record the version?
15. Are checksums and migration locks enabled?
16. Is there a resume, repair, or compensating plan?
17. Are backups taken and restores tested?
18. Are older app binaries compatible with the expanded schema?
19. Are temporary tables session- or transaction-scoped?
20. Do connection pools retain temporary tables across requests?
21. How do `COMMIT`/`ROLLBACK` affect definitions vs. data separately?
22. Have negative failure tests been run after injecting errors?

---

## 39. Practice Exercises with Solutions

Exercises primarily use PostgreSQL, then compare behavior across DBMSs. Practice in an isolated database; never test implicit-commit migrations against real data.

### Exercise 1. PostgreSQL Transactional DDL

```sql
BEGIN;
CREATE TABLE ddl_practice(id INTEGER);
ROLLBACK;
```

**Answer:** For standard `CREATE TABLE` in PostgreSQL, the table rolls back and no longer exists.

### Exercise 2. PostgreSQL ALTER TABLE Inside a Transaction

```sql
BEGIN;
ALTER TABLE demo_accounts ADD COLUMN marker TEXT;
ROLLBACK;
```

**Answer:** The `marker` column added by this transaction is rolled back and absent.

### Exercise 3. Can CREATE INDEX CONCURRENTLY Run Inside a Transaction Block?

**Answer:** No. PostgreSQL forbids it inside a transaction block. Run it in a non-transactional migration step and inspect index validity if it fails.

### Exercise 4. MySQL UPDATE Then ALTER TABLE Then ROLLBACK

**Answer:** `ALTER TABLE` triggers an implicit commit; the prior `UPDATE` has already been committed before DDL runs. `ROLLBACK` afterward cannot revert the `UPDATE`.

### Exercise 5. Does Atomic DDL Mean Rollbackable?

**Answer:** No. Atomic DDL ensures crash-safe atomicity across dictionary/storage within supported limits; transactional DDL is what permits rolling back inside a user transaction.

### Exercise 6. Oracle UPDATE Then CREATE TABLE Then ROLLBACK

**Answer:** Oracle commits the active transaction before executing DDL, so the `UPDATE` is committed. A successful `CREATE TABLE` also commits per Oracle rules; `ROLLBACK` afterward undoes neither.

### Exercise 7. SQL Server CREATE TABLE in a Transaction

**Answer:** Standard `CREATE TABLE` participates in transactions and rolls back cleanly, subject to special command restrictions and post-error transaction state.

### Exercise 8. SQLite CREATE TABLE Then ROLLBACK

**Answer:** Standard `CREATE TABLE` rolls back cleanly inside an SQLite transaction.

### Exercise 9. PostgreSQL ON COMMIT DELETE ROWS

```sql
CREATE TEMP TABLE t(id INT) ON COMMIT DELETE ROWS;
INSERT INTO t VALUES (1);
COMMIT;
```

**Answer:** The temporary table remains in the session, while its rows are deleted upon commit.

### Exercise 10. PostgreSQL ON COMMIT DROP

**Answer:** The temporary table is dropped after `COMMIT` of the transaction that created/used it per config. It is no longer queryable in the session afterward.

### Exercise 11. PostgreSQL Default ON COMMIT

**Answer:** `PRESERVE ROWS`; rows persist across `COMMIT` until the session ends or the table is dropped or truncated.

### Exercise 12. MySQL Temporary Table After ROLLBACK CREATE

**Answer:** `CREATE TEMPORARY TABLE` does not trigger an implicit commit like normal DDL, yet `CREATE TEMPORARY TABLE` itself cannot roll back; check inside the same session.

### Exercise 13. Does a MySQL Temporary Table Exist on Another Connection?

**Answer:** No. It belongs strictly to the creating session.

### Exercise 14. How Do SQL Server #temp and ##temp Differ?

**Answer:** `#temp` is a local temporary table visible to its owning session/scope; `##temp` is a global temporary table visible across multiple sessions per SQL Server lifecycle rules.

### Exercise 15. Oracle GTT ON COMMIT PRESERVE ROWS

**Answer:** The table definition persists in the database; session-private rows remain across `COMMIT` until the session closes or rows are deleted.

### Exercise 16. What Does "Global" Mean in Global Temporary Table?

**Answer:** The table schema definition is shared globally at the database level, while row data stays isolated per session or transaction—not shared across all sessions.

### Exercise 17. Are SQLite TEMP Tables Shared Across Connections?

**Answer:** No. They are bound strictly to the connection that created them.

### Exercise 18. Does Connection.close() With a Pool Drop Temp Tables?

**Answer:** Never assume so. Logical close usually returns the connection to the pool; the physical session and temp table can survive unless explicit cleanup or session reset runs.

### Exercise 19. CTE vs. Temp Table?

**Answer:** CTEs fit single-statement logic; temp tables fit intermediate datasets reused across multiple statements within the same scope.

### Exercise 20. When to Use Permanent Staging?

**Answer:** When multiple workers/sessions must share data, jobs must resume/audit across restarts, or connections may change between steps.

### Exercise 21. MySQL Migration Fails on the Last Step

**Answer:** Do not blindly re-run. Inspect columns, backfilled data, indexes, and the ledger to determine where implicit commits occurred, then resume or apply a compensating migration.

### Exercise 22. PostgreSQL Transaction Fails Mid-DDL

**Answer:** The transaction enters an aborted state; you must `ROLLBACK` or roll back to a savepoint before running further commands.

### Exercise 23. SQL Server XACT_STATE = -1

**Answer:** The transaction is active yet uncommittable (doomed); you must roll back the entire transaction.

### Exercise 24. Can SAVEPOINT Roll Back Across Oracle DDL?

**Answer:** No. Implicit commits on DDL invalidate prior savepoints.

### Exercise 25. How Do DELETE and TRUNCATE Differ in Recovery?

**Answer:** Semantics and rollback capabilities vary by DBMS. PostgreSQL, SQL Server, and SQLite can roll back both normally; MySQL `TRUNCATE` and Oracle `TRUNCATE` are DDL with implicit commits.

### Exercise 26. CREATE INDEX CONCURRENTLY Fails in PostgreSQL

**Answer:** Inspect catalogs and index status. An `INVALID` index may remain; never retry blindly without checking and cleaning up.

### Exercise 27. What Does MySQL 8.0 Atomic DDL Protect?

**Answer:** Atomicity/crash safety of supported DDL across dictionary and storage metadata—not rollback inside user transactions.

### Exercise 28. Do Temporary Tables With Sensitive Data Always Stay in RAM?

**Answer:** No. Depending on DBMS, temp store, data volume, engine, and configuration, rows can spill to disk, logs, or temporary tablespaces.

### Exercise 29. Why Shouldn't One Repository Method Create a Temp Table and Another Method Acquire a New Connection to Query It?

**Answer:** Temporary tables are scoped to a session/connection; the second method may borrow a different session where the table does not exist.

### Exercise 30. Client Disconnects Right After COMMIT

**Answer:** The commit outcome is ambiguous to the client. Reconnect and verify data/ledger state using an operation ID or migration version; design for idempotency rather than retrying blindly.

---

## 40. Summary

DDL, transactions, and temporary tables are closely linked yet cannot be inferred from one another:

- PostgreSQL allows most standard DDL to roll back inside transactions, while forbidding specific commands like `CREATE INDEX CONCURRENTLY` inside transaction blocks.
- MySQL triggers implicit commits on many DDL statements. Atomic DDL is not transactional DDL; `CREATE`/`DROP TEMPORARY TABLE` follow special rules.
- SQL Server supports transactions for most standard DDL, yet errors can leave transactions uncommittable; `XACT_STATE()` identifies transaction state.
- Oracle DDL normally commits before and after succeeding, so `ROLLBACK` undoes neither DDL nor DML committed beforehand.
- SQLite supports transactions for most standard DDL, while `PRAGMA` and special commands follow separate rules.
- Temporary tables vary in lifecycle and scope—session, connection, transaction, or procedure scope—so separate definition lifetime from data lifetime.
- Connection pools reuse physical sessions, allowing temp tables and session state to linger after logical `close()`.
- When migrations fail, inspect actual catalog state, implicit commit boundaries, ledgers, objects, and data before resuming or repairing.
- Atomic DDL, transactional DDL, autocommit, and crash recovery are distinct guarantees.
- Expand–migrate–contract, idempotent migrations, and compensating migrations keep schema deployments safe.

**Takeaway:** Before writing migrations or using temporary tables, establish **DBMS/version, transaction boundaries, implicit commits, rollback behavior, definition/data lifetimes, and connection scope**. When DDL fails, never assume the database reverted automatically; verify actual state and recover according to your engine's exact semantics. This keeps migrations predictable, safe to operate, and free of unexpected partial schema or data changes.
