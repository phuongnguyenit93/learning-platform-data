# Field keys, field values, and supported data types in InfluxDB

> **Chapter:** Data Model  
> **Scope:** InfluxDB for infrastructure metrics, sensors, and events; focused on representing, writing, querying, and maintaining **field key – field value** pairs across InfluxDB 1.x, 2.x, and 3.  
> **Foundational rule:** A field key is the **measurement name**, while a field value is a **typed observation value**. Type is determined when parsing written data, not by looking at the field name. Keep a stable type for each quantity.

## 1. Expected outcomes

After this lesson, learners can:

1. Correctly identify field keys, field values, tags, measurements/tables, and timestamps in an **InfluxDB line protocol** line.
2. Write valid values in all five supported field types: **float64, int64, uint64, string, boolean**; know when to use `i`, `u` suffixes and double quotes.
3. Explain the difference between `temperature=28`, `temperature=28i`, and `temperature="28"`, as well as the cause of **field type conflict** errors.
4. Distinguish type constraints in the InfluxDB 1/2 TSM engine from columnar schemas in **InfluxDB 3 Core/Enterprise**.
5. Design stable field keys, avoiding dynamic fields, overly wide schemas, missing-value mistakes, and confusing tags with fields.
6. Verify data with InfluxQL 1.x, Flux 2.x, and SQL/InfluxQL 3, while normalizing field types with Telegraf.

**Important product names:** InfluxDB OSS 1.x/2.x use the TSM engine; InfluxDB 3 Core/Enterprise use the 3rd-generation engine with tables/columns and SQL. Some Cloud offerings also run engine 3, though endpoints, quotas, and administration differ. Run command examples against the **matching** product; never swap service names and assume identical APIs.

## 2. Where do fields live in a point?

Line protocol represents observation data as:

~~~text
measurement[,tag_key=tag_value,...] field_key=field_value[,field_key=field_value,...] [timestamp]
~~~

A sensor at the Ho Chi Minh City factory sends:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=62.1,battery_mv=3300i,bytes_rx=900u,online=true,state="ok" 1735689600000000000
~~~

Reading the line:

| Component | Value | Role |
|---|---|---|
| Measurement / table | `factory_sensor` | Data group; v1/v2 calls it *measurement*, v3 presents it as *table* |
| Tag keys/values | `site=hcm`, `device=s17` | String-valued metadata used for identification/filtering/grouping |
| **Field keys** | `temperature_c`, `humidity_pct`, `battery_mv`, `bytes_rx`, `online`, `state` | Names of quantities/metrics/states |
| **Field values** | `28.6`, `62.1`, `3300i`, `900u`, `true`, `"ok"` | Typed values matching each field key |
| Timestamp | `1735689600000000000` | Unix epoch **nanoseconds** = `2025-01-01T00:00:00Z` |

**Mandatory:** A point must have **at least one field**. Tag set and timestamp can be omitted in line protocol syntax; when timestamp is omitted, the server assigns receive time. You cannot write a point with only measurement + tags and no fields.

### 2.1. Why are keys and values two separate concepts?

- **Field key** is the attribute name, e.g., `temperature_c`, stored as a **string name**. The key itself carries no type suffix; `temperature_c_i` does not automatically turn the value into an integer.
- **Field value** is the observed datum: `28.6` is float, `28i` is signed integer, `"28"` is string.
- One measurement/table can have many field keys. One point can record multiple field values sharing the **same timestamp and same tag set**.
- The same field key appears over multiple timestamps carrying changing values, yet should always keep **one consistent data type**.

Logical table view after writing into InfluxDB 3:

| time (UTC) | site (tag) | device (tag) | temperature_c (float) | humidity_pct (float) | battery_mv (int) | bytes_rx (uint) | online (bool) | state (string) |
|---|---|---|---:|---:|---:|---:|---|---|
| 2025-01-01 00:00:00 | hcm | s17 | 28.6 | 62.1 | 3300 | 900 | true | ok |
| 2025-01-01 00:01:00 | hcm | s17 | 28.9 | 61.7 | 3298 | 940 | true | ok |

In the legacy TSM engine, field values are stored in time-series blocks; a tabular mental model still helps for InfluxQL queries. In Flux (InfluxDB 2), data is usually queried in **long format** with `_measurement`, `_field`, `_value`, `_time`, then reshaped with `pivot` when columnar output is needed.

### 2.2. How do fields differ from tags?

| Question | Tag | Field |
|---|---|---|
| What type are the values? | **String** | Float, integer, unsigned integer, boolean, string |
| Sensible examples | `site=hcm`, `device=s17`, `line=A` | `temperature_c=28.6`, `online=true`, `error_count=3i` |
| Typical use | Describe source/group, filter by dimension | Store measured values and perform math |
| Affects series key | Yes, because tag set defines series/point identity | Does not create a new series identity |
| Filtering/performance on TSM v1/v2 | Tags are indexed, suited for frequent filters | Fields are not indexed like tags |
| On InfluxDB 3 | Tag columns participate in the primary key with timestamp; control tag count | Field columns have fixed types; field count affects table width |

