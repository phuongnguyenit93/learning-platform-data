# Point, timestamp, tag set, and field set

## Lesson objectives

InfluxDB belongs to the family of time-series databases, typically receiving time-stamped observations such as host CPU, sensor temperature, device status, or operational events. To write data accurately, learners need to understand **what a point is**, **what moment the timestamp locates**, **what context the tag set describes**, and **what measured values the field set contains**. These four concepts directly affect queryability, retention, alerting, and performance when data is ingested via Telegraf.

In the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, this lesson focuses on the **data model** of a single measurement point. The illustrative syntax is **InfluxDB Line Protocol**, used across multiple InfluxDB generations; storage container names and query languages are explicitly specified per branch to avoid mixing InfluxDB 1/2 with InfluxDB 3.

After this lesson, you can:

1. Break a Line Protocol line into measurement/table, tag set, field set, and timestamp.
2. Explain how a **series key** differs from a **point identity**, and when two writes collide on the same point.
3. Choose the right **tags** for filtering/grouping, **fields** for measured values, and appropriate data types.
4. Write the correct timestamp precision, distinguishing event occurrence time from server ingestion time.
5. Distinguish duplicate point write behavior between InfluxDB 1/2 and InfluxDB 3 Core, along with operational risks.

## 1. A point is a time-stamped unit of observation

Consider sensor device `sensor-07` installed at `factory-a`. At 00:00:00 UTC on 2025-01-01, it measures temperature 27.4 °C, humidity 61%, battery 3740 mV, and normal operating status. Represent one **point** in Line Protocol:

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,humidity_pct=61.0,battery_mv=3740i,ok=true 1735689600000000000
```

Split this line into four parts:

| Component | Value from example | Role |
|---|---|---|
| **Measurement / table** | `environment` | Group of data of the same kind. InfluxDB 1/2 typically calls it **measurement**; InfluxDB 3 typically calls it **table** |
| **Tag set** | `device_id=sensor-07,site=factory-a` | Set of **string** key–value pairs describing the source and context of the observation; **optional** |
| **Field set** | `temperature_c=27.4,humidity_pct=61.0,battery_mv=3740i,ok=true` | Set of measured key–value pairs; **at least one field is required** |
| **Timestamp** | `1735689600000000000` | Observation time, Unix epoch **nanoseconds**; **can be omitted** to let the server assign receive time |

Detailed breakdown:

- **`environment`** is the logical name of the observation group, not a database/bucket name.
- **`device_id` and `site`** are **tag keys**; `sensor-07` and `factory-a` are **tag values**, all treated as strings.
- **`temperature_c`, `humidity_pct`, `battery_mv`, and `ok`** are **field keys**. Their field values are float, float, signed integer, and Boolean respectively; the `i` suffix denotes an integer.
- **Timestamp** applies to the entire point. Even with four fields, this is still **one write line, one point** at the same time and with the same tag set.

**You do not need one point per field.** Values belonging to the same measurement event, tag set, and timestamp should usually be written in **one field set**. If temperature and humidity come from two different sensor units, consider separate series/tables or tags distinguishing the source rather than forcing them into an artificial single observation.

### General Line Protocol syntax

```text
<measurement_or_table>[,<tag_key>=<tag_value>[,...]] <field_key>=<field_value>[,<field_key>=<field_value>...] [<unix_timestamp>]
```

The **first unescaped space** separates measurement+tags from fields. The **next unescaped space**, if present, separates fields from the timestamp. Tag or field pairs are separated by commas `,`, and key–value pairs use `=`. Each line ending with LF (`\n`) represents one point; multiple lines form a batch.

```text
# 1 point with no tags, server-assigned timestamp:
cpu usage=19.5

# 1 point with two tags, two fields, explicit timestamp (nanoseconds):
cpu,host=web-01,region=ap-southeast-1 usage=19.5,cores=8i 1735689600000000000

