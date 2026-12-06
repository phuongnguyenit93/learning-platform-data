# Windowed Aggregation Queries and Multi-Resolution Retention Policies

## 1. Why Does a Specialized Store Need Both Time Windows and Multiple Storage Tiers?

A logistics platform collects data from GPS trackers, temperature sensors, parcel scanners, and Java services. Each device can send multiple data points per minute. Operators want to see:

- **Last 15 minutes:** temperature chart every few seconds to spot anomalies.
- **Last 24 hours:** 5-minute average and peak values.
- **90 days:** hourly trends for each warehouse.
- **3 years:** daily or monthly reports sufficient to evaluate long-term operations.

Keeping every raw data point forever drives huge storage, index, backup, and query costs. Conversely, keeping only daily averages prevents operations teams from seeing brief but critical temperature spikes. An effective design combines **window aggregation**, **downsampling/rollups**, and **multi-resolution retention**.

The lesson **"Windowed Aggregation Queries and Multi-Resolution Retention Policies"** belongs to the **Specialized Stores** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module helps Java applications access document, key-value, wide-column, and graph NoSQL models—MongoDB, Redis, Cassandra, Neo4j—while evaluating indexing, consistency, transactions, scaling, and error handling. This topic explains when a **specialized time-series/analytics store** satisfies requirements better than storing every point in a transactional table or using a key-value cache.

### 1.1. What Should You Be Able to Do After This Lesson?

1. Distinguish **tumbling**, **hopping/sliding**, **session**, and **calendar** windows.
2. Explicitly define event time, ingest time, and the **[start, end)** rule.
3. Compute aggregates **correctly when merging sub-windows**, including averages, counters/rates, and percentiles.
4. Build a **raw → 5 minutes → 1 hour → 1 day** policy with distinct retention periods.
5. Handle late data, duplicates, data corrections, and job reruns without double-counting results.
6. Write example queries for MongoDB, OpenSearch, and Prometheus, and distinguish InfluxDB/ClickHouse mechanisms.
7. Design a Java API that selects data source/resolution by time range, point budget, and freshness.
8. Plan testing, monitoring, and data deletion without losing evidence or recoverable data.

**Core principle:** an aggregated record is meaningful only when accompanied by **time interval, dimension scope, aggregation function, completion state, and data source**. Storing just a bare number like `avg=37.5` is insufficient.

## 2. Modeling a Raw Data Point and an Aggregated Record

Suppose a service collects cold-chain container temperatures. A raw measurement:

```json
{
  "tenantId": "SHOP-A",
  "deviceId": "SENSOR-101",
  "eventTime": "2026-11-29T09:01:27.600Z",
  "ingestTime": "2026-11-29T09:01:29.102Z",
  "eventId": "evt-100101",
  "metric": "temperature_celsius",
  "value": 7.4,
  "quality": "VALID",
  "sourceVersion": 1
}
```

Key fields:

| Field | Role |
| --- | --- |
| `eventTime` | Measurement occurrence time, primary basis for placing the point into a window |
| `ingestTime` | When the system received the point, used to track latency and handle late data |
| `eventId` | Idempotency/deduplication key, avoiding counting the same event twice |
| `tenantId/deviceId/metric` | Dimensions identifying a series |
| `value` and `unit` | Value; units must be consistent before aggregating |
| `quality` | Distinguishes valid readings, sensor errors, missing, estimated |
| `sourceVersion` | Supports corrections, replacements, or source-driven reprocessing |

A 5-minute rollup might look like:

```json
{
  "tenantId": "SHOP-A",
  "deviceId": "SENSOR-101",
  "metric": "temperature_celsius",
  "windowStart": "2026-11-29T09:00:00Z",
  "windowEnd": "2026-11-29T09:05:00Z",
  "resolution": "PT5M",
  "sampleCount": 285,
  "sum": 2074.9,
  "min": 6.8,
  "max": 8.6,
  "finalized": true,
  "sourceWatermark": "2026-11-29T09:07:00Z",
  "rollupVersion": 3
}
```

The values above are illustrative. `sampleCount`, `sum`, `min`, and `max` are useful **sufficient statistics** for merging windows; `average` can be derived as `sum/sampleCount` without storing it as the sole value.

### 2.1. Conditions for Two Points to Belong to the Same Series

Two points should be aggregated together only when semantically compatible—for instance, sharing `tenantId`, `deviceId`, `metric`, unit, and acceptable quality. Never mix °C with °F or millisecond latencies with seconds without normalization.

A hub-level KPI spanning multiple devices must clearly define its **weighting**: per-sample mean, per-device mean, or time-weighted mean? These three quantities differ when sampling frequencies vary.

## 3. Four Window Families to Distinguish

### 3.1. Tumbling Window: Non-Overlapping Intervals

A 5-minute window partitioning the timeline:

```text
UTC time
09:00    09:05    09:10    09:15
  |--------|--------|--------|
      W0       W1       W2

09:04:59.999 belongs to W0
09:05:00.000 belongs to W1
```

Every point with a valid timestamp falls into **exactly one** window once an anchor and timezone are defined. Tumbling windows suit **non-overlapping** 5-minute, 1-hour, and 1-day rollups.

### 3.2. Hopping Window: Length Greater Than Hop Step

For example, updating "order count in the last 5 minutes" every 1 minute:

```text
Window length = 5m, hop = 1m

09:00 ----------- 09:05
  09:01 ----------- 09:06
    09:02 ----------- 09:07
```

One event can belong to **multiple windows**. Storage and compute costs are typically higher than tumbling windows. Do not sum the results of overlapping hopping windows to obtain an hourly total, as the same events get counted multiple times.

### 3.3. Sliding Window: Evaluation Point Moves with Time

A "10-minute moving average" can be evaluated at each event or on each frontend request, depending on the system. It resembles a hopping window with a very small hop or custom evaluation times, but **precise definition** matters: SQL analytic windows, stream-processing event-time windows, and chart rolling windows may express it differently.

Do not call every `avg_over_time` or `$setWindowFields` a tumbling rollup. A **sliding** window retains overlapping intervals; a **tumbling** aggregate belongs to a single bucket.

### 3.4. Session Window: Closed by Inactivity Gaps

For instance, consecutive scan signals form a shipping session: a new session starts if no event occurs for 30 minutes. Unlike tumbling windows, start/end boundaries are not clock-aligned, instead depending on **gaps between events**.

Late events can **merge two temporarily separated sessions** into one. Session windows therefore require more complex watermark/correction policies than fixed rollups.

### 3.5. Calendar Window: Days/Months/Quarters by Timezone

A report of "daily orders in Vietnam" requires calendar days in **Asia/Ho_Chi_Minh**, not `timestamp / 86_400` in UTC displayed locally. In timezones with daylight saving time, a **calendar day** can be 23 or 25 hours long, whereas `fixed_interval=24h` always has 86,400 seconds.

| Requirement | Window Type |
| --- | --- |
| Exact 5-minute CPU usage | Fixed 5m |
| Last 7 local calendar days | Calendar day with explicit timezone |
| 10-minute average updated every minute | Hopping 10m/1m |
| Detecting activity sessions after idle gaps | Session window |
| Event count in the 60 seconds right before each event | Sliding/event-time |

Never assume `1 month = 30 days` for accounting data or calendar reporting.

## 4. Time Boundaries and Bucketing Rules

Recommend normalizing all event timestamps to `Instant` (UTC) in storage, keeping timezones strictly for **calendar window alignment or display**.

For a fixed-size duration `D` and anchor `A`, the start of the window containing `t` can be expressed as:

\[
\operatorname{bucketStart}(t)=A+
\left\lfloor\frac{t-A}{D}\right\rfloor D
\]

Each bucket is a **half-open** interval:

\[
[start,\;start + D)
\]

Use `>= from` and `< to` so adjacent windows neither drop nor double-count a point landing right on a boundary.

### 4.1. Java Computing 5-Minute UTC Buckets

```java
import java.time.Duration;
import java.time.Instant;

final class TimeBuckets {
    static Instant fixedWindowStart(
        Instant eventTime,
        Duration step
    ) {
        long stepMillis = step.toMillis();
        if (stepMillis <= 0) {
            throw new IllegalArgumentException("step must be > 0");
        }

        long epochMillis = eventTime.toEpochMilli();
        long bucket = Math.floorDiv(epochMillis, stepMillis);
        return Instant.ofEpochMilli(
            Math.multiplyExact(bucket, stepMillis)
        );
    }

    static boolean contains(
        Instant start,
        Duration step,
        Instant eventTime
    ) {
        return !eventTime.isBefore(start)
            && eventTime.isBefore(start.plus(step));
    }
}
```

Use `floorDiv` instead of truncating integer division toward zero so timestamps **before the Unix epoch** also bucket accurately. The example operates at millisecond precision; if nanosecond precision is required, compute at a granularity matching storage and drivers. Validate bounds on `step` and range beforehand to avoid overflow on extreme values.

### 4.2. Never Use Epoch Division for Calendar Days

Days in a timezone require `LocalDate` and `ZoneId`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

