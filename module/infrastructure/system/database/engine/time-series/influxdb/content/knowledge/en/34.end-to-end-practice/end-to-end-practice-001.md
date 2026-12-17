# Building a Sensor Pipeline: Simulated Devices, Schema, and Line Protocol

## 1. Lab Objectives and Architecture

This lab builds a complete sensor data pipeline: creating simulated devices, defining a schema, generating Line Protocol, sending a batch to InfluxDB, reading the data back, and optionally configuring Telegraf for periodic collection. The same payload is used to compare the write endpoints of InfluxDB 1.x, 2.x, and 3.x.

```mermaid
flowchart LR
    A["Simulated sensor devices"] --> B["Schema: tag + field + timestamp"]
    B --> C["Line Protocol"]
    C --> D["Batch sensor.lp"]
    D --> E["HTTP write API"]
    E --> F["InfluxDB"]
    F --> G["Verification query"]
    C -. "periodic stdout" .-> H["Telegraf inputs.exec"]
    H --> I["Telegraf output"]
    I --> F
```

After completing this lab, learners can:

- Choose appropriate tags, fields, and timestamps for a sensor.
- Generate simulated data with explicit data types and timestamps.
- Read, validate, and produce syntactically valid Line Protocol.
- Write the same batch through the API corresponding to each InfluxDB generation.
- Verify data using InfluxQL, Flux, or SQL.
- Use Telegraf to run the simulator periodically and convert its output into metrics.

In this lab, use a single measurement/table named `sensor_reading`. Direct HTTP writes are the primary path; Telegraf is an alternative option for automating collection. Do not run both paths simultaneously on the same timestamp/tag set unless duplicate handling is explicitly addressed.

## 2. Preparing the Environment and Write Target

### 2.1. Choose the Right Generation Before Configuring

| Generation | Data Container | Line Protocol Write API | Common Authentication Mechanism |
|---|---|---|---|
| InfluxDB OSS 1.x | Database + retention policy | `POST /write?db=...` | Basic auth if authentication is enabled |
| InfluxDB OSS/Cloud 2.x | Organization + bucket | `POST /api/v2/write?org=...&bucket=...` | Token in `Authorization: Token ...` header |
| InfluxDB 3 Core/Enterprise | Database | `POST /api/v3/write_lp?db=...` | Bearer database token |

The examples below assume the server is running locally. Replace host, port, TLS, database/bucket name, organization, and token with the values from your lab environment. Never hardcode real tokens directly in the simulator script or commit them to Git.

### 2.2. Create the Storage Destination

Choose only the branch corresponding to the running server.

**InfluxDB 1.x**

```sql
CREATE DATABASE telemetry;

CREATE RETENTION POLICY "raw_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
DEFAULT;
```

If the database and retention policy already exist, check them with `SHOW DATABASES` and `SHOW RETENTION POLICIES ON "telemetry"` instead of recreating them.

**InfluxDB 2.x**

```bash
influx bucket create \
  --name telemetry \
  --org operations \
  --retention 30d

influx org list
influx bucket list --org operations
```

**InfluxDB 3 Core/Enterprise**

```bash
influxdb3 create database \
  --retention-period 30d \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  telemetry
```

InfluxDB 3 Core sets retention at the database level; Enterprise can add table retention. In this lab, keep the configuration simple at the database level. Ensure the database token has write permissions to `telemetry`.

## 3. Designing the Sensor Schema

### 3.1. Data Model

A device sends one sample every 10 seconds. Each point consists of:

| Component | Name | Example | Reason |
|---|---|---|---|
| Measurement/table | `sensor_reading` | `sensor_reading` | Groups samples with the same structure |
| Tag | `device_id` | `TH-014` | Identifies the device, commonly used for filtering |
| Tag | `sensor_model` | `thermo-v2` | Groups by model, relatively stable value set |
| Tag | `site` | `plant-a` | Analyzes by installation location |
| Field float | `temperature_c` | `23.45` | Temperature in Celsius |
| Field float | `humidity_pct` | `61.2` | Relative humidity in percent |
| Field integer | `battery_mv` | `3610i` | Battery voltage, millivolts |
| Field boolean | `alarm` | `false` | Alarm state |
| Field string | `status` | `"ok"` | Readable device status |
| Field integer | `sequence` | `1042i` | Sample sequence number on the device |
| Timestamp | Unix epoch ns | `1760000000123456789` | Time when the device sampled the reading |