# 2 points with the same measurement/tag set but different timestamps:
cpu,host=web-01 usage=19.5 1735689600000000000
cpu,host=web-01 usage=21.0 1735689660000000000
```

Lines starting with `#` are comments in Line Protocol. When testing with HTTP tools, send data lines without comments if the client or intermediary does not handle comments as expected.

## 2. Tag set: identifying context and grouping data

A **tag set** is the collection of `tag_key=tag_value` pairs attached to a point. Tags are suitable for **source identifiers**, **relatively stable classification labels**, and **frequent filter/group-by conditions**.

| System | Reasonable tags | Reason |
|---|---|---|
| Host metrics | `host=web-01`, `region=ap-southeast-1`, `env=prod` | Filter CPU by host, compare across environments/regions |
| Sensors | `device_id=sensor-07`, `site=factory-a`, `line=line-2` | Inspect history of a device or area |
| Events | `service=payment`, `severity=warning` | Count events by service/severity |

**Tag values are always strings**, even when they look like numbers or Booleans:

```text
sensor,device_id=007,enabled=true temperature_c=26.8
```

Here `007` is not the integer 7; `enabled=true` in the tags section is semantically the **string `"true"`**. In contrast, `temperature_c=26.8` in the field set is a **float**.

Key distinctions:

- **A tag set is a set**, so `host=web-01,env=prod` and `env=prod,host=web-01` carry the same logical keys and values; **sort tag keys consistently** (usually alphabetically) to keep generation consistent and benefit processing/compression.
- **Tag keys/values are case-sensitive**: `host` differs from `Host`; `prod` differs from `Prod`.
- **Tags can be absent**; not every point needs all tags of the measurement. When a tag is missing, do not silently infer it as another value.
- **Do not use empty tag values**; if there is no value, omit the tag. Do not write `site=` to express "unknown location."
- In InfluxDB 1/2 with the **TSM** engine, tags are indexed, making tag filtering efficient. However, too many tag combinations increase **series cardinality** and index/memory cost. InfluxDB 3 has a different storage layout and cardinality optimization; do not directly apply v1/v2 index limits/risks to v3.

### How does a tag set differ from a series key?

A **series key** in the InfluxDB TSM time-series model is defined by:

```text
series_key = measurement + set of (tag_key, tag_value)
```

Example:

```text
cpu,env=prod,host=web-01 usage=10.2 1735689600000000000
cpu,host=web-01,env=prod usage=11.4 1735689660000000000
cpu,env=prod,host=web-02 usage=15.9 1735689600000000000
```

The first two lines share the **same series key** even though the tag order is swapped; the third line is a **different series** because `host` differs. A series contains many points over time. In InfluxDB 3, you can think of **the same tag set on a table** as a group of observations for the same object; a **row's primary key** is based on **tag set + timestamp** (within the table scope).

## 3. Field set: recorded quantities and states

The **field set** contains one or more `field_key=field_value` pairs. Unlike tags, fields allow **numeric, string, and Boolean** values. Fields typically vary over time, such as power, temperature, connection status, or error messages.

| Field syntax | Data type | Meaning |
|---|---|---|
| `temperature_c=27.4` | 64-bit Float | Continuous measurement |
| `packets=1200i` | 64-bit Signed integer | Integer counter |
| `counter=1200u` | 64-bit Unsigned integer (on supported versions) | Non-negative counter |
| `enabled=true` | Boolean | True/false flag |
| `state="running"` | String | Text status |
| `ratio=1.25e-3` | Float | Floating-point number in scientific notation |

Common mistakes:

- `voltage=5` **defaults to float**, while `voltage=5i` is a signed integer. Do not confuse `=5` with an integer.
- `active="true"` is a **string**; `active=true` is a **Boolean**.
- `firmware="2.4.1"` is a double-quoted string. In the fields section, strings cannot omit double quotes like tag values.
- Missing values **do not automatically become 0**. Line Protocol has no general `NULL` literal to write an empty field value; normally omit the field, and in wide query results that column may appear as `null` for that row.
- You cannot write a point with only measurement/tags and **no fields**.

