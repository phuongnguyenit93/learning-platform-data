# Partition Worker Transactions in Spring Batch

Partitioning allows Spring Batch to split a large data workload into multiple independent parts and then execute **worker Steps** concurrently. This enables a job to leverage multiple CPU cores, multiple database connections, or multiple JVMs. However, splitting a Step across multiple workers **does not create a global transaction**: each worker has its own `StepExecution` and, when using chunk-oriented processing, typically executes **multiple chunk-level transactions**.

For example, worker A has committed 20 chunks, worker B fails on the third chunk, and worker C finishes. When the manager Step reports `FAILED`, the data committed by A and C still exists. If restarts do not properly manage checkpoints, partition ranges, and writer idempotency, the job may re-read already processed data, skip certain records, or repeat side effects outside the database.

This lesson belongs to the **Transaction boundary** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Within the roadmap for scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed architectures, this lesson focuses on explaining **partition worker transactions**: who starts and commits the transaction, the boundary between manager and worker, rollback/retry/restart, limitations with multiple resource sources, thread safety verification, and how to measure operational bottlenecks.

## 1. Prerequisites to Grasp First

- A **partition** is a logical unit of work, usually identified by a partition name and an `ExecutionContext` containing a range, bucket, tenant, or input file.
- Each partition managed by Spring Batch typically has its own **worker `StepExecution`**. A worker has its own lifecycle and counts, rather than being just a stateless `Runnable`.
- A chunk-oriented worker can execute many chunks; **each chunk typically has its own transaction** governed by the `PlatformTransactionManager` configured for the worker Step.
- **The Manager Step does not own a transaction spanning all workers.** The manager coordinates, records metadata, and aggregates status; it does not automatically roll back all workers when one part fails.
- `JobRepository` persists metadata and `ExecutionContext`, but atomicity across metadata, target data, message brokers, and APIs depends on the actual transaction managers and resources.
- **Chunk commit** differs from **StepExecution COMPLETED**, differs from **manager COMPLETED**, and differs from **fully reconciled business data**.
- When workers run concurrently, you must verify transactions, thread safety, checkpoints, idempotency, and CPU/DB pool limits together.

## 2. Three Boundaries You Must Not Confuse

```mermaid
flowchart TB
    J["JobExecution"] --> M["Manager / PartitionStep\nCoordinates partitions, aggregates results"]
    M --> P["Partitioner\nName + ExecutionContext"]
    P --> WA["Worker StepExecution A"]
    P --> WB["Worker StepExecution B"]
    P --> WC["Worker StepExecution C"]
    WA --> A1["Chunk A1\nTransaction TA1"]
    WA --> A2["Chunk A2\nTransaction TA2"]
    WB --> B1["Chunk B1\nTransaction TB1"]
    WB --> B2["Chunk B2\nTransaction TB2"]
    WC --> C1["Chunk C1\nTransaction TC1"]
    A1 --> DB["Target database"]
    A2 --> DB
    B1 --> DB
    B2 --> DB
    C1 --> DB
```

| Scope | Managing object | Commit/rollback boundary |
| --- | --- | --- |
| **Job/manager** | `JobExecution`, `PartitionStep`, `PartitionHandler` | Metadata/coordination transactions; **not** a transaction spanning all workers |
| **Worker partition** | Worker `StepExecution`, separate reader/processor/writer by design | Multiple sequential chunks or per worker configuration; **not a single transaction for the whole worker by default** |
| **Chunk** | `read → process → write` along with checkpoint handling | Primary transaction for a group of items; commits or rolls back **for that chunk** |
| **External systems** | APIs, files, brokers, other datastores | Own transaction/ack or non-transactional; does not automatically roll back with the worker's DB transaction |

You should also distinguish **local partitioning** (workers on threads within the same JVM) from **remote partitioning** (workers may run in different JVMs). Both rely on the `StepExecution`/`ExecutionContext` model, yet there is no way to “pass through” a JDBC transaction intact from manager to remote worker over the network.

### Example State After Failure

Suppose each partition has 5,000 items with a chunk size of 500:

| Partition | Committed chunks | Failed chunk | Worker `BatchStatus` |
| --- | ---: | --- | --- |
| A | 10/10 | None | `COMPLETED` |
| B | 4/10 | 5th chunk rolled back, unrecoverable | `FAILED` |
| C | 10/10 | None | `COMPLETED` |
| Manager | Does not directly commit worker data | Aggregation sees B failed | Usually `FAILED` |

In this example, B committed up to 2,000 outputs across the first four chunks assuming one output per input and no filtering/skipping. The fifth chunk's failure **does not undo** the previous four chunks. For worker C, its committed data is likewise not reversed because B failed. `writeCount` values in `StepExecution` are metadata; you still need to reconcile against the target database to verify durable data.

## 3. Where Does a Worker Chunk Transaction Start and End?

When declared as:

```java
new StepBuilder("workerStep", jobRepository)
        .<InputOrder, OutputOrder>chunk(200, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .build();
```

Spring Batch organizes the chunk processing loop with the supplied transaction manager. In a standard synchronous chunk cycle:

```mermaid
sequenceDiagram
    participant W as Worker StepExecution
    participant TM as TransactionManager
    participant R as ItemReader
    participant P as ItemProcessor
    participant O as ItemWriter
    participant DB as Database
    W->>TM: Begin transaction for chunk #1
    loop Read until commit interval or EOF
        W->>R: read()
        R-->>W: item
        W->>P: process(item)
        P-->>W: output / null to filter
    end
    W->>O: write(Chunk<output>)
    O->>DB: DML participates in transaction if configured properly
    alt No error on commit
        W->>TM: Update appropriate checkpoint/metadata; commit
        TM-->>W: Commit succeeded
    else Error requiring rollback
        W->>TM: Rollback chunk #1
        TM-->>W: Transaction ends without commit
    end
    Note over W,DB: Chunk #2, if processed, will use a new transaction
```

