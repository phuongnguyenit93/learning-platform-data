# Windowed Pre-Aggregation for Statistical Queries

With **Spring Data Cassandra**, writing individual measurement events is natural: devices send temperatures, systems record clicks, or services emit timestamped logs. Yet when dashboards ask **“hourly averages over seven days”, “yesterday's transaction total”**, or **“error counts in five-minute windows”**, scanning millions of raw events and aggregating on every request is rarely viable.

**Windowed pre-aggregation** transforms detailed event streams into statistical records with explicit time scopes: one row per hour, per five minutes, or per day, depending on the query contract. In Apache Cassandra, this technique is especially valuable because the database is designed **around access paths and partition keys**: Cassandra is not an OLAP warehouse capable of cheap arbitrary cluster-wide `GROUP BY` queries.

This lesson belongs to the **Time-Series Data** chapter of the `SPRING_DATA_CASSANDRA` module. We will design both the raw event table and the summary table, distinguish *event time* from *processing time*, select windows, handle late and duplicate events, publish statistical snapshots safely, read via `CqlTemplate`/Spring Data, and evaluate performance, consistency, paging, and data lifecycle.

## 1. Why Do Time-Based Statistics Need a Dedicated Read Table?

Suppose a tenant has thousands of devices. Each device sends one temperature sample per second. A screen needs a chart of **24 hourly points** for one device on a UTC day, showing sample count, sum, minimum, maximum, and average.

Two strategies:

| Strategy | What Does the Query Read? | Primary Cost |
| --- | --- | --- |
| **Compute on read** | All raw events over 24 hours, then `count/sum/min/max` in service | Rows and bytes scale with event count; repeated read/aggregation CPU |
| **Pre-aggregate** | At most 24 materialized hourly summary rows | Extra pipeline processing and writes; update reconciliation required |

If a device emits one sample/second, a single day holds **86,400 samples**, while an hourly chart only needs **24 points**. This example illustrates row counts, **not a Cassandra speed benchmark**: actual performance also depends on partition size, SSTable structure, replication, device counts, and concurrent load.

Pre-aggregation **does not reduce ingest work by itself**; data must still be read/processed at least once to compute metrics. The main win is shifting repeated calculations away from every dashboard viewer into a **schedulable pipeline**, serving many requests from the same precomputed results.

```mermaid
flowchart LR
    P["Sensor / event producer"] --> S["Durable event source"]
    S --> RAW["Raw event table by device + day"]
    S --> AGG["Window aggregator + dedup / checkpoint"]
    AGG --> HOURLY["Hourly aggregate read model"]
    HOURLY --> API["Spring Data Cassandra / CqlTemplate"]
    API --> UI["24-point dashboard / statistics"]
    RAW -. "Controlled replay or backfill" .-> AGG
```

An **aggregated read model** is derived data. Clearly distinguish the **source of truth** capable of rebuilding state from the tables optimized for queries. Having only counters or summary tables with no canonical event source makes investigating double counts or missing increments after network failures nearly impossible.

## 2. Choosing the Right Time Window Type

A *window* is defined by **time boundaries** and the rule assigning events to windows.

| Window Type | Example | Storage/Read Pattern |
| --- | --- | --- |
| **Tumbling** (non-overlapping) | `[10:00,11:00)`, `[11:00,12:00)` | Each event belongs to **exactly one hour window**; easy to sum and roll up |
| **Hopping** (step smaller than length) | 60-minute window updated every 15 minutes | An event can belong to multiple windows; factor in duplication cost |
| **Sliding** (slides relative to query time) | “Last 60 minutes” at 10:37 | Can read minute buckets and sum them; boundary edges need handling |
| **Session** | Group events until 30 minutes of inactivity | Data-driven boundaries; harder with late-arriving events |

This lesson uses **UTC tumbling hourly windows** as the primary design. Each window uses a **half-open** interval `[start, end)`: the start timestamp is included, and the end timestamp belongs to the next window. Thus an event at exactly `11:00:00Z` is never counted in both hour 10 and hour 11.

A query wanting “the last 60 minutes” at `10:37` **is not equivalent** to reading the full `09:00` and `10:00` hourly buckets; that includes data outside `[09:37,10:37)`. When minute-exact precision is required, store minute buckets, read raw edge events, or build a dedicated sliding-window pipeline.

### How to Choose Window Width

- **UI resolution:** a 24-point/day chart → hourly buckets are an obvious candidate.
- **Update latency:** error alerts within five minutes need smaller buckets or a dedicated streaming pipeline.
- **Frequency and hot keys:** too many mutations targeting a single window can cause contention.
- **Returned row count:** one year of minute buckets ≈ 525,600 rows per series; never let one API call read all of them by default.
- **Event lateness:** events arriving hours late may require revising older windows and cascading to daily/monthly rollups.
- **Retention:** keep fine granularity for fewer days, coarser granularity for longer.

There is no single optimal bucket for all use cases. Start from the **query contract and SLA**, then pick the appropriate window type and width.

## 3. Event Time Differs from Processing Time

