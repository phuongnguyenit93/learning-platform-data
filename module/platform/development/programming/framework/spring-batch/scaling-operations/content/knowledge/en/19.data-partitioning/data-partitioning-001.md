# Primary Key Range Partitioning in Spring Batch

## 1. Introduction and Objectives

In the **Data Partitioning** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, a fundamental problem is how to process millions of records without forcing a single step to read and write all of them sequentially. **Primary key range partitioning** solves this problem by creating multiple independent ID ranges and assigning each range to a worker.

For example, the `orders_staging` table has one million rows with numeric primary key `id`. Instead of having one reader read from start to finish, we create four ranges: `[1, 250000]`, `[250001, 500000]`, `[500001, 750000]`, and `[750001, 1000000]`. Each worker step reads the rows whose ID satisfies the assigned range condition. If the workers are sufficiently independent and resources permit, they can run concurrently via a `TaskExecutor` or across different processes via remote partitioning.

This lesson connects to the module's objective: scaling Spring Batch through **multi-threaded steps, parallel steps, partitioning, and distributed processing**, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and choosing an architecture suited to CPU, database, memory, and external services.

After this lesson, you should know how to:

- Compute primary key ranges accurately without overlapping or leaving gaps in the ID domain.
- Configure `Partitioner`, `ExecutionContext`, `@StepScope`, and worker steps in Spring Batch.
- Handle sparse primary keys, skewed data, empty batches, and `BIGINT` boundary edge cases.
- Keep source data stable, guarantee transaction/restart behavior, and avoid duplicate processing on retry.
- Evaluate the partition count, concurrent worker count, throughput, and actual resource usage.

## 2. What Is a Range? Boundary Conventions and Invariants

With numeric primary keys, a partition can be represented by `minId` and `maxId`. In this lesson, we use an **inclusive range on both ends**: `[minId, maxId]`.

```sql
SELECT id, customer_id, total_amount
FROM orders_staging
WHERE id >= :minId
  AND id <= :maxId
ORDER BY id ASC;
```

Necessary conditions for correct partitioning:

1. **No overlap:** an ID belongs to at most one range.
2. **No gaps in the key domain:** the lower bound of the next partition equals the upper bound of the previous partition plus one.
3. **Full coverage:** the first range starts at `MIN(id)`, and the last range ends at `MAX(id)` of the selected input set.

For example, suppose the ID domain runs from 101 to 125, totaling 25 values, and we want to split into four partitions. We divide to get quotient `q = 25 / 4 = 6` and remainder `r = 25 % 4 = 1`; the first partition has 7 values, and the remaining partitions each have 6.

| Partition | Lower bound | Upper bound | Key domain width |
| --- | ---: | ---: | ---: |
| partition0 | 101 | 107 | 7 |
| partition1 | 108 | 113 | 6 |
| partition2 | 114 | 119 | 6 |
| partition3 | 120 | 125 | 6 |

The total width is 25 and no ID belongs to two partitions. If you use ranges `[1, 250]` and then `[250, 500]` with a `BETWEEN` query, ID 250 will be read **twice**. You must change the second range to `[251, 500]` or use a half-open interval convention `[start, endExclusive)` consistently across the entire system.

**Distinguish between ID domain and row count:** a range spanning 100,000 IDs can still contain only 10 records if many IDs were deleted, never allocated, or belong to another batch. A formula that evenly divides the key domain does **not** automatically distribute record counts or processing times evenly.

## 3. Spring Batch Partitioning Architecture

Spring Batch uses a **manager step** to split data into partitions; each partition typically corresponds to one `StepExecution` of the same worker step, but with its own `ExecutionContext`.

```text
             Job: importOrders
                    |
             managerStep
                    |
       OrderIdRangePartitioner
           /        |         \
      partition0 partition1 partition2 ...
       min/max    min/max    min/max
           \        |         /
            TaskExecutor (local)
           /        |         \
      workerStep workerStep workerStep
       Reader0    Reader1    Reader2
           |        |         |
          separate chunks + transactions
                    |
        JobRepository / checkpoint
```

