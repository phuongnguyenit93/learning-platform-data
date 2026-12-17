# Configuring Collection Interval, Flush Interval, Batch Size, and Buffer

> **Chapter:** Collection with Telegraf  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Tuning input plugin collection schedules, output plugin flush schedules, batch sizes, and buffer capacities to balance latency, throughput, agent resources, and outage resilience when sending metrics, sensors, and events to InfluxDB. Output examples distinguish between InfluxDB OSS 2.x and InfluxDB 3 Core.

## 1. The Problem: Collecting Fast Does Not Mean Sending Fast

A cluster of 300 servers runs Telegraf, each collecting CPU and memory every 10 seconds. If every agent collects at the exact same instant and sends requests simultaneously, InfluxDB can hit periodic load spikes. If flush intervals are too long, dashboards update slowly. If batches are too small, request counts rise; if buffers are too small, a brief disconnect drops queued metrics. If buffers are too large, Telegraf itself consumes excessive RAM or disk space.

To tune properly, separate four mechanisms:

1. **Collection interval:** how often polling input plugins gather data.
2. **Flush interval:** how often output plugins push buffered data.
3. **Metric batch size:** maximum Telegraf metrics per output write.
4. **Metric buffer limit / buffer strategy:** how many unsent metrics are retained and whether they reside in RAM or on disk.

These mechanisms interact, yet they are **not a single timer**. Inputs can collect every 5 seconds while outputs flush every 10 seconds; a batch can flush early once full before the flush timer fires; a failing output can grow its own buffer while another output stays healthy.

After this lesson, learners can:

- Configure **interval**, **round_interval**, **collection_jitter**, and **collection_offset**.
- Distinguish **flush_interval**, **flush_jitter**, and per-output flush overrides.
- Estimate metric generation rate, time to fill a batch, and how long a buffer survives a destination outage.
- Size **metric_batch_size** and **metric_buffer_limit** for throughput, latency, and RAM/disk budgets.
- Understand differences between **memory** and **disk** buffers, including risks when buffers fill or disks run out of space.
- Validate configs with **telegraf --test**, test the write path in one-shot mode, and verify data in InfluxDB.
- Explain why identical agent configs may need tuning across single hosts, large fleets, and event inputs.

## 2. Viewing the Entire Path of a Metric

~~~mermaid
flowchart LR
    A["Input plugins<br/>interval / collection jitter"] --> B["Telegraf metrics"]
    B --> C["Processors / aggregators<br/>(optional)"]
    C --> D["Per-output buffer"]
    D --> E["Output plugin<br/>batch size / flush interval"]
    E --> F["InfluxDB endpoint"]
    E -->|Write error| D
~~~

**Input plugins** gather or receive data. Polling inputs run on collection intervals; service inputs emit metrics upon arrival, such as messages or events. Processors/aggregators may transform or group data. Afterward, each output maintains **its own buffer**, applies its own filters, and ships batches to its destination.

| Component | Controls | Operational Question |
| --- | --- | --- |
| Input scheduling | **interval**, **round_interval**, **collection_jitter**, **collection_offset** | When is data gathered and do agents bunch up simultaneously? |
| Output scheduling | **flush_interval**, **flush_jitter** | How long does data wait at most before sending? |
| Batch | **metric_batch_size** | How many metrics at most per write? |
| Buffer | **metric_buffer_limit**, **buffer_strategy**, **buffer_directory** | How much data can the agent hold—and where—if the target stops accepting writes? |
| Plugin override | Common options on individual inputs/outputs | Does a specific plugin need a schedule different from the agent default? |

A **Telegraf metric** is one data object containing measurement, tags, fields, and timestamp. A single metric can carry multiple fields; hence, two fields inside one metric **are not counted as two metrics** for batch/buffer sizing. Keep this distinction clear before multiplying sensors by field counts.

## 3. Collection Interval: When Do Inputs Gather Data?

### 3.1. Interval: Default Polling Cadence

In the agent config section, **interval** sets the default cadence for polling input plugins. Example:

~~~toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]
~~~

