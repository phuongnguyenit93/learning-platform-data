# Auto-Commit Mode and Explicit Transactions

An application that stores persistent data must do more than execute individual SQL statements. It must also ensure that **multiple related changes succeed together or are discarded together**, especially when facing connection errors, constraint violations, or two concurrent requests. The difference between **auto-commit** and **explicit transactions** determines the boundary that the database management system treats as one unit of work.

This lesson belongs to the **Transactions** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module's goal is understanding persistence fundamentals for Java applications: data modeling, schemas, queries, indexes, transactions, isolation, and concurrency; and from there structuring data access boundaries, error handling, security, and performance optimization. Examples in this lesson focus on **JDBC, SQL, and Spring**, using PostgreSQL to illustrate DBMS behavior; details of DDL, errors, and connection modes may differ in other database systems.

## 1. Learning Objectives

After this lesson, learners can:

- Explain how an SQL statement is confirmed when **auto-commit** is enabled, and why multiple consecutive statements do not automatically form a single transaction.
- Identify **BEGIN / COMMIT / ROLLBACK** boundaries for a multi-step business operation.
- Use **Connection.setAutoCommit(false)**, **commit()**, and **rollback()** in JDBC; manage errors and connection lifecycles properly.
- Understand the role of **@Transactional** in Spring and its limitations with proxies, execution threads, or connections outside the transaction.
- Distinguish what **atomicity** guarantees from what additionally requires **isolation**, data constraints, locking, retry handling, and integration design.

## 2. What Is a Transaction and What Does COMMIT Mean?

A **transaction** is a set of database operations managed as a single unit. Four ACID properties are commonly used to describe transaction requirements:

| Property | Meaning in the application |
| --- | --- |
| **Atomicity** | Changes in a transaction are confirmed together or discarded together |
| **Consistency** | A valid transaction, combined with constraints and business rules, moves data between valid states |
| **Isolation** | Governs the extent to which running transactions observe and affect one another |
| **Durability** | When the DBMS confirms a successful commit, changes are durable according to the system's guarantees and configuration |

**COMMIT** instructs the DBMS to confirm the current transaction; **ROLLBACK** instructs it to discard uncommitted changes of the current transaction. ROLLBACK is not an "undo everything" button: it cannot retract an email already sent, an API call outside the DBMS, or changes committed in a prior transaction.

Transaction status is also not identical to network connection status: when a connection drops at the exact moment **COMMIT** is sent, the client may **not know** whether the server has committed or not. Handling uncertain outcomes requires request identifiers, status verification, and idempotent design.

## 3. Auto-Commit: Each Statement Is a Transaction Boundary

When **auto-commit is enabled**, every SQL statement that runs successfully is automatically committed upon statement completion rather than waiting for the application to call **commit()**. In JDBC, a new connection typically starts with **auto-commit = true** per the JDBC contract, though application code should know the actual state of connections provided by a DataSource or transaction manager.

Example of a flow using two independent statements:

~~~sql
UPDATE accounts
SET balance = balance - 100.00
WHERE id = 101;

UPDATE accounts
SET balance = balance + 100.00
WHERE id = 202;
~~~

If the client executes the two statements sequentially under auto-commit, the progression can be:

~~~text
UPDATE account 101  --> succeeds --> COMMIT #1
UPDATE account 202  --> fails    --> ROLLBACK #2
                                |
                  Money deducted but not credited
~~~

A single statement is still processed atomically within its own transaction scope; the problem here is that **the two statements do not share the same atomicity boundary**.

### When Is Auto-Commit Appropriate?

Auto-commit can suffice for an independent operation such as updating a single standalone record, or one DML statement that already expresses the full business rule, for example:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity >= 1;
~~~

The application must check the updated row count: **1** means the operation applied to one row; **0** means no qualifying row was found (or the product does not exist). The condition **quantity >= 1** is evaluated inside the UPDATE itself, avoiding checking quantity first and updating later without concurrency control.

However, if the operation must also record stock-out history, create an order, and update status, auto-committing each statement can leave the system stopped halfway. In that case, the related operations must be wrapped in a single transaction.

### Important Note About SELECT

With JDBC auto-commit, when a "statement completes" can relate to **exhausting or closing the ResultSet** and other results of the statement; one should not assume all SELECT resources have finished immediately when executeQuery() returns. With cursors or streaming results, resource lifetimes can extend further. Always close **ResultSet, Statement, and Connection** properly, especially when using a connection pool.

