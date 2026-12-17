# InfluxDB 1.x: Databases, Retention Policies, and InfluxQL

> **Version scope:** This lesson uses the model and syntax of **InfluxDB OSS 1.x**, with examples compatible with InfluxDB 1.8.x, the 1.x-era `influx` CLI, and the `/query` and `/write` HTTP APIs on the default port `8086`. InfluxDB 2.x organizes data with *buckets* and uses different APIs and authentication; InfluxDB 3.x has its own architecture and query capabilities. Do not apply 2.x commands for creating `organization`, `bucket`, or Flux queries directly to this 1.x lab.

## 1. Objectives and practical scenario

A monitoring system has hundreds of servers reporting CPU utilization every 10 seconds; a sensor network sends temperatures every minute; software also emits operational events with occurrence timestamps. This data is queried along the time axis: "What was the CPU usage of host `edge-01` over the past 30 minutes?", "What is the peak temperature per device?", "How long should detailed samples be kept, and how long should aggregated data be kept?".

After this lesson, you will be able to:

1. Explain the relationship **database → retention policy (RP) → measurement → point** in InfluxDB 1.x, as well as the roles of **tag, field, and timestamp**.
2. Create a database, a default RP, and a non-default RP; understand where data is written/read and when it expires.
3. Write data using line protocol; query using **InfluxQL** with `SELECT`, `WHERE`, `GROUP BY time()`, aggregate functions, and `SHOW` commands.
4. Build a pipeline to retain short-term raw data and long-term aggregated data using a **continuous query (CQ)**; know how to troubleshoot common errors.

### 1.1. Structure to remember

```mermaid
flowchart TD
    A["InfluxDB OSS 1.x"] --> B["Database: sensor_lab"]
    B --> C["Default RP: raw_7d"]
    B --> D["RP: hourly_180d"]
    B --> E["RP: autogen (if created)"]
    C --> F["Measurement: cpu / sensor"]
    D --> G["Measurement: cpu_hourly"]
    F --> H["Point = measurement + tags + fields + timestamp"]
    G --> I["Hourly aggregated values"]
```

A **Database** is a logical container holding time-series data, users, RPs, and continuous queries. A **Retention policy** belongs to a database and defines how long data is kept and how data is partitioned into **shard groups**. A database can have multiple RPs, but only **one RP is the default** at any given time. A **Measurement** is similar to a metric category name, such as `cpu` or `temperature`; measurements with the same name in two different RPs are two separate data sets.

Therefore, saying "the `cpu` data of `sensor_lab`" is still missing the RP if the database has multiple retention policies. The fully qualified reference syntax in queries is `"database"."retention_policy"."measurement"`.

## 2. How is time-series data represented?

Consider a **line protocol** line used to write one measurement point:

```text
cpu,host=edge-01,region=hcm usage_user=18.5,usage_idle=81.5,online=true 1700000000000000000
```

| Component | Value in example | Meaning |
|---|---|---|
| Measurement | `cpu` | Type of metric to store |
| Tag set | `host=edge-01`, `region=hcm` | String attributes used to select/group series, indexed in InfluxDB 1.x |
| Field set | `usage_user=18.5`, `usage_idle=81.5`, `online=true` | Measured values or state; field values have float, integer, boolean, or string types |
| Timestamp | `1700000000000000000` | UTC timestamp in Unix nanoseconds unless another precision is specified |

In line protocol there is **a single space** between measurement/tags and fields; if a timestamp is present, add one space before the timestamp. Commas separate tags or fields; equals signs bind keys to values. The line above is a **structural illustration example** using a historical timestamp; **do not use it to test the seven-day RP** in the lab section below because that point has already expired.

Important field types:

```text
sensor,device=thermo-01 temperature_c=28.4,count=12i,alarm=false,unit="celsius"
```