final class CalendarDays {
    static Instant localDayStart(
        Instant instant, ZoneId zone
    ) {
        LocalDate day =
            instant.atZone(zone).toLocalDate();
        return day.atStartOfDay(zone).toInstant();
    }
}
```

In timezones with DST, the next day's start timestamp should be computed via `day.plusDays(1).atStartOfDay(zone).toInstant()`, **not** always `start.plus(Duration.ofDays(1))`. Timezone and anchor rules must be stored in rollup metadata; mismatches between producer and query shift boundaries.

### 4.3. Rules for Left/Right Boundary Data

Suppose bucket `[09:00, 09:05)`:
- `09:00:00.000` **is** in the bucket.
- `09:04:59.999` **is** in the bucket.
- `09:05:00.000` **is not** in this bucket; it belongs to the next bucket.

A bug using `BETWEEN` (inclusive on both ends in many query engines) across consecutive windows **double-counts** points on boundaries. Defining `[start, end)` and testing exact boundary cases is mandatory.

## 5. Which Aggregates Can Be Merged from Sub-Windows?

To store multiple resolution tiers, you must know whether an aggregation is **mergeable**. Not every aggregated number can be validly re-aggregated.

| Metric | State to Store in Rollup | How to Merge into a Larger Window |
| --- | --- | --- |
| Count | `count` | Sum counts |
| Sum | `sum` | Sum sums |
| Min/Max | `min`, `max` | Min of mins, max of maxes |
| Average | `sum`, `count` | Total sum / total count |
| Weighted average | `weightedSum`, `weightSum` | Total weighted sum / total weight |
| First/Last | Value + timestamp + tie-breaker | Pick by timestamp/ordering |
| Variance/stddev | Count, mean, and M2 or sum/sumSq with error control | Use state-merge formulas, never average variances arbitrarily |
| Distinct count | Exact set or mergeable sketch | Union/merge sketches then estimate; never sum counts |
| p95/p99 | Engine-supported histogram/mergeable quantile sketch | Merge states then compute new percentile |
| Rate from counter | Reset-aware counter samples/rate state | Never take `avg(rate)` arbitrarily when durations/weights differ |
| Ratio | Numerator + denominator | Total numerator / total denominator |
| Boolean error rate | `errorCount`, `totalCount` | Total errors / total count |

### 5.1. Average of Averages Can Be Severely Wrong

Two windows:
- W1 has 2 samples, average 10.
- W2 has 98 samples, average 30.

Wrong:

\[
\frac{10+30}{2}=20
\]

Correct mean of **100 samples**:

\[
\frac{2\times10+98\times30}{2+98}=29.6
\]

Storing only `avg` while dropping `count` makes it impossible to reconstruct an accurate weighted average across windows of differing sample counts. <underline>Additive state must be preserved</underline> (`sum`, `count`).

### 5.2. Percentiles Cannot Be Merged by Averaging Child p95s

Suppose two groups have p95s of 100ms and 800ms respectively. The mean of the two p95s is not the overall sample p95. To compute a monthly p95 from minute rollups, you must:
- Keep **histogram buckets** with shared boundaries; sum bucket counts then derive p95.
- Or keep mergeable sketches (`t-digest`, HDR histogram, DDSketch, or engine-specific aggregate state) and merge via designed APIs.
- Or accept losing exact fine-grained percentiles and document the accuracy/approximation contract.

If you keep only `min`, `max`, `sum`, and `count`, arbitrary percentiles cannot be derived accurately.

### 5.3. Counter Rate Is Not the Average of Counter Values

A metric `http_requests_total` is a **cumulative counter** that can reset when a process restarts. Taking `avg(counter)` has no request/s meaning. Compute reset- and gap-aware `rate()/increase()`, then aggregate across valid labels.

For example, Prometheus typically requires **`rate` before `sum`** so counter resets are detected per individual series. Never do `rate(sum(counter))` when multiple processes reset at different times.

### 5.4. Gauge, Delta, and Counter Are Three Distinct Metric Types

- **Gauge:** temperature, used memory, open connections; min/max/avg apply, but sampling semantics must be defined.
- **Counter:** total requests/bytes sent; requires reset-aware rate/delta.
- **Delta/event count:** each event represents a new increment; summing within a window works when idempotency is protected.

If a temperature sensor reports irregularly (one sample per 5 seconds, then one per 60 seconds), `sum(value)/count` is the **sample mean**, not necessarily the **time-weighted mean**. A time-weighted mean requires integrating/weighting by each sample's valid duration, with explicit gap/interpolation rules.

## 6. Event Time, Ingest Time, Watermarks, and Late Data

IoT data can arrive late due to connectivity loss, retries, clock drift, or backfills. Grouping by **ingest** time instead of **observation** time places an event occurring at 09:01 but arriving at 09:08 into the 09:05–09:10 bucket, distorting the timeline.

```text
eventTime 09:01:40  -> bucket [09:00, 09:05)
ingestTime 09:08:10 -> describes latency only, does not change business bucket
```

### 6.1. Watermarks Promise Processing Progress, Not Every Source's Clock

A streaming system can emit a **watermark** indicating which event-time windows can be considered sufficiently complete under late-data assumptions. For example, once the watermark passes `09:05`, window `[09:00,09:05)` can transition to `FINAL`.

Yet late events can still arrive after the watermark due to clock errors, prolonged offline sources, or replays. Policies must specify:
- How much **allowed lateness**, derived from observed delay distributions?
- Once finalized, do late arrivals **reopen/correct** the rollup?
- If raw data has already expired past retention, can recomputation still be accurate?
- When updating an aggregate, how are downstream caches/read models invalidated?
- Should revision numbers and recomputation lineage be stored?

A watermark does not guarantee a source will never send older data. It is an operational/stream-semantics convention that must be clearly defined.

### 6.2. Event Times Too Far in the Future or Past

- Future event times exceeding acceptable clock skew: quarantine or mark invalid rather than creating buckets centuries ahead.
- Events too old, before the retention cutoff: decide whether to backfill from archive or drop with an audit record; do not blindly write into already-purged raw partitions.
- Badly formatted/timezone-ambiguous timestamps: never default to the JVM server's local time.
- Duplicate event IDs with differing payloads: classify as conflict/correction rather than silently adding again.

### 6.3. How Rollup States Transition

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> PRELIMINARY: Data arrives in window
    PRELIMINARY --> FINAL: Watermark passes window end and grace period
    FINAL --> CORRECTED: Late data/backfill accepted
    CORRECTED --> FINAL: Recompute and publish new revision
    FINAL --> ARCHIVED: Eligible for migration/deletion per retention
```

This is a **policy model**, not a built-in default in every database. For windows serving accounting reports, `FINAL` may require a formal period-close workflow rather than relying solely on watermarks.

## 7. Multi-Resolution Storage Architecture

An illustrative policy:

| Tier | Data | Retention | Common Queries |
| --- | --- | --- | --- |
| Raw | 1 point every few seconds or per event | 14 days | Incident investigation, drill-down |
| 1-minute rollup | Count, sum, min/max, quality flags | 90 days | Hourly/daily charts |
| 1-hour rollup | Mergeable states | 2 years | Quarterly/annual trends |
| 1-day rollup | States + selective stats/compliance | 5 years | Long-term reporting |
| Cold archive (optional) | Raw or compact snapshots in object storage | Per legal policy | Backfills, audits, recovery |

Retention periods are **design examples**, not mandatory recommendations. An operational metric might need only 7 days; an investigatory record may need longer retention for compliance. Factor in data volume, cost, and drill-down needs.

```mermaid
flowchart TD
    SRC[Devices / Java services] --> ING[Ingestion validation / dedup]
    ING --> RAW[(Raw time-series store)]
    ING --> AGG[Window aggregator / scheduler]
    RAW --> RECOMP[Backfill / recompute worker]
    RECOMP --> AGG
    AGG --> M1[(1-minute rollups)]
    M1 --> H1[(1-hour rollups)]
    H1 --> D1[(1-day rollups)]
    RAW --> ARCH[(Optional cold archive)]
    APP[Java query API] --> ROUTER{Range / resolution / freshness}
    ROUTER --> RAW
    ROUTER --> M1
    ROUTER --> H1
    ROUTER --> D1
    ROUTER --> ARCH
    RET[Retention coordinator] --> RAW
    RET --> M1
    RET --> H1
    RET --> D1
```

### 7.1. Critical Rule: Rollups Must Have Proof of Completion

Never delete raw data merely because "the rollup job is scheduled hourly". Require evidence:

1. All inputs in scope have been considered under the watermark/late policy.
2. Rollup output was written successfully with an appropriate revision/coverage.
3. The query API can read the rollup tier once raw expires.
4. Job reruns/idempotency do not produce duplicate buckets.
5. `sum/count` or appropriate statistical invariants have been reconciled.
6. If backfills are needed past raw TTL, cold archive or another source still exists.

**Retention and rollup are two separate workflows.** Enabling TTL on raw data does not make an engine create rollups automatically. And having daily rollups does not mean **every raw event** can be reconstructed from an aggregate value.

