# Structure of measurement, tag set, field set, and timestamp

> **Chapter:** Line Protocol  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data in InfluxDB for metrics, sensors, and events; distinguishing tags, fields, timestamps, InfluxDB generations, and query languages; practicing collection with Telegraf, retention, alerting, and operational optimization.

## 1. What is Line Protocol and when is it used?

**InfluxDB Line Protocol (LP)** is a text-based format for **writing a time-series data point**. It describes the measurement name (in InfluxDB 1.x/2.x) or table (in InfluxDB 3), identifying labels (**tags**), observed values (**fields**), and the **timestamp**. One line of text corresponds to one point; multiple lines separated by newline characters `\n` form a batch.

Instead of sending deeply nested JSON, an environmental reading can be represented in a single line:

```text
environment,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0,active=true 1735689600000000000
```

This is a point measured at **2025-01-01T00:00:00Z**, with:

- **measurement/table:** `environment`;
- **tag set:** `site=hn`, `room=A`, `device=s1`;
- **field set:** `temperature_c=24.5`, `humidity_pct=61.0`, `active=true`;
- **timestamp:** `1735689600000000000` if the unit is **nanosecond**.

Line Protocol is a **write format**, not a language for `SELECT`/`WHERE`. Once stored, you query using **InfluxQL (1.x), Flux (2.x), SQL, or InfluxQL (3 Core)** depending on the corresponding engine and API. The same basic line protocol syntax is used across multiple InfluxDB generations, but **the storage model, schema rules, and duplicate point behavior differ**. <sup>[1]–[3]</sup>

After this lesson, you will be able to write, read, validate, and send a point without confusing measurement, tags, fields, and timestamp; understand parser and precision errors that commonly corrupt data; and know when to adjust the schema or write timestamp to preserve observations.

## 2. Grammar: one point is one line, with two separating spaces

General structure:

```text
<measurement>[,<tag_key>=<tag_value>[,<tag_key>=<tag_value>]...]
  <field_key>=<field_value>[,<field_key>=<field_value>]...
  [<unix_timestamp>]
```

**Note:** the three lines above are only for viewing the sections clearly. When **writing an actual point**, they **reside on the same single line** and are separated by spaces, without using newlines as formatted above.

```text
measurement[,tag_key=tag_value,...] field_key=field_value[,field_key=field_value,...] [timestamp]
|------ measurement + tags group ---| |---- field set ---------|  |- time -|
                             space 1                   space 2 (if present)
```

| Part | Required? | Format | Role |
| --- | :---: | --- | --- |
| Measurement/table | **Yes** | A single name (string, following naming rules) | Groups data; `cpu`, `environment`, `job_event` |
| Tag set | No | `key=value` pairs joined by commas, immediately after measurement | Dimensions for filtering/grouping, distinguishing points |
| Field set | **Yes** | One or more `key=value` pairs, comma-separated | Typed values (float/int/uint/string/bool) |
| Timestamp | No | Unix epoch integer, unit determined by write API/precision | Timestamp of the point; if omitted, the server uses the UTC server clock |

Reading the sample line from **left to right**:

```text
environment,site=hn,room=A temperature_c=24.5,ok=true 1735689600000000000
-----------|-------------| --------------------------| -------------------
measurement   tag set                  field set                 timestamp
```

**Commas** separate tag pairs or field pairs **within each group**. The **first unescaped space** separates the measurement/tags from the field set; the next unescaped space separates the field set from the timestamp. There is no comma before the field set, and no comma after the timestamp. In standard line protocol, **do not add spaces around equals signs or commas**.

### Some valid forms

```text
# No tags, with timestamp
power watts=320.5 1735689600000000000

# With tags and multiple fields, with timestamp
power,device=pdu1,rack=R01 watts=320.5,amps=1.46,healthy=true 1735689600000000000

# With tags, no timestamp written: server assigns receive time
power,device=pdu1 watts=320.5
```

Lines beginning with `#` are **illustrative comments** (per the reference, comments at the start of a line are ignored). When sending from an application or a client whose comment support is uncertain, transmit only data lines. A line containing a measurement but **without any fields** is invalid.

### Line Protocol is not CSV, JSON, or SQL

- `environment,site=hn` is **not** two CSV columns: the comma here belongs to the measurement/tag set section.
- `temperature_c=24.5` is **not** `WHERE`, `SET`, or `INSERT`; it is a field key/value pair following LP syntax.
- `"sensor started"` is a **string field** if it appears after a field key; do not write JSON objects such as `{"temperature_c":24.5}` into line protocol.
- `\n` separates **two points**. Newlines must not be used inside a tag value or a field string value.

## 3. Measurement (or table): measurement group name

In InfluxDB **1.x/2.x**, a `measurement` is a collection of points sharing the same type of measurement, similar to a table name concept but not identical to a relational table. In **InfluxDB 3 Core/Enterprise**, the documentation calls the leading part of a line a **table**; when writing line protocol, the table name goes in the exact same position as the measurement name before.

```text
cpu,host=app01 usage_idle=92.3 1735689600000000000
disk,host=app01,device=sda free_bytes=4294967296i 1735689600000000000
environment,site=hn,room=A temperature_c=24.5 1735689600000000000
```

