# Roles of Input, Processor, Aggregator, and Output in the Collection Flow

> **Chapter:** Collection with Telegraf. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains how four plugin groups collaborate in the Telegraf pipeline: **input** acquires and parses source data; **processor** transforms individual metrics; **aggregator** groups multiple metrics over a time window; **output** filters, serializes, and sends data to destinations. The focus is on understanding execution order, how data passes through stages, example configurations for metrics/sensors/events, and verifying results before sending into InfluxDB.

## 1. Objectives and Scope

Telegraf is not just a program that reads CPU and sends it to InfluxDB. It is an agent with a plugin pipeline, in which multiple data sources can pass through shared processing steps, producing both raw and aggregated data, and then be distributed to one or more destinations.

After this lesson, learners can:

1. Accurately describe the path of a metric through **input → processor → aggregator → second processor pass → output buffer → output**.
2. Distinguish between polling and service/listener inputs, and understand the role of parsers, timestamps, filters, and collection errors.
3. Choose processors for per-metric operations such as renaming, type conversion, adding tags, and normalizing values; know how to control execution order and avoid double processing.
4. Choose aggregators when a calculation requires multiple metrics within a window; understand `period`, `delay`, `grace`, grouping, and `drop_original`.
5. Configure outputs to send the right metric subset, serializer, batch, flush, and buffer; distinguish input errors, processing errors, aggregation errors, and write errors.
6. Practice a small CPU/sensor pipeline, observe data before/after each stage, and confirm data reaches InfluxDB.

**Lesson scope:** focuses on the responsibilities and coordination of the four plugin groups. Choosing between HTTP API, CLI, SDK, and Telegraf is a separate topic; this lesson does not go deep into general transport selection. Schema design, retention, alerting, and historical queries are also only mentioned when they directly affect the pipeline.

## 2. Pipeline Map: One Flow, Four Roles

~~~mermaid
flowchart TD
  A["Input plugins<br/>Acquire + parse"] --> B["Processor pass 1<br/>Transform each metric"]
  B --> C["Aggregator plugins<br/>Group by time window"]
  C --> D{"Which metrics continue?"}
  D -->|"Original metric"| G["Output filters"]
  D -->|"Aggregated metric"| E["Processor pass 2"]
  E --> G
  G --> H["Per-output buffer"]
  H --> I["Output plugins<br/>Serialize + write"]
  I --> J["InfluxDB / file / other destination"]
  J --> K["Response, retry, log, and verification"]
~~~

Telegraf applies a fixed sequence for enabled plugins:

1. Each **input** collects metrics and sends valid metrics into the pipeline.
2. **Processor pass 1** transforms metrics according to configuration and filters.
3. **Aggregator** receives matching metrics, holds them in a window, and emits aggregated metrics when the window closes.
4. By default, **only aggregated metrics** pass through processor pass 2; original metrics proceed to outputs after the first pass.
5. Each **output** applies its own filters, uses its own buffer, serializes, and sends batches to the destination.

Processors and aggregators are both optional. If neither is configured, metrics from inputs move directly to the output buffer. One Telegraf process can have multiple inputs, multiple processors, multiple aggregators, and multiple outputs; data from inputs passes through shared stages, then fans out to whichever outputs have matching filters.

**Questions to ask at each stage:** Which metrics are created? What changes? Does it have to wait for other data before it can be computed? Which destination needs the original or aggregated version? Can we prove the final points were written?

## 3. Telegraf Metric: The Unit of Data Flowing Through the Pipeline

Telegraf converts source data into a **metric** with the following main components:

| Component | Meaning | Example |
| --- | --- | --- |
| Measurement name | Metric group | `cpu`, `temperature`, `mqtt_consumer` |
| Tags | String labels for identification/grouping | `host=app-01`, `site=hn-01`, `sensor=th-07` |
| Fields | Measured values | `usage_idle=94.8`, `temperature_c=26.7`, `healthy=true` |
| Timestamp | Point in time attached to the metric | Unix timestamp of measurement or collection time |

An illustrative line protocol metric:

~~~text
temperature,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800000000000
~~~

The timestamp in the example is in nanoseconds and illustrates structure only; in practice, use a near-current timestamp with the right precision. Plugins can preserve the input-generated timestamp, round according to precision, or replace it with collection start/end depending on configuration.

Processors and aggregators do not process raw JSON arbitrarily: they operate on the **metric already created by the parser**. Therefore, when a field disappears, a data type is wrong, or a tag fails to appear, determine whether the error lies in the parser/input, processor filter, or output filter.

### 3.1. Metrics Can Be Created from Multiple Source Types

- **Polling source:** Telegraf queries the OS, API, or service on an interval and creates metrics.
- **Service source:** the plugin listens on MQTT, a socket, HTTP, or a message queue and emits metrics when data arrives.
- **Raw payload source:** the plugin reads a file/message/HTTP response and uses a `data_format` parser to convert the payload into metrics.
- **Synthetic/derived source:** a processor or aggregator creates new metrics from previous metrics.

An output can receive both original and derived metrics. Use clear naming/filters so dashboards know whether `cpu` is raw or `cpu_1m` is a summary.