Telegraf instructs both inputs above to collect every 10 seconds unless an input sets an override. Short **intervals** deliver fresher data at the cost of more OS/API calls, more metrics, and higher write load. Long **intervals** reduce overhead but can miss short spikes or make dashboards look coarser.

Some plugins support a per-plugin **interval**:

~~~toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.disk]]
  interval = "60s"
~~~

Here CPU samples on the global 10-second schedule, while disk is checked every 60 seconds. Common input options allow overrides; verify the specific plugin supports it and what its collection semantics mean. Not all inputs are polling inputs.

### 3.2. Round Interval: Aligning to Clock Boundaries

With **round_interval = true**, Telegraf aligns collection times to multiples of **interval**. For **interval = "10s"**, collections align to **:00, :10, :20, :30...** instead of drifting relative to process startup time.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
~~~

Benefits:

- Metrics from multiple hosts share closely aligned timestamps, easing comparison.
- Predictable polling times simplify log correlation.
- Eliminates schedule skew caused by agents starting at different times.

Note: aligning schedules does not automatically spread load. If hundreds of agents use **round_interval = true** without jitter, they may hit APIs and databases simultaneously at every 10-second boundary.

### 3.3. Collection Jitter: Randomizing Polling Times

**collection_jitter** adds a random delay before an input collects, avoiding many agents or plugins querying resources at the exact same instant.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  collection_jitter = "2s"
~~~

If the scheduled mark is **:00**, each input waits a random duration inside the jitter window before reading data. Jitter dampens **thundering herd** effects on monitored hosts, device APIs, or control systems.

Jitter is an **intentional delay**, not a fixed increase to the collection interval. Setting it too large relative to the interval spreads timestamps noticeably; evaluate freshness requirements accordingly.

It can be overridden per input:

~~~toml
[agent]
  interval = "10s"
  collection_jitter = "2s"

[[inputs.disk]]
  interval = "60s"
  collection_jitter = "5s"
~~~

### 3.4. Collection Offset: Shifting the Schedule by a Fixed Amount

**collection_offset** is an agent-level setting shifting the agent's collection schedule by a fixed offset. It helps stagger agent groups onto distinct phases instead of polling the entire fleet together.

For instance, one agent/host group can be shifted relative to another:

~~~toml
[agent]
  interval = "60s"
  collection_offset = "15s"
~~~

The example shifts polling by 15 seconds. Offset is a deterministic phase shift; jitter is a random delay. Use offset for predictable staggering across agent groups, and jitter to smooth synchronized bursts. To tune a single input individually, override **interval** or **collection_jitter** where supported; do not put **collection_offset** inside an input block.

### 3.5. Polling Inputs and Service Inputs Are Not Alike

Polling inputs like CPU, memory, and disk run on **interval**. Service inputs like listeners receiving events/messages emit metrics when data arrives, without waiting for a polling tick.

Therefore, **interval = "10s"** does not mean service input events are batched strictly once every 10 seconds. Service inputs can emit continuously; output batch/flush settings control when those metrics ship.

If timestamp-rounding `precision` is applied to service inputs, multiple events arriving within the same boundary can collide on identical timestamps at the target. Never alter precision just to trim digits without checking point identity.

## 4. Flush Interval: When Do Outputs Send Data?

### 4.1. Flush Interval: Maximum Wait Between Flushes

**flush_interval** sets the default cadence at which output plugins send queued metrics. Example:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
~~~

With 10-second polling and 10-second flushing, a collected batch generally ships on the next flush. **flush_interval** does not trigger inputs; it controls output buffer flushing.

Telegraf may flush sooner once a batch fills up. Do not interpret **flush_interval = "10s"** as guaranteeing every write happens strictly 10 seconds apart.

For polling inputs, avoid setting **flush_interval** shorter than the collection interval without good reason: outputs may execute tiny or empty flushes. Service inputs emit on event arrival, so size flush behavior around actual event rates rather than comparing two timers alone.

### 4.2. Flush Jitter: Spreading Write Timestamps

