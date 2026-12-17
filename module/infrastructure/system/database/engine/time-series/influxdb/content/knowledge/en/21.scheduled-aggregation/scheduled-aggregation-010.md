# Comparing Write-Time Processing, Scheduled Processing, and Query-Time Aggregation

> **Chapter:** Scheduled Aggregation. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson compares three points at which aggregates can be produced: directly on the collection/write path, on a scheduled cadence, and when users submit queries. The focus is selecting the right mechanism based on latency, accuracy, late-data tolerance, storage cost, and flexibility—while distinguishing differently named mechanisms across InfluxDB 1.x, 2.x, and 3.x.

## 1. Objectives and Scope

A monitoring system might collect CPU every 10 seconds, while dashboards only need 5-minute averages; operational reports need daily rollups; incident engineers occasionally need to inspect raw 10-second points from the past 30 days. No single aggregation approach fits all three needs.

After this lesson, learners can:

1. Distinguish processing in the write pipeline, scheduled processing, and on-the-fly query-time aggregation.
2. Choose between a Telegraf processor and a Telegraf aggregator when processing before writing to InfluxDB.
3. Explain InfluxDB 1.x Continuous Queries (CQs), InfluxDB 2.x Flux Tasks, and InfluxDB 3 Processing Engine triggers.
4. Write examples aggregating the same dataset with each corresponding mechanism.
5. Evaluate impacts on latency, late-arriving data, backfill, storage cost, and query load.
6. Design rollups that can rerun safely without duplicate writes or skipped windows.
7. Distinguish mergeable aggregates like sum/count from aggregates that cannot be combined accurately via simple averaging like mean/percentile.
8. Retain raw and aggregated data under appropriate retention policies.

**Scope:** this lesson focuses on time-series data aggregation strategies rather than replacing deep-dive guides on schema design, retention, alerting, or dashboard layout. Examples use CPU metrics and short time windows for illustration. API names, syntax, and deployment capabilities should be verified against your running release.

## 2. Three Times to Create Aggregates

### 2.1. Write-Time Processing

Aggregates are produced as data flows through the collection pipeline or immediately after InfluxDB receives a write batch.

Two common approaches:

- **At the collector:** a Telegraf processor transforms individual metrics as they pass through; a Telegraf aggregator collects multiple metrics over a `period` window and emits aggregated metrics to outputs.
- **In InfluxDB 3:** the Processing Engine offers write triggers that read batches newly flushed to the WAL and invoke `process_writes()`, after which the plugin can compute or write derived metrics.

The advantage is low latency for results and potential reduction in stored data volume. The downside is that aggregation decisions sit on the ingest path; if raw metrics are dropped, discarded detail cannot be reconstructed from the rollup alone.

Note: an InfluxDB 3 write trigger is not a synchronous function running inside the client's write transaction. The trigger fires when a batch flushes to the WAL (defaulting to roughly one second), making it low-latency post-write processing rather than a guarantee of completion before the write API returns.

### 2.2. Scheduled Aggregation

A query or plugin runs on an interval or cron schedule, reads a defined data range, computes aggregates, and writes results to a destination measurement/table/bucket.

Examples:

- Every 5 minutes, compute min/max/mean CPU over the past 5 minutes.
- Every hour, compute total requests and error rate per service.
- Every day, generate an energy report or total event count.

The advantage is batching more data, being able to wait for late arrivals, and writing reusable results into a rollup store. The downside is that results are unavailable the instant raw points arrive; schedules, windows, retries, backfills, and updates when prior windows change must be managed.

### 2.3. Query-Time Aggregation

No aggregates are pre-stored. Queries read source data over a time range, group by tags and time windows, and compute `mean`, `sum`, `min`, `max`, percentiles, or other functions on demand.

Advantages:

- Always computed from the latest available source data.
- Easy to change time ranges, filters, grouping, and statistical functions.
- No rollup tables or schedules to maintain.

Disadvantages:

- Every query repeats the aggregation work.
- Wide historical queries or many concurrent users can consume heavy CPU, RAM, and I/O.
- Does not pre-produce a compact dataset for reporting or exchange with external systems.

### 2.4. General Flow Diagram

~~~mermaid
flowchart TD
    A[Raw metrics from sensors / Telegraf] --> B{Choose aggregation timing}
    B --> C[Write-time: processor / aggregator / write trigger]
    B --> D[Scheduled: CQ / Flux Task / scheduled plugin]
    B --> E[Query-time: GROUP BY / aggregateWindow / DATE_BIN]
    C --> F[(Data store)]
    D --> G[(Rollup store)]
    E --> H[Query results]
    F --> H
    G --> H
    F --> E
~~~

