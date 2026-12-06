# Reading Uncommitted Data (Dirty Read)

In the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, we examine a bug that occurs when multiple transactions access a database concurrently: **reading uncommitted data**, or *dirty read*. This is one of the fundamental phenomena to recognize before choosing an isolation level for the persistence layer of a Java application.

An application can have well-designed schemas, queries, and indexes and still make wrong decisions if it reads data from another transaction before that transaction finishes. Understanding dirty reads helps us define transaction boundaries, select appropriate isolation levels, handle connection errors, and verify the correctness of concurrent operations.

## 1. What Is a Dirty Read?

**A dirty read occurs when transaction B reads a value written by transaction A while A has not yet committed.** This value has not become A's accepted result; A may continue modifying it or roll back, leaving B having read a state that was never officially saved.

For a dirty read to occur, three factors are usually present:

1. **A has modified data** but remains in an uncommitted state.
2. **B is a different transaction** and is permitted to see that uncommitted change under the DBMS's isolation mechanism.
3. **B executes a query** and receives the value written by A before A ends.

Suppose account number 101 currently has a balance of **1,000,000 VND**. Transaction A prepares to transfer 900,000 VND out of the account, but is eventually canceled. If transaction B reads right after A deducts the amount, B could receive **100,000 VND** even though the final value remains **1,000,000 VND**.

| Time | Transaction A | Transaction B | Committed value |
| --- | --- | --- | --- |
| T0 | Not started | Not started | 1,000,000 |
| T1 | `BEGIN`; updates balance to 100,000, **uncommitted** | | 1,000,000 |
| T2 | Transaction still open | Reads balance = **100,000** | 1,000,000 |
| T3 | `ROLLBACK`, cancels the deduction | | 1,000,000 |
| T4 | Ended | May have rejected a new transaction thinking the balance was low | 1,000,000 |

At T2, B read a value that A **had not committed to keeping**. That is a dirty read. If B uses this value to send an insufficient-funds notification, block an order, or write to another service, the effect of the wrong decision can persist even after A rolls back.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: BEGIN; balance = 100,000 (uncommitted)
    B->>DB: SELECT balance
    DB-->>B: 100,000 (dirty read if permitted)
    B->>B: Decision based on temporary value
    A->>DB: ROLLBACK
    Note over DB: Committed balance remains 1,000,000
```

**Note:** A transaction reading back its **own** uncommitted changes is normal behavior and is not called a dirty read. This term refers specifically to seeing uncommitted changes **of another transaction**.

A dirty read also does not require A to roll back. Even if A later commits, B still read before A committed to completion; A could modify the value again before committing. Rollback is simply the scenario that makes the consequences of a dirty read easiest to see.

## 2. Why Is a Dirty Read Dangerous?

The main risk is not merely reading a "stale" or "delayed" value, but **reading a temporary state that is not yet in effect**.

| Context | Temporary data B sees | Possible consequence |
| --- | --- | --- |
| Funds transfer | A temporarily deducted money without committing | B rejects a valid payment thinking the balance is insufficient. |
| Inventory | A temporarily reduced stock, then rolled back | B reports out-of-stock or cancels an order unnecessarily. |
| Room booking | A temporarily reserved a room without confirming | B reports no rooms available even though the reservation transaction failed. |
| Reporting | A temporarily edited revenue before verification finished | B exports a report containing unaccepted revenue. |
| Workflow orchestration | A temporarily transitioned order status | B emits an event or calls an API based on an invalid state. |

A read-only query can also cause side effects **at the application layer**: its result triggers decisions, emails, caches, or APIs. A's rollback has no mechanism to automatically reverse those external effects.

"Fast" reads using uncommitted data are not a safe default choice for dashboards or reports. Beyond temporary values, some DBMSs at low isolation levels can also produce unstable query results in other ways. Only trade off correctness when there is a clear requirement and you have verified the exact behavior of the DBMS.

## 3. Practicing Dirty Reads with Two MySQL/InnoDB Connections

This example uses **MySQL with InnoDB tables** because InnoDB can exhibit dirty reads when a reading transaction runs at `READ UNCOMMITTED`. Two independent connections to the **same database** are required, such as two SQL windows. Let us call them **Session A** and **Session B**.

### 3.1. Preparing the Data

Run once, outside the test transactions:

```sql
CREATE TABLE demo_accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL
) ENGINE = InnoDB;

INSERT INTO demo_accounts (id, balance)
VALUES (101, 1000000.00);

SELECT id, balance FROM demo_accounts WHERE id = 101;
-- 101 | 1000000.00
```

This is a dedicated test table. The initialization statement may need the table renamed or run in a practice schema if a table with the same name already exists.

### 3.2. Session A: Create an Uncommitted Change

In **Session A**, run:

```sql
START TRANSACTION;

