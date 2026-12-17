# Analyzing the Same Dataset with InfluxQL, Flux, and SQL Across Version Branches

This lab uses a single sensor dataset to run equivalent queries across three InfluxDB generations. You will write the exact same line protocol into InfluxDB 1.x, 2.x, and 3 Core; query using InfluxQL, Flux, or SQL according to each branch's capabilities; and then reconcile timestamps, device groups, and average values to verify the results.

The goal is not merely getting a query to execute. A valid translation must preserve the meaning of measurements, tags, fields, time ranges, aggregation windows, and results. Identical keywords or function names do not guarantee two languages share identical semantics.

## 1. Version Branch Map

| Branch | Primary Language in Lab | Other Usable Languages | Routing Model |
|---|---|---|---|
| InfluxDB OSS 1.x | InfluxQL | Flux on 1.8+ if enabled | Database and retention policy |
| InfluxDB OSS 2.x | Flux | InfluxQL via compatibility API | Organization, bucket; DBRP mapping for InfluxQL |
| InfluxDB 3 Core | SQL | InfluxQL with its own feature set | Database and table; Flux is not supported |

Branch notes to keep in mind:

- InfluxDB 1.x uses InfluxQL via the `/query` endpoint. Flux is available starting in 1.8 but disabled by default and must be enabled in HTTP configuration.
- InfluxDB 2.x uses Flux via `/api/v2/query`. InfluxQL can still be used via `/query` if a database/retention policy (DBRP) pair is mapped to a bucket.
- InfluxDB 3 Core supports SQL and InfluxQL. Flux is not supported. InfluxQL on Core has some differences and limitations compared to InfluxDB 1.x/2.x.

Commands and APIs in this guide focus on InfluxDB OSS 1.x, OSS 2.x, and 3 Core. InfluxDB Enterprise, Cloud, and Clustered may have different APIs, permissions, or limits; check the documentation for your exact product before applying.

## 2. Lab Objectives

Upon completion, you will be able to:

1. Create the same measurement and schema across three generations.
2. Write line protocol with fixed timestamps and explicit precision.
3. Configure 30-day retention using each generation's model.
4. Write InfluxQL, Flux, and SQL queries to compute mean temperature per device in 10-minute windows.
5. Compare results, time boundaries, and how each language represents data.
6. Diagnose errors caused by wrong endpoints, wrong languages, wrong buckets/DBRPs, or unsupported features.

<text></text>

## 3. Standard Dataset

We simulate two sensors in the same factory zone. Each sensor sends three samples, spaced two minutes apart.

Measurement: **environment**

Tags:

- **site**: installation area, used for filtering or partitioning.
- **device**: device identifier, used to group data by sensor.

Fields:

- **temperature**: temperature, floating point.
- **humidity**: relative humidity, floating point.
- **battery_v**: battery voltage, floating point.

All timestamps are Unix time in seconds. The same line protocol batch will be used across all three branches.

### 3.1. Contents of environment.lp

Create a file named **environment.lp** with exactly six lines:

~~~text
environment,site=plant-a,device=sensor-01 temperature=21.5,humidity=45.2,battery_v=3.71 1796536000
environment,site=plant-a,device=sensor-02 temperature=22.0,humidity=46.0,battery_v=3.68 1796536000
environment,site=plant-a,device=sensor-01 temperature=21.7,humidity=45.0,battery_v=3.70 1796536120
environment,site=plant-a,device=sensor-02 temperature=22.4,humidity=46.2,battery_v=3.67 1796536120
environment,site=plant-a,device=sensor-01 temperature=22.1,humidity=44.8,battery_v=3.69 1796536240
environment,site=plant-a,device=sensor-02 temperature=22.8,humidity=46.1,battery_v=3.66 1796536240
~~~

Corresponding timestamps:

| Unix seconds | UTC |
|---:|---|
| 1796536000 | 2026-12-06 05:46:40 |
| 1796536120 | 2026-12-06 05:48:40 |
| 1796536240 | 2026-12-06 05:50:40 |

A line protocol line has the structure:

~~~text
measurement,tag_key=tag_value field_key=field_value timestamp
~~~

