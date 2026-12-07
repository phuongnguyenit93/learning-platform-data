# Monitoring Resources, Pending Data, and Resumability After Restarts

## 1. Real-World Scenario: Agent Restarts, Yet Data May Not Have Reached the Central Store

A platform team deployed **Prometheus Agent Mode** across three Kubernetes clusters to scrape metrics for `checkout`, `payment`, `kube-state-metrics`, and `node-exporter`, then push them to a central storage system via `remote_write`. No local Prometheus server was deployed for querying inside each cluster.

During a node upgrade, the Agent Pod restarted while the remote receiver was returning 503. Once the new Pod became Ready, the team observed:

- Target scraping worked, yet central Grafana still had missing metrics across the interruption window.
- The Agent consumed extra CPU and RAM while reading the WAL, recovering series state, and pushing backlog.
- WAL directory disk usage could be higher than normal while the receiver was slow.
- If the old Pod used ephemeral storage and the new Pod lost the WAL, unsent samples **had no remaining source to replay**.
- If the WAL was pruned during a prolonged outage, the receiver recovering **did not automatically recreate** lost samples.

This lesson belongs to the **Agent Mode** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It connects operating Prometheus from scraping, discovery/relabeling, and label design to remote write, TSDB, Grafana, performance, and cardinality. The focus is **monitoring resources, pending data, and verifying resumability after restarts**.

### Learning Objectives

After this lesson, you can:

1. Distinguish Agent Mode from Prometheus server regarding scraping, querying, rules, local storage, and remote write.
2. Locate the Agent WAL and explain why it requires persistent storage to recover across Pod/container restarts.
3. Measure CPU, memory, filesystem usage, append rates, and series/labels placing pressure on the Agent.
4. Monitor `samples_pending`, retries, failures, dropped samples, throughput, and remote-write lag.
5. Distinguish **queue pending** from **unread WAL**; know a full queue can block the remote reader.
6. Understand **WAL replay and post-restart state recovery**, including what is and is not guaranteed.
7. Interpret WAL/retention bounds accurately by version without treating a config number as an RPO guarantee.
8. Design dashboards/alerts at the central backend or an independent monitoring system.
9. Execute a restart/receiver-outage runbook, reconcile data, and identify sample loss.
10. Perform rough buffer/backlog sizing and verify safe rollbacks.

## 2. How Does Agent Mode Differ from Prometheus Server?

Prometheus Agent is still the **same Prometheus binary** with familiar scrape, target discovery, and relabeling logic, optimized to **forward samples** via remote write instead of storing history for local querying.

| Capability | Prometheus server | Prometheus Agent Mode |
| --- | --- | --- |
| HTTP scrape exporters | Yes | Yes |
| Service discovery and target relabeling | Yes | Yes |
| Metric relabeling and remote write | Yes | Yes |
| PromQL queries over local history | Yes | **No** |
| Local TSDB blocks/index serving queries | Yes | **No**, uses dedicated WAL |
| Recording rules running on instance | Yes | **No** |
| Alerting rules on instance | Yes | **No** |
| Web UI Targets/Service Discovery/Config | Yes | Yes, query capabilities limited |
| Persistent data directory | Local TSDB + WAL | **Agent WAL** |
| Using Grafana as a direct Prometheus query datasource | Yes | **No**, must use another ingest/query backend |

Agent **is not** a full Prometheus server with dashboards stripped off. It has no query engine for local data and evaluates neither alerting nor recording rules on the Agent itself.

### 2.1. Data and Agent Monitoring Diagram

~~~mermaid
flowchart LR
    E["Apps / exporters"] -->|"HTTP scrape"| A["Prometheus Agent"]
    SD["Discovery / relabeling"] --> A
    A --> WAL["Agent WAL<br/>Persistent path"]
    WAL --> R["Remote write reader"]
    R --> Q["Shard queues / batches"]
    Q -->|"HTTPS POST"| S["Remote receiver / TSDB"]
    S -->|"PromQL"| G["Grafana / Alerting"]
    A --> M["/metrics, Targets, logs"]
    M --> O["Independent monitoring<br/>or self-scrape then remote write"]
~~~

**Note:** if the Agent scrapes its own `/metrics` and ships self-metrics through the **exact same failing remote endpoint**, central dashboards can **lose visibility into the incident right when needed most**. A backup observation path is required—for example, monitoring Pods/nodes from another system and checking `/metrics` and logs directly during incidents.

### 2.2. What the Agent Cannot Execute Itself

You cannot execute:

~~~promql
rate(prometheus_agent_samples_appended_total[5m])
~~~

directly on the Agent as you would on Prometheus server. This PromQL expression must run on a **receiver with a query API** or another monitoring system that scraped the Agent's metrics.

The Agent still exposes operational metrics on HTTP `/metrics`; having a metrics endpoint **does not mean** the Agent provides `/api/v1/query` to run PromQL.

### 2.3. When Is Agent Appropriate?

Agent usually fits edge clusters, remote sites, or resource-constrained environments when:

- Only scraping and forwarding metrics to a central backend is needed.
- A reliable receiver and appropriate retry/backlog policies exist.
- Dashboards, aggregation/rules, and alerting operate centrally.
- Local historical querying is not needed during external disconnects.
- A dedicated WAL storage path, restart recovery, and pipeline monitoring are in place.

If a site requires **immediate local alerting while WAN is down**, Agent Mode alone does not meet that requirement. You need Prometheus server or an appropriate local alerting architecture.

## 3. Deploying Agent with an Explicit WAL Storage Path

### 3.1. Flags of Current Prometheus Releases

Current Prometheus documentation instructs enabling Agent mode via:

~~~bash
prometheus \
  --agent \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=0.0.0.0:9095
~~~

Meaning:

- `--agent`: enables Agent mode (verify `prometheus --help` on your installed binary).
- `--config.file`: scrape/discovery/remote write configuration.
- `--storage.agent.path`: directory for **Agent WAL**, not server TSDB blocks.
- `--web.listen-address`: HTTP address for Targets, Service Discovery, `/metrics`, and supported management endpoints.

Agent Mode docs show UI examples on port **9095**, while modern Prometheus CLIs have a general default listener on **9090**. This example **sets 9095 explicitly** to avoid divergence between docs and real configs. Never assume Agent listens on 9095 unless you pass that flag.

### 3.2. Minimal Scrape and Remote Write Configuration

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: production-a
    replica: agent-0

scrape_configs:
  - job_name: agent-self
    static_configs:
      - targets: ["127.0.0.1:9095"]

  - job_name: checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080
          - checkout-b:8080
        labels:
          service: checkout

remote_write:
  - name: primary
    url: https://metrics.example.com/api/v1/push
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 50
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
~~~

This is a **learning example**; the remote URL lacks auth/TLS, tenant headers, or credentials. Real backends may use a different path. `cluster`/`replica` labels must align with the central system's HA/dedup and uniqueness strategy.

**Watch out:** `agent-self` scrapes the Agent's own `127.0.0.1:9095/metrics`, which works inside the same network namespace. If another Pod scrapes the Agent, use a Service/DNS reachable across the network instead of copying `localhost`.

### 3.3. Never Use Server TSDB Paths for Agent

Differing flags:

| Flag | Purpose | Notes |
| --- | --- | --- |
| `--storage.agent.path` | Agent WAL | **Use in Agent Mode** |
| `--storage.agent.wal-compression` | Compress Agent WAL | Enabled by default currently |
| `--storage.agent.retention.min-time` | Minimum age before eligible for deletion in truncation | Current CLI default **5m** |
| `--storage.agent.retention.max-time` | Maximum age before forced deletion in truncation | Current CLI default **4h** |
| `--storage.tsdb.path` | Server TSDB | **For server mode**, never use to protect Agent WAL |

**Never blindly raise `retention.max-time` as a "4–24 hour resend guarantee" switch.** It is an age bound during truncation, while replay capability also depends on reader progress, WAL checkpoints, disk, queues, retries, label caches, and sender/receiver behavior. Setting larger values also increases disk needs.

