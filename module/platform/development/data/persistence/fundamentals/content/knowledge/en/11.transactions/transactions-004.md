# Starting, Committing, and Rolling Back Transactions

In the persistence layer of a Java application, a business operation often needs to modify **multiple records as a single unit**. For example, transferring 100,000 VND from account A to account B requires two balance updates and a history record. If money has been deducted from A and the system encounters an error before crediting B, the data becomes corrupted. A **database transaction** is the mechanism for grouping related operations and deciding: **accept all via commit**, or **discard uncommitted changes via rollback**.

This lesson belongs to the **Transactions** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is to know when to start a transaction, what happens on commit/rollback, and how to implement safe transaction boundaries in JDBC or a Java persistence layer. SQL examples primarily use PostgreSQL; for other DBMSs, check their specific syntax and behavior.

## 1. Why Must There Be a Transaction Boundary?

Consider three statements:

~~~sql
UPDATE accounts SET balance = balance - 100000 WHERE id = 1;
UPDATE accounts SET balance = balance + 100000 WHERE id = 2;
INSERT INTO transfer_log (operation_id, from_account_id, to_account_id, amount)
VALUES ('TX-2026-0001', 1, 2, 100000);
~~~

If each statement commits automatically right after running, the first statement may already be durably persisted when the second statement suffers a connection failure. Afterward, **rolling back the second statement cannot undo the already committed first statement**.

The proper transaction boundary is:

~~~text
Begin transaction
    |
    +--> Debit A
    |
    +--> Credit B
    |
    +--> Write transfer history
    |
    +--> Check if all steps succeeded?
             |
             +--> Yes -----> COMMIT ------> Complete
             |
             +--> No ------> ROLLBACK ----> Discard uncommitted changes
~~~

The three operations are placed under **the same transaction on the same database connection**. If any step fails to meet business requirements, the persistence layer requests a rollback. If all succeed, the persistence layer requests a commit.

Distinguish clearly:

- **SQL operation succeeded**: the database executed a statement; this does not necessarily mean the entire business operation is done.
- **Transaction succeeded**: all business conditions are met and the **COMMIT** command completes successfully.
- **Statement affects 0 rows**: not necessarily a syntax or DBMS error, yet it can be a business failure. For instance, debiting with a sufficient-balance condition that updates 0 rows **must trigger a rollback decision**.
- **Rollback**: undoes uncommitted changes belonging to the transaction; it has no ability to "turn back time" on an already confirmed commit.

## 2. Three Fundamental Operations: BEGIN, COMMIT, ROLLBACK

### 2.1. Starting a Transaction

In PostgreSQL, a transaction can be started explicitly with:

~~~sql
BEGIN;
-- SQL statements in the same transaction...
~~~

Some DBMSs also support **START TRANSACTION**. In Java JDBC, the common approach is disabling auto-commit mode on the **Connection**:

~~~java
connection.setAutoCommit(false);
~~~

Subsequent statements then execute inside an application-controlled transaction; the transaction starts according to JDBC and driver behavior, usually upon executing the first statement after disabling auto-commit. It is not necessary to send an additional **BEGIN** over SQL on the same JDBC Connection.

**Check the actual auto-commit state.** A new JDBC Connection normally has **autoCommit = true** per the JDBC specification; a connection managed by a pool/framework might be configured differently. When auto-commit is enabled, **each SQL statement is typically committed individually upon completion**. That is very different from requiring "three operations to succeed or fail together."

### 2.2. COMMIT: Accepting the Transaction

~~~sql
BEGIN;

UPDATE accounts SET balance = balance - 100000 WHERE id = 1;
UPDATE accounts SET balance = balance + 100000 WHERE id = 2;

COMMIT;
~~~

**COMMIT** instructs the DBMS to end the transaction by confirming its changes. When the database returns success, the changes are committed according to the DBMS's guarantees and durability configuration; other connections can observe the changes according to their isolation levels. Locks held by the transaction are released per DBMS mechanics.

Note: the SQL snippet only illustrates syntax. In a real application, you must check **updated row counts**, valid balances, account existence, and constraints before committing. If the debit statement updates 0 rows while the credit statement updates 1 row, **you must not commit**.

### 2.3. ROLLBACK: Discarding Uncommitted Work

~~~sql
BEGIN;

UPDATE accounts SET balance = balance - 100000 WHERE id = 1;
-- Invalid business condition detected or subsequent statement failed.

ROLLBACK;
~~~

**ROLLBACK** ends the transaction by discarding uncommitted data changes in that transaction. Depending on the DBMS, it also releases locks associated with the transaction. After a rollback, the application can start a new transaction on a still-usable connection.

