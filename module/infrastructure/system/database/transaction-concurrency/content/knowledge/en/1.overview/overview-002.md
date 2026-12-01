# Foundational Terminology: Session, Connection, Transaction, and Statement

When an application works with a database, the terms **session**, **connection**, **transaction**, and **statement** frequently appear close together. However, they answer four different questions:

- **Session:** What working context is the database maintaining for a client?
- **Connection:** What resource and communication channel does the application use to talk to the database?
- **Transaction:** Which changes are treated as a single unit of success or failure?
- **Statement:** What specific SQL operation is the database asked to execute?

Distinguishing these four concepts helps you properly understand data locks, change visibility, commit timing, and concurrency bugs when multiple users access the database concurrently.

## 1. The Big Picture

In a Java application model using JDBC and a relational database management system, the workflow typically looks like this:

~~~mermaid
flowchart LR
    A["Java Application"] --> B["Connection<br/>borrowed from pool"]
    B --> C["Working session<br/>on DB"]
    C --> T1["Transaction T1"]
    C --> T2["Transaction T2 (after T1)"]
    T1 --> S1["SQL: UPDATE"]
    T1 --> S2["SQL: UPDATE"]
    T2 --> S3["SQL: SELECT"]
~~~

The diagram illustrates that a single session can serve **multiple sequential transactions**; a single transaction can execute **multiple statements**. In typical JDBC usage, statements belonging to the same transaction are executed on the same transactional connection.

This is a baseline model, not a strict one-to-one mapping rule for every architecture: connection pools, proxies, multiplexing, and distributed transaction mechanisms can make the relationship between an application-side connection and a server-side session more complex.

| Concept | Nature | Typical scope | Key takeaway |
| --- | --- | --- | --- |
| **DB Session** | Server-side DBMS context for an accessing client | From session establishment until termination or cancellation | Holds session state; not synonymous with transaction |
| **Connection** | Resource/communication channel used by the application | From open or borrow until close or return to pool | Can be reused across multiple processing cycles |
| **Transaction** | Unit of work with commit or rollback boundaries | Transaction start to COMMIT/ROLLBACK or equivalent end | Can group multiple statements into one logical change |
| **SQL Statement** | A specific SQL request executed | From submission/execution until completion or cancellation | Can be SELECT, INSERT, UPDATE, DELETE… |

## 2. Database Session

A **session** is the working context that the DBMS maintains for a client or logical connection. Depending on the product, a session may store information about:

- Login identity and applied privileges.
- Current schema, session parameters, or session variables.
- Settings affecting query behavior, such as time zone or certain session options.
- State related to active statements, cursors, and ongoing transactions.

For example, an application logs into the database using a service account and sets a session-level parameter. Statements executed within that session can be affected by that parameter until the session is reset or terminated.

**A DB session is not an HTTP session.** A user logging into a website may trigger multiple HTTP requests; those requests may borrow different DB connections from a pool. Conversely, a DB session kept alive by a pool may sequentially serve requests from many application users.

**A session is also not a server OS process.** Some DBMSs use a dedicated-process model; others may share processes or threads to handle many sessions. You should not directly infer the number of operating system processes from the session count.

### Session State and Its Impact on Correctness

Suppose one request sets a schema, role, or session variable and then returns the connection to the pool. If that state is not properly reset, another request may receive a connection attached to a session still carrying the old settings. That is why managing pool and session state matters for both correctness and security.

You should not assume that two calls to acquire a connection will land on **the same DB session**, even when using the same login account. Nor should you assume every system maps one Java connection object to one fixed server session: proxies or multiplexers can alter this detail.

## 3. Database Connection

A **connection** is how the application exchanges requests and results with the database. At the network level, the system typically maintains a physical connection to the server or proxy. At the JDBC level, the program works through a **java.sql.Connection** object.

A Connection object allows the application to:

- Create and execute statements via Statement or PreparedStatement.
- Control auto-commit mode.
- Call commit() or rollback() to end an application-managed transaction.
- Access metadata and certain connection-related configurations.

**A physical connection** and **the connection object borrowed by the application** do not necessarily share the same lifecycle. With a connection pool, the application usually calls close() to **return the connection to the pool**, rather than immediately closing the physical socket.

~~~text
Connection pool
  ├── Physical connection A ── borrowed for request 1 ── returned to pool ── borrowed for request 4
  ├── Physical connection B ── borrowed for request 2 ── returned to pool
  └── Physical connection C ── borrowed for request 3 ── returned to pool
