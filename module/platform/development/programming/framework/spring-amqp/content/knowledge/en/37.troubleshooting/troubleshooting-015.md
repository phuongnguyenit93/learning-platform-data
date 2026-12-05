# Collecting Evidence from Application Logs, Broker, Metrics, and Tracing

A **Spring AMQP** application reports “published successfully,” RabbitMQ still has active connections and consumers, yet users have not received the order processing result. What actually happened? Was the message routed to the right queue? Did a consumer receive it but roll back its transaction? Was the message moved to a DLQ? Or did a worker process it successfully, lose its connection before sending an ACK, and cause the broker to redeliver it?

A single log line, a queue depth chart, or a single trace is usually **not enough to answer**. Effective diagnosis requires **correlating evidence across four sources**: application logs, RabbitMQ broker logs/state, trend metrics, and distributed tracing linking processing steps. A business source of truth such as a database/outbox is also needed to confirm the final outcome. Correlating evidence must share **the same time window, the same vhost/queue, and a stable event identifier**.

This lesson belongs to the **Troubleshooting** chapter in the **SPRING_AMQP** module: integrating RabbitMQ via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; handling publisher confirms/returns, consumer ACKs, retries, dead-lettering, and transactions so asynchronous systems remain reliable. The focus is on *collecting verifiable evidence*, not merely turning on more logs everywhere.

**After this lesson, you will be able to:**

- Distinguish the role, granularity, and limits of **application logs**, **broker logs/Management**, **Prometheus metrics**, and **tracing**.
- Design `eventId`, `correlationId`, and `traceId` identifiers and connect them across producer, exchange, queue, consumer, retry, and database.
- Collect evidence for publisher confirms/returns, consumer delivery/ACK, subscriptions, connections/channels, and retries/DLQ.
- Enable Micrometer Observation for `RabbitTemplate`/`@RabbitListener` and understand why a trace **does not replace** business confirmation.
- Read RabbitMQ Prometheus metrics `ready`, `unacked`, `consumers`, `acked`, and `redelivered` within the right scope and time window.
- Build a timeline, confirm or refute hypotheses, record confidence levels, and protect secrets/PII during an investigation.

## 1. Four Evidence Sources Answer Four Groups of Questions

| Source | Best at answering | Example data | What it does **not** prove by itself |
| --- | --- | --- | --- |
| **Application logs** | Which code ran, which input ID, what exception, and at what transaction stage? | `eventId`, `listenerId`, stack trace, publish attempt, DB outcome | Cannot conclude from a “sent” log alone that the broker routed the message successfully |
| **Broker logs / Management** | Did the broker accept the connection, close the channel, have consumers, bindings, or alarms? | Login refused, `PRECONDITION_FAILED`, queue depth, consumer tag, TLS failure | The broker usually does not know about the application's database transactions |
| **Metrics** | When did errors start, how wide is the impact, and how is the trend rising or falling? | Error rate, queue `ready/unacked`, `redelivered_total`, p99 latency | Aggregate metrics usually cannot identify a **specific event** |
| **Distributed tracing** | Which spans are involved along the path of a request/event? | Trace/span ID, publish/receive spans, DB/HTTP child spans | Sampled traces may be missing; a successful span does not automatically mean business commit or broker ACK |
| **Business source of truth** | Did the event produce a valid outcome, and are there duplicates or missing results? | Outbox/inbox, unique event ID, order status, DB commit | Cannot replace visibility into how the broker routed/acked the message |

You should collect these sources **together**, without needing to **turn on DEBUG system-wide** to do so. The goal is a body of evidence sufficient to explain the chain of cause and effect, including timestamps, identifiers, owners, observation windows, and confidence limits.

```mermaid
flowchart LR
    A["API / Outbox<br/>application logs"] --> P["RabbitTemplate<br/>send + confirm/return"]
    P --> B["RabbitMQ<br/>exchange / binding"]
    B --> Q["Queue<br/>ready / unacked"]
    Q --> L["@RabbitListener<br/>consume + retry"]
    L --> D["DB transaction<br/>business outcome"]
    P -.-> T["Tracing<br/>sender span"]
    L -.-> T
    D -.-> T
    B -.-> M["Broker logs<br/>Management / Prometheus"]
    Q -.-> M
    P -.-> O["App logs<br/>Micrometer / metrics"]
    L -.-> O
```

**Do not interpret this diagram as a single transaction.** AMQP publish, broker routing, listener processing, database transactions, and consumer ACKs are steps with separate failure boundaries; no distributed transaction automatically connects them.

## 2. Define the Investigation Question Before Choosing Tools

For an incident, state the problem using this template:

> During time window T, in environment/vhost V, event group E fails to achieve business outcome R within SLA S. We need to identify the first boundary where progress stops or state becomes uncertain.

Example: “From 09:20 to 09:35, 2% of `InvoiceRequested` events in `orders-prod` have no invoice after 30 seconds; the publisher reports send completed, and the `invoice.jobs` queue has consumers.”

From that question, break it down into **falsifiable hypotheses**:

1. The producer has not published yet, or publisher confirms have not arrived.
2. The broker received the publish, but the message was unroutable due to exchange/binding/routing key.
3. The broker routed it properly, but consumers are not subscribed or are blocked.
4. The listener received it and failed on conversion, validation, DB, or an external API.
5. The listener processed it successfully but did not ACK, causing redeliveries.
6. The event is in retry/TTL/DLX/DLQ, residing outside the main queue.
7. Data was committed, but downstream query/notification is slow.

**Each hypothesis needs at least one supporting piece of evidence and one check capable of refuting it.** For example, `RabbitTemplate.convertAndSend` returning normally only rules out certain synchronous client-side errors; it is not enough to refute hypotheses 1–7.

## 3. Build Correlation Keys: Event ID Is Different from Trace ID and Delivery Tag

A very common mistake is treating `correlationId`, `messageId`, `traceId`, and `deliveryTag` as interchangeable IDs.

| Identifier | Source / scope | Best purpose | Caveats |
| --- | --- | --- | --- |
| **`eventId`** (business) | Created by the producer when the event is written to the outbox; stable across retries | End-to-end event reconciliation and idempotency | Do not use as a Prometheus label because cardinality is too high |
| **`messageId`** (AMQP property) | Set by the application; the broker does not guarantee global uniqueness by default | Linking publisher/consumer logs when propagated properly | May be `null` if not explicitly set |
| **`correlationId`** (AMQP property) | Set by the application/protocol workflow | Correlating request–reply or a workflow | May differ from `eventId`; requires clear conventions |
| **`traceId`** | Tracing context; one trace contains multiple spans | Viewing causal/distributed relationships in a tracing backend | Traces may be sampled out, lose context, or split across retries |
| **`spanId`** | One span within a trace | Identifying a specific step | Not a message identifier |
| **`deliveryTag`** | AMQP 0-9-1 **channel-scoped**, assigned per delivery | Diagnosing ACK/NACK on the exact channel | Not cluster-unique; changes on redelivery/reconnect |
| **Consumer tag** | One subscription on the broker | Correlating broker logs and listener lifecycle | Can change when a consumer restarts |
| **Outbox record ID** | Producer's DB | Tracking publish attempts and retry state | One event may have multiple publish attempts |

