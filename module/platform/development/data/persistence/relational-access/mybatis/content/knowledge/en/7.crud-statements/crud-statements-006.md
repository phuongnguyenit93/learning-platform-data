# Conditional Deletion and Protecting Affected Scope

## 1. Deleting Data Is a Scoped Contract

In the MYBATIS module, developers explicitly write SQL while MyBatis handles parameter binding, execution, and result mapping. For a delete command, the SQL's responsibility does not stop at finding the right ID: the application may also need to restrict workspace, owner, deletable status, and the version the user observed.

Example:

```sql
DELETE FROM workspace_document
WHERE workspace_id = ?
  AND owner_id = ?
  AND id = ?
  AND status = 'DRAFT'
  AND version = ?
```

Each condition expresses part of the contract. Omitting `workspace_id` can cross data-scope boundaries; omitting `status` can delete published documents; omitting `version` can delete a revision modified after the caller read the data.

This lesson belongs to the **CRUD Statements** chapter, focusing on MyBatis `<delete>`, condition design, affected row counts, transactions, and dynamic SQL cases that can widen scope unintentionally.

After this lesson, you can:

- Write a delete Mapper with clear mandatory conditions.
- Distinguish ID, access scope, status conditions, and version.
- Handle null/empty lists without dropping record-selection filters.
- Interpret affected row counts before deciding to commit.
- Recognize the limits of preview queries, caching, batching, and cascades.

## 2. Define Scope Before Writing SQL

Before designing the Mapper method, answer:

1. Are you deleting one record, a set of IDs, or a dataset matching criteria?
2. Which workspace/tenant does the record belong to, and is the caller allowed to act?
3. Which statuses are permitted to be deleted?
4. Is detecting concurrently modified data required?
5. If no rows match, what result should be returned?
6. When deleting a set of IDs, are partial results acceptable or must all succeed?
7. Are there related records, cascades, triggers, or audits to consider?

These answers determine the Mapper signature and `WHERE` clause, and should not be deferred until the SQL is already widely used.

### Four Common Condition Groups

| Group | Example | Purpose |
| --- | --- | --- |
| Identifier | `id = #{documentId}` | Select a record or set of records |
| Data scope | `workspace_id = #{workspaceId}` | Keep the operation within a defined data space |
| Owner / data-level permission | `owner_id = #{ownerId}` | Enforce ownership when required by contract |
| Status and concurrency | `status = 'DRAFT' AND version = #{expectedVersion}` | Delete only data still meeting preconditions |

Not every application needs the exact same set of conditions. For instance, an administrative operation has a different scope from an owner's operation and may need a separate method with an explicit contract.

Workspace ID and user ID used for access control must come from a verified application context. Simply adding them to the Mapper is insufficient if the service blindly trusts client-supplied values without authorization checks.

## 3. Basic Structure of `delete` in MyBatis

Mapper interface:

```java
int deleteOwnedDraft(
        @Param("workspaceId") long workspaceId,
        @Param("ownerId") long ownerId,
        @Param("documentId") long documentId,
        @Param("expectedVersion") long expectedVersion);
```

Mapper XML:

```xml
<delete id="deleteOwnedDraft">
  DELETE FROM workspace_document
  WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
    AND owner_id = #{ownerId,jdbcType=BIGINT}
    AND id = #{documentId,jdbcType=BIGINT}
    AND status = 'DRAFT'
    AND version = #{expectedVersion,jdbcType=BIGINT}
</delete>
```

`@Param` belongs to `org.apache.ibatis.annotations.Param`, creating stable names for XML. `#{...}` binds values via JDBC rather than concatenating data into SQL strings.

Do not accept `tableName`, `whereClause`, or comma-joined ID strings from requests to inject via `${...}`. Regular filter values must be bound; SQL structure must be controlled by the application.

### Returned Row Count

In normal update execution mode, the `int` method reflects the command's affected row count per JDBC:

- `1`: one row satisfied the conditions and was affected in the current transaction.
- `0`: no row satisfied all conditions.
- Greater than `1`: violates the single-row deletion expectation; review SQL, constraints, and data.

`0` does not by itself identify the specific cause. The ID may not exist, belong to another workspace, belong to another owner, no longer be `DRAFT`, or have a changed version. The API contract must decide how much detail to expose.

A value of `1` does not mean the transaction has committed. Commit/rollback boundaries still belong to the session or the framework's transaction manager.

