# Write Skew When Transactions Update Different Rows

**Write skew** is a concurrency anomaly in which two or more transactions read a shared state, each sees its own change as valid, and then update **different rows**. Because they do not directly overwrite the same row, the DBMS may allow all of them to commit under a snapshot-based isolation level. However, the final state violates a business rule that held true before the transactions began.

The tricky part of write skew is that each `UPDATE` statement can be valid, each row after updating can satisfy local row constraints, and there is no lost update on the same column. The bug only appears when looking at **the relationship across multiple rows**.

This lesson belongs to the **Concurrency Anomalies** chapter of **Database Transaction Concurrency**. The goal is to recognize multi-row invariants, write down interleaved schedules that can break invariants, understand why snapshot/repeatable read may not suffice, and then choose protection mechanisms and verify them intentionally.

## 1. Intuitive Example: At Least One Doctor Must Always Be On Call

Suppose two doctors, A and B, are currently on call. The business rule is that at any operational moment, at least one doctor must be on call.

| Doctor | Initial Status |
| --- | --- |
| A | On call |
| B | On call |
| Total | 2 |

Two requests to go off call arrive nearly simultaneously. A's request checks "is anyone else on call?" and sees B is on call. B's request also checks the same condition and sees A is on call. Each request concludes it can leave the shift:

- T1 changes A to off call.
- T2 changes B to off call.

The two transactions update two different rows. Both can commit; in the end, nobody is on call.

~~~text
Initially:
  A = ON
  B = ON
  invariant: A = ON OR B = ON

T1 reads: B is ON  -> lets A go off call
T2 reads: A is ON  -> lets B go off call

T1 writes: A = OFF
T2 writes: B = OFF

After commit:
  A = OFF
  B = OFF
  invariant is violated
~~~

This is a bug about **decisions based on a stale snapshot**, not an SQL syntax bug. T1's statement only updates row A; T2's statement only updates row B. Looking at each row individually, both new states look valid. The rule "at least one person on call" can only be evaluated by examining the set of rows.

## 2. Modeling Write Skew

### 2.1 Multi-Row Invariants

An invariant is a condition that must always hold in any state accepted by the system. In the example above:

\[
\text{onCallCount} = \sum_{d \in Doctors} \mathbf{1}(d.isOnCall)
\]

\[
\boxed{\text{onCallCount} \ge 1}
\]

Each transaction modifies one row, yet its decision depends on the total number of rows currently on call. Invariant scopes can include:

- **Single row:** e.g., an account's balance must be non-negative.
- **Uniqueness:** e.g., a seat has at most one active booking.
- **Multiple rows:** e.g., at least one doctor must remain on call, or total allocated budget must not exceed a limit.
- **Result set / predicate:** e.g., the number of staff on duty in a department must be at least one, even when rows may be inserted or deleted while the transaction is running.

Write skew commonly appears in multi-row or predicate invariants, where transactions read the same condition but write to separate rows.

### 2.2 Schema and Logic of the Two Transactions

~~~sql
CREATE TABLE on_call (
    doctor_id text PRIMARY KEY,
    is_on_call boolean NOT NULL
);

INSERT INTO on_call(doctor_id, is_on_call)
VALUES ('A', true), ('B', true);
~~~

Simple logic of the two transactions:

~~~text
T1:
  BEGIN
  count = SELECT count(*) FROM on_call WHERE is_on_call
  if count > 1:
      UPDATE on_call SET is_on_call = false WHERE doctor_id = 'A'
  COMMIT

T2:
  BEGIN
  count = SELECT count(*) FROM on_call WHERE is_on_call
  if count > 1:
      UPDATE on_call SET is_on_call = false WHERE doctor_id = 'B'
  COMMIT
~~~

If T1 and T2 start while both A and B are on call, each snapshot can return `count = 2`. T1 does not know T2's decision; T2 does not know T1's decision either. Both conditions evaluate to true under the snapshot each transaction read.

### 2.3 Interleaved Schedule That Produces the Bug

| Order | Transaction T1 | Transaction T2 | Observation |
| --- | --- | --- | --- |
| 1 | BEGIN REPEATABLE READ | | T1 begins |
| 2 | | BEGIN REPEATABLE READ | T2 begins |
| 3 | Count on-call doctors → 2 | | T1 sees two doctors on call |
| 4 | | Count on-call doctors → 2 | T2 also sees two doctors on call |
| 5 | UPDATE row A | | T1 only writes row A |
| 6 | | UPDATE row B | T2 only writes row B |
| 7 | COMMIT | | T1 commits |
| 8 | | COMMIT | T2 commits |
| 9 | Check total | | Result = 0, invariant is broken |

