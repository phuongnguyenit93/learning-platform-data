# Managing Disk Space and Handling Backlogs Before Filling Up

## Learning objectives

In asynchronous messaging systems, **RabbitMQ is a critical buffer, not an unlimited storage warehouse**. A slow payment consumer, a continuously failing downstream API, unthrottled retries without backoff, or a queue with zero consumers can cause backlogs to grow for hours. When the volume nearly fills, RabbitMQ triggers a **disk alarm** and blocks publisher connections to protect the node. If left unaddressed, one queue's failure can become a cluster-wide outage.

This lesson belongs to the **Operations and Upgrades** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: building asynchronous messaging with exchanges, queues, bindings, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

After this lesson, you will be able to:

1. Explain where RabbitMQ uses disk space: message bodies, metadata, classic queues, quorum queue Raft/WAL, segments, logs, and DLQs.
2. Accurately understand `disk_free_limit`, how to check disk alarms, **cluster-wide** publisher impact, and differences from memory alarms.
3. Monitor **free disk, thresholds, usage, drain rates, bytes/message, and time-to-alarm forecasts**, instead of looking only at % volume used.
4. Distinguish Ready, Unacknowledged, and Total; avoid assuming ACKing messages immediately shrinks file usage on disk.
5. Estimate headroom from ingress/ACK rates, message size distributions, replication, and reclaim lag.
6. Prioritize safe interventions: **throttle ingress, fix consumers, curb hot retries, expand storage safely**, and recover backlogs without blind purging.
7. Set `max-length-bytes`, `overflow`, `message-ttl`, and DLX policies per agreed data-loss terms; know which limits are not hard guarantees.
8. Integrate Java Client/Spring Boot producer backpressure, publisher confirms, durable outboxes, consumer idempotency, and observability.
9. Practice near-full disk, consumer downtime, growing DLQ, node disk alarm, and quorum compaction scenarios in a lab.
10. Design dashboards, alerts, runbooks/rollbacks, and capacity expansion plans for production.

> **Safety:** never lower `disk_free_limit` to extremely low values, delete files inside the RabbitMQ data directory, or purge/delete production queues or PVCs for a "quick cleanup". Commands altering limits or generating load in this lesson are for **dedicated lab brokers/clusters only** or under verified change approval. Illustrative figures must be re-measured against your actual RabbitMQ version, queue type, storage backend, and traffic.

## 1. Where does RabbitMQ consume disk space?

```mermaid
flowchart LR
    PUB["Publisher<br/>Java / Spring"] --> X{{"Exchange / Routing"}}
    X --> Q1[("orders.billing.q<br/>Quorum")]
    X --> Q2[("orders.audit.q<br/>Classic")]
    Q1 --> C1["Billing consumer<br/>ACK after commit"]
    Q2 --> C2["Audit consumer"]
    Q1 -->|"NACK / TTL / delivery limit"| DLX{{"Dead-letter exchange"}}
    DLX --> DLQ[("orders.dead.q")]
    Q1 -.-> R1["Leader + follower replicas<br/>Raft WAL / segment files"]
    Q2 -.-> S1["Message store / queue metadata"]
    DLQ -.-> S2["Additional storage for DLQ"]
```

Disk usage is not merely **body bytes of Ready messages**. RabbitMQ uses disk for:

| Component | Reason disk grows | Shrinks immediately upon ACK? |
| --- | --- | --- |
| Classic queue | Persisted/paged messages, queue state, indexes | Not necessarily: store/segments/GC have their own lifecycle |
| Quorum queue | Raft write-ahead log (WAL), replicated segment files, snapshots, bookkeeping | No: ACK appends state changes while **compaction/reclaim happens later** |
| Dead-letter queues | Errored/expired/over-limit messages moved to another queue | Source queue shrinks yet total cluster footprint may **not shrink** |
| Delayed retries | Messages held in source/delay queues or delayed delivery mechanisms | Can hold bytes for minutes/hours before next attempt |
| RabbitMQ metadata | Definitions, users, vhosts, policies, queue membership | Size does not scale 1:1 with message bodies |
| RabbitMQ logs, crash dumps, plugins | Missing log rotation, excessive debug/tracing | Deleting messages does not fix log growth |
| Other processes on same filesystem | Backup snapshots, temp files, sidecars/containers, container logs | Absent from RabbitMQ queue metrics yet impacts `df` |

**Two distinct measurements:**

- `message_bytes_ready` or `message_bytes` reports **message body bytes** tracked per queue; it excludes full replication/log/metadata/filesystem overhead.
- `disk_space_available`/`df` reflects **free bytes on the filesystem hosting the RabbitMQ data directory**; this governs disk alarms, not the sum of queue `message_bytes`.

If a fanout exchange routes **one event to three queues**, three queues may store three queue-specific copies; with multi-member quorum queues, **per-node replication** multiplies further. Counting unique business eventIds and multiplying once per payload **underestimates** storage.

### Persistent and transient data

Durable queues/persistent messages require disk for durability. However, **transient messages are not guaranteed to stay solely in RAM**: the broker can page them to disk under memory pressure. Hence "all messages are transient" **does not** mean RabbitMQ cannot run out of disk.

### One full node can affect the entire cluster

A RabbitMQ cluster hosts multiple queue leaders, followers, and potentially nodes with smaller/slower volumes. When **one node** hits a disk alarm, publisher connections across nodes in the cluster can be blocked—not only publishers sending to queues led by that node. Thus capacity planning must be done **per node and per failure domain**, rather than averaging free bytes across three nodes to assume safety.

## 2. Disk alarms: protection mechanism and real limitations

RabbitMQ monitors free space on the filesystem containing the **database/data directory**. When free bytes drop **below** `disk_free_limit`, the broker raises a disk alarm to avoid running out of write space and temporarily **blocks publishing connections**. In a cluster, resource alarms propagate so publishers cluster-wide experience backpressure.

```mermaid
sequenceDiagram
    autonumber
    participant OS as Disk / PVC
    participant R as RabbitMQ node A
    participant CL as Cluster nodes B,C
    participant P as Publisher
    participant C as Consumer
    OS-->>R: Free bytes < disk_free_limit
    R->>CL: Cluster-wide disk alarm
    CL-->>P: connection.blocked / TCP backpressure
    Note over P: Do not buffer infinitely in RAM<br/>UNKNOWN if confirm times out
    R-->>C: Consumer deliveries continue
    C->>R: ACK after business commit
    Note over R: Disk reclaim may lag
    OS-->>R: Free bytes exceed safe threshold
    R->>CL: Alarm cleared
    CL-->>P: connection.unblocked
```

### 2.1. Default thresholds are unsuitable for production as-is

RabbitMQ defaults to **50 MB** free disk for `disk_free_limit.absolute`. That is purely a historical default; with quorum queues, large payloads, and fast storage writes, 50 MB provides almost no reaction time. Size the limit based on **RAM capacity and disk burn rate**, reclaim behavior, replication, storage latency, and workload.

Example `rabbitmq.conf` configuration:

```ini
# Lab/design example, NOT a universal threshold for every workload.
disk_free_limit.absolute = 5GB

# Disk monitor is enabled by default; check effective value at runtime.
```

An **absolute limit** (`disk_free_limit.absolute`) is clearer than a **relative limit** (`disk_free_limit.relative`). If both are accidentally configured, `absolute` takes precedence. The `relative` value is calculated relative to **RAM**, not "percentage of disk capacity"—never set `0.1` thinking it alerts at 10% disk remaining.

On a specific node, you can change the limit dynamically:

```bash
# Use only for evaluated changes; applies to the target node.
rabbitmqctl set_disk_free_limit 5GB
```

Runtime CLI changes **do not persist across restarts**; to make them permanent, update `rabbitmq.conf`/Helm values/`RabbitmqCluster` CR in your configuration source. Never "fix an incident" by lowering the limit below actual free space just to let the broker keep publishing to a nearly full disk.

### 2.2. Publishers and consumers react differently under an alarm

| Connection/operation type | When disk alarm is active |
| --- | --- |
| Publishing connection | Enters `blocked`/`blocking` state; RabbitMQ stops reading publish frames, causing clients to hang, time out, or error |
| Consume-only connection | Generally continues receiving deliveries and processing ACKs, helping drain backlogs |
| Producer confirms | Outstanding confirms may arrive late or become UNKNOWN due to network/blocking; never assume timeout means unpersisted |
| Retry loops | Can amplify pressure via rapid reconnect/retries, filling outboxes/client queues |
| Quorum queues | Still incur append/compaction/replication work; freed bytes are not guaranteed immediately after ACK |
| Monitoring | RabbitMQ may keep serving metrics/APIs while publishing is restricted |

**Separating producer-only and consumer-only connections is recommended** whenever possible: blocking acts on connections that publish, so sharing one connection for both publish and consume can stall consumer flows too.

### 2.3. Disk alarm vs. memory alarm and flow control

| Phenomenon | Trigger | Consequence | Priority response |
| --- | --- | --- | --- |
| **Disk alarm** | Free disk below `disk_free_limit` | Blocks publishers to preserve disk | Check filesystem, burn rate, storage/backlog |
| **Memory alarm** | Broker memory exceeds watermark | Blocks publishers to prevent OOM | Check memory pressure, in-flight/prefetch, queues |
| **Transient flow control** | Producer sends faster than broker processes | Publisher temporarily throttled | Tune producer rate, network/storage throughput |
| **Queue max-length/overflow** | Queue hits count/bytes cap | Drops head or rejects publishes per policy | Design overflow to prevent business loss |

A node can experience **multiple pressures simultaneously**. Whenever publishers stall, inspect **both disk and memory alarms, broker flow/blocked states, and quorum health**, rather than tweaking prefetch alone.

### 2.4. Disk alarms do not 100% prevent running out of disk

RabbitMQ polls disk space periodically (typically around 10 seconds when plenty of space is free, accelerating as free space nears the threshold). If messages/page-outs or another process writes rapidly, the filesystem can still fill **between two checks**. Moreover, a disk alarm cannot make an IOPS-starved volume faster.

Therefore, set **alerts earlier than the disk alarm**, keep a free-space safety reserve, and measure **time-to-threshold** and storage latency.

## 3. Reading metrics accurately: queue backlog is not disk usage

### 3.1. Ready, Unacked, Total

| RabbitMQ metric | Definition | Storage relationship |
| --- | --- | --- |
| `messages_ready` | Messages waiting for consumer delivery | Pending backlog; drives disk growth if ingress exceeds drain |
| `messages_unacknowledged` | Messages delivered yet unACKed by consumers | Still retained by broker and counted in Total |
| `messages` | **Ready + Unacknowledged** | Gauge of messages currently in queue, not cumulative publish count |
| `message_bytes_ready` | Total **body bytes** of ready messages | Backlog size estimate, **not disk consumed** |
| `message_bytes_unacknowledged` | Body bytes of unacked deliveries | Can contribute to retained on-disk data |
| `message_bytes` | Total body bytes in queue | Excludes metadata/overhead/replicas |
| `consumers` | Current consumer subscriptions | Distinguishes consumerless queues from slow consumers |