### 3.4. Syntax Testing Before Startup

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

This command catches invalid YAML/schema. It **does not** prove the receiver is reachable or that post-restart WAL replay will lose zero samples.

Check:

~~~bash
prometheus --version
prometheus --help
~~~

Flags have changed across versions: older guides use `--enable-feature=agent`, while current CLI docs use `--agent`. Never copy commands verbatim from old docs without checking `--help` on your running binary.

## 4. What Is the Agent WAL and What Happens on Restart?

### 4.1. No TSDB Blocks for Local Querying

Unlike server mode with Head, index, and persisted blocks for queries, Agent streamlines storage down to a **dedicated WAL to receive and emit samples**. Agent needs series labels/metadata to package remote writes, without building a full local TSDB index for PromQL.

Consequently:

- The Agent can buffer data **temporarily on disk**.
- You cannot expect local historical querying when the receiver is down.
- Local WAL is not long-term storage equivalent to a remote TSDB.
- After restart, series state and valid remaining WAL can be rebuilt/replayed if the storage path survived.

### 4.2. Lifecycle of a Sample

~~~mermaid
flowchart TD
    S["Scrape sample"] --> W["Append to Agent WAL"]
    W --> R["Remote reader decodes series + samples"]
    R --> Q["In-memory shard queue"]
    Q --> H{"Receiver response?"}
    H -->|"2xx"| A["Record successful send"]
    H -->|"5xx / transient error"| T["Retry + backoff"]
    T --> Q
    H -->|"non-retryable 4xx"| D["Fail/drop per protocol"]
    A --> C["WAL cleanup when eligible"]
    W --> X["Restart: recover from remaining WAL"]
    X --> R
~~~

Fundamentals:

- **Data waiting in the RAM queue** is not all pending data; data not yet fetched by the reader may still sit in the WAL.
- **After restart**, in-memory queues vanish and are reinitialized. Remaining WAL on persistent disk is what enables recovery.
- **Retries are not infinite**, even when the receiver returns recoverable 5xx codes.
- **Successful ACK** follows remote protocol/receiver semantics; backend query visibility may lag slightly further.

### 4.3. Types of Restarts

| Scenario | Does WAL survive? | Expectation |
| --- | --- | --- |
| Process restart on same host, same data path | Usually yes | Agent can replay and continue |
| Container restart with persistent volume at exact path | Yes if volume intact | Can resume from applicable WAL |
| Pod rescheduled to another node, PVC reattached cleanly | Possibly yes | Depends on PVC, access mode, data integrity |
| New Pod with fresh `emptyDir` or lost ephemeral filesystem | **No** | Previously unsent samples cannot replay |
| Data path changed between deployment versions | Data exists at old path, unread by Agent | Creates gap just like lost volume |
| WAL truncated during prolonged receiver outage | Only newer segments remain | Older samples lost their resend source |
| Corrupt WAL, filesystem error | Uncertain | May fail startup/replay or lose a segment |
| Killed abruptly mid-write | WAL protects durably written entries | No guarantee un-fsynced trailing bytes survived |

**Rule:** "Pod Ready" does not mean "all pre-restart samples were delivered." Check remote-write progress, replay logs, and actual data at the receiver.

### 4.4. Clean Shutdown vs. Crash Differ

During controlled shutdown, Prometheus attempts to flush pending data per shutdown/flush-deadline policy. The CLI provides `--storage.remote.flush-deadline`, currently defaulting to ~`1m`. This is an **effort window for flushing**, not a promise the receiver will ingest an entire backlog in one minute.

Upon `SIGKILL`, OOM kill, or node power loss, there is no clean shutdown opportunity. Intact WAL on persistent disk aids recovery, yet replay logs and filesystem health must still be checked.

### 4.5. Post-Restart Catch-Up Takes Additional Time

Suppose:

~~~text
Agent down: 5 minutes
Normal ingest: 5,000 samples/s
Samples never scraped during 5 minutes ≈ 1,500,000
~~~

**You cannot replay samples that were never scraped** while the Agent was stopped. WAL only resends samples the Agent already ingested/recorded before going down; it cannot reconstruct application metrics from unscraped intervals.

If the receiver was also down, after the Agent restarts and the receiver recovers, remote write catch-up duration depends on excess send throughput. Clearly distinguish two gap types:

1. **Scrape gap:** Agent was stopped; no new samples exist to ship.
2. **Transport gap:** Samples were scraped yet are waiting in WAL/queues for remote delivery.

These two scenarios have different recovery plans.

## 5. Monitoring Agent Resources: CPU, RAM, Disk, and Network

Agent generally consumes fewer resources than Prometheus server because it skips query indexes and local TSDB blocks, yet it can still consume **significant CPU, RAM, and I/O** when scraping many targets, high-cardinality labels, or a slow remote receiver.

### 5.1. Resource Consumption Breakdown

| Resource | Load drivers | Signs of anomaly |
| --- | --- | --- |
| CPU | HTTP scrapes, exposition parsing, relabeling, WAL encoding, remote compression/serialization | CPU throttling, slow scrapes, falling send throughput |
| RAM | Service discovery, active series labels, WAL reader caches, shard queues, Go runtime | Rising RSS, heavy GC, OOMKilled |
| Disk | Agent WAL segments, checkpoints, temporary state | PVC nearly full, write/replay errors, WAL growing during slow receiver |
| Disk I/O | WAL appends, checkpoint/truncation, post-restart replay | Rising disk latency, slow startup |
| Inbound network | HTTP `/metrics` scrapes from exporters | Large bodies, timeouts, many targets |
| Outbound network | Remote Write POSTs, TLS, retries, exemplars/histograms | Rising egress, 429/5xx, timeouts |
| File descriptors | Scrape connections, remote HTTP connections, WAL files | Connection/file open errors |

Agent reduces Prometheus server overhead, yet **does not eliminate cardinality cost**. If every request carries an `order_id` label, the Agent must still ingest it, track label/WAL mappings, encode, and ship each series.

### 5.2. Monitoring Process CPU

At the backend, query the Agent's metrics if self-scraped or collected by another monitor:

~~~promql
rate(process_cpu_seconds_total{job="agent-self"}[5m])
~~~

Result units are **CPU-seconds/second**, roughly equal to average CPU cores utilized over the window. Only filter `job="agent-self"` if that exact job name exists in your config.

A CFS-throttled container may expose cAdvisor/kubelet metrics:

~~~promql
rate(container_cpu_cfs_throttled_seconds_total{
  namespace="monitoring",
  container="prometheus-agent"
}[5m])
~~~

This metric depends on kubelet/container runtime and version, and may be absent in some setups. It reports **seconds throttled per second**, not directly % of throttled requests; to compute throttled period ratios, check the corresponding periods counters.

### 5.3. Monitoring Process RAM and Go Heap

~~~promql
process_resident_memory_bytes{job="agent-self"}
~~~

~~~promql
go_memstats_heap_alloc_bytes{job="agent-self"}
~~~

~~~promql
go_goroutines{job="agent-self"}
~~~

- **Resident memory** tracks process RSS closely, ideal for comparing against container memory limits.
- **Heap alloc** reflects live Go heap objects, smaller than total RSS.
- **Goroutines** rising can reflect connection counts, shards, or code paths; do not jump to assuming a leak.

In Kubernetes, inspect `container_memory_working_set_bytes` and Pod `OOMKilled` states from cAdvisor/kube-state-metrics. If Agent process metrics ship through the exact receiver that went down, inspect `/metrics` directly and check independent Pod/node metrics.

### 5.4. Monitoring Agent WAL Disk

You cannot protect an Agent merely with server `--storage.tsdb.retention.time`. Monitor the **actual volume backing `--storage.agent.path`**.

**Read-only** check commands on an authorized host:

~~~bash
du -sh /var/lib/prometheus-agent
df -h /var/lib/prometheus-agent
~~~

In Kubernetes, when PVCs expose kubelet volume metrics, observe:

~~~promql
kubelet_volume_stats_used_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
~~~

~~~promql
kubelet_volume_stats_available_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
~~~

Verify metric/label names from your running kubelet/CSI. Some CSI drivers omit volume stats; fall back to node filesystem/PVC telemetry or approved manual checks.

**Never rely on `container_fs_usage_bytes`** as definitive telemetry for an external mounted PVC: container filesystem metrics primarily reflect the writable container layer, not the WAL volume itself.

### 5.5. Calculating Volume Utilization Percentage

When metrics for the same PVC report both `used` and `available`:

~~~promql
100 *
kubelet_volume_stats_used_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
/
(
  kubelet_volume_stats_used_bytes{
    persistentvolumeclaim="prometheus-agent-wal"
  }
  +
  kubelet_volume_stats_available_bytes{
    persistentvolumeclaim="prometheus-agent-wal"
  }
)
~~~

This is the usage ratio over reported `used + available`; it may not equal 100% of raw filesystem size due to reserved blocks or other data. If the two metrics have mismatched labels, fix vector matching rather than turning empty results into 0%.

### 5.6. Network and Retry Costs

When the receiver slows down, the Agent can increase outbound requests, compression, and TLS retries. Observe network egress from Pod/container metrics if exposed:

~~~promql
rate(container_network_transmit_bytes_total{
  namespace="monitoring"
}[5m])
~~~

Filter down to the specific Pod/cluster/replica, as overly broad queries double-count interfaces or include other containers. Also check remote-bytes-sent metrics if exported by your Prometheus version.

Rising CPU or bandwidth right after receiver recovery may simply be **backlog catch-up**, not necessarily a bug. Verify whether it represents successful throughput or a retry storm.

## 6. Internal Metrics Specific to the Agent WAL

Prometheus Agent Mode exposes metrics distinct from TSDB server. Current Agent source defines names like these; verify `/metrics` on your real binary before writing rules.

| Metric | Type | What to monitor |
| --- | --- | --- |
| `prometheus_agent_active_series` | Gauge | Active series managed in Agent WAL storage |
| `prometheus_agent_deleted_series` | Gauge | Series pending deletion from state/WAL |
| `prometheus_agent_samples_appended_total` | Counter vector, `type` label | Total samples appended to Agent WAL storage by sample type |
| `prometheus_agent_exemplars_appended_total` | Counter | Appended exemplars |
| `prometheus_agent_out_of_order_samples_total` | Counter | Failed out-of-order append attempts |
| `prometheus_agent_data_replay_duration_seconds` | Gauge | Time spent replaying on-disk data when Agent reopened |
| `prometheus_agent_truncate_duration_seconds` | Summary | WAL truncation duration |
| `prometheus_agent_corruptions_total` | Counter | Detected WAL corruption events |
| `prometheus_agent_checkpoint_creations_total` | Counter | Checkpoint creation attempts |
| `prometheus_agent_checkpoint_creations_failed_total` | Counter | Failed checkpoint creations |
| `prometheus_agent_checkpoint_deletions_total` | Counter | Checkpoint deletion attempts |
| `prometheus_agent_checkpoint_deletions_failed_total` | Counter | Failed checkpoint deletions |

### 6.1. Active Tracked Series

~~~promql
prometheus_agent_active_series
~~~

Large values or sharp spikes after a rollout can result from:

- Adding many targets.
- Excessive histogram buckets/dimensions.
- Dynamic labels like `uri="/orders/123"` or `request_id`.
- Pod/instance label churn.
- New exporter metrics or duplicated discovery.

This measures **active series in Agent WAL storage**, not server's `prometheus_tsdb_head_series`. Never sum or compare both metrics as identical quantities.

### 6.2. Agent Append Rate

Because the counter carries a `type` label, an aggregated query:

~~~promql
sum by(instance) (
  rate(prometheus_agent_samples_appended_total[5m])
)
~~~

Units are **samples/s**, summed across exported types, though inspect each type's name/semantics. If the same Agent is scraped by multiple monitors, avoid double counting.

To break down by type:

~~~promql
sum by(instance,type) (
  rate(prometheus_agent_samples_appended_total[5m])
)
~~~

With native histogram samples, do not equate one histogram sample with one classic bucket series. They carry different storage and transport costs on both sender and receiver.

### 6.3. Post-Restart Replay

~~~promql
prometheus_agent_data_replay_duration_seconds
~~~

This gauge records how long it took to replay on-disk data at last startup—**not how many seconds the Agent was down** or current remote-write lag.

If it jumps from a few seconds to minutes after an upgrade/receiver outage, inspect:

- Accumulated WAL segments/checkpoints.
- Disk IOPS and PVC latency.
- CPU limits/throttling.
- Series label churn and large WAL size.
- Logs for replay/CRC/record-format errors.
- Whether the Agent is running a version/schema compatible with the existing WAL.

Never wrap replay duration gauge in `rate()` to alert on "latency per second."

### 6.4. WAL Corruption and Checkpoint Failures

~~~promql
increase(prometheus_agent_corruptions_total[1h])
~~~

~~~promql
increase(prometheus_agent_checkpoint_creations_failed_total[1h])
~~~

~~~promql
increase(prometheus_agent_checkpoint_deletions_failed_total[1h])
~~~

If these counters rise, inspect logs, filesystems, and volume copies. **Never edit WAL binaries or delete checkpoints manually** while the Agent is writing.

### 6.5. WAL Truncation Duration

~~~promql
prometheus_agent_truncate_duration_seconds
~~~

This is a **summary**, exposing `_sum` and `_count` series. You can compute average truncation duration over a window with sufficient events:

~~~promql
rate(prometheus_agent_truncate_duration_seconds_sum[1h])
/
rate(prometheus_agent_truncate_duration_seconds_count[1h])
~~~

With infrequent truncation, a 1-hour window may contain zero events and return empty/NaN. Do not interpret NaN as zero, and avoid aggregating summary quantile labels across replicas.

### 6.6. Do Not Confuse Agent Metrics with Server Metrics

| On Agent | On server mode |
| --- | --- |
| `prometheus_agent_active_series` | `prometheus_tsdb_head_series` |
| `prometheus_agent_samples_appended_total` | `prometheus_tsdb_head_samples_appended_total`, if exported by server version |
| Agent WAL path and checkpoint stats | Server TSDB Head/WAL/blocks metrics |
| No local PromQL engine | Has local PromQL engine |

If an imported server dashboard queries `prometheus_tsdb_head_series` which Agent does not export, **No data does not mean Agent has 0 series**. Adapt dashboards for Agent Mode.

## 7. Monitoring the Remote Write Queue and Unsent Data

### 7.1. Key Metrics

| Metric | Operational question |
| --- | --- |
| `prometheus_remote_storage_samples_pending` | How many samples sit in memory shard queues? |
| `prometheus_remote_storage_samples_total` | How many float samples were sent successfully? |
| `prometheus_remote_storage_samples_retried_total` | How many samples retried due to recoverable errors? |
| `prometheus_remote_storage_samples_failed_total` | How many samples failed non-recoverably? |
| `prometheus_remote_storage_samples_dropped_total` | How many samples were dropped by reason/policy? |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Latest data timestamp sent successfully? |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Timestamp of latest enqueued samples? |
| `prometheus_remote_storage_shards` | How many shards are active? |
| `prometheus_remote_storage_shards_desired` | How many shards does the Agent want to use? |
| `prometheus_remote_storage_sent_batch_duration_seconds` | How long did sending a batch take? |

**Names/labels are version-dependent.** Inspect Agent `/metrics`, especially when using native histograms/exemplars/remote write v2, which introduce separate counters and schemas. An empty PromQL vector may mean the metric is absent, not 0.

### 7.2. Pending

~~~promql
prometheus_remote_storage_samples_pending
~~~

With multiple remote endpoints, group by the actual label. If `remote_name` exists:

~~~promql
sum by(remote_name) (
  prometheus_remote_storage_samples_pending
)
~~~

