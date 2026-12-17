# Writing multiple fields and multiple points in a single payload

> **Chapter:** Line Protocol. **Scope:** syntax and payload organization for writing time-series data in InfluxDB, focusing on **InfluxDB OSS 2.x** and HTTP Write API v2. This lesson examines two structures in depth: **multiple fields in one point** and **multiple points in one payload**. The goal is to build syntactically valid batches, preserve timestamps/tags/fields accurately, verify data after writing, and avoid unintended overwrites on retries.

A single sensor can report temperature, humidity, and battery level at the same instant. Instead of sending three separate requests, we represent all three values in **one field set** of a single point. A gateway can transmit readings from multiple sensors across multiple timestamps in **one HTTP request**, with each point on its own Line Protocol line. Understanding commas, spaces, and newlines keeps payloads syntactically valid, reduces overhead, and preserves data semantics.

## 1. Learning objectives

After this lesson, you will be able to:

1. Read and write proper Line Protocol structure: **measurement, tag set, field set, and timestamp**.
2. Represent multiple fields sharing the same measurement, tag set, and timestamp in **one point**.
3. Represent multiple points (with the same or different measurements, tag sets, and timestamps) using **multiple lines in a single payload**.
4. Distinguish the roles of commas, spaces, and newlines; escape special characters in the right positions.
5. Choose suitable field data types and timestamp precision; recognize type conflicts.
6. Write a batch using the InfluxDB OSS 2.x CLI and HTTP API, query it back with Flux, and understand how `pivot()` displays multiple fields.
7. Handle duplicate points, partial writes, retries, and safe batch sizes.
8. Understand how Telegraf serializes multiple metrics into multiple Line Protocol lines and distinguish input testing from output writes.

## 2. Structure of a single Line Protocol line

One Line Protocol line represents **one point**:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [timestamp]
```

There are three sections, separated by spaces:

1. **Measurement and tag set** — data group name and identifying/filtering labels.
2. **Field set** — one or more key/value pairs.
3. **Timestamp** — optional; if present, sits at the end of the line using the unit declared in the request/CLI.

Example:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
```

Breakdown:

| Component | Content | Meaning |
|---|---|---|
| Measurement | `env_sensor` | Environmental sensor data group |
| Tags | `device_id=s-01`, `site=hcm` | Device and site identifiers |
| Field set | `temperature_c=28.4`, `humidity_pct=65.2`, `battery_pct=94i` | Three measured values in the same point |
| Timestamp | `1704067200` | Unix epoch **seconds** when written with `precision=s` |

The line above represents only **one point**, even though it has three fields. The fields share the same measurement, tag set, and timestamp. InfluxDB cannot know that temperature had one timestamp while humidity had another within the same line; if observation times differ, write separate points.

### 2.1 Commas, spaces, and newlines have distinct jobs

| Delimiter | Role | Example |
|---|---|---|
| Comma `,` | Separates tags or fields within the same line | `device_id=s-01,site=hcm`; `temperature_c=28.4,humidity_pct=65.2` |
| Space | Separates measurement/tag set from field set; and field set from timestamp if present | `env_sensor,site=hcm temperature_c=28.4 1704067200` |
| Newline | Ends one point and begins the next point in the same payload | Line for sensor s-01, newline, line for sensor s-02 |

**Never use commas to separate two points.** Commas only separate components within a single line. **Never use spaces to split fields into separate points.** When one point has multiple fields, keep them in the same field set separated by commas.

## 3. Multiple fields in the same point

### 3.1 When should multiple fields be grouped?

