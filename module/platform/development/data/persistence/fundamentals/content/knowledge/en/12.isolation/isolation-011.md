# The Role of Snapshots and Multi-Version Concurrency Control (MVCC)

When a Java application has multiple users reading and modifying the same data, query results depend not only on **the SQL statement** but also on **when the query takes its data snapshot** and which transactions are currently running. For instance, a customer views a balance while another request is transferring funds: will the viewer see an unconfirmed balance? If re-read in the same transaction, does the number change? If two doctors request leave together, why can each see "another doctor is still on call" and both leave the system with nobody on call?

This lesson belongs to the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, where learners build the persistence foundation for Java applications: data models, queries, indexes, transactions, isolation levels, and concurrency control—thereby designing data access boundaries and tuning performance under real load. The content uses **PostgreSQL** as the primary example because its MVCC implementation is straightforward to observe. **Do not extrapolate PostgreSQL behavior directly to MySQL, Oracle, SQL Server, or every MVCC system**: isolation levels with similar names can still differ in snapshot acquisition, lock handling, and conflict checking.

## 1. What Should Learners Understand?

After this lesson, you can:

- Explain how MVCC stores and uses multiple logical versions of a record to reduce contention between readers and writers.
- Distinguish a **statement-level snapshot** from a **stable snapshot across multiple statements** within the same transaction.
- Predict the values two PostgreSQL sessions will read at **READ COMMITTED** and **REPEATABLE READ**.
- Identify the limits of snapshot isolation, especially **write skew** and business rules spanning multiple rows.
- Choose supplementary tools when MVCC is not enough: **conditional UPDATEs, constraints, row locks, optimistic version checking, or SERIALIZABLE**.
- Manage Java transaction lifecycles, avoid holding snapshots for long durations, and analyze inconsistent-read scenarios.

## 2. The Problem MVCC Solves

Imagine an accounts table with one row:

~~~text
accounts
id = 101, balance = 1 000
~~~

Two requests run concurrently:

~~~text
Time --> 

T1 (write):   BEGIN --> UPDATE balance = 900 ---------> COMMIT
T2 (read):                   SELECT balance
~~~

When T2 reads while T1 has not yet committed, the database must answer two questions:

1. **Is T2 allowed to see T1's uncommitted data?** If it sees it and T1 rolls back, T2 has used a value that never became confirmed state.
2. **Must T2 wait for T1 to finish before reading?** If every read had to lock and wait on writers, a read-heavy system would lose concurrency.

**Multi-Version Concurrency Control (MVCC)** is a way of organizing concurrency management: the database maintains information about **versions of a row** and uses visibility rules to decide which version a transaction can see. As a result, in many cases, regular read queries can read a committed version matching their snapshot while another transaction is modifying that row.

In PostgreSQL, a regular **SELECT** query (not requesting locks) does not have to wait for a transaction modifying the same row just because that row is being updated. However, **MVCC does not mean the system uses no locks**: many write operations, DDL, and explicit locking queries can still wait on each other.

## 3. Row Versions, Commits, and Snapshots

### 3.1. A Record Can Have Multiple Physical Versions

Suppose the balance is currently **1 000**. T1 updates it to **900** without committing yet. We can visualize:

~~~text
Version v1                           Version v2
balance = 1 000                      balance = 900
committed earlier                    created by T1
       |                                    |
       +--------- T2's snapshot ------------+
                  |
       T2 can still see v1
       because T1 has not committed
~~~

After T1 commits, a **new query** with an appropriate snapshot can see v2. Queries in a transaction holding an older snapshot can continue seeing v1, if the DBMS's isolation level specifies so.

The diagram above illustrates the **visibility concept**, not a mandatory storage format across all databases. PostgreSQL stores version metadata in heap tuples, including system fields such as **xmin** and **xmax**; other DBMSs may use undo logs or other structures. The fact that an old version still exists on disk does not mean every query is permitted to read it.

### 3.2. A Snapshot Is a Set of Data Visibility Rules

A **snapshot** is a consistent observation state under MVCC rules at the time it is taken. In PostgreSQL, a snapshot examines completed transaction IDs, active transactions, and related metadata to determine which versions are visible. Practically speaking:

- Changes **committed before the snapshot boundary** can be visible, per version rules.
- Changes from another transaction **not yet committed at the snapshot boundary** are not visible in a regular snapshot query, even if that other transaction commits while the query is running.
- Changes **created by the current transaction itself** can generally be read by subsequent statements within that transaction, per statement semantics and isolation level; a snapshot does not make a transaction "blind" to data it just wrote itself.
- Records targeted by **DELETE** are not necessarily physically erased immediately; versions may have to be retained while snapshots still need them.

**A snapshot is not a full table copy**, nor does it mean copying all data into memory. It is primarily metadata the DBMS uses while scanning rows and determining visibility. Thus creating a snapshot does not automatically copy millions of records.

### 3.3. Wall-Clock Timestamps Are Insufficient to Describe a Snapshot

Do not think of a snapshot simply as "all rows with a timestamp before 10:00:00." Two transactions can start in one order and commit in another; application clocks and DB clocks can also drift. **Commit order**, active transaction sets, and the DBMS's isolation rules determine visibility. Business columns like **created_at** do not replace MVCC snapshots.

## 4. Two Key Ways Snapshots Are Acquired

To understand isolation mechanisms, distinguish when a snapshot is established and whether it is reused.

| Snapshot mode | Typical behavior | Consequence for two SELECTs |
| --- | --- | --- |
| **Per statement** | Each SELECT uses a new snapshot taken when the statement begins | Later SELECT can see commits from other transactions that occurred between the two SELECTs |
| **Per transaction** | Regular snapshot reads use the same snapshot established early in the transaction | Two SELECTs usually continue seeing the same data state despite other transactions' changes |

In PostgreSQL:

- **READ COMMITTED**: each regular read statement takes a new snapshot when the statement begins.
- **REPEATABLE READ**: regular reads in the transaction share the same transaction snapshot, established when the first eligible data-accessing statement runs (not necessarily immediately at the **BEGIN** command).
- **SERIALIZABLE**: also provides a stable snapshot view, while adding detection of dangerous dependency patterns to ensure outcomes match some serial execution order of committed transactions.

An isolation level name is a contract with **a specific DBMS**. For example, PostgreSQL handles a **READ UNCOMMITTED** request as **READ COMMITTED**; that does not mean every DBMS does so. In MySQL InnoDB, **consistent read** and **locking/current read** have different rules; do not predict behavior solely because isolation levels share the name **REPEATABLE READ**.

## 5. Two-Session Experiment: READ COMMITTED

Use two independent SQL windows connected to the same PostgreSQL database. Prepare data in a test environment:

~~~sql
CREATE TABLE mvcc_accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(12, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO mvcc_accounts (id, balance) VALUES (101, 1000.00);
~~~

**Session T1** starts a transaction and reads the row:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT balance FROM mvcc_accounts WHERE id = 101;
-- 1000.00
~~~

While T1 stays open, **Session T2** runs:

~~~sql
BEGIN;
UPDATE mvcc_accounts
SET balance = 900.00
WHERE id = 101;
COMMIT;
~~~

Return to **T1**:

~~~sql
SELECT balance FROM mvcc_accounts WHERE id = 101;
-- 900.00
COMMIT;
~~~

Timeline diagram:

~~~text
T1 READ COMMITTED            T2
BEGIN
SELECT --> 1000
                             BEGIN
                             UPDATE --> 900
                             COMMIT
SELECT --> 900
COMMIT
~~~

**Why did T1 see different values?** The second SELECT took a new snapshot after T2 committed. This is an example of **non-repeatable read**: re-reading a row in the same transaction and getting a different value because another transaction confirmed a change.

Points to remember:

- T1 **did not see** T2's change while T2 was uncommitted, so the example has no dirty read.
- Each SELECT on its own reads from a consistent snapshot; **READ COMMITTED does not guarantee multiple separate SELECTs see the same point-in-time state**.
- An **UPDATE** statement at READ COMMITTED has rules for interacting with locks, waiting, and re-evaluating conditions after a lock-holding transaction finishes. Do not infer from the SELECT example that every SQL command handles snapshots in one single way.

## 6. Two-Session Experiment: REPEATABLE READ

Reset the balance to reproduce the same scenario:

~~~sql
UPDATE mvcc_accounts SET balance = 1000.00 WHERE id = 101;
~~~

**T1**:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT balance FROM mvcc_accounts WHERE id = 101;
-- 1000.00: establishes transaction snapshot
~~~

**T2**:

~~~sql
BEGIN;
UPDATE mvcc_accounts SET balance = 900.00 WHERE id = 101;
COMMIT;
~~~

Return to **T1**:

~~~sql
SELECT balance FROM mvcc_accounts WHERE id = 101;
-- 1000.00: still reads from snapshot prior to T2's commit
COMMIT;
~~~

After T1 finishes, a **new** transaction reading the table sees **900.00** (assuming no other changes).

~~~text
T1 REPEATABLE READ           T2
BEGIN
SELECT --> 1000
       snapshot S
                             UPDATE --> 900
                             COMMIT
SELECT --> 1000 (S)
COMMIT
New transaction --> 900
~~~

In PostgreSQL, **REPEATABLE READ** uses a stable snapshot for eligible reads, thereby avoiding non-repeatable reads and phantom phenomena in regular snapshot queries. However, that **is not enough to protect every business rule when two transactions both write**.

An easy-to-miss detail: **BEGIN** does not necessarily freeze the snapshot right when BEGIN is sent. In PostgreSQL, for a REPEATABLE READ transaction, the snapshot is taken when the first statement actually needing a snapshot runs. If T2 commits after T1 runs BEGIN but before T1's first SELECT, T1's first SELECT can see T2's committed data.

## 7. Snapshots and Common Anomalies

| Phenomenon | How to picture it | Does MVCC/snapshot solve it automatically? |
| --- | --- | --- |
| **Dirty read** | T1 reads a value T2 just modified without committing, then T2 rolls back | PostgreSQL's committed snapshots do not permit this read under supported levels |
| **Non-repeatable read** | T1 reads a row twice and sees a different value after T2 commits | Can occur at PostgreSQL READ COMMITTED; REPEATABLE READ prevents it in regular snapshot reads |
| **Phantom read** | T1 runs the same WHERE condition twice; the second run includes new rows from T2's commit | Possible at READ COMMITTED; PostgreSQL REPEATABLE READ avoids phantoms in regular snapshot reads |
| **Lost update** | Two processes read the same old value and overwrite each other's computed results | Must consider write style, locking, and isolation level; snapshots do not replace safe update design |
| **Write skew** | Two transactions read the same multi-row condition and write two different rows, creating a rule-violating state | Can occur in snapshot isolation; requires controlling business dependencies |
| **Serialization failure** | DB detects transactions cannot all commit while keeping outcomes equivalent to serial execution | Transaction is aborted and application must retry the entire unit of work when appropriate |

A glossary table cannot replace a specific DBMS's isolation documentation. In particular, the **SQL standard** describes basic phenomena, while PostgreSQL implements **REPEATABLE READ** more strongly than the minimum required for the level of that name.

## 8. Why a Stable Snapshot Is Not Enough: Write Skew

Consider the hospital rule: **every shift must retain at least one doctor with on_call = true**. Initially two doctors are on call together:

~~~sql
CREATE TABLE on_call_doctors (
    doctor_id BIGINT PRIMARY KEY,
    shift_id BIGINT NOT NULL,
    on_call BOOLEAN NOT NULL
);

INSERT INTO on_call_doctors (doctor_id, shift_id, on_call)
VALUES (1, 20, TRUE), (2, 20, TRUE);
~~~

Both doctors request leave at the same time. Each side's application performs:

1. Count doctors currently on call in shift 20.
2. If two or more are on call, allow the current doctor to switch to **on_call = false**.

At PostgreSQL **REPEATABLE READ**, the following schedule can occur:

| Time | T1: doctor 1 | T2: doctor 2 |
| --- | --- | --- |
| 1 | BEGIN REPEATABLE READ | BEGIN REPEATABLE READ |
| 2 | SELECT COUNT(*) = 2 | SELECT COUNT(*) = 2 |
| 3 | UPDATE doctor_id = 1 to false | UPDATE doctor_id = 2 to false |
| 4 | COMMIT succeeds | COMMIT succeeds |
| Outcome | Both leave | **Nobody left on call** |

Both transactions read the state "two doctors on call" from their own snapshots and updated **two different rows**. They do not necessarily contend on the same row lock, so both can commit under REPEATABLE READ and violate the shift-wide rule. This is **write skew**; it requires neither dirty reads nor non-repeatable reads.

You can simulate it directly:

**T1**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM on_call_doctors
WHERE shift_id = 20 AND on_call = TRUE;
-- 2

UPDATE on_call_doctors
SET on_call = FALSE
WHERE doctor_id = 1;

-- Do not COMMIT until T2 has also read and updated.
~~~

**T2**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM on_call_doctors
WHERE shift_id = 20 AND on_call = TRUE;
-- 2

UPDATE on_call_doctors
SET on_call = FALSE
WHERE doctor_id = 2;
COMMIT;
~~~

Then T1 runs **COMMIT**. Both transactions can succeed, leaving 0 doctors on call.

### Ways to Protect Cross-Row Rules

- **SERIALIZABLE in PostgreSQL**: when both transactions genuinely read the row set and update as above, Serializable Snapshot Isolation (**SSI**) can detect the dangerous dependency cycle and abort at least one transaction to guarantee serializability. The application must handle **SQLSTATE 40001** by retrying **the entire transaction**, not just the final UPDATE.
- **Lock a shared row representing the shift** before counting and deciding, such as a row in a **shifts** table using **SELECT ... FOR UPDATE**. All write paths affecting the rule must follow the same locking protocol. When writes are serialized by the shared lock, the next transaction evaluates the condition against current state. Choose isolation and locking consistently; at REPEATABLE READ, if the snapshot is already stale, you may need to abort/retry rather than expecting a lock to refresh an old snapshot.
- **Design different data constraints or storage models** to reduce the rule to an atomic operation if feasible. Never assume a single-row **CHECK** constraint can validate the count of on-call doctors across the entire table.

Core point: **a stable snapshot is a consistent view, not an automatic guarantee that every read-then-write decision will be equivalent to a serial schedule**.

## 9. PostgreSQL SERIALIZABLE and the SSI Mechanism

PostgreSQL uses **Serializable Snapshot Isolation (SSI)** at SERIALIZABLE. It lets multiple transactions keep reading via snapshots while tracking necessary dependencies to detect when a group of committed transactions would produce an outcome impossible to arrange into a valid serial order.

Conceptual diagram for the doctor rule:

~~~text
T1 reads: both A and B on call   <-- snapshot S1
T2 reads: both A and B on call   <-- snapshot S2

T1 writes A off      T2 writes B off
      |                    |
      +---- dependency ----+
                |
     SSI detects schedule cannot
     be safely serialized
                |
     one transaction may abort
     (serialization failure, 40001)
~~~

Do not think of SSI simply as "locking the entire table" or "always blocking a transaction before writing." **Serializable** does not by default run every transaction strictly sequentially; it ensures committed transactions' outcomes match some serial schedule. In exchange, **serialization failures** can arise even without direct row-lock contention. PostgreSQL can have false positives under dependency tracking, so applications need an appropriate retry strategy.

Example declaring the isolation level:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
-- Read business conditions, verify, update.
COMMIT;
~~~

On error 40001, re-run **the entire check-and-write logic** in a new transaction so decisions use a fresh snapshot. Not every error should be retried; validation errors, invalid data, or business-rule violations may need to be returned to the user.

## 10. MVCC and Locks: What Can Run in Parallel

MVCC is designed to reduce the need for readers to wait on writers, yet cannot eliminate coordination when multiple transactions modify the same data.

| PostgreSQL scenario | Typical behavior |
| --- | --- |
| Regular SELECT reads a row another transaction is UPDATing | Can read the committed version matching its snapshot without waiting for the writer to finish |
| Two transactions UPDATE the same row | May wait on a row lock; after waiting, continuation depends on isolation and UPDATE condition |
| SELECT ... FOR UPDATE on a row locked by another transaction | May wait or fail if using NOWAIT; SKIP LOCKED has its own semantics |
| DDL altering table structure during active queries | May contend on relation-level locks depending on the command |
| VACUUM reclaiming unneeded versions | Depends on old snapshots and version-retention mechanisms; not every dead version is erased immediately |

In PostgreSQL, **SELECT ... FOR UPDATE / FOR NO KEY UPDATE / FOR SHARE / FOR KEY SHARE** have different locking semantics. Pick locks only when understanding the contention conditions to prevent; overly broad locks increase wait times and deadlock potential.

### 10.1. Avoiding Lost Updates with an Atomic UPDATE

Instead of:

~~~text
SELECT quantity --> 5
in Java: newQuantity = 5 - 1
UPDATE quantity = 4
~~~

consider:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity >= 1;
~~~

Check the **updated row count** to determine whether the operation succeeded. This reduces the risk of two processes computing from a stale value when the goal is a simple change on one row. If you also need to create an order, write history, or modify multiple rows, you still need a **transaction** encompassing the entire business unit.

### 10.2. Optimistic Version Control

When a user reads a record, edits it in the UI, and saves after some time, a **version** field can be used:

~~~sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND version = :version_read_before;
~~~

If the updated row count is **0**, the record was modified or no longer exists: the application must report a conflict or reload. This is **application-layer optimistic locking**, complementing MVCC. It does not automatically enforce cross-record rules if each flow only increments a single individual record's version.

## 11. Comparison Table of Three Isolation Levels in PostgreSQL

| Aspect | READ COMMITTED | REPEATABLE READ | SERIALIZABLE |
| --- | --- | --- | --- |
| Snapshot for regular SELECTs | Fresh at each statement | One snapshot for the transaction | One snapshot for the transaction, plus serializability checks |
| Dirty read | No | No | No |
| Non-repeatable read from another commit | Possible | No in regular snapshot reads | No in regular snapshot reads |
| Phantom read across regular SELECTs | Possible | No per PostgreSQL behavior | No per serial-equivalent schedule outcomes |
| Write skew can commit | Yes | Yes | DB must prevent non-serializable schedules; may abort one transaction |
| Conflicting updates | Depends on locks and statements | Can raise error when row changed since snapshot | May wait or raise serialization failure |
| What the application must do | Design atomic UPDATEs, locks/constraints if needed | Protect multi-row rules; handle write conflicts | Implement whole-transaction retries and keep transactions short |

**This is a table for PostgreSQL**, not an implementation definition applicable verbatim to every DBMS. Choose isolation based on business invariants to protect, contention levels, retry costs, and real testing; **SERIALIZABLE is not an optimal switch for every query**.

## 12. How Do Snapshots Relate to Transaction Lifetimes?

An old row version may still be needed to serve transactions viewing through older snapshots. Consequently, MVCC needs a mechanism to **reclaim versions no longer visible**; in PostgreSQL, **VACUUM/autovacuum** plays a major role. Distinguish:

- **Current logical version**: the latest data a new transaction can see per its rules.
- **Old version still visible**: must be retained in certain cases to serve older transactions/snapshots.
- **Dead version, no longer needed**: can be cleaned up/reused by the storage manager.

A long-open transaction, especially one holding an old snapshot, can impede cleanup of versions it might still see. In PostgreSQL, besides long transactions, other factors can retain needed metadata such as replication slots or similar mechanisms; analyze DB metrics before concluding the cause.

Operational consequences can include **table/index bloat**, extra I/O and storage pressure, poor cleanup efficiency, or transaction ID management issues. Do not focus solely on how long individual SELECTs run while ignoring how long transactions stay open.

### 12.1. Long Snapshot Reads Can Cause Risk Without Writing Any Data

For example, an API opens REPEATABLE READ, reads an order list, waits on another HTTP request, and only then commits:

~~~text
BEGIN REPEATABLE READ
   |
SELECT order list
   |
Wait on external HTTP API / user / long processing
   |
COMMIT
~~~

Snapshots and associated resources can remain held throughout that duration. It is better to keep read transactions short, close connections right after fetching needed data, and process non-DB work afterward. If business requirements demand a consistent view for a long report, select an appropriate strategy for snapshots, timeouts, resources, and system load.

### 12.2. MVCC Snapshots Are Not Backups

A snapshot serving MVCC queries **is not a restorable backup**. Consistent backups, WAL/redo logs, filesystem snapshots, and point-in-time recovery have distinct purposes and mechanisms. Query snapshots also do not guarantee an application can travel back to read last week's version. Do not equate "multi-version database" with "infinite history storage."

## 13. How Can Two SELECTs Contradict Each Other in Business Terms?

Suppose an admin page needs to display **order count** and **total revenue** per tenant:

~~~sql
SELECT count(*) AS order_count
FROM orders
WHERE tenant_id = 10;

SELECT coalesce(sum(amount), 0) AS total_amount
FROM orders
WHERE tenant_id = 10;
~~~

At READ COMMITTED, between the two SELECTs another transaction can insert or delete orders and commit. Then **order_count** and **total_amount** come from **two different committed states**, even though each individual SELECT is valid.

Three ways to handle depending on requirements:

1. **Combine into a single query** when feasible, so both calculations use the same statement snapshot:

   ~~~sql
   SELECT count(*) AS order_count,
          coalesce(sum(amount), 0) AS total_amount
   FROM orders
   WHERE tenant_id = 10;
   ~~~

2. **Use a short REPEATABLE READ transaction** when multiple separate queries are needed yet a unified view is desired.
3. **Accept lag/discrepancy between metrics** if used only as a reference dashboard, and document the point-in-time semantics clearly.

Do not hold a long transaction open merely to group two SQL statements when a single clearer query can actually be written.

## 14. JDBC: Reading Multiple Statements from One Consistent Snapshot

Suppose **orders(tenant_id, amount)** holds orders whose revenue meaning is already defined; this section focuses on **two aggregations sharing the same snapshot**, rather than defining revenue-recognition rules. The snippet below uses JDBC with one connection and REPEATABLE READ mode:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderReportRepository {
    private final DataSource dataSource;

    public OrderReportRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record OrderTotals(long count, BigDecimal amount) {}

    public OrderTotals readConsistentTotals(long tenantId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Set isolation before starting a new transaction.
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_REPEATABLE_READ);
            connection.setAutoCommit(false);

            try {
                long count;
                try (PreparedStatement st = connection.prepareStatement(
                        "SELECT count(*) FROM orders WHERE tenant_id = ?")) {
                    st.setLong(1, tenantId);
                    try (ResultSet rs = st.executeQuery()) {
                        rs.next();
                        count = rs.getLong(1);
                    }
                }

                BigDecimal amount;
                try (PreparedStatement st = connection.prepareStatement(
                        """
                        SELECT coalesce(sum(amount), 0)
                        FROM orders
                        WHERE tenant_id = ?
                        """)) {
                    st.setLong(1, tenantId);
                    try (ResultSet rs = st.executeQuery()) {
                        rs.next();
                        amount = rs.getBigDecimal(1);
                    }
                }

                connection.commit();
                return new OrderTotals(count, amount);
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

**Why does this make sense?**

- Both SELECTs use **the same connection and the same transaction**.
- In PostgreSQL REPEATABLE READ, both regular SELECTs observe a stable snapshot (aside from changes made by the transaction itself, of which there are none here).
- The SQL uses **PreparedStatement**, so the tenant ID is not concatenated into the SQL string.
- Ends with **commit** even though it is a read-only transaction, explicitly closing the transaction boundary; on error, calls **rollback** and preserves the original exception.

In real applications, tenant access must be paired with **authentication/authorization**; snapshots do not restrict what rows the DB account is allowed to read. When using a pool, ensure the connection manager restores isolation and auto-commit before reuse. The connection in the example is owned and closed by the method; if a framework/transaction manager owns the connection, let that component coordinate the transaction. Never alter isolation mid-transaction without understanding driver and DBMS rules.

### 14.1. When Does a Read Transaction Need Retry?

In PostgreSQL, a **read-only** REPEATABLE READ transaction with regular SELECTs does not suffer row-update contention like a write transaction; however, infrastructure errors, timeouts, query cancellations, or other transaction policies can still cause it to fail. In SERIALIZABLE, retries may be necessary for **40001** errors, even for reads depending on dependency tracking and how the DBMS manages transactions. Do not re-execute batches of external actions (sending emails/payments) simply because the DB returned a retryable error.

## 15. Spring: Placing Isolation at the Business Boundary

If the application uses a Spring transaction manager compatible with DataSource/JPA, isolation can be declared at the service layer:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderReportService {
    private final OrderReportDao dao;

    public OrderReportService(OrderReportDao dao) {
        this.dao = dao;
    }

    @Transactional(
        isolation = Isolation.REPEATABLE_READ,
        readOnly = true
    )
    public ReportSnapshot loadReport(long tenantId) {
        long count = dao.countOrders(tenantId);
        java.math.BigDecimal total = dao.sumOrders(tenantId);
        return new ReportSnapshot(count, total);
    }
}
~~~

The example assumes **OrderReportDao** participates in Spring's transaction manager and **ReportSnapshot** is an application-defined type. The annotation takes effect only if the method is invoked through the active transaction management mechanism. With standard **Spring proxies**, internal self-calls via **this.loadReport(...)** from the same bean bypass the proxy; queries may not run inside the expected transaction.

Points to watch:

- A new isolation level typically applies when **opening a new transaction**. When a method joins an existing transaction with **REQUIRED** propagation, an isolation declaration on the inner method may not alter the parent transaction's isolation; to catch mismatches, configure the transaction manager to validate existing transaction attributes.
- **readOnly = true** is an optimization hint to the framework/driver that can change flush behavior or be enforced more strictly under certain configurations; it is **not an authorization mechanism** and does not guarantee all write statements will be rejected by the DB.
- The transaction must cover the DAOs/repositories executing SQL. Avoid opening un-enlisted connections mid-way or calling commit manually inside a DAO.
- For **async** flows, new threads, or reactive stacks, transaction contexts follow separate propagation rules. Do not assume a thread-local transaction automatically crosses every execution boundary.

## 16. MVCC, Pagination, and Cross-Request Views

An API calls **GET /orders?page=1**, then a few seconds later calls **GET /orders?page=2**. If each request runs in its own transaction, they can read **two different snapshots**. Meanwhile, new orders may be inserted or old orders deleted, causing **OFFSET/LIMIT** pagination to duplicate or skip records.

Cursor/keyset pagination with a unique ordering, such as **(created_at DESC, id DESC)**, usually reduces offset drift and improves performance:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenantId
  AND (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

In PostgreSQL, the tuple comparison example assumes **created_at, id** are non-NULL and both sort descending. **Keyset pagination does not turn multiple requests into one single snapshot**. Records can still change status, get deleted, or have sort fields updated between requests. If a report strictly requires reproducing an exact dataset, design a snapshot/export, store the ID set, version data, or build an appropriate reporting flow; avoid holding a web transaction open throughout a user's browsing session.

## 17. How to Observe and Diagnose in PostgreSQL

When suspecting queries see stale data, transactions hold snapshots too long, or multiple writers contend, inspect along these lines in an authorized environment:

~~~sql
-- View open transactions and their ages.
SELECT pid,
       state,
       xact_start,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

~~~sql
-- Check dead tuples at the level of estimated statistics.
SELECT relname, n_live_tup, n_dead_tup,
       last_autovacuum, last_vacuum
FROM pg_stat_user_tables
WHERE relname = 'mvcc_accounts';
~~~

These are examples of **reading metrics**, not commands to automatically intervene in other transactions. Visibility into other sessions may be restricted by connection role privileges. **n_dead_tup** is an estimate, not an exact inventory of every uncollected tuple.

When analyzing, cross-check:

1. **Transaction boundary:** where are BEGIN/COMMIT/ROLLBACK, which connection, are any requests leaving transactions idle for long?
2. **Actual isolation:** what did the driver, DataSource, ORM, and transaction manager configure; did the method genuinely join the transaction?
3. **When the snapshot was established:** in PostgreSQL REPEATABLE READ it is when the first statement needing a snapshot runs; other transactions may have committed before or after that milestone.
4. **Read statement type:** regular SELECT or explicit locking; are queries hitting a replica or cache?
5. **Write conflicts and errors:** are there SQLSTATE **40001**, **40P01** (deadlock), or timeouts? Distinguish write errors from snapshot visibility.
6. **Operational impact:** how do long transactions, update volume, vacuum, dead tuples, and read/write ratios affect performance?

If the application reads from a **read replica**, replication lag can also make results differ from the primary. That is a different consistency axis from intra-DB transaction snapshots; verify where queries actually execute.

## 18. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "MVCC means no locks are used." | MVCC lets many reads and writes avoid waiting on each other; writers, locking reads, and DDL still use locks |
| "BEGIN immediately snapshots every table." | A snapshot is visibility metadata, not a full-table copy; acquisition timing also depends on DBMS/isolation |
| "READ COMMITTED ensures two SELECTs in a transaction see the same state." | PostgreSQL READ COMMITTED usually uses a fresh snapshot per statement |
| "REPEATABLE READ guarantees every read-then-write decision is right." | A stable snapshot can still lead to write skew if multiple transactions modify different rows |
| "SERIALIZABLE means every transaction is locked to run one by one." | PostgreSQL SSI allows concurrency and may abort transactions when detecting non-serializable schedules |
| "A snapshot is a backup that can restore any historical version." | MVCC and backup/PITR serve different purposes |
| "Using @Transactional guarantees the same snapshot." | Still depends on isolation level, transaction manager, proxies, and DAOs actually joining the transaction |
| "Just retry the failed UPDATE when hitting 40001." | You must re-run the entire transaction, including read and business decision steps |
| "MVCC automatically stops two requests from creating duplicate orders." | Requires unique constraints, idempotency keys, or invariant-specific safeguards |

## 19. Self-Check Exercises

### Exercise 1. Two Reads Under READ COMMITTED

T1 opens a transaction and reads **balance = 1000**. T2 updates the balance to **900** and commits. T1 re-runs SELECT on the same row. With PostgreSQL READ COMMITTED, what does T1 read?

**Suggested answer:** Usually **900** because the second SELECT gets a new snapshot when it starts, after T2's commit. If T2 had not yet committed when the SELECT started, the query still would not see the uncommitted version.

### Exercise 2. Snapshot Acquisition Time

T1 sends **BEGIN ISOLATION LEVEL REPEATABLE READ** without querying any table yet. T2 modifies a row and commits. Only afterward does T1 run its first SELECT. Must T1 see the version before T2?

**Suggested answer:** No. With PostgreSQL REPEATABLE READ, the snapshot is taken when the first statement needing a snapshot runs; T2's commit happened earlier so it can be visible.

### Exercise 3. Two Doctors Leaving the Shift Together

T1 and T2 both count two doctors on call from their own snapshots. Each transaction updates a different row to off call. Why can REPEATABLE READ leave 0 doctors, and how do you fix it?

**Suggested answer:** This is **write skew**; each transaction read a condition over a set of rows yet wrote different rows. You can use SERIALIZABLE with retries or synchronize decisions via a shared lock row, plus constraint design and business testing.

### Exercise 4. Report with Two Aggregations

An endpoint runs SELECT COUNT and then SELECT SUM at READ COMMITTED; between the two SQL statements a new order is committed. Why do the count and total amount not match the same point in time?

**Suggested answer:** The two statements took two different snapshots. Combine into one SELECT or use a short REPEATABLE READ transaction if multiple SELECTs must share one view.

### Exercise 5. Read-Only Query Held Open for 30 Minutes

In PostgreSQL, a service leaves a REPEATABLE READ transaction open for a very long time even though no further SQL runs after SELECT. What can be impacted?

**Suggested answer:** The old snapshot can delay reclamation of needed old versions; the connection also stays checked out, pressuring the pool and potentially contributing to bloat. End transactions early and monitor actual metrics.

### Exercise 6. SERIALIZABLE Returns SQLSTATE 40001

An application receives a serialization failure after reading and writing data. Can it simply re-run the final UPDATE while keeping the old decision?

**Suggested answer:** No. Retry the entire transaction, including reading conditions and making a fresh decision, with bounded attempts and idempotency protection for external non-DB side effects.

## 20. Takeaways for Designing Java Persistence

**MVCC** lets a query see **an appropriate version of data** instead of forcing every read to wait for every write. **Snapshots** are the basis for choosing visible versions; **isolation levels** govern whether snapshots are re-acquired per SQL statement or maintained across a transaction and which concurrency anomalies the DB must prevent. **READ COMMITTED** suits many short tasks yet does not provide a stable view across multiple SELECTs. **REPEATABLE READ** gives a stable snapshot in PostgreSQL, yet **write skew** can still occur. **SERIALIZABLE** adds serial-schedule equivalence guarantees, in exchange for potential retries.

In real-world implementation, always design **transaction boundaries**, **business invariants**, **data constraints**, and **conflict-handling strategies** together. Keep transactions short, verify updated row counts, choose locks or atomic UPDATEs when needed, and verify behavior on the exact DBMS, driver, and transaction manager your Java application uses.
