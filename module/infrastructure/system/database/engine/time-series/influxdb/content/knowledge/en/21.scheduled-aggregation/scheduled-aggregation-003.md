# Flux Tasks in InfluxDB 2.x: every, cron, and offset

> **Chapter:** Scheduled Aggregation  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; understanding tags, fields, timestamps, and InfluxDB generations; practicing collection with Telegraf, retention, and operations.

## 1. What Is a Flux Task?

In InfluxDB OSS 2.x and InfluxDB Cloud (TSM), a task is a Flux script scheduled by InfluxDB to run automatically. The script typically reads data from a bucket, filters by measurement/tag/field, transforms or aggregates the data, and writes the results to another bucket or performs another action.

A complete task has four parts:

1. **Task options:** name and schedule (`every` or `cron`, optionally with `offset`).
2. **Data source:** typically uses `from()` to read a bucket.
3. **Processing:** `range()`, `filter()`, `aggregateWindow()`, `map()`, or other transformations.
4. **Destination:** typically uses `to()` to write results to another bucket.

Example use cases:

- Downsample metrics from 10-second data into 5-minute averages.
- Create hourly aggregations so long-term dashboards query faster.
- Detect sensors that fail to report data within an expected interval.
- Compute daily metrics and write them to a reporting bucket.

Tasks are managed by InfluxDB's task service. A task is not a standalone Telegraf process and is not a query that only runs when a user opens a dashboard.

## 2. Structure of option task

In Flux, the schedule is declared via options:

```flux
option task = {
  name: "task-name",
  every: 1h,
  offset: 5m,
}
```

Key properties:

| Property | Type | Role |
| --- | --- | --- |
| `name` | String | Task name; required |
| `every` | Duration | Interval between runs |
| `cron` | String | Cron expression defining the schedule |
| `offset` | Duration | Delays execution while preserving the query time range |

`every` and `cron` are mutually exclusive: choose only one, and at least one must be specified. `offset` can be combined with the chosen schedule. Do not declare both `every` and `cron` in the same task. <sup>[1]</sup>

The task option is a record that can be referenced inside the script:

```flux
option task = {
  name: "cpu_rollup",
  every: 1h,
}

from(bucket: "telegraf")
  |> range(start: -task.every)
```

`task.every` uses dot notation to read the `every` property of the `task` record. In the example above, `-task.every` equals `-1h`, allowing the script to adapt automatically when the `every` schedule changes.

## 3. Interval Scheduling with every

`every` specifies the duration between scheduled task runs. Values are Flux duration literals such as `5m`, `1h`, `12h`, or `1d`.

```flux
option task = {
  name: "sensor_rollup_hourly",
  every: 1h,
}
```

### 3.1. First Run

The `every` schedule also determines when the task first starts. Example per the InfluxDB documentation:

- Save/schedule the task at 14:30.
- Set `every: 1h`.
- The first run is at 15:00, and every hour thereafter.

Thus, `every: 1h` does not mean "wait exactly 60 minutes from task creation before running" in all cases. The scheduler aligns to interval boundaries. When designing top-of-the-hour reports, verify the first run and `scheduledFor` in the run history. <sup>[1]</sup>

### 3.2. Choosing every Based on Ingest Frequency and Aggregation Goals

| Goal | Illustrative every | Rationale |
| --- | --- | --- |
| Fast aggregation for high-frequency telemetry | `5m` | Obtain results frequently |
| Hourly aggregation | `1h` | Matches hourly reporting/rollups |
| Daily reporting | `1d` | Runs once per day |
| Slowly changing data | `1w` | Reduces execution count |

These values are examples. Do not choose an `every` much shorter than ingest cadence or script runtime if the task will repeatedly read and write the same data region. Overly dense schedules can create a backlog, increase I/O, and delay results.

### 3.3. every and the Data Range Read by the Task

For an hourly task, a common pattern is:

```flux
option task = {
  name: "cpu_5m_rollup",
  every: 1h,
}

from(bucket: "telegraf")
  |> range(start: -task.every)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_user"
  )
  |> aggregateWindow(every: 5m, fn: mean)
  |> to(bucket: "cpu_5m", org: "my-org")
```

On each run, `range(start: -task.every)` reads the task's one-hour interval. `aggregateWindow(every: 5m)` produces aggregated values in 5-minute windows within that range; the task executes on an hourly cadence.

Distinguish the two intervals:

- `task.every`: the schedule interval between task runs, often used as the input window length in examples.
- `aggregateWindow(every: 5m)`: the size of each aggregated bucket inside a single run.

The two values do not have to match. A task can run every hour while aggregating into 1-minute, 5-minute, or 15-minute windows.

## 4. Scheduling with Cron Expressions

`cron` fits cases that must run at specific wall-clock times rather than simply after every duration interval. Its type is string, and the scheduler evaluates the expression against **system time**.

Example:

```flux
option task = {
  name: "nightly_sensor_report",
  cron: "0 2 * * *",
}
```

With standard 5-field cron:

```text
┌───────────── minute (0 - 59)
│ ┌─────────── hour (0 - 23)
│ │ ┌───────── day of month (1 - 31)
│ │ │ ┌─────── month (1 - 12)
│ │ │ │ ┌───── day of week (0 - 6)
│ │ │ │ │
* * * * *
```

Schedule examples:

| Cron | Meaning |
| --- | --- |
| `0 * * * *` | Top of every hour |
| `*/5 * * * *` | Every 5 minutes |
| `0 2 * * *` | Daily at 02:00 system time |
| `30 8 * * 1-5` | 08:30 Monday through Friday |
| `0 0 1 * *` | Start of the first day of each month |

Cron uses the system time of the InfluxDB environment; do not assume it automatically uses the browser timezone, Telegraf timezone, or Flux `option location`. Verify the host/service timezone and how the scheduler interprets schedules before deploying business schedules in local time. <sup>[1]</sup>

### 4.1. every vs. cron?

| Requirement | Choice |
| --- | --- |
| Run evenly every 15 minutes | `every: 15m` |
| Run every hour | `every: 1h` or `cron: "0 * * * *"` depending on alignment needs |
| Run at 02:00 every day | `cron: "0 2 * * *"` |
| Run at 08:30 on weekdays | `cron: "30 8 * * 1-5"` |
| Run every 7 days by duration | `every: 7d` |

When regular intervals are needed, `every` is usually easier to read and allows using `task.every` in `range()`. When specific hours/days are required, `cron` expresses intent more clearly. `task.cron` is a string expression; there is no `task.every` duration property when a task is defined solely with cron.

## 5. Offset: Delaying Execution to Wait for Late Data

`offset` is a duration that delays when the task actually starts running while **preserving the original scheduled time range**. This is a good choice when data from edge devices, cellular networks, or agents arrives slightly late.

Example:

```flux
option task = {
  name: "hourly_late_data_rollup",
  every: 1h,
  offset: 5m,
}

from(bucket: "telegraf")
  |> range(start: -task.every)
  |> filter(fn: (r) => r._measurement == "environment")
  |> aggregateWindow(every: 5m, fn: mean)
  |> to(bucket: "environment_5m", org: "my-org")
```

If the task is scheduled at the top of each hour:

| Timestamp | Without offset | With `offset: 5m` |
| --- | --- | --- |
| Scheduled time | 11:00 | 11:00 |
| Expected task start time | 11:00 | 11:05 |
| Task time range | 10:00–11:00 | 10:00–11:00 |

Offset does not turn the query window into 10:05–11:05. It waits an extra 5 minutes so data from 10:00–11:00 has time to arrive. InfluxDB documentation notes this as a common reason to use offset. <sup>[2]</sup>

### 5.1. Choosing offset Based on Ingest Latency

Measure the actual delay between event timestamps and when points are written to InfluxDB:

- If most points arrive within 30 seconds, a 1–2 minute offset may suffice.
- If edge devices frequently go offline briefly and flush within 5 minutes, a 5–10 minute offset may be suitable.
- If data can be delayed by hours, a very large offset delays reports; consider rerunning/backfilling the affected time range.

These are illustrative choices, not defaults. Offset only waits for a fixed period; it does not guarantee all late-arriving data is covered.

### 5.2. Offset Does Not Automatically Expand the Time Range

Suppose a task runs every hour with a 5-minute offset and the script uses:

```flux
|> range(start: -task.every)
```

The query still targets the one-hour period determined by the scheduler. It does not automatically read 5 minutes earlier or extend the window forward. If you want to read more broadly to handle late data, you must define an appropriate time range and have a strategy for handling duplicate writes.

### 5.3. Choosing offset for cron

`offset` can also be combined with `cron`:

```flux
option task = {
  name: "daily_report",
  cron: "0 2 * * *",
  offset: 10m,
}
```

The task is scheduled for 02:00 and its expected execution is delayed until 02:10. The task's time range remains anchored to the 02:00 scheduled time. Offset does not alter the cron expression or shift the business date of the data range.

## 6. Timezone, System Time, and Day Boundaries

There are two separate time concepts:

1. **Task scheduler:** `cron` is evaluated according to the InfluxDB environment's system time.
2. **Flux windowing:** `option location` controls the timezone used for window/truncate boundaries, especially around DST transitions; timestamps in the `_time` column remain UTC.

Example setting location to Vietnam time:

```flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")
```

`option location` does not change the system timezone used by the cron scheduler. If the server runs in UTC and the business wants a 02:00 schedule in Vietnam time (UTC+7), convert the cron schedule to system time or configure the environment timezone per operational guidelines. Do not set `cron: "0 2 * * *"` and assume it means 02:00 in every locality.

### 6.1. Daily Calendar Aggregation Using cron

Example of a daily cron task using `date.truncate()` to determine calendar-day boundaries by location:

```flux
import "date"
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

option task = {
  name: "daily_temperature_rollup",
  cron: "0 2 * * *",
  offset: 10m,
}

dayStop = date.truncate(t: now(), unit: 1d)
dayStart = date.truncate(t: now() - 1d, unit: 1d)

from(bucket: "sensors")
  |> range(start: dayStart, stop: dayStop)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1h, fn: mean)
  |> to(bucket: "sensors_hourly", org: "my-org")
```

In this example, `dayStart` and `dayStop` are day starts in `Asia/Ho_Chi_Minh`; data is read for the previous calendar day and aggregated hourly. `date.truncate()` uses the default location from `option location`. <sup>[3], [4]</sup>

With cron, there is no `task.every` to define a day automatically. Use explicit calendar days as above, or a fixed duration if the business truly wants "the last 24 hours." A calendar day in a DST timezone can be 23 or 25 hours long; do not replace a calendar day with `-24h` when local day boundaries are required.

### 6.2. Version Compatibility of timezone.location()

The `timezone.location()` function was introduced in Flux **0.134.0+**. InfluxDB OSS 2.0 bundles Flux 0.131.0, so the example above using named timezones will not run on unmodified OSS 2.0. The official Flux version matrix lists OSS 2.1 with Flux 0.139.0; verify the actual Flux runtime version before using this function. `date.truncate()` has its own version scope and has been supported since Flux 0.37.0+. <sup>[3], [4], [14]</sup>

## 7. Creating Tasks and Deploying Scripts

Tasks can be created from the InfluxDB UI, CLI, or API. Regardless of method, the script must contain complete task options and query logic.

### 7.1. Saving a Flux Script to a File

Example file `cpu-rollup.flux`:

```flux
option task = {
  name: "cpu_5m_rollup",
  every: 1h,
  offset: 5m,
}

from(bucket: "telegraf")
  |> range(start: -task.every)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_user"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false,
  )
  |> to(bucket: "cpu_5m", org: "my-org")
```