~~~text
T1: R(A=ON, B=ON) -------- W(A=OFF) ---- COMMIT
T2:       R(A=ON, B=ON) -------- W(B=OFF) ---- COMMIT
~~~

The fact that T1 and T2 read the same snapshot does not force them to write the same row. Write locks on A and B do not conflict, so a mechanism that only detects two writes on the same row is insufficient to spot the bug.

## 3. Distinguishing Write Skew from Lost Update

These two concepts are often confused because both stem from multiple transactions reading old data and then writing results.

### 3.1 Lost Update

Two transactions read and write the same data item:

~~~text
Initially: counter = 10

T1: reads counter = 10
T2: reads counter = 10
T1: writes counter = 11
T2: writes counter = 11

Result: counter = 11
Expected if incremented twice: counter = 12
~~~

One transaction's update caused the other transaction's update to be lost. Both directly contend on the same row/value.

### 3.2 Write Skew

Two transactions read the same dataset but write different rows:

~~~text
Initially: A=ON, B=ON

T1: reads A, B; writes A=OFF
T2: reads A, B; writes B=OFF

Result: A=OFF, B=OFF
Invariant A=ON OR B=ON is broken
~~~

| Aspect | Lost Update | Write Skew |
| --- | --- | --- |
| Data read | Usually the same row/value | Usually multiple rows or a predicate |
| Data written | Same row/value | Different rows |
| Final symptom | One update disappears | Each individual update remains intact, yet the overall invariant is wrong |
| Is same-row conflict detection enough? | May detect/resolve depending on mechanism | No; no common row is written |
| Example | Two counter increments both write 11 | Two doctors both go off call |

Not every update to different rows is write skew. Three elements are needed:

1. Transactions read the same data, predicate, or a related shared state.
2. Each transaction relies on that information to decide its update.
3. The separate updates, when both accepted, violate an invariant or yield a result not equivalent to serial execution.

"Writing different rows" alone is not enough to conclude write skew.

## 4. Why Can Snapshot-Based REPEATABLE READ Still Suffer from Write Skew?

### 4.1 What Does Repeatable Read Protect?

The name `REPEATABLE READ` might lead learners to think every transaction executes as if run serially. However, its exact meaning depends on the DBMS.

In PostgreSQL, `REPEATABLE READ` provides a stable snapshot for the transaction's queries. Repeated reads do not automatically see new commits made after the snapshot. PostgreSQL also detects and rejects certain conflicts when a transaction attempts to write a row already modified by another transaction after the snapshot.

However, a stable snapshot **does not prevent two transactions from updating different rows** based on the same shared condition. That is the exact opening for write skew.

### 4.2 Different Rows Mean No Direct Write-Write Conflict

- T1 reads A and B, writes A.
- T2 reads A and B, writes B.

The dependency graph has two edges:

- T1 reads B before T2 writes B: T1 → T2.
- T2 reads A before T1 writes A: T2 → T1.

~~~mermaid
flowchart LR
    A["T1"] -->|"T1 reads B before T2 writes B"| B["T2"]
    B -->|"T2 reads A before T1 writes A"| A
~~~

The cycle T1 → T2 → T1 shows that no serial order can explain both read/write decisions. Yet if you only check whether writes collide on the same row, you will see no conflict.

### 4.3 Comparing Isolation Levels in PostgreSQL

| Isolation Level | Snapshot and Related Behavior | Can Write Skew Occur? |
| --- | --- | --- |
| READ COMMITTED | Each `SELECT` gets its own snapshot; two transactions can read the same state before writing | Possible, if read-check-write logic is unprotected |
| REPEATABLE READ | Queries see a stable snapshot; write conflicts on the same row can cause one transaction to fail | **Yes**, when two transactions update different rows with a bidirectional dependency |
| SERIALIZABLE | Tracks dependencies to ensure committed transactions are equivalent to a serial schedule | Does not let both commit a non-serializable schedule; one side may receive a serialization error |

Do not infer that isolation level names have identical behavior across all DBMSs. PostgreSQL calls its snapshot isolation level `REPEATABLE READ`, whereas other DBMSs have different implementations and guarantees.

## 5. PostgreSQL Practice: Reproducing Write Skew

