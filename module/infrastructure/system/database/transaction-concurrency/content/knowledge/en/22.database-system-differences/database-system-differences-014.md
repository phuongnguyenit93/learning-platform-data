# Fragile Assumptions When Migrating an Application to Another DBMS

Migrating an application from PostgreSQL to MySQL, SQL Server, or Oracle often starts with changing SQL syntax, data types, and connection strings. Yet the harder part lies in the assumptions the application relied on regarding **transactions, isolation, locks, concurrency errors, and commit timing**. Two DBMSs can accept equivalent SQL yet produce different execution schedules, lock scopes, and observed outcomes.

An application can run reliably on the old DBMS because an implicit assumption happened to hold: a read query did not block writers, a `SELECT` saw newly committed data, a deadlock error automatically rolled back the entire transaction, a unique constraint permitted multiple `NULL` values, or a DDL statement could roll back. After migrating to another system, that assumption may fail, leading to blocking, deadlocks, lost updates, duplicate records, aborted transactions, or inconsistent reads.

Therefore, migration must examine **semantics** before syntax. Identify exactly what guarantees the application requires, then map them to the target DBMS's corresponding mechanisms. Identical isolation level names do not prove identical implementations; similarly named locking hints do not guarantee identical lock scopes or waiting behavior.

## 1. Why Can the Same Application Behave Differently After Migration?

Each DBMS has its own lock manager, MVCC/version store, optimizer, transaction manager, and error rules. Those differences directly affect the ordering of concurrent operations.

For instance, a request executes:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 42;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42;

COMMIT;
```

The application might implicitly assume that:

- `SELECT` locks the row until the transaction ends.
- Another transaction cannot read or modify the same row meanwhile.
- If contention occurs, the DBMS waits rather than returning an error.
- When `UPDATE` fails, the entire transaction automatically rolls back.
- `COMMIT` makes data immediately visible on every read node.

None of these assumptions holds across all DBMSs and all isolation levels. For example, in many MVCC configurations, an ordinary `SELECT` does not lock rows to block writers; if locking before modification is needed, you must use a locking read or an atomic update statement. An error can roll back the whole transaction in one DBMS while rolling back only the statement in another configuration. Committing on the primary also does not mean every read replica has already replayed the change.

## 2. Identical Isolation Level Names Do Not Mean Identical Semantics

The SQL standard isolation levels are Read Uncommitted, Read Committed, Repeatable Read, and Serializable. A DBMS can implement these levels using locks, row versions, snapshots, or combinations of techniques.

| DBMS | Typical Behavior at Default Level | Items to Verify During Migration |
|---|---|---|
| PostgreSQL | `READ COMMITTED`; each statement normally gets its own snapshot | `REPEATABLE READ` is snapshot isolation; `SERIALIZABLE` uses SSI and can abort transactions |
| MySQL InnoDB | `REPEATABLE READ` is typically default; consistent reads use a read view | Snapshot reads and locking reads behave differently; gap/next-key locks depend on isolation, indexes, and access paths |
| SQL Server | Typically `READ COMMITTED`; can use locks or row versions depending on `READ_COMMITTED_SNAPSHOT` | Know RCSI and `ALLOW_SNAPSHOT_ISOLATION`; `SNAPSHOT` is a separate choice; `SERIALIZABLE` uses key-range locks |
| Oracle | Statement-level `READ COMMITTED` is the common default | `SERIALIZABLE` uses transaction-level snapshots; update conflicts can return `ORA-08177` |

The table above describes common behavior only. Versions, database configuration, sessions, drivers, and connection pools can override defaults. During migration, read actual configurations of both the old and new systems rather than looking solely at isolation level names in code.

### 2.1. Read Committed Does Not Always Read the Same Way

In PostgreSQL, a statement under Read Committed typically sees transactions committed before that statement began. Two consecutive `SELECT`s in the same transaction can observe two different states if another transaction commits in between.

In SQL Server, Read Committed can be implemented via shared locks or row versions depending on the `READ_COMMITTED_SNAPSHOT` option. With locking, read queries can wait on writers; with row versioning, readers read matching versions with much less blocking against writers.

In Oracle, Read Committed provides statement-level read consistency via undo. Each statement sees its own consistent snapshot.

Consequently, an application moving from SQL Server with RCSI enabled to PostgreSQL or vice versa can change blocking behavior even though both declare `READ COMMITTED`.

### 2.2. Repeatable Read Can Permit Different Anomalies

In PostgreSQL, Repeatable Read uses a stable transaction snapshot and can allow write skew. Two transactions reading the same condition and writing different rows can both commit if there is no direct write-write conflict.

InnoDB under Repeatable Read combines consistent reads with locking behavior such as gap/next-key locking for certain locking reads and writes. An ordinary `SELECT` and `SELECT ... FOR UPDATE` do not read in the same way.

SQL Server has a separate Snapshot Isolation based on row versioning and write-conflict detection; traditional Repeatable Read uses locks to hold read rows without protecting every interval against phantoms like Serializable.

Oracle Repeatable Read is not provided under the same standard naming set as PostgreSQL/MySQL; Oracle generally uses Read Committed and Serializable with its own semantics. You cannot simply replace a `REPEATABLE READ` config string and assume equivalent behavior.

## 3. Autocommit and Transaction Boundaries Can Differ

One of the riskiest assumptions is thinking every SQL statement automatically belongs to the same transaction or commits identically across all environments.

Autocommit can be controlled by:

- DBMS or session settings.
- JDBC/ODBC drivers or ORM providers.
- Framework transaction managers.
- Connection pools when lending and returning connections.
- Per-request or per-worker configuration.

For example, JDBC normally initializes connections in autocommit mode; calling `setAutoCommit(false)` groups subsequent statements into a transaction until commit/rollback. Many MySQL clients also enable autocommit by default. Yet applications should never infer runtime state from an interactive admin tool's behavior.

### 3.1. One Statement May Have Already Committed Before the Next Runs

If autocommit is enabled, these two statements can be two independent transactions:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42;

INSERT INTO order_item(order_id, product_id, quantity)
VALUES (900, 42, 1);
```

