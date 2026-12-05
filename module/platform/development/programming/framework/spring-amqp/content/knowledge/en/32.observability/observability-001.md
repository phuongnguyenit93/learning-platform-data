# RabbitMQ Management, Prometheus, and Broker Metrics

> **Chapter:** Observability. **Context:** in **SPRING_AMQP**, applications use `RabbitTemplate` to publish, `@RabbitListener` to consume, route through exchanges, queues, and bindings, and handle acknowledgements, retries, dead-lettering, and transactions. This lesson focuses on **measuring the RabbitMQ broker side** using the Management UI/HTTP API and the Prometheus plugin, then correlating those metrics with application metrics to understand end-to-end reliability.

## 1. Why Is Broker Observability Part of Messaging Design?

An order creation service publishes the `order.created` event to the `orders.events` exchange. A binding routes the event to the `orders.jobs` queue; a Spring AMQP listener reads it and updates the database. When users report that orders are being processed slowly, at least four causes can produce the same symptom:

1. The producer failed to send to the broker, or the message was not routed into the queue.
2. Messages stay in the queue too long because consumers are not running or lack sufficient concurrency.
3. The broker delivered the message, but the consumer takes too long to process it, has not ACKed it, or continuously redelivers it.
4. The broker is under RAM/disk/connection pressure and is throttling publishers even though application code has not changed.

Looking only at `@RabbitListener` logs will not tell you which part is happening. Looking only at the number of messages in the queue is also not enough to conclude that the broker or the application is failing.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] --> EX["Exchange<br/>orders.events"]
    EX -->|binding / routing key| Q["Queue<br/>orders.jobs"]
    Q -->|deliver / prefetch| C["@RabbitListener<br/>Order Worker"]
    C --> DB[(Business DB)]
    P -.publisher confirms / returns.-> APP[Application metrics]
    C -.latency / errors / ACK.-> APP
    EX -.routing / rates.-> BROKER[Broker metrics]
    Q -.ready / unacked / consumers.-> BROKER
    BROKER --> PROM[Prometheus]
    APP --> PROM
    PROM --> G[Grafana / Alertmanager]
```

**Goal:** from metrics, you should be able to answer **"where is the bottleneck, who is impacted, and is it getting worse or recovering?"**. A good observability setup has three layers:

| Layer | Example data | Used to answer |
| --- | --- | --- |
| **Broker** | Queue ready/unacked, consumer count, publish/deliver/ack rates, connections, RAM/disk, alarms | Did RabbitMQ receive, hold, and deliver messages, and does it still have enough resources? |
| **Spring AMQP application** | `RabbitTemplate` confirm/return, listener duration/error, retry, DLQ, executor/DB latency | Did the producer/consumer complete the **business** work? |
| **Infrastructure and users** | CPU, I/O, network, event age, order completion time, SLO | How does the incident affect SLAs, and is intervention needed? |

**Distinguish delivery milestones:** a publisher confirm ACK says the broker accepted responsibility for the publish according to its semantics; it **does not prove** the consumer has finished. A consumer ACK says the delivery was processed/settled on the RabbitMQ side; it **does not by itself prove** that a DB transaction or an external API outside the broker succeeded unless the application ACKs strictly after completing side effects.

## 2. Two Primary Tools: Management and Prometheus

RabbitMQ has two plugins that serve complementary purposes:

| Aspect | `rabbitmq_management` | `rabbitmq_prometheus` |
| --- | --- | --- |
| Interface | Web UI + HTTP API | Prometheus-style HTTP endpoint |
| Default HTTP port | **15672** | **15692** |
| Access endpoints | `http://node:15672/`, `/api/overview`, `/api/queues/...` | `http://node:15692/metrics`, `/metrics/detailed` |
| Collection model | Management DB collects and aggregates statistics for display | Plugin exposes **node-local** metrics for Prometheus to scrape |
| Retention | Short, suitable for on-the-spot inspection | Prometheus/remote storage retains for days, weeks, months |
| Best used for | Manual troubleshooting, inspecting queues, exchanges, channels, policies, bindings | Long-term dashboards, PromQL, alerting, capacity planning |
| Cluster | Management HTTP API can query data across multiple nodes in a cluster via one node | **Scrape each node** to see each node's own metrics |
| Performance note | Has memory and statistics overhead; not preferred for long-term monitoring | Aggregated `/metrics` is relatively lightweight; per-object can be very costly in CPU/response size |
| Security | Login, user tags/permissions, HTTPS can be enabled | Default endpoint should be protected by network/private access; HTTP authentication/TLS can be enabled |

Neither plugin **replaces** AMQP 0-9-1 port 5672, AMQP 1.0, or stream protocol port 5552. The fact that the Management UI works does not guarantee that producers/consumers using the messaging protocol can still connect.

### 2.1. Enabling the Plugins in a Lab Environment

On a RabbitMQ node with administrative privileges:

```bash
rabbitmq-plugins enable rabbitmq_management
rabbitmq-plugins enable rabbitmq_prometheus

rabbitmq-diagnostics -s listeners
```

Verify the HTTP endpoints from an authorized machine:

```bash
# No login required for the Prometheus plugin when auth is not enabled.
curl -fsS http://localhost:15692/metrics | head -n 20

# curl will prompt for the password of an authorized account.
curl -fsS -u monitoring-user \
  http://localhost:15672/api/overview
```

Only use `guest/guest` on localhost for labs; never expose the Management UI or Prometheus endpoint to the public Internet. When deploying in containers or Kubernetes, verify port mappings, network policies, and allowed IP lists.

Example of running a test RabbitMQ node and enabling Prometheus:

```bash
docker run -d --rm --name rabbitmq-observability \
  -p 5672:5672 -p 15672:15672 -p 15692:15692 \
  rabbitmq:4.2-management

docker exec rabbitmq-observability \
  rabbitmq-plugins enable rabbitmq_prometheus
```

This is an example for **running on a development machine** with Docker and an appropriate image. The Management plugin is already enabled by the `-management` image; the Prometheus port still needs to be exposed and the plugin enabled. Production should pin an appropriate image/tag and manage configuration and credentials via a deployment system.

