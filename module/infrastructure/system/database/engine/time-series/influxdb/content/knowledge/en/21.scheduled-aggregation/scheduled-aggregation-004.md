# Reading Source Data, aggregateWindow(), and Writing with to()

> **Chapter:** Scheduled Aggregation  
> **Scope:** Building an InfluxDB task on InfluxDB OSS 2.x or InfluxDB Cloud (TSM): reading source data with Flux, bounding the time range, filtering series, aggregating across windows with `aggregateWindow()`, and writing results to a destination bucket with `to()`. This lesson also explains schedules, late-arriving data, output schemas, and verifying individual runs.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish a task's execution schedule from the aggregation window length.
2. Create a Flux task with a name, an appropriate `every` or `cron` schedule, and `offset`.
3. Use `from()`, `range()`, and `filter()` to read the right source and time interval.
4. Use `aggregateWindow()` to downsample data by minute, hour, or day.
5. Control the group key, tags, field, and output timestamp after aggregation.
6. Use `to()` to write results following the InfluxDB 2.x schema into a destination bucket.
7. Handle late-arriving data, delayed task runs, failed tasks, and catch-up runs.
8. Design output that is safe to repeat when a task retries or reprocesses a time interval.
9. Monitor run history, logs, and status of individual task runs.
10. Distinguish InfluxDB 2.x Flux tasks from InfluxDB 1.x Continuous Queries and InfluxDB 3 Processing Engine.

## 2. Overview of the Scheduled Aggregation Flow

An InfluxDB task is a Flux script scheduled by the InfluxDB task engine. The script reads a data stream, transforms the stream, and writes results back to InfluxDB or performs another action.

A downsampling task typically has four parts:

1. **Task options:** task name, schedule, and execution delay.
2. **Data source:** source bucket and time range to read.
3. **Transformation:** filter measurement/field/tags and aggregate across time windows.
4. **Destination:** bucket/measurement receiving aggregated data.

~~~mermaid
flowchart LR
    A["Task scheduler"] --> B["from(source bucket)"]
    B --> C["range + filter"]
    C --> D["aggregateWindow"]
    D --> E["to(destination bucket)"]
    E --> F["Task run logs"]
~~~

Example: a sensor writes temperature every second into a raw bucket. A task runs every hour, reads exactly one hour of data, and writes 5-minute window averages into a rollup bucket. One source hour produces at most 12 aggregated points per series with data.

## 3. Product and Version Scope

The Flux task, `aggregateWindow()`, and `to()` examples in this lesson apply to **InfluxDB OSS 2.x and InfluxDB Cloud (TSM)**, where the task engine schedules Flux scripts and `to()` writes to buckets under the InfluxDB 2.x organization/bucket model.

| Generation | Scheduled Processing Mechanism | Writing Results |
|---|---|---|
| InfluxDB 1.x | Continuous Queries (CQ) for scheduled aggregation; Flux queries in some versions do not imply the v2 task scheduler | InfluxQL `INTO` or version-appropriate tools/applications |
| InfluxDB OSS 2.x | InfluxDB Tasks running Flux scripts via `every`/`cron` | Flux `to()` writing to InfluxDB 2.x buckets |
| InfluxDB Cloud (TSM) | Tasks running Flux scripts via `every`/`cron` | Flux `to()` writing to Cloud buckets |
| InfluxDB 3 Core/Enterprise | Processing Engine running Python plugins via write, scheduled, HTTP, or supported triggers | Plugins use appropriate APIs/clients to write data; do not use v2 Flux task scripts |

Flux documentation states that `to()` writes to InfluxDB Cloud or 2.x buckets. InfluxDB 3 has an embedded Python Processing Engine and its own scheduled triggers. Do not copy `option task` + `aggregateWindow()` + `to()` syntax directly to InfluxDB 3 and assume it is the v3 scheduler mechanism.

The examples below use InfluxDB 2.x Flux. Check your server version and bundled Flux version before using newer functions or syntax that may not exist in the running release.

## 4. Task Schedule: every, cron, and offset

### 4.1. Declaring Task Options

A task requires a name and at least one of two scheduling methods:

- `every`: duration interval between runs.
- `cron`: cron expression specifying run times in system time.

