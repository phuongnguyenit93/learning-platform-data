# Reading Affected Row Counts to Detect Conflicts

## Lesson Objectives

An `UPDATE` statement can execute validly without throwing an exception yet modify zero rows. If the application ignores this result, users may receive a success notification even though no data was updated. Conversely, a statement intended to modify only a single record that ends up affecting multiple rows must also be caught.

In the **CRUD Statements** chapter of the **MYBATIS** module, this lesson teaches how to use affected row counts as part of the data-write contract. You will intentionally design SQL, read update results, and coordinate transactions to detect conditions that no longer hold, especially with version-based optimistic locking. This connects Mappers, `SqlSession`, parameters, `resultMap`, transactions, batching, caching, testing, and Spring Boot integration.

After this lesson, you can:

- Read row counts from insert/update/delete Mapper methods.
- Distinguish no matching rows, condition conflicts, and SQL execution errors.
- Write conditional updates using ID, data scope, and version.
- Handle `0`, `1`, and greater-than-`1` outcomes accurately per contract.
- Distinguish immediate execution update counts from batch results.
- Test two competing transactions rather than relying solely on success logs.

## 1. No Exception Is Not Enough to Conclude Business Success

Consider the statement:

```sql
UPDATE document_record
SET title = ?
WHERE id = ?;
```

If the ID does not exist, the DB may execute validly and return an affected row count of 0. The syntax is valid and the connection works, yet the requirement to "rename an existing document" was not fulfilled.

A suitable Mapper method to receive the result is:

```java
int rename(@Param("id") long id, @Param("title") String title);
```

The calling layer must inspect it:

```java
int affected = mapper.rename(id, title);
if (affected != 1) {
    // Interpret according to the feature's contract.
}
```

Row counts are only meaningful alongside the SQL and the contract. `affected=0` on an idempotent delete may be acceptable, whereas `affected=0` on mandatory inventory deduction may require failing the entire business flow.

## 2. What Does the Row Count Tell You and Not Tell You?

For a statement expected to affect exactly one record:

| Actual Result | Baseline Interpretation | Typical Action Needed |
| --- | --- | --- |
| `1` | One row matched the conditions and was reported as affected | Continue checks/logic, then commit at the proper boundary |
| `0` | Could not confirm one updated row under the written conditions | Handle preconditions no longer holding or allowed state absent |
| `> 1` | Statement scope exceeded the single-row contract | Raise an invariant error and roll back if inside a transaction |
| Exception | Execution or transaction completion encountered an error | Classify cause, roll back/handle per transaction mechanism |

`1` does not by itself prove the transaction has committed. Nor does it prove every business rule holds if the SQL is missing conditions.

`0` does not by itself prove another user just edited the data. The ID might be wrong, the record deleted, the tenant mismatched, the version stale, or the status ineligible.

DBs/drivers can differ in reporting matched rows vs. actually modified rows, especially when assigning the exact same value again. Therefore, test target behavior and avoid relying on an ambiguous count as sole proof of conflict.

## 3. Mapper Return Types Should Preserve Needed Information

```java
int updateTitle(...);
```

For normal MyBatis write operations, `int` enables direct inspection of the row count. Some Mapper contracts may use `long`, `boolean`, or `void`, though the information preserved for callers differs:

| Return Type | Inspection Capability at Calling Layer |
| --- | --- |
| `int` | Directly distinguishes `0`, `1`, and multiple rows |
| `long` | Also represents the count provided by the execution path |
| `boolean` | Usually only distinguishes whether the row count is positive |
| `void` | Receives no count to check directly |

If the contract requires exactly one row, `boolean` can lose the distinction between one row and many rows. `void` easily leads to ignoring a no-op update.

Examples in this lesson use `int` and an immediate execution strategy such as `SIMPLE`. Do not apply this immediate result-reading approach verbatim to Mappers running under `BATCH`.

## 4. Why Must Conflict Conditions Be Placed in SQL?

### 4.1. Read-Then-Write Without Version Can Lose Updates

Two users both read a document title at version 3. User A edits it, then User B submits content based on the old version.

```text
A reads: title = Bản nháp, version = 3
B reads: title = Bản nháp, version = 3
A writes: title = Bản đã rà soát
B writes: title = Bản gửi khách
```

If both `UPDATE`s only have `WHERE id = ?`, both can affect one row. Checking `affected == 1` then fails to detect that B's data was stale. The SQL lacked the condition needed to detect the conflict.

### 4.2. Checking and Incrementing Version in the Same Statement

One optimistic locking pattern is:

```sql
UPDATE document_record
SET title = ?,
    version = version + 1
WHERE tenant_id = ?
  AND id = ?
  AND version = ?;
```

The application passes the version the user read. The DB updates only if the current version still matches, while incrementing the version in the same operation.

Placing the comparison inside `UPDATE` avoids the gap of "SELECT to check version, then UPDATE by ID alone." A preceding `SELECT` does not guarantee the version remains unchanged until the write executes.

Incrementing `version` also ensures every accepted update produces an actual data change, even if the new title equals the old title. This clarifies the operation's row-count contract across tested DBs/drivers.

## 5. Complete Example: Renaming with Version

### 5.1. Schema and Sample Data

The example uses PostgreSQL and application-supplied IDs:

```sql
CREATE TABLE document_record (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    version BIGINT NOT NULL CHECK (version >= 0)
);

INSERT INTO document_record (id, tenant_id, title, version)
VALUES (101, 7, 'Ban nhap', 3);
```

The primary key guarantees an ID has at most one row. `tenant_id` constrains the business scope; that value must come from an authorized context, not merely unverified user input.

`version` is a data version number, not an update timestamp. All write paths that can modify related data must adhere to the same versioning policy if protection against unintended overwrites is desired.

### 5.2. JavaBean Holding the Data Snapshot

```java
package vn.example.document;

public class DocumentSnapshot {
    private Long id;
    private Long tenantId;
    private String title;
    private Long version;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

### 5.3. Mapper Interface

```java
package vn.example.document;

import org.apache.ibatis.annotations.Param;

public interface DocumentMapper {
    DocumentSnapshot findById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    int renameIfVersionMatches(
        @Param("tenantId") long tenantId,
        @Param("id") long id,
        @Param("expectedVersion") long expectedVersion,
        @Param("newTitle") String newTitle
    );
}
```

The method name explicitly indicates this is a conditional update, not an unconditional overwrite. `expectedVersion` is the version the request is based on.

### 5.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.document.DocumentMapper">
    <resultMap id="documentResult"
               type="vn.example.document.DocumentSnapshot">
        <id property="id" column="id" />
        <result property="tenantId" column="tenant_id" />
        <result property="title" column="title" />
        <result property="version" column="version" />
    </resultMap>

    <select id="findById" resultMap="documentResult">
        SELECT id, tenant_id, title, version
        FROM document_record
        WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
          AND id = #{id,jdbcType=BIGINT}
    </select>

    <update id="renameIfVersionMatches">
        UPDATE document_record
        SET title = #{newTitle,jdbcType=VARCHAR},
            version = version + 1
        WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
          AND id = #{id,jdbcType=BIGINT}
          AND version = #{expectedVersion,jdbcType=BIGINT}
    </update>
</mapper>
```

Values are bound via `#{...}`. There is no need to concatenate version, ID, or title into SQL. The application controls the condition shape, while the DB performs the check and update in the same statement.

The factory must be configured with a data source, transaction setup, and this Mapper loaded before use. This lesson focuses on the update contract rather than repeating full bootstrap setup.

## 6. Interpreting Results in Services and Transactions

### 6.1. Exception Representing Failed Preconditions

An application exception can be defined:

```java
package vn.example.document;

public class WriteConflictException extends RuntimeException {
    public WriteConflictException(String message) {
        super(message);
    }
}
```

The exception name in the example does not claim to identify which user or transaction caused the change. It expresses that the write request no longer satisfies the chosen preconditions.

### 6.2. Standalone MyBatis with SIMPLE

The following method resides in a service using MyBatis directly:

```java
public void renameDocument(
        SqlSessionFactory factory,
        long tenantId,
        long documentId,
        long expectedVersion,
        String newTitle) {
    if (tenantId <= 0 || documentId <= 0 || expectedVersion < 0) {
        throw new IllegalArgumentException("Định danh hoặc version không hợp lệ");
    }
    if (newTitle == null || newTitle.trim().isEmpty()) {
        throw new IllegalArgumentException("Tiêu đề không được rỗng");
    }
    if (newTitle.length() > 200) {
        throw new IllegalArgumentException("Tiêu đề vượt độ dài cho phép");
    }

    try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
        try {
            DocumentMapper mapper = session.getMapper(DocumentMapper.class);
            int affected = mapper.renameIfVersionMatches(
                tenantId, documentId, expectedVersion, newTitle
            );

            if (affected == 0) {
                throw new WriteConflictException(
                    "Tài liệu không còn khớp điều kiện cập nhật"
                );
            }
            if (affected != 1) {
                throw new IllegalStateException(
                    "Cập nhật tài liệu phải tác động đúng một dòng"
                );
            }

            // Related write operations must use this same transaction.
            session.commit();
        } catch (RuntimeException ex) {
            session.rollback();
            throw ex;
        }
    }
}
```

