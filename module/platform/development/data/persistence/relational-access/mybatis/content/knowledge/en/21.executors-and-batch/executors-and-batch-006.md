# Flush Timing and the Impact of Interleaved Queries

In `ExecutorType.BATCH`, a write command may have been added to the batch without having run on the database yet. Flushing is the step that sends pending commands to JDBC. Choosing when to flush determines execution group size, when errors surface, and when the application can read batch results.

A query interleaved between write commands can trigger an early batch flush. Therefore, you must observe both the order of mapper calls and the actual execution path of queries, including whether a query is satisfied from cache.

## 1. Four Moments to Keep Separate

```text
Call write mapper
    -> Bind parameters and add command to batch
    -> Flush: execute batch at JDBC
    -> Commit: confirm transaction
```

| Moment | What has happened |
| --- | --- |
| Mapper call returned | Database may not have run the command yet |
| Command added to batch | Executor is holding pending state |
| Flush completed | JDBC has executed the pending work and may return update counts |
| Commit completed | Transaction is confirmed under the management mechanism |

With auto-commit false, multiple flushes can still belong to the same transaction. Flush is not a mini-commit.

## 2. What Points Change Batch State?

| Operation | Typical behavior with BATCH |
| --- | --- |
| `session.flushStatements()` | Executes pending groups and returns `BatchResult` |
| Query actually reaching `BatchExecutor` | Flushes pending commands before executing the query |
| `session.commit()` | Processes pending commands before ending the transaction |
| `session.rollback()` | Discards pending commands and rolls back uncommitted executed work within the transaction scope |
| `session.clearCache()` | Clears local cache; not a batch flush command |
| Building/reading `BoundSql` alone | Does not execute the batch at JDBC |
| Closing session | Not a guarantee to send and commit pending work; close/rollback paths must be understood |

Calling flush when no commands are pending can simply return an empty list. The number of flush API calls does not necessarily equal the number of actual JDBC `executeBatch()` runs.

Observations in this lesson assume standard MyBatis behavior without custom plugins altering execution flow.

## 3. Mapper Example to Observe Interleaved Queries

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ProductBatchMapper {

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    void updatePrice(@Param("id") long id, @Param("price") BigDecimal price);

    @Select("SELECT COUNT(*) FROM product WHERE unit_price >= #{threshold}")
    @Options(useCache = false)
    long countAtLeast(@Param("threshold") BigDecimal threshold);
}
```

The illustrative query disables the second-level cache for easier observation. Standard write commands also clear the session's local cache, so a query following pending writes reaches the executor to run in this case.

`void` on the update method avoids creating the expectation that the immediate return value is the final row count. With BATCH, row count results must be read through the batch mechanism after execution.

## 4. Timeline of an Interleaved Query

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(
        org.apache.ibatis.session.ExecutorType.BATCH, false)) {
    try {
        ProductBatchMapper mapper =
                session.getMapper(ProductBatchMapper.class);

        mapper.updatePrice(1L, new java.math.BigDecimal("100000"));
        mapper.updatePrice(2L, new java.math.BigDecimal("200000"));

        long count = mapper.countAtLeast(new java.math.BigDecimal("150000"));

        mapper.updatePrice(3L, new java.math.BigDecimal("300000"));
        java.util.List<org.apache.ibatis.executor.BatchResult> tail =
                session.flushStatements();

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

This example assumes factory/mapper are configured, an appropriate JDBC transaction is used, and the table supports transactions.

Actual flow:

```text
Update 1 -> Add batch
Update 2 -> Add batch

countAtLeast(...)
    -> Flushes group of update 1 and 2
    -> Executes SELECT in the same transaction
    -> Returns count

Update 3 -> Starts new batch
flushStatements()
    -> Executes update 3
    -> Returns results for the just-flushed portion

commit()
    -> No pending updates remain in the example
    -> Commits transaction
```

The query can read changes from updates 1 and 2 before commit because they have been executed in the same transaction. Seeing new data in the query does not mean those changes are committed for other transactions.

The variable `tail` only holds results from the explicitly flushed portion, namely update 3 in this example. It does not automatically retain results from updates 1 and 2 that were flushed before the query.

## 5. Implicit Flushes Can Cause Missed Result Collection Points

When `BatchExecutor` flushes before a query, the flush result list is consumed inside the internal execution path; the SELECT method does not return it to the caller as `BatchResult`.

If you later call:

```java
session.flushStatements();
```

with no new writes, the result may be empty. Do not conclude the earlier commands never ran or try to recover all old batch results from that empty flush.

If business logic needs to check update counts before reading further, flush explicitly before the query:

```java
mapper.updatePrice(1L, new java.math.BigDecimal("100000"));
mapper.updatePrice(2L, new java.math.BigDecimal("200000"));

