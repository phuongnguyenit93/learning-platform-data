# Last Value Cache for Latest-Value Queries

> **Chapter:** InfluxDB 3 Engine. **Scope:** Using Last Value Cache (LVC) in InfluxDB 3 Core and Enterprise to quickly read the latest value or the latest N values of fields per key combination. This lesson focuses on choosing key columns/value columns, configuring count and TTL, querying with SQL, inspecting caches, memory cost, warm-up/restart behavior, and multi-node Enterprise differences. LVC is an in-memory cache attached to a table; authoritative data remains in the InfluxDB table.

## 1. Problem Statement: Reading the Latest State of Thousands of Devices

An IoT system may write data every few seconds for thousands of sensors. An overview dashboard rarely needs full history; it only needs the latest temperature, humidity, and timestamp for each room. Another operations view may need the last 5 measurements to render a short-term trend.

If every dashboard refresh queries the historical table, filters by tags, and sorts timestamps descending to grab the latest row, the database repeats expensive searches over time-series data. As series counts grow and dashboards refresh continuously, that cost climbs quickly.

**Last Value Cache (LVC)** pre-retains the latest N values of selected columns for each key combination. When an application needs the latest state, it reads the cache using the SQL `last_cache()` function rather than scanning the historical table on every request.

Example table `home` with:

- Tags: `room`, `wall`.
- Fields: `temp`, `hum`, `co`.

If `room,wall` are chosen as key columns and `temp,hum,co` as value columns, the cache can hold one latest row per `room`/`wall` pair. With `count = 4`, the cache keeps up to four latest values for each pair.

### Learning Objectives

After this lesson, you will be able to:

- Explain which query patterns LVC solves and its limitations.
- Choose appropriate key columns to distinguish each series/device.
- Choose cached fields, `count`, and `TTL`.
- Create an LVC via CLI or HTTP API in InfluxDB 3.
- Query the cache using `last_cache()` in SQL and filter by tags.
- Inspect configuration via `system.last_caches` or CLI.
- Estimate row counts and memory footprint from cardinality.
- Handle cache warm-up, restarts, NULLs, and multi-node clusters.

## 2. What Is LVC and What Is It Not?

### 2.1. What Does LVC Store?

LVC is an in-memory cache bound to a specific table. When creating a cache, you specify:

| Component | Meaning | Example |
|---|---|---|
| Table | Source table of the cache | `home` |
| Key columns | Columns distinguishing each data group | `room`, `wall` |
| Value columns | Value columns to retain | `temp`, `hum`, `co` |
| Count | Number of latest values retained per key combination | `1`, `5` |
| TTL | Time-to-live for entries in the cache | `30mins`, `4h` |
| Cache name | Identifier used for querying/administration | `homeLastCache` |

LVC stores values per key-column combination. `time` also participates in identifying a cache row; thus samples at different timestamps for the same tag combination can be kept as the latest values.

### 2.2. One Cache or Multiple Caches on a Table?

A single table can have multiple LVCs. For instance, table `home` might have:

- `homeLatest`: `count = 1`, for a current-status display.
- `homeRecent`: `count = 5`, for a short-trend chart.

Two caches can choose different sets of value columns, key columns, `count`, and `TTL`. There is no need to inflate one cache's `count` for every workload if screens have different needs; however, each additional cache also consumes memory.

### 2.3. LVC Does Not Replace the Historical Table

LVC is neither durable storage nor a replacement for databases/tables:

- The source table holds time-series data per retention and storage policies.
- LVC holds a small in-memory window of the latest values.
- Queries through LVC only see cached columns and value counts.
- Deleting an LVC does not delete points in the source table.
- For long-term historical analysis, aggregations, or arbitrary range queries, query the source table in SQL.

Nor is LVC an automatic cache applied to arbitrary `SELECT` statements. Applications must explicitly call `last_cache()` in `FROM` to read the cache.

## 3. Choosing Key Columns and Value Columns

### 3.1. Key Columns Identify Each Data Group

Key columns are typically tags used to distinguish devices, locations, or entities:

| Table | Suggested key columns | Suggested value columns |
|---|---|---|
| `home` | `room`, `wall` | `temp`, `hum`, `co` |
| `machine_metrics` | `plant`, `machine_id` | `rpm`, `vibration`, `load_pct` |
| `vehicle_gps` | `vehicle_id` | `latitude`, `longitude`, `speed` |
| `service_metrics` | `service`, `instance` | `request_count`, `error_count`, `latency_ms` |

Include enough columns so one key combination represents one logical series. If a table holds multiple devices yet the key only includes `site`, devices within the same site are collapsed together; the cache will no longer keep a separate state per device.

For example, `machine_metrics` has tags `plant`, `machine_id`, and `sensor_id`. If each machine has multiple vibration sensors, key `plant,machine_id` is insufficient; add `sensor_id` if the view needs the latest state per individual sensor.

### 3.2. Allowed Data Types for Keys

InfluxDB 3 documentation notes that key columns are typically tags, though not strictly required to be tags. Supported types include:

- String.
- Integer.
- Unsigned integer.
- Boolean.

Timestamps do not need to be added to `--key-columns`; the timestamp automatically participates in identifying cache rows alongside key columns.

### 3.3. Do Not Include High-Cardinality Tags in Keys Unnecessarily

LVC cardinality is the number of unique value combinations across key columns. If:

- `site` has 10 values.
- `device` has 2,000 values.
- `sensor_id` has 5 sensors per device.

then combinations can reach:

\[
10 \times 2{,}000 \times 5 = 100{,}000
\]

With `count = 5`, the cache may need to store roughly:

\[
100{,}000 \times 5 = 500{,}000 \text{ rows}
\]

This is a row-count estimate, not an exact byte estimate. Actual memory also depends on value column count, data types, string lengths, and cache structure overhead.

Include a tag in the key only when the workload needs to distinguish it. If a dashboard only shows status per device, do not add `request_id`, `session_id`, or an ID that changes per event to the key.

### 3.4. Value Columns Are the Values to Return

Value columns are typically fields—such as `temp`, `hum`, `rpm`, `status_code`. They can also be tags if the application wants a tag returned as a column in the output.

When `--value-columns` is specified, the cache retains only the chosen columns. New fields added to the table later will not appear in the cache automatically.

If `--value-columns` is omitted, InfluxDB defaults to caching `time` and all columns outside the key columns. This adapts automatically as new schema columns are added, but can grow the cache over time and cache columns dashboards never use.

**Practical rule:** choose explicit value columns for stable workloads where memory control matters; omit this option only when you want the cache to auto-expand with schema changes and accept the cost.

## 4. Count and TTL

### 4.1. Count: How Many Latest Values to Retain?

`count` is the number of values kept per key-column combination:

| Count | Usage outcome |
|---:|---|
| 1 | One latest state per device/group |
| 3 | Three latest samples for quick comparison |
| 5 | Five latest samples for a short-trend chart |

If there are 2,000 key combinations and `count = 5`, estimated rows are 10,000. Raising `count` increases rows and memory; do not set a large `count` just in case history might be needed.

Admin docs currently describe `count` in the range `[1-10]`, whereas InfluxDB 3 Core v3.0.2 release notes record removing the Last Values Cache size limit; current CLI docs state a default of `1` without publishing an upper bound. Therefore, do not hardcode a single maximum limit across all builds. Check `influxdb3 create last_cache --help` and docs for your deployed version before choosing a large `count`.

### 4.2. TTL: How Long Do Cache Entries Live?

TTL (time-to-live) governs how long entries remain alive in the cache:

- Default in current CLI docs is `4 hours`.
- CLI accepts human-readable durations such as `30mins`, `1h`, `10s`.
- HTTP API accepts TTL in seconds, such as `1800` for 30 minutes.

TTL is the lifecycle of a cache entry, not database retention. Setting a 30-minute TTL does not delete data older than 30 minutes from the source table; it only limits how long an entry stays in the LVC.

Choose TTL based on application freshness requirements. A dashboard for continuously active devices may want a TTL spanning a few collection intervals; a rarely updated status table needs a longer TTL or separate stale-alerting logic.

### 4.3. Distinguishing TTL from Freshness

TTL does not guarantee cached data is fresh by business standards. If a sensor stops sending before the entry's TTL expires, dashboards can still see stale values. Applications should therefore read `time` from cache results and check staleness themselves:

```sql
SELECT
    room,
    wall,
    temp,
    hum,
    time
FROM last_cache('home', 'homeLastCache')
WHERE room = 'Kitchen'
ORDER BY time DESC
```

If `now() - time` exceeds your freshness threshold, display a stale state or inspect the data source. Do not treat a value still sitting in the LVC as proof the sensor is still active.

## 5. Creating a Last Value Cache

### 5.1. Prerequisites Before Creation

Before creating an LVC:

1. The database exists.
2. The table and required key/value columns exist.
3. You have a token with required administrative permissions.
4. You have determined whether the workload needs latest-one or latest-N.
5. You have estimated key cardinality and cache row count.

### 5.2. Creating a Cache via CLI in InfluxDB 3 Core

Example for table `home` with `room`, `wall`, `temp`, `hum`, `co`:

```bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  --key-columns room,wall \
  --value-columns temp,hum,co \
  --count 5 \
  --ttl 30mins \
  homeLastCache
```

Parameters:

- `--database`: database containing the table.
- `--table`: source table.
- `--key-columns`: distinguishes each room/wall.
- `--value-columns`: retains only the three needed fields.
- `--count 5`: keeps the five latest values per room/wall pair.
- `--ttl 30mins`: cache entries have a 30-minute TTL.
- `homeLastCache`: LVC name for querying and management.

Tokens can be passed via the `INFLUXDB3_AUTH_TOKEN` environment variable per CLI documentation. Never write real tokens into scripts, logs, or repositories.

### 5.3. Creating a Cache via HTTP API

InfluxDB 3 Core provides endpoint `POST /api/v3/configure/last_cache`. JSON uses arrays for columns and seconds for TTL:

```bash
curl --request POST \
  "https://localhost:8181/api/v3/configure/last_cache" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "telemetry",
    "table": "home",
    "name": "homeLastCache",
    "key_columns": ["room", "wall"],
    "value_columns": ["temp", "hum", "co"],
    "count": 5,
    "ttl": 1800
  }'
```

Key differences to remember:

| Property | CLI | HTTP API |
|---|---|---|
| Key/value columns | Comma-separated list | JSON array |
| TTL | Human-readable, e.g., `30mins` | Seconds, e.g., `1800` |
| Endpoint | `influxdb3 create last_cache` | `POST /api/v3/configure/last_cache` |

A `201` response indicates the cache was created. Errors such as invalid requests, missing permissions, or duplicate cache names must be handled according to returned HTTP status; do not assume a request succeeded without checking the response.

### 5.4. Enterprise Multi-Node Cluster Differences

InfluxDB 3 Enterprise adds `--node-spec` to choose which nodes load historical data into the cache at creation or restart. The default `all` lets all query/processing-capable nodes load historical data.

Example:

```bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  --node-spec "nodes:node-01,node-02" \
  --key-columns room,wall \
  --value-columns temp,hum,co \
  --count 5 \
  --ttl 30mins \
  homeLastCache
```

Only selected nodes load historical data. Other query-capable nodes still serve the LVC and receive new writes, but before new writes arrive, queries on unselected nodes may only see data written after cache creation or restart. Restrict warm-up nodes only if temporarily incomplete results are acceptable.

`--node-spec` is an Enterprise option; do not copy it into Core commands.

## 6. Querying the Last Value Cache with SQL

### 6.1. Using `last_cache()` in `FROM`

To query an LVC, use `last_cache()` in the `FROM` clause:

```sql
SELECT *
FROM last_cache('home', 'homeLastCache')
```

The function accepts:

- `table_name`: source table name, passed as a string literal.
- `cache_name`: cache name, also a string literal. Cache name is required when a table has multiple LVCs; always specify it explicitly for query readability.

LVC must be queried with SQL. InfluxQL does not support `last_cache()`.

### 6.2. Getting the Latest State of a Room

```sql
SELECT
    room,
    wall,
    temp,
    hum,
    co,
    time
FROM last_cache('home', 'homeLastCache')
WHERE room = 'Kitchen'
ORDER BY time DESC
```

If the cache uses `count = 5`, the query can return up to five latest samples for each `room,wall` combination in the Kitchen. If you only want one row per key combination, create a cache with `count = 1` or filter results per application needs.