If the `UPDATE` commits and the `INSERT` fails, inventory decreased even though no order item was created. The application thought the two operations were atomic, yet in reality they split into two transactions.

Use explicit transactions for operations that must commit or roll back together:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity > 0;

-- Verify exactly one row was updated.

INSERT INTO order_item(order_id, product_id, quantity)
VALUES (900, 42, 1);

COMMIT;
```

`BEGIN`/`COMMIT` is common syntax, yet transaction-start syntax, driver APIs, and DDL rules can differ. Verify whether the framework automatically opens transactions to avoid improper nested transactions.

### 3.2. Connection Pools Can Retain Session State

A connection returned to a pool can still carry isolation level, schema, timezone, autocommit, temporary tables, or session variables from a prior request if the pool fails to reset cleanly. The next request receives that connection and runs under unexpected settings.

When switching DBMSs or drivers, verify:

- Does the pool roll back unfinished transactions before returning connections?
- Is autocommit reset to the expected state?
- Are isolation levels and session settings reset?
- Are any session variables, temporary objects, or roles left behind?
- Is a single connection ever shared concurrently by multiple requests?

Never use a connection pool as a place to store business state. Transaction state must have a clear lifecycle and end before the connection is reused.

## 4. Ordinary SELECT Is Not a Locking Read in Every DBMS

Applications may assume that reading a row means holding a lock preventing other transactions from modifying it. That assumption is usually false in MVCC systems.

Example:

```sql
SELECT quantity
FROM inventory
WHERE product_id = 42;
```

In PostgreSQL, MySQL InnoDB, Oracle, and SQL Server's row-versioning modes, an ordinary read query can fetch an appropriate data version without holding a shared row lock blocking writers until the end of the transaction.

If the application must read and then update based on the value read, use one of these approaches:

- Conditional atomic update, such as `UPDATE ... WHERE quantity >= :needed`.
- Optimistic locking with a version column.
- Locking reads such as `SELECT ... FOR UPDATE` where supported by the DBMS.
- Lock hints or key-range locks in the DBMS's syntax.
- Serializable when invariants depend on multiple rows or predicates.

Do not add locks simply because of "read-then-write" if the operation can be expressed as a single atomic update. Yet never omit protection when a rule spans multiple rows.

## 5. Lock Syntax and Lock Scope Are Not Portable

DBMSs have their own syntax and rules for requesting locks.

| Requirement | PostgreSQL | MySQL InnoDB | SQL Server | Oracle |
|---|---|---|---|---|
| Lock rows for update | `FOR UPDATE` | `FOR UPDATE` | Typically hints like `UPDLOCK`/`XLOCK` inside a transaction | `FOR UPDATE` |
| Fail immediately if locked | `NOWAIT` | `NOWAIT` in supported versions | `NOWAIT` via lock hint such as `NOWAIT`/timeout syntax | `NOWAIT` |
| Skip locked rows | `SKIP LOCKED` | `SKIP LOCKED` in supported versions | `READPAST` in certain queue patterns | `SKIP LOCKED` |
| Range/predicate protection | SSI predicate tracking in Serializable | Gap/next-key locks under conditions | Key-range locks in Serializable | Own locking and read-consistency mechanisms |

Cells in this table are only conceptual equivalents by intent, not one-to-one syntax replacements. For instance, SQL Server `READPAST` is not completely equivalent to `SKIP LOCKED`: it has constraints around lock types and isolation settings and may not skip page locks. PostgreSQL SIREAD predicate locks in SSI are not gap locks blocking inserts; they track dependencies that may later abort a transaction.

### 5.1. The Same Query Can Lock Different Scopes Due to Indexes

InnoDB can use gap/next-key locks when executing a locking read over an index range under Repeatable Read. If a suitable index is missing, the access path widens and lock footprint grows.

SQL Server Serializable can use key-range locks on indexes. An index seek can protect a narrow band; a wide scan widens the protected range.

PostgreSQL SSI can record SIREAD locks at tuple, page, or relation level depending on access path and predicate-lock management. This is conflict tracking, not conventional blocking locks.

During migration, inspect actual execution plans and lock diagnostics on the target DBMS. Never assume an old index plays the same role or creates the same lock footprint when a new optimizer selects a different plan.

## 6. Phantoms and Range Protection Differ

Locking existing rows does not automatically prevent another transaction from inserting new rows matching the query predicate. Example:

```sql
SELECT *
FROM reservation
WHERE room_id = 8
  AND starts_at < :requested_end
  AND ends_at > :requested_start;