The three lines above belong to **three different measurements/tables**: `cpu`, `disk`, and `environment`. Choose names that reflect the **measurement type** and column structure, without embedding timestamps or individual device names into the measurement name:

| Avoid | Prefer | Why? |
| --- | --- | --- |
| `cpu_app01`, `cpu_app02` | `cpu,host=app01` / `cpu,host=app02` | Allows querying all hosts within the same measurement |
| `temp_2025_01_01` | `environment,site=hn temperature_c=...` | Time belongs in timestamp and retention, not the table name |
| `all_metrics` for CPU, temperature, network | `cpu`, `environment`, `net_interface` when field sets differ | Avoids overly wide, sparse tables; keeps queries clear |

Measurement/table names are **case-sensitive**: `cpu` and `CPU` are different names. Do not assume measurements are created identically across every version: InfluxDB 3 Core typically uses **implicit schema** on first write, whereas Enterprise has an **explicit schema** mode that requires declaring tables and columns in advance; if a name is not yet permitted, the write is rejected.

**Compatible naming:** use `snake_case`, alphanumeric characters, and underscores. InfluxDB 3 Core restricts table names, tag keys, and field keys to start with an alphanumeric character and only use alphanumeric characters, `-`, and `_`. Older InfluxDB versions may allow names with special characters if escaped, but **valid LP syntax does not guarantee valid InfluxDB 3 schema**. Avoid mixing arbitrary units into names and avoid colliding with system column names like `time`.

## 4. Tag set: filtering context and point identity

A **tag** is a `key=value` pair where **both key and value are strings**. Tags sit **immediately after the measurement**, separated by commas:

```text
environment,site=hn,room=A,device=s1 temperature_c=24.5 1735689600000000000
             |------ tag set ------|
```

Read as: measurement `environment`, site `hn`, room `A`, device `s1`. The tag value `room=A` is the string `"A"` at the data level, yet it is **not wrapped in quotes in LP**: `room=A` is standard syntax.

### 4.1. Tag set can be omitted

```text
electricity price_usd_per_kwh=0.14 1735689600000000000
```

This line is still a valid point: measurement `electricity`, field `price_usd_per_kwh`, full timestamp. However, for multi-source metrics, omitting identifying tags like `device` or `host` can cause points at the **same timestamp** to become indistinguishable.

### 4.2. How do tags differ from fields?

| Tag | Field |
| --- | --- |
| Used to describe source, location, classification group; `site=hn` | Used to store measurements, events, states; `temperature_c=24.5` |
| Value is **always a string** | Value is typed: float, signed/unsigned int, bool, string |
| Participates in the **point identity key** along with measurement/table and timestamp | Does **not** participate in the point identity key |
| Typically used for filtering/grouping `WHERE site='hn'` / `GROUP BY site` | Typically used with `AVG`, `SUM`, `MAX`, threshold alerting |
| Changing a tag may create a different series/key | Changing a field value at the same key/time can result in a duplicate write |
| Highly dispersed tag values can increase cardinality in TSM | Continuous fields like temperature should not be turned into tags |

In InfluxDB 1.x/2.x TSM, tag values with extremely high cardinality (a new `request_id` per request) increase series count and index overhead. InfluxDB 3 handles cardinality better, but many **tag columns**, too many tables, or many value groups still incur costs; design based on actual queries. `device=s1` is a sensible tag to avoid source collisions. `temperature_c=24.5` should be a field because it is a measurement used in calculations.

### 4.3. Tag order and point identity

```text
environment,site=hn,device=s1 temperature_c=24.5 1735689600000000000
environment,device=s1,site=hn humidity_pct=61.0 1735689600000000000
```

Both lines have the **same measurement, same set of tag key/value pairs, and same timestamp** even though the tags are written in reverse order, so they are **duplicate-key points**; adding a field does not create a new point. In TSM 1.x/2.x, field sets are merged and if a field key collides, the value from the newer write wins. In 3 Core, field sets are merged, but **if a field key collides, the system does not guarantee the later write wins**; use append-only writes with distinct timestamps/events when history must be preserved. <sup>[1]–[3]</sup>

Note that **physical tag ordering** is a separate matter: in InfluxDB 3, the tag order at table creation/first write matters for the sort key. Changing tag order on subsequent points does **not** alter the table sort key; therefore coordinate tag ordering before ingestion and do not try the trick of "reordering tags" to create a new point.

## 5. Field set: typed data, at least one field is required

The section after the **first space** is the field set. Each field consists of `field_key=field_value`; multiple fields are separated by commas **with no spaces**:

```text
environment,site=hn temperature_c=24.5,humidity_pct=61.0,is_online=true,battery_pct=95i 1735689600000000000
                    |--------------- field set ----------------------------|
```

You cannot write `environment,site=hn 1735689600000000000` because the parser sees a timestamp where **at least one field pair** is required. A point can contain multiple fields if they belong to the same observation/time and source; this keeps related values together in a single point.

### 5.1. Field types and identifying suffixes

