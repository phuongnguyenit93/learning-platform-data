# Starting, Executing, Committing, and Rolling Back a Transaction

In a database management system, a **transaction** is the boundary that groups related operations into a single unit of work. The transaction lifecycle describes what happens from the moment the application begins the unit of work and sends SQL statements until the database **commits** (`COMMIT`) or **rolls back** (`ROLLBACK`) the results.

Understanding the lifecycle helps developers answer very practical questions:

- When is data only changed *within a transaction*, and when are the changes officially confirmed?
- If the second statement fails after the first succeeds, what should be done?
- How does an application error, dropped connection, or deadlock affect an open transaction?
- How do SQL transactions map to `Connection`, JDBC, and Spring's `@Transactional`?
- When the response is lost at commit time, can the application assume the transaction succeeded or failed?

## 1. The Big Picture of the Lifecycle

A typical lifecycle has four phases:

1. **Begin:** establish the transaction boundary and allocate resources for the transaction.
2. **Execute:** run read/write statements, verify conditions, and receive intermediate results.
3. **Commit:** issue `COMMIT` when all required conditions are met.
4. **Abort / Rollback:** issue `ROLLBACK` if an error occurs or the decision is made not to apply the changes.

Phases 3 and 4 are two **mutually exclusive outcomes** of a transaction, not two steps that always run sequentially.

```mermaid
flowchart TD
    A["No open transaction"] --> B["BEGIN or transaction manager starts"]
    B --> C["ACTIVE: execute SQL and check conditions"]
    C --> D{"All conditions met?"}
    D -- "Yes" --> E["COMMIT"]
    D -- "No / error" --> F["ROLLBACK"]
    E --> G["COMMITTED: all results confirmed"]
    F --> H["ROLLED BACK: uncommitted changes discarded"]
    C --> I["SQL error / deadlock / lost connection"]
    I --> J{"Transaction still active and handleable?"}
    J -- "Yes, must abort" --> F
    J -- "No: DB already aborted / connection closed" --> H
```

**Meaning of the outcomes:**

| Outcome | Changes inside the transaction | How the application should interpret it |
|---|---|---|
| `COMMIT` succeeds | Confirmed as a single unit | The business operation completed the DB write step |
| `ROLLBACK` succeeds | Uncommitted changes of the transaction are discarded | Can return an error or fix inputs and retry |
| Transaction aborted by DB due to error | Uncommitted changes do not become confirmed results | Inspect the reason to decide whether to retry |
| Response lost right at `COMMIT` | **Indeterminate from the client's perspective** | Needs reconciliation; do not assume rollback |

The **"outcome unknown"** state is a situation of the *client's observation*; it does not mean the database intentionally committed half a transaction.

## 2. Starting a Transaction: Defining the Boundary

### 2.1. Starting directly in SQL

Common syntax:

```sql
-- PostgreSQL or supporting DBMSs:
BEGIN;
-- or START TRANSACTION;

-- Execute SQL here.

COMMIT;
-- Or ROLLBACK;
```

In PostgreSQL, `BEGIN` marks the explicit start of a transaction. In MySQL/InnoDB, `START TRANSACTION` is the common explicit way to begin one. DBMSs may differ in command names, default isolation levels, how implicit transactions start, and which statements trigger an implicit commit.

In terms of execution, the DBMS does not necessarily acquire all locks or write every transaction structure right when `BEGIN` runs. Some resources are only allocated when an SQL statement needs them.

### 2.2. Autocommit changes how "each SQL statement" behaves

Many SQL tools and JDBC connections operate with **autocommit enabled** by default. In that mode, outside of an explicit transaction, each individual statement is typically processed in its own transaction and committed when the statement completes successfully.

Two-step business example:

```sql
-- With autocommit enabled and no BEGIN:
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
```

If the first statement has already committed and the second fails, calling `ROLLBACK` afterward **cannot undo the previous transaction**. To decide both statements together, they must be placed inside a single transaction boundary:

```sql
BEGIN;

UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;

COMMIT;
```

In practice, the application must also check for sufficient funds and ensure both `UPDATE` statements affect the expected number of rows before committing. A transaction guarantees atomicity for the changes inside it, but does not automatically detect all business errors.

### 2.3. Transactions are tied to a connection and transaction manager