**Note each milestone:**

1. `process(item)` does not create a separate transaction per item simply because it is called multiple times. With a chunk of 200, there can be 200 `process()` invocations inside one main transaction.
2. `ItemWriter.write(...)` returning does not mean the commit succeeded. Commit can still fail after the writer finishes.
3. If the processor returns `null`, the item is **filtered** and omitted from the writer; that is not an error requiring rollback.
4. The writer participates in rollback only if its writes are managed by **the right transaction/resource**. HTTP, email, files, and other out-of-transaction operations are not undone automatically.
5. After a chunk fails, the framework may roll back, retry, or skip depending on policy and failure phase. **Do not infer callback invocation counts from commit counts** when recovery is active.
6. Previously committed chunks are not automatically rolled back simply because the worker `StepExecution` ultimately ends as `FAILED`.

With a JDBC cursor reader, connection/cursor mechanics and state persistence can differ from the writer; never assume the in-memory read position rewinds simply because the DB write transaction rolled back. You must verify the `ItemStream` contract, `ExecutionContext`, and data source stability.

## 4. The Transaction Lives on the Thread Executing the Chunk

In Spring imperative transactions, `TransactionSynchronizationManager` binds transactional resources to **the current thread**. When local partitioning uses a `TaskExecutor`, each worker Step runs on a worker thread and opens chunk transactions **where it executes**.

```mermaid
sequenceDiagram
    participant M as Manager thread
    participant E as TaskExecutor
    participant A as Worker thread A
    participant B as Worker thread B
    participant DB as Database
    M->>E: Dispatch StepExecution A, B
    E->>A: Execute worker A
    E->>B: Execute worker B
    A->>DB: Begin TA / write chunk A
    B->>DB: Begin TB / write chunk B
    A->>DB: COMMIT TA
    B->>DB: ROLLBACK TB
    A-->>M: A completed
    B-->>M: B failed
    Note over M,DB: Transaction TA is not rolled back due to TB failing
```

An open transaction on the manager thread **does not transfer** to a worker simply because the manager calls `executor.execute(...)`. Likewise, do not pass `Connection`, `EntityManager`, or resources bound by `TransactionSynchronizationManager` across threads to “share” a transaction.

### Comparison with Multi-threaded Steps

| Architecture | StepExecution | Reader state sharing | Transactions |
| --- | --- | --- | --- |
| Multi-threaded Step | Usually one `StepExecution` with multiple concurrent chunks | A single step-scoped reader may be shared across threads | Per chunk / executing thread |
| Local partitioning | One worker `StepExecution` per partition | `@StepScope` reader can be separate per worker | Each worker has multiple independent chunk transactions |
| Parallel steps | Each Step has its own `StepExecution` | Depends on whether beans are shared | Each Step/chunk uses transactions per configuration |
| Remote partitioning | Worker `StepExecution` in worker environment | Worker JVM beans/context | Worker-local transactions, not propagated from manager |

**`@StepScope` is scoped per `StepExecution`, not per thread.** If you configure a worker Step with both partitioning and multi-threaded chunks, threads within the same worker can still share the step-scoped reader; thread safety and checkpointing become significantly harder.

## 5. End-to-End Example: Each Worker Reads an ID Range

Let's build a Spring Batch 5.x, Java 17+ local partitioning example with PostgreSQL. A job processes orders finalized under a `batchId`; the manager creates four partitions with half-open ID ranges, and each worker reads one range and writes outputs.

Business assumptions:

- Source `staging_orders(batch_id, id, gross_amount)`; the pair `(batch_id, id)` uniquely identifies an item.
- Data for `batchId` is immutable throughout a `JobInstance`'s lifecycle and restarts.
- Target `processed_orders(batch_id, order_id, normalized_amount)` has a unique key `(batch_id, order_id)`.
- Every input produces one output unless filtered/skipped under a declared policy.
- `partitionCount`, key ranges, and partition names are locked and kept stable across restarts.

### 5.1. Small, Immutable Data Types

```java
import java.math.BigDecimal;

public record InputOrder(long id, BigDecimal grossAmount) {}

public record OutputOrder(
        String batchId, long orderId, BigDecimal normalizedAmount) {}
```

In a real Java project, each `public record` belongs in its own file; here they are placed together to illustrate data flowing through the pipeline.

### 5.2. Partitioner Creates Work, Not Per-Item Transactions

```java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class RangePartitioner implements Partitioner {
    private final long minInclusive;
    private final long maxExclusive;
    private final int partitionCount;

    public RangePartitioner(
            long minInclusive, long maxExclusive, int partitionCount) {
        long total = Math.subtractExact(maxExclusive, minInclusive);
        if (total <= 0 || partitionCount <= 0 || partitionCount > total) {
            throw new IllegalArgumentException("Invalid range plan");
        }
        this.minInclusive = minInclusive;
        this.maxExclusive = maxExclusive;
        this.partitionCount = partitionCount;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        long total = maxExclusive - minInclusive;
        long base = total / partitionCount;
        long extra = total % partitionCount;
        long start = minInclusive;
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (int i = 0; i < partitionCount; i++) {
            long size = base + (i < extra ? 1 : 0);
            long end = Math.addExact(start, size);
            ExecutionContext context = new ExecutionContext();
            context.putLong("startId", start);
            context.putLong("endId", end);
            result.put(String.format(Locale.ROOT, "range-%03d", i), context);
            start = end;
        }
        return result;
    }
}
```

