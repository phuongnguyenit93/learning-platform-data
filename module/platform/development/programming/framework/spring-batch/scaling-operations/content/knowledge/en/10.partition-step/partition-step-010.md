# Late binding input from ExecutionContext in Spring Batch PartitionStep

When splitting a large dataset into multiple **partitions**, all workers may run the same `Step` definition yet must receive **different inputs**: key ranges, hash buckets, tenant IDs, filenames, or processing dates. If the reader is created as a singleton with fixed parameters, workers risk reading the exact same data; if a singleton's parameters are mutated right before each execution, threads can overwrite one another's settings.

**Late binding input from `ExecutionContext`** is how Spring Batch solves this problem: the manager creates dedicated metadata per partition, each worker receives its own `StepExecution` and `ExecutionContext`, and Spring instantiates `@StepScope` beans and resolves SpEL expressions **when the worker Step starts**, rather than at full application startup.

This lesson belongs to the **PartitionStep** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module's goal is scaling Spring Batch with multi-threaded steps, parallel steps, partitioning, and distributed models in a controlled way: measuring bottlenecks, preserving thread safety, handling retry/restart properly, and choosing parallelism suited to real resources.

**You will learn how to:**

- Distinguish `JobParameters`, `JobExecutionContext`, and a partition's **`StepExecutionContext`**.
- Trace data flow: `Partitioner` → `ExecutionContext` → worker `StepExecution` → `@StepScope` → reader/processor.
- Write Spring Batch 5.x Java configuration using SpEL to late-bind an ID range into `JdbcCursorItemReader`.
- Keep inputs non-overlapping, snapshots stable, and checkpoints/restarts accurate.
- Diagnose scope errors, wrong parameters, overlapping partitions, and the limits of late binding across threads/JVMs.

## 1. Why does PartitionStep need late binding?

Suppose `staging_orders` contains 10,000 orders pinned under `batch_id = "B2026-11"`, with key `id` from 1 to 10,000. We want four ID-range partitions:

| Partition | `startId` inclusive | `endId` exclusive | Read predicate |
| --- | ---: | ---: | --- |
| `range-000` | 1 | 2,501 | `id >= 1 AND id < 2501` |
| `range-001` | 2,501 | 5,001 | `id >= 2501 AND id < 5001` |
| `range-002` | 5,001 | 7,501 | `id >= 5001 AND id < 7501` |
| `range-003` | 7,501 | 10,001 | `id >= 7501 AND id < 10001` |

All four workers run the Java code of the same `workerStep`, yet **must not execute an unpartitioned query**. Each worker's input is the triple `batchId`, `startId`, and `endId`.

- `batchId` is shared across the whole Job: suited to `jobParameters['batchId']`.
- `startId`/`endId` belong to each partition: suited to `stepExecutionContext['startId']` and `stepExecutionContext['endId']`.
- The reader fetches these values at worker Step execution time and uses them to construct query predicates.

With **half-open** intervals `[startId, endId)`, an ID sitting on the boundary between two ranges belongs only to the right-hand range. Provided all intervals are built consistently and cover the target source range, this avoids boundary overlaps. However, **non-overlapping intervals do not automatically guarantee record completeness**: you must still filter by `batch_id`, lock source data, and check for keys falling outside the computed range.

## 2. What late binding is — and what it is not

**Early binding:** instantiating the reader when Spring initializes the `ApplicationContext`, hard-binding a file path or key range. Values can no longer vary across partitions if all workers share one reader.

**Late binding:** Spring wires a **scoped proxy** into the Step configuration. Only when an active `StepExecution` exists does the proxy resolve the actual bean and evaluate `@Value` expressions against the active context.

```mermaid
flowchart TB
    J["JobParameters\nbatchId = B2026-11"] --> M["Manager PartitionStep"]
    M --> P["Partitioner"]
    P --> C0["ExecutionContext P0\nstartId=1, endId=2501"]
    P --> C1["ExecutionContext P1\nstartId=2501, endId=5001"]
    P --> C2["ExecutionContext P2\nstartId=5001, endId=7501"]
    C0 --> S0["Worker StepExecution P0"]
    C1 --> S1["Worker StepExecution P1"]
    C2 --> S2["Worker StepExecution P2"]
    S0 --> R0["Step-scoped Reader P0"]
    S1 --> R1["Step-scoped Reader P1"]
    S2 --> R2["Step-scoped Reader P2"]
    J --> R0
    J --> R1
    J --> R2
```

In the diagram, the fourth partition behaves identically. Each worker can run on its own thread; what matters is that **each worker `StepExecution` gets the right context and reader instance**, not any specific thread name.

Late binding does **not** mean:

- The framework automatically knows how to split inputs; `Partitioner` must populate the metadata accurately.
- Inputs are re-evaluated every time `process()` runs; bean parameters are typically resolved **when the step-scoped bean is initialized**.
- Every reader field is automatically checkpointed; you must implement the `ItemStream` contract properly.
- `ExecutionContext` is a message broker or store for millions of items; it is **small, persistable metadata** for identifying and recovering work.
- You can mutate the context mid-run and expect the reader to dynamically shift ranges; doing so breaks partition stability assumptions.

## 3. Distinguishing three parameter sources

