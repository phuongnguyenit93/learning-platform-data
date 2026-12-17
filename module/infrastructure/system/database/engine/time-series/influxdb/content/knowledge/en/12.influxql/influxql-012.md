# Subqueries, SELECT INTO, and Product-Specific Features

> **Chapter:** InfluxQL. **Scope:** Using subqueries to transform intermediate results; writing query outputs with `SELECT INTO`; automating downsampling with Continuous Queries (CQ); and choosing the corresponding mechanism on InfluxDB 1.x, 2.x, and 3 Core/Enterprise. The focus is on feature boundaries across products. Basic `SELECT`, `WHERE`, and `GROUP BY` syntax is assumed as background knowledge.

## 1. One Problem, Multiple Query Layers, and Multiple Implementations

Suppose an HVAC monitoring system records two fields `supply_kw` and `return_kw` per device. A dashboard needs to compute the power differential and average it hourly. A direct expression like the following is not supported by InfluxQL:

```sql
SELECT MEAN("supply_kw" - "return_kw")
FROM "hvac"
WHERE time >= now() - 1h
```

You can split the computation into two layers: an inner subquery computes the difference per point; the outer query aggregates the intermediate field:

```sql
SELECT MEAN("difference")
FROM (
  SELECT "supply_kw" - "return_kw" AS "difference"
  FROM "hvac"
)
WHERE time >= now() - 1h
```

If you want to persist results for fast dashboard reads, InfluxDB 1.x provides `SELECT ... INTO`. If you want the aggregation to run automatically on a schedule, 1.x provides Continuous Queries. These two mechanisms are distinct: `SELECT INTO` is an on-demand one-off write query; a CQ is a stored query definition executed repeatedly by the server.

When moving to InfluxDB 2.x or 3.x, the same need requires selecting tools by product: 2.x InfluxQL compatibility only supports read-only `SELECT`, while Flux Tasks handle scheduled jobs; InfluxDB 3 uses SQL/InfluxQL for queries and the Processing Engine or external pipelines to materialize derived data. You cannot infer feature availability merely because a product has an InfluxQL parser.

### Learning Objectives

After this lesson, you will be able to:

- Write subqueries inside `FROM`, understanding inner-first, outer-second execution order.
- Use subqueries to compute before aggregating, stack multi-level aggregations, and emulate `HAVING`-style filtering.
- Know key limits: no `HAVING` clause in InfluxQL, and no multiple `SELECT` statements inside one subquery.
- Use `SELECT INTO` to write query results in InfluxDB 1.x, selecting the right target database/RP/measurement and preserving tags.
- Distinguish one-off backfills via `SELECT INTO` from scheduled CQs on incoming data.
- Choose CQ, Flux Task, or Processing Engine by InfluxDB generation and verify feature support on the running edition.

## 2. Subqueries in InfluxQL

### 2.1. Concept and Execution Order

A subquery is a query placed inside the `FROM` clause of an outer query:

```text
SELECT_clause
FROM (
  SELECT_statement
)
```

InfluxDB executes the **inner query first**, then passes the intermediate result set to the outer query. The outer query requires at least `SELECT` and `FROM`; the subquery must be wrapped in parentheses. Inner query clauses may include `WHERE`, `GROUP BY`, `ORDER BY`, `LIMIT`, and calculations supported by the version.

Think of each layer as a data processing stage:

1. Inner query selects the measurement, evaluates expressions or aggregates, and produces intermediate columns.
2. Outer query reads those columns as a data source, then performs further aggregation, filtering, or sorting.
3. Final results return to the client; a subquery does not automatically write data into a new measurement.

Subqueries fit when a calculation must happen **before** aggregation, or when aggregating already-aggregated results. They also emulate SQL `HAVING` filters, since InfluxQL has no `HAVING` clause.

### 2.2. Computing Fields Before Aggregating

For example, two fields `dogs` and `cats` record animal counts in a measurement. To get the mean difference:

```sql
SELECT MEAN("difference")
FROM (
  SELECT "dogs" - "cats" AS "difference"
  FROM "pet_daycare"
)
WHERE time >= now() - 24h
```

The inner query produces intermediate field `difference = dogs - cats`; the outer query then computes `MEAN(difference)`. This replaces placing arithmetic expressions directly inside an aggregate function, which InfluxQL does not support in that form.

Network metrics example: compute bytes sent minus bytes received, then take the hourly average:

```sql
SELECT MEAN("net_delta")
FROM (
  SELECT "bytes_sent" - "bytes_recv" AS "net_delta"
  FROM "interface"
)
WHERE time >= now() - 1h
```

To compute per host, preserve tag `host` in the intermediate output and group at the outer layer:

```sql
SELECT MEAN("net_delta")
FROM (
  SELECT "bytes_sent" - "bytes_recv" AS "net_delta"
  FROM "interface"
)
WHERE time >= now() - 1h
GROUP BY "host"
```

When building real queries, verify field names, data types, and preserved tags across every layer. If the inner query does not emit the field or dimension referenced by the outer query, the result will be empty or the parser will error.

### 2.3. Aggregating Already-Aggregated Results

A subquery can aggregate along one dimension, and the outer query aggregates again:

```sql
SELECT SUM("room_max")
FROM (
  SELECT MAX("temperature_c") AS "room_max"
  FROM "room_temp"
  GROUP BY "room"
)
```

Meaning:

- Inner query finds the peak temperature for each room.
- Outer query sums the per-room peaks.

These are two aggregations at two distinct data levels. Never write `SUM(MAX(...))` as though arbitrary InfluxQL functions can nest directly; subqueries explicitly separate intermediate results from the final aggregation.

### 2.4. Emulating HAVING Conditions

InfluxQL has no `HAVING` clause. To keep only 5-minute windows whose average temperature exceeds 30 °C, compute the average in the inner query and filter the alias in the outer query:

```sql
SELECT "avg_temp"
FROM (
  SELECT MEAN("temperature_c") AS "avg_temp"
  FROM "room_temp"
  GROUP BY time(5m), "site"
)
WHERE time >= now() - 6h
  AND "avg_temp" > 30
```

This expresses the intent of:

```sql
-- This is not valid InfluxQL syntax:
SELECT MEAN("temperature_c")
FROM "room_temp"
GROUP BY time(5m), "site"
HAVING MEAN("temperature_c") > 30
```

The condition `avg_temp > 30` in the outer query applies to the **aggregated result**, matching post-aggregation filtering semantics. Putting `temperature_c > 30` in the inner query changes the meaning: it discards cooler points before averaging, so the output is no longer the mean of all points in the window.

### 2.5. Nesting Multiple Subqueries

InfluxQL allows multiple subquery levels:

```sql
SELECT MAX("avg_room_temp")
FROM (
  SELECT MEAN("temperature_c") AS "avg_room_temp"
  FROM (
    SELECT "temperature_c"
    FROM "room_temp"
    WHERE "sensor_state" = 'valid'
  )
  GROUP BY time(5m), "room"
)
```

Reading inside out:

1. Innermost layer filters points with valid sensor state.
2. Middle layer computes 5-minute averages per room.
3. Outermost layer finds the highest room average in the result set.

Do not over-nest. Every layer makes checking field types, timestamps, tags, and query cost harder. If a query needs complex multi-stage SQL logic beyond InfluxQL subqueries, consider InfluxDB 3 SQL or a dedicated processing pipeline.

### 2.6. Subquery Limits and Optimization

**Do not put multiple `SELECT` statements inside one subquery.** The following is invalid:

```sql
SELECT *
FROM (
  SELECT "temperature_c" FROM "room_temp";
  SELECT "humidity_pct" FROM "room_temp"
)
```

Each subquery contains only one `SELECT` statement. You can nest subqueries, but cannot use semicolons to merge two SELECTs into one source.

**Place time predicates in the outer query when possible.** InfluxData docs note that the two queries below can return the same output, yet placing time bounds in the outer query is more efficient:

```sql
-- Recommended: time bound in the outer query
SELECT "derived_value"
FROM (
  SELECT "raw_value" AS "derived_value"
  FROM "sensor"
)
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
```

```sql
-- Same goal, but time bound placed in the inner query
SELECT "derived_value"
FROM (
  SELECT "raw_value" AS "derived_value"
  FROM "sensor"
  WHERE time >= '2026-12-01T00:00:00Z'
    AND time <  '2026-12-02T00:00:00Z'
)
```

For time-bound subqueries, prefer outer-query time bounds per InfluxDB optimization guidance. Still verify actual results when queries include `GROUP BY time()`, aliases, or dimension filters; do not mechanically move every predicate from inner to outer if doing so alters semantics.

Verification rules:

- Keep explicit time ranges with both lower and upper bounds during batch/backfill runs.
- Do not use a subquery to hide an unbounded full-history scan.
- Give explicit aliases to intermediate fields; do not depend on auto-generated column names.
- Check empty data and epoch 0: aggregates lacking an output timestamp can return epoch 0 as a null-equivalent timestamp.
- Nest functions directly only when documented as supported; otherwise use a subquery.

