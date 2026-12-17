# The Role of Flux in InfluxDB 2.x and Its Boundary with InfluxDB 3

> **Chapter:** Flux Basics (2.x)  
> **Scope:** Identify where Flux fits in InfluxDB 2.x, why Flux is the primary query and data-processing language of this generation, how Flux participates in queries, tasks, and monitoring, and what must change when migrating to InfluxDB 3.  
> **Key Message:** Flux continues to be supported in InfluxDB 1.x/2.x in maintenance mode. Flux **is not officially supported in InfluxDB 3**; v3 products use SQL and InfluxQL.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain Flux as a functional scripting language for querying, transforming, and analyzing data; distinguish Flux from line protocol, InfluxQL, and the storage engine.
2. Describe the role of Flux in InfluxDB 2.x: Data Explorer, HTTP query API, CLI/client libraries, scheduled tasks, and monitoring checks.
3. Understand that Flux returns data as a stream of tables and why group keys affect transformation results.
4. Recognize how Flux works with buckets, measurements, tags, fields, and timestamps in the InfluxDB 2.x data model.
5. Choose between Flux and InfluxQL in a 2.x environment based on purpose and compatibility level.
6. Explain maintenance mode status, support scope, and the boundary with InfluxDB 3.
7. Inventory Flux queries/tasks/checks that need conversion and verify results with SQL or InfluxQL when upgrading to v3.

## 2. What Is Flux and What Problem Does It Solve?

Flux is a functional programming language designed for querying, analyzing, and processing time-series data. In InfluxDB 2.x, Flux is the primary language for:

- Selecting data from a bucket and bounding the time range.
- Filtering by measurement, field, tag, or custom conditions.
- Grouping data by device, region, sensor, or other dimensions.
- Computing averages, sums, min/max, percentiles, and statistics over time windows.
- Reshaping data with pivot, map, keep, drop, union, and join.
- Building reusable processing pipelines with variables, functions, packages, and parameters.
- Running scheduled scripts to downsample, detect anomalies, or generate derived data.
- Creating checks to evaluate status and feed notification rules.

Flux is not a data write format. Producers/Telegraf still send points using line protocol or the corresponding output/plugin; Flux reads and processes data already stored in a bucket. Flux is also not a storage engine: storage, indexing, and compaction belong to the InfluxDB engine.

### 2.1. Distinguishing Four Commonly Confused Components

| Component | Role | Example |
|---|---|---|
| **Line protocol** | Format for writing points into InfluxDB | factory_sensor,site=hcm temperature_c=28.6 1735689600000000000 |
| **Flux** | Query and data-transformation language | from(bucket: "sensor_lab") \|> range(start: -1h) |
| **InfluxQL** | SQL-like query language for InfluxDB, providing compatibility support | SELECT MEAN(temperature_c) FROM factory_sensor |
| **Storage/query engine** | Stores data and executes queries inside the product | TSM engine in InfluxDB 2.x |

Flux is a layer for working with data. It does not replace line protocol during ingestion and does not turn InfluxDB 2.x into a general-purpose SQL database management system.

## 3. Where Does Flux Fit in InfluxDB 2.x?

~~~mermaid
flowchart TD
    A["Telegraf / SDK / Producer"] --> B["Write API / Line protocol"]
    B --> C["Bucket in InfluxDB 2.x"]
    C --> D["Flux query engine"]
    D --> E["Data Explorer / Script Editor"]
    D --> F["HTTP Query API / CLI / Client"]
    D --> G["Scheduled Tasks"]
    D --> H["Monitoring Checks"]
    G --> I["Derived Data Bucket"]
    H --> J["Statuses / Notification Rules"]
~~~

Flux participates at multiple points in the data lifecycle:

| InfluxDB 2.x Area | Role of Flux | Output |
|---|---|---|
| Data Explorer | Query Builder generates queries and Script Editor runs Flux scripts | Tables or charts for exploring data |
| HTTP query API | Receives Flux scripts via /api/v2/query | Results in annotated CSV format |
| CLI and client libraries | Executes queries in automation or applications | Integration with analytics pipelines |
| Tasks | Executes Flux scripts on a schedule | Downsampling, transformation, or creating derived data |
| Checks | Evaluates data against conditions and assigns status levels | Status in the system bucket |
| Notification rules | Reads check statuses and sends notifications | Email, endpoint, or configured integration channels |

Flux is a key part of the InfluxDB 2.x experience because it connects interactive querying, processing automation, and monitoring in the same language.

## 4. Why Does Flux Fit the InfluxDB 2.x Bucket Model?

InfluxDB 2.x organizes data into an **organization** and **buckets**. A bucket contains points with a measurement, tag set, field set, and timestamp. Flux uses `from()` to select a bucket, then builds a pipeline to transform the results.

Example sensor data:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5 1735689600000000000
factory_sensor,site=hcm,device=s18 temperature_c=29.1,humidity_pct=60.8 1735689600000000000
factory_sensor,site=hn,device=s21 temperature_c=27.4,humidity_pct=63.2 1735689600000000000
~~~

In Flux, InfluxDB data typically includes the following system columns:

| Column | Meaning |
|---|---|
| _time | Timestamp of the point |
| _measurement | Measurement name |
| _field | Name of the field being represented |
| _value | Value of the field |
| Tag columns | Tag keys such as site, device, host |
| _start, _stop | Time boundaries used in the query |

A point with multiple fields usually appears as multiple rows in a Flux table: each row represents one field/value at the corresponding timestamp and tag set. Therefore, Flux typically processes data as a **long/table stream**, and you can then use `pivot()` to turn fields into separate columns if an application needs wide format.

## 5. Execution Model: Stream of Tables

Flux does not simply return a single flat table. The output of a data source is a **stream of tables**:

- A stream is a collection of zero or more tables.
- Each table has columns and rows.
- Each column has a defined data type.
- The group key defines the columns used to partition data into separate tables.
- Every row in the same table has the same values in the group key columns.

For example, a bucket has data from three devices. After `from()` and `range()`, tables may be partitioned by measurement, field, and tag values. When running `mean()`, Flux computes the average separately within each table. If you need an overall average across devices, you must change the grouping before aggregating.

### 5.1. Pipelines and the Pipe-Forward Operator

The `|>` operator passes the result of the previous step as input to the next step:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> filter(fn: (r) => r.site == "hcm")
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Reading from top to bottom:

1. `from()` selects the bucket.
2. `range()` restricts data to the last hour.
3. `filter()` keeps the measurement to analyze.
4. The next `filter()` keeps the temperature field.
5. The next `filter()` keeps the HCM site.
6. `aggregateWindow()` computes the average over each five-minute window.

The pipeline is easy to read because each step has a clear responsibility. Part of a pipeline can be stored in a variable or function for reuse.

### 5.2. Group Keys Affect Results

For example, to compute the average temperature per site without separating individual devices:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

`group(columns: ["site"])` resets how tables are partitioned. If you omit this step, remaining tags in the group key may cause the calculation to be performed separately per device. This is a common reason why a query returns more results than expected.

## 6. Flux Solves Transformations Beyond Basic Select/Filter Queries

Flux is suitable when data requires multiple ordered processing steps or when the output needs reshaping.

| Need | Common Function / Function Group | Meaning |
|---|---|---|
| Select source | from() | Read a bucket |
| Bound time | range() | Required time bounds for InfluxDB queries |
| Filter data | filter() | Filter by measurement, field, tag, value |
| Select columns | keep(), drop() | Reduce output schema |
| Transform values/columns | map() | Compute or modify records |
| Group | group() | Change group key |
| Aggregate over time | aggregateWindow() | Downsample by window |
| Long to wide | pivot() | Fields become columns |
| Combine data | join package, union() | Combine streams by condition or concatenate rows |
| Sort/select points | sort(), last(), first() | Retrieve ordered results or use selectors |

