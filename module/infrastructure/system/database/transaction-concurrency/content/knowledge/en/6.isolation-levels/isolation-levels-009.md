# Changing Isolation Levels at the Right Time and Scope

An isolation level specifies which concurrent changes a transaction is permitted to observe and how the DBMS handles read/write conflicts. Choosing the right isolation level is important, but it must also be **set at the right time, on the right connection, for the right transaction, and at the right scope**. A configuration that looks reasonable in code can still fail to protect business logic if it is set after a transaction starts, set on a different connection, ignored by the transaction manager, or applied to only one statement when the business workflow spans multiple statements.

## 1. Isolation Level Is a Transaction Property

Common levels:

| Level | General Meaning | Points to Note |
|---|---|---|
| **READ UNCOMMITTED** | Lowest isolation level in the SQL model | Can permit dirty reads; PostgreSQL treats it like READ COMMITTED |
| **READ COMMITTED** | Reads only committed data per statement snapshot/viewpoint | Subsequent reads can see intervening new commits |
| **REPEATABLE READ** | Preserves read stability per DBMS semantics | Phantoms and write conflicts vary across DBMSs |
| **SERIALIZABLE** | Outcome equivalent to a valid serial order | Transactions may be rejected and require retries |

Sharing an isolation level name does not mean every DBMS shares the same implementation. PostgreSQL uses MVCC and implements READ UNCOMMITTED like READ COMMITTED. InnoDB distinguishes consistent reads from locking reads. SQL Server has READ_COMMITTED_SNAPSHOT and SNAPSHOT isolation with separate configurations.

Therefore, identify the DBMS, version, engine, and business requirements before choosing an isolation level.

## 2. When to Set Isolation

A transaction goes through these general steps:

1. Acquire or obtain a connection.
2. Configure isolation, read-only mode, timeout, and required attributes.
3. Begin the transaction.
4. Execute SQL statements.
5. Commit or roll back.
6. Clean up and return the connection to the pool.

Many DBMSs require isolation to be set before the transaction's first statement; some disallow changing it once a transaction is active. Framework transaction managers also need the configuration before starting or joining a transaction.

### 2.1. Setting Before Executing Work

JDBC example:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public class TransactionRunner {
    private final DataSource dataSource;

    public TransactionRunner(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void execute() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Set isolation while the connection has no active business transaction.
            connection.setTransactionIsolation(
                Connection.TRANSACTION_SERIALIZABLE
            );
            connection.setAutoCommit(false);

            try {
                // All SQL needing the same transaction uses this connection.
                // executeBusinessSql(connection);
                connection.commit();
            } catch (SQLException | RuntimeException ex) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
                throw ex;
            }
        }
    }
}
```

This sequence sets isolation before the first SQL statement. In JDBC, calling `setAutoCommit(false)` does not necessarily send a `BEGIN` command immediately at call time; exact transaction-start timing depends on the driver/DBMS and SQL execution time. What matters is configuring isolation while the connection is in an appropriate state.

### 2.2. Setting Too Late

```java
connection.setAutoCommit(false);

// The transaction may have already started.
runFirstQuery(connection);

