# Foreign Keys When Parent Rows Are Updated or Deleted Concurrently

A foreign key (FK) ensures every foreign key value in a child table references a valid row in a parent table, according to the declared constraint rules. When multiple transactions operate on both sides of the relationship, the DBMS must coordinate FK checks with updates or deletes on parent rows.

For example, an employee belongs to a department. Transaction A might add a new employee with `department_id = 10`, while Transaction B deletes department 10 or changes its key. If you only check that the department exists with an ordinary `SELECT` before executing `INSERT`, the two operations can interleave and make the check result stale.

An FK constraint in the database handles this race using internal synchronization mechanisms such as locking on the referenced key, re-checking the constraint, or tracking conflicts, depending on the DBMS. The final outcome must obey the declared referential action. Applications need to understand cases of waiting, rejection, cascading, and deadlocks to handle transactions properly.

## 1. Parent Row and Child Row Model

Suppose there are two tables:

```sql
CREATE TABLE department (
    department_id BIGINT PRIMARY KEY,
    department_name VARCHAR(200) NOT NULL
);

CREATE TABLE employee (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(200) NOT NULL,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES department (department_id)
        ON UPDATE NO ACTION
        ON DELETE RESTRICT
);
```

`department` is the parent table (referenced table), and `employee` is the child table (referencing table). Each `employee.department_id` value must match a valid `department.department_id`.

Referential integrity involves checks in two directions:

- When inserting or changing `employee.department_id`, the DBMS must verify that the corresponding parent row exists.
- When deleting a `department` row or changing `department.department_id`, the DBMS must handle referencing child rows according to `ON DELETE` or `ON UPDATE`.

A primary key or unique key on the parent side guarantees the referenced value is unique. On the child side, an index on the FK column is usually very helpful to quickly locate referencing rows when a parent key is deleted or changed. Some DBMSs create child indexes automatically when needed, while many do not; verify the product in use.

## 2. Why Application-Level Existence Checks Have a Race Condition

An error-prone implementation checks the parent first and then inserts the child:

```sql
-- Transaction A
SELECT department_id
FROM department
WHERE department_id = 10;

-- Application sees the department exists and proceeds.
INSERT INTO employee (employee_id, employee_name, department_id)
VALUES (501, 'An', 10);
```

Meanwhile, Transaction B can delete department 10. If A's read does not hold an appropriate protection mechanism, the `SELECT` result only reflects the state at read time. B can delete the parent before A writes the child.

An illustrative interleaving:

| Step | Transaction A: add employee | Transaction B: delete department |
|---|---|---|
| 1 | Checks and sees department 10 exists | |
| 2 | | Deletes department 10 and commits |
| 3 | Inserts employee with `department_id = 10` | |
| 4 | Without an FK, child row can be orphaned | |

This is why checking in application code cannot replace an FK. If the constraint is declared and enabled, the DBMS coordinates referential checks with parent deletes/updates so an orphaned child row is never allowed to commit.

Even if the application uses a `SELECT ... FOR UPDATE`, the syntax and lock mode required depend on the DBMS. Locking in the wrong mode, at the wrong time, or locking only existing child rows can still fail to protect the relationship properly. Use a real FK and only add application locks when explicit business coordination is required.

## 3. Two Transactions Adding a Child and Deleting a Parent Concurrently

Suppose initially department 10 exists and has no referencing employees yet. Transaction A adds a new employee; Transaction B deletes the department.

```sql
-- Transaction A
BEGIN;
INSERT INTO employee (employee_id, employee_name, department_id)
VALUES (501, 'An', 10);
COMMIT;
```

```sql
-- Transaction B
BEGIN;
DELETE FROM department
WHERE department_id = 10;
COMMIT;
```

To enforce the FK, the DBMS must coordinate the two operations on parent key 10 and the child relationship. Conceptually, inserting a child needs to protect the parent row while verifying the reference; deleting or changing a parent key requires permission to perform an action that could invalidate references.