These three options are not mutually exclusive. One system can aggregate early to reduce ingest, aggregate on a schedule for long-term rollups, and still query raw data during investigations.

## 3. A Shared Example for Comparison

Suppose Telegraf collects `cpu_usage` every 10 seconds with tag `host` and field `usage_user`. Requirements:

- Real-time dashboard: display latest values and short-term averages.
- Operational dashboard: display mean/min/max over 5-minute windows.
- Reporting: retain hourly rollups for one year.
- Investigation: inspect 10-second data for 7 days.

A design can store data across multiple resolutions:

| Dataset | Resolution | Purpose | Illustrative Retention |
| --- | --- | --- | --- |
| `cpu_raw` | 10 seconds | Detailed investigation, incident correlation | 7 days |
| `cpu_5m` | 5 minutes | Dashboards and short-term analysis | 90 days |
| `cpu_1h` | 1 hour | Long-term reporting | 1 year |

These durations are examples only. Choose them based on audit requirements, recovery needs, storage cost, and backfill demands.

If you store only the mean of each 5-minute window and then average those means to build an hourly rollup, results can be skewed when sample counts differ across windows. Store `sum` and `count` as well so the hourly mean can be computed as:

\[
\operatorname{mean}_{1h} =
\frac{\sum \operatorname{sum}_{5m}}
{\sum \operatorname{count}_{5m}}
\]

Hourly `min` is the min of 5-minute mins; hourly `max` is the max of 5-minute maxes. Percentiles cannot be combined accurately from independently computed percentiles unless suitable histograms/sketches are stored or recomputed from source data.

## 4. Processing at the Collector: Telegraf Processors and Aggregators

### 4.1. Processors and Aggregators Solve Two Different Tasks

Telegraf places processors and aggregators between input plugins and output plugins:

- A **processor** acts on each metric as it passes through the pipeline—for example renaming measurements/fields, normalizing units, adding tags, filtering, or computing values depending only on the current metric.
- An **aggregator** collects multiple metrics over a `period` window and then emits new metrics such as count, min, max, mean, quantiles, or histograms.

Aggregators group by the combination of measurement, field, and tag set received by the plugin. If you want to merge series across tags, configure tag selection explicitly; do not accidentally collapse distinct hosts into one result.

### 4.2. Important Window Parameters

| Option | Meaning | What to Watch |
| --- | --- | --- |
| `period` | Aggregate window length | Metrics with timestamps outside the current window are dropped |
| `delay` | Wait before flushing window | Gives input plugins time to emit metrics for the same cycle |
| `grace` | Time window accepting late metrics | Only helps while late metrics still fit in the open window |
| `drop_original` | Whether to drop original metrics after aggregating | Defaults to `false`, so outputs receive both raw and aggregated data |
| `taginclude` | Restricts tags used for grouping | Can reduce group count and change aggregate meaning |

Telegraf aggregators default to `period = "30s"`, `delay = "100ms"`, `grace = "0s"`, and `drop_original = false`. Verify plugin and release behavior before relying on defaults.

### 4.3. Example: Computing 5-Minute CPU Min, Max, and Mean

~~~toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  totalcpu = true

[[aggregators.basicstats]]
  period = "5m"
  delay = "10s"
  grace = "30s"
  drop_original = false
  stats = ["min", "max", "mean"]
  namepass = ["cpu"]

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUX_TOKEN"
  database = "metrics"
~~~

In this example, Telegraf still sends raw CPU metrics because `drop_original = false`, while also emitting windowed statistical fields. Setting `drop_original = true` sends only aggregates to that output; 10-second points will not reach that destination.

### 4.4. Keeping Raw and Aggregates in Two Places

To give raw and rollups different retentions, keep `drop_original = false` and use metric filters on separate outputs:

- Raw output receives original metrics.
- Rollup output receives only metrics emitted by the aggregator.

Set `name_override` or a distinguishing tag on aggregates so filters do not mix data. Remember that emitted aggregates pass through processors a second time; non-idempotent custom processors could transform aggregates again. Telegraf supports filtering so aggregates bypass unwanted processors.

### 4.5. Limitations of Aggregating in Telegraf

- Aggregators only accept metrics whose timestamps fall within the current `period`; overly stale data will not retroactively fix already-flushed windows.
- If the agent stops or loses connectivity, windows can go missing; monitor buffers, logs, and agent health.
- `drop_original = true` is a lossy data-reduction decision; use it only once you confirm raw data is not needed for investigations or backfills.
- Telegraf running across many hosts computes aggregates per agent. For cluster-wide aggregates, combine rollups downstream with matching tags and proper weights.

## 5. InfluxDB 1.x: Continuous Queries (CQs)

### 5.1. What Is a CQ?

