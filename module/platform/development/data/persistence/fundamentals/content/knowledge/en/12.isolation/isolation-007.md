# READ UNCOMMITTED Level and the Risk of Reading Uncommitted Data

## 1. What Problem Does READ UNCOMMITTED Address and What Does It Trade Off?

In a multi-user application, one transaction may be modifying data without having decided to **COMMIT** or **ROLLBACK**. Another transaction reading during that window faces a question: **is it allowed to observe the first transaction's temporary changes?**

**READ UNCOMMITTED** is the weakest of SQL's four traditional isolation levels. This level **allows** the **dirty read** phenomenon: a transaction reads a value written by another transaction that has not yet committed. If the writing transaction rolls back, the value just read never became confirmed data state.

For example, a clerk performing a transfer updates a balance from 1,000 to 300, but the transfer transaction has not yet completed. If another person's approval screen reads 300 and rejects a new request, the decision was based on a value that may never be committed.

This lesson is in the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. When designing persistence boundaries for Java, learners need to determine which data is permitted to be read, anticipate concurrency bugs, choose an appropriate isolation level, and verify the actual behavior of the DBMS and JDBC driver.

> **Main point:** READ UNCOMMITTED describes a **requested isolation guarantee**. It is not a promise that every DBMS allows reading uncommitted data. Some systems enforce a stronger level even when the application requests READ UNCOMMITTED.

## 2. Commit, Rollback, and Data in Temporary State

A transaction typically follows this lifecycle:

```mermaid
flowchart LR
    A["BEGIN"] --> B["Read / update data"]
    B --> C{"Success?"}
    C -->|Yes| D["COMMIT"]
    C -->|No| E["ROLLBACK"]
    D --> F["Confirmed state"]
    E --> G["Discard transaction changes"]
```

- **COMMIT:** ends the transaction successfully; changes are published according to the storage engine's transaction mechanism.
- **ROLLBACK:** discards the transaction's own uncommitted changes. Uncommitted data may come from an in-progress step, a step that will fail, or a canceled request.
- **Other running transactions:** under an isolation level strong enough to prevent dirty reads, a reading transaction must not pick up those uncommitted values; enforcement may involve waiting on a lock, reading a committed version, or another mechanism.

Distinguish **uncommitted data** from **committed but stale data**. An asynchronously lagging read replica may return a previously committed version: that is a *staleness* issue, not necessarily a dirty read. Conversely, a dirty read can happen on the very same node when reading an in-flight update.

## 3. Dirty Read: Example Progression with Rollback

Suppose account `A001` has a committed balance of **1,000,000 VND**. Transaction T1 begins recording a 700,000 VND debit, while transaction T2 reads the balance to make a decision.

| Time | Transaction T1 (writer) | Transaction T2 (reader at READ UNCOMMITTED) | Committed value |
| --- | --- | --- | ---: |
| T0 | Not started | Not started | 1,000,000 |
| T1 | `BEGIN`; updates balance to **300,000**, uncommitted | — | 1,000,000 |
| T2 | Still open | `SELECT balance`, may see **300,000** | 1,000,000 |
| T3 | Hits error; executes `ROLLBACK` | T2 has already used the value 300,000 | 1,000,000 |
| T4 | Ended | Re-reading may show **1,000,000** | 1,000,000 |

```mermaid
sequenceDiagram
    participant T1 as T1 - writing transaction
    participant DB as Database
    participant T2 as T2 - reading transaction
    T1->>DB: BEGIN; UPDATE balance = 300000
    Note over DB: Change not yet COMMITted
    T2->>DB: SELECT balance (READ UNCOMMITTED)
    DB-->>T2: May return 300000
    T2->>T2: Makes decision based on 300000
    T1->>DB: ROLLBACK
    Note over DB: Committed version remains 1000000
    T2->>DB: SELECT balance again
    DB-->>T2: 1000000
```

**The core bug** is not a syntax error in the query. T2 observed T1's temporary state and could trigger business effects outside the transaction (rejecting a payment, sending an alert, updating a dashboard, triggering a workflow). T1 rolling back cannot automatically "recall" emails, decisions, or requests sent by T2.

