# Spooling During Disconnects and Resuming Progress After Restarts

> **Chapter:** Data Ingestion. **Scope:** Designing Telegraf buffers when InfluxDB or the network is unavailable; spooling queues to disk; recovering after process or host restarts; coordinating with sources capable of message redelivery; and persisting plugin state. This lesson focuses on **ingestion pipeline durability**, without diving deep into line protocol structure or duplicate-point resolution.

An agent collects metrics every 10 seconds. InfluxDB stops accepting writes for 20 minutes. When the service comes back online, Telegraf must send the metrics gathered during the outage. If the host running Telegraf also reboots in the meantime, data sitting in RAM vanishes. For sources like MQTT or Kafka, another question arises: how does the source avoid deleting messages until Telegraf has successfully delivered them to the output?

To answer properly, separate three mechanisms often grouped under "saving progress":

1. **Output buffer:** holds metrics already in the pipeline awaiting successful writes to the output.
2. **Source tracking/acknowledgment:** retains messages inside the message broker until the output confirms receipt of the metric.
3. **Statefile:** saves internal state of stateful plugins so it can be restored when Telegraf restarts.

These three mechanisms complement rather than replace one another. Enabling a disk buffer does not automatically give every input replay capability; having a statefile does not mean the entire queue is persisted.

## 1. Learning objectives

After this lesson, you can:

- Explain a metric's path from input through processors/aggregators to the output buffer and write plugin.
- Distinguish RAM buffers, disk-backed buffers, tracking metrics, and statefiles.
- Configure Telegraf to survive short or extended disconnects, including across agent restarts.
- Estimate RAM/disk requirements from ingestion rates and outage durations.
- Design redelivery for MQTT queue inputs, understanding acknowledgments and delivery guarantee boundaries.
- Monitor backlogs, dropped metrics, write errors, and verify post-recovery queue draining.

## 2. Identifying where data sits when the system fails

### 2.1. Path of a metric inside Telegraf

~~~text
Data source
   |
   v
Input plugin
   |
   v
Processor / Aggregator (if configured)
   |
   v
Per-output dedicated buffer
   |
   v
Batch + serialize + HTTP/network write
   |
   v
InfluxDB
~~~

Inputs generally fall into two types:

- **Polling inputs** such as CPU, memory, disk: Telegraf actively samples on an interval. When the agent is completely stopped, it produces no samples for the downtime window.
- **Service/queue inputs** such as MQTT consumer, Kafka consumer, AMQP: the plugin runs continuously and receives events pushed by the source. If the source retains messages and supports redelivery, Telegraf can read missed events once connectivity recovers.

Each output plugin has **its own buffer**. If an agent writes the same metrics to InfluxDB and another output, the two targets maintain independent queues and write states. An InfluxDB outage does not necessarily halt the other output; conversely, the other output succeeding does not prove InfluxDB received the data.

### 2.2. Four data states to distinguish

| State | Where is the data? | What happens if Telegraf stops? |
| --- | --- | --- |
| Not yet collected by input | Device, application, broker, or external source | Recoverable only if the source retains and replays it; polling inputs generally cannot backfill missed intervals |
| Collected, in memory buffer | Telegraf process RAM | Lost when the process stops or host reboots |
| Collected, written to WAL by disk buffer | On-disk buffer directory | Reloaded after restart provided the directory remains intact and readable/writable |
| Message still in broker awaiting ACK | Broker queue/session | Can be redelivered upon reconnect/restart, depending on broker settings and retention policy |

A metric never collected by Telegraf cannot be recovered unless the source retains it. For example, if Telegraf is down for 15 minutes, the CPU input cannot turn back the clock to synthesize 90 missed samples. With sensors publishing to MQTT, the broker can hold messages while Telegraf is offline if QoS, persistent sessions, and message retention are configured properly.

## 3. Memory buffer: survives brief outages, not restarts

### 3.1. How it works

By default, Telegraf keeps pending metrics in RAM. When an output fails (network drop, unresponsive server, endpoint temporarily unavailable), unacknowledged batches remain in the buffer and retry on the next flush.

