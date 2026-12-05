# Primary-Key Range Partitioning

**Primary-key range partitioning** is a technique for creating multiple independent data slices from a table using predicates on its primary key, such as `id >= 1 AND id < 100001`. In Spring Batch, a **Partitioner** builds an `ExecutionContext` for each slice, and **worker `StepExecution`s** use those values to read and process the corresponding records. When the slices do not overlap, multiple workers can run concurrently without contending to claim the same source records.

This lesson belongs to the **Partitioner** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large-data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing models; measuring bottlenecks, preserving thread safety, designing retries/restarts, operating jobs, and choosing architectures based on real resources. Here, the emphasis is on **designing ID boundaries, implementing a Partitioner, testing coverage, handling data skew, and protecting restartability**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `Partitioner.partition(gridSize)` and how the manager passes boundary pairs into each worker's `ExecutionContext`.
2. Construct primary-key ranges that are **non-overlapping and free of value gaps**, even when the number of records is not divisible by the partition count.
3. Distinguish between **ID value span** and **actual record count** within a range; spot data skew when IDs are sparse or clustered in one region.
4. Combine `Partitioner`, `@StepScope`, `ItemReader`, and a writer in a Spring Batch 5.x local partitioned step.
5. Keep boundaries, source data, and idempotency keys stable during worker retries or job restarts.
6. Test splitting invariants, verify zero duplicates or omissions, and measure performance to choose `gridSize` according to real infrastructure.

**Running scenario:** the system has roughly two million orders whose gross totals need to be normalized within an immutable batch before writing to a target table. A single sequential worker is too slow; the team wants to use four workers inside one JVM before considering remote partitioning.

## 2. Where Does Partitioner Fit in Spring Batch?

The **manager step** asks `Partitioner` to produce a map of `partitionName -> ExecutionContext`. Each entry represents one slice of work. **`PartitionHandler`** schedules worker steps according to the chosen strategy: a thread pool within the same JVM or workers in separate processes/hosts. Each worker step has its **own `StepExecution`**, receives data boundaries via `stepExecutionContext`, and then runs normal chunk-oriented processing.

~~~mermaid
flowchart TD
    J["JobExecution"] --> M["Manager Step"]
    M --> P["Partitioner.partition(gridSize)"]
    P --> A["partition0: [1, 250001)"]
    P --> B["partition1: [250001, 500001)"]
    P --> C["partition2: [500001, 750001)"]
    P --> D["partition3: [750001, 1000001)"]
    A --> W1["Worker StepExecution A"]
    B --> W2["Worker StepExecution B"]
    C --> W3["Worker StepExecution C"]
    D --> W4["Worker StepExecution D"]
    W1 --> DB[("Target table")]
    W2 --> DB
    W3 --> DB
    W4 --> DB
~~~

The diagram uses an illustrative ID domain from 1 to 1,000,000; it does not represent the entire two million orders from the opening scenario.

**Distinguishing three easily confused concepts:**

| Concept | Meaning | Should Not Be Mistaken For |
| --- | --- | --- |
| `gridSize` | **Suggested** number of partitions for `Partitioner` to build the work map | Guaranteed number of concurrent workers |
| Number of map entries | Actual number of partitions created by `Partitioner` | Number of items to be processed |
| Thread pool size | Resource limit for running workers concurrently in local partitioning | Number of partitions or always-concurrent transactions |

For example, if `gridSize=8` yet there are only three IDs to process, the algorithm can return three useful partitions. If the pool has four threads and `Partitioner` returns eight slices, roughly up to four workers are scheduled at once; the actual active count also depends on thread state, other limits, and resources.

## 3. Choosing the Interval Convention: [inclusive, exclusive)

This lesson standardizes on the representation:

~~~text
[fromInclusive, toExclusive)

WHERE id >= :fromInclusive
  AND id <  :toExclusive
~~~

The left endpoint is included; the right endpoint is excluded. Example with 10 consecutive primary keys, `minId=1`, `maxId=10`, `gridSize=3`:

| Partition | Boundary Pair | Consecutive Integer IDs in Range |
| --- | --- | --- |
| `partition0` | `[1, 5)` | 1, 2, 3, 4 |
| `partition1` | `[5, 9)` | 5, 6, 7, 8 |
| `partition2` | `[9, 11)` | 9, 10 |

The end of the previous partition **equals** the start of the next partition. Because the query uses `< toExclusive`, no ID matches both intervals.

