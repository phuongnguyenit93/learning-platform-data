# On-Call Schedules and Options for Enforcing an At-Least-One Invariant

Suppose an on-call scheduling system assigns multiple people to each shift. The business rule requires that **every shift must always have at least one person on call**. When two administrators act concurrently, one might turn off doctor A's on-call status while the other turns off doctor B's on-call status. Each operation looks valid in isolation, yet if both succeed, no one is left covering the shift.

This is a business invariant spanning multiple rows. It demonstrates why checking a condition only in the application or locking only the row being modified can be insufficient.

There are several ways to protect it:

- Use **SERIALIZABLE** so the database prevents concurrent execution schedules from producing non-serializable states.
- Use a **guard row** or advisory lock to force all changes to the same shift through a shared coordination point.
- Store an **on-call headcount counter** on a row representing the shift and update the counter together with the assignment data in one transaction.
- Redesign the data model to represent the mandatory responsible person via a relationship the database can enforce.

Each option has different costs and assumptions. The choice depends on the database engine, how often the same shift is updated, your ability to control all write paths, and throughput requirements.

## 1. Defining the Business Invariant

Suppose data is stored in an assignments table:

~~~sql
CREATE TABLE shift_assignments (
    shift_id BIGINT NOT NULL,
    doctor_id BIGINT NOT NULL,
    on_call BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);
~~~

A shift can have multiple rows. The `on_call` column indicates whether that person is currently on call.

The invariant to preserve is:

~~~text
For every shift_id:
    COUNT(assignment WHERE on_call = true) >= 1
~~~

Example valid state:

| shift_id | doctor_id | on_call |
|---:|---:|---|
| 10 | 101 | true |
| 10 | 102 | true |
| 10 | 103 | false |

Shift 10 has two people on call, so one can be taken off duty.

The following state is invalid:

| shift_id | doctor_id | on_call |
|---:|---:|---|
| 10 | 101 | false |
| 10 | 102 | false |
| 10 | 103 | false |

No one remains on call. If the system persists this state, the schedule violates the business rule even though each `UPDATE` statement executed successfully.

### Why Is a Single-Row CHECK Constraint Not Enough?

A standard CHECK constraint evaluates values of the row being inserted or updated. It cannot directly count other rows belonging to the same shift.

For example:

~~~sql
CHECK (on_call = true)
~~~

would forbid any row with `on_call = false`, failing to express the rule that at least one person must be on call.

Meanwhile, an expression such as:

~~~sql
CHECK (
    (SELECT COUNT(*) FROM shift_assignments
     WHERE shift_id = shift_assignments.shift_id
       AND on_call = true) >= 1
)
~~~

is not valid CHECK syntax in many relational DBMSs, and even when using a trigger or similar logic to count rows, the check must still be protected against concurrent transactions. Two transactions can both read a valid state and then write to different rows.

Therefore, the problem is not merely writing a COUNT check. Both the **check point and the data mutation** must be protected against concurrency.

## 2. Write Skew: Why Locking Individual Rows Can Still Fail

Suppose a shift currently has two people A and B. Two transactions both read the on-call count and each tries to take one person off duty.

~~~text
Initial state: A = ON, B = ON

T1                                      T2
----------------------------------      ----------------------------------
BEGIN                                   BEGIN
Read: 2 people on call                  Read: 2 people on call
Check: if > 1 then take A off duty      Check: if > 1 then take B off duty
UPDATE A = OFF                          UPDATE B = OFF
COMMIT                                  COMMIT
~~~

Each transaction writes to a different row. If the isolation level lets both commit based on the snapshots they read, both A and B end up OFF.

This phenomenon is **write skew**: transactions read overlapping/related data yet update disjoint rows, so there is no direct write-write conflict on the same row.

Locking only row A in T1 and row B in T2 does not solve the problem. T1 does not wait for a lock on A held by T2, and T2 does not wait for a lock on B held by T1. What needs protection is the shift-level invariant, not individual assignment rows alone.

