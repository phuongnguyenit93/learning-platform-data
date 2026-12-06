# Changes to the Matching Record Set (Phantom Read)

## Learning Objectives

After this lesson, learners can:

- Identify a **phantom read** when a transaction re-runs the same search condition and receives a different set of records because another transaction has committed.
- Distinguish phantom reads from **dirty reads**, **non-repeatable reads**, and changes made by the reading transaction itself.
- Construct a two-session PostgreSQL execution schedule to observe phantom reads at `READ COMMITTED` and contrast with `REPEATABLE READ`.
- Explain the role of snapshots, MVCC, predicates, indexes, and locks in result-set stability.
- Design transaction boundaries in Java for consistent reads while protecting business rules when multiple transactions concurrently check and write.

## 1. What Is a Phantom Read and Why Does It Appear?

Suppose a class-registration service has a `registration` table. A staff member opens a report of pending requests for a class:

```sql
SELECT id, student_id
FROM registration
WHERE class_id = 42 AND status = 'PENDING'
ORDER BY id;
```

The first time, the query returns two requests with `id = 101` and `id = 102`. While the staff member is still working within the same transaction, another request inserts request `id = 103` matching the same condition and executes `COMMIT`. If the staff member re-runs the exact same query and receives three rows, the result set has gained a row as if "appearing out of thin air" from the reader's initial perspective. That phenomenon is called a **phantom read**.

The core issue does not lie in the value of an individual row, but in **the set of rows matching a predicate**—that is, the query's filter condition. Between the two reads, another transaction can:

- `INSERT` a new row matching the condition, causing the result set to grow.
- `DELETE` a row currently matching the condition, causing the result set to shrink.
- `UPDATE` a row so that it **begins** or **stops** matching the condition, causing the row to enter or leave the result set.

A predicate can be `status = 'PENDING'`, `price BETWEEN 100 AND 200`, `created_at >= ...`, a combination of `AND/OR` conditions, or a condition in a query using `JOIN` and `EXISTS`. Phantom reads are not limited to indexed tables or `COUNT(*)` queries.

A phantom read is a phenomenon of **transaction isolation**. It can occur even when every SQL statement is valid, every transaction commits atomically, and no data is corrupted. The issue is that the reader expects a stable result set within the transaction scope while the isolation mechanism allows each read to see a different point in time.

In the `DATA_PERSISTENCE_FUNDAMENTALS` module, identifying phantom reads helps learners understand the relationship between data models, queries, isolation, concurrency control, and Java persistence boundaries. It also helps distinguish **transaction correctness** choices from **index performance optimization** choices.

## 2. Two-Transaction Model: Same Condition, Different Row Set

Notation:

- **T1**: transaction reading the registration report for class 42.
- **T2**: transaction creating an additional registration for class 42.
- **P**: predicate `class_id = 42 AND status = 'PENDING'`.
- **R(P, t)**: the set of rows seen by a read under P at time t, under the active isolation rules.

Scenario:

| Step | T1: report transaction | T2: registration creation transaction | Row set for P seen by T1 |
| --- | --- | --- | --- |
| 1 | `BEGIN` | | |
| 2 | `SELECT ... WHERE P` | | `{101, 102}` |
| 3 | | `BEGIN; INSERT ... id = 103` | |
| 4 | | `COMMIT` | |
| 5 | `SELECT ... WHERE P` again | | `{101, 102, 103}` |
| 6 | `COMMIT` | | |

If the isolation level allows T1 to observe T2's commit at step 5, we have:

\[
R(P, t_1) \neq R(P, t_2)
\]

Here, **P did not change** and both reads occurred inside **the same transaction T1**. The new element in the set is the "phantom". To conclude accurately, verify that row 103 came from a **different** transaction that committed between the two reads; T1 inserting a row itself and then reading the row it just inserted is normal behavior, not a phantom read caused by another transaction.

```mermaid
sequenceDiagram
    participant T1 as T1 - Report
    participant DB as Database
    participant T2 as T2 - Registration
    T1->>DB: SELECT PENDING orders for class 42
    DB-->>T1: 101, 102
    T2->>DB: BEGIN; INSERT order 103
    T2->>DB: COMMIT
    T1->>DB: SELECT again with same condition
    DB-->>T1: 101, 102, 103 (READ COMMITTED)
```