Do not collapse all replicas into one line and hide a broken endpoint. Notably, **pending counts only samples already pulled into shard queues**, not unread data waiting in the WAL.

### 7.3. Retried, Failed, and Dropped Samples

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
~~~

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_failed_total[5m])
)
~~~

~~~promql
sum by(remote_name,reason) (
  increase(prometheus_remote_storage_samples_dropped_total[1h])
)
~~~

- Retries typically climb on HTTP 5xx and network timeouts/failures.
- Non-recoverable failures can stem from 400/401/403/404/413.
- Drops can stem from write relabeling, `sample_age_limit`, or other implementation reasons.

Never say "zero retries means complete data." Samples may be dropped/failed before retry, or the sender may not even reach the send step.

### 7.4. Sent Throughput

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_total[5m])
)
~~~

Units are samples/s per remote-write success counter. For native histograms/exemplars, inspect their **respective type-specific metrics** to measure full transmitted data.

To verify catch-up, compare sent throughput against Agent samples appended/s for the same endpoint scope (and post-filtering). Never subtract two vectors with mismatched label sets and assume empty means zero difference.

### 7.5. Timestamp Lag

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Result is **seconds** since the newest successfully sent sample timestamp. Yet if input emits no new samples, a rising value does not prove a receiver error. Also verify newly initialized gauges, clock skew, and exporter timestamps.

Another check:

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

The highest enqueued timestamp can freeze when shard queues fill and block the WAL reader. Thus **enqueue–sent lag can underestimate WAL backlog**. Check source append rates, WAL reader logs/metrics, and remote timestamps during incidents.

### 7.6. Shard Concurrency and Memory

~~~promql
prometheus_remote_storage_shards
~~~

~~~promql
prometheus_remote_storage_shards_desired
~~~

When desired hits `max_shards` while the receiver returns 429/5xx from overload, raising `max_shards` usually **makes things worse**. Each shard consumes queue buffers and resources; memory grows roughly with:

~~~text
number_of_shards × (capacity + max_samples_per_send)
~~~

This counts relative buffer slots, **not RAM bytes**. Series label caches, protocol objects, Go heap, and histogram/exemplar sample overhead also contribute.

### 7.7. Backpressure on the WAL Reader

When a shard fills, the remote-write reader can be **blocked from feeding other shards from the WAL**. Then:

- The local Agent may keep scraping/appending to WAL.
- Memory `samples_pending` hits a ceiling and stops rising.
- WAL backlog grows past the reader's position.
- Once the receiver recovers, the sender needs extended catch-up time.
- Prolonged outages can exceed retention bounds and forfeit replayability.

**Key insight:** `samples_pending` **is not total samples awaiting delivery in WAL**. Check timestamp lag, ingest rate, receiver capacity, and WAL retention.

## 8. Unsent Data Bounds and Post-Restart RPO

### 8.1. Why Never Claim Agent Has an Infinite WAL Buffer?

Prometheus **Agent Mode** docs describe roughly **two hours of buffering** as a practical boundary of WAL-based remote write in that design. **Remote Write Tuning** docs likewise warn that extended receiver downtime leads to WAL compaction/truncation and lost unsent samples.

Meanwhile, **current Prometheus CLI** docs list dedicated Agent flags:

~~~text
--storage.agent.retention.min-time   default: 5m
--storage.agent.retention.max-time   default: 4h
~~~

These two parameters set minimum/maximum ages before samples are eligible/forced for deletion **when WAL truncation runs**. They do not mean "after 4 hours 100% of samples will automatically resend."

Read the distinction accurately:

- **Roughly two hours** in Agent/remote write guides is a **practical recovery warning** and conservative operational guideline.
- **4h `max-time` in current CLI** is the **maximum Agent WAL age threshold during truncation**, not a guaranteed RPO.
- **5m `min-time`** is the floor before data is considered for removal, not the maximum minutes a sender can hold data.
- Sample recoverability cannot be guaranteed from a flag alone if the receiver rejected 4xx, filters dropped samples, the Agent lost its volume, or the WAL corrupted.
- Real behavior **must be verified on your exact Prometheus version, startup flags, workload, and restart/outage tests**.

When setting alerts, pick conservative thresholds early enough for on-call action instead of waiting 2h or 4h hoping zero data is lost.

### 8.2. Short Restart with Durable WAL

~~~text
10:00  Agent scrapes and appends to Agent WAL
10:01  Remote receiver slows; Agent accumulates pending
10:03  Agent stopped/restarted
10:04  New Agent opens the exact Agent WAL path
10:04+ WAL/state replayed, remote queues reinitialized
10:05+ Agent resumes scraping and sends readable remaining data
10:??  Backlog drains if receiver has enough throughput
~~~

This is the **expected model**, not a sample-by-sample delivery guarantee if 4xx/drops/WAL truncation occurred or bytes were not durably flushed before a crash.

Data unscraped while the Agent was stopped from 10:03–10:04 **is not in the WAL**, so restarts/replays cannot recreate nonexistent samples.

### 8.3. With Ephemeral Storage

~~~text
10:00 Agent A buffers 500,000 unsent samples
10:03 Pod/host terminated, ephemeral WAL deleted
10:04 Agent B starts with empty data-agent/
10:05 Agent B scrapes and sends fresh samples
~~~

Samples inside the **deleted WAL** cannot recover merely because the receiver comes back up. Pod Ready, stable CPU, and rising post-restart send rates do not prove historical data finished sending.

### 8.4. When the Receiver Is Down Too Long

Even on a persistent WAL path, once unsent data is removed by WAL truncation or exceeds `sample_age_limit`, the Agent lacks persisted historical TSDB blocks to query/backfill like server mode.

If the organization requires RPO = 0 across multi-hour/multi-day outages, design product-appropriate buffering/HA/replay/backfill architectures instead of merely picking Agent and raising `capacity`.

### 8.5. Different Types of Data Loss

| Gap type | Cause | Automatically replayed via Agent WAL? |
| --- | --- | --- |
| Agent stops scraping while process is down | No samples collected | **No**, never existed |
| Scrape timeout/target down | Target failed ingestion | No valid scraped data to send |
| Brief receiver 503 | Samples remain in WAL/queue | **Possibly**, if retried and WAL intact |
| Ephemeral WAL lost on restart | Unsent files deleted | **No** |
| WAL truncated after long outage | Old samples gone from WAL | **No** |
| Non-retryable HTTP 400/401/403 | Batches rejected/discarded | Typically **no** automatic retry |
| `write_relabel_configs` drop | Intentional policy drop | No, per policy |
| `sample_age_limit` drop | Sample exceeded configured age | No |
| Receiver ingested yet queries lag | Backend indexing/query delay | Not necessarily lost; inspect receiver |

## 9. Sizing: Throughput, Buffers, WAL Disk, and Catch-Up

### 9.1. Sample Collection Rate

Suppose Agent scrapes:

~~~text
Steady emitting series: 120,000
Scrape interval: 15 seconds
Incoming sample rate ≈ 120,000 / 15 = 8,000 samples/s
~~~

This is an **estimate**, as sample types, scrape errors, skipped metrics, target churn, and mixed scrape intervals change real rates. Measure true rate with:

~~~promql
sum(rate(prometheus_agent_samples_appended_total[5m]))
~~~

when the Agent exposes this metric and is properly monitored.

### 9.2. Backlog When Remote Stops Accepting

If the receiver goes down for 20 minutes:

~~~text
R_in = 8,000 samples/s
T = 20 × 60 = 1,200s
Logical backlog ≈ 8,000 × 1,200
                = 9,600,000 samples
~~~

This figure **is not** the direct value of `prometheus_remote_storage_samples_pending`. Pending is capped by shard queues; unread backlog remaining in the WAL can be much larger.

### 9.3. Calculating Required Catch-Up Speed

If upon receiver recovery:

~~~text
Successful R_out = 12,000 samples/s
New samples still arriving = 8,000 samples/s
Excess throughput = 4,000 samples/s