`every` and `cron` are mutually exclusive; use only one of the two. `offset` is optional and delays execution.

~~~flux
option task = {
    name: "factory-temperature-5m",
    every: 1h,
    offset: 5m,
}
~~~

The task named `factory-temperature-5m` is scheduled every hour and starts running 5 minutes late to wait for late-arriving data. The task name should describe the source or target and cadence so operators can easily locate it.

### 4.2. every Is the Execution Schedule, Not Aggregate Resolution

These two parameters have different meanings:

| Parameter | Example | Meaning |
|---|---|---|
| `task.every` | `1h` | The task is scheduled to run every hour |
| `aggregateWindow(every:)` | `5m` | On each run, data is split into 5-minute windows |

With an hourly task and a 5-minute `aggregateWindow`, one hour of data produces at most 12 windows per series. If you change `task.every` to 10 minutes while keeping `aggregateWindow` at 5 minutes, the task runs more frequently and each run reads only 10 minutes if the script uses `range(start: -task.every)`.

Do not set `task.every` equal to `aggregateWindow.every` out of habit; choose them independently based on acceptable latency, execution cost, and the resolution consumers need.

### 4.3. Aligning the every Schedule

`every` is a duration. The first execution time depends on when the task is saved and how InfluxDB aligns schedules. For example, a task saved at 14:30 with `every: 1h` may run for the first time at 15:00 and every hour thereafter.

If a fixed wall-clock schedule is needed, `cron` can express it more clearly:

~~~flux
option task = {
    name: "factory-daily-rollup",
    cron: "5 0 * * *",
}
~~~

This 5-field cron example runs at 00:05 in system time. InfluxDB 2.x Flux task cron is not the 6-field cron syntax used by InfluxDB 3 Processing Engine.

### 4.4. offset Delays the Task to Wait for Late Data

`offset` delays execution while keeping the task's time range unchanged. Example:

~~~flux
option task = {
    name: "hourly-late-data-safe",
    every: 1h,
    offset: 5m,
}
~~~

The task is scheduled hourly but starts 5 minutes past the hour. If the script uses `range(start: -task.every)`, the query range remains the original scheduled hour. `offset` does not turn it into a new window shifted by 5 minutes.

Choose `offset` based on actual ingest latency:

- If devices usually deliver within 2 minutes, a 5-minute offset may be sufficient.
- If a gateway can lose connectivity for 20 minutes and flush later, a 5-minute offset will not catch all late points.
- If data can arrive hours or days late, you need a dedicated replay/lookback or catch-up strategy.

`offset` does not guarantee all data has arrived; it simply delays execution by the configured duration.

### 4.5. The Task Scheduler Does Not Guarantee Exact-Second Execution

InfluxDB may queue task runs when the system is busy. `scheduledFor` and `startedAt` can differ. Task run history/logs help distinguish:

- Scheduled execution time.
- Actual start time.
- Finish time.
- Exit status and error logs.

Do not use task schedules as real-time hard deadlines. If downstream systems require tight SLAs, monitor latency and configure appropriate alerting/replay mechanisms.

## 5. Reading Source Data with from()

`from()` selects the source bucket:

~~~flux
from(bucket: "factory-raw")
~~~

The source bucket typically holds detailed data written by Telegraf, applications, or gateways. Before writing a task, confirm:

- The bucket belongs to the right organization.
- The measurement to read.
- The field to aggregate.
- Tags used to group results.
- Source bucket retention is long enough for the task to read and process data before expiration.

Do not use a rollup bucket as the source for a raw-to-rollup task when the goal is aggregating from raw data; doing so can cause repeated aggregation or loss of resolution.

## 6. Bounding the Data Range with range()

### 6.1. Using task.every to Read Exactly One Schedule Interval

Basic pattern from the InfluxDB documentation:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -task.every)
~~~

`task.every` is the duration declared in task options. With `every: 1h`, `range(start: -task.every)` corresponds to the last one hour relative to the task's scheduled time. This keeps the script reusable if the run cadence changes.

`range()` adds `_start` and `_stop` to the data; `aggregateWindow()` requires these two columns to determine time window boundaries. Therefore, do not omit `range()` before `aggregateWindow()`.