Use a test database and two independent `psql` sessions, A and B; do not run both transactions on the same connection.

### 5.1 Create Data

~~~sql
DROP TABLE IF EXISTS on_call;

CREATE TABLE on_call (
    doctor_id text PRIMARY KEY,
    is_on_call boolean NOT NULL
);

INSERT INTO on_call(doctor_id, is_on_call)
VALUES ('A', true), ('B', true);

SELECT * FROM on_call ORDER BY doctor_id;
~~~

The initial state has two doctors on call.

### 5.2 Session A

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT count(*)
FROM on_call
WHERE is_on_call;
-- Result: 2. Keep transaction open.
~~~

### 5.3 Session B

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT count(*)
FROM on_call
WHERE is_on_call;
-- Result: 2. Keep transaction open.
~~~

### 5.4 Update Different Rows

Return to Session A:

~~~sql
UPDATE on_call
SET is_on_call = false
WHERE doctor_id = 'A';

-- Do not commit yet, switch to B.
~~~

Session B:

~~~sql
UPDATE on_call
SET is_on_call = false
WHERE doctor_id = 'B';

COMMIT;
~~~

Return to Session A:

~~~sql
COMMIT;
~~~

Verify:

~~~sql
SELECT
    count(*) FILTER (WHERE is_on_call) AS active_doctors
FROM on_call;
-- Result: 0
~~~

Both transactions can commit under PostgreSQL `REPEATABLE READ`, while the invariant "at least one doctor remains on call" has been broken.

What proves write skew here: both sessions read 2 before the writes; A only modified row A, B only modified row B; neither transaction overwrote the other's update; both committed, leaving the on-call count at 0.

## 6. Fixing with SERIALIZABLE and Handling Serialization Errors

### 6.1 Re-run the Same Schedule under SERIALIZABLE

Reset data:

~~~sql
UPDATE on_call SET is_on_call = true;
~~~

Run Session A:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM on_call WHERE is_on_call;
-- 2
~~~

Run Session B:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM on_call WHERE is_on_call;
-- 2
~~~

Continue the same schedule: Session A sets A to false; Session B sets B to false; commit both sessions.

In PostgreSQL, Serializable Snapshot Isolation (SSI) detects dependency structures that cannot simultaneously exist in any valid serial outcome. **At least one transaction will fail to commit under this conflicting schedule**; it may receive SQLSTATE `40001` (`serialization_failure`).

The outcome may be that one side commits and the other rolls back. When the application retries the losing transaction, it reads the new state. If only one doctor remains on call, the retried transaction sees the condition is no longer satisfied and refuses to let the last person leave the shift.

Do not rely on a specific session always winning. The exact winner depends on scheduling and operation timing. What matters is preventing both transactions from committing a schedule that breaks the invariant.

### 6.2 Retries Must Re-run the Entire Transaction

Wrong:

~~~text
try:
    COMMIT
catch serialization_failure:
    retry COMMIT
~~~

It is also wrong to only re-run the `UPDATE` statement from the old decision. The `count > 1` decision was made from an old snapshot, so it must re-read and re-evaluate.

Correct pattern:

~~~text
function leaveOnCall(doctorId):
    for attempt in 1..MAX_ATTEMPTS:
        try:
            BEGIN ISOLATION LEVEL SERIALIZABLE

            activeCount = SELECT COUNT(*)
                          FROM on_call
                          WHERE is_on_call = true

            if activeCount <= 1:
                ROLLBACK
                return "Cannot leave shift: at least one on-call doctor is required"

            UPDATE on_call
            SET is_on_call = false
            WHERE doctor_id = doctorId
              AND is_on_call = true

            COMMIT
            return "Left shift"

        catch sqlState == "40001":
            ROLLBACK if transaction is still open
            if MAX_ATTEMPTS exhausted: report retryable error to caller
            wait backoff with jitter and restart from BEGIN
~~~

A transaction retry must include: opening a new transaction, re-reading state, checking the invariant, recomputing the decision, updating, and committing. Retries need a bounded attempt limit, backoff with jitter, and error classification. `40001` is retryable by strategy; the business error "this is the last doctor on call" must be returned to the caller rather than retried infinitely.

If the transaction has side effects outside the DB, ensure idempotency or use an outbox to avoid repeated side effects.

## 7. Ways to Prevent Write Skew

