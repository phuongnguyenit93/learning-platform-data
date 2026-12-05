# Commit Interval and Checkpoints

## 1. The problem: processing fast while staying recoverable after failures

In the **JobRepository** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we need to process large data workloads using chunk-oriented steps, multi-threaded steps, parallel steps, or partitioning while still maintaining correctness, thread safety, retry/restart capability, and real-world resource control.

Suppose a job imports 2 million transactions. If the application writes and commits one row at a time, transaction overhead can be very high. If all 2 million rows are bundled into a single transaction, lock duration, memory usage, and the amount of work rolled back on error can become unacceptable. Spring Batch balances this trade-off with **commit interval** and **checkpoints**:

- **Commit interval** defines the cadence at which a chunk-oriented step groups and processes a batch of items before committing a transaction.
- **Checkpoint** is recovery state persisted via `ItemStream` and `ExecutionContext`, allowing a step to know how far it progressed after a failure.
- **JobRepository** stores metadata such as `JobExecution`, `StepExecution`, counters, and execution context so subsequent runs recognize completed work or work that still needs to be executed.

After this lesson, you will be able to:

1. Distinguish `chunkSize`/commit interval from items written and commit counts observed in metadata.
2. Describe when `ItemStream.open/update/close` are invoked and how `ExecutionContext` is persisted.
3. Explain what happens if the JVM crashes before commit, after commit, or between writing data and saving metadata.
4. Design restartable readers/writers using stable checkpoints and safe duplicate-write handling.
5. Configure a Spring Batch 5.x chunk step, read counters from `JobRepository`, and choose a commit interval using benchmarks.
6. Identify differences when running multi-threaded steps, partitioning, or remote chunking.

> **Remember:** The commit interval determines the **transaction boundary of a chunk**; the checkpoint determines the **state a step can restore**. The two mechanisms are closely linked but not synonymous. Even a successfully persisted checkpoint **does not by itself prove** that every external side effect outside the transaction happened exactly once.

## 2. Chunk-oriented processing and the commit interval

### 2.1. What happens with `chunk(100, transactionManager)`?

In Spring Batch 5.x, the configuration:

```java
new StepBuilder("importStep", jobRepository)
    .<InputRow, OutputRow>chunk(100, transactionManager)
    .reader(reader)
    .processor(processor)
    .writer(writer)
    .build();
```

sets a **commit interval of 100**. In the simple model, the framework starts a transaction, reads items, invokes the processor, passes the resulting chunk to the writer, updates related state, and commits. This cycle repeats until the reader exhausts its data.

```mermaid
flowchart LR
    S(["Begin transaction"]) --> R["read() repeatedly"]
    R --> P["process() if present"]
    P --> W["writer.write(chunk)"]
    W --> C["ItemStream.update(context)"]
    C --> JR["JobRepository updates metadata"]
    JR --> T["Commit transaction"]
    T --> N{"More items?"}
    N -->|"Yes"| S
    N -->|"No"| E(["Complete step"])
```

This is a **conceptual model for the normal path**, not an absolute invocation order for every listener, reader, and fault-tolerance mechanism. In practice there is also handling for `read() == null`, retries, skips, rollbacks, stream synchronization, and transaction callbacks. In particular, `ItemStream.update()` runs **before commit**, so the checkpoint can be persisted alongside the corresponding transaction.

### 2.2. Commit interval is not the guaranteed number of items the writer writes

Suppose a step reads 100 items, and the processor returns `null` for 15 items that are excluded from processing:

```text
Reader reads                 : 100 items
Processor keeps              :  85 items
Processor filters (null)     :  15 items
Writer receives              :  85 items
One chunk cycle              : up to 100 normal reads
```

Therefore, **`readCount` and `writeCount` can differ** even when the step completes successfully. When retries, skips, or rollbacks occur, the actual number of `read()`/`write()` calls can also exceed the final recorded counts.

Key distinctions:

| Term | Meaning | Do not infer |
| --- | --- | --- |
| **Commit interval** | Threshold number of items read/processed in a normal chunk before commit | That exact number of records was committed into the target table |
| **Chunk** | Group of items processed within a transaction boundary | That one chunk equals one partition |
| **`readCount`** | Number of items recorded as successfully read | Total reader invocations including rollbacks/retries |
| **`writeCount`** | Number of items recorded as written | Unique DB rows if the writer performs upserts/filtering/side effects |
| **`commitCount`** | Number of transaction commits recorded by StepExecution | Always equal to `ceil(readCount / chunkSize)` |
| **Checkpoint** | State used to resume on restart | That business transactions completed in all external systems |

**The final chunk** can contain fewer items than the commit interval. Also, the end-of-data read cycle, skips/retries, or other management transactions can make `commitCount` differ from ideal division; therefore, read actual counts from `StepExecution` instead of assuming a rigid formula.

### 2.3. Multiple commits example

For a step reading 250 valid items with no skips/filters and `chunkSize=100`:

| Cycle | Illustrative item range | Items written | Outcome |
| --- | --- | ---: | --- |
| Chunk A | 1–100 | 100 | Committed successfully |
| Chunk B | 101–200 | 100 | Committed successfully |
| Chunk C | 201–250 | 50 | Final commit at end of input |

From a business perspective, committed data from A and B **does not automatically roll back** if C fails. On restart, the goal is to resume from the saved state after the successful chunks without rewriting A/B.

## 3. What does JobRepository store?

A batch job has these metadata objects:

| Object | Role | Related table in default JDBC schema |
| --- | --- | --- |
| `JobInstance` | Identifies a logical run by job name and identifying job parameters | `BATCH_JOB_INSTANCE` |
| `JobExecution` | One execution/restart attempt of a JobInstance | `BATCH_JOB_EXECUTION` |
| Job `ExecutionContext` | Shared execution state when needed | `BATCH_JOB_EXECUTION_CONTEXT` |
| `StepExecution` | Status, counters, timestamps, commits/rollbacks, errors for one step execution | `BATCH_STEP_EXECUTION` |
| Step `ExecutionContext` | Checkpoint/late-binding state tied to a step execution | `BATCH_STEP_EXECUTION_CONTEXT` |

`JobRepository` is the API Spring Batch uses to store and retrieve this metadata. A `StepExecution` reporting `COMPLETED` is a technical processing status; to confirm business data completeness, you must still reconcile against business keys or target results.

### Distinguishing JobExecutionContext and StepExecutionContext

**Step context** is the natural place to store reader/writer checkpoints for a step or partition. For example:

```text
StepExecution: importOrders:partition2
ExecutionContext:
  fromId = 500001
  toId = 750000
  orderReader.read.count = 1200
  ...other state managed by ItemStream...
```

The keys above are illustrative; **actual checkpoint key names depend on the implementation and the reader/writer `name`**. Do not write code that relies on an internal key of `JdbcCursorItemReader` without an explicit contract.

**Job context** suits data shared across steps, such as a watermark or manifest path established by a preparation step. Do not place per-partition reader state into a shared key in the job context: it is prone to overwrites and race conditions.

### When is metadata persisted?

For a chunk step, `StepExecution` and `ExecutionContext` are updated periodically **before chunk commit** according to the framework's lifecycle. At step completion, the final status and metadata are also written. This explains why checkpoints generally reflect **the most recent successful commit boundary**, rather than the position of an item that was just read in an uncommitted transaction.

> **Important condition:** If JobRepository and the business database share **the same appropriate transaction**, saving the checkpoint and writing business data can be bound atomically within that scope. If **two separate transaction managers or two independent databases** are used, do not assume these two commits are atomic. A failure window between the two commits can cause checkpoint/data divergence, requiring idempotency or a suitable distributed transaction mechanism.

## 4. ItemStream lifecycle: open, update, and close

Basic `ItemReader` and `ItemWriter` interfaces are only responsible for reading/writing. Stateful components should also implement `ItemStream`:

```java
public interface ItemStream {
    void open(ExecutionContext executionContext);
    void update(ExecutionContext executionContext);
    void close();
}
```

Meaning:

- **`open(context)`:** initializes resources and restores state from the saved context if restarting.
- **`update(context)`:** writes current state into the context **before commit**, allowing the framework to persist the corresponding checkpoint.
- **`close()`:** releases cursors, streams/file handles, or other resources on completion.

```mermaid
sequenceDiagram
    participant S as Chunk Step
    participant R as ItemStreamReader
    participant W as ItemStreamWriter
    participant JR as JobRepository
    participant DB as Target Database
    S->>R: open(restored context)
    S->>W: open(restored context)
    loop Chunks
        S->>S: begin transaction
        S->>R: read() up to chunk threshold
        S->>W: write(chunk)
        W->>DB: update data
        S->>R: update(step context)
        S->>W: update(step context)
        S->>JR: update context and StepExecution
        S->>S: commit transaction
    end
    S->>R: close()
    S->>W: close()
```

In the diagram, transaction management is simplified for clarity. **`update()` does not necessarily issue SQL to JobRepository itself**; it places state into `ExecutionContext`, and the framework/repository handles persistence. The framework also manages lifecycle ordering, listeners, synchronization, and updates depending on the implementation.

### Example of an application-defined checkpoint state

Suppose you write an `ItemStream` that manages the row position of a seekable source:

```java
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStream;

final class PositionCheckpoint implements ItemStream {
    private static final String KEY = "feedReader.lastCommittedPosition";
    private long position;

    @Override
    public void open(ExecutionContext context) {
        position = context.containsKey(KEY)
            ? context.getLong(KEY) : 0L;
        // Actual reader must seek to position in a stable source.
    }

    void setPosition(long processedPosition) {
        position = processedPosition;
    }

    @Override
    public void update(ExecutionContext context) {
        context.putLong(KEY, position);
    }

    @Override
    public void close() {
        // Close corresponding stream / cursor if this class owns the resource.
    }
}
```

This is an **illustration of the checkpoint contract**, not a complete `ItemReader`. To use it in a real step, connect it to a seekable reader, handle rollbacks properly, and register the `ItemStream` with the step (or implement `ItemStreamReader` directly). **Do not permanently advance `position` merely because `read()` was called if the operation can still roll back**; state must align with committed checkpoints and be recoverable after errors.

### Why declare the bean with the right return type?

When creating a `@StepScope` stateful writer such as `FlatFileItemWriter`, return a type that exposes `ItemStream`:

```java
@Bean
@StepScope
FlatFileItemWriter<Invoice> partitionFileWriter(
        @Value("#{stepExecutionContext['outputFile']}") String outputFile) {
    return new FlatFileItemWriterBuilder<Invoice>()
        .name("partitionFileWriter")
        .resource(new FileSystemResource(outputFile))
        .lineAggregator(item -> item.id() + "," + item.amount())
        .saveState(true)
        .build();
}
```

If you only expose `ItemWriter<Invoice>`, the scoped proxy or wrapper might not be recognized by the framework as an `ItemStream` for `open/update/close` callbacks. For decorators wrapping a stateful delegate, implement/delegate the full lifecycle and register the stream appropriately.

## 5. Failure at commit boundaries: what gets re-executed?

Suppose the chunk size is 100, 2 chunks (200 items) have committed successfully, and chunk 3 is in progress:

| Failure point | Business data in same DB transaction | Checkpoint in same transaction | What can happen on restart |
| --- | --- | --- | --- |
| Before writer writes chunk 3 | Chunk 3 uncommitted | Still at marker after chunk 2 | Re-read/re-process uncommitted portion |
| Writer writing chunk 3, transaction rolls back | Writes in transaction rolled back | Still at marker after chunk 2 | Chunk 3 is retried/re-run |
| `ItemStream.update()` ran but transaction not committed | Chunk 3 writes uncommitted if rolled back | Metadata updates in transaction also roll back if in same transaction | Restores last committed checkpoint |
| Chunk 3 commits successfully | Chunk 3 data durable in DB scope | New checkpoint if in same transaction | Resumes after chunk 3 on restart |
| Target DB commits, but metadata repository in another transaction did not commit | Data may already exist | Checkpoint may still be old | **Risk of reprocessing chunk 3**; needs idempotent writes |
| HTTP POST succeeded then JDBC rolled back | HTTP side effect **does not auto-rollback** | JDBC/metadata may remain at old checkpoint | POST may be called again on retry/restart |