### 6.2. start Inclusive, stop Exclusive

`range(start:, stop:)` retrieves data from `start` (inclusive) to `stop` (exclusive). Adjacent tasks reading consecutive intervals avoid double-counting boundary points when using the same convention and properly aligned windows.

When an absolute range is needed:

~~~flux
from(bucket: "factory-raw")
    |> range(
        start: 2026-12-01T10:00:00Z,
        stop: 2026-12-01T11:00:00Z,
    )
~~~

Absolute ranges are useful for backfills, inspecting a specific run, or reproducing results.

### 6.3. Tasks Using cron Do Not Have task.every

`task.every` only exists when the task declares `every`. If the task declares `cron`, do not write `range(start: -task.every)` because there is no `every` duration to reference. Use an appropriate fixed time range, or use `tasks.lastSuccess()` to anchor processing to the previous successful run.

## 7. Filtering Data Before Aggregation

Place `filter()` immediately after `range()` so only required data enters subsequent steps:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
~~~

The example above selects only field `temperature_c` from measurement `factory_sensor` at site `hcm`. Without filtering `_field`, each field becomes its own table/series and an aggregate like `mean` could run over incompatible data types.

Filtering by tags such as `site`, `device`, or `host` scopes the series. Choose only the tags needed in the output; avoid carrying very high-cardinality tags into results if consumers do not need to differentiate along that dimension.

If you need to aggregate all devices per site, keep `site` in the group key while deliberately removing `device` from the group key before aggregating. Do not drop tags from the group key if per-device results are needed.

## 8. aggregateWindow(): Aggregating Across Time Windows

`aggregateWindow()` downsamples data by partitioning the time range into windows and applying an aggregate or selector to each window.

Example:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(every: 5m, fn: mean)
~~~

With `every: 5m`, each series gets one mean result per 5-minute window that has data, subject to `createEmpty` and the chosen function.

### 8.1. every and period

- `every`: duration between the start times of windows.
- `period`: duration of each window; defaults to `every`.

When `period` equals `every`, windows are contiguous. If `period` is larger than `every`, windows overlap. If `period` is smaller than `every`, gaps exist outside any window.

Examples:

| every | period | Result |
|---|---|---|
| 5m | default 5m | Contiguous, non-overlapping windows |
| 5m | 10m | Each window is 10 minutes long, starting every 5 minutes; 5m overlap |
| 10m | 5m | 5-minute windows spaced 10 minutes apart; 5m gaps |

Standard scheduled downsampling uses the default `period` equal to `every` so each source point belongs to a single window, avoiding duplicate computation.

### 8.2. aggregateWindow's offset Differs from Task offset

Both offsets share the same name but have different effects:

| Offset | Effect |
|---|---|
| `option task.offset` | Delays when the task starts running to wait for data arrival |
| `aggregateWindow(offset:)` | Shifts the boundaries of time windows to align with business marks |

For example, task `offset: 5m` waits for late devices; `aggregateWindow(offset: -1m)` aligns window boundaries to a business schedule. Do not change window `offset` just to delay task execution.

### 8.3. Choosing fn: Aggregate or Selector

Common aggregates:

| Function | Meaning |
|---|---|
| `mean` | Average |
| `sum` | Sum |
| `min` / `max` | Minimum/maximum value |
| `count` | Point count |
| `median` | Median |

Common selectors:

| Function | Meaning |
|---|---|
| `first` | Chronologically first point in the window |
| `last` | Chronologically last point in the window |
| `max` / `min` | Selects the record containing the maximum/minimum value |

Choose the function based on the business question. Average temperature fits `mean`; a device's final state usually fits `last`; event totals fit `count`. Do not use `mean` on string or boolean state fields.

### 8.4. createEmpty and Missing Data

`createEmpty` defaults to `true`. When enabled:

- Aggregate functions can return empty tables for windows with no data.
- Selector functions are designed to drop empty tables.

In downsampling tasks where only windows that actually have data should be written, set `createEmpty: false`:

~~~flux
|> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false,
)
~~~

An empty window does not mean the value is 0. If a sensor stops sending data for 5 minutes, do not automatically write `mean=0` unless the business explicitly defines missing data as zero. Writing 0 can turn a sensor disconnect into a valid-looking reading.

