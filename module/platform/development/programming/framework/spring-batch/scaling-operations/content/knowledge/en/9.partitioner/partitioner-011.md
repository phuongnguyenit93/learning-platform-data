# Ensuring Non-Overlapping Partitions in Spring Batch

An end-of-day reconciliation system has 24 million transactions. To meet its SLA, the engineering team splits the transaction table into 24 partitions and runs multiple workers concurrently. The job finishes fast and returns `COMPLETED`, yet total monetary amounts in the report exceed source figures. Investigation reveals that two partitions both processed transaction ID 1,000,000 because they used `BETWEEN 1 AND 1000000` and `BETWEEN 1000000 AND 2000000`. One record passed through **two workers**.

Spring Batch does not detect this bug automatically. `Partitioner` only supplies partition names and `ExecutionContext`s; the framework has no visibility into whether the queries or files workers actually read overlap. When scaling from local partitioning to remote partitioning, the bug becomes even harder to trace because multiple JVMs write concurrently to databases, APIs, or message brokers.

The lesson **"Ensuring Non-Overlapping Partitions"** belongs to the **Partitioner** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and selecting architectures matching real resources. The focus here is **designing, proving, and monitoring partition disjointness** while preserving full data coverage and crash recovery.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately state the **coverage**, **disjointness**, **stability**, and **ownership** invariants of a partition plan.
2. Split data using **half-open** intervals `[startInclusive, endExclusive)` to prevent boundary duplicates.
3. Design partitioners by ID, file, business key, hash bucket, and time with clear predicates.
4. Write a Spring Batch 5.2.x `Partitioner` producing `ExecutionContext`s with non-overlapping ranges.
5. Bind `@StepScope` readers to each worker `StepExecution`'s bounds without reading beyond the assigned scope.
6. Recognize bugs from mutating source data, range-expanding joins, unstable keys, duplicate files, and wrong splits on restart.
7. Verify zero duplicates/omissions algorithmically, in SQL, with JUnit, and via crash/restart testing.
8. Distinguish **one record assigned to two partitions** from **one record re-processed due to a retry**.
9. Ensure writers have transactions/idempotency and final data passes reconciliation before publication.
10. Optimize partition counts, concurrency, and load balance without breaking correctness.

## 2. Understanding What "Non-Overlapping" Really Means

First, define the **business dataset** to process. Let `S` be the set of eligible records at a **defined snapshot/cutoff**. `Partitioner` splits `S` into subsets `P_0, P_1, ..., P_{n-1}`.

A valid partition plan requires at least two invariants:

**Coverage — no omissions:**

\[
\bigcup_{i=0}^{n-1} P_i=S
\]

**Disjointness — no overlaps:**

\[
P_i\cap P_j=\varnothing \qquad \text{for all } i\ne j.
\]

Together, these form **exactly-one assignment**:

\[
\forall x\in S:\quad
\sum_{i=0}^{n-1}\mathbf 1[x\in P_i]=1.
\]

In other words, every record in the valid snapshot must belong to **exactly one** partition. No record may be omitted or simultaneously belong to two partitions.

### 2.1. Four Distinct Layers of Correctness

| Layer | Question to Verify | Bug Example |
| --- | --- | --- |
| **Partition assignment** | Is each record assigned to exactly one partition? | Two ranges both include a boundary ID |
| **Read semantics** | Does the query/reader strictly read only its assigned scope? | Context has `maxId` yet SQL omits `id < maxId` |
| **Execution / restart** | Can a partition run twice unintentionally? | Old worker keeps writing while restarted worker runs |
| **Business effects** | Do retries/chunk rollbacks duplicate side effects? | `balance = balance + amount` executes again |

**Non-overlapping partitions do not equal exactly-once processing.** Even if every record is assigned to only one partition, that partition's chunk can still retry after rollback, a worker can crash, or a remote request can be redelivered. You must protect **two independent layers**: a non-overlapping partition plan **and** replay-safe writers.

### 2.2. Record Definitions Must Be Consistent

If the input is a `transaction_event` table, an event ID may be the unit of processing. Yet if business logic produces **one result per account**, a single account can have multiple events in the period; placing events of one account into two different partitions satisfies event-ID disjointness while still causing write contention on the **same account**.

Choose the partitioning unit according to the invariant you need to protect:

- By `event_id` when events are independent and writers are idempotent per event.
- By `account_id` when all events for an account must apply in order.
- By `tenant_id` when tenant isolation or rate limits are required.
- By file/object ID when each file is an independent snapshot with an immutable checksum.
- By time bucket when events route under **one consistent timezone and cutoff rule**.

Define the unit before picking the splitting algorithm; **do not merely check that ID ranges look neat arithmetically**.

## 3. Why Doesn't Spring Batch Automatically Check for Overlapping Ranges?

In Spring Batch partitioning:

1. `Partitioner.partition(int gridSize)` returns a `Map<String, ExecutionContext>`.
2. `StepExecutionSplitter` creates or restores worker `StepExecution`s by name.
3. `PartitionHandler` runs worker steps in the same JVM or remotely.
4. Each worker receives its context and **decides for itself which query/file/key to read**.

~~~mermaid
flowchart LR
    S[("Source snapshot S")] --> P["Partitioner<br/>creates context + name"]
    P --> M["Manager PartitionStep"]
    M --> H["PartitionHandler"]
    H --> A["workerStep:range-00<br/>[1, 100000)"]
    H --> B["workerStep:range-01<br/>[100000, 200000)"]
    H --> C["workerStep:range-02<br/>[200000, 300000)"]
    A --> O[("Output")]
    B --> O
    C --> O
    M --> R[("JobRepository")]
    A --> R
    B --> R
    C --> R
~~~

`ExecutionContext` holds application-defined data; Spring Batch does not parse SQL, detect whether two files contain identical data, or know business uniqueness constraints across two writers.

Suppose two partitions receive contexts:

~~~text
range-00: startInclusive=1,       endExclusive=100000
range-01: startInclusive=100000,  endExclusive=200000
~~~

