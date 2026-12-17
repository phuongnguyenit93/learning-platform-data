# Primary keys and table schema rules in InfluxDB 3

> **Chapter:** Data Model  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** InfluxDB 3 Core, explicitly noting differences from InfluxDB 3 Enterprise where needed. Focuses on tables, primary keys, tag/field/time columns, schema rules, and impacts on ingest, queries, monitoring, IoT, and event analytics.

## 1. Expected outcomes

After this lesson, learners can:

1. Explain why a point's identifying key in InfluxDB 3 is **table + tag set + timestamp**, and why **fields do not belong to the key**.
2. Choose tags, fields, and data types for metrics, sensors, and events; predict behavior when columns are missing or keys collide.
3. Understand **schema-on-write** in InfluxDB 3 Core, tag ordering on table creation, column count limits, schema errors, and how to handle structural changes.
4. Create tables proactively via CLI or let the server create tables on write, inspect schemas with SQL, and read data without confusing InfluxDB 1.x/2.x syntax.
5. Identify where data normalization is needed before Telegraf/gateway, retention, and alerting so systems stay stable.

## 2. Placing InfluxDB 3 in the data model context

InfluxDB 3 is a time-series database: the core facts of an observation are **what was measured, on which entity, and when**. Basic logical structure:

```mermaid
flowchart TB
    DB["Database: telemetry_lab"]
    T1["Table: sensor_readings"]
    T2["Table: service_metrics"]
    DB --> T1
    DB --> T2
    T1 --> K["Key: tag columns + time"]
    T1 --> F["Fields: temperature_c, pressure_bar, online"]
    T1 --> TM["time: UTC timestamp"]
```

| Component | Meaning in InfluxDB 3 | Example |
| --- | --- | --- |
| `database` | Data organization namespace, close to `bucket` in InfluxDB 2.x | `telemetry_lab` |
| `table` | Group of observations sharing structure; equivalent to `measurement` in 1.x/2.x | `sensor_readings` |
| `tag` | Label/context-identifying column, **string** value; part of the primary key | `site=hn01`, `device_id=pump07` |
| `field` | Measured value/status column for computation; typed | `temperature_c=38.4`, `online=true` |
| `time` | Mandatory timestamp column, stored/represented as Unix UTC time up to nanosecond precision | `1735689600000000000` ns = 2025-01-01 00:00:00 UTC |

InfluxDB 3 uses columns to represent both tags and fields. A row can omit values in some columns, so data looks like an SQL table; however, **point identification rules** and schema evolution are directly governed by line protocol, unlike relational tables with user-declared SQL `PRIMARY KEY` DDL constraints.

Example point:

```text
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600000000000
```

Reading left to right: `sensor_readings` is the table; `site` and `device_id` are **tags**; the three pairs after the first space are **fields**; the integer after the second space is the **timestamp**. General format:

```text
<table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Line protocol requires at least **one field** per point; tags and timestamps in the payload are optional. If timestamp is omitted, the server attaches the time of write; for IoT needing exact sensor measurement time, send timestamps from the gateway/device. When sending timestamps in seconds or milliseconds, always specify `precision` on write to prevent unit misinterpretation.

## 3. What is a point's primary key?

**Within a table, the primary key is formed from the tag set and timestamp.** Speaking fully of point identity, you also need the **table name**:

```text
Point identity = (table, tag set, timestamp)

