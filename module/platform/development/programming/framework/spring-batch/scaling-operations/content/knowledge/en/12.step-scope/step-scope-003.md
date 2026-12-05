# `@StepScope` for Partitioned Readers in Spring Batch

## Learning Objectives

After completing this lesson, you will be able to:

- Explain why each partition needs an independent stateful reader and how `@StepScope` solves that problem.
- Pass per-partition data boundaries from `StepExecutionContext` into a reader using **late binding**.
- Configure a job with a manager step, worker step, `Partitioner`, and multiple readers running concurrently on a single JVM.
- Distinguish `StepExecution` isolation from thread safety; recognize risks around restarts, mutable source data, database connections, and duplicate writes.
- Diagnose common errors when introducing `@StepScope` into a partitioning flow.

## 1. The Problem: One Worker Step, Multiple Data Domains

For large workloads, Spring Batch can split a record set into multiple **partitions**. Each partition is a separate execution of the same **worker step**, with its own `StepExecution` and `ExecutionContext`. A **manager step** creates or coordinates the partitions; workers can run concurrently depending on the `PartitionHandler` and deployment resources.

For example, a `source_order` table has IDs from `1` to `1_000_000`. We split it into four non-overlapping ranges; the upper bound is **exclusive** by convention:

| Partition | `startId` (inclusive) | `endId` (exclusive) | SQL Condition |
| --- | ---: | ---: | --- |
| `partition0` | 1 | 250001 | `id >= 1 AND id < 250001` |
| `partition1` | 250001 | 500001 | `id >= 250001 AND id < 500001` |
| `partition2` | 500001 | 750001 | `id >= 500001 AND id < 750001` |
| `partition3` | 750001 | 1000001 | `id >= 750001 AND id < 1000001` |

Each worker must read **only its assigned ID range**, rather than reading the entire table and filtering in the processor. Meanwhile, cursor- or paging-style readers maintain state such as current position, items read count, and recovery state; sharing a single reader instance can overwrite state or produce incorrect reads during concurrent execution.

```mermaid
flowchart TD
    J[Job] --> M[Manager step]
    M --> P[Partitioner creates ExecutionContext]
    P --> A[workerStep:partition0]
    P --> B[workerStep:partition1]
    P --> C[workerStep:partition2]
    P --> D[workerStep:partition3]
    A --> R0[Reader @StepScope: range 0]
    B --> R1[Reader @StepScope: range 1]
    C --> R2[Reader @StepScope: range 2]
    D --> R3[Reader @StepScope: range 3]
```

In the Spring Batch scaling module, partitioning is an important option whenever a read/write step can be divided into independent slices. `@StepScope` is the mechanism ensuring each worker step execution receives a reader configuration tailored to that partition.

## 2. What Scope Does `@StepScope` Actually Create?

`@StepScope` is a Spring Batch scope tied to a **`StepExecution`**. When you declare a reader bean with `@StepScope`:

1. Spring injects a **scoped proxy** into the singleton `Step` configuration; there is no need to instantiate the real reader at application startup.
2. When the worker step executes, Spring Batch activates the context of the current `StepExecution`.
3. The first access to the reader within that context instantiates the real reader and evaluates `@Value` expressions.
4. Another partition with a different `StepExecution` receives **its own reader instance**, with its own parameters and state.

The key point is **one reader per `StepExecution`**, not one reader per record, per chunk, or automatically one reader per thread. In standard partitioning, each partition corresponds to one `StepExecution`, so this isolation matches the problem well.

| Declaration Style | Is partition data available at bean creation? | Consequence for stateful readers |
| --- | --- | --- |
| Regular singleton `@Bean` | No `StepExecutionContext` at bean creation time | Prone to sharing state across partitions if holding a single real reader |
| `@Bean` + `@StepScope` | Yes, while the worker is running | Creates a dedicated reader and binds partition-specific parameters per `StepExecution` |
| `@JobScope` | Has job context, but lacks per-partition boundaries | Unsuitable for creating distinct readers per `StepExecutionContext` |

