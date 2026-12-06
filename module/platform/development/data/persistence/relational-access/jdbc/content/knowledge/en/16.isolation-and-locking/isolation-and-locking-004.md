# Distinguishing Isolation Level Names from Actual DBMS Behavior in JDBC

When programming with **JDBC**, you can call `Connection.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ)` and easily assume that every database will guarantee the exact same read behavior, lock types, and outcomes when two transactions run concurrently. In reality, **an isolation level name is a conceptual contract; the implementation mechanism and observable behavior still depend on the DBMS, version, configuration, SQL statement type, and JDBC driver**.

This lesson is part of the **Isolation and Locking** chapter and helps you interpret JDBC isolation levels accurately, distinguish the three common read phenomena from write anomalies, understand the differences between locking and *multiversion concurrency control* (MVCC), and verify behavior using two independent `Connection` instances. The examples use `DataSource`, `PreparedStatement`, `ResultSet`, and standard APIs to support choosing isolation levels for CRUD operations, transactions, and error handling.

## 1. What Is an Isolation Level and Why Is the Name Not Enough?

A transaction consists of one or more SQL statements that must be processed as a single unit of work. **Isolation** answers the question: when other transactions run concurrently, which changes is the current transaction allowed to see, and how far can the results of concurrent operations diverge?

Three layers must be distinguished:

1. **Standard names and model:** the levels `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` are associated with read phenomena permitted or prevented under the traditional SQL standard description.
2. **DBMS implementation behavior:** PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle may use locks, MVCC, snapshots, range locks, or conflict detection; some levels are promoted to a stronger level, unsupported, or carry vendor-specific semantics.
3. **Actual environment and statements:** session/database configuration, a plain `SELECT` versus `SELECT ... FOR UPDATE`, indexes, query ordering, write operations, and other transactions all affect what is observed.

For example, two DBMSs both reporting `REPEATABLE READ` may behave differently: one system holds read locks until the end of the transaction, while another reads from the same snapshot repeatedly. Both can avoid reading two different values for the same row, yet differ in **blocking**, conflict errors, and the appearance of new rows in conditional queries.

> Do not infer from an isolation level name that a specific `SELECT` always locks rows, never blocks writers, or guarantees every business rule. You must identify the DBMS, version, and query type in use.

## 2. Five Phenomena to Distinguish Before Choosing Isolation

Suppose there is a table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL
);

INSERT INTO accounts (id, balance) VALUES (1, 100.00);
```

Two transactions `T1` and `T2` are running on **two separate connections**. The following scenarios illustrate anomalies that may occur depending on the isolation level and database.

### 2.1. Dirty Read — Reading Uncommitted Data

```text
T2: BEGIN
T2: UPDATE accounts SET balance = 40 WHERE id = 1
    (not yet COMMITted)

T1: SELECT balance FROM accounts WHERE id = 1
    → sees 40 if dirty read is allowed

T2: ROLLBACK
    → committed balance remains 100
```

`T1` read the value of an **uncommitted** change that was later aborted. Under the traditional model, `READ UNCOMMITTED` may permit this case; some DBMSs use a stronger mechanism even when `READ UNCOMMITTED` is requested.

### 2.2. Non-Repeatable Read — Re-Reading a Row Produces a Different Result

```text
T1: BEGIN
T1: SELECT balance ... WHERE id = 1   → 100

T2: BEGIN
T2: UPDATE accounts SET balance = 80 WHERE id = 1
T2: COMMIT

T1: SELECT balance ... WHERE id = 1   → may be 80
T1: COMMIT
```

`T1`'s two reads target the **same record**, yet return different values. `READ COMMITTED` generally does not prevent this phenomenon; `REPEATABLE READ` must satisfy the requirement to prevent non-repeatable reads under the standard definition, though how it achieves this can vary.

### 2.3. Phantom Read — The Set of Matching Rows Changes

```sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';
```

If `T1` runs the query above and gets `5` rows, while `T2` inserts a `PENDING` order and commits, `T1`'s re-read may return `6`. This is a **phantom**: a change in the set of rows matching a **query condition**, not necessarily modifying the value of a row that was already read.

According to the commonly taught SQL phenomena table, `REPEATABLE READ` is not required to prevent phantoms; `SERIALIZABLE` must prevent execution schedules that cannot be reduced to a serial order of transactions. However, a snapshot-based `REPEATABLE READ` implementation may **not show phantoms in standard reads**.

### 2.4. Lost Update — One Update Overwrites Another

```text
Initial balance: 100

