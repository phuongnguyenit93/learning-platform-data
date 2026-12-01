# Single-Row Optimistic Locking and Multi-Row Invariants

Optimistic locking is a technique for detecting conflicts when multiple transactions read and then update data. Instead of holding a lock throughout the application's processing time, each transaction reads the data together with a version token. When writing, the transaction is allowed to update only if the version in the database still equals the version it read. If another transaction modified the row earlier, the version condition no longer holds and the current update affects zero rows.

This approach fits well when conflicts are infrequent, transactions are short, and many users may read the same record. However, per-row version-based optimistic locking only detects transactions competing on that specific row. A business rule may depend on multiple rows while transactions update different rows. In that situation, each individual write appears valid, yet the combined outcome can violate the global invariant.

This lesson moves from the single-row versioning mechanism to its limitations regarding multi-row invariants, then presents ways to create a shared conflict point or use stronger isolation mechanisms.

## 1. What Is Optimistic Locking?

Suppose the `product` table has a row representing a product's name and price:

| product_id | name | price | version |
| --- | --- | ---: | ---: |
| 501 | Keyboard | 750000 | 7 |

The `version` column is the row's version number. When a user opens the edit page, the application reads the value along with `version = 7`. While the user is editing, someone else may change the product's price and bump the version to 8.

When the first user saves changes, the application sends a statement that updates the row only if the version is still 7:

```sql
UPDATE product
SET price = 720000,
    version = version + 1
WHERE product_id = 501
  AND version = 7;
```

If the row still has `version = 7`, the statement updates one row and increments the version to 8. If another transaction updated it earlier, the current version may already be 8; the condition `version = 7` no longer holds and the statement updates 0 rows.

The application relies on the affected row count to interpret the result:

- **One row updated:** the version matched, and the change was recorded.
- **Zero rows updated:** the data changed after the read, the row was deleted, or the search condition is no longer true. The application must determine whether this is a conflict or a missing-record case.

The core idea is a version-comparing conditional write (compare-and-swap). Reading data does not hold a long-lived lock to block others from editing. Conflicts are detected at write time.

## 2. The Read, Version-Check, and Update Workflow

A typical optimistic locking workflow consists of these steps:

1. Read the target row, including its business columns and version column.
2. Compute the change in the application based on the read data.
3. Send `UPDATE` with the `id` and old `version` conditions.
4. In the same statement, increment the version to mark the new update.
5. Check the affected row count. If 0, report a conflict or repeat the workflow with fresh data.
6. Commit the transaction if all necessary changes succeed.

Complete example:

```sql
BEGIN;

SELECT quantity, version
FROM inventory
WHERE product_id = 501;
-- Suppose we read quantity = 12, version = 4.

UPDATE inventory
SET quantity = 10,
    version = version + 1
WHERE product_id = 501
  AND version = 4;

-- Application must check the updated row count.
-- If 0: ROLLBACK and handle conflict.

COMMIT;
```

In a real application, `quantity = 10` is computed from the initially read data. If the updated row count is 0, never assume the change succeeded. The transaction must roll back related operations, after which the application can re-read the data and ask the user to confirm or recompute.

The version condition and the version increment must reside inside the same atomic `UPDATE` statement. If the application merely reads `version`, compares it in memory, and then updates using `WHERE id = ...` without re-checking the version in SQL, another transaction can still write between the check and the update.

## 3. Why Is a Version Column Needed?

A version column helps determine whether a row has changed since the previous read. An incrementing integer, random token, or timestamp can be used, though integers are usually easier to understand and less dependent on clock precision.

Example table structure:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CHECK (quantity >= 0)
);
```

On every update under optimistic locking, the statement must increment the version:

```sql
UPDATE inventory
SET quantity = :new_quantity,
    version = version + 1
WHERE product_id = :product_id
  AND version = :expected_version;