// Not portable to change isolation at this point.
connection.setTransactionIsolation(Connection.TRANSACTION_SERIALIZABLE);
```

The driver/DBMS may throw `SQLException` or reject the change because the transaction is already active. Some DBMSs have syntax allowing transaction characteristics to change only before the first statement, so do not assume the JDBC setter is always valid mid-transaction.

Even if a DBMS allows changing at some point, that change does not retroactively alter snapshots or decisions already made. If a transaction already read data from an earlier view, raising isolation afterward does not turn prior operations into serializable ones.

### 2.3. Configuration Time vs. Effective Time

Distinguish three actions:

- Setting the **default** for future transactions to use.
- Setting the **current transaction** before it runs any statement needing protection.
- Setting isolation via a **framework** so the transaction manager applies it when creating a transaction.

A command changing the session default between two transactions does not automatically alter an already-running transaction. Nor can a method called inside an open transaction implicitly upgrade that transaction's isolation.

## 3. Scope: Statement, Transaction, Session, and Connection

| Scope | Meaning | Example | Risk If Confused |
|---|---|---|---|
| **Statement** | A single statement with its own read/locking semantics | SELECT ... FOR UPDATE | Does not protect other statements |
| **Transaction** | Statements within the same transaction use the selected isolation | JDBC transaction | Setting after the transaction is active may be too late |
| **Session/Connection** | Current attribute or default of the session | SET SESSION TRANSACTION | Can affect subsequent transactions on the same session |
| **Database/Server default** | Default broadly applied to new sessions/transactions | DBMS configuration | Affects many workloads |

A transaction is typically bound to one connection in JDBC, and statements must share that same transaction context. Opening a separate connection will not make the transaction manager automatically enlist that connection into the same transaction.

### 3.1. A Session Outlives a Transaction

Connection pools hold physical connections for reuse. Request A might change session isolation and then return the connection to the pool. If the pool/driver does not reset that state, Request B can receive the connection with A's leftover settings.

Therefore:
- Let the pool/transaction manager manage and reset connection state.
- Avoid changing session defaults directly in business code without reliable restoration.
- Verify connections returned to the pool have no open transactions.
- Inspect runtime configuration on the actual connection in use.

**COMMIT/ROLLBACK ends a transaction; it does not mean the session and all session settings vanish.**

## 4. PostgreSQL: Transaction and Session Scope

### 4.1. Configuring the Current Transaction

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM accounts
WHERE id = 1;

COMMIT;
```

You can use `SET TRANSACTION` after `BEGIN`, but it must appear before the first statement requiring snapshot/transaction semantics runs:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Transaction operations.

COMMIT;
```

Writing it directly in `BEGIN` makes boundaries and isolation levels easier to observe.

### 4.2. Configuring the Default for Subsequent Transactions

```sql
SET SESSION CHARACTERISTICS AS TRANSACTION
    ISOLATION LEVEL READ COMMITTED;

SHOW transaction_isolation;
```

`SESSION CHARACTERISTICS` sets the default for future transactions on the current session; it does not mean a currently running transaction automatically switches isolation. If using a pool, ensure session state is properly reset.

### 4.3. READ UNCOMMITTED in PostgreSQL

PostgreSQL accepts `READ UNCOMMITTED` syntax but executes it identically to `READ COMMITTED`; it does not allow dirty reads. Therefore, setting JDBC `TRANSACTION_READ_UNCOMMITTED` expecting to read uncommitted changes is a false assumption on PostgreSQL.

## 5. MySQL/InnoDB: Global, Session, and Transaction Scope

MySQL supports setting isolation at different scopes. Common syntax:

### 5.1. Session Default

```sql
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;

START TRANSACTION;
-- Statements belonging to the transaction.
COMMIT;
```

Session settings affect the default for subsequent transactions on that session.

### 5.2. Next Transaction

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

START TRANSACTION;
-- The next transaction uses the configured level.
COMMIT;
```

This scope differs from the session default. Follow the syntax and command order for your exact MySQL version.

### 5.3. Global Default

```sql
SET GLOBAL TRANSACTION ISOLATION LEVEL READ COMMITTED;
```

A `GLOBAL` setting affects new sessions per MySQL rules; existing sessions may retain their own settings. This is a broad operational change requiring evaluation of workloads, privileges, and application impact.

### 5.4. Do Not Confuse Isolation with Autocommit

Autocommit governs whether statements commit automatically when no explicit transaction is active. Isolation level governs data visibility rules and conflict handling. The two properties are related but do not replace each other.

```sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
SET autocommit = 0;

START TRANSACTION;
-- Multiple statements in one transaction.
COMMIT;
```

Avoid disabling autocommit and leaving sessions idle in a transaction; the connection can hold snapshots/locks longer than intended.

## 6. SQL Server: Session Isolation and Snapshot Options

SQL Server has distinct specifics:

- `SET TRANSACTION ISOLATION LEVEL` sets the level for the session and applies to subsequent transactions on that session.
- `READ COMMITTED` can use locking reads or row versioning if the database enables `READ_COMMITTED_SNAPSHOT`.
- `SNAPSHOT` isolation must be allowed at the database level via `ALLOW_SNAPSHOT_ISOLATION`.
- `SNAPSHOT` must be selected before the transaction accesses data and works only when the database is configured to support it.

Example:

```sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;

BEGIN TRANSACTION;

SELECT balance
FROM dbo.accounts
WHERE id = 1;

COMMIT TRANSACTION;
```

Enabling `READ_COMMITTED_SNAPSHOT` does not mean every session is switched to explicit `SNAPSHOT` isolation. Distinguish database options, session isolation, and transaction boundaries. Do not copy PostgreSQL/MySQL syntax directly to SQL Server.

## 7. JDBC: setTransactionIsolation

JDBC defines constants:

| Constant | Level |
|---|---|
| Connection.TRANSACTION_READ_UNCOMMITTED | READ UNCOMMITTED |
| Connection.TRANSACTION_READ_COMMITTED | READ COMMITTED |
| Connection.TRANSACTION_REPEATABLE_READ | REPEATABLE READ |
| Connection.TRANSACTION_SERIALIZABLE | SERIALIZABLE |

Not every driver/DBMS supports every level. If unsupported, the setter can throw `SQLException`.

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    if (!meta.supportsTransactionIsolationLevel(
            Connection.TRANSACTION_SERIALIZABLE)) {
        throw new SQLException("SERIALIZABLE is not supported");
    }

    connection.setTransactionIsolation(
        Connection.TRANSACTION_SERIALIZABLE
    );
    connection.setAutoCommit(false);

    try {
        // executeBusinessSql(connection);
        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }
        throw ex;
    }
}
```

Key points to keep in mind:

1. `supportsTransactionIsolationLevel` indicates what the driver/DBMS declares it supports, not identical semantics across DBMSs.
2. Acquiring a connection from a pool may yield state reset by the pool; do not assume default values.
3. Set isolation before the transaction begins executing.
4. Use the same connection for all statements that belong in the same transaction.
5. Let the framework/pool restore state after commit/rollback.
6. Do not let a rollback failure mask the original exception; attach rollback errors as suppressed exceptions.

## 8. Spring @Transactional: Right Method and Right Propagation

Spring lets you declare isolation on `@Transactional`:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    @Transactional(isolation = Isolation.SERIALIZABLE)
    public void reserveOneProduct(long productId) {
        // Read/check and update inventory in the same transaction.
    }
}
```

The isolation level is applied when the transaction manager creates a new transaction, if supported by the manager/DBMS. The annotation **does not guarantee changing the isolation of an already-existing transaction that the method joins**.

### 8.1. REQUIRED: Joining the Existing Transaction

Spring's default propagation is `REQUIRED`. If an outer method already opened a `READ COMMITTED` transaction, an inner method declaring `SERIALIZABLE` with `REQUIRED` will still join the outer transaction. The already-open transaction determines the isolation level.

```java
@Service
public class CheckoutService {
    @Transactional
    public void checkout() {
        // Outer transaction has already started.
        inventoryService.reserveOneProduct(101L);
    }
}

@Service
public class InventoryService {
    @Transactional(isolation = Isolation.SERIALIZABLE)
    public void reserveOneProduct(long productId) {
        // With REQUIRED, this can join the outer transaction.
    }
}
```

By default, Spring may ignore local isolation/timeout/read-only declarations when joining an existing transaction. Some transaction managers provide `validateExistingTransaction` to reject mismatches. Therefore, if a business rule requires `SERIALIZABLE`, set that level where the transaction actually begins or structure propagation deliberately.

### 8.2. REQUIRES_NEW: Independent Transaction

```java
@Transactional(
    propagation = Propagation.REQUIRES_NEW,
    isolation = Isolation.SERIALIZABLE
)
public void reserveIndependently(long productId) {
    // New transaction, independent of the outer transaction.
}
```

`REQUIRES_NEW` suspends the outer transaction and starts a new one. `SERIALIZABLE` can apply to the new transaction if supported.

This changes business semantics, not just isolation settings. The inner transaction can commit even if the outer transaction rolls back. Meanwhile, the outer transaction may continue holding its connection and locks while suspended; `REQUIRES_NEW` may require an extra connection, putting pressure on the pool.

### 8.3. Self-Invocation and Proxies

In default proxy mode, calling a transactional method from another method on the same bean via `this.method()` normally bypasses the proxy; the annotation on the called method may have no effect. Call through a Spring-managed bean/proxy or use an appropriate transaction management mechanism.