~~~

Each borrow can execute one or more transactions, depending on configuration and how the application organizes work. Returning a connection to the pool must involve handling transaction state and connection settings according to the pool's contract; do not expect close() to substitute for an explicit commit().

### Is a Connection Synonymous with a Transaction?

No. A connection can outlive many sequential transactions. Conversely, in standard JDBC, a local transaction uses **a single specific connection** so that statements share the same commit/rollback boundary.

If you accidentally use two independent Connections to execute two statements and only call commit() on one Connection, you cannot assume the two changes form **one atomic transaction**. Distributed transactions have their own coordination mechanisms, outside basic local JDBC usage.

## 4. Database Transaction

A **transaction** is a unit of work handled by the DBMS with commit or abort boundaries. For example, transferring 100 currency units from account A to account B requires two operations:

1. Decrement account A's balance by 100.
2. Increment account B's balance by 100.

These two operations must succeed together. If only the first succeeds, the data will not reflect a complete money transfer. Placing them in the same transaction lets the application **COMMIT** when both succeed, or **ROLLBACK** when an error occurs.

The four properties commonly used to describe transactions are **ACID**:

| Property | Practical meaning |
| --- | --- |
| **Atomicity** | Changes in the transaction are committed as a single unit; on rollback, uncommitted changes of the transaction are undone per DBMS guarantees |
| **Consistency** | A transaction must conform to data constraints and properly enforced business rules; the DB does not automatically know all business rules |
| **Isolation** | Defines how concurrent transactions observe or affect each other's data; level of guarantee depends on isolation level and DBMS |
| **Durability** | Once a commit is confirmed successful, the DBMS is responsible for preserving the result according to its durability guarantees |

A transaction can contain one statement or many statements. A session can execute many transactions sequentially. Transactions are usually shorter than the lifetime of a pooled connection.

### When Does a Transaction Start and End?

Syntax and transaction start timing depend on the DBMS, driver, and framework. In JDBC, programs typically use:

- **setAutoCommit(false):** disables auto-commit mode to explicitly group statements.
- **commit():** confirms changes of the current transaction.
- **rollback():** discards uncommitted changes of the current transaction.

When **auto-commit is enabled** (the usual default for a new JDBC Connection), each executed and completed statement typically belongs to an automatically committed transaction. Details on when a statement is considered complete—especially for queries returning a ResultSet—follow the JDBC and driver contract.

When **auto-commit is disabled**, multiple statements can belong to the same transaction until commit()/rollback() ends it. JDBC allows the next transaction to begin after that boundary according to driver and DBMS behavior.

You cannot assume that any arbitrary SQL command starts a new transaction the same way across every DBMS. For example, certain DDL statements perform an implicit commit in systems like Oracle; administrative commands or special queries also have their own rules. Always consult the DBMS documentation when determining exact transaction boundaries.

## 5. SQL Statement

A **statement** is a specific SQL request: reading data, modifying data, or administering DB objects. Common examples:

~~~sql
SELECT id, balance
FROM accounts
WHERE id = 1;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

INSERT INTO transfers(from_account_id, to_account_id, amount)
VALUES (1, 2, 100);

DELETE FROM expired_sessions
WHERE expires_at < CURRENT_TIMESTAMP;
~~~

In JDBC:

- **Statement** is the API for executing SQL, typically with static command strings.
- **PreparedStatement** is the API for parameterized SQL, allowing safer parameter binding and potentially supporting driver/DBMS statement preparation and reuse.
- **ResultSet** represents the tabular result returned by a query.

Do not confuse a **java.sql.Statement object** with a **transaction**. A PreparedStatement can have executeUpdate() called multiple times; each call is one statement execution. Whether those executions belong to the same or different transactions depends on how the Connection manages commit boundaries.

**SELECT is also a statement.** Merely reading data does not render the transaction concept irrelevant: data version visibility, snapshots, and read locks can all depend on the isolation level and DBMS mechanism.

In addition to DML (INSERT/UPDATE/DELETE), SQL includes DDL (CREATE/ALTER/DROP) and transaction control statements like COMMIT/ROLLBACK. How each type interacts with transactions depends on the DBMS; do not apply a single universal rule.

## 6. Tracing a Transaction with a JDBC Example