A Continuous Query is an InfluxQL statement automatically executed periodically by InfluxDB over real-time data, writing results to a destination measurement. A basic CQ requires:

- An aggregate or selector function in `SELECT`.
- An `INTO` clause to write results.
- `GROUP BY time(interval)` to define windows.

Example:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m" ON "metrics"
BEGIN
  SELECT
    mean("usage_user") AS "mean_usage_user",
    min("usage_user") AS "min_usage_user",
    max("usage_user") AS "max_usage_user"
  INTO "cpu_5m"
  FROM "cpu_raw"
  GROUP BY time(5m), "host"
END
~~~

The CQ runs on the same cadence as the `GROUP BY time()` interval. With `time(5m)`, it runs every 5 minutes and processes the just-ended interval. InfluxDB automatically determines the time range for a basic CQ; user-supplied time filters in a basic CQ's `WHERE` clause are ignored.

### 5.2. Downsampling to Another Retention Policy

In InfluxDB 1.x, rollups can be written to a long-term retention policy:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_1h" ON "metrics"
BEGIN
  SELECT
    sum("usage_user_sum") / sum("usage_user_count") AS "usage_user_mean"
  INTO "metrics"."one_year"."cpu_hourly"
  FROM "cpu_5m"
  GROUP BY time(1h), "host"
END
~~~

This example assumes measurement `cpu_5m` stores `usage_user_sum` and `usage_user_count` for each window. If only `usage_user_mean` is stored, do not average 5-minute means when window sample counts can vary.

### 5.3. RESAMPLE EVERY/FOR for Late-Arriving Data

Basic CQs compute the most recently completed real-time window. When data frequently arrives late, advanced syntax enables:

- `EVERY`: how often the CQ runs.
- `FOR`: length of data range the CQ re-reads on each run.

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m_late" ON "metrics"
RESAMPLE EVERY 5m FOR 15m
BEGIN
  SELECT mean("usage_user")
  INTO "cpu_5m"
  FROM "cpu_raw"
  GROUP BY time(5m), "host"
END
~~~

With `FOR 15m`, each run can recompute windows over the last 15 minutes. InfluxDB rewrites points with the same measurement/tag/timestamp using field-overwrite rules, allowing prior window results to update when new data arrives. Excessively long `FOR` intervals increase read volume; size them to actual maximum latency.

### 5.4. Backfills and Limitations

CQs focus on real-time data. To create rollups for older history, run a `SELECT ... INTO ... GROUP BY time()` backfill query with explicit time bounds.

Key points to remember:

- Basic CQs emit no result for windows with no data; `fill()` does not work in basic syntax.
- Advanced CQs with `FOR` can use `fill()` when at least one point exists in the `FOR` span; if zero points exist, no point is written.
- Default `INTO` queries can turn source tags into destination fields; use `GROUP BY *` when tags must be preserved.
- Use explicit destination measurement and retention policy names to avoid writing into the default policy by mistake.

## 6. InfluxDB 2.x: Flux Tasks

### 6.1. Tasks Are Scheduled Flux Scripts

InfluxDB OSS 2.x uses Tasks to execute Flux scripts automatically. A task includes:

- Source: bucket and time range.
- Processing: filters, aggregates, joins, or other Flux transformations.
- Destination: typically another bucket via `to()`.
- Schedule: `every` or `cron`; the two options are mutually exclusive.

### 6.2. Example: Hourly Downsampling into 5-Minute Windows

~~~flux
option task = {
    name: "cpu_5m_rollup",
    every: 1h,
    offset: 5m,
}

