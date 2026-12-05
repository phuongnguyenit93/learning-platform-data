# Row / Record Partitioning

**Row/record partitioning** is a strategy that distributes **logical records** of an input dataset into independent units of work so multiple Spring Batch workers can process them concurrently. Instead of splitting by primary-key range or assigning an entire file to one worker, we split by **record sequence number, row group, or pre-identified record range**. For instance, a snapshot of 10,000 records is split into ordinal intervals `[1, 2501)`, `[2501, 5001)`, `[5001, 7501)`, and `[7501, 10001)`.

This lesson belongs to the **Partitioner** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch for large-data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, preserving thread safety, designing retries/restarts, operating jobs, and choosing resource-aligned architectures. The focus here is on **row-boundary correctness, building a stable data snapshot, reading the exact assigned slice, and guaranteeing recovery when workers fail**.

> **Lesson convention:** a "row" refers to a **logical business record** returned by a parser/reader; it does not necessarily map 1:1 to a physical text line on disk. A CSV record whose quoted field contains a newline can span multiple physical lines.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Distinguish **row/record partitioning**, **primary-key partitioning**, **file partitioning**, and **multi-threaded steps**.
2. Define half-open boundaries `[startInclusive, endExclusive)` so record ordinals neither overlap nor have gaps.
3. Materialize a dataset with **stable** sequence numbers using a staging table or manifest/snapshot, then build a `Partitioner` delivering slices to workers.
4. Configure a `@StepScope` worker with `JdbcPagingItemReader`, `ItemProcessor`, and `ItemWriter` in Spring Batch 5.x.
5. Explain why recomputing `ROW_NUMBER()` over a mutating table, large `OFFSET`s, or splitting directly on newline characters can corrupt data or degrade performance.
6. Test coverage, ordering, missing/duplicate data, rollbacks, restarts, and idempotent business effects.
7. Choose partition and thread counts based on real workload, per-record cost skew, CPU, I/O, and `JobRepository`/DB capacity.

**Running scenario:** a system processes roughly 1.2 million sales transactions every night. Business keys may be sparse or non-contiguous, and inputs come from multiple files and source tables; each transaction must be normalized and written to a target table. The goal is to build a snapshot of exactly N records and assign **ordinal ranges** to independent workers.

## 2. What Can "Row" Mean?

| Data Source | What a "Row" Can Be | Suitable Splitting Approach | What to Avoid |
| --- | --- | --- | --- |
| Relational table | One row matching query criteria and snapshot | Assign stable `row_no` in staging, then split ranges | Having each worker recompute `ROW_NUMBER()` on a live source |
| Simple CSV | One record per text line | Split by record index or create immutable shards | Each worker skipping millions of lines from file start |
| Standard CSV with quoted newlines | One record may span multiple physical lines | Format-aware parser building a record index/manifest | Splitting the file at every `\n` character |
| JSON Lines / NDJSON | Usually one JSON object/record per line | Split on line boundaries when format contract holds | Splitting byte offsets mid-UTF-8 character or JSON object |
| Logs / events | One event with an ID or offset | Split by segment, source offset, or stream snapshot | Treating uncommitted offsets as fully processed |

In this lesson, the primary implementation uses **staging table row ordinals** because it cleanly demonstrates a full `Partitioner`, reader, transactions, and restarts. Later in the lesson, a dedicated section covers files/CSVs and storage-level record boundaries.

## 3. Execution Flow of a Row Partitioner

`Partitioner.partition(gridSize)` returns `Map<String, ExecutionContext>`. Each entry carries record boundaries, after which a `PartitionHandler` orchestrates worker `StepExecution`s. Each worker receives its `ExecutionContext`, reads only its assigned interval, processes in chunks, and commits outputs.

~~~mermaid
flowchart TD
    S["Finalized snapshot: N records"] --> M["Manager Step"]
    M --> P["RowOrdinalPartitioner"]
    P --> A["partition0: row [1, 2501)"]
    P --> B["partition1: row [2501, 5001)"]
    P --> C["partition2: row [5001, 7501)"]
    P --> D["partition3: row [7501, 10001)"]
    A --> WA["Worker StepExecution A"]
    B --> WB["Worker StepExecution B"]
    C --> WC["Worker StepExecution C"]
    D --> WD["Worker StepExecution D"]
    WA --> DB[("Target table")]
    WB --> DB
    WC --> DB
    WD --> DB
~~~

The diagram uses N = 10,000 for clarity. **Local partitioning** runs workers on a thread pool inside the same JVM; **remote partitioning** can distribute workers to other processes or machines. The boundary calculation works in both cases, though remote partitioning additionally requires middleware, reply handling, shared metadata, and disconnect management.

**Do not confuse:**

- `gridSize` is the number of slices suggested by the manager; `Partitioner` decides the actual number of returned entries.
- Partition count does not equal concurrent worker count; the executor/handler caps concurrency.
- Chunk size is the number of items processed per transaction in **each worker**; it is distinct from partition width.
- In partitioning, each slice has its **own `StepExecution`**, aiding metrics and restarts; a multi-threaded step uses multiple threads within **one `StepExecution`**.

