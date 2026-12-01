# Handling Concurrent Deletes and Updates After an Object Is Deleted

In a multi-user application, an object can be open on multiple users' screens at the same time. One user deletes the object while another still holds the old data and tries to update it. If the application does not verify the object's status and version, the update operation may fail silently, overwrite a newer change, or even recreate the deleted object.

In Optimistic Concurrency Control, each read can carry a version. When updating or deleting, the application performs the operation only if the version in the database still equals the version it read. **Deletion is also a data change that requires version checking; an update from a stale copy must fail when the object has been deleted or modified.**

## 1. Scenario: One User Deletes While Another Edits

Suppose a document management system has a record:

| id | title | version |
|---:|---|---:|
| 42 | Deployment Plan | 7 |

Users An and Binh both open document `42`. Both receive the content with `version = 7`.

- An decides to delete the document.
- Binh is unaware the document was deleted and continues editing the title.

If An's delete succeeds first, the application must handle Binh's subsequent update request. That request was created from an object that no longer exists in the current state. The system must not automatically treat it as a new document or silently report a successful update.

This is a conflict between two operations with different business semantics: `DELETE` and `UPDATE`.

## 2. Why Is a Version Needed for Both UPDATE and DELETE?

A `version` column enables the application to detect whether the data a user is editing has gone stale.

Example table structure:

```sql
CREATE TABLE document (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    body TEXT,
    version BIGINT NOT NULL DEFAULT 1
);
```

When reading the document, the application retrieves `id`, content, and `version`. When updating, the application places the read version into the `WHERE` condition:

```sql
UPDATE document
SET title = :new_title,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

When deleting, the application also uses the read version:

```sql
DELETE FROM document
WHERE id = :id
  AND version = :expected_version;
```

The application checks the affected row count:

- `1` row: the operation matched the expected object and version.
- `0` rows: the object no longer exists or the version has changed. The operation must not be considered successful under optimistic locking.

For `DELETE`, there is no need to increment the version because the row is removed. For `UPDATE`, the version normally increments after each successful update so stale reads cannot keep writing.

## 3. Two Transactions Reading the Same Version

Suppose An and Binh both read `document 42` at version `7`.

### Case A: The Delete Operation Wins First

`T1` is An's delete transaction; `T2` is Binh's update transaction.

```text
T1 (An)                                  T2 (Binh)
------------------------------------    ------------------------------------
Read document 42, version = 7           Read document 42, version = 7
DELETE WHERE id = 42 AND version = 7
1 row deleted
COMMIT
                                        UPDATE ...
                                        WHERE id = 42 AND version = 7
                                        0 rows updated
```

When `T2` executes the update, row `42` is already gone. The `WHERE` condition no longer matches, so the updated row count is 0. The application realizes that the data Binh holds is stale or the object has been deleted.

### Case B: The Update Operation Wins First

If `T2` updates first, the version increments from `7` to `8`:

```text
T2 (Binh)                                  T1 (An)
--------------------------------------    ------------------------------------
UPDATE ...
WHERE id = 42 AND version = 7
SET version = version + 1
1 row updated; version = 8
COMMIT
                                          DELETE
                                          WHERE id = 42 AND version = 7
                                          0 rows deleted
