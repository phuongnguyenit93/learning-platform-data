# Checking Data Partitionability Before Scaling Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Determine whether a workload can be split into independent processing units before choosing a multi-threaded step, parallel steps, partitioning, or distributed processing.
- Define and verify the invariants of **completeness**, **disjointness**, **repeatability**, and **write safety**.
- Choose an appropriate partition key (ID range, time window, tenant, hash, file) based on data distribution, query patterns, and business rules.
- Estimate load skew, split/merge overhead, DB/API limits, and partition balance.
- Design tests, checkpoints, retries, and restarts before increasing concurrency on large data workloads.

## 1. Why Check Data Partitionability?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to scale Spring Batch for large datasets using multithreading within a step, parallel flows, partitioning, and distributed worker models. However, **more threads do not automatically make a problem parallelizable**.

For example, a nightly job must read 12 million orders, normalize data, and write results to a target table. The job currently takes 4 hours, while the processing window is only 90 minutes. The operations team wants to run 8 workers. The first question is not "what should `gridSize` be?", but rather:

> Can we define 8 units of work such that every record is processed in the right scope, workers do not depend on each other's execution order, and failures or restarts never omit or duplicate results?

Without proving these properties, adding workers may simply increase connection counts, transactions, deadlocks, and recovery cost.

### Data Splitting vs. Step Splitting

| Approach | Unit of Parallelism | What Must Be Verified |
| --- | --- | --- |
| **Multi-threaded step** | Tasks/chunks/processors within a single step, depending on the Spring Batch version | Are the reader, processor, writer, and shared state safe under concurrent access? |
| **Parallel steps** | Relatively independent flows/steps | Are there business dependencies between flows? When must they join? |
| **Partitioning** | Multiple `StepExecution` instances of the same worker step; each partition has its own `ExecutionContext` | Can the data be split into independent, complete, and recoverable ranges? |
| **Remote partitioning** | Partitions dispatched to workers on other JVMs/machines | Beyond partitionability, requires transporting partition metadata and handling timeouts, retries, and worker crashes |
| **Remote chunking** | Manager reads, workers process/write dispatched chunks | Does not solve splitting the read domain itself; requires delivery guarantees and duplicate-write protection |

In this lesson, "data partitionability" mainly refers to **partitioning capability** at the read/processing boundary. Other forms of parallelism are still considered to select the right architecture.

## 2. Four Invariants of a Valid Data Split

Let the dataset to process at a **well-defined data point** be `D`. We plan to create partitions `P₁, P₂, …, Pₙ`.

### 2.1. Completeness

Every record within the business scope must belong to at least one partition:

~~~text
D = P1 ∪ P2 ∪ ... ∪ Pn
~~~

A record whose ID lies on a boundary, belongs to a low-volume tenant, or arrives near the end of a time interval must not be missed. If the data source mutates while being read, you must explicitly specify which snapshot or window defines "`D`"; otherwise, "completeness" is no longer fixed.

### 2.2. Disjointness

No record may be assigned to two different partitions:

~~~text
Pi ∩ Pj = ∅ when i ≠ j
~~~

This is an invariant of **input work assignment**. Even if the writer uses `UPSERT` to prevent duplicate rows in the target table, overlap can still cause two workers to compute duplicate work, call external APIs twice, increase locking, and create order-dependent outcomes.

For integer ranges, the easiest convention to verify is **inclusive start, exclusive end**:

~~~sql
WHERE id >= :startId
  AND id <  :endExclusive
~~~

The two ranges `[1, 250001)` and `[250001, 500001)` are contiguous without overlapping on ID `250001`.

### 2.3. Repeatability on Restart

A named partition, such as `partition002`, must point to the exact same work scope when the job restarts. This requires:

- Stable partition names and keys in `ExecutionContext`.
- Boundaries or split rules persisted and reconstructed consistently for the **same `JobInstance`**.
- Input dataset frozen via a snapshot, watermark, staging table, or suitable immutability rule.
- Deterministic read ordering for checkpoints: `ORDER BY` on a unique/stable key, never relying on arbitrary DB order.

