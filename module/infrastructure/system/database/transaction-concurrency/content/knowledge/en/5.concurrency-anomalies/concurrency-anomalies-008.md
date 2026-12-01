# Reading Aggregate Results While Transactions Shift Data

An aggregate query typically reads multiple rows to compute a number or report: total balance, total inventory, total revenue, order count, or completion rate. When multiple concurrent transactions move data between rows, the aggregated result can reflect a state **that never existed simultaneously in the database**.

For example, account A has 600 and account B has 400. A transaction transfers 100 from A to B. The total amount should always be 1,000. Yet if a reporting query reads A before the transfer and reads B after the transfer, it can compute 600 + 500 = 1,100. That number is not the total at any real point in time; it combines two different snapshots of the data.

This phenomenon is commonly called **read skew** or **inconsistent analysis** in the context of reading multiple related data items while another transaction is updating them. Understanding the phenomenon helps select appropriate isolation levels, snapshots, and report organization.

## 1. An Aggregate Query Can Read Across Multiple Points in Time

Suppose two account rows have initial data:

| Account | Initial Balance |
| --- | ---: |
| A | 600 |
| B | 400 |
| **Total** | **1,000** |

Transaction T1 transfers 100 from A to B:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 'B';

COMMIT;
~~~

Reporting transaction T2 runs two reads:

~~~sql
SELECT balance
FROM accounts
WHERE account_id = 'A';

SELECT balance
FROM accounts
WHERE account_id = 'B';
~~~

If T2 reads A before T1 transfers the money, then T1 commits, and then T2 reads B, it can observe:

| Step | Operation | T2 Sees |
| --- | --- | ---: |
| 1 | T2 reads A before T1 updates | A = 600 |
| 2 | T1 transfers 100 and COMMITs | A = 500, B = 500 |
| 3 | T2 reads B after T1 commits | B = 500 |
| 4 | T2 sums the two read results | 600 + 500 = **1,100** |

At every committed point in time, the actual total is 1,000:

- Before T1: A = 600, B = 400.
- After T1: A = 500, B = 500.

The total 1,100 only appears because T2 **read A in the old state and B in the new state**. This is the essence of read skew: each individual read may be valid under the isolation level, yet the set of read results does not describe a single consistent state.

## 2. Execution Schedule Illustrating Read Skew

Using notation:

- r2(A): T2 reads balance A.
- r2(B): T2 reads balance B.
- w1(A), w1(B): T1 writes new balances.
- c1: T1 commits successfully.

A schedule that can produce read skew:

~~~text
T2: r2(A = 600) --------------------- r2(B = 500)
T1:            w1(A = 500) w1(B = 500) c1
~~~

Specific order:

~~~text
S = r2(A)  w1(A)  w1(B)  c1  r2(B)
~~~

Under `READ COMMITTED`, if each `SELECT` gets its own snapshot, this schedule can be permitted: the read of A sees data before T1's commit, while the read of B sees data after commit. There is no dirty read; T2 did not read uncommitted data. The problem is that T2 **lacks a unified snapshot for the entire calculation**.

~~~mermaid
sequenceDiagram
    participant T2 as T2 - Report
    participant DB as Database
    participant T1 as T1 - Transfer

    T2->>DB: SELECT A
    DB-->>T2: A = 600 (before transfer)
    T1->>DB: UPDATE A = 500
    T1->>DB: UPDATE B = 500
    T1->>DB: COMMIT
    T2->>DB: SELECT B
    DB-->>T2: B = 500 (after transfer)
    Note over T2: Combined sum = 1,100<br/>never existed at any committed instant
~~~

**Dirty reads are not required for read skew to occur.** T2 reads only committed values, yet those values come from two different points in time.

## 3. Read Skew Differs from Dirty Read and Non-Repeatable Read

Read anomalies are related but not identical.

| Phenomenon | Description | Example |
| --- | --- | --- |
| **Dirty read** | Reading an uncommitted change of another transaction | T2 reads A = 500 while T1 wrote 500 without committing; T1 later rolls back |
| **Non-repeatable read** | The same row is read twice in a transaction and yields different values because another transaction committed in between | T2 reads A = 600, T1 commits A = 500, T2 re-reads A = 500 |
| **Read skew / inconsistent analysis** | A calculation reads multiple rows or data parts at different versions, creating an inconsistent combination | T2 reads A = 600 before transfer and B = 500 after transfer, totaling 1,100 |
| **Phantom read** | The same query predicate is re-executed and the matching row set changes because another transaction inserted/deleted/updated the predicate | T2 counts orders with status='PAID', T1 changes one order's status, T2 recounts and gets a different count |
| **Lost update** | One update overwrites another update's result based on stale data | Two transactions both read stock 10 and write uncoordinated new values |

