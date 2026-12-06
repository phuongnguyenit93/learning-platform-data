# Prometheus Plugin, Metric Collection, and Grafana Dashboards

## Learning Objectives

When RabbitMQ receives messages via an exchange, routes them by binding/routing key to a queue, and consumers process and ACK them, the system needs **continuous** observability—not just checking whether the broker process is up. If the Ready backlog grows while Unacked is 0, consumers may not be started; if Unacked sits near `prefetch × consumers`, handlers may be slow; and if counts drop due to TTL/DLX/overflow, an empty queue does not guarantee successful processing.

This lesson belongs to the **Observability** chapter of the RabbitMQ module and focuses on building the **RabbitMQ Prometheus Plugin → Prometheus → Grafana → Alerting** pipeline alongside Java/Spring AMQP applications and cluster operations. By the end, you will be able to:

1. Enable `rabbitmq_prometheus`, verify its listener port, and inspect metrics endpoints.
2. Distinguish `/metrics` (aggregated), `/metrics/per-object`, and `/metrics/detailed?family=...`.
3. Configure Prometheus scraping across **every RabbitMQ node**, selecting metric families, intervals, and labels.
4. Read Ready, Unacked, Total, consumer count, publisher metrics, ACK/redelivery rates, and node health.
5. Import official Grafana dashboards and build PromQL panels plus vhost/queue template variables.
6. Design alerts around backlogs, availability, consumer health, and SLOs rather than static count thresholds alone.
7. Add application metrics via Spring Boot Actuator/Micrometer to confirm whether **business processing** actually succeeded.
8. Practice load tests, stopping consumers, simulating telemetry outages, and troubleshooting.
9. Manage cardinality, endpoint security, retention, and production workflows.

> **Scope:** RabbitMQ AMQP 0-9-1, classic/quorum queues, Prometheus, and Grafana, using RabbitMQ 4.x conventions. Metric/family names can vary across versions; verify against your live broker endpoint before deploying PromQL. RabbitMQ Streams expose separate offset/retention metrics—do not substitute queue depth for stream consumer lag.

## 1. End-to-End RabbitMQ Observability Pipeline

```mermaid
flowchart LR
    P["Publisher<br/>Java/Spring"] -->|"basic.publish"| E{{"Exchange"}}
    E --> Q[("orders.billing.q")]
    Q --> C["Consumer<br/>ACK/NACK"]
    B["rabbitmq_prometheus<br/>on each broker node"] -->|"/metrics"| M[("Prometheus TSDB")]
    B -->|"/metrics/detailed"| M
    A["Spring Boot Actuator<br/>Micrometer"] -->|"/actuator/prometheus"| M
    M --> G["Grafana dashboard"]
    M --> R["Alert rules / Alertmanager"]
    R --> O["On-call / runbook"]
    Q -. "queue gauges" .-> B
    C -. "handler latency" .-> A
```

| Source | What to Measure | What It Cannot Prove Alone |
| --- | --- | --- |
| RabbitMQ Broker | Ready/Unacked/Total, deliver/ack/redeliver, queue consumers, publish/returns, disk/RAM, Raft metrics | Whether the database committed or downstream API calls succeeded |
| Java/Spring Boot App | Handler latency, success/failure, inbox duplicates, outbox backlog, dependency latency | Whether all cluster nodes still hold quorum or messages routed cleanly if app has not received them |
| Infrastructure | CPU, disk volumes, packet loss, container restarts, saturation | Whether consumers ACKed or business events took effect |

**Guiding rule:** use RabbitMQ metrics for **broker state**, application metrics for **business outcomes**, and logs/traces to investigate individual event IDs. Never attach `eventId`/`messageId` to Prometheus labels.

## 2. Enabling the RabbitMQ Prometheus Plugin

`rabbitmq_prometheus` is a built-in exporter emitting HTTP text exposition format. You do not need to write a custom Java service polling the Management API when the exporter already exposes the needed metrics.

| Default Port | Function | Consumer |
| --- | --- | --- |
| `5672` / `5671` | AMQP / AMQPS (TLS) | Publishers, consumers |
| `15672` | Management UI and HTTP API | Administrators/operators |
| `15692` | Prometheus HTTP metrics | Prometheus scraper inside monitoring network |
| `15691` | Prometheus HTTPS metrics (if configured) | TLS scraper |

On **each broker node**:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-plugins list -e
rabbitmq-diagnostics -s listeners

# Query only in authorized environments.
curl --fail --silent --show-error \
  http://127.0.0.1:15692/metrics | head -n 20
```

In containers, use `docker exec` (or the appropriate Kubernetes mechanism) to run CLI commands **inside each node**. Enabling the plugin on node A does not enable it on B/C. Check `rabbitmq-diagnostics -s listeners` to confirm the live port.

Example `rabbitmq.conf`:

```ini
prometheus.tcp.port = 15692
prometheus.return_per_object_metrics = false
collect_statistics_interval = 10000
```

`prometheus.return_per_object_metrics = false` keeps the default endpoint aggregated to limit overhead. `collect_statistics_interval` is in **milliseconds** (10 seconds here). Never bind `prometheus.tcp.ip = 0.0.0.0` to a public network without strict firewall/network policies.

**Do not confuse:** `http://broker:15672/api/overview` belongs to the Management API, whereas `http://broker:15692/metrics` belongs to the Prometheus plugin. Neither replaces publisher confirms or consumer ACKs.

## 3. Choosing an Endpoint: Aggregated or Per-Queue Detailed?

| Endpoint | Returns | When to Use |
| --- | --- | --- |
| `GET /metrics` | **Aggregated metrics** by default; no per-queue series | Cluster/node overview, frequent scraping |
| `GET /metrics/per-object` | **All** per-object metrics; can be very expensive | Labs or tightly scoped, benchmarked investigations |
| `GET /metrics/detailed` | Only requested `family` and filters | Queue/exchange panels and app-specific alerts |
| `GET /metrics/memory-breakdown` | Detailed memory allocation; CPU-intensive | RAM debugging, scraped less frequently |

### 3.1. Aggregated Endpoint

```bash
curl http://rabbit1:15692/metrics
```

Notice `/metrics` by default **does not emit metrics broken down by individual queue name**. Setting `prometheus.return_per_object_metrics=true` on brokers with thousands of queues/connections can generate hundreds of thousands of series, straining both the broker and Prometheus. **Prefer keeping it `false`.**