- `28.4` is a **float**; `12i` is a **64-bit integer** due to the `i` suffix; `false` is a boolean; `"celsius"` is a double-quoted string.
- Tag values are **always strings**, even when they look numeric; you do not compute averages over a tag. Values that require calculation, such as `temperature_c` or `usage_user`, must be **fields**.
- When the timestamp is omitted from a write line, InfluxDB assigns the receipt time using the server clock. When supplying a timestamp, `/write` defaults to **nanoseconds**; for seconds or milliseconds you must pass `precision=s` or `precision=ms` respectively.
- Within the same measurement and shard, a field key must keep a consistent type; attempting to write a float and then an integer to the same field can trigger a `field type conflict`.

**Series and cardinality:** From a lookup/indexing perspective, a combination of measurement and tag set forms a time-series key; InfluxDB 1.x glossary documentation also describes separate field series within that combination. More distinct tag values create more series to manage. Use tags for frequent filtering dimensions with bounded value sets such as `host`, `region`, `site`; avoid using request IDs, transaction UUIDs, string timestamps, or continuously changing log payloads as tags. Put high-uniqueness data into fields or an appropriate event/log store.

**Duplicate points:** With the same measurement, same tag set, and same timestamp, writing another point merges the fields; if a field key is written again, the new value overwrites the old one. During ingestion, you must therefore standardize timestamp generation and tag keys to avoid unintentional overwrites.

**For operational events**, you can use a dedicated measurement such as `deployment`, keeping `service` and `environment` as tags while placing the release identifier and event details in fields:

```text
deployment,service=checkout,environment=prod succeeded=true,release="v1.4.2"
```

Do not create a unique tag per event unless you have accounted for cardinality impact. When you need to count successful deployments over a time range, you can use `COUNT("succeeded")` with a field filter `"succeeded" = true` and `GROUP BY time(1h), "service"`. This remains InfluxQL over fields/tags/timestamps; storing detailed logs or running free-text searches may require a different datastore.

## 3. Databases and retention policies in InfluxDB 1.x

### 3.1. Databases, default RP, and `autogen`

Under common InfluxDB OSS 1.x configurations, `CREATE DATABASE` creates the database along with an `autogen` RP with **infinite** retention and sets it as the default. Auto-creation of the RP can be disabled in the server configuration; therefore always check with `SHOW RETENTION POLICIES` instead of assuming. In `SHOW` output, an infinite `autogen` typically displays `duration = 0s`; `0s` in this context represents **never expire**, not immediate deletion.

When a default RP exists, writes that omit an RP go into that default RP; queries such as `FROM "cpu"` also read `cpu` from the default RP. **Changing the default RP does not automatically move previously written data**: points in `autogen` remain in `autogen` until deleted, migrated, or expired under their own policy.

### 3.2. Retention policy attributes

| Attribute | Role | Notes in InfluxDB OSS 1.x |
|---|---|---|
| `DURATION` | How long data is retained based on point timestamps | Minimum 1 hour; `INF` means infinite; `7d`, `30d`, `26w` are common durations |
| `REPLICATION` | Desired number of data replicas | Single-node OSS has no cluster replication; use `REPLICATION 1` in examples, do not treat it as HA |
| `SHARD DURATION` | Time span grouped into each shard group | Can be left to the system default; shard groups affect the granularity of old-data deletion |
| `DEFAULT` | Sets this RP as the database's default RP | Only one RP is default; affects future writes/reads that omit an RP |

InfluxDB 1.x stores data in **shard groups** spanning fixed time intervals. RP expiration checks run periodically and drop **entire eligible shard groups**, rather than deleting individual points at the exact second of expiration. By default the retention enforcement check usually runs every **30 minutes** (configurable); a point that just passed its duration can remain visible temporarily until its containing shard group is dropped.

Under typical automatic shard group selection, RPs shorter than 2 days use a 1-hour shard group; around 2 days to 6 months use 1 day; longer durations use 7 days. Do not shrink `SHARD DURATION` indiscriminately because too many shards also add operational overhead. For standard operational workloads, start with the default values.

### 3.3. Administrative command patterns

In **InfluxQL**, double quotes wrap **identifiers** (database, RP, measurement, field, tag names); single quotes wrap **string values in query predicates**. The commands below will be practiced in Section 4:

```sql
CREATE DATABASE "sensor_lab";
SHOW DATABASES;

CREATE RETENTION POLICY "raw_7d"
  ON "sensor_lab" DURATION 7d REPLICATION 1 DEFAULT;

CREATE RETENTION POLICY "hourly_180d"
  ON "sensor_lab" DURATION 180d REPLICATION 1;

SHOW RETENTION POLICIES ON "sensor_lab";

-- Standalone admin example; run only if intentionally changing duration:
ALTER RETENTION POLICY "raw_7d" ON "sensor_lab" DURATION 14d;

-- Example switching default RP:
ALTER RETENTION POLICY "raw_7d" ON "sensor_lab" DEFAULT;
```

Note: The `--` syntax above is used to illustrate meaning when **reading** the block; to run interactively, enter each InfluxQL statement individually and do not paste comment lines into the CLI if your client does not support them. If you run the `DURATION 14d` alteration, the lab RP will no longer match its `raw_7d` name in terms of duration; **skip the two `ALTER` commands in the main lab walkthrough**. `DROP RETENTION POLICY` deletes the data in that RP, so only run it when you deliberately accept data loss.

## 4. Lab: creating a database, writing, and reading data

**Prerequisites:** InfluxDB OSS 1.8.x is running on the lab machine at `http://localhost:8086`, with the 1.x `influx` CLI and `curl` available; examples assume the lab server does not yet have a `sensor_lab` database. In authenticated environments, supply appropriate credentials to the CLI/API. The examples below use unauthenticated HTTP **for local development only**.

### 4.1. Create a database and two RPs

Open an OS shell:

```bash
influx -precision rfc3339
```

Then enter at the **InfluxDB CLI** `>` prompt:

```sql
CREATE DATABASE "sensor_lab"
USE "sensor_lab"
SHOW RETENTION POLICIES ON "sensor_lab"

CREATE RETENTION POLICY "raw_7d" ON "sensor_lab" DURATION 7d REPLICATION 1 DEFAULT

CREATE RETENTION POLICY "hourly_180d" ON "sensor_lab" DURATION 180d REPLICATION 1

SHOW RETENTION POLICIES ON "sensor_lab"
```

Expected output: `raw_7d` has a 7-day `duration` and `default` column set to `true`; `hourly_180d` has a 180-day duration and `default` set to `false`. `autogen` may still exist, but once `raw_7d` is set as default, `autogen` is no longer the default target.

### 4.2. Write recent data via CLI

Still in the CLI with `USE "sensor_lab"`, enter the following lines. Intentionally **omit timestamps** so the server records the current time: when querying within the next hour, the data stays inside the seven-day RP.

```sql
INSERT cpu,host=edge-01,region=hcm usage_user=18.5,usage_idle=81.5,online=true
INSERT cpu,host=edge-01,region=hcm usage_user=28.0,usage_idle=72.0,online=true
INSERT cpu,host=edge-02,region=hcm usage_user=55.0,usage_idle=45.0,online=false
INSERT sensor,device=thermo-01,site=lab-a temperature_c=28.4,battery_pct=85.0
INSERT sensor,device=thermo-02,site=lab-a temperature_c=30.2,battery_pct=74.0
```

Because `raw_7d` is currently the default, these points are written to `sensor_lab.raw_7d`. To test independently of the default configuration, run from the **OS shell**:

```bash
curl -i -XPOST 'http://localhost:8086/write?db=sensor_lab&rp=raw_7d' \
  --data-binary 'cpu,host=edge-03,region=hcm usage_user=39.5,usage_idle=60.5,online=true'
```

A successful response for the v1 `/write` API is typically HTTP **204 No Content** (no JSON payload returned). In the request above, `db` selects the database and `rp` selects the RP; omitting `rp` uses the default RP. `/write` requires the database to already exist. On this API, if timestamps are passed as integer **seconds**, you must append `&precision=s` to the URL; without a `precision` parameter, timestamps default to nanoseconds.

### 4.3. Read data and explore schema

Return to the InfluxDB CLI:

The multi-line queries below are wrapped for readability. When entering them in the 1.x interactive CLI, join lines belonging to **the same statement** onto a single line before pressing Enter; each `SHOW` command can be run separately.