**Note:** the diagram illustrates the result under PostgreSQL's `READ COMMITTED`; a stronger isolation level can keep the visible set unchanged in T1. Both when each transaction starts and when the snapshot is established matter.

## 3. Reproducible Practice on PostgreSQL

### 3.1. Create the Table and Initial Data

Run the following block **once** on a test database. Do not run table-creation or data-deletion operations on production.

```sql
CREATE TABLE registration (
    id          BIGINT PRIMARY KEY,
    class_id    BIGINT NOT NULL,
    student_id  BIGINT NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('PENDING', 'APPROVED', 'CANCELLED')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO registration (id, class_id, student_id, status)
VALUES
    (101, 42, 9001, 'PENDING'),
    (102, 42, 9002, 'PENDING'),
    (201, 42, 9003, 'APPROVED'),
    (301, 99, 9004, 'PENDING');
```

There are four rows in the table, but only **101 and 102** satisfy predicate P. Row 201 has a different `status`; row 301 has a different `class_id`. These two rows illustrate that phantom reads relate to the *query predicate*, not that any change in the table's total row count automatically creates a phantom in the result under examination.

Open **two independent SQL sessions/connections**, called Session A and Session B. Execute the steps in exact order; do not run both blocks sequentially inside a single connection.

### 3.2. Session A — Keep the Read Transaction Open

```sql
-- Session A: step A1
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT id, student_id
FROM registration
WHERE class_id = 42 AND status = 'PENDING'
ORDER BY id;
-- Expected: 101, 102

SELECT COUNT(*) AS pending_count
FROM registration
WHERE class_id = 42 AND status = 'PENDING';
-- Expected: 2

-- Pause here. Run all of step B1 in Session B,
-- then return to Session A to execute step A2.
```

### 3.3. Session B — Insert a Row and Commit

```sql
-- Session B: step B1, run after A1 and before A2
BEGIN;

INSERT INTO registration (id, class_id, student_id, status)
VALUES (103, 42, 9005, 'PENDING');

COMMIT;
```

### 3.4. Session A — Re-read with the Same Condition

```sql
-- Session A: step A2, still inside transaction A1
SELECT id, student_id
FROM registration
WHERE class_id = 42 AND status = 'PENDING'
ORDER BY id;
-- Expected: 101, 102, 103

SELECT COUNT(*) AS pending_count
FROM registration
WHERE class_id = 42 AND status = 'PENDING';
-- Expected: 3

COMMIT;
```

**Observed result:** T1 re-ran the same `WHERE` and `ORDER BY` but received an additional row, 103. That is a phantom read. There is no dirty read because T2 committed before T1 saw 103. Each query execution in each step remains a valid operation; what is unstable is **the result across two statements within the same transaction**.

### 3.5. What If T2 Rolls Back?

Repeat on reset data, having T2 `INSERT` row 103 and then `ROLLBACK` instead of `COMMIT`. Session A does not see 103 in PostgreSQL `READ COMMITTED`. PostgreSQL does not expose uncommitted data to a normal reading session; this distinguishes phantom reads from dirty reads.

### 3.6. Variants: Rows Entering or Leaving the Condition

With the initial data, besides `INSERT`, T2 could use:

```sql
-- Row 201 originally did not match P, now enters the result set.
UPDATE registration
SET status = 'PENDING'
WHERE id = 201;

-- Or row 102 originally matched P, now leaves the result set.
UPDATE registration
SET status = 'APPROVED'
WHERE id = 102;

-- Or delete row 102 completely from the result set.
DELETE FROM registration WHERE id = 102;
```

These are **independent variants** to test after resetting data, not statements to run sequentially on the same dataset. In each variant, T2 must commit between T1's two runs of the same predicate. When an `UPDATE` affects an existing row, the observed phenomenon can simultaneously relate to non-repeatable read; the naming depends on whether we are tracking one specific row or **the entire set of rows matching the predicate**.

## 4. Distinguishing Phantom Reads from Similar Phenomena

