# Alerting on Backlog, Lost Consumers, Resource Alarms, and Poison Messages

In a system built with **RabbitMQ and Spring AMQP**, producers may keep calling `RabbitTemplate.convertAndSend()` with no obvious error while events sit waiting far too long in a queue. Another application may have `@RabbitListener` configured properly, yet consumers vanish after a network blip. At other times RabbitMQ actively blocks publishers due to memory or disk pressure, or a single malformed message is redelivered thousands of times and drags down the entire business pipeline.

**Observability** must answer not only "is the broker running?", but also "where were messages sent, is anyone processing them, is work making progress, is the broker applying backpressure, and do failed messages have a safe place for investigation?". In the **Observability** chapter of the **SPRING_AMQP** module, this lesson builds a strategy for **alerting on backlogs, lost consumers, resource alarms, and poison messages**, connecting exchange–queue–binding topology, publisher confirms/returns, consumer ACKs, retries, dead-lettering, transactions, and idempotency.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `messages_ready`, `messages_unacknowledged`, total queue depth, delivery/ACK rates, redeliveries, and message age.
2. Set backlog thresholds based on **SLOs, growth rate, drain capacity, and business age**, not absolute queue depth alone.
3. Detect missing consumers, registered consumers that stopped ACKing, and consumers stalled on databases or downstream services.
4. Explain RabbitMQ memory alarms and disk alarms, including cluster-wide publisher-blocking effects.
5. Classify poison messages, transient errors, and duplicate deliveries; understand `x-death`, quorum delivery limits, and DLQs.
6. Use bounded Spring AMQP retries, post-commit ACKs, and idempotent consumers to prevent retry storms and duplicate side effects.
7. Write PromQL rules, design severities, alert grouping, and runbooks for all four incident classes.
8. Test alerts with failure injection, including when **metrics disappear** because an exporter fails.

## 2. Four Incident Classes and Easily Confused Symptoms

| Class | Common symptoms | Business risk | First question |
| --- | --- | --- | --- |
| **Backlog** | Queue ready and event age rise | Slow processing, missed deadlines | Is publish rate exceeding commit/ACK rate? |
| **Lost consumer** | Consumer count=0, or ACKs stop even though count>0 | Nobody is processing messages | Are listeners registered and making progress? |
| **Resource alarm** | Memory/disk alarm, blocked publishers, confirm timeouts | Many producers hit backpressure, outbox piles up | Which resource is exhausted on the broker, and on which node? |
| **Poison message** | Same ID fails repeatedly, redeliveries/DLQ rise | Retry storm, valid messages delayed | Is the error transient or unrecoverable? |

Causes can cascade into each other:

~~~mermaid
flowchart LR
    P["RabbitTemplate / producer"] --> E["Exchange and binding"]
    E --> Q["Work queue"]
    Q --> C["@RabbitListener"]
    C --> DB["Business DB"]
    C -. "Reject/retry" .-> R["DLX / DLQ"]
    C -. "Lost consumer" .-> A1["Ready rises"]
    A1 -. "Backlog too large" .-> A2["Memory/disk pressure"]
    A2 -. "Broker blocks publish" .-> P
    R -. "Poison rises" .-> A3["DLQ alert"]
~~~

Do not create a single generic "RabbitMQ error" alert. A single consumer outage can simultaneously trigger backlog growth, slow processing, and DLQ growth. Alerts must help on-call engineers see **root cause and impact**, rather than firing duplicate pages.

## 3. Metric Sources and Measurement Scope

The system needs at least **two observability layers**:

- **Broker:** queue ready/unacked, consumer count, publish/delivery/ACK/redelivery rates, connections/channels, memory/disk alarms.
- **Application:** publisher confirms/returns, outbox pending, handler success/failure, DB commit duration, business event age, and duplicates skipped.

The broker cannot verify whether an external database transaction committed. Conversely, an uninvoked consumer cannot tell whether a producer published to the wrong exchange or was blocked. End-to-end tracing requires `eventId`, vhost, queue, routing key, and structured logs.

### 3.1. RabbitMQ Prometheus and Management API

RabbitMQ provides the `rabbitmq_prometheus` plugin, typically listening on port **15692**, alongside `rabbitmq_management` for the UI/HTTP API. Three scrape patterns are common:

| Endpoint | Scope | Note |
| --- | --- | --- |
| `/metrics` | Aggregated by metric name by default | Low cost, but lacks per-queue labels by default |
| `/metrics/per-object` | Per-object metrics across many object types | Can create huge payloads and overhead when queues/channels are numerous |
| `/metrics/detailed` | Only requested metric families | Ideal for selectively fetching queue coarse, consumer count, and delivery metrics |

Example Prometheus scrape config for per-queue metrics:

~~~yaml
scrape_configs:
  - job_name: rabbitmq-detailed
    scrape_interval: 15s
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_consumer_count
        - queue_delivery_metrics
    static_configs:
      - targets:
          - rabbit-1.internal:15692
          - rabbit-2.internal:15692
          - rabbit-3.internal:15692
~~~

Configure TLS/access control and proper service discovery; never expose metrics endpoints to the Internet. When per-queue metrics are needed, **never assume** aggregated `/metrics` provides enough dimensions for alerts scoped by `queue` and `vhost`.

### 3.2. Key Metrics

Examples from `/metrics/detailed`:

| Metric | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Messages waiting to be delivered |
| `rabbitmq_detailed_queue_messages_unacked` | Messages delivered but not yet ACKed |
| `rabbitmq_detailed_queue_messages` | Total ready + unacked |
| `rabbitmq_detailed_queue_consumers` | Consumers registered on the queue |
| `rabbitmq_detailed_queue_messages_acked_total` | Total messages ACKed |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Total redelivered deliveries |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Total messages delivered to consumers in manual ACK mode |
| `rabbitmq_detailed_queue_head_message_timestamp` | Timestamp of the head-of-queue message, when collected via `queue_metrics` |
| `rabbitmq_detailed_queue_messages_ready_bytes` | Byte size of ready messages in `queue_metrics` |

