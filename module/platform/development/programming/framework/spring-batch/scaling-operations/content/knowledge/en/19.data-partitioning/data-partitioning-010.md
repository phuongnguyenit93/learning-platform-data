# Avoiding Missing Boundary Records When Partitioning Data in Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Explain why **gaps, overlaps, and off-by-one errors** at partition boundaries are correctness bugs, not merely performance issues.
- Consistently apply the **half-open interval** convention `[startInclusive, endExclusive)` for IDs, timestamps, and ordered keys.
- Prove that a partition set **covers the full domain** without overlapping, rather than only comparing aggregate processed counts.
- Identify tricky edge cases: sparse IDs, negative values, `Long.MAX_VALUE`, empty partitions, non-unique keys, tied timestamps, precision, and timezones.
- Design stable snapshots/manifests while source data mutates and understand why `MAX(id)` does not create a point-in-time snapshot.
- Implement an illustrative `Partitioner`, `@StepScope` reader, and worker step in **Java 17 / Spring Batch 5.x** with boundary-accurate SQL predicates.
- Detect missing or duplicate records using SQL, property-based tests, crash/restart tests, and business-key reconciliation.
- Distinguish **partition boundaries** from **intra-partition checkpoints**, and manage idempotency and resource limits when scaling out.

## 1. A Single Boundary Record Can Corrupt an Entire Job

In the **SPRING_BATCH_SCALING_OPERATIONS** module, a job must process tens of millions of events. To utilize more CPU and I/O, the team splits data into four ranges and runs them concurrently via local or remote partitioning.

A common mistake: the manager creates two partitions `[1,100]` and `[100,200]`, while workers run `BETWEEN startId AND endId` in SQL. Because `BETWEEN` includes **both endpoints**, record `id=100` falls into **both** partitions.

The symmetric mistake: the manager declares `[1,100)` and `[101,200)`. When workers run `id >= start AND id < end`, record `id=100` belongs to **no partition**.

| Assignment | Actual predicate | `id=100` | Outcome |
| --- | --- | --- | --- |
| P0 `[1,100]`, P1 `[100,200]` | `BETWEEN start AND end` | Both workers receive | **Duplicate** |
| P0 `[1,100)`, P1 `[101,200)` | `id >= start AND id < end` | Neither worker receives | **Missing** |
| P0 `[1,100)`, P1 `[100,201)` | `id >= start AND id < end` | P1 only receives | **Correct** |
| P0 `[1,101)`, P1 `[101,201)` | `id >= start AND id < end` | P0 only receives | **Correct** |

A record missed at a boundary can corrupt monetary totals, financial reports, invoices, or transaction states even while Spring Batch marks the job `COMPLETED`.

**The goal is not merely "keeping workers out of each other's way."** The goal is: *every record in the input snapshot is processed by its planned work slice accurately*, and every retry or restart continues honoring that plan.

## 2. Mathematical Model: Coverage, Disjointness, and Stability

Let `S` be the valid set of records in the snapshot, `K(r)` the partitioning key of record `r`, and the processing slices be `P0, P1, ..., Pn-1`.

A sound design requires three invariants:

1. **Coverage**: for every `r ∈ S`, at least one partition accepts `K(r)`.
2. **Disjointness**: for every `r ∈ S`, no two distinct partitions accept `K(r)`, unless the business intentionally designs duplicate delivery + deduplication.
3. **Stability**: across attempts belonging to **the same `JobInstance`**, set `S`, partition names, and assignment rules retain the exact same meaning.

With half-open intervals on the number line:

~~~text
Entire domain: [1, 1001)

P0: [1,   251)
P1: [251, 501)
P2: [501, 751)
P3: [751,1001)

1               251             501             751            1001
|------- P0 -------|------ P1 ------|------ P2 ------|------ P3 ------|
                   ^               ^               ^
               P1 only         P2 only         P3 only
~~~

Conditions for ranges sorted by start bound to be **non-empty, gap-free, non-overlapping, and cover the full domain**:

~~~text
first.startInclusive == global.startInclusive

for i = 0 .. n-2:
    ranges[i].endExclusive == ranges[i+1].startInclusive

last.endExclusive == global.endExclusive

for each range:
    range.startInclusive < range.endExclusive
~~~

When these invariants hold, every **key value in the domain** belongs to exactly one range. If record keys are **non-unique**, two records sharing a key still land in the same partition; verify business-key uniqueness and processing semantics separately.

### Quick Correctness Proof

Take two adjacent intervals `A=[a,b)` and `B=[b,c)`, with `a < b < c`. Any `x < b` in A's domain cannot belong to B because B requires `x >= b`. Value `x=b` does not belong to A because A requires `x < b`, yet belongs to B because B requires `x >= b`. Thus there is no overlap and no gap at `b`.

This argument applies to every adjacent pair under the rule above. Note that it **only proves boundary geometry**—it does not prove the source stays immutable or that workers execute and commit accurately.

## 3. Pick One Convention and Enforce It Everywhere

In a multi-layer system—`Partitioner`, `ExecutionContext`, SQL, file ranges, messages, and checkpoints—never let each layer guess inclusive vs. exclusive semantics.

**Recommended convention:**

- `startInclusive`: first value **included**.
- `endExclusive`: ending bound **excluded**.
- Spell out `endExclusive` explicitly; avoid vague names like `max`, `to`, or `lastId`.
- Workers always run `key >= :startInclusive AND key < :endExclusive`.
- Partition names and bounds are durably persisted in the snapshot/manifest for restarts.
- Bounds are validated before dispatch—never discovered only after workers finish.

~~~sql
SELECT id, payload
FROM batch_order_snapshot
WHERE snapshot_id = :snapshotId
  AND id >= :startInclusive
  AND id < :endExclusive
ORDER BY id;
~~~

Here `:param` represents application-layer binding such as `NamedParameterJdbcTemplate`, not raw PostgreSQL SQL syntax.

### Why Avoid `BETWEEN`?

~~~sql
-- Avoid for adjacent partitions if end is the
-- start of the next partition: BETWEEN includes both ends.
WHERE id BETWEEN :startInclusive AND :endExclusive;

-- Prefer:
WHERE id >= :startInclusive
  AND id < :endExclusive;
~~~

If a legacy source forces closed intervals `[low,high]`, two intervals `[1,100]` and `[101,200]` still work for discrete integers. However, that breaks easily when switching to timestamps, floats, or composite keys. Half-open intervals create a simple, composable contract that works across ordered key types.

### Never "Subtract 1" on Timestamps

