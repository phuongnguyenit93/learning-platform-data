# Data-Write Triggers and Their Relationship with the WAL

> **Chapter:** Processing Engine (3.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Explains Processing Engine data-write triggers in InfluxDB 3: how triggers fire when data is flushed to the Write-Ahead Log (WAL), how plugins receive written row batches via `process_writes()`, and how this mechanism relates to durability, query availability, Parquet persistence, retries, replay, and cluster operations.

## 1. What Is a Write Trigger?

The InfluxDB 3 Processing Engine is a Python environment embedded in the server. Plugins can be invoked by three trigger types:

| Trigger type | Specification | When the plugin runs | Entry point |
|---|---|---|---|
| Data write (WAL rows) | `table:TABLE_NAME` or `all_tables` | When table data is flushed to the WAL | `process_writes()` |
| Scheduled | `every:DURATION` or `cron:EXPRESSION` | On an interval or cron schedule | `process_scheduled_call()` |
| HTTP request | `request:REQUEST_PATH` | When a client calls the configured endpoint | `process_request()` |

This lesson focuses on data-write triggers, also called WAL triggers. This trigger type receives data rows newly written by InfluxDB into the WAL and passes them to a Python plugin for processing. Typical use cases:

- Checking thresholds on sensor data right after ingestion.
- Normalizing or enriching incoming data.
- Generating derived metrics or secondary tables.
- Recording anomaly events and emitting alerts.
- Syncing a subset of data to another system.

The key point is that the trigger is tied to **WAL flush events**, not directly to each HTTP request or each Line Protocol line. A single flush can contain many rows batched across multiple write requests; the plugin receives batches delivered by the engine, not the original request boundaries.

## 2. Where Does the WAL Sit in the InfluxDB 3 Write Path?

### 2.1. Stages of the Write Path

When a client writes data to InfluxDB 3, the data passes through these main stages:

~~~mermaid
flowchart TD
    A["Client sends write request"] --> B["Validate line protocol and schema"]
    B --> C["In-memory write buffer"]
    C --> D["Flush buffer to WAL in object store"]
    D --> E["WAL write trigger receives new row batch"]
    D --> F["Data moves to queryable buffer"]
    F --> G["Queries can read new data"]
    F --> H["Periodic persistence to Parquet"]
    E --> I["Python plugin processes batch"]
    I --> J["Query / write derived data / log / external action"]
~~~

The WAL (Write-Ahead Log) is the durability layer for new data before it is organized into Parquet files. InfluxDB 3 Core and Enterprise flush the write buffer to the WAL in object storage every **1 second** by default. The actual flush interval depends on configuration and may trigger earlier when the buffer reaches its limit.

Once WAL persistence completes, data is placed into the queryable buffer so queries can read newly arrived points. Converting data into Parquet is a subsequent persistence step, defaulting to a longer interval (10 minutes in documented Core configurations).

### 2.2. When Is the Trigger Invoked?

With the `table:sensor_readings` specification, the Processing Engine invokes the plugin when data for the `sensor_readings` table is flushed to the WAL. With `all_tables`, the plugin is invoked for tables in the configured database.

Conceptual sequence:

1. InfluxDB receives the write and validates data.
2. Data is held in the write buffer.
3. The buffer is flushed as a WAL object in object storage.
4. The WAL trigger receives the corresponding batch of rows and calls `process_writes()`.
5. The plugin processes the rows and may query, write new data, or log.
6. InfluxDB continues managing the queryable buffer and Parquet persistence along the write path.

The firing milestone is the WAL flush, not Parquet file creation. You do not need to wait for compaction or Parquet persistence to run plugins.

### 2.3. Do Not Confuse WAL Triggers with Synchronous Pre-Write Hooks

A WAL trigger is not a hook that intercepts a write request to decide whether to accept or reject data before the database persists it. Data has already passed validation and been flushed to the WAL before the plugin processes it.

Therefore:

- Use write validation/schema to reject malformed data.
- Use write triggers to process data already accepted into the ingest path.
- If a plugin detects an anomaly, it can write an alert or audit record; do not assume the plugin will roll back the source point.
- If business logic requires the client to receive success only after custom Python rules finish running, a WAL trigger should not be treated as a synchronous request-response protocol for that requirement.

## 3. Relationship Between WAL Flush, Write Acknowledgement, and Durability

### 3.1. Default `no_sync=false`

In the InfluxDB 3 write API, `no_sync=false` is the default. The server acknowledges a write only after the WAL is flushed to object storage. This increases response latency but reduces the risk of data loss if the server crashes before persistence completes.

The WAL trigger also fires on that flush event. However, do not deduce that the client response waits for the entire Python plugin to finish. The write acknowledgement confirms WAL persistence status under WAL semantics; plugin execution is post-flush processing with its own concurrency/error settings.

### 3.2. When Using `no_sync=true`

`no_sync=true` allows the server to return a response before WAL persistence completes. This option reduces write latency but increases data-loss risk if the process crashes before data is persisted to object storage.

This means:

- An HTTP client may already have received an ACK while the WAL flush and WAL trigger have not yet completed.
- Do not use the HTTP response timestamp as proof that the plugin has already run.
- If data is critical or requires reliable downstream processing, consider keeping the default `no_sync=false`.
- Do not enable `no_sync=true` just to make dashboards look faster without evaluating durability.

### 3.3. Table Distinguishing Milestones

| Milestone | Meaning | Does it prove the plugin finished? |
|---|---|---|
| Write request accepted | Server received/validated the write per response semantics | No |
| WAL persisted | Data was flushed to the WAL object store | No |
| WAL trigger invoked | Engine called the plugin entry point for the batch | Not yet |
| Plugin completed | The `process_writes()` function returned | Yes, for that invocation |
| Derived write persisted | Data written by the plugin passed persistence per the write API used | Confirms only that output |
| Parquet persisted | Data was organized into Parquet storage | Unrelated to whether the trigger ran |

A WAL trigger connects ingestion and application processing. WAL durability and plugin completion are two distinct states that should be monitored separately.

## 4. Choosing a Trigger Specification: Single Table or All Tables?

### 4.1. `table:TABLE_NAME`

Use `table:TABLE_NAME` when the plugin processes only one specific table:

~~~bash
influxdb3 create trigger --trigger-spec "table:sensor_readings" --path "process_sensors.py" --database telemetry sensor_processor
~~~

Advantages:

- Scopes the trigger right at configuration time.
- Fewer irrelevant invocations.
- Reduces risk of the plugin accidentally processing output tables or system tables.
- Easier to measure throughput and processing cost of a single data stream.

This is usually the right choice when one plugin handles one specific data source.

### 4.2. `all_tables`

Use `all_tables` when the same plugin must apply across multiple tables in a database:

~~~bash
influxdb3 create trigger --trigger-spec "all_tables" --path "process_all_data.py" --database telemetry all_data_processor
~~~

The plugin must inspect `table_name` before processing. Do not assume all tables share the same schema or data types.

If the plugin writes output to a table in the same database, an `all_tables` trigger can receive the writes produced by the plugin itself. Without excluding output tables, the plugin can re-trigger itself, creating a data write loop.

Early filtering example:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    excluded = {"sensor_alerts", "sensor_derived"}

    for table_batch in table_batches:
        table_name = table_batch["table_name"]

        if table_name in excluded:
            continue

        rows = table_batch["rows"]
        # Process permitted source tables.
~~~

If you only need to watch a few tables, creating separate triggers per table is often easier to operate than an `all_tables` trigger with a long exclusion list.

## 5. What Data Does a Plugin Receive via `process_writes()`?

### 5.1. Entry Point

Plugins for WAL triggers must define a function compatible with the entry point:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    pass
~~~

- `influxdb3_local`: runtime object providing query, write, logging, and cache APIs.
- `table_batches`: list of written row batches, grouped by table.
- `args`: mapping of trigger arguments, where both keys and values are strings.

Do not import `influxdb3_local` from a Python package. The Processing Engine injects this object when invoking the plugin.

### 5.2. `TableBatch` Structure

Each element in `table_batches` is a dictionary:

~~~python
{
    "table_name": "sensor_readings",
    "rows": [
        {
            "time": 1735689600000000000,
            "site": "plant-a",
            "device": "s07",
            "temp_c": 28.4,
            "humidity": 71.2
        }
    ]
}
~~~

A `TableBatch` has two primary keys:

| Key | Type | Meaning |
|---|---|---|
| `table_name` | string | Name of the table containing the rows in the batch |
| `rows` | sequence of dictionaries | Rows newly written to the WAL |

Each row is a dictionary containing columns from the table schema, including tags, fields, and `time`. Columns without a value for that row may contain `None`. The `time` column value is provided as a nanosecond integer.

Access dictionary values by key:

~~~python
table_name = table_batch["table_name"]
rows = table_batch["rows"]

for row in rows:
    timestamp_ns = row["time"]
    device = row.get("device")
    temperature = row.get("temp_c")
~~~

Do not use `table_batch.table_name` as an attribute. `TableBatch` is a plain dictionary.

### 5.3. One Callback Can Contain Multiple Table Batches

With an `all_tables` trigger, a single callback can receive multiple batches, each representing one table. With a `table:sensor_readings` trigger, batches are restricted to that table.

Do not tie business logic to assumptions that:

- A callback always contains strictly one row.
- A callback corresponds to one HTTP write request.
- All rows in a batch share the same tag values.
- Every column is non-`None`.
- Batches always have a fixed size.

Design plugins to handle empty lists, large batches, missing values, and diverse tag combinations.

## 6. Building a Plugin to Process Newly Written Data

### 6.1. Example: Checking Temperature and Populating an Alert Table

Suppose the `sensor_readings` table has columns `site`, `device`, `temp_c`, and `time`. When temperature exceeds 80°C, the plugin writes an event to the `sensor_alerts` table.

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    threshold = float((args or {}).get("threshold", "80"))

    for table_batch in table_batches:
        if table_batch["table_name"] != "sensor_readings":
            continue

        for row in table_batch["rows"]:
            temperature = row.get("temp_c")
            site = row.get("site")
            device = row.get("device")
            timestamp_ns = row.get("time")

            if temperature is None or site is None or device is None or timestamp_ns is None:
                continue

            if float(temperature) <= threshold:
                continue

            alert = LineBuilder("sensor_alerts")
            alert.tag("site", str(site))
            alert.tag("device", str(device))
            alert.float64_field("observed_temp_c", float(temperature))
            alert.float64_field("threshold_temp_c", threshold)
            alert.string_field("alert_type", "high_temperature")
            alert.time_ns(int(timestamp_ns))

            # Use write_sync so write errors can be caught immediately in this invocation.
            influxdb3_local.write_sync(alert)
~~~

This example illustrates the processing flow:

1. Accept only batches from `sensor_readings`.
2. Skip rows missing required fields.
3. Compare temperature against the configured threshold.
4. Build an alert point preserving the source measurement's timestamp.
5. Write the alert to a separate table.

Because the trigger is configured as `table:sensor_readings`, writing to `sensor_alerts` does not re-trigger this trigger. If using `all_tables`, you must exclude `sensor_alerts` at the top of the function.

### 6.2. Passing Parameters via Trigger Arguments

You do not need to hardcode every threshold or table name in the plugin. Configuration can be passed via trigger arguments:

~~~bash
influxdb3 create trigger --database telemetry --path process_sensors.py --trigger-spec "table:sensor_readings" --trigger-arguments "threshold=80" sensor_processor
~~~

Inside the plugin:

~~~python
threshold = float((args or {}).get("threshold", "80"))
~~~

`args` is a string-to-string mapping. Validate values before use: thresholds must parse as numbers, table names must belong to an allowlist, and missing arguments must have explicit defaults.

### 6.3. Creating a Trigger via HTTP API

Triggers can be created via the endpoint:

`POST /api/v3/configure/processing_engine_trigger`

Example:

~~~bash
curl --request POST "http://localhost:8181/api/v3/configure/processing_engine_trigger" --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" --header "Content-Type: application/json" --data '{
  "db": "telemetry",
  "trigger_name": "sensor_processor",
  "plugin_filename": "process_sensors.py",
  "trigger_specification": "table:sensor_readings",
  "trigger_arguments": {
    "threshold": "80"
  },
  "trigger_settings": {
    "run_async": false,
    "error_behavior": "log"
  },
  "disabled": false
}'
~~~