## 4. Why Dynamic `where` Can Widen Scope

### 4.1. Pattern to Avoid

```xml
<!-- Flawed design for deleting a single document that requires an ID. -->
<delete id="deleteDocument">
  DELETE FROM workspace_document
  <where>
    <if test="documentId != null">
      id = #{documentId,jdbcType=BIGINT}
    </if>
  </where>
</delete>
```

If `documentId` is null, `<where>` generates no `WHERE` clause because its body is empty. The SQL becomes:

```sql
DELETE FROM workspace_document
```

`<where>` manages `WHERE` syntax and leading connectors; it does not guarantee a limiting condition remains present.

### 4.2. Mandatory Conditions Should Be Fixed

For deleting a specific record, place workspace, owner, and ID in SQL as fixed mandatory parts. The service rejects missing or invalid inputs before calling the Mapper.

Do not wrap all protective conditions inside optional `<if>` blocks. Passing null for a required ID must never mean deleting all remaining documents in the workspace.

If an input contract genuinely allows missing criteria while requiring a no-op outcome, you can produce a non-matching branch such as `AND 1 = 0`. However, that is an explicit design for a specific case, not a substitute for validation and authorization.

### 4.3. Parentheses Are Also Part of Scope Protection

The two expressions below have different meanings:

```sql
WHERE workspace_id = ?
  AND (id = ? OR id = ?)
```

```sql
WHERE workspace_id = ?
  AND id = ? OR id = ?
```

In the second expression, `AND`/`OR` precedence leaves the second `id` branch unconstrained by `workspace_id`. When building dynamic `OR` branches, keep grouping explicit with parentheses or use `IN` properly.

## 5. Self-Contained Schema and Mapper Example

The example uses PostgreSQL and a composite primary key showing that document IDs only need to be unique within a workspace. Source code and SQL are for a standalone practice app; running requires MyBatis, a JDBC driver, and an appropriate DataSource/factory.

### 5.1. Data Table

```sql
CREATE TABLE workspace_document (
    workspace_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    owner_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    last_modified_at TIMESTAMP NOT NULL,
    PRIMARY KEY (workspace_id, id),
    CHECK (status IN ('DRAFT', 'PUBLISHED'))
);

INSERT INTO workspace_document
    (workspace_id, id, owner_id, title, status, version, last_modified_at)
VALUES
    (10, 101, 7, 'Bản nháp A', 'DRAFT', 2, TIMESTAMP '2026-01-10 09:00:00'),
    (10, 102, 7, 'Tài liệu B', 'PUBLISHED', 1, TIMESTAMP '2026-01-11 09:00:00'),
    (10, 103, 8, 'Bản nháp C', 'DRAFT', 0, TIMESTAMP '2026-01-12 09:00:00'),
    (20, 101, 7, 'Bản nháp D', 'DRAFT', 2, TIMESTAMP '2026-01-10 09:00:00');
```

ID `101` appears in two workspaces. Using only `WHERE id = 101` does not identify a unique row in this schema and can affect multiple rows.

The composite primary key enforces per-workspace uniqueness and supports the identification model. Even if an application uses globally unique IDs, the workspace condition may still be needed to enforce access scope.

### 5.2. Mapper Interface

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface DocumentDeleteMapper {
    int deleteOwnedDraft(
            @Param("workspaceId") long workspaceId,
            @Param("ownerId") long ownerId,
            @Param("documentId") long documentId,
            @Param("expectedVersion") long expectedVersion);

    int deleteOwnedDraftsByIds(
            @Param("workspaceId") long workspaceId,
            @Param("ownerId") long ownerId,
            @Param("documentIds") List<Long> documentIds);
}
```

The first method checks a single document's version. The second method has a different contract: it deletes the requested IDs if they are currently owned drafts in the workspace, without checking individual expected versions.

Do not call the two methods equivalent simply because both use `DELETE`. If business rules require per-item versions, design an input contract and SQL condition that satisfy that requirement.

### 5.3. Complete Mapper XML

Place the resource at `mapper/DocumentDeleteMapper.xml` on the classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.DocumentDeleteMapper">
  <delete id="deleteOwnedDraft">
    DELETE FROM workspace_document
    WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
      AND owner_id = #{ownerId,jdbcType=BIGINT}
      AND id = #{documentId,jdbcType=BIGINT}
      AND status = 'DRAFT'
      AND version = #{expectedVersion,jdbcType=BIGINT}
  </delete>

  <delete id="deleteOwnedDraftsByIds">
    DELETE FROM workspace_document
    WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
      AND owner_id = #{ownerId,jdbcType=BIGINT}
      AND status = 'DRAFT'
    <choose>
      <when test="documentIds != null and documentIds.size() > 0">
        AND id IN
        <foreach collection="documentIds" item="documentId"
                 open="(" separator="," close=")">
          #{documentId,jdbcType=BIGINT}
        </foreach>
      </when>
      <otherwise>
        AND 1 = 0
      </otherwise>
    </choose>
  </delete>
</mapper>
```