**Crucial distinction:** Failing right after `ItemWriter.write()` does not mean chunk data has committed. With a JDBC writer and proper transactions, SQL statements may have executed yet remain **not durable** until commit. Conversely, writing files, sending messages, or making HTTP calls can produce side effects before the Spring Batch transaction finishes.

### Two distinct operational questions

1. **Where does JobRepository say we committed up to?** Inspect `ExecutionContext`, `StepExecution`, and counts.
2. **What does the target data actually contain?** Reconcile by business keys, watermarks, unique constraints, and committed transactions.

Only when both sources of truth align can you rely blindly on the restart plan. When one is out of sync with the other, you need a reconciliation strategy rather than merely increasing the retry count.

## 6. Spring Batch 5.x Java example: commit interval 100 and a checkpointed reader

This sample configuration reads the `source_order` table, transforms amounts, and writes to `normalized_order`. The code uses Java 17 and Spring Batch 5.x; JobRepository, transaction manager, and datasource are already configured in the application.

**Data assumptions:** `source_order(id, amount)` has a unique `id` and a stable input set for a given `JobInstance`; `normalized_order(order_id, normalized_amount)` has a unique key on `order_id`. A simple `INSERT` is used for clarity, whereas production should choose a business-appropriate upsert/idempotent policy.

```java
import java.math.BigDecimal;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class OrderCheckpointJobConfiguration {
    record OrderRow(long id, BigDecimal amount) {}
    record NormalizedOrder(long id, BigDecimal amount) {}

    @Bean
    @StepScope
    JdbcCursorItemReader<OrderRow> orderReader(
            DataSource dataSource,
            @Value("#{jobParameters['maxOrderId']}") Long maxOrderId) {

        return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("orderReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, amount
                FROM source_order
                WHERE id <= ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> ps.setLong(1, maxOrderId))
            .rowMapper((rs, rowNum) ->
                new OrderRow(
                    rs.getLong("id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
    }

    @Bean
    ItemProcessor<OrderRow, NormalizedOrder> orderProcessor() {
        return item -> new NormalizedOrder(
            item.id(),
            item.amount().setScale(
                2, java.math.RoundingMode.HALF_UP));
    }

    @Bean
    JdbcBatchItemWriter<NormalizedOrder> orderWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<NormalizedOrder>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_order
                  (order_id, normalized_amount)
                VALUES (:id, :amount)
                """)
            .itemSqlParameterSourceProvider(item ->
                new MapSqlParameterSource()
                    .addValue("id", item.id())
                    .addValue("amount", item.amount()))
            .build();
    }

    @Bean
    Step normalizeOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<OrderRow> orderReader,
            ItemProcessor<OrderRow, NormalizedOrder> orderProcessor,
            JdbcBatchItemWriter<NormalizedOrder> orderWriter) {

        return new StepBuilder("normalizeOrdersStep", jobRepository)
            .<OrderRow, NormalizedOrder>chunk(100, transactionManager)
            .reader(orderReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .build();
    }

    @Bean
    Job normalizeOrdersJob(
            JobRepository jobRepository,
            Step normalizeOrdersStep) {
        return new JobBuilder("normalizeOrdersJob", jobRepository)
            .start(normalizeOrdersStep)
            .build();
    }
}
```

Explanation:

1. **`chunk(100, transactionManager)`** sets a commit interval of 100. For normal error-free chunks, one transaction covers reading/processing the chunk, writing, and committing.
2. **`name("orderReader")`** provides a stable namespace for reader state; **`saveState(true)`** enables persisting state supported by the reader.
3. **`@StepScope`** enables late binding of `maxOrderId` from an identifying job parameter; **when restarting the same JobInstance, reuse the matching identifying parameter**.
4. **`ORDER BY id`** enforces deterministic read ordering, which is necessary for positional checkpoints. Deterministic ordering alone **is not enough** if the source dataset can change between runs.
5. **`JdbcBatchItemWriter`** uses the underlying `DataSource` and transaction. If the writer and JobRepository do not share the same transaction boundary, checkpoint drift must be accounted for.
6. A unique constraint on `normalized_order.order_id` can **detect** replay, but `INSERT` will fail with a duplicate-key error; for smoother retry/restart behavior, adopt a business-appropriate `UPSERT` strategy rather than silently ignoring changed data.

This is a core configuration example without datasource setup, schema SQL, job parameter creation, migrations, or failover tests. You must verify the actual repository/transaction manager configuration before treating the job as restart-safe.

### A fault-tolerant chunk example

When business rules allow retrying transient JDBC errors, you can add retry configuration appropriate for the driver:

```java
return new StepBuilder("normalizeOrdersStep", jobRepository)
    .<OrderRow, NormalizedOrder>chunk(100, transactionManager)
    .reader(orderReader)
    .processor(orderProcessor)
    .writer(orderWriter)
    .faultTolerant()
    .retry(org.springframework.dao.DeadlockLoserDataAccessException.class)
    .retryLimit(3)
    .build();
```

This is only **an example selecting one error category**. Before deploying to production, verify actual JDBC exception types, database behavior, rollback boundaries, backoff, and safety of all side effects. Never retry all `Exception` types or treat every unique-constraint violation as a transient error.

## 7. Choosing a commit interval: throughput, locking, and rollback cost

If one million items are read and written successfully without skips, filters, or retries and split evenly into chunks, the ideal number of data-bearing chunks is:

\[
N_{\text{chunk}} \approx \left\lceil
\frac{N_{\text{item}}}{C}
\right\rceil ,
\]

where `C` is the commit interval. This is **an estimate for comparison**, not a guaranteed `StepExecution.commitCount` value when the framework encounters EOF, listeners, retries/rollbacks, or other configurations.

| Commit interval | Approx. data chunks for 1M items | Potential benefit | Risk |
| ---: | ---: | --- | --- |
| 1 | 1,000,000 | Tiny rollback scope | Huge commit and metadata overhead |
| 10 | 100,000 | Easy error isolation | Many transactions/round-trips |
| 100 | 10,000 | Common baseline for testing | Need to measure DB locks/latency |
| 500 | 2,000 | Lower commit overhead | Holds more items/buffers, larger replay |
| 2,000 | 500 | Fewer transactions | Memory pressure, long transactions, expensive chunk recovery |

### 7.1. Simple cost model

Suppose:

- `t_i` is the time to read/process one item.
- `t_w(C)` is the total time for the writer to write a chunk of `C` items.
- `t_c` is the commit/metadata overhead per chunk.

An approximate cost model is:

\[
T(C) \approx
\frac{N}{C}\left(Ct_i+t_w(C)+t_c\right).
\]

If `t_c` is high, increasing `C` can reduce repeated overhead. However, if `t_w(C)` grows non-linearly due to lock contention, oversized batch statements, or many items needing retry, a large commit interval can cause total time to **increase**. This formula omits concurrency, GC, and rollbacks; confirm with benchmarks.

### 7.2. Rollback and recovery threshold

With `C = 2,000`, a failure at the end of a chunk can force **a large batch of uncommitted items** to be reprocessed; with `C = 100`, the uncommitted transactional work is smaller. Still, do not claim the maximum reprocessed items is always exactly `C`: fault tolerance, stateful retries, writers with side effects, non-transactional buffers, and source mutations can complicate behavior.

### 7.3. Bigger chunks are not always faster

Metrics to measure:

- `write()` duration, commit duration, transactions per second.
- JDBC batch size, connection waits, lock waits, deadlocks, and WAL/redo I/O.
- Heap memory, GC pauses, and items buffered in a chunk.
- Replay work on exceptions, retry/skip rates.
- Recovery time after restart and data reconciliation feasibility.
- Tail latency if each item calls HTTP or an external system.

**How to choose properly:** test values such as 50, 100, 250, and 500 on a representative data snapshot, run multiple iterations, keep worker count fixed, and verify output correctness. Only after selecting a good chunk size should you tune concurrency.

## 8. Checkpoints during parallel execution

### 8.1. Multi-threaded step: one StepExecution can have multiple chunk threads

When attaching a `TaskExecutor` to **the same chunk step**, multiple threads can invoke the shared reader/writer concurrently. `ExecutionContext` and `ItemStream` components may be updated by overlapping chunks. This introduces challenges around:

- Non-thread-safe readers, unexpected cursor/offset movement.
- Chunks completing and committing **out of read order**.
- Checkpoints potentially not corresponding to a contiguous completed data prefix.
- Writers or listeners holding shared mutable state.

**`@StepScope` does not automatically create a separate reader per chunk thread**, because its scope is per **StepExecution**, not per thread. Even a reader supporting concurrent access requires dedicated restart testing. Merely synchronizing `read()` prevents races but does not guarantee an accurate checkpoint when chunks commit out of order.

### 8.2. Partitioning: one StepExecution and context per partition

With partitioning, the manager splits the data:

```text
Manager StepExecution
    partition0 -> worker StepExecution 0 -> context/reader/checkpoint 0
    partition1 -> worker StepExecution 1 -> context/reader/checkpoint 1
    partition2 -> worker StepExecution 2 -> context/reader/checkpoint 2
    partition3 -> worker StepExecution 3 -> context/reader/checkpoint 3
```

Each partition can use `@StepScope` to instantiate its own reader with `fromId` and `toId`. Chunk commits inside a partition maintain its own checkpoint. When one partition is `FAILED`, `COMPLETED` partitions normally do not rerun under the default policy.

```java
@Bean
@StepScope
JdbcCursorItemReader<OrderRow> partitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcCursorItemReaderBuilder<OrderRow>()
        .name("partitionOrderReader")
        .dataSource(dataSource)
        .sql("""
            SELECT id, amount
            FROM source_order
            WHERE id BETWEEN ? AND ?
            ORDER BY id
            """)
        .preparedStatementSetter(ps -> {
            ps.setLong(1, fromId);
            ps.setLong(2, toId);
        })
        .rowMapper((rs, n) ->
            new OrderRow(rs.getLong("id"),
                         rs.getBigDecimal("amount")))
        .saveState(true)
        .build();
}
```

**Important:** Partition names and data boundaries must remain stable for the same `JobInstance`. If after an error you change `gridSize` so `partition2` shifts from 501–750 to 401–600, the old checkpoint will no longer match. If a worker partition **also enables multi-threaded chunks**, the thread safety and checkpoint challenges from section 8.1 still apply **inside that partition**.

### 8.3. Remote chunking and remote partitioning

| Model | Where are reader/checkpoint located? | What must be ensured |
| --- | --- | --- |
| Single-threaded chunk step | Reader in step, step `ExecutionContext` | Transaction/metadata consistency |
| Multi-threaded step | One `StepExecution` may serve multiple chunk threads | Thread-safe reader/ItemStream, out-of-order commits, tested restarts |
| Local/remote partitioning | Separate reader and `ExecutionContext` per partition | Stable partition identity and boundaries |
| Remote chunking | Manager reads and dispatches chunks; workers process/write | Manager checkpoint, request/response correlation, redelivery/idempotency |

Repository checkpoints **do not replace** durable messaging protocols. With remote chunking, a worker may have already written to the DB before the manager receives the reply; a chunk could be redelivered. With remote partitioning, a worker may still be running when the manager times out; restarts must prevent two workers from writing to the same range concurrently.