When many agents flush together, InfluxDB can suffer periodic write spikes. **flush_jitter** adds random delay to flushes to flatten load.

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "5s"
~~~

Per Telegraf documentation examples, **flush_interval = "10s"** with **flush_jitter = "5s"** spreads flushes across roughly **10–15 seconds**. Jitter helps large fleets, particularly when agents deploy or restart together.

In exchange, metrics sit in buffers slightly longer before sending. If near-real-time alerting is required, factor jitter into your latency budget.

### 4.3. Overriding Flush Per Output

Each output can define its own flush schedule independently of the agent default:

~~~toml
[agent]
  flush_interval = "10s"
  flush_jitter = "2s"

[[outputs.influxdb_v2]]
  urls = ["http://influxdb-v2:8086"]
  token = "REPLACE_WITH_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "system_metrics"

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  flush_interval = "30s"
  flush_jitter = "0s"
~~~

The InfluxDB output uses the 10s default and 2s jitter; the file output overrides flush to 30 seconds. Each output receives only metrics passing its filters, with buffers managed separately.

Never shrink `flush_interval` just to make dashboards "feel faster": if an input produces metrics once every 60 seconds, flushing every second mostly checks empty buffers or sends tiny batches.

## 5. Batching: Maximum Metrics per Write

### 5.1. Metric Batch Size Is an Upper Bound per Write

~~~toml
[agent]
  metric_batch_size = 1000
~~~

Telegraf sends metrics to outputs in batches **not exceeding 1,000 metrics**. Full batches can ship ahead of the periodic flush timer.

**Batch size is not a field count, sensor line count, or fixed byte size.** One metric with multiple fields still counts as one Telegraf metric. Actual payload bytes depend on measurement name, tags, field count, data types, and serializer.

Example:

~~~text
# One Telegraf metric with two fields:
environment,device=s-17 temperature_c=26.4,humidity_pct=61.2
~~~

This metric has two fields yet counts as one metric. If 300 sensors each emit one such metric every 10 seconds, the rate is 30 metrics/sec, not 60.

### 5.2. Large Batches vs. Small Batches

| Setting | Benefits | Trade-offs |
| --- | --- | --- |
| Small batch | Low wait latency for batch assembly; small request payloads | More requests; higher HTTP/TLS and processing overhead |
| Large batch | Fewer output calls; better throughput utilization | Can raise fill latency, payload/RAM footprint, and retry volume per batch |
| Moderate batch | Balances throughput and latency | Must be validated against real metric sizes |

**metric_batch_size** can be overridden per output:

~~~toml
[agent]
  metric_batch_size = 1000

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_INFLUXDB3_TOKEN"
  database = "telemetry"
  metric_batch_size = 2000
~~~

Here the v3 output caps batches at 2,000 metrics; any other outputs keep the 1,000 default. Outputs differ in throughput and payload limits; check plugin limits and server/proxy request caps.

### 5.3. Batch Full First or Flush Timer First?

Two triggers generally fire a write:

- Batch reaches **metric_batch_size** → output can ship early.
- **flush_interval** (plus jitter) elapses → output flushes whatever metrics are queued, even if under batch cap.

At low rates, most writes are partial batches driven by the timer. At high rates, batches fill ahead of the timer. This explains why raising **metric_batch_size** does not cut request counts in low-rate workloads.

## 6. Buffering: Holding Metrics When Outputs Cannot Write

### 6.1. Every Output Has Its Own Buffer

Telegraf holds unwritten metrics in each output's dedicated buffer. If the InfluxDB output becomes temporarily unreachable, metrics queue up and retry on subsequent flushes. A file output or another destination can keep writing cleanly because buffers and connections are independent.

**metric_buffer_limit** caps maximum unwritten metrics held **per output**. When a memory buffer fills, Telegraf drops the oldest metrics to make room for incoming ones. Raising the limit survives longer outages at the expense of higher maximum RAM usage.

~~~toml
[agent]
  metric_batch_size = 1000
  metric_buffer_limit = 10000
~~~

