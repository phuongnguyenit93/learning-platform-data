# Designing Tag Sets, Key Ordering, and Column Changes by InfluxDB 3 Version

> **Chapter:** Schema Design  
> **Module Scope:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; choosing tags, fields, and timestamps; distinguishing InfluxDB generations; Telegraf collection, retention, alerting, and operational optimization.

## 1. Why Does Upfront Tag Design Matter More Than a Column Name?

A building monitoring system receives temperature and humidity from many sensors. Dashboards routinely ask:

1. "Within **site** `hn`, what is the average temperature of **each room** over the last 15 minutes?"
2. "Has sensor `s1` sent data in the past 3 minutes?"
3. "Which zone's devices are abnormally hot, and what firmware are they running?"

If data is ingested ad hoc, operators may still draw initial charts, only to hit overly wide tables, lots of `NULL` values, poor filtering performance, or an inability to rename or retype columns already in use. **InfluxDB 3 uses schema-on-write** by default, yet decisions around tag ordering and column types are persisted and do not automatically adapt to queries introduced later.

In InfluxDB 3 **Core** and **Enterprise**, the model is:

```mermaid
flowchart LR
    A["Database: building"] --> B["Table: sensor_env"]
    B --> C["Tag columns: site, room, device"]
    B --> D["Field columns: temperature_c, humidity_pct"]
    B --> E["Time: UTC timestamp"]
    C --> F["Primary key / sorting"]
    E --> F
    D --> G["Aggregation / alert"]
    F --> G
```

Terminology differences to keep clear:

| InfluxDB 1.x/2.x (TSM) | InfluxDB 3 Core/Enterprise | Meaning When Migrating |
| --- | --- | --- |
| Database/retention policy (1.x) or bucket (2.x) | **Database** | Storage container; retention policies must still be verified per product |
| Measurement | **Table** | Group of points sharing a common data structure |
| Tag key/value | **Tag column**, string value | Point identifier participating in physical ordering |
| Field key/value | **Field column**, explicitly typed | Measured values, aggregatable data |
| Timestamp | **time** column | Observation time; part of the primary key |

The goal of this lesson is to design an **intentional tag set**, choose **key ordering aligned with frequent queries**, understand that **columns can be added but existing ones cannot be arbitrarily altered**, and plan safe **schema evolution** per InfluxDB 3 variant/version.

## 2. Going from Business Questions to a Minimal Tag Set

Consider points representing a sensor reading:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
sensor_env,site=hn,room=A,device=s2 temperature_c=25.0,humidity_pct=60.0 1735689600000000000
sensor_env,site=hn,room=B,device=s3 temperature_c=27.5,humidity_pct=57.0 1735689600000000000
```

Timestamp `1735689600000000000` is `2025-01-01T00:00:00Z` at `ns` precision; when testing on a system with short retention, replace it with a recent timestamp within the retained window. Here:

- **`sensor_env`** is the measurement in line protocol, which becomes a table in InfluxDB 3.
- **`site`, `room`, `device`** are tags for filtering and identifying the source.
- **`temperature_c`, `humidity_pct`** are float fields for calculations.
- **`time`** is the reading timestamp; the time column always has a value.

The **tag set** of the first line is `{site=hn, room=A, device=s1}`. Within the same table, **point primary key = tag set + timestamp**. The second line differs in tag `device`, so it is a distinct point even with the same timestamp. If `device` were omitted and two sensors in the same room wrote at the same time, they would **collide on point key**, causing fields to merge and overlapping field values to behave non-deterministically in InfluxDB 3.

### 2.1. What Goes into Tags vs. Fields?

| Attribute | Recommendation | Why? |
| --- | --- | --- |
| `site` | Tag | Frequently filtered by site, stable across measurements |
| `room` | Tag | Frequently grouped/filtered by room; directly drives dashboards |
| `device` | Tag | Separates two devices in the same site/room/time; freshness queries per source |
| `temperature_c` | Float field | Continuously changing value needing `AVG`/`MAX` |
| `humidity_pct` | Float field | Measurement; not part of identity |
| `battery_pct` | Integer or float field, consistent from the start | Measured status needing min/avg |
| `firmware_version` | String field if display-only; tag if routinely filtered/grouped | Weigh query patterns vs. churn |
| Unique `request_id` per HTTP request | Usually should not be a tag | Using it as a tag bloats keys, breaks retry idempotency, and adds noise to queries |
| Observation `timestamp` | `time` column | Preserve event time; never embed in table/field names |

**Do not confuse "high cardinality is supported" with "every extra tag is free."** InfluxDB 3 does not use TSM's cardinality index mechanism and handles far larger tag-value/series counts; however, **many tag keys** widen the primary key, increasing sorting, memory, and processing cost and complicating the schema. You must also factor in query and retention costs at large scale. Conversely, on 1.x/2.x TSM, highly unique tag values directly increase series cardinality and index overhead.

### 2.2. One Column Should Not Pack Multiple Attributes

Hard-to-query design:

```text
sensor_env,sensor=hn-A-s1 temperature_c=24.5 1735689600000000000
```

To fetch all sensors at site `hn`, you must split the `sensor` string or use `LIKE`. Better:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5 1735689600000000000
```

