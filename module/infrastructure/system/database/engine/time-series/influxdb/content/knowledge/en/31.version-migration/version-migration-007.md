# Replacing Continuous Queries, Flux Tasks, and Alerting Mechanisms by Target

> **Chapter:** Version Migration. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides migrating data aggregation tasks and alerting from InfluxDB 1.x to 2.x or 3.x. Each generation uses different mechanisms: InfluxDB 1.x uses Continuous Queries (CQs) and often pairs with Kapacitor; InfluxDB 2.x uses Flux tasks, checks, notification rules, and endpoints; InfluxDB 3.x does not support Flux, providing SQL, the Python Processing Engine, and external alerting integrations instead.

## 1. Objectives and Version Scope

An InfluxDB upgrade does not automatically translate every piece of legacy automation to the new system. CQs have their own execution schedules and time-range selection; Flux tasks have a scheduler and table-based data model; Kapacitor is a standalone service running TICKscript; InfluxDB 2 has a checks/notifications pipeline; InfluxDB 3 uses SQL and the Processing Engine.

After this lesson, learners will be able to:

1. Distinguish CQs, Flux tasks, Kapacitor tasks, checks, and notification rules.
2. Inventory CQs and Kapacitor tasks prior to upgrading.
3. Convert InfluxQL CQs into Flux tasks in InfluxDB OSS 2.10.
4. Map `GROUP BY time()`, `INTO`, `GROUP BY tag`, and `RESAMPLE EVERY/FOR` to Flux.
5. Understand `every`, `cron`, `offset`, time ranges, and run history of Flux tasks.
6. Migrate alerting from Kapacitor to checks, notification rules, and endpoints in InfluxDB 2.x.
7. Migrate Flux tasks to SQL + Processing Engine or an external scheduler when targeting InfluxDB 3.
8. Redesign alerting in InfluxDB 3 using scheduled/write triggers, Python plugins, and notifiers.
9. Test downsampling results, data latency, duplicates, alerting, and rollback readiness.

**Version scope:** CQ examples use InfluxDB 1.x; official CQ → task migration uses InfluxDB OSS 2.10 and Flux; v2 alerting uses checks/notification rules/endpoints in InfluxDB OSS 2.x; v3 targets use InfluxDB 3 Core/Enterprise and the Processing Engine. Flux is in maintenance mode and is not officially supported on InfluxDB 3. InfluxDB Cloud and managed products may differ in features, permissions, and limits; verify against your exact product before applying.

## 2. Distinguishing the Mechanisms

| Mechanism | Where it runs | Language/definition | Primary purpose |
| --- | --- | --- | --- |
| Continuous Query (CQ) | InfluxDB 1.x server | InfluxQL | Periodically aggregate/downsample data over time and write to another measurement |
| Kapacitor task | Standalone Kapacitor service | TICKscript | Stream/batch processing, state detection, and alert handlers |
| Flux task | InfluxDB 2.x task engine | Flux | Run queries by interval/cron, aggregate, and write data |
| Check | InfluxDB 2.x monitoring | Threshold, deadman, or Flux custom check | Evaluate status and generate status records |
| Notification rule/endpoint | InfluxDB 2.x monitoring | Rule + destination | Select statuses to send and forward alerts to Slack, HTTP, PagerDuty, etc. |
| Processing Engine trigger | InfluxDB 3 Core/Enterprise | Python plugin + SQL/InfluxQL | Run on writes, on schedule, or via HTTP request |
| External scheduler/alert manager | External system outside InfluxDB | SQL/InfluxQL/API and dedicated rules | Orchestrate schedules, alerts, routing, escalation, and on-call |

Do not lump these mechanisms into a single concept of "task". CQs primarily generate aggregated data; Kapacitor processes streams and fires alerts; Flux tasks both run queries and can generate custom checks; notification rules handle message delivery; the Processing Engine is an environment executing Python plugins on triggers.

## 3. Continuous Queries in InfluxDB 1.x

### 3.1. What Does a CQ Do?

A Continuous Query is an InfluxQL statement automatically executed periodically by InfluxDB on real-time data, writing results to a target measurement. The common use case is downsampling: retaining high-resolution raw data for a short time while storing per-minute or per-hour averages/sums/mins/maxes for long-term queries.

A basic CQ requires:

- An aggregate or selector function, such as `mean()`, `sum()`, `min()`, `max()`.
- An `INTO` clause to write results.
- `GROUP BY time()` to define time windows.
- A source measurement and optional tag filters.

Example CQ computing hourly CPU average:

~~~sql
CREATE CONTINUOUS QUERY "cpu-hourly"
ON "metrics"
BEGIN
  SELECT mean("usage_user")
  INTO "metrics"."rollup"."cpu_hourly"
  FROM "cpu"
  GROUP BY time(1h), "host"
END
~~~

The CQ runs on the `GROUP BY time(1h)` interval and writes results to measurement `cpu_hourly` in retention policy `rollup`. `GROUP BY "host"` keeps separate result series per host.

### 3.2. Schedule and Time Range of a Basic CQ

A basic CQ runs at the interval specified in `GROUP BY time()`, aligned to InfluxDB's preset time boundaries. When the CQ executes, InfluxDB automatically builds a time range backwards from `now()` by one window. Do not add `WHERE time >= now() - ...` for normal time-range selection; the CQ engine generates the time range.

For example, `GROUP BY time(1h)` runs every hour and processes the hour window that just ended. If you add a time-range condition in `WHERE`, the system may ignore it because the CQ generates its own time range.

### 3.3. `RESAMPLE EVERY` and `FOR`

Advanced CQs use `RESAMPLE` to decouple execution frequency from the span of data read:

- `EVERY`: how often the CQ runs.
- `FOR`: total time span read per execution.

Example:

~~~sql
CREATE CONTINUOUS QUERY "cpu-minute-resample"
ON "metrics"
RESAMPLE EVERY 1m FOR 30m
BEGIN
  SELECT mean("usage_user")
  INTO "metrics"."rollup"."cpu_minute"
  FROM "cpu"
  WHERE "environment" = 'prod'
  GROUP BY time(1m), "host"
END
~~~

The CQ runs every minute while re-reading the most recent 30 minutes. Overlapping reads recompute windows that might receive late-arriving data. `FOR` must be greater than or equal to the execution interval (`EVERY`, or `GROUP BY time()` if `EVERY` is omitted) to avoid leaving gaps between runs.

### 3.4. Behaviors Easily Lost When Migrating CQs

