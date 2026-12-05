# Indexing for Partitioning in Spring Batch: Access Path Design and Execution Plan Verification

## Lesson Objectives

In the **Database scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed workers. A common reason throughput stalls when adding workers is that **each partition still scans too much data**: CPU and connection pools climb, the database saturates, yet actual read throughput refuses to grow.

This lesson focuses on **indexing for partitioning**—designing indexes around **the predicates and ordering of each worker partition**—while distinguishing Spring Batch's work-splitting model from database **table partitioning** and **partition pruning**.

After this lesson, you will be able to:

- Distinguish Spring Batch `PartitionStep`, partition ranges/keys, database partitioned tables, and B-tree/BRIN indexes.
- Design indexes matching `WHERE`, `ORDER BY`, and cursor keys of `JdbcPagingItemReader`.
- Choose composite index column order when combining equality predicates like `snapshot_id`, `tenant_id` with range predicates like `event_id`.
- Evaluate partial indexes, covering indexes, index-only scans, BRIN, and index write/maintenance costs.
- Split inputs into **non-overlapping** slices and persist a durable partition plan for safe restarts.
- Use `EXPLAIN (ANALYZE, BUFFERS)`, statistics, and benchmarks to confirm indexes are actually used.
- Combine indexing with thread safety, transactions, retries/restarts, idempotency, and DB connection limits.
- Recognize when to tune queries/indexes first versus scaling partition counts or adopting remote architectures.

> **Version and scope:** Examples target **Spring Batch 5.2.x**, Java 17+, Spring Framework 6, and **PostgreSQL**. SQL features like `INCLUDE`, `BRIN`, `CREATE INDEX CONCURRENTLY`, `ON CONFLICT`, and `EXPLAIN` syntax are PostgreSQL-specific. For MySQL, Oracle, SQL Server, or other Spring Batch releases, verify actual dialects, optimizers, and APIs. Code snippets are illustrative configuration fragments with wiring guidance, not a complete runnable application.

## 1. Work Partitioning and Table Partitioning Are Two Different Things

**Spring Batch partitioning** splits a logical step into multiple **worker `StepExecution`s**. Each worker receives an `ExecutionContext` such as `startId`/`endId` and reads/processes its own slice of items. Workers may run within one JVM via `TaskExecutorPartitionHandler` or across multiple JVMs in remote partitioning.

**Database table partitioning** is how a DBMS physically stores one logical table across multiple physical partitions by key value, such as `business_date` or `tenant_id`. PostgreSQL can perform **partition pruning** when query predicates allow eliminating irrelevant table partitions.

**Indexes** are access structures helping the DB locate matching rows or satisfy sort orders efficiently. An unpartitioned table still uses indexes; a partitioned table can still lack the right indexes.

```mermaid
flowchart TD
    M["Spring Batch manager: PartitionStep"] --> P["Partitioner: range or business key"]
    P --> W0["Worker StepExecution 0"]
    P --> W1["Worker StepExecution 1"]
    P --> W2["Worker StepExecution 2"]
    W0 --> Q0["Query WHERE snapshot_id = S AND event_id >= a AND event_id < b"]
    W1 --> Q1["Query WHERE snapshot_id = S AND event_id >= b AND event_id < c"]
    W2 --> Q2["Query WHERE snapshot_id = S AND event_id >= c AND event_id < d"]
    Q0 --> DB[("PostgreSQL: planner + index/table partitions")]
    Q1 --> DB
    Q2 --> DB
```

**Do not confuse them:** A `PartitionStep` does not generate `CREATE INDEX` or `PARTITION BY` in PostgreSQL. Conversely, a physically partitioned table does not create Spring Batch worker `StepExecution`s. Both techniques can complement each other, yet each must be designed and measured separately.

| Mechanism | What does it split? | Where do correctness/restarts live? | Potential performance pitfalls |
| --- | --- | --- | --- |
| Spring Batch local partitioning | Item set into worker `StepExecution`s in one JVM | `JobRepository`, partition names, `ExecutionContext`, business sink | Per-partition table scans, DB pool saturation, data skew |
| Spring Batch remote partitioning | Worker `StepExecution`s across processes/hosts | Metadata, command dispatch, in-flight tracking, idempotency | Network + centralized DB bottleneck, many concurrent scans |
| PostgreSQL partitioned table | Physical rows split by partition key | DB constraints, transactions, partition DDL | Pruning skipped if predicates do not match partition key |
| B-tree index | Key order supporting filters, ranges, and sorting | Keys/indexes maintained by DB | `INSERT`/`UPDATE` overhead; low-selectivity indexes |
| BRIN index | Summarizes min/max ranges per physical page range | DB index summaries | Fits append-only/correlated data; poor for random key distribution |

## 2. Sample Scenario: Ten Million Events in One Snapshot

Suppose a job normalizes millions of payment events. Inputs carry `snapshot_id` to fix the logical dataset, monotonically rising `event_id`, and `tenant_id` for tenant isolation.

```sql
CREATE TABLE payment_event (
    event_id      bigint PRIMARY KEY,
    snapshot_id   varchar(100) NOT NULL,
    tenant_id     varchar(80) NOT NULL,
    business_date date NOT NULL,
    status        varchar(20) NOT NULL,
    gross_amount  numeric(18,2) NOT NULL
);
```

A worker handling slice `[1_000_000, 1_200_000)` executes:

```sql
SELECT event_id, tenant_id, gross_amount
FROM payment_event
WHERE snapshot_id = :snapshotId
  AND event_id >= :startId
  AND event_id <  :endId
ORDER BY event_id ASC;
```

**`startId` is inclusive; `endId` is exclusive**. Enforce the exact same convention across all workers:

```text
partition-0: [1_000_000, 1_200_000)
partition-1: [1_200_000, 1_400_000)
partition-2: [1_400_000, 1_600_000)
```

No `event_id` belongs to two adjacent slices. A slice may contain **fewer** than 200,000 rows due to ID gaps; `endId - startId` is the **keyspace width**, not a guaranteed row count.

### Priority Index for This Query

```sql
CREATE INDEX idx_payment_event_snapshot_id
    ON payment_event (snapshot_id, event_id);
```

This is a composite B-tree index. With `snapshot_id = :snapshotId` and a range predicate on `event_id`, the DB uses the equality prefix then range-scans the relevant slice. Ascending `event_id` order also aligns with index order, often avoiding a separate sort step.

