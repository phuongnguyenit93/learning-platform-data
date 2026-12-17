# Late-Arriving Data and Recomputing Affected Aggregate Windows

> **Chapter:** Data Correctness. **Scope:** detecting late-arriving data by event time, identifying affected aggregation windows, designing allowed-lateness policies, and re-running the exact historical slice needing correction. The lesson compares InfluxDB 1.x Continuous Queries, InfluxDB 2.x Flux Tasks, and InfluxDB 3 Core Downsampler/Processing Engine. Examples use database/bucket **telemetry**, measurement/table **env_sensor**, tags **site**/**device_id**, and field **temperature_c**.

A data point can be written to InfluxDB after the time it actually occurred. Disconnected devices, congested network queues, Telegraf retries, or backfilled batches can all cause data to arrive after the dashboard has already computed the average for the corresponding window. When this happens, raw data may still be accurate, while stored downsampled figures become stale.

To keep aggregated results accurate, the pipeline must track **event time**, **arrival time**, **affected time spans**, and **how recomputed results are written**. Re-execution must cover enough source data, preserve window boundaries and tag dimensions, and handle job retries safely. InfluxDB versions differ in behavior—especially how duplicate points are handled—so the same overwrite assumption cannot be applied across all generations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish event time, ingestion/arrival time, and processing time.
2. Recognize late-arriving data, out-of-order data, and corrective records.
3. Accurately determine which time windows and tag groups are affected by a late point.
4. Configure appropriate allowed lateness, watermarks, schedule offsets, and lookback ranges.
5. Choose between recomputing a single window, a multi-window span, or backfilling an entire period.
6. Understand how InfluxDB 1.x Continuous Queries use **RESAMPLE EVERY/FOR** to re-cover recent data.
7. Understand how InfluxDB 2.x Flux Tasks use **offset** and overlapping **range** windows to recompute aggregates.
8. Recognize how InfluxDB 3 Core Downsampler supports scheduled downsampling and on-demand backfills.
9. Design auditable, retryable, and traceable outputs; avoid assuming duplicate-point overwrites are always safe.
10. Verify figures after recomputation and control the cost of re-reading raw data.

## 2. Three Types of Time to Distinguish

### 2.1 Event Time — When the Event Occurred

**Event time** is the timestamp attached to the measurement or event at the source. For sensors, this is when the sensor took the sample; for host metrics, this can be when the agent collected the value; for business events, this is when the transaction actually occurred.

In InfluxDB, the point's timestamp is usually used as event time. When writing Line Protocol, clients should send the measured timestamp rather than letting the server assign arrival time if accurate historical analysis is needed.

### 2.2 Arrival/Ingestion Time — When Data Reached the System

**Arrival time** is when InfluxDB or the ingestion tier receives the data. It can trail event time due to network issues, buffering, retries, batching, or skewed device clocks.

If only event timestamps are stored, we know which window a point belongs to, but it is hard to measure arrival delay. Add a field such as **received_at_ns** or **arrival_delay_ms** when the pipeline needs to monitor lateness. Do not turn arrival timestamps into tags, as each write could create high-cardinality values.

Example of a sensor sampling at 10:02:30 UTC that disconnects and only resends at 10:17:00 UTC:

| Attribute | Value |
|---|---|
| Event time | 10:02:30 |
| Arrival time | 10:17:00 |
| Arrival lag | 14 minutes 30 seconds |
| 5-minute window | 10:00–10:05 |
| Detection time | After the window was first aggregated |

### 2.3 Processing Time — When the Job Runs

**Processing time** is when the task, continuous query, or plugin executes to compute aggregates. Jobs may run at 10:05, 10:10, or 10:20 depending on schedules and configured offsets.

These three timestamps answer three different questions:

- Event time: which window does the data belong to?
- Arrival time: how late did the data arrive?
- Processing time: when did the system compute or recompute it?

Never substitute processing time for event time when bucketing windows. Doing so would misassign a measurement taken at 10:02 that arrived at 10:17 into the 10:15 window.

## 3. Late-Arriving, Out-of-Order, and Corrective Data

The following cases are related but not identical:

| Case | Description | Impact |
|---|---|---|
| Late arrival | Point has an old event time but arrives later | Prior window aggregates may miss points |
| Out-of-order | Point arrives after a point with a newer event time | Arrival order does not match chronological order |
| Duplicate delivery | Same event is sent again | Can create duplicate points or merge by key |
| Corrected event | Source sends a revised value for a recorded event | Prior aggregates may need revision or removal of old data |
| Clock skew | Device clock drifts from UTC | Point can fall into the wrong window even if sent immediately |

A late-arriving point does not automatically trigger recomputation of all stored aggregates. Direct queries on raw data usually see the point once written; previously written downsampled measurements/buckets are separate outputs requiring a pipeline update.

### 3.1 Example of a Stale Aggregate After a Late Point

Suppose the 5-minute window 10:00–10:05 for device **s-01** already has five samples:

| Temperature | Value |
|---|---:|
| Sample 1 | 28.0 |
| Sample 2 | 28.2 |
| Sample 3 | 28.4 |
| Sample 4 | 28.6 |
| Sample 5 | 29.3 |
| **Sum** | **142.5** |
| **Average** | **28.5°C** |
| **Sample count** | **5** |

The job runs at 10:06 and writes an average of 28.5°C to the rollup. At 10:17, the device sends a delayed sample of 31.0°C with event time 10:03:20. The correct result must be:

```text
new_sum   = 142.5 + 31.0 = 173.5
new_count = 5 + 1 = 6
new_mean  = 173.5 / 6 = 28.9167 °C
```

If the dashboard reads only the old rollup, it keeps displaying 28.5°C. If it queries raw data and recalculates, it sees 28.9167°C. The correction pipeline's job is to synchronize stored results with the latest source data.

## 4. Identifying Affected Windows and Groups

### 4.1 Fixed Tumbling Windows

For a fixed window of width **W** and origin **O**, the window containing event time **t** can be determined by:

```text
window_start = O + floor((t - O) / W) * W
window_end   = window_start + W
```

For example, with W = 5 minutes, O = 00:00 UTC, and event time = 10:03:20 UTC, the window is [10:00, 10:05). A point arriving at 10:17 still belongs to the 10:00–10:05 window.

Use the half-open convention **[start, end)**: start is inclusive, end is exclusive. A point at exactly 10:05:00 belongs to the 10:05–10:10 window, not 10:00–10:05.

### 4.2 Affected Windows Include Tag Dimensions

Aggregates are rarely grouped solely by time. If results are grouped by **site** and **device_id**, a late point alters only its matching group:

```text
window = [10:00, 10:05)
site = hcm
device_id = s-01
field = temperature_c
```

There is no need to recompute device **s-02** or site **hn** if aggregations are independent per group and there are no cross-group calculations. Preserve tag dimensions in the aggregate key to avoid overwriting one device's results with another's.

### 4.3 Sliding Windows Can Affect Multiple Windows

With a sliding window of width **W** and slide step **S**, a single event can belong to multiple windows. If W = 15 minutes and S = 5 minutes, a point can affect up to about three windows, depending on timestamp placement and boundary conventions.

Therefore, do not apply a "one late point fixes one bucket" rule across every pipeline. Confirm exact window width, slide/step, offset/origin, and group dimensions before building the list of buckets to recompute.

## 5. Allowed-Lateness and Watermark Policies

### 5.1 What Is Allowed Lateness?

**Allowed lateness** is the delay interval a pipeline accepts for an event to still update mutable results. For example, if a system chooses 20 minutes, a recently closed window remains provisional during this waiting period.

There is no universal value for every workload. Measure actual arrival lag by source, site, or device type. If 99% of points arrive within 8 minutes, you can start testing a 15–20 minute policy and observe remaining post-cutoff corrections.

### 5.2 Watermark Is the Policy-Driven Window Closing Marker

A watermark is the event-time marker at which the pipeline treats prior data as sufficiently complete per the lateness policy. A simple operational approach is:

```text
watermark = current_utc_time - allowed_lateness
```

For pipelines with multiple sources or skewed source clocks, watermarks may be derived from the highest observed event time minus allowed lateness. Exact calculation must fit the data stream and source health.

Watermark is a pipeline policy concept, not a global setting that automatically causes InfluxDB to recompute aggregates. Once a window passes the watermark, the system can mark it final for dashboards; if a very late point still arrives, a separate backfill/correction path is required.

### 5.3 Do Not Treat Final as Absolutely Immutable

A window finalized per SLA can still change due to backfills, corrected records, or unexpected catch-up uploads from devices. Distinguish:

- **Provisional**: still within allowed lateness; regular jobs may recompute it.
- **Final per SLA**: past the watermark; no longer updated in the normal stream.
- **Corrected/Restated**: recomputed via a controlled backfill process.

This distinction helps dashboards explain why a figure might change after publication.

## 6. Offset, Lookback, and Recomputation Windows

Three easily confused concepts:

| Concept | Role | Question Answered |
|---|---|---|
| Schedule interval | How often the job runs | How frequently does it execute? |
| Offset/delay | Wait before job runs | How long to wait so late points have a chance to arrive? |
| Lookback/recompute range | Historical span re-read | How much past data is re-processed per run? |

**Offset does not automatically expand the query range.** It merely delays execution timing per scheduler semantics. To recompute multiple earlier windows, the query must have a sufficiently wide range, or triggers must be configured with an appropriate window/backfill.

### 6.1 Choosing Lookback

Let:

- **L**: allowed lateness to cover.
- **W**: aggregate window width.
- **R**: job execution cadence.
- **M**: safety margin for scheduling jitter, retries, and operational variance.

A conservative starting point for tumbling windows is:

```text
lookback >= L + W + R + M
```

This is a planning rule of thumb, not an InfluxDB constant. If a query processes only closed windows and uses offset to wait for L, lookback may be designed differently; always verify the exact time range the job actually reads.

For example, with W = 5 minutes, R = 5 minutes, L = 20 minutes, and M = 5 minutes, starting lookback can be 35 minutes. Using 1 hour adds safety margin, at the cost of reading more data. Measure actual cost and tune accordingly.

### 6.2 Timeline Example

```text
10:05  Window 10:00–10:05 ends
10:06  Job computes first pass, missing the delayed sample
10:17  Sample with event-time 10:03:20 arrives
10:20  Next job scans lookback and recomputes window 10:00–10:05
10:25  Window passes watermark if allowed lateness is 20 minutes
```

If the job queries only 10:15–10:20, it cannot see the point with event time 10:03:20. Lookback must reach far enough back to re-read the entire old window.

## 7. Workflow for Recomputing an Aggregated Range

A correction workflow can follow these steps:

1. **Detect the late point:** record event time, arrival time, source, and lag.
2. **Compute window:** identify start/end using the exact same interval and origin used during downsampling.
3. **Identify group:** preserve exact measurement/table and tag dimensions.
4. **Read raw data:** re-query all source data in the affected window.
5. **Recompute from source:** apply the exact same aggregate, null policy, and filter predicates.
6. **Write correction:** use a version-appropriate mechanism so old results are not mistakenly selected.
7. **Verify:** compare count/sum/min/max/avg against source data.
8. **Record audit trail:** log recompute timestamp, source range, point counts, and job status.
9. **Monitor backlog:** alert when late arrivals exceed policy or correction jobs fail.

If a late point affects multiple windows, generate the list of affected buckets and process them individually or in batches. Avoid re-running the entire history for a single point.

## 8. Keeping Aggregation Formulas and Boundaries Consistent

### 8.1 Recompute from Raw Data

The most reliable approach is re-reading raw points in the exact window and applying the same formula. Do not use old downsampled aggregates as inputs to recalculate raw averages unless sufficient statistical components were retained.

For instance, to recompute an average, store **sum** and **count** in the rollup so groups can be merged with accurate weights. Storing only **avg** is insufficient to average multiple buckets with unequal sample counts.

### 8.2 Do Not Arbitrarily Average Averages

Suppose two groups have:

- Device A: 100 samples, average 20°C.
- Device B: 10 samples, average 30°C.

The simple average of the two averages is 25°C. The true average of all 110 samples is:

```text
(100 * 20 + 10 * 30) / (100 + 10) = 20.9091 °C
```

When recomputing a site from per-device rollups, use **sum/count** or read raw data. Never compute AVG of AVG if sample counts differ across groups.

### 8.3 Preserve the Same Origin, Timezone, and Group Key

A 5-minute window must have identical boundaries on the initial run and recompute runs. Keep consistent:

- Interval/window width.
- Window origin or offset.
- Timezone and calendar-day rules if using wall-clock time.
- Tag dimensions and filter predicates.
- Handling of NULLs, fill, and invalid data.
- Whether the representative timestamp marks window start or window end.

Changing any of these parameters between runs can write results to a different bucket or alter the meaning of the figures.

## 9. InfluxDB 1.x: Continuous Query and RESAMPLE

InfluxDB 1.x uses InfluxQL Continuous Queries (CQs) to run scheduled aggregates and write to a destination measurement. Advanced syntax includes **RESAMPLE EVERY** and **FOR**:

- **EVERY** sets how often the CQ re-runs.
- **FOR** sets the duration of the historical range each run re-covers.
- CQs generate time ranges automatically based on server time and bucket boundaries; do not add an arbitrary time filter expecting it to override the CQ's generated range.

Example recomputing 5-minute windows over the last 30 minutes:

```sql
CREATE CONTINUOUS QUERY "cq_env_sensor_5m" ON "telemetry"
RESAMPLE EVERY 5m FOR 30m
BEGIN
  SELECT mean("temperature_c") AS "mean_temperature_c"
  INTO "rollup_5m"
  FROM "env_sensor"
  GROUP BY time(5m), "site", "device_id"
END
```

With EVERY 5m, the job runs every 5 minutes. FOR 30m makes each run re-evaluate a 30-minute span instead of computing only the most recently closed bucket. A point arriving late within that overlap window has a chance to update the older bucket's aggregate.

### 9.1 Choosing FOR Based on Latency

If allowed lateness is 20 minutes and the window is 5 minutes, FOR 30–35 minutes is a reasonable starting point to test, accounting for run cadence. Setting FOR too short drops late points; setting it too long forces CQs to re-read excessive data every run.

### 9.2 Preserving Tags When Writing INTO

Aggregated results must keep needed tag dimensions. In the example, **site** and **device_id** are included in GROUP BY so each device keeps its own series in the rollup. When using wildcards in INTO/GROUP BY for general CQs, verify InfluxQL tag-preservation behavior so tags are not unintentionally converted into fields.

### 9.3 Limitations of CQs

CQs are a scheduled mechanism for near-real-time data; they do not replace ad-hoc backfill workflows for very old historical spans. When late data exceeds FOR or schemas/formulas change, run a controlled backfill query and verify destination data.

## 10. InfluxDB 2.x: Flux Tasks, Offset, and Overlapping Ranges

InfluxDB OSS 2.x uses Flux Tasks to run scheduled pipelines. The task option **offset** delays execution to wait for potentially late data. The historical range to recompute must still be explicitly specified in **range()**.

Example task running every 5 minutes, waiting 10 minutes, and re-reading one hour of raw data:

```flux
option task = {
  name: "env_sensor_5m_recompute",
  every: 5m,
  offset: 10m,
}

lookback = 1h

from(bucket: "telemetry_raw")
  |> range(start: -lookback, stop: 0s)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false
  )
  |> to(bucket: "telemetry_rollup", org: "my-org")
```

In this example, **offset: 10m** delays task execution so device data has time to arrive. **lookback = 1h** scans one hour of event-time data per run. Both settings solve different problems; adding only offset while keeping range to one bucket still drops points arriving later than that window.

### 10.1 Choosing Lookback and Overlap

If a task runs every 5 minutes but range re-reads one hour, runs have overlapping data spans. Buckets in the overlap region are recomputed multiple times; this is intentional to catch late points.

In InfluxDB 2.x, writes with the same measurement, tag set, and timestamp merge; conflicting field keys take the newer write's value. Thus, if aggregate timestamps and group tags are stable, rewriting the same rollup point can update aggregate fields. However, if field sets, tags, or group keys change, check for leftover stale data at the destination and clean/rebuild the affected range if needed.

### 10.2 Choosing a Stable timeSrc

**aggregateWindow()** defaults to assigning the aggregate timestamp from the **_stop** column. Keep the exact same **timeSrc**/**timeDst** settings between initial and recompute runs. If one pipeline uses window start and another uses window end, they can write two points at different timestamps for the same bucket and dashboards will display both.

