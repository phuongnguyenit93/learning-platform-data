# Anti-pattern: Overlapping Partitions in Spring Batch

## 1. Problem: Multiple Workers Receive the Same Data Slice

**Overlapping partitions** happen when two or more partitions are assigned at least one identical record, file, or unit of work within the same processing scope. Each worker may execute its own logic properly, yet the overall job produces wrong results because **the data assignment rule** is broken.

In Spring Batch, this issue commonly surfaces when scaling out with `PartitionStep`, `TaskExecutorPartitionHandler`, or remote partitioning. A `Partitioner` produces `ExecutionContext` instances describing each worker's data slice. The framework manages partition names, execution state, transactions, and restarts, but **it does not automatically verify that the data ranges in those contexts are disjoint**.

This is a notable anti-pattern in the `SPRING_BATCH_SCALING_OPERATIONS` module: when scaling large-data workloads with multi-threaded steps, parallel steps, partitioning, or distributed processing, the accuracy of data boundaries is just as important as throughput. Increasing thread counts without verifying partition independence can make the system run faster while creating duplicates, lock contention, inaccurate aggregations, and restart failures.

After this lesson, you will be able to:

- Identify overlap patterns across IDs, time windows, files, offsets, and query predicates.
- State and verify the two invariants: **disjointness** and **full coverage**.
- Implement a `Partitioner` that splits key ranges using the **half-open interval** convention `[startInclusive, endExclusive)`.
- Detect overlaps before execution; reconcile results after execution; assess impacts on transactions, retries, restarts, and resources.
- Distinguish partitioning bugs from intentionally processing the same record multiple times across distinct business stages.

> **Version note:** code examples use **Spring Batch 5.x** APIs, Java 17+, and standard SQL. Spring Batch 6.x introduces package changes; check the documentation for your target version if applying on 6.x.

## 2. Symptoms and Severity

Suppose the `orders` table has IDs from `1` to `10_000`. We want four workers to process four non-overlapping ranges. A flawed split:

| Partition | Filter Condition | Matching IDs Possible |
| --- | --- | ---: |
| `partition0` | `id >= 1 AND id <= 2500` | 2,500 |
| `partition1` | `id >= 2500 AND id <= 5000` | 2,501 |
| `partition2` | `id >= 5000 AND id <= 7500` | 2,501 |
| `partition3` | `id >= 7500 AND id <= 10000` | 2,501 |

IDs `2500`, `5000`, and `7500` belong to **two partitions**. If every ID exists once, total reads are `10,003` instead of `10,000`. This is an **off-by-one** bug caused by including both endpoints in the range.

```text
ID:           1          2500         5000         7500        10000
partition0:   [-------------]
partition1:                 [-------------]
partition2:                               [-------------]
partition3:                                             [-------------]
                           ^             ^             ^
                     IDs read twice at boundaries
```

Depending on the business logic, the damage varies:

| Processing Type | Consequence When One Record Has Two Owners |
| --- | --- |
| `INSERT` into a table with a unique key | One worker may fail with a duplicate key error |
| `INSERT` into a table without a unique constraint | Duplicate records written, potentially undetected right away |
| `UPDATE amount = amount + x` | Amounts or counters added twice, corrupting results |
| `UPDATE status = 'DONE'` | Final state looks normal, but redundant reads/writes cause lock contention |
| Sending emails, calling APIs, emitting events | Duplicate side effects; DB transactions do not roll back external systems |
| Two workers writing to the same output file | Interleaved writes, corrupted order, or corrupted contents |
| Aggregating counts/revenue | Double-counting duplicate rows, inaccurate reports |

**An idempotent operation can mask the bug**: `UPDATE status = 'DONE'` or an upsert can leave the target in the right final state, yet two workers still contend for resources and duplicate work. Therefore, you cannot inspect only the final target table state to conclude partitions do not overlap.

## 3. Two Design Invariants: Disjointness and Coverage

Let `D` be the set of data units *scheduled to be processed exactly once*, and `P₀, P₁, ..., Pₙ₋₁` be the sets assigned to the partitions.

**Disjointness:**

\[
P_i \cap P_j = \varnothing \quad \text{for all } i \ne j
\]