Read skew usually involves multiple rows, multiple queries, or multiple parts of an aggregation. A non-repeatable read can involve just a single row. One transaction can encounter both forms depending on how the application reads.

### Read Skew Is Not Wrong Aggregation Caused by Bad Input Data

Suppose two rows are updated by independent business operations; their sum may genuinely change over time. A report reading rows at different times is not necessarily wrong in every application. The problem emerges when the business logic requires the result to represent **a consistent state at a single point in time**, such as preserving total money across two accounts.

Therefore, identify which business invariants the report must preserve. The DBMS cannot automatically infer every logical relationship across rows.

## 4. Example: Total Inventory When Stock Moves Between Warehouses

A management system has two warehouses:

| Warehouse | Initial Quantity |
| --- | ---: |
| Warehouse A | 80 |
| Warehouse B | 20 |
| **Total** | **100** |

T1 transfers 10 units from Warehouse A to Warehouse B:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 10
WHERE warehouse_id = 'A' AND sku = 'P-01';

UPDATE inventory
SET quantity = quantity + 10
WHERE warehouse_id = 'B' AND sku = 'P-01';

COMMIT;
~~~

T2 runs a total inventory report by querying the two warehouses separately:

~~~sql
SELECT quantity
FROM inventory
WHERE warehouse_id = 'A' AND sku = 'P-01';

SELECT quantity
FROM inventory
WHERE warehouse_id = 'B' AND sku = 'P-01';
~~~

If T2 reads Warehouse A before the transfer, receiving 80; then T1 commits the warehouse transfer; and T2 reads Warehouse B after the transfer, receiving 30. The report calculates a total of 110 while the committed total was always 100.

~~~text
Before transaction: A = 80, B = 20, total = 100

T2 reads A = 80
T1 transfers 10: A = 70, B = 30, COMMIT
T2 reads B = 30

T2 report: 80 + 30 = 110
True post-commit state: 70 + 30 = 100
~~~

If the report uses a single `SELECT SUM(quantity) ...` statement, the outcome depends on the DBMS's snapshot mechanism and isolation level. In many MVCC systems, a read statement under `READ COMMITTED` uses one consistent snapshot as of the start of that statement, so that single statement's aggregated result does not mix versions from commits occurring mid-scan. However, if the application splits the report into multiple statements, each getting a different snapshot, read skew can still appear.

## 5. Why Can READ COMMITTED Allow Read Skew?

`READ COMMITTED` normally guarantees each statement reads only committed data. However, in many DBMSs implementing `READ COMMITTED` via per-statement snapshots, **two different `SELECT` statements in the same transaction can see two different snapshots**.

~~~text
Transaction T2 (READ COMMITTED)

SELECT A;  -- snapshot S1, before T1 commits
           -- reads A = 600

                 T1 commits A/B transfer

SELECT B;  -- snapshot S2, after T1 commits
           -- reads B = 500
~~~

Neither statement reads dirty data. Yet T2 does not necessarily hold a fixed snapshot across the whole transaction.

Avoid overgeneralizing: how snapshots, read locks, and `READ COMMITTED` behave varies by DBMS. Some systems implement this level using locking and may yield different schedules. To know which schedules a specific DBMS can produce read skew on, consult its documentation and isolation semantics.

### One SELECT or Multiple SELECTs?

~~~sql
-- Single aggregate statement:
SELECT SUM(balance)
FROM accounts
WHERE account_id IN ('A', 'B');
~~~

~~~sql
-- Two independent statements:
SELECT balance FROM accounts WHERE account_id = 'A';
SELECT balance FROM accounts WHERE account_id = 'B';
~~~

In a DBMS using a consistent snapshot per statement, the first query can compute over a single snapshot. The second and third queries can start at two different instants and see different data.

However, **one SQL statement does not mean one snapshot under the exact same definition in every DBMS and every engine**. Verify the semantics of the DBMS in use, especially when queries invoke functions, read external data, use linked servers, or combine multiple sources.

## 6. Using a Stable Snapshot for the Entire Report

A common solution is ensuring all queries in the report see the same **transaction snapshot**. With DBMSs supporting snapshot isolation or repeatable snapshots, T2 can read A and B from the same data state.