`...queue_head_message_timestamp` and `...messages_ready_bytes` are not included in the three basic families above; add `queue_metrics` only when genuinely needed. Weigh the cost, as detailed families can be expensive on clusters with many queues.

Exporter metric names and labels vary by version and configuration. Verify live output before writing PromQL. When aggregating cluster-wide, avoid double-counting **cluster-wide** stats across every node.

### 3.3. RabbitMQ Management API

The Management API exposes queue fields such as:

~~~text
messages                = messages_ready + messages_unacknowledged
messages_ready          = count waiting for delivery
messages_unacknowledged = count delivered but not yet ACKed
consumers               = registered consumer count
~~~

The Nodes API exposes investigative fields such as `mem_used`, `mem_limit`, `mem_alarm`, `disk_free`, `disk_free_limit`, and `disk_free_alarm` depending on endpoint/version. Management UI is handy for live inspection, not as a substitute for long-term metrics retention and alerting.

## 4. Backlog: Ready Differs from Unacked

Suppose we have three queues:

| Queue | Ready | Unacked | Total | Assessment |
| --- | ---: | ---: | ---: | --- |
| A | 9.000 | 0 | 9.000 | Waiting data; possibly consumer=0 |
| B | 100 | 2.000 | 2.100 | Consumers pulled many messages and may be stuck before ACK |
| C | 0 | 0 | 0 | Empty queue; does not guarantee producers routed properly |

Looking only at `messages_ready`, case B looks healthy while many transactions are actually hung. Looking only at total queue depth hides whether consumers are missing or downstream processing is slow.

### 4.1. How Depth Changes with Traffic

An estimation model:

\[
\frac{dB}{dt}\approx\lambda-\mu
\]

Where `B` is backlog, `λ` is the arrival rate into the queue, and `μ` is the successful completion rate leaving the queue. For example, if producers send `1.200 messages/s` and consumers ACK `900 messages/s`, the queue grows net by roughly **300 messages/s**, or **18.000 messages/minute**.

Note: this is a simplified approximation. Requeues, rejects, TTL, DLX, transactions, and queue types can cause counters to diverge from the model. A high delivery rate is not **business throughput** if one poison message is redelivered nonstop.

### 4.2. Backlog Drain Time

If producer and consumer rates are steady and `μ>λ`:

\[
T_{\mathrm{drain}}\approx\frac{B}{\mu-\lambda}
\]

For instance, with `12.000` ready messages, `200/s` ingress, and `400/s` consumer processing, ideal drain time is around **60 seconds**. When `μ≤λ`, the queue will never drain while load stays constant.

Choose thresholds based on **SLOs and actual drain speed**, not raw message counts alone. An analytics queue may tolerate 100.000 messages waiting for a batch window, whereas a payment queue with 100 messages waiting 10 minutes may already breach business SLAs.

### 4.3. Tracking Event Age

Queue depth can drop while the oldest event still finishes too slowly. Measure:

- **Head-of-queue age** if your broker/exporter supports the metric.
- **Business event age**: from `occurredAt`/outbox write time to consumer DB commit.
- **Time to first successful commit** after consumer recovery.
- **Oldest unprocessed event** in durable storage, such as an outbox or pending table.

Producer and consumer clocks must be synchronized; a negative event age indicates clock skew or mismatched timestamp sources. Never vaguely substitute broker timestamps for business timestamps.

## 5. Choosing Backlog Thresholds by Queue Type

| Queue type | Appropriate criteria | What to avoid |
| --- | --- | --- |
| Critical payments/commands | Strict event age and ACK/commit latency | Using huge depth thresholds like analytics |
| Notifications | Ready count and multi-minute backlog growth | Paging on-call for a few-second burst |
| Batch analytics | Drain time before deadline, storage capacity | Treating every large queue as an incident |
| Delay retry queue | Waiting count, age, and retry budget | Treating zero direct consumers as an outage |
| Terminal DLQ | Newly arriving count and untriaged message age | Treating zero DLQ consumers as lost consumers |

You can tier alerts as:

- **Warning** when backlog grows steadily or exceeds baseline.
- **Critical** when business age breaches SLO, commits halt, or the queue nears resource limits.
- **Info** for expected bursts draining on schedule.

Tune thresholds from p95/p99 traffic, message sizes, consumer counts, and downstream capacity; never copy identical thresholds across every queue.

## 6. Illustrative PromQL for Backlogs

Assume `/metrics/detailed` exports metrics for `vhost="/orders"` and `queue="orders.work.queue"`.

### 6.1. Ready Sustained Above Threshold

~~~yaml
groups:
  - name: rabbitmq-queue-alerts
    rules:
      - alert: RabbitMQQueueBacklogHigh
        expr: |
          rabbitmq_detailed_queue_messages_ready{
            vhost="/orders",queue="orders.work.queue"
          } > 2000
        for: 5m
        labels:
          severity: warning
          service: orders
        annotations:
          summary: "High ready backlog on orders.work.queue"
          description: "Check consumers, ACK rate, and event age."
~~~

`for: 5m` suppresses brief bursts; for latency-sensitive transaction queues, pick the window from real SLOs. If the metric vanishes, comparisons return no series; pair with separate telemetry-health alerts.

### 6.2. Rising Backlog Trend

~~~promql
deriv(
  rabbitmq_detailed_queue_messages_ready{
    vhost="/orders",queue="orders.work.queue"
  }[10m]
) > 2
~~~

`deriv()` computes the per-second slope of a gauge. This checks whether backlog is trending upward by more than ~2 messages/s over 10 minutes—not the exact publish rate.

### 6.3. Ready Messages Present with Zero ACKs

~~~promql
(
  rabbitmq_detailed_queue_messages_ready{
    vhost="/orders",queue="orders.work.queue"
  } > 0
)
and on (vhost,queue)
(
  rate(
    rabbitmq_detailed_queue_messages_acked_total{
      vhost="/orders",queue="orders.work.queue"
    }[5m]
  ) == 0
)
~~~

