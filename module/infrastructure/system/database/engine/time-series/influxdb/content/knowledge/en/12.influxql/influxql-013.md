# Multi-Measurement Queries and InfluxQL Data-Joining Limits

> **Chapter:** InfluxQL. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains how to read data from multiple measurements in a single SELECT statement using measurement lists or regex in FROM, how InfluxDB formats the results, and how this differs from a JOIN. The focus is on InfluxQL's limits when correlating related measurements by time/tag, differences across InfluxDB 1.x, OSS 2.x, and 3 Core, and choosing the right tool when data must be combined.

## 1. Objectives and Scope

Monitoring systems typically store telemetry across multiple measurements:

- cpu: CPU utilization per host.
- mem: memory usage per host.
- disk: disk usage per mount point.
- weather: temperature/humidity per sensor.
- alarm_events: alert events per device.

When you need a quick read of both CPU and memory over the same time span, InfluxQL allows certain multi-measurement queries. Yet when you need to pair a CPU sample with a memory sample by matching host/time, or compute cpu_usage / memory_used across two measurements, InfluxQL's limits become decisive.

After this lesson, you will be able to:

1. Write SELECT ... FROM measurement_a, measurement_b and use regex to select a group of measurements.
2. Understand multi-measurement query outputs across InfluxDB generations.
3. Use WHERE, GROUP BY time(), and tag filters without mistaking them for row-level joins.
4. Distinguish multi-measurement reads from relational JOINs.
5. Recognize why matching timestamps or tags do not automatically link two measurements.
6. Choose the right approach when cross-measurement math, correlation, or event joining is required.

**Scope:** focuses on multi-measurement SELECT and InfluxQL's data-joining limits. This lesson does not cover overall schema design, detailed SQL JOIN syntax beyond comparison, or Telegraf pipeline processing.

## 2. Measurement and Series: Two Concepts to Keep Separate

In InfluxDB 1.x/2.x, a measurement is a data group analogous to a table; each measurement has its own fields and tags. A series is defined by a measurement together with its tag set.

Example line protocol:

~~~text
cpu,host=app-01 usage_idle=94.8,usage_user=3.2 1796644800000000000
mem,host=app-01 used_percent=68.4,available=3221225472i 1796644800000000000
disk,host=app-01,path=/var used_percent=72.1 1796644800000000000
~~~

Here:

- There are three measurements: cpu, mem, disk.
- host=app-01 is a shared tag, yet it does not merge the three measurements into one relational table.
- usage_idle, usage_user, used_percent, and available are fields belonging to their respective measurements.
- Matching timestamps indicate identical write times; they are not foreign keys automatically linking points.

A database may store related metrics for the same host at the exact same timestamp, yet InfluxQL still treats them as separate measurements. Combining them into a single record requires a language/mechanism capable of joining or pre-merged ingestion.

## 3. Reading Multiple Measurements with a List in FROM

### 3.1. Syntax

InfluxQL allows listing multiple measurements separated by commas:

~~~sql
SELECT *
FROM "cpu", "mem"
WHERE time >= now() - 1h
~~~

In InfluxDB 1.x and OSS 2.x InfluxQL compatibility, this reads multiple measurements within a single statement. Official examples show results split into separate result groups named after each measurement, such as Name: cpu and Name: mem.

### 3.2. Example with Different Metrics

~~~sql
SELECT *
FROM "cpu", "mem", "disk"
WHERE time >= now() - 30m
~~~

Output may contain:

- The cpu group with fields like usage_idle, usage_user.
- The mem group with used_percent, available.
- The disk group with used_percent and tag path.

In 1.x/2.x TSM, these groups return separately by measurement/series. One statement lets a client fetch multiple sources in one request, yet data remains unjoined by host and time.

### 3.3. Selecting Only Needed Fields

~~~sql
SELECT "usage_idle", "host"
FROM "cpu"
WHERE time >= now() - 15m
  AND "host" = 'app-01'
~~~