## 4. Half-Open Row Interval Convention

Suppose a snapshot has N records numbered **1, 2, ..., N** by a single deterministic rule. We use:

~~~text
[fromRowInclusive, toRowExclusive)

WHERE row_no >= :fromRowInclusive
  AND row_no <  :toRowExclusive
~~~

Example with N = 10 and `gridSize = 3`:

| Partition | Interval | Ordinals Processed |
| --- | --- | --- |
| `partition0` | `[1, 5)` | 1, 2, 3, 4 |
| `partition1` | `[5, 9)` | 5, 6, 7, 8 |
| `partition2` | `[9, 11)` | 9, 10 |

Three mandatory **invariants**:

1. **Full domain:** the first interval begins at 1, and the last ends at N + 1.
2. **No overlap:** `toRowExclusive(i) == fromRowInclusive(i + 1)`, for ordered partitions.
3. **Non-empty / non-inverted:** `fromRowInclusive < toRowExclusive` for every created partition.

Thanks to `row_no >= from AND row_no < to`, an ordinal sitting on a boundary belongs strictly to the **following partition**. If one worker uses `<= to` while another uses `>= from`, boundary ordinals get read twice.

### Equal Row-Count Splitting Formula

With `N > 0` and `gridSize > 0`, the width of each partition is:

~~~text
width = ceil(N / gridSize)
      = N / gridSize + (N % gridSize == 0 ? 0 : 1)
~~~

Successively take up to `width` ordinals from 1 to N, capping the final interval at `N + 1`. Use the division-and-remainder formula instead of `(N + gridSize - 1) / gridSize` to prevent integer overflow in the addition.

If `N < gridSize`, create at most N useful partitions, one row each. If `N = 0`, the application should define a **no-work** branch before invoking manager partitioning; never fabricate non-existent rows.

## 5. Why Must Ordering Be Fixed Before Splitting Rows?

The following query does **not** define a stable order:

~~~sql
SELECT *
FROM inbound_order
WHERE business_date = :business_date;
~~~

If one worker runs this query and takes "rows 1..1000", while another runs it later after data or query plans change, they can number records differently. Even `ORDER BY id` is insufficient if the **source table is being updated/inserted/deleted** between workers and restarts.

An anti-pattern to avoid:

~~~sql
-- Each worker numbers rows independently over a mutating source table.
SELECT *
FROM (
    SELECT ROW_NUMBER() OVER (ORDER BY created_at) AS row_no,
           id, gross_total
    FROM inbound_order
) AS dynamic_rows
WHERE row_no >= :from
  AND row_no <  :to;
~~~

Problems:

- `created_at` may not be unique; two records with identical timestamps have undefined relative order without a tie-breaker.
- A live table can mutate between queries; an existing record's `row_no` can shift.
- `ROW_NUMBER()` must scan and rank a large set on every execution; multiple workers repeat the same sort/window work.
- If filter conditions or source cutoffs change on restart, old `row_no` ranges no longer correspond to the original input set.

**Safer design:** run a **materialize snapshot/manifest** step first, writing each record with a unique, immutable `row_no` into staging; all workers read from that shared staging snapshot. Ordinal assignment must break ties with a unique key, such as `ORDER BY event_time, id`.

## 6. Building a Staging Table with Immutable Row Ordinals

PostgreSQL example. The source table holds transactions; the staging table holds a **snapshot of data to process for one logical batch**, including both IDs and business values:

~~~sql
CREATE TABLE inbound_order (
    id            BIGINT PRIMARY KEY,
    business_date DATE NOT NULL,
    gross_total   NUMERIC(18, 2) NOT NULL
);

CREATE TABLE staged_order (
    batch_key   VARCHAR(100) NOT NULL,
    row_no      BIGINT NOT NULL,
    source_id   BIGINT NOT NULL,
    gross_total NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, row_no),
    UNIQUE (batch_key, source_id)
);

CREATE TABLE normalized_order (
    batch_key  VARCHAR(100) NOT NULL,
    source_id  BIGINT NOT NULL,
    net_total  NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, source_id)
);
~~~

An independent **input preparation** step captures the row set into staging:

~~~sql
INSERT INTO staged_order(batch_key, row_no, source_id, gross_total)
SELECT :batch_key,
       ROW_NUMBER() OVER (ORDER BY id) AS row_no,
       id,
       gross_total
FROM inbound_order
WHERE business_date = :business_date;
~~~

Key points:

- `id` is the **primary key**, so `ORDER BY id` defines a unique order for this snapshot.
- In PostgreSQL, `INSERT ... SELECT` executes under a single statement-consistent MVCC snapshot. Once copied into `staged_order`, the data is unaffected by subsequent updates to `inbound_order`, provided **nothing alters staging for the active batch**.
- Do not re-run the `INSERT` for the same `batch_key` on restart; unique constraints may catch the error, but more importantly the **snapshot set must remain untouched**.
- If records have multiple columns to process, copy those columns too or record a **source version/snapshot ID** guaranteed immutable. Storing only `source_id` and having workers re-read mutable columns from the live table breaks consistency.
- Staging data carries storage/write/index cost. This is a **space trade-off for reproducibility and even splitting by record count**.