The measurement name and tags precede the first space; the field set sits between the first space and the trailing timestamp. Commas separate tags or fields; spaces separate measurement/tag set from the field set. If a tag value contains spaces or special characters, escape it according to line protocol rules.

In this lab, `device` and `site` are tags because they are frequently used for filtering/grouping. `temperature`, `humidity`, and `battery_v` are fields because they are measured values. Keep field types consistent across all points: never write `temperature` as a float on one line and switch to a string on the next.

### 3.2. Expected Raw Data

| UTC Time | Device | Temperature | Humidity | Battery |
|---|---|---:|---:|---:|
| 05:46:40 | sensor-01 | 21.5 | 45.2 | 3.71 |
| 05:46:40 | sensor-02 | 22.0 | 46.0 | 3.68 |
| 05:48:40 | sensor-01 | 21.7 | 45.0 | 3.70 |
| 05:48:40 | sensor-02 | 22.4 | 46.2 | 3.67 |
| 05:50:40 | sensor-01 | 22.1 | 44.8 | 3.69 |
| 05:50:40 | sensor-02 | 22.8 | 46.1 | 3.66 |

We will query the UTC window from 05:45:00 up to (before) 06:00:00 on 2026-12-06. Both boundaries are fixed so the lab does not depend on execution time. Sample timestamps fall within the 30-day retention window at the time of authoring; if running this lab after the data expires, regenerate timestamps near the current time and update all query time ranges consistently.

## 4. Preparing InfluxDB 1.x

In InfluxDB 1.x, data is stored in a database and retention policy. Create database **metrics** and retention policy **thirty_days** with a 30-day duration:

~~~sql
CREATE DATABASE "metrics";

CREATE RETENTION POLICY "thirty_days"
ON "metrics"
DURATION 30d
REPLICATION 1
DEFAULT;
~~~

Check the policy:

~~~sql
SHOW RETENTION POLICIES ON "metrics";
~~~

Ensure `thirty_days` is marked default and has a 30-day duration. The example uses replication factor 1 for a single server; if running a cluster, set the replication factor according to your topology. If the policy already exists, inspect its settings before writing; do not create duplicate policy names.

### 4.1. Writing the Dataset

The write endpoint for InfluxDB 1.x is `/write`. Specify the database, retention policy, and precision in seconds:

~~~sh
curl --request POST \
  "http://localhost:8086/write?db=metrics&rp=thirty_days&precision=s" \
  --header "Content-Type: text/plain" \
  --data-binary @environment.lp
~~~

If authentication is enabled, provide credentials according to server configuration. Never place real passwords in documentation, shell history, or shared files.

An HTTP 204 response indicates the write request was accepted. Afterward, read back the data with InfluxQL:

~~~sql
SELECT "temperature", "humidity", "battery_v"
FROM "environment"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-06T05:45:00Z'
  AND time < '2026-12-06T06:00:00Z'
ORDER BY time ASC;
~~~

In InfluxDB 1.x, database and retention policy are selected via request parameters. The query itself can reference just the measurement because the request routes to database `metrics` and RP `thirty_days`.

### 4.2. Querying InfluxQL over HTTP

~~~sh
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=metrics" \
  --data-urlencode "rp=thirty_days" \
  --data-urlencode 'q=SELECT "temperature" FROM "environment" WHERE "site" = '\''plant-a'\'' AND time >= '\''2026-12-06T05:45:00Z'\'' AND time < '\''2026-12-06T06:00:00Z'\'''
~~~

`GET /query` accepts InfluxQL in the `q` parameter. Use `--data-urlencode` to encode spaces and quotes. When authentication is enabled, supply credentials per InfluxDB 1.x configuration.

### 4.3. Optional Flux on InfluxDB 1.8+

If the server is InfluxDB 1.8 or later with Flux enabled in HTTP configuration, you can query the same database/RP using Flux. In InfluxDB 1.x, the Flux bucket name combines database and retention policy as `database/retention-policy`:

~~~flux
from(bucket: "metrics/thirty_days")
    |> range(
        start: 2026-12-06T05:45:00Z,
        stop: 2026-12-06T06:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "plant-a"
    )
    |> group(columns: ["device"])
    |> mean()