## 9. When are reader checkpoints unreliable?

Even with `.saveState(true)` and `ORDER BY id`, a reader can fail to restart accurately if the source data changes:

1. The job reads 300 items and checkpoints.
2. A record with an ID smaller than the current read position is deleted from or inserted into the query set.
3. The job restarts and the reader resumes at the saved **position**.
4. The old position may no longer align with the same set of records as before.

Solutions depending on business needs:

- Use an immutable **input snapshot/manifest** for a JobInstance.
- Fix a **watermark** (max ID, timestamp, or version) in identifying job parameters combined with query predicates.
- For mutable sources, consider **keyset/cursor pagination by verified business key** instead of positional offset, with conditions ensuring no gaps or duplicate processing.
- Avoid changing the query, `ORDER BY`, reader name, or partition boundaries while a failed job still needs a restart.
- Reconcile record counts and business keys after restart.

A `maxOrderId` watermark **by itself is not a snapshot**: older rows can still be updated or deleted while the job runs. Choose isolation or snapshotting aligned with business strictness.

## 10. Observing commits and checkpoints via JobRepository

### 10.1. Querying StepExecution counts

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

In partitioning, the result typically shows one manager step row and multiple `workerStep:partitionN` worker rows. The manager may aggregate counters from workers, so **do not add the manager's counts to the sum of worker counts** to avoid double counting.

### 10.2. Viewing saved ExecutionContext

```sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.COMMIT_COUNT,
    sec.SHORT_CONTEXT,
    sec.SERIALIZED_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT sec
    ON sec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = ?
ORDER BY se.STEP_EXECUTION_ID;
```

`SHORT_CONTEXT` and `SERIALIZED_CONTEXT` hold data according to the repository's serialization mechanism and **should not be treated as raw JSON or parsed using a guessed format**. Serialized state layout can vary by version, serializer, and configuration; application tooling should use `JobExplorer`/`JobRepository` when structured metadata access is needed.

### 10.3. Tracking multiple restarts

One `JobInstance` can have multiple `JobExecution` records. To track a worker step across attempts:

```sql
SELECT
    je.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
    ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = ?
ORDER BY je.JOB_EXECUTION_ID, se.STEP_NAME;
```

**Do not sum all `readCount` values across historical executions to deduce unique records in the target**: chunks may have rolled back or items may have been re-read during retries/restarts.

### 10.4. Metrics to combine

| Metric | Source | Question answered |
| --- | --- | --- |
| `readCount/writeCount/commitCount` | JobRepository | How far has it progressed in metadata? |
| `rollbackCount/skipCount` | StepExecution | Were there errors or frequent retries? |
| Chunk duration, commit latency | Micrometer/transaction manager | Is the commit interval making transactions too long? |
| JDBC lock wait, pending connections | Database/pool | Is the DB saturated or lock-contended? |
| Heap, GC pauses | JVM | Are large chunks increasing memory pressure? |
| Reader checkpoint state | Step ExecutionContext | Is state being saved and restored? |
| Business key count/checksum | Target data | Are there duplicates, gaps, or bad writes after restart? |
| Worker/partition duration | StepExecution | Is a partition skewed or a worker stuck? |

`LAST_UPDATED` is not a guaranteed continuous heartbeat; a long I/O chunk may not have updated the checkpoint yet. Do not assume a worker is dead solely because metadata has not changed for a short window.

## 11. Common mistakes and how to avoid them

