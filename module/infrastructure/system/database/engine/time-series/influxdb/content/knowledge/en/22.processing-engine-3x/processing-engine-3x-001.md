# The Role of Embedded Python Plugins in InfluxDB 3 Core and Enterprise

> **Chapter:** Processing Engine (3.x). **Scope:** understand why InfluxDB 3 integrates the Python Processing Engine, how plugins and triggers connect, how data is passed to plugins, what plugins can query/write/cache/log, and how deployments differ between single-node Core and Enterprise clusters. Examples use the **telemetry** database, **env_sensor** table, **site**/**device_id** tags, and **temperature_c** field.

The Processing Engine brings part of your application logic close to time-series data. Instead of running every transformation, threshold check, or periodic task in a separate Python service that calls back into the database, InfluxDB 3 can load Python plugins into an embedded runtime and invoke them when a trigger fires. A plugin can receive newly written batches, run on a schedule, or handle HTTP requests; it has an API to run SQL queries, write Line Protocol, log messages, and store temporary state in cache.

The role of a plugin is to extend InfluxDB with data-driven tasks: normalizing incoming data, generating derived metrics, alerting, downsampling, integrating with webhooks, or providing a small business endpoint. Plugins do not replace the storage engine, query engine, or collectors like Telegraf. They form an event- or schedule-triggered processing and automation layer running inside a Python environment managed by InfluxDB.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the Processing Engine as an embedded Python virtual machine inside the InfluxDB 3 process.
2. Distinguish between a plugin, a trigger, a trigger specification, and trigger arguments.
3. Describe the three trigger types: WAL/data-write, scheduled, and HTTP request.
4. Understand when a write trigger runs and why a plugin receives batches rather than a synchronous callback per point.
5. Write the proper `process_writes()`, `process_scheduled_call()`, or `process_request()` entry point.
6. Use the `influxdb3_local` API to run SQL queries, write data, log, and cache.
7. Differentiate between Core running the Processing Engine on a single node and Enterprise separating process nodes in a cluster.
8. Configure the plugin directory, triggers, plugin path, and Python dependencies.
9. Understand synchronous/asynchronous modes and behavior when a plugin fails.
10. Design idempotent plugins, avoid trigger loops, and handle retries safely.
11. Inspect logs, plugin files, and triggers for operations and debugging.
12. Recognize the security boundary: plugins are trusted executable code inside the server process, not a sandbox for arbitrary code.

## 2. What Problem Does the Processing Engine Solve?

### 2.1 Bringing Processing Close to Where Data Is Written

A monitoring system typically has a pipeline:

```mermaid
flowchart LR
    A["Telegraf / applications"] --> B["InfluxDB 3"]
    B --> C["Raw time-series tables"]
    B --> D["Processing Engine"]
    D --> E["Transform / enrich"]
    D --> F["Alert / webhook"]
    D --> G["Aggregate / rollup"]
    D --> H["Custom HTTP endpoint"]
    E --> I["Derived tables"]
    G --> I
    C --> J["SQL queries / dashboards"]
    I --> J
```

If every task lived in an external application, that application would have to detect new data itself, query the database back, manage schedules, store state, and write results. The Processing Engine provides built-in hooks inside InfluxDB to implement suitable tasks without adding a separate orchestration service just to react to incoming data.

### 2.2 Typical Roles

| Role | Example |
|---|---|
| Transformation on ingest | Normalize units, add derived labels, filter out invalid data |
| Derived data generation | Compute secondary metrics, write threshold-exceeded events, create rollups |
| Alerting | Detect temperature or latency exceeding thresholds and send notifications |
| Scheduled tasks | Hourly/daily aggregations, deadman checks, data reconciliation |
| Integration | Call external services, receive webhooks, push events to other systems |
| Custom APIs | Expose small endpoints to query or trigger business logic |

A plugin can query stored data, process the results, and then write new points or call an external system. Processing must still adhere to resource limits, security requirements, and pipeline correctness.

### 2.3 When Should You Use a Plugin?

Use a plugin when the logic is tightly coupled to data in InfluxDB and its trigger timing can be clearly defined. For example, when `env_sensor` receives a new batch, a plugin checks temperature and writes an alert row to a separate table.

If the work requires long-running processing, large-scale parallel execution, multi-service orchestration, or strong process isolation, an external worker/service is usually more appropriate. A plugin is an extension point inside the database; do not turn it into a general-purpose orchestration platform.

## 3. Plugins, Triggers, and the Runtime

### 3.1 What Is a Plugin?

A plugin is a Python file that defines an entry point function with a signature compatible with a trigger type. The file can be a single `.py` module or a multi-module directory.

- The plugin contains the processing logic.
- The trigger binds the plugin to a database and specifies when the plugin runs.
- Trigger arguments pass configuration specific to that trigger binding.
- The Processing Engine loads and invokes the entry point when the trigger fires.

A Python file does not run automatically just by being placed in the plugin directory. There must be a trigger referencing that file.

### 3.2 Trigger Specifications

InfluxDB 3 supports three trigger groups:

| Type | Trigger specification | Entry point |
|---|---|---|
| Data write/WAL | `table:TABLE_NAME` or `all_tables` | `process_writes()` |
| Scheduled | `every:DURATION` or `cron:EXPRESSION` | `process_scheduled_call()` |
| HTTP request | `request:REQUEST_PATH` | `process_request()` |

A trigger specifies the database, plugin path, trigger name, specification, and optional arguments. One plugin can be used by different triggers if its entry point and configuration are compatible.

### 3.3 An Embedded Runtime, Not an Independent Python Process

The Processing Engine runs a Python virtual machine inside the InfluxDB 3 server process. InfluxDB provides bindings through the runtime; plugins do not import native engine APIs directly. When invoking the entry point, the runtime passes the **influxdb3_local** object so the plugin can query, write, log, and manage cache.

This gives plugins direct access to the database and avoids intermediate network hops. In return, plugin code and dependencies become part of the server execution environment. Bugs, excessive CPU/memory consumption, or side effects in a plugin can affect the Processing Engine and other workloads.

## 4. Core and Enterprise: Shared Capabilities and Deployment Differences

### 4.1 Shared Capabilities

Both InfluxDB 3 Core and Enterprise include the Processing Engine with:

- An embedded Python VM.
- Python plugins and triggers.
- Three trigger types: WAL/data-write, scheduled, and HTTP request.
- The `influxdb3_local` API for query, write, log, and cache.
- Plugin directory, dependency management, and trigger configuration mechanisms.

Therefore, many plugins can share source code between Core and Enterprise if they only rely on APIs supported by both editions. When using Enterprise-specific APIs or features, check the specific documentation and version.

### 4.2 InfluxDB 3 Core

Core is a single-node deployment. The Processing Engine runs inside the Core process when enabled via a plugin directory. Docker and DEB/RPM packages currently configure the Processing Engine by default; binary/source builds leave it disabled unless `--plugin-dir` is configured.

Example enabling it when starting the binary:

```bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --plugin-dir ~/.influxdb3/plugins
```

`--plugin-dir` is where the server loads plugins from. For tar archive installations, keep the `python/` directory alongside the directory containing the `influxdb3` binary; the embedded runtime requires these components.

### 4.3 InfluxDB 3 Enterprise

Enterprise can run the Processing Engine in a cluster. The recommended topology is a **standalone process node** with `--mode=process` and `--plugin-dir`. The process node is dedicated to running triggers; it does not ingest business data writes or serve data queries like ingest/query nodes.

Coordination flow in a cluster:

1. The process node reads the WAL of ingest nodes from object storage to receive new batches for write triggers.
2. Scheduled triggers are invoked by the process node according to schedule.
3. Request triggers are served by the process node at the engine's endpoint.
4. `influxdb3_local.query()` sends queries to query nodes.
5. `influxdb3_local.write()` and logs are forwarded to ingest nodes via the internode protocol.

Ingest nodes and query nodes must be configured with `--internode-bind-addr` per the cluster guide. Triggers can be pinned to a process node using `--node-spec`.

### 4.4 Avoiding Duplicate Trigger Runs in a Cluster

By default, `--node-spec all` selects all process nodes. If multiple process nodes are selected, WAL and scheduled triggers can run multiple times for the same event. For tasks that send emails, create tickets, or write derived data, this can produce duplicate side effects.

In a cluster, specify a particular node when you want one process node responsible for the trigger:

```bash
influxdb3 create trigger \
  --host http://process-node:8181 \
  --database telemetry \
  --path env_sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --node-spec "nodes:process-01" \
  env_sensor_alert
```

Replace `process-01` with the actual node ID. Even with a pinned trigger, critical logic should still include idempotency keys or deduplication mechanisms because retries, restarts, and other operational events can still cause a task to execute again.

## 5. Enabling the Processing Engine and Organizing the Plugin Directory

### 5.1 Activation Conditions

The Processing Engine is enabled when **--plugin-dir** or the **INFLUXDB3_PLUGIN_DIR** environment variable is configured. Without this configuration, the Python environment and PyO3 bindings are not initialized, and plugin operations will report that no plugin directory is configured.

| Installation method | Default status per current documentation |
|---|---|
| Docker images | Enabled, typically using `INFLUXDB3_PLUGIN_DIR=/plugins` |
| DEB/RPM packages | Enabled, typically using `/var/lib/influxdb3/plugins` |
| Binary/source | Disabled unless a plugin directory is configured |

To disable it in Docker, unset the environment variable or use the image's unset mechanism. Setting `INFLUXDB3_PLUGIN_DIR=""` is not equivalent to unsetting the configuration. For DEB/RPM, remove or comment out `plugin-dir` in the configuration file and restart the service.

### 5.2 Plugin Structure

Single-file plugin:

```text
plugins/
  env_sensor_alert.py
```

Multi-file plugin:

```text
plugins/
  env_sensor_alert/
    __init__.py
    rules.py
    formatting.py
    settings.py
```

A multi-file plugin directory must contain `__init__.py`; the trigger entry point is defined in this file. Other modules contain helper functions and are imported relatively from the package.

### 5.3 Plugin Paths

When not using `--upload`, `--path` is resolved relative to the plugin directory. Either a single file or a multi-file plugin directory can be used. The system validates paths to block `../`, absolute paths, or symlinks escaping the plugin directory.

For example, if a plugin is located at `plugins/transforms/normalize.py`, the trigger references `transforms/normalize.py`, rather than pointing arbitrarily to another file on the filesystem.

## 6. Data-Write Triggers: Processing Batches from the WAL

### 6.1 When Does the Trigger Run?

Data-write triggers use the specification:

- `table:env_sensor`: receives batches from the `env_sensor` table.
- `all_tables`: receives batches from all tables in the database attached to the trigger.

The trigger fires when the database flushes ingested data to the Write-Ahead Log (WAL) in object storage. Under the default configuration described in the documentation, WAL flushes occur roughly once per second. Therefore, a plugin is not a synchronous callback per Line Protocol row and should not be treated as a blocking validation step before a point is written.

### 6.2 What Does the Plugin Receive?

Entry point:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    ...
```

`table_batches` is a sequence of dictionaries, each representing one table:

- `table_name`: table name.
- `rows`: list of written rows.
- Each row is a dictionary containing schema columns, including tags, fields, and time.
- A column without a value in that row may be `None`.
- The timestamp in a row is represented as a nanosecond integer.

Do not assume a single invocation contains only one row or only one table. Always iterate over `table_batches` and filter by `table_name` before processing.

### 6.3 Use Cases

- Normalize fields or create derived fields.
- Write an event when temperature exceeds a threshold.
- Enrich data with existing metadata.
- Update a cache for subsequent processing runs.
- Send notifications when a batch satisfies a condition.

If the plugin writes data to another table, configure the trigger only for the source table to avoid loops. If the trigger uses `all_tables`, you must exclude the output table yourself or apply an equivalent control condition.

## 7. Scheduled Triggers: Periodic Tasks

Scheduled triggers use:

- `every:5m`: runs on a duration interval.
- `cron:0 0 8 * * *`: runs on an extended cron expression with seconds, for example 08:00 every day.

Entry point:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    ...
```

`schedule_time` is a timezone-naive datetime created from the timestamp in the server's local timezone and truncated to second precision. When comparing against UTC timestamps in data, perform an explicit timezone conversion; do not assume `schedule_time` is UTC.

Scheduled triggers are suitable for:

- Hourly/daily data aggregations.
- Deadman checks or detecting stalled ingestion.
- Sending periodic reports.
- Cleaning up temporary state or running data quality checks.
- Running reconciliation and bounded backfills.

Example creating a trigger every 5 minutes:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path periodic_check.py \
  --trigger-spec "every:5m" \
  --token "$ADMIN_TOKEN" \
  periodic_check
```

A scheduled trigger does not automatically guarantee a task finishes by a business deadline if the server is busy, the plugin errors, or the trigger is disabled. Monitor execution duration, errors, and actual lag.

## 8. HTTP Request Triggers: Custom Endpoints

HTTP triggers use `request:PATH`. For example, `request:webhook` creates the endpoint:

```text
/api/v3/engine/webhook
```

Entry point:

```python
def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    ...
```

The plugin receives:

- `query_params`: query parameters as a string-to-string mapping.
- `request_headers`: headers as a mapping; header names are lowercased.
- `request_body`: raw bytes of the body.
- `args`: trigger arguments.

The client request's `Authorization` header is stripped before reaching the plugin. Therefore, do not design logic that depends on reading the Bearer token back from `request_headers`. Request authentication must be designed at the gateway layer or via another appropriate authentication mechanism; do not allow an endpoint to perform sensitive operations relying solely on an unguessable URL.

A plugin can return a dictionary for the runtime to serialize into a JSON response:

```python
def process_request(influxdb3_local, query_params, request_headers, request_body, args=None):
    influxdb3_local.info("Received webhook request")
    return {
        "status": "accepted",
        "source": query_params.get("source", "unknown"),
    }
```

HTTP triggers are suited for webhooks, small APIs, and on-demand operations. For long-running tasks or high-reliability requirements, return a fast response and hand off the work to a controlled processing mechanism rather than keeping the request open too long.

## 9. Runtime API Provided to Plugins

The runtime passes `influxdb3_local` into the entry point. Plugins do not need to import an engine API module; objects are injected before the function executes. Key APIs include:

| API | Role |
|---|---|
| `influxdb3_local.query()` | Run SQL and return a list of row dictionaries |
| `influxdb3_local.write()` | Queue a LineBuilder to write to the database attached to the trigger |
| `influxdb3_local.write_to_db()` | Queue a write to another database |
| `influxdb3_local.write_sync()` | Write synchronously to the write buffer |
| `influxdb3_local.info()` | Write an INFO-level log |
| `influxdb3_local.warn()` | Write a WARN-level log |
| `influxdb3_local.error()` | Write an ERROR-level log |
| `influxdb3_local.cache` | In-memory cache across invocations |

### 9.1 Querying Data with SQL

```python
rows = influxdb3_local.query(
    "SELECT site, AVG(temperature_c) AS avg_temp "
    "FROM env_sensor "
    "WHERE time > now() - INTERVAL '10 minutes' "
    "GROUP BY site"
)
```

`query()` executes SQL and returns a list of dictionaries. If no database is specified, the query targets the database attached to the trigger; you can pass `database=` when querying another database subject to permissions.

Returned timestamp values are nanosecond integers; dictionary-encoded tags are converted to strings; SQL NULL becomes `None`. The API supports a specific set of Arrow types; types outside the supported set can raise `ValueError`. Queries must be tested against the actual schema rather than assuming every Arrow type automatically converts to a Python scalar.

### 9.2 Writing Data with LineBuilder

`LineBuilder` is installed in Python builtins; plugins use it directly without importing:

```python
line = LineBuilder("derived_metrics")
line.tag("site", "hcm")
line.float64_field("avg_temperature_c", 29.4)
influxdb3_local.write(line)
```

LineBuilder supports tags, signed/unsigned integer fields, floats, strings, booleans, and nanosecond timestamps. It handles Line Protocol escaping and validates measurement/key names.

`write()` and `write_to_db()` queue writes; these queued writes are flushed when the plugin returns. `write_sync()` and `write_sync_to_db()` write synchronously while the plugin is running; `no_sync` is a required parameter. Only use synchronous writes when there is a clear reason, as they hold plugin execution time longer.

### 9.3 Caching Across Invocations

The cache stores Python objects in memory:

- Trigger-local cache is scoped by the database/trigger pair.
- Global cache is shared among triggers in the same process when `use_global=True` is selected.
- A TTL can be set so entries expire automatically.
- The server clears the cache on restart.

The cache is suitable for temporary state such as the most recently alerted value or short-term counters. Do not use the cache as durable storage, the sole checkpoint, or a data store that must survive restarts. If state must survive a restart, write it to a dedicated table or a durable storage system.

### 9.4 Logging

`info`, `warn`, and `error` write messages to the Processing Engine logs. Logs appear in stdout and in the `system.processing_engine_logs` table of the database attached to the trigger; plugin test output can also display logs. Use structured logs and avoid logging tokens, secrets, or full sensitive payloads.

## 10. Example: Detecting Temperature Threshold Exceedances on Ingest

**Context:** Telegraf writes sensor data to the `telemetry` database, `env_sensor` table. The plugin checks the `temperature_c` field; if it exceeds the threshold, it writes a point to the `env_sensor_alert` table. Because the trigger only watches `env_sensor`, points written to `env_sensor_alert` do not re-trigger the same trigger.

### 10.1 Plugin File

Save `env_sensor_alert.py` in the plugin directory:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    threshold = float(args.get("threshold_c", "35"))

    for table_batch in table_batches:
        if table_batch["table_name"] != "env_sensor":
            continue

        for row in table_batch["rows"]:
            temperature = row.get("temperature_c")
            if temperature is None or float(temperature) < threshold:
                continue

            line = LineBuilder("env_sensor_alert")

            site = row.get("site")
            device_id = row.get("device_id")

            if site is not None:
                line.tag("site", str(site))
            if device_id is not None:
                line.tag("device_id", str(device_id))

            line.float64_field("temperature_c", float(temperature))
            line.float64_field("threshold_c", threshold)

            event_time = row.get("time")
            if event_time is not None:
                line.time_ns(int(event_time))

            influxdb3_local.write(line)
            influxdb3_local.warn(
                "Temperature threshold exceeded",
                site,
                device_id,
                temperature,
            )
```

The example uses the row's original timestamp so the alert event preserves the measurement's event time. If you need to record when the plugin detected it, add a separate field such as `detected_at_ns` rather than replacing the original timestamp without explanation.

### 10.2 Creating the Trigger

```bash
influxdb3 create trigger \
  --database telemetry \
  --path env_sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --trigger-arguments "threshold_c=35" \
  --token "$ADMIN_TOKEN" \
  env_sensor_alert
```

The trigger receives data from the `env_sensor` table; `threshold_c` is passed into `args` as a string and converted to float by the plugin. The output table name is `env_sensor_alert`.

In Enterprise explicit schema mode, declare the `env_sensor_alert` table along with the required tags/fields beforehand. In implicit schema mode, the table and columns can be created when data is first written. Permissions to create triggers/upload plugins and permissions to write data are separate; deploy using credentials with appropriate permissions.

### 10.3 Verifying the Results

Query the alert table:

```sql
SELECT
  time,
  site,
  device_id,
  temperature_c,
  threshold_c
FROM env_sensor_alert
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 50;
```

Compare the alert count against the raw source and plugin logs. If the same batch can be reprocessed due to retries or cluster deployment, design event keys/downstream logic to prevent duplicate alerts. The minimal example above illustrates the data flow; production requires adding deduplication, repeat-alert policies, and notification delivery error handling.

## 11. Trigger Arguments and Separating Configuration from Code

Do not hardcode thresholds, endpoints, or source names in a plugin if those values need to vary by environment. Use trigger arguments:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path env_sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --trigger-arguments "threshold_c=35,alert_level=critical" \
  --token "$ADMIN_TOKEN" \
  env_sensor_alert
```

The runtime passes arguments into `args` as a string-to-string mapping. The plugin should check for missing keys, convert types, and validate values before using them. Do not store secrets directly in trigger arguments if a proper secret management mechanism is available; arguments are generally used for non-sensitive configuration.

## 12. Synchronous, Asynchronous, and Error Handling Behavior

### 12.1 Synchronous Is the Default

By default, triggers run synchronously: a previous instance of the same trigger must complete before the next instance runs. This prevents overlapping executions of the same trigger, though it also means a slow plugin delays subsequent runs.

### 12.2 Running Asynchronously

You can enable `run_async` or the corresponding CLI option to allow multiple instances of the same trigger to run concurrently. This increases parallel throughput, but can change completion order and introduce race conditions if the plugin writes to the same aggregate or shares state.

Only enable async when the plugin is concurrency-safe: partition by key, use idempotent operations, avoid lock-free shared state updates, and enforce load limits.

### 12.3 Error Behavior

Triggers support the following error policies:

| Value | Behavior |
|---|---|
| `log` | Default; logs errors to stdout and `system.processing_engine_logs` |
| `retry` | Retries running the plugin immediately after an error |
| `disable` | Automatically disables the trigger on error |

CLI configuration example:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path env_sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --error-behavior retry \
  --token "$ADMIN_TOKEN" \
  env_sensor_alert
```

`retry` can repeat side effects that were partially executed before the failure, such as a webhook succeeding while a rollup write failed. Therefore, do not assume retry is exactly-once. Design idempotency keys, persist processing state, or have the webhook receiver deduplicate requests.

### 12.4 Cancellation

When the server shuts down or a trigger is disabled/deleted, the runtime may cancel an in-flight execution. Logging, querying, and writing may raise `KeyboardInterrupt`; plugins should not broadly catch `BaseException` and swallow the cancellation signal. Use `try/except Exception` for application errors and allow cancellation to propagate normally.

## 13. Managing Plugins and Dependencies

### 13.1 Local Plugins and Plugin Repositories

Plugins can be deployed in three ways:

1. Place files in the plugin directory on the server.
2. Upload files/directories from a development machine using `--upload`.
3. Reference plugins from a repository via the `gh:` prefix and `--plugin-repo`.

Example referencing an official plugin:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path "gh:influxdata/system_metrics/system_metrics.py" \
  --trigger-spec "every:1m" \
  --token "$ADMIN_TOKEN" \
  system_metrics
```

`gh:` does not require the repository to be GitHub; it points to a configured repository URL serving raw plugin files. For single-file `gh:` plugins, the server fetches the source when creating the trigger and when starting the trigger. Remote source changes do not reload automatically in all versions; starting in v3.12.3, use `influxdb3 update trigger --path` to refresh a `gh:` path per the documentation.

### 13.2 Uploading and Updating

Uploading plugins with `--upload` is convenient during development or CI/CD. Uploading/updating plugins requires an admin token because it places executable code on the server. Standard resource tokens do not have permission to upload or modify plugin code.

In production, pre-deploy files through a trusted channel, review code, use vetted repositories, and apply change control. Do not automatically fetch unreviewed plugins from an untrusted URL.

### 13.3 Python Dependencies

When `--plugin-dir` is enabled, InfluxDB 3 creates a Python virtual environment inside the plugin directory, typically `.venv`. Install libraries via:

```bash
influxdb3 install package pandas requests numpy
```

Use the Python interpreter bundled with InfluxDB 3 when creating or inspecting a virtual environment. Creating a venv with the system Python can cause runtime failures due to incompatibility with the embedded environment.

For air-gapped environments or supply-chain control requirements, pre-install approved dependencies and run the server with `--package-manager disabled`. This configuration blocks package installation commands, but does not turn plugins into restricted-privilege code.

## 14. Security and Isolation Boundaries

### 14.1 Plugins Are Trusted Executable Code

Plugins run inside the Processing Engine's Python process; Core documentation notes that all plugins share a single Python process and changes caused by one plugin can affect others. Therefore, treat plugins as privileged server-side code, not a sandbox for running end-user code.

- Only allow admins or trusted deployment pipelines to upload/update plugins.
- Review code and dependencies before deployment.
- Restrict filesystem permissions of the OS account running InfluxDB.
- Do not log secrets or sensitive payloads.
- Do not store long-lived secrets in source code or public repositories.
- Monitor plugins and triggers after every change.

### 14.2 Path Validation and Upload Permissions

The server blocks path traversal (`../`), absolute paths, and symlinks escaping the plugin directory. However, path validation does not replace code review or dependency control.

Uploading plugins and updating triggers require an admin token. Do not use admin tokens in Telegraf or applications that only query/write data. Separate plugin administration permissions from ingest/query permissions.

### 14.3 Securing HTTP Triggers

For request triggers, the client's `Authorization` header is stripped from the header mapping received by the plugin. Do not assume the plugin can read the request's Bearer token itself. If the endpoint mutates state or writes sensitive data, enforce authentication at the gateway or design a controlled authentication mechanism; do not leave endpoints public relying solely on a hard-to-guess path.

## 15. Observability and Debugging

### 15.1 Listing Loaded Plugins

CLI:

```bash
influxdb3 show plugins --token "$ADMIN_TOKEN"
```

JSON output can be used for automation:

```bash
influxdb3 show plugins --format json --token "$ADMIN_TOKEN"
```

### 15.2 Viewing Plugin Files

The `system.plugin_files` table in the `_internal` database provides plugin file metadata, such as plugin name, filename, path, size, and modification time. Querying this requires appropriate administrative credentials.

### 15.3 Viewing Logs

Query logs in the database attached to the trigger:

```sql
SELECT *
FROM system.processing_engine_logs
ORDER BY time DESC
LIMIT 100;
```

Inspect INFO/WARN/ERROR levels, trigger name, and error messages. Logs help distinguish whether a plugin was not triggered, ran with no matching rows, failed a query, or had a write rejected.

### 15.4 Checking Triggers and Status

Use `influxdb3 show summary --database telemetry` to view trigger details associated with the database; check whether a trigger was disabled after an error. For Enterprise clusters, verify the trigger is pinned to the intended process node and requests are routed to the right node.

## 16. Limitations and Design Principles

1. **WAL triggers are batch events:** do not assume one callback per point or one run strictly every second.
2. **No general exactly-once guarantee:** retries, restarts, and cluster routing require idempotency.
3. **Avoid loops:** writes to output tables must not re-trigger the same trigger infinitely.
4. **Bound processing time:** avoid unbounded queries, long loops, and slow external calls in synchronous triggers.
5. **Cache is not durable:** server restarts clear the cache; use a table for state that must be recovered.
6. **Query API has type limits:** verify Arrow types before using results in Python.
7. **Enterprise clusters require routing:** writes, queries, and requests may go to different node types.
8. **Multiple process nodes can run duplicates:** pin triggers or design for deduplication.
9. **Explicit schema requires preparing outputs:** declare target tables/columns before a plugin writes if the database uses explicit schema.
10. **Plugin code affects the server:** review dependencies, restrict deploy permissions, and monitor resources.

## 17. Examples of Choosing the Right Trigger

| Requirement | Suitable trigger | Reason |
|---|---|---|
| Inspect each newly written sensor batch | `table:env_sensor` | Receives new data for a specific table |
| Database-wide deadman check | `every:1m` | Runs periodically and queries the most recent time window |
| Generate a report at 08:00 | `cron:0 0 8 * * *` | Runs on a fixed-hour schedule |
| Receive webhooks from an external system | `request:webhook` | Plugin is invoked via an HTTP endpoint |
| Monitor multiple tables while skipping debug tables | `all_tables` + filter | Shares one plugin and excludes unneeded tables |
| Downsample every 5 minutes | `every:5m` or a suitable Downsampler plugin | Scheduled aggregation task |
| Send an alert immediately when a new batch has high temperature | `table:env_sensor` | Processes right after WAL flush without continuous polling |

## 18. Self-Check Exercises

### Exercise A — Role of the Processing Engine

How does the Processing Engine differ from an external Python script run by cron?

**Answer:** The Processing Engine is an embedded Python VM inside InfluxDB 3; plugins are triggered by WAL writes, schedules, or HTTP requests and have internal APIs to query/write/log/cache. An external cron script must connect to the database and orchestrate execution itself.

### Exercise B — WAL Triggers

Does a `table:env_sensor` trigger run synchronously before a point is written to the WAL to reject invalid data?

**Answer:** No. The trigger runs when data is flushed to the WAL/object storage; it receives batches after the write event, not as a blocking callback before the write.

### Exercise C — Choosing an Entry Point

If a plugin needs to run every 10 minutes to aggregate data, which function must be defined?

**Answer:** `process_scheduled_call(influxdb3_local, schedule_time, args=None)` with a `every:10m` trigger.

### Exercise D — HTTP Requests

An HTTP plugin does not see the Authorization header. Why?

**Answer:** The runtime strips the client's Authorization header before passing `request_headers` to the plugin. Design authentication at the gateway or use a separate mechanism; do not rely on this header inside the plugin.

### Exercise E — Cache

Do values in `influxdb3_local.cache` persist after a server restart?

**Answer:** No. In-memory cache is cleared on server restart; data requiring durability must be written to the database or another persistent store.

### Exercise F — Enterprise Clusters

Why should scheduled triggers not run on every process node without deduplication design?

**Answer:** When multiple process nodes are selected, WAL and scheduled triggers can run multiple times for the same event. Pin the trigger to one process node or make the logic idempotent.

### Exercise G — Retries

A plugin successfully sends a webhook and then fails before writing the result to the database. With `error_behavior=retry`, what must be considered?

**Answer:** The plugin may run again and send the webhook a second time. You need an idempotency key, persisted processing state, or deduplication on the webhook receiver.

## 19. Processing Engine Plugin Deployment Checklist

- [ ] Identified Core or Enterprise edition and single-node/cluster deployment model.
- [ ] Enabled the Processing Engine with `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR`.
- [ ] Preserved the Python runtime bundled with InfluxDB 3.
- [ ] Plugin defines an entry point matching the trigger specification.
- [ ] Trigger targets the right database, path, schedule, or table.
- [ ] `args` are validated and type-converted safely.
- [ ] Write triggers process batches and do not assume one row per call.
- [ ] SQL queries have bounded time ranges and verified data types.
- [ ] Output uses `LineBuilder` with accurate timestamps/tags/fields.
- [ ] Output table already exists if using explicit schema.
- [ ] Trigger does not self-loop through its output table.
- [ ] Retries and async execution do not produce duplicate side effects.
- [ ] Cache is used only for temporary state; durable state is stored separately.
- [ ] Plugins/dependencies have been reviewed and installed in the embedded Python environment.
- [ ] Only admin tokens are used for uploading/updating plugins.
- [ ] Logs, `show plugins`, and trigger summary have been verified.
- [ ] Enterprise clusters pin triggers to a process node and route requests properly.
- [ ] A disable/rollback plan exists for plugin failures.

## 20. Conclusion

The Processing Engine is an embedded Python extension layer in InfluxDB 3 Core and Enterprise. Plugins hold the logic; triggers decide when the logic runs; `influxdb3_local` provides the query, write, log, and cache APIs. The three primary triggers—WAL/data-write, scheduled, and HTTP request—serve ingest batch processing, periodic tasks, and custom endpoints.

Core runs the Processing Engine on a single node; Enterprise can separate dedicated process nodes in a cluster, route queries/writes through the appropriate nodes, and pin triggers to prevent duplicate runs. Because plugins run inside the server environment and share a Python process, deployments require code review, dependency control, idempotency, logging, and monitoring. Use plugins for well-scoped, data-driven tasks; choose external workers/services for long-running workloads or those requiring strict isolation and complex orchestration.

### Official Documentation

- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
- [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/).
- [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/).
- [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/).
- [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/).
- [InfluxDB 3 Core — Plugin library](https://docs.influxdata.com/influxdb3/core/plugins/library/).
- [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/).
- [InfluxDB 3 Enterprise — Processing engine reference](https://docs.influxdata.com/influxdb3/enterprise/reference/processing-engine/).
- [InfluxDB 3 Enterprise — Process data](https://docs.influxdata.com/influxdb3/enterprise/get-started/process/).