`SERIALIZABLE` is a general-purpose defense, though not the only option. Choose a mechanism based on invariant scope, contention level, locking overhead, and how data is modeled.

### 7.1 Lock a Guard Row

Create a row representing the rule "this team must keep at least one person on call." Every transaction wishing to change on-call status must lock the guard row **before reading the invariant**.

~~~sql
CREATE TABLE on_call_guard (
    team_id text PRIMARY KEY,
    lock_version bigint NOT NULL DEFAULT 0
);

INSERT INTO on_call_guard(team_id)
VALUES ('ER');
~~~

Flow per transaction:

~~~sql
BEGIN;

-- All operations changing the ER team's on-call schedule lock the same row.
SELECT team_id
FROM on_call_guard
WHERE team_id = 'ER'
FOR UPDATE;

-- Only read the invariant after acquiring the lock.
SELECT count(*)
FROM on_call
WHERE is_on_call = true;

-- Only let the current doctor go off call if count > 1.
UPDATE on_call
SET is_on_call = false
WHERE doctor_id = 'A';

COMMIT;
~~~

While A holds the guard lock, transaction B must wait before checking. After A commits, B acquires the lock and reads the updated state; if only one doctor remains on call, B must reject.

A guard row is meaningless if another write path bypasses the protocol. Every change path affecting the invariant must lock the guard row following the same rule and same order. You can encapsulate the logic in a stored procedure or restrict direct write permissions to reduce the risk of other code forgetting the lock.

### 7.2 Lock a Set of Rows with SELECT FOR UPDATE

For small, known datasets, you can lock the rows participating in the decision:

~~~sql
BEGIN;

SELECT doctor_id, is_on_call
FROM on_call
ORDER BY doctor_id
FOR UPDATE;

-- Recompute the on-call count after locking the row set.
SELECT count(*)
FROM on_call
WHERE is_on_call;

-- Only update if the invariant still holds.
COMMIT;
~~~

Two transactions both needing to lock these two rows will serialize at the lock-acquisition step. `ORDER BY` establishes a consistent lock acquisition order, reducing deadlock risk when locking multiple rows.

Drawback: locking a wide set of rows can reduce concurrency; locking existing rows does not necessarily lock new rows matching the predicate that might be inserted later. For invariants over dynamic sets, a guard row or `SERIALIZABLE` is usually easier to reason about.

### 7.3 Constraints or Data Modeling

If an invariant can be turned into a constraint, let the DB enforce it at the point of storage.

For example, each team has a `primary_on_call_doctor_id` column pointing to the doctor currently responsible. It can be designed so a team always has an active on-call owner; updating who is on call must replace the assignee in a single transaction.

Not every invariant can be expressed directly via `CHECK`. In PostgreSQL, `CHECK` constraints are designed for **per-row** expressions and cannot safely use subqueries to count other rows in the table. Choose data modeling, locks, unique/exclusion constraints, or triggers with proper concurrency control. A trigger that merely runs `SELECT COUNT(*)` without locking or serialization can still suffer from the same write skew.

### 7.4 Atomic Update on an Aggregate Row

If the business rule can be reduced to an aggregate row, conditional counter decrementing becomes simpler:

~~~sql
CREATE TABLE team_on_call_state (
    team_id text PRIMARY KEY,
    active_count integer NOT NULL CHECK (active_count >= 1)
);
~~~

Each time someone leaves a shift, the transaction updates the aggregate row:

~~~sql
UPDATE team_on_call_state
SET active_count = active_count - 1
WHERE team_id = 'ER'
  AND active_count > 1
RETURNING active_count;
~~~

Only one transaction at a time can update the `team_on_call_state` row for the same team; the predicate is re-evaluated under contention on the same row. However, the counter must stay synchronized with the individual doctor rows. Therefore, updating the aggregate table and changing the doctor's status must happen in the same transaction; every write path must uphold the same convention.

### 7.5 Optimistic Concurrency Using a Version on the Guard

A version row using compare-and-swap can detect that another transaction changed the shared rule:

~~~sql
UPDATE on_call_guard
SET lock_version = lock_version + 1
WHERE team_id = 'ER'
  AND lock_version = 10
RETURNING lock_version;
~~~

If zero rows are returned, another transaction updated the version. To be safe, checking the invariant and updating the version must occur within the same transaction; the losing transaction must re-read and decide again. A separate version on **each individual doctor** is insufficient if two transactions update two different versions while the invariant spans the whole team. The serialization point must match **the invariant's scope**, such as a shared guard version.