## 3. Reading the RabbitMQ Management UI Correctly

After opening `http://localhost:15672/`, the key screens are:

| Screen | What to look at | Questions to ask |
| --- | --- | --- |
| **Overview** | Total queues, connections, channels, consumers, publish/deliver/ack rates | Is the broker receiving and processing traffic? |
| **Queues and Streams** | `orders.jobs`: ready/unacked/total/consumer count, queue type, node/leader, rates | Is there a backlog on a specific queue, or are messages held by consumers? |
| **Exchanges** | Exchange existence, exchange type, bindings, routing | Does `orders.events` have the right `created` binding? |
| **Connections** | Client address, user, vhost, state, traffic, heartbeat | Are too many connections being opened/closed continuously? |
| **Channels** | Channel/consumer, prefetch, unacked, confirm/transaction state | Are messages stuck on a particular channel? |
| **Nodes** | Memory, disk, file descriptors, sockets, alarms | Is the broker hitting resource limits? |
| **Admin/Policies** | Users, permissions, queue policies, DLX, TTL, limits | Are retry/DLQ and access permissions configured properly? |

**Core queue indicators:**

```text
messages_ready           = number of messages waiting to be delivered to consumers
messages_unacknowledged  = number of messages delivered but not yet ACKed to the broker
messages                = ready + unacknowledged (for standard AMQP queues)
consumers               = number of consumers registered on the queue
```

If `ready` increases steadily while `consumers=0`, prioritize checking the listener/container, queue name, and permissions. If `unacked` is high and growing, inspect concurrency, prefetch, processing speed, downstream timeouts, and ACK logic. If `ready≈0` yet customers are still waiting a long time, messages may be **unacked**, already prefetched inside the JVM, or business logic is slow after the listener receives them.

Do not use `messages_ready==0` to declare that "all events have been processed". It only states that the queue had no messages **ready for delivery** at the moment of measurement.

### 3.1. HTTP API for Cross-Checking and Investigation

The Management UI uses the HTTP API behind the scenes. Common endpoints:

| Endpoint | Scope |
| --- | --- |
| `GET /api/overview` | Cluster-wide aggregated statistics, `queue_totals`, `object_totals` |
| `GET /api/nodes` | Statistics for RabbitMQ nodes |
| `GET /api/connections` | Open connections |
| `GET /api/channels` | AMQP channels |
| `GET /api/queues` | List of queues in authorized vhosts |
| `GET /api/queues/{vhost}/{name}` | Specific queue, message counts/rates/consumers |
| `GET /api/exchanges/{vhost}` | Exchanges by virtual host |
| `GET /api/bindings/{vhost}` | Bindings between exchanges and queues |

For example, the default virtual host `/` must be **URL-encoded as `%2F`**:

```bash
# Read-only GET operations in an authorized environment.
curl -fsS -u monitoring-user \
  http://localhost:15672/api/overview \
  | jq '{queue_totals, object_totals, message_stats}'

curl -fsS -u monitoring-user \
  'http://localhost:15672/api/queues/%2F/orders.jobs' \
  | jq '{name, messages, messages_ready,
          messages_unacknowledged, consumers, message_stats}'
```

Some `message_stats` or `*_details.rate` fields may be **absent** when there has been no activity yet or depending on statistics settings/version. Clients reading the JSON must handle missing fields; do not blindly treat a missing field as zero. With a very large list of queues, avoid calling `/api/queues` repeatedly every few seconds to aggregate metrics: use the dedicated Prometheus plugin instead.

### 3.2. Access Management

Management requires authentication and user tags. The `monitoring` tag allows broader metrics viewing via UI/API, but does not replace AMQP permissions. Per RabbitMQ documentation, you can create a **monitoring-only** user with the `monitoring` tag and permission regexes that match no queue/exchange:

```bash
# Use in an environment you administer; supply the secret outside shell history.
rabbitmqctl add_user monitoring-user
rabbitmqctl set_user_tags monitoring-user monitoring
rabbitmqctl set_permissions --vhost / monitoring-user '^$' '^$' '^$'
```

In production, prefer a secret manager, TLS, auditing, and network restrictions. `monitoring` grants broad visibility into cluster/vhost state, so only grant it to teams/agents that need it. Do not use a full-privilege admin account for every dashboard or script.

## 4. The `rabbitmq_prometheus` Plugin: From Endpoint to Long-Term Metrics

The Prometheus plugin serves metrics directly at the **RabbitMQ node** on default port **15692**. RabbitMQ does not need `rabbitmq_management` to export metrics via the Prometheus plugin. In a three-node cluster, Prometheus should scrape all **three node-local endpoints**; scraping only one node through a load balancer can miss metrics from the other nodes.

```mermaid
flowchart LR
    R1["rabbit-1:15692<br/>node-local"] --> P[Prometheus]
    R2["rabbit-2:15692<br/>node-local"] --> P
    R3["rabbit-3:15692<br/>node-local"] --> P
    P --> G[Grafana Dashboard]
    P --> A[Alert rules]
    A --> AM[Alertmanager]
```

### 4.1. Plugin Configuration

Example in RabbitMQ configuration (`rabbitmq.conf`):

```ini
prometheus.tcp.port = 15692

# The default endpoint should only be reachable by monitoring agents.
# When HTTP authentication is required:
# prometheus.authentication.enabled = true

# Return aggregated metrics on /metrics (keep default for large clusters):
prometheus.return_per_object_metrics = false
```

**Operational notes:** RabbitMQ must be able to read the config file, and the plugin must be enabled on **each node** to be scraped. Settings for `prometheus.tcp.ip`/TLS/HTTP auth and firewalls should be chosen per environment. An unauthenticated endpoint should only be reachable over a trusted network; if auth is enabled, configure credentials securely in the Prometheus scrape job.

### 4.2. Four Key Endpoints