from(bucket: "metrics_raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
    |> to(bucket: "metrics_rollup")
~~~

The task runs on a 1-hour schedule; `offset: 5m` delays execution by 5 minutes to wait for late data while keeping the time range anchored to the scheduled time. The script reads one hour of data, aggregates into 5-minute windows, and writes to the destination bucket.

If the task only needs to run every 5 minutes, set `every: 5m`; if a fixed wall-clock schedule like 06:00 daily is needed, use `cron`. Tasks can experience run-queue delays; actual start time may lag behind scheduled time while the time range stays anchored to the schedule.

### 6.3. Avoiding Recomputing the Wrong Window

`range(start: -task.every)` is a simple pattern when each run processes the exact interval since the previous scheduled run. When tasks use `offset`, retries, `cron` schedules, or long runtimes, clearly verify:

- Whether start and stop follow scheduled time or wall-clock current time.
- Whether windows overlap to absorb late arrivals.
- Whether rewriting the same destination timestamp overwrites the prior point properly.
- Whether reruns after failure create duplicates or double-counting.

You can use an intentional overlap and write results with fixed bucket timestamps so reruns update the same point. Do not use arbitrary `now()` as the rollup timestamp, as every retry will emit a new point.

### 6.4. Monitoring Task Runs

Each run creates a run record and logs containing scheduled time, actual start time, status, and error messages. Use the UI, `influx task run list`, or `/api/v2/tasks/{taskID}/runs` to inspect runs. Under heavy load, tasks may queue; InfluxDB does not guarantee execution begins at the exact scheduled instant.

## 7. InfluxDB 3.x: Processing Engine Triggers

### 7.1. Processing Engine Supports Both Write and Scheduled Triggers

InfluxDB 3 Core and Enterprise include the Processing Engine to execute Python plugins on triggers:

| Trigger Type | Syntax | Plugin Function | Purpose |
| --- | --- | --- | --- |
| Write/WAL | `table:TABLE` or `all_tables` | `process_writes()` | Transform new batches, enrichment, derived metrics |
| Scheduled | `every:DURATION` or `cron:EXPRESSION` | `process_scheduled_call()` | Windowed aggregation, reporting, health checks |
| HTTP request | `request:PATH` | `process_request()` | On-demand runs or controlled backfills |

The Processing Engine requires a configured plugin directory. For manual binary/source installs, this typically requires `--plugin-dir`; Docker and DEB/RPM packages may preconfigure it.

### 7.2. Write Triggers Run After WAL Flush

Example trigger on a source table:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path cpu_write_processor.py \
  --trigger-spec "table:cpu_raw" \
  cpu_write_processor
~~~

The plugin receives batches via:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        table_name = table_batch["table_name"]
        rows = table_batch["rows"]
        # Validate or transform the rows in this WAL batch.
        # Write derived points to a separate destination table.
~~~

Write triggers execute when InfluxDB flushes data for the selected table to the WAL; WAL flush defaults to roughly once per second. They receive newly written rows grouped by table. Therefore:

- A batch can span multiple measurement timestamps and batch sizes vary with load.
- A single WAL flush is not an exact 1-second event-time window.
- If a 5-minute aggregate is needed, the plugin must determine time buckets explicitly or use a scheduled query over the window; never average a single flush batch and label it a 5-minute mean.
- Triggers are outside the synchronous write API transaction; a plugin failure does not mean source points failed to enter the WAL.

### 7.3. Scheduled Triggers in InfluxDB 3

Trigger running every 5 minutes:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path cpu_rollup.py \
  --trigger-spec "every:5m" \
  cpu_rollup_5m
~~~

Trigger using 6-field cron (second, minute, hour, day of month, month, day of week), e.g., running at 06:00 on weekdays:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path daily_report.py \
  --trigger-spec "cron:0 0 6 * * 1-5" \
  daily_cpu_report
~~~

Entry point function:

~~~python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    # Query a bounded source time range.
    # Aggregate by fixed time buckets and tag groups.
    # Write rollup rows with deterministic bucket timestamps.
    pass
~~~

`call_time` is passed to the plugin as a timezone-naive `datetime` in the server's local timezone truncated to seconds. When constructing UTC marks or SQL time ranges, perform timezone conversion explicitly; never assume this datetime is UTC by default.

### 7.4. Built-In Downsampler Plugin

InfluxData provides an official Downsampler plugin for InfluxDB 3 Core/Enterprise when the Processing Engine is enabled. The plugin supports scheduled batch processing and on-demand HTTP processing, with `avg`, `sum`, `min`, `max`, `median`, `count`, `stddev`, and additional calculations.

Example creating a scheduled rollup:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path "gh:influxdata/downsampler/downsampler.py" \
  --trigger-spec "every:1h" \
  --trigger-arguments "source_measurement=cpu_raw,target_measurement=cpu_hourly,interval=1h,window=6h,calculations=avg" \
  cpu_hourly_downsampler
~~~

Downsampler lets you select source, destination, rollup interval, and data window per run. Each rollup record can include `record_count`, `time_from`, and `time_to` showing how many points and what source timestamp range were aggregated.

### 7.5. Operating Triggers Safely Under Retries

- Triggers run sequentially per instance by default; async mode can be enabled to allow concurrent invocations. Enable async only when processing is independent across batches/windows.
- `error_behavior` can be `log`, `retry`, or `disable`; retries are bounded and do not provide an exactly-once guarantee.
- An invocation can rerun after a restart or retry. Write rollups with identical measurement, tag set, and bucket timestamp so reruns target the same point; avoid incrementing a target counter without deduplication keys.
- Use `table:cpu_raw` instead of `all_tables` when processing one source. Write to a separate destination table or exclude destination tables so the plugin does not trigger an infinite loop on its own writes.
- In Enterprise clusters, dedicated process nodes isolate plugin CPU/RAM from ingest/query nodes. Starting in Enterprise 3.12, process nodes can tail the WAL of multiple ingest nodes; newly added nodes start reading from the current position and do not automatically reprocess older WAL segments.

## 8. Query-Time Aggregation

### 8.1. InfluxDB 1.x: InfluxQL GROUP BY time()

~~~sql
SELECT
  mean("usage_user") AS "mean_usage_user",
  min("usage_user") AS "min_usage_user",
  max("usage_user") AS "max_usage_user"
FROM "cpu_raw"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T09:00:00Z'
GROUP BY time(5m), "host";
~~~

Each execution reads and recomputes the 5-minute windows across one hour. Results are returned only to the client; no rollup measurement is written without `INTO`.

### 8.2. InfluxDB 2.x: Flux aggregateWindow()

~~~flux
from(bucket: "metrics_raw")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
~~~

Flux computes the 5-minute windows for the current query. Without `to()`, results are not persisted to another bucket. `aggregateWindow()` fits interactive dashboards and ad-hoc analysis; if run repeatedly over large historical spans, consider Tasks or stored rollups.

### 8.3. InfluxDB 3.x: SQL DATE_BIN and Aggregates

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS _time,
  host,
  AVG(usage_user) AS mean_usage_user,
  MIN(usage_user) AS min_usage_user,
  MAX(usage_user) AS max_usage_user
FROM cpu_raw
WHERE
  time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time < TIMESTAMP '2026-12-07T09:00:00Z'
GROUP BY _time, host
ORDER BY _time, host;
~~~

`DATE_BIN` maps each row to the start of its 5-minute window; `AVG`, `MIN`, and `MAX` compute aggregates per group. If the alias is `time`, SQL applies special resolution rules where `GROUP BY time` may refer to the source column; use a distinct alias like `_time` or ordinal grouping `GROUP BY 1, host`.

### 8.4. Gaps and Gap Filling

Standard aggregate queries return only buckets containing data. In InfluxDB 3 SQL, `DATE_BIN_GAPFILL` generates rows for empty buckets; pair with `interpolate()` or `locf()` to fill null values according to the chosen model.

Example:

~~~sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '30 minutes', time) AS _time,
  room,
  INTERPOLATE(AVG(temp)) AS mean_temp