Tags are metadata for identification, filtering, and grouping; fields are measured values or varying attributes. Do not put `sequence`, per-send UUIDs, request IDs, or measured values into tags just to "complete a key." On TSM, high tag cardinality can cause excessive index memory usage; in InfluxDB 3, the tag set is part of the primary key, so the number of tags should be kept reasonable.

### 3.2. Schema Conventions to Keep Consistent

- Measurement/table names and keys are case-sensitive; pick one naming style and stay consistent.
- `device_id`, `sensor_model`, and `site` are tags; the measurements are fields.
- `battery_mv` and `sequence` are integers, so they must have the `i` suffix in Line Protocol.
- `alarm` is a boolean, not enclosed in quotes.
- `status` is a string, so it is enclosed in double quotes.
- Timestamp represents the observation time (event time), not the server receive time.
- Every point must have at least one field. Empty tag values should be omitted from the tag set rather than written as `key=`.

If a device can emit two independent samples with the same `device_id`, the same tag set, and the same timestamp, decide how to distinguish them before writing. In InfluxDB 1.x/2.x, point identity is measurement + tag set + timestamp; in InfluxDB 3, table + tag set + timestamp is the row's primary key. The `sequence` field does not change identity. In the lab, the simulator generates a distinct timestamp for each sample from each device.

## 4. Understanding Line Protocol Syntax

Line Protocol is a line-oriented text format:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [<timestamp>]
```

Complete example:

```text
sensor_reading,device_id=TH-014,sensor_model=thermo-v2,site=plant-a temperature_c=23.45,humidity_pct=61.2,battery_mv=3610i,alarm=false,sequence=1042i,status="ok" 1760000000123456789
```

A line has three sections, separated by two unescaped spaces:

1. Measurement and tag set.
2. Field set.
3. Timestamp (optional).

Do not insert arbitrary spaces inside the tag set or field set. Each line is one point; multiple lines are separated by a newline `\n`. If no timestamp is sent, the server assigns the receive time according to the server clock, losing the device's event time. For sensor data, always send an explicit timestamp.

### 4.1. Data Type Rules

| Value | Line Protocol | Written Type |
|---|---|---|
| Floating point | `temperature_c=23.45` | 64-bit Float |
| Signed integer | `battery_mv=3610i` | 64-bit Integer |
| Unsigned integer | `counter=3610u` | 64-bit Unsigned integer on supported versions |
| Boolean | `alarm=false` | Boolean |
| String | `status="ok"` | String |
| Timestamp | `1760000000123456789` | Unix nanoseconds if the API is set to `ns` precision |

Numbers without a suffix are typically interpreted as floats. `3610` and `3610i` do not have the same type. Similarly, `alarm=false` is a boolean whereas `alarm="false"` is a string. Do not arbitrarily change a field's type across batches; InfluxDB 1.x/2.x TSM can report a field type conflict within the same shard, and InfluxDB 3's columnar schema requires consistent types.

### 4.2. Escaping Special Characters

In measurement/table names, escape commas and spaces. In tag keys, tag values, and field keys, escape commas, equals signs, and spaces. In string field values, escape double quotes and backslashes. Line Protocol does not support newlines inside tag or field values.

Example tag value containing a comma:

```text
sensor_reading,device_id=TH-014,site=plant\,north temperature_c=23.45 1760000000123456789
```

Example string field containing quotes:

```text
sensor_event,device_id=TH-014 message="sensor reported \"high temperature\"" 1760000000123456789
```

Avoid passing unescaped free-form data into Line Protocol. Normalize and escape each component before assembling the line; never use direct string concatenation with untrusted payloads.

### 4.3. Timestamps and Precision

A timestamp in Line Protocol is a Unix time integer. The v1/v2 APIs interpret timestamps as nanoseconds by default if no precision is specified; the v3 API supports `auto`, but in this lab we still specify precision explicitly to avoid guesswork.

| Timestamp Unit in File | Example Value | API Precision |
|---|---:|---|
| Seconds | `1760000000` | v1/v2: `s`; v3: `second` |
| Milliseconds | `1760000000000` | v1/v2: `ms`; v3: `millisecond` |
| Microseconds | `1760000000000000` | v1: `u` or `µ`; v2: `us`; v3: `microsecond` |
| Nanoseconds | `1760000000000000000` | v1/v2: `ns`; v3: `nanosecond` |

Do not declare `precision=ns` for timestamps in seconds. Wrong precision puts data points at timestamps off by thousands or millions of times. Synchronize device and server clocks using NTP; if a device has clock skew, record the offset instead of silently altering event time.

## 5. Creating the Simulated Sensor Device

The script below uses only the Python standard library. It creates three devices across two sites, with each device emitting six samples spaced 10 seconds apart. Data is generated over a window ending near the script's execution time so queries like `range(start: -1h)` or `time >= now() - INTERVAL '1 hour'` can read it.

Save the contents as `sensor_simulator.py`:

```python
import argparse
import math
import sys
import time


