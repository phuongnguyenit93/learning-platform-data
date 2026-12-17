# Parameterizing and Reusing Tasks Using InfluxDB 2.x-Appropriate Mechanisms

> **Chapter:** Scheduled Aggregation. **Scope:** Designing configurable and reusable Flux tasks in InfluxDB OSS 2.x. This lesson focuses on four layers: task options controlling execution schedules; Flux variables configuring source, destination, and business conditions; Flux functions encapsulating repeated processing logic; and templates/cloning or version-controlled Flux files to generate multiple similar tasks. The final section distinguishes InfluxDB Cloud (TSM) Invokable Scripts and `scriptParameters`, as these are not capabilities of InfluxDB OSS 2.x.

## 1. Why Parameterize Tasks?

A monitoring system may need to aggregate CPU hourly across many hosts, aggregate temperature every 5 minutes across multiple plants, or write results to different buckets per environment. If every task contains an almost identical copy of Flux code, changing a measurement, field, bucket, or aggregation period forces operators to edit many scripts.

Parameterization separates deployment-specific values from processing logic. Reuse applies a single transformation consistently across multiple tasks. In InfluxDB OSS 2.x, it is important to use the right mechanisms:

- **Task options** (`name`, `every`, `cron`, `offset`) describe the name and schedule. Scripts can read these values through the `task` record.
- **Flux variables** at the top of the script hold business settings such as bucket, measurement, field, host, aggregation window, and destination bucket.
- **Flux functions** encapsulate filtering or transformation logic so it can be called repeatedly within the same script.
- **Task templates and Clone** in the UI help create separate tasks from an existing pattern.
- **Flux files in source control** allow maintaining one source template to generate or deploy multiple tasks with different configurations.

Important note: InfluxDB OSS 2.x has no mechanism to pass arbitrary parameter objects into each task run like InfluxDB Cloud (TSM)'s `scriptParameters`. Do not confuse task options with business parameters, and do not copy Cloud examples into OSS.

### Learning Objectives

After this lesson, you can:

- Distinguish task options from Flux configuration variables.
- Use `task.every` to set a time range matching the execution period.
- Use `task.offset` to wait for late data while still processing the scheduled window.
- Create parameterized Flux functions to reuse filtering and aggregation logic.
- Create multiple OSS tasks from Flux files, API calls, or UI templates/cloning.
- Manage per-environment settings without repeatedly editing processing logic.
- Recognize that Invokable Scripts and `scriptParameters` are InfluxDB Cloud (TSM) features.

## 2. Task Model in InfluxDB OSS 2.x

A task in InfluxDB 2.x is a Flux script scheduled to fetch data, transform it, and write results or perform another action. A task typically has four parts:

1. Task options: name and schedule.
2. Data source: bucket, time range, and filters.
3. Processing: aggregate, map, join, or other transformations.
4. Destination: bucket/measurement or other output.

Minimal example:

```flux
option task = {
    name: "downsample_cpu_hourly",
    every: 1h,
    offset: 5m,
}

from(bucket: "telegraf")
    |> range(start: -task.every)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
    |> to(bucket: "cpu_hourly", org: "operations")
```

The task runs every hour, waits an extra 5 minutes for late data to be written, processes the scheduled one-hour window, and aggregates into 5-minute buckets.

Not every task needs `offset`; if the data source arrives on time, you can set `offset: 0m` or omit the property.

## 3. Task Options: Parameterizing the Schedule

### 3.1. Supported Task Options

In InfluxDB OSS 2.x, task options include:

| Option | Type | Meaning |
|---|---|---|
| `name` | String | Task name, required |
| `every` | Duration | Periodic repeat interval |
| `cron` | String | Cron expression in system time |
| `offset` | Duration | Delays execution after the scheduled time arrives |

`every` and `cron` are mutually exclusive; at least one of the two must be declared. `offset` is optional.

Example running every 15 minutes:

```flux
option task = {
    name: "temperature_rollup_15m",
    every: 15m,
}
```

Example running at the top of each hour via cron:

```flux
option task = {
    name: "temperature_rollup_hourly",
    cron: "0 * * * *",
}
```

Cron is evaluated in the server's system time. When a fixed local-time schedule is needed, check the host timezone and test daylight saving time behavior; do not assume cron automatically uses the browser timezone.

### 3.2. Using task.every as the Time Range

InfluxDB exposes task options in the `task` record, so scripts can reference `task.every`:

```flux
option task = {
    name: "cpu_rollup_hourly",
    every: 1h,
}

from(bucket: "telegraf")
    |> range(start: -task.every)
```

If `task.every` is `1h`, `range(start: -task.every)` equals `range(start: -1h)`. When you change the schedule to `30m`, the time range automatically adjusts without editing additional literals in the script.

This is the most important way to reuse task options: the same schedule variable governs both execution frequency and the width of data read.

`every` does not always equal the aggregate window width. For example, a task running hourly while aggregating into 5-minute windows:

```flux
option task = {
    name: "cpu_rollup_5m_each_hour",
    every: 1h,
}

from(bucket: "telegraf")
    |> range(start: -task.every)
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

Task option `every` controls run cadence and time range; `aggregateWindow(every: 5m)` sets output resolution.

### 3.3. Using offset for Late-Arriving Data

`offset` delays execution while preserving the original scheduled time range. Example:

```flux
option task = {
    name: "sensor_rollup_hourly",
    every: 1h,
    offset: 10m,
}
```

The task runs 10 minutes past the top of the hour, yet `range(start: -task.every)` still references the scheduled one-hour window rather than sliding 10 minutes closer to the present.

Use `offset` when:

- Gateways/edge devices send data slowly.
- Telegraf buffers or flushes batches off-beat.
- The data source has a known ingest latency.

`offset` does not guarantee all late data has arrived. If latency can exceed `offset`, design a separate backfill/reprocessing procedure or increase `offset` after measuring actual arrival times.

### 3.4. Task Options Are Not Arbitrary Business Parameters

`task.every` and `task.offset` are values of task options. They do not create variables like `sourceBucket`, `hostName`, `measurementName`, or `threshold`. Business values must be declared as Flux variables inside the script or supplied through a platform-specific mechanism.

| Requirement | Mechanism in OSS 2.x |
|---|---|
| Change execution schedule | `every` or `cron` |
| Delay to wait for data | `offset` |
| Reuse scheduled time range | `task.every` |
| Change bucket/measurement/host/field | Flux variables in script |
| Reuse filter/aggregation logic | Flux functions |
| Create another task from a template | UI template/clone or Flux files |
| Pass params object when creating task via API | Not available in OSS 2.x task API |

## 4. Flux Variables: Configuring Business Settings

### 4.1. Centralizing Configuration Declarations

Place frequently changed values at the top of the script:

```flux
sourceBucket = "telegraf"
destinationBucket = "cpu_rollups"
measurementName = "cpu"
fieldName = "usage_user"
hostName = "server-01"
windowEvery = 5m
```

Then use those variables in subsequent steps:

```flux
from(bucket: sourceBucket)
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == measurementName and
        r._field == fieldName and
        r.host == hostName
    )
    |> aggregateWindow(every: windowEvery, fn: mean, createEmpty: false)
    |> to(bucket: destinationBucket, org: "operations")
