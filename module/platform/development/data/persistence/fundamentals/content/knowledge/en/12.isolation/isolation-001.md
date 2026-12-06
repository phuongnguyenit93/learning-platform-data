# Why Concurrent Access Creates Read Anomalies

## Learning Objectives

After this lesson, learners can:

- Explain why multiple transactions reading and writing the same data at different points in time can lead to inconsistent read results.
- Distinguish **dirty read**, **non-repeatable read**, **phantom read**, and **read skew** through the execution schedule of two transactions.
- Understand the role of transactions, atomicity, snapshots, locks, and **MVCC** in controlling which data each query is allowed to see.
- Recognize the effect of isolation levels on read phenomena in **PostgreSQL**, while avoiding overgeneralizing this behavior to every database management system.
- Choose how to organize reads in a **Java/JDBC** application to protect business consistency requirements.

## 1. Concurrent Access and the Difference Between "Correct Data" and "What I Read"

In real-world applications, many HTTP requests, background jobs, and queue-processing workers can simultaneously use a single database. Each task may open a transaction, read records, compute, update, and `COMMIT`. The database management system must allow this work to progress while still protecting the configured consistency guarantees.

A **transaction** is a group of operations that the DBMS processes according to ACID rules. **Atomicity** ensures that changes in a transaction are committed as a single unit or rolled back on failure. **Isolation** answers a different question: *While transactions interleave, which data versions of the other transactions is a reading transaction allowed to observe?*

For example, account A has 500 currency units, and account B has 500. One transaction transfers 100 from A to B:

```text
Before transfer:       A = 500, B = 500, total = 1,000
After transfer:        A = 400, B = 600, total = 1,000
```

Both states above are valid. However, a report that reads A before the transfer transaction commits and reads B after it commits could sum them up as **500 + 600 = 1,100**. There was never any committed point in time where the total balance was actually 1,100; the report combined data from **two different points in time**. That is a read anomaly.

Within the scope of `DATA_PERSISTENCE_FUNDAMENTALS`, understanding these phenomena helps learners design persistence boundaries for Java, choose isolation levels, structure transactions, protect queries, and decide when locks or concurrency control mechanisms are needed. You should not fix a read-consistency bug by adding indexes or increasing connection counts: those are performance decisions that do not by themselves change data visibility rules.

### From a Single Query to an Execution Schedule

When only one transaction operates on data, the read–write order is usually easy to visualize. When multiple transactions run concurrently, steps can interleave:

```text
Time ──────────────────────────────────────────────▶

T1 (report):     READ A ───────────── READ B ─ COMMIT
T2 (transfer):          BEGIN ─ UPDATE A ─ UPDATE B ─ COMMIT
```

The fact that two transactions **overlap in time** is not enough to conclude there is a bug. An anomaly occurs when the execution schedule and data-version visibility rules allow a transaction to read values that do not satisfy the business's consistency assumptions. The DBMS can prevent certain phenomena using snapshots, locks, or conflict-detection mechanisms, depending on the isolation level.

## 2. Three Components to Distinguish Before Examining Anomalies

| Component | Meaning | Example |
| --- | --- | --- |
| **Transaction** | The scope that starts, executes, and ends with `COMMIT` or `ROLLBACK` | A Java request transferring funds between two accounts |
| **Visible data version** | The set of changes a read can observe according to the isolation level | Whether a `SELECT` sees the value before or after another transaction commits |
| **Business invariant** | A condition the system must preserve for results to remain meaningful | The sum of two account balances remains constant in an internal transfer |

Do not equate **locking** with **isolation**. Locks can block or serialize conflicting operations; many DBMSs also use **multi-version concurrency control (MVCC)**, keeping record versions so a query reads an appropriate snapshot without having to block all writers with locks. Also do not equate "reading committed data" with "all reads in a transaction always see the same state": these are two different levels of guarantee.

A read anomaly can appear even when **each individual write transaction is correct and commits atomically**. The issue lies in the combination of what the reading transaction observed when commits occurred between reads.

## 3. Dirty Read — Reading an Uncommitted Value

A **dirty read** occurs if T1 reads a change made by T2 while T2 has **not yet committed**, and then T2 may `ROLLBACK`. In that case, T1 has used a value that never became committed data.

Suppose a product price is currently 100. T2 tries changing it to 70 but cancels the transaction:

| Order | T1 — pricing quote service | T2 — staff member updating price |
| --- | --- | --- |
| 1 | | `BEGIN; UPDATE product SET price = 70 WHERE id = 1;` |
| 2 | Reads `price = 70` in a system that allows dirty reads | Not committed yet |
| 3 | Calculates discount or creates quote based on 70 | `ROLLBACK;` |
| 4 | Quote was calculated on data that does not exist after rollback | Price remains at 100 |

The core condition is that **an uncommitted value is exposed**. If T1 only sees the price 70 **after T2 commits**, that is not a dirty read; in that case, other phenomena must be considered, such as non-repeatable read.

**DBMS note:** the example above describes the theoretical phenomenon or a system that allows uncommitted reads. **PostgreSQL does not allow dirty reads**: even when `READ UNCOMMITTED` is requested, PostgreSQL treats it equivalently to `READ COMMITTED`. Therefore, you cannot use two PostgreSQL sessions to reproduce reading the uncommitted 70 as in the table.

**Impact:** reports, selling prices, payment terms, or approval decisions may rely on data that gets rolled back. The basic prevention is to use an isolation level that prevents reading uncommitted data, such as `READ COMMITTED` on PostgreSQL.

## 4. Non-Repeatable Read — Reading the Same Row Again Yields a Different Value

A **non-repeatable read** occurs when, within the **same transaction**, T1 reads a row, T2 modifies or deletes that row and commits, and then T1 reads **that exact row** again and gets a different value or no longer sees the row.

| Order | T1 — order check transaction | T2 — order update transaction |
| --- | --- | --- |
| 1 | `BEGIN; SELECT status FROM purchase_order WHERE id = 10;` → `PENDING` | |
| 2 | | `UPDATE purchase_order SET status = 'PAID' WHERE id = 10; COMMIT;` |
| 3 | `SELECT status FROM purchase_order WHERE id = 10;` → `PAID` | |
| 4 | T1 `COMMIT` | |

A reading transaction saw **two different committed versions of the same row**. The second read happened after T2 committed, so there is no dirty read. However, Java code built on the assumption that "re-reading in a transaction will produce the same old value" can make unstable decisions.

In PostgreSQL, this scenario can occur at `READ COMMITTED` because **each statement receives a new snapshot**. Example with two SQL windows executing in the order of the commented steps:

```sql
-- Run once to prepare in the test environment.
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    status TEXT NOT NULL
);
INSERT INTO purchase_order (id, status) VALUES (10, 'PENDING');
```

```sql
-- Session A, step 1
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT status FROM purchase_order WHERE id = 10; -- PENDING

-- Run session B, then return to session A, step 3:
SELECT status FROM purchase_order WHERE id = 10; -- PAID
COMMIT;
```

```sql
-- Session B, executed between session A's two SELECT statements
BEGIN;
UPDATE purchase_order SET status = 'PAID' WHERE id = 10;
COMMIT;
```

The SQL snippets above illustrate **two independent connections**; running all three blocks sequentially in a single session will not create the same interleaved schedule. You can place A and B in two separate SQL windows. To retry, reset `status` back to `PENDING` before each run and verify the initial data.

**Impact:** an order confirmation flow may use different statuses in two steps. If you need to ensure the status does not change while deciding and writing the result, merely raising the read isolation level may not be enough; you may need row locking, conditional updates, or checking the record's version.

## 5. Phantom Read — The Result of a Condition Gains or Loses Rows

A **phantom read** occurs when T1 re-runs the **same search condition** and sees the result row set change because another transaction inserted, deleted, or modified rows so that they enter or leave the set matching the condition, and then committed.

Suppose T1 checks the count of `PENDING` orders in a tenant:

| Order | T1 — report | T2 — order creation |
| --- | --- | --- |
| 1 | `SELECT COUNT(*) ... WHERE tenant_id = 42 AND status = 'PENDING'` → 5 | |
| 2 | | Inserts new order `tenant_id = 42`, `status = 'PENDING'`; `COMMIT` |
| 3 | Same `SELECT COUNT(*) ...` → 6 | |

Example creating additional test data:

```sql
CREATE TABLE pending_order (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status TEXT NOT NULL
);
INSERT INTO pending_order (id, tenant_id, status)
VALUES (1, 42, 'PENDING'), (2, 42, 'PENDING');
```