An example to experiment with:

~~~sql
BEGIN;
UPDATE accounts SET balance = balance + 500 WHERE id = 1;
SELECT balance FROM accounts WHERE id = 1; -- Inside the transaction, +500 is visible.
ROLLBACK;
SELECT balance FROM accounts WHERE id = 1; -- The +500 change above is gone.
~~~

This example assumes no concurrent transaction interferes with the record and the statements run without error. A **SELECT within the same transaction** normally sees changes made by that transaction itself, even though they are not yet committed.

## 3. Transaction Lifecycle and States to Understand

~~~mermaid
flowchart TD
    A["Not started / Auto-commit"] --> B["Begin transaction"]
    B --> C["Execute SQL"]
    C --> D{"All steps valid?"}
    D -->|Yes| E["COMMIT"]
    D -->|No| F["ROLLBACK"]
    E --> G["Committed"]
    F --> H["Rolled back"]
    C -->|SQL error puts transaction in error state| I["Transaction in aborted state"]
    I --> F
~~~

The diagram shows application logic, not every internal state of each DBMS. Specifically in PostgreSQL, a normal SQL error inside a transaction can put the transaction into an **aborted state**: subsequent commands are rejected until **ROLLBACK** or, if a suitable savepoint exists, **ROLLBACK TO SAVEPOINT**.

| Scenario | Correct Action |
|---|---|
| Transaction started and all steps succeed | Check business conditions, then **COMMIT** |
| An SQL statement or business condition fails | **ROLLBACK**, return a contextual error |
| Already committed successfully, then the app changes its mind | Perform a compensating business operation in a **new transaction** if needed; the old rollback no longer applies |
| Connection drops right when sending COMMIT | **Outcome uncertain**, reconcile via transaction ID / idempotency |
| App did not explicitly commit, yet the connection is closed | Do not rely on closing a connection to guarantee rollback; manage transactions explicitly |

**The transaction boundary should match the business invariant boundary.** If transferring money requires preserving the total balance and recording history successfully, all related operations must reside in the same transaction when they belong to the same transaction-capable database.

## 4. How Does BEGIN–COMMIT–ROLLBACK Relate to ACID?

The four ACID properties are commonly used to explain transactions, yet **do not assume simply writing BEGIN/COMMIT makes all concurrency problems vanish**.

| Property | Meaning in the transfer example | Key takeaways |
|---|---|---|
| **Atomicity** | Debiting A, crediting B, and writing log are accepted together or undone together | Must check each step's result and roll back when not met |
| **Consistency** | Data transitions from one valid state to another valid state | DB constraints, application rules, and transaction design share responsibility |
| **Isolation** | Concurrent transactions must not break business assumptions | Depends on isolation level, locks, atomic statements, and how the app reads/writes |
| **Durability** | Committed transactions are persisted per the DBMS's durability guarantees | Depends on logging mechanisms, storage, and specific configuration |

**Atomicity** is the direct reason for grouping operations into a transaction. **Isolation** concerns how different transactions interact; an application can commit successfully yet still introduce business corruption due to **lost update** or **write skew** if proper concurrency control is missing.

**Durability** does not mean "impossible to lose data in any disaster." Protecting against disk failure, operational mistakes, or losing a deployment region still requires backups, recovery procedures, and suitable storage architecture.

## 5. Practical SQL Example: Safe Money Transfer

Assume PostgreSQL already has the following two tables:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_log (
    operation_id VARCHAR(80) PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES accounts(id),
    to_account_id BIGINT NOT NULL REFERENCES accounts(id),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0)
);
~~~

The purpose of **CHECK (balance >= 0)** is so the DB rejects negative balances. **PRIMARY KEY** on **operation_id** prevents duplicate transaction ID writes, forming the basis for handling retried requests. A real system also needs currency modeling, access control, auditing, and appropriate business rules.

### 5.1. Executing the Steps in One Transaction

~~~sql
BEGIN;

-- Debit only if the source account exists and has sufficient balance.
UPDATE accounts
SET balance = balance - 100000
WHERE id = 1 AND balance >= 100000;
-- Application must confirm exactly 1 row was updated.

-- Credit the destination account.
UPDATE accounts
SET balance = balance + 100000
WHERE id = 2;
-- Application must confirm exactly 1 row was updated.

INSERT INTO transfer_log (
    operation_id, from_account_id, to_account_id, amount
) VALUES ('TX-2026-0001', 1, 2, 100000);