If the first run computes `MIN(id)=1`, `MAX(id)=1,000,000`, and a restart recomputes boundaries from a table that now has 200,000 new records, the same partition name may receive a different range. Old checkpoints will then point to the wrong position.

### 2.4. Independence of Processing and Side Effects

Splitting inputs into disjoint subsets is **not enough** to make workers truly independent.

For example, each worker sums the total amount of a separate group of orders, yet all workers update the same `daily_total` field by "reading the old value, adding to it, and writing it back." The ID sets do not overlap, yet writes can still cause **lost updates**.

To be safe, verify that:

- Processors do not depend on unfinished results from other partitions.
- Writers enforce appropriate lock constraints, transactions, and upsert/merge strategies.
- There is no shared mutable state causing races (caches, accumulators, reader cursors, file handles).
- Out-of-transaction side effects (HTTP, email, messaging) carry idempotency/deduplication keys if retries can occur.
- Any global aggregation step runs only after required partitions finish with valid results.

**These four invariants are correctness gates.** High performance is considered only after all business-relevant invariants are proven.

## 3. Gathering Data Before Choosing a Partition Key

You cannot choose a split strategy from total record count alone. Collect the information below from actual data and the pipeline.

| Check Question | Good Signal Example | Signal Requiring Action |
| --- | --- | --- |
| Is there a stable, unique identifier key? | `BIGINT PRIMARY KEY`, unique composite key | No key, duplicate records, or mutable key |
| Can queries filter efficiently by data range? | Queries use an index on `id`/`tenant_id`/timestamp | Each worker scans the full table; adding workers multiplies full scans |
| Does the data stay static during a run? | Staging snapshot keyed by `runKey` | Inserts/updates/deletes shift offsets/cursors |
| Is volume distributed evenly? | Ranges have similar read counts/durations | One tenant holds 70% of data while other partitions are nearly empty |
| Must multiple related records be processed together? | Each order is processed independently | Must aggregate per customer across all transactions of that customer |
| Can outputs be written independently? | Upsert keyed by each record's unique key | Multiple workers update the same summary row |
| Are there external limits? | DB and APIs have spare throughput/connections | API rate limits, DB locks, small pool, saturated disk |
| Are restart semantics properly supported? | Stable data point + context + checkpoints | Splitting depends on `NOW()` or shifting source state |

### Distinguishing Record Count from Processing Cost

A partition with 1 million small image records and another partition with 1 million long video records can differ drastically in CPU, RAM, and I/O. Actual cost should be estimated via **processing duration**, bytes, query count, payload size, HTTP requests, or business weights rather than `COUNT(*)` alone.

In tables with sparse IDs, splitting **ID ranges** evenly does not equal splitting **record counts** evenly. For example, `[1, 250001)` may hold 900,000 records while `[750001, 1000001)` holds only 5,000; logically valid, yet speed is dictated by the heaviest partition.

## 4. Common Data Splitting Strategies

| Strategy | Best Suited When | Main Risks | How to Improve |
| --- | --- | --- | --- |
| **ID range**: `[start, end)` | Stable integer key, indexed, efficient range filtering | Uneven ID spacing, mutable keys, inserts during run | Use histograms/quantiles, snapshots; measure count and duration per range |
| **Time window**: `[t0, t1)` | Events with immutable timestamps, window-based business logic | Late-arriving events, timezone skew, duplicate boundary timestamps | Define watermarks, UTC, late-arrival policy |
| **Tenant/customer/group key** | Each tenant/customer is an independent compute domain | One oversized tenant (hot partition), unstable keys | Group by cost; consider sub-splitting large tenants if business rules allow |
| **Hash bucket**: `hash(key) mod N` | Relatively uniform key distribution, aligns with DB hash/partitioning | Non-deterministic hash, changing `N` reshuffles all assignments, queries skip indexes | Fix hash function/`N`, persist mapping, consider physical buckets |
| **File list** | Independent files processable per file | Skewed file sizes; files replaced mid-run | Fixed manifest with path and checksum/version; split huge files if format permits |
| **File byte range** | Seekable files with identifiable record boundaries | Splitting mid-line, multi-line records, encoding/compression | Seek actual record boundaries; never split non-splittable gzip arbitrarily |
| **Composite-key partitioning** | `(businessDate, tenantId, id)` defines the processing domain | Wrong lexicographic order, missing indexes, complex overlap | Explicit boundary conventions and composite indexes matching the key |

