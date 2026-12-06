# Reading BatchResult and Updated Row Counts

When using `ExecutorType.BATCH`, the `int` returned immediately by a Mapper write method is not the real updated row count. Commands may only have been queued into the batch. To read execution outcomes, inspect `BatchResult` after flushing or the batch metadata inside the exception if execution failed.

It is important to distinguish three numbers: **number of batch groups**, **number of commands within groups**, and **number of database rows affected**. These can differ, and a driver may also report that a command succeeded without providing an exact row count.

## 1. At Which Step Do Results Become Available?

```text
mapper.update(command)
    -> Enqueues command and parameters into batch
    -> Immediate int return cannot be used as real update count

session.flushStatements()
    -> Executes pending batch groups
    -> Returns List<BatchResult> if the flush step completes successfully

session.commit()
    -> Accepts transaction under the appropriate management mechanism
```

Commit can execute remaining pending batches, but `commit()` does not return a `BatchResult` list for application inspection. If business logic needs to read counts before accepting the transaction, flush explicitly, inspect, and then commit.

A query can also trigger an early batch execution when database access is needed. If row-count evidence must be preserved per batch, design controlled flush points rather than calling flush only at the end and assuming it holds the entire execution history.

This mechanism is shown in [MyBatis BatchExecutor](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/BatchExecutor.html).

## 2. What Does BatchResult Contain?

Commonly used APIs:

| API | Meaning |
|---|---|
| `getMappedStatement()` | Statement belonging to the group; ID can identify operation type |
| `getSql()` | SQL of the group |
| `getParameterObjects()` | Parameter objects added to the group in order |
| `getUpdateCounts()` | Array of JDBC update counts after the group executes and returns results |

The singular `getParameterObject()` is a legacy deprecated API; it does not represent the full parameter set of a group. Use the plural form when correlating.

MyBatis groups consecutive calls matching mapped statement and SQL. A single flush can return multiple `BatchResult` instances, for example due to multiple Mapper methods or dynamic SQL producing different shapes. See [BatchResult structure](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/BatchResult.html).

`results.size()` is the number of groups, not total rows. One group can hold many commands, and one command can affect multiple rows.

## 3. Meaning of Values in updateCounts

JDBC uses special constants alongside normal counts:

| Value | Meaning |
|---|---|
| `count >= 0` | Command processed successfully and reported affected row count |
| `0` | Command affected no rows per database/driver semantics |
| `Statement.SUCCESS_NO_INFO` | Succeeded, but exact row count is unavailable |
| `Statement.EXECUTE_FAILED` | Command reported as failed in the relevant batch result metadata |

Do not sum all elements with `Arrays.stream(counts).sum()`. The two special constants are negative integers and are not "negative row counts". Also do not replace `SUCCESS_NO_INFO` with `1` when the contract requires real row counts.

