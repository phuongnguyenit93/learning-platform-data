# Turning Multi-Row Invariants into Protected Contention Points

In a database, a business rule sometimes depends on multiple rows simultaneously. For example, a shift must always have at least one doctor on call; a warehouse must maintain a minimum stock level; or a team may have at most one member holding the team lead role. Such rules are called **multi-row invariants** because their correctness depends on the combined state of multiple records.

Under **snapshot isolation**, each transaction can read the same consistent snapshot and then update different rows. Each transaction individually sees its operation as valid, yet when both commit, the combined state violates the business rule. This is the class of issue commonly known as **write skew**.

One way to address this is to turn the multi-row rule into a **protected contention point**: every transaction capable of altering the invariant must contend for the same coordination resource before checking and modifying data. This resource can be a guard lock row, a row storing an aggregate counter, or an equivalent serialization mechanism. As a result, decisions affecting the same invariant execute in order.

## 1. Multi-Row Invariants and Write Skew

Suppose a system manages on-call schedules for a team of doctors. The business rule is:

> Every team must always have at least one doctor on call.

The `doctor` table can store each doctor's on-call status:

| doctor_id | team_id | on_call |
|---:|---:|---|
| 101 | 7 | true |
| 102 | 7 | true |

Initially, team 7 has two doctors on call. T1 wants to take doctor 101 off call; concurrently, T2 wants to take doctor 102 off call.

Under snapshot isolation, both transactions can start from the same snapshot and both count two doctors on call. T1 updates row 101; T2 updates row 102. Because the two transactions modify different rows, they may produce no write conflict on the same row.

```text
Initial snapshot of both T1 and T2:
  Doctor 101: on_call = true
  Doctor 102: on_call = true
  Number of doctors on call = 2

T1                                      T2
----------------------------------------------------------------
Reads snapshot: 2 on call               Reads snapshot: 2 on call
Turns off doctor 101                    Turns off doctor 102
Writes row 101                          Writes row 102
COMMIT                                  COMMIT

Final state:
  Doctor 101: on_call = false
  Doctor 102: on_call = false
  Number of doctors on call = 0  <-- invariant violated
```

Each transaction relied on a valid snapshot and updated a separate row. However, the decision "can this person go off call?" depends on the entire set of doctors on call. Checking the count solely within each transaction's own snapshot is not enough to protect the invariant.

This is the difference between a same-row write conflict and a logical multi-row conflict. The DBMS can detect two transactions modifying the same row, yet not every write skew scenario triggers a direct write conflict.

## 2. The Idea: Create a Shared Resource That Transactions Must Contend For

Instead of letting each transaction merely inspect doctor rows and decide independently, create a coordination row for each team. For example:

```sql
CREATE TABLE team_guard (
    team_id BIGINT PRIMARY KEY,
    lock_version BIGINT NOT NULL DEFAULT 0
);
```

The `team_guard` row does not necessarily store business data. It represents the right to coordinate changes that could affect that team's invariant.

The mandatory protocol is:

1. The transaction identifies the team whose invariant must be protected.
2. The transaction acquires a lock on the team's coordination row.
3. Once it holds coordination rights, the transaction reads the relevant state and checks the invariant.
4. If the operation is still valid, the transaction updates the business rows.
5. The transaction commits and releases the coordination lock.

Because every transaction changing on-call status must lock the same `team_guard` row for team 7, only one transaction can pass through the check-and-update region at a time. The next transaction must wait for the previous one to commit or roll back before checking the new state.

```text
T1: acquires lock on team_guard(7)
    reads doctor statuses
    checks invariant
    updates doctor 101
    COMMIT, releases lock
                 |
                 v
T2:          acquires lock on team_guard(7)
             reads appropriate latest state
             checks invariant
             detects only 1 doctor remains on call
             rejects taking doctor 102 off call
```

A protected contention point turns a rule distributed across multiple rows into a single shared coordination point. It does not collapse the business data into a single row; it creates a point where transactions must agree on processing order.

## 3. Protecting the Invariant with a Coordination Lock Row