Key parameters:

| Parameter | Meaning |
| --- | --- |
| `metric_batch_size` | Maximum metrics sent per output write call |
| `metric_buffer_limit` | Maximum unwritten metrics each output retains in RAM buffer |
| `flush_interval` | Maximum wait between flushes |
| `flush_jitter` | Random delay added so multiple agents do not flush simultaneously |

When the RAM buffer fills, Telegraf evicts the **oldest metrics** to make room for new ones. This prioritizes keeping the freshest data when sources keep emitting during a destination outage. If the agent stops or restarts, all metrics sitting in RAM are lost with the process.

### 3.2. Calculating outage tolerance from the buffer limit

Let `L` be `metric_buffer_limit` (metrics/output), `R` be incoming metrics per second for one output, and `T` be the time data can be held when the output cannot send.

~~~text
T_buffer ≈ L / R
~~~

Example: an output receives an average of 2,000 metrics/second with `metric_buffer_limit = 120000`. Ideal outage tolerance is `120000 / 2000 = 60 seconds`. After roughly one minute offline, the buffer fills. If the outage lasts longer, the oldest data begins dropping. Actual duration also depends on bursts, plugin counts, metrics per gather, and output filtering.

Illustrative memory buffer configuration:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  metric_batch_size = 10000
  metric_buffer_limit = 120000

[[inputs.cpu]]
  percpu = true
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://influxdb.example:8086"]
  token = "TOKEN_FROM_SECRET_STORE"
  organization = "ops"
  bucket = "metrics"
~~~

In this configuration, `metric_buffer_limit` is a **per-output** limit, not a shared global limit across all outputs. Set it to a multiple of `metric_batch_size` and at least twice the batch size so the buffer is not undersized relative to Telegraf's batching mechanics. Metric count does not map directly to RAM bytes: metrics with many tags/fields or long strings consume varying memory.

### 3.3. When is a memory buffer enough?

Memory buffers suffice when network drops last only seconds or tens of seconds, losing some older metrics is tolerable, agents run on hosts with scarce disk space, or an upstream source already stores history for replay.

Never choose a memory buffer for reboot survival. Raising `metric_buffer_limit` merely extends retention in RAM; it never turns RAM into a persistent queue.

## 4. Disk-backed buffer: persisting the queue across restarts

### 4.1. Principle and WAL lifecycle

Telegraf added disk-backed buffering in **Telegraf v1.32.0** as an **experimental** feature. Enable it with `buffer_strategy = "disk"` under `[agent]`. Each output receives its own subdirectory inside `buffer_directory`; metrics are written to a write-ahead log (WAL) and removed from the queue once output writes succeed.

~~~text
Telegraf receives metric
      |
      v
Output buffer (disk)
      |
      +---- write WAL to buffer_directory
      |
      v
Attempt batch write to InfluxDB
      |
      +---- fail --> keep WAL, retry on next flush
      |
      +---- succeed --> remove written entries from WAL
                              |
                              v
                         backlog shrinks
~~~

When Telegraf restarts, the agent reads the on-disk buffer and **flushes older entries before new metrics**. Thus, if InfluxDB goes down temporarily while Telegraf runs or the agent reboots, metrics already committed to the disk buffer continue sending once the target recovers.

Disk buffers reduce data loss risk, yet are neither infinite storage nor an exactly-once guarantee. They protect only metrics that reached the output buffer, assuming an intact filesystem, valid directory permissions, and healthy disk space.

### 4.2. Disk buffer options

| Option | Function | Operation |
| --- | --- | --- |
| `buffer_strategy` | Selects buffer type | `memory` is default; `disk` uses on-disk WAL |
| `buffer_directory` | Location for buffer files | Each output creates a subdirectory named by plugin ID |
| `buffer_disk_sync` | Controls disk write sync | Defaults to `true`; disabling sync boosts performance at higher data-loss risk |

When an output buffer empties and the plugin shuts down, Telegraf removes its subdirectory. Never manually delete or move WAL files for a running output; manual tampering can lose backlogs or break agent recovery.