| Type | LP example | Interpretation | Application example |
| --- | --- | --- | --- |
| **Float64** | `temperature_c=24.5`, `ratio=1`, `load=1.2e3` | **Default** for numbers without a suffix; `1` is a float, not an int | Temperature, CPU usage, latency statistics |
| **Signed Int64** | `count=42i`, `delta=-8i` | **`i`** suffix after the number | Signed counters, queue counts |
| **Unsigned UInt64** | `rx_bytes=4294967296u` | **`u`** suffix; non-negative values only | Very large network/capacity counters |
| **Bool** | `connected=true`, `ok=t`, `fault=FALSE` | `true/false`, `t/f` and case variations are supported | Sensor/health status |
| **String** | `state="running"`, `message="door opened"` | String values **must be wrapped in double quotes** `"..."` | Status, event messages |

```text
# Independent field set examples
metric temperature_c=25.0 1735689600000000000
metric count=25i 1735689600000000000
metric bytes_total=25u 1735689600000000000
metric healthy=true 1735689600000000000
metric status="active" 1735689600000000000
```

The example lines above use the same measurement and time **to illustrate the syntax of each type**; you should not send them together as an unplanned column-type test, because they share the same point key and will merge fields. When testing individual types on an InfluxDB 3 schema, use separate test tables or a single line containing all fields.

### 5.2. Four common type mistakes

**Mistake 1 — omitting the `i` suffix:** `count=25` is **float64**, whereas `count=25i` is **int64**. This matters for counters and fixed schemas. `25u` is uint64 and cannot be used for negative numbers.

**Mistake 2 — quoting numbers/booleans as strings:** `temperature_c="25.0"` and `healthy="true"` are **strings**, not float and boolean. When that happens, `AVG` or numeric comparisons may be rejected or yield unexpected results. **Strings always use double quotes; numbers/booleans do not.**

**Mistake 3 — using single quotes for strings:** `status='running'` is **not** valid field string syntax; write `status="running"`. Single/double quotes placed around measurement/tag key/tag value may be treated as **characters belonging to the name/value**, causing strange names or broken queries. Do not use CSV-style quotes around tags.

**Mistake 4 — changing a field type after it has already been written:** writing `temperature_c=25.0` and later `temperature_c=25i` switches from float to int. In TSM 1.x/2.x, changing types within the same shard can trigger a **field type conflict**; in InfluxDB 3, once a field column has a type, writing a different type is rejected. Lock down types and units at design time.

### 5.3. Field types do not hold the point's timestamp

You can write a string describing a date (`note="2025-01-01"`), but that remains just a **string field**, and does not automatically become the timestamp. The primary timestamp of the point must sit in the **timestamp section at the end of the line**; if you need to store a secondary time such as `ingested_at` or `deadline`, you must decide its type/unit consistently in the schema and queries.

## 6. Timestamp: epoch integer, not an ISO date string

The timestamp at the end of the line is a **Unix epoch integer** representing a UTC instant. It may be omitted, in which case InfluxDB assigns the **server system time at receipt/write**. If metrics are measured by a sensor before the network delivers them to the server, you should **write the event time** from the source into the timestamp to reflect the true observation time.

### 6.1. The same instant in four common units

The instant **2025-01-01T00:00:00Z** has the following representations:

| Precision | Integer timestamp | Resolution |
| --- | ---: | --- |
| `s` — second | `1735689600` | 1 second |
| `ms` — millisecond | `1735689600000` | 1 millisecond |
| `us` or `u` — microsecond | `1735689600000000` | 1 microsecond |
| `ns` — nanosecond | `1735689600000000000` | 1 nanosecond |

These values are only equivalent when **the write API is informed of the right precision**. Simply copying `1735689600` and writing it to InfluxDB 1.x/2.x's default **nanosecond** endpoint will produce a timestamp **near the 1970 Unix epoch**, not 2025; querying "today" returns empty even though the parser accepted the line.

Line protocol example with a **second** timestamp:

```text
environment,site=hn temperature_c=24.5 1735689600
```

To place the point in 2025, you must specify **precision=s** when writing through a supporting endpoint. And for nanoseconds:

```text
environment,site=hn temperature_c=24.5 1735689600000000000
```

specify **precision=ns**. For InfluxDB 3 Core, the native endpoint `/api/v3/write_lp` defaults to **auto-detecting** precision from **number magnitude**, whereas compatibility endpoints `/write` and `/api/v2/write` default to nanosecond and **do not auto-detect**. When accuracy is required, send an explicit precision rather than relying on length heuristics. <sup>[3], [4]</sup>

### 6.2. Precision, local time, and late-arriving data

**Unix epoch is on the UTC timeline**, so do not add 7 hours to a timestamp just because a sensor is in Hanoi. When a user asks for "January 1 in Vietnam", convert the local date range `Asia/Ho_Chi_Minh` to UTC for querying. For example, 2025-01-01 (Vietnam time) corresponds to the range **`[2024-12-31T17:00:00Z, 2025-01-01T17:00:00Z)`**.

