# Verifying Partition Coverage in Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **key-domain coverage**, **per-record assignment coverage**, and **business output accuracy**.
- Formulate the requirement "every record in the snapshot belongs to exactly one partition" as mathematical invariants.
- Validate half-open intervals `[startInclusive, endExclusive)` for outer bounds, gaps, overlaps, and contiguity.
- Write PostgreSQL queries that detect unassigned or multiply-assigned records instead of merely comparing `COUNT(*)` totals.
- Build a `Partitioner`, `@StepScope` reader, and Spring Batch **5.x, Java 17** worker/manager setup backed by a frozen manifest.
- Analyze sparse IDs, hash buckets, composite keys, NULLs, timestamps, late-arriving data, and restarts.
- Test completeness after crashes, retries, remote partitioning, and reprocessing while measuring bottlenecks as concurrency scales.

## 1. The Problem: Every Worker Is COMPLETED Yet Data Is Still Missing

In the **SPRING_BATCH_SCALING_OPERATIONS** module, a job importing eight million orders is split into eight partitions running across multiple threads or JVMs. All eight workers report `COMPLETED`, yet an audit discovers missing orders right at the boundary between two slices.

Possible causes:

- Manager creates `P0=[1,100)` and `P1=[101,200)`, leaving ID 100 assigned to no worker.
- Manager properly creates `[1,100)` and `[100,200)`, yet the second worker runs `id > :start`, dropping ID 100.
- Both partitions read ID 100 while the writer's `ON CONFLICT DO NOTHING` masks the duplicate read.
- Source data mutates after the manager measured `MAX(id)`, shifting inputs upon restart.
- Paging over a non-unique timestamp skips certain records.
- The writer hits skips, filters, retries, or transaction failures so inputs were assigned completely while outputs fall short.

**Coverage is a correctness requirement, not a performance feature.** A system has not truly scaled if it runs faster while dropping or duplicating business side effects.

~~~mermaid
flowchart TD
    S["Immutable snapshot S"] --> M["Partition manifest"]
    M --> G1["Gate 1: range coverage"]
    G1 --> G2["Gate 2: exact per-record assignment"]
    G2 --> W0["Worker 0"]
    G2 --> W1["Worker 1"]
    G2 --> WN["Worker N"]
    W0 --> O["Business output"]
    W1 --> O
    WN --> O
    O --> G3["Gate 3: reconciliation"]
    G3 --> X{"Data accurate?"}
    X -->|"Yes"| OK["Publish results"]
    X -->|"No"| FAIL["Block publish, investigate/backfill"]
~~~

## 2. Three Coverage Layers and What Each Does Not Prove

| Layer | Question | Oracle |
| --- | --- | --- |
| **Range coverage** | Do partition intervals cover the exact key domain without intersecting? | Outer bounds, `LAG` check, and adjacency |
| **Record assignment coverage** | Does every record in the snapshot satisfy strictly one predicate? | `LEFT JOIN` and `COUNT(partition_name)` per key |
| **Business output coverage** | Does output contain all business keys, right versions/payloads, and side effects? | `EXCEPT`, version comparison, audits/ledgers |

Ranges may look spotless in the manifest while a worker's SQL is coded wrong. Assignments may be exact while a worker crashes, over-filters, or fails to commit. Having all keys in the target table still does not prove an email or payment was not triggered twice.

### Mathematical Invariants

Let `S` be the record set of **one frozen snapshot**, `K(r)` the partition key of record `r`, and `belongs(i,r)` the predicate of partition `i`.

~~~text
assignments(r) = number of partitions i where belongs(i,r) = true

Coverage:         assignments(r) >= 1 for all r in S
Disjointness:     assignments(r) <= 1 for all r in S
Exact assignment: assignments(r) = 1 for all r in S
~~~

If the system intentionally processes a record multiple times for redundancy, replace `assignments(r)=1` with an explicit **multiplicity contract** and corresponding deduplication. For standard ETL partitioning, "exactly one" is the clearest invariant.

### Matching Total Counts Can Still Be Wrong

A snapshot has 100 records. One record gets assigned to **0** partitions, one record gets assigned to **2** partitions, and the remaining 98 get assigned to exactly one:

~~~text
Total assignments = 1*0 + 1*2 + 98*1 = 100
Total records in snapshot = 100
~~~

Both totals match yet both **omissions** and **overlaps** occurred. Hence `SUM(readCount)` or summed `COUNT(*)` values cannot replace **per-business-key** checks.

## 3. Half-Open Interval Rule and Key-Domain Coverage

Adopt one universal convention: inclusive start, exclusive end.

~~~text
Global = [1, 1001)

P0 = [1,   251)
P1 = [251, 501)
P2 = [501, 751)
P3 = [751,1001)

1                251             501             751           1001
|------- P0 -------|------ P1 ------|------ P2 ------|------ P3 -----|
~~~

Worker SQL:

~~~sql
WHERE order_id >= :startInclusive
  AND order_id < :endExclusive;
~~~

Let start-sorted intervals be `[s0,e0), ..., [sn,en)`. Conditions for exact coverage of global `[a,z)` with no gaps and no overlaps:

~~~text
partition_count > 0
s0 == a
en == z
si < ei                   for every partition
ei == s(i+1)              for every adjacent pair
~~~

When `ei == s(i+1)`, the boundary value **is excluded** from partition `i` (fails `x < ei`) and **included** in partition `i+1` (satisfies `x >= s(i+1)`).

| Ranges for P0 and P1 | Predicate | Record ID 100 |
| --- | --- | --- |
| `[1,100]` and `[100,200]` | `BETWEEN` both ends inclusive | Read twice |
| `[1,100)` and `[101,200)` | `>= start AND < end` | Missed |
| `[1,100)` and `[100,201)` | `>= start AND < end` | P1 only |
| `[1,101)` and `[101,201)` | `>= start AND < end` | P0 only |

Avoid `BETWEEN :start AND :endExclusive` because `BETWEEN` includes both endpoints. For timestamps, never subtract one millisecond to fake an end-of-day bound; databases vary in timestamp precision.

**Sparse IDs are not partition gaps.** If the source has IDs `1,2,7,9,100,101`, an interval `[10,50)` containing zero records is still valid key-domain coverage.

## 4. The Snapshot Must Stabilize Before Verification

If the source table still accepts inserts, updates, or deletes, "each record processed once" is ill-defined because **the set of target records** is not frozen.