```

When deploying for another host, change `hostName` and the task name; when changing source/destination, update the bucket variables. The pipeline logic remains unchanged.

### 4.2. Variables Are Part of the Saved Script

In OSS 2.x, these variables live inside the Flux script. When creating a task, the server stores that script. They do not automatically become runtime parameters that can be overridden by sending JSON on each task run.

If you want to run the same logic for three hosts:

- Create three independent tasks from the same file/template.
- Give each copy its own `name` and `hostName`.
- Each task can share the same `every`, `offset`, buckets, and aggregation.
- Monitor the status and schedule of each task independently.

Do not use a single task expecting to pass a different `hostName` on each scheduled run in InfluxDB OSS 2.x.

### 4.3. Avoid Ad-Hoc String Concatenation

If generating Flux from an external script, use controlled templating:

- Restrict buckets, measurements, fields, and hosts to an allowlist of valid configs.
- Escape Flux strings according to syntax before rendering scripts.
- Never concatenate raw user input directly into Flux expressions.
- Keep templates and configuration files in source control.
- Validate rendered scripts before submitting them to InfluxDB.

Flux string literals use double quotes; values containing double quotes or escape characters must be handled properly. Do not treat shell string substitution as safe parameter binding.

## 5. Flux Functions: Encapsulating Reusable Logic

### 5.1. Creating a Parameterized Function

Flux supports user-defined functions. For pipelines, use a first parameter of the form `tables=<-` to receive the stream from the pipe-forward operator:

```flux
filterTarget = (tables=<-, measurementName, fieldName, hostName) =>
    tables
        |> filter(fn: (r) =>
            r._measurement == measurementName and
            r._field == fieldName and
            r.host == hostName
        )
```

This function takes three configuration values and a table stream. It encapsulates only the filtering logic; source, time range, aggregation, and destination remain controlled by the task.

Calling the function in a pipeline:

```flux
from(bucket: sourceBucket)
    |> range(start: -task.every)
    |> filterTarget(
        measurementName: measurementName,
        fieldName: fieldName,
        hostName: hostName,
    )
```

### 5.2. Encapsulating the Aggregation Step

You can create a separate function to reuse the `aggregateWindow` configuration:

```flux
rollup = (tables=<-, windowEvery, aggregateFn) =>
    tables
        |> aggregateWindow(
            every: windowEvery,
            fn: aggregateFn,
            createEmpty: false,
        )
```

Calling the function:

```flux
from(bucket: sourceBucket)
    |> range(start: -task.every)
    |> filterTarget(
        measurementName: measurementName,
        fieldName: fieldName,
        hostName: hostName,
    )
    |> rollup(windowEvery: windowEvery, aggregateFn: mean)
```

The function accepts `aggregateFn` as a function value. You can pass `mean`, `max`, `min`, or any function compatible with the data type and business requirements.

### 5.3. Reuse Scope of a Function

A function defined at the top of a script can be called multiple times within that script. It does not automatically become a shared module across independent tasks just because they share the same name.

To share code across multiple OSS tasks:

- Keep a template Flux file in source control and generate task variants from configuration.
- Use UI templates or task cloning to initialize similar resources.
- If your organization has a build/deploy pipeline, render `.flux` files from a template and per-environment config sets.

Do not assume the OSS task engine dynamically loads an arbitrary function file from the filesystem on each run. A task is stored as a Flux script; runtime code must exist within the script or in a Flux package supported by the runtime.

## 6. Complete Example: One Downsampling Pattern for Multiple Hosts

### 6.1. Sample Flux Script

File `downsample-cpu.flux`:

```flux
// Task options: schedule and data window.
option task = {
    name: "downsample_cpu_server_01",
    every: 1h,
    offset: 5m,
}

// Business configuration: varies per task/environment.
sourceBucket = "telegraf"
destinationBucket = "cpu_rollups"
measurementName = "cpu"
fieldName = "usage_user"
hostName = "server-01"
windowEvery = 5m

// Reusable filter.
filterTarget = (tables=<-, measurementName, fieldName, hostName) =>
    tables
        |> filter(fn: (r) =>
            r._measurement == measurementName and
            r._field == fieldName and
            r.host == hostName
        )

// Reusable aggregation.
rollup = (tables=<-, windowEvery, aggregateFn) =>
    tables
        |> aggregateWindow(
            every: windowEvery,
            fn: aggregateFn,
            createEmpty: false,
        )

// Task pipeline.
from(bucket: sourceBucket)
    |> range(start: -task.every)
    |> filterTarget(
        measurementName: measurementName,
        fieldName: fieldName,
        hostName: hostName,
    )
    |> rollup(windowEvery: windowEvery, aggregateFn: mean)
    |> to(bucket: destinationBucket, org: "operations")
