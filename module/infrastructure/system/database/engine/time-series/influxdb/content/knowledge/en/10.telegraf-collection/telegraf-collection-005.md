# Reading JSON, CSV, and Prometheus Data with the Right Parser

## Objective: Converting Source Data into Metrics Ready for InfluxDB

A system might receive sensor temperatures from a REST API returning JSON, shift measurement files in CSV, and host metrics from a Prometheus endpoint. All three contain numbers, yet their structures, data types, labels, and timestamps differ greatly. If Telegraf uses the wrong parser, drops string/Boolean values, or picks the wrong timestamp, data may still land in InfluxDB with distorted meaning.

This lesson belongs to the **Collection with Telegraf** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. It focuses on **choosing input parsers and configuring data mapping**:

- **JSON:** picking the right parser for flat objects, nested objects, and arrays.
- **CSV:** specifying headers, column types, tag columns, measurement, and timestamps.
- **Prometheus exposition:** scraping endpoints or receiving pushed data; picking the metric representation matching the target InfluxDB product.

Telegraf does not store raw payloads intact like a document store. Input plugins read data, parsers convert it into **Telegraf metrics** (measurement name, tags, fields, and timestamp), and processors/aggregators can transform it before outputs serialize and write to InfluxDB. Hence, the parser is the boundary where you must verify **structure, types, time, and data quality**.

After this lesson, you can choose parsers by source format, write testable TOML configs, understand parser outputs, recognize timestamp/type bugs, and choose the right Prometheus layout when targeting InfluxDB 3.

## 1. Choosing the Right Input Plugin and Parser

Not every parser connects to a data source on its own. The **input plugin** determines how Telegraf acquires data; **`data_format`** determines how the received payload is decoded.

| Source | Common Input Plugin | Parser/Format | Collection Mode |
|---|---|---|---|
| Complete JSON/CSV file | `inputs.file` | `json`, `json_v2`, `xpath_json`, `csv` | Reads the entire file each gather cycle |
| Append-only log/CSV file | `inputs.tail` | Matching parser | Follows newly appended lines |
| HTTP API returning JSON | `inputs.http` | `json`, `json_v2`, `xpath_json` by structure | Polls endpoint |
| HTTP webhook sending JSON | `inputs.http_listener_v2` | Appropriate JSON parser | Listens for pushed data |
| Prometheus `/metrics` endpoint | `inputs.prometheus` | Internal Prometheus parser | Telegraf actively scrapes |
| Prometheus pushed exposition | `inputs.http_listener_v2` | `data_format = "prometheus"` | Telegraf receives push requests |

### Parsers and Serializers Are Opposite Directions

- **Input parser:** JSON/CSV/Prometheus → Telegraf metrics.
- **Output serializer:** Telegraf metrics → Line Protocol, JSON, CSV, Prometheus, or another target format.

For example, `data_format = "json"` inside `inputs.file` means **read JSON**. Setting `data_format = "json"` inside `outputs.file` makes Telegraf **emit JSON**. The two are not interchangeable.

```mermaid
flowchart LR
    A["JSON / CSV / Prometheus"] --> B["Input plugin"]
    B --> C["data_format parser"]
    C --> D["Telegraf metric"]
    D --> E["Processor / aggregator"]
    E --> F["Output serializer"]
    F --> G["InfluxDB output"]
```

**Choose by source first, then by structure.** Static files use `inputs.file`; append-only logs use `inputs.tail`; Prometheus endpoints are scraped with `inputs.prometheus`. Do not force everything through `inputs.file` just because it supports many parsers.

## 2. Reading JSON: `json`, `json_v2`, or `xpath_json`?

Telegraf offers three main JSON parsers. Pick based on document structure and required control:

| Parser | Best When | How Data Is Selected | Data Types |
|---|---|---|---|
| `json` | Flat JSON objects or arrays of flat objects | Auto-flattens values; optionally filtered with `json_query` | Numbers become fields; strings/Booleans need extra config |
| `json_v2` | Selecting specific values from nested objects; maintaining existing GJSON configs | GJSON paths, `field`, `tag`, `object` | Explicit `type` per field |
| `xpath_json` | Nested JSON, multiple arrays, or new configs needing clear mapping | XPath 1.0, `metric_selection`, `tags`, `fields` | Type conversion functions and native JSON type retention |