### 7.6 Comparing Approaches

| Mechanism | How It Protects Against Write Skew | Pros | Costs / Limitations |
| --- | --- | --- | --- |
| SERIALIZABLE | DB detects non-serializable dependencies and aborts one side | Natural application code; covers diverse read/write relationships | Serialization failures require retries; tracking overhead |
| Guard row FOR UPDATE | Serializes transactions sharing an invariant on one representative row | Explicit, easy to observe and control | Contention on guard; all writers must comply |
| Locking row set | Ensures writers cannot concurrently inspect an unlocked state set | Good for small, well-defined sets | Broad locking; does not automatically block new phantom rows |
| Constraints / data model | Enforces invariant at write time | Protects across multiple write paths | Not all multi-row invariants can be expressed directly |
| Guard counter / atomic update | Funnels decision onto a single serialized row | Single conditional operation | Must keep counter synchronized with detail rows |
| Shared optimistic version | Detects changes across the invariant scope | Avoids long-held locks | Conflicts require retries; per-row versions are insufficient |

## 8. Write Skew in Real-World Problems

### 8.1 On-Call Staffing Allocation

Invariant: there is always at least one staff member on duty in each team. Two staff members requesting leave concurrently may both read `active_count = 2` and turn off their own status.

Design options: a guard row by `team_id`; an atomic-updated `active_count` aggregate state row; or `SERIALIZABLE` with full-transaction retries.

If each team has an independent invariant, lock per team so different teams can still modify schedules independently.

### 8.2 Budget Allocation Limits

A department has a limit of 100. Current allocations total 90. Two transactions respectively add an allocation of 8 to two different projects. Each transaction reads total 90 and sees `90 + 8 <= 100`. Because the two project rows are different, both can commit, bringing the total to 106.

Invariant:

\[
\sum_{p \in Projects(department)} allocation(p)
\le department.limit
\]

`CHECK (allocation <= 100)` on individual rows is insufficient because each individual allocation is below 100; the violated condition lies in the sum.

Solutions: lock the `department` row, conditionally update an `allocated_total` counter, or run `SERIALIZABLE`. Simply doing `SELECT SUM` then `INSERT` under `READ COMMITTED` without a serialization point is insufficient.

### 8.3 Maintenance or Resource Scheduling

Two requests book two different yet overlapping time intervals on the same machine. If both transactions read "no overlapping schedule" from a snapshot and then insert separate booking rows, both can commit.

The invariant is that time intervals on the same resource must not overlap. With PostgreSQL, consider range types combined with an exclusion constraint so the DB rejects overlapping intervals within the write transaction. For more complex rules, serialize by resource ID using a guard row or use `SERIALIZABLE`.

### 8.4 Seat Groups or Quota Allocation

Two requests grant quota to two different users; each reads the remaining total quota yet writes a separate quota row. Similar write skew occurs if final total allocation exceeds the limit. If quota is a shared pool, modeling it as a single balance/quota row with conditional subtraction is usually simpler.

### 8.5 Single Running Job

Rule: each tenant may have at most one `RUNNING` job. Two workers both query `NOT EXISTS` and insert two different job IDs. If only one active job is allowed, an appropriate unique partial index/constraint (if the state model and DB support it) or a guard row is needed; simply checking `NOT EXISTS` then inserting is prone to race conditions.

Common thread: whenever a check condition is a `COUNT`, `SUM`, `NOT EXISTS`, interval check, or multi-row state query and the transaction subsequently writes a different row, watch out for write skew.

## 9. Verifying Write Skew with Controlled Tests

A test running 1,000 times without error does not prove the invariant is protected. The scheduler may simply never have produced the schedule where both transactions read the old state before either writes.

### 9.1 Using a Barrier

The test needs two independent DB connections and an application-side barrier:

~~~text
reset state: A=ON, B=ON

worker A: begin repeatable read; read count; wait at barrier
worker B: begin repeatable read; read count; wait at barrier

release barrier only when both have read count=2

worker A: update A=OFF; commit
worker B: update B=OFF; commit

assert active_count >= 1
~~~

On the buggy version, the assertion should fail reproducibly. On the version using a guard or `SERIALIZABLE`, the same schedule must result in one transaction waiting/aborting and the final state preserving the invariant.

Do not use sleep instead of a barrier when a deterministic schedule is needed: delays do not guarantee both threads finished reading before the first thread writes.