Querying the other measurement in a separate statement:

~~~sql
SELECT "used_percent", "host"
FROM "mem"
WHERE time >= now() - 15m
  AND "host" = 'app-01'
~~~

If the goal is viewing both series, a FROM list works; if the goal is computing across two fields in two measurements, that syntax is insufficient.

### 3.4. Field Names Not Present in Every Measurement

~~~sql
SELECT "usage_idle", "used_percent"
FROM "cpu", "mem"
WHERE time >= now() - 1h
~~~

usage_idle belongs to cpu, while used_percent belongs to mem. In TSM output, each measurement still forms its own result group; a field absent from a measurement creates neither a join nor substituted values. Do not read this statement as a joined SQL table aligning two columns by host/time.

## 4. Selecting Measurements with Regular Expressions

### 4.1. FROM Regex

When reading a group of measurements following a naming convention, InfluxQL supports regex in FROM:

~~~sql
SELECT *
FROM /^sensor_.*/
WHERE time >= now() - 1h
~~~

This example selects measurements whose names start with sensor_. Regex follows Go/RE2 syntax per InfluxQL docs.

### 4.2. Grouping Multiple Measurements by Prefix

~~~sql
SELECT *
FROM /^(cpu|mem|disk)$/
WHERE time >= now() - 30m
~~~

This regex selects the exact measurements cpu, mem, and disk. When the list is fixed and short, listing explicit measurement names is easier to read and avoids regex matching overhead.

### 4.3. Regex Is Not a JOIN

~~~sql
SELECT MEAN("used_percent")
FROM /^mem_.*/
WHERE time >= now() - 1h
GROUP BY time(5m), "host"
~~~

The query computes means for regex-matched measurements per measurement/series as supported by the engine; it does not combine field used_percent with fields from other measurements. Regex merely expands the source list in FROM.

Regex matching costs more than exact names. Avoid overly broad regexes on databases with many measurements when only a few specific sources are needed.

## 5. WHERE and GROUP BY When FROM Lists Multiple Measurements

### 5.1. WHERE time Applies a Shared Query Scope

~~~sql
SELECT *
FROM "cpu", "mem"
WHERE time >= now() - 1h
  AND time < now()
~~~

The time predicate bounds data across selected sources. It is necessary to prevent unbounded scans, yet it does not align two measurements into a single row.

### 5.2. Tag Filters Apply Only to Measurements Carrying That Tag

~~~sql
SELECT *
FROM "cpu", "mem", "disk"
WHERE time >= now() - 1h
  AND "host" = 'app-01'
~~~

If all three measurements carry tag host, the filter narrows each source by host. If measurement disk uses tag node or mount instead, the host predicate cannot infer equivalence automatically. Standardize tag names at write time or query sources with differing schemas separately.

### 5.3. GROUP BY time() Does Not Merge Across Measurements

~~~sql
SELECT MEAN("usage_idle")
FROM "cpu", "mem"
WHERE time >= now() - 1h
GROUP BY time(5m), "host"
~~~

GROUP BY time(5m), host groups queried series by time window and tag. It performs no join between cpu and mem and creates no row holding both usage_idle and used_percent.

In 1.x/2.x TSM, aggregate results remain separated by measurement/series. If a field does not exist in one measurement, that measurement provides no field values to compute.

### 5.4. Do Not Mix Aggregates and Raw Fields in the Same SELECT

InfluxQL does not permit mixing aggregate functions with non-aggregated field expressions in the same SELECT like general SQL:

~~~sql
-- Invalid example
SELECT MEAN("usage_idle"), "used_percent"
FROM "cpu", "mem"
GROUP BY time(5m)
~~~

Even when fields reside in the same measurement, queries must follow InfluxQL's aggregation rules. When fields reside in different measurements, cross-measurement limits make such combinations even more impossible via FROM lists.

## 6. Multi-Measurement Output Differs by Generation

### 6.1. InfluxDB 1.x (TSM)

Example:

~~~sql
SELECT *
FROM "h2o_feet", "h2o_pH"
~~~

1.x documentation shows results split into separate groups:

~~~text
Name: h2o_feet
time                  location       water_level
2019-08-17T00:00:00Z  santa_monica   2.064

Name: h2o_pH
time                  location       pH
2019-08-17T00:00:00Z  coyote_creek   7.00
~~~

The client receives multiple result groups. Points sharing a timestamp still stay in their respective measurement groups; InfluxQL does not merge two rows into one row containing both water_level and pH.

### 6.2. InfluxDB OSS 2.x via InfluxQL Compatibility

OSS 2.x supports InfluxQL via the compatibility API and DBRP mappings. OSS 2.x SELECT docs also define FROM measurement,measurement and illustrate multiple result groups per measurement.

Example:

~~~sql
SELECT *
FROM "temperature", "humidity"
WHERE time >= now() - 1h
~~~

This requires the measurements to belong to the database/retention policy mapped via the corresponding DBRP. Do not confuse bucket names with database/RP names; wrong mappings cause queries to miss sources or read the wrong place.

One OSS 2.x FAQ page mentions that InfluxQL does not support querying across multiple measurements. That restriction means **no relational joining of data across measurements**: official SELECT docs still document comma-separated measurements in FROM returning separate result groups per source. When relying on a specific client/edition/compatibility layer, test the behavior of your exact endpoint.

### 6.3. InfluxDB 3 Core

InfluxDB 3 Core continues supporting InfluxQL. Core docs illustrate:

~~~sql
SELECT *
FROM home, weather
~~~

Core examples return a single result table with columns drawn from the measurements; columns absent in one measurement have no values in that measurement's rows. That presentation differs from 1.x/2.x TSM result groups.

The core principle stays unchanged: FROM home, weather is a multi-measurement read. It is not JOIN ... ON ..., does not align rows by time/room/sensor, and creates no key relationship between measurements.

### 6.4. Comparison Table

| Capability | InfluxDB 1.x | OSS 2.x InfluxQL compatibility | InfluxDB 3 Core InfluxQL |
| --- | --- | --- | --- |
| FROM listing multiple measurements | Yes | Yes in SELECT reference | Yes |
| FROM regex selecting multiple measurements | Yes | Yes | Yes |
| Reading multiple sources in one statement | Yes | Yes | Yes |
| Typical output format in docs | Multiple result groups per measurement | Multiple result groups per measurement | Core examples return one result table with combined columns |
| JOIN by time/tag | No | No in InfluxQL | No in InfluxQL |
| Cross-measurement math/grouping | No | No in InfluxQL | No in InfluxQL |
| JOIN via SQL | No equivalent SQL engine | Not via InfluxQL; Flux supports join | Available in Core SQL |

Exact return formats also depend on the query API/CLI and client. Applications should parse the real response schema rather than assuming every version emits a single flat table.

## 7. Multi-Measurement SELECT Is Not a JOIN

### 7.1. Comparing the Two Operations

| Characteristic | InfluxQL FROM m1, m2 | Relational JOIN |
| --- | --- | --- |
| Reads data from multiple sources | Yes | Yes |
| Matches rows by an ON condition | No | Yes |
| Aligns by timestamp and tags | Not automatically | Explicitly definable |
| Combines columns from both sources into one row by key | Not InfluxQL semantics | Yes |
| Inner/left/right/full join | No | Engine-dependent |
| Direct arithmetic across fields in two measurements | No | Possible after joining |

Example of two measurements with identical time and host:

~~~text
cpu,host=app-01 usage_user=3.2 1796644800000000000
mem,host=app-01 used_percent=68.4 1796644800000000000
~~~

A multi-measurement query reads both sources without fusing them into one point. Matching time and host do not create JOIN ON cpu.time = mem.time AND cpu.host = mem.host.

### 7.2. Cross-Measurement Expressions Cannot Be Written

Example wanting the ratio of CPU user to memory:

~~~sql
-- This idea is not supported by InfluxQL:
SELECT "cpu"."usage_user" / "mem"."used_percent"
FROM "cpu", "mem"
~~~

InfluxQL has no table-alias field qualification syntax like SQL, no JOIN, and does not combine records before evaluating arithmetic.

### 7.3. GROUP BY Cannot Create a Join Key

~~~sql
SELECT MEAN("usage_user"), MEAN("used_percent")
FROM "cpu", "mem"
WHERE time >= now() - 1h
GROUP BY time(5m), "host"
~~~

Do not interpret this statement as producing one row per host containing both means. GROUP BY in InfluxQL partitions series by tags and time windows; it does not merge aggregate outputs across two measurements.

## 8. Subqueries: Useful, Yet Not a Replacement for JOIN

InfluxQL supports subqueries—an inner query inside the outer query's FROM. Example computing the mean of an expression built from two fields in the **same measurement**:

~~~sql
SELECT MEAN("net_delta")
FROM (
  SELECT "bytes_sent" - "bytes_recv" AS "net_delta"
  FROM "network"
  WHERE time >= now() - 1h
)
~~~

The inner query creates `net_delta`; the outer query aggregates it. This transforms within a single measurement stream, rather than joining two separate measurements.

Do not confuse:

- **Subquery:** querying the result of another query.
- **JOIN:** pairing rows from two sources based on key conditions.
- **Multi-measurement FROM:** reading multiple measurements in one query without defining join relationships.

If a join is needed, nesting multiple subqueries in FROM will not manufacture ON syntax or join semantics that InfluxQL lacks.

## 9. Other Limitations When Reading Multiple Measurements

### 9.1. Heterogeneous Schemas

Measurement cpu has usage_idle while mem has used_percent; even identically named fields across two measurements may carry different meanings or units. When reading multiple sources, check schemas and units rather than relying on field names alone.

### 9.2. Inconsistent Tag Keys

One measurement uses host, another uses node. `WHERE host='app-01'` does not filter a measurement that only has tag node. For consistent filtering/joining, standardize tag names in producers or transform outside InfluxQL.

### 9.3. Different Sampling Rates and Timestamps

CPU may write every 10 seconds, memory every 60 seconds, and events whenever they occur. Even when two measurements share host, matching timestamps are not guaranteed. InfluxQL does not automatically interpolate, perform nearest-neighbor joins, or align across windows when reading multiple measurements.

### 9.4. Different Field Types

Fields sharing a name across measurements but having different data types can complicate client parsing or cause format conflicts. Verify field types before feeding multi-source results into one application.

### 9.5. Regex and Overly Broad Scopes

`FROM /.*/` can read every measurement in the database. Combining `SELECT *` with a large time range can produce huge numbers of series/result groups and massive payloads. Use broad regexes only when truly necessary; restrict time range, fields, and sources.

### 9.6. Do Not Use OR for Disjoint Time Ranges

InfluxQL does not support `OR` across multiple time range conditions like standard SQL; queries may return empty. When disjoint spans are needed, run separate queries or use a query language that supports it.

## 10. Alternatives When Data Must Be Combined

### 10.1. InfluxDB OSS 2.x: Use Flux Join

Flux supports joining streams from different measurements/buckets. Example with two measurements sharing field structure and tag host:

~~~flux
cpuData =
  from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
      r._measurement == "cpu" and r._field == "usage_user"
    )

memData =
  from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
      r._measurement == "mem" and r._field == "used_percent"
    )

join(
  tables: {cpu: cpuData, mem: memData},
  on: ["_time", "host"]
)
~~~

This join requires compatible key columns across both streams. If sampling cadences differ, exact timestamp equality may fail to match; window/aggregate or align streams before joining. Flux applies only to InfluxDB deployments supporting Flux such as OSS 2.x; **InfluxDB 3 Core does not support Flux**.

### 10.2. InfluxDB 3 Core: Use SQL JOIN

