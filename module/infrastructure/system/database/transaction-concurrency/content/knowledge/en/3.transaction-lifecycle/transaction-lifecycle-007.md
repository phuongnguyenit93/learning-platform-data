# Configuring Transaction Properties by Connection, Session, and Transaction

When building applications where many users access a database concurrently, we often need to tune the **isolation level**, **read-only mode**, **lock wait timeout**, or how a transaction starts and ends. Where a configuration change takes effect and how long it persists is just as important as the value being configured.

For instance, an application may want a reporting transaction to read data at `REPEATABLE READ` isolation while normal update transactions remain at `READ COMMITTED`. If you set `REPEATABLE READ` for the **entire session** and return the connection to the pool without resetting it, another request may inherit that setting. Conversely, if you change the isolation level after a transaction has already executed queries, the DBMS may reject the change or apply engine-specific rules.

This article explains how to determine the **scope** and **lifetime** of transaction properties across three layers: the application's connection, the database-side session, and each individual transaction.

## 1. Distinguishing Three Configuration Scopes

A Java application typically obtains a **java.sql.Connection** object from a **DataSource**, then runs transactions through that object. On the DBMS side, the server may maintain a **database session** with session-specific settings. Within that session, individual transactions can use the session defaults or override them for a limited duration.

~~~mermaid
flowchart TD
    G["DBMS / database / role default configuration"]
    G --> S["DB session: session defaults"]
    A["Application borrows JDBC Connection from pool"] --> S
    S --> T1["Transaction T1: uses session defaults"]
    S --> T2["Transaction T2: sets transaction-specific properties"]
    S --> T3["Transaction T3: reverts to session defaults"]
    T1 --> C1["SELECT / UPDATE / COMMIT"]
    T2 --> C2["BEGIN / SET TRANSACTION / SELECT / COMMIT"]
    T3 --> C3["SELECT / COMMIT"]
~~~

This diagram is conceptual. When proxies, pools, or connection multiplexers sit in between, an application-side connection object does not necessarily map permanently one-to-one to a server session at every moment.

| Scope | Who typically sets it? | Typical lifetime | Practical meaning |
| --- | --- | --- | --- |
| **DBMS/database/role default** | Administrators, deployment config | Until config changes or new sessions pick up changes | Initial value when a session is created; details depend on the DBMS |
| **Session** | SQL SET SESSION, ALTER SESSION, or driver | Multiple consecutive transactions in the same session | Subsequent transactions can inherit the session value |
| **Connection** | JDBC, connection pool, transaction manager | From borrow/configuration until restored or logically closed | Java API controlling connection state; driver may map it to DB session state |
| **Transaction** | SQL or transaction manager when opening a transaction | Until COMMIT/ROLLBACK or transaction ends | Applies only to the targeted transaction; the next transaction uses the prevailing default |

A **connection** is the object/resource the application uses; a **session** is the context the DBMS manages. They are closely related, yet not necessarily synonymous. With traditional pools, a physical connection may retain the same session for a long time; with middleware proxies, that relationship can differ.

The concept of a **DB session** here also differs from an end-user HTTP login session. Two unrelated HTTP requests can take turns using the same DB session via a connection pool.

## 2. Commonly Configured Transaction Properties

Not every property below shares the same API or scope across all DBMSs.

| Property | Purpose | Points to watch |
| --- | --- | --- |
| **Isolation level** | Controls interaction and visibility among concurrent transactions | Supported levels and implementation mechanics vary by DBMS |
| **Read-only / read-write** | Declares whether the transaction intends only to read or also write | Some DBMSs enforce it via SQL, whereas JDBC readOnly may only be a hint |
| **Auto-commit** | Decides whether JDBC statements auto-commit upon completion | A Connection property, not an isolation level |
| **Deferrable** | Lets certain read transactions wait for a safe snapshot point | Specialized feature, e.g., PostgreSQL SERIALIZABLE READ ONLY DEFERRABLE |
| **Lock wait timeout** | Limits how long to wait for a resource locked by another transaction | Scope and SQL syntax depend on the DBMS |
| **Statement/transaction timeout** | Limits execution time of a statement or transaction | Framework, driver, and DBMS timeouts can be distinct mechanisms |

### Isolation levels

