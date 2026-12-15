# Transactions, commit, rollback, and savepoints in Java 27

A database operation sometimes consists of **multiple SQL statements that must succeed or fail as a single business unit**. For example, transferring 100,000 VND from account A to account B requires at least two changes: debiting A and crediting B. If only the first statement succeeds, the system loses money. If only the second succeeds, the system creates money out of thin air.

A **transaction** is the tool for grouping operations that require consistency. In **Java 27**, the standard JDBC API in package `java.sql` provides methods on `Connection`:

- `setAutoCommit(false)` — begins explicit management of transaction boundaries.
- `commit()` — confirms all changes of the current transaction.
- `rollback()` — requests canceling changes of the current transaction.
- `setSavepoint(...)` and `rollback(savepoint)` — marks and reverts to a point within a transaction, when supported by the database/driver.

This lesson belongs to the **Database Access** chapter in the **Java 27 and Related Knowledge** module. Examples use current standard JDBC, `PreparedStatement`, and `try-with-resources`; obsolete transaction management APIs are not used. Differences across PostgreSQL, MySQL, SQL Server, and other databases are noted as **product-dependent rules**, without assuming all engines behave identically.

## 1. What problem does a transaction solve?

Suppose a money transfer is implemented with two updates:

```sql
UPDATE accounts
SET balance_cents = balance_cents - 10000
WHERE id = 1;

UPDATE accounts
SET balance_cents = balance_cents + 10000
WHERE id = 2;
```

If each statement commits on its own and the second statement fails, the first change is already confirmed and the system loses consistency. Properly, both statements reside in one transaction:

```text
                    ┌────────── TRANSACTION ──────────┐
                    │ Debit A                          │
Begin transaction ──┤ Credit B                         ├──► COMMIT
                    │ Check business conditions        │    if all succeed
                    └───────────────┬─────────────────┘
                                    └─────────────────► ROLLBACK
                                                         if an error requires aborting
```

Desired outcomes:

- **Success:** both A and B balances are updated and committed.
- **Failure:** no partial state where only one side is debited or credited.

**Transactions do not automatically validate every business rule.** The application still must verify balances, affected row counts, primary/unique/foreign key constraints, amount limits, authorization, and concurrency behavior.

## 2. ACID: four properties commonly associated with transactions

| Property | Meaning | In the transfer example |
| --- | --- | --- |
| **Atomicity** | Changes in a transaction confirm or cancel as one unit | Never debit A while forgetting to credit B |
| **Consistency** | A transaction moves the database between valid states per designed constraints and rules | Non-negative balance, valid account keys |
| **Isolation** | Governs how concurrent transactions observe/affect one another | Two withdrawals cannot spend the same balance twice |
| **Durability** | After successful commit, data persists per DBMS guarantees and storage config | Confirmed transfers are not lost per durability contract |

ACID is the goal and contract of a **transaction management system**, not four flags toggled by a single JDBC call. Specifically:

- A transaction can still commit **business-invalid** data if the application skips condition checks and the database lacks proper constraints.
- Isolation levels affect concurrent anomalies; **higher levels are not always free**.
- Durability depends on the DBMS's storage mechanisms and configuration; `Connection.commit()` alone does not make external systems outside the database durable.

## 3. Transaction boundaries live on Connection

In JDBC, a `Connection` represents a database session. SQL statements executed on the **same Connection** participate in that Connection's transaction boundary when auto-commit is disabled.

```java
import java.sql.Connection;

Connection connection = dataSource.getConnection();
connection.setAutoCommit(false);

// PreparedStatements created from this connection
// participate in the transaction managed by connection.
```

The snippet above illustrates an application context with a suitable `dataSource`; a standalone runnable program using `DriverManager` appears later.

**Two statements cannot be grouped into the same transaction merely because they run in the same Java method.** If one statement uses Connection A and the other uses Connection B, they are typically **two separate sessions/transactions**. Calling `DataSource.getConnection()` twice does not guarantee both calls return the same session.

### 3.1. A JDBC connection is not meant to be freely shared across tasks

For a local transaction, keep the `Connection` inside **one clearly owned unit of work**, and do not use one `Connection` concurrently from multiple virtual threads or tasks.

A connection pool can supply connections to many requests, but each request/transaction must borrow a connection per pool rules and **return it upon completion**. A pool does not turn an active transactional `Connection` into an unrestricted shared resource.

## 4. Auto-commit: why the default is dangerous for multi-step operations

By the JDBC contract, a new `Connection` has **auto-commit enabled by default**. In that mode, each regular SQL statement executes and commits as its own transaction upon statement completion.

