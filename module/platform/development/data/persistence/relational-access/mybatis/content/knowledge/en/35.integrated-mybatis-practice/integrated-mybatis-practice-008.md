# Executing Batches with Generated Keys, Mid-Batch Failures, and Rollback

This hands-on exercise runs an insert job using `ExecutorType.BATCH`, retrieves database-generated ids, intentionally triggers an error midway through an execution group, and verifies rollback using an independent session. The goal is not merely to catch an exception, but to prove which data committed, which ids only existed in memory, and when the error actually surfaced.

This exercise belongs to the **Integrated Practice** chapter of the **MYBATIS** module. The example uses plain MyBatis, Java, and PostgreSQL with a JDBC driver supporting generated keys for the tested batch configuration. If using Spring Boot, shift transaction management consistently to MyBatis-Spring; never mix manually opened sessions from this exercise with Spring-managed transactions.

## 1. Contract to Prove

Execute three scenarios:

1. Six valid rows, flushed in groups of three, committed successfully.
2. First group valid; second group has a duplicate business key midway; roll back the entire transaction.
3. All groups flush successfully, then the application throws an error before commit; rollback still cancels the data.

Conclusions to verify:

- The mapper insert return value in batch mode is not a final update count to sum up.
- Generated keys are inspected after flush per driver capability, never assumed available immediately upon enqueue.
- Flush is not commit.
- Rolling back data does not reset Java id fields back to null.
- Sequences/identities are not required to return a contiguous sequence after rollback.
- Final data observation must use an appropriate independent read scope.

This exercise uses one transaction for all six rows. Changing to per-group commits is a different scenario that can partially succeed and must be evaluated separately.

## 2. Schema for the Test Environment

```sql
CREATE TABLE import_record (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    business_key varchar(100) NOT NULL,
    amount       numeric(12, 2) NOT NULL,
    CONSTRAINT uq_import_record_business_key UNIQUE (business_key),
    CONSTRAINT ck_import_record_amount CHECK (amount > 0)
);
```

Use a test database/schema and synthetic data. Give each run a unique business key prefix, such as `runA-A` and `runA-B`, so runs do not accidentally collide with each other.

Do not rely on ids starting at 1 or being contiguous. Tests must query by known business key/run prefix and match against the actually received ids.

## 3. Parameter Object

```java
package com.example.batch;

import java.math.BigDecimal;

public class ImportRow {
    private Long id;
    private String businessKey;
    private BigDecimal amount;

    public ImportRow() {
    }

    public ImportRow(String businessKey, BigDecimal amount) {
        this.businessKey = businessKey;
        this.amount = amount;
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getBusinessKey() { return businessKey; }
    public void setBusinessKey(String businessKey) {
        this.businessKey = businessKey;
    }

    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }
}
```

The id starts as null. Objects are retained by the caller after job failure to observe the divergence between Java state and database state. That is for testing purposes, not a recommendation to retain full payloads in every job.

## 4. Mapper and XML

Interface:

```java
package com.example.batch;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ImportMapper {
    int insert(@Param("item") ImportRow item);

    List<ImportRow> findByBusinessKeys(@Param("keys") List<String> keys);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.batch.ImportMapper">

  <resultMap id="importRowResult"
             type="com.example.batch.ImportRow"
             autoMapping="false">
    <id property="id" column="id"/>
    <result property="businessKey" column="business_key"/>
    <result property="amount" column="amount"/>
  </resultMap>

  <insert id="insert"
          useGeneratedKeys="true"
          keyProperty="item.id"
          keyColumn="id">
    INSERT INTO import_record (business_key, amount)
    VALUES (
      #{item.businessKey,jdbcType=VARCHAR},
      #{item.amount,jdbcType=NUMERIC}
    )
  </insert>

  <select id="findByBusinessKeys"
          resultMap="importRowResult"
          useCache="false">
    SELECT id, business_key, amount
    FROM import_record
    WHERE business_key IN
    <foreach collection="keys" item="key"
             open="(" separator="," close=")">
      #{key,jdbcType=VARCHAR}
    </foreach>
    ORDER BY business_key
  </select>

</mapper>
```

`keyProperty="item.id"` matches `@Param("item")`. `keyColumn="id"` specifies the generated-key column to retrieve per driver capability.

The read method must only be called with a non-empty key list. Tests must deduplicate the key list when comparing row counts; the failure dataset contains two items with the same business key, while the database cannot store two rows with the same unique key.

Do not call the read method inside the enqueue loop to inspect progress, because a query executing against the database inside a batch executor can trigger flushing of pending writes and alter the experiment.

## 5. Function Running One Batch Transaction