## 4. Input Plugins: Acquire and Parse

### 4.1. Input Responsibilities

Input is the **entry point** of the pipeline. It determines:

- Which source to read: CPU, memory, disk, database, MQTT, HTTP, SNMP, file, or queue.
- Whether to collect on a schedule or receive data as it arrives.
- How to convert source data into measurement, tags, fields, and timestamp.
- Which metrics enter the pipeline via metric filters.

Input is not responsible for writing to InfluxDB; that is the output's job. Input should also not group samples over time on its own if that requirement belongs to an aggregator.

### 4.2. Polling Inputs and Service Inputs

| Input Type | How It Works | Example | What to Check |
| --- | --- | --- | --- |
| **Polling** | Telegraf invokes the plugin on the agent interval or a per-plugin interval | `inputs.cpu`, `inputs.mem`, `inputs.disk` | Sampling schedule, collection jitter, timeout, and errors when the source does not respond |
| **Service/listener** | Plugin receives data when events arrive without waiting for a collection interval | `inputs.mqtt_consumer`, `inputs.http_listener_v2`, `inputs.socket_listener` | Backlog, QoS/ack, producer rate, event timestamp, and connection loss |

With polling, `interval = "10s"` means attempting to collect metrics every 10 seconds. It does not guarantee every source responds in exactly 10 seconds or that timestamps match identically; consider call duration, jitter, plugin-specific interval, and machine clock.

With service inputs, metrics are emitted when messages arrive. Do not force timestamps to a too-coarse boundary if multiple events happen within that interval; metrics with the same identity and timestamp can be merged when written to InfluxDB.

### 4.3. Polling Example: CPU and Memory

~~~toml
[agent]
  interval = "10s"
  round_interval = true

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[inputs.mem]]
~~~

Both inputs run together in one agent. CPU can produce the `cpu` measurement with tags such as `cpu=cpu-total` and fields such as `usage_idle`, `usage_user`; memory produces the `mem` measurement with fields such as `used_percent`. Actual field structure depends on the plugin and OS and should be verified with test output for your exact Telegraf version.

### 4.4. Service Input Example: Receiving MQTT Messages

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt.example:1883"]
  topics = ["factory/+/temperature"]
  qos = 1
  client_id = "telegraf-factory"
  data_format = "json"
~~~

This example only illustrates how a service input subscribes to a topic and uses the JSON parser; concrete JSON payloads must be mapped to the right fields/tags using appropriate data format settings. Do not assume any JSON automatically becomes a measurement with a `sensor` tag as desired. Check whether messages have timestamps, whether numeric keys parse as numbers, and what source labels the topic can provide.

### 4.5. Parsers, Timestamps, and Filters on Inputs

For plugins reading raw data, `data_format` selects the parser. The parser defines how payloads map to metrics; a misconfiguration can turn numbers into strings, drop fields, or create unexpected measurements.

Common input options to watch:

- `interval`: polling cycle of the input; defaults to `[agent]` `interval`.
- `precision`: rounds input timestamps to the configured interval.
- `time_source`: `metric` keeps the metric's timestamp; `collection_start` or `collection_end` sets collection start/end time. Not used for service inputs.
- `collection_jitter` and `collection_offset`: spread or shift polling schedules to prevent many agents from sending requests simultaneously.
- Metric filters such as `namepass`, `namedrop`, `tagpass`, `tagdrop`: select which metrics enter the pipeline.

**Risk example:** if a service input receives multiple events within the same second but sets 1-second `precision`, timestamps may round to the same mark; if the measurement/tag set is also identical, point merging can happen on write. Do not round service input timestamps without understanding the consequences.

### 4.6. Input Filters: Dropping Metrics Before Processing

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  namepass = ["cpu"]
  fieldinclude = ["usage_idle", "usage_user", "usage_system"]
~~~

Input filters run after plugin collection. Metrics that do not pass the filter will not enter downstream processors/aggregators/outputs. This reduces data right at the start of the pipeline, but filtering the wrong field or measurement drops data before outputs ever have a chance to write it.

**When an input produces no metrics:** check whether the plugin initialized, source endpoint/credentials, topic subscription, parser, interval, logs, and filters. There is no need to investigate the InfluxDB output if metrics have not appeared at the input stage yet.

## 5. Processor Plugins: Transforming Each Metric

### 5.1. Processor Responsibilities

Processors operate **immediately on each metric passing through** and emit the transformed metric. They suit tasks that do not need to wait for multiple samples in a window:

- Standardize measurement, tag, and field names.
- Convert number/string/boolean types when sources return the wrong format.
- Add environment, site, region, or source tags.
- Map text statuses to codes.
- Compute or transform values on a single metric.
- Filter metrics by name, tag, or field.

A processor is not an aggregator: it does not buffer samples over a time period to compute windowed mean/max.

### 5.2. Renaming and Normalizing Metadata

For example, a source sends tag `hostname` and fields `lower` and `upper`; the contract requires tag `host` and fields `min` and `max`:

~~~toml
[[processors.rename]]
  [[processors.rename.replace]]
    tag = "hostname"
    dest = "host"

  [[processors.rename.replace]]
    field = "lower"
    dest = "min"

  [[processors.rename.replace]]
    field = "upper"
    dest = "max"
~~~

Add static tags to all matching metrics:

~~~toml
[[processors.override]]
  [processors.override.tags]
    environment = "production"
    region = "ap-southeast-1"
~~~

Added tags affect series/cardinality at the destination. Only add values useful for filtering/grouping; do not add request IDs or unique timestamps as tags for high-rate metrics.

### 5.3. Type Conversion and Value Mapping

A source may send numbers as strings. Use `converter` when the schema contract requires numbers:

~~~toml
[[processors.converter]]
  [processors.converter.fields]
    float = ["temperature_c"]
    integer = ["retry_count"]
~~~

If the `status` field has values `green`/`amber`/`red`, the `enum` processor can produce numeric codes:

~~~toml
[[processors.enum]]
  [[processors.enum.mapping]]
    fields = ["status"]
    dest = "status_code"
    [processors.enum.mapping.value_mappings]
      green = 1
      amber = 2
      red = 3
~~~

Keep the original `status` field if human readability is needed; `status_code` is useful for numeric comparisons or alerting. Verify output types and behavior when encountering values outside the mapping.

### 5.4. Conditional Transformations and Custom Logic

Processors can use metric filters to apply only to matching groups. For example, use the `regex` processor to normalize the `resp_code` tag into `2xx`/`4xx` buckets, bounding the number of tag values:

~~~toml
[[processors.regex]]
  namepass = ["nginx_requests"]

  [[processors.regex.tags]]
    key = "resp_code"
    pattern = "^2\\d\\d$"
    replacement = "2xx"
~~~

This snippet illustrates the `2xx` branch; mapping `4xx`/`5xx` requires corresponding mappings or another processor. For logic without a built-in plugin, `processors.starlark` can run small transformations; custom scripts must check that fields exist, have the expected type, and handle anomalous data.

### 5.5. Processor Ordering and Filters

Multiple processors execute in config appearance order; `order` can be set to make execution order explicit. When order matters, set `order` on **all** processors in the group.

Example: rename `hostname` to `host` first, then trim whitespace in `host`:

~~~toml
[[processors.rename]]
  order = 1
  [[processors.rename.replace]]
    tag = "hostname"
    dest = "host"

[[processors.strings]]
  order = 2
  [[processors.strings.trim]]
    tag = "host"
~~~

Processor filters determine which metrics are transformed; metrics not matching the filter pass through **unchanged**, and are not dropped from the pipeline. Distinguish this from input/output filters, where non-matching metrics can be dropped from ingestion or not sent to that output.

## 6. Aggregator Plugins: Grouping Metrics Over a Window

### 6.1. When Do You Need an Aggregator?

Aggregators fit when results depend on **multiple metrics observed over a time span**. For example:

- Compute per-minute min/max/mean CPU.
- Compute p50/p95/p99 latency quantiles over 30 seconds.
- Build a histogram of request counts across latency buckets.
- Keep the final value of each series within a window.
- Merge metrics sharing measurement, tag set, and timestamp into one multi-field metric.

Unlike processors, aggregators retain metrics in memory per window before emitting results. They do not replace query aggregation in InfluxDB; aggregators perform **preprocessing right at the agent**, while queries on the InfluxDB side can still aggregate per dashboard needs.

### 6.2. Period, Delay, and Grace

| Option | Meaning | Example and Consequence |
| --- | --- | --- |
| **period** | Aggregation window length | `1m` groups metrics over one minute |
| **delay** | Wait time before flushing the window so inputs on the same cycle finish emitting metrics | `2s` for polling sources taking a few seconds to complete |
| **grace** | Time to accept late metrics into the next aggregation period | `5s` can allow a window for delayed metrics; not an unlimited backfill mechanism |
| **drop_original** | Whether to drop original metrics after aggregation | `false` keeps both raw and aggregated; `true` emits only aggregated |

Per currently documented defaults, `period` is `30s`, `delay` is `100ms`, `grace` is `0s`, and `drop_original` is `false`. For real systems, set values explicitly instead of relying on defaults, since plugins/versions may change and source cadences differ.

Aggregators only group metrics whose timestamps fall within the current period; metrics older than `period` are not placed into the open window. `delay` gives inputs on the same interval time to emit metrics; `grace` covers late-arriving metrics within the configured window. If sources have large late arrivals, consider queueing/backfill or storage-tier processing instead of extending `grace` indefinitely.

### 6.3. Grouping and `taginclude`

By default, an aggregator produces results for each **measurement + field + tag set** combination it receives. If CPU has `host` and `cpu` tags, each host/cpu has its own aggregated series. Use `taginclude` to keep only the tags needed for grouping:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  taginclude = ["host"]
  stats = ["min", "max", "mean"]
~~~

Removing the `sensor` tag from grouping can combine multiple sensors into one group; this is only valid when the goal is overall statistics. Do not strip source-identifying labels if users need per-device dashboards.

### 6.4. Basic Statistics: Min, Max, Mean

