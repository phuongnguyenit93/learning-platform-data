# Normalizing Tags, Renaming Fields, and Filtering Metrics

> **Chapter: Collection with Telegraf.** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, covering how to organize and query time-series data for metrics, sensors, and events. The focus here is **metric normalization directly inside the Telegraf pipeline**: unifying tags and tag values across multiple sources, renaming measurements/fields/tags to match a data contract, and filtering out unnecessary metrics/fields/tags before sending to InfluxDB. The lesson centers on processor configs and metric filters; overall schema design, timestamp/precision, backfill, and retention management are out of scope.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why different input plugins can emit the same information using different measurement, tag, and field names.
2. Design stable normalization rules: consistent names, consistent tag values, consistent field types, and zero loss of identifying metadata.
3. Use `rename`, `strings`, `regex`, `converter`, and `enum` processors for their intended purposes.
4. Distinguish **selectors** (include/drop whole metrics) from **modifiers** (keep or drop specific tags/fields).
5. Apply `namepass`, `namedrop`, `tagpass`, `tagdrop`, `metricpass`, `fieldinclude`, `fieldexclude`, `taginclude`, and `tagexclude`.
6. Order processors, inspect data before/after transformations, and spot accidental over-filtering or stripping of all fields.
7. Verify that final metrics written to InfluxDB carry the expected names, tags, fields, and dataset.

## 2. Why Normalize at the Collection Layer?

In a real system, multiple input plugins may gather similar metrics under differing conventions:

| Source | Illustrative Input Metric | Differences |
|---|---|---|
| Sensor MQTT | `environment,site=HCM,sensor=s01 temp="28.4"` | Tag `sensor`, field `temp`, uppercase site, measurement stored as string. |
| Host agent | `cpu,host=web-01 usage_idle=81.2` | Measurement `cpu`, tag `host`, plugin-specific field names. |
| HTTP exporter | `nginx_requests,resp_code=200 request_time=0.13` | Status tag holds exact code, may need grouping into `2xx`/`4xx`/`5xx`. |
| Application | `service,hostname=api-01 status="green"` | Tag `hostname` instead of `host`; text status. |

Stored as-is, downstream queries must remember multiple names for identical concepts. Normalizing in Telegraf gives consumers a unified convention.

A target convention might specify:

- Stable measurement names, e.g., `sensor_environment`, `host_cpu`.
- Identifying tags `host`, `device_id`, `site`, `environment`.
- Descriptive field names including units, e.g., `temperature_c`, `humidity_pct`, `usage_idle_pct`.
- Lowercase, controlled classification tag values, e.g., `site=hcm`, `environment=production`.
- Intentional exclusion of metrics, tags, or fields not needed for queries/operations prior to writing.

**Normalization does not mean blindly lowercasing everything or deleting unfamiliar tags.** Every transformation must preserve semantics, avoid ambiguity between sources, and be tested before fleet-wide rollout.

## 3. How Do Metrics Flow Through the Telegraf Pipeline?

Processors sit between inputs and outputs:

```mermaid
flowchart LR
    A["Input plugins<br/>MQTT, CPU, Prometheus, disk"] --> B["Processor 1<br/>Normalize tag values"]
    B --> C["Processor 2<br/>Rename tags/fields"]
    C --> D["Processor 3<br/>Convert data types"]
    D --> E["Metric filters<br/>Keep/drop metrics, tags, fields"]
    E --> F["Output filters"]
    F --> G[("InfluxDB")]
    F --> H[("File / other output")]
```

- **Input plugins** create metrics from source data. Some inputs support measurement renaming, tagging, or field filtering directly in input config.
- **Processor plugins** modify existing metrics: rename, edit values, convert types, add tags, or filter.
- **Output plugins** can receive distinct subsets via filters; a metric need not go to every output.

Telegraf distinguishes two operation styles:

| Category | Example | Result |
|---|---|---|
| Metric transformation | Rename tag `hostname` to `host` | Metric is retained with updated tag key. |
| Metric filtering | Drop metric `container_debug` | Metric does not continue through that input/output; processor filters have distinct semantics. |
| Component filtering | Keep only field `usage_idle` | Metric keeps selected fields; if zero fields remain, metric is dropped. |

