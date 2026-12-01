# Parent–Child Invariants During Concurrent Inserts and Deletes

In a parent–child relational data model, one parent row can link to many child rows. For example, a project has many members, an order has many line items, or a department has many employees. When multiple transactions concurrently insert, delete, or move child rows between parent rows, the data can still satisfy foreign keys while violating a business rule spanning the whole group.

It is critical to distinguish two types of invariants:

- **Referential integrity:** every child row must point to an existing parent row. A foreign key (`FOREIGN KEY`) enforces this rule.
- **Set-level business invariants:** for example, an active project must have at least one active member, or a department must not delete its last employee. A foreign key alone cannot enforce this counting or aggregate condition.

When inserts and deletes occur concurrently, transactions can read the same stale state and then update different child rows. To protect an invariant across the entire group, you need a shared coordination point, a sufficiently strong isolation level, or a data model design that allows the DBMS to enforce the condition.

## 1. Parent–Child Models and Rules to Protect

Suppose an application manages projects. Each project has multiple members, and an active project must always have at least one active member.

```sql
CREATE TABLE projects (
    project_id BIGINT PRIMARY KEY,
    project_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE project_members (
    member_id BIGINT PRIMARY KEY,
    project_id BIGINT NOT NULL,
    employee_id BIGINT NOT NULL,
    active BOOLEAN NOT NULL,
    CONSTRAINT fk_member_project
        FOREIGN KEY (project_id)
        REFERENCES projects(project_id)
        ON DELETE RESTRICT
);
```

The foreign key ensures `project_members.project_id` references an existing project. `ON DELETE RESTRICT` expresses that a project cannot be deleted while member rows still reference it. If the system wants to delete a project and all its members at once, `ON DELETE CASCADE` can be chosen; that is a different business rule.

The rule “an active project must have at least one active member” is a separate condition. It cannot be expressed by the foreign key above because a foreign key only checks that the parent row exists, not how many child rows satisfy a predicate.

Example valid state:

| project_id | member_id | active |
|---:|---:|---:|
| 7 | 101 | TRUE |
| 7 | 102 | TRUE |

If both members switch to `active = FALSE` while the project stays `ACTIVE`, the business rule is violated even though every `project_id` still references a valid parent row.

## 2. Why Checking COUNT Before Deleting Can Fail

A naive implementation is:

1. Count the project's active members.
2. If more than one remains, allow deleting or deactivating a member.
3. If only one remains, reject the operation.

Suppose project 7 has two active members: An and Binh. Two concurrent requests each try to deactivate one person in separate transactions.

```text
T1: handles request to deactivate An   T2: handles request to deactivate Binh
------------------------------------   --------------------------------------
BEGIN                                  BEGIN
COUNT(active members) = 2              COUNT(active members) = 2
Check: 2 > 1                           Check: 2 > 1
UPDATE An.active = FALSE               UPDATE Binh.active = FALSE
COMMIT                                 COMMIT

Result: the project has 0 active members remaining.
```

Both transactions read the same initial state yet write to two different child rows. Same-row write conflict detection may see no conflict because `T1` updates An's row and `T2` updates Binh's row. Both can commit, breaking the “at least one active member” invariant.

This is a form of **write skew** on a parent–child relationship. The issue is not one write overwriting the other. Both writes persist; their combined outcome breaks the subset business rule.

## 3. Foreign Keys Protect Parent–Child Integrity During Concurrent Inserts and Deletes

Consider another scenario: `T1` wants to delete project 7, while `T2` wants to add a new member to project 7.

If checked only in the application:

```sql
SELECT project_id
FROM projects
WHERE project_id = 7;

-- If found, INSERT member.
```

there is still a gap between the read and insert steps. Another transaction can delete the project during that window.

A foreign key is an integrity guardrail in the database. When inserting a child row, the DBMS verifies the referenced parent row exists. When deleting a parent row, the DBMS inspects child rows according to the declared `ON DELETE` action. Competing operations are coordinated by the DBMS's locking and constraint-checking mechanisms; an orphaned child row cannot commit while the foreign key is enabled and enforced.

Exact behavior depends on the DBMS's locking and constraint semantics:

- With `ON DELETE RESTRICT` or `NO ACTION`, deleting the parent may wait on the child-inserting transaction; afterward, the delete may fail because the child row exists.
- If the parent delete finishes first, the child insert fails because no parent row remains to reference.
- With `ON DELETE CASCADE`, deleting the parent can cascade-delete child rows per cascade rules; concurrent child inserts remain subject to foreign key checks.

Key takeaway: **A `FOREIGN KEY` prevents orphans, yet does not automatically ensure an active project has at least one active member.**

## 4. Locking the Parent Row as a Shared Coordination Point

To protect “each active project has at least one active member,” transactions can lock the parent row before reading or modifying the set of child rows.