Do not use `parameterType="long,long,long,long"` to describe multiple arguments. `@Param` creates a named parameter structure; XML references each name in placeholders.

The workspace, owner, and status conditions are always present. For a null/empty list, SQL appends `AND 1 = 0`, preventing it from turning into deleting all drafts in the workspace.

In a core configuration that already has an environment/DataSource, register the resource:

```xml
<mappers>
  <mapper resource="mapper/DocumentDeleteMapper.xml"/>
</mappers>
```

The namespace must match the interface when invoked via a Mapper proxy, and IDs must match method names. Merely placing XML in resources does not mean the current factory has loaded it.

### 5.4. Service Checking Row Counts Before Commit

```java
package example.mybatis;

import java.util.Objects;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class DocumentDeletionService {
    private final SqlSessionFactory factory;

    public DocumentDeletionService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void deleteOwnedDraft(
            long workspaceId,
            long authenticatedOwnerId,
            long documentId,
            long expectedVersion) {
        if (workspaceId <= 0 || authenticatedOwnerId <= 0
                || documentId <= 0 || expectedVersion < 0) {
            throw new IllegalArgumentException("Đầu vào xóa không hợp lệ");
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                DocumentDeleteMapper mapper =
                        session.getMapper(DocumentDeleteMapper.class);
                int changed = mapper.deleteOwnedDraft(
                        workspaceId,
                        authenticatedOwnerId,
                        documentId,
                        expectedVersion);

                if (changed == 0) {
                    throw new IllegalStateException(
                            "Không có tài liệu khớp toàn bộ tiền điều kiện");
                }
                if (changed != 1) {
                    throw new IllegalStateException(
                            "Số dòng xóa vượt kỳ vọng một tài liệu");
                }

                session.commit();
            } catch (RuntimeException failure) {
                session.rollback();
                throw failure;
            }
        }
    }
}
```

This service assumes workspace and owner were resolved via a valid access context before calling. Positive-number checks only validate format; they do not prove ownership or workspace access rights.

The example uses the `SIMPLE` executor with auto-commit disabled to check row count prior to commit. Bad SQL executed under auto-commit cannot be undone simply by detecting the row count afterward and calling rollback.

With the initial data, calling with workspace `10`, owner `7`, document `101`, version `2` matches one row. Row ID `101` in workspace `20` remains intact. If version `1` is passed, no row matches and the service reports the request could not be applied.

### 5.5. Do Not Over-Interpret a Zero Result

If an idempotent API is desired, you can adopt a contract where an already-absent record is considered to have reached the desired state. However, `0` in multi-condition SQL also covers wrong scope, wrong owner, or a status prohibiting deletion.

Do not lump all cases into "deleted successfully" without an explicit API decision. Conversely, do not disclose details about data in another workspace just to explain why deletion failed.

## 6. Deleting by List and the Partial-Result Contract

### 6.1. Reject Early When No IDs Are Provided

In the service, choose one of two contracts:

- Null/empty means no work to do: return `0` before calling the Mapper.
- Null/empty is an invalid request: reject the input.

The example's SQL also includes `AND 1 = 0` to keep behavior no-op if a direct caller still passes an empty list. This complements the service contract rather than replacing validation.

Validate against null elements, invalid IDs, list size limits, and duplicate IDs. A limit such as 100 IDs per request is a reasonable practice convention; real applications choose a limit suited to their database and feature.

### 6.2. Duplicate IDs Do Not Create Extra Rows to Delete

A list `[101, 101]` does not make the database delete the same row twice. If the contract requires deleting all requested IDs, compare against the count of distinct validated IDs, not the raw length of a list containing duplicates.