For timestamps, never write `23:59:59.999` or `endTime.minusNanos(1)` to fake an inclusive end instant. Databases may store microseconds instead of nanoseconds, while other systems store milliseconds. Using `timestamp >= from AND timestamp < to`, where `to` is the start of the next window, eliminates precision drift.

## 4. Designing a Verifiable Partition Manifest

A **manifest** should persist the input snapshot, overall domain, and per-partition bounds. PostgreSQL example:

~~~sql
CREATE TABLE batch_snapshot (
    snapshot_id VARCHAR(100) PRIMARY KEY,
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('BUILDING', 'READY', 'EXPIRED')),
    first_id BIGINT NOT NULL,
    end_exclusive BIGINT NOT NULL,
    expected_count BIGINT NOT NULL
        CHECK (expected_count >= 0),
    CHECK (first_id < end_exclusive)
);

CREATE TABLE batch_order_snapshot (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_snapshot(snapshot_id),
    id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    PRIMARY KEY (snapshot_id, id)
);

CREATE TABLE batch_partition_manifest (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_snapshot(snapshot_id),
    partition_name VARCHAR(100) NOT NULL,
    start_inclusive BIGINT NOT NULL,
    end_exclusive BIGINT NOT NULL,
    expected_count BIGINT NOT NULL
        CHECK (expected_count >= 0),
    PRIMARY KEY (snapshot_id, partition_name),
    CHECK (start_inclusive < end_exclusive)
);

CREATE TABLE batch_order_result (
    snapshot_id VARCHAR(100) NOT NULL,
    id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, id)
);
~~~

Sample manifest covering domain `[1,1001)`:

~~~sql
INSERT INTO batch_snapshot(
    snapshot_id, state, first_id, end_exclusive, expected_count)
VALUES ('snap-20261125-01', 'BUILDING', 1, 1001, 1000);

INSERT INTO batch_partition_manifest(
    snapshot_id, partition_name, start_inclusive, end_exclusive,
    expected_count)
VALUES
 ('snap-20261125-01', 'partition0000',   1,  251, 250),
 ('snap-20261125-01', 'partition0001', 251,  501, 250),
 ('snap-20261125-01', 'partition0002', 501,  751, 250),
 ('snap-20261125-01', 'partition0003', 751, 1001, 250);
~~~

The `expected_count=250` values are accurate **only if the snapshot literally contains 1,000 contiguous IDs**. For sparse IDs, compute counts from `batch_order_snapshot` rather than range width. The `BUILDING` state blocks workers from starting; the capture process must populate data, verify invariants, and flip to `READY` **only after** all checks pass.

**Do not treat `CHECK(start_inclusive < end_exclusive)` as sufficient.** It only validates each row individually as non-empty; it does not prove there are no overlaps across rows or full coverage of the domain.

### Snapshot Membership and Content

When workers run for hours while a live source DB updates, saving `first_id` and `end_exclusive` alone is not enough. Existing IDs can be updated or deleted, or a lower-ID insert transaction can commit late. To make restarts truly reproducible, use an **immutable materialized snapshot**, versioned files, or a source offering proven as-of/CDC guarantees.

`snapshotId` should be an **identifying `JobParameter`**. One `JobInstance` uses one stable snapshot/manifest; reprocessing newer data is a separate logical job.

## 5. SQL Verification Before Publishing READY

There are two validation layers: checking **range geometry** and checking **actual record membership**.

### 5.1. Detecting Gaps and Overlaps Between Ranges

~~~sql
WITH ordered AS (
    SELECT
        partition_name,
        start_inclusive,
        end_exclusive,
        LAG(end_exclusive) OVER (
            ORDER BY start_inclusive, end_exclusive, partition_name
        ) AS previous_end
    FROM batch_partition_manifest
    WHERE snapshot_id = :snapshotId
)
SELECT partition_name, previous_end, start_inclusive,
       CASE
           WHEN start_inclusive > previous_end THEN 'GAP'
           WHEN start_inclusive < previous_end THEN 'OVERLAP'
       END AS problem
FROM ordered
WHERE previous_end IS NOT NULL
  AND start_inclusive <> previous_end;
~~~

Expect **0 rows**. Note that if the first or last partition is missing, this query can still return 0 rows; check the outer domain bounds separately.

### 5.2. Verifying Exact Outer Bounds and Range Count

~~~sql
WITH bounds AS (
    SELECT
        MIN(start_inclusive) AS actual_first,
        MAX(end_exclusive) AS actual_end,
        COUNT(*) AS partition_count
    FROM batch_partition_manifest
    WHERE snapshot_id = :snapshotId
)
SELECT
    s.first_id,
    s.end_exclusive AS expected_end,
    b.actual_first,
    b.actual_end,
    b.partition_count
FROM batch_snapshot s
CROSS JOIN bounds b
WHERE s.snapshot_id = :snapshotId;
~~~

`actual_first` must equal `first_id`, `actual_end` must equal `expected_end`, and `partition_count > 0` (unless the system defines a special policy for empty snapshots). Pair `MIN/MAX` checks with the adjacency check in 5.1; **matching min/max alone never proves there are no interior gaps**.

### 5.3. Verifying Every Record Belongs to Exactly One Partition

~~~sql
WITH assignment_count AS (
    SELECT s.id,
           COUNT(p.partition_name) AS matching_partitions
    FROM batch_order_snapshot s
    LEFT JOIN batch_partition_manifest p
      ON p.snapshot_id = s.snapshot_id
     AND s.id >= p.start_inclusive
     AND s.id < p.end_exclusive
    WHERE s.snapshot_id = :snapshotId
    GROUP BY s.id
)
SELECT
    COUNT(*) FILTER (WHERE matching_partitions = 0)
       AS unassigned_records,
    COUNT(*) FILTER (WHERE matching_partitions > 1)
       AS multiply_assigned_records
FROM assignment_count;
~~~

Expected:

~~~text
unassigned_records    = 0
multiply_assigned_records = 0
~~~

This is a **stronger** check than comparing totals: it identifies records matching 0, 1, or multiple ranges. Across tens of millions of rows, this query can incur substantial I/O; pair appropriate indexes, capture-stage validation, and end-of-job reconciliation.

### 5.4. Reconciling `expected_count` per Partition

~~~sql
SELECT p.partition_name,
       p.expected_count,
       COUNT(s.id) AS actual_count
FROM batch_partition_manifest p
LEFT JOIN batch_order_snapshot s
  ON s.snapshot_id = p.snapshot_id
 AND s.id >= p.start_inclusive
 AND s.id < p.end_exclusive
WHERE p.snapshot_id = :snapshotId
GROUP BY p.partition_name, p.expected_count
HAVING COUNT(s.id) <> p.expected_count;
~~~