**Note:** `event_id bigint PRIMARY KEY` already creates a unique B-tree index on `event_id` alone. The new index is **not strictly redundant** with the primary-key index because it leads with `snapshot_id`. Still, if the table only holds a single snapshot or a very narrow range, the optimizer might pick the primary-key index and filter `snapshot_id` afterward. Never add composite indexes unless `EXPLAIN` and benchmarks prove benefits outweigh maintenance costs.

## 3. Designing Composite Indexes Around Real Predicates

Multi-column B-trees perform best when key predicates align with the index's **leftmost prefix**. A practical guideline for range queries:

1. Place frequent **equality** columns first, accounting for query mix and selectivity.
2. Place the **range key** next so the DB scans a narrow ordered slice.
3. Ensure paging `ORDER BY` clauses align with the index order whenever feasible.
4. Never pile every column into one giant index; write costs, disk footprint, and cache pressure rise.

### Different Query Shapes

| Worker query | Candidate index | Notes |
| --- | --- | --- |
| `snapshot_id = S AND event_id BETWEEN ...` | `(snapshot_id, event_id)` | Equality + range; ideal for paging by `event_id` |
| `snapshot_id = S AND tenant_id = T AND event_id range` | `(snapshot_id, tenant_id, event_id)` | Two equalities before range; great if every query filters tenant |
| `tenant_id = T AND event_id range` | `(tenant_id, event_id)` | Do not rely on an index leading with `snapshot_id` if queries omit snapshot |
| `business_date = D AND event_id range` | `(business_date, event_id)` | Good for daily jobs when date is an equality filter |
| `status = 'PENDING' AND snapshot_id = S` | Partial index or `(status, snapshot_id, event_id)` | Watch out for `status` mutating mid-run |
| `ORDER BY event_id` with no filter | PK index on `event_id` may suffice | No extra composite index needed |

**Do not create every possible index up front.** Select indexes based on hot queries and real read/write workloads. Every additional index slows down `INSERT`/`UPDATE`/`DELETE` and `VACUUM`/maintenance, potentially lowering overall batch throughput.

### Tenant-Filtered Example

```sql
SELECT event_id, tenant_id, gross_amount
FROM payment_event
WHERE snapshot_id = :snapshotId
  AND tenant_id = :tenantId
  AND event_id >= :startId
  AND event_id < :endId
ORDER BY event_id ASC;
```

Candidate index:

```sql
CREATE INDEX idx_payment_event_snapshot_tenant_id
    ON payment_event (snapshot_id, tenant_id, event_id);
```

When a worker filters both `snapshot_id` and `tenant_id`, this index narrows the scan tighter than `(snapshot_id, event_id)`. However, if another job **omits the tenant predicate**, this new index may not replace the earlier one cleanly because `tenant_id` sits ahead of `event_id`.

**Equality column ordering is not a rigid "highest cardinality first" rule.** Evaluate reuse across other queries, data skew, selectivity, and `ORDER BY`; the PostgreSQL planner chooses the actual access path.

## 4. Indexing for Paging and Keyset Scans

`JdbcPagingItemReader` reads page by page, persists state via `ItemStream`, and uses sort keys to guarantee restartability. On large workloads, a unique key like `event_id` is far easier to reason about than non-unique sort keys.

### Why a Unique Sort Key Matters

Suppose a worker reads with:

```sql
ORDER BY business_date
```

Thousands of items share the same `business_date`. A checkpoint recording only the date cannot pinpoint which rows within that date already finished without a deterministic tie-breaker. For paging/keyset readers, pick a unique sort key or unique composite sort key.

For example:

```sql
ORDER BY event_id ASC
```

`event_id` is the primary key in our sample schema, giving a total order. If IDs are only unique per tenant, include tenant/snapshot or a composite sort key.

### `OFFSET` Pagination Breaks Down on Deep Pages

A hand-written query like:

```sql
SELECT event_id, gross_amount
FROM payment_event
WHERE snapshot_id = :snapshotId
ORDER BY event_id
LIMIT 500 OFFSET 4000000;
```

Still has to walk and discard millions of entries. An index supporting the sort does **not** make deep `OFFSET` cheap.

In a custom keyset reader/cursor, you might write:

```sql
SELECT event_id, gross_amount
FROM payment_event
WHERE snapshot_id = :snapshotId
  AND event_id > :lastCommittedEventId
  AND event_id < :endId
ORDER BY event_id ASC
LIMIT 500;
```

`lastCommittedEventId` must have **committed** semantics, not merely the last ID returned by `read()` before a chunk rolled back. Never build a reader updating `lastReadId` on every read and persisting it arbitrarily; follow the `open/update/close` checkpoint lifecycle and transaction boundaries.

**Note:** `JdbcPagingItemReader` already generates key-based paging/restart SQL from its sort keys; the keyset SQL above illustrates the access path, **not SQL you manually append to the builder** when using the standard reader.

## 5. Other Index Types: Partial, Covering, and BRIN

### 5.1. Partial Index by Status

If workers mainly read `status = 'PENDING'`:

```sql
CREATE INDEX idx_payment_pending_snapshot_id
    ON payment_event (snapshot_id, event_id)
    WHERE status = 'PENDING';
```

Query matching the condition:

```sql
SELECT event_id, gross_amount
FROM payment_event
WHERE snapshot_id = :snapshotId
  AND status = 'PENDING'
  AND event_id >= :startId
  AND event_id < :endId
ORDER BY event_id ASC;
```

This index stays much smaller than a full index when `PENDING` rows are rare, speeding up reads. Yet **a partial index only helps when the planner can prove the query's predicate implies the index predicate**. With prepared statements and parameterized `status = :status`, generic plans may fail to deduce partial-index eligibility at plan time. Verify `EXPLAIN` with realistic prepared statement shapes.

**Major restart risk:** If workers mutate `status` from `PENDING` to `DONE` while readers page across a **live mutable result set**, rows vanish mid-scan, causing skipped or duplicated items under OFFSET or unstable bounds. Use an immutable snapshot, a transactionally guarded process indicator, or a reader designed for mutating sets; **adding a partial index does not fix broken checkpoint semantics**.

Partial indexes also update whenever `status` changes, creating substantial index churn and `VACUUM` overhead on heavy state-transition workloads.

### 5.2. Covering Indexes and `INCLUDE`

If workers need `gross_amount` and `tenant_id` without touching heap pages for every row, a candidate is:

```sql
CREATE INDEX idx_payment_snapshot_event_cover
    ON payment_event (snapshot_id, event_id)
    INCLUDE (tenant_id, gross_amount);
```

`INCLUDE` columns are non-key payload stored in leaf pages—they **do not act as search or sort keys**. PostgreSQL can choose an **index-only scan** when all needed columns reside in the index and the visibility map allows it. Index-only scans are **never guaranteed**, especially on frequently updated tables where heap pages lack `all-visible` bits.

Also weigh:

- Larger index footprint, fewer entries per page, higher RAM/disk consumption.
- More expensive writes/`UPDATE`s, reducing HOT update eligibility.
- Never keep both the plain index and covering index permanently "just in case"; benchmark and drop redundant indexes via safe migrations.

### 5.3. BRIN When IDs Correlate with Physical Storage Order

On massive append-only tables where `event_id` correlates tightly with physical heap order, a BRIN index is tiny:

```sql
CREATE INDEX idx_payment_event_id_brin
    ON payment_event USING brin (event_id)
    WITH (pages_per_range = 64);
```

BRIN stores min/max summaries per page range, skipping distant blocks on broad ID range scans. However, BRIN cannot replace B-trees for point lookups or `ORDER BY event_id LIMIT 500`. When IDs arrive out of order or rows are updated/relocated, BRIN degrades rapidly.

If you already have a primary-key B-tree and a composite paging index, do not add BRIN out of habit. Compare index size (GB), heap blocks read, and query times under real load.

### Quick Comparison

| Index type | Strengths | Trade-offs |
| --- | --- | --- |
| Composite B-tree | Equality + range + ordered paging | Storage size and write maintenance cost |
| Partial B-tree | Small active subset with stable predicate | Planner must prove predicate match; churn if filter column mutates |
| Covering B-tree / `INCLUDE` | Can reduce heap fetches for read-only queries | Larger index, costlier updates, visibility map governs index-only scans |
| BRIN | Huge append-only tables physically correlated with range key | False positives; provides no B-tree ordering |
| No new index | Broad scans, existing indexes already fit, writes are the bottleneck | Accepts scan cost when planner chooses it legitimately |

## 6. Durable Partition Planning Instead of Recomputing on Restart

Great indexes help little if partition bounds shift. `Partitioner.partition(gridSize)` returns `partitionName → ExecutionContext`. Across restarts, **partition names and slice bounds must remain stable** so the framework resumes the right worker `StepExecution`s.

An anti-pattern is querying `MIN/MAX(event_id)` on a live table at every restart and re-slicing by current worker count. If rows changed or `gridSize` changed, `partition-2` suddenly points to a different dataset than its saved checkpoint.

### 6.1. Persisting a Frozen Partition Plan

Create an application-managed plan table:

```sql
CREATE TABLE batch_partition_plan (
    run_key       varchar(160) NOT NULL,
    partition_no  integer NOT NULL,
    start_id      bigint NOT NULL,
    end_id        bigint NOT NULL,
    PRIMARY KEY (run_key, partition_no),
    CHECK (start_id < end_id)
);
```

Suppose run `settlement-2026-11-25-v1` is planned against a fixed snapshot:

```sql
INSERT INTO batch_partition_plan
    (run_key, partition_no, start_id, end_id)
VALUES
    ('settlement-2026-11-25-v1', 0, 1000000, 1200000),
    ('settlement-2026-11-25-v1', 1, 1200000, 1400000),
    ('settlement-2026-11-25-v1', 2, 1400000, 1600000);
```

This table is **not part of Spring Batch's built-in schema**; it is an application contract freezing the slices. Its primary key automatically creates an index on `(run_key, partition_no)` for loading the plan; do not add a duplicate index.

**Note:** `CHECK (start_id < end_id)` validates only single rows—it **does not prevent overlapping rows within the same run**, guarantee zero gaps, or prove full snapshot coverage. Run validation before launching.

### 6.2. Checking for Overlapping Ranges

```sql
WITH ordered AS (
    SELECT partition_no,
           start_id,
           end_id,
           LAG(end_id) OVER (
               PARTITION BY run_key
               ORDER BY start_id, partition_no
           ) AS previous_end
    FROM batch_partition_plan
    WHERE run_key = :runKey
)
SELECT *
FROM ordered
WHERE previous_end IS NOT NULL
  AND start_id < previous_end;
```

This query must return **0 rows** for disjoint sorted slices. Check **gaps** via `start_id > previous_end` if contiguous ranges are required. When source IDs naturally have holes, **ID-space** gaps may be harmless if verified empty of source rows; verify zero omissions via source/target or snapshot reconciliation.

**Also validate:** snapshot min/max, IDs outside the plan, empty partitions, tenant/snapshot boundaries, and row-count skew. Never blindly compute `endId = maxId + 1` if `BIGINT` overflow is possible; compute bounds safely or use inclusive upper bounds with matching operators.

### 6.3. Data Skew: Equal ID Widths Do Not Mean Equal Rows

Suppose partition A covers 200,000 IDs containing 195,000 events, while partition B of equal width contains only 2,000 events. B finishes quickly; the whole job waits on A. That is **data skew**, not an index bug.

Mitigations:

- Compute boundaries from histograms/row counts on the **frozen snapshot**.
- Partition by tenant/account if inputs are independent and indexed accordingly.
- Increase logical partition count moderately so the scheduler distributes work dynamically.
- Subdivide hot regions into smaller slices **in a newly versioned plan**, never silently altering mappings for a failed `JobInstance` awaiting restart.
- Measure `readCount`, elapsed time, index/heap blocks read, and DB lock waits **per partition**.

## 7. Spring Batch 5.2 Java: `Partitioner` Reading a Frozen Plan

A `Partitioner` can load slices from `batch_partition_plan`. The snippet below assumes existing `JdbcTemplate`, `JobRepository`, and transaction manager beans.

### 7.1. Model and `Partitioner`