```

If T1 finds no reservations, T2 can insert an overlapping reservation. `SELECT FOR UPDATE` on an empty result set does not necessarily lock the empty space across all DBMSs.

Systems handle phantoms differently:

- InnoDB can use gap/next-key locks on suitable indexes.
- SQL Server Serializable can use key-range locks.
- PostgreSQL Serializable uses SSI to track dependencies and may abort a transaction.
- Other DBMSs or isolation modes have their own rules.

If the business rule is "no two overlapping reservations," prefer a specialized constraint if supported by the DBMS, such as PostgreSQL exclusion constraints. Otherwise, design guard rows, proper range locks, or Serializable. Never run a `SELECT` check followed by `INSERT` as if it automatically prevents races.

## 7. Deadlocks and Concurrency Errors Have Different Codes

Applications often catch a generic exception and retry all errors. This might appear to work on the old DBMS yet break on the new DBMS because error codes and rollback scopes differ.

Common codes include:

| DBMS | Error | Common Code | Handling Notes |
|---|---|---|---|
| PostgreSQL | Deadlock detected | SQLSTATE `40P01` | Transaction aborted; roll back/reset connection to clean state and retry full unit if safe |
| PostgreSQL | Serialization failure | SQLSTATE `40001` | Retry entire transaction on a fresh snapshot |
| PostgreSQL | Lock not available | SQLSTATE `55P03` | May involve `NOWAIT`/lock timeout; check policy before retrying |
| MySQL InnoDB | Deadlock found | Error 1213 | InnoDB rolls back the victim transaction; retry transaction with limits |
| MySQL InnoDB | Lock wait timeout | Error 1205 | By default may roll back only the statement depending on config; never assume transaction always rolled back |
| SQL Server | Deadlock victim | Error 1205 | Victim transaction is rolled back; retry entire unit of work |
| SQL Server | Lock request timeout | Error 1222 | Statement timed out; transaction may still remain active depending on context |
| Oracle | Deadlock detected | ORA-00060 | Involved statement rolled back; application must handle transaction according to actual state |
| Oracle | Cannot serialize access | ORA-08177 | Serializable transaction cannot continue; retry per Oracle rules |

Error codes, transaction states, and rollback scopes can vary by version, driver, and configuration. Applications should classify via SQLSTATE/vendor code and inspect transaction state rather than matching text error messages.

### 7.1. Retries Must Re-Run the Entire Unit of Work

If a write decision depends on previously read data, retrying only the final statement uses stale values. After a deadlock victim or serialization failure, normally roll back the transaction, start a fresh transaction, re-read state, and recompute the decision.

Never retry indefinitely. Use retry caps, deadlines, jittered backoff, and idempotency for external effects. If multiple layers retry concurrently, database call counts multiply.

## 8. Savepoints and Rollback Scopes Are Not Uniform

Savepoints mark a position in a transaction for partial rollback. Yet how DBMSs handle errors after a savepoint and different statement types varies.

PostgreSQL marks the transaction aborted after most statement errors; the application must roll back to a savepoint or roll back the entire transaction before continuing. SQL Server provides `SAVE TRANSACTION`, yet certain errors render the transaction uncommittable; check `XACT_STATE()`. MySQL InnoDB supports savepoints, yet deadlocks normally roll back the entire victim transaction; default lock wait timeouts may roll back only the statement. Oracle supports savepoints and `ROLLBACK TO SAVEPOINT`; deadlocks can roll back only the deadlocking statement while the remaining transaction still requires handling.

SQL Server example:

```sql
BEGIN TRANSACTION;