Example of the same measurement with different numbers of fields across samples:

```text
sensor,device_id=sensor-07 temperature_c=27.4,humidity_pct=61.0 1735689600000000000
sensor,device_id=sensor-07 temperature_c=27.7 1735689660000000000
```

The second point omits `humidity_pct`; this means **no humidity was recorded in this measurement**, which differs from "humidity is 0" and differs from "keeping 61.0." In a wide table result, that cell may appear as `null`.

### Choosing tag or field?

Start by asking **"Will we frequently filter/group points by this attribute?"**, then examine stability and value distinctness:

| Attribute | Initial recommendation | Reason / exception |
|---|---|---|
| `host`, `site`, `device_id` | Tag | Identifies the device or source to query |
| `temperature_c`, `cpu_usage_pct` | Field | Continuously changing numeric quantity |
| `severity` in event logs | Tag if few labels and frequently filtered | Filter/aggregate by severity |
| Free-form `message` | String field | High value variety, not useful as a series tag |
| Unique `request_id`, `event_id` | Evaluate carefully by product | As a tag, can cause massive series cardinality in TSM v1/v2; as a field, **does not distinguish points with identical timestamps** |
| Machine `status` | Either tag or field | Tag if grouping by state is primary; field if storing state values as observed readings |

**There is no absolute rule** that "IDs are always tags" or "strings are always fields." The right model depends on **query patterns**, expected cardinality, and the actual engine. Avoid putting timestamps or continuous numeric readings into tags.

## 4. Timestamp: observation time, not just a long number

A point's **timestamp** is the time of observation on the timeline. InfluxDB stores timestamps as Unix epoch values referenced to UTC. **One point has one timestamp** regardless of how many fields it carries; it does not carry a separate timezone as a data-distinguishing attribute.

Example of the same instant 2025-01-01 00:00:00 UTC:

| Sent precision | Integer in Line Protocol | Interpretation |
|---|---:|---|
| `s` / second | `1735689600` | Unix seconds |
| `ms` / millisecond | `1735689600000` | Unix milliseconds |
| `us` / microsecond | `1735689600000000` | Unix microseconds |
| `ns` / nanosecond | `1735689600000000000` | Unix nanoseconds |

**Digit count does not carry units by itself.** To prevent errors, pass **precision with the request**; v1/v2 write APIs typically default to `ns`, whereas the **native v3 write API** can auto-detect from timestamp magnitude (`precision=auto`). Passing explicit precision is still safer, especially for timestamps near epoch or historical data. Both InfluxDB 1/2 and 3 represent timestamps up to nanosecond resolution, but **endpoint precision parameter syntax differs**.

### Optional in Line Protocol, always present in stored data

```text
# Without timestamp: server uses time at write
cpu,host=web-01 usage=15.0

# Explicit timestamp of when the sensor measured
cpu,host=web-01 usage=15.0 1735689600000000000
```

Omitting timestamps is especially dangerous for **delayed-delivery** systems. For instance, an offline sensor measures at 09:00 and reconnects at 10:30. If the point lacks a timestamp, the database assigns **10:30** as receive time; reports keyed on measurement time will be wrong. If latency analysis is needed, you can add `ingested_at` or `received_at` as an appropriate **field**, while the point timestamp reflects the **event time** agreed in the data contract.

Best practices:

1. Synchronize device/agent clocks via NTP or an equivalent mechanism; normalize timestamps to UTC before writing.
2. With Telegraf, verify whether processors/inputs preserve the original timestamp or let the agent generate one.
3. Use the **minimum resolution sufficient to distinguish events**; synthetic nanoseconds do not turn per-minute readings into nanosecond-accurate data.
4. Avoid **future timestamps** from clock skew, or overly old points outside retention; these cause dashboards/alerts to appear as though data is missing.
5. With v3 Core, when using historical timestamps, pay attention to the **historical query range limit** of your Core instance; the fixed 2025 timestamps in this lesson are for understanding data only and do not guarantee that current-time queries will return them.