```

This task runs hourly, waits 5 minutes for late data, reads the last hour, filters field `usage_user` for host `server-01`, takes the mean over 5-minute windows, and writes to bucket `cpu_rollups`.

`to()` writes results in Flux schema (`_time`, `_measurement`, `_field`, `_value`, plus preserved tags). Ensure the destination bucket exists and the task has write permissions to it.

### 6.2. Creating a Task from a File via CLI

With InfluxDB OSS 2.x:

```bash
influx task create \
  --org operations \
  --file ./downsample-cpu.flux
```

The CLI uses the host, organization, and token from the active config or CLI environment variables. If unconfigured, pass `--host`, `--org`/`--org-id`, and `--token` per the CLI guide.

### 6.3. Creating a Task via OSS 2.x API

Endpoint `POST /api/v2/tasks` accepts raw Flux in the `flux` property:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/tasks" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "orgID": "ORG_ID",
    "status": "active",
    "description": "Downsample CPU usage_user for server-01 every hour",
    "flux": "option task = {name: \"downsample_cpu_server_01\", every: 1h, offset: 5m}\n\nsourceBucket = \"telegraf\"\ndestinationBucket = \"cpu_rollups\"\nmeasurementName = \"cpu\"\nfieldName = \"usage_user\"\nhostName = \"server-01\"\nwindowEvery = 5m\n\nfilterTarget = (tables=<-, measurementName, fieldName, hostName) => tables |> filter(fn: (r) => r._measurement == measurementName and r._field == fieldName and r.host == hostName)\n\nfrom(bucket: sourceBucket) |> range(start: -task.every) |> filterTarget(measurementName: measurementName, fieldName: fieldName, hostName: hostName) |> aggregateWindow(every: windowEvery, fn: mean, createEmpty: false) |> to(bucket: destinationBucket, org: \"operations\")"
  }'
```

`ORG_ID` is the instance's actual organization ID. The body uses `flux`, `orgID`, `status`, and `description`; the OSS API does not accept `scriptID` or `scriptParameters`.

In production, keep Flux in files and use a controlled deployment workflow rather than manually maintaining a very long JSON string.

## 7. Creating Multiple Tasks with Different Configurations

### 7.1. Using the Same Template for Multiple Hosts

To create a task for `server-02`, copy the sample file and change:

```flux
option task = {
    name: "downsample_cpu_server_02",
    every: 1h,
    offset: 5m,
}

hostName = "server-02"
```

Keep the remaining variables and both functions unchanged. Create the new task:

```bash
influx task create \
  --org operations \
  --file ./downsample-cpu-server-02.flux
```

The result is two independent tasks, each with its own name, host configuration, status, and execution schedule.

### 7.2. Using the Task UI and Clone

In the InfluxDB UI:

1. Open **Tasks**.
2. Locate the task to reuse.
3. Choose the **Clone** action.
4. Change the task name and corresponding Flux variables.
5. Verify schedule, source/destination buckets, and permissions.
6. Save the new task and check the first run.

You can also create tasks from templates under **Settings > Templates**, open the template's Resources list, and select the task to use.

Cloning creates an independent task; changing the original task's code does not automatically update the clone. If many tasks must stay synchronized, manage files/templates externally and redeploy tasks to the same version.

### 7.3. Managing Flux Files in Source Control

A simple repository layout:

```text
tasks/
  templates/
    downsample-cpu.flux.tmpl
  environments/
    dev.json
    staging.json
    production.json
  generated/
    dev/
    staging/
    production/
```

Templates hold logic and controlled placeholders; JSON files hold per-environment values; a deployment pipeline renders `.flux` files, validates them, and invokes the CLI/API to create or update tasks.

Benefits:

- Processing logic has a single source of truth.
- Per-environment configurations are reviewed separately.
- Changes can be diffed and rolled back.
- Reduces the risk of editing the wrong bucket/host when creating many tasks.

External template files are an operations workflow; they are not a built-in runtime parameter feature of the OSS 2.x task engine.

