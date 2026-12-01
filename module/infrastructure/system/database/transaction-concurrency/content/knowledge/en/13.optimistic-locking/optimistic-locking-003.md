# Using the Affected Row Count to Detect Conflicts

Optimistic locking assumes that write conflicts do not occur frequently. Instead of locking a row at read time and holding the lock throughout processing, the application reads the data along with a version token, performs processing on the application side, and updates only if that token is still valid.

An `UPDATE` statement with a version condition normally affects exactly one row when the data has not changed. If no row matches, the application knows the state differs from what it relied upon. The **affected row count** therefore serves as the signal for detecting conflicts.

This technique is often called compare-and-swap (CAS): comparing the current value with an expected value, and modifying the data only if the comparison succeeds. In a database, the comparison and update must reside in the same SQL statement to eliminate any gap between checking and writing.

## 1. Why Check the Affected Row Count?

Suppose two users open the same profile at `version = 7`. Both read the display name as `An`. The first user changes it to `Anh`, and the second changes it to `An Nguyen`.

If both run a statement with only `WHERE id = 42`, the second update can overwrite the result of the first. The application has no idea that the data changed since the second user read it.

With optimistic locking, the update statement adds the condition `version = 7` and increments the version upon writing:

```sql
UPDATE customer_profile
SET display_name = 'Anh',
    version = version + 1
WHERE id = 42
  AND version = 7;
```

If no other transaction has updated the row, the statement matches one row, updates the name, and increments the version to 8. If another transaction updated it first, the current version is no longer 7; the statement matches zero rows and the affected row count is 0.

```text
Initial: id=42, display_name='An', version=7

Transaction A reads version=7     Transaction B reads version=7
          |                                  |
          v                                  v
UPDATE ... WHERE version=7        UPDATE ... WHERE version=7
          |                                  |
          v                                  v
Affects 1 row                     Affects 0 rows
version becomes 8                 because current version is already 8
          |                                  |
          v                                  v
Success                           Conflict to handle
```

The version condition prevents the later write from silently overwriting newer data. The database still uses internal locks while executing `UPDATE`, but the application does not have to hold a row lock from the moment of reading until the user submits changes.

## 2. Basic SQL Pattern: Read Version, Conditional Update

A table needs a version column:

```sql
CREATE TABLE customer_profile (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

The application reads the data and version in the same query:

```sql
SELECT id, display_name, version
FROM customer_profile
WHERE id = 42;
```

Suppose the result is `display_name = 'An'`, `version = 7`. When saving changes, the application passes back the version it read:

```sql
UPDATE customer_profile
SET display_name = :new_name,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

The application reads the affected row count:

| Row count | Typical interpretation |
|---:|---|
| `1` | Exactly one row had the expected id and version; update succeeded. |
| `0` | No row matched. The row may have been updated, deleted, does not exist, or failed another condition. |
| Greater than `1` | The update condition does not uniquely identify one record, or a uniqueness assumption is wrong. Investigate. |

With `id` as the primary key, a result greater than 1 should not happen. The application should treat this as an anomaly rather than accepting it as success.

Do not check `version` only on the application side and then run `UPDATE WHERE id = :id`. Between the `SELECT` and the `UPDATE`, another transaction can still update the row. Putting both `id` and `version` conditions inside the `UPDATE` statement itself is what makes the check and modification an atomic operation.

## 3. Example Preventing Overwrites of Inventory Quantity

An inventory deduction operation needs to enforce two conditions: the version has not changed and the current quantity is sufficient to fulfill the shipment.

```sql
UPDATE inventory
SET quantity = quantity - :amount,
    version = version + 1
WHERE product_id = :product_id
  AND version = :expected_version
  AND quantity >= :amount;
```

Suppose the application read `quantity = 10`, `version = 3` and needs to subtract 4. If there are no concurrent updates, the statement changes quantity to 6 and version to 4; the affected row count is 1.

