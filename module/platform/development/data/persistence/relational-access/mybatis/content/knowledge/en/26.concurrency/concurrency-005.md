# Optimistic Locking Using a Version Column in SQL

Optimistic locking allows an application to read data without holding an exclusive lock while a user or code processes it. When writing, the application instructs the database to update only if the current version still equals the version that was read.

With MyBatis, this mechanism is usually written directly in SQL: adding a `version = expectedVersion` predicate while incrementing the version on a successful update. Afterward, the code must check the affected row count. Merely having a `version` field in a JavaBean does not make MyBatis enforce this safeguard automatically.

## 1. The problem to solve: overwriting from a stale read

Suppose an article is currently at version 7:

| Step | User A | User B |
|---|---|---|
| 1 | Reads article version 7 | |
| 2 | | Reads article version 7 |
| 3 | Edits title and saves | |
| 4 | | Submits data based on version 7 |

If both use:

```sql
UPDATE article
SET title = #{title}, body = #{body}
WHERE id = #{id};
```

B's write can overwrite A's changes. Each person's transaction may be completely valid and commit, yet the intent "save only if the data has not changed since I read it" is left unprotected.

A version column turns that intent into a predicate inside the write statement itself.

## 2. Version-checked update operation

Core SQL:

```sql
UPDATE article
SET title = #{title},
    body = #{body},
    version = version + 1
WHERE id = #{id}
  AND version = #{expectedVersion};
```

Meaning:

- If the version is still the value the client read, the update executes and the version increments.
- If another change has altered the version, the predicate no longer matches and a standard statement affects 0 rows.
- Both checking and updating happen inside a single statement, with no gap between "checking the right version" and "writing the data."

```text
Read version 7
      |
      v
UPDATE ... WHERE version = 7
      |
      +-- Matches ----> save data, version becomes 8
      |
      +-- Does not ---> 0 rows, code handles conflict / missing record
```

At certain isolation levels or under certain contention conditions, the database may raise a serialization/deadlock error instead of merely returning 0 rows. The application still needs appropriate transaction error-handling rules; not every conflict takes the same form.

## 3. Schema and version contract

Example:

```sql
CREATE TABLE article (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

A useful version must be managed consistently:

- Non-null with a clear initial value.
- Incremented on changes that the application wants to detect.
- Never arbitrarily reset by scripts or data import jobs.
- Respected by every relevant write path.

`updated_at` records the update timestamp, but it does not by default replace a version counter. Timestamps can have limited precision, get rounded during serialization, or come from different clocks.

A version column is also not a timestamp, the number of times a user opened a screen, or a request identifier. It represents the state of the record under the chosen update contract.

## 4. Reading and retaining the version with the data

Example bean:

```java
package example.article;

public class ArticleSnapshot {
    private long id;
    private String title;
    private String body;
    private long version;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public String getBody() {
        return body;
    }

    public void setBody(String body) {
        this.body = body;
    }

    public long getVersion() {
        return version;
    }

    public void setVersion(long version) {
        this.version = version;
    }
}
```

The API response might contain:

```json
{
  "id": 10,
  "title": "Initial title",
  "body": "Content",
  "version": 7
}
```

The save request must send back the version of the exact data snapshot the user edited:

```json
{
  "title": "Edited title",
  "body": "Content",
  "expectedVersion": 7
}
```

Do not silently read the latest version right before the write statement and substitute it into the request's `expectedVersion`. That makes the write succeed while ignoring that the user saved on top of a stale snapshot.

At the request-receiving layer, version is a required field that must be validated. If a default value like 0 makes a missing field indistinguishable from a genuine version 0, design the DTO/validation to detect missing fields.

## 5. Complete MyBatis Mapper

Interface:

```java
package example.article;

import org.apache.ibatis.annotations.Param;

public interface ArticleMapper {
    ArticleSnapshot findById(@Param("tenantId") long tenantId,
                             @Param("id") long id);

    int updateIfVersionMatches(
            @Param("tenantId") long tenantId,
            @Param("id") long id,
            @Param("expectedVersion") long expectedVersion,
            @Param("title") String title,
            @Param("body") String body);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.article.ArticleMapper">
    <resultMap id="articleSnapshot" type="example.article.ArticleSnapshot">
        <id property="id" column="id"/>
        <result property="title" column="title"/>
        <result property="body" column="body"/>
        <result property="version" column="version"/>
    </resultMap>