Key fields:

| Field | Meaning |
|---|---|
| `db` | Database bound to the trigger |
| `trigger_name` | Trigger name |
| `plugin_filename` | Python file in the plugin directory |
| `trigger_specification` | `table:...` or `all_tables` for WAL triggers |
| `trigger_arguments` | Plugin-specific arguments |
| `trigger_settings` | Concurrency and error policies |
| `disabled` | Create the trigger in disabled or enabled state |

The Processing Engine must be enabled and the plugin must reside in `--plugin-dir` or the configured plugin repository location. With Docker and DEB/RPM installations, the plugin directory is typically preconfigured; with binary/source, enable it using `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR`.

## 7. A WAL Trigger Is Not an Arbitrary Raw WAL Consumer

The name WAL trigger can give the impression that the plugin opens WAL files directly or receives raw WAL records. In practice, plugins use the `process_writes()` entry point and receive `TableBatch` entries already decoded into dictionaries by the engine.

Distinction:

| WAL trigger | Self-implemented WAL consumer |
|---|---|
| Engine manages WAL position and invokes plugin | Application manages file reading/offsets/protocol itself |
| Plugin receives parsed row batches | Consumer may read lower-level records/formats depending on protocol |
| `process_writes()` entry point | Does not use this entry point API |
| Trigger configured by table or `all_tables` | Requires separate subscription/replication mechanism |
| Suited for near-ingest logic inside InfluxDB | Suited for dedicated streaming/CDC architectures if supported by the product |