### 6.3. Getting State for a Single Device

Example table `machine_metrics`, cache `machineLatest` with key columns `plant,machine_id` and value columns `rpm,vibration,load_pct`:

```sql
SELECT
    plant,
    machine_id,
    rpm,
    vibration,
    load_pct,
    time
FROM last_cache('machine_metrics', 'machineLatest')
WHERE
    plant = 'plant-a'
    AND machine_id = 'm-014'
ORDER BY time DESC
```

LVC keeps the latest state by `plant`/`machine` combination. Queries can still use SQL clauses like `WHERE`, `ORDER BY`, and column selection tailored to each screen.

### 6.4. Getting the Latest N Values for a Short Chart

With `count = 5`, the query:

```sql
SELECT
    room,
    wall,
    temp,
    time
FROM last_cache('home', 'homeLastCache')
WHERE room = 'Kitchen'
ORDER BY wall, time DESC
```

allows an application to plot a short series for each wall in the room. `count` applies per key-column combination, not across the entire table's total rows.

### 6.5. Do Not Confuse LVC with `LIMIT` on the Source Table

These two approaches serve different purposes:

```sql
-- Fetch rows from a cache maintained per key columns
SELECT *
FROM last_cache('home', 'homeLastCache')
WHERE room = 'Kitchen'
```

```sql
-- Query the historical table and limit overall output
SELECT time, room, wall, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 5
```

`LIMIT 5` on the source table caps total returned rows overall; it does not mean five latest samples per `room`/`wall`. LVC is designed to hold N values per key combination.

## 7. Inspecting, Monitoring, and Deleting Caches

### 7.1. Listing Cache Configurations via CLI

Use the `last_caches` system table:

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches
```

Output resembles:

| table | name | key_column_names | value_column_names | count | ttl |
|---|---|---|---|---:|---:|
| home | homeLastCache | [room, wall] | [temp, hum, co] | 5 | 1800 |

You can select specific columns:

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches \
  --select name,key_column_names,value_column_names,count,ttl
```

### 7.2. Querying the System Table via SQL

```sql
SELECT
    "table",
    name,
    key_column_names,
    value_column_names,
    count,
    ttl
FROM system.last_caches
WHERE "table" = 'home'
```

This integrates cache configuration checks into admin tools or internal dashboards. Cache name, key/value columns, count, and TTL help catch caches created with unintended parameters.

### 7.3. Deleting an Unused LVC

CLI:

```bash
influxdb3 delete last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  homeLastCache
```

The HTTP API uses `DELETE /api/v3/configure/last_cache` with query parameters `db`, `table`, and `name`.

Deleting an LVC removes only that cache/configuration; time-series data in the `home` table remains intact. If a dashboard calls `last_cache('home','homeLastCache')`, update the application before or alongside deleting the cache.

## 8. Memory, Cardinality, and Performance

### 8.1. Estimating Row Counts

Initial estimate:

\[
\text{rows} \approx \text{key cardinality} \times \text{count}
\]

Example:

- `room` has 20 values.
- `wall` has 4 values.
- `count = 3`.

Maximum product key cardinality is \(20 \times 4 = 80\). Estimated rows are \(80 \times 3 = 240\).

This estimates all possible combinations. If actual data contains only some combinations, row counts will be lower; adding extra key columns can cause cardinality to grow very rapidly.

### 8.2. Factors That Enlarge the Cache

- Many key-column combinations.
- High `count`.
- Many value columns.
- Long string column values.
- Multiple separate caches on the same table.

LVC lives in node memory. Increasing cached rows raises memory pressure and can impact other workloads. Do not use LVC as a mirror of the latest data for every series if applications only need a few fields.

### 8.3. Keeping Caches Lean

1. Choose key columns strictly matching how applications query—do not copy every series tag.
2. Cache only fields needed for display or fast computation.
3. Start with `count = 1` for status views; raise `count` only when specifically required.
4. Set TTL to fit update frequency and application freshness.
5. Create separate small caches per workload if different field sets/counts are needed, but sum memory across all caches.
6. Track actual key counts and adjust as new devices/tenants are added.

### 8.4. TTL Eviction Interval