The four isolation level names commonly seen in SQL/JDBC are:

- **READ UNCOMMITTED:** the nominal level allowing the least isolation in the standard model; some DBMSs still prevent dirty reads even when this level is requested.
- **READ COMMITTED:** a read statement does not see uncommitted data from other transactions; reads at different times can observe newly committed results.
- **REPEATABLE READ:** increases stability of repeated reads within the same transaction; exact guarantees regarding phantoms and write conflicts depend on the DBMS.
- **SERIALIZABLE:** aims for outcomes equivalent to a valid serial execution schedule of transactions; may wait or abort and require retries on conflict.

An isolation level name states a **semantic requirement**, not a single universal locking or MVCC algorithm. For example, the same name `REPEATABLE READ` can behave markedly differently across DBMSs.

### Read-only does not mean isolation

**Read-only** expresses intent or a restriction on modifying data; **isolation** governs interactions between transactions. A `READ ONLY` transaction under `READ COMMITTED` does not automatically see a single snapshot across the entire transaction. Achieving a stable read snapshot requires considering the isolation level and DBMS mechanics as well.

Similarly, **setAutoCommit(false)** does not automatically raise the isolation level. It merely lets the application group multiple statements into one transaction whose commit or rollback it controls.

## 3. Session-Level Settings: Affecting Multiple Transactions

A **session**-level setting generally remains in effect for subsequent transactions in that session until changed or the session ends. This fits when all work in a session shares one property, yet easily causes unintended side effects when connections are reused.

Example with **PostgreSQL**:

~~~sql
-- Set defaults for future transactions started in this session.
SET SESSION CHARACTERISTICS AS TRANSACTION
    ISOLATION LEVEL READ COMMITTED,
    READ WRITE;

BEGIN;
SELECT COUNT(*) FROM orders;
COMMIT;

-- The next transaction still inherits the session default.
BEGIN;
UPDATE orders
SET status = 'PROCESSING'
WHERE id = 101;
COMMIT;
~~~

`SET SESSION CHARACTERISTICS AS TRANSACTION` configures default properties for subsequent transactions in a PostgreSQL session. Setting it does not mean an already-running transaction can always change its isolation level mid-flight.

In other DBMSs, the syntax may be **SET SESSION TRANSACTION ...**, **ALTER SESSION ...**, or a **SET** command with implicit session scope. Similar command names do not guarantee identical application timing.

### Session-level example in MySQL

~~~sql
-- MySQL: set the default isolation level for subsequent transactions
-- in the current session.
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;

START TRANSACTION;
SELECT COUNT(*) FROM orders;
COMMIT;

START TRANSACTION;
SELECT COUNT(*) FROM orders;
COMMIT;
~~~

Both transactions in the example inherit the session default set via **SET SESSION**, unless overridden per transaction according to MySQL rules.

In MySQL, **SET GLOBAL TRANSACTION ...** has a different scope: it affects defaults for new sessions per version/deployment rules, rather than arbitrarily altering an active transaction on another connection.

### Sessions outlive requests

~~~text
Request A borrows Connection X
    |
    +-- Changes session default isolation to SERIALIZABLE
    +-- Runs transaction and COMMITs
    +-- Returns Connection X to pool
              |
Request B borrows Connection X next
    |
    +-- If the pool does not reset session state:
        may continue running under SERIALIZABLE
~~~

A pooled connection does not necessarily lose its session state when the application calls **close()**: usually that only logically returns the connection to the pool. Thus, modifying session state directly with SQL and forgetting to restore it is a subtle source of bugs—especially sporadic slowdowns or unusual lock contention.

## 4. Per-Transaction Settings

**Transaction**-level settings request properties different from the session default for a single unit of work. After the transaction ends, properties set specifically for that transaction should not be treated as permanent defaults for subsequent transactions.

Pay attention to **when the setting is applied**. Many DBMSs require choosing the isolation level right before or at the start of the transaction, before executing data-access statements. You cannot rely on running an SQL command mid-transaction to retroactively change the semantics of queries already executed.

### PostgreSQL: SET TRANSACTION after BEGIN and before queries

~~~sql
-- Assume session default is READ COMMITTED.
BEGIN;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY;

SELECT COUNT(*) AS total_orders
FROM orders;