### 3.1. Recommended Convention for an Ordering System

```text
eventId:          evt-7f93       // Stable across retries/redeliveries
eventType:        InvoiceRequested
aggregateId:      order-1042
aggregateVersion: 6
schemaVersion:    2
correlationId:    req-81a0       // Request/workflow; may differ from eventId
publishAttempt:   3              // Counter in outbox/log, not necessarily an AMQP header
traceId:          4fe2...        // Assigned by tracing backend; do not set equal to eventId
source:           orders-api
```

In logs and tracing, you can retain `eventId` and `aggregateId` according to data policy; in **metric tags**, prefer bounded-value tags such as `eventType`, `queue`, `listenerId`, `outcome`, and `environment`.

**Do not use the message body as a correlation key**: the body can contain sensitive data, change schemas, or two distinct events may have similar payloads. If a payload lacks an ID, add an ID at the message contract layer (considering backward compatibility) rather than “hashing the body and treating it as a business event ID.”

### 3.2. Retries Create Multiple Deliveries for One Event

```mermaid
sequenceDiagram
    participant P as Producer / Outbox
    participant B as RabbitMQ
    participant C as Consumer
    participant D as Database
    P->>B: Publish eventId=E42, attempt=1
    B-->>P: Publisher confirm ACK
    B->>C: Deliver E42, deliveryTag=17
    C->>D: Commit E42 succeeded
    Note over C,B: Connection drops before basicAck
    B->>C: Redeliver E42, deliveryTag=1 on new channel
    C->>D: Deduplicate E42, skip second side effect
    C-->>B: basicAck for new delivery
```

The same **`eventId=E42`** appears across two deliveries, two delivery tags, and potentially multiple spans. Therefore, do not infer that “two RECEIVED logs mean two orders were created”; reconcile **unique business commits** instead.

## 4. Application Logs: Minimal, Structured, and Aligned with Boundaries

A good log line tells you **who**, **where it is operating**, **on which event**, **with what outcome**, **when**, and **why it failed**. There is no need to log the entire message.

| Stage | Recommended log/event | Example fields |
| --- | --- | --- |
| Producer writes outbox | `EVENT_ACCEPTED` or `OUTBOX_CREATED` | `eventId`, `eventType`, `aggregateId` |
| Publisher starts sending | `PUBLISH_ATTEMPT` | `eventId`, `exchange`, `routingKey`, `attempt` |
| Broker confirm | `PUBLISH_CONFIRMED` / `PUBLISH_NACKED` / `PUBLISH_UNKNOWN` | `eventId`, `confirmAck`, `reason` |
| Broker return | `PUBLISH_RETURNED` | `eventId`, `replyCode`, `exchange`, `routingKey` |
| Consumer receives | `DELIVERY_RECEIVED` | `eventId`, `listenerId`, `queue`, `redelivered` |
| Business start/end | `BUSINESS_STARTED` / `BUSINESS_COMMITTED` | `eventId`, `durationMs`, `result` |
| Consumer failure/retry | `PROCESSING_FAILED` / `RETRY_SCHEDULED` | `eventId`, `errorClass`, `retryClass` |
| Consumer terminal outcome | `REJECTED_TO_DLQ` / `PROCESSED_DUPLICATE` | `eventId`, `outcome` |

**A log saying `SENT` should never be interpreted as `CONFIRMED`.** Name log events accurately to match truth boundaries so you do not fabricate false evidence.

### 4.1. Producer Attaching IDs and Observing Send Outcomes

The example below illustrates `RabbitTemplate` with `CorrelationData`. It assumes Spring Boot AMQP 0-9-1 has correlated publisher confirms and returns enabled; the source event is persisted in an outbox.

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

```java
import java.util.concurrent.CompletableFuture;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class ObservedPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(ObservedPublisher.class);
    private final RabbitTemplate template;

    public ObservedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<CorrelationData.Confirm> publish(
            String eventId, String orderId, String payload) {
        CorrelationData cd = new CorrelationData(eventId);
        log.info("event=PUBLISH_ATTEMPT eventId={} exchange={} key={}",
                eventId, "invoices.events", "invoice.create");

        template.convertAndSend(
                "invoices.events", "invoice.create", payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setCorrelationId(orderId);
                    return message;
                }, cd);

        CompletableFuture<CorrelationData.Confirm> future = cd.getFuture();
        future.whenComplete((confirm, failure) -> {
            if (failure != null) {
                log.warn("event=PUBLISH_UNKNOWN eventId={} cause={}",
                        eventId, failure.getClass().getSimpleName());
                return;
            }
            if (cd.getReturned() != null) {
                var returned = cd.getReturned();
                log.warn("event=PUBLISH_RETURNED eventId={} code={} text={}",
                        eventId, returned.getReplyCode(),
                        returned.getReplyText());
            }
            log.info("event=PUBLISH_CONFIRM eventId={} ack={} reason={}",
                    eventId, confirm.isAck(), confirm.getReason());
        });
        return future;
    }
}
```

**Limits of this example:**

- If `convertAndSend` throws a synchronous exception, catch it in the **outbox dispatcher** and record the failed attempt; the snippet above intentionally lets exceptions propagate to the caller.
- `PUBLISH_CONFIRM ack=true` **does not guarantee** the message was routed to a queue; combine `mandatory`/returns, alternate exchanges, and topology tests. Spring AMQP guarantees that a returned message is populated on `CorrelationData` before its confirm future completes under the supported contract.
- When waiting for a confirm times out or the connection drops, the state is typically **UNKNOWN**: the broker may have already received it. Do not delete the outbox record; retry with the same `eventId` and an idempotent consumer.
- The callback runs asynchronously; do not assume MDC from the HTTP/producer thread automatically propagates to the callback without explicit context propagation.
- Do not log `payload`, passwords, or AMQP URIs. `eventId` is a searchable log field, not a metric label.

### 4.2. Consumer Logging at the Exact Commit Boundary

