# SAVEPOINT and Partial Work Rollback

## 1. What Problem Does SAVEPOINT Solve in the Transaction Lifecycle?

A database transaction often contains multiple operations that must be evaluated as a unit. When an error occurs, the simplest approach is to discard everything with `ROLLBACK`. Yet not every step in a workflow carries equal weight: some steps must succeed, while a secondary step can be skipped without invalidating the final business outcome.

A **SAVEPOINT** is a marker inside a transaction. After creating the marker, the application can attempt additional operations. If that group of operations fails or misses a desired condition, the **`ROLLBACK TO SAVEPOINT`** command undoes the database changes made after the marker while preserving earlier changes so the transaction can continue.

For example, an import workflow has three parts:

1. Create the import job record, **mandatory**.
2. Add supplementary classification tags, **skippable if a tag is duplicated**.
3. Write the core data lines, **mandatory**.

If adding tags fails, the application can roll back to a SAVEPOINT placed before part 2, skip the tags, and continue to part 3. Afterward, the outer transaction must still **`COMMIT`** for the job record and core lines to be confirmed.

~~~text
BEGIN
  |
  +-- [A] Create mandatory job record
  |
  +-- SAVEPOINT optional_tags
  |      |
  |      +-- [B1] Insert first tag
  |      |
  |      +-- [B2] Insert second tag -> error occurs
  |      |
  |      +-- ROLLBACK TO optional_tags
  |             (both B1 and B2 are undone)
  |
  +-- [C] Write mandatory data lines
  |
  +-- COMMIT
        (A and C are confirmed; B is absent from the result)
~~~

SAVEPOINT provides **partial rollback within the same transaction**; it does not turn the preceding work into a separately committed transaction.

### 1.1. Boundaries to distinguish

| Operation | Scope of effect | Does it make data durable? |
|---|---|---|
| `BEGIN` / start transaction | Creates outer transaction scope | No |
| `SAVEPOINT name` | Marks a position in the current transaction | No |
| `ROLLBACK TO SAVEPOINT name` | Undoes changes made after that marker | No |
| `RELEASE SAVEPOINT name` | Removes the marker, keeping changes made so far | No |
| `COMMIT` | Confirms all remaining changes in the transaction | Yes, per DB durability guarantees |
| `ROLLBACK` | Discards all uncommitted changes of the transaction | No; ends the transaction |

The most important distinction: **`RELEASE SAVEPOINT` is not `COMMIT`**. If you release a SAVEPOINT and the outer transaction later rolls back, all changes of the outer transaction are still discarded.

### 1.2. Relation to ACID

- **Atomicity:** SAVEPOINT allows selectively discarding part of the work *while the transaction is still running*. To the outside world, the uncommitted transaction is still governed by the database's visibility/isolation rules; there is no independently committed partial result.
- **Consistency:** skipping an optional step is valid only if business invariants still hold. If the failing step is actually mandatory, the entire transaction must roll back.
- **Isolation:** the transaction continues using the outer transaction's isolation level; SAVEPOINT does not automatically raise isolation, prevent lost updates, or solve write skew.
- **Durability:** only a successful `COMMIT` durably confirms the remaining changes. SAVEPOINT and RELEASE do not guarantee durability.

## 2. Lifecycle of a SAVEPOINT

In DBMSs supporting the common syntax, a basic lifecycle includes:

~~~sql
BEGIN;

-- Mandatory step A
UPDATE accounts
SET note = 'Verified'
WHERE id = 10;

SAVEPOINT before_optional_step;

-- Trial step B
INSERT INTO account_tags (account_id, tag)
VALUES (10, 'preferred');

-- If B is valid: can RELEASE SAVEPOINT.
-- If B fails: ROLLBACK TO SAVEPOINT.

-- Subsequent steps C
UPDATE accounts
SET updated_at = CURRENT_TIMESTAMP
WHERE id = 10;

COMMIT;
~~~

The snippet above is an execution control skeleton: the program picks either the success or failure branch; it does not arbitrarily run both `RELEASE` and `ROLLBACK TO`.

### 2.1. Creating a marker: SAVEPOINT

~~~sql
SAVEPOINT before_optional_step;
~~~

The database records the state needed to later return to that point in the transaction. The name `before_optional_step` is an identifier, not a permanently stored table or data object.

A SAVEPOINT exists within **the transaction and session/connection that owns it**. Another connection cannot roll back to this connection's SAVEPOINT. After a full `COMMIT` or `ROLLBACK`, the transaction's SAVEPOINTs are no longer valid.

Choose clear names reflecting the branch's role, such as `before_optional_metadata`, `before_item_17`, or `before_reprice_attempt`. If a name comes from user input, never concatenate it directly into SQL: a SAVEPOINT name is an identifier, not a spot for parameter value binding; use fixed names or safe naming per driver/database rules.

### 2.2. Reverting: ROLLBACK TO SAVEPOINT

~~~sql
ROLLBACK TO SAVEPOINT before_optional_step;
~~~

