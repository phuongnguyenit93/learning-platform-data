# Detecting syntax errors, type mismatches, and time-unit errors

> **Chapter:** Line Protocol  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Diagnosing and fixing errors when writing time-series data to InfluxDB. This lesson focuses on line protocol syntax, escaping, field types, timestamps and precision, reading write API responses, and differences among InfluxDB OSS 1.x, OSS 2.x, and InfluxDB 3 Core.

## 1. Why can a line protocol line be rejected or land at the wrong time?

A gateway sends temperature data:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4 1735689600123
~~~

The sender assumes the trailing timestamp is milliseconds on 2025-01-01. Yet if the endpoint interprets that number as nanoseconds, the point lands in 1970. Another mistake can invalidate the entire line: forgetting the space between tag set and field set, omitting double quotes on a string field, or sending a numeric field as a string.

When the write API reports an error, answer three questions in order:

1. **Can the line be parsed?** Do measurement, tags, fields, and timestamp conform to line protocol syntax?
2. **Are data types compatible with the existing schema?** Is this field key currently used as float, integer, boolean, or string?
3. **Is the instant interpreted in the right unit?** Do the timestamp integer and precision parameter share the same contract?

After this lesson, learners will be able to:

- Break down a line protocol line into measurement, tag set, field set, and timestamp.
- Fix comma, space, equals, double-quote, and backslash errors.
- Distinguish float, integer, boolean, and string fields; understand type conflicts in TSM and InfluxDB 3 Core.
- Convert across s, ms, us, ns and choose the matching precision parameter for each write endpoint.
- Read HTTP status alongside response body to isolate parse, auth, target, schema, and batch errors.
- Use curl, Telegraf, and version-appropriate queries to verify a point after fixing.
- Avoid treating HTTP 204 as sole proof that all data landed accurately.

This lesson does not delve into measurement design, tag cardinality, resource organization, or overall retention configuration. Those belong to separate topics; here they are mentioned only when they directly help diagnose a line protocol error.

## 2. Read line protocol syntax before reading error messages

### 2.1. Standard structure of a line

~~~text
<measurement>[,<tag_key>=<tag_value>,...] <field_key>=<field_value>[,...] [<timestamp>]
~~~

Example:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,ok=true 1735689600123
~~~

| Part | Example | Rule |
| --- | --- | --- |
| Measurement | **sensor_readings** | Starts the line; cannot be empty |
| Tag key/value | **device=s-17**, **site=plant-a** | Sits before the first separating space; values are strings |
| Field key/value | **temperature_c=26.4**, **ok=true** | Sits after the first space; every point needs at least one field |
| Timestamp | **1735689600123** | Optional; integer per declared precision |

Delimiters with special meaning:

- **Commas** in the leading section separate measurement from tags and separate tag pairs.
- The **first space** separates measurement/tag set from the field set.
- **Commas** in the field set separate field pairs.
- The **next space** separates the field set from the timestamp.
- **=** connects key and value of a tag or field.
- One line protocol line corresponds to one point. Multiple points are normally sent as multiple lines separated by newlines.

Example with only measurement and field, no tags:

~~~text
process_stats cpu_pct=17.5
~~~

Example with tags but missing field set:

~~~text
process_stats,host=web-01,env=prod
~~~

The second line is not a valid point because it has **no fields**. Tags do not substitute for the field set.

### 2.2. Whitespace errors: parser misreads boundaries

Valid line:

~~~text
sensor_readings,device=s-17 temperature_c=26.4
~~~

Invalid line missing space before the field set:

~~~text
sensor_readings,device=s-17temperature_c=26.4
~~~

In the invalid line, the parser may read the entire string after measurement as part of the tag value or throw an error depending on structure; it cannot guess where the sender meant to split. Always check the first space: **before it is measurement/tags, after it is fields**.

A similar error happens when an unescaped space accidentally appears inside a measurement name or tag value. For example, measurement **server metrics** must be written as **server\ metrics** per escaping rules.

### 2.3. A batch is multiple lines, not an arbitrarily long single line

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4
sensor_readings,device=s-18,site=plant-a temperature_c=31.2
sensor_readings,device=s-19,site=plant-b temperature_c=24.9
~~~