### Precision is set at the API, not inside the timestamp string

The same numeric prefix can represent vastly different times:

```text
# When precision=s:
cpu,host=web-01 usage=21.7 1735689600

# When precision=ns:
cpu,host=web-01 usage=21.7 1735689600000000000
```

In v2, a request is typically `POST /api/v2/write?org=...&bucket=...&precision=s`. In **InfluxDB 3 Core**, the native API is `POST /api/v3/write_lp?db=...&precision=second`; v1/v2 compatibility APIs use their own precision names (`s`, `ms`, `us`, `ns`). Do not blindly copy `precision=second` from native v3 to a v2 endpoint.

## 5. Point identity and handling duplicate writes

One of the most important misconceptions is thinking that **field keys are part of the key that distinguishes a point**. In Line Protocol logic, within the same storage container and measurement/table:

```text
identity_of_point = (measurement_or_table, tag_set, timestamp)

series_key          = (measurement_or_table, tag_set)
```

**The field set is the payload of the point, not a key to create independent points at the same timestamp.** Storage containers such as databases/buckets define the data scope and must still be specified when comparing two points across environments.

### Illustrating three cases

```text
# A: s-01, T0
sensor,device_id=s-01,site=a temperature_c=25.5,battery_pct=88.0 1735689600000000000

# B: s-01, T1: same series, DIFFERENT point from A due to timestamp
sensor,device_id=s-01,site=a temperature_c=25.7 1735689660000000000

# C: s-02, T0: DIFFERENT point from A due to device_id tag
sensor,device_id=s-02,site=a temperature_c=23.1 1735689600000000000

# D: s-01, T0: COLLIDES with A's identity despite different fields
sensor,site=a,device_id=s-01 humidity_pct=59.0 1735689600000000000
```

There are **two series keys** (`s-01` and `s-02`) and **three distinct point identities** (`s-01/T0`, `s-01/T1`, `s-02/T0`). Line D has a different tag order than A, yet **does not create a fourth independent point**.

### Important: duplicate-point behavior depends on the generation

| Branch | Two writes with same measurement/table + tag set + timestamp |
|---|---|
| **InfluxDB 1.x / 2 OSS, TSM** | Field sets are **merged**; if the same field key has a different value, **the newer write wins** per documented TSM duplicate-point semantics |
| **InfluxDB 3 Core** | Field sets may be merged, but **overwriting a duplicate field does not deterministically guarantee which value is kept**; results can depend on buffers, flushes, compaction, and processing order |
| **Other InfluxDB 3 products** | Check the exact product/version/engine documentation; **do not assume** "last write wins" when migrating from TSM |

Conflict example:

```text
cpu,host=web-01 usage=18.0,cores=8i 1735689600000000000
cpu,host=web-01 usage=22.0 1735689600000000000
```

- With **TSM v1/v2**, the result after both writes is a point at that timestamp with `usage=22.0` and `cores=8i`.
- With **InfluxDB 3 Core**, **never build business logic depending on `usage=22.0` after a duplicate write**; a different value may be observed depending on internal processing. Adding `version=2i` in the **field set** does not make the point unique either.

For sensors/events that must preserve every update, **prefer append-only writes with distinct timestamps**. If two events truly share the same timestamp (at the chosen resolution), use a distinguishing identifier suited to query needs and engine cardinality traits. Never use duplicate writes as a reliable **UPDATE** mechanism on InfluxDB 3 Core.

## 6. Data types, escaping, and naming conventions

Line Protocol is compact but **sensitive to whitespace and delimiters**. A single escaping error can break how the parser splits tag set/field set or cause a value to be misinterpreted as the wrong type.

### 6.1. Valid and invalid cases