This is why you must choose a shared synchronization mechanism or a sufficiently strong isolation guarantee.

## 3. Option 1: SERIALIZABLE Isolation

SERIALIZABLE requires that the outcome of concurrent transactions be equivalent to some valid serial execution order. If the database detects read/write dependencies between two transactions such that allowing both to commit would produce a non-serializable outcome, the engine must prevent that outcome.

A transaction can execute:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS active_count
FROM shift_assignments
WHERE shift_id = 10
  AND on_call = true;

-- Only allow turning one person off if active_count > 1.
UPDATE shift_assignments
SET on_call = false
WHERE shift_id = 10
  AND doctor_id = 101
  AND on_call = true;

COMMIT;
~~~

The SQL above illustrates PostgreSQL. The application must verify the on-call count before the UPDATE and confirm that the UPDATE affected exactly one row. If the condition no longer holds, the transaction makes no change.

In PostgreSQL, SERIALIZABLE uses Serializable Snapshot Isolation (SSI) to track read/write dependencies. A transaction may be aborted with SQLSTATE 40001 if the database detects a serialization anomaly risk. For the two write-skew operations above, the database can allow one transaction to commit and abort the other.

Upon retrying the entire aborted transaction:

1. The transaction re-reads the number of people on call.
2. It sees only one person remaining.
3. The condition `active_count > 1` is no longer true.
4. The application rejects the request to take the last person off call.

### Retries Must Re-Run the Entire Transaction

Never retry only the final UPDATE statement. Earlier reads were based on a stale snapshot. Upon receiving a serialization failure, the application must roll back the old transaction, start a new transaction, re-read the on-call count, and re-check the condition.

Pseudocode:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    BEGIN SERIALIZABLE

    active_count = COUNT(on_call = true for shift)

    if active_count <= 1:
        ROLLBACK
        return CANNOT_REMOVE_LAST_ON_CALL_PERSON

    updated = UPDATE selected assignment to OFF

    if updated != 1:
        ROLLBACK
        return ASSIGNMENT_CHANGED

    COMMIT
    return SUCCESS

catch serialization_failure:
    ROLLBACK
    retry whole transaction with bounded backoff

return TEMPORARY_CONFLICT
~~~

Some databases use locking to enforce SERIALIZABLE, while others use snapshot isolation with conflict detection. Do not assume every engine blocks transactions in the same way. Outcomes can include lock waits, serialization failures, or other concurrency errors.

### Advantages and Limitations

| Advantages | Limitations |
|---|---|
| Protects dependencies across multiple rows without designing a guard row for each rule | Can increase serialization failures and retries |
| Business logic stays close to natural read-and-check patterns | Requires handling full-transaction retries |
| Can protect many types of complex read/write invariants | Requires understanding how the engine implements SERIALIZABLE |
| No need for a separate coordination point per shift in simple models | Long transactions and broad read queries can increase conflicts |

SERIALIZABLE is a good choice when rules span multiple rows and the system handles retries properly. If a shift is modified constantly, abort rates can be high; in that case, a guard row or counter may be more predictable.

## 4. Option 2: Locking a Shared Guard Row per Shift

A guard row represents the business resource that must be coordinated. Every transaction modifying the schedule of the same shift must lock or update the guard row before reading the on-call count and modifying assignments.

Example table creation:

~~~sql
CREATE TABLE shift_guard (
    shift_id BIGINT PRIMARY KEY,
    revision BIGINT NOT NULL DEFAULT 0
);
~~~

Each shift has exactly one guard row. In PostgreSQL under READ COMMITTED, a transaction can use `SELECT ... FOR UPDATE`:

~~~sql
BEGIN;

-- Always acquire the guard before reading or modifying shift assignments.
SELECT shift_id
FROM shift_guard
WHERE shift_id = 10
FOR UPDATE;