Example per-minute CPU aggregation:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  delay = "2s"
  grace = "5s"
  namepass = ["cpu"]
  name_override = "cpu_1m"
  stats = ["min", "max", "mean"]
  drop_original = false
~~~

If the input sends the `usage_idle` field, the aggregator can generate fields such as `usage_idle_min`, `usage_idle_max`, and `usage_idle_mean`. Since `drop_original=false`, the raw `cpu` metric still flows to outputs; the aggregated metric named `cpu_1m` is also emitted. To store only summaries, set `drop_original=true`; original 10-second data then will not reach outputs via that branch.

### 6.5. Quantiles and Histograms

For latency, mean does not reflect the tail well. The `quantile` aggregator can compute p50/p95/p99 values:

~~~toml
[[aggregators.quantile]]
  period = "1m"
  namepass = ["http_response"]
  quantiles = [0.50, 0.95, 0.99]
  drop_original = false
~~~

The default t-digest algorithm estimates quantiles efficiently for many samples; exact algorithms such as R7/R8 can be more accurate on small sets but consume more memory. When comparing results with other systems, document the algorithm and window alignment.

The `histogram` aggregator counts values into buckets:

~~~toml
[[aggregators.histogram]]
  period = "1m"
  namepass = ["http_response"]
  [[aggregators.histogram.config]]
    buckets = [0.0, 10.0, 50.0, 100.0]
    measurement_name = "http_response"
    fields = ["latency_ms"]
~~~

Histograms are useful for understanding latency distributions; choose buckets matching your units and SLOs. Do not sum histogram bucket counts as if they were independent raw samples without understanding cumulative histogram semantics.

### 6.6. Final and Merge

The **final aggregator** emits the last value of a series in each period or when the series stops reporting, depending on `output_strategy`:

~~~toml
[[aggregators.final]]
  period = "1m"
  output_strategy = "periodic"
  keep_original_field_names = true
  namepass = ["job_status"]
  drop_original = true
~~~

This fits downsampling the final status of batch jobs, but does not replace event logs: intermediate states can be dropped when keeping only the final one.

The **merge aggregator** combines metrics with the same measurement, tag set, and timestamp into one metric with multiple fields:

~~~toml
[[aggregators.merge]]
  round_timestamp_to = "1s"
  namepass = ["cpu"]
  drop_original = true
~~~

Example before merge:

~~~text
cpu,host=node1 usage_time=42 1709572232000000000
cpu,host=node1 idle_time=42 1709572232000000000
~~~

After merge:

~~~text
cpu,host=node1 usage_time=42,idle_time=42 1709572232000000000
~~~

Timestamp rounding can merge metrics arriving slightly apart, but can also combine genuinely distinct measurements. Use it only when timestamps are compatibly defined and merging makes sense.

## 7. Processor Ordering Around Aggregators: Subtle Bugs

When at least one aggregator is present, the Telegraf pipeline by default creates **processor stages before and after aggregators**:

1. Processor pass 1 runs on original metrics.
2. The aggregator receives processor-transformed metrics and produces aggregated metrics.
3. Aggregated metrics pass through processor pass 2.
4. Original metrics that completed pass 1 continue to outputs without running processors again.

This is useful if you want to rename aggregated fields after computation; however, it can cause bugs if a processor is not idempotent.

### 7.1. Double-Scaling Example

Suppose a processor multiplies a field by 10, and the input is 5:

| Step | Value |
| --- | ---: |
| Input | 5 |
| Processor pass 1 | 50 |
| Window aggregator mean | 50 |
| Processor pass 2 (same scaling) | 500 |

The raw metric going to outputs has value 50; the aggregated metric becomes 500. This is hard to spot because raw looks correct while only summaries are wrong.

### 7.2. Explicitly Choose Which Processor Passes Run

In agent configuration, there are two options:

~~~toml
[agent]
  skip_processors_before_aggregators = false
  skip_processors_after_aggregators = true
~~~

The example above runs processors **only before aggregators**, fitting cases where raw data must be normalized before computing summaries and aggregated metrics should not be transformed again.

To run processors only after aggregators, set `skip_processors_before_aggregators = true`. To run both passes, set `skip_processors_after_aggregators = false` and ensure processors can run repeatedly without corrupting results.

Current Telegraf documentation notes that the default of `skip_processors_after_aggregators` is planned to change to `true` in 1.40; to avoid differences across versions, **explicitly declare both options according to intent**, rather than relying on defaults.

Another option is setting metric filters so aggregates bypass unsuitable processors, or renaming aggregates with `name_override` and using `namedrop`/`namepass` for control. Custom Starlark processors should be idempotent if they might run on both raw and aggregated metrics.

## 8. Output Plugins: Filter, Buffer, Serialize, and Write

### 8.1. Output Responsibilities

Output is the **exit point** of the pipeline. Each output:

- Receives metrics from prior stages and applies its own metric filters.
- Converts metrics into the format understood by the destination, usually via a serializer.
- Batches metrics according to batch size and flush interval.
- Sends to InfluxDB, files, message queues, or other services.
- Maintains its own buffer and retries failed writes per Telegraf/plugin mechanics.