A `@RabbitListener` should log at least `RECEIVED`, `BUSINESS_COMMITTED` or `BUSINESS_FAILED`, while also distinguishing duplicate cases. For example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceEvidenceListener {
    private static final Logger log =
            LoggerFactory.getLogger(InvoiceEvidenceListener.class);
    private final InvoiceService service;

    public InvoiceEvidenceListener(InvoiceService service) {
        this.service = service;
    }

    @RabbitListener(id = "invoice-jobs-listener", queues = "invoice.jobs")
    public void onMessage(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId/messageId");
        }
        try (MDC.MDCCloseable ignored =
                     MDC.putCloseable("eventId", eventId)) {
            var props = message.getMessageProperties();
            log.info("event=DELIVERY_RECEIVED queue={} redelivered={}",
                    props.getConsumerQueue(), props.isRedelivered());
            try {
                // Service uses a transaction + unique key on eventId.
                service.processOnce(eventId, message.getBody());
                // Only log here if processOnce RETURNS after the actual commit.
                log.info("event=BUSINESS_COMMITTED");
            }
            catch (RuntimeException ex) {
                log.error("event=BUSINESS_FAILED errorClass={}",
                        ex.getClass().getSimpleName(), ex);
                throw ex; // Let container/retry handler apply policy.
            }
        }
    }
}
```

In this example, `InvoiceService.processOnce` is application business code. If the service merely **enqueues an async task** and returns, logging `BUSINESS_COMMITTED` in the listener is wrong: in that case, log/emit metrics **where the actual commit happens**. With `AcknowledgeMode.AUTO`, the container ACKs when the handler returns normally; logging `BUSINESS_COMMITTED` does not prove the broker **received** the ACK. With manual ack, add a log for **intent to send ACK**, but do not call it final broker proof.

**Protecting MDC:** `MDC.putCloseable` automatically clears the field in `try-with-resources`. Listener threads can be reused; if MDC is not cleared, subsequent event logs can inherit the wrong ID. When work is handed off to `@Async`/`CompletableFuture`, an explicitly configured **context propagation** mechanism is required; MDC is thread-local and is not guaranteed to propagate across all executors automatically.

## 5. Adding Structure to Logs Without Increasing Metric Cardinality

Example of a structured JSON log record:

```json
{
  "timestamp": "2026-11-26T09:24:11.653Z",
  "level": "ERROR",
  "service": "invoices-worker",
  "environment": "staging",
  "event": "BUSINESS_FAILED",
  "eventId": "evt-7f93",
  "traceId": "2c6fe42b1c9f4a84b4d18a3d12f3ad17",
  "listenerId": "invoice-jobs-listener",
  "queue": "invoice.jobs",
  "errorClass": "TransientDataAccessException",
  "retryClass": "TRANSIENT"
}
```

This is a **suggested sample schema**, not a default schema emitted automatically by Spring. Each log shipper or tracing integration formats fields differently. The `traceId` field may be absent when traces are sampled out or context is not propagated; the business **`eventId` must still remain observable**.

A good log schema includes:

- UTC timestamps with explicit timezone/offset, with clock synchronization across apps and brokers.
- `service`, `environment`, `instance`, `listenerId`/producer component.
- `eventId`, `correlationId`, and `traceId/spanId` when present.
- `operation`, `outcome`, `errorClass`, `durationMs`, with values drawn from a **controlled vocabulary**.
- Never dump a full `Message` via `toString()` if it might contain sensitive payloads or headers.

**Logging levels need a budget.** Logging every delivery at INFO at hundreds of thousands of messages per second will overload the logging pipeline and add latency. Prefer logging key events (errors, terminal outcomes, samples), aggregate metrics for throughput, and sampled tracing; enable narrowly scoped debug logs only during an incident window.

## 6. Spring AMQP Lifecycle Logs: Errors Before the Handler Runs

Sometimes a listener receives no messages because the `@RabbitListener` method is never even invoked. Consequently, logs inside the handler **cannot capture** subscription errors, missing queues, closed channels, or consumer restarts.

Spring AMQP publishes several application events at the listener container layer:

| Event | What it can prove | Limitation |
| --- | --- | --- |
| `ConsumeOkEvent` | The broker accepted consumer registration for the queue/tag | Does not prove messages are being processed successfully |
| `ListenerContainerConsumerFailedEvent` | Consumer failed, with reason, fatal flag, and throwable | A single broker incident can emit multiple events across multiple consumers |
| `MissingQueueEvent` | The target queue was missing at check time | Does not conclude whether older messages can be recovered |
| `AsyncConsumerRestartedEvent` | SMLC restarted the consumer | Does not prove business throughput has recovered |
| `ListenerContainerIdleEvent` | No delivery received within the configured idle interval | Idle is normal when the queue has no messages |

Example adding diagnostic logging **independent of the business handler**:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ConsumeOkEvent;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.amqp.rabbit.listener.MissingQueueEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ConsumerLifecycleEvidence {
    private static final Logger log =
            LoggerFactory.getLogger(ConsumerLifecycleEvidence.class);

    @EventListener
    public void subscribed(ConsumeOkEvent event) {
        log.info("event=CONSUMER_SUBSCRIBED queue={} consumerTag={}",
                event.getQueue(), event.getConsumerTag());
    }

    @EventListener
    public void failed(ListenerContainerConsumerFailedEvent event) {
        log.warn("event=CONSUMER_FAILED fatal={} reason={}",
                event.isFatal(), event.getReason(), event.getThrowable());
    }

    @EventListener
    public void missing(MissingQueueEvent event) {
        log.error("event=QUEUE_MISSING queue={}", event.getQueue());
    }
}
```

**Do not add consumer tags as Prometheus labels** because tags can change after reconnects. In logs, they are useful markers for cross-referencing the broker, provided you pair them with connection and timestamp to avoid confusing different subscriptions.

### 6.1. Enabling Temporary Debug Logging on Specific Packages

When you need to inspect Spring resource auto-declaration or listener recovery:

```yaml
# Enable only in test environments or during an authorized incident window.
logging:
  level:
    org.springframework.amqp.rabbit.connection: DEBUG
    org.springframework.amqp.rabbit.listener: DEBUG
    org.springframework.amqp.rabbit.core.RabbitTemplate: DEBUG
```

On some versions, logs under `com.rabbitmq.client` or other packages can also help, though they can be very verbose. **Enabling DEBUG does not mean enabling wire-level payload dumps or logging secrets.** Once enough evidence is collected, revert to INFO/WARN and monitor CPU, I/O, log ingestion cost, and sensitive data exposure.

**If the bug only happens in production:** rely first on structured state logs, management counters, and already-collected traces; changing logging configuration often requires a reload or restart, and that action itself can alter the incident state.

## 7. RabbitMQ Broker Logs: Source of Truth for Protocol Errors

Application logs often show `AmqpIOException` or `ShutdownSignalException`; broker logs can reveal the **exact cause**: authentication refused, vhost access denied, channel exception `404 NOT_FOUND`, `406 PRECONDITION_FAILED`, TLS handshake failure, heartbeat timeout, resource alarms, or node restarts.