### 7.2. Do Not Collapse Identifiers Too Early

Storing `avg` per device can serve device-level dashboards. However, if a rollup drops `deviceId` and keeps only totals per `warehouseId`, once raw data expires you can no longer trace which device caused an outlier.

Choose aggregation dimensions based on future needs:
- Hub-wide overview dashboards: keeping aggregated states per hub is low-cost.
- Sensor investigation: requires device-level granularity for the permitted window.
- Filtering by status/type: must preserve filtered labels or retain an appropriate source.
- Sensitive data: rollups may still constitute personal data and are not automatically exempt from deletion requests.

### 7.3. Build 1-Hour Rollups from 1-Minute Rollups or from Raw?

Building the 1-hour tier from 1-minute rollups can be cheaper than reading raw if **mergeable states** are stored and inputs are sufficiently complete. When a minute window is corrected after the hour has already been computed, you must **propagate the correction** or recompute affected hours and days.

Keeping only 1-minute averages without counts makes it impossible to merge hourly averages accurately when minutes have varying sample frequencies. Tiering policies must align with **merge algebra**, not just cron schedules.

## 8. Retention Tiers: Deletion Policy and Queryability Are Separate Axes

A tier can be characterized by:
- `resolution`: raw point, 1m, 1h, 1d...
- `retention`: how long data remains?
- `storage class`: hot SSD, warm/cold object storage, archive...
- `freshness`: updated near real time or lagging behind scheduled jobs?
- `accuracy`: exact counts, approximate quantiles, downsampling error?
- `dimensions`: per device, hub, tenant, or system-wide?
- `query SLO`: acceptable latency/throughput.
- `legal class`: does data carry mandatory retention or access restrictions?

Two stores both keeping data for one year—but differing in resolution and query latency—may serve two different use cases.

### 8.1. Transparent Capacity Estimation

Suppose **1,000 points/s** are ingested, each roughly **100 logical bytes** (excluding indexes, replication, compression, metadata):
- One day receives `86.4 million points`.
- One day logical size is `8.64 GB`.
- 14 days raw is `121 GB` before overheads and compression.

This is a comparison estimate, **not guaranteed disk usage**: storage engines apply compression, replication, index amplification, and other overheads. With 5-minute rollups, bucket count also depends on the number of `tenant × device × metric` series, not just total raw points.

With **100,000 distinct series**, each storing 288 buckets/day at 5 minutes, that still produces `28.8 million rollup records/day` before compression. Lowering sampling rates while retaining huge cardinality may save less than expected.

### 8.2. Retention Must Account for Data Semantics and Legal Rules

- Is retention evaluated by event time or ingestion time? Can backfills arrive with already-expired timestamps?
- Does the engine's TTL delete at the exact expiration instant or via batch/compaction?
- Does the archive retain data when personal erasure requests occur?
- Do backups have their own retention periods and restore permissions?
- Are there legal holds/investigations requiring specific raw data to be kept?
- When deleting by tenant/user, must precomputed aggregates built from old data be recomputed?

Do not describe `TTL=14d` as a guarantee that bytes vanish after exactly 14 days on every storage engine. Check product behavior, replication, backups, and erasure requirements.


## 9. Time-Range Queries Must Preserve Semantics Across Tiers

A user API sends:

```text
GET /metrics/temperature
  ?deviceId=SENSOR-101
  &from=2026-11-01T00:00:00Z
  &to=2026-11-29T00:00:00Z
  &step=PT1H
  &aggregation=AVG
```

Before running the query, the Java service must decide:

1. Is this a **sample mean** or a **time-weighted mean**?
2. Does `step=1h` mean a fixed 3,600 UTC seconds or a local calendar hour?
3. Did the user request a **device** series or an aggregation across a **hub**?
4. For incomplete windows, should `preliminary` be returned or only `final`?
5. Should **missing buckets** be filled on the chart or omitted?
6. Is the entire requested range covered by an appropriate rollup tier?
7. If raw was purged and rollups only hold approximate p95, does the API disclose accuracy?

A query planner should neither default to reading raw for every request nor pick a coarse tier merely because the range is long. Compare **requested resolution, retention, coverage, completeness, and operation support**.

### 9.1. Illustrative Routing Table

Assuming the system has the tiers from Section 7 and rollups covering recent time via verified pipelines:

| Requested Range | User `step` | Preferred Read Path |
| --- | --- | --- |
| Last 30 minutes | 5 seconds | Raw if data has matching resolution |
| 24 hours | 5 minutes | Raw / 1-minute merged to 5-minute |
| 30 days | 1 hour | 1-hour rollup |
| 180 days | 1 day | 1-day rollup |
| 4 years | 1 day | 1-day rollup, if retention suffices |
| 1 year | 1 minute | **Cannot be served from 1-minute tier if expired**; require coarser step or fetch archive |
| 90 days | hourly p99 | Served only if mergeable histogram/sketch exists for p99; otherwise report unsupported |

For very recent windows, the 1-hour rollup may still be **incomplete** even though the tier theoretically covers the timeframe. Either stitch the trailing raw segment or return `partial=true`, avoiding marking an incomplete point as final.

### 9.2. Stitching Multiple Tiers Without Overlapping Boundaries

Suppose a query spans 20 days, while raw is kept for 14 days and 1-hour rollups serve older data. When stitching:
- Split `[from, to)` into **non-overlapping** intervals.
- Use identical window definitions and dimensions.
- Avoid summing raw + rollup for the same bucket.
- Ensure boundary results are normalized to the same resolution.
- If the rollup is not yet completed at the tier transition boundary, **do not expire raw coverage prematurely**.

A simpler strategy picks **a single tier covering the entire request** at fine enough resolution; only stitch across tiers in a controlled manner when hot/cold optimization is required. If no tier can satisfy the query, return an explicit error or step down granularity per policy—never fabricate data.

## 10. MongoDB: Grouping Time with `$dateTrunc` and `$group`

MongoDB offers **time series collections** to optimize storing high volumes of measurements, along with aggregation pipeline stages like `$dateTrunc` (since MongoDB 5.0) and `$setWindowFields`. A time-series collection **does not automatically create 5-minute business rollups**; internal storage buckets serve storage/compression, distinct from business windows.

### 10.1. Creating a Time-Series Collection and Raw Retention

Example in `mongosh` (verify MongoDB release and configuration before use):

```javascript
db.createCollection("measurements_raw", {
  timeseries: {
    timeField: "eventTime",
    metaField: "meta",
    granularity: "seconds"
  },
  // 14 days; expiry is asynchronous and bucket-based.
  expireAfterSeconds: 14 * 24 * 60 * 60
});
```

Example measurement matching this schema:

```javascript
db.measurements_raw.insertOne({
  eventTime: ISODate("2026-11-29T09:01:27.600Z"),
  ingestTime: ISODate("2026-11-29T09:01:29.102Z"),
  meta: {
    tenantId: "SHOP-A",
    deviceId: "SENSOR-101",
    metric: "temperature_celsius"
  },
  eventId: "evt-100101",
  value: 7.4,
  quality: "VALID"
});
```

`granularity: "seconds"` in a time-series collection is an **internal bucketing hint** for MongoDB, not an instruction to store one business aggregate per second. `expireAfterSeconds` deletes expired buckets via a background process; it does not guarantee individual documents vanish at the exact second TTL expires. Maintain separate rollups if summary data must outlive raw data.

### 10.2. Aggregating Raw Data into 5-Minute Buckets

```javascript
db.measurements_raw.aggregate([
  {
    $match: {
      "meta.tenantId": "SHOP-A",
      "meta.deviceId": "SENSOR-101",
      "meta.metric": "temperature_celsius",
      quality: "VALID",
      eventTime: {
        $gte: ISODate("2026-11-29T09:00:00Z"),
        $lt: ISODate("2026-11-29T10:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: {
        $dateTrunc: {
          date: "$eventTime",
          unit: "minute",
          binSize: 5,
          timezone: "UTC"
        }
      },
      sampleCount: { $sum: 1 },
      sum: { $sum: "$value" },
      min: { $min: "$value" },
      max: { $max: "$value" }
    }
  },
  {
    $project: {
      _id: 0,
      windowStart: "$_id",
      sampleCount: 1,
      sum: 1,
      min: 1,
      max: 1,
      avg: {
        $cond: [
          { $gt: ["$sampleCount", 0] },
          { $divide: ["$sum", "$sampleCount"] },
          null
        ]
      }
    }
  },
  { $sort: { windowStart: 1 } }
]);
```

Here `$group` produces **one record per 5-minute bucket**, and `$dateTrunc` floors event timestamps to the bucket start. `$setWindowFields` computes **rolling/running** statistics across documents after partitioning/sorting and **does not automatically replace** a tumbling `$group`. Verify indexes on `meta` and time range, collection size, and explain plans; broad `$group` operations over raw data can still consume heavy resources.

### 10.3. Storing Rollups and Rerunning Safely