-- Run only when ALL checks succeed:
COMMIT;

-- If any check fails, execute ROLLBACK
-- instead of COMMIT.
~~~

In the snippet above, the comments **"must confirm exactly 1 row"** are mandatory checks performed by the application. Running the whole script sequentially without row-count checking logic is **not safe enough for money transfers**. The JDBC section below expresses that logic explicitly.

**Why debit using a conditional UPDATE?** The statement **UPDATE ... WHERE balance >= amount** checks the condition and updates the record within the same DBMS operation. It avoids the common bug of "read balance -> check in Java -> write new balance" under concurrent transactions. Even so, the application still needs to account for concurrent transactions, deadlocks, and other global rules.

### 5.2. Do Not Split One Transaction Across Multiple Connections

If the debit operation uses Connection 1 and the credit operation uses Connection 2, calling **setAutoCommit(false)** on both connections **does not automatically make them one atomic transaction**. Each connection has its own commit/rollback boundary. For operations within the same DB, keep one connection inside one transaction.

Transactions spanning multiple databases or external systems (payment APIs, email, message brokers) require dedicated mechanisms, such as distributed transactions if infrastructure supports them, or **outbox/saga** designs and compensating steps where appropriate.

## 6. Controlling Transactions in Java JDBC

### 6.1. Default Auto-Commit and Disabling It

In JDBC:

~~~java
try (Connection connection = dataSource.getConnection()) {
    boolean originallyAutoCommit = connection.getAutoCommit();
    connection.setAutoCommit(false);
    try {
        // Related SQL statements for the same business operation...
        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    } finally {
        // Only restore configuration when the transaction has safely ended.
        // See complete example below to avoid implicit commits.
    }
}
~~~

When switching **autoCommit** from **false** to **true**, JDBC may **commit an open transaction**. Therefore, if rollback fails and it is unknown whether the transaction has ended, **never blindly call setAutoCommit(true)**. That is why the complete example tracks whether commit/rollback completed successfully.

### 6.2. JDBC Example with Row-Count Checks and Rollback

The snippet below assumes the **accounts** and **transfer_log** tables already exist as in section 5; the application uses a preconfigured **DataSource**. The example targets JDBC 4.x and does not depend on a specific ORM.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(
            long fromId, long toId, BigDecimal amount, String operationId
    ) throws SQLException {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transaction");
        }
        if (operationId == null || operationId.isBlank()) {
            throw new IllegalArgumentException("Missing operationId");
        }

        try (Connection connection = dataSource.getConnection()) {
            // This example explicitly owns a new transaction.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Connection already belongs to another transaction");
            }
            connection.setAutoCommit(false);

            boolean transactionEnded = false;
            try {
                try (PreparedStatement debit = connection.prepareStatement(
                        "UPDATE accounts "
                        + "SET balance = balance - ? "
                        + "WHERE id = ? AND balance >= ?")) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    requireOneRow(debit.executeUpdate(), "Insufficient balance or missing source account");
                }

                try (PreparedStatement credit = connection.prepareStatement(
                        "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    requireOneRow(credit.executeUpdate(), "Missing destination account");
                }

                try (PreparedStatement log = connection.prepareStatement(
                        "INSERT INTO transfer_log "
                        + "(operation_id, from_account_id, to_account_id, amount) "
                        + "VALUES (?, ?, ?, ?)")) {
                    log.setString(1, operationId);
                    log.setLong(2, fromId);
                    log.setLong(3, toId);
                    log.setBigDecimal(4, amount);
                    requireOneRow(log.executeUpdate(), "Failed to write history");
                }

                connection.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                // Avoid enabling auto-commit if rollback failed:
                // enabling auto-commit while a transaction is still open may implicitly commit.
                if (transactionEnded) {
                    connection.setAutoCommit(true);
                }
            }
        }
    }

    private static void requireOneRow(int rows, String message) throws SQLException {
        if (rows != 1) {
            throw new SQLException(message + "; affected rows=" + rows);
        }
    }
}
~~~

**Normal flow:** all three statements affect exactly one row; **commit()** succeeds; auto-commit configuration is restored; try-with-resources closes or returns the connection to the pool.

**Failure flow:** the destination account does not exist or **operation_id** is duplicated, causing an error; the program attempts **rollback()** to undo the debit step already run, preserves the original error, and attaches any rollback error as a **suppressed exception**.