FROM home
WHERE
  time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time < TIMESTAMP '2026-12-07T10:00:00Z'
GROUP BY _time, room;
~~~

Gap filling only synthesizes rows representing buckets without data; `interpolate`/`locf` are fill assumptions, not actual measurements. Do not replace null with 0 unless 0 genuinely carries measurement meaning.

## 9. Comparison Table of the Three Strategies

| Criterion | Write-Time | Scheduled | Query-Time |
| --- | --- | --- | --- |
| When results appear | During collector processing or after WAL flush | On schedule | When the client runs a query |
| Latency | Low, depends on pipeline/flush | Partial period or longer under queue/backlog | No schedule wait, though query must finish |
| Ingest cost | Adds CPU work at collector/processor | Mostly decoupled from write path | Little or no extra write-time aggregation cost |
| Query cost | Low when reading rollups | Low when reading rollups | Can be high due to recomputing over raw data |
| Storage footprint | Can drop if raw is discarded; increases if both kept | Increases by storing rollups, enabling shorter raw retention | No stored aggregate overhead |
| Late-arriving data | Hard to amend emitted windows without state/replay | Can overlap and recompute windows | Automatically sees written data when queried |
| Backfill | Must replay or run separate pipeline | Can execute historical batches | Just adjust the time range and re-query |
| Filter/group flexibility | Lower, generally pre-committed | Moderate, governed by task/CQ/plugin logic | Highest, varies freely per query |
| Operations | Manage agents/pipelines and state | Manage schedules, retries, watermarks, and rollups | Manage query cost, concurrency, and time ranges |
| Best suited for | Normalization, filtering, near-real-time stats | Downsampling, reporting, reusable datasets | Interactive dashboards, investigations, ad-hoc analysis |

## 10. Window Correctness and Late-Arriving Data

### 10.1. Use Half-Open Windows

Define each bucket as `[start, end)`, inclusive of `start` and exclusive of `end`. For example, window 08:00–08:05 is:

~~~sql
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time < TIMESTAMP '2026-12-07T08:05:00Z'
~~~

A point at exactly 08:05 belongs to the next bucket. The half-open rule prevents boundary points from being double-counted across consecutive batches.

### 10.2. Distinguish Event Time and Processing Time

- **Event time:** timestamp when the measurement/event actually happened.
- **Ingestion time:** when the server or collector received the data.
- **Processing time:** when the task/plugin executes the aggregation.

Time-series rollups should group by event time. Using processing time dumps delayed points recovered after an outage into the current bucket instead of the historical bucket they belong to.