Example in sensor_readings:
PK = (site="hn01", device_id="pump07", time=1735689600000000000)
```

- **Tag keys and tag values** are key components; an absent/null tag is not part of that row's tag set.
- **`time` cannot be null** and is the time component of the key.
- **Fields do not create a new point** if tags and timestamp remain unchanged. `temperature_c`, `pressure_bar`, `online`, and `event_id` as fields are all row content.
- Two rows with the same time but **different tags** are two different points; two rows with different times and the same tags are also two different points.
- In InfluxDB 3, the tag set has a **column order** for physical data sorting; writing with a different tag order in a later payload does not "change" the logical identity of the same tag set.

Consider illustrative data:

```text
# A: pump07 at time T
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4 1735689600000000000
# B: pump08, same time T -> different key from A
sensor_readings,site=hn01,device_id=pump08 temperature_c=32.1 1735689600000000000
# C: pump07, time T+5s -> different key from A
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.9 1735689605000000000
```

| Point | Table | Tag `site` | Tag `device_id` | Time | Same key as A? |
| --- | --- | --- | --- | --- | --- |
| A | `sensor_readings` | `hn01` | `pump07` | `T` | Yes (itself) |
| B | `sensor_readings` | `hn01` | `pump08` | `T` | No: different `device_id` |
| C | `sensor_readings` | `hn01` | `pump07` | `T+5s` | No: different `time` |
| D | `device_events` | `hn01` | `pump07` | `T` | No: different **table** |

**Consequence for monitoring/IoT:** if a gateway rounds timestamps to seconds, two samples from one device in the same second share the **same key**. Timestamp precision is an identity decision, not merely date formatting.

### 3.1. Duplicate keys: do not use as UPDATE

The two writes below share the same table, tag set, and timestamp, even though `temperature_c` differs:

```text
# Anti-pattern, do not use to manage latest state
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4 1735689600000000000
sensor_readings,site=hn01,device_id=pump07 temperature_c=99.9,attempt=2i 1735689600000000000
```

InfluxDB processes duplicate-key points and merges field sets, yet **you should not rely on rewriting the same key to guarantee the newer value wins**. InfluxDB 3 Core docs warn that overwrite outcomes can depend on version and flush/compaction timing; recent release changes do not turn duplicate writes into transactional state updates like SQL `UPDATE` in an RDBMS. Adding a new field `attempt` does **not** make the key distinct either.

To track device state over time, write **new points with new timestamps**:

```text
device_status,device_id=pump07 status="running" 1735689600000000000
device_status,device_id=pump07 status="stopped" 1735689660000000000
```

Then query the latest observation:

```sql
SELECT time, device_id, status
FROM device_status
WHERE device_id = 'pump07'
ORDER BY time DESC
LIMIT 1;
```

For audit/event sourcing, also consider an authoritative event store and idempotency rules: InfluxDB does not enforce "each `event_id` is a unique key" when `event_id` is only a field.

## 4. Table schema rules

### 4.1. Three column kinds and data types

| Role | Type in InfluxDB 3 | Valid line protocol value | Notes |
| --- | --- | --- | --- |
| Tag | Dictionary-encoded string | `site=hn01`, `device_id=pump07` | Used for labels/identifiers; no field-style double quotes |
| Field float | `float64` | `temperature_c=38.4` or `temperature_c=38` | Numbers without `i`/`u` suffix parse as float |
| Field signed integer | `int64` | `error_count=3i` | `i` suffix distinguishes from float |
| Field unsigned integer | `uint64` | `packet_count=3u` | `u` suffix, non-negative only |
| Field Boolean | `bool` | `online=true` | `"true"` is a **string**, different from `true` |
| Field string | `utf8` | `status="running"` | String fields require double quotes |
| Time | Timestamp, up to nanosecond precision | `1735689600000000000` | Non-null `time` column |

Every table has exactly one `time` column for timestamps. Never reuse the same name for a tag and a field in a table. For instance, once `site` is created as a tag, do not send `site="hn01"` as a field in later writes: column roles are incompatible, causing a schema error. Similarly, once `temperature_c` is `float64`, do not send `"38.4"` (string) or `38i` (integer) to the same column; **normalize types before writing** or introduce a new column/table under a migration plan.

**Note on null:** at the query layer, field/tag columns can show `NULL` on rows lacking those values. Line protocol has no syntax to write `null` as a field value type; a point must still carry at least one real field. Absent tags do not contribute to that row's tag set key.

### 4.2. Schema-on-write in InfluxDB 3 Core

In **InfluxDB 3 Core**, databases use **`implicit`** schema mode: the server creates tables and columns automatically upon receiving valid line protocol for the first time. This is **schema-on-write**, meaning columns are inferred and typed at write time; it is not schemaless where the same column name can freely hold any type.

Example first write to a non-existent table:

```text
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4,online=true 1735689600000000000
```

The server creates table `sensor_readings` with columns `time`, `site`, `device_id`, `temperature_c`, and `online`. `temperature_c` is float, `online` is bool. Writing a new consistent field `pressure_bar` later extends the schema; earlier rows lack values for the new field (appearing as `NULL`).

**`explicit` mode:** starting in the InfluxDB 3.12 line, **Enterprise** supports requiring tables/columns to be declared upfront and rejecting writes to undeclared columns. Current **Core** documentation states that Core **only supports `implicit`**; creating a Core database with `--schema-mode explicit` is rejected. Do not apply Enterprise's "explicit schema mode" examples to Core. Even with `implicit`, actively define input schemas to prevent unintended drift.

### 4.3. Tag order in the key and performance impact

In InfluxDB 3, **tags in the primary key are ordered** for data sorting in the Parquet storage layer. That order is set when the table is created or receives its first write. Documentation recommends placing tags **most frequently filtered in query predicates** first; tags added later are appended to the end of the tag column order and cannot simply be reordered on existing tables by changing payload order later.

Suppose most dashboards ask "Which devices at the Hanoi site are overheating?"; consider initializing with:

```text
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4 1735689600000000000
                 ^^^^^^^ ^^^^^^^^^^^^^^^^^
                 filter site first, then identify device