### 6.1. Reshaping Long Data to Wide with Pivot

A point with `temperature_c` and `humidity_pct` is typically represented as two rows with `_field` and `_value`. If you want each timestamp/device to be a single row containing both fields:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        (r._field == "temperature_c" or r._field == "humidity_pct")
    )
    |> pivot(
        rowKey: ["_time", "site", "device"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
~~~

After `pivot()`, the output can contain `temperature_c` and `humidity_pct` columns instead of the `_field`/`_value` pair. Choose a row key that is sufficient to avoid merging two devices or two timestamps by mistake.

### 6.2. Joining Two Streams

When you need to combine two measurements by time or by tag, Flux provides functions in the `join` package. For example, you can join a temperature stream with a humidity stream on `_time` and `device`.

Things to watch out for with joins:

- Both streams must have compatible group keys; sometimes you need `group()` before joining.
- Duplicate column names must be handled to avoid ambiguity.
- An inner join drops rows without a matching pair; an outer join keeps unmatched rows using default/null values.
- Joining on data with high cardinality or wide time ranges can consume significant memory and time.

Do not use `join` just for dashboard display if the two fields can already be pivoted with `pivot()` from the same source. Choose the simplest transformation that satisfies the requirement.

## 7. Where Is Flux Executed in InfluxDB 2.x?

### 7.1. Data Explorer

Data Explorer has two ways to build queries:

- **Query Builder:** select bucket, time range, measurement, tags, and fields via the UI.
- **Script Editor:** write and run Flux directly; suitable when you need functions, variables, multi-step transformations, or packages.

Query Builder is useful for quick exploration. When logic becomes complex, store scripts in version control and use the CLI/API so they can be reviewed, tested, and deployed repeatably.

### 7.2. HTTP Query API

InfluxDB 2.x accepts Flux through the `POST /api/v2/query` endpoint. A request typically includes:

| Component | Value |
|---|---|
| Method | POST |
| Path | /api/v2/query?org=<ORG> or using orgID |
| Authorization | Token <API_TOKEN> |
| Content-Type | application/vnd.flux |
| Accept | application/csv |
| Body | Flux script as text |

Example:

~~~bash
curl --request POST \
  'http://localhost:8086/api/v2/query?org=plant_lab' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary 'from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")'
~~~

The Query API returns results as **annotated CSV**. Annotation lines such as `#datatype`, `#group`, and `#default` describe column types, group keys, and default values. This is not plain CSV with only a single header row; clients must understand annotations to preserve types and grouping accurately.

### 7.3. CLI and Client Libraries

The CLI can execute Flux scripts directly:

~~~bash
influx query '
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")
'
~~~

Client libraries can send Flux queries, receive annotated CSV, and parse the results into application-language structures. When deploying to production:

- Provide tokens via a secret store or environment variables; do not hard-code them.
- Limit the time range and the number of returned columns.
- Use timeouts/cancellation to prevent hanging queries.
- Control result size; enable gzip compression when results are large and supported by the client.
- Do not build queries by concatenating unvalidated user input strings.

## 8. Flux Tasks: Automating Data Processing in InfluxDB 2.x

Tasks are one of the most important applications of Flux in InfluxDB 2.x. A task runs a script on a schedule to process data periodically, for example:

- Downsampling raw metrics into 5-minute or 1-hour data.
- Generating derived measurements for dashboards.
- Detecting anomalous values.
- Checking conditions and generating statuses.
- Sending data or notifications to other services.

Example task computing the 5-minute average temperature and writing results to another bucket:

~~~flux
option task = {
    name: "factory_temperature_rollup",
    every: 1h,
    offset: 5m,
}

from(bucket: "sensor_lab")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
    |> to(bucket: "sensor_rollups")
~~~

The task runs every hour, queries the corresponding data range, and writes aggregated points to the target bucket. `offset` can delay the schedule so late-arriving data from edge devices has time to arrive.

### 8.1. A Task Is Not a Message Queue

A task runs on a schedule; it does not replace a broker or a transaction log. You need to design for:

- Does the time window read by the task have enough overlap to handle late-arriving data?
- Does re-running the same window create duplicate points or overwrite derived data?
- Does the task finish before the next scheduled run?
- Does the target bucket have an appropriate retention policy?
- Are errors and run histories monitored?

If a task fails to run or runs slowly, raw data in the source bucket may still exist. Check task status/logs and have a replay plan for missed intervals.

## 9. Flux in Monitoring Checks and Notifications

InfluxDB 2.x has a monitoring model consisting of checks, notification rules, and notification endpoints:

1. A check queries data and assigns status levels such as `crit`, `warn`, `info`, `ok`.
2. InfluxDB stores check results in the `statuses` measurement inside the `_monitoring` system bucket.
3. A notification rule reads `statuses` and decides whether to send a notification.
4. A notification endpoint specifies where to send the notification.

Flux provides the query/condition logic for a check. Example illustrating a check evaluating the latest temperature per device:

~~~flux
import "influxdata/influxdb/monitor"

from(bucket: "sensor_lab")
    |> range(start: -5m)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site", "device"])
    |> last()
    |> monitor.check(
        crit: (r) => r._value > 85.0,
        warn: (r) => r._value > 75.0,
        info: (r) => false,
        ok: (r) => r._value <= 75.0,
        messageFn: (r) => "Factory sensor temperature threshold check",
    )
~~~

This is an illustrative query portion; when creating a check in the UI/API, you must select the right check type, organization, notification rule, and endpoint. If the source has null values or no points in the five-minute window, explicitly design stale/missing-data status handling; never assume "no rows" means OK.

## 10. Flux and InfluxQL in InfluxDB 2.x

InfluxDB 2.x supports Flux and provides InfluxQL compatibility APIs. The two languages serve different roles:

| Criterion | Flux | InfluxQL |
|---|---|---|
| Style | Functional pipeline/script | SQL-like statement |
| Data source | Bucket via from() | Database/retention policy via DBRP mapping in 2.x |
| Multi-step transforms | Natural via |> and functions | Mainly via SELECT, WHERE, GROUP BY, subqueries, and functions |
| Join/pivot/logic | Built-in packages and table transformations | More limited, depending on version and compatibility surface |
| Automation in 2.x | Used for Tasks and many monitoring workflows | Mainly used for compatibility queries/reading data |
| Best fit | Complex transformation and processing pipelines in v2 | Reusing v1 queries/clients or simple SQL-like queries |

### 10.1. Why Does InfluxQL in v2 Require DBRP?

InfluxDB 2.x stores data by bucket, whereas InfluxQL was designed for the database + retention policy model. DBRP mapping maps a database/retention policy pair to the corresponding bucket so v1-compatible APIs can query it.

This means a legacy InfluxQL application may need DBRP configuration before working in v2. Do not confuse DBRP mapping with creating an extra bucket or copying data.

### 10.2. Choosing a Language in v2

- Use Flux when you need multi-step transformation pipelines, pivot/join, tasks, or bucket-based query logic.
- Use InfluxQL when maintaining a v1-compatible application with simple SELECT/GROUP BY queries and an existing DBRP mapping.
- Do not build a new system dependent on Flux without documenting a lifecycle plan and migration path, as Flux is currently in maintenance mode.

## 11. Boundary with InfluxDB 3: Flux Is No Longer a Supported Query Language

InfluxDB 3 is a new engine generation with a different storage/query architecture from InfluxDB 2.x. According to current InfluxData documentation:

- InfluxDB 3 supports **SQL and InfluxQL**.
- **Flux is not officially supported on InfluxDB 3 products**.
- InfluxDB Cloud Serverless may still run certain Flux behaviors in some cases, but this is neither officially supported nor optimized for v3; do not design production systems around this incidental capability.
- If migrating to v3 while using Flux queries/tasks, you must convert them to SQL, InfluxQL, or another processing mechanism.

| Capability | InfluxDB 2.x | InfluxDB 3 |
|---|---|---|
| Flux query | Supported | Not officially supported |
| Flux Tasks | Supported | Cannot be carried over directly to v3 |
| InfluxQL | Available via compatibility/DBRP mapping with version limits | Supported |
| SQL | Not a native query language of v2 | Primary query language, based on the v3 SQL engine |
| Query model | Buckets and stream of tables in Flux | Tables/columns and SQL/InfluxQL |
| Monitoring/automation | v2 Flux scripts, tasks, and checks | Uses mechanisms provided by the v3 product or external processing |

### 11.1. What Does Flux Being in Maintenance Mode Mean?

Flux **has not been declared End-of-Life**. InfluxData continues to support Flux for InfluxDB 1.x and 2.x for the foreseeable future, but:

- No new Flux features are being developed.
- Security patches and critical bug fixes continue under the maintenance period.
- InfluxData's new product development focus is on InfluxDB 3 and SQL/InfluxQL.

Therefore, a system running InfluxDB 2.x with Flux does not need to stop or migrate immediately. However, it must be recognized as a maintained technology, and migration costs should be factored into lifecycle planning.

### 11.2. Why Was Flux Not Brought to v3?

InfluxDB 3 is a major rewrite of the storage/query engine focused on ingest performance, compression, query speed, and scalability. InfluxData chose native SQL and continued InfluxQL based on ecosystem demand. Flux was not ported to the v3 architecture.

Consequently, there is no native compatibility mode where you can send a raw Flux script to InfluxDB 3 and expect the v3 query engine to execute it like v2.

## 12. Shifting Mindset from Flux to SQL/InfluxQL

When migrating from v2 to v3, it is not just an endpoint change. You must translate query logic and how data is represented.

### 12.1. Same Problem: 5-Minute Average Temperature

Flux in InfluxDB 2.x:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

SQL in InfluxDB 3 (assuming the measurement is represented as a table and field `temperature_c` is a column):

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS time,
    site,
    device,
    avg(temperature_c) AS mean_temperature_c
FROM factory_sensor
WHERE
    time >= now() - INTERVAL '1 hour'
    AND site = 'hcm'
GROUP BY 1, site, device
ORDER BY 1, site, device;
~~~

InfluxQL in InfluxDB 3:

~~~sql
SELECT
    MEAN("temperature_c")
FROM "factory_sensor"
WHERE
    time >= now() - 1h
    AND "site" = 'hcm'
GROUP BY time(5m), "device"
~~~

These queries share the same business intent, but they are not character-by-character syntax replacements:

- Flux v2 filters fields via `_field` and reads values from `_value`.
- InfluxDB 3 uses a columnar schema; the `temperature_c` field is a column in the table.
- `aggregateWindow()` is expressed via `date_bin()` + aggregate + `GROUP BY` in SQL or `GROUP BY time()` in InfluxQL.
- You must re-verify group dimensions, window boundaries, nulls, and empty window handling.

### 12.2. Concept Mapping Table

| Flux in v2 | SQL in v3 | InfluxQL in v3 |
|---|---|---|
| from(bucket: ...) | FROM table | FROM measurement |
| range(start: ..., stop: ...) | WHERE time >= ... AND time < ... | WHERE time >= ... AND time < ... |
| filter(fn: ...) | WHERE | WHERE |
| group(columns: ...) | GROUP BY or PARTITION BY depending on goal | GROUP BY tag/time |
| aggregateWindow(every: ..., fn: mean) | date_bin() + aggregate + GROUP BY | MEAN() + GROUP BY time() |
| map() | SELECT expressions / CASE / functions | Supported SELECT expressions and functions |
| pivot() | Select field columns directly or SQL reshape | No direct mapping for all cases |
| join package | SQL JOIN | More limited, depending on InfluxQL feature support |
| last() | Selector/query with appropriate ordering and limit | LAST() |
| to(bucket: ...) | Write via write API or appropriate processing mechanism | INTO is not a general option for v3; check write APIs |

This table is a semantic translation guide, not a guarantee that every Flux function has a identically named SQL/InfluxQL counterpart.

## 13. Flux Tasks When Migrating to InfluxDB 3

Flux Tasks cannot have their scripts and schedules carried over verbatim to InfluxDB 3. Categorize each task's purpose first:

| v2 Task Purpose | How to Evaluate When Migrating to v3 |
|---|---|
| Downsample raw data | Benchmark querying raw data directly; v3 performance may reduce rollup storage needs, though cost and latency must be verified |
| Create derived measurements | Rewrite using SQL/InfluxQL and write APIs or external processing |
| Threshold checks/alerting | Use monitoring/alerting supported by the v3 product or an external alerting system |
| Join multi-source data | Rewrite using SQL JOIN or process at the application layer |
| Call HTTP/other services | Move to a scheduler/job or workflow service; do not expect Flux tasks to run on v3 |
| Complex multi-step calculations | Evaluate SQL, Processing Engine if supported by the chosen v3 product, or an application pipeline |

Do not keep a task merely because it already exists. First determine what value the task provides: faster dashboards, reduced retention cost, alerts, or integrating external systems. Some legacy downsampling tasks may no longer be needed if v3 queries raw data fast enough; others remain necessary due to business logic or downstream dependencies.

## 14. Flux Inventory and Migration Process

Before changing engines, compile an inventory across every place that may contain Flux:

1. Queries in Data Explorer and Script Editor.
2. Dashboards/visualizations using Flux queries.
3. Client applications calling `/api/v2/query`.
4. CLI scripts and deployment repositories.
5. Flux Tasks, task schedules, and target buckets.
6. Monitoring checks, notification rules, and endpoints.
7. Custom Flux functions/packages and external data sources outside InfluxDB.

### 14.1. Criticality Classification

| Group | Question |
|---|---|
| Interactive query | Do users require real-time results or current charts? |
| Scheduled task | If the task stops running, which derived data or processes are affected? |
| Alert/check | Are any safety/SLO alerts dependent on this query? |
| Application API | Which applications depend on annotated CSV or the result schema? |
| External integration | Does Flux invoke any HTTP/CSV/external sources? |
| Low-use/obsolete | Can the query/task be retired before migration? |

### 14.2. Conversion and Verification

- Save the original Flux script and sample results before converting.
- Map buckets, measurements, fields, tags, and time ranges to v3 tables/columns.
- Rewrite the logic in SQL/InfluxQL or external processing.
- Compare using identical time ranges, timezones, filters, and groupings.
- Check counts, min/max, mean, nulls, missing intervals, and time window boundaries.
- Compare results per tag/device, not just total row counts.
- Verify dashboards, alerts, and API consumers against the new schema.
- Run in parallel during an evaluation window if possible before cutting over consumers.
- Decommission legacy tasks/checks only after confirming no downstream dependencies remain.

### 14.3. Common Discrepancies During Conversion

| Discrepancy | Cause |
|---|---|
| Different row counts | Flux group key differs from SQL GROUP BY, or pivot alters row shape |
| Different averages | Differences in null handling, field filters, duplicate points, or time windows |
| Shifted timestamps | Different origin/time zone/window boundary |
| Missing tag columns | Incorrect tag/field mapping between the v2 model and v3 table |
| Query returns too much data | Missing time predicate or omitted tag/measurement filter |
| Task writes duplicate data | Job re-runs the same window with non-idempotent write logic |
| Alerts stop working | Check/notification workflow has not been replaced |

## 15. Practice: Identifying the v2/v3 Boundary

### Step 1 — Run Flux on InfluxDB 2.x

~~~bash
influx query '
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")
'
~~~

Results are returned via the CLI. Observe `_time`, `_measurement`, `_field`, `_value`, and tag columns.

### Step 2 — Send Flux via HTTP API v2

~~~bash
curl --request POST \
  'http://localhost:8086/api/v2/query?org=plant_lab' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary 'from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")'
~~~

Observe the annotated CSV and annotation rows. If an application parses CSV, do not ignore `#datatype`/`#group` when those metadata matter.

### Step 3 — Run Equivalent SQL on InfluxDB 3

~~~bash
influxdb3 query --database sensor_lab \
  "SELECT time, site, device, temperature_c
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC
   LIMIT 100"
~~~

InfluxDB 3 Core/Enterprise/Cloud uses SQL and InfluxQL for queries. The command above does not accept a Flux script; SQL must be written against the v3 database's table/column schema.

### Step 4 — Reconcile Results

Compare under the same time range and conditions:

- Number of points/rows per device.
- Min, max, and mean temperature.
- First/last timestamps.
- Whether tag columns were renamed or changed types.
- Missing data and intervals with no points.

Do not treat two queries as equivalent merely because they render similar-looking charts. Always verify schema and aggregation rules.

## 16. Frequently Asked Questions

### Has Flux been discontinued?

No. Flux is in maintenance mode and remains supported for InfluxDB 1.x/2.x for the foreseeable future. There is no new feature development; security patches and critical fixes continue under the maintenance policy.

### Can Flux run in InfluxDB 3?

Flux is not officially supported on InfluxDB 3 products. Some behaviors may still work in Cloud Serverless, but they are neither supported nor optimized; do not rely on them for production.

### Do we need to abandon InfluxDB 2.x immediately because Flux is in maintenance mode?

No. InfluxDB 2 OSS remains a solid choice for workloads that need Flux. Evaluate migration only when there is a specific need for v3 and after inventorying all Flux-dependent queries/tasks/checks.

### What languages does InfluxDB 3 use?

SQL is the primary language; InfluxQL is also supported for InfluxDB v1-style queries. Flux is not officially supported.

### Can a Flux Task be converted into SQL and automatically run in v3?

Translating the query logic to SQL only solves the query part. You must also design a scheduler/job or processing mechanism suitable for the v3 product to replace the legacy task's schedule, retries, state, and notifications.

## 17. Official References

1. [Get started with Flux and InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/get-started/).
2. [Get started querying data with Flux](https://docs.influxdata.com/influxdb/v2/get-started/query/).
3. [Flux data model — streams, tables, columns, rows and group keys](https://docs.influxdata.com/flux/v0/get-started/data-model/).
4. [Execute Flux queries with the InfluxDB v2 API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/).
5. [Annotated CSV returned by Flux queries](https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/).
6. [Get started with InfluxDB tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/).
7. [Monitor data and send alerts in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/monitor-alert/).
8. [Query with InfluxQL in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/influxql/).
9. [The future of Flux — maintenance mode and InfluxDB 3 support](https://docs.influxdata.com/flux/v0/future-of-flux/).
10. [Which InfluxDB 3 should I use? — supported query languages and migration](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
11. [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/).
12. [Aggregate data with SQL in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/).
13. [InfluxDB 3 Core SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).

**Key Takeaway:** Flux is the central query and processing language of InfluxDB 2.x, connecting Data Explorer, API, CLI, tasks, and monitoring over the bucket model. Flux remains supported in v1/v2 but is in maintenance mode. InfluxDB 3 uses SQL and InfluxQL and does not officially support Flux. Therefore, when evaluating an upgrade, inventory all queries, tasks, checks, and consumers depending on Flux, then convert and reconcile the logic before switching engines.
