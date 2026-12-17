# Converting JSON, CSV, or application records to Line Protocol

> **Chapter:** Line Protocol  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Converting structured source data (JSON, CSV, application objects/records) into InfluxDB Line Protocol (LP) to write time-series metrics, sensor readings, and events. Focuses on mapping, type normalization, timestamps, missing-value handling, escaping, and output verification.
>
> **Goal:** Design a conversion contract; transform each record into one or more syntactically valid LP lines; select the right Telegraf parser; control timestamp precision; and verify batches before writing to InfluxDB 1.x, 2.x, or 3.x.

## 1. Conversion flow: From source data to an LP line

JSON, CSV, and application objects are **input formats**. InfluxDB ingests writes in **Line Protocol** (or via client SDKs representing the same point structure). A conversion pipeline typically consists of:

~~~mermaid
flowchart LR
    A["JSON / CSV / App record"] --> B["Parse and validate structure"]
    B --> C["Mapping: measurement, tags, fields, time"]
    C --> D["Normalize types and units"]
    D --> E["Escape and serialize Line Protocol"]
    E --> F["Validate each line / batch"]
    F --> G["HTTP write API / Telegraf output / SDK"]
    G --> H["InfluxDB"]
~~~

One source record does not necessarily correspond one-to-one with one LP line:

- A JSON object representing a single reading → typically yields **one line**.
- A JSON array containing 50 sensors → typically yields **50 lines**, one point per sensor.
- A CSV row containing multiple quantities for one sensor at one instant → typically yields **one line with multiple fields**.
- An application record containing a list of disks → may yield multiple lines in the same measurement or separate measurements, depending on semantics.

**Do not serialize raw JSON as-is and send it straight to the write API.** JSON must be parsed and mapped into measurement/table, tag set, field set, and timestamp before producing LP.

### 1.1. The mapping contract must be clear before writing any converter

Example contract for sensor data:

| Source element | LP target | Rule |
| --- | --- | --- |
| Observation type sensor_reading | Measurement (1.x/2.x) or table (3.x) | Stable name, never taken from arbitrary values |
| sensor_id | Tag device_id | Controlled device identifier |
| site | Tag site | Stable filtering/grouping dimension |
| temperature_c | Float field | Unit °C |
| humidity_pct | Float field | May be omitted if source did not measure it |
| battery_pct | Integer or float field per contract | Never mix types across records |
| alarm | Boolean field | true/false, not a string |
| firmware | String field or controlled tag | Choose based on filtering needs and cardinality |
| observed_at | Timestamp | Observation instant, converted to Unix per declared precision |

This is a critical decision: **do not let the converter guess whether every value becomes a tag or a field**. Tags are always strings; fields carry typed measurements/states. A field may be absent on some devices yet still have a fixed name and type in the contract.

### 1.2. Distinguishing three kinds of time

| Time | Meaning | When to use |
| --- | --- | --- |
| **Event/observed time** | When the sensor measured or the event actually occurred | Preferred for time-series |
| **Received time** | When the gateway/Telegraf received the record | Use when observation time is absent; can be stored separately to measure latency |
| **Ingest time** | When InfluxDB received/wrote the data | Can be auto-assigned by the system if LP omits timestamp |

If a device goes offline for 10 minutes and then backfills, received time no longer represents measurement time. For historical data, preserve observed_at and convert it to a timestamp with matching precision. If LP omits the timestamp, InfluxDB assigns the receiving server's clock time (UTC).

---

## 2. Mapping JSON to Line Protocol

### 2.1. Flat JSON object: One object to one point

Input:

~~~json
{
  "sensor_id": "s01",
  "site": "hcm",
  "observed_at": "2024-01-01T00:00:00Z",
  "temperature_c": 24.5,
  "humidity_pct": 61.2,
  "battery_pct": 93,
  "alarm": false,
  "firmware": "3.2"
}
~~~

Mapping:

- Measurement: sensor_reading.
- Tags: device_id=s01, site=hcm.
- Fields: temperature_c=24.5, humidity_pct=61.2, battery_pct=93i, alarm=false, firmware="3.2".
- Timestamp: observed_at → Unix nanoseconds.

LP output:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,battery_pct=93i,firmware="3.2",humidity_pct=61.2,temperature_c=24.5 1704067200000000000
~~~

This line contains one point with five fields. Tag/field order is normalized so output is easy to compare; do not rely on JSON key order as part of identity.

**Numeric type note:** In LP, unsuffixed 93 is parsed as float; 93i is a signed integer. JSON distinguishes integers and decimals only syntactically, so the converter must enforce a fixed target type, especially when the same field sometimes reads 93 and sometimes 93.5.