Yet if the reader uses `WHERE id BETWEEN :startInclusive AND :endExclusive`, **both partitions still overlap on ID 100000**, because `BETWEEN` is inclusive on both ends. The framework cannot rewrite that SQL; correctness lies in both the partitioner **and** reader design.

## 4. Half-Open Intervals Eliminate Boundary Duplicates

A safe, composable representation is:

\[
P_i=[a_i,b_i)=\{x\mid a_i\le x<b_i\}
\]

Each partition includes its lower bound `a_i` and **excludes** its upper bound `b_i`.

Example processing IDs `1..300000`:

| Key | `startInclusive` | `endExclusive` | Last Record If Integer IDs |
| --- | ---: | ---: | ---: |
| `range-00` | 1 | 100001 | 100000 |
| `range-01` | 100001 | 200001 | 200000 |
| `range-02` | 200001 | 300001 | 300000 |

Reader predicate:

~~~sql
SELECT event_id, amount
FROM transaction_event
WHERE event_id >= :startInclusive
  AND event_id <  :endExclusive
ORDER BY event_id;
~~~

Now ID 100001 belongs strictly to `range-01`; `range-00` stops **before** that ID. No `+1`/`-1` adjustments are needed inside each worker's SQL predicate.

### 4.1. Invariants of a Contiguous Range Sequence

To cover IDs in `[L,U)`, a valid range sequence must satisfy:

1. Each range is valid: `a_i < b_i`.
2. First range: `a_0=L`.
3. Last range: `b_{n-1}=U`.
4. Sorted ranges meet exactly: `b_i=a_{i+1}`.
5. No join or secondary query widens `[a_i,b_i)`.

If `b_i > a_{i+1}`, there is an **overlap**; if `b_i < a_{i+1}`, there is a **gap**. If an ID region genuinely has no records, an arithmetic gap does not necessarily drop data; still, a plan covering the entire `[L,U)` domain is easier to verify when sources can emit new IDs.

### 4.2. Never Arbitrarily Swap Half-Open for BETWEEN

~~~sql
-- WRONG if endExclusive belongs to the next range:
WHERE event_id BETWEEN :startInclusive AND :endExclusive
~~~

~~~sql
-- RIGHT for [startInclusive, endExclusive):
WHERE event_id >= :startInclusive
  AND event_id <  :endExclusive
~~~

If a system mandates `BETWEEN`, represent contexts with `minInclusive` and `maxInclusive`, ensuring the next partition starts after the previous `maxInclusive`. Never mix the two conventions in the same pipeline.

### 4.3. Beware of Arithmetic Overflow

When designing ranges with `long`, `maxId + 1` can overflow at `Long.MAX_VALUE`. If the domain can reach `long`'s upper bound, use a boundary type capable of representing a higher sentinel (e.g., `BigInteger` or custom composite bounds), or choose comparisons and domains that do not require adding 1.

Never use `Math.abs(hashCode)` for bucketing because `Math.abs(Integer.MIN_VALUE)` stays negative. Use `Math.floorMod` with a positive bucket count and a deterministic hash algorithm.

## 5. Java Code: Partitioner Splitting Non-Overlapping Ranges

Here is a **Spring Batch 5.2.x, Java 17+** example creating `P` ranges from a snapshot with ID domain `[startInclusive, endExclusive)`. The partition count is fixed by the **`JobInstance`'s partition plan**; `gridSize` is treated as a hint and intentionally does not alter the finalized plan.

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class StableRangePartitioner implements Partitioner {

    private final long startInclusive;
    private final long endExclusive;
    private final int partitionCount;

    public StableRangePartitioner(
            long startInclusive,
            long endExclusive,
            int partitionCount) {

        long span = Math.subtractExact(endExclusive, startInclusive);
        if (span <= 0) {
            throw new IllegalArgumentException("Empty/invalid ID interval");
        }
        if (partitionCount <= 0 || span < partitionCount) {
            throw new IllegalArgumentException(
                    "Must have 1..span non-empty partitions");
        }

        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
        this.partitionCount = partitionCount;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        long span = Math.subtractExact(endExclusive, startInclusive);
        long baseWidth = span / partitionCount;
        long remainder = span % partitionCount;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long cursor = startInclusive;

        for (int i = 0; i < partitionCount; i++) {
            // Distribute remainder IDs into the earliest ranges.
            long width = baseWidth + (i < remainder ? 1L : 0L);
            long next = Math.addExact(cursor, width);

            ExecutionContext ctx = new ExecutionContext();
            ctx.putLong("startInclusive", cursor);
            ctx.putLong("endExclusive", next);

            String partitionKey = String.format(
                    Locale.ROOT, "range-%04d", i);
            result.put(partitionKey, ctx);

            cursor = next;
        }

        if (cursor != endExclusive) {
            throw new IllegalStateException("Coverage mismatch");
        }
        return result;
    }
}
~~~

### 5.1. Usage

~~~java
Partitioner partitioner =
        new StableRangePartitioner(1L, 300_001L, 3);

Map<String, ExecutionContext> parts =
        partitioner.partition(3);

// range-0000: [1,      100001)
// range-0001: [100001, 200001)
// range-0002: [200001, 300001)
~~~

This example has 300,000 integer ID values in the domain and three equal partitions: `baseWidth=100000`, `remainder=0`. With 10 IDs split into 3 partitions, sizes are 4, 3, and 3—with zero gaps or overlapping boundaries.

### 5.2. Why Is This Code Arithmetically Safe?

- `Math.subtractExact` catches overflow when computing domain span.
- `partitionCount` never exceeds `span`, avoiding empty ranges in this example.
- `Math.addExact` catches overflow when computing the next upper bound.
- Ranges are built sequentially from `cursor`, so the previous range's `endExclusive` equals the next range's `startInclusive`.
- Partition names `range-%04d` stay stable when **snapshot bounds and `partitionCount` stay fixed**.
- No shared mutable counter across workers; the partitioner only produces **domain-describing contexts**.
- `LinkedHashMap` preserves deterministic order for readable logs, without using Map iteration order as checkpoint identity; the **key** is the identity.

**Scope of applicability:** this code verifies arithmetic coverage over `[startInclusive,endExclusive)`. It does not know whether records exist outside the range, whether rows were inserted/edited post-snapshot, or whether two distinct rows share a business key. Add source predicates and reconciliation.