### 4.3. Disk buffers are not capped by `metric_buffer_limit`

`metric_buffer_limit` caps queued metrics for the **memory buffer**. For disk buffers, Telegraf places no disk-space cap on WAL files. Consequently, an extended outage can grow the buffer directory until the filesystem runs out of space. In output metrics, `buffer_limit` does not apply to disk buffers, and `buffer_fullness` can exceed 1.0 (100%).

This is a vital operational distinction: sizing disk capacity, tracking directory growth, and alerting on free space fall on the operator. Never assume `metric_buffer_limit` restricts disk queue size.

### 4.4. Durability of disk writes

`buffer_disk_sync = true` is the default. Disabling sync lets Telegraf write faster, yet metrics buffered during the most recent `flush_interval` can be lost on sudden power loss. Distinguish:

- **Graceful restart:** Telegraf catches stop signals and completes plugin shutdown; buffer state flushes per shutdown logic.
- **Process crash:** process terminates abruptly; un-synced writes may be lost.
- **Power loss / filesystem corruption:** data on the volume can still be lost despite disk buffering.

For critical data, leave sync enabled, place buffers on persistent volumes, and verify permissions for the Telegraf service account. Never store buffers in temporary folders, ephemeral container layers, or volumes wiped on every deploy.

### 4.5. Versions to verify

- Disk buffering arrived in **Telegraf v1.32.0**; current docs still classify it as experimental. Test on the exact Telegraf release you plan to deploy.
- The `outputs.influxdb_v3` plugin debuted in **Telegraf v1.38.0**. Later examples combining disk buffers with the v3 output require Telegraf 1.38 or newer.
- For Telegraf older than v1.38 or legacy configs, use `outputs.influxdb_v2` or `outputs.influxdb` against InfluxDB 3's compatibility APIs.

## 5. Tracking metrics: preventing the source from deleting messages before output receipt

### 5.1. Acknowledgment mechanism

With queue sources, buffering metrics in the output alone may not suffice. Telegraf must tell the source which messages passed through the pipeline and were written by the output. **Tracking metrics** attach delivery state to each metric:

~~~text
Broker / Queue
     |
     | unacknowledged message
     v
Input plugin (tracking metric)
     |
     v
Processor / Aggregator
     |
     v
Output plugin
     |
     | write succeeds
     v
ACK sent to broker
     |
     v
Broker can remove message from queue
~~~

If the output fails to write, Telegraf withholds acknowledgment from the source. Queue inputs pause reading further once hitting `max_undelivered_messages`. This provides backpressure: when the destination stalls, unacknowledged message counts rise and the source holds data rather than flooding the agent.

Telegraf supports tracking metrics in select internal inputs like MQTT consumer, Kafka consumer, and AMQP. **Do not assume every input plugin supports tracking.** Docs also note acknowledgments apply to internal plugins; external plugins may be acknowledged by Telegraf without waiting for actual output completion.

### 5.2. Disk buffers and tracking metrics across restarts

**Tracking metadata does not survive restarts.** When Telegraf restarts with a disk buffer, tracked metrics written before the restart are dropped from the buffer so Telegraf relies on the source to redeliver unacknowledged messages. Therefore, safe queue recovery requires configuring four pieces together:

- Disk buffer retains accepted metrics and aids output recovery.
- Input supports tracking so ACKs fire only after output writes finish.
- Broker retains messages and supports redelivery upon client reconnect.
- Stable session/consumer identity so the broker recognizes the returning consumer.

If the source cannot redeliver unacknowledged messages, losing tracking metadata can lose those metrics. A disk buffer alone cannot overcome this limitation.

### 5.3. MQTT Consumer example

With MQTT, Telegraf needs QoS 1 or 2, `persistent_session = true`, and a fixed `client_id` so the broker restores the session. Publishers must also send at matching QoS; the broker must configure session expiry and queue limits adequate for expected outages.

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://broker.example:1883"]
  topics = ["sensors/+/+/temperature"]

  # QoS 1: at-least-once delivery
  qos = 1
  persistent_session = true
  client_id = "telegraf-plant-01"

  # Retry plugin initialization if broker is unavailable at agent startup
  startup_error_behavior = "retry"

  data_format = "value"
  data_type = "float"