-- After acquiring the guard lock, read the latest state.
SELECT COUNT(*) AS active_count
FROM shift_assignments
WHERE shift_id = 10
  AND on_call = true;

-- Only if active_count > 1 may one person be taken off call.
UPDATE shift_assignments
SET on_call = false
WHERE shift_id = 10
  AND doctor_id = 101
  AND on_call = true;

COMMIT;
~~~

Suppose T1 and T2 both try to take A and B off duty:

~~~text
T1                                      T2
----------------------------------      ----------------------------------
BEGIN                                   BEGIN
Lock guard of shift 10                  Request lock on guard of shift 10
Count: 2 on call                        Wait for T1
Turn A off
COMMIT, release guard
                                        Acquire guard
                                        Recount: 1 on call
                                        Refuse to turn B off
                                        ROLLBACK
~~~

T2 must wait for T1 to finish. When T2 proceeds to read state after acquiring the guard, it sees T1's committed result and cannot both rely on the initial count of 2.

### Mandatory Requirement of a Guard Row

A guard row protects the invariant only if **every write path that can change `on_call` status follows the same protocol**:

- Taking someone off call.
- Adding someone on call.
- Cancelling an assignment.
- Moving someone to another shift.
- Background jobs or batch schedule edits.
- Admin tools or other services updating the table directly.

If any write path bypasses the guard, it can break the invariant.

Lock acquisition order must be consistent. If a single transaction modifies multiple shifts, all transactions should acquire guards in ascending `shift_id` order to reduce deadlock risk.

### Using an UPDATE on the Guard to Create a Serialization Point

Some engines use transaction-level snapshots or require ensuring competing transactions genuinely conflict on the same guard row. You can update `revision` instead of just doing a locking read:

~~~sql
BEGIN;

UPDATE shift_guard
SET revision = revision + 1
WHERE shift_id = 10;

-- Verify exactly one guard row was updated.
-- Then read on-call count and update assignment.

COMMIT;
~~~

Updating the same row creates an explicit write-write conflict between transactions. In PostgreSQL under REPEATABLE READ or SERIALIZABLE, a transaction with a stale snapshot receives a serialization failure when trying to update a row already modified by another transaction; the application must retry the entire transaction.

For engines with differing snapshot or current-read semantics, ensure the count query after acquiring the guard observes the prior transaction's commit. A straightforward implementation acquires the guard before any consistent read in the transaction and chooses an appropriate isolation level. Verify the semantics of your engine.

### Advantages and Limitations

| Advantages | Limitations |
|---|---|
| Intuitive to understand and implement | Every writer must follow the guard protocol |
| Serializes only changes to the same shift | Changes to the same shift must wait on each other |
| Avoids needing SERIALIZABLE for all transactions when READ COMMITTED and guard are applied properly | Guard can become a hotspot if a shift has very high update frequency |
| Easy to observe and troubleshoot via locks on the guard row | Must manage lock ordering when a transaction modifies multiple shifts |

A guard row fits well when the invariant has a clear scope, such as a shift, a room, a class, or an aggregate account. It allows different shifts to still update concurrently because each shift has its own guard.

## 5. Option 3: Maintaining a Counter on the Shift Row

Another approach is storing the on-call headcount on the shift row itself. The database can enforce the condition with a simple CHECK constraint on that row.

~~~sql
CREATE TABLE shifts (
    shift_id BIGINT PRIMARY KEY,
    on_call_count INTEGER NOT NULL,
    CONSTRAINT ck_shift_has_on_call
        CHECK (on_call_count >= 1)
);
~~~

When taking someone off call, the application decrements the counter conditionally only if more than one person is currently on call:

~~~sql
UPDATE shifts
SET on_call_count = on_call_count - 1
WHERE shift_id = 10
  AND on_call_count > 1;
~~~

If affected rows equals 1, the system has claimed permission to decrement the counter. If 0, the shift does not exist or only one person remains on call.

Updating the assignment table must happen in the same transaction:

~~~sql
BEGIN;

UPDATE shifts
SET on_call_count = on_call_count - 1
WHERE shift_id = 10
  AND on_call_count > 1;

-- Application checks affected rows.
-- If not 1, ROLLBACK and report cannot remove the last on-call person.

UPDATE shift_assignments
SET on_call = false
WHERE shift_id = 10
  AND doctor_id = 101
  AND on_call = true;

-- If assignment UPDATE does not affect exactly one row,
-- ROLLBACK to undo the counter change as well.

COMMIT;
~~~

Two transactions simultaneously decrementing the headcount contend on that shift's row in `shifts`. The database serializes UPDATEs on that row. If the counter is currently 2:

- The first transaction decrements it to 1.
- The second waits, after which `on_call_count > 1` is no longer true.
- The second UPDATE affects 0 rows.
- The counter can never be decremented to 0.

The CHECK constraint acts as an extra guardrail: even a write path attempting to set `on_call_count` to 0 is rejected by the database.

### The Counter Must Always Match the Assignment Table

A counter is only trustworthy when maintained across every assignment mutation:

- Adding someone with `on_call = true`: increment counter.
- Taking someone off call: decrement counter.
- Deleting or transferring someone on call: decrement the old shift's counter.
- Transferring someone into a new shift: increment the new shift's counter.
- Cancelling or restoring an assignment: update accordingly.

All changes must reside in the same transaction. You can use stored procedures, triggers designed with appropriate locking, or a single service layer with write privileges. If any write path modifies `shift_assignments` and forgets to update the counter, the two tables will drift out of sync.

A reconciliation job can periodically compare the counter against the actual COUNT to catch data errors. Reconciliation does not replace concurrency protection, yet it helps uncover drift caused by migrations or unexpected write paths.

### Advantages and Limitations

| Advantages | Limitations |
|---|---|
| At-least-one-on-call condition expressed via CHECK on a single row | Must maintain counter accuracy |
| Conditional UPDATE creates an explicit synchronization point | The `shifts` row becomes a contention point for all changes to the same shift |
| Can avoid COUNT queries across many assignments on each change | Must handle add, remove, shift-transfer, and restore operations properly |
| Easy to verify the invariant via aggregate data | May require data migration and reconciliation for existing records |

A counter works well when the rule is checked frequently and the count can be maintained reliably. It is especially useful when the system already has an aggregate row representing each shift.

## 6. Option 4: Advisory Locks or Application Locks

Some databases offer logical locks named by the application or tied to an identifier, rather than locking a specific data row.

For example, PostgreSQL provides transaction-level advisory locks:

~~~sql
BEGIN;

SELECT pg_advisory_xact_lock(10);

-- Check on-call count for shift 10.
-- If more than one person remains, update assignment.

COMMIT;
~~~

The example uses a numeric key for illustration. In production, map `shift_id` to a stable advisory key so it does not collide with other logical lock categories. Transaction-level advisory locks release automatically when the transaction ends.

SQL Server provides application locks via `sp_getapplock`. Other products offer similar mechanisms or can use a guard-row table.

Advisory/application locks are useful when the resource to coordinate is a business concept without a direct single row. However, they share the same critical requirement as guard rows: every write path must acquire the same logical lock. If a service updates the table without taking the advisory lock, the mechanism cannot protect the invariant.

Never hold an advisory lock while calling an HTTP API or waiting on a user. A logical lock is still a synchronization resource; holding it too long forces transactions targeting the same resource to wait.

## 7. Can Triggers Protect the Invariant?

Triggers run automatically on INSERT, UPDATE, or DELETE, centralizing rules inside the database instead of relying on each service. However, a trigger only ensures every write path goes through the validation logic; it does not automatically eliminate race conditions.

A trigger like:

~~~text
When an assignment changes ON -> OFF:
    COUNT assignments currently ON
    If count <= 1:
        reject UPDATE
~~~

