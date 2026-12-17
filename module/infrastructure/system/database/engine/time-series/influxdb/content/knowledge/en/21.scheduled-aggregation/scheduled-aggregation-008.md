# Monitoring Task Execution Status, Runtime, and Errors

> **Chapter:** Scheduled Aggregation  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Monitoring the health of scheduled aggregation jobs from scheduling through completion: configuration state, individual run status, queue lag, runtime, error logs, and output data quality. This lesson distinguishes InfluxDB 1.x Continuous Queries, InfluxDB 2.x Flux Tasks, and InfluxDB 3 Core/Enterprise Processing Engine Scheduled Triggers.

## 1. Why Monitor Tasks After Creation?

A task that downsamples sensor data every 5 minutes can be syntactically valid, appear in the administrative list, and still fail to produce aggregated data on time. Causes include the task being set to `inactive`, scheduler queuing, slow queries, tokens lacking read/write permissions, late-arriving source data, or plugin exceptions.

Seeing a task in the list does not prove it ran. Seeing a single successful run does not prove output data is complete. You must observe at least three layers:

1. **Configuration state:** is the task/trigger enabled and is its schedule right?
2. **Run state:** was the run scheduled, started, succeeded, failed, or canceled? How long did it wait and how long did it run?
3. **Business outcome:** which time range was aggregated, how many points were written, and is destination data fresh and complete?

| Monitoring Layer | Question | Signals |
|---|---|---|
| Configuration | Is the task active? Is the schedule right? | `active`/`inactive`, `cron`/`every`, `offset`, `trigger disabled` |
| Execution | How did the latest run behave? | `scheduled`, `started`, `success`, `failed`, `canceled` |
| Performance | Is it delayed or running slowly? | `queue lag`, `runtime`, `completion delay` |
| Errors | Why did it fail? | error message, exception, query/write error |
| Output | Is the aggregation accurate? | latest timestamp, point count, covered time span |

A solid monitoring workflow pairs execution history with freshness and completeness checks on the destination measurement/table.

## 2. Distinguishing Task Status from Run Status

### 2.1. Configuration Status Is Not Execution Outcome

In InfluxDB 2.x, a task has a configuration status:

- **active:** the scheduler can create scheduled runs.
- **inactive:** scheduled runs are canceled and manual runs are disallowed.

This status does not indicate whether the latest run succeeded or failed. A task can be `active` while every run is `failed`. Conversely, an `inactive` task can still show prior `success` runs in its history.

InfluxDB 2.x also exposes task summary fields:

- `lastRunStatus`: status of the most recently completed run, typically `failed`, `success`, or `canceled`.
- `lastRunError`: error details from the latest run, if any.
- `latestCompleted`: timestamp when the latest scheduled run completed.

### 2.2. Individual Run Statuses in InfluxDB 2.x

The Task Run API models a run's lifecycle with these statuses:

| Status | Meaning | Action |
|---|---|---|
| `scheduled` | Run record created and queued for execution | Monitor wait time and queue depth |
| `started` | Execution has begun | Monitor runtime; check logs if unusually long |
| `success` | Completed successfully | Verify output data and freshness |
| `failed` | Execution failed | Read logs, identify root cause, then retry |
| `canceled` | Run was canceled | Check who/what canceled it and whether catch-up is needed |

Do not collapse task status and run status into a single dashboard column. For example, `task active + run failed` means the task remains enabled while that run failed; `task inactive + run success` may just reflect history before the task was disabled.

### 2.3. Timestamps to Distinguish

An InfluxDB 2.x run can expose:

- `requestedAt`: when a user requested a manual run.
- `scheduledFor`: the scheduled mark used for the task run's `now` option.
- `startedAt`: when execution actually started.
- `finishedAt`: when execution finished.

From these timestamps, calculate three metrics:

\[
queue\_lag = startedAt - scheduledFor
\]

\[
runtime = finishedAt - startedAt
\]

\[
completion\_delay = finishedAt - scheduledFor
\]

Example:

| Mark | Timestamp |
|---|---|
| `scheduledFor` | 12:00:00.000 |
| `startedAt` | 12:00:08.000 |
| `finishedAt` | 12:00:11.500 |

Results:

- `queue_lag = 8 seconds`.
- `runtime = 3.5 seconds`.
- `completion_delay = 11.5 seconds`.

If the run has not started yet, `runtime` cannot be calculated. If the run is `started` without `finishedAt`, provisional runtime is current time minus `startedAt`; configure a timeout threshold to catch hung or long-running runs.

Do not subtract `requestedAt` from finish time in all cases: `requestedAt` applies only to manually requested runs. For automated schedules, `scheduledFor` is the right baseline for measuring schedule lag.

## 3. InfluxDB 1.x: Monitoring Continuous Queries

InfluxDB OSS 1.x uses InfluxQL Continuous Queries (CQs) for periodic aggregation. CQs do not have a task-run API with individual run records like InfluxDB 2.x. Therefore, combine the CQ listing, CQ service logs, and statistics in the internal database.