```java
try (Connection connection = dataSource.getConnection()) {
    System.out.println(connection.getAutoCommit());
    // For a fresh JDBC Connection under the default contract: true.
}
```

**When a statement is considered complete** varies by SQL statement type:

- For DML such as `INSERT`, `UPDATE`, and `DELETE`, the statement normally completes when execution finishes.
- For a `SELECT` returning a `ResultSet`, the statement may not be considered complete under auto-commit rules until the associated `ResultSet` is closed.
- For stored procedures or multiple result sets, all results and update counts must be processed per the contract.

Do not naively assume “auto-commit always commits immediately after `executeQuery()`” while a result set remains open.

### 4.1. Disable auto-commit before executing multiple changes

```java
connection.setAutoCommit(false);

try {
    updateFirstRecord(connection);
    updateSecondRecord(connection);
    connection.commit();
} catch (SQLException error) {
    connection.rollback();
    throw error;
}
```

This is an **illustrative skeleton**; `updateFirstRecord`/`updateSecondRecord` must be implemented, and real code must also preserve rollback errors, close the connection, and handle `RuntimeException`.

Distinguish carefully:

- `setAutoCommit(false)` is **not** an invariant SQL `BEGIN` command on every DBMS; the JDBC driver manages transaction start per contract when appropriate work occurs.
- With auto-commit off, `commit()` and `rollback()` are the transaction-ending points.
- After `commit()` or `rollback()`, the `Connection` remains usable for a new transaction; it is **not closed** by these calls.

### 4.2. Changing auto-commit mid-transaction can auto-commit!

A very error-prone rule:

> If `setAutoCommit(...)` is called **and the auto-commit state actually changes during an active transaction**, the current transaction is committed per the `Connection.setAutoCommit` contract.

```java
connection.setAutoCommit(false);
updateAccount(connection);

// DO NOT do this as a way to "cancel" or "clean up":
connection.setAutoCommit(true); // May COMMIT the open transaction!
```

To cancel, **call `rollback()` first**. To confirm, **call `commit()` first**.

Calling `setAutoCommit` with a value that does not change the current mode is a no-op under the JDBC contract. Still, never build transaction logic around toggling modes mid-operation.

### 4.3. Do not configure Connection via SQL when JDBC provides an API

Where JDBC provides `setAutoCommit` or `setTransactionIsolation`, use the JDBC API rather than issuing raw SQL statements that alter connection settings and expecting the driver to know the new state. This matters especially with connection pools, which track and restore session state.

## 5. Commit: confirming a transaction

`Connection.commit()` confirms all changes performed in the current transaction per DBMS rules and releases locks held by the transaction per contract.

```java
connection.setAutoCommit(false);

try (PreparedStatement statement = connection.prepareStatement(
        "UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?")) {

    statement.setLong(1, 5000L);
    statement.setLong(2, 2L);

    int affected = statement.executeUpdate();
    if (affected != 1) {
        throw new SQLException("Expected exactly one matching account");
    }

    connection.commit();
}
```

This is a principle-illustrating fragment, not a full method handling all errors. The key point is that `executeUpdate()` reports the affected row count; do not commit simply because SQL **did not throw an exception** if business rules also require exactly one row modified.

### 5.1. A failed commit can leave an uncertain outcome

If `commit()` throws `SQLException` because the network dropped or the database connection broke at the moment of confirmation, the application may **not know for certain whether the server committed the transaction**. Throwing an exception does not automatically prove the database rolled back.

System-level handling:

1. Record the event and error cause using secure logging.
2. Treat a failing `Connection` as **untrusted** if its state cannot be re-verified.
3. Use an **idempotency key**, unique transaction ID, ledger, or reconciliation mechanism to prevent duplicate writes on retry.
4. Never blindly retry a money transfer simply because a connection error occurred during or right after `commit()`.

This is why financial transactions require idempotency and reconciliation design, not merely a `try/catch` block.

## 6. Rollback: canceling all uncommitted changes

`Connection.rollback()` asks the DBMS to undo changes in the **current transaction**, returning to the state prior to that transaction.

```java
connection.setAutoCommit(false);

try {
    updateOrder(connection);
    updateInventory(connection);
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        failure.addSuppressed(rollbackError);
    }
    throw failure;
}
```

Here the update helpers are illustrative, and `Connection` management via `try-with-resources` is omitted.

Intentional rollback error handling:

- Preserve the **initial failure** so investigators know why the business operation failed.
- If `rollback()` also fails, attach the rollback error to `failure` via `addSuppressed(...)` instead of replacing the root cause.
- Never treat a successful rollback as proof that side effects **outside the database** were also undone.