SELECT SUM(total_amount) AS total_amount
FROM orders;

COMMIT;

-- The next transaction reverts to the session default.
BEGIN;
SELECT COUNT(*) FROM orders;
COMMIT;
~~~

In PostgreSQL, properties can also be declared right in **BEGIN**:

~~~sql
BEGIN TRANSACTION
    ISOLATION LEVEL SERIALIZABLE,
    READ ONLY,
    DEFERRABLE;

SELECT COUNT(*) FROM orders;
COMMIT;
~~~

**DEFERRABLE** in PostgreSQL only has meaning where supported, notably when paired with **SERIALIZABLE, READ ONLY**. The DBMS can wait to establish a safe snapshot for a read-only transaction; this is not a universal option across all DBMSs.

**SET LOCAL** is another PostgreSQL mechanism to set a configuration parameter scoped to the current transaction, for example:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '2s';

SELECT *
FROM orders
WHERE id = 101
FOR UPDATE;

COMMIT;
~~~

Here, **lock_timeout** is set locally for the current transaction. Distinguish **SET LOCAL configuration parameter** from **SET TRANSACTION transaction characteristic**: both can be useful inside a transaction, yet their purposes and validity rules are not completely identical.

### MySQL: SET TRANSACTION applies to the next transaction

In MySQL, the typical ordering differs from PostgreSQL:

~~~sql
-- MySQL: configure the next transaction of the session.
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

START TRANSACTION;
SELECT COUNT(*) FROM orders;
COMMIT;

-- The following transaction reverts to the session default,
-- unless a new per-transaction setting is applied.
START TRANSACTION;
SELECT COUNT(*) FROM orders;
COMMIT;
~~~

**SET TRANSACTION** without `SESSION`/`GLOBAL` in the MySQL example usually sets properties for **the next transaction**. Never take PostgreSQL's exact sequence (`BEGIN` followed by `SET TRANSACTION`), apply it directly to MySQL, and assume equivalent behavior.

MySQL also lets you specify read-only intent at transaction start, depending on version and storage engine:

~~~sql
START TRANSACTION READ ONLY;

SELECT COUNT(*) FROM orders;

COMMIT;
~~~

Read-only is a property of this transaction. Its isolation level still must be specified separately if a non-default level is needed.

### SQL Server: SET statement affects the session

In SQL Server, typical syntax is:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

BEGIN TRANSACTION;

SELECT COUNT(*) FROM dbo.Orders;

COMMIT TRANSACTION;

-- The SET command is session-scoped;
-- it does not automatically revert to READ COMMITTED on COMMIT.
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
~~~

Despite containing the word "TRANSACTION," SQL Server's **SET TRANSACTION ISOLATION LEVEL** sets the isolation level for **the current session/connection** per SQL Server rules. It is not equivalent to **SET TRANSACTION** scoped to a single transaction in other DBMSs. That is why you must always verify **syntax, application timing, expiration timing, and reset behavior** for your DBMS.

## 5. Configuring via JDBC Connection

In Java, **java.sql.Connection** exposes familiar methods:

| JDBC Method | Meaning | Lifecycle note |
| --- | --- | --- |
| **setTransactionIsolation(level)** | Requests an isolation level on the connection | Applies per connection and driver/DBMS implementation; must be set before the transaction |
| **getTransactionIsolation()** | Reads the isolation level reported by the driver on the connection | Useful for saving and restoring the initial value |
| **setReadOnly(boolean)** | Hints or configures read-only mode for the connection | JDBC defines this as an optimization hint; DBMSs vary in enforcement |
| **setAutoCommit(boolean)** | Enables/disables automatic statement commits | Switching from false to true mid-transaction can commit the current transaction per the JDBC contract |
| **commit() / rollback()** | Ends the managed JDBC transaction | Does not reset the session's default isolation level |
| **setSchema(...), setCatalog(...)** | Switches schema/catalog context when supported by driver | Connection state, not an isolation change |

Common JDBC constants:

~~~java
Connection.TRANSACTION_READ_UNCOMMITTED
Connection.TRANSACTION_READ_COMMITTED
Connection.TRANSACTION_REPEATABLE_READ
Connection.TRANSACTION_SERIALIZABLE
~~~