```

If the application almost always reads a single device and rarely filters by site, placing `device_id` before `site` can make more sense. No single ordering fits every system; base it on actual workloads, late-arriving tags, and key tag count. **Physical column order optimizes query scans**; when reading SQL results, always use `ORDER BY` if you need a guaranteed display row order.

### 4.4. Schema limits and consistency

Per current documentation, **InfluxDB 3 Core limits tables to 500 columns**, comprising **1 `time` column** and at most **499 tag + field columns**. Writes exceeding this limit fail. Limits for Enterprise or other versions must be checked in their respective docs; 500 is the limit applicable to **Core** in this lesson.

Rules to verify before enabling collectors:

1. **One column name, one role:** do not use `status` sometimes as a tag and sometimes as a field; do not repurpose `time` for other data.
2. **One field name, one consistent type:** `latency_ms=13.2` and `latency_ms="13.2"` are incompatible; integers need `i`, unsigned need `u`.
3. **Simple, consistent names:** prefer ASCII letters, digits, `_`, or `-`, starting with a letter/digit; names are case-sensitive. Unusual characters may require escaping in line protocol or double quotes in SQL queries.
4. **Avoid overly wide tables:** packing hundreds of unrelated metrics into one table increases storage/query costs and risks hitting limits.
5. **Minimize sparse schemas:** rows in a table should share similar tag/field sets; split unrelated data into separate tables.
6. **Choose tags purposefully:** InfluxDB 3 handles cardinality better than InfluxDB 1.x/2.x, yet too many tags still lengthen primary keys, raise sort overhead, and complicate queries.

## 5. How does the schema evolve under continuous writes?

| Scenario | In Core with `implicit` schema | Handling strategy |
| --- | --- | --- |
| Table does not exist yet | Automatically created by the first line protocol write | Agree on names and tags/fields before the first write |
| Writing a new field | Schema expands; earlier rows show `NULL` in the new column | Review rollouts; avoid ad-hoc proliferation of dozens of fields |
| Writing a new tag | Tag column added, typically at the end of established tag order | Evaluate key impact and meaning for older rows missing the tag |
| Omitting an established field | Row holds `NULL` for that field | Never assume `NULL = 0` |
| Writing same field name with different type | Fails with type/schema conflict | Normalize type or split into a new column/table for migration |
| Changing a tag column to a field (or vice versa) | Fails with role/column conflict | Design a new column/table; migrate data intentionally |
| Duplicate name between tag and field | Column conflict error | Use distinct names |
| Exceeding 500 columns/table in Core | Write fails | Split tables or revise the data model |
| Writing undeclared table/column in Enterprise `explicit` | Rejected | Pre-create via CLI/API before ingesting |

Adding columns via `influxdb3 update table --tags ... --fields ...` is documented in release notes for the **3.12+** branch; this command **only adds columns** and does not alter existing column types. On older Core versions, safely let schema-on-write add valid columns and check version-specific docs. Never rely on PostgreSQL-style `ALTER TABLE` SQL to "convert a tag into a field" in place.

### 5.1. Impact of overly sparse tables

If a table `device_readings` mixes two unrelated message types:

```text
device_readings,site=hn01,device_id=pump07 temperature_c=38.4,pressure_bar=2.1 1735689600000000000
device_readings,site=hn01,device_id=door03 door_open=true,battery_pct=80i 1735689605000000000
```

then pump rows lack `door_open` and `battery_pct`, while door rows lack `temperature_c` and `pressure_bar`. SQL can still query it, but many cells are `NULL`, queries grow awkward, and semantics diverge. Usually it is better to split into `pump_telemetry` and `door_state` or standardize on an intentional shared contract.

Another case: a device reports temperature at `T` and pressure at `T+1ms`. Because timestamps differ, those are **two rows**, not automatically one row carrying both fields. If both measurements truly belong to the same instant and device, combine them into one point with the same timestamp before sending; do not "force" two independent writes onto the same key to simulate an update.

## 6. Key design for metrics, IoT, and events

| Scenario | Table | Suggested tags | Suggested fields | Design considerations |
| --- | --- | --- | --- | --- |
| Service monitoring | `service_metrics` | `service`, `region`, `instance` | `latency_ms`, `error_count`, `cpu_pct` | Use sampling timestamp; handle counter resets |
| IoT devices | `sensor_readings` | `site`, `device_id` | `temperature_c`, `pressure_bar`, `online` | Each device + timestamp is a point; avoid overly coarse timestamp rounding |
| Event analytics | `payment_events` | `service`, `result`, `region` | `duration_ms`, `amount`, `event_id` | `event_id` as a field will **not** enforce uniqueness; may need separate key/dedup stream |
| Missing-data detection | `device_heartbeat` | `site`, `device_id` | `alive=true` | Query latest received time; never treat missing samples as 0 |

### Tag cardinality in InfluxDB 3: do not carry over 1.x/2.x anxiety verbatim

In older TSM-based InfluxDB versions, tags with many distinct values heavily taxed the series index. The InfluxDB 3 engine is designed for very high tag-value and series cardinality, so **`device_id` or `trace_id` can be reasonable tags when needed for filtering/identity**. That does not mean "unlimited tags are free": many tag columns lengthen the primary key, increase sort/scan work, and widen schemas. Choose tags from actual queries, label counts, and point-distinguishing needs, rather than obeying a rigid rule that "any high-cardinality ID must be a field."

For business events requiring every event to stay immutable, multiple events may share the same `timestamp` for one `service`. Making `event_id` a **field** does not prevent key collisions; making it a **tag** adds a distinguishing dimension while lengthening the primary key and increasing tag values. Calculate ingest throughput, query patterns, and source dedup strategy carefully. If the system demands transactions, conditional updates, and strict audit history, store raw events in a dedicated store and export metrics/summaries to InfluxDB.

## 7. Hands-on: proactively creating tables, writing points, and exploring schemas

This lab uses **InfluxDB 3 Core**, the `influxdb3` CLI, default server `http://127.0.0.1:8181`, and a token with sufficient permissions. PowerShell commands are shown; run only against the **test database** `telemetry_schema_lab`. Tokens in examples are placeholders—never commit real tokens to docs or repositories.