**Place processing in the right spot:** if an input should never collect certain data, filtering at the input saves CPU and memory. If multiple inputs share a rule, use a shared processor. If only one destination does not want a metric, filter at that output so other outputs still receive it.

## 4. Normalizing Tags: Keys, Values, and Tagging Sources

### 4.1. Distinguishing Tag Keys and Tag Values

- **Tag key** is the attribute name, e.g., `device_id`, `site`, `environment`.
- **Tag value** is the attribute's value, e.g., `s01`, `hcm`, `production`.

These are two different normalization tasks:

```text
# Rename tag key:
environment,hostname=web-01 site=HCM value=1.0
# after rename:
environment,host=web-01 site=HCM value=1.0

# Normalize tag value:
environment,host=web-01,site=HCM value=1.0
# after lowercase:
environment,host=web-01,site=hcm value=1.0
```

Use `processors.rename` to change **keys**; use `processors.strings` or `processors.regex` to change **values**. Confusing the two leaves tag keys standardized while values remain inconsistent.

### 4.2. Adding Default Tags via `global_tags` or `override` Processor

Tags shared by every metric from an agent belong in `[global_tags]`:

```toml
[global_tags]
  environment = "production"
  region = "ap-southeast-1"
```

This fits when all metrics from an agent belong to one environment/region. To enforce tag presence or apply overrides inside the pipeline, use `processors.override`:

```toml
[[processors.override]]
  order = 1
  [processors.override.tags]
    environment = "production"
    region = "ap-southeast-1"
```

The `override` processor standardizes tag conventions and attaches shared metadata. Clarify which tag is authoritative: if an input emits `environment=staging` and a processor forces `production`, data gets misclassified. Override only when deployment policy confirms the new value is authoritative.

### 4.3. Normalizing Case and Whitespace in Tag Values

Suppose `site` arrives as `HCM`, `hcm`, or `" HCM "`. Use `processors.strings`:

```toml
[[processors.strings]]
  order = 1
  namepass = ["sensor_environment"]

  [[processors.strings.trim]]
    tag = "site"

  [[processors.strings.lowercase]]
    tag = "site"
```

Illustrative result:

```text
# Before:
sensor_environment,site=" HCM ",device_id=s01 temperature_c=28.4

# After:
sensor_environment,site=hcm,device_id=s01 temperature_c=28.4
```

The `strings` processor also supports `uppercase`, `titlecase`, `trim_left`, `trim_right`, `trim_prefix`, `trim_suffix`, and `replace`. Operations apply in declaration order. You can specify `dest` to write normalized values into a new tag/field instead of mutating in place.

**Note:** lowercase is merely a convention. If device codes are case-sensitive or carry literal meaning, do not alter case arbitrarily. For country codes, site names, or environments, maintain a canonical mapping rather than relying solely on lowercasing.

### 4.4. Renaming Tags with the `rename` Processor

Suppose one plugin emits tag `hostname` while others use `host`. Standardize to `host`:

```toml
[[processors.rename]]
  order = 2

  [[processors.rename.replace]]
    tag = "hostname"
    dest = "host"

  [[processors.rename.replace]]
    tag = "sensor"
    dest = "device_id"
```

Example:

```text
# Before:
service,hostname=api-01,sensor=s01 status="green"

# After:
service,host=api-01,device_id=s01 status="green"
```

If a metric already carries both `host` and `hostname`, check collision behavior. The `rename` processor follows specific rules when the destination key already exists; never assume two values merge as desired. Test with metrics containing both keys before deploying.

### 4.5. Renaming Measurements and Fields in One Processor

A source might emit:

```text
network_interface_throughput,hostname=backend-01 lower=10i,upper=1000i,mean=500i
```

Use `rename` to standardize names:

```toml
[[processors.rename]]
  order = 2

  [[processors.rename.replace]]
    measurement = "network_interface_throughput"
    dest = "throughput"

  [[processors.rename.replace]]
    tag = "hostname"
    dest = "host"

  [[processors.rename.replace]]
    field = "lower"
    dest = "min"

  [[processors.rename.replace]]
    field = "upper"
    dest = "max"
```

Result:

```text
throughput,host=backend-01 min=10i,max=1000i,mean=500i
```

Each `replace` operation handles one key kind: `measurement`, `tag`, or `field`. Never declare multiple kinds inside the same `replace` block.

## 5. Pattern-Based Renaming and Value Normalization with `regex`

