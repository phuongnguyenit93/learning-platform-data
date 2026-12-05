# Snapshotting Data Scope Before Partitioning in Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **data scope snapshot** is and why it is a prerequisite for accurate data partitioning, restarts, and result reconciliation when Spring Batch runs in parallel.
- Distinguish **freezing input key membership**, **freezing record values/versions**, **database transaction snapshots**, **materialized snapshots**, and **watermarks**; identify the guarantees each technique does **not** provide.
- Define data boundaries by snapshot ID, business window, ID range, file manifest, or CDC offset, even while the source data is mutating.
- Design snapshot tables and an **immutable partition manifest** that covers the scope completely without overlap; use `Partitioner` to deliver boundaries via `StepExecutionContext`.
- Build a **Spring Batch 5.x / Java 17** example with a manager step, worker step, `@StepScope` reader, idempotent writer, and bounded `TaskExecutor`.
- Analyze the impact of isolation levels, `ItemStream` checkpoints, transactions, retries/restarts, and workers running across multiple JVMs.
- Plan retention, storage capacity, access control, fault testing, and data reconciliation to pick the right scaling architecture.

## 1. The Problem: Source Data Mutates While the Job Runs

In the **SPRING_BATCH_SCALING_OPERATIONS** module, a job must process 10 million orders. To cut runtime, the team splits the data into four partitions and runs four workers concurrently.

If every worker queries a live `source_order` table being updated by transactional apps, several issues arise:

- **Mid-run inserts:** one worker sees the new record while another misses it; a restart may scan a different dataset.
- **Updates to existing rows:** worker A reads pre-update values while worker B reads post-update values, so aggregates do not reflect a single logical point in time.
- **Deletes:** a record disappears before a worker reaches it even though it belonged to the initial scope.
- **Partition key changes:** a record shifts from worker A's slice to worker B's slice, risking omission or double processing.
- **Checkpoint restarts:** the reader resumes at its "old position," yet row ordering or row counts have shifted.

~~~mermaid
sequenceDiagram
    participant T as Transactional app
    participant S as Source DB
    participant W0 as Worker partition 0
    participant W1 as Worker partition 1
    T->>S: Orders exist at version 1
    W0->>S: Read lower IDs
    S-->>W0: Order 100 / version 1
    T->>S: Update order 900000 / version 2
    W1->>S: Read higher IDs
    S-->>W1: Order 900000 / version 2
    Note over W0,W1: Two workers can observe different versions
~~~

Two workers succeeding technically **does not prove** they processed the same consistent dataset.

**Foundational solution:** establish a **logical job snapshot** before fanning out, then hand stable data slices to workers. Every retry or restart of **the same `JobInstance`** must continue on that exact snapshot rather than re-deriving the input scope.

## 2. What Does a "Data Scope Snapshot" Include?

In batch systems, a snapshot is **a contract defining the input data for one logical processing run**. Depending on business requirements, the contract must specify:

| Aspect | Question | Example |
| --- | --- | --- |
| **Membership** | Which records belong to this run? | All orders in snapshot `snap-20261125-01` |
| **Version/content** | Which version of each record's values? | `source_version` and `payload` at capture time |
| **Boundaries** | Where are each partition's bounds? | `[1, 2_500_001)`, `[2_500_001, 5_000_001)` |
| **Ordering** | What order does reader recovery rely on? | `ORDER BY id` on a unique key |
| **Identity** | How do restarts identify the snapshot? | Identifying `JobParameter snapshotId` |
| **Lifecycle** | When is the snapshot ready, immutable, and expired? | `BUILDING → READY → EXPIRED` per policy |
| **Consistency** | Does the snapshot represent a unified point in time? | DB materialization inside a transaction with proper isolation |
| **Reconciliation** | How do we prove full processing? | Expected count, business keys, versions, and checksums |

**A stable set of keys** is not the same as **stable record values**. For instance, locking a manifest of 10 million order IDs while workers still read the latest `source_order.payload` gives fixed membership **without a content snapshot**.

### Common Snapshot Approaches

| Technique | What it freezes | What it does not guarantee on its own |
| --- | --- | --- |
| **ID high-watermark** (`id <= maxId`) | Excludes some inserts above the watermark | Does not prevent updates/deletes on older rows; IDs can commit late or out of order |
| **Time watermark** (`updated_at < cutoff`) | Defines a timestamp predicate | Timestamps do not prove consistency; updates push rows out of the predicate |
| **Database MVCC snapshot** | A consistent view **within one transaction/snapshot** per DB isolation level | Other workers/transactions do not automatically share that MVCC snapshot; long TXs are costly |
| **Materialized immutable snapshot** | Key set and contents copied/frozen at a specific version | Requires storage, capture time, access control, and retention |
| **Versioned files/manifest** | File/object versions and ordering frozen | Offers no protection if files are mutable or URLs are unversioned |
| **CDC position + consistent snapshot** | Initial capture boundary plus changes since a log position | Needs sound CDC protocols, log retention, deduplication, and ordering |

No single option fits every workload by default. The remainder uses a **materialized snapshot + immutable manifest** as a clear example for analyzing correctness, then discusses when to choose watermarks, file manifests, or CDC.

## 3. Invariants to Decide Before Partitioning

For a fixed `snapshotId`, establish **testable** invariants, not just paper agreements.

1. **Immutable identity:** `snapshotId` uniquely identifies one sealed input set; never reuse an old ID for a new set.
2. **Immutable input set:** snapshot records are never inserted, updated, or deleted while the job can still restart.
3. **Deterministic boundaries:** the same partition name always maps to the exact same data slice across attempts of a `JobInstance`.
4. **Coverage:** every business key belongs to at least one scheduled partition.
5. **Disjointness:** each key belongs to **at most one** partition unless explicit deduplication/sharing is designed.
6. **Deterministic read order:** `ORDER BY` on a unique key or composite key compatible with checkpoints.
7. **Replay-safe writer:** replaying the same snapshot record never doubles side effects.
8. **Durable source:** both local and remote workers can access the exact snapshot/version.
9. **No premature start:** workers start only once the manifest is `READY` and validated.
10. **Sufficient retention:** the snapshot does not vanish while workers fail, jobs restart, or reconciliation runs.
11. **Security controls:** snapshots and manifests enforce access control and avoid unnecessary duplication of sensitive data.

~~~mermaid
flowchart LR
    S["Mutating source"] --> C["Capture snapshot / versioned manifest"]
    C --> V["Validate: count, coverage, version"]
    V --> R["READY: immutable"]
    R --> P["Partitioner: names + bounds"]
    P --> W0["Worker 0"]
    P --> W1["Worker 1"]
    P --> W2["Worker N"]
    W0 --> O["Idempotent output"]
    W1 --> O
    W2 --> O
    O --> X["Reconciliation / Job completion"]