With this setting, one output buffers up to 10,000 unwritten metrics. **metric_buffer_limit** is not a lifetime metric cap for Telegraf, nor a cap on points stored in InfluxDB.

A practical baseline is sizing the buffer to hold several batches, then refining from real metric rates and target outage windows. Test large settings on your installed binary before fleet-wide rollout.

### 6.2. Estimating Outage Tolerance Time

Let:

- \(R_{out}\): incoming metrics/sec entering an output.
- \(L\): maximum buffered metrics for that output.
- \(T_{outage}\): theoretical duration before the buffer hits its limit.

Approximate formula:

\[
T_{outage} \approx \frac{L}{R_{out}}
\]

This estimates time for a buffer bounded by **metric count**. For disk buffers, do not treat **metric_buffer_limit** as a disk-space quota; estimate bytes from serialized metric size, write rate, and outage duration, and leave filesystem headroom.

Suppose 300 sensors each emit **one Telegraf metric with two fields** every 10 seconds:

\[
R_{out} = \frac{300 \times 1}{10} = 30\ \text{metrics/sec}
\]

With **metric_buffer_limit = 10000**:

\[
T_{outage} \approx \frac{10000}{30}
= 333.3\ \text{seconds}
\approx 5.56\ \text{minutes}
\]

This is a **theoretical estimate** assuming every metric reaches the output with zero bursts or overhead. Once memory buffers fill, oldest metrics can be dropped; never interpret 5.56 minutes as an SLA or zero-loss guarantee.

If those same sensors emitted **two separate metrics** every 10 seconds instead of one two-field metric, rate becomes 60 metrics/sec and theoretical hold time drops to ~166.7 seconds. Always count Telegraf metrics, not fields.

### 6.3. Memory: Default Buffer Strategy

**buffer_strategy = "memory"** is the default:

- Queued metrics stay in RAM.
- When full, oldest metrics are dropped to make space.
- If Telegraf stops or the host reboots, RAM-buffered metrics are lost.
- Larger limits raise peak RAM consumption.

This fits workloads tolerating small losses during brief outages or where sources can replay data. Size **metric_buffer_limit** against RAM budgets, not outage dreams alone.

### 6.4. Disk: Write-Ahead Log Buffer

Telegraf versions supporting disk-backed buffers allow:

~~~toml
[agent]
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
~~~

In this mode, each output writes its buffer to a write-ahead log under **buffer_directory**; once writes succeed, entries are removed. After a restart, Telegraf can flush remaining WAL entries before sending newer metrics.

Key considerations:

- Current Telegraf docs mark disk buffering as **experimental**; verify status and behavior on your exact version before production use.
- Each output gets its own subdirectory under **buffer_directory**.
- Current docs note Telegraf **does not automatically limit disk space** used by buffer files. Monitor the directory, filesystem quotas, and remaining disk capacity.
- Do not assume **metric_buffer_limit** bounds disk buffer size; enforce filesystem quotas/alerts for a hard ceiling.
- Disk buffers do not replace durable upstream queues nor provide exactly-once delivery guarantees with brokers.
- If the filesystem fills or directory permissions break, buffering itself fails.

Enable disk buffering only on filesystems with appropriate capacity and durability, set directory permissions, monitor growth, and test restart/recovery on your exact agent version.

## 7. Formulas for Designing Schedule, Batch, and Buffer

### 7.1. Calculating Input Metric Rate

Across polling input groups:

\[
R = \sum_{i=1}^{n} \frac{M_i}{T_i}
\]

Where:

- \(M_i\): average Telegraf metrics per gather for input group \(i\).
- \(T_i\): interval of input group \(i\) in seconds.
- \(R\): total pre-filter/processor/aggregator rate in metrics/sec.

For service inputs, add average and burst event rates over time; never divide by global agent **interval** for event-driven sources.

After output filters, use each output's own rate \(R_{out}\). If an output receives only 20% of metrics, its buffer does not need sizing for all of \(R\).

### 7.2. Estimating Time to Fill a Batch

Given batch cap \(B\) metrics and rate \(R_{out}\):