With PostgreSQL, a `REPEATABLE READ` transaction uses the same snapshot for normal read statements within the transaction:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT balance
FROM accounts
WHERE account_id = 'A';

SELECT balance
FROM accounts
WHERE account_id = 'B';

COMMIT;
~~~

If the snapshot is taken before T1 commits, both queries see the pre-transfer state: A = 600, B = 400. Total is 1,000. If the snapshot is taken after T1 commits, both see the new state: A = 500, B = 500. Either way, the report uses one consistent snapshot.

~~~mermaid
sequenceDiagram
    participant T2 as T2 - Report
    participant DB as PostgreSQL
    participant T1 as T1 - Transfer

    T2->>DB: BEGIN REPEATABLE READ
    T2->>DB: SELECT A (snapshot S)
    DB-->>T2: A = 600
    T1->>DB: Transfer A/B and COMMIT
    T2->>DB: SELECT B (still snapshot S)
    DB-->>T2: B = 400
    Note over T2: Total = 1,000 on snapshot S
    T2->>DB: COMMIT
~~~

When the snapshot is actually established depends on the DBMS and when the transaction runs its first query or begins according to specific rules. The example above assumes T2 took its snapshot before T1 committed. If the snapshot was created after commit, T2 would see both A = 500 and B = 500.

### What Does Repeatable Read Mean Here?

In PostgreSQL's snapshot model, `REPEATABLE READ` prevents read statements within the same transaction from switching snapshots mid-transaction. PostgreSQL also has its own update/conflict handling rules. Do not assume `REPEATABLE READ` in every DBMS provides the exact same set of guarantees.

For instance, one DBMS's `REPEATABLE READ` may primarily refer to locking and re-reading rows, while another uses MVCC snapshots. Phantoms and write skew must be analyzed according to specific semantics.

## 7. SERIALIZABLE and Stronger Consistency Requirements

If a report is read-only, a stable snapshot transaction usually satisfies consistent-read requirements. Yet when a transaction **reads data to decide whether to perform updates**, a stable snapshot alone may not suffice to maintain every business invariant against concurrent transactions.

Example rule: in an on-call group, at least one staff member must always be on call. Initially Alice and Binh are both on call. Two concurrent transactions read both statuses and each takes one person off call:

~~~text
T1 reads Alice=ON, Binh=ON
T2 reads Alice=ON, Binh=ON

T1 sets Alice=OFF
T2 sets Binh=OFF

T1 COMMIT
T2 COMMIT
~~~

The final result is Alice=OFF and Binh=OFF, violating the rule. Because the two transactions modify different rows, they may not directly conflict on writes. This is a classic example of **write skew** in systems that allow this schedule under snapshot isolation.

Read skew and write skew are not the same:

- **Read skew:** a single transaction reads parts of data across inconsistent snapshots.
- **Write skew:** transactions use consistent reads yet update different parts, causing the overall invariant to be violated.

`SERIALIZABLE` aims to guarantee schedules equivalent to serial execution, per the DBMS's mechanism. The system may block, wait, or abort a transaction when detecting an invalid concurrent schedule; the application must be ready to retry transactions receiving serialization errors when safe to do so.

With PostgreSQL:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Read rows and execute business logic.
-- Subsequent write operations are subject to serializability checks.

COMMIT;
~~~

PostgreSQL uses Serializable Snapshot Isolation (SSI) to detect certain dangerous dependency cycles; the application may receive a serialization error and need to retry the entire transaction appropriately. This is an implementation characteristic of PostgreSQL, not a description of a universal `SERIALIZABLE` algorithm across all DBMSs.

## 8. Options for Handling Read Skew

There is no single optimal choice for every application. The decision depends on whether the report must be exact at one point in time, how frequently data is updated, and the cost of holding snapshots or locks.

| Approach | Idea | Suitable When | Trade-offs |
| --- | --- | --- | --- |
| **Single aggregate query** | DBMS performs aggregation in one statement | Calculation can be expressed in SQL and DBMS provides suitable statement snapshots | Query may be complex; must verify semantics |
| **REPEATABLE READ / snapshot transaction** | Multiple `SELECT`s share one transaction snapshot | Multi-query report needs the same state | Long snapshots can retain old versions, impacting cleanup and resources |
| **SERIALIZABLE** | Requires results equivalent to a serial schedule | Read-then-decide-write logic must preserve invariants | May increase contention, waits, or serialization errors; requires retries |
| **Explicit locking** | Locks relevant rows or ranges during calculation | Data and lock scope are well-defined and concurrent updates must be blocked | May reduce concurrency, increase deadlocks; covering full scope is critical |
| **Pre-built snapshot / summary table** | Pre-computes and publishes a consistent result set | Large reports tolerating controlled update lag | Requires refresh, freshness, and recovery processes |
| **Single query on a replica or analytics store** | Reads from a dedicated reporting source | Heavy reporting workload tolerating lag | Replica may lag; need to understand data sync timing |