| CQ behavior | Migration note |
| --- | --- |
| `GROUP BY time(1h)` | Determines both aggregation window and basic execution schedule |
| `RESAMPLE EVERY 1m FOR 30m` | Must map `every: 1m` schedule and `range(start: -30m)` separately |
| `INTO db.rp.measurement` | Convert target database/RP to bucket and rename `_measurement` if needed |
| `GROUP BY *` | CQ requires `GROUP BY *` to preserve all tags in `INTO` output; check group keys/columns in Flux |
| `fill()` in basic CQ | Basic CQs do not apply `fill()` to empty intervals; do not assume the new task generates equivalent points |
| No data in interval | CQs do not write results for empty intervals |
| Backfilling historical data | CQs only run on real-time data; a separate `INTO` query is needed to backfill |

### 3.5. Inventorying and Managing CQs

Before upgrading, save the lists:

~~~sql
SHOW CONTINUOUS QUERIES;
SHOW RETENTION POLICIES ON "metrics";
~~~

Record the full CQ name, database, source measurement, filters, aggregate functions, time interval, `RESAMPLE`, destination measurement, and tag grouping. Do not merely copy `CREATE CONTINUOUS QUERY` statements: understand the inputs and outputs relied upon by dashboards and downstream consumers.

Drop the CQ after migrating and verifying:

~~~sql
DROP CONTINUOUS QUERY "cpu-hourly" ON "metrics";
~~~

Do not drop a CQ immediately upon creating a Flux task. Run in parallel during the canary phase, writing to a separate test measurement/bucket to prevent two pipelines from overwriting or mixing data.

## 4. Kapacitor and Alerting in the InfluxDB 1.x Ecosystem

### 4.1. Role of Kapacitor

Kapacitor is a standalone processing and alerting service in the TICK stack. It connects to InfluxDB, receives streaming data or queries batches, processes data through TICKscript nodes, and executes actions such as sending email, Slack, HTTP, PagerDuty, or writing data back.

Common nodes:

- `from()`: selects measurement and data source.
- `where()`: filters by tags/fields.
- `window()`: creates stream windows.
- `mean()`, `derivative()`, `stateDuration()`: computes values or tracks state.
- `alert()`: evaluates `info`, `warn`, `crit` levels and emits events.
- Event handlers: `.email()`, `.slack()`, `.httpPost()`, etc.

A Kapacitor task is not a CQ. CQs persist aggregated data; Kapacitor can use results/streams to detect conditions and dispatch alerts.

### 4.2. TICKscript Example

Example firing an alert when 1-minute average CPU user usage exceeds 85:

~~~javascript
stream
  |from()
    .measurement('cpu')
  |where(lambda: "environment" == 'prod')
  |window()
    .period(1m)
    .every(1m)
  |mean('usage_user')
  |alert()
    .crit(lambda: "mean" > 85.0)
    .message('CPU user usage is high on {{ index .Tags "host" }}')
    .stateChangesOnly()
    .slack()
~~~

`stateChangesOnly()` only fires when state changes (e.g., OK to CRITICAL and upon recovery), reducing alert storms while a condition persists. Slack/SMTP/HTTP credentials live in `kapacitor.conf` or handler configuration; secrets should not be hard-coded in TICKscripts.

### 4.3. Inventorying Kapacitor Before Migration

For each task, record:

- Name, stream/batch type, enabled/disabled state.
- TICKscript and UDFs (if any).
- Source database/retention policy/measurement.
- Window period/every, group-by, thresholds, and state transitions.
- Alert ID, topic, inhibition, state-changes-only, and flapping settings.
- Handler destinations, templates, routing, and secret references.
- Kapacitor version, configuration, and task status.

Example using CLI to inspect task list and contents:

~~~bash
kapacitor list tasks
kapacitor show TASK_ID
~~~

Do not migrate only the `.crit()` expression into a threshold condition. You must also migrate alert states, deduplication, recovery, routing, and escalation.

## 5. Converting CQs to Flux Tasks in InfluxDB 2.x

### 5.1. Mapping Databases and Retention Policies to Buckets

InfluxDB 2.x uses organizations and buckets instead of database/retention policy pairs. During a 1.x → 2.10 upgrade, database/RP pairs can be mapped to corresponding buckets. Therefore, before changing `INTO`, verify the exact source and destination buckets.

| InfluxDB 1.x | InfluxDB 2.x |
| --- | --- |
| Database + retention policy | Bucket |
| Measurement | `_measurement` |
| Field key | `_field` |
| Field value | `_value` |
| Tag | Tag column and group key member |
| `GROUP BY time()` | `aggregateWindow()` |
| `INTO` | `to()` |
| CQ `RESAMPLE EVERY` | `option task.every` |
| CQ `RESAMPLE FOR` | `range(start: -<FOR>)` |

### 5.2. Export CQs Before Upgrading

When using `influxd upgrade`, the tool can export CQs to a `continuous_queries.txt` file. You can specify a custom path:

~~~bash
influxd upgrade --continuous-query-export-path /backup/continuous_queries.txt
~~~

Or open the InfluxDB 1.x shell:

~~~sql
SHOW CONTINUOUS QUERIES;
~~~

Save the output and compare against the CQ list after upgrading. The export file is an input for conversion, not an executable Flux script.

### 5.3. Converting a Simple Downsampling CQ

InfluxQL CQ:

~~~sql
CREATE CONTINUOUS QUERY "downsample-hourly" ON "my-db"
BEGIN
  SELECT mean("usage_user")
  INTO "my-db"."rollup"."cpu_hourly"
  FROM "cpu"
  GROUP BY time(1h), "host"
END
~~~

Equivalent Flux task:

~~~flux
option task = {
    name: "downsample-hourly",
    every: 1h,
}

from(bucket: "my-db/autogen")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 1h,
        fn: mean,
        createEmpty: false,
    )
    |> set(key: "_measurement", value: "cpu_hourly")
    |> to(bucket: "my-db/rollup")
~~~

`range()` selects the input time range; `filter()` selects measurement/field; `aggregateWindow()` aggregates by window; `set()` renames `_measurement`; `to()` writes to the target bucket. Tag columns such as `host` usually stay in the group key and are preserved in output; still verify the actual output schema.

### 5.4. Converting a CQ with `RESAMPLE`

CQ:

~~~sql
CREATE CONTINUOUS QUERY "cpu-minute-resample" ON "my-db"
RESAMPLE EVERY 1m FOR 30m
BEGIN
  SELECT mean("usage_user")
  INTO "my-db"."rollup"."cpu_minute"
  FROM "cpu"
  GROUP BY time(1m), "host"
END
~~~

Flux task:

~~~flux
option task = {
    name: "cpu-minute-resample",
    every: 1m,
}

from(bucket: "my-db/autogen")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
    )
    |> set(key: "_measurement", value: "cpu_minute")
    |> to(bucket: "my-db/rollup")
~~~