When names or values follow patterns, `processors.regex` normalizes them in bulk. It can transform string tag/field values, rename tag/field keys, and rename measurements via regular expressions.

### 5.1. Normalizing HTTP Response Codes

HTTP codes `200`, `201`, `204`, `404`, `500` create many tag values. If dashboards only need status classes, use regex:

```toml
[[processors.regex]]
  order = 3
  namepass = ["nginx_requests"]

  [[processors.regex.tags]]
    key = "resp_code"
    pattern = "^(\\d)\\d\\d$"
    replacement = "${1}xx"
```

Result:

```text
# Before:
nginx_requests,resp_code=200 request_time=0.13

# After:
nginx_requests,resp_code=2xx request_time=0.13
```

Codes `200`, `201`, `204` all become `2xx`; `404` becomes `4xx`. Apply this only if reports do not need exact codes. If exact codes are still required, retain the original tag and write a new tag (via `result_key`) or keep the exact code in an appropriate field.

### 5.2. Regex Renaming of Field and Tag Keys

```toml
[[processors.regex]]
  order = 3
  namepass = ["search_metrics"]

  [[processors.regex.field_rename]]
    pattern = "^search_(\\w+)d$"
    replacement = "${1}"

  [[processors.regex.tag_rename]]
    pattern = "^legacy_(\\w+)$"
    replacement = "${1}"
```

Regex renaming differs from regex value transformation:

- `fields` and `tags` alter the **value** of selected keys.
- `field_rename` and `tag_rename` alter **key names**.
- `metric_rename` renames measurements.

If the destination key already exists, `result_key` controls overwrite/keep behavior in rename sections. By default on destination collision, Telegraf keeps both the existing and source keys without performing the rename. Verify exact semantics on your installed version.

### 5.3. Regex Operates Only on String Fields

The `regex` processor transforms values only on **string fields**. For instance, `request="/api/orders/1001"` can extract a route template; numeric `latency_ms=120.5` is not processed by regex as a numeric string.

To normalize numbers, use `converter` or math processors. Never cast a numeric field to string just to run regex and cast back, unless explicitly required and cost-evaluated.

## 6. Field Type Conversion and Categorical Value Mapping

### 6.1. `converter`: When Sources Send Numbers as Strings

Some JSON, CSV, or input plugins emit numbers as strings:

```text
sensor_environment,device_id=s01 temperature_c="28.4",humidity_pct="66.0"
```

To compute averages or numeric comparisons, convert types before writing:

```toml
[[processors.converter]]
  order = 4
  namepass = ["sensor_environment"]

  [processors.converter.fields]
    float = ["temperature_c", "humidity_pct"]
```

Result:

```text
sensor_environment,device_id=s01 temperature_c=28.4,humidity_pct=66.0
```

`converter` can cast fields to `integer`, `float`, `string`, or `boolean` per config. When converting to integer, check how decimals and unparseable strings are handled; do not assume business rounding. With tag/field conversions, ensure metrics remain uniquely identified and do not cause unintended point overwrites.

### 6.2. `enum`: Mapping Statuses to Standard Codes

An input might emit statuses `green`, `amber`, `red`. To get numeric codes for calculations or alerts:

```toml
[[processors.enum]]
  order = 5
  namepass = ["service_health"]

  [[processors.enum.mapping]]
    fields = ["status"]
    dest = "status_code"

    [processors.enum.mapping.value_mappings]
      green = 1
      amber = 2
      red = 3
```

Result:

```text
# Before:
service_health,host=api-01 status="green"

# After:
service_health,host=api-01 status="green",status_code=1i
```

If a value has no mapping and no default is configured, the source field stays untouched and the destination field is omitted. This is usually safer than assigning a default code that masks novel states. If a default is needed, pick a value clearly representing "unknown/other" and verify how dashboards interpret it.

## 7. Filtering Metrics: Selectors and Modifiers

Telegraf has two groups of metric filters.

**Selectors** decide whether a plugin processes a metric at all. Common selectors:

- `namepass`, `namedrop`: by measurement name.
- `tagpass`, `tagdrop`: by tag key/value.
- `metricpass`: flexible CEL expression.

**Modifiers** retain or drop parts inside a metric:

- `fieldinclude`, `fieldexclude`: select fields.
- `taginclude`, `tagexclude`: select tags.

