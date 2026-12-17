# Plugin Structure, Input Data, and Provided APIs

> **Chapter:** Processing Engine (3.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Processing Engine in InfluxDB 3 Core 3.x. This lesson describes Python plugin structure, binding plugins to triggers, input data for each trigger type, and the runtime API for querying, writing, storing state, logging, and responding to HTTP requests. Administrative endpoints are covered as needed to understand the plugin lifecycle.

## 1. How Does the Processing Engine Extend InfluxDB?

The Processing Engine is a Python execution environment embedded within the InfluxDB 3 process. Instead of moving all processing into a separate application, operators can place Python code in the plugin directory and configure triggers so InfluxDB invokes that code when an appropriate event occurs.

Common use cases:

- Validate and enrich data as soon as it is written.
- Compute derived metrics or detect threshold-exceeding values.
- Perform scheduled aggregations, check for stalled data, or generate reports.
- Expose an HTTP endpoint for applications to query or perform an operation.
- Call external services to integrate alerts or operational workflows.
- Store small state across executions using the engine's cache.

The Processing Engine has three concepts to distinguish:

| Concept | Role |
| --- | --- |
| Plugin | Python code defining one or more entry point functions compatible with triggers |
| Trigger | Configuration binding a plugin to a database, execution timing, arguments, and error handling |
| Runtime API | Objects/functions injected by the engine into the plugin to query, write, log, and cache |

A plugin does not run automatically just because the Python file is in the directory. A trigger determines when and in which database the plugin is invoked. A single plugin can be used by multiple triggers if its function signature and logic match each input type.

This lesson focuses on InfluxDB 3 Core 3.x. InfluxDB 3 Enterprise editions also include the Processing Engine, though cluster-specific deployment details, permissions, and configurations must be verified against the documentation for the exact edition/release. Do not apply these Python trigger concepts to InfluxDB 1.x Continuous Queries or InfluxDB 2.x Flux Tasks.

## 2. Enabling the Processing Engine and the Plugin Directory

### 2.1. Activation Conditions

The Processing Engine is enabled when the server is configured with the plugin directory CLI flag or environment variable.

Example running the server:

~~~bash
influxdb3 serve \
  --node-id node-01 \
  --object-store file \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

The plugin path can be absolute or relative to the working directory of the `influxdb3` process.

According to current InfluxDB 3 Core documentation, default status depends on the installation method:

| Deployment method | Default status | Common configuration |
| --- | --- | --- |
| Docker image | Enabled | INFLUXDB3_PLUGIN_DIR=/plugins |
| DEB/RPM | Enabled | /var/lib/influxdb3/plugins |
| Binary/source | Disabled unless configured | Requires --plugin-dir or INFLUXDB3_PLUGIN_DIR |

If installing manually from a tar archive, keep the `python/` directory next to the `influxdb3` binary; the bundled Python runtime must remain in the proper installation structure. Do not move the binary out of the directory containing the Python runtime on its own.

### 2.2. Directory Permissions

The InfluxDB process needs read permissions for plugins and supporting libraries. If deploying via containers, mount the plugin directory to the configured path and ensure the container user can read the files.

Avoid letting multiple deployment processes write concurrently to the same plugin directory. A multi-file plugin update should be deployed as an atomic, consistent unit so the entry point does not import a helper version mismatched with the running version.

### 2.3. Two Plugin Structures

**Single-file plugins** suit small logic:

~~~text
plugins/
  cpu_alert.py
  scheduled_health.py
  http_status.py
~~~

Each file contains an entry point with a signature compatible with the trigger bound to it.

**Multi-file plugins** suit cases where processing, configuration, and helpers should be separated:

~~~text
plugins/
  sensor_pipeline/
    __init__.py
    validators.py
    transforms.py
    settings.py
~~~

The `__init__.py` file is the required entry point of a multi-file plugin directory. Trigger functions must be defined or imported and exposed in `__init__.py`; the remaining files hold standard helpers.

Example:

~~~python
# sensor_pipeline/__init__.py
from .transforms import normalize_row

def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        for row in table_batch["rows"]:
            normalized = normalize_row(row)
            # Process or write derived data here.
~~~

~~~python
# sensor_pipeline/transforms.py
def normalize_row(row):
    temperature = row.get("temperature_c")
    if temperature is None:
        return None
    return {"temperature_c": float(temperature)}
~~~

When creating a trigger for a multi-file plugin, point the path to the directory name containing `__init__.py`, not directly to a helper file.

## 3. Triggers Determine Input Types

InfluxDB 3 Core supports three main trigger categories:

| Type | Trigger specification | Entry point | Passed input data |
| --- | --- | --- | --- |
| WAL rows / data write | table:TABLE_NAME or all_tables | process_writes() | Newly written row batches, grouped by table |
| Scheduled | every:DURATION or cron:EXPRESSION | process_scheduled_call() | Scheduled call time and trigger arguments |
| HTTP request | request:REQUEST_PATH | process_request() | Query parameters, headers, body, and trigger arguments |

A trigger is bound to a database. When creating a trigger, the configuration also specifies the plugin filename, trigger name, arguments, and settings.

### 3.1. WAL Rows Triggers

- `table:cpu` invokes the plugin only when data is written to the `cpu` table.
- `table:sensor_readings` receives data only for that sensor table.
- `all_tables` receives write events from all tables in the database bound to the trigger.

WAL rows triggers are invoked when data is flushed to the Write-Ahead Log (WAL). Core documentation describes a default flush interval of about one second. Therefore, this is batch/WAL-flush processing, not a guarantee of one Python invocation per individual point right as the client sends a request.

Use a table-specific trigger when a plugin processes a single data stream. `all_tables` is useful for shared processors, but you must check the table name before reading columns; different tables can have different schemas.

### 3.2. Scheduled Triggers

There are two forms:

- `every:DURATION`: runs on a time interval, e.g., `every:30s`, `every:5m`, `every:1h`, `every:1d`.
- `cron:EXPRESSION`: runs on a six-field extended cron schedule: second, minute, hour, day of month, month, and day of week.

Cron example:

~~~text
cron:0 0 6 * * 1-5
~~~

The schedule above represents 06:00:00 Monday through Friday according to the server's schedule interpretation. Do not copy a five-field cron expression from another scheduler and omit the seconds field.

The `every:` interval supports seconds, minutes, hours, days, weeks, months, and years; the maximum limit per the API docs is one year. Scheduled triggers suit periodic aggregations, deadman checks, and reporting.

### 3.3. HTTP Request Triggers

The trigger:

~~~text
request:device-summary
~~~

creates the endpoint:

~~~text
/api/v3/engine/device-summary
~~~

Applications call this endpoint to invoke the plugin on demand. The endpoint can receive a query string, request headers, and a request body. The plugin can return JSON, text, or a response tuple according to the contract described in the API section.

HTTP triggers suit internal endpoints that need to read InfluxDB data or coordinate a small task. They do not turn a plugin into a full web framework; restrict inputs, authenticate requests, and bound processing time.

## 4. Entry Point Signatures and Input Data

The runtime passes `influxdb3_local` as the first argument to every entry point. This object provides the InfluxDB 3 API. Plugins do not import `influxdb3_local` from a Python package.

### 4.1. Data Write: `process_writes()`

Signature:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    pass
~~~

- `influxdb3_local`: runtime API injected by the engine.
- `table_batches`: sequence of `TableBatch` entries, each corresponding to one table.
- `args`: string-to-string mapping containing trigger arguments; may be `None`.

The `TableBatch` structure is a dictionary, not an object with attributes:

~~~python
{
    "table_name": "sensor_readings",
    "rows": [
        {
            "time": 1796630400000000000,
            "site": "plant-a",
            "sensor_id": "s-17",
            "temperature_c": 23.7,
            "humidity_pct": 61.2
        }
    ]
}
~~~

Each row is also a dictionary keyed by column name. A row contains columns belonging to the table schema, including tags, fields, and time. If a column has no value in a row, the returned value is `None`. The `time` timestamp is represented as a nanosecond integer.

Points to remember:

- Use `table_batch["table_name"]` and `table_batch["rows"]`, not `table_batch.table_name`.
- One invocation may receive multiple batches if the trigger uses `all_tables`.
- With a `table:...` trigger, batches come only from the selected table.
- Do not assume every row contains every field.
- Check for `None` before casting or performing arithmetic.
- `args` is also string-to-string; convert and validate types inside the plugin.

Safe reading example:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    threshold_text = (args or {}).get("threshold", "80")
    threshold = float(threshold_text)

    for batch in table_batches:
        table_name = batch["table_name"]

        if table_name != "cpu":
            continue

        for row in batch["rows"]:
            usage = row.get("usage_system")
            if usage is None:
                continue

            if float(usage) >= threshold:
                influxdb3_local.warn(
                    "CPU threshold exceeded",
                    row.get("host"),
                    usage
                )
~~~

### 4.2. Scheduled: `process_scheduled_call()`

Signature per the Python API reference:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    pass
~~~

`schedule_time` is a timezone-naive datetime. The engine constructs the value via `datetime.fromtimestamp()`, so the time is represented in the server's local timezone and truncated to second precision.

Do not automatically assume `schedule_time` is always UTC. If business logic requires UTC, convert intentionally and keep timezones consistent across server, data sources, and reports. If sub-second precision is needed, it cannot be obtained from the trigger's `schedule_time`.

Example:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    influxdb3_local.info(
        "Scheduled run at",
        schedule_time.isoformat()
    )

    results = influxdb3_local.query(
        "SELECT count(*) AS sample_count "
        "FROM sensor_readings "
        "WHERE time >= now() - INTERVAL '5 minutes'"
    )

    influxdb3_local.info("Rows returned", len(results))
~~~

Scheduled triggers receive `args` from the trigger configuration, not `table_batches`. To process data, the plugin actively queries the database via the API.

### 4.3. HTTP Request: `process_request()`

Signature:

~~~python
def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    pass
~~~

Inputs:

| Parameter | Type | Contents |
| --- | --- | --- |
| query_params | String → string mapping | URL query parameters |
| request_headers | String → string mapping | Request headers; header names are lowercased |
| request_body | bytes | Raw bytes of the request body |
| args | String → string mapping or None | Trigger arguments |

The client's `Authorization` header is stripped before the plugin receives the request. Do not write plugins assuming the original bearer token can be read from `request_headers`. If caller identity or application-level authorization is needed, design appropriate authentication/authorization at the calling layer and pass only necessary information.

Example receiving JSON:

~~~python
import json

def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    if request_headers.get("content-type", "").startswith("application/json"):
        payload = json.loads(request_body.decode("utf-8"))
    else:
        return {"error": "Content-Type application/json is required"}, 400

    device_id = str(payload.get("device_id", "")).strip()
    if not device_id:
        return {"error": "device_id is required"}, 400

    return {
        "status": "accepted",
        "device_id": device_id,
        "query": query_params,
    }
~~~

The body is bytes; decode it before parsing JSON. Handle JSON errors and limit payload size at the application layer so malformed requests do not cause unexpected plugin failures.

## 5. Injected Runtime API: `influxdb3_local`

`influxdb3_local` is the plugin's primary API object. The runtime supplies it when calling the entry point; plugins do not need to create their own client connection to the database to invoke these internal APIs.

API groups:

| API | Purpose |
| --- | --- |
| info(), warn(), error() | Write plugin logs |
| query() | Run SQL and receive rows as Python dictionaries |
| write(), write_to_db() | Queue Line Protocol writes |
| write_sync(), write_sync_to_db() | Write synchronously through the write buffer |
| cache | Store in-memory state across executions |

### 5.1. Logging

~~~python
influxdb3_local.info("Processed rows:", 120)
influxdb3_local.warn("Sensor has no recent samples:", "s-17")
influxdb3_local.error("Unable to query source table")
~~~

These functions convert arguments to strings, join them with spaces, and log at INFO, WARN, and ERROR levels. Logs are stored in the `system.processing_engine_logs` system table and also appear in `influxdb3 test` output.

Do not log tokens, passwords, personal data, or full request bodies. Logs should include correlation IDs, table names, trigger names, and enough information to investigate without leaking secrets.

### 5.2. Querying Data with SQL

Signature:

~~~python
rows = influxdb3_local.query(
    query,
    args=None,
    database=None,
)
~~~

- `query`: SQL statement.
- `args`: mapping of named parameter values; parameter names are referenced in SQL with `$`.
- `database`: database to query; defaults to the database bound to the trigger.

Example:

~~~python
rows = influxdb3_local.query(
    "SELECT host, usage_system "
    "FROM cpu "
    "WHERE host = $host "
    "AND time >= now() - INTERVAL '10 minutes'",
    {"host": "edge-07"},
)
~~~

Values in `args` must be strings. Passing an `int` or `float` directly raises `TypeError`; convert values to strings after validating input data.

`query()` executes SQL and returns `list[dict]`. Do not pass Flux pipelines or assume this API executes InfluxQL. This is an internal query API for SQL in the Processing Engine.

Result data types:

- Integers, unsigned integers, floats, booleans, and strings become the corresponding Python types.
- Nanosecond timestamps become integers.
- Tag columns are materialized as string labels.
- SQL NULL becomes `None`.
- Certain Arrow types outside the supported set can cause `query` to raise `ValueError`.

Query failures, invalid SQL, or nonexistent databases can raise `QueryError`. This native exception class cannot be imported directly in a plugin; to catch errors generally, catch `Exception` and inspect `type(err).__name__`.

### 5.3. Writing Data with `LineBuilder`

`LineBuilder` is installed in Python builtins before the plugin runs; no import is needed. It builds Line Protocol and handles escaping for tags/fields and nanosecond timestamps.

Example:

~~~python
line = LineBuilder("cpu_alerts")
line.tag("host", "edge-07")
line.tag("severity", "warning")
line.float64_field("observed_usage", 92.4)
line.string_field("rule", "cpu_usage_threshold")
line.time_ns(1796630400000000000)

influxdb3_local.write(line)
~~~

Main methods:

| Method | Field type added |
| --- | --- |
| tag(key, value) | Tag; value is converted to string |
| int64_field(key, value) | Signed integer |
| uint64_field(key, value) | Unsigned integer; negative values are rejected |
| float64_field(key, value) | Float64 |
| string_field(key, value) | String; quotes and backslashes are escaped |
| bool_field(key, value) | Boolean |
| time_ns(timestamp_ns) | Nanosecond timestamp |
| build() | Render Line Protocol as a string |

Measurement names must not contain spaces. Tag keys and field keys must not be empty or contain spaces, commas, or equals signs. `build()` fails if the line has no fields.

Tag/field methods return the same `LineBuilder` object, enabling chaining:

~~~python
line = (
    LineBuilder("derived_metrics")
    .tag("service", "checkout")
    .tag("region", "ap-southeast-1")
    .float64_field("error_ratio", 0.012)
    .int64_field("sample_count", 250)
)
influxdb3_local.write(line)
~~~

Tag call ordering should be consistent across lines belonging to the same table per InfluxDB 3 schema conventions. Do not use tags to store time-varying measurements; keep measurements in fields.

### 5.4. `write()` and `write_to_db()`: Queued Writes

~~~python
influxdb3_local.write(line)
influxdb3_local.write_to_db("analytics", line)
~~~

`write()` queues Line Protocol to be written to the database attached to the trigger. `write_to_db()` queues writes to the specified database. Pending writes are flushed when the plugin finishes.

This is useful when a plugin produces one or more derived points: the engine batches writes and executes them after the plugin function returns. If a plugin calls both synchronous and queued writes, queued writes are flushed after the `write_sync` calls made by the plugin.

The write APIs do not allow writing to the `_internal` database; doing so raises an exception.

### 5.5. `write_sync()` and `write_sync_to_db()`: Synchronous Writes

~~~python
influxdb3_local.write_sync(line, no_sync=False)

influxdb3_local.write_sync_to_db(
    "analytics",
    line,
    no_sync=False,
)
~~~

The `no_sync` parameter is required. Setting `no_sync=True` means skipping the wait for WAL synchronization. Only choose this mode when durability requirements are understood and the corresponding trade-off is accepted.

Use synchronous writes when logic needs the write operation to complete immediately while the plugin is running. However, synchronous writes do not automatically make a multi-step workflow an atomic transaction. To prevent duplicate writes, design keys/idempotency and retry handling at the business level.

### 5.6. Caching Across Executions

`influxdb3_local.cache` provides an in-memory cache:

~~~python
influxdb3_local.cache.put(
    "last_seen_sensor_s17",
    "1796630400000000000",
    ttl=3600,
)

last_seen = influxdb3_local.cache.get(
    "last_seen_sensor_s17",
    default=None,
)

removed = influxdb3_local.cache.delete("last_seen_sensor_s17")
~~~

There are two scopes:

- Trigger-local cache: default, scoped per database and trigger pair.
- Global cache: shared across triggers in the same process using `use_global=True`.

The cache is cleared when the server restarts. In production, entries do not expire automatically unless a TTL is set; in `influxdb3 test`, the test cache defaults to a 30-minute TTL when unspecified. Set an explicit TTL and do not use the cache as durable storage or the sole source of truth for critical workflows.

The cache is suited for small state, temporary counters, or recent markers. Data that must survive restarts should be written to a database or suitable persistent storage.

## 6. HTTP Response API of `process_request()`

`process_request()` must return a response format supported by the engine:

1. A Flask-style tuple: `(body, status, headers)`. Status and headers are optional.
2. A string.
3. A dictionary or list.
4. An iterator assembled into the body by the engine.
5. A Flask-compatible response object via duck typing with `__flask_response__()`, `status_code`, `headers`, and `get_data()` returning a string.

Dictionaries and lists are JSON-encoded with `Content-Type: application/json`. Strings and other iterables default to `text/html`. The default status is 200.

Example returning status 404:

~~~python
def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    device_id = query_params.get("device_id")
    if not device_id:
        return {"error": "device_id is required"}, 400

    rows = influxdb3_local.query(
        "SELECT time, temperature_c "
        "FROM sensor_readings "
        "WHERE sensor_id = $sensor_id "
        "ORDER BY time DESC LIMIT 1",
        {"sensor_id": device_id},
    )

    if not rows:
        return {"error": "sensor not found"}, 404

    return {"sensor_id": device_id, "latest": rows[0]}
~~~

Do not return `None` or an arbitrary object outside the supported types; the engine will return a 500 error with an unsupported return type message. Although `bytes` is accepted as an iterable, the body can end up empty because iterating `bytes` yields integers. Decode/encode to a string when returning text content.

## 7. Trigger Arguments and Execution Configuration

### 7.1. Passing Arguments to a Plugin

When creating a trigger, you can pass key/value pairs:

~~~text
threshold=90,region=ap-southeast-1,output_table=cpu_alerts
~~~

The plugin receives these values in `args`. This is a string-to-string mapping; there is no automatic type coercion to integer, float, or boolean.

Reading and validation pattern:

~~~python
def read_threshold(args):
    raw = (args or {}).get("threshold", "90")
    try:
        threshold = float(raw)
    except ValueError:
        raise ValueError("threshold must be numeric")

    if not 0 <= threshold <= 100:
        raise ValueError("threshold must be between 0 and 100")

    return threshold
~~~

Do not put long-lived secrets such as passwords or tokens in trigger arguments if avoidable; restrict permissions to read configuration and do not log the entire mapping.

### 7.2. Error Behavior

Trigger settings can specify how failures in a plugin are handled:

| Value | Behavior |
| --- | --- |
| log | Log the error and keep the trigger active; this is the default |
| retry | Retry with exponential backoff up to 5 times, then log the error; errors identified as permanent are not retried |
| disable | Disable the trigger until an operator re-enables it |

Choosing `retry` requires considering side effects. An execution may have already called an external service or written partial data before an error occurred; retrying can repeat that side effect. Design idempotent operations or deduplication keys.

### 7.3. `run_async` and Concurrent Execution

`run_async=false` executes invocations sequentially: the next invocation waits for the current invocation to finish.

`run_async=true` allows invocations to run concurrently, bounded by `--async-trigger-concurrency-limit`; the documented default is 8.

When allowing concurrency:
- Do not assume completion order matches the order triggers were fired.
- Shared cache may be updated by multiple invocations simultaneously.
- Counter increments or state updates need proper synchronization/idempotency.
- Do not use write arrival order to infer business order without explicit timestamps or sequences.

## 8. Managing Plugins and Triggers via CLI

A typical deployment lifecycle includes:

1. Enable the Processing Engine with a plugin directory.
2. Create a plugin file or plugin directory.
3. Check syntax and dependencies.
4. Test the plugin.
5. Create a trigger binding the plugin to a database.
6. Enable the trigger.
7. Monitor logs, query outputs, and errors.
8. Update, disable, or delete the trigger per change management procedures.

Example creating a trigger for the `cpu` table:

~~~bash
influxdb3 create trigger \
  --token "$INFLUX_TOKEN" \
  --database telemetry \
  --path cpu_alert.py \
  --trigger-spec "table:cpu" \
  --trigger-arguments "threshold=90,output_table=cpu_alerts" \
  cpu_alert_trigger
~~~

For multi-file plugins, `--path` is the directory name containing `__init__.py`. Without the upload option, the server resolves paths relative to `--plugin-dir`.

Enable trigger:

~~~bash
influxdb3 enable trigger \
  --token "$INFLUX_TOKEN" \
  --database telemetry \
  cpu_alert_trigger
~~~

To test a WAL plugin before binding a trigger, use the test CLI:

~~~bash
influxdb3 test wal_plugin \
  --database telemetry \
  --token "$INFLUX_TOKEN" \
  --lp "cpu,host=edge-07 usage_system=92.4" \
  --input-arguments "threshold=90" \
  cpu_alert.py
~~~

During tests, plugin queries still execute against the specified server, but writes are not committed to storage; write results are returned for inspection. Testing thus lets you see what the plugin intends to write without mutating target data.

For scheduled plugins, use `influxdb3 test schedule_plugin` and provide the database, plugin filename, and schedule/arguments per the CLI help for your version.

## 9. Managing Triggers and Plugins via HTTP API

### 9.1. Creating a Trigger

Endpoint:

~~~http
POST /api/v3/configure/processing_engine_trigger
Authorization: Bearer <ADMIN_TOKEN>
Content-Type: application/json
~~~

Example body:

~~~json
{
  "db": "telemetry",
  "disabled": false,
  "plugin_filename": "cpu_alert.py",
  "trigger_arguments": {
    "threshold": "90",
    "output_table": "cpu_alerts"
  },
  "trigger_name": "cpu_alert_trigger",
  "trigger_settings": {
    "error_behavior": "retry",
    "run_async": false
  },
  "trigger_specification": "table:cpu"
}
~~~

Key fields:
- `db`: database bound to the trigger.
- `plugin_filename`: plugin file or directory relative to `--plugin-dir`.
- `trigger_specification`: event type and execution condition.
- `trigger_arguments`: string-to-string mapping passed into `args`.
- `trigger_settings`: `error_behavior`, `run_async`, and version-supported settings.
- `disabled`: creates the trigger in a disabled state if set to `true`.

The endpoint requires appropriate permissions; the API docs require an admin token for Processing Engine management operations.

### 9.2. Enabling, Disabling, and Deleting Triggers

Administrative endpoints include:

~~~http
POST /api/v3/configure/processing_engine_trigger/enable?db=telemetry&trigger_name=cpu_alert_trigger

POST /api/v3/configure/processing_engine_trigger/disable?db=telemetry&trigger_name=cpu_alert_trigger

DELETE /api/v3/configure/processing_engine_trigger?db=telemetry&trigger_name=cpu_alert_trigger
~~~

By default, delete operations can fail if the trigger has active invocations; the API provides a `force` option to request immediate deletion even while executing. Only use `force` after evaluating the impact on the in-flight run.

### 9.3. Invoking an HTTP Plugin

Once the `request:device-summary` trigger is configured and enabled, clients call:

~~~http
GET /api/v3/engine/device-summary?device_id=s-17
Authorization: Bearer <API_TOKEN>
~~~

Or send a JSON body:

~~~http
POST /api/v3/engine/device-summary
Authorization: Bearer <API_TOKEN>
Content-Type: application/json

{"device_id":"s-17"}
~~~

The API can return 200 when the plugin executes successfully, 400 for malformed requests, 401 on authentication failure, 404 when the plugin is not found, and 500 when processing fails. Specific response bodies depend on the plugin and API version.

### 9.4. Uploading and Updating Plugins via API

Useful administrative endpoints:

| Endpoint | Purpose |
| --- | --- |
| POST /api/v3/plugins/files | Create/upload a plugin file before creating a trigger |
| PUT /api/v3/plugins/files | Update a plugin file currently referenced by a trigger |
| PUT /api/v3/plugins/directory | Replace the entire contents of a multi-file plugin directory |
| POST /api/v3/configure/plugin_environment/install_packages | Install Python packages into the plugin environment |
| POST /api/v3/configure/plugin_environment/install_requirements | Install packages from a requirements file |

Updating a multi-file plugin directory replaces the file listing in the directory. Send all required files, including `__init__.py` and helper modules. The file update endpoint does not update plugins referenced with the `gh:` prefix; for remote plugins, follow the version's refresh/disable/enable workflow.

Package installation is synchronous and can block until installation finishes. Some releases may return a success status even when internal package installation fails; after installation, test importing the package in a plugin test before relying on it.

## 10. Python Dependencies and Execution Environment

Plugins can use Python standard library modules and third-party packages installed in the plugin environment.

Example requirements file:

~~~text
requests==2.32.3
python-dateutil==2.9.0.post0
~~~

Install packages using the `install_packages` API or from `requirements.txt` using `install_requirements`. The requirements path can be absolute or relative to the plugin directory per the API contract.

Dependency management principles:

- Pin versions for critical packages to reduce unexpected changes.
- Only install packages the plugin genuinely requires.
- Verify imports via a plugin test after installation.
- Verify compatibility among packages, the bundled Python runtime, and the InfluxDB release.
- Do not assume packages installed on the host machine are automatically available in the embedded plugin environment.
- Plan dependency updates like rollback-capable production changes.

## 11. Designing Safe and Operable Plugins

### 11.1. Avoiding Write Trigger Loops

A plugin bound to `all_tables` that writes back into the database can trigger itself when output is flushed. This can create a write loop.

Mitigations:
- Prefer `table:source_table` over `all_tables` when only one source is needed.
- If using `all_tables`, skip output tables at the top of the function.
- Write outputs to a separate table with no trigger attached to the output.
- Set clear source tags/fields to investigate derived data.

Example skipping output tables:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    for batch in table_batches:
        if batch["table_name"] == "cpu_alerts":
            continue
        # Process remaining source tables.
~~~

### 11.2. Idempotency and Retries

A plugin may re-run due to retries, client request retries, or data flushed across multiple batches. Do not assume each event is processed strictly once unless the API contract guarantees it.

For important side effects:
- Derive an event key or idempotency key from source data.
- Persist processing state durably if deduplication must survive restarts.
- Avoid sending duplicate alerts on invocation retries.
- Do not rely solely on in-RAM cache as proof an event was processed.

### 11.3. Bounding Time and Volume

Plugins run inside the database process, so long-running processing can impact server resources. Follow these practices:

- Limit row counts and query time ranges.
- Filter by timestamp and appropriate tags.
- Avoid loading entire table histories in a single invocation.
- Set timeouts when calling external services.
- Do not run infinite loops or long synchronous waits.
- Choose `run_async` based on independence and load capacity.

### 11.4. Care with Cache and Concurrency

The cache is shared memory scoped per trigger or globally. If `run_async=true`, multiple invocations can read/write the same key concurrently. Use namespaced keys, appropriate TTLs, and race-condition handling logic.

The cache is wiped on server restart. Do not substitute cache for a state table if state must persist durably or be auditable.

### 11.5. Handling Cancellation Properly

When the server shuts down or a trigger is disabled/deleted, running invocations may be cancelled. Logging, query, and write APIs can raise `KeyboardInterrupt`. This inherits from `BaseException`, not `Exception`.

Do not write:

~~~python
try:
    run_long_task()
except BaseException:
    pass
~~~

This pattern can swallow the engine's cancellation signal. If cleanup is needed, use `try/finally`; do not block cancellation or keep the process spinning indefinitely.

### 11.6. Securing HTTP Endpoints and Logs

- Use least-privilege tokens and never hardcode tokens into plugins.
- Do not assume the `Authorization` header exists in `request_headers`; the engine strips it before the plugin runs.
- Validate query parameters and JSON bodies before querying/writing.
- Never concatenate raw input into SQL; use named parameters in `influxdb3_local.query`.
- Never log tokens, secrets, or sensitive payloads.
- Expose HTTP triggers only when needed and restrict callers per your deployment's security model.

## 12. Comprehensive Example: CPU Alerting from WAL Rows

The following plugin receives batches from the `cpu` table, checks thresholds, and writes alerts to `cpu_alerts`. It preserves the source timestamp so alerts align with measurement time:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    threshold = float(args.get("threshold", "90"))
    output_table = args.get("output_table", "cpu_alerts")

    for batch in table_batches:
        if batch["table_name"] != "cpu":
            continue

        for row in batch["rows"]:
            usage = row.get("usage_system")
            if usage is None or float(usage) < threshold:
                continue

            line = LineBuilder(output_table)
            host = row.get("host")
            if host is not None:
                line.tag("host", str(host))

            line.float64_field("observed_usage", float(usage))
            line.float64_field("threshold", threshold)
            line.string_field("alert_type", "cpu_high")

            timestamp_ns = row.get("time")
            if timestamp_ns is not None:
                line.time_ns(int(timestamp_ns))

            influxdb3_local.write(line)
~~~

Create the trigger:

~~~bash
influxdb3 create trigger \
  --database telemetry \
  --path cpu_alert.py \
  --trigger-spec "table:cpu" \
  --trigger-arguments "threshold=90,output_table=cpu_alerts" \
  cpu_alert_trigger
~~~

To test, run `influxdb3 test wal_plugin` with sample Line Protocol before enabling the trigger. During testing, verify that the plugin reads the exact column names and produces the expected output lines.

Note: this example focuses on API structure. If the same row can be processed multiple times or alerts trigger external side effects, add an idempotency key and duplicate-suppression policy.

## 13. Trigger and API Selection Matrix

| Need | Trigger | Primary input | Commonly used APIs |
| --- | --- | --- | --- |
| Inspect each batch written to a table | table:TABLE_NAME | table_batches | query, write, info/warn/error |
| Uniformly process multiple tables | all_tables | Multiple TableBatches | query, write, cache |
| Generate hourly reports | every:1h | schedule_time, args | query, write, cache |
| Run checks on a business schedule | cron:... | schedule_time, args | query, logging |
| Device lookup API | request:device-summary | query params, headers, body | query, response return |
| Event ingestion webhook | request:event-ingest | headers and JSON body | LineBuilder, write |
| Share small state across triggers | Varies by trigger | Per-invocation data | cache.put/get/delete |
| Diagnose plugins | Test CLI/API | Simulated inputs | Logs, test write results |

There is no single entry point that accepts every input type. The function signature must match the trigger specification; binding the wrong trigger type prevents the plugin from receiving the parameters the code expects.

## 14. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Plugin fails to load | Plugin directory unconfigured or wrong path | Check `--plugin-dir`, read permissions, and file existence |
| Manual binary install fails to initialize Python | Missing `python/` directory next to binary | Restore proper installation layout |
| Trigger created but invocations fail | Entry point mismatches trigger | Verify `process_writes`, `process_scheduled_call`, or `process_request` |
| `table_batch.table_name` fails | `TableBatch` is a dictionary | Use `table_batch["table_name"]` |
| Row casting error | Column value is `None` or a different type | Check for `None` and validate before casting |
| Incorrect timestamp display | Confused nanoseconds with seconds/milliseconds | Treat `time` as nanosecond integer |
| Query parameter error | `args` passes numbers instead of strings | Convert bind values to strings |
| Query fails to run Flux | Runtime query API supports only SQL | Rewrite in SQL or call another system per architecture |
| Writes not immediately visible | `write()` queues until plugin finishes | Check after invocation; use sync API only if truly needed |
| Write to `_internal` fails | Runtime blocks plugins from writing to this DB | Target an application-managed database |
| Empty HTTP response | Returned `bytes` or unsupported type | Return string/dict/list or valid tuple |
| Authorization header missing | Engine strips header before plugin runs | Do not rely on this header inside the plugin |
| Trigger disabled after error | `error_behavior=disable` | Check logs, fix error, and re-enable |
| Duplicate side effects | Retries or re-executed invocations | Design idempotency and deduplication |
| Plugin invoked concurrently | `run_async=true` | Evaluate race conditions and cache |
| Cache lost after restart | Cache resides only in RAM | Persist durable state to database |
| Plugin fails to import package | Package not installed in plugin environment | Install dependency and verify import in test |

### 14.1. Investigation Workflow

1. Confirm InfluxDB 3 Core version and that Processing Engine is enabled.
2. Check `--plugin-dir`/`INFLUXDB3_PLUGIN_DIR`, file permissions, and plugin layout.
3. Verify the exact entry point and function signature.
4. Run the `influxdb3 test` command matching the plugin type.
5. Inspect INFO, WARN, ERROR logs and invocation errors.
6. Verify trigger database, plugin filename, specification, and arguments.
7. Check row schemas, `None` handling, nanosecond timestamps, and SQL parameter types.
8. Check write outputs, trigger loops, and retries.
9. Check `run_async`, execution time, and cache TTLs.
10. After fixing, re-test, enable the trigger, and verify output.

## 15. Practice Exercises with Answers

**Exercise 1 — Choosing a trigger.** You need to process every batch written to the `sensor_readings` table. Which trigger and entry point should you use?

**Answer:** Use `table:sensor_readings`; the entry point is `process_writes(influxdb3_local, table_batches, args=None)`.

**Exercise 2 — TableBatch structure.** How do you read the table name and rows?

**Answer:** Use `batch["table_name"]` and `batch["rows"]`. `TableBatch` is a dictionary.

**Exercise 3 — Missing values.** A row lacks the `temperature_c` field. What does the plugin receive when calling `row.get("temperature_c")`?

**Answer:** `None`. Check before casting or computing.

**Exercise 4 — Timestamps.** What unit is `row["time"]`?

**Answer:** Integer nanoseconds since Unix epoch; do not treat it as seconds.

**Exercise 5 — Cron schedule.** Which specification runs a trigger at 06:00 AM on weekdays?

**Answer:** `cron:0 0 6 * * 1-5` using six-field cron with seconds first.

**Exercise 6 — Query API.** Does `influxdb3_local.query()` accept SQL or Flux? What type must the `host` bind value have?

**Answer:** This API executes SQL; bind values must be strings, e.g., `{"host": "edge-07"}`.

**Exercise 7 — Writing Line Protocol.** Which API creates a float temperature field and a sensor tag?

**Answer:** Use `LineBuilder("sensor_derived").tag("sensor_id", "s-17").float64_field("temperature_c", 23.7)` and call `influxdb3_local.write(line)`.

**Exercise 8 — Queued writes.** When is `influxdb3_local.write(line)` flushed?

**Answer:** Queued writes are flushed when the plugin returns. If synchronous writes are needed during plugin execution, use `write_sync()` with `no_sync` explicitly specified.

**Exercise 9 — Cache durability.** Can the cache be used to store state that must survive a server restart?

**Answer:** No. The cache is cleared on server restart; durable state must be stored in a database or appropriate storage.

**Exercise 10 — HTTP responses.** Why is `return None` not a valid response?

**Answer:** The engine only accepts a compatible response object, tuple, string, dictionary, list, or iterator. Unsupported return values cause a 500 error.

## 16. Pre-Production Plugin Operational Checklist

| Item | Question | Passing criteria |
| --- | --- | --- |
| Engine | Is the Processing Engine enabled? | Valid plugin directory configured |
| Plugin layout | Single-file or multi-file? | Correct filename or `__init__.py` |
| Entry point | Does the function match the trigger? | Signature matches API reference |
| Input | Checked `None` and schema? | Does not assume all columns always exist |
| Timestamp | Verified nanosecond/local time? | No precision or timezone mismatch |
| Arguments | Validated string-to-string `args`? | No blind casting |
| Query | Uses SQL and bind parameters? | No raw input concatenated into SQL |
| Write | Selected queued or synchronous? | Matches durability/latency requirements |
| LineBuilder | Valid fields and tags? | Has fields; valid keys |
| Cache | Proper TTL and cache scope? | Not using cache as durable store |
| Trigger settings | Appropriate `error_behavior`, `run_async`? | Retries and concurrency evaluated |
| Side effects | Is it idempotent? | Retries do not cause unintended duplicate effects |
| HTTP | Validated content type/body/response? | Returns supported type |
| Security | Not logging tokens/secrets? | Inputs validated |
| Testing | Ran plugin test? | Test writes do not mutate real data |
| Monitoring | Logging and output checks in place? | Failures can be investigated |

## 17. Version Scope and Differentiation from Other Mechanisms

This lesson describes the Processing Engine of InfluxDB 3 Core 3.x per the current Python API reference and API specification:

- Plugins are Python code in the plugin directory.
- Triggers connect plugins to WAL rows, schedules, or HTTP requests.
- The runtime injects `influxdb3_local` and `LineBuilder`.
- `query()` uses SQL and returns a list of row dictionaries.
- Write APIs generate Line Protocol and support both queued and synchronous modes.
- Cache is runtime memory, cleared on server restart.
- HTTP request plugins return responses in supported formats.

Distinguishing generations:

| Product | Extension/processing mechanism |
| --- | --- |
| InfluxDB OSS 1.x | InfluxQL Continuous Queries; no Python Processing Engine under this model |
| InfluxDB OSS 2.x | Flux Tasks and TSM ecosystem; does not use InfluxDB 3 `process_writes()` entry points |
| InfluxDB 3 Core | Embedded Python Processing Engine, plugins, and triggers |
| InfluxDB 3 Enterprise | Includes Processing Engine; check Enterprise docs and cluster configuration for the running release |

Do not confuse:
- Triggers configure when to invoke a plugin.
- Entry points are the Python functions invoked.
- `table_batches` is the input data for WAL triggers.
- `schedule_time` is the input timestamp for scheduled triggers.
- `query_params`, `request_headers`, and `request_body` are inputs for HTTP triggers.
- `influxdb3_local` is the runtime API; `LineBuilder` builds Line Protocol.
- The trigger HTTP endpoint `/api/v3/engine/...` differs from management endpoints `/api/v3/configure/...`.

## 18. Official Documentation for Reference

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — enabling the engine, plugin structure, trigger types, creating and managing plugins.
2. [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/) — WAL, scheduled, HTTP trigger flows, query/transform/write examples.
3. [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — entry point signatures, TableBatch, LineBuilder, query, write, cache, and exceptions.
4. [InfluxDB 3 Core — Extend plugins with API features and state management](https://docs.influxdata.com/influxdb3/core/plugins/extend-plugin/) — query/write, logging, and cache.
5. [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/) — trigger management, HTTP request endpoints, plugin tests, and dependency installation.
6. [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/) — enabling/disabling the engine and runtime behaviors.

> **Design principle:** plugins hold processing logic; triggers decide when they run and what inputs they receive; `influxdb3_local` provides the runtime API. Pick the right entry point, check types and missing values, use SQL parameters, manage writes/cache deliberately, and design retries and concurrency so side effects are not duplicated.