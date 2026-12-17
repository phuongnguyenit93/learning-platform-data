# Designing Raw Data, Scheduled Rollups, and Retention Policies

## Practice Objectives

A long-running time-series system must solve three problems simultaneously:

1. Collect and retain raw data with enough granularity to investigate incidents, inspect sensors, and recompute results.
2. Build time-windowed rollup layers so long-term dashboards and reports do not scan all raw data.
3. Expire aging data according to agreed policies while ensuring rollup jobs complete before source data is purged.

This practice builds a telemetry pipeline for a factory: sensors report temperature, pressure, vibration, and energy counters every 10 seconds. Data is retained at three resolutions: 10-second raw, 1-minute rollup, and 1-hour rollup. The retention durations below are design examples for learning and experimentation; production systems must choose durations based on investigation needs, operations, cost, and compliance regulations.

The scope covers Telegraf, measurement/tag/field modeling, capacity sizing, weighted aggregations, late-arriving data, backfill, and implementation differences across InfluxDB 1.x, 2.x, 3 Core, and 3 Enterprise.

## 1. Problem Statement and Target Architecture

Suppose a factory has 1,000 devices, each sending one metric every 10 seconds. Operations needs to:

- View 10-second data for the past two weeks to investigate abnormal vibration or calibrate sensors.
- View 1-minute trends for 90 days to analyze production shifts and compare devices.
- View 1-hour trends for roughly two years for maintenance planning and energy reporting.
- Keep alarm events in full detail to know exactly what happened rather than averaging them per minute.
- Tolerate late-arriving data within a defined window; data arriving beyond that window must follow a dedicated backfill procedure.

Logical architecture:

~~~text
Sensors / PLCs / Gateways
          |
          | MQTT or device protocol
          v
       Telegraf
  parse JSON / attach tags
  normalize timestamps
          |
          | write raw, 10-second interval
          v
   InfluxDB - raw
   sensor_raw (10s)
   retention 14 days
          |
          | task / CQ / scheduled downsampler
          v
   InfluxDB - rollup 1m
   sensor_1m
   retention 90 days
          |
          | task / CQ / scheduled downsampler
          v
   InfluxDB - rollup 1h
   sensor_1h
   retention 730 days

Alarm events --------------------> alarm_events
                                   retention per business requirements
~~~

Raw data and rollups are separate data tiers. Aggregation jobs read from the source tier and write results to the target tier. Retention only manages data age; it never computes averages, sums, or extrema in place of downsampling.

Never delete raw data before confirming rollups succeeded, captured sufficient data, and waited past the late-arrival window. If long-term retention is required for auditing, maintain a separate backup/archive policy; InfluxDB retention does not replace backups.

## 2. Designing Schemas for Raw and Rollups

### 2.1. Measurement and Tags

Use a raw measurement named `sensor_raw` with tags that have bounded cardinality and filtering utility:

| Tag | Example | Reason |
|---|---|---|
| `site` | `hcmc` | Distinguish plant/region |
| `line` | `line-a` | Filter by production line |
| `device_id` | `press-04` | Inspect per-device history |
| `sensor_type` | `pressure` | Distinguish sensor types sharing a measurement |

Never put timestamps, request IDs, event IDs, per-message UUIDs, or random values into tags. High-cardinality values inflate series cardinality and index cost. If a unique event ID must be stored, usually store it in a field or a dedicated event store.

Tags must be preserved in rollups if users need to filter by them. Dropping `device_id` during aggregation merges multiple devices into one series; individual device history cannot be recovered from that rollup afterward.

### 2.2. Raw Data Fields

Sample JSON payload from a gateway:

~~~json
{
  "ts": 1704074400000,
  "site": "hcmc",
  "line": "line-a",
  "device_id": "press-04",
  "sensor_type": "pressure",
  "temperature_c": 28.4,
  "pressure_kpa": 101.2,
  "vibration_mm_s": 0.31,
  "energy_wh_total": 19402,
  "energy_delta_wh": 1.7,
  "quality_ok": true
}
~~~

Once parsed by Telegraf, the data corresponds semantically to Line Protocol:

~~~text
sensor_raw,site=hcmc,line=line-a,device_id=press-04,sensor_type=pressure temperature_c=28.4,pressure_kpa=101.2,vibration_mm_s=0.31,energy_wh_total=19402i,energy_delta_wh=1.7,quality_ok=true 1704074400000000000
~~~

The timestamp in this JSON example is Unix milliseconds; Telegraf must be configured with the matching `timestamp_format`. InfluxDB stores timestamps in UTC. If a gateway emits local time, the payload must carry an offset or be parsed using an explicit timezone. Never add or subtract timezone offsets again during downsampling.

### 2.3. Rollup Fields

Do not keep only an average value. A 1-minute rollup may require these fields:

| Rollup Field | Calculation from Raw | Purpose |
|---|---|---|
| `temperature_sum` | Sum of temperatures in window | Compute weighted mean at higher tiers |
| `temperature_count` | Count of valid temperature samples | Detect missing samples and compute mean |
| `temperature_min` | Minimum temperature | Find lowest level |
| `temperature_max` | Maximum temperature | Find temperature peaks |
| `pressure_sum` / `pressure_count` | Sum and count of pressure samples | Compute accurate mean |
| `pressure_min` / `pressure_max` | Pressure extrema | Check operating limits |
| `vibration_max` | Maximum vibration | Catch brief vibration spikes |
| `energy_delta_wh` | Energy increment in window | Compute total energy consumption |

You can additionally store `mean` for query convenience, while still keeping `sum` and `count` if rolling up further to 1-hour or 1-day tiers.

Alarm events should go into a separate measurement, such as `alarm_events`, with tags `site`, `line`, `device_id`, and `severity`; fields can include `alarm_code`, `observed_value`, `threshold`, and `message`. Avoid making random `event_id` values into tags when event volume is high. Never downsample alarm events like gauges: retain exact timestamps, error codes, and diagnostic details per business retention.

The 1-hour rollup measurement can store `temperature_sum`, `temperature_count`, `temperature_min`, `temperature_max`, `pressure_sum`, `pressure_count`, `pressure_min`, `pressure_max`, `vibration_max`, and `energy_delta_wh`. Dashboards compute the mean as total sum divided by total count.

### 2.4. Why You Cannot Naively Average Averages

Suppose one minute has 6 valid samples and the next minute has only 2 samples. Averaging the two per-minute averages weights both minutes equally despite differing sample counts.

The true mean across both minutes is:

\[
\text{mean} =
\frac{\sum \text{temperature\_sum}}
     {\sum \text{temperature\_count}}
\]

With only `temperature_avg` and no `count`, you cannot always recompute exact averages when rolling up across multiple windows. Keeping `sum` and `count` is therefore the safe pattern for multi-tier rollups.

For min/max, aggregation is simpler: the min of per-minute mins is the hourly min; the max of per-minute maxes is the hourly max.

### 2.5. Cumulative Counters and Resets

`energy_wh_total` is a cumulative counter. Never sum cumulative counter values within a window. For instance, readings `1000, 1005, 1010` do not mean `3,015 Wh` consumed; the increase across the interval is only `10 Wh` assuming no reset.

For a monotonically increasing counter, the window delta can be computed as last value minus first value. However, you must handle edge cases explicitly:

- Device reboots and counter resets to 0.
- Counter wraps around at a hardware rollover limit.
- First or last sample in the window is missing.
- Device retransmits old data or out-of-order timestamps.

If the ending value is smaller than the starting value, never blindly treat a negative difference as consumption. You must know whether the device resets to 0 or wraps around a specific modulus. Without reset handling metadata, flag the window invalid or apply vendor-verified rules. Keep raw data so deltas can be recomputed if bugs are discovered.

In the pipeline examples below, `energy_delta_wh` represents per-sample increments already computed by the gateway or a reset-aware preprocessor. If the source only emits `energy_wh_total`, add a stateful delta step before emitting this field; never subtract values across disconnected batches while ignoring resets or missing samples.

## 3. Choosing Retention for Each Tier

An illustrative configuration:

| Data Tier | Resolution | Retention Period | Reason |
|---|---:|---:|---|
| Raw | 10 seconds | 14 days | Incident triage, sensor checks, recent rollup recomputation |
| Rollup 1m | 1 minute | 90 days | Shift/daily operational reports, trend analysis |
| Rollup 1h | 1 hour | 730 days | Seasonal analysis, maintenance, long-term reporting |
| Alarm events | Event-driven | Per policy, e.g., 1 year | Preserve exact alarm content and timestamps |

These intervals are not InfluxDB defaults. Consult data consumers: how long is detailed triage needed, how far back must reports query, what legal rules apply, and where are backups stored?

### 3.1. Estimating Point Volume Before Choosing Retention

For a series reporting one point every 10 seconds:

- 86,400 seconds/day divided by 10 seconds = 8,640 points/day/device.
- 1,000 devices generate 8.64 million raw points per day.
- 14 days of raw equals roughly 120.96 million points.
- 1-minute rollup creates 1,440 points/day/device; 90 days equals 129.6 million points for 1,000 devices.
- 1-hour rollup creates 24 points/day/device; 730 days equals 17.52 million points for 1,000 devices.

These point counts assume one series per device per tier. One point can carry multiple fields. If each device emits multiple measurements or distinct tag sets, point and series counts increase.

Estimation formula:

\[
\text{points/day} =
\text{series count}
\times
\frac{86400}{\text{sampling interval in seconds}}
\]

Point count is not byte size. Actual storage depends on tag count, field count, string lengths, cardinality, compression ratios, shard/file layouts, and index overhead. Measure real storage on a representative sample and extrapolate; never multiply point counts by an arbitrary byte constant to finalize budgets.

Note: total points in the 1-minute rollup can exceed 14-day raw points because the rollup is kept much longer. Downsampling lowers temporal resolution, yet longer retention can still increase total stored points.

### 3.2. Late Windows and Safety Margins

Raw retention must exceed the combined time required to:

- Receive worst-case late data from gateways.
- Allow tasks/CQs to run and retry after failures.
- Recover from database or scheduler downtime.
- Validate rollup quality and perform backfills.
- Triage operational incidents before source data expires.