## 8. InfluxDB Cloud (TSM): Invokable Scripts and scriptParameters

### 8.1. Cloud-Specific Capability

InfluxDB Cloud (TSM) supports Invokable Scripts. Scripts are created separately via `/api/v2/scripts` and can accept runtime parameters via a `params` object. A task can reference a script by `scriptID` and pass values via `scriptParameters`.

This is a true runtime parameterization mechanism, distinct from hard-coded variables inside OSS Flux scripts.

### 8.2. Flux Script Using params

Example Cloud script referencing parameters:

```flux
from(bucket: params.sourceBucket)
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == params.measurementName and
        r._field == params.fieldName
    )
```

When invoking the script, the request sends a `params` object containing all matching keys. If any parameter referenced by the script is missing, InfluxDB returns an invalid parameters error.

### 8.3. Creating a Cloud Task from a Script ID

Illustrative request body for Cloud TSM:

```json
{
  "name": "downsample_cpu",
  "every": "1h",
  "scriptID": "SCRIPT_ID",
  "scriptParameters": {
    "sourceBucket": "telegraf",
    "measurementName": "cpu",
    "fieldName": "usage_user"
  },
  "status": "active",
  "description": "Downsample CPU data using a reusable script"
}
```

Tasks call the same script while passing different parameter sets for each task.

### 8.4. Do Not Mix the Two Task Declaration Modes

The Cloud task API accepts either `flux` or `scriptID`:

- When using `flux`, send raw Flux containing task options and the query.
- When using `scriptID`, you may pass `scriptParameters`.
- Do not send both `flux` and `scriptID`/`scriptParameters` in the same task request.

CLI flags `--script-id` and `--script-params` are documented as **InfluxDB Cloud only**. Invokable Scripts are also Cloud only. Do not use these examples for InfluxDB OSS 2.x.

## 9. Managing and Inspecting Tasks

### 9.1. Listing Tasks

CLI:

```bash
influx task list
```

API:

```bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks?org=operations&status=active" \
  --header "Authorization: Token $INFLUX_TOKEN"
```

The listing verifies task ID, name, status, and schedule. A task can be set to `inactive` to stop its schedule and prevent manual runs; set to `active` to re-enable execution.

### 9.2. Manual Test Runs

You can request an immediate task run via:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs" \
  --header "Authorization: Token $INFLUX_TOKEN"
