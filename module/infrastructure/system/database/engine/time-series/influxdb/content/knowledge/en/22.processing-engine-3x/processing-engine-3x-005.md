# Scheduled and HTTP Request Triggers by Supported Capabilities

> **Chapter:** Processing Engine (3.x). **Scope:** Creating and operating scheduled triggers and HTTP request triggers in the Processing Engine of InfluxDB 3 Core and Enterprise. This lesson focuses on `every:<DURATION>`/`cron:<EXPRESSION>` syntax, the `process_scheduled_call()` Python callback, `request:<path>` endpoints, the `process_request()` callback, trigger arguments, error/concurrency settings, HTTP authentication, and differences when running an Enterprise cluster. WAL triggers (`table:`/`all_tables`) are mentioned only to distinguish event types; write-event processing is not covered in depth.

## 1. The Processing Engine and Triggers

The Processing Engine is a Python environment embedded within the InfluxDB 3 process. Python plugins are fired by triggers and can query data, write data, emit logs, call external services, or respond to HTTP requests. This allows certain automation tasks to run alongside the database without standing up a separate worker service.

Within the scope of this lesson, there are two trigger types:

- **Scheduled triggers:** run on an `every:<DURATION>` interval or a `cron:<EXPRESSION>` schedule. Used for health checks, periodic calculations, reporting, and time-based collection tasks.
- **HTTP request triggers:** expose an `/api/v3/engine/<REQUEST_PATH>` endpoint via `request:<REQUEST_PATH>`. Used for webhooks, on-demand operations, or lightweight APIs tied to the database.

The Processing Engine in both **InfluxDB 3 Core** and **InfluxDB 3 Enterprise** supports scheduled triggers and HTTP request triggers per current documentation. Enterprise adds trigger coordination across process nodes in clusters; do not assume every cluster configuration command applies to Core.

### Learning Objectives

After this lesson, you will be able to:

- Verify the Processing Engine is enabled and plugins reside in the proper directory.
- Choose between `every:` and `cron:` for a periodic task.
- Write a proper `process_scheduled_call()` callback and read `schedule_time`.
- Create an HTTP endpoint with `request:<path>` and write a `process_request()` callback.
- Pass configuration via `trigger_arguments` and read it through `args`.
- Create triggers using the CLI or HTTP API.
- Select appropriate `run_async` and `error_behavior` settings.
- Inspect triggers, test plugins, read logs, and handle errors.
- Configure process nodes and `node-spec` to prevent duplicate scheduled executions in an Enterprise cluster.

## 2. Verifying the Processing Engine Is Enabled

The Processing Engine is enabled when the server is configured with `--plugin-dir` or the `INFLUXDB3_PLUGIN_DIR` environment variable.

| Installation method | Default status per InfluxDB 3 documentation |
|---|---|
| Docker image | Enabled, defaults to `INFLUXDB3_PLUGIN_DIR=/plugins` |
| DEB/RPM | Enabled, defaults to `/var/lib/influxdb3/plugins` |
| Binary/source | Disabled unless `plugin-dir` is configured |

If running from binary/source, start the server with a plugin directory:

```bash
influxdb3 serve \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --node-id influx-node-01 \
  --plugin-dir ~/.influxdb3/plugins
```

Adjust `--object-store`, `--data-dir`, and `--node-id` for your actual deployment. `--plugin-dir` is the directory the server uses to load plugins; trigger plugin paths must reside within this directory.

When using an archive installation, keep the `python/` directory alongside the `influxdb3` binary in the same installation tree. The Processing Engine uses the Python runtime bundled with InfluxDB; do not create a virtual environment with system Python to run plugins.

### 2.1. Preparing Plugins

A simple plugin is a `.py` file containing a callback with a signature matching the trigger. For example:

```text
plugins/
  scheduled_health.py
  webhook_handler.py
```

Plugins can be placed in subdirectories of `plugin-dir`, such as `monitoring/scheduled_health.py`. When creating a trigger, use a valid relative path within the plugin directory.