UPDATE demo_accounts
SET balance = 100000.00
WHERE id = 101;

SELECT balance FROM demo_accounts WHERE id = 101;
-- A sees 100000.00 because it is reading its own change.

-- STOP HERE: do not COMMIT or ROLLBACK yet.
```

Session A is holding an uncommitted change. The officially saved balance prior to this transaction is still 1,000,000 VND.

### 3.3. Session B: Intentionally Read at READ UNCOMMITTED

While A is still open, run in **Session B**:

```sql
SET SESSION TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
START TRANSACTION;

SELECT balance FROM demo_accounts WHERE id = 101;
-- With InnoDB at READ UNCOMMITTED, this can return 100000.00:
-- this is A's uncommitted value.

COMMIT;
```

Session B read 100,000 VND while A had not yet committed. B committing a read-only transaction **does not turn** A's change into committed data.

### 3.4. Session A Rolls Back and Re-checks

Return to **Session A**:

```sql
ROLLBACK;
```

Then, in **Session B**, query again:

```sql
SELECT balance FROM demo_accounts WHERE id = 101;
-- 1000000.00
```

The value 100,000 that B previously received vanished because A rolled back. Any business action based on the first read may already be wrong and cannot automatically be undone.

**Conditions to reproduce accurately:** Both sessions must be **two separate connections**; B's query must run **after A's UPDATE but before A's ROLLBACK**; Session B must actually be at `READ UNCOMMITTED`; the table must use the InnoDB engine. If A commits too early or B uses a higher isolation level, the outcome may differ. `SET SESSION` changes Session B's configuration for subsequent transactions on that connection as well; do not let that practice setting accidentally leak into another business session.

## 4. Preventing Dirty Reads with READ COMMITTED

The **READ COMMITTED** isolation level requires a transaction not to read uncommitted changes from other transactions. In the account example, if A temporarily modifies the balance to 100,000 without committing, B must read an appropriate committed state rather than trusting that temporary value.

Repeat the experiment after the balance is back to 1,000,000:

**Session A:**

```sql
START TRANSACTION;

UPDATE demo_accounts
SET balance = 100000.00
WHERE id = 101;

-- Keep transaction open; do not commit yet.
```

**Session B:**

```sql
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;

SELECT balance FROM demo_accounts WHERE id = 101;
-- For a regular SELECT query on MySQL/InnoDB:
-- reads the previously committed version: 1000000.00.

COMMIT;
```

**Session A** ends with `ROLLBACK`.

With InnoDB's consistent read, Session B receives the committed version of the data. Other DBMSs may **wait on a lock** instead of immediately returning the old version, depending on concurrency control mechanisms and query type; the common guarantee of `READ COMMITTED` is **never exposing uncommitted changes**.

This is an important distinction between reading:

- **Data that is committed but may soon change**: allowed at `READ COMMITTED`.
- **Data currently being modified by another transaction but not yet committed**: not allowed at `READ COMMITTED`.

`READ COMMITTED` prevents dirty reads, but **does not guarantee** that every read within a transaction produces the same result. Another transaction can commit between two `SELECT` statements, causing the second read to see the new value. That is a different phenomenon, which is distinguished in the next section.

## 5. Distinguishing Dirty Reads from Other Concurrency Bugs

| Phenomenon | Distinguishing condition | Example |
| --- | --- | --- |
| **Dirty read** | Reading a value written by **another uncommitted transaction**. | B sees balance 100,000 while A can still roll back. |
| **Non-repeatable read** | Re-reading **the same row** and getting a different value because another transaction **committed** between the two reads. | B reads 1,000,000; A commits 800,000; B reads 800,000 again. |
| **Phantom read** | Re-running a conditional query and the matching row set changes because another transaction committed. | B counts 10 pending orders; A inserts and commits one order; B counts 11. |
| **Lost update** | A write inadvertently overwrites the write result of another transaction. | Two sessions read the same old balance and successively overwrite balances computed in Java. |
| **Dirty write** | A transaction overwrites data modified by another transaction that has not yet committed. | B writes to a row that A is modifying before A ends. |

Two minimal examples:

**Dirty read:**

```text
A: UPDATE balance = 100,000  (uncommitted)
B: SELECT -> 100,000         (read temporary value)
A: ROLLBACK                  (balance reverts to 1,000,000)
```

**Non-repeatable read:**

```text
B: SELECT -> 1,000,000
A: UPDATE balance = 800,000; COMMIT
B: SELECT -> 800,000         (read committed change)
```

In the second example, B did not read uncommitted data. B only saw **two different committed states** within the same transaction. Therefore, a solution that prevents dirty reads does not necessarily prevent non-repeatable reads, phantoms, or lost updates.

In common transactional DBMSs, overwriting another transaction's uncommitted changes is typically prevented by write locks; whether a specific phenomenon can appear always depends on the DBMS, engine, isolation level, and query type.

## 6. Which Isolation Levels Allow Dirty Reads?

SQL isolation levels are commonly described as follows:

| Isolation level | Is dirty read allowed under the SQL isolation model? | Practical notes |
| --- | --- | --- |
| `READ UNCOMMITTED` | **Possible** | Weakest level; reading uncommitted values is behavior that can occur in some DBMSs. |
| `READ COMMITTED` | **No** | Each normal read only sees committed data according to DBMS rules. |
| `REPEATABLE READ` | **No** | Also strengthens guarantees for repeatable reads; implementations vary across DBs. |
| `SERIALIZABLE` | **No** | Successful transactions produce results equivalent to a serial execution schedule. |

**"Allowed" does not mean "always happens."** How a database implements an isolation level can be stricter than the minimum implied by its name:

- **MySQL/InnoDB:** `READ UNCOMMITTED` allows reading uncommitted data in regular read queries. The two-session example in section 3 relies on this behavior.
- **PostgreSQL:** accepts the `READ UNCOMMITTED` syntax but handles it as `READ COMMITTED`; the dirty read example in section 3 **cannot be reproduced the same way** on PostgreSQL.
- **SQL Server:** `READ UNCOMMITTED` and the `WITH (NOLOCK)` hint can read uncommitted data. `NOLOCK` also carries other scan anomalies, so do not treat it as a "harmless fast read."

These differences do not change the definition of a dirty read; they serve as a reminder that an isolation level's name alone is not enough to predict every execution detail. When configuring an application, verify the **DBMS, version, engine, locking/MVCC mode, and how the JDBC driver maps isolation levels**.

### Why Does MVCC Help Avoid Dirty Reads?

Many databases use **Multi-Version Concurrency Control (MVCC)** to maintain multiple versions of data. A query may only read versions matching the transaction's visibility rules; at `READ COMMITTED`, it does not pick up another transaction's uncommitted version.

```text
Account row 101
    ├─ Committed version: balance = 1,000,000
    └─ Version A is modifying: balance = 100,000 (uncommitted)