Each newline ends one point. When assembling payloads in code, do not concatenate lines while forgetting newlines. Also never insert a real newline inside a string field; multi-line string content should be normalized or stored in an appropriate log store.

## 3. Escaping: commas, spaces, equals signs, and quotes

The line protocol parser uses certain characters as delimiters. If a name or value itself contains those characters, escape them in the right position.

### 3.1. Measurement, tag key, tag value, and field key

In these components, **commas**, **spaces**, and **equals signs** carry syntactic roles; backslashes also require escaping when present as literal data characters.

| Component | Characters to escape | Actual value example | How to write |
| --- | --- | --- | --- |
| Measurement | Comma, space | **weather, outdoor** | **weather\,\ outdoor** |
| Tag key | Comma, space, equals | **sensor type** | **sensor\ type** |
| Tag value | Comma, space, equals | **plant, line A** | **plant\,\ line\ A** |
| Field key | Comma, space, equals | **temperature c** | **temperature\ c** |
| Literal backslash | No escape needed unless preceding a special character | **rack\east** | **rack\east** |

Example:

~~~text
weather\,\ outdoor,site=plant\,\ line\ A temperature\ c=26.4
~~~

Read escaping by **context**. The equals sign is the key/value separator, so it must be escaped when appearing inside a tag key/value or field key; never escape the actual separating equals sign. Commas inside string fields are protected by double quotes, so tag-value escaping does not apply there.

### 3.2. String fields have separate rules

String fields must be wrapped in double quotes:

~~~text
device_state,device=s-17 state="offline"
~~~

If the string contains double quotes, escape them:

~~~text
device_state,device=s-17 message="sensor said \"offline\""
~~~

If the string contains literal backslashes, escape backslashes per line protocol rules:

~~~text
device_state,device=s-17 file_path="C:\sensors\plant-a\state.txt"
~~~

Common mistakes:

~~~text
# Wrong: unquoted string field
device_state,device=s-17 state=offline

# Right: double-quoted string field
device_state,device=s-17 state="offline"

# Wrong: inner double quotes unescaped
device_state,device=s-17 message="sensor said "offline""

# Right: inner double quotes escaped
device_state,device=s-17 message="sensor said \"offline\""
~~~

**Never wrap tag values in double quotes** just to signify a string. For example, **device="s-17"** can make the quotes part of the tag value, causing filter **device=s-17** to miss the data. Tags are already string values under their own syntax and need no quotes.

### 3.3. Do not over-escape blindly

Wrong escaping also corrupts data. Example:

~~~text
sensor_readings,device=s-17\,a temperature_c=26.4
~~~

Here the tag value is **s-17,a**. If the intent was two tags **device=s-17** and **site=a**, the line must be written:

~~~text
sensor_readings,device=s-17,site=a temperature_c=26.4
~~~

When investigating non-matching filters, compare **values after parser decoding**, not just the raw string visible in the payload. Two tag values that look nearly identical can differ by quotes, backslashes, or leading/trailing spaces.

## 4. Field types: float, integer, boolean, and string

### 4.1. Type differentiation rules

| Field type | How to write | Example | Notes |
| --- | --- | --- | --- |
| Float | Number without integer suffix | **26.4**, **5**, **-0.25**, **1e3** | **5** is parsed as float even without a decimal point |
| Signed integer | Integer with **i** suffix | **count=5i**, **offset=-12i** | Uses 64-bit signed integer |
| Boolean | Boolean literal | **true**, **false** | Use lowercase for consistency |
| String | Content inside double quotes | **state="running"** | Escape internal double quotes and backslashes |

Example point with all types:

~~~text
machine_status,device=s-17 temperature_c=26.4,sample_count=120i,online=true,firmware="v2.8.1"
~~~

Distinguish these lines:

~~~text
# Float:
sensor,device=s-17 sample_count=5

# Integer:
sensor,device=s-17 sample_count=5i

# String:
sensor,device=s-17 sample_count="5"
~~~

Three values look similar yet have different types. If an application needs to sum sample counts, **sample_count=5i** usually captures intent more clearly. When averages or percentiles are needed, floating-point fields fit the corresponding operations.

### 4.2. Integer bounds and serialization

Integers with suffix **i** are stored as signed 64-bit integers; values outside the signed 64-bit range can be rejected or trigger parse errors. Before serializing large counters, verify numeric bounds in the source language; never fall back to float just to dodge errors if unit-exact precision is required.