Deduplication should be performed intentionally while preserving meaning for the caller. Do not treat a row count smaller than the raw list length as proof of missing data or an incomplete SQL query.

### 6.3. Partial Results May Be Valid or Require Rollback

With the initial data:

```java
int changed = mapper.deleteOwnedDraftsByIds(
        10L, 7L, java.util.Arrays.asList(101L, 102L, 103L));
```

Only `101` satisfies all conditions. `102` is `PUBLISHED`, and `103` belongs to another owner. Two contracts can be chosen:

| Contract | When `changed` Is Less Than Distinct Valid IDs |
| --- | --- |
| Delete whichever drafts currently meet conditions | Commit actual affected count and return matching result |
| Must delete the entire requested set | Roll back and report that the full request could not be applied |

The comparison and decision must happen inside the same transaction as the delete statement if partial changes need to be rolled back. Do not split IDs across separate auto-committed sessions only to discover afterward that the total fell short.

Even when the row count matches expectations, proper scope filters are still required. Row counts do not replace workspace/owner conditions in SQL.

### 6.4. Do Not Concatenate IDs into a SQL String

Do not accept `"101,102,103"` and inject it via `${ids}`. Use a typed collection and `<foreach>` with `#{documentId}` to generate placeholders per element.

For very large lists, consider parameter limits, SQL size, and lock duration. Chunking into batches is a separate execution design and must retain the scope conditions on every batch.

## 7. Concurrency: Previewing Does Not Replace Delete-Time Conditions

### 7.1. Gap Between Read and Delete

A workflow may unfold as:

```text
A reads document: DRAFT, version=2
B edits or publishes document
A sends delete request based on what was read
```

If A deletes by ID alone, the current data may no longer match the original intent. Putting status and version into `DELETE` lets the database check preconditions at the moment of impact.

Related edit operations must increment `version` under the same convention. If another write path modifies content without incrementing `version`, version checks cannot detect that change.

### 7.2. COUNT Before DELETE Is Not an Atomic Guarantee

`SELECT`/`COUNT` can be used to preview the intended set or help users understand impact. However, data can change between `SELECT` and `DELETE`.

Even within the same transaction, consistency depends on isolation level and locking. Do not assume two statements under `READ COMMITTED` see the same snapshot or keep the row unchanged.

If upfront locking is needed to coordinate a complex workflow, design a dedicated locking and transaction strategy. The final `DELETE` should still carry necessary business and scope conditions rather than blindly trusting preview results.

### 7.3. Retries Need a Policy

After a committed delete, a retry may return zero. If the response was lost during commit, the caller may also not know whether the first transaction completed.

Idempotency contracts, response design, and auditing help handle such situations. Do not automatically drop version or owner filters on retries just to force the row count to one.

## 8. Related Data, Cascades, and Triggers

### 8.1. Foreign Keys Can Block Deletion or Expand Impact

If related tables reference the document, the database may:

- Reject deletion when constraints forbid orphaned child records.
- Delete child data via configured cascade rules.
- Apply another constraint-declared behavior.

With the example's composite identifier, related foreign keys must include both workspace and document ID if that is how parent records are identified.

Additional schema example:

```sql
CREATE TABLE document_revision (
    workspace_id BIGINT NOT NULL,
    document_id BIGINT NOT NULL,
    revision_number INTEGER NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY (workspace_id, document_id, revision_number),
    FOREIGN KEY (workspace_id, document_id)
        REFERENCES workspace_document(workspace_id, id)
        ON DELETE CASCADE
);
```

When cascade is enabled, deleting one document can delete many revisions. Do not use `changed == 1` as proof that the entire database lost only one row. The primary command's JDBC return value is not an aggregate report of every related record or trigger side effect.

### 8.2. Triggers and Audits Are Part of Actual Behavior

Triggers can validate conditions, write audit logs, or affect other data. Account for those mechanisms when evaluating a delete operation rather than reading only the Mapper SQL.

If auditing must be atomic with deletion, place audit writes in the same transaction or an equivalent guaranteed mechanism. Outbound notifications to external systems must coordinate with commit results; sending before commit can publish an operation that later rolls back.

Rollback also does not automatically undo external side effects. The real contract must consider which components are inside the database transaction and which sit outside it.

## 9. Soft Delete Is a Different Contract

