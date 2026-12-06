# Reading Different Values on Re-Read (Non-Repeatable Read)

A **non-repeatable read** occurs when **a transaction reads the same data row twice and receives two different values**, because another transaction modified that row and committed between the two reads. This is an important phenomenon when studying **isolation** in database transactions: a `SELECT` statement can return valid data at the moment it executes, yet consecutive `SELECT` statements within the same transaction do not necessarily see the same state.

This lesson belongs to the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The overarching goal of the module is to understand the principles of durable data storage in applications: data models, schemas, queries, indexes, transactions, isolation, concurrency control, and persistence boundaries in Java—enabling accurate error handling, performance optimization, and protection of business consistency. Here, the focus is on **identifying non-repeatable reads, determining the conditions under which they appear, and choosing an appropriate response**, rather than assuming every transaction must see the latest data on every statement.

The hands-on examples use **PostgreSQL**, standard SQL, and JDBC. Detailed behavior may differ in MySQL, SQL Server, or other databases due to MVCC mechanisms, locking, and isolation level configurations.

## 1. Identifying the Phenomenon with Two Transactions

Suppose the `wallets` table stores a wallet's balance:

```sql
CREATE TABLE wallets (
    id      BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO wallets (id, balance) VALUES (1, 100.00);
```

Two independent sessions (**Connection A** and **Connection B**) concurrently access row `id = 1`. In the example, both use the `READ COMMITTED` isolation level, PostgreSQL's default.

| Order | Transaction T1 — Connection A | Transaction T2 — Connection B |
|---|---|---|
| 1 | `BEGIN`; reads `balance = 100.00` | Has not done anything yet |
| 2 | Transaction remains open | `BEGIN`; updates balance to `150.00` |
| 3 | Has not re-read yet | `COMMIT` succeeds |
| 4 | Re-reads **the exact row `id = 1`**; receives `150.00` | Already finished |
| 5 | `COMMIT` | — |

T1 never wrote to that row, yet the second read returned a different value from the first. T1 saw **the value committed by T2**, so this is a **non-repeatable read**, not a *dirty read* (reading uncommitted data).

```mermaid
sequenceDiagram
    participant T1 as T1 (READ COMMITTED)
    participant DB as Database
    participant T2 as T2
    T1->>DB: SELECT balance WHERE id=1
    DB-->>T1: 100.00
    T2->>DB: UPDATE wallets SET balance=150 WHERE id=1
    T2->>DB: COMMIT
    T1->>DB: SELECT balance WHERE id=1
    DB-->>T1: 150.00
    Note over T1,DB: Same transaction, same row, two values
```

Three conditions to remember for identifying this example:

1. Both reads belong to **the same transaction T1**, with no `COMMIT` or `ROLLBACK` in between.
2. Both reads target **the same row and the same attribute**; the queries are semantically equivalent.
3. Another transaction **modifies and commits** that row between the two reads; T1's isolation level permits observing the new version on the subsequent read.

If T1 committed and opened a new transaction before the second read, seeing the new value is normal behavior across two transactions and is not a non-repeatable read under this definition.

## 2. Reproducing on PostgreSQL Using Two SQL Windows

Open **two separate connections** to the same database and run the commands in the exact order. The following SQL assumes the sample table from section 1 has been created and the initial balance is `100.00`.

**Step A1 — in Connection A:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM wallets
WHERE id = 1;
-- 100.00
```

Keep A's transaction open. Do not run `COMMIT` on A yet.

**Step B1 — in Connection B:**

```sql
BEGIN;

UPDATE wallets
SET balance = balance + 50.00
WHERE id = 1;

COMMIT;
```

**Step A2 — back in Connection A:**

```sql
SELECT balance
FROM wallets
WHERE id = 1;
-- 150.00: different from 100.00 on the first read

