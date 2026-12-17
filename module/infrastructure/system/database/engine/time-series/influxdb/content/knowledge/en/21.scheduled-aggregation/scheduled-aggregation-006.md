# Handling Late Data, Overlapping Windows, and Idempotent Re-Runs

> **Chapter:** Scheduled Aggregation. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson focuses on three issues that commonly corrupt scheduled aggregation results: data arriving after a window has already been aggregated, multiple runs reprocessing the same window, and jobs needing to rerun after failures or backfills. The focus is on designing time boundaries, replay ranges, and output identities so repeated execution does not inflate metrics or create erroneous records.

Scheduled aggregation is more than running an average or sum on a schedule. A job can run right on time yet miss late-arriving data; a job can catch late data yet double-count it; a retry can write partial results before failing. For reliable results, you must distinguish event time from ingest time, define how late data is tolerated, reprocess a bounded overlapping range, and choose output write patterns matching the semantics of your InfluxDB version.

This lesson compares InfluxDB 1.x Continuous Queries (CQs), InfluxDB 2.x Flux Tasks, and InfluxDB 3 Core/Enterprise Processing Engine. The three generations differ in scheduling mechanisms and duplicate-point handling; you cannot carry a TSM 1.x/2.x retry/idempotency strategy directly over to InfluxDB 3 without adaptation.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish event time, arrival/ingest time, processing time, and late-arriving data.
2. Define allowed lateness, execution offset, and replay horizon.
3. Design time windows with consistent boundaries that avoid double-counting boundary points.
4. Use `RESAMPLE EVERY/FOR` to reprocess recent windows in InfluxDB 1.x.
5. Use Flux Task `every`, `offset`, `range()`, and `aggregateWindow()` to handle lateness in InfluxDB 2.x.
6. Distinguish task scheduling offset from window alignment offset.
7. Use Processing Engine scheduled triggers and SQL `DATE_BIN` in InfluxDB 3.
8. Explain when duplicate writes update results in 1.x/2.x and why you must not rely on overwrite in InfluxDB 3 Core.
9. Design verifiable replay, backfill, and retry workflows.
10. Monitor watermarks, task lag, sample counts, and aggregate completion status.

## 2. Event Time and Late-Arriving Data

### 2.1. Three Timestamps That Must Not Be Conflated

A telemetry record can carry multiple timestamps:

| Timestamp | Meaning | Example |
| --- | --- | --- |
| Event time | When the sensor measured or the event actually occurred | Sensor measured at 09:04:30 |
| Arrival/ingest time | When InfluxDB received the point | Agent flushed backlog at 09:12:00 |
| Processing time | When the task/CQ reads and aggregates the point | Job ran at 09:15:00 |

When aggregating historical telemetry, bucket by the event time recorded in the point's timestamp. Using arrival time instead of event time places a reading taken at 09:04 but sent at 09:12 into the 09:10–09:15 window; both historical trends and sensor latency become misrepresented.

Arrival time remains useful for measuring ingest latency. You can retain an `ingested_at` field or equivalent metadata if the pipeline supports it, but do not replace event timestamps with server receipt times.

### 2.2. Example of a Point Arriving After the Job Ran

Suppose a temperature sensor emits one sample every 30 seconds. The aggregation window is 5 minutes using the half-open convention:

\[
[09{:}00{:}00,\ 09{:}05{:}00)
\]

The job runs at 09:05 and averages points whose event times lie in that window. A point with event time 09:04:30 that only reaches the server at 09:12 is absent from the 09:05 run. Without replay, the 09:00–09:05 aggregate permanently keeps an under-sampled result.

If the job runs again at 09:15 and re-queries the exact 09:00–09:05 window, the late sample is included in the new result. This is only valid if the later run's output replaces the previous result or is managed as a newer version; if each run adds onto the previous result, metrics double.

### 2.3. Allowed Lateness and Watermark

**Allowed lateness** is the delay threshold the system agrees to wait for or reprocess. For example, if most telemetry arrives within 2 minutes but can lag up to 10 minutes, you can set allowed lateness to 10 minutes and track points arriving later as exceptions.

**Watermark** is the event-time threshold beyond which the pipeline considers data sufficiently complete under its lateness policy. With InfluxDB CQs/Flux Tasks/Processing Engine, do not assume the engine automatically tracks a business watermark across all sources. Operators must select query ranges, execution offsets, and replay spans to enforce that policy.

A window can be classified as:

- **Open:** the window end time has not yet passed.
- **Provisional:** the window has closed but remains inside the allowed-lateness window; results may still change.
- **Final per policy:** past the watermark and waiting period; normal late data is no longer expected.
- **Corrected:** recomputed due to a backfill or very late data arriving after finalization.

Do not drop or ignore late points simply because the aggregate already ran. Decide explicitly whether they are replayed automatically, backfilled manually, or logged as late-beyond-policy.

### 2.4. Choosing Execution Offset

Execution offset is the delay before a job starts after its scheduled mark. If a task is scheduled for 09:05, a 10-minute offset runs the job around 09:15 to give points from the just-closed window extra time to arrive.

Offset reduces how often aggregates need correction, but it does not replace replay. If a point arrives 25 minutes late while the job only waits 10 minutes and reads a single window, that point is still missed. Pair offset with an adequately wide overlapping query.

### 2.5. Setting Lateness Limits and Handling Outliers