Not every transaction at READ UNCOMMITTED causes a dirty read. The phenomenon only appears when there is an uncommitted write, an appropriate interleaved schedule, and a DBMS that genuinely permits reading that value.

## 4. SQL Example Run Across Two Sessions

The following commands use **Microsoft SQL Server** syntax to illustrate a DBMS that supports dirty reads under READ UNCOMMITTED. Run in a test environment; open two separate connections to the same database. Do not use a real balance table.

Initialize data and commit:

```sql
CREATE TABLE dbo.DemoAccount (
    account_id VARCHAR(20) PRIMARY KEY,
    balance BIGINT NOT NULL
);

INSERT INTO dbo.DemoAccount (account_id, balance)
VALUES ('A001', 1000000);
-- Run setup before starting the two sessions.
```

**Session 1 — write without committing:**

```sql
BEGIN TRANSACTION;

UPDATE dbo.DemoAccount
SET balance = 300000
WHERE account_id = 'A001';

-- Keep transaction open so Session 2 can read.
-- After Session 2 has read, run:
ROLLBACK TRANSACTION;
```

**Session 2 — run between Session 1's UPDATE and ROLLBACK:**

```sql
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
BEGIN TRANSACTION;

SELECT balance
FROM dbo.DemoAccount
WHERE account_id = 'A001';

COMMIT TRANSACTION;
```

On an appropriate SQL Server configuration, Session 2's `SELECT` **can return 300000** even though T1 has not committed. After running `ROLLBACK` in Session 1, a fresh read of committed data will see **1000000**.

For comparison, repeat the schedule above with Session 2 requesting `READ COMMITTED`:

```sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN TRANSACTION;

SELECT balance
FROM dbo.DemoAccount
WHERE account_id = 'A001';

COMMIT TRANSACTION;
```

In SQL Server, under traditional lock-based reads, this read statement normally has to **wait** for T1 to finish to avoid dirty reads. If the database has `READ_COMMITTED_SNAPSHOT` enabled, the read at READ COMMITTED can fetch **a committed version** without waiting on the write lock in the same way. Both execution modes differ, yet both aim to avoid reading uncommitted changes.

**Execution order note:** the Session 1 block is written continuously for readability, but you must pause after `UPDATE`, run Session 2, and only then execute `ROLLBACK`. Running all of Session 1 first leaves no window to observe the dirty read.

## 5. Comparing Traditional SQL Isolation Levels

Isolation levels can be described by **allowed phenomena** under SQL classification. This represents a minimum guarantee view; individual DBMSs may provide stronger guarantees or have distinct implementation details.

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
| --- | --- | --- | --- |
| **READ UNCOMMITTED** | Possible | Possible | Possible |
| **READ COMMITTED** | Not allowed | Possible | Possible |
| **REPEATABLE READ** | Not allowed | Not allowed under standard classification | Possible under standard classification |
| **SERIALIZABLE** | Not allowed | Not allowed | Not allowed |

The distinct concepts:

- **Dirty read:** reading an **uncommitted** value written by another transaction; the writing transaction may later roll back.
- **Non-repeatable read:** reading the same record twice when another transaction **commits** a modification in between, producing different results.
- **Phantom read:** re-running a query with a filter condition and seeing the count/set of matching records change because another transaction **committed** inserts, deletes, or updates affecting matching rows.

An example of a dirty read is seeing T1's balance of 300,000 *before commit*. If T1 already committed changing the balance to 300,000 and T2 re-reads within the same transaction and sees a different result from before, that is a non-repeatable read, **not a dirty read**.

**Note:** the table describes isolation levels using classical SQL phenomena and does not cover all anomalies such as **write skew** or differences between snapshot isolation and serializability. For example, PostgreSQL's snapshot-based `REPEATABLE READ` also prevents phantoms under its implementation semantics; that does not make every `REPEATABLE READ` configuration across DBMSs equivalent.