Group fields when they describe **the same entity, the same observation, and the same timestamp**. For example, sensor s-01 in HCM reads temperature, humidity, and battery level simultaneously:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
```

One point carrying three fields:

- `temperature_c` is float `28.4`.
- `humidity_pct` is float `65.2`.
- `battery_pct` is integer `94` due to the `i` suffix.
- All share `device_id`, `site`, and timestamp.

Benefits:

- Reduces repetition of measurement, tag set, and timestamp across the payload.
- A single write represents the complete set of simultaneous readings.
- Easy to inspect values from the same reading together using Flux `pivot()`.
- Avoids creating unnecessary separate logical writes just to give each metric its own line.

### 3.2 When should fields not be grouped?

Do not group values if they **do not share the same timestamp or semantics**.

For instance, a gateway receives temperature at 00:00:00, while humidity only arrives at 00:00:05. Writing both fields in one point stamped 00:00:00 misleads readers into thinking both values were measured at that instant. Write two points instead:

```text
env_sensor,device_id=s-01 temperature_c=28.4 1704067200
env_sensor,device_id=s-01 humidity_pct=65.2 1704067205
```

Likewise, do not fold a `door_opened` event occurring at 00:00:02 into a temperature point measured at 00:00:00 unless an explicit business convention permits it. Events with their own timestamps and measurements are easier to query and count.

**Practical rule:** one point is a group of fields sharing measurement, tag set, and timestamp. If any of those differ, consider a separate point.

### 3.3 Field data types within a field set

Line Protocol distinguishes data types via literal syntax:

| Field type | Example | Interpretation |
|---|---|---|
| Float | `temperature_c=28.4` | Floating-point number; numbers without integer suffixes are typically parsed as float |
| Signed integer | `battery_pct=94i` | Integer with `i` suffix |
| Unsigned integer | `bytes_total=2048u` | Unsigned integer with `u` suffix on supporting versions |
| Boolean | `opened=true` | Logical truth value |
| String | `state="running"` | Strings must be enclosed in double quotes |

Example mixing multiple types in one field set:

```text
device_status,device_id=s-01 temperature_c=28.4,battery_pct=94i,charging=true,state="normal" 1704067200
```

**Data type note:** a given field key must maintain a consistent type. In InfluxDB OSS 2.x/TSM, a field key cannot change type arbitrarily within the same shard; type conflicts normally return write errors. The fact that types can differ across separate shards is no reason to design a schema that mutates types over time. If a value must transition from integer to float or string, execute an intentional schema/migration plan—potentially using a new field key and converting at the query layer.

### 3.4 Avoid duplicate field keys in the same field set

Never send two values with the same field key in one point as a way to store history:

```text
env_sensor,device_id=s-01 temperature_c=28.4,temperature_c=29.0 1704067200
```

A field key inside a field set should have a single well-defined value. If two readings occurred, use two timestamps or a different schema representing two measurement sources (for example a `sensor_channel` tag if values are bounded and query-relevant).

## 4. Multiple points in a single payload

### 4.1 One line is one point; multiple lines are multiple points

A payload can contain multiple Line Protocol lines. Each line carries its own measurement/tag set/field set/timestamp:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
env_sensor,device_id=s-01,site=hcm temperature_c=28.5,humidity_pct=65.0,battery_pct=94i 1704067210
env_sensor,device_id=s-02,site=hcm temperature_c=29.1,humidity_pct=61.0,battery_pct=87i 1704067200
door_event,device_id=d-01,site=hcm opened=true 1704067205
```

The payload above contains **4 points**:

| Line | Measurement | Device | Timestamp | Field count |
|---:|---|---|---|---:|
| 1 | `env_sensor` | `s-01` | 00:00:00Z | 3 |
| 2 | `env_sensor` | `s-01` | 00:00:10Z | 3 |
| 3 | `env_sensor` | `s-02` | 00:00:00Z | 3 |
| 4 | `door_event` | `d-01` | 00:00:05Z | 1 |

Lines can share a measurement with different tags/timestamps, or use different measurements when a payload spans multiple data types. Lines do not need to have the same number of fields. Each point is self-describing with its own tags and fields.

### 4.2 Why send multiple points in one request?

If a gateway collects 100 points and sends 100 HTTP requests, network, TLS, authentication, and request-handling overhead will be far higher than sending one batch of 100 lines. Batching helps:

- Reduce request count and connection overhead.
- Increase throughput when ingesting high volumes of metrics.
- Group data from one flush interval or a batch of messages.
- Reduce request-processing cost on both client and server.

However, **larger batches are not always better**. Oversized batches increase memory usage, delay transmission, raise retry cost, and risk hitting payload/request limits. Undersized batches increase per-request overhead. Tune batch size to match ingest rate, network conditions, payload size, latency targets, and available resources.

### 4.3 The payload is not a JSON array

HTTP Write API v2 accepts **text Line Protocol** in the request body. Correct example:

```text
env_sensor,device_id=s-01 temperature_c=28.4,humidity_pct=65.2 1704067200
env_sensor,device_id=s-02 temperature_c=29.1,humidity_pct=61.0 1704067200
```

Do not wrap it as JSON:

```json
[
  {"measurement":"env_sensor","device_id":"s-01","temperature_c":28.4},
  {"measurement":"env_sensor","device_id":"s-02","temperature_c":29.1}
]
```

JSON can serve as an **input format for Telegraf/parsers** when configured; it is not the direct Line Protocol body expected by `/api/v2/write`. A parser must convert JSON into metrics/Line Protocol before sending.

## 5. Combining multiple fields and multiple points: a complete payload

Suppose a factory gateway reports every 10 seconds:

- Each environmental sensor sends temperature, humidity, and battery level at the same instant.
- Each door emits an event when opened/closed.
- Two devices may share a timestamp yet differ in tag `device_id`.
- One payload holds all data collected in a single flush cycle.

Sample payload:

```text
env_sensor,device_id=s-01,site=hcm,zone=cold_a temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
env_sensor,device_id=s-02,site=hcm,zone=cold_b temperature_c=29.1,humidity_pct=61.0,battery_pct=87i 1704067200
env_sensor,device_id=s-01,site=hcm,zone=cold_a temperature_c=28.5,humidity_pct=65.0,battery_pct=94i 1704067210
door_event,device_id=d-01,site=hcm opened=true,event_source="reed_switch" 1704067205
door_event,device_id=d-02,site=hcm opened=false,event_source="reed_switch" 1704067215
```

How to read it:

- There are **5 lines = 5 points**.
- The first three field sets have three fields; the door event lines have two fields.
- `device_id`, `site`, and `zone` are tags; they allow filtering/grouping by source.
- `temperature_c`, `humidity_pct`, `battery_pct`, `opened`, and `event_source` are fields.
- The trailing timestamp on each line is Unix **seconds** in this example.
- Lines 1 and 2 share the same timestamp yet differ in tag `device_id`, so they are two distinct points.
- Lines 1 and 3 share the same device/tags yet differ in timestamp, so they are two distinct points.
- The door event lines use a separate measurement because they represent door events rather than environmental readings.

### 5.1 Same timestamp does not mean same point

The two lines below are **two points** because their tag sets differ:

```text
env_sensor,device_id=s-01 temperature_c=28.4 1704067200
env_sensor,device_id=s-02 temperature_c=29.1 1704067200
```

The two lines below share the **same point identity** (measurement + tag set + timestamp):

```text
env_sensor,device_id=s-01 temperature_c=28.4 1704067200
env_sensor,device_id=s-01 humidity_pct=65.2 1704067200
```

InfluxDB merges field sets of points with the same identity: new fields are added, and if a field key collides, the later write's value **overwrites** the old value. Thus, two lines for the same point can supplement each other's fields, but sending `temperature_c=29.0` after `temperature_c=28.4` at the same timestamp replaces the previous value. Understand this behavior when designing retries or when multiple producers write to the same key.

## 6. Escaping characters and formatting fields properly