```

Several considerations when designing a version:

- **Increment the version in the database:** `version = version + 1` avoids multiple applications computing the exact same new version value independently.
- **Do not skip the version column in any write path:** if a batch job or another SQL statement modifies data without incrementing the version, a transaction holding an old version may fail to detect that change.
- **Use a sufficiently large type:** 64-bit integers reduce overflow risk in high-update systems.
- **Do not arbitrarily use timestamps as versions:** two changes can share the same timestamp due to resolution or time-generation behavior; clocks across machines can also drift.
- **Use version on deletes too if stale-delete detection is needed:** a `DELETE` statement can also use `WHERE id = :id AND version = :expected_version`.
- **Do not reuse old versions:** if a row is deleted and recreated with the same ID and a reset version, the ABA problem can occur. Use a monotonic sequence, a new UUID token, or a non-reusable version identifier mechanism.

Versions are meaningful only when every relevant write path follows the same convention. If an update operation does not increment the version, optimistic locking cannot detect that operation.

## 4. Example of Two Users Editing the Same Row

Initially, a product has a price of 750,000 and version 7. Users A and B both read the record.

| Time | Transaction A | Transaction B |
| --- | --- | --- |
| 1 | Reads price 750,000, version 7 | |
| 2 | | Reads price 750,000, version 7 |
| 3 | Changes price to 720,000, updates with `version = 7` | |
| 4 | Updates 1 row; version becomes 8 | |
| 5 | COMMIT | |
| 6 | | Changes price to 700,000, updates with `version = 7` |
| 7 | | Updates 0 rows because current version is 8 |

Transaction B read an old version and therefore cannot silently overwrite A's change. The application can display the message "The data was updated by someone else. Please reload and review the latest changes."

This is optimistic locking working as intended: two users edit the same row and one of them must resolve the conflict.

## 5. Handling When an Optimistic Update Fails

When `UPDATE` affects 0 rows, the application should not always return a single generic error. Several situations can occur:

- The row still exists, but the version changed: update conflict.
- The row was deleted: the record no longer exists.
- Another business condition in `WHERE` is no longer true: the operation is no longer allowed.
- Incorrect ID or tenant scope: the record does not belong to an object the user is authorized to access.

If distinguishing them is necessary, the application can re-read the row after the update statement fails. This read is solely for error reporting or business decisions; it must never be used to treat the earlier write as successful.

Handling options include:

1. **Ask the user to reload:** suitable for edit screens, admin forms, or content where the user needs to inspect and merge changes.
2. **Recompute and retry:** suitable when the update can be recomputed from fresh data, such as adding an inventory amount or incrementing a counter.
3. **Return a conflict error:** suitable for APIs, mappable to HTTP `409 Conflict` or an equivalent business error code.
4. **Abort the entire transaction:** necessary if the transaction already performed other operations whose correctness depends on the failed update.

Not every conflict should be retried automatically. If two users edit the same `description` field, automatically re-writing the later user's value can lose the earlier user's text. If the operation is "increase quantity by 1," reading the new value and applying the increment once can work, provided the application ensures no duplicate side effects occur.

## 6. Optimistic Locking in ORMs

Many ORMs support versioning to reduce boilerplate manual SQL. For example, in JPA, an attribute is annotated with `@Version`:

```java
@Entity
public class Inventory {
    @Id
    private Long productId;

    private int quantity;

    @Version
    private long version;
}
```

When the ORM loads an entity, it stores the version value. When flushing or committing changes, the ORM generates a conditional update by ID and old version, and increments the version. If no row is updated because the version changed, the ORM raises an optimistic locking exception, such as `OptimisticLockException` in JPA.

Key points to remember:

- Exceptions may surface at flush or commit time, not necessarily immediately when calling a setter.
- If a transaction fails due to an optimistic conflict, it is usually necessary to roll back the transaction and start a new transaction before retrying.
- Detached entities or client-submitted data must still carry the read version. Never replace the old version with the server's current version and overwrite, as that defeats stale-update detection.
- Bulk SQL updates or native queries can bypass the ORM's automatic versioning mechanism. When using them, manually increment and check the version, and synchronize the persistence context when needed.
- An entity's version protects the row that entity represents. It does not automatically protect all related rows or business conditions in other tables.

## 7. Why Does Single-Row Versioning Not Protect Multi-Row Invariants?

An invariant is a condition that must always remain true in committed data state. Some invariants depend on a single row, such as `quantity >= 0`. Others depend on multiple rows or an entire dataset, for example:

- There must always be at least one doctor on call.
- Total booked seats must not exceed capacity.
- Total allocated funds must not exceed the budget.
- No two room bookings may overlap.
- A group must always have at least one active administrator.

Row-level optimistic locking only compares the version of the row being updated. If two transactions update two different rows, both can succeed even though both relied on a global condition.

### Example: Always Keeping at Least One Person on Call

Initially, two doctors are on call:

| doctor_id | on_call | version |
| --- | --- | ---: |
| 10 | TRUE | 5 |
| 20 | TRUE | 8 |

T1 wants to take doctor 10 off call. T2 wants to take doctor 20 off call. Both read the doctor list and see two people on call.

```sql
-- T1: updates doctor 10's row
UPDATE doctor_shift
SET on_call = FALSE,
    version = version + 1