| Component | Role |
| --- | --- |
| `Partitioner.partition(gridSize)` | Returns a map of partition name → `ExecutionContext`, containing ID bounds and filter parameters. |
| Manager step | Coordinates worker steps, aggregates status, and handles partitioning metadata. |
| Worker step | Reads, processes, and writes its assigned range; has its own `StepExecution`. |
| `@StepScope` | Creates/retrieves the reader bean per StepExecution, binding values from the context at runtime. |
| `TaskExecutor` | Provides execution threads for workers in **local partitioning** within a single JVM. |
| `JobRepository` | Persists `JobExecution`, `StepExecution`, `ExecutionContext`, and recovery metadata. |

`gridSize` is only a hint for the number of partitions the `Partitioner` should create. The executor may have fewer threads. For example, with 20 partitions and a 4-thread pool, four workers can execute concurrently while the other partitions wait their turn. **Do not confuse the number of partitions with the number of threads**.

Local partitioning uses threads within the same JVM; remote partitioning requires a messaging mechanism, separate worker processes, and recovery rules when messages are lost or a worker dies. A `TaskExecutor` alone does not distribute data over the network.

Spring Batch partitioning is also different from **database table partitioning**. A Spring Batch `Partitioner` divides processing work; it does not automatically create storage partitions, shards, or indexes in the database.

## 4. Input Preconditions: Primary Key, Filters, and Snapshot

We use PostgreSQL and a staged dataset frozen by the `batchId` parameter:

```sql
CREATE TABLE orders_staging (
    id            BIGINT PRIMARY KEY,
    batch_id      VARCHAR(80) NOT NULL,
    customer_id   BIGINT NOT NULL,
    total_amount  NUMERIC(18, 2) NOT NULL
);

CREATE INDEX idx_orders_staging_batch_id_id
    ON orders_staging (batch_id, id);
```

A job instance processes, for example, `batchId = nightly-2026-11-26`. Before running, the ingestion pipeline must **freeze membership** for this batch: do not insert, delete, modify `id`, or modify `batch_id` for rows belonging to the batch while the job is running or restarting. This is a critical assumption for stable reading.

Fetching bounds:

```sql
SELECT MIN(id) AS min_id, MAX(id) AS max_id
FROM orders_staging
WHERE batch_id = :batchId;
```

After splitting into ranges, each worker reads:

```sql
SELECT id, customer_id, total_amount
FROM orders_staging
WHERE batch_id = :batchId
  AND id >= :minId
  AND id <= :maxId
ORDER BY id ASC;
```

**The batch filter condition must be identical** in both the bounds query and the reader query. If you forget `batch_id` in the worker, records from other batches whose IDs fall within the range may also be read.

Check these prerequisites before choosing this technique:

- The primary key must be unique, immutable, and of a type suitable for ranges. `BIGINT`/`INTEGER` are typical cases; UUID v4 lacks useful density and ordering compared to auto-increment keys.
- The worker query has index support. A composite index `(batch_id, id)` can help the query filter by batch and scan the ID range; use `EXPLAIN (ANALYZE, BUFFERS)` to verify with real data.
- Each record is independent, or dependent records are properly grouped into the same scope; if multiple workers update the same account/balance concurrently, locking or business ordering can become an issue.
- There is a strategy to keep the input set stable across failures and restarts.

A `batch_id` column alone does **not** guarantee a snapshot: there must be a workflow transitioning the batch status from loading to finalized, or an immutable table/list of IDs for the run. Using `MAX(id)` alone also does not eliminate the possibility of backfill records with smaller IDs being inserted after the job starts.

## 5. Computing Ranges Without Overflow or Empty Intervals

Given the domain `[minId, maxId]`, the total number of integer values mathematically is:

\[
L = maxId - minId + 1
\]

If we want to create `P` partitions with `1 ≤ P ≤ L`, let:

\[
q = \lfloor L/P \rfloor,\qquad r = L\bmod P
\]

The first `r` partitions have width `q+1`, and the subsequent partitions have width `q`. Consequently, every width is positive. With `long`, `maxId - minId + 1` can overflow if the domain is too large; we can compute with `BigInteger` and then convert each bound (which lies within the database ID domain) back to `long`.

The algorithm can be verified using two loop invariants:

```text
lower[i] = cursor
upper[i] = cursor + width[i] - 1
new cursor = upper[i] + 1
```