## 4. Explicit Transactions: The Application Chooses the Boundary

When a business operation consists of multiple statements that must succeed together, define the transaction at the level of **one confirmable business unit**. For example, an internal money transfer flow:

1. Debit the source account if the balance is sufficient.
2. Credit the destination account.
3. Write a transfer record for reconciliation.
4. **COMMIT** only after all steps are valid; if any step fails, **ROLLBACK** everything.

SQL example illustrating how to declare a transaction in PostgreSQL:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100.00
WHERE id = 101 AND balance >= 100.00;

-- Application must confirm exactly one row was updated.
UPDATE accounts
SET balance = balance + 100.00
WHERE id = 202;

-- Application must confirm exactly one row was updated.
INSERT INTO transfers (request_id, from_account_id, to_account_id, amount)
VALUES ('9d32a7ab-3894-428c-93df-d4ee5b753821', 101, 202, 100.00);

COMMIT;
~~~

The snippet above illustrates the **boundary**, not a script with full check branches: if the debit or credit UPDATE affects **0 rows**, the application must call **ROLLBACK** instead of proceeding to COMMIT. The database should have **PRIMARY KEY / FOREIGN KEY / UNIQUE** constraints, along with **CHECK (balance >= 0)** or suitable rules. Having a unique constraint on **transfers.request_id** also gives the system an anchor to detect duplicate requests; full idempotency handling is covered later.

Visualizing the progression:

~~~text
BEGIN
  |
  +-- UPDATE source account ------+
  |                               |
  +-- UPDATE destination account -+-- if all three succeed --> COMMIT
  |                               |
  +-- INSERT transfer ------------+
  |
  +-- any error / failed check --> ROLLBACK
~~~

In PostgreSQL, **BEGIN** and **START TRANSACTION** start an SQL transaction. In JDBC, applications usually use the **Connection** API to enable manual mode instead of sending a separate BEGIN statement; choose one consistent coordination mechanism to avoid boundary confusion.

## 5. Auto-Commit in JDBC: Which Call Changes What?

| JDBC Call | Meaning |
| --- | --- |
| **connection.getAutoCommit()** | Read current auto-commit mode |
| **connection.setAutoCommit(false)** | Switch to manual transaction management; subsequent statements belong to the transaction until commit/rollback |
| **connection.commit()** | Confirm the current transaction while under manual management |
| **connection.rollback()** | Discard uncommitted changes of the current transaction |
| **connection.setSavepoint()** | Set a marker for partial rollback within an open transaction (if supported by driver/DBMS) |
| **connection.rollback(savepoint)** | Return to the savepoint marker without discarding the entire transaction |
| **connection.setAutoCommit(true)** | Re-enable auto-commit; per JDBC, if changed while a transaction is active, the current transaction is committed |

**Warning about setAutoCommit(true):** Never use this call as a substitute for **rollback()** after an error. Switching from false to true while a transaction is still open can **commit partial data**. You must explicitly end the transaction before changing mode.

JDBC defines that a new transaction starts when executing the next SQL statement after commit/rollback in manual mode; there is no **beginTransaction()** call on a JDBC **Connection**. Depending on the DBMS, **DDL** (CREATE, ALTER, DROP) may allow rollback or trigger an implicit commit: PostgreSQL supports transactional DDL for many commands, whereas several other DBMSs auto-commit many DDL operations. Never assume DDL portability without checking the documentation for the system in use.

## 6. Java Example: Transferring Money over One Connection

Assume the **accounts** table has a unique **id** and **balance NUMERIC**, and source/destination accounts have already been authorized. The following JDBC example keeps both UPDATEs on **the same connection, in the same transaction**. It also checks affected row counts, handles errors, and prevents the application from silently committing half an operation.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId == toId) {
            throw new IllegalArgumentException("Both accounts must be different");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                String debitSql = """
                    UPDATE accounts
                    SET balance = balance - ?
                    WHERE id = ? AND balance >= ?
                    """;
                try (PreparedStatement debit =
                             connection.prepareStatement(debitSql)) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Source account does not exist or has insufficient balance");
                    }
                }

                String creditSql = """
                    UPDATE accounts
                    SET balance = balance + ?
                    WHERE id = ?
                    """;
                try (PreparedStatement credit =
                             connection.prepareStatement(creditSql)) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Destination account does not exist");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