For **hashing**, standardize the hash function and key normalization; never use a runtime/process-dependent method expecting two workers or a restart to produce the same mapping. For negative numbers, a language's modulo operator may return negative buckets; normalize properly. Changing bucket counts alters assignments, so evaluate restart impact.

For **time ranges**, use normalized timestamps (typically UTC in storage) and avoid `BETWEEN` across adjacent partitions if both include endpoints: events right on the boundary would be processed twice.

### Cases That Cannot or Should Not Be Split Arbitrarily

- Sequential balance calculation: a later record depends on the balance computed by an earlier record **within the same account**. You can partition by account, never split an account's transactions randomly.
- Generating a globally meaningful sequential number ordered by time: requires a dedicated sequence allocator or merge step.
- A single-stream compressed file that cannot be sought by record: may only be splittable across multiple files or require a format conversion step.
- A source API exposing only one sequential cursor or a single-consumer limit: multiple workers will not read faster.
- Global aggregations: can be split into **partial aggregates** followed by a reduce/merge step, provided the combination operation is valid (e.g., sum/count are associative; medians or global ordering cannot be summed directly).

If a problem lacks independence, the answer may be **changing the algorithm** (map → reduce), splitting into dependent flows, or keeping one worker and optimizing queries/I/O.

## 5. Example: Splitting Snapshot Data by ID for Spring Batch

Suppose the source table has IDs from 1 to 1,000,000. To keep data stable across restarts, the job prepares a **staging snapshot** before invoking the manager step. Each snapshot carries an immutable `run_key`, such as `orders-2026-11-25`:

~~~sql
CREATE TABLE batch_input_snapshot (
    run_key   VARCHAR(100) NOT NULL,
    source_id BIGINT       NOT NULL,
    payload   TEXT         NOT NULL,
    PRIMARY KEY (run_key, source_id)
);

CREATE TABLE batch_output (
    run_key   VARCHAR(100) NOT NULL,
    source_id BIGINT       NOT NULL,
    payload   TEXT         NOT NULL,
    PRIMARY KEY (run_key, source_id)
);
~~~

In PostgreSQL, once the input set is decided, a preparation step can materialize the snapshot with a single `INSERT … SELECT` inside an appropriate transaction. If multiple tables require a consistent snapshot, design the right isolation level or snapshot mechanism; never assume queries across separate workers share one transaction snapshot.

Assuming staging is complete, immutable for the run duration, and contains IDs to process within `[1, 1_000_001)`, four partitions receive:

| Partition | `startId` | `endExclusive` | Read Predicate |
| --- | ---: | ---: | --- |
| `partition000` | 1 | 250001 | `source_id >= 1 AND source_id < 250001` |
| `partition001` | 250001 | 500001 | `source_id >= 250001 AND source_id < 500001` |
| `partition002` | 500001 | 750001 | `source_id >= 500001 AND source_id < 750001` |
| `partition003` | 750001 | 1000001 | `source_id >= 750001 AND source_id < 1000001` |

Contiguous ranges guarantee no **ID values in the target domain** are skipped, even when actual IDs have gaps. That alone does not guarantee an even record distribution.

### 5.1. A `Partitioner` Producing Disjoint Ranges