Even when the proxy is active, `REQUIRED` still joins an existing transaction. Inspect both proxy behavior and propagation together, not just the annotation.

## 9. Changing Isolation When a Transaction Already Exists

Avoid arbitrarily changing isolation mid-transaction:

- One or more statements may already have established a snapshot.
- The DBMS may forbid changes inside an active transaction.
- Some syntax allows setting isolation only before the first statement.
- The framework has already bound the connection and transaction metadata.
- A late change cannot fix decisions already made from an older snapshot.

If a business flow requires different semantics, end the current transaction properly and start a new transaction with the appropriate isolation level.

### 9.1. Savepoints Do Not Create a New Transaction

Spring `NESTED` propagation typically uses savepoints inside the existing physical transaction if supported by the manager. A savepoint is not an independent transaction with its own isolation level. Rolling back to a savepoint only undoes partial changes; the outer transaction remains active.

### 9.2. Do Not Use a New Isolation Level to Fix Old Decisions

If a transaction already read an old snapshot and performed calculations, setting a stronger isolation level afterward will not update those calculations automatically. Re-read, check version/conditions, or re-run the entire transaction.

## 10. Choosing Isolation Scope by Workload

| Need | Consideration |
|---|---|
| Simple reads without needing a snapshot across statements | READ COMMITTED if suited to DBMS |
| Multiple reads needing the same snapshot | REPEATABLE READ or appropriate snapshot |
| Invariant spanning multiple rows, risking write skew | SERIALIZABLE, guard row, explicit locking, or constraints |
| Updating a single entity by version | Optimistic locking / version predicate |
| Conditional inventory deduction | Conditional UPDATE and affected row count check |
| Long reports needing point-in-time consistency | Snapshot/reporting design; avoid overly long open transactions |
| Workflow requiring specific locks | Lock exact rows/ranges, keep transaction short |

Do not raise the entire system to `SERIALIZABLE` just to fix one race condition, nor lower the entire system to `READ UNCOMMITTED` to reduce lock waits. Higher levels can increase lock contention or serialization retries depending on the DBMS. Measure on the workload and prepare retries before deploying.

## 11. Isolation Does Not Replace Constraints and Locking

### 11.1. Constraints Protect Invariants

Use `CHECK` for non-negative balances, `UNIQUE` for request keys, and `FOREIGN KEY` for referential integrity. Constraints are enforced by the DBMS across all write paths, not just one service.

### 11.2. Optimistic Locking

```sql
UPDATE products
SET price = 120.00,
    version = version + 1
WHERE id = 10
  AND version = 7;
```

If the affected row count is 0, data changed since the application read it. Reload and resolve the conflict or notify the user. JPA can use `@Version` following a similar pattern.

### 11.3. Pessimistic Locking

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 101
FOR UPDATE;

-- Check and update within the same transaction.

COMMIT;
```

Locks must be acquired on the exact rows/conditions and held until transaction end. A higher isolation level does not automatically replace every business locking requirement.

### 11.4. Retries and Idempotency

`SERIALIZABLE` can return serialization failures; deadlocks can also force transaction rollbacks. When retrying, re-run the entire transaction because outcomes depend on previously read data. Use bounded retries, backoff, and unique request keys to prevent duplicate execution.

If a `COMMIT` outcome is unknown due to a dropped connection, reconcile using the business key rather than blindly submitting a new request.

## 12. Checking Isolation at Runtime

### PostgreSQL

```sql
SHOW transaction_isolation;
SHOW transaction_read_only;

BEGIN ISOLATION LEVEL REPEATABLE READ;
SHOW transaction_isolation;
COMMIT;
```

### MySQL

```sql
SELECT
    @@global.transaction_isolation,
    @@session.transaction_isolation;