If data must be kept for recovery or internal lookup, a flag or deletion timestamp can be used instead of `DELETE`. The variant below assumes the schema already has `deleted_at`; this column is not in the initial table:

```xml
<update id="markOwnedDraftDeleted">
  UPDATE workspace_document
  SET deleted_at = CURRENT_TIMESTAMP,
      version = version + 1
  WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
    AND owner_id = #{ownerId,jdbcType=BIGINT}
    AND id = #{documentId,jdbcType=BIGINT}
    AND status = 'DRAFT'
    AND version = #{expectedVersion,jdbcType=BIGINT}
    AND deleted_at IS NULL
</update>
```

Soft deletion is still a conditional data modification requiring row-count checks and transactions. It also introduces additional requirements:

- Standard queries must consistently apply the policy for marked records.
- Unique constraints and related data may need redesign.
- Restoration features need their own contract.
- If physical cleanup occurs later, cleanup jobs must still limit scope.

Do not silently switch `DELETE` to `UPDATE` inside a method while keeping a name/return contract that misleads callers into believing data was purged from storage. Choose behavior per product requirements and reflect it clearly in the contract.

## 10. Deleting Old Data with Clear Scope and Batch Size

A cleanup job may have different permissions and contracts from an owner's deletion. For example, deleting old drafts in a workspace needs at least the workspace, status, and a fixed cutoff for the run.

Do not shift a timestamp arbitrarily between batches if doing so makes the job's scope hard to reason about. Timestamp types and time zones must match the storage design; the sample table uses `TIMESTAMP` without time zone.

With PostgreSQL, you can reference the following candidate-limiting structure. This is an illustrative extra method requiring a matching Mapper declaration and positive `batchSize` validation before use:

```xml
<delete id="purgeDraftBatch">
  WITH candidates AS (
    SELECT id
    FROM workspace_document
    WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
      AND status = 'DRAFT'
      AND last_modified_at &lt; #{cutoff,jdbcType=TIMESTAMP}
    ORDER BY last_modified_at, id
    LIMIT #{batchSize,jdbcType=INTEGER}
  )
  DELETE FROM workspace_document AS d
  USING candidates AS c
  WHERE d.workspace_id = #{workspaceId,jdbcType=BIGINT}
    AND d.id = c.id
    AND d.status = 'DRAFT'
    AND d.last_modified_at &lt; #{cutoff,jdbcType=TIMESTAMP}
</delete>
```

Candidates are bounded, while `DELETE` still keeps the workspace and age conditions. This is PostgreSQL-dialect SQL, not MyBatis syntax guaranteed to run on every database. Do not arbitrarily add `LIMIT` to every `DELETE` while ignoring supported syntax.

Batching reduces the unit of impact but changes transaction semantics: committing each batch preserves already-deleted rows if a later batch fails. If full-dataset atomicity is required, evaluate another design rather than assuming chunked batches and one large transaction are equivalent.

Under concurrent updates, a batch's row count and an initial preview do not prove the entire cleanup is finished. Jobs need progress, stop, and retry rules.

Indexes on workspace, status, timestamp, and identifier keys can be evaluated depending on queries. Choose indexes using real data and execution plans; do not treat a suggested index as suitable for every volume or access pattern.

## 11. Batch, Cache, and Spring Boot Integration

### 11.1. Batch Does Not Guarantee Immediate Row Counts

With the `BATCH` executor, Mapper methods may only queue commands into a batch. The immediate return value must not be interpreted as the final row count deleted in the database.

The lesson's service checking `changed == 1` chose `SIMPLE` to preserve that contract. If switching to `BATCH`, handle results at flush time while remaining inside a rollback-capable transaction as required.

Do not use a `boolean`-returning method and assume every executor supplies immediate delete results. The return type does not alter batch execution scheduling.

### 11.2. Caching Can Affect Post-Delete Checks

A standard `<delete>` statement triggers cache clearing per MyBatis's update rules. Local cache and second-level cache have distinct scopes and transaction-coordination timing.

If reads and writes sit in different namespaces with second-level caching enabled, evaluate cross-namespace invalidation. Calling `DELETE` on one Mapper does not guarantee caches in other namespaces or external systems are refreshed.

When verifying post-commit data, reading with a new session and controlling cache settings helps separate database state from cached results. Do not use an in-memory object as proof of post-delete storage state.

### 11.3. Spring-Managed Transactions