If Telegraf measures at 10:00:00 but loses connectivity and only sends at 10:00:30, **omitting the timestamp** can cause the server to record the point at 10:00:30, skewing charts and alert windows. When a source has a valid event time, preserve that timestamp across buffering and retries; if a source does not provide a timestamp, document clearly that the reading reflects **collector receive time**, and do not pretend it is the event occurrence time.

Do not round timestamps down to seconds when a sensor emits multiple samples per second: multiple points with the same measurement/tags/second become **duplicate keys**, destroying observation independence. Do not arbitrarily add 1 nanosecond to avoid collisions without evaluating the impact on business event timing.

### 6.3. Half-open interval `[start, end)` when querying

Half-open windows ensure that data at a boundary belongs to only one window:

```text
[00:00, 00:05)   -> includes 00:00 exactly, excludes 00:05 exactly
[00:05, 00:10)   -> includes 00:05 exactly, excludes 00:10 exactly
```

Therefore, the timestamp of the 00:05 point directly affects `COUNT`, `MEAN`, and alerts. Write `time >= start AND time < end` in InfluxQL/SQL or `range(start:..., stop:...)` in Flux. Do not replace `< end` with `<= end - 1ms` if the source has nanosecond precision.

## 7. Escaping and quotes: varies by character position

Line Protocol is **whitespace-sensitive**. An improperly escaped comma, equals sign, or space can alter how the parser breaks down the structure; a misplaced quote can turn a **numeric value** into a **string** or turn a **field name** into a different name. There is no single universal escape rule for every part of a line.

| Position | Characters to escape with `\` | Short example | Note |
| --- | --- | --- | --- |
| Measurement (LP generations allowing it) | Comma `,`; space | `room\ temp` | V3 has stricter **naming restrictions**; avoid names with spaces |
| Tag key | Comma `,`, equals `=`, space | `sensor\ id=s1` | Prefer `sensor_id` for v3 compatibility |
| Tag value | Comma `,`, equals `=`, space | `site=Ha\ Noi` | Do not use quotes to "wrap" a tag value |
| Field key | Comma `,`, equals `=`, space | `motor\ speed=250i` | `motor_speed` is simpler |
| **Field string value** | Double quote `"` and backslash `\` | `note="say \"hello\""` | String is already wrapped in `"..."` |
| Numeric or boolean field | Do not wrap in quotes | `temperature_c=25.0` | Wrapping `"25.0"` turns it into a string |
| Timestamp | Do not wrap in quotes | `1735689600000000000` | Must not be an RFC3339 string |

In the table above, `\` denotes **a backslash character placed immediately before the character to escape**. For example:

```text
# A tag value with a space; parsed label is "Ha Noi":
environment,site=Ha\ Noi temperature_c=25.0 1735689600000000000

# Tag value with comma and equals sign:
environment,site=hn,location=building\,2\=east temperature_c=25.0 1735689600000000000

# Double quotes INSIDE a field string and a path containing backslashes:
device_event,device=s1 message="Sensor said \"alarm\"",path="C:\\logs" 1735689600000000000
```

The lines with backslashes illustrate the exact **characters of line protocol**. If you build payloads from a string in Python, JavaScript, PowerShell, TOML, or JSON, each language has its **own escaping layer**. For example, a `\` character in a JavaScript string literal may need to be written as `\\` before the data becomes the LP payload. Do not mix JSON escaping with LP escaping in a single pass, or the server will receive corrupted data.

### 7.1. Tag values and field string values are not the same

Compare two lines:

```text
system_state,device=s1,status=active count=1i 1735689600000000000
system_state,device=s1 status="active",count=1i 1735689600000000000
```

In line 1, `status=active` is a **tag** because it appears before the first space. In line 2, `status="active"` is a **string field** because it appears after that space. You cannot convert a tag to a field merely by changing quotes: it must be **placed in the proper position**.

Patterns to avoid:

```text
# Unintended: quotes may become part of the tag value
system_state,device="s1" status="active" 1735689600000000000