The SQL is simple and clear:

```sql
SELECT room, AVG(temperature_c) AS avg_temperature_c
FROM sensor_env
WHERE time >= NOW() - INTERVAL '15 minutes'
  AND site = 'hn'
GROUP BY room
ORDER BY room;
```

The query uses `site`/`room` columns directly—no decoding of a composite `hn-A-s1` value.

## 3. "Key Order" in InfluxDB 3: Three Distinct Concepts

When discussing "tag order," distinguish **logical identity**, **physical primary-key order**, and **display order in SELECT**. They are related but not interchangeable.

### 3.1. Logical Tag Set: Writing Pairs in Different Order Does Not Change Identity

The following two line protocol lines share the **same table, same tag set, and same timestamp**, hence the **same logical key**:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5 1735689600000000000
sensor_env,device=s1,room=A,site=hn temperature_c=24.5 1735689600000000000
```

Reordering tags on a later write **does not** turn an observation into a different point. In InfluxDB 3, points sharing a primary key can merge fields; if different values are sent for the same field/point, **there is no "last-write-wins" guarantee**. Thus, do not reorder tags to version an event.

### 3.2. Physical Primary Key: Tag Order at **Table Creation** Matters

InfluxDB 3 Core/Enterprise uses a primary key consisting of an **ordered list of tag columns followed by `time`** to organize and sort data, where metadata from the **first write to a new table** fixes tag ordering. If the table is pre-created via admin command, the order in `--tags` sets that order. InfluxData docs recommend ordering tags **by query priority**:

```text
Example dominant queries:
 WHERE site = 'hn' AND room = 'A'         (very frequent)
 WHERE site = 'hn' AND device = 's1'       (frequent)
 WHERE device = 's1'                      (less frequent)