### 9.2 Proper Assertions

A test that only checks whether `UPDATE` returned one row is insufficient. Verify:

- Final on-call count >= 1.
- Number of accepted and rejected requests.
- Whether a transaction hit `40001` or blocked on the guard lock.
- On retry, whether the retried transaction re-reads and rejects the violating decision.
- Whether dependent changes reside within the same transaction.

~~~text
assert active_doctors_after_all_commits >= 1
assert accepted_leave_requests <= initial_active_doctors - 1
assert rejected_or_retried_requests_are_reported_correctly
~~~

### 9.3 Test Matrix

| Scenario | Expectation |
| --- | --- |
| One doctor requests leave when two are on call | Can be accepted, leaving one remaining |
| Two doctors concurrently request leave from a two-on-call state | Only one request succeeds; one remains at the end |
| Two doctors on two different teams concurrently request leave | Both can succeed independently if each team's invariant still holds |
| Request retries after 40001 | Re-reads state; does not let the last doctor go off call |
| Two transactions use the same guard row | One waits and re-checks after the other |
| A write path bypasses the guard | Test should expose the risk; write paths must be controlled |
| Transaction dies before commit | Uncommitted changes roll back; invariant remains preserved |

### 9.4 Testing Correctness and Performance

Only after confirming the invariant should you measure overhead:

- Guard lock wait time.
- Count of serialization failures and retries.
- Throughput when requests target the same team vs. different teams.
- P95/P99 latency.
- Rate of exhausted retries.
- Count of long-running open transactions.

Do not trade away correctness to reduce abort counts. If one team has heavy contention, you can partition guards by more independent resources, but only if you prove the invariant truly decomposes along those partitions.

## 10. Deadlock and Write Skew Are Two Different Phenomena

Write skew can occur **without any deadlock**. Two transactions updating two different rows and both committing is the classic case.

A deadlock is a resource wait cycle: T1 holds a lock T2 needs, while T2 holds a lock T1 needs. The DB must abort at least one transaction to break the cycle.

| Property | Write Skew | Deadlock |
| --- | --- | --- |
| Mechanism | Read/write dependency across a shared invariant | Wait cycle between locks/resources |
| Can both commit? | Yes, under isolation levels that do not protect the invariant | Both cannot proceed once deadlock is detected; one side is aborted |
| Data written | Usually different rows | Can be the same or different rows/resources |
| Error signal | May produce no error; invariant is wrong after commit | Usually SQLSTATE `40P01` in PostgreSQL |
| Prevention | Serializable, guard row, constraint, invariant modeling | Consistent lock acquisition order, short transactions, retries |

A guard row or locking row sets can turn a write skew schedule into a lock-waiting situation. If transactions acquire multiple locks in different orders, a locking solution can increase deadlocks; standardize lock acquisition order.

## 11. Limitations and Implementation Caveats

### 11.1 Every Writer Must Follow the Same Mechanism

A guard row is only effective if every code path modifying data affecting the invariant locks the guard. A batch job, admin script, or legacy worker updating `on_call` directly while skipping the guard can break the rule.

Reduce this risk by:

- Encapsulating change logic in a shared service or stored procedure.
- Restricting direct `UPDATE` privileges for application accounts where appropriate.
- Having concurrency tests for every critical write path.
- Using constraints or data modeling to enforce rules in the DB whenever possible.

### 11.2 Do Not Lock Too Broad a Row

If the entire company shares a single guard row, all changes by independent teams block each other. Guards should have precise scope—such as `team_id`, `resource_id`, or `department_id`—as long as a single invariant needing unified protection is not split across disjoint locks.

### 11.3 Serializable Does Not Mean Error-Free

`SERIALIZABLE` protects serializability for committed transactions under the DB model, yet the application must still handle `40001`. A single transaction with buggy logic, or missing an invariant outside the transaction, can still commit an invalid result. You also must ensure idempotency when retries could trigger external side effects outside the DB.

### 11.4 Snapshots and Read Timing

Under `READ COMMITTED`, each statement can see a different snapshot; under PostgreSQL `REPEATABLE READ`, the snapshot is stable. When analyzing write skew, explicitly record the isolation level and snapshot read timing. Do not look solely at the `BEGIN` timestamp to conclude which data a transaction observed.

### 11.5 Data Outside the DB