Session types are imported from `org.apache.ibatis.session`; Mapper and exception belong to the example package. Length rules in Java must align with the character and DB policies of the actual application.

Passing `false` to `openSession` disables auto-commit. If the outcome violates the contract, the exception triggers rollback instead of committing earlier changes in the same business flow.

In complete infrastructure code, if rollback also fails, preserve the original cause alongside the rollback error. Do not mask an update error with a success response from an outer layer.

### 6.3. Do Not Return Success Before Commit

When `affected` equals 1, the DB accepted the operation at that execution step. Commit can still fail or completion status may need verification if the connection drops.

Therefore, business completion signals must align with the actual transaction boundary. Do not send emails, publish events to external systems, or return final confirmation based solely on row count if a mandatory completion step has not occurred yet.

A local DB transaction also does not cover external side effects automatically. If a workflow emits events or calls other systems, an appropriate coordination mechanism is required.

## 7. Two Requests Using the Same Version

Suppose both A and B read version 3:

| Step | Request A | Request B | DB State |
| --- | --- | --- | --- |
| 1 | Reads version 3 | | Version 3 |
| 2 | | Reads version 3 | Version 3 |
| 3 | `UPDATE` with `expectedVersion` 3, gets 1 | | A's change is inside transaction |
| 4 | Commits | | Version 4, A's title |
| 5 | | `UPDATE` with `expectedVersion` 3 | Version no longer matches |
| 6 | | Gets 0 and handles conflict per flow | Version 4 preserved |

The table illustrates a simple schedule on PostgreSQL under suitable isolation and operations, such as updating after A committed. If two `UPDATE`s genuinely overlap, the DB may wait on locks; under other isolation levels or conflict scenarios, concurrency errors may surface via exceptions rather than just a 0 result.

What must be verified is that B does not overwrite newer data based on an old version. Both the row-count path and DB exception paths must be handled properly.

Optimistic locking does not mean the DB uses zero locks during `UPDATE`. It means the application detects changes using version preconditions instead of holding locks from read time until the user decides to write.

## 8. A Zero Result Has Multiple Causes

With the example's `WHERE`, 0 may occur because:

- The ID does not exist.
- The document was deleted.
- The tenant does not match the authorized scope.
- The version was incremented by a prior update.
- The input contained a version that was never valid for that record.

There is not enough data to pinpoint the exact reason from the number 0 alone. If the UI needs to distinguish causes, a diagnostic query within the authorized scope can be run, understanding that query's limits.

A `SELECT` after a failed `UPDATE` may observe state modified further by yet another transaction. It is not atomic proof of the exact cause at the moment of the `UPDATE`. Nor should it be used to leak the existence of data outside the tenant or access permissions.

A response like "data is no longer current, please reload" can suffice for an optimistic update contract. Distinguish specific causes only when business requirements truly demand it and a consistent design is in place.

## 9. Other Condition Forms That Also Use Row Counts

### 9.1. Deducting Stock When Sufficient Inventory Exists

```sql
UPDATE product
SET stock = stock - ?
WHERE id = ?
  AND stock >= ?;
```

If the deducted quantity is positive and the statement is intended to update one product, `affected` equal to 1 confirms a row met the condition at update time. `affected` equal to 0 may mean insufficient stock or missing product, not solely a version conflict.

Validate that quantity is positive before running. A negative number could unintentionally increase stock via subtraction. Related order writes still need to share the appropriate transaction.

### 9.2. Preconditioned Status Transition

```sql
UPDATE sales_order
SET status = 'CANCELLED'
WHERE id = ?
  AND status = 'NEW';
```

A result of 0 means it could not transition from `NEW` under this condition. The order may already be cancelled, paid, or non-existent.

If cancellation is designed to be idempotent, a repeated request on an already cancelled order may be treated as complete. However, interpret based on business state and authorized scope; do not turn every 0 into success by default.

### 9.3. Versioned Deletion

```sql
DELETE FROM document_record
WHERE tenant_id = ?
  AND id = ?
  AND version = ?;
```

The version condition prevents deleting a document modified after the user read it. On 0 rows, the application chooses to report that preconditions no longer hold or handle per another defined contract.

### 9.4. Multi-Row Updates Have Their Own Contract

