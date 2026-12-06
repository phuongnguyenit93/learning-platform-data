# REPEATABLE READ Level and DBMS-Specific Guarantee Limits

Within a transaction, an application may need to read the same data multiple times. For example, a Java service reads an account balance, performs several business checks, and then re-reads the balance to write a report. If another transaction updates the account between the two reads, will the application see the old or the new value? The answer depends on the **transaction isolation level** and **how the DBMS implements that level**.

**REPEATABLE READ** is named after its core guarantee: once a transaction reads a row, changes made by other transactions must not cause that transaction to read the same row with a different value within the same transaction scope. Yet the isolation level name **is not a promise that every repeated query always sees the exact same set of rows, that every operation reads from a single snapshot, or that every business rule is safe from concurrency**.

This lesson belongs to the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners will connect REPEATABLE READ guarantees to Java persistence design: transaction boundaries, concurrency control, conflict handling, connections, and performance. Examples clearly distinguish between the SQL standard, PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle to avoid relying wrongly on an isolation level's name alone.

## 1. Learning Objectives

After this lesson, you can:

1. Explain *non-repeatable read*, *phantom read*, *snapshot*, and *write skew* using a two-transaction execution schedule.
2. State the minimum guarantees of REPEATABLE READ and why REPEATABLE READ must not be equated with SERIALIZABLE.
3. Distinguish PostgreSQL's snapshot/MVCC mechanism, InnoDB's consistent read vs. locking read, SQL Server's long-lived locks, and the isolation levels actually supported in Oracle.
4. Construct two-session transaction examples to observe repeatable values, new rows matching a filter, and write conflicts.
5. Choose transaction scopes in JDBC or Java frameworks, handling errors and retries at the proper boundaries.
6. Evaluate the trade-offs between required consistency and execution resources when transactions run long.

## 2. Read Phenomena When Multiple Transactions Run Concurrently

Imagine an `accounts` table with row `id = 1`, `balance = 100`. Transaction T1 reads the account to compute a report; concurrently T2 updates the balance.

### 2.1. Non-Repeatable Read: Re-reading the Same Row Yields a Different Value

~~~text
Time        T1 (report reader)          T2 (updater)
---------   ------------------------    --------------------------
t1          BEGIN
t2          SELECT balance -> 100
t3                                      BEGIN
t4                                      UPDATE balance = 150
t5                                      COMMIT
t6          SELECT balance -> 150
t7          COMMIT
~~~

This is a *non-repeatable read*: same row and same condition, yet T1 receives two different values because T2 wrote and committed. Under REPEATABLE READ's standard guarantee, this case **must not occur** for changes made by other transactions.

**Note:** If **T1 itself** executes an `UPDATE` between the two reads, T1 can see the change it created. "Repeatable" does not mean a transaction is forbidden from seeing its own writes.

### 2.2. Phantom Read: A New Row Appears in the Result Set

Suppose there is a query counting pending orders:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';
~~~

Execution schedule:

~~~text
Time        T1                              T2
---------   -----------------------------   --------------------------
t1          BEGIN
t2          COUNT(PENDING) -> 3
t3                                          BEGIN
t4                                          INSERT order PENDING
t5                                          COMMIT
t6          COUNT(PENDING) -> 4
t7          COMMIT
~~~

No existing row necessarily changed value. The set of rows matching the condition gained a **phantom**. Under the SQL standard's phenomenon classification, REPEATABLE READ **can allow phantoms**, whereas SERIALIZABLE must exclude outcomes not equivalent to a serial execution schedule.

In practice, some DBMSs prevent phantoms in regular reads at REPEATABLE READ thanks to transaction snapshots. Therefore, do not infer "REPEATABLE READ always has phantoms" or "REPEATABLE READ always forbids phantoms" for all DBMSs.

### 2.3. Write Skew: Each Transaction Updates a Different Row, Breaking a Rule Together

There is a shift with two doctors A and B; the business rule is **every shift must always have at least one person on call**.

~~~text
Initial state:
A: on_call = true
B: on_call = true

T1                              T2
-----------------------------   -----------------------------
Reads: 2 doctors on call        Reads: 2 doctors on call
Sets A off call (UPDATE row A)  Sets B off call (UPDATE row B)
COMMIT                          COMMIT

Final state if both succeed:
A = false; B = false  -> rule violated.
~~~