A job materializing results can write to a `temperature_rollup_5m` collection with a unique key on:
- Tenant + device + metric + `bucketStart` + resolution + schema version.
- Fields for `sampleCount/sum/min/max`, coverage, and revision.

For small windows, a safe pattern is to **recompute from raw and `replace/upsert` by bucket key**, rather than using `$inc` against existing buckets on every replay. `$merge` aggregation (where supported) can persist outputs, but `on` fields/indexes and correction semantics must be designed precisely; no single pipeline command guarantees end-to-end exactly-once across raw/sources.

### 10.4. MongoDB Time-Series Limitations

- No guarantee that all late data arrives before retention expires.
- Manual backfill handling may be needed after raw data is purged.
- Internal time-series buckets are not a `1m` business rollup.
- TTL does not replace pipeline retention guards.
- Verify server version support for `$dateTrunc`, `$setWindowFields`, TTL, and time-series collection options.
- For queries over billions of points or many dimensions, compare costs against a dedicated TSDB/analytical store rather than assuming MongoDB should carry all dashboards.

## 11. OpenSearch: `date_histogram` with Fixed/Calendar Intervals

OpenSearch is widely used for log search, observability, and time-based aggregations. `date_histogram` groups documents into buckets over a date field, with two key options:

- `fixed_interval`: fixed seconds/minutes/hours, e.g., `5m` or `1h`.
- `calendar_interval`: calendar days/months/years, timezone- and DST-aware.

### 11.1. Querying Temperature Over 1 Hour in 5-Minute Intervals

Assuming the index maps `eventTime` as `date`, `tenantId`/`deviceId`/`metric` as `keyword`, and `value` as numeric:

```http
POST sensor-events/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenantId": "SHOP-A"}},
        {"term": {"deviceId": "SENSOR-101"}},
        {"term": {"metric": "temperature_celsius"}},
        {"term": {"quality": "VALID"}},
        {"range": {
          "eventTime": {
            "gte": "2026-11-29T09:00:00Z",
            "lt": "2026-11-29T10:00:00Z"
          }
        }}
      ]
    }
  },
  "aggs": {
    "every_5m": {
      "date_histogram": {
        "field": "eventTime",
        "fixed_interval": "5m",
        "time_zone": "UTC",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-29T09:00:00Z",
          "max": "2026-11-29T09:55:00Z"
        }
      },
      "aggs": {
        "sample_count": {"value_count": {"field": "value"}},
        "sum_value": {"sum": {"field": "value"}},
        "min_value": {"min": {"field": "value"}},
        "max_value": {"max": {"field": "value"}}
      }
    }
  }
}
```

`size: 0` omits search hits and returns only aggregation results. `min_doc_count:0` and `extended_bounds` pad empty buckets across the target span; **`extended_bounds` does not filter data**. A `range` query is required to restrict scanned documents. `hard_bounds` can also restrict buckets where needed.

Check mappings: if `tenantId` is analyzed `text` without a `keyword` field, `term` queries like above may not behave as intended. Queries and mappings must align; if using `tenantId.keyword`, update the field accordingly. Also respect query bucket limits; do not request hundreds of thousands of windows in a single response.

### 11.2. Calendar Day Differs from Fixed 24 Hours

Example daily report in a DST region:

```json
{
  "date_histogram": {
    "field": "eventTime",
    "calendar_interval": "day",
    "time_zone": "Europe/Berlin"
  }
}
```

A calendar day can last 23 or 25 hours; never substitute `fixed_interval:"24h"` when the requirement is "local day". Expose the timezone in the API and store this rule in rollup metadata.

### 11.3. Index Lifecycle Is Not Automatic Rollup

OpenSearch Index State Management (ISM) can `rollover`, transition states, snapshot, or delete indexes by age/size/document count. These lifecycle actions **do not automatically transform raw logs into hourly summary records**. To retain rollups longer than raw logs, run a pipeline/job writing a separate summary index with its own retention policy.

Once an index is deleted leaving only rollups, exact raw events cannot be reconstructed; if forensic search is needed, retain archives under appropriate legal retention.

## 12. Prometheus: Metric Windows and Recording Rules

Prometheus serves time-series metrics—especially counters, gauges, and histograms. PromQL offers window functions like `rate()`, `increase()`, `avg_over_time()`, plus **recording rules** to precompute frequent queries.

### 12.1. Computing Request Rate and Storing Pre-Aggregated Series

```promql
sum by (service) (
  rate(http_requests_total{job="shipping-api"}[5m])
)
```

`rate` computes per-second counter growth over a 5-minute interval, handling resets per Prometheus semantics. **Place `rate` before `sum`** so resets are detected per series before aggregating. Running `sum(counter)` first and then `rate` can produce wrong results when individual processes reset.

Sample recording rule:

```yaml
groups:
  - name: shipping-api-metrics
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="shipping-api"}[5m])
          )
```

This creates a **precomputed series sampled every minute** at rule evaluation time, not a **non-overlapping** 5-minute tumbling `sum(count)`. If you need counts over fixed buckets, design appropriate conversion, time alignment, and sampling.

### 12.2. Histogram Percentiles Must Merge Buckets

With a classic histogram `http_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

`le` is the classic histogram bucket upper bound; preserve it in `sum by` before computing the quantile. With **native histograms**, the syntax differs (no `le` needed for classic buckets). Never take per-pod p95 values and `avg` or `sum` them as a service-wide p95.

A Prometheus `Summary` exporting client-side quantiles directly cannot have quantiles accurately aggregated across instances by addition. When global percentiles are needed, choose histograms or a mergeable representation.

### 12.3. Retention and Querying Older Data

Recording rules reduce dashboard query cost, but **do not automatically keep recorded results longer than raw data** if all series remain in the same Prometheus TSDB with the same retention. Long-term multi-resolution retention may require remote storage/TSDB/downsampling architectures and separate policies; downsampling capabilities depend on the deployed backend, with no universal standard across all PromQL-compatible engines.

## 13. InfluxDB: Bucket Retention and Downsampling Tasks

InfluxDB spans distinct products and release generations. Notably, **Flux tasks/aggregateWindow** syntax is common in **InfluxDB 2.x** and some earlier deployments, whereas InfluxDB 3.x features a different SQL/InfluxQL model, task support, and retention architecture. Do not copy 2.x configurations into 3.x expecting the engine to interpret them identically.

### 13.1. Example InfluxDB 2.x Flux Query with 5-Minute Windows

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2026-11-29T09:00:00Z,
    stop: 2026-11-29T10:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "temperature" and
    r._field == "value" and
    r.deviceId == "SENSOR-101"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false
  )
```

Flux `aggregateWindow()` groups data into intervals and `mean` calculates the average. However, **if a job stores only `mean`** without preserving count/sum/aggregate states, higher tiers cannot merge weighted means accurately. The example suits viewing a 5-minute dashboard, **not** building an accurately mergeable `5m → 1h → 1d` rollup chain.

### 13.2. Tasks and Retention Are Independent Configurations

An InfluxDB 2.x setup might include:
- `sensors_raw` bucket with 14-day TTL/retention.
- `sensors_5m` bucket with 90-day retention.
- A scheduled task reading raw, calling `aggregateWindow`, and writing summaries to the second bucket.
- Backfill/recompute jobs for late measurements and corrections.

However, delayed/failed tasks or missing source data can leave missing windows. Monitor task run status, last successful window, source watermark, output coverage, and retries. Never set raw retention shorter than the worst-case recovery time a rollup might need.

If using InfluxDB 3.x, check its exact documentation for SQL, retention/database policies, and how scheduled processing is provided in that product/edition. **The name "InfluxDB" alone does not guarantee Flux/task API parity.**

## 14. ClickHouse and Columnar Analytics: Storing Aggregate States to Merge

ClickHouse uses columnar storage and materialized views for large-scale analytics. A design can store intermediate aggregate states using `AggregatingMergeTree` with functions like `avgState`/`avgMerge` and `quantilesState`/`quantilesMerge` depending on version and function type.

### 14.1. Why Store State Instead of Finalized Averages?

Suppose raw data contains `duration_ms`:

```sql
SELECT
  toStartOfFiveMinutes(event_time) AS bucket,
  service,
  avg(duration_ms) AS avg_latency
FROM api_events
GROUP BY bucket, service
ORDER BY bucket, service;
```

This is a direct aggregation query (assuming valid schema/timestamp types), but if you want to materialize 5-minute states for later merging into hourly rollups, store **aggregate state** instead of bare `avg_latency`.

Specialized logic example:

```sql
-- Illustrative content for a materialized view.
SELECT
  toStartOfFiveMinutes(event_time) AS bucket,
  service,
  avgState(duration_ms) AS avg_state,
  quantilesTDigestState(0.50, 0.95)(duration_ms) AS latency_state
FROM api_events
GROUP BY bucket, service;
```

In real deployments, you need a target table with corresponding `AggregateFunction(...)` column types, an `AggregatingMergeTree` engine, and a properly configured `TO target` view. Queries against the state table use matching merge functions like `avgMerge(...)`, rather than treating binary state as a float. Exact function names and state types depend on the ClickHouse release.