This command undoes changes made after the marker within the transaction scope and returns execution to that position. Steps **before the SAVEPOINT** remain uncommitted changes of the outer transaction.

Example:

~~~text
BEGIN
UPDATE A             -> A modified in transaction
SAVEPOINT s1
UPDATE B             -> B modified in transaction
ROLLBACK TO s1       -> B returns to state before UPDATE B
UPDATE C             -> C modified in transaction
COMMIT               -> A and C are committed
~~~

In PostgreSQL, after `ROLLBACK TO s1`, SAVEPOINT `s1` itself still exists, so you can try another branch or call `RELEASE SAVEPOINT s1`. Any SAVEPOINT created *after* `s1` is destroyed when rolling back to `s1`.

Do not confuse `ROLLBACK TO SAVEPOINT` with standalone `ROLLBACK`: `ROLLBACK` discards A, B, and C (if uncommitted) and terminates the transaction.

### 2.3. Removing a marker: RELEASE SAVEPOINT

~~~sql
RELEASE SAVEPOINT before_optional_step;
~~~

Once a branch finishes and the ability to return to that point is no longer needed, the application can release the SAVEPOINT.

- Changes after the SAVEPOINT still **remain inside the uncommitted transaction**.
- RELEASE only removes the marker; it does not publish partial results as an independent commit.
- If the outer transaction later executes `ROLLBACK`, changes retained after RELEASE are also discarded.
- Syntax and support for `RELEASE` vary across databases; for instance, SQL Server has no equivalent `RELEASE SAVEPOINT` statement.

Typically, after `ROLLBACK TO` in PostgreSQL, the application can call `RELEASE SAVEPOINT` to clean up the marker and continue the outer transaction.

## 3. Complete Example: Skipping an Optional Branch

Consider an import ingestion system. The job header and import lines are core data. Suggested tags only aid search, so if inserting tags hits a known duplicate error, the transaction can retain the core work and discard the entire tag group.

The sample tables use **PostgreSQL** syntax:

~~~sql
CREATE TABLE import_jobs (
    id BIGINT PRIMARY KEY,
    source_name TEXT NOT NULL
);

CREATE TABLE import_lines (
    job_id BIGINT NOT NULL REFERENCES import_jobs(id),
    line_no INTEGER NOT NULL,
    raw_value TEXT NOT NULL,
    PRIMARY KEY (job_id, line_no)
);

CREATE TABLE import_tags (
    job_id BIGINT NOT NULL REFERENCES import_jobs(id),
    tag TEXT NOT NULL,
    PRIMARY KEY (job_id, tag)
);
~~~

Suppose initial data does not yet contain `job_id = 4301`. One run follows these steps:

~~~sql
BEGIN;

-- Step A: mandatory.
INSERT INTO import_jobs (id, source_name)
VALUES (4301, 'orders-2026-11.csv');

-- Mark before the entire optional group.
SAVEPOINT before_optional_tags;

-- Step B1: temporarily succeeds.
INSERT INTO import_tags (job_id, tag)
VALUES (4301, 'reviewed');

-- Step B2: intentionally try a duplicate tag; PostgreSQL raises 23505.
INSERT INTO import_tags (job_id, tag)
VALUES (4301, 'reviewed');

-- When B2 errors, the client must handle the error and execute:
ROLLBACK TO SAVEPOINT before_optional_tags;
RELEASE SAVEPOINT before_optional_tags;

-- Step C: can still proceed because the transaction was recovered.
INSERT INTO import_lines (job_id, line_no, raw_value)
VALUES (4301, 1, 'item-A');

COMMIT;
~~~

**Note when running the example:** the second `INSERT` intentionally triggers a unique violation. If your client is configured to halt execution on the first error (such as a script stop-on-error mode), subsequent statements will not run automatically. In a real application, the `ROLLBACK TO` branch must be invoked inside an exception handler after verifying the error is a skippable duplicate-tag error.

Expected results after commit:

| Table | Data for job 4301 | Why? |
|---|---|---|
| `import_jobs` | Has job 4301 | Inserted before the SAVEPOINT |
| `import_tags` | No new tags | Group B1/B2 rolled back to the marker |
| `import_lines` | Has line `item-A` | Inserted after recovery, then committed |

If an unrecoverable error occurs at step C, the application must roll back the entire transaction; job 4301 will then disappear as well. SAVEPOINT does not inherently "shield" A from a full rollback.

### 3.1. Why not just ignore the error and keep running?

Some engines mark a transaction as **failed/aborted** when a statement fails. In **PostgreSQL**, after an SQL error in a normal transaction, subsequent statements typically fail with SQLSTATE `25P02` (*current transaction is aborted*) until the application rolls back. If a SAVEPOINT was placed before the failing statement, `ROLLBACK TO SAVEPOINT` restores the transaction so it can continue.

In other engines, a constraint error may auto-roll back only the failing statement, which is insufficient to discard **an entire group of statements** executed before the error. SAVEPOINT establishes a clean boundary for group B1/B2.

### 3.2. What counts as a "skippable" step?

Decide based on business rules, not on "whether the database supports partial rollback."