```java
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

public List<Integer> insertInOneTransaction(
        List<ImportRow> rows,
        int flushSize,
        boolean failBeforeCommit) {
    if (flushSize <= 0) {
        throw new IllegalArgumentException("flushSize must be positive");
    }

    List<Integer> groupSizes = new ArrayList<>();
    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.BATCH, false)) {
        try {
            ImportMapper mapper = session.getMapper(ImportMapper.class);
            int pending = 0;

            for (ImportRow row : rows) {
                // Do not sum the return value to infer how many rows were written.
                mapper.insert(row);
                pending++;
                if (pending == flushSize) {
                    inspectFlush(session.flushStatements(), groupSizes);
                    pending = 0;
                }
            }

            if (pending > 0) {
                inspectFlush(session.flushStatements(), groupSizes);
            }

            if (failBeforeCommit) {
                throw new IllegalStateException("Synthetic pre-commit failure");
            }

            session.commit();
            return List.copyOf(groupSizes);
        } catch (RuntimeException failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}

private static void inspectFlush(
        List<BatchResult> results,
        List<Integer> groupSizes) {
    for (BatchResult result : results) {
        groupSizes.add(result.getParameterObjects().size());
        for (int count : result.getUpdateCounts()) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new IllegalStateException(
                    "Failed batch element in "
                        + result.getMappedStatement().getId()
                );
            }
        }
    }
}
```

`sqlSessionFactory` is an injected/provided dependency. The example uses `List.copyOf`, requiring a corresponding Java version.

The helper observes group sizes when flush returns normally. If the driver throws during flush, do not assume full `BatchResult` entries exist for the failed group or every element.

`SUCCESS_NO_INFO` is a valid result indicating success without a specific row count. The function does not sum those counts into an exact total. In this exercise, row counts and id mapping are verified against post-commit data.

The catch block attaches rollback errors as suppressed exceptions so the original error is not lost. It does not turn every commit failure or network drop into a confirmed rollback. The main scenarios in this exercise use data errors or application errors while the connection remains alive; losing a commit response is discussed separately.

Closing the session after commit is also a separate phase: if a resource fails to close after commit was already confirmed, the close error does not automatically revert the transaction to uncommitted.

## 6. Scenario A: Success and Generated Key Reconciliation

Data:

```java
List<ImportRow> rows = List.of(
    new ImportRow("runA-A", new BigDecimal("10.00")),
    new ImportRow("runA-B", new BigDecimal("20.00")),
    new ImportRow("runA-C", new BigDecimal("30.00")),
    new ImportRow("runA-D", new BigDecimal("40.00")),
    new ImportRow("runA-E", new BigDecimal("50.00")),
    new ImportRow("runA-F", new BigDecimal("60.00"))
);

List<Integer> groups = insertInOneTransaction(rows, 3, false);
```

After the function returns normally:

1. All six rows have non-null ids per the tested driver's generated-key support.
2. Each id matches the right business key in the database, rather than checking only the count of ids.
3. A fresh read session sees all six rows and the expected amounts.
4. Contiguous ids are not required.

Independent-session verification:

```java
List<String> keys = rows.stream()
    .map(ImportRow::getBusinessKey)
    .distinct()
    .toList();

List<ImportRow> stored;
try (SqlSession verification = sqlSessionFactory.openSession()) {
    stored = verification.getMapper(ImportMapper.class)
        .findByBusinessKeys(keys);
}
```

Use a map keyed by business key to compare `row.id` with `stored.id`, since the read query orders by business key rather than promising input list order.

If keys are missing or mapped incorrectly, check driver capabilities, generated-key configuration, and the actual batch setup. Do not proceed to evaluate failure/rollback scenarios assuming generated keys already work.

## 7. Scenario B: Failure Midway Through the Second Group

Prepare six items:

```text
Group 1: runB-A, runB-B, runB-C
Group 2: runB-D, runB-B, runB-E
```

The second item of group 2 duplicates a business key from group 1 already flushed in the same transaction.

```java
List<ImportRow> rows = List.of(
    new ImportRow("runB-A", new BigDecimal("10.00")),
    new ImportRow("runB-B", new BigDecimal("20.00")),
    new ImportRow("runB-C", new BigDecimal("30.00")),
    new ImportRow("runB-D", new BigDecimal("40.00")),
    new ImportRow("runB-B", new BigDecimal("50.00")),
    new ImportRow("runB-E", new BigDecimal("60.00"))
);

// In test: expect the call to throw an exception.
insertInOneTransaction(rows, 3, false);
```

Checks after catching the exception in the test:

- There is an error on the flush/JDBC path related to the unique constraint.
- The first three items may already have been assigned generated keys from the first successful flush; in the configuration confirmed in Scenario A, verify this.
- Do not place rigid assertions on the keys of group 2 items, because the driver and error path may not return or map keys as in a successful flush.
- An independent session querying `runB-*` keys sees zero rows from the transaction after successful rollback.
- Remaining ids on the first three Java objects do not prove the data still exists.

Drivers vary in how they abort or report per-element failure in a batch. Do not assume `runB-D` had any committed effect merely because it preceded the duplicate item in the group.

With PostgreSQL, after a statement error inside a transaction, subsequent operations are typically rejected until rollback. Never use a SELECT inside the failed transaction itself to infer final data state.

## 8. Scenario C: Successful Flush Followed by Failure Before Commit

Use six fresh valid keys, such as `runC-A` through `runC-F`:

```java
insertInOneTransaction(rowsForRunC, 3, true);
```