T_catch_up ≈ 9,600,000 / 4,000
           = 2,400s ≈ 40 minutes
~~~

A 20-minute outage can take **another 40 minutes afterward** for remote queries to catch up. If `R_out <= R_in`, backlog cannot drain to 0 under those conditions.

This is logical math; reality also involves 429/5xx, retries, GC, remote quotas, histograms, caches, network, and potentially expired WAL samples.

### 9.4. Sizing WAL Disk from Measured Telemetry

Never apply a single fixed bytes/sample factor across all workloads. Native histograms, labels/churn, WAL compression, and checkpointing change footprint. Better approach:

1. Measure WAL disk usage and growth rate with a healthy receiver in staging.
2. Measure WAL bytes growth while pausing receiver ingestion in the lab.
3. Use observed bytes/s as the sizing input.
4. Add headroom for checkpoints, WAL truncation, and workload spikes.
5. Test PVC survival across Pod restarts/reschedules.

Illustrative example:

~~~text
WAL disk growth while receiver down: 500 KiB/s (assumed measurement)
30-minute outage = 1,800s
WAL growth ≈ 500 × 1,800 KiB
           = 900,000 KiB ≈ 879 MiB
~~~

500 KiB/s **is not a Prometheus default**. A high-cardinality Agent can grow far faster. Use real measurements to set PVC capacity.

### 9.5. Memory of Remote Shards

Relative estimation formula:

~~~text
Queue buffer units ≈ number_of_shards ×
                     (capacity + max_samples_per_send)
~~~

Example:

~~~text
shards=20
capacity=10,000
max_samples_per_send=2,000
buffer units ≈ 20 × 12,000 = 240,000
~~~

This **is not 240,000 bytes of RAM**. The Agent also caches series references/labels; cardinality and churn can push RSS higher than expected. When raising `capacity` or `max_samples_per_send`, tune `max_shards` alongside memory limits.

### 9.6. Capacity Is Not Throughput

A queue with `capacity=100,000` while the receiver is completely down still delivers zero samples. High capacity merely lets the reader enqueue longer before blocking, trading off higher RAM. Once the receiver recovers, bottlenecks shift to CPU/network/remote quotas and batch latency.

## 10. Kubernetes: Persisting WAL Across Pod Restarts

### 10.1. Greatest Risk Is Mounting the Wrong Path

In Kubernetes, container writable layers and most `emptyDir` types are **ephemeral** per Pod lifecycle. To recover scraped yet unsent samples across Pod recreation/rescheduling, the WAL must live on storage that persists and reattaches to the new Pod.

A PVC generally works if the StorageClass, access mode, filesystem, and attach/detach behavior meet requirements. Never assume PVC automatically equals zero data loss: volumes can be lost, corrupted, or mis-mounted, and WAL remains bounded by retention/truncation.

### 10.2. Example StatefulSet with `volumeClaimTemplates`

**Abbreviated learning example**; ConfigMap `prometheus-agent-config` must be created separately in the lab, mounting config at the exact path:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: prometheus-agent
  namespace: monitoring
spec:
  serviceName: prometheus-agent
  replicas: 1
  selector:
    matchLabels:
      app: prometheus-agent
  template:
    metadata:
      labels:
        app: prometheus-agent
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: prometheus
          image: quay.io/prometheus/prometheus:v3.7.0
          args:
            - --agent
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.agent.path=/var/lib/prometheus-agent
            - --web.listen-address=0.0.0.0:9095
          ports:
            - name: http
              containerPort: 9095
          startupProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
            failureThreshold: 18
          readinessProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: agent-wal
              mountPath: /var/lib/prometheus-agent
      volumes:
        - name: config
          configMap:
            name: prometheus-agent-config
  volumeClaimTemplates:
    - metadata:
        name: agent-wal
      spec:
        accessModes: [ReadWriteOnce]
        resources:
          requests:
            storage: 20Gi
~~~

**Important:** image tag and 20Gi are examples only; choose based on real version/storage policies. You also need a matching headless Service for `serviceName`, ConfigMap, RBAC/ServiceAccount if using Kubernetes SD, `securityContext`/volume permissions, network policies, and resource requests/limits. Never deploy this manifest verbatim to production.

### 10.3. What This Configuration Targets

- `replicas: 1`: one Agent instance uses one WAL path for that StatefulSet ordinal. Never let two processes write to the same Agent WAL directory.
- `volumeClaimTemplates`: stores WAL on a PVC bound to the Pod ordinal so a recreated Pod reattaches the same volume.
- `mountPath` matches `--storage.agent.path` **exactly**.
- `terminationGracePeriodSeconds` allows enough time for clean shutdown/flush under normal conditions; **not a guarantee the entire backlog drains**.
- `startupProbe` allows longer Agent startup during WAL replay; tune thresholds from real measurements.
- `readinessProbe` verifies Agent HTTP readiness, not whether the receiver caught up on backlog.

### 10.4. Do Not Tie Readiness to "Remote Backlog Equals 0"

If readiness turns false until remote backlog equals 0, a prolonged remote outage marks the Pod Unready even though the Agent scrapes and writes WAL fine. Depending on orchestration, that can disrupt scheduling or hide Agent diagnostics.

Keep two concepts separate:

- **Agent ready to scrape and accept config**: local lifecycle/readiness.
- **Remote delivery healthy**: lag/failures/drops/receiver-side metrics and RPO.

### 10.5. Security and Access Control

- The WAL volume can hold sensitive metadata/labels; restrict access, backups, and log exposure.
- Remote write credentials require Secrets/external secrets managers; never commit real tokens into ConfigMaps.
- Restrict egress to the receiver with network policies; enforce TLS/CA/mTLS.
- An Agent must mount only the data path it owns; never share across multiple writers.
- Verify container `securityContext`/UID/GID can write to the PVC without excessive privileges.
- If PVC backing uses a network filesystem, verify semantics and vendor support for Agent WAL; avoid assuming any RWX mount is safe.

## 11. Safe Restart Procedure and Recovery Verification

### Step 1 — Define Scope Before Acting

Record:

~~~text
Agent cluster/replica:
Remote endpoint/name/tenant:
Prometheus binary version:
--storage.agent.path:
PVC/host volume:
Restart reason:
Last successful send timestamp:
Current pending/retry/failed counters:
Receiver health:
Time of last successful scrape:
~~~

Verify whether the remote endpoint is healthy or down. If the receiver is down long-term and backlog risks loss, never restart arbitrarily trying to "fix lag."

### Step 2 — Check Config and Storage

Before rollout, from an authorized environment:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Read-only disk checks:

~~~bash
df -h /var/lib/prometheus-agent
du -sh /var/lib/prometheus-agent
~~~

Check PVC/PV binding, mount permissions, disk headroom, access mode, and Pod scheduling. Never change the WAL path across versions without a supported migration plan.

### Step 3 — Capture Baseline Metrics

Example direct read from the Agent on port 9095:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:9095/-/ready
curl --fail --silent --show-error http://127.0.0.1:9095/metrics
~~~

`localhost` only applies inside the same host/network namespace where the Agent listens. From a laptop or another Pod, use an authorized Service/port-forward.

Record series count, samples appended/s, pending, highest sent timestamp, retries, failed/dropped, disk, and CPU/RSS beforehand.

### Step 4 — Controlled Stop

Use your organization's approved rolling restart/redeploy flow. Ensure **two Agents never write to the same WAL path** during transition. On shutdown, `--storage.remote.flush-deadline` bounds flush attempts; never assume one minute drains millions of samples.

Avoid `SIGKILL` as a first resort if a clean stop is possible. Even after a clean shutdown, verify receiver progress post-restart.

### Step 5 — Verify Restart Startup

Observe:

- Agent process/Pod Running and ready.
- Config reload or parse succeeded.
- WAL/checkpoint read logs show zero corruption.
- `prometheus_agent_data_replay_duration_seconds`.
- `prometheus_agent_corruptions_total` and checkpoint failures.
- Volume mount/path accurate and WAL not unexpectedly empty.
- Service discovery/Targets contain expected endpoints.