Expect **0 rows** once `expected_count` is computed from the sealed snapshot. This catches count drift, though on its own it **does not replace** coverage/disjointness checks: overlapping ranges can carry `expected_count`s computed using the same broken predicates.

## 6. Java 17: Half-Open Range Partitioner Without Off-by-One Bugs

When the input is a locked contiguous ID domain (records need not be dense), the manager can split by **domain width** while workers filter via `[start,end)`.

Example using **Spring Batch 5.x** APIs:

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class HalfOpenRangePartitioner implements Partitioner {

    private final long firstInclusive;
    private final long endExclusive;

    public HalfOpenRangePartitioner(
            long firstInclusive, long endExclusive) {
        if (firstInclusive >= endExclusive) {
            throw new IllegalArgumentException("Empty or reversed range");
        }
        // Fail fast when the difference could overflow signed long.
        Math.subtractExact(endExclusive, firstInclusive);
        this.firstInclusive = firstInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long totalWidth =
                Math.subtractExact(endExclusive, firstInclusive);
        int partitions = (int) Math.min(totalWidth, (long) gridSize);
        long baseWidth = totalWidth / partitions;
        long remainder = totalWidth % partitions;
        long start = firstInclusive;

        Map<String, ExecutionContext> result =
                new LinkedHashMap<>();

        for (int i = 0; i < partitions; i++) {
            long width = baseWidth + (i < remainder ? 1 : 0);
            long end = Math.addExact(start, width);

            ExecutionContext context = new ExecutionContext();
            context.putLong("startInclusive", start);
            context.putLong("endExclusive", end);
            result.put(String.format(Locale.ROOT, "partition%04d", i),
                       context);

            start = end;
        }

        if (start != endExclusive) {
            throw new IllegalStateException("Partition coverage mismatch");
        }

        return result;
    }
}
~~~

### Properties to Verify

- Every partition has `width > 0`; if the domain only spans 3 values with `gridSize=8`, the code creates **3 partitions** instead of generating five empty intervals.
- Ranges are contiguous: `end(i) == start(i+1)`.
- First partition starts at `firstInclusive` and last partition ends at `endExclusive`.
- `Math.subtractExact` / `Math.addExact` detect integer overflow instead of silently wrapping bounds.
- When IDs have gaps, ranges stay accurate over the **key domain**, though record counts per worker may vary widely.
- `gridSize` is the target partition count, **not** the number of running threads or worker JVMs.
- Names `partition0000`, `partition0001`, ... stay deterministic given identical inputs and `gridSize`; **never change `gridSize` when restarting the same `JobInstance`** without a mapping-preservation strategy.

This code works for **initial partitioning** of a fresh snapshot. In production, **persist boundaries into a manifest** before starting workers. On restart, reload the persisted mapping instead of re-running the algorithm with a new `gridSize` that reassigns old names to different ranges.

### Quick Example Check

~~~java
var parts = new HalfOpenRangePartitioner(1, 11).partition(3);

// Produces:
// partition0000: [1,5)   -> 1,2,3,4
// partition0001: [5,8)   -> 5,6,7
// partition0002: [8,11)  -> 8,9,10
~~~

Do not assume `partition0000` always has the exact same width as the rest; remainder distribution gives the leading slices one extra value while remaining gap-free and non-overlapping.

## 7. Tricky Edge Cases: Sparse IDs, Negative Keys, Max Values, and Empty Domains

### 7.1. Sparse IDs Do Not Mean Partitioning Is Broken

Suppose a source has IDs:

~~~text
1, 2, 7, 9, 100, 101, 450, 900
~~~

Splitting `[1,901)` into 3 intervals by **arithmetic width** puts vastly different numbers of records into each slice. Correctness still holds because every ID falls into exactly one interval, yet load skew creates **stragglers**.

You can use statistics/quantiles or a manifest packing records by **actual count/cost** for better balance. Whenever you change the splitting method, re-verify boundary invariants and keep mappings frozen within a `JobInstance`.

### 7.2. Negative IDs

Partitions do not have to start at 0 or 1. Over `[-10,11)`, half-open splitting still works cleanly. Never write code assuming `id >= 0` if business keys allow negative numbers.

When using **hash buckets**, remember `x % n` in Java can be negative when `x < 0`. If Java uses `Math.floorMod(id, bucketCount)` while SQL uses `id % bucketCount` with different negative-number semantics, records land in mismatched buckets. Test Java and SQL consistently—better yet, define the mapping in **one place**.

### 7.3. `Long.MAX_VALUE` and `endExclusive` Overflow

Taking `MAX(id) + 1` as an exclusive upper bound overflows `long` when `MAX(id)=Long.MAX_VALUE`. The bound wraps negative and risks skipping **the entire trailing slice**.

Safe alternatives:

- **Read bounds from the manifest** and ensure the exclusive bound is representable in the chosen type.
- If the domain actually reaches `Long.MAX_VALUE`, use a **wider numeric type** (`BigInteger`/`NUMERIC`) for boundary arithmetic with checked conversions, or configure the final partition with an explicit inclusive upper bound.
- For timestamps, UUIDs, or strings lacking a natural "+1 successor," never add 1; use key predicates and explicit bounds.

Never use `Math.min(maxId + 1, ...)` to guard against overflow: the addition already overflowed **before** `Math.min` is called.

### 7.4. Empty Domains

If a snapshot holds zero records, `firstInclusive == endExclusive` conflicts with positive-width partitions. Treat an empty batch as an **explicit business state**: after input validation, route the job/step to a no-op branch, or use a no-op partition whose behavior has been verified with your actual `PartitionHandler`.

Never assume every framework version or handler routes an empty `Map.of()` as you expect; test the zero-record path explicitly.

## 8. Spring Batch Readers Must Match the Predicate and Context

Each worker `StepExecution` receives a context holding `snapshotId`, `startInclusive`, and `endExclusive`. A `@StepScope` bean binds those values when the worker starts.

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderRow(
        String snapshotId, long id,
        long sourceVersion, String payload) {}

@Configuration
class BoundaryReaderConfiguration {

    @Bean("boundaryReader")
    @StepScope
    JdbcCursorItemReader<OrderRow> boundaryReader(
            DataSource dataSource,
            @Value("#{jobParameters['snapshotId']}") String snapshotId,
            @Value("#{stepExecutionContext['startInclusive']}") Long start,
            @Value("#{stepExecutionContext['endExclusive']}") Long end) {

        if (snapshotId == null || snapshotId.isBlank()
                || start == null || end == null
                || start >= end) {
            throw new IllegalArgumentException(
                    "Invalid snapshot or partition boundary");
        }

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("boundaryReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT id, source_version, payload
                    FROM batch_order_snapshot
                    WHERE snapshot_id = ?
                      AND id >= ? AND id < ?
                    ORDER BY id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setLong(2, start);
                    ps.setLong(3, end);
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                        snapshotId,
                        rs.getLong("id"),
                        rs.getLong("source_version"),
                        rs.getString("payload")))
                .saveState(true)
                .build();
    }
}
~~~