### 14.2. Materialized Views Do Not Automatically Handle All Corrections

An incremental materialized view triggered on **INSERT** may not automatically reverse old contributions when a raw event is modified or deleted, especially under source mutations or late corrections. You need partition/window recomputation/replacement, versioning, or compensating state; never promise late updates fix themselves simply because a view updates on insert.

### 14.3. When to Choose a Columnar Store

- Multi-dimensional queries analyzing huge datasets with complex group-bys.
- Many precomputed rollups and analytical queries.
- Efficient compression and scanning needed for reporting.
- Operational cost and eventual visibility of materialized views are acceptable for the solution.

If you only need near-real-time `Get` by order or session key, MongoDB/Redis/Cassandra may be a better fit. **Specialized stores complement specific access patterns** rather than replacing the entire system.


## 15. Java API Selects Resolution by Requirement, Not by Store Name

A Java application may sit in front of multiple backend tiers. An adapter should expose domain attributes:

- `requestedStep`: required output granularity.
- `from/to`: half-open time range.
- `aggregation`: SUM, COUNT, AVG, MIN, MAX, P95...
- `dimensions`: tenant, device, hub, service, and label set.
- `finalOnly`: whether incomplete windows are acceptable?
- `maxPoints`: maximum returned points limit.
- `coverage`: does the tier actually hold data for the entire range?
- `accuracy`: exact or approximate, and corresponding state-merge capability.

Do not let controllers pick an index like `sensor_raw_2026_11` or a storage bucket like `metrics_1h` directly without validation and retention policies.

### 15.1. Request/Response Model

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

enum Aggregation {
    COUNT, SUM, AVG, MIN, MAX, P95
}

record SeriesQuery(
    String tenantId,
    String deviceId,
    String metric,
    Instant fromInclusive,
    Instant toExclusive,
    Duration step,
    Aggregation aggregation,
    boolean finalOnly
) {}

record SeriesPoint(
    Instant windowStart,
    Instant windowEnd,
    Double value,
    long samples,
    boolean finalized,
    long rollupVersion
) {}

record SeriesResponse(
    List<SeriesPoint> points,
    String resolution,
    String sourceTier,
    boolean partial,
    String accuracy
) {}
```

`SeriesPoint.value=null` can represent **no data** when the API is designed for gaps; never use `0.0` as the default for missing data. For monetary data, use decimal/exact types rather than `Double`; the example covers sensor measurements.

### 15.2. Tier Selector with Coverage Check

The following Java 17 example **depends on no specific SDK**:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

enum Tier {
    DAILY(Duration.ofDays(1), Duration.ofDays(1825)),
    HOURLY(Duration.ofHours(1), Duration.ofDays(730)),
    MINUTELY(Duration.ofMinutes(1), Duration.ofDays(90)),
    RAW(Duration.ofMillis(1), Duration.ofDays(14));

    final Duration sourceGranularity;
    final Duration retention;

    Tier(Duration sourceGranularity, Duration retention) {
        this.sourceGranularity = sourceGranularity;
        this.retention = retention;
    }
}

// Must be backed by actual coverage/completeness metadata,
// not merely an optimistic assumption that jobs are scheduled.
interface CoverageCatalog {
    boolean covers(
        Tier tier,
        Instant from,
        Instant to,
        boolean finalOnly
    );

    boolean supports(Tier tier, Aggregation aggregation);
}

final class ResolutionPlanner {
    private static final long MAX_POINTS = 2_000;
    private static final List<Tier> COARSEST_FIRST =
        List.of(Tier.DAILY, Tier.HOURLY,
                Tier.MINUTELY, Tier.RAW);

    private final CoverageCatalog catalog;

    ResolutionPlanner(CoverageCatalog catalog) {
        this.catalog = catalog;
    }

    Tier choose(SeriesQuery request, Instant now) {
        if (request.fromInclusive() == null
            || request.toExclusive() == null
            || !request.fromInclusive()
                .isBefore(request.toExclusive())) {
            throw new IllegalArgumentException(
                "invalid time range");
        }

        long stepMillis = request.step().toMillis();
        if (stepMillis <= 0) {
            throw new IllegalArgumentException(
                "invalid resolution");
        }

        long spanMillis = Duration.between(
            request.fromInclusive(),
            request.toExclusive()
        ).toMillis();

        // Round up without computing span + step - 1.
        long expectedPoints =
            1 + (spanMillis - 1) / stepMillis;

        if (expectedPoints > MAX_POINTS) {
            throw new IllegalArgumentException(
                "too many requested points");
        }

        for (Tier tier : COARSEST_FIRST) {
            if (tier.sourceGranularity.compareTo(
                    request.step()) > 0) {
                continue;
            }
            if (request.fromInclusive().isBefore(
                    now.minus(tier.retention))) {
                continue;
            }
            if (!catalog.supports(
                    tier, request.aggregation())) {
                continue;
            }
            if (!catalog.covers(
                    tier,
                    request.fromInclusive(),
                    request.toExclusive(),
                    request.finalOnly())) {
                continue;
            }
            return tier;
        }

        throw new IllegalStateException(
            "No complete tier satisfies this query");
    }
}
```

**This is an illustrative tier selector**, not a complete query engine:

- `RAW.sourceGranularity=1ms` merely expresses assumed timestamp/storage precision; **it does not promise devices emit samples every millisecond**.
- Retention of `1825 days` is an engineering day count in the example, not "calendar years" when leap years occur.
- `CoverageCatalog` must track materialized and finalized windows, not merely calculate from TTL.
- When `P95` only has suitable state in certain tiers, `supports` must reject the remaining tiers.
- `MAX_POINTS` must be checked against **actual bucket count after alignment**; with calendar timezones/DST or unaligned `start`, `span/step` is only a preliminary cap.
- `Duration.between().toMillis()` can overflow on extreme inputs; production must bound time ranges before arithmetic.
- If no tier covers the query, the API must not pick a coarser tier than requested and pretend the resolution was met; return an error or ask the user to choose a coarser step.

### 15.3. When Choosing One Tier Is Not Enough

Suppose the hourly tier holds 2 years of history, but the most recent hourly job is not yet final. A query up to "now" can:
1. Return only `finalOnly` buckets.
2. Return the trailing bucket with `finalized=false` and its watermark.
3. Stitch completed hourly buckets with raw/minutely data for the trailing segment, **with no overlapping range**.
4. If coverage cannot be guaranteed, return partial/error per contract.

The choice is about **freshness and completeness**, not just cost. If a UI chart accepts partial data, display that state; if a compliance report requires final data, never silently return preliminary numbers.

## 16. Java Rollup Merge: What Data Must Be Kept to Merge Correctly?

An example state record:

```java
import java.util.OptionalDouble;

record WindowStats(
    long count,
    double sum,
    double min,
    double max
) {
    static WindowStats empty() {
        return new WindowStats(
            0, 0.0,
            Double.POSITIVE_INFINITY,
            Double.NEGATIVE_INFINITY
        );
    }

    WindowStats add(double value) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException(
                "non-finite measurement");
        }

        return new WindowStats(
            Math.addExact(count, 1),
            sum + value,
            Math.min(min, value),
            Math.max(max, value)
        );
    }

    WindowStats merge(WindowStats other) {
        return new WindowStats(
            Math.addExact(count, other.count),
            sum + other.sum,
            Math.min(min, other.min),
            Math.max(max, other.max)
        );
    }

    OptionalDouble average() {
        return count == 0
            ? OptionalDouble.empty()
            : OptionalDouble.of(sum / count);
    }
}
```

For disjoint sub-windows sharing the same metric/unit/dimensions, you can call `merge` to produce hourly/daily state, then compute `average()` on the merged state.

### 16.1. Mandatory Assumptions

- `count` counts only valid, deduplicated measurements.
- Sub-windows must be **non-overlapping** and contained within the same parent window.
- When late data is added to a child bucket, parent rollups must be updated/recomputed.
- `Double` has floating-point rounding error; for money, exact counts, or strict SLAs, use an appropriate representation and check for overflow.
- `min=+∞`, `max=-∞` are internal empty-state sentinels; never serialize them to JSON for clients.
- `sum` can also lose precision over very large sample counts; use compensated summation or dedicated numeric types where needed.

### 16.2. State for Time-Weighted Mean

If you need the mean over **the duration a sensor held a value**, state must store `weightedSum` and `weightSum` (e.g., seconds covered) rather than `sum/count`. Define how to handle:
- Missing samples / overly long gaps.
- Duplicate sensor timestamps.
- Value changes at window boundaries.
- Does the last value from the previous window carry into the new window?
- How are devices with different sampling frequencies combined?

A "temperature average" can be right as a sample mean yet wrong if interpreted as average temperature **over 24 hours**. API docs should name the exact quantity.

### 16.3. Never Store `avg` and Then Average It Again Downstream