### 3.2. Family-Filtered Endpoint

```bash
# Ready, Unacked, Total, and consumer count per queue.
curl 'http://rabbit1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

# Add ACK and redelivery counters.
curl 'http://rabbit1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics'
```

Key behavior: `/metrics/detailed` **returns zero metrics by default** unless `family` parameters are specified. Metrics from this endpoint start with `rabbitmq_detailed_`, whereas aggregated `/metrics` uses `rabbitmq_`.

Filter right at the exporter:

```bash
curl --get \
  --data-urlencode 'family=queue_coarse_metrics' \
  --data-urlencode 'family=queue_consumer_count' \
  --data-urlencode 'vhost=/orders' \
  --data-urlencode 'queue=^orders\.' \
  'http://rabbit1:15692/metrics/detailed'
```

`vhost` can appear multiple times; `queue` takes **one regex**; `family` can repeat. Filtering at the exporter avoids the serialization and TSDB storage cost of scraping everything and filtering later in Grafana/PromQL.

### 3.3. Families Worth Knowing

| Family | Data | Cost / Notes |
| --- | --- | --- |
| `queue_coarse_metrics` | Ready, Unacked, Total | Lightweight, suitable for regular scraping |
| `queue_consumer_count` | Registered consumers per queue | Cheaper than full `queue_metrics` |
| `queue_delivery_metrics` | Deliver/get, ACK, redelivery counters | Useful for backlog triage |
| `exchange_metrics` | Publish rate, confirms, unroutable returns | Routing debugging |
| `node_coarse_metrics` | RAM, free disk, descriptors, sockets | Node health |
| `node_metrics` | Resource limits, uptime, deeper node stats | Detailed node monitoring |
| `queue_metrics` | Consumer capacity, message bytes, queue memory | More expensive than coarse |
| `ra_metrics` | Raft/quorum/streams | When running quorum queues/clusters |
| `connection_churn_metrics` | Connections/channels opened/closed | Reconnect storms |

To retrieve `consumer_capacity`, `queue_metrics` must be requested; `queue_consumer_count` covers consumer count only. Do not copy every family into production scrape configs if your dashboards do not use them.

## 4. Starting a Lab Broker

Run these commands only on a test machine with Docker; **never touch production brokers**:

```bash
docker run -d --name rabbitmq-obs-lab \
  -e RABBITMQ_DEFAULT_USER=lab_admin \
  -e RABBITMQ_DEFAULT_PASS=change_this_in_lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -p 127.0.0.1:15692:15692 \
  rabbitmq:4.4-management

# Wait for node startup before enabling the plugin:
docker exec rabbitmq-obs-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

curl --fail http://127.0.0.1:15692/metrics
curl 'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'
```

While the RabbitMQ container is still starting up, `docker exec`/`curl` may fail transiently; wait for readiness and retry. If that image tag is disallowed by your registry policy, substitute an approved tag. `RABBITMQ_DEFAULT_PASS` above is a **lab-only** password—never use it in production.

**Networking:** `127.0.0.1` is loopback on the Docker host. If Prometheus runs in **another container**, `localhost:15692` inside the Prometheus container will not reach RabbitMQ; place them on the same Docker network using DNS aliases/container names or an appropriate host gateway.

To generate test traffic, publish from Java/Spring AMQP to a lab queue with an `autoAck=false` consumer that pauses ACKs:

1. No consumers → Ready climbs.
2. Consumer receives deliveries without ACKing → Ready falls, Unacked climbs, Total stays flat.
3. Consumer ACKs → Unacked and Total fall, ACK counter increments.
4. Consumer disconnects while holding unacked deliveries → broker requeues, then redelivery increments.

Do not expect gauges to update instantaneously because metrics are collected periodically. When finished with the lab:

```bash
# Delete only the dedicated container created for this lesson.
docker rm -f rabbitmq-obs-lab
```

## 5. Scraping Every RabbitMQ Node in Prometheus

A RabbitMQ cluster does not act as a single unified exporter: **each node exports its own metrics**. For a cluster of A/B/C, Prometheus needs **individual targets** for each node. Pointing one target at a load balancer that randomly hits one node skips metrics on others and produces confusing series.

### 5.1. Sample Prometheus YAML Configuration

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: rabbitmq-nodes
    metrics_path: /metrics
    static_configs:
      - targets:
          - rabbit1:15692
          - rabbit2:15692
          - rabbit3:15692
        labels:
          environment: lab

  - job_name: rabbitmq-queues
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_consumer_count
        - queue_delivery_metrics
        - exchange_metrics
        - node_coarse_metrics
      vhost: ["/orders"]
    static_configs:
      - targets:
          - rabbit1:15692
          - rabbit2:15692
          - rabbit3:15692
        labels:
          environment: lab
```

`rabbit1`/`rabbit2`/`rabbit3` are **example DNS names**. On Kubernetes, use PodMonitor/ServiceMonitor or service discovery targeting every pod/node rather than a randomly load-balanced Service. Prometheus automatically adds `job` and `instance`; add `cluster` and `environment` from inventory.

**Sampling intervals:** RabbitMQ's default `collect_statistics_interval` is often 5 seconds; documentation recommends scraping Prometheus **at least every 15 seconds** in production with a RabbitMQ stats interval around **10 seconds**. Use `rate()` windows wide enough to capture multiple samples (e.g., 5 minutes for 15s scrapes). Scraping every 1 second will not capture individual events and adds unnecessary overhead.

Verify Prometheus **Status → Targets**: all targets across both jobs should show `UP`. When a target goes `DOWN`, check DNS/network/firewall, plugin listener, TLS/auth, exporter CPU, and scrape timeout. Monitor scrape duration and sample counts, not just HTTP 200.

### 5.2. Securing the Metrics Endpoint

RabbitMQ supports HTTP authentication and TLS:

```ini
# Enable HTTP auth if your monitoring stack uses it.
prometheus.authentication.enabled = true

# Example HTTPS listener; certificate paths are illustrative.
prometheus.ssl.port = 15691
prometheus.ssl.cacertfile = /etc/rabbitmq/certs/ca.pem
prometheus.ssl.certfile = /etc/rabbitmq/certs/server.pem
prometheus.ssl.keyfile = /etc/rabbitmq/certs/server-key.pem