~~~

Details:

- `qos = 1` instructs the broker to deliver messages at least once; redelivery is possible.
- `persistent_session = true` asks the broker to preserve the session rather than discarding it on disconnect.
- `client_id` must stay constant across restarts; letting Telegraf generate random IDs makes the broker treat it as a brand-new client.
- Publishers must also publish with QoS 1 or 2. If publishers send QoS 0, the consumer's persistent session cannot recover messages the broker never committed to retain.
- When changing subscribed topics, note persistent sessions keep the initial connection's subscription list; changing subscriptions requires planning session/client ID updates.

`max_undelivered_messages` caps messages Telegraf reads before awaiting output acknowledgment. Avoid setting it too high if outputs lag, as the agent continuously pushes batches; avoid setting it too low relative to `metric_batch_size` and metrics per message, or inputs stall before assembling efficient flushes. Measure message rates, metric rates, and real batches to pick a value.

### 5.4. Delivery guarantees: at-least-once is not end-to-end exactly-once

MQTT QoS 1 permits message redelivery. If Telegraf writes to InfluxDB successfully yet stops before the broker receives the ACK, the broker redelivers the message on reconnect. Thus, the pipeline can process the same event multiple times. QoS 2 governs delivery between MQTT client and broker, not an atomic end-to-end transaction spanning broker, Telegraf, and InfluxDB.

For reconcilable events, attach a stable source event identifier, monitor redeliveries, and make ingestion retry-safe. Never conclude that combining disk buffers + QoS 2 writes every event strictly once end-to-end.

### 5.5. Polling inputs differ from queue inputs

`inputs.cpu` or `inputs.mem` sample live system state on an interval rather than reading queued historical messages from a broker. If the agent stops for 10 minutes, upon startup it collects only current state and cannot reconstruct skipped 10-second intervals.

For sources retaining history (event databases, retained log files, object storage, or cursor-based APIs), configure plugins/jobs to resume from the last processed cursor if supported. Without cursor/checkpoint support, build a dedicated source backfill or ETL job—never expect `buffer_strategy` alone to fill downtime gaps.

## 6. Statefile: persisting internal plugin state

### 6.1. What does a statefile solve?

Some plugins maintain internal state needed across runs. Telegraf offers the `statefile` setting under `[agent]` to persist state for **stateful plugins** on agent exit and reload it on startup if the file exists.

For instance, `processors.dedup` remembers recent values to filter duplicate metrics. Enabling `statefile` lets it preserve state across Telegraf restarts:

~~~toml
[agent]
  statefile = "/var/lib/telegraf/telegraf.state"

[[processors.dedup]]
  dedup_interval = "600s"
~~~

The statefile must reside on persistent storage with read/write permissions for the Telegraf service user and protection against deletion during upgrades or redeploys.

### 6.2. Statefile is neither an output buffer nor a universal checkpoint

| Mechanism | What does it save? | Holds unwritten metrics? | Recovery scope |
| --- | --- | --- | --- |
| Memory buffer | Unwritten metrics in RAM | Yes | Only while process runs |
| Disk buffer | Unwritten metrics in per-output WAL | Yes | Across restarts if WAL remains accessible |
| Tracking metrics | Relationship among source message, metric, and ACK | Not a separate queue store | Source can redeliver unacknowledged messages |
| Statefile | Exported/imported plugin state | No | Only plugins implementing state support |

Not every plugin has persistable state. `statefile` does not automatically track file-input offsets, Kafka consumer checkpoints, or full pipeline snapshots. Check each plugin's docs to see whether it supports state and what gets saved.

Telegraf documentation specifies state is saved when **Telegraf shuts down**. Therefore, never treat `statefile` as a journal fsynced after every metric. On sudden power loss or `SIGKILL`, the latest state may not be flushed. For queue inputs needing redelivery, use tracking + broker persistence; for output backlogs, use disk buffers.