To split accurately, three invariants must hold:

1. **No overlap:** intervals are ordered with `toExclusive(i) <= fromInclusive(i+1)`; to cover the entire value domain without gaps, equality must hold at adjacent boundaries.
2. **No domain gaps:** the first interval starts at `minId`, and the last interval ends at `maxId + 1`, assuming this addition does not overflow.
3. **No inverted intervals:** `fromInclusive < toExclusive` for every created partition.

Switching to closed intervals `[minId, maxId]` can also work correctly, but requires using `<=` and computing the next slice's start as `maxPrevious+1`. Mixing the two conventions causes missed records or duplicate reads right at the boundaries.

## 4. Near-Equal ID-Width Splitting Algorithm

For a non-negative integer ID domain with `minInclusive <= maxInclusive < Long.MAX_VALUE`, define:

\[
N = \text{maxInclusive} - \text{minInclusive} + 1,
\qquad
w = \left\lceil\frac{N}{\text{gridSize}}\right\rceil.
\]

Here **N is the number of possible key values in the domain**, **not the actual row count**. Each partition takes at most `w` consecutive integer values. The last interval is capped at `maxInclusive + 1`.

To avoid overflow in `(N + gridSize - 1) / gridSize`, once `N` fits in `long`, use:

~~~java
long width = total / gridSize
        + (total % gridSize == 0 ? 0 : 1);
~~~

Suppose 20 IDs run from 100 to 119 with `gridSize=3`: `width=7`. The intervals are `[100,107)`, `[107,114)`, `[114,120)`; the final slice is narrower, yet nothing is omitted.

### Input Preconditions to Validate

- `gridSize > 0`: dividing by 0 is invalid, and a negative partition count makes no sense.
- `minInclusive <= maxInclusive`: an empty ID range must be handled as a distinct business case, such as a job with no input.
- For the algorithm version below, `minInclusive >= 1` and `maxInclusive < Long.MAX_VALUE`. These suit common positive `BIGINT` keys and prevent `max+1` overflow.
- If a table actually contains negative keys, zero, or `Long.MAX_VALUE`, adjust the supported domain or use another boundary representation, such as **closed intervals combined with `BigInteger`** for width calculation.
- `min/max` must be determined from the **same logical dataset** and kept stable across restarts.

Never use `Integer.MAX_VALUE` or `Long.MAX_VALUE` as an upper-bound sentinel when SQL actually needs to include a key equal to that value. If using `maxExclusive = max + 1`, the addition must be validated.

## 5. Implementing IdRangePartitioner

Spring Batch 5.x provides the `org.springframework.batch.core.partition.support.Partitioner` interface with `Map<String, ExecutionContext> partition(int gridSize)`. We create a Java 17+ class solely responsible for computing ID slices; it **neither reads nor writes business data**, is easy to unit test, and needs no DB connection while computing ranges.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {
    private final long minInclusive;
    private final long maxInclusive;

    public IdRangePartitioner(long minInclusive, long maxInclusive) {
        if (minInclusive < 1 || maxInclusive < minInclusive
                || maxInclusive == Long.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "Require 1 <= minInclusive <= maxInclusive < Long.MAX_VALUE");
        }
        this.minInclusive = minInclusive;
        this.maxInclusive = maxInclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long endExclusive = Math.addExact(maxInclusive, 1L);
        long total = Math.subtractExact(endExclusive, minInclusive);
        long width = total / gridSize
                + (total % gridSize == 0 ? 0L : 1L);

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long from = minInclusive;
        int index = 0;

        while (from < endExclusive) {
            long remaining = endExclusive - from;
            long to = from + Math.min(width, remaining);

            ExecutionContext context = new ExecutionContext();
            context.putLong("fromInclusive", from);
            context.putLong("toExclusive", to);
            result.put("partition" + index++, context);

            from = to;
        }
        return result;
    }
}
~~~

**Properties of this implementation:**

- `LinkedHashMap` preserves naming order in ascending ID order, convenient for reading logs and unit tests; runtime does not guarantee workers finish in map order.
- Names `partition0`, `partition1`, etc. are **stable identifiers** as long as boundaries and `gridSize` do not change. Altering the split on restart can misalign old partition metadata.
- If `gridSize > total`, the algorithm creates at most `total` slices, each with at least one ID value; it does not create empty partitions just to pad the count.
- `total`, `width`, and `from + ...` cannot overflow within the validated input domain: all values stay within 1 to `Long.MAX_VALUE` and `to <= endExclusive`.
- `gridSize` does not necessarily equal the thread count in `TaskExecutor`; measure to determine how many workers actually run concurrently.