### 8.5. timeSrc and timeDst: Result Timestamps

`aggregateWindow()` drops the old `_time` from the output and creates a timestamp for the aggregated value:

- `timeSrc`: column used as the timestamp source; defaults to `_stop`.
- `timeDst`: column receiving the timestamp; defaults to `_time`.

For window 10:00–10:05, by default `_time` of the aggregate is 10:05. If dashboards expect values timestamped at the start of the window, use `timeSrc: "_start"`.

~~~flux
|> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false,
    timeSrc: "_start",
    timeDst: "_time",
)
~~~

Pick one timestamp convention and keep it consistent within the rollup bucket. Switching from `_stop` to `_start` across task versions can cause aggregated points to appear at shifted timestamps.

### 8.6. Group Key and Remaining Columns

`aggregateWindow()` preserves columns in the group key and the aggregated column; other columns are dropped from output. `_time` is normally not in the group key because it must be replaced by the window timestamp.

Tags such as `site` and `device` are typically dimensions to keep for per-device results. If `group()` was used earlier, inspect which columns remain in the group key. Dropping `device` from the group key merges devices; keeping `device` produces separate results per device.

Do not put `_time` in the group key before calling `aggregateWindow()`. Flux documentation specifies that `aggregateWindow()` is designed for when `timeColumn` (default `_time`) is not in the group key; if it is in the group key, results are typically unhelpful.

### 8.7. Weekly and Calendar Windows

Flux supports calendar durations like `1mo` and `1y`. When using `every: 1w`, weeks default to starting on Thursday because Unix epoch `1970-01-01` was a Thursday. If you need weeks starting Monday in UTC, use `offset: -3d`:

~~~flux
|> aggregateWindow(
    every: 1w,
    offset: -3d,
    fn: mean,
    createEmpty: false,
)
~~~

For local calendar day/month windows, configure an appropriate location/timezone. A DST transition day can be 23 or 25 hours long; do not assume every calendar day is always exactly 24 hours.

## 9. Writing Results with to()

`to()` writes a Flux stream to an InfluxDB Cloud or InfluxDB 2.x bucket. It requires no separate package import.

### 9.1. Minimum Structure

Each record passed to `to()` must have at least:

| Column | Meaning |
|---|---|
| `_time` | Timestamp of the aggregate |
| `_measurement` | Destination measurement |
| `_field` | Field name |
| `_value` | Field value |

Other columns are written as tags according to `to()` rules. By default, string-typed columns become tag columns (except value columns and columns handled by `fieldFn`). You can specify `tagColumns` to define the tag set explicitly.

Example:

~~~flux
|> to(
    bucket: "factory-rollup",
    org: "plant",
    tagColumns: ["site", "device"],
)
~~~

In this example, `site` and `device` are written as tags. `_measurement`, `_field`, `_time`, and `_value` serve as the standard point structure.

### 9.2. Why Control tagColumns?

If left to defaults, any eligible string column can become a tag. Descriptive columns like `firmware_version`, `status_text`, or `message` can accidentally create many series if they take many distinct values.

Decide explicitly:

- Tag: dimensions used for filtering/grouping such as `site`, `device`, `host`, `region`.
- Field: measured values or states for analysis such as `mean_temperature`, `count`, `status_code`.
- Measurement: data grouping such as `factory_sensor`.
- Timestamp: representative instant of the aggregation window.

Do not turn execution timestamps, run IDs, or per-run varying values into tags just to distinguish runs. Doing so inflates cardinality and prevents identical windows from writing to the same series.

### 9.3. bucket, bucketID, org, orgID, and host

`to()` supports:

- `bucket` or `bucketID`: pick one, do not pass both.
- `org` or `orgID`: pick one.
- `host`: URL of the destination InfluxDB instance.
- `token`: API token when writing to a remote host or another organization.
- `timeColumn` and `measurementColumn`: rename time/measurement columns if input schema differs from standard.
- `fieldFn`: map records into field key/value pairs when input structure is not `_field`/`_value`.
- `tagColumns`: explicitly specify columns to write as tags.