\[
T_{batch} \approx \frac{B}{R_{out}}
\]

For **metric_batch_size = 1000** and 30 metrics/sec into the output:

\[
T_{batch} \approx \frac{1000}{30}
= 33.3\ \text{seconds}
\]

If flush interval is 10 seconds, the timer flushes partial batches before waiting 33.3 seconds. Average batch size on a 10s cadence is roughly 300 metrics (ignoring jitter and bursts).

If the output receives 500 metrics/sec, a 1,000-metric batch fills in ~2 seconds and ships ahead of the 10-second timer.

### 7.3. End-to-End Data Latency Is More Than Flush Interval

Approximate overall visibility latency is:

\[
T_{visible} =
T_{collect\_wait} +
T_{processing} +
T_{buffer\_wait} +
T_{write} +
T_{query\_refresh}
\]

- **T_collect_wait:** wait until next gather; up to ~1 interval for polling inputs.
- **T_processing:** processor/aggregator time.
- **T_buffer_wait:** wait for full batch or flush timer/jitter.
- **T_write:** network and InfluxDB ingestion time.
- **T_query_refresh:** dashboard panel/query refresh cadence.

You cannot promise dashboards always update within 10 seconds just because **flush_interval = "10s"**. If polling interval is 60 seconds, fresh metrics can sit uncollected for nearly a minute; if an aggregator holds a window, latency grows further.

### 7.4. Full Calculation Example

Assumptions:

- 300 sensors.
- Each sensor emits 1 Telegraf metric/10s with 2 fields.
- **metric_batch_size = 1000**.
- **flush_interval = "10s"**.
- **flush_jitter = "2s"**.
- **metric_buffer_limit = 10000**.

Results:

| Quantity | Calculation | Result |
| --- | --- | --- |
| Metrics per gather | 300 × 1 | 300 |
| Metric rate | 300 / 10s | 30 metrics/s |
| Time to fill batch | 1000 / 30 | 33.3s |
| Metrics per 10s flush | 30 × 10 | 300 metrics |
| Flush window with jitter | 10s up to ~12s | Typical batches ~300–360 metrics |
| Theoretical buffer outage hold | 10000 / 30 | 333.3s (~5.56 minutes) |

This illustrates that batch size 1,000 is an **upper ceiling**, not a target that must fill. To cut latency, shrink flush interval; to cut request count, tune intervals/batches while checking wait times and payload sizes.

## 8. Sample Configuration for InfluxDB OSS 2.x

Assuming bucket **system_metrics** and token are ready, this config collects CPU/memory, flushes every 10 seconds with jitter, and uses memory buffering:

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  collection_jitter = "2s"

  flush_interval = "10s"
  flush_jitter = "2s"

  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "REPLACE_WITH_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "system_metrics"
~~~

Explanation:

- CPU and memory collect on the global agent interval.
- **round_interval** aligns schedules to 10-second boundaries.
- **collection_jitter** spreads gather times.
- **flush_interval** and **flush_jitter** govern output timing.
- **metric_batch_size** caps writes at 1,000 metrics.
- **metric_buffer_limit** buffers up to 10,000 unwritten metrics for this output.
- **influxdb_v2** output sets URL, token, organization, and bucket for OSS 2.x.

If InfluxDB must flush faster than a log file or secondary output, override per output:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "REPLACE_WITH_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "system_metrics"
  flush_interval = "5s"
  metric_batch_size = 500
~~~

Do not add two outputs writing to the same bucket just to test an override; the second snippet shows how to **replace** the first output. When genuinely running multiple outputs, size buffers and write rates per output.

## 9. Sample Configuration for InfluxDB 3 Core

InfluxDB 3 Core uses the native **outputs.influxdb_v3** plugin targeting a database. Scheduling and batching stay standard Telegraf settings, while endpoint/auth differ from OSS 2.x:

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  collection_jitter = "2s"

  flush_interval = "10s"
  flush_jitter = "2s"

  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "REPLACE_WITH_INFLUXDB3_TOKEN"
  database = "system_metrics"