SAVE TRANSACTION before_optional_step;

-- Perform an operation that may fail.

-- When appropriate, roll back to savepoint:
ROLLBACK TRANSACTION before_optional_step;

COMMIT TRANSACTION;
```

This snippet does not mean every error permits continuing to commit. On SQL Server, check `XACT_STATE()` before deciding to continue; on other DBMSs, use their corresponding APIs and semantics. Never port an exception handler containing `ROLLBACK TO SAVEPOINT` without checking post-error transaction state.

## 9. DDL Can Commit Transactions Unexpectedly

A migration script or admin job might assume DDL runs inside a transaction and rolls back alongside DML. This assumption differs across DBMSs.

| DBMS | General DDL Behavior |
|---|---|
| PostgreSQL | Many DDL statements can run in transactions and roll back; a few commands are forbidden inside transaction blocks or carry special restrictions |
| MySQL | Many DDL statements cause implicit commits; transactional DDL depends on statement type and version |
| Oracle | Many DDL statements perform implicit commits before and after executing |
| SQL Server | Many DDL statements can run inside transactions, with exceptions and per-statement/feature limits |

For example, if a script runs `ALTER TABLE` and then `INSERT`s seed data and fails, PostgreSQL can roll back supported transactional DDL too; MySQL or Oracle may have implicitly committed before the error occurred. As a result, the schema already changed even though the script reported failure.

For schema migrations:

- Split DDL and DML into steps with explicit state tracking.
- Never assume one transaction wraps every statement.
- Design migrations to be re-runnable or include state-check steps.
- Inspect locks required by DDL and wait times on loaded tables.
- Use expand/contract strategies for schema changes during rolling deployments.

## 10. Constraints Can Differ in Semantics

### 10.1. CHECK Constraints and DBMS Versions

Older MySQL versions accepted `CHECK` syntax without enforcing the constraint; MySQL began enforcing `CHECK` constraints in versions 8.0.16 and later. Moving from PostgreSQL or SQL Server to an older MySQL release can leave an application believing data is protected while the DBMS ignores the rule.

PostgreSQL does not allow standard `CHECK` constraints to query subqueries or other tables; many DBMSs restrict CHECK to row-level expressions as well. Never use custom functions querying other tables to fake cross-table constraints, because concurrency and invalidation are not properly guarded.

### 10.2. NULLs in UNIQUE Constraints

DBMSs do not always treat `NULL` in unique constraints identically:

- PostgreSQL by default treats `NULL` values as distinct in unique constraints; `NULLS NOT DISTINCT` is available on supported versions.
- MySQL generally permits multiple `NULL`s in a unique index.
- SQL Server standard unique indexes treat duplicate `NULL`s on the same key as duplicates under index rules; filtered unique indexes can restrict uniqueness to non-NULL values.
- Oracle unique constraints allow multiple rows with NULLs under Oracle's semantics; composite keys follow specific rules when some columns are NULL.

Thus, `UNIQUE(email)` may permit different numbers of NULL rows after switching DBMSs. If business rules require an email, declare `NOT NULL` explicitly. If you need "unique when present, allowing multiple unset rows," model and test it using the target DBMS's appropriate index/constraint feature.

### 10.3. Deferrable Constraints

PostgreSQL and Oracle support deferring certain constraint checks until the end of the transaction (`DEFERRABLE`/`SET CONSTRAINTS`). SQL Server and MySQL do not provide equivalent deferrable constraint semantics for common constraints.

A workflow updating two rows with mutually referencing foreign keys may rely on deferred constraints in the old system yet fail when ported to a system without them. You may need to reorder inserts/updates, use nullable staging states, add a finalization step, or redesign relationships.

Never confuse deferred constraints with Serializable. Deferring validation timing does not automatically prevent race conditions across concurrent transactions.

### 10.4. Partial/Filtered Indexes

PostgreSQL supports partial indexes with predicates; SQL Server supports filtered indexes. MySQL lacks general partial-index syntax, though generated columns or alternative index designs can cover some cases. Oracle offers function-based indexes and its own options.

If a unique partial index enforces "only one active session per account," translate that semantics to the target DBMS's mechanism. Simply dropping the index because syntax differs removes concurrency protection.

## 11. Sequences, Identity Columns, and Auto-Generated Values

Applications sometimes assume generated IDs are gapless or rolled back when a transaction fails. That assumption is unsafe on almost every DBMS.

- PostgreSQL sequences do not roll back allocated values; failed transactions still leave gaps.
- MySQL `AUTO_INCREMENT` can leave gaps from rollbacks, caching, or concurrency.
- SQL Server `IDENTITY` can leave gaps after rollbacks, restarts, or caching behavior.
- Oracle sequences are transaction-independent objects; `NEXTVAL` values are never returned on rollback.

Auto-generated IDs should be treated as identifiers, not gapless business sequence numbers. If regulatory sequential invoice numbers are required, build a dedicated numbering design with concurrency control and rollback rules; never rely on default identity/sequence columns.

## 12. Lock Escalation, Row Versioning, and Hot Rows

SQL Server performs lock escalation from many fine-grained locks to a table lock under certain conditions. PostgreSQL has no equivalent row-to-table lock escalation mechanism. InnoDB manages row/index locks and can build a large lock footprint from range scans or missing indexes. Oracle uses row-level locking and its own mechanisms.

If an application relied on "locking only a few rows," migrating to another DBMS can cause a transaction to scan/lock more rows or trigger escalation. Independent transactions start blocking each other even though the SQL text did not change.

Measure:

- Number of rows and index entries read/locked.
- Lock waits and deadlocks by table/index/resource.
- Actual execution plans.
- Rate of long transactions and concurrently held locks.
- Presence of escalation or range locks.

Never raise lock timeouts by default as a fix. Longer timeouts may just make requests stall longer and hold connections longer. Reduce lock footprint or adjust transaction design instead.

## 13. SKIP LOCKED, NOWAIT, and Queue Workers Are Not Fully Equivalent

A queue may use `SKIP LOCKED` so multiple workers claim different rows. Across DBMSs, equivalent syntax and semantics can differ.

- PostgreSQL, supported versions of MySQL InnoDB, and Oracle provide the `SKIP LOCKED` locking clause with their own restrictions.
- SQL Server commonly uses `READPAST` with lock hints for queue patterns. `READPAST` does not skip every lock type and is not a one-to-one replacement for `SKIP LOCKED`.
- `NOWAIT` raises an error when a lock cannot be acquired immediately; `SKIP LOCKED` skips conflicting rows and continues searching.

Even after porting the claim query, applications still need leases, tokens, retries, and idempotency. Row locks only prevent two workers from claiming simultaneously while the transaction holds locks. After commit, ownership must be represented by state and lease timestamps in the data.

Never use `SKIP LOCKED` for reports requiring all matching rows: returned results are intentionally incomplete.

## 14. ORMs Can Mask Database Differences

ORMs abstract object-relational mapping, but they do not eliminate DBMS concurrency differences.

Points to inspect:

- Does the ORM open transactions per request or only around individual operations?
- When does flushing occur: before queries, at commit, or only on explicit calls?
- What SQL/hints does a pessimistic lock mode translate into on the target DBMS?
- Is the optimistic version column updated by every write path?
- Do bulk DML operations synchronize the persistence context?
- Where is isolation level configured: driver, transaction manager, or database default?
- How does the ORM map DBMS exceptions into application exception types?
- Does the connection pool reset session state and roll back open transactions?

For instance, JPA `LockModeType.PESSIMISTIC_WRITE` may translate to `FOR UPDATE` on one DBMS and lock hints on another. Lock scope, timeouts, and provider error handling can differ. Inspect the actual generated SQL and database behavior rather than reading only entity annotations.

## 15. Time, Collation, and Data Types Also Affect Concurrency

Data type differences can change indexes and search predicates, thereby changing lock footprints.

- String comparisons depend on collation, case sensitivity, accent sensitivity, and locale rules.
- Implicit type casts can prevent predicates from using indexes as expected.
- Differing timestamp precisions can make two seemingly distinct values equal or vice versa.
- Booleans, decimals, UUIDs, and binary types vary in representation and comparison rules.
- Timezones and UTC/local-time storage choices can shift range predicates.

For example, a unique constraint on email may treat `User@example.com` and `user@example.com` as duplicates under one collation yet distinct under another. If an application relied on the old DBMS's case sensitivity, migration can introduce unexpected unique conflicts or allow business duplicates.

These differences are not purely data-representation issues. When indexes are built under a new collation or type, the optimizer can pick a different access path and change the lock footprint.

## 16. Read Replicas and Synchronous Replication Have Their Own Semantics

Applications may assume commits on the primary are immediately readable from any replica. That is false for asynchronous replication, and even synchronous replication requires checking exact acknowledgment guarantees.

Distinguish between:

- Log sent to the replica.
- Log received/written to relay or WAL storage.
- Log replayed/applied so read queries can see it.
- Primary confirming commit to the client.

Different synchronous replication modes wait for different milestones. A setting waiting only for the replica to receive the log does not guarantee the replica has applied the data. When read-your-writes is required, route to the primary or pass a commit token/LSN/GTID and wait until the replica replays up to that point.

A transaction on a replica protects only the snapshot on that node; it does not form a distributed transaction with the primary. Never route statements of the same transaction across multiple different replicas.

## 17. Timeouts and Cancellations Have No Single Universal Meaning

An application may have connection timeouts, statement timeouts, lock timeouts, transaction timeouts, and request deadlines. DBMSs and drivers do not necessarily enforce them at the same scope.

| Timeout Type | Questions to Verify |
|---|---|
| Connection timeout | Bounds only new TCP/auth connections, or also waiting to borrow from the pool? |
| Lock timeout | Cancels only the statement or rolls back the whole transaction? |
| Statement timeout | Does the transaction remain open after the statement is canceled? |
| Transaction timeout | Supported by the DBMS or managed by the application? |
| Client/request deadline | When the client disconnects, does the driver cancel the statement and roll back? |
| Idle transaction timeout | Does the DBMS automatically terminate idle open transactions? |

If the client times out while SQL keeps running on the database, a retry can launch a duplicate transaction while the first is still executing. Confirm cancellation reaches both driver and DBMS; when commit outcome is uncertain, query with an idempotency key before resending side effects.

## 18. DDL, Indexes, and Zero-Downtime Deployments

Creating indexes or altering schemas on loaded tables can acquire strong locks and impact live traffic. "Online" or "concurrent" syntax differs across DBMSs:

- PostgreSQL offers `CREATE INDEX CONCURRENTLY` with the restriction that it cannot run inside a normal transaction block.
- MySQL/InnoDB offers algorithm and lock modes for online DDL depending on operation and version.
- SQL Server supports certain online index operations depending on edition and index type.
- Oracle offers online options for certain operations under specific conditions.

Never replace `CREATE INDEX CONCURRENTLY` with a standard `CREATE INDEX` in a production migration without evaluating locks and runtime. Nor should you assume online DDL is completely lock-free; there are still phases requiring locks or limiting conditions.

For rolling deployments, consider expand/contract:

1. Add new columns or structures compatibly with old code.
2. Deploy application versions capable of reading/writing both forms during transition.
3. Backfill data in small checkpointed batches.
4. Shift traffic to the new structure.
5. Drop the old structure only after confirming zero remaining old callers.

These steps shrink heavy lock durations and keep new code from depending on unready schemas.

## 19. Checklist of Assumptions to Verify Before Migration

| Application Assumption | Why It Can Break | How to Verify |
|---|---|---|
| Same-named isolation levels behave identically | DBMSs use different locking, MVCC, or snapshot models | Run concurrency tests reproducing dirty/non-repeatable/phantom/write skew |
| `SELECT` locks rows | MVCC reads may acquire no shared row locks | Inspect lock diagnostics; test concurrent writers |
| `FOR UPDATE` locks the same scope | Indexes and locking syntax differ | Inspect execution plans and lock footprints |
| Empty query result means nobody can insert | Non-existent rows are not automatically locked in all DBMSs | Test two transactions concurrently checking and inserting |
| Deadlocks and timeouts both roll back transactions | Rollback scope differs by error and DBMS | Inspect transaction state after each error code |
| Retrying one statement is enough | Decisions may rest on a stale snapshot | Retry the entire transaction in tests |
| Autocommit behaves identically | Driver/session/framework may change state | Inspect actual JDBC/ODBC/provider and pool config |
| DDL can roll back | MySQL/Oracle implicitly commit many DDL statements | Test mid-migration failure against a data copy |
| CHECK is always enforced | Older MySQL versions parsed CHECK without enforcing it | Verify server version and test inserting violating rows |
| UNIQUE handles NULL identically | NULL semantics differ across DBMSs | Test multiple NULLs and composite unique keys |
| Sequences have no gaps | Sequences/identity values normally do not roll back | Test rollbacks and restarts; never use IDs as business sequence numbers |
| SKIP LOCKED equals READPAST | Skipped lock types and isolation rules differ | Run multiple workers and test fairness/duplicate claims |
| Primary commits are immediately readable on replicas | Replication lag and apply position | Test read-after-write using commit tokens |
| ORM refresh always sees latest data | Snapshots and caches can still be stale | Test with fresh contexts, isolation levels, and cache on/off |
| Timeout means the query stopped | Cancellation may not reach the DBMS | Monitor database sessions/queries after client timeouts |

## 20. Building a Migration Concurrency Test Suite

Sequential unit tests rarely uncover transaction differences. You need tests using multiple independent connections, controlling operation order with barriers or latches to construct exact contention schedules.

### 20.1. Testing lost updates

1. T1 and T2 both read the initial version or quantity.
2. Both compute a new value.
3. Let T1 write and commit first.
4. Let T2 write afterward.
5. Verify optimistic locking, atomic updates, or locks prevent silent overwrites.

### 20.2. Testing write skew

1. T1 and T2 both read an aggregate condition.
2. T1 and T2 update two different rows.
3. Both attempt to commit.
4. Verify constraints, guard rows, or Serializable preserve the invariant.

### 20.3. Testing phantoms/ranges

1. T1 reads a range or confirms no rows match a predicate.
2. T2 inserts or updates a row so it matches the predicate.
3. T1 reads again or commits.
4. Verify target isolation semantics and range/predicate protection mechanisms.

### 20.4. Testing deadlocks and rollback errors

1. T1 locks A and waits on B.
2. T2 locks B and requests A.
3. Verify the DBMS detects the deadlock and selects a victim.
4. Inspect transaction state, connection state, and data after the error.
5. Verify full-transaction retry does not duplicate external side effects.

### 20.5. Testing queue workers

1. Multiple workers claim a batch concurrently.
2. Verify no job is owned by two workers simultaneously under the lease protocol.
3. Kill a worker after claim but before completion.
4. Wait for lease expiration and re-claim.
5. Let the stale worker return and confirm tokens/fencing stop it from overwriting the new claim.
6. Verify old jobs, low-priority jobs, and low-traffic tenants do not suffer starvation.

### 20.6. Run on the Exact Production Version and Configuration

Tests must use the exact engine, major version, default isolation, extensions, collation, indexes, driver, and configuration of the target environment. Testing against a different version or default configuration does not prove production behavior.

## 21. Safe Migration Strategy

A migration process should start from the application's data and transaction contract, not merely a list of SQL statements.

1. **Inventory business invariants.** Explicitly state rules that must hold across rows, transactions, or services.
2. **Document current concurrency assumptions.** Isolation levels, autocommit, lock modes, timeouts, retries, transaction boundaries, and replica routing.
3. **Measure old DBMS behavior.** Capture execution plans, lock graphs, deadlock logs, transaction durations, and replication behavior.
4. **Map to the target DBMS.** Identify equivalent constraints, locking reads, range protection, versioning, and error codes.
5. **Refactor code by semantics.** Use atomic updates, version columns, guard rows, or Serializable where appropriate.
6. **Audit ORM/driver/pool.** Verify transaction boundaries, flushing, exception mapping, and connection resets.
7. **Run concurrency tests.** Reproduce lost updates, write skew, phantoms, deadlocks, timeouts, retries, and queue contention.
8. **Test schema migrations.** Verify DDL transactionality, online indexing, implicit commits, and rollback/roll-forward plans.
9. **Monitor shadow/canary traffic.** Compare error rates, lock waits, latency, transaction aborts, and business outcomes before cutting over all traffic.
10. **Prepare rollback and reconciliation.** Define how to recover data if new semantics produce violations or divergent results.

## 22. Example: Porting a Booking Operation Across DBMSs

Suppose an application must ensure no two overlapping reservations exist for the same room. The current implementation simply checks with `SELECT` and then `INSERT`s:

```sql
BEGIN;