### 3.1. Checking Declared CQs

Run:

~~~sql
SHOW CONTINUOUS QUERIES
~~~

This lists CQs by database and displays the query text. It verifies CQ name, database, source measurement, destination measurement, and `GROUP BY time()` period. It is not a run history and does not report the runtime of past runs.

Only admin users can manage CQs. If a CQ does not appear, check the active database, admin privileges, and Continuous Queries configuration.

### 3.2. Enabling Logs and Execution Statistics

In `influxdb.conf`:

~~~toml
[continuous_queries]
  enabled = true
  log-enabled = true
  query-stats-enabled = true
  run-interval = "1s"
~~~

Meaning:

- `enabled`: enables/disables the CQ service.
- `log-enabled`: logs CQ events; defaults to `true`.
- `query-stats-enabled`: writes CQ execution stats to the monitor store; defaults to `false`.
- `run-interval`: interval at which InfluxDB checks which CQs need to run; defaults to 1 second.

Statistics can also be enabled via environment variable `INFLUXDB_CONTINUOUS_QUERIES_QUERY_STATS_ENABLED` if managing configuration via environment variables. Configuration changes require restart/reload according to your installation method.

### 3.3. Reading Statistics in _internal.cq_query

When `query-stats-enabled` is turned on, each completed CQ writes execution details to measurement `cq_query` in the monitor database, defaulting to `_internal`.

Key tags/fields:

| Name | Kind | Meaning |
|---|---|---|
| `db` | Tag | Database containing the CQ |
| `cq` | Tag | Continuous Query name |
| `durationNS` | Field | Query execution time, nanoseconds |
| `startTime` | Field | Lower bound of the time range processed by the CQ, Unix nanoseconds |
| `endTime` | Field | Upper bound of the time range processed by the CQ, Unix nanoseconds |
| `pointsWrittenOK` | Field | Number of points successfully written to destination |

Example retrieving the 20 latest runs of an hourly aggregation CQ:

~~~sql
SELECT
    "durationNS",
    "startTime",
    "endTime",
    "pointsWrittenOK"
FROM "_internal"."cq_query"
WHERE "db" = 'telemetry'
  AND "cq" = 'cq_hourly'
ORDER BY time DESC
LIMIT 20;
~~~

`durationNS` is in nanoseconds, so divide by 1,000,000 for milliseconds or by 1,000,000,000 for seconds. Do not confuse `startTime`/`endTime` of the data window processed by the CQ with server execution start/end wall-clock times; execution duration is given by `durationNS`.

### 3.4. Monitoring Success/Failure Counters

Measurement `cq` in `_internal` holds `queryOk` and `queryFail` counters for Continuous Queries. These are subsystem-level aggregate counters, not per-run history. Use them to spot overall error trends; use `cq_query` and logs to identify which CQ ran, when, and for how long.

Example:

~~~sql
SELECT
    last("queryOk"),
    last("queryFail")
FROM "_internal"."cq";
~~~

If `queryFail` rises, cross-reference CQ logs and `cq_query` by `db`/`cq`. Note that `_internal` metrics are internal observability data; InfluxDB documentation warns that `_internal` structure and contents can change across versions.

### 3.5. Inspecting CQ Logs

When `log-enabled` is on, CQ logs reveal run timestamps, points written, and errors raised. Verify CQ name, database, time range, and destination. If a CQ is not running, also check:

- Whether `continuous_queries.enabled` is `true`.
- Whether `GROUP BY time()` matches the desired schedule.
- Whether `run-interval` suits the most frequent CQ.
- Whether the destination database and retention policy still exist.
- Whether server time/NTP is accurate.
- Whether the CQ is scanning too much data or writing to a measurement with an incompatible schema.

## 4. InfluxDB 2.x: Task Run History and Logs

InfluxDB OSS 2.x uses Flux Tasks. This is the generation with the clearest per-run history API among the three models covered here.

### 4.1. Viewing Tasks in the UI

In the InfluxDB UI:

1. Open **Tasks**.
2. Locate the task to inspect.
3. Open the task's action menu.
4. Select **View Task Runs**.
5. Select **View Logs** next to the run under investigation.

Run history shows timestamps, statuses, and execution marks. Logs provide event messages, including failure reasons if a task run failed.

### 4.2. Viewing Run History via CLI

List tasks to find the ID:

~~~bash
influx task list
~~~

Fetch the task's run history:

~~~bash
influx task run list --task-id=0000000000000000
~~~

The CLI displays the run list, though OSS 2.x documentation notes that detailed per-run logs are not exposed via the CLI. To investigate root causes, use the UI or API.

### 4.3. Fetching Runs via HTTP API

Endpoint:

~~~http
GET /api/v2/tasks/{taskID}/runs
~~~

Example:

~~~bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs?limit=100&afterTime=2026-12-01T00:00:00Z" \
  --header "Authorization: Token $INFLUX_TOKEN"
~~~

The API supports limiting run count and filtering by time:

- `limit`: maximum runs returned; default 100.
- `afterTime`: returns runs scheduled after this time.
- `beforeTime`: returns runs scheduled before this time.
- `after`: paginate after a specific run ID.

The response includes `links.next`/`prev` for pagination. Do not read only the first 100 runs and conclude a task stopped running; for frequent tasks, paginate or filter by time range.

Main fields of a run record:

| Field | Meaning |
|---|---|
| `id` | Run ID |
| `taskID` | ID of the task owning the run |
| `status` | `scheduled`, `started`, `failed`, `success`, or `canceled` |
| `scheduledFor` | Schedule mark used for the task's `now` time |
| `requestedAt` | Timestamp when a manual run was requested |
| `startedAt` | Actual start timestamp |
| `finishedAt` | Finish timestamp |
| `flux` | Flux script executed |
| `log` | Log events attached to the run |

Parse RFC3339/RFC3339Nano timestamps and preserve timezones when computing durations. Do not strip UTC offsets or round milliseconds before calculating runtime.

### 4.4. Viewing Task Summary Status

Endpoint:

~~~http
GET /api/v2/tasks/{taskID}
~~~

Fields `lastRunStatus`, `lastRunError`, and `latestCompleted` help build quick status tables across many tasks. However, they only summarize the latest completed run. When analyzing error streaks, wait times, or per-run runtimes, query the `runs` endpoint.

### 4.5. Fetching Logs for a Run

Recommended endpoint when investigating a specific run:

~~~http
GET /api/v2/tasks/{taskID}/runs/{runID}/logs
~~~

Example:

~~~bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs/RUN_ID/logs" \
  --header "Authorization: Token $INFLUX_TOKEN"
~~~

Each log event has a timestamp, `runID`, and `message`. When a run fails, logs typically contain the error reason. You can fetch all logs for a task via:

~~~http
GET /api/v2/tasks/{taskID}/logs
~~~

The task-level endpoint returns log events tagged with `runID`, letting you filter errors across multiple runs without querying each run separately.

### 4.6. Distinguishing Manual Runs from Retries

There are two distinct operations:

- Create a new run: `POST /api/v2/tasks/{taskID}/runs`. The new run is requested to start immediately and can run concurrently with the automated schedule.
- Retry an existing run: `POST /api/v2/tasks/{taskID}/runs/{runID}/retry`. This re-queues the exact old run to try again instead of creating a new run. The task must be `active`.

Do not click manual run repeatedly just because a run is queued. Doing so can spawn concurrent runs that overwrite or double-write aggregated data. Before retrying, fix the root cause and confirm the write query is safe to re-execute.

## 5. Understanding Task 2.x Schedule Delay and Execution Time

### 5.1. InfluxDB Does Not Guarantee Exact-Second Start Times

Tasks are placed in a queue by the scheduler. During busy periods, tasks are queued and processed in submission order. Thus:

- `scheduledFor` is the scheduled mark the run targets.
- `startedAt` is when the task actually begins.
- The gap between them shows queue lag/scheduler delay.
- A run can start late even when the task is active and the query has no errors.

Task Run History documentation also states that delayed execution does not alter the time range queried by the task: the task still processes the time range as if it ran on schedule. This keeps aggregates anchored to scheduled windows, though delayed runs must still be tracked because results may publish late to dashboards.

### 5.2. Separating Queue Lag from Runtime

Suppose a task aggregates every 5 minutes. A run scheduled for 10:00:00 starts at 10:00:12 and finishes at 10:00:18:

- Queue lag: 12 seconds.
- Runtime: 6 seconds.
- Completion delay: 18 seconds.

If runtime rises from 6 seconds to 40 seconds while queue lag stays low, the cause likely lies in the query or growing input volume. If runtime stays stable while queue lag climbs, inspect the scheduler queue, task count, CPU/RAM load, concurrency limits, and earlier long-running tasks.

### 5.3. Setting Alert Thresholds

Do not apply one threshold to every task. A 1-minute task and a daily rollup task have very different time budgets. Track:

- Queue lag p50/p95/p99.
- Runtime p50/p95/p99.
- Completion delay.
- Failed ratio over total completed runs.
- Consecutive failure count.
- Age of the last successful run.
- Runs stuck in `scheduled`/`started` too long.

For example, a 5-minute task might alert if no `success` occurs within 12 minutes (two periods plus grace period), or if p95 runtime exceeds 60 seconds over 15 minutes. These are illustrative values only; tune to your SLOs and actual query load.

## 6. InfluxDB 3 Core/Enterprise: Monitoring Processing Engine Scheduled Triggers

InfluxDB 3 uses the Processing Engine with Python plugins and triggers. Scheduled triggers can use `every:DURATION` or `cron:CRON_EXPRESSION`. This model differs from v2 Flux Tasks; do not call v2 task run endpoints to inspect v3 triggers.