This signals **zero ACK progress** over the window without identifying the cause on its own. If the queue uses no-ack consumers or metrics aren't scraped, choose a different signal. For critical flows, pair with the app's **DB commit** timer/metric instead of relying only on broker ACKs.

## 7. Lost Consumers: Unregistered vs. Not Making Progress

"Lost consumer" can mean:

1. **Consumer count == 0**: no consumers are registered on the queue at the broker.
2. **Consumer count > 0 yet ACKs/commits stopped**: listeners may be stuck on DB locks, HTTP timeouts, deadlocks, or huge batches.
3. **Consumers registered but inactive**: on Single Active Consumer (SAC) queues, standbys register while only one active consumer receives deliveries.

### 7.1. Consumer Count == 0

Common causes:

- Pod crashed or OOMKilled and has not been rescheduled yet.
- Listener container failed startup due to misconfig, missing queue, or missing `read` permission.
- Credential rotation or TLS failure prevented `CachingConnectionFactory` from reconnecting.
- Queue was deleted/renamed, or listener points to the wrong vhost/broker.
- `@RabbitListener` references the wrong `containerFactory` in a multi-broker setup.
- Application is undergoing planned maintenance.

Example alert for a work queue requiring continuous consumers:

~~~yaml
- alert: RabbitMQConsumerMissing
  expr: |
    rabbitmq_detailed_queue_consumers{
      vhost="/orders",queue="orders.work.queue"
    } == 0
  for: 2m
  labels:
    severity: critical
    service: orders
  annotations:
    summary: "No registered consumers for orders.work.queue"
    description: "Check pods, listener, authentication, vhost, and queue."
~~~

Do not apply this rule blindly to every queue: DLQs awaiting triage or delay-retry queues **intentionally** have no active consumers.

### 7.2. Consumer Count > 0 Yet Nothing Processes

Example:

~~~text
queue=orders.work.queue
ready=5,000
unacked=100
consumers=5
ack_rate=0/s
~~~

All consumers may have received messages and blocked on database locks, timeouts, or thread-pool exhaustion. Once prefetch is full, the broker stops delivering more messages to them.

Your runbook should inspect simultaneously:

- Consumer registration and `messages_unacked`.
- Prefetch, concurrency, batch size, and acknowledgment mode.
- Handler duration p95/p99, active threads, and DB connection pool.
- Downstream HTTP/JDBC errors, retry advice, DLQ, and redeliveries.
- Whether the listener spawns async tasks and returns early.

**Adding more consumers will not fix** a DB lock or downstream outage; it can overload dependent resources even further.

### 7.3. Single Active Consumer Differs from Standard Load Sharing

If a queue has `x-single-active-consumer=true`, the broker picks only **one active consumer** even when registered consumers exceed 1. Thus `consumers=3` does not mean 3 workers process in parallel. Adding standby pods will not raise SAC queue throughput either.

If ordering is required only per `orderId`, partition across multiple queues by a stable key, each with SAC. Then track metrics/alerts per partition, ensure identical keys route to the same queue, and plan partition-count changes carefully.

### 7.4. Alerting When Telemetry Vanishes

A `consumers == 0` rule **will not fire** if the queue is deleted, the exporter stops, or scrapes fail because **the series no longer exists**. Add:

~~~yaml
- alert: RabbitMQCriticalQueueMetricAbsent
  expr: |
    absent(
      rabbitmq_detailed_queue_consumers{
        vhost="/orders",queue="orders.work.queue"
      }
    )
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "Consumer metric missing for critical work queue"
    description: "Check queue, Prometheus target, and RabbitMQ exporter."
~~~

Also alert on `up == 0` for expected scrape targets. **An absent metric does not prove the queue was deleted**: the queue leader might have moved nodes, labels changed, or the scrape endpoint shifted. Inspect the broker/vhost directly before concluding.

## 8. Resource Alarms: RabbitMQ Actively Applies Backpressure

RabbitMQ has two critical resource-protection mechanisms:

- **Memory alarm** when a node exceeds its memory watermark.
- **Disk alarm** when free disk falls below its minimum limit.

When an alarm triggers, RabbitMQ **blocks publishing connections** by stopping reads from publishers, creating TCP backpressure. **Consume-only** connections normally continue receiving deliveries and ACKing to relieve pressure. In a RabbitMQ cluster, one node's alarm can affect **the entire cluster**.

**A resource alarm does not mean the broker died.** The app may still show an open TCP connection while publishers block or time out. On connections that both publish and consume, this symptom is harder to untangle; when architecture allows, use separate connections for publishers and consumers.

~~~mermaid
sequenceDiagram
    participant P as RabbitTemplate
    participant B as RabbitMQ broker
    participant C as @RabbitListener

    P->>B: Continuous publishing
    Note over B: Memory or disk exceeds watermark
    B-->>P: connection.blocked / TCP backpressure
    Note over P: Slow confirms, timeouts, or blocked publish
    B->>C: Continues delivering queued messages
    C-->>B: ACK after business commit
    Note over B: Resources recover
    B-->>P: connection.unblocked / publishing resumes
~~~

### 8.1. Memory Alarm

Check:

- Actual `mem_used` and memory watermark/`mem_limit`.
- Memory used by queue processes, connections/channels, runtime, and plugins.
- Ready/unacked queue **bytes**, not just message counts.
- Excessive prefetch/concurrency holding many unacked messages.
- Container memory limits, host memory, and OOM logs.

Never blindly raise the memory watermark just to silence alerts: that can push RabbitMQ into an OOM crash. First investigate memory consumers, outlier payloads, queue backlogs, publish rates, and resource limits.

### 8.2. Disk Alarm

Check:

- `disk_free` and `disk_free_limit` on the node.
- The volume storing RabbitMQ data, filesystem capacity, and retention policies.
- Persistent messages, queue/stream retention, quorum logs, and DLQs.
- Disk growth rate compared to valid drain/compaction/cleanup rates.
- OS-level disk and inode warnings.

Never **purge a production work queue** or delete a DLQ merely to free disk space—that destroys unprocessed business data. Prioritize throttling upstream traffic, adding capacity, and executing approved data-retention cleanup.

### 8.3. Checking Directly on the Broker

Diagnostic commands on an authorized host/node:

~~~sh
rabbitmq-diagnostics alarms
rabbitmq-diagnostics memory_breakdown
rabbitmq-diagnostics status
~~~

The Management API provides fields like `mem_alarm`, `disk_free_alarm`, `mem_used`, `mem_limit`, `disk_free`, and `disk_free_limit` depending on endpoint/version. If your metrics stack lacks a desired alarm gauge, normalize a metric from the API or a custom exporter.

Example of an **operator-defined custom metric**, **not** a built-in default metric:

~~~text
app_rabbitmq_resource_alarm_active{
  broker="orders",node="rabbit-1",kind="memory"
} 1

app_rabbitmq_resource_alarm_active{
  broker="orders",node="rabbit-1",kind="disk"
} 0
~~~

Correspondingly, an alert might look like:

~~~yaml
- alert: RabbitMQResourceAlarmActive
  expr: app_rabbitmq_resource_alarm_active == 1
  for: 1m
  labels:
    severity: critical
  annotations:
    summary: "RabbitMQ resource alarm on {{ $labels.node }}"
    description: "Check memory/disk, cluster, and blocked publishers."
~~~

`app_rabbitmq_resource_alarm_active` here requires a collector supplying reliable live data. Do not copy this rule verbatim if your stack does not export that metric.

## 9. Resource Alarms and Publisher Confirmations

When the broker blocks publishes:

1. `RabbitTemplate` may block, throw an exception, or time out depending on client/transport settings.
2. In-flight publishes **stop receiving publisher confirms**.
3. Producers cannot know for sure whether the broker accepted a message if the connection drops mid-flight.
4. The outbox can accumulate unconfirmed events.
5. Consumers can continue receiving and ACKing if they have independent connections and resources.

Protective measures:

- Enable `publisher-confirm-type: correlated` where applicable in Spring AMQP.
- Enable `publisher-returns` and `mandatory` to detect unroutable publishes.
- Keep source events in a **transactional outbox** until publish/routing confirmation arrives.
- Retry with backoff, **keep the exact `eventId`**, and avoid tight spin loops while an alarm is active.
- Monitor confirm latency, confirm timeouts, publisher returns, outbox pending age, and blocked-connection state.

**Never open hundreds of new connections to bypass publisher blocking.** Blocking is deliberate backpressure protecting the broker. Fix the underlying resource constraint, slow down producers, and let consumers drain.

## 10. Poison Messages and Requeue Loops

A **poison message** is one that fails repeatedly every time it is processed, for example:

- Malformed JSON or incompatible schema version.
- Missing required fields or invalid data.
- Business invariant violation that retries cannot cure.
- Deterministic code bug triggered by specific data.
- Event arriving out of order without required prerequisites/versions.
- Transient downstream failure misclassified as permanent, or vice versa.

If a handler throws and the broker immediately requeues, the exact same message can spin at extreme speed:

~~~mermaid
flowchart LR
    Q["Work queue"] --> L["@RabbitListener"]
    L --> D{"Processed successfully?"}
    D -->|"Yes"| ACK["ACK"]
    D -->|"No and requeue"| Q
    D -->|"Retry budget exhausted"| X["Reject without requeue"]
    X --> DLX["DLX"]
    DLX --> DLQ["Terminal DLQ"]
~~~

Symptoms:

- Same `eventId` appearing repeatedly in logs with identical exceptions.
- `messages_redelivered_total` climbing fast.
- High delivery rate yet low business commit rate.
- Rising consumer CPU/logs while valid messages stall behind it.
- Growing DLQ once configured retry budgets exhaust.

**Do not assume every redelivery is a poison message.** A consumer may commit to the DB and crash before ACKing, causing the broker to redeliver a completely valid message. Separate true recurring errors from duplicates safely handled by idempotency.

### 10.1. Classify Before Choosing a Retry Policy

| Scenario | Appropriate policy |
| --- | --- |
| Transient DB unavailability | Retry with bounded exponential backoff |
| Downstream HTTP 429 | Delay retries to avoid overloading the dependency |
| Unparseable JSON / schema | Do not requeue infinitely; quarantine/DLQ for investigation |
| Already-processed event | Skip side effects and acknowledge success |
| Out-of-order version | Version guard and bounded wait/gap workflow |
| Consumer killed by infra crash | Connection recovery, redelivery, and idempotency |

### 10.2. `redelivered`, `x-death`, and `x-delivery-count`

- **Redelivered flag:** indicates a prior delivery occurred, not a count of business handler failures.
- **`x-death`:** records RabbitMQ **dead-lettering** history, not how many times Spring Retry retried inside a single listener invocation.
- **`x-delivery-count`:** provided by **quorum queues** in supported setups for delivery-limit tracking.

Important **RabbitMQ version** notes:

1. Since **RabbitMQ 4.0**, quorum queues enforce a **default delivery limit of 20** unless configured otherwise.
2. Before **4.3**, some requeue operations such as `basic.nack` contributed toward that limit.
3. Since **RabbitMQ 4.3**, `basic.nack` no longer counts as a **failed delivery** in `delivery-count`; `basic.reject` and other failure modes behave differently. `x-acquired-count` can show how many times a message was acquired by consumers.
4. Thus on **4.3**, a `basic.nack(requeue=true)` loop can continue **without advancing `delivery-count` to the limit**.

Once the delivery limit is exceeded, messages are **dropped** or dead-lettered if a valid DLX is configured. **Never rely solely on quorum delivery limits to stop every retry loop**; design application retry budgets, terminal DLQs, and test against your exact broker version.

