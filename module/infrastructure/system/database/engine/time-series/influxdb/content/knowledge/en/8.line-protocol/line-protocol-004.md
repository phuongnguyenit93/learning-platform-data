# Representing string, boolean, float, integer, and unsigned integer in InfluxDB Line Protocol

> **Chapter:** Line Protocol  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Focus:** Encoding **field value data types** accurately in line protocol to prevent unintended type changes when ingesting metrics, sensor readings, and events into InfluxDB. Distinguishes syntax verified by official documentation across **InfluxDB 1.x, InfluxDB 2.x, and InfluxDB 3 Core**.

## 1. A single digit or quote can change the entire data type

Suppose a production-line control system emits machine cycle counts, safety status, and temperature:

```text
machine_metrics,site=hn,device_id=m07 status="running",safe=true,temperature_c=27.5,cycle_count=42i,bytes_received=900u 1735689600000000000
```

The point above contains **five distinct field value types**:

| Field | Literal in line protocol | Expected type | Role |
|---|---|---|---|
| `status` | `"running"` | String | Textual status |
| `safe` | `true` | Boolean | True/false flag |
| `temperature_c` | `27.5` | Float64 | Continuous value suitable for computation |
| `cycle_count` | `42i` | Signed integer (int64) | Integer counter that may carry a sign |
| `bytes_received` | `900u` | Unsigned integer (uint64) | Non-negative integer counter |

At the end of the line, `1735689600000000000` is a **Unix nanosecond timestamp**: **2025-01-01 00:00:00 UTC**. Timestamps do not belong to the five **field value** types listed above.

Try changing just the `cycle_count` literal:

```text
machine_metrics,site=hn,device_id=m07 cycle_count=42
machine_metrics,site=hn,device_id=m07 cycle_count=42i
machine_metrics,site=hn,device_id=m07 cycle_count=42u
machine_metrics,site=hn,device_id=m07 cycle_count="42"
```

All four look like "42", yet they are respectively **float**, **signed int64**, **unsigned uint64**, and **string** on the engines that support them. Never write them consecutively into the **same field key of the same measurement/table**: changing types can trigger a *field type conflict*, especially within the same shard in 1.x/2.x or the same table in 3.x. These lines are solely for **comparing syntax**, not a valid batch to write into a single schema.

Learning objectives:

1. Read line protocol quickly and identify the exact type of each field value.
2. Construct syntactically valid string, boolean, float, signed integer, and unsigned integer literals.
3. Understand int64/uint64 bounds, float64 precision limits, and the meaning of quotes and `i`/`u` suffixes.
4. Avoid escaping errors, parser failures, type conflicts, and mismatches caused by conversions from JSON, Telegraf, or SDKs.
5. Verify data types using queries tailored to the deployed InfluxDB version.

## 2. Distinguishing field values from tag values, key names, and timestamps

Line protocol follows the general structure:

```text
<measurement_or_table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

In InfluxDB 1.x/2.x, the leading part is **measurement**; in InfluxDB 3, it is **table**. The field set is required; tag set and timestamp may be omitted. The first **unescaped** space separates the measurement/tag group from the field set, and the next space separates the field set from the timestamp.

```text
#            measurement  tag set                  field set                                      timestamp
machine_metrics,site=hn,device_id=m07 status="running",safe=true,temperature_c=27.5 1735689600000000000
```

**Only field values are typed as string/boolean/float/int/uint under this lesson's syntax.** Tag keys and tag values are strings. For example:

```text
machine_metrics,site=001,verified=true safe=false 1735689600000000000
```

- `site=001` is a **tag** with string value `001`, not the number 1.
- `verified=true` is also a **tag** with string value `true`, not a boolean.
- `safe=false` sits **after the separating space**, so it is the actual **boolean false field**.

Choose tags for identifying/filtering dimensions like `site`, `device_id`, `host`, while placing measured values like `temperature_c`, `request_count` in fields. Tag/field design depends on query patterns and the engine, yet you **cannot "type" a tag as a number using `i`/`u` suffixes**. For instance, `device_id=12i` inside the tag set remains the literal string `12i`.

Each point can carry multiple differently typed fields sharing one timestamp. Group fields measured for the **same entity at the same instant**, such as status, counter, and voltage of the same machine; do not merge readings from different timestamps just to make a shorter line.

## 3. Syntax table for the five field value types

| Type | Correct syntax | Easily confused syntax | Notes |
|---|---|---|---|
| **String** | `state="running"` | `state=running`, `state='running'` | **Double quotes required** around string fields |
| **Boolean** | `safe=true`, `safe=false`, `safe=t` | `safe="true"` | Unquoted; double quotes turn it into a **string** |
| **Float64** | `value=42`, `value=42.0`, `value=-0.25`, `value=1.5e3` | `value="42.0"` | **Default numeric type** when lacking `i`/`u` |
| **Signed int64** | `count=42i`, `delta=-7i`, `count=0i` | `count=42` | **`i`** suffix preserves 64-bit signed integer |
| **Unsigned uint64** | `bytes=42u`, `bytes=0u` | `bytes=-7u`, `bytes=42i` | **`u`** suffix, non-negative integers only; confirmed supported in **2.x/3.x** |

On the same line, separate fields with commas **and no spaces**:

```text
typed_examples,site=lab message="ready",enabled=true,ratio=0.75,signed_delta=-12i,unsigned_total=99u 1735689600000000000
```

**Version note:** examples illustrating all five types apply directly to **InfluxDB 2.x or InfluxDB 3**. Official **InfluxDB 1.x OSS** line protocol docs list float, signed integer, string, and boolean, and **do not guarantee the unsigned `u` type**. For 1.x compatibility, do not inject `99u` without verifying the exact running build; use signed `99i` if values fit in int64 or design an appropriate schema for larger values. Do not convert large uint64 values to float assuming all digits remain exact.

## 4. String: double quotes are reserved for field values

### 4.1. Standard syntax

String fields must wrap their content in **double quotes `"..."`**:

```text
events,service=checkout message="payment accepted" 1735689600000000000
events,service=checkout result="OK" 1735689660000000000
events,service=checkout detail="" 1735689720000000000
```

- `message="payment accepted"` is a string field with an internal space: valid.
- `result="OK"` stores the string `OK`; no enum or boolean inference occurs.
- `detail=""` represents an empty string. An empty string **differs** from omitting the field from the point altogether.
- Case-sensitive: `"OK"` and `"ok"` are two different strings.

**Never use single quotes** for string fields in line protocol:

```text
# WRONG: invalid string field syntax
events message='payment accepted'

# WRONG: unquoted string field
events message=payment_accepted

# RIGHT
events message="payment accepted"
```

Single quotes inside **SQL/InfluxQL queries** are a different context; do not borrow query quoting rules for line protocol.

### 4.2. Escaping double quotes and backslashes

If the content needs a double quote, use `\"` **inside the string field**. To represent a literal backslash, escape appropriately with `\\` when generating the payload.

```text
events,service=checkout message="user said \"retry\"" 1735689600000000000
events,service=checkout path="C:\\logs\\agent" 1735689660000000000
```

Parsed values are `user said "retry"` and `C:\logs\agent` respectively. If line protocol passes through a **JSON string, YAML, shell, or SDK**, outer language layers have their own escaping rules. For instance, a `\` character may need an extra escape layer in JSON; distinguish a **JSON literal** from the **actual line protocol payload bytes**.

Commas, equals signs, spaces, and colons **inside a double-quoted string field** normally do not need **tag value** escaping:

```text
events message="temperature: 28.5 C, status=ok" 1735689600000000000
```

This field value is a single complete string. Do not split it into multiple fields at the comma inside double quotes.

### 4.3. Quotes around measurement/tag names do not "string-wrap" them

Compare:

```text
# Avoid: double quotes become a literal part of the tag value
events,site="hn plant" status="ok" 1735689600000000000

# Correct: escape the space in the tag value
events,site=hn\ plant status="ok" 1735689600000000000
```

In line protocol, double quotes only mean **string field typing**. Using double quotes around tags/measurements usually makes the quote characters **part of the value/name**, while spaces still require escaping; the first line can fail parsing due to the unescaped space. To avoid convoluted query fixes, prefer simple key/tag names such as `site=hn_plant`.

### 4.4. Do not confuse strings with structured JSON data

To store a description like `{"reason":"hot"}` as **one string field**, escape the JSON quotes inside line protocol:

```text
events,site=hn payload="{\"reason\":\"hot\"}" 1735689600000000000
```

InfluxDB does not automatically interpret `payload` as a JSON object with subcolumn `reason` just because its text resembles JSON. If you frequently filter or group by `reason`, consider a `reason=hot` tag or separate field according to your system's data model. For large logs with flexible schemas, evaluate a dedicated log/event store.

## 5. Boolean: unquoted and never arbitrarily replaced with 0/1

### 5.1. Accepted write forms

Line protocol documentation for **InfluxDB 2.x and 3 Core** lists the following forms:

| Value | Literals accepted on **write** |
|---|---|
| True | `t`, `T`, `true`, `True`, `TRUE` |
| False | `f`, `F`, `false`, `False`, `FALSE` |

Normalize producer output to **lowercase `true` and `false`** to improve readability and reduce parser issues across tools.

```text
health,host=api01 online=true 1735689600000000000
health,host=api01 online=false 1735689660000000000
health,host=api02 online=t 1735689600000000000
health,host=api02 online=F 1735689600000000000
```

`online=true` and `online=t` are both boolean true; `online=false` and `online=F` are both boolean false. This is **write-time** syntax; when querying with InfluxQL, Flux, or SQL, use boolean literals matching the **query language**, rather than assuming every shorthand works in query parsers.

### 5.2. Four similar-looking literals with different types

```text
# String "true":
flags,name=x value="true"