# Optionally disable plaintext HTTP per security policy:
# prometheus.tcp.listener = none
```

When enabling TLS, Prometheus requires `scheme: https` and valid `tls_config` CA/hostname verification; when enabling auth, configure `basic_auth` or supported secrets. Never commit plaintext passwords in Git/Grafana dashboards or disable certificate verification to "fix" scrapes. Restrict ports 15692/15691 to trusted observability networks, and apply retention/access controls because metrics expose queue/vhost/node names.

**Key rule:** securing metrics is separate from AMQP TLS on 5671 and Management UI auth on 15672; enabling TLS on one listener does not automatically protect the others.

## 6. Metric Names and Semantics: Picking the Right Gauge or Counter

Prometheus records samples as **metric name + label set + timestamp + value**. RabbitMQ exports gauges for current counts and counters for cumulative events. Mixing them up corrupts charts and alerts.

### 6.1. Ready, Unacked, Total

When scraping `/metrics/detailed` with `queue_coarse_metrics`:

| Official Metric Name | Type | Meaning |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Messages ready for consumer delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Deliveries dispatched awaiting ACK |
| `rabbitmq_detailed_queue_messages` | Gauge | **Total = Ready + Unacked** |

These metrics carry labels such as `vhost` and `queue` for per-queue filtering. Do not confuse Prometheus `rabbitmq_detailed_queue_messages_unacked` with Management API/CLI `messages_unacknowledged`.

\[
\text{Total}=\text{Ready}+\text{Unacknowledged}
\]

Example Ready=800, Unacked=200, Total=1,000: only 800 messages remain undelivered, while 200 deliveries are in flight from the broker's perspective. Unacked **does not prove** 200 transactions are running on CPU or committed in the DB.

### 6.2. ACK and Redelivery Rates

When also scraping `queue_delivery_metrics`:

| Metric Name | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_acked_total` | Total deliveries ACKed by consumers |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Total deliveries redelivered |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Deliveries requiring manual acknowledgement |
| `rabbitmq_detailed_queue_messages_delivered_total` | Consumer auto-ack deliveries |
| `rabbitmq_detailed_queue_get_ack_total` | `basic.get` calls with manual ACK |
| `rabbitmq_detailed_queue_get_empty_total` | `basic.get` calls returning empty |

The `_total` suffix indicates a counter, though you should always verify `# TYPE ... counter` directly in the exporter output. Counters reset on node restarts; use `rate()`/`increase()` instead of manually subtracting points without reset handling.

**A consumer ACKing two duplicate deliveries caused by redelivery** increments the ACK counter by 2 while idempotency ensures the business side effect happens once. Thus ACK rate is **not** unique-event processing rate.

### 6.3. Resource, Exchange, and Raft Metrics

| Family | Example Metric | Question |
| --- | --- | --- |
| `queue_consumer_count` | `rabbitmq_detailed_queue_consumers` | Does the queue still have consumers? |
| `queue_metrics` | `rabbitmq_detailed_queue_consumer_capacity` | How often can the broker deliver immediately to consumers? |
| `queue_metrics` | `rabbitmq_detailed_queue_messages_bytes` | How many body bytes are held? |
| `node_coarse_metrics` | `rabbitmq_detailed_process_resident_memory_bytes` | How much RAM is the node using? |
| `node_coarse_metrics` | `rabbitmq_detailed_disk_space_available_bytes` | How much free disk remains? |
| `node_coarse_metrics` | `rabbitmq_detailed_process_open_fds` | Are open file descriptors climbing? |
| `exchange_metrics` | `rabbitmq_detailed_exchange_messages_published_total` | How many publishes entered the exchange? |
| `exchange_metrics` | `rabbitmq_detailed_exchange_messages_confirmed_total` | How many publishes did the exchange confirm? |
| `exchange_metrics` | `rabbitmq_detailed_exchange_messages_unroutable_returned_total` | Are mandatory publishes unroutable? |
| `ra_metrics` | `rabbitmq_detailed_raft_*` metrics | How are Raft log/term/commits/elections behaving? |

`consumer_capacity` (formerly consumer utilisation) must be read alongside traffic. 100% capacity on a nearly empty queue does not prove workers are fast or meeting business SLOs.

`node_coarse_metrics` are **node-specific**; never call `sum` on memory usage across a cluster when alerting on **one node** nearing its limit. For quorum queues, monitor disk/replication/leader alongside Ready backlogs.

## 7. Basic PromQL for Queue-Level Dashboards

Assuming job `rabbitmq-queues`, vhost `/orders`, and queue `orders.billing.q`, the PromQL expressions below can be pasted into Prometheus Explore or Grafana panels **once those series are actively scraped**.

### 7.1. Ready

```promql
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.q"
}
```

### 7.2. Unacknowledged

```promql
rabbitmq_detailed_queue_messages_unacked{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.q"
}
```

### 7.3. Total

```promql
rabbitmq_detailed_queue_messages{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.q"
}
```

In Grafana, place all three queries into one **Queue depth** time-series panel. `Total` already equals Ready + Unacked—**do not sum Total on top again**.

### 7.4. Active Consumers

```promql
rabbitmq_detailed_queue_consumers{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.q"
}
```

Consumer count differs from **actively executing** consumers; listeners may be idle, waiting on DBs, holding prefetched messages, or standby replicas under SAC. Never treat consumer count alone as an SLO.