### 10.3. A DLQ Is Not an Error-Fixing Switch

A DLQ holds messages for investigation, but fails to protect you if:

- The DLX does not exist, or bindings/dead-letter routing keys are wrong.
- The target queue was deleted, is non-durable, or fails permissions/topology.
- DLX TTL/retry policies loop messages right back to the source queue.
- Messages get dropped at the delivery limit without a DLQ route.
- Operators purge the DLQ before triaging failures.

A sound design uses a **terminal DLQ**, alerts on new arrivals, and follows a replay runbook preserving stable `eventId`s.

## 11. Measuring Poison Messages and Business Progress via Application Metrics

Broker metrics cannot tell which event violated an invariant. Add application metrics:

| Example metric | Meaning |
| --- | --- |
| `app_amqp_handler_completed_total` | Successful handling after commit |
| `app_amqp_handler_failed_total` | Failures grouped by small, stable error classes |
| `app_amqp_handler_duration_seconds` | Handler execution time |
| `app_amqp_event_age_seconds` | From event creation to commit |
| `app_amqp_duplicate_suppressed_total` | Duplicates blocked by idempotency |
| `app_amqp_retry_attempts_total` | Retries observed by the application |
| `app_outbox_pending_events` | Source events not yet confirmed published |

Names starting with `app_` are **illustrative conventions**, not guaranteed built-in RabbitMQ/Spring Boot metrics.

### 11.1. Good vs. Bad Labels

Never put `eventId` or raw exception messages into Prometheus labels because cardinality explodes unboundedly:

~~~text
# Avoid:
app_amqp_handler_failed_total{
  eventId="different-UUID-every-time",exception="SQL timeout at ... "
}

# Prefer:
app_amqp_handler_failed_total{
  service="orders",queue="orders.work.queue",errorClass="db_timeout"
}
~~~

Put `eventId` into **structured logs/traces** along with queue, message ID, routing key, attempt type, and transaction result. Never log passwords, tokens, or payloads containing sensitive data.

## 12. Correlating Alerts, Root Causes, and SLOs

A single consumer crash can simultaneously trigger:

- `RabbitMQConsumerMissing`.
- `RabbitMQQueueBacklogHigh`.
- `RabbitMQNoAckProgress`.
- `EventAgeSloBreached`.

Use Alertmanager grouping by `service`/`queue`/`broker` plus controlled inhibition rules so on-call is not paged four times for one root cause. Still, never suppress resource alarms or critical DLQ alerts if separate action is required.

| Alert | Suggested severity | Owner |
| --- | --- | --- |
| Resource alarm active | Critical | Platform/RabbitMQ on-call with service owner |
| Critical work queue consumer=0 | Critical | Service on-call |
| Event age breaches SLO | Critical | Service owner and affected downstream |
| Backlog rising before SLO breach | Warning | Service owner investigates early |
| New messages in DLQ | Warning/Critical by business domain | Service owner, data owner |
| Redeliveries rising while commits stay healthy | Warning | Check crashes/lost ACKs |
| Scrape lost | Monitoring critical | Monitoring/Platform on-call |

Evaluation order when multiple alerts fire at once: **broker alarms → telemetry health → consumer state → progress rate → DLQ/poison → outbox/routing → business SLO**. Never glance only at queue depth and blindly scale consumers.

## 13. Spring AMQP Example: Pipeline with DLQ and Bounded Retry

Meaningful alerts start with a **reliable processing pipeline**. The example below uses durable RabbitMQ exchange/queues, bindings, a terminal DLQ, bounded listener retries, and post-commit ACKs.

### 13.1. Topology for Work Queue and Terminal DLQ