For example, if devices can backfill offline data for 24 hours, tasks run hourly, and operations needs two days for incident triage, 14-day raw retention is far safer than 2-day raw. Size using measured or agreed worst-case delays, not average latency.

## 4. Collecting Data with Telegraf

Telegraf provides an MQTT input plugin and a JSON parser to convert payloads into measurements, tags, fields, and timestamps. For straightforward JSON structures, `json_v2` explicitly maps tags, fields, and timestamps.

Example MQTT input configuration:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt-broker:1883"]
  topics = ["plant/+/sensors"]
  qos = 1
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_raw"
    timestamp_path = "ts"
    timestamp_format = "unix_ms"
    timestamp_timezone = "UTC"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "site"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "line"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "device_id"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "sensor_type"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "pressure_kpa"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "vibration_mm_s"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "energy_wh_total"
      type = "int"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "energy_delta_wh"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "quality_ok"
      type = "bool"
~~~

JSON paths must match real payloads. If a topic carries multiple message shapes or fields that are occasionally absent, configure `optional` intentionally and test every shape; never mark everything optional just to mask upstream data bugs.

Timestamps in the example are Unix milliseconds. If gateways emit RFC3339 with offsets, use the matching timestamp format and verify timezone handling. Never let Telegraf stamp receive time if business logic requires sensor measurement time.

### 4.1. Selecting Output by InfluxDB Version

InfluxDB 1.x:

~~~toml
[[outputs.influxdb]]
  urls = ["http://influxdb1:8086"]
  database = "plant"
  retention_policy = "raw_14d"
~~~

InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb2:8086"]
  token = "INFLUX_TOKEN_FROM_SECRET_STORE"
  organization = "ops"
  bucket = "plant-raw"
~~~

InfluxDB 3.x with Telegraf 1.38 or later:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "INFLUX_TOKEN_FROM_SECRET_STORE"
  database = "plant_raw"
~~~

Store tokens in a secret store or environment variables; never commit real tokens into config files. With InfluxDB 3, the v3 output plugin uses the native HTTP API; v1/v2 output plugins can target compatibility APIs when preserving legacy configs.

The string `INFLUX_TOKEN_FROM_SECRET_STORE` in the examples is solely a placeholder. Replace it with the secret store reference or environment variable syntax supported by your Telegraf deployment; never connect using the literal placeholder string.

Telegraf batches metrics per `flush_interval` or batch size limits. When writes fail, batches remain in the output buffer for subsequent flush retries. Buffers are bounded; during prolonged target outages when the buffer fills, Telegraf drops the oldest metrics to make room for new ones. If zero data loss is required during extended outages, design a durable message queue or dedicated spooling; never treat Telegraf's in-memory buffer as durable storage.

The MQTT consumer supports delivery tracking; when properly configured, messages are acknowledged only after outputs succeed. Test retries, reconnects, broker sessions, and duplicate delivery in your environment.

## 5. Building Storage Tiers by Version

### 5.1. InfluxDB 1.x: Retention Policies and Continuous Queries

InfluxDB 1.x allows multiple retention policies per database. One RP is marked `DEFAULT` so writers omitting an RP target it automatically.

Create the database and RPs:

~~~sql
CREATE DATABASE "plant";

CREATE RETENTION POLICY "raw_14d"
ON "plant"
DURATION 14d
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "rollup_90d"
ON "plant"
DURATION 90d
REPLICATION 1;

CREATE RETENTION POLICY "rollup_2y"
ON "plant"
DURATION 730d
REPLICATION 1;
~~~

The example targets a single node, so replication factor is 1. InfluxDB Enterprise clusters must set replication according to cluster topology and availability policy.

Create a CQ aggregating raw data to 1-minute resolution:

~~~sql
CREATE CONTINUOUS QUERY "cq_sensor_1m"
ON "plant"
RESAMPLE EVERY 1m FOR 15m
BEGIN
  SELECT
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max",
    SUM("pressure_kpa") AS "pressure_sum",
    COUNT("pressure_kpa") AS "pressure_count",
    MAX("vibration_mm_s") AS "vibration_max",
    SUM("energy_delta_wh") AS "energy_delta_wh"
  INTO "rollup_90d"."sensor_1m"
  FROM "raw_14d"."sensor_raw"
  GROUP BY time(1m), *
END;
~~~

`GROUP BY time(1m)` creates 1-minute windows. The `*` wildcard preserves tags in the output so rollups remain filterable by `site`, `line`, and `device_id`. Omitting tags merges devices into a single series.

`RESAMPLE EVERY 1m FOR 15m` schedules the CQ every minute and re-evaluates the last 15 minutes of data. `FOR` must be at least as long as the `GROUP BY time` interval or `EVERY` interval to prevent gaps between runs. Size `FOR` according to measured data latency.

Create a CQ rolling 1-minute data up to 1 hour:

~~~sql
CREATE CONTINUOUS QUERY "cq_sensor_1h"
ON "plant"
RESAMPLE EVERY 1h FOR 2h
BEGIN
  SELECT
    SUM("temperature_sum") AS "temperature_sum",
    SUM("temperature_count") AS "temperature_count",
    MIN("temperature_min") AS "temperature_min",
    MAX("temperature_max") AS "temperature_max",
    SUM("pressure_sum") AS "pressure_sum",
    SUM("pressure_count") AS "pressure_count",
    MAX("vibration_max") AS "vibration_max",
    SUM("energy_delta_wh") AS "energy_delta_wh"
  INTO "rollup_2y"."sensor_1h"
  FROM "rollup_90d"."sensor_1m"
  GROUP BY time(1h), *
END;
~~~

To read hourly mean temperature, divide total `temperature_sum` by total `temperature_count`. Never take a simple average of per-minute `temperature_avg` values if sample counts vary across minutes.

Basic CQs run over real-time data and construct time ranges dynamically upon execution. To process historical data older than the CQ's real-time window, execute an explicit `INTO` query with bounded time ranges to backfill. Never assume creating a CQ today automatically aggregates all pre-existing history in the database.

Verify CQs and RPs using administrative commands and query the target measurements directly. InfluxDB 1.x retention enforcement runs periodically, defaulting to every 30 minutes. Data past its RP duration remains queryable until the next enforcement pass.

### 5.2. InfluxDB 2.x: Bucket Retention and Flux Tasks

In InfluxDB 2.x, separate raw and rollups into buckets with dedicated retentions:

~~~bash
influx bucket create --name plant-raw --org ops --retention 14d
influx bucket create --name plant-1m --org ops --retention 90d
influx bucket create --name plant-1h --org ops --retention 730d
~~~

A Flux task can run hourly, wait five minutes for late arrivals, and compute 1-minute windows. The example below illustrates preserving `sum` and `count` for temperature so weighted means can be computed later:

~~~flux
option task = {
    name: "plant-sensor-1m-temperature",
    every: 1h,
    offset: 5m,
}

source =
    from(bucket: "plant-raw")
        |> range(start: -duration(v: int(v: task.every) * 2))
        |> filter(fn: (r) =>
            r._measurement == "sensor_raw" and
            r._field == "temperature_c"
        )

temperatureSum =
    source
        |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
        |> set(key: "_field", value: "temperature_sum")

temperatureCount =
    source
        |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
        |> set(key: "_field", value: "temperature_count")

energyDelta =
    from(bucket: "plant-raw")
        |> range(start: -duration(v: int(v: task.every) * 2))
        |> filter(fn: (r) =>
            r._measurement == "sensor_raw" and
            r._field == "energy_delta_wh"
        )
        |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
        |> set(key: "_field", value: "energy_delta_wh")

union(tables: [temperatureSum, temperatureCount, energyDelta])
    |> set(key: "_measurement", value: "sensor_1m")
    |> to(bucket: "plant-1m", org: "ops")
~~~

This is a skeleton for temperature. In production tasks, add branches for min, max, pressure, and vibration while preserving analytical tags. Do not coerce all fields into one generic type. Count fields are integers; sum and extremum fields match the source data types.

If only a field's average is needed without further weighted aggregation, `aggregateWindow` with `fn: mean` suffices. However, if 1-minute windows roll up into 1-hour windows, storing `sum` and `count` avoids bias when minutes have uneven sample counts.

Tasks use `task.every` to determine query windows and `offset` to delay execution. The `range` above looks back two `task.every` intervals, handling late arrivals within that lookback. Tune lookback and offset to actual latency; if devices can backfill data days later, add a separate backfill process rather than extending task schedules indefinitely.

Create the 1-hour task reading from the 1-minute bucket into the 1-hour bucket following the same pattern: filter `sensor_1m`, sum `temperature_sum` and `temperature_count`, take min of `temperature_min`, max of `temperature_max`, and sum `energy_delta_wh`. Write results into `plant-1h`.

Operational notes:

- Tasks are not guaranteed to execute at exact wall-clock seconds; monitor task run logs and task status.
- If the source bucket has finite retention, tasks must finish before source data exceeds bucket retention.
- When data can arrive late, configure an adequate `offset` and intentional overlap in `range`.
- Run a one-off query or dedicated backfill script for data older than the task lookback.
- Verify output after task runs; creating a task does not guarantee rollups contain complete data.

InfluxDB 2.x retention enforcement runs periodically, defaulting to every 30 minutes. It deletes a shard group only after the entire time range of that shard group exceeds the retention period. Thus data can remain queryable past its retention age for a duration depending on shard group duration and enforcement timing.

### 5.3. InfluxDB 3 Core: Database Retention and Processing Engine

InfluxDB 3 Core unifies database and retention policy concepts. If migrating from InfluxDB 1.x, note that RP is no longer an independent retention entity in Core's data model. If migrating from InfluxDB 2.x, a database corresponds to a bucket in data organization.

Create three databases with distinct retention periods:

~~~bash
influxdb3 create database --retention-period 14d plant_raw
influxdb3 create database --retention-period 90d plant_1m
influxdb3 create database --retention-period 730d plant_1h
~~~