**Notes:**

- `@StepScope` creates a reader per **worker `StepExecution`** in partitioning; do not assume every Java thread in every scaling model gets its own reader automatically.
- `.name("boundaryReader")` defines the reader's checkpoint namespace in `StepExecutionContext`.
- `.saveState(true)` lets `ItemStream` persist progress; the step must manage the reader's `open/update/close` lifecycle properly.
- `ORDER BY id` is unique because `(snapshot_id,id)` is the primary key. Without `ORDER BY`, positional checkpoints break even on an immutable snapshot.
- Use prepared statements—**never** concatenate boundaries from messages into SQL strings.
- This snippet assumes Spring Batch 5.x and configured datasource/transaction manager beans, omitting full job bootstrap wiring.

### Never "Adjust" Boundaries Inside the Worker

If the manager sets `endExclusive=501`, the worker must never write `id <= 501` or `id < 500`. One single place must be the **source of truth for boundary convention**; all readers, verification queries, and manifests share that rule.

## 9. Wiring the Worker Step and Local Partitioning

Spring Batch can run four partitions concurrently inside one JVM via `TaskExecutorPartitionHandler`/builder APIs, or across multiple JVMs via remote partitioning. Below is illustrative **Spring Batch 5.x** wiring with a bounded `TaskExecutor`.

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class BoundaryPartitionJobConfiguration {

    @Bean("boundaryPartitioner")
    Partitioner boundaryPartitioner() {
        // Load these bounds from the frozen snapshot manifest.
        return new HalfOpenRangePartitioner(1, 1001);
    }

    @Bean("boundaryWriter")
    ItemWriter<OrderRow> boundaryWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (OrderRow row : chunk) {
                jdbc.update("""
                    INSERT INTO batch_order_result(
                        snapshot_id, id, source_version, payload
                    )
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (snapshot_id, id) DO UPDATE
                    SET source_version = EXCLUDED.source_version,
                        payload = EXCLUDED.payload
                    WHERE (
                        batch_order_result.source_version,
                        batch_order_result.payload
                    ) IS DISTINCT FROM (
                        EXCLUDED.source_version, EXCLUDED.payload
                    )
                    """,
                    row.snapshotId(), row.id(),
                    row.sourceVersion(), row.payload());
            }
        };
    }

    @Bean("boundaryWorker")
    Step boundaryWorker(
            JobRepository repository,
            PlatformTransactionManager tx,
            @Qualifier("boundaryReader")
                JdbcCursorItemReader<OrderRow> reader,
            @Qualifier("boundaryWriter") ItemWriter<OrderRow> writer) {

        return new StepBuilder("boundaryWorker", repository)
                .<OrderRow, OrderRow>chunk(200, tx)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean("boundaryExecutor")
    ThreadPoolTaskExecutor boundaryExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(4);
        pool.setMaxPoolSize(4);
        pool.setQueueCapacity(8);
        pool.setThreadNamePrefix("boundary-");
        pool.initialize();
        return pool;
    }

    @Bean("boundaryManager")
    Step boundaryManager(
            JobRepository repository,
            @Qualifier("boundaryWorker") Step worker,
            @Qualifier("boundaryPartitioner") Partitioner partitioner,
            @Qualifier("boundaryExecutor") TaskExecutor executor) {

        return new StepBuilder("boundaryManager", repository)
                .partitioner("boundaryWorker", partitioner)
                .step(worker)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean("boundaryJob")
    Job boundaryJob(
            JobRepository repository,
            @Qualifier("boundaryManager") Step manager) {

        return new JobBuilder("boundaryJob", repository)
                .start(manager)
                .build();
    }
}
~~~

**Assumptions:** `boundaryReader` from section 8, `OrderRow` and `HalfOpenRangePartitioner` from earlier sections, and `JobRepository`/`DataSource`/`JdbcTemplate`/`PlatformTransactionManager` from application config. `snapshotId` must be passed as an identifying job parameter, and the snapshot must already be `READY`. This local example splits `[1,1001)` for easy observation; production must read **a persisted partition manifest** rather than hardcoding or recomputing bounds from live data.

The writer uses business key `(snapshot_id,id)` so replaying a record produces the same final state. If audit triggers, HTTP calls, message publishes, or additive counters exist, `UPSERT` alone does not make every side effect idempotent; use a ledger/outbox or dedicated business protocol.

### Why Does "No Missing Boundary Records" Also Require Accurate Checkpoints?

Suppose worker `partition0001` receives `[251,501)` and commits through ID 400. On restart, you must restore **both the original range and the reader checkpoint within that range**. If the manager shifts `partition0001` to `[301,551)` while the reader resumes at its previous item offset, the worker could skip `301..400` or overwrite another worker's slice.

**Never alter partition names, boundaries, snapshots, or input sort order** for a restartable `JobInstance` without a proven state-migration mechanism.

## 10. Timestamps: Day Boundaries, Precision, and Timezones

Workloads processing daily events suffer time-based off-by-one bugs more easily than ID-based ones.

Suppose you must process events for **2026-11-25 in Vietnam time**. The business window is:

~~~text
Local start: 2026-11-25 00:00:00 +07:00
Local end:   2026-11-26 00:00:00 +07:00

Equivalent UTC:
[start, end) =
[2026-11-24T17:00:00Z, 2026-11-25T17:00:00Z)
~~~

PostgreSQL predicate:

~~~sql
SELECT event_id, event_at, payload
FROM event_snapshot
WHERE snapshot_id = :snapshotId
  AND event_at >= :fromInclusive
  AND event_at < :toExclusive
ORDER BY event_at, event_id;
~~~

**Never** use `event_at BETWEEN '2026-11-25 00:00' AND '2026-11-25 23:59:59.999'` for timestamps of uncertain precision. An event at `23:59:59.999500` would be missed, while an event at exactly `00:00:00` the next day belongs solely in the next window, not both.

### Converting a Business Date to `Instant` in Java

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

record TimeWindow(Instant startInclusive, Instant endExclusive) {}

static TimeWindow businessDay(
        LocalDate date, ZoneId businessZone) {

    Instant start = date.atStartOfDay(businessZone).toInstant();
    Instant end = date.plusDays(1)
                      .atStartOfDay(businessZone)
                      .toInstant();

    return new TimeWindow(start, end);
}