For tasks intentionally processing hundreds of records, results greater than 1 are normal. Do not apply an "must equal 1" rule to every statement.

Specify expected counts explicitly: exact single row, at least one row, at most N rows, or total matching a validated ID set. Compare against input size only after accounting for duplicate IDs, missing records, and extra filters.

## 10. Batch: Reading Row Counts at the Right Time

### 10.1. Immediate Update Return Values Are Not Actual Results

With `ExecutorType.BATCH`, an update call may only bind and queue the command. Do not use:

```java
int affected = mapper.renameIfVersionMatches(tenantId, id, version, title);
if (affected != 1) {
    // Do not use this immediate check while queueing a batch.
}
```

as a conflict-detection pattern for batches. Results must be read after flushing or at the appropriate batch execution step.

### 10.2. Reading BatchResult and Update Counts

```java
List<BatchResult> results = session.flushStatements();

for (BatchResult result : results) {
    int[] counts = result.getUpdateCounts();
    if (counts == null
            || counts.length != result.getParameterObjects().size()) {
        throw new IllegalStateException("Thiếu thông tin xác nhận từng lệnh");
    }

    for (int count : counts) {
        if (count == Statement.SUCCESS_NO_INFO) {
            throw new IllegalStateException(
                "Driver không cung cấp số dòng để kiểm tra tiền điều kiện"
            );
        }
        if (count == Statement.EXECUTE_FAILED) {
            throw new IllegalStateException("Có lệnh batch thực thi thất bại");
        }
        if (count == 0) {
            throw new WriteConflictException("Có lệnh không khớp điều kiện ghi");
        }
        if (count != 1) {
            throw new IllegalStateException("Số dòng không đúng hợp đồng một dòng");
        }
    }
}
```

This snippet is for batches where **every command must affect exactly one row**, importing `java.util.List`, `java.sql.Statement`, and `org.apache.ibatis.executor.BatchResult`. It must sit inside a transaction flow that rolls back when checks fail.

`SUCCESS_NO_INFO` means execution succeeded but the driver did not report a row count; it does not equal 1 and is insufficient to prove version preconditions held. The example rejects unverified results rather than labeling them a known conflict.

Flushing a batch can also throw an exception with partial execution details. Some commands may have already executed before the failure. Requiring all-or-nothing success needs a transaction supporting rollback of those changes.

### 10.3. Do Not Check Using Only the Total Row Count

If two commands must each affect one row, a total sum of 2 is insufficient: one command affecting 2 and another affecting 0 still sums to 2.

Check each result per group and contract. Also preserve a way to correlate results back to input requests when reporting errors; a `BatchResult` can group multiple calls, so not every result object corresponds one-to-one with a single Mapper call.

Flushing only executes queued statements; it does not commit automatically. If an invalid count is detected after flush, roll back before announcing business completion.

## 11. Data Conflicts, DB Errors, and Retry Policies

Three scenarios to separate clearly:

| Scenario | Example | How to Reason About It |
| --- | --- | --- |
| Precondition mismatch | Stale version, insufficient stock | Reload/re-evaluate business logic; do not overwrite blindly |
| Execution error or DB contention | Deadlock, serialization failure, constraint violation | Classify error and handle transaction per policy |
| Uncertain whether transaction completed | Connection dropped during commit | Need verification strategy or suitable idempotency |

Do not blindly retry the same request with the latest version while ignoring the content the user originally read. That turns overwrite protection into an intentional overwrite unapproved by the user.

If business rules allow automatic retry, read appropriate state, recompute decisions, and cap retry attempts. External side effects must be prevented from repeating unintentionally.

Retrying with an old version and receiving 0 can also happen after the prior request committed but its response was lost. That 0 does not distinguish "someone else edited it" from "my prior request succeeded." Idempotency design or request logs may be needed for such workflows.

## 12. Spring Integration and Rollback Scope

When using MyBatis with Spring, Mappers usually run inside Spring-managed transactions. Row-count checks should live in the service and fail the transaction when preconditions do not hold.

Conceptual example:

```java
@Transactional
public void rename(long tenantId, long id, long version, String title) {
    int affected = documentMapper.renameIfVersionMatches(
        tenantId, id, version, title
    );
    if (affected == 0) {
        throw new WriteConflictException("Tài liệu không còn khớp điều kiện");
    }
    if (affected != 1) {
        throw new IllegalStateException("Phải cập nhật đúng một tài liệu");
    }
}
```

This service snippet assumes inputs are validated, the Mapper is injected, the execution strategy provides immediate row counts, and the call actually participates in Spring's transaction mechanism. The annotation belongs to Spring's transaction mechanism.