# Unintended: temperature_c becomes a STRING field, not FLOAT
environment,site=hn temperature_c="25.0" 1735689600000000000
```

The 1.x/2.x documentation notes that quotes around measurement/tag keys/tag values do not act like CSV; they are treated as **characters within the name/value**. In 3.x, naming restrictions may even cause certain characters to be rejected. The most durable practice is to keep identifiers simple and only quote **field string values**.

### 7.2. Do not embed newlines inside a value

```text
# Each line below represents a different POINT:
environment,site=hn temperature_c=24.5 1735689600000000000
environment,site=hn temperature_c=24.8 1735689660000000000
```

The newline `\n` separates points, not a character you can embed verbatim inside a tag value or field string. If a message from a sensor spans multiple lines, normalize it into a single-line representation (for example using `"\\n"` to store a newline marker if acceptable to business logic) or split the information across multiple fields/events, verifying how producers and consumers interpret it. Send UTF-8 encoded payloads and use LF (`0x0A`) consistently; do not rely on APIs handling CRLF or other newlines identically.

## 8. Step-by-step breakdown of a complete line

Consider a point combining **metrics, sensors, and device status**:

```text
environment,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0,battery_pct=95i,is_online=true,status="normal" 1735689600000000000
```

### Step 1 — Split at the first unescaped space

Part before the space:

```text
environment,site=hn,room=A,device=s1
```

In this section, the token before the first comma is the measurement `environment`; the three subsequent tokens are tags:

| Tag key | Tag value |
| --- | --- |
| `site` | `hn` |
| `room` | `A` |
| `device` | `s1` |

Tags carry the same set of values even if listed in a different order; **changing a tag value** is what changes the logical key. Thus, a point at the same time with `device=s2` is a **distinct point**.

### Step 2 — Split at the next unescaped space

Part between the two spaces:

```text
temperature_c=24.5,humidity_pct=61.0,battery_pct=95i,is_online=true,status="normal"
```

The parser breaks down the field pairs:

| Field key | Parsed value | Type |
| --- | --- | --- |
| `temperature_c` | 24.5 | Float64 |
| `humidity_pct` | 61.0 | Float64 |
| `battery_pct` | 95 | Int64 |
| `is_online` | true | Boolean |
| `status` | normal | String |

If you send `battery_pct=95` instead of `95i`, the number 95 is arithmetically identical but the **schema type will be Float64**. If management software requires an integer field, fix the producer before the table is created rather than letting two producers write inconsistently.

### Step 3 — Interpret timestamp according to write API precision

```text
1735689600000000000
```

If `precision=ns`, this is **2025-01-01T00:00:00Z**. If no timestamp is sent, the server automatically chooses the receive time. Do not infer the timestamp from the characters `device=s1` or the line order in a batch.

### Step 4 — Determine point collision conditions

Internal identity (simplified, within the same storage target):

```text
key = (measurement/table,
       {site=hn, room=A, device=s1},
       2025-01-01T00:00:00Z)
```

The field set **does not participate** in identity. Two lines can collide on key even with different field sets; merge/overwrite rules must be applied **per the exact version**. Do not rely on a later **request** arrival time to assume it is a new point if the LP timestamp is identical.

## 9. Examples across three workloads: metrics, sensors, events

### 9.1. Metrics: CPU utilization and counters

```text
cpu,host=app01,region=ap-southeast-1 usage_user=18.7,usage_system=4.2 1735689600000000000
net_interface,host=app01,interface=eth0 rx_bytes=4294967296u,tx_bytes=123456789u 1735689600000000000
```

`usage_user`/`usage_system` are float percentages for computing `AVG`/`MAX`. `rx_bytes`/`tx_bytes` are unsigned counters and rates should be calculated using differences between samples over time, accounting for **counter resets** on host restarts. Host and interface are tags so different sources are not merged. Turning `rx_bytes` into a tag would make every counter value create a new tag value/series, unsuitable for aggregation.

### 9.2. Sensors: temperature and humidity in one reading

```text
environment,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0,battery_pct=95i 1735689600000000000
environment,site=hn,room=A,device=s1 temperature_c=24.7,humidity_pct=60.5,battery_pct=95i 1735689660000000000
```

The two lines have identical tags but timestamps **60 seconds** apart, so they are two distinct observations. Placing simultaneous fields from a reading into **the same point** makes chart queries easier, but does not mean unchanged fields between readings should be omitted: if freshness tracking is needed, continue sampling or implement an explicit heartbeat mechanism.

### 9.3. Events: door-open alert

```text
door_event,site=hn,door=front type="opened",duration_ms=120i,severity="info" 1735689600000000000
door_event,site=hn,door=front type="closed",duration_ms=95i,severity="info" 1735689600000000000
```

`door` is a classification/identification tag for the door; `type` and `severity` are string fields when used to describe the event. If two real events share the **same timestamp and same tags**, they can **collide on key**, leaving only one logical point. For event streams that must retain all events and edit history, choose a stable event identifier in the tag set or an appropriate event store; consider **cardinality** in 1.x/2.x TSM systems. Do not generate a random tag on **each retry**, because retrying the same event will no longer share the same key and will double-count.

### 9.4. Different duplicate-write characteristics

Suppose there are two requests:

```text
environment,site=hn,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
environment,site=hn,device=s1 temperature_c=25.0,battery_pct=95i 1735689600000000000
```

| Engine | Result for points with same measurement/tags/time |
| --- | --- |
| **InfluxDB 1.x/2.x OSS (TSM)** | Merges field sets; `humidity_pct=61.0` from the first, `battery_pct=95` from the second, **`temperature_c=25.0` from the newer write wins** on duplicate field key |
| **InfluxDB 3 Core** | Merges field sets; however **there is no guarantee `temperature_c=25.0` wins**; either 24.5 or 25.0 may be returned depending on processing/snapshot/compaction |

This directly impacts **alerting and latest-state** logic. Especially in InfluxDB 3 Core, do not use two writes with the same timestamp to update state relying on `last write wins`. Use **append-only** writes with new timestamps, or an appropriate revision-tracking architecture if history is required. <sup>[3]</sup>

## 10. One LP format, different write endpoints and precisions

Line Protocol is **not a single HTTP endpoint**. Depending on the version and service, the same text content is sent to different APIs, with storage targets called **database** or **bucket**, and different token/username mechanisms.

### 10.1. InfluxDB 1.x OSS: `/write` and database

Assume the `lab_metrics` database has been created on the 1.x server, and proper auth is configured. Illustrative Bash command (local lab without auth):

```bash
curl --request POST \
  "http://127.0.0.1:8086/write?db=lab_metrics&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary 'environment,site=hn,room=A temperature_c=24.5 1735689600000000000'
