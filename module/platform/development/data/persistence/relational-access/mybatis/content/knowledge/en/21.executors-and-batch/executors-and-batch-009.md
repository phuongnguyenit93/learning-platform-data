# Choosing Batch Size Based on Memory and Driver Limits

Batch size determines how many write operations accumulate before flushing. Larger batches can reduce repeated execution overhead, yet they also retain more parameters, statements, and driver buffers. A number suitable for small rows may not work well with long strings or binary payloads.

The reliable approach is to identify practical limits, measure on representative data, and keep flush size separate from transaction size. There is no single universally optimal batch size across all MyBatis applications, drivers, and databases.

## 1. "Batch Size" Can Refer to Four Different Things

| Concept | Example | What it governs |
| --- | --- | --- |
| Commands before flush | 500 mapper update calls | Pending work at executor/JDBC |
| Commands in one transaction | 10,000 updates then commit | Rollback scope and transaction duration |
| Rows in one multi-row SQL | One insert with 500 value tuples | SQL length and parameter count of that statement |
| Read fetch size | Hint for retrieving rows in chunks | How the driver reads results, not write batching |

You can flush every 500 commands while committing only after 10,000 commands. That does not create 20 transactions; it remains one transaction if there are no intermediate commits.

Before defining a property named `batchSize`, specify what it limits. Otherwise, a change meant only to cut memory might unintentionally alter the business's "all-or-nothing" requirement.

## 2. Batch Memory Is Not Just the Input Object Count

In `ExecutorType.BATCH`, MyBatis retains metadata on statement groups and parameter objects needed for execution/results. The driver may hold additional bound values or buffers representing payloads.

An estimation model:

```text
Pending memory
    ≈ Command count × retained parameter cost per command
      + Command count × driver buffer cost per command
      + SQL group count × statement cost
      + management structure overhead
```

This model guides measurement, not an exact formula for every JVM/driver. References can point to data already held by the caller, so avoid double-counting the same object graph when estimating incremental memory.

Frequently overlooked cost sources:

- Parameter objects referencing a graph larger than the fields actually written.
- Long strings, byte arrays, or driver-encoded representations.
- Many dynamic SQL shapes creating multiple statements/groups.
- An input source already holding the entire dataset in a list.
- Task queues and multiple workers accumulating batches simultaneously.

Flushing releases executor accumulation, but it does not free a large list to which calling code still holds a reference.

## 3. Equal Row Counts Do Not Guarantee Equal Memory Footprint

A batch of 500 rows containing only codes and quantities differs greatly from 500 rows with long descriptions or attachments.

Purely illustrative estimation example:

```text
Average incremental overhead ~ 2 KiB/command
500 commands -> ~ 1,000 KiB, before other overheads
8 similar workers -> ~ 8,000 KiB for that portion
```

If some rows are many times larger than average, the mean no longer protects peak memory well. Examine size distributions and the largest expected rows.

`String.length()` does not equal bytes transmitted to the database or exact heap size. String representation, encoding, driver, and JVM all affect it. Binary data, LOBs, or wide fields may need a dedicated policy.

Therefore, a dual limit is often easier to control: maximum command count and maximum estimated pending byte size. Estimates still need calibration through real measurement.

## 4. Single-Statement Parameter Limits Differ from JDBC Batch Limits

Suppose an update has four placeholders:

```sql
UPDATE product
SET display_name = ?, unit_price = ?, status = ?
WHERE id = ?
```

Adding 1,000 parameter sets to a JDBC batch does not automatically turn the SQL template into a statement with 4,000 placeholders. The template stays four positions with many parameter sets.

Conversely, building a multi-row insert of 1,000 rows with four values each can yield a SQL statement with 4,000 placeholders.

| Form | Limits to evaluate |
| --- | --- |
| JDBC batch with prepared statement | Parameter set count, driver buffers, how batches execute/rewrite |
| Single multi-row SQL | Total placeholders, SQL length, and statement/request payload size |
| Driver batch rewrite | Limits can shift based on how the driver combines execution |

Because a driver may rewrite or split batches, verify which mechanism is actually enabled. Do not apply "parameter limit divided by column count" to every JDBC batch if the driver does not build a multi-row SQL statement that way.

Do not rely on placeholder counts alone either. A batch with few placeholders but huge per-value payloads can still hit packet, buffer, or execution-time limits.

## 5. Limits to Confirm in the Real Environment

| Area | What to verify |
| --- | --- |
| JDBC driver | Batch support, buffering, rewrites, and update counts |
| Database | Statement/parameter/request limits, payload sizes, and processing time |
| Generated keys | Key return support, key ordering/mapping, and batch limits |
| JVM | Available heap, allocation rate, GC, and caller-retained data |
| Transaction | Lock hold time, transaction log/undo, and rollback cost |
| Connection pool | Number of workers holding connections and wait times |