The outcome depends on which transaction acquires compatible access first and the declared referential action:

### Case A Checks and Inserts the Child First

1. A begins inserting an employee referencing department 10.
2. The FK mechanism protects the parent key while A verifies the reference.
3. B requests to delete department 10 and must wait if B's operation conflicts with the protection A holds.
4. A commits the employee row.
5. B resumes checking and executes the referential action.

With `RESTRICT` or `NO ACTION`, B is typically rejected because an employee now references the department. With `CASCADE`, B can also delete the employee per the declared rule. With `SET NULL`, B can set the employee's `department_id` to `NULL` if the column permits it.

### Case B Deletes the Parent First

1. B locks or acquires permission to delete department 10.
2. A requests to insert an employee referencing department 10 and must wait if the FK check conflicts with B's operation.
3. B commits deleting the parent.
4. A resumes the FK check; department 10 no longer exists, so the employee insert is rejected.

If B rolls back instead of committing, A can proceed once the parent's state is restored and the check succeeds again.

This is a logical description of coordination. Exact physical lock ordering, lock types, and check timing differ by DBMS; do not treat this flow as a guarantee that every engine uses the same lock type or lock acquisition order.

## 4. Referential Actions When Deleting or Changing a Parent Key

When declaring an FK, `ON DELETE` and `ON UPDATE` define how the DBMS must handle child rows when the referenced key changes.

| Action | When deleting or changing parent key | Effect on child rows |
|---|---|---|
| `RESTRICT` | Rejects the operation if referencing child rows remain. | Child rows remain unchanged. Check timing can differ by product; `RESTRICT` is usually not deferrable. |
| `NO ACTION` | Checks the FK and rejects if the final result violates it. | Can be checked immediately or deferred until end of transaction if the constraint is declared deferrable and supported by the DBMS. |
| `CASCADE` | Applies the same action to related child rows. | Deletes children when parent is deleted; updates child FK when parent key changes. |
| `SET NULL` | Keeps child rows but clears the link. | Sets FK column to `NULL`; the column must allow `NULL`. |
| `SET DEFAULT` | Sets child FK to its default value. | The default value must still satisfy the FK, meaning it references a valid parent row or is permitted to be `NULL`. |

Example using cascade when deleting a department:

```sql
FOREIGN KEY (department_id)
REFERENCES department (department_id)
ON DELETE CASCADE
```

If the department is deleted, referencing employees are also deleted. This is a major business decision: make sure the employee lifecycle genuinely depends entirely on the department. If employees need to be preserved to transfer to another department or retain history, `CASCADE` may be inappropriate.

Example using `SET NULL`:

```sql
department_id BIGINT NULL,
FOREIGN KEY (department_id)
REFERENCES department (department_id)
ON DELETE SET NULL
```

When the parent is deleted, employees still exist but no longer belong to a department. The application must have rules for handling unassigned employees.

`ON UPDATE` applies when the referenced key value in the parent row changes. For example, `ON UPDATE CASCADE` updates the FK in child rows to the new key. Because changing an identifying key is rarely necessary, many systems choose an immutable surrogate key to avoid the cost and risk of changing parent keys.

## 5. `RESTRICT` and `NO ACTION` Are Not Always Identical

Both actions can cause a parent delete or key change to fail when referencing child rows remain. The key difference is check timing.

- `RESTRICT` usually requires immediate rejection when the parent operation runs while references exist. On some DBMSs, this action cannot be deferred.
- `NO ACTION` checks that the constraint holds at constraint check time. If the FK is deferrable and set to deferred mode, checking can be postponed to the end of the transaction.

Deferrability and exact differences depend on the DBMS. Not every product supports deferrable foreign keys. Check documentation and test before relying on that behavior.

Example of a deferrable constraint on a DBMS supporting this syntax:

```sql
FOREIGN KEY (department_id)
REFERENCES department (department_id)
DEFERRABLE INITIALLY DEFERRED
```