In JSON, some languages parse large numbers as floating point. To write large integers accurately, use a sufficiently wide integer type or control conversion during line protocol generation. Never tack an **i** suffix onto a string that already has a decimal point.

### 4.3. Boolean and string are not the same

~~~text
sensor,device=s-17 online=true
sensor,device=s-18 online="true"
~~~

The first line has a boolean field. The second line has a string field. Typed boolean queries will not treat string **"true"** as matching type. If a writer changes format without preserving type, errors may only appear once the schema already holds data.

### 4.4. Field type conflicts in TSM

In **InfluxDB OSS 1.x/2.x using TSM**, field types must stay consistent within a shard. Example:

~~~text
sensor_readings,device=s-17 temperature_c=26.4
sensor_readings,device=s-17 temperature_c="26.8"
~~~

Same measurement/field key **temperature_c**: first float, then string. Within the same shard, the server can return a **field type conflict** error and reject the line or batch. In TSM, different shards could historically store the same field key under different types; queries spanning shards can run into type-merging issues. That is an engine quirk, not a safe schema migration strategy.

Remediation:

1. Lock down field types in the data contract, e.g., **temperature_c is always float**.
2. Fix the source serializer before writing further data.
3. Do not rename fields or cast types arbitrarily just to silence the error.
4. If mismatched data already exists, assess affected shard/time ranges and plan reads/backfills to a new field or measurement under controlled procedures.
5. Test queries across both time ranges before and after the change.

### 4.5. Field type conflicts in InfluxDB 3 Core

InfluxDB 3 Core uses tables/columns with typed columns. Once a field column is created with one type, writing an incompatible value to the same column can be rejected. Do not assume TSM shard boundaries apply to Core, and do not wait for a new shard to magically resolve a type conflict.

If **temperature_c** must be float, every writer must serialize it as float. If data semantics genuinely change, use a new semantically clear field name (e.g., **temperature_raw_text** only if raw strings must be stored) and plan the transition; never reuse the same column name with arbitrary types.

## 5. Timestamp and precision: right number with wrong unit is still an error

### 5.1. Timestamps in line protocol are integers

The timestamp at the end of a line protocol line is an **integer Unix timestamp** in the unit specified by the API. Never place RFC3339 directly in this slot:

~~~text
# Right: integer timestamp
sensor_readings,device=s-17 temperature_c=26.4 1735689600123

# Wrong: do not put RFC3339 strings directly at the end of line protocol
sensor_readings,device=s-17 temperature_c=26.4 2025-01-01T00:00:00.123Z
~~~

If no timestamp is sent, InfluxDB assigns current time per write-path behavior. This is convenient for smoke tests, yet for delayed sensor telemetry, preserve the original **event time** so points sit at the right place on the timeline.

### 5.2. Same instant in four units

The instant **2025-01-01T00:00:00Z** has these equivalent Unix timestamps:

| Precision | Numeric value | Relationship |
| --- | ---: | --- |
| Seconds (**s**) | **1735689600** | Seconds since epoch |
| Milliseconds (**ms**) | **1735689600000** | s × 1,000 |
| Microseconds (**us**) | **1735689600000000** | s × 1,000,000 |
| Nanoseconds (**ns**) | **1735689600000000000** | s × 1,000,000,000 |

With fractional part **.123456789**:

~~~text
2025-01-01T00:00:00.123456789Z
1735689600123456789 ns
1735689600123456 us   (drops 789 ns)
1735689600123 ms      (drops 456789 ns)
~~~

When coarsening precision, sub-unit fractional information is lost or truncated/rounded per application conversion. Lost nanoseconds cannot be recovered by multiplying back up to ns.

### 5.3. Defaults and parameter names per endpoint

| Write API | Common precision values | Default when omitted | Key note |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x **POST /write** | **s**, **ms**, **u**, **ns** | **ns** | Target is database and optional retention policy |
| InfluxDB OSS 2.x **POST /api/v2/write** | **s**, **ms**, **us**, **ns** | **ns** | Target is organization + bucket |
| InfluxDB 3 Core native **POST /api/v3/write_lp** | **second**, **millisecond**, **microsecond**, **nanosecond**, **auto** | **auto** | Target is database |
| InfluxDB 3 Core v2 compatibility endpoint | Precision per v2 API | **ns** | Uses compatibility API, not native v3 |