### 6.1. Verifying Triggers and Configured Schedules

Triggers have attributes such as `database`, `trigger_name`, `plugin_filename`, `trigger_specification`, `disabled`, and `trigger_settings`. Inspect triggers via the system table:

~~~bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table processing_engine_triggers
~~~

Or using SQL on the database:

~~~sql
SELECT *
FROM system.processing_engine_triggers;
~~~

This system table is for checking trigger configuration/state. It is not equivalent to the per-run history table of Flux Task 2.x.

Schedule examples:

~~~text
every:5m
cron:0 0 8 * * *
~~~

Processing Engine cron uses a 6-field format including seconds: `second, minute, hour, day_of_month, month, day_of_week`. Check timezone and server clocks when verifying expected run times.

### 6.2. Viewing Logs in system.processing_engine_logs

Processing Engine provides logging functions inside plugins:

- `influxdb3_local.info(...)`
- `influxdb3_local.warn(...)`
- `influxdb3_local.error(...)`

Logs are stored in `system.processing_engine_logs`. Key columns:

| Column | Meaning |
|---|---|
| `event_time` | Log emission timestamp |
| `trigger_name` | Trigger name |
| `log_level` | `INFO`, `WARN`, or `ERROR` |
| `log_text` | Message content |

Query logs for a trigger in the database owning that trigger:

~~~sql
SELECT event_time, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'hourly_rollup'
ORDER BY event_time DESC
LIMIT 100;
~~~

Logs across all triggers can be viewed from the `_internal` database:

~~~sql
SELECT event_time, trigger_name, log_level, log_text
FROM system.processing_engine_logs
ORDER BY event_time DESC
LIMIT 100;
~~~

The log table is an event log, not a run ledger with dedicated `startedAt`, `finishedAt`, `duration`, and `status` columns per invocation. Therefore, looking only at `ERROR` logs reveals failures but is insufficient to compute exact runtimes or completion rates.

### 6.3. Recording Start, Success, Failure, and Duration in Plugins

To measure runtime per invocation, a plugin should log at start, on success, and on exception. Use a monotonic clock to measure elapsed time; do not subtract two wall-clock timestamps in case the system clock is resynchronized mid-run.

Example:

~~~python
import time
import uuid

def process_scheduled_call(influxdb3_local, call_time, args=None):
    run_id = uuid.uuid4().hex
    started_ns = time.perf_counter_ns()

    influxdb3_local.info(
        "run_start",
        f"trigger=hourly_rollup run_id={run_id}",
        f"scheduled_for={call_time}"
    )

    try:
        # Execute aggregate query and write destination data here.
        # Log success only after all required operations finish.
        elapsed_ns = time.perf_counter_ns() - started_ns
        influxdb3_local.info(
            "run_success",
            f"trigger=hourly_rollup run_id={run_id}",
            f"duration_ns={elapsed_ns}"
        )
    except Exception as exc:
        elapsed_ns = time.perf_counter_ns() - started_ns
        influxdb3_local.error(
            "run_failed",
            f"trigger=hourly_rollup run_id={run_id}",
            f"duration_ns={elapsed_ns}",
            f"error_type={type(exc).__name__}",
            f"error={exc}"
        )
        raise
~~~

The snippet illustrates logging start/end marks and runtime. In a real plugin, place queries, validation, and writes where indicated. Keep the exception raised so the Processing Engine applies the configured `error_behavior`; swallowing exceptions can cause a failed job to appear completed.

For long-term analysis, write a structured run ledger to a dedicated table with fields such as `run_id`, `trigger_name`, `scheduled_for`, `started_at`, `finished_at`, `duration_ns`, `outcome`, `error_type`, `rows_read`, and `rows_written`. Use `run_id` to correlate start/success/failure logs for the same invocation. Do not rely solely on parsing free-form `log_text` for long-term reporting or alerting.

### 6.4. Distinguishing Trigger Duration from Query Duration

InfluxDB 3 exposes `system.queries` to inspect recently executed queries. This table can include `phase`, `issue_time`, `plan_duration`, `permit_duration`, `execute_duration`, `end2end_duration`, `success`, `running`, and related details.

Example:

~~~sql
SELECT
    id,
    issue_time,
    phase,
    plan_duration,
    execute_duration,
    end2end_duration,
    success,
    running
FROM system.queries
ORDER BY issue_time DESC
LIMIT 50;
~~~

Durations in `system.queries` measure individual queries, not the total runtime of a scheduled trigger. A plugin may execute multiple queries, perform Python processing, and write multiple batches; total trigger runtime can be much larger than `execute_duration` of any single query.

Use `system.queries` to pinpoint slow queries inside a plugin; use start/end logs or a run ledger to measure total invocation duration.

### 6.5. Understanding error_behavior and run_async

Triggers have two settings that directly affect observability:

| Setting | Value | Behavior |
|---|---|---|
| `error_behavior` | `log` | Logs error and keeps trigger active; default |
| `error_behavior` | `retry` | Retries with exponential backoff up to 5 times; errors identified as permanent are not retried |
| `error_behavior` | `disable` | Automatically disables trigger on error; requires manual re-enabling |
| `run_async` | `false` | Invocations run sequentially; next invocation waits for previous to finish; default |
| `run_async` | `true` | Allows concurrent invocations up to server's `async-trigger-concurrency-limit`; default limit is 8 |

With `run_async=false`, the next scheduled run may have to wait on the prior run. With `run_async=true`, monitor concurrent invocations, resource contention, and duplicate write risks. With automatic retries, logs must separate attempt number and logical `run_id` so retries are not counted as independent business runs.

### 6.6. Investigating Errors on Enterprise Process Nodes

In an InfluxDB 3 Enterprise cluster, the Processing Engine can run on a standalone process node. The log table and process-node server logs serve two different purposes:

- `system.processing_engine_logs` holds plugin-emitted logs and log levels.
- Python tracebacks may appear only in process-node logs, not completely in the log table.
- Log rows may appear up to ~50 seconds after invocation per Enterprise documentation.
- Logs must be queried through a query node per cluster architecture; do not assume every request-handling node reads all data/logs directly.

If the log table lacks an `ERROR` row immediately after a run fails, inspect process-node logs and allow for log ingestion delay before concluding logs were lost.

## 7. Building a Task Monitoring Dashboard

An operational dashboard should have at least four panels.

### 7.1. Current Status Table

| Field | Meaning |
|---|---|
| Task/trigger | Name and ID |
| Enabled | `active`/`disabled` |
| Schedule | `every`/`cron` or CQ schedule |
| Last scheduled | Latest schedule mark |
| Last started | Actual start time |
| Last completed | Latest completion time |
| Last status | `success`/`failed`/`canceled`/`started` |
| Last error | Summary of latest error |

For InfluxDB 2.x, most fields come directly from the task/run APIs. For InfluxDB 3, combine `processing_engine_triggers`, `processing_engine_logs`, and a plugin-written run ledger. For InfluxDB 1.x, use `SHOW CONTINUOUS QUERIES`, `cq_query`, and CQ logs.

### 7.2. Runtime and Queue Lag Charts

Plot runtime and queue lag over time. These two lines distinguish:

- Slow query/transform: runtime rises.
- Scheduler or queue bottleneck: queue lag rises.
- Both rise: higher system load or data volume growth.
- Stable runtime but rising completion delay: queuing/pre-start delay is likely the primary issue.

Use p95/p99 to catch outliers. Averages can hide a few multi-minute runs among hundreds of fast runs.

### 7.3. Error and Success Rate Charts

Compute:

\[
success\_rate = \frac{successful\_runs}{completed\_runs} \times 100\%
\]

where `completed_runs` includes `success` and `failed`; whether `canceled` enters the denominator depends on policy. Display `canceled` separately because a canceled run is not necessarily a query error.

Also track failure streaks, retry counts, auto-disabled triggers, and unexpectedly `inactive` tasks.

### 7.4. Output Data Freshness and Completeness

Task `success` only confirms the execution flow ended as recognized by the engine. It does not guarantee the query saw data or wrote all points.

For example, destination table `hourly_environment` may have a `success` run yet zero points if the source received no data that hour. Check:

- `MAX(time)` of the destination measurement/table.
- Number of time buckets with aggregates.
- Number of series/devices processed.
- Points read and written if the plugin tracks counts.
- Start/end time range processed.
- Whether data was duplicated or skipped due to retries/manual runs.

If a task produces a 5-minute bucket, alert when output data lags past schedule plus grace period or when consecutive buckets are missing.

## 8. Alerts and SLOs for Scheduled Aggregation

Common alert conditions:

| Condition | Meaning | Suggested Action |
|---|---|---|
| No `success` within N periods | Task may be inactive, scheduler stalled, or runs failing repeatedly | Check enabled state and run history |
| Run stuck in `scheduled` too long | Queue is backed up | Inspect active runs, previous tasks, and server load |
| Run in `started` exceeds timeout | Query/plugin may be hung or running too slowly | Read logs, query profile, and process logs |
| Runtime p95 exceeds budget | Aggregation is growing more expensive | Check source range, cardinality, query, and compaction |
| Rising failure streak | Unresolved recurring error | Group by error type and trigger/task |
| Trigger auto-disabled | `error_behavior=disable` fired | Fix error, then re-enable trigger |
| No new output despite `success` run | Filter/time window issue or empty source | Verify source data and output coverage |
| `pointsWrittenOK` drops unusually | CQ may not be emitting enough aggregates | Inspect source, group key, and destination measurement |

Do not alert just because a single run starts a few seconds late. Set grace periods according to cadence, normal load, and dashboard SLOs. A once-daily task may tolerate a longer delay window than a per-minute task.

