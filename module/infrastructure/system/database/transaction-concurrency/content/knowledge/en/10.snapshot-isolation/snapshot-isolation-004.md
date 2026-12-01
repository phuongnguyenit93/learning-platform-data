# Write Skew Through a Two-Employee On-Call Schedule Example

Snapshot Isolation allows each transaction to work on a consistent snapshot of the data at a point in time. As a result, a transaction can read stable data while other transactions continue updating. However, two transactions can still make decisions based on the data they read and then write to different rows. When those individual decisions combine to break a business rule, we encounter **write skew**.

This lesson uses a two-employee on-call schedule to illustrate that phenomenon. The business rule is: **each shift must have at least one of the two employees on duty**. Two transactions check the rule on a stale snapshot, each disables the on-duty status of a different person, and both can commit. The result is that nobody remains on duty even though each transaction individually saw its decision as safe.

## 1. Context: An and Binh's On-Call Schedule

Suppose a shift has two employees: An and Binh. The `duty_roster` table stores each person's on-duty status for that shift.

| Shift | Employee | On duty? |
|---|---|---:|
| Morning shift | An | Yes |
| Morning shift | Binh | Yes |

The application has a business rule:

> Never leave a shift with zero employees on duty. Before allowing someone to go off duty, ensure at least one other person remains on duty.

Initially, both An and Binh are on duty. Each submits a request to go off duty at nearly the same time:

- Transaction `T1` processes An's request to go off duty.
- Transaction `T2` processes Binh's request to go off duty.

Each transaction reads the roster, verifies that the other person is still on duty, and then updates the status of the employee it is handling.

## 2. How Does Snapshot Isolation Work?

With Snapshot Isolation (SI), a transaction reads from a consistent snapshot of the database. The snapshot is determined according to the DBMS's rules, usually tied to when the transaction starts or when it executes its first query. A transaction also sees changes created by itself.

The key detail is that `T1` and `T2` can share the same snapshot even though they run concurrently. If both start before either commits, both can see the initial state:

| Transaction | Snapshot seen by transaction |
|---|---|
| `T1` | An is on duty, Binh is on duty |
| `T2` | An is on duty, Binh is on duty |

Snapshot Isolation typically prevents dirty reads and allows a transaction to re-read data from the same snapshot. However, SI is not equivalent to Serializable Isolation. It typically detects conflicts when two concurrent transactions write to the same row, whereas two transactions writing to different rows can still both commit.

That is precisely what makes write skew possible.

## 3. Execution Schedule That Causes Write Skew

### Step 1: Both Transactions Read the Initial State

`T1` and `T2` start before any transaction commits. Both read the two rows for the morning shift and observe:

```text
An   = on duty
Binh = on duty
Number of people on duty = 2
```

`T1` processes An's request. It sees Binh is still on duty, so it concludes An can go off duty.

`T2` processes Binh's request. It sees An is still on duty, so it concludes Binh can go off duty.

Each transaction validated against the same valid snapshot at read time. Neither transaction saw the uncommitted change of the other.

### Step 2: Each Transaction Writes to a Different Row

- `T1` updates An's row: `on_duty = FALSE`.
- `T2` updates Binh's row: `on_duty = FALSE`.

The two transactions have disjoint write sets:

| Transaction | Rows read | Rows written |
|---|---|---|
| `T1` | An, Binh | An |
| `T2` | An, Binh | Binh |

Because `T1` and `T2` write to two different rows, Snapshot Isolation's same-row write conflict detection may detect no conflict. Both transactions can proceed to `COMMIT`.

### Step 3: Both Commit and the Business Rule Is Broken

After both transactions commit, the new state is:

| Shift | Employee | On duty? |
|---|---|---:|
| Morning shift | An | No |
| Morning shift | Binh | No |

No one is left on duty. Each transaction checked that the other person was on duty, but that check was based on a snapshot taken before the other transaction updated.