Line Protocol uses commas, spaces, and equals signs as syntactic delimiters. Whenever measurement/tag/field names or tag values contain those characters, escape them with a backslash `\` in the right position.

### 6.1 Measurement, tag key/value, and field key

In measurement, tag key/value, and field key positions, characters requiring escaping include:

- Comma `,` → `\,`
- Space → `\ `
- Equals `=` → `\=`

Example:

```text
weather\,indoor,location=HCM\ District\ 1 sensor\ name=28.4
```

Breakdown:

- Measurement: `weather,indoor`.
- Tag `location`: `HCM District 1`.
- Field key: `sensor name`.
- Field value: float `28.4`.
- Timestamp is omitted, so the server assigns receive time.

### 6.2 String field values

String field values must be enclosed in double quotes. If the content contains double quotes, escape them with `\`:

```text
door_event,device_id=d-01 message="door said \"open\", operator confirmed" 1704067205
```

Do not wrap tag values in double quotes the way you wrap string fields. Tag values are strings inside the tag set and must escape delimiters per tag rules; they do not use quote-wrapping syntax like string fields.

### 6.3 Quotes and field types

| Intended content | Line Protocol |
|---|---|
| Reading 28.4 | `temperature_c=28.4` |
| Integer 94 | `battery_pct=94i` |
| Boolean true | `opened=true` |
| String running | `state="running"` |
| String containing quotes | `message="sensor said \"ready\""` |

Do not quote numeric strings if you intend to perform arithmetic calculations: `temperature_c="28.4"` is a **string**, not a float. Conversely, do not omit quotes on text strings: `state=running` is invalid string field syntax.

## 7. Timestamp precision applies to the entire request

In the InfluxDB 2.x write API, the `precision` parameter specifies the unit for **every numeric timestamp in the payload**. The default is **nanoseconds (`ns`)**. Common values:

| Precision | Timestamp for 2024-01-01T00:00:00Z |
|---|---:|
| `s` | `1704067200` |
| `ms` | `1704067200000` |
| `us` | `1704067200000000` |
| `ns` | `1704067200000000000` |

If you send epoch seconds `1704067200` while omitting `precision=s`, the server interprets that number as nanoseconds and places the point at the wrong time. Within a single payload, there is no per-line precision parameter; normalize all timestamps to a single unit before batching.

**Omitting timestamps:** Line Protocol allows omitting the trailing timestamp. InfluxDB 2.x assigns the server time upon ingestion. This is convenient for smoke tests or real-time metrics, yet if an event carries a sensor event time, send the original timestamp. Never mix device timestamps and collector timestamps arbitrarily within the same measurement.

**Closely spaced samples:** if two readings sharing a measurement and tag set are rounded to the same timestamp under an overly coarse precision, they can collapse into the same point and colliding field keys will overwrite. Choose a precision fine enough to distinguish samples; do not inflate precision to fake clock accuracy.

## 8. Writing a multi-line payload with the InfluxDB 2.x CLI

This hands-on section uses **InfluxDB OSS 2.x**, the `influx` 2.x CLI, organization `lab-ops`, and test bucket `line_lab`. The bucket must exist before writing. The 2024 historical timestamp examples require a lab bucket with sufficient or infinite retention; never write into short-retention production buckets.

### 8.1 Create the lab bucket (if it does not exist)

```bash
export INFLUX_HOST="http://127.0.0.1:8086"
export INFLUX_ORG="lab-ops"
export INFLUX_TOKEN="REPLACE_WITH_AUTHORIZED_TOKEN"

# Run only if line_lab does not yet exist.
influx bucket create --org "$INFLUX_ORG" \
  --name line_lab --retention 0

influx bucket list --org "$INFLUX_ORG"
```

In OSS 2.x, retention `0` means **infinite retention**. Use this intentionally for lab buckets only; production buckets should have bounded retention.

### 8.2 Create a UTF-8 payload file

Create `batch.lp` with the following contents; each line is one point:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
env_sensor,device_id=s-01,site=hcm temperature_c=28.5,humidity_pct=65.0,battery_pct=94i 1704067210
env_sensor,device_id=s-02,site=hcm temperature_c=29.1,humidity_pct=61.0,battery_pct=87i 1704067200
```

Save the file as UTF-8. **Do not add a trailing comma at the end of the field set**, do not wrap each line in JSON, and do not join two points with commas.