### 6.1. Rollback does not undo effects outside the transaction

The following actions **do not automatically roll back** with a JDBC transaction:

- Emails already sent or notifications pushed.
- HTTP requests already processed by another system.
- Files already written to the filesystem.
- Messages already published to a message broker without coordinated transactional support.
- Writes to **another database on a different Connection**.

When consistency between a database and external systems is required, consider modern patterns such as **transactional outbox**, idempotent design, or saga/compensation across system boundaries. A local JDBC transaction covers only the resource managed by that connection; it does not turn every service into a distributed transaction.

## 7. Commit, rollback, and close are three distinct operations

| Call | Primary effect | Closes Connection? | Commits changes? |
| --- | --- | --- | --- |
| `commit()` | Ends transaction by confirming | No | Yes |
| `rollback()` | Ends transaction by undoing | No | No |
| `close()` | Releases Connection/JDBC resources | Yes, per contract | **Must not be used to decide commit/rollback** |
| `setAutoCommit(true)` | Changes transaction management mode | No | Can **commit the active transaction** if mode changes |

The `Connection.close()` Javadoc warns: closing a connection while a transaction is still active yields **implementation-defined results**. Applications must commit or roll back **explicitly before closing**.

### 7.1. Why isn't try-with-resources enough on its own?

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    executeBusinessStatements(connection);
}
// NOT guaranteed to auto-rollback under the JDBC contract.
```

`try-with-resources` guarantees calling `close()`, but **does not replace** an explicit `commit()`/`rollback()` branch.

In practice, `Connection.close()` on a pool usually returns the wrapper to the pool rather than closing the physical socket immediately, yet that is **the pool's contract**, not a license to abandon open transactions. Understand how your pool resets state and evicts broken connections.

## 8. Complete example: money transfer using one JDBC transaction

The program below uses the Java SE 27 API and PostgreSQL SQL for a hands-on lab. The PostgreSQL JDBC driver is an **external dependency outside the JDK**; you must place the driver on the runtime. The `Connection`, `PreparedStatement`, and `DriverManager` APIs remain standard JDBC.

### 8.1. Preparing the test database

Create a test database `jdbc_lab` using your environment's PostgreSQL administration tools, then run:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL CHECK (balance_cents >= 0)
);

INSERT INTO accounts (id, balance_cents) VALUES
    (1, 200000),
    (2, 50000);
```

Use integers representing the **smallest currency unit** in the demo to avoid rounding errors from `double`. For currencies/units with richer requirements, use `DECIMAL/NUMERIC` and `BigDecimal` per your product's precision/scale policy.

Set environment variables for the application:

```text
JDBC_URL=jdbc:postgresql://localhost:5432/jdbc_lab
JDBC_USER=lab_user
JDBC_PASSWORD=<assigned-password>
```

These are **sample environment variable names**, not configuration strings to commit to source control. The DB account needs appropriate privileges and should be dedicated to the test environment.

### 8.2. Complete Java code