Each key like `range-000` is the partition's logical identifier, while `startId/endId` describes the input slice. For example, `new RangePartitioner(1, 10001, 4)` creates four ranges: `[1,2501)`, `[2501,5001)`, `[5001,7501)`, `[7501,10001)`.

**`gridSize` in the API is an infrastructure hint**; this Partitioner intentionally uses the locked `partitionCount` to keep the mapping stable on restarts. In production, the split plan should be built from a controlled snapshot rather than re-querying a new `MAX(id)` and altering the partition plan when restarting the same `JobInstance`.

A Partitioner does not replace proving that two partitions do not overwrite each other, do not misroute rows across tenants, and do not read from a mutating source. Those guarantees belong to data design and reader/writer design.

### 5.3. Worker Reader Late-Bound from StepExecutionContext

```java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcCursorItemReader<InputOrder> partitionReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endId']}") Long endId) {

    if (batchId == null || batchId.isBlank()
            || startId == null || endId == null || startId >= endId) {
        throw new IllegalArgumentException("Invalid partition input");
    }

    return new JdbcCursorItemReaderBuilder<InputOrder>()
            .name("partitionReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, gross_amount
                FROM staging_orders
                WHERE batch_id = ? AND id >= ? AND id < ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchId);
                ps.setLong(2, startId);
                ps.setLong(3, endId);
            })
            .rowMapper((rs, rowNum) -> new InputOrder(
                    rs.getLong("id"),
                    rs.getBigDecimal("gross_amount")))
            .saveState(true)
            .build();
}
```

The `startId`/`endId` values come from **the worker's `StepExecutionContext`**, not the manager's context or a mutable singleton field. `@StepScope` lets Spring create a reader instance per worker `StepExecution`. Returning `JdbcCursorItemReader` also exposes the stateful reader's `ItemStream` contract in Step configuration.

**Limitation:** `saveState(true)` does not automatically safeguard every restart case. You need deterministic `ORDER BY`, an immutable input snapshot, a persistable `ExecutionContext`, and proper transaction/checkpoint handling with the datasource. A JDBC cursor has its own lifecycle and connection; never assume every `read()` executes in the same physical transaction as the writer.

### 5.4. Processor Only Transforms Data

```java
import java.math.RoundingMode;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public ItemProcessor<InputOrder, OutputOrder> partitionProcessor(
        @Value("#{jobParameters['batchId']}") String batchId) {

    if (batchId == null || batchId.isBlank()) {
        throw new IllegalArgumentException("Missing batchId");
    }

    return item -> new OutputOrder(
            batchId,
            item.id(),
            item.grossAmount().setScale(2, RoundingMode.HALF_UP));
}
```

This processor calls no APIs, stores no `lastProcessedId` in a field, sends no messages, and does not update the target table directly. When a worker rolls back and reprocesses items, the transformation repeats without generating side effects.

`@StepScope` in the example is used for late-binding `batchId`; a stateless processor that needs no `StepExecutionContext` access and uses thread-safe dependencies **is not required** to be step-scoped. Never use `@StepScope` as a substitute for thread-safe design.

### 5.5. Writer Participates in Chunk Transaction and Prevents Duplicate Writes

Create the target table and constraint:

```sql
CREATE TABLE processed_orders (
    batch_id          varchar(80) NOT NULL,
    order_id          bigint NOT NULL,
    normalized_amount numeric(18, 2) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);
```

PostgreSQL writer:

```java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
public JdbcBatchItemWriter<OutputOrder> partitionWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<OutputOrder>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO processed_orders
                    (batch_id, order_id, normalized_amount)
                VALUES (?, ?, ?)
                ON CONFLICT (batch_id, order_id)
                DO UPDATE SET
                    normalized_amount = EXCLUDED.normalized_amount
                """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setString(1, item.batchId());
                ps.setLong(2, item.orderId());
                ps.setBigDecimal(3, item.normalizedAmount());
            })
            .build();
}
```

If the worker's `PlatformTransactionManager` actually manages the datasource used by the writer, the writer's DML statements participate in the chunk transaction. When the writer or commit fails, inspect the transaction and checkpoint state rather than drawing conclusions solely from `write()` invocation counts.

**Conditional upsert:** under a “one result state per batch/order pair” model, the same input and algorithm regenerating the same output is idempotent. However, if the business logic must append history, emit multiple events, or accumulate `balance = balance + delta`, `ON CONFLICT DO UPDATE` is insufficient. You must choose appropriate business keys, versioning/snapshots, and deduplication handling.

### 5.6. Worker Step: Where the Transaction Boundary Is Declared

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step workerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<InputOrder> partitionReader,
        ItemProcessor<InputOrder, OutputOrder> partitionProcessor,
        JdbcBatchItemWriter<OutputOrder> partitionWriter) {

    return new StepBuilder("workerStep", jobRepository)
            .<InputOrder, OutputOrder>chunk(200, transactionManager)
            .reader(partitionReader)
            .processor(partitionProcessor)
            .writer(partitionWriter)
            .build();
}
```

Here `chunk(200, transactionManager)` sets **the chunk transaction boundary inside each worker**, not a single transaction for the whole partition. A partition processing 1,000 items may take about 5 chunks assuming no filtering/skipping and the assumed source conditions; commit/rollback is handled chunk by chunk.

With `@StepScope` on reader/processor, the Step can be wired using scoped proxies at application startup, while the actual target objects are instantiated when the worker `StepExecution` runs.

### 5.7. Manager Step Dispatches Work via a Local TaskExecutor

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public RangePartitioner orderPartitioner() {
    // Demo only; production plans must be locked per JobInstance.
    return new RangePartitioner(1L, 10_001L, 4);
}

@Bean
public ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("partition-worker-");
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    return executor; // Spring container manages bean lifecycle.
}

@Bean
public Step managerStep(
        JobRepository jobRepository,
        Step workerStep,
        RangePartitioner orderPartitioner,
        ThreadPoolTaskExecutor partitionExecutor) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner(workerStep.getName(), orderPartitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(partitionExecutor)
            .build();
}
```