## 9. Investigation Workflow When a Task Fails or Runs Late

### 9.1. Confirm Configuration

- Identify the exact server, database/bucket, and task/trigger ID.
- Check whether the task is `active` or `inactive`; trigger `enabled` or `disabled`.
- Check `cron`/`every`, timezone, `offset`, and InfluxDB version.
- For 1.x CQs, verify the CQ appears in `SHOW CONTINUOUS QUERIES`.
- For 3 Enterprise, verify the trigger is assigned to the right process node if `node-spec` is used.

### 9.2. Identify the Anomalous Run

- Fetch run history over the time range.
- Record `scheduledFor`, `startedAt`, `finishedAt`, and `status`.
- Compute queue lag and runtime.
- Determine whether failure happened before start, during query, or during write.
- Compare against the latest `success` run and earlier normal runs.

### 9.3. Read Logs at the Right Scope

- InfluxDB 1.x: inspect CQ logs and `cq_query` in `_internal`.
- InfluxDB 2.x: open logs for the specific `runID`.
- InfluxDB 3 Core/Enterprise: query `system.processing_engine_logs` by `trigger_name`; on Enterprise, check process-node logs for tracebacks.

Do not read only the newest task-level log lines if concurrent runs exist. Always correlate messages with `runID` or plugin-emitted `run_id`.

### 9.4. Verify Query and Source Data

- Rerun the query portion using the exact time range corresponding to `scheduledFor`.
- Confirm source measurement/table still holds data for that range.
- Check token/authorization read permissions on source and write permissions on destination.
- Check schema/type conflicts, field types, retention, and destination table.
- If the query appears in InfluxDB 3 `system.queries`, inspect `execute_duration` and `end2end_duration` to locate slow query stages.

### 9.5. Controlled Retry or Catch-Up

Retry only after fixing the root cause. In InfluxDB 2.x, prefer retrying the old `runID` when aiming to re-execute that exact run. Create a new run only when an independent run is intended. Confirm the task is `active` before retrying.

With Processing Engine 3, check whether `error_behavior` auto-retries or auto-disables. If a trigger is disabled, fix the plugin/config before re-enabling. Before retrying or running catch-up, confirm write logic is idempotent so aggregates are not doubled.

## 10. Common Failure Categories

| Category | Examples | How to Identify |
|---|---|---|
| Configuration | Task `inactive`, trigger disabled, wrong cron | No new runs or trigger disabled |
| Scheduler/queue | Many tasks aligned at same instant, prior run too slow | Long `scheduled` state, rising queue lag |
| Query | Invalid Flux/InfluxQL/SQL, missing field | Parse/compile/query error in logs |
| Permissions | Expired token or missing read/write scope | Unauthorized/forbidden or write rejected |
| Data source | No points in window, retention expired data | Run succeeds yet output is empty |
| Destination schema | Field type conflict, wrong table | Write error or low `pointsWrittenOK` |
| Resources | CPU/RAM/I/O saturation, overly wide scan | Rising runtime, rising queue lag |
| Plugin | Import error, missing dependency, Python exception | Processing Engine `ERROR` log or process-node traceback |
| Clocks | NTP drift, mismatched timezone/cron | Unusual `scheduledFor`/`startedAt` skew |
| Retry/concurrency | Multiple invocations writing same range | Duplicate aggregates or overwritten outputs |

A critical failure mode is `success` with wrong output. A script may finish cleanly while querying the wrong source window, filtering out all data, or writing rows differently than expected. Always verify output data after checking run status.

## 11. Hands-On Lab: Monitoring a 5-Minute Aggregation Task

### 11.1. Scenario

A task named `rollup_5m` aggregates temperature by site every 5 minutes on InfluxDB 2.x. One run was scheduled for 12:00:00, actually started at 12:00:08, and finished at 12:00:11.500. The prior run failed due to a destination write error.

Objectives:

1. Find the task ID.
2. Fetch run history.
3. Calculate queue lag and runtime.
4. Read logs of the failed run.
5. Verify output after retry.

### 11.2. Find Task and Run History

~~~bash
influx task list
influx task run list --task-id=TASK_ID
~~~

Or:

~~~bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs?limit=100" \
  --header "Authorization: Token $INFLUX_TOKEN"
~~~

### 11.3. Compute Timings

Based on the run record:

| Mark | Value |
|---|---|
| `scheduledFor` | 12:00:00.000 |
| `startedAt` | 12:00:08.000 |
| `finishedAt` | 12:00:11.500 |

Queue lag is 8 seconds; runtime is 3.5 seconds; completion delay is 11.5 seconds. Record these values on the dashboard alongside status.

### 11.4. Read Logs of the Failed Run

~~~bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs/RUN_ID/logs" \
  --header "Authorization: Token $INFLUX_TOKEN"
~~~

Suppose logs indicate a field type conflict in the destination measurement. Fix the schema/write logic, re-check the query, and verify write permissions before retrying.