| Broker event | Suspect | How to correlate with the app |
| --- | --- | --- |
| Connection accepted/closed, heartbeat timeout | Network, load balancer, node restart, client recovery | Timestamp, peer address, connection name, instance |
| Login refused / vhost access refused | Credentials, auth backend, vhost permissions | Non-sensitive username, vhost, app config version |
| Channel `404 NOT_FOUND` | Queue/exchange missing in target vhost | Resource name, `RabbitAdmin` declarations, deployment |
| Channel `406 PRECONDITION_FAILED` | Queue/exchange arguments differ from existing definition | Diff between topology version and broker effective arguments |
| `ACCESS_REFUSED` on consume/publish/declare | Insufficient `read/write/configure` permissions | Exact operation, queue/exchange, principal |
| Disk/memory alarm and blocked connection | Broker throttling publishes to protect itself | Publisher confirm latency, connection block events, broker metrics |
| Queue/consumer deleted/cancelled | Topology/operator action, recovery | Consumer lifecycle events, Management API |
| TLS handshake failure | CA, SAN, mTLS, cipher, protocol mismatch | Client `SSLHandshakeException`, certificate metadata |

**RabbitMQ does not know** whether the final SQL transaction or HTTP side effect succeeded. To prove business impact, inspect the database/outbox/inbox rather than relying solely on broker ACKs.

### 7.1. Read-Only Diagnostic Commands

Run in an authorized operator environment; avoid copying logs containing secrets or payloads into public channels.

```bash
# Is the broker healthy and are any alarms active?
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics listeners

# Queues and subscriptions in the target vhost:
rabbitmqctl list_queues -p orders-prod \
  name type messages_ready messages_unacknowledged consumers

# Open connections/channels (field names vary by broker version):
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
```

Broker logs may be collected from journald, container stdout, Kubernetes logging, or the log path configured in RabbitMQ. **Do not assume the path is identical across all deployments.** When using `kubectl logs`, select the exact pod/node/container and time window to avoid reading the wrong replica.

### 7.2. Management UI/API Is Not a Distributed Trace

RabbitMQ Management provides snapshots of connections, channels, queues, consumers, bindings, and rates. It can tell you “queue `invoice.jobs` has 0 consumers” or “a channel was closed,” but it **does not** link individual messages to a business transaction or report DB commits.

Do not treat `Get messages` in the UI on a production queue as a harmless read operation: depending on ack mode and requeue options, it can alter deliveries or ordering. Prefer **read-only APIs/metrics**, and avoid test-consuming from queues serving live business traffic.

## 8. RabbitMQ Prometheus: Metrics with Value Over Time

RabbitMQ provides the `rabbitmq_prometheus` plugin. Its default endpoint is port **15692** at path `/metrics` unless reconfigured. Management HTTP (`15672`) is a separate mechanism. **Never expose these endpoints publicly to the Internet**; enforce network policies, TLS/proxy/auth, or an isolated scraping network.

### 8.1. Choosing the Right Endpoint

| Endpoint | Purpose | Trade-off |
| --- | --- | --- |
| `/metrics` | Node/cluster-level aggregates defined by the exporter | Lightweight, but may lack per-queue labels |
| `/metrics/per-object` | Expanded per-object metrics | Can quickly inflate cardinality/cost on brokers with many queues/channels |
| `/metrics/detailed?family=...` | Fetch only the metric family needed for investigation | More efficient with targeted families, but requires knowing family names |
| Management API/UI | Point-in-time resource snapshot | Does not replace long-term Prometheus time series |

Example of three commonly useful per-queue families:

```text
GET /metrics/detailed?family=queue_coarse_metrics
GET /metrics/detailed?family=queue_consumer_count
GET /metrics/detailed?family=queue_delivery_metrics
```

According to RabbitMQ documentation, `rabbitmq_detailed_queue_consumers` belongs to `queue_consumer_count` (and broader families), while `rabbitmq_detailed_queue_messages_ready` and `..._unacked` belong to `queue_coarse_metrics`. **Exact series names should be verified against the exporter in your running version**, not guessed from dashboard screenshots.

### 8.2. Minimum Signals to Observe

| Metric / signal | Meaning | Interpretation trap |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Messages waiting to be delivered | `ready=0` can still hide high unacked counts |
| `rabbitmq_detailed_queue_messages_unacked` | Deliveries sent but not yet ACKed | Not all of them are actively running on CPU |
| `rabbitmq_detailed_queue_consumers` | Subscriptions on the queue | Having consumers does not equate to business success |
| `rabbitmq_detailed_queue_messages_acked_total` | Total ACKs on the queue for that metric family | Does not count unique business commits |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Total redeliveries | One event can be delivered multiple times |
| Publisher confirms/returns, connection blocked | How producer and broker interact | Confirm ACK does not prove end-to-end completion |
| Spring listener duration/errors | Whether handlers execute fast or fail | Excludes total time spent waiting in the queue |
| Outbox pending age, DB commit rate | Business work still pending | Must match the exact event/workflow scope |

### 8.3. Sample PromQL Queries

The queries below **assume** Prometheus scrapes the `/metrics/detailed` families and series include `vhost` and `queue` labels; adapt them to your actual environment:

```promql
# Messages waiting for delivery on the target queue.
rabbitmq_detailed_queue_messages_ready{
  vhost="orders-prod", queue="invoice.jobs"
}

# Delivered but unacknowledged.
rabbitmq_detailed_queue_messages_unacked{
  vhost="orders-prod", queue="invoice.jobs"
}

# Active consumer count.
rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="invoice.jobs"
}

# Redelivery rate over 5 minutes.
rate(rabbitmq_detailed_queue_messages_redelivered_total{
  vhost="orders-prod", queue="invoice.jobs"
}[5m])

# When a queue is deleted or metrics disappear:
absent(rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="invoice.jobs"
})
```

**Be careful with `absent()`:** a series can disappear because the exporter is down, scraping failed, labels changed, or the queue was actually deleted. Check `up`, target health, topology inventory, and queue placement across nodes. Especially with clusters/quorum queues, verify which node emits the metrics and avoid double counting.

### 8.4. Instantaneous Readings vs. Windowed Readings

A single snapshot showing `consumers=0` for one second during a rolling deploy may be completely normal. A rising `redelivered_total` value alone does not prove a retry storm without considering the time window and publish/business success rates. Pay attention to:

- `rate()` for counters over 5–15 minute windows; check for metric resets caused by exporter/broker restarts.
- `max_over_time()` or `avg_over_time()` for gauges to spot spikes versus normal levels.
- Baselines from the same hour and load profile, not just arbitrary thresholds.
- Combining **counts** (`ready/unacked`) with **rates** (publish/ack) and **work age** (outbox/business pending).
- If retries drive a high delivery rate while unique success rate is low, do not call the system healthy.

**Cardinality is an operational limit:** avoid per-message series keyed by `eventId`, `orderId`, `traceId`, `deliveryTag`, consumer tag, raw exception text, or constantly changing dynamic AMQP queue names. Event-level detail belongs in logs and traces.

## 9. Spring Boot Actuator and Micrometer: Connecting to Handlers

For Spring Boot applications supporting Micrometer, you can use `spring-boot-starter-actuator` and `micrometer-registry-prometheus`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  metrics:
    tags:
      application: "invoices-worker"
      environment: "staging"