WHERE doctor_id = 10
  AND version = 5;

-- T2: updates doctor 20's row
UPDATE doctor_shift
SET on_call = FALSE,
    version = version + 1
WHERE doctor_id = 20
  AND version = 8;
```

Each statement updates exactly one row whose version has not changed. Because T1 writes row 10 and T2 writes row 20, there is no version conflict on the same row. Both can commit, leaving nobody on call.

| Transaction | Row updated | Version checked | Individual result |
| --- | --- | ---: | --- |
| T1 | Doctor 10 | 5 | Succeeded |
| T2 | Doctor 20 | 8 | Succeeded |

Each operation was valid against the version of the row it modified, yet the final state violates the invariant "there must remain at least one person on call." This is a form of write skew. Adding a version column to every row does not automatically detect conflicts over a `COUNT(*)` condition.

## 8. Protecting Multi-Row Invariants with a Shared Conflict Point

A common approach is creating a row that represents the rule or data group. Every transaction capable of altering the invariant must update this row using optimistic compare-and-swap. That way, even if they modify different detail rows, they still contend on the same version.

### Example: Guard Row for On-Call Schedules

Create a `shift_policy` row for a group:

| group_id | version |
| --- | ---: |
| 1 | 12 |

Every operation changing the on-call status of group 1 must update the guard row's version within the same transaction. Suppose both T1 and T2 read `version = 12`:

```sql
-- T1 and T2 both try to claim the right to modify the group using the same version.
UPDATE shift_policy
SET version = version + 1
WHERE group_id = 1
  AND version = 12;
```

Only one transaction can update the guard row from version 12. The other transaction will encounter a write conflict or update 0 rows after the winning transaction commits, depending on the isolation level and database engine. The failed transaction must roll back any doctor changes performed earlier.

General workflow:

1. Read the guard row's version and the state of the relevant doctors.
2. Compute changes and validate the invariant on the read data.
3. Update detail rows using their corresponding versions.
4. Update the guard row conditioned on its old version.
5. If any update fails, roll back the entire transaction.
6. If all updates succeed, commit.

You can update the guard row at the beginning of the transaction so transactions in the same group contend on a single point early. However, if a transaction already established a snapshot before waiting on the guard, it may continue reading a stale snapshot depending on the isolation level. Therefore, check the database engine's snapshot creation ordering, or use an isolation level/mechanism that ensures the transaction re-reads data after acquiring the guard. Using Serializable is a clearer choice when the correctness of read-and-lock ordering cannot be proven.

A guard row works only when **every write path capable of affecting the invariant updates it**. If a batch job, another API, or an admin action alters the shift schedule while bypassing the guard row, the protection mechanism breaks.

## 9. Protecting Totals with Summary Rows and Conditional Updates

For capacity or budget invariants, an aggregate value can be stored in one row and updated atomically with a condition. For example, a room has a capacity of 10 people and currently has 7 reserved seats. A transaction wants to add 2 seats:

```sql
UPDATE room_capacity
SET reserved_count = reserved_count + 2,
    version = version + 1
WHERE room_id = 7
  AND reserved_count + 2 <= capacity;