### Step 1 — Prepare the database

```powershell
# Replace placeholder with a valid lab token.
$env:INFLUXDB3_AUTH_TOKEN = '<LAB_TOKEN>'
$env:INFLUX_TOKEN = $env:INFLUXDB3_AUTH_TOKEN

# Create once; if the database already exists, reuse it rather than recreating.
influxdb3 create database telemetry_schema_lab
```

InfluxDB 3 Core uses `implicit` schema mode. Creating the table via CLI in the next step **proactively defines columns and tag order**, rather than being mandatory before writing as in Enterprise `explicit` mode.

### Step 2 — Declare the table and key order

```powershell
influxdb3 create table --database telemetry_schema_lab --tags site,device_id --fields temperature_c:float64,pressure_bar:float64,online:bool sensor_readings
```

This command declares:

- Table `sensor_readings` with tag `site` ordered **before** `device_id` in tag column order.
- Fields `temperature_c` and `pressure_bar` typed `float64`; `online` typed `bool`.
- `time` is system-managed. Do not list `time` in `--tags` or `--fields`.

This proactively sets the schema before writes. Alternatively, in pure schema-on-write setups, omit table creation and write the first standardized point—making the tag order on that initial write critical.

### Step 3 — Write three points with distinct keys

```powershell
# PowerShell here-string pipes line protocol directly via stdin without creating a file.
@'
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600000000000
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.9,pressure_bar=2.3,online=true 1735689605000000000
sensor_readings,site=hn01,device_id=pump08 temperature_c=34.1,pressure_bar=1.8,online=true 1735689600000000000
'@ | influxdb3 write --database telemetry_schema_lab --precision ns
```