| Endpoint | Data scope | Recommendation |
| --- | --- | --- |
| `GET /metrics` | **Aggregated** by metric group; by default does not bind each metric to an individual queue/connection | Use by default for aggregate dashboards with predictable cost |
| `GET /metrics/detailed` | **Selective detailed metric families** via `family`, `vhost`, `queue` query parameters | Prefer when per-queue visibility is needed on a broker with many objects |
| `GET /metrics/per-object` | All per-object metrics, regardless of `prometheus.return_per_object_metrics` | Use deliberately only in environments with few objects; response/CPU can be very large |
| `GET /metrics/memory-breakdown` | Breakdown of RabbitMQ memory usage by component | Scrape infrequently or only during investigations, as it inspects many Erlang processes |

**Common pitfall:** `/metrics` returns **aggregated** metrics by default, so you cannot get `queue="orders.jobs"` from every series on that endpoint. Metrics prefixed with `rabbitmq_detailed_*` come only from `/metrics/detailed`, whereas `rabbitmq_*` names from aggregated/per-object endpoints may differ. Do not copy PromQL from a source using a different endpoint type and expect the same metric names.

Example fetching only important queue metrics:

```bash
# Fetch ready, unacked, total, and consumer count per queue.
curl -fsS \
  'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

# Fetch only queues starting with "orders." in the specified vhost.
curl -fsSG \
  --data-urlencode 'family=queue_coarse_metrics' \
  --data-urlencode 'vhost=/' \
  --data-urlencode 'queue=^orders\.' \
  http://localhost:15692/metrics/detailed
```

By default, `/metrics/detailed` **returns no metrics if the `family` parameter is omitted**. The query selects metric families:

- `queue_coarse_metrics`: ready/unacked/total per queue.
- `queue_consumer_count`: consumer count per queue.
- `queue_delivery_metrics`: delivery, ACK, and redelivery counters.
- `node_coarse_metrics`: lightweight node information such as memory/disk/file descriptors.
- `node_metrics`: additional node limits such as memory watermark, disk watermark, and file-descriptor limit.
- `connection_churn_metrics`: connections/channels opened and closed over time.

Choose **the smallest set sufficient to answer operational questions**; avoid requesting all of `queue_metrics`, `channel_metrics`, and `connection_metrics` on every scrape unless truly needed.

### 4.3. Illustrative Prometheus Scrape Configuration

Example where Prometheus can directly reach the DNS names of three RabbitMQ nodes:

```yaml
global:
  scrape_interval: 30s

scrape_configs:
  - job_name: rabbitmq-broker
    metrics_path: /metrics
    scrape_interval: 15s
    static_configs:
      - targets:
          - rabbit-1.internal:15692
          - rabbit-2.internal:15692
          - rabbit-3.internal:15692

  - job_name: rabbitmq-queues
    metrics_path: /metrics/detailed
    scrape_interval: 30s
    params:
      family:
        - queue_coarse_metrics
        - queue_consumer_count
        - queue_delivery_metrics
        - node_coarse_metrics
        - node_metrics
        - connection_churn_metrics
      vhost: ['/']
      queue: ['^orders\.']
    static_configs:
      - targets:
          - rabbit-1.internal:15692
          - rabbit-2.internal:15692
          - rabbit-3.internal:15692
```

Prometheus URL-encodes query parameters automatically. The `queue` filter applies to queue-scoped metrics; `node_*` or `connection_churn_*` still describe the node, independent of queue names.

**The 15s and 30s intervals are practical suggestions**, not mandatory settings. Choose scrape intervals based on node count, metric series, desired alert latency, and measured overhead. In Kubernetes, replace `static_configs` with appropriate service discovery/`ServiceMonitor`, ensuring each RabbitMQ node is scraped individually and series carry an instance-distinguishing label.

When authentication is enabled on the plugin, add `basic_auth` or an appropriate secret file configuration in Prometheus; do not hardcode passwords in committed files. In production, configure `scrape_timeout` smaller than `scrape_interval` and check target health on Prometheus's **Targets** page.

## 5. Exact Definitions of Important Metrics

### 5.1. Queue State: Do Not Confuse Ready and Unacked

The following metrics belong to `/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count`:

| Metric (RabbitMQ 4.x) | Type | Meaning |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Messages **waiting** to be delivered to consumers |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Messages **delivered** but not yet ACKed |
| `rabbitmq_detailed_queue_messages` | Gauge | Total ready + unacked per queue |
| `rabbitmq_detailed_queue_consumers` | Gauge | Number of consumers registered on the queue |

With `@RabbitListener`, if a queue has multiple consumers, `unacked` can reach roughly `concurrency × prefetch` for active consumers, including messages already dispatched by the broker that are still buffered on the client. **High unacked is not always a failure**; comparing against the baseline, downstream processing capacity, and consumer count tells you whether there is a bottleneck.

Examples:

| `ready` | `unacked` | `consumers` | Initial assessment |
| ---: | ---: | ---: | --- |
| 0 | 0 | 4 | Queue was completely drained at measurement time; application metrics are still needed to confirm business completion |
| 10.000 | 0 | 0 | No consumers; check listener config/connectivity |
| 10.000 | 32 | 4 | Consumers are working, but publish rate may exceed throughput |
| 0 | 1.000 | 4 | Large prefetch or slow processing/ACK; check prefetch, DB, timeouts |
| 0 | 0 | 0 | No messages and no consumers; may be normal for an unused queue |

These numbers are **illustrative only** and must not be treated as universal thresholds for every system. Quorum queues or streams have distinct queue/retention architectures; do not infer throughput, messages on disk, or expired events from queue depth alone.

### 5.2. Message Flow: Is the Queue Growing Because the Producer Is Fast or Consumers Are Failing?

Include `queue_delivery_metrics`:

| Counter | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Messages delivered to consumers in manual acknowledgement mode |
| `rabbitmq_detailed_queue_messages_delivered_total` | Messages delivered to consumers in AMQP 0-9-1 automatic acknowledgement mode |
| `rabbitmq_detailed_queue_messages_acked_total` | Messages ACKed by consumers |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Number of redelivered messages; **not synonymous with unique business errors** |
| `rabbitmq_detailed_queue_get_ack_total` | Messages fetched via `basic.get` with manual ack |
| `rabbitmq_detailed_queue_get_empty_total` | Number of `basic.get` calls returning empty (inefficient polling) |