## 7. Combined config: MQTT -> Telegraf disk buffer -> InfluxDB 3 Core

The example below assumes Telegraf **v1.38 or later** for `outputs.influxdb_v3`, with disk buffering tested on your chosen release. Linux paths are illustrative; Windows services require a distinct persistent directory writable by the service account.

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  flush_jitter = "1s"
  metric_batch_size = 5000

  # Disk-backed output buffer (Telegraf v1.32+; experimental)
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
  buffer_disk_sync = true

  # Applies only to plugins supporting state
  statefile = "/var/lib/telegraf/telegraf.state"

[[inputs.mqtt_consumer]]
  servers = ["tcp://broker.example:1883"]
  topics = ["sensors/+/+/temperature"]
  qos = 1
  persistent_session = true
  client_id = "telegraf-plant-01"
  startup_error_behavior = "retry"
  data_format = "value"
  data_type = "float"

[[outputs.influxdb_v3]]
  urls = ["https://influxdb3.example:8181"]
  token = "${INFLUX_TOKEN}"
  database = "plant_metrics"

  # Wait for InfluxDB 3 to confirm WAL persistence
  sync = true
~~~

Key takeaways:

1. `buffer_strategy` belongs under `[agent]`, not inside `[[outputs.influxdb_v3]]`. Telegraf manages a dedicated buffer per output.
2. `buffer_directory` must be a persistent local path, not an ephemeral container layer. Provision service account permissions and filesystem space.
3. `buffer_disk_sync = true` prioritizes WAL durability. Consider disabling sync only after benchmarking and explicitly accepting loss of the most recent writes on power failure.
4. `persistent_session`, `qos`, and `client_id` belong to the MQTT input; they let the broker retain and redeliver messages. Verify matching broker/publisher configs.
5. `sync = true` on the v3 output instructs InfluxDB 3 to wait for WAL persistence before responding to writes. Disabling `sync` lowers latency at higher risk of data loss if the server crashes before WAL persistence finishes.
6. `statefile` saves state only for stateful plugins; it is not a secondary copy of the disk buffer.

Keep tokens in secret stores or environment variables instead of hardcoding credentials in config files. For Telegraf older than v1.38, swap the v3 output for a compatible v1/v2 plugin targeting supported InfluxDB 3 compatibility endpoints.

## 8. Estimating buffer capacity and recovery time

### 8.1. Estimating disk space

With disk buffers, needed space depends on the output's incoming metric rate, outage duration, and average serialized metric size. Initial estimate:

~~~text
Disk_required ≈ R × T × S × H
~~~

Where:

- `R`: metrics/second entering one output.
- `T`: outage duration in seconds to withstand.
- `S`: average serialized metric size (bytes/metric).
- `H`: headroom factor for WAL overhead, traffic bursts, and safety margin.

Example: output receives 2,000 metrics/second, target outage 30 minutes (`1,800 seconds`), average metric ~200 bytes, safety factor `H = 2`:

~~~text
2,000 × 1,800 × 200 × 2
= 1,440,000,000 bytes
≈ 1.44 GB
~~~

This is a planning estimate, not exact WAL file size. Measure real `buffer_directory` growth under representative workloads, since long string tags/fields, batch framing, and metadata vary. Reserve room for the OS, logs, and other outputs; never let buffers exhaust the filesystem.

### 8.2. How quickly does the backlog drain?

Once InfluxDB recovers, Telegraf must ship both the old backlog and newly arriving metrics. Let:

- `B`: metrics currently queued in the buffer.
- `μ`: successful output write rate (metrics/second).
- `λ`: rate of new metrics continuously entering the output.

When `μ > λ`, estimated drain time is:

~~~text
T_drain ≈ B / (μ - λ)
~~~

Example: backlog of 3,600,000 metrics; recovered output sustains 5,000 metrics/second while the agent keeps collecting 2,000 metrics/second. Net drain rate is 3,000 metrics/second, requiring ~1,200 seconds (20 minutes) to clear at steady rates.