COMMIT;
```

The observed result in PostgreSQL `READ COMMITTED` is `100.00 → 150.00`. The key point is not how much the amount increased, but that **each statement at `READ COMMITTED` can use a new data snapshot**. T2 committed before A executed the second `SELECT`, so that read can see the newly committed version.

To repeat the experiment with the same initial data, reset the balance with an `UPDATE` and commit **after both test transactions have finished**:

```sql
UPDATE wallets SET balance = 100.00 WHERE id = 1;
```

With the connection in default autocommit mode, this statement commits on its own. Do not run the reset statement between the two reads if the goal is to observe only T2's effect.

## 3. Why Does `READ COMMITTED` Allow Re-Reads to Produce Different Results?

### 3.1. Isolation Levels Answer "What Is a Query Allowed to See?"

An isolation level specifies data visibility from other transactions and guarantees regarding concurrency anomalies. `READ COMMITTED` prevents reading **uncommitted** values, but does not promise that the entire transaction sees a fixed dataset throughout its lifetime.

In PostgreSQL, a regular `SELECT` at `READ COMMITTED` starts with a **statement-level** snapshot. Two `SELECT` statements at different times can choose two different sets of data versions, even within the same transaction. This differs from the misconception that `BEGIN` always "freezes" data for every subsequent query.

An individual `SELECT` still has a consistent view under PostgreSQL's snapshot mechanism: rows do not switch mid-statement to a new version committed by someone else. The phenomenon under discussion happens **between two read statements**, without requiring a single read statement to see torn data.

### 3.2. MVCC Allows Multiple Versions to Coexist

PostgreSQL uses **Multi-Version Concurrency Control (MVCC)**: when a row is updated, the system can store multiple versions of the row and determine which version is visible to each transaction's snapshot.

```text
wallets.id = 1

Version V1: balance = 100.00  ── T1 first read
               |
               | T2 UPDATE + COMMIT
               v
Version V2: balance = 150.00  ── T1 second read (READ COMMITTED)
```

MVCC does not mean "every transaction always sees the same version." **The snapshot selection policy** depends on the isolation level and the DBMS. With `READ COMMITTED`, each new read statement can use a new snapshot; with PostgreSQL's `REPEATABLE READ`, the transaction keeps the same snapshot for regular read statements.

### 3.3. It Is Not Determined by Whether an Index Exists

An index helps the DB find row `id = 1` quickly, but **does not decide which data version is permitted to be observed**. Adding a B-tree on `wallets(id)` (already implicitly present via `PRIMARY KEY`) does not eliminate non-repeatable reads. The fix must come from an appropriate isolation level or concurrency control strategy.

## 4. Comparing Isolation Levels

The table below expresses **common minimum guarantees under the SQL standard**, along with practical notes for PostgreSQL:

| Isolation level | Can non-repeatable read occur? | Meaning for the problem |
|---|---|---|
| `READ UNCOMMITTED` | **Possible** | Under the standard, many anomalies can be observed; PostgreSQL treats this level similarly to `READ COMMITTED` |
| `READ COMMITTED` | **Possible** | Does not read uncommitted data; two reads in the same transaction can still differ |
| `REPEATABLE READ` | **No**, for reads of the same row guaranteed to be repeatable | Protects previously read values from observable changes between reads in the transaction |
| `SERIALIZABLE` | **No** | Adds the guarantee that transactions correspond to a serial execution order; may force a transaction to retry |

**Do not mechanically generalize across DBMSs:**

- **PostgreSQL:** `REPEATABLE READ` provides a consistent transaction-level snapshot for regular reads; the snapshot is established at the first non-transaction-control statement, rather than merely upon sending `BEGIN`. PostgreSQL also prevents *phantom reads* at this level, which is stronger than the standard's minimum; however, *serialization anomalies* such as write skew can still occur, so it is not equivalent to `SERIALIZABLE`.
- **MySQL/InnoDB:** at `REPEATABLE READ`, consistent nonlocking `SELECT` reads typically use the snapshot created when the first consistent read occurs. However, `SELECT ... FOR UPDATE`, write operations, and certain locking reads have **current read** semantics; mixing read types can present a different picture than using regular `SELECT` alone. Do not use PostgreSQL results to assert that every InnoDB statement sees the same version.
- **SQL Server:** `READ COMMITTED` behavior is influenced by locking or row-versioning settings (for example `READ_COMMITTED_SNAPSHOT`). Distinguish `READ COMMITTED`, `REPEATABLE READ`, and `SNAPSHOT`; execution mechanisms and contention levels can differ from PostgreSQL.

**Isolation guarantees are a DBMS contract**, not a property of `SELECT` syntax in Java. When designing persistence, you need to know which level the driver, transaction manager, and database are actually using.

## 5. Control Experiment: `REPEATABLE READ`

Reset the balance to `100.00`, ensure the reset statement has committed, and make sure neither session has an old transaction open. Then run:

**Connection A:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT balance FROM wallets WHERE id = 1;
-- 100.00; this is the read that establishes T1's snapshot in the example.
```