A snapshot contract must specify:

1. **Membership:** the set of business keys belonging to the run.
2. **Version/content:** which version of record values must be read.
3. **Identity:** a stable `snapshotId`, used as an identifying `JobParameter`.
4. **Ordering:** a unique sort key for paging and checkpoints.
5. **Availability:** replacement workers on other JVMs can still read the source.
6. **Retention:** the snapshot stays alive through retries, restarts, and reconciliation.
7. **Immutability:** a `READY` snapshot is never mutated to "slip in" late records.

`MAX(id)` is a high-watermark, not a database point-in-time snapshot: lower-ID transactions can commit late, and older records can be deleted or updated. Nor does a `REPEATABLE READ` transaction on the manager automatically share across separate worker connections/transactions.

~~~mermaid
flowchart LR
    A["Mutable source"] --> B["Capture snapshot BUILDING"]
    B --> C["Freeze membership, versions, and manifest"]
    C --> V["Verify coverage"]
    V --> R["Publish READY"]
    R --> P["Manager dispatches workers"]
~~~

If a snapshot is materialized across multiple transactions or object storage, publish `READY` **only after** both data and manifest are verified. Allowing workers to read a `BUILDING` snapshot leads to silent false-success runs.

## 5. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE batch_input_snapshot (
    snapshot_id VARCHAR(100) PRIMARY KEY,
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('BUILDING', 'READY', 'EXPIRED')),
    first_inclusive BIGINT NOT NULL,
    end_exclusive BIGINT NOT NULL,
    expected_count BIGINT NOT NULL CHECK (expected_count >= 0),
    captured_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (first_inclusive < end_exclusive)
);

CREATE TABLE batch_input_order (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_input_snapshot(snapshot_id),
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);

CREATE TABLE batch_partition_manifest (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_input_snapshot(snapshot_id),
    partition_name VARCHAR(100) NOT NULL,
    start_inclusive BIGINT NOT NULL,
    end_exclusive BIGINT NOT NULL,
    expected_count BIGINT NOT NULL CHECK (expected_count >= 0),
    PRIMARY KEY (snapshot_id, partition_name),
    CHECK (start_inclusive < end_exclusive)
);

CREATE INDEX idx_manifest_snapshot_start
    ON batch_partition_manifest(snapshot_id, start_inclusive);