```

This URL uses the **`db`** parameter to select the database and **`precision=ns`** to read nanosecond timestamps. If the database does not yet exist, InfluxDB 1.x may return a database-not-found error. 1.x authentication differs from 2.x organization tokens; **never** put real passwords into examples or commands committed to a repository.

### 10.2. InfluxDB 2.x OSS: `/api/v2/write` and bucket

Example with organization `ops`, bucket `lab_metrics`, and a write-capable token:

```bash
curl --request POST \
  "http://127.0.0.1:8086/api/v2/write?org=ops&bucket=lab_metrics&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'environment,site=hn,room=A temperature_c=24.5 1735689600000000000'
```

The values `ops`/`lab_metrics` are illustrative only. In real environments, use a **write** token scoped to the target bucket, and never place secrets directly in Markdown, command history, or terminal screenshots.

### 10.3. InfluxDB 3 Core: native `/api/v3/write_lp`

Example when database `lab_metrics` already exists in InfluxDB 3 Core, server on localhost `8181`, bearer token granted write permission:

```bash
curl --request POST \
  "http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'environment,site=hn,room=A temperature_c=24.5 1735689600000000000'
```

**Distinguish the three APIs on the same InfluxDB 3 Core:**

| InfluxDB 3 Endpoint | Target parameter name | Default precision | Note |
| --- | --- | --- | --- |
| `/write` (v1 compatible) | `db` | Nanosecond | **Write** compatible with v1 clients |
| `/api/v2/write` (v2 compatible) | `bucket` (mapped to database) | Nanosecond | **Write** compatible with v2/Telegraf clients |
| `/api/v3/write_lp` (native) | `db` | **Auto** by timestamp magnitude | Has `accept_partial`; set explicit precision when needed |

By default, native v3 `accept_partial=true` can **write valid lines and reject invalid lines within the same batch** and then return an HTTP error code. Set `accept_partial=false` in labs when you want **a single bad line to reject the entire batch**, making it easy to reconcile the actual number of points written. The v2-compatible API does not support partial writes in the same way as native v3. Do not assume from a 400 status code that **no lines were saved** when using native v3 with partial enabled. <sup>[4]</sup>

This is **Bash** syntax; on Windows PowerShell note that `curl` may be an alias for `Invoke-WebRequest` in some Windows PowerShell versions, so use `curl.exe` or `Invoke-RestMethod` with proper parameters instead of copying Bash syntax verbatim. There is no need to test against production to learn the parser.

### 10.4. Telegraf: agent generates LP, output determines the write API

Telegraf periodically collects metrics from input plugins, constructs the metric's measurement, tags, fields, and timestamp, and then sends them via the configured output. Simple CPU input example:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
```

Corresponding outputs by product:

| Target | Common Telegraf output | Storage target and auth |
| --- | --- | --- |
| InfluxDB 1.x | `[[outputs.influxdb]]` | Database, user/password if enabled |
| InfluxDB 2.x OSS | `[[outputs.influxdb_v2]]` | Organization, bucket, token |
| InfluxDB 3 Core/Enterprise, supported Telegraf versions | `[[outputs.influxdb_v3]]` | Database, token, and native v3 API |
| InfluxDB 3 via v2-compatible write API | `[[outputs.influxdb_v2]]` with compatible config | `bucket` in config maps to database |

In Telegraf, set `precision`, `interval`, measurement/tag names, and field types consistently so you do not cause timestamp collisions yourself. `telegraf --test` primarily verifies **input metric emission**, not that output writes succeeded; you must inspect output logs, HTTP responses, and query results from the database/bucket.

## 11. Querying to verify the newly written point per version

Assume the database or bucket contains the point `environment,site=hn,room=A temperature_c=24.5 1735689600000000000`. Use a fixed time range **[00:00, 00:01) on 2025-01-01 UTC** to avoid querying outside the range since the example timestamp is historical.

**InfluxDB 1.x OSS — InfluxQL:**

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
  AND "site" = 'hn'
  AND "room" = 'A'
```

**InfluxDB 2.x OSS — Flux:**

```flux
from(bucket: "lab_metrics")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r.room == "A")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> keep(columns: ["_time", "_value"])
```

**InfluxDB 3 Core — SQL:**

```sql
SELECT time, site, room, temperature_c
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:01:00Z'
  AND site = 'hn'
  AND room = 'A'