### 5.3. When gridSize Changes

`gridSize` can be passed by the manager as a partition count hint; in the example above, `partitionCount` is part of the **finalized plan**. This prevents generating new identities during a restart of the same `JobInstance`.

If you want to use `gridSize` to pick `P` on the **initial run**, compute `P` before starting the `JobInstance`, persist `P` and the ID bounds in the `JobInstance`'s manifest/snapshot, and reuse that exact `P` on restart. Never let changes in worker JVMs or thread pools alter historical names/ranges.

## 6. Worker Readers Must Enforce Their Assigned Boundaries

Even a flawless partitioner fails if a worker queries wrongly or drops a filter.

### 6.1. JdbcCursorItemReader with StepScope

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcCursorItemReader<EventRow> eventRangeReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['startInclusive']}")
                Long startInclusive,
        @Value("#{stepExecutionContext['endExclusive']}")
                Long endExclusive,
        @Value("#{jobParameters['snapshotId']}")
                String snapshotId) {

    return new JdbcCursorItemReaderBuilder<EventRow>()
            .name("eventRangeReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT event_id, account_id, amount
                 FROM event_snapshot
                 WHERE snapshot_id = ?
                   AND event_id >= ?
                   AND event_id < ?
                 ORDER BY event_id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, snapshotId);
                ps.setLong(2, startInclusive);
                ps.setLong(3, endExclusive);
            })
            .rowMapper((rs, rowNum) -> new EventRow(
                    rs.getLong("event_id"),
                    rs.getLong("account_id"),
                    rs.getBigDecimal("amount")))
            .fetchSize(500)
            .saveState(true)
            .build();
}
~~~

`EventRow` is an application-defined record/class. `event_snapshot` is an immutable snapshot table keyed by `snapshot_id`, with `event_id` unique within each snapshot. The code is a **reader configuration fragment**, not a standalone application; `DataSource`, transactions, and Spring Batch infrastructure are configured elsewhere.

**Key takeaways:**

- `@StepScope` creates the reader bean per **worker `StepExecution`**, suitable for both local and remote partitioning.
- The reader must apply both `startInclusive` and `endExclusive`; omitting either creates overlaps even when contexts are accurate.
- `snapshot_id` prevents this worker from reading data from other cycles when the table holds multiple snapshots.
- `ORDER BY event_id` on a unique key gives checkpoints/cursors deterministic ordering.
- `saveState(true)` allows the reader to persist restart state when the framework properly manages the `ItemStream` lifecycle.
- If a `StepExecution` re-runs on another JVM, the reader can rely on the context in `JobRepository` and the shared source snapshot.

`@StepScope` does not solve a singleton writer using a shared mutable buffer. Nor does it guarantee reader retries/restarts never redeliver an item: transactions and idempotent writers are required.

### 6.2. Expanding SQL with Joins Can Alter Record Semantics

Suppose each event joins with multiple `event_tag` rows:

~~~sql
SELECT e.event_id, t.tag_id
FROM event_snapshot e
JOIN event_tag t ON t.event_id = e.event_id
WHERE e.snapshot_id = :snapshotId
  AND e.event_id >= :startInclusive
  AND e.event_id < :endExclusive;
~~~

The query still reads no **event IDs outside the range**, yet an event with three tags produces three **result rows**. This is **not a cross-partition overlap**; it is join fan-out. If the writer expects one output per event, aggregate first or change the data model. Distinguish **logical-identity duplication** from joins vs. **the same record entering two partitions**.

## 7. File Partitioning: Identity Disjointness vs. Content Disjointness

A file-based partitioner typically assigns **each file URI or file ID** to a worker. This holds when:

1. A snapshot manifest lists each **physical source shard** exactly once.
2. The same shard never appears under two different URIs/aliases if they contain data needing deduplication.
3. Files are immutable by checksum/version, especially across retries/restarts.
4. Workers strictly read only files assigned to their partition.
5. When a logical partition spans multiple files, no file belongs to two logical partitions.

Valid manifest example:

~~~text
group-000 -> [file-A.csv, file-B.csv]
group-001 -> [file-C.csv, file-D.csv]
group-002 -> [file-E.csv]
~~~

Invalid:

~~~text
group-000 -> [file-A.csv, file-B.csv]
group-001 -> [file-B.csv, file-C.csv]   // file-B belongs to two groups
~~~

If `file-B` holds 200,000 lines, every line in it can be processed twice.

### 7.1. Does a URI Guarantee Unique Data Identity?

Not necessarily. Object storage can hold two different object URIs with identical content; a file can be mounted via two paths; a file can be split/resaved and ingested again. Define the canonical **unit of uniqueness** for the business:

- When ingesting by **object identity**, the key can be `bucket + objectKey + versionId`.
- When ingesting by **source event identity**, check `event_id` across all files.
- When a file is a re-exported snapshot of the same data, enforce an ingest-run/snapshot policy to avoid re-ingesting earlier periods.

Checksums verify content and flag duplicate candidates, yet **two files with identical checksums should not always have one dropped** if business rules treat them as two legitimate documents. Define a clear business policy.

### 7.2. Coalescing Many Small Files

When there are many tiny files, coalescing them into logical partitions cuts `StepExecution` overhead. Coalescing must never place a file in two groups, and multi-file readers must checkpoint **file index + offset** accurately. Persist an immutable group manifest instead of having workers list a "latest" directory at runtime.

## 8. Business-Key and Hash-Bucket Partitioning

ID ranges are not always suitable. If records sharing the same `account_id` must be processed sequentially inside one worker, partitioning by **account hash bucket** prevents two workers from updating the same account simultaneously.

Conceptual rule:

\[
\operatorname{bucket}(k)
=\operatorname{floorMod}(H(k),B)
\]

With a fixed `B > 0`, every key `k` maps to **exactly one** bucket from `0` to `B-1`.

~~~java
public final class AccountRouter {
    private final int bucketCount;