When a task writes to a bucket in the same instance and organization, usually only `bucket` is needed; `org` may be specified explicitly for readability. When writing to a remote instance, appropriate `host` and `token` are required. Do not hard-code secret tokens in shared or exported scripts.

### 9.4. Rows with Null _time Are Dropped

`to()` skips rows with null `_time` and does not write them. If the number of written points is lower than expected windows:

- Check `_time` output after `aggregateWindow()`.
- Check `timeSrc`/`timeDst`.
- Check whether custom functions emit null timestamps.
- Check `createEmpty` and selector semantics.

Do not assume `to()` will synthesize a timestamp if `_time` is missing from the input.

## 10. Complete Task: 5-Minute Temperature Average

Assume:

- Source bucket: `factory-raw`.
- Measurement: `factory_sensor`.
- Field: `temperature_c`.
- Tags: `site` and `device`.
- Destination bucket: `factory-rollup`.
- Task runs hourly, waiting 5 minutes for late data.
- Each task run reads one hour and produces mean results for every 5-minute window.

~~~flux
option task = {
    name: "factory-temperature-5m",
    every: 1h,
    offset: 5m,
}

from(bucket: "factory-raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_stop",
        timeDst: "_time",
    )
    |> to(
        bucket: "factory-rollup",
        org: "plant",
        tagColumns: ["site", "device"],
    )
~~~

### 10.1. What Does the Task Do on Each Run?

1. The task scheduler selects an hourly run and delays execution by 5 minutes.
2. `range(start: -task.every)` reads the scheduled one-hour range.
3. `filter()` keeps only measurement `factory_sensor` and field `temperature_c`.
4. `aggregateWindow()` splits data into 5-minute windows and computes `mean`.
5. `timeSrc: "_stop"` attaches the result timestamp to the end of each window.
6. `to()` writes measurement/field/time/value along with tags `site`/`device` to `factory-rollup`.

If a series has data throughout the hour, up to 12 windows are expected. Actual output may be fewer when gaps or missing points exist; `createEmpty: false` does not generate synthetic records for empty windows.

### 10.2. Verifying Output Data

After the task succeeds, query the destination bucket:

~~~flux
from(bucket: "factory-rollup")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> filter(fn: (r) => r.site == "hcm")
    |> sort(columns: ["_time"])
~~~

Verify:

- Does `_time` sit at the end of each window as intended?
- Are `site`/`device` still tags?
- Is `_field` still `temperature_c`?
- Are `_value` units and data types correct?
- Did the destination bucket receive the expected number of windows?

### 10.3. Writing to a Separate Measurement

The destination bucket already separates rollup data from raw data. If you also want a distinct measurement name, change `_measurement` before `to()` using an appropriate Flux transformation such as `set()` on key `_measurement`. Keep the required field key and tags intact, then inspect the actual output schema.

## 11. Safe Re-Execution, Retries, and Late Data

### 11.1. Why Might a Task Reprocess the Same Window?

A task may rerun because:

- A previous run failed and was retried.
- An operator requested a rerun of a range.
- The task was designed with overlap to capture late-arriving data.
- The task experienced an outage and needed catch-up processing.

A downsampling task should produce output with a stable identity. In InfluxDB 2.x, a point is identified by measurement, tag set, and timestamp. If the task writes again with the same measurement/tag set/timestamp, matching field keys receive the new value; old and new field sets are merged.

This allows recomputing the aggregate for the same window without necessarily creating duplicate points, provided the output identity remains stable:

- Same measurement.
- Same tags.
- Same window timestamp.
- Same field keys.

Do not include task execution time or run ID in the aggregate point's tag set if you want retries to update the existing point. Adding run ID as a tag creates a separate series/point on every run.

### 11.2. Reprocessing Can Update Aggregates When Data Arrives Late

For example, window 10:00–10:05 initially had 4 readings with mean 28.5. Later, a gateway flushes a fifth reading, making the true mean 28.8.

If the task reruns the same window and writes the same measurement, tags, timestamp, and field key, InfluxDB 2.x updates the matching field value. This is one way to implement rollup corrections.

However, rewriting a point does not automatically delete old fields omitted from the new write, because duplicate points merge field sets. Keep the output schema stable and avoid varying the field set across runs.

### 11.3. offset Only Handles Bounded Latency