`every: 1m` is the task schedule; `range(start: -30m)` is how far back the task reads. Do not replace `range(start: -30m)` with `-task.every` when the 30-minute resample behavior must be preserved.

### 5.5. Converting `GROUP BY tag` and Filters

CQ:

~~~sql
SELECT mean("temperature")
INTO "hourly_temperature"
FROM "sensor"
WHERE "region" = 'north'
GROUP BY time(1h), "device"
~~~

Flux:

~~~flux
from(bucket: "sensors/raw")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        r._field == "temperature" and
        r.region == "north"
    )
    |> group(columns: ["device"])
    |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
    |> set(key: "_measurement", value: "hourly_temperature")
    |> to(bucket: "sensors/rollup")
~~~

Flux group keys determine which data is aggregated together. When converting from InfluxQL `GROUP BY`, verify that the group key preserves required tags rather than accidentally merging distinct series.

### 5.6. Multiple Fields and `pivot`

Flux stores data in long form: `_field` and `_value`. If a CQ aggregates multiple fields into the same output measurement, you may need to filter the fields, call `aggregateWindow()`, and then `pivot()` to reconstruct columns.

Important note when writing pivoted data: `to()` expects long-form schema and writes columns outside standard field sets as tags. InfluxDB 2.10 migration docs may use `experimental.to()` for pivoted data so columns outside the group key become fields. However, Flux 0.174+ promoted this function to `influxdb.wideTo()` and marked `experimental.to()` deprecated. Choose the function matching the Flux version bundled with your InfluxDB; check target schema before putting tasks into production.

### 5.7. CQ Offsets and Task Offsets Are Not Identical

In CQs, the offset in `GROUP BY time(interval, offset)` shifts time window boundaries. In Flux:

- `aggregateWindow(..., offset: ...)` adjusts aggregation window boundaries.
- `option task.offset` delays when the task executes while keeping the relative query time range anchored to the scheduled time.

Example:

~~~flux
option task = {
    name: "hourly-with-late-data",
    every: 1h,
    offset: 10m,
}

from(bucket: "metrics/autogen")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_user")
    |> aggregateWindow(every: 1h, offset: 15m, fn: mean, createEmpty: false)
    |> to(bucket: "metrics/rollup")
~~~

In this example, task `offset: 10m` waits an extra 10 minutes for late-arriving data; `aggregateWindow()` `offset: 15m` shifts time buckets. The two offsets serve different purposes.

### 5.8. Backfill Does Not Happen Automatically

CQs run on real-time data. Flux tasks likewise normally use relative time ranges for scheduled runs. When historical data needs to be recomputed:

1. Select the absolute time range to backfill.
2. Run the equivalent Flux query using explicit `range(start: ..., stop: ...)`.
3. Write to a test bucket/measurement first.
4. Check point counts, timestamps, tags, and field types.
5. Move results to the target bucket under a plan that avoids duplicate writes.

Do not enable a real-time task and expect it to regenerate months of old rollups previously produced by CQs.

## 6. Schedules, Offsets, and Operating Flux Tasks

### 6.1. `every`, `cron`, and `offset`

Tasks in InfluxDB 2.x declare schedules inside `option task`:

- `every`: execution period by duration, e.g., `1m`, `15m`, `1h`.
- `cron`: cron expression in system time.
- `offset`: delays execution time without shifting the relative time range queried by the task.
- `name`: task name; must be unique within the organization.

`every` and `cron` are mutually exclusive; at least one must be provided. Example:

~~~flux
option task = {
    name: "hourly-rollup",
    every: 1h,
    offset: 5m,
}
~~~

A task saved at 10:20 running `every: 1h` is scheduled for the next schedule boundary according to scheduler rules, not necessarily run immediately upon save. A 5-minute offset delays the actual run by 5 minutes while computing the query range from the scheduled time.

### 6.2. Schedules Are Not Guarantees of Exact Start Time

The InfluxDB task engine can queue tasks when the system is busy. Therefore:

- `scheduledFor` is the time the task was scheduled to run.
- `startedAt` is the time the task actually started.
- Tasks may start late relative to schedule.
- The task's time range is computed as if it ran on schedule, not shifted to actual start time.

This keeps window results deterministic, but if a task lags longer than `offset` or the resample window, check for late-arriving data and overlapping runs.

### 6.3. Monitoring Run History and Retries

Each task run creates a run record and log. You can inspect them in UI, CLI, or API:

~~~bash
influx task list
influx task run list --task-id TASK_ID
influx task run retry --task-id TASK_ID --run-id RUN_ID
~~~

Retry failed runs:

~~~bash
influx task retry-failed --id TASK_ID
~~~

Corresponding APIs include `/api/v2/tasks/TASK_ID/runs` and logs/retry endpoints. Monitor run status, actual start time, query errors, write permission errors, and retry counts. Do not assume a created task is running healthily; configure alerting for task failures or backlogs.

### 6.4. Designing Tasks to Be Safe to Re-Run

A task may re-run due to retries or manual operator intervention. To avoid corrupting data:

- Use deterministic time ranges and avoid unbounded durations.
- Use dedicated output measurements/buckets for rollups.
- Understand point identity (measurement, tag set, timestamp) and field overwrite rules.
- When re-running the same window, results must be deterministic and safely replace prior results.
- Do not generate random tags per execution.
- If logic requires append-only events, generate an event ID and deduplicate downstream rather than assuming tasks are exactly-once.

## 7. Checks and Notification Mechanisms in InfluxDB 2.x

### 7.1. Three-Step Alerting Pipeline

InfluxDB 2.x has built-in monitoring/alerting:

1. **Check:** queries data and assigns status `ok`, `info`, `warn`, or `crit`.
2. **Notification rule:** inspects status measurements and selects which statuses/tags to send.
3. **Notification endpoint:** delivery target such as Slack, HTTP, or PagerDuty (depending on edition/plan).

Check results are written to the `statuses` measurement in the `_monitoring` system bucket. Notification delivery results are written to `notifications` in the same system bucket. This decouples condition evaluation from alert delivery and routing.

### 7.2. Threshold Checks and Deadman Checks

- Threshold checks fire alerts when values cross thresholds, e.g., disk usage > 90%.
- Deadman checks fire alerts when data stops arriving for a given duration.

Deadman checks are valuable for Telegraf agents, sensors, or services with regular ingest intervals. An empty dashboard may stem from a data source stopping rather than values equaling zero; deadman checks detect that case.

### 7.3. Custom Checks via Flux Tasks

When conditions do not fit built-in threshold/deadman checks, use `monitor.check()` in a Flux task:

~~~flux
import "influxdata/influxdb/monitor"

option task = {
    name: "cpu-disk-check",
    every: 1m,
    offset: 15s,
}