Timestamps are at **early 2025** so lab results are reproducible regardless of current wall-clock time. Do not query with `now() - 15 minutes` to inspect this historical data: it will return empty even though writes succeeded. All three points have distinct keys: the two `pump07` points differ in time, while `pump08` differs in tag.

### Step 4 — Inspect the schema and read rows

```powershell
influxdb3 query --database telemetry_schema_lab "SHOW TABLES"
influxdb3 query --database telemetry_schema_lab "SHOW COLUMNS IN sensor_readings"
influxdb3 query --database telemetry_schema_lab "SELECT time, site, device_id, temperature_c, pressure_bar, online FROM sensor_readings ORDER BY time, device_id LIMIT 20"
```

`SHOW COLUMNS IN sensor_readings` verifies column names and types. Tags typically show up as `Dictionary(Int32, Utf8)`; float fields as `Float64`; and `time` as `Timestamp(Nanosecond, None)`. Exact display names vary by engine/CLI version. In SQL, detailed metadata is also available from `information_schema.columns`:

```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'sensor_readings'
ORDER BY column_name;
```

Both queries inspect schemas; they **do not** modify data. SQL is an official query language of InfluxDB 3 Core (alongside InfluxQL); **InfluxDB 2.x Flux does not run on InfluxDB 3 Core**.

### Step 5 — Reason through errors without breaking the practice table

**Error example 1: turning a float field into a string**

```text
# Do not write into the demo table: temperature_c is already float64.
sensor_readings,site=hn01,device_id=pump07 temperature_c="38.4" 1735689610000000000
```

**Error example 2: reusing the same name for tag and field**

```text
# Do not write: site is already a tag in the same table.
sensor_readings,site=hn01,device_id=pump07 site="hn01" 1735689610000000000
```

**Error example 3: fields do not make keys distinct**

```text
# Do not rely on adding seq to create two separate rows:
sensor_readings,site=hn01,device_id=pump07 seq=1i 1735689620000000000
sensor_readings,site=hn01,device_id=pump07 seq=2i 1735689620000000000
```

The last two lines share the same table/tag/time, making them **duplicate-key points** despite differing `seq` values. To record two independent readings, use **two exact timestamps** or another evaluated identity model. Never use duplicate-write experiments to assume every server will always keep `2i`.

### Step 6 — Connecting the model with Telegraf

In production, Telegraf collects CPU, RAM, HTTP metrics, or MQTT sensor data; plugins convert them into table names, tags, fields, and timestamps when writing to InfluxDB. Writing to **InfluxDB 3 Core** requires an output matching your Telegraf version: `outputs.influxdb_v3` is available from **Telegraf 1.38+** (or v1/v2 outputs via compatibility APIs if verified). Example output snippet:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUX_TOKEN}"
  database = "telemetry_schema_lab"