~~~

Submit the query via `POST /api/v2/query` with `Content-Type: application/vnd.flux` and `Accept: application/csv`. When authentication is enabled, InfluxDB 1.8's Flux endpoint uses 1.x-compatible credentials. Flux on InfluxDB 1.8 is a read path; do not assume results can be written back to the server via Flux `to()`.

## 5. Preparing InfluxDB 2.x

In InfluxDB 2.x, database/RP is replaced by a bucket. Create an organization named **lab**, then create bucket **metrics-30d** with a 720-hour (30-day) retention:

~~~sh
influx bucket create \
  --name metrics-30d \
  --org lab \
  --retention 720h
~~~

Save the returned bucket ID. Create a token with read and write permissions for this bucket. Do not use a read-only token to send data.

### 5.1. Creating a DBRP Mapping for InfluxQL

To let the legacy InfluxQL query access the new bucket, create a mapping:

~~~sh
influx v1 dbrp create \
  --db metrics \
  --rp thirty_days \
  --bucket-id BUCKET_ID \
  --default
~~~

Replace `BUCKET_ID` with the actual ID. This mapping tells InfluxDB that the legacy pair `metrics/thirty_days` points to bucket `metrics-30d`. DBRP neither copies data nor creates buckets; the bucket must already exist.

Verify the mapping:

~~~sh
influx v1 dbrp list
~~~

Verify database, RP, bucket ID, and the default flag. If InfluxQL finds no data while Flux reads it successfully, the DBRP mapping is one of the first places to check.

### 5.2. Writing the Same Line Protocol File

The v2 endpoint is `/api/v2/write`:

~~~sh
curl --request POST \
  "http://localhost:8086/api/v2/write?org=lab&bucket=metrics-30d&precision=s" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @environment.lp
~~~

Replace `INFLUX_TOKEN` with a token holding write permission to the bucket. A `204` response confirms the data was written. Timestamp precision is `s` because timestamps in the file are Unix seconds; omitting precision causes the server to default to nanoseconds and produce wrong timestamps.

### 5.3. Querying with Flux

Flux is the native query language of InfluxDB 2.x. Create **query.flux**:

~~~flux
from(bucket: "metrics-30d")
    |> range(
        start: 2026-12-06T05:45:00Z,
        stop: 2026-12-06T06:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "plant-a"
    )
    |> group(columns: ["device"])
    |> aggregateWindow(
        every: 10m,
        fn: mean,
        createEmpty: false,
        offset: 0s,
        timeSrc: "_start"
    )
    |> sort(columns: ["_time"])
~~~

Run via CLI:

~~~sh
influx query --org lab --file query.flux
~~~

Or send via HTTP:

~~~sh
curl --request POST "http://localhost:8086/api/v2/query?org=lab" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --header "Content-Type: application/vnd.flux" \
  --header "Accept: application/csv" \
  --data-binary @query.flux
~~~

Reading the pipeline:

1. `from()` selects bucket `metrics-30d`.
2. `range()` restricts the time range. `start` is inclusive; `stop` is exclusive.
3. `filter()` keeps only measurement `environment`, field `temperature`, and tag `site=plant-a`.
4. `group()` groups rows by `device` so each sensor is aggregated independently.
5. `aggregateWindow()` computes `mean` within each 10-minute window.
6. `timeSrc="_start"` stamps result timestamps at the start of each window. Using the default `_stop` makes timestamp labels differ from InfluxQL and SQL even when mean values match.

Flux returns results in a table model. Measured values reside in `_value`, timestamps in `_time`, and `device` is a tag column. When comparing against InfluxQL or SQL, normalize column names and timestamps before concluding results differ.

### 5.4. Cross-Checking InfluxQL on the Same Bucket

InfluxDB 2.x also supports InfluxQL via its 1.x-compatible endpoint. Because the bucket is mapped as `metrics/thirty_days`, issue:

~~~sh
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --data-urlencode "db=metrics" \
  --data-urlencode "rp=thirty_days" \
  --data-urlencode 'q=SELECT MEAN("temperature") AS "avg_temperature" FROM "environment" WHERE "site" = '\''plant-a'\'' AND time >= '\''2026-12-06T05:45:00Z'\'' AND time < '\''2026-12-06T06:00:00Z'\'' GROUP BY time(10m), "device"'