~~~

If business logic does not require point-in-time content consistency, you can relax version/content constraints—**but state explicitly** that it uses a weaker consistency model rather than calling it a "full snapshot."

## 4. Design Example: Sealing the Snapshot Before the Manager Step Runs

Suppose the PostgreSQL source table is:

~~~sql
CREATE TABLE source_order (
    id BIGINT PRIMARY KEY,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Applications can continue `INSERT`, `UPDATE`, or `DELETE` operations on this table. The Batch job will **not** read live mutating rows once the snapshot is sealed.

We use:

- `batch_snapshot_manifest`: one record per snapshot, tracking lifecycle and expected count.
- `batch_snapshot_order`: physical copy of **ID, version, and payload**.
- `batch_snapshot_partition`: partition names, ranges, and expected counts.
- `batch_order_result`: output keyed by unique business key for safe replay.

### Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE batch_snapshot_manifest (
    snapshot_id VARCHAR(100) PRIMARY KEY,
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('BUILDING', 'READY', 'EXPIRED')),
    start_inclusive BIGINT NOT NULL,
    end_exclusive BIGINT NOT NULL,
    expected_count BIGINT NOT NULL DEFAULT 0
        CHECK (expected_count >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ready_at TIMESTAMPTZ,
    CHECK (start_inclusive < end_exclusive)
);

CREATE TABLE batch_snapshot_order (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_snapshot_manifest(snapshot_id),
    id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, id)
);

CREATE TABLE batch_snapshot_partition (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_snapshot_manifest(snapshot_id),
    partition_name VARCHAR(100) NOT NULL,
    start_id BIGINT NOT NULL,
    end_exclusive BIGINT NOT NULL,
    expected_count BIGINT NOT NULL CHECK (expected_count >= 0),
    PRIMARY KEY (snapshot_id, partition_name),
    CHECK (start_id < end_exclusive)
);

CREATE INDEX ix_snapshot_partition_range
    ON batch_snapshot_partition(snapshot_id, start_id);

CREATE TABLE batch_order_result (
    snapshot_id VARCHAR(100) NOT NULL,
    id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, id)
);
~~~

`batch_snapshot_order` is indexed on `(snapshot_id, id)` via its primary key, fitting worker range queries. `batch_snapshot_partition` stores bounds compactly so entire record lists never enter `ExecutionContext`.

**Note:** `CHECK (start_id < end_exclusive)` only ensures positive-width ranges; it **does not automatically ensure** rows do not overlap or cover the full domain. You need explicit validation or DB constraints (e.g., exclusion constraints where supported). Section 7 details the checks.

### Why Not Store the Whole Record List in ExecutionContext?

One partition can hold millions of records. `ExecutionContext` is checkpoint metadata, not bulk data storage. Store only `snapshotId`, ID bounds, small input keys, and `ItemStream` state; payloads live in the snapshot table or versioned object storage.

## 5. Materializing a Consistent Snapshot in PostgreSQL

A straightforward pattern for this illustrative case is **copying from the source table into the snapshot table inside a single transaction with suitable isolation**, then marking the manifest `READY` **after** data and partition mappings validate.

Suppose the business window requests IDs in `[1, 10_000_001)`. A conceptual SQL workflow:

~~~sql
-- :snapshotId parameters are application bind parameters
-- (e.g. NamedParameterJdbcTemplate), not raw psql syntax.

BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

INSERT INTO batch_snapshot_manifest(
    snapshot_id, state, start_inclusive, end_exclusive
)
VALUES (:snapshotId, 'BUILDING', 1, 10000001);

INSERT INTO batch_snapshot_order(
    snapshot_id, id, source_version, payload
)
SELECT :snapshotId, id, source_version, payload
FROM source_order
WHERE id >= 1 AND id < 10000001;

-- Insert four ranges, each used exactly once
-- within the same transaction; example for one range:
INSERT INTO batch_snapshot_partition(
    snapshot_id, partition_name, start_id,
    end_exclusive, expected_count
)
SELECT :snapshotId, :partitionName, :startId,
       :endExclusive, COUNT(*)
FROM batch_snapshot_order
WHERE snapshot_id = :snapshotId
  AND id >= :startId AND id < :endExclusive;

-- Repeat the operation above for four partitions with bounds
-- [1,2500001), [2500001,5000001),
-- [5000001,7500001), [7500001,10000001).
-- After the application verifies coverage/disjointness:

UPDATE batch_snapshot_manifest
SET expected_count = (
        SELECT COUNT(*)
        FROM batch_snapshot_order
        WHERE snapshot_id = :snapshotId
    ),
    state = 'READY',
    ready_at = CURRENT_TIMESTAMP
WHERE snapshot_id = :snapshotId
  AND state = 'BUILDING';

COMMIT;
~~~

This example depicts **the transaction sequence and SQL statements invoked with bind parameters by the application**, not a standalone `psql` script runnable without substituting parameters and repeating all ranges. In the application, run all steps under one unified transaction manager. If validation fails, **roll back** and never transition to `READY`.

In PostgreSQL, `REPEATABLE READ` ensures read queries within **that same transaction** observe a stable MVCC snapshot per DB semantics. Once copied and committed, `batch_snapshot_order` becomes the materialized source, so **workers do not need to keep a long capture transaction open**.

### What Isolation Alone Does Not Solve

- A `REPEATABLE READ` transaction on the manager **does not automatically share its MVCC snapshot** with four workers running in separate transactions.
- If copying across **multiple independent transactions**, each transaction can observe a different point in time; you then need source versioning/CDC or reconciliation for consistency.
- If source data spans **multiple databases**, a single PostgreSQL transaction cannot provide an atomic cross-DB snapshot.
- Very long capture transactions pin old MVCC row versions, inflating vacuum/bloat, WAL, lock/resource pressure, and duration. Measure and size appropriately.
- `ready_at` marks when **the manifest became ready**, not "the exact instant every external source was captured."
- Keeping snapshot rows **immutable after `READY`** still requires enforcement via permissions, service boundaries, policies, or immutable storage. The schema above lacks triggers blocking post-`READY` updates/deletes.

### READY Must Be the Data Publication Gate

Two common rollout patterns:

1. **Single capture transaction:** all data + partition ranges + `READY` manifest commit together. Normal readers at appropriate isolation never observe a newly published snapshot in an incomplete state.
2. **Multi-batch copy or object storage:** create `BUILDING`, copy parts into durable storage, verify manifest/versions/counts/checksums, then **flip `READY` as the final step**. Because copying and publishing span separate steps/systems, there is no global atomic transaction; enforce a publish protocol and block workers from reading before completion.