```

System variable names may differ in older versions; verify your exact version.

### JDBC

```java
try (Connection connection = dataSource.getConnection()) {
    int level = connection.getTransactionIsolation();
    boolean autoCommit = connection.getAutoCommit();

    System.out.println("Isolation=" + level);
    System.out.println("AutoCommit=" + autoCommit);
}
```

Values read on a connection fetched from a pool do not prove by themselves that the business transaction uses that exact connection. Inspect the connection actually managed by the transaction manager.

In Spring, you can enable appropriate transaction manager logging in development environments to observe transaction start, join, and commit/rollback. Do not enable overly verbose logging indiscriminately in production if it risks exposing sensitive data or adding load.

## 13. Decision Process for Changing Isolation

1. **Identify anomalies to prevent:** dirty read, non-repeatable read, phantom, lost update, or write skew? Write out the failing transaction schedule.
2. **Identify invariants:** which conditions must always hold, and which must be checked atomically with writes?
3. **Identify DBMS and configuration:** DBMS, engine, version, driver, and default isolation.
4. **Choose the smallest suitable scope:** business transaction, session default, or global default; widen scope only after evaluating workloads.
5. **Set before execution:** configure before the first statement requiring protection; if joining an outer transaction, check propagation.
6. **Verify at runtime:** read isolation on the actual connection/transaction and observe the transaction manager.
7. **Handle outcomes:** commit/rollback on the proper branches; retry the entire transaction when errors permit.
8. **Measure impact:** lock waits, latency, throughput, retry rates, connection pool usage, and transaction age.

## 14. Common Misconfiguration Scenarios

| Scenario | Why It Is Wrong | How to Fix |
|---|---|---|
| JDBC setter after the first query | Transaction may already be active; DBMS rejects it | Set before starting the transaction |
| Inner method declares SERIALIZABLE with REQUIRED | Outer transaction governs isolation | Set at the transaction-starting method or split transactions deliberately |
| Changing session isolation then returning connection to pool | Next request may inherit it | Reset connection state |
| Configuring only a single query | Subsequent statements may belong to another transaction | Define transaction boundaries clearly |
| Changing GLOBAL to fix one race condition | Broadly impacts unrelated workloads | Change at the appropriate transaction |
| SERIALIZABLE without retries | DBMS may abort transactions | Retry entire transaction with bounds |
| REQUIRES_NEW solely to switch isolation | Creates unexpected independent commits | Use only when business semantics match |
| Assuming DBMSs with the same level name behave identically | Implementations differ | Read version-specific documentation |

## 15. Scenario Exercises

### A. Setting Isolation Too Late

An application opens a `READ COMMITTED` transaction, reads a balance of 1,000, and then calls JDBC `setTransactionIsolation(SERIALIZABLE)`.

**Answer:** You cannot treat the transaction as elevated to SERIALIZABLE from the start. The setter may be rejected while a transaction is active; late changes do not retroactively alter snapshots and decisions already made. Set isolation before transaction work begins.

### B. Spring REQUIRED

`outer()` opens a `READ COMMITTED` transaction and calls another bean annotated with `@Transactional(isolation = SERIALIZABLE)` using `REQUIRED` propagation.

**Answer:** The inner method joins the existing transaction; it does not automatically upgrade the outer transaction's isolation. Set isolation where the transaction starts, or start an independent transaction if business logic permits.

### C. Spring REQUIRES_NEW

An outer transaction creates an order, calls a `REQUIRES_NEW` method to write an audit record, and then the outer transaction rolls back.

**Answer:** The audit record may already be committed independently. This can be desirable for auditing, but design the meaning of audit logs relative to order status explicitly.

### D. Connection Pool

Request A sets session isolation to `SERIALIZABLE` and finishes. Request B receives the same physical connection.

**Answer:** You cannot assume B gets the database default. Verify that the pool/driver resets session state.

### E. READ UNCOMMITTED on PostgreSQL

An application sets JDBC `TRANSACTION_READ_UNCOMMITTED` expecting to read uncommitted data.

**Answer:** PostgreSQL implements this level as `READ COMMITTED`, so dirty reads do not occur.

## Conclusion

Changing isolation only works when **applied at the right time, on the right connection, to the right transaction, and at the right ownership scope**. Distinguish session defaults, the current transaction, a new transaction, and a method joining an existing transaction. JDBC, PostgreSQL, MySQL, SQL Server, and Spring have different APIs/syntax; in particular, `REQUIRED` does not upgrade an outer transaction's isolation, while `REQUIRES_NEW` introduces an independent commit boundary.

Start from anomalies and business invariants, select semantics suited to your DBMS, configure isolation before the transaction executes, verify at runtime, and prepare retries/rollbacks for every outcome. That prevents configurations that look right in source code yet fail to protect real transactions.