```sql
SHOW MEASUREMENTS
SHOW FIELD KEYS FROM "cpu"
SHOW TAG KEYS FROM "cpu"
SHOW TAG VALUES FROM "cpu" WITH KEY = "host"

SELECT "usage_user", "usage_idle"
  FROM "cpu"
  WHERE "host" = 'edge-01' AND time >= now() - 1h
  ORDER BY time DESC
  LIMIT 10
```

The `edge-01` rows just written will appear with RFC3339 timestamps thanks to the CLI `-precision rfc3339` flag. `SHOW FIELD KEYS` lists field keys, while `SHOW TAG KEYS` lists tag dimensions; this is how you self-verify the data model before writing queries.

You can reference the full database/RP even if the active default database has changed:

```sql
SELECT "usage_user"
  FROM "sensor_lab"."raw_7d"."cpu"
  WHERE time >= now() - 1h
  ORDER BY time DESC LIMIT 10

SELECT * FROM "sensor_lab"."hourly_180d"."cpu_hourly"
  WHERE time >= now() - 1d
```

The second command **has no data yet** because the aggregated measurement `cpu_hourly` is not created until Section 6. An empty result in this case is expected, not a query error.

If querying via the v1 HTTP API instead of the CLI, use **`/query`**, not Flux or SQL endpoints:

```bash
curl -G 'http://localhost:8086/query' \
  --data-urlencode 'db=sensor_lab' \
  --data-urlencode 'q=SELECT "usage_user" FROM "raw_7d"."cpu" WHERE time >= now() - 1h LIMIT 5'
```

The API returns JSON with fields such as `results`, `series`, `columns`, and `values`. Administrative queries via `/query` also use the `q` parameter, such as `SHOW DATABASES`.

## 5. InfluxQL: questions you can answer

**InfluxQL** is an SQL-like query language designed for InfluxDB 1.x, but it is not full relational SQL. It focuses on measurements, series selection by tags, time filtering, and field aggregations. InfluxQL does not have standard SQL `JOIN` across measurements; when you need to correlate cross-table events, you must reconsider the write data model or handle it externally.

### 5.1. Filtering by time, tags, and fields

```sql
-- Tag: string values are enclosed in single quotes.
SELECT "usage_user", "online" FROM "cpu"
  WHERE "region" = 'hcm' AND time >= now() - 30m

-- Tags can be filtered using regular expressions.
SELECT "usage_user" FROM "cpu"
  WHERE "host" =~ /^edge-0[12]$/ AND time >= now() - 1h

-- Numeric fields support value comparisons.
SELECT "usage_user" FROM "cpu"
  WHERE "usage_user" >= 25 AND time >= now() - 1h
```

Remember: string/tag predicates use `'hcm'`, not `"hcm"`; double quotes are reserved for *identifiers*. Tags are indexed, so filtering by tags helps queries with many series, whereas field predicates typically require scanning data across the selected series. Always bound queries with a **reasonable time range** for dashboards, alerts, and exploratory queries.

### 5.2. Aggregating over fields

```sql
SELECT MEAN("usage_user") AS "avg_user",
       MAX("usage_user") AS "peak_user",
       COUNT("usage_user") AS "samples"
  FROM "cpu"
  WHERE time >= now() - 1h

SELECT LAST("temperature_c") AS "latest_temp"
  FROM "sensor"
  WHERE time >= now() - 1h
  GROUP BY "device"
```

`MEAN`, `MAX`, `MIN`, `SUM`, `COUNT`, `LAST`, and `PERCENTILE` are commonly used functions. Numeric aggregation inputs are **fields**, not tags. `COUNT` counts non-null field values in the data range, not implicitly the number of hosts or measurements.

### 5.3. Grouping by time intervals

```sql
SELECT MEAN("usage_user") AS "avg_user"
  FROM "cpu"
  WHERE time >= now() - 1h
  GROUP BY time(5m), "host"
  fill(none)

SELECT MAX("temperature_c") AS "max_temp"
  FROM "sensor"
  WHERE time >= now() - 6h
  GROUP BY time(10m), "device"
  fill(null)
```