One Telegraf process can have multiple outputs. For example, one output writes raw metrics to bucket `iot_raw`, another writes aggregates to bucket `iot_5m`, and a file output writes debug copies. Output filters determine which subset each destination receives; there is no need to run two Telegraf processes just to route different metrics if one pipeline suffices.

### 8.2. Output Example for InfluxDB OSS 2.x

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "iot_raw"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "10s"
~~~

This output sends matching metrics to bucket `iot_raw`. The token should only have write permission for the required bucket; if another output needs to write to a summary bucket, create a separate output instance with its own filter and bucket.

### 8.3. Output Example for InfluxDB 3 Core

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  database = "iot_raw"
  metric_batch_size = 10000
  metric_buffer_limit = 100000
  flush_interval = "10s"
~~~

This is the native v3 output; the Telegraf/plugin version must support it. InfluxDB 1.x typically uses `outputs.influxdb` with `database`; OSS 2.x uses `outputs.influxdb_v2` with `organization`/`bucket`; 3 Core uses `outputs.influxdb_v3` with `database` or an appropriate compatibility output. Output configuration must match the actual destination, not just swap the URL.

### 8.4. Two Outputs to Separate Raw and Aggregated Metrics

Suppose the aggregator renames summaries to `cpu_1m` and keeps original metric `cpu`. Two outputs can use separate filters:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "ops_raw"
  namepass = ["cpu", "mem"]

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "ops_1m"
  namepass = ["cpu_1m", "mem_1m"]
~~~

Each output receives a different metric set. If the aggregator keeps the original measurement name, distinguish raw/aggregate via `name_override`, tags, or appropriate filters; otherwise, the same measurement can land in the wrong bucket.

### 8.5. Batch, Flush, and Buffer

Important output options:

| Option | Meaning | Impact |
| --- | --- | --- |
| `metric_batch_size` | Maximum metrics per write | Too small increases overhead; too large increases memory and heavy-request risk |
| `flush_interval` | Maximum interval between flushes | Short reduces latency but increases request count |
| `flush_jitter` | Spreads flush timestamps | Prevents many agents from pushing load simultaneously |
| `metric_buffer_limit` | Maximum unsent metrics in an output's buffer | Limits outage tolerance |
| `data_format` | Serializer for outputs supporting serialization | Must match destination format |

Each output has **its own buffer**. When a destination is unreachable, metrics accumulate up to `metric_buffer_limit` and Telegraf retries on the next flush.

With `buffer_strategy = "memory"` (default), the buffer resides only in RAM; when full, Telegraf drops the oldest metrics to make room for new ones, and buffered data is lost if the agent stops. With `buffer_strategy = "disk"`, each output writes its buffer to a WAL in `buffer_directory` and removes entries after successful writes; per current documentation, Telegraf does not automatically cap buffer file disk usage, so disk space must be monitored.

~~~toml
[agent]
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "10s"
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
~~~

The `buffer_directory` path must exist and Telegraf must have write permission. Choose disk buffering when better restart/outage resilience is needed, while still managing disk capacity, permissions, and proper backup/cleanup; it does not automatically provide business-level exactly-once guarantees.

### 8.6. Output Filters and Serializers

Output filters run before sending. Different outputs can use their own `namepass`/`namedrop`/`tagpass`/`fieldinclude`. A metric filtered out of output A can still be received by output B if it matches B's filter.

For outputs supporting serializers, `data_format` determines the outgoing format, such as line protocol, JSON, or CSV depending on the plugin. Check:

- Are numeric/boolean/string fields serialized with the right types?
- Does the timestamp preserve the right precision?
- Are tags properly escaped and complete?
- Do measurement/field names after aggregation match the destination schema?

## 9. Combined Configuration: Input → Processor → Aggregator → Output

The following example collects CPU, adds an environment tag, renames a field, computes 1-minute statistics, and writes both raw and summary metrics to two **InfluxDB OSS 2.x** buckets. Run on Telegraf with the corresponding plugins and pre-created buckets/tokens.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  skip_processors_before_aggregators = false
  skip_processors_after_aggregators = true

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[processors.override]]
  [processors.override.tags]
    environment = "production"

[[processors.rename]]
  order = 2
  [[processors.rename.replace]]
    field = "usage_idle"
    dest = "idle_pct"

[[aggregators.basicstats]]
  period = "1m"
  delay = "2s"
  grace = "5s"
  namepass = ["cpu"]
  name_override = "cpu_1m"
  taginclude = ["host", "cpu", "environment"]
  stats = ["min", "max", "mean"]
  drop_original = false

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "ops_raw"
  namepass = ["cpu"]

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "ops_1m"
  namepass = ["cpu_1m"]
~~~

### 9.1. Reading the Configuration Along the Flow

1. CPU input collects metrics every 10 seconds.
2. Processor `override` adds tag `environment=production`.
3. Processor `rename` renames `usage_idle` to `idle_pct`.
4. Aggregator `basicstats` groups `cpu` metrics over a 1-minute window, producing min/max/mean and overriding the measurement name to `cpu_1m`.
5. `drop_original=false` keeps raw `cpu` for the raw output while sending `cpu_1m` summaries to the summary output.
6. `skip_processors_after_aggregators=true` ensures aggregates are not renamed again by processors.
7. Two output filters separate measurements and write to separate buckets.

