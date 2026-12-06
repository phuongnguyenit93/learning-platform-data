# Verifying Isolation Levels with Concurrent Execution Schedules

## 1. Why Must We Verify Using Execution Schedules?

A Java application may configure `READ COMMITTED`, `REPEATABLE READ`, or `SERIALIZABLE`, yet an isolation level name is useful only when we know **which concurrent access schedules are allowed and which must be prevented**. Running two queries sequentially on a single thread rarely exposes issues: anomalies emerge when multiple transactions interleave reads, writes, commits, or rollbacks.

For example, two requests both read "two doctors currently on call", and then each lets one doctor go off call. If both transactions commit, the system may end up with no one on call, even though each transaction checked the condition before writing. Seeing one transaction read a valid state does not prove the outcome **of multiple transactions running together** remains valid.

In the **Isolation** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, the goal is to verify transaction and concurrency control mechanisms at the persistence boundary: writing execution schedules, constructing two-connection experiments, distinguishing isolation issues from replication issues, interpreting commit/rollback outcomes, and choosing appropriate guarantees for Java business logic.

After this lesson, learners should be able to do four things:

1. Describe an execution schedule using read/write operations and commit boundaries.
2. Arrange an execution order explicit enough to reproduce non-repeatable read, phantom, read skew, or write skew.
3. Compare **what was configured** against **what the storage engine actually enforces**.
4. Verify business invariants and final outcomes, even when a transaction is aborted and must retry.

## 2. How to Read and Write an Execution Schedule

Let `T1` and `T2` be two transactions; `x`, `y` are data items. Notation:

| Symbol | Meaning |
| --- | --- |
| `B1` | Transaction T1 begins |
| `R1(x)` | T1 reads x |
| `W1(x = v)` | T1 writes x as v, possibly uncommitted |
| `C1` | T1 commits successfully |
| `A1` | T1 aborts or rolls back |
| `R2(x)`, `W2(x = v)` | Corresponding operations of T2 |

A schedule is an **interleaved ordering** of operations, not merely each transaction's list of commands. Example:

```text
T1: B1 -> R1(x=10) ----------- R1(x=11) -> C1
T2:        B2 -> W2(x=11) -> C2

Global order: B1, R1(x=10), B2, W2(x=11), C2, R1(x=11), C1
```

This schedule illustrates a **non-repeatable read** if both values were committed at the times they were read. To classify an anomaly accurately, specify **the values**, **commit timing**, **actual isolation level**, and **read path**.

Two schedules containing the same SQL statements in different orders can produce different outcomes. Therefore, a concurrency test should clearly specify the point where T1 must pause so T2 can run, resuming only once the condition is met.

### From Schedule to Evidence

Distinguish three levels of evidence:

- **Configured:** the application calls `setTransactionIsolation(...)` or declares `@Transactional(isolation = ...)`.
- **Observed:** logs show what T1 read, what T2 wrote, which commits/rollbacks succeeded, and the final values.
- **Verified guarantee:** observed results align with the DBMS's contract, and the schedule was genuinely sufficient to expose the anomaly under test.

A single run without an anomaly only proves **that particular run** did not encounter one. To conclude an isolation level prevents a phenomenon, combine documentation for the exact DBMS/version, test methodology, and multiple controlled execution schedules.

## 3. Distinguishing Anomalies Before Building Experiments

| Phenomenon | Minimal schedule | Key signal |
| --- | --- | --- |
| **Dirty read** | `W1(x=11) → R2(x=11) → A1` | T2 reads T1's data **before commit**; T1 may roll back |
| **Non-repeatable read** | `R1(x=10) → W2(x=11) → C2 → R1(x=11)` | T1 reads the same record twice; after T2 commits, the value changes |
| **Phantom** | `R1(P)=2 rows → W2(insert row matching P) → C2 → R1(P)=3 rows` | The set of rows matching a predicate changes between two reads |
| **Read skew** | `R1(old x) → W2(x,y) → C2 → R1(new y)` | T1 combines data from two points in time and may see a non-existent state |
| **Application-level lost update** | `R1(x=10), R2(x=10), W1(x=11), C1, W2(x=11), C2` | T2 uses a stale read value to overwrite T1's effect |
| **Write skew** | `R1(x,y), R2(x,y), W1(x), W2(y), C1, C2` | Two transactions modify **two different rows** based on a shared condition, breaking an invariant |