**Example of poor choice:** putting `device=s17` into a string field makes per-device filtering hard to optimize on TSM; conversely, putting `temperature_c=28.6` into a tag makes every temperature value spawn a new tag value, inflating cardinality and losing arithmetic capability when queried as a field.

## 3. Five supported field value types

InfluxDB 2.x and InfluxDB 3 Core line protocol support the following base types; for v1.x check your minor release if using unsigned integers. These are **field value types**, not timestamp types or tag types.

| Type | Line protocol syntax | Range / explanation | Used for |
|---|---|---|---|
| **Float (float64)** | `value=28.6`; `value=28`; `value=-1.2e3` | IEEE 754 64-bit floating point; **default type** for numeric literals without a suffix | Temperature, humidity, ratios, CPU usage, voltage |
| **Signed integer (int64)** | `value=42i`; `value=-5i` | 64-bit signed integer from **−9,223,372,036,854,775,808** to **9,223,372,036,854,775,807** | Counters, signed error deltas, step counts |
| **Unsigned integer (uint64)** | `value=42u`; `value=0u` | 64-bit unsigned integer from **0** to **18,446,744,073,709,551,615** | Byte counts, non-negative event/counter totals needing wide range |
| **Boolean** | `value=true` or `value=false` | Logical state, unquoted | Online/offline, relay, fault true/false |
| **String** | `value="ok"`; `value="sensor ready"` | Text string, **must use double quotes** | Descriptive status, short messages/events |

### 3.1. Float: omitting a type suffix means float

~~~text
temperature_test sample=28
temperature_test sample=28.0
temperature_test sample=2.8e1
~~~

All three expressions are **float** literals in line protocol. Specifically:

~~~text
sensor_count value=100
~~~

`100` here **does not become an integer** just because it lacks a decimal point. If a field must be an integer, write `100i` or `100u` from the very first write. Float64 only represents integers exactly up to **2^53**; avoid storing very large counters as floats when exact precision is required.

### 3.2. Integer: the `i` suffix attaches directly to the number

~~~text
factory_counter,site=hcm error_count=3i
factory_counter,site=hcm correction=-2i
~~~

Invalid or differently-meaning examples:

| Syntax | What happens |
|---|---|
| `error_count=3` | This is a **float**, not a signed integer |
| `error_count=3i` | Valid signed integer |
| `error_count=3.5i` | Not a valid signed integer literal |
| `error_count="3"` | String; cannot run numeric aggregations without casting |
| `error_count=3 i` | Space separates the field set from timestamp; invalid syntax for the intended meaning |

Set min/max bounds before ingest. When counters approach limits, consider unsigned integers, splitting metrics, or dedicated storage; **never silently flip an existing field key to float or string**.

### 3.3. Unsigned integer: `u` suffix, negative numbers rejected

~~~text
network_traffic,host=gw01 bytes_rx=184467u
network_traffic,host=gw01 packets_rx=0u
~~~

Unsigned integers fit non-negative counters with large ranges. However, not all client libraries or downstream JSON consumers preserve full `uint64` precision; notably JavaScript `Number` only preserves integers up to `2^53 - 1`. Use an appropriate client integer type, `BigInt`, or string transport when full 64-bit precision is needed.

**Version note:** InfluxDB OSS 2.x and InfluxDB 3 Core/Enterprise document `u`; when running older InfluxDB 1.x releases, check unsigned support on your exact build and test a point before committing a production schema.

### 3.4. Boolean: `true` is not `"true"`

~~~text
device_state,site=hcm online=true
device_state,site=hcm alarm=false
device_state,site=hcm alarm=t
device_state,site=hcm online=FALSE
~~~

In line protocol, supported boolean representations include `t`, `T`, `true`, `True`, `TRUE` and `f`, `F`, `false`, `False`, `FALSE`. Standardize on `true`/`false` for readability and fewer integration bugs. `alarm="false"` is a **string**, not a boolean; `alarm=0` is a float, not a boolean.

Write-time boolean literals are **not identical** to query-language syntax. Flux, SQL, and InfluxQL each have their own rules for boolean constants and comparison operators; do not copy a raw line protocol token verbatim as a full query predicate.

### 3.5. String: use double quotes only

~~~text
machine_event,site=hcm message="sensor ready"
machine_event,site=hcm state="warning"
machine_event,site=hcm detail="said \"check now\""
~~~

Rules:

- `"warning"` is a string field; unquoted `warning` is **invalid** as a string field value.
- Single-quoted `'warning'` is not valid string field syntax in line protocol.
- Inside a string field value, escape **double quotes `\"`** and **backslashes `\\`** when they are literal data characters.
- Commas or spaces **inside a double-quoted string** do not need tag/field-key escaping.
- InfluxDB line protocol does not support objects, arrays, dates, or nulls as **distinct field types**. When the source is JSON, extract typed fields individually; serialize to a string only when you accept not querying individual nested attributes.

Very long strings increase storage and query cost, especially when stuffing full JSON logs; use time series for aggregatable event attributes and consider a log store or object store for bulky payloads.

## 4. Field keys: naming rules, case-sensitivity, and escaping

A field key is always a **string name**, e.g., `temperature_c`, `cpu_usage_pct`, `error_count`. Names should stay consistent across all devices/agents and carry **one clear business meaning**.

The following names are **different fields**:

~~~text
temperature_c
Temperature_C
temperature
temp_c
~~~

InfluxDB is case-sensitive. If each team writes a different style, the schema fragments and dashboards must juggle multiple columns; agree on `snake_case` or an equivalent convention.

### 4.1. Name by quantity, not by value

| Prefer | Avoid | Reason |
|---|---|---|
| `temperature_c=28.6` | `temperature_28_6=1i` | Values must not be embedded in field keys |
| `humidity_pct=60.2` | `humidity="60.2%"` | Numeric fields enable aggregation and threshold alerts |
| `error_count=3i` | `error_count="3"` | Keep integer type; avoid parse/cast at query time |
| `online=true` | `online="yes"` | Binary state belongs in boolean |
| `signal_dbm=-72.5` | `signal=-72.5` with no unit | Unit suffix prevents ambiguity |
| `event_type="overheat"` | Creating `overheat=true`, `low_battery=true` per ad-hoc type | Keeps column set bounded; if event types are many, consider a controlled `event_type` tag |

One field key must never simultaneously represent °C and °F, or CPU percentage and load factor, across different devices. Convert to a **standard unit before ingest** or choose names/metadata that cleanly separate them.

### 4.2. Escaping in line protocol

For table/measurement names, tag keys/values, and field keys, spaces, commas, and equals signs can act as syntax delimiters; escape them per the rules of each section:

| Section | Characters requiring escaping |
|---|---|
| Measurement/table | Comma `,` and space |
| Tag key / tag value | Comma `,`, equals sign `=`, and space |
| **Field key** | Comma `,`, equals sign `=`, and space |
| Field **string value** | Double quote `"` and backslash `\` |

Classic line protocol parser example (valid where the engine allows spaces in names):

~~~text
sensor\ room,site=ho\ chi\ minh temp\ c=28.6
~~~

However, **InfluxDB 3 Core enforces stricter naming rules**: table names, tag keys, and field keys must start with a letter or digit and use alphanumeric characters, `-`, or `_` per current documentation. Therefore, do not assume escaping accepted by a v1/v2 parser produces a **valid name** in v3. Cross-generation safe pattern:

~~~text
sensor_room,site=ho_chi_minh temp_c=28.6
~~~

When querying with SQL, identifiers with special characters or SQL keywords must be quoted per SQL identifier rules. In InfluxQL, field names are typically wrapped in double quotes. **Identifier quotes in SQL/InfluxQL** and **string-field quotes in line protocol** serve different purposes.

### 4.3. Never use the same name for a tag key and a field key

~~~text
# Anti-pattern: both tag status and field status
machine,site=hcm,status=active status="active"
~~~

On TSM v1/v2, duplicate names can cause queries to emit columns suffixed with `_1` and require `::tag`/`::field` qualifiers. InfluxDB 3 stores tags and fields as shared table columns and **rejects** column name collisions. Pick one clear role:

~~~text
# status as tag: fast grouping by state
machine,site=hcm,status=active temperature_c=28.6

# or status as string field: event value, no tag collision
machine,site=hcm status="active",temperature_c=28.6
~~~

These two lines are **two alternative designs**—do not write both simultaneously into the same v3 table, as `status` switches roles between tag and field. Decide before launching the data pipeline.

## 5. Can a field change type over time?

### 5.1. TSM in InfluxDB 1.x/2.x: per-shard constraint

On the TSM engine, **a field key in a measurement cannot change type within the same shard**. For example, in the same measurement:

~~~text
sensor_v1,site=hcm temperature_c=28.6 1735689600000000000
sensor_v1,site=hcm temperature_c=29i 1735689660000000000
~~~

If both timestamps fall into the **same shard**, the second point fails with an error such as:

~~~text
field type conflict: input field "temperature_c" on measurement
"sensor_v1" is type integer, already exists as type float
~~~

If points land in **different shards**, TSM can hold **multiple types** for the same field key across shards. That does not mean the schema is healthy: cross-shard queries can return missing/skewed results, unintended casts, or require type-specific separation. V2 documentation recommends `SHOW FIELD KEYS` to detect mixed field types and InfluxQL `"temperature_c"::float`/`::integer` when reading legacy inconsistent data.

**Never adopt "wait for the next shard and switch types" as a migration strategy.** Normalize at ingest or create a new field/measurement/bucket and migrate with verification.

### 5.2. InfluxDB 3 Core/Enterprise: schema-on-write, column constraints

InfluxDB 3 uses **schema-on-write**:

1. The first point written to a table creates or extends its schema: each field key becomes a typed column; tags become string columns.
2. Subsequent points are validated against existing column types.
3. Reusing the same field key with a different type is rejected as a **schema conflict**; there is no TSM-style "change type in a new shard" loophole.
4. You can add **new field keys** to a table within column limits, but cannot freely redefine an existing column's type by writing a different value kind.

~~~text
# First write: schema sets temperature_c = float64
sensor_v3,site=hcm,device=s17 temperature_c=28.6 1735689600000000000

# Valid: same field key, same float64
sensor_v3,site=hcm,device=s17 temperature_c=29.0 1735689660000000000

# Type mismatch if sent to the same table/database:
sensor_v3,site=hcm,device=s17 temperature_c=30i 1735689720000000000
~~~

Even if a device updates firmware, never emit `temperature_c=30i` when the schema expects float. Normalize to `temperature_c=30.0` in the adapter/Telegraf before writing.

### 5.3. Generation comparison

| Aspect | InfluxDB 1/2 (TSM) | InfluxDB 3 Core/Enterprise |
|---|---|---|
| Field value types | Float, signed int, unsigned int (version-dependent), boolean, string | Float, signed int, unsigned int, boolean, string |
| Adding a new field | Created on point write, no `CREATE TABLE` needed | Added to schema-on-write on point write |
| Same field key, different type | Rejected within the **same shard**; can exist across shards | Rejected due to **table column type mismatch** |
| Missing field at a timestamp | No field value stored for that point | Corresponding row column reads as `NULL` |
| Field and tag sharing a name | Can cause ambiguous query output | Disallowed as duplicate column name |
| Querying field values | InfluxQL or Flux depending on generation | SQL or InfluxQL; **Flux is not supported** |
| Changing data types safely | New field/measurement/bucket and backfill; cast on query if needed | Create new field/table and backfill; keep column schema stable |

**Table scope:** these describe general mechanisms and documented product behavior. Managed Cloud offerings have distinct quotas, schema limits, permissions, and API variants; when troubleshooting errors, confirm both **product** and **version**.

## 6. Missing field values, null, and sparse schemas

Not every sensor measures every value at every sample. Suppose a device reports temperature and humidity, but one humidity read fails:

~~~text
env,site=hcm,device=s17 temperature_c=28.6,humidity_pct=62.1 1735689600000000000
env,site=hcm,device=s17 temperature_c=28.7 1735689660000000000
~~~

The second sample contains only `temperature_c`. Do not fill `humidity_pct=0` because zero is a **real numeric measurement** that skews AVG/MIN and alerts. Meanwhile, line protocol has **no `NULL` field literal** such as `humidity_pct=null`; that token is invalid as a typed null.

In InfluxDB 3, when SQL reads the row missing `humidity_pct`, that column appears as `NULL`. Aggregates like `AVG(humidity_pct)` skip `NULL`, making sample count differ from total row count; engineers must account for this in KPIs and alerts.

**Three sensible design patterns:**

1. **Omit the unmeasured field** while continuing to write measured quantities, and track per-field sample counts in reports.
2. Write an accompanying quality field like `humidity_valid=false` or diagnostic error code like `sensor_error_code=12i` if business logic must distinguish "read failed" from "not sent."
3. If a device stops sending **all** points, use missing-data/heartbeat alerts rather than trying to emit fieldless points.

Never pack a single table with thousands of rarely populated fields. InfluxDB 3 warns that **wide/sparse schemas** increase write, storage, and query resource costs. Group similar telemetry into measurements/tables with stable structures.

### 6.1. Can a field value be "deleted" by writing null?

No. Line protocol has no command to "set field to NULL" on an existing point. Data deletion, schema updates, and retention depend on the InfluxDB version; never use empty values like `field=` or `field=""` to implicitly delete a measurement. `field=""` is an **empty string of string type** and will conflict if the field is numeric.

## 7. Arithmetic, alerting, and query behavior

Time-series workloads typically compute means, maxima, rates, percentiles, or threshold checks. Field types directly govern results:

| Quantity | Suitable field | Notes |
|---|---|---|
| Temperature 28.6 °C | `temperature_c=28.6` | Float because fractional |
| Error count in cycle | `error_count=3i` | Integer; zero genuinely means zero errors |
| Total bytes received | `bytes_rx=900u` | Unsigned counter; handle resets/wraps when computing rates |
| Connection state | `online=true` | Boolean; compute uptime ratios explicitly |
| Event type | `event_type="overheat"` or controlled tag `event_type=overheat` | Choose based on filtering/grouping needs and cardinality |

**Aggregations to handle carefully:**

- `AVG(temperature_c)` works cleanly on float fields; unlike averaging strings `"28.6"`.
- `SUM(error_count)` requires knowing whether it is an **absolute counter** or **new errors per interval**, avoiding summing snapshots of cumulative counters.
- `MAX(bytes_rx) - MIN(bytes_rx)` can fail across counter resets; calculate deltas/rates respecting counter semantics and sampling intervals.
- When `online` is boolean, do not assume every engine implicitly converts `true` to 1 in all aggregates; cast/transform explicitly in your query tool when computing percentages.
- Missing/null reads do not equal 0. "Threshold exceeded" and "no data" alerts require two separately tested rules/conditions.

## 8. Querying fields accurately by version

For comparison, assume InfluxDB holds measurement/table `factory_sensor` with float field `temperature_c` and tag `site`.

### 8.1. InfluxDB 1.x — InfluxQL

~~~sql
-- Run against InfluxDB 1.x in the database containing factory_sensor.
SELECT MEAN("temperature_c") AS "mean_temp"
FROM "factory_sensor"
WHERE time >= now() - 1h AND "site" = 'hcm'
GROUP BY time(5m);
~~~

Inspect field schema in InfluxQL:

~~~sql
SHOW FIELD KEYS FROM "factory_sensor";
~~~

`SHOW FIELD KEYS` on TSM can return **multiple types** for one field if data spans different shards. You can use `SELECT "temperature_c"::float FROM "factory_sensor"` in InfluxQL queries for inconsistent history, though fixing the ingest source is best.

### 8.2. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "factory_metrics_30d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Typical Flux result layout:

| Column | Example value | Meaning |
|---|---|---|
| `_measurement` | `factory_sensor` | Measurement |
| `_field` | `temperature_c` | **Field key** |
| `_value` | `28.6` | **Field value** |
| `_time` | `2025-01-01T00:00:00Z` | Timestamp |
| `site` | `hcm` | Tag |

If a dashboard receives `_value` as strings, check **type before aggregating** rather than expecting `mean()` to parse text. InfluxQL compatibility on InfluxDB 2.x requires DBRP mapping; do not run this Flux example on InfluxDB 3.

### 8.3. InfluxDB 3 Core/Enterprise — SQL

~~~sql
-- SQL for InfluxDB 3 Core/Enterprise; factory_sensor is a table.
SELECT
  time,
  site,
  device,
  temperature_c,
  humidity_pct,
  online
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
ORDER BY time DESC
LIMIT 100;
~~~

Aggregate by device:

~~~sql
SELECT
  device,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  COUNT(temperature_c) AS valid_temperature_samples
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY device
ORDER BY device;
~~~

SQL returns multiple fields directly as columns. InfluxDB 3 also supports **InfluxQL**:

~~~sql
-- Send via the InfluxDB 3 InfluxQL endpoint/CLI.
SELECT MEAN("temperature_c")
FROM "factory_sensor"
WHERE time >= now() - 1h
GROUP BY "device";
~~~

**Do not mix languages:** InfluxDB 3 does not provide native Flux. `WHERE time >= now() - INTERVAL '1 hour'` is SQL syntax; `WHERE time >= now() - 1h` is InfluxQL syntax—they are not interchangeable.

## 9. Short lab: writing all five types to InfluxDB 3 Core

> **Environment:** **InfluxDB 3 Core** installed and running, valid admin token in `INFLUXDB3_AUTH_TOKEN`; CLI `influxdb3` targeting default host `http://127.0.0.1:8181`. If using a different CLI version, check its help output. Write commands **omit timestamps** so the server assigns current time, allowing `now() - 1h` queries to match immediately.