Prevent the bug with a unit test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class WindowStatsTest {
    @Test
    void averageMustBeWeightedBySampleCount() {
        WindowStats first = new WindowStats(2, 20, 10, 10);
        WindowStats second = new WindowStats(98, 2940, 30, 30);

        WindowStats combined = first.merge(second);

        assertEquals(100, combined.count());
        assertEquals(
            29.6,
            combined.average().orElseThrow(),
            1e-9
        );
    }
}
```

This JUnit 5 example tests only the mathematical rule, not TSDB integration. It proves `avg(avg(W1), avg(W2))` does not equal `avg(raw)` when sample counts differ.

## 17. Scheduling, Persisting Results, and Purging Sources: Safe Order of Operations

A rollup job should follow a clear lifecycle:

```mermaid
flowchart LR
    D[Discover due windows] --> L[Acquire job/window ownership]
    L --> Q[Query source interval and dedup]
    Q --> C[Compute mergeable aggregate state]
    C --> W[Write idempotent window revision]
    W --> V[Verify count/sum/coverage]
    V --> P[Publish as query-visible]
    P --> K[Mark checkpoint]
    K --> R[Retention eligibility check]
    R --> E[Expire raw only if safe]
```

### 17.1. Key Identifying a Rollup

A logical unique key can be:

```text
tenantId
+ metric
+ dimensionGroup/deviceId
+ windowStartUtc
+ windowSize
+ aggregateSchemaVersion
```

When a worker reruns on the same input, perform an **idempotent upsert/revision replace** by that key. Never issue unkeyed `INSERT`s that create two buckets for the same interval. For incremental aggregations (`$inc` or counter additions), input dedupe and atomic checkpointing per storage capabilities are required; otherwise crashes/retries double-add.

### 17.2. Distinguish Computed, Verified, and Published

- **COMPUTED:** worker calculated the state, possibly not yet durably persisted.
- **PERSISTED:** rollup was written, not necessarily with full coverage.
- **VERIFIED:** inputs/outputs, revisions, and watermarks reconciled.
- **PUBLISHED:** query API may serve this revision.
- **CORRECTED:** late event/backfill changed output; caches and parent rollups must refresh.

You can maintain a pointer/version manifest for completed buckets so the query planner avoids unverified drafts. If a job fails between `PERSISTED` and `PUBLISHED`, retries only re-verify and publish without doubling counts.

### 17.3. Retention Must Trail Recoverability

An example policy:

```text
Raw retention: 14 days
Worst expected ingestion lag: 3 days
Recompute/backfill grace: 4 days
Rollup scheduler retry/recovery budget: 2 days