### 10.3. Late Data Requires a Watermark or Lookback

Suppose devices report 3 minutes late. If a task runs right at the top of every 5 minutes and reads only the just-ended bucket, some points can arrive after the bucket was already aggregated.

Options:

1. Wait before running: Telegraf `delay`, Flux Task `offset`, or scheduling later than window close.
2. Recompute a lookback span: CQ `RESAMPLE FOR`, or a scheduled plugin re-reading recent buckets.
3. Separate backfill: run fixed-time-range queries for affected historical intervals.
4. Accept dropping late data: appropriate only when timely delivery is guaranteed and business policy permits.

Longer lookbacks improve recovery of older buckets at the cost of extra I/O and repeated computation. Base the lookback on observed latency distributions rather than an arbitrary duration.

### 10.4. Write to the Same Bucket so Reruns Update Results

Rollups should use a fixed timestamp—typically the start of the bucket (or another consistent convention)—along with the same measurement and tag set for the same group. When a task recomputes a bucket, writing the same identity updates the prior result.

Do not use the current task execution timestamp for historical bucket outputs. Doing so creates a brand-new point on every retry and causes dashboards to double-count.

### 10.5. Idempotency and Retries

Idempotency means running the same processing multiple times yields the exact same destination state:

- Re-query the same time range and write the same bucket timestamp.
- Never add values onto a destination counter without deduplication keys.
- Avoid triggering external side effects (emails, webhooks, billing) without deduplication.
- When writing multiple buckets, write in batches and store watermarks/progress to retry unfinished portions.

Never assume CQs, Flux Tasks, or the Processing Engine provide exactly-once business semantics. Design target writes and retries to be safely repeatable.

## 11. Choosing Mergeable Aggregates

### 11.1. Easily Combined Statistics

| Rollup Stored per Bucket | Can Merge into Larger Bucket? | How to Merge |
| --- | --- | --- |
| `sum` | Yes | Sum child sums |
| `count` | Yes | Sum child counts |
| `min` | Yes | Take min of child mins |
| `max` | Yes | Take max of child maxes |
| `mean` | No if only mean is stored | Store `sum` and `count`, then divide total sum by total count |
| `variance`/`stddev` | No if only final result is stored | Store count, sum, and sum of squares or mergeable sufficient statistics |
| `percentile`/`median` | No from child percentiles | Store mergeable histogram/sketch or recompute from raw |
| `first`/`last` | Yes if both value and timestamp are stored | Select point with smallest/largest timestamp |

### 11.2. Example Showing Why Mean-of-Means Fails

Two child buckets have:

- Bucket A: 10 samples, mean = 20.
- Bucket B: 90 samples, mean = 40.

The mean of the two means is 30, whereas the true mean of all 100 samples is:

\[
\frac{20 \times 10 + 40 \times 90}{10+90}=38
\]

Therefore, 5-minute rollups should retain `sum` and `count` if accurate hourly/daily means are needed.

### 11.3. Counters and Gauges Do Not Share Aggregation Rules

- Gauges like temperature/CPU utilization typically use min, max, mean, percentiles, or time-weighted mean depending on the question.
- Cumulative counters like bytes/requests total typically require delta or rate with reset/rollover handling before aggregating.
- Event counts typically use sum/count; never take the mean of events per batch when the goal is total events per hour.
- ON/OFF states may require active-time ratio rather than averaging status report arrivals.

### 11.4. Do Not Default Missing Data to Zero

A bucket with zero points may mean a disconnect, zero events, or an idle sensor. Zero is valid only when business semantics define "no samples" as 0. Otherwise, keep null/absent rows and report coverage or missing-data status.

## 12. Raw Data, Rollups, and Retention

### 12.1. Keep Raw Data Long Enough

A common strategy:

1. Keep high-resolution raw data short-term for recent incident investigations.
2. Keep 1m/5m rollups longer for dashboards.
3. Keep 1h/1d rollups long-term for trend reporting.

Rollups do not replace backups. If the aggregate formula was wrong or tag grouping was incomplete, stored rollups cannot be regenerated once raw data has expired.

### 12.2. Choosing Retention by Business Value

Before expiring raw data, check:

- Whether legal/audit rules require granular data.
- Whether rare incidents or algorithm revisions require raw reprocessing.
- Whether rollups contain sufficient state to aggregate further.
- Whether backfills need raw access or only narrow corrections.
- Storage and query costs at each resolution.

InfluxDB 1.x often pairs CQs with retention policies to downsample into longer policies. InfluxDB 2.x typically writes Task output to a separate bucket with different retention. InfluxDB 3 can write to target tables/databases and enforce deployment retention policies.