Count rows **after staging has committed**:

~~~sql
SELECT COUNT(*) AS total_rows
FROM staged_order
WHERE batch_key = :batch_key;
~~~

Persist `batchKey`, `totalRows`, and snapshot version/metadata in a durable manifest or job parameters. For this job, capture `totalRows` at launch and **keep it fixed** across restarts of the same `JobInstance`. Never let workers recompute `COUNT` on a mutating source.

### When Row Counts Are Very Large

`ROW_NUMBER()` in PostgreSQL returns `bigint`. The sample algorithm below uses `long`, requiring `1 <= totalRows < Long.MAX_VALUE` so the bound `totalRows + 1` can be formed. Datasets exceeding that or needing `Long.MAX_VALUE` as an upper bound must choose a different numeric type or boundary representation. Never silently overflow `long` at the upper bound.

## 7. RowOrdinalPartitioner for Spring Batch 5.x

A `Partitioner` should only split **finalized metadata**, never scan a live source table whenever workers start. The class below targets Java 17+, accepts `totalRows` from the snapshot, and produces `partitionName -> ExecutionContext`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class RowOrdinalPartitioner implements Partitioner {
    private final long totalRows;

    public RowOrdinalPartitioner(long totalRows) {
        if (totalRows <= 0 || totalRows == Long.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "Require 1 <= totalRows < Long.MAX_VALUE");
        }
        this.totalRows = totalRows;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long width = totalRows / gridSize
                + (totalRows % gridSize == 0 ? 0L : 1L);
        long endExclusive = Math.addExact(totalRows, 1L);

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long from = 1L;
        int index = 0;

        while (from < endExclusive) {
            long remaining = endExclusive - from;
            long to = from + Math.min(width, remaining);

            ExecutionContext context = new ExecutionContext();
            context.putLong("fromRowInclusive", from);
            context.putLong("toRowExclusive", to);
            result.put("partition" + index++, context);

            from = to;
        }
        return result;
    }
}
~~~

**Example output** for `totalRows = 10` and `gridSize = 3`:

~~~text
partition0: fromRowInclusive=1, toRowExclusive=5
partition1: fromRowInclusive=5, toRowExclusive=9
partition2: fromRowInclusive=9, toRowExclusive=11
~~~

`LinkedHashMap` keeps partition names in an easily inspected order; runtime **does not guarantee worker completion order**. Names `partition0`, `partition1` map to fixed ordinal slices, so keep `totalRows`, `gridSize`, algorithm, and identifying parameters stable within a `JobInstance`, especially across restarts.

With N = 1 and `gridSize = 8`, `Partitioner` returns one slice `[1,2)` instead of creating seven empty `StepExecution`s. When partitions outnumber pool threads, workers are scheduled according to executor capacity; map entry count **is not** the number of concurrent threads.

## 8. Ordinal Reader for Each Worker

Workers must read only records whose `row_no` falls inside the assigned interval. Example using Spring Batch 5.x `JdbcPagingItemReader`. The query path leverages primary key `(batch_key, row_no)` and sorts by a **batch-unique** key.

~~~java
record StagedOrder(long rowNo, long sourceId, BigDecimal grossTotal) {}
record NormalizedOrder(long sourceId, BigDecimal netTotal) {}

@Bean
@StepScope
JdbcPagingItemReader<StagedOrder> stagedOrderReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchKey']}") String batchKey,
        @Value("#{stepExecutionContext['fromRowInclusive']}") Long from,
        @Value("#{stepExecutionContext['toRowExclusive']}") Long to) {

    return new JdbcPagingItemReaderBuilder<StagedOrder>()
            .name("stagedOrderReader")
            .dataSource(dataSource)
            .selectClause("SELECT row_no, source_id, gross_total")
            .fromClause("FROM staged_order")
            .whereClause("""
                 WHERE batch_key = :batchKey
                   AND row_no >= :fromRow
                   AND row_no < :toRow
                 """)
            .sortKeys(Map.of("row_no", Order.ASCENDING))
            .parameterValues(Map.of(
                    "batchKey", batchKey,
                    "fromRow", from,
                    "toRow", to))
            .rowMapper((rs, rowNum) -> new StagedOrder(
                    rs.getLong("row_no"),
                    rs.getLong("source_id"),
                    rs.getBigDecimal("gross_total")))
            .pageSize(200)
            .saveState(true)
            .build();
}
~~~

**Why paging instead of per-worker OFFSET?**