Each transaction updates only **one distinct row**, so a direct write conflict on the same row may not occur. Both decide based on snapshots showing the other person is still on call. This is *write skew*, an anomaly permitted under some snapshot isolation / REPEATABLE READ implementations.

**This cannot be fixed merely by "re-reading the same row produces the same value."** Guaranteeing repeatable read values is insufficient to protect a constraint depending on multiple rows. Concurrent operations must be redesigned or use an appropriate isolation level/locking mechanism.

## 3. What Does REPEATABLE READ Guarantee Under the SQL Classification?

Isolation levels describe outcomes a program can observe during concurrent transactions. The table below is the **conceptual framework of the SQL standard** based on common phenomenon classifications, not benchmark results of a specific DBMS.

| Phenomenon caused by another transaction | READ COMMITTED | REPEATABLE READ | SERIALIZABLE |
|---|---|---|---|
| Dirty read: reading uncommitted data | Not allowed | Not allowed | Not allowed |
| Non-repeatable read: same row changes value | Possible | Not allowed | Not allowed |
| Phantom read: matching row set changes | Possible | Possible | Not allowed |
| Schedule not equivalent to any serial schedule | Possible | Possible | Not allowed |

In the table, "Possible" means **permitted to occur**, not that the database is required to produce that phenomenon. An implementation stronger than an isolation level's minimum requirements can prevent additional anomalies.

To distinguish accurately:

- **Repeatable read** as an SQL level name focuses on re-reading previously read rows, without by default protecting every search condition or multi-row rule.
- **Snapshot isolation (SI)** is a mechanism/semantic model where a transaction usually observes a consistent snapshot of committed data, with write-conflict handling. SI can prevent many observable phantom cases yet still allow *write skew*; the term SI itself is not synonymous with SERIALIZABLE.
- **Serializable** requires committed transactions' outcomes to be equivalent to some valid serial execution order. Implementations may use locks, conflict checks, MVCC, or a combination.

You cannot determine the full guarantees from the JDBC constant `TRANSACTION_REPEATABLE_READ` alone. You must know the DBMS, version, storage engine, and even **the type of read/write statement**.

## 4. PostgreSQL: REPEATABLE READ Uses a Transaction-Consistent Snapshot

In PostgreSQL, REPEATABLE READ has snapshot isolation semantics close to the SI concept. Regular `SELECT` statements within a transaction read the same snapshot established at **the first statement needing a snapshot**, not merely when `BEGIN` is typed. The transaction also sees changes made by itself.

This yields two important consequences:

1. A row updated and committed by another transaction after the snapshot was established still appears with its **old version** in T1's next regular `SELECT`.
2. New rows inserted and committed by another transaction after the snapshot **do not appear** in T1's repeated queries. Thus PostgreSQL REPEATABLE READ prevents both non-repeatable reads and observable phantom reads from other transactions' changes.

PostgreSQL still distinguishes REPEATABLE READ from SERIALIZABLE: **write skew and other serialization anomalies can still occur** at REPEATABLE READ.

### 4.1. Two-Session PostgreSQL Experiment

Prepare on a test database:

~~~sql
CREATE TABLE account_balances (
    account_id BIGINT PRIMARY KEY,
    balance    INTEGER NOT NULL
);

INSERT INTO account_balances (account_id, balance)
VALUES (1, 100);
~~~

Open two independent connections (Session A and Session B). Run in this order:

**Session A — step 1:**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM account_balances
WHERE account_id = 1;
-- 100: A's snapshot is established
~~~

**Session B — after A's step 1:**

~~~sql
BEGIN;

UPDATE account_balances
SET balance = 150
WHERE account_id = 1;

COMMIT;
~~~

**Session A — step 2:**

~~~sql
SELECT balance
FROM account_balances
WHERE account_id = 1;
-- Still 100 in transaction A.

COMMIT;

-- A new transaction sees the committed value:
SELECT balance
FROM account_balances
WHERE account_id = 1;
-- 150 (assuming no other writes)
~~~

This guarantee is useful when a report needs to read multiple tables or run multiple queries against the same data snapshot. However, **a consistent snapshot does not automatically protect all check-then-write rules**.

### 4.2. Update Conflict on the Same Row

Repeat the schedule above, except after B commits, have A (still at REPEATABLE READ holding the old snapshot) try updating the same row:

~~~sql
UPDATE account_balances
SET balance = 175
WHERE account_id = 1;
~~~

PostgreSQL can reject the operation with an error:

~~~text
ERROR: could not serialize access due to concurrent update
SQLSTATE: 40001
~~~

In PostgreSQL REPEATABLE READ, updating a row already modified by a concurrent transaction after one's snapshot can trigger a **serialization failure**, instead of silently overwriting based on the old version. After the error, the transaction must roll back; if the business wants to retry, it must **re-run the entire transaction** with a fresh snapshot.

Do not confuse this *same-row* conflict detection with full serializability guarantees: two transactions updating **two different rows** while depending on each other via read data can still produce *write skew*.

### 4.3. When Is SERIALIZABLE Needed in PostgreSQL?

If a transaction checks the condition "at least one person remains on call" and then updates its own row, two competing transactions can both commit at REPEATABLE READ, violating the rule. PostgreSQL `SERIALIZABLE` uses dependency checking to rule out non-serializable schedules; one of the transactions may be aborted with SQLSTATE `40001`.

The application must handle retrying from the beginning and **re-checking the business condition** in the fresh run. SERIALIZABLE does not make conflict errors impossible; it replaces certain wrong outcomes with rejected transactions that can be retried.

## 5. MySQL/InnoDB: REPEATABLE READ and the Difference Between Two Read Modes

In MySQL with the **InnoDB** engine, REPEATABLE READ is the default isolation level in common configurations. However, you cannot say every `SELECT`, `UPDATE`, and `SELECT ... FOR UPDATE` uses the exact same snapshot.

### 5.1. Consistent Nonlocking Read

For regular `SELECT`s, InnoDB uses MVCC to perform a *consistent read*. At REPEATABLE READ, the snapshot used for consistent reads is typically established on **the first consistent read of the transaction**. Subsequent consistent reads in the same transaction continue seeing that snapshot, plus the transaction's own changes.

~~~sql
-- Session A, MySQL/InnoDB
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT balance FROM account_balances WHERE account_id = 1;
-- For example returns 100.

-- Session B updates balance=150, COMMIT.

SELECT balance FROM account_balances WHERE account_id = 1;
-- Session A can still see 100 via consistent read.

COMMIT;
~~~

For regular `SELECT`s, new rows inserted by other transactions after the snapshot also do not automatically appear, so many phantoms are avoided in read results.

### 5.2. Locking Reads and Write Statements Read Current State

`SELECT ... FOR UPDATE`, `SELECT ... FOR SHARE` (in supporting versions), and write statements are unlike regular consistent reads. They generally need to see the current state of matching data and acquire locks.

~~~sql
-- Session A holds an old snapshot after a regular SELECT.
SELECT balance
FROM account_balances
WHERE account_id = 1
FOR UPDATE;
-- Can see the newer committed value (e.g., 150),
-- after waiting for / acquiring the necessary lock.
~~~

Thus, **mixing consistent reads with locking/current reads within the same transaction can yield inconsistent views of data versions**. This is not a reason to omit locks when business logic modifies data; it is a reason to understand the mechanism before designing a "read, check, write" sequence.

InnoDB uses **record locks**, **gap locks**, and **next-key locks** in many locking-query scenarios at REPEATABLE READ. When locking a range via an index, next-key locks can prevent other transactions from inserting new rows into the protected interval, helping prevent phantoms for range-locking operations. Details depend on conditions, indexes, statement types, and query optimization; for instance, an exact lookup on a unique key may only need a record lock rather than a gap lock.

**Conclusion for InnoDB:** consistent read queries are repeatable per snapshot; locking or write queries have different visibility and locking rules. An application must be designed around the SQL statements actually executed, not merely the name REPEATABLE READ.

### 5.3. Notes on InnoDB Snapshots and Performance

A reading transaction holding a snapshot for a long time can force version history in the undo log to be retained longer, increasing maintenance and resource pressure. Transactions holding locks for a long time can increase lock waits, deadlocks, and latency of other operations. Setting REPEATABLE READ for every operation across a long HTTP request is not automatically an appropriate approach.

## 6. SQL Server: Lock-Based REPEATABLE READ—Phantoms Can Still Appear

In SQL Server under **lock-based REPEATABLE READ**, rows that are read are protected by **shared locks** held until the end of the transaction. Another transaction cannot arbitrarily update or delete rows on which T1 holds a shared lock in a way that creates a non-repeatable read.