With multi-transaction capture, add an explicit **snapshot generation/version**. A failed run must never reuse the same `snapshotId` with different content and mark it `READY`.

## 6. Fixed Partition Manifest: Dividing Work Without Recomputing Source Bounds

Example four partitions of `[1, 10_000_001)`:

| Partition | `start_id` | `end_exclusive` | Read predicate |
| --- | ---: | ---: | --- |
| `partition0000` | 1 | 2500001 | `id >= 1 AND id < 2500001` |
| `partition0001` | 2500001 | 5000001 | `id >= 2500001 AND id < 5000001` |
| `partition0002` | 5000001 | 7500001 | `id >= 5000001 AND id < 7500001` |
| `partition0003` | 7500001 | 10000001 | `id >= 7500001 AND id < 10000001` |

Using a **lower-inclusive, upper-exclusive** convention (`[startId, endExclusive)`) avoids reading boundary records twice.

On snapshot tables with sparse IDs, ranges can contain uneven record counts. If 90% of rows sit in the trailing ID band, `partition0003` will run much slower. Split by **actual distribution/cost** when balancing is needed, while keeping the mapping fixed for a given `JobInstance` across restarts.

### Identity Layers

| Component | Example | Restart invariant |
| --- | --- | --- |
| Job identifying parameter | `snapshotId=snap-20261125-01` | Same logical dataset; never reassign to a newer snapshot |
| Partition name | `partition0002` | Same name → same data domain |
| Worker `StepExecutionContext` | `startId=5000001`, `endExclusive=7500001` | Partition bounds stay unchanged |
| `ItemStream` checkpoint | `snapshotReader.read.count` | Resumes progress **within** that domain |
| Business output key | `(snapshotId,id)` | Replaying an item never duplicates business effect |

**Warning:** if the job restarts and the manager recomputes `MAX(id)` from a mutating source table, `partition0002` may receive a shifted range. The old reader checkpoint would no longer point to its original data subset.

### Freeze Partition Names Before Execution

Partition names should be deterministic (`partition0000`, `partition0001`), read directly from the persisted manifest. Never generate timestamp/UUID names on each `Partitioner.partition()` call. If using `PartitionNameProvider` to optimize restarts, returned names must match those generated during initial assignment.

Even with thousands of partitions, freezing the partition list upfront pays off: restarts never "drift" due to re-planning, while rebalancing can wait for **a new `JobInstance`**.

## 7. Checking Coverage and Disjointness Before READY

Matching `COUNT(*)` alone is insufficient: two partitions could overlap on two records while another partition drops two records, leaving the bogus total unchanged.

### Checking Range Contiguity

For sorted `[start_id, end_exclusive)` intervals to **cover the manifest's entire domain exactly**:

1. The first partition's `start_id` must equal the manifest's `start_inclusive`.
2. For every subsequent partition, `start_id` must equal the immediately preceding partition's `end_exclusive`.
3. The final partition's `end_exclusive` must equal the manifest's `end_exclusive`.
4. Every range must satisfy `start_id < end_exclusive`.
5. Partition names are unique and never change meaning between runs.

Example query detecting gaps or overlaps using a PostgreSQL window function:

~~~sql
WITH ordered AS (
    SELECT partition_name, start_id, end_exclusive,
           LAG(end_exclusive) OVER (
               ORDER BY start_id, end_exclusive, partition_name
           ) AS prior_end
    FROM batch_snapshot_partition
    WHERE snapshot_id = :snapshotId
)
SELECT *
FROM ordered
WHERE prior_end IS NOT NULL
  AND start_id <> prior_end;
~~~

Returning **0 rows** only proves there are no gaps/overlaps **between adjacent ranges**; you still must verify **outer start/end boundaries** against the manifest. With only one range or missing leading/trailing ranges, the query above still returns 0 rows.

### Checking Expected Counts

~~~sql
SELECT
    m.snapshot_id,
    m.expected_count AS total_snapshot_rows,
    COALESCE(SUM(p.expected_count), 0) AS assigned_rows
FROM batch_snapshot_manifest m
LEFT JOIN batch_snapshot_partition p
  ON p.snapshot_id = m.snapshot_id
WHERE m.snapshot_id = :snapshotId
GROUP BY m.snapshot_id, m.expected_count;
~~~

Both figures must match once all partitions exist for the manifest. Given contiguous ranges covering the whole snapshot and expected counts computed from the immutable snapshot table, this reconciliation provides solid verification.

When record-level staging checks are needed or a split bug is suspected:

~~~sql
WITH assignments AS (
    SELECT s.id, COUNT(p.partition_name) AS assigned_count
    FROM batch_snapshot_order s
    LEFT JOIN batch_snapshot_partition p
      ON p.snapshot_id = s.snapshot_id
     AND s.id >= p.start_id
     AND s.id < p.end_exclusive
    WHERE s.snapshot_id = :snapshotId
    GROUP BY s.id
)
SELECT
    COUNT(*) FILTER (WHERE assigned_count = 0) AS missing,
    COUNT(*) FILTER (WHERE assigned_count > 1) AS duplicate
FROM assignments;
~~~

Expect `missing = 0` and `duplicate = 0`. This query can be heavy on massive sources; production can combine metadata range checks with sample/chunk verification and full output reconciliation per policy, without ever skipping correctness invariants.

## 8. Java: Partitioner Reading the Sealed Manifest

The example below uses standard **Spring Batch 5.x, Java 17** APIs. `Partitioner` reads `batch_snapshot_partition` for a `READY` snapshot and places only **compact parameters** into `ExecutionContext`.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.jdbc.core.JdbcTemplate;

record SnapshotRange(
        String name, long startId, long endExclusive,
        long expectedCount) {}

public final class SnapshotManifestPartitioner implements Partitioner {

    private final JdbcTemplate jdbc;
    private final String snapshotId;