**Connection B:**

```sql
BEGIN;
UPDATE wallets SET balance = balance + 50.00 WHERE id = 1;
COMMIT;
-- T2 completes successfully.
```

**Back in Connection A:**

```sql
SELECT balance FROM wallets WHERE id = 1;
-- Still 100.00 with PostgreSQL REPEATABLE READ.

COMMIT;

-- A new transaction sees T2's committed data:
SELECT balance FROM wallets WHERE id = 1;
-- 150.00
```

T2 was not blocked merely because T1 executed a regular `SELECT`. T1 continued to read **the older version matching its snapshot**, while a new transaction after commit observes the new version. This is one way to avoid non-repeatable reads without necessarily placing an exclusive lock on the row at read time.

This **does not mean** T1 is free to update arbitrarily based on an old snapshot. On PostgreSQL, if T1 at `REPEATABLE READ` tries to update a row that another transaction has already updated and committed since T1's snapshot was established, T1 may receive `could not serialize access due to concurrent update` (SQLSTATE `40001`). The application must roll back and retry **the entire transaction** if business logic allows.

## 6. Distinguishing from Other Concurrency Phenomena

| Phenomenon | What happens? | Difference from non-repeatable read |
|---|---|---|
| **Dirty read** | T1 reads an **uncommitted** change from T2, and T2 might roll back | Non-repeatable read in the example only uses T2's **committed** value |
| **Non-repeatable read** | T1 reads **the same row** twice and sees two different values | Focuses on the change in value of the row already read |
| **Phantom read** | T1 re-runs the same conditional query and sees the matching row set change due to another transaction's insert/delete/update | Focuses on **the set of rows matching a condition**, not only the value of the same row |
| **Lost update** | One change is overwritten by another change due to improper read–write coordination | This is a bug in the **write result**, not just a difference between two reads |
| **Read skew** | T1 reads multiple related data items at different times, leading to a combination of values that does not represent a consistent state | Related to snapshots across statements, but describes **multiple rows/objects** and related invariants |

Phantom read example: T1 runs `SELECT COUNT(*) FROM orders WHERE status = 'PENDING'`; T2 creates another `PENDING` order and commits; T1 re-runs the exact count query and sees the row count increase. That is a change in the **result set**. If T1 reads `orders.id = 10` the first time and sees `status = 'PENDING'`, T2 changes it to `PAID` and commits, and T1 reads the same row again and sees `PAID`, we are talking about a non-repeatable read.

Both concepts can appear together in a complex execution schedule; when inspecting a specific query, describe clearly **the row read, the search condition, and the concurrent operation**. Isolation levels in real DBMSs can prevent more phenomena than the standard's minimum requirements.

## 7. Why Can Non-Repeatable Reads Cause Business Bugs?

Not every read returning a different value is a bug. An admin dashboard wanting real-time status updates can **deliberately accept** new data on each query. Risk arises when application code silently assumes that the value read at the start of a transaction will not change across multiple processing steps.

### 7.1. Checking and Then Acting Based on Stale Data