The following example illustrates using `SELECT ... FOR UPDATE` to lock a coordination row. The pseudocode assumes the DBMS supports this syntax and the transaction runs under `READ COMMITTED`, where the count query after acquiring the lock gets a fresh statement-level snapshot.

```sql
BEGIN;

-- Every on-call status change for team 7 locks this same row first.
SELECT team_id
FROM team_guard
WHERE team_id = 7
FOR UPDATE;

-- This query runs after acquiring the coordination lock.
SELECT COUNT(*) AS active_count
FROM doctor
WHERE team_id = 7
  AND on_call = TRUE;

-- Application checks the result:
-- If active_count <= 1 then ROLLBACK and reject taking the doctor off call.
-- If active_count > 1 then proceed to update.

UPDATE doctor
SET on_call = FALSE
WHERE doctor_id = 101
  AND team_id = 7
  AND on_call = TRUE;

COMMIT;
```

In a real application, check the row count affected by the `UPDATE`. If the doctor does not exist, does not belong to that team, or was changed by another operation, the application should roll back so the entire decision and update stay consistent.

The most important thing is **operation order**. The transaction must acquire the coordination lock before reading data to decide whether a change is permitted. If it reads and checks first and only then acquires the lock, two transactions can still both decide based on stale state.

### Conditions for the Coordination Lock Pattern to Be Effective

- Every write path capable of affecting the invariant must lock the same coordination row: APIs, background jobs, admin tools, imports, and batch jobs.
- Lock scope must match invariant scope. If the rule applies per team and per shift, the lock may need to be keyed by `(team_id, shift_id)`.
- The coordination row must exist before the transaction requests the lock. If the row is not found, never silently skip the locking step.
- Hold the lock until business changes commit or roll back. Do not release the lock between the check step and the update step.
- When a transaction needs to lock multiple coordination points, every transaction should acquire them in the same order to reduce deadlock risk.

## 4. Snapshot Isolation Requires Care When Using Lock Rows

A lock row does not automatically refresh the snapshot a transaction already holds. This is a critical point when implementing the coordination pattern in systems using snapshot isolation.

In DBMSs and isolation levels that use a fixed snapshot for the entire transaction, a transaction may have created its snapshot before waiting for the coordination lock. After acquiring the lock, a normal read query may still see the old snapshot per DBMS rules. In that case, the transaction could continue making decisions on stale data even though it waited for the previous transaction to release the lock.

Therefore, do not assume `SELECT ... FOR UPDATE` on a guard row alone suffices at every isolation level. Choose one of the following approaches based on your specific DBMS:

- Use `READ COMMITTED` with the lock-first workflow, then re-read the state with a new statement. In this model, the read statement after waiting on the lock can see commits completed before that statement began.
- Use `SERIALIZABLE` and handle serialization errors by retrying the entire transaction. The DBMS can reject an execution schedule not equivalent to a serial order.
- If using snapshot isolation, create an intentional write conflict on the guard row—such as incrementing `lock_version`—so concurrent transactions contend on updating the same row. Understand your DBMS's exact behavior and retry on conflict or serialization errors.

Example of updating a guard version:

```sql
BEGIN;

-- Every transaction changing on-call status updates the same guard row.
UPDATE team_guard
SET lock_version = lock_version + 1
WHERE team_id = 7;

-- After updating the guard successfully, check and update business data
-- according to the snapshot/locking rules chosen for the DBMS.

COMMIT;
```

Updating the same row creates an explicit write conflict point. A transaction may have to wait or be rejected when the guard version has changed since its snapshot. The application must recognize the corresponding error and rerun the entire transaction from the beginning with a fresh snapshot. The statement above only illustrates the conflict-creation mechanism; it does not replace verifying snapshot, locking, and retry semantics for the database product in use.

## 5. Alternative: Materialize the Invariant into an Aggregate Counter

If the invariant can be expressed as a number, that number can be stored on a coordination row and updated atomically alongside detail data. This is the **materialized aggregate** approach.

For the roster example, store the number of on-call doctors in `team_guard`:

```sql
CREATE TABLE team_guard (
    team_id BIGINT PRIMARY KEY,
    active_count INTEGER NOT NULL CHECK (active_count >= 1)
);
```

`active_count` is the number of doctors with `on_call = TRUE` in the team. The invariant "always at least one doctor on call" is turned into a local single-row invariant: `active_count >= 1`.

When taking a doctor off call, the application decrements the counter with a conditional statement:

```sql
BEGIN;

UPDATE team_guard
SET active_count = active_count - 1
WHERE team_id = 7
  AND active_count > 1;

-- If updated row count = 0:
--   Not permitted to reduce on-call count further; ROLLBACK and reject request.

UPDATE doctor
SET on_call = FALSE
WHERE doctor_id = 101
  AND team_id = 7
  AND on_call = TRUE;

-- If updated doctor row count != 1: ROLLBACK.
-- Rolling back also reverts the active_count change above.

COMMIT;
```

Both updates must be in the same transaction. If updating the counter succeeds yet updating the doctor row fails, rolling back reverts both. If updating the doctor row succeeds, the counter and detail data commit together.

When putting a doctor on call, the transaction must likewise increment the counter and update the detail row in the same transaction:

```sql
BEGIN;

UPDATE team_guard
SET active_count = active_count + 1
WHERE team_id = 7;

UPDATE doctor
SET on_call = TRUE
WHERE doctor_id = 102
  AND team_id = 7
  AND on_call = FALSE;

-- If doctor table does not have exactly one row updated: ROLLBACK.

COMMIT;
```

The update statements on the same `team_guard` row are coordinated by the database. The condition `active_count > 1` is evaluated when the update executes according to the DBMS's rules; a second transaction cannot rely on the same old counter value to decrement below the limit if the update executes under proper DBMS atomic semantics.

### What Does an Aggregate Counter Require?

- The initial value must match detail data. Include a backfill or reconciliation step when introducing the feature.
- Every insert, delete, or status change on doctors must update the corresponding counter in the same transaction.
- Handle repeated updates, missing rows, and retries to avoid incrementing/decrementing the counter twice.
- The `CHECK` constraint protects the counter value, but does not by itself prove the counter matches the actual row count. Consistency between the counter and detail data comes from the shared update protocol and transactions.
- Maintain a reconciliation job to detect discrepancies if data can be modified by tools outside the application flow.

## 6. Choosing a Lock Row or an Aggregate Counter?

Both approaches create a protected contention point, but serve different goals.

| Criterion | Coordination lock row | Aggregate counter |
|---|---|---|
| Additional data | A row representing the invariant scope | A row storing aggregate state |
| Business validation | Re-reads detail rows after holding coordination rights | Checks and updates counter with an atomic condition |
| Suitable when | Rules are complex and require reading substantial data to decide | Rules can be expressed as a count, sum, or quota |
| Cost | Transactions in the same scope must wait on the guard lock | Updates to the same counter serialize on that row |
| Primary risk | Reading stale snapshots if wrong isolation level or step order is used | Counter drifts from detail data if a write path bypasses the protocol |

If the condition is merely "quantity does not exceed limit", a conditional atomic update statement often fits very well. If the condition requires complex calculation across many rows, a coordination lock row helps transactions check sequentially. Both can also be combined: a guard lock for coordination and a counter for fast checks.

## 7. Contention Point Scope Determines Concurrency

If the entire system has only one global guard row, every transaction modifying any team's schedule must wait on all others, even when unrelated. This protects the invariant but unnecessarily degrades concurrency.

Create the contention point at the narrowest scope that still protects the exact invariant:

- If the invariant applies per team, use one guard per `team_id`.
- If the invariant applies separately per shift, lock by `(team_id, shift_id)`.
- If a transaction modifies two teams, it must lock both guards in a consistent order, such as ascending `team_id`.
- If two invariants share data, identify overlapping scopes and lock ordering so no conflicts are missed.

For example, T1 updates team 7 and team 9, while T2 updates team 9 and team 7. If T1 locks 7 then 9 while T2 locks 9 then 7, the two transactions can deadlock. If both always lock teams in ascending order, they contend in the same order.

