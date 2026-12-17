# Choosing Processing Engine or an External Scheduler for InfluxDB 3

> **Chapter:** Scheduled Aggregation  
> **Scope:** Selecting a scheduling mechanism to run aggregation queries, produce derived data, generate reports, and perform periodic checks in InfluxDB 3. This lesson compares the built-in Processing Engine against external schedulers; it covers interval/cron triggers, Python plugins, query/write APIs, Core/Enterprise/Cloud choices, late-arriving data, retries, idempotency, and operations.
>
> **Learning outcomes:** Know when to let InfluxDB invoke a plugin on a schedule versus when to use cron, systemd timers, Kubernetes CronJobs, or a workflow orchestrator; deploy a scheduled plugin and an external job; design stable time windows; control overlap, retries, and duplicate writes; and monitor the outcome of every run.

## 1. Why Choose a Scheduling Mechanism?

Scheduled aggregation typically follows a cycle:

1. Wait until the scheduled time arrives.
2. Determine the data window to process.
3. Query raw data.
4. Compute and normalize results.
5. Write derived data to a destination table.
6. Record status, errors, and completion time.

InfluxDB 3 provides the Processing Engine to execute Python work inside the database process. Alternatively, an external scheduler can call InfluxDB's query and write APIs. Both approaches can build periodic aggregates, yet they differ in where code runs, orchestration capabilities, error management, and dependency boundaries.

| Criterion | Processing Engine | External Scheduler |
| --- | --- | --- |
| Where logic runs | Python runtime inside InfluxDB 3 or Enterprise process node | Separate container, VM, worker, or orchestration service |
| Scheduling | Triggers **every:** or **cron:** | Cron, systemd timer, Kubernetes CronJob, Airflow, Argo Workflows, or scheduler service |
| Reading data | Internal API **influxdb3_local.query()** | HTTP API **/api/v3/query_sql** or client library |
| Writing data | **LineBuilder** and **influxdb3_local.write()** | HTTP API **/api/v3/write_lp** or client library |
| Multi-system orchestration | Suitable for tasks tied mainly to one database | Flexible across multiple databases, APIs, data stores, and business steps |
| Secrets/dependency management | Uses InfluxDB's plugin environment | Uses the job platform's secret store, images, and dependencies |
| Run tracking | Processing Engine logs and plugin-written data | Scheduler logs, job status, retries, and alerts |
| Resource scaling | Tied to InfluxDB sizing; Enterprise can isolate process nodes | Scales workers independently from the database |
| Backfills and complex workflows | Must be built inside the plugin | Typically easier with an orchestrator providing DAGs, history, and backfills |

No single option fits every workload. Choose based on where logic needs to run, dependency scope, and how runs must be controlled.

---

## 2. Processing Engine in InfluxDB 3

### 2.1. What Is the Processing Engine?

The Processing Engine is a Python virtual machine embedded into InfluxDB 3. A plugin is a Python function with an entry point matching a trigger type. InfluxDB invokes that function when the trigger fires.

Documented trigger types:

| Trigger Type | Configuration | When It Runs |
| --- | --- | --- |
| Data write | **table:<TABLE_NAME>** or **all_tables** | When data is written/flushed through the WAL per trigger |
| Scheduled | **every:<DURATION>** or **cron:<EXPRESSION>** | On an interval or cron schedule |
| HTTP request | **request:<REQUEST_PATH>** | When a client calls the plugin endpoint |

This lesson focuses on scheduled triggers. Data-write triggers fit processing data as it arrives; HTTP triggers fit on-demand invocations. Neither replaces a fixed aggregation schedule when the goal is processing a completed time window.

### 2.2. Enabling the Processing Engine

The Processing Engine is enabled when the server is configured with a plugin directory:

~~~bash
influxdb3 serve \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

Path values are illustrative; use an existing directory with appropriate read permissions in the deployment environment.

Documented defaults by Core installation method:

| Deployment Method | Default Status |
| --- | --- |
| Docker image | Enabled, typically using **/plugins** |
| DEB/RPM | Enabled, typically using **/var/lib/influxdb3/plugins** |
| Binary/source | Disabled unless **--plugin-dir** is configured |

If the Processing Engine is not enabled, plugin/trigger operations may fail reporting no plugin directory. Do not confuse having Python installed on the host with having the Processing Engine enabled.

### 2.3. Scheduled Plugins Have a Dedicated Entry Point

A scheduled plugin implements the function:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    # Run scheduled aggregation logic here
    pass
~~~

Parameters:

- **influxdb3_local**: runtime object to query, write, log, and access cache.
- **schedule_time**: timestamp when the trigger was invoked.
- **args**: optional dictionary of string key/value pairs passed from trigger configuration.

Scheduled plugins do not receive row batches like **process_writes()**. The plugin determines the time range to read, runs queries, and writes results.

### 2.4. Querying and Writing Inside a Plugin

Reading data with SQL:

~~~python
rows = influxdb3_local.query(
    "SELECT host, AVG(cpu_usage) AS avg_cpu "
    "FROM cpu "
    "WHERE time >= TIMESTAMP '2026-12-06T08:00:00Z' "
    "AND time < TIMESTAMP '2026-12-06T08:05:00Z' "
    "GROUP BY host"
)
~~~

`query` returns a list of dictionaries. Timestamps are represented as integer nanoseconds; tags are returned as strings; SQL NULL is represented as **None**.

Writing results with `LineBuilder`:

~~~python
line = LineBuilder("cpu_5m")
line.tag("host", "edge-01")
line.float64_field("avg_cpu", 34.2)
line.int64_field("sample_count", 300)
line.time_ns(1796544000000000000)
influxdb3_local.write(line)
~~~

`LineBuilder` is injected into Python builtins by the runtime; plugins do not need to import it. Field methods must match the intended data types. Never emit a line with tags only and no fields.

**influxdb3_local.write()** queues lines and flushes when the plugin returns. **write_sync()** methods write synchronously while the plugin is executing; use them only when you have a specific reason to confirm writes before proceeding and understand the wait cost.

### 2.5. Logging in the Processing Engine

Plugins can emit logs:

~~~python
influxdb3_local.info("Aggregation completed")
influxdb3_local.warn("No input rows for the window")
influxdb3_local.error("Aggregation failed")
~~~

`INFO`, `WARN`, and `ERROR` logs are stored in system table **system.processing_engine_logs** and can be queried via SQL. This helps diagnose plugin failures, though a success log does not replace a business job-status table.

---

## 3. Choosing every or cron?

The Processing Engine supports two schedule types.

### 3.1. every: Running on a Duration Interval

Syntax:

~~~text
every:<DURATION>
~~~

Documented units:

| Unit | Example | Meaning |
| --- | --- | --- |
| **s** | **every:30s** | Every 30 seconds |
| **m** | **every:5m** | Every 5 minutes |
| **h** | **every:1h** | Every hour |
| **d** | **every:1d** | Every day by interval |
| **w** | **every:1w** | Every week |
| **M** | **every:1M** | Every month |
| **y** | **every:1y** | Every year |

The maximum documented interval is one year.

Use **every:** when work repeats on a simple cadence, such as:
- Aggregating every 5 minutes.
- Checking ingest lag every minute.
- Recomputing metrics every hour.
- Checking deadman signals periodically.

If the business requires running at a specific wall-clock time, such as 08:00 every weekday or 00:00 on the first of each month, `cron` expresses that more clearly.

### 3.2. cron: Running on a Calendar Schedule

The Processing Engine uses a 6-field extended cron format:

~~~text
second minute hour day_of_month month day_of_week
~~~

Example:

~~~text
cron:0 0 8 * * 1-5
~~~

Runs at 08:00 Monday through Friday.

Other examples:

~~~text
cron:0 0 * * * *       # Top of every hour
cron:0 */15 * * * *    # Every 15 minutes, at second 0
cron:0 30 14 * * 5     # Friday at 14:30
cron:0 0 0 1 * *       # First day of every month at midnight
cron:0 0 6 * * 1-5     # 06:00 on weekdays
~~~

The first field is seconds. Do not copy 5-field Linux crontab expressions verbatim into the Processing Engine: omitting the seconds field shifts all subsequent fields.

### 3.3. every and cron Answer Two Different Questions

- **every:5m** describes a repeating cadence.
- The cron expressions above describe wall-clock calendar times.

For daily reports, avoid simply taking **now() - INTERVAL '24 hours'** when a calendar day is required. Determine the business calendar boundaries and timezone, then query using a **[start, stop)** interval.

### 3.4. Timezones Must Be Handled Explicitly

The Python API passes **schedule_time** as a naive datetime. The runtime creates this value using **datetime.fromtimestamp()**, so it reflects the server's local timezone truncated to whole-second precision.

Consequences:
- Do not assume **schedule_time** is always UTC.
- If the plugin treats this timestamp as UTC while the server runs in another timezone, windows will shift by hours.
- Server timezone configuration must be consistent across all nodes running plugins.
- For local-calendar reports, identify the business timezone and convert window bounds to UTC before querying the **time** column.
- For schedules affected by DST, test daylight saving transition days; a local calendar day can be 23 or 25 hours long.

In the examples below, the server is assumed to run in UTC so UTC can be attached to **schedule_time**. If the server uses another timezone, convert using a proper timezone database instead of tagging it UTC directly.

---

## 4. Creating and Testing Scheduled Triggers

### 4.1. Creating a Trigger via CLI

Assuming the plugin is in the server's plugin directory as **cpu_rollup.py**:

~~~bash
influxdb3 create trigger \
  --database factory \
  --token "$INFLUX_TOKEN" \
  --path "cpu_rollup.py" \
  --trigger-spec "every:5m" \
  cpu_rollup_5m