Do not read WAL files directly from a plugin to parse them yourself. Use the `table_batches` data provided by the runtime. This prevents the plugin from depending on internal WAL formats.

WAL triggers also do not automatically construct a full audit trail for every HTTP write. If you need to trace request IDs, batch IDs, or producer event IDs, include those identifiers in the source data or business metadata readable by the plugin.

## 8. Handling Output Writes and Avoiding Loops

### 8.1. `write()` and `write_sync()`

The Processing Engine supports writing data with `influxdb3_local.write()` and `write_sync()`:

- `write()` puts the line into the plugin's write queue and buffers rows until the plugin function completes.
- `write_sync()` waits for the write operation to finish and can raise an exception right at the call site if the write fails.

When you need to be certain an output write succeeded before marking an invocation complete, `write_sync()` lets the plugin catch and handle errors directly. With queued `write()`, write errors occurring after the plugin returns cannot be caught inside the function; the engine may drop failing rows and record details in server logs.

Error-handling example:

~~~python
try:
    influxdb3_local.write_sync(alert)
except Exception as err:
    influxdb3_local.error(
        "write_sync failed",
        "error_type=" + type(err).__name__,
        "error=" + str(err)
    )
    raise
~~~

Do not swallow exceptions if the trigger must be retried or report failure. If a plugin only logs an ERROR and returns normally, the engine may consider the invocation finished without applying the retry policy.