In Core, retention periods can only be set at database creation and cannot be modified afterward. Changing retention later requires creating a new database with the desired duration and migrating data intentionally.

InfluxDB 3 Core includes the Processing Engine to execute trigger-driven Python plugins. Processing Engine requires a configured plugin directory; Docker images and DEB/RPM packages may preconfigure this, whereas binary/source runs may require declaring the plugin directory explicitly.

InfluxDB provides an official Downsampler plugin. Example creating a trigger rolling temperature, pressure, and vibration from raw into the 1-minute database:

~~~bash
influxdb3 create trigger \
  --database plant_raw \
  --path "gh:influxdata/downsampler/downsampler.py" \
  --trigger-spec "every:1h" \
  --trigger-arguments 'source_measurement=sensor_raw,target_measurement=sensor_1m,target_database=plant_1m,interval=1m,window=2h,offset=5m,calculations=temperature_c:avg.pressure_kpa:avg.vibration_mm_s:max.energy_delta_wh:sum,specific_fields=temperature_c.pressure_kpa.vibration_mm_s.energy_delta_wh' \
  sensor_1m_downsample
~~~

In this example:

- `source_measurement` is the input measurement.
- `target_measurement` is the destination measurement.
- `target_database` is the database holding rollups.
- `interval` is the resolution of each output window.
- `window` is the historical span processed per downsampling run.
- `offset` shifts the time window per plugin configuration.
- `calculations` specifies per-field aggregation functions.
- `specific_fields` restricts which fields are processed.

The Downsampler plugin supports calculations such as `avg`, `sum`, `min`, `max`, `median`, `count`, `stddev`, `first_value`, `last_value`, `var`, and `approx_median`. Each aggregated record carries metadata `record_count`, `time_from`, and `time_to` showing how many source points were merged and the source timestamp bounds.

The illustrative command above uses `avg` for temperature and pressure. `record_count` counts merged source points, not necessarily valid non-null values for each individual field. If a field may be absent on some points, do not use `record_count` as `temperature_count`; use an explicit field `count` or a custom plugin to track per-field counts. Because the trigger runs every hour with a 2-hour window, consecutive runs overlap in time. Before enabling in production, test duplicate output behavior on your exact InfluxDB 3 version and choose an appropriate late-data/backfill strategy; never treat the schedule example as an upsert guarantee.

Create a second trigger from `plant_1m` to `plant_1h` with the same plugin, updating source database, source/target measurements, `interval` to `1h`, and an appropriate `window`. Only aggregate fields designed to combine validly; if weighted means are needed, ensure `sum`/`count` exist and verify plugin/version behavior.

The Downsampler plugin also supports HTTP-triggered downsampling for batched backfills. Use `batch_size`, `backfill_start`, and `backfill_end` to chunk historical ranges safely. Monitor logs in `system.processing_engine_logs`; logs include a task ID to trace each execution.

Idempotency note: rerunning a time interval can produce outputs sharing measurement/tag/timestamp with existing rollups. InfluxDB 3 Core must not be assumed to always overwrite duplicate points with last-write-wins semantics. Test behavior on your exact version; for published rollups, follow a controlled staging/rebuild workflow and verify results before switching dashboards to regenerated data.

InfluxDB 3 Core enforces retention at query time: points older than the retention period are filtered out of query results even if physical files are not yet deleted. Valid units include hours, days, weeks, months, and years; practical minimum is 1 hour. Use `none` for infinite retention. A value of `0d` expires data immediately at query time—unlike InfluxDB 1.x and 2.x where `0` means infinite retention.

### 5.4. InfluxDB 3 Enterprise: Database and Table Retention

InfluxDB 3 Enterprise supports both database retention and table retention. Table retention overrides database retention for that table. For instance, a database can default to 90 days while a raw table specifies 14 days and an audit table specifies one year.

Design guidelines:

- Database retention sets the default lifetime for tables.
- Table retention handles tables with different needs, such as short-lived raw telemetry and long-lived audit events.
- Table retention is set at table creation; current docs state table retention cannot be altered after creation.
- Database retention can be updated; tables with explicit retention continue honoring their own settings.

Enterprise also includes the Processing Engine and Downsampler plugin. In cluster deployments, verify which nodes execute triggers, data permissions, retries, logs, object storage, and cluster policies. Never copy a Core setup straight to Enterprise without accounting for topology and licensing.

## 6. Querying and Verifying Data Tiers

### 6.1. Querying Raw Data for Device Triage

InfluxQL:

~~~sql
SELECT
  "temperature_c",
  "pressure_kpa",
  "vibration_mm_s",
  "energy_wh_total",
  "energy_delta_wh"
FROM "raw_14d"."sensor_raw"
WHERE
  "site" = 'hcmc'
  AND "device_id" = 'press-04'
  AND time >= now() - 2h
ORDER BY time ASC;
~~~

Flux:

~~~flux
from(bucket: "plant-raw")
    |> range(start: -2h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_raw" and
        r.site == "hcmc" and
        r.device_id == "press-04"
    )
    |> keep(columns: ["_time", "_field", "_value", "site", "line", "device_id"])
    |> sort(columns: ["_time"])
