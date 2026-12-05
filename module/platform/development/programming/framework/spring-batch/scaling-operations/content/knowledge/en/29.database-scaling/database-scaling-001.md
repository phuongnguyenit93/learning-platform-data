# Parallel Read from a Database in Spring Batch

## 1. Problem Statement and Goals

When a batch job must read millions of rows from a database, the data reading phase can become the bottleneck even when `ItemProcessor` and `ItemWriter` are already optimized. For example, a system needs to reconcile 12 million transactions within a 90-minute maintenance window; a single sequential reader takes more than three hours due to query execution, data transfer, and I/O wait times. We want multiple independent readers to read **disjoint sets of records**, leveraging multiple connections and workers.

In the `SPRING_BATCH_SCALING_OPERATIONS` module, scaling Spring Batch for large workloads is not just about enabling multiple threads. You need to determine whether the database can actually serve multiple concurrent queries; ensure the reader is thread-safe, data is split without duplicates or omissions, restarts can resume properly, and the concurrency level does not saturate the database.

**Parallel read from a database** is the practice of dividing the input dataset into multiple independent slices, where each slice is read by its own `ItemReader` within an appropriate `StepExecution`/process. Slices are typically defined by ID ranges, business keys, time windows, table partitions, or a fixed list of IDs.

Expected outcomes after this lesson:

- Distinguish parallel reading via **partitioning** from using a shared reader in a multi-threaded step.
- Design non-overlapping partition boundaries and SQL queries; choose the right paging, cursor, or keyset strategy.
- Configure a partitioned step with a `@StepScope` reader; understand the limits of `gridSize`, thread pools, and connection pools.
- Handle changing data, checkpointing/restart, and safe output writes when multiple partitions run concurrently.
- Measure throughput and diagnose database bottlenecks before increasing concurrency.

## 2. Understanding It Right: Partition Data First, Run in Parallel Second

Safe parallel reading cannot be achieved simply by having multiple threads call `read()` on a single `JdbcCursorItemReader` or `JdbcPagingItemReader` instance. Many readers maintain internal state such as row position, current page, and `ExecutionContext`. Sharing them across threads easily causes race conditions, missing/duplicate items, and corrupted checkpoints; wrapping a single reader in a synchronization lock usually serializes the read phase anyway.

Instead, **partitioning** creates child `StepExecution` instances, each with its own `ExecutionContext` and reader, constrained by a specific `WHERE` clause.

```mermaid
flowchart TB
    J[Batch Job] --> P["Partition manager step"]
    P -->|partition-0: id from 1 to less than 250001| S0["Worker StepExecution 0"]
    P -->|partition-1: id from 250001 to less than 500001| S1["Worker StepExecution 1"]
    P -->|partition-2: id from 500001 to less than 750001| S2["Worker StepExecution 2"]
    P -->|partition-3: id from 750001 to less than 1000001| S3["Worker StepExecution 3"]
    S0 --> R0["Step-scoped Reader 0"]
    S1 --> R1["Step-scoped Reader 1"]
    S2 --> R2["Step-scoped Reader 2"]
    S3 --> R3["Step-scoped Reader 3"]
    R0 --> DB[("Source Database")]
    R1 --> DB
    R2 --> DB
    R3 --> DB
    S0 --> OUT[("Target Database / Output")]
    S1 --> OUT
    S2 --> OUT
    S3 --> OUT
```

In this example, the ranges are **half-open** `[fromId, toId)`: inclusive of `fromId`, exclusive of `toId`. Four queries can run concurrently, each reading only rows whose ID falls within its assigned range. The range `[1, 1_000_001)` covers IDs from 1 to 1,000,000; missing or deleted IDs do not cause duplicates, though the actual number of rows in each range may differ.

Component breakdown:

| Component | Role | Notes |
| --- | --- | --- |
| `Partitioner` | Creates partition names and `ExecutionContext` instances containing filter conditions, such as `minId/maxId`. | Must generate stable partitions for a run/restart. |
| Manager step | Coordinates partitions and aggregates `StepExecution` results. | It does not necessarily read individual business data rows. |
| Worker step | Executes reading, processing, and writing on its assigned dataset. | Each partition has its own `StepExecution` and checkpoint. |
| `@StepScope ItemReader` | Extracts variables from `stepExecutionContext` to create a reader for the current partition. | Avoids sharing reader state across partitions. |
| `TaskExecutor` / partition handler | Allows worker steps to execute concurrently within the same JVM. | Limits actual concurrency; `gridSize` does not equate to thread count. |
| `JobRepository` | Persists manager/worker step state and `ExecutionContext`. | Supports retrying/restarting partitions, but does not replace business idempotency. |

## 3. Choosing How to Partition Data

### 3.1. Partitioning by Ascending Key Range (ID Range)

When a table has a stable numeric key, an appropriate index, and a relatively even distribution, this is usually the easiest approach to operate:

```sql
-- Partition 0
SELECT id, account_id, amount
FROM transactions
WHERE id >= :minId
  AND id < :maxId
ORDER BY id ASC;
```

The condition `id >= :minId AND id < :maxId` is an invariant rule; do not replace it with `BETWEEN` on both ends if the ranges touch. With `BETWEEN 1 AND 250001` and `BETWEEN 250001 AND 500001`, ID 250001 is read twice.

Pros: easy-to-verify predicates, leverages index range scans, and gives exact visibility into each partition's ID range. Cons: ranges of equal ID width may contain different numbers of rows due to deletions, ID gaps, or data clustered in a specific period. When skew is severe, deriving boundaries by **estimated row count** from statistics/histograms or from a pre-captured list of key milestones can produce better balance.

### 3.2. Partitioning by Time or Business Key

Suitable for data already physically partitioned by day/month or customer segment:

```sql
SELECT id, occurred_at, amount
FROM transactions
WHERE occurred_at >= :windowStart
  AND occurred_at < :windowEnd
ORDER BY occurred_at, id;
```

If multiple rows share the same `occurred_at`, sorting by timestamp alone is not deterministic enough: add `id` to establish a **deterministic total order**. For time-based partitions, windows should also use half-open intervals.

You can partition by `tenant_id`, `customer_id`, or a shard key if the workload is isolated per customer. When a few tenants are very large, those tenants must be further subdivided so a single partition does not run many times longer than the rest.

### 3.3. Partitioning by Hash/Modulo

For example, `MOD(customer_id, 4) = 0, 1, 2, 3` can improve balance when IDs are unevenly distributed. However, applying a function to a column in `WHERE` may prevent the use of a regular index, forcing the database to scan many rows for each worker. Only use this if you have a generated/expression index, physical partition support, or have verified the plan with `EXPLAIN`. You must also account for how the database handles negative values, NULLs, and modulo syntax.

### 3.4. Fixing the Input ID List (Manifest)

If data can change while the job runs and you must process **the exact dataset at a point in time**, you can materialize the list of IDs to process into a staging table:

```sql
-- Create a logical snapshot of the work list before running partitions.
INSERT INTO batch_input_manifest (run_id, transaction_id)
SELECT :runId, t.id
FROM transactions t
WHERE t.created_at < :cutoff;

-- Each partition reads only the work belonging to the run and its assigned ID range.
SELECT t.id, t.account_id, t.amount
FROM batch_input_manifest m
JOIN transactions t ON t.id = m.transaction_id
WHERE m.run_id = :runId
  AND m.transaction_id >= :minId
  AND m.transaction_id < :maxId
ORDER BY m.transaction_id;
```

The staging table needs a unique constraint, such as `(run_id, transaction_id)`, and an index covering `(run_id, transaction_id)`. This fixes the **set of IDs**, though column values read from the source table may still change. If you need a true content snapshot, you must store the required columns in staging, use database snapshot/temporal features, or apply another verified consistency strategy.

## 4. Paging, Cursor, and Keyset Within Each Partition

Partitioning decides **which rows each reader reads**; paging/cursor decides **how each reader fetches those rows**.