Create `JdbcTransactionDemo.java`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class JdbcTransactionDemo {

    private JdbcTransactionDemo() {}

    public static void main(String[] args) throws SQLException {
        String url = Objects.requireNonNull(
                System.getenv("JDBC_URL"), "Missing JDBC_URL");
        String user = Objects.requireNonNull(
                System.getenv("JDBC_USER"), "Missing JDBC_USER");
        String password = Objects.requireNonNull(
                System.getenv("JDBC_PASSWORD"), "Missing JDBC_PASSWORD");

        transfer(url, user, password, 1L, 2L, 10_000L);
        System.out.println("Transferred 10000 minor currency units.");
    }

    static void transfer(
            String url, String user, String password,
            long sourceId, long targetId, long amountCents)
            throws SQLException {

        if (sourceId == targetId || amountCents <= 0) {
            throw new IllegalArgumentException(
                    "Accounts must differ and amount must be positive");
        }

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {

            // JDBC foundation: both UPDATEs share one transaction.
            connection.setAutoCommit(false);

            try {
                int debitCount;
                try (PreparedStatement debit =
                             connection.prepareStatement(
                                     "UPDATE accounts "
                                   + "SET balance_cents = balance_cents - ? "
                                   + "WHERE id = ? AND balance_cents >= ?")) {

                    debit.setLong(1, amountCents);
                    debit.setLong(2, sourceId);
                    debit.setLong(3, amountCents);
                    debitCount = debit.executeUpdate();
                }

                if (debitCount != 1) {
                    throw new SQLException(
                            "Source account missing or insufficient funds");
                }

                int creditCount;
                try (PreparedStatement credit =
                             connection.prepareStatement(
                                     "UPDATE accounts "
                                   + "SET balance_cents = balance_cents + ? "
                                   + "WHERE id = ?")) {

                    credit.setLong(1, amountCents);
                    credit.setLong(2, targetId);
                    creditCount = credit.executeUpdate();
                }

                if (creditCount != 1) {
                    throw new SQLException("Target account does not exist");
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

To run on JDK 27, place a compatible **PostgreSQL JDBC driver** on the classpath/module path matching your deployment setup, then compile and run the class. The JDK provides only the JDBC API and **does not bundle a PostgreSQL driver**.

With the initial data above, a single successful run leaves:

| Account | Before transfer | After transfer |
| --- | ---: | ---: |
| `id = 1` | 200000 | 190000 |
| `id = 2` | 50000 | 60000 |
| **Total** | **250000** | **250000** |

Values are in minor currency units. Running the program multiple times without resetting the database will continue changing balances; do not treat this table as an invariant result across repeated runs.

### 8.3. Why is the code structured this way?

1. **Single Connection:** both `UPDATE`s use the same connection, so they share one transaction.
2. **Auto-commit disabled:** neither `UPDATE` commits individually.
3. **`PreparedStatement`:** values are bound via `?` parameters instead of concatenating input strings into SQL.
4. **Condition `balance_cents >= ?`:** checks sufficient funds **inside the `UPDATE` itself**, reducing risks from reading a balance first and writing later.
5. **Row-count validation:** if an account is missing or the condition fails, throws an exception before committing.
6. **Single `commit()`:** confirms only when both debit and credit succeed.
7. **`rollback()` on error:** cancels the transaction and retains any rollback error.
8. **`try-with-resources`:** closes `PreparedStatement` and `Connection` even when an exception occurs.

The example uses `DriverManager` to stay self-contained on the Java side and highlight the `Connection` boundary. In production applications, prefer obtaining connections from a properly configured `DataSource` and connection pool; **never share an active transactional Connection across requests**.

### 8.4. Limitations of the transfer demo

This is a **transaction example**, not a production payment system. You would still need:

- Idempotency keys and a transaction/ledger table to prevent duplicates on client retry.
- Overflow protection on the receiving column and currency unit validation.
- Authorization and account-ownership verification.
- Policies for deadlocks, serialization failures, and ambiguous commit failures.
- Transaction timeouts, monitoring, and connection quotas.
- Rules for two concurrent transfers between the same pair of accounts.
- Proper audit trails, ensuring no accidental side effects escape the transaction.

`UPDATE ... WHERE balance_cents >= ?` avoids a common **check-then-act race**; it does not replace overall concurrency and ledger architecture.

## 9. Savepoints: rollback checkpoints inside a single transaction

A **savepoint** marks a position inside a transaction. Calling `rollback(savepoint)` discards changes **made after the marker** while keeping changes **made before that point** in an **uncommitted** state.

```text
Open transaction (autoCommit=false)
  │
  ├─ A: update order            ──► uncommitted change A
  │
  ├─ SAVEPOINT S
  │
  ├─ B: write optional metadata ──► uncommitted change B
  │
  ├─ ROLLBACK TO S              ──► discards B, preserves uncommitted A
  │
  ├─ C: update valid statistics
  │
  └─ COMMIT                     ──► confirms A and C
```

Key points:

- `rollback(savepoint)` **does not end the transaction** and is not equivalent to `commit()`.
- Calling argumentless `rollback()` afterward discards both uncommitted A and C.
- Calling `commit()` afterward confirms the remaining changes.
- A savepoint is **not an independent nested transaction**. It has no separate commit and does not turn inner operations into a distributed transaction.

### 9.1. Creating named or unnamed savepoints

```java
import java.sql.Savepoint;

connection.setAutoCommit(false);

Savepoint checkpoint = connection.setSavepoint();
Savepoint named = connection.setSavepoint("before_optional_note");
```

Notes:

- `setSavepoint()` returns an unnamed `Savepoint` with a driver-managed ID.
- `setSavepoint("name")` returns a named savepoint.
- `Savepoint.getSavepointId()` applies only to **unnamed** savepoints.
- `Savepoint.getSavepointName()` applies only to **named** savepoints.
- Calling the wrong getter may throw `SQLException`; do not call both assuming both always hold data.

### 9.2. Do not use savepoints in auto-commit mode

`Connection.setSavepoint(...)` requires the `Connection` **not to be in auto-commit mode**. Drivers may throw `SQLException` if auto-commit is still enabled or if participating in a distributed transaction that disallows it.

```java
// Invalid context:
// connection.setAutoCommit(true);
// Savepoint point = connection.setSavepoint(); // SQLException
```

Creating a savepoint does not toggle auto-commit; set up the transaction properly from the start.

## 10. Example: partial rollback while still committing the main work

Suppose a transaction must persist a required order while an *internal note* is optional. After inserting the order, you can place a savepoint before writing the note.

This illustrative snippet runs **inside a transaction with auto-commit off** and assumes `orders` and `order_notes` tables with matching keys:

```java
// Auto-commit disabled and driver verified to support savepoints.
insertOrder(connection, orderId);

Savepoint beforeOptionalNote =
        connection.setSavepoint("before_optional_note");

try {
    insertOptionalNote(connection, orderId, note);
    connection.releaseSavepoint(beforeOptionalNote);
} catch (SQLException noteError) {
    // Only ignore if this error is GENUINELY an allowed
    // optional-note failure per business policy.
    if (!isAllowedOptionalNoteFailure(noteError)) {
        throw noteError;
    }

    connection.rollback(beforeOptionalNote);
    connection.releaseSavepoint(beforeOptionalNote);
}

// Main transaction remains open.
connection.commit();
```

This is an **architectural fragment**; `insertOrder`, `insertOptionalNote`, and `isAllowedOptionalNoteFailure` must be implemented per your database and business policy. An outer **full-transaction** rollback handler must still wrap it for any non-ignorable failure.

**Never catch every `SQLException` and ignore it after `rollback(savepoint)`.** Connection loss, deadlocks, missing tables, or broken transaction states are not equivalent to an optional metadata error. Treat an error as ignorable only when accurately classified and verified against business rules, such as a specific anticipated constraint.

A practical note: in PostgreSQL, once an SQL statement inside a transaction throws an error, subsequent statements are rejected until the transaction is rolled back or rolled back to an appropriate savepoint. This is one reason to place the savepoint **before** the potentially failing statement. Specific error-handling rules must still be verified against your DBMS/driver.

### 10.1. Releasing a savepoint differs from committing

`connection.releaseSavepoint(point)` frees the **marker**, without committing the transaction. Per the JDBC contract, releasing a savepoint can also invalidate savepoints created **after it**. Do not retain a `Savepoint` object and reuse it after it has been released or after the transaction ends.

`rollback(savepoint)` likewise invalidates savepoints created after the target checkpoint. When nesting multiple savepoints, organize creation/rollback/release in stack order rather than keeping arbitrary references.

## 11. Checking whether the database and driver support savepoints

Not every database/driver supports every JDBC feature. Check explicitly:

```java
import java.sql.DatabaseMetaData;
import java.sql.SQLFeatureNotSupportedException;

DatabaseMetaData metadata = connection.getMetaData();

if (!metadata.supportsSavepoints()) {
    throw new SQLFeatureNotSupportedException(
            "Database/driver does not support savepoints");
}
```

Depending on the driver, calling `setSavepoint`, `rollback(Savepoint)`, or `releaseSavepoint` can still raise `SQLFeatureNotSupportedException`/`SQLException`.

**Do not treat savepoints as guaranteed across all databases.** If business logic needs partial rollback, you can:

- Choose a database/driver verified to support savepoints.
- Redesign the unit of work so it does not continue after an error.
- Move the optional step into an independent **post-commit** job where appropriate, using idempotency/outbox if needed.

For applications supporting multiple DBMSs, test rollback and retry scenarios on every target engine. Checking `supportsSavepoints()` is an initial guard, not a substitute for integration tests.

## 12. Transaction isolation: when multiple transactions run concurrently

A transaction can behave properly in isolation yet fail when two clients read and write concurrently. JDBC provides isolation level constants on `Connection`:

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
| --- | --- | --- | --- |
| `TRANSACTION_READ_UNCOMMITTED` | Possible | Possible | Possible |
| `TRANSACTION_READ_COMMITTED` | Prevented per JDBC definition | Possible | Possible |
| `TRANSACTION_REPEATABLE_READ` | Prevented | Prevented | Possible |
| `TRANSACTION_SERIALIZABLE` | Prevented | Prevented | Prevented |

The table presents **minimum JDBC guarantees** for the three standard anomalies:

- **Dirty read:** reading uncommitted data from another transaction.
- **Non-repeatable read:** reading the same row twice within one transaction may observe different values after another transaction commits.
- **Phantom read:** executing the same predicate query twice returns a different set of rows because another transaction inserted/deleted/updated matching rows.

Actual implementations via **MVCC, locking, or snapshots** vary among DBMSs. A level may prevent additional phenomena, or an engine may have specific rules regarding serialization failures, write skew, and row locks.

### 12.1. Reading and changing the isolation level

```java
int previousIsolation = connection.getTransactionIsolation();

boolean supported = connection.getMetaData()
        .supportsTransactionIsolationLevel(
                Connection.TRANSACTION_SERIALIZABLE);

if (!supported) {
    throw new SQLFeatureNotSupportedException(
            "SERIALIZABLE is not supported");
}

connection.setTransactionIsolation(
        Connection.TRANSACTION_SERIALIZABLE);
```

In this snippet, `java.sql.Connection` and `java.sql.SQLFeatureNotSupportedException` must be imported; it is a **configuration fragment**, not a complete transaction.

Set isolation **before a transaction starts**, not mid-transaction. The Javadoc notes that changing isolation mid-transaction has **implementation-dependent results**. With a connection pool, restoring isolation afterward must also follow the pool's policy while the connection is in a safe state.

### 12.2. Isolation does not replace concurrency control

Even with a reasonable isolation level, a “read value → compute in Java → overwrite value” pattern can cause a **lost update** without protection.

Anti-pattern example:

```java
// Two transactions can read the same stale version/balance.
// long amount = readBalance(connection, id);
// updateBalance(connection, id, amount - 1000);
```

Modern protections include:

- A conditional `UPDATE` performing addition/subtraction **in the database**.
- **Optimistic locking** with a `version` column, updating `WHERE id = ? AND version = ?` and checking the affected row count.
- Explicit row locking, such as `SELECT ... FOR UPDATE` when supported by the DBMS and policy.
- Higher isolation levels paired with retry handling for serialization failures.

Choose a strategy based on the data model, contention, isolation semantics, and actual DBMS; no single simple pattern fits all systems.

## 13. Optimistic locking and checking updated row counts

A model using a version column:

```sql
CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    content TEXT NOT NULL
);
```

When updating, the application knows the version read earlier, e.g., `version = 5`:

```sql
UPDATE documents
SET content = ?, version = version + 1
WHERE id = ? AND version = ?;
```

In Java:

```java
try (PreparedStatement update = connection.prepareStatement(
        "UPDATE documents "
      + "SET content = ?, version = version + 1 "
      + "WHERE id = ? AND version = ?")) {

    update.setString(1, newContent);
    update.setLong(2, documentId);
    update.setLong(3, expectedVersion);

    int changed = update.executeUpdate();
    if (changed != 1) {
        throw new SQLException(
                "Data was modified concurrently or no longer exists");
    }
}
```

This fragment assumes variables provided from context. If another request already incremented the version, `version = ?` no longer matches and the updated row count is 0. This lets code detect a **conflict** rather than silently overwriting newer data.

With multiple tables in a transaction, you still need `commit()` once all conditions pass; optimistic locking **does not replace transactions**.

## 14. Deadlocks, serialization failures, and retry policies

When two transactions update resources in opposite orders, the DBMS can detect a **deadlock** and abort one transaction. Under high isolation, transactions can also fail due to **serialization conflicts**.

Example update ordering:

```text
Transaction A: locks account 1 ──► wants to lock account 2
Transaction B: locks account 2 ──► wants to lock account 1
```

Both can wait on each other. Measures to reduce likelihood:

1. **Access rows in a consistent lock order** across all transactions.
2. Keep transactions **short**; never make HTTP calls or wait for user input while holding locks.
3. Open transactions only when ready to run DB operations.
4. Configure lock timeouts, statement timeouts, and connection limits suitable for the DBMS.
5. Inspect driver SQLState/exceptions to classify deadlocks, serialization failures, constraint violations, and connection errors.

### 14.1. When retrying, retry the entire unit of work

When the database reports an error classified as **retryable**, you cannot simply re-run the last SQL statement because the old transaction's state and locks may no longer be valid. Typical flow:

```text
Begin transaction
  ├── Execute all DB steps
  ├── Commit
  ├── Success ─► done
  └── Error classified as retryable
         ├── Rollback / discard broken connection
         ├── Short wait with jitter, capped attempts
         └── Restart from a fresh transaction
```

Never retry indefinitely. For errors with **uncertain commit outcomes**, check via an idempotency key or reconciliation before re-applying business side effects.

SQLState codes follow specific groups and conventions; do not assume one mapping table is identical across all databases/drivers. Subclasses like `SQLTransactionRollbackException` and `SQLTransientException` offer additional signals, yet do not replace a retry policy verified for your specific driver.

## 15. SQLException and preserving root causes during cleanup

The transaction body can fail, and then `rollback()` itself can throw if the connection dropped. Cleanup failures **should not accidentally mask the original error**.

Pattern:

```java
try {
    performChanges(connection);
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

Combine with an outer `try-with-resources` to release the connection and statements. `try-with-resources` itself also supports **suppressed exceptions** when `close()` fails while a primary exception is active.

Diagnostic fields for backend logging:

- `SQLException.getSQLState()` — SQLState code per driver/DBMS.
- `SQLException.getErrorCode()` — vendor-specific code.
- `SQLException.getNextException()` — chained SQL errors if provided by the driver.
- Business operation name, correlation ID, safe connection/transaction ID, and elapsed time.

**Never log passwords, connection strings with credentials, or sensitive personal data.** Under high load, avoid logging full user SQL parameters without a data-protection policy.

## 16. Isolation configuration, auto-commit, and connection pools

In real applications, `javax.sql.DataSource` is typically used to obtain connections. Many `DataSource` implementations are connection pools, though JDBC does not require every `DataSource` to be pooled.

```java
import javax.sql.DataSource;
import java.sql.Connection;

static void performUnitOfWork(DataSource dataSource) throws Exception {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            // SQL statements belonging to the same transaction.
            performBusinessSql(connection);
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
```

This is a skeleton example; `performBusinessSql` must be implemented. It scopes the `Connection` and **closes it after committing/rolling back**, though production code also needs a policy for connections left in an uncertain state if commit/rollback fails.

### 16.1. Why understand pool state reset?

A Connection borrowed from a pool carries session state such as:

- `autoCommit`.
- Transaction isolation.
- `readOnly`.
- Catalog/schema.
- Holdability and other session settings.
- An open or failed transaction.

Good pools generally reset/roll back state on return, yet you must read the **contract of the pool in use**. Do not assume flags are automatically restored via some universal Java SE mechanism.

In particular, avoid two errors:

1. Calling `setAutoCommit(true)` in `finally` **before the transaction has been explicitly committed/rolled back**: it can accidentally commit.
2. Returning a failing Connection of unknown state to the pool and reusing it as if clean. When a Connection is no longer trustworthy, follow the pool's eviction/discard policy.

If a library/framework is **managing the transaction** (such as an application transaction manager), never manually call `commit`, `rollback`, or close the framework's Connection unless the contract grants that authority to the current code.

## 17. Savepoints do not solve every problem

Savepoints only support **partial rollback inside a local transaction** when permitted by the driver/DBMS. They do not:

- Independently commit one part and roll back the rest like true nested transactions.
- Safely coordinate transactions across multiple connections or databases.
- Undo emails, HTTP requests, or queue messages already sent externally.
- Automatically resolve deadlocks or serialization failures.
- Ignore arbitrary SQL errors while keeping the database session healthy.
- Automatically improve performance: adding savepoints and holding transactions longer carry overhead.

A useful design rule: if operation B **must** succeed alongside A, do not use a savepoint to ignore B's failure and still commit A. If B is **genuinely optional**, you can use a savepoint or split B into post-commit work, while expressing business states and consequences clearly.

## 18. Testing transactions: verifying both success and failure paths

Integration tests should run against a **database and driver close to production**, especially for isolation, savepoints, and SQLState. Key scenarios:

| Scenario | What to verify |
| --- | --- |
| Both UPDATEs succeed | Both commit cleanly, total balance conserved |
| Source account insufficient balance | Debited row count is 0, rolled back, balances unchanged |
| Destination account missing | Provisional debit rolled back, restoring source balance |
| CHECK/unique/foreign key violation | No half-finished transaction data left behind |
| Error on second SQL statement | Error propagated; transaction not partially committed |
| Rollback failure | Original error intact, rollback error attached as suppressed |
| Savepoint with valid optional-step failure | Pre-savepoint work kept, post-savepoint discarded, commits only per policy |
| Database without savepoint support | Missing capability detected and handled cleanly |
| Two concurrent withdrawals | Never overdraws balance; concurrency strategy works |
| Deadlock/serialization conflict | Detected and retried with bounded attempts if appropriate |
| Connection lost during commit | No blind retry; relies on idempotency/reconciliation |
| Connection closed after transaction | No lingering open transactions; locks and connection released |

Do not unit-test a method calling `commit()` against a mock and assume atomicity is verified. Correctness depends on the **real database engine, driver, SQL statements, and isolation**.

## 19. Common mistakes table

| Practice | Problem | Remedy |
| --- | --- | --- |
| Running two UPDATEs with default auto-commit | Each statement can commit individually | Disable auto-commit before multi-step transactions |
| Thinking one Java method equals one transaction | May be using two separate Connections | Maintain one explicit connection/transaction owner |
| Calling `commit()` in auto-commit mode | JDBC throws `SQLException` | Commit explicitly only when auto-commit is off |
| Closing a connection with open transaction expecting auto-rollback | Implementation-defined behavior | Explicitly commit/rollback before close |
| Calling `setAutoCommit(true)` to “reset” after error | May auto-commit uncommitted changes | Rollback first; restore only in safe state |
| Ignoring `executeUpdate()` row count | Can commit when zero rows were modified | Check row counts per business invariant |
| Catching `SQLException` and forgetting rollback | Transaction stays open/holding locks | Rollback branch preserving original error |
| Rollback error hiding primary exception | Hard to diagnose root cause | `addSuppressed(...)` |
| Using `setSavepoint` with auto-commit enabled | Throws `SQLException` | Disable auto-commit and check support |
| Thinking `rollback(savepoint)` ends the transaction | Uncommitted changes still remain | Commit/rollback the whole transaction afterward |
| Thinking `releaseSavepoint` commits data | Only removes the marker | Call `commit()` when all work is done |
| Swallowing all errors in optional step | May hide serious infrastructure errors | Ignore only classified errors per contract |
| Changing isolation mid-transaction | Inconsistent behavior across DBMSs | Configure before transaction, check support |
| Reading then writing balance in Java without guard | Lost update / check-then-act race | Conditional UPDATE, versioning, or locking |
| Holding transaction open during HTTP calls | Long locks, higher deadlock/timeout risk | Short transactions, outbox when coordinating externally |
| Retrying after ambiguous network commit error | May execute twice | Idempotency keys, reconciliation |
| Passing same Connection to multiple virtual threads | Transaction and session state dangerously shared | One connection per transaction/task via pool |
| Using `double` for exact monetary amounts | Representation and rounding errors | `BigDecimal` or integer minor units |
| Treating savepoint as an independent nested transaction | No separate commit | Use strictly for partial rollback; redesign architecture if needed |

## 20. Transaction decision workflow in Java 27

Before writing multi-step database logic, answer:

1. **What business unit must be atomic?** Identify the exact set of operations that must commit/rollback together.
2. **Do all SQL statements use the same Connection?** If not, a local transaction does not span them all.
3. **What state is auto-commit in?** Disable it before starting the unit of work.
4. **Who owns the Connection?** Does this code borrow and close it, or does a framework transaction manager manage it?
5. **Are success conditions explicit?** Check affected row counts, version, constraints, and business validation.
6. **If an exception occurs, is rollback called?** Preserve the original cause and suppressed failures.
7. **Is any optional step allowed to abort individually?** Use savepoints only when driver-supported and business-valid.
8. **Which call ends the transaction?** Commit when conditions pass; roll back on error; **never let close decide**.
9. **Are concurrent transactions possible?** Pick appropriate isolation and concurrency control.
10. **Is retry needed?** Retry only retryable errors, bound attempts, and ensure idempotency.
11. **Are external services called in the transaction?** Separate side effects and consider outbox/saga.
12. **Tested on a real DB?** Verify success, rollback, savepoints, deadlocks, network failures, and pool cleanup.

**Remember:** In Java 27 JDBC, **transactions are bound to a Connection**, `setAutoCommit(false)` hands commit/rollback control to the application, `commit()` confirms the entire unit of work, `rollback()` cancels the transaction, and `rollback(savepoint)` reverts only **partially**. The hardest part is not JDBC syntax, but **drawing proper business boundaries, error handling, and concurrency control**.

## 21. Official Java SE 27 references

- [`java.sql.Connection` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html): auto-commit, commit, rollback, close, transaction isolation, savepoints, and rules for active transactions.
- [`java.sql.Savepoint` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Savepoint.html): named/unnamed savepoints and methods to retrieve name/ID.
- [`java.sql.DatabaseMetaData` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/DatabaseMetaData.html): `supportsSavepoints`, `supportsTransactions`, `supportsTransactionIsolationLevel`, and DBMS/driver capabilities.
- [`java.sql.PreparedStatement` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html): `?` parameter binding, SQL execution, and checking affected row counts.
- [`java.sql.SQLException` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor error code, chained exceptions.
- [`java.sql.SQLTransactionRollbackException` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html): JDBC exception category for transaction rollbacks.
- [`javax.sql.DataSource` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html): obtaining a `Connection` from a data source provider.
- [Oracle JDBC Tutorial — Using Transactions](https://docs.oracle.com/javase/tutorial/jdbc/basics/transactions.html): transaction and savepoint concepts; use the Java 27 Javadoc as the authoritative source for current API contracts.