~~~

SQL in InfluxDB 3:

~~~sql
SELECT
  time,
  temperature_c,
  pressure_kpa,
  vibration_mm_s,
  energy_wh_total,
  energy_delta_wh
FROM sensor_raw
WHERE site = 'hcmc'
  AND device_id = 'press-04'
  AND time >= now() - INTERVAL '2 hours'
ORDER BY time;
~~~

These queries use bounded time ranges and explicit tag predicates to minimize scanned data.

### 6.2. Querying the 1-Minute Rollup

To retrieve 1-minute mean temperature from `sum`/`count`, compute `temperature_sum / temperature_count`. If fields reside in separate Flux rows, pivot or aggregate so sum and count align on the same row before dividing.

In InfluxQL when fields share the same point:

~~~sql
SELECT
  "temperature_sum" / "temperature_count" AS "temperature_avg",
  "temperature_min",
  "temperature_max",
  "vibration_max",
  "energy_delta_wh"
FROM (
  SELECT
    SUM("temperature_sum") AS "temperature_sum",
    SUM("temperature_count") AS "temperature_count",
    MIN("temperature_min") AS "temperature_min",
    MAX("temperature_max") AS "temperature_max",
    MAX("vibration_max") AS "vibration_max",
    SUM("energy_delta_wh") AS "energy_delta_wh"
  FROM "rollup_90d"."sensor_1m"
  WHERE
    "site" = 'hcmc'
    AND "device_id" = 'press-04'
    AND time >= now() - 24h
  GROUP BY time(1h), "site", "device_id"
)
~~~

Each returned row is an hourly aggregation computed from 1-minute windows. To inspect individual minutes, use `GROUP BY time(1m)` or query the rollup points directly.

This query assumes the 1-minute rollup stores `temperature_sum` and `temperature_count`. If a pipeline stores only `temperature_avg`, query the actual fields present and do not apply the sum/count formula to missing fields.

### 6.3. Querying the 1-Hour Rollup with InfluxDB 3 SQL

SQL `date_bin` buckets timestamps into time windows. Example computing weighted hourly mean and extrema from 1-minute data:

The query below likewise assumes `sensor_1m` was designed to retain `sum`/`count`/`min`/`max`. If the Downsampler plugin writes only `avg`, adapt the query to the actual output schema or add custom aggregations to capture required statistics.

~~~sql
SELECT
  date_bin(INTERVAL '1 hour', time) AS hour_start,
  site,
  line,
  device_id,
  SUM(temperature_sum) / NULLIF(SUM(temperature_count), 0) AS temperature_avg,
  MIN(temperature_min) AS temperature_min,
  MAX(temperature_max) AS temperature_max,
  MAX(vibration_max) AS vibration_max,
  SUM(energy_delta_wh) AS energy_delta_wh
FROM sensor_1m
WHERE time >= now() - INTERVAL '30 days'
GROUP BY 1, site, line, device_id
ORDER BY hour_start;
~~~

Once `sensor_1h` exists, dashboard queries should read from it directly rather than recomputing from raw every time. Verify that tag groups preserve `device`/`site`/`line` and rollup timestamps consistently denote window start or window end per pipeline convention.

## 7. Late-Arriving Data, Resampling, and Backfill

Data can arrive late due to gateway disconnects, broker queuing, device backfilling, or device clock skew. If a task reads only the most recently closed window, points arriving after the run miss the rollup.

Design must distinguish:

- **Late arrival within SLA:** delayed data still falling inside the tolerated wait window; scheduled tasks re-evaluate recent windows.
- **Backfill beyond SLA:** data arriving after the wait window; handled via a dedicated time-range backfill workflow.
- **Data correction:** historical source data was revised; affected rollups must be identified and recomputed cleanly.

### 7.1. Choosing Offset and Lookback

Suppose devices can report up to 5 minutes late:

- Task runs every hour.
- 5-minute offset waits for messages arriving just past the hour boundary.
- Lookback covers enough windows for recomputation.
- Raw retention stays long enough to recover from outages and run backfills.

Measure actual arrival delay using event timestamps vs. Telegraf/InfluxDB ingest timestamps. Never guess offsets. If p99 delay is 4 minutes while occasional 2-hour outages happen, a 5-minute offset handles routine jitter while 2-hour outages still require backfill.

### 7.2. InfluxDB 1.x

CQs operate on real-time data. `RESAMPLE EVERY/FOR` re-evaluates recent intervals, but does not automatically backfill history predating CQ creation. Run `INTO` queries with explicit time ranges to populate older history.

Before raw RPs expire, verify CQs ran completely and target measurements hold expected windows. `FOR` must cover normal lateness and schedule cadence without growing unboundedly and forcing excessive scans.

### 7.3. InfluxDB 2.x

Task `offset` delays execution while keeping the query range anchored to the task schedule. Downsampling tasks must finish before source points age out of bucket retention. For historical data, execute a Flux script with explicit ranges or run a dedicated one-off backfill job.

Tasks can reprocess overlapping intervals. When rewriting the same measurement/tag/timestamp, understand duplicate point semantics and ensure recomputed values are deterministic. Keep task queries time-bounded to avoid scanning entire buckets on every run.