```java
public record PartitionRange(
        int partitionNo,
        long startInclusive,
        long endExclusive) {}

public final class StoredRangePartitioner implements Partitioner {

    private final JdbcTemplate jdbc;
    private final String runKey;

    public StoredRangePartitioner(JdbcTemplate jdbc, String runKey) {
        this.jdbc = jdbc;
        this.runKey = runKey;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        List<PartitionRange> ranges = jdbc.query("""
                SELECT partition_no, start_id, end_id
                FROM batch_partition_plan
                WHERE run_key = ?
                ORDER BY partition_no
                """,
                (rs, row) -> new PartitionRange(
                        rs.getInt("partition_no"),
                        rs.getLong("start_id"),
                        rs.getLong("end_id")),
                runKey);

        if (ranges.isEmpty()) {
            throw new IllegalStateException(
                    "No stored partition plan for runKey=" + runKey);
        }

        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (PartitionRange range : ranges) {
            if (range.startInclusive() >= range.endExclusive()) {
                throw new IllegalStateException("Invalid partition bounds");
            }

            String partitionName =
                    String.format(Locale.ROOT,
                            "slice-%04d", range.partitionNo());

            ExecutionContext context = new ExecutionContext();
            context.putLong("startId", range.startInclusive());
            context.putLong("endId", range.endExclusive());

            if (result.put(partitionName, context) != null) {
                throw new IllegalStateException(
                        "Duplicate partition name " + partitionName);
            }
        }

        return result;
    }
}
```

**Notable details:**

- `partition(int gridSize)` accepts `gridSize` yet loads the **frozen plan**; ignoring `gridSize` here is intentional so **partition identity never shifts on restart**. Actual partition count may differ from `gridSize`.
- Names like `slice-0000` remain deterministic by `partition_no`; Spring Batch typically names worker `StepExecution`s using step name + partition name.
- `startId`/`endId` live in each worker's **isolated `ExecutionContext`**, never in a mutable singleton reader field.
- This code **does not itself check cross-range overlaps/gaps**; validate the plan beforehand and cover it with tests.
- Tie `runKey` to stable identifying `JobParameters`/snapshots; never generate a fresh timestamp on restart.

### 7.2. Injecting `runKey` into the `Partitioner`

In the manager step config, bind the `Partitioner` to the **manager `StepExecution`** context:

```java
@Bean("storedRangePartitioner")
@StepScope
Partitioner storedRangePartitioner(
        JdbcTemplate jdbc,
        @Value("#{jobParameters['runKey']}") String runKey) {

    return new StoredRangePartitioner(jdbc, runKey);
}
```

This demonstrates **late binding** `runKey` at the manager step. Never share one mutable singleton `Partitioner` across concurrent `JobInstance`s while mutating a `currentRunKey` field. When using job-scoped beans in multi-threaded/partitioned setups, understand thread context propagation limits; the manager-scoped approach above avoids shared mutable worker state.

## 8. Worker Reader: Indexes Must Match the Exact Generated Query

### 8.1. DTO and `JdbcPagingItemReader`

```java
public record PaymentEvent(
        long eventId,
        String tenantId,
        BigDecimal grossAmount) {}
```

Worker reader receiving bounds from `StepExecutionContext`:

```java
@Bean("paymentEventReader")
@StepScope
JdbcPagingItemReader<PaymentEvent> paymentEventReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotId']}") String snapshotId,
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endId']}") Long endId) {

    return new JdbcPagingItemReaderBuilder<PaymentEvent>()
            .name("paymentEventReader")
            .dataSource(dataSource)
            .selectClause("""
                    SELECT event_id, tenant_id, gross_amount
                    """)
            .fromClause("FROM payment_event")
            .whereClause("""
                    WHERE snapshot_id = :snapshotId
                      AND event_id >= :startId
                      AND event_id < :endId
                    """)
            .parameterValues(Map.of(
                    "snapshotId", snapshotId,
                    "startId", startId,
                    "endId", endId))
            .sortKeys(Map.of("event_id", Order.ASCENDING))
            .pageSize(500)
            .rowMapper((rs, rowNum) -> new PaymentEvent(
                    rs.getLong("event_id"),
                    rs.getString("tenant_id"),
                    rs.getBigDecimal("gross_amount")))
            .saveState(true)
            .build();
}
```

**Why does `(snapshot_id, event_id)` fit?** The reader filters `snapshot_id` by equality, narrows `event_id` by range, and sorts by that exact key. One index supports both predicates and ordering.

**Warning:** `JdbcPagingItemReader` is stateful and instantiated **per worker `StepExecution`** via `@StepScope`. Never share one instance across multiple threads in **the same multi-threaded step** assuming thread safety. Likewise, changing `snapshotId`, reader name, sort key, or bounds across restarts invalidates saved checkpoints.

### 8.2. Idempotent Processor and Writer

```java
public record NormalizedPayment(
        String runKey,
        long eventId,
        BigDecimal netAmount) {}

@Bean("paymentProcessor")
@StepScope
ItemProcessor<PaymentEvent, NormalizedPayment> paymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    BigDecimal factor = new BigDecimal("0.98");
    return item -> new NormalizedPayment(
            runKey,
            item.eventId(),
            item.grossAmount()
                    .multiply(factor)
                    .setScale(2, RoundingMode.HALF_EVEN));
}
```

Output table:

```sql
CREATE TABLE processed_payment (
    run_key      varchar(160) NOT NULL,
    event_id     bigint NOT NULL,
    net_amount   numeric(18,2) NOT NULL,
    PRIMARY KEY (run_key, event_id)
);
```

The primary key creates a unique index on `(run_key, event_id)` automatically; **do not add a duplicate index** on those columns just because the writer uses UPSERT.

```java
@Bean("paymentWriter")
JdbcBatchItemWriter<NormalizedPayment> paymentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedPayment>()
            .dataSource(dataSource)
            .sql("""
                    INSERT INTO processed_payment
                        (run_key, event_id, net_amount)
                    VALUES (:runKey, :eventId, :netAmount)
                    ON CONFLICT (run_key, event_id)
                    DO UPDATE SET net_amount = EXCLUDED.net_amount
                    """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runKey", item.runKey())
                            .addValue("eventId", item.eventId())
                            .addValue("netAmount", item.netAmount()))
            .build();
}
```

Business-key idempotency tolerates retries, restarts, and duplicate deliveries. Yet if the same `runKey/eventId` is reprocessed with an altered payload, the UPSERT overwrites the old result. **The snapshot must remain immutable** or the writer must enforce version/hash guards to reject mismatches.

### 8.3. Worker Step and Manager `PartitionStep`