## 3. SELECT INTO: Writing Query Results to a Measurement

### 3.1. What Does SELECT INTO Do?

In InfluxDB 1.x, the `INTO` clause writes `SELECT` query results into a target measurement:

```text
SELECT_clause INTO <measurement_name>
FROM_clause [WHERE_clause] [GROUP_BY_clause]
```

Example one-off downsample:

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
INTO "room_temp_5m"
FROM "room_temp"
WHERE time >= now() - 24h
GROUP BY time(5m), "site"
```

The query reads points from the last 24 hours, averages them into 5-minute windows, and writes the output into measurement `room_temp_5m`. This is a **write operation**. It does not merely return data to the client; results are persisted in the database.

### 3.2. Choosing Destination Database and Retention Policy

InfluxDB 1.x supports these destination forms:

| INTO form | Write target |
|---|---|
| `INTO "measurement"` | Database currently selected via `USE` in CLI and its default RP; via HTTP API, database in `db` query parameter and its default RP |
| `INTO "database"."retention_policy"."measurement"` | Explicitly specified database and RP |
| `INTO "database".."measurement"` | Specified database and that database's default RP |

Example writing to a longer-retention RP:

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
INTO "sensors"."monthly"."room_temp_5m"
FROM "sensors"."raw"."room_temp"
WHERE time >= now() - 7d
GROUP BY time(5m), "site"
```

Here the source is in database `sensors`, RP `raw`; the destination is in RP `monthly`. Both RPs must exist and be configured appropriately. Do not confuse `INTO` targets with databases/buckets in another system.

When calling the v1 HTTP API, `INTO` queries must be sent via `POST` to `/query`, passing database in `db` and the URL-encoded query in `q`. In the CLI, ensure `USE` points to the right database when using unqualified measurement names.

### 3.3. Preserving Tags When Writing Results

A critical data pitfall of `SELECT INTO` is that source tags can be turned into fields in the destination measurement if the query does not group by tags. That causes points previously distinguished by tags to become duplicate points that overwrite each other.

Source example:

```text
room_temp,site=hcm temperature_c=30.1
room_temp,site=danang temperature_c=29.8
```

The two points differ because of tag `site`. If you write results without preserving tags:

```sql
SELECT * INTO "room_temp_copy"
FROM "room_temp"
```

tag `site` can become a field in the target data. Once point identity no longer distinguishes by tag, points sharing measurement and timestamp risk merging/overwriting one another.

To preserve tags, group by the tag keys to keep or use `GROUP BY *`:

```sql
SELECT "temperature_c"
INTO "room_temp_copy"
FROM "room_temp"
GROUP BY *
```

For downsampling, typically group by time bucket and the tags to preserve:

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
INTO "room_temp_5m"
FROM "room_temp"
GROUP BY time(5m), "site"
```

Never assume `SELECT * INTO` is a safe copy. Before running on important data, check source tag sets, destination grouping, expected point counts, and perform readback verification after writing.

### 3.4. Backfilling and Duplicate Writes

`SELECT INTO` works well for backfilling historical data or generating one-time summaries. When re-running over the same time span:

- Destination points sharing measurement, tag set, and timestamp may merge.
- Matching field keys may receive new values, overwriting older ones.
- If grouping/tags or bucket timestamps change, extra points may be generated.
- If the query lacks a time bound, it may scan and rewrite full history unintentionally.

Before replaying/backfilling:

1. Define the exact source time span.
2. Choose destination measurement/RP and retention.
3. Confirm which tags must be preserved.
4. Dry-run on a small span and count outputs.
5. Write in non-overlapping intervals or with explicit overwrite rules.
6. Read back destination data and compare point counts and aggregate values.

Do not treat `SELECT INTO` as an exactly-once mechanism. It does not replace a workflow with checkpoints, ledgers, and reconciliation for large-scale backfills.

## 4. Continuous Queries in InfluxDB 1.x

### 4.1. How Does a CQ Differ from SELECT INTO?

A Continuous Query is an InfluxQL query that InfluxDB executes automatically on a schedule over real-time data and stores results in a destination measurement.

| Criterion | SELECT INTO | Continuous Query |
|---|---|---|
| Trigger | User-submitted query | Server runs on a schedule |
| Data scope | Time range specified in query | Time range computed by CQ scheduler from `now()` and `GROUP BY time()` |
| Purpose | One-off backfill, copy, or calculation | Continuous downsampling/rollup of new data |
| Management | Direct query execution | `CREATE CONTINUOUS QUERY`, `SHOW CONTINUOUS QUERIES`, `DROP CONTINUOUS QUERY` |
| Historical rerun | Can specify arbitrary time range | Basic CQ does not backfill history; use `SELECT INTO` |

### 4.2. Basic CQ Syntax

```sql
CREATE CONTINUOUS QUERY "cq_room_temp_5m"
ON "sensors"
BEGIN
  SELECT MEAN("temperature_c")
  INTO "room_temp_5m"
  FROM "room_temp"
  GROUP BY time(5m), "site"