| Source | Ownership scope | Examples | When to use |
| --- | --- | --- | --- |
| `jobParameters` | `JobExecution` / `JobInstance` identity per parameter rules | `batchId`, data version, snapshot date | Shared inputs that must stay stable across execution/restart |
| `jobExecutionContext` | `JobExecution` | Shared metadata written by a prior Step | Job-wide persisted data, not per-worker mutable state |
| **`stepExecutionContext`** | **`StepExecution`** | `startId`, `endId`, `bucketId`, `inputFile` | **Worker partition-specific data** |

Common SpEL expressions in a `@StepScope` bean:

```java
@Value("#{jobParameters['batchId']}") String batchId

@Value("#{stepExecutionContext['startId']}") Long startId

@Value("#{stepExecutionContext['endId']}") Long endId

@Value("#{stepExecutionContext['inputFile']}") String inputFile

@Value("#{jobExecutionContext['dataVersion']}") String dataVersion
```

These lines illustrate **method parameters**, not a standalone Java file. Java types must match actual context values; a `Long` stored with `putLong(...)` should not be consumed as a `String` without explicit conversion.

**Never confuse manager context with worker context.** `Partitioner` produces `ExecutionContext` instances **attached to worker `StepExecution` instances**. If a `@StepScope` bean is instantiated inside the **manager `StepExecution`**, `stepExecutionContext` resolves the **manager's** context, not any partition's. Place readers/processors needing partition metadata on the **worker Step**.

### ExecutionContext is not the same as Scope

- `ExecutionContext` is **data** managed by Spring Batch that can be persisted for restart.
- `@StepScope` is the **bean lifecycle mechanism** enabling that data to be resolved per `StepExecution`.
- An `ExecutionContext` holding many keys **does not create** a new bean if the bean remains a singleton.
- A step-scoped bean **does not automatically know** which column to query unless `Partitioner` and SQL pass/use those keys.

## 4. Stages from Partitioner to ItemReader

```mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant P as Partitioner
    participant S as StepExecutionSplitter
    participant H as PartitionHandler
    participant W as Worker StepExecution
    participant R as Scoped proxy / Reader
    participant DB as Database
    M->>S: Create/select partitions to execute
    S->>P: partition(gridSize) when creating partition set
    P-->>S: Map<String, ExecutionContext>
    S-->>M: Worker StepExecutions and contexts
    M->>H: handle(worker StepExecutions)
    H->>W: Execute one worker Step
    W->>R: First access to @StepScope bean
    R->>R: Resolve jobParameters and stepExecutionContext
    R->>DB: SQL with batchId, startId, endId
    DB-->>R: Items in range
    W-->>H: BatchStatus / ExitStatus / counts
    H-->>M: Worker result
    Note over M,DB: Manager aggregates status; does not create a global transaction
```

Exact ordering can differ between local and remote handlers or during restarts; the diagram depicts **data responsibilities**, not thread-scheduling guarantees. What must hold is that when a worker reader opens, the worker's context already holds the required partition metadata.

A **stable partition name** such as `range-000` lets Spring Batch correlate reruns with the exact slice of work. Thread names like `pool-1-thread-3` are ephemeral and **must never be used as partition keys**.

## 5. Practical example: creating four ID-range partitions

Java 17+, Spring Batch 5.x, JDBC/PostgreSQL example. Assumptions:

- Source table `staging_orders(batch_id, id, amount)`.
- Dataset for `batchId` is frozen and immutable throughout the `JobInstance`.
- `id` is a deterministic sort key within each `batchId`; gaps in `id` are fine as long as ranges cover everything.
- Target table `processed_orders(batch_id, order_id, amount)` has a matching unique key.
- Job parameter `batchId` is a non-empty string.

### 5.1. Input/output models

```java
import java.math.BigDecimal;

public record RawOrder(long id, BigDecimal amount) {}

public record ProcessedOrder(
        String batchId, long id, BigDecimal amount) {}
```

When placing into a Java project, put each `public record` in its own corresponding file. Keeping the model simple highlights the partitioning mechanics; the framework imposes no special requirements on `record` types.

### 5.2. Partitioner: creating half-open ranges with stable names

```java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class FixedRangePartitioner implements Partitioner {

    private final long minIdInclusive;
    private final long maxIdExclusive;
    private final int partitionCount;

    public FixedRangePartitioner(
            long minIdInclusive, long maxIdExclusive, int partitionCount) {
        long total = Math.subtractExact(maxIdExclusive, minIdInclusive);
        if (total <= 0 || partitionCount <= 0 || total < partitionCount) {
            throw new IllegalArgumentException("Invalid fixed partition plan");
        }
        this.minIdInclusive = minIdInclusive;
        this.maxIdExclusive = maxIdExclusive;
        this.partitionCount = partitionCount;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        // Fix logical slice count per JobInstance; gridSize is only a hint.
        long total = maxIdExclusive - minIdInclusive;
        long baseSize = total / partitionCount;
        long remainder = total % partitionCount;
        long start = minIdInclusive;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (int i = 0; i < partitionCount; i++) {
            long size = baseSize + (i < remainder ? 1 : 0);
            long end = start + size;

            ExecutionContext context = new ExecutionContext();
            context.putLong("startId", start);
            context.putLong("endId", end);

            String partitionName = String.format(
                    Locale.ROOT, "range-%03d", i);
            result.put(partitionName, context);

            start = end;
        }
        return result;
    }
}
```

