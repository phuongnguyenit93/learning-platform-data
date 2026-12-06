# Why Same-Named Isolation Levels Still Require Checking Each DBMS's Behavior

Two database management systems both supporting `READ COMMITTED` or `REPEATABLE READ` does not mean two applications will observe the same outcome when transactions run concurrently. An isolation level name describes a **behavioral guarantee level**, whereas the implementation may rely on locks, data versioning (MVCC), snapshots, range locks, or conflict-detection mechanisms. One DBMS may prevent a phenomenon that the isolation level name allows under traditional interpretations; another may block queries or require retrying transactions.

For Java applications, these differences directly affect business correctness: the exact same code checking inventory, booking schedules, or transitioning states can work in a test environment yet violate business conditions when changing the DBMS or configuration. This lesson belongs to the **Isolation** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, focusing on how to interpret isolation level names, verify actual results, and design appropriate persistence boundaries.

## 1. What Does an Isolation Level Name Tell Us?

*Isolation* is the **I** in ACID. Its purpose is to control what a transaction can observe while other transactions are reading or writing. Common terms:

| Phenomenon | Two-transaction example | Risk |
| --- | --- | --- |
| **Dirty read** | A reads a value B modified before B commits; afterward B rolls back. | A uses data that never became official state. |
| **Non-repeatable read** | A reads a row; B updates the row and commits; A re-reads the same row and sees a different value. | Two reads with the same condition return different results. |
| **Phantom read** | A counts rows matching a condition; B inserts/deletes a matching row and commits; A recounts and sees the row set changed. | Predicate/set queries return different counts. |
| **Lost update** | A and B both read a value, each computes a new value, and both overwrite based on the old value. | A business update is lost; protection depends on update style and DB. |
| **Write skew** | A and B both read a multi-row condition and update **two different rows**; both commit, breaking the shared condition. | Not necessarily a write conflict on the same row, so single-row locks are insufficient. |

Under the classical presentation of the four SQL isolation levels, the orientation table below applies. "Possible" does not mean every DBMS allows that phenomenon to occur:

| Level name | Minimum meaning commonly taught | What cannot be concluded from the name |
| --- | --- | --- |
| `READ UNCOMMITTED` | Allows weak read phenomena, including dirty reads under the traditional model. | Some real DBs still **do not** allow reading uncommitted data. |
| `READ COMMITTED` | Prevents dirty reads; each read only sees committed data per DB rules. | Whether two `SELECT`s in the same transaction share a snapshot; whether reads lock or use versions. |
| `REPEATABLE READ` | Prevents dirty reads and non-repeatable reads per traditional classification. | Whether phantoms or write skew are prevented; how regular `SELECT` differs from `SELECT ... FOR UPDATE`. |
| `SERIALIZABLE` | **Committed** transactions must produce results equivalent to a valid serial execution schedule. | Whether the DB blocks via locks or lets transactions run and aborts one; whether errors surface on read, write, or commit. |

**Snapshot isolation (SI)** is an important mechanism, though not one of the four SQL level names above. A transaction typically reads a stable snapshot and writing to the same row can trigger conflicts; however, two transactions updating different rows can still cause **write skew**. Therefore, **a stable snapshot is not automatically synonymous with serializable**.

The definition "serial equivalent" does not guarantee every transaction succeeds: the DBMS may proactively abort a transaction to preserve isolation. Applications must handle aborts and retry *the entire transaction* when appropriate.

## 2. Why Do Different Implementations Produce Different Behaviors?

Distinguish three core mechanisms:

1. **Locking:** read or write queries may acquire locks on rows, keys, or ranges, forcing other transactions to wait. When locks are released depends on the isolation level and operation type.
2. **MVCC and snapshots:** the database stores row versions so a query reads an appropriate version without necessarily blocking writers. Snapshots can be chosen **per statement** or **for the entire transaction**.
3. **Conflict detection / serializability checking:** the DB can monitor read–write dependencies and reject an update or abort a transaction at commit time so invalid schedules are not accepted.