SELECT count(*)
FROM reservation
WHERE room_id = :room_id
  AND starts_at < :requested_end
  AND ends_at > :requested_start;

-- If count = 0 then INSERT.

COMMIT;
```

This is a race if two transactions both observe `count = 0`. On the old DBMS, the application may have been accidentally protected by a range lock from a specific isolation level and index. After migration, the exact same SQL may no longer lock that interval, allowing two overlapping reservations to commit together.

Protection options to choose from:

- PostgreSQL: an exclusion constraint on `room_id` and the time range; or Serializable if rules are more complex.
- SQL Server: Serializable with key-range locks on a suitable index, or an equivalent guard-row/constraint design.
- MySQL InnoDB: locking reads on a suitable index range under verified isolation and access path; or a guard row keyed by `room_id` to provide an explicit synchronization point.
- Oracle: lock a resource/room row or use Serializable transactions under Oracle semantics, with proper error handling and retries.

No single SQL query produces the same lock footprint across all four DBMSs. Port the invariant—"no overlapping time intervals"—and then choose the target DBMS's appropriate mechanism.

## 23. Key Points to Remember

- DBMS migration changes transaction and concurrency semantics, not just SQL syntax.
- Same-named isolation levels can use snapshots, row versions, locks, or different combinations of mechanisms.
- Autocommit, transaction boundaries, and session state are influenced by drivers, ORMs, frameworks, and connection pools.
- Ordinary `SELECT`s do not necessarily lock rows; locking reads and lock scopes differ across DBMSs.
- Gap/next-key locks, key-range locks, and PostgreSQL SSI predicate tracking serve related goals yet are not mechanically equivalent.
- Deadlocks, lock timeouts, and serialization failures carry different error codes, transaction states, and rollback scopes; retries must classify accurately and usually re-run the whole transaction.
- DDL can implicitly commit or be forbidden inside transactions depending on the DBMS; schema migrations must be tested for mid-run failures.
- CHECK, UNIQUE with NULLs, deferrable constraints, partial indexes, sequences/identity, and data types differ in semantics.
- `SKIP LOCKED` and `READPAST` are not one-to-one drop-in equivalents; queues still require leases, tokens, and idempotency.
- ORMs do not hide database differences: inspect generated SQL, flushing, optimistic/pessimistic locking, exception mapping, and caching.
- Read replicas experience replication lag; committing on the primary does not automatically ensure replicas have applied the data.
- Migration test suites must reproduce concurrency schedules using multiple connections at the exact production version and configuration.

When migrating DBMSs, preserve the invariants and behaviors your application truly needs rather than trying to keep an old configuration or SQL query unchanged. Verifying with concurrency tests, lock diagnostics, and transaction timelines exposes broken assumptions early—before they become data corruption or production incidents.