**Explanation of key decisions:**

1. **DataSource** supplies one connection for the whole operation. If each repository method opens a new connection, the two UPDATE statements will not automatically share the same transaction.
2. **setAutoCommit(false)** switches the connection to manual coordination mode. Do not call **commit()** before both statements have succeeded.
3. The source UPDATE includes **balance >= amount**. This is a conditional update that works alongside database row locks; do not replace it with **SELECT balance** followed by UPDATE without assessing contention risks.
4. **executeUpdate() != 1** is treated as a business error; it must also lead to rollback even though the SQL did not throw an SQLException.
5. The **catch** branch attempts rollback for both SQL errors and business errors. If rollback also fails, the rollback exception is attached so the original cause is not masked.
6. **try-with-resources** closes statements and the connection. In a connection-pooled environment, **close()** typically returns the logical connection to the pool; the pool/transaction manager must handle resetting state and discarding broken connections.

The example intentionally focuses on the transaction of **two UPDATEs**. A real transfer system needs history logging, duplicate prevention, user/tenant access checks, rounding/currency policies, account status checks, audit logs, and other constraints. Do not treat a technical atomicity example as a complete financial business design.

### Why Doesn't the Example Re-Enable Auto-Commit Itself?

The connection in the example is **owned solely for one invocation** and closed immediately after the transaction ends. A system using a pool must verify that the pool restores connection properties upon return; otherwise, a reset and error-handling strategy matching the pool in use is needed. Do not blindly call **setAutoCommit(true)** in **finally** when **rollback has failed**: that call can lead to an unintended commit on an active connection. For connections owned by a framework or another component, let the owner coordinate state; do not mutate the mode yourself.

## 7. Comparing Three Ways to Execute the Same Operation

| Implementation Approach | Transaction Boundary | If the Second Step Fails |
| --- | --- | --- |
| Two SQL statements with **auto-commit = true** | Each statement auto-commits | First statement may already be permanently saved |
| JDBC **setAutoCommit(false)**, controlled commit/rollback | Statements on the **same Connection** | Application can roll back both |
| Spring **@Transactional** with properly configured transaction manager | Method scope coordinated by proxy over participating transactional resources | Manager rolls back per framework rollback rules |

A transaction does not automatically extend across all types of resources just because multiple methods are called in the same Java thread. A transaction requires a coordinator, and every SQL statement must use the right connection or transaction context. If a service calls two independent datastores, or both writes to a DB and sends a message, that is a multi-resource coordination problem; a local transaction guarantees atomicity only within the resource it manages.

## 8. Using @Transactional in Spring

In a Spring application using Spring JDBC/JPA, the transaction manager can handle acquiring a connection, starting a transaction, committing, and rolling back. Example of a service class with two repository operations sharing a transaction:

~~~java
import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final AccountDao accountDao;

    public TransferService(AccountDao accountDao) {
        this.accountDao = accountDao;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid request");
        }
        int debited = accountDao.debitIfEnough(fromId, amount);
        if (debited != 1) {
            throw new IllegalStateException("Insufficient funds");
        }
        int credited = accountDao.credit(toId, amount);
        if (credited != 1) {
            throw new IllegalStateException("Destination account not found");
        }
    }
}
~~~

The code assumes **AccountDao** uses a technology coordinated by the transaction manager, such as **JdbcTemplate** with an appropriate **DataSourceTransactionManager**, or a JPA repository with **JpaTransactionManager**. Both **debitIfEnough** and **credit** must actually execute SQL on resources participating in the transaction. Placing the annotation will not automatically fix a DAO that opens arbitrary connections via **DriverManager**.

Rules to understand:

- Under Spring's common default configuration, **@Transactional** uses propagation **REQUIRED**: join an existing transaction or open a new one if none exists.
- By default, Spring rolls back on **RuntimeException** and **Error**; ordinary checked exceptions do not necessarily trigger rollback unless configured, such as **@Transactional(rollbackFor = Exception.class)**. The default policy can be customized at the application level.
- With the common **proxy** model, calls must go through the Spring proxy. One method in the same bean calling another **@Transactional** method directly via **this.method()** typically does not trigger the interceptor for that internal call.
- Do not **swallow an exception** and return a success result if rollback is needed. If converting an exception into a business result, decide explicitly whether to mark the transaction rollback-only.
- Transactions are typically bound to an **execution context** managed by the transaction manager. Manually spawning threads, using async execution, or switching into reactive streams does not automatically carry over thread-bound local transactions of a synchronous transaction manager.
- **@Transactional(readOnly = true)** is primarily an optimization hint and may influence behavior depending on the technology; it is not an authorization mechanism or a promise that every write statement will be blocked.