```java
@Bean("paymentWorker")
Step paymentWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("paymentEventReader")
        ItemStreamReader<PaymentEvent> reader,
        @Qualifier("paymentProcessor")
        ItemProcessor<PaymentEvent, NormalizedPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<NormalizedPayment> writer) {

    return new StepBuilder("paymentWorker", jobRepository)
            .<PaymentEvent, NormalizedPayment>chunk(500, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean("partitionExecutor")
TaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("db-partition-");
    executor.initialize();
    return executor;
}

@Bean("paymentManager")
Step paymentManager(
        JobRepository jobRepository,
        @Qualifier("paymentWorker") Step worker,
        @Qualifier("storedRangePartitioner") Partitioner partitioner,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("paymentManager", jobRepository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

This configures **local partitioning**, not remote chunking. For a complete `Job`, define a `Job` starting with `paymentManager`, along with `JobRepository`, `PlatformTransactionManager`, `DataSource`/schema, and a frozen partition plan.

**Operational note:** `gridSize(4)` is an organizational hint—it does not guarantee "always four concurrent DB queries," especially when the plan has many partitions, executors are bounded, DB pools serve other jobs, or worker runtimes skew. Measure active threads, pending DB connections, per-partition read/commit rates, and total job duration.

## 9. Database Table Partitioning and Partition Pruning

If PostgreSQL partitions the source table by `business_date`, date predicates let the optimizer prune physical partitions outside the query window.

### 9.1. Range-Partitioned Table Example

```sql
CREATE TABLE payment_event_by_date (
    business_date date NOT NULL,
    event_id      bigint NOT NULL,
    snapshot_id   varchar(100) NOT NULL,
    tenant_id     varchar(80) NOT NULL,
    gross_amount  numeric(18,2) NOT NULL,
    PRIMARY KEY (business_date, event_id)
) PARTITION BY RANGE (business_date);

CREATE TABLE payment_event_2026_11
    PARTITION OF payment_event_by_date
    FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');

CREATE TABLE payment_event_2026_12
    PARTITION OF payment_event_by_date
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
```

Query:

```sql
SELECT event_id, gross_amount
FROM payment_event_by_date
WHERE business_date = DATE '2026-11-25'
  AND snapshot_id = :snapshotId
  AND event_id >= :startId
  AND event_id < :endId
ORDER BY event_id;
```

When the planner recognizes the partition-key predicate, PostgreSQL **prunes** December's partition. Inside November's partition, however, millions of rows from other snapshots may still reside. You still need an index covering `snapshot_id` and `event_id` **within the surviving partition**.

```sql
CREATE INDEX idx_payment_date_snapshot_event
    ON payment_event_by_date (snapshot_id, event_id);
```

In PostgreSQL, creating an index on the **partitioned parent** creates matching leaf indexes on child partitions per version semantics. Logically, partitioned-table indexes differ from **a single global physical index** spanning all partitions.

### 9.2. Why DB Partitioning Does Not Replace Spring Batch Partitioning

Suppose `business_date` prunes down to November's partition, while Spring Batch launches 16 workers reading different ID ranges for that same date: the database still receives **16 concurrent queries** hitting that one physical partition. Good indexes and capacity help; if all 16 contend on shared index/heap pages or pool slots, throughput saturates.

Conversely, if Spring Batch assigns each worker a distinct date, workers touch separate physical partitions—a clean way to reduce contention when the workload permits.

### 9.3. Unique Constraints Must Align with the Partition Key

In PostgreSQL declarative partitioning, unique/primary-key constraints on a **partitioned parent** must include the partition key columns (because indexes live on individual leaves). That is why our example uses `PRIMARY KEY (business_date, event_id)`.

If a business ID must be globally unique **independent of `business_date`**, never assume leaf-level unique indexes enforce global uniqueness across the parent. Enforce global uniqueness via dedicated lookup/key design or external validation.

### 9.4. Queries Omitting the Partition Key May Fail to Prune

```sql
SELECT *
FROM payment_event_by_date
WHERE snapshot_id = :snapshotId
  AND event_id BETWEEN :startId AND :endId;
```

If PostgreSQL cannot infer `business_date` from predicates, the query scans all physical partitions. **Spring Batch partitioning by `event_id` does not automatically supply a `business_date` predicate for DB pruning.**

Always identify the database partition key, include matching predicates in worker readers, and verify with `EXPLAIN`.

## 10. Verifying Indexes with `EXPLAIN (ANALYZE, BUFFERS)`

Saying "we created an index so it will be fast" is never enough. PostgreSQL's optimizer chooses **sequential scan**, bitmap index scan, index scan, or index-only scan based on row estimates, selectivity, table size, cache state, and statistics.

### 10.1. Explain the Exact Worker Query Shape

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, tenant_id, gross_amount
FROM payment_event
WHERE snapshot_id = 'snapshot-2026-11-25-v1'
  AND event_id >= 1000000
  AND event_id < 1200000
ORDER BY event_id ASC
LIMIT 500;
```

Key fields to inspect:

| Field | What to verify |
| --- | --- |
| `Index Scan / Index Only Scan / Bitmap Heap Scan / Seq Scan` | Which access method the planner picked |
| `Index Cond` | Which predicates actually drive index lookups |
| `Filter` | Residual predicates evaluated after fetching rows |
| `actual time, rows, loops` | Real timings and row counts; exposes planner misestimates |
| Estimated `rows` | Does it deviate sharply from actual rows? |
| `Buffers: shared hit/read` | Cache hits vs. disk reads; excessive hits still burn CPU/cache |
| `Heap Fetches` | For Index Only Scans, how often visibility checks forced heap lookups |
| `Sort` | Is the query sorting outside the index, spilling to memory/disk? |
| `Planning Time / Execution Time` | Separates planning overhead from execution cost |
| `Partition Pruning` / child scans | Confirms irrelevant physical partitions were skipped |

Never fabricate expected explain plans or timings before measuring. If the planner chooses a sequential scan for a slice spanning 80% of a table, **sequential scan may genuinely be faster**; blindly forcing index scans often hurts performance.

### 10.2. Statistics and `ANALYZE`

After bulk loads or major distribution shifts, update PostgreSQL statistics:

```sql
ANALYZE payment_event;
```

Check autovacuum/analyze freshness, histograms, most-common values, and row estimates. When `snapshot_id` or `tenant_id` is heavily skewed, planner estimates can drift. Consider extended statistics or workload analysis when correlated columns skew estimates.

**Never ship `SET enable_seqscan = off` as a "production fix"** to force indexes. Use it only in controlled experiments to compare access paths, then fix the underlying index, query, or schema.