Place these `@Bean` methods in an application `@Configuration` class alongside your other beans and an appropriate `Job` flow. The configuration assumes Spring Batch 5.x; `InputOrder`/`OutputOrder` types, `DataSource`, `JobRepository`, and transaction manager must be registered accordingly.

The manager uses the executor to **run worker Steps concurrently**, without merging worker transactions into a single transaction. `gridSize(4)` is merely a hint for the number of partitions; with a custom `Partitioner`, the actual partition count depends on the returned map. Total concurrency limits are governed by the handler/executor, DB pool, and system resources.

## 6. What Happens When a Worker Fails Mid-Run?

Suppose partition B has 1,000 items with a chunk size of 200:

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Worker B
    participant TM as Tx manager B
    participant DB as Database
    M->>B: Dispatch worker StepExecution B
    B->>TM: Begin chunk #1
    B->>DB: Write 200 outputs
    B->>TM: COMMIT #1
    B->>TM: Begin chunk #2
    B->>DB: Write 200 outputs
    B->>TM: COMMIT #2
    B->>TM: Begin chunk #3
    B->>DB: Writer writes then throws exception
    B->>TM: ROLLBACK #3
    B-->>M: Worker FAILED (if unrecovered)
    Note over M,DB: 400 committed outputs are not rolled back automatically
```

If worker B ends as `FAILED` because chunk #3 cannot be retried or skipped successfully:

- Commits #1 and #2 remain durable if their transactions succeeded.
- Writes from chunk #3 inside that transaction are typically rolled back.
- Partitions A/C/D may have committed independently.
- B's `StepExecution` records the error and progress to the extent metadata was persisted. `ExitStatus` may carry cause details.
- The manager aggregates worker results; on unrecoverable failure, the manager typically fails. **There is no atomic rollback across all partitions.**
- After fixing the root cause, Spring Batch restart mechanics along with reader checkpoints and an idempotent writer must handle the unfinished portion.

### Three Failure Points with Different Characteristics

| Failure point | Chunk DB data | State to verify |
| --- | --- | --- |
| Processor error before writer | Nothing written by chunk writer; other DB changes in the transaction may roll back | Filter/skip/retry, reader state |
| Writer partially ran then threw | DML statements in the same transaction roll back, **if truly enlisted** | Are there writes outside the transaction? |
| Connection lost at commit | Client may not know whether the DB committed | Inspect actual DB, checkpoint, idempotency keys |

**Do not delete all data written by a worker when that worker becomes `FAILED`** simply because you are unsure which chunk committed. Doing so can wipe valid results, corrupt downstream data, or introduce a new failure window. Determine the commit state and execute a controlled recovery/reconciliation plan.

## 7. Worker Retry, Skip, and Rollback Are Not the Same Concept

A worker Step can enable fault tolerance to handle exceptions. The example below illustrates only the extension to the worker `StepBuilder` configuration above:

```java
import org.springframework.dao.TransientDataAccessException;

// Append after .reader(...).processor(...).writer(...) on the worker Step:
.faultTolerant()
    .retry(TransientDataAccessException.class)
    .retryLimit(3)
    .skip(InvalidInputException.class)
    .skipLimit(10)
.build();
```

`InvalidInputException` is an application-defined business exception, such as a row with invalid data. In real applications, distinguish transient failures from permanent ones; never retry infinitely, and never skip errors that corrupt mandatory data.

| Concept | Purpose | Key reminder |
| --- | --- | --- |
| `rollback` | Discards changes within the current transaction | Does not undo other chunks or external side effects |
| `retry` | Re-attempts a failed operation within configured limits | Can invoke processor/writer multiple times for the same item |
| `skip` | Skips a faulty item under allowed policy | Must count/reconcile skipped items |
| `filter` | Processor returns `null` to drop item before writer | Not synonymous with skip or error |
| `restart` | Resumes a `JobInstance` from prior metadata | Distinct from intra-chunk retry; must preserve snapshot/partition mapping |

Configuring an exception as skippable **does not mean rollback is always avoided** across all read/process/write phases; fault-tolerant chunks have distinct rules and recovery paths. When the writer fails, the framework may re-invoke callbacks to isolate the failing item. Consequently, actual `process()` calls do not necessarily equal `readCount`, and `write()` calls do not equal commit counts.

If retry/skip limits are exhausted, the worker Step may become `FAILED`, while other already-committed workers are not rolled back automatically. **Worker retry policies** must be designed alongside datasource, broker, and job orchestrator retries/timeouts so layered retries do not multiply into a request storm.

## 8. Propagation When Processor or Writer Calls Another Service

In a chunk-oriented worker Step, the chunk transaction is already active on the worker thread. When a processor calls a `@Transactional` service via a Spring AOP proxy, behavior depends on propagation and the transaction manager.

| Service propagation | When worker has an active chunk transaction | Consequence |
| --- | --- | --- |
| `REQUIRED` | Joins the existing transaction if manager/resource match | Commits/rolls back with the chunk |
| `SUPPORTS` | Can join the existing transaction | Does not create a separate commit boundary |
| `MANDATORY` | Requires an active transaction | Catches calls made outside a transaction |
| `REQUIRES_NEW` | Suspends the current transaction and opens a new one | New transaction can commit even if chunk rolls back; increases connection demand |
| `NOT_SUPPORTED` | Runs outside the chunk transaction | Side effects do not roll back with the chunk |
| `NESTED` | Uses savepoint/nested transaction when supported by manager | Not available by default on all resources |

Putting `@Transactional(REQUIRED)` on a service does not mean “creating a separate processor transaction”. If the chunk already has a compatible transaction, the service usually **joins** it. Conversely, a service using `REQUIRES_NEW` can break the desired atomicity.

Risky example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordSeenOrder(long orderId) {
        // Write audit in an independent transaction.
    }
}
```