However, REPEATABLE READ **does not automatically use key-range locks to protect all condition intervals**. Another transaction can insert a new row matching the search condition; T1 re-reads the condition and sees an extra row—meaning *phantom reads* are still permitted.

Conceptual example:

~~~sql
-- SQL Server, Session A
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRANSACTION;

SELECT COUNT(*) AS pending_count
FROM dbo.orders
WHERE status = 'PENDING';

-- Session B inserts another PENDING row and COMMITs
-- (if the operation is not blocked by other locks).

SELECT COUNT(*) AS pending_count
FROM dbo.orders
WHERE status = 'PENDING';
-- Can increase: phantoms are not forbidden by REPEATABLE READ.

COMMIT TRANSACTION;
~~~

Actual outcomes and lock waits depend on indexes, scan plans, row counts, lock granularity, and contention; the example illustrates the **possibility** of phantoms, not a deterministic prediction for every run.

To control phantoms using range locking in SQL Server, consider `SERIALIZABLE`. If snapshot semantics are needed, SQL Server has a separate `SNAPSHOT` level, which must be enabled on the database. The `READ_COMMITTED_SNAPSHOT` option changes how **READ COMMITTED** is implemented; it does not turn REPEATABLE READ into snapshot isolation.

A practical consequence of lock-based REPEATABLE READ is that a long transaction can **block writers** on read rows and increase lock waits/deadlocks. Thus isolation level choices are directly tied to transaction duration and service throughput.

## 7. Oracle: No Isolation Level Named REPEATABLE READ

Oracle Database does not provide a `REPEATABLE READ` isolation level as a separate named option. The main commonly used choices are:

- **READ COMMITTED**: statement-level consistent reads; two consecutive `SELECT`s in the same transaction can observe different results when a commit happens in between.
- **SERIALIZABLE**: uses a transaction-level consistent snapshot and Oracle's conflict-resolution rules; certain scenarios can fail with `ORA-08177: can't serialize access for this transaction`.
- **READ ONLY**: read-only transaction with a consistent snapshot throughout the transaction, suitable for some multi-step reports.

Do not try sending `SET TRANSACTION ISOLATION LEVEL REPEATABLE READ` to Oracle as if every DBMS accepts the same syntax and provides the same guarantees. Also do not assume the name **SERIALIZABLE** in Oracle shares every execution characteristic and conflict-handling detail with PostgreSQL; consult documentation and test the exact version and scenario.

For Java applications supporting multiple DBMSs, setting `Connection.TRANSACTION_REPEATABLE_READ` may not be supported by the driver/DBMS. Check support via JDBC metadata, choose an isolation policy matching business requirements, and test in practice.

## 8. Cross-DBMS Comparison Table

| Environment / Level name | Typical read mechanism | Re-reading same row after T2 commits | Phantom when T2 inserts a new row | Risks to remember |
|---|---|---|---|---|
| SQL Standard — REPEATABLE READ (minimum) | Does not prescribe execution algorithm | Must not change due to T2 | Possible | Does not guarantee serial schedule equivalence |
| PostgreSQL — REPEATABLE READ | Transaction snapshot via MVCC | Regular `SELECT` still sees old version | Regular `SELECT` does not see new rows after snapshot | Write skew; updating same row can fail with `40001` |
| MySQL/InnoDB — REPEATABLE READ | Snapshot for consistent reads; locks for locking/current reads | `SELECT` is typically stable; locking read can see newer | Consistent read avoids many phantoms; locking read depends on range locks | Mixing read types; gap locks, deadlocks, write skew depending on schedule |
| SQL Server — REPEATABLE READ | Shared locks held until end of transaction | Writers on read rows usually have to wait | Possible | Write blocking, deadlocks; needs SERIALIZABLE if range protection is required |
| Oracle Database | **No separate REPEATABLE READ level** | Depends on choosing READ COMMITTED, SERIALIZABLE, or READ ONLY | Depends on chosen level | Cannot map isolation level names mechanically |

Two reminders when reading this table:

1. "Not seeing phantoms" via snapshot `SELECT` **does not mean** every filter-then-write operation is safe from business anomalies.
2. **Locking** state can change across statement types on the same engine. Optimizations such as indexes, scan plans, and transaction start times also influence actual lock paths.

## 9. Hands-On Write Skew in PostgreSQL

The following experiment demonstrates a schedule with **no non-repeatable reads and no phantoms on regular reads**, yet it still corrupts an application constraint. Run only in a test environment.

### 9.1. Create Data

~~~sql
CREATE TABLE on_call_roster (
    shift_id  INTEGER NOT NULL,
    doctor_id INTEGER NOT NULL,
    on_call   BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);

INSERT INTO on_call_roster (shift_id, doctor_id, on_call)
VALUES (7, 101, TRUE),
       (7, 102, TRUE);
~~~

Business rule: shift `shift_id = 7` must have at least one doctor with `on_call = TRUE`. This is a **cross-row** constraint, not expressible with `NOT NULL` or `CHECK` on a single individual row.

### 9.2. Run Two Interleaved Sessions

**Session A:**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS doctors_on_call
FROM on_call_roster
WHERE shift_id = 7 AND on_call = TRUE;
-- 2
~~~

**Session B (must read before A commits):**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS doctors_on_call
FROM on_call_roster
WHERE shift_id = 7 AND on_call = TRUE;
-- 2
~~~

**Session A continues:**

~~~sql
-- A believes doctor 102 is still on call:
UPDATE on_call_roster
SET on_call = FALSE
WHERE shift_id = 7 AND doctor_id = 101;

COMMIT;
~~~

**Session B continues:**

~~~sql
-- B still believes doctor 101 is on call according to B's snapshot:
UPDATE on_call_roster
SET on_call = FALSE
WHERE shift_id = 7 AND doctor_id = 102;

COMMIT;
~~~

**Final check in a new transaction:**

~~~sql
SELECT COUNT(*) AS doctors_on_call
FROM on_call_roster
WHERE shift_id = 7 AND on_call = TRUE;
-- Can be 0: both COMMITs succeeded in PostgreSQL REPEATABLE READ.
~~~

The two transactions wrote to **two different rows**; REPEATABLE READ does not automatically detect the business dependency "each side may only leave if the other remains on call."

If you retry from the initial data using `BEGIN ISOLATION LEVEL SERIALIZABLE` in both PostgreSQL sessions, the DBMS will protect the serializability of this schedule; one transaction can receive `40001` and must retry. On retry, the application must **re-check the number of doctors still on call before allowing leave**.

### 9.3. Resolution Approaches

- **Serializable + whole-transaction retry:** if cross-row rules must hold and the DBMS provides suitable guarantees, this is a clear option. Business checks must be re-executed on retry.
- **Lock a shared protective row:** store a record representing the shift, and require all shift-change operations to execute `SELECT ... FOR UPDATE` on that same row before checking/editing the roster. All update paths must follow the same locking protocol.
- **Redesign writes/constraints:** model a single source of truth for the person in charge of the shift, or use an appropriate synchronization mechanism so a violating state cannot easily be committed. A simple per-row `CHECK` constraint cannot control the total count of rows remaining on call.

Do not apply a PostgreSQL locking SQL snippet verbatim to SQL Server or Oracle without verifying syntax and locking mechanics.

## 10. Designing Transaction Boundaries in Java

The isolation level belongs to **the transaction on a database connection**, not to an entity object or standalone repository method. If a business operation requires two reads to share a snapshot, they must execute **within the same transaction** (and using the DBMS's right read type).

### 10.1. JDBC: Set Isolation Before Executing Business Logic

Example using JDBC and `DataSource` to read two metrics within one transaction. The first query establishes the read context; the second query stays inside the same transaction.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountSnapshotService {
    private final DataSource dataSource;

    public AccountSnapshotService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long[] readTwice(long accountId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            int previousIsolation = connection.getTransactionIsolation();
            boolean previousAutoCommit = connection.getAutoCommit();

            try {
                connection.setTransactionIsolation(
                    Connection.TRANSACTION_REPEATABLE_READ);
                connection.setAutoCommit(false);

                long first = readBalance(connection, accountId);
                // Other queries of the same business operation can run here.
                long second = readBalance(connection, accountId);

                connection.commit();
                return new long[] {first, second};
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                // Restore configuration before returning the connection to the pool.
                try {
                    connection.setAutoCommit(previousAutoCommit);
                } finally {
                    connection.setTransactionIsolation(previousIsolation);
                }
            }
        }
    }

    private static long readBalance(Connection connection, long accountId)
            throws SQLException {
        String sql = """
            SELECT balance
            FROM account_balances
            WHERE account_id = ?
            """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, accountId);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("Account not found: " + accountId);
                }
                return rows.getLong("balance");
            }
        }
    }
}
~~~

The snippet assumes the driver supports `TRANSACTION_REPEATABLE_READ` and table `account_balances` exists. It illustrates transaction boundaries and returning connections to the pool; in real applications, the transaction manager or connection pool may have its own rules for restoring connection properties and handling rollback/cleanup failures.

Notes:

- Call `setTransactionIsolation(...)` before business statements, per driver and DBMS requirements. Do not change isolation mid-transaction.
- `setAutoCommit(false)` allows multiple SQL statements to share a transaction; if each runs with separate autocommit, two reads belong to two different transactions.
- Call `commit()` or `rollback()` to release the transaction promptly. Use `try-with-resources` to release JDBC resources.
- If using a connection pool, ensure session settings are restored per pool policy. Do not let isolation levels "leak" to the next request.
- For read-only queries, returning the same number in PostgreSQL REPEATABLE READ reflects the snapshot. Do not generalize that to InnoDB locking reads or every other implementation.

### 10.2. Java Frameworks and Transaction Boundaries

With Spring, for example:

~~~java
@Transactional(
    isolation = Isolation.REPEATABLE_READ,
    readOnly = true
)
public AccountReport createReport(long accountId) {
    var header = repository.readHeader(accountId);
    var items = repository.readItems(accountId);
    return new AccountReport(header, items);
}
~~~

`@Transactional` must be processed through the appropriate transaction manager. Internal self-calls bypassing the proxy in common Spring configurations may not open a new transaction as expected. Furthermore, `readOnly = true` is typically a *hint*/option for the framework and driver, **not a guarantee that every write statement will be blocked** in all DBMSs.

For transactions that write, the boundary should encompass **reading conditions, business decision-making, and writing**. Do not read conditions in one transaction and write in another if concurrency guarantees depend on the just-read value.

### 10.3. Serialization Failure, Deadlock, and Retry

A transaction can fail due to contention, even when isolation is raised to protect correctness.

- PostgreSQL can report SQLSTATE `40001` when it cannot serialize or resolve an update conflict at relevant levels; deadlocks typically carry code `40P01`.
- MySQL/InnoDB can report deadlock or lock conflict errors with its own codes. SQLSTATE and retry policies must match the specific driver, version, and error type.
- SQL Server has deadlock victim errors such as code `1205`; handle according to the DBMS/driver error code.

**Retry principle:** you must restart **the entire transaction**, fetch fresh data/snapshots, and re-evaluate business conditions. Do not retry only the final `UPDATE` inside a failed transaction.

Pseudocode example:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    try:
        BEGIN transaction with required isolation
        READ current business state
        VALIDATE invariants
        WRITE changes
        COMMIT
        return success
    catch recognized retryable concurrency error:
        ROLLBACK if transaction is still active
        if final attempt: return/error
        back off briefly; restart all steps on a new transaction
~~~

Limit retry counts, use appropriate backoff, and monitor retry metrics. Do not keep hard-to-reverse external side effects such as sending emails or calling payment APIs inside a transaction that automatically repeats. For work that must emit events, consider an outbox design or idempotency mechanism so final results are not duplicated.

## 11. Guarantee Boundaries and Operational Costs

REPEATABLE READ is not free, especially if transactions hold resources too long:

| Scenario | Considerations |
|---|---|
| Multi-`SELECT` report needing one snapshot | PostgreSQL transaction snapshots or InnoDB consistent reads can help; SQL Server uses a different strategy if snapshots are needed |
| Transaction reads and then updates the same row | PostgreSQL can raise `40001` on conflicting updates; lock-based engines can wait/deadlock |
| Checking sum/count then writing multiple rows | REPEATABLE READ may not preserve cross-row invariants; consider write skew/phantoms |
| Very long read transaction in PostgreSQL | Long snapshots can impede cleanup of old row versions, increasing storage pressure |
| Very long read transaction in InnoDB | Undo history must be retained longer; locks from locking reads can cause waits |
| Very long read transaction in SQL Server REPEATABLE READ | Shared locks held long slow down write transactions and raise deadlock risk |
| Large connection pool, long transactions | Many connections remain occupied, increasing wait times and reducing throughput |

A transaction that "reads consistently" can still read **stale data** relative to when it finishes. That is the nature of a snapshot: maintaining a stable viewpoint, not promising to immediately see commits happening elsewhere.

**No isolation level solves all application problems on its own.** Even SERIALIZABLE needs properly bounded transactions, business checks in the right places, and proper error handling. Managing lock ordering, timeouts, transaction duration, pools, indexes, and query plans still determines whether the system runs stably under load.

## 12. Process for Choosing REPEATABLE READ in a Java Project

When a team proposes raising isolation from READ COMMITTED to REPEATABLE READ, clarify:

1. **Phenomenon to prevent:** same row changing value on re-read, result set changing, or contested multi-row constraint checks?
2. **SQL statement types:** regular `SELECT`s only, or also `SELECT ... FOR UPDATE`, `UPDATE`, `DELETE`, range/conditional operations?
3. **DBMS and engine:** PostgreSQL, InnoDB, SQL Server, or Oracle? What are the actual guarantees of this level on the running version?
4. **Transaction duration:** how many SQL statements, how long, and are there HTTP/API waits or heavy CPU work while holding the transaction?
5. **Conflict handling:** are deadlocks/serialization failures handled, are entire transactions retried, and are external side effects kept idempotent?
6. **Verification:** has a two-session experiment been run with the exact concurrent schedule and representative data/conditions?

If the goal is simply fetching one row by key and safely updating a quantity, an **atomic conditional UPDATE** can be simpler than holding a long transaction:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-001'
  AND available > 0;
~~~

The application checks the affected row count to know whether stock deduction succeeded. The correctness of the specific rule still depends on data constraints and how the DBMS executes writes. This example illustrates placing the check and write into **one statement** when possible, rather than reading values into Java and updating blindly.

For versioned updates, optimistic locking can be used:

~~~sql
UPDATE products
SET price = ?, version = version + 1
WHERE id = ?
  AND version = ?;
~~~

If the updated row count is 0, the value has changed or the row does not exist; the application must reload data or report a conflict. This is a complementary concurrency control mechanism, not a replacement for all isolation requirements and cross-row constraints.

## 13. Self-Check Questions

**Question 1.** T1 in PostgreSQL REPEATABLE READ reads `balance = 100`. T2 updates to `150` and commits. T1 merely re-runs `SELECT balance`. What does T1 see?

*Hint:* T1 continues seeing `100` via the old snapshot; a new transaction after T1 ends will see `150` if no other writes occur.

**Question 2.** The same schedule in lock-based SQL Server REPEATABLE READ. Can T2 update the row T1 read and commit immediately?

*Hint:* Normally no; the shared lock T1 holds on the read row forces T2 to wait or hit conflict resolution per the locking schedule.

**Question 3.** T1 in PostgreSQL REPEATABLE READ runs `COUNT(*) WHERE status = 'PENDING'` twice. T2 inserts a PENDING row after the snapshot and commits. Is there an observable phantom in T1?

*Hint:* T1's regular `SELECT`s see the same snapshot so they do not see the new row from T2. That does not prove safety against write skew.

**Question 4.** In InnoDB, why can `SELECT balance` and `SELECT balance FOR UPDATE` within the same transaction return two different values after another transaction commits?

*Hint:* One is a consistent read from a snapshot; the other is a locking/current read against the current state and locking mechanism.

**Question 5.** Two doctors both read "two doctors currently on call", then each updates a different row to off call. Is the guarantee "re-reading the same row does not change" enough to prevent both from going off call?

*Hint:* No. That is write skew; use protection for cross-row rules such as Serializable with retry or shared locking under a consistent protocol.

**Question 6.** A Java application hits SQLSTATE `40001` after reading and computing inside a transaction. Can it simply re-call the final `UPDATE` statement?

*Hint:* No. You must roll back and retry the entire transaction logic with fresh data; retries must be bounded and side effects handled for idempotency.

## 14. Takeaways

**REPEATABLE READ protects re-reads of data, but its practical limits must be understood per DBMS.** PostgreSQL typically uses a consistent transaction snapshot and prevents phantoms on regular `SELECT`s, yet still permits write skew. MySQL/InnoDB clearly distinguishes consistent reads from locking/current reads and uses range-style locks in many situations. SQL Server REPEATABLE READ relies on locks held on read rows, can permit phantoms, and can cause write waits. Oracle has no separate isolation level by that name.

In Java persistence, correctness comes from **SQL patterns, transaction boundaries, engine-accurate isolation choices, and contention handling**, not merely from a JDBC constant. Verify two-session schedules, protect multi-row business invariants with appropriate mechanisms, keep transactions short, and be ready to retry entire transactions when the DBMS detects conflicts.