| Mechanism | How it works | Best suited for | Risks and notes |
| --- | --- | --- | --- |
| `JdbcPagingItemReader` | Fetches data page by page using SQL generated by a paging query provider. | Large tables needing checkpointing and tunable page size. | Sort key must be stable/unique; mutating filter columns can shift the result set. |
| `JdbcCursorItemReader` | Opens a JDBC cursor and streams records sequentially, typically with `fetchSize`. | Streaming queries that can maintain a long-lived cursor/connection. | Each partition holds DB resources longer; verify driver streaming support and restart behavior. |
| Custom keyset pagination | Queries `WHERE id > :lastSeenId ORDER BY id LIMIT :size`. | Full control over continuation point and key-based stability. | Must persist `lastSeenId` in `ExecutionContext` and handle transactions/restart accurately. |
| Custom OFFSET pagination | `ORDER BY id LIMIT :size OFFSET :offset`. | Small, mostly immutable datasets. | Deep OFFSETs are usually slow; inserts/deletes between pages shift positions, causing duplicates/omissions. |

Note: Spring Batch's `JdbcPagingItemReader` should not be conflated with a hand-rolled `OFFSET` loop. Its query provider uses the sort key and database-specific paging queries to determine the next read position. Even so, **the sort key must produce a unique, immutable order throughout the read**; that is the prerequisite for stable paging and restart behavior.

For `JdbcCursorItemReader`, creating **a dedicated cursor per partition** also enables parallel reading. However, increasing concurrent cursors increases open connections, long-running snapshots/transactions, and server memory usage; always load test it.

## 5. Spring Batch Implementation Example: ID-Range Partitioned Reader

The following example uses the familiar builder API of **Spring Batch 5.x** (verify signatures when targeting another version). Assume a table `transactions(id BIGINT PRIMARY KEY, amount DECIMAL)`, a requirement to process IDs 1 through 1,000,000, and existing `JobRepository`, `PlatformTransactionManager`, and `DataSource` beans. The snippets focus on partitioning and reading; `ItemWriter` and the main `Job` configuration are omitted to keep focus on the lesson's objective.

### 5.1. Partitioner Creating Disjoint Ranges

```java
import java.util.HashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {
    private final long fromId;
    private final long toIdExclusive;

    public IdRangePartitioner(long fromId, long toIdExclusive) {
        if (fromId >= toIdExclusive) {
            throw new IllegalArgumentException("ID range must be non-empty");
        }
        this.fromId = fromId;
        this.toIdExclusive = toIdExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long count = toIdExclusive - fromId;
        int partitionCount = (int) Math.min((long) gridSize, count);
        long baseWidth = count / partitionCount;
        long remainder = count % partitionCount;
        long lower = fromId;

        Map<String, ExecutionContext> result = new HashMap<>();
        for (int i = 0; i < partitionCount; i++) {
            long width = baseWidth + (i < remainder ? 1L : 0L);
            long upper = lower + width;
            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", lower);
            context.putLong("maxId", upper); // exclusive
            result.put("partition-" + i, context);
            lower = upper;
        }
        return result;
    }
}
```

With `new IdRangePartitioner(1L, 1_000_001L)` and `gridSize = 4`, we get:

| Partition | minId | maxId (exclusive) | Readable IDs |
| --- | ---: | ---: | --- |
| partition-0 | 1 | 250001 | 1…250000 |
| partition-1 | 250001 | 500001 | 250001…500000 |
| partition-2 | 500001 | 750001 | 500001…750000 |
| partition-3 | 750001 | 1000001 | 750001…1000000 |

The partitioning algorithm **neither duplicates nor skips any ID range**, though it does not guarantee equal record counts across ranges. If the ID range must be derived from `MIN(id)`/`MAX(id)` in the database, you must determine and **fix the upper bound at the start of the run**; do not recompute `MAX(id)` on every job restart. In practice, pass `runId`/`cutoff`/ID bounds via `JobParameters` or persist them in metadata/a manifest table for reuse.

### 5.2. Dedicated Reader per StepExecution