### 8.2. Avoiding Self-Triggers

A plugin using `all_tables` that writes back to the same database can create a loop:

~~~text
source table write
      |
      v
all_tables trigger
      |
      v
plugin writes derived table
      |
      v
WAL flush for derived table
      |
      v
all_tables trigger fires again
~~~

Preventions:

1. Prefer `table:SOURCE_TABLE` when processing a single source.
2. If using `all_tables`, exclude output tables at the top of `process_writes()`.
3. Do not write output back into the source table itself unless you have explicit identity and termination conditions.
4. Use distinct output table names, such as `sensor_alerts` or `sensor_derived`.
5. Monitor invocation counts and write rates to detect loops.

### 8.3. Ensuring Replay-Safe Output Writes

A WAL trigger can be re-invoked due to retries, restarts, or multi-process-node configurations. Plugins should therefore design idempotent outputs:

- Use the source timestamp rather than generating a fresh random timestamp on every run.
- Use a stable tag set to identify the output record.
- Produce identical output values when reprocessing the same input.
- For external side effects like sending emails/webhooks, use event IDs/idempotency keys and a deduplication ledger.
- Do not assume each input point is processed strictly once by the plugin.

If every replay generates a new timestamp or a new UUID, output data can be duplicated even though the input represents a single logical event.

## 9. Retries, Concurrency, and Processing Order

### 9.1. `run_async=false`

When `run_async=false`, trigger invocations run sequentially; the next invocation must wait for the previous one to complete. This makes ordering easier to reason about when a plugin updates state or writes interdependent data.

The downside is that a slow batch can delay subsequent batches. Monitor processing latency, batch sizes, and backlog as ingestion volume grows.

### 9.2. `run_async=true`

When `run_async=true`, invocations can run concurrently, up to the server's `--async-trigger-concurrency-limit` (default 8 in Processing Engine docs). This increases throughput, but can cause:

- Completion order to differ from WAL flush order.
- Multiple invocations updating the same state/cache simultaneously.
- Multiple batches writing to the same output key.
- Contention over CPU/RAM resources.

Enable concurrency only when batches are independent or proper synchronization/idempotency mechanisms are in place. Do not rely on callback completion order as a business ordering guarantee when running asynchronously.