In practice, the CPU measurement may contain many fields besides `usage_idle`; this example config only renames `usage_idle`, leaving other fields unchanged. The aggregator can generate stats for numeric fields it receives matching the config; inspect actual output before treating this as a complete schema contract.

### 9.2. If You Only Want to Store Summaries

Set:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  stats = ["min", "max", "mean"]
  drop_original = true
~~~

Raw metrics are then dropped from the pipeline by the aggregator; only aggregates reach outputs. Ensure no other output expects raw metrics. If raw data is still needed for incident investigation, keep `drop_original=false` and route raw metrics to a bucket with suitable retention.

## 10. Metric Filters Across Four Plugin Types: Same Syntax, Different Position

Telegraf allows multiple plugin types to use metric filters, but filter semantics depend on placement:

| Plugin | When Does the Filter Run? | What Happens to Non-Matching Metrics? |
| --- | --- | --- |
| **Input** | After the input collects/parses | Do not enter the pipeline |
| **Processor** | Before the metric enters the processor | Bypass the processor, continuing unchanged |
| **Aggregator** | Before the metric enters the aggregator | Not aggregated by that plugin, but continue through the pipeline |
| **Output** | Before the output sends the metric | Not sent to that output; may still reach other outputs |

Common filters:

- **namepass/namedrop:** include or exclude measurements by name.
- **tagpass/tagdrop:** include or exclude by tag key/value.
- **fieldinclude/fieldexclude:** keep or drop specific fields.
- **taginclude/tagexclude:** keep or drop tags in a metric; on aggregators, `taginclude` also affects how aggregate groups are formed.

Example where a processor normalizes only `temperature` metrics while `cpu` metrics continue unchanged:

~~~toml
[[processors.converter]]
  namepass = ["temperature"]
  [processors.converter.fields]
    float = ["value"]
~~~

Example where an output receives only summaries:

~~~toml
[[outputs.file]]
  files = ["./summary.lp"]
  data_format = "influx"
  namepass = ["cpu_1m", "mem_1m"]
~~~

Do not confuse **bypassing a processor** with **dropping a metric**. If a metric bypasses a processor, it can still be written by outputs; if it fails an input filter or output filter, it can be completely excluded from that branch.

## 11. Lab: Observing Metrics Before and After Each Stage

The goal is to use a simple CPU source to demonstrate the roles of all four plugins. The lab writes only to a local file; once you understand the pipeline, you can replace the file output with InfluxDB in a test environment.

### Step 1. Create the Lab Configuration

Save the configuration as **telegraf-pipeline-lab.conf**. This is a standalone configuration file with a single `[agent]` table:

~~~toml
[agent]
  interval = "5s"
  round_interval = true
  flush_interval = "5s"
  metric_batch_size = 100
  metric_buffer_limit = 1000
  skip_processors_before_aggregators = false
  skip_processors_after_aggregators = true

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[processors.override]]
  [processors.override.tags]
    lab = "pipeline"

[[processors.rename]]
  order = 2
  [[processors.rename.replace]]
    field = "usage_idle"
    dest = "idle_pct"

[[aggregators.basicstats]]
  period = "15s"
  delay = "1s"
  grace = "2s"
  namepass = ["cpu"]
  name_override = "cpu_15s"
  stats = ["min", "max", "mean"]
  drop_original = false

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  namepass = ["cpu", "cpu_15s"]
~~~

Before running, verify Telegraf has the CPU input, `basicstats` aggregator, and file output plugins installed. Configuration may require permissions to read CPU stats depending on platform. The `stdout` output lets you inspect line protocol without needing tokens/databases.

### Step 2. Verify Input

~~~bash
telegraf --config telegraf-pipeline-lab.conf --test
~~~

Observe which tags/fields the `cpu` metric has and what the timestamp looks like. If `usage_idle` does not appear on your current platform, adjust the field name in the processor to match the real metric. Test mode is useful for inspecting inputs and ingested data; it does not replace testing a complete aggregator window.

### Step 3. Run the Pipeline Long Enough

~~~bash
telegraf --config telegraf-pipeline-lab.conf
~~~

Let the agent run for at least 45–60 seconds and then stop it via graceful shutdown. `stdout` output will show:

- Original metric measurement `cpu`, tag `lab=pipeline`, field `idle_pct` after the processor.
- Aggregated metric measurement `cpu_15s`, with corresponding min/max/mean fields.
- Timestamps and tag groups of metrics emitted in each window.

Since `drop_original=false`, both raw and aggregated metrics appear. If you only see `cpu`, check whether the agent ran long enough for `period`, the aggregator `namepass`, and the flush interval. If you only see `cpu_15s`, check output filters and `drop_original`.

### Step 4. Read Back and Compare Results

For each 15-second window:

1. Take the `idle_pct` values of the raw metrics inside the window.
2. Manually calculate min, max, and mean.
3. Compare against `idle_pct_min`, `idle_pct_max`, and `idle_pct_mean` of `cpu_15s`.
4. Verify the aggregator only groups matching tag groups; if `host`/`cpu` differ, results must stay in separate groups.