# Boolean true:
flags,name=x value=true

# Float one:
flags,name=x value=1

# Signed integer one:
flags,name=x value=1i
```

Do not write these lines into the same `value` field of the same schema; this is solely a comparison example. For a boolean indicator like `machine_running`, send `running=true`. Do not use `running="true"` if queries filter on boolean; do not use `running=1` when schemas or alerting engines expect boolean.

### 5.3. Boolean is not equivalent to missing data

A device reporting `healthy=false` differs from a device **not sending the `healthy` field**. If you need to alert when a machine stops emitting data, distinguish:

- `false`: an actual reading/flag confirmed the condition is false.
- **No point/field:** no data is available yet to conclude anything, not false.
- **Delayed data:** may not yet appear within the current query time range.

Do not coerce null/unknown values in a source payload into boolean false if they mean "unknown". Define explicit rules for missing data, quality flags, or parser errors aligned with your alerting logic.

## 6. Float64: default numeric value when lacking a suffix

InfluxDB uses **IEEE-754 binary64** values for float fields. Any numeric literal without an `i`/`u` suffix is parsed as float.

```text
environment,site=hn temperature_c=28.5 1735689600000000000
environment,site=hn temperature_c=-3.25 1735689600000000000
science,lab=a measurement=6.022e23 1735689600000000000
science,lab=a ratio=-7.5e-3 1735689600000000000
sample,source=test value=42 1735689600000000000
```

`42` in `value=42` is a float, **not int64**; `42i` is int64. You can write `42.0` for visual clarity, though both are the same float64 type.

### 6.1. Binary64 does not represent every decimal fraction exactly

`temperature_c=0.1` is the closest float64 approximation to decimal 0.1. For temperature display, this is normally acceptable. For currency or exact reconciliation, do not assume float64 preserves every decimal digit accurately; consider storing **scaled integer values**, such as `amount_cents=12345i` instead of `amount=123.45`, if appropriate for business rules.

### 6.2. The 2^53 threshold and precision loss when integers become floats

IEEE-754 float64 represents integers exactly up to **2^53 = 9,007,199,254,740,992**. Not all integers **above that threshold** are represented exactly.

```text
# Meaning: floating-point number; DOES NOT preserve all large integers exactly
counters,host=a packets=9007199254740993

# On 2.x/3.x: signed integer, retains exact value within int64 range
counters,host=a packets=9007199254740993i

# On 2.x/3.x: unsigned integer, also retains exact value within uint64 range
counters,host=a packets_u=9007199254740993u
```

The first line is **float**, so it may be rounded during write, read, or computation. Storing `i`/`u` preserves integer precision within the storage type's range; however, some aggregation/query functions or client tools may convert values to float or JSON numbers and reintroduce rounding. For very large IDs or counters, verify the **entire data path** from producer to dashboard.

### 6.3. Do not send NaN or infinity as valid measurements

Numeric fields must be finite numbers. Never write `value=NaN`, `value=+Inf`, or `value=-Inf` expecting valid float readings. At the collector, enforce a clear policy: drop the field, attach a quality flag, route error events separately, or apply a validated imputation rule. Never replace broken readings with `0`, as 0 can be a real measurement and skews averages and alerts.

## 7. Signed integer (int64): `i` suffix is mandatory

Signed integer fields are stored in **64 bits** across versions confirmed by line protocol docs. Range:

```text
-9223372036854775808i ... 9223372036854775807i
```

Valid examples:

```text
meter,device_id=m07 delta_count=-7i 1735689600000000000
meter,device_id=m07 delta_count=0i 1735689660000000000
meter,device_id=m07 delta_count=12i 1735689720000000000
counter,device_id=m07 samples=9223372036854775807i 1735689600000000000
```

If `12` has no `i`, it is **float64**. If `"12i"` is quoted, it is a **string** containing `12i`. `12.0i` is not a valid integer literal because the part before `i` must be an **integer**.

Invalid or out-of-range examples:

```text
# WRONG: exceeds max signed int64
counter count=9223372036854775808i

# WRONG: integer syntax with a decimal fraction
counter count=12.0i