**Full coverage:**

\[
\bigcup_{i=0}^{n-1} P_i = D
\]

Both conditions are necessary. Disjointness without full coverage causes **omissions**; full coverage with overlaps causes **duplicate processing**. For ID ranges sorted in ascending order, a simple check is:

1. The first range starts at the expected lower bound.
2. Each range satisfies `startInclusive < endExclusive`.
3. The `endExclusive` of each range **equals** the `startInclusive` of the next range.
4. The final `endExclusive` equals the expected upper bound.

Prefer the **half-open interval** representation: `[startInclusive, endExclusive)`. Example of four valid ranges:

| Partition | ID Range | Corresponding SQL |
| --- | --- | --- |
| `partition0` | `[1, 2501)` | `id >= 1 AND id < 2501` |
| `partition1` | `[2501, 5001)` | `id >= 2501 AND id < 5001` |
| `partition2` | `[5001, 7501)` | `id >= 5001 AND id < 7501` |
| `partition3` | `[7501, 10001)` | `id >= 7501 AND id < 10001` |

```mermaid
flowchart TD
    A["Domain D: [1, 10001)"] --> B["Partitioner creates contiguous ranges"]
    B --> P0["P0: [1, 2501)"]
    B --> P1["P1: [2501, 5001)"]
    B --> P2["P2: [5001, 7501)"]
    B --> P3["P3: [7501, 10001)"]
    P0 --> W["Worker step"]
    P1 --> W
    P2 --> W
    P3 --> W
    W --> R["Write results, track StepExecution"]
```

The rule `a <= id < b` makes `b` belong to **the next range**, not the previous one. For integer IDs, this reduces the chance of accidentally writing `<=` at boundaries. Note that `[1, 2501)` includes ID `2500`; `2501` begins the second range.

> These two invariants verify **the data assignment plan**, not that the underlying dataset remains immutable while the job runs. For instance, if each worker queries a different snapshot while rows are being inserted, updated, or deleted, disjoint ranges can still yield incomplete results relative to a single point in time.

## 4. Common Causes of Overlap

### 4.1. Boundary Bugs: `BETWEEN` and `<=` Predicates

`BETWEEN x AND y` in SQL includes **both endpoints**. The snippet below overlaps at ID `2500`:

```sql
-- Partition A
SELECT * FROM orders WHERE id BETWEEN 1 AND 2500;

-- Partition B: WRONG because it also selects id = 2500
SELECT * FROM orders WHERE id BETWEEN 2500 AND 5000;
```

Pick one consistent convention. With an exclusive upper bound, pass two parameters and use **the exact same predicate** across all workers:

```sql
SELECT id, amount
FROM orders
WHERE id >= :startInclusive
  AND id < :endExclusive
ORDER BY id;
```

Do not mix half-open and closed conventions between the partitioner, reader, and write predicates. Changing the upper bound from `<=` to `<` in one place while forgetting to update another creates **gaps**.

### 4.2. `OFFSET/LIMIT` Paging Over a Mutating Dataset

One worker reads `OFFSET 0 LIMIT 1000`, another reads `OFFSET 1000 LIMIT 1000`. Without a deterministic `ORDER BY`, or if rows are inserted/deleted/updated causing order or result membership to shift between queries, pages can overlap or skip records.

For example: worker A reads the first page ordered by `created_at`, then a new record is inserted at the start of the list. Worker B queries offset 1000 and picks up the row that was previously at the tail of page A. For large jobs, prefer partitioning by an **immutable key/ID**, or use keyset/cursor pagination with a watermark and a consistent view of data. `ORDER BY` alone does not guarantee stable pages if data changes concurrently.

### 4.3. Each Worker Recomputing `MIN/MAX` or Polling `status = 'NEW'`

Suppose every worker independently runs `SELECT MIN(id), MAX(id) FROM orders WHERE status='NEW'` and derives its own range. As workers update `status` or new data arrives, they can observe **different snapshots**, causing overlaps/gaps or shifting the target set mid-run.

Distinguish two patterns:

- **Static ID partitioning:** lock in the lower bound, upper bound, and watermark **once** at job start and pass them via `ExecutionContext`; if a consistent snapshot is needed, use an appropriate database mechanism or a materialized ID table.
- **Dynamic work queue:** workers querying `status='NEW'` need an **atomic claim** mechanism such as conditional updates or row locks (if the DB supports it, `FOR UPDATE SKIP LOCKED` inside an appropriate transaction). That is a queue-pull architecture and should not be treated as static ID-range partitioning.

Locking `MIN/MAX` only fixes the *key bounds*; it does not create a consistent snapshot if records inside the range mutate while the job runs.

### 4.4. Duplicate Files, Sources, or Logical Keys

In file partitioning, if two partitions point to the same file, or two distinct paths are actually aliases/symlinks to the same resource, both can process the same content. Even if separate files exist, if they share the same business keys, **partitioning by file still does not guarantee unique logical records**.

Before execution, reconcile canonical URIs, file versions/checksums, business keys, manifests, and deduplication rules. Do not infer from file names alone that file contents are disjoint.

### 4.5. Overlaps from Time Windows or Hash Partitioning

For time windows, `timestamp <= T` and `timestamp >= T` both include instant `T`. Use `[from, to)` with a consistent timezone and data type. Be especially careful with local time conversions, DST, microsecond/millisecond precision, and end-of-day boundaries; avoid fabricating cutoffs like `23:59:59.999` because column precision may differ from expectations.

For hash partitioning, each record must map to exactly one bucket through a stable rule, such as `Math.floorMod(stableHash(id), partitionCount)`. All workers must share the exact same hash function version and `partitionCount`; never change the bucket count mid-restart. Also check for collisions on the business key if that is the uniqueness unit.

## 5. What Spring Batch Manages vs. What It Does Not

The `Partitioner.partition(int gridSize)` API returns `Map<String, ExecutionContext>`; each map key is a **unique partition name**, and each value holds a worker's input parameters. `gridSize` is a sizing hint, not a guarantee that data is evenly split or that ranges are valid.

```java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
```

For example, if `partition0` and `partition1` have distinct names yet carry identical `startInclusive=1`, `endExclusive=2501`, **Spring Batch still cannot infer this is a business error**. The framework accepts both contexts as valid tasks. A `COMPLETED` status only indicates a `StepExecution` finished according to the worker's logic—it does not prove workers divided the data properly.

`StepExecutionSplitter` provides mechanisms to recover partitions that need to be re-run; however, correct restarts still require a **stable mapping from partition name → data slice** across runs. Changing `gridSize`, changing the hash function, adding files, or recomputing the ID range from a changing source can make assignments incompatible with prior metadata.

Therefore, treat the partitioning algorithm as part of your **data contract**: tested, versioned, with logged boundaries, and reconcilable against input data.

## 6. How to Write a Non-Overlapping `Partitioner`