The widths sum to `r(q+1) + (P-r)q = L`. Hence the first range starts at minId, the last range ends at maxId, and consecutive ranges do not overlap.

If there are no records, `MIN(id)` and `MAX(id)` return `NULL`: you must explicitly define empty-batch behavior (for example, create no worker partitions and complete cleanly). Never replace `NULL` with 0 and accidentally read out-of-scope data.

## 6. Implementing the Partitioner in Java

The example uses **Spring Batch 5.x**, Java 17+, and PostgreSQL. The code snippets focus on partitioning; the application needs additional imports, datasource configuration, JobRepository, transaction manager, and domain writer.

```java
public final class OrderIdRangePartitioner implements Partitioner {

    private final JdbcTemplate jdbcTemplate;
    private final String batchId;

    public OrderIdRangePartitioner(JdbcTemplate jdbcTemplate, String batchId) {
        this.jdbcTemplate = jdbcTemplate;
        this.batchId = batchId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        Map<String, Object> bounds = jdbcTemplate.queryForMap(
            """
            SELECT MIN(id) AS min_id, MAX(id) AS max_id
            FROM orders_staging
            WHERE batch_id = ?
            """,
            batchId
        );

        if (bounds.get("min_id") == null) {
            return Collections.emptyMap();  // The batch has no rows.
        }

        long minId = ((Number) bounds.get("min_id")).longValue();
        long maxId = ((Number) bounds.get("max_id")).longValue();

        BigInteger one = BigInteger.ONE;
        BigInteger total = BigInteger.valueOf(maxId)
            .subtract(BigInteger.valueOf(minId))
            .add(one);

        int partitionCount =
            total.compareTo(BigInteger.valueOf(gridSize)) < 0
                ? total.intValueExact()
                : gridSize;

        BigInteger[] qr = total.divideAndRemainder(
            BigInteger.valueOf(partitionCount)
        );
        BigInteger baseWidth = qr[0];
        int extra = qr[1].intValueExact();

        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        BigInteger cursor = BigInteger.valueOf(minId);

        for (int i = 0; i < partitionCount; i++) {
            BigInteger width = baseWidth.add(
                i < extra ? one : BigInteger.ZERO
            );
            BigInteger upper = cursor.add(width).subtract(one);

            ExecutionContext context = new ExecutionContext();
            context.putString("batchId", batchId);
            context.putLong("minId", cursor.longValueExact());
            context.putLong("maxId", upper.longValueExact());

            partitions.put("partition" + i, context);
            cursor = upper.add(one);
        }

        return partitions;
    }
}
```

Explanation of design choices:

- `gridSize` must be positive; the number of partitions does not exceed the number of ID values in the domain.
- `BigInteger` prevents overflow when computing the total width and intermediate bounds, while `ExecutionContext.putLong` preserves the exact database ID type.
- `LinkedHashMap` preserves partition insertion order, but **does not guarantee execution or commit order**.
- `partition0`, `partition1`, ... are deterministic names that must remain stable to support restart.
- `batchId` is stored alongside each range so the reader uses the exact right input set.

This algorithm creates **equal-width intervals across the key domain**; it has no knowledge of record counts in each interval. If data is very sparse, one or more partitions may contain zero items; you still need to measure actual overhead. For empty batches, returning an empty map should be tested in the manager configuration and aligned with application operational criteria.

## 7. Reading the Exact Range with @StepScope

The worker's reader bean needs to retrieve `batchId`, `minId`, and `maxId` from the partition's `ExecutionContext`. `@StepScope` provides **late binding** when the StepExecution starts, giving each worker its own reader and checkpoint state.

```java
@Bean
@StepScope
public JdbcPagingItemReader<OrderRow> rangeReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['batchId']}") String batchId,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    PostgresPagingQueryProvider provider = new PostgresPagingQueryProvider();
    provider.setSelectClause("id, customer_id, total_amount");
    provider.setFromClause("orders_staging");
    provider.setWhereClause(
        "batch_id = :batchId AND id >= :minId AND id <= :maxId"
    );
    provider.setSortKey("id");

    return new JdbcPagingItemReaderBuilder<OrderRow>()
        .name("rangeReader")
        .dataSource(dataSource)
        .queryProvider(provider)
        .parameterValues(Map.of(
            "batchId", batchId,
            "minId", minId,
            "maxId", maxId
        ))
        .pageSize(200)
        .rowMapper((rs, rowNum) -> new OrderRow(
            rs.getLong("id"),
            rs.getLong("customer_id"),
            rs.getBigDecimal("total_amount")
        ))
        .saveState(true)
        .build();
}
```