For production, **declare precision explicitly** in the writer contract. Never allow one client to send milliseconds and another to send nanoseconds to the same endpoint without control.

### 5.4. Example of milliseconds misread as nanoseconds

Timestamp:

~~~text
1735689600123
~~~

- If precision is **ms**, it represents **2025-01-01T00:00:00.123Z**.
- If the endpoint treats it as **ns**, that number is just **1,735.689600123 seconds after epoch**, i.e., **1970-01-01T00:28:55.689600123Z**.

Thus a point can be accepted by the API yet land in 1970, fail to appear in a "last 15 minutes" dashboard, or get dropped by retention.

**Conversion rules:**

~~~text
ns = ms × 1_000_000
ns = us × 1_000
ms = s × 1_000
us = s × 1_000_000
~~~

Never infer precision solely by counting digits. Near-epoch values, negative timestamps, historical dates, or future timestamps can break the heuristic "10 digits is seconds, 13 digits is ms".

## 6. Separating syntax errors from schema and timing errors

| Error category | Example | Typical symptoms | Verification method |
| --- | --- | --- | --- |
| Parse/syntax | Missing field, wrong space, bad escaping | HTTP 400 or parse message | Inspect raw line and delimiter characters |
| Field type | Float sent as string | Field type conflict or schema error | Compare existing stored types vs. new payload |
| Precision/unit | ms interpreted as ns | Write succeeds yet query misses range | Convert timestamp to UTC in actual unit |
| Target | Wrong database/bucket/org | Not found, permission, or API error | Verify target and endpoint |
| Authorization | Invalid token or missing scope | 401/403 | Verify header and permissions |
| Partial batch | Mix of valid and invalid lines | Subset of data may write on partial-supporting endpoints | Read response body and query individual points |
| Query filter | Wrong tag value/case/field | Write succeeds, readback empty | Widen query, inspect raw tags/fields |

**Important:** HTTP status is only one signal. Capture the response body, request URL (with token redacted), sanitized payload, and server version. A reverse proxy can alter status codes; always inspect InfluxDB logs if the client only receives generic messages.

## 7. Write API responses across generations

### 7.1. OSS 1.x — /write

Example:

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/write?db=lp_lab&precision=ms' \
  --data-binary 'sensor_readings,device=s-17 temperature_c=26.4 1735689600123'
~~~

In a lab environment, database **lp_lab** must exist; unauthenticated examples suit only servers configured to allow such requests. If auth is enabled, supply credentials per v1 config. Expect **HTTP 204** on write success.

### 7.2. OSS 2.x — /api/v2/write

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=lp_lab&precision=ms' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'sensor_readings,device=s-17 temperature_c=26.4 1735689600123'
~~~

The v2 API uses **Token** in the Authorization header. Default precision is ns if omitted; this example explicitly sets **ms** so the 2025 timestamp is interpreted accurately.

### 7.3. InfluxDB 3 Core — /api/v3/write_lp

~~~bash
curl -sS -i --request POST \
  'http://localhost:8181/api/v3/write_lp?db=lp_lab&precision=millisecond&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor_readings,device=s-17 temperature_c=26.4 1735689600123'
~~~

Native v3 uses a **Bearer token**, database, and precision names like **millisecond**. **accept_partial=false** instructs rejecting the whole batch if any line is invalid, ideal for smoke tests so a partially written batch is never mistaken for full success. When using the v2 compatibility API on Core, headers, targets, and precision follow the compatibility contract; do not mix with native v3.

### 7.4. Interpreting status codes

| HTTP status | Common meaning | Recommended action |
| --- | --- | --- |
| **204** | Write API accepted request per endpoint contract | Run readback query to verify |
| **400** | Invalid syntax, payload, parameters, or data | Read body; check lines and precision |
| **401** | Missing or invalid authentication | Verify Token/Bearer and secret |
| **403** | Authenticated yet insufficient permissions | Check write permissions on target |
| **404** | Wrong path/endpoint or target not found | Confirm right generation and target |
| **413** | Payload/batch too large for server/proxy limits | Split batches, check configuration |
| **422** | Some v3 endpoints report schema/validation errors with this code | Read response body and version docs |
| **429** | Rate limited if service/proxy enforces limits | Back off, throttle rate, check quotas |
| **5xx** | Server or downstream component error | Inspect server logs, retry with limits |