If a worker processes order 42, records the audit using `REQUIRES_NEW`, and then the writer fails, the audit may already be committed while the order result rolls back. Retries may write additional audits. If multiple workers simultaneously hold outer connections and demand extra connections for `REQUIRES_NEW`, connection pool exhaustion becomes a risk.

**Beware of proxies:** `@Transactional` generally applies only when calls go through a Spring proxy. Self-invocation via `this.method()` within the same bean can bypass interception in standard proxy mode. Always verify actual call paths, not just annotations.

### Inspecting the Worker Thread's Transaction

```java
import org.springframework.transaction.support.TransactionSynchronizationManager;

boolean active =
        TransactionSynchronizationManager.isActualTransactionActive();

String name =
        TransactionSynchronizationManager.getCurrentTransactionName();
```

When called from `process()` inside a normal worker chunk, `active` may be `true` because the chunk transaction is active. However, that **does not prove** an HTTP call, broker, or second datasource is inside that transaction. Testing rollback against a real DB is stronger proof than checking a flag.

## 9. Do Worker Metadata and Target Data Always Commit Atomically?

**Not by default in every configuration.** Spring Batch uses `JobRepository` to store `StepExecution` and `ExecutionContext` state; the worker Step uses `PlatformTransactionManager` to manage chunk transactions. Consistency depends on:

1. Which datasource and transaction manager `JobRepository` uses.
2. Which datasource reader and writer use, and which connections enlist in the transaction.
3. When metadata operations are updated during the chunk/Step lifecycle.
4. Whether a multi-resource/JTA transaction is properly designed.
5. Whether out-of-transaction side effects (files, APIs, messages) exist.

### Case: Same Database and Matching Transaction Manager

If the writer, checkpoint metadata, and related operations actually participate in **one local transaction** on the database, consistent commit/rollback behavior is much better achieved. Still, you must distinguish reader cursors, metadata transactions at different lifecycle points, and failure paths on process crashes. Do not infer atomicity merely because two beans both use JDBC.

### Case: Multiple Databases or Separate Metadata Store

For example:

- `JobRepository` is stored in DB-A.
- The worker writer writes to DB-B.
- The manager uses a broker to dispatch remote work.

A local transaction on DB-B cannot make DB-A and the broker commit atomically together. Data may be written to DB-B while metadata in DB-A has not yet updated, causing restarts to re-dispatch work. **Idempotent writers and reconciliation** are essential defensive designs; if business rules require cross-resource atomicity, evaluate distributed transactions or an appropriate eventual-consistency model along with real operational cost.

### Failure Window Diagram

```mermaid
sequenceDiagram
    participant W as Worker
    participant D as Target database
    participant JR as JobRepository
    W->>D: Write chunk output
    D-->>W: Commit succeeded
    Note over W,JR: Example: two independent resources/transactions
    W-xJR: Crash before checkpoint is persisted
    Note over W,D: DB already has output, metadata may not yet record it
    W->>JR: Restart reads old state
    W->>D: Reprocesses items that may already be written
```

This diagram illustrates **a scenario that can happen when resources do not commit atomically**; it does not claim Spring Batch always persists checkpoints after DB commits in a fixed order. Depending on implementation/configuration, the order of metadata updates and commits varies. Your design's responsibility is to **tolerate uncertainty** across failure boundaries.

## 10. External Side Effects: DB Rollback Cannot Recall Emails or Messages

Unsafe example inside a processor:

```java
@Override
public OutputOrder process(InputOrder order) {
    notificationClient.send("ORDER_PROCESSED", order.id());
    return normalize(order);
}
```

The worker sends notifications for 200 items, then the writer hits a deadlock and the DB transaction rolls back. The framework may retry and call the processor again, sending notifications a second time. This is not a transaction manager bug: **notifications are outside the worker's DB transaction**.

### Transactional Outbox Design

A useful pattern when events must be emitted alongside DB results:

1. The processor creates only pure output and event data without sending directly.
2. Within the **same DB transaction** as the output records, the writer inserts an outbox record with a unique `eventId`/business key.
3. After commit, a separate publisher reads unsent outbox rows, dispatches messages, and updates their status.
4. Consumers deduplicate by `eventId` to handle message redelivery.

```mermaid
flowchart LR
    C["Worker chunk transaction"] --> O["Write output"]
    C --> E["Write outbox in same DB transaction"]
    O --> CO["Commit/rollback together"]
    E --> CO
    CO --> PUB["Publisher reads committed outbox"]
    PUB --> MQ["Broker / API"]
    MQ --> CON["Idempotent consumer"]
```

An outbox reduces the risk of “DB rolled back while event was already sent”. It **does not guarantee exactly-once delivery on its own**: the publisher can crash after the broker receives the event but before marking the outbox row as sent. Downstream idempotency remains necessary.

For operations such as charging payments, deducting inventory, or updating external systems, you may need sagas, idempotency keys, or compensating states per business contract rather than assuming a single JDBC transaction suffices.

## 11. Restarting After Worker Failure: Checkpoints and Inputs Must Be Stable