**Example:** queue A has Ready=0, Unacked=10,000, Total=10,000. With high prefetch and handlers waiting on a DB, you still hold 10,000 unACKed deliveries even though the Ready graph looks "clean". On quorum queues, disk segments may also hold many bytes until reclaim completes.

### 3.2. Read-only command set, run on an authorized node

```bash
# Check current alarms; during cluster incidents,
# run on the relevant nodes.
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status

# List queues in vhost /, including message counts and body bytes.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged messages \
  message_bytes_ready message_bytes_unacknowledged message_bytes \
  consumers

# Multi-vhost clusters: verify the exact vhost before querying.
rabbitmqctl list_vhosts

# Publishing connections may enter blocked/flow states.
rabbitmqctl list_connections name state
```

These commands use the **RabbitMQ CLI** with proper Erlang cookie/OS permissions and do not run from remote machines by default. Do not read/write data in unauthorized vhosts. `list_queues` returns a **snapshot**, not a transaction synchronized with `df`.

### 3.3. Filesystem: check the exact mount

On a Linux host or inside a RabbitMQ container, **read-only commands only**:

```bash
# Check the node's runtime data directory path.
rabbitmq-diagnostics status

# Only after confirming /var/lib/rabbitmq actually sits on the data volume:
df -h /var/lib/rabbitmq
df -i /var/lib/rabbitmq
```

`df -h` shows free capacity per filesystem; `df -i` catches **inode exhaustion** even when free bytes remain. Never assume every RabbitMQ instance stores data under `/var/lib/rabbitmq`: Docker/Kubernetes setups vary by image and mount configuration. If logs live on a separate filesystem, monitor the log volume too.

**Warning:** `du -sh /var/lib/rabbitmq` or recursive scans on huge volumes add heavy I/O when the system is already congested; run sparingly and prefer existing OS/exporter disk metrics. Never `rm -rf` quorum directories/segments to "free space", as this corrupts Raft/metadata.

### 3.4. In Kubernetes and the RabbitMQ Operator

```bash
# Replace <ns>/<pod> with actual lab namespace and RabbitMQ Pod.
kubectl -n messaging get pods,pvc -o wide
kubectl -n messaging describe pvc orders-rmq-server-0

# If PVC name differs, check exact name via get pvc.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms

kubectl -n messaging exec orders-rmq-server-0 -- \
  df -h /var/lib/rabbitmq
```

**Note:** `orders-rmq-server-0` and PVC names here are **examples**; actual PVC names often include a `volumeClaimTemplate` prefix. Do not infer from `PVC 100Gi Bound` that the filesystem inside the Pod finished resizing or still has 100Gi free. Check `df` **inside the exact Pod** and inspect the CSI/storage backend.

## 4. Forecasting backlog growth and time remaining before disk alarm

Effective capacity management forecasts **before** alarms fire. Separate **message body backlog** estimation from observed **filesystem burn rate**.

### 4.1. Queue backlog model

During periods without abnormal TTL/drop/requeue behavior:

\[
r_{\text{net, msg/s}} \approx
r_{\text{enqueue}}-r_{\text{removed}}
\]

\[
\Delta B_{\text{body/s}}\approx
r_{\text{net, msg/s}}\times
\overline{\text{payload bytes}}
\]

If a queue receives 120 messages/s and completes/ACKs 90 messages/s:

\[
r_{\text{net}}=120-90=30\ \text{messages/s}
\]

With an average body of **32 KiB**:

\[
30\times32768=983\,040\ \text{B/s}
\approx 0.94\ \text{MiB/s}
\approx 3.30\ \text{GiB/hour}
\]

This is the **body-byte backlog growth rate on the source queue**, **not** the rate free disk drops per node: durability, Raft replication, log files, compaction, acknowledgements, and other queues alter the actual disk delta. If a queue has three quorum members across three nodes, each member typically retains replicated queue data; **never** sum free space across three nodes assuming a queue can consume the total without one member filling first.

### 4.2. Disk headroom instead of % full

Let:

- \(F\): **current** filesystem free bytes on a node.
- \(L\): `disk_free_limit` of that node.
- \(R\): extra reserve for bursts, delayed reclaim, resize/runbook execution, and co-located workloads.
- \(g\): observed net **free-disk burn rate** (bytes/s), with \(g>0\) when disk is being consumed.

Conservative estimate:

\[
H_{\text{safe}}=\max(0,\;F-L-R)
\]

\[
T_{\text{to-safety}} \approx
\frac{H_{\text{safe}}}{g}
\quad(g>0)
\]

**Illustrative** example:

```text
Node 2:
  Filesystem free (F)           = 12 GiB
  RabbitMQ disk_free_limit (L)  =  4 GiB
  Ops reserve (R)               =  2 GiB
  Safe headroom                 =  6 GiB
  Observed net disk burn (g)    =  1 GiB/hour
  Estimated time to safety edge =  6 hours
```

**Explanation:** "6 hours" is the time to hit the **safety reserve boundary**, not time to crash. If \(g\le0\), do not divide by zero to conclude "infinite safety"; backlog, retention, burst disk writes, and new traffic still matter. Add secondary alerts for sudden jumps from dumps or queue leader relocations.

### 4.3. Why calculate per node?

Suppose 3 nodes have 45 GiB, 12 GiB, and 30 GiB free respectively, with L=5 GiB per node. Averaging 29 GiB hides the node with 12 GiB left. If node 2 hosts most quorum queue members and burns 2 GiB/h, it can hit the limit hours before the cluster average suggests.

**Operational conclusion:** alert on the **node with the smallest safety headroom**, per AZ/PVC; use cluster totals for high-level overviews, never in place of per-node budgets.

### 4.4. Do not rely on average message size alone

1 KiB and 20 MiB bodies behave very differently. Track all of:

- Body size distribution **p50/p95/p99**, plus per-message maximum.
- Peak ingress rates over 1m/5m/1h windows, not just daily averages.
- Queue copy counts and quorum member distribution.
- Share of persistent messages, DLQ/TTL/retention.
- Disk reclaim delay and IOPS utilization.
- Seasonal bursts, backfills, hypothetical consumer downtime, and recovery windows.

Size **headroom for reasonable worst cases**, not merely quiet 5-minute baseline traffic.

## 5. Prometheus/Grafana: detect before running out of write space

The RabbitMQ Management UI helps quick triage yet should not serve as long-term time-series storage. The `rabbitmq_prometheus` plugin exposes Prometheus endpoints; Grafana plots and alerts per node/queue.

### 5.1. Scrape the right metric families

```bash
# On each RabbitMQ node to monitor:
rabbitmq-plugins enable rabbitmq_prometheus

# Default HTTP endpoint is typically on port 15692.
curl 'http://localhost:15692/metrics/detailed?family=node_coarse_metrics&family=node_metrics'

# Queue-level metrics: fetch only required families.
curl 'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics'
```

**Metric names on the RabbitMQ 4.x detailed endpoint:**

| Metric | Family | Used for |
| --- | --- | --- |
| `rabbitmq_detailed_disk_space_available_bytes` | `node_coarse_metrics` | Node free disk as seen by RabbitMQ |
| `rabbitmq_detailed_disk_space_available_limit_bytes` | `node_metrics` | Node RabbitMQ disk alarm threshold |
| `rabbitmq_detailed_queue_messages_ready` | `queue_coarse_metrics` | Backlog awaiting delivery |
| `rabbitmq_detailed_queue_messages_unacked` | `queue_coarse_metrics` | In-flight unACKed deliveries |
| `rabbitmq_detailed_queue_messages` | `queue_coarse_metrics` | Ready + Unacked |
| `rabbitmq_detailed_queue_messages_acked_total` | `queue_delivery_metrics` | Acknowledgements counter |
| `rabbitmq_detailed_queue_messages_redelivered_total` | `queue_delivery_metrics` | Redeliveries counter |

**Note:** do not confuse CLI/API `messages_unacknowledged` with the detailed Prometheus exporter's `messages_unacked`. Never infer free disk from `queue_messages`, as that counts **messages**, not bytes.

### 5.2. Scrape every broker node, never through a random load balancer

Example Prometheus `scrape_configs` for a three-node lab cluster:

```yaml
scrape_configs:
  - job_name: rabbitmq-node-details
    scrape_interval: 15s
    metrics_path: /metrics/detailed
    params:
      family:
        - node_coarse_metrics
        - node_metrics
    static_configs:
      - targets:
          - rabbit1:15692
          - rabbit2:15692
          - rabbit3:15692
        labels:
          environment: lab

  - job_name: rabbitmq-critical-queues
    scrape_interval: 15s
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_delivery_metrics
      vhost: ["/orders"]
    static_configs:
      - targets:
          - rabbit1:15692
          - rabbit2:15692
          - rabbit3:15692
        labels:
          environment: lab
```

Targets are **illustrative DNS names** in the monitoring network, not real broker addresses. Node details must scrape every node to spot the weakest one; a load balancer may return metrics from a random node. For queue metrics, verify `instance`/`node` labels and queue leader placement to avoid **double-counting logical queues** when aggregating across nodes. On Kubernetes, service discovery must ensure every RabbitMQ Pod is a distinct target.

**Cardinality:** never enable `/metrics/per-object` cluster-wide just to watch a few queues. Use `/metrics/detailed` with targeted families and `vhost/queue` filters, and monitor scrape duration.

### 5.3. PromQL for free disk and safety headroom

Query free bytes per node:

```promql
rabbitmq_detailed_disk_space_available_bytes{
  job="rabbitmq-node-details"
}
```

Disk alarm limit:

```promql
rabbitmq_detailed_disk_space_available_limit_bytes{
  job="rabbitmq-node-details"
}
```

**Margin above limit** (free bytes minus limit) per node:

```promql
rabbitmq_detailed_disk_space_available_bytes{
  job="rabbitmq-node-details"
}
- on(instance)
rabbitmq_detailed_disk_space_available_limit_bytes{
  job="rabbitmq-node-details"
}
```

This assumes each `instance` has one series per metric. If exporter labels produce multiple series per instance, verify cardinality/vector matching before use; never `sum` replicas when protecting **per-node free disk**.

### 5.4. Alert before hitting the disk alarm

Example alert when headroom falls below **4 GiB above the alarm limit**. Replace with reserves derived from actual `g`, RTO, and storage resize times.