can still suffer write skew if two transactions fire the trigger simultaneously, each counts two people on call in its snapshot, and each updates a different row. The trigger must acquire a guard lock, conditionally update a counter, or execute under an isolation mode with suitable protection.

If using triggers, carefully design:

- Which INSERT, UPDATE, and DELETE operations fire the trigger.
- How moving an assignment between two shifts is handled.
- Guard lock ordering when a single statement affects multiple shifts.
- End-of-transaction vs. immediate statement-level checking.
- Behavior when the trigger detects a violation.
- How migrations and batch updates interact with the trigger.

Triggers can be a solid enforcement point for rules, yet concurrency control must still be designed and verified.

## 8. Comparing the Options

| Criterion | SERIALIZABLE | Guard Row | Counter + CHECK | Advisory/Application Lock |
|---|---|---|---|---|
| Mechanism | Database detects or prevents non-serializable schedules | Locks representative row for the shift | Conditional UPDATE on aggregate row | Logical lock keyed by shift identifier |
| Protects against write skew | Yes, if engine and transaction use SERIALIZABLE properly | Yes, if every writer acquires guard before reading/modifying | Yes, if counter is updated atomically with assignment | Yes, if every writer acquires the same logical lock |
| Contention behavior | May wait or abort/retry | Transactions on same shift wait on each other | UPDATEs on aggregate row serialize | Transactions on same logical key wait on each other |
| Implementation cost | Low to medium, requires proper retries | Medium, requires shared protocol | Higher because counter must be maintained | Medium, depends on engine API |
| Hotspot | Depends on conflict scope and SSI/locking | One guard per shift | One counter row per shift | One logical lock per shift |
| Applicability | Multi-row rules and complex dependencies | Invariants with clear scope | Invariants expressible as a counter | Logical resources without a representative row |
| Main risk | High retries or serialization errors | Writer bypassing the guard | Counter drifting from detail data | Writer bypassing the advisory lock |

There is no single best choice for every system. If the database supports SERIALIZABLE well and the application has reliable retries, it is the most general solution. If you only need to serialize changes per shift, a guard row is often easy to operate. If the on-call count is frequently needed as aggregate data, a counter with CHECK expresses the invariant explicitly. Advisory locks fit when locking a business resource without creating a dedicated guard row.

## 9. Common Implementation Mistakes

### 9.1. Checking Only in Java Before Running UPDATE

~~~java
if (repository.countOnCall(shiftId) > 1) {
    repository.markOff(shiftId, doctorId);
}
~~~

Two requests can both receive `count = 2` before either updates. Checking in the application does not create an atomic region between COUNT and UPDATE.

The check must reside inside a transaction with a concurrency mechanism such as SERIALIZABLE, a guard row, or a counter.

### 9.2. Locking Only the Doctor Row Being Edited

T1 locks row A, T2 locks row B. Because the rows differ, both can proceed. The invariant depends on the shift's total on-call count, so a shared resource must be locked or coordinated.

### 9.3. Using a Guard Row While One Write Path Bypasses It

If the admin UI uses the guard but a batch job updates assignments directly, the batch job can break the invariant. Route write access through a single service/stored procedure or restrict database privileges so every write path obeys the same protocol.

### 9.4. Retrying a Serialization Failure Without Re-Reading Data

Retrying only the UPDATE or reusing the old COUNT result does not fix write skew. You must re-run the entire transaction and re-evaluate the condition against fresh state.

### 9.5. Updating the Counter and Assignment in Two Different Transactions

If the counter decrement commits first and the assignment update fails, aggregate data no longer matches. Both changes must commit or roll back together.

### 9.6. Holding Locks While Doing External Work

Never call a notification service, send email, or wait for a user while holding a guard/row lock. Commit the schedule change first, write an Outbox event in the same transaction if notifications are needed, and let a worker process it after commit.

## 10. Testing the Invariant Under Concurrent Load