### 12.3. Naming and Documenting Rollups Clearly

Dataset names should convey resolution and computation, e.g., `cpu_5m_stats`, `http_1h_counts`. Use clear field names such as `usage_user_mean`, `usage_user_min`, `request_count`, `error_count`. Document or store metadata for:

- Data source and grouping tags.
- Window size and origin/alignment.
- Aggregate functions and units.
- Late-data/lookback policy.
- Logic version.

This helps query authors interpret metrics correctly and avoid confusing rollups with raw data.

## 13. Selecting a Strategy by Requirement

| Requirement | Typical Best Fit | Rationale |
| --- | --- | --- |
| Normalize fields, add tags, convert units | Write-time processor | Only needs the current metric |
| Reduce raw volume at the edge before sending | Telegraf aggregator | Cuts network traffic and points sent |
| Produce derived metrics near write time in InfluxDB 3 | WAL/write trigger | Receives new batches right after WAL flush |
| Automated downsampling in InfluxDB 1.x | Continuous Query | CQs are built for periodic InfluxQL aggregation |
| Automated downsampling in InfluxDB 2.x | Flux Task | Scheduled script writing to destination buckets |
| Scheduled processing in InfluxDB 3 | Processing Engine scheduled trigger or Downsampler plugin | Runs SQL/plugins via `every`/`cron` |
| Interactive dashboards with constantly changing filters | Query-time aggregation | Avoids maintaining multiple rollups |
| Investigating newly arrived late data | Query-time or scheduled lookback | Recomputes directly from raw over the time range |
| Multi-year reporting on large datasets | Scheduled rollup + query over rollup | Cuts points read per query |

You do not need one strategy across the entire system. Use write-time for normalization and lightweight computations, scheduled for reusable rollups, and query-time for ad-hoc questions.

## 14. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Hourly mean disagrees with raw | Took unweighted mean of child means | Store `sum`/`count` or recompute from raw |
| Final bucket missing points | Task ran too close to the hour or basic CQ closed window | Increase `delay`/`offset`/`lookback` and recompute bucket |
| Rollup point count grows after retry | Target timestamp used run time instead of bucket time | Use fixed bucket timestamps and write idempotently |
| A host vanishes from rollup | Tag not preserved or group key omitted `host` | Check `GROUP BY`/Flux group key and destination tags |
| Cluster CPU aggregate too high/low | Telegraf aggregator computed per agent or wrong grouping tag | Merge rollups downstream by host/cluster properly |
| No rows for empty buckets | Default aggregates omit empty windows | Use intentional gapfill or preserve null |
| Tasks run late | Run queue or slow scripts | Check run history, shrink query range, avoid schedule pileups |
| Scheduled plugin does not run | Processing Engine disabled, wrong path, or plugin error | Check `plugin-dir`, trigger state, and `processing_engine_logs` |
| Write trigger loops infinitely | `all_tables` trigger reads destination table written by plugin | Use table-specific triggers or exclude destination table |
| Backfill doubles metrics | Job added onto rollup instead of replacing bucket | Identify bucket key and rerun as upsert/overwrite |
| Raw expired while rollup is wrong | Cannot regenerate from source | Retain raw longer and verify rollups before expiration |

## 15. Lab: Computing the Same Rollup Three Ways

### 15.1. Data and Goal

Assume CPU metrics arrive every 10 seconds with tag `host=api-01` and field `usage_user`. Goal: produce `mean`/`min`/`max` over 5-minute windows.

### 15.2. Method A — Telegraf Aggregator

1. Configure CPU input every 10 seconds.
2. Add `basicstats` aggregator with `period = "5m"` and `stats = ["min", "max", "mean"]`.
3. Keep `drop_original = false` to receive both raw and aggregates.
4. Confirm output contains both raw metrics and windowed statistical fields.
5. Flip `drop_original = true` in lab and observe raw data stops flowing through that output.

### 15.3. Method B — Scheduled Aggregation

Choose per version:

- InfluxDB 1.x: create a CQ with `GROUP BY time(5m)` writing `INTO` a rollup measurement.
- InfluxDB 2.x: create a Flux Task using `aggregateWindow(every: 5m)` and `to()` into a destination bucket.
- InfluxDB 3.x: create a scheduled Processing Engine trigger or use the official Downsampler plugin.

Run the task twice over the same interval and verify destination timestamps do not produce two separate buckets.

### 15.4. Method C — Query-Time

Run the corresponding InfluxQL, Flux, or SQL query over the same time range. Compare results against stored rollups; if they differ, check tag grouping, time boundaries, late data, and aggregate functions.

### 15.5. Completion Criteria