If third-party libraries are needed, install them into the plugin environment:

```bash
influxdb3 install package requests
```

Packages can be installed via the plugin environment HTTP API if automation is required. Processing Engine documentation recommends using the Python runtime bundled with InfluxDB. In tightly controlled environments, pre-install approved dependencies and then configure `--package-manager disabled`.

### 2.2. Plugin Deployment Permissions

Plugins are Python code executed inside the database process:

- Review code before deployment and test in a non-production environment.
- Uploading plugins with `--upload` requires an admin token; standard resource tokens are not permitted to upload or update plugin code.
- Plugin paths are validated to block `../`, absolute paths, and symlinks escaping the plugin directory.
- Never hardcode tokens, passwords, or webhook secrets into plugin files or logs.
- Plugins can consume CPU, memory, and execution time of the InfluxDB process; avoid infinite loops or long blocking operations.

## 3. Choosing the Right Trigger Type

| Need | Trigger specification | Python callback |
|---|---|---|
| Run every 5 minutes | `every:5m` | `process_scheduled_call()` |
| Run at 8 AM every day | `cron:0 0 8 * * *` | `process_scheduled_call()` |
| Run when a client calls a webhook endpoint | `request:webhook` | `process_request()` |
| Run when data is written to a table | `table:TABLE_NAME` | `process_writes()` |
| Run when data is written to any table | `all_tables` | `process_writes()` |

The last two rows are write/WAL triggers, listed to distinguish them from scheduled and HTTP triggers. They have different callbacks and lifecycles and do not use `process_scheduled_call()` or `process_request()`.

## 4. Scheduled Triggers: Periodic Execution

### 4.1. Using `every`

`every:<DURATION>` runs a plugin at a fixed time interval:

```bash
# Run every 5 minutes
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path scheduled_health.py \
  --trigger-spec "every:5m" \
  scheduled_health
```

Duration units supported by current CLI documentation:

| Unit | Example | Meaning |
|---|---|---|
| `s` | `every:30s` | 30 seconds |
| `m` | `every:5m` | 5 minutes |
| `h` | `every:1h` | 1 hour |
| `d` | `every:1d` | 1 day |
| `w` | `every:1w` | 1 week |
| `M` | `every:1M` | 1 month |
| `y` | `every:1y` | 1 year |

The maximum interval per current documentation is one year. Distinguish `m` (minutes) from `M` (months).

### 4.2. Using `cron`

`cron:<EXPRESSION>` uses six-field extended cron in this order:

```text
second minute hour day_of_month month day_of_week
```

Example running daily at 08:00:

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path daily_report.py \
  --trigger-spec "cron:0 0 8 * * *" \
  daily_report
```

Additional examples:

| Trigger specification | Schedule |
|---|---|
| `cron:0 0 8 * * *` | Every day at 08:00:00 |
| `cron:0 30 14 * * 5` | Fridays at 14:30:00 |
| `cron:0 0 0 1 * *` | First day of the month at midnight |
| `cron:0 */15 * * * *` | Every 15 minutes, at second 0 |

Processing Engine cron is a six-field format including seconds, unlike the five-field cron expressions common in some operating systems. Do not omit the seconds field when writing a trigger specification.

### 4.3. Timezones and Callback Timestamp

The callback receives the scheduled firing time via `schedule_time`. Per the Python API reference, this value:

- Is a timezone-naive `datetime` (`naive datetime`).
- Is constructed via `datetime.fromtimestamp()`, so it is expressed in the server's local timezone.
- Is truncated to whole seconds.

Accordingly, cron schedules and `schedule_time` interpretation logic must be designed around the server's timezone. If business logic requires UTC or a fixed timezone, configure the host timezone explicitly and convert intentionally in the plugin; do not assume `schedule_time` is UTC.

## 5. Writing the `process_scheduled_call()` Callback

A scheduled plugin defines the `process_scheduled_call()` function:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    influxdb3_local.info(
        f"Scheduled check fired at {schedule_time.isoformat()}"
    )

    # Trigger arguments are strings.
    threshold = float((args or {}).get("threshold", "80"))

    rows = influxdb3_local.query(
        """
        SELECT AVG(usage_user) AS avg_usage
        FROM cpu
        WHERE time >= now() - INTERVAL '15 minutes'
        """
    )

    avg_usage = rows[0]["avg_usage"] if rows else None
    if avg_usage is None:
        influxdb3_local.warn("No CPU samples found in the last 15 minutes")
        return

    if avg_usage >= threshold:
        influxdb3_local.warn(
            f"CPU usage {avg_usage:.2f} reached threshold {threshold:.2f}"
        )
    else:
        influxdb3_local.info(
            f"CPU usage {avg_usage:.2f} is below threshold {threshold:.2f}"
        )
```