END
```

A basic CQ requires:

- One or more functions in `SELECT`.
- An `INTO` clause to store results.
- `GROUP BY time()` to set the window and execution cadence.

Basic CQs run at the `GROUP BY time()` interval on server/database-aligned time boundaries. For example, `time(5m)` schedules the CQ every 5 minutes. The server automatically generates the time range for each run; do not write `WHERE time >= now() - 5m` inside a basic CQ. If a user-defined time range is included in the CQ query, the system ignores that time range.

### 4.3. Resampling Late-Arriving Data

Edge devices may transmit metrics late. Advanced CQs use `RESAMPLE EVERY ... FOR ...` to run more frequently or recompute a wider lookback window:

```sql
CREATE CONTINUOUS QUERY "cq_room_temp_resample"
ON "sensors"
RESAMPLE EVERY 1m FOR 15m
BEGIN
  SELECT MEAN("temperature_c")
  INTO "room_temp_5m"
  FROM "room_temp"
  GROUP BY time(5m), "site"
END
```

Here the CQ checks every minute and resamples a 15-minute window; runs can recompute recent intervals to catch late data. Choose `EVERY`/`FOR` based on source latency, acceptable lag, and write load. Overly long resample windows or overly frequent runs increase write amplification.

### 4.4. Empty Intervals and Tags

- Basic CQs write no output for intervals with no data.
- Basic CQs ignore `fill()` if added to the query; check advanced CQs or alternative logic when gap filling is required.
- `INTO` queries by default can convert tags into fields; use `GROUP BY *` or group by the tags to keep.
- CQs operate on real-time incoming data; use `SELECT INTO` to backfill older timestamps.

These details matter for dashboards: a gap with no points differs from a zero value. Never automatically fill 0 if business logic must distinguish "no samples" from "measured zero."

### 4.5. Managing and Inspecting CQs

In the InfluxDB 1.x CLI:

```sql
SHOW CONTINUOUS QUERIES
```

This lists CQs per database. Only admin users can manage CQs. To delete a CQ:

```sql
DROP CONTINUOUS QUERY "cq_room_temp_5m" ON "sensors"
```

Before dropping, verify whether downstream dashboards still read the aggregated measurement. Dropping a CQ only stops its schedule; the target measurement remains independent data subject to its retention/cleanup policy.

## 5. Equivalent Features in InfluxDB 2.x

### 5.1. InfluxQL Compatibility Supports Only Read-Only SELECT

InfluxDB OSS 2.x and Cloud TSM provide an InfluxQL compatibility API for legacy clients. `SELECT` queries buckets through DBRP mappings, yet `SELECT INTO` **is not supported**. `SELECT` in the compatibility API is read-only. The compatibility subset still permits certain data-modifying statements like `DELETE` and `DROP MEASUREMENT`; do not consider the endpoint strictly read-only overall.

Because `CREATE` is outside the supported InfluxQL compatibility set, 1.x Continuous Queries cannot be preserved by sending `CREATE CONTINUOUS QUERY` to `/query`. Being able to query a measurement via DBRP does not mean InfluxQL can write query outputs to another measurement.

### 5.2. Flux Tasks Replace CQs

In InfluxDB 2.x, periodic downsampling/rollup jobs are implemented using **Flux Tasks**. A task defines a schedule, data source, processing steps, and write target. Example:

```flux
option task = {
  name: "room_temp_downsample_5m",
  every: 1h,
  offset: 5m
}

from(bucket: "sensors_raw")
  |> range(start: -task.every)
  |> filter(fn: (r) => r._measurement == "room_temp")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> to(bucket: "sensors_5m")