```yaml
groups:
  - name: rabbitmq-disk-capacity
    interval: 30s
    rules:
      - alert: RabbitMQDiskSafetyMarginLow
        expr: |
          (
            rabbitmq_detailed_disk_space_available_bytes{
              job="rabbitmq-node-details"
            }
            - on(instance)
            rabbitmq_detailed_disk_space_available_limit_bytes{
              job="rabbitmq-node-details"
            }
          ) < 4 * 1024 * 1024 * 1024
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "RabbitMQ disk headroom before alarm is low"
          description: "Node {{ $labels.instance }}: check burn rate, PVC, and queue backlog"

      - alert: RabbitMQDiskAtOrBelowAlarmLimit
        expr: |
          rabbitmq_detailed_disk_space_available_bytes{
            job="rabbitmq-node-details"
          }
          - on(instance)
          rabbitmq_detailed_disk_space_available_limit_bytes{
            job="rabbitmq-node-details"
          } <= 0
        for: 1m
        labels:
          severity: critical
          team: platform
        annotations:
          summary: "RabbitMQ free disk reached protection threshold"
          description: "Node {{ $labels.instance }}: publishers may be blocked"
```

**Important:** this snippet is a **Prometheus rule file**, not RabbitMQ configuration. Verify `rule_files` references, rule syntax, and series existence before rollout. 4 GiB is for learning only; production must reserve enough for **actual response time**, not merely a % of volume size.

### 5.5. Forecasting time-to-alarm with PromQL

Simple rate on the free-disk gauge:

```promql
# Rate of free disk change (bytes/second):
deriv(
  rabbitmq_detailed_disk_space_available_bytes{
    job="rabbitmq-node-details"
  }[30m]
)
```

Negative values mean free bytes are dropping. `predict_linear` can alert if free bytes are projected to drop below a threshold (e.g., 8 GiB) within **the next hour**:

```promql
predict_linear(
  rabbitmq_detailed_disk_space_available_bytes{
    job="rabbitmq-node-details"
  }[30m],
  3600
) < 8 * 1024 * 1024 * 1024
```

**Limitations:** `predict_linear` linearly extrapolates from one window and can misfire when bursts/backfills/compaction create step changes. Inspect live free disk, worst-node headroom, queue growth, and producer/consumer trends alongside it. If nodes have differing `disk_free_limit` values, compare predictions against **each node's limit + reserve**, not a single 8 GiB constant.

### 5.6. Minimum dashboard

```text
RabbitMQ / Disk & Backlog

Node health:     free bytes | disk_free_limit | safety headroom
                 burn rate | filesystem % | disk IO latency | up
Queue backlog:   Ready | Unacked | Total | message bytes | oldest pending age
Throughput:      enqueue rate | ACK rate | redelivery rate
Safety:          disk/memory alarms | connection blocked | DLQ | quorum health
Business:        outbox oldest age | event processing p95/p99 | failed events
```

**Never put eventId/messageId into Prometheus labels**; cardinality will explode per event. Use structured logs/tracing to reconcile individual events and Prometheus for health/rates.

## 6. Classify the backlog before choosing a fix

A queue with Total=10,000 does not tell you whether to "scale consumers" or "fix routing". Correlate multiple signals:

| Ready | Unacked | Consumers | ACK rate | Hypothesis |
| --- | --- | --- | --- | --- |
| High, rising | 0 | 0 | 0 | Consumer not running / wrong queue-vhost/ACL |
| High, rising | Near `prefetch × active consumers` | >0 | Low | Consumer stalled on DB/API, saturated, or excessive prefetch buffer |
| Low | High | >0 | Low | Consumers hold deliveries slowly or forget to ACK |
| High | High | >0 | High yet below ingress | Insufficient capacity; steady backlog growth |
| Rising then falling | Falling then rising | Oscillating | Very unstable | Consumer reconnect/requeue/poison loops |
| Near 0 | Near 0 | >0 | Near 0 | Either healthy/idle, or producers fail to route/publish |
| Total dropping | Any | Any | 0 | Likely TTL, overflow, dead-letter, purge — **does not prove successful processing** |

### 6.1. Compare enqueue and ACK rates

If a queue receives 500 msg/s and consumers ACK only 400 msg/s, backlog grows by ~100 msg/s absent drops/TTL/requeues. However:

- Exchange publish rate **does not equal** queue enqueue rate when messages fan out to multiple queues.
- Consumer ACK rate can count **duplicate deliveries**, not unique successful business events.
- `Ready` can drop by shifting into `Unacked` when prefetch increases while **Total stays flat**.
- DLQs can move storage to another queue without reducing cluster-wide disk usage.

Prefer measuring business `eventId` in the source outbox and downstream inbox to verify complete processing, not queue depth alone.

### 6.2. Common causes of backlogs

1. **Slow downstream DB:** exhausted connection pools, lock contention, rising query p99.
2. **Offline consumers or topology errors:** queue lacks subscriptions, wrong vhost/ACL.
3. **Misconfigured prefetch/concurrency:** consumers hoard unACKed deliveries or lack parallelism.
4. **Poison messages/hot retries:** tight requeue loops writing faster than processing.
5. **Unmonitored dead-letter queues:** DLQs accumulate messages for days unnoticed.
6. **Unthrottled traffic bursts/backfills:** producers emit beyond queue/consumer capacity.
7. **Producers lacking backpressure:** buffering endlessly even while RabbitMQ signals blocked.
8. **Low disk IOPS:** RabbitMQ confirms/compaction slow down; queues fail to reclaim.
9. **Quorum replica lag or failover:** Raft appends/commits/segments stretch out.
10. **Too many queue copies:** unnecessary fanout duplicating events across many queues/DLQs.

Each cause requires a different fix. Before changing policies or expanding storage, locate the **top contributors** by queue message bytes, growth rate, and node membership, then verify on the filesystem.

## 7. Prevent further backlog growth: producer throttling and backpressure

When disk drops fast, the first move is **slowing ingress**, not deleting messages. Choose one or more:

1. Pause non-critical **backfills/bulk imports**; prioritize online real-time traffic.
2. Rate-limit producers or apply token buckets per queue/service aligned with real downstream capacity.
3. Cap **outstanding publisher confirms** by both message count and bytes.
4. Use a **durable outbox** to hold unpublished/UNKNOWN events instead of accumulating unboundedly in RAM.
5. When the broker sends `connection.blocked`, have producers report degraded/unhealthy, pause dispatch, and reduce rate; upon `unblocked`, ramp up gradually rather than dumping a spike.
6. Categorize retries: NACK, UNROUTABLE, CONFIRM TIMEOUT/UNKNOWN, and non-retryable errors.
7. Where business rules allow, apply API-level backpressure (`429`/`503` with `Retry-After`) instead of accepting work beyond capacity.

### Why publisher confirms and outbox remain essential

When a connection blocks or drops during `basic.publish`, the producer cannot always tell whether the broker received the message. A pre-confirm timeout is **UNKNOWN**, not guaranteed failure. Keep an immutable business `eventId`, a distinct `attemptId` per send, and idempotent consumers so retries are safe.

```mermaid
flowchart LR
    API["Business API"] --> DB[("DB transaction + Outbox")]
    DB --> D["Outbox dispatcher<br/>bounded in-flight"]
    D -->|"basic.publish"| MQ["RabbitMQ"]
    MQ -. "confirm ACK/NACK/return" .-> D
    MQ -. "connection.blocked" .-> D
    D -->|"blocked: pause + metrics"| DB
    D -->|"ACK & routed"| DONE["Mark outbox confirmed"]
    D -->|"UNKNOWN/NACK"| RETRY["Backoff / reconcile<br/>same eventId"]
```

**Never** have one outbox dispatcher hold a long DB transaction while waiting indefinitely for a blocked broker; decouple business commits from network dispatch using bounded batches/windows and stateful circuit breakers.

## 8. Accelerate backlog drain: only when downstream has headroom

After curbing ingress, make **safe message departure rate** exceed arrival rate:

\[
r_{\text{drain}}=
r_{\text{business committed}}-r_{\text{new arrivals}}
\]

If \(r_{\text{drain}}\le0\), waiting alone will never return the backlog to 0. However, scaling consumers blindly can crash the database and trigger even more retries/DLQ traffic.

### 8.1. Consumer optimization order

1. Verify consumer count, listener startup, network/ACL, and queue leader.
2. Measure handler p95/p99, DB pools, slow queries, external API timeouts, and CPU.
3. Fix bugs/poison messages, curb hot retry loops, and route errors to **bounded retries and DLQs**.
4. ACK **after business transaction commit** using inbox/eventId unique constraints.
5. Increase consumers/concurrency gradually **if downstream has headroom**, measuring ACK throughput and DB latency after each step.
6. Tune prefetch for throughput/memory rather than merely dropping the Ready graph.
7. When adding capacity, distinguish **scaling consumer replicas** from scaling RabbitMQ nodes/IOPS/PVCs.

### 8.2. Be careful with auto-ack and "Get messages"

AMQP `autoAck=true` drops queue depth immediately upon delivery, **before business commit**, losing work if the consumer crashes. In Spring AMQP, `acknowledge-mode: auto` **differs** from AMQP `autoAck=true`: the container generally ACKs after the listener returns normally. Catching an exception and returning normally can still cause erroneous ACKs.

Never use the RabbitMQ Management UI "Get messages" with unclear ACK/requeue settings to drain production; it is real consumption that alters delivery/ACK state and exposes payloads. Never run `rabbitmqctl purge_queue` just to zero out the Ready graph.

### 8.3. Why heavy ACKing does not guarantee immediate disk shrinkage

Even when Ready drops from 100,000 to 0 and Total also falls, quorum queues run **Raft WAL/segments and background compaction**. Free disk may:

- Drop slower than before without rising immediately.
- Jump upward in steps as segments are compacted/unlinked.
- Dip temporarily while compaction copies/merges sparse segments.
- Stay flat if DLX holds copies, other queue copies have backlogs, or other processes write.

Hence **queue drain** and **disk reclaim** are two separate curves; monitor both and keep reserves for compaction.

## 9. Queue limits, overflow, TTL, and DLX: policies with trade-offs

RabbitMQ supports policies capping Ready message counts/bytes and retention durations, yet **each mechanism carries different data-loss semantics**. Never apply a policy just to "keep the queue from filling up" without business/RPO/RTO sign-off.

### 9.1. max-length and max-length-bytes

| Policy key | Goal | Misconception to avoid |
| --- | --- | --- |
| `max-length` | Cap message count tracked by queue type | Not total messages ever published |
| `max-length-bytes` | Cap total **body bytes** tracked by queue type | Not an exact cap on filesystem bytes consumed |
| `overflow` | Defines behavior when hitting the limit | Can **drop** or **reject publish** |
| `message-ttl` | Expires messages after duration | Can lose messages without an appropriate DLX |
| `dead-letter-exchange` | Routes dead-lettered messages | Moves messages elsewhere; does not erase cluster disk usage |

Key rules:

- **Classic queues:** queue length limits count primarily **Ready** messages, excluding Unacked.
- **Quorum queues:** also count delayed messages (including delayed retries) and messages awaiting **at-least-once dead-letter transfer**.
- **Unacknowledged deliveries** do not count toward queue length limits under these rules; Total can exceed max-length when many deliveries are in-flight.
- `max-length-bytes` counts **message bodies**, omitting Raft logs, file overhead, and replicas.
- Applying a policy to a queue **already holding data** can immediately trigger drops/rejects; test on a realistically populated queue before rollout.

### 9.2. Distinguishing overflow behaviors

| `overflow` | Behavior at limit | Pros/cons |
| --- | --- | --- |
| `drop-head` (common default with max-length) | Evicts oldest messages from source queue; dead-letters if valid DLX exists | Risks losing older events without DLX; unsuitable for mandatory payment work |
| `reject-publish` | Rejects incoming publishes over limit; publisher confirms may receive NACK | Protects older data, pushes backpressure to producer/outbox; requires handling NACKs |
| `reject-publish-dlx` | Rejects incoming and dead-letters rejected publishes | Version/queue-type support varies; **quorum queues do not support** this setting |

**Quorum queues with `reject-publish` are not strict byte-by-byte hard caps**: the broker can accept slight overruns from in-flight publishes before publishing channels observe the limit. Thus policies never replace disk alarms/headroom.

### 9.3. Lab policy example with reject-publish

For a queue allowed to reject new producers to protect older messages, e.g., `orders.billing.q` in vhost `/orders`:

```bash
# Read current policies first, since the queue may rely on critical
# DLX/TTL policies; never overwrite blindly in production.
rabbitmqctl list_policies -p /orders

# LAB: cap queue body bytes at 256 MiB using reject-publish.
rabbitmqctl set_policy -p /orders backlog-guard \
  '^orders\.billing\.q$' \
  '{"max-length-bytes":268435456,"overflow":"reject-publish"}' \
  --apply-to queues

# Verify effective policy and target queue.
rabbitmqctl list_policies -p /orders
rabbitmqctl list_queues -p /orders \
  name type messages_ready message_bytes_ready policy
```

**Do not copy this policy blindly to production**:

1. 256 MiB is for drills, not a universal capacity rule.
2. If another policy targets the same queue by priority, review **policy resolution** and operator policies. Never strip critical DLX/retry policies.
3. `reject-publish` can return `basic.nack` for publishes to full queues; producers need publisher confirms and a **durable outbox**.
4. When a publish routes to **multiple queues**, one queue rejecting can return NACK to the publisher even though sibling queues accepted the message. Retries need per-consumer idempotency to avoid duplicate side effects.
5. Never equate capped body bytes with PVC disk usage—WAL/metadata can still fill the volume.

### 9.4. When to use TTL

`message-ttl` helps when business events have a **hard deadline** after which late processing has zero value, such as session hints or transient notifications. For orders/payments requiring guaranteed processing, TTL never replaces remediation and auditing.

```bash
# LAB: notifications expire after 1 hour, with existing DLX verified.
# Check DLX exchanges/bindings and DLQ retention first.
rabbitmqctl set_policy -p /orders notifications-expiry \
  '^orders\.notifications\.q$' \
  '{"message-ttl":3600000,"dead-letter-exchange":"orders.dlx"}' \
  --apply-to queues
```

TTL is in milliseconds. Upon expiry, messages **dead-letter** if DLX is valid, or **get discarded** otherwise. Queue-level TTL (`expires`) is the idle duration after which **the whole queue is deleted**, not per-message TTL; never confuse the two.

**Note:** TTL/expiry does not guarantee immediate filesystem free-byte jumps: messages may move to another queue, Raft logs/segments may await compaction, or removal may lag per queue-type/version semantics.

### 9.5. DLQs isolate failures; they do not compress disk

A dead-letter exchange typically routes messages into one or more DLQs. If source `orders.billing.q` drops 20 GiB of bodies while the DLQ grows correspondingly on **the same cluster**, total disk footprint **does not shrink** and may grow due to copies/metadata/replication.

DLQ design requires:

- Owner/triage runbooks; never build an unmonitored "junkyard".
- Clear retention and approval to delete aged failed messages.
- Alerts on DLQ Ready/bytes and **oldest error message age**.
- Rate-limited replay tools preserving `eventId`, backoff, and bad-schema quarantine.
- Separate disks/clusters for archive/quarantine if business and compliance allow, with clear transfer/confirm/retry paths.
- Never replay an entire DLQ into a backlogged queue while the broker nears disk alarm.

### 9.6. Quorum queue at-least-once dead-lettering retains source data longer

For quorum queues, RabbitMQ offers **at-least-once DLX transfer** for safer forwarding to destination queues. It retains messages in the source queue until forwarding is confirmed. When the DLX destination is unavailable or full, messages **continue occupying space on the source**.

Enabling these semantics requires a supported policy combination including `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and `dead-letter-exchange`; check version docs and preconditions. Switching `overflow` arbitrarily to `drop-head` can **alter dead-letter delivery guarantees**, losing data under stress. Never alter DLX strategy merely to reclaim a few GiB.

## 10. Quorum queues: WAL, segment files, compaction, and replica placement

Quorum queues record operations (enqueue, ACK, delivery state, etc.) in a **Raft write-ahead log** and segment files. With a three-member queue across three nodes, each member maintains its own storage. Confirm/reclaim latency depends on Raft replication, disk IOPS, and follower state.

```mermaid
flowchart LR
    IN["Publish E1..E100"] --> L["Leader: Raft WAL"]
    L --> F1["Follower 1 WAL"]
    L --> F2["Follower 2 WAL"]
    L --> C["Raft commit / publisher confirm"]
    C --> ACK["Consumer delivery + ACK"]
    ACK --> M["Log entries obsolete"]
    M --> S["Snapshot/compaction"]
    S --> FREE["Filesystem space reclaimed<br/>not instantaneous"]