`GROUP BY time(5m)` divides time into 5-minute windows aligned to InfluxDB's fixed time boundaries, **not starting precisely at `now() - 1h`**. The timestamp of an aggregated row is normally the **window start**, so it can be earlier than the `WHERE` lower bound even though all points used fall inside the filtered range.

`fill(none)` skips empty windows; `fill(null)` returns empty windows with a null value (default behavior). `fill(previous)` carries forward the value from the preceding populated window within the query range, but does not look outside the range. Avoid blindly using `fill(0)` for CPU percentages or temperatures: "no data" is different from "value is 0".

When analyzing metrics per host, `GROUP BY "host"` keeps separate series instead of mixing data across all machines. You cannot `GROUP BY` a **field** in the same way; if you need to group by a stable attribute, design it as a tag at ingestion time.

### 5.4. Commands to inspect schema and series growth

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "sensor_lab"
SHOW MEASUREMENTS ON "sensor_lab"
SHOW SERIES ON "sensor_lab" FROM "cpu" LIMIT 10
SHOW SERIES CARDINALITY ON "sensor_lab"
SHOW SHARDS
```

`SHOW SERIES CARDINALITY` provides an estimated series count (with an `EXACT` variant if an exact count is needed, at higher resource cost). Rapid cardinality growth usually stems from tags holding high-uniqueness values like `request_id`, `session_id`, or `url` with dynamic parameters. `SHOW SHARDS` lets you inspect shard groups to trace data expiration; avoid running `DROP SHARD` in the lab because it permanently destroys physical data.

## 6. Combining retention policies and continuous queries to downsample

Keeping every raw CPU point forever consumes disk space and forces long-range queries to read large numbers of points. A common design pattern is:

| Data tier | Storage location | Resolution | Retention duration | Purpose |
|---|---|---|---|---|
| Raw | `sensor_lab.raw_7d.cpu` | Every sample written by the agent, e.g., 10 seconds | 7 days | Investigating recent incidents |
| Aggregated | `sensor_lab.hourly_180d.cpu_hourly` | 1-hour average per host | 180 days | Trends, capacity planning, reporting |

An RP **only handles time-based retention and deletion**; it does not automatically generate aggregated data. In InfluxDB 1.x, a **CQ** is a scheduled InfluxQL query that periodically reads a source measurement, computes aggregations, and writes them to a destination measurement.

### 6.1. Create a CQ: enriching long-term data

After creating both RPs in Section 4, run in the CLI:

```sql
CREATE CONTINUOUS QUERY "cq_cpu_hourly" ON "sensor_lab"
RESAMPLE EVERY 10m FOR 2h
BEGIN
  SELECT MEAN("usage_user") AS "avg_usage_user"
  INTO "hourly_180d"."cpu_hourly"
  FROM "raw_7d"."cpu"
  GROUP BY time(1h), "host", "region"
END

SHOW CONTINUOUS QUERIES
```

Explanation:

- `FROM "raw_7d"."cpu"` explicitly specifies the source measurement without depending on the default RP; `INTO "hourly_180d"."cpu_hourly"` specifies the target RP and measurement.
- `GROUP BY time(1h), "host", "region"` computes separately per hour and per combination of the two tags; without grouping by tags, destination data can lose host context. You can use `GROUP BY time(1h), *` to preserve all tags when appropriate.
- `RESAMPLE EVERY 10m FOR 2h` re-runs every 10 minutes over a 2-hour lookback window, updating open or late-arriving windows within that range. The current hour's result can remain **provisional** and change as more samples arrive.
- A CQ **does not automatically run backward over all history**: older points outside the lookback window are not backfilled automatically. When you need to change a CQ configuration, you normally drop and recreate the CQ (paying attention to the schedule).

**Verification:** Do not expect `cpu_hourly` points immediately after running `CREATE CONTINUOUS QUERY`. CQs execute on a schedule; inspect `SHOW CONTINUOUS QUERIES` and query the destination measurement after a scheduled run:

```sql
SELECT "avg_usage_user"
  FROM "hourly_180d"."cpu_hourly"
  WHERE time >= now() - 1d
  ORDER BY time DESC
  LIMIT 20