```

The task runs hourly, reads a span matching `task.every`, buckets into 5-minute windows, and writes to the destination bucket. `offset` helps wait for late-arriving data before execution. Tasks are not guaranteed to fire at the exact scheduled wall-clock instant; monitor task run logs and handle backlogs.

A Flux Task is not merely another syntax for `SELECT INTO`; it is InfluxDB 2.x's dedicated workflow engine. When migrating CQs from 1.x, translate filters, aggregates, group keys, time ranges, tags/fields, and destinations into Flux, and compare outputs before cutover.

### 5.3. Capability Matrix for 2.x

| Feature | InfluxDB OSS 2.x / Cloud TSM |
|---|---|
| InfluxQL subqueries | Yes via v1 compatibility API within supported InfluxQL subset |
| `SELECT INTO` | Not supported |
| Read-only `SELECT` | Yes |
| `CREATE CONTINUOUS QUERY` | Not supported via InfluxQL compatibility |
| Scheduled downsampling | Use Flux Tasks |
| One-off backfill | Use Flux scripts/APIs/tasks; do not use InfluxQL `SELECT INTO` |
| DBRP mapping | Required to map legacy database/RP to bucket |

When migrating legacy dashboards, you can continue using InfluxQL subqueries within supported limits, while write jobs and CQs must be converted separately.

## 6. Equivalent Features in InfluxDB 3 Core and Enterprise

### 6.1. Subqueries Remain Part of InfluxQL

InfluxDB 3 Core and Enterprise document InfluxQL subqueries. The inner query sits in `FROM`, and the outer query reads its output. Patterns like aggregating pre-aggregated results or averaging the difference of two fields remain valid per InfluxDB 3 documentation.

However, InfluxQL on the 3 storage engine is being re-architected, and feature support evolves across releases. Do not assume a 1.x feature exists in Core/Enterprise solely because basic subqueries run. Verify feature support for your exact edition and deployed release.

### 6.2. Do Not Carry 1.x SELECT INTO and CQs to InfluxDB 3

InfluxDB 3 uses SQL/InfluxQL for querying; current InfluxQL `SELECT` documentation covers queries and does not provide the 1.x `INTO` clause. Do not rely on `SELECT INTO` or `CREATE CONTINUOUS QUERY` as write/scheduling mechanisms in InfluxDB 3.

For derived data or scheduled processing, InfluxDB 3 Core/Enterprise provides the **Processing Engine** with Python plugins:

- Data-write triggers process data upon table writes.
- Scheduled triggers run on `every:` or `cron:` schedules.
- HTTP triggers invoke plugins on request.
- Plugins have local APIs to query, write new data, and manage state.

Example trigger running every 5 minutes:

```bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "rollup_room_temp.py" \
  --database sensors \
  room_temp_rollup