| Filter | Target | Effect |
|---|---|---|
| `namepass` | Measurement | Lets only measurements matching patterns pass through the plugin. |
| `namedrop` | Measurement | Excludes measurements matching patterns. |
| `tagpass` | Metric via tags | Processes only metrics matching tag/value conditions. |
| `tagdrop` | Metric via tags | Excludes metrics matching conditions. |
| `metricpass` | Whole metric | Keeps metric when CEL expression evaluates to `true`. |
| `fieldinclude` | Field keys | Keeps only fields matching patterns. |
| `fieldexclude` | Field keys | Drops fields matching patterns. |
| `taginclude` | Tag keys | Keeps only tags matching patterns. |
| `tagexclude` | Tag keys | Drops tags matching patterns. |

### 7.1. Filtering by Measurement Name

Example keeping only REST client metrics from a Prometheus exporter:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  namepass = ["rest_client_*"]
```

Conversely, drop all container metrics from an endpoint:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  namedrop = ["container_*"]
```

`namepass` and `namedrop` inspect the **measurement name**, not input plugin name, tag name, or field name. If the measurement was renamed via `name_override` or an earlier processor, filters must match the name active at that stage.

### 7.2. Filtering by Tag Value with `tagpass`/`tagdrop`

Example collecting only disk metrics with filesystem `ext4` or `xfs`, or path under `/opt`/`/home*`:

```toml
[[inputs.disk]]
  [inputs.disk.tagpass]
    fstype = ["ext4", "xfs"]
    path = ["/opt", "/home*"]
```

**Common pitfall:** conditions across different tag keys in `tagpass` combine with **OR**. A metric passes if `fstype` matches **or** `path` matches. `tagdrop` excludes matches after `tagpass`.

Also, due to TOML syntax, if using an explicit table `[inputs.disk.tagpass]`, place it at the **end of that input plugin's block**; placing it above other options causes TOML to parse subsequent options inside the `tagpass` table. Inline tables also have placement considerations.

### 7.3. When You Need AND Conditions: `metricpass` with CEL

If the requirement is filesystem in `ext4`/`xfs` **and** path equal to `/var/lib/influxdb`, use a CEL expression:

```toml
[[inputs.disk]]
  metricpass = 'tags["fstype"] in ["ext4", "xfs"] && tags["path"] == "/var/lib/influxdb"'
```

`metricpass` can read `name`, `tags`, `fields`, and `time`. CEL is more expressive than basic selectors but carries higher CPU overhead; for high throughput, prefer `namepass`, `tagpass`, or `fieldinclude` whenever sufficient.

**CEL warning:** if an expression references a missing tag/field, runtime errors are logged and the metric may still pass through. Do not use `metricpass` as a security boundary or assume every error fails closed. Test against varied metric shapes and missing keys.

### 7.4. Keeping Only Selected Fields

For example, total CPU needs only user/system/idle, dropping unused fields:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  fieldinclude = ["usage_user", "usage_system", "usage_idle"]
```

Or exclude two specific fields:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  fieldexclude = ["usage_guest", "usage_steal"]
```

Modifiers run after selectors. If `fieldinclude` matches zero fields and a metric is left with no fields, the metric is dropped. Inspect actual field names from your input plugin before configuring; never rely on guessed field names.

### 7.5. Keeping Only Selected Tags

For example, CPU emits a `cpu` tag per core. If only `cpu` is needed without extra metadata, use `taginclude`:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  taginclude = ["cpu"]
```

Or drop the filesystem type tag:

```toml
[[inputs.disk]]
  tagexclude = ["fstype"]
```

Be careful: `taginclude` can strip `host` or global tags if omitted from the list. To preserve explicitly declared local/global tags, check `always_include_local_tags` and `always_include_global_tags` in your Telegraf version.

## 8. How Filters Differ Across Input, Processor, and Output

The same selector syntax behaves differently depending on plugin placement:

| Filter Placement | Non-Matching Metrics Will… | When to Use |
|---|---|---|
| Input plugin | Not be emitted by that input | Avoid collecting unneeded measurements/interfaces. |
| Processor plugin | Skip that processor and continue downstream **unchanged by it** | Transform only one metric group while still sending others. |
| Aggregator plugin | Be excluded from that aggregation; original metrics continue in pipeline | Aggregate only selected metrics. |
| Output plugin | Not be sent to that output | Route metric subsets to different destinations. |

Example with two outputs: InfluxDB gets CPU/memory while a file gets HTTP request metrics for debugging:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "infrastructure"
  namepass = ["host_cpu", "host_memory"]

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  namepass = ["nginx_requests"]
```