An order placement flow reads `inventory.available = 5`, checks the request to buy `4` items, calculates the price, and prepares to create the order. Meanwhile, another transaction updates stock to `2` and commits. If the application reuses its "enough stock" conclusion from the earlier read without re-checking at the write step, it can oversell inventory.

A non-repeatable read is a **signal** of the mutability of the data being read; the direct cause of overselling also depends on how updates, condition checks, and locks are implemented. Switching the entire API to `REPEATABLE READ` does not by itself guarantee that the rule `available >= quantity` holds when there are multiple writers.

### 7.2. Reports Reading Multiple Times in One Transaction

A report computes opening and closing balances with two `SELECT` statements in the same transaction. If the goal is **a consistent snapshot**, `READ COMMITTED` can produce metrics originating from two different points in time. `REPEATABLE READ` with regular read queries is usually more suitable when the entire report must rest on one shared snapshot.

In exchange, a fixed snapshot can contain **older data** relative to commits that just happened. You need to distinguish the requirement "consistent within a single report" from the requirement "always instantaneously up to date"; you cannot automatically maximize both at once.

### 7.3. Checking Permissions, Policies, and Business State

If an application reads access permissions or business state and performs an action afterward, the policy may already have changed. Sensitive decisions need **enforcement at write time or point of use**, or an appropriate version-control mechanism. Simply holding an old snapshot can cause the application to keep relying on a revoked permission; a higher isolation level does not replace proper business-rule design.

## 8. Control Measures Suited to the Goal

### 8.1. Accept `READ COMMITTED` and Perform Atomic Updates

If the business only needs to ensure **stock is not deducted beyond available quantity**, a conditional `UPDATE` is often simpler and more effective than reading and predicting state afterward:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available  INTEGER NOT NULL CHECK (available >= 0),
    version    BIGINT NOT NULL DEFAULT 0
);

-- PostgreSQL: :quantity and :product_id are SQL library parameters;
-- with plain JDBC, use ? and bind with the proper types.
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE product_id = :product_id
  AND available >= :quantity
RETURNING available, version;
```

The application validates `quantity > 0` before sending the SQL and checks the **updated row count**. In PostgreSQL `READ COMMITTED`, competing updaters on the same row are coordinated via row locks; when necessary, the `WHERE` condition is re-evaluated against the appropriate version after waiting for the previous updater. Thus the condition `available >= quantity` can prevent updates from driving stock negative right at the write step.

If no row is returned, either the row does not exist or inventory is insufficient; handle it according to the API contract. The query above illustrates **a single simple business condition**. When an invariant spans multiple rows or tables, you must evaluate the atomicity of the **entire invariant**, not just one statement.

### 8.2. Lock the Row Before Read–Modify–Write

When you need to read current state, perform multiple checks, and then update **the same row**, you can use a locking query inside a transaction:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 10
FOR UPDATE;

-- Application checks available and computes quantity.
-- Other transactions wanting to update the locked row must wait or fail,
-- depending on query type and timeout policy.

UPDATE inventory
SET available = available - 3,
    version = version + 1
WHERE product_id = 10 AND available >= 3;

-- Verify the updated row count matches expectations, then COMMIT or ROLLBACK.
COMMIT;
```

`SELECT ... FOR UPDATE` in PostgreSQL protects **selected rows** with the appropriate lock; it does not automatically lock all future rows satisfying a range condition. The transaction must hold the lock until commit/rollback, and the application should keep transactions short to reduce lock waits, deadlocks, and timeouts. When writes need to be blocked on a set of rows with complex relationships, you must also consider DB constraints, appropriate locks, or `SERIALIZABLE`.

### 8.3. Optimistic Locking with a Version Column

When contention is infrequent, you can read `version` alongside the data and re-check the version **right inside the update statement**:

```sql
-- Read step:
SELECT available, version
FROM inventory
WHERE product_id = :product_id;

-- After business calculation, write step:
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE product_id = :product_id
  AND version = :version_read_before
  AND available >= :quantity;
```