The parent row acts as a **guard row**. Every operation that can alter the member group's condition must acquire the same lock on the project row before counting, inserting, deleting, or changing member status.

PostgreSQL example:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

-- Lock the project before inspecting members.
SELECT project_id, status
FROM projects
WHERE project_id = 7
FOR UPDATE;

-- Count active members after acquiring the guard lock.
SELECT COUNT(*)
FROM project_members
WHERE project_id = 7
  AND active = TRUE;

-- Only if count > 1, deactivate the target member.
UPDATE project_members
SET active = FALSE
WHERE project_id = 7
  AND member_id = 101;

COMMIT;
```

The application must inspect the `COUNT(*)` result and execute the `UPDATE` only when the condition permits. If not enough members remain, the transaction finishes without modifying data.

### Why Does Locking the Parent Row Solve Write Skew?

Suppose `T1` and `T2` both lock `projects.project_id = 7` using `FOR UPDATE`:

1. `T1` acquires the parent row lock.
2. `T2` requests the same lock and must wait.
3. `T1` counts members, checks the condition, updates An, and commits.
4. `T1` releases the parent row lock.
5. `T2` acquires the lock and runs its check against the latest state per DBMS semantics.
6. `T2` sees only one active member remaining and refuses to deactivate Binh.

```text
T1: lock project 7 ── count = 2 ── deactivate An ── COMMIT
       │
       └── T2 waits for project 7 lock ─────────────────┐
                                                        ▼
T2:                               acquire lock ── count = 1 ── reject deleting Binh
```

The decisive factor is that both transactions contend on the **same parent row**, even though they update different child rows.

This example uses PostgreSQL `READ COMMITTED`: each statement gets a fresh snapshot. Therefore, after `T2` waits for the parent lock and resumes, the subsequent `COUNT(*)` sees `T1`'s committed changes. Under a fixed-snapshot isolation level such as PostgreSQL `REPEATABLE READ`, locking the parent row and running a plain read might still count against the older snapshot established before waiting. Under that isolation level, use a write conflict on the guard row so the stale transaction is detected and retried, use locking/current reads appropriate to the DBMS, or use `SERIALIZABLE`. Never assume `SELECT ... FOR UPDATE` refreshes the snapshot of the entire transaction.

### Conditions for a Guard Row to Be Effective

Locking the parent row protects the invariant only if every write path capable of altering the condition follows the same protocol:

- Adding a member must lock the parent row before inserting.
- Deleting or deactivating a member must lock the parent row before counting and updating.
- Moving a member from one project to another must coordinate both projects.
- Background jobs, imports, admin tools, and batch jobs must obey the protocol as well.

Example of a member-addition transaction taking the same guard lock before inserting:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT project_id, status
FROM projects
WHERE project_id = 7
FOR UPDATE;

-- Application confirms the project still allows adding members.
INSERT INTO project_members (
    member_id, project_id, employee_id, active
)
VALUES (103, 7, 203, TRUE);

COMMIT;
```

If the project does not exist or is no longer in a status permitting member additions, the application must abort the transaction. The guard lock must be acquired before reading state and adding children, within the same transaction.

If any write path skips the guard lock, that transaction can alter the child set while another transaction relies on its check result. The invariant can then be broken again.

## 5. Adding a Member Concurrently with Deleting the Last Member

Suppose a project has only one active member left, An. `T1` wants to deactivate An; `T2` wants to add Binh.

If both operations lock the parent row before checking, the outcomes are serialized:

**Case 1: T1 acquires the lock first:**

1. T1 locks project 7 and counts one member.
2. T1 refuses to deactivate An because she is the last member.
3. T1 commits/rolls back and releases the lock.
4. T2 acquires the lock, adds Binh, and commits.

**Case 2: T2 acquires the lock first:**

1. T2 locks project 7, adds Binh, and commits.
2. T1 acquires the lock afterward and counts two members.
3. T1 can deactivate An because Binh remains active.
4. T1 commits; the project still has one active member.

In both orderings, the rule “at least one active member” is preserved. If T2 inserted the child without taking the guard lock, T1 might count a state excluding the new row depending on snapshot/isolation level and make the wrong decision. Hence, inserts must also participate in the coordination protocol whenever they can affect the check outcome.

## 6. Adding or Moving Child Rows Between Two Parent Rows

A child row might be transferred from project 7 to project 8. This is not merely a `project_id` update; it can reduce the source parent's member count and increase the destination parent's member count.

If both projects enforce the at-least-one-active-member rule, the transfer transaction must protect both invariants.

One approach is locking both parent rows in ascending `project_id` order:

```sql
BEGIN;

-- Always lock in the same order to reduce deadlocks.
SELECT project_id
FROM projects
WHERE project_id IN (7, 8)
ORDER BY project_id
FOR UPDATE;

-- Count active members of the source project after locking.
SELECT COUNT(*)
FROM project_members
WHERE project_id = 7
  AND active = TRUE;

-- Transfer only if the source project still retains at least one member.
UPDATE project_members
SET project_id = 8
WHERE member_id = 101
  AND project_id = 7;

COMMIT;
```

The application must verify the count and returned statuses before updating. If the source project has only one active member left, the transaction must not transfer that person out. The destination project must also be checked to confirm it is active and permitted to accept members.

Locking both parents in a fixed order reduces the risk of `T1` locking parent 7 then waiting for 8 while `T2` locks parent 8 then waits for 7. The ordering rule must be consistent across all code paths.

If a member can belong to multiple groups, or if transferring affects additional invariants, expand the lock scope accordingly.

## 7. Using Serializable Isolation Instead of a Guard Lock

Another option is running the operation at `SERIALIZABLE` isolation. The DBMS must ensure the execution schedule is equivalent to a valid serial order. If two transactions read the same subset and delete different rows, creating write skew, one transaction may be aborted with a serialization failure.

Example:

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM project_members
WHERE project_id = 7
  AND active = TRUE;

-- Deactivate only if more than one member remains.
UPDATE project_members
SET active = FALSE
WHERE project_id = 7
  AND member_id = 101;

COMMIT;
```

If the DBMS detects a non-serializable dependency, a transaction can fail during execution or at commit. The application must roll back and retry **the entire transaction**, starting from reading and checking. Never retry only the final `UPDATE`, as the conclusion from the stale `COUNT(*)` may no longer hold.

Serializable directly expresses the requirement for serializable outcomes, though it can produce more serialization failures and retries under high load. Guard locks may be more predictable when each invariant has an obvious parent row, yet require all write paths to follow the protocol.

## 8. Maintaining a Counter on the Parent Row

If the application frequently needs the active member count, you can store a counter such as `active_member_count` on the parent row.

```sql
ALTER TABLE projects
ADD COLUMN active_member_count INTEGER NOT NULL DEFAULT 0;
```

Increment the counter when adding a member; decrement it when deactivating or deleting a member. Changes to child rows and the parent counter must occur in the same transaction.

For instance, deactivation can update the counter conditionally:

```sql
BEGIN;

UPDATE projects
SET active_member_count = active_member_count - 1
WHERE project_id = 7
  AND active_member_count > 1;

-- Proceed only if exactly one project row was updated.
UPDATE project_members
SET active = FALSE
WHERE project_id = 7
  AND member_id = 101
  AND active = TRUE;

COMMIT;
```

This is only an illustrative skeleton. The application must verify that the counter update succeeded and the member update modified exactly one row; if any condition fails, roll back the entire transaction. Avoid decrementing the counter when a member was already inactive or did not belong to that project.

The advantage is that the parent row becomes a shared write point, and `active_member_count > 1` is enforced inside an atomic update. However, the counter is derived data; if any write path modifies the child table and forgets to update the counter, the two data sources drift. You can use triggers or a single service/repository managing all mutations, paired with a counter reconciliation job.

Another option is using `UPDATE ... RETURNING` or the DBMS's affected-row reporting to confirm the condition held. Exact syntax differs across database engines.

## 9. Foreign Key Constraints and ON DELETE

When deleting a parent row, the chosen foreign key action dictates how child rows are handled:

| Action | Outcome When Deleting a Parent with Children | When Appropriate |
|---|---|---|
| `RESTRICT` | Rejects delete while child rows exist | Forbid parent deletion until all children are handled |
| `NO ACTION` | Checks constraint per DBMS/constraint check timing | Maintain referential integrity, possibly with deferred constraints if supported |
| `CASCADE` | Automatically deletes referencing child rows | Deleting the parent means deleting the entire child group |
| `SET NULL` | Sets child foreign key to NULL if column is nullable | Child rows can exist independently after parent deletion |
| `SET DEFAULT` | Sets foreign key to default value if valid | A valid business default parent exists |

Choosing `ON DELETE CASCADE` is not a general way to protect the invariant “a parent always has at least one child.” Cascade implements deleting the whole group. If business rules require retaining the parent while children remain, use `RESTRICT`/`NO ACTION` as appropriate.

Foreign keys also do not automatically guarantee every project has at least one active member. To enforce that rule, use set-level controls such as guard locks, Serializable Isolation, controlled counters, or appropriate data design.

## 10. Lock Ordering and Deadlocks Across Multiple Parent–Child Operations

Operations inserting, deleting, or transferring child rows can lock multiple parent rows and multiple child rows. If transactions acquire locks in different orders, deadlocks can occur.

Example:

```text
T1: locks project 7 → requests lock on project 8
T2: locks project 8 → requests lock on project 7