```

### 6.2. Manual backfill of existing data

When raw data already exists in `raw_7d` before the CQ was created, you can run `SELECT ... INTO` over **a bounded time range** to populate initial aggregated data:

```sql
SELECT MEAN("usage_user") AS "avg_usage_user"
  INTO "hourly_180d"."cpu_hourly"
  FROM "raw_7d"."cpu"
  WHERE time >= now() - 2h AND time < now()
  GROUP BY time(1h), "host", "region"
```

In the lab, this lets you see aggregated results **immediately** after writing CPU points, without waiting for the CQ schedule. The target data belongs to the `hourly_180d` RP, so it can only be read by specifying this RP explicitly (unless you intentionally switch the default). For large datasets, split backfills into small time chunks; ensure the backfill range is still within the source RP's retention. When the same series/timestamp is written again by the CQ, the new result field can update the previous field.

### 6.3. Practical collection with Telegraf

Telegraf provides the **`outputs.influxdb`** output plugin for InfluxDB v1.x. A minimal `telegraf.conf` snippet to collect CPU metrics from the host running the agent (using an appropriate Telegraf version) is:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "sensor_lab"
  retention_policy = "raw_7d"
```

Telegraf collects metrics, attaches tags such as `host`, and writes to the `cpu` measurement in `raw_7d` as configured. When InfluxDB has authentication enabled or the agent runs on another host, you must configure the URL, TLS, and an account with write permissions. Specifying both database and RP **explicitly** in the output avoids surprises if an operator changes the default RP. This is the v1.x plugin; `outputs.influxdb_v2` belongs to the v2.x interface and is not a drop-in swap.

**Warning:** InfluxQL and CQs generate and query metrics, **not a complete notification system**. With InfluxDB 1.x, you can use Kapacitor, Chronograf, or Grafana with an appropriate notification mechanism to periodically check query results—for example monitoring 5-minute `MEAN("usage_user")` per `host` and applying thresholds. Clearly separate *metric queries* from *alerting rules, notification channels, and missing-data handling*.

## 7. Common errors and how to check them

| Symptom | Common cause | How to check or fix |
|---|---|---|
| `SELECT * FROM "cpu"` misses newly written points | Writing and reading in different RPs; default RP changed | `SHOW RETENTION POLICIES`; read `FROM "raw_7d"."cpu"` or `FROM "autogen"."cpu"` explicitly |
| HTTP `/write` returns an error or no data appears | Wrong `db`/`rp`, missing write permissions, invalid line protocol | Inspect HTTP status/body; verify database/RP exists; test with a single simple line |
| Timestamps off by many years | Sending Unix seconds while server expects nanoseconds, or clock drift | On v1 API pass `precision=s`/`ms` accordingly; synchronize NTP |
| `WHERE "host" = "edge-01"` returns empty | Tag value wrapped in double quotes instead of single quotes | Use `WHERE "host" = 'edge-01'` |
| `MEAN("host")` fails | `host` is a string tag, not a numeric field | Select `MEAN("usage_user")`, group with `GROUP BY "host"` |
| `field type conflict` | Writing two data types to the same field in the same shard | Standardize types at the producer, e.g., consistently float for `temperature_c` |
| Points remain visible after `DURATION` expires | Periodic enforcement and shard-group-level deletion | Inspect `SHOW SHARDS` and RP settings; do not assume second-accurate TTL |
| CQ exists but target measurement stays empty | Scheduled run has not fired yet, no source points in window, or wrong target/RP | `SHOW CONTINUOUS QUERIES`; query the source; test manual backfill with `SELECT ... INTO` |
| Aggregated points lose host breakdown | `INTO`/CQ omitted tags to preserve in `GROUP BY` | Use `GROUP BY time(...), "host"` or `GROUP BY time(...), *` |
| Memory and schema query usage spike unexpectedly | Tags contain too many unique values → high cardinality | `SHOW SERIES CARDINALITY`; remove request IDs/UUIDs from tags |
| No data returned from `GROUP BY time()` | `WHERE` range has no points; `fill(none)` used, or points have future timestamps | Check `SELECT *` with explicit UTC bounds, verify time bounds |