**Limitations of the example:** this code illustrates a self-owned JDBC transaction in a method. If rollback, the connection, or restoring configuration fails, the infrastructure layer needs a policy to evict/validate broken connections before lending them again. If COMMIT hits a network error, the transaction state may be **indeterminate from the client's perspective**; even a subsequent successful rollback does not prove the earlier commit did not take effect. Never automatically retry a transfer with a **new operation_id** without reconciliation.

### 6.3. If Using Spring or JPA

A Spring application commonly declares the transaction boundary on a service:

~~~java
@Service
public class TransferApplicationService {
    private final TransferRepository repository;

    public TransferApplicationService(TransferRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void transfer(TransferRequest request) {
        repository.debit(request);
        repository.credit(request);
        repository.recordTransfer(request);
    }
}
~~~

This is **illustrative code**: **TransferRepository** and **TransferRequest** represent application-defined components. With Spring, the transaction manager coordinates committing when the method completes and rolling back according to error rules and transaction configuration.

Spring's common default is rolling back on **RuntimeException** and **Error**, whereas checked exceptions require extra configuration if rollback is desired, such as **@Transactional(rollbackFor = Exception.class)**. Calling a **@Transactional** method from another method within the same object (self-invocation) can bypass the proxy so the expected transaction is not created. The application layer must verify framework configuration and proxy boundaries in real projects.

**Do not inadvertently mix** framework-managed transactions with manual calls to **setAutoCommit**, **commit**, or **rollback** on a framework-provided connection. Choose a single clear owner for the transaction boundary.

## 7. Errors, Concurrency, and Commit Timing

### 7.1. A Transaction Does Not Automatically Solve Every Race Condition

Suppose two requests both read **balance = 100000**, and each computes and writes a new value like **SET balance = 0**. Without concurrency control, the final value may fail to reflect both operations.

Three approaches are commonly combined depending on the case:

- **Conditional UPDATE and arithmetic on current value**: such as **SET balance = balance - ? WHERE balance >= ?**, letting the DB perform checking and updating atomically.
- **Row locking**: such as **SELECT ... FOR UPDATE** before checking and modifying; note that consistent lock acquisition order across transactions helps reduce deadlocks.
- **Appropriate isolation level**: **READ COMMITTED**, **REPEATABLE READ**, and **SERIALIZABLE** provide different guarantees depending on the DBMS. At levels that can raise serialization errors, the application must know when to retry the **entire transaction**.

The timing of **COMMIT** matters greatly: the longer a transaction stays open, the longer locks are held, increasing contention, timeout risk, and row-version overhead in some DBMSs.

### 7.2. Deadlocks and Retries

Two transactions can lock two accounts in opposite order: transaction A holds account 1 and waits for 2; transaction B holds 2 and waits for 1. The DBMS typically detects the deadlock and aborts one transaction so the other can proceed.

When encountering a deadlock or serialization error confirmed as **retryable**, the business layer can retry the **whole transaction** after rollback, with a bounded attempt count and an appropriate delay. **Do not retry only the credit statement** after the debit part of the previous transaction failed.

To reduce deadlocks in bidirectional transfers, accounts can be locked in **ascending ID order** before updating, though the locking strategy must be designed and tested on the specific DBMS.

### 7.3. Dropping Connection Right at COMMIT

There is a crucial distinction:

- **COMMIT returns success**: the client received commit confirmation from the DBMS.
- **COMMIT returns a connection error or timeout**: the client may not know whether the DBMS already finished committing before the response was lost.

Therefore, **"commit() threw SQLException" does not always mean "the transaction definitely did not commit."** For critical operations, a **unique operation_id** recorded with the transaction is needed to look up/reconcile status and handle retried requests without duplicating effects. If operation_id already exists, you must verify its corresponding business payload; do not assume a duplicate ID always represents identical input data.

## 8. SAVEPOINT: Partial Rollback Within a Transaction

**SAVEPOINT** marks a point inside a transaction. Changes after the savepoint can be discarded while continuing the main transaction:

~~~sql
BEGIN;

UPDATE accounts SET balance = balance + 100 WHERE id = 1;

SAVEPOINT before_optional_note;
INSERT INTO optional_notes (account_id, note) VALUES (1, 'Test note');

ROLLBACK TO SAVEPOINT before_optional_note;
RELEASE SAVEPOINT before_optional_note;

COMMIT;
~~~

The example assumes the **optional_notes** table exists. The **UPDATE** before the savepoint is still committed, while the **INSERT** after the savepoint was undone. In PostgreSQL, **ROLLBACK TO SAVEPOINT** restores state to the marked point without **ending the transaction**; valid statements can continue executing.

JDBC supports savepoints via **Connection.setSavepoint()** and **Connection.rollback(savepoint)** if supported by the driver/DBMS:

~~~java
Savepoint point = connection.setSavepoint("before_optional");
try {
    writeOptionalNote(connection);
} catch (SQLException error) {
    connection.rollback(point);
    // Continue only if skipping this step does not break business invariants.
} finally {
    connection.releaseSavepoint(point);
}
~~~

This is illustrative code, assuming **connection** is in manual transaction mode and **writeOptionalNote** is an application-defined method. **releaseSavepoint** or **rollback(savepoint)** can fail; production code must handle those exceptions and decide to roll back the entire transaction when needed.

**SAVEPOINT is not an independent transaction**: there is no separate commit to make changes after a savepoint durable before the parent transaction commits. Never use a savepoint to "salvage" a business operation if the failing step is actually mandatory.

## 9. Common Implementation Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting to disable auto-commit when multiple statements belong together | Each statement may commit separately; later rollback cannot undo earlier statements | Explicitly open a transaction boundary via JDBC or framework |
| Committing immediately after every UPDATE | Breaks business atomicity | Commit only after all steps and validations |
| Not checking affected row counts | Money may be transferred wrongly when an account is missing or underfunded | Check the result of **executeUpdate()** |
| Swallowing exceptions and still committing | Persists half-finished data | Propagate errors or force rollback when a mandatory step fails |
| Enabling auto-commit in finally regardless of state | Risk of implicitly committing an unfinished transaction | Restore configuration only after the transaction has clearly ended |
| Keeping a transaction open while calling slow network APIs | Holds locks long, increasing contention and timeouts | Keep DB transactions short; use outbox/saga when needed |
| Thinking DB rollback cancels emails or HTTP requests | External systems do not undo automatically | Design idempotency, outbox, or compensation |
| Retrying after a COMMIT error with a new business ID | May execute the same operation twice | Use a stable operation ID, reconcile state before retrying |
| Assuming DDL can always be rolled back | Some DBMSs auto-commit or restrict transactional DDL | Check DBMS docs and design migrations carefully |
| Opening transactions on multiple uncoordinated connections | No shared atomicity | Use the same connection or an appropriate distributed transaction design |

Two additional operational points: **(1)** connection libraries/pools need timeouts, size limits, and policies for handling broken connections; **(2)** logging should include business correlation IDs, while strictly avoiding logging passwords or unnecessary sensitive data. Query, index, and locking optimizations directly affect how long transactions hold resources.

## 10. Self-Check Practice

**Exercise 1 — Auto-commit.** A Java service runs three statements with **autoCommit = true**. The first succeeds, the second fails. The service calls **rollback()** and thinks data returned to its initial state. What is wrong?

> **Hint:** the first statement may already have committed upon completion; rollback only applies to an open transaction and does not undo prior commits.

**Exercise 2 — Updated row count.** In a transfer transaction, the debit statement with **balance >= ?** updates 0 rows; the credit statement updates 1 row. Should it commit?

> **Hint:** no. The business condition "debit and credit exactly once" is not met; the whole transaction must be rolled back.

**Exercise 3 — COMMIT error.** The application sends **COMMIT**, and the connection drops right afterward. When the user resends the request, the service intends to generate a new operation ID. What is the risk?

> **Hint:** the DB may already have committed, so a new ID would create a second operation. Keep the business ID stable and look up/reconcile status before reprocessing.

**Exercise 4 — Savepoint.** A transaction updates primary data, then an optional note fails. When can you roll back to the savepoint and still commit the main part?

> **Hint:** only when the primary data is independently valid and omitting the note is acceptable to the business; if the note is a required part of the invariant, the whole transaction must roll back.

**Exercise 5 — Long transaction.** A method opens a transaction and then calls an HTTP API taking 30 seconds before committing. What issues can arise?

> **Hint:** DB locks and resources are held while waiting on the network; contention, timeouts, and deadlock likelihood increase. Consider shortening the transaction, using an outbox, or cross-system coordination patterns.

## 11. Takeaways and Application

**Starting a transaction** defines the group of statements that must travel together. **COMMIT** confirms changes when all steps and business conditions pass. **ROLLBACK** undoes uncommitted changes upon error or business rejection. **SAVEPOINT** enables partial rollback without creating an independent commit.

In Java applications, place the transaction boundary where it represents a complete business operation, use the **same JDBC Connection** or a properly configured transaction manager, check updated row counts, handle errors explicitly, and manage connections cleanly. Combine transactions with schema constraints, isolation mechanisms, concurrency control, idempotency, and operational monitoring so data stays both **consistent** and **durable**.