Expected:

1. Both flushes complete and generated keys are populated per the successful configuration.
2. `Synthetic pre-commit failure` is thrown.
3. The catch block calls rollback.
4. A fresh verification session sees zero `runC-*` rows.
5. Java objects may still hold their assigned ids.

This scenario cleanly separates two events: the database executing INSERT inside a transaction and the database committing the transaction. It catches code that calls `commit()` per group or has unintended autocommit settings.

If a group still persists after the rollback test, inspect transaction boundaries, the active session/factory, and whether the rows came from an earlier run. Do not merely delete the rows and ignore the root cause.

## 9. Observing Exception Chains and Update Counts

When a batch fails, capture:

```text
run/chunk/attempt identifier
phase: enqueue, flush, commit, or close
mapped statement
items enqueued in the group and prior flushes
exception type
SQLState, vendor code, and constraint if available
known rollback status
```

Inspect `BatchExecutorException`, cause `BatchUpdateException`, and `SQLException.getNextException()` if present. A top-level message like "Error flushing statements" is insufficient to distinguish a unique constraint violation from a data-type or connection failure.

Remember that update counts belong to one statement group ordered by that group's parameters. When dynamic SQL or interleaved mappers are involved, an array index does not automatically equal the index in the overall business list.

Never infer committed row count from:

- Immediate return values of `mapper.insert()`.
- Count of enqueued items.
- Number of successful flush groups before failure.
- Number of ids populated in Java.

Proof of commit must come from the transaction outcome and proper verification, not intermediate state.

## 10. Why Ids Should Not Be Blindly Reused After Failure

Assigning a generated key into an object is a Java heap mutation. JDBC rollback does not manage the heap to revert those fields.

After a failure, the application should discard or reconstruct commands/objects per its retry contract while establishing the true database outcome. In this exercise, objects are kept for observation; never treat leftover ids as valid persisted records for creating child data.

Sequences/identities can consume values even when transactions roll back. Gaps in id sequences are not proof of lost data and must not be "filled in" just to make a test PASS.

Do not switch to manually reusing old ids just for pretty numbering. Business identifiers and gapless numbering requirements, if any, must be designed separately with an appropriate mechanism.

## 11. Spring Boot Variant: Keeping One Transaction Owner

If implementing this exercise with MyBatis-Spring:

- Bind the mapper to a suitable BATCH-configured factory/template.
- Wrap the entire job inside the required Spring transaction scope.
- Flush via the project-appropriate managed API.
- Never call `commit()`/`rollback()` manually on `SqlSessionTemplate`.
- Never switch executor types midway within an actively managed transactional session.

If an exception is caught and swallowed inside a transactional method, the transaction manager may not receive the expected rollback signal. Let errors propagate or mark rollback according to your chosen framework rules.

A test wrapped in an outer transaction that rolls back at the end can mask whether the service actually commits or not in production. Verification scenarios should read outside the write boundary and reflect real boundaries.

## 12. Distinguishing Failures in This Exercise from Indeterminate Commit Outcomes

Scenarios B and C test rollback while the connection remains active. Losing the connection during commit is a different class of failure:

```text
client sends commit
server may have committed
client loses connection before receiving outcome
```

Calling rollback afterward does not prove the transaction did not commit. Classify outcomes as indeterminate and use business keys/idempotency or a same-transaction receipt to reconcile before retrying.

Because `business_key` has a unique constraint, retrying the exact same payload might hit a duplicate error if the prior attempt committed. However, seeing a unique error is not enough to assume every item was processed identically; verify contents against the contract.

Do not extrapolate "rollback tests PASSED" into a guarantee that all network errors can safely be handled by retrying the whole batch.

## 13. Result Matrix to Record

| Scenario | Flushes before failure | Confirmed commit | Fresh-session query | Java Ids |
| --- | --- | --- | --- | --- |
| A: valid | Succeeded | Yes | All six rows | Match corresponding rows |
| B: unique in group 2 | Group 1 succeeded; group 2 failed | No | Zero rows after successful rollback | Group 1 keys may remain |
| C: app error after flush | All groups succeeded | No | Zero rows after successful rollback | Full keys may remain |

Also note driver version, batch/generated-key options, and actual database settings. A different driver configuration may report different error details or update counts even while transaction atomicity holds.

Do not mark PASS merely upon seeing the expected exception. Every row needs evidence from the error, Java objects, and verification reads.

## 14. Completion Criteria

1. XML uses `@Param`, generated keys, and resultMap consistently.
2. Batch executes with autocommit disabled and a single transaction boundary for the whole batch.
3. The success scenario reconciles each key with the exact business key.
4. Mid-group failure is observed at flush without mispredicting committed row counts.
5. Rollback is verified via an independent session on test data.
6. Tests demonstrate that Java keys and database state have separate lifecycles.
7. Error handling preserves causes and distinguishes indeterminate commits from confirmed rollbacks.

Key-generating batches work reliably when the application clearly understands enqueue, flush, and commit timing. This exercise is complete when those points in time are proven with data rather than inferred from a mapper return value or a non-null id.