A metric excluded from one output is dropped only from **that output**; it can still reach other outputs. If output 1 receives a metric while output 2 does not, that is expected routing behavior rather than necessarily a collector bug.

### 8.1. Selectors and Modifiers Apply in Order

General rules:

1. Selectors run before modifiers.
2. `namepass` evaluates before `namedrop`.
3. `tagpass` evaluates before `tagdrop`.
4. After a metric passes selection, `fieldinclude`/`fieldexclude` and `taginclude`/`tagexclude` adjust its contents.

Therefore, do not strip a tag with `tagexclude` and expect `tagpass` on the same plugin to match that removed tag; selectors are evaluated before modifiers.

## 9. Processor Ordering and Interaction with Aggregators

When chaining transformations, execution order is part of the data contract. Example:

1. Lowercase and trim tag `site`.
2. Rename `sensor` to `device_id`.
3. Rename field `temp` to `temperature_c`.
4. Convert `temperature_c` from string to float.
5. Filter/route metrics to outputs.

If type conversion runs before renaming, `converter` must target the old field name. If a filter matches measurement names after renaming, it must use the new name.

Telegraf provides `order` to control processor ordering. When order matters, **set explicit `order` on all related processors**, not just a few; processors without `order` can execute before ordered ones. If omitting `order`, keep declaration order clean and verify with `--test`.

### 9.1. Pipelines with Aggregators Can Run Processors Twice

When an aggregator is configured, the pipeline takes this shape:

```text
Input -> Processor pass 1 -> Aggregator -> Processor pass 2 -> Output
```

Original metrics pass through processors before the aggregator; aggregated metrics created mid-pipeline pass through processors again. This causes double transformation if processors are not idempotent. For instance, multiplying a field by 10 turns raw `5` into `50`, and then turns the aggregated mean `50` into `500` on pass 2.

When using aggregators, review `skip_processors_before_aggregators` and `skip_processors_after_aggregators`. Current Telegraf documentation notes the default of `skip_processors_after_aggregators` is planned to change in version 1.40; set values explicitly to match pipeline intent and your deployed version. For custom processors, prefer idempotent logic or use filters to distinguish raw metrics from aggregates.

## 10. Complete Pipeline Example: Normalizing Sensors and CPU

Suppose an MQTT sensor payload has uppercase `site`, tag `sensor`, and string fields `temp` and `humidity`. The goal is storing into InfluxDB 2.x with standardized names:

- Measurement: `sensor_environment`.
- Tags: `site`, `device_id`, `environment`.
- Fields: `temperature_c`, `humidity_pct` as floats.
- CPU stores host total only, keeping three key fields.

### 10.1. Input Configuration

```toml
[agent]
  interval = "10s"

[global_tags]
  environment = "production"

[[inputs.mqtt_consumer]]
  servers = ["tcp://localhost:1883"]
  topics = ["factory/sensors/+/environment"]
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_environment"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "site"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "sensor"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temp"
      type = "string"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "humidity"
      type = "string"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  name_override = "host_cpu"
  fieldinclude = ["usage_user", "usage_system", "usage_idle"]
```

Sample payload:

```json
{
  "site": " HCM ",
  "sensor": "s01",
  "temp": "28.4",
  "humidity": "66.0"
}
```

### 10.2. Processor Configuration

```toml
# Step 1: normalize site tag value.
[[processors.strings]]
  order = 1
  namepass = ["sensor_environment"]

  [[processors.strings.trim]]
    tag = "site"

  [[processors.strings.lowercase]]
    tag = "site"

# Step 2: rename tag/field keys to match data contract.
[[processors.rename]]
  order = 2
  namepass = ["sensor_environment"]

  [[processors.rename.replace]]
    tag = "sensor"
    dest = "device_id"

  [[processors.rename.replace]]
    field = "temp"
    dest = "temperature_c"

  [[processors.rename.replace]]
    field = "humidity"
    dest = "humidity_pct"

# Step 3: convert string fields to float.
[[processors.converter]]
  order = 3
  namepass = ["sensor_environment"]

  [processors.converter.fields]
    float = ["temperature_c", "humidity_pct"]
```