If the update affects `0` rows, the application must not assume its update succeeded. It must distinguish between changed data, insufficient stock, or a deleted row; if retrying, re-read the fresh state and recompute the business decision. The `version` pattern detects conflicts in read–modify–write flows, but requires all relevant write paths to follow the version-increment rule.

**Optimistic locking does not require a fixed snapshot for the entire transaction.** It is a strategy for protecting a write decision based on a previously read state, commonly used in Java/JPA applications with `@Version`.

### 8.4. Use `REPEATABLE READ` or `SERIALIZABLE` When Needed

Choose `REPEATABLE READ` when the business truly needs **regular reads in the same transaction to see the same snapshot**, such as multi-step reporting or multi-query calculations requiring a stable view. Use `SERIALIZABLE` when concurrent transactions must produce results equivalent to a serial order, especially for invariants depending on multiple rows and complex conditions.

With PostgreSQL, both `REPEATABLE READ` and `SERIALIZABLE` can raise error `40001` in certain conflict situations; the solution when permitted is to **roll back and retry the entire transaction**, including re-reading data and re-evaluating business decisions. Cap the number of retries, set deadlines, use appropriate backoff, and ensure external non-DB side effects are not inadvertently duplicated.

Higher isolation typically brings extra snapshot management overhead, conflict/retry risk, and resource impact; in particular, transactions holding snapshots for too long can hinder cleanup of old versions in MVCC systems. Therefore, **do not raise the system-wide isolation level just to handle one business flow** when an atomic conditional update or version check solves the requirement.

## 9. Designing Transaction Boundaries in Java

### 9.1. JDBC: Both Reads Must Be in the Same Transaction

With JDBC, a `Connection` is usually in **autocommit** mode by default. If each `SELECT` runs in its own transaction, the value changing between two reads **does not prove** a non-repeatable read. Disable autocommit and set the isolation level **before executing the statements you want to observe**:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class WalletReader {
    private final DataSource dataSource;

    public WalletReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void readTwice(long walletId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ);
            connection.setAutoCommit(false);
            try {
                BigDecimal first = readBalance(connection, walletId);
                // Another transaction could UPDATE and COMMIT right here.
                BigDecimal second = readBalance(connection, walletId);

                connection.commit();
                System.out.println("First=" + first + ", second=" + second);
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

    private BigDecimal readBalance(Connection connection, long id)
            throws SQLException {
        String sql = "SELECT balance FROM wallets WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalStateException("Wallet not found: " + id);
                }
                return rs.getBigDecimal("balance");
            }
        }
    }
}
```

This snippet illustrates `REPEATABLE READ`; change it to `Connection.TRANSACTION_READ_COMMITTED` to compare in PostgreSQL. To reproduce the schedule in section 2, a **second connection** must update and commit between the two `readBalance` calls; do not rely on `Thread.sleep` to test concurrency. An integration test should use explicit synchronization points (*barrier/latch*) between the two connections.

Production code also needs timeouts, bounded retries, isolation choices supported by the driver and DB, and pool policies that return connections in a clean state. If business logic also updates data, ensure `40001` errors are handled with a new transaction and the decision is recomputed; do not keep conclusions drawn from a failed snapshot.

### 9.2. Spring: `@Transactional` Scope and ORM Caching

Example of configuring a consistent-read transaction with Spring:

```java
@Service
public class WalletReportService {
    private final WalletRepository walletRepository;

    public WalletReportService(WalletRepository walletRepository) {
        this.walletRepository = walletRepository;
    }