This is **write skew**: transactions read data related to the same business condition, but write to separate pieces of data. Each individual write does not conflict, yet their combination makes the shared condition false.

## 4. Execution Schedule Diagram

```text
Time ↓

T1: Process An's off-duty request    T2: Process Binh's off-duty request
---------------------------------    -----------------------------------
BEGIN                                BEGIN
Read An = on duty                    Read An = on duty
Read Binh = on duty                  Read Binh = on duty
Check: Binh still on duty            Check: An still on duty
UPDATE An = off duty                 UPDATE Binh = off duty
COMMIT                               COMMIT

Final state: An = off duty, Binh = off duty
Rule "each shift has at least one person on duty" is violated.
```

The exact interleaving of statements can vary in many ways. The core condition is that both transactions read a snapshot showing both employees on duty before their respective updates were committed.

## 5. Why Is This Not a Lost Update?

Write skew is often confused with a lost update, but the two phenomena have different structures.

| Characteristic | Lost update | Write skew |
|---|---|---|
| Data written | Usually the same row or same logical value | Transactions write to different rows |
| Cause | A write based on a stale value overwrites the result of another write | Separate decisions based on shared read data break an invariant |
| Same-row write conflict detection | Can be detected or prevented with locks/version checks | May go undetected because write sets do not overlap |
| Example | Two transactions read balance 100, each adds 10 and writes 110 | Two employees are both marked off duty because each transaction saw the other still on duty |

In the roster example, no update overwrote the other transaction's update. An was updated to off duty in An's row; Binh was updated to off duty in Binh's row. Both values were persisted. The bug lies in the relationship between the two rows and the business rule applying to the shift as a whole.

## 6. Viewing Write Skew Through Dependencies

We can explain why the execution schedule above is not equivalent to a valid serial order using read-before-write dependencies.

- `T1` reads Binh's status before `T2` writes Binh as off duty. This is a read/write dependency from `T1` to `T2`.
- `T2` reads An's status before `T1` writes An as off duty. This is a read/write dependency from `T2` to `T1`.

We get a dependency cycle:

```text
T1 ── reads Binh before T2's write ──▶ T2
 ▲                                     │
 └──── reads An before T1's write ─────┘
```

This cycle shows that `T1` and `T2` cannot be arranged into any single serial order while preserving the outcomes observed by both. If `T1` runs before `T2`, when `T2` checks, An is already off duty and Binh cannot go off duty too. If `T2` runs before `T1`, the symmetric case occurs. Therefore, the execution schedule that committed both is not conflict-serializable.

## 7. Why Does Snapshot Isolation Still Allow This?

Snapshot Isolation typically uses a rule close to **first-committer-wins** for concurrent updates on the same row or data version. If `T1` and `T2` modify the same row, the DBMS can force one transaction to wait or abort to prevent conflicting overwrites.

In the roster example:

- `T1` writes only An's row.
- `T2` writes only Binh's row.
- No row is written by both transactions.

Hence, same-row write conflict checking is not enough to recognize that two separate updates break the "at least one person on duty" condition. SI protects the read snapshot and handles write conflicts per its rules, but does not automatically check every multi-row business invariant.

This is a key limitation of Snapshot Isolation: **a schedule can have zero same-row write conflicts and still be non-serializable**.

## 8. How to Prevent Write Skew

There is no single measure suitable for every DBMS and every data model. Choose a method that protects the exact business invariant, meaning every transaction capable of altering that condition must participate in the same coordination mechanism.

### Method 1: Use Serializable Isolation

If business logic requires outcomes equivalent to a serial execution order, use the `SERIALIZABLE` isolation level.

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Read the on-duty status of the entire shift.
SELECT employee_id, on_duty
FROM duty_roster
WHERE shift_name = 'MORNING';

-- Application checks that someone remains on duty before updating.
UPDATE duty_roster
SET on_duty = FALSE
WHERE shift_name = 'MORNING'
  AND employee_id = 'AN';