// Example:
// businessDay(LocalDate.of(2026, 11, 25),
//             ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Explicitly specify the **business `ZoneId`** rather than relying on the worker host's default timezone. In Daylight Saving Time (DST) regions, a local day may not be 24 hours long. Computing the start of the next local day via `ZoneId` avoids the broken assumption that `start.plus(24h)` always lands on the right day boundary.

### Tied Timestamps and Checkpoints

Multiple events can share identical `event_at` values. If paging uses only:

~~~sql
WHERE event_at > :lastEventAt
ORDER BY event_at
~~~

then other events sharing the **same timestamp** as the previous page's final item are skipped. Always use a **unique, stable sort key**, such as `(event_at,event_id)`:

~~~sql
SELECT event_id, event_at, payload
FROM event_snapshot
WHERE snapshot_id = :snapshotId
  AND event_at >= :fromInclusive
  AND event_at < :toExclusive
  AND (
       :lastEventAt IS NULL
       OR (event_at, event_id) >
          (:lastEventAt, :lastEventId)
      )
ORDER BY event_at, event_id
LIMIT :pageSize;
~~~

Here `:lastEventAt`/`:lastEventId` must represent **the key of a fully committed record**, not merely the last record read before a writer rollback. `lastEventId` can be null on the first page, though `:lastEventAt IS NULL` needs properly typed parameters for the SQL driver; in real code, consider two separate SQL statements for the first page vs. subsequent pages to avoid PostgreSQL null-parameter type ambiguity.

## 11. Composite Keys and Keyset Pagination: Zero Skips on Tied Values

Beyond timestamps, partitioning by tenant and order ID or by `(created_at,id)` introduces **composite keys**.

Example data keyed by `(tenant_id, order_id)`:

~~~text
tenant=A: order 1, 2, 3
tenant=B: order 1, 2, 3
~~~

If a partition query only orders by `ORDER BY order_id`, ordering is **not globally unique across the snapshot**. The reader encounters multiple `order_id=2` rows from different tenants and can mis-skip if a page boundary splits that group.

Safe approach:

- Choose a **unique sort key**, such as `ORDER BY tenant_id, order_id`.
- When partitioning by tenant, keep `tenant_id = :tenantId` and sort by `order_id` (unique per tenant).
- When slicing ranges on a **composite key**, compare tuples using the exact same column order and collation:

~~~sql
SELECT tenant_id, order_id, payload
FROM order_snapshot
WHERE snapshot_id = :snapshotId
  AND (tenant_id, order_id) >=
      (:startTenant, :startOrder)
  AND (tenant_id, order_id) <
      (:endTenant, :endOrder)
ORDER BY tenant_id, order_id;
~~~

PostgreSQL supports lexicographical row-value comparisons for types with compatible operators. If any key component can be `NULL`, three-valued logic can exclude rows from matching either bound. Declare partition keys `NOT NULL`, or carve out a dedicated slice for `NULL` records.

### Offset Pagination on Mutating Datasets

Running:

~~~sql
SELECT id
FROM live_order
ORDER BY id
OFFSET 100000 LIMIT 1000;
~~~

on a source undergoing inserts/deletes causes rows to shift between page fetches. On an immutable snapshot, offset paging is easier to reason about though deep offsets still scan slowly. Keyset pagination usually scales better with appropriate indexes, provided **keysets also pair with stable snapshots and post-commit checkpoints**.

## 12. NULL, Collation, Hashing, and Unordered Keys

### 12.1. `NULL` Falls Outside Standard Range Comparisons

In SQL:

~~~sql
WHERE partition_key >= :startInclusive
  AND partition_key < :endExclusive
~~~

will **never select** rows with `partition_key IS NULL`. If business data permits nulls, enforce an explicit policy:

- Reject rows missing a partition key during source validation.
- Assign a **dedicated partition** with `partition_key IS NULL`.
- Normalize to a sentinel value **only when it cannot collide with real data** and every component applies it uniformly.

Never let one worker interpret null as `0` or `""` while another leaves it null.

### 12.2. String Ranges Depend on Collation

Splitting keys by `'A' <= key < 'M'` and `'M' <= key < 'Z'` breaks when source, worker, and DB use different collations (case sensitivity, Unicode normalization). Lock a single collation/encoding, or use a stable technical partition key instead of personal names or locale-sensitive strings.

For UUIDs without a "+1" successor rule, partition by prefix, hash bucket, or manifest sequence number instead of trying to compute `uuid + 1`.

### 12.3. Hash Partitioning Also Has "Boundaries"

With hash buckets `0..N-1`, the invariant is **every record maps to exactly one bucket**:

~~~text
bucket = floorMod(stableHash(businessKey), N)
~~~

Never hash with Java's `String.hashCode()` in one layer and swap in a different PostgreSQL hash function in SQL; hash algorithm, encoding, overflow handling, and salt/version must match. For integer IDs, Java `Math.floorMod(id, N)` and the SQL expression must share identical semantics, especially for negatives:

~~~sql
-- PostgreSQL: normalization for negative id, N > 0.
WHERE ((id % :bucketCount) + :bucketCount) % :bucketCount
      = :bucketIndex;
~~~

Hash buckets are not ordered ranges; they can struggle to exploit range scans and distribute unevenly if keys repeat. Changing `N` across attempts remaps nearly every record, breaking checkpoints/restarts unless versioned.

## 13. "Late-Arriving" Records Are Time-Boundary Issues Distinct from Off-by-One Bugs

A job seals `[00:00,01:00)` at 01:00, yet an event occurring at 00:59:58 is ingested at 01:02. Exact timestamp predicates still won't include an event that did not exist when the snapshot was captured.

Distinguish clearly:

- **Event time**: when the event actually happened at the business source.
- **Ingest/processing time**: when the platform received or processed the event.
- **Capture/snapshot time**: when the input dataset was created.
- **Watermark**: guarantee or assumption about event completeness up to an event-time boundary.

### Strategies for Late Arrivals

| Strategy | How it works | Trade-off |
| --- | --- | --- |
| Wait a **grace period** | Seal window after a defined delay | Increases latency before reports appear |
| **Source-backed watermark** | Seal once source guarantees events arrived up to bound | Requires real upstream protocol guarantees |
| **Delta/backfill job** | Build a separate delta snapshot for late events | Writer/aggregations must be idempotent and reconciled |
| **Recompute window** | Re-run full window with newer input version | Higher compute cost; needs result-replacement rules |
| **CDC/temporal history** | Capture versions and merge changes by log position | More complex consistency and retention |