| Data line | Analysis |
|---|---|
| `cpu,host=web-01 usage=25.5` | Valid; tag `host`, float field `usage`, server-assigned timestamp |
| `cpu,host=web-01 usage=25i` | Valid; signed integer field |
| `cpu,host=web-01 state="degraded"` | Valid; quoted string field |
| `cpu,host=web-01 state=degraded` | **Invalid**: string field missing double quotes |
| `cpu,host=web-01 active=true` | Valid; Boolean |
| `cpu,host=web-01 active="true"` | Syntactically valid, but stored as a **string**, not Boolean |
| `cpu,host=web-01` | **Invalid**: missing field set |
| `cpu,host=web-01 usage=25.5,cores=8i` | Valid; two fields separated by a comma, no space inserted |

When sending data, if a name/value contains **spaces**, **commas**, or **equals signs**, escape them with `\` where required:

```text
# Measurement with space; tag values with space and comma:
room\ climate,site=building\ A,device_id=sensor\,07 temperature_c=26.1

# String field containing double quotes inside the content:
device_event,device_id=s-01 message="received \"warning\" from sensor"
```

In **measurement** names, escape commas and spaces; in **tag keys/tag values/field keys**, escape commas, equals signs, and spaces; in **field string values**, escape `"` and `\`. Do not wrap tag values in double quotes thinking they denote string fields: `site="factory-a"` in the tag section makes the `"` characters **part of the tag value**, creating a different tag from `site=factory-a`.

**Use simple names to reduce errors:** prefer short, consistent ASCII names like `temperature_c`, `device_id`, `cpu_usage_pct`. Avoid reusing the same name for a tag key and a field key within a measurement/table; avoid reserved system names. Naming rules **differ between TSM v1/v2 and v3**: for instance, InfluxDB 3 Core docs require table/tag key/field key names to start with a letter or digit; names starting with `_` may collide with system namespaces in older versions.

### 6.2. Field types must stay schema-stable

```text
# Both are field "temperature_c", but two different types:
sensor,device_id=s-01 temperature_c=25.4
sensor,device_id=s-01 temperature_c="25.4"
```

The first line is **float**; the second is **string**. In **InfluxDB 1/2 TSM**, writing a different type within the same shard can be rejected with a `field type conflict` error, while across shards it produces behaviors requiring careful inspection. In **InfluxDB 3**, column schemas and engine type rules reject type-mismatched writes. Do not switch a field between string and number midstream; normalize at the source/Telegraf processor so **the same field key always has the same data type**.

If you need to change semantics or units (e.g., °F to °C), use a new field key such as `temperature_c` with proper migration/validation; avoid silently changing the unit of `temperature` on the same series.

## 7. Same point stored in InfluxDB 1/2 and InfluxDB 3

**Line Protocol is a write format**, not a query language. Similar lines can target different generations, but **HTTP paths, storage scopes, and query syntaxes** differ.

| Aspect | InfluxDB 1 OSS | InfluxDB 2 OSS | InfluxDB 3 Core |
|---|---|---|---|
| Data container | **Database + retention policy** | **Organization + bucket** | **Database + table** |
| Data group name | Measurement | Measurement | Table |
| Write format | Line Protocol | Line Protocol | Line Protocol |
| Illustrative write API | `POST /write?db=metrics&precision=s` | `POST /api/v2/write?org=lab&bucket=metrics&precision=s` | `POST /api/v3/write_lp?db=metrics&precision=second` |
| Primary query language | **InfluxQL** | **Flux**; InfluxQL compatibility when DBRP is configured | **SQL** / InfluxQL |
| Display shape | Rows with `time`, tags, and fields | Flux has `_time`, `_measurement`, `_field`, `_value` | SQL rows with `time`, tag, and field columns |
| Index/storage traits | TSM, series index/TSI | TSM, series index | InfluxDB 3 Core uses Parquet, columnar tables |

The examples below use **server-assigned current timestamps** so they can be verified immediately instead of writing 2025 sample data and querying the "last 1 hour" window. Replace URLs, tokens, and databases/buckets with your running instance; **these commands do not automatically create the server, database, or bucket**.

### Example A — InfluxDB 1 OSS

```bash
# Lab v1 already has database "metrics"; configure authentication per server setup.
curl -i -X POST 'http://127.0.0.1:8086/write?db=metrics' \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=web-01,env=dev usage_pct=18.5,cores=8i'

