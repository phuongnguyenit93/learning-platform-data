# Measuring Data Size and Growth Rate to Design Scalable Spring Batch Jobs

A batch job that runs reliably today may fail to meet its completion window in a few months if data grows rapidly, per-record size shifts, or concurrent readers and writers increase. Therefore, before choosing **multi-threaded steps, parallel steps, partitioning, or remote processing**, you need to measure **how big the data is, how fast it grows, and which subset must actually be processed in each run**.

In the **Demand Analysis** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, this lesson covers measuring storage size, record counts, arrival rates, I/O volume, processing capacity, and growth trends—and translating those numbers into capacity requirements, architecture choices, and Spring Batch operational plans. The focus is on using reliable measurements to identify bottlenecks and size resources while accounting for thread safety, retry/restart behavior, and job windows.

## 1. What to Measure, and Which Questions It Answers

Never rely solely on a statement like "the table has 200 million rows" for design decisions. With that exact row count, a job updating 50,000 new records per day is completely different from a job rescanning all 200 million rows every night.

| Measurement Group | Question to Answer | Suggested Units |
| --- | --- | --- |
| Current volume | How many records exist at the source and how much storage do they occupy? | rows, GB/TB |
| Per-record size | How many bytes does an average/P95 row take? Are there large JSON/BLOB fields? | B/row, KiB/row |
| Arrival/change rate | How many records are inserted, updated, or deleted per hour/day? | rows/hour, GB/day |
| Volume to process | Does the job run full load, incremental, CDC, backfill, or reprocess? | rows/run, GB/run |
| Timing and peaks | Which hours concentrate the data; when must the job finish? | rows/min, minutes/run |
| Actual read/write I/O | How many bytes must the job read/write, and how many API calls must it make? | MB/s, writes/s, calls/s |
| Auxiliary storage | How much space do indexes, WAL/redo logs, staging, temp, metadata, and backups consume? | GB/TB |
| Growth and retention | Does volume grow linearly or seasonally? How long is data retained? | %/month, retention days |
| Distribution skew | Does a particular tenant, date, key, or partition hold most of the data? | P50/P95/max rows/partition |

**Three concepts to keep separate:**

1. **Dataset size**: total stored data (for example, a transactions table with 120 million rows).
2. **Workload size**: the portion of data a job touches in a single run (for example, 2.4 million rows generated that day).
3. **Processing capacity**: the actual rate at which the system processes that workload (for example, 3,200 rows/second after accounting for reading, processing, and committing).

Dataset size determines storage capacity and query performance; workload size and processing capacity determine whether the job meets its **batch window/SLA**.

## 2. Distinguishing Logical Size, Physical Size, and Data Movement

### 2.1. Logical Size

An initial estimate:

\[
S_{\text{logic}} \approx N \times \overline{s}
\]

Where:

- `N`: number of records within the measurement scope.
- `\overline{s}`: average logical data bytes per record.
- `S_{\text{logic}}`: total payload size at the data level, **excluding** indexes, storage overhead, WAL, or replication.

For example, with **120,000,000 rows** and an average payload of **900 B/row**:

\[
S_{\text{logic}} = 120{,}000{,}000 \times 900
= 108{,}000{,}000{,}000\text{ B} \approx 108\text{ GB}
\]

Here **GB uses base-10** (1 GB = 10⁹ bytes); if reported in GiB (1 GiB = 2³⁰ bytes), 108 GB is approximately 100.6 GiB. Always state units explicitly when reconciling database and cloud storage figures.

Averages tell only part of the story. A `description` or `metadata` field with highly variable size can cause partitions with equal row counts to incur very different I/O volumes. Also measure P50, P95, and P99, or group by record type where possible.

### 2.2. Physical Size

Storage footprint on DB/disk usually differs from logical size because of:

- Row headers, page alignment, MVCC/versioning, compression, and encoding.
- Indexes, partitioned indexes, TOAST/LOB storage, and materialized views.
- Dead tuples/bloat, vacuum/compaction, and storage layout strategies.
- WAL/redo logs, replication, backups, snapshots, and data retention.
- Temporary files for sorts/joins/hashes; intermediate staging tables and error/reject data.

Do not take `N × avgRowBytes` and declare it the disk space to provision. Measure table data, indexes, auxiliary storage, and batch-write expansion separately. Track these together:

| Metric | Meaning |
| --- | --- |
| `logical_payload_bytes` | Estimated business payload size. |
| `table_bytes` | Physical table/heap size reported by the DBMS. |
| `index_bytes` | Size of indexes supporting reads and writes. |
| `total_relation_bytes` | Physical size reported by the DB for the table and dependent objects. |
| `database_storage_used_bytes` | Actual space consumed on the volume/cluster. |
| `temporary_peak_bytes` | Peak surge during backfill, sorting, staging, or restarts. |

### 2.3. Data Movement Volume and I/O Amplification

A job does not simply "read once, write once." It may read source data, join/look up across another DB, write results, update indexes, write transaction logs, sync replicas, and retry. Measure or estimate:

\[
B_{\text{read/run}} \approx N_{\text{read}} \times s_{\text{read}}
\qquad
B_{\text{write/run}} \approx N_{\text{write}} \times s_{\text{write}}
\]

Then check **I/O amplification** (actual I/O divided by logical payload) using DB/storage monitoring, because this multiplier is not constant. For instance, a job reading 40 GB of logical payload while incurring 160 GB of disk reads due to poor access paths and queries will not improve merely by adding more workers.

## 3. Inventorying Sources, Targets, and Job Scope

Before measuring, map every path data takes through the system:

```mermaid
flowchart LR
    A["Source: DB / file / API"] --> B["Filter scope to run"]
    B --> C["Read + transform"]
    C --> D["Write output"]
    D --> E["Target DB / file / API"]
    B --> F["Checkpoint / JobRepository"]
    C --> F
```

For each source, record attributes that can change the amount of work:

| Inventory Field | Example to Confirm |
| --- | --- |
| Dataset name and owner | `orders` owned by the transactions team |
| Identifier/scope | Single tenant, multi-tenant, single region, system-wide |
| Event time vs. ingestion time | Business event time differs from DB ingestion timestamp |
| Data selection criteria | `created_at`, `updated_at`, `PENDING` status, CDC offset |
| Mutation types | Insert, update, delete, correction/backfill |
| Retention and archival | 90 days kept online, historical data in object storage |
| Distribution and partition key | By ID, date, tenant, hash; skew across groups |
| Re-run validity | Can writes be upserted/idempotent, and how late does data arrive? |

In particular, separate **changed records** from **new records**. A table with 2 million inserts and 8 million updates per day can generate a much larger CDC workload than an estimate based solely on net row growth. If backfills or corrections occur, measure out-of-schedule reprocessing volume as well.

## 4. Measuring Current Size from the Database

The SQL examples below illustrate **PostgreSQL** with table `analytics.orders`. Other database engines have their own statistics tools, catalogs, and syntax. Full-table counts on large tables can be very expensive: run measurements during appropriate windows, consider catalog estimates, and leverage existing operational metrics.

### 4.1. Using Catalogs for Fast Estimates

```sql
SELECT
    c.reltuples::bigint AS estimated_rows,
    pg_relation_size(c.oid) AS table_bytes,
    pg_indexes_size(c.oid) AS index_bytes,
    pg_total_relation_size(c.oid) AS total_relation_bytes
FROM pg_class AS c
WHERE c.oid = 'analytics.orders'::regclass;
```

- `reltuples` is an **estimate** that can be stale if statistics have not been updated; do not use it as an exact count or for transaction reconciliation.
- `pg_relation_size` is the main relation's storage size; `pg_total_relation_size` includes indexes and dependent objects. For partitioned tables, aggregate across physical partitions accurately rather than assuming the parent entry reflects all data.
- Capture the same metrics at fixed daily timestamps to build a time series. Record both capture timestamp and DB/schema/table to avoid comparing mismatched scopes.