~~~

The InfluxDB 2.x compatibility API supports read-only `SELECT` queries. Do not use this endpoint for `SELECT INTO` or 1.x-style database admin statements. To write pipeline outputs, use Flux `to()` or an appropriate task.

## 6. Preparing InfluxDB 3 Core

InfluxDB 3 Core stores data in databases; measurements appear as tables, and tags and fields become columns. Databases use implicit schema mode, meaning tables and columns are created from incoming line protocol writes.

Create database `metrics` with 30-day retention:

~~~sh
influxdb3 create database \
  --retention-period 30d \
  --token INFLUXDB3_ADMIN_TOKEN \
  metrics
~~~

In Core, the retention period is fixed at database creation time. Changing retention later requires creating a new database with the desired retention and migrating data. Always verify the 30-day period before creating the lab database.

### 6.1. Writing the Same Line Protocol File

InfluxDB 3 Core exposes the native write endpoint `/api/v3/write_lp`:

~~~sh
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=metrics&precision=second" \
  --header "Authorization: Bearer INFLUXDB3_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary @environment.lp
~~~

Here `precision=second` matches timestamps in the file. The v3 API supports auto-detecting precision, but this lab specifies it explicitly to avoid confusing seconds with nanoseconds. The token must hold write permissions on database `metrics`.

You can also write via CLI:

~~~sh
influxdb3 write \
  --database metrics \
  --token INFLUXDB3_TOKEN \
  --precision s \
  --file environment.lp
~~~

Read back the data to confirm the database contains table `environment` and all six points. Never assume a successful write automatically implies queries target the right database.

### 6.2. Querying with SQL

SQL is the native query language of InfluxDB 3 Core. In SQL, measurement `environment` is queried as table `environment`; tags `site` and `device` are columns, and field `temperature` is also a column.

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '10 minutes',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS window_start,
    device,
    AVG(temperature) AS avg_temperature
FROM environment
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-06T05:45:00Z'
  AND time < TIMESTAMP '2026-12-06T06:00:00Z'
GROUP BY 1, device
ORDER BY 1, device;
~~~

`DATE_BIN` buckets timestamps into 10-minute windows. The Unix epoch origin is specified explicitly to align windows identically to InfluxQL `time(10m)` and Flux `aggregateWindow` with offset `0`. Changing the origin shifts points into different buckets and alters aggregated values.

Run via CLI:

~~~sh
influxdb3 query \
  --database metrics \
  "SELECT DATE_BIN(INTERVAL '10 minutes', time, TIMESTAMP '1970-01-01T00:00:00Z') AS window_start, device, AVG(temperature) AS avg_temperature FROM environment WHERE site = 'plant-a' AND time >= TIMESTAMP '2026-12-06T05:45:00Z' AND time < TIMESTAMP '2026-12-06T06:00:00Z' GROUP BY 1, device ORDER BY 1, device"
~~~

Or call the HTTP API:

~~~sh
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer INFLUXDB3_TOKEN" \
  --header "Accept: text/csv" \
  --data-urlencode "db=metrics" \
  --data-urlencode "q=SELECT DATE_BIN(INTERVAL '10 minutes', time, TIMESTAMP '1970-01-01T00:00:00Z') AS window_start, device, AVG(temperature) AS avg_temperature FROM environment WHERE site = 'plant-a' AND time >= TIMESTAMP '2026-12-06T05:45:00Z' AND time < TIMESTAMP '2026-12-06T06:00:00Z' GROUP BY 1, device ORDER BY 1, device"
~~~

SQL returns columns `window_start`, `device`, and `avg_temperature`. If an application expects Flux's `_time` or `_value` column names, alias the SQL columns or transform them in the application layer; do not mistake output formatting differences for data differences.

### 6.3. Cross-Checking InfluxQL on InfluxDB 3 Core

InfluxDB 3 Core also supports InfluxQL, though with a different feature set than InfluxDB 1.x/2.x. Use the v3 endpoint:

~~~sh
curl --get "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer INFLUXDB3_TOKEN" \
  --header "Accept: text/csv" \
  --data-urlencode "db=metrics" \
  --data-urlencode 'q=SELECT MEAN(temperature) AS avg_temperature FROM environment WHERE site = '\''plant-a'\'' AND time >= '\''2026-12-06T05:45:00Z'\'' AND time < '\''2026-12-06T06:00:00Z'\'' GROUP BY time(10m), device'
~~~

InfluxQL on Core supports common time-series queries, though some metaqueries and clauses are absent. For example, `SLIMIT` and `SOFFSET` are not yet supported in InfluxDB 3 Core. Flux is unsupported; any Flux query from InfluxDB 2.x migrating to Core must be rewritten in SQL or InfluxQL.

## 7. Expected Results and How to Reconcile

With the same time range and dataset, 10-minute window aggregation must yield four results:

<text></text>

| Window Start UTC | Device | Mean Temperature |
|---|---|---:|
| 05:40:00 | sensor-01 | 21.6 |
| 05:40:00 | sensor-02 | 22.2 |
| 05:50:00 | sensor-01 | 22.1 |
| 05:50:00 | sensor-02 | 22.8 |

Calculation breakdown:

- Window 05:40–05:50 contains the first two points per device. `sensor-01`: (21.5 + 21.7) / 2 = 21.6. `sensor-02`: (22.0 + 22.4) / 2 = 22.2.
- Window 05:50–06:00 contains the third point per device. The average of a single point equals that point's value: 22.1 and 22.8.

Because the query range starts at 05:45 while aggregation windows align to Unix epoch, the first window label is 05:40. This is not a data point from before the query window; it is the start timestamp of the bucket containing the points at 05:46:40 and 05:48:40.

### 7.1. Why Synchronize Window Labeling?

| Language | Windowing Construct | Timestamp Label in This Lab |
|---|---|---|
| InfluxQL | `GROUP BY time(10m)` | Window start |
| Flux | `aggregateWindow(every: 10m, timeSrc: "_start")` | Window start |
| SQL | `DATE_BIN(INTERVAL '10 minutes', time, Unix epoch)` | Window start |

Flux `aggregateWindow` may default to `_stop` as the result timestamp source. Omitting `timeSrc="_start"` still produces accurate means, but labels timestamps at the window end. When comparing CSVs or plotting charts, this label offset is easily mistaken for data skew.

SQL `DATE_BIN` defaults to Unix epoch alignment if origin is omitted. This lab passes the origin explicitly so learners see the alignment rule clearly. InfluxQL `time()` also aligns windows to fixed duration boundaries rather than using the first point's timestamp as a per-query anchor.

### 7.2. Comparing Means Across the Entire Time Range

As an additional check, omit `GROUP BY time` and group solely by `device`. Full-range results:

| Device | Calculation | Mean Temperature |
|---|---|---:|
| sensor-01 | (21.5 + 21.7 + 22.1) / 3 | 21.7666667 |
| sensor-02 | (22.0 + 22.4 + 22.8) / 3 | 22.4 |

InfluxQL:

~~~sql
SELECT MEAN("temperature") AS "avg_temperature"
FROM "environment"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-06T05:45:00Z'
  AND time < '2026-12-06T06:00:00Z'
GROUP BY "device";
~~~

Flux:

~~~flux
from(bucket: "metrics-30d")
    |> range(
        start: 2026-12-06T05:45:00Z,
        stop: 2026-12-06T06:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "plant-a"
    )
    |> group(columns: ["device"])
    |> mean()
~~~

SQL:

~~~sql
SELECT device, AVG(temperature) AS avg_temperature
FROM environment
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-06T05:45:00Z'
  AND time < TIMESTAMP '2026-12-06T06:00:00Z'
GROUP BY device
ORDER BY device;
~~~

All three results must match within display rounding error. If they do not, re-verify time range, device grouping, `site` filter, field name, and written point counts before suspecting the `mean`/`avg` functions.

## 8. Using Telegraf in a Production Pipeline

In the lab, the line protocol file is posted directly with `curl` to isolate differences between query engines. In real systems, Telegraf collects metrics via input plugins, optionally transforms them through processors/aggregators, and writes via output plugins.