    public SnapshotManifestPartitioner(
            JdbcTemplate jdbc, String snapshotId) {
        this.jdbc = jdbc;
        this.snapshotId = snapshotId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("snapshotId is required");
        }
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        Integer readyCount = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM batch_snapshot_manifest
            WHERE snapshot_id = ? AND state = 'READY'
            """, Integer.class, snapshotId);
        if (readyCount == null || readyCount != 1) {
            throw new IllegalStateException("Snapshot not READY");
        }

        List<SnapshotRange> ranges = jdbc.query("""
            SELECT partition_name, start_id,
                   end_exclusive, expected_count
            FROM batch_snapshot_partition
            WHERE snapshot_id = ?
            ORDER BY start_id
            """,
            (rs, rowNum) -> new SnapshotRange(
                rs.getString("partition_name"),
                rs.getLong("start_id"),
                rs.getLong("end_exclusive"),
                rs.getLong("expected_count")),
            snapshotId);

        if (ranges.isEmpty()) {
            throw new IllegalStateException(
                    "No partitions for snapshot " + snapshotId);
        }

        Map<String, ExecutionContext> parts =
                new LinkedHashMap<>();

        long previousEnd = ranges.get(0).startId();
        for (SnapshotRange range : ranges) {
            if (range.startId() != previousEnd
                    || range.endExclusive() <= range.startId()) {
                throw new IllegalStateException(
                        "Gap, overlap or invalid range");
            }
            ExecutionContext context = new ExecutionContext();
            context.putString("snapshotId", snapshotId);
            context.putLong("startId", range.startId());
            context.putLong("endExclusive", range.endExclusive());
            context.putLong("expectedCount", range.expectedCount());

            parts.put(range.name(), context);
            previousEnd = range.endExclusive();
        }

        // For brevity, start/end bounds are not cross-checked in Java here.
        // The validation step in section 7 is mandatory before READY.
        return parts;
    }
}
~~~

Every map entry receives its own `new ExecutionContext()`; never reuse one object and mutate `startId`/`endExclusive` in a loop. `range.name()` comes from the manifest and is **never regenerated** across attempts.

`gridSize` is **not the actual running worker count**. The example emits every range in the manifest even when `gridSize=4`; the executor/partition handler throttles concurrency. The number of partitions created during capture should be balanced against CPU, DB, and metadata overhead.

**Example code caveat:** the Java check only validates continuity across rows; production must also check outer bounds and row counts against `batch_snapshot_manifest`, name uniqueness, `READY` status, and snapshot immutability. `READY` here represents a contract enforced by capture-side validation, not an arbitrary flag anyone can flip.

## 9. Java: @StepScope Reader Receiving the Exact Snapshot and Range

Each Spring Batch worker step receives a dedicated `StepExecutionContext` per partition. A `@StepScope` reader bean binds `snapshotId` and bounds, opening a cursor **strictly on the sealed snapshot table**.

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record SnapshotOrderRow(
        String snapshotId, long id,
        long sourceVersion, String payload) {}

@Configuration
class SnapshotReaderConfiguration {

    @Bean("snapshotReader")
    @StepScope
    JdbcCursorItemReader<SnapshotOrderRow> snapshotReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['snapshotId']}") String snapshotId,
            @Value("#{stepExecutionContext['startId']}") Long startId,
            @Value("#{stepExecutionContext['endExclusive']}") Long endExclusive) {

        if (snapshotId == null || snapshotId.isBlank()
                || startId == null || endExclusive == null
                || startId >= endExclusive) {
            throw new IllegalArgumentException(
                    "Invalid snapshot partition context");
        }

        return new JdbcCursorItemReaderBuilder<SnapshotOrderRow>()
                .name("snapshotReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT id, source_version, payload
                    FROM batch_snapshot_order
                    WHERE snapshot_id = ?
                      AND id >= ?
                      AND id < ?
                    ORDER BY id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setLong(2, startId);
                    ps.setLong(3, endExclusive);
                })
                .rowMapper((rs, rowNum) -> new SnapshotOrderRow(
                        snapshotId,
                        rs.getLong("id"),
                        rs.getLong("source_version"),
                        rs.getString("payload")))
                .fetchSize(500)
                .saveState(true)
                .build();
    }
}
~~~

- `@StepScope` creates the reader scoped to the **worker `StepExecution`**, giving each partition its own cursor and checkpoint.
- `id >= ? AND id < ?` matches the locked bounds exactly.
- `ORDER BY id` guarantees a unique total order thanks to primary key `(snapshot_id,id)`.
- `.saveState(true)` lets `JdbcCursorItemReader` save state via `ItemStream` and metadata when managed cleanly by the framework.
- `fetchSize(500)` is a JDBC/driver tuning hint, not a guarantee every network round-trip fetches exactly 500 rows; benchmark it.

In a **multi-threaded step** sharing one `StepExecution` across threads, `@StepScope` does not make a cursor reader thread-safe. This example relies on **partitioning**, where each worker has its own `StepExecution`.

### What Does a Checkpoint Mean When the Input Is Immutable?

When the snapshot and `ORDER BY` are fixed, item-count/offset checkpoints resume cleanly over the exact same set. If rows were still being inserted or deleted, the same read count would land on a different record. That is why snapshot immutability directly governs restart safety.

For very large ranges, cursor-based readers may have to skip back through many rows upon restart, incurring noticeable recovery time. When low RTO is required, consider **keyset paging** (`id > lastCommittedId` within the range) with carefully designed/tested checkpointing—never persist `lastReadId` prior to commit and mistake it for `lastCommittedId`.

## 10. Java: Idempotent Writer, Manager Step, and Worker Step

Even sealed data can be processed **multiple times**: a worker crashing after DB commit but before metadata update, step retries, or redelivered remote messages.

Writers should produce an **idempotent final state per business key**. For the immutable order snapshot, PostgreSQL example:

~~~java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class SnapshotWriterConfiguration {

    @Bean("snapshotWriter")
    ItemWriter<SnapshotOrderRow> snapshotWriter(JdbcTemplate jdbc) {
        // No shared mutable currentItem/cursor.
        return chunk -> {
            for (SnapshotOrderRow row : chunk) {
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
}
~~~

In an immutable snapshot, replaying the same record yields the **exact same final state** in the output table. This does not automatically make external non-DB side effects (HTTP, email, broker messages, audit triggers) idempotent; those require a transactional outbox, ledger, or idempotency keys.

### Local Partitioning Configuration in One JVM

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.batch.item.database.JdbcCursorItemReader;

@Configuration
class SnapshotPartitionJobConfiguration {

    @Bean("manifestPartitioner")
    @StepScope
    Partitioner manifestPartitioner(
            JdbcTemplate jdbc,
            @Value("#{jobParameters['snapshotId']}") String snapshotId) {
        return new SnapshotManifestPartitioner(jdbc, snapshotId);
    }

    @Bean("snapshotWorker")
    Step snapshotWorker(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("snapshotReader")
                JdbcCursorItemReader<SnapshotOrderRow> reader,
            @Qualifier("snapshotWriter")
                ItemWriter<SnapshotOrderRow> writer) {

        return new StepBuilder("snapshotWorker", repository)
                .<SnapshotOrderRow, SnapshotOrderRow>chunk(
                        200, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean("snapshotExecutor")
    ThreadPoolTaskExecutor snapshotExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("snapshot-part-");
        executor.initialize();
        return executor;
    }

    @Bean("snapshotManager")
    Step snapshotManager(
            JobRepository repository,
            @Qualifier("snapshotWorker") Step worker,
            @Qualifier("manifestPartitioner") Partitioner partitioner,
            @Qualifier("snapshotExecutor") TaskExecutor executor) {

        return new StepBuilder("snapshotManager", repository)
                .partitioner("snapshotWorker", partitioner)
                .step(worker)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean("snapshotImportJob")
    Job snapshotImportJob(
            JobRepository repository,
            @Qualifier("snapshotManager") Step manager) {

        return new JobBuilder("snapshotImportJob", repository)
                .start(manager)
                .build();
    }
}
~~~

The three configuration classes in sections 9 and 10 work together; `SnapshotOrderRow` and `SnapshotManifestPartitioner` were defined in earlier snippets. This assumes Spring Boot supplies `JdbcTemplate`, `DataSource`, `JobRepository`, `PlatformTransactionManager`, and the Spring Batch metadata schema. `snapshotId` must be passed as an **identifying `JobParameter`** pointing to a `READY` manifest.

This example illustrates core wiring rather than implementing a full production project with snapshot capture, transaction isolation setup, security, migrations, and reconciliation. Integrate those pieces into your lifecycle before production.

**Version note:** `StepBuilder`/`JobBuilder` APIs here match **Spring Batch 5.x**. Before using in Spring Batch 6.x or another release, verify APIs, executor semantics, and transaction models for that version.

## 11. Snapshots and Restarts: One JobInstance, One Immutable Scope

Suppose the partitions of `snap-20261125-01` reach these states:

| Partition | State at failure | What happens on restart |
| --- | --- | --- |
| `partition0000` | `COMPLETED` | Under default policy, normally skipped |
| `partition0001` | `COMPLETED` | Preserves already-committed outputs |
| `partition0002` | `FAILED` after 180 committed chunks | Resumes from valid checkpoint or reprocesses uncertain tail |
| `partition0003` | Worker JVM killed mid-chunk | Needs metadata and in-flight transaction recovery |

If the snapshot did not change, `partition0002`'s reader reopens **the exact same range, ordering, and content**. If on restart the manager changes `snapshotId` or re-derives ranges from the live source, prior checkpoints are no longer safe.

### Distinguish Three Actions

| Action | Identification | Consequence |
| --- | --- | --- |
| **Restart** | Same `JobInstance`, identifying parameters unchanged | Uses metadata/checkpoints to recover incomplete work |
| **Reprocess old snapshot** | Intentionally creates a new `JobInstance` on the same snapshot | May rescan all data; must be idempotent and reconciled |
| **Process new snapshot** | New snapshot version/ID, new data scope | Begins a fresh logical run with a fresh manifest |

Adding a new identifying timestamp/`run.id` creates a new `JobInstance` and discards prior checkpoints. **Never call that a restart** simply because the intent is "retry until it succeeds."

### Easy-to-Miss Details

- `JobRepository` stores an isolated `StepExecutionContext` per partition; identical context key names do not collide across partitions.
- `ItemStream` persists state per lifecycle; a `static` variable or `AtomicLong` in JVM memory is not a durable checkpoint.
- If the business DB and metadata DB sit under **two separate transaction managers**, never assume writer commits and checkpoint commits are atomic. A worker can write business rows without metadata reflecting it.
- If a crash leaves a `JobExecution` stuck in `STARTED`, verify the old worker actually terminated and use proper runbooks/`JobOperator` recovery—never delete `BATCH_*` rows to "unlock" it.
- On restart, `PartitionNameProvider` or the partitioner must preserve compatible names/mappings; never re-partition a snapshot that already has execution history.

## 12. Why Aren't MAX(id) or updated_at Always Snapshots?

### A High-Watermark Only Caps the "ID Ceiling"

Suppose before execution:

~~~sql
SELECT MAX(id) FROM source_order;  -- For example returns 10,000,000
~~~

Workers query `WHERE id <= 10000000`. That blocks many inserts above 10 million, yet **does not prevent**:

1. Record ID 900,000 being updated after worker A reads and before worker B aggregates.
2. An older record being deleted before a worker reaches it.
3. A transaction inserting an ID below 10 million **committing late** after the watermark was queried.
4. A record switching tenants or partition keys due to a business update.
5. A retry reading a modified payload for the same ID.

Thus a high-watermark can suffice for **strictly append-only sources with guaranteed ID/commit ordering**, but is never automatically equivalent to a materialized snapshot.

### Time-Based Watermarks Also Need a Contract

The query:

~~~sql
SELECT id, payload
FROM source_order
WHERE updated_at < :cutoff;
~~~

can drop a record that originally qualified if it gets updated after the cutoff: its new `updated_at` stops matching. Conversely, backdated timestamps or clock skew can inject new records into "the past."

If the business requires an *as-of* snapshot at a point in time, use a source offering **temporal history**, CDC, or versioned records to reconstruct values at cutoff; a plain predicate on a mutable column is not enough.

### Can You Use One DB Transaction Snapshot for the Entire Job?

Theoretically, some DBs offer snapshot export/sharing or temporal queries. However:

- One `REPEATABLE READ` transaction on the manager **does not automatically span threads, processes, or connections**.
- Workers must use explicit DB protocols/features to share a snapshot; you cannot pass a timestamp and assume MVCC sharing works automatically.
- Holding a consistent transaction open for hours stresses the DB, connections, vacuum/retention, and complicates recovery if a JVM dies.
- Across multiple distributed DBs, cross-source consistency requires dedicated design.

Materializing a snapshot quickly and processing it over hours is usually far easier to restart across many workloads, trading off storage and capture time. If materializing is impossible, prove equivalent guarantees using explicit temporal/versioned source tooling.

## 13. CDC, Event Logs, and Multi-Source Snapshots

When inputs come from a database with Change Data Capture (CDC), a common architectural pattern is:

1. **Record the log/offset position** per the CDC protocol.
2. **Take a consistent initial snapshot**, while tracking changes occurring during the capture window.
3. **Reconcile events** so nothing is dropped or double-counted across the snapshot → streaming handoff.
4. Freeze a manifest for a **business window** or well-defined `as-of version`.
5. Have batch partitioning process the immutable manifest, or continue streaming separately.

~~~mermaid
flowchart LR
    DB["Mutating source DB"] --> SS["Consistent initial snapshot"]
    DB --> LOG["CDC log / offset"]
    SS --> MERGE["Reconcile snapshot ↔ change events"]
    LOG --> MERGE
    MERGE --> MAN["Immutable manifest / version"]
    MAN --> PART["Batch Partitioner"]
    PART --> WORK["Workers"]
~~~

Exact mechanics for obtaining a consistent snapshot and log position **depend on the DB, connector, isolation level, and CDC protocol**. Never grab `MAX(id)` plus a Kafka offset and assume you have an atomic point-in-time snapshot; transactions committing right around the cut can be missed or duplicated.

### Multiple Databases or File Sources

A job joining CRM, billing, and inventory data may lack a shared transaction. Choose deliberately:

- **Eventually consistent business snapshot:** each source carries its own version; the manifest records a version vector and business-approved reconciliation rules.
- **Temporal as-of snapshot:** all sources support time travel/versioned reads at an agreed timestamp.
- **Validated materialization:** copy into staging, verify completeness, and flip `READY` only once invariants pass.
- **Compensation/reconciliation:** when no shared point in time exists, accept detecting and reconciling discrepancies downstream.

The key is **documenting the consistency contract explicitly**, never claiming stronger guarantees than the infrastructure actually provides.

## 14. Local vs. Remote Partitioning: How Do Snapshots Help?

With **local partitioning**, manager and workers share one JVM; each worker receives a range and reads the stable snapshot table. With **remote partitioning**, workers run on separate JVMs/hosts while sharing the exact same manifest and `snapshotId`.

| Question | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Where does the reader run? | Worker threads in the same JVM | Separate worker JVMs/processes |
| Snapshot source | Shared DB/storage or datasource | Must be reachable over network/ACLs from every worker |
| Boundaries | `StepExecutionContext` per partition | Same logic, metadata/transport over network |
| Checkpoints | Per `StepExecution` | Per `StepExecution` and shared repository/protocol |
| Failure | One JVM crash affects all local workers | Worker loses network/ACK/reply; requires ownership/recovery |
| Bottleneck | Single-node CPU/DB/memory | Shared DB/metadata/network/broker across the cluster |
| Snapshot immutability | Mandatory per contract | Even more critical since workers may restart on different hosts |

A stable snapshot enables **accurate retries/restarts on identical data**, yet does not merge worker transactions into one global transaction. Worker A's committed chunk never rolls back automatically when worker B fails.

### Is Remote Chunking Different?

In **remote chunking**, the manager normally owns the `ItemReader` and dispatches **chunk items** to workers via a broker. The manager's reader snapshot must still stay stable across restarts, yet **workers do not read a partition range themselves** as they do in remote partitioning.

If chunk payloads contain sensitive data or are huge, consider switching to remote partitioning or a reference-based design when the source allows. Never shove full snapshot data into `ExecutionContext` or broker messages when passing source references suffices.

## 15. Sizing Storage and Performance Before Locking a Snapshot

A physical snapshot adds **capture + storage + re-read** costs. Factor those into target throughput instead of measuring only worker execution time.

Suppose:

- 10,000,000 records.
- Average 1 KiB/record payload in the snapshot (purely hypothetical size).
- Actual snapshot copy speed of `15,000 records/s`.
- Four workers, each capable of `4,000 records/s` uncontended.
- Business DB writer capped at `11,000 records/s` system-wide.

~~~text
Ideal snapshot payload size:
10,000,000 × 1 KiB ≈ 9.54 GiB

Capture time:
10,000,000 / 15,000 ≈ 667 seconds ≈ 11.1 minutes

Ideal worker capacity:
4 × 4,000 = 16,000 records/s

Actual worker throughput capped by DB:
min(16,000, 11,000) = 11,000 records/s

Processing time:
10,000,000 / 11,000 ≈ 909 seconds ≈ 15.2 minutes

If capture and processing are sequential:
Total ≈ 11.1 + 15.2 ≈ 26.3 minutes
~~~

These figures are **hypothetical sizing math**, not a Spring Batch benchmark. Real disk footprint also includes indexes, tuple/page overhead, WAL, replication, backups, object metadata, and multiple snapshots awaiting restart retention. Keep multiple concurrent snapshots and long retention in your capacity budget.

### Bottlenecks to Measure

| Component | Measurements | Signals to watch |
| --- | --- | --- |
| Capture | Rows/s, isolation waits, WAL/IO, TX age | Overly long transaction impacting source DB |
| Snapshot storage | Size, read IOPS, scan latency, index hit rate | Four concurrent workers saturating I/O |
| Partitioning | Records/bytes per range, duration/skew | One partition holding most of the data |
| Worker | CPU, heap, GC, read/write counts, chunk p95 | CPU-bound worker or GC pauses |
| JDBC pool | Active, pending, acquisition wait | Multi-process workers exhausting DB connections |
| Business DB | Commit latency, deadlocks, lock waits | Writer at ceiling; adding workers yields zero gain |
| JobRepository | Metadata write latency, step count | Too many partitions/chunk checkpoint churn |
| Business result | Unique keys/s, missing/duplicate/version mismatches | Technical throughput masking wrong results |

**Scaling lesson:** if snapshot capture takes 50 minutes while parallel processing takes 10 minutes, cutting worker time from 10 to 5 minutes only trims total time from 60 to 55 minutes. Measure **the end-to-end critical path**, including capture, validation, processing, and reconciliation.

### Chunk Size and Checkpoint Overhead

Chunk size 100 checkpoints frequently while increasing transaction/metadata overhead; chunk size 2,000 cuts commits while increasing rollback/retry work and heap usage. No single value fits every DB and payload. Benchmark with real snapshots and injected faults rather than tuning strictly for error-free records/s.

## 16. Security and Snapshot Lifecycle

Materialized snapshots often hold **a full copy of personal or financial data**, expanding blast radius if retention and permissions are lax.

- **Source permissions:** only the capture process has permission to read source and write snapshots; workers usually need read-only access to snapshots.
- **Target permissions:** writers write only to assigned output targets without admin credentials.
- **Encryption:** protect storage/backups at rest and connections in transit per policy; never log sensitive payloads.
- **Least data:** if you only need IDs and source versions, omit extra PII columns from the snapshot.
- **No secrets:** `ExecutionContext` and manifests must never store tokens, passwords, long-lived signed URLs, or sensitive blobs.
- **Remote worker access:** every JVM must resolve the exact snapshot from shared storage; never send ephemeral local paths invisible to other hosts.
- **Retention:** retain snapshots long enough for restarts and reconciliation; purge cleanly once obligations end, including backups and derived artifacts.
- **Audit:** track who flipped `READY`, modified policies, accessed snapshots, or deleted data.
- **Immutability enforcement:** DB permissions, append-only/versioned objects, or policies/triggers; a `READY` flag alone does not block manual edits.
- **Snapshot classification:** test data must be synthetic or policy-sanitized—never copy production snapshots straight into staging.

A snapshot whose version disappeared or was altered mid-run must never continue as though it were immutable. Failing loudly and reconciling is far safer than reading newer content under an old checkpoint.

## 17. Common Pitfalls to Avoid

| Anti-pattern | Consequence | Safe design |
| --- | --- | --- |
| Locking only `MAX(id)` and calling it a full snapshot | Updates, deletes, and late commits skew scope | Prove append-only or materialize/version the source |
| Using `updated_at < cutoff` on a mutable table | Updates push rows out; clock skew/backdates | Use temporal/CDC or immutable snapshots |
| Workers running `SELECT MAX(id)` independently | Each worker sees a different scope | Freeze one manifest before fan-out |
| Marking snapshot `READY` before copy finishes | Workers read incomplete data | Run validation/publish as the final protocol step |
| Allowing `UPDATE` on snapshot rows after `READY` | Checkpoint resumes into mutated payload | Enforce permissions/immutability |
| Generating UUID/timestamp partition names | Cannot map back to restart metadata | Deterministic names persisted in manifest |
| Changing grid/range on restart of same `JobInstance` | Checkpoints point into wrong slices | Preserve old mapping or start a controlled new run |
| Using `BETWEEN` across adjacent inclusive bounds | Boundary records processed twice | Use `[start,endExclusive)` |
| Using offset paging on mutating sources | Pages shift mid-read | Immutable snapshot and deterministic ordering |
| Assuming `@StepScope` makes beans thread-safe | Multiple threads in one `StepExecution` still share beans | Distinguish partitioning from multi-threaded steps |
| Storing entire records in `ExecutionContext` | Bloat metadata and slow serialization | Store only compact snapshot/range/checkpoint keys |
| Deleting snapshots as soon as the manager fails | Prevents restarts and breaks reconciliation | Tie retention to `JobInstance` lifecycle |
| Business DB commits before checkpoint saves | Item replays duplicate side effects | Idempotent writer/ledger/outbox |
| Adding workers once the DB hits its ceiling | Locks, I/O, and timeouts spike | Tune DB and data layout first |
| Assuming `writeCount` equals unique business effects | Retries/upserts skew counts | Reconcile by business keys |
| Holding MVCC transactions open for hours unmeasured | Bloat, resource/connection pressure | Materialize early or use dedicated snapshot protocols |

## 18. Testing Correctness and Fault Injection

Before shipping snapshot partitioning to production, test **scope**, **versions**, and **recoverability**:

1. **Initial snapshot:** capture a standard dataset, create `snapshotId`, verify `BUILDING → READY` transitions only after validation.
2. **Inserts during capture:** on staging, run inserts straddling the DB snapshot point; verify membership matches the isolation contract.
3. **Source updates and deletes while workers run:** outputs must reflect the **materialized snapshot**, not live mutations.
4. **Capture transaction rollback:** inject failure before `READY`; failed snapshots must never appear ready.
5. **Multi-transaction copy:** fail one copy segment; block manager launch until all segments and checksums/counts pass.
6. **Range boundaries:** records at `endExclusive` belong strictly to the next partition; sparse IDs still process cleanly.
7. **Coverage/disjointness:** verify both range row counts and assignment joins for missing/duplicate keys.
8. **Partition skew:** concentrate 80% of records in one range; measure critical path and test quantile-split manifests.
9. **Late binding:** each `@StepScope` reader reads strictly its assigned snapshot/range.
10. **Crash before chunk commit:** worker rolls back uncommitted chunk and resumes cleanly.
11. **Crash after business commit before checkpoint:** replay produces zero duplicate effects.
12. **Restart same `JobInstance`:** completed partitions are skipped; failed partitions resume on **the exact same snapshot and bounds**.
13. **Reprocess new instance:** enforce explicit business contracts; prevent unintended duplicates against prior runs.
14. **Remote worker failure:** replacement worker on another host accesses exact snapshot/version without relying on ephemeral local files.
15. **Snapshot retention:** restart after a long delay; verify cleanup has not deleted still-needed snapshots.
16. **Security:** workers read only assigned snapshots/resources; logs, brokers, and metadata leak no unnecessary secrets/PII.
17. **Load test:** sweep workers 1 → 2 → 4 → 8, tracking useful throughput, DB IO/locks/connections, `JobRepository`, and RTO.
18. **Reconciliation:** compare key sets, versions, and payloads between snapshot and output per business invariants.

**One mandatory test:** run the job, let one partition reach `COMPLETED` and one reach `FAILED`, mutate a source record outside the snapshot, then restart. If post-restart output changes to match the mutated live source, your system **lacks contract-compliant snapshot isolation**.

## 19. Reconciling Results by Data, Not Just Status

For our snapshot-to-result-table copy example, the final questions are:

- Are any snapshot records **missing** from the output?
- Are any output records **not in the snapshot**?
- Do any records share the right ID yet hold **the wrong version or payload**?
- Were any external non-table side effects duplicated or missed?

### Missing Keys

~~~sql
SELECT id
FROM batch_snapshot_order
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT id
FROM batch_order_result
WHERE snapshot_id = :snapshotId;
~~~

### Extra Keys

~~~sql
SELECT id
FROM batch_order_result
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT id
FROM batch_snapshot_order
WHERE snapshot_id = :snapshotId;
~~~

### Mismatched Version or Payload

~~~sql
SELECT s.id
FROM batch_snapshot_order s
JOIN batch_order_result r
  ON r.snapshot_id = s.snapshot_id
 AND r.id = s.id
WHERE s.snapshot_id = :snapshotId
  AND (
      r.source_version IS DISTINCT FROM s.source_version
      OR r.payload IS DISTINCT FROM s.payload
  );
~~~

Expect **0 rows** across all three checks when business semantics require exact version/payload copies. If a valid processor transforms or filters items, reconcile against expected outputs per business rules rather than raw inputs.

### Metadata Is an Audit Trail, Not Absolute Proof

`BATCH_STEP_EXECUTION` shows which partitions ran, statuses, `readCount`, `writeCount`, and commit counts. Yet `writeCount` does not always equal final affected rows when writers use `UPSERT`, skips, filters, retries, or external side effects. Metadata serves diagnostics and restarts; **business reconciliation proves output correctness**.

## 20. Runbook for Snapshot or Partition Drift

When you detect a partition reading out of scope, a mutated snapshot, or a broken restart, follow this sequence:

1. **Contain:** identify `snapshotId`, `JobInstance`, job/step execution IDs, partition names, and running workers.
2. **Pause new dispatches safely;** ensure two owners never write concurrently during investigation.
3. **Inspect manifest and state:** is the snapshot validly `READY`, are rows and versions intact, did boundaries shift?
4. **Trace provenance:** audit who/what wrote the snapshot, capture transactions, checksums/versions, and object retention.
5. **Protect committed outputs:** never delete outputs or `BATCH_*` tables just to "try running again."
6. **Reconcile:** identify processed, missing, duplicate, or version-mismatched records; classify external side effects.
7. **Confirm old workers stopped** after network timeouts or lease expirations so zombie owners stop writing.
8. **Assess recoverability:** can the exact snapshot be restored from backups/versioned storage and resumed with old checkpoints?
9. **If unrecoverable:** plan a new `JobInstance` reprocessing run with a fresh snapshot ID, idempotent writer, and reconciliation—never fake resuming from broken checkpoints.
10. **Remediate and prevent:** add immutability enforcement, pre-`READY` validation, restart regression tests, and alerts on source/version drift.

### Cleanup Warning

An `EXPIRED` snapshot must no longer be active input; transition to this state under lifecycle policies only after confirming no job, restart, or reconciliation depends on it. Physical deletion may require coordinating with backup retention and compliance rules. Never base GC solely on "latest job status != FAILED," because failed jobs specifically **need** their snapshots to restart.

## 21. Scenario Exercise

A system has a continuously updated `source_order` table and must aggregate **6 million orders before 06:00**. The team proposes:

- **A:** At 02:00 query `MAX(id)` and split ID ranges. Workers read `source_order` directly regardless of updates/deletes through 06:00.
- **B:** Snapshot the list of order IDs into a manifest, while workers still read the latest `payload` from `source_order`.
- **C:** Materialize `(snapshotId,id,source_version,payload)` into an immutable snapshot via consistent capture; validate manifest/partitions, mark `READY`, then run workers on locked bounds.
- **D:** Use a proven temporal/CDC mechanism with as-of versions, letting workers read a logical snapshot at that version without copying full payloads.

During run C:

~~~text
snapshotId = snap-20261125-01
partition0000 = [1, 1500001)
partition0001 = [1500001, 3000001)
partition0002 = [3000001, 4500001)
partition0003 = [4500001, 6000001)

Before failure:
  partition0000  COMPLETED
  partition0001  COMPLETED
  partition0002  FAILED after 90 committed chunks
  partition0003  STARTED, worker JVM killed
~~~

While the job is stopped, `source_order.id=3_200_000` is updated from version 1 to version 2, while C's snapshot table still holds version 1.

**Questions:**

1. Does A guarantee both stable membership and stable content? Why or why not?
2. Which aspect did B solve and which aspect is it still missing?
3. Which invariants must C verify before transitioning to `READY`?
4. When restarting C with the identifying `snapshotId`, which version must `id=3_200_000` use?
5. If the manager changes `partition0002` to `[3000001, 5000001)` on restart, what can go wrong?
6. If the writer runs `daily_total = daily_total + amount`, are chunk replays safe?
7. Under what conditions can D avoid physical copying? Can it rely solely on a timestamp column on a mutable table?
8. Suppose capture takes 12 minutes, DB-bound workers take 20 minutes, and reconciliation takes 3 minutes. What is the sequential end-to-end total?
9. If the snapshot contains PII, what controls does materializing an extra copy require?

### Suggested Answers

- **(1)** No. `MAX(id)` only adds a filter bound; it does not prevent updates, deletes, or late commits of smaller IDs.
- **(2)** B freezes ID membership but not content/version; workers can still process payloads from mixed points in time.
- **(3)** Complete records for the business window, stable content versions, partition coverage/disjointness, matching expected counts/checksums, and publishing `READY` only after validation.
- **(4)** Version **1**, which is inside snapshot C; processing version 2 belongs to a new job or an intentional delta/backfill.
- **(5)** `partition0002`'s old checkpoint points to the old range; the new range overlaps `partition0003` and risks omissions or duplicate writes.
- **(6)** No. You need partial aggregates + merge, an operation ledger, or another idempotent write design.
- **(7)** D requires a source supporting consistent temporal/CDC versioning and explicit protocols; a bare mutable timestamp column is insufficient.
- **(8)** `12 + 20 + 3 = 35 minutes`, excluding additional overhead.
- **(9)** Least privilege, encryption, auditing, retention/cleanup, avoiding payload logging, and strict remote-worker access controls.

## Pre-Production Design Checklist

- [ ] Clearly defined **membership + version/content** of the snapshot per business rules.
- [ ] Chose materialized snapshot, versioned files, temporal/CDC, or watermark with proven guarantees.
- [ ] `READY` is published only after inputs, manifest, and partition mappings are complete and validated.
- [ ] Snapshot ID is an identifying `JobParameter` and partition mappings **never change** on restart.
- [ ] Workers receive compact `StepExecutionContext`s and read immutable data via `@StepScope`.
- [ ] Ranges never overlap, cover the source fully, and use deterministic `ORDER BY`.
- [ ] Reader/checkpoints and idempotent writers are tested via mid-commit crashes.
- [ ] Remote workers have permission to read the exact snapshot version; brokers do not haul whole payloads unnecessarily.
- [ ] Storage, I/O, WAL, and connection budgets cover both capture and processing.
- [ ] Snapshots holding sensitive data enforce retention, access controls, encryption, and auditing.
- [ ] Metrics track per-snapshot/partition progress, query/DB bottlenecks, restart latency, and useful business throughput.
- [ ] Full reconciliation covers keys/versions/payloads with clear failure/reprocessing runbooks.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): local/remote partitioning, `Partitioner`, `StepExecution`, and `@StepScope`.
- [Spring Batch 5.2 – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): manager/worker configuration and Spring Batch 5.x APIs.
- [Spring Batch – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): `ItemStream`, cursors, and checkpoints.
- [Spring Batch – Restarting Jobs](https://docs.spring.io/spring-batch/reference/job.html): job lifecycle, parameters, and restarts.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction snapshots, `READ COMMITTED`, and `REPEATABLE READ`.
- [PostgreSQL – MVCC Introduction](https://www.postgresql.org/docs/current/mvcc-intro.html): reading consistent data within a transaction.
- [PostgreSQL – Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): backups/WAL and data recovery.
- [Debezium Documentation](https://debezium.io/documentation/): CDC and connector snapshot workflows.
- [Spring Batch – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): distributing workers via messaging when scaling out.

## Key Takeaway

**A data scope snapshot is an immutable contract specifying which records and which content versions belong to one logical run.** Splitting ID ranges or querying `MAX(id)` alone is insufficient if the source still accepts updates, deletes, or late commits. For large-data Spring Batch jobs, **freeze the snapshot and manifest before fanning out**, deliver bounds via `Partitioner` and `StepExecutionContext`, let `@StepScope` readers scan the exact set, persist checkpoints via `ItemStream`, and write idempotent outputs. Never change the snapshot, partition names, or bounds when restarting the same `JobInstance`. Account for capture cost, storage, source/DB bottlenecks, retention, and output reconciliation: **scaling concurrency is only safe when the exact same job can recover cleanly on the exact same snapshot**.