The Java snippet below illustrates common **Spring Batch 5.x**, Java 17 APIs. This example operates over nonnegative integer ranges fitting in `long`; boundaries are predetermined and remain stable across restarts.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class StableRangePartitioner implements Partitioner {
    private final long firstInclusive;
    private final long endExclusive;

    public StableRangePartitioner(long firstInclusive, long endExclusive) {
        if (firstInclusive < 0 || endExclusive < firstInclusive) {
            throw new IllegalArgumentException("Invalid nonnegative ID range");
        }
        this.firstInclusive = firstInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = endExclusive - firstInclusive;
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        if (total == 0) {
            return partitions; // No IDs to process.
        }

        int count = (int) Math.min(total, (long) gridSize);
        long base = total / count;
        long remainder = total % count;
        long start = firstInclusive;

        for (int i = 0; i < count; i++) {
            long width = base + (i < remainder ? 1 : 0);
            long end = start + width;

            ExecutionContext context = new ExecutionContext();
            context.putLong("startId", start);
            context.putLong("endExclusive", end);
            partitions.put(String.format("partition%03d", i), context);

            start = end;
        }

        if (start != endExclusive) {
            throw new IllegalStateException("Partition boundaries do not cover range");
        }
        return partitions;
    }
}
~~~

Important notes:

- `gridSize` is the **target slice count**, not a guarantee of that many active concurrent threads. The executor and partition handler control actual concurrency.
- `count` never exceeds the number of ID values in the range. This splits by **ID width**, not by actual record count.
- If `gridSize` can change on restart and re-partition under the same partition names, boundaries may shift. Lock the configuration/split logic per `JobInstance` or rely on persisted contexts per Spring Batch rules.
- If the source table mutates, recomputing `MIN/MAX` and re-splitting can invalidate checkpoints. Use a snapshot, manifest, or another method to freeze the read domain.

### 5.2. A `@StepScope` Reader Receiving Each Partition's Range

A cursor-based reader needs a dedicated instance and state per worker `StepExecution`. Below is a sample reader assuming `runKey` is an immutable identifying `JobParameter` for one logical run:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

record OrderRow(String runKey, long sourceId, String payload) {}