T1: SELECT balance → 100
T2: SELECT balance → 100
T1: computes 100 - 10 = 90
T2: computes 100 + 20 = 120
T1: UPDATE accounts SET balance = 90 WHERE id = 1
T1: COMMIT
T2: UPDATE accounts SET balance = 120 WHERE id = 1
T2: COMMIT (if DB allows)

Final result: 120; the subtraction of 10 was overwritten.
```

This is a **read–modify–write** problem. Depending on the update mechanism and isolation level, the DBMS may block, detect a conflict and abort one transaction, or allow the overwrite. The three classic read phenomena do not fully capture this issue.

For direct addition/subtraction on a single row, use an atomic update:

```sql
UPDATE accounts
SET balance = balance - ?
WHERE id = ? AND balance >= ?;
```

Combine with `executeUpdate()` to confirm the exact number of updated rows; if the operation spans multiple rows or tables, appropriate transaction boundaries, locks, constraints, or version checks are still necessary.

### 2.5. Write Skew — Two Transactions Modify Different Rows

Suppose each shift **must have at least one doctor on call**. Both doctors An and Binh are currently on call:

```text
T1: reads An=true, Binh=true → decides to take An off call
T2: reads An=true, Binh=true → decides to take Binh off call

T1: UPDATE doctors SET on_call = false WHERE id = An
T2: UPDATE doctors SET on_call = false WHERE id = Binh