If a transaction publishes to a message broker, calls an API, sends an email, or updates a cache mid-decision, a retry after a serialization failure may execute the side effect twice. Emit side effects only after commit, or write events to a transactional outbox within the transaction for a worker to dispatch later; consumers must be idempotent.

## 12. Design Process When Invariants Span Multiple Rows

1. **Write the invariant as an expression.** For example: `active_doctors >= 1`, `allocated_total <= limit`, `no overlapping reservation`.
2. **List all rows/predicates affecting the expression.** Identify the team, resource, time, or tenant scope.
3. **Find all read-check-write decisions.** Especially `COUNT`, `SUM`, `NOT EXISTS`, time-interval checks, or status checks across related rows.
4. **Construct two competing transactions.** Have both read the initial state before either writes.
5. **Identify the written rows.** If the transactions write different rows, carefully examine write skew risk.
6. **Choose a serialization point.** Constraint, guard row, single-row aggregate, row-set lock, or `SERIALIZABLE`.
7. **Define conflict policy.** Does the losing side wait, receive an error, get business-rejected, or retry the whole transaction?
8. **Test with barriers and invariant assertions.** Do not rely on scheduler luck.
9. **Measure contention and retries.** Partition independent traffic using appropriate guards if proven valid by the invariant scope.
10. **Protect all write paths.** Including APIs, background jobs, admin tools, migrations, and consumers.

## 13. Practice Exercises

### Exercise 1 — Budget Allocation

A department has a limit of 100; 90 is already used. Two different projects both request an additional 8. Each transaction reads `SUM(allocation)=90` and inserts its own row.

- Write the invariant.
- Construct the two-transaction schedule.
- Explain why `CHECK (allocation <= 100)` on individual rows is insufficient.
- Propose a guard row or atomic counter.

Hint: final sum is 106; no single row exceeds 100.

### Exercise 2 — Single Running Job

Rule: each tenant may have at most one job in `RUNNING` status. Two workers both query `NOT EXISTS` and insert two different job IDs.

- Identify the predicate being read.
- Name the two rows being written.
- Choose a unique partial index (if the state model and DB support it), guard row, or serializable.
- Reproduce with two connections.

### Exercise 3 — Three-Person On-Call Schedule

Initially A, B, and C are all on call; the rule requires at least two people on call. T1 requests leave for A, T2 for B, T3 for C. Find interleaved schedules that break the invariant and propose protection mechanisms.

Hint: each transaction can read a total of 3; only one person may go off call if decided sequentially, yet multiple transactions can rely on the stale snapshot concurrently.

### Exercise 4 — Classify the Bug

Two transactions both read a row `counter=10` and both update `counter=11`. In another problem, two transactions read two doctors and each turns off one doctor. Classify each as lost update or write skew, stating the evidence.

### Exercise 5 — Wrong Way to Retry

An application under `SERIALIZABLE` receives `40001` and only re-runs the `UPDATE` statement without re-running the `SELECT` counting staff.

- Why is this wrong?
- Which steps must be re-run?
- If an email was already sent during the first attempt, what is the risk?
- How should outbox/idempotency be used?

### Exercise 6 — Partitioning Guards

A company has 100 teams, with the invariant applying per team. Compare a single company-wide guard with a per-`team_id` guard. In which cases can teams make concurrent changes safely?

## 14. Self-Assessment After the Lesson

| Level | Demonstrated Capability |
| --- | --- |
| Not yet passing | Only remembers "two transactions update different rows" without identifying the broken shared condition |
| Basic | Can construct the on-call doctors example and describe two reads of a stale snapshot |
| Proficient | Distinguishes write skew from lost update; explains why repeatable read may be insufficient |
| Strong | Chooses and implements guard/constraint/serializable; handles conflicts and retries at the right scope |
| Production-ready | Has barrier tests reproducing the bug, invariant assertions, measures contention, and controls all write paths |

---

## Things to Remember

Write skew occurs when multiple transactions make decisions based on a shared state yet update different rows. Because there is no direct write conflict, mechanisms that only detect two writes to the same row can miss it; the final state still violates the multi-row invariant.

To address it, identify the **invariant scope**, establish an appropriate serialization point, and test schedules where two transactions both read before writing. With PostgreSQL, `SERIALIZABLE` is a general option but requires retrying the entire transaction upon encountering `40001`; guard rows, row-set locking, or modeling the invariant as a single row/constraint may be better suited when controlling contention costs. Protection is only complete when every write path follows the same rule and external side effects outside the DB tolerate retries.