Within a transaction, the application can temporarily create a state violating the FK and fix it before commit. If invalid references remain at end-of-transaction validation, commit fails. Deferring validation does not allow a violating state to commit and does not eliminate the need for coordination with other concurrent transactions.

## 6. Updating a Parent Row's Primary Key or Unique Key

A foreign key can reference a primary key or a unique key. If the referenced value changes, the DBMS must handle the child rows.

Suppose changing a department ID from 10 to 20:

```sql
UPDATE department
SET department_id = 20
WHERE department_id = 10;
```

If the FK uses `ON UPDATE CASCADE`, employee rows with `department_id = 10` will be updated to 20 per the cascade rule. If `NO ACTION` or `RESTRICT` is used, changing the key is normally rejected while referencing child rows exist. `SET NULL` or `SET DEFAULT` may apply if declared and other constraints are satisfied.

When a transaction inserts a new employee while the parent key is changing:

- If the child insert protected key 10 first, changing the parent key must wait or coordinate; once the child insert completes, the cascade must account for the new row according to engine semantics.
- If changing the parent key completes first, a transaction adding a child using old key 10 cannot commit a reference to a key that no longer exists.
- If `ON UPDATE CASCADE` is used, child rows move to the new key within the same referential operation; other transactions observe the result according to their isolation level.

Changing a referenced key can affect many child rows and many indexes. With large child tables, cascading can take significant time, hold locks longer, and increase deadlock risk. If the parent key is a technical identifier, prefer keeping it immutable; changing display names or codes can be done on a separate business column.

## 7. Updating Columns Not Involved in the Foreign Key

Not every change to a parent row alters the FK relationship. For instance, changing `department_name` does not alter `department_id`:

```sql
UPDATE department
SET department_name = 'Engineering'
WHERE department_id = 10;
```

This operation does not invalidate `employee.department_id = 10`. The FK constraint only cares about the referenced key and the existence of the parent row for that key.

Nevertheless, updating a non-key column can still conflict with a delete or another update on the same row because of the DBMS's row locking mechanism. Some engines distinguish lock levels for key-column updates versus non-key-column updates; some MVCC implementations handle it differently. Therefore:

- Do not assume every update on a parent row requires the same locks as changing the primary key.
- Do not assume updating a name column can always run in parallel with a delete without waiting.
- If business rules require the parent row to be in `ACTIVE` status when adding a child, a standard FK is not enough; the status rule must be protected additionally.

## 8. FKs Do Not Automatically Enforce Every Business Rule on the Parent Row

Suppose employees may only be added to an active department. An FK only ensures the department exists; it does not automatically check `department.status = 'ACTIVE'`.

One implementation might read the parent status and then add the child:

```sql
SELECT status
FROM department
WHERE department_id = :department_id;

-- If ACTIVE then INSERT employee.
```

This still has a race condition if another transaction changes the department to `INACTIVE` after the read. If the requirement is that the status must still be ACTIVE when creating the link, a shared synchronization mechanism is needed:

- Lock the parent row in an appropriate mode before checking status and inserting the child.
- Require transactions transitioning the parent to `INACTIVE` to also acquire locks under the matching protocol.
- Or express the condition using a suitable data model/constraint if the DBMS supports it.

Crucially, every path modifying parent status and every path adding children must follow the same protocol. If only the child-adding side locks the parent while the parent-deactivating side ignores the rule, the invariant can still be broken.

## 9. Child-Side Indexes and Parent Deletion Cost

When deleting or changing a parent key, the DBMS must locate referencing child rows. If the child table is large and the FK column lacks a suitable index, the lookup may have to scan many rows.

For example, the logical lookup needs to find:

```sql
SELECT employee_id
FROM employee
WHERE department_id = 10;
```

An index on `employee(department_id)` helps find child rows faster. This typically shortens the time to verify the FK or execute a cascade, thereby reducing how long the transaction holds locks and how long other transactions wait.

A child index does not change FK correctness rules, but it can significantly affect performance and lock footprint. When designing indexes, consider:

- Which FK columns are commonly targeted by queries and parent deletes/updates.
- Whether the FK is single-column or multi-column; whether index column order matches the predicate.
- Additional index write overhead during child inserts/updates/deletes.
- Whether the DBMS automatically creates child indexes.

Do not assume a single-column index is always suitable for a multi-column composite FK. Check query plans and statistics on real data.

## 10. Deadlocks Related to FKs and Cascade Actions

FKs can acquire implicit locks that the application does not see directly in SQL statements. When a transaction modifies a child row, the DBMS may need to verify the parent row. When another transaction deletes a parent row, the DBMS may have to find and lock child rows to check or cascade.

An execution schedule can form a wait cycle if two transactions already hold resources on opposite sides in different orders. General illustration:

```text
T1: locks child row C
    needs to verify/lock parent row P

T2: locks parent row P
    needs to lock child row C to delete or cascade
```

If T1 waits for P while T2 waits for C, a deadlock can form. This is an illustrative pattern; exact lock types and ordering depend on the engine, FK action, indexes, and statements.

Situations that tend to increase risk:

- Deleting multiple parent rows in opposite orders across two transactions.
- One transaction updating a child row first and then modifying the parent; another modifying the parent first and cascading down to the child.
- Cascading through multiple levels of parent–child relationships.
- Triggers or stored procedures accessing additional tables in differing orders.
- Missing suitable indexes on child tables, prolonging lookups of referencing rows.

To reduce deadlocks:

1. Establish a consistent resource ordering for business operations that may overlap.
2. Keep transactions short and avoid external waits while holding locks.
3. Create suitable indexes on FK columns so child-row lookups are efficient.
4. Break large deletes/updates into batches if possible while preserving business correctness.
5. Inspect deadlock graphs or lock wait metadata to identify the exact resources forming the cycle.
6. Handle deadlocks by rolling back and retrying the entire transaction when the operation is safe to repeat.

There is no single "parent before child" or "child before parent" order guaranteed for every DBMS and every FK action. Account for implicit locks taken by the engine and verify with deadlock graphs on the actual product.

## 11. Isolation Levels and FK Check Timing

An FK is a data integrity constraint enforced by the DBMS. Applications should not assume `SERIALIZABLE` is required to keep FKs valid, or that FK checks are unsafe under `READ COMMITTED`. The DBMS must coordinate writes with constraints in a manner consistent with its isolation level and internal mechanisms.

However, isolation level affects how transactions read other data and how the engine detects conflicts. A transaction can be aborted due to deadlock or serialization failure even when an FK statement is logically valid. Applications must distinguish:

- **FK violation:** invalid reference value or disallowed `RESTRICT/NO ACTION` operation.
- **Deadlock victim:** transaction chosen for rollback to break a wait cycle.
- **Serialization failure:** DBMS rejects the transaction to guarantee a serializable schedule.
- **Timeout/lock wait timeout:** transaction waited for a lock beyond the configured limit.

These errors require different responses. FK violations are usually business outcomes or data errors; deadlocks and serialization failures may be suitable for retrying the whole transaction; timeouts may require bounded retries or returning a temporary error.

## 12. How to Test Concurrent Parent Updates/Deletes with Child Operations

Testing must use at least two independent connections and control the interleaving order. Running statements sequentially will not catch race conditions.

### Scenario 1: Concurrent Child Insert and Parent Delete with `RESTRICT`

1. Create department 10 with no employees yet.
2. Connection A starts a transaction and inserts an employee referencing 10, pausing before commit.
3. Connection B starts a transaction and attempts to delete department 10.
4. Observe whether B waits, is rejected, or behaves according to engine semantics.
5. Let A commit, then inspect B's outcome.
6. Confirm no employee can exist referencing a deleted department.

Repeat in reverse order: B deletes the parent first without committing, then A tries to insert a child. If B commits, A must be rejected; if B rolls back, A can proceed when the FK is re-checked.

### Scenario 2: Parent Delete with `CASCADE`