If both COMMIT: no doctor remains on call
```

The two transactions update **two different rows**, so merely detecting write conflicts on the *same row* is insufficient. Some snapshot isolation implementations still allow this execution schedule. This is an important example showing that **repeating the same snapshot is not equivalent to full serializability**. You must verify the DBMS's `SERIALIZABLE` level, use appropriate locks/scopes to protect the business rule, or enforce constraints in the database.

## 3. The JDBC Isolation Level Table and What It Leaves Out

JDBC defines constants in `java.sql.Connection`:

| JDBC Constant | SQL Name | Dirty read | Non-repeatable read | Phantom read |
| --- | --- | --- | --- | --- |
| `TRANSACTION_READ_UNCOMMITTED` | `READ UNCOMMITTED` | Possible | Possible | Possible |
| `TRANSACTION_READ_COMMITTED` | `READ COMMITTED` | Prevented | Possible | Possible |
| `TRANSACTION_REPEATABLE_READ` | `REPEATABLE READ` | Prevented | Prevented | Possible per traditional standard model |
| `TRANSACTION_SERIALIZABLE` | `SERIALIZABLE` | Prevented | Prevented | Prevented |

**"Possible" means permitted to happen, not guaranteed to be observed.** The table describes minimum guarantees for the classic read phenomena, not an exact list of every anomaly, lock type, or error each database product returns. Specifically:

- `REPEATABLE READ` does not have a single uniform implementation across all DBMSs. Plain reads may use snapshots, whereas locking reads follow different rules.
- The table is insufficient to deduce whether **lost updates** or **write skew** will be detected.
- `SERIALIZABLE` in the theoretical sense requires results equivalent to a sequential schedule of transactions; it may be achieved via locking, conflict checking, or aborting and requiring retries. A vendor's `SERIALIZABLE` label must be checked against its documentation and actual behavior.
- `Connection.TRANSACTION_NONE` indicates no transaction support, **not a fifth isolation level** to select for transactions.

Even if a level guarantees "repeatable reads", it does not guarantee that other transactions will not wait, that deadlocks cannot occur, or that all business operations are automatically correct. **Isolation** is only one part of correctness, alongside atomicity, data constraints, SQL design, and error handling.

## 4. Locking and MVCC Can Produce Different Behavior Under the Same Name

### 4.1. Lock-Based Mechanisms

A DBMS may use **shared/read locks** and **exclusive/write locks** to coordinate access. In a lock-based `REPEATABLE READ` configuration, rows already read may hold read locks until the end of the transaction, forcing writers trying to modify them to wait. However, if the system does not lock the **value range** of the query predicate, another transaction can still insert new rows and introduce phantoms.

Range locks (*range lock*, *gap lock*, *next-key lock*) or equivalent synchronization measures may be necessary to protect conditions such as "no overlapping bookings in this time range". Specific locking techniques depend on the DBMS, indexes, SQL statements, and transaction mode.

### 4.2. MVCC and Snapshots

With *multiversion concurrency control* (MVCC), the database maintains row versions so readers can read a **consistent version** without always waiting for writers. However, you must ask:

- Is the snapshot fixed at the **start of a statement** or **for the duration of the transaction**?
- Do locking `SELECT` queries, `UPDATE` statements, and `DELETE` statements use the same view as plain `SELECT`s?
- When two transactions write concurrently, does the system make one wait, update against the latest version, or raise a conflict error?
- For invariants spanning **multiple rows**, does the system detect read–write dependencies that cause write skew?

Two systems that both use MVCC do not necessarily answer these questions the same way.

### 4.3. Snapshot Isolation Does Not Automatically Equal Serializability

Under snapshot isolation, a transaction's reads typically see a consistent snapshot. If two transactions modify the **same row**, there may be a write-conflict detection rule. However, in the two-on-call-doctors example in section 2.5, they modify **two different rows**: both can decide based on their own valid snapshot and ultimately violate the invariant.

A true `SERIALIZABLE` mechanism can detect this schedule and force at least one transaction to abort/retry. Therefore, observing "no phantoms in a few `SELECT`s" is **far too weak evidence** to conclude that the database guarantees serializability.

## 5. Typical Differences Among DBMSs

These are **illustrative guidelines** for common implementations, not invariant commitments for every version, mode, and driver. When deploying, always verify the documentation for your **actual version**.

| DBMS / Mechanism | Notable behavior compared to isolation level name |
| --- | --- |
| **PostgreSQL** | `READ UNCOMMITTED` behaves like `READ COMMITTED`. `READ COMMITTED` uses per-statement snapshots; `REPEATABLE READ` uses transaction snapshots, avoiding phantoms in plain reads yet still allowing non-serializable anomalies like write skew. `SERIALIZABLE` uses dependency tracking (SSI) and may abort a transaction with a serialization error. |
| **MySQL (InnoDB)** | Typically defaults to `REPEATABLE READ`. Plain consistent `SELECT`s generally read a snapshot established in the transaction; `SELECT ... FOR UPDATE`, writes, and locking reads follow current locking/versioning rules. Gap/next-key locking and indexes can alter phantom prevention and waiting behavior. |
| **SQL Server** | `READ COMMITTED` may use shared locks or row versioning depending on the database's `READ_COMMITTED_SNAPSHOT` setting. Lock-based `REPEATABLE READ` protects rows read but does not necessarily prevent new rows matching a condition; `SERIALIZABLE` may use range locks. `SNAPSHOT` is a SQL Server-specific level/mechanism, not JDBC's `TRANSACTION_REPEATABLE_READ` constant. |
| **Oracle Database** | `READ COMMITTED` provides statement-level read consistency; Oracle generally supports only advertised transaction levels such as `READ COMMITTED` and `SERIALIZABLE`, without implementing separate `READ UNCOMMITTED` or `REPEATABLE READ` as independent JDBC levels. `SERIALIZABLE` is based on transaction snapshots and may raise `ORA-08177` on conflict; multi-row invariants must be evaluated rather than inferred from the level name. |

### PostgreSQL: Same Name, Stronger Than the Phenomena Table

In PostgreSQL, requesting `READ UNCOMMITTED` does not cause `SELECT` to see uncommitted changes as in the dirty read model. PostgreSQL's `REPEATABLE READ` also prevents phantoms in plain `SELECT`s within the same snapshot. Nevertheless, transactions can still suffer write skew when relying solely on snapshots and updating different rows.

To obtain the serializable semantics PostgreSQL offers at `SERIALIZABLE`, the application must **catch serialization errors and retry the entire transaction from the start**; retrying only the final SQL statement may repeat a decision made from stale reads.

### InnoDB: Distinguishing Consistent Reads from Locking Reads

A plain `SELECT` under InnoDB's `REPEATABLE READ` normally reads from a snapshot. However, `SELECT ... FOR UPDATE` (when used and supported in the DBMS) is a **locking read**: it locks matching rows and follows different visibility rules than a snapshot read.

Do not test solely with two `SELECT COUNT(*)` queries and conclude that every SQL statement in the same transaction sees that exact set of rows. For example, an `UPDATE` may act on the latest state of contended rows. Gap/next-key locking can help avoid some phantoms in locking reads, but depends on indexes and query predicates.

### SQL Server: One `READ COMMITTED` Level, Multiple Read Policies

If `READ_COMMITTED_SNAPSHOT` is enabled, `READ COMMITTED` reads can use **statement-level** row versioning. Otherwise, lock-based reading is the alternative. Both configurations may be reported by JDBC as `TRANSACTION_READ_COMMITTED`, yet differ in lock waits and reader–writer contention.

SQL Server's `SNAPSHOT` is a separate setting; you cannot assume calling `setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ)` enables `SNAPSHOT`. When SQL Server-specific behavior is needed, consult the database configuration and driver/DBMS syntax.

### Oracle: Consistent Reads Do Not Mean No Conflicts

Oracle `READ COMMITTED` may return different snapshots across statements, whereas `SERIALIZABLE` provides a transaction-wide consistent view. However, developers must still handle rejected transactions, such as `ORA-08177`, and properly design multi-row invariants. Do not treat one product's `SERIALIZABLE` label as proof that every kind of business conflict is resolved automatically in the same way as another product.

## 6. What Can JDBC Tell You About Isolation?

JDBC provides methods to **request**, **read**, and **probe support for** isolation levels:

| API | Meaning | Limitations |
| --- | --- | --- |
| `connection.getTransactionIsolation()` | Returns the isolation constant reported by the connection/driver. | Does not reveal MVCC, locks, server snapshot options, or all possible anomalies. |
| `connection.setTransactionIsolation(level)` | Requests an isolation level supported by the JDBC driver. | May throw `SQLException` if unsupported; outcome when changed mid-transaction is implementation-defined. |
| `metaData.supportsTransactionIsolationLevel(level)` | Indicates whether the driver/database advertises support for a given level. | Does not replace concurrent transaction testing or checking product documentation. |
| `metaData.getDefaultTransactionIsolation()` | Returns the default isolation level reported by the driver/database. | The current connection may have been altered from the default by a pool or caller. |
| `metaData.supportsTransactions()` | Probes transaction support. | Does not guarantee every table/engine or SQL statement has identical transaction behavior. |

Self-contained example for inspecting via `DataSource`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public final class IsolationInspector {
    public static void inspect(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.println("DB: " + meta.getDatabaseProductName()
                    + " " + meta.getDatabaseProductVersion());
            System.out.println("Driver: " + meta.getDriverName()
                    + " " + meta.getDriverVersion());
            System.out.println("Transactions: " + meta.supportsTransactions());
            System.out.println("Default isolation: "
                    + isolationName(meta.getDefaultTransactionIsolation()));
            System.out.println("Current isolation: "
                    + isolationName(connection.getTransactionIsolation()));
            System.out.println("Auto-commit: " + connection.getAutoCommit());

            int[] levels = {
                    Connection.TRANSACTION_READ_UNCOMMITTED,
                    Connection.TRANSACTION_READ_COMMITTED,
                    Connection.TRANSACTION_REPEATABLE_READ,
                    Connection.TRANSACTION_SERIALIZABLE
            };

            for (int level : levels) {
                System.out.println(isolationName(level) + ": "
                        + meta.supportsTransactionIsolationLevel(level));
            }
        }
    }

    private static String isolationName(int level) {
        switch (level) {
            case Connection.TRANSACTION_NONE:
                return "NONE";
            case Connection.TRANSACTION_READ_UNCOMMITTED:
                return "READ_UNCOMMITTED";
            case Connection.TRANSACTION_READ_COMMITTED:
                return "READ_COMMITTED";
            case Connection.TRANSACTION_REPEATABLE_READ:
                return "REPEATABLE_READ";
            case Connection.TRANSACTION_SERIALIZABLE:
                return "SERIALIZABLE";
            default:
                return "Unknown JDBC isolation value: " + level;
        }
    }
}
```

