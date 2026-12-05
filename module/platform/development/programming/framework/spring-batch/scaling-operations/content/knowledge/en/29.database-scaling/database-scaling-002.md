# Primary Key Partitioning When Scaling Spring Batch

In Spring Batch jobs reading millions of records from a database, a single worker often underutilizes CPU and the system's parallel processing capacity. **Primary key (PK) partitioning** splits a record set into multiple independent slices by primary key and assigns each slice to a worker step. This technique belongs to **database scaling** at the batch processing layer: it increases parallelism, isolates progress per data slice, and supports restarting when a partition fails.

This lesson belongs to the `SPRING_BATCH_SCALING_OPERATIONS` module, where the goal is to scale Spring Batch using multi-threaded steps, parallel steps, partitioning, and distributed processing while profiling bottlenecks, ensuring thread safety, and managing restarts/retries within real resource limits. Here, we focus on the decision to partition **by PK** and its implications for SQL, indexes, correctness, performance, and `JobRepository`.

## 1. Understanding the Scope: Partitioning Workload, Not Physical Tables

Suppose the `invoices` table has a monotonically increasing integer primary key:

```sql
CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    amount DECIMAL(18, 2) NOT NULL,
    processed BOOLEAN NOT NULL DEFAULT FALSE
);
```

A sequential query might look like:

```sql
SELECT id, amount
FROM invoices
WHERE id BETWEEN 1 AND 20
ORDER BY id;
```

If we split into four partitions by PK, workers read non-overlapping segments:

| Partition | Inclusive PK range | SQL predicate | Example worker `StepExecution` name |
| --- | --- | --- | --- |
| `p000` | `1–5` | `id >= 1 AND id <= 5` | `invoiceWorker:p000` |
| `p001` | `6–10` | `id >= 6 AND id <= 10` | `invoiceWorker:p001` |
| `p002` | `11–15` | `id >= 11 AND id <= 15` | `invoiceWorker:p002` |
| `p003` | `16–20` | `id >= 16 AND id <= 20` | `invoiceWorker:p003` |

```mermaid
flowchart TD
    J["invoiceJob"] --> M["Manager: invoiceManager"]
    M --> P["Partitioner: split ID ranges"]
    P --> A["p000: ID 1..5"]
    P --> B["p001: ID 6..10"]
    P --> C["p002: ID 11..15"]
    P --> D["p003: ID 16..20"]
    A --> W1["invoiceWorker:p000"]
    B --> W2["invoiceWorker:p001"]
    C --> W3["invoiceWorker:p002"]
    D --> W4["invoiceWorker:p003"]
    W1 --> DB[("Same invoices table")]
    W2 --> DB
    W3 --> DB
    W4 --> DB
```

All workers access **one physical table**. This is *application-level partitioning* for a job, distinct from:

- **Database table partitioning**: the DBMS manages physical table partitions (e.g., range partitions by date), affecting storage and query planning.
- **Sharding**: data is distributed across multiple database nodes/clusters, typically requiring routing rules and cross-shard transaction handling.
- **Multi-threaded step**: multiple threads execute within a single step; there are no separate `StepExecution` instances per PK range by default.

PK partitioning in Spring Batch works even when the table is not physically partitioned by the DBMS. If the table is physically partitioned, design your query predicates so the DBMS can still perform partition pruning where relevant.

## 2. Prerequisites for Effective PK Range Partitioning

A PK-range partitioning scheme is generally appropriate when:

1. The PK has a **stable total order**, making comparisons and range predicates straightforward; `BIGINT` is the typical example.
2. Every record maps to **exactly one range** and the scan scope is predetermined.
3. Queries use the PK index or an appropriate composite index, avoiding full table scans per worker.
4. Each worker can process its records independently; writes do not cause excessive contention on a shared resource.
5. An idempotent write and restart strategy is in place; partition names and data boundaries can be reproduced deterministically.

**There is no requirement that PKs be contiguous.** If a table has IDs `1, 2, 8, 13, 20`, range `1–5` contains two rows while range `6–10` contains one row. Coverage remains exact, though **workloads across workers may become skewed**.