Suppose two accounts start with balances A = 1,000 and B = 500. The application wants to transfer 100 from A to B. Both UPDATE statements must commit together; if either fails, the application rolls back the whole transaction.

The code below illustrates local JDBC transaction handling. The variables amount, fromId, toId, and dataSource are assumed to exist; real-world business logic also needs authorization checks, idempotency, and appropriate constraints.

~~~java
try (Connection connection = dataSource.getConnection()) {
    boolean previousAutoCommit = connection.getAutoCommit();
    connection.setAutoCommit(false);

    try (
        PreparedStatement debit = connection.prepareStatement(
            "UPDATE accounts " +
            "SET balance = balance - ? " +
            "WHERE id = ? AND balance >= ?");
        PreparedStatement credit = connection.prepareStatement(
            "UPDATE accounts " +
            "SET balance = balance + ? " +
            "WHERE id = ?")
    ) {
        debit.setBigDecimal(1, amount);
        debit.setLong(2, fromId);
        debit.setBigDecimal(3, amount);

        if (debit.executeUpdate() != 1) {
            throw new SQLException("Unable to debit from source account");
        }

        credit.setBigDecimal(1, amount);
        credit.setLong(2, toId);

        if (credit.executeUpdate() != 1) {
            throw new SQLException("Unable to credit destination account");
        }

        connection.commit();
    } catch (SQLException | RuntimeException exception) {
        connection.rollback();
        throw exception;
    } finally {
        connection.setAutoCommit(previousAutoCommit);
    }
}
~~~

In this example:

1. **dataSource.getConnection()** gives the program a Connection, usually a logical connection borrowed from a pool; the underlying DB session is managed by the connection infrastructure.
2. **setAutoCommit(false)** enables explicit transaction control.
3. **debit.executeUpdate()** and **credit.executeUpdate()** are **two statement executions** on the same Connection.
4. **commit()** confirms both changes of the transaction; **rollback()** cancels uncommitted changes when an earlier error occurs.
5. **close()** is called at the end by try-with-resources to release/return the connection. Returning a connection and committing a transaction are two operations with different meanings.

When successful, balances become A = 900 and B = 600. If updating the destination account fails, rollback reverts the transaction's uncommitted changes back to the pre-transaction state.

This is an example of **transaction boundaries**, not a complete design for a money transfer system: a real application must also handle ambiguous commit states, retryability, identical source/destination accounts, amount limits, balance rules, and other business requirements. An error during rollback or connection return also needs appropriate handling in production code.

### What If Auto-Commit Is Enabled?

Suppose the application executes the same two UPDATEs but leaves auto-commit enabled:

~~~text
UPDATE A succeeds  --> may already be committed
UPDATE B fails     --> cannot use ROLLBACK to undo A's commit
~~~

The result may be that A loses 100 while B never receives 100. **Two separate statements do not automatically form an atomic business transaction.** To group them, you must configure and manage transaction boundaries properly.

## 7. Two Concurrent Transactions: Who Sees What?

Contention arises when multiple transactions operate on shared data. For example, two users update the same inventory record concurrently:

| Step | Transaction T1, connection C1 | Transaction T2, connection C2 |
| --- | --- | --- |
| 1 | Read current stock: 10 | |
| 2 | | Read current stock: 10 |
| 3 | Compute new stock as 9 | |
| 4 | | Compute new stock as 8 |
| 5 | Write 9 and commit | |
| 6 | | Write 8 and commit, if DBMS and isolation level permit |

If both writes are accepted under this schedule, the final result is 8, whereas two operations subtracting 1 and 2 sequentially should produce 7. This is a form of **lost update** that can happen when a program reads and overwrites based on a stale value without adequate protection.

Not every DBMS allows the schedule above to complete that way. Certain isolation levels, locking mechanisms, or conflict checks may block or reject one transaction. Fixes usually involve conditional updates, direct arithmetic updates in the DB, version-based optimistic locking, or an appropriate isolation level.

The key distinction is:

- **Connection/session** tells us through which context workflows access the DB.
- **Transaction** tells us the unit-of-work boundaries and isolation between units of work.
- **Statement** tells us which SQL operation actually reads or modifies data.
- **Locks, MVCC, snapshots, and isolation levels** determine the exact details of how one transaction can observe or block another.

Having transactions does not mean conflicts never occur. ACID must be understood alongside the isolation level and execution mechanics of the DBMS.

## 8. Comparing Lifecycles Across an Application Request