```

An's delete command no longer matches version `7`. When the application uses optimistic locking properly for both operations, the earlier winning update causes the stale delete request to fail. An needs to reload the current state and apply the application's deletion policy.

These two schedules show that the version creates a shared checkpoint. In each case, only the first operation still matching the old version can succeed; the subsequent operation must handle the conflict.

## 4. What Happens If Only UPDATE Checks Version and DELETE Does Not?

If the update command checks the version condition while the delete command uses only `id`, the following schedule can occur:

1. `T1` reads version `7` and wants to delete.
2. `T2` reads version `7`, updates successfully, and increments the version to `8`.
3. `T1` runs `DELETE FROM document WHERE id = 42`.
4. `T1` deletes version `8` that `T2` just wrote.

This behavior might be acceptable if business rules dictate "a delete request always takes final precedence," but it generally conflicts with optimistic locking because the delete bypassed checking the data the user confirmed deleting. If you want to detect every change since the user read the data, `DELETE` must also include `version = :expected_version`.

Conversely, if only DELETE checks version while UPDATE does not, a stale update can overwrite a newer version while the row still exists. Therefore, competing write operations on the same object must follow a consistent versioning convention.

## 5. Deleted Object: How Should an Update Handle It?

When an update request arrives after the object has been deleted, three situations must be distinguished:

1. **Object does not exist:** it may have been physically deleted or never existed.
2. **Object exists, but version changed:** another transaction updated it earlier.
3. **Object was soft-deleted:** the row still exists in the table, but business status marks it inactive.

The application must not lump all three cases into "update succeeded." It must reflect the true outcome to the caller and avoid writing data into a deleted state.

### Do Not Automatically INSERT When UPDATE Finds No Row

A common mistake is handling zero updated rows by immediately executing `INSERT` or `UPSERT`. This can accidentally recreate an object that someone else just deleted.

For example, if the application uses `INSERT ... ON CONFLICT DO UPDATE` or a `save` method with upsert semantics, a stale request can turn into a create operation. The previous delete then no longer means what the user expected.

Recreate an object only when business logic has an explicit "restore" or "create new version" action with dedicated authorization and state checks. A normal update request must never silently become a restore request.

### Do Not Blindly Retry the Same Stale Payload

When encountering an optimistic lock conflict, retrying the exact same payload and version usually just fails again. Worse, if the version condition is dropped on retry, the application can overwrite newer data or resurrect a deleted state.

The handling workflow should be:

1. Roll back the failed transaction if required by the DBMS.
2. Re-read the current state in a new transaction.
3. Determine whether the object was deleted, changed version, or is no longer accessible.
4. Return an appropriate error or ask the user to review the changes.
5. Reapply business intent only after checking the new state; never automatically replay a stale record.

## 6. Hard Delete and Soft Delete

### Hard Delete

With a hard delete, the row is removed from the table:

```sql
DELETE FROM document
WHERE id = :id
  AND version = :expected_version;
```

After commit, a regular `UPDATE` on the same `id` finds no row and affects 0 rows. This prevents updating deleted rows if the application checks the row count and does not auto-recreate records.

The limitation of hard delete is that once the row disappears, the system often lacks information to distinguish "never existed" from "existed and was deleted." If accurate error reporting, auditing, or syncing with external systems is needed, store history elsewhere or use a tombstone.

### Soft Delete

With a soft delete, the row remains but is marked as deleted:

```sql
ALTER TABLE document
ADD COLUMN deleted_at TIMESTAMP NULL;
```

The delete operation can be:

```sql
UPDATE document
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND deleted_at IS NULL;
```

Every normal update must exclude deleted rows:

```sql
UPDATE document
SET title = :new_title,
    version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND deleted_at IS NULL;
```

If the soft delete succeeded, `version` incremented and `deleted_at` is non-`NULL`. A stale update fails to match both `version` and `deleted_at IS NULL`, so it cannot modify the deleted object.

**Easy-to-miss detail:** if every update query does not include `deleted_at IS NULL`, soft-deleted rows can still be modified. Enforce this rule in a shared data access layer or repository, and ensure special SQL queries also obey it.

## 7. Tombstones Help Distinguish Deleted from Never Existed

A tombstone (deletion marker record) is minimal information retained after an object is deleted. It can live inside the same table via `deleted_at`, or in a separate history table.

Example soft-delete structure that also records who deleted it:

```sql
CREATE TABLE document (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    version BIGINT NOT NULL,
    deleted_at TIMESTAMP NULL,
    deleted_by BIGINT NULL
);
```

Tombstones can help the system:

- Distinguish a deleted id from an id that never existed.
- Respond to stale update requests with a "deleted" status.
- Record audit logs, who performed the deletion, and when.
- Sync deletion events to caches, search indexes, or other services.
- Prevent stale data copies from recreating the object during synchronization.

Tombstones need a retention and cleanup policy. If tombstones are purged too early, an offline device or an old message can reappear long afterward when the system no longer has any trace recognizing that the object was deleted.

## 8. ABA Risk When Reusing IDs

Suppose object `id = 42`, `version = 1` is deleted. Later, the system creates a completely new object while reusing `id = 42` and resetting version back to `1`.

An old client still holds payload `id = 42, version = 1`. When sending an update, `WHERE id = 42 AND version = 1` can match the new object, even though the old client is referring to the object before deletion.

This is a form of the ABA problem: identifier/version values return to an earlier state, fooling a stale operation into thinking the object is still the original one.

It can be prevented by:

- Never reusing IDs of deleted objects.
- Using new IDs (such as UUIDs) for a new object lifecycle.
- Using an immutable `generation` or `incarnation_id` and including it in the update condition alongside version.
- If using tombstones, restoring only through an explicit restore operation that increments version/generation by dedicated rules.

Example of a stronger update condition:

```sql
UPDATE document
SET title = :new_title,
    version = version + 1