Do not mechanically apply numeric range splitting to random UUIDs, string PKs, or composite keys. Instead, consider list-based key assignment, indexed hash buckets, or partitioning over a pre-materialized key set.

## 3. Computing Non-Overlapping PK Ranges

Given:

- `minId`: minimum PK value in the processing scope.
- `maxId`: maximum PK value in the processing scope.
- `gridSize`: desired number of partitions.
- `total = maxId - minId + 1`: **keyspace width**, not the actual row count.

Let `n = min(gridSize, total)` (when `total > 0`). Divide `total` into `n` segments; each segment gets base length `total / n` plus at most one extra unit from the remainder. For `1..20` and `n = 4`, we get four equal ranges; for `1..11` and `n = 3`, we get `1..4`, `5..8`, `9..11`.

Every adjacent pair of ranges must satisfy:

```text
partition[i].maxId + 1 == partition[i + 1].minId
partition[0].minId == overall.minId
partition[last].maxId == overall.maxId
```

This rule applies to **closed** intervals `[minId, maxId]`; you may use half-open intervals `[startInclusive, endExclusive)` instead, provided the convention is consistent across both the `Partitioner` and SQL. Confusing `<` and `<=` at boundaries is a common cause of skipped or duplicate rows.

### PK Range Partitioner

`Partitioner` produces a `Map<String, ExecutionContext>`: the **key** is the logical partition identifier; the **context** supplies parameters for the worker to read data. The following class also handles keyspaces smaller than the worker count and checks arithmetic for overflow:

```java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {

    private final long minId;
    private final long maxId;

    // minId/maxId is the fixed range for a job run.
    public IdRangePartitioner(long minId, long maxId) {
        if (minId > maxId) {
            throw new IllegalArgumentException("Empty or invalid PK range");
        }
        this.minId = minId;
        this.maxId = maxId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be > 0");
        }

        // Check for arithmetic overflow if the long range is too wide.
        long total = Math.addExact(Math.subtractExact(maxId, minId), 1L);
        int count = (int) Math.min((long) gridSize, total);
        long baseSize = total / count;
        long remainder = total % count;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long start = minId;

        for (int i = 0; i < count; i++) {
            long length = baseSize + (i < remainder ? 1 : 0);
            long end = Math.addExact(start, length - 1);

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", start);
            context.putLong("maxId", end);

            // Example: p000, p001, p002, ... (stable across restarts).
            String key = String.format(Locale.ROOT, "p%03d", i);
            result.put(key, context);

            // Avoid adding 1 after the last partition when end == Long.MAX_VALUE.
            if (i + 1 < count) {
                start = Math.addExact(end, 1L);
            }
        }

        return result;
    }
}
```

This sample class assumes `minId <= maxId` and a keyspace width representable in a `long`. An empty table should be detected before instantiating `IdRangePartitioner`; do not create a dummy partition with `minId=0, maxId=0` unless ID 0 is actually part of the target set.

Calling `new IdRangePartitioner(1, 20).partition(4)` produces:

```text
p000 -> {minId=1,  maxId=5}
p001 -> {minId=6,  maxId=10}
p002 -> {minId=11, maxId=15}
p003 -> {minId=16, maxId=20}
```

If `1..20` has many gaps, the `Partitioner` still emits the exact ranges above. It splits **keyspace width**, not **record count** or execution duration.

## 4. Wiring the Partitioner in Spring Batch 5.x

The following example builds an invoice processing job with four parallel workers in the same JVM:

- Manager `invoiceManager` requests four partitions.
- Worker `invoiceWorker` processes rows whose `id` falls in its assigned range.
- `JdbcPagingItemReader` reads in ascending `id` order; `JdbcBatchItemWriter` marks `processed = TRUE` by PK.
- The reader is declared `@StepScope` so each `StepExecution` gets its own state and `ExecutionContext` parameters.

The example uses the `invoices` table from the beginning of the lesson, populated with `id = 1..20`, and relies on `DataSource`, `JobRepository`, and `PlatformTransactionManager` infrastructure beans configured by Spring Batch/Spring Boot. `IdRangePartitioner` is the class defined in Section 3.