CREATE TABLE batch_output_order (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

`batch_input_order` is the materialized snapshot keyed by `(snapshot_id,order_id)`; `batch_partition_manifest` holds bounds and expected counts, while `batch_output_order` stores business results. Never dump full items into `ExecutionContext`: workers only need `snapshotId`, `startInclusive`, `endExclusive`, and checkpoint state.

The schema alone does not prevent overlaps across **two distinct rows** of the manifest. `CHECK(start < end)` only verifies a single range is non-empty. Add validation gates and immutability policies.

### Sparse Data Example

~~~text
snapshotId = snap-20261125
IDs: 1,2,3,4,7,9,10,11,15,19
Global range = [1,20)

P0 = [1,7)    -> 1,2,3,4       expectedCount = 4
P1 = [7,12)   -> 7,9,10,11     expectedCount = 4
P2 = [12,20)  -> 15,19         expectedCount = 2

snapshot.expected_count = 10
~~~

Range widths are 6, 5, and 8 while actual record counts are 4, 4, and 2. Never compute `expectedCount` as `end - start` when IDs are sparse.

## 6. Gate 1: Checking Gaps, Overlaps, and Global Extent in SQL

### 6.1. Do Consecutive Intervals Connect Cleanly?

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
       END AS defect
FROM ordered
WHERE previous_end IS NOT NULL
  AND start_inclusive <> previous_end;
~~~

Expect **0 rows**. Note that this query does **not** verify the global leading/trailing bounds.

### 6.2. Checking Outer Boundaries

~~~sql
WITH extent AS (
    SELECT
        MIN(start_inclusive) AS actual_first,
        MAX(end_exclusive) AS actual_end,
        COUNT(*) AS partition_count
    FROM batch_partition_manifest
    WHERE snapshot_id = :snapshotId
)
SELECT
    s.first_inclusive AS expected_first,
    e.actual_first,
    s.end_exclusive AS expected_end,
    e.actual_end,
    e.partition_count
FROM batch_input_snapshot s
CROSS JOIN extent e
WHERE s.snapshot_id = :snapshotId;
~~~

Expected:

~~~text
actual_first == expected_first
actual_end   == expected_end
partition_count > 0
~~~

Always combine **adjacency + extent + non-empty range** checks. `[2,10),[10,19)` are contiguous yet fail to cover global `[1,20)`. `[1,10),[11,20)` match outer bounds yet miss `[10,11)`.

If a snapshot is genuinely empty, use a tested no-op policy or dedicated step branch; never assume every partition handler behaves as desired when `Partitioner` returns an empty map.

## 7. Gate 2: Every Record Has Exactly One Assignment

### 7.1. Counting Assignments per Business Key

~~~sql
WITH assigned AS (
    SELECT
        s.order_id,
        COUNT(p.partition_name) AS assignment_count
    FROM batch_input_order s
    LEFT JOIN batch_partition_manifest p
      ON p.snapshot_id = s.snapshot_id
     AND s.order_id >= p.start_inclusive
     AND s.order_id < p.end_exclusive
    WHERE s.snapshot_id = :snapshotId
    GROUP BY s.order_id
)
SELECT
    COUNT(*) FILTER (WHERE assignment_count = 0) AS missing,
    COUNT(*) FILTER (WHERE assignment_count = 1) AS exactly_one,
    COUNT(*) FILTER (WHERE assignment_count > 1) AS overlap,
    COUNT(*) AS total_input
FROM assigned;
~~~

Expect `missing=0`, `overlap=0`, and `exactly_one=total_input`.

**`LEFT JOIN` is mandatory here:** an `INNER JOIN` drops unassigned records **before counting**, hiding missing records.

### 7.2. Fetching Up to 100 Failing IDs for Investigation

~~~sql
WITH assigned AS (
    SELECT
        s.order_id,
        COUNT(p.partition_name) AS assignment_count
    FROM batch_input_order s
    LEFT JOIN batch_partition_manifest p
      ON p.snapshot_id = s.snapshot_id
     AND s.order_id >= p.start_inclusive
     AND s.order_id < p.end_exclusive
    WHERE s.snapshot_id = :snapshotId
    GROUP BY s.order_id
)
SELECT order_id, assignment_count
FROM assigned
WHERE assignment_count <> 1
ORDER BY order_id
LIMIT 100;
~~~

The limit of 100 merely caps investigation output—it does **not** prove total defects are `≤ 100`.

### 7.3. Reconciling `expected_count` per Partition

~~~sql
SELECT
    p.partition_name,
    p.expected_count,
    COUNT(s.order_id) AS actual_count
FROM batch_partition_manifest p
LEFT JOIN batch_input_order s
  ON s.snapshot_id = p.snapshot_id
 AND s.order_id >= p.start_inclusive
 AND s.order_id < p.end_exclusive
WHERE p.snapshot_id = :snapshotId
GROUP BY p.partition_name, p.expected_count
HAVING COUNT(s.order_id) <> p.expected_count;
~~~

Expect **0 rows**, though counts could still have been recorded wrongly upfront or had omissions and overlaps cancel out. Pair with record-level checks for stronger proof.

## 8. Gate 3: Reconciling Business Output

Partitions can receive exact inputs while a reader, processor, or writer still causes missing outputs. Once workers finish and before publishing results, verify against the **business-expected output set**.

For our **exact snapshot copy** into `batch_output_order`:

### 8.1. Keys Missing at the Sink

~~~sql
SELECT order_id
FROM batch_input_order
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT order_id
FROM batch_output_order
WHERE snapshot_id = :snapshotId;
~~~

### 8.2. Extra Keys at the Sink

~~~sql
SELECT order_id
FROM batch_output_order
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT order_id
FROM batch_input_order
WHERE snapshot_id = :snapshotId;
~~~

### 8.3. Matching Key with Wrong Version/Payload

~~~sql
SELECT s.order_id
FROM batch_input_order s
JOIN batch_output_order o
  ON o.snapshot_id = s.snapshot_id
 AND o.order_id = s.order_id
WHERE s.snapshot_id = :snapshotId
  AND (
       o.source_version IS DISTINCT FROM s.source_version
       OR o.payload IS DISTINCT FROM s.payload
  );
~~~

All three queries must return **0 rows** when the job performs an exact copy. If a valid processor filters or transforms records, define the **expected output set** per business rules instead of assuming `outputCount=inputCount`.

### Counts and Checksums Have Limits

One missing record and one extra record leave total counts equal. Even summing ID values into a checksum can collide when errors cancel out; every finite checksum carries collision probability. Strong checksums help narrow down issues, yet should not be treated as absolute proof of business side effects.

SQL's `EXCEPT` has **set** semantics. When a business key may appear multiple times in the source and multiplicity matters, consider `EXCEPT ALL`, grouping by `(businessKey, occurrenceId)`, or an event ledger with unique IDs. Our example schema enforces primary key `(snapshot_id,order_id)` to avoid ambiguity.

### Check Side Effects Too

A target table with a primary key will not detect two sent emails, double reward points, or duplicate payment API calls. When writers trigger side effects outside the DB transaction, use an operation ledger, transactional outbox/inbox, or dedicated idempotency and reconciliation checks.

## 9. Not Every Partition Is an ID Range

### 9.1. Hash Buckets

With hash partitioning, records are assigned via a deterministic function:

~~~text
bucket = floorMod(stableHash(businessKey), bucketCount)
~~~

Invariants to prove:

1. `bucketCount > 0`.
2. For every record, the bucket always lies in `[0,bucketCount)`.
3. Every bucket is declared exactly once in the manifest.
4. Java, database, and workers share **the exact same hash algorithm, encoding, and seed**.
5. `bucketCount` and mappings never change across restarts of the same `JobInstance`.

For integer IDs, PostgreSQL SQL example:

~~~sql
SELECT order_id
FROM batch_input_order
WHERE snapshot_id = :snapshotId
  AND ((order_id % :bucketCount) + :bucketCount) % :bucketCount
      = :bucketIndex;
~~~

This expression normalizes results for negative IDs when `bucketCount > 0`. If Java uses `Math.floorMod(orderId, bucketCount)`, test it against SQL across edge values and types. Never assume Java's `String.hashCode()` matches a PostgreSQL hash function.

Hash coverage cannot be checked with `LAG(endExclusive)`. Create a bucket manifest table and `LEFT JOIN` every record to its matching bucket, counting `=0`, `=1`, and `>1` matches as in section 7.

### 9.2. Composite Keys

A snapshot keyed by `(tenant_id,order_id)` has order ID 42 in both tenant A and tenant B. Grouping coverage checks solely by `order_id` conflates two distinct business records.

You can range-partition by tuple in PostgreSQL:

~~~sql
SELECT tenant_id, order_id, payload
FROM tenant_order_snapshot
WHERE snapshot_id = :snapshotId
  AND (tenant_id, order_id) >= (:startTenant, :startOrder)
  AND (tenant_id, order_id) < (:endTenant, :endOrder)
ORDER BY tenant_id, order_id;
~~~

All tuple components must share identical types, collations, and NULL rules across manager, workers, and validator. Tenant names can vary in case sensitivity by collation; changing collation or Unicode normalization shifts coverage even when Java code looks untouched.

### 9.3. NULL Partition Keys

The predicate `key >= start AND key < end` excludes rows where `key IS NULL`. If the source permits NULLs, choose **one** explicit policy:

- Reject such records and fail data validation before `READY`.
- Carve out a dedicated partition with predicate `key IS NULL`.
- Normalize to a non-colliding sentinel value with a uniform contract across all processes.

Never let Java coerce NULL to 0 while the SQL validator leaves it NULL—those records vanish from one of the two views.

### 9.4. Sparse IDs, Negatives, and `long` Limits

`[-20,100)` is valid if business keys allow negative IDs; never hardcode `id >= 0` arbitrarily. Range width does not equal actual record count.

If an ID equals `Long.MAX_VALUE`, `endExclusive = maxId + 1` overflows. Use `NUMERIC`/`BigInteger` for bounds, an explicitly defined upper-inclusive final partition, or another model—never silently use signed `long` to represent a non-existent exclusive end.

For empty snapshots, take a no-op branch after input checks or use a tested no-op partition contract. Never assume every partition handler handles an empty map identically.

## 10. Time: Window Coverage Alone Is Not Enough When Events Arrive Late

For daily events, use **lower-inclusive, upper-exclusive** bounds in the agreed business timezone.

Example window for **2026-11-25 in Vietnam**:

~~~text
Local: [2026-11-25T00:00:00+07:00, 2026-11-26T00:00:00+07:00)
UTC:   [2026-11-24T17:00:00Z,      2026-11-25T17:00:00Z)
~~~

Query:

~~~sql
SELECT event_id, event_at, payload
FROM batch_event_snapshot
WHERE snapshot_id = :snapshotId
  AND event_at >= :fromInclusive
  AND event_at < :toExclusive
ORDER BY event_at, event_id;
~~~

Never use `BETWEEN` with the start of the next day for adjacent windows; events at exact midnight would be read twice. Never hardcode `23:59:59.999` for end-of-day: precision may be microseconds or nanoseconds.

Java 17 calculating bounds by `ZoneId`:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

record TimeWindow(Instant startInclusive, Instant endExclusive) {}

static TimeWindow businessDay(LocalDate day, ZoneId zone) {
    Instant from = day.atStartOfDay(zone).toInstant();
    Instant to = day.plusDays(1)
                    .atStartOfDay(zone).toInstant();
    return new TimeWindow(from, to);
}
~~~

In DST timezones, local days are not always 24 hours. Always compute `to` as the start of the next calendar day in that `ZoneId`, never `from.plus(24h)`.

### Events with Identical Timestamps and Checkpoints

If a paging reader uses only:

~~~sql
WHERE event_at > :lastEventAt
ORDER BY event_at
~~~

it drops other events sharing the **same `event_at`** as the previous page's last item. Use a unique composite sort key such as `(event_at,event_id)`:

~~~sql
WHERE (event_at,event_id) > (:lastEventAt,:lastEventId)
ORDER BY event_at,event_id
~~~

The watermark checkpoint must reflect **the last committed item**, not merely the last item read before a transaction rollback.

### Event Time Differs from Ingest Time

An event occurred at 00:59:59 but reached the system at 01:02. If the `[00:00,01:00)` snapshot sealed at 01:00, that event **is not in the snapshot**, even though its timestamp matches the range.

Business rules must pick allowed lateness/watermarks, grace periods, delta backfills, or window recomputation. Never inject late events into a `READY` snapshot whose checkpoints are actively restarting.

## 11. Java: Partitioner Reading Immutable Manifests and Failing Fast

The following **Spring Batch 5.x, Java 17** example uses the schema from section 5. It verifies `READY` status, outer bounds, adjacency, expected counts, and partition name uniqueness, placing only small scalar values into each worker's `ExecutionContext`.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.jdbc.core.JdbcTemplate;

record SnapshotMeta(
        String state, long firstInclusive,
        long endExclusive, long expectedCount) {}

record PartitionRange(
        String name, long startInclusive,
        long endExclusive, long expectedCount) {}

public final class VerifiedManifestPartitioner implements Partitioner {

    private final JdbcTemplate jdbc;
    private final String snapshotId;

    public VerifiedManifestPartitioner(
            JdbcTemplate jdbc, String snapshotId) {
        this.jdbc = jdbc;
        this.snapshotId = snapshotId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0 || snapshotId == null
                || snapshotId.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid gridSize or snapshotId");
        }

        SnapshotMeta meta = jdbc.queryForObject("""
            SELECT state, first_inclusive,
                   end_exclusive, expected_count
            FROM batch_input_snapshot
            WHERE snapshot_id = ?
            """,
            (rs, rowNum) -> new SnapshotMeta(
                    rs.getString("state"),
                    rs.getLong("first_inclusive"),
                    rs.getLong("end_exclusive"),
                    rs.getLong("expected_count")),
            snapshotId);

        if (meta == null || !"READY".equals(meta.state())) {
            throw new IllegalStateException("Snapshot not READY");
        }

        List<PartitionRange> ranges = jdbc.query("""
            SELECT partition_name, start_inclusive,
                   end_exclusive, expected_count
            FROM batch_partition_manifest
            WHERE snapshot_id = ?
            ORDER BY start_inclusive, end_exclusive, partition_name
            """,
            (rs, rowNum) -> new PartitionRange(
                    rs.getString("partition_name"),
                    rs.getLong("start_inclusive"),
                    rs.getLong("end_exclusive"),
                    rs.getLong("expected_count")),
            snapshotId);

        if (ranges.isEmpty()) {
            throw new IllegalStateException(
                    "No partitions for snapshot");
        }

        long nextStart = meta.firstInclusive();
        long expectedTotal = 0L;
        Map<String, ExecutionContext> result =
                new LinkedHashMap<>();

        for (PartitionRange range : ranges) {
            if (range.name() == null || range.name().isBlank()
                    || range.startInclusive() != nextStart
                    || range.endExclusive() <= range.startInclusive()
                    || range.expectedCount() < 0L) {
                throw new IllegalStateException(
                    "Gap, overlap or invalid partition range");
            }

            expectedTotal = Math.addExact(
                    expectedTotal, range.expectedCount());

            ExecutionContext context = new ExecutionContext();
            context.putString("snapshotId", snapshotId);
            context.putLong("startInclusive", range.startInclusive());
            context.putLong("endExclusive", range.endExclusive());
            context.putLong("expectedCount", range.expectedCount());

            if (result.putIfAbsent(range.name(), context) != null) {
                throw new IllegalStateException(
                        "Duplicate partition name");
            }

            nextStart = range.endExclusive();
        }

        if (nextStart != meta.endExclusive()
                || expectedTotal != meta.expectedCount()) {
            throw new IllegalStateException(
                    "Manifest extent or expected count mismatch");
        }

        return result;
    }
}
~~~