~~~

Creating a weekday 08:00 cron schedule:

~~~bash
influxdb3 create trigger \
  --database factory \
  --token "$INFLUX_TOKEN" \
  --path "daily_report.py" \
  --trigger-spec "cron:0 0 8 * * 1-5" \
  daily_report_weekdays
~~~

**--path** is the current flag for the plugin path. Older CLI docs may show **--plugin-filename**; verify with **influxdb3 create trigger --help** for your exact binary.

### 4.2. Creating a Trigger via HTTP API

Trigger creation endpoint:

~~~http
POST /api/v3/configure/processing_engine_trigger
Authorization: Bearer <AUTH_TOKEN>
Content-Type: application/json

{
  "db": "factory",
  "trigger_name": "cpu_rollup_5m",
  "plugin_filename": "cpu_rollup.py",
  "trigger_specification": "every:5m",
  "trigger_settings": {
    "run_async": false,
    "error_behavior": "retry"
  },
  "disabled": false
}
~~~

Key fields:

- **db**: database to which the trigger attaches.
- **trigger_name**: unique name within trigger management.
- **plugin_filename**: plugin path relative to the plugin directory.
- **trigger_specification**: **every:** or **cron:** expression.
- **trigger_settings**: execution and error policies.
- **disabled**: create the trigger disabled when testing first.

The API also accepts **trigger_arguments**, a string-to-string dictionary passed into the plugin's **args**. Example:

~~~json
{
  "trigger_arguments": {
    "window_minutes": "5",
    "lateness_minutes": "2",
    "source_table": "cpu"
  }
}
~~~

Do not pass sensitive secrets inside trigger arguments if they could appear in configs/logs or be accessible more broadly than necessary. Use the deployment environment's secret management and permissions.

### 4.3. Testing a Plugin Before Enabling the Schedule

Use the test schedule plugin command:

~~~bash
influxdb3 test schedule_plugin \
  --host http://localhost:8181 \
  --database factory \
  --token "$INFLUX_TOKEN" \
  /var/lib/influxdb3/plugins/cpu_rollup.py
~~~

The test runs the plugin in a test environment. Verify:
- The query returns the expected row count.
- Output timestamps match the window.
- `LineBuilder` creates fields with the right types.
- No exceptions occur.
- Logs provide sufficient traceability.

A successful test does not replace observing the live trigger after enabling it.

### 4.4. Managing Triggers

Triggers can be enabled or disabled via the corresponding CLI/API. Core API provides endpoints:
- **POST /api/v3/configure/processing_engine_trigger/disable**
- **POST /api/v3/configure/processing_engine_trigger/enable**
- **DELETE /api/v3/configure/processing_engine_trigger**

When updating a plugin, verify how file updates and trigger reloads work for your product edition. Never edit a running plugin file without testing the new version and having a rollback plan.

---

## 5. Concurrency and Error Policies

### 5.1. Sequential Execution by Default

Per the API docs, triggers default to **run_async: false**. Invocations of the same trigger execute sequentially: the next invocation waits for the previous one to complete.

This is a sensible default for scheduled aggregation when:
- One window must finish before the next begins.
- Two runs must not update the same state simultaneously.
- Execution time is shorter than the schedule interval.

If a job runs longer than its interval, subsequent runs queue up. Monitor runtime and backlog; do not shorten the interval merely to refresh dashboards more often.

### 5.2. Asynchronous Execution

With **run_async: true**, multiple invocations can run concurrently up to the server configuration **--async-trigger-concurrency-limit** (documented default is 8).

Enable async only when:
- Windows are independent.
- Outputs do not overwrite the same point identity.
- State/checkpoints are protected.
- The database has sufficient resources for concurrent queries.

If two invocations write to the same measurement, tag set, and timestamp with different values, you cannot rely on completion order to pick the final value. Point conflicts must be designed explicitly.

### 5.3. error_behavior

The Processing Engine supports three behaviors:

| Value | Behavior |
| --- | --- |
| **log** | Logs the error and keeps the trigger active; default |
| **retry** | Retries with exponential backoff up to 5 times; errors identified as permanent are not retried |
| **disable** | Disables the trigger when an invocation fails; requires manual re-enabling |

Retries help recover from transient failures such as temporary network or dependency issues. Retries do not guarantee exactly-once processing. A job may write partial data and fail later; reruns must be designed not to corrupt results.

### 5.4. Retries and Idempotency

An idempotent job can rerun the same window without duplicating logical results.

Principles:
1. Compute the window from scheduled time or a persisted watermark, not a fresh **now()** on each retry.
2. Use the exact same `start`/`stop` for a given processing run.
3. Write results with a deterministic timestamp, usually the start of the window.
4. Never add onto existing output for the same window if a prior run may already have written.
5. Persist completion state after verifying writes.
6. If historical results require correction, have an explicit versioning/correction rule.