```

`/actuator/prometheus` only works when a registry is present, the actuator web endpoint is exposed, and network/security rules allow access. **Protect this endpoint**: it can expose service names, queue names, operations, and internal health state. Do not open it to the public Internet merely for dashboard convenience.

### 9.1. Legacy Timers and Observation Do Not Share the Same Metric Name

| Measurement approach | Source | Typical metric | Notes |
| --- | --- | --- | --- |
| Legacy Micrometer listener timer | Container + meter registry when Observation is disabled | `spring.rabbitmq.listener` | May include result/exception/listener tags depending on version |
| Micrometer **Observation** listener | `observationEnabled=true` | `spring.rabbit.listener`, `spring.rabbit.listener.active` | Uses convention timer/long-task timer; enables tracing |
| Micrometer **Observation** publisher | `RabbitTemplate` with observation enabled | `spring.rabbit.template`, `spring.rabbit.template.active` | Measures the send operation, does not replace publisher confirms |
| Custom business metrics | Service after commit | `app.invoice.completed`, `app.invoice.failed` | Control tag cardinality and define “completed” clearly |

Spring AMQP **3.0+** supports Micrometer Observation for `RabbitTemplate` and listener containers. When `observationEnabled` is turned on, legacy component timers are replaced by Observation-backed metrics; old dashboards querying `spring.rabbitmq.listener` may appear to “lose data” even though the listener is still running.

**Note on batch listeners:** Spring AMQP does not emit standard per-message Observations for batch listener containers because batch span/trace semantics are ambiguous. When using batching, record custom business metrics and verify behavior empirically instead of assuming each message produces a listener span.

### 9.2. Enabling Observation on the Active Factory and Template

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AmqpObservationConfig {
    @Bean("observedListenerFactory")
    SimpleRabbitListenerContainerFactory observedListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setObservationEnabled(true);
        return factory;
    }

    @Bean("observedRabbitTemplate")
    RabbitTemplate observedRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }
}
```

The listener must **select the exact bean factory**:

```java
@RabbitListener(
    id = "invoice-jobs-listener",
    queues = "invoice.jobs",
    containerFactory = "observedListenerFactory")
public void handleInvoice(String payload) {
    // The method itself only measures the listener processing span.
}
```

These two snippets **illustrate bean wiring**; avoid pasting duplicate bean names into existing configurations. If Spring Boot auto-configures `RabbitTemplate`, adding another bean may affect injection; use `@Qualifier("observedRabbitTemplate")` or follow your project's unified customization pattern. Across Spring Boot versions, auto-enabling observation and tracing dependencies may differ: **verify that the running app actually has a trace exporter and context propagation configured**, rather than checking `setObservationEnabled(true)` alone.

### 9.3. Important Span and Metric Names

In Spring AMQP Observation, standard convention names are typically:

- `spring.rabbit.template` — `RabbitTemplate` send operation.
- `spring.rabbit.listener` — listener receive/handle operation.
- `spring.rabbit.template.active`, `spring.rabbit.listener.active` — corresponding long-task metrics in the convention.

Low-cardinality keys include `spring.rabbit.listener.id`, `spring.rabbit.template.name`, and version-specific destination/routing keys. Prometheus converts dots to underscores and appends suffixes based on meter type; **never copy a Prometheus series name from another example and assume it exists**. Inspect `/actuator/metrics` and `/actuator/prometheus` on the exact deployed build.

## 10. Distributed Tracing: Linking Publish and Consume Across the Network

Tracing helps explain an HTTP request creating an event, the producer sending it to RabbitMQ, and the consumer receiving it and calling databases/APIs. However, **the broker is not a Java Spring span**; queue wait time, persistence, and routing may not be represented completely in a single trace without dedicated instrumentation.

```mermaid
flowchart TB
    H["HTTP POST /orders<br/>trace T1, server span"] --> O["Outbox write<br/>DB span"]
    O --> P["RabbitTemplate publish<br/>sender span"]
    P --> B["RabbitMQ exchange / queue<br/>not a trace span by default"]
    B --> L["@RabbitListener<br/>receiver/process span"]
    L --> D["Invoice DB commit<br/>DB span"]
    L --> E["External API<br/>client span"]
```

### 10.1. Prerequisites for Connected Traces

1. Micrometer Tracing and a compatible bridge/exporter (for example OpenTelemetry) are configured in Spring Boot.
2. The active `RabbitTemplate` and listener container **in use** have Observation enabled for your version.
3. Trace context is **injected into message headers** on publish and **extracted** on consume using matching propagators.
4. The tracing backend ingests/displays sampled spans, with consistent service and resource names.
5. Retry, DLQ, and replay paths preserve relevant correlation metadata without stripping headers during message transformation.

When using W3C Trace Context, you will typically see headers such as `traceparent`/`tracestate` depending on the propagator. **Do not hard-code trace ID equal to event ID, and do not assume every environment uses the exact same header.** Let instrumentation manage propagation while the application manages business `eventId` separately.

### 10.2. Differences Between a Trace and an Event

| Scenario | What can happen in tracing | What to use for reconciliation |
| --- | --- | --- |
| Producer writes outbox, dispatcher publishes minutes later | Original HTTP trace has ended; publish may be a separate or linked trace | `eventId` + outbox ID + timestamps |
| Consumer retries multiple times inside the same callback | One or multiple spans depending on instrumentation/retry | Attempt counter + exception logs |
| Broker redelivers after connection loss | A new consumer span for the same business message ID | `eventId` + `redelivered` + DB idempotency |
| Operator replays from DLQ | Replay trace may differ completely from the original trace | Event ID/schema version + replay audit |
| 10% sampling | 90% of traces may be dropped by policy | Business logs and aggregate metrics |
| Consumer commits DB then loses ACK | DB trace succeeds, broker may still redeliver | DB unique key + broker redelivery + ACK timeline |

**Never conclude “no trace means no message.”** Tracing involves sampling, exporters can drop spans, propagation may be unconfigured, or a consumer may take a different code path. Check sampling probability, exporter health, and instrumentation coverage first.

### 10.3. Latency Between Publish and Listener

The sender span can finish as soon as `RabbitTemplate` finishes sending client-side, while the receiver span begins **after the message sits in the queue**. Tracing lets you see the gap between those two points within the same trace when propagation succeeds, yet calculating **exact queue wait time** requires checking clock sources, clock skew, and exact span definitions.

Do not equate `spring.rabbit.template` duration with “broker persisted and consumer committed,” nor `spring.rabbit.listener` duration with “end-to-end order completion.” Use business metrics comparing event creation time and completion time when SLAs demand it.

## 11. Correlating Four Sources on One Timeline

Suppose event `evt-7f93` arrived at 09:24:10, yet the order status remains `PENDING`.