### 10.3 Retries and Write Failures

Tasks can re-run after failures. Design ranges and destinations so retries do not produce a different set of aggregates than a prior successful run. Monitor task run status, **to()** errors, source point counts, and destination point counts; do not monitor only whether the task was scheduled.

## 11. InfluxDB 3 Core: Downsampler and Backfill

InfluxDB 3 Core supports SQL and InfluxQL; Flux is not supported in Core. For scheduled downsampling, use the Processing Engine and the **Downsampler plugin**. The plugin supports scheduled batches on historical data and on-demand backfills via HTTP requests.

Example creating a scheduled trigger re-reading a 6-hour window, aggregating in 5-minute intervals:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path "gh:influxdata/downsampler/downsampler.py" \
  --trigger-spec "every:5m" \
  --trigger-arguments 'source_measurement=env_sensor,target_measurement=env_sensor_5m,interval=5min,window=6h,calculations=avg,specific_fields=temperature_c' \
  env_sensor_5m_downsample
```

In this configuration:

- **source_measurement** is the raw source.
- **target_measurement** is where downsampled data is written.
- **interval** is the length of each aggregate bucket.
- **window** is the historical span of each scheduled job.
- **calculations** selects the aggregation operations.
- **specific_fields** restricts which fields are downsampled.

**window=6h** makes each job revisit a historical region wider than one bucket, providing opportunity to capture late-arriving data. Choose window based on lateness policy and run schedule; inspect trigger logs to confirm the intended data span is processed.

### 11.1 On-Demand Backfill

The Downsampler supports request-based triggers to process a historical range. HTTP requests can specify **backfill_start**, **backfill_end**, and **batch_size**. This is suited for when:

- A device uploads catch-up data from an earlier shift/day.
- The ingestion system suffered downtime and recovered.
- An aggregation formula was fixed and a span must be recomputed.
- A span was missed due to a trigger failure.

Split backfills into batches with non-overlapping boundaries, record start/end times, and track completed batch counts. Avoid running a full-history backfill if only a few windows were affected.

### 11.2 Duplicate Point Caveat in InfluxDB 3 Core

InfluxDB 3 Core does not guarantee that a later write will deterministically overwrite an older value when two points share the same table, tag set, and timestamp. Therefore, do not assume a second Downsampler run will reliably replace an old aggregate at the same key. Correction designs must account for append-only behavior or separate rebuild workflows.

## 12. Writing Corrections Safely by Generation

### 12.1 InfluxDB 1.x and 2.x

In InfluxDB 1.x/2.x, points are identified by measurement, tag set, and timestamp. Rewriting the same point merges field sets, and conflicting field values take the newer write's value. This provides a convenient way to update rollups provided:

- Aggregate timestamps are always identical.
- Tag sets remain unchanged.
- Aggregate field keys remain unchanged.
- Recomputations read complete source data.
- No obsolete fields need deletion by omission in the new write.

The merge mechanism does not remove pre-existing fields if a later write omits them. If the aggregate schema changes, consider deleting/rebuilding the target span rather than assuming new writes clean up all old data.

### 12.2 InfluxDB 3 Core

In InfluxDB 3 Core, duplicate points with the same table, tag set, and timestamp merge field sets, but conflicting values are not guaranteed by write order. Therefore, do not rely on same-key overwrites as a correction mechanism where strict accuracy is required.

A safer pattern is storing **append-only aggregate revisions**:

- Use the target point's timestamp as **revision_time**, a unique timestamp for each revision row within the same table/tag set.
- Store actual recompute start/end timestamps in a **calculated_at_ns** field or job metadata.
- Store **window_start_ns** and **window_end_ns** as fields to denote the source bucket.
- Keep **site**, **device_id**, and necessary dimensions as tags.
- Store **avg**, **sum**, **count**, **min**, **max**, and a run identifier for traceability.
- Each aggregate row requires a unique revision_time within the same tag set. A job may emit many buckets for the same site/device; using one shared computation timestamp across all rows causes point-key collisions and merging. Assign monotonically increasing timestamps per row while storing the actual `calculated_at_ns` as a field.

Illustrative Line Protocol example:

```text
env_sensor_5m_revision,site=hcm,device_id=s-01 window_start_ns=1796647200000000000i,window_end_ns=1796647500000000000i,calculated_at_ns=1796648220000000000i,avg_temperature_c=28.9167,sum_temperature_c=173.5,sample_count=6i,run_id="recalc-20261207-101800" 1796648220000000001
```

Here the trailing timestamp is the row's unique revision_time; **calculated_at_ns** records the actual calculation time, while **window_start_ns**/**window_end_ns** describe the aggregated event-time window. For multiple buckets of the same site/device in a single run, assign distinct revision_times per row to avoid key collisions. Subsequent corrections write new points with new revision_times. Applications read the latest revision per window and tag combination, e.g., via a query using **ROW_NUMBER()** partitioned by **window_start_ns**, site, device_id ordered by descending revision_time, or equivalent application-layer logic.

The append-only approach increases record counts and requires a retention policy for revision history. In exchange, it preserves correction history and avoids depending on non-deterministic overwrite behavior. Another option is building a fresh target table, fully verifying it, and switching consumers over via a controlled release process.

### 12.3 Do Not Use Unbounded revision_id Tags

You could add a **revision_id** tag to distinguish each run, but continually minting new tag values increases cardinality. If using a revision model, select keys deliberately, cap retention, and evaluate index overhead. Using a unique calculated_at timestamp combined with a window_start field usually expresses the "one bucket has many computation revisions" relationship more cleanly.

## 13. Controlled Historical Backfills

A backfill job must explicitly declare:

| Parameter | Example | Meaning |
|---|---|---|
| Source range start | 2026-12-07 00:00 UTC | Raw read start boundary |
| Source range end | 2026-12-07 06:00 UTC | Exclusive upper bound |
| Window | 5m | Aggregate size |
| Dimensions | site, device_id | Grouping dimensions |
| Formula | avg, sum, count | Values to compute |
| Target | env_sensor_5m | Output destination |
| Run ID | backfill-20261207-01 | Execution traceability |

### 13.1 Use Half-Open Intervals

Always use **[start, end)** for adjacent batches:

```sql
-- Batch 1
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T06:00:00Z'