```java
import java.math.BigDecimal;
import java.util.Map;
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record TransactionRow(long id, BigDecimal amount) {}

@Configuration
class TransactionReaderConfig {

    @Bean
    @StepScope
    JdbcPagingItemReader<TransactionRow> transactionReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {

        return new JdbcPagingItemReaderBuilder<TransactionRow>()
                .name("transactionReader")
                .dataSource(dataSource)
                .selectClause("SELECT id, amount")
                .fromClause("FROM transactions")
                .whereClause("WHERE id >= :minId AND id < :maxId")
                .sortKeys(Map.of("id", Order.ASCENDING))
                .parameterValues(Map.of("minId", minId, "maxId", maxId))
                .pageSize(500)
                .saveState(true)
                .rowMapper((rs, rowNum) -> new TransactionRow(
                        rs.getLong("id"),
                        rs.getBigDecimal("amount")))
                .build();
    }
}
```

Key configuration details:

- `@StepScope` creates a reader bound to each `StepExecution`; the expressions extract `minId`/`maxId` from the current partition's `ExecutionContext`.
- `whereClause` filters **only** the assigned range; `sortKeys` uses `id`, which is a unique, stable key.
- `pageSize(500)` is the SQL page size for the reader, independent of `chunk(100)` in the worker step. For instance, one 500-item page may be processed across five 100-item chunk transactions.
- `saveState(true)` persists the reader's checkpoint in `ExecutionContext` when Spring Batch commits a chunk. The reader requires a `name` and must not be shared as a stateful singleton across `StepExecution` instances.

For more complex filtering, pass `runId`/`cutoff` as SQL parameters and keep both filter predicates and sort keys unchanged throughout the job lifecycle.

### 5.3. Worker Step and Partition Manager

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step transactionWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcPagingItemReader<TransactionRow> transactionReader,
        ItemWriter<TransactionRow> transactionWriter) {

    return new StepBuilder("transactionWorkerStep", jobRepository)
            .<TransactionRow, TransactionRow>chunk(100, transactionManager)
            .reader(transactionReader)
            .writer(transactionWriter)
            .build();
}

@Bean
TaskExecutor partitionTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("db-partition-");
    executor.initialize();
    return executor;
}

@Bean
Step transactionPartitionManager(
        JobRepository jobRepository,
        Step transactionWorkerStep,
        TaskExecutor partitionTaskExecutor) {

    return new StepBuilder("transactionPartitionManager", jobRepository)
            .partitioner("transactionWorkerStep",
                    new IdRangePartitioner(1L, 1_000_001L))
            .step(transactionWorkerStep)
            .gridSize(4)
            .taskExecutor(partitionTaskExecutor)
            .build();
}
```

These beans belong in a valid `@Configuration` class and require the writer bean, `Job` definition, and imports to form a complete application. In Spring Batch 5.x, the `StepBuilder`/`PartitionStepBuilder` setup above implements **local partitioning**: multiple worker steps run within the same application, each with its own `StepExecution`. To parallelize reads across multiple JVMs, switch to **remote partitioning**, distributing partitions over messaging so each worker reads its assigned database slice directly.

**Distinguish three separate limits:** `gridSize = 4` requests at most four partitions to be created in the example; the thread pool allows at most four concurrently executing tasks; and the database/HikariCP must have enough connections and query capacity. Increasing `gridSize` to 16 when the pool only has four worker threads does not make 16 queries run simultaneously. In production, ID ranges should not be hard-coded; initialize them from job parameters or a cutoff fixed per job run.

## 6. Data Consistency When Multiple Readers Run Concurrently

### 6.1. The Dataset May Mutate While the Job Scans

Suppose the manager fixes `id < 1_000_001`. The partitions are disjoint, yet that does not mean they observe **the same database snapshot**:

- Newly inserted transactions with IDs above the upper bound will be excluded from this run, which is expected when the boundary is fixed.
- Records updated or deleted before a partition reads them can alter the output. A deleted ID still will not cause duplicates, though it may cause missing output relative to a requirement for "all rows existing at job start time."
- If the filter is `WHERE status = 'NEW'` while workers update `status` to `PROCESSED`, the eligible set shrinks between pages. A position-based reader may skip or duplicate items; even with a sort key, mutating filter predicates requires careful analysis and testing.
- The common `READ COMMITTED` isolation level allows each query to see data committed at different times. Even `REPEATABLE READ` per chunk transaction does not create a shared snapshot across **an entire job spanning multiple connections and transactions**.

Strategies, from simplest to strictest:

1. **Immutable input during execution:** read by ID/cutoff and never modify columns used for filtering or sorting. Works well for append-only tables.
2. **Fixed high-water mark:** capture `maxId` or `cutoff` at job start and only read data within those fixed bounds. This does **not** freeze row values or prevent backfilled inserts with lower IDs.
3. **ID list snapshot or staging:** materialize input keys/columns for `runId` before launching partitions. Extra storage and staging write overhead buys better auditability and recovery.
4. **Database snapshot features:** use temporal tables, exported snapshots, point-in-time reads, or equivalent mechanisms if supported by your DBMS, accepting their specific costs and constraints.

Choose a strategy based on the business data contract: "every row existing at T0," "every row created before cutoff," and "whichever rows match the condition at scan time" are distinct requirements.

### 6.2. Two Separate Layers of Deduplication

**Read-level non-overlap**: partition `WHERE` clauses form a disjoint split by key, such as `[minId, maxId)`.

**Business-effect idempotency**: the writer must be safe when a chunk is retried, a partition is restarted, or a new job reprocesses older data. For example:

```sql
-- Choose the UPSERT syntax appropriate for your specific DBMS.
CREATE TABLE transaction_summary (
    transaction_id BIGINT PRIMARY KEY,
    normalized_amount DECIMAL(18,2) NOT NULL
);