Current Telegraf documentation recommends **`xpath_json` for new configurations**, especially when handling arrays; `json_v2` remains useful for maintaining existing configs and GJSON path selection. `json` works best when payloads are flat and do not require complex type control.

### 2.1. Flat JSON with the `json` Parser

Suppose `sensor-flat.json` contains:

```json
{
  "device_id": "sensor-07",
  "site": "factory-a",
  "temperature_c": 27.4,
  "humidity_pct": 61.0,
  "online": true,
  "state": "normal",
  "timestamp": "2026-12-07T08:00:00Z"
}
```

Configuration:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/sensor-flat.json"]
  name_override = "environment"
  data_format = "json"
  tag_keys = ["device_id", "site"]
  json_string_fields = ["online", "state"]
  json_time_key = "timestamp"
  json_time_format = "2006-01-02T15:04:05Z07:00"
```

Expected logical output:

```text
environment,device_id=sensor-07,site=factory-a humidity_pct=61.0,online=true,state="normal",temperature_c=27.4 1796630400000000000
```

The numeric timestamp in the example is Unix nanoseconds corresponding to `2026-12-07T08:00:00Z`; the actual value is computed by the parser from the input timestamp. Key behaviors to remember:

- JSON numbers become fields; the `json` parser typically parses numeric values as floats.
- Strings and Booleans are ignored unless listed in `tag_keys` or `json_string_fields`.
- Nested objects are flattened by joining keys; e.g., `{"cpu":{"user":12.5}}` can become field `cpu_user`.
- A top-level array can produce one metric per object; nested arrays require a different parser.
- `json_time_key` must pair with `json_time_format`; if omitted, Telegraf assigns the read timestamp.

**Risk:** forgetting `json_string_fields` can silently drop a Boolean field like `online` without raising an obvious error. When integers must stay integers, specify exact types with `json_v2` or `xpath_json` rather than accepting all numbers as floats.

### 2.2. Nested JSON with `json_v2`

Suppose an API returns:

```json
{
  "gateway": {"name": "gw-01"},
  "timestamp": 1796630400,
  "device": {
    "id": "sensor-07",
    "readings": {
      "temperature": 27.4,
      "humidity": 61,
      "active": true
    }
  }
}
```

`json_v2` uses **GJSON paths** to select individual values:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/sensor-nested.json"]
  data_format = "json_v2"

  [[inputs.file.json_v2]]
    measurement_name = "environment"
    timestamp_path = "timestamp"
    timestamp_format = "unix"

    [[inputs.file.json_v2.tag]]
      path = "device.id"
      rename = "device_id"

    [[inputs.file.json_v2.tag]]
      path = "gateway.name"
      rename = "gateway"

    [[inputs.file.json_v2.field]]
      path = "device.readings.temperature"
      rename = "temperature_c"
      type = "float"

    [[inputs.file.json_v2.field]]
      path = "device.readings.humidity"
      rename = "humidity_pct"
      type = "int"

    [[inputs.file.json_v2.field]]
      path = "device.readings.active"
      rename = "online"
      type = "bool"
```

In this configuration:

- `measurement_name` sets an explicit measurement name.
- `timestamp_path` extracts Unix seconds; `timestamp_format` must match the actual unit.
- `tag` and `field` can pull values from different JSON branches.
- `rename` decouples payload key names from standardized metric names.
- `type` casts field types; if conversion fails, the parser reports an error rather than silently changing types.

`json_v2` also supports `object` blocks to expand arrays/objects into multiple metrics. If a document has nested arrays, verify expansion rules carefully: each array element can spawn its own metric while shared parent attributes copy into each child metric.

### 2.3. JSON Arrays and Nested Structures with `xpath_json`

This is the recommended option to consider for new configs when an API returns one gateway with multiple sensors:

```json
{
  "gateway": {
    "name": "Main Gateway",
    "location": "factory-a"
  },
  "timestamp": 1796630400,
  "sensors": [
    {"id": "sensor-07", "temp": 27.4, "humidity": 61, "active": true},
    {"id": "sensor-08", "temp": 25.1, "humidity": 58, "active": false}
  ]
}
```

Configuration:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/gateway.json"]
  data_format = "xpath_json"

  [[inputs.file.xpath]]
    metric_selection = "/sensors/*"
    metric_name = "string('environment')"
    timestamp = "/timestamp"
    timestamp_format = "unix"

    [inputs.file.xpath.tags]
      device_id = "id"
      gateway = "/gateway/name"

    [inputs.file.xpath.fields]
      temperature_c = "number(temp)"
      humidity_pct = "number(humidity)"
      online = "active = 'true'"
```

Expected output contains two metrics:

```text
environment,device_id=sensor-07,gateway=Main\ Gateway humidity_pct=61,online=true,temperature_c=27.4 1796630400000000000
environment,device_id=sensor-08,gateway=Main\ Gateway humidity_pct=58,online=false,temperature_c=25.1 1796630400000000000
```

Important details:

- JSON objects map to a query tree; keys become child nodes.
- Array items are unnamed child nodes. Select `/sensors/*` to create **one metric per sensor**.
- Selecting `/sensors` instead of `/sensors/*` picks the array container; relative queries like `id` may fail to match values.
- XPath `number(temp)` produces a float; comparison expression `active = 'true'` produces a Boolean.
- Tags are always strings; `timestamp_format = "unix"` interprets the timestamp as seconds.
- Default `field_selection` can yield string fields; when using batch selection and wishing to preserve original JSON types, enable `xpath_native_types = true`.

### 2.4. Choosing a JSON Parser by Practical Clues

| Payload Characteristic | Parser to Try First | Reason |
|---|---|---|
| Single flat object needing only numeric fields and a few tags | `json` | Concise configuration |
| Flat object needing Booleans/strings and timestamp | `json` with `json_string_fields`, `json_time_key` | No complex paths required yet |
| Nested structure picking specific paths; existing GJSON config | `json_v2` | Explicit `field`, `tag`, `object` |
| Nested arrays needing one metric per element | `xpath_json` | XPath `metric_selection` cleanly expresses split elements |
| Per-field typing and multi-level queries needed | `xpath_json` or `json_v2` | Strong control over output schema |

**Do not set `optional = true` on every path just to silence errors.** That skips errors when paths fail to match, hiding upstream JSON structure changes. Use it only when source schemas genuinely allow optional fields and supplementary data-quality checks exist.

## 3. Reading CSV: Headers, Column Types, Tags, and Timestamps

CSV often comes from test instruments, SCADA systems, shift reports, or exports. By default, the parser creates **one Telegraf metric per row**, turning columns into fields. You must explicitly configure which columns are tags, which column defines the measurement, and which contains time.

### 3.1. Sample CSV File

```csv
measurement,time,device_id,site,temperature_c,humidity_pct,online
environment,2026-12-07T08:00:00Z,sensor-07,factory-a,27.4,61.0,true
environment,2026-12-07T08:01:00Z,sensor-07,factory-a,27.6,60.8,true
environment,2026-12-07T08:02:00Z,sensor-08,factory-a,25.1,58.0,false
```

Configuration:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/environment.csv"]
  data_format = "csv"
  csv_header_row_count = 1
  csv_measurement_column = "measurement"
  csv_tag_columns = ["device_id", "site"]
  csv_timestamp_column = "time"
  csv_timestamp_format = "2006-01-02T15:04:05Z07:00"
  csv_column_types = [
    "string", "string", "string", "string",
    "float", "float", "bool"
  ]
  csv_delimiter = ","
  csv_trim_space = true
  csv_skip_errors = false
```

Explanation:

- `csv_header_row_count = 1`: first row holds column names.
- `csv_measurement_column`: takes measurement name from the `measurement` column; that column no longer becomes a field.
- `csv_tag_columns`: `device_id` and `site` become tags; remaining columns not used as measurement/timestamp become fields.
- `csv_timestamp_column` and `csv_timestamp_format`: use record time instead of file read time.
- `csv_column_types` is a **positional** list, not a map by name. Update it whenever columns are added or reordered.
- `csv_skip_errors = false`: keep parse errors visible instead of silently dropping bad rows.

Logical result:

```text
environment,device_id=sensor-07,site=factory-a humidity_pct=61.0,online=true,temperature_c=27.4 1796630400000000000
environment,device_id=sensor-07,site=factory-a humidity_pct=60.8,online=true,temperature_c=27.6 1796630460000000000
environment,device_id=sensor-08,site=factory-a humidity_pct=58.0,online=false,temperature_c=25.1 1796630520000000000
```

Illustrative timestamps match the UTC times in the CSV. If `csv_timestamp_column` is omitted, Telegraf assigns the current time to each metric; re-reading the same file across cycles can produce duplicate points at new timestamps.

### 3.2. Headerless CSV

If the file contains data rows only:

```csv
environment,2026-12-07T08:00:00Z,sensor-07,factory-a,27.4,61.0,true
environment,2026-12-07T08:01:00Z,sensor-07,factory-a,27.6,60.8,true
```

Set `csv_header_row_count = 0` and declare `csv_column_names` in exact column order:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/environment-no-header.csv"]
  data_format = "csv"
  csv_header_row_count = 0
  csv_column_names = [
    "measurement", "time", "device_id", "site",
    "temperature_c", "humidity_pct", "online"
  ]
  csv_column_types = [
    "string", "string", "string", "string",
    "float", "float", "bool"
  ]
  csv_measurement_column = "measurement"
  csv_tag_columns = ["device_id", "site"]
  csv_timestamp_column = "time"
  csv_timestamp_format = "2006-01-02T15:04:05Z07:00"
```

When `csv_header_row_count = 0`, `csv_column_names` is required. Leaving a column name empty causes the parser to ignore it; verify column alignment so trailing values do not shift.

### 3.3. Useful CSV Options

| Option | Use When | Notes |
|---|---|---|
| `csv_header_row_count` | One or more header rows exist | Multi-row headers can be joined into column names |
| `csv_column_names` | No header exists or overriding names | Positional by column order |
| `csv_column_types` | Enforcing `int`/`float`/`bool`/`string` | Positional; prevents type drift across files |
| `csv_tag_columns` | Specific columns are filter/group dimensions | Remaining columns become fields |
| `csv_measurement_column` | Each row supplies a measurement name | Column does not become a field |
| `csv_timestamp_column` | File contains event/sample time | Must pair with `csv_timestamp_format` |
| `csv_timezone` | Timestamp uses Go time layout with timezone abbreviation or no offset | Unix timestamps are always UTC |
| `csv_delimiter` | CSV uses `;`, tab, or another delimiter | Must match the actual file |
| `csv_comment` | File has comment rows | Only rows starting with the comment character are skipped |
| `csv_trim_space` | Leading whitespace around values | Enable when matching source formatting |
| `csv_metadata_rows` | File has metadata rows before headers | Metadata can be converted into tags |
| `csv_skip_values` | Sentinels like empty string or `N/A` should be skipped | Be careful not to turn missing data into `0` |
| `csv_skip_errors` | Want parser to skip invalid rows | Default `false`; setting `true` can hide bad rows |

### 3.4. CSV Containing Commas Inside Values

Valid CSV can contain commas inside quoted fields:

```csv
measurement,time,device_id,site,note,temperature_c
environment,2026-12-07T08:00:00Z,sensor-07,factory-a,"khu A, tầng 2",27.4
```

Use a proper CSV parser, not `cut -d,`, `split(",")`, or naive regexes. Naive splitting breaks `note` into two columns and shifts subsequent values into the wrong columns. If `note` is a string field, preserve standard CSV quoting; the parser handles it before Telegraf builds the metric.

## 4. Reading Prometheus Exposition Format

Prometheus endpoints normally serve text at `/metrics`. The payload includes `HELP`/`TYPE` metadata, metric names, labels, and sample values. Telegraf can **actively scrape** endpoints or **receive pushed data** via a listener.

### 4.1. Prometheus Text Exposition Example

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{method="GET",status="200"} 84721
http_requests_total{method="POST",status="500"} 13

# HELP node_cpu_seconds_total Total CPU time in seconds.
# TYPE node_cpu_seconds_total counter
node_cpu_seconds_total{cpu="0",mode="idle"} 18472.1

# HELP node_memory_MemAvailable_bytes Memory available in bytes.
# TYPE node_memory_MemAvailable_bytes gauge
node_memory_MemAvailable_bytes 5836500992
```

`HELP` and `TYPE` describe the metric family; sample lines carry labels and values. Common types:

- **Counter:** cumulative count that normally only increases unless the process resets; e.g., `http_requests_total`.
- **Gauge:** value that can go up or down; e.g., available memory.
- **Histogram:** distribution of observations across buckets, typically emitting `_bucket`, `_sum`, `_count` samples.
- **Summary:** observations with quantiles, `_sum`, `_count`.

Do not treat counters as instantaneous gauges; to analyze request rates, compute rate/delta and handle resets. For histograms/summaries, preserve bucket/quantile semantics and never mistake a single bucket sample for average latency.

### 4.2. Scraping Endpoints with `inputs.prometheus`

When an app or node exporter already exposes an endpoint:

```toml
[[inputs.prometheus]]
  urls = [
    "http://node-exporter:9100/metrics",
    "http://app-metrics:8080/metrics"
  ]
  metric_version = 1
  ignore_timestamp = false
  url_tag = "url"
```

`inputs.prometheus` polls endpoints directly using its built-in Prometheus parser. `metric_version` governs how Prometheus metrics map to Telegraf metrics. For InfluxDB 3, choose **version 1** to avoid version 2's layout creating one shared measurement with very many field keys and wide, sparse tables.

### 4.3. Comparing Metric Version 1 and Version 2

| Setting | Telegraf Metric Name | Labels | Fields | Characteristics |
|---|---|---|---|---|
| `metric_version = 1` | Prometheus metric name becomes measurement | Prometheus labels become tags | Generic field key by sample type, e.g., `counter`/`gauge` | Separate measurements, denser layout |
| `metric_version = 2` | All samples use measurement `prometheus` | Labels become tags | Prometheus metric name becomes field key | Sparse layout; fits certain columnar targets/Prometheus round-trips |

Version 1 example:

```text
http_requests_total,method=GET,status=200,url=http://app:8080/metrics counter=84721
node_memory_MemAvailable_bytes,url=http://node:9100/metrics gauge=5836500992
```

Version 2 example:

```text
prometheus,method=GET,status=200,url=http://app:8080/metrics http_requests_total=84721
prometheus,url=http://node:9100/metrics node_memory_MemAvailable_bytes=5836500992
```

Both layouts are **two representations** of the same source data. For **InfluxDB 3 Core/Enterprise**, configure `metric_version = 1` per InfluxData's Telegraf integration guide. For InfluxDB 2 OSS/Cloud (TSM), either layout can be used; pick version 2 if matching Flux `prometheus.scrape()` or round-tripping through the Prometheus serializer.

### 4.4. Receiving Pushed Prometheus Data with HTTP Listener

When a source pushes exposition instead of letting Telegraf scrape:

```toml
[[inputs.http_listener_v2]]
  service_address = ":8080"
  paths = ["/metrics"]
  data_format = "prometheus"
  prometheus_metric_version = 1
  prometheus_ignore_timestamp = false
```

Key distinctions:

- `inputs.prometheus` uses `metric_version`.
- The parser `data_format = "prometheus"` uses `prometheus_metric_version`.
- If using `data_format = "openmetrics"`, the corresponding option is `openmetrics_metric_version`.
- `prometheus_ignore_timestamp = true` discards sample timestamps and uses parser receive time; default `false` retains source timestamps.

Because the listener opens a network port, configure TLS/authentication or restrict network access per your deployment architecture. The snippet above illustrates the parser, not a hardened Internet-facing security config.

### 4.5. Prometheus Timestamps and Precision

Prometheus exposition can include a millisecond timestamp after the sample value. If omitted by the endpoint, Telegraf uses scrape/parse time. To keep source timestamps, leave `ignore_timestamp = false` or `prometheus_ignore_timestamp = false` depending on input. Prometheus Remote Write is a separate protobuf protocol, not text exposition; if a source sends Remote Write, choose the `prometheusremotewrite` parser instead of `prometheus`.

Telegraf also has an agent-level `precision` setting. If source data carries millisecond timestamps while `precision` truncates to seconds, samples within the same second can lose resolution on output. Set `precision` fine-grained enough for the workload and inspect Line Protocol output before live ingestion.

## 5. Testing Parsers Before Connecting InfluxDB

Never push a new parser straight into production. Inspect Telegraf's output first to confirm payloads turn into the intended metrics.

### 5.1. Single-Shot Run in Test Mode

```bash
telegraf --config ./telegraf.conf --test
```

`--test` runs inputs, processors, and aggregators for one collection pass, prints metrics to stdout as Line Protocol, and exits. **Output plugins are not executed** in this mode, making it ideal for verifying measurement/tags/fields/timestamps without writing to InfluxDB.

With service inputs/listeners, Telegraf may exit before pushed data arrives; pass `--test --test-wait 10` to hold the process open while waiting for data. To run the full pipeline once including outputs, use `--once` after verifying the write target.

### 5.2. Using `outputs.file` in Lab to Inspect Serialized Output

You can create a separate lab config:

```toml
[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
```

`outputs.file` writes serialized metrics to stdout or a file. This helps inspect pipelines containing processors/aggregators or save sample Line Protocol for comparison. Do not leave multiple outputs writing into production simultaneously just for debugging unless volume is accounted for.

### 5.3. Writing to InfluxDB 3 Once the Parser Passes

Once the parser is verified, add the output:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "SET_FROM_SECRET_STORE"
  database = "lab_metrics"
```

Load tokens from a secret store or environment variable. In real deployments, replace the endpoint and database with authorized targets; never hardcode tokens into committed config files.

**Note on `inputs.file`:** the plugin reads the **entire file contents on every cycle**. If a static CSV/JSON file has fixed timestamps and the agent keeps running, the same data can be resent every cycle. For append-only logs, use `inputs.tail`; for one-time batch files, use appropriate jobs/triggers or ensure timestamps/identity and duplicate-write behavior are verified.

## 6. Post-Parse Data Quality Checks

Parsers cannot infer business semantics on their own. Check these scenarios before letting data reach outputs:

| Issue | JSON | CSV | Prometheus |
|---|---|---|---|
| Missing field | Path mismatch or missing key; may be skipped | Empty/missing column values | Sample/family not exposed during scrape |
| Wrong type | JSON string `"27.4"` may need float casting | Type inference can vary across files | Sample values are normally numeric |
| Timestamp | `json_time_key`/`timestamp_path` and format must match | Requires `csv_timestamp_column` + format | Can keep source timestamp or use scrape time |
| Arrays / multiple records | Pick parser splitting elements into metrics | Each row becomes one metric | Each sample/label set becomes a metric |
| Metadata / labels | Deliberately pick keys for tags | `csv_tag_columns` | Prometheus labels become tags |
| Unexpected data | Unknown keys may become new fields | New or reordered columns can shift schema | New labels create distinct series |

### 6.1. Checking Timestamps and Timezones

Common Unix formats:

| Input Value | Telegraf Format | Unit |
|---|---|---|
| `1796630400` | `unix` | seconds |
| `1796630400000` | `unix_ms` | milliseconds |
| `1796630400000000` | `unix_us` | microseconds |
| `1796630400000000000` | `unix_ns` | nanoseconds |

Unix timestamps are always UTC. If source data uses date-time strings without an offset, declare a Go reference-time layout and explicit timezone. Avoid ambiguous timezone abbreviations; prefer ISO 8601 timestamps with `Z` or explicit offsets.

### 6.2. Avoiding Unbounded Cardinality from Dynamic Labels

Prometheus labels like `method`, `status`, `region`, and `device` make good tags. However, labels containing `request_id`, email addresses, URL query strings, or per-request unique tokens create huge combination counts. In InfluxDB 1/2 TSM, this explodes series cardinality and index overhead; in InfluxDB 3, dynamic labels/fields widen schemas or increase query cost.

Keep tags to stable grouping dimensions with bounded value domains. Free-form values like log messages or JSON payloads should remain string fields or be handled separately rather than automatically promoted to tags.

### 6.3. Never Let Parsers Silently Drop Bad Data

- For CSV, keep `csv_skip_errors = false` during testing; enable skipping only with error counters and a workflow for dropped rows.
- For JSON, do not mark every path `optional = true` if upstream schemas are expected to remain stable.
- For Prometheus, monitor scrape errors and check content types; do not assume endpoints always return valid exposition format.
- Use `telegraf --debug` when detailed logs are needed; avoid putting tokens or sensitive payloads into shared logs.
- Keep one valid sample payload and one malformed sample in parser tests to catch upstream structural changes.

## 7. Combined Practice: Three Sources, One Pipeline

A plant system has:

1. A REST API returning nested JSON from gateways, each having multiple sensors.
2. Per-minute exported CSV files from a legacy controller.
3. Node exporter and a web app exposing Prometheus `/metrics`.

Configuration decisions:

| Source | Input | Parser | Control Points |
|---|---|---|---|
| Nested JSON gateway | `inputs.http` or `inputs.file` | `xpath_json` | One sensor per metric; `device_id` as tag; timestamp from source |
| Historical CSV | `inputs.file` or `inputs.tail` | `csv` | Header, positional column types, UTC timestamp; avoid re-reading static files repeatedly |
| Node exporter / app | `inputs.prometheus` | Internal Prometheus parser | `metric_version = 1` for InfluxDB 3; keep only needed labels |

Once parsers pass, all metrics flow through the Telegraf pipeline to the InfluxDB database. Parsers do not dictate the server's query language: if targeting InfluxDB 3, apps query SQL/InfluxQL; if targeting InfluxDB 2, buckets and Flux may fit. What must stay consistent at ingest are **metric names, tags, field types, timestamps, and units**.

## 8. Self-Assessment Exercises

### Exercise A — Choosing a JSON Parser

Payload:

```json
{
  "time": 1796630400,
  "sensors": [
    {"id": "s-01", "temperature": 26.4, "online": true},
    {"id": "s-02", "temperature": 25.8, "online": false}
  ]
}
```

Question: should you use `json`, `json_v2`, or `xpath_json` to produce one metric per sensor with `id` as a tag, `temperature` as float, and `online` as Boolean?

**Suggested answer:** `xpath_json` with `metric_selection = "/sensors/*"`, `timestamp = "/time"`, `timestamp_format = "unix"`, `tags.id = "id"`, `fields.temperature = "number(temperature)"`, and `fields.online = "online = 'true'"`. `json_v2` can also accomplish this using `object` paths and explicit types; flat `json` is inconvenient for nested arrays.

### Exercise B — Spotting CSV Errors

A file has columns `time,device_id,temp_c`, yet the config sets `csv_timestamp_column = "timestamp"` and `csv_column_types = ["string","float","string"]`.

**Errors:** the `timestamp` column does not exist; column type order does not match the columns. Set `csv_timestamp_column = "time"` and match type order to `["string","string","float"]` (for those three columns in order), and also declare `csv_timestamp_format`.

### Exercise C — Choosing Prometheus Metric Version

Target is InfluxDB 3 Core. The endpoint exposes `http_requests_total` and `node_memory_MemAvailable_bytes`.

**Answer:** set `[[inputs.prometheus]]` `metric_version = 1`. Prometheus metric names become measurements, labels become tags, and values go into fields by sample type. If receiving pushed exposition via a listener, set `prometheus_metric_version = 1` with `data_format = "prometheus"`.

## 9. Troubleshooting Matrix

| Symptom | Common Cause | Resolution |
|---|---|---|
| JSON keeps numbers only, loses strings/Booleans | `json` parser skips unconfigured strings/bools | Add `tag_keys`/`json_string_fields` or switch parser |
| Nested JSON emits no child metrics | Using flat parser or wrong path | Use `json_v2`/`xpath_json`; check array selector |
| `xpath_json` has tags but missing fields | Wrong relative XPath or selecting container instead of array items | Check `metric_selection`; use `/key/*` for arrays |
| Numeric field becomes string | Default `field_selection` emits strings or wrong CSV column type | Use explicit type conversion |
| CSV columns shifted | Header/column names/types misaligned; quoted commas | Inspect header, delimiter, and column order with sample file |
| CSV timestamp shows read time | Missing timestamp column/format config | Declare timestamp column and format |
| Timestamp off by 7 hours | Local time string lacks timezone or wrong format | Use ISO 8601 with offset; declare `csv_timezone` if needed |
| Prometheus creates one wide, sparse table in InfluxDB 3 | `metric_version = 2` | Switch to `metric_version = 1` where appropriate |
| Prometheus samples have wrong timestamps | `ignore_timestamp` or parser ignore-timestamp enabled | Check source timestamps and ignore options |
| Static file data repeats | `inputs.file` re-reads full file each cycle | Use `inputs.tail` for appended files or one-shot ingestion |
| Telegraf `--test` shows no pushed data | Service input receives nothing before test exits | Use `--test-wait` or run the service input normally |
| Parsing succeeds but InfluxDB rejects writes | Target output/API/auth/schema issue | Separate parser errors from output errors; check HTTP response/logs |

## 10. Pre-Production Parser Checklist

- [ ] Identified whether the source is file, HTTP polling, HTTP push, or Prometheus scrape.
- [ ] Parser fits JSON/CSV/Prometheus structure; flat parser not forced onto nested arrays.
- [ ] Tested with representative payloads, missing-field payloads, and wrong-type payloads.
- [ ] Verified measurement names, tags, fields, and field types via Line Protocol output.
- [ ] Timestamp accurately comes from source or intentionally uses parse/scrape time; timezone and precision defined.
- [ ] CSV header, delimiter, tag columns, measurement, and timestamp match exact column positions.
- [ ] Prometheus `metric_version`/`prometheus_metric_version` chosen for the target InfluxDB product.
- [ ] High-cardinality labels reviewed before promoting to tags.
- [ ] Verified parser with `telegraf --test`; run `--once` only when ready to test outputs.
- [ ] Checked whether static files re-ingest repeatedly and whether service inputs receive pushed data.
- [ ] Monitoring/logging enabled for parse errors, scrape errors, and dropped metrics.

## Official Documentation for Reference

1. [Telegraf — Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/) — choosing parsers, tags/fields, and timestamps.
2. [Telegraf — Input data formats](https://docs.influxdata.com/telegraf/v1/data_formats/input/) — parser catalog and JSON options.
3. [Telegraf — JSON input parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/json/) — flat JSON, `json_query`, string fields, and timestamps.
4. [Telegraf — JSON v2 input parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/) — GJSON paths, fields, tags, objects, and type conversion.
5. [Telegraf — XPath JSON parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/xpath_json/) — XPath 1.0, array selection, native types, and field conversion.
6. [Telegraf — CSV input parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/csv/) — headers, types, tag columns, timestamps, metadata, and parse errors.
7. [Telegraf — Prometheus input parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/prometheus/) and [Prometheus input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) — scraping, push parser, and metric versions.
8. [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/) — Prometheus metric version selection when writing to Core.
9. [Telegraf — File input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/file/) — reading complete files per cycle; `file` vs. `tail`.
10. [Telegraf — Test input configuration](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/) — `--test`, `--test-wait`, and `--once`.

**Remember:** choosing a parser is not just about reading bytes without errors. A parser must produce metrics with **valid measurements, tags, fields, types, and meaningful timestamps**. JSON needs a parser matching its nesting; CSV needs ordered column mapping; Prometheus needs the layout suited to the target InfluxDB engine. Inspecting Line Protocol output before enabling live writes is the fastest way to catch ingest issues at the right layer.