DEVICES = [
    ("TH-014", "plant-a", "thermo-v2"),
    ("TH-015", "plant-a", "thermo-v2"),
    ("TH-021", "plant-b", "thermo-v3"),
]


def escape_tag(value):
    """Escape backslash, comma, equals sign and space in tag components."""
    value = str(value)
    return (
        value.replace("\\", "\\\\")
        .replace(",", "\\,")
        .replace("=", "\\=")
        .replace(" ", "\\ ")
    )


def quote_string(value):
    """Encode a Line Protocol string field; newline is not allowed."""
    value = str(value).replace("\r", " ").replace("\n", " ")
    value = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + value + '"'


def make_line(device, sample_index, device_index, timestamp_ns):
    device_id, site, model = device
    tags = {
        "device_id": device_id,
        "sensor_model": model,
        "site": site,
    }
    tag_set = ",".join(
        f"{escape_tag(key)}={escape_tag(value)}"
        for key, value in sorted(tags.items())
    )

    temperature = 22.0 + device_index * 0.7 + 0.5 * math.sin(sample_index / 2)
    humidity = 55.0 + 3.0 * math.cos(sample_index / 3 + device_index)
    battery_mv = 3700 - sample_index * 2 - device_index * 7
    alarm = temperature >= 23.5
    status = "alarm" if alarm else "ok"
    sequence = device_index * 1000 + sample_index + 1

    fields = (
        f"temperature_c={temperature:.2f},"
        f"humidity_pct={humidity:.2f},"
        f"battery_mv={battery_mv}i,"
        f"alarm={str(alarm).lower()},"
        f"sequence={sequence}i,"
        f"status={quote_string(status)}"
    )
    return f"sensor_reading,{tag_set} {fields} {timestamp_ns}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=6)
    parser.add_argument("--interval-seconds", type=int, default=10)
    parser.add_argument("--output", default="-", help="Output file, or - for stdout")
    args = parser.parse_args()

    if args.samples < 1 or args.interval_seconds < 1:
        parser.error("--samples and --interval-seconds must be positive")

    interval_ns = args.interval_seconds * 1_000_000_000
    first_timestamp_ns = time.time_ns() - (args.samples - 1) * interval_ns
    lines = []

    for sample_index in range(args.samples):
        timestamp_ns = first_timestamp_ns + sample_index * interval_ns
        for device_index, device in enumerate(DEVICES):
            lines.append(
                make_line(device, sample_index, device_index, timestamp_ns)
            )

    payload = "\n".join(lines) + "\n"
    if args.output == "-":
        sys.stdout.write(payload)
    else:
        with open(args.output, "w", encoding="utf-8", newline="\n") as output_file:
            output_file.write(payload)


if __name__ == "__main__":
    main()