In InfluxDB 3 Core, duplicate points with the same table, tag set, and timestamp are merged; conflicts on the same field do not guarantee the later write wins. Therefore, do not treat rewriting a point with the same identity and a changed aggregate value as a reliable upsert mechanism. For data needing corrections, consider writing to a dedicated correction/version table or running a controlled rebuild workflow.

---

## 6. Complete Example: 5-Minute CPU Aggregation via Processing Engine

Assume database **factory** has table **cpu** with:
- Tag **host**.
- Numeric field **cpu_usage**.
- Timestamp **time**.

The goal is to create table **cpu_5m** containing:
- Tag **host**.
- Field **avg_cpu**.
- Field **sample_count**.
- Timestamp equal to the start of the 5-minute window.

### 6.1. Choosing Windows and Allowed Lateness

Suppose the trigger runs every 5 minutes and telemetry can arrive up to 2 minutes late.

On each scheduled invocation:
- Take the scheduled time.
- Subtract 2 minutes as a grace period.
- Floor down to a 5-minute boundary.
- Set **window_stop** to that boundary.
- Set **window_start** 5 minutes earlier.
- Query **[window_start, window_stop)**.

For example, invocation at 10:05 UTC:
- Grace period ends at 10:03.
- The nearest 5-minute boundary not exceeding 10:03 is 10:00.
- The processed window is `[09:55, 10:00)`.

The next invocation at 10:10 UTC processes `[10:00, 10:05)`. Thus, each run processes a completed window with extra waiting time for late data.

### 6.2. Python Plugin

The example below assumes the InfluxDB process runs in UTC. If the server does not run in UTC, convert **schedule_time** using the server's actual timezone before computing windows.

~~~python
from datetime import timedelta, timezone


def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    args = args or {}

    window_minutes = int(args.get("window_minutes", "5"))
    lateness_minutes = int(args.get("lateness_minutes", "2"))
    source_table = args.get("source_table", "cpu")

    if window_minutes <= 0:
        raise ValueError("window_minutes must be positive")

    if 60 % window_minutes != 0:
        raise ValueError("window_minutes must divide 60")

    if lateness_minutes < 0:
        raise ValueError("lateness_minutes cannot be negative")

    # This example assumes the server's local timezone is UTC.
    scheduled_utc = schedule_time.replace(tzinfo=timezone.utc)

    eligible_time = scheduled_utc - timedelta(
        minutes=lateness_minutes
    )

    # Align stop to a completed window boundary.
    stop_minute = (
        eligible_time.minute // window_minutes
    ) * window_minutes

    window_stop = eligible_time.replace(
        minute=stop_minute,
        second=0,
        microsecond=0,
    )

    window_start = window_stop - timedelta(
        minutes=window_minutes
    )

    start_text = window_start.strftime("%Y-%m-%dT%H:%M:%SZ")
    stop_text = window_stop.strftime("%Y-%m-%dT%H:%M:%SZ")

    query = (
        "SELECT host, "
        "AVG(cpu_usage) AS avg_cpu, "
        "COUNT(*) AS sample_count "
        f"FROM {source_table} "
        f"WHERE time >= TIMESTAMP '{start_text}' "
        f"AND time < TIMESTAMP '{stop_text}' "
        "GROUP BY host"
    )

    rows = influxdb3_local.query(query)

    if not rows:
        influxdb3_local.warn(
            "No CPU rows for window",
            start_text,
            stop_text,
        )
        return

    output_time_ns = int(
        window_start.timestamp() * 1_000_000_000
    )

    written = 0

    for row in rows:
        if row["avg_cpu"] is None:
            continue

        line = LineBuilder("cpu_5m")
        line.tag("host", str(row["host"]))
        line.float64_field("avg_cpu", float(row["avg_cpu"]))
        line.int64_field("sample_count", int(row["sample_count"]))
        line.time_ns(output_time_ns)

        influxdb3_local.write(line)
        written += 1

    influxdb3_local.info(
        "CPU rollup completed",
        start_text,
        stop_text,
        "rows:",
        written,
    )
~~~

This example focuses on computing windows and writing aggregates. In production:
- Use a table allowlist instead of accepting arbitrary table names from arguments.
- Align the trigger interval with the window length if non-overlapping tumbling windows are desired; changing one parameter without the other can create sliding windows or skipped intervals.
- Validate schemas and field types.
- Bound the number of hosts/rows processed per invocation.
- Log window `start`/`stop`, rows read, and rows written.
- Maintain a correction procedure when late data arrives beyond the grace period.
- If using a fixed output point identity, do not assume retries with a changed aggregate will overwrite safely in Core.

### 6.3. Creating the Trigger

~~~bash
influxdb3 create trigger \
  --database factory \
  --token "$INFLUX_TOKEN" \
  --path "cpu_rollup.py" \
  --trigger-arguments "window_minutes=5,lateness_minutes=2,source_table=cpu" \
  --trigger-spec "every:5m" \
  --error-behavior retry \
  cpu_rollup_5m