InfluxDB 3 Core provides an SQL engine supporting INNER, LEFT, RIGHT, and FULL OUTER JOIN. Example joining temperature readings with alert events by sensor and timestamp:

~~~sql
SELECT
  t.time,
  t.sensor,
  t.temperature_c,
  a.severity,
  a.message
FROM temperature AS t
LEFT JOIN alarm_events AS a
  ON t.time = a.time
 AND t.sensor = a.sensor
WHERE t.time >= now() - INTERVAL '1 hour'
ORDER BY t.time;
~~~

This is a true relational join: the ON condition defines how rows match. If either table has duplicate rows for the same time + sensor key, results can multiply (many-to-many); check key uniqueness or aggregate prior to joining.

Do not use SQL JOIN syntax inside InfluxQL. Select `sql` as the query language when calling Core's query API/CLI.

### 10.3. Co-Locate Data in Producers or Pipelines

If two metrics are always emitted together and must be read as a single record, write related fields into the same measurement with identical tag sets and timestamps:

~~~text
host_metrics,host=app-01 usage_user=3.2,mem_used_percent=68.4 1796644800000000000
~~~

This fits only when both values share event semantics, cadence, and lifecycle. When frequencies or owners differ, keep separate measurements and join in a layer that supports joins.

Another option is materializing a derived measurement from an application, task, or external pipeline after joining/aligning; clearly record provenance and calculation times so consumers distinguish raw data from derived data.

### 10.4. Solution Selection Table

| Need | InfluxDB 1.x | OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Read multiple measurements, view separate outputs | InfluxQL comma-FROM/regex | InfluxQL comma-FROM/regex | InfluxQL comma-FROM/regex |
| Join by time/tag | External app/pipeline; TICKscript has limits | Flux join or app | SQL JOIN |
| Cross-measurement arithmetic | Pre-processing or app | Flux/app | SQL JOIN then compute |
| Read a measurement set by prefix | InfluxQL regex FROM | InfluxQL regex FROM | InfluxQL regex FROM or SQL |
| Normalize into one point | Write from producer/pipeline | Write from producer/task/pipeline | Write from producer/Processing Engine/SQL workflow |

## 11. Lab: Distinguishing Multi-Source Reads from JOIN

### 11.1. Prerequisites

Use a test database containing two measurements:

- cpu: tag host, fields usage_user, usage_idle.
- mem: tag host, field used_percent.

Both measurements should share a few identical timestamps for visual verification. Only run read queries; no writes or deletions are needed in this lab.

### 11.2. Step 1 — Read Each Measurement Individually

~~~sql
SELECT "usage_user", "host"
FROM "cpu"
WHERE time >= now() - 30m
~~~

~~~sql
SELECT "used_percent", "host"
FROM "mem"
WHERE time >= now() - 30m
~~~

Record schema, cadence, and timestamps for each source.

### 11.3. Step 2 — Read Two Measurements in One Statement

~~~sql
SELECT *
FROM "cpu", "mem"
WHERE time >= now() - 30m
~~~

Observe result groups/rows per version. Check whether CPU and memory appear in the same row aligned by host/time. On 1.x/2.x TSM, documented outputs are separate groups by measurement; on Core, example output may appear in one wide table with combined columns.

### 11.4. Step 3 — Try Regex FROM

~~~sql
SELECT *
FROM /^(cpu|mem)$/
WHERE time >= now() - 30m
~~~

Compare with the explicit measurement list. Regex selects by naming pattern; it does not perform a join.

### 11.5. Step 4 — Verify Join Limitations

Ask: can you directly compute usage_user / used_percent across two measurements in InfluxQL? No. `FROM cpu, mem` provides no aliases/ON clauses and does not join rows.

If running on OSS 2.x, perform the join in Flux on keys `_time` and `host`. If running on 3 Core, perform an SQL JOIN. Compare row counts and nulls/mismatches when timestamps are misaligned.

### 11.6. Completion Criteria