Do not choose allowed lateness by intuition alone. Measure the distribution of `arrival_time - event_time` by source, gateway, or device type. Example:

| Latency | Illustrative Sample Share | Handling |
| --- | ---: | --- |
| 0–1 minute | 95% | Normal schedule wait |
| 1–5 minutes | 4% | Execution offset and short replay |
| 5–15 minutes | 0.8% | Overlapping replay or backfill |
| Over 15 minutes | 0.2% | Flag as late; handle via exception workflow |

Percentages are illustrative only. If long outages cause multi-hour delays, use a dedicated backfill job instead of extending the replay horizon indefinitely on a task running every minute.

## 3. Designing Windows and Replay Ranges

### 3.1. Using Half-Open Intervals [start, stop)

Each window should have an inclusive start and an exclusive stop:

- Window 09:00–09:05: `time >= 09:00 AND time < 09:05`.
- Window 09:05–09:10: `time >= 09:05 AND time < 09:10`.

A point at exactly 09:05 belongs only to the second window. This prevents boundary points from being counted in two adjacent windows.

InfluxQL CQs generate window time ranges automatically. Flux `range()` is start-inclusive and stop-exclusive. In SQL, write `time >= start AND time < stop` explicitly. Do not mix `<= stop` in one job and `< stop` in another.

### 3.2. Distinguishing Window Size from Job Frequency

Define the symbols:

- `W`: aggregate window length, e.g., 5 minutes.
- `F`: job frequency, e.g., every 5 minutes or every hour.
- `L`: allowed lateness.
- `O`: execution offset.
- `M`: margin to cover job pauses or unusually slow ingest.
- `R`: length of data range re-read on each run.

If a job runs every `F`, the minimum replay span typically needs to cover one unprocessed period plus allowed lateness and margin:

\[
R \geq F + L + M
\]

This is a pragmatic design rule, not a mandatory InfluxDB formula. If job schedule, offset, or watermark are defined differently, recompute `start` and `stop` relative to execution time.

Example:
- Job runs every 5 minutes (`F = 5m`).
- Allow points up to 10 minutes late (`L = 10m`).
- Add a 5-minute safety margin (`M = 5m`).
- Each run re-reads at least 20 minutes (`R = 20m`), ending at a closed window boundary after subtracting offset.

### 3.3. Overlap Must Be Bounded

If every run re-reads multiple past windows, outputs are rewritten multiple times. This is intentional to fix aggregates when late data arrives. However:
- Overlap that is too short misses late data.
- Overlap that is too long increases CPU, I/O, and write amplification.
- Unbounded overlap causes the job to scan history unnecessarily on every run.
- Overlap without replacement semantics can create duplicates or double-counting.

Give frequent jobs a finite replay horizon. Separate multi-day historical backfills into their own process with explicit scope, progress tracking, and verification.

### 3.4. Time Alignment and Output Timestamps

Every run must use the exact same:
- Timezone and UTC convention.
- Window length.
- Window origin/alignment.
- Representative timestamp rule (start-of-window or end-of-window).
- Tag set distinguishing series.
- Output measurement/table and field names.

If the first run timestamps at the start of the window and a rerun timestamps at the end of the window, the two outputs have different point identities and will not overwrite each other.

In Flux, `aggregateWindow()` defaults to `timeSrc: "_stop"` and writes the timestamp into `_time`; if start-of-window timestamps are desired, set `timeSrc: "_start"` explicitly. `aggregateWindow(offset: ...)` shifts window boundaries, not the task run schedule.

### 3.5. Recompute Aggregates from Source Data, Never Add onto Old Aggregates

When replaying a window, recompute from raw data or from an intermediate tier that merges accurately. Do not add an old aggregate onto a new aggregate if the query already re-reads the full raw window.

For example, if the first run computed `sum(requests)=100` and the replay returns `sum(requests)=120`, overwrite 100 with 120. Adding `100 + 120` gives 220, which is wrong because both runs represent the same window.

For multi-tier means, retain `sum` and `count` so they can be combined with proper weights. Never average means that have different sample counts.

## 4. InfluxDB 1.x: Continuous Queries and RESAMPLE

### 4.1. Basic CQ

A Continuous Query (CQ) in InfluxDB 1.x is an InfluxQL query that runs automatically on real-time data and writes results to a destination measurement. Basic syntax requires an aggregate function, `INTO`, and `GROUP BY time()`:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m" ON "telemetry"
BEGIN
    SELECT mean("usage_user")
    INTO "rollup_400d"."cpu_5m"
    FROM "raw_30d"."cpu"
    GROUP BY time(5m), "host"
END
~~~

This example computes the 5-minute mean by `host`, reading from RP `raw_30d` and writing to RP `rollup_400d`. `GROUP BY time(5m)` is also the default execution period of the basic CQ.

Basic CQs generate their own time range at execution time. User-supplied time filters in the CQ's `WHERE` clause are ignored; CQs only process corresponding real-time windows and are not automatic historical backfill mechanisms.

### 4.2. Using RESAMPLE EVERY/FOR to Replay Recent Windows

Advanced syntax specifies execution frequency (`EVERY`) and queried range per run (`FOR`):

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m_replay" ON "telemetry"
RESAMPLE EVERY 5m FOR 15m
BEGIN
    SELECT mean("usage_user")
    INTO "rollup_400d"."cpu_5m"
    FROM "raw_30d"."cpu"
    GROUP BY time(5m), "host"