Specific numeric limits depend on the DBMS, version, and configuration. Consult documentation for your project's actual dependencies/driver, then verify with tests using production-like data.

A lightweight in-memory test database helps verify logic, but it does not prove that a batch size suits the production driver.

## 6. Start Measuring with Multiple Candidate Sizes

You can test several candidate levels such as 100, 250, 500, and 1,000 to survey behavior; these are illustrative probe points, not a recommendation that the largest or 500 is always best.

Hold these factors constant when comparing:

1. Identical data volume and size distribution.
2. Identical SQL, indexes, and constraints.
3. Identical commit/rollback policy.
4. Identical worker count and connection pool.
5. Identical key driver/configuration settings.
6. A measurement setup with proper warm-up and enough repetitions to observe variance.

A results table to populate from measurements:

| Commands/flush | Batch payload size | Total duration | Flush latency | Peak heap/GC | Errors/lock waits |
| --- | --- | --- | --- | --- | --- |
| 100 | Per real data | Measure | Measure | Measure | Measure |
| 250 | Per real data | Measure | Measure | Measure | Measure |
| 500 | Per real data | Measure | Measure | Measure | Measure |
| 1000 | Per real data | Measure | Measure | Measure | Measure |

If increasing size yields minimal gains while noticeably raising latency, memory, or rollback cost, stop pushing the batch larger. Choose an operating region with safety headroom based on measurements, not merely the single point with peak throughput in a short run.

## 7. Pattern Bounding Both Command Count and Estimated Size

Example using Java 17. Input object:

```java
package example.model;

import java.util.Objects;

public record DescriptionChange(long productId, String description) {
    public DescriptionChange {
        Objects.requireNonNull(description, "description is required");
    }
}
```

Mapper:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface ProductBatchMapper {

    @Update("UPDATE product SET description = #{description} WHERE id = #{id}")
    void updateDescription(
            @Param("id") long id,
            @Param("description") String description);
}
```

The service accepts an estimator function from the application rather than claiming a universal exact byte formula for every driver:

```java
package example.service;