```

The plugin must reside in the Processing Engine plugin directory and implement the proper scheduled-trigger entry point. Inside the plugin, use the query API to read data, compute results, and call `influxdb3_local.write()` or `write_to_db()` to write derived points. This is a programmable trigger mechanism, not an automatic translation of `SELECT ... INTO`.

### 6.3. Differences Between Core and Enterprise to Verify

| Topic | InfluxDB 3 Core | InfluxDB 3 Enterprise |
|---|---|---|
| InfluxQL subqueries | Documented support | Documented support |
| 1.x-style `SELECT INTO` | Not a current InfluxQL feature | Not a current InfluxQL feature |
| 1.x CQs | No | No |
| Scheduled Processing Engine | Yes, when Processing Engine is enabled | Yes, per Processing Engine/cluster config |
| Query execution | Core engine with its own limits and feature matrix | Distributed/cluster capabilities; some `EXPLAIN ANALYZE` plans show `remote_iterator` |
| History and operations | Subject to Core query time range limit | Check Enterprise config, compaction, and feature set |

Enterprise provides distributed deployment capabilities; `EXPLAIN ANALYZE` may display `remote_iterator` when queries execute across remote nodes. That is execution/edition behavior, not a new `SELECT INTO` syntax. Always verify docs for the running edition and release.

### 6.4. Choosing How to Produce Derived Data in 3.x

- Use **SQL/InfluxQL** when the goal is querying and returning data to dashboards/APIs.
- Use the **Processing Engine** when reacting to writes or running scheduled plugins that query and write derived data locally inside the database.
- Use an **external client/service** when complex workflows, cross-system orchestration, checkpoints, or custom retry control are needed.
- Use the line protocol write API/client libraries to write pre-computed batches from external systems.

For high-reliability pipelines, design idempotency, timestamps, checkpoints, DLQs, and readback verification; scheduled triggers alone do not replace data reconciliation.

## 7. Decision Matrix by Feature and Product

| Need | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core/Enterprise |
|---|---|---|---|
| Intermediate math via subquery | Native InfluxQL | InfluxQL compatibility, within supported scope | InfluxQL subquery; check feature support |
| Nested subqueries | Yes | Yes per 2.x InfluxQL docs | Yes per Core/Enterprise docs |
| `HAVING`-style aggregate filtering | Outer query over subquery | Outer query over subquery | Outer query over subquery, or SQL `HAVING` in SQL |
| One-off write of query results via `SELECT INTO` | Yes | No | Not via current InfluxQL SELECT |
| Automated downsampling via CQ | Yes | No; use Flux Task | No; use Processing Engine or external pipeline |
| Historical backfill via InfluxQL `INTO` | Yes | No | No |
| Scheduled transform | CQ | Flux Task | Scheduled Processing Engine plugin |
| Keep legacy InfluxQL clients | Native | v1 compatibility + DBRP mapping | v1 compatibility/native v3 API depending on client |

Quick rules:

1. **Only need transformations at query time:** use a subquery.
2. **Need a one-off write on 1.x:** use `SELECT INTO` with time bounds and tag checks.
3. **Need automation on 1.x:** use CQs for real-time data; `SELECT INTO` for backfills.
4. **Need automation on 2.x:** migrate logic to Flux Tasks.
5. **Need automation on 3.x:** use Processing Engine or an external service; do not carry 1.x CQ/`SELECT INTO` verbatim.

## 8. Lab: InfluxDB OSS 1.8.x — Subqueries, INTO, and CQ

**Prerequisites:** InfluxDB OSS 1.8.x running at `http://localhost:8086` with the `influx` CLI. Run only in an isolated lab database. `SELECT INTO` and `CREATE CONTINUOUS QUERY` write data and create scheduled jobs; never run them on production databases.

### 8.1. Create Database and Sample Data

From the shell:

```bash
influx -precision rfc3339
```

In the InfluxQL CLI:

```sql
CREATE DATABASE "influxql_into_lab"
USE "influxql_into_lab"
```

Insert sample points:

```sql
INSERT room_temp,site=hcm,room=lab temperature_c=31.0
INSERT room_temp,site=hcm,room=office temperature_c=29.0
INSERT room_temp,site=danang,room=lab temperature_c=30.5
INSERT room_temp,site=danang,room=office temperature_c=28.5
```

Omit timestamps so InfluxDB assigns the current ingestion time; this lets `now()` examples work during the lab. Inspect data:

```sql
SELECT * FROM "room_temp" WHERE time >= now() - 10m
```

### 8.2. Use a Subquery to Compute Per-Room Averages

```sql
SELECT MAX("avg_temp")
FROM (
  SELECT MEAN("temperature_c") AS "avg_temp"
  FROM "room_temp"
  GROUP BY "room"
)
WHERE time >= now() - 10m
```

The inner query computes average per room; the outer query finds the highest room average. To view each room, drop the outer aggregate:

```sql
SELECT "avg_temp"
FROM (
  SELECT MEAN("temperature_c") AS "avg_temp"
  FROM "room_temp"
  GROUP BY "room"
)
WHERE time >= now() - 10m
```

### 8.3. Use a Subquery in Place of HAVING

```sql
SELECT "avg_temp"
FROM (
  SELECT MEAN("temperature_c") AS "avg_temp"
  FROM "room_temp"
  WHERE time >= now() - 10m
  GROUP BY "room"
)
WHERE "avg_temp" > 30
```

Output keeps only room groups whose average temperature exceeds 30. Try moving `temperature_c > 30` into the inner query to observe how the meaning changes: that filters points prior to averaging rather than filtering aggregated results.

### 8.4. Write a One-Off Rollup with SELECT INTO

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
INTO "room_temp_5m"
FROM "room_temp"
WHERE time >= now() - 10m
GROUP BY time(5m), "site", "room"
```

Verify output:

```sql
SELECT *
FROM "room_temp_5m"
WHERE time >= now() - 10m
```

Count destination points:

```sql
SELECT COUNT("mean_temperature_c")
FROM "room_temp_5m"
WHERE time >= now() - 10m
```

Here `GROUP BY time(5m), site, room` preserves both tag dimensions in the target data. Omitting tags from grouping can collapse points previously separated by tags.

### 8.5. Create a CQ for Real-Time Data

```sql
CREATE CONTINUOUS QUERY "cq_room_temp_5m"
ON "influxql_into_lab"
BEGIN
  SELECT MEAN("temperature_c")
  INTO "room_temp_5m_cq"
  FROM "room_temp"
  GROUP BY time(5m), "site", "room"