~~~

Check:

- Installed Telegraf version includes **outputs.influxdb_v3**.
- Database **system_metrics** exists and the token has write privileges.
- Endpoint/port matches Core configuration.
- Batch size and flush cadence fit payload size, server capacity, and network/proxy limits.

If targeting a v2 compatibility endpoint, configure output and fields per compatibility API rules; never mix **organization/bucket** from v2 into native v3.

## 10. Tuning by Workload Type

### 10.1. OS Metrics

CPU, memory, disk, and network are typically polling inputs. A 10–30 second interval is a common lab starting point; production tuning should reflect alerting requirements, host counts, sensitivity, and ingest cost.

- Pick an interval fast enough to detect incidents within SLA.
- Use **round_interval** to align timestamps across hosts.
- Add **collection_jitter** so agents do not read host stats simultaneously.
- Use larger batches when many periodic inputs fire together.
- Avoid unnecessary sub-second precision if sources report per-second data.

### 10.2. Industrial Sensors

Sensors often vary in cadence: temperature every 10 seconds, pressure every second, relay state on change.

- Polling inputs: size intervals to rate of change and detection needs.
- Event/service inputs: ingest on arrival without artificial polling bounds.
- Do not round timestamps so coarsely that distinct events collide on the same timestamp.
- Size flush interval to alerting latency; cap batches by throughput.
- If gateways burst queued data after network recovery, size buffers and output capacity for both steady traffic and replay bursts.

### 10.3. Multi-Agent Fleets

With hundreds or thousands of agents:

- Align schedules with **round_interval** when cross-host time alignment helps.
- Add **collection_jitter** and **flush_jitter** to smooth load.
- Never roll out all agents with identical zero-jitter interval/flush schedules expecting flat server traffic.
- Monitor write requests, actual batch sizes, HTTP latency, output errors, and buffer occupancy.
- Pilot with a representative cohort before fleet-wide rollout.

### 10.4. Slow Input and Fast Output (or Vice Versa)

If an input emits 1 metric/minute while flushing every second, the output fires tiny batches constantly. If an input emits 10,000 metrics/sec while the output only flushes 1,000 metrics every 10 seconds, buffers climb rapidly toward overflow.

Balance:

- Total incoming metric rate.
- Processor/aggregator throughput.
- Sustainable output throughput.
- Batch size and flush cadence.
- Required outage absorption window.

## 11. Per-Input/Output Overrides and Multiple Destinations

### 11.1. Inputs Can Have Independent Intervals

~~~toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.disk]]
  interval = "60s"

[[inputs.net]]
  interval = "15s"
~~~

Three inputs run at three cadences. Total metric rate cannot be computed by dividing plugin count by the global interval; estimate metrics per gather for each input.

### 11.2. Outputs Can Have Independent Batch/Flush Settings

~~~toml
[agent]
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "REPLACE_WITH_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "raw_metrics"

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  flush_interval = "30s"
  metric_batch_size = 500
~~~

The InfluxDB output takes all matching metrics using default batching; the file output uses different batch/flush settings. Buffers remain isolated; if file output succeeds while InfluxDB disconnects, only the InfluxDB buffer grows.

Remember metric filters: **namepass**, **namedrop**, **tagpass**, and **tagdrop** give each output a different subset. When calculating \(R_{out}\), count only metrics actually routed to that output.

## 12. Testing Configs and Measuring Live Behavior

### 12.1. Generating a Focused Config File

Telegraf can generate configs containing only selected inputs/outputs:

~~~bash
telegraf \
  --input-filter cpu:mem \
  --output-filter influxdb_v2 \
  config > telegraf.conf
~~~

On Windows:

~~~powershell
.\telegraf.exe --input-filter cpu:mem --output-filter influxdb_v2 config | Out-File -Encoding utf8 telegraf.conf
~~~

Config files are TOML; in PowerShell 5, specify UTF-8 encoding explicitly. Then customize interval, batch, buffer, and target settings for your environment.

### 12.2. `--test` Checks Inputs, Not Output Writes