In the standard JDBC model, SQL statements belonging to the same transaction are executed on **the same database connection**. If two independent connections are opened, a transaction on the first connection does not automatically include operations on the second connection.

With Spring, a transaction manager is responsible for managing the boundary and binding the appropriate resource to the execution context. An application method might not send `BEGIN` manually, yet still must ensure data operations participate in the Spring-managed transaction.

## 3. Execution: What Happens While a Transaction Is Open?

After starting, a transaction can:

- read data to inspect the current state;
- write data via `INSERT`, `UPDATE`, `DELETE`;
- update multiple tables;
- check affected row counts, constraints, and business rules;
- wait for locks, encounter conflicts, or be aborted due to a deadlock;
- create a `SAVEPOINT` for the option to roll back to an intermediate point in the transaction.

Write statements may already have been executed by the database at this point, but that **does not mean they are committed**.

### 3.1. "Modified" data and "committed" data are two different concepts

Suppose transaction T1 runs:

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
SELECT balance FROM accounts WHERE id = 1;
-- Within T1 itself, the balance will typically appear reduced by 100.
```

T1 can read back its own changes. However, what transaction T2 can read depends on the **isolation level** and the DBMS concurrency control mechanism, not solely on T1's `UPDATE` statement.

In PostgreSQL with `READ COMMITTED`, T2 does not see T1's uncommitted version; if T2 tries to update the same row, it may have to wait for a lock. Once T1 commits, the changes become visible according to the DBMS visibility rules and the corresponding isolation level.

### 3.2. Business outcomes must be verified during execution

A syntactically successful SQL statement **does not guarantee the intended entity was processed**. For example:

```sql
UPDATE accounts SET balance = balance + 100 WHERE id = 99999;
-- If account 99999 does not exist: 0 rows are updated.
-- This is usually not an SQL error.
```

If the business logic requires an exact target account, an updated row count of 0 is a reason to **abort the transaction**. The condition "no SQL statement threw an error" is too weak a criterion for deciding to commit.

### 3.3. Keeping a transaction open has a cost

Long-running transactions can hold locks for extended periods, slow down other transactions, keep connections occupied longer, and increase pressure on data version management. Therefore, computations, HTTP requests, or waiting for user input that do not need to be inside the transaction should be kept outside the DB write boundary when appropriate.

## 4. End-to-End Example: Transferring Money from A to B

The following example uses **PostgreSQL** and assumes all statements run on the same connection. Monetary amounts are illustrative units only; binary floating-point types should not be used to store money.

### 4.1. Initial data

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    owner_name VARCHAR(100) NOT NULL,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, owner_name, balance)
VALUES (1, 'A', 1000.00),
       (2, 'B', 400.00);
```

The business requirement is to transfer 250 from A to B. The valid result after commit is A = 750 and B = 650.

### 4.2. Begin and execute two operations

```sql
BEGIN;

-- Step 1: Debit A if balance is sufficient.
UPDATE accounts
SET balance = balance - 250.00
WHERE id = 1 AND balance >= 250.00
RETURNING id, balance;
-- Must return exactly one row; otherwise, ROLLBACK.

-- Step 2: Credit B.
UPDATE accounts
SET balance = balance + 250.00
WHERE id = 2
RETURNING id, balance;
-- Must also return exactly one row; otherwise, ROLLBACK.
```

`RETURNING` is PostgreSQL syntax for returning modified rows. In an application, row-count validation must be performed **before** calling commit; the comments above describe decision branches, not control-flow statements that execute automatically in a plain SQL file.

### 4.3. Success branch: COMMIT

When every step and validation check passes:

```sql
COMMIT;

SELECT id, balance
FROM accounts
ORDER BY id;
-- 1 | 750.00
-- 2 | 650.00
```

After `COMMIT` succeeds, the transaction ends. All of its changes are confirmed together. If the application needs to perform another DB write operation, it starts or joins a new transaction according to the connection/framework configuration.

### 4.4. Failure branch: ROLLBACK

Suppose the destination account does not exist. In an independent run starting from the initial data:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 250.00
WHERE id = 1 AND balance >= 250.00;
-- Updates 1 row.

UPDATE accounts
SET balance = balance + 250.00
WHERE id = 999;
-- Updates 0 rows: destination account not found.