### 9.3. `error_behavior`

| Value | Behavior | When appropriate |
|---|---|---|
| `log` | Log errors and keep trigger active | Errors needing investigation without automatic retries |
| `retry` | Retry with exponential backoff up to 5 times; permanent errors are not retried | Transient errors such as temporary downstream service outages |
| `disable` | Disable trigger after error; requires manual re-enable | Plugin could cause harm if it keeps running with bad configuration |

Retries can cause the same batch to be processed again. Plugins must be safe under repeated execution. For schema errors or fixed invalid parameters, repeated retries will not resolve the root cause; validate configuration and apply proper error handling.

## 10. InfluxDB 3 Enterprise: WAL Triggers on Cluster Process Nodes

### 10.1. Why Use a Dedicated Process Node?

In an Enterprise cluster, the Processing Engine can run on a dedicated node with `--mode process`. This node does not accept ingestion writes or serve data queries; it reads the WAL of ingest nodes and executes plugins.

Benefits:

- Isolates Python plugin CPU/RAM from ingest/query nodes.
- Allows restarting or resource-limiting the process node independently.
- Centralizes plugin, Python package, and trigger execution management.

With InfluxDB 3 Enterprise **3.12.0 or later**, standalone process nodes can read the WAL of other ingest nodes via object storage. Prior to 3.12.0, standalone process nodes could not read WAL files from other nodes, so WAL triggers on a separate process node would not run. Verify the exact version before deploying this topology.

### 10.2. `node-spec` and the Risk of Duplicate Execution

In an Enterprise cluster, `node-spec` determines which process nodes own a trigger. Explicitly specify a node when you want one process node to handle an event:

~~~bash
influxdb3 create trigger --database telemetry --path process_sensors.py --trigger-spec "table:sensor_readings" --node-spec "nodes:process0" sensor_processor
~~~

If `node-spec` selects multiple process nodes, a WAL trigger can run multiple times for the same event. Do not assume the cluster automatically shards a single event across all selected nodes. Choose node ownership deliberately and design for idempotency even with a single node.

### 10.3. New Process Nodes Do Not Auto-Replay Full WAL History

When a process node first discovers an ingest node, it begins reading the WAL from the current position. The WAL trigger does not retroactively run for data written prior to that starting position.

When migrating plugins to a new process node, if business rules require processing every write, plan the migration: record the cutover point, pause writes if necessary, create the trigger, and verify the plugin runs before resuming ingestion. Skipped historical data must be handled via a separate backfill/query process rather than expecting the WAL trigger to scan backward.

### 10.4. Restarts and Replay Capability

A process node stores trigger/WAL position state in object storage and periodically snapshots that state. After a restart, the node resumes reading from the saved position if the required WAL files remain available.

An invocation in flight at restart time may be re-executed. If the process node stops for too long and the required WAL files are no longer available, you cannot assume all writes during the outage will be replayed. Monitor server logs, node status, and reconcile against source data to determine backfill needs.

### 10.5. Inter-Node Communication

In a process-node architecture:

| Operation | Target node |
|---|---|
| Send data writes | Ingest node |
| Query data or `system.processing_engine_logs` | Query node |
| Create triggers, install Python packages | Process node |
| Call request triggers `/api/v3/engine/...` | Process node |
| Enable/disable/delete triggers or stop node | Can be sent to the appropriate node per the admin API |

Plugins on a process node use the internode protocol to run queries on query nodes and send writes/logs through ingest nodes. If `--internode-bind-addr` is missing or `conn_info` is unreachable, queries/writes/logs from the plugin can fail even while the process node appears running.

## 11. Observing and Diagnosing WAL Triggers

### 11.1. Confirming Trigger Configuration

View the trigger list:

~~~sql
SELECT *
FROM system.processing_engine_triggers;
~~~

Check:

- `trigger_name` is correct.
- The bound database is correct.
- `trigger_specification` is `table:...` or `all_tables`.
- `plugin_filename` points to an existing file in the plugin directory.
- `disabled` is false.
- `trigger_settings` matches the intended concurrency/error behavior.

The system table confirms trigger configuration; do not use it alone to conclude callbacks have processed data successfully.

### 11.2. Reading Plugin Logs

Plugins can emit logs:

~~~python
influxdb3_local.info("received sensor batch")
influxdb3_local.warn("temperature close to limit")
influxdb3_local.error("sensor transform failed")
~~~