### 7.4. InfluxDB 3.x

The Downsampler plugin supports scheduled processing and batched HTTP backfills. Use scheduled windows for recent data and the backfill endpoint for specific historical spans. Track `task_id` in `system.processing_engine_logs`, confirm each batch succeeded, and check `record_count`.

Never assume retries or window re-runs act as deterministic upserts across all InfluxDB 3 versions. When replacing published rollups, validate duplicate point behavior in a test database first, then execute a controlled rebuild/staging workflow that supports rollback.

## 8. Retention Policies and When Data Actually Disappears

Retention evaluates point timestamps against current time. Historical points written during a backfill may expire immediately upon arrival in a short-retention bucket/database.

| Version | Configuration Unit | Enforcement Mechanism |
|---|---|---|
| InfluxDB 1.x | Retention Policy per database | Retention service checks periodically and drops expired shards |
| InfluxDB 2.x | Bucket retention period | Retention service drops shard groups once the entire shard group exceeds retention |
| InfluxDB 3 Core | Database retention period | Query-time filter; physical files may be deleted later |
| InfluxDB 3 Enterprise | Database and table retention | Query-time filter, followed by retention service file/compaction cleanup |

In InfluxDB 2.x, the retention service runs every 30 minutes by default. Data remains queryable until its shard group is dropped; actual lifespan can reach retention period plus shard group duration. Never test retention expecting points to vanish at the exact second they reach the retention age.

In InfluxDB 3 Core, points past retention are filtered from query results immediately even before physical files are deleted. This distinction matters when reconciling object storage usage against query results.

In InfluxDB 1.x, `DURATION INF` stores infinitely; finite RPs have a 1-hour minimum. In InfluxDB 2.x, retention `0` (e.g., `0s`) means infinite; finite buckets have a 1-hour minimum. In InfluxDB 3 Core/Enterprise, duration `0` marks data expired immediately at query time; use `none` for infinite retention. Never copy `0` blindly across generations.

Retention does not replace backups. Backups require their own schedules, scope, retention, and restore tests. If legal rules mandate retaining raw records, never rely solely on rollups since detail is discarded during downsampling.

## 9. End-to-End Acceptance Testing

Test in an isolated database/bucket with dedicated measurement and tag identifiers. Never test short 1-hour retentions on production data.

### 9.1. Ingest Testing

- Send at least 30 points spaced 10 seconds apart for one device.
- Check measurement, tags, field types, and timestamps.
- Confirm read-back timestamps match UTC event times.
- Send one message with a missing field and one with an invalid field type to verify parser/validation handling.
- Briefly disconnect the broker or InfluxDB; confirm retries, buffering, and acknowledgements behave per design.

### 9.2. Rollup Testing

With 30 raw points over 5 minutes, the 1-minute rollup must hold up to 5 windows for that device if every minute has at least one sample. Verify:

- `temperature_count` equals the number of valid temperature samples per minute.
- `temperature_sum` equals the sum of valid samples.
- `temperature_min` and `temperature_max` match raw data.
- `temperature_avg` computed from `sum/count` matches independent calculations.
- Tags `site`, `line`, and `device_id` are preserved.
- Empty windows are not turned into `0` when `0` is not a real measurement.

Next, generate enough 1-minute data to verify the 1-hour rollup; confirm total count equals the sum of per-minute counts and min/max remain accurate.

### 9.3. Late-Arrival Testing

1. Send points for a 1-minute window.
2. Wait for the task/CQ to process the first pass.
3. Send a point carrying an event timestamp inside that earlier window, arriving late within the SLA.
4. Wait for the task rerun or trigger a resample.
5. Verify rollup `sum`, `count`, `min`/`max` update according to version semantics.
6. Send a point outside the SLA and confirm the backfill procedure triggers.
7. Verify logs trace source time range, task run, and outcome.

### 9.4. Retention Testing

Do not wait 14 or 90 days in CI. Create an isolated test environment using the shortest supported retention, typically 1 hour, with controlled timestamps.

- Verify retention settings on the RP/bucket/database/table.
- Verify in-policy points remain queryable.
- Verify expired points are filtered/dropped according to version semantics.
- For v1/v2, wait for the retention enforcement service and shard boundaries; do not assert instant deletion.
- For v3, verify query-time filtering first, then observe physical file cleanup.
- Confirm rollups survive after raw data expires.
- Verify backup/restore independently of retention.

### 9.5. Acceptance Criteria

| Criterion | Required Outcome |
|---|---|
| Ingest | No lost tags/fields and accurate timestamps |
| Raw | Detailed data queryable throughout raw retention |
| Rollup 1m | Sum/count/min/max match source data |
| Rollup 1h | Weighted mean and extrema are accurate |
| Late data | In-SLA arrivals fold into rollups |
| Backfill | Historical spans can be reprocessed and reconciled |
| Retention | Each tier expires according to policy |
| Observability | Task/CQ logs, input/output point counts, and errors visible |
| Recovery | Can recover from outages without premature raw expiration |