```

A manual run does not alter the periodic schedule. It can run concurrently with the existing schedule, so check whether the task writes to the same destination/time range before triggering a test run.

### 9.3. Viewing Logs and Run Status

After creating a task:

- Verify the task is `active`.
- Check `lastRunStatus`, `lastRunError`, and the latest run time.
- Open run logs to check for Flux compile errors, bucket read/write permissions, or function errors.
- Verify the destination bucket has points in the expected time range.

InfluxDB does not guarantee a task always starts at the exact scheduled second. If a task is slow or misses a schedule, use run history/logs to diagnose instead of assuming missing aggregated data is caused by the Flux filter.

### 9.4. Updating a Task

When changing Flux code or schedule:

- Inspect the rendered Flux file.
- Update the task via UI, CLI, or API.
- Verify the task remains `active`.
- Re-check the schedule and destination.

The update task API cancels old queued scheduled runs when applying changes. Account for this in deployment procedures and inspect run history after updating.

## 10. Correctness When Reusing Tasks

### 10.1. Time Range Must Match the Schedule

If a task runs hourly yet uses `range(start: -24h)`, every run re-reads 24 hours. This can be useful for recomputation, but it increases load and risks rewriting aggregated data repeatedly.

When the goal is processing each new window, typically use:

```flux
range(start: -task.every)
```

If intentionally reading wider to handle late data, define the overlap and write semantics so repeated runs do not skew metrics.

### 10.2. Offset Is Not an Arbitrary Lookback

`offset` is an execution delay relative to the schedule. It does not replace `range()` and does not widen the window. For example, `every: 1h, offset: 10m` is an hourly task executed 10 minutes late to wait for data.

If you need to re-read 2 hours to absorb late data, express that explicitly in the query and design duplicate handling; do not assume a 10m offset turns the range into 1h10m.

### 10.3. Separating Schedule, Source, Transform, and Destination

A good template cleanly separates:

| Layer | Examples | When Does It Change? |
|---|---|---|
| Schedule | `every`, `offset` | SLAs and data latency |
| Source | `sourceBucket`, `measurementName`, `hostName` | Environment or ingest source |
| Transform | `filterTarget`, `rollup`, `aggregateFn` | Aggregation business logic |
| Destination | `destinationBucket`, `org` | Result storage location |

Avoid scattering the same literal value across multiple locations in a script. Centralizing configuration reduces mistakes when cloning or deploying many tasks.

## 11. Common Errors

| Symptom | Cause | Remediation |
|---|---|---|
| `task.every` not recognized | Script run as a regular Flux query, not a task with task options | Verify `option task` and create the task properly |
| Both `every` and `cron` used | The two schedule options are mutually exclusive | Choose one scheduling mechanism |
| Task runs but reads wrong time range | Hard-coded literal instead of `task.every`, or misunderstood offset | Check task options and `range()` |
| Data at end of window is missing | Source delivers later than task run time | Add suitable offset or backfill workflow |
| Cloned task writes to wrong bucket | Renamed task but forgot to change destination variable | Review all config variables before activating |
| Function does not receive stream | Missing `tables=<-` parameter or wrong pipe-forward call | Check Flux function signature and call site |
| `to()` reports missing columns | Pipeline lost `_time`, `_measurement`, `_field`, or `_value` | Check schema after aggregate/map before writing |
| OSS API reports invalid fields | Sent `scriptID` or `scriptParameters` to OSS task API | Use raw `flux`; Invokable Scripts are Cloud TSM only |
| Cloud task reports missing parameter | Script references `params.x` without matching key | Provide full `scriptParameters` |
| Task writes duplicate data | Overlapping time ranges or rerunning same window | Design windowing, timestamps, and rewrite rules deliberately |
| Active task does not run on exact second | Scheduler does not guarantee exact execution timing | Inspect run history and logs; design around time windows |
| Task update drops queued runs | Update API cancels prior scheduled runs | Monitor schedules after deploy and verify next run |

## 12. Reinforcement Exercises

### Exercise 1 — Distinguishing Task Options and Business Variables

In a CPU aggregation task, classify these values: `every = 1h`, `offset = 5m`, `sourceBucket = "telegraf"`, `hostName = "server-01"`, `windowEvery = 5m`.

**Answer:** `every` and `offset` are task options. `sourceBucket`, `hostName`, and `windowEvery` are business variables inside the Flux script.

### Exercise 2 — Using task.every

A task runs every 30 minutes. How wide a range does `range(start: -task.every)` read?

**Answer:** 30 minutes. Changing `every` to `1h` automatically updates the range to one hour.

### Exercise 3 — Choosing offset

Telegraf typically flushes data about 4 minutes past the top of the hour. The task runs hourly. Why might you set `offset: 5m`?

**Answer:** The task waits extra time for data to arrive while still processing the original scheduled window. Measure actual latency; offset does not guarantee data delayed longer than 5 minutes has arrived.

### Exercise 4 — Reusing a Function

A pipeline needs to filter the same measurement, field, and host in two branches. How do you avoid repeating filter logic?

**Answer:** Create a Flux function receiving the stream via `tables=<-` along with measurement/field/host parameters, then call it in both branches.

### Exercise 5 — Three Hosts on OSS 2.x

You need to aggregate CPU separately for `server-01`, `server-02`, and `server-03`. Can you pass three `params` objects into a single OSS task on each scheduled run?

**Answer:** No. The OSS 2.x task API does not have `scriptParameters`. Create three independent tasks from the same template/file, each with its own host variable.

### Exercise 6 — Cloud TSM

When do you use `scriptID` and `scriptParameters`?

**Answer:** When deploying on InfluxDB Cloud (TSM) with Invokable Scripts. Do not use this mechanism for InfluxDB OSS 2.x.

### Exercise 7 — Offset or Range?

A task runs hourly with a 10-minute offset. You want to re-read 3 hours to absorb late data. Can you simply raise `offset` to 3 hours?

**Answer:** No. `offset` only delays execution time; you must design the range/lookback separately and handle overlaps.

### Exercise 8 — Cloning a Task

Does cloning a task create an independent resource or an alias sharing code with the original task?

**Answer:** An independent task. Modifying the original task does not automatically update the clone; a template/source synchronization workflow is needed.

## 13. Reusable Task Design Checklist

- [ ] Determined whether using InfluxDB OSS 2.x or Cloud (TSM).
- [ ] Task options include `name` and exactly one of `every`/`cron`.
- [ ] `offset` chosen based on measured ingest latency.
- [ ] Time range uses `task.every` when matching the schedule window.
- [ ] Bucket, measurement, field, tag filters, and destination grouped into Flux variables.
- [ ] Repeated filter/aggregation logic encapsulated into parameterized functions.
- [ ] Decided whether functions are used within one script or across multiple tasks.
- [ ] For OSS, used Flux files, UI templates/cloning, or external rendering workflows.
- [ ] Did not send `scriptParameters` to OSS `/api/v2/tasks`.
- [ ] For Cloud TSM, used `scriptID` and `scriptParameters` per API; did not mix with `flux`.
- [ ] Verified source read and destination write permissions.
- [ ] Tested query and task in a lab environment before activating in production.
- [ ] Verified time range, output bucket, run status, and task logs.
- [ ] Stored templates/files in source control with a procedure to update clones.

## 14. Takeaways and References

- InfluxDB OSS 2.x tasks are scheduled Flux scripts; basic components are task options, source, transform, and destination.
- Task options include `name`, `every`, `cron`, `offset`; `every` and `cron` are mutually exclusive.
- `task.every` can be referenced inside the script, e.g., `range(start: -task.every)`, keeping schedule and time range aligned.
- `offset` delays execution to wait for late-arriving data while preserving the original time window.
- Flux variables and user-defined functions configure and reuse logic inside a script; they are not runtime parameter objects for OSS tasks.
- OSS 2.x creates tasks with raw Flux via CLI/API; the UI supports templates and cloning. Cloning creates an independent task.
- `scriptID`, Invokable Scripts, and `scriptParameters` are InfluxDB Cloud (TSM) capabilities, not part of the OSS 2.x task API.
- Cloud task requests use either `flux` or `scriptID`; do not combine `flux` with `scriptParameters`.
- The task scheduler does not guarantee starting at the exact scheduled second; inspect run history and logs.

Official Documentation:

1. [InfluxDB OSS 2 — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/) — task structure, task options, using `task.every`, offset, and pipelines.
2. [InfluxDB OSS 2 — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/) — name, every, cron, offset, and schedule constraints.
3. [InfluxDB OSS 2 — Create a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/create-task/) — creating tasks via UI, templates, cloning, CLI, and API.
4. [InfluxDB OSS 2 — influx task create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/task/create/) — creating tasks from raw Flux or files; notes script ID/params as Cloud only.
5. [InfluxDB OSS 2 — Tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/) — request/response schemas and managing tasks via `/api/v2/tasks`.
6. [InfluxDB Cloud (TSM) — API invokable scripts](https://docs.influxdata.com/influxdb/cloud/api-guide/api-invokable-scripts/) — runtime `params` and invoking scripts.
7. [InfluxDB Cloud (TSM) — Tasks API](https://docs.influxdata.com/influxdb/cloud/api/tasks/) — `scriptID`, `scriptParameters`, and restriction against combining with raw `flux`.
8. [Flux — Define custom functions](https://docs.influxdata.com/flux/v0/define-functions/) — user-defined functions, parameters, and pipe-receive operator `tables=<-`.
9. [InfluxDB OSS 2 — aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/) — function signature and passing aggregate functions.
