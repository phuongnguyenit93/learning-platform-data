# Metrics Collection, Prometheus Integration, and Alert Design

> **Chapter:** Monitoring  
> **Context:** Apache ActiveMQ Classic 5.x and ActiveMQ Artemis serving as JMS brokers for Java applications. This guide focuses on the pipeline **metrics collection → normalization → PromQL querying → actionable alerting**, combining broker signals with business processing outcomes. Examples cover JMX Exporter for Classic, the Prometheus metrics plugin for Artemis, Prometheus/Alertmanager, and Micrometer in Spring Boot applications.

## 1. The problem: the queue still runs while processing SLAs are failing

Queue `billing.requests` has producers writing 180 messages/second while consumers finish only 120 messages/second. The broker still has plenty of disk space, the JMS port accepts connections, and health checks pass. Yet the backlog grows by ~60 messages/second, and invoices wait longer and longer.

```mermaid
flowchart LR
  P["Producer<br/>180 msg/s"] --> B["Broker billing.requests<br/>Backlog growing"]
  B --> C["Consumers<br/>120 ACK/s"]
  B --> E["Metrics endpoint"]
  C --> A["Business metrics<br/>commit/latency/errors"]
  E --> PR["Prometheus"]
  A --> PR
  PR --> G["Grafana<br/>dashboard"]
  PR --> AL["Alert rules"]
  AL --> AM["Alertmanager<br/>route / group / silence"]
  AM --> ON["On-call / runbook"]
```

A trustworthy monitoring system must answer **simultaneously**:

1. **Is the broker available?** Target is scrapeable, transports and store operate, resources are not exhausted.
2. **Is the message flow progressing?** Enqueue/dequeue rates, pending, in-flight, consumer count, redeliveries, and DLQs.
3. **Is business work completing on time?** Events actually committed to the DB successfully, end-to-end duration, failure ratio.
4. **Who acts and how?** Alerts distinguish lost telemetry from stalled processing, with calibrated thresholds, sustained durations, and runbooks.

**Scope note:** “Broker dequeued” **does not always equal** “invoice successfully committed to the database.” Never conclude business success from a single broker counter alone.

## 2. Pick the right metric type before writing PromQL

### 2.1. Gauges, counters, and histograms

| Type | Examples | Right way to query | Wrong way to query |
|---|---|---|---|
| **Gauge** | Queue depth, in-flight, consumer count, store % used | Current value, trend, and thresholds | `rate(queue_depth[5m])` as if it were an event counter |
| **Counter** | Cumulative enqueue/dequeue/expired since counter start | `rate(...[5m])` and `increase(...[1h])` | Subtracting raw totals across broker restarts without handling resets |
| **Histogram** | Business processing duration | `histogram_quantile(0.95, sum by(le,...)(rate(..._bucket[5m])))` | Averaging buckets and calling it p95 |

Broker metrics can be **internal counters that reset on broker restart**, destination recreation, or statistics resets. `rate()` and `increase()` handle most typical counter resets, though they cannot recover unscraped gaps. Avoid `irate()` for noise-sensitive alerts at low message rates.

### 2.2. Required per-queue signals

| Signal | Classic (JMX, common attribute names) | Artemis (management/native metrics) | Meaning/alert |
|---|---|---|---|
| **Backlog** | `QueueSize` | `MessageCount` / queue message count metric | Messages remaining in the queue per provider definition |
| **In-flight** | `InFlightCount` | `DeliveringCount` / delivering-message metric | Messages dispatched to consumers and not yet completed |
| **Producer enqueue** | `EnqueueCount` | `MessagesAdded` | Volume accepted into the queue per provider |
| **Consumer/dequeue** | `DequeueCount` | `MessagesAcknowledged` | Volume leaving pending/ACKed; **not** absolute business commit |
| **Consumers** | `ConsumerCount` | `ConsumerCount` | Consumers/subscriptions visible on the queue |
| **Expired / killed** | `ExpiredCount` and related stats | Expired/killed metrics | Messages exiting without business success |
| **DLQ** | `ActiveMQ.DLQ` or configured DLQ | Queue on configured dead-letter-address | Unprocessable failures requiring per-destination inspection |
| **Store** | `StorePercentUsage`, broker memory/temp usage | Address size, paging, disk/store metrics | Resource pressure affecting latency and sends |
| **Actual wait time** | May need destination/app statistics | Depends on queue metrics/provider | Define message age and time from acceptance to business commit |

**Do not extrapolate:**

- `QueueSize + InFlightCount` can **double-count** if the provider already includes unACKed deliveries in message count. Read your running version's definition.
- A topic with multiple durable subscriptions can have **different backlog per subscription queue**; never replace them with one overall “topic size.”
- A Classic Network of Brokers can forward the same event across multiple brokers along hops; **summing `EnqueueCount` across all brokers** counts one business event multiple times.
- `ConsumerCount > 0` does not guarantee **healthy** consumers or enough throughput; it could be a network bridge consumer, a stalled listener, or a failing downstream DB.
- `DequeueCount` never proves the corresponding DB record committed. Instrument business logic separately.

### 2.3. Define SLIs before deploying exporters

For `billing.requests`, choose:

```text
Messaging availability SLI:
  broker target is scrapeable and can send/receive probes when needed

Queue throughput SLI:
  admitted messages / s, dequeued messages / s

Backlog SLI:
  queue depth, in-flight, backlog growth rate

Business success SLI:
  eventIds with committed DB side effects / s

Latency SLI:
  p95 elapsed time from event acceptance to business commit

Reliability SLI:
  DLQ arrivals, expired count, duplicate business event count
```

Set explicit goals—such as **p95 business latency under 30 seconds over 15 minutes**—rather than “queue must always stay under 1,000” when legitimate traffic bursts occur.

## 3. Collection architecture: broker metrics and application metrics are distinct sources

```mermaid
flowchart TB
  subgraph CLASSIC["ActiveMQ Classic"]
    JMX["JMX MBeans"]
    JMX --> JMXE["Prometheus JMX Exporter<br/>Java agent :9404/metrics"]
  end
  subgraph ARTEMIS["ActiveMQ Artemis"]
    AM["Broker metrics registry"]
    AM --> PLUG["Prometheus Metrics Plugin<br/>HTTP /metrics (when enabled)"]
  end
  subgraph APP["Java/Spring Application"]
    BIZ["Micrometer timers/counters"] --> ACT["Actuator<br/>/actuator/prometheus"]
  end
  JMXE --> PROM["Prometheus<br/>scrape + TSDB + rules"]
  PLUG --> PROM
  ACT --> PROM
  PROM --> ALM["Alertmanager"]
```

Prometheus uses a **pull model**: it periodically fetches the broker/app HTTP endpoint on `scrape_interval`. If an exporter is down or blocked by the network, Prometheus receives no new samples—which is **different** from an empty queue or zero message rate.

**Distinguish three failure modes:**

- **Broker down:** producers/consumers likely fail too, and the exporter may vanish with the broker.
- **Exporter/metrics endpoint failing:** the application may still process messages fine while dashboards go blind.
- **Prometheus/Alertmanager failing:** brokers may be healthy while the observability pipeline itself is broken.

Therefore, monitor the **monitoring pipeline itself** (`up`, scrape errors, rule evaluations, Alertmanager deliveries).

## 4. ActiveMQ Classic: exporting queue JMX metrics via Prometheus JMX Exporter

Classic exposes MBeans under `org.apache.activemq` when JMX is enabled. A clean way for Prometheus to scrape without opening remote JMX/RMI is attaching the **JMX Exporter Java Agent to the broker JVM**.

### 4.1. Enable JMX on the broker

Inside the existing `<broker>` element of Classic `activemq.xml`:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-a"
        useJmx="true"
        persistent="true">
  <!-- Other existing broker settings -->
</broker>
```

**This is a fragment only**: never add a second `<broker>` if the file already has one. JMX management may already be enabled; inspect the running broker JVM and MBeans with your environment's admin tools.

Place a **JVM/broker-compatible** `jmx_prometheus_javaagent` JAR and its YAML config in appropriately permissioned paths. File paths in these examples are **operational references**; this guide does not create or modify them.

Example JVM argument:

```text
-javaagent:/opt/metrics/jmx_prometheus_javaagent.jar=9404:/etc/activemq/jmx-exporter.yml
```

This flag goes on the **JVM running ActiveMQ Classic** (via its env/service wrapper/container entrypoint), not on a Java producer JVM. The agent exposes an HTTP metrics endpoint on port 9404 per configuration/version.

If the exporter serves unauthenticated HTTP, **never expose the port to the Internet**: restrict access via loopback/sidecar networking or network policies/firewalls, and add TLS/auth at a reverse proxy if required. Never open remote JMX/RMI just for Prometheus scraping.

### 4.2. Illustrative JMX Exporter configuration

```yaml
# /etc/activemq/jmx-exporter.yml
startDelaySeconds: 0
lowercaseOutputName: true
lowercaseOutputLabelNames: true

rules:
  - pattern: 'org\.apache\.activemq<(?=[^>]*brokerName=([^,>]+))(?=[^>]*destinationType=Queue)(?=[^>]*destinationName=([^,>]+))[^>]*><>QueueSize'
    name: amq_classic_queue_depth
    type: GAUGE
    labels:
      broker: "$1"
      queue: "$2"

  - pattern: 'org\.apache\.activemq<(?=[^>]*brokerName=([^,>]+))(?=[^>]*destinationType=Queue)(?=[^>]*destinationName=([^,>]+))[^>]*><>InFlightCount'
    name: amq_classic_queue_inflight
    type: GAUGE
    labels:
      broker: "$1"
      queue: "$2"

  - pattern: 'org\.apache\.activemq<(?=[^>]*brokerName=([^,>]+))(?=[^>]*destinationType=Queue)(?=[^>]*destinationName=([^,>]+))[^>]*><>ConsumerCount'
    name: amq_classic_queue_consumers
    type: GAUGE
    labels:
      broker: "$1"
      queue: "$2"

  - pattern: 'org\.apache\.activemq<(?=[^>]*brokerName=([^,>]+))(?=[^>]*destinationType=Queue)(?=[^>]*destinationName=([^,>]+))[^>]*><>EnqueueCount'
    name: amq_classic_queue_enqueued_total
    type: COUNTER
    labels:
      broker: "$1"
      queue: "$2"

  - pattern: 'org\.apache\.activemq<(?=[^>]*brokerName=([^,>]+))(?=[^>]*destinationType=Queue)(?=[^>]*destinationName=([^,>]+))[^>]*><>DequeueCount'
    name: amq_classic_queue_dequeued_total
    type: COUNTER
    labels:
      broker: "$1"
      queue: "$2"

  - pattern: 'org\.apache\.activemq<(?=[^>]*brokerName=([^,>]+))(?=[^>]*type=Broker)(?![^>]*destinationName=)[^>]*><>StorePercentUsage'
    name: amq_classic_broker_store_percent
    type: GAUGE
    labels:
      broker: "$1"