Suppose a device measures at **10:59:58Z**, loses network connectivity, and only delivers at **11:03:20Z**. Which window should the event belong to?

- By **event time**: `[10:00,11:00)`.
- By **processing time**: `[11:00,12:00)`.

For a chart reflecting **actual measurement time**, use *event time*. For a report on “requests processed by the server per hour”, *processing time* may fit. Document the time source explicitly in every metric definition.

```text
10:00                    11:00                    12:00 UTC
|-------------------------|-------------------------|
           ^ actual event 10:59:58
                                 ^ processed at 11:03:20

Window by event time:      [10:00, 11:00)
Window by processing time: [11:00, 12:00)
```

### Standardize on UTC, Never Default Timezone

In Java, a simple hourly assignment looks like:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;

Instant occurredAt = event.occurredAt(); // validated time source
Instant hourStart = occurredAt.truncatedTo(ChronoUnit.HOURS);
LocalDate bucketDay = hourStart.atZone(ZoneOffset.UTC).toLocalDate();
```

Every producer, worker, and reader must agree on:

1. **Bucket timezone**, e.g., UTC rather than `ZoneId.systemDefault()`.
2. **Timestamp precision**: CQL `timestamp` stores millisecond precision; if events contain nanoseconds, enforce a consistent rounding/truncation policy.
3. **`[start,end)` boundaries** and midnight handling.
4. **Missing timestamps or skewed device clocks:** reject, use server time, or attach quality flags without silently altering metric definitions.

If reports mean “customer's local day” (e.g., `Asia/Ho_Chi_Minh`), that is a separate contract. Never arbitrarily convert UTC to local days inside the ingest path; consider timezones, DST where applicable, and recomputation needs when configured timezones change.

## 4. Raw Event Table for Traceability and Reconstruction

A raw event table keyed by tenant, device, and UTC day:

```sql
CREATE TABLE sensor_event_by_device_day (
    tenant_id     text,
    device_id     text,
    event_day     date,
    occurred_at   timestamp,
    event_id      uuid,
    metric_name   text,
    sample_value  decimal,
    PRIMARY KEY ((tenant_id, device_id, event_day),
                 occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Example reading detailed data to verify one window:

```sql
SELECT occurred_at, event_id, metric_name, sample_value
FROM sensor_event_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?;
```

The query targets a single daily partition of one device and bounds by clustering key `occurred_at`. It **does not efficiently filter by `metric_name`** because `metric_name` is a regular column. If one device emits many metrics and reading one metric at a time is a hot path, consider placing `metric_name` in the partition key of another raw table or suitable read model.

**Duplicate caveat:** `event_id` is in the clustering key, yet the example primary key also includes `occurred_at`. Two submissions sharing an event ID with **two different timestamps** can create two rows. If system-wide deduplication is required, use a canonical event ID and reliable dedup/log source; an `INSERT` into this raw table alone does not guarantee event uniqueness across all partitions.

In high-throughput systems, daily buckets can create **overly wide partitions**. Measure partition sizes, events/s, and retention, then consider hourly buckets or controlled sharding. Never choose a bucket solely because the topic is “time-series”.

## 5. Hourly Summary Table: Primary Read Model

Suppose the dashboard queries **one metric of one device for one day**. Design the summary table directly around that read path:

```sql
CREATE TABLE metric_hourly_by_device_day (
    tenant_id         text,
    device_id         text,
    metric_name       text,
    bucket_day        date,
    hour_start        timestamp,
    event_count       bigint,
    sum_value         decimal,
    min_value         decimal,
    max_value         decimal,
    source_checkpoint text,
    revision          bigint,
    PRIMARY KEY ((tenant_id, device_id, metric_name, bucket_day),
                 hour_start)
) WITH CLUSTERING ORDER BY (hour_start ASC);
```

Column breakdown:

| Field | Role |
| --- | --- |
| `tenant_id, device_id, metric_name, bucket_day` | **Composite partition key** routing one metric series per device/metric/day |
| `hour_start` | **Clustering key**, start timestamp of each UTC hourly window |
| `event_count` | Number of valid, unique events per metric definition |
| `sum_value` | Arithmetic sum of samples in the window |
| `min_value, max_value` | Extrema in the window; may be absent when the window is empty |
| `source_checkpoint` | Source offset/position processed by the projector, scoped appropriately |
| `revision` | Snapshot version for guarding concurrent writes |

With this design, one day holds **at most 24 hourly rows** per tenant/device/metric combination, rather than scanning every raw event when opening a chart. Summary columns use **regular `bigint`/`decimal`**, **not CQL `counter`**. Thus, the projector can publish **absolute results** for a window when recomputing from a trusted source.

Example row:

```text
tenant_id = tenant-a
device_id = sensor-7
metric_name = temperature
bucket_day = 2026-11-25
hour_start = 2026-11-25T10:00:00Z
event_count = 60
sum_value = 1500.0
min_value = 21.5
max_value = 28.1
source_checkpoint = stream-3/offset-98765
revision = 4
```

The average for this hour is `1500.0 / 60 = 25.0`. `source_checkpoint` is merely an **example checkpoint label**; ordering and comparability of offsets across distinct stream partitions must be defined by the pipeline, never by arbitrary string comparisons to decide which data is newer.

### CQL Window Read Within One Partition

```sql
SELECT hour_start, event_count, sum_value,
       min_value, max_value, source_checkpoint, revision
FROM metric_hourly_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND metric_name = ?
  AND bucket_day = ?
  AND hour_start >= ?
  AND hour_start < ?
LIMIT 24;
```

This query matches the schema: **full partition key** and valid range predicate on the clustering key. `LIMIT 24` only caps returned rows; it will not make a query missing partition keys efficient. To read 48 hours spanning two UTC days, the service must query the relevant daily partitions and merge chronologically.

## 6. Which Statistics Must Be Stored for Accurate Rollups?

For window `w`, let the set of valid, unique events be `E_w`. Fundamental quantities:

\[
N_w = |E_w|, \qquad
S_w = \sum_{e\in E_w} x_e, \qquad
\bar{x}_w = \frac{S_w}{N_w}\quad(N_w>0)
\]

Suppose two hours exist:

| Hour | Sample Count `N` | Sum `S` | Average |
| --- | ---: | ---: | ---: |
| 10:00–11:00 | 60 | 1,500 | 25 |
| 11:00–12:00 | 30 | 900 | 30 |

True average across both hours:

\[
\bar{x}_{2h}=\frac{1500+900}{60+30}
=\frac{2400}{90}\approx 26.67
\]

**Never take `(25+30)/2 = 27.5`** when the two hours have unequal sample counts. When rolling up from hours to days, **sum totals and counts first, then divide**—never average precomputed sub-averages.

Composable aggregations:

| Higher-Level Metric | How to Roll Up from Smaller Windows |
| --- | --- |
| Count | Sum `event_count` |
| Sum | Sum `sum_value` |
| Average | `SUM(sum_value) / SUM(event_count)` |
| Minimum | Take `MIN(min_value)` across non-empty windows |
| Maximum | Take `MAX(max_value)` across non-empty windows |
| Distinct users | **Never** sum `distinct_count` if the same user can appear across multiple windows |
| Median/p95/p99 | **Never** average medians/p95s to compute exact percentiles |

Metrics like *distinct* counts, percentiles, or histograms require **mergeable derived data structures** (e.g., sketches/histograms with defined error bounds) or recomputation from raw events. Never promise exact percentiles just because each window stored a `p95` number.

### Modified or Deleted Events Complicate Extrema

If events are append-only, `min/max` can update incrementally from new samples. However, if an event that held the minimum value is **retracted or amended**, you cannot derive the new `min` by subtracting a delta from the old number. You must recompute the window from valid sources or maintain richer state—another reason to support **summary rebuilds**.

## 7. Pre-Aggregation Pipeline with Explicit Checkpoints and Boundaries

A reliable pipeline does not just grab an event and run `UPDATE count = count + 1`. It must track **processed events, window state, and published checkpoints**:

```mermaid
flowchart TD
    E["Durable event stream / canonical events"] --> V["Validate + normalize event-time"]
    V --> U["Deduplicate by event_id and policy"]
    U --> W["Assign UTC window start"]
    W --> A["Compute count/sum/min/max"]
    A --> P["Publish snapshot with revision/checkpoint"]
    P --> DB[("Cassandra hourly read model")]
    DB --> Q["Query by partition key"]
    Q --> UI["Dashboard"]
    E -. "Replay/backfill" .-> A
```

Implementations may use a stateful stream processor keyed by window, a batch job for closed windows, or a micro-batch worker recomputing touched windows. The exact tool matters less than these invariants:

1. Event IDs/keys must remain **stable across retries**.
2. Every valid event lands in **the exact policy-defined window**.
3. Windows carry a **revision/checkpoint** identifying the published result.
4. On reprocessing, the system can **republish the identical result** or reconcile without double-counting.
5. When a window updates due to late arrivals, affected **higher-level rollups** must update too.
6. Error/timeout handling must never silently drop events or assume Cassandra writes succeeded.

**Never equate Cassandra's ACK with the message broker's ACK.** A pipeline can crash after writing a summary but before checkpointing the event source; replaying a non-idempotent delta double-counts the summary. Conversely, checkpointing too early loses derived metrics.

## 8. Recomputing and Writing Absolute Snapshots Instead of Blind Delta Increments

Suppose window 10:00–11:00 is computed from a set of valid events with unique IDs:

```text
Batch run 1: N=100, S=2520, revision=1, checkpoint=C1
Batch run 2: late event arrives -> N=101, S=2549, revision=2, checkpoint=C2
```

If the projector writes **absolute values** `N=101, S=2549` for that window into a regular scalar table, recomputing from the same source reproduces **the same business result**. Still, guard against **an older projector overwriting a newer snapshot**, since Cassandra reconciles scalar cells by write timestamp; never assume “this batch has a higher checkpoint” guarantees mutations land in order.

### Initial Window Creation with Conditional Insert

```sql
INSERT INTO metric_hourly_by_device_day
    (tenant_id, device_id, metric_name, bucket_day, hour_start,
     event_count, sum_value, min_value, max_value,
     source_checkpoint, revision)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
```

### Updating a Window with Version / Optimistic Locking

```sql
UPDATE metric_hourly_by_device_day
SET event_count = ?,
    sum_value = ?,
    min_value = ?,
    max_value = ?,
    source_checkpoint = ?,
    revision = ?
WHERE tenant_id = ?
  AND device_id = ?
  AND metric_name = ?
  AND bucket_day = ?
  AND hour_start = ?
IF revision = ?;
```

Suppose `revision` is currently 1, and the projector wants to publish version 2. It sends absolute values with `IF revision = 1`, and **must inspect `[applied]`** from the LWT:

- `true`: the new snapshot revision was applied conditionally.
- `false`: a competing change occurred; re-read revision/checkpoint and decide whether to retry or discard stale state.
- Timeout: outcome uncertain; read and reconcile rather than assuming the update failed.

This is a **conditional publish pattern**, not a multi-window/multi-table transaction. `revision` must remain **monotonic per key**—do not simply take `now()` from separate hosts. Checkpoints must align with the **exact source scope**; offsets from independent stream partitions cannot be compared directly as a global version number.

If window update frequency is very high, **running LWT on every event** adds unnecessary contention and latency. Buffer changes inside a worker first, publish snapshots at bounded intervals, and use one logical writer per key/window—still keeping a recovery plan for writer handovers.

## 9. Using Cassandra Counters When Approximate Metrics Are Acceptable

A lighter-weight option adds deltas directly into a counter table:

```sql
CREATE TABLE metric_hour_counter_by_device_day (
    tenant_id    text,
    device_id    text,
    metric_name  text,
    bucket_day   date,
    hour_start   timestamp,
    event_count  counter,
    sum_scaled   counter,
    PRIMARY KEY ((tenant_id, device_id, metric_name, bucket_day),
                 hour_start)
);
```

Here `sum_scaled` stores a scaled integer, such as storing `25.34` °C as `2534` (scale 100), **provided value bounds and overflow limits are designed carefully**. Counters have no `decimal counter` type; every non-key column in a counter table must be a counter.

```sql
UPDATE metric_hour_counter_by_device_day
SET event_count = event_count + 1,
    sum_scaled = sum_scaled + ?
WHERE tenant_id = ?
  AND device_id = ?
  AND metric_name = ?
  AND bucket_day = ?
  AND hour_start = ?;
```

**Core trade-off:** counter mutations are **not idempotent**. An increment applied on the server whose ACK is lost and retried counts the same event twice. Running `INSERT event IF NOT EXISTS` in one table followed by `UPDATE counter` still **does not create a two-table atomic transaction**; crashing between steps leaves the event recorded while the count lags behind.

| Property | Versioned Scalar Snapshot | Counter Delta |
| --- | --- | --- |
| What is written? | Absolute window total/count | `+delta` change |
| Replay of same events | Can rebuild and republish safely | Risks double-counting if mutation replays |
| `min/max` | Stored as regular scalars | Cannot compute directly via counter addition |
| TTL on aggregated values | Configurable per policy (verify update behavior) | Counters **do not support TTL** |
| LWT/CAS on computed values | Supported on regular tables | No direct `IF` conditions on counter updates |
| Write load | Depends on batching/revisions; CAS has cost | Frequent increments can create hot keys |

Prefer **rebuildable snapshots** when high accuracy, frequent late events/corrections, or versioning are required. Counters suit additive metrics with explicitly accepted error tolerances, but **never as a source of truth for billing, inventory, or quotas**.

## 10. Reading Hourly Summaries with `CqlTemplate`

`CqlTemplate` selects exact summary columns and maps directly to a DTO without loading full entities. Java Driver 4 and Spring Data Cassandra example:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;

import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public record HourlyMetric(
        Instant hourStart,
        long eventCount,
        BigDecimal sumValue,
        BigDecimal minValue,
        BigDecimal maxValue,
        String checkpoint,
        long revision) {}

public final class HourlyMetricReader {
    private final CqlTemplate cql;

    public HourlyMetricReader(CqlTemplate cql) {
        this.cql = cql;
    }

    public List<HourlyMetric> readOneDay(
            String tenantId, String deviceId, String metricName,
            LocalDate day, Instant fromInclusive, Instant toExclusive) {

        if (tenantId == null || tenantId.isBlank()
                || deviceId == null || deviceId.isBlank()
                || metricName == null || metricName.isBlank()
                || day == null || fromInclusive == null
                || toExclusive == null
                || !fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("Invalid read parameters");
        }

        Instant dayStart = day.atStartOfDay(ZoneOffset.UTC).toInstant();
        Instant nextDayStart = day.plusDays(1)
                .atStartOfDay(ZoneOffset.UTC).toInstant();
        if (fromInclusive.isBefore(dayStart)
                || toExclusive.isAfter(nextDayStart)) {
            throw new IllegalArgumentException("Range must fall within one UTC day");
        }

        SimpleStatement stmt = SimpleStatement.builder(
                "SELECT hour_start, event_count, sum_value, " +
                "min_value, max_value, source_checkpoint, revision " +
                "FROM metric_hourly_by_device_day " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND metric_name = ? AND bucket_day = ? " +
                "AND hour_start >= ? AND hour_start < ? LIMIT 24")
                .addPositionalValues(tenantId, deviceId, metricName,
                        day, fromInclusive, toExclusive)
                .setPageSize(24)
                .build();

        return cql.query(stmt, (row, rowNum) ->
                new HourlyMetric(
                        row.getInstant("hour_start"),
                        row.getLong("event_count"),
                        row.getBigDecimal("sum_value"),
                        row.getBigDecimal("min_value"),
                        row.getBigDecimal("max_value"),
                        row.getString("source_checkpoint"),
                        row.getLong("revision")));
    }
}
```

This is a complete read-layer method example (assuming `CqlTemplate` is Spring-managed, the right keyspace/session is active, and the schema exists). `tenantId` must be authorized from user permissions; never trust an unchecked tenant value from the client. `LIMIT 24` caps the 24 hourly windows in a day, while `setPageSize(24)` is only the **driver fetch page size**, not an API offset mechanism.

Queries crossing midnight must **split by `bucket_day`** and merge in the service layer. Never use `ALLOW FILTERING` to bypass partition key requirements.

### Computing Totals and Averages Across Multiple Windows

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Optional;

public record WindowSummary(
        long count, BigDecimal total, BigDecimal average) {}

public static Optional<WindowSummary> summarize(
        List<HourlyMetric> rows) {
    long count = 0;
    BigDecimal total = BigDecimal.ZERO;
    for (HourlyMetric row : rows) {
        count = Math.addExact(count, row.eventCount());
        total = total.add(row.sumValue());
    }
    if (count == 0) {
        return Optional.empty();
    }
    BigDecimal average = total.divide(
            BigDecimal.valueOf(count), 3, RoundingMode.HALF_UP);
    return Optional.of(new WindowSummary(count, total, average));
}
```

When `count=0`, never return `average=0` as if zero-valued samples were observed; represent **no data**. This example assumes `sum_value` is non-null on written windows; the pipeline must enforce this invariant and test legacy/migrated rows.

## 11. When to Use Repositories and `CassandraTemplate`?

With Spring Data Cassandra, summary tables can be mapped using `@PrimaryKeyClass` and `@Table` when the app wants reusable entity mapping/converters.

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class HourlyKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String deviceId;

    @PrimaryKeyColumn(name = "metric_name", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private String metricName;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 3,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "hour_start", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private Instant hourStart;

    public HourlyKey() {}
    // Add constructors, getters/setters, equals(), and hashCode().
}
```

```java
import java.math.BigDecimal;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("metric_hourly_by_device_day")
public class HourlyMetricEntity {
    @PrimaryKey
    private HourlyKey key;

    @Column("event_count")
    private Long eventCount;

    @Column("sum_value")
    private BigDecimal sumValue;

    @Column("min_value")
    private BigDecimal minValue;

    @Column("max_value")
    private BigDecimal maxValue;

    @Column("source_checkpoint")
    private String sourceCheckpoint;

    @Column("revision")
    private Long revision;

    public HourlyMetricEntity() {}
    // Add constructors and getters/setters per actual mapping.
}
```

These snippets are **mapping skeletons**, not complete Java files. Repositories can expose query methods for summaries, yet `repository.save(entity)` **does not automatically verify versions/checkpoints**. When multiple projectors can write the same window, use explicit conditional CQL/LWT or configured optimistic locking verified against your project's Spring Data Cassandra version.

A plain `Long revision` is just a data column; naming it `revision` does not make Spring Data increment or CAS-check it automatically. Likewise, `CassandraTemplate` selects entities by key, but **does not solve end-to-end event pipeline idempotency**.

## 12. Late Events, Out-of-Order Arrivals, and Watermarks

An event produced at 10:50 may reach the system at 11:15 or even the next day. If the projector closes the window right at 11:00 on the processing clock, late events get missed.

**Watermark** is a stream-processing concept estimating **event-time progress** across received data. For example, with 10 minutes of allowed lateness: you can publish provisional results for `[10:00,11:00)` and wait until the watermark crosses a threshold before considering the window settled per policy.

```text
Event-time window:        [10:00, 11:00)
Timely events:            10:05, 10:30, 10:59
Received at 11:04:        occurred_at = 10:58  (late)
Received at 11:45:        occurred_at = 10:42  (very late)

Policy:
- Before window close: update provisional version.
- Within allowed lateness: recompute and bump revision.
- Very late: dedicated backfill/correction or audited rejection.
```

Watermarks are **not an automatic Cassandra table feature**. They live in the event-processing pipeline and must be defined per source partition, idle partitions, reordering tolerance, and business policy. With multiple producers, one fast clock does not imply all events from other producers have arrived.

### Publishing Provisional and Final States

The service can expose “updating”/“finalized” metadata outside the summary table, or include a status column in the schema if the UI contract requires it. Never assume `hour_start=10:00` is **final** simply because the wall clock passed 11:00.

When a correction arrives after a daily rollup has run:

1. Recompute the affected hourly snapshot from the event source.
2. Recompute the daily summary from updated hourly snapshots at the right revisions or directly from the canonical source.
3. Publish new versions in a safe order so dashboards do not mix new hourly rows with stale daily totals without freshness labels.
4. Log/checkpoint whether the correction job has completed.

If late corrections are unsupported past a cutoff, state clearly that it is a **policy-closed window potentially excluding late arrivals**, rather than claiming universally exact statistics.

## 13. Multi-Level Rollups: Hourly → Daily → Monthly

A two-year history page should not read `24 × 365 × 2` hourly rows on every request just to plot two annual points. Build **tiered aggregated read models**:

| Resolution | Example Access Key | Purpose | Illustrative Retention |
| --- | --- | --- | --- |
| Raw events | Tenant + device + day + timestamp | Event inspection, reconciliation | 7–30 days if another canonical source exists |
| Hourly | Tenant + device + metric + day | 24-point/day charts, 7-day views | 90 days |
| Daily | Tenant + device + metric + month | 30-point/month charts | 2 years |
| Monthly | Tenant + device + metric + year | Long-term reports | Per business needs |

Retention numbers are **examples**, not universal rules. If raw events are purged after 7 days while late events can arrive 30 days later, the system needs another durable source or explicit correction rules; otherwise full recomputation becomes impossible.

When rolling up daily, sum only the **24 non-overlapping hourly windows** of the same UTC day, with clear rules for missing/open windows. When rolling up monthly, never average daily averages; use **sum of sums / sum of counts** and track which windows remain provisional.

### Never Mix Full Buckets with Partial Buckets

Suppose a dashboard asks for `[10:20,12:15)`, while only hourly summaries `[10:00,11:00)`, `[11:00,12:00)`, and `[12:00,13:00)` exist. Summing all three rows includes data **outside the requested range**.

Three clean choices:

- Restrict the API contract to **hour-aligned boundaries** returning exact full windows.
- Store finer granularity (e.g., 5-minute buckets) and sum matching buckets, still handling edges.
- Use full hourly windows in the middle and query raw events for **the two edge slices** if the cost is acceptable.

Never silently return an approximate sum labeled “exact total” when the API specifies minute-level bounds.

## 14. Partition Keys, Partition Counts, and Hot Key Risks

`metric_hourly_by_device_day` serves **one tenant + one device + one metric + one day**. It does not cheaply serve **“total across all devices in this tenant”**: scanning every device partition causes huge fan-out.

If tenant-level dashboards are a hot path, create a **dedicated read model** keyed by tenant/metric/day or tenant/device-group/bucket with matching aggregation rules. This is **intentional data duplication**, not an arbitrary `GROUP BY`.

A tenant with millions of devices or tens of thousands of events/second can create a **hot bucket** if continuous updates hammer a single summary partition/row. Mitigations:

1. **Micro-batch** multiple events in the same window and publish snapshots on bounded intervals.
2. **Controlled sharding** during accumulation if throughput demands it, then merge shards before publishing the final read model.
3. Separate **per-device/per-tenant** keys and avoid one global key receiving all mutations.
4. Bound concurrently open/updated windows per tenant/worker.
5. Measure `p95/p99`, mutations/key, partition sizes, read bytes, and compaction speed before adding shards.

Sharding lowers single-key contention at the cost of **read fan-out, merge logic, and recovery complexity**. The same event must always route deterministically to the same shard on replay, or use dedup/checkpointing to prevent double-counting.

## 15. TTL, Compaction, and Aggregate Data Lifecycle

Time-series data typically uses tiered retention: short-lived raw details and longer-lived hourly/daily rollups. Cassandra supports TTL on scalar cells, yet **TTL expiry does not erase files on disk immediately**. Expired data flows through tombstones and compaction.

### Aspects to Design

- **Per-bucket retention:** which events/days to keep, when deletion is permitted, and whether canonical sources allow rebuilds.
- **TTL on upserts:** repeatedly updating a summary can shift cell expiration times depending on write/TTL policies. Avoid partial rows or unevenly expired columns.
- **Late updates:** updating an older window must respect retention policies; never unintentionally resurrect expired data.
- **Tombstones and repair:** heavy TTLs/deletes increase read/compaction work; tune `gc_grace_seconds` and repair schedules to match topology rather than dropping grace to `0` blindly to “clean faster”.
- **Compaction strategy:** TWCS suits append-mostly, chronological workloads with uniform TTLs; summary tables **repeatedly updating older windows** behave differently, so benchmark and pick compaction strategies from actual workloads.

Important rule: **counter tables do not support standard TTLs**. If choosing counters for aggregates with automatic daily retention, plan bucketed cleanups rather than assuming `USING TTL` works.

## 16. Consistency, Paging, and Statistical Accuracy

Read/write consistency levels such as `LOCAL_ONE` and `LOCAL_QUORUM` control replica acknowledgments, latency, and freshness visibility. However, **raising CL cannot fix** double-counted events, stale projector overwrites, or wrong UTC window boundaries.

For dashboards:

- **Reading 24 rows for one day** rarely needs multi-page cursors, yet still requires bounded queries and partition checks.
- **Reading 90 days** spans many daily partitions, needing a fan-out budget and result merging; `LIMIT 24` per partition does not bound total request count.
- Driver **paging state** is not a transactional snapshot across multiple partitions/windows.
- **Writing revisions with LWT** per window does not create an atomic transaction across an entire day, all metrics, or both hourly and daily tables.
- **Multi-datacenter:** a `LOCAL_QUORUM` write succeeding in DC A does not guarantee a `LOCAL_QUORUM` dashboard read in DC B sees the new revision immediately.
- **Security:** bind queries using the tenant from authenticated context; never fill missing intervals with another tenant's data.

For auditable statistics, return **the checkpoint/revision or data freshness timestamp**, provisional/final status, and metric definition version alongside numbers rather than bare figures lacking freshness context.

## 17. Test Matrix for Windowed Pre-Aggregation

| Code | Scenario | What to Verify |
| --- | --- | --- |
| W01 | Event at `10:00:00Z` | Lands in `[10:00,11:00)` |
| W02 | Event at `11:00:00Z` | Lands only in `[11:00,12:00)` |
| W03 | Event `10:59:58Z` processed at 11:03 | Assigned to hour 10 by event time |
| W04 | Same `event_id` replayed twice | Snapshot from deduped source **does not double-count** |
| W05 | Projector crashes after publish before checkpoint | Replay/rebuild does not double-add deltas |
| W06 | Two projectors publish the same window | Revision/CAS prevents older write from overwriting newer per policy |
| W07 | Late event alters min/max | Window recomputed from valid source, never derived by subtracting |
| W08 | Average of two hours with unequal counts | `SUM(sum)/SUM(count)`, not average of averages |
| W09 | Range crosses UTC midnight | Service reads both `bucket_day` partitions |
| W10 | Range unaligned to full hourly windows | API handles edges per contract without over-counting |
| W11 | Snapshot read before replica convergence | Reflects CL/freshness without false final label |
| W12 | Raw data expired via TTL, window corrected | Rejection/rebuild policy using another source verified |
| W13 | One tenant floods a single bucket | Measure hot keys, contention, latency, and micro-batching |
| W14 | Missing summary row / null from legacy schema | Distinguish no data from zero sum and mapping bugs |

**Unit tests** fit UTC window assignment, sum/count/average math, and dedup functions. **Integration tests** require real Cassandra to verify primary keys, CQL, Java mappings, and conditional writes. **Fault tests** need a suitable environment for timeouts, retries, late events, and concurrent writers; mocked repositories cannot prove distributed behavior.

### JUnit 5 Window Boundary Test Example

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import org.junit.jupiter.api.Test;

class WindowAssignmentTest {

    static Instant hourlyStart(Instant eventTime) {
        return eventTime.truncatedTo(ChronoUnit.HOURS);
    }

    @Test
    void endBoundaryBelongsToNextHour() {
        Instant last = Instant.parse("2026-11-25T10:59:59Z");
        Instant boundary = Instant.parse("2026-11-25T11:00:00Z");

        assertEquals(Instant.parse("2026-11-25T10:00:00Z"),
                hourlyStart(last));
        assertEquals(Instant.parse("2026-11-25T11:00:00Z"),
                hourlyStart(boundary));
    }

    @Test
    void midnightGoesToNewUtcDay() {
        Instant start = hourlyStart(
                Instant.parse("2026-11-26T00:00:00Z"));
        LocalDate day = start.atZone(ZoneOffset.UTC).toLocalDate();
        assertEquals(LocalDate.of(2026, 11, 26), day);
    }
}
```

This test only verifies **Java time arithmetic**; it does not prove pipeline deduplication or accurate Cassandra summary publishing. Separately test validation, dedup, summary writes, checkpoints, and recovery.

## 18. Common Mistakes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Reading all raw events and computing `AVG` on every dashboard load | Repeated wide reads and CPU burn | Pre-aggregate by query-aligned windows |
| Using SQL OLAP-style `GROUP BY` across Cassandra partitions | No cheap arbitrary cluster-wide grouping | Design materialized read models per access pattern |
| Using message receive time instead of event time without contract | Late events fall into wrong windows | Define time source and watermarks |
| Closed `[start,end]` windows on both ends | Boundary events double-counted | Use half-open `[start,end)` intervals |
| Averaging hourly averages directly for daily average | Wrong when sample counts differ | Store and roll up sums + counts |
| Summing p95s or distinct counts across windows | Statistically invalid | Use mergeable sketches or recompute |
| Unversioned scalar snapshot upserts from multiple projectors | Stale snapshot can win under races | Single writer per key or revision/CAS |
| Treating counter + ledger as exactly-once | Two tables lack atomic commit | Durable event source and reconciliation |
| Late events updating only hourly summaries | Daily/monthly rollups stay stale | Propagate corrections to affected rollup tiers |
| Using hourly buckets for arbitrary rolling 60 minutes | Over-counts edge windows | Minute buckets or read raw edges |
| Tenant-level query fanning out across all devices | Read cost scales with device count | Dedicated tenant/metric summary table |
| Using TWCS for every summary table | Frequent updates differ from append-only | Choose compaction empirically |
| Treating `LIMIT 24` as a page cap across 90 days | Limit applies per query, not across API | Budget partitions and pagination |
| Purging raw data earlier than correction horizon without backup source | Cannot rebuild stats | Align retention with watermark/replay needs |

## 19. Implementation Checklist

1. **Write the statistical questions:** what resolution, ranges, and tenant/device/metric dimensions are needed?
2. **Pick windows:** tumbling vs. sliding/hopping, `[start,end)`, UTC or explicit business timezone.
3. **Define the source of truth:** stable event IDs, deduplication, and replay/backfill paths.
4. **Design partition keys:** raw table and hourly/daily read models aligned to queries.
5. **Choose composable measures:** count, sum, min/max; handle averages, distincts, and percentiles carefully.
6. **Define provisional/final:** watermarks, allowed lateness, and correction mechanisms.
7. **Pick a publish strategy:** absolute snapshots with revisions/checkpoints; counter deltas only when idempotency limits are acceptable.
8. **Control concurrency:** versions/CAS or single logical writer per key/window.
9. **Handle multi-tier rollups:** update hourly/daily summaries with reconciliation and freshness metadata.
10. **Bound reads:** partition counts, `LIMIT`, `pageSize`, ranges, and API fan-out.
11. **Evaluate hot keys/retention:** micro-batching, sharding, TTL, compaction, and repair.
12. **Test realistically:** hour/day boundaries, replays, timeouts, late/out-of-order events, and cluster tests.
13. **Monitor data quality:** source lag, provisional window counts, revision conflicts, reconciliation drift, and p95/p99.

## 20. Scenario Exercises

**Scenario A — Wrong Average.** Hour 10 has 10 samples averaging 20; hour 11 has 90 samples averaging 30. Averaging `20` and `30` gives 25. Right or wrong?

**Hint:** Wrong for the combined 100 samples. The weighted average is `(10×20 + 90×30)/100 = 29`. Store `sum_value` and `event_count`, sum them, then divide.

**Scenario B — Late Event.** A sensor measures at 10:58 but delivers at 11:20; the hour-10 dashboard is already displayed. What does the system need to avoid losing the event?

**Hint:** Separate event time, watermarks/allowed lateness, a mechanism to reopen/rebuild windows and bump revisions; if daily rollups already ran, emit corresponding corrections.

**Scenario C — Retry After Lost ACK.** A projector increments counter `event_count += 1`; Cassandra applies it, the response is lost, and the projector retries. What happens to the count?

**Hint:** It may increment by 2 for one event. Counters do not deduplicate by event ID automatically; use a trusted source with snapshots/reconciliation or an explicit error-tolerance contract.

**Scenario D — Two Projectors.** Worker A holds snapshot revision 4 while worker B has already published revision 5. A executes an unconditional scalar `UPDATE`. What is the risk?

**Hint:** A can overwrite the newer snapshot if its mutation timestamp wins. Use conditional publishing by revision or a single-writer mechanism, checking `[applied]`.

**Scenario E — 90-Minute Range.** An API wants `[10:15,11:45)`; the system only has hourly rows 10:00–11:00 and 11:00–12:00. Is summing both full rows accurate?

**Hint:** No. That includes 10:00–10:15 and 11:45–12:00. Use finer buckets, query raw events at the edges, or adjust the API contract.

**Scenario F — Many Devices.** An hourly table partitions by device, yet a product screen needs a tenant-wide average across one million devices. Is reading one million partitions per request reasonable?

**Hint:** Not as a predictable hot read path. Build an additional summary read model by tenant/metric/bucket, compute weighted averages from sums/counts, and plan for hot keys.

**Scenario G — Rollup Only.** Raw events expire via TTL after seven days; two weeks later, one event is found to have had a bad value, requiring a fix to an old hour's min/max. Can min/max always be corrected accurately from `count/sum/min/max` alone?

**Hint:** No, especially when the bad value was an extremum. You need another durable event source or clear correction/retention bounds.

## Conclusion

**Windowed pre-aggregation** turns high-volume Cassandra events into **compact read models with partition keys and clustering orders tailored to statistical queries**. Solid designs store **count + sum** for accurate averages, define `[start,end)` windows from a consistent time source, and handle late events/corrections via checkpoints or revisions. Choose counter deltas only when retry double-counting risks are understood and counters are not treated as an exactly-once source of truth.

In Spring Data Cassandra, the sound sequence is **define queries → choose windows/timezone → design raw and summary tables → deduplicate + checkpoint → publish snapshots safely → bound reads per partition → test replays/late events → monitor performance and reconciliation**. When those pieces align, dashboards read a few dozen rows instead of scanning hundreds of thousands of events, while keeping every published number explainable and recoverable.