1. Create a parent and several child rows.
2. A adds a child row while B deletes the parent.
3. Check the outcome depending on which transaction finishes first.
4. After both finish, confirm no orphaned child rows remain; if parent delete committed, child rows in the cascade scope must also be handled.

### Scenario 3: Parent Key Change with `ON UPDATE CASCADE`

1. Create a parent with key 10 and several child rows referencing 10.
2. A adds a child referencing 10 while B changes the parent key from 10 to 20.
3. Observe whether A waits or B waits and inspect the final state.
4. Confirm valid child rows reference the new key per the cascade rule; no child row points to the vanished old key.

### Scenario 4: Multi-Level Cascade and Deadlocks

1. Create a grandparent–parent–child hierarchy with multiple rows.
2. Run two transactions deleting/updating parent rows in opposite orders.
3. Capture deadlock graphs and lock waits.
4. Retry the rolled-back transaction and verify no orphaned data or partial cascade was committed.

After each scenario, directly verify integrity with a query finding child rows without a parent:

```sql
SELECT e.employee_id, e.department_id
FROM employee e
LEFT JOIN department d
  ON d.department_id = e.department_id
WHERE e.department_id IS NOT NULL
  AND d.department_id IS NULL;
```

The result must be empty when the FK is enabled and there are no out-of-band data exceptions. Tests should also verify that cascade, set null, or constraint errors match configuration.

## 13. Operational Observability

When a parent delete or update becomes slow, collect:

- Which transaction holds locks and which transaction is waiting.
- Whether the contended resource is a parent row, child row, index, range lock, or table.
- Which statements and execution plans are searching for child rows.
- Whether cascades or triggers expand the update scope.
- Transaction duration and the number of affected child rows.
- Deadlock graphs, lock wait events, and actual constraint errors.

Do not look only at application logs and conclude "FKs are slow." The root cause might be a missing child-side index, a massive cascade, a transaction holding locks too long, a trigger updating another table, or two flows acquiring locks in opposite orders.

## 14. Safe Design Principles

- Declare real FKs in the database; do not only check existence in application code.
- Choose `RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL`, or `SET DEFAULT` according to the business lifecycle.
- Use stable, immutable parent keys unless there is a clear business reason to change referenced keys.
- Create appropriate child-side indexes when parent operations must locate many referencing rows.
- Keep transactions short and define a consistent access order, accounting for implicit FK locks.
- For rules beyond FK scope such as "parent must be ACTIVE," design an explicit coordination mechanism.
- Distinguish FK violations from deadlocks, serialization failures, and timeouts to handle each properly.
- When retrying deadlocks or serialization failures, rerun the entire transaction and guard external side effects against duplication.
- Test both interleaving orders: child-before-parent and parent-before-child.

## 15. Checklist When Parent Rows Are Updated or Deleted Concurrently

- [ ] FK is declared and enabled on the right columns and parent key.
- [ ] Identified which columns are actually referenced keys; non-key updates are distinguished from key changes.
- [ ] Chosen `ON DELETE` and `ON UPDATE` actions matching the data lifecycle.
- [ ] Understood `RESTRICT` vs. `NO ACTION` and constraint deferrability on the DBMS.
- [ ] Added appropriate indexes to find child rows when deleting or changing parent keys.
- [ ] Accounted for cascades, triggers, nested foreign keys, and implicit locks.
- [ ] Checked additional business rules such as parent ACTIVE status.
- [ ] Tested concurrent child insert/update with parent key delete/update across multiple connections.
- [ ] Collected lock wait/deadlock graphs for contended scenarios.
- [ ] Implemented appropriate handling for FK violations, deadlocks, serialization failures, and timeouts.

Foreign keys let the database protect parent–child relationships even when multiple transactions operate concurrently. When designing, understand referential actions, constraint check timing, child-side indexes, and implicit locks arising from cascades. Applications should rely on FKs for integrity, coordinate non-FK business rules with an explicit locking protocol, and test both interleavings of parent and child operations on the actual DBMS.