```

The application checks the updated row count:

- One row: reservation succeeded.
- Zero rows: the room does not exist or no longer has sufficient capacity.

Every reservation transaction for room 7 updates the same `room_capacity` row, so writes contend on the same row. After updating the counter successfully, the transaction inserts the reservation details in the same transaction. If inserting the details fails, rollback must revert the counter as well.

A constraint can be added to protect the counter's bounds:

```sql
ALTER TABLE room_capacity
ADD CONSTRAINT ck_reserved_capacity
CHECK (reserved_count >= 0 AND reserved_count <= capacity);
```

This constraint protects the invariant of the `room_capacity` row itself. It does not by itself prove that `reserved_count` always equals the sum of `guest_count` in the reservation table. Consistency between the aggregate number and detail records must be maintained by forcing all insert, update, and cancel reservation operations to update the counter in the same transaction, or by an alternative data model with equivalent guarantees.

A similar pattern works for budgets:

```sql
UPDATE project_budget
SET allocated_amount = allocated_amount + :amount,
    version = version + 1
WHERE project_id = :project_id
  AND allocated_amount + :amount <= budget_limit
  AND version = :expected_version;
```

If the update affects zero rows, the application must not insert allocation details as if it had succeeded. Roll back or handle the insufficient-budget/version-conflict result.

## 10. Constraints, Serializable, and Combined Approaches

Not every invariant should be solved with a guard row. Choose a mechanism suited to the nature of the rule:

| Invariant type | Typically suitable mechanism | Reason |
| --- | --- | --- |
| A row must never have negative quantity | `CHECK (quantity >= 0)` and conditional updates | The condition lies entirely within a single row |
| Email or business code must be unique | `UNIQUE` | The database enforces uniqueness across all write flows |
| No two bookings may overlap | Exclusion constraint if supported, or Serializable/range locking | The condition spans a range of data, including newly inserted rows |
| Total seats must not exceed capacity | Summary row updated atomically or Serializable | Bookings must contend on the same total or be serialized |
| Always at least one person on call | Shared guard row or Serializable | Transactions modify different rows while affecting a set-level condition |
| Transfer between two accounts | Versions on both rows, atomic updates, and appropriate constraints | Must detect changes on each account and preserve balance within one transaction |

### Serializable

Serializable requires transaction outcomes to be equivalent to some serial execution order. Depending on the database engine, enforcement may use locks, predicate/range locks, or dependency tracking that aborts risky transactions. With Serializable Snapshot Isolation, transactions can still read a snapshot, yet may receive a serialization failure at commit or during execution.

The application must be ready to roll back and retry **the entire transaction** with a fresh snapshot. Never retry only the final UPDATE statement, because business decisions were made from data read earlier.

### Constraints

Constraints are often a strong choice for database rules that can be expressed directly. `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and `CHECK` protect data even when multiple applications or batch jobs write concurrently. However, a standard `CHECK` usually only expresses conditions over the current row; do not assume it safely enforces `COUNT` or `SUM` totals across other rows.

### Guard Rows or Summary Rows

A guard row creates a shared conflict point using a version; a summary row stores a value like `reserved_count` for atomic updates. Both can increase contention because many transactions update the same row. Weigh contention levels, resource hotness, and whether data can be partitioned into smaller groups.

## 11. Protecting Multi-Row Update Transactions

A transaction may need to update multiple rows, such as transferring funds between two accounts. Optimistic locking can verify the version on each row:

```sql
BEGIN;

UPDATE account
SET balance = balance - 50,
    version = version + 1
WHERE account_id = 100
  AND version = :version_100
  AND balance >= 50;

-- Must verify exactly 1 row updated.

UPDATE account
SET balance = balance + 50,
    version = version + 1
WHERE account_id = 200
  AND version = :version_200;

-- Must verify exactly 1 row updated.

COMMIT;
```

If either statement updates 0 rows, the transaction must roll back so funds are not debited without being credited, or vice versa. Checking versions on both rows detects concurrent changes on either account.

To reduce deadlocks in locking write paths, transactions should process accounts in a consistent ID order. Even with pure optimistic updates, the database may still acquire internal locks when executing UPDATEs; consistent update ordering also helps reduce circular waits.