COMMIT;
```

With Serializable Isolation, the DBMS must guarantee outcomes equivalent to some valid serial order. When two transactions create non-serializable dependencies, the DBMS can abort one transaction with a serialization error. The application must roll back and can retry the entire transaction from the beginning, including the read and check steps.

Identical isolation level names do not mean all systems implement them identically. Consult your DBMS documentation for conflict detection behavior, returned error types, and retry rules.

### Method 2: Lock a Shared Coordination Resource

Another approach is to require transactions modifying a shift's schedule to acquire the same coordination lock before reading and checking the condition. For example, lock a row representing the morning shift:

```sql
BEGIN;

-- Lock the row representing the shift before checking the roster.
SELECT shift_name
FROM shift_guard
WHERE shift_name = 'MORNING'
FOR UPDATE;

-- After acquiring the coordination lock, read the current state.
SELECT employee_id, on_duty
FROM duty_roster
WHERE shift_name = 'MORNING';

-- Update only if at least one other person remains on duty.
UPDATE duty_roster
SET on_duty = FALSE
WHERE shift_name = 'MORNING'
  AND employee_id = 'AN';

COMMIT;
```

The next transaction processing the morning shift must wait for the lock on the same `shift_guard` row. Once the first transaction commits, the waiting transaction proceeds and must check the latest state before deciding. This method is only effective when **every write path that can affect the shift's rule locks the same coordination resource**, and lock acquisition order is handled properly.

Details regarding snapshots and `SELECT ... FOR UPDATE` depend on the DBMS. On some systems or isolation levels, a transaction with an old snapshot may receive a serialization error when attempting to lock a row that has already changed. The application must handle that error by retrying the entire transaction according to DBMS guidelines.

### Method 3: Lock Related Rows Before Checking

If both transactions lock both An's and Binh's rows before checking and only then update, they must contend on at least one shared lock. As a result, the two decisions cannot both rely on the initial state and both commit under the write skew schedule above.

```sql
BEGIN;

SELECT employee_id, on_duty
FROM duty_roster
WHERE shift_name = 'MORNING'
ORDER BY employee_id
FOR UPDATE;

-- Check the state after locking the relevant rows.
-- Allow one person to go off duty only if the other remains on duty.

UPDATE duty_roster
SET on_duty = FALSE
WHERE shift_name = 'MORNING'
  AND employee_id = 'AN';