A worker `StepExecution` holds not only `BatchStatus` but also `ExecutionContext`. An `ItemStream` reader can use that context to save checkpoints; upon restart, the framework can determine which partitions must re-run or resume from previously persisted state.

**Critical requirements:**

- **Fixed partition names**: `range-001` always represents the same input slice for a `JobInstance`. Never alter names/ranges based on thread counts allocated at restart.
- **Immutable input snapshot**: do not re-query a new `MAX(id)` and split differently; if the source is mutating, use a strict snapshot/watermark mechanism.
- **Restartable reader**: `ItemStream.open/update/close` and checkpoints must behave properly for your reader type, ordering, and transactions.
- **Idempotent writer**: reprocessing an item/chunk must not produce duplicates or accumulate duplicate side effects.
- **Never use a processor field as a checkpoint**: `lastSeenId` can advance before the chunk commits.
- **Never equate `FAILED` worker with zero output**: the worker may have committed many chunks.
- **Never edit `JobRepository` directly via SQL** to force `COMPLETED` status or skip a failed partition.

### When Can a COMPLETED Partition Be Skipped?

Spring Batch implements restart logic based on `StepExecution`/`JobRepository` metadata and Step settings. With stable partition names and contexts, completed workers typically do not need reprocessing, while incomplete workers can be run/resumed. Do not reason solely from the `ExitStatus.exitCode` string or thread ordering, because lifecycle state, restart settings, and splitter/handler implementations all matter.

### Connection Loss at the Commit Boundary: Uncertain Outcome

If the connection drops right at commit time, the client sometimes cannot tell whether the DB actually committed. You should:

1. Query the DB by `batchId` and business keys.
2. Cross-check worker `StepExecution` metadata and checkpoints.
3. Inspect emitted events/APIs if applicable.
4. Verify writer idempotency before restarting.
5. Restart via supported Spring Batch mechanisms once the root cause is resolved, then reconcile again.

Do not loop Jobs infinitely just because an exception is marked transient; when a backend is overloaded, aggressive retries can amplify failures.

## 12. What Extra Boundaries Do Local and Remote Partitioning Introduce?

| Aspect | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Where workers run | Threads within the same JVM | One or more separate JVMs/hosts |
| Transaction boundary | Local chunk transactions on worker thread | Local chunk transactions on worker JVM |
| `ExecutionContext` | Manager/splitter assigns to worker `StepExecution` | Must distribute/restore worker metadata via remote mechanism |
| JobRepository | Usually shared application repository | Requires distributed design for worker access/state updates |
| Dispatching work | `TaskExecutor`/`PartitionHandler` | Middleware/messaging/remote handler |
| Coordination errors | Executor rejection, worker exceptions | Plus network timeouts, message loss/redelivery, offline workers |
| Reliability | Transactions + checkpoints + idempotency | All local requirements, **plus** ack/retry, deduplication, and uncertain states |
| Observability | Thread pool, `StepExecution`, DB | Plus queue depth, consumer lag, heartbeats, request correlation |

**A remote worker cannot “inherit” the manager's local transaction** over a message. If a worker commits output and then its process loses connectivity before replying, the manager may remain uncertain whether the result arrived. When work is re-dispatched, the writer must tolerate repeated execution.

### Do Not Confuse Remote Partitioning with Remote Chunking

In **remote partitioning**, the manager creates partitions and workers execute **the entire worker Step** (including read/process/write and multiple chunks). In **remote chunking**, the manager typically reads/splits chunks and sends item payloads to workers for processing/writing; transaction boundaries and reader ownership differ. A rollback/ack recipe from one model cannot be copied blindly to the other.

## 13. Thread Safety and Transaction Isolation When Multiple Workers Write Concurrently

A `PartitionStep` typically runs multiple workers in parallel. Having separate transactions per worker does not mean the database prevents all business race conditions.

| Risk | Symptoms | Mitigation |
| --- | --- | --- |
| Two partitions read overlapping ranges | Duplicate keys, upsert conflicts, skewed totals | Prove disjoint inputs, keep names/ranges stable |
| Two workers update the same account/aggregate | Lost updates, lock waits, deadlocks | Partition by contended key, lock/version, conditional updates |
| Singleton writer holds mutable batch/tenant state | Writing to wrong partition | Prefer stateless writers, immutable config, thread-safe dependencies |
| Processor uses unsynchronized mutable cache | Output depends on thread scheduling | Stateless/immutable, properly contracted concurrent cache |
| `@StepScope` mistaken for thread scope | Races inside worker using multi-threaded chunks | Check `StepExecution` vs thread, never share stateful readers carelessly |
| Many workers hold long transactions | Pool exhaustion, long lock waits, timeouts | Reasonable chunk size, indexes, bounded pool/concurrency |
| Simultaneous retries when DB is overloaded | Cascading failures, rising rollbacks | Backoff, jitter, concurrency caps, exception classification |

**Transaction isolation** (such as `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`) addresses certain visibility phenomena and contention depending on the DB. Yet raising isolation cannot replace proper dataset partitioning, unique keys, idempotency, and algorithm design. Changing isolation or timeouts must be driven by consistency requirements and tested under realistic load.

### Should a Worker Step Also Enable Multi-threaded Chunks?

It is possible, but that introduces **two layers of concurrency**: multiple partitions running concurrently, each running multiple chunks concurrently. A step-scoped reader still has **one instance per worker `StepExecution`**, so it can be shared across chunk threads. Differing read and commit orders can make checkpoints hard to restart cleanly.

If strong recoverability is required and sources are stateful, prefer multiple independent partitions with separate readers where each worker processes chunks sequentially; only add multi-threading inside a worker after proving thread safety and restartability.