When an exact count at a point in time is truly needed and load impact has been evaluated:

```sql
SELECT COUNT(*) AS exact_rows
FROM analytics.orders;
```

On very large tables, `COUNT(*)` typically scans large amounts of data; do not run it continuously for real-time dashboards. Use summary tables, counters maintained by ingest pipelines, or verified batch counts where appropriate.

### 4.2. Sampling to Understand Row Size

```sql
SELECT
    COUNT(*) AS sampled_rows,
    AVG(pg_column_size(o)) AS avg_row_bytes,
    MAX(pg_column_size(o)) AS max_row_bytes
FROM analytics.orders AS o TABLESAMPLE SYSTEM (1);
```

This samples **roughly 1% of pages**, does not guarantee exactly 1% of rows, and can be skewed if rows are written chronologically by date or tenant. `pg_column_size` reports PostgreSQL's internal representation size, which is not equivalent to network transfer bytes or physical I/O cost. For highly variable fields, take stratified samples by record type, tenant, and time; also inspect out-of-line payloads when LOB/TOAST is used.

You can store measurement results in a small stats table for long-term tracking instead of repeating expensive sampling during every batch run.

### 4.3. Measuring Daily Volume and Processing Scope

```sql
SELECT
    DATE(created_at AT TIME ZONE 'UTC') AS ingest_day_utc,
    COUNT(*) AS inserted_rows
FROM analytics.orders
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-08 00:00:00+00'
GROUP BY 1
ORDER BY 1;
```

This query uses half-open **[start, end)** boundaries to avoid double-counting across consecutive days. In production systems, verify whether `created_at` actually reflects **ingestion time** or only the business event time. An event created on Monday that arrives in the system on Wednesday must not be accidentally skipped when a batch scans only data "created yesterday."

For update streams, track `inserted_rows`, `updated_rows`, and `deleted_rows` separately (for example via CDC logs or audit tables). A query on `updated_at` can count *rows modified in an interval* but cannot distinguish multiple updates to the same row; measuring **change events** requires an event-tracking source.

On large tables, query only across appropriately indexed/partitioned time ranges; rely on pre-maintained hourly/daily aggregates if multi-month lookbacks are needed.

## 5. Measuring Workload Inside Spring Batch

Database metrics tell you the size of the source; Spring Batch metadata tells you **how much the job actually processed**. `JobRepository` stores `JobExecution` and `StepExecution` along with counters such as:

| Counter | Interpretation When Measuring Workload |
| --- | --- |
| `readCount` | Number of items returned by the reader for processing; not necessarily equal to DB rows scanned. |
| `writeCount` | Number of items successfully written by the batch step; not equivalent to target bytes or API call counts. |
| `filterCount` | Items filtered out by the processor returning `null`. |
| `readSkipCount`, `processSkipCount`, `writeSkipCount` | Items skipped in each phase under fault-tolerance rules. |
| `commitCount`, `rollbackCount` | Transaction/rollback activity, useful for estimating write overhead. |
| Status and timestamps | Job ending `COMPLETED`, `FAILED`, or `STOPPED`; duration per step and job. |

Do not use `writeCount` as the numerator for read throughput if the processor filters many items. When a job processes 10 million items but writes only 2 million, read rate and write rate are **two distinct metrics**.

The code sample below (Spring Batch 5.x API style) illustrates logging step results. It uses the JVM clock during the callback to approximate elapsed time; for canonical historical metrics, compute durations from timestamps persisted in `JobRepository` or a consistent monitoring system.