```sql
-- Session A, step 1 and step 3
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT COUNT(*) FROM pending_order
WHERE tenant_id = 42 AND status = 'PENDING'; -- 2

-- After session B COMMITs:
SELECT COUNT(*) FROM pending_order
WHERE tenant_id = 42 AND status = 'PENDING'; -- 3
COMMIT;
```

```sql
-- Session B, run between A's two SELECT statements
BEGIN;
INSERT INTO pending_order (id, tenant_id, status)
VALUES (3, 42, 'PENDING');
COMMIT;
```

The difference from non-repeatable read is the **observed subject**: non-repeatable read focuses on the value of *the same row*; phantom read focuses on **the set of rows matching a condition**. In practice, some data modification operations can produce both types of change; the classification depends on the business question being observed. Both can appear in PostgreSQL `READ COMMITTED`.

**Impact:** a workflow that checks "no record matching the condition exists yet" and then inserts one can fail while another transaction also inserts. Even when switching to a stable snapshot, the application still needs a **`UNIQUE` constraint** or an appropriate serialization mechanism to protect a rule like "each customer has only one active order". A single `SELECT COUNT(*) = 0` cannot replace a data constraint.

## 6. Read Skew — Combining Multiple Reads from Different Points in Time

**Read skew** occurs when a transaction reads **multiple related rows** but combines values belonging to different snapshots. This is an important example because *every value read may already be committed*, yet the combined result does not match any consistent state.

```sql
-- Set up test environment for two accounts.
CREATE TABLE bank_account (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(12, 2) NOT NULL
);
INSERT INTO bank_account (id, balance)
VALUES (1, 500.00), (2, 500.00);
```

| Time | T1 — report generation | T2 — transfer 100 from A to B |
| --- | --- | --- |
| t1 | `BEGIN` at `READ COMMITTED`; reads A = **500** | |
| t2 | | `BEGIN`; updates A = **400**, B = **600** |
| t3 | | `COMMIT` both changes |
| t4 | Reads B = **600**; computes A + B = **1,100** | |
| t5 | `COMMIT` | |

The actual balances before and after the transfer both sum to 1,000. T1 did not read uncommitted data, but it combined A before the commit with B after the commit. If the report requires a consistent snapshot at a single point in time, this way of reading does not meet the requirement.

```sql
-- Session A: reads two rows with TWO separate SELECT statements.
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT balance FROM bank_account WHERE id = 1; -- 500.00

-- Wait for session B to COMMIT, then:
SELECT balance FROM bank_account WHERE id = 2; -- 600.00
COMMIT;
```

```sql
-- Session B: executed between A's two SELECT statements.
BEGIN;
UPDATE bank_account SET balance = balance - 100 WHERE id = 1;
UPDATE bank_account SET balance = balance + 100 WHERE id = 2;
COMMIT;
```

If you only need the **sum at a single snapshot**, a single `SELECT SUM(balance) FROM bank_account` in PostgreSQL `READ COMMITTED` sees a consistent snapshot for **that statement**; it will not suffer this exact form of skew between two `SELECT` statements as in the example. However, that does not mean every reporting problem can be collapsed into one SQL statement. When multiple queries or reads across multiple steps are necessary, appropriate transaction design is required.

## 7. How MVCC, Snapshots, and Isolation Levels Decide What Is Visible

### MVCC Views Data by Version

In PostgreSQL, MVCC allows multiple logical versions of a row to exist for a period of time. Transaction metadata and snapshots help the engine decide which version is visible to the currently running statement. When T2 commits a row update, T1 does not necessarily switch immediately to the version it sees; that depends on T1's isolation level.

```mermaid
flowchart TD
    A[T1 starts reading] --> B{Which scope does the snapshot belong to?}
    B -->|READ COMMITTED| C[Each statement takes a new snapshot]
    B -->|REPEATABLE READ| D[Reads use the transaction snapshot]
    B -->|SERIALIZABLE| E[Snapshot and conflict checks to ensure serializable results]
    C --> F[T2 commits between two SELECTs]
    F --> G[T1 can see the new version in the next SELECT]
    D --> H[T1 continues to see data from the established snapshot]
    E --> I[A transaction may be aborted with a serialization error and need retry]
```

A **statement-level snapshot** means a query reads according to the data snapshot corresponding to the start time of that statement, under the DBMS's rules. A **transaction-level snapshot** preserves a consistent view across multiple queries, but does not by itself guarantee that all concurrent outcomes are equivalent to a complete serial order.

### Isolation Levels in PostgreSQL