### 10.3. Output

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "sensors"
```

Expected line protocol output (timestamps are assigned by Telegraf per metric time and omitted in the example):

```text
sensor_environment,environment=production,site=hcm,device_id=s01 temperature_c=28.4,humidity_pct=66.0
host_cpu,environment=production,cpu=cpu-total usage_user=...,usage_system=...,usage_idle=...
```

This confirms the sensor metric now has standardized tag keys/values, field names, and numeric types, while CPU remains a separate metric with only selected fields. Verify actual tag/field order and output using Telegraf test mode before locking dashboard contracts.

## 11. Filtering Examples for Specific Data Groups

### 11.1. Capturing Only Meaningful Network Interfaces

When the network input produces many unneeded virtual interfaces, use `tagdrop`:

```toml
[[inputs.net]]
  [inputs.net.tagdrop]
    interface = ["lo", "docker*", "veth*"]
```

To keep only interfaces matching a specific list:

```toml
[[inputs.net]]
  [inputs.net.tagpass]
    interface = ["eth0", "ens*"]
```

### 11.2. Writing Only Required Metrics to Each Bucket

Example where production output receives sensor and host metrics while a debug file holds nginx metrics during testing:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "production_metrics"
  namepass = ["sensor_environment", "host_cpu"]

[[outputs.file]]
  files = ["./debug-metrics.lp"]
  data_format = "influx"
  namepass = ["nginx_requests"]
```

File outputs require write permissions and adequate disk space; rotate or clean up files per system logging policy. Do not route sensitive data to debug files just for convenience.

### 11.3. Filtering by Field While Retaining the Metric

If Prometheus input emits metrics with many fields but only `request_count` and `error_count` are needed:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9090/metrics"]
  fieldinclude = ["request_count", "error_count"]