These codes are **common signal groups**, not an immutable contract across every InfluxDB build, cloud service, and reverse proxy. In particular, type conflicts can appear under different status codes across APIs; the **response body** reveals the exact field, line, and reason.

## 8. Diagnostic practice: bisecting a batch into test lines

Suppose an application sends the batch:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,online=true
sensor_readings,device=s-18,site=plant-a temperature_c="31.2",online=true
sensor_readings,device=s-19,site=plant-b temperature_c=24.9,online=true
~~~

The second line sends **temperature_c** as a string while the other two lines use float. If the field type is already established as float in scope, this line can trigger a type conflict.

Procedure:

1. Send **one valid line** first to confirm endpoint, auth, and target.
2. Send each line of the batch individually, recording response code/body and order.
3. Fix the broken line to **temperature_c=31.2** (float), then retry.
4. Once every individual line succeeds, test the full batch and check the API's partial-write behavior.
5. Query the newly written data, comparing row counts, field values, tags, and timestamps.

Fixed payload:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,online=true
sensor_readings,device=s-18,site=plant-a temperature_c=31.2,online=true
sensor_readings,device=s-19,site=plant-b temperature_c=24.9,online=true
~~~

With v3 Core, test batches using **accept_partial=false** to prevent partial writes. When using an endpoint that defaults to allowing partial writes, read the error body and query which lines were accepted; never blindly resend the entire batch, as doing so can duplicate data or create distinct points if timestamps are assigned dynamically.

## 9. Readback verification after fixing

### 9.1. OSS 2.x — Flux

~~~flux
from(bucket: "lp_lab")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_readings" and
    r._field == "temperature_c" and
    r.device == "s-17"
  )
  |> keep(columns: ["_time", "_value", "device", "site"])
~~~

This query assumes the point has a timestamp within the last hour. If using hardcoded 2025 timestamps while running in 2026, adjust the time range to cover the data timestamp or write a fresh point at current time.

### 9.2. InfluxDB 3 Core — SQL

~~~sql
SELECT time, device, site, temperature_c
FROM sensor_readings
WHERE time >= NOW() - INTERVAL '1 hour'
  AND device = 's-17'
ORDER BY time DESC
LIMIT 20;
~~~

The SQL query must select the right **lp_lab** database on connect or via API parameter. If the query returns empty, temporarily drop the **device** filter, widen the time range, and verify table/column names. Never alter a schema just because of a bad filter.

### 9.3. OSS 1.x — InfluxQL

~~~sql
SELECT "temperature_c"
FROM "sensor_readings"
WHERE time > now() - 1h
  AND "device" = 's-17';
~~~

For v1, database **lp_lab** must be selected in the query API. InfluxQL filters tags as exact strings, so **s-17** differs from **S-17** and from **s-17** with invisible whitespace.

## 10. Telegraf: separating parser errors from output errors

A collector can receive messages yet emit no metrics if its parser does not understand the format. Example:

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/sensors"]
  data_format = "influx"
~~~

With **data_format = "influx"**, the payload must be line protocol. If a publisher sends JSON such as:

~~~json
{"device":"s-17","site":"plant-a","temperature_c":26.4}
~~~

the influx parser cannot automatically treat it as JSON; configure an appropriate JSON parser with tag/field mappings, or switch the publisher payload to line protocol:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4
~~~

When Telegraf fails to write, isolate two stages:

- **Input/parser:** is it receiving messages? Does the parser log syntax errors? Do parsed metrics have the expected measurement/tags/fields/types?
- **Output/API:** is Telegraf connecting to the right URL? Does the token have permissions? Does the batch hit field conflicts or wrong precision? What status/body appears in output logs?

If curl writes and reads successfully while Telegraf fails, focus on plugins, parsers, processors, outputs, and agent logs. If Telegraf reports success yet queries find nothing, inspect target, time range, tags, and field filters.

## 11. Pre-production error detection checklist