| Requested isolation level | Dirty read | Non-repeatable read | Phantom read | Read skew between two reads | Notes |
| --- | --- | --- | --- | --- | --- |
| `READ UNCOMMITTED` | No | Possible | Possible | Possible | PostgreSQL executes equivalently to `READ COMMITTED` |
| `READ COMMITTED` | No | Possible | Possible | Possible | Each statement gets a new snapshot; this is PostgreSQL's default |
| `REPEATABLE READ` | No | No | No | No in the example pattern | Stable snapshot; serialization anomalies such as *write skew* can still occur |
| `SERIALIZABLE` | No | No | No | No | Ensures committed transactions produce results like a serial schedule; requires retry handling on serialization failure |

In this table, "No" and "Possible" describe **PostgreSQL behavior**, not a universal promise across all databases. Under the SQL standard's minimum definitions, `REPEATABLE READ` does not necessarily block all phantoms; PostgreSQL prevents phantoms at this level thanks to snapshot isolation. `READ UNCOMMITTED` behavior also differs across DBMSs.

Try replacing session A's line in the non-repeatable read example with:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
```

Once the first read establishes the snapshot and session B commits afterward, session A still sees `PENDING` in the subsequent `SELECT`. For the read skew example, if T1 uses `REPEATABLE READ`, both reads will see the balance pair from the same snapshot: **500 and 500**, provided T2 commits after T1's snapshot is established. A new transaction starting after T2 has committed will see **400 and 600**.

**Note:** a stable snapshot does not mean the application can skip all concurrency controls. Two transactions can both read a valid state and then modify **two different rows**, breaking an invariant when both commit. That is the *write skew* anomaly class, distinct from the read phenomena examined here. PostgreSQL `SERIALIZABLE` tracks dependencies between transactions to prevent non-serializable results, typically by aborting one transaction and requiring a retry.

## 8. From Read Anomalies to Engineering Decisions in Java

Suppose a Java service needs to generate a balance summary report from multiple queries. If the reads must reflect **the same point in time**, place them inside **a single transaction** with an appropriate isolation level. JDBC example:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class BalanceReportService {
    private final DataSource dataSource;

    public BalanceReportService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public BigDecimal totalOfTwoAccounts(long firstId, long secondId)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ);
            connection.setReadOnly(true); // Hint to driver/DB; does not replace permissions or isolation.
            connection.setAutoCommit(false);
            try {
                BigDecimal first = balanceOf(connection, firstId);
                BigDecimal second = balanceOf(connection, secondId);
                BigDecimal total = first.add(second);
                connection.commit();
                return total;
            } catch (SQLException | RuntimeException e) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    e.addSuppressed(rollbackError);
                }
                throw e;
            }
        }
    }

    private BigDecimal balanceOf(Connection connection, long accountId)
            throws SQLException {
        String sql = "SELECT balance FROM bank_account WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, accountId);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("Account not found: " + accountId);
                }
                return rows.getBigDecimal(1);
            }
        }
    }
}
```

**Key points in the example:**

- Both `SELECT` statements use **the same `Connection`** and the same transaction. If each repository/JDBC call accidentally obtains a separate connection and transaction, the two reads will not share a snapshot as intended.
- `setTransactionIsolation(...)` is called **before** starting the transaction; support and when isolation changes take effect depend on the driver/DBMS. `setReadOnly(true)` does not raise the isolation level.
- `commit` and `rollback` must be handled explicitly. In code using a Spring transaction manager, let the transaction manager manage the transaction lifecycle and configure isolation appropriately, avoiding unintended nested transactions.
- If the flow **writes data based on just-read values**, `REPEATABLE READ` may not protect business invariants. Consider `SELECT ... FOR UPDATE` locking, conditional updates, optimistic locking with a `version` column, database constraints, or `SERIALIZABLE` with retry.

With Spring, a service method can be declared as:

```java
@Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
public BalanceReport buildReport() {
    // Repositories use the same Spring-managed transaction.
    return reportRepository.readBalancesAndBuildReport();
}
```

The example above assumes the repositories actually participate in the same transaction manager, the same data source, and the call passes through Spring's transaction management mechanism. `@Transactional` is bypassed in certain internal self-invocation cases via `this` when using default proxies; verify the actual service boundary. `readOnly = true` is an appropriate optimization/restriction hint, **not** a guarantee that every DBMS will reject all write statements.

### Do Not Mechanically Use Higher Isolation Levels