The update counts contract and ordering are described in the [JDBC Statement API](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html#executeBatch()).

Illustrative examples:

| Counts array | Correct conclusion |
|---|---|
| `[1, 1, 1]` | Three commands reported a total of three rows |
| `[5, 0]` | Two commands reported a total of five rows; one command affected no rows |
| `[1, SUCCESS_NO_INFO, 0]` | One row confirmed from counts, one command with unknown count, one reporting 0 |
| `[1, EXECUTE_FAILED]` in relevant exception | One command reported success and one failed; do not conclude data committed |

A count of 0 is not automatically a SQL error. It can be a valid outcome of a conditional UPDATE or a version conflict that business logic must handle.

## 4. Reporting Must Keep Exact and Unknown Counts Separate

If aggregate statistics are needed, a report should separate components:

```text
Number of batch groups
Commands with exact counts
Total rows from exact counts
Commands with SUCCESS_NO_INFO
Commands reported failed
```

Example with `[1, SUCCESS_NO_INFO, 0]`:

```text
Commands with exact counts: 2
Total rows determined from counts: 1
Succeeded commands with unknown row count: 1
```

Do not report "exactly 2 rows updated" by treating unknown as one row. Do not report "entire job succeeded" merely because a group flushed while the transaction has not yet been accepted.

When summing row counts across multiple groups, use a wide enough type such as `long` for the total. Even so, MyBatis's `BatchResult` still exposes `int[]`; using a `long` accumulator does not make individual counts support values beyond that API/driver's range.

## 5. Correlating Counts with Parameter Objects

In a successful flush under standard JDBC semantics, the order of counts corresponds to the order of commands added to the group's batch. `getParameterObjects()` helps tie results back to source requests.

Example:

```java
for (BatchResult result : results) {
    String statementId = result.getMappedStatement().getId();
    int[] counts = result.getUpdateCounts();
    List<Object> parameters = result.getParameterObjects();

    if (counts == null || counts.length != parameters.size()) {
        throw new IllegalStateException("Insufficient data to correlate each command");
    }
    for (int i = 0; i < counts.length; i++) {
        Object parameter = parameters.get(i);
        int count = counts[i];
        // Handle according to the business contract of statementId.
    }
}
```

The length check here belongs to the success path requiring full correlation. Upon `BatchUpdateException`, the counts array may be truncated depending on how the driver handles failures; do not apply the same assumption to the exception path.

The parameter object is not always the raw DTO directly. With a single POJO parameter not annotated with `@Param`, the element may be that POJO. With `@Param("command")` or multiple arguments, the element may be a MyBatis parameter Map. Do not cast everything to one DTO class without checking the Mapper signature.

If a Mapper command is a multi-row INSERT, one batch element can affect hundreds of rows. The corresponding count is for that command, not one count per item in the inner list.

## 6. Example Requiring Exactly One Row per Optimistic Update

Suppose table `inventory` has key `(tenant_id, sku)` along with non-null `available` and `version`. Each update request relies on the previously read version:

```java
package com.example.stock;

public record InventoryChange(
        long tenantId,
        String sku,
        long expectedVersion,
        int newAvailable) {
    public InventoryChange {
        if (tenantId <= 0 || sku == null || sku.isBlank()
                || expectedVersion < 0 || newAvailable < 0) {
            throw new IllegalArgumentException("Invalid inventory change");
        }
    }
}
```

Mapper taking a parameter object directly:

```java
package com.example.stock;

import org.apache.ibatis.annotations.Update;

public interface InventoryMapper {
    @Update({
        "UPDATE inventory",
        "SET available = #{newAvailable}, version = version + 1",
        "WHERE tenant_id = #{tenantId} AND sku = #{sku}",
        "  AND version = #{expectedVersion}"
    })
    int updateAvailable(InventoryChange change);
}
```

Under this contract:

- `1`: exactly one row with matching version was modified.
- `0`: no matching row; either the record does not exist or the version changed.
- Greater than `1`: violates key and update scope assumptions.
- `SUCCESS_NO_INFO`: insufficient evidence to confirm the "exactly one row" condition.

If the driver does not provide sufficiently precise counts, do not claim the optimistic check passed merely because the statement threw no SQL exception. You may need an immediate-execution executor or another verification mechanism suited to the database.

## 7. Checking Results Before Commit

A strict helper for the specific operation type above:

```java
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;

private static void requireOneRowPerCommand(
        List<BatchResult> results, int expectedCommands) {
    long observedCommands = 0;

    for (BatchResult result : results) {
        int[] counts = result.getUpdateCounts();
        List<Object> parameters = result.getParameterObjects();
        if (counts == null || counts.length != parameters.size()) {
            throw new IllegalStateException("Batch results insufficient to verify each request");
        }

        for (int i = 0; i < counts.length; i++) {
            observedCommands++;
            int count = counts[i];
            if (count == Statement.SUCCESS_NO_INFO) {
                throw new IllegalStateException("Driver did not provide exact counts");
            }
            if (count == Statement.EXECUTE_FAILED) {
                throw new IllegalStateException("A batch command was reported failed");
            }
            if (count != 1) {
                throw new IllegalStateException(
                        "Request did not update exactly one row: " + count);
            }
        }
    }

    if (observedCommands != expectedCommands) {
        throw new IllegalStateException("Verified command count does not match submitted count");
    }
}
```

This is not a general-purpose helper for range UPDATEs or upserts. It enforces the business rule "each command must modify exactly one row". Unknown counts are rejected for lack of evidence, not interpreted as a driver-confirmed SQL failure.

Calling it in plain MyBatis:

```java
try (SqlSession session = sqlSessionFactory.openSession(ExecutorType.BATCH, false)) {
    try {
        InventoryMapper mapper = session.getMapper(InventoryMapper.class);
        for (InventoryChange change : changes) {
            mapper.updateAvailable(change);
        }

        List<BatchResult> results = session.flushStatements();
        requireOneRowPerCommand(results, changes.size());
        session.commit();
    } catch (RuntimeException | Error failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This example assumes `changes` has been prepared, factory/Mapper use an appropriate JDBC transaction, and no implicit flush points remove part of the scope under verification. When a count is 0 or lacks information, other commands may have already executed; rollback preserves the contract that the whole set is not partially accepted.

For large sets, you can flush and verify in chunks, accumulating confirmed command counts. If commit still happens only at the end, all chunks remain in the same transaction; flushing does not make them independently durable.

## 8. When Flush Throws an Error, There Is No Complete Result List to Continue With

If JDBC throws `BatchUpdateException`, MyBatis may wrap details in `BatchExecutorException`, and integration layers may further translate/wrap the exception. Search for causes along the actual cause chain.

Details available on `BatchExecutorException`:

| API | Used to |
|---|---|
| `getFailingStatementId()` | Identify the statement of the failing group |
| `getFailingSqlStatement()` | Inspect the SQL of that group |
| `getSuccessfulBatchResults()` | Inspect earlier groups that executed successfully in this flush |
| `getBatchUpdateException()` | Inspect SQLSTATE, driver error code, and partial update counts of the JDBC failure |

See [BatchExecutorException](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/BatchExecutorException.html).

A cause-finding helper:

```java
private static <T extends Throwable> T findCause(Throwable failure, Class<T> type) {
    for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
        if (type.isInstance(cause)) {
            return type.cast(cause);
        }
    }
    return null;
}
```

Example reading diagnostic details:

```java
BatchExecutorException batchFailure = findCause(failure, BatchExecutorException.class);
if (batchFailure != null) {
    String statementId = batchFailure.getFailingStatementId();
    int[] partialCounts = batchFailure.getBatchUpdateException().getUpdateCounts();
    List<BatchResult> priorGroups = batchFailure.getSuccessfulBatchResults();
    // Record appropriate diagnostics, then handle the transaction per error policy.
}
```

Do not assume the failing group already has a complete `updateCounts` array like a successfully returned `BatchResult`. On the error path, the primary source of partial counts is the driver-provided `BatchUpdateException`.

## 9. Partial Counts Do Not Mean All Remaining Commands Never Ran

JDBC allows drivers either to stop on error or to continue processing remaining commands per their documented behavior.

```text
Driver stops:
  Partial counts array may contain only commands prior to the error.