InfluxDB 3 provides `--last-cache-eviction-interval` to set how often expired entries are checked and removed. Current configuration docs list a default of `10 seconds`. This is the cache's eviction cadence, not Telegraf's sampling interval and not table retention.

Do not tune the eviction interval merely to make dashboards fresher; freshness depends on ingested data, timestamps, and TTL. Server configuration changes should reference exact-version docs and measure real impact.

## 9. Warm-Up, Restarts, NULLs, and Late-Arriving Data

### 9.1. Cache Needs to Load Historical Data at Initialization

When creating an LVC, InfluxDB loads relevant historical data from the table into the cache, after which new writes update it. Loading history can generate read load and consume memory during initialization.

For large tables or high key counts, you should:

- Finalize key/value columns and `count` before creating the cache.
- Create the cache during a window where load can be observed.
- Monitor query latency, memory, and warm-up duration.
- Switch dashboards to LVC only after verifying the cache returns all required data groups.

### 9.2. Restarts and Cache Availability

LVC is an in-memory cache and is flushed when the server stops. Core documentation describes loading historical data on cache creation and reloading on restart, while warning there can be a period after restart when some values are unavailable. Therefore, applications should not assume the LVC is always complete the instant the query endpoint comes back up.

During warm-up:

- The cache may not yet hold every key/value expected by dashboards.
- An empty result does not necessarily mean the source table lacks data.
- High-completeness views can temporarily fall back to querying the source table.
- Mark the cache ready only after checking critical keys or via readiness checks provided by your deployment.

Verify the behavior of your exact running InfluxDB 3 build before designing SLAs around warm-up time.

### 9.3. Enterprise Clusters and Node Warm-Up

In Enterprise, `node-spec` can restrict which nodes load historical data. Excluded nodes can still serve the cache and accept new writes, but their results may lack historical entries until new data arrives. If queries route to an unwarmed node, dashboards may see missing groups.

For workloads needing consistent latest values across query nodes, leaving the default `all` is usually simpler to operate. Restrict nodes only with a clear reason to curb warm-up load and when applications handle temporarily incomplete results.

### 9.4. NULL Values Are Still Cached Values

InfluxDB documentation explicitly states that NULL column values are treated as values and cached. If a write omits a value for an existing column, that column can be cached as NULL.

For example, a new point has `temp = 24.1` but omits `hum`. The cache can return `hum = NULL` on the latest sample. Applications should not automatically pull humidity from an older sample and merge it into the new sample without an explicit rule; doing so fabricates a seemingly complete record combining two different timestamps.

If you need the latest non-NULL value per field, verify data semantics and design queries/producers appropriately. Do not assume LVC skips NULLs to preserve earlier values.

### 9.5. Late-Arriving Data or Out-of-Order Timestamps

LVC serves latest-value queries, yet ingest pipelines can receive delayed data, out-of-order timestamps, or backfills. Do not equate a later-arriving write with the newest event time.

For pipelines with late-arriving data:

- Keep `time` in cache results so applications can inspect freshness.
- Compare against source-table queries during testing.
- Test in-order writes, late-arriving older timestamps, and same-timestamp overwrites.
- Verify the cache on your exact version returns expected samples per business rules.
- If strict event-time accuracy is required, define timestamp precedence rules and keep a source-query path for reconciliation.

Do not build stale-data alerts solely on whether the cache returns a row; inspect that row's timestamp.

## 10. Lab: Creating a Sensor Cache in InfluxDB 3 Core

This lab uses sample table `home` with tags `room`, `wall` and fields `temp`, `hum`, `co`. You can use InfluxData's sample dataset or substitute your own lab table. These commands neither write nor delete source data.

### 10.1. Inspect Schema and Data

In SQL Explorer or the query API:

```sql
SHOW COLUMNS FROM home
```

Verify the table has columns:

- `room`, `wall`: tags distinguishing sensors.
- `temp`, `hum`, `co`: measurement fields.
- `time`: timestamp.

Inspect a sample of source data:

```sql
SELECT time, room, wall, temp, hum, co
FROM home
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY time DESC
LIMIT 20
```

### 10.2. Create the Cache

```bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  --key-columns room,wall \
  --value-columns temp,hum,co \
  --count 3 \
  --ttl 1h \
  homeLabLatest
```