java.util.List<org.apache.ibatis.executor.BatchResult> results =
        session.flushStatements();

for (org.apache.ibatis.executor.BatchResult result : results) {
    int[] counts = result.getUpdateCounts();
    // Apply the application's row-count/status verification policy here.
}

long count = mapper.countAtLeast(new java.math.BigDecimal("150000"));
```

After an explicit flush, the query has no pending write group left to send. MyBatis may still pass through internal flush handling, but there is no old write batch left to re-execute.

When inspecting `counts`, handle `Statement.SUCCESS_NO_INFO` and relevant JDBC statuses properly; do not treat every element as a non-negative row count. A driver reporting success without a row count does not prove each command affected exactly one row if business rules require that guarantee.

## 6. Loop Patterns That Fragment Batches

```java
for (PriceChange change : changes) {
    mapper.updatePrice(change.productId(), change.price());
    mapper.countAtLeast(threshold);
}
```

This snippet assumes an input type `PriceChange` containing an ID and a price. If each query actually reaches the executor, updates may be flushed one command at a time instead of forming large groups.

```text
Update A -> Query -> Flush A
Update B -> Query -> Flush B
Update C -> Query -> Flush C
```

Selecting BATCH is not enough to achieve gains if the call flow constantly introduces early flush points.

An alternative organization, if consistent with business logic, is:

```text
Accumulate a chunk of writes
    -> Explicit flush
    -> Inspect BatchResult
    -> Run verification queries needed for the chunk
    -> Continue to next chunk
```

Or prepare required read data prior to the write phase. However, do not alter read/write order if doing so changes business decisions or creates a race condition. Critical current-state checks must be protected by SQL predicates, locks, or appropriate constraints; an early pre-check alone does not replace those guarantees.

## 7. Not Every SELECT Call Forces a Flush

The pre-query flush mechanism sits in `BatchExecutor`'s execution path. A query answered from cache before reaching it may not trigger the flush path the caller expects.

A notable case is reading and writing across two namespaces with separate second-level caches. A write command may invalidate the write namespace's cache while the other namespace's query still holds a stale cached result. In that situation, the query neither sees pending changes nor triggers a pre-query flush like a real JDBC query would.

Do not use the rule "calling SELECT guarantees the batch has run" as an application contract. When you need the batch executed, call `flushStatements()` explicitly.

Also remember: flushing does not automatically invalidate every cache that might relate to the same table. After flushing, a query from another cache still needs an appropriate consistency policy. Clearing the local cache does not solve every second-level cache, snapshot, or replica lag.

## 8. SQL Structure and Flushes Together Determine Group Count

`BatchExecutor` typically continues the current group when the mapped statement and generated SQL string match in contiguous order. A flush closes the currently accumulating portion.

```text
A, A, A, flush, A, A
    -> Group before flush
    -> New group after flush