END
```

Check the definition:

```sql
SHOW CONTINUOUS QUERIES
```

The CQ runs on 5-minute boundaries and processes real-time data. Do not expect the CQ to backfill points inserted before it was created; use `SELECT INTO` to backfill history. When finished with the lab, drop the CQ:

```sql
DROP CONTINUOUS QUERY "cq_room_temp_5m" ON "influxql_into_lab"
```

Measurement `room_temp_5m_cq` persists after dropping the CQ; delete it only if you are sure lab outputs are no longer needed.

## 9. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Parser error on `HAVING` | InfluxQL does not support `HAVING` | Move aggregate into subquery and filter alias in outer query |
| Parser error on `MEAN(field_a - field_b)` | Arithmetic expression placed inside aggregate | Compute difference in subquery, aggregate intermediate field |
| Parser error with two SELECTs inside parentheses | One subquery contains multiple statements | One SELECT per subquery; nest multiple levels if needed |
| Subquery runs slowly | Poorly bounded time range or time filter on suboptimal layer | Place time predicate in outer query per guidance; inspect `EXPLAIN ANALYZE` if available |
| `SELECT INTO` fails on 2.x | InfluxQL compatibility does not support `INTO` | Switch to Flux Task or a dedicated write pipeline |
| Tags turn into fields after INTO | Query did not group by tags to keep | Use `GROUP BY *` or group by required tag keys |
| Destination point count is lower than source | Tags lost, same-identity points merged, or wrong time range/grouping | Check grouping, tag sets, timestamps, and readback |
| CQ produces no immediate output | CQ runs only on scheduled intervals/boundaries | Check `SHOW CONTINUOUS QUERIES`, wait for cycle, or use SELECT INTO to backfill |
| CQ ignores `fill()` | Basic CQ does not support fill for empty intervals | Use advanced CQ or another workflow; do not assume zero |
| CQ exists, yet dashboard stays empty | Dashboard reads wrong measurement/RP or CQ has not crossed boundary yet | Check destination, time, default RP, and execution schedule |
| Query runs on 1.x but fails on Core | InfluxQL 3 has its own feature coverage | Check Core/Enterprise feature support and version |

## 10. Practice Exercises

### Exercise 1 — Computing Difference Before Aggregating

Measurement `power` has two fields `input_kw` and `output_kw`. Write a query computing the average remaining power over the last 30 minutes.

**Answer:**

```sql
SELECT MEAN("net_kw")
FROM (
  SELECT "input_kw" - "output_kw" AS "net_kw"
  FROM "power"
)
WHERE time >= now() - 30m
```

### Exercise 2 — Filtering Aggregate Results

Keep only rooms with 5-minute average humidity above 75%. Why not put `humidity > 75` in the inner query?

**Answer:**

```sql
SELECT "avg_humidity"
FROM (
  SELECT MEAN("humidity_pct") AS "avg_humidity"
  FROM "room_sensor"
  GROUP BY time(5m), "room"
)
WHERE "avg_humidity" > 75
```

Placing `humidity_pct > 75` inside the inner query drops lower points before computing the mean, changing the meaning from filtering windows whose average exceeds the threshold.

### Exercise 3 — Identifying the Bug in a Subquery

What is wrong with the following query?

```sql
SELECT *
FROM (
  SELECT "temperature_c" FROM "room_temp";
  SELECT "humidity_pct" FROM "room_temp"
)
```

**Answer:** A subquery cannot contain multiple SELECT statements. To retrieve two fields from the same measurement, write one SELECT with both fields; for two-step transformations, nest valid subquery levels.

### Exercise 4 — Preserving Tags During INTO

The source has tags `site` and `device`. You want to downsample by 10 minutes and preserve both tags in the target measurement. Write the `GROUP BY` clause.

**Answer:** `GROUP BY time(10m), "site", "device"` or `GROUP BY time(10m), *` when all appropriate tags should be kept. Afterward read back tag keys and target point counts to verify.

### Exercise 5 — Choosing by Product

An InfluxDB 1.x system has a CQ downsampling every 5 minutes. After migrating to InfluxDB OSS 2.x, `CREATE CONTINUOUS QUERY` and `SELECT INTO` fail to run. What must be done?

**Answer:** This is a limit of InfluxQL compatibility. Convert scheduled logic into a Flux Task; convert `SELECT INTO` backfills into Flux scripts/APIs or appropriate pipelines. Keep read-only InfluxQL queries if they fall within the supported subset and DBRP mappings are properly configured.

### Exercise 6 — InfluxDB 3 Core

An application wants to use InfluxQL `SELECT INTO` to create hourly rollups on InfluxDB 3 Core. What mechanism fits?

**Answer:** Do not use 1.x-style `SELECT INTO`/CQs. Use a Processing Engine scheduled plugin (if enabled) to query data and write derived points via the local API, or use an external service querying and writing back via API/clients. Design checkpoints, time ranges, idempotency, and readback checks.

## 11. Checklist Before Using Subqueries or Writing Results

- [ ] Identified product/edition/version, endpoint, and query language.
- [ ] Subquery contains a single SELECT; outer query has SELECT and FROM; intermediate aliases are explicit.
- [ ] Verified inner/outer execution order and difference between filtering points vs. filtering aggregates.
- [ ] Set sensible time bounds; for time-bound subqueries, considered placing time predicates in the outer query.
- [ ] Verified whether direct function nesting is supported or a subquery is required.
- [ ] Before SELECT INTO, verified target database/RP/measurement, time range, and expected point counts.
- [ ] Preserved tags via GROUP BY required tag keys or GROUP BY *.
- [ ] Checked duplicate/overwrite behavior and performed post-write readback.
- [ ] If using CQs, accounted for scheduler, interval, resample, no-data intervals, and fill limits.
- [ ] On 2.x, migrated CQs to Flux Tasks and avoided calling SELECT INTO via InfluxQL compatibility.
- [ ] On 3.x, chose Processing Engine or external pipelines for scheduled transforms; did not assume 1.x CQ/SELECT INTO exist.

## 12. Key Takeaways and References

- **Subqueries** are SELECTs nested inside FROM; InfluxDB runs the inner query before the outer query. Multiple nesting levels are allowed, but never multiple SELECT statements inside one subquery.
- InfluxQL lacks HAVING; subqueries let you filter aggregate results at the outer layer. For time-bound subqueries, InfluxData docs recommend putting time predicates in the outer query to improve performance.
- **SELECT INTO** in InfluxDB 1.x writes query outputs to a target measurement. It is a write operation; verify RP, time range, and tag preservation before running.
- **Continuous Queries** are InfluxDB 1.x's periodic execution feature; basic CQs require a function, INTO, and GROUP BY time(). Real-time CQs do not replace backfills.
- **InfluxDB 2.x:** InfluxQL compatibility supports only read-only SELECT; SELECT INTO and CQs are unsupported. Use Flux Tasks for scheduled processing.
- **InfluxDB 3 Core/Enterprise:** InfluxQL subqueries have documented support, but 1.x CQ/SELECT INTO do not carry over. Use the Processing Engine or external pipelines for scheduled transforms.
- Feature support varies by edition/release; verify the exact product's feature support matrix before migration.

Official documentation:

1. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — subqueries, INTO clause, syntax, and behavior.
2. [InfluxDB 1 OSS — Subqueries / Data exploration](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/) — execution order, nested subqueries, time bounds, and limits.
3. [InfluxDB 1 OSS — INTO clause](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-into-clause) — destination measurement, database/RP, and tag preservation.
4. [InfluxDB 1 OSS — Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/) — basic/advanced CQs, RESAMPLE, schedule, tags, fill, and backfill.
5. [InfluxDB OSS 2.x — Subqueries](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/subqueries/) — subqueries in InfluxQL compatibility and optimizing time bounds.
6. [InfluxDB OSS 2.x — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — supported and unsupported statements, where SELECT INTO is unsupported.
7. [InfluxDB OSS 2.x — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/) — Flux Tasks for scheduled downsampling and writes.
8. [InfluxDB 3 Core — InfluxQL subqueries](https://docs.influxdata.com/influxdb3/core/reference/influxql/subqueries/) — subqueries, nested queries, and time-bound optimization.
9. [InfluxDB 3 Enterprise — InfluxQL subqueries](https://docs.influxdata.com/influxdb3/enterprise/reference/influxql/subqueries/) — subquery support in Enterprise.
10. [InfluxDB 3 Core — Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — write triggers, scheduled triggers, plugin query/write APIs.
11. [InfluxDB 3 Core — Processing Engine Python API](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — querying and writing data from plugins.
12. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — feature matrix evolving by release.