| Phenomenon | What T1 observes | Core scenario | Difference |
| --- | --- | --- | --- |
| **Dirty read** | Sees an uncommitted value from T2 | T2 modifies a row, T1 sees the change, then T2 rolls back | Depends on **uncommitted** data; PostgreSQL does not allow dirty reads |
| **Non-repeatable read** | Re-reads the same row and sees a different value or row disappearance | T1 reads `registration.id = 101`; T2 updates `status` and commits; T1 re-reads | Tracks **a specific row** |
| **Phantom read** | Re-runs the same predicate and sees the row set grow or shrink | T2 inserts/deletes/updates a row into/out of `class_id = 42 AND status = 'PENDING'` | Tracks **the set of rows matching a condition** |
| **Read skew** | Combines reads from different points in time | T1 reads balance A, T2 transfers funds and commits, T1 reads B | Combining data from different snapshots may not represent a consistent state |

Three questions help identify a phantom read:

1. Did both reads take place **within the same transaction T1**?
2. Did T1 re-read **the same search condition**, while T2 modified relevant data and committed in between?
3. After T2's commit, did **the set of records T1 received** differ from the first time?

If you are merely looking at two page loads in **two separate HTTP requests**, that may simply be normal data change between two transactions. Do not call every result change a phantom read bug of a single transaction. Classifying a phenomenon must be tied to **transaction boundaries** and a specific isolation level.

## 5. How Do Snapshots, MVCC, and Isolation Levels Affect This?

PostgreSQL uses **MVCC (Multi-Version Concurrency Control)**: data can have multiple logical versions over a period of time, and a **snapshot** determines which versions are permitted to be seen. From there, isolation levels determine whether two reads in T1 share the same view of T2's commits.

### 5.1. PostgreSQL `READ COMMITTED`: Statement-Level Snapshot

This is PostgreSQL's default level. Each regular `SELECT` starts with a new snapshot, so the second statement can see changes committed by other transactions after the first statement. That is why the scenario in section 3 produces a phantom.

Importantly: **a single `SELECT` statement has a consistent snapshot at the statement level**. In the example, `SELECT COUNT(*)` by itself does not "count half old and half new" just because someone commits while the statement is running. The anomaly lies across **two consecutive read statements**, when the snapshot can change.

### 5.2. PostgreSQL `REPEATABLE READ`: Transaction-Stable Snapshot

At PostgreSQL's `REPEATABLE READ` level, the snapshot is established at the transaction's first statement that requires a snapshot and is reused for subsequent reads. T2 can insert and commit, yet T1 still sees the row set according to the old snapshot until T1 ends the transaction. PostgreSQL **prevents phantom reads at `REPEATABLE READ`** through this mechanism.

To test again, use the existing dataset after the previous example (which already has 103) and choose an unused ID (104). Session A:

```sql
-- Session A, step A1
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT id
FROM registration
WHERE class_id = 42 AND status = 'PENDING'
ORDER BY id;
-- Suppose current rows are: 101, 102, 103

-- After B has COMMITted, still in Session A:
SELECT id
FROM registration
WHERE class_id = 42 AND status = 'PENDING'
ORDER BY id;
-- Still: 101, 102, 103

COMMIT;

-- Only a new transaction sees committed changes:
SELECT id
FROM registration
WHERE class_id = 42 AND status = 'PENDING'
ORDER BY id;
-- 101, 102, 103, 104
```

Session B, run between A's two `SELECT` statements:

```sql
BEGIN;
INSERT INTO registration (id, class_id, student_id, status)
VALUES (104, 42, 9006, 'PENDING');
COMMIT;
```

In this test, T1 must run its first read **before** T2 commits so that T1's snapshot reflects the older state. Running only `BEGIN` without executing a snapshot-establishing statement before letting T2 commit can lead to a different result than expected.

### 5.3. PostgreSQL `SERIALIZABLE`: Correctness Stronger Than a Stable Snapshot

`SERIALIZABLE` aims for committed transactions to produce results equivalent to some serial execution order. PostgreSQL uses **Serializable Snapshot Isolation (SSI)** to track dependencies that could create non-serializable schedules and may abort a transaction with `SQLSTATE 40001` (`serialization_failure`). The application must be prepared to retry **the entire transaction**.