Names ending in `_total` are **counters**, so use `rate(metric[5m])` or `increase(metric[5m])` instead of taking naive differences between two snapshots (counters can reset on broker restart).

**Common pitfall:** `@RabbitListener`'s default `AcknowledgeMode.AUTO` in Spring means **the Spring container ACKs after the listener succeeds**; at the broker level this is still **manual acknowledgement mode** (not protocol `autoAck=true`). Therefore, watching `*_delivered_ack_total` matters more than guessing from the `AUTO` name in Spring.

### 5.3. Broker Node: RAM, Disk, File Descriptors, and Erlang VM

The two families `node_coarse_metrics` and `node_metrics` provide:

| Metric | What to watch |
| --- | --- |
| `rabbitmq_detailed_process_resident_memory_bytes` | Resident memory used by the Erlang VM |
| `rabbitmq_detailed_resident_memory_limit_bytes` | Memory high watermark threshold |
| `rabbitmq_detailed_disk_space_available_bytes` | Node free disk space |
| `rabbitmq_detailed_disk_space_available_limit_bytes` | Disk free low watermark |
| `rabbitmq_detailed_process_open_fds` / `rabbitmq_detailed_process_max_fds` | Open file descriptors / limit |
| `rabbitmq_detailed_process_open_tcp_sockets` / `rabbitmq_detailed_process_max_tcp_sockets` | Open sockets / limit |
| `rabbitmq_detailed_erlang_processes_used` / `rabbitmq_detailed_erlang_processes_limit` | Erlang processes used / limit |
| `rabbitmq_detailed_erlang_scheduler_run_queue` | Scheduler run queue pressure in the Erlang VM |

RabbitMQ triggers a **memory alarm** or **disk alarm** when protective thresholds are crossed; publishers may be blocked/throttled while consumers can continue consuming to relieve pressure. Do not try to fix this merely by increasing `RabbitTemplate` timeouts; address the root cause filling disk/RAM, backlog, message size, or configuration limits.

Measure CPU, iowait, filesystem, and network from **separate node_exporter/cAdvisor/infrastructure metrics**: RabbitMQ metrics do not replace kernel/OS metrics. Especially with RabbitMQ Streams, page cache and segment capacity must be monitored alongside broker memory/disk.

### 5.4. Connection/Channel Churn

The `connection_churn_metrics` family provides these counters:

```text
rabbitmq_detailed_connections_opened_total
rabbitmq_detailed_connections_closed_total
rabbitmq_detailed_channels_opened_total
rabbitmq_detailed_channels_closed_total
```

If both `connections_opened_total` and `connections_closed_total` climb rapidly, check for a **reconnect storm**, credentials, heartbeat, network path, `CachingConnectionFactory`, or code creating a new connection per message. Channel count can exceed physical connection count because **multiple channels share one connection**.

## 6. Practical PromQL for Broker and Queues

The queries below assume the `rabbitmq-queues` Prometheus scrape job from Section 4, vhost `/`, and queue `orders.jobs`. Metric names come from `/metrics/detailed`, **not** from aggregated `/metrics`. When your application uses different queue/vhost names, adjust the filters accordingly.

### 6.1. Backlog by Queue

```promql
# Messages waiting to be delivered across all scraped queues.
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

```promql
# Orders queue: number of messages waiting.
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="orders.jobs"
}
```

Note: if a queue is represented across **multiple nodes/replicas** or the system scrapes the same node twice, `sum` can double-count data. Inspect the `instance` and `node` labels and queue placement; when you need the value from the responsible node, scope to the right target or use an aggregation appropriate to the queue type and deployment. Do not blindly apply `sum` to every metric carrying a `node` label.

### 6.2. Messages Delivered but Unacked

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="orders.jobs"
}
```

Place this side by side with `ready` and `consumers`. If `unacked` stays near `consumers × prefetch` for a sustained period while `ready` continues to grow, consumers may be slow or prefetch may be too high. If `unacked` is 0 while `ready` is large, consumers may be absent or not receiving messages; more data is needed before confirming the cause.

### 6.3. Queues with No Consumers

```promql
rabbitmq_detailed_queue_consumers{
  vhost="/", queue="orders.jobs"
} == 0
```

For a queue whose series is missing (because the queue was deleted, a scrape failed, or a filter excluded it), this expression **does not emit 0 on its own**. Monitor `up`/`absent(...)` and queue inventory to distinguish "consumer count = 0" from "no data".

### 6.4. ACK Throughput and Redelivery Rate

```promql
# 5-minute average ACK/second on the orders queue.
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="orders.jobs"
  }[5m])
)
```

```promql
# Redeliveries/second — detect hot retry loops.
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/", queue="orders.jobs"
  }[5m])
)
```

```promql
# Number of redeliveries in the past 15 minutes.
sum by (vhost, queue) (
  increase(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/", queue="orders.jobs"
  }[15m])
)
```

`rate` and `increase` are only for **counters**. Do not use `rate` on `messages_ready`: it is a **gauge** (values rise and fall with message volume). To see whether `ready` is rising, look at the chart slope or use `delta(gauge[5m])` to measure net change over the window.

```promql
delta(
  rabbitmq_detailed_queue_messages_ready{
    vhost="/", queue="orders.jobs"
  }[5m]
)
```

A positive value means the net number of ready messages increased between the start and end of the window; it **does not by itself prove** how many messages producers sent or how many listeners processed. Redeliveries, purges, TTL, DLX, and consumer changes can all affect queue depth.

### 6.5. Broker Memory/Disk Headroom

```promql
# Current RAM used relative to memory watermark.
rabbitmq_detailed_process_resident_memory_bytes
/
rabbitmq_detailed_resident_memory_limit_bytes
```