These are **illustrative schedules of what can happen**; the storage system may lock, force waiting, return committed versions, or reject a transaction so the requested schedule cannot finish as written.

In traditional SQL classification, READ UNCOMMITTED allows dirty reads; READ COMMITTED prevents dirty reads while allowing non-repeatable reads and phantoms; REPEATABLE READ prevents non-repeatable reads per standard classification; SERIALIZABLE aims to guarantee outcomes equivalent to a serial order. However, isolation level names do not fully describe all anomalies such as **write skew**, and individual DBMS implementations can be stronger than the minimum.

## 4. Experiment A: Non-Repeatable Read at READ COMMITTED

We use **PostgreSQL** as the reference DBMS for the experiments. In PostgreSQL, `READ COMMITTED` uses a snapshot of committed data per regular `SELECT` statement; thus two `SELECT` statements in the same transaction can see two different versions.

Prepare data (run once and commit before the experiment):

```sql
CREATE TABLE demo_balance (
    account_id TEXT PRIMARY KEY,
    balance BIGINT NOT NULL
);

INSERT INTO demo_balance(account_id, balance)
VALUES ('A', 100), ('B', 100);
```

Open **two separate sessions/connections** and execute in exact order:

| Step | Session T1: report | Session T2: transfer |
| --- | --- | --- |
| 1 | `BEGIN ISOLATION LEVEL READ COMMITTED READ ONLY;` | — |
| 2 | `SELECT balance ... WHERE account_id = 'A';` → **100** | — |
| 3 | Pause T1 | `BEGIN;` |
| 4 | — | `UPDATE demo_balance SET balance = 50 WHERE account_id = 'A';` |
| 5 | — | `UPDATE demo_balance SET balance = 150 WHERE account_id = 'B';` |
| 6 | — | `COMMIT;` |
| 7 | `SELECT balance ... WHERE account_id = 'B';` → **150** | — |
| 8 | `COMMIT;` | — |

T1 obtains 100 + 150 = **250**, whereas the sum of both accounts in every committed state of T2 is **200**. This is a **read skew** example combining two queries from two different snapshots; additionally, re-reading A after step 6 and seeing 50 demonstrates a **non-repeatable read**.

Change T1's isolation level to:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT balance FROM demo_balance WHERE account_id = 'A';
-- Let T2 transfer and COMMIT here.
SELECT balance FROM demo_balance WHERE account_id = 'B';
COMMIT;
```

In PostgreSQL, once T1's snapshot is formed on the first read, the read of B in the same transaction looks at that snapshot; T1 sees A=100, B=100. This protects **the internal consistency of the report**, yet **does not guarantee the snapshot reflects writes occurring after it was created**.

**Experimental pitfall:** if T2 commits **before** T1's first `SELECT`, both of T1's reads may see the new state. In that case the experiment failed to reproduce the schedule under test.

## 5. Experiment B: Phantom from a Conditional Query

Set initial data to two orders in `PENDING` status:

```sql
CREATE TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    status TEXT NOT NULL
);

INSERT INTO demo_orders(order_id, status)
VALUES (1, 'PENDING'), (2, 'PENDING');
```

Verification schedule:

```text
T1 (READ COMMITTED): BEGIN
T1: SELECT COUNT(*) FROM demo_orders WHERE status = 'PENDING'; -- 2
T2: BEGIN
T2: INSERT INTO demo_orders VALUES (3, 'PENDING');
T2: COMMIT
T1: SELECT COUNT(*) FROM demo_orders WHERE status = 'PENDING'; -- 3
T1: COMMIT
```

T1 never read uncommitted data. It saw **the set of rows matching the condition change** because T2 committed an additional row: that is a phantom.

When re-running with `REPEATABLE READ` on PostgreSQL, if T1 already obtained its snapshot before T2 inserted, both regular counts in T1 will see the same two old records. **Do not generalize** this snapshot rule to every DBMS solely from the name `REPEATABLE READ`.

## 6. Experiment C: Write Skew Without Dirty Reads

An on-call room has two doctors, `alice` and `bob`. The business invariant is **at least one person must always be on call**. Each doctor may request leave if more than one person is on call at check time.

Initialize state:

```sql
CREATE TABLE demo_doctors (
    doctor_id TEXT PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);