ROLLBACK;

SELECT id, balance
FROM accounts
ORDER BY id;
-- 1 | 1000.00
-- 2 | 400.00
```

The statement debiting A executed inside the transaction, but was not committed. `ROLLBACK` discards that change, returning the data to its pre-transaction state (for the changes made by the transaction).

**Flow summary state table:**

| Point in time | Transaction state | A/B data visible from within the transaction |
|---|---|---|
| Before `BEGIN` | Not open | 1000 / 400 |
| After `BEGIN` | Active | 1000 / 400 |
| After updating A | Active, uncommitted | 750 / 400 |
| After valid update to B | Active, uncommitted | 750 / 650 |
| After `COMMIT` | Committed | 750 / 650 confirmed |
| If `ROLLBACK` instead of commit | Rolled back | 1000 / 400 |

The "after update" rows are illustrative snapshots of a successful execution path; they do not describe what every other concurrent transaction can see.

## 5. When Must the DBMS or Application Abort?

There are two main categories of causes.

### 5.1. Business errors detected by the application

Examples: insufficient balance, nonexistent destination account, transfer limit exceeded, or only one of two required records updated. These errors may not raise an SQL error. The application must stop, decide to abort, and invoke `ROLLBACK`.

A dangerous implementation is logging the error and still letting the method return normally. If the transaction manager sees a normal return, it may commit the operations already executed.

### 5.2. Technical errors reported by the DBMS

These may include `CHECK`/`UNIQUE`/`FOREIGN KEY` constraint violations, deadlocks, serialization failures, timeouts, or lost connections.

Do not equate "an SQL statement failed" with "the entire transaction was definitely rolled back" across all DBMSs:

- **PostgreSQL:** after an SQL error in a normal transaction, the transaction typically enters an *aborted* state. Subsequent SQL statements are rejected until `ROLLBACK`, unless the error was handled within an appropriate savepoint scope. Once a transaction is aborted, subsequent steps cannot be used to commit earlier changes.
- **MySQL/InnoDB:** some errors only roll back the failing **statement** while leaving the transaction open; other errors such as deadlock may cause the transaction to be rolled back. The application must inspect the error code and explicitly roll back when the overall business operation fails.
- **Lost connection:** the application may no longer be able to send `ROLLBACK`. The server usually cleans up or recovers uncommitted transactions, but if the response was lost at commit time, the client must reconcile the outcome.

Safe design rule: when a transaction cannot be completed under valid conditions, **never attempt to commit the remaining part**. End the transaction according to the DBMS behavior and consider retrying the entire business operation if appropriate.

## 6. Common States and Their Meanings

The state names below form a **conceptual model for developers**. Not every DBMS exposes these exact internal states or APIs to query them.

| State | Interpretation | Next action |
|---|---|---|
| **Idle / Not started** | No business transaction currently open | Start a transaction when needed |
| **Active** | Executing SQL, holding uncommitted changes | Continue, commit, or roll back |
| **Failed / Rollback-only / Aborted** | Transaction is no longer eligible or allowed to commit | Roll back, or handle via savepoint if the DBMS supports it |
| **Committed** | DBMS confirmed the transaction | Finish; run follow-up steps outside the transaction |
| **Rolled back** | Uncommitted changes have been discarded | Finish; return an error or perform a controlled retry |
| **Outcome unknown to client** | Client lost the response during commit | Query actual state, use idempotency/reconciliation |

Distinguish between **DB state** and **framework state**. For example, Spring can mark a transaction as *rollback-only* when an inner layer encounters an error; at the end of the transaction scope, Spring will roll back instead of committing, even if the outer layer caught the exception.

## 7. SAVEPOINT: Returning to a Marker While the Transaction Remains Open

In addition to rolling back the entire transaction, some DBMSs allow creating a **savepoint** to undo *part* of the operations and continue with the rest.

```sql
BEGIN;

UPDATE accounts SET balance = balance + 100 WHERE id = 1;

SAVEPOINT optional_bonus;
UPDATE accounts SET balance = balance + 20 WHERE id = 2;

-- Realize the bonus for B is invalid:
ROLLBACK TO SAVEPOINT optional_bonus;