**Verified:** snapshot `READY`, non-empty range list, valid leading bound, contiguous ranges, valid trailing bound, matching total expected count, and unique partition names.

**Not yet verified:** whether `expectedCount` matched real inputs, whether worker SQL uses exact predicates, whether the snapshot remained immutable after `READY`, or whether outputs are complete. Keep the SQL gates from sections 6–8 and business reconciliation.

`gridSize` is only checked to be positive; **partition count comes from the manifest** and is never regenerated simply because worker count changes. This intentionally preserves mappings across restarts.

## 12. Java: @StepScope Reader Bound to the Exact Data Slice

Each worker partition gets its own `StepExecution` and `ExecutionContext`. A `@StepScope` reader bean binds the parameters assigned by the manager.

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderRow(
        String snapshotId, long orderId,
        long sourceVersion, String payload) {}

@Configuration
class CoverageReaderConfiguration {

    @Bean("coverageReader")
    @StepScope
    JdbcCursorItemReader<OrderRow> coverageReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['snapshotId']}")
                String snapshotId,
            @Value("#{stepExecutionContext['startInclusive']}")
                Long startInclusive,
            @Value("#{stepExecutionContext['endExclusive']}")
                Long endExclusive) {

        if (snapshotId == null || snapshotId.isBlank()
                || startInclusive == null || endExclusive == null
                || startInclusive >= endExclusive) {
            throw new IllegalArgumentException(
                    "Invalid partition StepExecutionContext");
        }

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("coverageReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT order_id, source_version, payload
                    FROM batch_input_order
                    WHERE snapshot_id = ?
                      AND order_id >= ?
                      AND order_id < ?
                    ORDER BY order_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setLong(2, startInclusive);
                    ps.setLong(3, endExclusive);
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                    snapshotId,
                    rs.getLong("order_id"),
                    rs.getLong("source_version"),
                    rs.getString("payload")))
                .saveState(true)
                .build();
    }
}
~~~