Stronger isolation levels can cause transactions to wait, conflict, roll back, or retry more often in concurrent workloads. In PostgreSQL, `REPEATABLE READ` and `SERIALIZABLE` can raise `SQLSTATE 40001` in conflict scenarios; the application flow must retry **the entire transaction** with a bounded retry policy, appropriate backoff, and guarantees that side effects outside the transaction are not unintentionally duplicated. Retrying only a single SQL statement after an error does not re-establish consistency with earlier reads.

Queries serving UI views can often tolerate state changing between page loads, whereas settlement, auditing, credit-limit checks, or document generation may require a stable snapshot or serialization. Choose the isolation level based on **business guarantees**, not merely because `SERIALIZABLE` sounds "safest".

## 9. Designing Verification with Two Transaction Sessions

To observe the issue, use **two separate connections** pointing to a test PostgreSQL database. One session acts as the reader (T1), and the other acts as the writer (T2). Record each timestamp, initial state, and read result.

1. **Non-repeatable read:** at `READ COMMITTED`, have T1 read the order status; T2 updates and commits; T1 reads the same row again. Record the two different values.
2. **Phantom read:** have T1 count rows matching a condition; T2 inserts a matching row and commits; T1 counts again. Record the increased count.
3. **Read skew:** have T1 read A; T2 transfers funds and commits; T1 reads B. Record the sum of 1,100 even though data always commits with a sum of 1,000.
4. **Repeat with `REPEATABLE READ`:** reset the data, let T1 execute its first read before T2 commits. Observe that values remain unchanged across T1's subsequent `SELECT` statements.
5. **Check boundaries:** do not expect to reproduce dirty reads using PostgreSQL `READ UNCOMMITTED`; the DBMS documentation explicitly states that this level is treated as `READ COMMITTED`.

When measuring execution time, use `EXPLAIN` and indexes to understand query performance **separately** from snapshot correctness. A fast `SELECT` can still participate in a read-skew report if it is part of a sequence of reads that do not share a snapshot.

## 10. Self-Check Questions

**Question 1.** T1 reads `price = 100`, T2 updates `price = 120` and commits, and T1 reads again and gets 120. Is this a dirty read or a non-repeatable read?

**Question 2.** T1 reads `COUNT(*) WHERE status = 'PENDING'` and gets 3, T2 inserts one `PENDING` row and commits, and T1 counts again and gets 4. Which phenomenon is illustrated?

**Question 3.** T1 reads A = 500, T2 transfers 100 from A to B in **one committed transaction**, T1 reads B = 600 and computes a total of 1,100. Why is saying "only read committed data" insufficient?

**Question 4.** On PostgreSQL, at `REPEATABLE READ`, will two reads of a row within the same transaction see a change committed by T2 after the first read? Does that mean no write anomalies are possible?

**Question 5.** An API checks "no active order exists yet" and then inserts an order. Can you rely solely on a stable-snapshot read transaction and omit `UNIQUE`/deduplication rules?

### Answers and Explanations

1. **Non-repeatable read**: the second read saw a committed value of the same row; a dirty read requires seeing **uncommitted** data.
2. **Phantom read**: the set of rows matching a search condition changed between two scans.
3. Because each read can belong to a different snapshot at `READ COMMITTED`; combining results from two points in time does not reflect a consistent state. This is **read skew**.
4. **No**: PostgreSQL's `REPEATABLE READ` preserves a stable snapshot, so that change is not visible on the next read. However, snapshot isolation can still suffer *write skew* in certain write schedules, so invariants and `SERIALIZABLE` must be considered when needed.
5. **No**: two transactions can concurrently check the condition and then write. You must protect the invariant with database constraints, locking strategies, conditional updates, or appropriate isolation; the scenario requires analyzing the write side as well.

## Key Takeaways for Designing Persistence Boundaries

- **Dirty read**: seeing **uncommitted** changes from another transaction.
- **Non-repeatable read**: reading **the same row** again within one transaction and seeing a different committed value.
- **Phantom read**: reading **the same condition** again and seeing the row set change.
- **Read skew**: reading **multiple related items** at different snapshots and combining them into an inconsistent result.

In Java, clearly determine the **transaction scope**, **business consistency requirements**, **actual queries**, and **DBMS in use** before choosing an isolation level. A transaction that only reads committed data can still encounter anomalies across multiple `SELECT` statements; a stable snapshot protects consistent reads but does not by itself replace constraints and concurrency control needed for write operations.