```

Run the simulator and save the Line Protocol batch:

```bash
python sensor_simulator.py --samples 6 --interval-seconds 10 --output sensor.lp
```

The `sensor.lp` file has 18 lines (3 devices × 6 samples). Inspect the first few lines:

```bash
head -n 5 sensor.lp
```

In PowerShell you can use `Get-Content -TotalCount 5 sensor.lp`. Verify:

- Every line starts with `sensor_reading`.
- Tags are sorted by key: `device_id`, `sensor_model`, `site`.
- `battery_mv` and `sequence` have the `i` suffix.
- `alarm` is an unquoted boolean.
- `status` is a double-quoted string.
- Timestamp is an unquoted integer in nanoseconds.

## 6. Sending the Line Protocol Batch to InfluxDB

Choose only one endpoint. The multi-line commands below use Bash/Git Bash syntax. On Windows PowerShell, call `curl.exe` to avoid the PowerShell 5.1 `curl` alias and write the command on a single line or replace the `\\` line continuation with a PowerShell backtick.

### 6.1. InfluxDB 1.x

The v1-compatible endpoint is `/write`. `db` is required; `rp` can specify the retention policy. If authentication is enabled, use Basic authentication:

```bash
curl --fail --request POST \
  "http://localhost:8086/write?db=telemetry&rp=raw_30d&precision=ns" \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @sensor.lp
```

If authentication is not enabled, omit the `--user` option. Confirm that the `raw_30d` RP exists; if not using a separate RP, omit `rp=raw_30d` and let the server use the default RP.

### 6.2. InfluxDB 2.x

The `/api/v2/write` endpoint requires organization, bucket, and precision. The token must have write permission to the target bucket:

```bash
curl --fail --request POST \
  "http://localhost:8086/api/v2/write?org=operations&bucket=telemetry&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @sensor.lp
```

If the organization or bucket is wrong, the request may be rejected or written to a different destination if configuration changed. Verify with a query on the exact organization and bucket.

### 6.3. InfluxDB 3 Core/Enterprise

The v3-native endpoint is `/api/v3/write_lp`. Use full precision names; set `accept_partial=false` in the lab so requests are not treated as partially successful:

```bash
curl --fail --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @sensor.lp
```

If `precision=auto` is used, Core infers the unit from timestamp magnitude. This mechanism is convenient for heterogeneous data, but can guess wrong when timestamps sit near thresholds; the lab chooses explicit `nanosecond` for easier verification. The v3 API also supports `second`, `millisecond`, and `microsecond`.

### 6.4. Interpreting HTTP Results

Do not just observe an empty `curl` response body and conclude the write succeeded. Check the exit code and HTTP status:

- HTTP 2xx: request accepted; still run a verification query for point count.
- HTTP 400/422: usually Line Protocol syntax, data type, or an invalid point in the batch.
- HTTP 401/403: invalid token, username/password, or insufficient access permissions.
- HTTP 404: wrong endpoint, database, bucket, or version route.
- HTTP 5xx: check server logs, WAL/storage, and service health before retrying.

When retrying, reuse the same payload and timestamp only when you understand duplicate semantics. With TSM 1.x/2.x, points with the same measurement + tag set + timestamp merge their field sets; colliding field keys are overwritten by the newer value. With InfluxDB 3, do not rely on duplicate writes to control which value wins when fields conflict. The simulator generates fresh timestamps on every run to avoid accidentally testing with duplicates.

## 7. Verifying Written Data

### 7.1. InfluxDB 1.x with InfluxQL

```sql
USE telemetry;

SELECT
  temperature_c,
  humidity_pct,
  battery_mv,
  alarm,
  status
FROM sensor_reading
WHERE time > now() - 30m
  AND device_id = 'TH-014'
ORDER BY time DESC
LIMIT 20;
```

If the query returns no rows, check the database/RP, time range, and `device_id` tag. You can use `SHOW MEASUREMENTS` and `SHOW TAG KEYS FROM sensor_reading` to inspect the schema that appeared.

### 7.2. InfluxDB 2.x with Flux

```flux
from(bucket: "telemetry")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "sensor_reading" and
    r.device_id == "TH-014"
  )
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: 20)
```

To see which devices emitted data:

```flux
from(bucket: "telemetry")
  |> range(start: -30m)
  |> filter(fn: (r) => r._measurement == "sensor_reading")
  |> keep(columns: ["_time", "device_id", "site", "_field", "_value"])
  |> group(columns: ["device_id", "site"])
  |> last()