If the invariant requires the total funds across both accounts to be conserved, updating both rows inside the same transaction is essential. Never commit between the two statements. Constraints can guard per-row bounds, while the transaction guarantees both changes succeed or roll back together.

## 12. When Should You Use Optimistic Locking?

Optimistic locking is usually suitable when:

- Operations are predominantly reads and only a small fraction of writes collide on the same row.
- Users may keep edit forms open for a long time; the application wants to detect whether the record changed before saving.
- Transactions are short and results can be recomputed after a conflict.
- Holding locks throughout processing would cause unnecessary waiting.
- The application needs clear feedback when the data a user is editing has been modified.

Pessimistic locking or serialization mechanisms may be better suited when conflicts are frequent, operations require immediate guarantees on hot resources, or retries are expensive. Some systems combine both: using optimistic versioning for regular edits and Serializable transactions or coordinating locks for operations with multi-row invariants.

## 13. Common Design Mistakes

### Comparing Version in the Application Without Including It in UPDATE

Reading the version and checking it in Java or a service is insufficient. Another transaction can still update after the check step. The old version must appear in the `WHERE` clause of the write statement.

### Forgetting to Increment Version in One Write Path

If a SQL statement, batch job, or native query updates a row without incrementing the version, clients holding old versions may fail to detect changes. Every write path must follow the version convention.

### Ignoring the Updated Row Count

An `UPDATE` returning 0 rows is not a success. If the application proceeds to commit dependent changes, data state can become corrupted.

### Using One Row's Version to Represent a Group Without Updating It in Every Flow

A guard row protects an invariant only if every transaction capable of altering that invariant updates the guard row. A single write flow bypassing the guard suffices to break the rule.

### Checking Only Individual Rows When Rules Span Multiple Rows

Two separate versions can both match when two transactions modify different rows. Establish a shared conflict point, use appropriate constraints, or use Serializable to protect set-level conditions.

### Retrying Only Part of a Transaction

When an optimistic conflict or serialization failure occurs, the data on which business decisions were based may already be stale. Roll back and re-run the entire relevant unit of work, rather than mechanically resending only the last statement.

## 14. Testing Procedures

To test single-row optimistic locking:

1. Create a row with an initial version, e.g., 1.
2. Open two sessions and have both read the same values and version.
3. Have session A update with `WHERE version = 1`, increment version to 2, and commit.
4. Have session B update with `WHERE version = 1`.
5. Verify session B updates 0 rows or receives the conflict error expected for the ORM/engine.
6. Verify the application does not overwrite A's data and handles the conflict explicitly.

To test multi-row invariants:

1. Set up an initial state satisfying the condition, e.g., two doctors on call.
2. Have T1 and T2 both read that state.
3. Have T1 update the first on-call row and T2 update the second, each using its own version.
4. Commit in an interleaved schedule.
5. If both commit and the invariant breaks, per-row versioning alone has failed to protect the invariant.
6. Enable a guard row, summary row, constraint, or Serializable, and re-run the same schedule.
7. Verify one transaction is rejected, must retry, or is serialized, and the final state still satisfies the condition.

Tests must run against the application's actual isolation level and database engine. Sequential simulations in a single test cannot fully reproduce races between transactions.

## 15. Key Takeaways

- Optimistic locking uses a version or token to detect whether a row changed since it was read.
- The UPDATE statement must compare the old version in `WHERE`, increment the version in the same statement, and verify the affected row count.
- When the version mismatches, the application must handle the conflict, reload, or retry the entire transaction when appropriate.
- A single row's version protects contention on that row; it does not automatically protect conditions depending on multiple rows.
- Write skew can occur when transactions read the same state yet update different rows, violating a set-level invariant.
- Multi-row invariants can be protected via constraints, shared guard/version rows, atomically updated summary rows, or Serializable isolation.
- Every write path must follow the same version/guard convention; a single write path bypassing the mechanism can invalidate the guarantee.
- For transactions updating multiple rows, all steps must live in the same transaction and any conflict must roll back all dependent changes.