```

This is only the **output**; you still need a valid input and the `INFLUX_TOKEN` environment variable. If tables are pre-created, align tag/field names and **field types** with what the input plugin actually outputs. Test collection with `telegraf --test`, checking field names and numeric types before enabling continuous writes; in test mode, continuous persistence is not expected.

## 8. Observing schema errors in operations

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Type conflict error on sensor writes | Field started as float, later batch sent integer or string | Normalize at gateway/Telegraf; check `i`/`u` suffixes and quotes |
| Ingest reports column already exists | Tag and field share a name, or column role flipped | Keep names/roles immutable; rename the new column or use a new table |
| Sudden spike in columns, awkward queries | Dynamic JSON keys or heterogeneous message types in one table | Normalize keys; split tables by distinct payload structures |
| Event count lower than message count | Identical time+tags; `event_id` field does not create distinct keys | Check timestamp precision, upstream retries/dedup |
| Older data shows many `NULL`s | Schema expanded or samples omitted fields | Distinguish missing data from 0; decide on backfill/downsampling |
| Dashboard filtering `WHERE site=...` is slow | Suboptimal tag order, overly wide query, too many columns | Review workload, time filter, schema/rollups; create a new table if key order must change |
| Write with a new column fails despite valid type | Core reached column limit, or Enterprise explicit mode lacks declaration | Check `SHOW COLUMNS`, edition limits, and schema mode |
| `--schema-mode explicit` fails on Core | Explicit mode is Enterprise-only | Use Core implicit mode or switch to Enterprise if schema enforcement is required |

### Quick checklist before designing a new table

1. List target queries: filtering primarily by `site`, `device_id`, `service`, or something else?
2. Write down the **intended key**: "one device at one timestamp" or "one distinct event"? Assess timestamp collision risk.
3. List tags with **query priority order**, fields with **stable types**, units, and timestamp precision.
4. Estimate column count and field `NULL` rate; split tables if rows diverge heavily in structure.
5. Write three sample line protocol entries—normal, missing field, type conflict—and verify expected outcomes beforehand.
6. Finalize the collection pipeline, retention, SQL/InfluxQL queries, missing-data detection, and ingest error monitoring.

## 9. Scenario exercise

An IoT team manages 20,000 pumps. Each pump reports temperature and pressure every 5 seconds. Gateways may replay messages after network outages; device A sometimes emits `temperature_c` as string `"42.1"`, while device B emits float `42.1`. Every device has `site`, `device_id`, and `model`; dashboards filter by `site` first, then `device_id`.

**Questions:**

1. Design the table, tag order, and fields. Explain why `temperature_c` must stay `float64` and `device_id` belongs in tags.
2. One device emits **2 messages with the exact same nanosecond timestamp** and different `temperature_c`. How many keys does the system identify? Can you rely on "the last replayed message" to update?
3. How should `"42.1"` be handled without causing a schema conflict? If temperature is absent in one message, does `NULL` differ from `0`?
4. If tag `firmware_version` is added after two months, what happens to older rows and tag order? When is a new table needed?
5. Someone suggests adding `event_id` as a field on every point to prevent merging. Explain what is wrong with this argument based on the primary key.
6. You want to **strictly require** collectors to write only pre-declared tables/columns: does InfluxDB 3 **Core** support `explicit` databases? Which edition offers it in 3.12+?

**Evaluation guide:** a solid answer defines the key `(site, device_id, model, time)` matching the chosen layout, separates "point identity" from "measured values," does not equate ingest receive time with sensor observation time, and normalizes schemas **before** mistyped data enters the database.

## 10. Official documentation to verify by version

1. [InfluxDB 3 Core – Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): primary key, tag ordering, wide/sparse schemas, cardinality, and column conflicts.
2. [InfluxDB 3 Core – Data model / Get started](https://docs.influxdata.com/influxdb3/core/get-started/): database, table, tag, field, time, and primary key.
3. [InfluxDB 3 Core – Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): syntax, data types, timestamps, and duplicate-key points.
4. [InfluxDB 3 Core – Create a table](https://docs.influxdata.com/influxdb3/core/admin/tables/create/) and [`influxdb3 create table`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/table/): declaring tags/fields and tag order via CLI.
5. [InfluxDB 3 Core – Explore schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/): `SHOW TABLES`, `SHOW COLUMNS`, `information_schema.columns`.
6. [InfluxDB 3 Core – Database/column limits](https://docs.influxdata.com/influxdb3/core/admin/databases/) and [`influxdb3 create database`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/database/): 500-column limit, `implicit` mode, and `explicit` limits.
7. [InfluxDB 3 Core – Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/): confirming column addition and explicit schema in **3.12**, plus version-specific changes on duplicate writes.
8. [InfluxDB 3 Core – Write with Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): configuring native v3 output.

**Key takeaway:** in an InfluxDB 3 table, **the tag set and `time` identify the point**, while fields hold measured content. Early decisions on **tag order, field types, timestamp precision, and table structure** have lasting effects on data integrity, performance, and reliability for monitoring or IoT systems. On InfluxDB 3 Core, manage schema-on-write deliberately; do not confuse it with Enterprise's `explicit` schema mode.