```

These patterns use **lookaheads** to match ObjectName properties regardless of key order, though **MBean formats and exporter versions must still be verified directly**. Notes:

- `QueueSize` is a gauge, whereas `EnqueueCount`/`DequeueCount` are counters.
- Counter metric names end in `_total` per Prometheus convention. Inspect actual exposition because exporter versions can normalize counter names differently.
- `destinationName` becomes label `queue`; dynamically named destinations using UUIDs/customer IDs cause **high cardinality**.
- Export only a useful subset of metrics; **never export all MBeans** or unbounded dynamic destinations.
- If patterns fail to match due to ObjectName/config/version differences, the exporter may still return HTTP 200 while **omitting** `amq_classic_queue_depth`. Treat that as an **instrumentation error**, not queue depth = 0.
- Treat these sample metric names as an **internal contract after checking the endpoint**, not as guaranteed defaults across every broker.

### 4.3. Verify the endpoint and metric types directly on a test broker

```bash
curl --fail --silent http://classic-a:9404/metrics \
  | grep -E '^(amq_classic_queue_depth|amq_classic_queue_enqueued_total|amq_classic_queue_dequeued_total)'

# Inspect actual HELP/TYPE and labels.
curl --fail --silent http://classic-a:9404/metrics \
  | grep -E '^# (HELP|TYPE) amq_classic_'
```

These are **verification instructions**, not commands executed here. Real environments may require HTTPS, reverse proxies, or dedicated scrape networks. If Prometheus sees no queue metrics, check MBean ObjectNames, rule matching, whether the queue exists yet, permissions, and agent startup logs.

## 5. ActiveMQ Artemis: metrics plugin and dedicated endpoint

Artemis has its own metrics subsystem. Depending on version/distribution, use the integrated **Prometheus Metrics Plugin** on the broker web endpoint or a standardized JMX Exporter setup. Never force Classic MBean patterns onto Artemis: **domains, ObjectNames, and management attributes differ**.

### 5.1. Configuring the Artemis Prometheus Metrics Plugin

In Artemis `etc/broker.xml`, for versions supporting the metrics plugin:

```xml
<metrics>
  <jvm-memory>true</jvm-memory>
  <jvm-gc>true</jvm-gc>
  <jvm-threads>true</jvm-threads>
  <netty-pool>true</netty-pool>
  <file-descriptors>true</file-descriptors>
  <processor>true</processor>
  <uptime>true</uptime>
  <plugin class-name="org.apache.activemq.artemis.core.server.metrics.plugins.ArtemisPrometheusMetricsPlugin"/>
</metrics>
```

**Important prerequisites:**

- This is a fragment inside the appropriate broker section of `broker.xml`, not a standalone XML file. Add `<metrics>` only if absent, or merge into the existing block.
- Your Artemis distribution must include the **plugin implementation and its dependencies**. Some installations require adding the plugin artifact to the broker classpath; configuring `class-name` alone is not enough.
- The Prometheus scrape endpoint depends on the **web server/console bootstrap** configuration and version; in many deployments it is `http://broker:8161/metrics`. Confirm with `curl` rather than guessing from JMS port `61616`.
- When running Artemis on Docker/Kubernetes, check exposed network/service ports; do not expose the management console just to scrape metrics.
- Some metrics **are not emitted until the corresponding component is created** or unless supported by your plugin/version.
- JVM metric flags enable JVM groups only; they do not replace broker message/address/queue metrics.

### 5.2. Inspect actual emitted metrics before writing rules

```bash
curl --fail --silent http://artemis-a:8161/metrics \
  | grep -E '^artemis_.*(message|consumer|address|paging)'

# Inspect exact metric names and labels for your plugin/version:
curl --fail --silent http://artemis-a:8161/metrics \
  | grep -E '^# (HELP|TYPE) artemis_'
```

Names typically needing mapping include queue message count, delivering count, messages added, messages acknowledged, expired/killed, and address size/paging. **Exact series names, `_total` suffixes, and labels form the contract of your running exporter/version.** Subsequent alert examples use the **Classic metrics explicitly mapped in section 4** and explain how to map Artemis equivalents—never put guessed Artemis metric names into production rules.

### 5.3. Artemis topology considerations

- An `ANYCAST queue` is a clear unit for counting pending/delivering messages.
- A `MULTICAST address` has multiple subscription queues with separate backlogs.
- Addresses can page and grow journal/disk usage even when queue counts rise at a different pace.
- Primary/backup HA pairs can swap which endpoint is active. If scraping both standby backup and primary, avoid summing both series as if two brokers handled business traffic simultaneously.

Apply consistent `cluster`/`broker`/`role` labels in Prometheus for clusters/HA; never use PID, session ID, or message ID labels instead of stable broker identity.

## 6. Prometheus scrape configuration: pairing endpoints with labels