If `μ = λ`, the backlog never shrinks. If `μ < λ`, the queue keeps growing even though InfluxDB is back online. Thus, "server is up" does not mean "caught up". You may need higher throughput, reduced metric volume, tuned batches, or scaled output/server capacity during catch-up.

### 8.3. One output or multiple outputs?

Each output maintains a separate buffer. When metrics route to two outputs, one may finish draining while the other still holds a backlog. When sizing, calculate `R`, `S`, and outage duration independently per output rather than applying one aggregate number to every destination.

## 9. Monitoring buffers and catching data loss

### 9.1. Metrics to watch

Telegraf exposes internal statistics for both agent and outputs. Helpful fields:

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| `metrics_added` | Metrics added to output buffer | Queue ingress rate |
| `metrics_written` | Metrics successfully written by output | Throughput delivered to destination |
| `metrics_dropped` | Metrics discarded, e.g., buffer full | Data loss signal requiring investigation |
| `metrics_rejected` | Metrics rejected by service/serialization | Possible schema mismatch or formatting fault |
| `errors` / `startup_errors` | Write errors or plugin startup failures | Distinguish connectivity errors from failed plugin startup |
| `buffer_size` | Metrics currently waiting in buffer | Current backlog |
| `buffer_limit` | Buffer capacity | Does not apply to disk buffers |
| `buffer_fullness` | Fraction of buffer used | Can exceed 1.0 with disk buffers |

Monitor **dropped/rejected metric counts**, output errors, `metrics_added` vs. `metrics_written` rates, `buffer_directory` size, and filesystem free space. For queue inputs, also monitor pending/unacknowledged message counts and oldest message age in the broker.

### 9.2. Alerting with CEL agent status

When using Telegraf Agent Status Evaluation/heartbeats, inspect output errors via CEL:

~~~text
has(outputs.influxdb_v3) &&
  outputs.influxdb_v3.exists(o, o.errors > 0)
~~~

Check remaining backlog in buffer:

~~~text
has(outputs.influxdb_v3) &&
  outputs.influxdb_v3.exists(o, o.buffer_size > 0)
~~~

Check high buffer fullness:

~~~text
has(outputs.influxdb_v3) &&
  outputs.influxdb_v3.exists(o, o.buffer_fullness > 0.8)
~~~

With disk buffers, `buffer_limit` is inapplicable and `buffer_fullness` can exceed 100%. Never clamp charts to 0–100% or substitute fullness for disk-space metrics. Monitor exact bytes in `buffer_directory` and percentage of free filesystem space directly.

If heartbeats ship through the same broken output, alerts may never arrive. Maintain an independent monitoring path (health endpoint, agent controller, host monitor, or filesystem alerting) to catch silent agents, growing buffers, and nearly full disks.

### 9.3. Interpreting signals after an outage

| Observation | Possible interpretation | Action |
| --- | --- | --- |
| `metrics_added` climbs, `metrics_written` flatlines | Output not writing, buffer accumulating | Check DNS, routing, TLS, token, endpoint, and InfluxDB health |
| `buffer_size` climbs continuously | Ingest rate exceeds drain rate or output failing | Estimate time to saturation; raise capacity/throughput |
| `metrics_dropped` climbs | RAM buffer full or metrics discarded per output rules | Identify outage window and lost sources; do not merely restart agent |
| `metrics_rejected` climbs | Server/serializer rejecting subset of data | Inspect field types, schemas, payloads, and write responses |
| Agent restarted yet backlog does not shrink | Output still unavailable or `μ ≤ λ` | Check write rates, connection errors, and throughput |
| Broker retains many unacknowledged messages | Output not confirming or agent processing slowly | Check tracking, `max_undelivered_messages`, and consumer speed |
| Buffer directory grows while RAM stays flat | Disk queue holding backlog | Monitor filesystem capacity and projected outage window |

## 10. Pre-production outage and restart test procedure