```

### 7.3. InfluxDB 3 with SQL

```sql
SELECT
  time,
  device_id,
  site,
  temperature_c,
  humidity_pct,
  battery_mv,
  alarm,
  status
FROM sensor_reading
WHERE time >= now() - INTERVAL '30 minutes'
  AND device_id = 'TH-014'
ORDER BY time DESC
LIMIT 20;
```

In InfluxDB 3 SQL, a table corresponds to a measurement in previous generations. Verify the time column name and data types via the actual schema if the database was created with an explicit schema or has data from another source.

### 7.4. Reconciling Counts and Scope

The simulator generates 18 points by default. If sent once into an empty bucket/database, verify:

- All three `device_id` values exist: `TH-014`, `TH-015`, `TH-021`.
- Both `site` values exist: `plant-a`, `plant-b`.
- Each device has six distinct timestamps.
- `temperature_c`, `humidity_pct`, `battery_mv`, `alarm`, `sequence`, and `status` have the right types.
- Min/max timestamps fall within the simulator's execution window.

Do not rely on a query returning a single row to conclude the entire batch is valid. Check devices, time range, fields, and data types.

## 8. Integrating Telegraf for Periodic Collection

Telegraf `inputs.exec` runs a command at a configured interval and parses stdout using the chosen data format. Because the simulator already prints Line Protocol to stdout, the plugin can ingest it directly without JSON conversion.

Example configuration for Telegraf v1 writing to InfluxDB 2.x:

```toml
[agent]
  interval = "30s"
  round_interval = false