# WRONG relative to int64 intent: string containing "12"
counter count="12"
```

Choose int64 for counters, sample counts, positive/negative deltas, and integer quantities that can be signed. For monotonically increasing counters, unsigned may fit better, though older products/SDKs do not always support it. If negative values are needed (e.g., adjustments or inventory deltas), **do not** use uint64.

### 7.1. Application-side overflow before sending

Some SDKs and languages use 32-bit integers or convert integers to float64 by default. If source data has already lost precision or overflowed before generating line protocol, appending `i` afterward **cannot recover the value**. Use a proper int64 type from sensor/protocol ingestion onward, validate ranges, and only then serialize.

For example, from JSON in JavaScript: a large JSON number may be parsed as `Number` and rounded immediately. Parse large integers from strings/BigInt or use an int64-capable serializer, then output a **decimal literal with the `i` suffix** per the defined schema.

## 8. Unsigned integer (uint64): `u` suffix, no negative numbers

Unsigned integers store **64-bit unsigned** whole numbers, range:

```text
0u ... 18446744073709551615u
```

Syntax officially documented for **InfluxDB 2.x and InfluxDB 3 Core**:

```text
network,interface=eth0 bytes_rx=0u 1735689600000000000
network,interface=eth0 bytes_rx=1024u 1735689660000000000
network,interface=eth0 bytes_rx=18446744073709551615u 1735689720000000000
```

- `0u` is uint64 zero, distinct from `0i` (signed) and `0` (float).
- `1024u` is uint64 1,024; the `u` must not be inside quotes.
- `18446744073709551615u` is the **maximum** value in uint64 range; the client pipeline must preserve it intact. Avoid performing additions/aggregations on boundary values without understanding overflow behavior.
- `-1u` is **invalid** because unsigned integers do not accept negative numbers.
- `18446744073709551616u` **exceeds** uint64 range.
- `1.0u` is not a valid uint64 literal; an integer must precede `u`.

### 8.1. Correct type does not guarantee every calculation is valid

`bytes_rx` is a cumulative byte counter. To compute bytes/second throughput, take the **difference between samples over time**, handling counter resets, rollovers, and missing/delayed points; do not call `SUM(bytes_rx)` across snapshots and call it total traffic. Unsigned fits non-negative counters, yet rate computation still requires proper query design.

### 8.2. Support scope by version: do not assume `u` works in every 1.x release

InfluxDB OSS 1.x documentation at [Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) lists only float, signed integer, string, and boolean; the 1.x FAQ also defines integer as **signed int64**. Therefore:

- Use `i` for integers within signed int64 across **1.x/2.x/3.x**-compatible pipelines.
- Use `u` for uint64 once **2.x or 3.x** and client/parser support are confirmed.
- If values must exceed `9223372036854775807` while maintaining 1.x compatibility, do not simply drop `u` to fall back to float (losing precision). Redesign: store as string, split into well-defined parts, or use a suitable store/engine, and test querying applications.
- In Telegraf/SDKs, plugins **may** convert integers to floats automatically or support only specific types; verify parser/output versions before deploying the data path.

Do not treat v2/3 uint64 documentation as a guarantee that every legacy exporter understands `u`.

## 9. Escaping strings: differences between names/keys/tags and string fields

Many errors diagnosed as "wrong type" actually stem from how the parser splits spaces or commas. Proper typing must go hand in hand with proper escaping.

| Position in line protocol | Commonly escaped characters | Example |
|---|---|---|
| Measurement/table name | Space, comma | `room\ temp value=1.0` |
| Tag key | Space, comma, equals | `tag\ name=hn` |
| Tag value | Space, comma, equals | `site=ho\ chi\ minh` |
| Field key | Space, comma, equals | `field\ name=2i` |
| **String field value** | Double quotes inside `"..."`, backslash | `note="value \"quoted\""` |
| Timestamp | No quotes or escaping | `1735689600000000000` |

Complete example:

```text
device\ status,site=ho\ chi\ minh,device\ id=d07 message="voltage \"high\", check again",active=false,voltage_v=241.5,alarms=2i 1735689600000000000
```

Here:

- `device\ status` is the measurement/table name containing a space.
- `site=ho\ chi\ minh` and `device\ id=d07` illustrate tag escaping; in real schemas prefer readable keys like `device_id`.
- `message="voltage \"high\", check again"` is **one string field** containing a comma and escaped double quotes.
- `active=false` is boolean; `voltage_v=241.5` is float; `alarms=2i` is signed integer.

**Never wrap timestamps in double quotes.** Never put spaces between fields in a field set, e.g., `a=1i, b=2i` can make the parser treat everything after the space as a timestamp. Correct syntax is `a=1i,b=2i`.

### 9.1. Multi-line text data

Line protocol uses LF `\n` to separate points. Do not embed **physical newlines** inside a string field expecting the parser to treat it as a single value. If an application needs to store multi-line text, define a conversion rule or use a suitable log store; string serialization with `\n` in programming languages does not imply the line protocol API permits newlines inside a field.

### 9.2. Unicode and emoji

String field values may contain UTF-8. For example:

```text
events,site=hn note="Đã hiệu chuẩn ✅",success=true 1735689600000000000
```

There is no need to convert Unicode characters to ASCII if the pipeline and HTTP payload standardize on UTF-8. Check string/line size limits per **product**: v1/v2 docs describe string limits differently from v3; 3 Core docs state field strings up to **1 MB**, and table/tag/field keys up to **64 KB**. Do not apply 3 Core's 1 MB figure as a universal guarantee for InfluxDB 1.x/2.x.

## 10. Type conflicts: errors that can surface after millions of points

Suppose a telemetry source writes:

```text
temperature,site=hn value=28.5 1735689600000000000
temperature,site=hn value="sensor offline" 1735689660000000000
```

The producer reused the same **field key `value`** to store both float and string. Upon reaching the database, a **field type conflict** can occur.

### 10.1. InfluxDB 1.x/2.x TSM

In 1.x/2.x using TSM, a measurement's field key must have a **consistent type within the same shard**. Docs note that different types can appear **across shards**, yet you should never exploit that to mutate schemas because queries spanning shards can yield unpredictable results or type-casting errors. Within a shard, writing a float then a string is typically rejected, with the server explicitly reporting a field type conflict.

Root-cause fix:

```text
# Field temperature_c is always float; status_text is a separate string field
temperature,site=hn temperature_c=28.5,status_text="normal" 1735689600000000000
temperature,site=hn status_text="sensor offline",sensor_ok=false 1735689660000000000
```

The second point omits `temperature_c` because no valid reading exists. Do not turn `temperature_c` into the string `"N/A"` or put 0 as an error placeholder if 0 is a valid reading.

### 10.2. InfluxDB 3 Core: table-based typed columns

InfluxDB 3 represents fields as typed columns within a table. Once `temperature_c` is written as float, switching to string in subsequent lines causes a **schema/type conflict**. Do not rely on TSM-style shard boundaries to "change types over time" in 3.x.

If meaning or type truly changes, create a different field name with clear version/unit, such as `sensor_value_text` alongside `temperature_c`, or create a table with a new schema and a planned migration process. All producers sharing a field name must honor a unified type contract.

### 10.3. Why `i`, `u`, and float are not interchangeable

```text
# Types are decided at parse time; these are 3 distinct field keys:
metrics,source=lab count_signed=7i,count_unsigned=7u,count_float=7 1735689600000000000
```

If producer A writes `count_signed=7i` and producer B after a library upgrade sends `count_signed=7`, writes can be rejected. To avoid silent failures, test serialization output in CI pipelines and monitor write error rates.

## 11. Practice: a dataset containing all five types (InfluxDB 2.x)

This lab targets **InfluxDB OSS 2.x**, with organization `lab-org`, bucket `typed_lab`, and an appropriate read/write token. Syntax for all five types is verified per 2.x line protocol docs.

### 11.1. Sample data

```text
device_metrics,site=hn,device_id=d07 state="running",healthy=true,temperature_c=27.5,cycle_count=12i,bytes_rx=150u 1735689600000000000
device_metrics,site=hn,device_id=d07 state="stopped",healthy=false,temperature_c=28.0,cycle_count=13i,bytes_rx=200u 1735689660000000000
```

Both points share measurement/tag set yet have **different timestamps**, so they coexist; all five fields preserve their types across both writes. The `u` suffix denotes uint64 in InfluxDB 2.x. The data date is fixed at **2025-01-01**, so queries must use a time range covering that date.

**Lab prerequisites with fixed timestamps:** bucket `typed_lab` needs retention long enough to keep data from 2025-01-01 (e.g., infinite retention in test environments), and the server must allow backfilling old points. For buckets keeping only 7 or 14 days, replace both timestamps with recent times within retention and adjust `range()` in the queries accordingly. Do not blame field syntax for missing query results when data has actually expired.

### 11.2. Writing via the v2 API

On a machine with Bash and `curl`, prepare a token authorized to write to `typed_lab`. The command uses `--data-binary` to preserve line contents intact:

```bash
# Token is loaded from a secret manager / environment variable, never printed to logs.
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  "http://127.0.0.1:8086/api/v2/write?org=lab-org&bucket=typed_lab&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary $'device_metrics,site=hn,device_id=d07 state="running",healthy=true,temperature_c=27.5,cycle_count=12i,bytes_rx=150u 1735689600000000000\ndevice_metrics,site=hn,device_id=d07 state="stopped",healthy=false,temperature_c=28.0,cycle_count=13i,bytes_rx=200u 1735689660000000000'
```

Bash `$'...\n...'` produces a real LF between the two points; this is **Bash syntax** and will not run verbatim in PowerShell. In cross-platform scripts, construct UTF-8 byte payloads via an SDK or verified data file before POSTing to avoid multi-layer escaping. HTTP 204 typically indicates success; HTTP 400 usually points to line protocol/type errors; 401/403 indicates token/org/bucket issues.

### 11.3. Verifying field types in Flux

Flux on **InfluxDB 2.x** represents each field in `_field` and its value in `_value`. Run:

```flux
import "types"