-- Still confirm the 100 increase for A:
COMMIT;
```

The final result is A increased by 100, and B unchanged. This illustrates a business flow with an **optional step**. If two steps are strictly required to go together, rolling back to a savepoint and committing the first part will violate business requirements; in that case, a full `ROLLBACK` is required.

Some DBMSs support `RELEASE SAVEPOINT` to remove a marker. Releasing a savepoint **does not commit** the transaction. Framework nested-transaction features also do not necessarily correspond to two independent commits; you must check the specific propagation mode.

## 8. Lifecycle in Plain JDBC

JDBC manages transactions through `java.sql.Connection`. When autocommit is disabled, statements on the same connection can be confirmed with `commit()` or discarded with `rollback()`.

Below is a complete example for the money transfer case using `DataSource`:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferRepository {
    private final DataSource dataSource;

    public TransferRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer details");
        }

        try (Connection con = dataSource.getConnection()) {
            con.setAutoCommit(false); // Start explicit transaction management.
            try {
                int debited = update(
                    con,
                    "UPDATE accounts SET balance = balance - ? " +
                    "WHERE id = ? AND balance >= ?",
                    amount, fromId, amount
                );
                if (debited != 1) {
                    throw new SQLException("Insufficient funds or source account missing");
                }

                int credited = update(
                    con,
                    "UPDATE accounts SET balance = balance + ? WHERE id = ?",
                    amount, toId
                );
                if (credited != 1) {
                    throw new SQLException("Destination account not found");
                }

                con.commit(); // Commit only after all conditions are met.
            } catch (SQLException | RuntimeException ex) {
                try {
                    con.rollback();
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
                throw ex;
            }
        } // Connection is closed/returned to the pool by DataSource.
    }

    private static int update(
            Connection con, String sql, Object... params) throws SQLException {
        try (PreparedStatement ps = con.prepareStatement(sql)) {
            for (int i = 0; i < params.length; i++) {
                ps.setObject(i + 1, params[i]);
            }
            return ps.executeUpdate();
        }
    }
}
```

**Timeline in JDBC:**

1. `getConnection()` obtains a connection from `DataSource`.
2. `setAutoCommit(false)` switches to explicit commit management mode.
3. `executeUpdate()` executes each SQL statement on **the same connection**.
4. Affected row counts determine whether the transaction is valid.
5. On success, call `commit()`; on error, call `rollback()`.
6. `close()` releases the connection (or returns it to the connection pool).

In pooled systems, autocommit and transaction state must be cleaned up when a connection is returned to the pool. The example illustrates the transaction boundary, while actual pool configuration and connection management contracts must ensure the next session does not inherit a dangling transaction. When using Spring transaction management, let the framework handle this part.

## 9. Lifecycle When Using Spring @Transactional

With Spring, developers typically declare transactions at the service layer. The transaction manager controls starting/joining the transaction, committing, and rolling back based on the method's execution outcome.

```java
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final JdbcTemplate jdbc;

    public TransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer details");
        }

        int debited = jdbc.update(
            "UPDATE accounts SET balance = balance - ? " +
            "WHERE id = ? AND balance >= ?",
            amount, fromId, amount
        );
        if (debited != 1) {
            throw new IllegalStateException("Insufficient funds or missing source account");
        }

        int credited = jdbc.update(
            "UPDATE accounts SET balance = balance + ? WHERE id = ?",
            amount, toId
        );
        if (credited != 1) {
            throw new IllegalStateException("Destination account does not exist");
        }
        // Normal completion: the transaction manager will commit.
    }
}
```

In a standard configuration, if the call goes through a Spring proxy and no transaction exists yet, Spring starts a transaction; when the method returns normally, the manager attempts to commit. If an unhandled `RuntimeException` escapes the method, Spring rolls back by default.

Details commonly overlooked:

- **Checked exceptions:** by default, Spring rolls back on `RuntimeException` and `Error`; for checked exceptions, you can specify `@Transactional(rollbackFor = Exception.class)` when appropriate.
- **Swallowed exceptions:** if a method catches an exception after a business error and returns normally, the transaction may commit. You must rethrow the error, request a rollback, or structure error handling properly.
- **Self-invocation:** in default proxy mode, calling `this.transfer(...)` from another method in the same object usually does not trigger the transaction proxy.
- **Joining an outer transaction:** with the default `REQUIRED` propagation, if a transaction already exists, the method may **join the current transaction**. When the inner method returns, the overall transaction has not necessarily committed yet; the outer transaction decides at the end.
- **Rollback-only:** an inner layer can mark the shared transaction as rollback-only. When the outer layer attempts to commit, Spring may throw `UnexpectedRollbackException` rather than silently pretending it succeeded.
- **Different data sources:** `@Transactional` does not automatically include HTTP calls, message brokers, or multiple independent databases in a single atomic commit.

Thus, the moment a **Java method returns** and the moment the **transaction actually commits** sometimes differ, especially with nested calls.

## 10. Lifecycle with Multiple Concurrent Transactions

In a concurrent environment, one transaction being in the execution phase affects what other transactions can access.

Example with two sessions:

| Time | Transaction T1 | Transaction T2 |
|---|---|---|
| t1 | `BEGIN` | `BEGIN` |
| t2 | `UPDATE accounts ... WHERE id = 1` | Not yet updated |
| t3 | Uncommitted, may hold row lock | Wants to `UPDATE` the same row; may have to wait |
| t4 | `COMMIT` or `ROLLBACK` | Proceeds according to outcome and DBMS rules |
| t5 | Finished | Processes/checks and decides to commit or roll back |

Isolation levels such as `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` govern which data is visible and how conflicts behave. DBMSs implement these using locks, MVCC, or a combination of both. A transaction lifecycle always ends with commit or rollback, but the **execution schedule across multiple transactions** is not necessarily serial.

### Deadlocks and retries

If T1 locks account A and waits for B, while T2 has locked B and waits for A, a deadlock can occur. The DBMS has a mechanism to pick one transaction as a *victim* to abort or fail with an error. When retrying, the application usually must **re-run the entire transaction from the beginning**, not just the SQL statement that failed.

To reduce deadlocks in multi-record operations, you can enforce a consistent access/locking order, such as always operating in ascending ID order. This reduces one class of conflicts but does not eliminate all sources of deadlock.

## 11. Successful COMMIT, Failed COMMIT, and Unknown Outcomes

### 11.1. Commit is more than "sending a command"

A `COMMIT` call may involve final validation checks, writing recovery log records, coordinating with the storage engine, and releasing transaction resources. Exact mechanics vary by DBMS and configured durability level.

If the database returns **commit succeeded**, the application has grounds to treat the transaction as confirmed. The **Durability** property further requires that committed results survive crashes under the system's guaranteed operating conditions.

### 11.2. Commit can fail

For example, deferred constraint checks evaluated at commit time or conflicts under `SERIALIZABLE` can cause the DBMS to reject the commit. After an error, follow the state reported by the DBMS and driver/framework rules; you often need to retry the entire business operation if the error is transient/recoverable.

### 11.3. Losing the response at commit time

Consider this sequence:

1. Client sends `COMMIT`.
2. DBMS processes it and may have already confirmed the transaction.
3. Network connection drops before the client receives the response.

The client only knows **it did not receive a result**, and cannot assume by default that the transaction rolled back. Blindly resending the same transfer transaction risks transferring the money twice.

A common solution is to assign a **unique business request ID** and store it in the same transaction as the primary changes, then check that ID to see whether the request has already been processed. Combining a `UNIQUE` constraint with an idempotent design prevents duplicate writes on retry. Distinguish between "an allowed retry" and "a retry creating a new business action".

## 12. Boundaries That Do Not Belong to the Same Transaction

### 12.1. DDL and implicit commits

Not all SQL commands can be rolled back in the same way. For instance, many DDL operations in MySQL trigger an implicit commit, even inside an active transaction. PostgreSQL allows many types of DDL inside a transaction, with some exceptions. Before designing a migration/DDL workflow, check the exact DBMS and specific statements used.

### 12.2. A DB transaction does not automatically control email or REST APIs

Example of a flawed expectation:

```text
BEGIN DB transaction
  UPDATE orders SET status = 'PAID' WHERE id = 123
  Call payment API or send email
ROLLBACK DB transaction
```

Rolling back the DB cannot recall an email already sent or a payment request already accepted by another system. In multi-system workflows, you can use the **transactional outbox**, **idempotency**, or **sagas with compensating actions**. Those mechanisms have their own boundaries and guarantees—they are not a single SQL transaction spanning every service.