[[inputs.exec]]
  commands = [
    "python3 /opt/sensor/sensor_simulator.py --samples 3 --interval-seconds 10"
  ]
  timeout = "5s"
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telemetry"
```

Telegraf substitutes environment variables in TOML using `${INFLUX_TOKEN}` syntax. Set this variable in the Telegraf process environment before starting; for production tokens, prefer the Telegraf secret store instead of placing plaintext tokens in files.

Provide the `INFLUX_TOKEN` environment variable to the Telegraf process via a secret manager or service environment. Do not commit tokens into configuration files. Ensure the user running the Telegraf service has permissions to execute Python and read the simulator file. On Windows, replace the command with appropriate Python and script paths, such as `python C:\\sensor\\sensor_simulator.py --samples 3 --interval-seconds 10`.

`inputs.exec` runs the script every 30 seconds; each run generates 3 samples for the three devices. If you need to run a continuous program and emit metrics on demand, consider `inputs.execd`, which keeps a long-running process alive. Do not use `inputs.exec` to launch a non-terminating process because Telegraf waits for the command to exit within the timeout.

For InfluxDB 1.x, use the corresponding `outputs.influxdb` plugin and configure the database/RP. For InfluxDB 3, you can use the v1/v2-compatible endpoints or an output plugin supporting the exact API of your deployed Telegraf version; verify plugin and server version docs before production deployment. Never assume a v2 output configuration automatically works across all v3 editions/versions.

Pick only one write path in the same lab:

- Direct HTTP: suitable for learning Line Protocol syntax and testing APIs.
- Telegraf: suitable for simulating a periodic collection agent.

Running both simultaneously can create duplicate points or double the ingest rate if they share timestamps and tag sets.

## 9. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| HTTP 400, parse error | Missing separating space, unescaped comma/equals sign, unclosed string quote | Inspect each Line Protocol line; preserve exact three sections: measurement/tags, fields, timestamp |
| Field type conflict | Same field is sometimes float, sometimes integer/string/boolean | Lock down the schema; fix the simulator and create a new field or migrate data cleanly |
| Data lands in the wrong year | Sent seconds timestamp while declaring `ns` or vice versa | Check precision in URL and timestamp unit |
| Query misses recently written data | Wrong org/bucket/database, time range, or tag filter | Query directly, widen time range, remove tag filters to isolate |
| Measurement exists but fields missing | Batch partially rejected or script failed to emit fields | Check HTTP response and compare line by line |
| Telegraf produces no metrics | Service user cannot run script, timeout, or wrong interpreter | Check Telegraf logs, run script as the service account, inspect timeout |
| Telegraf writes duplicates | Both HTTP and Telegraf emit the same batch, or script uses fixed timestamps | Pick one write path and generate new timestamps on each run |
| Abnormal tag cardinality growth | Using sequence, UUID, or timestamp as a tag | Move per-point varying values to fields if not needed for filtering/identity |
| String field queried like boolean | Wrote `alarm="false"` instead of `alarm=false` | Remove quotes for booleans |
| Integer queried like float | Omitted `i` suffix | Write integers with the `i` suffix |

## 10. Extension Exercises

1. Add a new device at `plant-c` and verify it appears in queries grouped by `site`.
2. Add a float field `pressure_kpa` while keeping the same tag set and measurement/table.
3. Add a low-cardinality tag such as `floor`; compare filtering by tag against storing it as a field.
4. Try making `sequence` a tag in a test environment, observe the series count in TSM, and explain why this should not be done in a continuous write system.
5. Switch the simulator timestamp to milliseconds and update the API precision accordingly; confirm query timestamps are not skewed.
6. Intentionally send `battery_mv` once as a float and once as an integer in a test database; record the response by version.
7. Run Telegraf every 30 seconds, stop the agent and start it again; verify the gap and the timestamp when data resumes.

## 11. Lab Completion Criteria

- [ ] Selected the right InfluxDB version and created the corresponding database/bucket/retention policy.
- [ ] Defined the `sensor_reading` schema with tags, fields, and timestamp.
- [ ] Ran the simulator and generated 18 lines of Line Protocol.
- [ ] Verified escaping, numeric types, booleans, strings, and timestamps.
- [ ] Successfully wrote through the right endpoint for the running server.
- [ ] Queried the data back using the language appropriate for the version.
- [ ] Reconciled all three devices, two sites, and six samples per device.
- [ ] Tested Telegraf `inputs.exec` or explained the direct HTTP flow.
- [ ] Defined duplicate handling and avoided accidental double writes.

## 12. Key Takeaways

- Line Protocol has meaningful ordering and whitespace: measurement/tag set, field set, timestamp.
- Tags are metadata for filtering/grouping; fields hold measured data. Do not put per-point changing values into tags unnecessarily.
- Integers require the `i` suffix; unsigned integers use `u` on supported versions; string fields require double quotes; booleans have no quotes.
- Timestamps must have clear units. The v1/v2 APIs default to `ns`; the v3 API has auto-detection, but explicit precision should be declared in controlled pipelines.
- InfluxDB 1.x/2.x use measurements; InfluxDB 3 refers to the corresponding structure as tables.
- Telegraf `inputs.exec` runs commands on an interval and parses stdout; commands must finish within the timeout. Use `inputs.execd` for long-running programs.
- Always verify writes with queries and reconciliation; HTTP 2xx does not replace inspecting data contents.

## 13. Official References

1. [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — syntax, data types, escaping, and timestamps.
2. [InfluxDB 1 OSS — Write data using the HTTP API](https://docs.influxdata.com/influxdb/v1/api/write/) — `/write` endpoint, database, RP, and precision.
3. [InfluxDB OSS 2 — Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — tags, fields, escaping, types, and duplicate points.
4. [InfluxDB OSS 2 — Write data](https://docs.influxdata.com/influxdb/v2/get-started/write/) — creating buckets and sending Line Protocol.
5. [InfluxDB OSS 2 — Write API](https://docs.influxdata.com/influxdb/v2/api/write-data/) — `/api/v2/write`, organization, bucket, and precision.
6. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — tables, tag sets, field sets, and timestamps.
7. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/api/write-data/) — v1/v2/v3 endpoints and corresponding precision.
8. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — database, token, precision, and partial writes.
9. [Telegraf — Exec input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/exec/) — running commands on an interval and parsing output.
10. [Telegraf — InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — writing metrics to an organization and bucket.
11. [Telegraf — Use environment variables in configurations](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/) — environment variable substitution syntax and providing values to the process.