```java
import java.time.Duration;
import java.time.LocalDateTime;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public class BatchVolumeListener implements StepExecutionListener {
    private static final Logger log =
        LoggerFactory.getLogger(BatchVolumeListener.class);

    @Override
    public ExitStatus afterStep(StepExecution step) {
        LocalDateTime start = step.getStartTime();
        long elapsedMs = start == null
            ? 0L
            : Math.max(0L, Duration.between(start, LocalDateTime.now()).toMillis());

        double readPerSecond = elapsedMs > 0
            ? step.getReadCount() * 1_000.0 / elapsedMs
            : 0.0;

        log.info(
            "jobExecutionId={} stepExecutionId={} stepName={} status={} "
                + "read={} written={} filtered={} skipped={} commits={} "
                + "rollbacks={} elapsedMs={} readPerSecond={}",
            step.getJobExecutionId(),
            step.getId(),
            step.getStepName(),
            step.getStatus(),
            step.getReadCount(),
            step.getWriteCount(),
            step.getFilterCount(),
            step.getSkipCount(),
            step.getCommitCount(),
            step.getRollbackCount(),
            elapsedMs,
            readPerSecond);
        return null; // Keep the step's existing ExitStatus.
    }
}
```

Register the listener on the step being measured. In remote partitioning, record metrics **at the worker step per partition** and aggregate at the manager/job level; looking only at manager duration hides which partition is bottlenecked. Across many jobs/partitions, use Micrometer/Spring Batch monitoring to track latency distributions, throughput, and errors, and keep high-cardinality IDs in logs/traces rather than tagging every metric series.

**Note:** Counters on a `StepExecution` are finalized upon commit and metadata persistence. Retries, rollbacks, or job restarts can make *attempted* counts differ from *newly persisted* counts. Measure target data growth by counting existing/modified records at the target at an appropriate snapshot, rather than naively summing `writeCount` across all runs.

## 6. Measuring Data Growth Over Time

Measuring data at multiple points in time lets you separate **net growth** from **churn/throughput volume**.

### 6.1. Absolute, Relative, and Time-Normalized Growth

Given total size or total row count at two timestamps:

\[
\Delta S = S_{t_2} - S_{t_1},\qquad
g_{\text{period}} = \frac{S_{t_2}-S_{t_1}}{S_{t_1}}\times100\%
\]

Over `d` consecutive days:

\[
G_{\text{day}} = \frac{S_{t_2}-S_{t_1}}{d}
\]

For example, if logical data grows from 108 GB to 151.2 GB over 20 days:

- Net growth: `43.2 GB`.
- Average rate: `2.16 GB/day`.
- Growth vs. initial snapshot: `40% in 20 days`.

These numbers do not capture the full volume **flowing through** the system when deletions or retention apply. For instance, if 10 GB are added and 8 GB deleted in a day, net storage grows by only 2 GB, yet the ingest batch still processes 10 GB of input and the DB still incurs delete/compaction cost.

### 6.2. Growth Patterns to Distinguish

| Pattern | Characteristics | Operational Consequence |
| --- | --- | --- |
| Linear | Adds a roughly fixed amount each day. | Straightforward capacity and batch-window planning. |
| Percentage / compounding | Volume grows by `g%` per period. | Long-term linear extrapolation will under-provision capacity. |
| Seasonal / cyclic | Large spikes at month-end, holidays, or settlement cycles. | Must size for peak demand, not just averages. |
| Event-driven | Tenant onboarding, historical imports, new campaigns. | Requires backfill plans and temporary burst capacity. |
| With retention | Old records are deleted or tiered to cold storage. | Live storage may stay flat while write volume keeps growing. |
| Growing record size | New JSON fields, extra columns, attachments. | Bytes/day grow even when rows/day stay constant. |

If volume grows by `r` per month, an illustrative model is:

\[
V_m = V_0(1+r)^m
\]

Where `V_m` is the **new volume generated in month m**, not automatically total stored data. Total storage also depends on deletes, retention, compression, updates, and data partitioning.

### 6.3. Collecting High-Quality Time Series

To ensure snapshots are comparable, store each snapshot with:

```json
{
  "capturedAt": "2026-11-26T00:00:00Z",
  "source": "analytics.orders",
  "scope": "all-active-tenants",
  "rowCount": 120000000,
  "rowCountType": "estimate",
  "logicalAvgRowBytes": 900,
  "physicalTableBytes": null,
  "physicalIndexBytes": null,
  "insertedRows24h": 2400000,
  "updatedRows24h": 800000,
  "deletedRows24h": 100000,
  "eventTimeZone": "UTC"
}
```

A `null` value indicates an unmeasured metric—never silently treat it as 0. Record the measurement source and whether it is an estimate or exact count. Use a consistent capture schedule aligned with timezone and batch times. A few sample days are insufficient to infer long-term growth; cover at least weekly cycles and peak business periods.

## 7. Translating Growth Rates into Per-Run Workload

Job frequency is independent of data arrival rate. When data arrives continuously, jobs running every 15 minutes, hourly, or nightly accumulate different batch sizes:

\[
N_{\text{run}} \approx
\lambda_{\text{avg}}\times\Delta t + N_{\text{late}} + N_{\text{reprocess}}
\]

Where `\lambda_{\text{avg}}` is the rate of records **needing processing** per unit time, `\Delta t` is the interval between runs, and `N_{\text{late}}` and `N_{\text{reprocess}}` are additional volumes from late-arriving data and reprocessing. When deadlines are strict, use **peak/P95 values** instead of averages alone.

For example, with 2.4 million new records/day:

| Schedule | Avg Rows/Run | What to Evaluate |
| --- | ---: | --- |
| Once/day | 2,400,000 | Is the overnight batch window wide enough? |
| Once/hour | 100,000 | Can peak-hour traffic be several times higher than the average? |
| Every 15 min | 25,000 | Is startup, transaction, and metadata overhead significant? |

If the job scans the entire table daily, `N_run` is **all existing rows**, not just the 2.4 million new rows. As data accumulates, full-scan duration (and DB cost) grows with table size even if the daily insert rate stays flat.

**Especially for incremental loads:** watermarks must rely on a clearly defined attribute (ingestion timestamp, CDC offset, sequence ID, etc.) and be updated **only after successful writes**. Use `[from, to)` intervals or equivalent checkpoints, handle late-arriving data, and ensure writers are idempotent so retries/restarts never duplicate results.

## 8. Forecasting Storage for 30, 90, and 365 Days

Suppose the initial snapshot shows:

- Total rows: **120 million**.
- Average logical payload: **900 B/row**.
- Average daily inserts: **2.4 million**, assumed steady.
- No retention, deletion, or row-size changes applied yet.

Then:

\[
N_d = 120{,}000{,}000 + 2{,}400{,}000d
\]
\[
S_d \approx N_d\times900\text{ B}
\]

| Horizon | Projected Total Rows | Projected Logical Payload |
| --- | ---: | ---: |
| Day 0 | 120 million | 108 GB |
| After 30 days | 192 million | 172.8 GB |
| After 90 days | 336 million | 302.4 GB |
| After 365 days | 996 million | 896.4 GB |

This is a **baseline model**, not an exact prediction. Build at least three scenarios:

1. **Baseline:** insert volume and row size remain as currently observed.
2. **Accelerated growth:** monthly ingest grows, or average row size increases after adding fields.
3. **Spike/backfill:** sudden jump in rows or size from historical data imports.

If policy retains only 180 days of data online, account for daily deletes/archival and when the policy takes effect. Once the system reaches steady state with constant ingest, online data from the insert stream alone holds about `2.4 million × 180 = 432 million` rows, or `388.8 GB` of logical payload, **if every row lives exactly 180 days**. This figure will not hold immediately on day 180 if the initial dataset had a different age distribution.

Storage provisioned for the system must separately account for physical storage, indexes, WAL, staging, backups, replicas, peak/temp space, and operational headroom. Never apply a single fixed multiplier across all databases or data types.

## 9. Converting Data Volume into Throughput and Worker Requirements

### 9.1. Required Throughput to Meet the SLA

Suppose an incremental batch must process 2.4 million items within **20 minutes**:

\[
T_{\text{minimum}} =
\frac{2{,}400{,}000}{20\times60}
=2{,}000\ \text{items/s}
\]

If you want to keep **25% capacity headroom** (using at most 75% of observed capacity in an equivalent setting):

\[
T_{\text{capacity target}} =
\frac{2{,}000}{0.75}
\approx 2{,}667\ \text{items/s}
\]

This is an **end-to-end** capacity target, including reading, processing, writing, committing, and overhead. Never take raw reader speed or peak throughput from the first few seconds as the capacity of the entire job.

If the same pipeline must also catch up on 600,000 late-arriving items, the effective workload becomes 3 million items and target capacity must be recalculated. In addition, total job duration includes opening connections, preparing partitions, aggregating results, cleanup, and potential overlap with other jobs.

### 9.2. Estimating Worker Count and Verifying via Load Tests

Suppose one worker measures **650 items/s** on representative data. With multiple workers, average per-worker efficiency drops to **70%** due to resource contention. Estimate:

\[
P_{\text{needed}} =
\left\lceil\frac{2{,}667}{650\times0.70}\right\rceil
=6\ \text{workers}
\]

The number 6 is only a starting point for **load testing**, not a performance guarantee. Scaling may be sublinear when multiple workers simultaneously:

- Read the same table/index, adding IOPS and DB connections.
- Write to the same table/keys, causing lock contention or WAL growth.
- Call the same rate-limited API.
- Split into too many tiny partitions, increasing coordination overhead.
- Use non-thread-safe readers/writers or an undersized connection pool.

**Comparison:** If instead of incremental loads you perform a full scan of 120 million rows, finishing in 4 hours requires at least:

\[
\frac{120{,}000{,}000}{4\times3{,}600}
\approx8{,}333\ \text{items/s}
\]

That requirement is far higher than the incremental 2,000 items/s. Before adding more workers, consider **reducing the amount of work** through CDC/incremental reads, proper indexing, partition pruning, or scoped processing.

### 9.3. Concurrency Stepping Experiments

Keep workload, data, and target configuration comparable and test 1, 2, 4, and 8 workers or suitable concurrency levels. For each data point:

| Workers | End-to-End Throughput | Duration | DB CPU/IO | P95 Latency/Locks | Assessment |
| ---: | ---: | ---: | --- | --- | --- |
| 1 | Measured | Measured | Measured | Measured | Baseline |
| 2 | Measured | Measured | Measured | Measured | Compare vs. 1 |
| 4 | Measured | Measured | Measured | Measured | Check marginal scaling |
| 8 | Measured | Measured | Measured | Measured | Locate saturation point |

Never fill in hypothetical numbers as if they were real benchmark results. When throughput stalls while DB CPU or lock waits climb, you have hit a bottleneck outside worker compute capacity. Optimize data access, transactions, partition layout, or throttle target load.

## 10. Analyzing Distribution for Effective Partitioning

Partitioning only works well when data slices are relatively independent and can run concurrently. Two partitions with equal row counts do not necessarily take equal time: one slice may hold larger records, require more API lookups, or contain bad data.

For example, measure:

- `count(*)` and estimated bytes by date, tenant, status, and key range.
- P50/P95/max partition execution duration from `StepExecution`.
- Skips, retries, rollbacks, and commits per partition.
- Spread between the fastest and slowest partition.

With `gridSize=8`, if seven partitions finish in 1 minute while the eighth takes 12 minutes, total manager step time is still dragged out by the eighth partition. Typical causes are **data skew**, differing query plans, target resource contention, or an overly broad partition range.

Choosing a partition key must account for:

1. **Work isolation:** Each item belongs to exactly one partition within a run, unless the business logic supports idempotent duplicates.
2. **Optimizable queries:** Prefer predicates enabling index seeks/range scans or partition pruning; avoid having many workers perform full-table scans.
3. **Load balance:** Use histograms and actual row/byte counts; avoid uniform numeric ID ranges if IDs are sparse or certain tenants are "heavy."
4. **Restart stability:** Ranges and checkpoints are saved in `ExecutionContext`; never alter partitioning rules mid-flight in ways that drop or duplicate records.
5. **Resource limits:** Count total connections to sources/targets, threads, heap, API requests/s, and metadata volume written to `JobRepository`.

Remote partitioning is useful when partitions must be distributed across multiple processes/machines, though you must also measure broker backlog, dispatch/reply latency, and metadata overhead. If the main bottleneck sits at the source storage or DB, adding remote workers can make matters worse.

## 11. Accounting for Failures, Retries, Restarts, and Late Data

**Data growth rate** and **actual processing volume** can diverge widely when batches fail frequently. A capacity plan built solely around clean runs easily falls short during catch-up.

Also measure:

| Operational Metric | Impact on Workload Size |
| --- | --- |
| Retried items and retry rate | Increases read/write/API calls even when unique item count is unchanged. |
| Job downtime | Accumulates backlog requiring catch-up processing. |
| Recovery backlog | Can be several times larger than a normal cycle's workload. |
| Late-arriving data | Requires lookback query windows or reliable CDC offsets. |
| Reprocessed/backfilled items | Adds load on top of normal ingest growth. |
| Checkpoint/commit duration | Can rise if chunks are too large or `JobRepository` is overloaded. |

Example: ingesting 2.4 million items/day, the job stops for **3 days** without parallel catch-up capacity. The backlog reaches roughly **7.2 million items**, excluding new items arriving during recovery and replayed records. If one batch window can handle only 2.4 million items, you need a dedicated recovery schedule or extra capacity/window length.

When designing restarts, never deduce "7.2 million items remaining" solely from a failed job's `readCount`: committed chunks may already be done, some chunks rolled back, and external systems may have received side effects prior to the crash. Cross-check checkpoints, `StepExecution` state, and writer idempotency to determine the exact scope that needs reprocessing.

## 12. Choosing a Scaling Strategy from Measurements

| Signal from Data | Priority Investigation / Solution | When to Consider Scaling Out/Up |
| --- | --- | --- |
| Nightly full-table scan despite very few new rows | Incremental load, watermarks, CDC, index/partition pruning. | Only after eliminating unnecessary work. |
| CPU-heavy processor, DB and target have spare capacity | Measure CPU, memory, GC; consider multi-threaded step if components are safe. | While single-JVM scaling helps and thread safety is solid. |
| Multiple independent steps running sequentially inflate duration | Check data dependencies; parallel steps. | When concurrent steps do not heavily contend for shared resources. |
| Large dataset splittable into independent ranges | Local partitioning, check data skew and checkpoints. | When slices can run and restart independently. |
| Multiple machines needed, one JVM hits resource limits, data splittable | Remote partitioning. | When the broker, `JobRepository`, and DB/target handle the concurrency. |
| Manager reads/transforms and sends prepared items to workers | Evaluate remote chunking and messaging overhead. | When distributing chunk processing/writes beats distributing partitions. |
| DB/target saturated, adding workers fails to raise throughput | Optimize SQL/indexes/I/O, transactions, connection pool, reduce contention. | Scale workers only after removing this barrier. |

There is no universal row-count threshold like "above 10 million you must partition." Decisions must rely on **per-run workload, item size, measured throughput, batch window, data distribution, restart safety, and resource limits**.

## 13. Pre-Design Assessment Report Template

A concise report for stakeholders and operations can follow this structure:

```yaml
dataset: analytics.orders
measurement_window: "2026-10-27..2026-11-25"
timezone: UTC
baseline:
  total_rows: 120000000
  row_count_method: "estimate"
  mean_payload_bytes: 900
  logical_payload_gb: 108
growth:
  average_inserted_rows_per_day: 2400000
  average_logical_gb_per_day: 2.16
  peak_rows_per_hour: null  # Not yet measured
  updated_rows_per_day: null
job:
  mode: incremental
  interval: daily
  expected_rows_per_run: 2400000
  batch_window_minutes: 20
capacity:
  minimum_rows_per_second: 2000
  target_with_25pct_headroom_rows_per_second: 2667
risks:
  - "Must measure peak ingest and late-arriving data"
  - "Throughput under concurrent multi-worker writes not yet evaluated"
  - "WAL, indexes, and peak temporary storage not yet measured"
```