END
~~~

With `EVERY 5m`, the CQ runs every 5 minutes. With `FOR 15m`, each run re-reads the last 15 minutes of data—three 5-minute windows. Previously computed windows are recomputed while they remain within the `FOR` span.

In an advanced CQ, `FOR` must be at least equal to `GROUP BY time()` or `EVERY`, whichever is larger. If `FOR` is shorter than the execution interval, InfluxDB rejects the query to prevent gaps between runs.

### 4.3. Why CQ Reruns Do Not Automatically Double-Count

InfluxDB 1.x identifies a point by measurement, tag set, and timestamp. When a CQ writes again with the same measurement/tag/timestamp, matching field keys are updated with the new value. CQ documentation explicitly illustrates a window being computed twice: the second run includes newly arrived data and overwrites the field on the previous window's point.

This enables the `RESAMPLE` pattern to act as an in-place window aggregate update, provided the output keeps the same:
- Destination measurement.
- Tag set (e.g., `host`).
- Bucket timestamp.
- Field key.

If the query changes the tag set or destination measurement, old points do not vanish automatically. Explicit cleanup/rebuilding is needed to replace an entire data region.

### 4.4. CQs Are Not Historical Backfill Tools

CQs operate on real-time data. To recompute data older than the `RESAMPLE` range, execute a manual `INTO` query with an explicit time range:

~~~sql
SELECT mean("usage_user")
INTO "rollup_400d"."cpu_5m"
FROM "raw_30d"."cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z'
GROUP BY time(5m), "host"
~~~

Split backfills into bounded time chunks for verification and resumption on error. Do not add `WHERE time` inside a CQ definition expecting the CQ to backfill older dates; CQ time filters are system-generated and ignore user time predicates.

### 4.5. When Does a CQ Emit No Output?

A basic CQ does not write a point for a time interval if no data exists. Basic syntax also ignores `fill()` if included in a CQ; handling empty intervals requires advanced syntax and understanding `fill()` semantics. Do not treat "no output point" as zero unless business rules explicitly define it that way.

## 5. InfluxDB 2.x: Flux Tasks, offset, and aggregateWindow

### 5.1. Task Schedule and offset

A Flux Task can run on `every` or `cron`; the two options are mutually exclusive. `offset` delays execution time to wait for late data while keeping the time range anchored to the original scheduled mark.

Example:

~~~flux
option task = {
    name: "cpu_5m_rollup",
    every: 5m,
    offset: 10m,
}
~~~

The task is scheduled every 5 minutes but executes 10 minutes late. InfluxDB does not guarantee tasks start at the exact scheduled instant; monitor run logs and actual latency rather than assuming the schedule acts as a strict watermark.

### 5.2. Creating a Replay Range in Flux

Suppose a task runs every 5 minutes with a 10-minute offset and needs to replay an additional 10 minutes prior to the newly due period. At run time 10:10:
- Original scheduled mark is 10:00.
- `task.offset` is 10 minutes.
- `task.every` is 5 minutes.
- Extra overlap is 10 minutes.
- Needed query range is 09:45 to 10:00.

You can express this range relatively:

~~~flux
from(bucket: "metrics-raw")
    |> range(
        start: -(task.every + task.offset + 10m),
        stop: -task.offset,
    )
~~~

`range()` is start-inclusive and stop-exclusive. The expression above re-reads 15 minutes of data: the 5-minute period due plus 10 minutes of overlap. To cover longer lateness or brief outages, increase the overlap; do not change the aggregate window size merely to extend replay.

### 5.3. Aggregating Across Stable Windows

Complete example:

~~~flux
option task = {
    name: "cpu_5m_rollup",
    every: 5m,
    offset: 10m,
}

from(bucket: "metrics-raw")
    |> range(
        start: -(task.every + task.offset + 10m),
        stop: -task.offset,
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
    )
    |> set(key: "_measurement", value: "cpu_5m")
    |> to(bucket: "metrics-rollup")
~~~

Points to keep consistent:
- `range()` supplies `_start` and `_stop` to `aggregateWindow()`.
- `every: 5m` defines the aggregation window size.
- `timeSrc: "_start"` places the output timestamp at the start of the window.
- `host` or other tag dimensions must remain in the group key so outputs preserve series.
- `to()` writes `_time`, `_measurement`, `_field`, `_value`, plus tag columns into the destination bucket.

### 5.4. Two Completely Different Offsets

| Offset | Where Configured | Effect |
| --- | --- | --- |
| `task.offset` | `option task` | Delays run schedule to wait for late data |
| `aggregateWindow(offset: ...)` | `aggregateWindow()` function | Shifts time window boundaries |

Do not use `aggregateWindow(offset: 10m)` in place of task offset. Shifting window boundaries alone still lets the job run too early and miss late points. Conversely, task offset does not alter how buckets are aligned.

### 5.5. Longer Replays and Backfills

If a job runs every 5 minutes but must recover 2 hours after an outage, extend `range(start: ...)` to cover those 2 hours while keeping `stop` at the closed mark. Run the exact same transformation over a bounded time range. Because the task runs frequently, avoid scanning many days of history on every scheduled run.

To backfill an older day, run the Flux transformation as a manual query with `range(start: <absolute>, stop: <absolute>)`, omitting `option task` if running ad hoc. Use the same `aggregateWindow`, alignment, and destination so outputs share identical identities with the scheduled task.