Expected tag order: site,room,device
Physical primary key: (site, room, device, time)
```

Accordingly, points sharing `site`/`room` are grouped closer together, reducing the data scanned for matching predicates. This is a **layout optimization guideline**, not a guarantee that every `WHERE site = ...` query outperforms all other orderings: query planner, data size, file count, selectivity, and time predicates all influence performance.

Before a table exists, lock down tag order before letting multiple writers ingest concurrently. If collector A writes `device,room,site` first, the table may lock in an order poorly suited for site/room aggregations. **Sending later points as `site,room,device` will not re-sort the existing primary key.**

**Once a table exists:** the initial tag column order **cannot be changed directly** by altering line protocol or running `update table`. Newly added tag columns are appended to the **end of the sort order**, rather than inserted at the front just because a key is important. If a key order truly must be redesigned, create a new table and perform a verified migration.

> **Generational difference:** InfluxDB 1.x/2.x TSM line protocol docs often advise sorting tag keys **alphabetically** to optimize writes. For InfluxDB 3 Core/Enterprise, schema design guidance prioritizes **ordering tags by critical query predicates** at table creation. Do not mechanically apply the TSM rule to an uninitialized InfluxDB 3 table.

### 3.3. SQL `ORDER BY` Controls **Result** Order, Not Storage Keys

```sql
SELECT time, site, room, device, temperature_c
FROM sensor_env
WHERE site = 'hn' AND room = 'A'
ORDER BY time DESC
LIMIT 10;
```

`ORDER BY time DESC` only sorts returned rows. Likewise, reordering columns in `SELECT` does not alter physical primary-key order. Do not expect `SELECT device,site,room ...` to "fix" an already established tag order.

## 4. Creating a Table with Intentional Key Ordering

In InfluxDB 3 Core, tables can be auto-created on the first line protocol write (**implicit schema**) or pre-created via admin CLI. Pre-creation fits when you want to lock tag order, enforce field types, and avoid ordering races among multiple writers.

InfluxDB 3 Core/Enterprise CLI example (assuming database `building` exists and the token has admin rights):

```bash
influxdb3 create table \
  --database building \
  --tags site,room,device \
  --fields temperature_c:float64,humidity_pct:float64 \
  --token "$INFLUX_TOKEN" \
  sensor_env
```

This declares table `sensor_env` with tags ordered `site → room → device` and two `float64` fields. `create table` requires at least one tag column and can omit initial fields; fields can be added later. If relying on auto-creation on first write, send a **controlled initialization point** with the approved tag order—or prefer explicit creation above to avoid "first writer wins the order."

A point conforming to the schema above:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
```

*Note:* the epoch in the example uses nanoseconds. InfluxDB 3's native write API can auto-detect precision from timestamp magnitude; **specify precision explicitly** when clients/sources expect a specific unit rather than assuming all APIs share one default. Tokens and database names in examples are illustrative placeholders with no real credentials.

### Inspecting Metadata and Existing Columns

InfluxDB 3 Core/Enterprise supports SQL schema inspection via:

```sql
SHOW TABLES;
SHOW COLUMNS IN sensor_env;
```

Or using `information_schema`:

```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'sensor_env'
ORDER BY column_name;
```

This checks **which columns exist and their data types**, yet a list sorted by `ORDER BY column_name` **does not prove the physical primary key** uses that order. The official primary-key order should be documented in the schema specification and created intentionally upfront; never mistake `SHOW COLUMNS` display order for physical data sorting.

## 5. Design Homogeneous Tables and Avoid Wide, Sparse Schemas

An InfluxDB 3 table can hold many tag and field columns, yet when most rows lack values for most columns, a **sparse schema** results. In SQL, fields omitted from a point appear as `NULL` for those rows. Overly wide tables (**wide schema**) increase write, storage, and query overhead.

Example sparse structure from mixing unrelated data types:

```text
telemetry,site=hn,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
telemetry,site=hn,device=router1 interface_rx_bytes=1200i 1735689600000000000
telemetry,site=hn,device=server1 cpu_usage_pct=35.5 1735689600000000000
```

When querying, most of `temperature_c`, `interface_rx_bytes`, and `cpu_usage_pct` will be `NULL` on non-matching rows; the more disparate systems a table combines, the worse this gets.