| Check category | Question | Pass criterion |
| --- | --- | --- |
| Syntax | Valid measurement, spaces, field set, and delimiters? | Single sample line parses/writes cleanly |
| Escaping | Comma/space/equals/backslash/quote escaped in right context? | Tag values and strings read back accurately |
| Field type | Field key has consistent type across writers? | Zero type conflicts |
| Timestamp | Timestamp is integer and precision is declared? | Readback lands at exact UTC instant |
| Encoding | Payload is UTF-8 and newlines separate points? | No control characters breaking lines |
| Target | Correct database/bucket/org and endpoint? | Write API accepts target |
| Authorization | Token has right type and scope? | No 401/403 |
| Batch | Reading response body and partial writes? | Know exactly which lines were written |
| Readback | Querying exact measurement/table, field, tag, time range? | Returns exact sent values |
| Retry | Retries/backoff preserve event timestamp? | Retries do not turn into new events |

**When a payload fails**, save a redacted sample, InfluxDB version, endpoint (without token), status code, and response body. That information lets others reproduce the issue without requesting credentials or production data.

## 12. Practice exercises with answers

**Exercise 1 — Spot the missing field error.**

~~~text
sensor_readings,device=s-17,site=plant-a 1735689600000000000
~~~

**Answer:** Missing field set. At least one field is required, e.g.:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
~~~

**Exercise 2 — Tag value containing a comma.** How do you write tag **site** with value **plant, line A**?

**Answer:**

~~~text
sensor_readings,device=s-17,site=plant\,\ line\ A temperature_c=26.4
~~~

Commas and spaces inside tag values are escaped; do not use double quotes like string fields.

**Exercise 3 — Distinguishing integer and float.** Where do **count=5** and **count=5i** differ?

**Answer:** **5** is float in line protocol; **5i** is signed integer. If the field already has a locked type in the shard/table, a writer toggling between them triggers a type conflict.

**Exercise 4 — String field containing quotes.** How do you write the string **sensor said "offline"**?

**Answer:**

~~~text
device_state,device=s-17 message="sensor said \"offline\""
~~~

Double quotes inside string fields must be escaped; tag values do not use the same double-quote rule.

**Exercise 5 — Wrong precision.** Timestamp **1735689600123** represents 2025 if in ms. If the v2 API treats it as ns, what instant does it land at?

**Answer:** **1970-01-01T00:28:55.689600123Z**. The v2 API defaults to ns; set **precision=ms** or convert the number to **1735689600123000000 ns**.

**Exercise 6 — HTTP 204 yet empty query.** List four possible causes.

**Answer:** Wrong bucket/database/org; time range excludes timestamp; wrong tag value/field/measurement filter; timestamp precision mismatch or points expired past retention. Also verify read token and query endpoint.

**Exercise 7 — JSON sent to the influx parser.** Telegraf sets **data_format="influx"** while the publisher sends JSON. What needs fixing?

**Answer:** Switch the publisher to line protocol or configure a JSON parser with explicit mappings for measurement, tags, and fields. The influx parser does not convert JSON to points automatically.

**Exercise 8 — Partial write.** A v3 batch has 10 lines, and one line fails. Should you assume zero lines were written?

**Answer:** No. Check **accept_partial** and the response body. For all-or-nothing testing, set **accept_partial=false** per Core API; if a partial write occurred, query to determine which lines are present before retrying.

## 13. Official references

Syntax and APIs can vary by product and release; select the exact documentation page for your running server:

1. [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
2. [InfluxDB OSS 1.x — Write data with HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/).
3. [InfluxDB OSS 1.x — Frequently asked questions on field types](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
4. [InfluxDB OSS 2.x — Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
5. [InfluxDB OSS 2.x — Write data with HTTP API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
6. [InfluxDB OSS 2.x — Troubleshoot writes](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
7. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
8. [InfluxDB 3 Core — Native write API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
9. [InfluxDB 3 Core — Write line protocol over HTTP](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
10. [Telegraf — Input data formats](https://docs.influxdata.com/telegraf/v1/data_formats/input/).

> **Diagnostic principle:** When a point fails to land in the right place, preserve the payload and inspect in order: **syntax boundaries → escaping → field types → timestamp precision → endpoint/target/permissions → readback**. Fix the exact faulty layer and resend a minimal sample; never tweak multiple factors simultaneously, as doing so obscures the root cause.