### 8.3 Write the file using the CLI

```bash
influx write \
  --org "$INFLUX_ORG" \
  --bucket line_lab \
  --precision s \
  --file ./batch.lp
```

`--precision s` applies to the timestamps on all three lines. Upon success, the CLI need not print the points; verify using a query.

Stdin can also be used if your CLI tool/version supports standard input streaming; payload files are generally easier to review and replay under control.

## 9. Writing the same payload via HTTP Write API v2

The OSS 2.x HTTP API accepts Line Protocol in a **text body**, not JSON. Use `--data-binary` to preserve exact bytes and newlines in the file.

```bash
curl --include --request POST \
  "$INFLUX_HOST/api/v2/write?org=lab-ops&bucket=line_lab&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
```

**Expected result:** HTTP **204 No Content** on a successful write. A successful response does not return JSON listing the written points; query back to inspect contents.

Parameters:

- `org=lab-ops`: target organization (can also be organization ID).
- `bucket=line_lab`: target bucket (name or ID per API).
- `precision=s`: trailing timestamps are epoch seconds.
- `Authorization: Token ...`: token with **write** permission on the target bucket.
- `Content-Type: text/plain`: body is Line Protocol.
- `--data-binary @batch.lp`: sends the file as binary data, preserving newlines.

**Do not use** the query endpoint `/api/v2/query` for writing; that endpoint accepts Flux queries. Also do not POST a JSON array to `/api/v2/write` expecting the server to parse it automatically.

### 9.1 Error responses and partial writes

A multi-line payload **should not be assumed to be an all-or-nothing transaction**. When a batch has syntax errors, field type conflicts, invalid timestamps, or write failures, the server may return an error/partial write; read the response body and logs to determine which lines were rejected. Never conclude every line succeeded just because some points appear in queries.

Handling workflow:

1. Preserve the original payload and log request time, org, bucket, precision, and response code/message.
2. Identify the offending line/field; check commas, spaces, escaping, field types, and timestamps.
3. Retry only safely retryable data; keep the exact measurement, tag set, field keys, and timestamps to avoid creating new points.
4. Query to verify after retrying, as part of the batch may already have been written.
5. Track expected point counts vs. readback point counts; do not rely solely on HTTP status to judge overall pipeline health.

## 10. Querying to verify multiple fields and multiple points with Flux

After writing the historical batch, query with absolute timestamps:

```flux
from(bucket: "line_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or
    r._field == "humidity_pct" or
    r._field == "battery_pct"
  )
  |> sort(columns: ["_time"])
```

In Flux's result model, each field is normally represented as rows with `_field` and `_value`. Therefore, three fields from the same point appear as three rows sharing the same `_time` and tag set.

### 10.1 Using pivot to view one point per row

```flux
from(bucket: "line_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or
    r._field == "humidity_pct" or
    r._field == "battery_pct"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> keep(columns: [
    "_time", "site", "device_id",
    "temperature_c", "humidity_pct", "battery_pct"
  ])
  |> sort(columns: ["_time"])
```

With the sample payload, the expected output has three point rows:

| `_time` UTC | `device_id` | `temperature_c` | `humidity_pct` | `battery_pct` |
|---|---|---:|---:|---:|
| 00:00:00 | s-01 | 28.4 | 65.2 | 94 |
| 00:00:00 | s-02 | 29.1 | 61.0 | 87 |
| 00:00:10 | s-01 | 28.5 | 65.0 | 94 |

Tags in the group key are preserved during `pivot()`. Thus, two devices at the same timestamp still remain in separate rows/groups. `pivot()` changes only the **query output shape**, not how points are stored.

### 10.2 Counting samples per device

To verify how many temperature samples each device has:

```flux
from(bucket: "line_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> group(columns: ["device_id"])
  |> count()
```

Expected: `s-01` has 2 points, `s-02` has 1 point. Counting on one specific field avoids mistaking three fields in a single point for three separate samples. When counting **points/measurements** via a stable representative field, explicitly require that field in every point.