If another transaction sold items or modified inventory, the version may already be 4. The statement with `expected_version = 3` affects 0 rows. The application must re-read the quantity and version, then decide whether to proceed or reject the business operation.

The `quantity >= :amount` condition also protects the inventory invariant directly inside the statement. Do not simply read the quantity, check it in Java, and run an unconditional `UPDATE`, because another transaction could alter the quantity between the two steps.

If the business logic only needs to subtract an amount from the current value without relying on a previously read snapshot, an atomic arithmetic update with an inventory condition can be used:

```sql
UPDATE inventory
SET quantity = quantity - :amount
WHERE product_id = :product_id
  AND quantity >= :amount;
```

In this case, the affected row count still indicates whether the operation satisfied the condition. However, this is an atomic conditional update, not version-based conflict detection. Both techniques can be combined if the business logic requires both.

## 4. Version Must Change on Every Competing Write

A version column is only useful if every update path capable of altering the protected state increments the version or updates an equivalent token.

For example, if application A updates `display_name` and increments the version, while background job B updates `email` without incrementing the version, another application can read the old version and write based on a stale state without detecting the change.

Rules to maintain:

- Every relevant update command must verify the old version and increment to a new version.
- Write paths via batch jobs, manual SQL, stored procedures, and background tasks must also follow the rule.
- Do not let the client choose the new version; the application or database manages version increments.
- The version column should be `NOT NULL` and have a type large enough to avoid overflow over the expected system lifetime.
- If data is updated from multiple applications, agree on a single consistent versioning protocol.

A timestamp can be used as a token, but timestamps may have finite resolution, duplicate values, or skew due to how time is generated. An incrementing integer is usually easier to control. Do not use a timestamp as a version unless the system guarantees each write produces a distinct value.

## 5. How to Read the Affected Row Count in JDBC

JDBC returns the affected row count from `executeUpdate()` on `PreparedStatement`:

```java
String sql = """
    UPDATE customer_profile
       SET display_name = ?,
           version = version + 1
     WHERE id = ?
       AND version = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, newDisplayName);
    statement.setLong(2, customerId);
    statement.setLong(3, expectedVersion);

    int affectedRows = statement.executeUpdate();

    if (affectedRows == 1) {
        // Update succeeded.
    } else if (affectedRows == 0) {
        // No longer matches the read state: handle conflict.
    } else {
        throw new IllegalStateException(
            "Expected one updated row, got " + affectedRows
        );
    }
}
```

This example assumes `id` is the primary key. In a real application, place the update inside a transaction alongside related business operations. If multiple statements must succeed together, an unexpected row count must trigger a rollback of the entire transaction.

### Note on Driver Affected-Rows Semantics

Not all databases and drivers define the row count identically in every scenario. Some drivers report the number of rows actually modified; some modes report the number of rows matched by the condition. MySQL has a difference related to the `CLIENT_FOUND_ROWS` flag in the client protocol.

If an update sets values identical to the existing ones, some configurations may return 0 even though a row matched. To avoid mistaking this for a conflict, the optimistic locking pattern typically increments the `version` column in the same statement. Incrementing the version ensures a matched row always has an actual change in the version column.

Verify the behavior of the JDBC driver and connection settings in use. Do not change driver settings without evaluating other code paths that depend on the affected row count.

For operations that can affect a large number of rows, JDBC also provides `executeLargeUpdate()`, which returns `long`. For batches, `executeBatch()` returns an array of counts; some elements may be `Statement.SUCCESS_NO_INFO` or `Statement.EXECUTE_FAILED`. Never assume every batch element is always an exact non-negative integer.

## 6. Handling Conflicts in Java

A save method can explicitly return a success or conflict result:

```java
public enum UpdateResult {
    UPDATED,
    CONFLICT
}

public UpdateResult updateProfile(
        Connection connection,
        long id,
        long expectedVersion,
        String newName
) throws SQLException {
    String sql = """
        UPDATE customer_profile
           SET display_name = ?,
               version = version + 1
         WHERE id = ?
           AND version = ?
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, newName);
        statement.setLong(2, id);
        statement.setLong(3, expectedVersion);

        int affected = statement.executeUpdate();
        if (affected == 1) {
            return UpdateResult.UPDATED;
        }
        if (affected == 0) {
            return UpdateResult.CONFLICT;
        }

        throw new SQLException(
            "Optimistic update affected an unexpected number of rows: " + affected
        );
    }
}
```

In a real system, a `CONFLICT` result should translate into behavior appropriate for the business domain: prompting the user to reload data, returning HTTP `409 Conflict`, or asking the user to merge changes. Do not automatically turn every 0-row result into a generic server error.

Note that 0 rows does not definitively prove someone else updated the record. The row may have been deleted, the id may not exist, or another business condition may no longer hold. If the application needs to distinguish these cases, design a supplementary check workflow aligned with security and consistency requirements. An extra `SELECT` after receiving 0 only reveals the state at the moment of the supplementary query; it cannot reliably reconstruct conflict history.

## 7. Optimistic Locking in JPA with `@Version`

JPA supports optimistic locking through an attribute annotated with `@Version`. The provider includes the old version in the update condition and increments it upon writing.

```java
@Entity
@Table(name = "customer_profile")
public class CustomerProfile {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Version
    private Long version;

    // getters/setters
}
```

When two EntityManagers read the same entity at version 7, the first flush may generate SQL equivalent to:

```sql
UPDATE customer_profile
SET display_name = ?,
    version = 8
WHERE id = ?
  AND version = 7;
```

If the statement fails to update the expected row, the JPA provider detects an optimistic lock conflict and throws an exception such as `OptimisticLockException`. In Spring, the error may be translated into an exception in the `ObjectOptimisticLockingFailureException` hierarchy depending on the data access layer and exception translation configuration.

```java
@Transactional
public void renameProfile(Long id, String newName) {
    CustomerProfile profile = repository.findById(id)
        .orElseThrow(() -> new EntityNotFoundException("Profile not found"));

    profile.setDisplayName(newName);
    // Dirty checking will detect the change and write on flush/commit.
}
```

The application does not need to read the affected row count manually for regular entity operations; the provider performs the check. However, keep in mind that the exception may occur at `flush()` or at transaction commit, not necessarily immediately at the `save()` call.

If you want earlier detection within a processing flow, you can call `entityManager.flush()` after making changes. That pushes the SQL to the database at that point, though the transaction can still fail at commit for other reasons.

### Bulk Updates Do Not Automatically Share `@Version` Behavior

JPQL bulk updates or native SQL updates typically bypass the persistence context and entity dirty checking. Do not assume that a bulk update automatically applies `@Version` the way single-entity updates do.

For example, JPQL can explicitly put the version into the condition and increment it:

```java
int affected = entityManager.createQuery("""
    update CustomerProfile p
       set p.displayName = :name,
           p.version = p.version + 1
     where p.id = :id
       and p.version = :expectedVersion
    """)
    .setParameter("name", newName)
    .setParameter("id", id)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();

if (affected == 0) {
    throw new OptimisticLockException("Profile was changed or removed");
}
if (affected != 1) {
    throw new IllegalStateException("Unexpected update count: " + affected);
}
```

After a bulk update, the persistence context may still hold stale entities. Consider `clear()` or `refresh()` within an appropriate scope to avoid reading stale data from memory. Bulk operations must be designed and tested separately with respect to the provider's versioning mechanism.

## 8. Checking Row Counts for DELETE and Multiple Rows

Optimistic locking also applies when deleting a single row:

```sql
DELETE FROM customer_profile
WHERE id = :id
  AND version = :expected_version;
```

- 1 row affected: the row with the matching version was deleted.
- 0 rows affected: the row does not exist, was already deleted, or the version no longer matches.

For batch updates, the affected row count should be compared against the expected count if the business logic requires all targets to be updated:

```sql
UPDATE orders
SET status = 'ARCHIVED',
    version = version + 1
WHERE status = 'COMPLETED'
  AND version = :expected_version;
```

If the application expects to update 100 rows but gets 97, the remaining three rows may have changed or no longer meet the condition. If the process requires all 100 rows to succeed, the application must roll back the transaction when the count does not match expectations. If business rules allow partial updates, return a list or way to identify the failed rows for follow-up handling.

A single version condition across multiple rows is usually not enough to protect each row independently. If each row has its own version, the statement must compare the corresponding version for each row, or the application must update per row/batch with specific id-version pairs. Never use a single aggregate affected-rows number to conclude that every record was written against its expected version.

### JDBC Batch and Indeterminate Results

When using `executeBatch()`, the driver returns an array of results corresponding to the statements in the batch if the batch finishes normally. Values may include:

| Value | Meaning |
|---|---|
| Non-negative integer | Affected row count according to the driver's semantics for that statement. |
| `Statement.SUCCESS_NO_INFO` (`-2`) | The statement succeeded, but the driver does not know the exact row count. |
| `Statement.EXECUTE_FAILED` (`-3`) | The corresponding statement failed in the returned batch results. |

The driver can also throw `BatchUpdateException`; `getUpdateCounts()` provides whatever partial counts the driver can report. Whether the batch stops or continues after an error depends on the driver and database. If you must verify that each individual row passed optimistic locking, choose an execution method and driver that provide accurate per-statement counts; do not treat `SUCCESS_NO_INFO` as proof that every row matched its version.

## 9. How Does Conflict Differ from Deadlock and Serialization Failure?

An affected row count of 0 is a way for the application to recognize that an update condition no longer holds. It differs from other concurrency errors:

| Phenomenon | How it is detected | How to handle |
|---|---|---|
| Optimistic conflict | `UPDATE ... WHERE version = ?` affects 0 rows | Re-read, merge, or ask the user to decide |
| Deadlock | The database picks a victim transaction and returns a deadlock error | Roll back the transaction and retry with a bound if the operation is safe |
| Serialization failure | The database reports the transaction cannot complete at the requested isolation level | Roll back and replay the entire transaction per application rules |
| Constraint violation | Violation of unique, foreign key, check, or other constraints | Handle business or input data errors |

An optimistic update statement can still encounter a deadlock or serialization failure. Checking the row count does not replace handling database-returned errors.

## 10. Transaction Scope When Detecting a Conflict

When an update statement returns 0, the current transaction may not have encountered any SQL error. The application must proactively decide whether that outcome causes the entire business operation to fail.

Suppose an order transition operation needs to update both the `orders` table and insert a row into `audit_log`. If updating `orders` fails due to a version mismatch, the application must not commit an audit record claiming the operation succeeded.

```text
BEGIN
  UPDATE orders WHERE id=? AND version=?
       |
       +-- affected = 1 --> INSERT audit_log --> COMMIT
       |
       +-- affected = 0 --> ROLLBACK --> report conflict
```

In Java, let an exception or error result cross the transaction boundary so the transaction manager rolls back. With Spring `@Transactional`, pay attention to rollback rules by exception type and do not catch and swallow the error inside the method if you want the transaction to roll back.

If the application simply returns `CONFLICT` while other changes were already performed earlier in the transaction, those changes must be rolled back before returning the result. Never let a partial business operation commit accidentally.

## 11. Handling After Conflict Detection

When the affected row count is 0, there are several options:

1. **Reload and ask the user to confirm:** suitable for edit forms where users need to review the latest changes before writing further.
2. **Merge changes:** if the fields modified by the user do not conflict from a business perspective, the application can combine changes onto the new version, but must re-evaluate business rules.
3. **Bounded retry:** suitable for operations that can be safely recomputed from the new state, such as updating a counter via atomic addition. Every attempt must re-read the new data and version.
4. **Reject the operation:** suitable when the data has transitioned to a state that no longer permits editing or deletion.