### 2.2. JSON with nulls, missing fields, and zero values

Input:

~~~json
{
  "sensor_id": "s01",
  "site": "hcm",
  "observed_at": "2024-01-01T00:01:00Z",
  "temperature_c": 24.8,
  "humidity_pct": null,
  "battery_pct": 0,
  "alarm": false
}
~~~

Correct mapping:

- humidity_pct: null → **do not emit field** humidity_pct.
- battery_pct: 0 → emit battery_pct=0i if contract specifies integer.
- alarm: false → emit alarm=false.
- Tag site or sensor_id is null/empty → omit tag and log a data error if that tag is mandatory.

Output:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,battery_pct=0i,temperature_c=24.8 1704067260000000000
~~~

Never substitute null with 0, false, the string "null", or sentinel -1 unless the business contract explicitly defines its meaning. LP has no NULL field literal. Omitting a field from a point means **no value was recorded for that point**.

If no fields remain after filtering out nulls, the record cannot produce a valid LP point because every point requires at least one field. In that case, drop the record and emit a data-quality metric/log, or emit a genuinely meaningful status field such as read_ok=false if business rules require logging failed reads.

### 2.3. Nested JSON: Flatten, map explicitly, or split points

Input:

~~~json
{
  "device": {
    "id": "s01",
    "site": "hcm",
    "firmware": {"version": "3.2"}
  },
  "reading": {
    "temperature": {"value": 24.5, "unit": "C"},
    "humidity_pct": 61.2
  },
  "observed_at": "2024-01-01T00:00:00Z"
}
~~~

Explicit mapping:

| JSON path | Target |
| --- | --- |
| device.id | Tag device_id |
| device.site | Tag site |
| device.firmware.version | String field firmware_version |
| reading.temperature.value | Float field temperature_c |
| reading.humidity_pct | Float field humidity_pct |
| observed_at | Timestamp |

LP:

~~~text
sensor_reading,device_id=s01,site=hcm firmware_version="3.2",humidity_pct=61.2,temperature_c=24.5 1704067200000000000
~~~

There are three ways to handle nested objects:

1. **Controlled flattening:** device.firmware.version becomes firmware_version. Define renaming rules to prevent collisions, e.g., a.b_c and a_b.c both flattening to a_b_c.
2. **Explicit mapping:** select specific paths and rename them to standard field/tag names; suited when schema stability matters.
3. **Store JSON as one string field:** only when the payload is an opaque audit document not requiring per-attribute filtering or math. Serialize compact JSON and apply proper LP string escaping.

Never automatically turn every JSON key into a field name. If a source generates keys from serial numbers or usernames, the schema balloons and becomes hard to query. Maintain an allowlist of fields or controlled flattening rules.

### 2.4. JSON arrays: One measurement item, one metric

Input:

~~~json
{
  "site": "hcm",
  "observed_at": "2024-01-01T00:00:00Z",
  "sensors": [
    {"id": "s01", "temp_c": 24.5, "humidity_pct": 61.2},
    {"id": "s02", "temp_c": 25.1, "humidity_pct": 59.8}
  ]
}
~~~

Normally, each item in sensors becomes a separate record:

~~~text
sensor_reading,device_id=s01,site=hcm humidity_pct=61.2,temperature_c=24.5 1704067200000000000
sensor_reading,device_id=s02,site=hcm humidity_pct=59.8,temperature_c=25.1 1704067200000000000
~~~

Both lines share the timestamp yet differ in tag device_id, representing two sensors. Do not dump the whole array into one string field if per-sensor analysis is needed.

If an array holds elements belonging to one reading (e.g., three axes X/Y/Z), you can emit three fields accel_x, accel_y, accel_z in **one point**. Base the decision on semantics: one simultaneous observation set vs. multiple independent measured entities.

---

## 3. Mapping CSV to Line Protocol

### 3.1. Wide CSV: One row is one point

Input data:

~~~csv
measurement,time,device_id,site,temp_c,humidity_pct,alarm
sensor_reading,2024-01-01T00:00:00Z,s01,hcm,24.5,61.2,false
sensor_reading,2024-01-01T00:00:10Z,s01,hcm,24.7,,false
sensor_reading,2024-01-01T00:00:00Z,s02,hcm,25.1,59.8,true
~~~

Conventions:

- measurement: measurement name.
- time: RFC3339 timestamp.
- device_id, site: tags.
- temp_c, humidity_pct, alarm: fields.
- Empty humidity_pct cell: omit field on that point, do not coerce to zero.

First line:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,humidity_pct=61.2,temp_c=24.5 1704067200000000000
~~~

Second line:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,temp_c=24.7 1704067210000000000
~~~

Third line:

~~~text
sensor_reading,device_id=s02,site=hcm alarm=true,humidity_pct=59.8,temp_c=25.1 1704067200000000000
~~~

Wide format fits when each row contains quantities from the same measurement cycle sharing a common timestamp.

### 3.2. Long CSV: Decide how to represent metrics

Input:

~~~csv
time,device_id,site,metric,value
2024-01-01T00:00:00Z,s01,hcm,temperature_c,24.5
2024-01-01T00:00:00Z,s01,hcm,humidity_pct,61.2
~~~

There are two conversion options:

**Option A — Pivot to wide before writing.** Combine rows sharing (time, device_id, site) into one record, then write one point with fields temperature_c=24.5, humidity_pct=61.2. This fits when the metric set is fixed and values belong to the same reading.

**Option B — Each metric is a separate point.** Use the metric name as a tag with a bounded value set:

~~~text
sensor_metric,device_id=s01,site=hcm,metric=temperature_c value=24.5 1704067200000000000
sensor_metric,device_id=s01,site=hcm,metric=humidity_pct value=61.2 1704067200000000000
~~~

Option B is convenient for data with a clear metric catalog, though every query must filter/group by the metric tag. Never use unbounded user-supplied metric names as tags; control the vocabulary. If you omit the metric tag and always write field key value, two lines sharing measurement + tags + timestamp collide on identity; the later write can overwrite value in TSM 1.x/2.x or yield non-deterministic results in InfluxDB 3.

### 3.3. Configuring Telegraf to read CSV

Telegraf includes a CSV input parser. Example:

~~~toml
[[inputs.file]]
  files = ["./sensors.csv"]
  data_format = "csv"
  csv_header_row_count = 1
  csv_measurement_column = "measurement"
  csv_tag_columns = ["device_id", "site"]
  csv_timestamp_column = "time"
  csv_timestamp_format = "2006-01-02T15:04:05Z07:00"
  csv_skip_values = [""]

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
~~~

- csv_header_row_count = 1: uses the first row as headers.
- csv_measurement_column: takes measurement name from the measurement column.
- csv_tag_columns: these columns become tags; values are always strings.
- csv_timestamp_column and csv_timestamp_format: uses the data timestamp rather than parser read time.
- csv_skip_values = [""]: skips empty values in fields instead of coercing to 0 or empty string.
- outputs.file with data_format = "influx" lets you inspect generated LP before wiring up an InfluxDB output.

Telegraf infers field types from CSV values unless types are explicitly configured. Check numeric columns that sometimes contain 25, 25.5, or "N/A"; normalize and drop invalid values before writing. Tag/field column names must stay consistent across files.

---

## 4. Mapping application records

Applications usually already hold internal objects rather than JSON/CSV files. Example record:

~~~json
{
  "kind": "temperature_sample",
  "sensor": {"id": "s01", "site": "hcm"},
  "measured_at": "2024-01-01T00:00:00Z",
  "values": {
    "temperature_c": 24.5,
    "humidity_pct": null,
    "battery_pct": 0,
    "alarm": false
  }
}
~~~

Create a dedicated **mapping layer** between business objects and LP:

| Record attribute | Mapping |
| --- | --- |
| kind | Selects measurement from an allowed catalog |
| sensor.id | Tag device_id |
| sensor.site | Tag site |
| values.temperature_c | Float field |
| values.humidity_pct | Omit if null |
| values.battery_pct | Integer field, zero preserved |
| values.alarm | Boolean field |
| measured_at | UTC timestamp, nanoseconds |

Never directly use kind or an arbitrary client-supplied string as a measurement without validation. Measurement names, tag keys, and field keys are **part of the schema**; enforce an allowlist and mapping version.

### 4.1. Minimal Python serializer example

The example below illustrates converting **one normalized record** into one LP line. The code does not send HTTP; it only serializes so payloads can be tested or written to file before ingestion.

~~~python
import json
import math

def escape_token(value, special_chars):
    text = str(value).replace("\\", "\\\\")
    for char in special_chars:
        text = text.replace(char, "\\" + char)
    return text

def escape_string_field(value):
    text = str(value)
    if "\n" in text or "\r" in text:
        raise ValueError("Line protocol string fields cannot contain newlines")
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + text + '"'

def format_field(value):
    if value is None:
        return None
    if isinstance(value, bool):       # bool must be checked before int in Python
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value) + "i"
    if isinstance(value, float):
        if not math.isfinite(value):  # NaN and Infinity are invalid
            raise ValueError("Non-finite float")
        return repr(value)
    if isinstance(value, (dict, list)):
        # Use only if storing payload as an opaque string field is acceptable.
        value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, str):
        return escape_string_field(value)
    raise TypeError("Unsupported field type: " + type(value).__name__)