If maximum latency is usually 3 minutes, a 5-minute offset helps the task wait for ingest to finish before aggregating. If some gateways can stay offline for 2 hours and flush later, a 5-minute offset cannot guarantee older windows get recomputed.

Strategies:

- Increase `offset` when ingest latency is stable and measurable.
- Use overlap/lookback to reprocess a recent interval.
- Use `tasks.lastSuccess()` to obtain the last successful run timestamp and catch up after task errors/outages.
- Maintain a separate backfill procedure for data arriving outside the lookback window.

### 11.4. Catching Up with tasks.lastSuccess()

Flux provides the `tasks` package to retrieve the timestamp of the task's last successful run. Example:

~~~flux
import "influxdata/influxdb/tasks"

option task = {
    name: "factory-temperature-catch-up",
    every: 10m,
    offset: 2m,
}

from(bucket: "factory-raw")
    |> range(start: tasks.lastSuccess(orTime: -task.every))
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
    )
    |> to(
        bucket: "factory-rollup",
        org: "plant",
        tagColumns: ["site", "device"],
    )
~~~

`tasks.lastSuccess(orTime:)` returns the timestamp of the last successful run; if the task has never succeeded, it falls back to `orTime`. The example above falls back to `-task.every` on the first run.

Flux documentation marks this function as available from Flux 0.84.0+. It helps avoid skipping ranges after a failed run, but verify the server's Flux version and observe the actual range after deployment. If a task was stopped for a long time, the range since last success can be very wide; split backfills into bounded chunks to avoid oversized queries.

### 11.5. Avoiding Gaps When Tasks Use cron

Tasks using `cron` do not have `task.every`. You can use a fixed duration or `tasks.lastSuccess()` with an explicit `orTime` duration, for example:

~~~flux
import "influxdata/influxdb/tasks"

from(bucket: "factory-raw")
    |> range(start: tasks.lastSuccess(orTime: -1d))
~~~

Clearly define whether cron runs daily, hourly, or on a business schedule. Do not use `-task.every` when the task only declares `cron`.

## 12. Source and Destination Bucket Retention

Downsampling typically aims to keep raw data shorter and rollup data longer:

| Bucket | Contents | Example Retention |
|---|---|---:|
| `factory-raw` | Original per-second readings | 7 days |
| `factory-rollup` | 5-minute means | 1 year |

The source bucket must retain data long enough for the task to run, retry, and handle latency before retention drops old data. If raw retention is 7 days, do not design a task that runs weekly to aggregate source data; the task may miss expired data.

The destination bucket needs longer retention aligned with reporting goals. Downsampling only reduces resolution; it does not automatically set retention. Configure each bucket's retention separately according to storage requirements.

## 13. Creating and Managing Tasks

### 13.1. Saving the Script to a File

For example, save the complete script to `factory-temperature-5m.flux`. The task script must contain task options, source, transformations, and destination.

### 13.2. Creating a Task via CLI

~~~bash
influx task create --org plant -f ./factory-temperature-5m.flux
~~~

The command requires the CLI to have an active host, organization, and token configured, or credentials passed per CLI instructions. The account needs permission to create tasks and read/write the involved buckets.

### 13.3. Listing Tasks

~~~bash
influx task list
~~~

Save the task ID to inspect run history, view logs, or update status.

### 13.4. Pausing a Task

~~~bash
influx task update -i <task-id> --status inactive
~~~

`inactive` cancels scheduled runs and prevents the task from being run manually per documented API semantics. To re-enable, set status to `active`.

### 13.5. Viewing Run History

~~~bash
influx task run list --task-id=<task-id>
~~~

Run history and logs can be viewed in the UI or via the `/api/v2` API. When using the API, task run history and logs reveal exit status, `scheduledFor`/`startedAt` timestamps, and failure reasons.

### 13.6. Manual Runs and Retries

Tasks can be run manually or failed runs retried via the appropriate CLI/API. Note that manual runs can run concurrently with scheduled runs; if they process the same time range, output must have a stable identity to avoid unintended duplicate series/points.

Do not delete a task just to handle a single failed run. Inspect logs first, fix the root cause, and then retry the run or update the script per administrative procedures.