`@StepScope` addresses lifecycle and late binding. It does **not** automatically make a shared object thread-safe. If inside the reader you still reference a `static` counter, a shared mutable cache, or an unsafe singleton delegate, state can still collide.

## 3. How Does Data Flow From `Partitioner` to the Reader?

`Partitioner.partition(gridSize)` returns a `Map<String, ExecutionContext>`: keys are partition names, values are data for the workers. For example:

```java
ExecutionContext context = new ExecutionContext();
context.putLong("startId", 250001L);
context.putLong("endId", 500001L);
partitions.put("partition1", context);
```

Spring Batch attaches this `ExecutionContext` to the corresponding worker's `StepExecution`. The reader bean retrieves it via Spring Expression Language (SpEL):

```java
@Bean
@StepScope
JdbcCursorItemReader<OrderRow> partitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endId']}") Long endId) {
    // Bean is created while the worker StepExecution is active.
    // startId/endId belong to the current partition.
    // ...
}
```

Three commonly confused value sources:

- `stepExecutionContext['startId']`: data specific to each worker partition; this is the right source for read boundaries.
- `jobParameters['businessDate']`: job parameters, shared across all partitions of the same job execution.
- `jobExecutionContext['snapshotId']`: data belonging to the job execution; useful for a shared dataset marker, but not a substitute for per-partition context.

Because expressions are evaluated when the real reader is created, injecting these values into a singleton at startup typically results in a missing context or incorrect values. Step-scoped beans should also never be invoked manually via `@Bean` methods or accessed directly from a thread without an active `StepExecution`.

## 4. Example: Partitioning by ID Range with Dedicated Reader Cursors

The example below uses Spring Batch with the builder API accepting `JobRepository` and a transaction manager (common in Spring Batch 5.x), Spring Framework, JDBC, and PostgreSQL. Assume `DataSource`, `JdbcTemplate`, `JobRepository`, `PlatformTransactionManager`, along with tables `source_order(id BIGINT PRIMARY KEY, payload TEXT)` and `target_order(id BIGINT PRIMARY KEY, payload TEXT)` are already configured.

> This is a single-JVM learning example: `TaskExecutor` runs partitions concurrently. The range split queries `MIN/MAX(id)` directly from the table for simplicity. In production operations, you must fix the input dataset and partition boundaries across the entire run and any restarts; see Section 6.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

record OrderRow(long id, String payload) {}

@Configuration
class PartitionedOrderJobConfig {

    @Bean
    Job orderImportJob(JobRepository repository,
                       @Qualifier("orderManagerStep") Step managerStep) {
        return new JobBuilder("orderImportJob", repository)
                .start(managerStep)
                .build();
    }