## 6. Why Is READ UNCOMMITTED Dangerous in Business Operations?

### 6.1. Decisions Based on Data That Vanishes After Rollback

An order approval service checks `available = 0` while a sales transaction temporarily decremented stock, only for the sales transaction to roll back due to a payment failure. The approval service rejected a new order even though the item was never actually sold.

Similar situations occur with reward points, spending limits, wallet balances, seat allocations, or access permissions. **Read speed** does not offset business cost when a decision cannot be revoked.

### 6.2. Reports and Aggregations May Not Reflect a Valid State

A report summing total revenue while a transaction is modifying multiple rows can observe partial temporary changes. In certain engines/scan mechanisms, reading without appropriate locking can also cause missing or duplicate rows when data pages move during a scan. Therefore, "just for reporting, slight inaccuracy is fine" does not automatically make READ UNCOMMITTED safe.

If a report requires a unified snapshot across multiple queries, **READ COMMITTED may also be insufficient**; you must determine the DBMS's snapshot mechanism, isolation level, and transaction scope.

### 6.3. Cascading Effects Across Systems

A service reads an uncommitted value and uses the result to call another API, emit an event, or populate a cache. T1 rolls back, yet external systems retain the consequences of the temporary data. Wrapping the read in a JDBC transaction does not automatically roll back effects outside the database.

### 6.4. It Can Mask Concurrency Design Bugs

READ UNCOMMITTED does not solve **lost updates**, does not protect non-negative quantity invariants, does not replace locks, and does not guarantee write transactions serialize. Seeing data earlier may merely change the failure mode. If an operation requires checking a condition and then writing, design **an atomic check and update** on the authoritative source.

## 7. Is READ UNCOMMITTED the Same as NOLOCK?

In SQL Server, the `WITH (NOLOCK)` hint on a table generally requests behavior equivalent to `READUNCOMMITTED` for data reads from that table:

```sql
SELECT order_id, amount
FROM dbo.Orders WITH (NOLOCK)
WHERE status = 'PENDING';
```

This means the query **accepts the risk of dirty reads**, and depending on circumstances may encounter missing rows, duplicate rows, or errors when scanning concurrently with data movement operations.

The name "NOLOCK" is quite misleading:

- It **does not mean** the query never acquires any locks. For example, SQL Server can still acquire schema stability locks (Sch-S) during query compilation/execution and be blocked by certain schema changes.
- It is **not synonymous** with a read-only transaction or read-only permissions.
- It **does not guarantee** a consistent snapshot or the latest data.
- It is **not standard SQL syntax** for PostgreSQL, MySQL, or all other DBMSs.

In read–write contention scenarios, investigate **READ COMMITTED with row versioning** or **SNAPSHOT isolation** if the DBMS supports them and the system fits. These options can reduce lock blocking without accepting dirty reads; in exchange, they carry data-version management costs and their own concurrency rules.

## 8. Not Every DBMS Implements READ UNCOMMITTED the Same Way

This is mandatory to verify when building multi-DBMS persistence or Java applications using JDBC.

| DBMS | When requesting READ UNCOMMITTED | What to verify |
| --- | --- | --- |
| **PostgreSQL** | Accepted syntactically, but operates as **READ COMMITTED** | PostgreSQL does not produce dirty reads at this level; each statement may use a different committed snapshot |
| **SQL Server** | Can read uncommitted data, similar to the `READUNCOMMITTED`/`NOLOCK` hints where applicable | Row versioning mode, schema locks, data scan behavior, and concurrent transactions |
| **MySQL InnoDB** | Dirty reads can occur in matching situations | Actual connection isolation, query type, engine version, and concurrency testing |