```promql
# Free disk space relative to disk low watermark.
rabbitmq_detailed_disk_space_available_bytes
/
rabbitmq_detailed_disk_space_available_limit_bytes
```

A RAM ratio approaching 1 or a disk ratio dropping toward 1 is a signal worth investigating. These are **not** universal thresholds for all systems; check how RabbitMQ calculates memory, disk watermarks, filesystem mounts, and resource alarms. Metrics from the Prometheus plugin may not reflect an infrastructure issue such as a disk I/O spike; you must also check OS metrics.

### 6.6. Connection/Channel Churn

```promql
rate(rabbitmq_detailed_connections_opened_total[5m])
```

```promql
rate(rabbitmq_detailed_connections_closed_total[5m])
```

```promql
rate(rabbitmq_detailed_channels_opened_total[5m])
```

If both opened and closed connections rise continuously, compare against actual message traffic and baseline. When RabbitMQ drops connections en masse, many `CachingConnectionFactory` / listener container instances can reconnect at nearly the same time. Check DNS, TLS/auth, broker restarts, heartbeats, and backoff strategies with jitter.

### 6.7. Is the Scrape Target Alive?

```promql
up{job="rabbitmq-broker"} == 0
```

`up=0` indicates Prometheus failed to scrape a discovered target. It **does not** necessarily mean the broker stopped processing messages: only the HTTP metrics port, plugin, or firewall may be broken. Furthermore, when a target disappears **from service discovery**, the `up` series may vanish completely, so you also need expected target count checks, `absent(...)`, or discovery monitoring. Never treat `up=1` as proof that consumers and producers are still healthy.

## 7. From Metrics to Actionable Incident Dashboards

A good dashboard answers in order: **"is the broker healthy → where are messages going → are consumers processing them?"**, rather than piling up dozens of context-free charts.

### 7.1. Suggested Dashboard Structure

| Group | Recommended panels | Meaning |
| --- | --- | --- |
| **Cluster health** | Nodes up, memory headroom, disk headroom, FD/socket usage | Is the broker at risk of blocking publishers or exhausting resources? |
| **Traffic flow** | Publish/deliver/ACK rates, connection/channel churn | Is the system maintaining steady message flow? |
| **Queue depth** | Ready, unacked, total for critical queues | Is the backlog at the broker or inside consumers? |
| **Consumer progress** | Consumers, ACK/s, redelivery/s, consumer capacity (when available) | Are consumers down, stalled, or in a retry storm? |
| **Error handling path** | DLQ depth, message age in outbox/app, retry count | Are messages being skipped or stuck waiting too long? |
| **Business latency** | p95/p99 listener duration, DB/HTTP latency, event end-to-end age | How much latency are users experiencing? |

The RabbitMQ team provides **official Grafana dashboards** for Overview, Erlang runtime, inter-node communication, and Raft/quorum. You can import them and adjust thresholds/labels for your real cluster rather than building every dashboard from scratch.

### 7.2. Correlating Panels to Cut Time to Root Cause

For example, when `ready` rises quickly on `orders.jobs`, an operator should inspect within the same time window:

1. `ready` and `unacked` for that queue.
2. `consumer count`, ACK rate, and redelivery rate.
3. RabbitMQ memory/disk/resource alarms.
4. Spring `@RabbitListener` duration/error count, executor active threads, and JDBC pool.
5. DLQ depth, retried event counts, and producer publish confirms/returns.

**Never deduce a root cause from a single chart line.** For instance, rising `ready` with unchanged consumer count could come from a producer surge, a slow downstream API, or large payloads. Compare it against ACK throughput and application latency. If publish rate is 0, check `RabbitTemplate` errors, exchanges/bindings, and producer connections before scaling consumers.

### 7.3. Broker Metrics Do Not Replace Actual Message Wait Time

Seeing `ready=500` and an ACK rate of `100/s` might tempt you to estimate a ~5-second drain time **if** no new messages arrive and throughput holds. That is only a rough estimate, **not** a percentile latency or SLA guarantee.

To measure "when an event was created vs. when processing finished", you need timestamps and metrics in the application, for example:

```text
event_created_at: when the business event was created
message_published_at: when broker publish was confirmed or logged in outbox
listener_started_at: when processing attempt started
business_committed_at: when business side effects committed

end_to_end_latency = business_committed_at - event_created_at
```

Avoid computing latency from clocks on different machines without NTP synchronization or accounting for clock skew. If storing timestamps in message headers, ensure consistent schema and timezone; never attach timestamps or event IDs as **metric labels** because that explodes cardinality.

## 8. Alerting: Measure What Is Worth Waking Someone Up For

A good alert needs three parts: **condition**, **duration**, and **action/runbook**. If every single occurrence of `messages_ready > 0` pages on-call, the system will fire constantly even during normal operation.

### 8.1. Signals Worth Alerting On

| Situation | Example condition | Priority depends on |
| --- | --- | --- |
| Broker node metrics endpoint lost | `up=0` sustained for several minutes | Are other nodes/replicas still serving traffic? |
| Sharp drop in memory headroom | Memory used / memory watermark ratio near 1 | Are resource alarms active and publishers blocked? |
| Free disk near low watermark | Disk free / low watermark near or below 1 | Is there risk of being unable to persist messages? |
| Business queue **has no consumers** | `consumers=0` and `ready>0` sustained | Must this queue be processed continuously? |
| Backlog exceeds SLA | Rising ready and oldest event age exceeds SLO | Is processing speed keeping up with producers? |
| Redelivery storm | `rate(redelivered_total[5m])` many times above baseline | Poison message, tight retry loop, or consumer crashes? |
| DLQ accumulation | DLQ depth > 0 beyond allowed time | Is there a triage and replay workflow? |
| Sudden spike in connection churn | Opened/s and closed/s spike simultaneously | Reconnect storm, credentials, network, broker restart? |

Thresholds in the examples below are **for lab use only**; production applications must set them based on normal traffic, retention, queue criticality, and desired recovery time.

### 8.2. Example Prometheus Alert Rules