CPU changes over time so there is no fixed expected value to match; what matters is that the aggregate equals the calculation over the actual raw set within that window.

### Step 5. Test Controlled Faults One by One

| Lab Change | Symptom to Observe | Stage to Investigate |
| --- | --- | --- |
| Change `namepass` `cpu` to `mem` | No CPU metrics enter the aggregator | Aggregator filter |
| Change field `usage_idle` to a non-existent name | Processor does not rename field; aggregate lacks expected field | Input schema/processor |
| Set `drop_original=true` | Raw `cpu` no longer appears in output | Aggregator |
| Set output `namepass` to `cpu_15s` only | Raw disappears even though aggregator still emits it | Output filter |
| Increase `period` to `5m` but run only 1 minute | No completed window aggregate yet | Aggregator/window lifecycle |
| Stop file output or write to an unwritable path | Metrics are generated but output reports errors | Output plugin/permission |

Do not modify multiple stages at once; change one option and re-run to isolate the cause.

## 12. Extended Lab: Sending the Pipeline to InfluxDB

Once the `stdout` pipeline is verified, replace the file output with the output matching your InfluxDB version. Example for **OSS 2.x**:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "telegraf_lab"
  namepass = ["cpu", "cpu_15s"]
~~~

Or **InfluxDB 3 Core** with the native v3 plugin:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  database = "telegraf_lab"
  namepass = ["cpu", "cpu_15s"]
~~~

Replace the secret reference using an appropriate secret store or environment variable mechanism; never commit tokens. If an output receives both raw and aggregated metrics in the same database/bucket, queries must filter measurement `cpu` or `cpu_15s` to compare them.

**Read back on InfluxDB OSS 2.x with Flux:**

~~~flux
from(bucket: "telegraf_lab")
  |> range(start: -10m)
  |> filter(fn: (r) =>
    (r._measurement == "cpu" or r._measurement == "cpu_15s") and
    r.lab == "pipeline"
  )
  |> sort(columns: ["_time"])
~~~

**Read back on InfluxDB 3 Core with SQL:**

~~~sql
SELECT time, lab, idle_pct, idle_pct_min, idle_pct_max, idle_pct_mean
FROM cpu_15s
WHERE time >= now() - INTERVAL '10 minutes'
ORDER BY time DESC
LIMIT 20;
~~~

The example query uses field names created by the rename/aggregator configuration; inspect the actual raw schema if the plugin exposes other fields or if the version alters aggregate naming. InfluxDB 1.x uses InfluxQL and the v1 output plugin; do not run Flux/SQL against a 1.x branch.

## 13. Diagnosing the Pipeline by Symptom

| Symptom | Common Causes | Order of Inspection |
| --- | --- | --- |
| No metrics | Input not running, missing source permissions, parser error, filter dropped everything | Startup/input log → plugin config → `--test` → filters |
| Input has metrics but wrong fields | Parser mapping error, `data_format` mismatch, missing type conversion | Input output, raw payload, converter processor |
| Metrics disappear after processor | Custom processor returns nil/drops, plugin filter mismatch, or processor error | Temporarily remove processor in lab; check logs and filters |
| Raw exists but no aggregates | `period` not elapsed, timestamp out of window, wrong aggregator `namepass`, unexpected tag grouping | Check `period`/`delay`/`grace`, input timestamps, and filters |
| Aggregate is 10x/100x too large | Processor ran two passes or repeated scaling formula | Check `skip_processors_after_aggregators`, processor order/filter |
| Aggregate merges multiple hosts/sensors | `taginclude` dropped distinguishing tags | Check grouping and retained tag list |
| Raw disappears after enabling aggregator | `drop_original=true` | Decide whether raw or summary is needed, adjust `drop_original` |
| Output A succeeds but B does not | Per-output filters, permissions, or buffer | Inspect `namepass`/`tagpass`, credentials, logs, and individual buffer |
| Telegraf runs but InfluxDB has no points | Output URL/token/org/bucket/database, write error, timeout | Output logs, test permissions, query the right time range |
| Data lost after restart | Memory buffer unflushed or abrupt process stop | Check `buffer_strategy`, disk WAL, shutdown/flush |
| Disk fills when target server stops | Disk buffer has no automatic size cap | Monitor `buffer_directory`, disk alerts, and backpressure |

### 13.1. Log Layering

When increasing log verbosity, do so in a test environment first. Debug/trace logs may contain payloads or sensitive data depending on the plugin; do not leave them on long-term without retention limits and access controls. Each plugin can use `alias` to distinguish instances in logs:

~~~toml
[[inputs.cpu]]
  alias = "host_cpu"

[[outputs.influxdb_v3]]
  alias = "write_ops_metrics"
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  database = "ops_metrics"
~~~

`alias` helps identify which plugin instance is failing when a config contains multiple instances of the same type.

## 14. Operational Rules and Maintainable Pipeline Design