A boolean from `supportsTransactionIsolationLevel()` is only an **investigative lead**. Specifically, `true` does not mean every product shares the same phenomena, locking, and conflict strategy. Some drivers map requests to a stronger level, or the reported name does not fully describe the actual session mode.

### Setting Isolation at the Right Time

When managing transactions manually, you typically need to:

1. Borrow a `Connection` from `DataSource` and know **who owns the transaction**.
2. Record original state to restore, especially `getTransactionIsolation()` and `getAutoCommit()`.
3. Request isolation **before the transaction begins and before read/write statements**; do not change it mid-way. According to JDBC, calling `setTransactionIsolation(...)` inside an active transaction has implementation-defined results.
4. Run all statements needing protection on the **same `Connection`** with `autoCommit=false`, ending with `commit()` or `rollback()`.
5. Only after the transaction finishes, restore modified attributes and call `close()` to return the connection to the pool. If rollback or state restoration fails, the connection should be treated as unsafe for reuse per pool policy.

Do not call `commit()` or change isolation yourself on a connection owned by a framework's transaction manager: transaction boundaries there must be controlled by the owner.

Here is an example **using** JDBC methods within a connection and transaction properly configured by the caller:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

// This method only executes SELECT; the caller owns the Connection and transaction.
public static long countPendingOrders(Connection connection)
        throws SQLException {
    String sql = "SELECT COUNT(*) FROM orders WHERE status = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, "PENDING");
        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new SQLException("COUNT query returned no row");
            }
            return result.getLong(1);
        }
    }
}
```

The caller can run `countPendingOrders(connection)` twice within the same transaction, interleaved with another transaction inserting a `PENDING` order and committing. If the two counts differ, a phantom has been observed. If the two counts match, that is **not yet enough to conclude** that isolation prevents all phantoms: you need to verify whether the other transaction actually inserted and committed at the right moment, or whether its statement was blocked.

## 7. Designing Experiments with Two Independent Connections

To verify behavior, use a test database, two independent connections `A` and `B` obtained from `DataSource` (or two SQL clients), and ensure both have `autoCommit=false`. Do not run two transactions on the same `Connection`: you cannot test behavior between independent transactions that way.

### Experiment A: Modifying a Value While a Transaction Is Reading

Setup:

```sql
CREATE TABLE isolation_demo (
    id BIGINT PRIMARY KEY,
    amount INTEGER NOT NULL
);