from(bucket: "telegraf")
    |> range(start: -5m)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_percent"
    )
    |> last()
    |> monitor.check(
        crit: (r) => r._value > 90.0,
        warn: (r) => r._value > 80.0,
        info: (r) => r._value > 70.0,
        ok: (r) => r._value <= 70.0,
        messageFn: (r) =>
            if r._level == "crit" then
                "Critical: disk usage is " + string(v: r._value) + "%"
            else if r._level == "warn" then
                "Warning: disk usage is " + string(v: r._value) + "%"
            else
                "Disk usage is healthy",
        data: {
            _check_id: "disk-used-pct001",
            _check_name: "Disk utilization",
            _type: "threshold",
            tags: {},
        },
    )
~~~

`monitor.check()` creates status records; it does not send email/Slack itself. You need a notification rule and endpoint to route statuses to recipients.

### 7.4. Notification Rules and Endpoints

A notification rule defines:

- Name and check interval.
- Offset to wait for late data.
- Statuses to send, e.g., `crit` or `warn`.
- Tag conditions such as `service=checkout`, `environment=prod`.
- Endpoint and message template.

Endpoints hold connection settings to external services. Separating endpoints from checks allows multiple checks to share one channel and lets you change delivery targets without editing Flux queries.

### 7.5. Monitoring the Alerting Pipeline Itself

Do not only alert on workloads; monitor the alerting system too:

- Are checks producing fresh runs and writing statuses?
- Are notification rules running and matching statuses?
- Are endpoints hitting HTTP/authentication errors?
- Is notification history growing in line with abnormal statuses?
- Are custom check tasks failing or lagging?

If checks work while endpoints fail, the system records statuses without on-call operators receiving notifications. Set up independent alerts for notification delivery failures.

## 8. Migrating Alerting from Kapacitor to InfluxDB 2.x

### 8.1. Mapping by Behavior Type

| Kapacitor | InfluxDB 2.x target | Notes |
| --- | --- | --- |
| Simple `.crit()` / `.warn()` threshold | Threshold check | Select field, groups/tags, and thresholds |
| No points for a duration | Deadman check | Determine expected reporting interval |
| Complex expressions, joins, or state logic | Flux custom check task | Write query and `monitor.check()` |
| `.email()`, `.slack()`, `.httpPost()` | Notification endpoint + rule | Configure secrets and routing separately |
| `.stateChangesOnly()` | Status/rule behavior + inspect notification history | Do not assume identical semantics; test transitions and recovery |
| Kapacitor batch task | Flux task | Migrate query, time range, and output |
| Kapacitor stream task | Check/Flux task or external stream processor | Evaluate latency and per-point processing requirements |
| UDF/custom node | Flux function or standalone service | Logic may need rewriting |

### 8.2. Preserving State and Deduplication

Kapacitor AlertNode can send on state changes, track flapping, and inhibit by category/topic. When migrating to v2, check:

- Should alerts fire only on transitions from OK to WARN/CRIT, or on every check run?
- Should recovery notifications fire upon returning to OK?
- Are cooldowns or rate limits required?
- Should two alerts for the same service be grouped?
- Is inhibition needed between root-cause alerts and dependent alerts?

If notification rules cannot fully express legacy state/inhibition policies, use an external incident management/alert manager system for deduplication, grouping, escalation, and on-call.

### 8.3. Migrating Handlers and Secrets

Do not copy webhook URLs, SMTP passwords, or tokens into Flux scripts. Create notification endpoints with proper secrets/credentials, restrict permissions to edit endpoints, and test delivery to a staging channel before enabling production rules.

## 9. Migrating from InfluxDB 2.x to InfluxDB 3

### 9.1. No Flux Tasks in InfluxDB 3

InfluxDB 3 does not officially support Flux. While some v1/v2 compatibility APIs exist for writing or querying, they do not bring over InfluxDB 2.x's Flux runtime, task scheduler, `monitor.check()`, or notification rules.

When moving to v3:

- Rewrite Flux queries in SQL or InfluxQL.
- Replace `aggregateWindow()` with `DATE_BIN()` or `GROUP BY time()` as appropriate.
- Replace Flux tasks with Processing Engine scheduled triggers or external schedulers.
- Replace v2 checks/notification rules with Processing Engine plugins, notifier plugins, or external alert managers.
- Verify Cloud/managed offerings by exact plan; do not assume the Processing Engine or Core/Enterprise plugins are enabled everywhere.

### 9.2. Choosing SQL or InfluxQL?

| Need | Choice |
| --- | --- |
| Keep existing InfluxQL queries with minimal conversion | InfluxQL on v3 within supported syntax |
| Joins, window functions, CTEs, relational queries, or BI integration | SQL |
| Aggregating by time windows | SQL `DATE_BIN()` or InfluxQL `GROUP BY time()` |
| Running scheduled queries automatically | Processing Engine `every:`/`cron:` or external scheduler |
| Alerting on every write | Processing Engine `table:` trigger |
| Scheduled or deadman alerting | Scheduled plugin or external alert manager |

### 9.3. SQL Replacing `aggregateWindow()`

Previous Flux example computing 5-minute CPU average:

~~~flux
from(bucket: "metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_user")
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Conceptually equivalent SQL:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_time,
  host,
  AVG(usage_user) AS avg_usage_user
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, host
ORDER BY window_time, host;
~~~

`DATE_BIN()` computes the start of each window. Check time boundaries, timezones, `NULL`s, tag grouping, and returned row counts against legacy Flux. If rows must be generated for empty intervals, check `date_bin_gapfill()` and `interpolate()`/`locf()` rather than assuming `DATE_BIN()` fills gaps automatically.

### 9.4. InfluxQL Replacing CQ Queries Does Not Imply a CQ Scheduler

InfluxDB 3 supports InfluxQL for queries, but do not assume v1 `CREATE CONTINUOUS QUERY` statements can run as background jobs in v3. The aggregate query portion can be kept or converted to SQL/InfluxQL; execution scheduling and rollup writes must be designed using the Processing Engine or another scheduler.

## 10. Using the Processing Engine Instead of Flux Tasks in InfluxDB 3

### 10.1. Three Trigger Types

The Processing Engine executes Python plugins via triggers:

| Trigger | Syntax | When it runs | Use cases |
| --- | --- | --- | --- |
| Write | `table:cpu` or `all_tables` | When data flushes through WAL for a table | Enrichment, derived metrics, inspecting new events |
| Scheduled | `every:5m` or `cron:0 0 8 * * *` | By interval or 6-field cron | Rollups, reports, health/deadman checks |
| HTTP request | `request:notify` | Upon receiving an HTTP request at the plugin endpoint | Webhooks, dispatchers, manual triggers |