def to_line_protocol(record):
    measurement = record["measurement"]
    if not measurement or measurement.startswith("_"):
        raise ValueError("Invalid measurement name")
    measurement = escape_token(measurement, ", ")

    tag_parts = []
    for key, value in sorted(record.get("tags", {}).items()):
        if value is None or str(value) == "":
            continue
        if not key or key.startswith("_"):
            raise ValueError("Invalid tag key")
        tag_parts.append(
            escape_token(key, ",= ") + "=" +
            escape_token(str(value), ",= ")
        )

    field_parts = []
    for key, value in sorted(record.get("fields", {}).items()):
        if value is None:
            continue
        if not key or key.startswith("_"):
            raise ValueError("Invalid field key")
        encoded = format_field(value)
        if encoded is not None:
            field_parts.append(escape_token(key, ",= ") + "=" + encoded)

    if not field_parts:
        raise ValueError("A point must contain at least one field")

    head = measurement
    if tag_parts:
        head += "," + ",".join(tag_parts)

    line = head + " " + ",".join(field_parts)
    timestamp_ns = record.get("timestamp_ns")
    if timestamp_ns is not None:
        if isinstance(timestamp_ns, bool) or not isinstance(timestamp_ns, int):
            raise TypeError("timestamp_ns must be an integer")
        line += " " + str(timestamp_ns)
    return line

record = {
    "measurement": "sensor_reading",
    "tags": {"device_id": "s01", "site": "hcm"},
    "fields": {
        "temperature_c": 24.5,
        "humidity_pct": None,
        "battery_pct": 0,
        "alarm": False
    },
    "timestamp_ns": 1704067200000000000
}

print(to_line_protocol(record))
~~~

Output:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,battery_pct=0i,temperature_c=24.5 1704067200000000000
~~~

This is an **illustrative serializer**, not an official InfluxData library. In production, add length limits, application-schema name checks, per-record error handling, unit conversion, and testing against the target version's LP parser. When using an official SDK, prefer the SDK's point/tag/field/timestamp builder API so the library handles serialization.

### 4.2. Converting RFC3339 to Unix nanoseconds

If an application receives observed_at in RFC3339, parse the timezone and normalize to UTC. Python example for timestamps up to microsecond precision:

~~~python
from datetime import datetime, timezone

def rfc3339_to_ns(value):
    # Example: 2024-01-01T07:00:00+07:00
    normalized = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include a timezone or be assigned one explicitly")

    dt = dt.astimezone(timezone.utc)
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    delta = dt - epoch

    return (
        (delta.days * 86400 + delta.seconds) * 1_000_000_000
        + delta.microseconds * 1_000
    )

assert rfc3339_to_ns("2024-01-01T07:00:00+07:00") == 1704067200000000000
~~~

Python's standard datetime retains only microseconds; this example does not preserve the last three nanosecond digits if the source provides 9 fractional digits. When exact nanoseconds are required, keep the source epoch integer or use a nanosecond-capable time parser; **never** convert through float seconds because precision can be lost.

---

## 5. Normalizing data types before serialization

LP supports float, integer, unsigned integer (version-dependent), string, and boolean fields. Conversion must rely on the **field contract**, not on the parser guessing right by accident.

| Source value | LP field | Meaning |
| --- | --- | --- |
| JSON 24.5 | temperature_c=24.5 | Float |
| JSON 93 per integer contract | battery_pct=93i | Signed integer |
| JSON true | alarm=true | Boolean |
| JSON "overheat" | status="overheat" | String field |
| JSON null | Omit field | No value |
| JSON 0 | counter=0i or value=0.0 | Actual zero, choose type per contract |
| JSON NaN/Infinity | Reject or flag error | Cannot serialize into valid LP float |

### 5.1. Booleans must be handled before integers in some languages

In Python, bool is a subclass of int. If code checks isinstance(value, int) before boolean, True can serialize as 1i, corrupting semantics. Always check boolean before integer, as in the serializer example in section 4.

### 5.2. Do not turn every number into a float

A counter request_count=120 likely belongs as integer 120i; a percentage cpu_pct=12.5 is float. If a JSON parser converts all numbers to float by default, choose a type-preserving parser or explicit converter. Types must stay consistent across writes to prevent field type conflicts in TSM 1.x/2.x and schema conflicts in InfluxDB 3 products.

### 5.3. Never use tags to store numbers meant for calculations

Tag values are always strings. If temperature_c becomes a tag, queries cannot apply MEAN or MAX as on numeric fields. Conversely, device_id is typically a tag for filtering and grouping. Conversion rules should be declared clearly in the mapping.

### 5.4. Normalize units before generating LP