Do not automatically read the new version and resend the old value unchanged without evaluating the business implications. Doing so only turns a detected conflict into an intentional overwrite by the application.

Retries must have a bounded attempt count, appropriate backoff, and guarantee idempotency of side effects. If the transaction already sent an email, emitted an event, or called an external service before detecting the conflict, re-running the entire method could trigger duplicates. Defer side effects until after commit or use a transactional outbox/idempotency key when delivery guarantees are needed.

## 12. Limitations and Edge Cases to Watch

### Without a Version Predicate, Row Count Cannot Detect Overwrites

`UPDATE customer_profile SET display_name = ? WHERE id = ?` usually affects one row even if another transaction just modified the data. A row count of 1 only proves a row matched the SQL predicate; it does not prove the data is still at the version the application read.

### Business Conditions Can Also Make the Count 0

If a statement includes `AND status = 'DRAFT'`, a result of 0 can occur because status transitioned to `SUBMITTED`, even if the version did not change. The application must classify whether this is an invalid business state or a data conflict.

### A Row Might Not Exist

When `UPDATE` returns 0, you cannot blindly report "someone else just edited this." The row may have been deleted, never existed, or been filtered out by authorization predicates. In multi-tenant systems, distinguishing existence from non-existence must be considered carefully to avoid leaking another tenant's data.

### Triggers and Drivers Can Affect Interpretation

The returned count reflects the semantics of the statement and driver. Triggers can perform additional operations; database engines have different rules for reported row counts. Check database/driver documentation if triggers, stored procedures, or multi-step statements participate in the update.

### Versions Can Be Reused or Reverted

If a version is reset to an older value, an old client can accidentally match a previously read token again. This is a form of the ABA problem. Using monotonically increasing, non-reused versions and forbidding clients from setting versions directly reduces this risk.

## 13. Optimistic Locking Implementation Checklist

1. Choose the object to protect and identify every write path that can modify it.
2. Add a `NOT NULL` version column or a token unique per update.
3. Return the version with the data on reads; retain it in DTOs or form state.
4. Add `AND version = :expectedVersion` to `UPDATE` or `DELETE` statements.
5. Increment the version within the same successful statement.
6. Check the affected row count: one row is success for a unique key; zero rows is a conflict or unmet condition; more than one row is anomalous.
7. Roll back related changes if the result does not match expectations.
8. Return a meaningful conflict error to the caller and design reload, merge, or retry behavior.
9. Test two transactions reading the same version and writing concurrently; verify only one update succeeds.
10. Check drivers, triggers, batch updates, and background jobs to ensure counts are interpreted accurately.

## 14. Self-Check

**Why is an `UPDATE` statement with `WHERE id = ?` but without a version predicate insufficient to detect conflicts?**

Because the row still exists and matches the id after another transaction updates it. The statement can affect one row and overwrite the newer value without knowing the client used stale data.

**Does `UPDATE ... WHERE id = ? AND version = ?` returning 0 always mean someone else edited the row?**

No. The row may have been deleted, may not exist, or may fail another condition. It must be interpreted according to the full predicate and business requirements.

**Why should the version be incremented in the UPDATE statement?**

Incrementing the version creates a new token for the next successful write. It also helps avoid cases where a driver reports 0 for a matched row whose business values did not change.

**When does JPA throw an optimistic lock exception?**

The exception typically occurs when the provider flushes SQL or when the transaction commits; it does not necessarily occur immediately at the `save()` call.

**Should you immediately retry with the new version without re-reading and recomputing business logic?**

No. You must read the new state, re-evaluate the change, and retry only if the operation remains valid, safe, and free of duplicated side effects.

Optimistic locking relies on a simple rule: **write only if the data is still at the version the application read**. The SQL statement carrying the version condition performs the atomic comparison; the affected row count tells whether the comparison succeeded. The application must turn that outcome into a clear business decision and keep all related changes within an appropriate transaction boundary.