If the Agent fails startup due to WAL corruption or permissions, **never wipe the entire WAL by default**. Prioritize controlled snapshots/backups, inspect logs, and follow the recovery runbook.

### Step 6 — Wait for Catch-Up and Verify

After startup, monitor:

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

If the remote receiver is healthy, the sent timestamp should steadily catch up toward new samples. Watch HTTP error logs, WAL progress, and CPU/memory while catching up.

If those metrics ship only through the failing remote endpoint, read Agent `/metrics` directly or use an independent monitoring path; do not rely on a blinded remote dashboard.

### Step 7 — Reconcile the Restart Window

Query the central backend on the same metrics/labels across:

~~~text
15 minutes before restart
During Agent downtime
30–60 minutes after restart
After queue catches up
~~~

Goal is distinguishing:

- **Scrape gap** while the Agent was stopped.
- **Transmission lag** (samples arriving afterward with historical timestamps).
- **Data loss** if WAL was lost/expired or rejected by the receiver.

Never declare "recovery=PASS" solely because the Pod is Ready, pending is low, or a few new series appear. Reconcile **actual remote data** and alerting/SLI state.

## 12. Alerting and Dashboards When the Agent Cannot Run PromQL

Agent Mode **does not evaluate recording/alerting rules**. The PromQL rules below belong strictly on a **central Prometheus server/backend capable of querying/rule evaluation**, or an independent monitoring system scraping Agent `/metrics`.

### 12.1. Alerting When Remote Write Stalls While New Samples Arrive

Illustrative example:

~~~yaml
groups:
  - name: agent-forwarding
    rules:
      - alert: AgentRemoteWriteStalled
        expr: |
          (
            time() -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds
            > 600
          )
          and on(job, instance)
          (
            sum by(job, instance) (
              rate(prometheus_agent_samples_appended_total[5m])
            ) > 0
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Agent remote write is falling behind new data"
          description: "Check receiver, WAL, shards, and volume."
~~~

Explanation:

- `time() - highest_sent_timestamp` measures age of the last successfully sent sample timestamp.
- Positive appended rate avoids firing when an Agent receives zero new samples from an idle workload.
- `and on(job,instance)` requires matching labels on both metrics; if datasources relabeled series differently, **adjust matching labels**.
- Lag 600s and `for: 5m` are examples; tune thresholds against RPO and resources.

**This alert is incomplete** if the remote backend itself is down and Agent metrics stop reaching it. The rule loses input and goes **No data** instead of firing. An independent/external Agent health path is required.

### 12.2. Non-Retryable Failures

~~~yaml
- alert: AgentRemoteWriteNonRecoverableSamples
  expr: |
    increase(prometheus_remote_storage_samples_failed_total[10m]) > 0
  for: 1m
  labels:
    severity: critical
  annotations:
    summary: "Remote write hit non-retryable sample failures"
~~~

`failed_total` naming and per-sample-type accounting can change by version. Add type-specific counters if using native histograms/exemplars.

### 12.3. WAL Corruption or Checkpoint Failures

~~~yaml
- alert: AgentWALCorruption
  expr: |
    increase(prometheus_agent_corruptions_total[1h]) > 0
  for: 0m
  labels:
    severity: critical
  annotations:
    summary: "Agent WAL detected corruption"
~~~

Cross-check with logs and filesystems. Never wipe the WAL automatically when this alert fires.

### 12.4. Did the Agent Restart?

If process metrics are scraped and delivered reliably:

~~~promql
changes(process_start_time_seconds{job="agent-self"}[30m]) > 0
~~~

This identifies process start timestamp shifts **within observed data**, though it misses restarts if monitoring input vanishes throughout the outage. Cross-check Kubernetes restart counts, Pod events, image rollout history, and Agent logs.

### 12.5. Low PVC Free Disk

When kubelet exports capacity and available bytes:

~~~promql
100 *
kubelet_volume_stats_available_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
/
kubelet_volume_stats_capacity_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
< 15
~~~

Units are **% free space**. This example uses 15% for early warning; tune thresholds against WAL growth rate, headroom, intervention time, and actual filesystem size. The query returns No data if the CSI does not export volume stats.

### 12.6. Essential Dashboard Panel Groups

| Panel group | Metrics / source | What to inspect |
| --- | --- | --- |
| CPU | `process_cpu_seconds_total`, container CPU/throttling | Is CPU saturation slowing scrapes/sends? |
| Memory | RSS, Go heap, container working set, OOM events | Are queue/cache buffers exceeding limits? |
| Active series | `prometheus_agent_active_series` | Is cardinality or churn climbing? |
| Append rate | `prometheus_agent_samples_appended_total` | Are metrics still ingesting steadily? |
| WAL health | Replay duration, corruption/checkpoints, disk/PVC | Can restarts read WAL and does disk have headroom? |
| Queue pressure | Pending, shards, desired shards, retries | Is sender bottlenecked or receiver overloaded? |
| Delivery progress | Highest sent timestamp, throughput, failed/dropped | Is there risk of data loss? |
| Receiver health | 429/5xx, ingestion delay, tenant quota | Does receiver have catch-up capacity? |
| Completeness | Receiver SLI queries, expected targets | Any data holes from Agent downtime or WAL expiry? |

**Operational note:** dashboards must have at least one data path independent of the remote receiver being monitored. Relying solely on metrics pushed through a failing receiver risks losing visibility during incidents.

## 13. Troubleshooting: Pinpointing Faults in Agent, WAL, or Receiver

| Symptom | Possible cause | How to isolate |
| --- | --- | --- |
| Pod Ready yet central Grafana shows No data | Queue catching up, auth, tenant, or label mismatch | Check remote timestamps, failed/dropped, and receiver |
| Agent `/metrics` returns data, remote shows none | Remote write stalled or filtering samples | Check `remote_write`, retries, auth, write relabel |
| CPU spikes on receiver recovery | Catch-up/compression and more shards | Compare sent throughput vs. appended rate |
| RSS climbs steadily across rollouts | Series churn, label caches, many queues | Inspect active series, Go heap, shards |
| OOMKilled after raising capacity | Memory queues/batches/cache exceeded limit | Lower tuning or provision justified memory |
| PVC/WAL disk nearly full | Remote outage, high appends, slow cleanup | Check disk growth, WAL flags, and receiver status |
| Slow startup after restart | Large WAL replay, slow disk I/O, or errors | Check replay duration, logs, PVC metrics |
| High replay duration despite healthy receiver | Large WAL, CPU/I/O limits, or label churn | Monitor startup phase then sent lag |
| WAL corruption metrics rising | Corrupt records, disk/FS errors | Preserve evidence, snapshot/read-only copy, runbook |
| Old WAL missing after restart | Path changed or ephemeral volume lost | Compare flags, mounts, PVC/PV IDs |
| `prometheus_agent_active_series` empty on server dashboard | Querying wrong source metric or remote down | Read Agent `/metrics` directly |
| Local Agent cannot execute PromQL | Agent Mode intentionally lacks local querying | Query central backend |
| Receiver returns 401/403 | Bad credentials/tenant/ACL | Fix secret/auth, quantify permanent sample failures |
| Receiver returns 429 | Quota/throttling | Compare ingest rate against backend quota |
| Receiver returns 503 | Backend/gateway outage | Inspect receiver logs/readiness |
| Receiver returns 400 | Invalid protocol/message schema/labels | Verify remote write 1.0/2.0 compatibility |
| Receiver returns 413 | Batch too large | Tune `max_samples_per_send`/limits |
| Pending stuck at ceiling | Shards full, WAL reader blocked | Measure sent lag, WAL writer/reader progress |
| Pending = 0 yet timestamps stale | No new samples, unread WAL, or wrong metric | Check append input + `/metrics` |
| Desired shards hits max | Sender wants higher concurrency | Check receiver capacity before raising max |
| Clean restart yet downtime data missing | No scraping while process stopped | Cannot WAL-replay ungenerated samples |
| Restart lost prior backlog | Lost PVC/volume or WAL truncation | Check persisted path, checkpoints, logs |
| One replica has data, other has gap | Two independent WALs/queues | Investigate each replica/`remote_name` individually |
| Disk drops fast while receiver healthy | WAL cleanup after ACKs | Normal, though verify data at remote |
| Dashboard queries lag despite rising sends | Receiver ingest/index/query latency | Check receiver SLOs and read-after-write lag |
| Image upgrade fails reading WAL | Version/format/permission change | Inspect logs, planned rollback, and backup |

### 13.1. When Agent Restarts Repeatedly

1. Identify exit reason: `OOMKilled`, `CrashLoopBackOff`, liveness probe, config parse error, WAL corruption, or PVC permissions.
2. On OOM, inspect memory limits, active series, queue buffers, and Go heap.
3. On permission errors, verify `securityContext`, volume ownership, and read/write mounts.
4. If startup lags due to replay, tune `startupProbe` appropriately without disabling data safeguards.
5. Never delete the WAL immediately upon seeing a crash loop.
6. If rolling back the binary, verify the older release can read the WAL format before downgrading.

### 13.2. When Remote Receiver Is Down Yet Agent Scraping Remains Healthy

A common state:

~~~text
Local Agent:
  /-/ready   = OK
  targets    = UP
  WAL append = continues

Remote receiver:
  POST = 503
  samples pending = rising/at ceiling
  highest sent timestamp = frozen
~~~

The Agent keeps ingesting data, yet **cannot wait indefinitely**. Fix the remote endpoint, monitor WAL disk/truncation, and prepare post-recovery reconciliation.

### 13.3. When Restarting After a Prolonged Outage

Separate:

- **Unscraped gaps** while the process was down.
- **Scraped data not yet accepted by the receiver**.
- **Data dropped due to 4xx or policy**.
- **Data still catching up** rather than lost.
- **Gaps from receiver query/tenant/retention**, not transport.

Only conclude data loss after verifying receiver progress, WAL/failed/dropped counters, and queries with identical selectors/time ranges.

## 14. Hands-On Simulation in an Isolated Lab

Execute these exercises **only in an authorized lab/staging environment**. Never induce a production receiver outage or wipe volumes holding real metrics for testing.

### 14.1. Lab A — Agent Preserving WAL Across Container Restart

Setup:

- An Agent running `--agent` and an explicit `--storage.agent.path`.
- A durable volume for that path.
- An exporter with a steady sample rate.
- A remote-write-compatible receiver.
- A query/monitoring system to inspect Agent metrics.

Execution:

1. Record `process_start_time_seconds`, Agent active series, and WAL directory size.
2. Observe steady sample ingestion at the receiver.
3. Temporarily induce lab-only 503s on the receiver to build a small backlog.
4. Gracefully stop the Agent and restart it with the exact same WAL volume/path.
5. Inspect replay logs and `prometheus_agent_data_replay_duration_seconds`.
6. Restore the receiver; measure `samples_total`, highest sent timestamp, and lag.
7. Query the receiver across pre- and post-restart windows to distinguish backfilled samples from the scrape gap.
8. Document evidence that replay never fabricates samples during the unscraped downtime.

**PASS criteria:** Agent reads the exact volume, zero corruption, delivery advances post-recovery, and every missing interval is explicitly explained (not merely Pod Ready).

### 14.2. Lab B — Losing the WAL Volume

Repeat with the same config using an **ephemeral lab volume**, not a production PVC. Pause the receiver briefly, let the Agent append samples, then destroy the Pod/data path per test workflow.

Expected:

- New Agent starts with an empty WAL.
- Only fresh samples after startup are forwarded.
- Old unsent samples lose their replay source.
- Remote backend keeps a gap even with Agent Pod Running/Ready.

**Never delete real WALs to prove this**; a fresh lab environment with synthetic data suffices.

### 14.3. Lab C — Sizing the Memory Queue

Run with a steady input workload:

~~~yaml
queue_config:
  capacity: 4000
  max_samples_per_send: 1000
  max_shards: 5
~~~

Then test:

~~~yaml
queue_config:
  capacity: 8000
  max_samples_per_send: 1000
  max_shards: 5
~~~

Holding other variables constant, compare:

- Memory RSS/heap.
- Peak pending queue.
- CPU.
- Receiver throughput.
- Catch-up time.
- WAL disk growth and errors.

If doubling capacity fails to raise successful send throughput, you likely only increased RAM consumption without fixing the receiver bottleneck.

### 14.4. Lab D — Observing Behavior Without Input Data

Temporarily stop the lab exporter without touching the receiver. Check:

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

It may rise simply because **no new samples exist**, even while the receiver is healthy. Lesson: an alert checking only `time() - sent_timestamp` can false-positive; guard with incoming sample rates and target inventory.

### 14.5. Lab E — Misconfigured Protocol/Credentials

Against a mock receiver, test a wrong endpoint path/401 and observe failure counters and logs. Never test with production secrets. Contrast with recoverable 503s:

- 4xx (excluding 429 depending on config) generally do not retry.
- Restarting the Agent does not turn permanently failed batches into delivered data.
- Fix root cause and assess data gaps.

## 15. Self-Assessment Exercises with Answers

### Exercise 1 — Agent vs. Server

Does Agent Mode allow running PromQL directly against a local TSDB and evaluating recording rules?

**Answer:** No. Agent maintains only a dedicated WAL for scraping/remote write; querying and rule evaluation require another backend.

### Exercise 2 — Health Checks

If GET `http://localhost:9095/metrics` on the Agent container returns metrics, can you conclude the remote backend received everything?

**Answer:** No. That only proves the self-telemetry endpoint works. Verify remote-write progress and receiver queries.

### Exercise 3 — Which Path Needs the PVC Mount?

You run `--storage.agent.path=/var/lib/prometheus-agent`. The Pod mounts a PVC at `/data`, leaving `/var/lib/prometheus-agent` on the ephemeral layer. Is it safe across reschedules?

**Answer:** No. The PVC must mount at the exact path the Agent uses, or update the flag to match the mount path.

### Exercise 4 — Unscraped Data

Agent is down five minutes while the exporter stays up. Will post-restart WAL replay recreate samples for those five minutes?

**Answer:** No. WAL only replays samples **already collected and written by the Agent**; unscraped samples do not exist.

### Exercise 5 — WAL Intact, Receiver Down

Receiver returns 503 for 10 minutes; Agent restarts onto the same persistent WAL. Can it backfill?

**Answer:** Possibly, if the WAL stays valid and the sender retries cleanly before data is dropped/expired. Verify actual lag/receiver state without promising unconditionally.

### Exercise 6 — Low Queue Pending

`samples_pending` is 0 while remote lag is large. Does that mean the remote has no backlog?

**Answer:** No. The WAL may remain unread, the Agent may receive no new samples, or the metric name changed by version. Inspect source appends, highest timestamps, and WAL progress.

### Exercise 7 — Queue Full

One shard queue is full. Can the reader continue pulling samples endlessly from the WAL into other shards?

**Answer:** No. Prometheus docs note a full queue can block reading WAL entries into shards, creating backpressure.

### Exercise 8 — Active Series

Does the Agent expose an equivalent to server's `prometheus_tsdb_head_series`?

**Answer:** It has its own metric like `prometheus_agent_active_series`; semantics cover series managed by the Agent WAL—do not confuse with server head metrics.

### Exercise 9 — Replay Duration

Does `prometheus_agent_data_replay_duration_seconds=120` mean the Agent was down for exactly 120 seconds?

**Answer:** No. It measures the **time spent reading/replaying data at startup**, not downtime.

### Exercise 10 — CPU During Catch-Up

Agent CPU rises after the receiver recovers while send throughput exceeds incoming rate. Is that definitely a CPU leak?

**Answer:** No. The sender is draining backlog; batch compression/HTTP traffic naturally uses more CPU temporarily. Observe until catch-up finishes.

### Exercise 11 — Sizing Backlog

Input rate is 8,000 samples/s; receiver is down 20 minutes. Estimated backlog?

**Answer:** `8,000 × 1,200 = 9,600,000 samples`, assuming zero samples delivered during the window.

### Exercise 12 — Catch-Up Throughput

Afterward, the sender delivers 12,000/s cleanly while source stays 8,000/s. How long to drain 9.6 million?

**Answer:** Excess throughput is 4,000/s; `9,600,000 / 4,000 = 2,400 seconds, roughly 40 minutes`, assuming steady rates and replayable data.

### Exercise 13 — Underpowered Receiver

Source is 8,000/s; receiver sustains only 7,000/s. Will increasing `capacity` shrink the backlog?

**Answer:** No. Backlog keeps growing by 1,000/s; `capacity` merely buffers briefly in memory.

### Exercise 14 — 4h Retention

New CLIs default to `--storage.agent.retention.max-time=4h`. Can you guarantee remote recovery of all samples after a 3h outage?

**Answer:** No. This is an age bound during WAL truncation, not a guaranteed RPO; retry errors, sample age, WAL progress, disk space, and version all matter.

### Exercise 15 — The Two-Hour Limit

Why do Agent Mode docs still mention roughly two hours even though CLI defaults `max-time` to 4h?

**Answer:** Overview docs reflect practical buffering warnings and remote WAL replay bounds; CLI reference lists Agent WAL retention-specific bounds. Never equate different semantics or treat the larger number as a data guarantee.

### Exercise 16 — Temporary Volume

An Agent Pod uses `emptyDir` in a lab and gets replaced by a new Pod, losing the old WAL. Will unsent samples appear remotely automatically?

**Answer:** No. Losing the volume destroys the replay source; only newly collected samples after startup are sent.

### Exercise 17 — WAL Corruption

After restart, `prometheus_agent_corruptions_total` climbs. Should you wipe the WAL directory so the process starts?

**Answer:** Never as a first step. Snapshot/preserve evidence, inspect filesystems/logs, and follow approved recovery procedures; deleting WAL forfeits samples.

### Exercise 18 — Self-Monitoring Outage

An Agent self-scrapes `/metrics` and remote-writes into the same backend that goes down. Why might the Agent dashboard show No data?

**Answer:** Self-metrics get stuck inside the broken remote pipeline; you need an external observation path, such as querying the Agent directly or monitoring the Pod independently.

### Exercise 19 — HTTP 401

Receiver returns 401 due to an expired token. Will raising `max_shards` help recover?

**Answer:** No. Fix authentication; sending more requests with invalid credentials will not rescue permanently failed samples.

### Exercise 20 — Restart Detection

Will `changes(process_start_time_seconds[30m]) > 0` detect every Pod restart even when monitoring lost all data?

**Answer:** No. It only evaluates across observed samples; cross-check Pod events/restart counts and external logs.

### Exercise 21 — Alerting on the Agent

Can you place an `AgentRemoteWriteStalled` rule group inside the Agent expecting it to alert Alertmanager itself?

**Answer:** No. Agent has no alerting/rule evaluation; place rules on the central backend or an independent monitor.

### Exercise 22 — Local vs. Remote Querying

Can Grafana query the Agent itself to plot historical charts?

**Answer:** Not like Prometheus server. Use the remote-write-receiving system with a PromQL/query API.

### Exercise 23 — Graceful Shutdown

Does `--storage.remote.flush-deadline=1m` guarantee sending 10 million backlogged samples before Pod termination?

**Answer:** No. It is a deadline for flush attempts, bounded by receiver throughput; it never guarantees draining the full backlog.

### Exercise 24 — Ready Is Not Caught Up

Agent Pod is Ready, and `agent-self`'s `up` remotely is currently 1; does that mean pre-restart samples all reached the receiver?

**Answer:** Insufficient evidence. Verify remote lag, failed/dropped counters, and query data across pre-/during-restart windows.

## 16. Checklist Before Deploying Agent Mode to Production

- [ ] Confirmed goal is strictly scraping and remote write, without needing local PromQL/recording/alerting.
- [ ] Using `--agent` per current binary version; not blindly copying legacy feature flags.
- [ ] Confirmed `--storage.agent.path` matches the volume mount path.
- [ ] Not using `--storage.tsdb.path` in place of Agent WAL.
- [ ] Using suitable durable storage if replay across Pod recreation/rescheduling is needed.
- [ ] Ensuring multiple Agent processes never write to the same Agent WAL directory.
- [ ] Consistent cluster/replica/remote endpoint naming to prevent HA double counting.
- [ ] Checked Service Discovery/Targets after config edits.
- [ ] Executed `promtool check config` prior to deployment.
- [ ] Configured `/metrics` self-metrics plus an independent monitoring path for receiver outages.
- [ ] Monitoring process CPU, RSS, Go heap, and container `OOMKilled`.
- [ ] Monitoring WAL volume disk usage/capacity, not merely the container writable layer.
- [ ] Monitoring Agent active series, sample append rate, and out-of-order counters.
- [ ] Monitoring replay duration, WAL corruption, and checkpoint failures.
- [ ] Monitoring pending, sent rate, retries, failed, and dropped samples per endpoint.
- [ ] Not treating `samples_pending` as total backlog when the WAL reader is blocked.
- [ ] Monitoring highest sent timestamp, incoming samples, and clock skew.
- [ ] Checking shard count, desired shards, and receiver quotas before raising concurrency.
- [ ] Sizing RAM across shards, capacity, batch buffers, and series caches.
- [ ] Sizing PVC from measured WAL byte growth with headroom.
- [ ] Not treating two-hour buffer docs or four-hour CLI `max-time` as a guaranteed RPO.
- [ ] Setting alerts earlier than when data risks exhausting the WAL.
- [ ] Distinguishing unscraped samples, backlogged samples, and samples lost to 4xx/drops.
- [ ] Understanding the Agent cannot replay samples from when it was not running.
- [ ] Configured `startupProbe` sized for WAL replay without confusing readiness and delivery.
- [ ] Designed lifecycle/graceful shutdown cleanly without relying on flush deadline as a guarantee.
- [ ] Post-restart, verified replay logs, WAL path, receiver progress, and metric completeness.
- [ ] Never wiping WAL or checkpoints to fix disk-full/corruption without a runbook.
- [ ] Trimming cardinality and unneeded metrics at the source if CPU/RAM/network saturate.
- [ ] For multi-hour remote outages, evaluating separate durable buffering/failover/backfill strategies.
- [ ] Documented owner assignments, RPO/SLO, canary, rollback, and lab drills.
- [ ] Tested at least one restart keeping WAL and one lost-ephemeral-path case in the lab.
- [ ] Reconciled time ranges/labels at the backend before marking recovery PASS.

**Remember:** Prometheus Agent Mode makes **scraping and shipping metrics lighter than Prometheus server**, yet still requires managing **CPU, RAM, network, WAL disk, and remote queues**. Post-restart continuity works only when the Agent reads back an **intact, unexpired WAL**; it cannot reconstruct unscraped samples, retain infinite backlogs, or backfill entries already dropped from the WAL. **Pod Ready ≠ remote write caught up**. Declare recovery successful only after checking **WAL replay, send throughput, retry/failed/dropped counters, timestamp lag, and actual receiver data**.

## References

- [Prometheus — Agent Mode: features, limitations, enabling, and WAL buffering](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Command-line flags: --agent, storage.agent.path, and retention min/max](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — Remote write tuning: WAL reader, shards, memory, and backpressure](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration reference: remote_write, queue_config, and retries](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Agent WAL storage implementation and metrics](https://github.com/prometheus/prometheus/blob/main/tsdb/agent/db.go)
- [Prometheus — Remote write queue manager source metrics](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Prometheus — Storage: server WAL/TSDB and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write protocol 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus — promtool config validation](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Kubernetes — StatefulSet storage and volumeClaimTemplates](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Probes: startup, readiness, liveness](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