    @Transactional(
        isolation = Isolation.REPEATABLE_READ,
        readOnly = true
    )
    public WalletReport snapshot(long walletId) {
        Wallet first = walletRepository.findById(walletId).orElseThrow();
        // Queries inside the method join the same transaction when the proxy is active.
        return buildReport(first);
    }
}
```

The Spring example shows where to declare isolation, not a two-read test. Import `@Service`, `@Transactional`, `Isolation`, and domain types from the actual project. `readOnly=true` is an **optimization/restriction hint per the transaction manager**, not a guarantee that every DBMS forbids all write operations. Isolation configuration usually takes effect when a new transaction is created; if the method **joins an existing transaction**, it may inherit the outer transaction's isolation level.

With JPA/Hibernate, the **first-level persistence context cache** can return the exact entity loaded earlier, making two `findById` calls look repeatable even at `READ COMMITTED`. That **does not prove the DB prevents non-repeatable reads**. When verifying database behavior, use JDBC or queries that genuinely hit the DB, control `EntityManager.refresh`/caching according to the test objective, and confirm both reads belong to the same physical transaction.

## 10. Verification Workflow and Choosing a Solution

A meaningful test needs to fix the execution schedule, then compare results by isolation level:

| Step | T1 | T2 | Expected result in PostgreSQL |
|---|---|---|---|
| 1 | Start transaction and read balance | Not running yet | `100.00` |
| 2 | Keep transaction open | Update to `150.00`, `COMMIT` | T2 commits successfully |
| 3 | Re-read same row, T1 not yet committed | Finished | `READ COMMITTED`: `150.00`; `REPEATABLE READ`: `100.00` |
| 4 | Commit T1, open new transaction and read | — | `150.00` at both levels |

For reliable results, use **two independent connections**, reset the fixture before each run, ensure T2 commits before T1's second read, and verify autocommit is disabled on T1. Do not simulate two requests that accidentally share a single connection, nor let an ORM return a cached entity without reading the DB.

After reproducing, choose an approach according to the requirement:

1. **Only need a single conditional update?** Write an atomic `UPDATE ... WHERE condition` and check the affected row count.
2. **Write decision based on previously read data?** Use row locks or optimistic locking to detect conflicts and recompute if needed.
3. **Need multiple reads for the same consistent snapshot?** Use a snapshot at `REPEATABLE READ` in a short transaction, per the DB's behavior.
4. **Invariant involving multiple rows/transactions that must be equivalent to serial processing?** Evaluate `SERIALIZABLE`, appropriate constraints, and full retry handling.
5. **Data is allowed to change between two reads?** Accept `READ COMMITTED` and reflect it clearly in the API contract without assuming data stays constant.

## 11. Common Misconceptions

- **"`READ COMMITTED` means reading committed data, so results are always consistent throughout the transaction."** Incorrect: it prevents dirty reads, but two `SELECT` statements can use two different snapshots.
- **"Just wrapping two `SELECT` statements in `BEGIN/COMMIT` makes them read the same value."** Incorrect if the isolation level still allows non-repeatable reads.
- **"Increasing isolation is enough to prevent all concurrency bugs."** Incorrect: business invariants, write skew, deadlocks, retries, and write-decision atomicity still matter.
- **"Locks and MVCC are the same mechanism."** Incorrect: MVCC allows reading appropriate versions; row locks coordinate conflicting operations. They can be combined differently across DBMSs.
- **"A read in PostgreSQL `READ COMMITTED` can see an uncommitted value."** Incorrect: the phenomenon under discussion uses T2's **committed** value.
- **"A JPA entity returning unchanged on re-read means the DB is at `REPEATABLE READ`."** Not necessarily: the persistence context cache can prevent the second read from hitting the DB.
- **"`REPEATABLE READ` always gives the latest data."** Incorrect: the repeatable value is often an older—yet transaction-consistent—version.

## 12. Practical Conclusion

A non-repeatable read describes **a transaction receiving different versions of the same row across two reads** after another transaction updates and commits. In PostgreSQL, this can occur at `READ COMMITTED` due to statement-level snapshots, whereas regular reads in `REPEATABLE READ` share the transaction snapshot and do not experience this phenomenon.

When building persistence boundaries in Java, decide **whether the business needs a stable snapshot or a write step protected from concurrent changes**. Choose isolation levels, conditional queries, row locks, or optimistic locking according to the exact invariant; then verify with two real connections, a controlled commit schedule, and direct observation of DBMS behavior. Read stability is a necessary guarantee in certain flows, but **transaction-wide correctness** also depends on how the application coordinates reading, deciding, and writing data.