With the illustrative domain record:

```java
public record OrderRow(
    long id,
    long customerId,
    BigDecimal totalAmount
) {}
```

Key takeaways:

- `sortKey("id")` uses a unique, immutable primary key, which is required for stable paging and state recovery.
- `pageSize(200)` is the number of records fetched per reader page. This is a different setting from **chunk size** (the target number of items per transaction).
- `saveState(true)` enables the reader to persist its position/metadata, but **cannot fix a mutating dataset or a non-idempotent writer**.
- A reader scoped to **StepExecution** does not mean each thread gets a separate instance inside a multi-threaded step. Here each worker partition has its own StepExecution, so you do not need to attach an executor to the worker step itself.
- Do not assume all JDBC/file reader implementations are thread-safe. If you swap the reader or use another processing setup, read its contract and test failures/restarts.

Spring Batch's `JdbcPagingItemReader` manages pagination based on its sort key and state. Do not assume paging is simply `OFFSET`, and do not mutate the reader's own filter while reading.

## 8. Wiring the Worker Step, Manager Step, and Job

In this illustrative Spring Batch 5.x configuration, a four-thread pool executes local partitions. The `orderWriter` bean can write to the target table via an ID-based upsert; it must be safe under concurrency and retries.

```java
@Configuration
public class OrderRangeBatchConfig {

    @Bean
    @StepScope
    public Partitioner orderRangePartitioner(
            JdbcTemplate jdbcTemplate,
            @Value("#{jobParameters['batchId']}") String batchId) {
        return new OrderIdRangePartitioner(jdbcTemplate, batchId);
    }

    @Bean
    public ThreadPoolTaskExecutor rangePartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("range-worker-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step rangeWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("rangeReader")
            JdbcPagingItemReader<OrderRow> rangeReader,
            @Qualifier("orderWriter")
            ItemWriter<OrderRow> orderWriter) {

        return new StepBuilder("rangeWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(200, transactionManager)
            .reader(rangeReader)
            .writer(orderWriter)
            .build();
    }

    @Bean
    public Step rangeManagerStep(
            JobRepository jobRepository,
            @Qualifier("rangeWorkerStep") Step workerStep,
            @Qualifier("orderRangePartitioner") Partitioner partitioner,
            @Qualifier("rangePartitionExecutor") TaskExecutor executor) {

        return new StepBuilder("rangeManagerStep", jobRepository)
            .partitioner("rangeWorkerStep", partitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
    }

    @Bean
    public Job importOrdersJob(
            JobRepository jobRepository,
            @Qualifier("rangeManagerStep") Step managerStep) {

        return new JobBuilder("importOrdersJob", jobRepository)
            .start(managerStep)
            .build();
    }
}
```

This is a wiring skeleton for learning purposes; `orderWriter`, the datasource, and infrastructure beans are configured in the application. The `batchId` parameter must be provided and validated before the job starts.

Based on the configuration above:

1. The job starts at `rangeManagerStep`. The manager creates multiple `rangeWorkerStep` workers rather than an independent `JobInstance` per range.
2. `gridSize(4)` is a hint to the partitioner for the number of ranges; the algorithm may produce fewer if the domain has fewer values.
3. The four-thread pool throttles concurrent workers; queue capacity is the number of queued tasks, **not additional threads**.
4. `rangeWorkerStep` does **not** have `taskExecutor(...)`, because concurrency already happens at the manager step level.
5. The reader receives per-partition parameters; the writer must be stateless or have proper state isolation/synchronization.

An application with multiple concurrent jobs or flows must also account for the total number of workers sharing the same database/API, not just a single `rangeManagerStep`.

## 9. Skew from Sparse IDs and Mitigation Strategies

Suppose the actual table only contains:

```text
10, 11, 50, 51, 52, 1000, 1001, 1002
```