### 11.5. Retry and Verify

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs/RUN_ID/retry" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json"
~~~

The task must be `active` to retry. After the API queues the retry, poll run history and logs again to confirm `success`. Finally, query the destination measurement over the run's time range to confirm the 12:00–12:05 bucket has per-site aggregates with no unintended duplicates.

### 11.6. Additional Practice on InfluxDB 3 Core

Create a scheduled plugin using `every:5m`. Log start, success, and failure with `run_id` and `duration_ns`. After several runs:

~~~sql
SELECT event_time, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'rollup_5m'
ORDER BY event_time DESC
LIMIT 100;
~~~

Check `system.processing_engine_triggers` to verify trigger settings. If runtime charts are needed, parse `duration_ns` from logs or write a structured run ledger; do not infer duration solely from the `event_time` of a single log entry.

## 12. Periodic Operations Checklist

### Every Shift

- [ ] Critical tasks/triggers are `active`/`enabled`.
- [ ] Recent `success` runs exist within the expected timeframe.
- [ ] No runs stuck in `scheduled`/`started` too long.
- [ ] No unhandled failure streaks or new `ERROR` logs.
- [ ] Output aggregate data remains fresh and covers expected time windows.

### Weekly

- [ ] Review p95/p99 runtime and queue lag per task.
- [ ] Compare duration against schedule period to spot overlap/backlog risk.
- [ ] Verify read/write point counts and output completeness.
- [ ] Audit unexpectedly `inactive` tasks or `disabled` triggers.
- [ ] Check tokens, permissions, plugin dependencies, and log retention.
- [ ] Verify whether retries created duplicates.

### When Changing Schedules or Queries

- [ ] Record the new version/config and deployment timestamp.
- [ ] Run a controlled test and save the run ID.
- [ ] Compare runtime, queue lag, and output against baseline.
- [ ] Confirm time windows are neither skipped nor overlapping unintentionally.
- [ ] Update alert thresholds to match the new budget.

## 13. Common Misconceptions

| Misconception | Reality |
|---|---|
| `active` task means the last run succeeded | `active` is only a configuration status |
| Task listed means the scheduler is healthy | Run history and output freshness must also be checked |
| `scheduled` means the task is running | `scheduled` means waiting; `started` means execution began |
| Runtime is `finishedAt - scheduledFor` | Runtime is `finishedAt - startedAt`; the remainder includes queue lag |
| Tasks always start on time | The scheduler can queue runs under load |
| Late start causes v2 tasks to query a newer window | InfluxDB 2 tasks still query the time range for their scheduled mark |
| Retry and manual run are identical | Retry re-runs the old run; manual run creates a new run |
| 2.x CLI shows complete detailed logs | CLI lists runs; detailed logs require UI or API |
| `SHOW CONTINUOUS QUERIES` shows run history | It lists CQ definitions; runtime stats live in `_internal` when `query-stats` is enabled |
| InfluxDB 3 `system.processing_engine_logs` tracks per-run duration | It is an event log; plugins must emit start/end and `run_id` |
| `system.queries` measures total trigger runtime | It measures individual queries, not the entire invocation |
| `error_behavior=retry` retries every error forever | Permanent errors are not retried; retries have a cap |
| A disabled trigger means the query was slow | `error_behavior=disable` may have tripped after an error |
| Run `success` means aggregates are complete | Must still verify time coverage, points written, and freshness |

## 14. Exercises and Solutions

### Exercise 1 — Distinguishing inactive Task and failed Run

A task has status `inactive`, yet `lastRunStatus` is `success`. Is there a contradiction?

**Answer:** No. `inactive` is the current configuration state; `success` is the outcome of an earlier completed run.

### Exercise 2 — Computing Queue Lag and Runtime

`scheduledFor=08:00:00`, `startedAt=08:00:15`, `finishedAt=08:00:20`.

**Answer:** queue lag = 15 seconds; runtime = 5 seconds; completion delay = 20 seconds.

### Exercise 3 — Run Stuck in scheduled Too Long

A 5-minute task has a `scheduled` run waiting for 4 minutes. What should you check?

**Answer:** Check whether the prior run is still running slowly, scheduler queue depth, server load, concurrency, and how many tasks share the same schedule. Since `startedAt` is absent, you cannot yet conclude query runtime is high.

### Exercise 4 — InfluxDB 1.x Has No Run API

How do you monitor CQ duration?

**Answer:** Enable `query-stats-enabled` and read `_internal.cq_query`; `durationNS` is query execution duration, and `db`/`cq` tags filter the right CQ. Also enable `log-enabled` for event logs.

### Exercise 5 — InfluxDB 2.x Run Failed

A task run failed. How do you find the error?

**Answer:** Get the run ID from `GET /api/v2/tasks/{taskID}/runs`, then call `GET /api/v2/tasks/{taskID}/runs/{runID}/logs`. Read the message, cross-check `scheduledFor` and the time window, and verify read/write permissions and destination schema.