Suppose the ID range `[1, 10001)` has been locked in and needs to be split according to `gridSize`. Each partition receives a non-empty range, ranges are contiguous, and workers read using the exact two bounds passed to them. The following Java code illustrates a standalone `Partitioner` for **Spring Batch 5.x**:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class SafeIdRangePartitioner implements Partitioner {
    private final long startInclusive;
    private final long endExclusive;

    public SafeIdRangePartitioner(long startInclusive, long endExclusive) {
        if (endExclusive <= startInclusive) {
            throw new IllegalArgumentException("Expected a non-empty ID range");
        }
        // Fail fast if subtraction overflows long range.
        Math.subtractExact(endExclusive, startInclusive);
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = endExclusive - startInclusive;
        int count = (int) Math.min(total, (long) gridSize);
        long base = total / count;
        long remainder = total % count;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long cursor = startInclusive;

        for (int i = 0; i < count; i++) {
            // Early partitions may receive 1 extra ID.
            long size = base + (i < remainder ? 1L : 0L);
            long next = Math.addExact(cursor, size);

            ExecutionContext ctx = new ExecutionContext();
            ctx.putLong("startInclusive", cursor);
            ctx.putLong("endExclusive", next);
            result.put("partition" + i, ctx);

            cursor = next; // Next start = previous endExclusive.
        }

        if (cursor != endExclusive) {
            throw new IllegalStateException("Partition coverage mismatch");
        }
        return result;
    }
}
```

Usage example:

```java
@Bean
public Partitioner orderPartitioner() {
    // Key domain locked in and preserved across restarts.
    return new SafeIdRangePartitioner(1L, 10_001L);
}
```

This snippet intentionally assumes a non-empty ID range. For an empty range, the system needs an explicit policy: skip the step and record no data rather than dividing by zero or creating dummy partitions. Huge ranges whose difference exceeds `long` precision also require a different strategy; the constructor above fails fast.

Properties of this algorithm:

- `count = min(gridSize, total)` ensures no zero-length ranges are created when there are fewer IDs than threads.
- `base` and `remainder` distribute IDs with at most a 1-ID difference across partitions.
- `cursor` always equals the previous partition's `endExclusive`, preventing numeric overlaps or gaps.
- Using `LinkedHashMap` gives deterministic iteration order; **order stability alone is not enough for restarts** if the key range or partition count changes.

### 6.1. Workers Must Enforce the Exact Passed Boundaries

If the partitioner creates half-open ranges, the reader must also use `>=` and `<`. Example of a JDBC reader using `@StepScope` so each `StepExecution` receives its own parameters:

```java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcCursorItemReader<Long> orderIdsReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['startInclusive']}") Long start,
        @Value("#{stepExecutionContext['endExclusive']}") Long end) {

    return new JdbcCursorItemReaderBuilder<Long>()
            .name("orderIdsReader")
            .dataSource(dataSource)
            .sql("SELECT id FROM orders " +
                 "WHERE id >= ? AND id < ? ORDER BY id")
            .preparedStatementSetter(ps -> {
                ps.setLong(1, start);
                ps.setLong(2, end);
            })
            .rowMapper((rs, rowNum) -> rs.getLong("id"))
            .saveState(true)
            .build();
}
```

This is a reader configuration example, not a full job. You must wire this reader into a worker `Step` with an appropriate processor/writer and transaction manager, then attach that worker to a manager `PartitionStep`. Do not mark the `Step` bean itself as `@StepScope`; only stateful or late-bound components need the appropriate scope.

If the real SQL also filters by `status = 'NEW'`, `tenant_id`, or `event_time`, verify that every worker receives **the exact same filter policy** and a consistently pinned dataset. `@StepScope` solves per-execution parameter binding; it **does not prove that ranges are disjoint**.

## 7. Detecting Overlaps Before Running the Job

### 7.1. Validating Ranges Immediately After Creation

For ranges expressed as `[startInclusive, endExclusive)`, two ranges `A` and `B` overlap when:

\[
A.start < B.end \quad \land \quad B.start < A.end
\]

Validate all partition pairs before letting the executor start. If any pair violates this, **fail fast** and dispatch no work to workers. With thousands of partitions, sort by `start` and check adjacent ranges to avoid pairwise comparisons.

Pseudo-code:

```text
sort(partitions, by=startInclusive)
assert first.startInclusive == expectedStart
cursor = expectedStart
for each partition:
    assert partition.startInclusive == cursor
    assert partition.startInclusive < partition.endExclusive
    cursor = partition.endExclusive
assert cursor == expectedEndExclusive
```

Checking `start == cursor` simultaneously catches both **overlaps** (`start` too small) and **gaps** (`start` too large). This is stronger than merely asserting the partition count equals `gridSize`.

### 7.2. Validating From a Range Manifest Table

If the partition plan is persisted in a staging/manifest table such as `planned_partition(run_id, partition_name, start_id, end_exclusive)`, you can run reconciliation queries **before** launching workers:

```sql
-- Return overlapping range pairs for the same run_id.
SELECT a.partition_name AS partition_a,
       b.partition_name AS partition_b
FROM planned_partition a
JOIN planned_partition b
  ON a.run_id = b.run_id
 AND a.partition_name < b.partition_name
 AND a.start_id < b.end_exclusive
 AND b.start_id < a.end_exclusive
WHERE a.run_id = :runId;
```

The expected result is **0 rows**. On the ordered table, next check for gaps:

```sql
SELECT partition_name, start_id, end_exclusive,
       LAG(end_exclusive) OVER (
           ORDER BY start_id, end_exclusive
       ) AS previous_end