    <select id="findById"
            resultMap="articleSnapshot"
            useCache="false">
        SELECT id, title, body, version
        FROM article
        WHERE tenant_id = #{tenantId}
          AND id = #{id}
    </select>

    <update id="updateIfVersionMatches">
        UPDATE article
        SET title = #{title},
            body = #{body},
            version = version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE tenant_id = #{tenantId}
          AND id = #{id}
          AND version = #{expectedVersion}
    </update>
</mapper>
```

The tenant predicate remains necessary for the application's data scope. The tenant value must come from an appropriately verified context; version is not an authorization mechanism.

`useCache=false` on the read query bypasses the second-level cache for that statement. It does not disable the local cache, nor is it what makes the `UPDATE` statement atomic; the version predicate in the write SQL is the mechanism that prevents stale-version writes.

## 6. Checking row count in the service

```java
package example.article;

import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ArticleService {
    private final ArticleMapper articleMapper;

    public ArticleService(ArticleMapper articleMapper) {
        this.articleMapper = articleMapper;
    }

    @Transactional
    public long save(long tenantId, long id, long expectedVersion,
                     String title, String body) {
        if (expectedVersion < 0) {
            throw new IllegalArgumentException("Invalid version");
        }
        if (title == null || title.isBlank() || body == null) {
            throw new IllegalArgumentException("Invalid article content");
        }

        long nextVersion = Math.addExact(expectedVersion, 1L);

        int affectedRows = articleMapper.updateIfVersionMatches(
                tenantId, id, expectedVersion, title, body);

        if (affectedRows == 0) {
            throw new OptimisticLockingFailureException(
                    "Unable to save article at the requested version");
        }
        if (affectedRows != 1) {
            throw new IllegalStateException("Update did not affect exactly one article");
        }

        return nextVersion;
    }
}
```

The example uses a standard executor such as `SIMPLE`, so the row count is meaningful immediately after the call. `Math.addExact` prevents returning an overflowed number when computing the next version in Java.

MyBatis does not automatically throw an optimistic locking exception merely because an update returns 0. Application code inspects the result and determines the error semantics.

`OptimisticLockingFailureException` is a runtime exception from Spring DAO, so under default rollback rules it can trigger a transaction rollback. If other SQL changes exist in the same transaction, they must also be handled according to the business boundary.

The service returns the next version according to a contract of incrementing by exactly one. If triggers or other mechanisms also modify the version, this calculation is no longer accurate; one responsible source must be agreed upon, or the actual result must be retrieved through an appropriate mechanism.

If the method joins an existing outer transaction, returning from it does not mean the entire outer transaction has committed. Callers must understand the actual commit boundary.

## 7. 0 rows does not always prove someone else just edited it

The example's `WHERE` clause includes ID, tenant, and version. 0 rows could mean:

- The version no longer matches.
- The record was deleted.
- The ID does not exist within the permitted tenant scope.

If status or soft-delete conditions are added, 0 rows could also mean those business conditions no longer hold.

The application can return a general message or perform an extra read to distinguish cases if required. However, that follow-up read is itself a new observation in a concurrent environment; it does not perfectly reconstruct the exact state at the moment the previous statement ran.

Do not remove the tenant condition or leak information about out-of-scope records just to provide a more detailed conflict message.

## 8. Three SQL patterns that break the safeguard

### 8.1. Incrementing version without checking the old version

```sql
UPDATE article
SET title = #{title}, version = version + 1
WHERE id = #{id};
```

The version still increments, yet an old request can still overwrite new data. A change counter alone does not automatically detect stale writes.

### 8.2. Checking version without incrementing after write

```sql
UPDATE article
SET title = #{title}
WHERE id = #{id}
  AND version = #{expectedVersion};
```

If the version remains unchanged, multiple requests carrying the same version can succeed one after another. One save does not invalidate earlier reads.

### 8.3. SELECT version then UPDATE by ID only

```text
Read version, observe match
       |
Another transaction updates
       |
Write by ID, version condition omitted
```

This creates a time-of-check to time-of-use gap. You must keep the comparison directly inside the write statement or use an appropriate locking mechanism covering the entire interval.

## 9. Optimistic locking still involves write locks

The word "optimistic" does not mean the database takes zero locks whatsoever. It usually means the application does not hold an exclusive read lock throughout the processing time before writing.

At update time, the database still coordinates writes on the same row. One transaction may wait for another; afterward, the version predicate either no longer matches or an error occurs depending on the isolation level.

In PostgreSQL under `READ COMMITTED`, a typical scenario is A updating from 7 to 8 and committing, while B updates with predicate 7 and receives 0 rows. Under other isolation levels, test actual conflict behavior rather than assuming the exact same outcome.

Optimistic locking generally fits read-heavy workloads where edit durations can be long and conflicts are rare enough to handle via intentional rejection/retry. If conflicts happen constantly, revisit data granularity and the algorithm rather than merely increasing retry counts.

## 10. Every write path must honor the version

A mapper that enforces a version check cannot protect against another write path that arbitrarily modifies data while leaving the version untouched.

Example:

```sql
UPDATE article
SET body = 'Data imported from background job'
WHERE id = 10;
```

If the version stays 7, a client holding a version-7 read can still succeed with an update and silently overwrite the background job's change.

You should audit:

- Mappers updating individual fields.
- Background jobs and administrative scripts.
- Bulk data import pipelines.
- Database triggers and stored procedures.
- Other applications writing to the same table.

A job with intentional override privileges should still increment the version per the contract so prior readers know the data changed. Skipping version checks on a special write path must be an explicit business decision, not an oversight.

## 11. Handling conflicts: reject, reload, or merge

For user document edits, a conflict response should let them know the underlying data changed and decide how to proceed. Options include reloading, showing a diff, or merging per business rules.

Do not automatically swap `expectedVersion` to the latest value and resubmit the old payload untouched. That turns optimistic locking into a brief delay before still overwriting someone else's changes.

Some operations can be retried more safely, such as a command defined as "increment by an amount" rather than "replace the whole state from an old snapshot." Still, each attempt must re-read/re-check relevant conditions and enforce a retry limit.

If the transaction has failed or is marked rollback-only, retry inside a fresh valid transaction. Keeping the failed session/transaction and repeating the SQL does not recover its state.

External side effects like sending notifications must be coordinated to avoid duplication during retries.

## 12. Version does not replace idempotency

Suppose the server successfully updates from 7 to 8, but the client misses the response due to a network error. The client resends the request with version 7 and receives a conflict.

From this result alone, the client cannot automatically tell whether its prior request succeeded or whether another operation modified the data. If business rules require recognizing repeated requests and returning the prior result, an appropriate idempotency mechanism is needed, typically tied to a request ID and consistently managed outcome data.

Version detects that state no longer matches what was read; it does not uniquely identify a single business execution.

## 13. Updating collections or multiple tables

If an article has child tables such as tags or translations, the root row's version only protects the whole aggregate when all related changes coordinate through that version.

One possible design:

1. Check/update the version on the root row.
2. Modify the necessary child tables.
3. Commit everything within the same transaction.

If a later step fails, rollback must undo both the version increment and the written data. Lock and update ordering across multiple operations should remain consistent to reduce deadlocks.

If a mapper modifies tags without updating the root version, a client holding an old snapshot may miss that change. You must decide whether the version represents only the article row or the entire group of data, and ensure all write paths obey that decision.

## 14. Deletes, rollbacks, and in-memory state

### 14.1. Version-checked deletes

You can use:

```sql
DELETE FROM article
WHERE tenant_id = #{tenantId}
  AND id = #{id}
  AND version = #{expectedVersion};
```

Upon a successful delete, there is no need to increment the version of a row that no longer exists. Still check the row count and handle 0 rows per contract.

If the system reuses the same ID and resets version to 0, a stale read could accidentally match a new entity. Avoid reusing IDs in ways that break identity, or include an appropriate lifecycle discriminator.

### 14.2. Database rollback does not revert JavaBeans

Incrementing the version in SQL is part of the transaction's changes. If the transaction rolls back, that increment is not committed.

However, if code manually mutated `snapshot.setVersion(...)` or bean properties in Java, JDBC rollback does not run setters in reverse. Do not treat bean state kept in memory as proof of a commit.

Prefer returning results across clear boundaries or reloading when needed, rather than mutating a shared input object and expecting rollback to restore it.

## 15. Caches and batches require separate evaluation

### 15.1. Caches can increase conflicts; never drop checks to avoid errors

A stale read from a cache can carry an old version. The write condition causes the request to fail instead of overwriting newer data; that protective effect must be preserved.

If you need to re-read after a conflict, ensure the new read path has appropriate freshness. `clearCache()` only clears the local cache of the session it is called on; it does not clear all second-level caches or transaction snapshots.

Do not fix "too many conflicts from stale cache" by removing the version predicate. Fix the stale data source or the query's cache configuration.

### 15.2. BATCH does not return real row counts immediately on every call

With the `BATCH` executor, the immediate return value of an update method is not the final updated row count as with a standard executor. Results must be inspected after flush according to what the driver/MyBatis supports.

JDBC may return a success status without a specific count for a batch item. That status is insufficient to prove each optimistic update command affected exactly one row.

If per-statement confirmation cannot be determined per the required contract, choose another execution mode or an appropriate SQL mechanism. Do not assume every batch item that does not throw an error passed its version check.

## 16. Testing two reads of the same version

A deterministic test can use two separate sessions/transactions on PostgreSQL at `READ COMMITTED`. Prepare article ID 10, tenant 1, version 7, with the second-level cache excluded from the read query as in this article's XML.

```java
try (SqlSession sessionA = sqlSessionFactory.openSession(
             TransactionIsolationLevel.READ_COMMITTED);
     SqlSession sessionB = sqlSessionFactory.openSession(
             TransactionIsolationLevel.READ_COMMITTED)) {

    ArticleMapper mapperA = sessionA.getMapper(ArticleMapper.class);
    ArticleMapper mapperB = sessionB.getMapper(ArticleMapper.class);

    ArticleSnapshot snapshotA = mapperA.findById(1L, 10L);
    ArticleSnapshot snapshotB = mapperB.findById(1L, 10L);

    assertEquals(7L, snapshotA.getVersion());
    assertEquals(7L, snapshotB.getVersion());

    int changedA = mapperA.updateIfVersionMatches(
            1L, 10L, snapshotA.getVersion(), "Title A", "Content A");
    assertEquals(1, changedA);
    sessionA.commit();

    int changedB = mapperB.updateIfVersionMatches(
            1L, 10L, snapshotB.getVersion(), "Title B", "Content B");
    assertEquals(0, changedB);
    sessionB.rollback();
}
```

This snippet uses plain MyBatis with appropriate JDBC transactions; `SqlSession` and `TransactionIsolationLevel` come from MyBatis, and assertions come from JUnit Jupiter. Do not call these manual commit methods on a session/template managed by Spring.

Afterward, perform an independent read to verify that Content A and version 8 were saved and Content B did not overwrite them. Having two reads capture the same version is the key condition; you do not need a random `sleep` to produce a stale snapshot.

When testing across multiple threads via a Spring service, each worker needs its own transaction and fixture data must be properly prepared/committed. Wait for commits/rollbacks to finish before reading the final state.

## 17. Additional test matrix

| Scenario | Expectation |
|---|---|
| Save with matching version | One row changes and version increments by one |
| Save from stale version | Newer data is not overwritten; appropriate conflict outcome |
| Record deleted | 0 rows handled explicitly |
| Tenant mismatch | Out-of-scope data is not updated |
| SQL step after update fails | Both content and version roll back |
| Business checked exception | Rollback rules match design |
| Background write path | Version is managed consistently |
| Lost response followed by retry | Version is not confused with idempotency |
| Batch | Individual update outcomes are verified as required |
| Different isolation levels | Actual DBMS conflict forms are handled |

Regarding indexes, the primary key usually already locates the row by ID before checking the version. A separate index containing only `version` is not needed by default; it rarely matches how specific records are looked up and adds write overhead. Inspect execution plans against actual lookup keys, especially when identifiers are composite tenant/ID keys.

## 18. Rules to apply

Keep the version from the exact data snapshot that was read, compare and increment it directly within a single write statement, and inspect the affected row count. Other write paths must obey the same contract so change detection has no gaps.

Optimistic locking must go hand in hand with proper transaction boundaries, conflict rules, and reload/merge experiences. When those pieces are clear, MyBatis can implement overwrite protection through explicit SQL that is easy to read and straightforward to verify across concurrent transactions.