### 7.5. ACK and Redelivery Rates

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }[5m]
)
```

```promql
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }[5m]
)
```

`rate` returns operations per **second**. When redelivery rises, inspect disconnects, NACK requeues, poison loops, leader changes, and prefetch. Do not assume the producer sent duplicates.

### 7.6. Is the Backlog Growing or Shrinking?

```promql
delta(
  rabbitmq_detailed_queue_messages_ready{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }[10m]
)
```

`delta` shows the **net change of a gauge** over 10 minutes, not total publishes. If Ready grows by 1,500 in 300 seconds, net growth averages ~5 messages/s—while actual publish rate can be much higher because consumers are still processing some traffic.

Never apply `rate()` directly to Ready/Unacked/Total as if they were monotonic counters. To estimate backlog drain time, measure **real ACK throughput** and **queue ingress** at the same scope and approximate:

\[
\text{Drain time}\approx\frac{\text{Ready}}
{\text{Processing capacity}-\text{Incoming rate}}
\]

Valid only while processing capacity exceeds incoming rate and rates are steady; also factor in retries, DLQs, TTLs, message sizes, and app latency.

### 7.7. Exchange Publishes and Returns

```promql
rate(
  rabbitmq_detailed_exchange_messages_published_total{
    job="rabbitmq-queues",
    vhost="/orders",
    exchange="orders.events"
  }[5m]
)
```

```promql
increase(
  rabbitmq_detailed_exchange_messages_unroutable_returned_total{
    job="rabbitmq-queues",
    vhost="/orders",
    exchange="orders.events"
  }[10m]
)
```

One publish can route to **multiple queues**; never mechanically subtract one queue's ACKs from exchange publishes to infer backlog. With `mandatory=true`, an unroutable publish can trigger **`basic.return`** and still receive a publisher confirm ACK. Track returns and confirms independently.

### 7.8. Scrape UP vs. Queue Healthy

```promql
up{job="rabbitmq-nodes"}
```

`up=1` proves Prometheus just scraped metrics successfully—it does not prove the broker can accept publishes to a quorum queue or that consumers finished business work. A target can also **vanish from service discovery** instead of leaving an `up=0` series; add inventory/expected-node checks.

## 8. Cluster Caveats: Scrape Every Node Without Double-Counting

The RabbitMQ Prometheus plugin exports node-specific metrics. Queue leaders can move across nodes during failovers, so the same queue may appear under different `instance`/`node` labels over time. When processing data:

1. Scrape each RabbitMQ node individually rather than through a randomizing load balancer.
2. Preserve `environment`, `cluster`, and `node`/`instance` labels; verify exact label names emitted by your exporter.
3. Never blindly `sum by(queue)` every metric: if multiple nodes/replicas emit series for the **same logical queue**, summing double-counts.
4. Before creating aggregate recording rules, reconcile against `rabbitmqctl list_queues` or Management UI both in steady state **and during leader failovers**.
5. Maintain separate alerts for missing targets or missing queue series; a vanished series does not mean the gauge is 0.
6. Preserve history across node restarts; account for counter resets, relabeling, and Prometheus staleness.

```promql
# Number of RabbitMQ nodes successfully scraped in the lab cluster.
count(up{job="rabbitmq-nodes"} == 1)
```

In an expected 3-node cluster, the result must be 3. If only 2 targets exist in Prometheus, one target may have vanished from service discovery without ever reading DOWN. Maintain the list of **expected nodes** in inventory or config management rather than inferring it solely from remaining targets.

## 9. Grafana: Using Official Dashboards and Building Service Dashboards

RabbitMQ maintains official dashboards for **RabbitMQ-Overview**, Erlang memory/runtime, inter-node links, and **RabbitMQ-Raft**. They provide helpful panels and conventions, though default thresholds know nothing about your application's SLAs.

### 9.1. Importing RabbitMQ-Overview

1. Visit the official list: <https://grafana.com/orgs/rabbitmq/dashboards>.
2. Pick **RabbitMQ-Overview**, check version requirements, and copy the Dashboard ID or JSON.
3. In Grafana, open **Dashboards → New → Import** (menu wording varies by version).
4. Paste the Dashboard ID or upload JSON and choose your Prometheus data source.
5. Select cluster/instance and verify panels populate; if `No data` appears, check metric prefixes, jobs, labels, and target health.
6. Also import **RabbitMQ-Raft** when monitoring quorum queues, Streams, or Raft internals.
7. Customize thresholds, units, panel links, and SLOs; green defaults **do not** mean every event was processed.

Official docs and JSON links: <https://www.rabbitmq.com/docs/prometheus>.

### 9.2. Configuring the Prometheus Data Source

In the Grafana web UI: **Connections → Data sources → Add data source → Prometheus**, set URL `http://prometheus:9090` if Grafana and Prometheus share a Docker network, then click **Save & test**.

Example provisioning YAML for a standalone Grafana instance:

```yaml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
```

`localhost:9090` inside a Grafana container refers to **Grafana's own** loopback, not the Prometheus container. In TLS/authenticated environments, add matching configuration and protect credentials.

### 9.3. Business-Queue RabbitMQ Dashboard

| Row | Panel | Query or Source |
| --- | --- | --- |
| **Health** | Stat: Scrape UP per node | `up` |
| | Stat: Consumer count | `rabbitmq_detailed_queue_consumers` |
| | Stat: Ready / Unacked / Total | Three coarse queue gauges |
| **Flow** | Time series: Queue depth | Ready, Unacked, Total on the same timeline |
| | Time series: ACK/s, Redelivery/s | `rate` on queue delivery counters |
| | Time series: Publish/Returns | `exchange_metrics` |
| **Resources** | Time series: RAM, free disk | `node_coarse_metrics` |
| | Time series: Raft state | `ra_metrics` if needed |
| **Business** | p95/p99 handler latency | Spring Boot/Micrometer |
| | Oldest pending event age | Application outbox metric |
| | DLQ backlog / failure rate | DLQ + app metrics |

Set units cleanly: counts = `short`, rates = `ops/s` or messages/s, memory/disk = `bytes`, latency = `seconds`. Time-series graphs reveal backlog slopes far better than single stat numbers.

### 9.4. Filtering Variables for Vhost and Queue

Example Grafana Prometheus template variables:

```text
Variable: vhost
Type: Query (Prometheus)
Query: label_values(rabbitmq_detailed_queue_messages_ready, vhost)

Variable: queue
Type: Query (Prometheus)
Query: label_values(
  rabbitmq_detailed_queue_messages_ready{vhost="$vhost"}, queue)
```

Panel query:

```promql
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-queues",
  vhost=~"$vhost",
  queue=~"$queue"
}
```

Grafana multi-value variables typically require `=~`; if values contain dots or regex metacharacters, ensure Grafana escapes them properly. For single-queue dashboards, prefer exact `=` matching to avoid unintended wildcard matches.

### 9.5. Dashboards Must Support On-Call Decisions

A dashboard packed with 20 technical charts is not enough. Organize by:

- **Overview**: node status, disk/memory, publish/ack rates, total backlog by service.
- **Queue drill-down**: Ready/Unacked/Total, consumers, delivery/ACK/redelivery, TTL/DLX, queue type, and leader.
- **Application**: consumer handler latency, retry outcomes, failed event types, business completions.
- **Alert context**: thresholds/frequencies, dashboard links, log queries, runbooks, owners, vhost/queue scope.

**Never display raw message bodies or sensitive data on Grafana dashboards.** Correlate with logs/traces by `eventId` when investigating, without promoting that ID into a Prometheus label where cardinality grows per message.

## 10. Prometheus Alerting: Prioritize Behavior and SLOs

Applying `Ready > 1000` across every queue is an anti-pattern: high-throughput Analytics queues fluctuate normally, while Billing delayed by 50 messages for 10 minutes already breaches SLA. Alerts need **sustained duration** (`for`), combined signals, and clear severity tiers.

### 10.1. Illustrative Alert Rules YAML

Rules below assume a **critical queue** and scrape job from Section 5. Replace thresholds with measured service baselines/SLOs.

```yaml
groups:
  - name: rabbitmq-orders-alerts
    interval: 30s
    rules:
      - alert: RabbitMQNodeMetricsUnavailable
        expr: up{job="rabbitmq-nodes"} == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Cannot scrape RabbitMQ node"
          description: "Inspect exporter, network, TLS, and node health"

      - alert: RabbitMQBillingReadyBacklog
        expr: |
          rabbitmq_detailed_queue_messages_ready{
            job="rabbitmq-queues",vhost="/orders",
            queue="orders.billing.q"
          } > 1000
        for: 10m
        labels:
          severity: warning
          team: billing
        annotations:
          summary: "Billing queue Ready backlog sustained high"
          description: "Check consumer count, ACK/s, DB latency, and DLQ"

      - alert: RabbitMQBillingUnackedHigh
        expr: |
          rabbitmq_detailed_queue_messages_unacked{
            job="rabbitmq-queues",vhost="/orders",
            queue="orders.billing.q"
          } > 80
        for: 5m
        labels:
          severity: warning
          team: billing
        annotations:
          summary: "Billing has many unACKed deliveries"
          description: "Cross-check prefetch, consumers, and DB processing"

      - alert: RabbitMQBillingConsumersMissing
        expr: |
          (
            rabbitmq_detailed_queue_messages_ready{
              job="rabbitmq-queues",vhost="/orders",
              queue="orders.billing.q"
            } > 0
          )
          and on(job,instance,vhost,queue)
          (
            rabbitmq_detailed_queue_consumers{
              job="rabbitmq-queues",vhost="/orders",
              queue="orders.billing.q"
            } == 0
          )
        for: 3m
        labels:
          severity: critical
          team: billing
        annotations:
          summary: "Billing has backlog but zero consumers"
```

**Note:** the rules above are a **snippet for a Prometheus rule file**, not a complete `prometheus.yml`. In production, reference it via `rule_files` and validate syntax/logic with Prometheus tooling. `on(job,instance,vhost,queue)` assumes both series share those exact labels on the same node in this job; adjust vector matching if your scraping or aggregation differs.

### 10.2. Alerts for DLQ or Redeliveries

```promql
# Unprocessed messages sitting in DLQ; choose threshold per SLO.
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.dead.q"
} > 0
```

```promql
# At least 100 redeliveries within 10 minutes.
increase(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }[10m]
) > 100
```

A DLQ used intentionally in a business workflow may retain items for hours; base thresholds on triage procedures rather than paging critically on every `>0`. Redelivery spikes can also happen during rolling restarts—correlate with deployments and consumer health.

### 10.3. Missing Queue Series Does Not Mean Zero

If `rabbitmq_detailed_queue_messages_ready` **disappears**, a `> 1000` rule stops firing because the expression yields an empty vector. For mandatory queues, add a **scoped absence rule** paired with inventory:

```promql
absent(
  rabbitmq_detailed_queue_messages_ready{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }
)
```

Do not treat `absent(...)` as proof the queue was deleted: the exporter might be down, vhost filter misconfigured, queue leader moved, scrape failed, or metrics absent on the queried node. Route the alert to inspect topology, expected queue inventory, and targets.

### 10.4. Business Event Age Matters More Than Absolute Depth

RabbitMQ can expose `rabbitmq_detailed_queue_head_message_timestamp` in `queue_metrics`, though semantics and availability vary by queue type/version and it is not a universal "oldest unprocessed business event" gauge across all workloads.

For critical flows, include `eventId` and `occurredAt` in the schema, persist source timestamps in **outbox/inbox**, and export application gauges:

```text
app_outbox_oldest_pending_age_seconds{service="orders"} 182
app_inbox_oldest_unprocessed_age_seconds{service="billing"} 150
```

These metric names are **illustrative design examples**, not built-in RabbitMQ metrics. Alerting when oldest age breaches business SLOs catches stuck-message bugs even when Ready is near 0.

## 11. Spring Boot Actuator/Micrometer: Measuring Consumer Processing Outcomes

The RabbitMQ broker has no idea whether an `OrderCreated` message actually created an invoice in the database. Receiving an ACK tells RabbitMQ only that **the consumer acknowledged the delivery**. A listener might:

- ACK after a successful transaction (correct).
- Catch an exception and return normally, causing the container to ACK even though business commit failed (bug).
- Commit and then lose the ACK due to a connection drop, causing redelivery handled idempotently.
- NACK into a DLX; source queue Total drops while DLQ grows.

Dashboards must therefore pair **broker metrics** with **application metrics**.

### 11.1. Maven Dependencies

Example using official Spring Boot dependency management:

```xml
<!-- Spring Boot 3.x / 4.0–4.1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>

<!-- Spring Boot 4.2+: replace the starter above with
     spring-boot-starter-rabbitmq for AMQP 0-9-1. -->

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Pick the **single** RabbitMQ starter matching your Boot version rather than pasting both active dependencies together. Let the Spring Boot BOM manage compatible Spring AMQP and Micrometer versions.

### 11.2. Application Metrics Configuration

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        billing.rabbitmq.processing: true
```

**Explanation:** Spring AMQP `acknowledge-mode: auto` means **container-managed ACK after successful handler execution**, not broker `autoAck=true`. Enabling histograms on the timer generates `_bucket` series so Prometheus can calculate p95/p99; without histograms, bucket series do not exist and `histogram_quantile` returns nothing.