### Step 1 — Create a lab database

~~~bash
influxdb3 create database field_types_lab
~~~

Databases are used in this lab; do not confuse them with InfluxDB 2 "buckets" in the native InfluxDB 3 CLI.

### Step 2 — Write the first point

~~~bash
influxdb3 write --database field_types_lab \
  'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=62.1,battery_mv=3300i,bytes_rx=900u,online=true,state="ok"'
~~~

Types created on first write:

~~~text
time           = server-assigned timestamp
site, device   = tag columns / strings
temperature_c  = float64
humidity_pct   = float64
battery_mv     = int64
bytes_rx       = uint64
online         = boolean
state          = string
~~~

### Step 3 — Write another point matching the schema

~~~bash
influxdb3 write --database field_types_lab \
  'factory_sensor,site=hcm,device=s18 temperature_c=29.1,humidity_pct=61.8,battery_mv=3298i,bytes_rx=945u,online=true,state="ok"'
~~~

### Step 4 — Query to verify

~~~bash
influxdb3 query --database field_types_lab \
  "SELECT time, device, temperature_c, battery_mv, bytes_rx, online, state
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC"
~~~

**Expected result:** Points for `s17` and `s18`; `battery_mv` and `bytes_rx` are integer columns, `temperature_c` is float, `online` is boolean, `state` is string.