There is also **Connection.TRANSACTION_NONE**, indicating transactions are unsupported; never treat it as an isolation level interchangeable with the standard levels.

A driver may not support every isolation level. The application can inspect connection metadata or check for errors when requesting an unsupported level. Never assume every DBMS enforces the exact same set of read/write anomalies simply because the JDBC constant shares the same name.

### JDBC example: using an isolation level for one operation

In the following example, the application borrows a connection from a pool, saves its initial state, sets isolation before starting the transaction, and attempts to restore the connection state before returning it to the pool. The example assumes the pool provides connections with auto-commit enabled.

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class OrderReader {
    private final DataSource dataSource;

    public OrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countOrders() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            int previousIsolation = connection.getTransactionIsolation();
            boolean previousReadOnly = connection.isReadOnly();
            boolean previousAutoCommit = connection.getAutoCommit();

            if (!previousAutoCommit) {
                throw new SQLException(
                    "Expected a pooled connection with auto-commit enabled"
                );
            }

            boolean transactionOpened = false;
            try {
                // Set properties before executing transaction statements.
                connection.setTransactionIsolation(
                    Connection.TRANSACTION_REPEATABLE_READ
                );
                connection.setReadOnly(true);
                connection.setAutoCommit(false);
                transactionOpened = true;

                long count;
                try (PreparedStatement statement = connection.prepareStatement(
                        "SELECT COUNT(*) FROM orders");
                     ResultSet rs = statement.executeQuery()) {
                    rs.next();
                    count = rs.getLong(1);
                }

                connection.commit();
                transactionOpened = false;
                return count;
            } catch (SQLException | RuntimeException error) {
                if (transactionOpened) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackError) {
                        error.addSuppressed(rollbackError);
                    }
                }
                throw error;
            } finally {
                // After the transaction boundary, restore Connection state.
                // If restoration fails, the connection pool must handle
                // a connection no longer safe to reuse.
                connection.setAutoCommit(previousAutoCommit);
                connection.setReadOnly(previousReadOnly);
                connection.setTransactionIsolation(previousIsolation);
            }
        }
    }
}
~~~

The example shows **isolation and readOnly being chosen before statements run**, and **commit()** confirming the work done. State is restored after the transaction finishes because the connection object may be reused.

This is a low-level mechanism example. In production application code, let a transaction manager and connection pool fully handle restoration, evicting broken connections, and preserving exceptions if cleanup fails. Depending on the driver and DBMS, **setReadOnly(true)** may optimize read paths or enforce a read-only constraint; it is **not a universal guarantee that every SQL write will be blocked**.

### An important warning on when isolation is changed

JDBC does not mandate strictly portable behavior across all drivers if an application calls **setTransactionIsolation(...) while a transaction is already active**. Results may depend on the DBMS or driver and can cause unintended transaction boundaries. The safe approach is to **select isolation before the transaction's first operation** and let one component consistently manage the begin/commit/rollback boundary.

Likewise, calling **setAutoCommit(true)** to "clean up" while a transaction is still active can cause an **unintended commit**. Always commit or roll back explicitly before restoring auto-commit.

## 6. How Does Spring @Transactional Manage Scope?

In a Spring application using an appropriate transaction manager, you can declare:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SalesReportService {
    @Transactional(
        isolation = Isolation.REPEATABLE_READ,
        readOnly = true
    )
    public long countOrders() {
        // Execute queries via Repository/JdbcTemplate participating
        // in the same Spring-managed transaction.
        return 0L; // Placeholder illustrating method signature.
    }
}
~~~

When the call passes through Spring's transaction interceptor/proxy and **a new transaction is created**, the transaction manager can apply the requested isolation level, prepare the connection, open the transaction boundary, and clean up state when the transaction ends. Actual semantics still depend on the transaction manager type, driver, and DBMS.

With **propagation = REQUIRED** (the typical default), if the method is called when a compatible transaction is already active, it usually **joins the existing transaction** instead of opening a new physical transaction. In that case, an isolation declaration on the inner method **does not automatically override the existing transaction's isolation level**. Transaction manager property-validation settings can catch some such conflicts.

Example:

~~~text
Service A: @Transactional(isolation = READ_COMMITTED)
    |
    +-- calls Service B: @Transactional(isolation = SERIALIZABLE)
            |
            +-- If B joins the existing transaction under REQUIRED,
                you cannot assume B's queries ran under SERIALIZABLE.
~~~

A new transaction with **REQUIRES_NEW** propagation has a lifecycle independent of the suspended transaction; it may need to borrow another connection and must account for connection pool limits. Never use `REQUIRES_NEW` solely to "force" a new isolation level if business logic does not allow splitting the commit boundary.

Important notes:

- **@Transactional** only takes effect when the method is actually intercepted by Spring's transaction management mechanism. Direct self-invocation between methods on the same object may bypass the proxy under common configurations.
- **readOnly = true** is typically a hint from the framework to the underlying resource, though some DB integrations enforce stricter constraints. Do not treat it as a substitute for DB permissions or mandatory write protection.
- Spring's **timeout** does not inherently equal a DBMS lock-wait timeout command. Check your transaction manager documentation and SQL execution path.
- When using Spring to manage transactions, avoid simultaneously calling **commit()**, **rollback()**, or toggling auto-commit on the Spring-managed connection.

## 7. Rules of Inheritance, Overriding, and Reverting to Defaults

You can picture property resolution order as follows, assuming the DBMS supports these scopes:

~~~text
Default when session is created
    |
    +-- New session-level setting
            |
            +-- Transaction A: inherits session
            |
            +-- Transaction B: overrides for itself only
            |
            +-- Transaction C: inherits session again
~~~

The example table below uses PostgreSQL for illustration:

| Step | Action | Expected isolation level |
| --- | --- | --- |
| 1 | Session default READ COMMITTED | READ COMMITTED |
| 2 | Start transaction A, no override | READ COMMITTED |
| 3 | COMMIT A | Transaction A ends |
| 4 | Start transaction B, set REPEATABLE READ before first statement | REPEATABLE READ inside B |
| 5 | COMMIT B | B's per-transaction setting expires |
| 6 | Start transaction C, no override | READ COMMITTED |

Do not turn this table into a universal syntax rule across all DBMSs. In SQL Server, `SET TRANSACTION ISOLATION LEVEL` has a session-level lifetime; in MySQL, `SET TRANSACTION` can apply to the next transaction; in PostgreSQL, `SET TRANSACTION` generally applies to the current transaction.

**"Overrides" must be tied to the right lifetime.** Otherwise, an application may execute the second transaction with the first transaction's configuration without realizing it.

### What do COMMIT and ROLLBACK reset?

**COMMIT/ROLLBACK end the transaction** and expire settings truly scoped to that transaction per DBMS rules. They **do not automatically reset every session or connection property**. For example, a previously altered session parameter can remain active after the transaction completes.

In addition, some DBMSs allow changing session parameters inside a transaction with specific rollback rules. For instance, PostgreSQL distinguishes between **SET** and **SET LOCAL**, as well as cases where `SET` runs inside a transaction that later rolls back. Check DBMS documentation instead of assuming "every `SET` inside `BEGIN` lives only until `COMMIT`."

## 8. Connection Pools and the Risk of State Leakage

In web systems, request concurrency typically exceeds the pool's physical connection count. Consequently, each connection serves many different requests over time.

~~~mermaid
sequenceDiagram
    participant R1 as Request A
    participant P as Connection Pool
    participant DB as DB session
    participant R2 as Request B

    R1->>P: Borrow Connection X
    R1->>DB: Change session isolation to SERIALIZABLE
    R1->>DB: Transaction and COMMIT
    R1->>P: Return X to pool
    R2->>P: Borrow X again
    R2->>DB: BEGIN new transaction
    Note over R2,DB: Without reset: may inherit SERIALIZABLE
~~~

This illustrates **state leakage** across uses of the same connection. It can increase lock wait times, cause extra transaction retries, or make queries behave differently than expected.

Some pools automatically track and restore standard JDBC properties such as auto-commit, isolation, and read-only. However, executing **SET** directly in SQL can bypass what the pool tracks. Never assume the pool detects every session-level change, especially custom session variables, roles, schemas, timeouts, or DBMS-specific settings.

When designing pool usage:

1. **Prefer the narrowest scope fitting the business need:** if only one transaction needs a change, use transaction-scoped syntax when the DBMS supports it.
2. **Let the transaction manager manage state** when using Spring, JTA, or an equivalent framework.
3. **Restore initial values** when manually mutating connection properties once the transaction finishes.
4. **Avoid issuing ad-hoc SQL session changes** on shared connections without a reliable reset mechanism.
5. **Know the pool's baseline state:** auto-commit, default isolation, read-only, and any session-init SQL.
6. **Discard unsafe connections** if rollback, reset, or the server session fails; never return an indeterminate state to serve another request.

With **transaction pooling** in a proxy, client connections may not stay pinned to one server session across transactions. Session-level settings may also be incompatible with or restricted in this mode. Review the exact proxy and pool contract before relying on session state to carry transaction properties.

## 9. When to Choose Connection/Session Scope vs. Per-Transaction Scope?

Consider an application with three workloads:

- **Order listing page:** many short queries, normally using the DBMS default `READ COMMITTED`.
- **Revenue report:** needs a consistent data view across the whole report; can choose a higher isolation level specifically for the reporting transaction.
- **Concurrent reservation updates:** needs overbooking protection; can combine appropriate isolation, conditional `UPDATE` statements, locking, or conflict detection with retries.

You do not need to raise the entire pool's isolation to `SERIALIZABLE` just because one business path needs stronger guarantees. Conversely, if an entire dedicated application requires the same isolation level and its impact has been verified, configuring the connection/session default can be sensible.

| Need | Scope to consider | Why |
| --- | --- | --- |
| Establish a shared policy for a database or dedicated session type | DBMS/role default or session at startup | Reduces repetitive setup, but requires managing global impact |
| Only one transaction needs a stable read snapshot | Transaction | Avoids altering other transactions |
| Only one transaction needs a bounded lock wait time | Transaction-local when supported by DBMS | Prevents timeouts from leaking into the next request |
| Every transaction on a dedicated connection uses the same isolation | Connection/session | Reasonable for non-shared, single-purpose connections |
| Requests using a multi-purpose pool | Transaction manager with restored state | Reduces risk of inheriting session state from prior requests |
| Stronger protection against duplicate writes / double booking | DB constraints + transaction + retry logic | Isolation does not replace unique constraints and business rules |

### Example: preventing overselling inventory

If an application must ensure it never sells beyond remaining stock, a conditional update statement on an appropriate DBMS is often a crucial building block:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'BOOK-01'
  AND quantity >= 1;
~~~

The application checks the affected row count: if 0, insufficient eligible stock remains. This avoids certain pitfalls of reading the count into the application and writing back a stale value, though overall correctness still depends on business invariants, other statements, and transaction behavior. Choosing an isolation level should follow the concrete concurrency anomalies you need to prevent.

## 10. Configuration Order Along the Transaction Lifecycle

A sensible execution order in local JDBC:

~~~text
Borrow Connection from DataSource
        |
        v
Read/configure required connection properties
        |
        v
Set isolation and read-only before transaction SQL statements
        |
        v
Disable auto-commit for manual transaction management
        |
        v
Execute statements belonging to the same transaction
        |
        +--> Success: COMMIT
        |
        +--> Failure: ROLLBACK (if still possible)
        |
        v
Restore connection state / transaction manager cleanup
        |
        v
Return Connection to pool
~~~

This is a reference flow, not a claim that there is only one valid way for a DBMS to begin a transaction. In JDBC, disabling auto-commit may start a transaction implicitly when the first statement executes; in SQL, `BEGIN`/`START TRANSACTION` creates an explicit boundary. What matters is that **the properties are already selected when the DBMS begins applying transaction semantics**.

### Error-prone situations

**Changing isolation after the transaction has already read data.** The first query observed data under the old level. Some DBMSs forbid changing isolation after the first query; others apply specific rules. Choose the isolation level right when opening the transaction.

**Assuming COMMIT resets the session.** COMMIT ends a transaction, while session settings can survive across many COMMITs.

**Assuming `readOnly = true` strictly blocks all writes.** In JDBC/Spring, read-only may only be a hint. If enforcement is mandatory, verify DBMS read-only enforcement and account privileges.

**Assuming each Connection represents one transaction.** One Connection can be reused for many consecutive transactions.