Suitable: suggested tags, optional enrichment data, or an invalid input line in a *best-effort* mode with full reporting.

Unsuitable: inventory deduction for an accepted order, mandatory ledger entries, policy-mandated audit records, updates coupled with a money transfer, or any step whose omission leaves final data violating business constraints.

If failure in an optional part alters pricing, completion status, or the validity of core data, recompute the decision or roll back everything instead of simply dropping the branch.

## 4. Multiple SAVEPOINTs and Nesting Order

One transaction can have multiple SAVEPOINTs.

~~~sql
BEGIN;

INSERT INTO demo_events(id, event_name) VALUES (1, 'base');

SAVEPOINT s1;
INSERT INTO demo_events(id, event_name) VALUES (2, 'branch A');

SAVEPOINT s2;
INSERT INTO demo_events(id, event_name) VALUES (3, 'branch B');

ROLLBACK TO SAVEPOINT s2;
-- Undoes insert id=3; id=1 and id=2 remain in the transaction.

RELEASE SAVEPOINT s2;

ROLLBACK TO SAVEPOINT s1;
-- Also undoes insert id=2; id=1 remains in the transaction.

RELEASE SAVEPOINT s1;
COMMIT;
-- Only id=1 is committed in this example.
~~~

State progression:

| Milestone | Changes remaining in the transaction |
|---|---|
| After A and B | `id=1, id=2, id=3` |
| After `ROLLBACK TO s2` | `id=1, id=2` |
| After `ROLLBACK TO s1` | `id=1` |
| After `COMMIT` | `id=1` becomes committed data |

If you roll back directly to `s1` while `s2` still exists, any SAVEPOINTs created after `s1` become unusable. In PostgreSQL, you can reuse the same SAVEPOINT name and the newer marker temporarily shadows the older one; however, using **distinct names** avoids ambiguity. Name-reuse and release rules can vary across DBMSs.

### 4.1. SAVEPOINT differs from true nested transactions

Picture this:

~~~text
OUTER TRANSACTION
  |
  +-- begin
  +-- change A
  +-- SAVEPOINT S
  |      +-- change B
  |      +-- RELEASE S
  +-- change C
  +-- full ROLLBACK
         => A, B, and C are all discarded
~~~

Even though B sits inside a "nested" branch, it has no **independent commit**. A SAVEPOINT in the same transaction differs from opening a separate physical transaction on another connection.

This matters when choosing mechanisms in the Spring Framework: `PROPAGATION_NESTED` (when supported by the transaction manager) typically uses a savepoint in the same physical transaction, whereas `PROPAGATION_REQUIRES_NEW` opens a separate physical transaction with independent commit/rollback.

## 5. Comparing Behavior Across Popular DBMSs

### 5.1. PostgreSQL

Primary syntax:

~~~sql
BEGIN;
SAVEPOINT s1;
-- operations
ROLLBACK TO SAVEPOINT s1;
RELEASE SAVEPOINT s1;
COMMIT;
~~~

Key points to remember:

- SAVEPOINT can recover from normal SQL errors inside a transaction.
- `ROLLBACK TO s1` keeps `s1` alive while destroying savepoints created after it.
- `RELEASE s1` drops the savepoint without committing.
- Severe errors such as connection drops or errors rendering the transaction unrecoverable in the normal way must be handled at a broader scope.
- Partial rollback does not revert every kind of non-transactional side effect. For example, values obtained from a sequence via `nextval()` are not returned when rolling back to a savepoint.

### 5.2. MySQL with InnoDB

~~~sql
START TRANSACTION;
SAVEPOINT s1;
-- operations on InnoDB tables
ROLLBACK TO SAVEPOINT s1;
RELEASE SAVEPOINT s1;
COMMIT;
~~~

Points to note:

- SAVEPOINT applies inside an active transaction; use a transactional storage engine such as InnoDB.
- DDL commands such as `CREATE TABLE` and `ALTER TABLE` can trigger an **implicit commit** in MySQL. Never put DDL into a partially rollbackable branch without verifying the exact command behavior.
- On an InnoDB deadlock, the database may **roll back the entire transaction**. In that case, SAVEPOINT is no longer a recovery point; the application must restart the transaction from the beginning if the error is retryable.
- For lock wait timeouts, default rollback scope and settings like `innodb_rollback_on_timeout` determine whether the transaction can still continue.
- Non-transactional tables are not protected by wrapping them in a SAVEPOINT.

Therefore, never conclude that "every row-processing error in InnoDB can be recovered with `ROLLBACK TO`."

### 5.3. SQLite

SQLite supports `SAVEPOINT`, `ROLLBACK TO`, and `RELEASE`:

~~~sql
BEGIN;
SAVEPOINT s1;
INSERT INTO example(id) VALUES (1);
ROLLBACK TO s1;
RELEASE s1;
COMMIT;
~~~

One notable difference: if no `BEGIN` is active, an outermost SAVEPOINT can act as a transaction boundary; calling `RELEASE` on that outermost savepoint can end (commit) the transaction. Thus, the statement "RELEASE does not commit" applies most clearly to **a SAVEPOINT inside an already-open outer transaction**, which is the context of this lesson.