Never inject a late event into a **READY snapshot** that already has checkpoints, as that alters the old `JobInstance`'s input set. Create a new delta snapshot or run an intentional reprocess with a new version and explicit business update rules.

### Late Commits of Smaller IDs

Likewise, `MAX(id)=1000000` does not guarantee every transaction holding `id <= 1000000` has committed. A transaction allocated ID 999999 may commit after the manager queries `MAX(id)`. Workers reading only committed rows at that time miss 999999; on restart, it suddenly appears. **ID sequences are not transaction commit order**.

To guarantee consistent membership, use transactional/materialized snapshots or versioned/CDC sources with compatible protocols rather than raw ID comparisons.

## 14. Checkpoints, Transactions, and Restarts at Chunk Boundaries

**Partition** boundaries dictate **which slice** a worker may read. **Chunk/checkpoint** boundaries dictate **how much within that slice** has committed. Both boundaries must stay consistent together.

For example, `partition0001=[251,501)`: the reader reads up to 400 while the writer commits chunks through 399. If the process dies inside the next chunk, a restart must allow reprocessing the uncommitted tail—never raise the partition's lower bound to `401` just because logs said "read 400."

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant W as Worker partition0001
    participant R as Snapshot Reader
    participant D as Business DB
    participant J as JobRepository
    M->>W: Range [251,501)
    W->>R: open(checkpoint)
    loop Committed chunks
      R-->>W: items
      W->>D: Write chunk transaction
      W->>J: Update checkpoint per lifecycle
    end
    R-->>W: Read next item
    Note over W,D: Crash before chunk commit
    M->>W: Restart same JobInstance / range
    W->>R: open(last valid checkpoint)
    R-->>W: Re-read uncommitted tail
~~~

Simplified diagram: physical commit order and atomicity between business writes and metadata updates depend on `DataSource`/`PlatformTransactionManager`/`JobRepository` wiring. When they do not share one physical transaction, outputs can commit before checkpoints save. That is why you need **idempotent writers**, not just accurate checkpoints.

### Never Mark Completion Solely from `readCount`

`readCount`, `writeCount`, skips/filters/retries, and final committed rows do not always match. With `UPSERT` writers, an item retried multiple times still results in one target row. With valid filters, `writeCount < readCount` does not mean records were dropped. Define **business invariants** to reconcile results accurately.

### Partition Names Must Stay Stable

`partition0001` in the prior attempt pointed to `[251,501)`. After scaling up to eight workers, never reuse that name for `[126,251)` inside the same `JobInstance` while old checkpoints remain live. Keep the partition manifest fixed and let the executor or remote worker pool regulate active slots; **executing worker count** can differ from **partition count**.

## 15. Remote Partitioning: Accurate Bounds Still Require Workers on Other Hosts to Read Consistently

In **local partitioning**, the manager hands distinct `StepExecutionContext`s to threads in the same JVM. In **remote partitioning**, workers on separate JVMs receive `StepExecution` messages over a transport protocol and read data themselves.

~~~mermaid
flowchart LR
    M["Manager / Manifest [start,end)"] --> Q["Broker request"]
    Q --> A["Worker JVM A: P0"]
    Q --> B["Worker JVM B: P1"]
    Q --> C["Worker JVM C: P2"]
    A --> S["Immutable snapshot DB"]
    B --> S
    C --> S
    A --> O["Business DB"]
    B --> O
    C --> O
~~~

Additional checks needed:

1. **Same snapshot version**: every worker reads the exact same snapshot—never a local path existing only on the manager.
2. **Same boundary contract**: manager and workers share end-exclusive semantics; never drift semantics across releases.
3. **Same data types**: uniform `long`/timestamp precision, timezone, and collation.
4. **Same metadata**: where remote partitioning queries `StepExecution`s via `JobRepository`, manager and workers must share compatible schemas/serializers/repositories.
5. **No dual owners on one partition** after timeouts/lease expirations when non-idempotent side effects exist; verify prior worker termination, fencing, or safe handoff.
6. **Replies/acks can be lost** even after a worker commits; rely on metadata/reconciliation and idempotency rather than treating timeouts as unprocessed.
7. **Avoid shipping sensitive payloads through the broker** when passing partition IDs/ranges lets workers read access-controlled sources directly.

**Remote chunking is a different model**: the manager typically owns the reader and ships chunk items to workers. It still requires stable snapshots and checkpoints, yet workers do not own separate partition readers as in remote partitioning.

## 16. Higher Throughput Must Never Trade Away Reliability

Some boundary bugs surface only when increasing concurrency:

- Workers reading over separate connections observe **different point-in-time snapshots**.
- One slow partition gets its snapshot cleaned up mid-run.
- Executor threads outgrow the JDBC pool, causing timeouts and retries.
- Concurrent workers update the same summary table, triggering deadlocks or **lost updates**.
- Late arrivals trickle into some partitions after others already finished.
- Partition counts change on restart, scrambling name/boundary mappings.
- Skew leaves fast workers idle while a worker holding dense trailing records drags out the job.

### Recommended Measurements

| Layer | Metrics | Purpose |
| --- | --- | --- |
| Snapshot | expected key count, data version, `READY` state | Know the exact frozen input |
| Partition manifest | range count, gap/overlap count, per-range `expected_count` | Verify assignment geometry |
| Worker | `StepExecution` status, read/write/commit/rollback counts | Spot slow or failing partitions |
| Executor | Active workers, queue depth, rejected tasks | Stay within concurrency capacity |
| JDBC pool | Active/pending/acquire wait | Avoid connection bottlenecks |
| Database | Lock wait, deadlocks, query plans, IO/WAL | Locate reader/writer bottlenecks |
| Business | Missing/duplicate keys, mismatched payloads/versions | Prove output accuracy |
| Restart | Time to recover, replayed items, checkpoint age | Meet RTO targets |

Never celebrate `throughput=50,000 reads/s` if 100 boundary IDs were dropped. **Useful throughput** must always be measured alongside result reconciliation.

## 17. Property-Based Testing for the Partitioner

Small examples easily fool developers into thinking all ranges work. Test odd widths, partition counts exceeding domain width, negative bounds, and ranges near `long` limits.