Query logs:

~~~sql
SELECT event_time, trigger_name, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'sensor_processor'
ORDER BY event_time DESC
LIMIT 100;
~~~

Logs show whether a plugin was called and what messages it emitted. To confirm a specific batch completed, include batch/run identifiers, received row counts, skipped row counts, output row counts, and final outcomes.

In Enterprise, Python tracebacks may appear only in the process node server log rather than in full inside `system.processing_engine_logs`. The log table can also lag by up to about 50 seconds after an invocation per Enterprise docs. When investigating errors, check both process node and query node logs.

### 11.3. Operational Metrics to Record

A production plugin should emit metrics:

| Metric | Meaning |
|---|---|
| `wal_trigger_invocations_total` | Total invocations started |
| `wal_trigger_batches_total` | Number of table batches received |
| `wal_trigger_rows_received_total` | Total input rows |
| `wal_trigger_rows_processed_total` | Number of rows processed |
| `wal_trigger_rows_skipped_total` | Number of rows skipped due to missing/invalid data |
| `wal_trigger_rows_written_total` | Number of output rows successfully written |
| `wal_trigger_failures_total` | Number of failed invocations |
| `wal_trigger_duration_ms` | Processing time per invocation |
| `wal_trigger_last_success_time` | Timestamp of most recent success |

These metrics can be written to a dedicated monitoring table or external observability system. Use bounded-cardinality tags such as `trigger_name`/`table_name`; avoid using individual event IDs as metric tags if volume is very high.

### 11.4. Distinguishing WAL Errors from Plugin Errors