### 10.3. Test Across Different Slices

A hot slice with 200,000 rows may yield a completely different plan and latency than a sparse slice with 2,000 rows. Test:

- Early, middle, and late slices of the snapshot.
- Large tenants vs. small tenants.
- First pages vs. late pages of the reader.
- Warm cache vs. post-workload shifts under controlled conditions.
- 1, 2, 4, and 8 concurrent workers (not just a single isolated query).

**A fast single-query plan does not prove 16 concurrent workers will scale**, as DB connection pools, lock waits, disk queues, buffer-cache pressure, and network limits can emerge as new bottlenecks.

## 11. End-to-End Tuning Order: Database to Spring Batch

Follow a disciplined sequence:

### Step 1 — Capture the Exact Worker Query

Inspect SQL logs or `JdbcPagingItemReader` instrumentation to lock down the real query shape, e.g.:

```text
snapshot equality + optional tenant equality + event_id range + stable ordering
```

Never tune an assumed query that differs from the actual `WHERE` and `ORDER BY` emitted at runtime.

### Step 2 — Measure a Sequential Baseline

Run 1 worker against a fixed snapshot and record:

- Read rate (items/sec) and `read()`/SQL time.
- `readCount`, `writeCount`, `filterCount`, `commitCount`, `rollbackCount`.
- Total `JobExecution` duration, CPU, and heap/GC.
- Query latency p50/p95, shared buffer hits/reads, DB pool `pending`.
- Output business row count and checksum/completeness by run key.

### Step 3 — Inspect the Access Path

Run `EXPLAIN (ANALYZE, BUFFERS)` with representative worker parameters; examine `Index Cond`, `rows`, `Sort`, and `Heap Fetches`. Refresh statistics if estimates drift.

### Step 4 — Add Only Evidence-Backed Indexes

Add composite indexes matching equality/range/sort predicates—or partial/covering/BRIN indexes where proven beneficial. Benchmark before/after while measuring **write overhead**: unique conflicts, WAL, index bloat, bulk-load times, and disk usage.

### Step 5 — Freeze the Partition Plan and Verify Disjoint Coverage

Lock snapshot, partition names, and bounds before execution; verify zero overlaps and full coverage. Never alter the plan of a `JobInstance` awaiting restart.

### Step 6 — Increase Concurrency Gradually

Test local partitioning with 2, then 4 workers. Ensure the DB pool accommodates writers, `JobRepository`, and co-located jobs; watch hot pages, lock waits, and queues. Never assume raising `gridSize` scales throughput linearly.

### Step 7 — Test Failure and Restart

Inject a failure after several partitions commit, restart the **exact same `JobInstance`**, and verify completed partitions are skipped/restored while failed partitions resume their exact bounds. Keep writers idempotent and reconcile output business keys, not just `JobStatus`.

## 12. Illustrative Benchmark: Different Effects of Indexing and Concurrency

Assume one large snapshot and identical processing logic. The table below is **strictly illustrative of how to read measurements**, not an actual Spring Batch or PostgreSQL benchmark:

| Configuration | Concurrent workers | Total duration | DB pool pending | Interpretation |
| --- | ---: | ---: | --- | --- |
| No composite index, range scan | 1 | 90 minutes | low | Excessive unnecessary I/O |
| Composite `(snapshot_id, event_id)` | 1 | 44 minutes | low | Queries scan far less data |
| Composite index, local partitioning | 2 | 27 minutes | low | Headroom still available |
| Composite index, local partitioning | 4 | 17 minutes | moderate | Sublinear improvement |
| Composite index, local partitioning | 8 | 18 minutes | high | DB contention/pool starts limiting |
| Extra redundant indexes + 8 workers | 8 | 22 minutes | high | Higher write/maintenance overhead hurts |

In this illustration, **fixing the right index cuts runtime sharply before adding workers**, and 8 workers perform worse than 4. Always draw conclusions from real data across the entire read/process/write pipeline.

### Metrics to Report

```text
speedup(index_only) = baseline_duration / indexed_duration

speedup(4_workers)  = indexed_1_worker_duration
                      / indexed_4_worker_duration

throughput_business = committed_valid_business_items
                      / end_to_end_duration_seconds

parallel_efficiency = speedup / worker_count
```

`parallel_efficiency` is an approximate indicator across identical workloads and infrastructure—it cannot isolate every DB or OS overhead. A fast speedup with missing/duplicate output or broken restarts **does not count as an improvement**.

## 13. Target Table Indexes and Write Contention

Indexes matter on the write side too. Workers typically upsert into a business sink keyed by business key:

```sql
CREATE TABLE processed_payment (
    run_key      varchar(160) NOT NULL,
    event_id     bigint NOT NULL,
    net_amount   numeric(18,2) NOT NULL,
    PRIMARY KEY (run_key, event_id)
);
```

When workers execute:

```sql
INSERT INTO processed_payment
    (run_key, event_id, net_amount)
VALUES (:runKey, :eventId, :netAmount)
ON CONFLICT (run_key, event_id)
DO UPDATE SET net_amount = EXCLUDED.net_amount;
```

The primary key's unique B-tree index enables **conflict detection and idempotency**. If two workers emit duplicate `(run_key, event_id)` via partition overlap or redelivery, the unique constraint prevents duplicate logical rows—though colliding on the same key increases lock waits and transaction latency.

**Never treat a unique constraint as a substitute for a valid partition plan.** With overlapping partitions, a job can report `COMPLETED` while doing double the work, executing repeated UPSERTs, and inflating metadata counters past actual new rows.

### Hot Keys and Hot Pages

Ways to reduce write contention:

- Partition work by independent business keys so no two workers handle the same `run_key/event_id`.
- Use appropriate JDBC batching, modest transaction sizes, and avoid no-op `UPDATE`s.
- Minimize redundant indexes; every write updates every index.
- If multiple workers update a single `settlement_summary` row, switch to per-item/per-partition staging and aggregate after a synchronization barrier.
- Measure `pg_stat_activity`, lock waits, DB pools, and write p95; **never blame reader indexes if the bottleneck sits in the writer**.

## 14. Are `JobRepository` Indexes Part of This Problem?