## 14. Measuring Bottlenecks When Scaling Partition Workers

Suppose each worker has one active DB transaction using one connection for its writer. Increasing from 4 to 16 workers does not guarantee fourfold throughput, because the database and infrastructure have limits.

| Metric group | Specific observations | Interpretation |
| --- | --- | --- |
| Worker | Active partitions, duration per partition | Detect skew, slow workers |
| Chunk/transaction | Commit latency p95/p99, rollback count | Are transactions dragging or failing? |
| StepExecution | `readCount`, `writeCount`, `filterCount`, `skipCount` | Progress per partition |
| Connection pool | Active, idle, pending/wait duration | Too many workers relative to connections |
| Database | Lock waits, deadlocks, I/O throughput, WAL/redo | Write and transaction bottlenecks |
| Reader | Cursor open time, SQL latency, read throughput | Missing range indexes or slow snapshots |
| Writer | Write batch latency, upsert conflicts | Output contention and locking |
| Executor | Active threads, queue size/wait, rejected tasks | Scheduling/overload |
| End-to-end | Wall-clock time, post-commit items/s, checksums/reconciliation | Throughput **and** correct data |

Ideal example: 8 workers, each finishing one 200-item chunk per second → theoretical capacity near 1,600 items/s. However, if the DB can sustain commits at only 900 items/s, connection waits and lock waits will climb; net throughput will not reach 1,600. Sensible tuning selects concurrency around the bottleneck rather than solely by CPU count.

### Chunk Size and Transaction Duration

- Small chunks: more commits, relatively higher overhead, typically smaller rollback scope and shorter lock retention.
- Large chunks: can optimize JDBC batching, but hold RAM/connections longer and require reprocessing more items on failure.
- Many workers with large chunks can make the DB hold locks longer, increasing deadlocks or timeouts.
- Measure using the same data snapshot, keeping processor/writer logic fixed, and compare both wall-clock time and correctness.

Do not estimate wall-clock time by summing callback durations across threads. Workers run concurrently, so cumulative processor time can exceed actual Job wall-clock time.

## 15. Fault Injection: Proving Real Rollback Instead of Only Checking Logs

A test suite should run against a real database or representative environment, because `TransactionSynchronizationManager.isActualTransactionActive()` returning `true` **does not prove** all resources share the transaction.

| Scenario | How to inject fault | Mandatory checks |
| --- | --- | --- |
| Processor throws exception | Item with invalid data | Rollback/skip matches policy; reasonable worker status |
| Writer fails mid-DML batch | Throw error after several SQL statements in the same transaction | No partial writes remain from the rolled-back chunk |
| Transient error is retried | Simulate deadlock/timeout under control | No missing/duplicate items; bounded retries |
| Uncertain commit | Drop connection right near commit | Query actual DB, checkpoints, and idempotency |
| Worker B fails, A/C succeed | Run three workers concurrently | A/C keep committed outputs; manager does not report false success |
| Crash between chunks | Kill worker JVM after several commits | Restart handles remaining portion accurately |
| Metadata and target on separate resources | Trigger failure at different commit points | Detect need to reprocess already-written items; idempotent writer |
| Processor calls API then writer fails | Side effect before rollback | Detect duplicates; evaluate outbox/idempotency |
| Two partitions write overlapping keys | Introduce deliberate range overlap | Test fails/reconciles; look beyond duplicate rows |
| Source mutates between restarts | Insert/delete items in input | Detect snapshot violation rather than running blindly |
| Remote worker commits then loses ack | Drop response/simulate redelivery | Worker tolerates reprocessing without doubling results |

### Illustrative SQL Reconciliation

```sql
-- Find source records without a corresponding output in the same batch.
-- Use directly only when every input must produce one output.
SELECT s.id
FROM staging_orders s
LEFT JOIN processed_orders o
    ON o.batch_id = s.batch_id
   AND o.order_id = s.id
WHERE s.batch_id = :batchId
  AND o.order_id IS NULL;

-- Find outputs that do not belong to the source snapshot.
SELECT o.order_id
FROM processed_orders o
LEFT JOIN staging_orders s
    ON s.batch_id = o.batch_id
   AND s.id = o.order_id
WHERE o.batch_id = :batchId
  AND s.id IS NULL;

-- Reconcile total count and total value.
SELECT COUNT(*) AS total_output,
       SUM(normalized_amount) AS total_amount
FROM processed_orders
WHERE batch_id = :batchId;
```

If filtering, skipping, or aggregation is used, adjust reconciliation queries to match the business contract. A unique key prevents duplicate rows but **does not prove correct values**: an upsert could overwrite with a wrong `normalized_amount`. Compare checksums or per-key values against an independent baseline when high confidence is required.

### Testing Worker Transactions with a Service

If a processor calls a `@Transactional(REQUIRED)` service, an integration test can:

1. Run the worker Step over a small range, having the service insert a row into the same DB.
2. Have the writer throw an error so the chunk rolls back.
3. Query the DB after rollback to confirm neither the service row nor the writer row was committed.
4. Repeat with a `REQUIRES_NEW` service in tests only to observe that the inner row **can survive** outer rollback, demonstrating the risk.
5. Do not use the `REQUIRES_NEW` pattern in production if the business requires atomic commits.

## 16. Common Misconceptions