## 8. The Cost of Intentional Serialization

Contention points reduce write skew risk by forcing related transactions to queue. This is an intentional trade-off: part of the work no longer runs in parallel, yet business decisions are protected in order.

Risks to manage:

- **Hot row:** a guard accessed too frequently can become a bottleneck.
- **Transactions holding locks too long:** slow queries or external service calls while holding a guard increase wait times for other transactions.
- **Deadlock:** a transaction locking multiple guards or rows in inconsistent orders can create wait cycles.
- **Retries:** `SERIALIZABLE` or conflict detection mechanisms can abort transactions; the application must retry the entire unit of work for retryable errors.
- **Missed write path:** even a single update job failing to follow the protocol can break the invariant.

To reduce these costs, scope guards precisely to the data boundary, keep transactions short, lock in a consistent order, and monitor wait times. Never hold locks while waiting on users or calling external APIs.

## 9. When to Use SERIALIZABLE Instead of Building a Custom Guard?

For some invariants, determining exactly which rows to lock is quite complex. For example, a rule may depend on a range query predicate, multiple tables, or a set of rows changing over time. If the DBMS supports true `SERIALIZABLE`, you can use that level to require schedules equivalent to a serial order. The DBMS can detect dependency conflicts and reject a transaction rather than allowing a violating outcome.

Conceptual flow example:

```text
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE
    Read relevant rows
    Check multi-row invariant
    Update data
COMMIT

If DBMS raises serialization error:
    ROLLBACK (or transaction already aborted)
    Retry entire transaction from the start with a fresh snapshot
```

`SERIALIZABLE` does not mean transactions will never fail. The DBMS may reject a transaction to preserve serializability; the application must handle and retry appropriately. Overhead and detection mechanisms depend on the product. An explicit guard row can be simpler to understand and more predictable for a clearly scoped invariant; `SERIALIZABLE` may fit better when data dependencies are broad or hard to model.

## 10. Process for Designing a Protected Contention Point

When encountering a multi-row business rule, follow this sequence:

1. **State the invariant precisely.** Example: "Every team and every shift must have at least one doctor on call." Define scope and edge cases.
2. **Find all operations that could break the invariant.** Include creates, deletes, status transitions, team transfers, imports, and background jobs.
3. **Identify a shared coordination point.** Choose an appropriate guard row, aggregate counter, lock resource, or serialization mechanism.
4. **Place the contention point before decision reads.** All involved transactions must acquire coordination rights before evaluating state.
5. **Perform check and update in the same transaction.** Leave no gap between checking and writing.
6. **Choose appropriate isolation level and snapshot semantics.** Verify how the DBMS handles locks, snapshots, write conflicts, and serialization errors.
7. **Handle retries and deadlocks.** Retry the entire transaction from the start, with bounded attempts and only for retryable errors.
8. **Audit every write path.** Ensure no job modifies detail data while bypassing the guard or counter.
9. **Monitor hotspots and reconcile.** Measure wait times, retry frequency, and aggregate data consistency.

## 11. Things to Remember

- Multi-row invariants can be violated by write skew even when transactions update different rows.
- Snapshot isolation gives each transaction a consistent snapshot, but does not automatically protect cross-row invariants.
- A guard row creates a shared contention point so related transactions must check and update sequentially.
- An aggregate counter turns a multi-row rule into a single-row condition protectable by atomic updates and constraints.
- Every write path must follow the same protocol; if one write path bypasses the coordination point, the invariant can still be broken.
- A lock row does not refresh snapshots across all DBMSs and isolation levels. Verify exact semantics, and consider `READ COMMITTED`, guard updates with write conflicts, or `SERIALIZABLE` with retries.
- A contention point should have the narrowest suitable scope to protect the invariant without serializing unrelated transactions.

Good design turns the decision "is changing this state allowed?" into an operation that can be explicitly coordinated. When every involved transaction must pass through the same protected contention point, the system can uphold multi-row invariants even under concurrent user operations.