The domain `[10,1002]` has 993 values, split into 3 ranges of width 331:

| Partition | Range | Actual rows |
| --- | --- | ---: |
| P0 | 10–340 | 5 |
| P1 | 341–671 | 0 |
| P2 | 672–1002 | 3 |

P1 is empty, and P0 has more rows than P2. When row counts or per-record processing costs vary heavily, one slow partition prolongs the entire job even while other workers sit idle. Therefore, **splitting the key domain evenly does not mean splitting the workload evenly**.

There are several ways to adjust:

| Strategy | Pros | Trade-offs |
| --- | --- | --- |
| Even range split via MIN/MAX | Cheap and easy to prove correct. | Imbalanced when IDs are sparse. |
| Split by ID quantiles or estimated row count | Ranges have roughly equal record counts. | Requires statistics, sampling, or expensive queries. |
| Create more small ranges than workers | Workers pick up successive short ranges, reducing skew impact. | Increases metadata, scheduling, and step initialization overhead. |
| Partition by date, tenant, shard, or business key | Matches locality or business constraints. | Must ensure independent groups; groups can still be heavily skewed. |
| Based on historical processing time | Can balance actual work better than counts. | Must refresh estimates as data changes. |

You can use an observation query:

```sql
SELECT COUNT(*)
FROM orders_staging
WHERE batch_id = :batchId
  AND id >= :minId
  AND id <= :maxId;
```

However, running `COUNT(*)` repeatedly on a huge table can be expensive. If quantile-based splitting is needed, consider stored statistics, sampling, or a pre-materialized ID list. Measure **per-partition duration**; two ranges with the same row count can still differ in runtime if one range makes more external API calls.

## 10. Mutating Data: New Records, Key Changes, and Deletions

**New records with IDs above the upper bound:** once the manager locks `maxId = 1000`, a new record with `id = 1001` belongs to no partition. This may be the intended outcome if that record is meant for the next batch.

**New records with IDs in the middle:** if an upstream process backfills `id = 400` in the same `batchId` after the worker has already passed that region, the record can be missed. If it appears before being read, it may be included in the output. Range partitioning does not create a cross-transaction snapshot.

**Records changing filter columns:** if `batch_id` or a status column used in the filter is modified while a worker is reading, the reader may observe a shifting result set during paging. Even with a stable sort key, do not rely on mutating data without verification.

**Deleted records:** a record initially present in the batch that gets deleted before a worker reads it will no longer appear; initial `MIN/MAX` bounds cannot prevent this.

Safe mitigations include immutable batch staging, business-level locking/versioning, or materializing the exact list of keys to process for the run. Transaction isolation helps within individual transactions, but a job spanning many chunks, connections, and workers **does not automatically share a single snapshot** from start to finish.

## 11. Transactions, Retries, and Restarts

Each partition has its own `StepExecution` and `ExecutionContext`. Within a partition, chunks still commit/roll back according to the step's transaction boundaries.

```text
P0: chunk1 COMMIT -> chunk2 COMMIT -> COMPLETED
P1: chunk1 COMMIT -> chunk2 FAIL   -> FAILED
P2: chunk1 COMMIT -> chunk2 COMMIT -> COMPLETED

Restarting a matching JobInstance:
  - metadata identifies completed vs. incomplete partitions;
  - FAILED partition resumes per checkpoint/restart policy;
  - already COMMITTED results in other partitions are not globally rolled back.
```

To restart properly, ensure:

1. **Deterministic and stable partition names:** `partition0`, `partition1`, ... Never generate random names each time `partition()` is called.
2. **Stable range bounds and batch membership:** on restart, do not silently repartition data into different boundaries, which causes written work to be lost or duplicated.
3. **Valid reader checkpoint:** `saveState(true)`, unique sort key, stable source, and proper `@StepScope`. Changing to `saveState(false)` is not a fix for thread safety or restart issues.
4. **Idempotent writer:** chunk retries can repeat operations if the system cannot roll back side effects. You need unique constraints, upserts, idempotency keys, or an outbox/dedup mechanism.
5. **Reconciliation by business key:** `BatchStatus.COMPLETED` and matching counts are not enough to prove there are no missing or duplicate keys.

An example of an idempotent write to a target table in PostgreSQL:

```sql
INSERT INTO orders_result (id, batch_id, normalized_amount)
VALUES (:id, :batchId, :normalizedAmount)
ON CONFLICT (id)
DO UPDATE SET
    batch_id = EXCLUDED.batch_id,
    normalized_amount = EXCLUDED.normalized_amount;
```

An upsert is only truly safe when records for the same ID compute compatible results with no competing newer versions. If results depend on order, you must include explicit versioning or conditional update predicates.

**Restarting differs from running a new job instance.** Restarting a failed instance relies on prior metadata and the identifying job parameters. A new instance may have a different snapshot or scope. Do not confuse recomputing bounds on a new run with recovering an in-progress instance.

Mandatory scenarios to test:

- One partition fails mid-way after other partitions have already committed. Restart, then reconcile the ID sets.
- Process crashes after an external non-DB side effect occurred but before state was persisted. Retry must not produce duplicate side effects.
- Empty batch, single-ID batch, IDs with large gaps, and domains near the `BIGINT` limit.
- Input data causing repeated transient failures; retry/skip configurations must not cause unbounded load amplification on the API/DB.

Example preliminary count check:

```sql
SELECT COUNT(*) AS input_count
FROM orders_staging
WHERE batch_id = :batchId;

SELECT COUNT(*) AS output_count, COUNT(DISTINCT id) AS unique_count
FROM orders_result
WHERE batch_id = :batchId;
```

Matching counts are **not sufficient**: two sets can contain different IDs yet have the same count. When accuracy is required, compare both ID sets using `EXCEPT`/anti-join and additionally reconcile monetary totals or checksums.

## 12. Thread Safety and Practical Resource Limits

Partitioning isolates state by `StepExecution` instead of having multiple threads share a single reader in a multi-threaded step. However:

- `@StepScope` on the reader creates a separate context per partition; singleton processors/writers **can still be shared** across workers. Keep processors stateless, make writers thread-safe, or manage state at step scope.
- Do not add `taskExecutor(...)` to the **worker step** just to speed things up without verifying thread safety of the reader, checkpoint, and writer. Doing so causes multiple chunks in the same partition to share state.
- Each worker can hold a JDBC connection, page buffer, chunk buffer, and other resources. Increasing `gridSize`, pool size, and chunk size simultaneously can cause heap, GC, and connection wait spikes.
- Retries, skips, and HTTP calls are common sources of burst load. Enforce rate limits, timeouts, and caps on workers hitting downstream services.

A rough estimate:

```text
concurrent workers ≈ min(ready partitions, executor active capacity)
but throughput is still bounded by CPU, DB, network, and API
```

Configuring a four-thread pool does not mean only four database connections are needed: `JobRepository`, other users, other flows, and background tasks also consume connections. Reserve resource budgets and headroom for the entire application.

If the database is lock-bound or I/O-saturated, adding more workers can worsen total runtime. If workers sit idle because one partition is oversized, improving the split strategy or creating more smaller partitions may help more than increasing thread count.

## 13. Benchmarking and Observability

Start with a sequential baseline on the **same dataset**, keeping infrastructure and workload constant. Then incrementally raise concurrency while verifying correctness alongside performance.

| Run | Grid size | Pool size | Chunk size | Objective |
| --- | ---: | ---: | ---: | --- |
| Baseline | 1 | 1 | 200 | Time/record, data correctness. |
| A | 4 | 2 | 200 | Benefit of concurrent execution. |
| B | 8 | 4 | 200 | Range balance and pool utilization. |
| C | 16 | 4 | 200 | Do more smaller ranges reduce skew? |
| D | 16 | 8 | 200 | Can the DB/API sustain more workers? |

Minimum metrics to observe:

| Metric | Signals to watch for |
| --- | --- |
| Items/s, elapsed time per partition | Hot partitions, empty partitions, actual throughput. |
| Reader/write/commit latency | Whether the bottleneck shifts from CPU to DB. |
| Active threads, queue depth, rejected tasks | Whether the executor is saturated or overloaded. |
| DB connection wait, lock wait, deadlocks | Increasing contention as concurrency scales. |
| CPU, heap, GC pauses, I/O | JVM or host resource saturation. |
| Retries, skips, failed/restarted steps | Reliability under higher concurrency. |
| Duplicate/missing IDs, checksum/amount totals | Business correctness after runs and restarts. |