More maintainable design:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
net_interface,site=hn,device=router1 interface_rx_bytes=1200i 1735689600000000000
host_cpu,site=hn,device=server1 cpu_usage_pct=35.5 1735689600000000000
```

Each table has a **homogeneous set of tags/fields** and dedicated query patterns. Do not arbitrarily split every device into its own table—that explodes table counts; split by **measurement type/structure**. In InfluxDB 3 Core, admin docs state a default limit of **500 total columns per table, including the `time` column**; limits and configurability vary by product/version, so check your running deployment. Avoid designing 499 fields merely because the technical limit permits it.

Note that tag values **can be `NULL`** for a row, and a point still needs at least one field value. For example, after adding a `zone` tag, older rows may have `zone=NULL`; do not replace `NULL` with `"unknown"` if the domain distinguishes unknown from an explicitly reported value. `NULL` tags do not participate in the tag set of that point's primary key, so **providing or omitting a new tag can affect point identity for new points**.

## 6. Column Changes in InfluxDB 3: Additive Only, Not Arbitrarily Editable

An InfluxDB 3 table stores metadata for **column names** and **column types** (tag, field, and field data type). Once a table has a schema, column changes are **additive**:

| Operation | InfluxDB 3 Core | InfluxDB 3 Enterprise | Consequence |
| --- | --- | --- | --- |
| Add a new **field**, e.g., `co2_ppm` | Yes, via implicit write or `update table` | Yes, per selected schema mode | Older rows have `NULL` in the new column |
| Add a new **tag**, e.g., `zone` | Yes | Yes, per selected schema mode | New tag goes at the **end** of key order; older rows are typically `NULL` |
| Change `temperature_c` field type from `float64` to `int64` | No | No | Writes with wrong type are rejected |
| Convert existing field `device` to a tag `device` with the same name | No | No | Column type conflict |
| Rename `device` to `sensor_id` in place | No | No | Requires table redesign/migration |
| Drop a column from table schema | No via `update table` | No via `update table` | Use a new table when removal is truly required |
| Reorder `site,room,device` to `device,site,room` | No | No | Create a new table with the desired layout |

You cannot have both a **tag and a field with the same name** in one table; InfluxDB 3 stores them as columns in a shared name space. For example, `sensor_env,site=hn site="other"` is invalid for a table schema: tag `site` and field `site` collide.

### 6.1. Valid Evolution Example: Adding Field `co2_ppm`

Suppose table `sensor_env` already has `temperature_c` and `humidity_pct`. A CO₂ sensor is added. Under **implicit schema** (default in Core and Enterprise), a new point with the new field automatically extends the schema with `co2_ppm` using the type from the first write:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.8,humidity_pct=60.5,co2_ppm=640.0 1735689660000000000
```

To enforce the column type explicitly before writers send data, run the admin command:

```bash
influxdb3 update table \
  --database building \
  --token "$INFLUX_TOKEN" \
  sensor_env \
  --fields co2_ppm:float64
```

Afterward, the table may hold:

| time (UTC) | site | room | device | temperature_c | humidity_pct | co2_ppm |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 00:00 | hn | A | s1 | 24.5 | 61.0 | **NULL** |
| 00:01 | hn | A | s1 | 24.8 | 60.5 | 640.0 |

The new field is `NULL` on older rows (no measurement); never interpret it as `0 ppm`. The following query averages only over points that have CO₂ measurements:

```sql
SELECT site, room, AVG(co2_ppm) AS mean_co2_ppm
FROM sensor_env
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:02:00Z'
  AND co2_ppm IS NOT NULL
GROUP BY site, room;
```

Do not use `COALESCE(co2_ppm, 0)` if 0 means abnormally low CO₂: a missing observation and a measured zero are two different states.

### 6.2. Example: Adding Tag `zone` After the Table Exists

After defining analysis zones, the deployment team wants to add a `zone` tag. It can be declared via:

```bash
influxdb3 update table \
  --database building \
  --token "$INFLUX_TOKEN" \
  sensor_env \
  --tags zone
```

Or in implicit mode, by writing the first point containing `zone`:

```text
sensor_env,site=hn,room=A,device=s1,zone=east temperature_c=25.0 1735689720000000000
```

`zone` becomes a new column, but **follows** existing tags in physical key order: `site,room,device,zone,time` (if created as in Section 4). Older points without `zone` have `NULL`; they are **not automatically backfilled** to `east` just because they share the same device.

Check row ratios with and without `zone`:

```sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(zone) AS rows_with_zone
FROM sensor_env
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:10:00Z';
```