```text
Two sessions A and B read/write concurrently
            |
            v
  Requested isolation level
            |
            v
  How the DB implements that level
   - Locks and lock duration
   - Statement-level vs. transaction-level snapshot
   - Conflict checks, range/predicate locks
            |
            v
  Actual observation
   - Do SELECT results change?
   - Must queries wait?
   - Is UPDATE/COMMIT rejected?
```

Therefore, verifying correctness must rely on **product specifications, versions, configurations, and concurrent run outcomes**, rather than stopping at reading an isolation level name or seeing JDBC return a corresponding constant.

## 3. Same Name, Different Behavior: Common DBMSs

The table below illustrates differences worth checking. These are observations about common mechanisms; exact behavior still depends on version, storage engine, SQL statement, and configuration.

| DBMS | Notable details |
| --- | --- |
| **PostgreSQL** | Requesting `READ UNCOMMITTED` actually operates as `READ COMMITTED`. `READ COMMITTED` uses a fresh snapshot per statement. `REPEATABLE READ` relies on a stable snapshot, sees no phantoms in regular queries, yet can still suffer write skew. `SERIALIZABLE` uses SSI to detect non-serializable schedules and can return error `40001`. |
| **MySQL / InnoDB** | `REPEATABLE READ` is typically InnoDB's default; **consistent reads** (regular `SELECT`s) use the snapshot established at the transaction's first consistent read. However, `SELECT ... FOR UPDATE` and writes read/lock against current state; next-key/gap locks affect range queries. `READ COMMITTED` typically takes a fresh snapshot per consistent read. |
| **SQL Server** | `READ COMMITTED` can read using locks or row versioning depending on database option `READ_COMMITTED_SNAPSHOT` (RCSI). `SNAPSHOT` is a distinct level, not synonymous with `REPEATABLE READ`. `SERIALIZABLE` typically uses range locks to protect predicates; lock waiting and errors differ from PostgreSQL SSI. |
| **Oracle Database** | `READ COMMITTED` provides statement-level consistent reads. `SERIALIZABLE` has transaction-consistent data visibility and can return `ORA-08177` when access cannot be serialized. Do not infer locking/conflict behavior from how PostgreSQL implements similarly named levels. |
| **SQLite** | Does not expose all four levels with the same semantics as the DBs above. In WAL mode, readers get snapshots while writers are serialized (only one writer at a time); upgrading an old read snapshot to a write transaction can return `SQLITE_BUSY_SNAPSHOT`. |

### 3.1. PostgreSQL: REPEATABLE READ Is Stronger Than the Classical Phenomenon Table in One Aspect, Weaker Than SERIALIZABLE in Another

In PostgreSQL, `REPEATABLE READ` keeps a stable snapshot within the transaction, so re-running a regular `SELECT COUNT(*) ...` will not see new rows committed by other transactions. However, two transactions can both rely on stale information to edit **different rows**, both commit, and break a condition across the whole dataset. This is why *seeing no phantoms* is not enough to conclude *serializability*.

With `SERIALIZABLE`, PostgreSQL tracks dangerous dependencies under SSI (*Serializable Snapshot Isolation*) and aborts a transaction when needed. An application receiving a serialization error must re-run reads and business decisions, not just repeat the final `UPDATE`.

### 3.2. MySQL/InnoDB: Regular SELECT Differs from Locking Read

In InnoDB, an unlocked `SELECT` is typically a **consistent read**, whereas `SELECT ... FOR UPDATE` is a **locking read**. Under `REPEATABLE READ`, two regular reads can see the same snapshot while a locking read checks fresher updated state, acquires locks, and may wait on another transaction. Therefore, do not state "every `SELECT` at REPEATABLE READ always sees the exact same data" without specifying the **type of SELECT**.

Model example:

```sql
-- In InnoDB, evaluate these statements inside an open transaction.
SELECT status FROM orders WHERE order_id = 10;
SELECT status FROM orders WHERE order_id = 10 FOR UPDATE;
```

When explaining why the two results can differ, check whether another writer committed in between, the read type, the index used, and when the snapshot was created. Next-key locking helps protect many range queries, yet still depends on access paths and isolation levels; do not conclude that every multi-row business condition is fully protected at `REPEATABLE READ`.

### 3.3. SQL Server: A Single Database Option Changes How READ COMMITTED Works

When `READ_COMMITTED_SNAPSHOT` is off, the standard implementation of `READ COMMITTED` uses shared locks for reads, which can block/wait on writers depending on timing. When RCSI is on, `SELECT`s at `READ COMMITTED` generally read the committed version as of statement start, reducing reader–writer contention. Both carry the name **READ COMMITTED**, yet blocking behavior, latency, and visibility timing differ.

This does not make RCSI a **whole-transaction** snapshot; it remains a statement-level snapshot. SQL Server's separate `SNAPSHOT` level has different rules and also requires checking `ALLOW_SNAPSHOT_ISOLATION`.

## 4. Experiment 1: Reading One Row Twice

To observe evidence instead of guessing from names, use two separate connections (**A** and **B**) on PostgreSQL. Prepare test data:

```sql
CREATE TABLE account_balance (
    account_id INT PRIMARY KEY,
    balance    INT NOT NULL
);
INSERT INTO account_balance (account_id, balance)
VALUES (1, 100);
```

Execute in this **exact order** (each session keeps its own connection/transaction):

| Step | Session A | Session B |
| --- | --- | --- |
| 1 | `BEGIN ISOLATION LEVEL READ COMMITTED;` | |
| 2 | `SELECT balance FROM account_balance WHERE account_id = 1;` → 100 | |
| 3 | | `UPDATE account_balance SET balance = 120 WHERE account_id = 1;`, then `COMMIT` if B opened a transaction; or run `UPDATE` in auto-commit. |
| 4 | Re-run `SELECT balance ...` → 120 in PostgreSQL `READ COMMITTED` | |
| 5 | `ROLLBACK;` | |

Reset `balance = 100`, then repeat in A with `BEGIN ISOLATION LEVEL REPEATABLE READ;`. At step 4, Session A still sees **100** from its initial snapshot. Other DBMSs may use locks and different wait times even when the final observed result looks similar.

To check **phantoms**, replace the single-row read query with:

```sql
SELECT COUNT(*) FROM account_balance WHERE balance >= 100;
```

Have B insert an account with `balance >= 100` and commit between the two counts. PostgreSQL `READ COMMITTED` can let the count increase; `REPEATABLE READ` keeps the count per the established snapshot. This test only checks *re-reading*, not two transactions concurrently updating based on the same condition.

## 5. Experiment 2: Write Skew That REPEATABLE READ Does Not Prevent

Suppose a hospital stipulates **a shift must always have at least one doctor on call**. Two doctors, A and B, are both on call. Each doctor is allowed to leave if at decision time at least two people are still on call.

```sql
-- PostgreSQL, run when no conflicting demo table exists.
CREATE TABLE shift_duty (
    doctor_id INT PRIMARY KEY,
    on_call   BOOLEAN NOT NULL
);
INSERT INTO shift_duty (doctor_id, on_call)
VALUES (1, TRUE), (2, TRUE);
```

Two sessions execute the following statements in **two concurrent transactions**. In each session, pause after the `SELECT` so **both definitely see 2 doctors on call** before allowing updates.



| Order | Session A (doctor 1) | Session B (doctor 2) |
| --- | --- | --- |
| 1 | `BEGIN ISOLATION LEVEL REPEATABLE READ;` | |
| 2 | `SELECT COUNT(*) FROM shift_duty WHERE on_call = TRUE;` → 2 | |
| 3 | | `BEGIN ISOLATION LEVEL REPEATABLE READ;` |
| 4 | | `SELECT COUNT(*) FROM shift_duty WHERE on_call = TRUE;` → 2 |
| 5 | `UPDATE shift_duty SET on_call = FALSE WHERE doctor_id = 1;` | |
| 6 | | `UPDATE shift_duty SET on_call = FALSE WHERE doctor_id = 2;` |
| 7 | `COMMIT;` | |
| 8 | | `COMMIT;` |