```

Even when the SQL after flush is identical to before, it begins a new accumulation.

If a different mapped statement B is interleaved:

```text
A, A, B, A
```

this can also create separate groups in order. These two causes differ:

| Cause of group splitting | Example |
| --- | --- |
| Change in mapped statement or SQL | Dynamic update branches with different projections/placeholders |
| Flush cutting the accumulation phase | Interleaved JDBC query or explicit flush |

When optimizing, measure both. Keeping SQL templates identical while still issuing a SELECT after every update may fail to reach the intended batch size.

## 9. Generated Keys: Flush Before Using the Value as a Read Parameter

With batch inserts using generated keys, the key may only be populated after batch execution. A subtle bug is:

```java
insertMapper.insert(row);
Product product = readMapper.findById(row.getId());
```

This snippet illustrates an insert mapper configured for auto-generated keys and a `row` object receiving the key. Java evaluates `row.getId()` before calling `findById`. If the key is still null because no flush occurred, the query receives a null argument.

Even though the actual query might subsequently flush the batch, it does not retroactively update the Java argument already evaluated before the call.

Separate the timing:

```java
insertMapper.insert(row);
session.flushStatements();
Long generatedId = row.getId();
Product product = readMapper.findById(generatedId);
```

This example must be applied with a real mapper/data type whose generated keys are properly supported by the driver. Flushing allows the key to be processed by that mechanism, but it does not mean the record is committed.

## 10. An Update Error Can Surface on a SELECT Line

If a pending update violates a constraint, an interleaved query can trigger a flush and throw an error right before the SELECT actually runs.

The stack trace may point the reader to the SELECT method, yet the failing statement is a previously accumulated write statement.

When diagnosing:

1. Determine whether the query triggered a flush.
2. Read the JDBC cause and the failing batch group details.
3. Cross-reference the write mapped statement/SQL and that group's parameters.
4. Do not fix SELECT syntax if the real error belongs to a pending update.

A batch error can occur after some commands have executed. With auto-commit false and transactional resources, rollback can undo uncommitted changes together. Do not blindly re-run just the supposedly failing statement without determining the state of the whole unit of work.

## 11. Rollback Differs from Flushing Pending Commands

Suppose:

```text
Chunk A already flushed
Chunk B still pending
Business error occurs
Rollback
```

Rollback must address two parts:

- Changes from A already in the database but uncommitted: undone via transaction.
- Unexecuted commands in B: discard pending work; no need to run them only to undo them.

Do not call flush inside an error handler thinking "everything must be sent before rolling back". That can execute unwanted extra work and trigger new errors.

Closing the session is not a way to request saving a batch either. With a raw session, commit or roll back per the business decision and close resources in a clear scope; do not rely on `close()` to confirm data automatically.

## 12. Choose Flush Cadence and Commit Cadence Separately

| Cadence | Purpose |
| --- | --- |
| Flush | Controls pending memory/queue, error timing, and result collection points |
| Commit | Defines the atomically confirmed unit of data |

You can flush every 500 commands and commit at the end. You can also commit per chunk if business rules allow partial completion. Do not swap these two models simply because both use the word "chunk".

Flushing frees executor accumulation state, but a long transaction can still hold connections, locks, or server resources. If the goal is reducing transaction cost, changing flush counts alone may not suffice.

If implicit queries flush between counts, an application variable named `pendingCount` may no longer reflect the actual number of pending commands. Organizing clear write/read phases and flush points keeps tracking metrics meaningful.

## 13. In MyBatis-Spring

A template configured with BATCH still requires a session/transaction scope wrapping mapper calls to accumulate as intended. If the session finishes after each call, early flushes may happen according to the integration component's lifecycle.

To retrieve flush results via a managed mapper, you can use:

```java
@org.apache.ibatis.annotations.Flush
java.util.List<org.apache.ibatis.executor.BatchResult> flush();
```

This method serves as an explicit flush point; the service still manages transactions per Spring configuration. Do not open another raw session just to flush, because that session does not hold the original session's pending batch.

Other queries in the service, including helper code or association mappings, can affect execution order. When tuning batches, observe the actual mapper call flow rather than looking only at the main update loop.

## 14. Testing Execution Timing

Design cases covering:

| Scenario | What to verify |
| --- | --- |
| Multiple updates then flush | Batch executes at the controlled point |
| Update then JDBC query | Pending work executes before the query |
| Update then cached query | Do not rely on that query as a flush guarantee |
| Flush then query then empty flush | Old commands are not re-executed |
| Failing update then SELECT | Identify the flush error as belonging to the write statement |
| One chunk flushed, next chunk fails | Entire uncommitted portion rolls back per contract |
| Generated-key insert | Retrieve key after the appropriate flush point before binding into query |
| Multiple flushes before commit | Writes remain invisible to independent transactions per isolation level until commit |

Observe `addBatch`, `executeBatch`, executed SQL, and transaction boundaries using proper JDBC instrumentation. Do not infer batch execution counts solely from mapper call counts or "flush" log lines.

To evaluate performance, compare identical SQL, data volumes, and commit policies. If one version adds a SELECT after every update, that is a significant execution-flow difference to record in the measurement.

## 15. Keep Flush Points Intentional

Use explicit flushes when batch results are needed or when controlling when commands are sent. Limit unnecessary interleaved queries while preserving the order required for business correctness. After flushing, handle row counts and errors before deciding whether to continue or roll back.

Separating executor pending state, executed-but-uncommitted state, and committed state explains re-read data, exception timing, and performance accurately in a MyBatis BATCH flow.