1. **Keep the pipeline readable:** group config by input, processor, aggregator, and output; use `alias` for plugins of the same type.
2. **Reduce metrics at the right layer:** input filters drop data early; processor filters scope transformations; aggregator filters select data to compute; output filters route to destinations.
3. **Normalize before aggregating:** measurement names, units, field types, and tags must be consistent before windowing.
4. **Do not aggregate too early:** if raw investigation is needed, keep original data or send raw metrics to a separate output.
5. **Size windows intentionally:** `period` must match input cadence; `delay`/`grace` must fit latency and late arrivals; do not default every source to one minute.
6. **Control processor passes:** explicitly declare `skip_processors_before_aggregators` and `skip_processors_after_aggregators` according to intent.
7. **Manage outputs independently:** each output has its own buffer, filters, token, and retries; do not let one destination failure obscure another.
8. **Monitor buffers and queues:** memory buffers can drop oldest metrics when full; disk buffers require capacity monitoring.
9. **Test configs before rollout:** verify config parsing, `--test`, run the windowed pipeline, then query readback.
10. **Version pinning:** record exact Telegraf and InfluxDB versions, because plugins, defaults, and output support can differ across releases.

## 15. Pre-Production Pipeline Checklist

- [ ] Each input has a clear source, schedule or trigger, parser, and timestamp.
- [ ] Input filters do not accidentally drop required measurements/tags/fields.
- [ ] Processors have a specific purpose, clear ordering, correct type handling, and filters.
- [ ] Decided whether processors run before, after, or on both sides of aggregators.
- [ ] Aggregators have appropriate `period`, `delay`, `grace`, grouping, and `drop_original`.
- [ ] Verified raw and aggregated metrics are not mis-grouped by tags.
- [ ] Output filters route raw/summary metrics to the right destinations.
- [ ] Output serializer, batch size, flush interval, and buffer limit are configured.
- [ ] Buffer strategy fits restart/outage requirements; disk buffers have capacity alerts.
- [ ] Tokens and secrets are securely managed with write permissions scoped to target buckets/databases.
- [ ] Tested input, processor, aggregator, and output independently in lab.
- [ ] Performed readback and compared aggregates against sample raw data.
- [ ] Measured points/s, output latency, retries, queue depth, and plugin errors under representative load.

## 16. Self-Check Questions

1. How does **input** differ from **output**? Input acquires and parses metrics; output filters, serializes, buffers, and writes metrics to destinations.
2. When a metric does not match a processor filter, is it deleted? No; it bypasses the processor and continues unchanged.
3. When an aggregator has `drop_original=false`, what can outputs receive? Both original and aggregated metrics if filters allow.
4. Why can a processor run twice? Because Telegraf has processor stages before and after aggregators; the second pass processes aggregates.
5. When should you use a processor instead of an aggregator? Use a processor when transforming only the current metric; use an aggregator when the result needs multiple metrics across a window.
6. Why does `period=1m` not guarantee 12 samples per minute if the input runs every 5 seconds? The input could error, run late, be dropped by a filter, or the source may not emit enough; the aggregator only groups what it receives.
7. If output A errors, can output B still write? Yes; each output has its own filters and buffer, and per-instance logs should be checked.
8. Why does a disk buffer require capacity monitoring? Telegraf writes a WAL per output and does not automatically cap buffer file disk usage per current documentation.
9. If summaries are 10x higher than raw, which layer should be checked? The second processor pass and non-idempotent transformations.
10. Does `--test` prove aggregators completed a window and InfluxDB received data? No; you must run the pipeline long enough, inspect output, and query readback.

## 17. References

- [The Telegraf data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): ordering of input, processor, aggregator, second processor pass, buffer, and output.
- [Transform data with aggregator and processor plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/aggregator_processor/): distinguishing processors/aggregators, examples for rename/converter/override/basicstats/quantile/histogram/merge, and two-pass processor behavior.
- [Common Telegraf plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/): `interval`, `time_source`, `period`, `delay`, `grace`, `drop_original`, `order`, batch, and buffer.
- [Configure Telegraf](https://docs.influxdata.com/telegraf/v1/configuration/): TOML structure, agent, plugin instances, filters, and secret stores.
- [Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/): `data_format`, parsers, tag/field mapping, and timestamps.
- [Telegraf input plugins](https://docs.influxdata.com/telegraf/v1/input-plugins/): collection sources and input options.
- [Telegraf processor plugins](https://docs.influxdata.com/telegraf/v1/processor-plugins/): list of metric transformation plugins.
- [Telegraf aggregator plugins](https://docs.influxdata.com/telegraf/v1/aggregator-plugins/): list of aggregation plugins.
- [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/output-plugins/): write destinations and output options.
- [Telegraf commands](https://docs.influxdata.com/telegraf/v1/commands/): `--test`, `--once`, `--config`, and verification commands.

**Key takeaway:** inputs determine **which metrics are collected and parsed**; processors determine **how a single metric is normalized/transformed**; aggregators determine **which metrics in a window become which statistics**; outputs determine **which metrics go to which destinations, with which batching and buffering**. When responsibility boundaries and pipeline order are clearly understood, diagnosing missing data, wrong aggregates, or output errors becomes evidence-based rather than guesswork.