SQLite also has its own locking and journal-mode rules (WAL/rollback journal), so adding SAVEPOINTs does not make writes concurrent.

### 5.4. SQL Server

SQL Server uses different command names:

~~~sql
BEGIN TRANSACTION;

SAVE TRANSACTION before_optional;

-- operations

ROLLBACK TRANSACTION before_optional;
-- Continue outer transaction if transaction state still permits.

COMMIT TRANSACTION;
~~~

There is no corresponding `RELEASE SAVEPOINT`. After an error, you can check `XACT_STATE()`:

- `1`: transaction is active and committable; rolling back to a savepoint may be possible per engine conditions.
- `-1`: transaction is *uncommittable*; you cannot roll back to a savepoint to keep writing, and must roll back the entire transaction.
- `0`: no active transaction.

For instance, an uncommittable transaction, or certain distributed transaction cases, cannot use a savepoint to continue as in the PostgreSQL example.

### 5.5. Summary of differences

| DBMS | Create SAVEPOINT | Partial rollback | Release SAVEPOINT | Key notes |
|---|---|---|---|---|
| PostgreSQL | `SAVEPOINT s` | `ROLLBACK TO s` | `RELEASE s` | Can recover a transaction after normal SQL errors by rolling back to a savepoint |
| MySQL/InnoDB | `SAVEPOINT s` | `ROLLBACK TO s` | `RELEASE s` | DDL implicit commits; deadlocks may roll back the entire transaction |
| SQLite | `SAVEPOINT s` | `ROLLBACK TO s` | `RELEASE s` | An outermost SAVEPOINT can act as the transaction boundary |
| SQL Server | `SAVE TRANSACTION s` | `ROLLBACK TRANSACTION s` | No equivalent `RELEASE` | Must check transaction state after errors |

The syntax and behaviors in this table serve as orientation; in implementation, rely on your exact database version, driver, isolation level, and transaction manager.

## 6. Using SAVEPOINT in Java with JDBC

JDBC provides an API for working with SAVEPOINTs without manually crafting marker-management SQL:

- `Connection.setSavepoint()` or `setSavepoint("name")`: creates a SAVEPOINT.
- `Connection.rollback(savepoint)`: rolls back to the SAVEPOINT.
- `Connection.releaseSavepoint(savepoint)`: releases the SAVEPOINT, if supported by driver/database.
- `Connection.commit()`: commits the outer transaction.
- `Connection.rollback()`: rolls back the entire transaction.

### 6.1. Example: processing a list where duplicate tags can be skipped

Assume the `import_tags` table from Section 3 already exists. In the example below, skipping **unique errors on tags** is a pre-defined business requirement; other SQL errors must fail the entire transaction.

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Savepoint;
import java.util.List;

public final class SavepointExample {