For the repeatable read-only transaction in the example, `REPEATABLE READ` is sufficient to keep the result set stable; you do not need to default to `SERIALIZABLE` for every report. However, when a transaction also **reads a condition and then writes based on the result**, a stable read isolation level does not necessarily protect business invariants (see section 7).

### 5.4. PostgreSQL Behavior Table

| Requested level | Phantom read between two regular `SELECT`s | How data is viewed | Notes |
| --- | --- | --- | --- |
| `READ UNCOMMITTED` | Possible | PostgreSQL executes as `READ COMMITTED` | PostgreSQL does not support dirty reads |
| `READ COMMITTED` | **Possible** | Statement-level snapshot | A commit between two statements can change the result set |
| `REPEATABLE READ` | **No** | Transaction-stable snapshot | Write anomalies such as write skew can still occur |
| `SERIALIZABLE` | **No among successfully committed transactions** | Snapshot and dependency checking | May need to retry transaction due to `40001` |

Do not apply this table verbatim to every DBMS. The SQL standard describes minimum phenomena allowed per isolation level; DBMSs implement them using different mechanisms, including MVCC, shared/exclusive locks, range locks, or key-range locks. For example, PostgreSQL prevents phantoms at `REPEATABLE READ` even though the standard allows phantoms at this level under certain minimal interpretations. When using MySQL/InnoDB, SQL Server, or Oracle, check **the specific isolation levels and read modes of that exact DBMS**.

## 6. Do Indexes and Locks Solve Phantom Reads?

### Indexes Make Queries Faster, Not Immutable Result Sets

We can add an index supporting the predicate:

```sql
CREATE INDEX idx_registration_class_status
    ON registration (class_id, status);
```

An index can help locate rows matching `class_id = 42 AND status = 'PENDING'` faster, depending on selectivity and execution plan. However, **an index does not change the snapshot or isolation level**. T2 can still insert a new row matching the predicate and commit; T1 at `READ COMMITTED` can still see the new row when re-running the query. An index is a **performance** tool, not a guarantee against phantom reads.

### `SELECT ... FOR UPDATE` Only Locks Matching Rows Already Read

A common misconception is that adding `FOR UPDATE` to the first query prevents T2 from inserting a new row matching the condition. In PostgreSQL, `SELECT ... FOR UPDATE` acquires row locks on the returned rows, but **does not automatically lock all future values of the predicate**. If no rows match the first time, there are no result rows to lock; another transaction can still insert a new row.

Example:

```sql
BEGIN;
SELECT id FROM registration
WHERE class_id = 42 AND status = 'PENDING'
FOR UPDATE;
-- Locks returned rows; does not lock an abstract "gap"
-- covering all ids that might be inserted later.
COMMIT;
```

**Do not** use `SELECT COUNT(*) ... FOR UPDATE` as a formula to lock a predicate: PostgreSQL does not allow applying `FOR UPDATE` row locks directly with aggregates that way. In other DBMSs, range locks or gap locks may behave differently depending on isolation level, indexes, and SQL statement type.

### Predicate Locks in SSI Are Not Like Blocking Every INSERT

PostgreSQL at `SERIALIZABLE` uses **predicate/SIREAD** locks/dependency markers to detect schedules at risk of being non-serializable. These markers do not act like write locks that immediately make T2 wait whenever inserting into a range T1 read. Instead, the engine may let operations proceed and then abort one transaction when it detects a dangerous dependency cycle. Therefore, catching the error and retrying at the application layer is an essential part of the solution.

## 7. When Phantom Reads Lead to Business Discrepancies

### 7.1. "Check First, Insert Later" Bug When Limiting Capacity

A class has a maximum of **3** approved registrations and currently has **2**. Two requests T1 and T2 concurrently process new registrations:

| Time | T1 | T2 |
| --- | --- | --- |
| 1 | `SELECT COUNT(*) WHERE class_id = 42 AND status = 'APPROVED'` → 2 | |
| 2 | | `SELECT COUNT(*) ...` → 2 |
| 3 | Checks `2 < 3`, sees space available | |
| 4 | | Checks `2 < 3`, also sees space available |
| 5 | `INSERT` an `APPROVED` registration | |
| 6 | | `INSERT` an `APPROVED` registration |
| 7 | `COMMIT` | `COMMIT` |