In this example:

- `influxdb3_local` is the runtime object passed by InfluxDB; no import is needed.
- `schedule_time` is the scheduled timestamp at which the callback fired.
- `args` is a `str -> str` mapping taken from `trigger_arguments`.
- `influxdb3_local.query()` executes SQL and returns a list of row dictionaries.
- `info()`, `warn()`, and `error()` write logs to the Processing Engine.

Table and field names in SQL must match your database schema. The example uses the `cpu` table with a `usage_user` field; if your actual data uses different names, substitute the exact names.

### 5.1. Passing Configuration to Scheduled Plugins

The CLI uses `--trigger-arguments` with comma-separated `key=value` pairs:

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path scheduled_health.py \
  --trigger-spec "every:5m" \
  --trigger-arguments "threshold=85" \
  scheduled_health
```

Inside the plugin, `args["threshold"]` is the string `"85"`; convert it to `float` or `int` before numeric comparisons. The HTTP API accepts a JSON `trigger_arguments` object, though values are still passed to the plugin as strings.

Avoid commas inside CLI values if they would be parsed as delimiters between key/value pairs. For complex configuration, prefer the JSON API or a dedicated configuration file.

## 6. Creating a Scheduled Trigger via HTTP API

The trigger creation endpoint is `POST /api/v3/configure/processing_engine_trigger`. A schedule configuration request looks like:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/configure/processing_engine_trigger" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "telemetry",
    "trigger_name": "scheduled_health",
    "plugin_filename": "scheduled_health.py",
    "trigger_specification": "every:5m",
    "trigger_settings": {
      "run_async": false,
      "error_behavior": "log"
    },
    "trigger_arguments": {
      "threshold": "85"
    },
    "disabled": false
  }'
```

Key fields:

| Field | Role |
|---|---|
| `db` | Database bound to the trigger |
| `trigger_name` | Trigger identifier |
| `plugin_filename` | Plugin file in the plugin directory |
| `trigger_specification` | `every:<DURATION>` or `cron:<EXPRESSION>` |
| `trigger_settings` | Concurrency and error-handling behavior |
| `trigger_arguments` | Configuration mapping passed into `args` |
| `disabled` | Creates the trigger in disabled state if `true` |

Administrative requests require a token with appropriate privileges. Use HTTPS in TLS-enabled environments; replace `localhost`, database, and token per your deployment.

## 7. HTTP Request Triggers: Creating On-Demand Endpoints

### 7.1. Configuring the Request Path

`request:<REQUEST_PATH>` creates the endpoint:

```text
/api/v3/engine/<REQUEST_PATH>
```

Example creating `/api/v3/engine/webhook`:

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path webhook_handler.py \
  --trigger-spec "request:webhook" \
  webhook_processor
```

Once the trigger is created and enabled, clients can call the endpoint via HTTP `GET` or `POST`. The endpoint is bound to the database in which the trigger was created.

### 7.2. Writing the `process_request()` Callback

An HTTP request plugin defines:

```python
import json