### JPA: Flush Differs from Commit

With JPA/Hibernate, **flush** synchronizes tracked changes to the DB within the transaction, yet does not mean **commit**. Even after a successful flush, rolling back the transaction can still discard uncommitted changes. When debugging, distinguish SQL statements sent to the DB, committed transactions, and object state in the persistence context.

### Avoid Two Transaction Managers Claiming Responsibility for One Operation

If using Spring **@Transactional**, do not let a DAO inside manually call **setAutoCommit(false)** or **commit()** on a separate connection. Use data access tools that participate in the active transaction manager, and verify configuration when multiple DataSources or transaction managers exist.

## 9. When Is Rollback Possible and Not Possible?

| Scenario | Expected Outcome |
| --- | --- |
| One UPDATE in a transaction fails; app calls rollback | **Uncommitted** changes of that transaction are discarded |
| Two UPDATEs run with auto-commit; second statement fails | First statement may already be committed; rolling back the second does not reverse the first |
| Transaction already committed; later client asks to roll back | Cannot use the old transaction's rollback to undo committed data |
| Transaction writes to DB and sends an external email | DB rollback does not retract the email |
| SQL succeeds; network drops while client awaits commit result | Commit status may be unknown to the client; must not assume rollback occurred |
| Transaction rolls back after using a sequence/identity | Many number generators do not roll back allocated numbers; ID gaps may appear |

In PostgreSQL, many SQL errors put the open transaction into an aborted state; subsequent normal statements will keep failing until **ROLLBACK**, or handling via **ROLLBACK TO SAVEPOINT** if a savepoint was properly created. Do not attempt to continue executing the rest of the business logic on a failed transaction.

## 10. Savepoint: Partial Rollback, Not a Replacement for the Overall Boundary

Inside a large transaction, you may need to attempt an optional step and undo only that step if it fails:

~~~sql
BEGIN;
UPDATE orders SET status = 'PROCESSING' WHERE id = 9001;
SAVEPOINT before_optional_note;
INSERT INTO order_notes(order_id, note) VALUES (9001, 'Extra note');

-- If the optional operation fails and semantics permit skipping:
ROLLBACK TO SAVEPOINT before_optional_note;

-- Changes before the savepoint still belong to the open transaction.
COMMIT;
~~~

In a real scenario, only call **ROLLBACK TO SAVEPOINT** when the optional branch fails; if it succeeds, you can **RELEASE SAVEPOINT** or continue the transaction. The syntax above illustrates partial rollback, not an SQL script run sequentially intending to keep the note record. An error in a mandatory step still requires rolling back **everything**. Savepoints also do not solve concurrency or undo side effects outside the DB.

JDBC provides corresponding APIs:

~~~java
import java.sql.Savepoint;

// Inside a Connection managing transactions manually:
Savepoint beforeOptionalWork = connection.setSavepoint("before_optional_work");
try {
    // Execute optional SQL group.
    performOptionalWork(connection);
    connection.releaseSavepoint(beforeOptionalWork);
} catch (java.sql.SQLException optionalFailure) {
    connection.rollback(beforeOptionalWork);
    // Ignore error only if business rules allow and connection remains usable.
}
~~~

This sketch assumes the **performOptionalWork** method is provided by the application; do not use it as a standalone Java program. Savepoint support and error handling depend on the driver/DBMS.

## 11. Transactions Do Not Automatically Solve Every Concurrency Problem

Even when multiple statements share one transaction, two concurrent transactions can still contend for resources, deadlock, or produce unexpected results if the business flow uses a **read-then-write** style without proper safeguards.

Example of a concurrency-broken flow:

~~~text
T1 reads stock = 1            T2 reads stock = 1
T1 sees item in stock         T2 sees item in stock
T1 creates order              T2 creates order
T1 reduces stock              T2 reduces stock
~~~

Under some isolation levels and SQL styles, both flows can make decisions based on stale information. To protect inventory, use a **conditional UPDATE** with row-count verification, data constraints, **SELECT ... FOR UPDATE**, optimistic locking via a version field, or higher isolation, depending on the business case.