The script reads one scheduled hour of data, waits an extra five minutes for late arrivals, computes the mean over 5-minute windows, and writes results to another bucket.

### 7.2. Creating via influx CLI

```bash
influx task create \
  --org my-org \
  --file ./cpu-rollup.flux
```

The CLI requires an appropriate host, organization, and API token configuration. You can pass `--host`, `--org`/`--org-id`, and `--token` if no active CLI config is set. <sup>[5]</sup>

### 7.3. Creating via HTTP API

InfluxDB OSS 2.x uses endpoint `POST /api/v2/tasks`. The request can pass the Flux script directly along with organization ID, status, and description:

```bash
curl --request POST "http://localhost:8086/api/v2/tasks" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "orgID": "YOUR_ORG_ID",
    "status": "active",
    "description": "Downsample CPU every 5 minutes",
    "flux": "option task = {name: \"cpu_5m_rollup\", every: 1h, offset: 5m}\n\nfrom(bucket: \"telegraf\") |> range(start: -task.every) |> filter(fn: (r) => r._measurement == \"cpu\" and r._field == \"usage_user\") |> aggregateWindow(every: 5m, fn: mean) |> to(bucket: \"cpu_5m\", org: \"my-org\")"
  }'
```

The API returns the created task along with its ID. Save the task ID to monitor run history, update status, or delete the task when needed. <sup>[6]</sup>

### 7.4. UI

In the InfluxDB UI:

1. Open **Tasks**.
2. Choose to create a new task.
3. Paste the Flux script containing `option task`.
4. Verify name, interval or cron, offset, and query.
5. Save the task and verify its status is active.

The UI presents schedule fields as form inputs; the corresponding configuration is still represented by task options in Flux.

## 8. Managing Tasks After Creation

Tasks have their own lifecycle: create, activate, pause, update, run manually, inspect history, and delete.

### 8.1. Listing Tasks

```bash
influx task list
```

The command displays tasks along with their IDs and statuses. Use the ID to target a specific task accurately rather than matching by approximate name. <sup>[7]</sup>

### 8.2. Pausing and Reactivating

Set status to `inactive` to stop scheduled runs:

```bash
influx task update \
  --id TASK_ID \
  --status inactive
```

Reactivate:

```bash
influx task update \
  --id TASK_ID \
  --status active
```

When updating a task, InfluxDB cancels previously queued scheduled runs and applies the new configuration. An `inactive` status also prevents manual runs through the task run API. <sup>[8]</sup>

### 8.3. Updating the Script or Schedule

Edit the Flux file and update the task via CLI:

```bash
influx task update \
  --id TASK_ID \
  --file ./cpu-rollup.flux
```

Task options in the new file are applied along with the script. When changing `every`, `cron`, or `offset`, double-check the query range; changing the schedule without updating `range()` can create overlapping or skipped read intervals. <sup>[8]</sup>

### 8.4. Deleting a Task

```bash
influx task delete --id TASK_ID
```

Deleting a task removes the task along with associated run records, logs, and labels; InfluxDB cancels its scheduled runs. If you only want to pause it, use `inactive` status instead of deleting. <sup>[9]</sup>

## 9. Monitoring Run History and Scheduler Latency

InfluxDB creates a run record each time a task executes. Run history contains timestamps, statuses, and associated logs. It can be viewed in the UI or via the API.

### 9.1. The Scheduler Does Not Guarantee Exact-Second Execution

A task may not start at the exact scheduled second. When the system is busy, runs are queued and processed in order. Run logs contain two fields to distinguish:

- `scheduledFor`: when the task was scheduled to run.
- `startedAt`: when the task actually started.

A delayed task start does not shift the time range queried by the task. The task processes the time range as if it had run on schedule. <sup>[10]</sup>

### 9.2. Viewing Run History via CLI

```bash
influx task list
influx task run list --task-id=TASK_ID
```