`/actuator/prometheus` is the **application's metrics endpoint**, distinct from RabbitMQ's `:15692/metrics`. Restrict access by permissions and network policy—never expose Actuator endpoints openly on the Internet.

### 11.3. Java Code Recording Processing Duration

```java
package com.example.billing;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ObservedBillingListener {
    private final BillingService service;
    private final MeterRegistry registry;

    public ObservedBillingListener(
            BillingService service, MeterRegistry registry) {
        this.service = service;
        this.registry = registry;
    }

    @RabbitListener(queues = "orders.billing.q")
    public void onOrderEvent(String jsonPayload) {
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            // processOnce() must commit its transaction and execute
            // idempotently by eventId before returning.
            service.processOnce(jsonPayload);
            registry.counter(
                    "billing.rabbitmq.processed",
                    "result", "success").increment();
        }
        catch (RuntimeException failure) {
            result = "failure";
            registry.counter(
                    "billing.rabbitmq.processed",
                    "result", "failure").increment();
            // Never swallow exceptions: let the listener container
            // perform retry/reject per configured policy.
            throw failure;
        }
        finally {
            sample.stop(registry.timer(
                    "billing.rabbitmq.processing",
                    "result", result));
        }
    }
}
```

`BillingService` is an application-implemented business bean, e.g.:

```java
package com.example.billing;

public interface BillingService {
    // Transaction + unique eventId/inbox to prevent duplicate processing.
    void processOnce(String jsonPayload);
}
```

**Important notes:**

1. `success` is recorded only after `service.processOnce` returns cleanly; if another design commits the transaction after the method returns, move the metric recording point.
2. When the listener throws and the container retries internally, one event can increment `failure` multiple times. Counters reflect **attempts**, not automatically unique business events.
3. `result` has only two values (`success`/`failure`), keeping cardinality low. **Never put `eventId`, `orderId`, `messageId`, or exception messages** into labels.
4. Message converter failures before invoking the listener method **will not be counted** here; monitor container error handlers/observations or instrument appropriately.
5. Spring AMQP has built-in Micrometer/Observation support depending on version and settings; avoid running duplicate overlapping instrumentation that dashboards misread as two separate events.
6. `success` counts do not prove broker ACK reached RabbitMQ: if the connection drops right after commit, the broker can redeliver. Pair with idempotency and `redelivery` tracking.

### 11.4. PromQL for p95/p99

If `/actuator/prometheus` emits histogram buckets with matching names:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      billing_rabbitmq_processing_seconds_bucket{
        result="success"
      }[5m]
    )
  )
)
```

Verify exact bucket names and labels directly on `/actuator/prometheus`. Histogram quantiles are **bucketed approximations**; to calculate p99 per service/queue, keep stable labels inside `sum by(le,service,queue)`. Never merge histograms across workflows with different SLAs just to produce a nicer aggregate.

### 11.5. Scraping the App and Broker Are Separate Jobs

```yaml
scrape_configs:
  - job_name: spring-billing
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - billing1:8080
          - billing2:8080
```

This is an **additional `scrape_configs` snippet**, not a replacement for the RabbitMQ jobs in Section 5. In containers/Kubernetes, use hostnames resolvable from Prometheus and configure auth/secrets if Actuator is protected on the monitoring network.

## 12. Layer-by-Layer Alerting and Causal Relationships

Useful multi-metric diagnostic combinations:

| Ready | Unacked | ACK Rate | Consumers | Primary Hypothesis |
| --- | --- | --- | --- | --- |
| Rising | Near 0 | 0 | 0 | Consumer not started, wrong vhost/queue, ACL, or deployment error |
| Rising | Near `prefetch × consumers` | Low | Greater than 0 | Slow handler/DB/API; consumers holding in-flight window |
| Low | High | 0 or low | Greater than 0 | Forgotten manual ACK, stuck threads, undetected dead connection |
| Falling | Falling | High | Greater than 0 | Queue draining; verify business success |
| Dropping very fast | Unchanged | 0 | Any | TTL expiration, max-length drop, DLX, or purge |
| 0 | 0 | 0 | Greater than 0 | Queue may be healthy **or** publisher is failing to route |

Key insight: **falling message counts do not prove successful processing**. For example, `overflow=drop-head` drops Ready messages while ACK rate is 0 and business events are lost. Always cross-check TTL/DLX/overflow, publisher returns, outbox, and inbox.

### 12.1. Prioritizing Production Signals

- **Availability:** `up` per node, consumer count, publisher connect/confirm, quorum queue leader/majority, disk/memory alarms.
- **Queue lag:** Ready/Total trends, oldest pending age, backlog drain time, consumer capacity, and message bytes.
- **Data safety:** NACKs, returns, DLQ backlog, redeliver rate, outbox UNKNOWN, inbox idempotency.
- **Business SLO:** age of oldest unprocessed event, p95/p99 processing, rate of successful side effects.

A good alert identifies **who owns it**, **severity**, **Grafana link**, **correlating metrics**, and **runbook**. Avoid paging on transient fluctuations during normal consumer rolling restarts.

## 13. Controlling Cardinality and Monitoring Overhead

Observability exists to speed up troubleshooting, not become a new bottleneck.

### 13.1. Why Per-Object Metrics Explode

Suppose you scrape:

```text
Queues = 10,000
Metric series per queue ≈ 30
One set of stable node/vhost/queue labels