-- Idea: INSERT ... ON CONFLICT / MERGE / UPDATE-THEN-INSERT
-- by transaction_id, instead of writing keyless result rows.
```

Do not rely on partitioning to guarantee end-to-end exactly-once semantics across the source DB, `JobRepository`, and target DB. A write transaction may commit right before a worker crashes and before the manager or `JobRepository` persists the checkpoint. On restart, that data may be reprocessed. Use business keys, idempotent UPSERTs, deduplication, or an outbox when affecting external services.

## 7. Retry, Restart, and Checkpointing for Parallel Readers

Each partition has its own status in `JobRepository`. When a worker step fails, Spring Batch's restart mechanism can re-run only incomplete partitions based on partition names, `ExecutionContext`, and active restart rules. Therefore:

- **Keep partition names and boundaries stable** for a given `JobInstance`. Never change the partitioning algorithm or `gridSize` mid-way across restarts if doing so alters the mapping between partition names and previously processed ID ranges.
- Readers need `saveState(true)`, a deterministic name, and per-`StepExecution` state. With paging, checkpoints depend on sort order and result-set stability.
- Do not assume chunk output commits and checkpoint updates are atomic if they span different transaction managers or resources.
- Transient errors (deadlocks, connection timeouts) can be retried with backoff, capped retry limits, and an appropriate retry policy. Non-recoverable data errors must be logged clearly and skipped/quarantined per business rules; never retry indefinitely.
- You must test restarting after some partitions are `COMPLETED`, one partition is `FAILED`, and another was interrupted mid-run. Verify only the necessary work re-runs and output remains accurate.

Example: four partitions each cover 250,000 IDs. P0/P1/P2 succeed, while P3 fails after processing 30,000 records. When restarting the same `JobInstance`, Spring Batch inspects metadata to decide which partitions must restart and restores their read state. If you **recompute** P3's ID range using the current `MAX(id)`, the old checkpoint no longer aligns with the same dataset—a common root cause of elusive missing or duplicate data bugs.

### Checklist for Restartable Readers

| Check | Reason |
| --- | --- |
| Partitions have fixed names (`partition-0`, …) bound to saved boundaries | Step metadata can map back to the exact same slice of work. |
| Unique, stable, indexed sort key | Paging produces deterministic order without heavy scans or sorts. |
| Reader is defined with `@StepScope` | Each `StepExecution` keeps an isolated read position and checkpoint. |
| Input set has an explicit cutoff/snapshot | Prevents reading extra rows or missing rows due to source mutations. |
| Idempotent writer | Retries and restarts do not produce duplicate business effects. |
| Tested kill/restart mid-chunk and mid-partition | Validates behavior under real failure instead of only the happy path. |

## 8. Optimizing Queries and Connection Counts

Parallel reads often underperform when each worker runs an expensive query or when the database is already saturated. Before scaling out, inspect the **execution plan**:

```sql
-- Exact EXPLAIN/ANALYZE syntax depends on the database.
EXPLAIN
SELECT id, amount
FROM transactions
WHERE id >= 250001 AND id < 500001
ORDER BY id ASC;
```

Prefer indexes that support both `WHERE` and `ORDER BY`. Select only the required columns, avoid `SELECT *` when large LOB columns exist, and verify a clean range scan instead of full table scans or massive external sorts. If the query filters by `tenant_id = :tenantId`, `status = :status`, and `ORDER BY id`, evaluate a composite index based on data distribution and the actual execution plan; do not assume a single column ordering fits every database.

**Parameters to tune together:**

| Parameter | What it controls | Cost of increasing excessively |
| --- | --- | --- |
| Partition count | Number of logical work slices and load-balancing granularity. | Excess step metadata, startup overhead, coordination wait. |
| Thread pool size | Number of local worker steps running concurrently. | More connections, CPU, memory, lock contention, DB pressure. |
| DB connection pool | Number of connections available within a single JVM. | Hitting DB limits, higher transaction contention, starving other threads. |
| `pageSize` | Number of records per paging query. | Oversized pages consume memory; undersized pages increase round trips. |
| `fetchSize` | JDBC fetch-size hint for the driver/cursor. | Driver-dependent, does not guarantee streaming; too large consumes memory. |
| `chunkSize` | Number of items in a Spring Batch chunk transaction. | Less frequent commits, larger locks/rollbacks, coarser retries. |
| Batch write size | Number of statements batched during output writes. | Larger locks/transactions or hitting DB parameter limits. |

Example: having a 10-connection pool in one JVM does not mean you should configure 10 concurrent reader workers if the job also shares the DB with the manager, writers, metrics, and other tasks. With four workers, each worker might hold a read connection while simultaneously requesting a write connection; exact connection demand depends on the reader, writer, and transaction manager implementations. Measure peak active connections, connection wait timeouts, and cluster-wide limits.

In remote partitioning, **each worker JVM has its own connection pool**, so total connections scale roughly with the number of replicas. Capacity planning must happen at the database level, not just inside an individual service's HikariCP config.

### Throughput Example and Reading the Numbers

Suppose we read 2.4 million records:

| Concurrent read workers | Completion time | Approx. throughput | Observations |
| ---: | ---: | ---: | --- |
| 1 | 60 minutes | 667 rows/sec | Baseline. |
| 2 | 34 minutes | 1,176 rows/sec | Solid speedup. |
| 4 | 22 minutes | 1,818 rows/sec | Diminishing returns begin. |
| 8 | 21 minutes | 1,905 rows/sec | Near saturation; profile whether I/O, pool, or DB CPU is the bottleneck. |

These are **illustrative hypothetical numbers for measurement methodology**, not a Spring Batch benchmark. With four workers, `speedup = 60/22 ≈ 2.73` and parallel efficiency `≈ 2.73/4 = 68%`. If scaling from four to eight workers saves only one minute while the DB hits its I/O ceiling, optimizing queries, partitioning boundaries, or worker placement helps far more than adding replicas.

Monitor at a minimum: throughput per partition, completion time skew across partitions, p95/p99 query latency, fetch/round-trip counts, connection wait times, DB CPU/IOPS, locks/deadlocks, replication lag (if reading from a replica), GC pauses, and commit times. Correlate Spring Batch metrics (`readCount`, `writeCount`, `skipCount`, `commitCount`) with database metrics to separate processing errors from read bottlenecks.

## 9. Local vs. Remote Parallel Read: Choosing an Architecture

| Architecture | Where the database is read | Best fit | Constraints |
| --- | --- | --- | --- |
| Multi-threaded step | Uses a shared reader or one specifically built for concurrency. | Minimal structural change to the application. | Thread safety and checkpointing are complex; does not automatically split input via `WHERE`. |
| Parallel independent steps | Each step reads its own source. | Naturally independent sources, tables, or workflows. | Fixed step count, easy to duplicate data without careful planning. |
| **Local partitioning** | Multiple `StepExecution` instances in one JVM, each with its own reader and `WHERE` clause. | Easy starting point with `JobRepository` and per-partition checkpoints. | Bound by single-machine CPU/memory/pool; shares the same DB source. |
| **Remote partitioning** | Each worker JVM reads its assigned slice directly from the DB. | Needs horizontal scaling across machines/JVMs and data is partitionable. | Requires a broker/coordination, total connection caps, worker monitoring, and retry handling. |
| Remote chunking | The **manager** reads the DB and sends item chunks to workers for processing/writing. | Fast reads, heavy processing/writing. | The manager reader remains a single point, so it does not solve read bottlenecks. |

If the primary bottleneck is **reading from the source**, local or remote partitioning is the natural candidate. If only per-record processing is heavy while the reader keeps up easily, remote chunking or multi-threaded processing may suffice. If the database cannot handle additional I/O, changing the processing topology alone may not help; you may need a verified read replica, indexing/query tuning, CDC, snapshot staging, or database-level table partitioning.

## 10. Implementation and Testing Roadmap

A practical roadmap for production readiness:

1. **Measure single-reader baseline:** record read duration, throughput, query plans, CPU/I/O, connections, and writer resource usage.
2. **Define the input set:** establish watermarks/cutoffs, ID range bounds, and consistency expectations for concurrent inserts/updates/deletes.
3. **Select a partition key:** verify uniqueness, indexing, data skew, and hot-partition risks; avoid predicates that only look good on paper.
4. **Configure `@StepScope` readers:** ensure each partition has isolated `WHERE` clauses, sort keys, and checkpoints; tune measured page size and chunk size.
5. **Start with low concurrency:** test 2 then 4 workers; scale based on metrics rather than blindly matching CPU core count.
6. **Verify total DB load:** check source, target, replicas, transaction locks, and system-wide connection pools; throttle workers if thresholds are exceeded.
7. **Test failure and restart:** kill a worker/manager mid-run, drop connections, trigger deadlock retries, and mutate source rows during execution.
8. **Observe and reconcile:** compare source input ID counts with unique output ID counts; trace partition IDs and `JobExecution` IDs when discrepancies occur.

Minimum test scenarios:

| Scenario | Outcome to prove |
| --- | --- |
| IDs 1…20, 4 partitions, small chunks | Every ID appears **once** at the logical input level with no overlapping ranges. |
| ID gaps (1, 2, 1000) | Zero data loss even when some partitions are empty. |
| Skewed data: 80% of rows in one range | Stragglers are detected and boundaries are adjusted to reflect actual data distribution. |
| Inserts/updates/deletes during job execution | Results match the defined cutoff/snapshot policy. |
| One partition fails, then restarts | Boundaries remain stable, checkpoints restore properly, and output has no duplicates. |
| Connection pool near saturation | Backpressure/worker limits hold without cascading DB timeouts. |
| Scaling 2 → 4 → 8 workers | Identify the inflection point where throughput gains no longer justify DB cost. |

## 11. Key Takeaways

Effective parallel reading starts with **accurate, stable dataset partitioning**, and only then increases concurrency. Spring Batch partitioning gives each partition its own reader, `WHERE` clause, and `JobRepository` state—an approach that is generally far easier to reason about and control than sharing a single reader across threads. Paging and cursors require proper sort keys, indexes, and fetch tuning; restarts require immutable partition identities and checkpoints; and outputs must be idempotent because failures can trigger reprocessing.

For large data workloads, the question is not merely "how many workers," but rather: **is the database the bottleneck, do queries avoid overlapping scans, are connection pools and I/O sufficient, and can the data be reconciled after a restart?** Only once you measure and answer those questions will adding more readers yield predictable performance and sustainable operations.

### References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html)
- [Spring Batch Reference — Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html)
- [Spring Batch Reference — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html)
- [Spring Batch Reference — Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html#partitioning)
- [Spring Batch Reference — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html)