A brief operational checklist: monitor disk usage and size per RP, ingest rate, write/field-type errors, CQ lag, series cardinality, NTP clocks, backups, and restore capability. An RP **does not replace backups**. When investigating historical incidents, keep in mind that once a short-term RP deletes raw data, a CQ cannot reconstruct lost granularity.

## 8. Reinforcement exercises

### Exercise 1 — Identify where data is stored

Database `sensor_lab` has RPs `autogen` and `raw_7d`; `raw_7d` is the default. You write `INSERT cpu,host=x usage_user=20.0` without specifying an RP. Afterward, you switch the default RP to `autogen`. Did the point you just wrote move? How must you write `FROM` to read that point again?

**Answer:** The point remains in `raw_7d`; use `FROM "raw_7d"."cpu"` (or the three-part `"sensor_lab"."raw_7d"."cpu"`). Only operations after changing the default automatically route unqualified writes/reads to the new default.

### Exercise 2 — Average CPU per host over 15 minutes

Write an InfluxQL query to get the average `usage_user` per host, grouped into 5-minute windows, strictly on RP `raw_7d` over the last 15 minutes, skipping windows with no samples.

**Suggested solution:**

```sql
SELECT MEAN("usage_user") AS "avg_user"
  FROM "raw_7d"."cpu"
  WHERE time >= now() - 15m
  GROUP BY time(5m), "host"
  fill(none)
```

### Exercise 3 — Retain raw metrics for 30 days

Write the command to create RP `raw_30d` in `sensor_lab`, keeping it **not** as the default. Predict the `SHOW RETENTION POLICIES` output and explain why old data does not automatically flow into the new RP.

**Suggested solution:**

```sql
CREATE RETENTION POLICY "raw_30d"
  ON "sensor_lab" DURATION 30d REPLICATION 1
```

RP `raw_30d` exists with `default=false`; data in other RPs does not migrate automatically. Moving data into the new RP requires an intentional migration method such as `SELECT ... INTO`, being careful to preserve tags via `GROUP BY *` and splitting into time chunks.

### Exercise 4 — Spot an unsound design requirement

A team proposes writing `request_id` of every HTTP request as a tag on measurement `api_latency` and expects to keep billions of requests in one RP. What is concerning? If they want to inspect latency distribution by endpoint, which fields should be prioritized as tags vs. fields?

**Suggestion:** `request_id` is nearly always unique and causes series explosion. Consider bounded-cardinality tags such as `service`, `method`, `route_template` (for example `/orders/:id`, not the raw URL with actual IDs); store `duration_ms`, `status_code`, or request details as fields or in a log store depending on query needs. Keep the cardinality of `route_template` bounded as well; never make arbitrary user-supplied paths a tag.

## 9. Key takeaways and references

- In **InfluxDB 1.x**, a `database` holds multiple `retention policies`; the default RP determines where unqualified operations write and read. `autogen` normally has infinite retention, though you should always check the actual configuration.
- `measurement` describes the metric type; `tag` provides indexed filtering/grouping; `field` holds the values; `timestamp` determines the time axis and survival against retention.
- **InfluxQL** handles time-series queries and database/RP administration. Use `WHERE time`, `GROUP BY time()`, and `GROUP BY tag` appropriately.
- **RPs delete old data; CQs produce aggregated data**: those are two distinct responsibilities. Specify source/target RPs and plan backfills when setting up downsampling.

Official sources for details and checking differences across 1.x releases:

1. [InfluxDB 1 OSS — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/) — databases, RPs, measurements, tags, fields, points, and series.
2. [InfluxDB 1 OSS — Manage your database](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — `CREATE/ALTER RETENTION POLICY`, duration, replication, and shard groups.
3. [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) and [Write data](https://docs.influxdata.com/influxdb/v1/guides/write_data/) — data syntax and HTTP `/write`.
4. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) and [Explore your schema](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/) — `SELECT`, `GROUP BY`, `fill`, and `SHOW`.
5. [InfluxDB 1 OSS — Continuous queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/) and [Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/) — CQs, `INTO`, resampling, and backfill.
6. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — distinguishing `outputs.influxdb` for InfluxDB v1.x from later-generation output plugins.