```java
import java.math.BigDecimal;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class InvoiceJobConfiguration {

    public record InvoiceRow(long id, BigDecimal amount) {}

    @Bean
    public Partitioner invoicePartitioner() {
        // Fixed 1..20 for demo. Production must lock the range for the JobInstance.
        return new IdRangePartitioner(1L, 20L);
    }

    @Bean
    @StepScope
    public JdbcPagingItemReader<InvoiceRow> invoiceReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {

        return new JdbcPagingItemReaderBuilder<InvoiceRow>()
                .name("invoiceReader")
                .dataSource(dataSource)
                .selectClause("SELECT id, amount")
                .fromClause("FROM invoices")
                .whereClause("WHERE id >= :minId AND id <= :maxId")
                .sortKeys(Map.of("id", Order.ASCENDING))
                .parameterValues(Map.of("minId", minId, "maxId", maxId))
                .rowMapper((rs, rowNum) ->
                        new InvoiceRow(
                                rs.getLong("id"),
                                rs.getBigDecimal("amount")))
                .pageSize(5)
                .build();
    }

    @Bean
    @StepScope
    public JdbcBatchItemWriter<InvoiceRow> invoiceWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<InvoiceRow>()
                .dataSource(dataSource)
                .sql("UPDATE invoices SET processed = TRUE " +
                     "WHERE id = :id AND processed = FALSE")
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource("id", item.id()))
                // An already processed row may affect 0 rows on re-run.
                .assertUpdates(false)
                .build();
    }

    @Bean
    public Step invoiceWorker(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader")
            JdbcPagingItemReader<InvoiceRow> reader,
            @Qualifier("invoiceWriter")
            JdbcBatchItemWriter<InvoiceRow> writer) {

        return new StepBuilder("invoiceWorker", jobRepository)
                .<InvoiceRow, InvoiceRow>chunk(5, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean
    public ThreadPoolTaskExecutor invoicePartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("invoice-partition-");
        return executor;
    }

    @Bean
    public Step invoiceManager(
            JobRepository jobRepository,
            @Qualifier("invoicePartitioner") Partitioner partitioner,
            @Qualifier("invoiceWorker") Step worker,
            @Qualifier("invoicePartitionExecutor") TaskExecutor executor) {

        return new StepBuilder("invoiceManager", jobRepository)
                .partitioner("invoiceWorker", partitioner)
                .step(worker)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    public Job invoiceJob(
            JobRepository jobRepository,
            @Qualifier("invoiceManager") Step manager) {
        return new JobBuilder("invoiceJob", jobRepository)
                .start(manager)
                .build();
    }
}
```

**Production data notes:** this example only reads `id` and `amount` and updates a status flag. For complex business logic, place transformations in an `ItemProcessor` and control side effects in the `ItemWriter`. The sample query does not filter `processed = FALSE` in the reader, so a retry may re-read already processed rows while the `UPDATE` remains guarded by the status condition. `assertUpdates(false)` is an intentional choice to illustrate idempotence; in business workflows requiring exactly one row updated, handle `0 rows` explicitly per business rules rather than silently ignoring it.

In real applications, `id` and `amount` map to an appropriate DTO, and SQL must match your DBMS dialect and schema. `gridSize(4)` is the requested partition count; how many workers actually execute concurrently depends on the executor, connection pool, and DB capacity. Each worker requires at least one connection for reading/writing as needed; reserve extra connections for `JobRepository`, the manager, and system tasks.

### Why Use `@StepScope`?

The `ExecutionContext` of `invoiceWorker:p000` contains `minId=1`, `maxId=5`, whereas `invoiceWorker:p001` receives `6..10`. The `@StepScope` annotation lets Spring instantiate a reader bound to each `StepExecution`'s context rather than sharing a single reader with a mutable read cursor across threads. The reader bean name `invoiceReader` can stay identical because the reader's restart metadata is stored in each step execution's **separate context**.

Using `JdbcPagingItemReader` with a unique, stably ordered `id` sort key and range predicates avoids unordered pagination bugs. Do not rely on deep `OFFSET` queries for large workloads because cost typically grows with offset depth; always inspect the actual SQL generated by the JDBC paging provider for your active dialect.