INSERT INTO demo_doctors(doctor_id, on_call)
VALUES ('alice', TRUE), ('bob', TRUE);
```

Both transactions T1 and T2 run PostgreSQL `REPEATABLE READ`:

| Step | T1 — Alice leaves | T2 — Bob leaves |
| --- | --- | --- |
| 1 | `BEGIN ISOLATION LEVEL REPEATABLE READ;` | `BEGIN ISOLATION LEVEL REPEATABLE READ;` |
| 2 | `SELECT COUNT(*) ... WHERE on_call = TRUE;` → **2** | — |
| 3 | — | `SELECT COUNT(*) ... WHERE on_call = TRUE;` → **2** |
| 4 | `UPDATE demo_doctors SET on_call = FALSE WHERE doctor_id = 'alice';` | — |
| 5 | — | `UPDATE demo_doctors SET on_call = FALSE WHERE doctor_id = 'bob';` |
| 6 | `COMMIT;` → succeeds | — |
| 7 | — | `COMMIT;` → can succeed |
| 8 | **Final check:** `SELECT COUNT(*) ... WHERE on_call = TRUE;` → **0** | |

Both transactions read snapshots with two doctors on call. They update **two different rows**, so snapshot-based PostgreSQL `REPEATABLE READ` does not necessarily detect a same-row write conflict. If both commit, the "at least one doctor on call" invariant is broken. This is **write skew**.

```mermaid
sequenceDiagram
    participant A as T1 - Alice
    participant DB as PostgreSQL
    participant B as T2 - Bob
    A->>DB: BEGIN REPEATABLE READ
    B->>DB: BEGIN REPEATABLE READ
    A->>DB: SELECT COUNT(on_call=true)
    DB-->>A: 2
    B->>DB: SELECT COUNT(on_call=true)
    DB-->>B: 2
    A->>DB: UPDATE alice=false
    B->>DB: UPDATE bob=false
    A->>DB: COMMIT
    DB-->>A: Success
    B->>DB: COMMIT
    DB-->>B: Can succeed at REPEATABLE READ
    Note over A,B: Final state can leave 0 on call
```

The dependency relationships here form a cycle:

- T1 read Bob's on-call status, yet T2 modified Bob's status. To explain the result in a serial order, there is a **read-before-write** relation from T1 to T2.
- T2 read Alice's on-call status, yet T1 modified Alice's status. Similarly, there is a relation from T2 to T1.

Both relations form a **cycle**, so a schedule where *both commit* with the result above cannot be a valid serializable schedule.

### Re-running at SERIALIZABLE

Repeat the exact experiment above, changing only both transactions to:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM demo_doctors WHERE on_call = TRUE;
-- If result > 1, update the corresponding doctor's row.
-- Only after both transactions have read, let them UPDATE and COMMIT.
```

PostgreSQL implements **Serializable Snapshot Isolation (SSI)**; in this competing write-skew schedule, the system must prevent **both transactions from committing together** in a non-serializable state. One transaction may receive `serialization_failure`, SQLSTATE **40001**, during execution or at commit. The application must roll back and **retry the entire transaction** to read the fresh state. After the other transaction commits, the retrying transaction sees only one doctor left on call and disallows the last doctor from leaving.

A retry that only re-runs the `UPDATE` while keeping `COUNT=2` from the old read is **wrong**. When encountering a serialization conflict, re-read the business condition in a new transaction.

> SERIALIZABLE guarantees a logical order equivalent to serial execution for committed transactions; it does not replace declaring business invariants. If another write path intentionally skips the "must keep someone on call" rule, even a serially running transaction can still break that rule.

## 7. A Java/JDBC Harness to Lock In the Exact Schedule

In the experiment above, if T1 reads and commits completely **before** T2 begins reading, write skew may not occur. We must deliberately ensure **both have read** before allowing updates. `Thread.sleep(...)` is not a reliable control: machine load, pooling, and network latency alter ordering.