The CLI displays the list of runs. According to current OSS v2 documentation, detailed run logs are not fully exposed via the CLI; use the UI or API to inspect detailed logs. <sup>[10]</sup>

### 9.3. Viewing Logs via API

```bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs" \
  --header "Authorization: Token $INFLUX_TOKEN"

curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/logs" \
  --header "Authorization: Token $INFLUX_TOKEN"
```

The run history API provides scheduled/started timestamps and status. The logs endpoint returns log events for the task; there is also a dedicated endpoint to fetch logs by a specific run ID. <sup>[10]</sup>

### 9.4. Manual Runs and Retries

You can trigger an immediate task run via the UI or API:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{}'
```

A manual run bypasses waiting for the next schedule; scheduled runs continue normally. This can create two concurrent runs if the task already has a run active or the next schedule arrives. Before clicking Run Task or calling the endpoint, verify safety under re-execution and the risk of duplicate writes. <sup>[11]</sup>

To retry a specific run via CLI, the task must have run previously and have a run ID:

```bash
influx task run retry \
  --task-id TASK_ID \
  --run-id RUN_ID
```

To preview failed runs that would be retried:

```bash
influx task retry-failed \
  --dry-run
```

After reviewing dry-run output, you can scope by task ID with `--id TASK_ID` or by time range with `--after`/`--before`. <sup>[11]</sup>

## 10. Reliability: Late Data, Retries, and Rewrites

The task scheduler is a processing scheduler, not an end-to-end exactly-once transaction guarantee. A task can start late, fail, be retried, or be run manually off-schedule. Script design must account for these scenarios.

### 10.1. Handling Late-Arriving Data

Suppose Telegraf at the edge sends data with timestamps in 10:00–11:00, but some points do not reach InfluxDB until 11:04. A task running at the top of the hour may not see all data if it runs immediately at 11:00. Setting a 5-minute offset gives the data extra time to arrive before the task queries the 10:00–11:00 window.

If latency has a tail longer than the offset, points arriving after the task runs may still be missed in the rollup. Options:

- Choose `offset` based on the measured ingest latency distribution.
- Design the task to backfill a recent overlapping range to correct rollups when late data arrives.
- Run a separate daily/hourly reconciliation task to recompute closed intervals.
- Monitor event-time vs. ingest-time lag to detect when the offset is no longer sufficient.

### 10.2. Overlapping Backfills Must Be Idempotent

Example of an hourly task re-reading the last 2 hours to compensate for late data:

```flux
option task = {
  name: "cpu_rollup_with_backfill",
  every: 1h,
  offset: 5m,
}

from(bucket: "telegraf")
  |> range(start: -2h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_user"
  )
  |> aggregateWindow(every: 5m, fn: mean)
  |> to(bucket: "cpu_5m", org: "my-org")