## 5. Locking the Dataset Before Splitting: Crucial for Restarts

With mutable data, querying `MIN(id), MAX(id)` and immediately partitioning only defines **numeric bounds**—it does not create a consistent snapshot of existing rows. Between boundary discovery and worker execution, other transactions may insert or update rows. Monotonically increasing PKs also do not guarantee that all transactions with smaller IDs have already committed.

A stable design approach:

1. **Define the eligible record set** via a meaningful `business cutoff` or snapshot (such as a cutoff date or batch ID), rather than trusting `MAX(id)` alone.
2. **Freeze boundaries** and filter parameters per `JobInstance`: pass them via identifying `JobParameters` or compute them in a preparation step and persist them in `ExecutionContext`.
3. Generate the partition map with **unchanged keys and ranges** across retries and restarts of the same `JobInstance`.
4. Ensure the writer can safely re-execute; if external messages or APIs are involved, use idempotency keys, outbox patterns, or appropriate delivery guarantees.
5. If a truly immutable snapshot is required, consider a staging table/materialized ID list or DBMS-appropriate snapshot/locking techniques per your SLA, rather than assuming live table reads always see the same row set.

Example of fetching initial bounds:

```sql
SELECT MIN(id) AS min_id, MAX(id) AS max_id
FROM invoices
WHERE processed = FALSE;
```

This query **only illustrates finding initial bounds**; it is insufficient by itself to guarantee zero missed rows if concurrent transactions write to the table. If `processed` changes during execution, re-running this query on restart could return different bounds. It is far safer to persist the locked bounds up front and reuse them on restart.

Consider a first run that created three partitions `p000`, `p001`, `p002`. If `p001` fails while the other two succeed, Spring Batch uses saved metadata to re-run only what is needed. However, if you rename the worker, change key `p001`, shift ID boundaries, or point `p001` at a different dataset, `StepExecution` history becomes inconsistent and can cause skipped or duplicated work.

**Do not change `gridSize` to "re-split faster" when restarting the same `JobInstance`.** The splitter normally restores partitions and grid metadata from the prior execution. If you need to partition the dataset with a different strategy, start a new job run with explicit deduplication rules.

## 6. From Equal ID Width to Real Workload Balancing

Equal-width **keyspace** splitting is fast, simple to implement, and leverages the PK index. Still, if one worker processes 100 rows while another processes 1 million rows, total runtime is dictated by the slowest worker.

### 6.1. Measuring Skew Before Increasing Partition Count

You can count rows per range to detect skew:

```sql
SELECT COUNT(*) AS row_count
FROM invoices
WHERE id >= :minId AND id <= :maxId;
```

Track at least the following per partition: rows read/written, runtime, throughput (rows/sec), errors/retries, connection wait time, lock waits, CPU, and disk I/O. Even partitions with identical row counts can show uneven runtimes due to joins, payload sizes, contention, or variable per-row business logic.

### 6.2. Strategies When PK Distribution Is Sparse or Skewed

| Strategy | How it works | When to choose | Notes |
| --- | --- | --- | --- |
| Equal-width PK range | Split `[minId, maxId]` evenly | Numeric PK grows relatively evenly, simple dataset | Unbalanced if many ID gaps exist |
| Equal-row-count boundaries | Find PK milestones so each range holds roughly equal rows | Heavily skewed data, fewer but relatively large partitions | Computing milestones has cost; milestones must be saved for restart |
| Many small ranges, more partitions than workers | Create many logical partitions and let the executor pull them gradually | Per-range processing time is unpredictable | Increases `StepExecution` count and metadata; requires benchmarking |
| Indexed shard/bucket split | Route via a precomputed bucket column or mapping table | PK cannot be ranged cleanly, UUIDs, or complex distribution | Direct `MOD(id, N)` often defeats B-tree indexes |
| Materialized ID list | Snapshot eligible IDs into a staging table, split by sequence or batch ID | Needs a stable snapshot and complex filter predicates | Must manage staging table lifecycle and cleanup |