```

### 10.1. WAL and segments occupy disk differently from queue body bytes

Quorum queues on the same RabbitMQ node share a WAL for operations; WAL writes flush to disk and roll into per-queue-member segment files internally. Upon ACK, log entries become **obsolete**, yet segment files do not vanish instantly. WAL writes, snapshots, compaction, and fragmentation cause free disk and `message_bytes` to diverge.

Never manually delete `raft` log/segment files; you risk losing quorum and corrupting state. Never tune `raft.wal_max_size_bytes` simply because the WAL looks large without understanding RAM requirements, flush frequency, and disk I/O impact.

### 10.2. Note improvements starting in RabbitMQ 4.3

Per current RabbitMQ documentation, starting in **RabbitMQ 4.3**, quorum queues improve log compaction (Ra v3) to reclaim disk more efficiently when:

- ACKs arrive out of order.
- A few messages linger long-term or sit in delayed retry.
- Consumers ACK at differing speeds.

Previously, scattered unACKed messages could pin older segments much longer, inflating disk usage. Since 4.3, minor compaction removes segments with zero live entries while major compaction merges sparse segments in the background. **Improvement still does not mean instant reclaim upon ACK**.

If your cluster runs RabbitMQ 4.1/4.2, do not assume 4.3 compaction behavior. When upgrading for better compaction, follow the supported upgrade path, backup/replay plan, and feature compatibility checks.

### 10.3. When disk stays high after queues drain

Do not immediately report a "RabbitMQ disk memory leak". Check:

1. Did the queue drop both **Ready and Unacked**, or only Ready?
2. Do retry/DLQs still hold copies, including at-least-once DLX pending transfers?
3. Are other quorum queue members on the same node still growing?
4. Are segments awaiting compaction/snapshotting, or are Raft followers lagging?
5. Are external processes (logs, crash dumps, other queues, backups) consuming the filesystem?
6. Is disk/compaction lagging due to IOPS saturation?
7. Do version-specific Raft/WAL metrics show active progress?

**Safe interventions:** halt/rate-limit new ingress, reduce bulk traffic, expand node storage/IOPS per plan, and watch compaction and queue recovery. Never mass-restart RabbitMQ nodes, delete WAL files, or kill queue processes to "force release".

### 10.4. Quorum majority matters when scaling capacity up or down

If one node loses disk space, the RabbitMQ cluster might still have two healthy nodes, yet a disk alarm can block publishers cluster-wide. Removing the disk-full node from the cluster **is not** a safe default: quorum queues could lose majority if that node is an essential member. Check queue membership/leaders, `rabbitmq-queues quorum_status`, and network/storage before any scale/drain.

## 11. Expanding storage and capacity safely

Expanding storage is often a necessary temporary step to buy time, yet does not fix the root cause of a backlog. Separate two capacity dimensions:

1. **Space capacity:** adding bytes to clear disk alarms.
2. **Performance capacity:** increasing volume IOPS/throughput/latency so ACKs/compaction keep up.

A 1 TiB volume with low IOPS will still spike publisher confirm p99 and grow queue backlogs; conversely, a fast 100 GiB volume can still fill during an unthrottled backfill.

### 11.1. Bare metal / VM

Checklist before expanding disk:

- Identify the **actual filesystem** hosting the RabbitMQ data directory; inspect `rabbitmq-diagnostics status` and mount configs.
- Verify whether the storage backend supports online expansion or needs maintenance/restarts.
- Verify the filesystem supports online resizing and check inode limits.
- Never alter disk mount paths or copy `Mnesia/Raft` data elsewhere while the broker runs without a verified procedure.
- Ensure every RabbitMQ node has its **own data directory**; never share a writable directory across two nodes.
- After resizing, verify `df`, disk latency, and alarm state on every node.

### 11.2. Kubernetes StatefulSet / RabbitMQ Cluster Operator

For RabbitMQ Pods backed by PVCs:

1. Map **which PVC belongs to which node** and confirm the StorageClass/CSI has `allowVolumeExpansion`.
2. Inspect PVC size, Pod filesystem size, and cloud volume capacity; these three values can update at **different times**.
3. Apply changes via Operator/StorageClass-supported paths; some PVC templates or StorageClass fields **cannot be edited in place**.
4. During volume/filesystem expansion, preserve node/quorum availability and PDBs; some CSI drivers require Pod remount/restart.
5. Never delete a PVC to force a larger claim; that causes **data loss**.
6. Post-resize, verify `df -h` inside every Pod and confirm RabbitMQ disk alarms clear—do not rely solely on `kubectl get pvc`.

```bash
# Inspect in a lab namespace only; do not alter production PVCs casually.
kubectl -n messaging get pvc -o wide
kubectl -n messaging get statefulsets,pods -o wide
kubectl -n messaging exec orders-rmq-server-0 -- \
  df -h /var/lib/rabbitmq
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
```

### 11.3. A data-heavy node can become a bottleneck

Even after adding a new RabbitMQ node with a fresh PVC, **existing quorum queues may not automatically move or add members** onto it. Capacity growth requires examining queue leadership/member placement and version-specific auto-rebalance/quorum membership semantics; never assume adding a node spreads disk load immediately.

**Never scale down a disk-full node and delete its PVC** before queue members are safely migrated. Doing so can destroy majority/leaders and turn a disk incident into a data outage.

### 11.4. Setting `disk_free_limit` after resizing

After expanding storage, maintain a sensible disk alarm threshold for the **new peak write rate** and **recovery window**. Do not hardcode `disk_free_limit=1GB` on a huge volume just because "there is plenty of space". Record the limit in your source of truth (GitOps, config, Helm/Operator) and keep early warning alerts ahead of the broker threshold.

## 12. Four-level runbook: early warning, pre-alarm, active alarm, full disk

The runbook must prioritize **zero data loss and restoring message intake**. Time-based thresholds below are **examples**; tune each system to its RTO, storage resize speed, workload, and RabbitMQ detection latency.

| State | Illustrative signal | Goal |
| --- | --- | --- |
| **Level 0 — Healthy** | Headroom exceeds peak demand, queues drain within SLO | Track trends and capacity forecasts |
| **Level 1 — Warning** | Projected to hit safety reserve in 6 hours, Ready rising | Curb backlog growth sources, investigate root cause |
| **Level 2 — Critical/pre-alarm** | Projected to hit `disk_free_limit` in 1–2 hours or minimal headroom left | Rate-limit/stop bulk ingress, boost drain, prep resize |
| **Level 3 — Disk alarm active** | `rabbitmq-diagnostics alarms` reports disk alarm; publishers blocked | Keep consumer-only traffic running, restore safe headroom |
| **Level 4 — Filesystem full** | `df` at/near 100%, node I/O errors, broker may crash | Incident commander, storage-level recovery, data safety |

### 12.1. Level 1: early alert with time to spare

1. **Verify** the exact node, filesystem, and `disk_free_limit`.
2. Measure free bytes over 5m/30m/24h; calculate burn rate and time-to-safety.
3. Inspect top queues by `message_bytes_ready`/`messages_ready`, plus DLQs and quorum members on that node.
4. Check consumer count/ACK rate, handler p95/p99, DB/API health, and retry redeliveries.
5. Pause non-essential backfills; throttle producer ingest if ACK rate lags enqueue rate.
6. Assign an owner/escalation and request storage expansion if headroom cannot cover recovery time.
7. Watch both queue bytes **and** actual free disk to separate backlog growth from non-message file/log growth.

### 12.2. Level 2: high pressure, approaching alarm

1. **Preserve outbox/replay sources** and throttle producers via rate limits/circuit breakers.
2. Halt non-urgent imports; isolate bulk publishing from real-time flows where architecture allows.
3. Keep consumers healthy on dedicated connections with stable downstream capacity.
4. Check DLQ/poison retry loops to stop tight disk-writing loops.
5. Verify queue quorum status/leaders/replicas before touching cluster pods/nodes.
6. Prepare volume/IOPS expansion per runbook; avoid simultaneous rolling restarts.
7. Monitor free disk every minute and post progress plus forecasts in the incident channel.

### 12.3. Level 3: disk alarm active

When a disk alarm is active, publishers may time out on blocked TCP/connections. **Never** do the following: lower `disk_free_limit` to unblock, expand batch/in-flight buffers infinitely, kill publishers without outbox persistence, or delete messages/PVCs.

Safe recovery path:

1. **Confirm the alarm and pressure sources:**

   ```bash
   rabbitmq-diagnostics alarms
   rabbitmqctl list_connections name state
   rabbitmqctl list_queues -p / \
     name type messages_ready messages_unacknowledged \
     message_bytes_ready message_bytes_unacknowledged
   ```

2. Pause non-urgent upstream/backfills, keeping events in the outbox/ingestion source. Do not increase threads/retries on blocked producers just to beat timeouts.
3. Let **consumer-only connections** keep draining properly; monitor DB and DLQ. Never enable auto-ack to "flush" queues if messages require real processing.
4. If storage truly ran short, expand the volume safely; if non-RabbitMQ files (logs) filled disk, use **approved log rotation/truncation** strictly on non-data-store files. Never delete Raft segments.
5. Wait until the broker observes free bytes **above the limit**, verifying the alarm clears and `connection.unblocked` fires. The broker may take time to detect free space/complete compaction.
6. When publishers resume, **ramp up slowly**, reconciling confirms/UNKNOWN attempts in the outbox. Never replay millions of events at once.
7. Verify Ready/Unacked/Total, DLQ, ACK rate, disk burn rate, quorum, and business SLO.

**Important:** log rotation must verify which files are application logs eligible for system rotation; on nearly full volumes, copy+truncate or compression can consume extra space/IOPS, so follow proper procedures. Never run `rm -rf` arbitrarily inside `/var/lib/rabbitmq`.

### 12.4. Level 4: filesystem actually full

When free bytes hit 0:

- RabbitMQ may fail to write metadata/logs, fail restarts, or hit I/O errors.
- Prioritize creating **real free space** via storage expansion or cleaning verified external files.
- Never reset the database/`force_reset` or delete quorum segments just to boot fast.
- Never mass-restart all cluster nodes; if quorum queues lost majority, follow dedicated recovery runbooks.
- Keep log/metric/status collection **minimal** to avoid writing more to disk; the incident commander decides minimal diagnostics.
- Once stabilized, reconcile publisher confirms, consumer idempotency, and affected queues/metadata.

### 12.5. Close the incident only when all three conditions are met

A full-disk incident closes only when:

1. **Availability:** disk alarm cleared, queue leaders/quorum healthy, clients get publish confirms and consumers operate.
2. **Capacity:** free disk/headroom increased or consumption stabilized, with a capacity plan preventing recurrence.
3. **Business integrity:** outbox/inbox event IDs reconciled; DLQ/errors triaged; zero missing events, or an explicit data-loss/risk-acceptance report filed.

## 13. Java Client: reacting to `connection.blocked` without losing messages

RabbitMQ AMQP extensions provide `connection.blocked` and `connection.unblocked` to signal resource alarms. Java Client supports `BlockedListener` attached to a `Connection`. The code below illustrates a **publisher dispatch control signal**, not a complete durable outbox implementation.

### 13.1. Blocked-state listener

```java
package com.example.rabbitmq.capacity;

import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PublisherBlockState {
    private final AtomicBoolean blocked = new AtomicBoolean(false);

    public void register(Connection connection) {
        connection.addBlockedListener(new BlockedListener() {
            @Override
            public void handleBlocked(String reason)
                    throws IOException {
                blocked.set(true);
                // Increment metric/log ONLY for observability;
                // never perform blocking DB writes inside callback.
                System.err.println(
                        "RabbitMQ publishing blocked: " + reason);
            }

            @Override
            public void handleUnblocked() throws IOException {
                blocked.set(false);
                System.out.println(
                        "RabbitMQ publishing unblocked");
            }
        });
    }

    public boolean canDispatch() {
        return !blocked.get();
    }
}
```

### 13.2. Outbox dispatcher with bounded outstanding publisher confirms

```java
package com.example.rabbitmq.capacity;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;

public final class BoundedConfirmSender {
    private final PublisherBlockState blockState;
    private final Semaphore inFlight = new Semaphore(200);
    private final ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();
    private final ConcurrentLinkedQueue<Settlement> completions =
            new ConcurrentLinkedQueue<>();

    public enum Result { ACK, NACK, UNKNOWN }
    public record Settlement(String eventId, Result result) {}

    public BoundedConfirmSender(PublisherBlockState blockState) {
        this.blockState = blockState;
    }

    public void configureNewChannel(Channel channel) throws Exception {
        channel.confirmSelect();
        channel.addConfirmListener(
                (tag, multiple) -> settle(tag, multiple, Result.ACK),
                (tag, multiple) -> settle(tag, multiple, Result.NACK));
    }

    // Only ONE publishing thread may call tryPublish on this channel.
    public boolean tryPublish(
            Channel channel,
            String exchange,
            String key,
            String eventId,
            String json) throws Exception {

        // Requires durable outbox; false = not attempted.
        if (!blockState.canDispatch()) {
            return false;
        }
        if (!inFlight.tryAcquire()) {
            return false;
        }

        long seq = channel.getNextPublishSeqNo();
        pending.put(seq, eventId);
        try {
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .deliveryMode(2)
                            .build();
            channel.basicPublish(
                    exchange, key, true, props,
                    json.getBytes(StandardCharsets.UTF_8));
            // true: publish ATTEMPTED; not yet confirmed/processed.
            return true;
        }
        catch (Exception ex) {
            // Broker may have received publish unseen by client:
            // UNKNOWN; keep event in outbox to retry with same eventId.
            if (pending.remove(seq) != null) {
                completions.add(new Settlement(eventId, Result.UNKNOWN));
                inFlight.release();
            }
            throw ex;
        }
    }

    private void settle(long tag, boolean multiple, Result result) {
        if (multiple) {
            var snapshot = new ArrayList<>(
                    pending.headMap(tag, true).entrySet());
            for (Map.Entry<Long, String> item : snapshot) {
                if (pending.remove(item.getKey(), item.getValue())) {
                    completions.add(
                            new Settlement(item.getValue(), result));
                    inFlight.release();
                }
            }
        }
        else {
            String eventId = pending.remove(tag);
            if (eventId != null) {
                completions.add(new Settlement(eventId, result));
                inFlight.release();
            }
        }
    }

    // Invoke when channel closes (via external shutdown listener).
    public void channelClosed() {
        settle(Long.MAX_VALUE, true, Result.UNKNOWN);
        // A NEW channel must use a fresh sender/mapping.
    }

    // Outbox settlement worker polls this outside I/O callbacks.
    public Settlement poll() {
        return completions.poll();
    }
}
```

The example holds the semaphore permit **until** ACK/NACK/UNKNOWN settles; that differs from releasing right after `basicPublish`, which fails to bound outstanding confirms. Still, this is a **core mechanism demo** only:

1. Checking `canDispatch` before publish does not guarantee the broker stays unblocked when the frame hits the socket; `basicPublish` can still block on network/socket writes.
2. The demo's `ConcurrentLinkedQueue` is unbounded; production needs a **bounded completion queue** or durable result handoff handling full queues without dropping settlements.
3. With `mandatory=true`, you must handle **`basic.return`** and correlate by event/attempt: a confirm ACK on a returned publish still **does not mean routed successfully**.
4. When a channel/connection closes, call `channelClosed` and create a **fresh sender mapping/channel**. If callbacks race with shutdown, settle each sequence at most once; the sample uses conditional remove.
5. When confirms time out while the channel remains open, add a watchdog deadline/attempt tracker to settle stuck sequences as UNKNOWN. `channelClosed` covers only one failure mode.
6. Because channel sequence numbers reset, never mix pending maps across old and new channels. One publishing thread owns one channel.
7. Add an **in-flight byte budget** alongside the semaphore count, since a 1 MiB publish and a 1 KiB publish carry different costs.
8. The dispatcher/settlement worker handles writing durable outbox state, backoff, and metrics; never run blocking JDBC calls or retry publishes directly inside Java Client confirm callbacks.

Mark outbox CONFIRMED only upon **ACK with no mandatory return**; if unresolved, keep as UNKNOWN/retry under the same `eventId`. `BlockedListener` alone does not deliver at-least-once reliable publishing.

### 13.3. Avoid blocking callback threads

`handleBlocked`/`handleUnblocked` should only update an `AtomicBoolean`, counter, or non-blocking event queue. Never call JDBC, wait on locks, sleep long, or publish AMQP inside callbacks. During prolonged blocks, handle **ingress at the business layer** (such as returning HTTP 429 or persisting to outbox) instead of blocking indefinitely and exhausting servlet threads.

### 13.4. Why do client retries need an immutable `eventId`?

```text
Event evt-901: outbox PENDING
  attempt-1 -> RabbitMQ accepts, confirm lost -> UNKNOWN
  attempt-2 -> RabbitMQ accepts, confirm ACK