def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    try:
        payload = json.loads(request_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        body = json.dumps({"error": "Request body must be valid JSON"})
        return (body, 400, {"Content-Type": "application/json"})

    event_type = payload.get("event_type")
    device_id = payload.get("device_id")

    if not isinstance(event_type, str) or not event_type:
        body = json.dumps({"error": "event_type is required"})
        return (body, 400, {"Content-Type": "application/json"})

    accepted_event = (args or {}).get("accepted_event", "threshold_exceeded")
    if event_type != accepted_event:
        body = json.dumps({"error": "Unsupported event type"})
        return (body, 422, {"Content-Type": "application/json"})

    influxdb3_local.info(
        f"Received {event_type} for device {device_id or 'unknown'}"
    )

    return {
        "accepted": True,
        "event_type": event_type,
        "device_id": device_id,
    }
```

The callback signature receives:

- `query_params`: URL query string as a string-to-string mapping.
- `request_headers`: request headers with header names lowercased.
- `request_body`: raw body bytes; UTF-8 decode before parsing JSON.
- `args`: trigger arguments configured when creating the trigger.

The current Python API reference states explicitly that the client's `Authorization` header is stripped before passing `request_headers` to the plugin. Therefore, the plugin cannot read back the Bearer token from this mapping. If application-level webhook/caller authentication is required, enforce authentication at a gateway/reverse proxy or use a custom header verified with a securely managed secret. Never write secrets into source code or logs.

### 7.3. Supported Response Types

`process_request()` must return a value convertible to an HTTP response:

| Return value | Behavior |
|---|---|
| `dict` or `list` | JSON response, defaults to HTTP 200 |
| `str` | Text body, defaults to HTTP 200 |
| `(body, status)` | Body and status code per Flask conventions |
| `(body, status, headers)` | Body, status, and headers |
| Flask-style response object | Only supports objects satisfying the documented interface |

Do not return `None` or an arbitrary object; the request will fail with 500. Do not return `bytes` expecting the raw body to pass through: the API reference warns that `bytes` is treated as an integer iterable and can yield an empty body. Return a string, dictionary, or list instead.

## 8. Creating an HTTP Request Trigger via HTTP API

Example configuring a webhook via `POST /api/v3/configure/processing_engine_trigger`:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/configure/processing_engine_trigger" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "telemetry",
    "trigger_name": "webhook_processor",
    "plugin_filename": "webhook_handler.py",
    "trigger_specification": "request:webhook",
    "trigger_settings": {
      "run_async": false,
      "error_behavior": "log"
    },
    "trigger_arguments": {
      "accepted_event": "threshold_exceeded"
    },
    "disabled": false
  }'
```

Calling the endpoint:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/engine/webhook" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "event_type": "threshold_exceeded",
    "device_id": "pump-07",
    "value": 92.4
  }'
```

The API reference states the on-request endpoint can return 200 when the plugin executes, 400 on malformed requests, 401 when unauthenticated, 404 when the plugin is not found, and 500 when execution fails. Specific responses also depend on what the callback returns.

## 9. Trigger Settings: Concurrency and Error Handling

### 9.1. Synchronous vs. Asynchronous Execution

By default, triggers run synchronously: each instance waits for the previous instance to finish before starting. You can enable `run_async` to allow multiple instances of the same trigger to execute concurrently.

| Configuration | Behavior | Suitable when |
|---|---|---|
| `run_async: false` | Runs of the same trigger queue and wait for the prior run to finish | Tasks that must avoid overlapping |
| `run_async: true` | Multiple runs may execute concurrently | Independent tasks with controlled concurrency |

CLI example:

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path webhook_handler.py \
  --trigger-spec "request:webhook" \
  --run-asynchronous \
  webhook_processor_async
```

When asynchronous mode is enabled, do not assume completion order matches request arrival order. If the plugin updates shared state, writes to the same time range, or calls external APIs, design idempotency keys, locks/synchronization, or duplicate-processing protection.

### 9.2. Choosing `error_behavior`