Example `prometheus.yml` for a lab environment. Production should use service discovery, `ServiceMonitor`, or equivalent configuration management; avoid hardcoded IPs when nodes scale dynamically.

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: activemq-classic
    metrics_path: /metrics
    static_configs:
      - targets:
          - classic-a:9404
          - classic-b:9404
        labels:
          environment: staging
          messaging_system: classic

  - job_name: activemq-artemis
    metrics_path: /metrics
    static_configs:
      - targets:
          - artemis-a:8161
        labels:
          environment: staging
          messaging_system: artemis

  - job_name: checkout-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-app:8080
        labels:
          environment: staging
          service: checkout

rule_files:
  - /etc/prometheus/rules/activemq-alerts.yml
```

Static `static_configs` fits labs but does not discover new brokers automatically. `scrape_interval=15s` gives good resolution for most operational alerts; shorter intervals raise network/TSDB load while overly long ones miss brief spikes. Distinguish **scrape interval** from `evaluation_interval`; `for: 5m` on an alert tracks how long the expression evaluates true continuously across evaluations.

### 6.1. Verify connectivity to all three sources

In Prometheus:

```promql
up{job="activemq-classic"}
up{job="activemq-artemis"}
up{job="checkout-app"}
```

- `up=1`: HTTP endpoint scraped successfully; **does not** prove queues or business logic are healthy.
- `up=0`: scrape failed; check exporter, DNS, TLS, network, and target.
- **No `up` series at all:** target dropped from discovery, label/job changed, or Prometheus failed to load config. Monitor expected target counts and Prometheus's own health.

When using a Java agent inside the broker, the metrics endpoint dies with the broker. To distinguish “exporter-only failure” from “broker dead,” combine process metrics, broker TCP/JMS probes, event logs, and monitoring infrastructure checks.

### 6.2. Securing metrics endpoints

Metrics can reveal queue names, business structure, backlogs, and system topology. Therefore:

- Use private networks, firewalls/NetworkPolicies, and mTLS or reverse proxies per organizational standards.
- Never expose `9404/metrics` or `8161/metrics` publicly.
- Never put credentials in URLs, Prometheus labels, or logs.
- Restrict access to Prometheus/Alertmanager/Grafana; audit silences, rule edits, and sensitive queries.
- In multi-tenant setups, isolate scrape paths and access controls by policy rather than assuming labels alone enforce security isolation.

## 7. PromQL: from raw metrics to operational questions

These queries use the **Classic metrics emitted by the JMX Exporter config in section 4**. If your exporter emits different names, **update the mapping before using these queries**. For Artemis, create semantically aligned recording rules from verified raw series at `/metrics`.

### 7.1. Current backlog per broker and queue

```promql
amq_classic_queue_depth{queue="billing.requests"}
```

To aggregate multiple instances belonging to **the same logical broker** where two endpoints might duplicate series, deduplicate targets first instead of summing blindly. In a Network of Brokers, `sum by(queue)` across A/B/C measures **total pending messages across stores in snapshots**, not unique business events across all hops.

### 7.2. Enqueue/dequeue rates

```promql
rate(amq_classic_queue_enqueued_total{
  queue="billing.requests"
}[5m])
```

```promql
rate(amq_classic_queue_dequeued_total{
  queue="billing.requests"
}[5m])
```

Because these are counters, `rate` handles normal resets. Low-traffic queues need longer windows such as `[15m]` to avoid noisy alerts from sparse samples.

### 7.3. Approximate backlog rate of change

When no abnormal expiry, purge, or DLQ flows exist:

\[
\frac{dB}{dt}\approx\lambda_{\mathrm{enqueue}}-\mu_{\mathrm{dequeue}}
\]

```promql
rate(amq_classic_queue_enqueued_total[10m])
-
rate(amq_classic_queue_dequeued_total[10m])
```

With identical `broker, queue` labels, subtraction matches corresponding series. A **sustained positive** result means the backlog is growing. This formula is only an approximation because queue counters can account for multiple state transitions; **never** treat the difference as an exact count of unfinished business transactions.

### 7.4. Conditional drain-time estimate

Suppose after a traffic spike, producers drop to `60/s` while consumers sustain `100/s` against a `90,000`-message backlog:

\[
T_{\mathrm{drain}}\approx
\frac{90\,000}{100-60}=2\,250\text{ seconds}
\]

Show an ETA only when **dequeue rate exceeds enqueue rate** and workload/consumer throughput are reasonably steady. If net drain rate is `\le 0`, display **“cannot drain at current load”** instead of applying `clamp_min(..., 1)` and reporting a bogus ETA.

**Backlog age:** a queue depth of 5,000 does not reveal whether the oldest message waited 10 seconds or 2 hours. If the broker provides no direct message-age metric, measure from **trusted producer/consumer timestamps** or a verified exporter. Never treat `JMSMessageID` or unsynchronized cross-host clock differences as authoritative latency proof.

### 7.5. High in-flight, low ACK rate

```promql
amq_classic_queue_inflight{queue="billing.requests"}
```

Pair with dequeue rate and business duration. When in-flight is high, dequeue is near 0, and consumer count > 0, consumers may be:

- Blocked on downstream DB/API calls.
- Holding messages via large prefetch without ACKing.
- Rolling back/retrying in a loop.
- Running an overly long batch transaction.

Do not guess the cause from in-flight alone; inspect handler metrics and correlation-ID logs.

## 8. Normalizing metrics across Classic and Artemis

**Never mix Classic `QueueSize` and Artemis `MessageCount` on one dashboard/alert without verifying semantics.** Pick an internal metric contract:

| Internal metric | Type | Agreed meaning |
|---|---|---|
| `messaging_queue_messages` | Gauge | Outstanding messages per documented queue definition |
| `messaging_queue_inflight` | Gauge | Dispatched deliveries not yet ACKed |
| `messaging_queue_consumers` | Gauge | Consumers registered on the queue |
| `messaging_queue_enqueued_total` | Counter | Enqueued messages per provider |
| `messaging_queue_dequeued_total` | Counter | Dequeued/ACKed messages per provider |
| `messaging_broker_store_usage_percent` | Gauge | Broker store usage %, scale 0–100 |
| `messaging_business_commits_total` | App counter | Side effects actually committed |
| `messaging_business_latency_seconds` | App histogram | Duration across defined business scope |

Standard labels should include `environment`, `provider`, `broker`, `queue`, and `service` where needed. **Never** add `eventId`, `JMSMessageID`, `requestId`, or arbitrary user/tenant IDs as Prometheus labels: series counts will explode.

### 8.1. Recording rules for Classic

After verifying the source metrics in section 4, you can map:

```yaml
groups:
  - name: messaging-classic-normalization
    rules:
      - record: messaging_queue_messages
        expr: amq_classic_queue_depth
        labels:
          provider: classic

      - record: messaging_queue_inflight
        expr: amq_classic_queue_inflight
        labels:
          provider: classic

      - record: messaging_queue_consumers
        expr: amq_classic_queue_consumers
        labels:
          provider: classic

      - record: messaging_queue_enqueued_total
        expr: amq_classic_queue_enqueued_total
        labels:
          provider: classic

      - record: messaging_queue_dequeued_total
        expr: amq_classic_queue_dequeued_total
        labels:
          provider: classic