Two sources send temperature=77, yet one uses °F and the other uses °C. Both are valid numbers, yet mixing them into one temperature field skews statistics. Convert to a standard unit or use distinct field names:

~~~text
sensor_reading,device_id=s01 temperature_c=25.0 1704067200000000000
sensor_reading,device_id=s02 temperature_c=25.0 1704067200000000000
~~~

Never rename fields or change units arbitrarily after history has been written; converters must be aware of source and schema version.

---

## 6. Escaping: Mandatory when values contain special characters

LP is a text format where commas, spaces, and `=` act as delimiters. Without escaping, the parser can misread measurement/tag/field boundaries.

| Component | Characters to escape with backslash |
| --- | --- |
| Measurement | Comma, space |
| Tag key | Comma, equals, space |
| Tag value | Comma, equals, space |
| Field key | Comma, equals, space |
| String field value | Double quote and backslash |
| Timestamp | Never quote; Unix integer per precision |

Source example:

~~~json
{
  "measurement": "room sensor",
  "tags": {"site": "floor 1, east", "device_id": "s=01"},
  "fields": {"status_text": "door says \"open\""}
}
~~~

LP:

~~~text
room\ sensor,device_id=s\=01,site=floor\ 1\,\ east status_text="door says \"open\""
~~~

**Never wrap measurement/tag/key in quotes instead of escaping.** In LP, quotes around names can become part of the name itself. Only string field values use double quotes per field syntax.

### 6.1. Newlines and multi-line text data

One LP line represents one point. Newlines separate points; never put literal newlines inside tag values or field values. If an application has multi-line log content:

- Normalize to a single line if replacing newlines with spaces preserves meaning.
- Encode content as a JSON string/Base64 if an opaque payload truly must be stored.
- Better yet, store log text in a log/object store and write only analytical metrics/event metadata to InfluxDB.

Never serialize a multi-line stack trace directly into an LP field expecting the parser to treat it as one point.

### 6.2. Unicode

LP can contain Unicode in names/values provided delimiters are handled properly. Standardize UTF-8 encoding and Unicode normalization (e.g., NFC) across sources so visually identical strings do not have differing byte sequences. Never derive tag/field names arbitrarily from user input.

### 6.3. Checking space count

One LP line:

~~~text
sensor,device_id=s01 temperature_c=24.5 1704067200000000000
~~~

- First space separates measurement/tag set from field set.
- Second space separates field set from timestamp.
- Fields within a point are separated by commas, not spaces.
- Tags on a measurement are separated by commas, not spaces.

Even one misplaced space can make the parser treat a field as a timestamp and return a bad timestamp error.

---

## 7. Choosing the right Telegraf parser

Telegraf structures its pipeline as **input parser → Telegraf metric → output serializer**. Parsers turn JSON/CSV into internal metrics; the InfluxDB output serializes metrics into LP.

### 7.1. Choosing a JSON parser

| Parser | Best for | Notable behavior |
| --- | --- | --- |
| json | Flat JSON, simple schemas | Numbers become float; strings/booleans are dropped unless declared in tag_keys or json_string_fields; nested objects are flattened |
| json_v2 | Configurations selecting paths via GJSON | Select individual fields/tags, type each field; supports optional |
| xpath_json | Nested JSON and arrays, new configurations | XPath 1.0, selects array elements, controls tags/fields/timestamps and types |

Current Telegraf documentation recommends **xpath_json for new configurations**, especially when handling arrays; json still fits flat data needing no granular type control.

Flat JSON example with the json parser:

~~~toml
[[inputs.file]]
  files = ["./sensor.json"]
  data_format = "json"
  json_name_key = "measurement"
  tag_keys = ["sensor_id", "site"]
  json_string_fields = ["firmware", "status"]
  json_time_key = "observed_at"
  json_time_format = "2006-01-02T15:04:05Z07:00"

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
~~~

In the json parser, numeric fields default to float; strings/booleans are retained only when explicitly configured. If exact integers are needed for counters or per-field typing is required, switch to json_v2/xpath_json or normalize upstream of the parser.

Example json_v2 with explicit field types:

~~~toml
[[inputs.file]]
  files = ["./sensor.json"]
  data_format = "json_v2"

  [[inputs.file.json_v2]]
    measurement_name = "sensor_reading"

    [[inputs.file.json_v2.tag]]
      path = "sensor_id"
      rename = "device_id"

    [[inputs.file.json_v2.tag]]
      path = "site"

    [[inputs.file.json_v2.field]]
      path = "temperature_c"
      type = "float"

    [[inputs.file.json_v2.field]]
      path = "battery_pct"
      type = "int"
      optional = true
~~~