from(bucket: "typed_lab")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:02:00Z)
  |> filter(fn: (r) =>
    r._measurement == "device_metrics" and r.device_id == "d07"
  )
  |> map(fn: (r) => ({r with value_type: types.isType(
    v: r._value,
    type: "string"
  )}))
```

The query above illustrates checking **string fields** with `types.isType` (`value_type` column is boolean). To check other types, change `type: "string"` to another supported type per [Flux type functions](https://docs.influxdata.com/flux/v0/stdlib/types/istype/). Do not treat `_value` rendering as `12` in a result table as proof of int64 vs. uint64: inspect the result datatype metadata (annotated CSV or query tool), where signed integer and unsigned integer have distinct types, typically `long` and `unsignedLong`.

Example checking key numeric fields specifically:

```flux
from(bucket: "typed_lab")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:02:00Z)
  |> filter(fn: (r) =>
    r._measurement == "device_metrics" and
    (r._field == "cycle_count" or r._field == "bytes_rx")
  )
  |> keep(columns: ["_time", "_field", "_value", "device_id"])
```

Expected: `cycle_count` has values 12 and 13 (signed integer); `bytes_rx` has values 150 and 200 (unsigned integer). If a client displays different types, inspect the parser, collector config, and result metadata.

### 11.4. Quick verification with version-specific queries for 1.x/3.x

**InfluxDB 1.x:** use only string, boolean, float, and signed int64 fields in compatibility tests, **omitting the uint64 field** if your 1.x build does not support it. Inspect field keys/types:

```sql
-- InfluxQL 1.x, inside the database containing measurement device_metrics
SHOW FIELD KEYS FROM "device_metrics";
SELECT "state", "healthy", "temperature_c", "cycle_count"
FROM "device_metrics"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:02:00Z';
```

**InfluxDB 3 Core:** after writing the same line protocol to table `device_metrics` using the **3.x** API/CLI against the target database, inspect with SQL:

```sql
SELECT time, site, device_id,
       state, healthy, temperature_c, cycle_count, bytes_rx