ORDER BY time;
```

**Differences in queries do not change the LP write format.** In 2.x Flux, the field name appears in the `_field` column and the field value in `_value`. In 3 Core SQL, fields and tags appear as **table columns**. In 1.x InfluxQL, queries look like SQL but use distinct syntax/time functions. A query returning zero rows could be due to retention having deleted 2025 data, ingestion not yet happening, targeting the wrong database/bucket, or using the wrong precision—**not** automatically a missing field.

## 12. Real-world Line Protocol troubleshooting table

| Data line or symptom | Root cause | Fix |
| --- | --- | --- |
| `environment,site=hn temperature_c=25.0 1735689600000000000` | **Valid**, float field and ns timestamp | Check query range and retention if no data appears |
| `environment,site=hn 1735689600000000000` | Missing `field_key=field_value`; timestamp sits in the field slot | Add the required field |
| `environment,site=hn temperature_c=25.0, humidity_pct=61.0 1735689600000000000` | Space after comma between two fields | Remove the space: `...,humidity_pct=61.0` |
| `environment,site=Ha Noi temperature_c=25.0 ...` | Unescaped space in tag value splits the tag section prematurely | Use `site=Ha\ Noi` or normalize to `ha_noi` |
| `environment,site="hn" temperature_c=25.0 ...` | Double quotes are not a way to wrap tag values | Use `site=hn`; check if tags accidentally contain `"` |
| `environment count=25` when expecting int64 | Numbers without `i` suffix are float64 | Send `count=25i` from the start (unless schema is fixed otherwise) |
| `environment ok="true"` | Field `ok` is a string | Use `ok=true` for boolean |
| `environment state='ready'` | Field strings do not use single quotes | Use `state="ready"` |
| `environment ... temperature_c=25i` when column is float | Field type conflict with existing column/shard | Send `temperature_c=25.0` or migrate schema properly |
| Writing timestamp `1735689600` to `precision=ns` | Mismatched unit, point lands near 1970 | Specify `precision=s` or corresponding ns timestamp |
| Writing 100 samples but query shows only 1 point/time | Measurement/tags/timestamp collided due to rounding or missing source dimension | Increase precision to match observations; add stable identifying tag |
| V3 API returns 400 yet partial data is present | `accept_partial=true` accepted valid lines | Inspect error response; use `accept_partial=false` when all-or-nothing is needed |
| 3 Core query returns a value different from the last write | **Duplicate key and field name** write, non-deterministic overwrite | Avoid overwriting the same key; use append-only |
| Data lands in the right table but dashboard shows nothing | Wrong `bucket/db`, field name, tags, time window, or retention | Test query with exact timestamp and inspect write logs |

**Parse** errors are detected before points are created and can fail an entire batch. **Column/schema type** errors depend on the existing database and configuration (InfluxDB 3 implicit/explicit). When a request has multiple lines, always read the error message along with rejected line numbers and verify whether the API allows partial writes.

### Prioritized debugging workflow

1. **Inspect the actual text payload** before sending HTTP: one point per line, proper spaces, tag/field separators, and escape characters.
2. **Choose the version-appropriate write API**: `/write`, `/api/v2/write`, or `/api/v3/write_lp`; verify `db` or `org`/`bucket`.
3. **Determine precision** from the source; do not guess from digit counts when an explicit setting can be provided.
4. **Verify schema**: does a new field have the expected type? Does v3 allow implicit table/column creation? Is any key name mistyped in case?
5. **Read response and logs**: HTTP 204 usually means write success; HTTP 400/422/401/403 require distinguishing syntax/schema/token/permission errors.
6. **Re-query with absolute timestamps** and filter by exact measurement/table, tags, and fields. If still empty, check retention and pipeline ingestion errors.
7. **Compare actual observation count** against stored point count: retries, duplicate-key points, or type changes can cause these counts to diverge.

## 13. Self-check exercises with answers

Given a simulated dataset in database/bucket `lab_metrics` (all timestamps in nanoseconds):

```text
environment,site=hn,room=A,device=s1 temperature_c=20.0,humidity_pct=60.0 1735689600000000000
environment,site=hn,room=A,device=s2 temperature_c=21.0,humidity_pct=61.0 1735689600000000000
environment,site=hn,room=A,device=s1 temperature_c=24.0,humidity_pct=59.0 1735689660000000000
environment,site=hn,room=B,device=s3 temperature_c=27.0,humidity_pct=56.0 1735689600000000000
door_event,site=hn,door=main type="opened",severity="info" 1735689660000000000
```

**Question 1 — Breaking down a point.** How many measurements, tags, fields, and timestamps does the first line have?  
**Answer:** One measurement `environment`; three tags `site`, `room`, `device`; two fields `temperature_c` and `humidity_pct` (both float); one timestamp `2025-01-01T00:00:00Z`.

**Question 2 — Identity.** Do line 1 and line 2 represent duplicate points?  
**Answer:** **No**. Same measurement and timestamp, but the `device` tag differs (`s1`/`s2`). They are two separate points for two sensors in room A.

**Question 3 — Aggregation.** What is the mean of `temperature_c` for room A in the interval `[00:00,00:01)`?  
**Answer:** There are 20.0 from s1 and 21.0 from s2, giving a mean of **20.5°C**. The point at exactly 00:01 does not belong to this interval.

**Question 4 — Faulty line.** Inspect the following line:

```text
environment,room=A,device=s1 temperature_c="25.0",healthy="true" 1735689720000000000
```