In PostgreSQL, running:

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
SELECT balance FROM accounts WHERE account_id = 'A001';
COMMIT;
```

**does not prove** the system allows dirty reads, because PostgreSQL executes this level as READ COMMITTED. If you build the exact two-transaction scenario above on PostgreSQL, a normal read will not pick up another transaction's uncommitted value. Do not treat that behavior as a driver bug: it is the DBMS choosing a guarantee stronger than the requested minimum.

On other DBMSs, knowing the isolation level name alone is not enough. Identify the **storage engine, version, statement type, snapshot mode, and connection configuration**, then test in a real environment.

## 9. Configuring Isolation Levels via JDBC

JDBC defines the constant `Connection.TRANSACTION_READ_UNCOMMITTED`. An application can request this level for a connection before starting a transaction:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class BalanceReader {
    private final DataSource dataSource;

    public BalanceReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // Illustrates configuration only; do not use this level to verify balances.
    public long readAtWeakestIsolation(String accountId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_UNCOMMITTED);
            connection.setAutoCommit(false);

            try (PreparedStatement statement = connection.prepareStatement(
                    "SELECT balance FROM accounts WHERE account_id = ?")) {
                statement.setString(1, accountId);
                long balance;

                try (ResultSet result = statement.executeQuery()) {
                    if (!result.next()) {
                        throw new SQLException("Account not found: " + accountId);
                    }
                    balance = result.getLong(1);
                }

                connection.commit();
                return balance;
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
}
```

The snippet shows **how to request** the isolation level; it does not prove the DBMS actually permits dirty reads. Keep in mind:

1. Set `setTransactionIsolation(...)` **before** the transaction starts. Changing isolation mid-transaction has semantics and restrictions depending on the driver/DBMS.
2. `Connection.getMetaData().supportsTransactionIsolationLevel(...)` and `getTransactionIsolation()` help check reported capability and configuration, but **do not replace semantic testing**. PostgreSQL may report the level as supported yet behave as READ COMMITTED.
3. Do not assume a connection pool always restores the prior isolation when a connection is returned. Verify pool/transaction manager configuration so weak isolation does not leak to other requests.
4. `setReadOnly(true)` signals read intent to the driver/DBMS; it **does not prevent dirty reads** and does not automatically raise the isolation level.
5. If the system does not support the requested level, handle or configure according to the DBMS contract; **never silently assume the requirement is met**.

### With Spring

Spring allows declaring:

```java
@Transactional(
    readOnly = true,
    isolation = Isolation.READ_UNCOMMITTED
)
public AccountView loadAccount(String id) {
    return repository.loadAccount(id);
}
```

This is a **transaction configuration request**, not a guarantee that every DBMS will perform dirty reads. For the annotation to take effect as expected, the method must participate in the corresponding transaction manager; internal self-calls bypassing the proxy in some common Spring setups can skip interception. Existing outer transactions can also cause the new isolation setting not to apply if the method simply joins that transaction.

For business flows involving money, inventory, permissions, or critical events, avoid choosing READ UNCOMMITTED just to "speed things up" without quantifying risks and testing alternatives.

## 10. Choosing a Solution When the Real Goal Is Reducing Read Blocking

Teams sometimes pick READ UNCOMMITTED because queries are slow or blocked by write transactions. However, reducing blocking has better paths:

| Goal | Option to evaluate | What to measure or confirm |
| --- | --- | --- |
| Read committed data with fewer lock waits | READ COMMITTED with row versioning (if supported) | Snapshot read capability, version store cost, latency |
| Multiple queries must share the same state | Snapshot/REPEATABLE READ per DBMS | Snapshot scope, transaction duration, write conflicts |
| Protect invariants under concurrent writes | Constraints, conditional updates, locks, or SERIALIZABLE | Contention rate, retries, deadlocks, correctness |
| Large-scale reporting | Replicas, materialized views, summary tables, or separate pipelines | Sync lag, data cutoff point, and result quality |
| Very slow SELECT queries | Indexes, efficient queries, pagination, timeouts | Execution plan, I/O, locks, rows scanned |
| Only approximate state needed | Committed summary counters, time-stamped data | Clearly defined error tolerance; avoid relying on temporary uncommitted values |

**READ COMMITTED** prevents dirty reads under its isolation contract, yet **does not** automatically guarantee multiple queries share a snapshot, read-your-writes across a lagging replica, or correctness of "read condition then write" logic. For each requirement, clarify the exact kind of consistency needed instead of raising or lowering isolation by intuition.