There are three error-handling behaviors:

| Value | Behavior |
|---|---|
| `log` | Default; writes errors to stdout and `system.processing_engine_logs` |
| `retry` | Retries execution immediately after an error |
| `disable` | Automatically disables the trigger on error; must be re-enabled after fixing |

`retry` can cause external actions to run multiple times if the plugin already sent a request or wrote data before raising an error. Therefore, plugins with side effects should be idempotent or check a transaction key before retrying. `disable` fits critical triggers where errors must be addressed by an operator before continuing.

### 9.3. Trigger Arguments

`trigger_arguments` passes static configuration from the trigger into the plugin. Values are provided as `Dict[str, str]`; for example:

```json
{
  "threshold": "90",
  "lookback": "15m",
  "notification_channel": "ops"
}
```

Plugins must check key existence, cast types, and validate value ranges. Do not trust configuration values blindly just because they come from a trigger; wrong value types can crash the callback at runtime.

## 10. Enterprise Clusters: Process Nodes and `node-spec`

In single-node Core or Enterprise, the Processing Engine runs on the server where the plugin directory is enabled. In an Enterprise cluster, documentation recommends running the Processing Engine on a dedicated process node:

```bash
influxdb3 serve \
  --mode=process \
  --plugin-dir /var/lib/influxdb3/plugins \
  --node-id process-01 \
  --cluster-id telemetry-prod
```

Process nodes do not store writes and do not directly answer data queries. Plugins use the internode protocol to query query nodes, write via ingest nodes, and ship logs to ingest nodes. Ingest/query nodes must be configured with `--internode-bind-addr` per the cluster guide.

### 10.1. Pinning Triggers to the Right Process Node

In an Enterprise cluster, `--node-spec` defines which process nodes own the trigger:

- The default `all` assigns trigger ownership to every process node.
- For scheduled triggers, each process node has its own scheduler; leaving `all` can cause the same schedule to fire multiple times.
- For HTTP request triggers, the route exists on the node owning the trigger. Calling the wrong node can return 404 or 405.

Therefore, in clusters, pin triggers to a chosen process node:

```bash
influxdb3 create trigger \
  --host http://process-01:8181 \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path scheduled_health.py \
  --trigger-spec "every:5m" \
  --node-spec "nodes:process-01" \
  scheduled_health
```

Create the request trigger on the same process node and send requests to that node:

```bash
influxdb3 create trigger \
  --host http://process-01:8181 \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path webhook_handler.py \
  --trigger-spec "request:webhook" \
  --node-spec "nodes:process-01" \
  webhook_processor
```

`--node-spec` is an Enterprise option for process node selection; do not add it to Core commands. If multiple process nodes are specified, keep plugin files and Python packages synchronized across all nodes capable of running the trigger. When replacing a process node, update trigger ownership and endpoint routing.

## 11. Managing Triggers and Observing Execution

### 11.1. Listing Triggers

You can view the database summary:

```bash
influxdb3 show summary \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN"
```

Or inspect the system table:

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table processing_engine_triggers
```

The system table helps verify trigger names, plugins, trigger specifications, and disabled status. In an Enterprise cluster, this table does not necessarily reflect full node ownership (`node-spec`); check logs containing `node_id` or process node configurations.

### 11.2. Enabling, Disabling, and Deleting Triggers

Pause a trigger:

```bash
influxdb3 disable trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  webhook_processor
```

Re-enable after fixing the plugin:

```bash
influxdb3 enable trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  webhook_processor
```

Delete a trigger when no longer needed:

```bash
influxdb3 delete trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --force \
  webhook_processor
```

Deleting a trigger does not delete time-series data previously written by the plugin. Evaluate data lifecycle separately if the plugin created derived tables or measurements.

### 11.3. Reading Trigger Logs

Plugins can log:

```python
influxdb3_local.info("Plugin started")
influxdb3_local.warn("No rows found")
influxdb3_local.error("External endpoint returned an error")
```

Logs are stored in `system.processing_engine_logs` of the database bound to the trigger; `_internal` also aggregates logs across triggers:

```sql
SELECT
    event_time,
    trigger_name,
    log_level,
    log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'scheduled_health'