| UTC | Source | Evidence | Conditional meaning |
| --- | --- | --- | --- |
| 09:24:10.010 | API/DB log | `OUTBOX_CREATED eventId=evt-7f93` | Event accepted in producer transaction |
| 09:24:10.060 | Publisher log | `PUBLISH_ATTEMPT ... routingKey=invoice.create` | Client initiated publish |
| 09:24:10.081 | Publisher confirm | `PUBLISH_CONFIRM ack=true` and no return | Broker acknowledged publish; not yet business completion |
| 09:24:10.090 | Broker metric | `invoice.jobs ready` spikes briefly | Queue has pending work; **does not prove by itself** this specific event entered without event-level evidence |
| 09:24:10.400 | Listener log | `DELIVERY_RECEIVED eventId=evt-7f93` | Consumer received this exact event |
| 09:24:11.300 | App log/trace | `BUSINESS_FAILED TransientDataAccessException` | Suspect DB/transaction rollback |
| 09:24:11.350 | Broker metric | Redeliveries begin rising | Redeliveries happening on queue; correlate with event-specific attempts |
| 09:24:13.100 | Listener/DB log | `BUSINESS_COMMITTED eventId=evt-7f93` | Service recorded commit after retry |
| 09:24:13.130 | Business DB | Unique invoice exists for `evt-7f93` | Strongest evidence of business outcome |

From this timeline, the hypothesis “message was lost between exchange and queue” is ruled out because `DELIVERY_RECEIVED` exists. The issue likely lies in a **transient DB failure** and retry. Still, aggregate broker metrics **cannot link directly to an event ID**; event-level reasoning requires app logs, DB, or audit records.

### 11.1. Time Synchronization Is Critical

If the RabbitMQ node's clock runs 12 seconds ahead of a pod's clock, merging logs by timestamp can invert event ordering. You should:

- Use UTC timestamps with offsets, synchronized via NTP/time services.
- When comparing across hosts, explicitly account for clock skew, sampling, and export delay.
- Rely on causal constraints as well (a publisher confirm cannot precede its publish) rather than trusting timestamps blindly.
- Distinguish timestamps for **when the event was created**, **when the log was written**, **when the collector ingested it**, and **when the trace was exported**.

When sub-millisecond timing matters, use a single clock source (monotonic timer) for internal durations rather than subtracting wall-clock timestamps from two different machines and calling it exact latency.

## 12. Logs and Tracing Cannot Simply Prove Broker ACK

In AMQP 0-9-1, consumer `basicAck`, `basicNack`, and `basicReject` are frames sent from the client. Returning normally from a listener in `AUTO` mode causes the container to **attempt** an ACK according to configured semantics; logging “handler done” does not prove the broker received that frame.

Example:

```text
DB COMMIT succeeded
      |
      v
Application logs BUSINESS_COMMITTED
      |
      X  TCP connection drops before broker receives ACK
      |
Broker retains unacknowledged delivery
      |
Redelivery of same eventId to another consumer
```

**Evidence to gather:** DB unique event ID/transaction marker; listener attempt logs; broker `messages_unacked`/`redelivered`; connection/channel closures; consumer restart events. In `MANUAL` mode, log an “ACK requested” state for diagnostics, without labeling it “broker ACK received.”

### 12.1. Other Places Where State Is Uncertain

A publisher can send a message, have the broker persist it, and **lose the confirm** when the connection drops. The producer cannot infer from a timeout that the message does not exist. Use a **transactional outbox**, retries with a stable event ID, and an **idempotent consumer**. Separate counters for:

- `publish_attempts` — client send attempts.
- `publish_confirmed` — broker confirmations received.
- `publish_unknown` — inconclusive outcomes.
- `message_deliveries` — broker delivery count.
- `business_commits_unique` — unique business events committed.

These counts **validly differ** in an at-least-once system. Conclude loss or business duplication from event IDs and outcomes rather than subtracting counters that cover different scopes.

## 13. Three Incident Groups Illustrating Evidence Collection

### Case A — Publisher Confirm ACK Received, Yet Queue Does Not Receive

**Symptom:** producer logs `PUBLISH_CONFIRM ack=true`; `invoice.jobs` does not grow, and listeners receive nothing.

**Evidence to collect:**

1. App: exchange, routing key, vhost, `eventId`; were any `PUBLISH_RETURNED` callbacks fired?
2. Broker: exchange existence, active binding routing keys, queue in the correct vhost, alternate exchange if configured.
3. Metrics: publish and queue ready/unacked rates; check topology changes near the incident timestamp.
4. Trace: did a sender span appear? **Do not treat a sender span as proof of successful routing.**
5. Outbox: under what condition was the event marked sent?

**Common root causes:** missing binding, routing key changed before the queue was bound, publishing to the wrong vhost, or an alternate exchange diverting messages unexpectedly. **Do not “fix” this by purging queues or increasing concurrency**; verify routing paths and returns first.

### Case B — Consumers Online, Yet Backlog and Redeliveries Grow

**Symptom:** queue has `consumers>0`, high `messages_unacked`, rising `redelivered_total`, and falling business success.

**Evidence to collect:**

1. Broker: `ready`, `unacked`, prefetch, consumer count, and redeliveries over the same window.
2. App: `BUSINESS_FAILED` error classes, attempt counts, listener latency, container recovery.
3. Tracing: slow or failing DB/HTTP downstream spans; inspect timeout/retry paths.
4. DB: locks, connection pool saturation, transaction rollbacks, unique-constraint violations.
5. DLQ/retry: are messages hot-requeuing, or is a retry queue about to flush a large wave back?

**Interpretation:** slow listener, missing ACK in MANUAL mode, poison message, or unavailable DB. Increasing `prefetch` will not fix a DB lock; classify transient vs. permanent errors, apply backoff, DLQ, and idempotency.

### Case C — Flaky Connections After TLS or Credential Rotation

**Symptom:** some pods log `SSLHandshakeException` or `Login was refused`, consumer count drops, publisher confirms time out.

**Evidence to collect:**

1. Effective config of **each pod**: host, port, vhost, TLS bundle name, secret version; never print secrets.
2. App logs: `PKIX`/SAN vs. SASL authentication error; connection lifecycle/restarts.
3. Broker logs: TLS handshake errors, authentication/vhost denied, certificate expiry/trust.
4. Metrics: connection churn, consumer count, queue backlog, and outbox age around rotation time.
5. Tracing: gaps in receive spans? Remember sampling alone cannot prove message loss.

**Remediation:** fix the CA/SAN/credentials properly and perform controlled rolling reconnects. Do not disable hostname verification or grant `configure/write/read = .*` just to “clear the error.” Afterward, audit publisher UNKNOWNs and consumer redeliveries.

### Case D — Queue Loses All Consumers After Deployment

**Symptom:** broker connections remain open, `invoice.jobs consumers=0`, ready backlog grows.

**Evidence to collect:** `ConsumeOkEvent`/`MissingQueueEvent`/`ListenerContainerConsumerFailedEvent`; listener registry running state; channel `404 NOT_FOUND` or `ACCESS_REFUSED`; `RabbitAdmin` declarations; topology version; executor/thread pool; broker consumer count per queue. Healthy app connections **do not prove** listeners are subscribed.