Do not catch the conflict exception and return normally inside the same transaction if doing so lets earlier writes commit unintentionally. For checked exceptions or custom rollback rules, configure your project's policy properly.

Do not manually call `session.commit()` inside a Spring-managed Mapper to "make sure it saves." Transaction boundaries and completion must stay consistent with the integration layer.

## 13. Testing Conflict Detection

### 13.1. Checking Basic Outcomes

| Input Data | Expected Result per Example |
| --- | --- |
| Valid tenant, ID, and version | One row; title changes, version increments by 1 after commit |
| Stale version | Overwrite rejected; receives 0 in simple flow |
| Non-existent ID | Receives 0, no new record created |
| Mismatched tenant | Receives 0, out-of-scope data unchanged |
| Title violates constraint | Error/validation raised, not treated as success |
| Two consecutive updates with same `expectedVersion` | Second call is no longer valid after version incremented |

### 13.2. Testing Two Independent Transactions

A meaningful concurrency test requires two separate transactional sessions/connections:

1. Create a record at version 3.
2. Have both A and B read version 3 before allowing writes to proceed.
3. Let A update and commit.
4. Let B update with version 3.
5. Verify B did not overwrite A's saved title.
6. Read back in an independent transaction to confirm the final version and data.

Use test synchronization primitives to control execution order rather than arbitrary sleeps. For genuinely overlapping `UPDATE` tests, expect and verify the concurrency error path appropriate to the chosen isolation level.

Do not share a single standard `SqlSession` across two threads to simulate two transactions. That violates session usage boundaries and does not produce the intended DB concurrency model.

### 13.3. Testing Full Business Rollback

If a related write precedes the document update, intentionally trigger a version mismatch and confirm the whole transaction rolls back as designed. Checking only that an exception was thrown does not prove earlier changes rolled back.

For batching, add cases for count 0, driver not reporting exact counts, and exceptions after partial execution. Those differences must be tested against the target driver/DB.

## 14. Common Misinterpretations

| Misconception | Accurate Understanding |
| --- | --- |
| No exception means update succeeded | Must check row counts and finalize transaction |
| Every 0 means someone else edited it | Multiple conditions could fail to match |
| `WHERE` by ID plus checking 1 is enough optimistic locking | Version or preconditions to verify must be in SQL |
| `affected` equals 1 means committed | Execution and commit are two separate steps |
| Correct total count means every statement was right | Can mask one statement affecting too many and one affecting zero |
| `SUCCESS_NO_INFO` means one row | Succeeded, but row count is unknown |
| Switching to `boolean` still checks for exactly one row | `boolean` typically cannot distinguish 1 from multiple rows |
| Retrying by fetching the latest version is always safe | Must re-evaluate business meaning and avoid blind overwrites |
| MyBatis auto-increments version when a `version` field exists | SQL or a configured mechanism must actually perform it |

## 15. Self-Check Exercises

### Exercise 1 — Adding Overwrite Protection

An `UPDATE` only has `WHERE id = #{id}` and the service checks `affected == 1`. Add optimistic locking to detect requests based on stale versions.

**Answer guide:** add `AND version = #{expectedVersion}` and increment `version = version + 1` in the same `UPDATE`; ensure all related write paths follow the versioning policy.

### Exercise 2 — Interpreting Zero

An `UPDATE` conditioned on tenant, ID, and version returns 0. Is there enough evidence to tell the user definitively that "another user just edited the document"?

**Answer guide:** no. The record may not exist, the tenant may mismatch, or the version may be wrong for several reasons. The response must reflect only what is actually known.

### Exercise 3 — Analyzing Batch Results

Two commands each require exactly one row, and their counts are 2 and 0. The sum is 2. Does this meet the contract?

**Answer guide:** no. Each count must be checked individually; one command affected too broadly and one failed to match conditions.

### Exercise 4 — Distinguishing Execution from Completion

`UPDATE` returns 1, then commit fails due to a connection error. Why should success not be returned just because 1 was observed?

**Answer guide:** the row count describes the execution step, not transaction completion. Handle commit status according to the transaction mechanism and the application's verification policy.

## 16. Key Takeaways

Affected row counts are a signal from the statement, not an automatic explanation for every business failure. To detect conflicts, SQL must carry the proper preconditions and callers must interpret results per contract.

Connect four elements: **WHERE conditions, expected row counts, execution timing, and commit/rollback boundaries**. With optimistic locking, checking and incrementing the version in the same statement prevents overwrites based on stale data when all write paths honor that policy.