Confirm total safety window and how expired events are handled.
Never set raw TTL = 1 day simply because rollups normally run hourly.
```

Do not naively sum all numbers above if intervals overlap; analyze the actual timeline of the **oldest late event**, **job recovery time**, and **data finalization**. When recovery is needed past raw retention, a cold archive or durable event source must already exist.

### 17.4. A TTL Setting Does Not Mean Immediate Global Deletion

MongoDB time-series TTL runs per bucket in the background. OpenSearch ISM deletes entire indexes by lifecycle. InfluxDB bucket retention and ClickHouse TTL/partition policies have their own behaviors. Backups/object archives, replicas, and derived rollups have independent lifecycles.

A personal data erasure request may require handling:
- Raw records.
- Rollups that still identify an individual or device.
- Data warehouse/export/cold backups per policy.
- Caches, search indexes, alerts, and ML training data where applicable.

Never assume "raw was deleted" means all personal traces in summaries were handled.

## 18. Late Data and Corrections: Avoiding Wrong Final Figures

### 18.1. Late Arrival into an Existing Bucket

Example:
- At 10:05 the job computes window `[10:00,10:05)` with count 100, sum 700.
- At 10:07 a late point with `eventTime` 10:03 arrives, value 8.
- Correct updated figures are count 101, sum 708.

Two main approaches:

1. **Incremental state:** check that the event ID hasn't been counted, then add to state within appropriate transaction boundaries.
2. **Recompute:** re-read the raw interval, dedupe, and write a new revision by unique rollup key; usually easier to reconcile for small windows.

Approach (1) gets harder when an old event is **amended** (value 8 becomes 6), requiring subtracting the old contribution and adding the new one. Approach (2) requires raw data to still exist and can cost more. Choose a **late-data policy** and retain enough source data for corrections.

### 18.2. Double Counting on Pipeline Replay

```text
Consumer handles event E1 -> increments 5m rollup.
Consumer crashes before offset checkpoint.
Consumer replays E1 -> increments same rollup again.
Result: count=2 for one event.
```

You cannot solve this by assuming "recent events usually don't duplicate". You need:
- Dedupe by stable `eventId/sourceVersion`, with sufficiently long retention.
- Transactional or idempotent commits of aggregate + input receipt where the backend supports it.
- Or periodic window recomputation from deduplicated raw sources.
- Count discrepancy monitoring and repair jobs.

### 18.3. Corrections/Revocations Can Cascade to Parent Rollups

When a device reports bad data and requests removal from results:
- Identify all windows containing the event (tumbling 1m, 1h, 1d, or hopping).
- Recompute or apply accurate correction deltas.
- Increment `rollupVersion` and invalidate downstream caches.
- Propagate correction notices to other materialized views.
- If raw has already been purged, check whether recomputation from archive is possible; if not, report accuracy limitations.

A p95 rollup stored as a bare percentile scalar cannot easily "subtract" a bad sample. Mergeable sketches do not always support **deletion** either. Rebuilding from source may be necessary.

## 19. Gaps, Zeros, and Interpolation: Define Meaning Before Plotting

A series missing a point in bucket 09:10 may signify:
- Sensor disconnected.
- No events occurred (genuinely 0 events).
- Data not yet received due to pipeline lag.
- Data existed but was excluded by a quality flag.
- Wrong dimension/index queried.
- Raw passed retention and no rollup exists.

These cases cannot all collapse to **0** by default.

### 19.1. Suggested API Representation

```json
{
  "windowStart": "2026-11-29T09:10:00Z",
  "windowEnd": "2026-11-29T09:15:00Z",
  "value": null,
  "sampleCount": 0,
  "state": "MISSING",
  "finalized": false
}
```

`value=null` indicates no valid sample exists, while `state` separates `MISSING`, `PENDING`, and `UNAVAILABLE`. For an **event count** over a confirmed-complete interval, `0` can be right; for an offline temperature sensor, replacing unmeasured data with `0°C` is wrong.

### 19.2. Forward-Fill Does Not Turn Inferred Data into Real Measurements

A chart may carry forward the latest point (last observation carried forward) for trend readability, but must label it **inferred/estimated**, enforce a maximum gap limit, and never use it as an actual observation in safety-critical decisions.

For example, a sensor reads 7°C at 09:00 and goes offline for 6 hours. Forward-filling 7°C for 6 hours can mask a real incident. The API should return `coverageRatio` or quality flags so users see how much data is missing.

### 19.3. Empty Buckets Differ from Partial Buckets

- **EMPTY_FINAL:** inside a closed window with complete sources per policy, confirmed 0 events.
- **MISSING:** no reliable samples, cause unknown.
- **PARTIAL:** window still open or inside lateness grace.
- **CORRECTED:** value recently updated by a revision.
- **STALE:** projection/rollup lagging behind source watermark.

Charts and alerts should treat these differently. Never use interpolation to fill an `UNAVAILABLE` gap and compute KPIs as if those points were real observations.

## 20. Cardinality: Too Many Dimensions Can Make Rollups Heavier Than Raw

Suppose there are:
- 100 tenants.
- 10,000 total devices.
- 20 metrics per device.
- Plus labels `firmwareVersion`, `routeId`, `requestId`.

Grouping by all labels can multiply series counts rapidly. A near-unbounded cardinality label such as `requestId` should generally never be a long-term rollup dimension.

### 20.1. Distinguish Filtering Metadata from Aggregation Dimensions

- `tenantId/deviceId/metric`: typically core series dimensions.
- `region/hubId`: useful for certain reports, though assignments can change over time.
- `requestId/eventId`: used for dedupe/tracing, never grouped into 1h rollups across all events.
- `errorCode`: may need a separate category-grouped summary table rather than keeping every message string.
- `userId`: carries privacy, cardinality, and erasure risks.

If fine grouping explodes bucket counts, define **distinct rollup tiers per dimension group**: per device for 30 days, per hub for 2 years, global for 5 years. Dropping a dimension prevents reconstructing that breakdown after retention; this is a product decision, not purely storage optimization.

### 20.2. Queries Must Bound Tenants, Time Ranges, and Labels

An API scanning raw series across all tenants/metrics for 5 years easily overloads the system. Enforce:
- Authenticated tenant scope.
- Query presets with dimension/metric allowlists.
- Limits on `from/to`, `step`, `maxPoints`, and series count.
- Per-tenant throttling and query budgets.
- Never accept arbitrary expressions or raw user queries executed under privileged DB accounts.
- If an internal analytics API permits ad hoc queries, enforce separate quotas from online APIs.

## 21. Observing Rollup Performance, Quality, and Cost

Do not monitor CPU/disk alone; a system can run "fast" while producing wrong numbers.

| Metric | Meaning |
| --- | --- |
| `ingest_events_total` | Incoming point volume by source/metric |
| `ingestion_delay_p95/p99` | Distribution of `ingestTime - eventTime` |
| `event_time_watermark_lag` | Processing delay in event time |
| `rollup_windows_due/completed` | Due vs completed windows |
| `rollup_jobs_failed/retried` | Scheduler resilience |
| `rollup_correction_total` | Buckets reopened/recomputed |
| `rollup_duplicate_events_total` | Detected duplicate replays |
| `rollup_coverage_ratio` | Share of windows with sufficient data per policy |
| `rollup_input_output_count_diff` | Count reconciliation between source and rollup tiers |
| `query_latency_p95/p99_by_tier` | Latency of raw vs each rollup tier |
| `query_points_returned` | Risk of API returning too many points |
| `query_tier_fallback_total` | Queries lacking suitable tier/coverage |
| `storage_bytes_by_tier` | Storage cost of raw/1m/1h/1d |
| `retention_delete_lag` | Expired data not yet deleted |
| `time_series_cardinality` | Abnormal growth in series and labels |
| `cache_stale_rollup_total` | Serving old revisions after corrections |

Metric labels should not include every `eventId/deviceId/userId/requestId` when cardinality is high. Use metrics grouped by tenant class/service and authorized correlation logs to investigate individual cases.

### 21.1. Measuring Correctness via Invariants

A reconciliation check:
- Sum of `count` across twelve 5-minute windows must equal the 1-hour `count` if windows are disjoint and share the same data-quality policy.
- Sum of `sum` must also match within numeric tolerance.
- Hourly `min` must equal the min of mins; hourly `max` must equal the max of maxes.
- Hourly average = hourly sum / hourly count; never average of averages unless counts are equal.
- Cross-tier percentiles must be derived from mergeable histograms/sketches, or explicitly labeled approximate.
- Finalized data must never change silently without incrementing revision/emitting a correction event.
- Raw data is eligible for deletion only when recovery sources/cold archives and published rollups satisfy policy.

Verify invariants daily on sampled windows, not solely after deployments.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `avg(avg)` across windows with differing counts | Systematic error | Keep `sum/count` |
| Computing `rate` from averaged counter values | Wrong on resets/missing samples | Reset-aware rate per series, then aggregate |
| Combining pod p95s using `avg` | Not the system-wide p95 | Merge histograms/sketches |
| Using `fixed 24h` instead of calendar day | Shifts on DST transitions | Timezone-aware calendar intervals |
| Closing window when server wall clock passes end, dropping late data | Missing late points | Watermarks/grace/corrections |
| Running raw TTL before rollup verification | Unable to recompute | Retention guards and archives |
| Retrying `increment` jobs without dedupe | Double counting | Unique event IDs, idempotent upserts/recomputes |
| Treating MongoDB internal bucket as a business rollup | No long-term summary | Separate aggregation pipeline / summary collection |
| Treating OpenSearch index rollover as downsampling | Raw split across indexes without rollups | Dedicated aggregation job and summary index |
| Treating Prometheus recording rule as a tumbling sum | Range windows can overlap across evaluations | Define exact window and rule semantics |
| Mixing InfluxDB 2 Flux tasks with InfluxDB 3 | Mismatched APIs/features | Match deployed version |
| Checking only `items.size < limit` to stop paging | Can miss buckets/items | Use proper cursors/coverage metadata |
| Filling missing sensors with 0°C | Hides sensor outages | Null + quality/coverage |
| Using 1d rollup for 1m query after raw TTL | Silently loses granularity | Explicitly return unsupported/coarser resolution |
| Querying all `requestId` labels | Massive cardinality/cost | Dimension allowlists and tailored retention |
| Not versioning aggregates during backfills | Caches/reports keep stale numbers | Revisions + invalidation/reconciliation |
| Monitoring latency only | Numbers can be wrong while queries are fast | Monitor completeness/corrections/lag |
| Purging raw by event time without considering backups/corrections | Loses investigation capability | Lifecycle design for both raw and derived data |


## 23. Window and Retention Test Matrix

Two testing layers are required: **unit/property tests** for window/merge math, and **integration tests** against real backends to verify queries, scheduling, TTL, and failure modes. Run examples on test data—never intentionally generate load or delete production data.

| ID | Scenario | What to Verify |
| --- | --- | --- |
| W01 | Point at window start `09:00:00` | Belongs to `[09:00,09:05)` |
| W02 | Point at `09:05:00` | Belongs to next bucket, not double-counted |
| W03 | Negative timestamp before Unix epoch | `floorDiv` assigns right bucket |
| W04 | `from == to`, zero/negative step | Validation rejects |
| W05 | 5-year query with 1s step | Max points budget rejects |
| W06 | Calendar day in DST timezone | UTC span is 23 or 25 hours as appropriate |
| W07 | Fixed 24h vs calendar day | Bucket boundaries differ per semantics |
| W08 | Two windows with 2 and 98 samples | Weighted mean = 29.6, not 20 |
| W09 | Merge sum/count/min/max from 5m to 1h | Matches raw recompute within tolerance |
| W10 | `p95(W1)`, `p95(W2)` | Do not average percentiles; merge sketches/histograms |
| W11 | Counter reset between two samples | Reset-aware rate accurate, no false negative |
| W12 | Missing sensor point | NULL/MISSING instead of auto-filling 0 |
| W13 | Truly 0 events after window closes | `EMPTY_FINAL` distinct from `MISSING` |
| W14 | Late event before allowed-lateness cutoff | Window updates per policy |
| W15 | Late event after final | Emits correction revision or audited rejection |
| W16 | Replay same event ID | Count does not double |
| W17 | Correction modifies old event value | Sum/min/max/parent rollups recomputed properly |
| W18 | Far-future clock skew | Quarantine/validation, no infinite future buckets |
| W19 | Past event before raw retention | Not silently written to unrecoverable zone; audit/backfill policy |
| W20 | Raw rollup job crashes before persist | Retention does not purge recovery source |
| W21 | Rollup persisted but not published | Query planner avoids unverified draft |
| W22 | Same-bucket rollup job rerun multiple times | Single logical output key/version, no duplicate sums |
| W23 | 1m rollup amended after 1h finalized | 1h/1d invalidated or recomputed |
| W24 | Full 7-day raw query | Chooses tier matching step, avoids overly wide scan |
| W25 | 1-year query with 1m step when 1m expired | Rejects granularity or reports downgraded resolution |
| W26 | Current query while 1h rollup not final | Proper partial/fallback, does not treat missing as final |
| W27 | Stitching raw with hourly at boundary | No dropped or double-counted buckets |
| W28 | OpenSearch `date_histogram` with gaps | Emits empty buckets in range when requested |
| W29 | OpenSearch `fixed_interval` vs `calendar_interval` | Distinguishes timezone/DST |
| W30 | MongoDB `$dateTrunc` and `$group` | 5m count/sum/avg matches raw |
| W31 | MongoDB time-series TTL | Asynchronous bucket-based expiry, no exact-second promise |
| W32 | Prometheus rate across resetting instances | Rate-before-sum accurate |
| W33 | Prometheus classic histogram p95 across pods | Merge by `le` then compute quantile |
| W34 | InfluxDB v2 Flux query on incompatible v3 | Capability/version check, no silent bad fallback |
| W35 | ClickHouse aggregate states `avgState/avgMerge` | Merges across batches accurately |
| W36 | Query 100,000 distinct series | Cardinality/response/concurrency budgets enforced |
| W37 | Tenant A sends Tenant B's device | Auth-derived query scope rejects |
| W38 | Raw deleted, cold archive intact | Restore/recompute per policy and reported freshness |
| W39 | Retention delete fails | Metrics/alerts and retry, does not delete wrong tier |
| W40 | Rollup 2 hours late while query requires final | API does not advertise "data complete" |
| W41 | Record erased per privacy request | Derivatives and archives handled per policy |
| W42 | OpenSearch index rollover | Not mistaken for downsampling |
| W43 | Sample mean vs time-weighted mean | API names/metadata clear, results accurate |
| W44 | NaN/Infinity/invalid unit | Validated, never emits invalid JSON |
| W45 | Client requests unsupported tier aggregation (p99) | Reports unsupported or appropriate source, never substitutes avg |

### 23.1. Minimal Dataset to Verify Window Boundaries

```text
metric: temperature_celsius, device: SENSOR-101
Step: 5 minutes, UTC

09:00:00.000   10.0  id=A
09:01:00.000   20.0  id=B
09:04:59.999   30.0  id=C
09:05:00.000   40.0  id=D
09:07:00.000   50.0  id=E