A standalone check using JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class HalfOpenRangePartitionerTest {

    @Test
    void coversDomainWithoutGapOrOverlap() {
        for (long first = -15; first <= 15; first++) {
            for (long width = 1; width <= 31; width++) {
                for (int gridSize = 1; gridSize <= 40; gridSize++) {
                    long last = first + width;
                    Map<String, ExecutionContext> parts =
                        new HalfOpenRangePartitioner(
                            first, last).partition(gridSize);

                    List<long[]> ranges = new ArrayList<>();
                    parts.values().forEach(ec -> ranges.add(
                        new long[] {
                            ec.getLong("startInclusive"),
                            ec.getLong("endExclusive")
                        }
                    ));
                    assertFalse(ranges.isEmpty());

                    long next = first;
                    for (long[] range : ranges) {
                        assertEquals(next, range[0]);
                        assertTrue(range[0] < range[1]);
                        next = range[1];
                    }
                    assertEquals(last, next);

                    // Prove every key in the domain belongs to exactly 1 range.
                    for (long id = first; id < last; id++) {
                        int matches = 0;
                        for (long[] range : ranges) {
                            if (id >= range[0] && id < range[1]) {
                                matches++;
                            }
                        }
                        assertEquals(1, matches);
                    }
                }
            }
        }
    }

    @Test
    void rejectsInvalidAndOverflowingDomain() {
        assertThrows(IllegalArgumentException.class,
            () -> new HalfOpenRangePartitioner(5, 5));
        assertThrows(ArithmeticException.class,
            () -> new HalfOpenRangePartitioner(
                    Long.MIN_VALUE, Long.MAX_VALUE));
    }

    @Test
    void supportsRangesNearLongMaxWithoutOverflow() {
        var partitions = new HalfOpenRangePartitioner(
                Long.MAX_VALUE - 10, Long.MAX_VALUE)
                .partition(4);
        assertEquals(4, partitions.size());
    }
}
~~~

This is an **exhaustive small-case sweep**, not yet a full property-based library. With jqwik/QuickTheories, you can generate thousands of random inputs to verify invariants while keeping deterministic regression tests for previously encountered boundary bugs.

The test above avoids `endExclusive = Long.MAX_VALUE + 1` since Java `long` cannot represent it. Real datasets containing `id = Long.MAX_VALUE` require the dedicated upper-bound handling discussed in section 7.3.

### Testing SQL with Boundary Fixtures

Build a fixture:

~~~sql
-- All records of a hypothetical snapshot:
-- id = 1, 2, 249, 250, 251, 500, 501, 750, 751, 1000
--
-- Expected:
-- [1,251)     -> 1,2,249,250
-- [251,501)   -> 251,500
-- [501,751)   -> 501,750
-- [751,1001)  -> 751,1000
~~~

For every boundary ID `251`, `501`, and `751`, assert **exactly one** worker receives it, and ID `1001` lies outside the domain. This catches any mismatch between the Java boundary generator and SQL predicates.

## 18. Fault Injection and Post-Retry/Restart Reconciliation

An integration test suite must go beyond unit-testing `Partitioner`:

1. **Empty snapshot**: zero rows; job takes the clean business no-op branch instead of running pointless range readers.
2. **Sparse IDs**: huge numeric gaps without dropping a single record.
3. **Boundary IDs**: first, last, and exact adjacent-boundary records go to exactly one worker.
4. **Negative and extreme keys**: negative IDs, near `Long.MIN_VALUE`/`Long.MAX_VALUE`, and proper overflow rejection.
5. **More slices than records**: no rogue empty partitions violating policy.
6. **Composite keys**: two tenants share identical order IDs; paging readers never skip on tied secondary keys.
7. **Tied timestamps**: multiple events share the same microsecond with distinct event IDs; keyset pagination drops none.
8. **Timezones/DST**: business day bounds convert identically to `Instant` across all workers.
9. **NULLs and collation**: sources with NULL/Unicode keys obey explicit, consistent partition rules.
10. **Late inserts/commits**: mutating the live source table post-snapshot leaves worker inputs unchanged.
11. **Source updates/deletes**: input versions stay constant within the same `JobInstance`.
12. **Crash before chunk commit**: worker rolls back and restarts cleanly; uncommitted trailing items reprocess if needed.
13. **Crash after business commit before metadata**: writer is replay-safe, zero duplicate outputs.
14. **Worker crash near a boundary**: kill worker at ID `250` or `251`; after restart, both IDs are present.
15. **Mixed manager/worker versions**: both agree on `startInclusive`/`endExclusive` and serializers.
16. **Scale 1 → 2 → 4 → 8 workers**: valid output counts never change; measure DB contention and throughput.
17. **Changing `gridSize` on restart**: policy rejects or reloads old manifest rather than silently shifting bounds.
18. **End-of-job reconciliation**: complete business keys, accurate payloads/versions, and verified external side effects.

### SQL to Find Snapshot Records Missing at the Sink

~~~sql
SELECT id
FROM batch_order_snapshot
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT id
FROM batch_order_result
WHERE snapshot_id = :snapshotId;
~~~

Expect **0 rows** for full-copy workloads. Reverse the `EXCEPT` operands to find unexpected extra outputs.

### SQL to Detect Mismatched Versions or Payloads

~~~sql
SELECT s.id
FROM batch_order_snapshot s
JOIN batch_order_result o
  ON o.snapshot_id = s.snapshot_id
 AND o.id = s.id
WHERE s.snapshot_id = :snapshotId
  AND (
       s.source_version IS DISTINCT FROM o.source_version
       OR s.payload IS DISTINCT FROM o.payload
  );
~~~

Also expect **0 rows** when outputs must mirror the snapshot. When valid filters or transformations apply, compare against expected outputs per business rules rather than raw records.

**Key reconciliation alone does not catch all duplicate side effects.** If one record triggers two emails or two debits, `batch_order_result` may still show only one row. Pair with ledgers, event audits, or transactional outboxes as required.

## 19. Runbook When Boundary Records Are Missing

When a job reports `COMPLETED` yet source and target diverge near `startId`/`endExclusive`, never blindly patch the SQL and re-run unconditionally.

1. **Contain**: gather `snapshotId`, `JobInstance`/`JobExecution`, partition names, and missing business keys.
2. **Preserve evidence**: keep the manifest, `StepExecution` metadata, query plans/safe logs, and snapshot version.
3. **Inspect saved bounds**: does each partition follow `[start,end)`? Are there 100/101 off-by-ones, inclusive/exclusive flips, overflows, or timestamp precision bugs?
4. **Inspect actual worker predicates**: did application SQL run `< endExclusive` or `<= endExclusive`? Did a driver/parser alter timestamp types?
5. **Inspect source timing**: did the record belong to the `READY` snapshot, or was it inserted/committed post-capture?
6. **Inspect checkpoints**: did partition ranges shift on restart, did `ItemStream` use a stable sort, or did writer commits and checkpoints split across transactions?
7. **Check overlaps and concurrency**: did two workers write the same business key, or did a zombie worker keep running?
8. **Reconcile source to target**: export exact missing, extra, and version-mismatched keys—never just compare `readCount`.
9. **Plan remediation**: can you run a **targeted backfill** for missing keys with an idempotent writer, or must you reprocess a fresh snapshot?
10. **Never delete `BATCH_*` metadata** to "reset" a job; follow valid restart runbooks and account for already-committed chunks.
11. **Add a regression test** pinning the exact failing boundary, snapshot fixture, timezone, and serializer/version.
12. **Monitor post-fix**: missing/duplicate business-invariant metrics stay at zero, and non-DB side effects did not duplicate.