| Misconception | Reality | Design approach |
| --- | --- | --- |
| “A worker Step is one single transaction” | Chunk-oriented workers usually run **multiple chunk transactions** | Design checkpoints/commits per chunk |
| “The manager can roll back all partitions” | The manager only coordinates/aggregates; no global transaction by default | Idempotent reader/writer, partition-level restarts |
| “`FAILED` worker means no data was written” | Earlier chunks may already have committed | Reconcile DB and metadata |
| “Writer returned means DB committed” | Commit occurs after writer and can still fail | Handle uncertain commit outcomes |
| “`@StepScope` creates beans per thread” | Scoped per `StepExecution` | Audit shared beans when multi-threaded chunks are enabled |
| “`@Transactional` also protects brokers/APIs” | Local transactions protect only participating resources | Outbox/ack/idempotency |
| “Retry automatically eliminates duplicates” | Retry can re-run the same item/chunk | Unique keys, safe repeated processing |
| “Reader saw ID X means X was committed” | Reader can advance before transaction rolls back | Proper `ItemStream`/`ExecutionContext`/checkpoints |
| “Two DBs sharing a transactionManager bean are atomic” | Must prove actual resources and distributed tx mechanics | Map transaction topology, test failures |
| “Adding workers always speeds up the Job” | DB pool/locks/I/O can saturate | Benchmark concurrency, chunk size, and queues |

## 17. Production Checklist: Partition Worker Transactions

- [ ] Every partition has a stable name and `ExecutionContext`, with non-overlapping input ranges.
- [ ] Manager Step, worker `StepExecution`, and chunk transactions are clearly distinguished as separate scopes.
- [ ] Worker Step uses the right `PlatformTransactionManager` for the target resource being written.
- [ ] Verified which datasource/transaction manager reader, processor, writer, and `JobRepository` use.
- [ ] Do not rely on manager transactions propagating through `TaskExecutor` or a broker.
- [ ] `@StepScope` reader receives exact range/bucket/tenant; `ItemStream`/checkpoint is restartable.
- [ ] Processor is preferably stateless, with no non-idempotent side effects.
- [ ] Writer has unique keys or business-appropriate duplicate write protection.
- [ ] Avoid arbitrary `REQUIRES_NEW` inside processor/writer, especially with small DB pools.
- [ ] Retry/skip/fail are classified by exception, bounded, and observable.
- [ ] Tested errors across read/process/write/commit and crashes before/after commit.
- [ ] `JobRepository` and target DB evaluated for atomicity; reconciliation exists when resources differ.
- [ ] When using remote partitioning, timeouts, redeliveries, acks, and uncertain states are handled.
- [ ] Workers do not share mutable state or non-thread-safe connections.
- [ ] Measured chunk duration, commits/rollbacks, DB locks, pool pending waits, queue wait, and real throughput.
- [ ] Tested restarts when one worker fails while other workers have already completed.
- [ ] Runbooks exist to verify commit status and reconcile data before downstream publishing.

## 18. Runbook When a Partition Worker Fails (`FAILED`)

1. **Isolate `JobInstance`/`JobExecution`**: identify `batchId`, snapshot, worker name, and failure timestamp.
2. **Collect worker metadata**: `BatchStatus`, `ExitStatus`, `readCount`, `writeCount`, `commitCount`, `rollbackCount`, `skipCount`, and manager status.
3. **Locate the failure boundary**: failure before writer, inside writer, at commit, inside `JobRepository`, or when sending a remote reply.
4. **Reconcile the DB** by business key and partition range: committed results, missing/extra keys, anomalous checksums/values.
5. **Check out-of-transaction side effects**: outbox, broker, email, APIs, and lost acks.
6. **Verify restart preconditions**: unchanged partition names/ranges, valid input snapshot, reader checkpoints, and idempotent writer.
7. **Fix the root cause**: resolve SQL/locking issues, DB pool sizing, bad data, or retry policy—never manually force `JobRepository` to `COMPLETED`.
8. **Restart via supported Spring Batch mechanisms** once safe; monitor restarting workers.
9. **Perform final reconciliation** and allow downstream publishing only after all required data satisfies business conditions.

## 19. Practice and Self-Assessment Questions

1. The manager creates 8 partitions, and worker B fails after four successful chunks. Which transaction rolls back, and what data may remain?
2. Why can `@Transactional(REQUIRED)` inside a processor join the chunk transaction without creating a separate transaction per item?
3. If a `REQUIRES_NEW` service commits and then the chunk writer rolls back, what state might the two tables be in?
4. A remote worker commits to the DB, then the broker drops the ack. Does the worker's local transaction prevent the message from being reprocessed?
5. When a cursor reader advances to ID 800, and the chunk containing IDs 700–800 rolls back, why cannot a `lastSeenId=800` field serve as a checkpoint?
6. Why does `@StepScope` fit per-partition separate readers, yet fail to make a reader thread-safe inside a worker running multi-threaded chunks?
7. If `JobRepository` resides in DB-A and outputs go to DB-B, how would you design checks/recovery for a process crash right at the commit boundary?
8. A unique constraint prevents duplicate rows. Does that prove every `normalized_amount` is accurate?
9. When scaling workers from 4 to 16, `rollbackCount` and lock waits rise while throughput drops. Which resources should you measure and tune?
10. Write a fault-injection test where A/C commit and B fails; after restart, verify the key set and total batch checksum match the sequential baseline.

## Conclusion

**A partition worker's transaction is not a single transaction for the whole worker, much less a transaction spanning all partitions.** In chunk-oriented Spring Batch, each worker `StepExecution` executes chunks with their own commit/rollback boundaries on its thread or JVM. The manager coordinates and aggregates status; `JobRepository` persists progress, yet data across separate resources does not commit atomically by itself. Therefore, scaling partitioning safely requires three simultaneous pillars: **stable input/partition mapping, recoverable checkpoints and writers, and post-failure data reconciliation**. Test rollbacks, restarts, and uncertain commit states at target concurrency levels before deploying to production.