Example creating a plan:

```java
FixedRangePartitioner p = new FixedRangePartitioner(
        1L, 10_001L, 4);

Map<String, ExecutionContext> ranges = p.partition(4);
// range-000: [1, 2501)
// range-001: [2501, 5001)
// range-002: [5001, 7501)
// range-003: [7501, 10001)
```

**Why does the constructor take a fixed `partitionCount` instead of relying entirely on `gridSize`?** For restarts, the logical partition count and name→range mapping must stay stable for the same `JobInstance`. Concurrent thread count can be tuned independently, yet **the committed data split must not be arbitrarily changed**. In production systems, `minIdInclusive`, `maxIdExclusive`, and `partitionCount` should come from a **durably persisted snapshot/partition plan**, or strictly controlled immutable `JobParameters`.

Do not hard-code `1..10001` across production batches. If data includes tenants or time-based partitions, the plan must also pin tenant/date/version per the data contract.

### 5.3. Verifying disjointness and coverage

Suppose ranges are created as above:

\[
P_i = \{x \mid start_i \le x < end_i\}
\]

With `end_i = start_{i+1}`, adjacent pairs never overlap. If the first interval starts at `minIdInclusive` and the last interval ends at `maxIdExclusive`, the union of intervals covers **the entire selected ID domain**.

However, "covering the ID domain" does not automatically imply:

- `minIdInclusive`/`maxIdExclusive` came accurately from the batch snapshot.
- SQL includes the right `batch_id` and business filters.
- No rows were inserted or deleted after checkpoints were saved.
- The writer neither duplicates nor drops data on transaction failures.

Those conditions must be verified separately.

## 6. A @StepScope bean receiving an ID range via SpEL

The most important step is declaring the reader **step-scoped**. `@StepScope` allows the `@Bean` method to be late-bound once a worker `StepExecution` is active.

```java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcCursorItemReader<RawOrder> rangeOrderReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endId']}") Long endId) {

    if (batchId == null || batchId.isBlank()
            || startId == null || endId == null
            || startId >= endId) {
        throw new IllegalArgumentException(
                "Missing or invalid partition input");
    }

    return new JdbcCursorItemReaderBuilder<RawOrder>()
            .name("rangeOrderReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, amount
                FROM staging_orders
                WHERE batch_id = ?
                  AND id >= ?
                  AND id < ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchId);
                ps.setLong(2, startId);
                ps.setLong(3, endId);
            })
            .rowMapper((rs, rowNum) -> new RawOrder(
                    rs.getLong("id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
```

Key takeaways:

1. `@StepScope` binds the bean to the **worker `StepExecution`** and lets Spring inject a proxy when assembling the Step.
2. `jobParameters['batchId']` is the Job's **shared** parameter.
3. `stepExecutionContext['startId']` and `['endId']` come from the `ExecutionContext` created by `Partitioner` for the **active partition**.
4. The reader is constructed with the **partition's immutable parameter tuple**, so no setter is needed to swap ID ranges between workers.
5. `.saveState(true)` enables state persistence on `JdbcCursorItemReader` for restarts; it does **not** guarantee clean restarts if inputs mutate or checkpoints fall outside proper transaction boundaries.
6. `ORDER BY id` requires a deterministic order. If `id` is not unique within `batch_id`, add a tie-breaker column for a stable sort.
7. SQL parameters use `PreparedStatement`, avoiding string concatenation in `WHERE` clauses.

**Important note on bean return type:** declare a return type that exposes `ItemStream` for stateful readers (e.g., `JdbcCursorItemReader<RawOrder>`), rather than declaring only `ItemReader<RawOrder>`, which can prevent the framework from recognizing `open/update/close` lifecycle callbacks in some scoped-proxy/Step setups. When using custom streams/listeners, register required interfaces/callbacks explicitly per your configuration.

### If @StepScope is forgotten

```java
// Anti-pattern: singleton bean whose parameter requires StepExecutionContext.
@Bean
public JdbcCursorItemReader<RawOrder> incorrectReader(
        @Value("#{stepExecutionContext['startId']}") Long startId) {
    // ...
}
```

A singleton is typically created when no `StepExecution` is active, causing expressions to fail resolution or binding to occur at the wrong lifecycle stage. Never work around this by putting `startId` in a static field mutated before submitting workers; concurrent partitions will race on that field.

## 7. Does the Processor need @StepScope?

**Not necessarily.** If an `ItemProcessor` performs only stateless transformations without partition metadata, a thread-safe singleton bean can suffice.