FROM planned_partition
WHERE run_id = :runId
ORDER BY start_id, end_exclusive;
```

Verify in the application: every range satisfies `start_id < end_exclusive`; each subsequent row's `start_id` equals `previous_end`; and the first and last bounds match the target domain. For file or hash partitioning, replace numeric range checks with uniqueness checks on **resource identity** or the **owner(record)** mapping.

### 7.3. Required Test Cases

An algorithm test suite should include:

| Input Domain | `gridSize` | Expected Behavior |
| --- | ---: | --- |
| `[1, 10001)` | 4 | Four ranges covering all 10,000 IDs, disjoint |
| `[1, 11)` | 3 | Three ranges sized 4, 3, 3 or equivalent valid distribution |
| `[1, 4)` | 8 | Three ranges, each containing one ID |
| `[-5, 5)` | 4 | Handles negative IDs and the 0 boundary |
| `[10, 11)` | 1 | A single range |
| Empty domain | Any | Rejected or handled explicitly per policy |
| `gridSize <= 0` | 0/negative | Raises invalid input error |

Tests must assert **the actual set of assigned IDs**, not just partition count and summed lengths. The sum of range lengths can equal the domain size even when one segment is processed twice and another is skipped, so you must test both overlap and coverage.

## 8. Post-Run Observability and Reconciliation

In Spring Batch, a `JobExecution` has `StepExecution` entries for the manager and each worker such as `workerStep:partition0`, `workerStep:partition1`. You can query metadata:

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

Metadata shows what executed and how many items each worker read/wrote, but **contains no proof of per-record ownership**. Unexpectedly high `READ_COUNT` or `WRITE_COUNT` is a signal to investigate; matching expected totals does not prove there was no overlap if duplication in one range was offset by missed items in another.

In verification environments, you can write a dedicated audit log `run_id, source_id, partition_name` (recording each processing event) to detect keys with multiple owners:

```sql
SELECT source_id,
       COUNT(DISTINCT partition_name) AS owner_count