`JobRepository` maintains its own tables (`BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and contexts) for lifecycle/restart metadata, separate from input table `payment_event`.

In heavily partitioned jobs:

- Every worker owns a `StepExecution` and checkpoint, increasing metadata writes.
- Repository transactions/connections can saturate if chunks are tiny or concurrency is extreme.
- Monitor lock waits, sequence generation, metadata row growth, and retention.
- **Never blindly add or alter indexes on `JobRepository` tables**, as Spring Batch owns that schema with version-specific assumptions. Review Spring Batch 5.2 schema migrations and metadata query plans before tuning.

**Isolate measurements:** A fast input reader paired with slow `JobRepository` commits cannot be fixed by indexing `payment_event`. Diagnose the real bottleneck, reduce commit frequency, or scale metadata DB resources appropriately.

## 15. Correctness Testing: Indexes Must Never Alter the Dataset

A good index speeds up **the exact same logical query** without changing outputs or checkpoints.

### 15.1. Testing Disjointness in the Plan

```java
@Test
void rangesAreDisjointAndOrdered() {
    List<PartitionRange> ranges = List.of(
            new PartitionRange(0, 1000, 2000),
            new PartitionRange(1, 2000, 3000),
            new PartitionRange(2, 3000, 4000));

    List<PartitionRange> byStart = ranges.stream()
            .sorted(Comparator.comparingLong(
                    PartitionRange::startInclusive))
            .toList();

    for (int i = 0; i < byStart.size(); i++) {
        assertTrue(byStart.get(i).startInclusive()
                < byStart.get(i).endExclusive());

        if (i > 0) {
            assertTrue(byStart.get(i - 1).endExclusive()
                    <= byStart.get(i).startInclusive());
        }
    }
}
```

This unit test checks only **three illustrative ranges**; it does not prove a real plan covers an entire snapshot. Integration tests must read plans from the DB, verify snapshot min/max, detect gaps containing rows, and test empty partitions.

### 15.2. Post-Job Item Reconciliation

```sql
SELECT s.event_id
FROM payment_event s
LEFT JOIN processed_payment p
  ON p.event_id = s.event_id
 AND p.run_key = :runKey
WHERE s.snapshot_id = :snapshotId
  AND p.event_id IS NULL
ORDER BY s.event_id;
```

If every snapshot item should be written, this query must return **0 rows** after `COMPLETED`. If processors filter or skip items, apply the exact matching business predicates. `writeCount` never replaces coverage reconciliation.

### 15.3. Comparing Output Before and After Adding Indexes

Using the same snapshot and two separate test run keys, compare:

- Business key sets.
- Output values per key or controlled checksums.
- Filter/skip counts under identical semantics.
- Total committed rows and duplicate-key counts.
- Fault-injection restarts: `COMPLETED` partitions are skipped/restored properly; `FAILED` partitions resume from checkpoints.
- SQL plan latency and end-to-end duration.

Indexes do not alter business semantics, yet changing query code at the same time as adding an index can silently shift scope. **Add the index first while holding query logic constant** for clean comparisons.

### 15.4. Testing Partitioning Under Skewed Data

Create a fixture where 90% of rows sit in 10% of the ID range. Verify:

1. Which slice holds the most rows and takes longest.
2. Whether many sparse partitions add pointless metadata overhead.
3. Whether indexes and planner switch access paths between hot and cold slices.
4. Whether raising `gridSize` shrinks makespan or just inflates lock/connection waits.
5. Whether the stored plan remains stable across restarts of the same `JobInstance`.

## 16. Operating Indexes on Large Tables

### 16.1. Creating Indexes in Production

PostgreSQL supports:

```sql
CREATE INDEX CONCURRENTLY idx_payment_snapshot_event_new
    ON payment_event (snapshot_id, event_id);
```

`CREATE INDEX CONCURRENTLY` avoids long write-blocking table locks, yet it **consumes more resources, runs longer, and can fail leaving an `INVALID` index** requiring cleanup. It cannot run inside a **transaction block**; migration tools like Flyway or Liquibase must run it as a non-transactional migration.

Never build huge indexes concurrently with peak batch runs without budgeting I/O, WAL, disk space, replication lag, and rollback plans. Once the new index is verified, drop obsolete indexes in a separate migration after confirming no other workload relies on them.

### 16.2. Monitoring Index Stats and `VACUUM`

Start with PostgreSQL views like `pg_stat_user_indexes` and `pg_stat_user_tables` to inspect scan counts, tuples fetched, and vacuum/analyze activity. Aggregate stats never tell the full story of a single query; pair them with `EXPLAIN`, query telemetry, and real workload metrics.

On write-heavy tables:

- Index bloat, dead tuples, and visibility map lag degrade index-only scans.
- Autovacuum and `ANALYZE` need sufficient capacity.
- `REINDEX` and maintenance windows must be scheduled to protect SLAs.
- Partial indexes over rapidly changing status columns trigger write amplification.
- Wide `INCLUDE` indexes increase cache pressure.

### 16.3. Retention and Partitioned Tables

With daily/monthly PostgreSQL table partitioning, retention often detaches or drops old physical partitions; however, such DDL **must never drop the input snapshot of a `JobInstance` that still requires restarts or auditing**.

Never judge exclusively by `FAILED` vs. `COMPLETED`: check retention rules across datasets, `JobRepository`, business sinks, and replay requirements. Dropping a physical table partition deletes its local indexes too—a restarted worker cannot re-read deleted data.

## 17. Common Design Mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Raising `gridSize` without range predicates in queries | N workers full-scan the same table | Put slice bounds in `WHERE` backed by a fitting index |
| Indexing only `event_id` when queries filter a selective snapshot | DB fetches many rows then filters snapshot | Benchmark `(snapshot_id, event_id)` |
| Putting range key ahead of equality key by habit | Scans broad index regions needlessly | Order columns around real query shape |
| Non-unique sort key | Paging/restarts skip or duplicate rows | Use a unique, immutable sort key |
| Deep `OFFSET` in custom readers | Deep pages grow progressively slower | Use keyset or properly checkpointed paging readers |
| Recomputing `MIN/MAX` on live table per restart | Shifting bounds break checkpoints | Freeze partition plan per run/snapshot |
| Equating ID width with row count | Severe partition skew | Measure row counts and size bounds by distribution |
| Partial index `status = 'PENDING'` while workers mutate status | Result set shifts mid-paging | Use immutable snapshots or guarded process indicators |
| Assuming DB partition pruning replaces Spring Batch partitioning | Zero worker parallelism or still scanning heavily | Separate both layers and coordinate predicates |
| Assuming Batch partitioning automatically prunes DB tables | Queries touch all leaf partitions | Add DB partition-key predicates where appropriate |
| Huge covering index | Minimal read gain, slower writes/DB | Measure index-only hits, heap fetches, and write cost |
| Neglecting writer unique indexes/idempotency | Retries/restarts write duplicates | Enforce business keys + unique constraints + validation |
| Creating indexes duplicate with existing PK/`UNIQUE` | Disk waste and write amplification | Audit existing indexes before migrating |
| Setting `enable_seqscan = off` in production | Degrades other query plans | Rely on optimizer, statistics, and benchmarks |
| Running `CREATE INDEX CONCURRENTLY` inside a transaction migration | Migration SQL fails | Configure controlled non-transactional migration |
| Benchmarking only one isolated query | N-worker job throughput still stalls | Benchmark the full job across concurrency levels |

## 18. Production Checklist

- [ ] Clearly distinguished Spring Batch partitioning, DB table partitioning, partition pruning, and indexing.
- [ ] Every worker query includes exact `snapshot`/`tenant`/`date` equality filters and slice range bounds.
- [ ] Ranges follow `[start, end)` or another uniform convention with zero overlap or omissions.
- [ ] Partition names, ranges, and snapshots are frozen per `JobInstance` for reliable restarts.
- [ ] `JdbcPagingItemReader` uses a unique sort key, stable name, and intentional `saveState`.
- [ ] Composite indexes align with real `WHERE`, `ORDER BY`, and selectivity.
- [ ] No indexes duplicate existing primary keys or unique constraints.
- [ ] Inspected `EXPLAIN (ANALYZE, BUFFERS)` across varied slices, tenants, and pages.
- [ ] `ANALYZE`/autovacuum statistics are fresh; checked misestimates, buffer reads, and sorts.
- [ ] For partial/covering/BRIN indexes, measured write amplification and predicate stability.
- [ ] On PostgreSQL partitioned tables, queries enable pruning and unique constraints include the partition key as required.
- [ ] Partition concurrency scales within DB connection, CPU, and I/O budgets—not just worker core counts.
- [ ] Writers are idempotent with unique business keys and post-restart reconciliation for gaps/duplicates.
- [ ] Tested plan disjointness/coverage, data skew, worker crashes, and `JobInstance` restarts.
- [ ] Fixed `runKey`/snapshots and output staging/versioning support intentional reprocessing.
- [ ] Production index migrations plan for `CREATE INDEX CONCURRENTLY`, rollbacks, disk, and WAL.
- [ ] Monitoring tracks DB lock waits, pool `pending`, read latency, partition throughput, and `JobRepository` overhead.
- [ ] Decisions to "add an index," "split partitions," or "optimize the writer" follow measured bottlenecks, not guesswork.

## Self-Check Questions

**1. If we already use Spring Batch `PartitionStep`, do we still need indexes?** Usually yes. Partitioning splits logical work; if every worker still scans excessive pages, scaling workers only overloads the database.

**2. When is `(snapshot_id, event_id)` strongest?** When queries filter `snapshot_id = ...` and range/order by `event_id`, and the planner finds that access path superior to alternative scans.

**3. Why can't `(snapshot_id, tenant_id, event_id)` automatically replace `(snapshot_id, event_id)` for every query?** Queries omitting the tenant predicate cannot jump directly to `event_id` ranges across the middle `tenant_id` column as cleanly.

**4. Does `gridSize=8` mean eight workers run and eight DB queries execute concurrently?** No. Actual concurrency depends on the partition plan, executor, resource pools, scheduling, and handler design.

**5. Does creating a partial index for `PENDING` guarantee safe restarts?** No. If the `PENDING` set mutates while workers run, readers, paging, and checkpoints still need safeguards against omissions and duplicates.

**6. Are index-only scans always fast with zero heap access?** No. Required columns must be present and the visibility map must mark pages all-visible; `Heap Fetches` can still occur.

**7. Does a date-partitioned PostgreSQL table prune automatically when workers filter only `event_id`?** Not by default. Queries need predicates on the partition key (or predicates from which the planner can deduce them) to prune physical partitions.

**8. Why can adding more indexes slow down a batch job?** Every write updates extra indexes, inflating disk/WAL traffic, cache pressure, bloat, and lock/maintenance overhead.

**9. When should you prefer BRIN over B-tree?** On huge tables where physical row order correlates strongly with the range key and queries scan broad intervals; always benchmark, as BRIN cannot replace B-trees for small ordered paging.

**10. What matters most when restarting a partition?** Partition names, bounds, snapshots, and checkpoints must stay consistent, writers must be idempotent, and committed business keys must be reconciled afterward.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, manager/worker architecture.
- [Spring Batch 5.2 — Spring Batch Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html#partitioning): `Partitioner`, `ExecutionContext`, grid size, and restarts.
- [Spring Batch 5.2 — Database Readers and Writers](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/database.html): `JdbcPagingItemReader` and sort keys.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `StepExecution`/`ExecutionContext` and checkpoints.
- [PostgreSQL — Multicolumn Indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html): leftmost prefix behavior, ranges, and multi-column B-trees.
- [PostgreSQL — Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html): `INCLUDE`, visibility maps, and heap fetches.
- [PostgreSQL — Partial Indexes](https://www.postgresql.org/docs/current/indexes-partial.html): predicate implication and optimizer usage.
- [PostgreSQL — BRIN Indexes](https://www.postgresql.org/docs/current/brin.html): physical order correlation and page-range summaries.
- [PostgreSQL — Declarative Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html): partition pruning, per-partition indexes, and key constraints.
- [PostgreSQL — Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html): index/seq/bitmap scans, estimates, and actual execution plans.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): index/table statistics, lock and activity signals.
- [PostgreSQL — Building Indexes Concurrently](https://www.postgresql.org/docs/current/sql-createindex.html): `CONCURRENTLY` and transaction restrictions.

**Key Takeaway:** **Indexes for partitioning must match each worker's exact `WHERE` and `ORDER BY` clauses**—never rely solely on spawning more `StepExecution`s. For Spring Batch jobs running over snapshots and ID ranges, composite B-trees like `(snapshot_id, event_id)` are strong candidates to test, using **`EXPLAIN (ANALYZE, BUFFERS)` and real benchmarks** to decide. Keep partition plans and checkpoints stable across restarts, measure both readers and writers/DB pools, protect business outputs with idempotency, and scale worker counts only when database headroom and correctness are proven.