This is **sample data** for illustration, not measurements from a real system. An official report must state methodology, scope, timestamps, sample size, margin of error, confidence level, and the person accountable for validating the figures.

## 14. Hands-On Exercise: Validating a Scaling Plan with Numbers

A system receives an average of 1.2 million orders/day, with a P95 peak day of 3 million orders. Each input record is roughly 1,000 bytes. The job runs once per day and must finish within 15 minutes. In a test run with representative data, the actual pipeline processes 1,500 items/second.

**Questions:**

1. What is the daily average and P95 peak-day logical input payload volume?
2. What is the minimum throughput required to finish within 15 minutes on the P95 day?
3. Why can you not conclude with certainty that running two workers will meet the SLA?
4. What factors must be measured before choosing to partition by `order_id`?

**Solution hints:**

- Normal day: `1.2 million × 1,000 B = 1.2 GB` of logical payload.
- P95 day: `3 million × 1,000 B = 3 GB` of logical payload.
- Required: `3,000,000 / (15 × 60) ≈ 3,334 items/s`, **before headroom**.
- Two workers yield at most `2 × 1,500 = 3,000 items/s` even under ideal linear scaling, which is already below the requirement; DB contention could push actual throughput lower still.
- You must check ID/tenant/date distribution, query indexes, per-record-type processing cost, DB/target limits, transactions, independent range splitting, and partition restart behavior.

If you can also measure late-arriving data rates or post-outage backlogs, recalculate workload and worker counts under worst-case scenarios. The goal is a **capacity plan verifiable by benchmarks**, not one built solely on average volume.

## 15. Common Pitfalls

- **Counting total rows instead of measuring workload:** failing to separate full scans from incremental loads.
- **Multiplying row count by average size and calling it disk usage:** ignoring indexes, bloat, WAL, backups, and replication.
- **Relying on a single snapshot:** missing growth trends, daily/hourly peaks, and shifting item sizes.
- **Treating statistical estimates as exact counts:** causing mistakes in reconciliation or fine-grained sizing.
- **Measuring only `writeCount`:** overlooking filtered/skipped items, rollbacks, API calls, and lookup reads.
- **Extrapolating single-worker speed linearly:** forgetting database, network, broker, pool, and lock limits.
- **Ignoring restarts and backlogs:** having enough capacity for normal days but failing to catch up after incidents.
- **Partitioning by equal ID ranges without checking data skew:** leaving idle workers waiting on one very slow partition.
- **Ignoring data retention:** overestimating online storage growth or underestimating deletion overhead.
- **Omitting timestamps, scopes, or units:** teams reporting GB, GiB, logical payload, and disk size with incomparable numbers.

## 16. References and Further Reading

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): choosing multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking.
- [Spring Batch Reference – Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): measuring execution time and job/step outcomes.
- [Spring Batch Reference – JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): job/step metadata and state persistence for restarts.
- [PostgreSQL Documentation – Database Object Size Functions](https://www.postgresql.org/docs/current/functions-admin.html): `pg_relation_size`, `pg_indexes_size`, and `pg_total_relation_size`.
- [PostgreSQL Documentation – Planner Statistics](https://www.postgresql.org/docs/current/planner-stats.html): understanding planner estimates and their limitations.

> **Key takeaway:** Measuring data size must go hand-in-hand with measuring **growth rate**, **actual per-run workload**, and **end-to-end throughput**. Only with all four metric groups do you have a solid basis for choosing a Spring Batch scaling strategy, sizing resources, reserving headroom, and designing reliable retry/restart behavior.