Store these rules in your **dedicated monitoring system configuration**, not inside `rabbitmq.conf`. `Prometheus` or Prometheus Operator must load this rule group.

```yaml
groups:
  - name: rabbitmq-orders
    rules:
      - alert: RabbitMQBrokerScrapeDown
        expr: up{job="rabbitmq-broker"} == 0
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape RabbitMQ node metrics"
          description: "Check node, plugin, port 15692, TLS, and network."

      - alert: OrdersQueueNoConsumers
        expr: |
          (
            rabbitmq_detailed_queue_consumers{
              vhost="/", queue="orders.jobs"
            } == 0
          )
          and on(instance, vhost, queue)
          (
            rabbitmq_detailed_queue_messages_ready{
              vhost="/", queue="orders.jobs"
            } > 0
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Orders queue has messages but no consumers"

      - alert: OrdersQueueBacklogHigh
        expr: |
          rabbitmq_detailed_queue_messages_ready{
            vhost="/", queue="orders.jobs"
          } > 1000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Ready messages in orders.jobs exceeded lab threshold"
```

**Limitations of the sample rules:**

- Thresholds `1000`, `5m`, and `10m` are illustrative only; replace them according to your actual SLOs and baselines.
- `OrdersQueueNoConsumers` uses the Prometheus target label (`instance`) to join two metrics for the same queue. If your system relabels targets or distributes queue metrics across nodes differently, adjust the join accordingly.
- These rules only work if the `rabbitmq-queues` job scrapes `queue_coarse_metrics` and `queue_consumer_count`, targets the right vhost/queue, and the metrics exist.
- `up=0` does not detect a target **disappearing from service discovery**; add expected node count monitoring or `absent(...)` depending on your deployment.
- When an alert fires, do not immediately purge the queue or restart all consumers. Identify why they are unable to process messages.

### 8.3. Symptom-Based Runbook

| Alert / symptom | Investigation steps | Safe initial action |
| --- | --- | --- |
| `up=0` | Ping/HTTP to 15692; `rabbitmq-diagnostics -s listeners`; plugin/node logs | Restore endpoint/network path; separate metrics failure from AMQP outage |
| `ready` rising + consumer=0 | Management UI Queue, Spring listener startup logs, queue name/vhost | Fix permissions/connection/container; do not blindly raise prefetch |
| `unacked` rising + ACK rate falling | Channel/prefetch, thread dump, JDBC/HTTP timeouts | Reduce concurrency/throttle downstream; check for stuck listeners |
| `redelivered_total` rising rapidly | Listener errors, retry config, DLX, delivery-limit | Stop hot requeue loop; use bounded retry backoff and route poison messages to DLQ |
| Memory/disk alarm | `/api/nodes`, watermarks, disk mounts, queue sizes, infrastructure I/O | Reduce publish/load, drain backlog deliberately; never delete data arbitrarily |
| Connection churn | Connections page, heartbeat, TLS/auth, factory lifecycle | Fix connection errors and spread reconnects with backoff/jitter |

**Good design separates two kinds of notifications:** (1) Alerts that require immediate on-call action because an SLO is at risk of breach; (2) low-level dashboards/events for analysis when no action is needed yet. Reducing alert noise keeps critical alerts from being ignored.

## 9. Correlating Broker Metrics with Spring AMQP / Micrometer

Broker metrics show "what the broker sees". The application also needs to measure **whether business processing methods succeeded**, publish confirm/return outcomes, and end-to-end latency. On Spring AMQP **3.0+**, `RabbitTemplate` and listener containers support **Micrometer Observation**.

### 9.1. Enabling Observation on Template and Listener Factory

When configuring beans manually:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrderObservabilityConfig {

    @Bean
    RabbitTemplate observedRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean("observedOrderListenerFactory")
    SimpleRabbitListenerContainerFactory observedOrderListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setObservationEnabled(true);
        return factory;
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class ObservedOrdersListener {
    private final OrderService orderService;

    ObservedOrdersListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
        id = "observedOrders",
        queues = "orders.jobs",
        containerFactory = "observedOrderListenerFactory")
    public void receive(String orderId) {
        orderService.process(orderId);
    }
}
```

`OrderService` is an application-provided component. If using Spring Boot auto-configuration instead of manual bean definitions, you can enable the corresponding **Spring Boot 3.x** properties:

```yaml
spring:
  rabbitmq:
    template:
      observation-enabled: true
    listener:
      simple:
        observation-enabled: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

To use `/actuator/prometheus`, you need Spring Boot Actuator, the Micrometer Prometheus registry, and endpoint exposure permissions matching your security policy. With Spring Boot **4.x** or AMQP 1.0 modules, verify the **starter/property namespace** in use instead of blindly copying Boot 3.x configuration.

### 9.2. Do Not Confuse Application Metrics and Broker Metrics

| Source | Endpoint | Representative data |
| --- | --- | --- |
| RabbitMQ Prometheus plugin | `rabbit-node:15692/metrics` | Broker-side memory/disk/connections/queues/routing/deliveries |
| Spring Boot Actuator | `app-instance:8080/actuator/prometheus` | Request latency, JVM, executors, listener observations, business counters |
| RabbitMQ Management HTTP API | `rabbit-node:15672/api/...` | Topology, permissions, queue/connection details for investigation |

Scraping only `/actuator/prometheus` does not give you all broker metrics. Scraping only `15692/metrics` does not give you listener duration, JDBC pool stats, HTTP errors, or application producer confirm timeouts.

Spring AMQP defines observations such as `spring.rabbit.template` and `spring.rabbit.listener` (and active observations). **Exact Prometheus metric names may have dots/units converted to underscores or suffixes depending on Micrometer and registry/version**, so inspect the actual output at `/actuator/prometheus` before writing PromQL. When observation is enabled, legacy Micrometer timers for listeners/templates may be replaced by observation-managed metrics; do not sum both sources as if they were two separate executions.

### 9.3. Adding Business Metrics When Needed

Broker metrics do not know whether `OrderService.process(...)` updated the database or called a downstream HTTP service successfully. In the application, you can count processing outcomes with Micrometer:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
class OrderProcessingMetrics {
    private final Counter success;
    private final Counter failure;