COMMIT;
```

Locking in a consistent order, such as `ORDER BY employee_id`, helps reduce deadlock risk when multiple transactions lock the same set of rows. Verify that the DBMS locks the required rows and applies the proper isolation level; a transaction failing due to a stale snapshot must still be retried.

### Method 4: Design Data So the Invariant Is Protected Directly

If business logic can model the rule as a constraint the DBMS can check, consider using a constraint or redesigning the schema. For instance, instead of storing two independent on-duty flags, store an assignment record representing the shift's primary person in charge and allow changes only after a replacement has been assigned.

A standard per-row `CHECK` constraint cannot by itself check the total number of employees on duty across multiple rows. For aggregate rules such as "at least one row in the group still has `on_duty = TRUE`", you need an appropriate mechanism such as a representative table, properly synchronized trigger, coordination lock, or Serializable Isolation. Do not assume a simple single-row constraint will protect a multi-row invariant.

### Method 5: Use a Shared Version/Write Point

You can add a version row for the shift. Every transaction modifying an employee's status in the shift must update that version row. When two transactions attempt to update the shared row concurrently, the write conflict mechanism can force one transaction to fail.

After a conflict error, the application must rerun the entire read, check, and update sequence with a fresh snapshot. Merely updating the version row at the end without checking results, handling errors, or retrying properly will not protect the business rule.

## 9. Which Measure Should You Choose?

| Measure | When suitable | Things to watch out for |
|---|---|---|
| Serializable Isolation | Invariant involves multiple rows or complex queries; serializability guarantee needed | Must handle serialization failures and retry the entire transaction |
| Lock a coordination row | There is a clear business scope such as a shift, a room, or an account | All related transactions must acquire the same lock before checking |
| Lock all relevant rows | The set of rows to check is bounded and can be explicitly locked | Watch lock ordering, deadlocks, and DBMS snapshot behavior |
| Constraint/schema redesign | Rule can be expressed via structures or constraints enforced by the DBMS | Per-row constraints do not automatically protect multi-row aggregate conditions |
| Shared version row | Want to create an intentional write conflict point for a data group | Must check conflict errors and retry from the beginning |

For An and Binh's roster, the simplest choices are usually Serializable Isolation or locking a row representing the shift before reading and checking. The exact choice depends on the DBMS, transaction throughput, and how the application handles retries.

## 10. Write Skew in Other Business Domains

This bug pattern does not only appear in on-call rosters. Whenever a rule depends on multiple rows, transactions can read shared data yet update different rows.

- **Doctor scheduling:** a department must always have at least one doctor on call; two transactions sequentially take two different doctors off call.
- **Room limits:** a meeting room must always have at least one assigned owner; two transactions simultaneously remove two different owners.
- **Group quotas:** total active members must be greater than one; two transactions concurrently deactivate the last two members.
- **Resource allocation:** there must always be one standby server; two transactions simultaneously decommission two different servers because each sees the other still active.

When encountering rules like "at least one", "must not exceed N", "sum must stay within limit", or "there must always be one person responsible", check whether that condition spans multiple rows. If it does, checking solely on a read snapshot may not suffice to protect the condition when multiple transactions commit concurrently.

## 11. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Snapshot Isolation means Serializable. | SI provides a consistent read snapshot but can still allow write skew; Serializable must eliminate non-serializable schedules. |
| Two transactions writing two different rows are always safe. | They can still break a business rule involving both rows. |
| No dirty reads means no anomalies. | Dirty read is only one type of issue; write skew can happen without reading uncommitted data. |
| First-committer-wins prevents all conflicts. | This mechanism typically detects same-row write conflicts; write skew can write to different rows. |
| Locking only the row a transaction intends to modify is enough. | If the decision depends on multiple rows, you must lock or coordinate the entire relevant scope. |
| Retrying only the UPDATE statement is enough. | You must rerun the entire transaction to read a fresh snapshot and recheck the rule. |

## 12. Self-Check

**Scenario 1:** Initially both An and Binh are on duty. `T1` reads both rows and decides to let An go off duty. `T2` also reads both rows and decides to let Binh go off duty. The two transactions update two different rows. Why can both commit under Snapshot Isolation?

**Answer:** Because both read the same initial snapshot yet write to different rows. Same-row write conflict detection does not see two transactions modifying the same row, so it may allow both to commit even though the "at least one person on duty" condition is violated.

**Scenario 2:** Is this a lost update?

**Answer:** No. Neither write overwrote the other write's result. Both writes were preserved in two separate rows. The issue is that two decisions based on shared read data broke a multi-row invariant.

**Scenario 3:** What can happen when using Serializable Isolation?

**Answer:** The DBMS must prevent both transactions from committing if their schedule cannot be equivalent to a valid serial order. One transaction may be aborted with a serialization failure; the application needs to retry the entire transaction.

**Scenario 4:** If each transaction locks only the row of the employee it plans to take off duty, does that prevent write skew?

**Answer:** Not necessarily. `T1` locks An's row while `T2` locks Binh's row, so the two transactions still do not contend on locks. You need a shared lock representing the shift or locks on the entire relevant row set before checking.

When analyzing a Snapshot Isolation scenario, identify three things: which snapshot the transactions read, which rows each transaction writes to, and which rows the business rule depends on. If transactions read related data but write to separate rows, check for write skew risk and choose an appropriate invariant protection mechanism.