A single-threaded test only proves basic logic; it does not prove the invariant holds under contention. You must run two genuinely concurrent transactions.

Test scenario:

1. Create a shift with exactly two people A and B on call.
2. Open two transactions on two independent connections.
3. T1 reads and requests to take A off duty.
4. T2 reads and requests to take B off duty.
5. Use a barrier so both pass the read step before either is allowed to write.
6. Let both transactions proceed and commit or handle errors per the chosen mechanism.
7. Read the data again after both finish.
8. Verify `COUNT(on_call = true)` remains greater than or equal to 1.

Expected outcomes by strategy:

| Strategy | Expected Outcome |
|---|---|
| No proper protection | Can reproduce the 0 people on-call state |
| SERIALIZABLE | One transaction may abort; after retry, the request to remove the last person is rejected |
| Guard row | Both operations serialize; the second operation sees only one person remaining |
| Counter + CHECK | One UPDATE decrements the counter; the other UPDATE fails the condition |
| Advisory lock | Only one transaction for the same shift enters the check region at a time |

Beyond two people going off duty simultaneously, test other concurrent operations:

- Adding someone on call while another person is taken off call.
- Moving someone from shift A to shift B.
- Cancelling an assignment concurrently with taking someone off call.
- Two requests taking the same person off call.
- Batch updates across multiple shifts in different orders.
- Transaction timeout or crash before COMMIT.
- Retries after serialization failure or deadlock.

For counters, verify both conditions after testing:

~~~sql
-- No shift has a counter below 1.
SELECT shift_id
FROM shifts
WHERE on_call_count < 1;

-- Reconcile counter against active on-call assignments.
SELECT s.shift_id,
       s.on_call_count,
       COUNT(a.doctor_id) AS actual_count
FROM shifts s
LEFT JOIN shift_assignments a
       ON a.shift_id = s.shift_id
      AND a.on_call = true
GROUP BY s.shift_id, s.on_call_count
HAVING s.on_call_count <> COUNT(a.doctor_id);
~~~

Both queries use standard SQL syntax. Data predicates and boolean types may need adjustment per engine.

## 11. Choosing a Strategy Based on System Requirements

Use the following questions to choose a protection mechanism:

- **Does the invariant span multiple rows?** If yes, individual row locks alone are usually insufficient.
- **Can all transactions use SERIALIZABLE?** If yes and retries are well controlled, this is the most general option.
- **Is there a clear business unit such as `shift_id`?** A guard row per unit serializes precisely the necessary scope.
- **Can an aggregate count be maintained in the same transaction?** If yes, a counter plus CHECK creates an atomic, easy-to-verify condition.
- **Does the resource to lock lack a representative row?** Advisory/application locks can be used if supported by the engine.
- **Can any writer bypass the protocol?** If so, centralize write privileges, use database permissions, or use another enforcement mechanism.
- **How frequent are updates to the same shift?** Guards/counters serialize changes to the same shift; if that becomes a hotspot, evaluate throughput and consider partitioning the coordination unit.

A system can often combine multiple layers. For instance, use a guard row to serialize changes on a shift, CHECK to guard the counter from dropping below 1, and a reconciliation job to detect counter-vs-assignment drift.

## Conclusion

The invariant “every shift always has at least one person on call” is a multi-row rule. Checking COUNT only in the application or locking only the doctor row being edited may fail to prevent write skew when two transactions read the initial state and update different rows.

SERIALIZABLE can prevent non-serializable schedules and requires retrying the entire transaction when the engine detects a conflict. Guard rows or advisory locks create a shared coordination point per shift, while a counter on the shift row combined with conditional UPDATE and CHECK expresses the minimum condition as an atomic write. Whichever approach you choose, every related write path must obey the same protocol and related updates must reside within the same transaction.

Test with genuinely concurrent transactions covering additions, removals, shift transfers, and retries. Confirm correctness from post-commit data: no shift ever has fewer than one person on call.