### Exercise 6 — Retry or Manual Run?

An old run failed and you need to re-attempt that exact aggregation. Which endpoint do you use?

**Answer:** `POST /api/v2/tasks/{taskID}/runs/{runID}/retry`. Manual run `POST /api/v2/tasks/{taskID}/runs` creates a new run and may overlap the schedule.

### Exercise 7 — InfluxDB 3 Logs Have INFO Without Duration

Why?

**Answer:** `system.processing_engine_logs` stores `event_time`, `trigger_name`, `log_level`, and `log_text`; it does not automatically pair start/end or compute runtime. Plugins must log duration using a monotonic clock and `run_id`.

### Exercise 8 — Trigger Auto-Disabled

A trigger has `error_behavior=disable` and is now disabled after a failed run.

**Answer:** Read `ERROR` logs and process-node logs if on Enterprise, fix the root cause, test the plugin, and then re-enable the trigger. Never re-enable while the underlying error persists.

### Exercise 9 — Low Query Duration Yet High Trigger Runtime

What could cause this?

**Answer:** The plugin runs multiple queries, heavy Python logic, waits on I/O, or writes many batches. `system.queries` measures individual queries; start/end telemetry is needed to measure total invocation time.

### Exercise 10 — Run Success Yet Dashboard Lacks Data

What should you check?

**Answer:** Check time range, source data, retention, filters, rows read/written, output timestamps, and coverage. `success` is only an execution outcome, not a guarantee of complete aggregates.

### Self-Check Questions

1. **What does task status `active`/`inactive` indicate?** Whether the scheduler is allowed to run the task.
2. **How does run status `scheduled` differ from `started`?** `scheduled` is waiting; `started` is actively executing.
3. **Which run status indicates an error?** `failed`.
4. **Which run status indicates successful completion?** `success`.
5. **How is queue lag calculated?** `startedAt` minus `scheduledFor`.
6. **How is runtime calculated?** `finishedAt` minus `startedAt`.
7. **Which Task API summary fields are helpful?** `lastRunStatus`, `lastRunError`, `latestCompleted`.
8. **Which API retrieves v2 run history?** `GET /api/v2/tasks/{taskID}/runs`.
9. **Which API retrieves a specific run's logs?** `GET /api/v2/tasks/{taskID}/runs/{runID}/logs`.
10. **Does the v2 CLI expose detailed per-run logs?** OSS 2.x documentation states detailed logs require the UI or API.
11. **Why can a task start late?** The scheduler queues runs when the system is busy.
12. **Does running late change a v2 task's query time range?** No; the task processes the time range as if executed on schedule.
13. **Where does InfluxDB 1.x store CQ runtime when `query-stats` is enabled?** Measurement `_internal.cq_query`.
14. **What unit is `durationNS` in?** Nanoseconds.
15. **Is `SHOW CONTINUOUS QUERIES` a run history?** No, it lists CQ definitions.
16. **Which columns exist in InfluxDB 3 trigger logs?** `event_time`, `trigger_name`, `log_level`, `log_text`.
17. **How do you measure v3 trigger runtime?** Plugins log start/end using a monotonic clock and attach `run_id`.
18. **Is `error_behavior=retry` bounded?** Yes, exponential backoff up to 5 times; permanent errors are not retried.
19. **What does `run_async=false` mean?** Trigger invocations execute sequentially.
20. **Does `system.queries` measure the whole trigger?** No, it measures individual queries.
21. **Does task `success` guarantee complete output?** No; verify freshness, time coverage, and points written.
22. **When should you retry?** After identifying and fixing the root cause, and confirming write operations are safe to repeat.

## 15. Official References

- [InfluxDB OSS 1.x — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/).
- [InfluxDB OSS 1.x — Configure continuous queries](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB OSS 1.x — Release notes and CQ statistics](https://docs.influxdata.com/influxdb/v1/about_the_project/releasenotes-changelog/).
- [InfluxDB OSS 1.x — _internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/).
- [InfluxDB OSS 2.x — View task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/).
- [InfluxDB OSS 2.x — Tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/).
- [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/).
- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
- [InfluxDB 3 Core — Query system data and trigger logs](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/).
- [InfluxDB 3 Core — Processing Engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/).
- [InfluxDB 3 Enterprise — Processing engine on a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/).

**Remember:** Task monitoring must separate configuration state, run status, and output data quality. InfluxDB 1.x uses CQ stats in `_internal` when `query-stats` is enabled; InfluxDB 2.x provides run history with `scheduledFor`/`startedAt`/`finishedAt` and a logs API; InfluxDB 3 Core/Enterprise uses trigger logs and system tables, while per-invocation runtime should be logged explicitly by plugins using `run_id` and a monotonic clock. Alerts based on success age, queue lag, runtime, failure streaks, and output freshness reflect scheduled aggregation health far better than any single status flag.