## 11. Duplicate points, field merging, and retries

In InfluxDB OSS 2.x, a point is identified by **measurement + full tag set + timestamp**. The field set holds the values for that point.

### 11.1 Two writes with the same identity

First write:

```text
env_sensor,device_id=s-01 temperature_c=28.4 1704067200
```

Subsequent write:

```text
env_sensor,device_id=s-01 humidity_pct=65.2 1704067200
```

The result is a single point containing both `temperature_c` and `humidity_pct` (the field sets are merged). If the later write sends the same key `temperature_c` with value 29.0:

```text
env_sensor,device_id=s-01 temperature_c=29.0 1704067200
```

The old `temperature_c` value is overwritten by the new value. Other fields absent from the newer write remain preserved in the merged point. Consequently, **replaying the exact same batch with identical data** usually adds no duplicate points, whereas replaying the same identity with different field values alters stored results.

### 11.2 Safer retry practices

- When retrying after a timeout, preserve the exact timestamps, tag sets, and field values of the original batch.
- Never stamp a fresh "now" timestamp on each retry if the event represents the same observation.
- If the system can emit two distinct events at the same timestamp, ensure sufficient timestamp resolution or a deliberate identifier design; do not treat random UUID tags as free since they inflate cardinality.
- If two producers write the same identity with different values, establish data ownership and conflict policies before deployment.

### 11.3 Line order is not display order

A payload may send the 00:00:10 point before the 00:00:00 point. InfluxDB stores data by timestamp; when displaying chronologically, queries should sort by `_time`. Never treat line order in a request as proof of processing order or event chronology.

## 12. Batching with Telegraf: one metric and one batch

Telegraf represents a metric with **measurement, tags, fields, and timestamp**. One metric is typically serialized into **one Line Protocol line**; a single flush can transmit many metrics as multiple lines in the same request to the output.

Example InfluxDB 2.x output configuration:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  organization = "lab-ops"
  bucket = "line_lab"
  token = "$INFLUX_WRITE_TOKEN"
```

`metric_batch_size` caps how many metrics are grouped into a single batch per agent configuration; `flush_interval` controls how often the output attempts to flush. One metric can hold multiple fields, so **the count of field values does not equal the count of metrics/points**.

You can test the two modes separately with:

```bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
```

`--test` prints metrics to verify inputs/parsers without running outputs. `--once` executes one full cycle including outputs, allowing you to verify batch writes to InfluxDB.

When designing batches:

- Set a bounded batch size, monitoring ingest rate and memory buffers.
- Balance throughput against latency: larger batches cut request overhead but wait longer to accumulate.
- Monitor output errors, retries, buffer full/drop events, and server responses.
- Never treat `--test` as a write test: test mode only prints metrics, whereas `--once` or a running agent exercises the output.
- Ensure Telegraf uses a write-scoped token for the right bucket and endpoint. If Telegraf runs in a container on the same network, the URL may be `http://influxdb2:8086`, not `localhost`.

## 13. Common errors when writing multiple fields/points

| Symptom | Cause | Fix |
|---|---|---|
| Server reports parse error on a line | Wrong spacing between tag set/field set/timestamp; missing field; bad comma/escaping | Inspect all three sections of each line, test one minimal point |
| Multiple points treated as one line | Using commas instead of newlines to separate points | Place each point on its own line |
| String value fails to parse | Missing double quotes or bad quote escaping | Use `field="text"` and escape inner double quotes |
| Field type conflict | Same field key alternates between float and string/integer in the same shard | Standardize types; use a new field key for intentional schema changes |
| Points overwritten | Same measurement/tag set/timestamp with colliding field key | Check timestamp precision and point identity; retry identical data |
| Point missing in recent queries | Historical timestamp, wrong precision, or range excludes the point | Check epoch/precision; query an appropriate absolute range |
| Some lines present, others missing | Partial write in batch or invalid subset of payload | Read error/response, isolate bad lines, query to reconcile |
| Telegraf emits metrics yet bucket is empty | `--test` skips outputs, or wrong token/URL/bucket | Run `--once` or full agent; check output logs |
| Two fields do not appear on the same Flux row | Flux represents fields as separate rows; or timestamps/tags do not match | Use `pivot()` for wide tables; confirm matching timestamps |
| Query count is triple the expected sample count | Counting all field rows instead of one representative field | Filter on one stable field or count points per defined logic |
| Batch timeout followed by retry mutates data | Retry generated new timestamps or altered field values | Preserve original identity and payload; inspect before/after retry |