Select the output plugin matching the target:

| Target | Telegraf Output Plugin | Notes |
|---|---|---|
| InfluxDB 1.x | `outputs.influxdb` | Configure database and retention policy |
| InfluxDB 2.x | `outputs.influxdb_v2` | Configure organization, bucket, and token |
| InfluxDB 3 Core/Enterprise | `outputs.influxdb_v3` | Available from Telegraf 1.38.0; writes via native v3 API |

Example output for InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "lab"
  bucket = "metrics-30d"
~~~

Example output for InfluxDB 3 Core:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "metrics"
~~~

To send the same input to multiple targets during comparison phases, Telegraf can configure multiple output plugins. Monitor write status for each output independently and never assume both destinations received identical data simply because the agent process is running.

With Telegraf 1.38 and later, prefer `outputs.influxdb_v3` for new workloads targeting InfluxDB 3. Older Telegraf versions can use v1/v2 compatibility API outputs if legacy workloads must stay intact. Consult plugin docs to verify options for your exact agent version.

## 9. Troubleshooting Mismatched Results Across Languages

Do not change multiple components simultaneously. Verify in order:

1. **Confirm identical source data:** each branch must contain all six points. Run a raw query without aggregation filters first.
2. **Confirm schema:** measurement/table is `environment`; tags are `site` and `device`; field `temperature` is float.
3. **Confirm retention:** InfluxDB 1.x reads RP `thirty_days`; InfluxDB 2.x DBRP points to bucket `metrics-30d`; InfluxDB 3 Core queries database `metrics`.
4. **Confirm precision:** the file uses seconds and every API write declared matching precision.
5. **Confirm time range:** start `05:45:00Z` inclusive, stop `06:00:00Z` exclusive.
6. **Confirm grouping:** all three queries group by `device`.
7. **Confirm windowing:** all queries use 10 minutes, align to Unix epoch, and output window start labels.
8. **Confirm field:** only `temperature` is aggregated.
9. **Confirm missing data handling:** `createEmpty=false` in Flux prevents empty table/window generation; never backfill missing intervals with zeroes automatically.
10. **Confirm version support:** if a statement fails, verify feature support on the exact product before rewriting.

### Common Symptoms

| Symptom | Possible Cause | Resolution |
|---|---|---|
| InfluxQL on 2.x sees no data while Flux sees data | Missing or mispointed DBRP mapping | Run `influx v1 dbrp list`, match db/RP and bucket ID |
| Flux returns error on `/query` | Sent Flux to InfluxQL endpoint | Use `POST /api/v2/query` |
| InfluxDB 1.x rejects Flux | Older than 1.8 or Flux disabled | Check version and `flux-enabled` |
| InfluxDB 3 Core reports Flux unsupported | Core has no Flux query engine | Rewrite in SQL or InfluxQL |
| Flux timestamps shifted 10 minutes vs. InfluxQL | Flux `aggregateWindow` uses `_stop` label | Set `timeSrc="_start"` and check `offset` |
| SQL reports column `temperature` does not exist | Wrong measurement/field written or table not created | Inspect line protocol and table schema |
| Query values lower than expected | Query range misses points or `device`/`site` filter is too strict | Query raw rows, count per device, add filters incrementally |
| Timestamps shifted massively | Write precision mismatched timestamp units | Rewrite with `precision=s`, `second`, or the right unit |
| Long SQL query fails on Core | Exceeds Core default query time-range limit | Split query into smaller intervals and check product config |

## 10. Extension Challenges

Once all four mean values match, extend the lab with these steps:

### 10.1. Compare Humidity by Device

Replace `temperature` with `humidity` in filters and `SELECT`. Expected 10-minute averages:

| Window Start UTC | Device | Mean Humidity |
|---|---|---:|
| 05:40:00 | sensor-01 | 45.1 |
| 05:40:00 | sensor-02 | 46.1 |
| 05:50:00 | sensor-01 | 44.8 |
| 05:50:00 | sensor-02 | 46.1 |

### 10.2. Find Devices with Low Battery Voltage

Write a query returning only points where `battery_v` falls below 3.68 V. Keep the same time range and device filtering. Compare:

- InfluxQL: `WHERE battery_v < 3.68`.
- Flux: filter on `r._field == "battery_v"` and `r._value < 3.68`.
- SQL: `WHERE battery_v < 3.68`.

Remember that Flux normally represents fields/values via `_field` and `_value`, whereas InfluxDB 3 SQL represents fields as columns. Forgetting to filter `_field` in Flux can accidentally compare `temperature` or `humidity` `_value` against the voltage threshold.

### 10.3. Design an Alert

Define an alert condition: 10-minute window mean `temperature` exceeds 22.5 °C for a device. Specify:

- Time window and window alignment.
- Which device satisfies the condition.
- Evaluation frequency and handling when points are missing.
- Hysteresis threshold or hold duration to prevent flapping alerts.

Build the detection query first, then integrate it into an alerting system appropriate for the version. Never assume query languages provide identical built-in alerting mechanics across InfluxDB 1.x, 2.x, and 3 Core.

## 11. Lab Completion Checklist

### Preparation and Writing Data

- [ ] Created `environment.lp` with six lines.
- [ ] Verified timestamps in seconds and UTC timezone.
- [ ] Created database/RP, bucket/DBRP, or Core database per branch.
- [ ] Configured 30-day retention.
- [ ] Wrote data and read back all six points.
- [ ] Verified tags `site`/`device` and fields `temperature`/`humidity`/`battery_v`.

### Querying

- [ ] InfluxDB 1.x returns InfluxQL results.
- [ ] InfluxDB 2.x returns Flux results.
- [ ] InfluxDB 2.x InfluxQL compatibility routes accurately via DBRP.
- [ ] InfluxDB 3 Core returns SQL results.
- [ ] InfluxDB 3 Core InfluxQL compatibility returns matching results.
- [ ] Flux query uses `timeSrc="_start"` to align window labels.
- [ ] SQL `DATE_BIN` specifies Unix epoch origin.

### Reconciliation

- [ ] All four windowed mean values match the expected results table.
- [ ] Both full-range mean values match 21.7666667 and 22.4.
- [ ] No discrepancies from timestamp precision or time range.
- [ ] Documented the query language and endpoint for each branch.
- [ ] Documented any features unsupported on the target version.

## References

- [Query data with InfluxQL — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/query_language/) — InfluxQL syntax, SELECT, WHERE, and GROUP BY.
- [Query API — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/api/query/) — `/query` endpoint, `db`/`rp`/`q` parameters, and responses.
- [Write API — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/api/write/) — `/write` endpoint, line protocol, and precision.
- [Enable Flux — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/flux/installation/) — Flux availability from 1.8+ and enabling `flux-enabled`.
- [Query InfluxDB with Flux — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/flux/get-started/query-influxdb/) — `database/retention-policy` bucket naming convention and range/filter.
- [Query data with Flux — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — querying buckets and Flux transformations.
- [Query API — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/api/query/) — `POST /api/v2/query`, `org`/`orgID`, headers, and query body.
- [Quick start — InfluxDB OSS 2.x API](https://docs.influxdata.com/influxdb/v2/api/quick-start/) — writing line protocol via `/api/v2/write` and querying with Flux.
- [Query data with InfluxQL — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — DBRP mapping and InfluxQL compatibility API limitations.
- [Write data — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/api/write-data/) — v3 endpoint, line protocol, and timestamp precision.
- [Create a database — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/admin/databases/create/) — creating databases, retention periods, and schema modes.
- [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL, InfluxQL, lack of Flux support, and time range limits.
- [Basic SQL query — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — SELECT, FROM, WHERE, and time boundaries.
- [SQL time and date functions — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `DATE_BIN` and time-window alignment.
- [InfluxQL date and time functions — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/date-time/) — `now()` and `GROUP BY time()`.
- [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — output plugins for InfluxDB 1.x, 2.x, and 3.x.
- [Telegraf InfluxDB 3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — configuring `outputs.influxdb_v3` and Telegraf 1.38+ requirement.

> This lab uses fixed timestamps and a small dataset to compare query semantics. In production, enforce bounded time ranges, audit access permissions, keep secrets in a secret store, and verify feature limits for your exact product/version.