ORDER BY event_time DESC
LIMIT 20
```

Run via CLI:

```bash
influxdb3 query \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SELECT event_time, log_level, log_text
   FROM system.processing_engine_logs
   WHERE trigger_name = 'scheduled_health'
   ORDER BY event_time DESC
   LIMIT 20"
```

To inspect logs across all databases:

```bash
influxdb3 query \
  --database _internal \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SELECT event_time, trigger_name, log_level, log_text
   FROM system.processing_engine_logs
   ORDER BY event_time DESC
   LIMIT 50"
```

The log table helps verify business logic. Python tracebacks and plugin initialization errors may appear in the process node/server logs; when the log table lacks sufficient detail, check the InfluxDB process logs.

## 12. Testing Plugins Before Enabling Production Schedules

### 12.1. Testing Scheduled Plugins

The CLI provides `influxdb3 test schedule_plugin`. Example:

```bash
influxdb3 test schedule_plugin \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --input-arguments "threshold=85" \
  --schedule "0 0 * * * ?" \
  "$PLUGIN_DIR/scheduled_health.py"
```

Note: the `--schedule` option of the test command uses Quartz cron syntax. That is the test runner's syntax; actual triggers still use trigger specifications like `cron:0 0 8 * * *` or `every:5m`. Do not copy the test cron string verbatim into `--trigger-spec` without converting it.

During plugin tests, queries read data from the specified server; writes are not sent to the real database, but returned in the test result. This lets you inspect write behavior without causing production data side effects.

### 12.2. Testing HTTP Plugins

After creating the trigger in a development environment, call the endpoint with a sample request:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/engine/webhook" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{"event_type":"threshold_exceeded","device_id":"pump-07"}'
```

Verify simultaneously:

1. Returned HTTP status and body.
2. `INFO`, `WARN`, and `ERROR` logs of the trigger.
3. Queries/writes performed by the plugin.
4. Edge cases: empty body, invalid JSON, missing fields, and invalid payloads.
5. Repeated requests to verify idempotent handling.

## 13. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Trigger creation command fails to work | Processing Engine disabled or missing `plugin-dir` | Check `--plugin-dir`, `INFLUXDB3_PLUGIN_DIR`, and startup logs |
| Plugin not found | Wrong filename or file not in plugin directory | Verify path, filename, and upload permissions |
| Callback does not fire on schedule | Trigger disabled, wrong cron field count, or trigger created on another node | Check `processing_engine_triggers`, schedule, and node ownership |
| Schedule runs twice in Enterprise cluster | Trigger owned by all process nodes (`node-spec all`) | Pin trigger using `--node-spec nodes:<process-node-id>` |
| Cron runs at wrong hour | Treated `schedule_time` as UTC when it is naive server-local datetime | Verify server timezone and convert explicitly |
| `args["threshold"]` causes type error | Trigger arguments are always strings | Cast with `float()`/`int()` and handle parse errors |
| HTTP endpoint returns 404 | Wrong request path or wrong process node called | Verify `request:<path>` and `/api/v3/engine/<path>` route |
| HTTP endpoint returns 405 | Request sent to a node not running Processing Engine | Send to the process node owning the route |
| Plugin cannot read Authorization | Engine strips client Authorization header before passing headers to plugin | Authenticate at gateway or use an appropriate custom header/secret |
| HTTP request returns 500 despite plugin running | Callback returned `None`, unsupported object, or `bytes` | Return dict/list/string or valid response tuple |
| Trigger retry causes duplicate webhooks | `error_behavior=retry` re-executes after error | Design idempotency keys and handle duplicate side effects |
| Overlapping executions | `run_async=true` while prior run has not finished | Disable async or ensure concurrency-safe logic |
| Trigger auto-disables | `error_behavior=disable` and a run hit an error | Read logs, fix plugin, then re-enable |
| Log table has no new rows | Querying wrong database or traceback exists only in server log | Check trigger database, `_internal`, and process node logs |
| Package import fails | Installed into system Python instead of plugin environment or incompatible package | Use `influxdb3 install package` and verify import in runtime |