~~~bash
telegraf --config ./telegraf.conf --test
~~~

**--test** gathers and prints metrics to stdout then exits; it quickly validates inputs, plugins, and metric shapes. It does not prove InfluxDB accepted data. To test the write path, use one-shot mode (**--once**) if supported by your version and verify via target queries.

For service inputs waiting on pushed events, **--test** may exit before events arrive; pass **--test-wait** to keep the process open long enough when testing those inputs.

~~~bash
telegraf --config ./telegraf.conf --once
~~~

Then query the matching bucket/database in InfluxDB. With multiple outputs, verify each target individually; one succeeding does not guarantee the other did.

### 12.3. Observing Telegraf and Outputs

Temporarily enable debug logging while diagnosing:

~~~toml
[agent]
  debug = true
~~~

Watch:

- Gather duration and input errors.
- Write duration, batch flushes, and output errors.
- Dropped/filtered metric counts if exposed by your plugin/version.
- Telegraf process memory/RSS.
- Disk buffer directory size when using disk buffering.
- Latency between metric timestamp and point visibility in queries.

Enable **inputs.internal** to capture Telegraf self-metrics where supported. In production, enable debug logging only as long as needed because verbose logs raise I/O and storage overhead.

## 13. Common Configuration Mistakes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Dashboard updates slowly despite 1s flush | 60s input interval or windowed aggregator | Check input and aggregator schedules, not just outputs |
| InfluxDB sees write spikes every 10s | Agents flushing together without jitter | Add collection/flush jitter and stagger rollouts |
| Many tiny HTTP requests | Small batches, low traffic, or overly short flush | Measure metrics/flush; tune batch or flush sensibly |
| Batches never fill up | Input rate lower than B/F | Normal; timer ships partial batches |
| Buffer fills and drops oldest metrics | Prolonged output failure, memory buffer limit hit | Increase target capacity, tune buffer, alert early |
| Telegraf RAM climbs during outage | Large buffers, multiple outputs, high metric rate | Calculate \(R_{out}\), \(L\), outage duration, and output count |
| Disk buffer fills filesystem | No automatic disk usage cap | Monitor disk capacity, set quotas, alert, clean per runbook |
| Metric spacing looks unexpected | **round_interval**, jitter, offset, or input override | Inspect effective schedule per input |
| Two service-input events merge | Overly coarse precision rounding or identical timestamps | Keep appropriate precision; check point identity |
| **--test** succeeds yet InfluxDB is empty | Test mode does not test live output writes | Run **--once**/live service and query readback |
| One output works while another fails | Independent per-output buffers and filters | Inspect each plugin, target, and buffer separately |
| Valid TOML yet plugin never runs | Missing input/output, wrong plugin name, or config dir | Inspect merged config and plugins built into binary |

## 14. Pre-Deployment Sizing Checklist

| Item | What to Determine | Output |
| --- | --- | --- |
| Collection | Interval per polling input; event rate for service inputs | Metrics/sec by group |
| Scheduling | **round_interval**, **collection_jitter**, **collection_offset** | Gather timing and spread |
| Flush | **flush_interval**, **flush_jitter**, output overrides | Expected max delivery latency |
| Batch | **metric_batch_size** per output | Metrics/write and actual payload bytes |
| Buffer | **metric_buffer_limit** per output | Theoretical outage duration |
| Durability | Memory vs. disk; version support | Acceptable data-loss boundary |
| Disk | Free space, filesystem, permissions, monitoring | Disk buffer capacity budget |
| Fleet | Agent count, deploy schedule, jitter | Expected write spike profile |
| Validation | **--test**, **--once**, readback query | Proof of input and output behavior |
| Observability | Gather/write errors, dropped metrics, buffer growth | Alerts on agent bottlenecks |

Before increasing buffers, verify the output has enough throughput to drain backlogs after an outage. If an output processes only 20 metrics/sec while inputs generate 30 metrics/sec, buffers continue growing even after connectivity recovers. Buffers absorb temporary disruptions only; they cannot fix **sustained input rate exceeding output rate**.