`CyclicBarrier` ensures two workers advance past the read point only once both have reached it. Below is a harness using **two separate connections**, one connection per transaction. A `DataSource` is passed in and must point to a test PostgreSQL instance with table `demo_doctors` initialized.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public final class IsolationSchedule {
    private IsolationSchedule() {}

    public static List<String> run(DataSource dataSource, int isolation)
            throws Exception {
        CyclicBarrier bothHaveRead = new CyclicBarrier(2);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<String> alice = executor.submit(
                    () -> takeOffCall(dataSource, isolation, "alice", bothHaveRead));
            Future<String> bob = executor.submit(
                    () -> takeOffCall(dataSource, isolation, "bob", bothHaveRead));

            return List.of(
                    alice.get(20, TimeUnit.SECONDS),
                    bob.get(20, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
        }
    }

    private static String takeOffCall(
            DataSource dataSource, int isolation, String doctor,
            CyclicBarrier bothHaveRead) throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(isolation);
            connection.setAutoCommit(false);

            try {
                int onCall;
                try (PreparedStatement statement = connection.prepareStatement(
                        "SELECT COUNT(*) FROM demo_doctors WHERE on_call = TRUE");
                     ResultSet rows = statement.executeQuery()) {
                    rows.next();
                    onCall = rows.getInt(1);
                }

                // Force T1 and T2 to read before either UPDATEs.
                bothHaveRead.await(5, TimeUnit.SECONDS);

                if (onCall > 1) {
                    try (PreparedStatement update = connection.prepareStatement(
                            "UPDATE demo_doctors SET on_call = FALSE " +
                            "WHERE doctor_id = ? AND on_call = TRUE")) {
                        update.setString(1, doctor);
                        update.executeUpdate();
                    }
                }

                connection.commit();
                return doctor + ": COMMITTED";
            } catch (Exception failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                if (failure instanceof SQLException sql
                        && "40001".equals(sql.getSQLState())) {
                    return doctor + ": SERIALIZATION_FAILURE";
                }
                throw failure;
            }
        }
    }
}
```

Execute two independent runs, **resetting data to Alice=true and Bob=true before each run**:

```java
// Run 1: PostgreSQL REPEATABLE READ.
List<String> repeatableRead = IsolationSchedule.run(
        dataSource, Connection.TRANSACTION_REPEATABLE_READ);

// After restoring both doctors on_call = true:
List<String> serializable = IsolationSchedule.run(
        dataSource, Connection.TRANSACTION_SERIALIZABLE);
```

Check the outcome in a **new** transaction after both workers finish:

```sql
SELECT COUNT(*) AS on_call_count
FROM demo_doctors
WHERE on_call = TRUE;
```

Expectations for the described schedule and PostgreSQL:

- At `REPEATABLE READ`, two transactions updating two different rows can both `COMMIT`; remaining on-call count is **0**, illustrating write skew.
- At `SERIALIZABLE`, it must never happen that **both commit and 0 remain on call** from this schedule. Typically one worker receives `40001`; at least one doctor remains on call. The failed transaction must be retried to decide on a fresh snapshot.
- If a worker fails due to timeout, connection error, or unexpected deadlock, record **the exact error type** rather than lumping it together as proof of serializability.

The harness is a schedule illustration tool. For reliable automated CI tests, add a reset step in its own transaction, assert initial state, assert both **outcomes** and **final invariant**, capture logs, and apply timeouts. Do not assume scheduler ordering of the two workers is fixed.

## 8. Lost Updates and Verifying the Write Point

Not every concurrency problem is solved by blindly "raising the isolation level." Consider a counter `views = 10`:

```text
T1: SELECT views -> 10
T2: SELECT views -> 10
T1: UPDATE counters SET views = 11 ...; COMMIT
T2: UPDATE counters SET views = 11 ...; COMMIT
Final views = 11, despite two increment requests.
```

If T2 computes `11` in Java from the old read and then writes the constant `11`, T1's update is lost in business terms. In PostgreSQL `READ COMMITTED`, this schedule can occur because both `UPDATE` statements use application-computed values; the DBMS does not know the real intent was "add 1 twice."

If the business only needs atomic counter increments, a usually better solution is:

```sql
UPDATE counters
SET views = views + 1
WHERE counter_id = 'home';
```

If multiple fields must be read before deciding, you can use **optimistic locking**:

```sql
UPDATE counters
SET views = :new_value,
    version = version + 1