B reads at READ COMMITTED → sees the appropriate committed version
B reads at READ UNCOMMITTED → may see the version A is modifying (if the DB supports it)
```

MVCC often prevents read queries from having to wait on write locks in most cases. However, locking queries like `SELECT ... FOR UPDATE`, `UPDATE` statements, stronger isolation levels, or internal scheduling decisions can still wait or conflict. Distinguish **no dirty reads** from **never blocked by locks**.

## 7. Configuring and Using Isolation Levels in Java/JDBC

JDBC represents isolation levels through constants on `java.sql.Connection`, such as:

```java
Connection.TRANSACTION_READ_UNCOMMITTED
Connection.TRANSACTION_READ_COMMITTED
Connection.TRANSACTION_REPEATABLE_READ
Connection.TRANSACTION_SERIALIZABLE
```

For business operations requiring reliable data, you can explicitly set `READ_COMMITTED` before executing queries. The following example performs only **a single read**; with a single `SELECT`, each call is a separate transaction when auto-commit is enabled by default:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountReader {
    private final DataSource dataSource;

    public AccountReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public BigDecimal readCommittedBalance(long accountId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Configure before executing statements or starting a transaction.
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);

            try (PreparedStatement statement = connection.prepareStatement(
                    "SELECT balance FROM demo_accounts WHERE id = ?")) {
                statement.setLong(1, accountId);

                try (ResultSet result = statement.executeQuery()) {
                    if (!result.next()) {
                        throw new SQLException("Account does not exist");
                    }
                    return result.getBigDecimal("balance");
                }
            }
        }
    }
}
```

`setTransactionIsolation(...)` requires the driver and DB to support the selected level. Some systems may reject, map, or implement the level differently. Check the documentation and optionally use `DatabaseMetaData.supportsTransactionIsolationLevel(...)` to confirm support. When using a **connection pool**, ensure the connection's isolation configuration is restored according to the pool's convention before handing it to another business thread.

To check the current level:

```java
int currentLevel = connection.getTransactionIsolation();
boolean supportsReadCommitted = connection.getMetaData()
        .supportsTransactionIsolationLevel(
                Connection.TRANSACTION_READ_COMMITTED);
```

In applications using Spring, you can declare `@Transactional(isolation = Isolation.READ_COMMITTED)` on a service method with a Spring-managed transaction. Effectiveness depends on the transaction manager, driver, and whether the call genuinely passes through Spring's transaction management mechanism.

### What Does READ COMMITTED Solve, and What Does It Not Solve?

In the example above, `READ COMMITTED` is enough so B **does not read the balance A is modifying but has not committed**. However, when performing **read → compute → write** in Java, two transactions can still both rely on a committed value and then overwrite each other's results if concurrency control is missing.