With `T(1)` as the single-worker duration and `T(N)` as the N-worker duration, `speedup = T(1) / T(N)`. For example, hypothetically if a job takes 50 minutes with one worker and 18 minutes with four workers, the speedup is about `2.78x`, lower than `4x` due to overhead, contention, and imbalance. Never accept a faster configuration if it produces missing/duplicate output or breaks restartability.

## 14. When to Choose Another Approach

| Situation | Alternative to consider |
| --- | --- |
| No suitable ordered numeric key | Partition by date/tenant/shard, hash, or a snapshotted ID list. |
| UUID distribution is hard to range-split evenly | Hash partitioning or partitioning by a business key with locality. |
| Sparse data with severe density skew | Quantile/count-based boundaries or more smaller ranges. |
| Records depend on global ordering | Keep the step sequential or design explicit synchronization. |
| Multiple records update the same entity | Partition by entity/business key to avoid cross-partition contention. |
| Continuously mutating data that cannot be snapshotted | Queue/event stream, materialized list, or an appropriate CDC mechanism. |
| Need multiple machines | Remote partitioning or remote chunking, with messaging and worker management. |
| Bottleneck is DB connections, locks, or API rate limits | Optimize downstream resources before adding threads/partitions. |

## 15. Practice Exercises

**Exercise 1 — Computing ranges:** `minId = 100`, `maxId = 112`, and `gridSize = 4`. Total 13 values, quotient 3, remainder 1. The correct ranges are `[100,103]`, `[104,106]`, `[107,109]`, `[110,112]`.

**Exercise 2 — Finding a boundary bug:** P0 reads `[1,500]` and P1 reads `[500,1000]`. If the reader uses `BETWEEN`, explain why ID 500 can be processed twice and fix it to `[501,1000]`.

**Exercise 3 — Skewed workload:** a table has IDs in two clusters `1–1000` and `900001–901000`. If you split the ID domain evenly into four parts, which ranges are empty? Propose using ID quantiles or many smaller ranges to rebalance.

**Exercise 4 — Restart:** P0/P2 completed, while P1 failed on the third chunk. Restart the job with the same `batchId`, reconcile target IDs against the frozen source, and verify no duplicates were created after retry.

**Exercise 5 — System measurement:** run grid sizes 4, 8, and 16 with a fixed pool size of 4. Record per-partition time, total duration, connection wait, and lock wait. Conclude with numbers whether a larger partition count reduces skew or only adds overhead.

## 16. Pre-Production Checklist

- [ ] Input has an explicit `batchId`/snapshot and remains frozen during runs and restarts.
- [ ] The range-partitioning key is unique, immutable, indexed, and never misses tenant/batch filters.
- [ ] Ranges do not overlap, are contiguous across the ID domain, cover exact bounds, and handle empty batches.
- [ ] Partition names and `ExecutionContext` values are deterministic and recoverable from JobRepository.
- [ ] Reader is `@StepScope`, sort key is stable, checkpointing is valid; processor/writer are safe across multiple partitions.
- [ ] Writer is idempotent or backed by unique constraints/dedup/outbox for retries and side effects.
- [ ] Tested crash/restart, sparse data, boundary IDs, and business-key set reconciliation.
- [ ] Executor, chunk/page sizes, and connection pool are sized from measurements and system budgets.
- [ ] Per-partition metrics and logs exist to surface hotspots, errors, rejected tasks, and resource saturation.
- [ ] Benchmarked on representative data; throughput improved without sacrificing accuracy.

## 17. Key Takeaways

**Primary key range partitioning** turns a large ID domain into non-overlapping intervals, each processed by a separate `StepExecution`. `Partitioner` produces bounds, `ExecutionContext` carries parameters, `@StepScope` configures the reader, and the executor provides concurrency across workers.

For this technique to truly fit large-data workloads, you must validate **three requirements simultaneously**: accurately partitioning the dataset, recovering cleanly from failures, and achieving measurable speedup within CPU, database, memory, and external service limits. Range partitioning is how you divide the work; correctness and scalability still depend on the overall processing design.