// Declared inside a Spring @Configuration class.
@Bean
@StepScope
JdbcCursorItemReader<OrderRow> snapshotReader(
        DataSource dataSource,
        @Value("#{jobParameters['runKey']}") String runKey,
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endExclusive']}") Long endExclusive) {

    if (runKey == null || startId == null || endExclusive == null
            || startId >= endExclusive) {
        throw new IllegalArgumentException("Missing partition identity/range");
    }

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("snapshotReader")
            .dataSource(dataSource)
            .sql("""
                SELECT run_key, source_id, payload
                FROM batch_input_snapshot
                WHERE run_key = ?
                  AND source_id >= ?
                  AND source_id < ?
                ORDER BY source_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, runKey);
                ps.setLong(2, startId);
                ps.setLong(3, endExclusive);
            })
            .rowMapper((rs, rowNum) -> new OrderRow(
                    rs.getString("run_key"),
                    rs.getLong("source_id"),
                    rs.getString("payload")))
            .saveState(true)
            .build();
}
~~~

`startId` and `endExclusive` come from **`StepExecutionContext`**, while `runKey` comes from `JobParameters`. A `@StepScope` bean is lazily instantiated per `StepExecution`; never share a reader with a mutable cursor across partitions. Using the concrete return type `JdbcCursorItemReader<OrderRow>` allows Spring Batch to detect `ItemStream` and manage `open/update/close` and checkpoints.

To avoid duplicate writes on retry, the target table uses `(run_key, source_id)` as its primary key. With PostgreSQL, a stateless writer can upsert each record:

~~~java
@Bean
ItemWriter<OrderRow> snapshotWriter(JdbcTemplate jdbc) {
    return chunk -> {
        for (OrderRow row : chunk) {
            jdbc.update("""
                INSERT INTO batch_output(run_key, source_id, payload)
                VALUES (?, ?, ?)
                ON CONFLICT (run_key, source_id) DO UPDATE
                SET payload = EXCLUDED.payload
                """, row.runKey(), row.sourceId(), row.payload());
        }
    };
}
~~~

The corresponding `ItemWriter`/`JdbcTemplate` imports come from `org.springframework.batch.item.ItemWriter` and `org.springframework.jdbc.core.JdbcTemplate`. This is a readable writer for illustration; for high throughput, benchmark and consider a JDBC batch writer. `UPSERT` prevents key duplicates, though it does not guarantee safety for external side effects outside the DB.

The manager step configures `.partitioner("workerStep", partitioner).step(workerStep).gridSize(4).taskExecutor(executor)`, while the worker step uses `.chunk(200, transactionManager).reader(snapshotReader).writer(snapshotWriter)`. Each partition gets its own `StepExecution` and chunk transactions. The snapshot step must **finish before** the manager runs; if a final output step is needed, place it **after the manager** in the same flow so it executes only upon successful manager completion via flow transitions.

### 5.3. Data Flow and Checkpoint Diagram

~~~mermaid
flowchart TD
    D["Source data"] --> S["Snapshot by runKey, completed before manager"]
    S --> M["Manager Step / Partitioner"]
    M --> P0["P0: [1,250001)"]
    M --> P1["P1: [250001,500001)"]
    M --> P2["P2: [500001,750001)"]
    M --> P3["P3: [750001,1000001)"]
    P0 --> W0["Worker StepExecution 0"]
    P1 --> W1["Worker StepExecution 1"]
    P2 --> W2["Worker StepExecution 2"]
    P3 --> W3["Worker StepExecution 3"]
    W0 --> T["batch_output: upsert keyed by runKey + sourceId"]
    W1 --> T
    W2 --> T
    W3 --> T
    T --> C["Reconciliation / merge after manager"]
~~~

## 6. Verifying Completeness and Disjointness with SQL

Before running in production, verify that **every source record is assigned exactly once**. In PostgreSQL, a sample check query:

~~~sql
WITH partitions(partition_name, start_id, end_exclusive) AS (
    VALUES
        ('partition000', 1::BIGINT, 250001::BIGINT),
        ('partition001', 250001::BIGINT, 500001::BIGINT),
        ('partition002', 500001::BIGINT, 750001::BIGINT),
        ('partition003', 750001::BIGINT, 1000001::BIGINT)
),
assignments AS (
    SELECT s.source_id,
           COUNT(p.partition_name) AS assigned_count
    FROM batch_input_snapshot s
    LEFT JOIN partitions p
      ON s.source_id >= p.start_id
     AND s.source_id < p.end_exclusive
    WHERE s.run_key = :runKey
    GROUP BY s.source_id
)
SELECT COUNT(*) AS source_rows,
       COUNT(*) FILTER (WHERE assigned_count = 0) AS missing_rows,
       COUNT(*) FILTER (WHERE assigned_count > 1) AS duplicated_assignments
FROM assignments;
~~~

Expected result: `missing_rows = 0` and `duplicated_assignments = 0`. This query assumes `source_id` is unique within a `run_key` thanks to the primary key. Never rely solely on `SUM(count_per_partition) = COUNT(*)`: one record read twice and another missed can cancel out in the total sum.

To inspect load skew by record count:

~~~sql
WITH partitions(partition_name, start_id, end_exclusive) AS (
    VALUES
        ('partition000', 1::BIGINT, 250001::BIGINT),
        ('partition001', 250001::BIGINT, 500001::BIGINT),
        ('partition002', 500001::BIGINT, 750001::BIGINT),
        ('partition003', 750001::BIGINT, 1000001::BIGINT)
)
SELECT p.partition_name, COUNT(s.source_id) AS source_rows
FROM partitions p
LEFT JOIN batch_input_snapshot s
  ON s.run_key = :runKey
 AND s.source_id >= p.start_id
 AND s.source_id < p.end_exclusive
GROUP BY p.partition_name
ORDER BY p.partition_name;
~~~

Beyond counting source rows, reconcile **actual output** per `run_key` against input. You can check missing keys using `EXCEPT`:

~~~sql
SELECT source_id
FROM batch_input_snapshot
WHERE run_key = :runKey
EXCEPT
SELECT source_id
FROM batch_output
WHERE run_key = :runKey;
~~~

The expected result is **0 rows** after successful job completion. To check for extra output rows, swap the two `EXCEPT` operands. If business logic legitimately filters valid records or emits multiple outputs per input, replace this check with a business-domain invariant.

**Verification cost:** `COUNT(*)` on huge tables and joining against all partitions can generate significant I/O. In production, combine algorithmic/metadata boundary checks, small-dataset tests, sampling, and end-of-job reconciliation; you do not need to run full reconciliation queries after every chunk. Still, run at least one full verification on a representative dataset before deployment.

## 7. Proving Independence at the Business Logic Level

A unique ID key does not automatically make the processing algorithm independent. Verify the **business unit of invariance** before splitting.

### Example A: Each order is normalized independently

~~~text
order 101 -> normalize address -> write order 101
order 102 -> normalize address -> write order 102
~~~

You can split by `order.id` if the processor updates no global totals, the writer enforces unique keys, and each order does not need values computed from another order.

### Example B: Computing account balances in transaction order

~~~text
account X: transaction 1 -> balance 1 -> transaction 2 -> balance 2
~~~

You must not split transactions of the **same account** across multiple workers in arbitrary order. You can partition by `account_id` so each account goes through one worker, then sort transactions by timestamp and a unique tie-breaker inside the worker. If a single account is huge, you need a proven prefix-sum/merge algorithm rather than simply adding partitions.

### Example C: System-wide total revenue

Totals can be computed as partial sums and combined in a reduce step, provided numeric types and rounding rules behave properly:

~~~text
Partition 0 -> partialSum0
Partition 1 -> partialSum1
Partition 2 -> partialSum2
JOIN/Reduce -> finalSum = partialSum0 + partialSum1 + partialSum2
~~~

Use the smallest integer currency unit (for example, VND or cents) or an appropriate decimal type; floating-point addition order can alter rounded outcomes. Workers must not concurrently update a single `total_revenue` row via read-modify-write without proper transactions or atomic updates.

### Example D: External API capped at 20 requests/second

Data analysis may satisfy all four invariants, yet the target system only accepts 20 RPS. Scaling from 2 to 10 workers will not raise throughput past that cap and will easily trigger 429s and retry storms. You need a shared rate limiter, backoff, throughput tracking, and sometimes a sequential sender pipeline.

## 8. Load Skew and Split/Merge Overhead: Checking Whether Splitting Pays Off

Even a mathematically valid split can still perform poorly.

Let `Tᵢ` be the processing time of partition `i`. With enough workers and zero contention, parallel phase duration is roughly:

~~~text
T_total ≈ T_setup + max(T1, T2, ..., Tn) + T_merge + T_overhead
~~~

This is an **estimate**, not a guaranteed formula: thread pools, DB, network, locks, retries, and concurrency caps can stretch real duration. If one worker handles 80% of the volume, adding workers for the rest rarely reduces `max(Tᵢ)` meaningfully.

For example, a job reads 12 million records. If one worker processes at 20,000 records/s, sequential processing alone takes roughly 600 seconds. If the DB has a practical ceiling of 45,000 records/s across all workers combined, 4 workers cannot reach an ideal 150 seconds; the DB throughput cap alone sets a lower bound near `12,000,000 / 45,000 ≈ 267` seconds before other overhead.

### Estimating Partition Skew

| Partition | Hypothetical Record Count | Actual Duration |
| --- | ---: | ---: |
| P0 | 6,800,000 | 350 s |
| P1 | 2,400,000 | 160 s |
| P2 | 1,800,000 | 120 s |
| P3 | 1,000,000 | 85 s |

P0 dictates a critical path around 350 seconds, even though most workers finish and sit idle early. You can use **quantile boundaries** by key or sub-split P0 if data and business rules permit. Yet if P0 is slow because of heavy payloads, splitting by `COUNT(*)` still will not balance cleanly; estimate per-record or per-group cost instead.

### Minimum Metric Set

- Totals and record counts per partition; bytes and external request counts if applicable.
- Duration per partition, p50/p95 chunk duration, per-worker throughput.
- DB connection waits, lock waits, deadlocks, index scans vs. table scans, network throughput.
- `readCount`, `writeCount`, `commitCount`, `rollbackCount`, errors/retries per `StepExecution`.
- Empty partition count, `max(duration) / median(duration)` ratio (guard against division by zero), actual concurrent workers.
- Snapshot preparation time and merge step duration. Splitting data can speed up processing while excessive setup/merge cost makes the whole job slower.

## 9. Restarts, Retries, Transactions, and Thread Safety

### 9.1. Each Partition Is an Independent `StepExecution`

In partitioning, the manager assigns one `ExecutionContext` per partition; workers run the same worker step with separate `StepExecution` instances. `@StepScope` beans allow readers to receive bounds from `stepExecutionContext` and isolate cursor/paging state. This does **not** make `static` mutable variables or singleton processor/writer delegates thread-safe.

Chunks have their own transactions within each worker according to Spring Batch and transaction manager configuration. If worker A commits and worker B fails, A's committed transactions are not rolled back with B. Writers must behave safely across retries and restarts; never assume exactly-once behavior for out-of-transaction side effects.

### 9.2. Data Must Preserve Meaning Across Recovery

Suppose `partition001` commits 20,000 records and then fails. Upon restarting the same `JobInstance`, the reader can resume from `ExecutionContext`. This is only business-correct if:

1. `partition001`'s range still represents the exact same data domain.
2. The `runKey` snapshot was not replaced or altered after checkpointing.
3. `ORDER BY` uses a deterministic key; records are not inserted/deleted in ways that shift checkpoint positions.
4. Reader names and checkpoint keys remain stable and the `ItemStream` lifecycle is managed properly.
5. Target writes can repeat safely after transaction rollbacks or worker task redelivery.

In remote partitioning, manager and workers run on separate machines, where network errors or timeouts make "received" vs. "completed" harder to observe. Never rely solely on a message having been sent once; require durable metadata, partition keys, and idempotent operations.

### 9.3. Checking Resource Headroom

With 8 partitions, an 8-thread pool, and cursor readers holding connections, actual JDBC connections can **exceed 8** due to writer transactions, metadata updates, and other data sources. Measure concurrent connections and size pools and backpressure accordingly. Workers scanning indexed ranges concurrently will not necessarily speed up the DB if storage or cache is already saturated.

In Spring Batch, multi-threaded step execution details can differ across versions; never apply one version's thread-safety assumptions blindly to another. Even so, whenever readers, processors, or writers hold mutable state accessed by multiple threads, you must prove concurrency safety under the target architecture.

## 10. Pre-Implementation Partitionability Assessment Workflow

### Step 1 — Lock Scope and Business Constraints

Define dataset `D`, business date, snapshot/watermark, SLA, ordering requirements, duplicate policy, API/DB limits, and guaranteed outputs. Write concrete acceptance criteria: zero missing keys, zero duplicate side effects, restartable, completes within the window.

### Step 2 — Choose Keys and Map Boundaries

Propose 1–3 candidates: ID range, tenant, hash, or file. Specify **filter predicates**, inclusive/exclusive endpoints, planned partition count, boundary derivation, index type, and deterministic partition names.

### Step 3 — Prove Correctness on a Small Dataset

Use a dataset containing boundary IDs, gaps, duplicate inputs to deduplicate, final records, single-record tenants, exact `00:00` timestamps, and empty data. Verify every record maps to exactly one partition and output matches expectations.

### Step 4 — Build Snapshot/Manifest or Watermark Strategy

Never run full-scale against a continuously mutating source without defining late-arrival and restart handling. Input selection rules must bind to `JobInstance` via stable keys.

### Step 5 — Measure Distribution and Plan Resources

Estimate per-partition cardinality/cost, connection counts, thread counts, write volume, rate limits, and setup/merge time. If one partition dominates or N workers each trigger full-table scans, redesign before raising `gridSize`.

### Step 6 — Run a Pilot and Step Up Concurrency

Run 1 worker for a baseline, then 2, 4, and 8 workers if beneficial. Each time compare **output data accuracy**, total job duration, partition skew, errors/rollbacks, and DB contention. Stop scaling up once throughput saturates or duration stops dropping.

### Step 7 — Inject Failures and Test Restarts

Force a worker to fail after several committed chunks while letting other partitions finish. Restart the same `JobInstance`, verify checkpoints, zero missing records, and zero duplicated side effects. Also test worker timeouts or mid-transaction kills; for remote workers, verify partition redelivery.

### Step 8 — Finalize Strategy and Operational Limits

Document the split strategy, max worker count, index requirements, pool settings, watermark rules, retries, timeouts, dashboards, and runbooks for hung workers or invalid snapshots. Never treat a partitioning design as "valid forever": data distributions and processing costs change over time.

## 11. Decision Matrix: When Should You Partition?

| Situation | Should You Partition? | Explanation |
| --- | --- | --- |
| Large table with stable primary key, independent per-row processing, upsert writer | **Likely suitable** | Use range/hash with snapshots, indexes, and per-partition readers |
| Many independent JSON/CSV files already on object storage | **Likely suitable** | File manifest balanced by size/record count and protected against file mutation |
| Computing transaction balances per account | **Conditional** | Partition by account and preserve ordering within each account |
| Computing national totals from provincial sales | **Conditional** | Compute partial aggregates per province, combine in a merge step |
| Single sequential API cursor with strict rate limit | **Usually unsuitable at source** | Optimize reads, stage data, or change the API first |
| Writer updates a shared balance via read-modify-write | **Unsafe as-is** | Switch to partial results/atomic updates or redesign writes |
| Multiple partitions each scan the full table without indexes | **Ineffective** | Choose better predicates, indexes, or physical partitioning |
| Mutating source with no snapshot/watermark yet | **Not ready** | Solve repeatability/restartability first |

## 12. Self-Check Exercise

A table has key `id` and 11 records: `1, 2, 4, 5, 7, 8, 9, 11, 12, 14, 15`. Three partitions are proposed:

~~~text
P0: [1, 6)      → 1, 2, 4, 5
P1: [6, 11)     → 7, 8, 9
P2: [11, 16)    → 11, 12, 14, 15
~~~

Check:

1. Are any records missing or placed in two partitions?
2. Does the absence of `id=6` and `id=10` break the completeness condition?
3. If record `id=13` is inserted while workers are running, is the input dataset still repeatable?
4. If P2 takes 5x longer than P0 due to large payloads, what balances better than equal ID ranges?
5. If every worker adds into the same `daily_total` row, is disjoint input sufficient to guarantee correct output?

**Answer hints:** (1) No missing or duplicate records among the given 11 records; (2) no, as long as the target dataset consists only of existing records; (3) no, unless a snapshot/watermark freezes the dataset; (4) split by estimated cost/quantiles or subdivide the heavy group if independent; (5) no, you need a controlled merge or atomic/transactional updates.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, and partitioning models.
- [Spring Batch 5.2 Reference – Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): `Partitioner`, `ExecutionContext`, and worker steps.
- [Spring Batch Reference – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): readers/writers and input structuring.
- [Spring Batch Reference – Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html): job/step metadata, restarts, and `JobExplorer`.
- [Spring Batch Reference – Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): step/flow dependencies and transition rules.

## Key Takeaways

**Checking data partitionability means verifying correctness before optimizing speed.** A partitioning design is only ready when data is completely covered, slices do not overlap, boundaries and read ordering remain repeatable across restarts, and processing and writes can execute independently. Only then should you measure volume skew, DB/API bottlenecks, thread safety, transactions, and overhead to pick a worker count or Spring Batch architecture suited to real resources.