optional = true lets a path be absent in some JSON payloads without failing the parser. Use it only when a field is genuinely optional; if a required field disappears unexpectedly, letting the parser error helps catch schema drift early.

### 7.2. Choosing the CSV parser

The CSV parser suits data with stable headers. Explicitly specify:

- Header row and column names.
- Measurement column if the file contains multiple metric types.
- Tag columns; do not automatically treat every string column as a tag.
- Timestamp column and format/timezone.
- Whether empty values should be skipped or fail.
- Column types and how malformed rows are handled.

The CSV configuration from section 3.3 can be tested with telegraf --config telegraf.conf --test. Test mode lets you inspect metrics/LP generated by the parser; to verify database writes, run the real output and read data back.

### 7.3. Serializing to LP for inspection before writing

Use outputs.file with data_format = "influx" to inspect the exact payload. This step helps catch:

- Tags accidentally placed in fields.
- Booleans or integers getting their types altered.
- Timestamps with the wrong precision.
- String fields missing quotes or badly escaped.
- One source line generating more metrics than expected.

Once output looks right, replace outputs.file with the target version's InfluxDB output or run a parallel output in a staging environment.

---

## 8. Timestamps and precision during conversion

LP timestamps are Unix time; the unit is not encoded in the number itself but determined by **the write API's precision**.

| Source | Example | Precision |
| --- | ---: | --- |
| Unix seconds | 1704067200 | s |
| Unix milliseconds | 1704067200000 | ms |
| Unix microseconds | 1704067200000000 | us |
| Unix nanoseconds | 1704067200000000000 | ns |
| RFC3339 | 2024-01-01T07:00:00+07:00 | Parse timezone then convert to Unix |

That same 1704067200 interpreted as nanoseconds lands near 1970 instead of 2024. Therefore **do not just generate the timestamp integer; specify precision explicitly in the request**.

### 8.1. Precision by write API

| Product / endpoint | Seconds precision | Default if precision omitted |
| --- | --- | --- |
| InfluxDB 1.x POST /write | precision=s | Nanoseconds |
| InfluxDB 2.x POST /api/v2/write | precision=s | Nanoseconds |
| InfluxDB 3 Core native POST /api/v3/write_lp | precision=second | auto (inferred from magnitude) |
| InfluxDB 3 Core v1/v2 compatibility | Use compatibility endpoint's precision symbol | Nanoseconds |

In native v3 API, auto can infer units from timestamp magnitude. This is a convenience and should not replace an explicit timestamp contract between systems. For auditable pipelines, always send explicit precision. On native v3 API, precision names are second, millisecond, microsecond, nanosecond; v1/v2 APIs use symbols like s, ms, us, ns.

### 8.2. Timestamps without a timezone

The string 2024-01-01 07:00:00 lacks enough information to tell whether it is UTC or local time. The converter must define the source timezone, e.g., Asia/Ho_Chi_Minh, and convert to UTC. Never rely on the Telegraf host's local timezone as an implicit default for data coming from multiple countries.

### 8.3. Choosing sufficient precision

Use the coarsest precision that still preserves required ordering/resolution. If a sensor measures only once every 10 seconds, nanoseconds rarely add information; milliseconds or seconds may suffice. Yet if multiple events within the same second must be distinguished, never truncate timestamps down to seconds.

Never use floats to convert Unix nanoseconds because large integers can lose precision. Keep timestamps as integers end to end.

---

## 9. Writing LP batches to the version-specific API

Once the converter produces multiple lines, join them with newlines into a request body. Each valid line is one point. Never include CSV headers, JSON braces, or CSV commas in an LP payload.

Example batch.lp file:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,temperature_c=24.5 1704067200000000000
sensor_reading,device_id=s02,site=hcm alarm=true,temperature_c=25.1 1704067200000000000
~~~

### 9.1. InfluxDB 1.x

~~~bash
curl --request POST \
  'http://localhost:8086/write?db=factory&rp=raw_30d&precision=ns' \
  --header 'Content-Type: text/plain' \
  --data-binary @batch.lp
~~~

- db: target database.
- rp: retention policy (can be omitted to use default).
- precision=ns: timestamps in the payload are nanoseconds.
- A successful v1 write API call usually returns HTTP 204 No Content.

### 9.2. InfluxDB 2.x OSS / Cloud TSM

~~~bash
curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns' \
  --header 'Authorization: Token YOUR_WRITE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary @batch.lp
~~~

Replace the host with the Cloud URL when using a managed service. The token needs write permission on the bucket; keep tokens in a secret manager/environment variable, never committed in config files.

### 9.3. InfluxDB 3 Core native API