- The reader uses sort key `row_no` and range predicates, aligning well with sort-key-based pagination.
- `WHERE batch_key = ? AND row_no BETWEEN ...` uses the corresponding index, avoiding skipping huge numbers of preceding rows.
- Within each partition, `row_no` is stable and unique, giving the reader a solid basis to restore position from metadata.
- `saveState(true)` is meaningful when inputs are immutable, `ItemStream` names are stable, and `JobRepository` is durable; it **cannot rescue** a mutated snapshot.

`@StepScope` creates a dedicated reader per **`StepExecution`**, not per thread. Because local partitioning gives each partition its own `StepExecution`, readers do not share state cursors. If you also enable multi-threaded steps inside a worker, re-evaluate thread safety and restartability of the reader itself.

### Why Not Use LIMIT/OFFSET Directly?

A deceptively simple approach looks like:

~~~sql
SELECT id, gross_total
FROM inbound_order
ORDER BY id
LIMIT :limit OFFSET :offset;
~~~

At very large offsets, many database engines must scan and discard a substantial number of rows before returning results, slowing down later partitions. If the live source inserts/deletes rows, the same `OFFSET` can return different records across queries or restarts. Even on a snapshot, large `OFFSET`s still incur repeated scanning overhead; using **indexed ordinals** or **keyset/range** queries is usually easier to control.

## 9. Processor and Writer: Outputs Must Be Replay-Safe

The sample processor is **stateless**: the same valid `StagedOrder` yields the same result without mutating shared state or triggering out-of-band side effects:

~~~java
@Bean
ItemProcessor<StagedOrder, NormalizedOrder> normalizeOrder() {
    return row -> {
        if (row.grossTotal() == null ||
                row.grossTotal().signum() < 0) {
            throw new IllegalArgumentException(
                    "Invalid total for sourceId=" + row.sourceId());
        }

        return new NormalizedOrder(
                row.sourceId(),
                row.grossTotal().setScale(2, RoundingMode.HALF_UP));
    };
}
~~~

The writer uses `(batch_key, source_id)` as its **unique key**, because row ordinal is merely a position inside a snapshot, not a business key reusable across batches:

~~~java
@Bean
@StepScope
JdbcBatchItemWriter<NormalizedOrder> normalizedOrderWriter(
        DataSource dataSource,
        @Value("#{jobParameters['batchKey']}") String batchKey) {

    return new JdbcBatchItemWriterBuilder<NormalizedOrder>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO normalized_order(batch_key, source_id, net_total)
                 VALUES (:batchKey, :sourceId, :netTotal)
                 ON CONFLICT (batch_key, source_id)
                 DO UPDATE SET net_total = EXCLUDED.net_total
                 """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("batchKey", batchKey)
                            .addValue("sourceId", item.sourceId())
                            .addValue("netTotal", item.netTotal()))
            .build();
}
~~~

UPSERT allows the same record to be re-processed without adding extra rows. However, **if the input or formula changes, UPSERT can overwrite with a different value**. Therefore keep snapshots and processing-rule versions stable; when conflict detection is required, store input versions/hashes or apply a policy rejecting unexpected changes.

If business logic must debit funds, send emails, or publish external events, target-table UPSERT alone is not enough. Use **idempotency keys** at the receiving system or a **transactional outbox** to guard side effects outside the target transaction.

## 10. Wiring Into a Local Partitioning Step

Workers process in chunks of 200 items; the manager creates `StepExecution`s and schedules them via `ThreadPoolTaskExecutor`. Example uses Spring Batch 5.x / Java 17+ and assumes `JobRepository`, `DataSource`, and `PlatformTransactionManager` are configured:

~~~java
@Bean
@StepScope
Partitioner rowPartitioner(
        @Value("#{jobParameters['totalRows']}") Long totalRows) {
    return new RowOrdinalPartitioner(totalRows);
}

@Bean
Step rowWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("stagedOrderReader") ItemReader<StagedOrder> reader,
        @Qualifier("normalizeOrder")
                ItemProcessor<StagedOrder, NormalizedOrder> processor,
        @Qualifier("normalizedOrderWriter")
                ItemWriter<NormalizedOrder> writer) {

    return new StepBuilder("rowWorkerStep", jobRepository)
            .<StagedOrder, NormalizedOrder>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean
ThreadPoolTaskExecutor rowPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("row-partition-");
    executor.initialize();
    return executor;
}

@Bean
Step rowManagerStep(
        JobRepository jobRepository,
        @Qualifier("rowWorkerStep") Step workerStep,
        @Qualifier("rowPartitioner") Partitioner partitioner,
        @Qualifier("rowPartitionExecutor") TaskExecutor taskExecutor) {

    return new StepBuilder("rowManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(taskExecutor)
            .build();
}

@Bean
Job rowJob(JobRepository jobRepository,
           @Qualifier("rowManagerStep") Step managerStep) {
    return new JobBuilder("rowJob", jobRepository)
            .start(managerStep)
            .build();
}
~~~

**Preconditions that must hold before running:**

- Staging batch has been created and **fully committed** before `rowJob` begins.
- `JobParameters` `batchKey` (String) and `totalRows` (Long) come from that exact staging batch and do not change across restarts.
- `totalRows > 0`; empty input must be handled by an application-defined orchestration/no-op branch.
- Reader, writer, and `Partitioner` beans in the example are `@StepScope` proxies receiving the right `ExecutionContext` at runtime.
- `gridSize=4` asks `Partitioner` for at most four useful slices; concurrent worker count still depends on the thread pool and resources.

Imports are omitted to focus on design; integrate this code into compatible Spring Boot/Spring Batch configuration. In real applications, snapshot creation can be a separate preparation job or a durable step **preceding** the manager; crucially, restarts must never recompute ordinals for the same `JobInstance`.

## 11. Splitting Rows in Files: Physical and Logical Traps

For text files, distinguish:

~~~text
Physical line on disk: delimited by LF or CRLF
Logical record: an element returned by the parser for business logic
Ordinal: record position after the input set is finalized
Byte offset: byte position in the file; not synonymous with record index
~~~

Valid CSV example where one record spans multiple physical lines:

~~~csv
order_id,customer_note,amount
O-1,"deliver after 18:00",100.00
O-2,"customer note:
call ahead",200.00
O-3,"standard delivery",300.00
~~~

The file has **five physical lines** yet only **three data records** after the header. If you split the file by counting newline characters and hand physical line 3 onward to another worker, that worker receives the middle of record O-2 and fails to parse.

For **NDJSON** or simple CSVs whose data contract guarantees one record per line, you can build a manifest by line index/byte offset, while still checking:

- Multi-byte UTF-8 characters, BOM, CRLF/LF, and compressed files (gzip streams do not support easy random seeking).
- Missing trailing newline, empty files, or header-only files.
- Whether comment/blank lines count as records and how the parser skips them.
- File immutability from index creation through worker reads/restarts.
- Workers must **stop strictly at the end of their slice**, never reading past into records assigned to another worker.

### Two Practical Strategies for Large Files

**A. Split the file into immutable shards:** a preparation step reads the file with a format-aware parser, writes child files aligned on **record boundaries**, and creates a manifest with `fileId`, `recordCount`, and checksum/version. Then run one file per partition. This costs extra I/O and staging disk space, but is simple, easy to restart, and easy to test.

**B. Build a record-offset index:** a preparation step uses a parser that tracks exact record start/end positions and stores offsets; workers use a custom reader that seeks to the starting offset and stops at the slice end. Thoroughly test encoding, codecs, restarts, and index storage cost. You cannot call `RandomAccessFile.seek()` by line ordinal without precomputed offsets.

### Why FlatFileItemReader.linesToSkip Alone Is Not Enough

`linesToSkip(n)` is intended for **skipping headers or leading lines of a resource**; it does not enforce "read only up to record K and stop", nor does it handle standard CSVs with embedded newlines. Having every worker open the same file and skip the first N lines also wastes I/O proportional to the skipped prefix. If you must split inside a file, design a reader around **record index/bounds** or pre-shard the file and test end-to-end integrity.

## 12. When Is Ordinal Partitioning Better Than Primary-Key Partitioning?

| Scenario | Ordinal Row Partitioning | PK Range Partitioning |
| --- | --- | --- |
| Sparse PKs, large ID gaps | Balances **record count** when staging is dense 1..N | Equal ID width can leave many near-empty slices |
| Sequential PK, good index, pinned source | Adds staging/ordinal assignment cost | Can read directly by range, skipping preparation |
| Input combines multiple tables/files | Unified manifest/ordinal simplifies record slicing | Not all sources share compatible PK types |
| Uneven per-record worker cost | Balances record count, still suffers **cost skew** | Also prone to data/cost skew |
| Frequently mutating source data | Requires immutable snapshot or staging | Also requires valid snapshot/cutoff |
| Strict restart requirements | Stable ordinals help identify slices and test coverage | Stable PK ranges also work if source permits |

Ordinals shine when you want to split **roughly equal record counts**, especially when natural keys are sparse or unsuitable for numeric intervals. In exchange, you pay the cost of creating and storing the snapshot/ordinals. When you already have a stable source with a good PK, PK-range partitioning can be faster because it avoids staging.

### Modulo Round-Robin Strategy

A variant uses `MOD(row_no - 1, P) = partitionIndex` to interleave records:

~~~text
P = 3
worker 0: row 1, 4, 7, 10, ...
worker 1: row 2, 5, 8, ...
worker 2: row 3, 6, 9, ...
~~~

Modulo can spread out clusters of expensive records, at a price:

- SQL modulo may not use range scans/indexes as effectively as `[from, to)`, depending on DB and schema.
- `P` and the assignment rule must stay fixed on restart; changing `P` reassigns huge numbers of records.
- Each worker may scan across the entire dataset or induce random I/O.
- If the processor expects contiguous ordering by a business key, round-robin breaks that locality.

Never pick modulo just because it looks evenly distributed; benchmark queries and actual runtime cost.

## 13. Balancing Record Count Does Not Guarantee Balanced Time

Suppose two partitions both contain 100,000 records:

- Slice A has simple transactions taking 1 ms each.
- Slice B has transactions calling an external service taking 50 ms each.

Both slices have equal row counts, yet their runtimes differ drastically. Total job duration is usually dictated by the **slowest worker/partition**, plus overhead and resource contention.

Skew-reduction strategies:

1. **Create more small partitions than threads:** e.g., 32 slices for a 4-thread pool. When a worker finishes a short slice, it picks up remaining work.
2. **Split by estimated cost:** store transaction type, field count, byte size, or historical runtime per record/group in the manifest; balance **expected work** instead of raw `COUNT(*)`.
3. **Group by business key:** when records for the same account must be processed sequentially, partition by account/tenant instead of cutting arbitrarily by ordinal.
4. **Match strategy to source type:** stable keys with fast range queries suit PK ranges; huge files suit pre-sharding; continuous streams need dedicated streaming/claim mechanisms.

Adding threads endlessly does not solve skew or database locks. Measure per-partition runtime, CPU, heap, DB connection pool, I/O, and lock waits.

## 14. Thread Safety, Transactions, and StepExecution

Row partitioning normally gives each worker its own **`StepExecution`** and its own reader via `@StepScope`. Even so, singleton processors/writers or shared services can still be called concurrently by multiple workers.

| Component | Principle | Risk to Test |
| --- | --- | --- |
| `Partitioner` | Computes bounds from immutable `totalRows`; never mutates source data | Names/bounds shifting across restarts |
| Reader | `@StepScope`, deterministic ordering, reads exact range | Shared cursor/paging state or reading past bounds |
| Processor | Stateless, deterministic, or thread-safe dependencies | Shared counters/caches, external API calls outside transactions |
| Writer | Transactional, unique business keys, idempotency | Duplicate writes on retry, concurrent update conflicts |
| `JobRepository` | Durable, isolated `StepExecution` and `ExecutionContext` | Lost/corrupted metadata on worker failure |
| DB pool | Headroom for workers, metadata, and concurrent workloads | Connection starvation/timeouts |
| Snapshot | Immutable, pinned version/row count | Shifted ordinals invalidating checkpoints |

**Do not equate "each record is read once in the plan" with "processor is called only once".** Spring Batch may invoke the processor again after errors/rollbacks/retries; job restarts may re-read part of the slice. Correctness lives in the **final system state**, not the Java invocation count.

If a worker uses chunk size 200, 50,000 records in a partition correspond to roughly 250 successful chunks in the ideal case; actual `commitCount` may vary due to metadata, rollbacks, skips, retries, and trailing partial chunks. Never equate "one partition = one transaction".

## 15. Restarts and the Risk of Shifting Ordinals

When a job fails, Spring Batch consults `JobRepository` to evaluate `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`. With partitioning, `COMPLETED` partitions are typically skipped per step/restart rules, while incomplete ones resume based on metadata and reader state.

For restarts to be sound:

1. **Keep identifying `JobParameters`** (`batchKey`, `totalRows`, snapshot/version) and partition names unchanged.
2. **Keep the staging table intact** with all assigned `row_no` values; never recompute `ROW_NUMBER` over a live source.
3. **Never alter `gridSize`/splitting logic** across restarts if it changes the partition name → row range mapping.
4. **Reader state** must use the same stream name and immutable input so checkpoints remain valid.
5. **Idempotent writers**, or reconciliation plus compensation; never rely on an "exactly-once item execution" assumption across external systems.

### Example of Failure After Partial Commits

~~~text
partition1: [2501, 5001), chunk size 200

chunk 1..8: 1,600 items committed
chunk 9: DB error, transaction rolled back
StepExecution partition1: FAILED

Restart with the same JobInstance:
- reuse row_no and bounds of partition1
- resume from saved reader checkpoint, or replay the required portion
- writer does not duplicate outputs with the same (batch_key, source_id)
- reconcile all row_no 2501..5000 and business values
~~~

This is a conceptual illustration, not a guarantee that every implementation always resumes at exact item 1,601. The exact resume point depends on the reader, transactions, `ExecutionContext` persistence, and chunk states. Verify via failure-injection tests against your application's actual DB and reader.

If a partition reports `STARTED` while its worker is dead after a crash, determine its real state before re-triggering; never manually edit Spring Batch metadata tables to force `COMPLETED` without reconciliation.

## 16. Mathematical Unit Tests for Partitioner

Because `RowOrdinalPartitioner` has no Spring context or DB dependencies, it can be unit-tested directly with JUnit 5:

~~~java
@Test
void coversTenRecordsExactlyOnceAcrossThreePartitions() {
    Map<String, ExecutionContext> parts =
            new RowOrdinalPartitioner(10L).partition(3);

    assertEquals(List.of("partition0", "partition1", "partition2"),
            new ArrayList<>(parts.keySet()));
    assertEquals(3, parts.size());

    long expectedFrom = 1L;
    for (ExecutionContext context : parts.values()) {
        long from = context.getLong("fromRowInclusive");
        long to = context.getLong("toRowExclusive");

        assertEquals(expectedFrom, from);
        assertTrue(to > from);
        expectedFrom = to;
    }
    assertEquals(11L, expectedFrom);
}

@Test
void gridLargerThanRecordsDoesNotCreateEmptyPartitions() {
    Map<String, ExecutionContext> parts =
            new RowOrdinalPartitioner(2L).partition(8);

    assertEquals(2, parts.size());
    assertEquals(1L, parts.get("partition0")
                         .getLong("fromRowInclusive"));
    assertEquals(3L, parts.get("partition1")
                         .getLong("toRowExclusive"));
}

@Test
void rejectsInvalidDomain() {
    assertThrows(IllegalArgumentException.class,
            () -> new RowOrdinalPartitioner(0L));
    assertThrows(IllegalArgumentException.class,
            () -> new RowOrdinalPartitioner(Long.MAX_VALUE));
    assertThrows(IllegalArgumentException.class,
            () -> new RowOrdinalPartitioner(10L).partition(0));
}
~~~

**Property-based testing** can generate many small random `(N, gridSize)` pairs and verify: every `row_no` from 1 to N belongs to exactly one interval, no interval is empty, start/end endpoints match, and partition count never exceeds `min(N, gridSize)`. For small N, directly count how many intervals contain each ordinal:

~~~java
for (long rowNo = 1; rowNo <= totalRows; rowNo++) {
    final long ordinal = rowNo;
    long owners = parts.values().stream()
            .filter(ctx -> ctx.getLong("fromRowInclusive") <= ordinal
                    && ordinal < ctx.getLong("toRowExclusive"))
            .count();
    assertEquals(1L, owners);
}
~~~

Run this property check only on **small domains** in unit tests, not across billions of rows. It verifies the splitting algorithm; verifying real output data still requires integration tests.

## 17. Integration Tests: Sparse Data, Concurrency, and Reconciliation

Use a production-equivalent test database (such as PostgreSQL via Testcontainers) and load a source with sparse IDs:

~~~text
source_id:  3, 9, 17, 100, 101, 7000, 9000, 20000, 20002, 55000
row_no:    1, 2,  3,   4,   5,    6,    7,     8,     9,    10
~~~

Test run:

1. Materialize exactly 10 records into staging ordered by `source_id`, verifying contiguous ordinals 1..10.
2. Launch `rowJob` with `totalRows=10`, `gridSize=3`, and a pool of at least two threads; log `partitionName`, `StepExecutionId`, and `from/to`.
3. Verify workers read the exact three intervals `[1,5)`, `[5,9)`, `[9,11)`; assuming no filters/skips, outputs contain **all 10 `source_id`s** with expected normalized values.
4. Inject a transient writer error after some chunks commit; verify rollback/restart creates no duplicate keys and all final outputs are accurate.
5. Attempt to mutate staging under the same `batchKey` in a test; snapshot protection must catch the violation rather than silently proceeding.
6. Test `gridSize=1, 3, 16`; outputs must be identical even though partition counts and runtimes differ.

Example SQL queries reconciling staging to target:

~~~sql
-- Source rows expected but missing from output.
SELECT s.row_no, s.source_id
FROM staged_order AS s
LEFT JOIN normalized_order AS n
  ON n.batch_key = s.batch_key
 AND n.source_id = s.source_id
WHERE s.batch_key = :batch_key
  AND n.source_id IS NULL;

-- Output rows without a corresponding source record.
SELECT n.source_id
FROM normalized_order AS n
LEFT JOIN staged_order AS s
  ON s.batch_key = n.batch_key
 AND s.source_id = n.source_id
WHERE n.batch_key = :batch_key
  AND s.source_id IS NULL;
~~~

In addition to key sets, verify `net_total` against business formulas, check **`readCount`/`writeCount`/`filterCount`/`skipCount`/`rollbackCount`**, and inspect any external side effects. When business rules allow filtering/skipping, build the **expected** output set under that policy; never assume target row count always equals source row count.

## 18. Measuring Bottlenecks and Choosing Partition Size

Ordinal splitting balances **assigned record count**, yet does not automatically balance CPU load, byte size, or I/O count. A benchmark should hold the same snapshot fixed while varying partition count, worker count, and chunk size systematically:

| Experiment | `gridSize` | Worker Pool | Chunk Size | What to Measure |
| --- | --- | --- | --- | --- |
| A | 1 | 1 | 200 | Baseline throughput, commit latency |
| B | 4 | 2 | 200 | Real overlap achieved, DB pool contention |
| C | 4 | 4 | 200 | CPU, I/O, DB locks, and throughput |
| D | 16 | 4 | 200 | Do smaller partitions cut skew or add overhead? |
| E | 16 | 8 | 200 | DB/`JobRepository` limits and GC |
| F | 16 | 4 | 500 | Commit overhead vs. rollback/memory |

Monitor:

- **Per partition:** assigned rows, read/write/filter/skip, commit/rollback, duration, and items/sec.
- **Per executor:** active threads, queue depth, rejections, scheduling wait time.
- **Per DB:** query plan/index scan, page latency, connection wait, lock wait, transaction duration.
- **Per JVM:** CPU, heap, allocation, GC pauses, thread contention.
- **Snapshot stage:** build duration and staging storage footprint, plus cleanup cost once the job finishes or expires retention.

**Snapshot preparation cost must be included in total pipeline time.** If materializing ordinals takes 20 minutes only to save 5 minutes of processing, ordinal partitioning yields no net win. In a workload with a solid PK index, PK-range partitioning may have lower overhead. If another database must read a PostgreSQL snapshot, transferring staging data can also carry significant cost.

With 1.2 million records and `chunk(200)`, there are roughly 6,000 ideal data chunks across the job (barring filters/skips); actual commits differ due to partial trailing chunks, retries, rollbacks, and metadata. Raising worker count increases concurrent DB load; reserve connection headroom for other workloads.

## 19. Common Mistakes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Boundary record appears twice | Worker uses `<= to` instead of `< to` | Standardize on `[from,to)` and test off-by-one |
| First or last record missing | 0-based row index vs. 1-based `Partitioner`, or wrong upper bound | Lock in 1-based ordinals and verify N+1 |
| Same `source_id` gets two ordinals | Snapshot query duplicated rows via many-to-one join | Enforce unique `(batch_key,source_id)` and define logical records |
| Restart after source inserts misses/duplicates rows | `ROW_NUMBER` recomputed over live source | Stage an immutable snapshot and reuse it on restart |
| Tail worker slows down under `OFFSET` | DB scans and discards huge row prefixes | Use indexed ordinals or PK/keyset ranges |
| Equal row counts yet one partition drags | Heterogeneous item cost or concentrated lock/I/O | Use more smaller slices or balance by estimated cost |
| CSV file split mid-record | Confused physical newlines with record boundaries | Pre-shard with a parser or build a record-offset index |
| Reader restarts at wrong position | Input changed, non-unique sort key, or stream name shifted | Pin snapshot, use unique sort key, test recovery |
| Adding threads reduces throughput | Exhausted DB pool, locks, or GC/I/O saturation | Measure bottleneck, then reduce or tune concurrency |
| Job reports `COMPLETED` with wrong numbers | Processor/writer race or unexpected skips/filters | Reconcile record IDs and business values |
| `totalRows=0` throws error | Job lacks an empty-input branch | Preflight `COUNT` and handle explicit no-op |
| Overflow on `N + 1` | Unvalidated `long` domain | Bound N, use `Math.addExact`, or switch representation |

## 20. End-of-Lesson Lab and Checklist

**Practice lab:** prepare a snapshot of 100,000 records with sparse source IDs where 10% of records are many times heavier than the rest. Configure `RowOrdinalPartitioner`, `JdbcPagingItemReader`, and an idempotent writer; run on the same staging table with `gridSize=1,4,16` and pool sizes `1,2,4`.

Required deliverables:

1. Prove via unit tests that every ordinal belongs to exactly one partition, even when `gridSize > N` or `N` is indivisible.
2. Prove via integration tests that every valid business key produces the right result with zero omissions or duplicates.
3. Inject a writer failure after several chunks commit; restart the same `JobInstance` and reconcile outputs.
4. Test a buggy variant that recomputes `ROW_NUMBER()` over a mutating source and explain the risks prevented by snapshots.
5. Record per-partition metrics, CPU, DB wait, throughput, and total snapshot cost to decide between ordinal and PK partitioning.

Pre-operations checklist:

- [ ] Clearly define **logical records**; never split arbitrarily by physical line count on CSVs with quoted newlines.
- [ ] Maintain an immutable snapshot/manifest, unique sort key, and contiguous `row_no` from 1 to N.
- [ ] Pin `batchKey`, `totalRows`, partition names, `gridSize`, and restart policy.
- [ ] Use `[fromRowInclusive, toRowExclusive)` uniformly across `Partitioner` and readers.
- [ ] Keep readers `@StepScope`, paging by a stable sort key; shared dependencies must be thread-safe.
- [ ] Use transactional writers with business-key idempotency; guard all non-DB side effects.
- [ ] Test sparse data, small N, trailing boundaries, rollbacks, restarts, and forbidden snapshot mutations.
- [ ] Collect per-partition metrics, executor queue depth, DB pool, I/O, snapshot build time, and slowest worker duration.
- [ ] Choose partition count, chunk size, and thread pool from real data; never assume more threads is always faster.

**Remember:** row/record partitioning is safe only when each "row" is a **logical record with a stable identity and order**, assigned to **exactly one interval**. `Partitioner` sets the boundaries; `@StepScope` keeps workers reading their own slice; checkpoints, immutable inputs, and idempotent writers preserve accuracy across retries and restarts. Scaling efficiency depends on total snapshot cost, workload skew, and DB/CPU/I/O headroom—not merely row count or worker count.