`COUNT(zone)` skips `NULL`s, whereas `COUNT(*)` counts all rows received. If dashboards must aggregate by zone over full history, plan a **verified historical backfill**; adding a column alone cannot reconstruct context on old points.

### 6.3. Error Example: Changing an Existing Field Type

If `temperature_c` was initially written as a float:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5 1735689600000000000
```

then writing a subsequent point as an integer:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=25i 1735689660000000000
```

is not a harmless "storage optimization." `25i` is an **integer** in line protocol, whereas `24.5` is a **float**. InfluxDB 3 enforces stable column types; conflicting writes are rejected. On a new table, declare `temperature_c:float64` upfront or write `25.0` to match the existing type. In telemetry pipelines, never work around this by creating temporary renamed fields and forgetting to update queries and alerts.

If business logic genuinely changes a field's type, unit, or meaning, design **schema v2** (a new table) and migrate writers/readers in a controlled rollout. Query-time SQL `CAST` does not change stored column types or make type-conflicting writes succeed.

## 7. Distinguishing InfluxDB 3 Core and Enterprise by Schema Mode

From the standpoint of **permitting new columns on write**, there are two concepts:

- **Implicit schema:** the first write can create missing tables/columns; InfluxDB learns the schema from line protocol. However, you **cannot change existing column types** or **reorder established tags**.
- **Explicit schema:** tables and columns must be **declared beforehand**; writes referencing undeclared tables/columns are rejected. This is an **InfluxDB 3 Enterprise** capability (Enterprise **3.12** release docs describe this feature), **not available in InfluxDB 3 Core**.

| Criterion | InfluxDB 3 Core | InfluxDB 3 Enterprise (versions supporting explicit schema, e.g., 3.12+) |
| --- | --- | --- |
| Default mode | **Implicit** | **Implicit** |
| Auto-create table/columns on write | Yes | Yes in implicit mode |
| Select `schema_mode=explicit` | **No**; API rejects it | Yes, at **database creation** |
| Write undeclared columns in explicit mode | N/A | **Rejected** until declared |
| Add columns to an existing table | `update table` or implicit write | `update table` in explicit; implicit write or `update table` in implicit |
| Change column type or name in place | No | No |
| Change a database's schema mode after creation | N/A | **No**; requires creating a new database and migrating |

**Release condition:** InfluxDB 3 Enterprise requires the cluster to be upgraded to **catalog feature level 3.12** before creating explicit databases. A cluster still running 3.11 nodes does not qualify. Therefore, do not include `--schema-mode explicit` in generic instructions for "all InfluxDB 3."

### 7.1. Using Explicit Schema on Qualifying Enterprise Deployments

Example initializing a **new** governed database (does not apply to Core):

```bash
# Only for InfluxDB 3 Enterprise supporting explicit schema
influxdb3 create database \
  --schema-mode explicit \
  --token "$INFLUX_TOKEN" \
  building_controlled

influxdb3 create table \
  --database building_controlled \
  --tags site,room,device \
  --fields temperature_c:float64,humidity_pct:float64 \
  --token "$INFLUX_TOKEN" \
  sensor_env
```

If a collector sends `co2_ppm` into this table **before it is declared**, the write is rejected. Permit the new field via:

```bash
influxdb3 update table \
  --database building_controlled \
  --token "$INFLUX_TOKEN" \
  sensor_env \
  --fields co2_ppm:float64
```

With explicit mode, the standard workflow is **propose field → validate type/unit → update schema → deploy producer → update consumers**. The upside is that typos like `temperatur_c` or variants like `co2ppm` cannot silently create extra columns and bloat the table. The trade-off is that adding fields requires pre-declaration and can cause write rejections during version transitions if sequenced out of order.

### 7.2. Inspecting Write Error Codes and Partial Writes

InfluxDB 3's native write API offers an `accept_partial` option. Per current documentation, it defaults to `true`: in a batch containing valid and invalid lines, **valid lines may already be persisted** while the response reports errors for rejected lines. When `accept_partial=false`, any invalid line rejects the entire batch. Never assume "HTTP 400 means zero points in the batch were saved." Read the **error body** and status code to drive the right retry policy; separate schema limits (e.g., HTTP 422) from auth failures (401/403).