Driver continues:
  Array may contain entries for the whole group, including EXECUTE_FAILED.
```

Count ordering still follows the commands added to the batch. There is insufficient data to assign statuses to missing commands in a truncated array without knowing the driver's behavior.

This contract is specified in the [BatchUpdateException API](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/BatchUpdateException.html).

"Successful" group info only indicates execution completed prior to the failure. It does not prove those groups committed. If the entire job belongs to a non-auto-commit transaction, the owner may need to roll back earlier groups as well.

Do not retry only missing or failed elements while ignoring transaction state. If a prior attempt committed per chunk or its commit outcome is unknown, idempotency and reconciliation contracts are required to avoid duplicate writes.

## 10. Do Not Equate Counts with Input Record Counts

Several reasons cause them to differ:

| Scenario | Why they differ |
|---|---|
| Range-predicate UPDATE | One command can affect many rows |
| Versioned UPDATE | One command can affect 0 rows |
| Multi-row INSERT in one command | One count represents many input rows |
| Upsert/IGNORE | Database/driver has specific affected-row semantics |
| Reassigning identical value | Matched vs. changed row counting must be verified |
| Driver rewrite | May provide detailed counts or `SUCCESS_NO_INFO` depending on case |
| Triggers/auxiliary routines | Do not infer total side effects from the root statement's count |

An input size of `100` only states the application intends to process 100 items. To report "100 rows updated accurately", SQL, counts, and transaction outcomes must align with the contract.

Do not sum counts as a blanket check for all business invariants. For example, two commands modifying the same key could sum to a plausible count yet yield the wrong final state if order or version is wrong.

## 11. Retained Parameter Objects Also Need a Clear Lifecycle

`BatchResult` holds references to parameter objects. If you reuse a mutable bean and mutate it across calls, JDBC-bound values may be captured by the driver in its own way, but the object list used for correlation or generated-key population may point repeatedly to the same mutated instance.

Do not claim every SQL statement will automatically turn into the final mutation's values; that is not a general rule to infer. The real hazard to avoid is losing clear correspondence between requests, Java objects, and results.

Using a separate, stable object per command like the record in the example simplifies correlation. If generated keys must be written back, choose an appropriate model while still avoiding sharing one instance across multiple rows.

After verifying results, do not retain entire `BatchResult` objects along with millions of parameters solely to report totals. Extract needed metrics or minimal identifiers and release unnecessary references. Flushing does not reduce application memory if reporting code itself retains every result.

## 12. Flush Points and Inspection Scope Must Match

A single `flushStatements()` returns the pending groups from that flush, not the entire session history. If an intermediate flush occurred or a query triggered batch execution, the final flush may return fewer results or an empty list.

Therefore, align the flow:

```text
Commands queued in chunk
    -> Flush that chunk
    -> Inspect/record that chunk's results
    -> Proceed to next chunk
    -> Commit when the entire work contract is satisfied