    @Bean
    Step orderManagerStep(JobRepository repository,
                          @Qualifier("orderWorkerStep") Step workerStep,
                          @Qualifier("orderPartitioner") Partitioner partitioner,
                          @Qualifier("partitionExecutor") TaskExecutor executor) {
        return new StepBuilder("orderManagerStep", repository)
                .partitioner("orderWorkerStep", partitioner)
                .step(workerStep)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    Step orderWorkerStep(JobRepository repository,
                         PlatformTransactionManager transactionManager,
                         JdbcCursorItemReader<OrderRow> partitionReader,
                         ItemWriter<OrderRow> targetWriter) {
        return new StepBuilder("orderWorkerStep", repository)
                .<OrderRow, OrderRow>chunk(200, transactionManager)
                .reader(partitionReader)
                .writer(targetWriter)
                .build();
    }

    @Bean
    @StepScope
    JdbcCursorItemReader<OrderRow> partitionReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['startId']}") Long startId,
            @Value("#{stepExecutionContext['endId']}") Long endId) {

        if (startId == null || endId == null || startId >= endId) {
            throw new IllegalArgumentException("Invalid partition ID range");
        }

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("partitionOrderReader")
                .dataSource(dataSource)
                .sql("SELECT id, payload FROM source_order "
                   + "WHERE id >= ? AND id < ? ORDER BY id")
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, startId);
                    ps.setLong(2, endId);
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                        rs.getLong("id"), rs.getString("payload")))
                .saveState(true)
                .build();
    }

    @Bean
    Partitioner orderPartitioner(JdbcTemplate jdbc) {
        return gridSize -> {
            if (gridSize <= 0) {
                throw new IllegalArgumentException("gridSize must be positive");
            }

            Long min = jdbc.queryForObject(
                    "SELECT MIN(id) FROM source_order", Long.class);
            Long max = jdbc.queryForObject(
                    "SELECT MAX(id) FROM source_order", Long.class);

            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
            if (min == null || max == null) {
                return partitions; // Empty table: no data slices to process.
            }
            if (min < 0 || max == Long.MAX_VALUE) {
                throw new IllegalStateException(
                        "Demo expects non-negative IDs below Long.MAX_VALUE");
            }

            long endExclusive = max + 1;
            long span = endExclusive - min;
            long width = span / gridSize + (span % gridSize == 0 ? 0 : 1);
            long start = min;

            for (int i = 0; i < gridSize && start < endExclusive; i++) {
                long end = start + Math.min(width, endExclusive - start);
                ExecutionContext context = new ExecutionContext();
                context.putLong("startId", start);
                context.putLong("endId", end);
                partitions.put("partition" + i, context);
                start = end;
            }
            return partitions;
        };
    }

    @Bean
    TaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("batch-partition-");
        executor.initialize();
        return executor;
    }

    @Bean
    ItemWriter<OrderRow> targetWriter(JdbcTemplate jdbc) {
        // ON CONFLICT syntax is for PostgreSQL.
        // Idempotent write keyed by primary key id.
        return chunk -> {
            for (OrderRow row : chunk) {
                jdbc.update(
                        "INSERT INTO target_order (id, payload) VALUES (?, ?) "
                      + "ON CONFLICT (id) DO UPDATE "
                      + "SET payload = EXCLUDED.payload",
                        row.id(), row.payload());
            }
        };
    }
}
```

**Execution flow of the example:**

1. The manager calls `orderPartitioner.partition(4)` to create up to four `ExecutionContext` entries with `startId`/`endId` pairs.
2. Spring Batch creates `StepExecution` instances named like `orderWorkerStep:partition0`, `orderWorkerStep:partition1`... and dispatches them via `TaskExecutor`.
3. Each worker uses the `partitionReader` proxy inside `orderWorkerStep`. The proxy resolves the real reader for the active `StepExecution` and injects its specific bounds.
4. The SQL filters by ID range and `ORDER BY id`. Each reader has its own cursor and `ItemStream` state per partition; each worker commits every 200 items at most.
5. If a worker fails, the `StepExecution` statuses and data needed for restart are persisted in JobRepository by Spring Batch.

On the reader `@Bean`, **declaring the concrete return type** `JdbcCursorItemReader<OrderRow>` allows Spring Batch to see the `ItemStream` behaviors (`open`, `update`, `close`) for checkpoint management. If you only declare the return type `ItemReader<OrderRow>` and hide `ItemStream` behind the proxy, the reader may not be properly registered for state management.

### Why Not Create the Reader Inside `Partitioner`?

`Partitioner` should only determine the **scope of work** and place simple, serializable values into `ExecutionContext`: IDs, file paths, tenant IDs, business dates, etc. The reader must be created on the worker because its lifecycle, connections, and checkpoints belong to the worker's `StepExecution`. Putting a reader object or `DataSource` into `ExecutionContext` misuses the context and can cause serialization or restart failures.

### Why Choose `JdbcCursorItemReader` in This Example?

A cursor clearly demonstrates a stateful reader tied to a single worker. For very large datasets, you might consider `JdbcPagingItemReader` to control page sizes; in that case, still apply `@StepScope` and `WHERE id >= :startId AND id < :endId`, while ensuring a unique, deterministic sort key (such as `id`). Choosing between cursor and paging depends on the JDBC driver, connection availability, isolation level, and real measurements.

## 5. Limits of Thread Safety

`@StepScope` isolates the reader per `StepExecution`, yet **the entire pipeline** must be evaluated:

| Component | Situation | Recommendation |
| --- | --- | --- |
| `@StepScope` reader | Each partition has its own `StepExecution` | Suitable for stateful cursor/paging readers |
| Singleton processor | No mutable state; computes purely from input | Often safe to share; check all dependencies |
| Processor or writer with mutable counters/caches | Multiple workers call the same instance | Use step-scoped state, proper synchronization, or a stateless design |
| JDBC writer via `JdbcTemplate` | Uses transactional connections; no shared cursor/counter | Shareable if writer logic is safe under concurrent execution |
| A worker step's reader is further multi-threaded by another task executor | Multiple threads access the **same** `StepExecution`/reader | `@StepScope` is **not enough**; consider removing intra-worker multithreading or choosing a thread-safe reader |

In the example, `targetWriter` is a singleton without shared state variables; JDBC statements run inside the chunk transaction. Because the code calls `jdbc.update` per row, it prioritizes clarity. For heavy write throughput, evaluate `JdbcBatchItemWriter` or JDBC batch updates while still guaranteeing idempotency and retry/restart safety.

**Important note:** partitioning does not mean writes can never be duplicated. If a writer calls an external API or writes to another system outside the same transaction, a chunk may be re-executed after a failure. Design unique keys, upserts, or deduplication mechanisms appropriate for the destination.

## 6. Restarts and Stability of the Data Domain

`JdbcCursorItemReader` can save the current read position into `ExecutionContext` via `saveState(true)`. Spring Batch persists checkpoints at commit boundaries and can reinitialize the reader on restart. For resumption to be meaningful, the following conditions must hold:

1. **Stable partition names:** the same logical work slice must keep a consistent partition name; arbitrarily changing names across runs can prevent the framework from matching prior state.
2. **Reproducible partition boundaries:** `startId`/`endId` must remain consistent on recovery. Re-querying `MIN/MAX(id)` as in the demo can produce different results if the source table changes. In real systems, fix a snapshot or watermark, store splits in metadata/`ExecutionContext`, or compute boundaries from immutable job parameters.
3. **Stable read order:** `ORDER BY id` needs a unique key or composite key guaranteeing deterministic ordering. If rows are inserted/deleted/modified during execution, a previously saved cursor/paging offset may no longer point to the same records.
4. **Appropriate writer state and transactions:** external side effects outside the transaction need duplicate-write protection; failures do not automatically guarantee exactly-once behavior.
5. **Stable reader name:** `name("partitionOrderReader")` helps construct checkpoint keys. Partitions have separate `ExecutionContext` instances so they can share the same reader name; however, within **the same step** having multiple `ItemStream` instances, names must not collide.

Suppose `partition2` reads 30,000 rows and commits 29,800 rows before failing. On restart, Spring Batch uses the committed checkpoint for this partition to resume according to the reader's contract; completed partitions are normally not re-executed, depending on job configuration and restart conditions. If the source table mutated and shifted read positions, results can still be wrong even though the framework faithfully restored the technical checkpoint.

When chunk-level retry or skip is required, distinguish **transient** errors (e.g., deadlocks, timeouts) from **invalid** data. Configure retry/skip policies consistently with write idempotency and avoid silently skipping mandatory records.

## 7. Tuning Performance Against Actual Resources

`gridSize(4)` describes the intended work split; the number of concurrently running workers also depends on the `TaskExecutor`/partition handler, CPU, connection pool, and DB capacity. Increasing the partition count does not guarantee linear throughput gains.

Metrics to measure during load testing:

| Signal | Possible Interpretation | Tuning Action |
| --- | --- | --- |
| Low CPU, workers waiting long on DB | Read, network, index, or connection pool bottleneck | Inspect execution plan, `id` index, connection count, I/O |
| High CPU, DB has spare capacity | Processor is CPU-bound | Tune worker count to core count, optimize processor |
| One partition runs noticeably longer | Skewed ID distribution or uneven per-record cost | Split by balanced histogram/ranges, keyset, or suitable buckets |
| Many open connections, timeout errors | Too many workers/cursors or undersized pool | Limit concurrency, budget for both reader and transaction connections |
| High metadata write volume in JobRepository | Too many tiny partitions or chunks too small | Adjust grid size, chunk size, parallelism |
| Slow destination writes, lock contention | Multiple workers contending on indexes/rows | Use batch writes, partition write keys, measure lock conflicts |

A cursor reader may hold a database connection for the duration of the step; depending on reader/transaction configuration, a worker may need an extra connection for writing. Never assume `poolSize == worker count` is always sufficient. Furthermore, setting `gridSize` higher than the thread count queues partitions; this is normal if the system needs to cap load.

Not every dataset should be partitioned by ID. Sparse ID ranges with gaps cause uneven record counts across partitions. For files, partition by file; for multi-tenant data, partition by tenant; for large tables, compute boundaries by actual row counts or by hash if business logic permits. Regardless of strategy, slices must cover the exact range without overlap.

## 8. Common Errors and How to Verify

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Scope 'step' is not active` | Accessing a step-scoped bean outside the step flow; scope not registered | Let the framework instantiate/resolve the proxy when the worker runs; ensure Batch infrastructure registers step scope |
| `stepExecutionContext['startId']` is `null` | Wrong key, key not put into context, or bean created outside worker | Check `Partitioner`, key names, and resolution timing of the scoped bean |
| All workers read the same range | Singleton reader or reading `jobParameters` instead of partition context | Place `@StepScope` properly on the reader and inject `stepExecutionContext` |
| Some records appear twice | Overlapping ID ranges; writer retried/restarted; source data mutated | Check exclusive boundary conventions, idempotency, and fixed snapshots |
| Restart reads from the beginning | Reader not participating in `ItemStream` lifecycle, `saveState(false)`, or state name changed | Use a return type exposing `ItemStream`, inspect checkpoints and reader name |
| Partitions run unevenly slowly | Skewed data distribution, SQL missing index, locks, or I/O | Measure record counts/durations per partition; optimize split strategy and SQL |