If you need **exactly N partitions**, including empty ones, you can pick another algorithm, but you must document that rule and handle empty slices in the reader. In most ID-based record processing workloads, avoiding empty partitions cuts `StepExecution` overhead.

## 6. Reading Data Using Each Worker's Primary-Key Range

Each worker `StepExecution` receives `fromInclusive` and `toExclusive` placed into `ExecutionContext` by `Partitioner`. The reader must use the exact same convention in its SQL query. This lesson illustrates using PostgreSQL:

~~~sql
CREATE TABLE source_order (
    id          BIGINT PRIMARY KEY,
    batch_key   VARCHAR(80) NOT NULL,
    gross_total NUMERIC(18, 2) NOT NULL
);

CREATE INDEX idx_source_order_batch_id
    ON source_order (batch_key, id);

CREATE TABLE normalized_order (
    batch_key   VARCHAR(80) NOT NULL,
    order_id    BIGINT NOT NULL,
    net_total   NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, order_id)
);
~~~

`batch_key` identifies a **stable source dataset** for the logical run. On a table with primary key `id`, an index `(batch_key, id)` can help queries filtering by `batch_key` followed by an `id` range. Whether to add an extra index depends on table size, data distribution, execution plan, and index maintenance cost.

The reader uses `@StepScope` so each worker `StepExecution` gets a **separate instance** and receives the right bounds:

~~~java
record OrderInput(long id, BigDecimal grossTotal) {}

@Bean
@StepScope
JdbcCursorItemReader<OrderInput> orderReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromInclusive']}") Long from,
        @Value("#{stepExecutionContext['toExclusive']}") Long to,
        @Value("#{jobParameters['batchKey']}") String batchKey) {

    return new JdbcCursorItemReaderBuilder<OrderInput>()
            .name("orderReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT id, gross_total
                 FROM source_order
                 WHERE batch_key = ?
                   AND id >= ?
                   AND id < ?
                 ORDER BY id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchKey);
                ps.setLong(2, from);
                ps.setLong(3, to);
            })
            .rowMapper((rs, rowNum) -> new OrderInput(
                    rs.getLong("id"),
                    rs.getBigDecimal("gross_total")))
            .saveState(true)
            .build();
}
~~~

**Three mandatory rules:**

1. The SQL predicate must be `id >= from` and `id < to` matching `Partitioner`; never replace `<` with `<=` because that duplicates keys at boundaries.
2. `ORDER BY id` creates a deterministic order inside each worker **provided the source set does not change**, which helps stateful readers and restarts. `ORDER BY` alone does not guarantee safe restarts if rows are inserted, deleted, or change filter eligibility.
3. `@StepScope` isolates readers **per `StepExecution`**, not per `read()` call. Each partition in the example has its own `StepExecution`; cursor readers are stateful and must never be shared across partitions.

`JdbcCursorItemReader` may hold a connection/cursor open throughout the worker's read phase. With four workers, connection pool consumption is not just four: workers also need connections for writes, transactions, and `JobRepository`. Never size the pool strictly equal to the partition count without observing real connection usage patterns.

### Illustrative Processor and Writer

The processor is stateless, and the writer uses `(batch_key, order_id)` for replay-safe writes on job retry/restart:

~~~java
record OrderResult(long orderId, BigDecimal netTotal) {}

@Bean
ItemProcessor<OrderInput, OrderResult> normalizeOrder() {
    return row -> new OrderResult(
            row.id(),
            row.grossTotal().setScale(2, RoundingMode.HALF_UP));
}