WHERE id = :id
  AND incarnation_id = :expected_incarnation
  AND version = :expected_version
  AND deleted_at IS NULL;
```

Even if `id` is reused for business reasons, a different `incarnation_id` prevents a request from an older lifecycle from mistakenly updating the new object.

## 9. Mapping to JPA/Hibernate with @Version

In JPA, `@Version` can be used to enable optimistic locking on an entity:

```java
@Entity
public class Document {

    @Id
    private Long id;

    private String title;

    @Version
    private Long version;
}
```

The provider will use the version in update or delete SQL statements according to its mechanism. Conceptually, an update statement looks like:

```sql
UPDATE document
SET title = ?, version = 8
WHERE id = 42
  AND version = 7;
```

If the row was deleted or the version changed, the affected row count does not match expectations and the provider reports an optimistic locking failure, usually via `OptimisticLockException` or a framework-wrapped exception such as `ObjectOptimisticLockingFailureException` in Spring.

Several points to watch:

- `@Version` must map properly to the ORM-managed version column; do not manually edit version in application code for ordinary operations.
- Errors can surface on `flush()` or `commit()`, not necessarily immediately at the `save()` call.
- An entity deleted in the database but still present in the persistence context is not necessarily valid to update. On flush, the ORM can detect a row count mismatch and throw an optimistic locking exception.
- Bulk JPQL/SQL updates or deletes typically bypass per-entity automatic dirty checking/versioning. When using bulk operations, manually add the version condition, inspect the row count, and synchronize/clear the persistence context appropriately.
- Never catch and ignore `OptimisticLockException`. Roll back the transaction and translate it into an appropriate business response.

## 10. Returning Results to APIs and UIs

An update API can accept a version from the client via a `version` field in the request or HTTP ETag/`If-Match`.

Example payload:

```json
{
  "id": 42,
  "version": 7,
  "title": "Edited plan"
}
```

If using ETag, the server returns a version identifier in a header when reading the resource; the client sends `If-Match` back when updating or deleting. If the resource changed or was deleted, the condition no longer matches and the server rejects the conditional operation.

Common responses depending on the API contract:

| Status | Possible meaning |
|---|---|
| `404 Not Found` | The object currently does not exist or the server does not wish to disclose its existence |
| `410 Gone` | The server knows the object was deleted and wants to explicitly report this state |
| `409 Conflict` | The operation conflicts with the resource's current state |
| `412 Precondition Failed` | The request's `If-Match`/precondition no longer holds |

No single status code is mandatory for every design. Choose a consistent contract: if version mismatch is expressed with `412`, use it consistently for both conditional updates and conditional deletes; if an object was deleted and the API maintains tombstones, `410` can be returned by design.

In the UI, inform the user that the document was deleted or modified by someone else, then refresh the data. Never automatically resubmit old content with the new version unless explicit merge rules exist.

## 11. Repeated Deletes and Idempotency

A user may click the delete button twice, a client may retry after a timeout, or a delete message may be delivered multiple times. The application must decide how to handle repeated delete commands.

With hard delete, the first delete may affect 1 row; the subsequent one affects 0 rows because the object is already gone. With soft delete, the first updates `deleted_at`; the subsequent one no longer matches `deleted_at IS NULL`.

Two common response patterns:

- **Strict result:** the second delete returns "not found" or "already deleted," letting the caller know the state.
- **Idempotent command:** if the API's goal is "ensure the object is no longer active," it can return success when the object is already in the deleted state. Ensure this behavior does not mask an ID that never existed if that distinction matters to business logic.

Idempotency of delete operations does not mean subsequent update operations are also accepted. A late-arriving update command must still verify that the object exists, has not been deleted, and still has a matching version.

## 12. Deleting Objects with Relationships and Side Effects

An object may be referenced by orders, comments, files, or child records. Deleting a parent object can trigger foreign keys, `ON DELETE CASCADE`, triggers, or dedicated cleanup workflows.

When concurrent updates occur on parent and child records, determine:

- Which transaction owns deleting and updating each record.
- How foreign keys prevent child records from referencing a deleted parent.
- Whether cascade delete suits historical data or whether soft delete/archival should be used.
- Whether operations that must succeed together reside inside a single transaction.
- How caches, search indexes, and external services receive deletion events after commit.

Never emit a "deleted" event before the delete transaction commits successfully. If guaranteed post-commit event emission is needed, a transactional outbox is a common design pattern: write an outbox record in the same transaction as the delete operation, then have a worker publish the event afterward.

## 13. Recommended Conflict-Handling Workflow

When an update or delete operation affects zero rows, handle it through a deliberate workflow:

1. **Inspect SQL/ORM result:** determine whether the operation affected exactly one row. For single-object updates by primary key, the expected count is usually 1.
2. **End the current transaction:** roll back on optimistic lock failure or transaction error.
3. **Re-read state:** look up the object by id and, if applicable, incarnation/generation.
4. **Classify:** deleted, never existed, newer version, or no longer authorized.
5. **Respond:** return an appropriate conflict/deleted error; prompt the user to refresh or confirm a new action.
6. **Retry only when safe:** retry the entire business operation with fresh data if policy permits; never drop the version check and never turn an update into an unintended upsert.

If you need to accurately distinguish "deleted" from "never existed," retain a tombstone or audit record. With pure hard deletes, a row count of 0 only tells you the condition no longer matched; it is not enough to determine the cause.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Only UPDATE needs to check version. | DELETE must also check version if changes since the user read the record need to be detected. |
| After a successful delete, an old client can still update if it has the id. | A deleted row no longer matches; do not auto-recreate it with INSERT/UPSERT. |
| UPDATE affecting 0 rows always means a version conflict. | It could mean the id does not exist, was deleted, or the version no longer matches. Classify if business logic requires it. |
| Soft delete needs no special condition on UPDATE. | UPDATE must exclude rows where `deleted_at IS NOT NULL` and check version. |
| Retrying by dropping version resolves conflicts. | That can overwrite newer data or resurrect a deleted object. |
| Using `@Version` protects every SQL statement. | Bulk SQL/JPQL can bypass automatic versioning; manage conditions and row counts manually. |
| IDs can be safely reused and versions reset. | Old requests can match the new object; use new IDs or immutable incarnation/generation values. |

## 15. Self-Check

**Scenario 1:** An and Binh both read a document at version `7`. An deletes with `DELETE WHERE id = 42 AND version = 7` and commits. Binh updates with `UPDATE ... WHERE id = 42 AND version = 7`. What is Binh's result?

**Answer:** The UPDATE statement affects 0 rows because the document was deleted. The application must handle the missing-object or conflict state and not report update success.

**Scenario 2:** Binh updates version `7` to `8` first. An deletes with `version = 7`. What happens?

**Answer:** DELETE affects 0 rows because the current version is `8`. An must reload the state and apply the deletion policy; the stale request cannot be treated as a successful delete.

**Scenario 3:** A table uses soft delete. An UPDATE only has `WHERE id = :id AND version = :version`, without `deleted_at IS NULL`. What is the risk?

**Answer:** If the version is passed properly, stale commands usually will not match after soft delete increments the version. However, a client reading the new version of a deleted row or a write flow bypassing business rules could still update that row. The `deleted_at IS NULL` condition should be enforced as an explicit guard on all ordinary updates.

**Scenario 4:** After deleting `id = 42`, the system creates a new document with the same id and resets version to `1`. An old client holding `id = 42, version = 1` sends an update. Why is this dangerous?

**Answer:** The id/version condition can match the new document even though the old client refers to the old lifecycle. Do not reuse IDs, or add an immutable incarnation/generation value to the update condition.

**Scenario 5:** An ORM uses `@Version`, but a bulk JPQL statement deletes multiple records without checking version. Can you rely on `@Version` to protect that statement?

**Answer:** Never assume that. Bulk operations typically bypass automatic entity versioning. Add appropriate version conditions explicitly, check the affected row count, and synchronize the persistence context.

When handling concurrent deletes, treat deletion as a version change on the object. Any update or delete based on a stale read must verify the current state again; if the object has disappeared or transitioned to deleted, the stale request must be rejected or handled through an explicit restore flow.