## 14. Monitoring Run Logs and Task Latency

Each task execution generates a run record. Associated logs include messages, timestamps, and exit status. Use:

- InfluxDB UI: Tasks → select task → View Task Runs → View Logs.
- CLI: `influx task run list --task-id`.
- API: `GET /api/v2/tasks/{taskID}/runs` and `GET /api/v2/tasks/{taskID}/runs/{runID}/logs`.

Key fields:

| Field | Meaning |
|---|---|
| `scheduledFor` | Time the task was scheduled for |
| `startedAt` | Time the task actually started |
| `finishedAt` | Time the task finished |
| `status` | Succeeded or failed |
| `logs` | Run messages |

The difference `startedAt - scheduledFor` shows how long the task waited in the queue. If lag rises steadily, check task count, execution time, query range, concurrency, and server load.

InfluxDB does not guarantee a task starts at the exact configured second. During busy periods, tasks are queued and processed in submission order. When a task runs late, its time range is computed from the run's scheduled time rather than sliding with actual start time.

## 15. Common Errors

| Symptom | Possible Cause | Check / Fix |
|---|---|---|
| Task runs but produces no output | Wrong range, empty source bucket, overly strict filter | Query source independently with same range and filter |
| Output missing some tags | Tags dropped from group key or omitted from `tagColumns` | Inspect output tables before `to()`, declare `tagColumns` |
| Output has too many series | Unnecessary string columns written as tags | Declare `tagColumns` explicitly, remove run-specific tags |
| `_time` not as expected | Default `timeSrc`/`timeDst` or altered setting | Check `_start`/`_stop` and timestamp configuration |
| Some windows lack points | `createEmpty: false` or no source data | Distinguish missing data from zero values |
| Task misses late data | Offset too short or no replay of recent windows | Increase lookback, use `tasks.lastSuccess`, or backfill |
| Task delayed in queue | Heavy query or many tasks sharing the same schedule | Inspect `scheduledFor`/`startedAt`, reduce scan or stagger schedules |
| `to()` fails to write | Wrong bucket/org/host/token or missing write permission | Verify destination and authorization |
| Retry creates additional series | Output has a tag that varies per run | Remove run ID/current time from tag set |
| Retry does not update expected value | Different timestamp/tag/measurement or altered field set | Keep output identity and schema stable |
| Cron task errors on range | Script references `task.every` despite using cron only | Use a fixed duration or `tasks.lastSuccess()` |

## 16. Hands-On Lab: 7-Day Raw, 1-Year Rollup

### Step 1 — Prepare Buckets

Create two buckets:

- `factory-raw`: Telegraf/application writes, 7-day retention.
- `factory-rollup`: aggregated data, 365-day retention.

### Step 2 — Check the Source

~~~flux
from(bucket: "factory-raw")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> limit(n: 20)
~~~

Confirm columns `_time`, `_measurement`, `_field`, `_value`, `site`, and `device` exist. If tag names differ, adjust `filter` and `tagColumns` to match the actual schema.

### Step 3 — Create the Task

Save the following script to a file and create the task via CLI:

~~~flux
option task = {
    name: "lab-temperature-5m",
    every: 1h,
    offset: 5m,
}

from(bucket: "factory-raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_stop",
    )
    |> to(
        bucket: "factory-rollup",
        org: "plant",
        tagColumns: ["site", "device"],
    )
~~~

### Step 4 — Monitor Execution

- Confirm the task appears in the task list.
- Wait for the first run or trigger manually per procedure.
- Open run logs and verify exit status `success`.
- Compare `scheduledFor` and `startedAt` to observe latency.

### Step 5 — Query the Destination Bucket

~~~flux
from(bucket: "factory-rollup")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> sort(columns: ["_time"])
~~~

Confirm each 5-minute window end timestamp, correct tag set, and `_value` equals the mean.

### Step 6 — Test Re-Execution

Rerun the same time range using a bounded query or retry a run in the lab environment. Confirm measurement, tags, timestamps, and field key do not change. When output identity remains unchanged, InfluxDB 2.x updates matching field values instead of creating new series.

### Step 7 — Test Late-Arriving Data