If the processor needs a `JobParameter` or per-partition config, late binding works just like on the reader. For example, attaching the shared `batchId` to outputs:

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public ItemProcessor<RawOrder, ProcessedOrder> rangeOrderProcessor(
        @Value("#{jobParameters['batchId']}") String batchId) {

    if (batchId == null || batchId.isBlank()) {
        throw new IllegalArgumentException("Missing batchId");
    }

    return item -> new ProcessedOrder(
            batchId,
            item.id(),
            item.amount());
}
```

This is a **stateless per-item lambda** closing over the bean instance's `batchId`. `@StepScope` can resolve it when the worker runs; if `batchId` is already supplied via another immutable config or the processor does not need it, this scope may be unnecessary.

If the processor also needs `stepExecutionContext['tenantId']` or `['factor']`, `Partitioner` must place that key into **every context** and the processor must inject it with `@Value` using the exact name and type. Per-partition configuration should be kept `final` or read-only, never stored on a mutable singleton.

**Do not confuse Step scope with thread scope:** in a **multi-threaded step** where multiple threads process chunks of **the same `StepExecution`**, they still share the same `@StepScope` bean. With **local partitioning**, each worker partition normally has its own `StepExecution`, so step scope isolates reader state. Even then, injected singleton services/repositories/caches can still be shared across workers and must be thread-safe.

## 8. Writer and Worker Step: closing the data loop

To see the end-to-end flow clearly, let us add a JDBC writer consuming `ProcessedOrder`. PostgreSQL example with unique key `(batch_id, order_id)` so reruns do not create duplicate rows:

```sql
CREATE TABLE processed_orders (
    batch_id varchar(80) NOT NULL,
    order_id bigint NOT NULL,
    amount numeric(18, 2) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);