INSERT INTO isolation_demo (id, amount) VALUES (1, 100);
```

Sample execution schedule:

| Step | Connection A | Connection B |
| ---: | --- | --- |
| 1 | Set the isolation level to test **before** the transaction, then start the transaction | Idle |
| 2 | `SELECT amount FROM isolation_demo WHERE id = 1` → 100 | |
| 3 | | Start transaction; `UPDATE isolation_demo SET amount = 200 WHERE id = 1` |
| 4 | | `COMMIT` |
| 5 | Re-run the exact `SELECT` from step 2, record value or record wait/error | |
| 6 | `COMMIT` or `ROLLBACK`, close resources | |

Re-run under `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`. Record **observed values, whether B had to wait, serialization/deadlock errors**, and server configuration. If `B` is blocked, do not force step 4 to complete while ignoring the planned event order; explicitly record the blocking situation and adjust the test coordination plan.

### Experiment B: Inserting a Row Matching a Condition

```sql
CREATE TABLE isolation_orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);

INSERT INTO isolation_orders (id, status) VALUES (1, 'PENDING');
```

On connection A, count `WHERE status = 'PENDING'` inside a transaction. On B, try `INSERT INTO isolation_orders (id, status) VALUES (2, 'PENDING')` and commit. A counts again in the **same transaction**. With an isolation level using range locking, B may wait or deadlock; with some MVCC implementations, A continues seeing the old snapshot.

**Do not validate solely by a single final number.** Also record: when the snapshot was taken, SQL executed, type of `SELECT`, lock waits, `SQLState` codes, wait times, and commit/rollback outcomes.

### Experiment C: Multi-Row Invariant

Create two on-call doctor rows as in section 2.5. In two transactions, both read the count of on-call doctors and each decides to turn off the status of **two different doctors**. Record whether both transactions commit, one blocks, or an error forces a retry. This is a far more valuable test for distinguishing a **stable snapshot** from **multi-row invariant protection**.

Run experiments on the **same driver version, DBMS, and configuration** that will be used in deployment. If testing with H2 or another embedded DB, do not extrapolate results to PostgreSQL, Oracle, SQL Server, or MySQL. Isolation and locking mechanisms can differ significantly across products.

## 8. How Isolation Relates to Locking, Performance, and Error Handling

Stronger isolation levels usually increase costs **in some way**, though not always simply by holding more locks:

- Lock-based systems may increase wait times, deadlocks, and range locks.
- MVCC systems may need to retain multiple row versions, manage snapshots, and detect conflicts.
- Dependency-checking serializable mechanisms may let many transactions run concurrently yet **abort some at the end**.
- Long-running transactions increase conflict likelihood, hold resources longer, and hinder cleanup of old versions.

### When a Transaction Must Retry

If the database reports a serialization error, deadlock, or retryable conflict, the decision to retry must be based on **error codes and the driver/database contract**. Do not catch every `SQLException` and loop infinitely.

```text
Start new transaction
  → read required data
  → compute business decision
  → execute updates
  → COMMIT
      ├─ Success: done
      └─ Retryable error: ROLLBACK / release connection
                         → create new transaction
                         → re-read data and recompute
                         → retry with a limit