**Answer:** The syntax may be accepted by the parser, yet `temperature_c` and `healthy` are both **strings**. If the schema requires Float64/Boolean, fix it to `temperature_c=25.0,healthy=true`. This is a semantic/data-type error, not just a whitespace error.

**Question 5 — Missing tag.** Multiple devices in the same `room=A` send points with measurement `environment`, only tag `room=A`, and timestamps rounded to seconds. What is the risk?  
**Answer:** Samples from different devices can share the same identity, getting merged or causing field contention. Add a stable `device` tag and send timestamps matching the actual measurement resolution.

**Question 6 — Precision.** Do `1735689600000` with `precision=ms` and `1735689600000000000` with `precision=ns` represent the same instant?  
**Answer:** **Yes**, both are **2025-01-01T00:00:00Z**. When either is declared with the wrong precision, the query yields a different result or falls outside the supported timestamp range.

**Question 7 — Escaping.** Write a point for `environment`, tag `site` with value `Ha Noi`, string field `message` equal to `Sensor said "alarm"` at timestamp `1735689600000000000`.  
**Answer:**

```text
environment,site=Ha\ Noi message="Sensor said \"alarm\"" 1735689600000000000
```

**Question 8 — InfluxDB generations.** Two writes with the same `environment` + `site=hn,device=s1` + timestamp: the first has `temperature_c=20.0`, the second `temperature_c=25.0`. Can we be certain the later write wins in InfluxDB 3 Core?  
**Answer:** **No**. 1.x/2.x OSS TSM has newer-field-wins behavior on key collision; InfluxDB 3 Core does not guarantee deterministic overwrite results. If both changes must be observed, use a new timestamp or appropriate event identity rather than relying on HTTP request order.

**Question 9 — Distinguishing LP and query.** When querying with Flux 2.x to fetch `temperature_c` from `environment`, how do you filter?  
**Answer:** Filter `_measurement == "environment"` and `_field == "temperature_c"` within `range()`, adding tag filters `site`/`room` as needed. In InfluxDB 3 SQL, `temperature_c` is its own column in table `environment`.

**Question 10 — Telegraf.** `telegraf --test` prints CPU metrics, yet the database SQL query is empty. Can you conclude Telegraf wrote the points?  
**Answer:** **No**. Test mode proves the input reads metrics, not that the output successfully transmitted them. Check token/database/endpoint, write logs, timestamp, retention, and query the right table.

## 14. Checklist before writing production data

1. **One line = one point.** Measurement/table name and at least one field are required; tags and timestamp are optional.
2. **Clear two separating spaces.** Do not leave extra spaces inside tag/field lists, and do not merge multiple points onto one line.
3. **Tags are strings** for identification/filtering; fields are typed values for calculations or recording state. Choose tags sufficient to distinguish observation sources.
4. **Lock down field types:** float by default, `i` for int64, `u` for uint64, bool without quotes, string with `"..."`.
5. **Escape by position:** comma/equals/space in tag identifiers/values, double quotes and backslashes in string fields; prefer simple identifiers valid for the target product.
6. **Timestamps are Unix epoch.** Specify precision explicitly and preserve source event time if needed; do not rely on request arrival clock when replaying.
7. **Do not rely on overwrites in InfluxDB 3 Core.** Use append-only writes or revision/event identity when history and deterministic latest-state are required.
8. **Verify write API and storage target** for InfluxDB 1.x (database), 2.x (org/bucket), 3 Core (database/table). Query with the appropriate language after ingestion.
9. **Distinguish a request from a stored point.** Batches, retries, partial writes, collisions, and retention can make request counts differ from point counts.
10. **Practice safely:** use lab buckets/databases and timestamps still within retention; avoid writing fake data into measurements used for live alerts.

### Official references

1. **[1]** [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): measurement, tag/field sets, timestamp, escaping, and data type syntax.
2. **[2]** [InfluxDB 2 OSS — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): LP format, type suffixes, comments, quotes, and query differences.
3. **[3]** [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): table names, naming restrictions, types, timestamps, duplicate points, and non-deterministic overwrites.
4. **[4]** [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/): v1/v2-compatible endpoints, native `/api/v3/write_lp`, default/auto precision, and `accept_partial`.
5. [InfluxDB 2 OSS — Write data](https://docs.influxdata.com/influxdb/v2/get-started/write/): writing points to a bucket and verification queries.
6. [InfluxDB 3 Core — Get started with write](https://docs.influxdata.com/influxdb3/core/get-started/write/): practicing line protocol on databases/tables.
7. [InfluxDB 3 Enterprise — Line protocol](https://docs.influxdata.com/influxdb3/enterprise/reference/line-protocol/): LP syntax in Enterprise and related schema limits.

**Summary:** Read a Line Protocol line from **left to right**: *measurement/table* identifies the data group; *tag set* describes and distinguishes the source; *field set* holds at least one typed measured value; *timestamp* determines the point in time. Getting **spaces, escaping, field types, and precision** right prevents most ingest errors. Understanding the **InfluxDB version and write endpoint** prevents severe logic bugs such as losing measurements to duplicate keys or writing timestamps at the wrong time.