## 6. InfluxDB 3 Core/Enterprise: Scheduled Triggers and SQL

### 6.1. Scheduled Aggregation in the Processing Engine

InfluxDB 3 Core and Enterprise include the Processing Engine to run Python plugins on data writes, scheduled intervals, or HTTP requests. Scheduled triggers use:
- `every:DURATION`, e.g., `every:5m`.
- `cron:EXPRESSION`, using 6-field cron: second, minute, hour, day of month, month, and day of week.

Unlike Flux Tasks, a scheduled trigger invokes the Python function `process_scheduled_call()`. The plugin computes the time range, executes SQL, processes results, and writes data. The engine does not infer per-sensor allowed lateness; that logic lives in the plugin or pipeline.

Example creating a trigger:

~~~bash
influxdb3 create trigger \
  --database telemetry \
  --token "$AUTH_TOKEN" \
  --path cpu_rollup.py \
  --trigger-spec every:5m \
  --error-behavior retry \
  cpu_rollup_5m
~~~

The Processing Engine must be enabled/configured for the deployment, and the plugin file must exist in the plugin directory or be uploaded via a supported mechanism. Current CLI uses `--path`; `--plugin-filename` is deprecated.

### 6.2. Computing Windows from schedule_time

Entry point signature:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    ...
~~~

`schedule_time` is the invocation timestamp passed as a timezone-naive `datetime` in the server's local timezone and truncated to whole seconds. Do not blindly assume this naive value is UTC. Configure the server in UTC or convert from the actual server timezone before computing window boundaries.

The example below assumes the InfluxDB server is configured in UTC. The task runs every 5 minutes, allows 10 minutes of lateness, and replays an extra 10 minutes beyond the most recent period:

~~~python
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo
import time as clock

SERVER_TZ = ZoneInfo("UTC")  # Valid only when the server's local timezone is UTC.