~~~

This configuration selects `retry` on failure. Before enabling it, confirm the plugin can safely rerun the same window. If idempotency is not yet established, start with **log** and handle errors via a controlled workflow.

### 6.4. Verifying Output

After the trigger runs, query the destination table:

~~~sql
SELECT
    time,
    host,
    avg_cpu,
    sample_count
FROM cpu_5m
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time, host;
~~~

Check:
- Exactly one result exists per host/window.
- Timestamps represent the start of the window.
- **sample_count** aligns with the input cadence.
- The latest window is not missing due to the grace period.
- No duplicate outputs appear on retries.

---

## 7. When Should You Use an External Scheduler?

An external scheduler invokes InfluxDB through APIs or client libraries. It manages schedules, runs scripts, and writes results back to the database.

### 7.1. Cases Where an External Scheduler Is Better

Choose an external scheduler when the job:
- Depends on multiple data sources outside InfluxDB.
- Requires ordered, conditional multi-step workflows.
- Needs DAGs, backfills, per-task retries, SLAs, and per-run history.
- Needs to call external APIs, send notifications, write to object storage, or update business systems.
- Uses a separate Python/Java/Go runtime or heavy dependencies.
- Needs worker scaling independent of InfluxDB.
- Requires centralized secret management via an orchestration platform.

Examples:
- Airflow queries InfluxDB, reconciles against an ERP, builds reports, and delivers files.
- A Kubernetes CronJob runs an aggregation container every 15 minutes.
- A systemd timer runs a simple script on a VM.
- A workflow orchestrator coordinates multiple databases and APIs by dependency.

### 7.2. Cases Where an External Scheduler Is Unnecessary

The Processing Engine is usually leaner when:
- The job only reads from and writes to one InfluxDB database.
- Logic is compact Python with minimal dependencies.
- Triggers run on simple intervals or cron schedules.
- Cross-system DAGs are unnecessary.
- Fewer deployment and operational components are preferred.

Do not add an external scheduler just to invoke a plugin that already has an internal schedule. Avoid running two schedulers for the same aggregate, which can cause double processing.

### 7.3. Quick Selection Table

| Requirement | Suggested Choice |
| --- | --- |
| Aggregate every 5 minutes from one table | Processing Engine |
| Generate a morning report from InfluxDB data | Processing Engine if logic is small; external scheduler if delivery/reconciliation is needed |
| Run ETL across InfluxDB, PostgreSQL, and REST APIs | External scheduler |
| Backfill 90 days by partition | External scheduler or checkpointed batch workflow |
| Small Python plugin for deadman monitoring | Processing Engine |
| DAG with dependencies, SLAs, retries, and approvals | Airflow/Argo or equivalent orchestrator |
| Cloud with only preinstalled scheduled plugins | Cloud scheduled trigger |
| Cloud needing custom plugins not permitted on the service | External scheduler calling query/write APIs |

---

## 8. Using InfluxDB 3 APIs with an External Scheduler

### 8.1. Querying via the SQL API

InfluxDB 3 Core and Enterprise provide the SQL endpoint:

~~~http
POST /api/v3/query_sql
Authorization: Bearer <DATABASE_TOKEN>
Content-Type: application/json

{
  "db": "factory",
  "format": "json",
  "q": "SELECT host, AVG(cpu_usage) AS avg_cpu FROM cpu WHERE time >= TIMESTAMP '2026-12-06T08:00:00Z' AND time < TIMESTAMP '2026-12-06T08:05:00Z' GROUP BY host"
}
~~~

Schedulers can call the API with an HTTP client or curl:

~~~bash
curl --request POST \
  "https://INFLUX_HOST/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "factory",
    "format": "json",
    "q": "SELECT host, AVG(cpu_usage) AS avg_cpu FROM cpu WHERE time >= TIMESTAMP '\''2026-12-06T08:00:00Z'\'' AND time < TIMESTAMP '\''2026-12-06T08:05:00Z'\'' GROUP BY host"
  }'
~~~

In real applications, use parameterized queries or generate timestamps from validated datetime objects. Never concatenate raw user input into SQL.

### 8.2. Writing Results via the Line Protocol API

The native v3 write endpoint is **/api/v3/write_lp**. Example writing an aggregate point:

~~~bash
curl --request POST \
  "https://INFLUX_HOST/api/v3/write_lp?db=factory&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'cpu_5m,host=edge-01 avg_cpu=34.2,sample_count=300i 1796040960000000000'
~~~

Key details:
- Timestamp in the example is nanosecond epoch.
- **precision=nanosecond** explicitly declares the unit.
- **accept_partial=false** rejects the entire batch if any line is invalid.
- HTTP 204 indicates success.
- With the default **accept_partial=true**, the server may write valid lines and return 400 for rejected lines; the scheduler must handle partial writes.