FROM device_metrics
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:02:00Z'
ORDER BY time;
```

In InfluxDB 3, `state`, `healthy`, `temperature_c`, `cycle_count`, and `bytes_rx` are **typed columns**. Use the engine's schema/metadata APIs to verify types when needed instead of inferring types from UI formatting. Do not run 2.x Flux on 3 Core.

## 12. Error identification table: before sending and when rejected by the server

| Payload | Initial expectation | Reality / issue | Fix |
|---|---|---|---|
| `value=42` | Int64 | **Float64** by default | `value=42i` |
| `value="42"` | Number 42 | **String** `42` | Remove quotes; use `42i` or `42.0` per schema |
| `value=42u` | Int64 | **Uint64** on 2.x/3.x | `42i` if signed is required |
| `value=-1u` | Uint64 | **Invalid**, unsigned cannot be negative | Use `-1i` if negative numbers are needed |
| `value=1.5i` | Integer | **Invalid**, integer literal contains decimal point | `1.5` (float) or convert at source |
| `value='ok'` | String field | Single quotes invalid for string fields | `value="ok"` |
| `value=ok` | String field | Unquoted text invalid | `value="ok"` |
| `value="true"` | Boolean | **String** | `value=true` |
| `value=1` | Boolean true | **Float64** | `value=true` |
| `value=TRUE` | String TRUE | **Boolean true** | `value="TRUE"` if string is desired |
| `value=18446744073709551616u` | UInt64 | Exceeds uint64 limit | Check overflow at source |
| `msg="a "quoted" value"` | Quoted string | Internal quotes unescaped | `msg="a \"quoted\" value"` |
| `site=ho chi minh` in tag | Tag string | Spaces split sections incorrectly | `site=ho\ chi\ minh` |
| `a=1i, b=2i` in field set | Two fields | Misplaced space | `a=1i,b=2i` |
| `value=null` | NULL | Not a valid null field literal | Omit field or model a quality flag |
| `value=NaN` | Float | Not valid float data for ingestion | Handle error at collector |

**Note:** Some inputs are rejected immediately by the parser; others are *accepted yet semantically wrong* and only surface during queries or subsequent writes. For example, `"true"` is a valid string, yet wrong if the field contract specifies boolean.

### 12.1. Error sources when converting from devices, Telegraf, or SDKs

- **JSON types differ from InfluxDB types:** JSON has number/string/bool, without distinguishing float64, int64, and uint64 via suffixes. SDKs must apply explicit mapping.
- **Large counters in JavaScript:** parsing through `Number` can round values before serialization; use a proper big-integer serializer.
- **Telegraf parsers/converters:** verify whether actual output is `42`, `42i`, or `42u`; type-casting configurations can alter the schema and cause write errors.
- **Mixing measurements and error messages in one field:** `temperature_c=28.5` then `temperature_c="offline"` is an anti-pattern. Split into `temperature_c` and `sensor_status`.
- **Unit or precision changes:** both are floats, yet `temperature_c=30` and `temperature_f=30` mean different things; schemas must record units.
- **Dropped timestamps:** omitting timestamps causes the server to use receive time, skewing backfilled sensor data. Timestamps are outside the field set and must be managed separately.

For metrics/IoT pipelines, monitor rejected point rates, alert on type conflicts, and track missing data ratios. Never coerce all unparseable values into strings: ingest errors may vanish, yet dashboard calculations are destroyed.

## 13. Workflow for designing a data-type contract

A field contract aligns producers, Telegraf, the database, and dashboards on how values are interpreted.

| Data family | Field | Line protocol type | Semantic rule |
|---|---|---|---|
| `environment` | `temperature_c` | Float: `28.5` | °C, continuous measurement |
| `environment` | `sensor_ok` | Boolean: `true` | Sensor reporting valid state |
| `environment` | `note` | String: `"calibrated"` | Optional descriptive text |
| `machine_metrics` | `cycle_count` | Signed int64: `42i` | Total cycles or delta, clearly defined |
| `network` | `bytes_rx` | Unsigned uint64: `1024u` on 2.x/3.x | Non-negative counter; handle reset/rollover |

Also define the **tag set** (`site`, `device_id`, `host`), **timestamp** (UTC event-time and precision), **missing/null** policy, and schema **version**. When `cycle_count` needs to change from int to float or change units, do not silently mutate the field key: design a migration plan and test existing queries.

Deployment steps:

1. Identify the engine—InfluxDB 1.x, 2.x, or 3.x—and consult the line protocol docs for the **exact product**.
2. Name fields to express quantity and unit; pick string/bool/float/int/uint by semantics, not JSON appearance.
3. Write sample payloads covering **0, negative numbers, large numbers, Unicode, strings with quotes, missing values, and invalid types**.
4. Validate payloads **before writing**: escaping, spaces, suffixes, value ranges, timestamp precision.
5. Write to a test bucket/database running the same version as production; verify datatypes via queries/schema metadata.
6. Let Telegraf/SDK run steadily in staging; watch for type conflicts, dropped fields, and dashboard calculation accuracy.
7. Finalize migration only once all calculations and alerts stay accurate across the schema change.

```mermaid
flowchart TD
    A["Read data from sensor / API / agent"] --> B{"Numeric value for calculation?"}
    B -- "No" --> C{"True/false flag?"}
    C -- "Yes" --> BO["Boolean: true or false"]
    C -- "No" --> ST["String: double-quoted, properly escaped"]
    B -- "Yes" --> D{"Must be exact integer?"}
    D -- "No" --> FL["Float64: no i/u suffix"]
    D -- "Yes" --> E{"Any negative values?"}
    E -- "Yes" --> SI["Signed int64: suffix i"]
    E -- "No" --> F{"Engine 2.x/3.x and requires uint64 range?"}
    F -- "Yes" --> UI["Unsigned uint64: suffix u"]
    F -- "No" --> SI
    BO --> V["Validate range, type, escaping, and timestamp"]
    ST --> V
    FL --> V
    SI --> V
    UI --> V
    V --> W["Test write and verify datatype on target engine"]