## 10. Pipeline Monitoring and Troubleshooting

Monitor at least these metrics:

- Messages/metrics received from the broker.
- Metrics parsed successfully vs. dropped by Telegraf.
- Telegraf output buffer usage, retry counts, and write latency.
- Raw point counts per device and event-time vs. ingest-time lag.
- Last run timestamp and success status of CQs/tasks/triggers.
- Downsampled records, `record_count`, `time_from`, and `time_to`.
- Missing rollup windows, sample counts per window, and completion duration.
- Storage size of raw/rollups, growth rate, and remaining time before raw expiration.

Diagnostic table:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Raw has data but rollup is empty | CQ/task never ran, wrong filter, wrong source measurement | Check schedule, query source with exact time range and tags |
| Rollup misses recent minutes | Task ran before data arrived; offset/lookback too short | Compare event-time vs. ingest-time and lengthen wait window per SLA |
| 1-hour mean is skewed | Unweighted average of averages | Divide total `sum` by total `count` |
| Energy total is abnormally huge | Summed cumulative counter instead of computing delta | Check counter resets and delta logic |
| Tags vanished in rollups | `GROUP BY` dropped tags or pipeline altered group key | Check `GROUP BY *`, Flux group keys, or SQL `GROUP BY` |
| Raw expired before rollup completed | Retention shorter than schedule/lookback/outage | Extend raw retention and run rollups ahead of expiration |
| Old data ignored by CQ | CQ runs real-time only | Backfill using bounded `INTO` queries |
| v2 task runs late | Scheduler does not guarantee exact-second execution | Check task run logs and execution durations |
| Data expired yet storage unchanged | Enforcement/compaction incomplete | Check shard groups or retention service |
| v3 rollup behaves unexpectedly on retry | Duplicate points lack guaranteed last-write-wins semantics | Verify exact version and use controlled rebuild workflow |

## 11. Design Rules to Prevent Data Loss and Calculation Errors

- Keep raw data long enough to recover tasks after outages and process late data.
- Lower raw retention only after rollups are verified.
- Never drop tags that dashboards or business logic still need.
- Keep `sum`/`count` when rolling up across multiple tiers.
- Never average averages if window sample counts can vary.
- Never sum cumulative counters; compute deltas and handle resets/rollovers.
- Never fill empty windows with `0` if `0` means something different from "no samples."
- Track event-time and ingest-time timestamps separately in logs/monitoring.
- Base offsets/lookbacks on measured late-arrival distributions.
- Run backfills in bounded batches, log progress, and reconcile counts.
- Avoid unnecessary tag cardinality.
- Monitor queries and storage separately per data tier.
- Maintain backups and restore tests independent of retention.

## 12. Complete Practice Scenario

Deploy a test environment with three databases/buckets:

- `plant_raw`: 10-second data, retained 14 days.
- `plant_1m`: 1-minute rollups, retained 90 days.
- `plant_1h`: 1-hour rollups, retained 730 days.

Configure Telegraf to consume MQTT JSON, normalize Unix millisecond timestamps, and write raw data. Generate test data for three devices across distinct sites and lines. Confirm raw data contains exact sample counts and tags.

Next, create a 1-minute aggregation task/CQ/trigger. Each window must contain `temperature_sum`, `temperature_count`, `temperature_min`, `temperature_max`, `pressure_sum`, `pressure_count`, `vibration_max`, and `energy_delta_wh`. Reconcile one window by querying raw points and computing expected results independently.

Create the 1-hour rollup from 1-minute data. Compute `temperature_avg` as total `temperature_sum` divided by total `temperature_count`. Verify min/max, sample counts, and `energy_delta_wh`. Confirm tags preserve `device`/`site`/`line`.

Send a sample delayed by 3 minutes to test offset/lookback. Then send a sample delayed by 2 hours to trigger backfill. Inspect logs, processed time intervals, and post-backfill results.

Finally, spin up an isolated retention test environment. Use a 1-hour retention, write points with timestamps inside and outside the window, and observe query and enforcement behavior per version. Confirm rollups persist after raw points expire. Archive configs, queries, outputs, and logs as acceptance artifacts.

## Official References

- [InfluxDB 1.x: Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/)
- [InfluxDB 1.x: Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)
- [InfluxDB 1.x: Retention enforcement configuration](https://docs.influxdata.com/influxdb/v1/administration/config/)
- [InfluxDB 2.x: Downsample data with tasks](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/)
- [InfluxDB 2.x: Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/)
- [InfluxDB 2.x: Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/)
- [InfluxDB 2.x: Create a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/)
- [InfluxDB 3 Core: Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/)
- [InfluxDB 3 Core: Create database and set retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
- [InfluxDB 3 Core: Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/)
- [InfluxDB 3 Core: Downsampler plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/)
- [InfluxDB 3 Enterprise: Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/)
- [InfluxDB 3 Core: SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/)
- [Telegraf: JSON v2 input data format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/)
- [Telegraf: Collect data from MQTT](https://docs.influxdata.com/telegraf/v1/examples/collect-mqtt/)
- [Telegraf: InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/)
- [Telegraf: Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/)