Run tests in a staging environment with dedicated databases/brokers to verify the exact Telegraf version, input/output plugins, and filesystems in use.

1. **Capture baseline:** record configuration, Telegraf version, metrics/second, `metric_batch_size`, output write rate, and empty buffer directory size.
2. **Validate configuration:** run `telegraf --config telegraf.conf --test` for suitable polling inputs; verify plugins, tokens, and TOML syntax. Service inputs like MQTT need live messages and wait windows to test.
3. **Induce controlled outage:** block Telegraf from reaching the test InfluxDB endpoint for a fixed duration while keeping sources emitting.
4. **Observe buffering:** confirm `metrics_added` rises, `metrics_written` pauses, WAL files appear/grow in `buffer_directory`, and disk space stays safe.
5. **Restore connectivity:** allow the output to write again. Confirm `metrics_written` surges and `buffer_size` falls; measure catch-up duration.
6. **Test restarting Telegraf with active backlog:** gracefully stop and restart the agent using identical config, buffer path, and service user. Confirm old WAL entries flush before fresh metrics.
7. **Test message queues:** publish messages to MQTT while the consumer is offline, then restart with the same `client_id` and persistent session. Verify the broker redelivers unacknowledged messages.
8. **Test crash/power-loss in lab:** if evaluating `buffer_disk_sync`, test specifically on disposable VMs/test hosts. Never pull power in production.
9. **Reconcile source and target:** compare source published messages, broker ACKs, output metrics written, and any missing spans. Factor in expected redeliveries/duplicates per source policy.

Simply verifying "Telegraf restarted cleanly" is insufficient. Prove the backlog remains readable, drains properly, stays within disk quotas, and that queue sources actually redeliver unacknowledged messages.

## 11. Decision matrix by source type and failure mode

| Scenario | Preferred mechanism | Limitations to remember |
| --- | --- | --- |
| Brief seconds-long disconnect, agent stays up | Sufficiently sized memory buffer | Full buffers drop oldest metrics; restarts wipe RAM queues |
| Multi-minute outage requiring restart survival | Disk buffer + persistent volume | Experimental feature, does not auto-cap disk usage |
| MQTT/Kafka broker retains messages | Tracking metrics + broker redelivery settings | Verify QoS/sessions/consumer groups and ACKs; redelivery possible |
| Telegraf restarts, plugin maintains state | Statefile | Stateful plugins only; saved on clean agent shutdown |
| Polling input misses downtime window | Backfill from historical source or separate archive | Disk buffers cannot synthesize uncollected intervals |
| InfluxDB recovers yet backlog stays flat | Measure `μ` and `λ`; boost throughput/capacity | Queue cannot drain unless write rate exceeds arrival rate |
| Host/volume lost completely | Broker/source replay or external backups | Local disk buffers cannot survive loss of the host volume |

## 12. Self-check exercises

### Exercise 1 — Sizing memory buffer outage tolerance

A Telegraf output receives 3,000 metrics/second with `metric_buffer_limit = 180000`. Estimate how long it withstands an outage before filling.

**Answer:**

~~~text
T ≈ 180,000 / 3,000 = 60 seconds
~~~

If InfluxDB stays down beyond one minute while inputs keep emitting, the oldest metrics drop from the memory buffer. Raising the limit buys more time but still will not survive restarts.

### Exercise 2 — Sizing disk buffer capacity

An agent writes 1,500 metrics/second averaging 240 bytes per metric, needing 20 minutes of outage tolerance with a safety factor of 2. Calculate rough disk requirements.

**Answer:**

~~~text
R × T × S × H
= 1,500 × 1,200 × 240 × 2
= 864,000,000 bytes
≈ 864 MB
~~~

Measure actual WAL sizing, include framing overhead, and reserve space for the filesystem, logs, and other outputs. This is not an automatic cap enforced by Telegraf.

### Exercise 3 — Why isn't a disk buffer enough for MQTT restarts?

An agent uses a disk buffer, consumes MQTT QoS 0, and reboots. Why might messages published while the agent was offline never arrive?