### Step 5 — Intentionally trigger a schema error and fix it

~~~bash
# In the lab database, temperature_c is already established as float.
# The following line intentionally mismatches the type; InfluxDB 3 should reject it.
influxdb3 write --database field_types_lab \
  'factory_sensor,site=hcm,device=s17 temperature_c=30i'
~~~

The system should not silently change the column type of `temperature_c`. Write it with the matching type:

~~~bash
influxdb3 write --database field_types_lab \
  'factory_sensor,site=hcm,device=s17 temperature_c=30.0'
~~~

Or, if this is **genuinely** a different integer quantity, create a clearly named new field such as `sample_count=30i`; never reuse `temperature_c` for counts.

### Step 6 — Extra test: float, integer, and string do not substitute for one another

~~~text
# Syntax reading: these are five distinct types; do not send them sequentially
# to the same field key/schema if you expect all writes to succeed.
type_demo float_sample=42
type_demo int_sample=42i
type_demo text_sample="42"
type_demo bool_sample=true
type_demo uint_sample=42u
~~~

**Never run labs in production.** Only send "intentional type mismatch" lines to a test database, because on Core/Enterprise the initial point write shapes the schema affecting other writers.

## 10. Telegraf: normalizing types before sending to InfluxDB

Telegraf collects metrics from input plugins (CPU, HTTP, MQTT, Kafka, files, sensors, etc.), passes them through processors, and sends them via output plugins. When multiple firmware versions or input parsers emit the same field, **converter** standardizes types before data enters the database.

Example `telegraf.conf` snippet for InfluxDB 3 Core using a Telegraf release with `outputs.influxdb_v3`:

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[processors.converter]]
  [processors.converter.fields]
    float = ["usage_user", "usage_system", "usage_idle"]

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  database = "field_types_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

This is a **configuration snippet** illustrating float normalization for CPU metrics. You can configure converter rules for fields arriving as strings or integers from heterogeneous inputs:

~~~toml
[[processors.converter]]
  [processors.converter.fields]
    float = ["temperature_c", "humidity_pct"]
    integer = ["error_count", "battery_mv"]
    unsigned = ["bytes_rx"]
    boolean = ["online"]
~~~

**Do not enable both converter blocks at once unless needed.** Pick one rule set matching real measurement/field names, place processors before outputs, and test per input. Converter can **drop values that fail conversion**; if a device emits `temperature_c="sensor disconnected"`, never coerce it to 0—detect the error and raise an appropriate alert.

For InfluxDB OSS v2, the output is `outputs.influxdb_v2` with `organization`, `bucket`, and a v2 token; for InfluxDB 1.x it is typically `outputs.influxdb`. Some v3 Cloud services only expose compatibility write APIs, so **do not select an output plugin solely based on the "v3" label**. Verify the target API and Telegraf version.

To dry-run the parse/processor pipeline:

~~~bash
telegraf --test --config ./telegraf.conf
~~~

Inspect the line protocol emitted to stdout: `temperature_c=28.6`, `error_count=3i`, `online=true`, instead of `"28.6"`, `3`, or `"true"`. `telegraf --test` primarily validates **inputs/processors**; verify actual writes and server schemas via separate queries. For certain service-style inputs, test mode may not capture full samples; always verify live agent behavior.

## 11. Fields and duplicate points: never use overwrites to arbitrarily patch data

In InfluxDB, **point identity** consists of measurement/table + tag set + timestamp. **Field keys/values do not give a point a distinct identity.**

~~~text
# Same table, same tags, same timestamp: two writes to the same identity
machine,site=hcm,device=s17 temperature_c=28.6 1735689600000000000
machine,site=hcm,device=s17 temperature_c=29.1 1735689600000000000
~~~

- **TSM InfluxDB 1/2:** duplicate points generally merge field sets, and on key collisions the newer write takes precedence per TSM semantics.
- **InfluxDB 3 Core:** field sets may be merged, yet **which value wins for a colliding field key is not guaranteed**. Buffers, flush timing, compaction, and ingest nodes can affect outcomes. Never rely on "writing a point at the same timestamp with a new value" as a guaranteed state update.

Safe pattern for device state tracking on InfluxDB 3:

~~~text
machine_status,device=s17 state="running",temperature_c=28.6 1735689600000000000
machine_status,device=s17 state="stopped",temperature_c=27.3 1735689660000000000
~~~

Both events carry **distinct timestamps**; query `ORDER BY time DESC LIMIT 1` to obtain the latest state. If events can genuinely collide on timestamp, apply a source-side dedup/upsert strategy and explicit event ordering rules rather than adding a `version` field expecting it to change the point key.

## 12. Good field design for metrics, sensors, and events

### 12.1. System metrics

~~~text
host_metrics,host=web01,region=ap-southeast-1 cpu_pct=72.4,memory_used_bytes=8396800u,disk_busy=true
~~~

- Tags `host`/`region` enable filtering by machine and location.
- Float `cpu_pct` captures utilization percentage; uint `memory_used_bytes` captures non-negative byte counts.
- Boolean `disk_busy` stores a status flag, though to measure degree of saturation you should add a float field `disk_util_pct` rather than inferring from a flag.

### 12.2. IoT sensors

~~~text
sensor_metrics,site=hcm,device=s17 temperature_c=28.6,humidity_pct=62.1,voltage_v=3.28,online=true
~~~

Quantities that will be averaged stay **float**; types must remain consistent across firmware updates or milli-unit to unit scaling changes.

### 12.3. Operational events

~~~text
factory_events,site=hcm,device=s17 event_type="overheat",severity=2i,acknowledged=false
~~~

When frequent filtering by `event_type` is needed and the set of event types is controlled, consider making `event_type` a **tag** (string) while keeping `severity=2i` and `acknowledged=false` as fields. Never create a new field per event ID, and avoid placing unbounded `event_id` values into TSM tags without assessing cardinality.

### 12.4. Distinguishing "units" from "types"

| Source quantity | Normalize before writing | Recommended field |
|---|---|---|
| Temperature from firmware in °F | Convert to °C per contract | `temperature_c` float |
| Battery in integer millivolts | Keep mV or convert to V consistently | `battery_mv` integer **or** `voltage_v` float |
| CPU load from text `"72.4"` | Parse number, validate 0–100 range | `cpu_pct` float |
| State `"ON"`/`"OFF"` | Normalize to boolean per device spec | `online` boolean |
| Monotonic byte counter | Define wrap/reset handling and measurement rules | `bytes_rx` unsigned |

Do not switch these fields between integer/float/string day by day; if the schema must change, design a new field name or new table with a backfill process.

## 13. Common mistakes

| Scenario | Symptom | Cause and fix |
|---|---|---|
| Write `temp=28` then `temp=29i` | Field type conflict | First point is float, second is integer; normalize with `29.0` |
| Write `online="true"` | Boolean query fails | Quotes make the value a string; write `online=true` |
| Write `count="42"` | SUM/MEAN fails numerically | String instead of integer; write `count=42i` |
| Write `temp=` | Parser error | Missing field value; omit field or record a separate error state |
| Dynamic field keys `temp_s17`, `temp_s18` | Overly wide table | Use key `temperature_c` with tag `device=s17` |
| Same name `status` for tag and field | Confusing queries or v3 write rejection | Use distinct names or pick one role |
| Device sends `voltage_v=3.3` and `voltage_v="3.3"` | Conflict, dropped points | Parse at input/Telegraf, enforce schema |
| Store huge counters as float | Least-significant digits lost | Use `int64`/`uint64` and 64-bit-safe clients |
| Repeat same timestamp+tags to update state | Non-deterministic result on v3 Core | Write new event with new timestamp; query latest state |
| Write `value=0` for "missing" | Skewed averages/alerts | Omit missing field, add quality flag/heartbeat |

### Workflow for resolving a "field type conflict"

1. **Pinpoint the scope:** database/bucket, measurement/table, field key, and timestamp being rejected.
2. **Inspect raw line protocol** before parser transforms: `value=42` (float), `42i` (integer), `"42"` (string), `true` (boolean).
3. **Check existing schema** at destination: on v1/v2 use `SHOW FIELD KEYS` and compare shards; on v3 use supported schema metadata queries for your version.
4. **Fix the data source:** enforce proper typing at the codec, Telegraf converter, or ingestion service and monitor dropped samples.
5. If meaning/type must genuinely change, **create a new key/table** and migrate data with reconciliation; never silently change type in the same field.
6. Monitor write error metrics/logs, rejected point counts, and schema changes; backfill lost points if source data remains available.

## 14. Quick verification tests and self-check questions

### Pre-deployment test cases