    public AccountRouter(int bucketCount) {
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("bucketCount > 0 required");
        }
        this.bucketCount = bucketCount;
    }

    public int bucketFor(String accountKey) {
        if (accountKey == null) {
            throw new IllegalArgumentException("accountKey required");
        }

        // Java String.hashCode is deterministic.
        // Production must version key normalization and the hash algorithm.
        return Math.floorMod(accountKey.hashCode(), bucketCount);
    }
}
~~~

**Never use** `Math.abs(hashCode) % B` because `Math.abs(Integer.MIN_VALUE)` remains negative. Hash collisions between two distinct accounts are normal: two accounts may share a bucket; what must hold is that **no single account ever lands in two different buckets** within a partition plan.

### 8.1. Pitfalls That Cause Hash Partitions to Overlap or Misroute

- Manager calls `accountKey.trim().toLowerCase()`, while a worker uses the raw unnormalized key.
- One service uses Java `String.hashCode`, another uses MurmurHash under the same "hash bucket" name.
- One worker runs with `B=16`, while a newly deployed worker runs with `B=32`.
- Account IDs mutate or have aliases during processing.
- Worker SQL omits the bucket filter and reads the whole table.
- Components read different source data snapshots, routing the same record across two plan versions.

Use **one versioned hash algorithm, one encoding/normalization standard, and one `B` value for the same snapshot**, persisted in the manifest/`JobParameters`. If SQL filters cannot reliably replicate Java's exact hash function, materialize an `account_id → bucket_id` staging table at snapshot time.

### 8.2. Tenant and Composite-Key Partitioning

A record may be identified by `(tenant_id, event_id)` rather than `event_id` alone. If two tenants both have `event_id=42`, never deduplicate system-wide on bare `event_id`.

Example:

~~~sql
SELECT tenant_id, event_id, amount
FROM event_snapshot
WHERE snapshot_id = :snapshotId
  AND tenant_id = :tenantId
  AND event_id >= :startInclusive
  AND event_id < :endExclusive;
~~~

Here the partition identity might be `tenant-007-range-03`; coverage and disjointness are verified on the snapshot's **composite key**.

## 9. Time-Based Partitioning and Boundary Bugs

For timestamped event data, use half-open time intervals:

\[
[t_0,t_1),\ [t_1,t_2),\ [t_2,t_3)
\]

Example processing three consecutive hours:

~~~sql
SELECT event_id, occurred_at
FROM event_snapshot
WHERE occurred_at >= :windowStartUtc
  AND occurred_at <  :windowEndUtc
  AND snapshot_id = :snapshotId;
~~~

Store and compare timestamps in `Instant`/UTC. Business timezones like `Asia/Ho_Chi_Minh` should only be used consistently to compute **business dates/cutoffs** before converting to `Instant`. In DST regions, a business day can last 23 or 25 hours; never blindly slice into 24 "wall-clock hour" blocks while ignoring skipped or repeated hours.

### 9.1. Event Time and Ingestion Time Are Not Interchangeable

If Day D is defined by `occurred_at` while the partitioner slices by `ingested_at`, a late event can land in a different processing cycle. Ingestion-time windows remain non-overlapping, yet **coverage by business event time** becomes wrong.

Lock down:

- Which timestamp defines the unit of data to process.
- Which windows and cutoffs are immutable for the snapshot.
- Whether late-arriving events go to reprocessing or the next cycle per policy.
- How corrections update outputs without letting older records overwrite newer ones.

## 10. An Immutable Snapshot Is the Foundational Prerequisite

Suppose the partitioner computes `MIN(id)` and `MAX(id)` at 00:30, and workers run from 00:30 to 04:00 while the source keeps inserting, updating, and deleting rows.

Even when **arithmetic ranges do not overlap**, processing still fails to match a **consistent logical snapshot**:

- A late-inserted record whose ID falls into an already-completed range is missed.
- A record deleted or changing status before its worker reads disappears from the expected set.
- A record updated between two queries yields results inconsistent with the cutoff state.
- A restarted partition re-queries a mutated table, making row/cursor checkpoints wrong.

**`updated_at <= cutoff` alone does not guarantee an immutable snapshot** if records can be retroactively edited or filter eligibility changes while reading. Use one of these proven strategies:

1. **Immutable materialized snapshot/staging** keyed by `snapshot_id`.
2. **Versioned object/file manifest** with checksums confirming finalized sources.
3. **Appropriate database snapshot/transaction isolation** sharing one logical point-in-time view across workers—hard to sustain across multiple independent connections/transactions, so design explicitly.
4. **Immutable event log + watermark** with explicit policies for late events/corrections.
5. **Versioned rows** queried at exact effective version/cutoff.

Never claim "partitions don't overlap so output is exactly-once" when inputs lack a pinned snapshot definition.

## 11. Restarts Must Reuse the Original Partition Plan

Non-overlapping guarantees must hold **across `JobExecution`s of the same `JobInstance`**, not only within a single run.

Initial plan example:

~~~text
JobInstance: dailyImport(snapshot=v42)
  range-0000 => [1,      100001)  COMPLETED
  range-0001 => [100001, 200001)  FAILED
  range-0002 => [200001, 300001)  COMPLETED
~~~

On restart, `SimpleStepExecutionSplitter` uses partition names and `JobRepository` metadata to pick incomplete work. If new code alters partition count or ranges:

~~~text
WRONG on restart of the same JobInstance:
  range-0000 => [1,      75001)
  range-0001 => [75001, 150001)
  range-0002 => [150001,225001)
  range-0003 => [225001,300001)
~~~

What can happen: old range `[1,100001)` already completed, yet new `range-0001` `[75001,150001)` overlaps `[75001,100001)`. If mappings and restart metadata misalign, records get written twice or skipped.

### 11.1. Conditions for Safe Restarts

- Same job name and **identifying `JobParameters`** of the `JobInstance` being recovered.
- Same `snapshotId` and immutable source data.
- Stable worker step name and partition keys.
- Unchanged range/key/file boundary mappings.
- Intact `JobRepository` and `ExecutionContext` for old partitions.
- Reader `ItemStream` with valid checkpoints and deterministic queries.
- Idempotent writer or appropriate transactions/deduplication.
- Old workers stopped, or **fencing/ownership** preventing concurrent execution in remote setups.