**Answer:** Disk buffers hold only metrics that already entered Telegraf. QoS 0 does not require brokers to hold or redeliver messages for offline clients. You need QoS 1 or 2, persistent sessions, stable client IDs, matching publisher QoS, and long enough broker message retention.

### Exercise 4 — Does `statefile` recover output backlogs?

`statefile` is enabled, and the InfluxDB output goes down. After restarting the agent, do old queued metrics in RAM reappear?

**Answer:** No. `statefile` saves state for supported plugins, not output buffers. Surviving restarts for queued metrics requires disk buffering with an intact WAL directory. For queue inputs, also pair tracking/redelivery so sources resend unacknowledged messages.

### Exercise 5 — Why doesn't the backlog shrink even though the server is online?

Backlog is 2,400,000 metrics. Once InfluxDB comes online, the output writes 4,000 metrics/second while inputs keep generating 3,500 metrics/second. Estimate drain time.

**Answer:**

~~~text
T_drain = 2,400,000 / (4,000 - 3,500)
        = 4,800 seconds
        = 80 minutes
~~~

If the output only hits 3,500 metrics/second or less, the backlog never shrinks. Measure real throughput rather than just checking health endpoints.

### Exercise 6 — Choosing mechanisms for CPU polling

Telegraf collects CPU every 10 seconds. The agent is shut down for 5 minutes, then started with disk buffering. Can you expect InfluxDB to receive the 30 missed CPU samples?

**Answer:** No. While stopped, the polling input collected nothing, so those samples never entered the disk buffer. Recovery requires a historical source supporting replay or a separate backfill job.

## 13. Key takeaways

- Memory buffers keep metrics in RAM per output and evict the oldest when full; they do not survive restarts.
- Disk buffers (`buffer_strategy = "disk"`) persist output backlogs via WAL and resume flushing after restarts; introduced in Telegraf 1.32 and still documented as experimental.
- Disk buffers do not auto-cap disk usage. Monitor `buffer_directory`, free space, ingress rates, and drain speeds.
- Tracking metrics link source messages to ACKs after output writes succeed. Across restarts, prior tracking metadata is lost; queue inputs rely on broker redelivery.
- For MQTT, configure QoS 1/2, persistent sessions, fixed client IDs, matching publisher QoS, and broker message retention.
- `statefile` saves supported plugin state when Telegraf exits; it is neither an output queue nor a universal checkpoint.
- Polling inputs cannot backfill downtime automatically; historical sources or dedicated backfill jobs are needed.
- Post-outage backlogs shrink only when successful write throughput exceeds continuing incoming metric rates.

## Official reference documents

1. [Telegraf — The data pipeline: output buffers, retries, and disk buffers](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/)
2. [Telegraf — Metrics and tracking metrics](https://docs.influxdata.com/telegraf/v1/concepts/metrics/)
3. [Telegraf — Configuration: `buffer_strategy`, `buffer_directory`, `buffer_disk_sync`, and `statefile`](https://docs.influxdata.com/telegraf/v1/configuration/)
4. [Telegraf — MQTT Consumer Input Plugin: QoS, persistent sessions, client IDs, and tracking](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/)
5. [Telegraf — Agent status CEL variables: output buffers and dropped metrics](https://docs.influxdata.com/telegraf/v1/agent-status-eval/variables/)
6. [Telegraf — Dedup Processor: state persisted via `statefile`](https://docs.influxdata.com/telegraf/v1/processor-plugins/dedup/)
7. [Telegraf v1.32 release notes: introducing the disk-backed metric buffer](https://docs.influxdata.com/telegraf/v1/about_the_project/release-notes-changelog/)
8. [Telegraf — InfluxDB v3 Output Plugin: `sync` and WAL persistence](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/)
9. [InfluxDB 3 Core — Configure Telegraf: output plugins and compatibility APIs](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/)

*v3 output examples require Telegraf v1.38+. Disk buffering debuted in v1.32 and should be tested on your exact target release. Content has not yet passed the specialized STEP 6 NEW Content QA review.*