If your database is not named `telemetry`, substitute the right database. The cache name `homeLabLatest` must be unique within the table.

### 10.3. Verify Created Configuration

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches
```

Verify `table`, `name`, `key_column_names`, `value_column_names`, `count`, and `ttl` match intended settings.

### 10.4. Query the Cache for One Room

```sql
SELECT
    time,
    room,
    wall,
    temp,
    hum,
    co
FROM last_cache('home', 'homeLabLatest')
WHERE room = 'Kitchen'
ORDER BY wall, time DESC
```

Since `count` is 3, each `room`/`wall` combination can have up to three latest samples. Compare timestamps and values against the source table to confirm the cache warmed up.

### 10.5. Check Freshness

Suppose the dashboard treats data older than 10 minutes as stale. Read `time` from the cache and apply thresholds in the application or SQL as needed:

```sql
SELECT
    room,
    wall,
    temp,
    hum,
    time
FROM last_cache('home', 'homeLabLatest')
WHERE room = 'Kitchen'
ORDER BY time DESC
```

Compute `now - time` in the application layer or using time expressions supported by your deployed SQL engine version. Explicitly handle missing rows, rows with NULL values, and stale rows; these are three distinct states.

### 10.6. Delete the Lab Cache

```bash
influxdb3 delete last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  homeLabLatest
```

After deletion, querying table `home` still returns historical data. Only the `last_cache('home','homeLabLatest')` read path becomes unavailable because the cache was removed.

## 11. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Only one device appears in cache | Key columns missing device-identifying tag | Add `device_id`/`sensor_id` to keys and recreate cache |
| Cache holds too many rows | High key cardinality or large `count` | Drop unneeded keys, lower `count`, cache only needed fields |
| `last_cache()` query reports cache not found | Wrong table/cache name or cache not created | Check `system.last_caches` and names in `FROM` |
| Works in SQL, fails in InfluxQL | `last_cache()` supports SQL only | Switch query to SQL |
| Cache lacks new field | Value columns were explicitly set before the field was added | Update/recreate cache to include the new field |
| Latest values contain NULL | New write omitted that column; NULLs are cached | Handle NULL per business logic; do not auto-stitch old values |
| Missing results after restart | Cache warming up or no new entries yet | Check status, cross-check source table, use temporary fallback |
| Enterprise node returns incomplete data | Node excluded from loading historical data via `node-spec` | Use `node-spec all` or manage/wait for warm-up by design |
| Dashboard shows stale data | Entry still within TTL while sensor stopped reporting | Check `time`, apply stale threshold and deadman monitoring |
| API TTL rejected or wrong | Passed duration string to API | API requires seconds; only CLI accepts human-readable durations |
| `count` rejected or differs from docs | Build/version difference and unaligned count-limit docs | Check `influxdb3 create last_cache --help` and binary release notes |
| Cache created but query misses keys | Warm-up incomplete or key columns mismatch schema | Check config, compare with source table, verify key combinations |

## 12. Reinforcement Exercises

### Exercise 1 — Choosing Key Columns

Table `factory_metrics` has tags `plant`, `line`, `machine_id`, `sensor_id` and fields `temperature`, `vibration`. Each machine has three vibration sensors. If the dashboard needs separate status per sensor, what should the key columns be?

**Answer:** At minimum `plant,line,machine_id,sensor_id`. Omitting `sensor_id` collapses three sensors on the same machine into one cache group.

### Exercise 2 — Estimating Row Counts

There are 12 sites, 40 devices per site, 2 sensors per device, and `count = 3`. What is the estimated maximum row count by key combination?

**Answer:** \(12 \times 40 \times 2 \times 3 = 2{,}880\) rows, assuming every combination exists.

### Exercise 3 — Count vs. LIMIT

You want to keep the three latest samples for each of 500 devices. Should you set `count = 3` or query a `count = 1` cache with `LIMIT 3`?

**Answer:** `count = 3`. `LIMIT 3` caps total output rows overall rather than keeping three samples per key combination.

### Exercise 4 — TTL vs. Retention

A cache has a 15-minute TTL, and the bucket keeps data for 30 days. Does a point whose TTL expires get deleted from the table?

**Answer:** No. LVC TTL only expires entries in the cache; database/bucket retention governs source data lifecycle.

### Exercise 5 — Newly Added Field

A cache is created with `--value-columns temp,hum`. Later, the table gets field `pressure`. Will `pressure` appear automatically in the cache?

**Answer:** No. Value columns were specified explicitly; the cache must be updated/recreated to add `pressure`. If value columns were omitted at creation, new columns outside key columns can be cached automatically.

### Exercise 6 — NULLs in the Cache

A new write has `temp = 25.0` without `hum`. Why might a cache query return `hum = NULL` instead of the previous sample's humidity value?

**Answer:** NULL column values are treated as values and cached. Applications must decide how to handle missing data; do not assume the cache ignores NULLs.

### Exercise 7 — Restart and Cluster

An Enterprise cluster restricts `node-spec` to `node-01` only. Queries routed to `node-02` right after a restart may miss what data?

**Answer:** Historical values may not be loaded on `node-02`; that node still serves the cache and accepts new writes, but may return only values written after cache creation/restart until new data arrives.

### Exercise 8 — Cache vs. Table Query

A dashboard needs the latest value per device every second; a monthly report needs daily averages. Which should use LVC?

**Answer:** LVC suits the latest-per-device dashboard. The monthly report must query the source table and aggregate by day; LVC does not replace history.

## 13. LVC Implementation Checklist

- [ ] Confirmed workload genuinely needs latest-one or latest-N.
- [ ] Source table and columns already exist.
- [ ] Key columns accurately distinguish each series/device.
- [ ] Avoided placing high-cardinality tags in keys unnecessarily.
- [ ] Value columns include only fields/tags actually used by the application.
- [ ] Decided whether new fields should be included in the cache automatically.
- [ ] Chosen `count` per displayed sample count and checked version compatibility.
- [ ] TTL fits freshness; did not confuse TTL with retention.
- [ ] Estimated `key cardinality × count` and memory budget.
- [ ] Queries invoke `last_cache(table, cache)` properly in SQL.
- [ ] Verified cache via `system.last_caches`.
- [ ] Compared cache output against source table after warm-up.
- [ ] Applications handle cache misses, NULLs, stale timestamps, and restarts.
- [ ] For Enterprise clusters, evaluated `node-spec` and temporarily incomplete results.
- [ ] Identified how to delete the cache without affecting source data.

## 14. Key Points and Official References

- LVC is an in-memory cache bound to a table, retaining the latest N values per key-column combination.
- Key columns are typically tags; timestamp also participates in identifying a cache row. Value columns are typically fields.
- `count` applies per key combination, not to the table's overall row count.
- `last_cache()` must be explicitly called in SQL `FROM`; InfluxQL does not support this function.
- Cache TTL differs from database retention. LVC neither replaces the historical table nor acts as a backup.
- Key cardinality and `count` drive cache row scale; estimated rows equal key cardinality multiplied by `count`.
- NULLs are cached; missing columns in new writes can produce NULL rather than carrying over old field values.
- LVC resides in memory; restarts/warm-up and Enterprise node settings can cause temporary incompleteness.
- Existing docs differ on `count` limits: admin pages mention `[1-10]`, Core v3.0.2 release notes record removing the LVC size limit, and the CLI reference lists no upper bound. Verify your exact binary/version before setting a large `count`.

Official documentation:

1. [InfluxDB 3 Core — Manage the Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/) — purpose, key/value columns, count, TTL, cardinality, NULLs, and restarts.
2. [InfluxDB 3 Core — Create a Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/create/) — creating caches via CLI/HTTP API, key/value columns, and TTL.
3. [InfluxDB 3 Core — Query a Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/query/) — `last_cache()` in SQL and filtering by tags.
4. [InfluxDB 3 Core — SQL cache functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/cache/) — `last_cache()` function signature.
5. [InfluxDB 3 Core — Show information about Last Value Caches](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/show/) — `last_caches` system table and monitoring config.
6. [InfluxDB 3 Core — CLI create last_cache](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/last_cache/) — CLI options and count/TTL defaults.
7. [InfluxDB 3 Enterprise — Manage the Last Value Cache](https://docs.influxdata.com/influxdb3/enterprise/admin/last-value-cache/) — node specification and warm-up across multi-node clusters.
8. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — LVC size limitation change from v3.0.2.