### Choose a Single Statement When Possible

If a report is a sum, count, or statistic writable as a single SQL statement, that is usually the simplest way for the DBMS to apply one statement-level snapshot scope per the active isolation semantics:

~~~sql
SELECT
    SUM(balance) AS total_balance,
    COUNT(*) AS account_count
FROM accounts
WHERE status = 'ACTIVE';
~~~

Keep related expressions within the same query if they must represent the same state. When multiple queries are needed, use a transaction with an appropriate snapshot.

### Choose Explicit Locking When Logic Requires It

Some business workflows require locking data during calculation:

~~~sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN ('A', 'B')
ORDER BY account_id
FOR UPDATE;

-- Application verifies and applies changes based on
-- locked rows according to DBMS semantics.

COMMIT;
~~~

This is a conceptual example; lock syntax and scope depend on the DBMS. Locking must cover all necessary rows/predicates and follow a consistent order to reduce deadlocks. `FOR UPDATE` on two rows does not automatically lock any new rows that might be inserted matching an aggregate condition.

## 9. Implementation Notes for JDBC and Spring

A multi-statement report needs an actual transaction wrapping its queries. If each query grabs a separate connection or auto-commits, nothing guarantees they share a snapshot.

JDBC example with a single connection:

~~~java
long readTotal(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        boolean oldAutoCommit = connection.getAutoCommit();
        int oldIsolation = connection.getTransactionIsolation();
        boolean transactionOpened = false;

        try {
            connection.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ
            );
            connection.setReadOnly(true);
            connection.setAutoCommit(false);
            transactionOpened = true;

            long balanceA;
            long balanceB;

            try (PreparedStatement ps = connection.prepareStatement(
                    "SELECT balance FROM accounts WHERE account_id = ?")) {
                ps.setString(1, "A");
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Missing account A");
                    }
                    balanceA = rs.getLong(1);
                }
            }

            try (PreparedStatement ps = connection.prepareStatement(
                    "SELECT balance FROM accounts WHERE account_id = ?")) {
                ps.setString(1, "B");
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Missing account B");
                    }
                    balanceB = rs.getLong(1);
                }
            }

            connection.commit();
            transactionOpened = false;
            return balanceA + balanceB;
        } catch (SQLException | RuntimeException ex) {
            if (transactionOpened) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
            }
            throw ex;
        } finally {
            // Illustrative code must align with the connection pool's reset policy.
            connection.setAutoCommit(oldAutoCommit);
            connection.setReadOnly(false);
            connection.setTransactionIsolation(oldIsolation);
        }
    }
}
~~~

The illustrative code assumes the DBMS/driver supports `REPEATABLE READ` and read-only transactions, and that the connection is returned in an appropriate state. In real applications, the transaction manager and pool are usually responsible for setting/restoring state; do not arbitrarily mutate properties on a connection managed by a framework.

With Spring, isolation can be set at method scope:

~~~java
@Transactional(
    readOnly = true,
    isolation = Isolation.REPEATABLE_READ
)
public AccountSummary loadSummary() {
    // Repository calls must participate in the same transaction.
    // Do not open an independent connection outside the transaction manager.
    return accountRepository.loadSummary();
}
~~~

Ensure repository calls genuinely use the Spring-managed transaction. If a method using `REQUIRED` joins an already existing transaction, an isolation level declared inside will not automatically alter the active transaction. If a report spans multiple data sources or multiple transaction managers, a single annotation does not automatically create a distributed consistent snapshot across all of them.

### Keep Report Transactions Within a Reasonable Duration

Long snapshots can force the DBMS to retain old data versions longer, increasing version cleanup, undo retention, or storage pressure depending on the DBMS. Long-running reporting queries can also hold resources and slow down other work.

Several helpful practices:

- Compute within the shortest possible read transaction.
- Do not call external APIs, wait on users, or perform slow processing while holding a transaction open.
- Split reports only when explicitly accepting that parts may use different snapshots/timestamps; or use a consistent snapshot/batch mechanism.
- Monitor long-lived transactions, old snapshots, lock waits, and query performance.

## 10. Reports on Replicas and Multi-Source Data

Read skew can also appear when a report reads from different replicas or multiple asynchronously synchronized systems.

For instance, one replica receives update A first, while another replica receives update B later. If the application reads A from the first replica and B from the second replica, the result may combine data from different replication milestones.

~~~text
Primary commits transfer transaction A -> B
           |
           +---- Replica R1 has applied the change
           |
           +---- Replica R2 is still in the prior state

Report reads A from R2 and B from R1
           |
           +---- May combine two versions not from the same milestone
~~~

Even if each replica is internally consistent, reading from multiple replicas or multiple services may fail to produce a common snapshot. Check consistent-read capabilities, read-your-writes, watermarks/LSNs, snapshot timestamps, or coordination mechanisms provided by the platform.

A report tolerating delayed data can use a dedicated replica to offload the primary. Still, clearly state the data timestamp and sync lag so users do not mistake it for an instantaneous consistent total.

## 11. How to Investigate a Report with Anomalous Numbers

When seeing an unreasonable balance sum or inventory total, investigate along timeline and snapshot scope:

1. Determine whether the report uses **one SQL statement or multiple SQL statements**.
2. Determine whether the statements execute within **the same transaction and same connection**.
3. Check the actual transaction isolation level at runtime, not just annotations or default configs.
4. Record query start timestamps, transaction start timestamps, individual reads, writing transaction commits, and report commit.
5. Identify **which version** or which replica each value was read from.
6. Compare the total against business invariants at committed data milestones.
7. If a fix is needed, choose statement snapshots, transaction snapshots, locking, or a reporting model matching required semantics.
8. Reproduce using two concurrent transactions and verify on the exact DBMS, driver, storage engine, pool, and transaction manager.

Useful logs should include request ID, transaction ID, connection/session ID when available, statement start/end timestamps, and read source. Do not log sensitive data payloads solely for concurrency analysis.

A metric snapshot produced by a report should accompany a timestamp or data watermark. That helps explain why two runs of the same question can return different results while data continues updating.

## 12. Self-Check

**Question 1.** T2 reads A = 600 before T1 transfers money, then reads B = 500 after T1 commits. Did T2 read dirty data?

**Answer:** No. T2 read committed values, but from two different points in time. This is read skew.

**Question 2.** Does `READ COMMITTED` always guarantee two `SELECT` statements in one transaction see the same snapshot?

**Answer:** No. In many MVCC systems, `READ COMMITTED` assigns a snapshot per statement, so two `SELECT`s can see two different committed states.

**Question 3.** How can a single `SELECT SUM(balance)` reduce read skew risk?

**Answer:** If the DBMS provides a consistent snapshot for the statement, the entire aggregation uses the same snapshot instead of fetching parts from statements at different timestamps. Always verify DBMS semantics.

**Question 4.** A `REPEATABLE READ` transaction reads A and B in the same snapshot, yet does it guarantee every business invariant against concurrent transactions?

**Answer:** Not necessarily. Snapshot isolation can still allow write skew when transactions read the same data yet write different rows. Some business rules require `SERIALIZABLE` or suitable locks/constraints.

**Question 5.** If replicas are internally consistent, does querying from two replicas guarantee a global snapshot?

**Answer:** No. Two replicas may be at different replication milestones. A snapshot synchronization mechanism or watermark is needed if the report requires a shared state.

**Question 6.** Why might calling two repository methods within a single Java method not be enough?

**Answer:** You must ensure they join the same transaction managed by the transaction manager and use compatible data sources/connections. If each call runs an independent transaction or reads from a different replica, snapshots may not match.

## 13. Key Takeaways

**Read skew is a consistency problem across a dataset read over multiple points in time.** Every `SELECT` may be completely valid without ever reading uncommitted data, yet the final aggregated result combines versions that never coexisted simultaneously.

When business requirements demand a report reflecting a unified point in time, prefer an aggregate query under an appropriate statement snapshot or place all queries in a transaction with a stable snapshot. When a transaction also relies on read data to decide updates, additionally account for write skew and serializability requirements.

What must be clarified before choosing isolation is **whether the report needs consistency at the statement level, transaction level, or across multiple data sources**. That scope dictates what mechanisms the DBMS can provide and what operational costs must be accepted.