**Never bump `run.id` just to resume a failed job**; new identifying parameters create a new `JobInstance` and bypass skipping already-completed partitions.

### 11.2. PartitionNameProvider Is Not an Overlap Fixer

`PartitionNameProvider#getPartitionNames(int gridSize)` lets restarts skip expensive plan recomputation by returning **the names of already-created partitions**. The splitter reads historical contexts from the repository.

However, this interface neither validates query ranges, creates snapshot data, nor detects overlapping partition contents. It is a **name-lookup optimization**, not proof of disjointness.

A solid design persists an immutable partition manifest on the first run:

| `snapshot_id` | `partition_key` | `start_inclusive` | `end_exclusive` | `plan_version` |
| --- | --- | ---: | ---: | --- |
| `v42` | `range-0000` | 1 | 100001 | `ranges-v1` |
| `v42` | `range-0001` | 100001 | 200001 | `ranges-v1` |
| `v42` | `range-0002` | 200001 | 300001 | `ranges-v1` |

On restart, **load the persisted plan** instead of recomputing from current `MAX(id)` or new worker pod counts.

## 12. Preventing Duplicate Writes Even When Splits Are Right

Two types of duplicates are often confused:

1. **Cross-partition duplicates:** the same record falls into two partitions—fix the splitting algorithm and queries.
2. **Replay duplicates:** the same record/chunk inside one partition runs again after rollback, timeout, worker crash, or redelivery—requires transactions/idempotency.

Non-idempotent example:

~~~sql
UPDATE account_balance
SET balance = balance + :delta
WHERE account_id = :accountId;
~~~

If a worker replays the same event, the balance gets credited twice even though the event belonged to only one partition.

Example of a deterministic upsert keyed by event ID and source version:

~~~sql
CREATE TABLE normalized_event (
    event_id BIGINT PRIMARY KEY,
    source_version BIGINT NOT NULL,
    calculated_amount NUMERIC(18, 2) NOT NULL
);