- `@StepScope` scopes readers per `StepExecution`, not automatically per Java thread. In local/remote partitioning, each partition owns a separate step execution.
- `ORDER BY order_id` defines a unique order via schema PK `(snapshot_id,order_id)`.
- `.saveState(true)` enables `JdbcCursorItemReader` to persist progress via `ItemStream` when the Step manages `open/update/close` lifecycles properly.
- Never recompute `MAX(order_id)` inside the reader or tweak `startInclusive/endExclusive` to "align" bounds.
- Use bind parameters instead of concatenating message bounds into SQL.

If you configure a multi-threaded step running multiple threads inside **the same `StepExecution`**, `@StepScope` does not create separate independent cursors; analyze thread safety separately.

## 13. Spring Batch Worker, Writer, and Manager Step

Illustrative Spring Batch 5.x local partitioning wiring:

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class CoverageJobConfiguration {

    @Bean("verifiedPartitioner")
    @StepScope
    Partitioner verifiedPartitioner(
            JdbcTemplate jdbc,
            @Value("#{jobParameters['snapshotId']}") String snapshotId) {
        return new VerifiedManifestPartitioner(jdbc, snapshotId);
    }

    @Bean("coverageWriter")
    ItemWriter<OrderRow> coverageWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (OrderRow row : chunk) {
                jdbc.update("""
                    INSERT INTO batch_output_order(
                        snapshot_id, order_id, source_version, payload
                    )
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (snapshot_id, order_id) DO UPDATE
                    SET source_version = EXCLUDED.source_version,
                        payload = EXCLUDED.payload
                    WHERE (
                        batch_output_order.source_version,
                        batch_output_order.payload
                    ) IS DISTINCT FROM (
                        EXCLUDED.source_version,
                        EXCLUDED.payload
                    )
                    """,
                    row.snapshotId(), row.orderId(),
                    row.sourceVersion(), row.payload());
            }
        };
    }

    @Bean("coverageWorker")
    Step coverageWorker(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("coverageReader")
                JdbcCursorItemReader<OrderRow> reader,
            @Qualifier("coverageWriter")
                ItemWriter<OrderRow> writer) {

        return new StepBuilder("coverageWorker", repository)
                .<OrderRow, OrderRow>chunk(200, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean("coverageExecutor")
    ThreadPoolTaskExecutor coverageExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("coverage-");
        executor.initialize();
        return executor;
    }

    @Bean("coverageManager")
    Step coverageManager(
            JobRepository repository,
            @Qualifier("coverageWorker") Step worker,
            @Qualifier("verifiedPartitioner") Partitioner partitioner,
            @Qualifier("coverageExecutor") TaskExecutor executor) {

        return new StepBuilder("coverageManager", repository)
                .partitioner("coverageWorker", partitioner)
                .step(worker)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean("coverageJob")
    Job coverageJob(
            JobRepository repository,
            @Qualifier("coverageManager") Step manager) {

        return new JobBuilder("coverageJob", repository)
                .start(manager)
                .build();
    }
}
~~~

This example uses the classes from sections 11–12 and assumes the application configures `JobRepository`, `JdbcTemplate`, `DataSource`, `PlatformTransactionManager`, and an identifying `JobParameter snapshotId` pointing to a `READY` snapshot.

The writer uses `UPSERT` so replaying the same snapshot record preserves consistent **final state**. That does not make email/API/event side effects automatically idempotent; use a ledger, idempotency keys, or an outbox if those exist.

### `gridSize` Differs from Actual Worker Count

`gridSize(4)` is a hint to the partitioner/handler; `ThreadPoolTaskExecutor` runs up to four worker threads. If the manifest holds 20 ranges, the partitioner still emits 20; the executor runs them across multiple waves. **Never add partitions just to match threads**, and never regenerate partition names or ranges on restart just because pod counts changed.

## 14. Restarts: Coverage Must Still Hold Across Multiple Attempts

One `JobInstance` can span multiple `JobExecution`s across restarts. Each worker partition owns its own `StepExecutionContext` and checkpoint.

~~~text
Snapshot S: IDs 1..1000 (frozen)
P0 [1,251)     COMPLETED
P1 [251,501)   FAILED after multiple committed chunks
P2 [501,751)   COMPLETED
P3 [751,1001)  worker died mid-chunk

Restarting the same JobInstance:
- P0/P2 are normally skipped per restart policy.
- P1/P3 recover from valid state/checkpoints.
- Partition names, snapshot, and boundaries stay unchanged.
~~~

### Recovery Invariants

1. `snapshotId` still points to the exact frozen input set without version drift.
2. Partition names and `[startInclusive,endExclusive)` remain unchanged.
3. `ItemStream` readers use a unique sort key and persisted checkpoints.
4. Uncommitted chunks may be re-read and rewritten.
5. If the business DB commits while `JobRepository` metadata has not updated yet, the writer must be **idempotent**.
6. Never allow an old worker to keep writing alongside a replacement worker after timeout if business effects are unsafe.
7. Changing an identifying `run.id` to launch a new `JobInstance` is a **reprocess**, not a checkpointed restart.

### `readCount` and `writeCount` Are Not Absolute Oracles

`readCount` can differ from `writeCount` due to filters, skips, or retries, and `writeCount` does not equal final affected DB rows when using upserts. A `COMPLETED` partition could still have read with a buggy predicate. Final coverage proof rests on **immutable snapshots and business reconciliation**, not solely metadata status.

### Remote Partitioning and Remote Chunking

In remote partitioning, the manager dispatches `StepExecution` requests over middleware while workers in other JVMs read partitions and update state via the shared repository/protocol. Replies can be lost even after workers commit. Check metadata, ownership, and writer idempotency to avoid duplicate side effects on reassignment.

In remote chunking, the manager typically owns the reader and ships item chunks to workers; the "each worker owns a partition reader" model does not apply directly. Still, **input snapshot coverage**, checkpoints, and business-output reconciliation remain mandatory.

## 15. Automated Testing of Manifest Invariants

An off-by-one bug can hide on huge random datasets if no record sits right on the boundary; purely random test data easily misses it. Always combine **fixed boundary fixtures** with invariant tests across diverse domains.

Isolate the validator from JDBC so it can be unit-tested as a pure function. Example:

~~~java
import java.util.List;

record Range(long startInclusive, long endExclusive) {}

final class CoverageInvariant {

    static void requireExactCoverage(
            long globalStart,
            long globalEndExclusive,
            List<Range> sortedRanges) {

        if (globalStart >= globalEndExclusive
                || sortedRanges == null || sortedRanges.isEmpty()) {
            throw new IllegalArgumentException(
                    "Invalid global range or empty manifest");
        }

        long nextStart = globalStart;

        // Caller sorts by startInclusive.
        for (Range range : sortedRanges) {
            if (range == null
                    || range.startInclusive() != nextStart
                    || range.endExclusive() <= range.startInclusive()) {
                throw new IllegalArgumentException(
                    "Gap, overlap, invalid order or empty range");
            }
            nextStart = range.endExclusive();
        }

        if (nextStart != globalEndExclusive) {
            throw new IllegalArgumentException(
                    "Manifest does not reach global end");
        }
    }
}
~~~

This snippet **checks only the sorted intervals** without knowing which source records fall inside them, nor does it validate output records—so it never replaces the SQL gates.

### JUnit 5 Checking Gaps, Overlaps, and Missing Bounds

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class CoverageInvariantTest {

    @Test
    void acceptsContinuousHalfOpenRanges() {
        assertDoesNotThrow(() ->
            CoverageInvariant.requireExactCoverage(
                1, 20, List.of(
                    new Range(1, 7),
                    new Range(7, 12),
                    new Range(12, 20))));
    }

    @Test
    void detectsGap() {
        assertThrows(IllegalArgumentException.class, () ->
            CoverageInvariant.requireExactCoverage(
                1, 20, List.of(
                    new Range(1, 7),
                    new Range(8, 12),
                    new Range(12, 20))));
    }

    @Test
    void detectsOverlap() {
        assertThrows(IllegalArgumentException.class, () ->
            CoverageInvariant.requireExactCoverage(
                1, 20, List.of(
                    new Range(1, 8),
                    new Range(7, 12),
                    new Range(12, 20))));
    }

    @Test
    void detectsMissingOuterBoundaries() {
        assertThrows(IllegalArgumentException.class, () ->
            CoverageInvariant.requireExactCoverage(
                1, 20, List.of(
                    new Range(2, 12),
                    new Range(12, 20))));

        assertThrows(IllegalArgumentException.class, () ->
            CoverageInvariant.requireExactCoverage(
                1, 20, List.of(
                    new Range(1, 7),
                    new Range(7, 19))));
    }

    @Test
    void detectsEmptyInterval() {
        assertThrows(IllegalArgumentException.class, () ->
            CoverageInvariant.requireExactCoverage(
                1, 20, List.of(
                    new Range(1, 10),
                    new Range(10, 10),
                    new Range(10, 20))));
    }

    @Test
    void acceptsNegativeKeys() {
        assertDoesNotThrow(() ->
            CoverageInvariant.requireExactCoverage(
                -20, 21, List.of(
                    new Range(-20, -3),
                    new Range(-3, 21))));
    }
}
~~~

These tests cover negative bounds and uneven domains. You can extend them with jqwik or QuickTheories to generate valid range lists and intentionally inject mutations:

- Shift one boundary right by 1 to inject a gap.
- Shift one boundary left by 1 to inject an overlap.
- Drop the first/last partition or shuffle order.
- Inject empty or reversed ranges.
- Pass `gridSize` larger than domain width or record count.
- Use `Long.MIN_VALUE`/`Long.MAX_VALUE` to catch overflow during **boundary generation**.

Never compute `maxId + 1` in `long` when real records carry `Long.MAX_VALUE`. Use `BigInteger`/`NUMERIC` or a dedicated upper-inclusive contract on the final partition.

### Unit Tests Do Not Replace Integration Tests

Even when the pure validator passes, a worker might still write `order_id <= endExclusive`. Integration tests must insert records right at **`startInclusive`**, **`endExclusive - 1`**, and **`endExclusive`**, asserting each record is read by strictly one matching reader.

Fixture:

~~~text
Input IDs:
1,2,6,7,11,12,19

P0 [1,7)   -> 1,2,6
P1 [7,12)  -> 7,11
P2 [12,20) -> 12,19
~~~

If `id=7` is read by two workers or zero workers, the test must fail immediately.

## 16. Fault Injection: Coverage After Crashes and Redistribution

A manifest can pass validation while failures still cause data loss. Integration tests must exercise the full transaction and recovery lifecycle:

| Scenario | What to verify |
| --- | --- |
| Snapshot still `BUILDING` | No workers dispatched |
| Duplicate partition names or gap/overlap ranges | Preflight fails before any business write |
| Snapshot with sparse IDs | Zero dropped records even if a slice has few/zero rows |
| Worker crash before chunk commit | Uncommitted chunk re-runs accurately |
| Business DB commits before metadata saves | Replay creates zero duplicate outputs or side effects |
| Manager loses reply | Timeout is never treated as uncommitted; check metadata/reconciliation |
| Old worker still alive after timeout | No dual owners corrupting business effects |
| Restart same `JobInstance` | Keeps exact snapshot, partition names, and bounds |
| Change `gridSize`/worker slots | Old manifest mappings never silently shift |
| Mutate source after `READY` | Workers still read exact snapshot/version or fail loudly |
| Checkpoint key renamed across releases | Backward compatibility or migration tested |
| Remote worker on another host | Reads exact same input; serializer and repository metadata compatible |
| Worker using legacy end-inclusive SQL | Boundary fixture catches duplicate read |
| Many partitions / few workers | All partitions still dispatch and complete per policy |
| Valid filters/skips | Output reconciliation computes against post-filter expected set |
| DLQ retries / poison messages | Incomplete results blocked from publishing; runbook exists |

### When Is a Job Truly Complete?

Depending on business rules, a job may show Step `COMPLETED` while critical messages sit in a DLQ or side effects remain pending. Never publish final outputs solely from Batch status; enforce business gates and reconciliation.

### Idempotency Does Not Equal "No Duplicate Assignment"

A writer upsert can keep **the target table** deduplicated while two workers still read and process the same record. If processors call external APIs or emit events, duplicate assignments cause real harm. Fix manifest/reader assignment bugs at the source instead of leaning solely on unique constraints.

### Reprocessing Is Not Restarting

Restarting preserves a `JobInstance`'s identifying `JobParameters` and resumes saved state. A run with a new identifying `run.id` creates a new instance that may re-scan the entire snapshot; it requires separate output deduplication, side-effect guards, and reconciliation. Never call that resuming old checkpoints.

## 17. Performance of Coverage Validation and Gate Placement

With 40 million records and 80 partitions, a record-level assignment join across the entire snapshot costs notable I/O. Conversely, skipping validation altogether risks silent data loss discovered days later.

Recommended tiered validation gates:

| Tier | Timing | Relative cost | Detects |
| --- | --- | --- | --- |
| Range sanity | Before `READY`/dispatch | Low | Gaps, overlaps, and manifest bounds |
| Per-partition count | Post-capture, pre-`READY` | Low–medium depending on indexes | Count mismatch per range |
| Record assignment audit | Pre-`READY` or block-level audit | Medium–high | Unassigned or multiply-assigned records |
| Worker metadata | During execution | Low | Slow/failing workers and progress |
| Business reconciliation | Post-workers, pre-publish | Depends on row count/indexes | Missing, extra, or version/payload mismatches |
| Monitoring sampling | Continuous | Low if sampled properly | Early warning—**not full proof** |

### Illustrative Sizing Calculation

Suppose:

~~~text
Snapshot: 40,000,000 records
Partitions: 80
Average records: 500,000 / partition
Worker slots: 8
Each partition takes 120 seconds (assuming balanced)

Ideal wave count: 80 / 8 = 10
Ideal processing time:
10 * 120 = 1,200 seconds = 20 minutes
~~~

This is an **idealized** estimate ignoring skew, transactions, DB contention, checkpoints, dispatch, and reconciliation. If a coverage gate takes 90 seconds yet prevents a multi-million-record backfill, that cost is easily justified.

What is unreasonable is having **every worker re-scan the whole snapshot on every chunk** to check coverage; cost would scale by chunks × workers. Place pre-dispatch gates once on the manifest, and run output reconciliation once outputs settle.

### Resource Limits When Scaling

- `gridSize` does not equal thread/pod count.
- `JdbcCursorItemReader` can hold connections/cursors; more workers consume more DB pool slots.
- `JobRepository` writes metadata per step/chunk; excessive partitions and tiny commits inflate overhead.
- Coverage SQL joins need proper indexes/plans to avoid competing heavily for I/O against peak business workloads.
- Ranges split by ID width can have heavily skewed record counts. Measure `expectedCount`/bytes and duration per partition.
- Adding workers once the writer DB hits its ceiling increases lock waits, deadlocks, and retries without boosting useful throughput.

## 18. Observability: Metrics and Publish-Stop Thresholds

A practical metric set (names are suggestions, not provided out of the box):

| Metric | Meaning |
| --- | --- |
| `snapshot_expected_records` | Input records belonging to the snapshot |
| `partition_manifest_total` | Partitions scheduled for dispatch |
| `partition_gap_total` | Gaps detected in the manifest |
| `partition_overlap_total` | Overlaps detected |
| `unassigned_record_total` | Records with assignment = 0 |
| `multiple_assignment_record_total` | Records with assignment > 1 |
| `partition_failed_total` | Partitions failing policy criteria |
| `output_missing_key_total` | Required business keys missing |
| `output_extra_key_total` | Target keys absent from expected set |
| `output_version_mismatch_total` | Source version/payload mismatches |
| `reconciliation_duration_seconds` | Audit impact on the critical path |
| `unique_business_items_committed_per_second` | Useful throughput, excluding retries as new work |

Never place high-cardinality keys like `orderId` or `customerId` as time-series metric labels. Use access-controlled, sanitized logs/audits to investigate specific keys.

**Essential gates:**

1. **Pre-worker:** snapshot `READY`, range sanity PASS, expected counts/record assignment policy PASS.
2. **Post-worker:** all required partitions reached valid states and critical retries/DLQs are resolved.
3. **Pre-publish:** business output reconciliation PASS per the filter/transform contract.
4. **Post-incident:** preserve snapshots, manifests, execution metadata, and reconciliation logs for reproducibility.

A `JobExecution` marked `COMPLETED` while `output_missing_key_total > 0` must never automatically publish incomplete data as complete.

## 19. Runbook When Coverage Fails

When validators flag gaps, overlaps, or missing output records:

1. **Identify `snapshotId`, `JobInstance`, `JobExecution`, step/partition names, and deployed versions.**
2. **Halt publishing bad outputs** and stop further dispatches if the manifest is broken.
3. **Preserve evidence:** manifest copy, snapshot version, `StepExecution` metadata, query results, and sanitized logs.
4. **Classify across the three layers:** bad intervals, wrong assignment predicates, or writer/output defects.
5. **Inspect actual SQL:** `>= start`, `< end`, tenant predicates, timestamp precision, NULLs, and collation.
6. **Inspect the source:** did the `READY` snapshot actually stay immutable? Any late commits or source drift?
7. **Inspect checkpoints/restarts:** did names, ranges, or sort keys change meaning since the prior attempt?
8. **Inspect concurrency:** zombie workers, duplicate deliveries/replies, or incomplete transactions?
9. **Reconcile business keys, payloads/versions, and external non-DB side effects.**
10. **Pick deliberate remediation:** targeted backfill of missing keys with an idempotent writer, or reprocessing a fresh snapshot/job plan.
11. **Never delete `BATCH_*` tables or hand-edit serialized checkpoints** to "reset" state.
12. **Validate the fix in staging** using the exact failing snapshot, boundary IDs, and failure window.
13. **Add regression tests**, then re-run pre-dispatch and business reconciliation gates.
14. **Close the incident** only once input assignments and outputs are proven accurate; retain proper audit trails.

### Why Not Edit an In-Flight Manifest?

If worker `partition0001` already committed 80 chunks under `[251,501)` and you alter that partition to `[301,551)` inside the same `JobInstance`, the reader's checkpoint points into the middle of the old slice. Editing mappings mid-flight does not "automatically pick up missing records"—it causes **new bugs** and duplicates.

To change the split, design a **new job plan** or targeted key backfill with explicit authorization and ledgers. Never confuse checkpointed restarts with full reprocessing.

## 20. Scenario Exercise

A snapshot contains IDs:

~~~text
1, 2, 3, 5, 7, 8, 10, 11, 16, 18, 19
~~~

Global range `[1,20)`. Initial manifest:

~~~text
partition0000 = [1,7)
partition0001 = [7,13)
partition0002 = [13,20)
~~~

After a bad deploy, the manifest is changed to:

~~~text
partition0000 = [1,7)
partition0001 = [8,13)
partition0002 = [12,20)
~~~

Meanwhile, another worker build alters SQL to `order_id <= endExclusive`. One partition is `COMPLETED`, and another needs a restart.

**Questions:**

1. Under the **valid** manifest and `>= start AND < end`, which IDs does each worker receive?
2. Under the **broken** manifest, which ID has no assignment?
3. Does the broken manifest overlap in the key domain? Does any real snapshot record fall in that overlap?
4. If workers run `<= endExclusive` on the valid manifest, which boundary IDs can be read twice?
5. Why can total assignment count still equal snapshot count even with missing and overlapping records?
6. If `partition0001` is `COMPLETED` yet ID 10 is missing from output, which layers must you investigate?
7. If the chunk holding ID 10 committed successfully before the worker died ahead of metadata update, what must the restart protect?
8. If worker slots scale from 3 to 12 without changing the manifest, must input assignments change?
9. If ID 4 commits to the source **after** the snapshot is `READY`, does it belong to the old snapshot automatically?
10. If the processor filters out `status=INVALID` records, should you require `sourceCount=outputCount`?

### Suggested Answers

- **(1)** P0: `1,2,3,5`; P1: `7,8,10,11`; P2: `16,18,19`.
- **(2)** ID `7` belongs neither to P0 (end-exclusive) nor to P1 (starts at 8).
- **(3)** P1 `[8,13)` and P2 `[12,20)` overlap on `[12,13)`. Since the snapshot lacks ID 12, the **range is broken** even though no actual duplicate record assignment happened at ID 12.
- **(4)** ID `7` sits at the end of P0 / start of P1 and is read twice when P0 uses `<=7`. ID `13` is also a theoretical boundary, though absent from this snapshot.
- **(5)** One record assigned 0 times and one record assigned 2 times leave the sum unchanged.
- **(6)** Ranges/assignments may be fine while the reader, processor, writer, transaction, checkpoint, or filter dropped it. Reconcile business keys and versions.
- **(7)** Business-key writer idempotency, checkpointing within the exact snapshot/range, and zero duplicate side effects.
- **(8)** No. Execution slots can vary while frozen partition mappings remain immutable on restart.
- **(9)** Not by default. Snapshot membership is fixed; late commits follow delta/reprocess policies.
- **(10)** No if filtering is valid. Compute expected post-filter outputs and reconcile actual results against that set.

## Pre-Production Checklist

- [ ] Input membership and content versions are locked by `snapshotId`.
- [ ] Manifest keeps names, counts, and boundaries immutable for the same `JobInstance`.
- [ ] Validated global first/end bounds, adjacency, and positive widths for range partitions.
- [ ] Record-level audit verifies **assignments = 1**, not merely matching total counts.
- [ ] Expected counts are computed from the actual snapshot, never from ID interval width.
- [ ] Hash, composite, NULL, and timestamp keys have matching oracles and uniform semantics.
- [ ] `@StepScope` reader uses `StepExecutionContext` and identical predicates to the validator.
- [ ] Paging/checkpointing uses a unique sort key and recovers from valid commits.
- [ ] Writer prevents duplicates by business key; external side effects use ledgers/outboxes where needed.
- [ ] Reconciliation checks missing, extra, and mismatched versions per the filter/transform contract.
- [ ] Gates block publishing incomplete results even when workers report `COMPLETED`.
- [ ] Tested pre/post-commit crashes, redeliveries, restarts, and varying worker slot counts.
- [ ] Budgeted CPU/DB/metadata resources, tracked coverage metrics, and prepared investigation runbooks.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): `Partitioner`, local/remote partitioning, `StepExecution`, and scaling limits.
- [Spring Batch 5.2 – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): manager/worker APIs in 5.x.
- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch Reference – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): `JdbcCursorItemReader`, `ItemStream`, and checkpoints.
- [Spring Batch Reference – Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and worker parameters.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote partitioning/chunking.
- [PostgreSQL – Comparison Functions and Operators](https://www.postgresql.org/docs/current/functions-comparison.html): range predicates, `BETWEEN`, and NULL semantics.
- [PostgreSQL – Window Functions](https://www.postgresql.org/docs/current/functions-window.html): `LAG` and range ordering.
- [PostgreSQL – UNION, INTERSECT, EXCEPT](https://www.postgresql.org/docs/current/queries-union.html): key-set reconciliation and multiplicity.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): consistency of source snapshots.
- [Java SE 17 – Date and Time API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/package-summary.html): `Instant`, `LocalDate`, and `ZoneId`.

## Key Takeaway

**Verifying partition coverage means far more than looking at total records read by workers.** You need three verification tiers: (1) ranges cover the domain without overlapping; (2) every record in the immutable snapshot has **exactly one assignment**; (3) business outputs are complete, version-accurate, and free of duplicate side effects across retries and restarts. Keep snapshots, partition names, boundaries, and checkpoints stable within each `JobInstance`. Scaling concurrency only pays off when all three checks still pass: **the system must run faster without dropping, duplicating, or corrupting business results**.