**Remediation:** restore the queue/permissions/listener; do not delete queues to force redeclaration while a backlog exists. Verify business processing has resumed rather than merely seeing consumer count rise.

## 14. Incident Evidence Bundle: What Must Be Preserved

In a real incident, you need an **evidence package you can hand to another engineer to verify** without making them grep all system logs from scratch.

```text
incidentId: INC-2026-1126-04
service: invoices-worker
environment: staging
vhost: orders-staging
queue: invoice.jobs
timeWindowUtc: [09:20:00Z, 09:40:00Z]
symptom: "InvoicePendingAge > 30s for 2% of events"
knownEventIds: ["evt-7f93", "evt-8b21"]  # restrict as needed
changesNearIncident:
  - deployment revision
  - RabbitMQ topology change
  - credential/certificate rotation
evidence:
  - application log excerpt with trace/event ID
  - broker log excerpt at same UTC window
  - Prometheus dashboard/query and scrape targets
  - tracing link or sanitized span export
  - DB/outbox/inbox outcome for sampled event IDs
hypotheses:
  - statement + supporting evidence + contradicting evidence
conclusion:
  - confirmed / probable / unconfirmed
followUp:
  - owner / action / due date / verification signal
```

This is an **illustrative incident record template**, not a separate file you must create in lab exercises. Record **capture timestamps**, access permissions, and retention policies for each source. If a cause is not verified, mark it `probable/unconfirmed` instead of forcing a single premature root cause.

### 14.1. Chain of Verification and Data Boundaries

- Record timestamps, queries, dashboard versions, log sources, RabbitMQ nodes, and relevant builds/revisions.
- Do not share cropped screenshots missing axes or time labels; preserve reproducible queries and time windows.
- Capture both **pre-incident baseline** and **recovery window**, not just the error peak.
- Redact passwords, tokens, private keys, cookies, and full message bodies/PII unless specifically justified.
- Control read access, retention periods, and sharing venues for evidence bundles; logs and traces can contain customer data.
- If sample payloads are needed for reproduction, use **synthetic/minimized** data rather than copying production messages verbatim into dev environments.

## 15. Runbook: Purposeful Collection from Broad Scope to Specific Events

A concise runbook when an alert fires:

1. **Lock down scope:** environment, service, queue/vhost, UTC time window, event types, and violated business SLO.
2. **Verify observability health:** exporter `up`, log ingestion delay, tracing sampling/exporter health; avoid concluding “no errors” when telemetry itself is missing.
3. **Capture broker snapshot:** connections/channels, queues ready/unacked, consumers, alarms, bindings, retry/DLQ; read-only.
4. **Pull windowed metrics:** publish/ack/redelivery rates, p95/p99 latency, retry/DLQ, outbox age, CPU/DB/executor saturation.
5. **Select representative `eventId`s:** succeeded, failed, retried, and slow events; avoid picking only events that happen to have traces.
6. **Correlate app logs and broker events:** timeline of producer attempt, confirm/return, consumer receive, exception, DB transaction, and ACK-related state.
7. **Use tracing to pinpoint slow dependencies:** DB/HTTP spans, context propagation, and gaps without spans.
8. **Attempt to falsify hypotheses:** e.g., seeing the consumer receive E42 refutes “E42 was unroutable”; seeing a DB commit before disconnect points to duplicate redelivery.
9. **Recover with low risk:** fix the actual root cause (topology, credentials, DB, retry/backoff) without purging queues or granting wildcard permissions.
10. **Reconcile and monitor post-fix:** unique business outcomes, outbox unknowns, DLQ, pending age, connection churn, and SLO recovery.

### 15.1. Distinguishing “Event Did Not Happen” from “Evidence Not Yet Collected”

| Statement | Sufficient proof? | Still needed |
| --- | --- | --- |
| “No `RECEIVED` log seen, so the consumer didn't receive it” | **Not yet** | Log coverage, sampling, container events, broker deliveries |
| “No trace found, so the message was lost” | **Not yet** | Tracing sampling/export health, business event ID, broker |
| “Queue `ready=0`, so no work remains” | **Not yet** | Unacked, retry/DLQ, outbox, downstream processing |
| “Confirm ACK received, so customer already has an invoice” | **Not yet** | Routing outcome and DB commit |
| “DB has a record for the same eventId after retry” | Good evidence of side effect | Verify unique constraint and correct business state |
| “Two delivery logs for the same eventId means a duplicate bug” | **Not yet** | Check at-least-once/redelivery and number of business side effects |

Classify evidence into **direct observation**, **inference**, and **hypothesis**. This prevents one team's dashboard from being mistaken for absolute truth at another layer.

## 16. Hands-On Reproduction and Verification in Test Environments

Prepare a Spring Boot app with `RabbitTemplate`, `@RabbitListener`, a test RabbitMQ instance (such as Testcontainers), a test database or in-memory repository enforcing valid idempotency, Micrometer/Prometheus, and a tracing backend as infrastructure allows. Run all scenarios below **only on test resources**.

### Exercise A — Trace an Event from Publish to Commit

1. Generate a unique `eventId`; persist to outbox and publish to an exchange with a valid binding.
2. Enable correlated confirms/returns; log `PUBLISH_ATTEMPT`/`PUBLISH_CONFIRM`.
3. Have `@RabbitListener` log `DELIVERY_RECEIVED` and call the transactional service.
4. Wait for the DB write, then log `BUSINESS_COMMITTED`.
5. Look up the event ID in app logs; inspect sender/receiver spans if sampled; cross-check broker `ready/unacked/ack`.
6. Write out the timeline and mark which steps have **direct evidence** versus metric-based inference.

### Exercise B — Publish Unroutable Message with Confirm ACK

1. Against a test exchange, use a routing key **with no binding**.
2. Enable `mandatory=true` and publisher returns.
3. Observe the producer receiving confirm ACK while also receiving a `NO_ROUTE` return per broker behavior.
4. Compare against queue `ready=0` and the absence of listener logs.
5. Write the conclusion: **the broker processed the publish but did not deliver it to any target queue**; a confirm alone is not a business delivery guarantee.

### Exercise C — Transient Error + Redelivery

1. Make a test listener throw a transient exception on the first delivery, then succeed on the next attempt.
2. Intentionally choose either broker redelivery or Spring retry, and document which one.
3. Measure `redelivered_total`, app attempt counts, and unique DB commits.
4. Verify the same `eventId` across multiple delivery tags/spans.
5. Explain why internal Spring retries **do not necessarily** increment the broker redelivery counter.

### Exercise D — Commit Before ACK, Connection Drops

1. In a test environment, force the consumer to commit to the DB and drop the connection before the broker receives the ACK.
2. Observe the existing DB outcome, broker redelivery, and listener receiving the same event ID again.
3. Verify that unique constraints/idempotency prevent a second side effect.
4. Correlate logs and traces across both deliveries; describe the uncertain ACK boundary.