# InfluxQL query to read recent points:
curl -G 'http://127.0.0.1:8086/query' \
  --data-urlencode 'db=metrics' \
  --data-urlencode 'q=SELECT "usage_pct","cores" FROM "cpu" WHERE time > now() - 1h'
```

A v1 server with authentication enabled requires appropriate credentials/tokens; the example above is **only for an unauthenticated localhost lab**.

### Example B — InfluxDB 2 OSS

```bash
# LAB_V2_TOKEN is retrieved from a secret store with bucket write/read permissions.
curl -i -X POST \
  'http://127.0.0.1:8086/api/v2/write?org=lab&bucket=metrics' \
  -H "Authorization: Token $LAB_V2_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=web-01,env=dev usage_pct=18.5,cores=8i'
```

Corresponding **Flux** query:

```flux
from(bucket: "metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and r.host == "web-01"
    and r._field == "usage_pct")
```

In Flux, a point with two field keys like `usage_pct` and `cores` typically appears as **two separate `_field`/`_value` rows**, even though only a single Line Protocol line was written. Do not confuse the number of rows Flux displays with the number of points written.

### Example C — InfluxDB 3 Core

```bash
# LAB_V3_TOKEN has write/read permissions for an existing "metrics" database.
curl -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=metrics&accept_partial=false' \
  -H "Authorization: Bearer $LAB_V3_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=web-01,env=dev usage_pct=18.5,cores=8i'

# SQL via v3 API:
curl -G 'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $LAB_V3_TOKEN" \
  --data-urlencode 'db=metrics' \
  --data-urlencode "q=SELECT time, host, env, usage_pct, cores FROM cpu WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 10"
```

InfluxDB 3 Core uses **table `cpu`** with corresponding tag/field columns. `accept_partial=false` in the v3 example rejects the entire batch if any line is invalid; by default the native v3 API can **write valid lines and return partial write errors**. This is critical when validating multi-point batches.

For **Cloud Serverless, Cloud (TSM), Cloud Dedicated, or Enterprise**, check the endpoint/auth/precision of that **exact product**; do not treat Core examples as universal APIs across all InfluxDB offerings.

## 8. Three practical data patterns and point design

### 8.1. CPU metrics: one point per sampling cycle/host

```text
cpu,env=prod,host=web-01,region=ap-southeast-1 usage_user=17.4,usage_system=5.8,cores=8i
```

Tags allow filtering by host/region and grouping in dashboards; fields are numeric values for statistics. Because Telegraf typically emits every 10 seconds, use sample timestamps to compute 1-minute windowed averages. If CPU threshold alerts are needed, evaluate conditions on `usage_user` or an appropriate total, **never** turn `usage_user` into a tag.

### 8.2. Sensors: separating measurement time from send time

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,humidity_pct=61.0,battery_mv=3740i 1735689600000000000
```

When a device goes offline and replays buffered data, preserve the original timestamp for an accurate timeline. Do not abuse timestamp omission in backfill pipelines. If multiple measurements arrive at different frequencies, only combine them into a single point when they genuinely share the same observation time and context.

### 8.3. Events: avoid accidentally merging two events

```text
device_event,device_id=sensor-07,severity=warning code="LOW_BATTERY",battery_mv=3400i 1735689600000000000
device_event,device_id=sensor-07,severity=warning code="DISCONNECTED",battery_mv=3400i 1735689600000000000
```

Both lines have the **same measurement, tag set, and timestamp**. Therefore they are **duplicate point writes**, even though `code` holds two different string fields. To keep **two independent events**, ensure distinct keys/timestamps: either use exact, unique timestamps or add an event-identifying tag **after evaluating cardinality impact** (especially on InfluxDB 1/2 TSM). Placing `event_id` in a **field** without changing tags/timestamp **does not resolve** point identity collisions.

## 9. Exercise: analyzing a small batch

Suppose you have the following lines (all timestamps in nanoseconds):

