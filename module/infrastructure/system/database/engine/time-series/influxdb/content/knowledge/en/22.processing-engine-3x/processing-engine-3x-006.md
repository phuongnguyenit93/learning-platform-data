# Reading, Transforming, and Writing Aggregated Data from Plugins

> **Chapter:** Processing Engine (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; distinguishing tags, fields, timestamps, and InfluxDB generations; practicing ingestion, retention, alerting, and operational optimization.

## 1. The Processing Engine and Data Processing Flow

In InfluxDB 3 Core and Enterprise, the Processing Engine is a Python environment embedded within the server. A Python plugin is invoked when its corresponding trigger fires; the plugin can read newly written batches, query existing data, transform results, and write new points using APIs provided by the runtime.

A typical processing flow:

```mermaid
flowchart LR
    A["Telegraf / application"] --> B["InfluxDB 3 write"]
    B --> C["WAL flush"]
    C --> D["Trigger"]
    D --> E["Python plugin"]
    E --> F["Read batch or SQL query"]
    F --> G["Transform / aggregate"]
    G --> H["LineBuilder"]
    H --> I["influxdb3_local.write"]
    I --> J["Derived table"]
```

Plugins do not need to open a new client connection back to the server to write data. The runtime passes the `influxdb3_local` object to the entry point function; this object provides querying, writing, and logging. `LineBuilder` is also pre-installed in Python builtins, so do not import it from an external package. <sup>[1], [2]</sup>

### 1.1. Three Trigger Types and Their Purposes

| Trigger specification | Entry point | When it runs | Suitable for |
| --- | --- | --- | --- |
| `table:<TABLE_NAME>` | `process_writes()` | When the table is flushed to the WAL | Transforming/enriching newly written data, computing per-batch statistics |
| `all_tables` | `process_writes()` | When data from tables is flushed to the WAL | Processing multiple tables with compatible schemas or filtering by table name |
| `every:<DURATION>` or `cron:<EXPRESSION>` | `process_scheduled_call()` | On schedule | Reading a time range and aggregating periodically |
| `request:<PATH>` | `process_request()` | On HTTP request | Exposing endpoints for on-demand processing |

For time-series aggregation problems, one of two patterns is usually chosen:

- **WAL/write trigger:** need near-ingest responsiveness and transformations based on newly received batches.
- **Scheduled trigger:** need to aggregate data over a 5-minute, 1-hour, or daily window and write one summary point per group.

Do not confuse a WAL batch with a time window. A single `process_writes()` call receives rows flushed in one batch; that batch may cover only a short span and does not represent an entire 5-minute business window. <sup>[1], [3]</sup>

## 2. Enabling the Processing Engine and Organizing Plugins

The Processing Engine is enabled when the server is configured with `--plugin-dir` or the `INFLUXDB3_PLUGIN_DIR` environment variable.

| Installation method | Default status |
| --- | --- |
| Docker image | Enabled; default directory `/plugins` |
| DEB/RPM | Enabled; default directory `/var/lib/influxdb3/plugins` |
| Binary/source | Disabled until a plugin directory is configured |

Manual startup example:

```bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --plugin-dir ~/.influxdb3/plugins
```

The plugin path is a directory on the InfluxDB server host, not a local path on the client sending writes. If installing from a tar archive, keep the `python/` directory next to the `influxdb3` binary per the installation layout; the runtime requires the bundled Python to execute plugins. <sup>[1]</sup>

### 2.1. Single-File and Multi-File Plugins

A simple plugin can reside in a single file:

```text
plugins/
└── sensor_rollup.py
```

Larger plugins can be organized as packages:

```text
plugins/
└── sensor_rollup/
    ├── __init__.py       # Trigger entry point
    ├── aggregate.py      # Aggregation functions
    └── validation.py     # Data validation
```

For multi-file plugins, the entry point compatible with the trigger must reside in `__init__.py`. The remaining modules contain helpers to separate reading, validation, and transformation logic. <sup>[1]</sup>

## 3. Reading Newly Written Data via `TableBatch`

Data-write plugins use the exact signature:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    ...
```

`table_batches` is a sequence of dictionaries. Each dictionary represents one table:

| Key | Contents |
| --- | --- |
| `table_name` | Name of the table containing the batch |
| `rows` | List of newly written rows |

Each row is a dictionary with columns from the table schema, including tags, fields, and `time`. A missing value in a row is `None`; timestamps are represented as nanosecond integers. Access by key, not attribute access like `table_batch.table_name`. <sup>[4]</sup>

Example inspecting and logging a batch:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        table_name = table_batch["table_name"]
        rows = table_batch["rows"]

        influxdb3_local.info(
            "table:", table_name,
            "rows:", len(rows),
        )

        for row in rows:
            device_id = row.get("device_id")
            temperature = row.get("temperature_c")

            if device_id is None or temperature is None:
                continue

            # Transform or validate row here.
```

### 3.1. WAL Triggers Are Not Per-Point Callbacks

WAL triggers fire when InfluxDB flushes data to the Write-Ahead Log. The default flush is roughly every second, so a trigger can receive many rows in one batch; it is not necessarily invoked once per point or per HTTP write request.

Batches can contain one or more tables depending on the trigger. With `table:sensor_raw`, only the specified table is received; with `all_tables`, check `table_name` before assuming a schema. <sup>[3]</sup>

### 3.2. Batch Aggregation vs. Time-Window Aggregation

Suppose one batch contains 20 temperature samples from device A. Computing the mean of those 20 samples produces a **batch mean**. If 5 minutes have 300 samples split across multiple WAL batches, the mean of the final batch is not the mean of the full 5 minutes.

| Processing style | Input | Result meaning |
| --- | --- | --- |
| Batch aggregate | Rows received in one trigger call | Statistics for that batch |
| Time-window aggregate | All rows within a queried time range | Statistics for a 5-minute/1-hour/daily window |

If you need one result covering an entire time window, use a scheduled trigger to query the source with explicit time bounds, or maintain cumulative state with checkpoints and late-data handling rules. Never label a batch mean as an hourly mean.

## 4. Transforming Batches and Writing Derived Data

The following example computes mean temperature per device within **each WAL batch**. It fits cases where near-ingest statistics are needed, such as batch means or recently received sample counts:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        # Process only the source table; skip other tables.
        if table_batch["table_name"] != "sensor_raw":
            continue

        totals = {}
        for row in table_batch["rows"]:
            device_id = row.get("device_id")
            temperature = row.get("temperature_c")
            timestamp_ns = row.get("time")

            if device_id is None or temperature is None:
                continue

            key = str(device_id)
            state = totals.setdefault(
                key,
                {"sum": 0.0, "count": 0, "latest_time": 0},
            )
            state["sum"] += float(temperature)
            state["count"] += 1

            if timestamp_ns is not None:
                state["latest_time"] = max(
                    state["latest_time"],
                    int(timestamp_ns),
                )

        for device_id, state in totals.items():
            if state["count"] == 0:
                continue

            line = LineBuilder("sensor_batch_summary")
            line.tag("device_id", device_id)
            line.float64_field(
                "mean_temperature_c",
                state["sum"] / state["count"],
            )
            line.int64_field("sample_count", state["count"])

            if state["latest_time"] > 0:
                line.time_ns(state["latest_time"])

            influxdb3_local.write(line)

```

The result is one point per device present in the batch. The timestamp comes from the latest time among the aggregated rows; if no timestamp is available, the server assigns write time per default Line Protocol behavior.

### 4.1. Why Does the Example Filter the Table Before Writing?

The trigger in this example is created for `table:sensor_raw`. Thus, points written to `sensor_batch_summary` do not re-trigger the same trigger. If using `all_tables`, you must exclude the target table in the plugin before processing; otherwise, output can become input for the next run and create a loop or repeatedly re-aggregated metrics.

### 4.2. Naming and Schema for Derived Data

Design output as a separate measurement/table:

| Component | Example | Purpose |
| --- | --- | --- |
| Table | `sensor_batch_summary` | Distinguish derived data from raw data |
| Tag | `device_id` | Filter/group by device |
| Float field | `mean_temperature_c` | Mean value |
| Integer field | `sample_count` | Number of aggregated samples |
| Timestamp | Latest source row time | Tie result to data time |

Keep tag sets stable; avoid making request IDs or per-point unique values into tags unless you need to query along that dimension. Verify field types before writing; the same field should not be a string sometimes and a float at others.

## 5. Reading Data with `influxdb3_local.query()`

Plugins can query database data using the API:

```python
rows = influxdb3_local.query(
    "SELECT device_id, temperature_c "
    "FROM sensor_raw "
    "WHERE time >= now() - INTERVAL '10 minutes'"
)

for row in rows:
    device_id = row.get("device_id")
    temperature = row.get("temperature_c")
```

Points to remember:

- The plugin API supports **SQL** for `influxdb3_local.query()`; do not pass Flux or InfluxQL here.
- By default it queries the database bound to the trigger; a different database name can be passed via the `database` parameter.
- The result is a list of dictionaries; column names are keys.
- Tags are returned as strings; timestamps are returned as nanosecond integers.
- SQL NULL becomes Python `None`.
- Arrow types outside the supported set can cause `query` to raise `ValueError`. <sup>[5]</sup>

### 5.1. Using Parameterized Queries

When filter values come from trigger arguments or configuration, use parameters instead of string concatenation:

```python
params = {"device": "pump-07"}
rows = influxdb3_local.query(
    """
    SELECT time, temperature_c
    FROM sensor_raw
    WHERE device_id = $device
      AND time >= now() - INTERVAL '15 minutes'
    """,
    params,
)
```

Parameter values must be strings per the current Python API. Parameters are for values in SQL expressions, not for substituting table/column names or interval literals. Table and column names should be fixed in the plugin or checked against an allowlist before being placed in a query. <sup>[5], [6]</sup>

### 5.2. Querying by Fixed Time Window

Scheduled triggers provide `schedule_time` as a timezone-naive datetime representing the server's local timezone truncated to seconds. You can convert it to UTC, compute start/end bounds, and pass both string timestamps into the query:

```python
from datetime import timedelta, timezone

def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    window_end = schedule_time.astimezone(timezone.utc)
    window_start = window_end - timedelta(minutes=5)

    rows = influxdb3_local.query(
        """
        SELECT
            device_id,
            AVG(temperature_c) AS mean_temperature_c,
            COUNT(*) AS sample_count
        FROM sensor_raw
        WHERE time >= $start_time
          AND time < $end_time
        GROUP BY device_id
        """,
        {
            "start_time": window_start.isoformat(),
            "end_time": window_end.isoformat(),
        },
    )
```

The bounds use a half-open interval `[start, end)`: points exactly at `end` belong to the next window, avoiding double counting at boundaries between adjacent windows. The parameterized query API accepts timestamp literals as RFC3339/RFC3339-like strings. <sup>[7], [8]</sup>

Continuing inside the same `process_scheduled_call()` function to turn SQL results into aggregated points:

```python
    window_end_ns = int(window_end.timestamp()) * 1_000_000_000

    for row in rows:
        device_id = row.get("device_id")
        mean_temperature = row.get("mean_temperature_c")
        sample_count = row.get("sample_count")

        # SQL NULL is returned as None.
        if device_id is None or mean_temperature is None:
            continue
        if sample_count is None:
            continue

        line = LineBuilder("sensor_5m_rollup")
        line.tag("device_id", str(device_id))
        line.float64_field(
            "mean_temperature_c",
            float(mean_temperature),
        )
        line.int64_field("sample_count", int(sample_count))
        line.time_ns(window_end_ns)

        influxdb3_local.write(line)

    influxdb3_local.info(
        "sensor rollup rows:", len(rows),
        "window end:", window_end.isoformat(),
    )
```

Here each point's timestamp is the window end timestamp, not when the plugin finished. With the same measurement, tag set, and timestamp, rerunning the same window writes to the same series/window; keep the transformation deterministic so backfills do not alter results unexpectedly.

## 6. `LineBuilder` and Data Types When Writing

`LineBuilder` builds Line Protocol for new points. The runtime provides this class built-in; no separate client installation or import is required.

| Method | Field/tag type | Notes |
| --- | --- | --- |
| `tag(key, value)` | String tag | Value is converted to string |
| `int64_field(key, value)` | Signed 64-bit integer | e.g., sample count, error count |
| `uint64_field(key, value)` | Unsigned 64-bit integer | Negative numbers rejected |
| `float64_field(key, value)` | Float64 | Integer values are still written as float |
| `string_field(key, value)` | String | Quotes and backslashes are escaped |
| `bool_field(key, value)` | Boolean | Writes true/false in Line Protocol |
| `time_ns(timestamp_ns)` | Timestamp | Nanosecond epoch |

Example:

```python
line = LineBuilder("pump_5m")
line.tag("device_id", "pump-07")
line.tag("site", "factory-a")
line.float64_field("flow_mean_lpm", 18.72)
line.int64_field("sample_count", 300)
line.bool_field("above_limit", False)
line.time_ns(1765000000000000000)

influxdb3_local.write(line)
```

### 6.1. Validity Conditions

- Measurements cannot contain spaces.
- Tag/field keys cannot be empty or contain spaces, commas, or equals signs.
- Each line must have at least one field; having only tags and a timestamp is invalid.
- Match the builder method to the target schema; do not write sample counts as floats or statuses as strings if downstream expects integers/booleans.
- Timestamps passed to `time_ns()` must be nanoseconds, not seconds or milliseconds.

`line.build()` can be used during debugging to inspect the Line Protocol generated by the builder; it raises an error if no fields have been added. <sup>[5]</sup>

## 7. Write Ordering and Data Flushing

Two commonly used write APIs:

| API | Behavior | When appropriate |
| --- | --- | --- |
| `influxdb3_local.write(line)` | Queues the line in the plugin's write queue | Default approach when writing one or more derived points |
| `influxdb3_local.write_to_db(db, line)` | Queues the line in the specified database's queue | Writing results to another database |
| `write_sync(line, no_sync=...)` | Writes synchronously while the plugin continues running | Only when logic truly needs immediate write completion |
| `write_sync_to_db(db, line, no_sync=...)` | Writes synchronously to another database | Special cases requiring synchronous ordering |

`write()` and `write_to_db()` only queue data. InfluxDB flushes these lines when the plugin finishes; queued writes are flushed after any `write_sync`/`write_sync_to_db` calls made by the plugin. Synchronous APIs require the `no_sync` parameter; setting `no_sync=True` skips waiting for WAL synchronization. <sup>[5]</sup>

Typical pattern:

```python
for row in rows:
    line = LineBuilder("derived_metrics")
    line.tag("host", str(row["host"]))
    line.float64_field("cpu_mean", float(row["cpu_mean"]))
    influxdb3_local.write(line)

# Lines queued above are flushed when the plugin function completes.
```

Do not call `write_sync` per row inside a large loop unless per-point synchronous confirmation is strictly required; that increases latency for both the plugin and the write path. Do not write to the internal `_internal` database; the write API rejects this target.

## 8. Creating Triggers and Testing Plugins

Basic workflow:

1. Enable the Processing Engine and place plugin files in the plugin directory.
2. Write the entry point matching the trigger signature.
3. Test the plugin using the CLI before creating production triggers.
4. Create the trigger binding the plugin to a database and schedule/event.
5. Inspect logs, output tables, and trigger status.

### 8.1. Testing a Scheduled Plugin

```bash
influxdb3 test schedule_plugin \
  --database sensors \
  --token "$AUTH_TOKEN" \
  --schedule "0 0/5 * * * ?" \
  sensor_rollup.py
```

`--schedule` in the test command accepts a 6-field Quartz cron; the example above simulates every 5 minutes. The test command executes the plugin without creating a production trigger. Queries still run on the specified server; writes are not committed, but returned for inspection. <sup>[9]</sup>

### 8.2. Testing a Data-Write Plugin

```bash
influxdb3 test wal_plugin \
  --database sensors \
  --token "$AUTH_TOKEN" \
  --lp "sensor_raw,device_id=pump-07 temperature_c=28.4 1765000000000000000" \
  sensor_batch.py
```

`--lp` passes sample Line Protocol to test the WAL plugin. Use data representative of the real schema, including tags, fields, and timestamps; inspect what points the plugin returns, what it logs, and any errors before attaching a trigger. <sup>[3]</sup>

### 8.3. Creating a Scheduled Trigger

```bash
influxdb3 create trigger \
  --database sensors \
  --path sensor_rollup.py \
  --trigger-spec "every:5m" \
  --error-behavior log \
  sensor_rollup
```

The `every:5m` trigger calls `process_scheduled_call()` on a five-minute interval. Six-field Quartz cron can be used for specific schedules:

```bash
influxdb3 create trigger \
  --database sensors \
  --path daily_rollup.py \
  --trigger-spec "cron:0 0 2 * * ?" \
  daily_rollup
```

Cron triggers use field order: second, minute, hour, day of month, month, day of week. This is the Processing Engine's extended six-field syntax; do not confuse it with five-field cron commonly seen in Linux crontabs. <sup>[10]</sup>

### 8.4. Creating a Write Trigger

```bash
influxdb3 create trigger \
  --database sensors \
  --path sensor_batch.py \
  --trigger-spec "table:sensor_raw" \
  --error-behavior log \
  sensor_batch_transform
```

Select `table:sensor_raw` if processing only a specific source. Use `all_tables` when a plugin can handle multiple schemas and filters unrelated tables. Write triggers fire when data for the table is flushed to the WAL, roughly once per second by default. <sup>[3], [10]</sup>

### 8.5. Trigger Arguments and Execution Mode

Configuration can be passed into a plugin when creating a trigger:

```bash
influxdb3 create trigger \
  --database sensors \
  --path sensor_rollup.py \
  --trigger-spec "every:5m" \
  --trigger-arguments "window_minutes=5,target_table=sensor_5m" \
  --error-behavior log \
  sensor_rollup
```

The plugin receives `args` as a string-to-string mapping. Parse and validate values before use; never concatenate untrusted strings directly into SQL identifiers or code.

Triggers run synchronously by default: one run waits for the previous run to finish. You can enable `--run-asynchronous` to let multiple instances run concurrently; enable only when the plugin is concurrency-safe, does not overwrite/overlap data, and does not rely on shared mutable state. <sup>[10]</sup>

## 9. Logging, Caching, and Error Handling

### 9.1. Logging from a Plugin

Use the log levels provided by the runtime:

```python
influxdb3_local.info("Rollup completed", "rows:", 12)
influxdb3_local.warn("No samples found for this window")
influxdb3_local.error("Query or transform failed")
```

The three levels INFO, WARN, and ERROR are written to `system.processing_engine_logs` in the database attached to the trigger and appear in test command output. Query them to investigate:

```sql
SELECT *
FROM system.processing_engine_logs
ORDER BY time DESC
LIMIT 100;
```

Avoid logging full rows or large payloads in production; favor trigger name, table, row count, time window, and error codes to keep logs readable. <sup>[5]</sup>

### 9.2. Using the Cache for Short-Term State

`influxdb3_local.cache` stores Python objects between plugin runs. By default, the cache is scoped to the database + trigger; you can choose a global cache shared within the process.

```python
# Store recent observation count, expiring automatically after 10 minutes.
influxdb3_local.cache.put(
    "sensor_rollup:last_count",
    300,
    ttl=600,
)

previous_count = influxdb3_local.cache.get(
    "sensor_rollup:last_count",
    default=0,
)
```

The cache has important limitations:

- Cache lives in memory and is cleared on server restart.
- In production, entries do not expire automatically unless `ttl` is set.
- Test cache defaults to a 30-minute TTL when unspecified.
- Global cache is shared across triggers in the same process; avoid unnamespaced generic keys.

Thus, the cache fits temporary state, short dedup windows, or helper counters; do not use it as the sole durable source for aggregations that must recover across restarts. If durable state is needed, write checkpoints/aggregates to a separate table and query them back. <sup>[5]</sup>

### 9.3. Trigger Error Policies

When creating a trigger, choose one of three behaviors:

| Value | Behavior | Use when |
| --- | --- | --- |
| `log` | Log the error and keep the schedule/trigger running | Default; fits cases needing observation before manual handling |
| `retry` | Retry immediately after an error | Fits only transient errors likely to resolve on their own |
| `disable` | Automatically disable the trigger on error | Fits cases where continuing could cause harm or requires intervention |

Do not configure unconditional retries for logic errors such as bad SQL, schema mismatches, or type errors; deterministic errors will simply repeat. When a plugin is cancelled due to server shutdown or trigger disable/delete, query/write/log APIs can raise `KeyboardInterrupt`. Do not catch `BaseException` to swallow cancellation signals; let the plugin exit cleanly. <sup>[5], [10]</sup>

## 10. Running the Processing Engine in an Enterprise Cluster

In an InfluxDB 3 Enterprise cluster, run the Processing Engine on a **standalone process node**:

- Start the node with `--mode=process` and `--plugin-dir`.
- The process node does not receive data writes or serve queries directly.
- WAL triggers read WAL files of each ingest node from object storage and invoke `process_writes()`.
- Scheduled triggers invoke `process_scheduled_call()` on schedule.
- Plugin queries route through the internode protocol to query nodes; writes and logs are forwarded to ingest nodes.
- Ingest nodes and query nodes must configure `--internode-bind-addr`.

Diagram:

```mermaid
flowchart LR
    W["Client / Telegraf"] --> I["Ingest node"]
    I --> O["Object storage / WAL"]
    O --> P["Standalone process node"]
    P --> Q["Query node"]
    Q --> P
    P --> I
    I --> D["Derived table"]
```

In a cluster, create the trigger on the exact process node using `--node-spec nodes:<PROCESS_NODE_ID>`. The default `--node-spec all` applies to all process nodes; if multiple process nodes are selected, WAL/scheduled triggers can run multiple times for the same event. This causes duplicate rollups unless triggers are pinned or designed to be idempotent. <sup>[11]</sup>

Example creating a scheduled trigger on one process node:

```bash
influxdb3 create trigger \
  --host http://PROCESS_HOST:8181 \
  --database sensors \
  --path sensor_rollup.py \
  --trigger-spec "every:5m" \
  --node-spec "nodes:PROCESS_NODE_ID" \
  sensor_rollup
```

### 10.1. Product-Level Limitations

- **InfluxDB 3 Core:** Processing Engine runs inside the server process; plugin directory activates the runtime.
- **InfluxDB 3 Enterprise:** supports the Processing Engine on a single node or a dedicated process node in a cluster.
- **InfluxDB 3 Cloud:** the managed offering has different restrictions from self-managed Enterprise; current documentation allows only scheduled triggers (`every`/`cron`), without table WAL triggers or request triggers. Plugin uploads and plugin repositories are also restricted by the service. Check your exact product/plan before designing ingest-triggered pipelines. <sup>[1], [11], [12]</sup>

## 11. Rollup Correctness and Performance

### 11.1. Use Half-Open Windows and Stable Timestamps

For consecutive windows, use:

\[
[start, end)
\]

That is, select points with `time >= start` and `time < end`. Points on the `end` boundary belong strictly to the next window, avoiding double counting when querying adjacent intervals.

The rollup timestamp is typically the window start or end time; pick one convention and stick to it. Do not use arbitrary plugin completion timestamps if dashboards align to 5-minute or hourly boundaries.

### 11.2. Design Replay-Safe Writes

A plugin may be re-tested, retried after error, or rerun on the same time window. Design outputs with stable identity:

- Target measurement/table.
- Tag set identifying the series, e.g., `device_id` and `site`.
- Fields with stable types.
- Timestamp identifying the bucket.

When the same series and timestamp are rewritten, recompute from the source and write the same field set rather than adding onto an old rollup. When using the `write` queue, do not assume the plugin has an exactly-once transaction spanning query and write; test retries and manual reruns on sample data.

### 11.3. Avoid Trigger Loops

If a trigger uses `all_tables` and the plugin writes to the same database, the output table can also fire the trigger. Preventions:

1. Use `table:<source>` instead of `all_tables` if there is only one source.
2. If `all_tables` is mandatory, skip target tables at the start of the loop.
3. Separate raw and derived tables.
4. Do not give plugin outputs a schema that the plugin could mistake for raw input.

Do not rely solely on synchronous execution to avoid loops; queued outputs flush after the plugin completes and can become input to a subsequent WAL flush.

### 11.4. Reduce Data Read and Transferred to Python

- Put time predicates and tag filters in SQL.
- Select only columns needed for calculations; avoid `SELECT *` on wide tables.
- Use SQL `GROUP BY` and aggregates like `AVG`, `COUNT`, `MIN`, `MAX` so the database reduces row counts before returning to Python.
- Keep query ranges bounded; avoid scanning full history on every scheduled trigger run.
- With batch triggers, iterate rows once and accumulate in a dictionary by grouping key.
- Avoid logging every row under high volume.

Example aggregating directly in SQL:

```sql
SELECT
    device_id,
    AVG(temperature_c) AS mean_temperature_c,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c,
    COUNT(*) AS sample_count
FROM sensor_raw
WHERE time >= $start_time
  AND time < $end_time
GROUP BY device_id;
```

Python receives only one row per device instead of loading all raw samples into the process.

### 11.5. Avoid Heavy Work in Write Triggers

Write triggers typically run on the data ingestion path. If a plugin runs broad queries, slow external API calls, or heavy CPU computations, it can increase trigger latency and build up backlogs. Use write triggers for lightweight per-batch transforms; move multi-minute/hourly aggregations or large reports to scheduled triggers. Enable asynchronous execution only after designing against overlapping runs.

## 12. Common Errors and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Plugin not loaded | `--plugin-dir` not configured or wrong path | Check plugin directory and Processing Engine status |
| Trigger calls wrong function | Entry point mismatches trigger spec | WAL uses `process_writes`; schedule uses `process_scheduled_call` |
| `table_batch.table_name` errors | `TableBatch` is a dictionary | Use `table_batch["table_name"]` |
| Batch aggregate smaller than 5-minute figures | Each trigger receives only the current WAL batch | Use scheduled SQL queries over a time window |
| Query fails with Flux/InfluxQL | `influxdb3_local.query()` supports only SQL | Rewrite query in SQL |
| Query parameters raise TypeError | Passed int/float in `args` mapping | Convert parameter values to strings |
| Row missing tag/field | SQL NULL becomes `None` | Check for null before casting or writing |
| `LineBuilder` reports InvalidLineError | No fields added | Add at least one field before writing/building |
| Write data-type error | Builder method mismatches field schema | Use `float64_field`, `int64_field`, `bool_field`, or `string_field` with right type |
| Duplicated output | Retries, concurrent triggers, or multiple process nodes running same trigger | Use stable timestamps/tags, idempotent writes, and pin trigger to one process node |
| Plugin self-triggers | `all_tables` trigger receives derived table | Use table-specific trigger or exclude output tables |
| Query in plugin cannot see just-written line | `write()` queues until plugin completes | Do not read queued output in the same run; use `write_sync` only if sync is needed |
| Trigger retries continuously | Deterministic SQL/schema error | Fix root cause first; select appropriate error behavior |
| Plugin loses state after restart | Cache is in-memory | Persist checkpoints in a table and reload via query |
| Query raises ValueError on unusual Arrow column | API supports a specific set of data types | Cast/select supported types in SQL or adjust schema |

## 13. Self-Check Exercises with Answers

**Q1.** When does `process_writes()` receive data?  
**Answer:** When table data is flushed to the WAL; roughly every second by default, not one invocation per point.

**Q2.** What does `table_batches` contain?  
**Answer:** A sequence of dictionaries; each dictionary has `table_name` and `rows`, where each row is a dictionary of table columns.

**Q3.** When should you use a scheduled trigger instead of a WAL trigger?  
**Answer:** When aggregating an entire fixed time window like 5 minutes or 1 hour, rather than summarizing just the newly received batch.

**Q4.** Which language does `influxdb3_local.query()` support?  
**Answer:** SQL.

**Q5.** What type must query parameters have in the Python API?  
**Answer:** String values; timestamps can also be passed as RFC3339/RFC3339-like strings.

**Q6.** How is SQL NULL returned to Python?  
**Answer:** `None`.

**Q7.** Must `LineBuilder` be imported?  
**Answer:** No. The runtime installs the class in Python builtins before the plugin runs.

**Q8.** When does `influxdb3_local.write()` flush data?  
**Answer:** It queues lines and flushes them when the plugin finishes.

**Q9.** Why can an `all_tables` trigger cause a loop?  
**Answer:** The plugin writes output to another table; the WAL flush of that target table triggers the same trigger again unless filtered out.

**Q10.** Is the cache a durable store across server restarts?  
**Answer:** No. In-memory cache is cleared when the server restarts; state needing recovery must be persisted in the database.

**Q11.** In an Enterprise cluster, why pin triggers to a process node?  
**Answer:** To prevent the same WAL/schedule event from being processed on multiple process nodes and creating duplicate rollups.

**Q12.** Why use `[start, end)` for time windows?  
**Answer:** Points exactly on the `end` boundary belong solely to the next window, avoiding double counting across adjacent intervals.

## 14. Checklist for Deploying Plugins That Read, Transform, and Write Data

- [ ] Verified InfluxDB 3 Core, Enterprise, or Cloud product and supported trigger types.
- [ ] Enabled Processing Engine via plugin directory.
- [ ] Selected the right trigger: WAL batch for ingest processing; schedule for time-window aggregation.
- [ ] Defined entry point with the exact signature.
- [ ] Accessed `table_batches` via dictionary keys; checked table names and NULLs.
- [ ] Used SQL via `influxdb3_local.query()`; bounded time ranges and selected columns.
- [ ] Used parameterized queries with string values; did not parameterize table/column identifiers.
- [ ] Used `LineBuilder` with accurate field types and nanosecond timestamps.
- [ ] Used `[start, end)` half-open time windows and stable output timestamps.
- [ ] Designed idempotency for retries, manual runs, or backfills.
- [ ] Prevented trigger loops via table-specific triggers or output table filtering.
- [ ] Understood queued writes flush only when the plugin finishes.
- [ ] Monitored logs, trigger error behavior, and queue lag.
- [ ] In Enterprise clusters, ran a dedicated process node and pinned triggers to one node.
- [ ] Tested with `influxdb3 test wal_plugin` or `influxdb3 test schedule_plugin` before production enablement.
- [ ] Stored critical state in the database rather than relying on cache across restarts.

### Official References

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/): architecture, enabling the engine, plugins, and triggers.
2. [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/): WAL, scheduled, HTTP trigger flows, query/transform/write examples.
3. [InfluxDB 3 Core — Create a data-write plugin](https://docs.influxdata.com/influxdb3/core/plugins/): `process_writes()`, table triggers, and batch rows.
4. [InfluxDB 3 Core — Python API reference: TableBatch](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/): batch structure and row dictionaries.
5. [InfluxDB 3 Core — Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/): query, write, LineBuilder, logs, cache, and exceptions.
6. [InfluxDB 3 Core — Parameterized SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/): parameter values, timestamp strings, and identifier restrictions.
7. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): timestamp literals and SQL syntax.
8. [InfluxDB 3 Core — SQL cast types](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/): casting timestamps and data types.
9. [InfluxDB 3 Core — Test schedule plugin](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/test/schedule_plugin/): testing schedule plugins, Quartz cron, and input arguments.
10. [InfluxDB 3 Core — Create trigger CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/trigger/): trigger specifications, six-field cron, and error behavior.
11. [InfluxDB 3 Enterprise — Run plugins in a cluster](https://docs.influxdata.com/influxdb3/enterprise/plugins/): process nodes, WAL/query/write routing, and node pinning.
12. [InfluxDB 3 Cloud — CLI limitations](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/): trigger types supported by the Cloud service.

**Remember:** WAL plugins process newly flushed batches; scheduled plugins fit reading and aggregating fixed time windows. Use SQL to reduce data before bringing it into Python, `LineBuilder` to build points with stable schemas, and `influxdb3_local.write()` to queue results. Design half-open time windows, stable timestamp/tag identities, avoid trigger loops, and test retries/concurrency before deploying to production.