    OrderProcessingMetrics(MeterRegistry registry) {
        this.success = Counter.builder("orders.processed")
            .tag("result", "success")
            .register(registry);
        this.failure = Counter.builder("orders.processed")
            .tag("result", "failure")
            .register(registry);
    }

    void onSuccess() { success.increment(); }
    void onFailure() { failure.increment(); }
}
```

Place counters at the exact **business commit point**, not merely when the listener receives the message. If a listener retries, track attempt counts and completed business events separately; do not mix them into one metric. For latency analysis, use Timer/Observation for business work and store event IDs/trace IDs in **logs/tracing**, rather than turning them into metric labels.

## 10. Observability Cost and Security: Metrics Need a Budget Too

### 10.1. Avoiding Cardinality Explosions

Each combination of label values creates a separate **time series**. For example:

```text
10 vhosts × 1.000 queues × 3 RabbitMQ nodes × 12 metrics
≈ 360.000 time series (illustrative estimate)
```

This is illustrative only; actual series counts depend on labels, metric types, queue placement, replication, and scrape results. Including connection IDs, channel IDs, or client IPs as labels can produce far more series during rapid connection churn.

**Scale recommendations:**

1. Use aggregated `/metrics` for broker health charts across all nodes.
2. Select only critical queues to investigate via `/metrics/detailed` with `family` and `queue`/`vhost` filters.
3. Avoid `/metrics/per-object` on brokers with tens of thousands of connections/queues unless you have evaluated its cost.
4. Put `/metrics/memory-breakdown` on a much slower scrape job, e.g. every few minutes, if genuinely needed.
5. Never put `messageId`, `orderId`, correlation ID, exception text, or payload into labels.
6. Monitor **Prometheus itself**: scrape duration, response size, series count, sample ingestion, retention/storage.

In RabbitMQ, the Management plugin collects and aggregates statistics itself so it also incurs overhead, especially with very large entity counts. For large-scale production, external monitoring like Prometheus/Grafana is generally preferable to managing time series directly via the Management HTTP API.

### 10.2. Distinguishing Node-Local and Cluster-Wide

**The Management HTTP API** can query one RabbitMQ node and aggregate data **cluster-wide**. During a network partition or unresponsive node, some cluster-wide queries may be slow.

**The Prometheus endpoint** exports **node-local** metrics. Therefore:

- Scrape **every node** in the cluster, not just an arbitrary VIP that routes requests to any node.
- Keep `cluster`, `node`/`instance` labels consistent so you know which node is missing.
- When building cluster-total panels, understand which metrics are additive (per-node distinct event counters) and which need max/min or scoping to the owning node (queue replicas/leader).
- When a target disappears, a dashboard may show **lower totals** because a node is missing, not because real traffic dropped.

With the RabbitMQ Operator in Kubernetes, the Prometheus plugin may be enabled and a ServiceMonitor provided depending on the chart/operator used; still verify how many endpoints are discovered and that every node is actually scraped successfully.

### 10.3. Securing Endpoints and Sensitive Information

**The Management UI/API** exposes queue names, exchanges, vhosts, users, connection details, and potentially abilities to send/receive/read messages depending on permissions. **Prometheus metrics** can reveal topology, hosts, consumer counts, or queue names. Therefore:

- Only allow scraping from the monitoring network/namespace; restrict inbound access with firewalls/NetworkPolicy.
- Enable TLS/HTTPS and authentication where needed; never commit credentials to Git or embed them in URLs.
- Manage users under the principle of least privilege, especially when someone has the `monitoring` tag.
- Do not enable tracing/firehose/full message payload sampling in production just to "collect more" without evaluating data sensitivity and performance impact.
- Set retention for Prometheus/logs/traces according to operational needs and internal data governance policies.

## 11. Hands-On Lab: From Backlog to Root Cause

### 11.1. Environment

Prepare RabbitMQ with both `rabbitmq_management` and `rabbitmq_prometheus` enabled, Prometheus scraping the two jobs from Section 4, Grafana or the Prometheus query UI, and a Spring Boot application sending/receiving with `RabbitTemplate` and `@RabbitListener`.

Suggested topology:

```mermaid
flowchart LR
    P[RabbitTemplate] --> E[orders.events / direct]
    E -->|created| Q[orders.jobs]
    Q --> L[OrdersListener]
    Q -.reject or max retries exceeded.-> DLX[orders.dlx]
    DLX --> DLQ[orders.failed]