Do not assume a failing batch wrote zero lines when using the default partial-write mode.

### 8.3. Lifecycle of an External Job

An external job should execute:

1. Receive scheduled execution time from the scheduler.
2. Compute fixed `start`/`stop` for that run.
3. Query InfluxDB via **/api/v3/query_sql**.
4. Validate response and row count.
5. Format results into line protocol.
6. Write via **/api/v3/write_lp**.
7. Verify response and persist run status/checkpoint in durable storage.
8. Emit metrics/logs to the scheduler or monitoring system.

Do not recompute against a fresh current timestamp at each step. On retry, preserve the original run's window bounds.

### 8.4. External Scheduler Example as a Kubernetes CronJob

Example 5-minute schedule configuration:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: influxdb-cpu-rollup
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 120
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 3
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: rollup
              image: registry.example.com/telemetry/rollup:1.0.0
              env:
                - name: INFLUX_HOST
                  value: "https://INFLUX_HOST"
                - name: INFLUX_TOKEN
                  valueFrom:
                    secretKeyRef:
                      name: influxdb-job-token
                      key: token
                - name: INFLUX_DATABASE
                  value: "factory"
~~~

Key fields:
- **timeZone**: sets the timezone for the Kubernetes CronJob schedule; requires a Kubernetes version supporting this field.
- **concurrencyPolicy: Forbid**: skips creating a new job if the previous job from the same CronJob is still running.
- **startingDeadlineSeconds**: limits how late a missed schedule can still be started.
- **backoffLimit**: limits Job retries.

This is an external orchestration example, not an InfluxDB configuration. The script inside the container must still manage window bounds, late data, and idempotency.

---

## 9. Handling Late-Arriving Data and Backfills

### 9.1. Do Not Aggregate Right at the Boundary If Sources Have Lag

Suppose sensors normally send every minute, but a gateway can drop offline and flush 10 minutes late. If a job runs right when the window closes, some data has not yet arrived.

Set a grace period:
- Data window: `[10:00, 10:05)`.
- Processing start time: `10:10`.
- The job queries the closed window after waiting for late telemetry.

Base the grace period on the observed ingest lag distribution rather than picking an arbitrary number.

### 9.2. Using Watermarks or Checkpoints

A watermark is the mark indicating data prior to that timestamp is considered complete under system policy.

A checkpoint should record at least:
- Job name and logic version.
- Window `start` and `stop`.
- Scheduled time.
- Start/finish timestamps.
- `success`/`failed` status.
- Rows read and points written.
- Run ID and error details.

In the Processing Engine, **influxdb3_local.cache** preserves state between invocations, but the cache is cleared on server restart. Do not rely on the cache as a durable checkpoint if recovery across restarts is required. Persist checkpoints in a dedicated table or in the external scheduler's metadata store.

### 9.3. Backfills Should Not Share the Regular Schedule

Backfills typically:
- Process many historical windows.
- Have long runtimes.
- Can compete for CPU/RAM and query slots with real-time workloads.
- Require checkpoints to resume from the last successful window.

Separate backfills into a dedicated job, cap concurrency, and clearly record output versions. Do not enable a second trigger writing the same output identity without coordination.

### 9.4. Handling Corrected Aggregates

If late data arrives after a window was marked complete, define a policy:
- Drop data arriving past cutoff.
- Reopen the window and recompute.
- Write a new correction/version.
- Emit to a correction table for downstream merging.

In InfluxDB 3 Core, duplicate points with the same table, tag set, and timestamp do not guarantee the newly written field value wins. Therefore, when recomputing an aggregate produces a different value, do not rely on duplicate point writes to update the value. Design explicit versioning/correction or a controlled data-rebuild process.

---

## 10. Product-Specific Notes for InfluxDB 3

### 10.1. Core

Core includes the embedded Processing Engine. A plugin directory must be configured; with Docker and DEB/RPM packages, the Processing Engine is typically enabled by default.

Core suits compact scheduled plugins running inside the same server and reading/writing via the internal API. When a plugin needs dependencies, install them in the managed plugin environment; do not assume the host's Python environment is automatically the plugin environment.

### 10.2. Enterprise

Enterprise shares a similar Processing Engine with Core. For clusters, InfluxData recommends a dedicated process node so plugins do not compete with ingest and query nodes for CPU/RAM.

Standalone process nodes require Enterprise 3.12.0 or later per documentation. Process nodes run triggers and route queries/writes via the internode protocol:
- Queries execute on query nodes.
- Writes and logs are forwarded to ingest nodes.
- Nodes share the object store, cluster ID, and license.

For Enterprise clusters, verify the exact version before offloading plugins to a standalone process node.

### 10.3. Cloud

InfluxDB 3 Cloud is a managed service and does not run user-managed servers with `serve`. Cloud CLI documentation restricts triggers:
- Allows **every:** and **cron:**.
- Disallows **table:**, **all_tables**, or **request:** triggers.
- Disallows uploading custom plugins or fetching plugins via the **gh:** prefix.
- Allows only preinstalled plugins on the service.
- Package installation is disabled.