For column-type or undeclared-column errors, the fix is **correcting the schema/source through the proper process**, not retrying an inevitably rejected payload forever.

## 8. Migrating When You Must Change Names, Types, or Key Order

Suppose table `sensor_env` initially got tag order `device,room,site` because an agent wrote first. Months later, the critical query is `WHERE site='hn' AND room='A'`. At the same time, the team wants to rename tag `device` to `sensor_id` and add field `co2_ppm`. You **cannot** use `update table` to reorder tags or rename columns in place.

The remedy is creating a **new table**, e.g., `sensor_env_v2`, with the new structure:

```text
sensor_env_v2
  tags (ordered): site, room, sensor_id
  fields: temperature_c:float64, humidity_pct:float64, co2_ppm:float64
  time: UTC timestamp
```

Main steps:

1. **Lock the v2 schema contract:** table/column names, data types, units, tag order, required tags, and common queries.
2. **Create v2 intentionally:** create the table with `--tags site,room,sensor_id` and chosen fields; note required retention and permissions.
3. **Test with a small source:** route new points to v2, verify tags/fields/time, `SHOW COLUMNS`, row counts, and query output.
4. **Backfill history if needed:** run a pipeline reading old data and writing to v2, mapping `device` to `sensor_id` and casting values per contract. Track checkpoints, timestamps, retries, and duplicate points.
5. **Switch consumers:** update SQL queries, Grafana dashboards, alerts, APIs, and retention to point at v2; do not assume queries referencing the old table update automatically.
6. **Reconcile before retiring v1:** compare counts, min/max/time ranges, tag groupings, and aggregates over matching windows; account for late-arriving data.

```mermaid
flowchart TD
    A["Old schema: device,room,site"] --> B["v2 spec: site,room,sensor_id"]
    B --> C["Create v2 table and test ingest"]
    C --> D["Controlled backfill / dual-write"]
    D --> E{"Data and query reconciliation passes?"}
    E -->|No| F["Fix mapping/precision and retest"]
    F --> D
    E -->|Yes| G["Switch dashboards, alerts, and writers to v2"]
```

During cutover, keep time units and data types consistent during backfill; never round timestamps to "make things align," which creates point collisions. If sources switch tags at a cutover timestamp, cross-period queries must account for **two column names** across two tables. Keep v1 retention long enough for planned rollback and reconciliation; do not delete old data merely because v2 is receiving new points.

### 8.1. What Happens If You Only Add Tag `sensor_id` to the Old Table?

Writing to the old table with the new tag:

```text
sensor_env,device=s1,room=A,site=hn,sensor_id=s1 temperature_c=24.5 1735689660000000000
```

merely **adds a tag column**, rather than renaming `device`. Column `device` still remains; `sensor_id` sits at the end of key order, and older rows lack `sensor_id`. Writing the same timestamp with the old tag set plus `sensor_id` creates a **different point identity**, allowing both old and new records to coexist and inflating `COUNT`. Account for mapping and deduplication during backfill/dual-write, especially for events.

### 8.2. What Happens If You Only Add Field `temperature_c_v2`?

Adding a differently typed field bypasses "cannot change existing field type," yet produces a table with **two columns representing two definitions**, forcing queries to decide which field applies per period. This works when maintaining two distinct metrics; for sweeping incompatible changes, a v2 table is usually cleaner to manage. Never write `COALESCE(temperature_c_v2, temperature_c)` without verifying units, conversion rules, and the transition timestamp.

## 9. Telegraf and Dynamic Sources: Protecting Schema at Collection

Sources in this module can include host CPU/RAM, network gear, MQTT sensors, or Prometheus metrics. Output field/tag names are not dictated solely by InfluxDB: **Telegraf inputs + processors + outputs** can transform them before writing.

A carefully designed table schema can still be broken by the first write from an unchecked input:

- **Inconsistent tag names:** producer A sends `site`, producer B sends `region`. The result is two tag columns instead of one canonical dimension.
- **Inconsistent field types:** the first write sends `battery_pct=95i` (integer), while the next sends `battery_pct=95.0` (float), triggering a type conflict.
- **Wrong initial tag order:** an agent writes `device,room,site` before the table is created under the `site,room,device` contract.
- **Too many Prometheus fields:** per InfluxData docs for InfluxDB 3, when scraping Prometheus via Telegraf `inputs.prometheus`, `metric_version=1` is usually preferred to avoid very wide, sparse tables; `metric_version=2` can collapse many metric names into field keys.

Illustrative **Prometheus input** configuration:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  metric_version = 1
```

Configuring the input alone does not send data to the database; pair it with an InfluxDB 3 output matching your Telegraf version (e.g., `outputs.influxdb_v3` on supporting builds). To stabilize schemas across multiple inputs, **pre-create tables**, normalize tag/field names in the collector, and inspect first writes in a staging environment mirroring production. In Enterprise explicit mode, columns must be pre-declared; Core only supports implicit schema, making collector contract enforcement and pre-write checks even more critical.

### Monitoring Schema Drift in Operations

Periodically inspect `information_schema.columns` or `SHOW COLUMNS` and diff against the spec:

| Signal | Likely Cause | Appropriate Action |
| --- | --- | --- |
| Unexpected column `temperatur_c` appears | Typo or non-compliant new producer | Trace the source; implicit schema has no in-place rename/drop |
| Sudden spike in column count | Producer emits dynamic field keys or Prometheus `metric_version` misconfig | Stop the non-compliant producer, normalize, or split tables by metric type |
| Rising `NULL` row count for `co2_ppm` | Hardware lacks CO₂ sensor, partial ingest, or staggered rollout | Distinguish "not measured" from zero; audit rollout |
| Data-type write errors | Producer sends integer/string into float column or vice versa | Enforce consistent types/units; do not blindly retry |
| Slow site/room queries after load growth | Suboptimal key layout, overly wide time range, or sparse table | Inspect `EXPLAIN`/metrics if available, tighten time filters, and benchmark; plan v2 if needed |

## 10. Pre-Deployment InfluxDB 3 Schema Design Checklist

Before a system begins long-term ingestion, answer:

1. **What is the data entity?** One table per measurement type sharing semantics and similar columns.
2. **What do common queries filter on?** Pick just enough tag keys, ordered from highest to lowest filter priority **before the first write**.
3. **What counts as a duplicate point?** Does `tag set + timestamp` sufficiently separate sources/events that must stay distinct?
4. **What types do fields have?** Document names, units, `int64/uint64/float64/bool/utf8`, and missing semantics; never mix `i` with floats.
5. **Is the table too sparse or wide?** Avoid dynamic field names per device/request ID; split disparate measurement groups into sensible tables.
6. **Which InfluxDB 3 edition?** Core is implicit; Enterprise uses explicit only when version/cluster qualifies; know how to add columns.
7. **How will schema changes migrate?** Add-only changes apply immediately; renames/retypes/reorders require a v2 table and migration steps.
8. **Who writes first?** Define clear ownership, standardize collectors, and pre-create tables before opening concurrent ingestion.
9. **Which queries/alerts are affected?** Update dashboards, alerts, retention, and readers after schema changes; verify historical `NULL` rows.
10. **How is it empirically verified?** Use a small test dataset, measure `COUNT`/`AVG`/latency, check `SHOW COLUMNS`, and compare before/after changes.

## 11. Practice Exercises with Answers

**Context:** Table `sensor_env` was created with tag order `site,room,device` and fields `temperature_c:float64`, `humidity_pct:float64`. Dashboards primarily query by site/room; two devices share room A.

**Question 1.** Will two points with the same timestamp and site/room but different `device` be treated as duplicates?  
**Answer:** No. `device` is part of the tag set, so their primary keys differ.

**Question 2.** Does writing a new point ordered `device=s1,site=hn,room=A` change the table's key order to `device,site,room`?  
**Answer:** No. Physical primary-key order is locked when the table is created; reordering tag pairs on write does not change logical identity either.

**Question 3.** Later, to speed up queries by `zone`, you put `zone` first in line protocol when adding it. Will `zone` become the first key column?  
**Answer:** No. Newly added tags are appended to the end of the sort order. If a new key order is required, evaluate creating a v2 table and weigh the benefits.

**Question 4.** After adding field `co2_ppm`, queries over older rows return `NULL`. Is this a bug?  
**Answer:** No. Older rows did not record CO₂; never infer 0. In implicit mode, writing a valid typed new field extends the schema automatically; Enterprise explicit mode requires pre-declaration.

**Question 5.** On InfluxDB 3 Core, can you enable `--schema-mode explicit` to block field typos?  
**Answer:** No. That feature only exists on Enterprise versions supporting explicit mode (such as 3.12+); Core returns an error. Pre-create tables and validate schemas at ingestion.

**Question 6.** A client switches `humidity_pct=61.0` to `humidity_pct=61i` on a table with an existing `float64` column. What happens?  
**Answer:** Type-conflicting writes are rejected; keep sending `61.0` if the column is float. No `update table` command changes column types in place.

**Question 7.** You want to rename `device` to `sensor_id` and place the new tag first in the key. Is there a single Telegraf config tweak to fix the whole existing table?  
**Answer:** No. Design a new table, migrate writers/readers, plan any historical backfill, and verify that adding tags does not create duplicate points.

**Question 8.** `SHOW COLUMNS IN sensor_env` returns columns sorted alphabetically. Does that mean the primary key is sorted alphabetically?  
**Answer:** No. Metadata display order and SQL `ORDER BY` do not prove physical key order. Consult the table creation / first-write contract.

## 12. Key Takeaways

- **Tag set + timestamp identifies a point**, whereas **tag order at table creation** influences physical key ordering and query performance; do not confuse the two.
- **Choose tags from filter/group queries, lock order before the first write**, and reserve fields for computable measurements. InfluxDB 3 handles high tag-value cardinality, yet many **tag columns** and overly wide tables still consume resources.
- **Schema evolution in InfluxDB 3 is add-only**: you can add tags/fields, not rename, drop, retype columns, or reorder existing keys. Added tags go at the end of the order.
- **Core uses implicit schema**; **Enterprise** supports explicit schema on qualifying releases (documented from 3.12). Follow the right declaration/rollout process for each mode.
- **Incompatible schema changes require a new table and verified migration**, not merely editing a field name in Telegraf or a dashboard.

### Official References

1. [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): primary keys, tag/field selection, query-driven tag order, wide/sparse/homogeneous tables.
2. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): tag order on first write, time precision, and batching.
3. [InfluxDB 3 Core — Create a table](https://docs.influxdata.com/influxdb3/core/admin/tables/create/): CLI `--tags`/`--fields` and pre-creating tables before ingestion.
4. [InfluxDB 3 Core — Add columns](https://docs.influxdata.com/influxdb3/core/admin/tables/update/): additive-only changes, no rename/type-change/drop.
5. [InfluxDB 3 Core — Explore schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/): `SHOW TABLES`, `SHOW COLUMNS`, and `information_schema`.
6. [InfluxDB 3 Core — Database limits](https://docs.influxdata.com/influxdb3/core/admin/databases/): table column limits and impact of wide schemas.
7. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/): implicit/explicit modes, declaration rules, catalog level 3.12 requirement, immutable schema mode.
8. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/): introduction of schema enforcement and upgrade compatibility.
9. [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/): `accept_partial` and write error codes.
10. [Telegraf — Prometheus input](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) and [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): impact of `metric_version` on schemas.
11. [InfluxDB 1 OSS — Line protocol](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): alphabetical tag-key sorting guidance for TSM versions.