Diagnostic query around a boundary on synthetic/test data:

~~~sql
SELECT id, payload
FROM batch_order_snapshot
WHERE snapshot_id = :snapshotId
  AND id IN (:boundaryMinusOne, :boundaryId, :boundaryPlusOne)
ORDER BY id;
~~~

With PostgreSQL and `NamedParameterJdbcTemplate`, expand `IN` list parameters properly; with raw JDBC, bind the exact number of `?` placeholders.

## 20. Scenario Exercise

A system runs Spring Batch remote partitioning for a snapshot containing IDs:

~~~text
1, 2, 7, 9, 100, 101, 102, 199, 200, 201, 300, 301
~~~

The manager plans three partitions:

~~~text
partition0000: [1, 101)
partition0001: [101, 201)
partition0002: [201, 302)
~~~

Workers read using:

~~~sql
SELECT id
FROM batch_order_snapshot
WHERE snapshot_id = :snapshotId
  AND id >= :startInclusive
  AND id < :endExclusive
ORDER BY id;
~~~

In a buggy release, a developer changes the predicate to `id <= :endExclusive`, and later edits `partition0001` to `[102,202)` during a restart without creating a new `JobInstance`.

**Questions:**

1. With the correct predicate, which IDs does each partition receive?
2. If `< endExclusive` changes to `<= endExclusive`, which IDs can be processed twice?
3. If `partition0001` alone shifts from `[101,201)` to `[102,202)`, which IDs are missed or duplicated?
4. Why won't setting `chunkSize=1` fix this bug?
5. If the source receives updates after `MAX(id)=301` was recorded, does the max-ID bound guarantee consistent payloads?
6. If workers write via `INSERT ... ON CONFLICT DO NOTHING`, does that automatically fix missing boundary records?
7. When timestamps tie across many events at `2026-11-25T00:00:00Z`, what goes wrong with keyset pagination using only `event_at > lastEventAt`?
8. If a snapshot contains `Long.MAX_VALUE`, does `endExclusive = maxId + 1` still work?
9. Name at least three tests to run before scaling from 3 to 12 workers.

### Suggested Answers

- **(1)** P0: `1,2,7,9,100`. P1: `101,102,199,200`. P2: `201,300,301`.
- **(2)** ID `101` falls in both P0 and P1; ID `201` falls in both P1 and P2 if present. The wrong predicate causes duplicates.
- **(3)** ID `101` leaves `partition0001` and isn't in P0, so it is **missed**. Even though other ranges stayed fixed, `[102,202)` also overlaps `[201,302)` at ID `201`.
- **(4)** Chunk size only alters transaction/checkpoint granularity, not assignment predicates.
- **(5)** No. An ID ceiling never freezes versions or content; older rows can still be updated or deleted.
- **(6)** No. `UPSERT/DO NOTHING` prevents duplicate **writes**, yet never recovers records that were never read.
- **(7)** Events sharing that timestamp are skipped when checkpoints store only the timestamp; use a unique tiebreaker like `(event_at,event_id)`.
- **(8)** No. `long` overflows; design a different upper-bound representation or wider type.
- **(9)** Coverage/disjointness SQL checks, boundary fixtures, snapshot stability, crash/restart tests, duplicate-reply handling, and business-key reconciliation.

## Pre-Production Checklist

- [ ] Contract documents `[startInclusive,endExclusive)` consistently across manager, SQL, workers, and tests.
- [ ] Checked **outer start/end bounds, adjacency**, and **counts**—not just one of the three.
- [ ] Tested records at the start, end, and exact partition boundaries.
- [ ] Explicit policies exist for sparse IDs, negatives, max bounds, empty domains, NULLs, and timestamp precision/collation.
- [ ] Snapshot/manifest is immutable and identifying `snapshotId` stays fixed per `JobInstance`.
- [ ] Partition names and boundaries never mutate during restarts or worker-count scaling.
- [ ] `@StepScope` reader binds `StepExecutionContext` properly and uses `>= start AND < end`.
- [ ] Paging/`ItemStream` checkpoints use a unique sort key and persist state per valid commit.
- [ ] Writer enforces business-key idempotency; external side effects use ledgers/outboxes where required.
- [ ] Remote workers access the exact snapshot/version and enforce the same boundary contract as the manager.
- [ ] Tested crashes right before/after commit, metadata readback, and source-to-target reconciliation.
- [ ] Monitored useful throughput, DB locks, JDBC pools, partition skew, and missing/duplicate key counts.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, `Partitioner`, worker `StepExecution`, and local/remote scaling.
- [Spring Batch 5.2 – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): Spring Batch 5.x partitioning APIs and configuration.
- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `StepExecution`, `ExecutionContext`, and restart semantics.
- [Spring Batch Reference – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): `ItemStream`, `JdbcCursorItemReader`, and checkpoints.
- [Spring Batch Reference – Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and worker context binding.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote partitioning and messaging dispatch.
- [PostgreSQL – Comparison Functions and Operators](https://www.postgresql.org/docs/current/functions-comparison.html): range predicates and `BETWEEN`.
- [PostgreSQL – Row and Array Comparisons](https://www.postgresql.org/docs/current/functions-comparisons.html): tuple/row-value comparisons.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): source read consistency.
- [Java SE 17 – Math](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html): `addExact`, `subtractExact`, and `floorMod`.
- [Java SE 17 – java.time](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/package-summary.html): `Instant`, `ZoneId`, and business day boundaries.

## Key Takeaway

**Avoiding missing boundary records means guaranteeing every record in a valid snapshot belongs to exactly one partition, is read under one shared convention, and recovers cleanly after failure.** Use **`[startInclusive,endExclusive)`**, verify outer bounds and range contiguity, test records sitting right on boundaries, and use unique sort keys for paging and checkpoints. For timestamps, never subtract a millisecond to fake end-of-day; for IDs, never add 1 where overflow is possible; for mutable data, never mistake `MAX(id)` for a full snapshot. Most importantly, **keep snapshots, partition names, and boundaries immutable on restart** so idempotent writers handle replays and business-key reconciliation proves zero gaps or duplicates. Scaling concurrency only matters when results remain exact at every boundary.