- Write comma-FROM and regex-FROM queries.
- Explain how multi-source outputs differ between 1.x/2.x TSM and Core.
- Demonstrate that matching timestamps/tags do not automatically create a JOIN.
- Choose Flux (OSS 2.x), SQL JOIN (3 Core), or external processing when joining is required.

## 12. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Only one measurement appears | The other measurement has no points in range or regex missed it | Query each measurement individually, verify name and time range |
| Output splits into separate groups | TSM result-group behavior | Process each group in the client; do not expect a join |
| One measurement shows blank columns | That measurement lacks the corresponding field | Inspect schema separately and check field keys |
| WHERE host filters out data unexpectedly | One source uses a different tag or lacks tag host | Standardize tags or query separately |
| GROUP BY time does not put both fields in one row | GROUP BY is not a JOIN | Use Flux/SQL JOIN or ingest pre-merged data |
| Regex query is slow | Regex matches too many measurements | Use an explicit name list and time predicate |
| Core returns unified table with no merged rows | Multi-measurement SELECT has no ON condition | Write an SQL JOIN |
| Flux join produces no output | Timestamps/tag keys do not match exactly or schemas differ | Verify keys, window, and align streams |
| SQL JOIN explodes row count | Join keys are not unique on one or both sides | Aggregate/deduplicate by keys before joining |
| InfluxQL query rejected in Core | Uses unsupported InfluxQL feature | Check feature support; switch to SQL if appropriate |

## 13. Checklist Before Writing Multi-Measurement Queries

- [ ] Identified InfluxDB 1.x, OSS 2.x, or 3 Core.
- [ ] Confirmed measurements share the same database/DBRP context.
- [ ] Used explicit measurement names for small lists; regex when clear naming rules exist.
- [ ] Included a time predicate to bound data.
- [ ] Selected required fields instead of SELECT * if payloads are large.
- [ ] Checked whether tag keys and field keys match across measurements.
- [ ] Did not assume matching tags/timestamps automatically JOIN.
- [ ] Did not attempt cross-measurement arithmetic in InfluxQL.
- [ ] Understood how the client renders result groups/result tables per version.
- [ ] Used Flux join for OSS 2.x when streams must be combined.
- [ ] Used SQL JOIN for InfluxDB 3 Core when tables must be joined.
- [ ] Verified join key uniqueness and handled misaligned timestamps.

## 14. Official References

- [InfluxDB 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): multi-measurement FROM syntax, result group examples, and regex.
- [InfluxDB 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/): limits on cross-measurement math/grouping and JOIN.
- [InfluxDB OSS 2.x — SELECT statement](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/select/): multi-measurement FROM and output examples.
- [InfluxDB OSS 2.x — FAQ](https://docs.influxdata.com/influxdb/v2/reference/faq/): limitations when querying/combining multiple measurements with InfluxQL.
- [InfluxDB OSS 2.x — Flux vs InfluxQL](https://docs.influxdata.com/influxdb/v2/reference/flux/flux-vs-influxql/): tasks supported by Flux such as joins and cross-measurement math.
- [InfluxDB 3 Core — InfluxQL SELECT statement](https://docs.influxdata.com/influxdb3/core/reference/influxql/select/): multi-measurement/subquery FROM and Core examples.
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL and InfluxQL, language limits, and query selection.
- [InfluxDB 3 Core — SQL JOIN clause](https://docs.influxdata.com/influxdb3/core/reference/sql/join/): INNER/LEFT/RIGHT/FULL JOIN and ON conditions.
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): SQL capabilities, including multi-table JOINs.

**Key takeaway:** `FROM m1, m2` lets one InfluxQL query read from multiple measurements; regex selects measurements by name. Neither creates a row-level join. To align by time/tag, compute across sources, or merge fields from multiple measurements into one row, use a tool with JOIN support (Flux on OSS 2.x, SQL on InfluxDB 3 Core) or prepare unified points in the producer/pipeline.