WHERE counter_id = :id
  AND version = :version_read;
```

If the updated row count equals **0**, a conflict occurred or data changed; the application must fetch the fresh state and re-decide per business rules. Experiments must record affected row counts and final values, rather than merely confirming the SQL "did not throw an error."

## 9. From Observed Schedules to Serializability

A schedule is called **serial** if all operations of each transaction execute contiguously without interleaving. A schedule is **serializable** if its effect is equivalent to a serial schedule under the model's definition.

To analyze a schedule, you can draw a **dependency graph** with transactions as vertices and ordering constraints from reads/writes as edges:

```mermaid
flowchart LR
    T1["T1 reads Bob, updates Alice"]
    T2["T2 reads Alice, updates Bob"]
    T1 -->|"T1 reads before T2 writes Bob"| T2
    T2 -->|"T2 reads before T1 writes Alice"| T1
```

In the write-skew example, both read–write dependency directions form a cycle, showing why **both committing** is incompatible with any valid serial order.

One distinction to note: classical **conflict serializability** graphs over operation schedules and dependency graphs for MVCC schedules are represented differently, particularly when versions and **read–write anti-dependency** edges participate. In practice, graph analysis helps explain root causes; conclusions about whether a mechanism prevents a schedule must still rest on the DBMS's isolation contract and experimental results.

**Serializable is not necessarily linearizable.** Serializable requires outcomes to fit some serial order; linearizability also constrains the real-time wall-clock order of operations. When an API requires a just-committed transaction to be immediately visible to all subsequent reads under a global real-time order, inspect read guarantees, replication, and the storage system's consistency model.

## 10. Do Not Equate Isolation with Replication Lag

Separate three problems:

| Observation | Possible cause | What to verify |
| --- | --- | --- |
| Two `SELECT`s in one transaction see two different committed values | Statement-level snapshot at `READ COMMITTED` | Actual isolation, transaction boundaries, and commit schedule |
| Two separate transactions both read a valid condition and write an invalid state | Write skew or concurrent check–write bug | Invariant, rows read/written, commit outcomes, isolation/constraints |
| Reading a replica misses data just committed on primary | Asynchronous replication or read path not guaranteeing read-your-writes | Read target, sync point, and applied version |

A `REPEATABLE READ` transaction on a lagging replica can read **consistently yet stale**. Raising isolation does not make a replica catch up to the primary. Conversely, routing all reads to the primary does not by itself prevent write skew if write transactions lack suitable concurrency control.

When designing Java persistence, specify separately **transaction invariants**, **snapshot visibility requirements**, and **data-source freshness requirements**.

## 11. Factors That Make Concurrency Tests Misleading

1. **Using the same connection for both T1 and T2.** A standard JDBC `Connection` is one transaction session, not two independently competing transactions.
2. **Forgetting `setAutoCommit(false)`.** When every statement auto-commits, the resulting schedule lacks the intended transaction boundaries.
3. **Establishing snapshots too late.** In PostgreSQL `REPEATABLE READ`, the snapshot is established when the transaction runs its first statement needing a snapshot; merely calling `BEGIN` on both sides does not guarantee they read the same state.
4. **Relying solely on `sleep` to order schedules.** Load and speed differences create uncontrolled races; use `CountDownLatch` or `CyclicBarrier` with timeouts and logging.
5. **Ignoring commit/rollback outcomes and SQLSTATE.** Checking only `SELECT` results easily overlooks that one transaction was aborted by the DBMS due to serialization or deadlock.
6. **Failing to reset data between runs.** Later test runs start from different state and no longer verify the same schedule.
7. **Reading results from a replica/cache.** Final numbers may not be synced yet, leading to wrong conclusions about primary transactions.
8. **Holding locks while waiting at a barrier.** Test schedules can self-deadlock or time out. Account for DBMS locking mechanics and place synchronization points appropriately.
9. **Confusing requested isolation with executed isolation.** PostgreSQL treats `READ UNCOMMITTED` as `READ COMMITTED`; SQL Server, MySQL InnoDB, and PostgreSQL make different locking/MVCC choices even under identical isolation labels.
10. **Assuming every conflict allows retrying just the last statement.** For serialization failures, retry **the entire transaction**, including reads and decisions; external non-DB effects must be idempotent or handled via appropriate patterns.

When using Spring, `@Transactional(isolation = ...)` only takes effect according to the transaction manager and actual call path; a method joining an existing transaction may inherit the prior isolation. Tests should verify the call passes through the proper proxy/interceptor, uses the right `DataSource`, and uses the right connection, rather than merely inspecting annotations.

## 12. Verification Workflow for a Real Business Requirement

**Step 1 — State the invariant or read requirement.** For example: "on-call doctor count after every commit must be at least 1", or "two values in the report must come from the same snapshot."

**Step 2 — Sketch a schedule that could break the requirement.** Specify which rows T1/T2 read, which rows they update, commit timing, and where both transactions must observe the old state.

**Step 3 — Pick the DBMS and document configuration.** Record version, storage engine, isolation level, transaction protocol, read method, row-versioning configuration, and replica topology if any.

**Step 4 — Orchestrate the schedule using two real connections.** Use barriers/latches to enforce the desired order, with timeouts and milestone logs. Avoid external API calls inside test transactions.

**Step 5 — Record three kinds of output:** values observed at each read, commit/rollback outcomes (and SQLSTATE), and final state after all transactions finish.

**Step 6 — Compare against the contract and test other levels.** On PostgreSQL, run the same write-skew scenario at `REPEATABLE READ` and then `SERIALIZABLE`; for multi-statement reports, test `READ COMMITTED` and `REPEATABLE READ`.

**Step 7 — Choose a verifiable solution.** If the invariant belongs to a single row, a conditional `UPDATE ... WHERE ...` or constraint may be simpler than complex locking. If the invariant spans multiple rows, consider appropriate locks, data restructuring, physical constraints, or `SERIALIZABLE` with retries.

**Step 8 — Turn into a regression test.** Assert the exact invariant and error-handling path; do not tie tests to random thread orderings or fixed sleep durations.

## 13. Self-Check Exercises

**Question 1.** T1 reads `price=100`. T2 updates price to 120 and commits; T1 re-reads price as 120. All data T1 read was committed. Is this a dirty read or a non-repeatable read? What else would need to happen to call it a dirty read?

**Question 2.** T1 at PostgreSQL `REPEATABLE READ` reads two values and sees the same snapshot, yet the user says the info is "not updated." Is this enough to prove the isolation level is malfunctioning?

**Question 3.** In the two-doctor experiment, T1 and T2 at `SERIALIZABLE` both get `SELECT COUNT(*) = 2`. T1 commits; T2 gets error `40001`. Should you simply re-call `UPDATE bob SET on_call=FALSE`?

**Question 4.** A test spawns two threads and calls `sleep(100)` before `UPDATE`. Running 20 times shows zero write skew. Is that enough to prove the isolation level prevents write skew?

**Question 5.** Two counter-increment statements at READ COMMITTED both use `UPDATE counters SET views = views + 1` on the same row. Is this the same schedule as two requests reading `views=10` in Java and both writing `views=11`?

**Suggested answers:**

1. **Non-repeatable read.** A dirty read requires T1 to see T2's written value **while T2 has not yet committed** (and might roll back).
2. **No.** A consistent snapshot can be an older snapshot; check when the snapshot was created and whether reads hit the primary or a replica.
3. **No.** Retrying must open a new transaction, **re-read the on-call doctor count**, re-evaluate the condition, and write only if still valid.
4. **No.** Sleeping does not prove both transactions actually read before writing. Use a barrier after the read step and log milestones/commits.
5. **No.** `SET views = views + 1` lets the DB update from the row's value at the write point, whereas `SET views = 11` from an old Java calculation can overwrite another increment.

## Conclusion

Isolation levels must be verified through **controlled concurrent execution schedules**, not merely via configuration or single queries. For each scenario, record what both transactions read, what they write, how they commit or roll back, and **whether the final state preserves business invariants**. Use multiple connections, barriers, SQLSTATE checks, and post-commit assertions to turn concepts like non-repeatable read, phantom, and write skew into observable results.

In Java persistence design, pick isolation levels according to real requirements, verify on the target DBMS, and retry entire transactions upon serialization failures. When both replica freshness and write correctness are required, define those two contracts separately to avoid assuming a single isolation level solves every form of consistency.
