# Detecting Conflicts via Affected Row Count

A conditional `UPDATE` or `DELETE` statement can use its affected row count to indicate whether a change is still valid. In MyBatis, having the Mapper return `int` helps the service distinguish between exactly one row being written and the predicate no longer matching.

This mechanism is effective when the concurrency condition resides directly in SQL, such as record version, current status, or remaining inventory. Checking the row count of a plain `UPDATE WHERE id = ...` alone does not automatically catch lost updates.

## 1. Placing the condition inside the write operation

A read-then-write flow can encounter contention:

```text
A reads document version 4
B reads document version 4
A writes new content
B writes different content based on stale data
```

If both simply update by ID, each statement can return 1 even though B overwrites A's changes. A row count of 1 here only shows that one row matched an overly weak predicate.

Add the expected version to `WHERE`:

```sql
UPDATE document
SET title = :newTitle,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion;
```

The database evaluates the condition and performs the write in the same statement. Once a successful write bumps the version to 5, another statement still demanding version 4 no longer matches along standard concurrent execution paths.

Depending on the database and isolation level, some situations can also produce lock or serialization errors rather than merely returning 0. Those errors still need handling according to a dedicated policy.

## 2. Meaning of 0, 1, and multiple rows

Suppose the SQL statement is designed to affect at most one row by unique key:

| Result | Appropriate interpretation |
|---:|---|
| `1` | One row matching all predicates was processed per the statement/driver contract |
| `0` | No row matched the predicates at execution time; could be a conflict or another state |
| Greater than `1` | Does not match the single-row expectation; inspect predicates, keys, and actual SQL |
| Exception | SQL did not complete normally; do not treat as a 0 result |

For this interpretation to be reliable, the schema must guarantee that the key used in the predicate has the right scope. If `id` is only unique per tenant, both the predicate and corresponding constraint must include the tenant.

A result of 1 also does not mean the transaction has committed. The statement may succeed while a later step in the same transaction fails and rolls back the change.

## 3. Complete optimistic locking Mapper

Assume the `document` table has a unique ID, tenant, and non-null version column:

```sql
CREATE TABLE document (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

Mapper:

```java
package example.document;

import org.apache.ibatis.annotations.Param;

public interface DocumentMapper {
    int updateTitle(@Param("tenantId") long tenantId,
                    @Param("id") long id,
                    @Param("title") String title,
                    @Param("expectedVersion") long expectedVersion);
}
```

XML:

```xml
<mapper namespace="example.document.DocumentMapper">
    <update id="updateTitle">
        UPDATE document
        SET title = #{title},
            version = version + 1
        WHERE tenant_id = #{tenantId}
          AND id = #{id}
          AND version = #{expectedVersion}
    </update>
</mapper>
```

The version and the data modification reside in the same SQL statement. MyBatis does not automatically add a version condition simply because a Java model has a field named `version`.

Incrementing the version on a successful write also ensures the statement genuinely alters version state, even when the new title equals the old title. This makes the update contract clearer against differences between matched rows and changed-value rows in some drivers.

## 4. The service must turn the result into a business decision

```java
public class DocumentWriteConflictException extends RuntimeException {
    public DocumentWriteConflictException(long documentId,
                                           long expectedVersion) {
        super("Unable to update document " + documentId
                + " at version " + expectedVersion);
    }
}
```

```java
@Service
public class DocumentService {
    private final DocumentMapper documentMapper;

    public DocumentService(DocumentMapper documentMapper) {
        this.documentMapper = documentMapper;
    }