If both transactions manage to commit, the class has **4/3** registrations. This is a **read-then-write race condition**; it is closely related to a predicate's result set, but must be distinguished: the overbooking bug itself **does not require** T1 or T2 to perform two `SELECT` calls to observe a phantom read. It can exist even when each transaction in PostgreSQL `REPEATABLE READ` reads a consistent snapshot, because both transactions can read 2 and then insert **two different rows**. That bug belongs to write anomalies and invariant checking, typically analyzed as *write skew*.

Therefore, **preventing phantom reads is not enough to protect every invariant with multiple writers**. For capacity limits, we need a mechanism for both seat-claiming transactions to contend on **the same controlled resource**, or an isolation level guaranteeing serializability with retries.

### 7.2. Approach 1: Conditional Update on a Row Representing Capacity

One design approach is to store the maximum capacity and reserved count on **a single row for the class**:

```sql
CREATE TABLE class_capacity (
    class_id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    reserved INTEGER NOT NULL DEFAULT 0,
    CHECK (reserved >= 0 AND reserved <= capacity)
);

INSERT INTO class_capacity (class_id, capacity, reserved)
VALUES (42, 3, 2);
```

When approving a registration, all write flows must operate through that same row representing capacity:

```sql
BEGIN;

UPDATE class_capacity
SET reserved = reserved + 1
WHERE class_id = 42 AND reserved < capacity
RETURNING reserved;
-- One row returned: 1 seat reserved; no row: full.

-- Only insert the APPROVED registration when the UPDATE succeeded in reserving:
-- INSERT INTO registration (...) VALUES (...);

COMMIT;
```

`UPDATE` locks the row to be modified; competing updates are coordinated by PostgreSQL, and the condition `reserved < capacity` is checked according to the isolation level's execution rules. If the `UPDATE` returns no row, the application must reject the reservation and **not** execute `INSERT`. If the insert fails, roll back **the entire transaction** to restore the counter. Cancellations or class transfers must also update the counter under a single consistent convention to avoid data drift.

This is a **data model and write boundary** that protects the invariant, unlike merely trying to keep a reporting snapshot stable. Additionally, you should still use `UNIQUE` for rules expressible as uniqueness—such as one student having at most one registration per class if required by the business.

### 7.3. Approach 2: `SERIALIZABLE` with Whole-Transaction Retry

If multiple transactions concurrently check an aggregate condition and then write, PostgreSQL's `SERIALIZABLE` can detect non-serializable schedules and reject one transaction with `40001`. Java code must retry **the entire transaction**, including re-reading the condition and the write decision; re-running only the `INSERT` is not sufficient.

When retrying, consider max attempts, backoff, and request idempotency. Do not send emails, call payment APIs, or emit external events inside a retryable transaction unless deduplication protection is in place. For business logic with a simple rule protectable via a single conditionally updated row, approach 1 is often easier to observe and test; actual requirements dictate the solution.

## 8. Transaction Boundaries in Java Applications

### 8.1. Reading Multiple Queries with the Same Snapshot via JDBC

A report needs to both count and list pending registrations. At `READ COMMITTED`, if the two statements run on different snapshots, `COUNT(*)` may report 2 while the list has 3 elements. If the report must be consistent at a single point in time, both can be read within **one `REPEATABLE READ` transaction**, on the same `Connection`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

record PendingSnapshot(long count, List<Long> registrationIds) {}

public final class RegistrationReportRepository {
    private final DataSource dataSource;