```

Do not leave a read query interleaved among writes while ignoring its potential to alter execution timing. If counts must be checked intentionally, flush and process results before reading per the design.

In MyBatis-Spring, flushing can be invoked through an appropriate API such as a `@Flush` Mapper method, while commit/rollback remains with the transaction manager. Do not manually open a raw session just to inspect another template's batch.

## 13. Verifying Against the Target Database and Driver

Cases to observe:

| Test case | What to verify |
|---|---|
| Batch where all updates match version | Every command has sufficiently exact count per driver |
| One command with stale version | Count 0 is classified as an appropriate business failure |
| Driver reports `SUCCESS_NO_INFO` | Reports do not fabricate row counts; exact-update policy handles clearly |
| Dynamic SQL or multiple Mappers | Multiple `BatchResult` groups appear; total commands correlate properly |
| One command fails mid-batch | Partial counts and prior groups are read accurately |
| Multiple chunk flushes | Final result is not mistaken for full history |
| Interleaved query | Actual flush timing is observed |
| Rollback after flush | No unintended committed changes remain |
| Generated keys | Ordering/target objects receive keys accurately without mutable bean reuse |

Unit testing count parsers with mock arrays protects classification logic. However, actual semantics of update counts, rewrites, and batch failures require integration testing with the target driver/database.

After the transaction finishes, inspect data from an independent session/connection to confirm committed or rolled-back state. "Successful count" and "durably accepted data" are two different milestones.

Reading `BatchResult` properly means preserving correspondence among statement groups, individual commands, count precision, and transaction outcome. When row counts are unknown, represent them as unknown; when each command requires exactly one row, enforce that check before committing rather than inferring it from input size.