Raw series count ≈ 300,000
Before accounting for replicas, channels, connection metrics, or extra labels.
```

Numbers are illustrative; actual series depend on families, versions, and topology. Turning on `prometheus.return_per_object_metrics=true` broker-wide scales series by object count, slowing scrapes, spiking serialization CPU, and bloating Prometheus TSDB memory/disk.

### 13.2. Cost-Control Plan

1. Keep `/metrics` aggregated as the default node-overview source.
2. Enable `/metrics/detailed` only for `queue_coarse_metrics`, `queue_consumer_count`, and `queue_delivery_metrics` on critical queues.
3. Filter `vhost` and `queue` at the exporter endpoint rather than post-scrape.
4. Never scrape `/metrics/per-object` across a large cluster just to draw two panels.
5. Scrape `/metrics/memory-breakdown` infrequently and only for targeted use cases.
6. Keep metric labels **stable**; never attach per-message identifiers.
7. Watch `scrape_samples_scraped`, `scrape_duration_seconds`, Prometheus `prometheus_tsdb_head_series`, and per-job cardinality.
8. Set retention per cost/compliance policies and use recording rules for verified heavy aggregations.
9. When monitoring multiple clusters, standardize `cluster`, `environment`, and discovery; never merge identically named metrics whose semantics differ.

### 13.3. Application Metrics: Never Use IDs as Labels

**Avoid:**

```text
billing_event_duration_seconds{
  orderId="DH-10000291",
  eventId="evt-9ce8d7f4",
  queue="orders.billing.q"
} ...
```

**Prefer:**

```text
billing_event_duration_seconds{
  queue="orders.billing.q",
  eventType="order.created.v1",
  outcome="success"
} ...
```

Even `eventType` must come from an allowlisted schema enum rather than arbitrary unvalidated producer strings. To trace a single event, use access-controlled structured logs/tracing with `eventId`, never Prometheus labels.

## 14. Troubleshooting: Prometheus or Grafana Shows No Data

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `curl :15692/metrics` connection refused | Plugin disabled, wrong port, listener bound to another interface | `rabbitmq-plugins list -e`, `rabbitmq-diagnostics -s listeners` |
| HTTP 401/403 | Metrics auth enabled while scraper lacks/has wrong credentials | Credentials, auth logs, secret mounts |
| HTTP TLS handshake error | Hitting HTTPS with HTTP or invalid CA/hostname | `scheme`, cert chain, TLS verification |
| `/metrics` lacks per-queue names | Default aggregated endpoint | Use `/metrics/detailed?family=queue_coarse_metrics` |
| `/metrics/detailed` empty | Missing `family`, wrong vhost/queue regex | Test a simple family; temporarily drop filters in lab |
| Grafana `No data` while `curl` works | Wrong data source URL, job/label/metric name mismatch | Prometheus Targets/Explore, Grafana variables |
| Missing ACK/redelivery counters | Scraping only `queue_coarse_metrics` | Add `queue_delivery_metrics` |
| Missing consumer capacity | `queue_metrics` not requested | Add intentionally after checking cost |
| Some queues lose series | Queue/node leader moved, wrong vhost filter, node down | Scrape all nodes, check queue inventory |
| Dashboard shows only one broker node | Scraping through LB instead of each node | Define separate targets per node/pod |
| Stale series or repeated flat samples | Mismatched stats update interval vs. scrape interval | `collect_statistics_interval`, timestamps |
| Slow metrics response with many queues | Excessive per-object scraping or too-frequent scrapes | Switch to aggregated + filtered detailed families |
| `up=1` yet publishes fail | Broker socket up while queue lost leader/quorum or hit disk alarm | Quorum/Raft, broker logs, confirms |
| Alert silent when queue disappears | Threshold rule gets empty vector | `absent` + expected queue inventory |

### Investigation Workflow for "No Data" Panels

1. Query the endpoint directly from the **Prometheus host** to verify network reachability and expected metric body.
2. In Prometheus `Status → Targets`, inspect target state, scrape duration, scrape error, and last scrape timestamp.
3. Query just the **metric name**, then add `job`, `vhost`, and `queue` one at a time to find mismatched labels.
4. In Grafana, inspect the data source URL, time range, template variables, and panel transformations.
5. Check queue ownership/leader and `instance`/`node` labels across cluster failovers.
6. Verify metric families and labels against documentation for **your exact RabbitMQ version** rather than guessing names.

Never "fix" No Data by disabling TLS or enabling cluster-wide `return_per_object_metrics=true` without evaluating the impact.

## 15. Runbook: From Alert to Drained Backlog

**A — Verify Status and Impact:**

1. Confirm `environment/cluster/vhost/queue`, owner, and alert start time.
2. Verify RabbitMQ targets report `up=1` for all expected nodes; missing metrics do not mean queue=0.
3. Read Ready, Unacked, and Total over a 5–30 minute timeline and check queue type/leader.
4. Compare consumer count, ACK/s, redelivery/s, producer confirms/returns, oldest age, and processing p95/p99.
5. Check node disk/memory alarms, network/quorum faults, and app DB/API latency.

**B — Classify Root Cause:**

| Signal Combination | Primary Hypothesis | Cautious Action |
| --- | --- | --- |
| Ready↑, consumers=0 | Listener not running, wrong queue/vhost/ACL | Fix startup and connection |
| Ready↑, Unacked≈prefetch limit | Slow handler/API/DB | Fix bottleneck; scale within safe bounds |
| Ready≈0, Unacked↑, ACK/s≈0 | Missing ACK, hung consumer, undetected dead connection | Inspect handlers, manual ACKs, network |
| Redelivery/s↑ | NACK requeues, crashes, retries, failovers | Stop hot loops, enforce backoff, idempotency |
| Returns↑ | Wrong exchange/binding/routing key | Fix topology; retain outbox events |
| Total↓, ACK/s≈0 | TTL, drop-head, NACK false, DLX, or purge | Reconcile DLQ/event IDs; check for data loss |
| Exporter UP yet queue unavailable | Raft leader/majority loss, resource alarms | Quorum/network runbook; avoid blind resets |

**C — Confirm Recovery:**

1. Fix the true root cause instead of raising prefetch merely to shift Ready into Unacked.
2. Confirm ACK throughput exceeds queue ingress long enough for backlog drain.
3. Verify oldest pending age and application processing latency drop.
4. Inspect DLQ, outbox UNKNOWNs, publisher returns, and duplicate event IDs.
5. Reconcile source outbox against downstream inbox/DB; never declare completion from Total=0 alone.
6. Document postmortem, before/after graphs, alert thresholds, and preventive steps.

**Do NOT:** purge/delete queues, set TTL to 0, enable drop-head, or run broker `force_reset` just to turn graphs green. Those operations destroy data and require explicit operational authorization—never treat them as routine backlog fixes.

## 16. Hands-On Exercises

**Exercise 1 — Enable exporter:** run `rabbitmq-plugins enable rabbitmq_prometheus` on a lab broker; locate port 15692 in `rabbitmq-diagnostics -s listeners` and inspect `/metrics`.

**Exercise 2 — Compare endpoints:** compare `/metrics`, `/metrics/per-object`, and `/metrics/detailed` in series count and payload bytes. Explain why per-object costs more than aggregated.

**Exercise 3 — Ready/Unacked/Total:** publish 20 confirmed messages to a lab queue with no consumers; start a manual-ACK consumer that takes 5 without ACKing, then ACKs 3. Record all three gauges after each step.

**Exercise 4 — Redelivery:** close the channel while holding unacked deliveries; observe Ready rise again, Unacked drop, and the redelivered counter increment when a new consumer receives them.

**Exercise 5 — Three broker targets:** on a three-node lab cluster, monitor `up` per node rather than one LB target. Block one node's metrics port in the lab and observe `up=0`.

**Exercise 6 — Dashboard:** build panels for Ready, Unacked, Total, consumers, ACK/s, redelivery/s, memory, and disk; add `vhost`/`queue` variables and verify filtering.

**Exercise 7 — Mandatory publisher returns:** publish with `mandatory=true` and an unmatched routing key; verify the return callback and exchange metric `unroutable_returned_total`. Compare against publisher confirm.

**Exercise 8 — DLQ:** configure a source queue with a DLX and NACK with `requeue=false`. Observe source Total drop while DLQ Ready climbs. Explain why "draining" does not mean business success.

**Exercise 9 — Tuning intervals:** vary `scrape_interval` from 15s in the lab and observe scrape duration/series and noisy rates over overly short windows.

**Exercise 10 — Cardinality:** create a bounded number of test queues and compare per-object vs. detailed family responses; never create tens of thousands of queues on a shared broker.

**Exercise 11 — Spring Boot:** add a `MeterRegistry` timer to a listener, expose `/actuator/prometheus`, and inspect success/failure metrics and p95 after enabling histograms.

**Exercise 12 — Stopped consumer:** stop the listener while Ready backlog exists; confirm the missing-consumers alert fires after `for`, then restart and watch ACK/s recover.

**Exercise 13 — Missing metrics:** take a target DOWN and then simulate removing it from discovery; explain the difference between `up==0` and an absent `up` series.

**Exercise 14 — Quorum queue failover:** in a 3-node lab cluster, inspect Raft metrics/leader and per-node labels while pausing a follower or leader; never confuse the logical queue with individual replicas.

**Exercise 15 — Designing SLOs:** when Billing Ready is just 30 while oldest pending age hits 180 seconds against a 60-second SLA, build an age-based alert and runbook. Why does `Ready>1,000` miss this outage?

## 17. Self-Check Questions

1. How does `rabbitmq_prometheus` differ from the Management UI in endpoint, format, and purpose?
2. Why should each RabbitMQ node be a separate Prometheus target?
3. How do `/metrics`, `/metrics/per-object`, and `/metrics/detailed` differ?
4. Why does `/metrics/detailed` without `family` return insufficient data?
5. Which family provides Ready, Unacked, and Total per queue at relatively low cost?
6. Is the Prometheus detailed Unacked metric named `messages_unacknowledged`?
7. Is `rate()` suited for the ACK counter or the Ready gauge, and why?
8. Why is ACK/s not the count of unique successful business events per second?
9. Does `up=1` prove a quorum queue still has a leader and accepts publishes?
10. If a queue's series disappears completely, can you conclude Ready=0?
11. When should you add `queue_delivery_metrics`, `queue_metrics`, and `ra_metrics`?
12. What unit does `collect_statistics_interval=10000` use?
13. What regex pitfall affects Grafana dashboards with `queue`/`vhost` template variables?
14. Why should `eventId`/`orderId` stay out of Prometheus labels?
15. Why do you still need Spring Boot/Micrometer app metrics when RabbitMQ already exposes ACK metrics?
16. Which mechanisms can make Ready drop abruptly while ACK/s stays near 0?
17. Which business incidents can a `Ready>1000` alert miss completely?
18. When a consumer crashes after DB commit but before broker ACK, what happens to redeliveries and app metrics?
19. What is the difference between a DOWN target and a target missing from Prometheus service discovery?
20. During a network partition, why must you never run queue reset/delete commands to clear an alert?

## 18. Production Checklist

- [ ] Prometheus plugin enabled on **every RabbitMQ node** requiring visibility.
- [ ] Live ports/listeners verified; never confuse AMQP, Management API, and metrics endpoints.
- [ ] `/metrics` kept aggregated; `/metrics/detailed` scrapes only required families.
- [ ] Prometheus scrapes each node individually with clear `cluster/environment/instance` labels.
- [ ] Scrape interval and RabbitMQ statistics interval aligned with benchmarks and SLOs.
- [ ] Endpoints restricted via firewall/network policy, plus TLS and auth where required.
- [ ] Dashboards include Ready, Unacked, Total, consumers, ACK/redelivery rates, and publisher returns.
- [ ] Includes memory/disk alarms and Raft/quorum status for quorum queues.
- [ ] RabbitMQ-Overview imported; queue drill-down and app business panels added.
- [ ] PromQL verified for exact metric names, families, vhosts, queues, and node/instance labels.
- [ ] Queue replicas are never blindly `sum`med into double-counted logical queues.
- [ ] Alerts use `for`, workload-specific thresholds, oldest pending age, and business SLOs.
- [ ] Separate checks monitor **missing series/expected targets**; absent data is never treated as 0.
- [ ] Spring Boot app metrics cover handler latency, success/failure, and outbox/inbox.
- [ ] Metric labels exclude `eventId`/`messageId`/`orderId`/payloads to control cardinality.
- [ ] Failure scenarios tested: stopped consumers, requeues, DLX, unroutable, and node scrape failures.
- [ ] Runbooks and dashboard links include owners/alert routes with non-destructive recovery steps.
- [ ] Post-incident reconciliation checks business event IDs rather than concluding success from queue depth.

## References

- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Monitoring: Metrics and Best Practices](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumers and Consumer Capacity](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Queue Length Limits and Overflow](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference)
- [Official RabbitMQ Grafana Dashboards](https://grafana.com/orgs/rabbitmq/dashboards)
- [Prometheus — Configuration Reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Grafana — Import Dashboards](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/import-dashboards/)
- [Spring Boot — Metrics and Prometheus Actuator](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