    public RegistrationReportRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public PendingSnapshot readPendingSnapshot(long classId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ);
            connection.setReadOnly(true);
            connection.setAutoCommit(false);
            try {
                long count = countPending(connection, classId);
                List<Long> ids = findPendingIds(connection, classId);
                connection.commit();
                return new PendingSnapshot(count, List.copyOf(ids));
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    error.addSuppressed(rollbackFailure);
                }
                throw error;
            }
        }
    }

    private long countPending(Connection connection, long classId)
            throws SQLException {
        String sql = "SELECT COUNT(*) FROM registration "
                + "WHERE class_id = ? AND status = 'PENDING'";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, classId);
            try (ResultSet rs = ps.executeQuery()) {
                rs.next();
                return rs.getLong(1);
            }
        }
    }

    private List<Long> findPendingIds(Connection connection, long classId)
            throws SQLException {
        String sql = "SELECT id FROM registration "
                + "WHERE class_id = ? AND status = 'PENDING' ORDER BY id";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, classId);
            try (ResultSet rs = ps.executeQuery()) {
                List<Long> ids = new ArrayList<>();
                while (rs.next()) {
                    ids.add(rs.getLong(1));
                }
                return ids;
            }
        }
    }
}
```

Points to observe:

- Both `SELECT` statements run in **the same transaction**. If each call obtains a new connection or uses separate auto-commit, the consistent-snapshot assumption no longer holds.
- Set isolation before starting the transaction according to driver/DBMS guidance. `setReadOnly(true)` is a hint or requirement depending on driver and DB, **not** a replacement for isolation.
- Using parameters in `PreparedStatement` avoids concatenating input into SQL and supports safe querying. It **does not** by itself block phantoms.
- The snippet is meant to illustrate transaction and snapshot control; in production systems, the connection pool/transaction manager handles restoring connection properties, timeouts, and retries.

### 8.2. Spring: Placing Transactions at the Service Layer

In an application using Spring and an appropriate transaction manager, the boundary typically sits on a service method:

```java
@Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
public PendingSnapshot readPendingSnapshot(long classId) {
    long count = repository.countPending(classId);
    List<Long> ids = repository.findPendingIds(classId);
    return new PendingSnapshot(count, ids);
}
```

The repositories must participate in **the same transaction**. With default Spring AOP, calling a `@Transactional` method from the same object (`this.method()`) may bypass the proxy, causing the annotation not to take effect. `readOnly = true` is also not a guarantee protecting invariants for concurrent write operations.

### 8.3. Single Query, Multiple Queries, and Multiple Requests

If a report can be produced with **a single SQL statement**, PostgreSQL `READ COMMITTED` already provides a consistent snapshot at the statement level. This can be simpler and lighter than keeping a long transaction open across multiple `SELECT` statements. Conversely, when multiple SQL statements need the same data view, a transaction at an appropriate isolation level is the clear choice.

Do not hold a transaction open with a snapshot across multiple UI interactions or multiple HTTP requests just so the user sees an unchanging list. Long-running transactions can delay garbage collection of old versions and increase resource pressure. For continuously changing lists, clearly define whether the UI accepts real-time updates, use stable-key pagination, or generate a dedicated identified report snapshot when business requirements demand it. **Keyset pagination** can mitigate duplicate/missing rows caused by order shifts compared to offset pagination, but does not by itself guarantee the same snapshot across multiple requests.

## 9. Observing and Testing Phantom Reads Properly

A concurrency test needs to **control the ordering** of two transactions rather than relying purely on the chance of two threads running at the right moment. Create a deterministic dataset, use two connections, deliberately pause T1 between its two reads, let T2 write and commit, and then read again in T1.

| Test | T1 isolation level | T2 operation | Expected result |
| --- | --- | --- | --- |
| A | PostgreSQL `READ COMMITTED` | Insert new row matching P and commit between the two reads | T1 sees the new row on the second read |
| B | PostgreSQL `REPEATABLE READ` | Insert new row matching P and commit between the two reads | Both reads of T1 return the same row set |
| C | PostgreSQL `READ COMMITTED` | Insert then `ROLLBACK` | T1 does not see the uncommitted row |
| D | PostgreSQL `READ COMMITTED` | Insert a row **not** matching P and commit | T1's row set for P does not change due to this operation |
| E | Two read–write transactions at `REPEATABLE READ` | Both check capacity and insert different rows | Can break capacity invariant even without phantom reads inside each transaction |

When writing Java tests, you can use `CountDownLatch` or a test harness synchronization mechanism to hold T1 after the first `SELECT` and only let it perform the second read after T2 has committed. Each thread must have its **own connection**. Reset data before each run so results do not depend on previous runs; avoid using `Thread.sleep` to assume commit timing.

Optimizing SQL with indexes and `EXPLAIN` is for evaluating query plans, whereas testing phantom reads is for verifying **execution schedules and isolation**. Do not infer the absence of phantoms simply because a query runs fast, has an index, or a randomized test failed to reproduce the bug.

## 10. Scenario Exercises

**Scenario 1 — Result set change.** T1 starts a transaction in PostgreSQL `READ COMMITTED`, reads the ticket list `WHERE event_id = 7 AND paid = false`, and receives `{1, 2}`. T2 inserts ticket 3 with `paid = true` and commits. T1 re-runs the same query. Is there a phantom read this time?

**Scenario 2 — Row entering the predicate.** T1 reads the order list `WHERE status = 'PENDING'` containing `{10, 11}`. T2 updates order 12's status from `PAID` to `PENDING` and commits. T1 re-reads and gets `{10, 11, 12}`. Name the phenomenon and explain why an `INSERT` is not required to produce it.

**Scenario 3 — Choosing an isolation level.** A report needs to execute three separate `SELECT` statements within one request and the output must correspond to a single committed state. On PostgreSQL, is `READ COMMITTED` enough? Which level is generally suitable for this read-only scenario?

**Scenario 4 — Limiting to one ticket per person.** Two concurrent transactions check that no ticket exists for the same person for the same event and both insert. Does `REPEATABLE READ` always guarantee no duplicates? Propose at least one mechanism to enforce the rule directly in the database.

**Scenario 5 — Locking an empty result.** T1 runs `SELECT id FROM registration WHERE class_id = 50 FOR UPDATE` and receives **zero rows**. Does PostgreSQL block T2 from all inserts of registrations for class 50? Why?

### Suggested Answers

1. **No**, if T2 only inserted a ticket with `paid = true`, that ticket does not satisfy `paid = false`, so T1's result set does not change because of that operation. A change in the table is not automatically a phantom for every predicate.
2. **Phantom read**, because row 12 began satisfying the predicate and appeared in the result set after T2's commit. Phantoms do not have to come from `INSERT`; an `UPDATE` can also change the set of matching rows.
3. **Not sufficient** if the three `SELECT` statements must observe the same snapshot, because `READ COMMITTED` acquires a new snapshot for each statement. On PostgreSQL, `REPEATABLE READ` in a read-only transaction on one connection is usually suitable; you may also consider combining into one SQL statement if the business allows.
4. **No**. Two transactions can both see no ticket yet and then insert two different rows. A `UNIQUE (event_id, student_id)` constraint is a direct safeguard when the rule requires at most one ticket per person per event; handle unique violation errors at the application layer.
5. **No**. `FOR UPDATE` in PostgreSQL locks the rows actually selected; it does not automatically lock the predicate or an empty range representing all rows that could appear later.

## 11. Checklist for Applying to Real Systems

- [ ] Identify the exact **predicate** and business reason why a stable row set is needed.
- [ ] Confirm whether the reads belong to **one transaction** or multiple different requests/transactions.
- [ ] Know the DBMS, actual isolation level, and snapshot scope of each statement.
- [ ] Verify behavior with **two connections** and a controlled execution schedule.
- [ ] When **read-only**, consider a single SQL statement or a stable transaction snapshot according to the required consistency level.
- [ ] When **reading then writing**, protect invariants with constraints, conditional updates, appropriate locks, or `SERIALIZABLE` with retry.
- [ ] Do not treat indexes or `SELECT ... FOR UPDATE` on an empty set as a default solution to block phantoms.
- [ ] Bound transaction duration and monitor conflicts, retries, and side effects in Java production deployments.

**Takeaway:** A phantom read is when **the set of rows matching the same condition changes between reads within a transaction** due to committed changes from another transaction. PostgreSQL `READ COMMITTED` can allow that phenomenon; `REPEATABLE READ` keeps the result set on a stable snapshot. However, protecting **concurrent write rules** also requires invariant control at the data and transaction levels, even when the reader no longer sees phantoms.