| Misconception | Why it is wrong | How to handle it |
| --- | --- | --- |
| "`chunk(100)` guarantees the writer writes 100 items every time." | Processor filtering, skips, or EOF change item counts | Track read/filter/write counts |
| "`commitCount = ceil(readCount / 100)` is always true." | The framework has lifecycle/EOF/retry transactions that differ from the simple model | Read actual metadata |
| "`ItemStream.update()` means data is committed." | `update()` runs before commit | Distinguish in-memory state from committed state |
| "JDBC write finished means commit finished." | A JDBC writer may still be inside an uncommitted transaction | Verify transaction boundaries |
| "A JobRepository in a different database is atomic by default." | Two local transactions can commit out of sync | Share an appropriate transaction or use idempotency/reconciliation |
| "A reader without ItemStream still restarts at the exact item." | There is no checkpoint mechanism for internal reader state | Use a stateful reader with proper lifecycle |
| "`@StepScope` gives one instance per chunk thread." | Scope is tied to `StepExecution` | Review thread safety and partitioning |
| "`saveState(true)` prevents duplicates when input changes." | Positional checkpoints lose meaning when the source mutates | Snapshot/watermark/keyset and test |
| "The bigger the chunk, the better." | Long transactions, locks, heap, and replay grow | Benchmark multiple commit intervals |
| "Checkpoints replace idempotency for HTTP POST." | External side effects do not auto-rollback | Idempotency keys/outbox/compensation |
| "Restarting a failed job with new JobParameters is correct." | May create a new `JobInstance` and start from scratch | Restart the same JobInstance when recovery is needed |
| "One completed worker is enough to publish." | Other partitions may have failed | Aggregate statuses and reconcile data |

## 12. Hands-on exercise: measuring and testing recovery

**Scenario:** A job must normalize 3 million invoices. Source data is a stable snapshot for a closing period, and each chunk writes to the destination table by business key. The system can terminate abruptly and must restart without duplicate writes.

Steps:

1. Use `JdbcCursorItemReader` or another reader implementing `ItemStream`, configuring `name` and `saveState(true)`. Ensure deterministic query ordering.
2. Create steps with commit intervals `10`, `100`, and `500`; run against the same snapshot, measuring job duration, chunk/commit latency, and memory.
3. Add an `ItemProcessor` that filters 10% of records by returning `null`; observe differences among `readCount`, `filterCount`, and `writeCount`.
4. Trigger a failure **before commit** of a chunk and inspect the saved `ExecutionContext`; restart the same `JobInstance` and verify uncommitted data is reprocessed.
5. Intentionally fail after an external API has processed a request but before JDBC commit; retry with an idempotency key and compare side-effect counts.
6. Simulate `JobRepository` and the business DB using two separate transaction managers. Analyze how data can commit while the checkpoint is not saved, and propose safeguards.
7. Split into four partitions with stable names and force one partition to `FAILED`; verify completed partitions are not improperly rewritten on restart.
8. Collect `BATCH_STEP_EXECUTION` and `BATCH_STEP_EXECUTION_CONTEXT`. Reconcile counts against distinct business keys in the destination table instead of only summing metadata.
9. Produce a report selecting an optimal commit interval based on throughput, rollback work, DB lock waits, heap, and restartability.

**Self-check questions:**

1. How does a commit interval differ from a checkpoint?
2. Why is `ItemStream.update()` called before commit yet still useful for restarts?
3. If the writer receives 85 items after the reader reads 100 items, is there necessarily an error?
4. Why can two independent transaction managers lead to duplicate processing after a crash?
5. If a reader only stores read position while source data changes, what can go wrong?
6. Why is `@StepScope` helpful in partitioning yet unable to solve all risks in a multi-threaded chunk step?
7. How do `commitCount` and total database row count differ?
8. When increasing the commit interval from 100 to 2,000, what metrics and risks must be measured?
9. Why should you not sum counts from the manager and workers or across all restart executions?

## 13. Official documentation references

- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html).
- [Spring Batch 5.2 — The Commit Interval](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/commit-interval.html).
- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html).
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html).

**Remember:** `chunk(n, transactionManager)` defines the chunk commit cadence, balancing transaction overhead against rollback work. `ItemStream.update(ExecutionContext)` supplies checkpoints for `JobRepository` to persist before commit, while restarts use the step's successfully persisted state. Correctness depends on transaction–metadata consistency, stable source data, accurate state management in readers/writers, and idempotency for all side effects. When scaling with partitioning or multi-threading, always verify `StepExecution` scope, checkpoints, and actual target data rather than simply increasing concurrency.