```

If actual field names differ, this drops required fields and may empty metrics completely. Always inspect input output via `--test` before writing an include list.

## 12. Testing Normalization and Filtering Before Writing

A syntactically valid TOML config can still emit wrong data due to key names, processor ordering, or unmatched filters.

### 12.1. Testing Config and Post-Input/Processor Metrics

For polling inputs like CPU, run:

```bash
telegraf --config telegraf.conf --test
```

`--test` shows metrics emitted from inputs and processors; it does not prove output servers accepted data. For service inputs such as MQTT listeners, use `--test-wait` and send a test message during the wait window, or test against a ready broker in staging.

### 12.2. Stepping Through a Single Metric

Use a fixed sample payload and build an expected transformation table:

| Step | Measurement | Tags | Fields |
|---|---|---|---|
| Input | `sensor_environment` | `site=" HCM ",sensor=s01` | `temp="28.4",humidity="66.0"` |
| After `strings` | `sensor_environment` | `site=hcm,sensor=s01` | Unchanged |
| After `rename` | `sensor_environment` | `site=hcm,device_id=s01` | `temperature_c="28.4",humidity_pct="66.0"` |
| After `converter` | `sensor_environment` | `site=hcm,device_id=s01` | `temperature_c=28.4,humidity_pct=66.0` |
| After filters | Metric retained if name/tag/field passes | Tags retained per `taginclude`/`tagexclude` | Only retained fields |

Then run a single write pass via `--once` in a test environment and query InfluxDB to confirm measurement, tags, field types, and point count.

### 12.3. Testing Edge Cases

- Does a metric lacking tag `site` error out in `regex`/`strings` or pass through cleanly?
- Does an out-of-list `site` value like `hcm-west` get mistakenly normalized to `hcm`?
- How does `converter` handle `temperature_c` equal to `"N/A"`?
- After renaming a measurement, does `namepass` reference the post-rename name?
- Does `fieldinclude` accidentally strip all fields from another metric?
- Does `taginclude` strip `host` or global tags needed by dashboards?
- Do two outputs receive the intended subsets without duplicate writes to the same target?
- When a processor fails to match `namepass`, does the metric continue untouched as expected?

## 13. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check |
|---|---|---|
| Dashboard cannot find tag `host` | Processor renaming `hostname` did not run or filter stripped tag | Inspect metric after `rename` and tag modifiers. |
| Tag values contain both `HCM` and `hcm` | Trim/lowercase missing on some sources or wrong processor filter scope | Check each input and `namepass`. |
| Numeric field stored as string | Parser emitted string, `converter` missing, or field renamed after filter | Check order of `rename` → `converter`. |
| Metric disappears completely | `namepass`/`tagpass` mismatch or modifiers stripped all fields | Temporarily disable filters in staging, inspect raw input metrics. |
| Metric skipped processor yet still written | Filter placed on processor; non-matching metrics bypass processor and continue | Move filter to input/output to drop from flow. |
| Metric written to wrong bucket/output | Overlapping output filters or wrong tag routing | Inspect selectors per output and routing tags. |
| Regex value unchanged | Field is not string, pattern mismatch, or wrong key | Verify field type/value and test regex independently. |
| Destination field overwrote existing value | `rename`/`converter`/`enum` targets an already-present key | Check collisions and pick distinct destination names. |
| CPU metric lost `host` tag | `taginclude` kept only `cpu` | Include required tags or use `tagexclude`. |
| CEL filter errored yet metric passed | CEL runtime error referencing missing key | Check logs and handle missing keys in expressions. |
| Aggregated metric transformed twice | Processor ran in both passes around aggregator | Set explicit skip options or make processor idempotent. |

## 14. Safe Deployment Principles

1. **Define the contract first:** standardize measurement names, tag keys/values, field names/types, and allowed metrics.
2. **Scope processors tightly:** use `namepass`/`tagpass` so processors affect only target metric groups.
3. **Rename before filtering on new names:** if pipeline stages match normalized measurement names, ensure filters run after renaming.
4. **Keep raw values when auditing is needed:** use `dest` to create new tags/fields, then drop source fields at output once verified.
5. **Preserve essential identifiers:** drop `host`, `device_id`, `site` only after confirming dashboards/queries do not need them.
6. **Never casually promote high-cardinality data to tags:** request IDs, trace IDs, full URLs with query strings, and user IDs rarely fit long-term TSM tags.
7. **Do not use filters as security controls:** metric filters govern pipeline data; data access control must be enforced at the target database.
8. **Roll out input by input:** verify one source, compare outputs, then generalize rules to others.
9. **Monitor post-rollout:** watch pre/post-filter metric counts, dropped fields, processor errors, output write errors, and dashboard completeness.
10. **Prepare rollback:** keep prior configs, compare samples, and stay ready to revert if new tags/fields break existing queries.

## 15. Practice Exercises with Solutions

### Exercise 1 — Tag Normalization

Input emits:

```text
temperature,hostname=NODE-01,site=" HCM " temp=28.4
```

Requirements: rename tag `hostname` to `host`, lowercase and trim `site`, and rename field `temp` to `temperature_c`.

**Suggested solution:**

- `processors.strings`: `trim` then `lowercase` on tag `site`.
- `processors.rename`: `hostname -> host`, `temp -> temperature_c`.

Result:

```text
temperature,host=NODE-01,site=hcm temperature_c=28.4
```

### Exercise 2 — Filter Metrics or Filter Fields?

You need to drop all `container_debug` measurement metrics while keeping only `cpu_usage` and `memory_usage` fields in `container_stats`.

**Solution:** use `namedrop=["container_debug"]` to drop the entire measurement; use `fieldinclude=["cpu_usage","memory_usage"]` on the appropriate input/processor/output to keep fields. Do not use `fieldexclude` as a substitute for dropping a measurement.

### Exercise 3 — Why Is `tagpass` Not AND?

Configuration:

```toml
[[inputs.disk]]
  [inputs.disk.tagpass]
    fstype = ["ext4"]
    path = ["/data"]