Therefore, Cloud suits preinstalled scheduled plugins. If custom plugins cannot be deployed to Cloud, use an external scheduler calling query/write APIs.

### 10.4. Do Not Confuse with InfluxDB 2 Tasks

InfluxDB 2 Tasks use Flux scripts and task options such as **every**, **cron**, and **offset**. That mechanism belongs to InfluxDB 2 / InfluxDB Cloud TSM.

With InfluxDB 3, use:
- Processing Engine scheduled Python triggers; or
- An external scheduler calling SQL/InfluxQL APIs and the write API.

Do not take an InfluxDB 2 Flux **option task** example and assume it runs verbatim in InfluxDB 3 Core.

---

## 11. Monitoring and Error Handling

### 11.1. Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| Scheduled invocation count | Number of times the job was triggered |
| Success/failure count | Completion rate |
| Duration | Execution time relative to interval |
| Window lag | Gap between latest processed data and current time |
| Input rows | Input rows per window |
| Output points | Aggregate points written |
| Retry count | Number of invocation/job retries |
| Last successful window | Most recent completed window |
| Duplicate/correction count | Number of times outputs required correction |

### 11.2. Processing Engine Logs

Querying logs:

~~~sql
SELECT
    event_time,
    trigger_name,
    log_level,
    log_text
FROM system.processing_engine_logs
WHERE event_time >= now() - INTERVAL '1 day'
ORDER BY event_time DESC;
~~~

Logs are stored in the trigger's database as well as in the `_internal` database to view logs across triggers. Documented standard columns are `event_time`, `trigger_name`, `log_level`, and `log_text`. Filter by trigger, time range, and log level to find plugin errors.

### 11.3. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Trigger does not run | Processing Engine not enabled or trigger disabled | Check plugin directory, trigger state, and logs |
| Plugin fails to load | Wrong path, missing entry point, or missing dependency | Test plugin, check plugin-dir and package environment |
| Query returns empty | Wrong time window, timezone, or source table | Log `start`/`stop` and inspect raw data |
| Aggregate period shifted | Used current run time instead of scheduled time | Compute window from schedule time/watermark |
| Two runs write same data | Overlapping jobs or retries | Use serial execution, stable windows, and idempotency |
| Late data missing | Grace period too short | Measure ingest lag, increase grace, or add backfill |
| Trigger disabled after error | `error_behavior=disable` configured | Fix root cause, test, then re-enable |
| Jobs queue up or slow down | Runtime exceeds cadence, insufficient concurrency/resources | Optimize query, lengthen cadence, or move to external scheduler |
| Cloud rejects custom plugin | Cloud allows only preinstalled plugins and scheduled triggers | Use built-in plugins or an external scheduler |
| Query API succeeds yet write fails | Token lacks write permission, bad payload, or schema mismatch | Check token, line protocol, and response body |

### 11.4. Handling a Failed Run

1. Record trigger/job name and scheduled time.
2. Identify the exact `start`/`stop` used.
3. Verify whether the input query returned data.
4. Inspect write logs/responses.
5. Determine whether partial writes occurred.
6. Keep the exact window bounds on retry.
7. Rerun only after understanding how far outputs were written.
8. Mark the checkpoint complete after verifying output.

Do not mark a window complete simply because the scheduler launched the process. Success must be grounded in query, write, and output verification.

---

## 12. Hands-On Lab: Choosing a Schedule and Aggregating Hourly Data

Assume database **factory** has:
- Table **cpu**, tag **host**, field **cpu_usage**.
- Destination table **cpu_hourly**, tag **host**, fields **avg_cpu**, **sample_count**.
- Sensor data arrives up to 10 minutes late.

### Step 1 — Choose the Mechanism

If you only query and write aggregates within the same database, choose the Processing Engine. If you must also generate PDF reports and send them to an ERP system, choose an external scheduler to orchestrate multiple steps.

Explain why two schedulers should not run the same job concurrently.

### Step 2 — Choose the Window

Select a one-hour window and wait 10 minutes after the hour ends. Use a half-open interval:

- Start: top of the hour.
- Stop: top of the next hour.
- Query selects only `time >= start` and `time < stop`.

Do not use **BETWEEN** if adjacent windows must join without overlapping endpoints.

### Step 3 — Write SQL

~~~sql
SELECT
    host,
    AVG(cpu_usage) AS avg_cpu,
    COUNT(*) AS sample_count
FROM cpu
WHERE
    time >= TIMESTAMP '2026-12-06T08:00:00Z'
    AND time < TIMESTAMP '2026-12-06T09:00:00Z'
GROUP BY host;
~~~

Compare sample counts and averages against raw data.

### Step 4 — Create the Schedule