~~~java
package com.example.rabbitmq.observability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {

    public static final String EXCHANGE = "orders.events.exchange";
    public static final String ROUTING_KEY = "order.changed";
    public static final String QUEUE = "orders.work.queue";

    public static final String DLX = "orders.events.dlx";
    public static final String DEAD_ROUTING_KEY = "order.failed";
    public static final String DLQ = "orders.work.dlq";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_ROUTING_KEY)
                .build();
    }

    @Bean
    Binding ordersBinding() {
        return BindingBuilder.bind(ordersQueue())
                .to(ordersExchange())
                .with(ROUTING_KEY);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersDlq() {
        // No DLX routing back to work queue: terminal DLQ.
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersDlqBinding() {
        return BindingBuilder.bind(ordersDlq())
                .to(ordersDlx())
                .with(DEAD_ROUTING_KEY);
    }
}
~~~

This topology handles **messages that reached the work queue** yet could not complete. It does **not** address events never published from the source DB; that requires an outbox. In production using quorum queues or policy-based DLX, verify queue types and live config. Never alter queue arguments on an existing queue without a migration plan.

### 13.2. Listener Container with Bounded Retry

~~~java
package com.example.rabbitmq.observability;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerConfiguration {

    @Bean
    Jackson2JsonMessageConverter rabbitJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean
    SimpleRabbitListenerContainerFactory observedListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter rabbitJsonConverter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(rabbitJsonConverter);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(500L, 2.0, 2_000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());

        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
~~~

`maxAttempts(3)` means **the initial attempt plus two retries** within one listener cycle—not three durable redeliveries across broker reconnects. `RejectAndDontRequeueRecoverer` rejects without requeuing once retries exhaust; with matching DLX/bindings, the message routes to the DLQ for investigation.

Also test errors occurring **before the listener method is invoked** (such as a JSON converter failing to deserialize the body). Default error handlers and fatal exception handling can route differently from service exceptions. Do not assume every error is retried three times.

### 13.3. DTO and Listener Committing Before ACK

~~~java
package com.example.rabbitmq.observability;

import java.time.Instant;
import java.util.UUID;

public record OrderChanged(
        UUID eventId,
        String orderId,
        long version,
        String status,
        Instant occurredAt
) {}
~~~

~~~java
package com.example.rabbitmq.observability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderChangedListener {

    private final ObservedOrderService service;

    public OrderChangedListener(ObservedOrderService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = OrderTopology.QUEUE,
            containerFactory = "observedListenerFactory")
    public void onMessage(OrderChanged event) {
        service.applyOnceAndRecord(event);
        // Return only after the business transaction commits.
    }
}
~~~

This uses `AcknowledgeMode.AUTO`: the container ACKs only after the listener succeeds. **Spring AMQP's AUTO is not the RabbitMQ Java client's unconditional auto-ack**. If the app dispatches work to a thread pool and returns immediately, the container can ACK before side effects complete.

### 13.4. Idempotency with a Unique Constraint

When the consumer DB commits but the ACK is lost, the broker can redeliver. An inbox marker must live inside **the same DB transaction** as the business update:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    version  BIGINT NOT NULL,
    status   VARCHAR(32) NOT NULL
);
~~~

Example service using PostgreSQL and `JdbcTemplate`:

~~~java
package com.example.rabbitmq.observability;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentOrderWriter {

    private final JdbcTemplate jdbc;

    public IdempotentOrderWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(OrderChanged event) {
        int inserted = jdbc.update("""
                INSERT INTO processed_events (consumer_name, event_id)
                VALUES (?, ?)
                ON CONFLICT DO NOTHING
                """, "order-projection", event.eventId());

        if (inserted == 0) {
            return false; // duplicate, side effect already completed previously
        }

        jdbc.update("""
                INSERT INTO order_projection(order_id, version, status)
                VALUES (?, ?, ?)
                ON CONFLICT (order_id) DO UPDATE
                  SET version = EXCLUDED.version,
                      status = EXCLUDED.status
                WHERE order_projection.version < EXCLUDED.version
                """,
                event.orderId(), event.version(), event.status());
        return true;
    }
}
~~~

`@Transactional` guarantees atomicity only when the inbox marker and projection share **the same database and transaction manager**. `IdempotentOrderWriter.applyOnce()` must be invoked through a Spring proxy so the transaction applies. Add missing-version handling if business rules require processing *every step* rather than latest-state projection.

### 13.5. What Should the Service Measure?

`ObservedOrderService` can invoke the writer and record:

- `app_amqp_handler_completed_total` after the writer returns/transaction commits.
- `app_amqp_duplicate_suppressed_total` if the writer returns `false`.
- `app_amqp_handler_failed_total` by fixed `errorClass` when an exception is thrown.
- `app_amqp_event_age_seconds` as commit time minus `occurredAt`.
- `app_amqp_handler_duration_seconds` for processing time.

Never put `eventId` or `orderId` into **metric labels** due to high cardinality. Keep them in structured logs and traces to trace individual events.

## 14. Producer: Observing Publishes Even Before Entering a Queue

If a queue shows `ready=0`, you still cannot conclude the producer is trouble-free. Messages may never have left the source DB, been sent to a nonexistent exchange, failed to route, or been blocked by a resource alarm.

In Spring Boot, you can enable:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Distinguish three kinds of evidence:

| Signal | Valid conclusion | What is NOT guaranteed |
| --- | --- | --- |
| `RabbitTemplate.convertAndSend()` did not throw | Client executed the send API call | Broker stored/routed it or consumer processed it |
| Publisher confirm ACK | Broker confirmed publish on producer → broker leg | Consumer committed DB |
| Publisher return as unroutable | Message could not route under mandatory flag | Topology fix / replay has finished |

When a connection drops before confirm, the outcome is **unknown**: the broker may or may not have persisted it. To prevent losing source events, persist them with the same `eventId` in a **transactional outbox**, mark published only after proper publish/routing confirmation, retry with a **stable ID**, and protect consumers with idempotency.

Metrics to add:

- `app_outbox_pending_events` and max outbox pending age.
- Publisher confirm ACK/NACK/timeouts by exchange/destination.
- Publisher returns/unroutable counts and channel/connection errors.
- Rate of source events created vs. broker-confirmed publishes.
- End-to-end duration from event creation to business commit.

Never assume backlog == 0 means healthy if the outbox keeps growing because RabbitMQ is blocking publishers.

## 15. Runbook: Steadily Growing Backlog

**Signals:** `ready` above baseline, positive slope, or rising event age.

Investigation order:

1. Identify exact broker, virtual host, queue, queue type, and service owner.
2. Check for **memory/disk resource alarms**; if active, fix resource pressure first.
3. Check consumer count/active state and handler commit rate.
4. Compare publish rate, ACK/commit rate, and backlog growth.
5. Inspect `unacked`, prefetch, concurrency, processing time, and DB/HTTP downstream.
6. Check for planned campaigns, cron jobs, imports, or expected traffic peaks.
7. Check redeliveries, retry loops, and DLQ so repeated redeliveries aren't mistaken for throughput.
8. Estimate drain time at current capacity against SLO deadlines.
9. Before scaling, verify downstream can handle extra load and ordering rules allow it.
10. Verify **event age returns to target**, not just that queue depth shrinks.

**Avoid:** purging queues, switching to no-ack to clear unacked, raising prefetch infinitely, or scaling consumers while the DB is choked.

## 16. Runbook: Lost Consumers or Consumers Not ACKing

**Signals:** `consumers=0` or `consumers>0` with stalled ACKs/commits.

1. Verify scrape targets are alive; `absent` differs from `0`.
2. Confirm the queue exists on the right vhost/broker.
3. Inspect pod/deployment/job lifecycle, crashes, OOMs, and restart counts.
4. Check listener startup, queue declarations, exceptions, and `PRECONDITION_FAILED`.
5. Check authentication, authorization, TLS, and connection recovery.
6. If `count>0`, inspect `unacked`, prefetch, thread dumps, DB locks, and HTTP timeouts.
7. With SAC, identify which consumer is active so standbys aren't mistaken for active workers.
8. Restore listeners at safe scale without triggering a reconnect storm.
9. Monitor redeliveries and idempotency after restarts.
10. Verify **new business commits** occur and queue age declines.

**Avoid:** disabling ACKs to make queues look empty, ignoring auth errors because an old connection stays open, or blindly scaling while downstream is down.

## 17. Runbook: Memory/Disk Alarm

**Signals:** RabbitMQ raises an alarm, publishers block, confirm latency climbs.

1. Confirm alarm type via broker metrics/logs or `rabbitmq-diagnostics alarms`.
2. Identify the alarming node and cluster blast radius.
3. Throttle publishers or activate app backpressure; keep unconfirmed events in the outbox.
4. Verify consumers can continue ACKing/draining valid backlog.
5. Memory: check queue bytes, connection/channel counts, prefetch, outlier messages, and OOM risk.
6. Disk: check volumes, disk free/limit, queue/stream retention, DLQs, and abnormal data growth.
7. Expand capacity or run cleanup **per approved retention and data procedures**; never purge arbitrarily.
8. Monitor until the alarm clears and publishers unblock.
9. Let the outbox retry safely, preserving `eventId` and watching confirms/returns.
10. Verify backlog drains and reconcile source–destination data.

**Avoid:** raising watermarks to silence alarms, opening extra connections to "bypass" blocking, or treating publish timeouts as definitive NACKs.

## 18. Runbook: Poison Messages and DLQ

**Signals:** same `eventId` fails repeatedly, redeliveries climb, new messages arrive in DLQ.

1. Capture `eventId`, queue, exchange/key, `errorClass`, and failure timestamp.
2. Classify as transient, permanent, duplicate, or out-of-order.
3. Inspect retry advice, `defaultRequeueRejected`, recoverer, and exception-throwing code.
4. Check classic vs. quorum queue, RabbitMQ version, and delivery-limit semantics.
5. Inspect `x-death`/`x-delivery-count` per exact mechanics; never treat them as total retry counts.
6. If a retry storm is active, throttle rate and break infinite requeue loops.
7. Ensure failed messages land durably in a terminal DLQ/quarantine rather than silently dropping.
8. Fix schema, code, data, or dependencies before replaying.
9. Replay selectively, rate-limited, **preserving the original `eventId`** with idempotency checks.
10. Watch DLQ oldest age, redelivery rate, and handler success after recovery.

**Avoid:** wiping the DLQ to clean up dashboards, blindly replaying everything untriaged, changing IDs on replay, or letting DLX loops spin forever.

## 19. Alert Drills via Failure Injection

Run these drills only on **staging** with isolated brokers/queues and synthetic test messages. Measure metrics, alert firing/resolution, `eventId` logs, and business outcomes.

### Scenario A — Backlog from Producer Outpacing Consumers

1. Set up a work queue and consumers with controlled processing duration.
2. Publish faster than the ACK rate for 5–10 minutes.
3. Watch `messages_ready`, `deriv(ready[10m])`, and event age.
4. Verify the backlog alert fires after the configured `for` duration.
5. Drop publish rate below ACK rate.
6. Observe drain time, alert resolution, and business age returning to normal.

**Expected:** alert catches sustained imbalance, not tiny bursts.

### Scenario B — Losing All Consumers

1. Keep the producer publishing to the test queue.
2. Stop every listener subscribed to the queue.
3. Observe consumer count drop to 0 and `ready` climb.
4. Verify the consumer-missing alert fires with the right severity.
5. Restart listeners; measure time-to-first-delivery and time-to-first-commit.
6. Observe backlog drain and safe redelivery.

**Expected:** pinpoints lost consumers as root cause rather than merely high queue depth.

### Scenario C — Consumers Still Registered Yet Not ACKing

1. Keep connections and listeners running.
2. Make the business service stall on a simulated downstream hang or DB lock.
3. Watch `consumers>0`, `messages_unacked`, ACK rate, and thread states.
4. Recover the downstream dependency.
5. Verify transaction commits and ACKs resume.

**Expected:** dashboards do not treat positive consumer count alone as healthy.

### Scenario D — Losing the Metrics Endpoint

1. Block Prometheus from scraping `/metrics/detailed` or stop the exporter in staging.
2. Verify `up==0` and `absent(queue metric)` fire as configured.
3. Confirm backlog alerts do not falsely read like a 0-depth queue.
4. Restore scraping and verify metric series return.

**Expected:** no silent observability blind spots.

### Scenario E — Controlled Memory Alarm

1. Use an isolated RabbitMQ test node with safe resource limits.
2. Set a test watermark and generate enough load to trigger a memory alarm without host OOM.
3. Observe blocked publishers and confirm delays/timeouts.
4. Confirm separate consumer connections can still process messages where conditions permit.
5. Reduce load or free valid resources.
6. Verify the alarm clears and the outbox relay resumes publishing.

**Expected:** recognizes broker backpressure instead of misdiagnosing a network outage.

### Scenario F — Controlled Disk Alarm

1. Use a separate test volume with a safe disk threshold.
2. Grow test data controllably until hitting the threshold.
3. Observe the disk alarm and blocked publishers.
4. Free test resources or expand disk capacity; never delete needed source data.
5. Verify the alarm clears, queue integrity holds, and publisher confirms resume.

**Expected:** resource runbooks never require purging production queues.

### Scenario G — Poison Message to Terminal DLQ

1. Publish invalid JSON schema or an event violating a business invariant.
2. Let the listener run under `maxAttempts(3)` retry budget.
3. Observe handler failure counts and exception types.
4. Confirm the message is rejected without requeue and enters the DLQ via DLX/binding.
5. Fix the bug or data and replay selectively with the original `eventId`.
6. Watch business commits, redeliveries, and DLQ count.

**Expected:** no infinite requeue loop and clear investigative trail.

### Scenario H — Quorum Queue Delivery Limit Differences Across Versions

1. Create an isolated quorum queue on the target RabbitMQ version.
2. Record its `delivery-limit` and dead-letter policy.
3. Test `basic.reject` and `basic.nack(requeue=true)` controllably.
4. Inspect `x-delivery-count` and, where supported, `x-acquired-count`.
5. Compare against docs for your running version, especially behavior since 4.3.
6. Confirm messages exceeding the limit route to the DLQ instead of dropping when durability is needed.

**Expected:** never assume `basic.nack` always increments failed-delivery count.

### Scenario I — Lost Publisher Confirm

1. Insert `E42` into the transactional outbox.
2. Have the relay publish, then sever the connection before confirm arrives.
3. Keep `E42` retryable instead of assuming the broker never received it.
4. Have the relay republish `E42` **with the same `eventId`**.
5. Verify the consumer inbox blocks duplicate side effects.
6. Correlate outbox age, confirm timeouts, dedup hits, and queue metrics.

**Expected:** event remains tracked from source even before broker confirm.

### Scenario J — Consumer Commits DB Yet Loses ACK

1. Consumer receives `E43` and commits the DB along with the inbox marker.
2. Inject a connection drop before ACK reaches the broker.
3. Let `E43` redeliver after recovery.
4. Verify the inbox marker blocks re-applying business effects.
5. Confirm ACK succeeds after the redelivery.

**Expected:** redelivery is not misdiagnosed as poison and produces no duplicate effect.

### Scenario K — Missing Binding Leaves Queue with Zero Backlog

1. Temporarily remove the test queue binding in staging.
2. Publish to the exchange with `mandatory=true` and publisher returns enabled.
3. Observe queue `ready` stays 0 even though source/outbox has events.
4. Confirm returned messages or routing failures are recorded.
5. Restore the binding and retry with the same `eventId`.

**Expected:** an empty queue does not fool monitoring when messages fail to route.

## 20. Common Alerting Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| One `ready>N` threshold for every queue | Valid bursts false-alarm; critical flows alert too late | Per-SLO and per-workload thresholds |
| Watching only `messages_ready` | Misses 2.000 stuck unacked deliveries | Track ready, unacked, and ACK/commit rates |
| Treating `messages=0` as full system health | Outbox may be piling up or publishes unroutable | Monitor publisher confirms/returns and outbox age |
| Treating `consumers>0` as active processing | Consumers may be stuck on DB or SAC standbys | Track ACK rate, handler duration, and active consumer |
| Missing `absent`/`up` alerts | Dead exporter stops alerts from returning series | Monitor the telemetry pipeline itself |
| Mistaking resource alarms for network outages | Broker intentionally blocked publishers | Check node memory/disk alarms |
| Raising watermarks or purging queues to clear alerts | OOM crashes or lost business messages | Fix capacity, retention, and backpressure properly |
| Treating every redelivery as poison | Lost ACK after commit also redelivers | Inspect `eventId`, exceptions, and idempotency |
| Relying solely on `x-death` | In-process Spring Retry attempts aren't counted there | Combine app retry metrics + DLQ events |
| Relying on quorum limit to block all `basic.nack` on RabbitMQ 4.3 | Requeue loop may continue indefinitely | Enforce app retry budgets; check broker version |
| Omitting DLX/DLQ or creating a DLX loop | Failed messages drop or loop forever | Terminal DLQ and route tests |
| Using `eventId` as a Prometheus label | Extreme cardinality explosion | Keep `eventId` in structured logs/traces |
| Paging without runbooks | On-call cannot triage or find root causes quickly | Include owner, dashboard link, triage, and recovery steps |

## 21. Production Deployment Checklist

- [ ] Every work queue has an owner, business SLO, queue type, and alert tier.
- [ ] Metrics cover ready, unacked, consumer count, ACK rate, redeliveries, and event age.
- [ ] Per-queue metrics scrape the right endpoint/families; alerts exist for exporter down and metric absent.
- [ ] Backlog alerts check depth, trend, and processing time.
- [ ] `consumers=0` alerts cover work queues without mis-firing on DLQs/delay queues that intentionally have no live consumers.
- [ ] Alerts detect stalled consumers even when `consumer count > 0`.
- [ ] For SAC, teams distinguish registered count from the single active consumer and throughput cap.
- [ ] Memory/disk resource alarms alert per node and reflect cluster impact.
- [ ] Publishers enable confirms/returns; an outbox retains unconfirmed events.
- [ ] Handlers ACK strictly after commit; idempotency handles redeliveries safely.
- [ ] Retries are bounded; unrecoverable messages reach a terminal DLQ.
- [ ] Quorum delivery limits and `x-delivery-count` semantics are verified against your RabbitMQ version.
- [ ] App metrics track handler failures, duration, duplicate suppression, and post-commit age.
- [ ] Secrets are never logged and `eventId` is kept out of metric labels.
- [ ] Alertmanager groups by service/queue/broker with severity, owner, runbook, and time-bounded silences.
- [ ] Drills cover backlog, lost/stuck consumers, alarms, poison messages, lost confirms, and lost ACKs.
- [ ] Recovery is verified via business commits and backlog drain, not merely "connection open".

## 22. Reference Links and Final Summary

Official RabbitMQ docs to cross-check against **your deployed version**:

- [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Quorum Queues and poison message handling](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)

**Backlog** measures processing pace against ingress. **Lost consumers** capture missing subscriptions or stalled ACKs. **Resource alarms** are broker self-protection applying backpressure to publishers. **Poison messages** are data or handler failures creating redelivery loops and DLQs. All four incident classes can overlap, so alerts must separate **root cause, symptom, and business impact**.

In **SPRING_AMQP**, solid observability does not stop at queue depth. It must establish whether messages published and routed properly, whether consumers are processing and committing, whether ACKs reach the broker, how many times a failing message retried, where it went once budget ran out, and whether it can be replayed safely.

When metrics, logs, traces, and runbooks answer those questions together, RabbitMQ incidents become **early-detected, accurately diagnosed, and verifiably recovered**, instead of a mysterious growing queue on a dashboard.