In Spring Boot with MyBatis, Mappers are normally injected and transaction boundaries placed on services via the appropriate Spring mechanism. Row-count checks must happen before the transaction commits; when rollback is needed, signal an error handled by the transaction policy.

Mappers must use the proper factory/DataSource and transaction manager. Manually opening a standalone Java session in a service does not mean that session participates in the active Spring transaction.

With framework-managed sessions/templates, do not mechanically copy `commit`, `rollback`, and `close` calls from standalone Java examples. Follow the resource contract of the chosen integration mechanism.

## 12. Testing Affected Scope

Do not check only that the target row is gone. Verify out-of-scope rows remain intact, as that is direct evidence for the protective conditions.

| Scenario | Expected Behavior per Sample Contract |
| --- | --- |
| Valid workspace, owner, ID, DRAFT, and version | Deletes exactly one row |
| Same ID in another workspace | That row remains intact |
| Different owner | Not deleted |
| `PUBLISHED` status | Not deleted |
| Wrong expected version | Not deleted |
| Non-existent ID | Zero or business error per service contract |
| Null/empty list | No data affected |
| List with duplicate IDs | Do not expect row count equal to raw element count |
| ID set with some ineligible items | Partial or rollback per chosen contract |
| Error after `DELETE` before commit | Transaction rolls back per design |
| Cascades/triggers present | Related effects verified separately |
| Concurrent updates | Preconditions checked at delete time |

Run scenarios against a test database with controlled initial data. If using rollback for test isolation, also include cases verifying real commit behavior per application contract.

Mocking the Mapper can test how the service handles zero/one results, but it does not prove SQL retains workspace or empty-list guards. Those properties must be tested through metadata/dynamic SQL and real execution against an appropriate database.

Before/after full-table counts may be unreliable when other transactions modify data. Prefer checking specific keys and scopes of test data.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using ID alone without full identifier | Affects multiple workspaces or wrong scope | Keep full key and mandatory scope conditions |
| Putting all conditions inside `if` | SQL can lose `WHERE` or key filters | Hardcode mandatory conditions |
| Omitting `IN` on empty list | Can delete everything matching remaining filters | Non-matching branch or reject input |
| Joining IDs/`WHERE` via string substitution | Loses parameter binding and risks SQL injection | Typed collection, `foreach`, value binding |
| Not grouping `OR` | Scope filter does not apply to all branches | Use parentheses or `IN` properly |
| Preview succeeded then `DELETE` by ID only | Data changed between the two operations | Keep preconditions in `DELETE` |
| Checking row count after auto-commit | No chance to roll back committed statement | Explicit transaction when checking results |
| Comparing row count to raw list length with duplicates | False missing-row error or unintended rollback | Determine distinct ID set and contract |
| Treating batch immediate return as final row count | Misinterprets success/failure | Handle flush results or choose suitable executor |
| Assuming `changed=1` means only one row lost system-wide | Misses cascades, triggers, and related effects | Verify data graph and database mechanisms |

Additional layers of defense such as database permissions or interceptors blocking certain SQL patterns must be treated as separately configured and verified components. MyBatis core does not automatically understand full business scope just because a statement uses `<delete>`.

## 14. Practice Exercises

1. Apply the sample schema in a test application. Delete draft `101` belonging to workspace `10`, owner `7`, version `2`; confirm row `101` in workspace `20` remains.
2. Reset data and test wrong owner, `PUBLISHED` status, and stale version. Distinguish Mapper zero from the result/exception the service publishes.
3. Generate `BoundSql` for the multi-ID delete method with empty and null lists. Confirm SQL always includes a non-matching condition rather than guessing from XML.
4. Test `[101, 102, 103]` and implement two service variants: accepting partial results or requiring all. Identify when row counts are checked and rolled back.
5. Implement a content update that increments version, then test a delete using the old version. Explain why all related write paths must follow the same version convention.
6. Add the cascading revision table in a test environment. Count documents and revisions separately to explain the limits of the primary delete command's row count.
7. Describe the changes required for soft deletion, cleanup batching, or `BATCH` executor. Point out which contracts no longer resemble deleting a single owner's draft.

Your exercise is complete when you can demonstrate both what was affected and what had to remain untouched, while identifying where commit/rollback is decided. Designing this way turns delete scope into a testable contract instead of relying on unpredictable dynamic conditions.