```

This flowchart is a **decision process**, not an automatic handler for out-of-range integers. When an integer exceeds int64 yet the engine lacks uint64 support, choose an intentional solution rather than casting to int64 (overflow) or float (precision loss).

## 14. Scenario exercises with solutions

### Exercise 1 — Choose the right literals per contract

Source payload:

```json
{
  "device_id": "m-12",
  "state": "alarm",
  "has_power": false,
  "temperature_c": 86.25,
  "failed_cycles": -2,
  "packets_received": "18446744073709551615"
}
```

Assume writing to **InfluxDB 2.x** with measurement `machine_status`, tag `device_id`, and fixed timestamp `1735689600000000000`. `packets_received` is a JSON string to preserve **large integer precision**, yet semantically it is uint64.

**Solution:**

```text
machine_status,device_id=m-12 state="alarm",has_power=false,temperature_c=86.25,failed_cycles=-2i,packets_received=18446744073709551615u 1735689600000000000
```

- `state` is string (double-quoted).
- `has_power` is boolean (unquoted).
- `temperature_c` is float64.
- `failed_cycles` is negative signed int64.
- `packets_received` is uint64 with `u` suffix, right at the maximum bound.

If using **InfluxDB 1.x**, redesign how `packets_received` is stored or cap source values within verified int64; do not assume a line with `u` is 1.x-compatible.

### Exercise 2 — Diagnosing a field type conflict

A producer is writing:

```text
meter,device_id=x01 power_w=1200.0,requests=7i 1735689600000000000
```

After an update, it writes:

```text
meter,device_id=x01 power_w="offline",requests=8 1735689660000000000
```

**Issue:** `power_w` changed from float to string; `requests` changed from signed int64 to float64 because the `i` suffix was dropped. In 1.x/2.x TSM, a conflict can occur within the same shard; in 3.x, a column/schema conflict occurs. There are **two type mismatches**, not just one.

**Solution:** fix the mapping so when offline, `power_w` is omitted and a separate field like `sensor_status="offline"` is used; retain `requests=8i`. Do not write `power_w=0.0` unless power actually measures 0 W.

```text
meter,device_id=x01 sensor_status="offline",requests=8i 1735689600000000000
```

### Exercise 3 — Visually identifying all five types

Given field set:

```text
note="ready",fault=false,pressure_kpa=101.325,retries=3i,total_messages=100u
```

**Answer:** `note` is string; `fault` is boolean; `pressure_kpa` float64; `retries` signed int64; `total_messages` unsigned uint64. The `100u` value should only be used when supported by the version. If `total_messages` should be signed, use `100i` from the start of the schema; do not switch ad-hoc per point.

### Exercise 4 — String containing comma and double quotes

Write message text `Sensor "A", alarm` in measurement `events`, tag `site=hn plant`, and field `retries` = 2 (signed int64).

**Answer:**

```text
events,site=hn\ plant message="Sensor \"A\", alarm",retries=2i 1735689600000000000
```

The space in the **tag** must be escaped; the double quotes inside the **string field** must be escaped; the comma **inside the quoted string** is not a field separator.

### Self-check questions

1. **Do `value=100` and `value=100i` differ?** Yes: float64 and signed int64.
2. **Is `value="false"` a boolean?** No, it is a string.
3. **Can boolean use `TRUE` when writing?** Yes per 2.x/3.x docs; normalize to `true`.
4. **Is `-2u` an unsigned integer?** No, unsigned does not accept negative numbers.
5. **What is the largest uint64?** `18446744073709551615u`.
6. **Why do large integers written as floats introduce errors?** Binary64 does not store all integers above 2^53 exactly.
7. **Can tags be boolean or integer via suffixes?** No; tag values are treated as strings.
8. **Do string fields require single or double quotes?** Double quotes, with internal double quotes escaped.
9. **Can `temperature_c=25.0` and `temperature_c="N/A"` be written to the same schema?** Avoid doing so because of type conflicts; use a separate field to report errors.
10. **Can the same uint64 example be used across InfluxDB 1.x, 2.x, and 3.x?** Do not assume so. 1.x docs specify only signed integers; uint64 is documented as supported in 2.x/3.x.

## 15. Official references for syntax and version differences

- [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): float, signed int64, string, boolean; escape characters and type conflict errors.
- [InfluxDB OSS 1.x — FAQ: signed int64 limits](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
- [InfluxDB OSS 2.x — Line protocol syntax and five field types](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): `i`/`u` suffixes, uint64 limits, boolean values.
- [InfluxDB OSS 2.x — FAQ: writing signed/unsigned integers](https://docs.influxdata.com/influxdb/v2/reference/faq/): numbers without suffixes are parsed as float.
- [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): tables, data types, escaping, and string limits.
- [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/write-data/): ingestion syntax and write API selection.
- [Flux — types.isType()](https://docs.influxdata.com/flux/v0/stdlib/types/istype/): type checking in 2.x queries supporting Flux.

**Core takeaway:** `"text"` is string; `true`/`false` is boolean; `12.5` or unsuffixed `12` is float64; `12i` is signed int64; `12u` is unsigned uint64 **when supported by the engine**. Tag values are always strings, and timestamp is a separate component. Keeping **same field key → same type and semantics** from sensor/Telegraf/SDK to the database ensures calculations, alerts, and time queries behave accurately.