| Symptom | Where to check |
|---|---|
| No new callbacks | Verify writes actually flushed, trigger is enabled, and table specification matches |
| Callback runs with no rows | Inspect table batches, schema, and how the plugin reads dictionaries |
| Plugin reports ERROR | Read `processing_engine_logs` and process node logs |
| Derived writes do not appear | Check `write_sync()` exceptions, write permissions, and table schema |
| Output continually re-triggers plugin | Check `all_tables` and exclude output tables |
| Data processed multiple times | Check retries/restarts/multi-node ownership and idempotency |
| Trigger fails to run on dedicated process node | Check Enterprise version (3.12+ to read other nodes' WAL), `node-spec`, and internode setup |
| Plugin runs but skips older data | WAL triggers do not backfill; use a separate query/backfill job |

## 12. Limitations and Design Principles

### 12.1. Do Not Use WAL Triggers as a Scheduler

WAL triggers run when new data is flushed. If no writes arrive, the plugin does not wake up to detect a silent system. To detect “no new data in 10 minutes,” use a scheduled trigger or deadman monitoring to check the latest timestamp.

### 12.2. Do Not Use WAL Triggers for Historical Queries

WAL triggers receive new data in WAL flushes. They are not a mechanism to automatically scan a table's full history. When deploying a new plugin, backfill older data via separate queries or jobs if required by the problem.

### 12.3. Keep Callbacks Short and Bounded

An overly long callback can back up the invocation queue, especially when `run_async=false`. Practices:

- Filter tables and rows early.
- Avoid full-table queries for every individual row.
- Batch processing instead of issuing many small queries.
- Bound row counts and external service call timeouts.
- Log selectively; do not dump full production payloads.
- Offload heavy work to queues/downstream systems if long-running processing is needed.

### 12.4. Managing External Side Effects Outside the Database

If a plugin sends webhooks, creates tickets, or sends alerts, network errors can trigger duplicate deliveries on retry. Use event IDs or idempotency keys on the target system; persist processed state in a ledger to prevent duplicate side effects.

Do not assume a single WAL flush corresponds to a single business transaction. One batch can contain multiple points, multiple devices, or multiple coalesced write requests.

## 13. Hands-on Exercise: Triggering a Plugin on Sensor Writes

### 13.1. Scenario

The `telemetry` database has a `sensor_readings` table with columns:

- Tags: `site`, `device`.
- Fields: `temp_c`, `humidity`.
- Timestamp: `time`.

When a batch is flushed to the WAL, the plugin checks `temp_c`. If temperature exceeds 80°C, the plugin writes a point to the `sensor_alerts` table.

### 13.2. Create the Plugin

Save `process_sensors.py` in the plugin directory:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    threshold = float((args or {}).get("threshold", "80"))

    for table_batch in table_batches:
        if table_batch["table_name"] != "sensor_readings":
            continue

        rows = table_batch["rows"]
        influxdb3_local.info(
            "sensor batch received",
            "rows=" + str(len(rows))
        )

        for row in rows:
            temp_c = row.get("temp_c")
            site = row.get("site")
            device = row.get("device")
            time_ns = row.get("time")

            if temp_c is None or site is None or device is None or time_ns is None:
                continue

            if float(temp_c) <= threshold:
                continue

            line = LineBuilder("sensor_alerts")
            line.tag("site", str(site))
            line.tag("device", str(device))
            line.float64_field("observed_temp_c", float(temp_c))
            line.float64_field("threshold_temp_c", threshold)
            line.string_field("alert_type", "high_temperature")
            line.time_ns(int(time_ns))

            influxdb3_local.write_sync(line)

    influxdb3_local.info("sensor batch processing finished")
~~~

The plugin writes only to `sensor_alerts`, while the trigger is scoped to `sensor_readings`. This prevents the trigger from firing on its own output table.

### 13.3. Create the Trigger

~~~bash
influxdb3 create trigger --database telemetry --path process_sensors.py --trigger-spec "table:sensor_readings" --trigger-arguments "threshold=80" sensor_processor
~~~

If using InfluxDB 3 Core installed from binary/source, enable the Processing Engine at server startup with `--plugin-dir <PLUGIN_DIR>`. For Docker and DEB/RPM, the plugin directory is usually preconfigured.

### 13.4. Send Test Data

Example Line Protocol:

~~~text
sensor_readings,site=plant-a,device=s07 temp_c=83.5,humidity=65.2 1735689600000000000
sensor_readings,site=plant-a,device=s08 temp_c=74.1,humidity=68.0 1735689601000000000
~~~

Send the data using the server's write endpoint. By default, the server flushes the WAL roughly every second; after the flush, the plugin receives the batch. Do not expect the plugin to execute at the exact instant the client sends the first line.

### 13.5. Verify

Query logs:

~~~sql
SELECT event_time, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'sensor_processor'
ORDER BY event_time DESC
LIMIT 50;
~~~

Query outputs:

~~~sql
SELECT time, site, device, observed_temp_c, threshold_temp_c, alert_type
FROM sensor_alerts
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
ORDER BY time DESC;
~~~

Expected behavior:

- A batch containing two rows is received.
- Row `s07` exceeds the threshold and produces an alert.
- Row `s08` does not exceed the threshold and produces no alert.
- Writing to `sensor_alerts` does not re-trigger `table:sensor_readings`.

If alerts do not appear immediately, check WAL flush timing, trigger enabled status, logs, plugin path, and plugin write permissions.

## 14. Exercises and Solutions

### Exercise 1 — Does the trigger run per request or per WAL flush?

A client sends 20 HTTP write requests within 200 ms. Can we conclude the plugin runs strictly 20 times?

**Answer:** No. WAL triggers fire when data flushes to the WAL; writes can be coalesced into batches. The invocation count does not necessarily equal the HTTP request count.

### Exercise 2 — When is new data delivered to the plugin?

The server uses the default WAL flush interval. A client just sent a point, yet no callback fired immediately.

**Answer:** Data is initially accepted and held in the write buffer; by default, the buffer flushes to the WAL every second. The trigger receives data when the flush occurs, not necessarily right when the HTTP request is sent.

### Exercise 3 — What does `no_sync=true` affect?

A client receives an HTTP response very quickly with `no_sync=true`. Can we conclude the WAL trigger has finished processing?

**Answer:** No. `no_sync=true` lets the server acknowledge before WAL persistence completes. The trigger runs on WAL flush, and plugin completion is a separate milestone.

### Exercise 4 — What structure does `TableBatch` have?

The plugin receives `table_batches`. What is the right way to read the table name and rows?

**Answer:** Use `table_batch["table_name"]` and `table_batch["rows"]`. It is a dictionary, not accessed by attributes.

### Exercise 5 — Why is `time` a large integer?

A received row has `time=1735689600000000000`.

**Answer:** The `time` column in `TableBatch` is provided as a nanosecond integer. Use `LineBuilder.time_ns()` if you need to preserve the original timestamp when writing output.

### Exercise 6 — Why does `all_tables` cause a loop?

A plugin receives writes from `sensor_readings`, then writes `sensor_alerts`. Because the trigger uses `all_tables`, the plugin gets invoked again for `sensor_alerts`.

**Answer:** `all_tables` applies to every table in the database, including the plugin's output table. Use `table:sensor_readings` or exclude `sensor_alerts` early in the plugin.

### Exercise 7 — New process node does not process old data

An Enterprise process node was just added to the cluster. The WAL trigger does not replay data written yesterday.

**Answer:** A process node starts reading the WAL from the current position upon discovering an ingest node; it does not auto-replay writes before that position. Historical data must be backfilled with a separate query/job.

### Exercise 8 — Why must plugins be idempotent?

An invocation is running when the process node restarts; after restart, the plugin reprocesses that invocation.

**Answer:** WAL triggers can re-run after restarts/retries. Outputs should have stable identities and timestamps; external side effects require idempotency keys or a deduplication ledger.

### Exercise 9 — When to use `write_sync()`?

A plugin writes alerts and needs to know if the write fails in order to fail the invocation.

**Answer:** Use `write_sync()` so errors are raised inline and the plugin can catch/re-raise them. `write()` buffers output until the function ends; errors on queued writes may not be catchable inside the callback.

### Exercise 10 — Is `run_async=true` always better?

A plugin updates shared aggregate state across batches. Should concurrency be enabled right away?

**Answer:** No. Invocations can complete out of order and concurrently mutate state/output. Only enable concurrency when logic is independent or synchronization/idempotency is in place.

### Self-Check Questions

1. **What is a WAL trigger?** A trigger that invokes a Python plugin when data is flushed to the WAL.
2. **What is the specification for a single table?** `table:TABLE_NAME`.
3. **What is the specification for all tables in a database?** `all_tables`.
4. **What is the entry point of a write trigger?** `process_writes()`.
5. **What arguments does the callback receive?** `influxdb3_local`, `table_batches`, and optional `args`.
6. **What are the main keys in a TableBatch?** `table_name` and `rows`.
7. **What unit is the `time` value in a row?** Nanosecond integer.
8. **How often does the WAL flush by default?** One second, though it can vary by configuration/buffer.
9. **Does a WAL trigger wait for Parquet persistence?** No; it fires when data flushes to the WAL.
10. **How does default write acknowledgement relate to the WAL?** `no_sync=false` defaults to waiting for WAL persistence before acknowledging.
11. **What does `no_sync=true` change?** The server can acknowledge before WAL persistence completes.
12. **Does a WAL trigger run once per HTTP request?** No; it triggers per WAL flush batch.
13. **Can `all_tables` receive the plugin's own output?** Yes, if the output table is in the database and not excluded.
14. **How do you avoid self-triggers?** Use a table-specific trigger or exclude output tables early.
15. **How does `write()` differ from `write_sync()`?** `write()` buffers output until the callback finishes; `write_sync()` waits and reports errors inline.
16. **Why must plugins be idempotent?** Retries, restarts, or multiple process nodes can cause the same data to be processed again.
17. **What does `run_async=false` mean?** Invocations run sequentially.
18. **What are the risks of `run_async=true`?** Concurrent execution, out-of-order completion, and state/output contention.
19. **Which version does a dedicated Enterprise process node need to read other nodes' WAL?** InfluxDB 3 Enterprise 3.12.0 or later.
20. **Do new process nodes replay historical WAL?** No; they start from the current WAL position.
21. **When should you use a scheduled trigger instead of a WAL trigger?** When you need schedule-based execution or deadman checks even when no writes arrive.
22. **Is a WAL trigger a public CDC consumer reading raw WAL?** No; the engine passes parsed row batches via `process_writes()`.

## 15. Official References

- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
- [InfluxDB 3 Core — Process data and create a WAL rows plugin](https://docs.influxdata.com/influxdb3/core/get-started/process/).
- [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/).
- [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/).
- [InfluxDB 3 Core — Write path and WAL durability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
- [InfluxDB 3 Core — Write API and no_sync behavior](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
- [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/).
- [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/).
- [InfluxDB 3 Enterprise — Write path and WAL durability](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/).

**Remember:** WAL triggers in InfluxDB 3 are invoked when data flushes to the WAL—every second by default—and plugins receive table-grouped parsed rows via `process_writes()`. This is a post-ingest processing event tied to WAL persistence, not a synchronous callback per HTTP request and not a Parquet compaction event. Choose `table:` or `all_tables` properly, avoid self-triggers, use `write_sync()` when you need to catch output errors, design idempotently for retries/replays, and check process-node differences by Enterprise version.