In PostgreSQL `REPEATABLE READ`, **both transactions can commit** because each updates a different row. Result:

```sql
SELECT doctor_id, on_call FROM shift_duty ORDER BY doctor_id;
-- 1 | false
-- 2 | false
```

The business condition is violated even though each individual transaction read unchanging data within its own transaction. This is **write skew**: two decisions depend on the same dataset while their write regions do not overlap.

Reset both rows to `TRUE`, then run **the exact same interleaved schedule** with `BEGIN ISOLATION LEVEL SERIALIZABLE;` in both sessions. With PostgreSQL, one transaction will be rejected due to serializable conflict (typically SQLSTATE `40001`, which can appear on the write statement or `COMMIT`). When a transaction fails, roll back and retry from the beginning. On retry, the transaction will see only one doctor remaining on call and must not approve leaving.

Do not mechanically expect "error `40001` will definitely occur" on every DB: another DBMS might **block** one of the transactions, detect a deadlock, or execute a different snapshot/locking mechanism. That is precisely the behavior to measure and cross-check against your DB's documentation.

**Note on constraints:** `CHECK (on_call = TRUE)` on individual rows cannot express "at least one row has `on_call = TRUE`." Consider designing a representative shift row to lock, explicit locking, or database-controlled data constraints/workflows if you want to protect the rule without relying on every caller running the same query pattern.

## 6. How to Test Behavior Meaningfully?

A meaningful concurrency test must specify **the interleaved schedule of individual statements**, not merely run two SQL blocks close in time. If B finishes before A starts reading, write skew will not reproduce. Use two independent sessions, place pause points at steps, and record outputs, wait times, and actual errors.

Experimental checklist:

1. **Lock down the environment:** DBMS name, version, storage engine, WAL or row versioning mode, database- and session-level isolation settings.
2. **Lock down transaction boundaries:** use two genuinely separate connections; know whether `autoCommit` is on/off; begin and end transactions at explicit points.
3. **Lock down the read statement:** regular `SELECT`, `SELECT ... FOR UPDATE`, index lookup vs. full scan can trigger different mechanisms.
4. **Lock down the interleaved schedule:** A reads → B reads → A writes → B writes → commit; for non-repeatable/phantom tests, B must commit **between A's two reads**.
5. **Record both successes and failures:** read values, which operation blocked, timeouts, deadlocks, serialization failures, or commit errors.
6. **Reset data before the next run:** run under each isolation level; repeat as needed because schedulers and lock acquisition timing affect outcomes.

You can check the selected transaction level with appropriate tools:

```sql
-- PostgreSQL: current isolation value.
SHOW transaction_isolation;

-- MySQL/InnoDB (versions supporting this variable):
SELECT @@transaction_isolation;
```

In SQL Server, check both database settings like `READ_COMMITTED_SNAPSHOT` and session level; in SQLite, check journal mode, shared-cache, and how connections are opened. An isolation label in logs **does not replace** measuring actual behavior. When testing, also inspect lock wait, timeout, and retry policies because they are key parts of user-facing behavior.

### Summary Table from Experiments

| Scenario | What can be observed | What to verify on target DB |
| --- | --- | --- |
| A reads a row, B modifies and commits, A re-reads | Value changes or stays the same | Statement vs. transaction snapshot; whether locks hold until transaction end |
| A counts a set, B inserts matching row, A recounts | Phantom appears or not | Snapshot, range locking, and read statement type |
| A/B read same condition then write different rows | Both commit, one waits, or one aborts | Whether write skew / serialization anomalies are genuinely prevented |
| A/B both modify the same row | Lock wait, update conflict, deadlock, or overwrite | How DB handles lost updates and write conflicts; whether `version` column is needed |
| A uses `SELECT ... FOR UPDATE` | Reads latest data per DB rules; may wait/lock | Lock type, lock scope, release point, and difference from regular `SELECT` |