Dangerous example:

```text
B1: SELECT balance -> 1,000,000
B2: SELECT balance -> 1,000,000
B1: UPDATE balance = 900,000; COMMIT
B2: UPDATE balance = 800,000; COMMIT
```

If B1 wants to deduct 100,000 and B2 wants to deduct 200,000, the correct balance must be **700,000**, not 800,000. This is the *lost update* problem, distinct from dirty read. To protect the deduction operation, you can use a conditional update directly in SQL:

```sql
UPDATE demo_accounts
SET balance = balance - 200000.00
WHERE id = 101
  AND balance >= 200000.00;
-- The application must verify updated row count = 1.
```

For business logic with invariants spanning multiple rows, you may also need constraints, locks, version checking, or a stronger isolation level. **Preventing dirty reads is a requirement of isolation, but is not sufficient to protect all business invariants under concurrent transactions.**

## 8. Verifying and Troubleshooting Issues Related to Dirty Reads

When suspecting that a system is reading uncommitted values, gather information that helps reproduce the issue accurately:

1. Confirm that **the two queries belong to two independent transactions/connections**, not two statements in the same transaction.
2. Record the timestamps of `BEGIN`, `UPDATE`, `SELECT`, `COMMIT`, or `ROLLBACK`; did the suspicious read happen **before the commit** of the writing transaction?
3. Inspect the actual isolation level of the **reading connection** and any query-specific hints; do not rely solely on the application's default configuration.
4. Check the database type and data-access mechanism (InnoDB, MVCC, locking, query hints) to know whether `READ UNCOMMITTED` genuinely permits dirty reads.
5. Reproduce on test data with the writing transaction kept open, then roll back; compare results at `READ UNCOMMITTED` and `READ COMMITTED`.
6. If a business decision was already made based on temporary data, trace downstream impacts: caches, notifications, orders, or external APIs.

**Do not interpret every "unexpected" result as a dirty read.** If A committed before B read, it is not a dirty read; if B reads again after a new commit and sees a different value, it may be a non-repeatable read. If an application reads from an asynchronous replica and sees stale data, that is typically a replication lag issue, also not a dirty read by the definition above.

### Common Design Mistakes

- Temporarily lowering isolation to `READ UNCOMMITTED` or adding `NOLOCK` just to address slow queries without evaluating how accurate the business data needs to be.
- Failing to control the isolation level of connections obtained from a pool; a configuration change in one place can affect another.
- Misunderstanding that `READ COMMITTED` guarantees every read within the same transaction is identical.
- Sending emails or calling APIs based on temporary data and believing that rolling back another transaction will automatically undo that action.
- Writing single-connection tests and concluding the application cannot encounter dirty reads under multiple concurrent sessions.

## 9. Checking Your Understanding

**Scenario 1:** A updates a customer's reward points from 50 to 100 without committing. B reads 100 and sends a "sufficient points to redeem gift" notification. A rolls back, returning points to 50. What phenomenon did B encounter?

That is a **dirty read**: B saw A's uncommitted result and used that value to produce an external side effect. Moving the read query to an isolation level that prevents dirty reads and controlling when notifications are sent can avoid this situation.

**Scenario 2:** B reads 50 points. A updates them to 100 and commits. B reads 100 again within the same transaction. Is this a dirty read?

**No.** B only read committed states; this is an example of a **non-repeatable read** if the database's isolation level and mechanism permit it.

**Scenario 3:** A Java program runs on PostgreSQL and sets `Connection.TRANSACTION_READ_UNCOMMITTED`. Can you expect by default to reproduce dirty reads like on MySQL/InnoDB?

**No.** PostgreSQL handles that level as `READ COMMITTED`, and therefore does not allow dirty reads as in this example.

**Scenario 4:** A transaction reads the exact value it just `UPDATE`d before committing. Is that a dirty read?

**No.** A transaction reading its own changes is normal. A dirty read involves **another transaction**.

**Scenario 5:** Is setting all queries to `READ COMMITTED` sufficient to resolve all monetary discrepancies in a funds-transfer workflow?

**No.** This level protects against dirty reads; a funds-transfer flow also requires atomic transactions, constraints, conditional update operations, or appropriate concurrency mechanisms.

## 10. Takeaways for Designing the Persistence Layer

While a transaction has not committed, the values it has just written remain **temporary state**. If another transaction reads that state and acts on it, the system can make decisions based on data that never existed as a valid transaction outcome.

Therefore, for Java business queries requiring reliable data, verify the actual isolation level, avoid reading uncommitted data, and build concurrency checks appropriate for the invariants to protect. `READ COMMITTED` is a standard measure to **prevent dirty reads**, whereas issues such as lost updates, phantoms, and write skew must be evaluated separately.