T1 waits for T2; T2 waits for T1.
```

Standardize lock acquisition order, such as:

1. Lock all parent rows in ascending `project_id` order.
2. Then lock or update child rows in ascending `member_id` order.
3. Preserve that order across all insert, delete, transfer, and batch job flows.

A stable order reduces deadlock risk without eliminating every deadlock, since other resources or triggers may take extra locks. Applications must still handle deadlock victims and retry the full transaction when appropriate.

## 11. Choosing the Right Protection Mechanism

| Mechanism | What Does It Protect? | Advantages | Conditions / Cost |
|---|---|---|---|
| `FOREIGN KEY` | Child rows cannot reference non-existent parents | Clear constraint, enforced automatically by DBMS | Does not protect child count or aggregate child state |
| `ON DELETE RESTRICT` | Cannot delete parent while children remain | Prevents accidental parent deletion | Does not protect “at least one active child” while parent exists |
| Parent lock (guard row) | Serializes all changes to the same parent's child set | Easy to model around business scope | Every write path must take the same lock; increases contention on parent |
| `SERIALIZABLE` | Read/write dependencies causing non-serializable schedules | Protects many complex rules | May raise serialization failures; application needs retries |
| Counter on parent | Count condition checked via one shared row | Atomic check and update | Must maintain counter accurately across every write path |
| Data model redesign | Turns invariant into a more direct constraint | Can reduce multi-row checking logic | Requires careful modeling and possible schema changes |

For a project needing at least one active member, locking the parent row is an intuitive option: every member change for that project locks the same project row before checking. If the system has many complex rules across multiple datasets, Serializable Isolation may fit better.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Checking `COUNT(*)` only before deleting | Two transactions see the same stale count and delete different rows | Lock guard row or use Serializable |
| Assuming FOREIGN KEY ensures a parent always has children | FK only prevents orphan children, not minimum child count | Add a mechanism protecting the business invariant |
| Locking only the child row being deleted | Two transactions deleting different children do not contend on locks | Lock the shared parent row before checking |
| Inserts skip guard while deletes lock guard | Child set can still change outside the control protocol | Every write path affecting the invariant must join the protocol |
| Moving children between two parents in inconsistent lock orders | Can cause deadlocks | Lock parents in consistent ID order |
| Using `ON DELETE CASCADE` when intending to keep children or parent | Deleting parent wipes all children | Choose the FK behavior matching business rules |
| Maintaining a counter while one write path skips updating it | Counter drifts out of sync with child data | Centralize writes, use proper triggers, and reconcile |
| Retrying only the UPDATE after a serialization failure | Decision still rests on stale count | Roll back and re-run the entire transaction |

## 13. Self-Check

**Scenario 1:** Project 7 has both An and Binh active. `T1` counts 2 and deactivates An. `T2` also counts 2 and deactivates Binh. Both update different child rows. Why doesn't the FOREIGN KEY prevent ending with 0 active members?

**Answer:** Both child rows still reference existing project 7. A FOREIGN KEY only protects referential existence, not the count of active members. This is write skew over a subset.

**Scenario 2:** `T1` locks project row 7 before counting and removing An. `T2` also locks project row 7 before removing Binh. What happens?

**Answer:** One transaction acquires the lock first; the other waits. Once the first commits, the second inspects the fresh state. When only one active member remains, removing the last one is rejected.

**Scenario 3:** One transaction adds a new member to a project while another tries to deactivate the last member. Why must the add transaction also acquire the guard lock?

**Answer:** Because the insert modifies the dataset used by the delete transaction to evaluate the invariant. If inserts bypass the protocol, reads and decisions may fail to reflect the latest state depending on snapshot/isolation semantics.

**Scenario 4:** `T1` transfers a member from project 7 to 8, while `T2` transfers a member from 8 to 7. Why should both parent rows be locked in the same order?

**Answer:** If T1 locks 7 then waits for 8 while T2 locks 8 then waits for 7, the two transactions deadlock. Locking in ascending ID order eliminates wait cycles caused by reversed parent lock ordering.

**Scenario 5:** A project has `ON DELETE CASCADE`. How does deleting the project affect member rows?

**Answer:** The DBMS automatically deletes referencing child rows per cascade rules. This suits a requirement to delete the entire group; it does not keep the project or ensure an active member remains.

**Scenario 6:** Using Serializable Isolation and receiving a serialization failure at commit. What part should the application retry?

**Answer:** Roll back and re-run the entire transaction, including reading the subset, checking the condition, and updating. Never re-run only the final write statement.

When protecting a parent–child invariant, distinguish which condition belongs to the foreign key and which belongs to the entire child subset. Use `FOREIGN KEY` to prevent orphan child rows; use guard rows, Serializable Isolation, or atomically maintained counters to enforce rules such as “at least one active child.” Every insert, delete, and transfer capable of affecting the same invariant must be coordinated under a unified protocol.