Consumer may receive two physical deliveries of evt-901.
Only a unique key evt-901 in inbox/transaction guarantees
the business side effect never runs twice.
```

Never substitute delivery tags or publisher sequence numbers for `eventId`. They are channel/attempt-scoped and change after reconnects.

## 14. Spring Boot / Spring AMQP: keeping consumers progressing and publishers backpressured

### 14.1. Controlled producer/consumer configuration

For Spring Boot integrating RabbitMQ AMQP 0-9-1:

```yaml
spring:
  rabbitmq:
    addresses: localhost:5672
    username: ${RABBITMQ_APP_USERNAME}
    password: ${RABBITMQ_APP_PASSWORD}
    virtual-host: /orders
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
```

**This configuration is illustrative** for a lab with existing user/vhost/queue. When enabling TLS, configure SSL/certificate verification per your Spring Boot version. `publisher-confirm-type: correlated` and `publisher-returns: true` require application callback/future handling and do not automatically maintain a durable outbox.

Prefetch/concurrency values above are **measurement starting points**, not production defaults. Excessive prefetch inflates Unacked while dropping Ready without improving real business throughput.

### 14.2. Sending a publish attempt with CorrelationData

```java
package com.example.orders;

import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderOutboxPublisher {
    private final RabbitTemplate rabbit;

    public OrderOutboxPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public CorrelationData dispatchAttempt(
            String eventId, String json) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        var correlation = new CorrelationData(attemptId);

        rabbit.convertAndSend(
                "orders.events", "order.created.v1",
                json, correlation);
        // Attempted send: DO NOT delete the outbox record here.
        return correlation;
    }
}
```

At the application layer, attach `ConfirmCallback` or `CorrelationData.getFuture()` and `ReturnsCallback`; outcomes include **ACK, NACK, returned, UNKNOWN**. Never mark `CONFIRMED` if RabbitMQ reports `basic.return` (unroutable). Do not run blocking DB writes inside callbacks; hand outcomes to a durable settlement worker.

During disk alarms, Spring AMQP may report blocked connections via client/connection lifecycle hooks, yet **the publisher still needs backpressure**: cap dispatch/concurrency, track pending confirms, and hold events in the outbox. A callback/future timeout **does not** prove the broker never received the message.

### 14.3. Consumer manual ACK after business commit

```java
package com.example.billing;

import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingQueueListener {
    private final BillingService service;

    public BillingQueueListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.billing.q", ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            // processOnce: commit DB transaction/inbox by eventId
            // before returning; duplicate handling must be idempotent.
            service.processOnce(eventId, message.getBody());
        }
        catch (NonRetryableEventException invalid) {
            // Safe only if the queue has a DLX/quarantine configured.
            channel.basicReject(tag, false);
            return;
        }
        catch (Exception transientError) {
            // Do not hot-requeue directly.
            // NACK false -> configured DLX routes to retry/DLQ.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK sits outside the business try block: if IO fails during ACK,
        // do not catch and send a second NACK for the same delivery tag.
        channel.basicAck(tag, false);
    }
}
```

The example requires two app-provided components: `BillingService.processOnce(String eventId, byte[] body)` and `NonRetryableEventException`. This is an ACK lifecycle skeleton, **not** production-complete code. To prevent duplicate processing, `processOnce` must:

1. Validate `eventId` and payload schema/version.
2. Insert **inbox/unique constraint** and side effect inside the same transaction whenever possible.
3. Commit cleanly before returning; retries of an existing event ID must create no second side effect.
4. Separate non-retryable and transient failures; use DLX/TTL retry topology with a **bounded attempt cap**, never hot requeues.
5. Have a DLQ/owner/runbook. Without a DLX, `basicReject` or `basicNack(..., false, false)` can **discard the message**, rather than retrying safely.

**Especially:** when DB handlers slow down, do not crank concurrency to 100 just to "flush the queue"; that saturates DB pools, fails more messages, and consumes more disk for retries.

If `basicAck` fails due to a channel/connection error post-DB commit, delivery state becomes **UNKNOWN** and the broker may redeliver after reconnect. Unique keys/inboxes on `eventId` are mandatory; never try sending a fallback `basicNack` on a broken channel, as that risks mis-acknowledging delivery tags.

### 14.4. Application metrics complementing RabbitMQ disk metrics

| Suggested app metric | Meaning | Notes |
| --- | --- | --- |
| `app_outbox_pending_total` | Events not yet confirmed/routed | Gauge, not built into RabbitMQ |
| `app_outbox_oldest_pending_age_seconds` | Age of oldest event still in source outbox | Measures lag ahead of producer |
| `app_publisher_blocked` | Boolean 0/1 per publishing connection | Correlate with broker disk/memory alarms |
| `app_publisher_confirm_latency_seconds` | Confirm p95/p99 histogram | Separates network/Raft/flow delays |
| `app_consumer_processing_seconds` | Handler p95/p99 histogram | Pinpoints DB/API bottlenecks |
| `app_business_events_committed_total` | Counter of successful business commits | Differs from broker ACK total when duplicates exist |
| `app_retry_attempts_total` | Retried events by reason | Bounded reason label to avoid cardinality issues |

The `app_*` names are **suggestions**, not built into Spring Boot. Emit via Micrometer/Actuator `/actuator/prometheus` or equivalent; **never put eventId/orderId into Prometheus labels**. Measure oldest pending age via DB/outbox rather than assuming queue-head age reflects business event age across every queue type.

## 15. Complete sizing scenario: from message backlog to storage expansion decision

### Context

Orders has two queues, `orders.billing.q` (3-member quorum) and `orders.audit.q`, consuming from the source event. The system sees a sudden traffic spike:

```text
orders.billing.q:
  ingress   = 120 msg/s
  committed =  90 msg/s
  avg body  =  32 KiB
  backlog growth  = 30 msg/s ≈ 3.30 GiB body/hour

RabbitMQ node free disk = 12 GiB
  disk_free_limit        = 4 GiB
  extra ops reserve     = 2 GiB
  safe headroom         = 6 GiB
```

**Queue-side conclusion:** if this rate lasts 3 hours, pending body bytes alone add nearly **9.9 GiB per queue member** (given matching placement). Yet you still do not know the actual `df` drop rate due to WAL/compaction and other queues.

### Comparing action choices

| Action | Throughput / Headroom | Risk |
| --- | --- | --- |
| A: increase publisher batch size only | Sends faster while consumer still handles only 90/s | Backlog grows faster; alarm hits sooner |
| B: pause 60 msg/s backfill and fix DB bottleneck to reach 110/s | Ingress drops to 60/s, consumer drains ~50/s | Must confirm DB headroom/transaction quality |
| C: expand PVC from 100Gi to 200Gi | Buys reaction time if resize works cleanly | Does not fix consumer bottleneck; storage cost |
| D: set `max-length-bytes` `drop-head` | Ready drops quickly | Business data loss without DLX/approval |
| E: `reject-publish` + durable outbox | Queue cap eases broker pressure; upstream buffers backlog | Outbox disk/DB also needs capacity monitoring |
| F: move messages from billing queue to DLQ in same cluster | Source Ready drops | Total storage may stay flat or grow from replication |

**A good decision** usually combines B + C when needed, plus E if the business allows rejecting/throttling. Never use D or F as a "disk-cleaning tool" without a message-preservation plan.

### Calculating drain time after fixing the root cause

Suppose post-remediation consumers process 160 msg/s, steady ingress is 100 msg/s, and Ready=36,000:

\[
T_{\text{drain}} \approx
\frac{36\,000}{160-100}=
600\text{ s}=10\text{ minutes}
\]

This is a message-count estimate, not a guarantee that free disk returns fully after 10 minutes. Requeues, duplicates, DLX, quorum log compaction, and real traffic shifts alter timing; **re-measure** at every milestone.

### Planning around failure scenarios

Beyond steady state, model:

- One consumer group down for **60 minutes** on peak day.
- One AZ/node lost, shifting quorum leaders and concentrating disk pressure.
- A large backfill running concurrently with online traffic.
- DLQ surging due to an external API outage leaving messages unprocessable.
- Quorum compaction falling behind due to saturated volume IOPS.
- PVC expansion requiring maintenance or delayed by CSI/cloud quotas.

Never extrapolate an entire year from one quiet 15-minute measurement.

## 16. Unit-testing time-to-safety calculations with Java/JUnit

Capacity forecast math can be tested **independently of RabbitMQ**. In real deployments, read `free`/`limit` from broker metrics, `reserve` from capacity policy, and `burn rate` from Prometheus. Guard against division by zero or showing negative numbers as valid durations.

### 16.1. Simple calculation helper

```java
package com.example.rabbitmq.capacity;

import java.util.OptionalDouble;

public final class DiskForecast {
    private DiskForecast() {}

    /**
     * @return estimated seconds until free reaches limit+reserve.
     *         Empty if burnRate <= 0, because a time-to-threshold
     *         cannot be forecast using a non-decreasing-free trend.
     */
    public static OptionalDouble secondsUntilSafety(
            long freeBytes,
            long limitBytes,
            long reserveBytes,
            double burnBytesPerSecond) {

        if (freeBytes < 0 || limitBytes < 0 || reserveBytes < 0
                || Double.isNaN(burnBytesPerSecond)
                || Double.isInfinite(burnBytesPerSecond)) {
            throw new IllegalArgumentException("Invalid disk metrics");
        }

        long safeHeadroom = Math.max(
                0L, freeBytes - limitBytes - reserveBytes);
        if (safeHeadroom == 0L) {
            return OptionalDouble.of(0.0);
        }
        if (burnBytesPerSecond <= 0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(
                safeHeadroom / burnBytesPerSecond);
    }
}
```

Inputs here are **byte counts (SI or binary units) as long values**, not strings like `12GB`. Within practical long/volume scales this math suffices; for massive scales, guard against overflow and unit mismatches.

### 16.2. JUnit 5 tests

```java
package com.example.rabbitmq.capacity;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.OptionalDouble;
import org.junit.jupiter.api.Test;

class DiskForecastTest {
    private static final long GIB = 1024L * 1024 * 1024;