```

In PostgreSQL, serialization errors typically have SQLSTATE `40001`. Many DBMSs also have specific codes for deadlocks or lock timeouts; **do not assume every code is safe to retry**. A retry must cover the **entire read–decide–write** portion of the transaction. For external side effects (sending emails, calling payment gateways, publishing events), idempotency or an outbox is required; otherwise, re-running the transaction can cause duplicate effects.

### Isolation Does Not Replace Data Constraints

Suppose two users try to book the exact same seat. Beyond appropriate isolation, a `UNIQUE` constraint or resource locking design can be the decisive safeguard against creating two duplicate records. When updating a specific version of a row, optimistic locking can be used:

```sql
UPDATE documents
SET content = ?, version = version + 1
WHERE id = ? AND version = ?;
```

If `executeUpdate()` returns `0`, the data has changed or the row no longer exists; the business layer must decide whether to reload, report a conflict, or retry. Clearly distinguish **transaction-wide isolation levels** from **concurrency control mechanisms for a specific operation**.

## 9. How to Choose an Isolation Level in a JDBC Application

No single isolation level is optimal for every transaction. A practical decision checklist:

| Requirement | What to check first |
| --- | --- |
| Read and write one row with an atomic condition | Are `UPDATE ... WHERE ...` and constraints already sufficient to protect the invariant? |
| Need to re-read the same data in a report | How long does the snapshot last, is the query a consistent read or locking read, and must concurrent updates be visible? |
| Reservations, inventory allocation, preventing schedule overlaps | Are you protecting a single row key or a **conditional set of rows**? Are range locks, constraints, or serializable needed? |
| Business logic has multi-row invariants | Snapshot alone may suffer write skew; test actual conflicts and plan retries. |
| Read-heavy, continuous-write system | Measure blocking, throughput, MVCC overhead, and serialization failure frequency on realistic data. |
| Transaction spanning multiple repositories | Use the same `Connection` and a single transaction owner; keep isolation configuration and rollback logic consistent. |

Recommended process:

1. **Write down the exact invariant to protect**: "never oversell inventory", "at least one person on call", "no two bookings for the same seat".
2. **Identify the actual SQL statements**: reads, writes, predicates, indexes, and transaction scope.
3. **Confirm the DBMS and session mode**: isolation level name, when snapshots are fixed, and effects of read-only/locking reads.
4. **Run multi-connection tests**: covering success, blocking, rollback, deadlock, and retry cases.
5. **Measure then choose**: balance correctness with latency, throughput, and transaction hold costs.
6. **Document the decision**: driver/version, influential server settings, requested isolation level, and verified behavior.

When using a connection pool, restore isolation to its prior value **after the transaction has ended**. Do not change isolation mid-transaction and do not return a connection with an unfinished transaction. This is also critical when handling exceptions in CRUD and batching.

## 10. Exercises and Self-Check Questions

1. Use `IsolationInspector.inspect(...)` to print the driver, default level, and advertised supported levels. Explain why `supportsTransactionIsolationLevel(...) = true` is not enough to conclude whether phantoms can occur.
2. Using two connections A/B, run the `isolation_demo` update scenario. Compare `READ COMMITTED` with `REPEATABLE READ`. When B is blocked, record blocking rather than treating it as a non-repeatable read.
3. Run the scenario counting `isolation_orders` twice. If the count does not change, list at least **three different reasons**: a fixed transaction snapshot, B has not committed yet, or B is waiting on a lock.
4. Test the two-on-call-doctors scenario; explain why observing no non-repeatable reads does not prove that a multi-row invariant is protected.
5. Force a version conflict on `UPDATE ... WHERE version = ?`. Check `executeUpdate() == 0` and describe the application's error-reporting or retry strategy.
6. Briefly record your DBMS's actual isolation behavior in the test environment: `SELECT` type, relevant settings, SQLSTATE codes observed, and differences from the JDBC table.

**Key Takeaway:** `Connection.TRANSACTION_READ_COMMITTED`, `TRANSACTION_REPEATABLE_READ`, or `TRANSACTION_SERIALIZABLE` are JDBC interface names, not complete descriptions of locks, snapshots, and execution schedules. To guarantee business correctness, you must understand **the phenomena to prevent**, **how the DBMS implements them**, **the current configuration**, and **the actual SQL**. Always verify with concurrent transactions, record blocking/errors, and prepare an appropriate retry mechanism.