```

**Question:** Does a metric with `fstype=xfs` and `path=/data` pass?

**Answer:** Yes, because `tagpass` combines conditions across tag keys using OR: matching `path` is sufficient. If you require `fstype` equal to `ext4` **and** `path` equal to `/data`, use CEL `metricpass` or another filter with AND semantics.

### Exercise 4 — Can Regex Transform a Numeric Field?

Field `response_time=1.25` is a float; you configure `processors.regex.fields` targeting key `response_time`.

**Answer:** the `regex` processor only handles string fields; float fields are not transformed by regex. Use `converter` or a math processor if numeric transformations are needed.

### Exercise 5 — Choosing the Right Processor

| Requirement | Appropriate Tool |
|---|---|
| Rename tag key `hostname` to `host` | `processors.rename` |
| Convert `site=" HCM "` to `site=hcm` | `processors.strings` |
| Map `resp_code=200` to `resp_code=2xx` | `processors.regex` |
| Convert field `temp="28.4"` to float | `processors.converter` |
| Map `status="green"` to a numeric code | `processors.enum` |
| Send only measurement `host_cpu` to InfluxDB output | `namepass` on that output |
| Keep only field `usage_idle` | `fieldinclude` |

### Exercise 6 — Spotting Wrong Processor Order

A pipeline has string field `temp`. Processor 1 converts `temperature_c` to float; processor 2 renames `temp` to `temperature_c`.

**Answer:** `converter` runs before the target field exists, failing to convert `temp`. Reorder to **rename first, convert second**, and verify metrics after each step.

## 16. Pre-Production Configuration Checklist

- [ ] Clear contract established for measurement names, tag keys, and field names.
- [ ] Tag key normalization and tag value normalization properly distinguished.
- [ ] Case, whitespace, and aliases handled intentionally.
- [ ] `rename` processor handles existing destination tag/field collisions properly.
- [ ] `regex` applied only to string fields; patterns tested against real payloads.
- [ ] `converter` does not mask parse failures as bogus numeric values.
- [ ] `enum` defines handling for unknown states.
- [ ] Selectors and modifiers configured in their proper types.
- [ ] Accounted for `tagpass` OR behavior and used `metricpass` when AND is needed.
- [ ] `taginclude`/`fieldinclude` do not accidentally strip essential metadata.
- [ ] Explicit `order` declared whenever processors depend on ordering.
- [ ] Accounted for two-pass processor execution when aggregators exist.
- [ ] Each output receives the intended metric subset; debug data cannot leak into production.
- [ ] Tested metrics before/after processors and ran readback queries in InfluxDB.
- [ ] Rollback plan and monitoring dashboards/alerts ready for post-deploy changes.

## 17. Conclusion

Telegraf serves as a practical normalization layer between heterogeneous data sources and InfluxDB. Use **`rename`** to unify measurement/tag/field keys, **`strings`/`regex`** to normalize values, **`converter`/`enum`** to adjust types and classification codes, and **`selectors`/`modifiers`** to retain only metrics, tags, and fields genuinely needed. Outcome quality hinges on processor scope and ordering: the same filter placed on an input, processor, or output yields very different results.

Verify with sample payloads before deployment: **input → after each processor → after filters → output**. Once final Line Protocol carries exact names and values, dashboards/queries work cleanly, and no vital metrics are dropped, the normalization pipeline is ready.

## Official Telegraf References

1. Telegraf — *Transform data with aggregator and processor plugins*, data flow, rename, converter, enum, regex, and processor order: https://docs.influxdata.com/telegraf/v1/configure_plugins/aggregator_processor/
2. Telegraf — *Filter Telegraf metrics*, selectors, modifiers, tagpass OR behavior, and filter ordering: https://docs.influxdata.com/telegraf/v1/configuration/filtering/
3. Telegraf — *Rename processor plugin*: https://docs.influxdata.com/telegraf/v1/processor-plugins/rename/
4. Telegraf — *Regex processor plugin*, tag/field values and key renaming: https://docs.influxdata.com/telegraf/v1/processor-plugins/regex/
5. Telegraf — *Strings processor plugin*, lowercase, trim, replace: https://docs.influxdata.com/telegraf/v1/processor-plugins/strings/
6. Telegraf — *Converter processor plugin*, field type conversion: https://docs.influxdata.com/telegraf/v1/processor-plugins/converter/
7. Telegraf — *Enum processor plugin*, value mapping: https://docs.influxdata.com/telegraf/v1/processor-plugins/enum/
8. Telegraf — *Override processor plugin*, adding/standardizing tags: https://docs.influxdata.com/telegraf/v1/processor-plugins/override/
9. Telegraf — *Common plugin options*, processor order and aggregator options: https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/
10. Telegraf — *Configure Telegraf*, input/output/processor and metric filtering: https://docs.influxdata.com/telegraf/v1/configuration/