## 11. Testing Dirty Reads in a Repeatable Way

A useful test must deliberately create an **uncommitted window**. Running all SQL sequentially and checking results is not enough to prove an isolation level.

**Test scenario:**

1. Initialize account `A001` with balance 1,000,000 and commit.
2. Using connection T1, `BEGIN` and update balance to 300,000, without committing.
3. Using a separate connection T2, set the isolation level under investigation and read the same row.
4. Record the value T2 sees, wait duration, and T1's state.
5. Have T1 `ROLLBACK`, then re-read with a new transaction at READ COMMITTED.
6. Repeat across target isolation levels and DBMSs; compare outcomes with documentation for the exact version running.

To automate, use two connections and synchronization primitives (e.g., `CountDownLatch` in Java) so T2 executes `SELECT` **after T1's UPDATE and before T1's ROLLBACK**. Set reasonable timeouts for the case where READ COMMITTED must wait for T1; do not let tests hang indefinitely. Do not use the same connection for both transactions because that will not test visibility of *another transaction's* writes.

**Expectations:**

- If the DBMS allows dirty reads, T2 **may** see 300,000 while T1 is uncommitted; after rollback, confirmed state remains 1,000,000.
- If the DBMS blocks dirty reads via locking, T2 may wait for T1 to finish and then read 1,000,000.
- If the DBMS uses snapshots of committed data, T2 may read 1,000,000 immediately without waiting on write locks in the same way.
- If a READ UNCOMMITTED request is upgraded to READ COMMITTED by the DBMS, failing to reproduce a dirty read is **not** a test failure; record the actual guarantee accurately.

Do not use a single failure to observe a dirty read to conclude absolutely that the system forbids it; it still depends on execution schedule, query form, and configuration. When asserting a business guarantee, rely on the storage engine's documentation combined with testing the right scenario.

## 12. Practice Scenarios

**Scenario 1.** A transaction updates inventory from 5 down to 0, then rolls back due to a payment failure. Another page reads `available = 0` before the rollback and displays "out of stock." What type of anomaly is this?

**Scenario 2.** Two reads from the same transaction return `balance = 1,000,000` and `balance = 300,000` respectively. Between the two reads, the writing transaction **committed** the change. Is there enough evidence to conclude a dirty read?

**Scenario 3.** A JDBC application requests `TRANSACTION_READ_UNCOMMITTED` on PostgreSQL, yet tests never see uncommitted transaction data. Should you try to "fix" the driver to produce dirty reads?

**Scenario 4.** A SQL Server reporting query is blocked by write locks. The team proposes adding `NOLOCK` to all tables because "reports do not need 100% accuracy." What questions should be asked before accepting?

**Suggested answers:**

1. Dirty read: the page read an uncommitted change, and that data eventually rolled back.
2. No. This may be a non-repeatable read caused by **committed** data changing; you need the timing of each read and commit.
3. No. PostgreSQL executes READ UNCOMMITTED as READ COMMITTED; you must follow the DBMS's actual guarantee.
4. You need to know whether the report affects business decisions, whether it can tolerate uncommitted values or missing/duplicate rows, where the waits originate, and whether read committed snapshot, query tuning, or a replica can meet the need without dirty reads.

## Conclusion

**READ UNCOMMITTED** permits a transaction to observe **uncommitted** changes from another transaction. When the writing transaction rolls back, the prior read can become a **dirty read** and trigger bad decisions or hard-to-reverse cascading effects. Actual behavior depends on the DBMS: SQL Server and some InnoDB configurations can exhibit dirty reads, while PostgreSQL treats this request as READ COMMITTED.

When implementing persistence in Java, state business requirements clearly, choose isolation levels according to the anomalies to prevent, check JDBC/Spring configurations, and test with two interleaved transactions. **Reducing lock waits** is a performance goal; **reading only committed data** is a correctness requirement. The two goals must be designed and evaluated separately.