## 14. Lab: Setting Up a Scheduled Trigger for CPU Monitoring

This lab assumes the `telemetry` database has a `cpu` table and `usage_user` field. If your schema differs, substitute the appropriate table/field.

### Step 1 — Create the Plugin

Save `scheduled_health.py` in the plugin directory:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    threshold = float((args or {}).get("threshold", "85"))

    rows = influxdb3_local.query(
        """
        SELECT AVG(usage_user) AS avg_usage
        FROM cpu
        WHERE time >= now() - INTERVAL '15 minutes'
        """
    )

    avg_usage = rows[0]["avg_usage"] if rows else None
    if avg_usage is None:
        influxdb3_local.warn("No CPU data in the last 15 minutes")
        return

    if avg_usage >= threshold:
        influxdb3_local.warn(
            f"High CPU average: {avg_usage:.2f}, threshold: {threshold:.2f}"
        )
    else:
        influxdb3_local.info(
            f"CPU average: {avg_usage:.2f}, threshold: {threshold:.2f}"
        )
```

### Step 2 — Test the Callback

```bash
influxdb3 test schedule_plugin \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --input-arguments "threshold=85" \
  "$PLUGIN_DIR/scheduled_health.py"
```

Confirm output and logs show no query or argument parsing errors.

### Step 3 — Create a Trigger Running Every 5 Minutes

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path scheduled_health.py \
  --trigger-spec "every:5m" \
  --trigger-arguments "threshold=85" \
  --error-behavior log \
  scheduled_health
```

### Step 4 — Inspect Triggers and Logs

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table processing_engine_triggers

influxdb3 query \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SELECT event_time, log_level, log_text
   FROM system.processing_engine_logs
   WHERE trigger_name = 'scheduled_health'
   ORDER BY event_time DESC
   LIMIT 20"
```

### Step 5 — Stop the Lab

```bash
influxdb3 disable trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  scheduled_health
```

After stopping the lab, you can delete the trigger if you do not need to keep the configuration. Source data in the `cpu` table is unaffected by disabling the trigger.

## 15. Lab: Creating an On-Demand HTTP Webhook

### Step 1 — Create the Plugin

Save `webhook_handler.py`:

```python
import json