@Bean
@StepScope
JdbcBatchItemWriter<OrderResult> orderWriter(
        DataSource dataSource,
        @Value("#{jobParameters['batchKey']}") String batchKey) {

    return new JdbcBatchItemWriterBuilder<OrderResult>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO normalized_order(batch_key, order_id, net_total)
                 VALUES (:batchKey, :orderId, :netTotal)
                 ON CONFLICT (batch_key, order_id)
                 DO UPDATE SET net_total = EXCLUDED.net_total
                 """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("batchKey", batchKey)
                            .addValue("orderId", item.orderId())
                            .addValue("netTotal", item.netTotal()))
            .build();
}
~~~

The example assumes valid input values and **deterministic** normalization rules. If the same `batchKey` and `orderId` could yield different values due to source mutations, UPSERT will **overwrite** instead of detecting discrepancies; pin a snapshot, store a version/checksum, or apply an appropriate conflict-rejection policy.

## 7. Wiring Partitioner into Manager and Worker Steps

In Spring Batch 5.x, the worker is a standard chunk-oriented step; the manager step configures the partitioner and task executor. This lesson uses **local partitioning**, meaning workers run in a thread pool inside the same JVM:

~~~java
@Bean
@StepScope
Partitioner orderRangePartitioner(
        @Value("#{jobParameters['minId']}") Long minId,
        @Value("#{jobParameters['maxIdInclusive']}") Long maxIdInclusive) {

    return new IdRangePartitioner(minId, maxIdInclusive);
}

@Bean
Step orderWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("orderReader") ItemReader<OrderInput> orderReader,
        @Qualifier("normalizeOrder")
                ItemProcessor<OrderInput, OrderResult> processor,
        @Qualifier("orderWriter") ItemWriter<OrderResult> orderWriter) {

    return new StepBuilder("orderWorkerStep", jobRepository)
            .<OrderInput, OrderResult>chunk(200, transactionManager)
            .reader(orderReader)
            .processor(processor)
            .writer(orderWriter)
            .build();
}

@Bean
ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("id-partition-");
    executor.initialize();
    return executor;
}

@Bean
Step orderManagerStep(
        JobRepository jobRepository,
        @Qualifier("orderWorkerStep") Step workerStep,
        @Qualifier("orderRangePartitioner") Partitioner partitioner,
        @Qualifier("partitionExecutor") TaskExecutor taskExecutor) {

    return new StepBuilder("orderManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(taskExecutor)
            .build();
}

@Bean
Job orderJob(JobRepository jobRepository,
             @Qualifier("orderManagerStep") Step managerStep) {
    return new JobBuilder("orderJob", jobRepository)
            .start(managerStep)
            .build();
}
~~~

Imports, datasource configuration, and transaction manager beans are omitted; they must be provided in a compatible Spring Batch/Spring Boot project. **`JobParameters`** must supply valid `batchKey`, `minId`, and `maxIdInclusive` right from job launch; do not let workers re-query min/max on their own and end up with a different domain than the manager.

Conceptual launch example:

~~~text
batchKey = orders-2026-11-26
minId = 1 (Long)
maxIdInclusive = 1000000 (Long)
gridSize = 4

partition0 -> [1, 250001)
partition1 -> [250001, 500001)
partition2 -> [500001, 750001)
partition3 -> [750001, 1000001)
~~~

If you want to restart the same `JobInstance`, preserve the **identifying `JobParameters`** used to determine the dataset and boundaries. Changing identifying parameters creates a different `JobInstance`, which is not a restart of the failed run.

## 8. Choosing min/max and Keeping the Source Set Stable

Initial bounds are typically fetched with:

~~~sql
SELECT MIN(id) AS min_id, MAX(id) AS max_id, COUNT(*) AS row_count
FROM source_order
WHERE batch_key = :batch_key;
~~~

However, in systems with ongoing writes, two conditions must be examined **before** passing min/max to `Partitioner`:

**A. Are source keys stable?** If another transaction inserts records with IDs inside already-split ranges while workers are reading, workers may observe different datasets at different instants. If rows are deleted or `batch_key` changes mid-run, readers can skip data the job originally expected to process.

**B. Are bounds stable across restarts?** If the job fails and recomputes `MAX(id)` from a live table, partition boundaries shift. A partition bearing an old name may cover a new range, causing persisted `StepExecution`/`ExecutionContext` metadata to misalign with the data read after restart.

Design options:

- **Immutable input batch:** load data into a table keyed by `batch_key`; start the job only after the batch is sealed, and do not modify rows in that batch until the job finishes.
- **Snapshot or finalized ID list:** write the target ID set into a staging table or batch manifest; workers read only data belonging to the snapshot.
- **Fixed high-watermark:** persist `maxIdInclusive` in `JobParameters` or durable metadata, and clarify whether older rows can be updated/deleted while the job runs. An ID cutoff **alone** only blocks new IDs above the cutoff; it does not protect against updates, deletes, or inserts into older ID gaps.
- **Keyset and version:** for continuously mutating sources, you may need composite `(id, version)` keys, claim states, or an appropriate CDC model; simple range splitting is not enough.

If the query returns `min_id = NULL` and `max_id = NULL`, the batch has zero rows. The application should define a clear rule: exit with no processing, run a no-op step, or report empty input per business policy. Never coerce NULL into `0` or `Long.MAX_VALUE` and create dummy partitions.

### Example of a Bug Caused by a Mutating Source

Initially the table has IDs `[10,20,30,40]`; two workers receive `[10,26)` and `[26,41)`. After partitioning begins, a transaction inserts a row with ID `25`. Depending on timing and isolation level, the first worker may or may not see ID 25. Stopping and restarting a worker querying the same interval can yield a different result set than before.

**Key conclusion:** non-overlapping **ID-domain** partitions do not imply the job has a consistent data snapshot. You must control the **set of records belonging to the job**, not just integer intervals.

## 9. Sparse IDs and Skew: Equal Value Width Does Not Mean Equal Work

Suppose primary keys span 1 to 1,000,000, yet 90% of records reside in 900,001–1,000,000. Splitting into four equal ID-width intervals leaves several workers idle while one handles most of the data. Adding more threads may not help because the heaviest worker dominates total job time.

| Input Data | Equal ID-Width Splitting | What Can Happen |
| --- | --- | --- |
| Contiguous IDs, roughly uniform density | Usually fairly balanced | Easy to implement; range queries leverage indexes |
| Heavily deleted IDs or large gaps | Many values per slice, few rows | Some workers finish almost immediately |
| 90% of records clustered at the tail | Final slice is extremely heavy | Final worker becomes the critical path |
| IDs with vastly different per-row cost | Same row count, different duration | Must measure cost, not just `COUNT(*)` |
| Random UUID keys | Cannot easily split numeric ranges | Consider staging table, hash buckets, or another strategy |

### Balancing Techniques

1. **Measure data distribution:** count items and processing duration per ID bucket; use histograms or DB statistics.
2. **Create more small partitions than threads:** e.g., 32 slices for a 4-thread pool so idle workers pick up the next slice. This reduces skew impact when slices are small, while increasing `StepExecution` and metadata overhead.
3. **Use data-volume (quantile) boundaries:** find key IDs at the 25%, 50%, 75% marks of the **finalized source set** and build `[start, boundary)` ranges. Handle boundary records carefully and persist fixed boundaries for restarts.
4. **Estimate by real cost:** if rows vary in processing time, grouping by data type, date, or business key may work better than raw counts.

**Never recompute quantiles from live data on a restart.** Marks must stay consistent with the snapshot/manifest the job is processing. Scanning the entire table to compute boundaries also has a cost; weigh partition preparation cost against throughput gains.

### When Millions of IDs Contain Only a Few Thousand Rows

Splitting `[1, 10_000_001)` into 100 intervals causes no error if SQL queries are right, but can spawn many nearly empty `StepExecution`s. Practical options:

- Lower `gridSize` when actual row counts are small.
- Sample or compute quantiles over existing IDs to build intervals that contain data.
- Use a staging table holding the finalized ID list; workers read by `batch_key` and assigned slice/group.

The goal is **balancing actual work**, not merely making boundary numbers look evenly spaced.

## 10. Thread Safety of Reader, Processor, and Writer

Local partitioning gives **each partition its own `StepExecution`**, so `@StepScope` creates a dedicated stateful reader per execution. This is an advantage over the **multi-threaded step** model, where multiple threads share chunk processing inside **one** `StepExecution`.

| Component | Safe Choice in Example | Risk If Wrong |
| --- | --- | --- |
| `Partitioner` | Computes boundary pairs purely from immutable parameters; holds no cursor | Boundaries shift on retry/restart |
| `ItemReader` | `@StepScope`, receives bounds from context, `ORDER BY` stable key | Shared cursor position, missed or duplicate reads |
| `ItemProcessor` | Stateless, immutable per-item data | Race conditions from mutable singleton caches/counters |
| `ItemWriter` | Transactional, with appropriate unique key/upsert | Duplicate writes on retry or overlapping workers |
| `JobRepository` | Durable, each `StepExecution`'s metadata persisted consistently | Cannot tell which partitions completed |
| `DataSource` | Pool sized for workers, with timeouts and metrics | Connection exhaustion, slow commits, deadlocks/lock waits |

**Important caveat:** local partitioning does not automatically make every component thread-safe. Singleton processors or shared services can still be invoked concurrently by multiple workers. If a worker step also configures its own chunk `taskExecutor`, concurrency multiplies across tiers and you must re-audit reader/writer thread safety, transactions, and pool limits.

## 11. Restart: Keeping Partition Names and Boundaries Stable

Spring Batch uses `JobRepository` to store `JobExecution`, `StepExecution`, and `ExecutionContext`. When a job fails, restarts can use metadata to **skip already-`COMPLETED` partitions** and resume pending ones, subject to step policies and persisted state. However, these conditions must hold:

1. **Identifying `JobParameters` do not change** if the goal is to restart the same `JobInstance`.
2. **Partition names** stay stable: the previous run's `partition0` must still map to the same logical slice if regenerated.
3. **Boundary pairs** are persisted or deterministically recomputed, even across new deployments; do not arbitrarily raise `gridSize` or swap algorithms mid-flight.
4. **Input snapshot** remains stable so the reader can reposition via saved state.
5. **Idempotent writer** or clear reconciliation so re-processing a chunk does not duplicate business effects.

For example, `partition1` processed half of `[250001,500001)` before a worker crashed. On restart, if the reader recovers from its checkpoint against the same stable source, it can continue with the rest. If the source had rows deleted/inserted mid-run or boundaries shifted, the earlier read checkpoint may no longer align with committed items.

Never manually edit `StepExecution` status in metadata tables to "mark done" without reconciliation. A `COMPLETED` status does not prove the target table is right if writer code or input data had bugs.

### Retry/Rollback at Chunk Boundaries

Suppose the writer already wrote rows when the worker connection dropped or transaction commit outcome was uncertain. On re-run, **some items may be processed again**. UPSERTing on `(batch_key, order_id)` reduces the risk of duplicate rows, but is no substitute for pinning inputs and ensuring non-DB side effects such as sending emails or publishing events are not duplicated.

If messages must be emitted after DB writes, consider a **transactional outbox** and consumer-side idempotency keys. Never place a non-rollbackable API call directly inside `ItemProcessor` and assume Spring Batch will undo it when a chunk rolls back.

## 12. Partitioning vs. Ensuring "Each ID Exactly Once"

Two invariants must be verified **separately**:

**Algorithmic invariant:** with `min=1, max=10`, every integer from 1 to 10 belongs to **exactly one** interval. This is a property of `Partitioner` and can be fully proven with unit tests.

**Real data invariant:** every row in the input batch is processed accurately and yields no duplicate business-key records in the output. This is a property of the entire system: SQL reader, processor, transactions, writer, restarts, and source stability.

A flawless partitioner can still cause **missing data** if SQL uses `id > from`, `batch_key` filters diverge, the source mutates, or outputs roll back. Conversely, a writer with a unique key does not prove a row was never read twice or that its computed value is accurate.

## 13. Unit Tests: Boundaries, Coverage, and Non-Overlap

Because `IdRangePartitioner` is a plain Java class, it can be tested without booting a Spring context:

~~~java
@Test
void splitsTenIdsIntoThreeContiguousRanges() {
    Map<String, ExecutionContext> parts =
            new IdRangePartitioner(1L, 10L).partition(3);

    assertEquals(3, parts.size());
    assertEquals(List.of("partition0", "partition1", "partition2"),
            new ArrayList<>(parts.keySet()));

    long cursor = 1L;
    for (ExecutionContext ctx : parts.values()) {
        long from = ctx.getLong("fromInclusive");
        long to = ctx.getLong("toExclusive");

        assertEquals(cursor, from); // No gap between intervals
        assertTrue(to > from);      // No empty/inverted intervals
        cursor = to;                // Upper bound == next lower bound
    }

    assertEquals(11L, cursor);
}

@Test
void createsOnlyUsefulPartitionsWhenGridExceedsDomain() {
    Map<String, ExecutionContext> parts =
            new IdRangePartitioner(5L, 6L).partition(10);
    assertEquals(2, parts.size());
    assertEquals(5L, parts.get("partition0").getLong("fromInclusive"));
    assertEquals(7L, parts.get("partition1").getLong("toExclusive"));
}

@Test
void rejectsInvalidBoundsAndGridSize() {
    assertThrows(IllegalArgumentException.class,
            () -> new IdRangePartitioner(8L, 7L));
    assertThrows(IllegalArgumentException.class,
            () -> new IdRangePartitioner(1L, Long.MAX_VALUE));
    assertThrows(IllegalArgumentException.class,
            () -> new IdRangePartitioner(1L, 10L).partition(0));
}
~~~

### Property-Based Testing Across Random Domains

Beyond fixed examples, generate thousands of small domains with `min <= max` and positive `gridSize`. For each domain:

- Verify slice count `<= gridSize` and slice count `<= number of ID values`.
- First interval starts at `min`; last interval ends at `max+1`.
- All intervals are contiguous with zero length-0 intervals.
- For each ID in the small domain, count how many intervals satisfy `from <= id < to`; the count must equal **exactly 1**.

Randomized tests catch off-by-one bugs hard to spot with 2–3 hand-crafted inputs. No `Thread.sleep` is needed because this property is mathematical and independent of concurrency.

## 14. Integration Tests: Data Reconciliation with Multiple Workers

Against a production-like test database:

1. Load source data under one `batch_key`, e.g., IDs `1, 2, 5, 10, 11, 100, 101, 501` (with gaps).
2. Launch the job with `minId=1`, `maxIdInclusive=501`, `gridSize=4`; target output `normalized_order`.
3. Wait for completion and inspect every worker `StepExecution` and manager status.
4. Compare the **input key set for the batch** against the **output key set**; if business rules perform no filtering/skipping, the two sets must be equal.
5. Compare `net_total` values per order; do not check `COUNT(*)` alone.
6. Inject a failure after some chunks/partitions commit, let the job fail, then **restart the same `JobInstance`**; verify no duplicated effects and completed partitions are not erroneously re-run.

A query checking for missed rows:

~~~sql
SELECT s.id
FROM source_order AS s
LEFT JOIN normalized_order AS n
       ON n.batch_key = s.batch_key
      AND n.order_id = s.id
WHERE s.batch_key = :batch_key
  AND n.order_id IS NULL;
~~~

If this query returns rows, some inputs lack outputs. If business rules filter or skip records, adjust against the list of valid rows expected for output. Also verify business totals and check for stray records outside the source set; a target primary key prevents two **rows** with the same key, but does not prove every value or external side effect is right.

**Restart tests must not use a live mutating input**, or it will be very hard to tell whether a bug came from `Partitioner`, reader checkpoints, or source changes.

## 15. Performance Benchmarking: Choosing gridSize and Pool Size by Real Bottlenecks

Suppose a finalized dataset has 1,000,000 rows and each worker uses `chunk(200)`; the ideal chunk count across the job is roughly **5,000**, assuming no filters, skips, or retries. Actual commit counts may differ due to partial trailing chunks, rollbacks, retries, and metadata.

A controlled experiment:

| Experiment | `gridSize` | Pool Threads | What to Compare |
| --- | --- | --- | --- |
| Baseline | 1 | 1 | Total time, read/write counts, DB latency |
| B | 4 | 2 | Does having two active partitions improve speed? |
| C | 4 | 4 | Can CPU/DB pool sustain higher throughput? |
| D | 16 | 4 | Do more small slices reduce skew enough to offset overhead? |
| E | 32 | 8 | Is there pool, lock, or `JobRepository` contention? |

Metrics to observe:

- **Per partition:** `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`, start/end times, and throughput.
- **Per executor:** active threads, queue depth, rejected tasks, scheduling wait time.
- **Per DB:** range-scan query plan, index usage, latency, active/waiting connections in pool, lock contention, transaction duration.
- **Per JVM:** CPU, heap, GC pauses, thread contention.
- **Per output:** output key count, checksums/monetary totals, business errors, and replayed record volume.

When multiple partitions run in parallel, total duration is usually governed by the **slowest partition** plus coordination overhead and resource contention. If one partition takes 40 minutes while the other three take 5 minutes, raising threads to 16 may not help; prioritize redistributing data, reducing skew, or fixing what slows that specific slice.

**Do not confuse `gridSize` with a safe DB connection count.** Four workers can consume more than four connections due to read cursors, write transactions, metadata, or other resources. Bound concurrency by measurements, DB capacity, and non-batch workloads sharing the infrastructure.

## 16. Common Bugs and Troubleshooting

| Symptom | Root Cause to Check | Remediation |
| --- | --- | --- |
| Boundary ID written twice | Both workers use `<= max` or inconsistent adjacent bounds | Use `[from, to)` consistently in both `Partitioner` and SQL |
| First or last ID missing | Left bound uses `>`; `max+1` computed incorrectly | Unit test boundaries, verify inclusive/exclusive |
| Last partition empty/skipped | Wrong rounding on division, `gridSize > total` unhandled | Use ceiling division and cap upper bound |
| `long` overflow | `maxInclusive == Long.MAX_VALUE`, unchecked boundary addition | Validate or use `BigInteger`/closed bounds |
| Many partitions finish fast, one drags | Sparse IDs/skew or uneven per-row cost | Measure row count/cost per range, use quantiles/smaller slices |
| Restart drops/duplicates data | Changed bounds, `gridSize`, partition names, or live source mutated | Pin snapshot/`JobParameters` and use idempotent writers |
| Reader cursor or state error | Stateful reader shared without scope isolation | Use `@StepScope` per `StepExecution` |
| Adding workers slows the job | DB pool exhausted, locks, disk I/O, or CPU saturated | Reduce concurrency and measure the bottleneck |
| Job `COMPLETED` with wrong totals | Race in processor/writer or non-idempotent logic | Reconcile business invariants, test rollback/restart |
| Partition count differs from expected | `gridSize` is only a hint; algorithm returns fewer entries | Document the `Partitioner` contract and unit test the returned map |

## 17. When NOT to Use Primary-Key Range Partitioning?

Range partitioning works well when:

- The primary key is ordered and supports range comparisons, typically an increasing integer.
- A suitable index exists to scan slices efficiently.
- Slices can be processed independently and the target has duplicate-prevention keys.
- The source set can be pinned before execution or has a clear snapshot/restart strategy.

Consider an alternative model if:

- Keys are random UUIDs/hashes lacking useful ordering for range scans.
- Data distribution is heavily skewed, per-row processing time varies widely, and ID-width splitting balances poorly.
- Business rules require ordering by account or business-key group rather than ID order.
- Source data mutates continuously with no way to pin a snapshot, requiring a queue/claim/CDC mechanism to track processed items.
- One JVM lacks resources and requires **remote partitioning** over middleware; the splitting algorithm can stay the same, though retries, replies, and duplicate-dispatch protection must be added.

Alternatives include **date/tenant partitioning**, a **staging table holding finalized ID lists**, **hash buckets with a stable bucket count**, or **quantile boundaries** over an immutable source. Base the choice on indexing, access patterns, restart requirements, and operational cost.

## 18. Practice Lab and Checklist

**Practice lab:** build a Spring Batch job normalizing 100,000 records keyed by `id`, intentionally deleting several random stretches to create heavy skew in the last 10% of the ID domain. Run the same dataset with `gridSize=1,4,16` and pool sizes `1,2,4`. Record each partition's duration and compare outputs.

Criteria:

1. Under every configuration, every valid source ID is processed **according to business rules** and yields one exact result key.
2. Zero omissions or duplicates at `id=1`, at split boundaries, and at `id=maxId`.
3. If a worker fails and restarts, previously completed partitions are not erroneously re-processed and final output stays accurate.
4. Evidence from `StepExecution`/DB metrics explains why increasing `gridSize` did or did not help.
5. A data-driven plan exists to mitigate skew rather than choosing concurrency solely from CPU core count.

Pre-production checklist:

- [ ] Clearly define `fromInclusive` and `toExclusive` consistently across `Partitioner`–`ExecutionContext`–SQL.
- [ ] Validate `gridSize`, min/max, empty batch handling, and `max+1` arithmetic.
- [ ] Keep `batch_key`, snapshots, partition names, and identifying `JobParameters` stable across restarts.
- [ ] Reader is instantiated per `StepExecution`, uses deterministic read ordering, and checkpoints properly.
- [ ] Writer has transactions, unique keys/idempotency, and verified retry/rollback behavior.
- [ ] Unit tests cover boundaries, sparse data, `gridSize > total`, large values, and invalid inputs.
- [ ] Integration tests compare input/output ID sets and values, including after failure/restart.
- [ ] Measured per-partition workload skew, connection pool, locks, CPU, GC, and throughput.

**Remember:** primary-key range partitioning lets Spring Batch scale a workload via independently processable data slices. **Correctness** comes from gap-free, non-overlapping boundaries, an immutable source set, `StepExecution`-scoped readers, and replay-safe writes; **performance** comes from real data distribution, indexed queries, and worker/DB capacity—not merely from increasing the partition count.