The Processing Engine is available in InfluxDB 3 Core and Enterprise. Core enables the engine via plugin directory configuration; Enterprise clusters typically run plugins on dedicated process nodes with `--mode=process` and `--plugin-dir`. Do not enable plugins on every node unintentionally.

### 10.2. Scheduled Plugin Example for Downsampling

The plugin below illustrates querying with SQL, iterating rows, and writing rollups using `LineBuilder`. The runtime injects `LineBuilder` into Python builtins so no import is needed. Timestamps from SQL queries are returned by the API as nanosecond integers. The example assumes the trigger fires near the scheduled mark; in production, if invocations can be queued late, anchor query start/stop to `schedule_time` rather than wall-clock `now()` so every run always processes the intended window. The current API passes `schedule_time` as a naive datetime in the server's local timezone at second resolution; normalize timezone explicitly before converting to a timestamp:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    rows = influxdb3_local.query("""
        SELECT
            DATE_BIN(INTERVAL '5 minutes', time) AS window_time,
            host,
            AVG(usage_user) AS avg_usage_user
        FROM cpu
        WHERE time >= now() - INTERVAL '5 minutes'
        GROUP BY 1, host
    """)

    for row in rows:
        line = LineBuilder("cpu_5m")
        line.tag("host", row["host"])
        line.float64_field("avg_usage_user", row["avg_usage_user"])
        line.time_ns(row["window_time"])
        influxdb3_local.write_sync(line, no_sync=False)
~~~

Register the trigger to run every 5 minutes:

~~~bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "cpu_rollup.py" \
  --database metrics \
  cpu_rollup
~~~

The example runs every 5 minutes and reads the 5-minute window that just ended. A schedule offset can wait briefly for sources to finish sending data before querying. If late data arrives after that window, do not overwrite the same table/tag set/timestamp to "fix" the rollup: InfluxDB 3 merges duplicate field sets and does not guarantee which value wins when the same field is rewritten. Write corrections in append-only style to a separate table storing `window_time` as a field and revision time as the timestamp; query the latest correction version per `window_time`. Another approach is building a new table and switching consumers after verification.

### 10.3. Write Triggers

If conditions must be evaluated close to ingest time, use a write trigger `table:<TABLE_NAME>` or `all_tables`. The plugin receives row batches as data is written through the WAL; it can compute directly on those rows instead of re-querying an entire time range.

Do not attach a write trigger to all tables when only one table is needed. Scope triggers to specific tables, filter early, avoid redundantly querying/writing input data, and prevent infinite self-trigger loops by never writing back into the same table being watched.

### 10.4. Error Handling and Concurrency

Triggers configure `error_behavior`:

- `log`: log the error and continue operating.
- `retry`: immediately retry after an invocation error; retry limits depend on engine config/version.
- `disable`: disable the trigger to await manual intervention.

`run_async` controls whether invocations can run concurrently or must serialize. For stateful rollups/alerts, deduplication, or ordered data, prefer sequential execution until logic is proven concurrency-safe. Monitor `system.processing_engine_logs`, trigger status, and execution duration.

## 11. Alerting in InfluxDB 3

### 11.1. Processing Engine Runs the Check Logic

When targeting InfluxDB 3, you can deploy:

- Scheduled plugins to run SQL periodically, e.g., checking CPU/disk every minute.
- Write plugins to evaluate data immediately as batches enter a table.
- HTTP plugins to receive manual requests or webhooks from external systems.

Plugins can query data, write alert events/derived metrics, log status, and call external integrations. Explicitly define threshold evaluation logic, condition sustain duration, recovery state, deduplication keys, and retry behavior.

### 11.2. The Notifier Plugin Is Not a Rule Engine

InfluxDB 3 offers an official Notifier plugin. It receives HTTP requests and forwards messages to channels such as Slack, Discord, HTTP webhooks, SMS, or WhatsApp (SMS/WhatsApp require Twilio config). It is a notification dispatcher; it does not query data, evaluate thresholds, or manage alert state on its own.

Recommended flow:

~~~mermaid
flowchart TD
    A[Metrics / events in InfluxDB 3] --> B[Scheduled or write trigger]
    B --> C[Python check plugin]
    C --> D{Condition met?}
    D -->|No| E[Record healthy state / return]
    D -->|Yes| F[Dedup and state transition]
    F --> G[Write alert event]
    F --> H[POST to notifier endpoint]
    H --> I[Slack / Discord / webhook / SMS]
    G --> J[Audit and alert history]
~~~

You can register an HTTP trigger for the notifier plugin:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path "gh:influxdata/notifier/notifier_plugin.py" \
  --trigger-spec "request:notify" \
  notification_trigger
~~~

The trigger exposes the `/api/v3/engine/notify` endpoint. Example sending a Slack notification:

~~~bash
curl -X POST http://localhost:8181/api/v3/engine/notify \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "notification_text": "Critical: disk usage above threshold",
    "senders_config": {
      "slack": {
        "slack_webhook_url": "'"$SLACK_WEBHOOK_URL"'"
      }
    }
  }'
~~~

If a check plugin calls the notifier endpoint, install an appropriate HTTP client dependency in the plugin environment and protect tokens/webhooks via separate secrets/configuration. Do not hardcode webhook URLs or tokens in source code or query text.

### 11.3. Building State, Deduplication, and Recovery

When authoring custom alert plugins, decide:

- Alert identity: combination of rule ID, host/device, metric, and environment.
- Transitions: OK → WARN → CRIT; CRIT → WARN/OK; handling missing data.
- Deduplication: an open incident must not re-fire on every scheduler tick.
- Cooldown/reminders: when to send reminders if the condition persists.
- Recovery notifications: whether to send when values return to normal.
- Delivery retries: if a webhook fails, how pending events are stored and retried.
- Audit: record detection time, threshold, value, state, and delivery outcome.

You can store `alert_events` in the database for auditing, but do not rely on that table as the sole state store if multiple triggers can run concurrently. For complex production alerting, consider letting Grafana Alerting, Prometheus Alertmanager, or an incident management system handle grouping, silencing, escalation, and on-call, while InfluxDB focuses on storing and querying data.

### 11.4. Core, Enterprise, and Cloud

- InfluxDB 3 Core: the Processing Engine runs inside the server process when a plugin directory is enabled.
- InfluxDB 3 Enterprise cluster: run plugins on dedicated process nodes with `--mode=process` and `--plugin-dir`; plugins read WAL from ingest nodes and query via query nodes over the internode protocol. When creating triggers, target the process node and pass `--node-spec nodes:<process-node-id>`; the default `all` can cause multiple process nodes to execute the same trigger. Standalone process nodes require InfluxDB 3 Enterprise 3.12.0+ to read WAL from other ingest nodes; on earlier versions, WAL triggers on standalone process nodes do not run.
- Example pinning a trigger to process node ID `process0`:

~~~bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "cpu_check.py" \
  --database metrics \
  --node-spec "nodes:process0" \
  cpu_check
~~~

- InfluxDB 3 Cloud: verify Processing Engine, plugin, and outbound network capabilities for your exact Cloud product/plan. If no plugin runtime exists or outbound calls are disallowed, use an external scheduler/alert service.

Do not migrate InfluxDB 2 rules to v3 simply by renaming functions. InfluxDB 3 does not have v2's `_monitoring.statuses` + Flux notification rules model.

## 12. Controlled Migration Workflow

### 12.1. Phase A — Inventory

Create an inventory for every CQ, Kapacitor task, Flux task, and alert:

| Field to record | Content |
| --- | --- |
| ID/name | Name of CQ/task/check/rule |
| Type | Downsampling, rollup, threshold, deadman, custom alert, stream processing |
| Source | Database/RP or bucket/table, measurement, field, tags |
| Schedule | Interval, cron, time boundary, offset |
| Time range | Aggregate window, `RESAMPLE FOR`, lookback |
| Transformations | Filters, aggregates, joins, derivatives, state duration, UDFs |
| Output | Target measurement/bucket/table, field names, tag keys |
| Alerting | Thresholds, severity, state transitions, dedup, recovery |
| Delivery target | Slack, email, HTTP, PagerDuty, incident manager |
| Dependencies | Dashboards, retention, other tasks, API consumers |
| Owner | Responsible team and runbook |

### 12.2. Phase B — Classify by Target

Select mechanisms by destination:

| Target | Rollup/aggregation | Alerting |
| --- | --- | --- |
| Staying on InfluxDB 1.x | Keep CQ; Kapacitor for stream/batch alerts | Kapacitor TICKscript and handlers |
| InfluxDB 2.x | Flux tasks | Threshold/deadman/custom checks + notification rules/endpoints |
| InfluxDB 3 Core | SQL + Processing Engine scheduled triggers or external scheduler | Processing Engine plugins + notifier/external alert manager |
| InfluxDB 3 Enterprise | SQL + Processing Engine on process nodes or external scheduler | Processing Engine + notifier/external alert manager |
| InfluxDB 3 Cloud | SQL/InfluxQL and service-supported schedulers | Alerting mechanisms supported by the Cloud product or external systems |

Not every CQ must remain after migrating to v3. If dashboards can query raw data directly with acceptable performance, you can retire rollups instead of recreating unnecessary tasks.

### 12.3. Phase C — Migrate Each Logic Type

1. Map database/RP to the right destination bucket or database/table.
2. Convert source measurement/field/tags and verify data types.
3. Convert time windows, offsets, late-data lookbacks, and empty-window behavior.
4. Convert output measurement/bucket/table and field names.
5. Convert alert conditions, severities, state transitions, and recovery.
6. Convert notification destinations, secrets, and routing.
7. Convert token/service account permissions to least privilege.
8. Document logic without direct mappings and decide whether to rewrite or use an external system.

### 12.4. Phase D — Run Canary

Run the new pipeline alongside the legacy pipeline using separate outputs:

- `cpu_hourly_legacy` for the old CQ.
- `cpu_hourly_candidate` for the new task.

Compare across the same time range:

- Window timestamps and boundary shifts.
- Group/series counts by tag.
- Mean/sum/min/max values.
- Empty-interval and late-data handling.
- Record counts, nulls, and field types.
- Query duration and task completion time.

For alerts, route to a staging channel or test endpoint. Simulate OK → WARN → CRIT → OK and verify notification count, message content, deduplication, and recovery.

### 12.5. Phase E — Cutover

Only after canary passes acceptance criteria:

1. Stop or disable legacy pipelines task by task.
2. Enable new pipelines on production schedules.
3. Switch dashboard/query consumers to the new outputs.
4. Monitor task runs, processing logs, output write errors, and notification delivery.
5. Keep legacy configs/scripts and data for the defined rollback window.
6. Delete old tasks/CQs/handlers after owners confirm no remaining consumers.

Do not let both an old CQ and a new Flux task write to the same measurement for extended periods without duplicate-prevention policies and point identity controls.

### 12.6. Rollback

The rollback runbook must define:

- How to disable new tasks/triggers.
- How to re-enable legacy CQs/Kapacitor tasks or alerts.
- Which output is authoritative at each point in time.
- Whether a data gap during cutover needs backfilling.
- How to handle duplicate or timestamp-shifted rollups.
- How to prevent both systems from firing duplicate alerts for one incident.

Rollback is not merely re-enabling old queries. It requires restoring schedulers, alert routes, credentials, and dashboard consumers.

## 13. Equivalence Testing and Data Quality

### 13.1. Testing Downsampling

For each task/CQ:

1. Select a time window with normal data, late-arriving data, and empty intervals.
2. Run an independent source query to compute expected aggregates.
3. Compare legacy and candidate outputs per tag group.
4. Verify window boundary timestamps and timezones.
5. Verify nulls, fills, empty windows, and precision.
6. Re-run the same time range to verify idempotency.
7. Measure execution duration and query resources.

### 13.2. Testing Alerts

Create test scenarios:

- Value below threshold.
- Crosses WARN without reaching CRIT.
- Crosses CRIT across multiple consecutive cycles.
- Returns to OK.
- Missing data (deadman/missing data).
- Query or notification endpoint failure.
- Two alerts in the same group occurring simultaneously.

Verify recipients, message content, severity, dashboard/runbook links, deduplication, reminders, and recovery messages. An alert with the right threshold sent to the wrong team is still a failed migration.

### 13.3. Testing Task/Trigger Operations

- v2 tasks: check run history, `scheduledFor`, `startedAt`, retries, and logs.
- InfluxDB 3 Processing Engine: check trigger state, `system.processing_engine_logs`, runtime, retry/disable behavior, and invocation count.
- Kapacitor: verify task state, alert history, and handler delivery.
- External schedulers: monitor job runs, queues, retries, and timeouts.

Set up alerts on the pipeline itself if tasks/triggers stop running, become disabled, run persistently slow, or endpoints fail to deliver notifications.

## 14. Time and Data Differences to Verify

### 14.1. Aggregation Windows and Execution Schedules Are Two Separate Axes

A task may run every 5 minutes yet compute over the most recent 30 minutes. Do not infer time ranges from schedules:

| Component | Question to answer |
| --- | --- |
| Schedule | How often does it run? |
| Query range | How much data does each run read? |
| Window | What span does each output record represent? |
| Offset | Does it delay the schedule or shift bucket boundaries? |
| Late-data policy | How long can late data trigger recomputation? |

Record all five attributes in the migration specification. This is a common reason new rollups show nearly right numbers while being shifted in time or missing points.

### 14.2. Time Boundaries and Timezones

CQs use time boundaries pre-aligned by InfluxDB. Flux `aggregateWindow` and SQL `DATE_BIN` also have their own window alignment rules. When comparing:

- Use UTC in queries and data wherever possible.
- Choose the same origin timestamp when using `DATE_BIN` if boundaries must align.
- Compare window start timestamps, not only aggregate values.
- Check daylight saving time if business reports use local time.
- Do not use task offset as a substitute for aggregate-window offset.

### 14.3. Empty Windows, Fill, and Missing Data

Basic CQs write no output for intervals without data and skip `fill` under basic syntax. Flux `aggregateWindow` has `createEmpty` and dedicated fill functions; v3 SQL has `date_bin_gapfill` with `interpolate`/`locf` within supported bounds.

Do not automatically turn missing intervals into 0. For CPU usage, 0 can be a valid measurement; for deadman checks, missing points typically mean the source stopped reporting. Pick explicit semantics:

- No points (null/no row emitted).
- Carry last observed value (LOCF).
- Interpolate between two points.
- Write 0 only when business rules confirm 0 is valid.

### 14.4. Tags and Fields in Rollups

Verify tag grouping before/after migration:

- CQ `INTO` can turn tags into fields if tags are not kept via `GROUP BY *`.
- Flux group keys control how tables are split and aggregated.
- Flux `pivot` and `to` have specific write rules; verify whether fields turned into tags.
- InfluxDB 3 stores tags/fields under the new data model; SQL queries may return columns differently from Flux representations.

If dashboards filter by `host`, `region`, or `device`, those attributes must remain proper columns/tags in the new rollup. A rollup missing tags may show the same mean yet break dashboard filters.

### 14.5. Avoiding Duplicates and Dual Writers

During canary testing:

- Use separate candidate measurements/buckets/tables.
- Do not let a CQ and a task write to the same output unless duplicate-write semantics are explicitly settled.
- Ensure task retries produce deterministic outputs.
- Check duplicate points by `time + tag set`.
- When backfilling, define which time range may be overwritten and how to reconcile against real-time data.

In InfluxDB 3, points with the same table, tag set, and timestamp are duplicates. Field sets are merged, yet if two writes assign the same field, the final value is not guaranteed; do not rely on repeated writes to the same identity to update rollups. In v1/v2 TSM, duplicate field values follow last-write-wins; therefore test semantic differences per target. When correcting rollups in v3, use an append-only correction table with `window_time` and a separate revision timestamp, then query the latest correction.

## 15. Migration Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| CQ missing from export file | Incorrect upgrade/export path or insufficient admin permissions | Run `SHOW CONTINUOUS QUERIES` and save results manually |
| Flux task runs but produces no output | Wrong bucket, organization, measurement/field filter, or write permission | Check bucket mappings and task run logs |
| Rollup missing tags | Group key dropped tags or `GROUP BY *` not mapped | Check Flux grouping and output schema |
| Output has unexpectedly many tags | `pivot` + `to` wrote field columns as tags | Check `experimental.to` / `wideTo` and target schema |
| Rollup shifted by one window | Confused schedule offset with window offset or wrong origin | Compare `aggregateWindow`/`DATE_BIN` boundaries |
| Missing late-arriving data | Lookback `FOR`/`range` too short or insufficient task offset | Increase lookback deliberately and recompute windows |
| v2 task runs late | Task queue busy or long execution duration | Check `scheduledFor`, `startedAt`, optimize queries and concurrency |
| Task re-run creates wrong data | Query not idempotent or window range shifts | Use deterministic time ranges and dedicated output; check duplicates |
| v2 alerts not received | Check writes status but rule/endpoint mismatches or endpoint fails | Check `_monitoring.statuses`, notification history, and endpoint |
| Duplicate alerts sent | Rule runs too frequently or lacks dedup/state management | Tune rule, use incident manager for dedup/escalation |
| Kapacitor alert lacks direct mapping | TICKscript uses UDF, state duration, inhibition, or flapping | Write custom check/plugin or move logic to external alert manager |
| Flux task fails to run on v3 | InfluxDB 3 does not support Flux | Rewrite using SQL + Processing Engine/scheduler |
| Processing Engine trigger disabled | Plugin errored with `error_behavior=disable` | Inspect processing logs, fix plugin, and re-enable trigger |
| v3 notifier fails to deliver | Wrong webhook, auth, plugin dependency, or outbound network | Check notifier logs, HTTP status, packages, and secrets |
| Trigger runs in Core but not Enterprise cluster | Missing process node/plugin dir or internode config | Check process mode, plugin-dir, and internode connectivity |

## 16. Lab: Migrating One CQ and One Alert

### Step 1. Establish CQ Baseline

In an InfluxDB 1.x lab, create a CQ aggregating CPU by minute/host and a 30-minute resample CQ. Save the statements, time ranges, tag grouping, and sample results.

### Step 2. Inventory Kapacitor

Create a TICKscript alerting when CPU exceeds a threshold and firing only on state changes. Record the test handler channel, state transitions, and message payloads.

### Step 3. Migrate CQ to InfluxDB 2.x

Create raw and rollup buckets. Write Flux tasks following Sections 5.3 and 5.4. Run the query manually with an absolute time range to backfill a small slice, then enable the task schedule in the lab.

### Step 4. Migrate Alert to InfluxDB 2.x

Create a threshold or custom check using `monitor.check`, then create a notification endpoint and rule targeting a test channel. Test OK, WARN, CRIT, and recovery sequentially.

### Step 5. Migrate Rollup to InfluxDB 3

Write SQL using `DATE_BIN` and compare against Flux output. If persisting rollups, create a scheduled Python plugin per Section 10.2 writing to a separate table.

### Step 6. Migrate Alert to InfluxDB 3

Create a scheduled plugin checking thresholds via SQL or a table write trigger. Write alert events and test delivery to the notifier plugin/HTTP endpoint or an external alert manager. Verify deduplication and recovery.

### Step 7. Compare and Pilot Cutover

Compare data over the same time range, tag groups, and windows. Disable the legacy pipeline in the lab only after outputs and alerts are proven equivalent.

### Completion Criteria

- An inventory of CQs and Kapacitor tasks with schedules, sources, outputs, and alert handlers.
- One Flux task replacing a CQ in InfluxDB 2.x.
- One check + notification rule delivering v2 alerts.
- One SQL `DATE_BIN` query replacing Flux aggregation in InfluxDB 3.
- One Processing Engine trigger or external scheduler running v3 logic.
- Tested late data, empty windows, duplicate runs, and alert recovery.
- Documented rollback plan and identified authoritative data source.

## 17. Pre-Production Migration Checklist

- [ ] Read and saved full `SHOW CONTINUOUS QUERIES` output.
- [ ] Exported Kapacitor tasks, TICKscripts, UDFs, handlers, and alert routing.
- [ ] Classified every CQ as rollup to keep, query to run directly, or logic to retire.
- [ ] Identified target as InfluxDB 2.x or InfluxDB 3 Core/Enterprise/Cloud.
- [ ] Verified database/RP → bucket mappings and retention.
- [ ] Converted `GROUP BY time`, `RESAMPLE EVERY/FOR`, offsets, and backfills.
- [ ] Verified tag grouping, field types, measurement names, and output buckets/tables.
- [ ] Checked `pivot`/`to` when handling multiple fields.
- [ ] Configured task run history, retries, and task-failure alerts.
- [ ] Created checks, notification rules, and endpoints in InfluxDB 2.x if targeting v2.
- [ ] Rewrote Flux queries as SQL/InfluxQL if targeting v3.
- [ ] Selected Processing Engine or external scheduler for v3 schedules.
- [ ] Defined alert state, dedup, flapping, cooldown, recovery, and escalation.
- [ ] Secured tokens, webhook URLs, SMTP passwords, and secrets.
- [ ] Ran canary with dedicated output and compared identical time ranges.
- [ ] Verified late data, empty windows, timezones, and timestamp boundaries.
- [ ] Tested duplicate writes and task retries.
- [ ] Tested alerts OK → WARN → CRIT → OK and notification delivery failures.
- [ ] Assigned cutover owner, rollback triggers, and authoritative data source.
- [ ] Disabled legacy pipelines only after consumers and dashboards switched over.

## 18. Self-Check Questions

1. **What are CQs used for?** Running InfluxQL periodically over real-time data and writing aggregates into a target measurement.
2. **How does Kapacitor differ from CQs?** Kapacitor is a standalone service processing streams/batches and firing alerts via TICKscript.
3. **What does CQ `GROUP BY time(1h)` map to in Flux?** `aggregateWindow(every: 1h, ...)` and the corresponding task schedule.
4. **How does `RESAMPLE EVERY 1m FOR 30m` map?** Task `every: 1m` and query `range(start: -30m)`.
5. **Why do CQs need `GROUP BY *`?** To preserve tags in `INTO` output; otherwise tags can turn into fields.
6. **Is Flux task offset the same as aggregate-window offset?** No; task offset delays scheduling, whereas `aggregateWindow` offset shifts bucket boundaries.
7. **Are Flux tasks guaranteed to run at the exact scheduled second?** No; tasks can be queued and start late.
8. **Does `monitor.check()` send emails?** No; it generates statuses. Notification rules and endpoints deliver notifications.
9. **What does a deadman check detect?** That a source has stopped sending data for an expected duration.
10. **Does InfluxDB 3 support Flux tasks?** No; queries must be rewritten in SQL/InfluxQL and scheduling handled by the Processing Engine or an external scheduler.
11. **What functionality does `DATE_BIN()` replace?** Computing the start of time windows for grouping and aggregation in SQL.
12. **What triggers does the Processing Engine offer?** Write, scheduled, and HTTP request.
13. **Does the Notifier plugin evaluate thresholds itself?** No; it dispatches notifications from incoming requests.
14. **Why is a separate canary output needed?** To compare new and legacy logic without mixing or overwriting production data.
15. **What must be preserved when migrating alerts?** Thresholds, state transitions, deduplication, recovery, routing, secrets, and escalation.

## 19. Official References

- [InfluxDB 1.x — Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/): CQ syntax, scheduling, `RESAMPLE`, tag preservation, and backfill.
- [InfluxDB OSS 2.x — Migrate continuous queries to tasks](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/migrate-cqs/): mapping InfluxQL CQs to Flux tasks, `aggregateWindow`, `RESAMPLE`, `to`, and `pivot`.
- [InfluxDB OSS 2.x — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/): `every`, `cron`, and `offset`.
- [InfluxDB OSS 2.x — Task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/): scheduled/started times, logs, and queue behavior.
- [InfluxDB OSS 2.x — Run and retry tasks](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/run-task/): CLI/API to re-run and retry failed task runs.
- [InfluxDB OSS 2.x — Monitor data and send alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/): checks, notification rules, and endpoints.
- [InfluxDB OSS 2.x — Custom checks](https://docs.influxdata.com/influxdb/v2/monitor-alert/custom-checks/): custom checks via Flux tasks and `monitor.check`.
- [Flux — `influxdb.wideTo()`](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/wideto/): writing wide/pivoted data; replaces `experimental.to()` as of Flux 0.174.
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity and warning on non-deterministic duplicate overwrites.
- [Flux — `monitor.check()`](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/check/): status levels and threshold check examples.
- [Kapacitor — TICKscript nodes](https://docs.influxdata.com/kapacitor/v1/reference/nodes/): stream/batch nodes and alert processing.
- [Kapacitor — AlertNode](https://docs.influxdata.com/kapacitor/v1/reference/nodes/alert_node/): severity, state changes, flapping, and event handlers.
- [InfluxDB 3 — Which product should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): v1/v2/v3 differences and Flux limitations.
- [Flux — The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/): Flux maintenance mode and no support on InfluxDB 3.
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): `DATE_BIN`, `date_bin_gapfill`, `interpolate`, and `locf`.
- [InfluxDB 3 Core — Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/): write/scheduled/HTTP triggers and plugin lifecycle.
- [InfluxDB 3 Core — Processing Engine Python API](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/): query, write, `LineBuilder`, timestamps, and plugin entry points.
- [InfluxDB 3 Core — Notifier plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/notifier/): Slack, Discord, HTTP webhook, SMS, and WhatsApp dispatcher.
- [InfluxDB 3 Enterprise — Notifier plugin](https://docs.influxdata.com/influxdb3/enterprise/plugins/library/official/notifier/): notifier dispatcher in Enterprise.
- [InfluxDB 3 Enterprise — Processing Engine in a cluster](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/): process nodes, WAL triggers, and internode query/write.

**Key takeaways:** CQs, Kapacitor, Flux tasks, and the InfluxDB 3 Processing Engine are not different names for the same scheduler. When targeting v2, convert CQs to Flux tasks and alerts to checks + notification rules/endpoints. When targeting v3, rewrite queries in SQL/InfluxQL, use `DATE_BIN` for time windows, and choose the Processing Engine or an external scheduler; alerting requires separate state/deduplication logic while the notifier handles message dispatch only. Test time boundaries, late data, empty windows, tag/field schemas, retries, and alert recovery before cutover.