    @Test
    void calculatesSixHoursToSafetyReserve() {
        OptionalDouble result = DiskForecast.secondsUntilSafety(
                12 * GIB, 4 * GIB, 2 * GIB, GIB / 3600.0);
        assertEquals(21_600.0, result.orElseThrow(), 0.0001);
    }

    @Test
    void alreadyBelowReserveReturnsZeroSeconds() {
        OptionalDouble result = DiskForecast.secondsUntilSafety(
                5 * GIB, 4 * GIB, 2 * GIB, GIB / 3600.0);
        assertEquals(0.0, result.orElseThrow());
    }

    @Test
    void noConsumptionTrendMeansNoFiniteForecast() {
        OptionalDouble result = DiskForecast.secondsUntilSafety(
                12 * GIB, 4 * GIB, 2 * GIB, -100.0);
        assertTrue(result.isEmpty());
    }
}
```

**Never mistake JUnit PASS for proof that your capacity plan is sound.** The hard part is estimating `burnBytesPerSecond` under bursts/retention/reclaim and verifying the filesystem on the **exact target node**. When free disk steps up and down from compaction, linear time-to-safety forecasts only trigger investigations—they never replace SLOs and incident response.

## 17. Practice labs: disk capacity and safe backlog handling

**Lab scope:** use a dedicated RabbitMQ/VM/container/Kubernetes namespace with recoverable storage, synthetic data, and zero real producers. Exercises triggering alarms require admin rights on the **lab** broker node, active monitoring, recorded baseline configs, and rollback before finishing. Never stress disks on shared systems or production clusters.

### Lab 1 — Read all four capacity metrics

Run `rabbitmq-diagnostics status`, `rabbitmq-diagnostics alarms`, `df -h`, and `rabbitmqctl list_queues` on the lab RabbitMQ. Record:

- Total/free filesystem bytes and inode usage.
- Current `disk_free_limit` and disk alarm status.
- Queue Ready/Unacked/Total.
- `message_bytes_ready` and `message_bytes_unacknowledged`.

**PASS:** explain why summing queue `message_bytes` does not necessarily equal `df` disk used.

### Lab 2 — Simulate backlog from consumer downtime

Create a durable test queue, publish 500 events with stable eventIds and publisher confirms without starting consumers. Observe Ready/Total, bytes, and free disk; start a manual-ACK consumer and measure throughput and lag.

**PASS:** Ready grows without consumers and drops upon ACK; do not assume free disk jumps immediately after ACK.

### Lab 3 — Identify stuck Unacked deliveries

Use a consumer with `prefetch=50`, receive 50 messages without ACKing yet; observe Unacked≈50, Ready dropping, Total nearly unchanged. Then ACK incrementally; inspect ACK counters and body bytes.

**PASS:** never confuse Ready=0 with a finished queue when Unacked>0.

### Lab 4 — Forecast time-to-safety from samples

Collect free disk 6 times at 5-minute intervals in the lab (no need to fill the disk). Compute trend `g`, `H_safe`, and time to safety reserve. Alter ingress/consumer rates, re-measure, and compare forecasts.

**PASS:** explain bytes/s vs. MiB/s units, linear extrapolation limits, and additional needed signals.

### Lab 5 — Trigger disk alarm safely via high threshold in an isolated lab

Do not fill the volume. Instead:

1. **Record the exact initial `disk_free_limit`** of the lab node.
2. Check actual free filesystem space, e.g., under 100 GiB.
3. Only on an **isolated lab** RabbitMQ, raise the limit **above current free space** to trigger the alarm:

   ```bash
   # LAB ONLY. Use only when actual lab free disk is < 100GB.
   rabbitmqctl set_disk_free_limit 100GB
   rabbitmq-diagnostics alarms
   rabbitmqctl list_connections name state
   ```

4. Observe publisher `connection.blocked`, while consumer-only connections continue receiving/ACKing.
5. **Restore the exact original value** (do not hardcode `1GB` if the original differed) via `rabbitmqctl set_disk_free_limit <original-value>`.
6. Verify the alarm clears and `connection.unblocked` arrives; verify zero unresolved UNKNOWN events remain in the outbox.

**PASS:** induce broker disk protection without actually filling the volume; distinguish runtime overrides from persistent config.

### Lab 6 — Disk alarm on a three-node cluster

In a **three-node lab cluster**, raise the disk threshold on **only one node** to trigger a cluster-wide resource alarm. Observe that publishing connections to other nodes can also become blocked. Then restore the exact threshold and verify every node clears the alarm.

**PASS:** explain why disk capacity planning must target the weakest node rather than cluster average free space. Never run on shared clusters.

### Lab 7 — Java producer handling blocked/unblocked

Attach `PublisherBlockState` from Section 13 to a lab producer. Use the simulated disk alarm from Lab 5. Verify the blocked metric, dispatcher pause, durable outbox retention, and gradual ramp-up after unblocking.

**PASS:** publisher avoids tight retry loops/unbounded memory allocation and never marks sent before confirm.

### Lab 8 — Publisher confirms UNKNOWN

On the lab broker, publish with confirms and sever the connection right after an attempt. Mark unsettled attempts UNKNOWN, retry with the same business eventId from the outbox, and check the consumer inbox unique constraint.

**PASS:** duplicate deliveries may occur, yet **zero duplicate business side effects** happen.

### Lab 9 — Compare `drop-head` and `reject-publish` overflow

Create two independent test queues with `max-length=10`; one using `drop-head`, the other `reject-publish`. Publish past the cap and measure Ready/returns/NACKs/possible DLQ.

**PASS:** distinguish dropping old messages from rejecting new ones; explain why policies alone cannot protect disk with high Unacked counts or quorum logs.

### Lab 10 — Do TTL and DLX reduce cluster-wide disk usage?

In the lab, configure a test queue with message TTL and DLX/target queue, letting messages expire with no consumer. Measure body bytes and actual filesystem free space before/after.

**PASS:** observe the source queue shrinks while the destination grows; do not claim total storage dropped; inspect `x-death` reason and retention policy.

### Lab 11 — Quorum queue compaction delay

Create a 3-member quorum queue in a **true three-node lab cluster**. Publish enough messages to create segments; ACK partially, hold some unacked, then ACK all. Measure queue Total and `df` per node over time.

**PASS:** observe that disk reclaim can lag or occur in steps, and RabbitMQ 4.3+ compaction improves over 4.1/4.2.

### Lab 12 — DLQ growth on poison events

Build a Retry → DLQ lab topology with bounded attempts and backoff. Send an invalid-schema event so it routes to DLQ. Measure DLQ bytes and oldest error age.

**PASS:** consumer avoids hot requeues and poison events are quarantined, yet the team must still triage DLQ capacity.

### Lab 13 — Scale consumers under DB limits

Publish a controlled backlog and run one, two, then four consumers with fixed prefetch. Measure ACK rate, DB p95/p99, and free disk. Stop scaling if DB error rates rise.

**PASS:** choose settings maximizing **business success throughput** without overloading downstream, not merely minimizing Ready.

### Lab 14 — StorageClass/PVC expansion

On a Kubernetes lab cluster, create a PVC using a StorageClass supporting expansion; verify `allowVolumeExpansion` first. Resize the volume per official procedure; compare requested size, PVC capacity, `df` inside the Pod, and RabbitMQ alarms.

**PASS:** do not delete the PVC; verify the filesystem inside the Pod actually reflects the new size and note CSI constraints.

### Lab 15 — Alerting on free bytes and limits

Enable `rabbitmq_prometheus`, scrape `node_coarse_metrics` and `node_metrics`, and add the `RabbitMQDiskSafetyMarginLow` alert. Use a **lab-appropriate threshold** so it fires without filling the real disk.

**PASS:** alert identifies the exact node label and resolves when headroom recovers, without summing free disk across three nodes.

### Lab 16 — Linear time-to-alarm inaccuracies during compaction

Construct synthetic time series where free disk declines steadily for 30 minutes then jumps upward due to compaction. Run `deriv()`/`predict_linear()` and compare with actual metrics.

**PASS:** explain the need for burn-rate smoothing, reserves, and caution with linear projections.

### Lab 17 — Diagnosing disk growth from logs instead of queues

On a **dedicated lab container**, create a test log file outside the RabbitMQ data directory or simulate log volume growth, then compare `df` against queue message bytes. Practice rotating the test file **without** touching Raft files.

**PASS:** isolate storage growth unrelated to RabbitMQ messages.

### Lab 18 — Near-alarm runbook without data loss

Given the scenario:

```text
RabbitMQ node A:
  Free disk      = 15 GiB
  Disk limit     =  5 GiB
  Extra reserve  =  3 GiB
  Burn rate      =  2 GiB/hour
  Queue Ready    = 300,000 messages
  Consumers      = 2
  ACK rate       = 100/s
  Ingress        = 160/s
```

**Task:** calculate safety headroom = 7 GiB and time-to-safety ≈ 3.5 hours. Propose a 5-step action order, specify whether rejecting publishes is permitted, how events stay safe in the outbox, and what metrics prove backlog drain.

**PASS:** provide a plan with zero purge/delete, noting exact data-loss risks if TTL/drop-head were used.

### Lab 19 — Recovering a node without losing majority

In a RabbitMQ lab cluster using quorum queues, simulate one node hitting an alarm, then inspect `quorum_status` and queued publisher confirms. Never stop two nodes simultaneously or force-reset. Restore storage headroom and watch leader/member catch-up.

**PASS:** recognize that a cluster-wide resource alarm **differs** from losing Raft majority; apply cause-appropriate recovery.

### Lab 20 — Post-incident reconciliation

After a simulated backlog/blocked incident, reconcile source outbox eventIds, publisher confirmations, downstream inbox/DB, and DLQ. Summarize:

- How many unique source business events occurred?
- How many events were confirmed and routed?
- How many events were UNKNOWN/retried?
- Were there duplicate physical deliveries?
- How many events committed exactly once downstream?
- Did free disk/time-to-safety return to target?

**PASS:** prove data completeness by eventId, not merely "queue Total = 0".

## 18. Troubleshooting by real symptoms

| Symptom | Possible cause | First check | Do NOT do |
| --- | --- | --- | --- |
| Producers time out across all nodes | One node has a disk/memory alarm blocking cluster-wide | `rabbitmq-diagnostics alarms` on each node | Increase retries/concurrency infinitely |
| Free disk drops fast while queue Ready stays flat | Logs, Raft write amplification, DLQ, other processes | `df` on exact mount, queue body bytes, logs | Purge unrelated queues |
| High Ready, Unacked≈0 | No consumers or wrong vhost/ACL | `list_queues consumers`, app logs | Keep growing disk without fixing listeners |
| Low Ready, very high Unacked | Large prefetch, stuck handlers, missing ACKs | ACK rate, app threads/DB latency | Conclude backlog is gone from Ready=0 |
| Total drops to 0 yet disk stays high | Quorum segments awaiting compaction, non-queue files | Raft/IO metrics, `df`, DLQ bytes | Manually delete WAL/segments |
| DLQ grows while source shrinks | Schema errors/TTL/NACK/overflow | DLQ routing, `x-death`, error owner | Replay entire DLQ immediately |
| Disk alarm stays active after ACKs | Delayed reclaim, new messages/logs, limit too high, different filesystem | Actual free vs. limit, node status | Lower limit to force unblock |
| Queue has max-length yet Total > limit | Unacked excluded; delayed/DLX semantics differ | Ready, Unacked, queue type | Treat queue length as a hard disk cap |
| Quorum queue slightly exceeds reject-publish cap | In-flight publishes before channel observes limit | Confirms, channel/window count | Rely on cap as exact byte budget |
| Pod/PVC shows new size yet free disk stays flat | Filesystem resize incomplete, different mount/path | `df` inside pod, CSI conditions | Delete PVC to recreate |
| Free storage exists yet confirms are slow | Disk IOPS throttling, Raft lag, network | Disk latency, quorum status, RTT | Only grow volume size |
| One node hits disk alarm, publishers blocked everywhere | Cluster-wide alarm propagation | Per-node free disk & alarms | Point publishers at another node to "dodge" |
| Consumers stall after scaling up | Downstream DB/API overloaded | DB pool/p95, error rates | Keep scaling endlessly |
| Monitoring shows `No data` | Exporter down, wrong family/labels, absent node | Prometheus Targets, endpoint, CLI | Treat missing series as free=0/healthy |
| Duplicate DB side effects after reconnect | Lost confirm/consumer ACK, missing idempotency | Outbox/inbox eventIds | Use delivery tags as business IDs |

## 19. Production checklist: always keep headroom for realistic incidents

### Capacity and storage design

- [ ] Every RabbitMQ node has its own disk/PVC with IOPS/latency matching workload; never share writable data directories across nodes.
- [ ] Capacity sized **per node**, considering queue member placement, quorum replicas, and peak body size distributions.
- [ ] Accounted for WAL/segments/snapshots, DLQs, retry queues, metadata, backups/logs, and fragmentation—not only queue body bytes.
- [ ] Free disk safety headroom covers RTO, storage expansion lead time, and background reclaim.
- [ ] `disk_free_limit.absolute` chosen via capacity analysis, never left at the 50 MB default.
- [ ] When updating limits dynamically, persistent config/GitOps stays synced; runtime changes vanish on restart.
- [ ] Volume/PVC expansion plan verified for CSI support, AZ constraints, and in-Pod filesystem resizing.
- [ ] Per-node alerts track free disk, inodes, IOPS latency, and PVC health.
- [ ] Quorum replication is never substituted for backups/definitions/source replay.

### Metrics and alerting

- [ ] Prometheus scrapes all RabbitMQ nodes individually, not through a random load balancer.
- [ ] `disk_space_available_bytes` and `disk_space_available_limit_bytes` collected on the exact same node.
- [ ] Early warning alerts fire ahead of disk alarms via safety reserve/time-to-safety, not % disk used alone.
- [ ] Alerts exist for active disk alarms / blocked publishers, correlated with memory alarms and flow control.
- [ ] Track queue Ready, Unacked, Total, bytes, consumers, and ACK/redelivery rates.
- [ ] Track business oldest pending age, outbox backlog, consumer processing p95/p99, and DLQ bytes.
- [ ] Never sum logical queue replicas erroneously or put eventIds into Prometheus labels.
- [ ] Distinguish missing series (exporter down) from zero values via target inventory alerts.
- [ ] SLO/capacity thresholds calibrated from real workloads, traffic bursts, and failure drills.

### Producers, consumers, and load limits

- [ ] Producers enable publisher confirms/mandatory returns and separate CONFIRMED, NACK, RETURNED, and UNKNOWN.
- [ ] Durable outbox/replay source prevents unbounded RAM buffering when publishers block.
- [ ] Bounded in-flight counts/bytes, business-priority rate limits, and backpressure enabled.
- [ ] Producer-only and consumer-only connections separated where possible.
- [ ] `connection.blocked/unblocked` callbacks update state/metrics only without blocking DB calls.
- [ ] UNKNOWN retries preserve original eventId with new attemptId; consumers are idempotent.
- [ ] Consumers ACK after DB commit with timeout/metrics; never use AMQP auto-ack for critical work.
- [ ] Consumer scaling accounts for DB/API headroom; prefetch is not abused just to shift Ready to Unacked.
- [ ] Retries use backoff/attempt caps/DLQ without poison hot loops.
- [ ] Plans exist to halt backfills/low-priority traffic ahead of alarms.

### Queue policies and data safety

- [ ] `max-length`/`max-length-bytes` understood properly: **not a hard cap on total PVC usage**.
- [ ] Effects of `drop-head` vs. `reject-publish` verified, with business approval if drops are allowed.
- [ ] Classic/quorum queue types and delayed/DLX/Unacked counting semantics checked before applying limits.
- [ ] DLX/DLQs have owners, storage budgets, retention, replay tooling, and alerts.
- [ ] Dead-lettering to another queue in the same cluster is never mistaken for freeing cluster storage.
- [ ] Quorum at-least-once DLX monitored for both source pending backlog and destination availability.
- [ ] TTL applied only to messages with valid business deadlines, never to silently discard mandatory events.
- [ ] Never purge/delete/reset queues, delete WAL/segments, or delete PVCs to "fix disk".
- [ ] Node failure/quorum status rehearsed prior to scaling, draining, or rolling upgrades.

### Runbooks and post-incident review

- [ ] On-call knows how to inspect `df` on the right mount, RabbitMQ alarms, queue bytes, and producer states.
- [ ] Sequence followed: curb ingress → fix consumers → expand storage/IOPS → measure recovery.
- [ ] Separate procedures exist for disk alarms vs. 100% full filesystems.
- [ ] Rollback plans cover policy/volume changes; never lower `disk_free_limit` solely to unblock.
- [ ] Outbox/inbox event IDs retained and reconciled after timeouts, redeliveries, and failovers.
- [ ] Close incidents only after verifying **quorum, confirmed publishing, ACK throughput, headroom, and business data completeness**.
- [ ] Postmortems update burn-rate forecasts, capacity plans, alert thresholds, and runbooks.

## 20. Self-check questions

1. How do RabbitMQ queue body bytes differ from actual filesystem bytes used?
2. Why do transient messages not guarantee RabbitMQ will never need disk space?
3. What is RabbitMQ's default `disk_free_limit`? Why shouldn't it be used unchanged for production workloads?
4. Can a disk alarm on one RabbitMQ node affect publisher connections on other nodes?
5. Why do consume-only connections typically continue receiving deliveries during resource alarms?
6. What do `connection.blocked` and `connection.unblocked` signal? Do they automatically guarantee exactly-once publishing?
7. Is `disk_free_limit.relative` based on RAM or % of filesystem capacity?
8. Which CLI commands display active alarms and free disk/limit state?
9. Why must `df` run on the exact filesystem hosting the RabbitMQ data directory?
10. How do `messages_ready`, `messages_unacknowledged`, and `messages` differ?
11. Can `message_bytes_ready` serve as the absolute disk footprint of a quorum queue?
12. Can a queue with Ready=0 and Unacked=5,000 still occupy disk space? Why?
13. If ingress=120 msg/s and removed=90 msg/s, how many messages per second does the backlog grow?
14. With backlog growth of 30 msg/s and average body 32 KiB, how many GiB/hour do body bytes grow?
15. If F=12 GiB, L=4 GiB, R=2 GiB, and g=1 GiB/hour, how long remains until the safety edge?
16. When free disk is increasing, can you compute time-to-alarm by dividing by zero or negative burn rate and claim "infinite safety"?
17. Why forecast using the node with the smallest headroom rather than cluster-average free bytes?
18. What signals distinguish "consumer offline" from "slow consumer/stuck ACKs"?
19. Why can raising prefetch make Ready drop while Total stays unchanged?
20. Why is adding more consumers not the answer when the DB pool is already saturated?
21. Which body bytes does `max-length-bytes` count? Does it include Unacked in classic/quorum queues?
22. How do `drop-head` and `reject-publish` behave differently when a queue reaches its limit?
23. For quorum queues, does `reject-publish` enforce an exact byte-level cutoff?
24. A publish fans out to two queues and one rejects. Can the producer receive NACK even though the other queue accepted the event?
25. How can TTL and dead-lettering shrink the source queue without reducing total cluster disk?
26. Why can quorum queue at-least-once dead-lettering keep messages in the source queue longer?
27. Why does ACKing on a quorum queue not immediately increase free disk?
28. How did RabbitMQ 4.3 improve compaction under out-of-order ACKs and lingering unacked messages?
29. If a Pod/PVC shows the expanded size yet the disk alarm stays active, what should you check?
30. When a disk alarm is active, which actions take priority and which must be strictly avoided?
31. Why is a publisher confirm timeout UNKNOWN rather than guaranteed un-published?
32. What is the difference between blocked producers and a broker having lost quorum?
33. Why can sharing one connection for both publish and consume complicate isolating resource alarms?
34. When testing disk alarms in a lab, can you raise `disk_free_limit` **temporarily** instead of filling the disk?
35. In postmortems, why is Total=0 insufficient to assert all business events completed?

## 21. References

Sources below are official documentation on **disk, backlogs, queue limits, alarms, metrics, publisher/consumer reliability, and operations**. Cross-check your **actual RabbitMQ version**, as quorum log compaction and certain queue policies have changed across releases.

- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Publisher Connection Blocked Notifications](https://www.rabbitmq.com/docs/connection-blocked)
- [RabbitMQ — Configuration: disk_free_limit and Storage](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Production Deployment Guidelines (Storage)](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Monitoring: Node/Queue Metrics](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — rabbitmqctl Manual (Queue Stats, Disk Limit)](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Queue Length Limits, Overflow Behaviour](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues: WAL, Log Compaction, DLX](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Quorum and Data Safety](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Memory Use](https://www.rabbitmq.com/docs/memory-use)
- [RabbitMQ — Kubernetes Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ Java Client — Connection.addBlockedListener API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Connection.html)
- [Spring AMQP — RabbitTemplate and Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — AMQP Messaging Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Kubernetes — Persistent Volumes and Expansion](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Prometheus — PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