### Exercise E — Listener Loses Subscription While Connection Stays Open

1. Trigger a missing queue error or revoke `read` permission on a test vhost.
2. Capture `MissingQueueEvent`/`ListenerContainerConsumerFailedEvent`.
3. Compare broker consumer count, connection count, and queue ready count.
4. Restore permissions/topology; wait for the listener to resubscribe and verify business completion.
5. Write an alert rule for sustained zero consumer count that distinguishes missing scrape/exporter data.

**Practice deliverables should include:** symptom, time window, synthetic event IDs, four-source evidence table, PromQL used, span graph, root-cause hypothesis, verification/rollback, and prevention lessons. Never use production data or real secrets.

## 17. Pitfalls to Avoid When Collecting Telemetry

| Pitfall | Why dangerous or wrong | Do instead |
| --- | --- | --- |
| Logging full `Message`/payload at DEBUG | Leaks PII/secrets, explodes log volume | Log filtered metadata and event ID |
| Using `eventId`/`traceId` as metric labels | Unbounded cardinality growth | Keep IDs in logs/traces; keep metric tag sets small |
| Using `deliveryTag` as a global ID | Channel-scoped and reused across channels/reconnects | Stable `eventId` |
| Collecting app logs only | Misses channel 404/406, auth/vhost denials, broker alarms | Broker logs and queue/connection metrics |
| Collecting broker metrics only | Lacks handler exceptions and transaction outcomes | App logs, tracing, DB |
| Inferring message loss from a missing trace | Sampling, propagation, or exporter gaps happen | Outbox, broker, listener/DB evidence |
| Enabling TRACE/wire logging across production | Adds heavy load and risks exposing payloads | Time-bound, package-scoped logging with redaction |
| Snapshotting queue depth at one instant | Hides trend direction or deleted queues | Time series, `up`, baseline, ready/unacked |
| Treating `RabbitTemplate.send` returning without exception as confirmed | Publish may be unconfirmed or unroutable | Confirms, returns, outbox |
| Logging `BUSINESS_COMMITTED` before DB commit | Creates false evidence | Log strictly after actual commit |
| Keeping MDC across thread pools without cleanup | Subsequent events inherit wrong IDs | `try-with-resources` and proper context propagation |
| Relying on “ACK sent” logs alone | Does not prove the broker received the ACK | DB idempotency + redelivery/connection context |
| Running Management “Get messages” on live queues | Can unintentionally consume/requeue live messages | Read-only metrics/API and test queues |
| Increasing retries or purging queues before root cause | Causes retry storms or destroys data | Hypothesis, verification, controlled remediation |

## 18. Checklist for an Investigation-Ready System

| Question | Passing criteria |
| --- | --- |
| Does every critical business event have a stable ID? | `eventId` present in outbox/message/DB/logs |
| Does the producer distinguish attempted, confirmed, returned, unknown? | Yes, each state has clear semantics and retry policy |
| Does the listener distinguish received, failed, committed, duplicate? | Yes, commit never logged before transaction commit |
| Are consumer lifecycle events captured? | Subscription/failure/missing-queue events logged per listener |
| Do broker logs and metrics have adequate retention? | Covers incident window with vhost/queue/node detail |
| Is RabbitMQ Prometheus scraping the right families? | `ready/unacked/consumers` and needed rates available |
| Are Spring metrics/tracing enabled on the active beans? | Observation/timer names verified on deployed builds |
| Are tracing sampling and propagation well understood? | Absence of trace never treated as absence of event |
| Do apps, brokers, and collectors share synchronized time? | UTC, clock sync, and awareness of export delay |
| Is there a source of truth for reconciliation? | DB/outbox/inbox and idempotency guarantees |
| Is telemetry free of leaked secrets/PII and runaway cardinality? | Audited, redacted, RBAC-protected, bounded retention |
| Do incidents capture timelines, queries, and confidence-graded findings? | Owner, evidence, and verification follow-up recorded |

**Conclusion:** logs show **code paths and exact exceptions**, the broker shows **protocol/topology state**, metrics show **trends and blast radius**, and tracing **links steps across services**. Only when combined with a **stable event ID and business source of truth** can you determine whether a message is queued, misrouted, retrying, committed, or duplicated. Good evidence collection builds a verifiable chain of explanation — not just the largest pile of logs.

## 19. Self-Check Questions

1. Why does `RabbitTemplate.convertAndSend` returning without throwing an exception fail to prove the message reached the right queue?
2. How does `eventId` differ from `traceId`, `correlationId`, and AMQP `deliveryTag`?
3. When a consumer receives a redelivery after a lost ACK, which identifiers should stay constant and which can change?
4. Why should `BUSINESS_COMMITTED` only be logged after the real commit boundary?
5. What does Spring's `ConsumeOkEvent` tell you, and what does it **not** prove?
6. For `404 NOT_FOUND`, `406 PRECONDITION_FAILED`, and `ACCESS_REFUSED` errors, what evidence should you pull from the broker?
7. Why should you distinguish `messages_ready` from `messages_unacked` when a backlog grows?
8. If a queue metric disappears, can you immediately conclude the queue was deleted? What else must you check?
9. How does enabling `observationEnabled` on a `@RabbitListener` factory change metric names compared to legacy timers?
10. Why does a successful `spring.rabbit.template` trace span not automatically imply the consumer committed to the DB?
11. How do tracing sampling and propagation affect finding a specific event?
12. When publisher confirm ACK succeeds but the queue does not receive the message, how do you correlate all four evidence sources?
13. Why can retries inside a Spring interceptor increment attempt counts without incrementing the broker redelivery counter?
14. When two `DELIVERY_RECEIVED` logs share the same `eventId`, how do you confirm whether a duplicate business side effect occurred?
15. Name at least five fields an evidence bundle should contain so a colleague can independently verify your conclusion.
16. What is the difference between **having no evidence** and **having evidence that an event did not occur** in an asynchronous system?

## References

- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): `observationEnabled` on `RabbitTemplate`/listeners, impact on legacy timers and tracing.
- [Spring AMQP — Micrometer Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): metric/span names and low-cardinality keys such as `spring.rabbit.listener` and `spring.rabbit.template`.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `ListenerContainerConsumerFailedEvent` and lifecycle events.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): `CorrelationData`, publisher confirms, returns, and uncertain outcomes.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html): `@RabbitListener`, container/ack, and error handling.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Micrometer, Prometheus registry, and custom metrics.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, exporters, log correlation.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics`, `/metrics/detailed`, queue metrics, metric families, and cardinality.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): connections, channels, consumers, queues, UI/API, and permissions.
- [RabbitMQ — Logging](https://www.rabbitmq.com/docs/logging): broker log levels, collection, message/error logs.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, cancellation, concurrency, and delivery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, publisher confirms, delivery acknowledgements, and redelivery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLQ/DLX, dead-lettering, and investigating failed messages.