    @Transactional
    public void rename(long tenantId,
                        long documentId,
                        String title,
                        long expectedVersion) {
        int affected = documentMapper.updateTitle(
                tenantId, documentId, title, expectedVersion);

        if (affected == 0) {
            throw new DocumentWriteConflictException(
                    documentId, expectedVersion);
        }
        if (affected != 1) {
            throw new IllegalStateException(
                    "Document update affected unexpected row count: "
                            + affected);
        }
    }
}
```

The example assumes the Mapper uses a standard Executor such as `SIMPLE`/`REUSE`, the transaction manager uses the same data source, and the method is called via the Spring proxy. Inputs such as title and version must be validated according to the application contract.

When returning 0, the database has not necessarily thrown a SQL error. The service explicitly throws a runtime exception so the business flow fails and Spring's default rollback rules apply to the entire unit of work.

You may use an appropriate Spring optimistic locking exception instead of a custom one if that is the project convention. The critical point is never ignoring a 0 result and reporting success.

## 5. Do not infer the same single cause for every 0 result

In the example, 0 could result from:

- The record does not exist.
- The record belongs to another tenant and fails the scope predicate.
- The version has changed.
- The record was deleted or an additional condition is no longer true.

The affected row count only shows that the combined condition did not match; it does not provide a granular reason code for each `WHERE` clause predicate.

If the API needs to distinguish those cases, it may have to read additional data under appropriate access and transaction policies. Still, a subsequent SELECT describes state at the time of that follow-up read, not conclusively the exact state at the instant the earlier UPDATE returned 0.

A contract meaning "can no longer update under the supplied conditions" is usually sufficient for versioned edit flows. You do not always need to deduce an overly detailed cause from a single count.

## 6. Quantity condition: atomic inventory decrement

The same mechanism can protect a quantity predicate:

```java
int decreaseStock(@Param("id") long id,
                  @Param("quantity") int quantity);
```

```xml
<update id="decreaseStock">
    UPDATE stock
    SET available = available - #{quantity}
    WHERE id = #{id}
      AND available &gt;= #{quantity}
</update>
```

With `quantity > 0` and a unique ID key:

- Returning 1 indicates the quantity condition was satisfied and the write occurred.
- Returning 0 indicates no row matched the condition; either stock is insufficient or the row was not found.

The service must reject zero or negative quantities per business rules. This SQL does not mean "negative numbers are valid decrement requests"; negative values would invert the subtraction.

An appropriate database constraint on stock state can also add a general layer of protection. The UPDATE condition and the constraint address related aspects without replacing each other's rules.

## 7. Status condition: only one task claims ownership

Suppose multiple workers observe a job in the `READY` state. Instead of just running SELECT and claiming it blindly, use a conditional state transition:

```sql
UPDATE background_job
SET state = 'RUNNING',
    worker_id = :workerId
WHERE id = :id
  AND state = 'READY';