```text
room,site=a,device_id=s-01 temp_c=25.5,ok=true 1735689600000000000
room,device_id=s-01,site=a temp_c=25.8 1735689660000000000
room,site=a,device_id=s-02 temp_c=23.1 1735689600000000000
room,device_id=s-01,site=a humidity_pct=59.0 1735689600000000000
```

Answer before checking the solution:

1. How many **Line Protocol lines**, how many **series keys**, and how many **point identities** are there?
2. Which lines share the **same point identity** despite different tag orders?
3. What type is `temp_c=25.5`? What type is `ok=true`? Is `site=a` a field?
4. If `humidity_pct=59.0` in the last line is replaced by `temp_c=27.0`, can you deterministically conclude the final value in **InfluxDB 3 Core**?

**Solution:**

- There are **4 write lines**, **2 series keys** (`s-01` and `s-02`), and **3 point identities** (`s-01` at T0; `s-01` at T1; `s-02` at T0).
- Line 1 and line 4 share the **same measurement/table, tag set, and timestamp**, so they write to the same point identity. Field sets do not make them distinct.
- `temp_c=25.5` is a float; `ok=true` is a Boolean; `site=a` is a string tag key/value.
- In **InfluxDB 3 Core**, **you cannot treat the second write's value as a guaranteed result** when overwriting the same field. Use append-only writes or another distinguishing key suited to data requirements.

## 10. Checklist when points fail to appear or data is wrong

| Symptom | Common cause | How to check |
|---|---|---|
| Server returns line protocol parse error | Missing field, misplaced space, unescaped `,` or `=` | Split measurement+tags, fields, and timestamp step by step; send a minimal line |
| Query missing data or wrong time | Wrong precision, bad epoch timestamp, timezone/clock skew, retention expired | Set `precision` explicitly; convert epoch to UTC and compare with query window |
| Counter stored as float | Forgot `i` suffix; type switched across writes | Inspect raw payload and field schema |
| Two events merged into one | Same measurement, tag set, and timestamp | Separate identities; do not use a different field as a key |
| Tag filter returns nothing | Case mismatch, bad escaping, or missing tag | Query actual tag keys/values; inspect raw Line Protocol bytes |
| TSM memory/cardinality spike | Put `request_id`/timestamp in a tag | Measure cardinality by measurement/tag keys; reclassify fields vs. tags |
| v3 batch write errors yet some points appear | Native v3 `accept_partial=true` default | Inspect per-line errors; consider `accept_partial=false` for atomic validation |
| SQL shows `null` column | Point omitted that field | Distinguish missing from 0/false; never backfill values without an explicit rule |

**Rule of thumb:** a **point** consists of a measurement/table, an optional **tag set**, a mandatory **field set**, and a **timestamp**. **Series key = measurement/table + tags**; **point identity = series key + timestamp** within the database/bucket scope. Choose tags for filtering/grouping dimensions, fields for measurements/states, and timestamps for true observation times; always document InfluxDB version-specific semantics when handling duplicate data.

## Official reference documentation

Content and version differences are cross-checked against InfluxData documentation; pick the page matching your exact version/product:

1. [InfluxDB 1 OSS — Line Protocol Reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) and [Key Concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/) — point, series, field, and timestamp syntax in TSM v1.
2. [InfluxDB 2 OSS — Data Elements](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/) and [Line Protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — tag set, field set, series key, data types, and duplicate points in v2.
3. [InfluxDB 3 Core — Line Protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — syntax, types, quoting/escaping, and **non-deterministic overwrite limitations** in v3 Core.
4. [InfluxDB 3 Core — Schema Design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — primary key made of tags and timestamp, cardinality differences vs. TSM.
5. [InfluxDB 3 Core — Write HTTP API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — endpoint `precision`, `accept_partial`, and response statuses.

Mastering these four components builds the foundation for using Telegraf, designing schemas, querying with Flux/SQL/InfluxQL, configuring retention, and alerting in time-series systems.