Write a point with a timestamp inside an already-aggregated window after the task has run. Rerun that window range or use a lookback/catch-up task. Compare old and new aggregates; confirm the output updates at the same timestamp and tag set.

Do not test backfill operations on production buckets without bounded time ranges and an output verification plan.

## 17. Self-Assessment Questions

1. What do task `every: 1h` and `aggregateWindow(every: 5m)` mean?  
   **Answer:** The task runs every hour; on each run, data is aggregated into 5-minute windows.

2. Does `offset: 5m` in task options shift time windows forward by 5 minutes?  
   **Answer:** No. It delays execution while preserving the task's original time range.

3. Why must `range()` precede `aggregateWindow()`?  
   **Answer:** `range()` bounds the data and provides `_start`/`_stop` required by `aggregateWindow()`.

4. Where does `aggregateWindow()` attach `_time` by default?  
   **Answer:** `timeSrc` defaults to `_stop` and `timeDst` defaults to `_time`.

5. Why might the `device` tag disappear after `aggregateWindow()`?  
   **Answer:** Columns outside the group key and aggregated column are dropped; keep `device` in the group key if per-device results are needed.

6. Does `createEmpty: false` write zeros for empty windows?  
   **Answer:** No. It omits empty windows; it does not synthesize 0 values.

7. Which minimum columns does `to()` require?  
   **Answer:** `_time`, `_measurement`, `_field`, and `_value`.

8. Why should `tagColumns` be specified?  
   **Answer:** To control which columns become tags and prevent string fields or per-run varying columns from unintentionally becoming tags.

9. What does `tasks.lastSuccess()` provide?  
   **Answer:** It retrieves the timestamp of the last successful run so the task can resume processing data after that success.

10. Will InfluxDB 3 execute this exact Flux task script?  
    **Answer:** No. InfluxDB 3 uses an embedded Python Processing Engine with its own triggers; do not confuse it with the v2 Flux task engine.

## 18. Pre-Release Task Checklist

- [ ] Confirmed running on InfluxDB OSS 2.x or Cloud TSM.
- [ ] Task has a `name` and declares only one of `every` or `cron`.
- [ ] `offset` chosen according to actual ingest latency.
- [ ] `range()` reads the right scheduled interval, not the entire history.
- [ ] `filter()` selects the right measurement, field, and tags.
- [ ] `aggregateWindow()` uses `every`/`fn` matching business logic.
- [ ] Window `period`/`offset` verified separately from task `offset`.
- [ ] `_time` is not in the group key before `aggregateWindow()`.
- [ ] Required tags remain in the group key.
- [ ] `createEmpty` chosen according to missing-data semantics.
- [ ] `timeSrc`/`timeDst` produce consistent output timestamps.
- [ ] `to()` receives `_time`, `_measurement`, `_field`, and `_value`.
- [ ] `tagColumns` explicitly specified if schema contains string columns.
- [ ] Destination bucket has sufficient retention and write permissions.
- [ ] Source bucket retains data long enough for tasks, retries, and backfills.
- [ ] Output identity remains stable across retries/reprocessing.
- [ ] Task run history/logs monitored; alerts set for failed or delayed runs.
- [ ] Tested one run and verified the destination bucket.

## 19. Official References

1. [Get started with InfluxDB tasks — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/process-data/get-started/).
2. [Task configuration options — every, cron and offset](https://docs.influxdata.com/influxdb/v2/process-data/task-options/).
3. [aggregateWindow() — Flux standard library](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
4. [to() — Flux standard library](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/to/).
5. [Downsample data with an InfluxDB task](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/).
6. [Manage data processing tasks in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/).
7. [View task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/).
8. [tasks.lastSuccess() — Flux standard library](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/tasks/lastsuccess/).
9. [Handle duplicate data points — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
10. [InfluxDB 3 Core Processing Engine](https://docs.influxdata.com/influxdb3/core/api/processing-engine/).
11. [InfluxDB 3 Core Processing Engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/).

**Key Takeaway:** Task `every`/`cron` determines when the script runs; `range()` determines which source data is read; `aggregateWindow()` determines result resolution; `to()` determines destination and storage schema. Keep these four responsibilities separate, keep output identity stable, and monitor run logs so downsampling tasks can safely rerun when data arrives late or a run fails.