import example.model.DescriptionChange;
import example.persistence.ProductBatchMapper;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import java.util.function.ToLongFunction;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class BatchDescriptionWriter {
    private final SqlSessionFactory factory;
    private final int maxRows;
    private final long maxEstimatedBytes;
    private final ToLongFunction<DescriptionChange> estimateBytes;

    public BatchDescriptionWriter(
            SqlSessionFactory factory,
            int maxRows,
            long maxEstimatedBytes,
            ToLongFunction<DescriptionChange> estimateBytes) {
        if (maxRows <= 0 || maxEstimatedBytes <= 0) {
            throw new IllegalArgumentException("Batch limits must be positive");
        }
        this.factory = Objects.requireNonNull(factory);
        this.maxRows = maxRows;
        this.maxEstimatedBytes = maxEstimatedBytes;
        this.estimateBytes = Objects.requireNonNull(estimateBytes);
    }

    public void write(Iterable<DescriptionChange> changes) {
        try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
            try {
                ProductBatchMapper mapper =
                        session.getMapper(ProductBatchMapper.class);
                int pendingRows = 0;
                long pendingBytes = 0;

                for (DescriptionChange change : changes) {
                    long itemBytes = estimateBytes.applyAsLong(change);
                    if (itemBytes <= 0 || itemBytes > maxEstimatedBytes) {
                        throw new IllegalArgumentException(
                                "Item requires a separate size policy");
                    }

                    boolean rowLimitReached = pendingRows == maxRows;
                    boolean byteLimitReached =
                            itemBytes > maxEstimatedBytes - pendingBytes;
                    if (pendingRows > 0 && (rowLimitReached || byteLimitReached)) {
                        checkExecution(session.flushStatements());
                        pendingRows = 0;
                        pendingBytes = 0;
                    }

                    mapper.updateDescription(
                            change.productId(), change.description());
                    pendingRows++;
                    pendingBytes += itemBytes;
                }

                if (pendingRows > 0) {
                    checkExecution(session.flushStatements());
                }
                session.commit();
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

    private static void checkExecution(List<BatchResult> results) {
        for (BatchResult result : results) {
            for (int count : result.getUpdateCounts()) {
                if (count < 0 && count != Statement.SUCCESS_NO_INFO) {
                    throw new IllegalStateException("Batch execution failed");
                }
            }
        }
    }
}
```

This example assumes a JDBC transaction and a table supporting transactions. The estimator must be calibrated with real data and measurements; the byte limit here is neither a true heap meter nor a guarantee against exceeding driver limits.

The illustrative policy rejects any single item exceeding the limit on its own. Another application might route it through a dedicated path. Never silently pretend an oversized item fits a chunk just because the row count limit has not been reached.

`checkExecution` checks execution status, accepts `SUCCESS_NO_INFO`, and does not require each update to affect exactly one row. If business rules require that, add a row-count verification policy including how to handle cases where the driver does not supply exact counts.

## 8. Why Using Iterable Alone Does Not Guarantee Low Memory

`Iterable` in the example permits streaming from a source, yet callers can still pass a list holding all data in memory. In that case, flushing does not free the caller's list.

Examine the whole pipeline:

```text
Data source
    -> Parse/transform
    -> Intermediate queue or list
    -> Batch parameter objects
    -> Driver buffer
```

An unbounded queue between producer and writer can consume more memory than the batch itself. When using resource-backed sources like files or cursors, closing scopes for the source must also be clear.

Reading a cursor while writing batches on the same connection also depends on driver streaming limits and flush/query ordering. Do not swap a source to a cursor just to eliminate a list while overlooking resource lifecycles and interleaved execution constraints.

## 9. Worker Count Changes the Total Budget

A batch that fits comfortably in memory with one worker may not fit with many workers.

```text
Application-wide pending budget
    ≈ Sum of pending work across all workers
      + retained source data / queues / results
```

Beyond heap, multiple workers contend for connections, locks, and database resources. Increasing both batch size and worker count simultaneously makes it hard to pinpoint the cause when the system slows down or fails.

Vary one dimension at a time during benchmarks while observing throughput alongside latency, pool wait time, GC, and lock waits. Higher concurrency does not automatically increase throughput once the database is saturated.

Each worker must own its own raw session; never allow multiple threads to append commands to the same BATCH session.

## 10. Dynamic SQL Groups Also Consume Resources

For the same 500 mapper calls, a workload with one SQL template and another with many dynamic update branches can hold very different numbers of statement groups.

`BatchExecutor` normally continues the current group when mapped statement and SQL match contiguously. Structural changes or interleaved queries can split/flush batches early.

When measuring, record actual executed group sizes, not just input counters. A setting `batchSize = 500` does not guarantee the driver receives 500-command groups if a SELECT executes after every update in the loop.

You can group identically shaped items if business rules permit, but do not reorder commands without evaluating constraints and concurrency effects.

## 11. Smaller Flushes Do Not Automatically Eliminate All Transaction Costs

Suppose you process 100,000 commands, flushing every 200 while committing only at the end. Pending state in the executor is bounded, yet the transaction can remain huge.

The database may still retain:

- Locks or concurrency-control metadata.
- Undo/transaction logs and needed row versions.
- A connection bound to the open transaction.
- Cost to roll back all uncommitted work if a late failure occurs.

If you want to commit per chunk, confirm that business rules allow partial completion. If all data must be published together at once, consider a staging design with an appropriate activation step rather than silently changing the contract to partial commits.

Batch size, transaction size, and data publication strategy should be chosen together without conflating them.

## 12. Adjusting When Hitting Limits or Errors

Classify the error before shrinking the batch:

| Error/symptom | Evaluation direction |
| --- | --- |
| Memory or buffer grows with size | Shrink pending queue; inspect source/queues and large items |
| Request/statement exceeds limit | Inspect driver rewrite behavior and real SQL/payload size |
| Timeout on large flush | Measure SQL, server load, locks, and execution duration |
| Constraint violation on a record | Fix data/rules; shrinking the chunk does not make an invalid record valid |
| Deadlock | Review update ordering, transaction length, and retry policy |
| Indeterminate commit outcome | Reconcile/idempotency; do not merely split smaller and blindly rerun |

An automatic batch-shrinking mechanism after errors needs to know whether the error is retryable and the current transaction state. Do not rerun data on a failed transaction or assume no commands executed.

With auto-commit false and transactional resources, rolling back the entire uncommitted attempt gives a clean boundary for retries. If partial commits already happened, checkpoints and processing identifiers are required to avoid reapplying earlier chunks.

## 13. Testing Size Boundaries

A test suite should include:

1. Empty source, single item, and exact command-count limit.
2. Remainder after the last full chunk.
3. Hitting the byte-size limit before the command-count limit.
4. A single item exceeding the estimated limit.
5. Data with heavily skewed item sizes relative to the mean.
6. Error in a later chunk after several chunks flushed without committing.
7. Driver returning non-exact per-row update counts.
8. Multiple workers at expected concurrency levels.

Beyond verifying flush counts, confirm final database state and rollback. If the system uses generated keys, test key retrieval/mapping at realistic batch sizes as well.

Measure peak heap and GC on representative volumes rather than merely checking whether `OutOfMemoryError` was avoided in one run. Leave headroom for data fluctuations and other application workloads.

## 14. Process for Choosing Operational Values

Define transaction boundaries and oversized-item policies first. Then benchmark multiple sizes within driver limits using representative data and concurrency. Choose an operating region with suitable throughput, stable latency/GC, and safety headroom, and keep monitoring as workloads evolve.

A good batch size is a limit backed by evidence from the running system. Command-count limits keep queues manageable; payload-size limits handle uneven data; transaction boundaries preserve business contracts. All three must be designed together so batching is both efficient and recoverable on failure.