| Case | Field set line | Expected type | Accepted? |
|---|---|---|---|
| A | `temp=28` | Float | Yes |
| B | `temp=28i` | Signed integer | Yes if `temp` schema is not already locked to another type |
| C | `temp=28u` | Unsigned integer | Yes if target schema/engine supports it without conflict |
| D | `temp="28"` | String | Yes if new field is defined as string |
| E | `online=true` | Boolean | Yes |
| F | `online="true"` | String | **Syntactically** valid; schema error if `online` is already boolean |
| G | `status='ok'` | Not valid string field syntax | No |
| H | `alarm_count=-1u` | Unsigned cannot be negative | No |
| I | `humidity_pct=null` | No null literal exists | No |
| J | `error_count=42i` | Signed integer | Yes if field schema matches |

**Note:** In this table, "Yes" means the parser accepts it **when the field has no conflicting schema type**; it does not mean sending all cases sequentially into one table/field will succeed.

### Exercise 1 — Classify components

Given the line:

~~~text
gateway,site=hcm,model=g1 rpm=1800i,temperature_c=31.2,healthy=true,diagnostic="ok" 1735689600000000000
~~~

Identify field keys, value types, tags, and timestamp.

**Suggested answer:** Field keys `rpm` (int64), `temperature_c` (float64), `healthy` (bool), `diagnostic` (string); tag keys `site`, `model` with values `hcm`, `g1`; Unix epoch nanoseconds timestamp equal to `2025-01-01T00:00:00Z`.

### Exercise 2 — Fix mistyped line protocol

New firmware sends:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c="30.1",error_count=4,online="true"
~~~

In the production schema, `temperature_c` is float, `error_count` is int64, and `online` is boolean. Fix this line.

**Answer:**

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=30.1,error_count=4i,online=true
~~~

### Exercise 3 — Changing types across shards and tables

You wrote `count=100` and now want to write `count=101i`. How do TSM and v3 behave differently?

**Answer:** The first point establishes `count` as float; TSM rejects type conflicts **within the same shard** (another shard may accept a different type, resulting in inconsistent history). InfluxDB 3 confirms the field is already a float column and rejects the integer write per table schema. The right approach is keeping float `101.0` if the existing schema genuinely measures a float, or designing a new field/table if `count` must truly be an integer.

### Exercise 4 — Latest state

A device writes `state="running"` then `state="stopped"` with the same tag set and timestamp to "update" state. Why is this unreliable on InfluxDB 3?

**Answer:** Point identity collides; Core does not guarantee last-write-wins on conflicting fields during flush/compaction. Write events with new timestamps (append-only) and query the latest state by `time`, or use a system with explicit update semantics.

### Exercise 5 — Schema design

Two devices report temperature: device A sends numeric `29.5` °C, device B sends string `"85.1"` °F. How do both write into the same `sensor_metrics` table?

**Answer:** A parser normalizes both sources to °C as floats—e.g., A `temperature_c=29.5`, B `temperature_c=29.5` (85.1 °F equals 29.5 °C)—with a `device` tag; never send the raw °F string into an existing float field. Also test rounding tolerance and out-of-range input handling.

## 15. Takeaways and reference sources

**Five core principles:**

1. **Field keys name quantities**, field values carry types; `42` = float, `42i` = signed integer, `42u` = unsigned integer, `"42"` = string.
2. **Tags are always string-valued**, whereas fields can be numeric, string, or boolean. Pick roles based on filtering/grouping needs and semantics.
3. **Types must stay stable:** TSM locks types per shard, while InfluxDB 3 enforces table column schemas.
4. **Missing values are not zero**; field values have no null literal in line protocol.
5. **Do not overwrite the same point as a reliable update on InfluxDB 3 Core**; prefer append-only writes and querying the newest event.

Cross-check while learning and deploying:

- [InfluxDB 3 Core — Line protocol reference, field types, escaping, and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
- [InfluxDB 3 Core — Schema design: fields/tags, schema-on-write, wide/sparse schemas](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
- [InfluxDB 3 Core — Get started: write data](https://docs.influxdata.com/influxdb3/core/get-started/write/)
- [InfluxDB 3 Core — Troubleshoot rejected points](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/)
- [InfluxDB 3 Core — Basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/)
- [InfluxDB OSS v2 — Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
- [InfluxDB OSS v2 — Field type discrepancies and duplicate points FAQ](https://docs.influxdata.com/influxdb/v2/reference/faq/)
- [InfluxDB 1 OSS — Line protocol reference and shard field types](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
- [Telegraf — Converter Processor Plugin](https://docs.influxdata.com/telegraf/v1/processor-plugins/converter/)
- [Telegraf — Environment variable syntax in configuration](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/)

**Bottom line:** When InfluxDB reports a type error, inspect the **actual field value sent** and the **recorded schema**, rather than only looking at the field name. A consistent data contract across devices, Telegraf, InfluxDB, and query tools ensures accurate metrics, reliable alerts, and fewer bugs when upgrading from v1/v2 to v3.