```

```java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
public JdbcBatchItemWriter<ProcessedOrder> rangeOrderWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<ProcessedOrder>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO processed_orders(batch_id, order_id, amount)
                VALUES (?, ?, ?)
                ON CONFLICT (batch_id, order_id)
                DO UPDATE SET amount = EXCLUDED.amount
                """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setString(1, item.batchId());
                ps.setLong(2, item.id());
                ps.setBigDecimal(3, item.amount());
            })
            .build();
}
```

`ON CONFLICT` is PostgreSQL syntax; the real table must have the matching constraint. Upsert supports idempotency when **each order has one current state**, yet is unsuitable if business rules require appending events, writing history, or accumulating amounts per run. When multiple partitions write to the same target table, prove business keys do not intersect and that transactions/writers are genuinely safe under expected concurrency.

The Worker Step wires the step-scoped reader and processor above:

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
        JdbcCursorItemReader<RawOrder> rangeOrderReader,
        ItemProcessor<RawOrder, ProcessedOrder> rangeOrderProcessor,
        JdbcBatchItemWriter<ProcessedOrder> rangeOrderWriter) {

    return new StepBuilder("workerStep", jobRepository)
            .<RawOrder, ProcessedOrder>chunk(200, transactionManager)
            .reader(rangeOrderReader)
            .processor(rangeOrderProcessor)
            .writer(rangeOrderWriter)
            .build();
}
```

When Spring builds `workerStep`, the reader and processor are injected as **scoped proxies**. When each worker partition executes, the proxy resolves the real target from the active `StepExecution`.

`chunk(200, transactionManager)` transactions are managed **per chunk**; partitions have no global shared transaction. If partition 2 fails after committing three chunks, data committed by partitions 0, 1, and 3 is not rolled back just because worker 2 failed.

## 9. Manager Step and concurrency

Example manager using a `TaskExecutor` to run up to four worker partitions concurrently. `FixedRangePartitioner` still creates four logical partitions, while `gridSize` on the builder acts as an orchestration hint.

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public FixedRangePartitioner fixedRangePartitioner() {
    // Fixed demo plan for input [1, 10001).
    return new FixedRangePartitioner(1L, 10_001L, 4);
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
    return executor;
}

@Bean
public Step managerStep(
        JobRepository jobRepository,
        Step workerStep,
        FixedRangePartitioner fixedRangePartitioner,
        ThreadPoolTaskExecutor partitionExecutor) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner(workerStep.getName(), fixedRangePartitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(partitionExecutor)
            .build();
}
```

In a real application, place these `@Bean` methods in a `@Configuration` class alongside beans for reader/processor/writer/Job. The sample config illustrates architecture; choose range plans from real data and persist the plan reliably for the right `JobInstance`.

**`gridSize` differs from `partitionCount` and `maxPoolSize`:**

| Concept | Meaning in the example | When changed |
| --- | --- | --- |
| `partitionCount=4` in `FixedRangePartitioner` | Logical slice count, names, and boundaries | **Never change** when restarting the same `JobInstance` |
| `gridSize(4)` | Hint for splitter/partitioner/handler per config | Not a hard cap for custom `Partitioner` implementations by default |
| `maxPoolSize=4` | Cap on worker threads in this specific executor | Can tune execution capacity without changing data splits, if handler logic allows |
| `queueCapacity=8` | Task queue slots in the executor | Only absorbs bursts; adds zero DB capacity |

For very large datasets, separate **logical partition count** (e.g., 64 or 256) from **concurrent worker count** (e.g., 8) to improve load balance and partial restarts. However, too many tiny partitions inflate `StepExecution`, `JobRepository`, and orchestration overhead; benchmark against real workloads.

## 10. What should a partition's Context contain?

Each `ExecutionContext` should hold **minimal metadata** sufficient to stably identify the slice of work.

| Key | Suggested type | Purpose | Note |
| --- | --- | --- | --- |
| `startId` | `long` | Lower range bound | Inclusive |
| `endId` | `long` | Upper range bound | Exclusive |
| `bucketId` | `int` | Hash bucket | Hash algorithm and bucket count must be locked |
| `tenantId` | `String` | Tenant restriction | Do not mix up with another partition's tenant |
| `inputFile` | `String` | Source path for file reader worker | File and content must stay stable; validate paths |
| `snapshotVersion` | `String` | Snapshot / version verification | Never re-fetch "latest" on restart |
| `outputFile` | `String` | Per-partition output file | Avoid multiple writers writing the same file |
| `partitionLabel` | `String` | Logging/reconciliation and tracing | Do not use as key if unstable |

**Never store entire item lists or sensitive payloads** in `ExecutionContext`. Contexts are typically serialized into `JobRepository`, so large objects, serializer-incompatible types, or secrets cause performance, restart, and security issues. Prefer numbers, strings, and simple values that serialize cleanly across worker versions.

Never store JDBC `Connection`, `ResultSet`, `InputStream`, Spring beans, or non-recoverable objects in context. Context holds **work descriptors**; readers open needed resources within the worker lifecycle.

### File-based partition example

For each input file at a fixed path, `Partitioner` can create:

```java
ExecutionContext fileContext = new ExecutionContext();
fileContext.putString("inputFile", "/data/import/B2026-11/orders-01.csv");
fileContext.putString("fileChecksum", "sha256:<fixed-checksum>");
```

A `@StepScope` worker can late-bind the file:

```java
@Bean
@StepScope
public FlatFileItemReader<RawOrder> fileReader(
        @Value("#{stepExecutionContext['inputFile']}") String inputFile) {
    return new FlatFileItemReaderBuilder<RawOrder>()
            .name("partitionFileReader")
            .resource(new FileSystemResource(inputFile))
            .delimited()
            .names("id", "amount")
            .fieldSetMapper(fieldSet -> new RawOrder(
                    fieldSet.readLong("id"),
                    fieldSet.readBigDecimal("amount")))
            .saveState(true)
            .build();
}
```

This is a **standalone variant** compared to the previous JDBC reader: you need proper imports for `FlatFileItemReader`, `FlatFileItemReaderBuilder`, and `FileSystemResource`, and must pick a reader suited to the real data. If the file is missing at that path or its contents change before restart, syntactically valid late binding still cannot guarantee correctness.

For remote workers, a local path `/data/import/...` must resolve **on the worker host**, not just on the manager. Typically use shared storage URIs, or verify matching mounts and access permissions.

## 11. JobInstance identity and stability across restarts

Late binding ensures workers **receive the assigned input**, yet does not replace the need for a stable partitioning plan.

### 11.1. Never recompute ranges over live mutating data on restart

Suppose a job first processes orders with IDs 1 through 10,000, split into four ranges. Later 2,000 more orders are inserted; if restarting recomputes ranges using the new `MAX(id)`, `range-001` can shift from `[2501,5001)` to a different interval. Then:

- An old partition name represents different data.
- Old partition checkpoint metadata gets applied to a different set of items.
- Some IDs can be missed or processed twice.
- A previously `COMPLETED` worker can be skipped even though the shifted range now holds unprocessed items.

**Solution:** pin the source snapshot and partition plan per `JobInstance`. Either store the plan in a versioned coordination table, or ensure the same batch-identifying `JobParameters` reproduce the **exact** same algorithm and bounds.

### 11.2. Never change bucket count on restart

With hash-based partitioning:

\[
bucketId = \operatorname{floorMod}(hash(key), bucketCount)
\]

If `bucketCount` changes from 8 to 16, most keys move buckets; even though `bucket-003` keeps the same name, its dataset no longer matches. Persist and preserve the exact hash algorithm, key charset/normalization, and `bucketCount` for the same `JobInstance`.

### 11.3. Restart is not simply re-running everything from scratch

Spring Batch persists `JobExecution`/`StepExecution` status and `ExecutionContext`. When restarting through supported mechanics, already completed partitions can be skipped while incomplete partitions re-run or resume from checkpoints depending on status and configuration.

Therefore, combine:

1. Stable partition names and data ranges.
2. Readers implementing `ItemStream`/checkpoint contracts properly.
3. Immutable source data or isolated snapshots.
4. Idempotent writers for cases where items/chunks are reprocessed.
5. Durable `JobRepository` metadata; never manually edit status via SQL.

An `ExecutionContext` with accurate `startId/endId` still cannot guarantee restartability if the reader checkpoints on an unstable sort order or the writer commits via a separate resource.

## 12. Transactions and thread safety of late-bound readers

With **local partitioning**, each worker `StepExecution` typically has its own `@StepScope` reader. Each worker runs chunks and commits/rolls back within the worker Step's transaction; **there is no global transaction** spanning all partitions or all workers.

```mermaid
flowchart TB
    M["Manager Step"] --> W0["Worker P0\nReader P0, StepExecution P0"]
    M --> W1["Worker P1\nReader P1, StepExecution P1"]
    W0 --> A["Chunk 1: transaction A1"]
    W0 --> B["Chunk 2: transaction A2"]
    W1 --> C["Chunk 1: transaction B1"]
    W1 --> D["Chunk 2: transaction B2"]
    A --> DB["Shared DB / target table"]
    B --> DB
    C --> DB
    D --> DB
```

Worker P1 failing **does not roll back** chunks already committed by P0. Meanwhile, two workers can still share singleton services, writers, caches, datasources, or target tables; those dependencies must be audited separately for thread safety and transactions.

### Scope is not synchronization

- `@StepScope` creates one bean per `StepExecution`, **not per thread or per chunk**.
- If a worker Step enables multi-threaded chunking internally, multiple threads can share **the same step-scoped reader**.
- `JdbcCursorItemReader` and many stateful readers should not be called concurrently without an appropriate contract and testing.
- `@JobScope` creates beans per `JobExecution`, unsuitable for holding per-worker mutable configuration within the same Job.

When parallelism is needed, an architecture with **one dedicated reader per partition and sequential chunk processing within each worker Step** is generally much easier to verify for checkpoints than sharing one stateful reader across threads.

### Transaction managers and non-atomic cross-system outputs

`JdbcCursorItemReader` can use a separate connection for its cursor while the writer uses another datasource/transaction. Never assume input reads, output writes, and `JobRepository` saves commit atomically simply because they reside in one Step. Verify how readers/writers participate in transactions, isolation levels, connection pools, and checkpoints in the real application.

If the processor calls an API or the writer emits messages outside the DB transaction, retries/restarts can duplicate side effects. Use unique keys/idempotency or outbox/ack protocols per business requirements.

## 13. What to do when input does not match context?

Suppose worker `range-002` has `startId=5001` and `endId=7501`, yet a query returns item ID 9,000. That is an out-of-bounds bug and must not be processed silently. You can add a simple validation check in a processor or reader, especially during rollout.

```java
@Bean
@StepScope
public ItemProcessor<RawOrder, RawOrder> assertPartitionRange(
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endId']}") Long endId) {

    if (startId == null || endId == null || startId >= endId) {
        throw new IllegalArgumentException("Invalid range");
    }

    return item -> {
        if (item.id() < startId || item.id() >= endId) {
            throw new IllegalStateException(
                    "Out-of-range order id=" + item.id());
        }
        return item;
    };
}
```

This is a **standalone validation processor option**; do not wire it directly alongside `rangeOrderProcessor` in the worker Step example without a composite processor or suitable pipeline setup. The goal is early detection of partitioning bugs, not replacing a proper `WHERE` clause.

With `tenantId`-based partitioning, verify each item's tenant matches the tenant bound in `ExecutionContext`. For jobs demanding strict data integrity, failing fast on context mismatches is safer than attempting to patch bounds mid-Job.

### When keys are missing

Never substitute `null` with default bounds like `Long.MIN_VALUE`/`Long.MAX_VALUE` just to let the reader continue, as that can cause a worker to **scan the entire table**. Always validate required keys when the bean is created or before the reader opens.

Common mistakes:

- Partitioner puts key `minId`, while reader reads `startId`.
- Partitioner calls `putInt("startId", ...)` while the bean expects another type without tested conversion.
- `@Value` points to `jobExecutionContext` when the value lives only in the **worker's step context**.
- Job launches without passing `batchId`; SQL receives null and returns 0 rows.
- Actual `StepExecution` name differs from assumptions, complicating log tracing.
- Calling a scoped bean's factory method directly outside the Spring container bypasses proxy lifecycle.

## 14. Differences between local and remote partitioning

Late binding plays a similar role in **remote partitioning**, though metadata transport and infrastructure must be designed properly.

| Factor | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Worker location | Threads inside the same JVM | One or more separate processes/JVMs |
| Partition `ExecutionContext` | Attached to local worker `StepExecution` | Must be delivered/recovered via worker mechanism and `JobRepository` |
| `@StepScope` | Resolves in the worker thread's Step context | Resolves in the Step context **on the worker JVM** |
| DataSource/config | Can share the `ApplicationContext` | Worker has its own datasource, beans, transaction manager, and permissions |
| File paths | Same local filesystem | Path/URI must be reachable from the target worker |
| Error coordination | Executor/handler and `JobRepository` | Adds network, broker, timeouts, and redelivery |
| Restart | Per-partition metadata + checkpoints | Metadata + checkpoints plus uncertain message state handling |

**Never send a `JdbcCursorItemReader`/`Connection` instance from manager to remote worker.** Only transfer work-identifying metadata (or references to persisted metadata); the real reader bean is instantiated inside the worker context.

When using remote chunking (manager reads/splits chunks and sends items to workers), reader placement and data transport differ from remote partitioning. Do not assume the term "worker" carries identical responsibilities across both architectures.

## 15. Testing late binding per partition

Test `FixedRangePartitioner` logic in isolation first, then test step-scoped beans and database results. Do not test only SpEL syntax while skipping real data checks.

### 15.1. Unit testing the partition plan

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FixedRangePartitionerTest {

    @Test
    void rangesAreStableDisjointAndCoverInput() {
        var partitioner =
                new FixedRangePartitioner(1L, 10_001L, 4);
        var result = partitioner.partition(4);

        assertEquals(4, result.size());
        assertEquals(1L,
                result.get("range-000").getLong("startId"));
        assertEquals(2_501L,
                result.get("range-000").getLong("endId"));
        assertEquals(2_501L,
                result.get("range-001").getLong("startId"));
        assertEquals(10_001L,
                result.get("range-003").getLong("endId"));

        assertEquals(result.keySet(),
                partitioner.partition(8).keySet());
    }
}
```

This test verifies sample boundaries and stable names. For production systems, add property-based tests over the whole domain: zero overlaps, zero empty intervals, and total span matching the input domain.

### 15.2. Integration testing with fixed data

Launch the Job with `batchId="B2026-11"` and matching snapshot data. Verify:

1. The manager creates exact four worker `StepExecution` instances named `workerStep:range-000` ... `workerStep:range-003` per current configuration.
2. Each worker receives the right `ExecutionContext` and its reader only reads IDs inside its range.
3. No input ID appears in two workers simultaneously; the combined key set equals the expected input set.
4. Each worker has matching `readCount`/`writeCount` and status; the manager aggregates sensibly.
5. `processed_orders` matches the sequential baseline in both keys and values.
6. When one worker fails on a middle chunk, already committed work is not lost; restarting completes the remainder with zero duplicates.

If using `spring-batch-test`, you can use `StepScopeTestUtils` or version-matched step-scope test utilities to mock `StepExecution`/`ExecutionContext` and test individual beans; however, **only an integration test running a real Job/`PartitionStep`** proves worker context, transactions, and checkpoints work together properly.

### 15.3. Test matrix

| Scenario | Bug it can uncover | Expectation |
| --- | --- | --- |
| Missing `startId` or `endId` | Partitioner failed to supply metadata | Fails clearly without scanning entire table |
| `startId >= endId` | Invalid range | Errors out before reader runs |
| Two overlapping ranges | Partitioning plan bug | Test flags duplicate/bad mapping |
| One range has zero rows | Sparse data distribution | Worker can be `COMPLETED` with 0 reads; totals reconciled |
| Run with 1 and 4 workers | Race in beans/dependencies | Identical outputs and checksums |
| Reader reopens after rollback | Inconsistent state/checkpoint | Cleanly reprocesses uncommitted portion |
| Kill JVM before/after commit | Metadata and target data out of sync | Idempotency and safe restart recovery |
| Mutate input snapshot between restarts | Shifting partitions | Violation detected; never runs blindly |
| Change `gridSize` while keeping plan | Confusing concurrency with `partitionCount` | Logical names/ranges stay unchanged |
| Remote worker cannot find file | Path only exists on manager | Error surfaced; shared storage configured |
| Partitioner creates hot partitions | Data skew | Measure per-partition duration; adjust plan in new job |

### Queries for missing/duplicate IDs (PostgreSQL)

```sql
-- Check output keys not belonging to the batch snapshot.
SELECT o.order_id
FROM processed_orders o
LEFT JOIN staging_orders s
  ON s.batch_id = o.batch_id
 AND s.id = o.order_id
WHERE o.batch_id = :batchId
  AND s.id IS NULL;

-- Check source keys with no output yet.
-- Use directly only when every input must produce exactly one output.
SELECT s.id
FROM staging_orders s
LEFT JOIN processed_orders o
  ON o.batch_id = s.batch_id
 AND o.order_id = s.id
WHERE s.batch_id = :batchId
  AND o.order_id IS NULL;

-- Check total count and total amount for the batch.
SELECT COUNT(*) AS output_count, SUM(amount) AS output_amount
FROM processed_orders
WHERE batch_id = :batchId;
```

If the processor filters, skips, or aggregates, adjust reconciliation to business rules. A table with a unique key never contains duplicate key rows, yet can still have **missing keys or wrong amounts** from incorrect input ranges.

## 16. Measuring performance and bottlenecks

Late binding only ensures **each worker gets the right data**; it does not make the database faster. When raising partition count or concurrent workers, monitor:

| Area | Metrics to track | Signals |
| --- | --- | --- |
| Partition | Count, status, p95/p99 duration, items per partition | Skewed ranges or one very slow worker |
| Worker / executor | Active threads, queue depth/wait, rejected tasks | Full queue or insufficient workers |
| Database | Connection pool pending, lock waits, query latency, I/O | DB limit reached |
| Chunk | Commit/rollback counts, chunk latency | Overly large transactions or repeated errors |
| Reader | Read latency, cursor/open time, throughput | Range query missing an index |
| Writer | Write latency, deadlocks, upsert conflicts | Destination write contention |
| Restart | Partitions needing rerun, retry counts | Recovery doing excessive rework |
| Reconciliation | Missing/duplicate IDs, checksums, amount totals | Scaling introducing data corruption |

For `WHERE batch_id=? AND id>=? AND id<? ORDER BY id`, an index on `(batch_id, id)` typically deserves inspection. Measure real query plans, because partitioning cannot fix an I/O-heavy full scan as worker count grows.

### Even ID ranges do not guarantee even data distribution

Four intervals of width 2,500 IDs can contain vastly different row counts if IDs are sparse or one region holds heavier items. The partition with the most items or heaviest work determines Job completion time.

Consider:

- Creating more logical partitions than worker threads to reduce skew, while keeping names/mappings fixed throughout the `JobInstance`.
- Building ranges from record-count histograms/snapshots rather than ID width alone.
- Partitioning by tenant/bucket when it fits data and avoids key contention.
- Separating CPU-heavy and I/O-heavy workloads if sharing a pool causes resource starvation.

Never swap the partitioning algorithm between **initial run and restart** as an ad-hoc fix for skew; to change strategy, plan a new `JobInstance` and handle prior data cleanly.

## 17. Common configuration mistakes

| Mistake | Symptom | Mitigation |
| --- | --- | --- |
| Missing `@StepScope` on reader using step context SpEL | Bean resolution failure or all workers get wrong input | Put scope on `@Bean`, inject via Spring |
| Using `jobParameters['startId']` for partition bounds | Every worker gets identical bounds | Use `stepExecutionContext['startId']` |
| Partitioner sets `fromId` while reader reads `startId` | Null binding, reader fails | Standardize context schema and validate |
| Mutating singleton field before dispatching workers | Race condition; partitions share settings | Constructor-style config via step-scoped bean |
| Calling factory method directly instead of via container | No scoped proxy or active Step context | Let Spring inject bean into worker Step |
| Treating `@StepScope` like thread scope | Multi-threaded Step still shares state | Audit concurrency; pick proper partitioning |
| Changing buckets/ranges on restart | Reassigned IDs, invalid checkpoints | Lock partition plan, snapshot, and stable names |
| Using `<= endId` on all adjacent ranges | Boundary ID processed twice | Use half-open intervals `[start,end)` |
| Filtering by range only, forgetting `batch_id` | Reads data from other batches | Include `batchId` in SQL and test |
| Allowing source mutations during execution | Restart fails to reproduce exact run | Snapshot/version/pin input data |
| Two writers writing to the same file | Interleaved lines or corrupted file | One output per partition, merge afterward |
| Storing large/sensitive objects in context | Repository bloat, serializer errors, data leaks | Store only simple, safe metadata |
| Remote worker receives manager's local path | Source file not found | Use shared storage and valid worker paths |
| Ignoring DB pool when adding workers | Connection waits, timeouts, throughput drop | Tune total concurrency against resources |
| Trusting `BatchStatus.COMPLETED` alone | Misses gaps, duplicates, wrong values | Reconcile output data |

## 18. Production checklist: late binding from ExecutionContext

- [ ] Manager creates a dedicated `ExecutionContext` for **every worker partition** to run.
- [ ] Partition names, range/bucket/tenant plans, and input snapshot remain stable across the `JobInstance`.
- [ ] Keys/types `startId`, `endId`, `bucketId`, `inputFile` are standardized and validated fail-fast.
- [ ] Reader beans needing partition data use `@StepScope`; bindings resolve inside the worker `StepExecution`.
- [ ] `jobParameters`, `jobExecutionContext`, and `stepExecutionContext` are cleanly distinguished.
- [ ] Readers support `ItemStream`/checkpoints properly with stable names across restarts.
- [ ] Query predicates/input sources match partition bounds with zero overlapping reads.
- [ ] Partition ranges cover the entire required dataset with no boundary gaps.
- [ ] `@StepScope` is not mistaken for per-thread bean creation; shared dependencies are audited for thread safety.
- [ ] Writers enforce business keys/idempotency suited to retries and restarts.
- [ ] No credentials, large payloads, or non-serializable resources are stored in `ExecutionContext`.
- [ ] For file inputs, path/URI and checksum/snapshot are reachable from actual worker JVMs.
- [ ] Missing keys, wrong types, empty ranges, and mutating sources have been failure-tested.
- [ ] Rollbacks, worker crashes, restarts, and key/checksum/output reconciliation have been tested.
- [ ] DB connection pool, locks, throughput, and per-partition duration skew have been measured.
- [ ] Runbooks exist to investigate failed partitions and block publishing until data reconciliation passes.

## 19. Exercises and self-check questions

1. Why is a singleton `JdbcCursorItemReader` holding a mutable `startId` field unsuitable when four partitions run concurrently?
2. Inside `@StepScope`, is `stepExecutionContext['startId']` read from the manager's context or the worker's context? Why?
3. If `gridSize=8` while `FixedRangePartitioner` fixes four parts, how many logical partitions exist? Are eight concurrent workers guaranteed?
4. Why are half-open intervals `[startId,endId)` easier to keep boundary-safe than `BETWEEN start AND end` across adjacent slices?
5. A Job restarts and `MAX(id)` on the source table grew. What can go wrong if the `Partitioner` recomputes ranges?
6. Does `@StepScope` guarantee one reader instance **per thread** inside a multi-threaded Step?
7. When receiving an input file path from `ExecutionContext`, what conditions must a remote worker satisfy to read the right file?
8. A worker fails after committing three chunks. Does properly late-binding the range guarantee the writer will not write duplicates after restart?
9. Four ranges each span 2,500 IDs, yet one worker takes 10x longer. Which metrics distinguish data skew from a database bottleneck?
10. Design an integration test verifying every input ID of `batchId` goes to exactly one partition and post-restart output matches the sequential baseline.

## Conclusion

**Late binding input from `ExecutionContext` is the link connecting the manager's partition plan to the reader/processor inside each worker `StepExecution`.** `Partitioner` must define accurate, stable slices; `@StepScope`/SpEL ensures each worker receives its metadata at runtime. This mechanism alone does not solve thread synchronization, cross-partition transactions, checkpoints, or idempotency. To scale Spring Batch safely, lock the input snapshot, verify non-overlapping ranges, test restarts, and reconcile final data at your target concurrency level.