**Assuming identical isolation names mean identical behavior across DBMSs.** `READ COMMITTED`/`REPEATABLE READ` and MVCC/locking implementations can exhibit different practical phenomena.

**Assuming an inner transaction declaring its own isolation always applies it.** If it merely joins an outer transaction, transaction-level properties do not necessarily take new effect.

**Assuming retries are always safe after timeouts.** If a timeout occurs around `COMMIT`, the transaction outcome may be unknown to the client; you need business request IDs and proper idempotency strategies.

## 11. Observing Effective Properties

When analyzing a concurrency incident, do not look only at annotations or config commands in source code. Determine which isolation level **the actual transaction** ran under and through which session/connection.

Follow this sequence:

1. Record **when the connection was borrowed** and when the transaction started.
2. Identify **default settings** of the pool/driver/DBMS, plus any session-initialization SQL.
3. Verify whether the property-setting command ran **before the transaction's first statement**.
4. Check **the value reported by the DBMS** inside the exact transaction under inspection if the DBMS provides an appropriate query.
5. Inspect the timing of **COMMIT/ROLLBACK**, connection return, and state restoration.
6. If a proxy or read replica is involved, confirm the **actual server session** and node where the query executed.

For example, PostgreSQL supports inspecting the current isolation level with:

~~~sql
SHOW transaction_isolation;
SHOW default_transaction_isolation;
~~~

The two values can differ when the current transaction overrides the default. Inspection must run inside **the exact same session/transaction**: running the command on another connection proves nothing about the transaction under investigation.

In JDBC, you can query **getTransactionIsolation()**, yet to draw accurate conclusions about the semantics enforced during a transaction, you still need to cross-check driver/DBMS documentation and actual transaction boundaries. Configuration values logged by an application may also fail to reflect raw SQL session changes executed outside what the pool tracks.

## 12. Self-Check

**Q1.** The session defaults to READ COMMITTED. In PostgreSQL, transaction T1 sets REPEATABLE READ and COMMITs. Transaction T2 starts afterward with no override. Which isolation level does T2 use?

**Answer:** Normally T2 reverts to READ COMMITTED per the session default, because REPEATABLE READ was set specifically for T1.

**Q2.** Request A runs SQL to change the session's isolation level on a pooled connection, then COMMITs and returns the connection. Request B borrows that connection next. Is B guaranteed to get the original default?

**Answer:** No. If the session setting was not restored and the physical connection/session is reused, B can inherit A's configuration. The pool does not necessarily detect DBMS-specific SQL `SET` statements.

**Q3.** In MySQL, when does `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` placed before `START TRANSACTION` typically take effect?

**Answer:** For the session's next transaction under this syntax; it does not mean every subsequent transaction becomes SERIALIZABLE.

**Q4.** A Spring method with `@Transactional(isolation = SERIALIZABLE)` is called inside an already active `REQUIRED` transaction running at `READ COMMITTED`. Is it guaranteed to start a new `SERIALIZABLE` transaction?

**Answer:** No. Under `REQUIRED`, the call normally joins the existing transaction. To know the actual effect, examine the transaction manager and physical transaction boundaries.

**Q5.** Why shouldn't you call `setAutoCommit(true)` to reset a connection before verifying the transaction has ended?

**Answer:** Under the JDBC contract, changing auto-commit from false to true can commit an active transaction, changing data contrary to the application's intent.

**Q6.** A transaction is marked read-only with `READ COMMITTED` isolation. Are two consecutive `SELECT` queries guaranteed to return the exact same result?

**Answer:** No. Read-only does not raise isolation; commits from other transactions can alter query results depending on the DBMS and query type.

## 13. Key Takeaways for Proper Use

The relationship can be summarized as: **DBMS defaults initialize the session; the session can supply defaults for multiple transactions; Connection is the handle through which the application controls the session/transaction; and individual transactions can carry their own properties for their duration**.

To configure safely, first answer four questions: **what is being set**, **on which component**, **when does it take effect**, and **when is the value restored**. When using Spring or JDBC with a connection pool, also pay close attention to actual transaction boundaries and how the pool handles state when reusing connections.

This distinction is foundational to the transaction lifecycle: it determines how statements observe data, how concurrent transactions contend, and why a setting intended for a single request can affect subsequent requests.