INSERT INTO normalized_event(event_id, source_version, calculated_amount)
VALUES (:eventId, :sourceVersion, :calculatedAmount)
ON CONFLICT (event_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    calculated_amount = EXCLUDED.calculated_amount
WHERE normalized_event.source_version < EXCLUDED.source_version;
~~~

If `event_id` is unique only **within each tenant**, the primary key here must be `(tenant_id,event_id)` and queries/upserts must carry the tenant ID; never apply a single-tenant example blindly to a multi-tenant model.

If conflicting payloads appear at the same version, define conflict alerting or reconciliation; upserts cannot resolve that alone. For side effects outside DB transactions (payment HTTP calls, emails, broker publishes), enforce target idempotency keys, outbox/inbox tables, and matching reconciliation.

### 12.1. Remote Partitioning Carries Duplicate-Execution Risks

The manager sends a `StepExecutionRequest` to worker A. A network glitch hides the outcome from the manager while worker A keeps processing. If a new execution also runs that partition, two processes can execute side effects simultaneously.

`JobRepository` identifies/recovers `StepExecution`s, yet is not a distributed mutex guaranteeing every external action runs once. Enforce worker ownership policies, verify liveness, use fencing tokens if needed, and keep writers idempotent. Never "immediately restart" while a status is still `STARTED` without investigating the old worker first.

## 13. Validating the Partition Plan Before Dispatching

Validate a plan **before dispatching worker tasks**. Doing so is vastly cheaper than auditing millions of rows after bad data has been written.

### 13.1. Validating a Range Sequence in Java

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public record IdRange(
        String key, long startInclusive, long endExclusive) {}

public final class RangePlanValidator {

    public static void requireContiguousNonOverlapping(
            List<IdRange> ranges,
            long expectedStart,
            long expectedEndExclusive) {

        if (ranges.isEmpty() || expectedStart >= expectedEndExclusive) {
            throw new IllegalArgumentException("Invalid plan/domain");
        }

        List<IdRange> sorted = new ArrayList<>(ranges);
        sorted.sort(Comparator
                .comparingLong(IdRange::startInclusive)
                .thenComparingLong(IdRange::endExclusive));

        long cursor = expectedStart;
        for (IdRange range : sorted) {
            if (range.startInclusive() >= range.endExclusive()) {
                throw new IllegalStateException(
                        "Empty range: " + range.key());
            }
            if (range.startInclusive() < cursor) {
                throw new IllegalStateException(
                        "Overlapping range: " + range.key());
            }
            if (range.startInclusive() > cursor) {
                throw new IllegalStateException(
                        "Gap before: " + range.key());
            }
            cursor = range.endExclusive();
        }

        if (cursor != expectedEndExclusive) {
            throw new IllegalStateException("Wrong final boundary");
        }
    }
}
~~~

This checks range contiguity in the **numeric domain**. Production code should also verify unique `partitionKey`s, non-null contexts, valid snapshot data, and handle domains with intentional gaps.

For example, `[1,101)`, `[101,201)` passes; `[1,101)`, `[100,201)` flags an overlap; `[1,101)`, `[102,201)` flags a gap.

### 13.2. SQL to Detect Overlaps and Gaps in a Manifest

Suppose table `batch_partition_plan` has:

~~~sql
CREATE TABLE batch_partition_plan (
    snapshot_id VARCHAR(100) NOT NULL,
    partition_key VARCHAR(100) NOT NULL,
    start_inclusive BIGINT NOT NULL,
    end_exclusive BIGINT NOT NULL,
    PRIMARY KEY(snapshot_id, partition_key),
    CHECK (start_inclusive < end_exclusive)
);
~~~

Query detecting **adjacent** overlaps or gaps:

~~~sql
WITH ordered AS (
    SELECT
        partition_key,
        start_inclusive,
        end_exclusive,
        LAG(end_exclusive) OVER (
            ORDER BY start_inclusive, end_exclusive, partition_key
        ) AS prev_end
    FROM batch_partition_plan
    WHERE snapshot_id = :snapshotId
)
SELECT
    partition_key,
    start_inclusive,
    end_exclusive,
    prev_end,
    CASE
        WHEN prev_end > start_inclusive THEN 'OVERLAP'
        WHEN prev_end < start_inclusive THEN 'GAP'
    END AS issue
FROM ordered
WHERE prev_end IS NOT NULL
  AND prev_end <> start_inclusive;
~~~

An empty result **is not sufficient proof the whole plan is valid**: also verify first/last ranges match the period's domain, no duplicate keys exist, and no rows violate `CHECK`. With nested overlapping intervals, checking only the immediately preceding `LAG(end_exclusive)` can miss an interval enclosed inside an earlier wide interval.

Example:

~~~text
A = [1, 1000)
B = [100, 200)
C = [300, 400)
~~~

At C, B's `LAG(end_exclusive)=200` fails to catch that C still lies inside A. To catch general overlaps, use a **running maximum** over prior upper bounds:

~~~sql
WITH ordered AS (
    SELECT
        partition_key,
        start_inclusive,
        end_exclusive,
        MAX(end_exclusive) OVER (
            ORDER BY start_inclusive, end_exclusive, partition_key
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS max_prev_end
    FROM batch_partition_plan
    WHERE snapshot_id = :snapshotId
)
SELECT partition_key, start_inclusive, end_exclusive, max_prev_end
FROM ordered
WHERE max_prev_end > start_inclusive;
~~~

For plans requiring **contiguous coverage**, combine this general overlap check with checking each row's `start_inclusive` against the previous row's `end_exclusive` plus domain endpoints. For plans with multiple valid disjoint domains, check only overlaps and **coverage against the source set** instead of flagging every arithmetic gap as an error.

### 13.3. Verifying Assignment at the Record Level

Given a stable snapshot, you can check how many partitions match each record. PostgreSQL example for an ID-range plan:

~~~sql
SELECT
    e.event_id,
    COUNT(p.partition_key) AS matched_partitions
FROM event_snapshot e
LEFT JOIN batch_partition_plan p
       ON p.snapshot_id = e.snapshot_id
      AND e.event_id >= p.start_inclusive
      AND e.event_id < p.end_exclusive
WHERE e.snapshot_id = :snapshotId
GROUP BY e.event_id
HAVING COUNT(p.partition_key) <> 1;
~~~

This returns events matched by **0 partitions** or **more than 1 partition**. This query validly implies one partition per event only when `event_id` is unique in the snapshot; if the source allows multiple rows per `event_id`, group by the full source key or use different grouping logic.

On billion-row tables, running the full join can be expensive; validate intervals via metadata first, run sampling/stratified preflight checks, and run **optimized full reconciliation** post-batch. Sampling does not replace exact guarantees when SLAs forbid omissions or duplicates.

## 14. Boundary and Property-Based Testing with JUnit

Unit tests should verify the **entire set of partitions**, not just one sample range.

### 14.1. Simple Boundary Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class StableRangePartitionerTest {

    @Test
    void mustUseExclusiveUpperBound() {
        Map<String, ExecutionContext> p =
                new StableRangePartitioner(1L, 301L, 3)
                        .partition(3);

        assertEquals(3, p.size());

        assertEquals(1L,
                p.get("range-0000").getLong("startInclusive"));
        assertEquals(101L,
                p.get("range-0000").getLong("endExclusive"));

        assertEquals(101L,
                p.get("range-0001").getLong("startInclusive"));
        assertEquals(201L,
                p.get("range-0001").getLong("endExclusive"));

        assertEquals(201L,
                p.get("range-0002").getLong("startInclusive"));
        assertEquals(301L,
                p.get("range-0002").getLong("endExclusive"));
    }

    @Test
    void rejectsEmptyRangeAndTooManyPartitions() {
        assertThrows(IllegalArgumentException.class,
                () -> new StableRangePartitioner(10L, 10L, 1));
        assertThrows(IllegalArgumentException.class,
                () -> new StableRangePartitioner(1L, 3L, 3));
    }
}
~~~

### 14.2. Testing Many Small Data Domains

For small domains, verify that **every single ID** is assigned exactly once:

~~~java
@Test
void everyIdBelongsToExactlyOnePartition() {
    for (long start = -5; start <= 5; start++) {
        for (long length = 1; length <= 25; length++) {
            long end = start + length;

            for (int p = 1; p <= length; p++) {
                var partitions = new StableRangePartitioner(
                        start, end, p).partition(p);

                for (long id = start; id < end; id++) {
                    final long candidate = id;

                    long matches = partitions.values().stream()
                            .filter(ctx ->
                                    candidate >= ctx.getLong("startInclusive")
                                    && candidate < ctx.getLong("endExclusive"))
                            .count();

                    assertEquals(1L, matches,
                            "id=" + id + ", p=" + p);
                }
            }
        }
    }
}
~~~

This is an additional JUnit test (same class/imports as above). It covers negative IDs, uneven splits, and `partitionCount` up to `span`. For huge domains, verify boundary invariants and a boundary-focused sample set rather than iterating across the entire 64-bit domain.

### 14.3. Testing Broken Query Predicates

A crucial test **places IDs right on the boundaries**:

~~~text
Source: 100000, 100001, 200000, 200001
Range A = [1,100001)          -> reads only 100000
Range B = [100001,200001)     -> reads 100001 and 200000
Range C = [200001,300001)     -> reads 200001
~~~

Integration tests must execute the **actual SQL reader**, not merely inspect the `ExecutionContext` map. If a reader mistakenly uses `<=` instead of `<`, boundary tests catch it immediately.

## 15. Testing Concurrent Partitions and Restarts

A partition plan is only proven sound when assignment, execution, and output are all verified.

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| Coverage | Insert IDs at the start/end of every range | Every valid record matches exactly one partition |
| Boundary overlap | Insert an ID equal to previous range's `endExclusive` | Only the following range reads this ID |
| Sparse IDs | Leave many gaps across the ID sequence | No dummy records created; no real records dropped |
| Duplicate file | List the same physical file twice in manifest | Rejected before dispatch |
| Alias file | Two URIs point to identical snapshot content | Detected via business source identity/policy |
| Negative hash | Keys with negative hashes and `Integer.MIN_VALUE` | Bucket stays within `[0,B)` |
| Hash drift | Change algorithm/bucket count in a new worker | Incompatible plan/version rejected |
| Multi-tenant | Two tenants share the same event ID | No cross-tenant dedup mistakes; composite-key routing |
| Time boundary | Event at exact `00:00:00` day boundary | Assigned to one window per UTC/timezone rule |
| Source mutability | Insert/update/delete rows while workers run | Snapshot/version policy catches mutations |
| Join fan-out | One event has multiple tags | Distinguish join duplicates from cross-partition overlap |
| Concurrent writers | Run 2/4/8 workers | Accurate output despite out-of-order commits |
| Retry / rollback | Inject chunk error before commit | Bounded retries; zero lost or duplicated business effects |
| Process crash | Kill worker after several committed chunks | Resumes from checkpoint; zero skipped records |
| Remote duplicate request | Redeliver the same `StepExecutionRequest` | Ownership/idempotency prevents duplicate writes |
| Restart with changed `gridSize` | Change concurrency while keeping `JobInstance` | Old plan/keys/contexts remain untouched |
| Unexpected plan edit | Alter manifest within the same `JobInstance` | Fails explicitly instead of silently reprocessing |

### 15.1. Data Acceptance Criteria

Do not rely solely on checking:

~~~text
sum(readCount) == expectedCount
~~~

Because one double-read record and one skipped record cancel out in raw counts. Require at least:

~~~text
1. Every eligible source business key is covered.
2. Every source business key maps to exactly one partition.
3. No output business key outside the approved snapshot exists.
4. Committed output keys and version match expected source keys.
5. Aggregate totals / checksums match independent reference.
6. Clean run output == failed-then-restarted run output.
7. No duplicate external business effect is observed on replay.
~~~

`BatchStatus.COMPLETED` proves only that the framework finished steps according to configured statuses; it **does not prove data invariants**. Always run reconciliation before releasing outputs downstream.

## 16. Optimizing Load Balance Without Breaking Partitions

Only after guaranteeing coverage and disjointness should you tune partition count and concurrency.

| Splitting Method | Pros | Risks |
| --- | --- | --- |
| Equal-width ID range | Simple, easy to prove disjoint | Sparse/skewed data, hot ranges |
| Record-quantile ranges | Better balanced record counts | Needs stable histograms/snapshots |
| Fixed key hashing | Spreads keys fairly evenly; keeps same key in one bucket | Changing hash/bucket count causes drift; hot-key skew |
| File manifest | Clean input/checkpoint isolation | Tiny files add overhead; URI/content duplicates |
| Work-group manifest | Coalesces tiny shards, cuts metadata | Must enforce one group per shard |
| Time windows | Natural for time-series events | DST, late events, event vs. ingestion time confusion |
| Composite key | Isolates tenants/accounts with ordering | Complex boundaries and routing |

Never read `gridSize=100` as having 100 concurrent workers. **Logical partition count**, **worker concurrency**, and **chunk size** are three distinct variables.

To reduce skew, you can create more small partitions than workers so idle workers pick up extra shards. However, changing partition count across runs of the same `JobInstance` can break checkpoint identities/contexts. Therefore:

- **Within one `JobInstance`:** keep plan and partition keys immutable.
- **Across new `JobInstance`s:** experiment with new splitting strategies and compare throughput/tail latency.
- **On restart:** adjust worker pods or executor threads where valid, without auto-repartitioning old data.

### 16.1. Downstream Bottlenecks Are Not Cured by Adding Partitions

If the DB is already saturated on IOPS or row locks, adding workers only increases contention. With `P` partitions and `C` workers, approximate:

\[
T_{\mathrm{job}}\approx
T_{\mathrm{dispatch}}
+\max(\text{worker critical paths})
+T_{\mathrm{aggregate/validate}}.
\]

Raising `P` can reduce skew while increasing metadata; raising `C` can boost throughput when DB/APIs have headroom, or raise latency once saturated. Measure **committed throughput**, DB lock waits, Hikari pending connections, retries/rollbacks, and `p95`/`p99` partition durations.

## 17. Runbook When Overlapping Partitions Are Suspected

If record counts or monetary totals exceed expectations, do not blindly restart the job. Follow this procedure:

1. **Halt/gate output publishing** so downstream consumers do not ingest unreconciled results.
2. Record `JobInstance`, `JobExecution`, snapshot/cutoff, partition plan version, and active `StepExecution` names.
3. Check whether old workers are still running, especially in remote partitioning; prevent two generations from writing simultaneously.
4. Extract the **finalized manifest/ranges**; check uniqueness, overlaps, and coverage.
5. Audit reader queries: `<` vs. `<=`, `BETWEEN`, tenant/snapshot filters, hash policy, and timezone.
6. Locate duplicated business keys and distinguish **cross-partition overlap**, **join fan-out**, **duplicate source rows**, or **retry replay**.
7. Inspect writer transactions/idempotency, output versions, and non-DB event side effects.
8. Decide remediation: roll back snapshot output, reprocess under a new version mark, or recover valid checkpoints per runbook.
9. Never manually edit `BATCH_STEP_EXECUTION.STATUS` to `COMPLETED` or alter partition keys inside an old `JobInstance` just to push execution forward.
10. Add regression tests at **boundary values** and for the fault scenario that caused the mismatch.

For effective investigation, log `snapshotId`, `partitionKey`, `StepExecutionId`, and boundaries. For SQL readers, log the SQL template and boundary params (without sensitive data) at controlled debug levels.

## 18. Common Misconceptions

| Claim | Correction |
| --- | --- |
| "Equal-width ranges never overlap." | Inclusive bounds used improperly still duplicate boundaries. |
| "`BETWEEN` equals `[start,end)`." | `BETWEEN` includes both endpoints, overlapping when `end` starts the next range. |
| "Returning distinct ranges from `Partitioner` is enough." | Reader SQL can still drop filters, alter bounds, or scan a different snapshot. |
| "Non-overlapping means idempotency is unnecessary." | Chunk retries and worker crashes can still replay the same records. |
| "Unique partition keys guarantee unique data." | Unique keys do not prove contexts/ranges/files do not overlap. |
| "Two different file URIs always hold different data." | They may be aliases/copies of identical content; enforce a source-identity policy. |
| "Gaps in IDs mean missing coverage." | Arithmetic gaps can be legitimate; verify against the actual dataset. |
| "Hash bucketing prevents wrong partitioning." | Normalization, hash version, `B`, and SQL routing must all agree. |
| "`@StepScope` eliminates all races between workers." | Reader contexts are isolated, yet writers/APIs/DBs still share resources. |
| "You can re-split on restart for better balance." | Altering the plan can break historical `StepExecution`/checkpoint identities. |
| "Matching output count to input count is enough." | One duplicate record can mask one missing record. |
| "Source mutations don't matter because ranges are fixed." | Input snapshots and checkpoints can drift out of sync. |
| "Manager `COMPLETED` means data is reconciled." | You must still verify business keys, totals, freshness, and publication. |

## 19. Pre-Production Checklist

- [ ] Defined set `S` (snapshot/cutoff) and the business record unit to process.
- [ ] Every record maps to **exactly one** partition: coverage + disjointness.
- [ ] Selected and documented range convention (prefer half-open intervals).
- [ ] Tested boundary IDs, empty/small domains, negative numbers, and overflow per real domain.
- [ ] `Partitioner` produces stable names/contexts; reader enforces exact context filters.
- [ ] File/tenant/hash/time partitions have consistent identifiers and normalization rules.
- [ ] Partition manifest tied to `JobInstance`, immutable snapshot, and clear version.
- [ ] SQL/metadata preflight detects overlaps, invalid gaps, and duplicate shard assignments.
- [ ] `@StepScope` readers use isolated contexts; shared writers/services are audited for thread safety.
- [ ] Writers enforce transactions, idempotency, or duplicate-side-effect protection.
- [ ] `JobRepository`/`ExecutionContext` support restarts and preserve original mappings.
- [ ] Tested chunk rollbacks, worker crashes, retries, remote redelivery, and restarts.
- [ ] Implemented business-key/checksum reconciliation rather than row counts alone.
- [ ] Per-partition logs/metrics and query/range traceability in place.
- [ ] Benchmarked concurrency/throughput **after** verifying data correctness.
- [ ] Runbook ready for pre-publish overlap detection and lingering old workers.

## 20. Self-Check Questions

1. How do the `coverage` and `disjointness` invariants differ?
2. Given two ranges `[1,100)` and `[100,200)`, which range owns ID 100? What happens if the first range uses `BETWEEN 1 AND 100`?
3. Why isn't a `Map<String,ExecutionContext>` with distinct keys enough to prove partitions do not overlap?
4. Ten consecutive integer IDs are split into three ranges by the `StableRangePartitioner` example. What are the sizes of the three ranges?
5. Why isn't an `event_id` joined with three `tag_id`s producing three rows necessarily a partition overlap bug?
6. One file appears in two logical groups, yet both group keys are unique. Which invariant is violated?
7. Should negative key hashes be computed with `Math.abs(hashCode) % B`? Why is `Math.floorMod` better?
8. In a multi-tenant snapshot, why can an output unique key of `event_id` alone be wrong?
9. If you recompute `MAX(id)` and increase range count on restart, how can that impact historical `StepExecution`s?
10. The same record runs twice after a worker crash even though the plan has zero overlap. Is this an assignment bug or retry/replay?
11. Why aren't two workers querying `updated_at <= cutoff` guaranteed to see the exact same data snapshot?
12. What kind of overlap can checking only the preceding range's `LAG(end_exclusive)` miss? What should be added?
13. A report matches the source row count yet has one duplicated row and one missing row: what reconciliation catches this?
14. What does `@StepScope` provide for stateful readers? What does it not replace?
15. If business rules require preserving transaction order per account, which partitioning unit do you pick and how do you protect the writer?

**Hints:** (1) Coverage means no omissions, disjointness means no overlaps; together they yield exactly-one assignment. (2) ID 100 belongs to the second range; `BETWEEN` duplicates the boundary. (3) Contexts and queries can still scan the same domain. (4) 4, 3, 3. (5) It may be join fan-out inside one partition. (6) The file belongs to two partitions. (7) No, `Integer.MIN_VALUE` stays negative after `abs`; use `floorMod`. (8) Multiple tenants can share the same event ID. (9) Checkpoint names/contexts mismatch, causing skipped or reprocessed data. (10) Retry/replay, requiring transactions/idempotency. (11) Records can be retroactively edited or transactions observe different states. (12) Overlaps hidden beneath an earlier wide interval; use a running max or general overlap check. (13) Compare unique key sets, versions, and independent checksums/totals. (14) Isolates readers per `StepExecution`; does not secure shared writer state or idempotency. (15) Keep each account in one partition or enforce equivalent ordering/versioning/locking.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, `Partitioner`, `StepExecutionSplitter`, local and remote handlers.
- [Spring Batch 5.2 Reference — Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): manager/worker `StepExecution` architecture and partitioning contracts.
- [Spring Batch 5.2 API — Partitioner](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html): `Map<String,ExecutionContext> partition(int gridSize)`.
- [Spring Batch 5.2 API — PartitionNameProvider](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/PartitionNameProvider.html): recovering partition names on restart without re-splitting work.
- [Spring Batch Reference — Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): late binding from `stepExecutionContext` and bean scoping.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, checkpoints, and `ExecutionContext`.
- [PostgreSQL Documentation — Window Functions](https://www.postgresql.org/docs/current/tutorial-window.html): `LAG` and aggregate window functions for validating interval plans.

> **Core takeaway:** Sound partitioning must guarantee **every record belongs to exactly one partition of a defined snapshot**. Prefer half-open ranges, enforce consistent boundary conventions across `Partitioner` and readers, validate name/file/key/time routing, and persist an immutable partition manifest so restarts never shift ranges. Since retries can still cause workers to replay items, always pair **disjointness, checkpoints, transactions/idempotency, and reconciliation**. Scaling concurrency only pays off when throughput rises while final data stays accurate, complete, and verifiable.