FROM processing_audit
WHERE run_id = :runId
GROUP BY source_id
HAVING COUNT(DISTINCT partition_name) > 1;
```

Audit tracking must align with the agreed **transaction and processing semantics**; retrying a rolled-back chunk can re-read items without necessarily committing duplicates. If you want to detect every attempt, log attempts separately with `StepExecutionId`/`partitionName` and distinguish attempts from commits. Avoid logging sensitive record fields.

Also monitor: unique input record count, unique target record count, duplicate staging counts, per-partition duration, deadlock/lock wait counts, retries/skips, and per-worker throughput. If scaling concurrency increases lock contention or duplicates, inspect the partitioning algorithm before increasing the thread pool.

## 9. Impact on Retries, Restarts, and Consistency

### 9.1. Restarts Do Not Fix Broken Partitions

If `partition0` and `partition1` originally overlapped, restarting will not eliminate the overlapping boundary. Partitions that already completed normally do not re-run on the same `JobInstance` during a restart, but records processed twice in the prior run may already have been written to the DB or triggered external side effects.

Do not arbitrarily modify range-splitting logic and restart within the same `JobInstance` without assessing existing metadata. Once you change `gridSize`, the splitting algorithm, watermark, partition names, or input set, you must decide how to handle already `COMPLETED` partitions and previously written data. You may need a corrective/reconciliation job or a new `JobInstance` with normalized inputs.

### 9.2. Transactions Do Not Guarantee Job-Wide Exactly-Once Semantics

Each worker/chunk has its own transaction scope. Two partitions reading the same record can lead to:

- **Lock contention:** both update the same row, increasing wait times or deadlocks.
- **Lost update / double update:** exact behavior depends on isolation level, SQL, and commit ordering; non-idempotent increments can be applied twice.
- **Duplicate side effects:** API calls or messages outside the transaction are not automatically deduplicated by Spring Batch metadata.
- **Mismatched metrics:** workers reading at different snapshots cause aggregate results to skew.

DB unique constraints, upserts, idempotency keys, outboxes, and retry/skip policies are **defense-in-depth layers**. They do not replace fixing the partitioning algorithm. A successful upsert proves the target reached a valid state—not that the source was processed by only one worker.

### 9.3. Restart Plans Must Preserve Data Identity

Persist boundaries and partition mappings using parameters that are **immutable for a given run**: e.g., `batchId`, snapshot watermark, partitioning algorithm version, key domain, order, and partition names. With remote partitioning, transmit the exact pinned contexts to workers; never let individual nodes scan the source and recompute boundaries on their own.

When inputs can mutate, consider a fixed snapshot/manifest, run-keyed staging, or atomic claiming. The choice depends on consistency goals, storage cost, and real restart requirements.

## 10. Remediation Workflow in a Live System

**Step 1 — Define the ownership unit.** Is it a record ID, a `(tenantId, orderId)` pair, a file/version, a time window, or a message? Express it as a unique key sufficient to identify work that must run exactly once.

**Step 2 — Capture the active partition plan.** Pull worker names, filter bounds, SQL, job parameters, partition counts, and input snapshot/version from logs or manifests. If needed, persist a dedicated plan table for reconciliation.

**Step 3 — Check for overlaps and gaps.** For numeric ranges, apply the checks in Section 7. For files, compare canonical URIs and content identities; for hashes, verify `owner(record)` is a deterministic single-valued function under the same config version.

**Step 4 — Fix at the partition generator.** Enforce half-open intervals, a single snapshot point, and fixed bounds; pass identical limits into `ExecutionContext`. Do not merely slap `DISTINCT` or upsert onto the writer, as that masks coordination bugs and still wastes resources.

**Step 5 — Add fail-fast validation.** Verify ranges or owner assignments **before** dispatching work to the executor. If static ownership cannot be determined, use dynamic claiming with clear transactions/locking.

**Step 6 — Verify data and restarts.** Run on a small dataset containing exact boundary values, compare output against a sequential baseline, check owner audits and interruption failures. Test restarting with identical inputs, then test with mutated inputs to confirm protective checks catch the drift.

**Step 7 — Measure performance after data is right.** Scale `gridSize` and pools based on actual connections, CPU, network, and disk; watch contention. Even item distribution across partitions matters less than **correct ownership, restartability, and overall throughput**.

## 11. Pre-Production Self-Check Checklist

- [ ] The data unit requiring exactly-once processing has an explicit key/identity.
- [ ] All partitions belong to the same pinned domain/snapshot or manifest.
- [ ] Ranges follow the same `[startInclusive, endExclusive)` convention.
- [ ] Reader predicates match the boundaries generated by `Partitioner`.
- [ ] **No overlaps** and **no gaps** are verified before execution.
- [ ] Partition names, ID domains, and file/bucket assignments remain stable across restarts.
- [ ] Stateful components are isolated via `@StepScope` where needed.
- [ ] Writers enforce data constraints and appropriate idempotency/reconciliation policies.
- [ ] Unique item reconciliation and duplicate-detection audits are in place.
- [ ] Tested with boundary values, mutating data, worker failures, and restarts.

## 12. Conclusion

Partitioning enables effective parallel execution when **every data unit has exactly one owner within a processing plan**. Spring Batch manages `StepExecution` instances and coordinates execution/restarts, while defining accurate boundaries rests on `Partitioner`, reader queries, and the application's data contract. For numeric ranges, the `[startInclusive, endExclusive)` convention plus overlap/coverage validation is a reliable starting point. For files, time windows, hashes, or dynamic sources, define equivalent identities and snapshots/claims.

Fix overlaps before adding more workers: higher throughput has no value if data is duplicated, skipped, or hard to recover after failure.

### Official References

- [Spring Batch Reference — Scaling and Parallel Processing (Partitioning)](https://docs.spring.io/spring-batch/reference/scalability.html).
- [Spring Batch 5.2 API — Partitioner](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/partition/support/Partitioner.html).
- [Spring Batch 5.2 API — StepExecutionSplitter](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/partition/StepExecutionSplitter.html).
- [Spring Batch 5.2 Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html).
- [Spring Batch 5.2 API — JdbcCursorItemReaderBuilder](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/item/database/builder/JdbcCursorItemReaderBuilder.html).