If using the Processing Engine, you can use **every:1h** or an hourly cron. If using an external scheduler, configure UTC timezone and prevent overlapping runs.

Design the grace period so the job runs 10 minutes after the window closes.

### Step 5 — Write Output and Verify

Write output to **cpu_hourly** with start-of-window timestamps. Re-query to confirm each host has exactly one result for that hour.

If the job reruns:
- The exact same window bounds must be preserved.
- Check whether the output point already exists.
- Do not rely on duplicate writes to update changed aggregates.
- Emit corrections/versions according to your chosen policy.

### Step 6 — Simulate Failures and Late Data

- Run the job on an empty window.
- Run the job with late-arriving data.
- Simulate a write failure after the query succeeds.
- Retry the same window and verify output is not duplicated.
- Check checkpoints after restarting the worker/server.

### Completion Criteria

- [ ] Distinguish the Processing Engine from external schedulers.
- [ ] Select an appropriate `every` or `cron` schedule.
- [ ] Write a 6-field cron trigger specification.
- [ ] Build a scheduled plugin implementing `process_scheduled_call`.
- [ ] Query/write via the internal API or HTTP API.
- [ ] Handle timezones and `schedule_time` correctly.
- [ ] Design half-open windows and grace periods.
- [ ] Implement retries without assuming exactly-once execution.
- [ ] Implement durable checkpoints and a backfill strategy.
- [ ] Accurately state Cloud scheduled-trigger limits and Enterprise cluster architecture.

---

## 13. Production Checklist

### Architecture Selection

- [ ] Does the job depend solely on InfluxDB or orchestrate multiple systems?
- [ ] Is the Processing Engine enabled with a plugin directory?
- [ ] If using an Enterprise cluster, have process nodes and version requirements been reviewed?
- [ ] If using Cloud, are plugins preinstalled and trigger types supported?
- [ ] Are two schedulers prevented from triggering the same job unintentionally?

### Schedule and Timezone

- [ ] Choose `every` for cadence and `cron` for calendar schedule points.
- [ ] Use 6-field cron for the Processing Engine.
- [ ] Verify duration units and the one-year limit.
- [ ] Remember `schedule_time` is a naive datetime in the server's local timezone.
- [ ] Convert `start`/`stop` explicitly to UTC.
- [ ] Test DST if schedules follow local regional time.

### Reliability and Correctness

- [ ] Window bounds stay stable on retries.
- [ ] Use start-inclusive, stop-exclusive bounds.
- [ ] Grace period matches measured ingest lag.
- [ ] Durable checkpoints exist; do not rely solely on plugin in-memory cache.
- [ ] Defined `error_behavior` and `run_async`.
- [ ] Do not treat retries as exactly-once.
- [ ] Output has stable identity and a correction/version strategy.
- [ ] Backfills are isolated and resource-bounded.

### Observability and Security

- [ ] Logs, success/failure counts, duration, and last successful window are tracked.
- [ ] Alerts fire when window lag or job failures cross thresholds.
- [ ] Tokens carry only necessary query/write permissions.
- [ ] Secrets are not hard-coded in plugins or scheduler manifests.
- [ ] Query and write API responses are validated.
- [ ] Batch writes explicitly handle partial writes and schema errors.

**Remember:** The Processing Engine fits compact Python scheduled plugins closely tied to InfluxDB data; external schedulers fit multi-system workflows with dependencies, backfills, and centralized job management. Whichever you choose, compute windows from stable schedule marks, wait for late data with a grace period, persist durable checkpoints, and design idempotent retries. A successfully invoked trigger does not guarantee aggregates were written and verified.

## Official References

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — plugins, triggers, `every`/`cron` schedules, CLI, and HTTP API.
2. [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/) — creating triggers, trigger settings, 6-field cron, intervals, retries, and concurrency.
3. [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — `process_scheduled_call`, `schedule_time`, `query`, `write`, `cache`, `LineBuilder`, and logging.
4. [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/) — enabling the Processing Engine and creating plugins.
5. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — `plugin-dir` and Processing Engine configuration.
6. [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/) — `system.processing_engine_logs` table and log columns.
7. [InfluxDB 3 Enterprise — Processing engine](https://docs.influxdata.com/influxdb3/enterprise/plugins/) — scheduled plugins, report generation, and health checks.
8. [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/) — process node architecture and Enterprise 3.12+ requirements.
9. [InfluxDB 3 Cloud — influxdb3 CLI](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/) — Cloud restrictions on preinstalled plugins and scheduled triggers.
10. [InfluxDB 3 Core — Query data API](https://docs.influxdata.com/influxdb3/core/api/query-data/) — SQL and InfluxQL endpoints.
11. [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — line protocol endpoint, precision, partial writes, and responses.
12. [InfluxDB 3 Core — All API endpoints](https://docs.influxdata.com/influxdb3/core/api/all-endpoints/) — listing of query, write, and Processing Engine endpoints.