```

You can declare the topology with `DirectExchange`, `QueueBuilder.durable(...)`, and `BindingBuilder` beans; if you want actual dead-lettering, queue `orders.jobs` must have the corresponding DLX/dead-letter routing key configured. Not every exception automatically goes to a DLQ: in Spring AMQP, `defaultRequeueRejected`, exception types, retry interceptors, and queue type govern reject/requeue/delivery limits.

### 11.2. Test Scenarios

| Scenario | Action | Expected on Management/Prometheus | Meaning |
| --- | --- | --- | --- |
| A — Baseline | Publish 100 messages with 2 normal listeners running | Ready rises then drops; ACK rate rises; consumers=2 | Confirms the measurement pipeline works |
| B — Stop consumer | Intentionally stop the listener container, keep publishing 200 messages | Consumers drops; ready rises; unacked drops after in-flight deliveries finish/release | Unprocessed queue backlog, not a publisher failure |
| C — Slow consumer | Simulate 2 seconds of processing per message | Ready rises; unacked may hit prefetch/concurrency limit; ACK/s is low | Slow downstream/worker; raising prefetch may not help |
| D — Consumer exception | Throw an exception during processing with bounded retry/DLQ | Redeliveries may rise; DLQ depth rises after retries/reject depending on policy | Distinguish data errors from consumer failures |
| E — Wrong routing | Publish with a routing key that has no binding | Target queue does not grow; if mandatory returns are enabled, producer receives returns | Broker cannot route; queue metrics alone cannot pinpoint this |
| F — Reconnect | Restart the broker **in lab only** | `up` briefly 0; connection churn rises on recovery; listeners re-register | Verifies recovery and avoids false-positive alerts |
| G — DLQ backlog | Leave 5 messages in `orders.failed` without replaying | DLQ ready remains >0; can alert by SLA | Needs triage, do not purge to hide errors |
| H — Resource pressure | Observe disk/RAM and watermarks from metrics; **do not intentionally fill a production broker** | Headroom drops near alarm threshold | Practice safe reading/monitoring |

For test B, how stopping behaves and how quickly unacked clears depend on the container, `shutdownTimeout`, `forceStop`, and the broker; do not assume unacked always drops to 0 immediately. For test D, if a listener intentionally requeues infinitely, it can cause a retry storm; **only enable very briefly in a lab**, then switch to retry backoff/DLQ.

### 11.3. Concrete Observation Steps

1. Open the Management UI, select `orders.jobs`, and record `messages_ready`, `messages_unacknowledged`, and `consumers` at the same timestamp.
2. Access `/api/queues/%2F/orders.jobs` to cross-check those exact JSON fields.
3. Query `rabbitmq_detailed_queue_messages_ready{queue="orders.jobs",vhost="/"}` in Prometheus. Check the `instance` label to see which node was scraped; avoid accidentally summing duplicate replicas.
4. View `rate(rabbitmq_detailed_queue_messages_acked_total[5m])` and `rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])` on the same timeline.
5. Also inspect the application's `/actuator/prometheus` (if Micrometer is enabled), listener logs, DB latency, and publish confirms/returns.
6. Record diagnoses in the table below; adjust concurrency, prefetch, retry, or bindings **only after identifying the root cause**.

| Test run | Ready | Unacked | Consumers | ACK/s | Redelivery/s | Conclusion and action |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | Measure | Measure | Measure | Measure | Measure | Is the pipeline normal? |
| B | Measure | Measure | Measure | Measure | Measure | Why are consumers absent? |
| C | Measure | Measure | Measure | Measure | Measure | Caused by threads/prefetch or DB/API? |
| D | Measure | Measure | Measure | Measure | Measure | Poison message and DLQ behavior? |
| E | Measure | Measure | Measure | Measure | Measure | Routing key/binding/mandatory return? |
| F | Measure | Measure | Measure | Measure | Measure | Are recovery and scraping stable? |

When `ready` continues to grow while ACK/s remains low and enough consumers are present, **do not automatically scale consumers up 10x** if the database connection pool or downstream HTTP service is already saturated: that can widen the outage. Check non-broker system metrics before changing load.

### 11.4. Self-Check Questions

1. Which two ports do the RabbitMQ Management UI and the Prometheus plugin listen on? Which port is for AMQP publish/consume?
2. Is `messages_ready=0` enough to prove no messages remain to be processed? Why?
3. With consumer count = 4 and prefetch = 250, is `unacked` around 1.000 necessarily an error?
4. Why does `/metrics` not provide per-queue metrics by default like `/metrics/detailed`?
5. In a three-node cluster, why must Prometheus scrape all three nodes instead of just one arbitrary VIP?
6. Should `rabbitmq_detailed_queue_messages_redelivered_total` use `rate` or `delta`? Why?
7. Does `up=1` confirm that `RabbitTemplate` sends succeeded and consumers committed to the DB?
8. If publish rate increases while queue ready remains unchanged, what possibilities exist besides "consumers are keeping up well"?
9. Why does alerting immediately on `ready>0` usually cause noise?
10. How can a RabbitMQ memory/disk alarm affect producers, and which OS metrics should also be checked?

## 12. Production Monitoring Deployment Checklist

| Item | What to verify |
| --- | --- |
| Plugins | `rabbitmq_management` for UI/API, `rabbitmq_prometheus` for scraping |
| Ports and security | 15672/15692 protected, proper TLS/auth/firewall, not publicly exposed |
| Targets | Prometheus scrapes **each node**, accurate cluster/node/instance labels |
| Cardinality | Aggregated by default; `/metrics/detailed` selects exact families/queues/vhosts |
| Queue SLO | Track ready, unacked, consumers, ACK throughput, redeliveries, and DLQ |
| Broker health | RAM/disk vs watermarks, file descriptors, sockets, connection churn |
| Infrastructure | CPU, iowait, filesystem, network; not only RabbitMQ VM metrics |
| Application | Publisher confirms/returns, listener duration/errors, DB/HTTP latency, event age |
| Alerting | Rules have `for`, severity, owner, dashboard/runbook, and SLO-based thresholds |
| Recovery | Dashboards distinguish broker crash, scrape failure, and application disconnect |
| High availability | No dependency on a single Management node or a single load-balanced target |
| Operational safety | Do not purge/requeue production data without a defined handling procedure |
| Verification | Tested consumer stop, poison message, bad routing, and broker restart in lab |

## 13. Official References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): three metric layers, Management HTTP API, node/queue/cluster, infrastructure monitoring, and health checks.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI, API, port 15672, access, user tags, statistics overhead.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/overview`, `/api/nodes`, `/api/queues/{vhost}/{name}`, and JSON semantics.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): plugin, port 15692, `/metrics`, `/metrics/detailed`, metric family list, dashboards.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarms and impact on publishers.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): authentication, authorization, and admin/monitoring users.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): observation for `RabbitTemplate` and listener containers.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): listener/template settings and Spring Boot integration by version.
- [Prometheus — Scrape Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `metrics_path`, `params`, target labels, and scrape intervals.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `delta`, `absent`, and semantics for counters/gauges.

**Takeaway:** **Management UI/API** helps investigate RabbitMQ on the spot; **Prometheus + Grafana** enables long-term observability and alerting. Understand **ready, unacked, consumers, ACK/redelivery rates**, and node resources; choose filtered `/metrics/detailed` to avoid excessive series. Finally, connect broker metrics with **`RabbitTemplate`, `@RabbitListener`, and business transactions** — only then can you explain the end-to-end reliability of asynchronous processing.