### 12.3. Asynchronous calls and other threads

A transaction is typically bound to a connection or framework-managed context. Work running on another thread, an async task, or a new connection does not implicitly participate in the same transaction. Confirming future tasks requires explicit design around boundaries and consistency.

## 13. Common Mistakes That Skew the Transaction Lifecycle

| Mistake | Common consequence | How to handle it |
|---|---|---|
| Forgetting to disable autocommit when multiple SQL statements must be one unit | Each statement may commit separately | Use an explicit transaction or transaction manager |
| Checking only for no SQL error while ignoring "0 rows affected" | Commits incomplete results missing a required operation | Check the result of every required step |
| Catching an exception and returning normally | Framework may commit partial changes | Propagate the error properly or mark rollback-only as required |
| Calling `@Transactional` via `this.method()` (self-invocation) | Annotation may not be applied | Route calls through a proxy or use appropriate transaction management |
| Keeping a transaction open while calling a slow API | Locks/connections held too long, increasing contention | Shrink the DB-operation scope inside the transaction |
| Retrying after losing a commit response without reconciliation | May execute the business action twice | Unique request ID, status lookup, idempotency |
| Assuming `ROLLBACK TO SAVEPOINT` undid all changes | Changes before the savepoint can still commit | Use a full rollback when business rules require it |
| Assuming an annotation makes a transaction span multiple systems | External side effects cannot be rolled back | Design outbox, coordination, or compensation flows |

## 14. Timeline Analysis Exercises

### Scenario A: Error between two write statements

Account A = 500, B = 200. The application starts a transaction, debits 80 from A successfully; when crediting B, the destination account condition fails.

**Question:** Which branch should the lifecycle end on?

**Explanation:** The application must recognize that updating B failed from a business perspective, issue `ROLLBACK`, and report failure. A returns to 500. If it still committed, the DB would confirm the executed operations even though a required business step was missing.

### Scenario B: Spring inner method returns normally

Method `outer()` with `@Transactional` calls `inner()`, which is also annotated with `@Transactional` using the default `REQUIRED` propagation, through the proper proxy. `inner()` finishes and returns, but `outer()` later throws an unchecked exception.

**Question:** Is the data written by `inner()` guaranteed to be committed when `inner()` returns?

**Explanation:** No. Under `REQUIRED`, `inner()` can join `outer()`'s transaction. When `outer()` triggers a rollback, the shared changes are also discarded. The actual transaction boundary is managed by the outer transaction.

### Scenario C: Connection lost after sending COMMIT

A client sends a money transfer transaction with request ID `TX-1001` and loses network connectivity right after the commit command.

**Question:** Should it immediately send an identical transaction with a new ID?

**Explanation:** No. The client does not know the commit outcome. It must reconcile using request ID `TX-1001` or use an idempotent retry flow so it does not create a second transfer.

### Scenario D: Rollback to savepoint

A transaction writes change A, creates a savepoint, writes change B, rolls back to the savepoint, and then commits.

**Question:** Which changes are confirmed?

**Explanation:** Change A before the savepoint can still be committed; change B after the savepoint is discarded. If A and B must succeed together, the entire transaction must be rolled back.

## 15. Principles for Real-World Design

When building a feature that requires transactions, define upfront:

1. **Starting point:** which component creates the transaction, which connection/transaction manager does it use, and is it joining an outer transaction?
2. **Required set of operations:** which records must change together, which business rules must be checked, and what are the expected row counts?
3. **Commit point:** confirm only when all required operations and conditions are valid.
4. **Rollback point:** which errors must abort, which can be handled within a savepoint, and what transaction states does the DBMS enter after an error?
5. **After completion:** release resources, handle retries/deadlocks, and handle indeterminate commit outcomes.
6. **Boundaries outside the DB:** do APIs, messages, or other systems need an outbox/idempotency or compensating workflow?

The transaction lifecycle is **one consistent decision from start to finish**: all related changes execute within a shared boundary; when all conditions are met, they are confirmed with `COMMIT`; when they are not, they are discarded with `ROLLBACK`. Understanding these phases is the foundation for properly handling errors, concurrency, and recovery in database-backed applications.