def floor_5m(value):
    minute = (value.minute // 5) * 5
    return value.replace(minute=minute, second=0, microsecond=0)

def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    scheduled_utc = schedule_time.replace(
        tzinfo=SERVER_TZ
    ).astimezone(timezone.utc)

    # Stop at a closed boundary after waiting for allowed lateness.
    stop = floor_5m(scheduled_utc - timedelta(minutes=10))

    # 5m period + 10m extra replay.
    start = stop - timedelta(minutes=15)

    sql = """
    SELECT
        DATE_BIN(
            INTERVAL '5 minutes',
            time,
            '1970-01-01T00:00:00Z'::TIMESTAMP
        ) AS window_start,
        host,
        AVG(usage_user) AS mean_usage,
        COUNT(usage_user) AS sample_count
    FROM cpu_raw
    WHERE time >= CAST($start AS TIMESTAMP)
      AND time < CAST($stop AS TIMESTAMP)
    GROUP BY 1, host
    """

    rows = influxdb3_local.query(
        sql,
        {
            "start": start.isoformat(),
            "stop": stop.isoformat(),
        },
    )

    # Write append-only revisions; point timestamp is computation time.
    computed_at_ns = clock.time_ns()

    for index, row in enumerate(rows):
        line = LineBuilder("cpu_5m_revisions")
        line.tag("host", row["host"])
        line.int64_field("window_start_ns", int(row["window_start"]))
        line.float64_field("mean_usage", float(row["mean_usage"]))
        line.int64_field("sample_count", int(row["sample_count"]))
        line.time_ns(computed_at_ns + index)
        influxdb3_local.write(line)
~~~

In the Python API, `influxdb3_local.query()` returns a list of dictionaries; timestamps in query results are integer nanoseconds. `LineBuilder` is provided by the runtime and supports tags, fields, and timestamps. `influxdb3_local.write()` queues line protocol and flushes when the plugin exits normally.

The snippet is an illustrative pattern for a UTC server, a raw table with tag `host` and numeric field `usage_user`, and a dedicated revision table. When the server uses a different timezone, replace `SERVER_TZ` with the actual timezone; do not attach UTC to local datetimes if the server does not run in UTC.

### 6.3. Why Does InfluxDB 3 Use a Revision Table?

In InfluxDB 3 Core, two points with the same table, tag set, and timestamp merge into one identity, but if two writes specify different values for the same field key, InfluxDB does not guarantee which version wins. You cannot rely on "last write wins" as an aggregate correction strategy.

Therefore, the example above writes the point timestamp as `computed_at`, while `window_start_ns` is a field identifying which window the aggregate belongs to. Every run produces a new timestamp, preserving new revisions without attempting to overwrite old revisions.

To fetch the latest revision per host and window:

~~~sql
WITH ranked AS (
    SELECT
        host,
        window_start_ns,
        mean_usage,
        sample_count,
        ROW_NUMBER() OVER (
            PARTITION BY host, window_start_ns
            ORDER BY time DESC
        ) AS revision_rank
    FROM cpu_5m_revisions
)
SELECT
    host,
    window_start_ns,
    mean_usage,
    sample_count
FROM ranked
WHERE revision_rank = 1;
~~~

`time` in the revision table is computation time; `window_start_ns` is the time of the data window. Consumer queries must pick the latest revision per host/window pair. If dashboards must read a single point directly at the window timestamp, build a dedicated serving layer from verified latest-revision results.

A revision table grows in row count during replays. Set retention and clean up older revisions only after newer versions are verified; never delete revisions before verifying the new output.

A replay that returns no rows for a prior host/window does not automatically delete the previous revision: the latest query still picks the old revision because no newer revision exists to supersede it. If a group/window is genuinely invalidated, write a tombstone revision (e.g., field `is_tombstone=true` for that host and window key) and have consumers filter out tombstones, or rebuild the serving table via a controlled workflow. The same principle applies in 1.x/2.x: producing no new point does not delete an existing point.

Revision timestamps must be unique within the table/tag set. The pattern using `time.time_ns()` plus row index generates distinct timestamps per row within one invocation; if multiple process nodes can write concurrently, ensure uniqueness across all writers, not just inside one process. Adding a run ID tag separates identities but increases cardinality; weigh that cost before using it.

### 6.4. Retries and Concurrency in the Processing Engine

Triggers can configure error handling:
- `log`: logs the error and keeps the trigger active.
- `retry`: retries failed invocations; current Core documentation specifies exponential backoff up to 5 times, excluding permanent errors.
- `disable`: disables the trigger on error for operator inspection.

By default, triggers run synchronously (`run_async: false`), so the next invocation waits for the current one to finish. If async is enabled, multiple runs can execute concurrently up to the server's configured limit. With retries or concurrency, never assume a window is processed only once. Plugins must tolerate reprocessing the same time range multiple times.

## 7. Idempotency and Duplicate Points Across Generations

### 7.1. InfluxDB 1.x and 2.x: Matching Identity Merges Field Sets

In InfluxDB 1.x and OSS 2.x, a point is identified by measurement, tag set, and timestamp. When writing again with the same identity:
- New field keys are added to the field set.
- If a field key already exists, the new value replaces the old value.
- Field keys absent from the new write remain from the old point.

Example:

~~~text
# First run
cpu_5m,host=api-01 mean_usage=42.0,sample_count=30i 1700000000000000000

# Rerun with same measurement, tags, and timestamp
cpu_5m,host=api-01 mean_usage=47.0 1700000000000000000

# Point after write
cpu_5m,host=api-01 mean_usage=47.0,sample_count=30i 1700000000000000000
~~~

Thus, rerunning an aggregate with the same measurement/tags/timestamp and full field set is a valid update pattern in 1.x/2.x. However, this is not full point replacement: old fields dropped from the new query are not deleted automatically.

### 7.2. Conditions for Idempotent Reruns in 1.x/2.x

Repeated runs produce identical logical results if you keep constant:
1. Destination measurement.
2. Tag set of each series.
3. Bucket timestamp.
4. Field keys and data types.
5. Aggregate formula and input time range.

Do not add `run_id` or `execution_time` tags to normal output if the goal is updating the same bucket; every new tag value creates a new series and accumulates duplicate records across runs.

If a new query no longer produces a series or field that existed previously, duplicate-write semantics will not remove the stale data. For full replacement of a region, delete the exact target scope before rewriting or use staging/versioning and switch consumers after validation.

### 7.3. InfluxDB 3 Core: Do Not Rely on Overwrite

In InfluxDB 3 Core, duplicate points still merge by table, tag set, and timestamp. However, when writes assign different values to the same field key, which value persists is non-deterministic. A delay between two writes does not guarantee ordering.

Therefore:
- Do not reuse the same window timestamp to overwrite a changed aggregate.
- Do not add a `version` field expecting a new point; fields are not part of point identity.
- Do not add short sleeps between writes to force ordering.
- Use append-only revisions with distinct timestamps and query the latest revision, or design a pipeline/materialization with an explicitly supported replacement mechanism.

### 7.4. Comparison Table

| Behavior | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Point identity | Measurement + tag set + timestamp | Measurement + tag set + timestamp | Table + tag set + timestamp |
| Duplicate identity write | Merges field set | Merges field set | Merges field set |
| Same field key, different new value | New value wins | New value wins | No guarantee which value wins |
| Old field omitted on rewrite | Remains | Remains | Do not rely on overwrite to delete |
| Common replay strategy | Rewrite same point identity | Rewrite same point identity | Append-only revisions and select latest |

### 7.5. Keeping Field Types and Dimensions Stable

If one run writes `sample_count` as an integer and another writes the same field as a float or string, writes may fail or cause schema conflicts depending on the engine. Keep field types consistent across all runs.

Tags distinguishing series must also stay consistent. For example, if the first run groups by `host` and a later run groups by `host, region`, output identity changes and old points may linger. Treat dimension changes as schema/rollup migrations, not routine replays.

## 8. Controlled Replay, Retry, and Backfill

### 8.1. Retrying a Single Run Differs from Historical Backfill

| Task | Goal | Scope |
| --- | --- | --- |
| Scheduled replay | Capture late data in recent intervals | Bounded overlapping window |
| Retry invocation | Re-execute a failed job | Same schedule/window or parameters |
| Backfill | Recompute historical data on demand | Specified time range, tracked progress |
| Rebuild | Recreate an entire aggregate table/measurement | Large scope, staged and verified before cutover |

Do not use a per-minute task to backfill months of history. Backfills need finite batches, checkpoints, and resumability from the last completed slice.

### 8.2. Reusing the Exact Same Input Range on Retry

Each run should determine:
- Window start and stop.
- Window size and origin.
- Tag dimensions.
- Aggregate formula version.
- Execution start/finish times.
- Source point count and output point count.

If a retry recomputes relative to a new `now()` instead of preserving the original `start`/`stop`, the input range can differ from the failed run. Persist window parameters or deterministically reconstruct them from scheduled time.

### 8.3. Avoid Adding Previous Run Results Together

If the first run computes sum 100 and a replay computes sum 120 for the same window, the correct value is 120. Do not add `100 + 120`. If a business case genuinely requires incremental delta accumulation, explicitly design source checkpoints/offsets and guarantee each event is applied once; do not infer it from periodic execution.

### 8.4. Partial Failures and Batched Writes

A job may process many hosts or windows. If it writes partially and then errors:
- In 1.x/2.x, retrying with the same point identity updates previously written fields.
- In 3 Core, retries should emit a new revision; consumers pick the latest revision by window key.
- Log rows queried, rows written, and the time range processed.
- Do not mark an interval as final simply because the plugin started running.

If atomic batch publication is required, use staging/validation and switch consumers after the batch completes; do not assume multiple line protocol writes commit as an all-or-nothing transaction.

### 8.5. Time-Sliced Backfills

For example, to backfill 7 days of data, split into 1-hour batches:
- Batch 1: `[00:00, 01:00)`.
- Batch 2: `[01:00, 02:00)`.
- ...
- Final batch: `[23:00, 24:00)`.

After each batch:
1. Record completion status with `start`/`stop`.
2. Reconcile bucket count, sample count, and tag groups.
3. Proceed to the next batch only when results are valid.
4. On retry, rerun the exact `start`/`stop` of the failed batch.
5. After backfill completes, spot-check windows against raw data before publishing the aggregates.

## 9. Quality Verification and Job Monitoring

### 9.1. Monitoring Freshness and Task Lag

Metrics to monitor:
- Scheduled time vs. actual start time.
- Actual finish time and execution duration.
- Latest aggregated window stop.
- Gap between event-time watermark and latest finalized window.
- Source points per window.
- Written aggregate points.
- Replay/retry counts and corrected windows.
- Points arriving later than allowed lateness.

Do not monitor "task success" alone. A task can succeed while querying the wrong time range or empty input data.

### 9.2. Retaining sample_count and Aggregate Provenance

Whenever possible, store `sample_count` alongside mean/min/max/sum. A window with mean 42 over 30 samples differs from one with mean 42 over 1 sample. Sample count exposes missing ingest or anomalous aggregates.

Additional helpful metadata:
- `window_start`/`window_end`.
- `sample_count`.
- `late_sample_count`.
- `computed_at` or revision timestamp.
- `aggregation_version`.
- `source_watermark` or processed mark.

Do not put a per-run `run_id` into tags of a 1.x/2.x rollup table if the goal is overwriting the same point; it inflates series count. In 3 Core, revision timestamps can live in the point timestamp while `window_start` is a field for versioned queries.

### 9.3. Completeness and Sanity Checks

Checks to perform:
- Does output bucket count match expected windows?
- Is `sample_count` unusually low given the cadence?
- Do total count/sum match raw over a sample interval?
- Did any host/tag group vanish unexpectedly after replay?
- Are output timestamps shifted in origin or timezone?
- Did any window get processed twice into two series instead of updating?
- Are late points arriving beyond the replay horizon?

For counters, compute deltas/rates and handle resets properly. Do not sum raw cumulative counter values across samples as if they were new event counts.

### 9.4. Writing Actionable Logs

At minimum, logs should include task/trigger name, `start`/`stop`, rows read, rows written, duration, errors, and retry count. In the InfluxDB 3 Processing Engine, use `influxdb3_local.info()`, `warn()`, and `error()`; logs are stored in `system.processing_engine_logs`.

In InfluxDB 2.x, check task run logs for runs, statuses, and errors. In InfluxDB 1.x, use `SHOW CONTINUOUS QUERIES` to inventory CQs and monitor server operations.

## 10. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Aggregate missing points despite task success | Job ran before data arrived | Increase execution offset or replay horizon |
| Late point placed in a new bucket | Used arrival time instead of event time | Bucket by event timestamp |
| Point counted twice | Added old result to replay result | Recompute from source and write same identity in 1.x/2.x |
| Each run creates new series | Put run ID or processing time in tags | Keep tag set stable; use revision pattern in 3.x |
| Old field still appears after rerun | Duplicate write merges field sets, does not drop omitted fields | Scoped delete or staged rebuild when changing full schema |
| Flux Task runs late and queries shifted window | Confused task offset with `aggregateWindow` offset | Compute range from original schedule mark; align windows separately |
| CQ does not backfill past days | CQ only runs on real-time data | Run a manual `INTO` query with an explicit time range |
| InfluxDB 3 Core returns either aggregate revision | Non-deterministic duplicate overwrite | Use append-only revision timestamps and query latest |
| Task runs on schedule yet data still missing | Task schedule not guaranteed exact-second, or source ingest incomplete | Monitor run logs, watermark, and freshness |
| Backfill fails mid-way | No checkpoints or batches too large | Slice by time, persist `start`/`stop`, resume from failed batch |
| Long-term mean is wrong | Unweighted average of means | Store sum/count and compute weighted mean |
| A window has no output | No source points or selector/aggregate drops empty windows | Distinguish missing from zero; check `sample_count` and `createEmpty` |
| Two jobs modify the same window | Overlapping schedules or async concurrency | Serialize, lock scope, or use clearly ordered revisions |

## 11. Lab: Handling a Late-Reporting Sensor

### 11.1. Input Data

A sensor sends temperature every minute. The aggregation window is 5 minutes. Data has event times:

| Event Time | temp_c | Arrival Time |
| --- | ---: | --- |
| 09:00 | 20 | 09:00:02 |
| 09:01 | 21 | 09:01:01 |
| 09:02 | 22 | 09:02:02 |
| 09:03 | 23 | 09:03:03 |
| 09:04 | 24 | 09:12:00 |
| 09:05 | 25 | 09:05:01 |
| 09:06 | 26 | 09:06:02 |

Point `09:04` arrives 8 minutes late. If the job computes window `[09:00, 09:05)` before `09:12`, the first result uses only 4 samples:

\[
(20 + 21 + 22 + 23) / 4 = 21.5
\]

After point `09:04` arrives, the true result for the window is:

\[
(20 + 21 + 22 + 23 + 24) / 5 = 22
\]

### 11.2. Choosing the Policy

Assume:
- Window: 5 minutes.
- Schedule: every 5 minutes.
- Allowed lateness: 10 minutes.
- Execution offset: 10 minutes.
- Extra replay: 10 minutes.

The job must re-read at least 15 closed minutes per run. With the Flux Task/Processing Engine example having a 10-minute execution delay, if the callback fires at 09:20, `stop` aligns to 09:10 and replays 08:55 to 09:10; window `[09:00, 09:05)` is recomputed with all 5 samples. With a 1.x CQ, `RESAMPLE` generates the time range from `now` and `FOR`; the 09:15 run with `FOR 15m` also covers `[09:00, 09:15)`, including the window needing correction.

### 11.3. Cross-Version Mapping

- **InfluxDB 1.x:** configure CQ with `RESAMPLE EVERY 5m FOR 15m`; subsequent runs rewrite the point with the same timestamp/tag and update mean from 21.5 to 22.
- **InfluxDB 2.x:** configure Flux Task with `every: 5m`, `offset: 10m`; use `range` with `stop` at the original schedule mark and `start` shifted back by the replay horizon; `to()` rewrites the same output identity.
- **InfluxDB 3 Core:** scheduled plugin re-queries the window with SQL `DATE_BIN`; writes a new revision with a new computation timestamp and `window_start_ns` holding the window key; latest-revision query returns mean 22.

### 11.4. Verifying Results

- [ ] Window 09:00–09:05 has `sample_count = 5`.
- [ ] Mean after replay equals 22.
- [ ] Window 09:05–09:10 retains its own data and is not mismerged.
- [ ] Replay does not inflate total sample count to 9 or 10.
- [ ] `host`/`device` tags remain intact.
- [ ] Output timestamps align to the same origin and timezone.
- [ ] In InfluxDB 3, latest-revision query picks the version with the newest `computed_at`.
- [ ] Logs record `start`, `stop`, rows read/written, and verification outcomes.

## 12. Self-Check Exercises

### Exercise 1 — Event Time vs. Arrival Time

A point has event time 10:02 but reaches InfluxDB at 10:14. When aggregating in 5-minute windows, which window does it belong to?

**Answer:** `[10:00, 10:05)` because bucketing uses event time. Arrival time only shows the point arrived 12 minutes late.

### Exercise 2 — Choosing Replay Horizon

A task runs every 5 minutes, allowed lateness is 10 minutes, and margin is 5 minutes. What is the minimum replay horizon under the pragmatic rule?

**Answer:** 20 minutes (`F + L + M = 5 + 10 + 5`). Align `stop` to a closed window and compute relative to execution offset.

### Exercise 3 — Half-Open Windows

Does a point with timestamp exactly 10:05 belong to `[10:00, 10:05)` or `[10:05, 10:10)`?

**Answer:** `[10:05, 10:10)`, because `stop` of the preceding window is exclusive.

### Exercise 4 — CQ RESAMPLE

A CQ groups by 5 minutes, `EVERY 5m` and `FOR 15m`. How many 5-minute windows does each run re-read?

**Answer:** Three 5-minute windows within the `FOR 15m` span. Earlier windows are recomputed while inside the replay horizon.

### Exercise 5 — CQ Backfill

Why doesn't adding `WHERE time >= ...` to a CQ definition make the CQ backfill historical data?

**Answer:** CQs automatically generate real-time ranges at execution time and ignore user-declared time filters. Backfilling requires a manual `INTO` query with an explicit time range.

### Exercise 6 — Flux Task Offset

Task `every: 5m`, `offset: 10m`. Does `offset` in `option task` shift `aggregateWindow` boundaries by 10 minutes?

**Answer:** No. Task `offset` delays execution while preserving the time range anchored to the original schedule mark. To shift bucket boundaries, use `aggregateWindow(offset: ...)`, which is a separate concept.

### Exercise 7 — Duplicate Points in 1.x/2.x

The first run writes `mean_usage=42` and `sample_count=30`. A rerun only writes `mean_usage=47` with the same measurement, tag set, and timestamp. Which fields remain after the write?

**Answer:** `mean_usage` updates to 47; the old `sample_count` remains because duplicate writes merge field sets rather than deleting fields omitted from the new write.

### Exercise 8 — Duplicate Points in 3 Core

Two runs write the same table, tag set, and timestamp with `mean_usage` equal to 42 and 47 respectively. Can you be sure the final value is 47?

**Answer:** No. InfluxDB 3 Core does not guarantee winner order when overwriting duplicate points. Use append-only revisions with unique timestamps and query the latest revision.

### Exercise 9 — Retry After Partial Failure

A plugin writes partial aggregates, encounters an error, and is retried. Why can't you assume the retry only runs the missing portion?

**Answer:** A retry may re-invoke the exact same invocation and range. The design must be safe when reprocessing the entire range, using clear identities/revisions and validation.

### Exercise 10 — Multi-Tier Mean

One rollup has mean 10 over 100 samples, and another has mean 20 over 10 samples. Is the combined mean 15?

**Answer:** No. The weighted mean is `(10×100 + 20×10) / 110 ≈ 10.91`. Keep sum/count for accurate further aggregation.

### Exercise 11 — Empty Window

A task writes no point for window 10:00–10:05. Can you automatically conclude the temperature was 0?

**Answer:** No. There may have been no samples, the source may have stopped reporting, or the aggregate skipped an empty window. Use `sample_count`, freshness, and an explicit missing-data policy.

### Exercise 12 — Changing Tag Dimensions

Initially a rollup groups by `host`; later the query changes to group by `host` and `region`. Why might a rerun leave old points behind?

**Answer:** The new tag set creates a different series identity. Writing new points does not delete old series; a migration/rebuild or scoped delete is required.

## 13. Pre-Production Checklist for Scheduled Aggregation

- [ ] Determine whether point timestamps represent event time or ingest time.
- [ ] Measure late-arrival distribution by source and select allowed lateness.
- [ ] Choose an execution offset sufficient to wait for normal arrivals.
- [ ] Choose a replay horizon covering period, lateness, and margin.
- [ ] Use `[start, stop)` boundaries and consistent UTC timezone.
- [ ] Keep window size, origin, `timeSrc`, and tag dimensions stable.
- [ ] InfluxDB 1.x: verify CQ `RESAMPLE`, `FOR`, and destination RP.
- [ ] InfluxDB 2.x: verify task `every`/`offset`, `range`, and `aggregateWindow`.
- [ ] InfluxDB 3: verify Processing Engine, `schedule_time` timezone, and append-only revision strategy.
- [ ] Ensure the same input range can be safely rerun.
- [ ] Never add old aggregate results onto replay results.
- [ ] Monitor run logs, task lag, `sample_count`, and late-beyond-policy points.
- [ ] Maintain a separate backfill process with `start`/`stop` checkpoints.
- [ ] Test retries, partial failures, and overlapping runs before production.

## 14. Takeaways

- Bucket by event time, not arrival time, when tracking when events actually occurred.
- Execution offset waits for late data; replay horizon corrects already-computed windows.
- Use half-open windows `[start, stop)` with consistent timezone, origin, and representative timestamps across all runs.
- InfluxDB 1.x CQs use `RESAMPLE EVERY/FOR` to reprocess recent windows; basic CQs are not backfill tools.
- InfluxDB 2.x Flux Tasks use `every`/`cron` and `offset`; `aggregateWindow` offset only shifts bucket boundaries.
- InfluxDB 3 Core/Enterprise uses Processing Engine scheduled Python triggers; plugins compute ranges and handle lateness explicitly.
- Duplicate writes in 1.x/2.x update matching field keys while keeping omitted fields.
- InfluxDB 3 Core does not guarantee duplicate overwrite order; use append-only revisions and query latest.
- Retries and replays must be designed as intentional repeated processing, without assuming exactly-once execution.
- Backfills need finite ranges, batching, checkpoints, validation, and resumability after failure.

## Official References

1. [InfluxDB 1 OSS — InfluxQL Continuous Queries: basic syntax, RESAMPLE EVERY/FOR, scheduling and backfill](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)
2. [InfluxDB 1 OSS — Frequently asked questions: duplicate points and field-set merge](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/)
3. [InfluxDB OSS v2 — Task configuration options: every, cron and offset](https://docs.influxdata.com/influxdb/v2/process-data/task-options/)
4. [InfluxDB OSS v2 — Get started with tasks: offset, range, aggregateWindow and to](https://docs.influxdata.com/influxdb/v2/process-data/get-started/)
5. [Flux — aggregateWindow(): every, period, offset, timeSrc, timeDst and createEmpty](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/)
6. [Flux — range(): start inclusive and stop exclusive](https://docs.influxdata.com/flux/v0/stdlib/universe/range/)
7. [InfluxDB OSS v2 — Handle duplicate data points: field-set union and overwrite](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/)
8. [InfluxDB 3 Core — Line protocol: duplicate points and non-deterministic overwrite](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
9. [InfluxDB 3 Core — Processing Engine: scheduled triggers and plugin API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/)
10. [InfluxDB 3 Core — Processing Engine Python API: schedule_time, query, write and LineBuilder](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/)
11. [InfluxDB 3 Core — SQL aggregation: DATE_BIN and GROUP BY time](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/)
12. [InfluxDB 3 Core — SQL window functions: ROW_NUMBER and PARTITION BY](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/)

*Content compares InfluxDB OSS 1.x, OSS 2.x, 3 Core, and 3 Enterprise. Lateness/offset durations in examples are illustrative; measure source latency and test on the target release/edition before deployment. Article pending Content QA review STEP 6 NEW.*