~~~bash
curl --request POST \
  'http://localhost:8181/api/v3/write_lp?db=factory&precision=nanosecond&accept_partial=false' \
  --header 'Authorization: Bearer YOUR_DATABASE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary @batch.lp
~~~

Native v3 uses db and can auto-detect precision if left as auto; this example explicitly sets nanosecond. accept_partial=false requires **rejecting the entire batch if any line fails**. By default native v3 can accept valid lines and return partial-write errors for rejected lines; therefore inspect not only the HTTP status code but also the response body to identify failing lines.

**Simply swapping the host in the Core example is not enough for all InfluxDB 3 products.** Cloud Serverless, Dedicated, and Clustered have different API compatibility; choose the write endpoint and authentication matching your exact product.

---

## 10. Output quality checks before sending

A solid converter catches errors **before batches reach InfluxDB**. Use this checklist per record and per batch:

| Check | Pass criterion | Failure prevented |
| --- | --- | --- |
| Measurement/table | Valid name, in allowlist | Dynamic keys spawning unbounded measurements |
| Tag keys | Stable names, string values, non-empty | Null/empty tags, uncontrolled tag cardinality |
| Field set | At least one field after filtering nulls | Empty points |
| Field types | Consistent types per data contract | Mixing integer/float/string |
| String escaping | Valid quotes/backslashes, no newlines | LP parse errors or broken lines |
| Numeric values | No NaN/Infinity, valid range/unit | Rejected fields or skewed statistics |
| Timestamp | Clear source, timezone, and precision | Data landing in 1970 or far future |
| Duplicate input | Clear deduplication rules | Retries creating unwanted duplicate writes |
| Batch | Bounded lines/bytes and partial-write handling | Silent data loss on unexamined errors |

### 10.1. Examples of conversion mistakes

| Bad data/LP | Issue | Fix |
| --- | --- | --- |
| sensor,site=hcm temp=24.5, alarm=true | Space after comma breaks syntax | temp=24.5,alarm=true |
| sensor device_id=s01 temperature_c=24.5 | device_id becomes a field instead of a tag | sensor,device_id=s01 temperature_c=24.5 |
| sensor,site= temp=24.5 | Empty tag value | Omit tag or reject record |
| sensor temp_c="24.5" | Number written as string | temp_c=24.5 |
| sensor alarm="false" | Boolean written as string | alarm=false |
| sensor count=10 | Defaults to float | count=10i if contract specifies integer |
| sensor temp=NaN | Non-finite value | Drop and log error |
| sensor text="line 1 + newline + line 2" | Newline breaks point boundary | Normalize or encode payload |
| sensor temp=24.5 "1704067200" | Quoted timestamp | sensor temp=24.5 1704067200 with right precision |

### 10.2. Duplicate records and retries are version-dependent

If a converter resends the same measurement/table, tag set, and timestamp:

- **InfluxDB 1.x/2.x TSM:** duplicate points merge field sets; colliding field keys take the newer write's value.
- **InfluxDB 3 Core:** there is no guarantee the last write wins on colliding fields; two duplicate writes can produce non-deterministic results.

Therefore, converters should never rely on duplicate writes to update latest state. If two events must be stored separately, give them distinct timestamps or an appropriate append-only model. For retries, keep original data intact and track batch/record IDs at the application layer.

### 10.3. Batches and partial writes

- Size batches within sensible byte/line limits rather than stuffing unbounded files into a single request.
- Maintain a mapping from LP line back to source record (e.g., batch ID and record index) for error investigation.
- With native v3, consider accept_partial=false if business rules require all-or-nothing batch acceptance; if partial writes are allowed, parse the response and retry **only failed lines**.
- Never blindly retry an entire batch when part of it already succeeded, especially if the product's duplicate semantics do not guarantee last-write-wins.

---

## 11. Capstone exercise: From JSON and CSV to one unified schema

The goal is for two different sources to produce the exact same measurement/tag/field/time contract.

### 11.1. JSON source

~~~json
{
  "sensor_id": "s01",
  "site": "hcm",
  "observed_at": "2024-01-01T00:00:00Z",
  "temp_c": 24.5,
  "humidity_pct": 61.2,
  "battery_pct": 93,
  "alarm": false
}
~~~

### 11.2. CSV source

~~~csv
measurement,time,device_id,site,temp_c,humidity_pct,battery_pct,alarm
sensor_reading,2024-01-01T00:00:00Z,s01,hcm,24.5,61.2,93,false
~~~

### 11.3. Shared contract

| Target | Value |
| --- | --- |
| Measurement | sensor_reading |
| Tags | device_id=s01, site=hcm |
| Fields | temp_c=24.5, humidity_pct=61.2, battery_pct=93i, alarm=false |
| Timestamp | 1704067200000000000 ns |