For example, if IDs exist only in `1..100` and `900001..900100`, splitting into four equal-width ranges almost certainly leaves some workers empty. Setting boundaries by actual row counts is more effective. Still, quantile boundaries only balance row counts—not execution time if individual rows vary in processing cost.

For variable workloads, you might create 100–200 logical partitions for a pool of 8–16 workers instead of 8 huge partitions. This is **an example to benchmark**, not a fixed optimal ratio; too many partitions increase metadata volume, startup queries, and framework overhead.

## 7. SQL and Database Resource Design for PK Partitioning

PK-range partitioning only improves speed when queries and the database actually support it:

**Indexes and Execution Plans**

```sql
-- Example: condition that can leverage the PK index.
SELECT id, amount
FROM invoices
WHERE id >= :minId AND id <= :maxId
ORDER BY id;
```

The PK index normally supports range scans; if you also filter on `tenant_id`, `status`, `created_at`, or join other tables, inspect composite indexes and execution plans on your specific DBMS. Do not assume having a PK index makes every parallel query optimal. On PostgreSQL, run `EXPLAIN (ANALYZE, BUFFERS)` against sample queries in a test environment to verify actual row counts, index vs. sequential scans, and buffer reads.

**Transactions and Locking**

- Avoid overlapping PK ranges. This reduces the chance of two workers updating the same row, though contention can still occur on secondary tables, unique indexes, triggers, or shared business locks.
- Choose a `chunkSize` small enough to bound transaction duration and memory buffering, yet large enough to amortize commit overhead. The `chunk(5)` example above is for observability, not production sizing.
- If the writer updates the source table while the reader pages through it, analyze filter interactions, isolation level, and sort order; keyset paging on a unique PK is typically easier to reason about than offset paging.
- Retries for deadlocks/timeouts must have bounded limits and appropriate backoff; retries do not automatically make external non-DB updates idempotent.

**Connection Pools and Concurrency Limits**

Suppose `N = 8` partitions run concurrently. Readers, writers, and `JobRepository` may need multiple connections at different moments; size the pool based on actual transaction usage and configuration. Start with enough connections for all active workers plus headroom, then watch connection wait time, DB CPU, locks, and I/O. Increasing `gridSize`, thread pool size, and JDBC pool size indefinitely can slow the database down due to contention.

**Multi-Node Distribution**

In remote partitioning, the manager still divides PK ranges and sends corresponding `StepExecution`/`ExecutionContext` metadata to workers. Every node must reach the DB and `JobRepository` per your deployment topology, and **cluster-wide** connections must stay within DB limits. ID ranges must stay deterministic regardless of which node runs a partition; hostnames or thread names must never be part of the partition key.

## 8. Monitoring Results and Detecting Stalled Partitions

In the example, `StepExecution` names are created as `invoiceWorker:p000`, `invoiceWorker:p001`, etc. Query the metadata tables to inspect statuses and timings:

```sql
SELECT STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

If one worker is consistently slow, use `STEP_NAME` to look up its `minId/maxId` context in `BATCH_STEP_EXECUTION_CONTEXT` via `STEP_EXECUTION_ID` (context data is serialized in metadata; how to decode it depends on your Spring Batch version's serializer/schema). Log `jobExecutionId`, `stepExecutionId`, `stepName`, `minId`, `maxId`, and per-partition metrics rather than relying on thread names.

Example status after a failure:

```text
invoiceManager       FAILED
invoiceWorker:p000   COMPLETED
invoiceWorker:p001   COMPLETED
invoiceWorker:p002   FAILED
invoiceWorker:p003   COMPLETED
```

In a restartable `JobInstance`, failed partitions can be re-executed using saved metadata. Completed partitions are typically skipped by default unless explicitly configured to re-run. Never delete metadata to force a restart: you risk losing reader contexts and checkpoints.

### Troubleshooting Checklist

| Symptom | Check first | Remediation |
| --- | --- | --- |
| Missing records at boundaries | `>=`, `<=`, boundary math, and context mapping | Standardize on closed or half-open intervals; verify full coverage |
| One partition consistently slow | Actual row count, lock waits, query plan, data skew | Adjust boundaries or increase logical partition count after profiling |
| App CPU idle while job is slow | JDBC pool, DB CPU/IO, network, slow queries | Tune SQL/indexes and reduce concurrency causing contention |
| Output changes after restart | Stability of partition keys, snapshot, filters, and bounds | Persist boundaries and eligible dataset for the `JobInstance` |
| Rows processed twice | Non-idempotent writes, retries, or overlapping ranges | Make writes idempotent, use business keys, and control delivery |
| Reader reports wrong state across workers | Shared mutable reader, missing `@StepScope` | Instantiate a stateful reader per `StepExecution` |
| Excessive metadata | Partitions too small, creating too many `StepExecution` rows | Merge ranges, measure overhead, and reduce partition count |
| More deadlocks as threads increase | Writes to shared resources, indexes/triggers, lock ordering | Align write order, lower parallelism, retry with backoff |

## 9. PK Partitioning or Another Approach?

Not every table with a PK should be split by PK range. Evaluate **how you read**, **how you write**, and **correctness boundaries**.

| Workload characteristic | Typical suitable approach |
| --- | --- |
| Large table, `BIGINT` PK, reading many independent rows | PK range partitioning with a keyset-based reader |
| Extremely skewed record distribution across PK | Row-count-balanced boundaries or many small chunks/ranges |
| Only a small fraction of a huge table is eligible | Staging PK list, or filter-indexed query followed by partitioning |
| PK is a random UUID | Secondary bucket/indexed column or ID list; avoid arbitrary string range splits |
| Work depends on global ordering or updates a single shared resource | Consider lower parallelism, serializing critical sections, or redesigning the data model |
| Every row calls a rate-limited external API | Throughput-limited batching, idempotency, and backoff; worker count is governed by the API |
| Multiple worker nodes, shared dataset | Remote partitioning with durable context and cluster-wide DB load management |

Start from a single sequential job with a clear baseline, benchmark 2, 4, and 8 partitions, and compare throughput, runtime, error rate, DB CPU/I/O, and connection wait time. The optimal operating point often arrives **before** saturating all CPU cores across every machine, because the database itself becomes the bottleneck.

## 10. Knowledge Check Exercises

**Exercise 1 – Splitting ranges.** Target records span `id=10..22` with `gridSize=4`. Using the `IdRangePartitioner` algorithm in Section 3, what are the resulting ranges?

**Hint/Answer:** `total = 13`, `baseSize = 3`, `remainder = 1`; the ranges are `p000=10..13`, `p001=14..16`, `p002=17..19`, `p003=20..22`. Every ID belongs to exactly one range.

**Exercise 2 – Sparse PKs.** A table has 100 million rows scattered across IDs 1 through 1 trillion. Will equal-width ID splitting guarantee balanced workers?

**Hint/Answer:** No. Measure `COUNT(*)`/throughput per range; consider row-count-based boundaries or staging an ID list.

**Exercise 3 – Restarts.** After partitions `p000` and `p001` complete, `p002` fails. Should you restart using partition keys generated from random UUIDs on each run?

**Hint/Answer:** No. Keys and data ranges must remain stable to match history in `JobRepository`. Side effects must also tolerate re-execution.

**Exercise 4 – Scaling up.** Changing `gridSize` from 8 to 32 caused throughput to drop. What would you measure first?

**Hint/Answer:** Query plans, per-partition speed, JDBC pool wait times, DB CPU/I/O, lock contention, commit/rollback times, read/write latency, and metadata overhead. Lower concurrency if the DB is overloaded.

## 11. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and remote partitioning.
- [Spring Batch Reference — Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers.html): item reader and writer types, including JDBC.
- [Spring Batch API — Partitioner](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/Partitioner.html): `Map<String, ExecutionContext>` output of partitioning.
- [Spring Batch API — JdbcPagingItemReader](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/item/database/JdbcPagingItemReader.html): paged queries and reader state for restarts.

**Key Takeaway:** Primary key partitioning assigns disjoint key ranges to multiple Spring Batch workers. It excels when PK ranges are computed accurately, keys/ranges remain stable across restarts, readers hold isolated state, SQL leverages indexes, and the database sustains the concurrency level. **Get data correctness right first, measure bottlenecks second, and scale worker count last.**