```

A worker only proceeds per contract when the statement reports exactly one row. A worker receiving 0 does not consider itself to have claimed processing ownership.

This is a form of compare-and-set at the data layer: writing only when the old state still holds. In real deployments, you must also define commit of ownership, mid-flight worker crashes, lease timeouts, and retry rules.

A 0 result in this case can be a normal flow meaning "another worker already claimed it," not necessarily a system error to report.

## 8. DELETE can also check version

```xml
<delete id="deleteIfVersionMatches">
    DELETE FROM document
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
</delete>
```

If the document changed after the user loaded the confirmation screen, the delete returns 0 instead of removing the newer version solely by ID.

The row count reported by a statement generally reflects the direct target of the command; do not treat it as the total of all cascading or trigger-driven side effects on other tables.

For soft deletes, you can combine the version and non-deleted state in an UPDATE. Row-count interpretation rules must still match that specific statement's predicates.

## 9. Matched rows vs. changed rows can differ

Consider the SQL:

```sql
UPDATE product
SET name = 'Book'
WHERE id = 10;
```

If the name is already `Book`, one environment may report matched rows while another reports rows whose values actually changed. Some drivers and connection options, especially in the MySQL ecosystem, influence how update counts are reported.

Therefore, for an UPDATE that does not change any values, do not assert that 0 always means the row does not exist or the version conflicted.

The optimistic locking pattern that increments the version ensures every successful match produces an explicit change. Still, verify against the actual driver, connection settings, and statements, especially with stored procedures, upserts, or multi-result updates.

Upsert statements can have different update-count conventions than simple inserts/updates. Do not take a 0/1 rule from one statement and apply it universally to every SQL statement wrapped in `<insert>` or `<update>`.

## 10. Choose a return type that preserves necessary information

MyBatis supports declaring write results as integer, long, boolean, or void per the Mapper contract. For operations requiring an exact single-row check, `int` usually expresses the intent most clearly:

```java
int updateTitle(...);
```

If returning boolean, converting to true/false loses the ability to detect counts greater than 1. If returning void, the service can no longer directly check the update count of that call.

Do not add a SELECT before an UPDATE just to substitute for the returned row count. A SELECT can fetch data for business logic, but concurrency control conditions still need to be checked at the write statement itself.

## 11. The BATCH Executor does not provide the same immediate result

With `ExecutorType.BATCH`, a write call may only queue the statement into the batch. The immediate return value is not the per-statement JDBC row count expected by the service example above.

```java
int affected = batchMapper.updateTitle(...);
// Do not interpret this immediate value as the final update count.
```

Batch execution results are inspected upon flush via `BatchResult` and the update counts provided by the driver. You must also handle special JDBC values like `SUCCESS_NO_INFO`, which do not confirm the exact affected row count for an individual statement.

If the requirement is to decide immediately after each UPDATE whether exactly one row was written, a standard executing Executor may be more suitable. If batching is still used, you must design how flush results map back to individual parameters, check the counts, and roll back when the contract is not met.

Flushing a batch is also not committing a transaction. Some statements may have already been sent before a batch error occurs; rollback ability still depends on the transaction and active resources.

## 12. Do not turn every error into a 0 result

Situations such as unique violations, lost connections, deadlocks, or invalid SQL can throw exceptions. They are not equivalent to a normally completed UPDATE that matched zero rows.

Avoid doing this:

```java
try {
    return mapper.updateTitle(...);
} catch (RuntimeException ex) {
    return 0;
}
```

This hides the difference between a business conflict, an infrastructure failure, and a programming bug. Preserve the exception type and root cause so retry, rollback, and response policies have accurate information.

Conversely, a 0 result does not automatically mark a transaction rollback-only in all flows. If earlier steps already wrote to other tables and the business unit requires atomicity, the service must actively fail the transaction per policy.

## 13. Retries require re-reading and re-evaluating business logic

When an optimistic UPDATE returns 0, do not mechanically bump `expectedVersion` and replay the same data. Doing so can turn conflict detection into overwriting someone else's changes.

Depending on the situation, the application may:

- Return an error so the user reloads and decides how to merge changes.
- Read the new state and recompute an operation that is safe to repeat.
- Perform a bounded number of retries inside an appropriate fresh transaction.

Recomputable operations like incrementing a counter and operations replacing an entire document's content have very different contracts. Choose the policy based on the data's meaning, not solely on the same 0 count.

## 14. Verifying with real data and transactions

An optimistic locking test can start from the same ID and version and have two tasks submit competing updates. Each task uses its own session/transaction and completes it properly.

In an isolation-level scenario where contention surfaces via update counts, expect one write to succeed while the stale-version attempt updates zero rows. Also classify separately any serialization or locking errors the database may return depending on configuration.

Do not force both tasks to get past the UPDATE before allowing commits: one task may be waiting on the other's lock.

| Test | What to verify |
|---|---|
| Matching ID and version | Exactly one row updated, version incremented |
| Stale version | Newer data is not overwritten |
| Mismatched ID or tenant | 0 result interpreted per contract |
| New value equals old value | Update-count behavior is understood, especially with the real driver |
| Error after a previous write | Service rolls back the entire business unit when required |
| Multiple workers claiming a job | Only the worker with a valid result proceeds per ownership rules |
| BATCH path | Immediate count is not used in place of flush results |

Mocking a Mapper to return 0 is useful for checking whether the service reacts properly. To confirm concurrency mechanics and driver update counts, test through real SQL against a representative database.

## 15. Usage rules

Place validity conditions in `WHERE`, design keys to bound the scope of impact, and keep returned row counts in the Mapper contract. The service interprets 0, 1, or multiple rows according to the specific statement and decides on rollback or business feedback.

Combined with properly scoped sessions and transactions, MyBatis provides a clear concurrency-checking path: the database evaluates the condition and applies the change in a single command, while the application acts on the actual outcome.