    public static void importJob(
            String jdbcUrl,
            String username,
            String password,
            long jobId,
            List<String> tags
    ) throws SQLException {
        try (Connection connection =
                     DriverManager.getConnection(jdbcUrl, username, password)) {

            connection.setAutoCommit(false);

            try {
                try (PreparedStatement header = connection.prepareStatement(
                        "INSERT INTO import_jobs(id, source_name) VALUES (?, ?)")) {
                    header.setLong(1, jobId);
                    header.setString(2, "orders-import.csv");
                    header.executeUpdate();
                }

                for (String tag : tags) {
                    Savepoint beforeTag = connection.setSavepoint();

                    try (PreparedStatement insert = connection.prepareStatement(
                            "INSERT INTO import_tags(job_id, tag) VALUES (?, ?)")) {
                        insert.setLong(1, jobId);
                        insert.setString(2, tag);
                        insert.executeUpdate();

                        connection.releaseSavepoint(beforeTag);
                    } catch (SQLException error) {
                        // PostgreSQL: 23505 = unique_violation.
                        // Restore the transaction state from before the tag insert.
                        connection.rollback(beforeTag);
                        connection.releaseSavepoint(beforeTag);

                        if (!"23505".equals(error.getSQLState())) {
                            throw error;
                        }
                        // Duplicate tag is an optional step and allowed to be skipped.
                    }
                }

                try (PreparedStatement line = connection.prepareStatement(
                        "INSERT INTO import_lines(job_id, line_no, raw_value) " +
                        "VALUES (?, ?, ?)")) {
                    line.setLong(1, jobId);
                    line.setInt(2, 1);
                    line.setString(3, "item-A");
                    line.executeUpdate();
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
~~~

In this example:

1. `setAutoCommit(false)` ensures statements do not auto-commit after each step.
2. The header is created before any SAVEPOINTs.
3. Each tag runs inside its own partially rollbackable region.
4. Only SQLSTATE `23505` is accepted to skip a tag; other errors are rethrown and roll back everything.
5. Mandatory line data is inserted, and only at the end is `commit()` called.

**Limitations to understand:** this code targets PostgreSQL and a JDBC driver supporting release savepoints. Do not apply the `23505` error classification logic to another engine without adapting the SQLSTATE/vendor codes and transaction recovery behavior. In production systems, also record skipped tags and reasons in processing results/metrics.

### 6.2. Why must autocommit be managed?

When `autoCommit = true`, JDBC typically commits each successful statement as its own transaction. A SAVEPOINT needs to sit inside a continuable transaction boundary; on many drivers, calling `setSavepoint()` while autocommit is enabled throws an error.

~~~java
connection.setAutoCommit(false);  // Begin application-managed transaction.
Savepoint marker = connection.setSavepoint();
// ...
connection.rollback(marker);       // Partial rollback.
connection.commit();               // End outer transaction.
~~~

If obtaining connections from a pool, adhere to the framework and pool's connection-management conventions. When Spring manages the transaction, avoid manually toggling `autoCommit` or calling commit directly on the Spring-provided connection.

### 6.3. Handling errors when rolling back to a SAVEPOINT

`rollback(savepoint)` can fail if the connection dropped, the SAVEPOINT is no longer valid, or the entire transaction was already rolled back by the database. Therefore, you cannot assume every error is always recoverable.

A sensible handling pattern:

~~~text
try:
    start transaction
    perform mandatory work

    savepoint = create SAVEPOINT
    try:
        perform optional work
        release savepoint (if supported)
    catch error:
        if transaction is still recoverable:
            rollback to savepoint
            classify error: allowed to skip or must fail?
        if no longer recoverable:
            full rollback / close connection / retry entire transaction

    perform remaining steps
    commit
catch unhandled error:
    full rollback if still possible
    report error preserving original cause
~~~

Note: if the optional branch executes **multiple statements**, place one SAVEPOINT before the entire branch; placing the marker too late can leave behind unwanted partial changes.

## 7. SAVEPOINT in Spring: NESTED vs. REQUIRES_NEW

Spring offers multiple ways to coordinate transactions. The difference between propagation modes determines whether a SAVEPOINT is used or a separate physical transaction is created.

### 7.1. PROPAGATION_NESTED

With proper configuration, `Propagation.NESTED` places a SAVEPOINT inside the outer transaction. If the nested branch rolls back, the outer transaction can continue; if the nested branch succeeds, its data still depends on the outer transaction committing.

~~~text
@Transactional (outer)
  |
  +-- save mandatory record
  |
  +-- NESTED (savepoint on the same transaction)
  |      +-- save optional data
  |      +-- failure => rollback to savepoint
  |
  +-- process additional mandatory step
  |
  +-- outer COMMIT
~~~

With JDBC, `DataSourceTransactionManager` is an option supporting nested transactions via JDBC Savepoints when the driver supports them. Exercise caution with `JpaTransactionManager`: JDBC-level savepoints do not automatically revert the state of the JPA `EntityManager`/persistence context. Do not assume all JPA operations get safe nested-rollback semantics merely by configuring `NESTED`.

### 7.2. Example orchestration with TransactionTemplate

To express outer and nested transactions explicitly:

~~~java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

public class ImportService {
    private final TransactionTemplate outer;
    private final TransactionTemplate nested;
    private final ImportRepository repository;

    public ImportService(
            PlatformTransactionManager transactionManager,
            ImportRepository repository
    ) {
        this.repository = repository;
        this.outer = new TransactionTemplate(transactionManager);
        this.nested = new TransactionTemplate(transactionManager);
        this.nested.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_NESTED);
    }

    public void process(long jobId) {
        outer.execute(status -> {
            repository.saveRequiredHeader(jobId);

            try {
                nested.execute(inner -> {
                    repository.saveOptionalTags(jobId);
                    return null;
                });
            } catch (DuplicateKeyException e) {
                // Nested branch already rolled back to its savepoint.
                // Duplicate tags may be skipped per business rules.
            }

            repository.saveRequiredLines(jobId);
            return null;  // Outer TransactionTemplate will commit on success.
        });
    }
}
~~~

This example assumes `ImportRepository` uses the same JDBC data source and a transaction manager supporting `PROPAGATION_NESTED`. Repository methods and error-handling policies must be built consistently; catching only `DuplicateKeyException` is valid only when every duplicate error in that branch is permitted to be skipped.

`TransactionTemplate` manages commit/rollback boundaries; there is no need to call `Connection.commit()` manually. If `saveRequiredLines` fails, the outer transaction rolls back and the already-created header is discarded as well.

### 7.3. Differences from PROPAGATION_REQUIRES_NEW

| Criterion | `NESTED` (when using SAVEPOINT) | `REQUIRES_NEW` |
|---|---|---|
| Physical transaction | Shares outer transaction | Creates a separate physical transaction |
| Connection | Usually same JDBC connection | Usually needs a separate connection while outer is suspended |
| Branch succeeds | Not independently committed yet | Can commit independently |
| Outer rolls back after branch | Undoes branch changes too | Does not undo the committed new transaction |
| When branch fails | Can roll back to savepoint and continue outer | Rolls back new transaction; outer may continue per error policy |
| Technical requirement | Driver/transaction manager supports savepoints | Enough resources/connections to open an independent transaction |

For example, if you want an audit log "request started" to persist **even when the outer transaction rolls back**, SAVEPOINT cannot meet that requirement; however, using an independent transaction also requires weighing consistency and business needs.

Conversely, if an optional branch must **commit together** with the main part when everything ultimately succeeds, `NESTED`/SAVEPOINT fits better than a separately committing transaction.

### 7.4. Notes when using @Transactional

When using `@Transactional(propagation = Propagation.NESTED)`:

- Calls must pass through Spring's transaction proxy/interceptor mechanism. Internal self-calls via `this.nestedMethod()` normally **bypass the proxy**, so propagation may not apply.
- The transaction manager must support savepoints and be properly configured.
- If the nested branch throws an exception and the outer catches it, verify the nested branch actually rolled back to the SAVEPOINT before the outer continues.
- If an inner method uses `REQUIRED` in the same transaction and marks it rollback-only, merely catching the exception in the outer method **does not necessarily clear the rollback-only flag**; at commit time, `UnexpectedRollbackException` may be thrown.
- When mixing JDBC and JPA, understand the state of entities held in the persistence context; a database rollback does not automatically revert modified Java fields.

Therefore, never treat a `try/catch` inside a `@Transactional` method as equivalent to a SAVEPOINT.

## 8. What SAVEPOINT Cannot Completely Undo

Certain effects lie outside the database transaction's control, even if they happen after a SAVEPOINT.

### 8.1. Side effects outside the database

The following actions are not rolled back by the database:

- Sending emails, SMS, push notifications, or calling HTTP APIs.
- Writing files or sending messages to external queues without a coordinated transaction mechanism.
- Charging payment gateways or emitting events to other services.
- Mutating in-memory process state or updating external caches that are not rolled back.

Example:

~~~text
SAVEPOINT before_optional
INSERT data row
SEND EMAIL "Import succeeded"    <-- email has already left the system
ROLLBACK TO before_optional    <-- only DB data is undone
~~~

The email does not vanish. To ensure events are emitted only after commit, you can use the **transactional outbox**: write an event record inside the same transaction, and have a separate worker publish it only after commit, with idempotency on the consumer side.

### 8.2. Sequences, identity columns, and non-transactional resources

In PostgreSQL, values generated by `nextval()` are not reclaimed upon partial or full rollback. Thus issued IDs can have gaps:

~~~sql
BEGIN;
SAVEPOINT s1;

SELECT nextval('order_id_seq'); -- e.g., returns 101.

ROLLBACK TO SAVEPOINT s1;
COMMIT;

-- The next ID issued may be 102 instead of 101.
~~~

In other engines as well, auto-increment columns typically do not guarantee gapless sequences. Never treat ID gaps as data loss or conclude SAVEPOINT is broken.

### 8.3. Snapshots and resources held by the transaction

`ROLLBACK TO SAVEPOINT` does not turn the current transaction into a brand-new transaction. Isolation level, snapshot timing under the active mode, and changes/locks acquired before the SAVEPOINT can continue affecting subsequent statements.

Locks acquired after a SAVEPOINT may be released upon rolling back to it depending on the engine and lock type. However, never assume **all** lock/resource types—especially session-level locks or external resources—are automatically released. For instance, PostgreSQL has distinct rules for row/table locks, advisory locks, and different operation types.

### 8.4. Constraints checked at COMMIT

Some constraints can be **deferrable** and checked only when the transaction commits. An optional branch may look successful at `RELEASE SAVEPOINT`, yet the entire transaction later fails at `COMMIT` due to a deferred constraint violation.

Hence, `RELEASE` is not a permanent certificate that all invariants hold. The application must still treat `COMMIT` as a step that can fail.

## 9. When Should and Shouldn't You Use SAVEPOINT?

### 9.1. Suitable scenarios

**Best-effort data import within a single transaction**

A batch must create a parent job record and process many child rows, where certain rows may be skipped under defined rules. Place a SAVEPOINT before each row or group of rows. If a row fails with an allowed skippable data error, roll back to the SAVEPOINT and continue; if an error compromises whole-batch integrity, roll back everything.

Terminology note: "best effort" here means **allowing certain items to be omitted**, not auto-committing each item. If the outer transaction eventually rolls back, all accepted items in the batch are still discarded.

**Trying one update approach with a fallback**

For instance, a system attempts to add optional enrichment data. When the primary branch fails with a known error, it can roll back and try a fallback branch within the same transaction.

**Probing a secondary operation inside a request**

Once the core content is established as valid, a secondary change may fail without altering the core outcome. SAVEPOINT clearly marks the rollback boundary and avoids dragging earlier work down with it.

### 9.2. Unsuitable scenarios

- Needing part of the data **independently committed** before the main transaction ends: SAVEPOINT cannot do this.
- Needing to roll back an operation already sent to another service: a database transaction cannot control external services.
- Trying to fix isolation bugs or race conditions: SAVEPOINT does not replace locks, atomic conditional updates, or proper isolation.
- Trying to shield a transaction from every error type: deadlocks, connection drops, system failures, and uncommittable transaction states can still force a full rollback.
- Planning millions of SAVEPOINTs without evaluating overhead: another pattern may be far more efficient.

## 10. Performance and Operational Costs

SAVEPOINTs are useful, not free. Each marker and partial rollback consumes transaction management metadata, undo/MVCC state, engine-specific write-ahead logging, and adds network round trips between application and database when issued across many statements.

### 10.1. Why SAVEPOINT does not make commits faster

Active changes in the transaction remain uncommitted and can still hold locks or affect version-maintenance work until the outer transaction finishes. Importing 100,000 records in one transaction with 100,000 SAVEPOINTs is still one massive transaction.

Potential consequences:

- Long transaction duration prolongs lock or version-history retention.
- Other transactions wait longer on contended data.
- Transaction management logs and memory grow.
- If a full rollback occurs at the end, every temporarily succeeded record in the batch is still discarded.
- High volumes of `SAVEPOINT / ROLLBACK TO / RELEASE` statements can degrade throughput.

### 10.2. Choosing an appropriate batching granularity

| Organization | Pros | Trade-off |
|---|---|---|
| One SAVEPOINT before each row | Pinpoints exact row to skip | Many markers / round trips |
| One SAVEPOINT before a group of rows | Fewer markers | One error discards the whole group |
| One transaction per small batch | Bounds resource retention time | Batches commit independently; no longer whole-batch atomic |
| Using `ON CONFLICT`/`UPSERT` where suitable | Reduces round trips, avoids expected exceptions | Only replaces well-defined duplicate-conflict cases |
| Pre-check before insert | Can reduce common errors | Pre-checks still face race conditions; write constraints still required |

In PostgreSQL, if the requirement is simply **ignoring an existing unique key** on an `INSERT`, the following syntax can be simpler than a SAVEPOINT per unique error:

~~~sql
INSERT INTO import_tags (job_id, tag)
VALUES (4301, 'reviewed')
ON CONFLICT (job_id, tag) DO NOTHING;
~~~

This only handles conflicts defined in that statement; it is not equivalent to rolling back a multi-change sequence, and must not be used to silently swallow arbitrary data or business errors.

### 10.3. Metrics to monitor

- Number of SAVEPOINTs created and partial rollbacks per request/batch.
- Item skip rate broken down by **business reason**.
- Transaction duration from BEGIN to COMMIT/ROLLBACK.
- Throughput of actually committed records, separate from attempted items.
- Lock wait time, deadlocks, serialization failures, and retries.
- Count of transactions that ultimately roll back completely after temporarily succeeding on many rows.

If partial rollback rates are too high, review data validation, conflict-handling strategies, or batch boundaries. Never mask data bugs by catching every exception and continuing.

## 11. Common Implementation Pitfalls

### 11.1. Confusing RELEASE with COMMIT

~~~sql
BEGIN;
INSERT INTO demo_events(id, event_name) VALUES (100, 'A');
SAVEPOINT s;
INSERT INTO demo_events(id, event_name) VALUES (101, 'B');
RELEASE SAVEPOINT s;
ROLLBACK;
~~~

**Neither A nor B is committed.** RELEASE only deletes the marker; it does not confirm B.

### 11.2. Creating a SAVEPOINT after the failing statement

~~~text
INSERT first tag
INSERT second tag -> error
SAVEPOINT s           <-- too late
~~~

You must place the SAVEPOINT **before** the group of operations you want to be able to undo.

### 11.3. Swallowing unclassified errors

~~~text
try:
    execute multiple operations
catch any exception:
    rollback to savepoint
    continue as if succeeded
~~~

This is a dangerous mistake. Connection loss, deadlocks, permission failures, missing data, or broken invariants may demand a full rollback. Classify errors by engine and business rules; even when partial rollback succeeds, not every error may be skipped.

### 11.4. Using a different connection to roll back to a SAVEPOINT

A SAVEPOINT is meaningful only within the active transaction of the connection that created it. If a DAO acquires a separate connection outside the transaction context, `ROLLBACK TO` cannot undo changes on the original connection.

### 11.5. Mixing SAVEPOINT with DDL or non-transactional tables

In MySQL, for example, DDL can cause an implicit commit. Different DBMSs have varying rules for DDL, non-transactional tables, and special commands. Verify engine behavior before placing such operations inside a partially rollbackable branch.

### 11.6. Assuming SAVEPOINT fixes a rollback-only transaction

In Spring, if the transaction manager has already marked the outer transaction rollback-only, releasing or adding SAVEPOINTs will not make it committable again. Fix the propagation and error source rather than trying to commit a transaction marked failed.

### 11.7. Ignoring failed COMMIT or lost commit responses

After handling branches successfully, `COMMIT` can still fail due to deferred constraints, serialization failures, lost connections, or storage errors. If the application times out right at commit, the actual outcome may be unknown to the client. Use an **idempotency key** and status-lookup mechanism when duplicate execution must be prevented; SAVEPOINT does not solve this problem.

## 12. Visualizing Paths in the Transaction Lifecycle

~~~mermaid
flowchart TD
    Start["BEGIN transaction"] --> Required["Execute mandatory step A"]
    Required --> Marker["SAVEPOINT S"]
    Marker --> Optional["Attempt optional step B"]
    Optional --> Decision{"Is B valid?"}
    Decision -->|Yes| Release["RELEASE SAVEPOINT S"]
    Decision -->|No, skippable error| RollbackPart["ROLLBACK TO SAVEPOINT S"]
    Decision -->|Unrecoverable| RollbackAll["Full ROLLBACK"]
    RollbackPart --> ReleaseAfter["RELEASE S, if DB supports it"]
    Release --> Continue["Execute mandatory step C"]
    ReleaseAfter --> Continue
    Continue --> Valid{"Mandatory steps and COMMIT succeed?"}
    Valid -->|Yes| Commit["COMMIT succeeds"]
    Valid -->|No| RollbackAll
    Commit --> Done["Result: A + B + C or A + C"]
    RollbackAll --> End["No uncommitted changes retained"]
~~~

The diagram represents logical flow: in reality, if `COMMIT` returns a connection-loss error or an unknown state, the application cannot assume rollback succeeded; it needs an appropriate outcome-verification mechanism.

## 13. Practice Exercises

### Exercise 1 — Understanding state after partial rollbacks

Suppose the table is empty and every statement succeeds:

~~~sql
BEGIN;
INSERT INTO notes(id, text_value) VALUES (1, 'one');
SAVEPOINT s1;
INSERT INTO notes(id, text_value) VALUES (2, 'two');
SAVEPOINT s2;
INSERT INTO notes(id, text_value) VALUES (3, 'three');
ROLLBACK TO SAVEPOINT s2;
RELEASE SAVEPOINT s2;
INSERT INTO notes(id, text_value) VALUES (4, 'four');
ROLLBACK TO SAVEPOINT s1;
RELEASE SAVEPOINT s1;
COMMIT;
~~~

**Question:** which IDs exist after COMMIT?

**Solution:** only `id = 1`. `id=3` was undone when rolling back to `s2`. `id=2` and `id=4` were undone when subsequently rolling back to `s1`.

### Exercise 2 — RELEASE does not shield data from rollback

~~~sql
BEGIN;
INSERT INTO notes(id, text_value) VALUES (5, 'five');
SAVEPOINT s1;
INSERT INTO notes(id, text_value) VALUES (6, 'six');
RELEASE SAVEPOINT s1;
ROLLBACK;
~~~

**Question:** is `id=6` kept because it was RELEASEd?

**Solution:** no. Neither `id=5` nor `id=6` is committed.

### Exercise 3 — Designing an import with optional lines

Requirement: create a batch with a header and 10 lines. Lines with duplicate tag codes may be skipped, while a connection failure or header creation failure must abort everything. Identify:

1. Where to place the SAVEPOINT for each line.
2. Which errors allow continuing after `ROLLBACK TO`.
3. When a full `ROLLBACK` is required.
4. What output should be returned so users know which lines were skipped.

**Hint:** create the header first, place a savepoint before each optional line, skip only policy-approved duplicates, and commit at the end after all mandatory steps finish. Classify errors by database; never catch every `SQLException` as a duplicate-tag case.

### Exercise 4 — Choosing between NESTED and REQUIRES_NEW

A service needs to save an order and optional tags. If saving tags fails, saving the order must still be allowed; however, if the order ultimately fails, **no tags may exist**.

**Suggested answer:** an outer transaction with SAVEPOINT/`NESTED` for the tags satisfies the requirement to commit together with the order. `REQUIRES_NEW` risks committing tags independently and leaving them behind if the order rolls back.

## 14. Checklist for Real-World Use Cases

Before introducing SAVEPOINT into a workflow, answer:

1. **Which parts are mandatory and which are optional?** Is there a clear business basis for skipping a branch?
2. **Is the SAVEPOINT created before the exact group of operations to roll back?**
3. **Is the outer transaction on the same connection and managed consistently?**
4. **Which errors can partially roll back, and which must trigger a full rollback?** Have you accounted for aborted/uncommittable transaction states?
5. **After partial rollback, do business constraints still hold?**
6. **Are all external side effects handled separately?**
7. **Is SAVEPOINT behavior actually supported by your driver, transaction manager, and engine?**
8. **Is the final commit boundary clear, and are COMMIT errors handled?**
9. **Are the number of SAVEPOINTs and transaction duration appropriate for expected load?**
10. **Have you tested the success path, optional failure, mandatory failure, and full rollback?**

SAVEPOINT is a tool to **return to an intermediate state inside an open transaction**. Its greatest value is enabling an application to handle deliberate local failures without discarding all prior work. Nevertheless, all remaining changes still belong to the outer transaction and only take durable effect when that transaction commits. Understanding this boundary properly helps you design workflows that are both resilient to optional data errors and faithful to business atomicity and consistency.