def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    try:
        payload = json.loads(request_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return (
            json.dumps({"error": "invalid JSON"}),
            400,
            {"Content-Type": "application/json"},
        )

    event_type = payload.get("event_type")
    device_id = payload.get("device_id")
    expected_event = (args or {}).get("accepted_event", "threshold_exceeded")

    if event_type != expected_event:
        return (
            json.dumps({"error": "unsupported event"}),
            422,
            {"Content-Type": "application/json"},
        )

    influxdb3_local.info(
        f"Webhook accepted: event={event_type}, device={device_id}"
    )
    return {
        "accepted": True,
        "event_type": event_type,
        "device_id": device_id,
    }
```

### Step 2 — Create the HTTP Trigger

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path webhook_handler.py \
  --trigger-spec "request:webhook" \
  --trigger-arguments "accepted_event=threshold_exceeded" \
  webhook_processor
```

### Step 3 — Call the Endpoint

```bash
curl --request POST \
  "http://localhost:8181/api/v3/engine/webhook" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "event_type": "threshold_exceeded",
    "device_id": "pump-07",
    "value": 92.4
  }'
```

The expected result is JSON containing `accepted: true`. If invalid JSON or an unsupported event type is sent, the plugin returns 400 or 422. Check logs to confirm the request was processed.

### Step 4 — Stop and Delete the Test Trigger

```bash
influxdb3 disable trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  webhook_processor

influxdb3 delete trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --force \
  webhook_processor
```

## 16. Production Deployment Checklist

- [ ] Identified running InfluxDB 3 Core or Enterprise edition/version.
- [ ] Processing Engine enabled with `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR`.
- [ ] Plugin file resides in the plugin directory and has been reviewed.
- [ ] Python dependencies installed into a compatible plugin environment.
- [ ] Scheduled triggers use valid `every:` or six-field cron syntax.
- [ ] Confirmed server timezone and `schedule_time` interpretation.
- [ ] HTTP triggers use unique request paths and route properly to `/api/v3/engine/<path>`.
- [ ] Callback matches the `process_scheduled_call()` or `process_request()` signature.
- [ ] Plugin validates and checks `args`, query parameters, headers, and request body.
- [ ] Does not expect the plugin to read the client Authorization header.
- [ ] HTTP responses use supported types; never return `None` or `bytes`.
- [ ] `run_async` enabled only when logic is concurrency-safe.
- [ ] `error_behavior` chosen intentionally; side effects are idempotent if retrying.
- [ ] Trigger arguments validated for type and value bounds.
- [ ] Tested plugins before enabling production triggers.
- [ ] Verified `system.processing_engine_triggers` and `system.processing_engine_logs`.
- [ ] Enterprise clusters pin triggers with `--node-spec` and route requests to the process node owning the trigger.
- [ ] Procedures exist to disable, update, enable, and roll back plugins.
- [ ] Secrets are absent from source code, request logs, and error messages.

## 17. Key Takeaways and References

- The Processing Engine is an embedded Python runtime in InfluxDB 3; both Core and Enterprise support scheduled triggers and HTTP request triggers.
- Scheduled triggers use `every:<DURATION>` or `cron:<EXPRESSION>`; cron is a six-field expression including seconds.
- The scheduled callback is `process_scheduled_call(influxdb3_local, schedule_time, args=None)`. `schedule_time` is a naive datetime in the server's local timezone, truncated to seconds.
- HTTP triggers use `request:<REQUEST_PATH>` and the endpoint `/api/v3/engine/<REQUEST_PATH>`.
- The HTTP callback is `process_request(influxdb3_local, query_params, request_headers, request_body, args=None)`. Headers are lowercased; client Authorization is stripped before the callback.
- HTTP handlers must return a dict/list/string or valid response tuple; never return `None` or `bytes` expecting a raw body.
- `trigger_arguments` is a string-to-string mapping; cast types and validate values in the plugin.
- Triggers are synchronous by default; `run_async` allows multiple instances to run in parallel.
- `error_behavior` supports `log`, `retry`, and `disable`. Retries can repeat side effects if the plugin is not idempotent.
- In Enterprise clusters, pin scheduled/request triggers to a process node using `--node-spec`; call HTTP endpoints on the process node owning the route to avoid duplicate scheduled runs or 404/405 errors.
- Logs are written to `system.processing_engine_logs`; trigger configuration appears in `system.processing_engine_triggers`.

Official Documentation:

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — enabling Processing Engine, creating scheduled/HTTP triggers, trigger arguments, run mode, and error behavior.
2. [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — callback signatures, request responses, query/write APIs, and logs.
3. [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/) — trigger management endpoints and on-request endpoints.
4. [InfluxDB 3 Core — influxdb3 create trigger](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/trigger/) — CLI syntax, trigger specifications, and options.
5. [InfluxDB 3 Core — Test a scheduling plugin](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/test/schedule_plugin/) — testing scheduled plugins and input arguments.
6. [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/) — `system.processing_engine_logs`, `system.processing_engine_triggers`, and plugin files.
7. [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/) — trigger types and running plugins on Enterprise.
8. [InfluxDB 3 Enterprise — influxdb3 create trigger](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/create/trigger/) — `--node-spec` option and trigger CLI.
9. [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/) — coordinating triggers, calling requests, and managing process nodes in a cluster.