## 14. Practice exercises

### Exercise A — Grouping multiple fields

A sensor emits temperature 30.2°C, humidity 70.1%, and battery 88% at the exact timestamp `2024-01-01T00:00:00Z`.

**Task:** write a single Line Protocol line with measurement `env_sensor`, tags `device_id=s-10`, `site=hn`, the three corresponding fields, and an epoch seconds timestamp.

**Answer:**

```text
env_sensor,device_id=s-10,site=hn temperature_c=30.2,humidity_pct=70.1,battery_pct=88i 1704067200
```

### Exercise B — Writing multiple points in one request

Two sensors s-10 and s-11 measure at the same instant, then s-10 measures again 10 seconds later. Write a three-line payload. **Criteria:** three lines, same measurement, right tags, later reading's timestamp differs from the first.

### Exercise C — Same point or separate points?

A gateway receives temperature at `10:00:00` and humidity at `10:00:05`. Should they be written as two fields in one point stamped `10:00:00`? **Answer:** no, because they do not share the same observation time; write two points or model each quantity's timestamp explicitly.

### Exercise D — Finding a precision error

A client sends epoch `1704067200` to `/api/v2/write` without the `precision` query parameter. Why does the point not land in 2024? **Answer:** the API interprets timestamps as nanoseconds by default while the sent value is in seconds; add `precision=s`.

### Exercise E — Analyzing duplicate points

Two lines share the same measurement, tag set, and timestamp; line 1 has `temperature_c=28.4`, and line 2 has `humidity_pct=65.2`. What is the result? What if line 2 also includes `temperature_c=29.0`? **Answer:** field sets are merged; a colliding field key is overwritten by the later write's value.

### Exercise F — Retrying after timeout

A 100-line payload times out on the client. Can you safely resend the entire batch? **Guided answer:** only if timestamps/identities/values are preserved unchanged and duplicate semantics are understood; query to reconcile because the server may have partially written the batch before the timeout. In systems requiring reliable delivery, design idempotency and track errors/ACKs rather than guessing from timeouts.

## 15. Takeaways

- **Multiple fields in one point:** use commas inside the field set; fields share measurement, tag set, and timestamp.
- **Multiple points in one payload:** each point occupies its own line; newlines separate points, which may vary in measurement/tags/timestamps.
- **Multiple fields do not equal multiple points**, and Flux field row counts do not equal sample counts.
- Timestamp precision applies to the entire payload/request; epoch seconds require `precision=s` on the 2.x API/CLI.
- Duplicate points merge field sets; colliding field keys take the later write. Retries must preserve identity and data.
- Batching cuts overhead yet requires bounded sizes and monitoring of partial writes, retries, and buffers.
- One Telegraf metric typically becomes one Line Protocol line; one flush may contain many lines.

When reading any payload, ask **"how many lines are there?"** to determine point count, then **"how many field keys does each line have?"** to determine value count. Those are two distinct structural levels of the same write format.

### Official documentation

- [InfluxDB OSS 2.x — Line Protocol syntax](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — Write data / HTTP API v2](https://docs.influxdata.com/influxdb/v2/get-started/write/).
- [InfluxDB OSS 2.x — Duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 2.x — Best practices for writing data and batching](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/).
- [InfluxDB OSS 2.x — CLI influx write](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/write/).
- [InfluxDB OSS 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/).
- [Telegraf — InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
- [Telegraf — Agent configuration, batch and buffer](https://docs.influxdata.com/telegraf/v1/configuration/).