Both JSON and CSV must emit the exact same LP line (key order may be normalized differently):

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,battery_pct=93i,humidity_pct=61.2,temp_c=24.5 1704067200000000000
~~~

**Verification criteria:**

1. The same reading from both sources yields the same measurement, tag set, field names/types, and timestamp.
2. When a source lacks humidity_pct, only that field is omitted; never write zero automatically.
3. battery_pct always uses the chosen integer type; neither source emits float arbitrarily.
4. Timestamps have matching timezone and precision.
5. When a record is invalid, the converter logs the source record and reason; never silently mutate values just to get the request accepted.

---

## 12. Workflow for operationalizing a converter

1. **Sample source data:** gather JSON/CSV/app records across devices and firmwares, including missing/null/mistyped cases.
2. **Write the mapping contract:** measurement, tag keys, field keys, types, units, timestamps, and missing-value policy.
3. **Create test fixtures:** for each source type include normal records, missing fields, Unicode, spaces/commas, negative numbers, zeros, booleans, and shifted-timezone timestamps.
4. **Serialize to LP:** save sample output, inspect via parser/Telegraf test, verify every line.
5. **Test the target API:** pick endpoint/precision for InfluxDB 1.x, 2.x, or 3.x; verify tokens and database/bucket.
6. **Verify end-to-end:** write a small batch, read back over the time range, verify tags/fields/types/timestamps.
7. **Roll out in phases:** scale up sources while watching parse errors, write errors, partial writes, timestamp drift, and point counts.
8. **Version mappings:** when renaming fields/units or changing JSON flattening, create a contract version and controlled migration; never silently change an existing field's meaning.

### 12.1. When to use Telegraf vs. an in-app converter?

| Scenario | Suitable choice |
| --- | --- |
| JSON/CSV files or input plugins already supported by Telegraf | Telegraf parser |
| MQTT/HTTP payloads with stable schemas needing centralized metric collection | Telegraf with an appropriate JSON parser |
| Business logic requiring record joins, unit lookups, or device registry validation | In-app/service converter |
| Complex nested/array payloads needing multi-node selection | xpath_json or dedicated parser |
| Application already uses an InfluxDB SDK | SDK point builder, let the SDK serialize |
| Need to preserve large raw payloads for investigation | Store payloads in log/object storage; send analytical metrics to InfluxDB |

You do not always need a custom serializer if Telegraf or an SDK already fits. Writing custom LP is useful when integrating custom batching, enforcing schema controls, or normalizing multi-source data in an intermediary service.

---

## 13. Quick checklist for every Line Protocol line

- [ ] One measurement/table matching the data type.
- [ ] Tags contain only controlled identifying/filtering dimensions; tag values are non-empty strings.
- [ ] Fields hold measured/state values; at least one field is present.
- [ ] JSON null / CSV empty cells are handled per contract, never confused with zero/false.
- [ ] Integers have the i suffix; floats have no suffix; booleans are unquoted; strings are quoted.
- [ ] Measurement/tag/field names and string values are escaped per position.
- [ ] No real newlines inside a single point.
- [ ] Timestamps use event time, explicit timezone, and API-matched precision.
- [ ] Dynamic keys/IDs are never turned into arbitrary measurements/fields/tags.
- [ ] Batches enforce size limits and track per-record errors and partial writes.
- [ ] LP output verified before shipping to production.

**Remember:** converting JSON, CSV, or application records to LP is a process of **semantic normalization**, not just swapping braces for commas. A sound mapping preserves measurement source, types, units, missing values, and observation instants. Only when multiple systems emit a consistent schema can InfluxDB store and analyze metrics, sensors, and events reliably.

## Official references

1. [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — LP syntax, field types, escaping, and timestamps.
2. [InfluxDB 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — data types, special characters, duplicate points.
3. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — tables, tags/fields, duplicate writes, and differences from TSM.
4. [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — v3 endpoint, precision, partial writes, and compatibility APIs.
5. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/) — batching and write-path optimization.
6. [Telegraf — Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/) — parser selection, tag/field mappings, and timestamps.
7. [Telegraf — JSON input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json/) — flat JSON, tag_keys, json_string_fields, time key.
8. [Telegraf — JSON v2 input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/) — GJSON paths, field types, and optional paths.
9. [Telegraf — XPath JSON input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/xpath_json/) — nested JSON, arrays, and type control.
10. [Telegraf — CSV input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/csv/) — headers, tag columns, measurement column, timestamps, and skip values.
11. [Telegraf — Data formats](https://docs.influxdata.com/telegraf/v1/data_formats/) — input parsers and output serializers.
12. [Telegraf — Parse incoming data examples](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/) — examples converting JSON/CSV into metrics and LP.