```

This is an **illustrative recording rules file**; include it in Prometheus `rule_files` if used. For Artemis, create a **separate rule set** mapping from the verified raw plugin names at `/metrics`, tagged with `provider: artemis`. If providers define an attribute differently (e.g., whether message count includes delivering), do not hide the difference behind identical names; use distinct metric names or document semantic differences clearly.

## 9. Alert design: symptoms, sustained duration, and actionability

Do not create a single “QueueSize > 1000” alert for all queues. Tailor thresholds to **queue/SLO**, processing speed, max acceptable wait time, replayability, and criticality.

Priority pattern:

1. **Lost observability:** `up=0`, exporter/Prometheus missing samples.
2. **Not processing:** queue has backlog, consumer count = 0 for too long.
3. **Sustained backlog growth:** enqueue rate > dequeue rate while queue depth is already significant.
4. **Approaching resource exhaustion:** store usage past threshold, rising disk or paging.
5. **Unprocessable failures:** DLQ backlog/arrivals climbing.
6. **Business SLO breach:** high p95 business latency, low completion rate.

### 9.1. Complete Prometheus alert rules for Classic

```yaml
# /etc/prometheus/rules/activemq-alerts.yml
groups:
  - name: activemq-classic-operations
    interval: 30s
    rules:
      - alert: ActiveMQExporterUnavailable
        expr: up{job="activemq-classic"} == 0
        for: 2m
        labels:
          severity: warning
          team: messaging
        annotations:
          summary: "Lost ActiveMQ metrics scrape on {{ $labels.instance }}"
          description: "Check broker process, exporter, DNS, and network; up=0 does not prove the broker is dead."

      - alert: ActiveMQQueueHasNoConsumers
        expr: |
          (amq_classic_queue_depth{queue="billing.requests"} > 100)
          and on (broker, queue)
          (amq_classic_queue_consumers{queue="billing.requests"} == 0)
        for: 5m
        labels:
          severity: critical
          team: billing
        annotations:
          summary: "Queue {{ $labels.queue }} on {{ $labels.broker }} has no consumers"
          description: "Check listeners, auth/TLS, deployment, and subscriptions; backlog present with consumer=0 for 5 minutes."

      - alert: ActiveMQQueueBacklogGrowing
        expr: |
          (
            rate(amq_classic_queue_enqueued_total{queue="billing.requests"}[10m])
            -
            rate(amq_classic_queue_dequeued_total{queue="billing.requests"}[10m])
          ) > 20
          and on (broker, queue)
          (amq_classic_queue_depth{queue="billing.requests"} > 2000)
        for: 10m
        labels:
          severity: warning
          team: billing
        annotations:
          summary: "Backlog on {{ $labels.queue }} growing continuously"
          description: "Enqueue exceeds dequeue by >20 msg/s for 10 minutes; check downstream systems and consumer capacity."

      - alert: ActiveMQStoreUsageHigh
        expr: amq_classic_broker_store_percent > 85
        for: 5m
        labels:
          severity: critical
          team: messaging
        annotations:
          summary: "High store usage on {{ $labels.broker }}"
          description: "StorePercentUsage >85%; check free disk, backlog, and producer flow control."

      - alert: ActiveMQDeadLetterQueueHasMessages
        expr: amq_classic_queue_depth{queue="ActiveMQ.DLQ"} > 0
        for: 10m
        labels:
          severity: warning
          team: messaging
        annotations:
          summary: "DLQ {{ $labels.queue }} has unprocessed messages"
          description: "Classify failures, identify eventId, and follow redrive runbook; never auto-purge."