## 15. Practice Exercises with Answers

**Exercise 1 — Distinguishing interval and flush.** An agent collects CPU every 10 seconds and flushes every 30 seconds. What happens?

**Answer:** Inputs create metrics on a 10-second cadence; outputs accumulate queued metrics and flush at most every 30 seconds (or sooner if a batch fills). Three gather cycles may ship together in one flush, depending on timing and metric counts.

**Exercise 2 — Partial batches.** An output receives 40 metrics/sec, **metric_batch_size = 1000**, **flush_interval = "10s"**. Roughly how many metrics ship per flush under steady traffic without bursts?

**Answer:** Roughly **400 metrics/flush**, because the 10-second timer fires before the \(1000/40=25\)-second batch-fill time. Batch size is an upper cap, not a mandatory minimum.

**Exercise 3 — Sizing buffer.** An output receives 50 metrics/sec and **metric_buffer_limit = 15000**. What is the theoretical outage tolerance?

**Answer:** \(15000/50=300\) seconds, or **5 minutes**, assuming steady rate and no interfering factors. With memory buffering, oldest metrics drop once full.

**Exercise 4 — Counting metrics or fields?** 100 sensors send one metric containing 5 fields every 10 seconds. What is the metric rate?

**Answer:** \(100/10=10\) metrics/sec, not 50. Batches/buffers count Telegraf metrics, though all 5 fields contribute to serialized payload byte size.

**Exercise 5 — Why use jitter?** 500 agents all flush right on the 10-second mark. What is the risk and fix?

**Answer:** Simultaneous write spikes hitting InfluxDB. Add **flush_jitter** to spread send times; consider **collection_jitter** too to smooth polling bursts.

**Exercise 6 — When to choose disk buffering?** An agent on a gateway may lose power or reboot while InfluxDB is unreachable. Is memory buffering enough?

**Answer:** Memory buffers are lost when the process/host stops. Disk buffering can persist unwritten metrics across restarts if supported by your version and filesystem; verify its experimental status, directory permissions, disk capacity, and monitoring.

**Exercise 7 — Output down longer than buffer horizon.** What happens when a memory buffer fills up?

**Answer:** Per pipeline docs, oldest metrics are dropped to make room for newer metrics. Alert on rising buffer usage, increase output capacity, or choose a suitable buffer strategy; merely enlarging the buffer only delays filling.

**Exercise 8 — Why is `--test` insufficient?** **telegraf --test** prints CPU metrics cleanly, yet the bucket has zero points. Can we conclude InfluxDB is broken?

**Answer:** No. **--test** primarily validates input/gather and prints to stdout without confirming output writes. Run **--once** or the live service, inspect output logs, and query readback.

## 16. Official References

1. [Telegraf — Configuration options](https://docs.influxdata.com/telegraf/v1/configuration/) — agent settings, input/output overrides, interval, jitter, batch, buffer, and buffer strategy.
2. [Telegraf — The data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/) — input → processor/aggregator → output buffer → output, batching/flushing, and delivery.
3. [Telegraf — Glossary](https://docs.influxdata.com/telegraf/v1/glossary/) — collection interval, collection jitter, flush interval, flush jitter.
4. [Telegraf — Configuration file](https://docs.influxdata.com/telegraf/v1/configuration/file/) — TOML, file structure, and config generation.
5. [Telegraf — Commands](https://docs.influxdata.com/telegraf/v1/commands/) — `config`, `test`, `once`, and running the agent.
6. [Telegraf — Input/output plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/) — input interval/precision overrides and output flush/batch/buffer overrides.
7. [Telegraf — Internal input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/) — metrics for monitoring agent internals.
8. [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
9. [Telegraf — InfluxDB v3 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/).

> **Operational principle:** Size based on **per-output metrics/sec**, not field counts or host counts alone. Collection interval governs when data is gathered; flush interval and batching govern shipping cadence; buffering governs outage absorption. Derive values from measured workload rates, enable jitter across fleets, watch disk/RAM budgets, and verify the live write path before scaling up.