- Explain raw and aggregated outputs from Telegraf.
- Create one scheduled rollup on the target version.
- Run a query-time aggregate over the same time range.
- Identify latency and late-data handling.
- Rerun the job without doubling results.
- Explain why mean-of-means can fail.

## 16. Design and Operations Checklist

- [ ] Defined the questions to answer: real-time, periodic reporting, or interactive analysis.
- [ ] Selected the right aggregation timing and version-specific mechanism.
- [ ] Defined event time, timezone, origin, and `[start, end)` boundary rules.
- [ ] Determined window sizes and maximum tolerable data lateness.
- [ ] Selected appropriate `delay`/`offset`/lookback.
- [ ] Identified which aggregates need `sum`/`count` for accurate further merging.
- [ ] Preserved enough tags to group and identify series at the destination.
- [ ] Decided whether to retain raw data; never enable `drop_original=true` without evaluating data loss.
- [ ] Used fixed bucket timestamps for idempotent retries.
- [ ] Maintained a backfill procedure for historical data or failed windows.
- [ ] Monitored Telegraf agents, CQ/task runs, or Processing Engine logs.
- [ ] Reconciled raw and rollup before raw retention expires.
- [ ] Checked query cost, files/points scanned, and concurrency.
- [ ] Documented field semantics, units, resolution, and rollup source.

## 17. Self-Check Questions

1. **What is write-time aggregation?** Aggregating inside the collector/write pipeline or processing newly flushed WAL batches.
2. **How do Telegraf processors and aggregators differ?** Processors transform single metrics; aggregators combine multiple metrics over a time window.
3. **What does `drop_original=true` do?** Emits only aggregates and drops original metrics from that output.
4. **Which scheduled mechanism does InfluxDB 1.x use?** InfluxQL Continuous Queries.
5. **When does a basic CQ run?** At the same interval as `GROUP BY time()`, processing the just-ended real-time interval.
6. **What does `RESAMPLE EVERY/FOR` provide?** Runs more frequently or re-reads a longer span to catch late data.
7. **Which scheduled mechanism does InfluxDB 2.x use?** Flux Tasks with `every` or `cron`, optionally with `offset`.
8. **What does Flux Task `offset` do?** Delays execution time while keeping the time range anchored to the schedule.
9. **Which write and scheduled mechanisms does InfluxDB 3 offer?** Processing Engine write/WAL triggers and scheduled triggers.
10. **Do InfluxDB 3 write triggers run synchronously before the write API returns?** No; they run when batches flush to the WAL, defaulting to roughly one second.
11. **Does query-time aggregation persist results?** No, unless the query is paired with a write mechanism like `INTO`/`to` or plugin writes.
12. **Why can mean-of-means be wrong?** Child buckets have unequal sample counts; they must be weighted by `count`.
13. **Why are fixed bucket timestamps needed?** So retries rewrite the same point rather than creating new points.
14. **When is gapfill used?** When rows are needed for intervals without data; filled values must have business meaning.
15. **Should raw data be dropped immediately after creating rollups?** Only when you confirm there is no remaining need for investigations, audits, or backfills from granular data.

## 18. Official References

- [Telegraf — Transform data with aggregator and processor plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/aggregator_processor/): processor/aggregator pipeline, `basicstats`, `quantile`, `histogram`, `drop_original`, and pre-write downsampling.
- [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/): `period`, `delay`, `grace`, and `drop_original`.
- [InfluxDB 1 OSS — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/): basic/advanced CQs, `RESAMPLE EVERY/FOR`, backfills, and downsampling.
- [InfluxDB 1 OSS — Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/): pairing CQs with retention policies.
- [InfluxDB OSS 2 — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/): Flux Tasks, `range`, `aggregateWindow`, `offset`, and `to()`.
- [InfluxDB OSS 2 — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/): `every`, `cron`, and `offset`.
- [InfluxDB OSS 2 — Task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/): run queue, `scheduledFor`, `startedAt`, and logs.
- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/): write, scheduled, and HTTP triggers; plugin examples.
- [InfluxDB 3 Core — Processing engine Python API](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/): `process_writes`, `process_scheduled_call`, `TableBatch`, and `LineBuilder`.
- [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/): deploying the Processing Engine on cluster process nodes.
- [InfluxDB 3 Core — Downsampler plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/): scheduled and on-demand downsampling.
- [InfluxDB 3 Core — SQL DATE_BIN and DATE_BIN_GAPFILL](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): time bucketing and gap filling.

**Key Takeaways:** write-time processing optimizes latency and cuts data early; scheduled processing creates reusable rollups and supports lookback/backfills; query-time is the most flexible yet recomputes over source data. Choose according to business requirements, preserve event time and bucket boundaries, store sufficient state to merge aggregates, and design safely repeatable jobs before shortening raw retention.