To verify a small partitioning job before running at scale:

1. Use test data with boundary IDs, missing IDs, and an empty table. Verify that the **union of ranges** covers all target records and the **intersection of every pair of ranges** is empty.
2. Log `StepExecution` name, `startId`, `endId`, read count, and write count for each partition; do not rely solely on the manager's summary.
3. Run with `gridSize = 1`, then scale up to several partitions, comparing output ID sets and throughput; expect identical output data.
4. Intentionally inject a failure mid-partition after several chunks have committed, restart with the **same JobInstance**, and verify no data is lost or duplicated.
5. Test modifying source data mid-run to determine business requirements for snapshots/watermarks and sort keys. Only increase concurrency after verifying correctness.

## 9. How Does Partitioning Differ From Other Scaling Approaches?

| Model | Unit of Parallelism | Is `@StepScope` suitable for a partition reader? |
| --- | --- | --- |
| **Multi-threaded step** | Multiple threads processing within the same `StepExecution` | Insufficient to isolate a reader across threads; requires a concurrency-safe reader or a different architecture |
| **Parallel steps** | Multiple `StepExecution` instances of different steps | Can use `@StepScope` if each step needs late-bound values; does not split a single step's data automatically |
| **Local partitioning** | Multiple `StepExecution` instances of the same worker step on one JVM | Ideal fit: one real reader per partition's `StepExecution` |
| **Remote partitioning** | Manager sends partition requests to workers on separate JVMs/processes | Still applies on workers: step scope activates when the worker executes its `StepExecution` |
| **Remote chunking** | Reader on manager; processors/writers on remote workers | Do not use partitioned `@StepScope` to split the reader, as reading is not partitioned in this model |

In remote partitioning, partition details must be transmitted to workers along with proper infrastructure for metadata, messaging, network failures, and restarts. You cannot merely add `@StepScope` and expect work to distribute across multiple machines automatically.

## Key Takeaway

`@StepScope` causes the reader to be **lazily instantiated per `StepExecution`**, allowing `@Value("#{stepExecutionContext['...']}")` to retrieve the exact boundaries assigned by the `Partitioner`. This is the foundation for stateful readers running independently on each partition. End-to-end correctness also depends on non-overlapping data splits, stable read ordering, reproducible checkpoints/restarts, idempotent writers, and concurrency tuned to real resources.