## 7. Designing Transaction Boundaries in Java

JDBC provides constants `Connection.TRANSACTION_READ_COMMITTED`, `TRANSACTION_REPEATABLE_READ`, and `TRANSACTION_SERIALIZABLE`. They express the **requested level**, not confirmation that every DB handles predicates, phantoms, or write skew identically. You can check support via `DatabaseMetaData.supportsTransactionIsolationLevel(...)` and read the configured level via `getTransactionIsolation()`; even then, test actual behavior.

The example below uses **PostgreSQL** and the shift rule from earlier. The service acquires a connection from `DataSource`, requests `SERIALIZABLE`, reads the on-call count, updates one person, and commits. If serialization failure `40001` occurs, the entire decision is recomputed in **a fresh transaction**.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ShiftService {
    private final DataSource dataSource;

    public ShiftService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean leaveShift(int doctorId) throws SQLException {
        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // Each attempt uses a fresh connection and a fresh transaction.
            try (Connection c = dataSource.getConnection()) {
                // Set isolation before the transaction's first SQL statement.
                c.setTransactionIsolation(Connection.TRANSACTION_SERIALIZABLE);
                c.setAutoCommit(false);

                try {
                    int onDutyCount;
                    try (PreparedStatement ps = c.prepareStatement(
                            "SELECT COUNT(*) FROM shift_duty WHERE on_call = TRUE");
                         ResultSet rs = ps.executeQuery()) {
                        rs.next();
                        onDutyCount = rs.getInt(1);
                    }

                    if (onDutyCount <= 1) {
                        c.rollback();
                        return false;
                    }

                    int affected;
                    try (PreparedStatement ps = c.prepareStatement(
                            "UPDATE shift_duty SET on_call = FALSE " +
                            "WHERE doctor_id = ? AND on_call = TRUE")) {
                        ps.setInt(1, doctorId);
                        affected = ps.executeUpdate();
                    }

                    if (affected != 1) {
                        c.rollback();
                        return false;
                    }

                    c.commit();
                    return true;
                } catch (SQLException failure) {
                    boolean rolledBack = true;
                    try {
                        c.rollback();
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                        rolledBack = false;
                    }

                    // PostgreSQL: only retry a transaction confirmed to have
                    // failed due to a serialization conflict.
                    if (rolledBack
                            && "40001".equals(failure.getSQLState())
                            && attempt < maxAttempts) {
                        continue;
                    }
                    throw failure;
                }
            }
        }
        throw new IllegalStateException("Maximum retry attempts exceeded");
    }
}
```

In this example, if two doctors request leave concurrently, one transaction may be aborted; the loop re-runs all steps: reading the count, checking the condition, and updating. If only one person remains on call after the first commit, the retry returns `false`. The code treats `40001` as retryable **under PostgreSQL conventions**; deadlocks, connection drops, and ambiguous commit failures need separate policies.

Practical deployment requirements:

- **Ownership boundary:** only the layer owning transaction management decides `setAutoCommit(false)`, `commit`, `rollback`, and isolation changes. If the transaction is owned by Spring or a caller, do not mutate isolation on a shared connection yourself.
- **No pre-commit side effects:** each retry re-executes the logic. If the loop sends emails, charges via an external API, or directly publishes an event, retries can create duplicate effects. Separate side effects with an outbox or appropriate idempotency mechanisms.
- **DB-specific error classification:** SQLSTATE `40001` is an example for serialization failure in PostgreSQL. Other DBs and drivers have different error codes, deadlocks, and commit behaviors; do not apply a generic classifier without testing.
- **No infinite loops:** bound retry counts, monitor conflict counts, and set appropriate notification/retry-delay policies. If the connection drops after sending `COMMIT`, the commit outcome may be unknown; check via business/idempotency keys before re-executing.
- **Cost and lock contention:** `SERIALIZABLE` can increase lock waits, deadlocks, or transaction abort rates depending on the DB. For write-heavy systems, measure on representative workloads instead of picking the highest level mechanically.

With Spring, `@Transactional(isolation = Isolation.SERIALIZABLE)` only works as expected when the transaction manager actually applies that level for **a new transaction**. A method joining an existing transaction may inherit the outer transaction's level; validation settings can catch mismatches. Retries must wrap the start of a new transaction, not merely a repository call inside a transaction already marked rollback-only.

## 8. Choosing a Solution Based on Business Invariants

Instead of starting with "should I use `REPEATABLE READ` or `SERIALIZABLE`?", state the **invariant**: what must never be false after transactions commit?

| Invariant / Need | Potentially suitable approach | What must be verified |
| --- | --- | --- |
| Non-negative balance on debit | `UPDATE ... SET balance = balance - ? WHERE id = ? AND balance >= ?` and check updated row count; transaction across related entries | Atomic update condition, locks, concurrency errors, and whether both entries commit together |
| No duplicate records with same business key | `UNIQUE` constraint combined with duplicate-key handling or deliberate upsert | Key covers the exact invariant; handle race when checking existence before insert |
| At least one person on call per shift | True serializability, locking a representative row, or DB-protected sync workflow | Write skew with two different rows; all writers follow the rule |
| Update row only if no one else modified it | `version` column with `UPDATE ... WHERE id = ? AND version = ?` | Detect `affected rows = 0`, reload data, and report conflict |
| Consistent read list across multiple queries | Appropriate snapshot transaction or combined query, depending on requirements | Whether holding a snapshot prolongs transactions/impacts resources; whether serializability is needed for subsequent writes |

Example of an atomic conditional update:

```sql
UPDATE account_balance
SET balance = balance - 30
WHERE account_id = 1 AND balance >= 30;
-- Application checks updated row count: 1 means success,
-- 0 means insufficient balance or account not found.
```

This is safer than "`SELECT balance`; compute in Java; `UPDATE balance = read_value - 30`" against the risk of overwriting a concurrent update on the same row. Still, if the workflow is transferring money between two accounts, you must place the related operations in **one transaction** and define conflict handling.

## 9. Practice Questions

**Question 1.** Two `SELECT COUNT(*)` calls in PostgreSQL `REPEATABLE READ` always return the same record set per snapshot; does that guarantee two transactions relying on that count cannot violate "at least one person on call"?  
**Answer:** No. That is the write skew problem in section 5. A stable snapshot is insufficient to protect multi-row invariants.

**Question 2.** Two SQL Server environments both set session `READ COMMITTED`, but one enables `READ_COMMITTED_SNAPSHOT`. Can you infer they have identical read wait times when encountering a writer holding a lock?  
**Answer:** No. Lock-based reads and row versioning have different reader–writer behaviors; inspect settings and run concurrent tests.

**Question 3.** After a serialization error on `COMMIT`, the application only re-runs the `UPDATE` without re-running `SELECT COUNT(*)`. Does that preserve the shift business rule?  
**Answer:** No. The update decision must be recomputed from a fresh transaction and snapshot.

**Question 4.** In InnoDB `REPEATABLE READ`, why can `SELECT status ...` and `SELECT status ... FOR UPDATE` not observe data in the same way?  
**Answer:** The first is normally a snapshot-based consistent read, whereas the second is a locking read reading/locking current data. Inspect the exact version and interleaved schedule to explain results.

When changing databases, upgrading versions, or altering configuration, re-run concurrency experiments representing **real business invariants**. Isolation level names provide guidance; reliable evidence comes from interleaved transaction outcomes, how the DB manages locks/snapshots, and how the application responds to conflict errors.