An HTTP request does not necessarily correspond to a single transaction or a single DB session. Consider an application with a connection pool:

~~~text
Application starts
    |
    +-- Pool creates/maintains physical connections and DB sessions
            |
Request R1 borrows Connection X
    |
    +-- Transaction T1 begins
    |      |
    |      +-- SQL SELECT
    |      +-- SQL UPDATE
    |      +-- COMMIT
    |
    +-- Connection X returned to pool
            |
Request R2 may borrow Connection X again
    |
    +-- Transaction T2 begins
           |
           +-- SQL SELECT
           +-- ROLLBACK or COMMIT
~~~

In this common model, **T1 and T2 are two distinct transactions** even though they may reuse the same physical connection or DB session over time. You cannot use a Connection's lifetime to deduce a transaction's lifetime.

A single request may also use multiple transactions or execute no DB queries at all. In Spring, **@Transactional** can define transaction scope managed by a transaction manager; actual scope still depends on proxies/interceptors, transaction propagation, and how connections are acquired. The annotation name alone is no proof that a method executes only one statement or that calls to other resources automatically join the same transaction.

## 9. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Opening a Connection means a long-lived transaction has started." | A connection is an access resource. When a transaction starts depends on auto-commit mode, DBMS, and framework. |
| "One DB session can execute only one transaction." | One session can execute many transactions **sequentially** during its lifetime. |
| "One transaction contains only one statement." | A transaction can contain many SELECT/UPDATE/INSERT/DELETE statements sharing one commit/rollback boundary. |
| "Every SQL statement auto-commits." | This depends on auto-commit settings, statement type, and DBMS rules. |
| "Calling close() is the same as calling commit()." | Closing/returning a Connection releases the resource; commit confirms the transaction. Define boundaries explicitly. |
| "Using transactions prevents all concurrency bugs." | You must also consider isolation levels, locks, MVCC, and conflict handling. |
| "Each HTTP request has its own dedicated DB session." | Requests usually borrow connections from a pool; the same connection/session can serve many sequential requests. |
| "Two statements on two Connections will roll back together." | Untrue for two independent local JDBC transactions without a distributed coordination mechanism. |
| "SELECT is unrelated to transactions." | Data visibility, snapshots, and read locks can still be affected by transactions and isolation. |

### A Few Self-Check Questions

**1. Can 10 statements be executed in one transaction?** Yes, if all 10 statements run within the proper transaction scope and the DBMS supports those operations inside a transaction.

**2. If a pooled Connection is used for multiple application users, do they all share one transaction?** No. A Connection can be reused sequentially for separate transactions. The pool must manage transaction and session state upon borrow/return.

**3. What happens when two transactions on two Connections modify the same data row?** Depending on the DBMS, SQL type, and isolation level, lock waits, conflicts, deadlock errors, commit rejections, or serialized update ordering may occur. You must inspect the exact statements, locks, and transaction boundaries to explain it.

**4. If the first UPDATE succeeds and the second UPDATE fails, what happens to the data?** If both are in the same uncommitted transaction and rollback succeeds, the first UPDATE's change is undone. If the first UPDATE already committed separately, rolling back the second transaction cannot undo the previously committed result.

## 10. How to Read Logs and Diagnose Issues in Practice

When investigating concurrent updates, deadlocks, or long-running transactions, identify in order:

1. **Request/application flow:** which business operation called the DB, and are retries or asynchronous processing involved?
2. **Connection/session:** which connection ran the statement, was it borrowed from a pool, or did the connection drop mid-way?
3. **Transaction:** when did it begin, has it committed/rolled back, and which isolation level is active?
4. **Statement:** which SQL statement ran, with what parameters, how many rows did it affect, and were there locks/waits or errors?
5. **Interaction with other transactions:** which records were accessed concurrently, what was the lock acquisition order, and were there wait periods or deadlock detections?

Good logs generally need request and transaction identifiers, along with connection/session details when the system can collect them reliably. These IDs have distinct scopes and cannot substitute for one another. For instance, an identical connection ID across two timestamps does not prove two statements were in the same transaction; conversely, two different request IDs might continue the same business workflow using different transactions.

**Remember the core relationship:** the application uses a **connection** to talk to the DB; the DBMS maintains a **session** as context; the application/DBMS places **statements** inside a **transaction** to control commit, rollback, and isolation. Understanding these four layers clearly is the foundation for analyzing subsequent transaction and concurrency problems.