### Isolation Level and Transaction Boundary Are Two Different Choices

An explicit transaction determines **what commits/rolls back together**. An isolation level (such as READ COMMITTED, REPEATABLE READ, SERIALIZABLE) determines **what concurrent transactions can see and how conflicts are handled**. Calling setAutoCommit(false) does not automatically raise a transaction to SERIALIZABLE or prevent all race conditions.

For example, SERIALIZABLE in PostgreSQL can detect a conflict and require one side to **retry the entire transaction**; correct results depend on the application catching the error and retrying properly. Do not retry only the final SQL statement after a serialization failure.

### Deadlocks and Lock Hold Duration

Two transactions updating rows in different orders can create a deadlock:

~~~text
T1 locks A, waits for B
T2 locks B, waits for A
--> DB detects deadlock, aborts one transaction
~~~

Try to update resources in a consistent order, keep transactions short, and maintain a retry policy for recoverable errors. In PostgreSQL, SQLSTATE error codes **40P01** typically indicate deadlock and **40001** indicate serialization failure. Retry only when the business operation is idempotent or has proper deduplication; backoff and attempt limits are essential to avoid amplifying pressure.

## 12. Long Transactions, Connection Pools, and Connection Errors

A transaction holds a connection and may hold locks or snapshots until it finishes. Opening a transaction and then calling a slow API, waiting for user input, or performing long CPU work puts the application at risk of:

- Holding locks too long, forcing other transactions to wait, increasing deadlock risk.
- Keeping a connection out of the pool, starving new requests of connections.
- Extending snapshot/MVCC lifetime, affecting old-data cleanup depending on the DBMS.
- Creating ambiguous outcomes when timeouts or network drops occur.

Therefore, gather necessary data and validate conditions first, then open **the shortest transaction that remains business-correct**. Configure proper timeouts for connections, statements, and transactions, and use metrics to monitor long-running transactions.

### Do Not Return a Connection to the Pool with an Unresolved Transaction

A connection reused across requests over time is a shared resource; auto-commit state, isolation, schema, or session-level changes can cause hard-to-reproduce bugs if not reset cleanly. Let the **pool and transaction manager** handle setting up and restoring state; in manual JDBC, always explicitly commit or roll back before closing. If **rollback()** also fails, treat the connection as having an untrusted state, log the error, and rely on the pool to discard/validate the connection rather than continuing business work on it.

### Connection Drop at Commit Time

Suppose **COMMIT** was sent but the connection drops before receiving the reply:

~~~text
Application       Network            Database
   |---- COMMIT -------------------->|
   |       (connection drops)        | may have committed
   X<--------- unknown outcome ------|
~~~

Never treat every error during commit as a guaranteed rollback and unconditionally re-execute a payment or transfer. Attach a unique **request_id** to the operation, add a **UNIQUE constraint**, persist the business transaction status, reconcile after errors, and design idempotent retries. On a duplicate request, the application can return the stored result instead of executing the effect again.

## 13. DB Transactions Do Not Encompass External Systems

A common situation:

~~~text
BEGIN
  UPDATE orders SET status = 'PAID'
  Call notification API  ---> notification already sent
  INSERT audit_log       ---> error
ROLLBACK
~~~

The DB can roll back the order, yet the notification already sent cannot be recalled by rollback. Similarly, an ordinary DB transaction does not automatically make a message broker or external payment system part of the same atomicity unit.

When coordinating DB writes and event publishing, a common option is the **transactional outbox**: write the business change and an event record in the **same DB transaction**, commit, and then have another process read the outbox to send the message. Because delivery can repeat, consumers must process idempotently; the outbox resolves consistency between data and events to send, though it does not guarantee exactly-once delivery across all systems.

~~~text
DB Transaction:
  UPDATE orders
  INSERT outbox_event
  COMMIT
       |
       v
Worker reads outbox --> sends message --> consumer deduplicates
~~~

For workflows coordinating multiple independent systems, there are also patterns like saga/compensation. These patterns carry guarantees and trade-offs different from a single-DB ACID transaction; disabling auto-commit alone cannot replace them.

## 14. Process for Choosing Transaction Mode in the Persistence Layer

Before implementing a Java business operation, answer in order:

1. **How many changes must be confirmed together?** If a single SQL statement expresses the entire operation, auto-commit may suffice. If multiple SQL statements depend on each other, define a transaction boundary.
2. **Who owns the transaction boundary?** Plain JDBC typically uses a service/unit-of-work class coordinating one Connection; in Spring, prefer the transaction manager and **@Transactional** in the right place.
3. **Which business errors must trigger rollback?** Include 0-row updates, constraint violations, missing permissions, missing data, and SQL errors. Do not consider only JDBC-thrown exceptions.
4. **Which concurrency guarantees are needed?** Select isolation level, locking, or atomic UPDATE statements based on the specific risk. Enforce constraints in the DB whenever feasible.
5. **Are there external side effects outside the DB?** Separate event publishing or network calls from the local transaction boundary using appropriate architecture.
6. **What happens if the commit outcome is unknown?** Have a request ID, unique constraint, status lookup, and bounded retry.
7. **How long does the transaction stay open?** Minimize non-DB work inside the transaction; watch lock waits, pool pressure, timeouts, and deadlock errors.

## 15. Common Mistakes and Fixes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Leaving auto-commit enabled for multiple UPDATEs that belong together | An earlier successful statement may already commit before a later one fails | Create one transaction for the entire business unit |
| Catching exceptions and returning success | Transaction manager may commit half-finished data | Propagate errors or explicitly mark rollback-only where appropriate |
| Each DAO opens a new connection in manual JDBC transactions | Each connection has its own transaction state | Pass the same connection or let the framework coordinate |
| Calling **setAutoCommit(true)** in finally after a rollback failure | Risk of implicitly committing unhandled changes | End the transaction safely; use pool/manager properly |
| Confusing **flush** with commit | May think data is durable while still inside the transaction | Distinguish sending SQL, flush, and commit |
| Relying on @Transactional for internal method calls | Self-invocation via `this` can bypass the proxy | Put the boundary on a service called through proxy or use another suitable transaction mechanism |
| Holding a transaction while calling external APIs or waiting for user input | Extends lock duration, wastes connections, increases timeouts | Move non-DB work outside the transaction when business guarantees allow |
| Blindly retrying after a commit error | May repeat an already-succeeded operation | Idempotency key, status reconciliation, retry only when safe |
| Assuming a transaction alone eliminates race conditions | Default isolation does not necessarily block business anomalies | Constraints, atomic UPDATE, locking, or appropriate isolation |

## 16. Self-Check

**Question 1.** Under JDBC auto-commit = true, an application runs two statements: creating **orders** then creating **order_items**. If the second statement violates a foreign key and fails, is the orders record automatically canceled?

**Hint:** No. Once the first statement finishes and commits, rolling back the second statement does not affect the committed transaction. Both statements should be in the same transaction if the business requires creating them together.

**Question 2.** In manual JDBC, after **setAutoCommit(false)**, one UPDATE succeeds and one UPDATE fails. Is calling **setAutoCommit(true)** a safe way to "return to default"?

**Hint:** No. Switching modes while a transaction is active can commit pending changes. You must handle the error and roll back first; if rollback fails, do not keep using the connection as if it were clean.

**Question 3.** A Spring service class has **@Transactional** on method A; method B in the same bean calls **this.A()**. Under the default Spring proxy model, is the annotation guaranteed to run?

**Hint:** No. Internal calls do not pass through the bean's proxy; design the transaction entry point to go through the proxy or use another suitable transaction mechanism.

**Question 4.** A system writes to the DB successfully, then drops the connection while waiting for the **COMMIT** response. Should it resend the transfer request immediately?

**Hint:** Do not assume the transaction failed. Determine the status via a unique request ID or reconciliation system and ensure re-execution does not create a duplicate effect.

**Question 5.** Why can two UPDATE statements inside the same transaction still cause a deadlock?

**Hint:** Atomicity does not eliminate lock contention. If two transactions hold locks in reverse order, the DB may abort one side to break the deadlock; the application needs consistent access ordering and suitable retries.

## 17. Key Takeaways

**Auto-commit** sets the boundary per **single statement**; **explicit transactions** set the boundary per **business operation requiring atomicity**. In Java, keep related SQL statements on the right connection/transaction context, commit only when all steps are valid, and roll back on failure. Then separately evaluate isolation levels, concurrency conditions, connection pool usage, and indeterminate commit outcomes. That is the foundation for building a persistence layer that is both data-accurate and resilient to real-world failures.