```

Two consecutive runs can regenerate aggregated timestamps inside the overlap. Clearly define write behavior and destination point identity (measurement, tag set, field, timestamp), and test repeated runs over the same range to ensure consistent final results. Do not add to previously written rollup results if the script is actually recomputing from raw inputs.

### 10.3. Avoiding Reading Your Own Output

If a task reads from and writes to the same bucket/measurement, data produced by the task may be re-read on subsequent runs. This can easily cause feedback loops or double aggregation. Separate raw and rollup buckets, or filter measurement/field explicitly so the source excludes the task's own output.

### 10.4. Retries and Manual Runs

When a task fails, inspect the run log before retrying. Determine whether the error is transient (network, timeout, temporary downstream issue) or deterministic (Flux syntax, type mismatch, missing permissions). Retrying a deterministic error will continue to fail.

A task may reprocess an already-handled interval; therefore, queries and destinations should be designed so repeated runs do not skew totals. If a task sends notifications or calls an external endpoint, use an idempotency key or deduplication mechanism at the destination.

### 10.5. Tasks Running Longer Than Their Period

If processing time frequently exceeds `every`, the scheduler may accumulate queued runs. This causes `startedAt` to lag behind `scheduledFor`, and a backlog can grow if throughput cannot keep up with the schedule. Reduce the amount of data read, optimize filters/aggregations, lower frequency, or split workloads into smaller tasks.

## 11. Common Errors and Remediation

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Task creation fails | Missing `name`, or both `every` and `cron` declared | Set name and choose only one schedule type |
| Task runs at wrong local hour | Cron uses system time, not browser timezone | Check server timezone and convert cron schedule |
| Task runs past the hour but misses late data | Missing offset or offset shorter than ingest lag | Measure late-arrival distribution and increase offset/backfill |
| 5m offset still queries the exact prior hour | Intended behavior: offset preserves time range | Do not add offset to `start` unless intentionally expanding window |
| Script uses `-task.every` on a cron-only task | `task.every` is undefined | Use an explicit duration or compute calendar boundaries |
| Daily aggregation has shifted boundaries | Using fixed 24h instead of calendar day/timezone | Use `date.truncate()` and `option location` |
| Task does not start on the exact configured minute | Task service queue or busy system | Compare `scheduledFor` vs. `startedAt`; check backlog |
| Manual run overlaps scheduled run | Manual run does not cancel the next schedule | Ensure query/destination are idempotent; check active runs |
| Rollup double-counted | Task reads both raw and rollup output or adds onto old results | Separate buckets, filter measurement, and recompute from raw |
| Retries continue failing | Deterministic error in Flux or permissions | Fix root cause before retrying |
| Detailed logs missing in CLI | CLI only shows basic run history | Use UI or task logs API |
| Task active but produces no output | Range/filter mismatch, wrong `to()` bucket, or token lacks permission | Test query independently, verify destination and authorization |

## 12. Self-Check Exercises with Answers

**Question 1.** In task options, can `every` and `cron` be declared together?  
**Answer:** No. The two properties are mutually exclusive; at least one of the two must be declared.

**Question 2.** If a task is created at 14:30 with `every: 1h`, when does it first run according to the documentation example?  
**Answer:** 15:00, and every hour thereafter.

**Question 3.** What does `cron: "0 2 * * *"` mean?  
**Answer:** Run at 02:00 according to the InfluxDB environment's system time.

**Question 4.** An hourly task with `offset: 5m` reads what range if it uses `range(start: -task.every)` and `every: 1h`?  
**Answer:** The original one-hour interval ending at the scheduled time; the task starts 5 minutes late, but the query window does not shift by 5 minutes.

**Question 5.** Does `option location = timezone.location(name: "Asia/Ho_Chi_Minh")` change the timezone of the cron scheduler?  
**Answer:** No. It affects window/truncate boundaries in Flux; cron still relies on system time.

**Question 6.** Why does a task run every hour yet use `aggregateWindow(every: 5m)`?  
**Answer:** `every` in the task options is execution frequency; `aggregateWindow` sets the resolution of each result bucket within a run.

**Question 7.** Does the scheduler guarantee a task starts at the exact scheduled time?  
**Answer:** No. Tasks may enter a queue when the system is busy; check `scheduledFor` and `startedAt`.

**Question 8.** Can `task.every` be used in a task that only declares `cron`?  
**Answer:** No. Cron does not provide the `task.every` duration property; use an explicit duration or calendar boundary.

**Question 9.** Why do overlapping backfill tasks need an idempotent design?  
**Answer:** The same destination timestamp can be rewritten across multiple runs; if a later run adds onto previous results, the rollup will double-count.

**Question 10.** Does a manual run replace the next scheduled run?  
**Answer:** No. A manual run bypasses the schedule to execute immediately; scheduled runs continue and may cause concurrent runs.

## 13. Version Scope and Migrating to InfluxDB 3

The tasks in this lesson use the Flux task service of **InfluxDB OSS 2.x** and **InfluxDB Cloud (TSM)**. Task options, the `influx task` CLI, and the `/api/v2/tasks` API belong to the v2 API/task model.

Flux is currently in maintenance mode and is not officially supported in InfluxDB 3. You cannot move Flux tasks verbatim from v2 to InfluxDB 3 and expect the v3 scheduler to execute them. When migrating:

- Convert query/aggregation logic to appropriate SQL or InfluxQL.
- Move scheduling and orchestration to an external mechanism or processing service supported by the v3 product in use.
- Re-verify retention, database/bucket models, write APIs, and aggregate semantics.
- Reconcile rollup outputs between v2 and v3 on the same sample dataset before cutover.

If you operate a stable v2 system dependent on Flux tasks, InfluxDB 2 OSS remains a supported choice for Flux workloads. Do not treat the `influx task` examples here as InfluxDB 3 task management commands. <sup>[12], [13]</sup>

## 14. Flux Task Design and Operations Checklist

- [ ] Verify you are using InfluxDB OSS 2.x or Cloud TSM, not confusing it with InfluxDB 3.
- [ ] Give the task a unique, meaningful `name`.
- [ ] Choose exactly one of `every` or `cron`.
- [ ] Use `every` for duration cadences; use `cron` for specific wall-clock hours/days in system time.
- [ ] Choose `offset` based on measured ingest latency; understand offset preserves the query window.
- [ ] Use `task.every` in `range()` when the task is defined with `every`.
- [ ] With cron, define an explicit time range; use `date.truncate()` when calendar-day boundaries are needed.
- [ ] Distinguish the scheduler's system timezone from Flux windowing's `option location`.
- [ ] Check scheduled time vs. actual start time via `scheduledFor`/`startedAt`.
- [ ] Monitor run history, logs, failures, and queue delay.
- [ ] Design destinations and backfills to be idempotent; prevent tasks from reading their own output.
- [ ] Before manual runs or retries, check the risk of concurrent runs and duplicate writes.
- [ ] If migrating to InfluxDB 3, rewrite Flux logic and orchestration rather than carrying v2 tasks over verbatim.

### Official References

1. [InfluxDB OSS v2 — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/): `name`, `every`, `cron`, `offset`, mutual exclusion, and how the scheduler determines the first run.
2. [InfluxDB OSS v2 — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/): task structure, `task.every`, range, `aggregateWindow`, offset, and destination.
3. [Flux — date.truncate()](https://docs.influxdata.com/flux/v0/stdlib/date/truncate/): determining time boundaries by duration and location.
4. [Flux — timezone package](https://docs.influxdata.com/flux/v0/stdlib/timezone/): timezone locations and the effect of DST on window boundaries.
5. [InfluxDB OSS v2 — Create a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/create-task/): creating tasks via CLI and API.
6. [InfluxDB OSS v2 — Tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/): POST `/api/v2/tasks`, task properties, and responses.
7. [InfluxDB OSS v2 — influx task list](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/task/list/): listing tasks and finding IDs.
8. [InfluxDB OSS v2 — Update a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/update-task/): updating scripts, active/inactive status, and schedules.
9. [InfluxDB OSS v2 — Delete a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/delete-task/): deleting tasks and associated records.
10. [InfluxDB OSS v2 — View task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/): queue delay, `scheduledFor`, `startedAt`, and logs API.
11. [InfluxDB OSS v2 — Run a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/run-task/): manual runs, retries, and task runs endpoints.
12. [The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/): maintenance status and lack of Flux support in InfluxDB 3.
13. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): query language scope and guidance on moving from InfluxDB 2 to 3.
14. [Flux versions in InfluxDB](https://docs.influxdata.com/flux/v0/influxdb-versions/): mapping Flux runtimes across InfluxDB OSS/Cloud releases.

**Remember:** `every` runs at duration intervals; `cron` runs on system time; the two options are mutually exclusive. `offset` delays execution to wait for late data while preserving the scheduled time range. The scheduler may start runs late, so monitor run history and design tasks to be safe under retries and backfills. These Flux tasks belong to InfluxDB 2.x/Cloud TSM; InfluxDB 3 does not officially support Flux.