Expected:
[09:00,09:05): count=3 sum=60 min=10 max=30 avg=20
[09:05,09:10): count=2 sum=90 min=40 max=50 avg=45
```

Try replaying event B (same stable event ID) and verify W0 count stays 3; inject a late event timestamp `09:02` value `15` and verify W0 revision increments with new sum `75`, count `4`, average `18.75`.

### 23.2. True "Multi-Resolution" Testing

A stronger test than isolated query checks:

1. Generate raw points with boundary timestamps, gaps, outliers, duplicates, and late arrivals.
2. Run `rollup_1m`; reconcile count/sum/min/max against raw.
3. Run `rollup_1h` from **1m states**; reconcile directly against raw.
4. Run `rollup_1d` from 1h states; reconcile invariants.
5. Inject a fault after persist but before publish; verify retry does not duplicate buckets.
6. Advance watermark, verify `finalized`.
7. Delete raw per policy in test; hourly/daily queries still return identical aggregates from appropriate tiers.
8. Trigger a correction from cold archive, ensuring the new version propagates downstream properly.
9. Query `[start,end)` intervals crossing two tier boundaries; verify no double counting.
10. Test timestamps across DST transitions and calendar months.

### 23.3. Integration Tests Against Real Stores Cannot Be Replaced by Mocks

A mocked Java repository can verify the query planner picks `HOURLY`, but cannot prove:
- MongoDB `$dateTrunc` aligns properly with real data/timezones.
- OpenSearch `date_histogram` produces exact gap buckets and obeys max buckets.
- PromQL `rate` handles real counter resets.
- The deployed InfluxDB version supports the matching Flux/tasks/retention features.
- ClickHouse merges aggregate states and materialized views under inserts/retries.
- TTL/retention deletes match real engine behavior.
- Latency and costs under production-scale series/label counts.

You do not need to deploy every store type in one application just to complete this lesson. **Pick one backend representative of your access pattern**, and run integration tests where it is actually used.

## 24. Lab Exercise: Multi-Resolution Cold-Chain Tracking System

A cold-chain logistics company runs:

- **MongoDB:** orders, device metadata, assets, and ownership.
- **Redis:** cache for latest alert states.
- **Cassandra:** parcel scan history partitioned by key and time.
- **Neo4j:** shipping routes and hub relationship graph.
- **Specialized time-series store:** temperature, vibration, battery, and device faults by `eventTime`.

Readings arrive from sensors that occasionally lose connectivity and flush buffers later. Product wants three views:

1. **Realtime (15 minutes):** temperature every 5 seconds, indicating missing points.
2. **Investigation (90 days):** 5-minute avg/min/max, with device drill-down while raw remains.
3. **Reporting (3 years):** daily avg/extrema, reporting sample counts and missing intervals.

**Design Tasks:**

1. Propose a raw schema with `eventTime`, `ingestTime`, stable `eventId`, tenant/device/metric, and quality.
2. Explain choosing fixed UTC 5m vs which timezone's calendar day; diagram at least four windows with exact boundary points.
3. Define policies for raw 14d, 1m rollup 90d, 1h 2y, and 1d 5y; state conditions for safe raw deletion.
4. Determine minimum state needed to compute accurate avg, min, max, count, p95, and sample coverage.
5. Construct a numerical example proving the average of two windows with different counts cannot average the two averages.
6. Trace a sensor reading with `eventTime=09:01`, `ingestTime=09:08`; identify the right bucket and behavior if the rollup is already finalized.
7. Write a MongoDB `$dateTrunc` 5-minute aggregation, then compare it with an equivalent OpenSearch `date_histogram`.
8. Write a PromQL `rate()` for a request counter and explain why `rate` must precede `sum`.
9. If using InfluxDB 2.x, outline raw/rollup buckets and tasks; if 3.x, require verifying different APIs.
10. Explain why histogram/quantile state must be preserved for multi-day p95s and why per-minute p95s cannot be averaged.
11. Write a Java `ResolutionPlanner` choosing a tier with sufficient coverage/resolution/aggregation support.
12. Design an API returning `value, count, finalized, rollupVersion, accuracy, sourceTier` and document gap semantics.
13. Design a rollup job with stable window keys, versioned upserts, and safe reruns.
14. Design watermark/allowed-lateness/recompute policies and recovery after raw TTL expires.
15. Add a sensor offline for 6 hours to tests; prove neither 0°C nor 7°C is filled as measured data.
16. Analyze the impact of adding a `requestId` label to all series and propose a dimension allowlist.
17. Instrument query p95/p99, input-output count discrepancies, watermarks, retention delete lag, and storage by tier.
18. Fault tests: job crash, stream replay, disk full, stale cache revision, corrupted event timestamp, and privacy deletion.
19. Design 12 priority integration tests for the chosen real backend covering boundaries, late events, idempotency, downsampling, retention, and tenancy.
20. Decide which data requires cold archiving to support recomputation after incidents months later.

**Pass criteria:** from raw data, prove **each rollup's correctness** via count/sum/coverage; query API selects resolution per contract without fabricating numbers for missing data; sources are never deleted before rollups are verified; adequate tests exist for late events and job reruns.

## 25. Operational Checklist for Window Aggregation and Multi-Resolution Retention

1. **Clear use case:** realtime monitoring, investigation, dashboard, or compliance report?
2. **Accurate business time:** `eventTime` separated from `ingestTime`; timezone declared.
3. **Explicit boundaries:** use `[start,end)`, never double-counting boundary points.
4. **Right window type:** tumbling, hopping/sliding, session, or calendar.
5. **Do not mix fixed/calendar:** DST and calendar months vary in length.
6. **Clear measured quantity:** gauge, counter, delta, sample mean, or time-weighted mean.
7. **Mergeable aggregate state:** count/sum/min/max, histograms/sketches when needed.
8. **Never mis-average averages:** preserve sub-window counts/weights.
9. **Designed percentiles:** never combine scalar p95s arbitrarily.
10. **Counter resets handled:** `rate` before aggregating across series.
11. **Window states tracked:** open, preliminary, final, corrected, and published.
12. **Allowed lateness policy defined:** watermarks, grace period, and backfills.
13. **Event IDs/versions present:** dedupe and corrections on job replay.
14. **Idempotent rollup path:** stable bucket keys, versioning, and verify/publish.
15. **Guarded retention:** sources never vanish while still needed for recovery.
16. **Per-tier contracts:** resolution, retention, freshness, dimensions, accuracy, and SLAs.
17. **Query planner checks coverage:** never pick a tier solely by name or age.
18. **No fake granularity:** 1m queries against a 1d rollup report unsupported or require stepping down.
19. **No overlapping tier reads:** boundary/stitching tested.
20. **Empty differs from missing:** null/zero/partial/estimated carry distinct meanings.
21. **Query bounds enforced:** time range, bucket count, series count, deadlines, and concurrency.
22. **Cardinality monitored:** never group by near-unique IDs or arbitrary PII.
23. **Engine-accurate lifecycles:** MongoDB TTL, OpenSearch ISM, InfluxDB bucket policies, and ClickHouse TTL differ.
24. **Versions/backends verified:** especially differences between InfluxDB 2.x and 3.x.
25. **Integration tests included:** real backends, late/out-of-order data, retention, and recovery.
26. **Quality monitored:** coverage, rollup lag, corrections, mismatches, and storage costs.
27. **Security and personal data:** tenant isolation, erasing derivatives and archives when required.
28. **Audit/recompute paths:** raw/cold sources and clear lineage.
29. **Benchmark-driven optimization:** bytes/bucket, compression, p95/p99, and cost.
30. **Metadata-rich responses:** `sourceTier`, `step`, `count`, `finalized`, `version`, `accuracy`.

### 25.1. Product- and Version-Specific Technical References

- [MongoDB `$dateTrunc`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/datetrunc/) and [`$setWindowFields`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/setwindowfields/): fixed windows and ordered analytics.
- [MongoDB time-series TTL](https://www.mongodb.com/docs/manual/core/timeseries/timeseries-automatic-removal/): storage duration and background bucket-based removal.
- [OpenSearch `date_histogram`](https://docs.opensearch.org/latest/aggregations/bucket/date-histogram/): `fixed_interval`, `calendar_interval`, timezones, empty buckets.
- [OpenSearch Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/): rollover, snapshots, and index lifecycle.
- [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) and [recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `rate`, histograms, and precomputed metrics.
- [InfluxDB 2.x downsampling tasks](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/): Flux tasks/`aggregateWindow` and bucket retention in the corresponding generation.
- [ClickHouse incremental materialized views](https://clickhouse.com/docs/materialized-view/incremental-materialized-view) and [`AggregatingMergeTree`](https://clickhouse.com/docs/engines/table-engines/mergetree-family/aggregatingmergetree): aggregate states and merging.

Products change APIs, editions, and lifecycle semantics across releases. Always verify **documentation for the exact deployed version**; illustrative snippets in this lesson are not copy-paste migration scripts for every version of MongoDB/OpenSearch/InfluxDB/ClickHouse.

**Conclusion:** Designing a specialized time-series or analytics store is more than choosing a `GROUP BY time` statement. You must define **window types, time anchors, mergeable aggregations, data lateness, completion states, retention tiers, and recovery paths**. In Java applications, the query planner must choose tiers with appropriate resolution and coverage; rollup jobs must be idempotent, preserve state for accurate merging, and allow raw expiration only after summaries are verified. Without these principles, a dashboard may look fast and tidy while **no longer being able to prove its numbers are right**.