-- Batch 2
WHERE time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
```

A point at exactly 06:00 belongs only to Batch 2. This prevents drops or double-reads at boundaries.

### 13.2 Recompute Whole Windows Cut at Boundaries

If a backfill range starts at 10:02 while buckets are 10:00–10:05, the first aggregate covers only part of the points. To get a complete bucket result, expand source range back to bucket start 10:00. Similarly, if end falls mid-bucket, decide whether to wait for the bucket to close or compute partial and mark provisional.

### 13.3 Do Not Read Source Data from Old Rollups

Backfills must read a source of sufficient resolution. Reading a stale rollup to build a new rollup leaves late points that were missing from the old rollup still missing. For non-mergeable aggregates like median/percentile, reading the raw source is especially critical.

## 14. Verification After Recomputation

Do not mark a correction successful solely because the job returned exit code 0. Verify:

1. **Coverage:** did the actual source range include both the window and the late point's event time?
2. **Group identity:** were site/device/host and tags preserved intact?
3. **Window key:** do representative timestamps and window starts match origin/interval?
4. **Sample count:** did sample count after correction increase by the exact count of valid points?
5. **Aggregate values:** are sum, count, min, max, and avg consistent?
6. **Target behavior:** did new writes update, create a revision, or leave stale records behind?
7. **Downstream:** do dashboards/APIs select the latest revision or the correct rollup table?
8. **Traceability:** are run ID, run time, source range, and status recorded?

Example SQL verification query on raw windows in InfluxDB 3:

```sql
SELECT
  site,
  device_id,
  COUNT(temperature_c) AS sample_count,
  SUM(temperature_c) AS sum_temperature_c,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:05:00Z'