```

**Thresholds 100, 2,000, 20/s, 85%, and `for` durations are lab values only**, and must be calibrated to real baselines and SLOs. For zero-backlog-tolerance queues or streams where even one DLQ message is critical, define dedicated rules instead of generic thresholds.

**Caution on vector matching:** both expressions in the alerts share `broker, queue` labels, so `and on (broker, queue)` pairs series for the matching broker. When scraping multiple environments/brokers that share the **same `brokerName`**, retain `environment`/`instance` in the label set or include them in `on(...)` so series from different clusters are never mismatched.

### 9.2. Why use `for`?

A brief burst can push queue depth to 3,000 and drain within 10 seconds. Immediate alerts create noise. `for: 10m` requires the **condition to stay true continuously**, fitting non-recovering backlogs.

Conversely, for **complete broker loss** or **imminent store exhaustion**, an overly long `for` could let the system fail before anyone responds. Choose `for` based on resource depletion speed and scrape reliability.

### 9.3. The dead-letter queue is not always `ActiveMQ.DLQ`

Classic supports destination-specific DLQs and individual DLQ strategies. Artemis uses `dead-letter-address` and configured queues/bindings. Thus, the `ActiveMQ.DLQ` rule above is **accurate only if your environment actually uses that name**. With per-destination DLQs, match those specific queues and route to their owning teams rather than alerting on a nonexistent queue name.

**Never automatically redrive the entire DLQ when an alert fires.** Diagnose payload/schema bugs, business constraints, and downstream health first; uncontrolled replays can repeat failures or duplicate side effects.

### 9.4. From Prometheus to Alertmanager

Prometheus evaluates rules and sends active alerts to Alertmanager; Alertmanager handles grouping, deduplication, routing, silences, and notifications. Example **minimal routing skeleton**:

```yaml
route:
  receiver: messaging-oncall
  group_by: [alertname, environment, broker]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: messaging-oncall
    # Add real integrations (email, webhook, pager)
    # and secret management per organizational standards.
```

This is a **skeleton** that sends notifications nowhere until real receivers are configured; do not treat it as a working alert pipeline. In production, enforce expiring silences, escalation paths, and inhibition rules against alert storms when one shared dependency degrades many queues.

## 10. Business metrics from Java: Micrometer and `@JmsListener`

The broker knows only whether a message was dispatched/dequeued. Only the application knows whether charging, DB writes, or external service calls **actually completed**. Spring Boot 3.x example using Micrometer and Actuator.

### 10.1. Maven dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
  </dependency>
</dependencies>
```

This assumes the project uses the Spring Boot BOM for version management with a listener container enabled. For Classic, replace the Artemis starter with a Classic starter/client **compatible with Jakarta JMS** for your chosen Boot version. Outside Spring Boot, you can still use Micrometer directly with a suitable registry.

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: billing-worker
```

The default endpoint is `/actuator/prometheus` on the application's HTTP port unless the management base path/port is customized. **Protect the endpoint** with network policies/authentication; never leave it exposed publicly by accident.

### 10.2. Instrumenting processing time and callback outcome

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public final class BillingMetricsListener {
    private final BillingService billingService;
    private final Timer handlerTime;
    private final Counter handlerSuccess;
    private final Counter handlerFailure;

    public BillingMetricsListener(
            BillingService billingService,
            MeterRegistry registry) {
        this.billingService = billingService;

        this.handlerTime = Timer.builder("jms.business.processing")
            .description("Callback duration for processing a business message")
            .tag("destination", "billing.requests")
            .publishPercentileHistogram()
            .register(registry);

        this.handlerSuccess = Counter.builder("jms.business.handled")
            .description("Count of business callbacks by outcome")
            .tag("destination", "billing.requests")
            .tag("result", "success")
            .register(registry);

        this.handlerFailure = Counter.builder("jms.business.handled")
            .description("Count of business callbacks by outcome")
            .tag("destination", "billing.requests")
            .tag("result", "failure")
            .register(registry);
    }

    @JmsListener(
        destination = "billing.requests",
        containerFactory = "billingTxListenerFactory"
    )
    public void onMessage(String payload) {
        long start = System.nanoTime();
        try {
            // Service must commit DB before returning if business logic
            // requires consistency with post-callback JMS ACK.
            billingService.applyOnce(payload);
            handlerSuccess.increment();
        } catch (RuntimeException e) {
            handlerFailure.increment();
            throw e; // Preserve rollback semantics of JMS transacted listener.
        } finally {
            handlerTime.record(
                System.nanoTime() - start, TimeUnit.NANOSECONDS);
        }
    }
}
```

**Exact scope of these metrics:**

- `jms.business.handled{result="success"}` means the **business method returned normally**; it **does not prove the JMS Session committed its ACK**, because the container normally commits after the callback returns.
- `jms.business.handled{result="failure"}` counts exceptions caught and rethrown; it does not count failures outside the callback such as connection drops or container startup errors.
- `jms.business.processing` measures **handler latency** with a monotonic clock, not total queue wait time from producer to consumer.
- `billingTxListenerFactory` must be a listener container factory configured with `sessionTransacted=true` or a matching JMS transaction manager. That is a project configuration prerequisite, not something the metric code creates.
- `BillingService.applyOnce` is an illustrative business API requiring idempotency/inbox support. Never use business metrics to replace DB transaction auditing.

### 10.3. Querying p95 histogram

With the Micrometer Prometheus registry, a histogram-enabled Timer exports seconds buckets normalized similarly to `jms_business_processing_seconds_bucket`. **Verify exact names at `/actuator/prometheus`**:

```promql
histogram_quantile(
  0.95,
  sum by (le, destination) (
    rate(jms_business_processing_seconds_bucket[5m])
  )
)
```

Do not infer end-to-end business p95 from this expression: the histogram covers only the callback. For **end-to-end latency**, instrument acceptance time at the broker/app boundary and DB commit time; never treat clock differences across unsynchronized hosts as exact truth.

Use bounded-value labels like `destination` and `result`. **Never** add `eventId`, `invoiceId`, or payload content as tags: Prometheus is not a per-message tracing store. Use logs/tracing with correlation IDs for drill-down.

## 11. Building dashboards that answer operational questions

A per-broker and per-queue dashboard should include:

| Panel | Query/source | Question |
|---|---|---|
| **Scrape health** | `up` and scrape duration | Are broker/exporters sending telemetry? |
| **Queue backlog** | Gauge depth per broker/queue | Where are messages piling up? |
| **Enqueue vs. dequeue rate** | Two counter rates | Is ingress outpacing egress capacity? |
| **Backlog growth** | Enqueue rate − dequeue rate | Is the queue heading toward overload? |
| **In-flight vs. consumers** | InFlightCount + ConsumerCount | Are consumers connected yet failing to ACK? |
| **DLQ backlog & arrivals** | DLQ depth/received rate | Which queues are producing unprocessable errors? |
| **Store/memory/temp** | Usage ratio/% + free disk | How soon will resource limits be hit? |
| **Handler success/failure** | Micrometer counters | Are business commits advancing? |
| **p95 handler/business latency** | Histogram Timer | Which layer is breaching latency SLOs? |
| **Deploy/failover timeline** | Annotations, process uptime | Do infra changes correlate with spikes? |

Include filters for `environment`, `broker`, `queue`, and `service`. Avoid dashboards showing only cluster-wide sums, as an intermediate broker can hold a backlog while the origin broker appears empty.

### 11.1. Queries must understand “no data”

When a queue metric disappears, there are at least three possibilities:

1. The queue truly was not created yet or was deleted.
2. Exporter patterns missed the ObjectName, or the metric was filtered out.
3. The exporter, broker, or Prometheus scrape failed.

**Never blindly tack on `or vector(0)`** to turn every “no data” case into queue depth 0; doing so hides telemetry outages. Dashboards need an `up` panel and “metric expected but absent” checks.

### 11.2. Forecast cautiously from current rates without guaranteeing

If a queue grows by 50 msg/s and has capacity for 100,000 more messages, division yields **~2,000 seconds** before hitting that cap *if the rate stays constant*. That is only an estimate because message sizes, disk paging, retries, traffic bursts, and consumer throughput change. When alerting on disk exhaustion, pair byte store usage and byte growth rate rather than counting messages alone.

## 12. Testing that pipelines, rules, and alerts actually work

### 12.1. Pre-rollout configuration checks

```bash
# Validate syntax and config loadability only.
promtool check config /etc/prometheus/prometheus.yml

# Validate alert and recording rule files.
promtool check rules /etc/prometheus/rules/activemq-alerts.yml

# Verify metrics are actually exposed for scraping.
curl --fail http://classic-a:9404/metrics
curl --fail http://artemis-a:8161/metrics
curl --fail http://checkout-app:8080/actuator/prometheus
```

These commands are **operational instructions**, not executed by this guide. `promtool check` catches syntax/rule errors, **not** miscalibrated thresholds or label mismatches in runtime behavior. Test queries directly in Prometheus and run alert integration tests.

### 12.2. Controlled drill matrix

| Test case | How to simulate in staging | What must be observed |
|---|---|---|
| **Exporter down** | Disable scrape endpoint without stopping broker if possible | `up=0`; telemetry-loss alert fires, not mistaken for empty queue |
| **Broker down** | Stop test broker | Target down + JMS probe fails, distinct from exporter-only outage |
| **Backlog growing** | Producer faster than consumer for a window | Depth and enqueue−dequeue rate climb; alert fires only after `for` |
| **No consumers** | Stop consumers on test queue while keeping producer running | ConsumerCount hits 0, depth crosses threshold, alert fires |
| **Slow consumers** | Throttle business processing throughput | In-flight/age rise, p95 handler rises, dequeue drops |
| **DLQ** | Send test poison message with dedicated retry/DLQ policy | DLQ count rises, alert routes to owning team |
| **Store pressure** | Cross a safe test limit (never fill real disk) | Usage metric and alert match; producer flow control may engage |
| **Counter reset** | Restart test broker | `rate` does not produce sustained false spikes |
| **Queue removed** | Delete test queue per permissions and procedure | Metric series disappears; dashboard does not falsely render 0 |
| **Rule severity/routing** | Trigger a valid test alert | Alertmanager routes to right team, grouping/silences work |
| **Artemis HA failover** | Switch active node in lab | Target/role series switches without double-counting standby |
| **Multi-broker** | Stall backlog on broker B | Per-broker dashboard catches it without being masked by A/C totals |

**With metrics from multi-broker topologies**, one event can traverse multiple nodes. Measuring **unique** event counts must rely on business event IDs or a business ledger, never by summing `EnqueueCount` across the cluster.

### 12.3. Confirming alerts go beyond “valid PromQL”

An alert meets standards when:

1. Source metrics exist with verified units and labels.
2. The expression enters **pending** when the condition begins.
3. After `for`, the alert transitions to **firing**.
4. Alertmanager routes to the right receiver/team without infinite notification loops.
5. A runbook names the on-call owner, prioritized hypotheses, and safe actions.
6. Upon recovery, the alert transitions to **resolved** within a reasonable window.
7. No significant false positives fire during idle queues, planned deploys, standby backups, or single transient scrape drops.

## 13. Common mistakes that break monitoring

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `up=1` as full broker health | Broker stays alive while queue backlog grows unbounded | Pair queue + business SLIs |
| Treating `DequeueCount` as DB commit | Dashboard reports green while business logic fails outside the broker | Add business commit metrics |
| Using `rate` on queue depth gauges | Meaningless or noisy numbers | Read gauges directly; apply `rate` to event counters |
| Using one queue size threshold for all queues | Frequent false alarms or missed SLOs | Tune per workload and message age |
| Summing enqueues across a Network of Brokers | Same event counted at every hop | Monitor per broker; use eventId for uniqueness |
| Adding `eventId` to Prometheus labels | Cardinality/TSDB explosion | Keep IDs in logs/traces |
| Exporting every MBean indiscriminately | Heavy overhead, noisy data | Allowlist metrics and destination labels |
| Treating missing exporter as empty queue | Masks telemetry outage | Monitor `up`, absent series, and monitoring self-checks |
| Scraping `/metrics` without Artemis plugin installed | 404/empty target, false broker state | Verify JAR, web server, and plugin/version |
| Alerting immediately on minor depth bumps | Alert fatigue during normal bursts | Use `for`, growth rates, and business SLOs |
| DLQ alert with no triage workflow | Alerts fire repeatedly with no action | Define runbooks, owners, and poison classification |
| Testing only YAML syntax without firing tests | Rules look clean yet never page on-call | Integration-test Alertmanager receivers |
| Unauthenticated public metrics ports | Leaks internal topology and workloads | Enforce private networks/TLS/auth at boundaries |

## 14. Checklist and exercises

### Implementation checklist

- [ ] Metrics classified properly as gauges/counters/histograms with units and resets checked.
- [ ] Classic JMX and exporter running; `/metrics` emits expected queue series.
- [ ] Artemis plugin or JMX exporter compatible with broker version; endpoint verified.
- [ ] Prometheus scrapes both brokers **and** business applications.
- [ ] Per-`broker + queue` dashboards distinguish in-flight, pending, and DLQ.
- [ ] No unbounded label cardinality; dynamic queue names controlled.
- [ ] PromQL applies `rate` properly to counters without per-hop double-counting.
- [ ] Alerts include SLO-aligned thresholds, `for` windows, and concrete owners/runbooks.
- [ ] Tested missing metrics, broker down, growing backlog, DLQs, and failovers.
- [ ] Prometheus/Alertmanager access control, retention, and backups operated as critical infra.

### Applied questions

1. Producers send 180 msg/s while consumers ACK 120 msg/s for 10 minutes. How much does backlog grow assuming no expiry/purge? Which metrics measure both rates?
2. A queue shows `ConsumerCount=4`, `InFlightCount=1000`, yet dequeue rate ≈ 0. Name at least three causes to inspect before adding more consumers.
3. Why does `rate(QueueSize[5m])` not equal `rate(EnqueueCount[5m]) - rate(DequeueCount[5m])`?
4. One event travels A→B→C in a Classic Network of Brokers. Why shouldn't you sum all `EnqueueCount` values to count new orders?
5. An Artemis target reports `up=1` yet emits no queue metrics. Is concluding “queue is empty” valid? What should you check?
6. A message lands in `ActiveMQ.DLQ`. Does a rising DLQ count prove permanent business errors? How should you classify them?
7. Design an alert detecting queue backlog growing >20 msg/s with depth >2,000 for 10 minutes; explain `and on(broker,queue)` and `for`.
8. A listener records a success metric before container JMS commit. If the JMS commit fails and the message redelivers, can the success metric overcount? How do you measure business commits accurately?
9. Queues named by `userId` create hundreds of thousands of destinations. How does this harm JMX Exporter/Prometheus, and how do you control cardinality?
10. How would you verify an alert pipeline end-to-end from PromQL → firing → Alertmanager → on-call → resolved?

## 15. References

- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/): gauges, counters, histograms, and semantics of each type.
- [Prometheus — Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/): PromQL vector matching and querying basics.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expressions, `for`, labels, and annotations.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing and normalizing shared queries.
- [Prometheus JMX Exporter](https://prometheus.github.io/jmx_exporter/): Java agent, rule configuration, and converting JMX metrics to Prometheus.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): grouping, routing, silences, and receivers.
- [ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): broker/destination MBeans.
- [ActiveMQ Artemis — Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html): metrics plugin, JVM/broker/queue metrics.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Actuator, and Prometheus registry.

**Key takeaway:** Monitoring ActiveMQ is more than scraping one port and graphing queue size. You must **verify metric semantics for your exact Classic/Artemis version**, combine **broker enqueue/dequeue/backlog** with **business success and latency**, and design alerts around **sustained symptoms, SLOs, clear ownership, and actionable runbooks**. When metrics vanish, alert on **loss of observability** rather than reporting “queue = 0”; when the broker is healthy yet business work slows down, dashboards and alerts must catch it before the backlog turns into a storage outage.