GROUP BY site, device_id;
```

Compare group **hcm/s-01** against the post-correction rollup. If raw count is 6 while rollup remains 5, the pipeline may have failed to re-scan the range, filtered the wrong field, or failed to update consumer outputs.

## 15. Monitoring Lateness and Correction Backlogs

Monitor at least the following metrics:

| Operational Metric | Question |
|---|---|
| Arrival lag p50/p95/p99 | How late do most points arrive? |
| Late point count | How many points arrive after their bucket was computed? |
| Beyond-watermark count | How many points arrive past allowed lateness? |
| Recompute jobs queued/running/failed | Is the correction backlog growing or shrinking? |
| Recompute duration | How long does it take to recompute an hour/day of data? |
| Recomputed window count | How many buckets were corrected? |
| Raw-to-rollup count delta | Do rollups match source sample counts? |
| Correction age | When is the oldest bucket still awaiting correction? |

Separate ingestion failures from correction failures. If raw points never entered the database, re-running aggregates cannot fix the results. If raw points exist while rollups remain stale, investigate the scheduler, lookback, and destination writes.

## 16. Performance and Safe Operations

### 16.1 Recompute Only the Affected Slice

One late point on one device should not trigger a full-database scan if aggregates are grouped independently. Scope down by time range, measurement, site/device, and field. For large backfills, batch by time to control memory, duration, and retries.

### 16.2 Balancing Lookback and Cost

Too short a lookback misses late points; too long a lookback re-reads unchanged data repeatedly. Use arrival lag distributions and actual correction counts to tune. You can run a shorter frequent lookback paired with a less frequent reconciliation job for very late data.

### 16.3 Controlled Retries

When a job partially fails, checkpoint completed batches. Retry failed batches with identical source bounds and formulas. If the destination does not support deterministic overwrites, use revisioned output or rebuild strategies; do not endlessly resend identical duplicate keys hoping the latest one wins.

### 16.4 Retention Must Cover the Correction Window

Raw data must remain present long enough for recomputation. If raw retention is shorter than allowed lateness plus detection time, queue backlog, and backfill duration, the system loses its source to fix aggregates. Ensure raw retention covers the correction SLA plus buffer.

### 16.5 Throttling Backfills

Run backfills outside peak hours if they contend for CPU, I/O, and cache against dashboard queries. Limit concurrent batches, monitor duration, and pause if load exceeds operational thresholds. Prioritize fixing recent spans first if dashboards are actively displaying errors.

## 17. Self-Check Exercises

### Exercise A — Identifying Event Time

A sensor samples at 10:02:30 but resends at 10:17. Which timestamp determines its 5-minute bucket?

**Answer:** Event time 10:02:30. Arrival time measures lateness; it does not replace event time for bucketing.

### Exercise B — Identifying the Affected Bucket

5-minute window, 00:00 UTC origin, point has event time 10:03:20. Which bucket needs recomputation?

**Answer:** [10:00, 10:05). If aggregates are grouped by site/device, only the matching tag group needs updating.

### Exercise C — Distinguishing Offset and Lookback

A task runs every 5 minutes with a 10-minute offset, but the query reads only the latest 5 minutes. What can happen?

**Answer:** The task waits 10 minutes, yet the query range still covers only one bucket per range configuration. Points arriving later or outside that bucket are still missed. Expand range/lookback to re-scan older windows.

### Exercise D — Choosing RESAMPLE

A CQ has `GROUP BY time(5m)`, `EVERY 5m`, and `FOR 30m`. What does FOR mean?

**Answer:** Each CQ run revisits a 30-minute historical range; EVERY is the execution frequency. FOR is not the bucket size, as buckets remain 5 minutes.

### Exercise E — Weighted Average

Group A has 100 samples averaging 20°C; Group B has 10 samples averaging 30°C. Calculate the overall average.

**Answer:** (100 × 20 + 10 × 30) / 110 = 20.9091°C. Do not take the simple average 25°C.

### Exercise F — InfluxDB 3 Core

Should you rely on a later write to overwrite an aggregate sharing the same table/tag/timestamp in InfluxDB 3 Core?

**Answer:** No. Core documentation notes that duplicate-point overwrites are non-deterministic. Use append-only revisions or rebuild-and-switch when verifiable corrections are needed.

### Exercise G — Raw vs. Rollup?

A late point is absent from an old rollup. Which source should be used for recomputation?

**Answer:** Read raw data of sufficient resolution across the entire affected window. Using the old rollup will continue omitting the late point.

## 18. Late-Data Pipeline Design Checklist

- [ ] Timestamps stored in points reflect event time.
- [ ] Arrival lag is measurable via `received_at` or an equivalent metric.
- [ ] Window width, origin, timezone, and tag dimensions are defined.
- [ ] Allowed lateness is chosen based on actual latency distributions.
- [ ] Schedule offset is distinguished from lookback/recompute range.
- [ ] Lookback covers lateness, window width, job period, and safety margin.
- [ ] Recomputation queries read raw data in half-open ranges [start, end).
- [ ] Formulas, null policies, and group keys match the initial aggregation.
- [ ] InfluxDB 1.x uses `RESAMPLE EVERY/FOR` with adequate coverage.
- [ ] InfluxDB 2.x Tasks use offset and sufficiently wide overlapping ranges.
- [ ] InfluxDB 3 Core does not rely on duplicate-point overwrites; revision/rebuild strategy is in place.
- [ ] Backfills include batching, checkpoints, retries, and run IDs.
- [ ] Raw retention is long enough to support the correction SLA.
- [ ] Post-correction counts/sums/averages are reconciled against source data.
- [ ] Late-point counts, beyond-watermark counts, and correction backlogs are monitored.

## 19. Conclusion

Late-arriving data alters the results of already-aggregated windows even though the point's event timestamp remains accurate. Pipelines must use event time to assign buckets, arrival time to measure lag, and processing time to schedule jobs. Based on allowed lateness and run cadence, design offsets and lookbacks wide enough to re-read all affected windows. InfluxDB 1.x provides CQs with RESAMPLE EVERY/FOR; InfluxDB 2.x uses Flux Tasks with offset and overlapping ranges; InfluxDB 3 Core provides Downsampler for scheduled processing and backfills. Specifically, Core does not guarantee write-order duplicate overwrites, so strict corrections require versioned append-only outputs or rebuild workflows. Reconciling counts, sums, and aggregates against raw data is the final step to prove results have been corrected accurately.

### Official Documentation

- [InfluxDB 1.x — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/).
- [InfluxDB 1.x — Frequently asked questions: duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
- [InfluxDB 2.x — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/).
- [InfluxDB 2.x — Downsample data in an InfluxDB task](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/).
- [InfluxDB 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB 3 Core — Downsampler plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/).
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
