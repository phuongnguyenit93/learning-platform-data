# Measuring Message Age and End-to-End Business Latency

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **message age**, **queue waiting time**, **consumer processing time**, **publish/confirm latency**, and **end-to-end business latency**.
2. Establish a consistent timestamp contract from the moment a business event is created, through the producer, RabbitMQ, retry/DLX, and consumer, up to **successful commit**.
3. Understand what RabbitMQ can measure natively, what **cannot be inferred** from queue depth, and the limitations of `head_message_timestamp`.
4. Record latency metrics using **Micrometer Timer/histograms** from Java/Spring AMQP alongside the RabbitMQ Prometheus exporter to monitor backlogs, ready/unacked counts, and processing rates.
5. Compute P50/P95/P99, SLO compliance ratio, and stuck-message alerts without mistaking publisher confirms for completed business processing.
6. Handle clock skew, missing timestamps, seconds vs. milliseconds units, retries, redeliveries, dead-lettering, and stream replays.
7. Design finite-timeout integration tests, trace by event ID, isolate bottlenecks, and prevent unbounded metric cardinality growth.

This lesson belongs to the **Observability** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. In asynchronous RabbitMQ messaging systems, exchanges/queues/bindings/routing along with Java or Spring AMQP move messages across multiple services; publisher confirms, consumer acknowledgements, retries, DLX, quorum queues, load throttling, and cluster operations significantly affect **how long users actually wait for results**. A system with queue depth equal to 0 **can still process slowly**; conversely, a queue holding many messages is not necessarily breaching SLA if it intentionally processes in batches.

> **Key message:** Message counts and publish/consume rates describe **broker pressure**. Message age describes the **staleness** of a piece of data; end-to-end business latency measures from **when the business fact is established** to **when the business side effect has committed**—not from when RabbitMQ receives a message to when the publisher receives an ACK.

## 1. Placing Timestamps on a Single Timeline

Example e-commerce system: Orders persists an order and emits an `OrderCreated` event; Inventory updates stock and then ACKs the message.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Orders DB + Outbox
    participant P as Publisher
    participant Q as RabbitMQ queue
    participant C as Inventory consumer
    participant D as Inventory DB
    U->>O: Create order
    O->>O: Commit order + event (t0)
    O->>P: Outbox worker picks up event
    P->>Q: Publish start (t1)
    Q-->>P: Publisher confirm (t2)
    Note over Q: Wait for delivery; retry/DLX if any
    Q->>C: Deliver (t3)
    C->>D: Process + commit (t4)
    D-->>C: Commit success
    C-->>Q: Consumer ACK (t5)
~~~

**Measurement convention** for this lesson:

| Milestone | Moment | Where Measured? | Meaning |
| --- | --- | --- | --- |
| `t0` | Business event committed to DB/outbox | Orders | Start of **business E2E** |
| `t1` | Producer invokes publish | Producer | Start of send measurement |
| `t2` | Producer receives publisher confirm | Producer | Broker accepted publish per queue semantics |
| `t3` | Consumer receives delivery | Inventory | Measure message age at **delivery time** |
| `t4` | Consumer completes business DB commit | Inventory | **End of successful business E2E** |
| `t5` | Consumer sends ACK (or container ACKs after return) | Consumer/broker | End of delivery protocol, **not** business commit milestone |

Between `t1` and `t3` lies the instant the message was actually enqueued on the broker. RabbitMQ does not automatically expose a universally readable **per-message broker enqueue timestamp** for every queue/protocol. Do not equate `t2` (publisher confirm) with enqueue time or treat it as the start of queue wait without supplementary measurement.

### Latency Types to Distinguish

| Metric | Formula or Method | Question Answered |
| --- | --- | --- |
| **Business E2E latency** | `t4 − t0` | How long do users/downstream systems wait for the change to take effect? |
| **Event age at delivery** | `t3 − t0` | How old is the event when it reaches the consumer? |
| **Approx. publish-to-delivery lag** | `t3 − t1` | How long from producer send to consumer receipt? |
| **Publisher confirm latency** | `t2 − t1` | How long did the broker take to confirm the publish? |
| **Consumer processing time** | Measure **`System.nanoTime()`** before/after handler + DB commit | How long did the handler/DB take? |
| **True queue waiting time** | Broker enqueue → consumer delivery | How long did the message wait in the broker? |
| **Queue head age** | Now − timestamp of head message, **if available** | How old is the timestamp on the message at the head of the queue? |
| **Consumer ACK delay** | After commit until broker receives ACK | How slow did the delivery protocol finish? |

True queue waiting time is **not** identical to `t3 − t1`: that delta can include network time, broker routing, confirmation, application reconnects, or retries, and does not capture exact enqueue time.

### Numerical Illustration

Suppose UTC timestamps for one event are:

| Milestone | Timestamp | |
| --- | --- | --- |
| `t0` | 12:00:00.000 | Orders commits outbox event |
| `t1` | 12:00:00.120 | Publisher sends |
| `t2` | 12:00:00.170 | Confirm received |
| `t3` | 12:00:03.200 | Consumer receives delivery |
| `t4` | 12:00:03.480 | Inventory commits |
| `t5` | 12:00:03.500 | Consumer sends ACK |

Then:

~~~text
Business E2E         = t4 - t0 = 3480 ms
Age at delivery      = t3 - t0 = 3200 ms
Publish-to-delivery  = t3 - t1 = 3080 ms   (not pure queue wait)
Publisher confirm    = t2 - t1 =   50 ms
Consumer processing  ≈ t4 - t3 =  280 ms   (should be monotonic at consumer)
~~~

Do not substitute `t5 − t0` for `t4 − t0` when the business SLO is defined around **DB commit**. ACK is a protocol-level signal. With Spring `AcknowledgeMode.AUTO`, the container ACKs once the listener returns; you cannot use an HTTP response or RabbitMQ queue depth as proof that a DB transaction committed if work is dispatched asynchronously inside the listener.

## 2. Message Age Differs from True Queue Waiting Time

### 2.1. Business-Based Definitions

**Message age measured from business event time** at observation instant `T`:

\[
\operatorname{age}_{event}(T) = T - \operatorname{eventOccurredAt}
\]

**Age since publish**:

\[
\operatorname{age}_{publish}(T) = T - \operatorname{publishedAt}
\]

**Successful business E2E latency**:

\[
L_{e2e} = \operatorname{businessCommittedAt} - \operatorname{eventOccurredAt}
\]

These values use **UTC wall-clock time** because start and end points may reside on different hosts. Never subtract `System.nanoTime()` values across two machines: monotonic nanos are valid only for intervals **within the same process/host**.

### 2.2. Not Every "Old" Message Is an Error

A message **scheduled** to run 20 minutes later can legitimately be 19 minutes old and still within SLA. Conversely, an `OrderCreated` event usually needs to update Inventory within seconds; 20 seconds of age is severe.

Therefore every age dashboard/alert must define:

- **Event type/priority/SLO**: `order.created`, `email.reminder`, and `inventory.reconcile` have different thresholds.
- **Start time semantics**: business commit time or message send time? Never switch definitions mid-stream.
- **End time semantics**: delivery, DB commit, or customer notification?
- **Retry/delay flows**: does intentional retention in a retry queue or quorum delayed delivery count toward SLA or have a separate allowance?
- **Streams**: old records may be replayed legitimately; each consumer group should measure **offset/processing SLA lag**, not treat the oldest retained record as an unprocessed backlog.

### 2.3. Comparing Queue Depth vs. Queue Age

| Observation | Possible Interpretation | What Else to Inspect |
| --- | --- | --- |
| `messages_ready=50_000`, head age 200 ms | Traffic burst, yet consumers are keeping up | Publish/deliver rates, trend over next few minutes |
| `messages_ready=5`, head age 30 min | Few messages, yet stuck | Consumer status, poison message, prefetch, retries |
| `messages_ready=0`, `messages_unacknowledged=10_000` | Consumers holding many unACKed deliveries | DB latency, prefetch, stalled handlers, connections |
| `messages_ready=0`, `unacked=0` | Everything processed **or** messages dropped/expired/unroutable | End-to-end success counter, DLQ, publisher returns |
| Stream retained 10M records | May be normal per retention policy | Per-consumer offset lag, time-to-process |

**Queue depth is a count; age is time.** Never treat the naive division `ready / publish_rate` as exact "message age": it only estimates backlog drain time under steady rates and scheduling, and breaks during retries, bursts, priorities, poison messages, or stalled consumers.

## 3. Designing an Event Timestamp Contract

### 3.1. Minimum Timestamps to Carry

An observable event should carry:

~~~json
{
  "eventId": "evt-2026-11-28-0042",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAtUtc": "2026-11-28T05:00:00.000Z",
  "occurredAtEpochMs": 1795842000000,
  "orderId": "ORD-42"
}
~~~

In this example, `eventId` is for correlating logs/traces and deduplication—**never use it as a Prometheus metric label**. `occurredAtUtc` is human-readable in JSON, while `occurredAtEpochMs` simplifies subtraction (UTC milliseconds); if carrying both, validate that they **match**. In production, picking one canonical timestamp format avoids conflicting data.

**Choosing the right `occurredAt`:** with the outbox pattern, event start is locked in the same business transaction. If the publisher retries 10 minutes later, the event's `occurredAt` **must not be overwritten with current time**, as that artificially shrinks E2E latency. Each publish attempt's timestamp belongs in separate metadata.

### 3.2. Where Should Timestamps Live?

| Location | Field | Created By | Changes on Retry/Replay? |
| --- | --- | --- | --- |
| Event/outbox JSON | `occurredAtEpochMs` | Business producer | **No** |
| AMQP property `timestamp` | Publisher time, second resolution | Producer (optional) | May keep or update per contract |
| Header `app-published-at-ms` | Timestamp preparing current publish attempt | Producer | **Yes**, on fresh republish |
| Header `app-event-occurred-at-ms` | Copy of event timestamp for metrics | Producer | **No** |
| Header `traceparent` | W3C trace context | Instrumentation/producer | Per propagation; avoid blindly trusting external headers |
| Header `x-death` | Broker-generated dead-letter history | Broker | Updated by broker across DLX; **not a standard E2E clock** |
| Consumer logs | `receivedAt`, `businessCommittedAt` | Consumer | Per-delivery timestamps |

**Important:** AMQP 0-9-1 `BasicProperties.timestamp` is an **application-provided** field with **second** resolution—not a timestamp stamped by RabbitMQ on enqueue. The Java Client accepts a `java.util.Date` for this property, yet wire precision is seconds only. If millisecond precision is required, use the event payload or a 64-bit integer header such as `app-event-occurred-at-ms`.

### 3.3. Clock Skew and Negative Values

If Producer A's clock runs 12 seconds ahead of Consumer B's, `consumerNow − eventOccurredAt` can be **negative** even on a completely valid message. Maintain NTP/chrony sync, monitor node time offsets, and define sensible tolerances.

Never silently clamp negative durations via `Math.max(0, elapsed)` and pretend nothing is wrong: that **masks clock/timestamp bugs**. A sound design:

1. Validates that the timestamp exists, uses the right units, and falls within a trusted window.
2. If a future timestamp exceeds tolerance, increments `messaging.business.timestamp.invalid` and **does not** record a negative duration in the Timer.
3. If an event is very old due to replay/migration, tags `replay` or uses a separate metric so live P95/P99 is not skewed.
4. Synchronizes clocks across producers, consumers, and event-originating hosts; monitors NTP offset.
5. Uses `System.nanoTime()`/`Timer.Sample` rather than wall-clock subtraction for durations **within the same process**.

## 4. What Can RabbitMQ Measure, and What Can It Not?

### 4.1. Available Built-In Metrics

RabbitMQ Management UI/HTTP API and the Prometheus plugin can provide:

| Broker Metric | Role | Limitations |
| --- | --- | --- |
| `messages_ready` | Messages ready for delivery | Has no per-event timestamps |
| `messages_unacknowledged` | Deliveries dispatched to consumers awaiting ACK | Cannot infer business commit status |
| `messages` | Total ready + unacked | Does not distinguish old vs. new messages |
| Publish/deliver/ack rates | Traffic cadence and throughput | Not end-to-end duration |
| `consumers` | Subscribed consumers | Having consumers does not mean healthy processing |
| Consumer capacity | Ability of queue to deliver immediately when ready | Not application latency |
| `head_message_timestamp` (if supported) | **Timestamp property of the head message** | Producer-supplied, not broker enqueue time; may be absent |
| Queue leader/replica/disk alarms | Operational health and data congestion | Does not indicate business processing time |

**Pitfall:** per the CLI docs, `head_message_timestamp` is the **timestamp property of the head message in the queue** and appears only when a timestamp is set **and the message is paged-in**. Do not treat it as a guaranteed broker enqueue age across all queues—especially when headers are empty, priority queues are used, messages page out, retries occur, or messages are unacked.

### 4.2. RabbitMQ CLI Commands for Observation

~~~bash
# Run with appropriate permissions on a RabbitMQ lab.
rabbitmqctl list_queues -p obs-lab \
  name type messages_ready messages_unacknowledged \
  consumers head_message_timestamp
~~~

If the CLI lacks an expected column or value on a given broker version or queue type, check version support and actual exported metrics. Never treat a blank/invalid `head_message_timestamp` as proof that the queue holds no old messages.

**Do not use `basic.get` or the Management UI "Get messages" button merely to read timestamps in production monitoring.** That is a consuming operation that pulls messages out of the queue and can alter ordering, redelivery, ACK/requeue state, or TTL behavior. Prefer passive metrics or publisher/consumer instrumentation.

### 4.3. RabbitMQ Prometheus Exporter

Enable the plugin on the RabbitMQ node:

~~~bash
rabbitmq-plugins enable rabbitmq_prometheus
~~~

The plugin exposes Prometheus-format metrics, typically on port **15692** (configurable via `rabbitmq.conf`). Scrape **all nodes** or controlled targets; never expose metrics ports to the public Internet.

Key endpoints:

| Endpoint | Characteristics |
| --- | --- |
| `GET /metrics` | **Aggregated** by metric name, low overhead |
| `GET /metrics/per-object` | Per-object metrics; can be very heavy with many queues/connections |
| `GET /metrics/detailed?family=queue_coarse_metrics` | Selects specific queue metric families, reducing load |
| `GET /metrics/detailed?family=queue_metrics` | Detailed queue metrics, including version-dependent fields |

Example filtering queues in a lab vhost:

~~~text
GET http://rabbit-node:15692/metrics/detailed?family=queue_coarse_metrics&vhost=obs-lab&queue=^orders\.

GET http://rabbit-node:15692/metrics/detailed?family=queue_metrics&vhost=obs-lab&queue=^orders\.
~~~

This is an **HTTP metrics path**, not an AMQP connection. Regex characters in query strings must be URL-encoded when called directly; Prometheus scrape configs typically supply fixed query parameters via `params`. Detailed `queue_metrics` carries higher overhead, so scrape it only when needed and scope by vhost/queue.

Some exporter versions expose `rabbitmq_detailed_queue_head_message_timestamp` in the detailed family; verify the **actual metric** on your cluster before creating alerts. If present, treat it as the **timestamp property** of the head message—not a server-assigned timestamp, and not the age of all `unacked` messages.

**The RabbitMQ Prometheus exporter knows nothing about when Orders committed or whether Inventory committed.** Those business milestones must be measured in your applications.

## 5. Designing Application-Level Business Metrics

For complete observability, combine **two metric sources**:

~~~mermaid
flowchart LR
    O["Orders producer<br/>event occurredAt + eventId"] --> Q[("RabbitMQ")]
    Q --> I["Inventory consumer<br/>business commit"]
    Q --> RP["RabbitMQ Prometheus plugin<br/>ready/unacked/rates"]
    I --> M["Micrometer<br/>E2E + processing histogram"]
    O --> PM["Publisher metrics<br/>confirm/return/outbox lag"]
    RP --> P["Prometheus"]
    M --> P
    PM --> P
    P --> G["Grafana + Alertmanager"]
    I --> TR["Traces / logs by eventId"]
~~~

Starter metric set:

| Logical Metric | Type | Recording Point | Low-Cardinality Labels |
| --- | --- | --- | --- |
| `messaging.business.e2e` | **Timer/histogram** | After successful business commit | `service`, `event_type`, `result` |
| `messaging.consumer.processing` | **Timer/histogram** | When handler finishes (success and failure) | `service`, `event_type`, `result` |
| `messaging.business.timestamp.invalid` | Counter | Missing header, wrong units, or clock skew | `service`, `reason` |
| `messaging.business.duplicate` | Counter | Already-processed Event ID (redelivery/replay) | `service`, `event_type` |
| `messaging.publisher.confirm` | Timer | Upon publisher confirm/timeout | `service`, `exchange`, `result` |
| `messaging.publisher.return` | Counter | Mandatory return / unroutable | `service`, `exchange` |
| `messaging.outbox.pending` | Gauge | Outbox rows not yet publish-confirmed | `service`, `event_type` |
| `messaging.business.incomplete` | Gauge/counter from durable state | Events emitted with no business completion yet | `service`, `event_type` |

**Never put into metric labels:** `eventId`, `orderId`, `messageId`, `correlationId`, `traceId`, user IDs, user-supplied dynamic routing keys, or unbounded exception strings. Put those IDs into **structured logs/traces**, not Prometheus labels.

### Why Use Histograms Instead of Exporting Percentiles Directly?

Suppose Inventory A handles 100,000 events while Inventory B handles 100 events; averaging the two services' P95 values **does not equal** the overall P95. Histogram buckets are additive across instances; computing `histogram_quantile` over **summed bucket rates** yields a valid percentile estimate. Client-computed percentiles generally **cannot be aggregated accurately**.

Micrometer provides `Timer.publishPercentileHistogram()` and `serviceLevelObjectives(...)` to export buckets. A Prometheus Timer typically becomes `messaging_business_e2e_seconds_bucket`, `_count`, and `_sum` after Prometheus naming conversion. **Inspect actual output** because exact naming and export behavior depend on registry and version.

## 6. Spring AMQP: Attaching Occurrence Time to Messages

Spring examples use Java 17+, Spring AMQP, Micrometer, and RabbitMQ. Both applications should connect to the broker with dedicated credentials. In Spring Boot, use the AMQP starter matching your version (Boot 3.x/4.0–4.1: `spring-boot-starter-amqp`; Boot 4.2+: `spring-boot-starter-rabbitmq`), plus Spring Boot Actuator and the Prometheus registry to export metrics.

### 6.1. Producer Preserving the Outbox-Committed Timestamp

~~~java
import java.time.Instant;
import java.util.Date;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrdersEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    /**
     * eventCommittedAtMs must come from the committed outbox record.
     * Publish retries must not alter eventId or this timestamp.
     */
    public void publishCreated(
            String eventId,
            String orderId,
            long eventCommittedAtMs) {
        long publishAttemptAtMs = System.currentTimeMillis();

        rabbitTemplate.convertAndSend(
            "orders.events.x",
            "order.created",
            orderId,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setHeader(
                    "app-event-occurred-at-ms", eventCommittedAtMs);
                props.setHeader(
                    "app-published-at-ms", publishAttemptAtMs);
                props.setHeader("app-event-type", "order.created");

                // BasicProperties.timestamp is the AMQP timestamp,
                // wire precision is SECONDS, not ms.
                props.setTimestamp(
                    Date.from(Instant.ofEpochMilli(publishAttemptAtMs)));
                return message;
            });
    }
}
~~~

This snippet illustrates the **timestamp contract** and does not by itself guarantee publish confirmation. Production requires publisher confirms, mandatory returns, retries/transactional outbox, and updating outbox state **only after a definitive outcome**. On an `UNKNOWN` outcome, keep the same `eventId` and `eventCommittedAtMs` when retrying.

**Measurement boundary:** `eventCommittedAtMs` must reflect the **original event**. If order creation waits inside a database transaction before committing, pre-commit time falls outside E2E under this definition; if the SLO starts when the user clicks submit, capture a separate timestamp at the **API/request** layer.

### 6.2. Equivalent Java Client Example, Independent of Spring

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.Map;

public class TimedEventPublisher {
    public static void main(String[] args) throws Exception {
        long occurredAtMs = System.currentTimeMillis();
        String eventId = "evt-timing-lab-001";
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setVirtualHost("obs-lab");
        factory.setUsername(System.getenv("RMQ_USER"));
        factory.setPassword(System.getenv("RMQ_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("timed-event-publisher");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            long publishingAtMs = System.currentTimeMillis();
            long confirmStartNanos = System.nanoTime();

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .timestamp(new Date(publishingAtMs))
                    .deliveryMode(2)
                    .headers(Map.of(
                        "app-event-occurred-at-ms", occurredAtMs,
                        "app-published-at-ms", publishingAtMs))
                    .build();

            channel.basicPublish(
                "orders.events.x", "order.created",
                properties,
                "ORD-42".getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000);
            long confirmElapsedNs =
                System.nanoTime() - confirmStartNanos;
            System.out.printf(
                "Broker confirmed event %s in %.2f ms%n",
                eventId, confirmElapsedNs / 1_000_000.0);
        }
    }
}
~~~

**Example limitation:** the publisher does not set `mandatory=true`/returns, so a confirm ACK can still arrive even if the exchange routes to no queue. Do not treat `confirmElapsedNs` as business E2E; it measures only publish → confirm **within the same process**.

**Precision:** `System.nanoTime()` suits durations inside the producer. `System.currentTimeMillis()` suits timestamps exchanged across hosts, subject to clock synchronization. In the Java Client, the AMQP `timestamp` property is serialized in seconds, whereas custom 64-bit integer headers preserve milliseconds.

## 7. Spring AMQP: Recording E2E Latency Right at Business Commit

The consumer needs an **idempotent** business API. Assume `InventoryRepository.applyIfAbsent` executes a real transaction and returns `true` the first time the event is applied, and `false` if already processed.

### 7.1. Defining the Repository Contract

~~~java
public interface InventoryRepository {
    /**
     * Atomic transaction:
     * 1. Claim eventId via unique constraint.
     * 2. Apply Inventory change if not previously applied.
     * 3. Commit DB before returning.
     *
     * true  = business effect just committed.
     * false = duplicate already processed, no second write.
     */
    boolean applyIfAbsent(String eventId, String orderId);
}
~~~

This is a lab interface; production systems need an implementation backed by a **transaction + unique constraint**. An in-memory `ConcurrentHashMap` for deduplication is **insufficient** across multiple pods or restarts.

### 7.2. Configuring Micrometer Timers

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingTimingMetrics {
    @Bean("businessE2eTimer")
    Timer businessE2eTimer(MeterRegistry registry) {
        return Timer.builder("messaging.business.e2e")
            .description(
                "From committed order event to inventory DB commit")
            .tag("service", "inventory")
            .tag("event_type", "order.created")
            .tag("result", "success")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(250),
                Duration.ofSeconds(1),
                Duration.ofSeconds(5),
                Duration.ofSeconds(30))
            .minimumExpectedValue(Duration.ofMillis(1))
            .maximumExpectedValue(Duration.ofMinutes(10))
            .register(registry);
    }

    @Bean("consumerProcessingTimer")
    Timer consumerProcessingTimer(MeterRegistry registry) {
        return Timer.builder("messaging.consumer.processing")
            .description("One listener invocation duration")
            .tags("service", "inventory",
                  "event_type", "order.created")
            .publishPercentileHistogram()
            .register(registry);
    }

    @Bean("invalidTimestampCounter")
    Counter invalidTimestampCounter(MeterRegistry registry) {
        return Counter.builder("messaging.business.timestamp.invalid")
            .tags("service", "inventory",
                  "event_type", "order.created")
            .register(registry);
    }

    @Bean("duplicateEventCounter")
    Counter duplicateEventCounter(MeterRegistry registry) {
        return Counter.builder("messaging.business.duplicate")
            .tags("service", "inventory",
                  "event_type", "order.created")
            .register(registry);
    }
}
~~~

Choose buckets matching each event type's **real SLO**; 250 ms, 1 s, 5 s, and 30 s are examples only. More buckets and labels increase RAM and time-series costs. For multi-hour backlogs, raise `maximumExpectedValue` to match your SLO/volume or track separately; setting the upper bound too low can skew percentile estimates.

### 7.3. Recording a Success Sample After DB Commit

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Timer;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class TimedInventoryListener {
    private final InventoryRepository repository;
    private final Timer e2eTimer;
    private final Timer processingTimer;
    private final Counter invalidTimestamp;
    private final Counter duplicates;

    public TimedInventoryListener(
            InventoryRepository repository,
            @Qualifier("businessE2eTimer") Timer e2eTimer,
            @Qualifier("consumerProcessingTimer") Timer processingTimer,
            @Qualifier("invalidTimestampCounter") Counter invalidTimestamp,
            @Qualifier("duplicateEventCounter") Counter duplicates) {
        this.repository = repository;
        this.e2eTimer = e2eTimer;
        this.processingTimer = processingTimer;
        this.invalidTimestamp = invalidTimestamp;
        this.duplicates = duplicates;
    }

    @RabbitListener(queues = "inventory.orders.q")
    public void onOrderCreated(Message message) {
        long startNanos = System.nanoTime();
        try {
            String eventId =
                message.getMessageProperties().getMessageId();
            Object rawOccurred = message.getMessageProperties()
                .getHeaders().get("app-event-occurred-at-ms");

            if (eventId == null || eventId.isBlank()
                    || !(rawOccurred instanceof Number number)) {
                invalidTimestamp.increment();
                // Requires DLX/parking to avoid infinite poison retries.
                throw new AmqpRejectAndDontRequeueException(
                    "Missing event id/timestamp");
            }
            long occurredAtMs = number.longValue();
            String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

            // Must commit before the repository returns.
            boolean newlyCommitted =
                repository.applyIfAbsent(eventId, orderId);
            long committedAtMs = System.currentTimeMillis();

            if (!newlyCommitted) {
                duplicates.increment();
                return; // AUTO ACK already-processed duplicate safely.
            }

            long durationMs = committedAtMs - occurredAtMs;
            if (durationMs < 0 || durationMs > 86_400_000L) {
                // Do not clamp negative to 0 and hide clock bugs.
                // 24-hour policy is an example bound;
                // replace with real business requirements.
                invalidTimestamp.increment();
                return; // Business already committed; still AUTO ACK.
            }

            e2eTimer.record(Duration.ofMillis(durationMs));
        } finally {
            // Single invocation duration: monotonic, immune to NTP jumps.
            processingTimer.record(
                System.nanoTime() - startNanos,
                TimeUnit.NANOSECONDS);
        }
    }
}
~~~

**Important explanations:**

- `applyIfAbsent` is invoked before measuring E2E. "Success" must mean **DB committed**, not merely receiving a delivery.
- `Duration.ofMillis(durationMs)` is recorded only on a **new** commit, never adding a second E2E sample on a redelivered duplicate; `duplicates` tracks redetected events.
- Consumer processing Timer uses same-process `nanoTime`, covering the DB commit and synchronous handler work.
- `@RabbitListener` in `AUTO` mode ACKs when the listener **returns normally**, not when the delivery arrives.
- `AmqpRejectAndDontRequeueException` rejects **without requeueing**. Without a DLX on the queue, messages may be discarded; for critical data, configure DLX/parking, alerting, and handling procedures.
- Invalid timestamps are **tracked separately**; do not roll back an already-committed business transaction solely because metric recording failed. A stricter policy could quarantine invalid-timestamp events **before** committing.

**Important production point:** if `InventoryRepository` executes asynchronously or the transaction commits **only after the method returns**, `committedAtMs` above **is inaccurate**. Record it in an after-commit callback or inside the service confirming commit. The repository contract here intentionally requires a **synchronous durable commit**.

### 7.4. What If You Also Want to Measure Failed Events?

Timer `messaging.business.e2e{result=success}` records only committed business successes. For failures, maintain:

- Counter `messaging.consumer.failures` with **low-cardinality categories**: transient, permanent, timeout.
- DLQ/parking queue gauges, retry counts, and event age upon exhausting retries.
- Counter/gauge of `pending` events overdue without success.
- Traces/error logs with `eventId`, normalized exception class, and consumer/retry attempt.
- Business completion outcomes: rejected, canceled, or expired per business definitions.

**Do not record success durations for failed messages.** If tracking "time to terminal failure," use a separate Timer and define its endpoint as durable persistence into the DLQ/parking or final failure state.

## 8. PromQL: P95/P99, SLOs, and Queue Head Age

This section assumes Micrometer Timers are exported via the **Prometheus registry** with typical names:

~~~text
messaging_business_e2e_seconds_bucket{service="inventory",event_type="order.created",result="success",le="5.0"}
messaging_business_e2e_seconds_count{service="inventory",event_type="order.created",result="success"}
messaging_business_e2e_seconds_sum{service="inventory",event_type="order.created",result="success"}
messaging_consumer_processing_seconds_bucket{service="inventory",event_type="order.created",le="0.5"}
messaging_business_timestamp_invalid_total{service="inventory",event_type="order.created"}
messaging_business_duplicate_total{service="inventory",event_type="order.created"}
~~~

Depending on Micrometer/Prometheus versions and naming conventions, actual metric names/labels may vary. **Always inspect `/actuator/prometheus` or Prometheus query explorer** before copying dashboards/alerts.

### 8.1. Business E2E P95 Over 5 Minutes

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, event_type) (
    rate(messaging_business_e2e_seconds_bucket{
      service="inventory",
      event_type="order.created",
      result="success"
    }[5m])
  )
)
~~~

The result is in **seconds**. For P99, replace `0.95` with `0.99`. Under low traffic, P99 in a short window fluctuates heavily; pick a window suited to sample volume and inspect `_count`.

### 8.2. Fraction of Successful Events Within a 5-Second Threshold

Assuming the Histogram includes SLO bucket `le="5.0"`:

~~~promql
sum by (service, event_type) (
  rate(messaging_business_e2e_seconds_bucket{
    service="inventory",
    event_type="order.created",
    result="success",
    le="5.0"
  }[30m])
)
/
sum by (service, event_type) (
  rate(messaging_business_e2e_seconds_count{
    service="inventory",
    event_type="order.created",
    result="success"
  }[30m])
)
~~~

This calculates the fraction **among successfully completed events** whose E2E did not exceed 5 seconds. It **does not automatically include events that never completed**. If the business SLO states "99% of orders must be applied by Inventory within 5 seconds of creation," the denominator must be based on **emitted/eligible events**, not completion samples alone.

A more robust SLO approach:

1. Record original events in a **durable outbox** with `eventId` and `occurredAt`.
2. When Inventory commits, record completion keyed by `eventId`.
3. Reconcile original events against completions over a time window, counting **overdue pending events** as breaches.
4. Handle cancellations, delayed scheduling, replays, and duplicates explicitly.
5. Export aggregated counters/gauges from the reconciliation job to Prometheus; never put `eventId` in labels.

Under strict SLOs, relying solely on a **histogram of successful deliveries** introduces **survivorship bias**: if every consumer dies, the histogram gets no new samples and the P95 chart can disappear rather than spike.

### 8.3. Averages Do Not Replace P95/P99

~~~promql
sum(
  rate(messaging_business_e2e_seconds_sum{
    service="inventory",event_type="order.created"
  }[5m])
)
/
sum(
  rate(messaging_business_e2e_seconds_count{
    service="inventory",event_type="order.created"
  }[5m])
)
~~~

This is the **average** E2E (seconds). A batch of 99 events finishing in 100 ms plus 1 event taking 90 seconds still yields a misleading average; P99 and overdue event counts matter far more for tail experience.

### 8.4. RabbitMQ Queue Ready/Unacked

Example if `queue_coarse_metrics` is scraped via `/metrics/detailed`:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="obs-lab", queue="inventory.orders.q"
}

rabbitmq_detailed_queue_messages_unacked{
  vhost="obs-lab", queue="inventory.orders.q"
}
~~~

On different RabbitMQ versions or export modes, use your exporter's **actual metric names**. With multiple queue instances, verify labels and avoid double-counting when scraping multiple nodes on endpoints with different aggregation semantics.

### 8.5. Estimating Queue Head Age from Timestamp

If your RabbitMQ version and metrics plugin **actually expose** `rabbitmq_detailed_queue_head_message_timestamp` (Unix seconds):

~~~promql
time() - rabbitmq_detailed_queue_head_message_timestamp{
  vhost="obs-lab", queue="inventory.orders.q"
}
~~~

This only represents **"elapsed time since the publisher-set timestamp property on the head message of the queue"**—**not** a guaranteed accurate broker enqueue age.

Conditions for this chart to be meaningful:

- Producers actually set `BasicProperties.timestamp` in **UTC seconds**.
- The metric exists on your RabbitMQ version/queue type and the message is inspectable (CLI docs note it appears only when `paged-in`).
- The head of the queue represents the backlog of interest; priorities/TTL/unacked/retries can alter that.
- Publisher and Prometheus host clocks are synchronized.
- If the metric is absent, timestamp is 0, or invalid, **do not** fire a "queue age > 50 years" alert as if it were real data.

**Best practice:** use RabbitMQ broker metrics for infrastructure health signals and pair them with an **application E2E Timer** for real SLAs. If you need exact *oldest unprocessed event age*, track `eventId + occurredAt + processing state` in an outbox/workflow tracker; `head_message_timestamp` cannot cover unacked events or events moved to a DLQ.

## 9. Spring Observation/Tracing vs. Custom Instrumentation

Spring AMQP integrates **Micrometer Observation** for `RabbitTemplate` and listener containers (since Spring AMQP 3.0). When observation is enabled, the library creates spans/metrics and propagates trace context; it **does not natively know `occurredAt` or DB commits** across the entire business chain.

### Enabling Observation on Template and Listener Factory

Illustrative configuration snippet; adapt to your project's auto-configuration and concurrency settings:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitObservationConfig {
    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setObservationEnabled(true);
        return factory;
    }
}
~~~

**Do not copy this factory configuration verbatim to production** if Spring Boot already applies customizations for prefetch, concurrency, retries, converters, transactions, or listener error handlers. When defining a custom factory, **preserve/re-apply** existing customizations or configure observation on the existing factory.

Per Spring AMQP documentation, enabling `observationEnabled` **disables legacy Micrometer Timers** on the template/listener because metrics are handled by observations. Do not enable both simultaneously and sum two metric sets as if they were two separate executions.

**Limitation:** Spring AMQP does not create observations for batch listener containers where trace semantics are ambiguous. With batching, define an explicit measurement strategy per event or per batch and document metric semantics clearly.

### Trace Correlation Differs from E2E Metrics

A trace helps visualize the chain:

~~~text
HTTP POST /orders [trace 8af...]
  └─ Orders DB commit + outbox
      └─ RabbitTemplate publish orders.events.x
          └─ RabbitMQ queue wait [not a default broker span]
              └─ Inventory @RabbitListener
                  └─ Inventory DB transaction / commit
~~~

**Gaps between spans** may represent queue waiting time, though they cannot serve as exact broker-residence measurements without clock alignment and enqueue timestamps. Tracing uses sampling, whereas E2E metrics should cover an appropriate flow (most events or a representative aggregate), **not only sampled traces**.

With W3C Trace Context, propagators add `traceparent` to AMQP headers. `eventId` is a **business identifier** surviving retries and replays; `traceId` tracks a specific execution/causal chain. Never use a per-delivery `traceId` instead of `eventId` for idempotency.

**Avoid sensitive data:** message bodies, customer IDs, order IDs, or PII-bearing headers must not become uncontrolled span attributes. Use `event_type`, queue/exchange name, status, and normalized error category.

## 10. How Retries, DLX, Quorum Queues, and Streams Change Measurement

### 10.1. Retries Do Not Reset Business Event Age

Suppose `OrderCreated` occurs at `12:00:00`; the consumer hits a transient DB error and routes via a 10-second TTL retry queue; the third attempt finally commits at `12:00:25`.

| Milestone | Time | Interpretation |
| --- | --- | --- |
| `occurredAt` | 12:00:00 | Original event |
| Attempt 1 | 12:00:01 | Failed |
| Retry queue round 1 | 12:00:01 → 12:00:11 | Intentional delay |
| Attempt 2 | 12:00:12 | Failed |
| Retry queue round 2 | 12:00:12 → 12:00:22 | Intentional delay |
| Attempt 3 | 12:00:24–12:00:25 | Commit succeeded |

**E2E = 25 seconds**, not the 1 second of the final delivery. If a publisher/republisher resets `occurredAt=12:00:24`, dashboards report severely falsified latency.

RabbitMQ `x-death` records dead-letter history by **queue + reason** and count—useful for investigating `rejected`/`expired`—but it is **not total application processing attempts**. Spring Retry loops inside the consumer can execute multiple times within one delivery without adding `x-death` entries. Always correlate `eventId`, delivery attempts, error categories, `x-death` counts, and commit time.

### 10.2. DLQ/Parking Leaves Missing Success Samples

When an event cannot be processed and moves to a **parking queue**, no completion success sample is emitted to `messaging.business.e2e`. SLO reporting must distinguish:

- Overdue **incomplete** events.
- Events in retry queues for intentional backoff.
- Events in DLQ/parking requiring manual intervention.
- Events **successfully processed** after replay.
- Expired/dropped events with no recovery path.

Increment a **terminal failure counter** once persistence to parking is confirmed, preserving the original event's `eventId`/`occurredAt`. When replaying hours later, emit a separate `replay_completion_latency` or tag `traffic=retry/replay` rather than silently mixing it with live traffic latency.

### 10.3. Quorum Queues Do Not Guarantee Time SLAs

Raft replication and publisher confirms improve data safety; they say nothing about how fast Inventory processes work. During leader elections or majority loss, publishing/consuming stalls and **E2E latency spikes**. Monitor member status, quorum availability, leader churn, and disk alarms alongside queue backlog and event age.

RabbitMQ 4.4 introduces new delayed deliveries for quorum queues via `x-opt-delivery-time`, holding events until eligible for delivery. If an application intentionally schedules a future delivery time, age from `occurredAt` still climbs, so SLAs may need a separate **`eligibleAt`/deadline** model. Do not treat intentional delays as consumer failures.

### 10.4. Streams: Retained Records Are Not Pending Backlog

A RabbitMQ Stream is an **append-only log**: records are not deleted simply because consumers read or ACK them via AMQP 0-9-1. Thus "the oldest record in the stream is 30 days old" does **not** mean consumers are 30 days behind.

For streams, measure **per consumer group/subscription**:

- Current end offset (tail of log) and the consumer's committed/last-processed offset.
- **Offset lag**: unprocessed records per group.
- **Event-time lag**: event age at the offset currently being processed.
- Processing rate, replay mode, retention expiration risk, and consumer restarts/rebalances.
- E2E business commit time per `eventId`, separating replay/backfill metrics from live traffic.

**Retention** can delete records before a lagging consumer catches up; a producer/E2E success histogram will not notice lost events because completion samples never arrive. Monitor offset lag and retention horizon together.

### 10.5. Shovel and Multi-Broker Hops

Shovel, Federation, or bridge apps can forward events across clusters, making cross-cluster network/reconnect delays part of E2E. When republishing:

- **Preserve `eventId` and `occurredAt`** so latency is not artificially reset.
- Measure wait at A, Shovel transit, and wait at B separately if needed.
- Distinguish broker B confirm from **business commit at consumer B**.
- Expect duplicates if destination publish succeeds while source ACK is lost.
- Reconcile across systems by `eventId`, never relying on `deliveryTag` (valid only per channel).

## 11. Designing SLO-Driven Dashboards and Alerts

A useful dashboard shows more than "messages in queue." Place panels side by side to explain **both cause and business impact**.

| Panel | Data | Purpose |
| --- | --- | --- |
| Business E2E P50/P95/P99 | Consumer histogram after DB commit | Measure user experience and long-tail latency |
| Successful completion rate | `..._seconds_count` per event type | How many events truly completed? |
| Deadline misses / still pending | Reconcile source events vs. durable completion state | Catch events that **never produce a success sample** |
| Ready / unacked per queue | RabbitMQ exporter | Separate queue wait from consumer-held deliveries |
| Queue head timestamp age (if available) | RabbitMQ detailed metric | Reference signal for head-of-queue event |
| Consumer processing P95 | Handler Timer | Spot slow downstream DB/APIs |
| Outbox pending age & count | Producer/outbox application | Spot unpublished events |
| Publisher confirm P95/NACK/return | Producer metrics | Spot broker/routing bottlenecks |
| Retry/DLQ/parking count | Broker queues + app | Spot poison events and retry storms |
| Clock skew/missing timestamps | Invalid timestamp Counter + node time offset | Catch untrustworthy E2E readings |

### SLO Example

Suppose the requirement is:

> 99% of `order.created` events must be committed by Inventory **within 5 seconds** of Orders committing the event, including retries, over a 30-minute window.

To evaluate properly:

- **Start milestone:** `occurredAt` of the committed outbox event.
- **End milestone:** Inventory's DB commit (not delivery, ACK, or publisher confirm).
- **Unit:** **unique `eventId`**, avoiding double-counting across redeliveries/replays.
- **Denominator:** total eligible `eventId`s originated in the window after applying cutoff/deadline rules.
- **Numerator:** `eventId`s committed within 5 seconds.
- **Uncommitted after 5 seconds:** **SLO breach**—must not be excluded just because no Timer sample arrived.
- **Valid business cancellations:** define explicitly whether they are excluded from the eligible set.

### Suggested Alerts

| Signal | Illustrative Threshold | What Does the Alert Mean? |
| --- | --- | --- |
| E2E P95 | Above 5 s for 10 min with sufficient samples | Service delivery is running slow |
| Deadline miss ratio | Above 1% of eligible event IDs in 30 min | Real SLO breach, including pending events |
| Oldest incomplete event age | Above 30 s for `order.created` | Event stuck even if queue depth is small |
| Source outbox pending | Unconfirmed row age above 60 s | Producer/relay stalled |
| Unacked count | Rising steadily alongside consumer processing P95 | Handler, DB, or prefetch bottlenecked |
| DLQ/parking | New messages entering quarantine queue | Needs investigation and procedural replay |
| Timestamp invalid | Any spike over baseline | Clock skew or producer contract breach |
| Publisher mandatory returns | Greater than 0 on mandatory-routed exchange | Misconfigured binding/vhost/routing key |

**Thresholds above are lab defaults.** Tune to each event's SLA, business calendar, traffic shape, and on-call capacity. For low-volume flows, pair overdue event tracking with longer evaluation windows instead of paging on P99 from a handful of samples.

### Sample Alert Query

Example E2E P95 threshold:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(messaging_business_e2e_seconds_bucket{
      service="inventory",
      event_type="order.created",
      result="success"
    }[10m])
  )
) > 5
~~~

Pair this condition with **checks on sample volume and pending/deadline-miss counts**. If the entire service stops processing so zero new successes occur, the latency query can return **no data**. Alertmanager must monitor target-up, missing metrics, and overdue events—never treat "no data" as healthy.

## 12. Runbook: Isolating Bottlenecks When Business E2E Rises

~~~mermaid
flowchart TD
    START["E2E P95 rising or deadline misses"] --> CLOCK{"Valid timestamps?<br/>Clock skew?"}
    CLOCK -->|No| FIX["Fix event contract, NTP,<br/>invalid timestamp alerts"]
    CLOCK -->|Yes| OUTBOX{"Outbox pending age rising?"}
    OUTBOX -->|Yes| PUB["Check relay, confirms,<br/>returns, connection/flow control"]
    OUTBOX -->|No| READY{"Queue ready / head age rising?"}
    READY -->|Yes| CAP["Consumer count/capacity,<br/>prefetch, publish vs deliver rate"]
    READY -->|No| UNACK{"Unacked / processing P95 rising?"}
    UNACK -->|Yes| DOWN["Downstream DB/API,<br/>transactions, retries, stalled handlers"]
    UNACK -->|No| DLQ{"Retry / DLQ / parking rising?"}
    DLQ -->|Yes| ERR["Poison message, transient failures,<br/>DLX, retry backoff"]
    DLQ -->|No| TRACE["Inspect traces, business completion,<br/>missing events, stream offset lag"]
~~~

### 12.1. Start with Business Data

Verify the SLO has a **consistent definition** and timestamps come from trusted sources. For a sample `eventId`, trace:

~~~text
eventId = evt-1001
Orders commit (t0)          12:00:00.000
Outbox picked               12:00:00.090
Publish started (t1)        12:00:00.120
Publisher confirmed (t2)    12:00:00.170
RabbitListener received     12:00:03.200
Inventory commit (t4)       12:00:03.480
Consumer ACK                12:00:03.500
~~~

**Never print message bodies or sensitive customer data** just to debug latency. Correlate via `eventId` (or an access-controlled opaque reference), vhost, exchange, queue, retry count, error category, and `traceId`.

### 12.2. Distinguish Four Bottlenecks

1. **Producer/outbox lag:** `occurredAt` is very old while `publishedAt` is recent. The broker may be healthy while Orders' relay is slow or the publisher is not getting confirms. Inspect outbox scheduling, DB queries, rate limiting, and connection/blocking alarms.
2. **Queue backlog:** `ready`/head timestamp age rises and publish rate exceeds deliver rate. Inspect consumer capacity, prefetch, competing consumers, queue leader/replicas, and disk alarms.
3. **Consumer processing:** `unacked` and processing Timer rise while `ready` stays low. Inspect DB locks, connection pool exhaustion, remote HTTP calls, slow transactions, and thread starvation.
4. **Retries/terminal failures:** many rejected/expired messages or DLQ/parking growth; E2E stretches due to backoff or incomplete events. Inspect error categories, retry limits, and DLX routing.

### 12.3. When the Queue Is Empty Yet Users Are Still Waiting

An empty queue does not rule out:

- Events not yet **published** because the outbox/producer stalled.
- Published messages being **unroutable** with no matching queue.
- Events pulled from the queue while the handler pushed work to an unfinished **async work pool**.
- Events diverted to **retry/DLQ** or expired by TTL.
- Consumers ACKing **before DB commit** or ACKing despite errors.
- Stream consumers lagging behind offset, where traditional queue `ready` does not apply.

A dashboard showing only total queue counts misses all of these. **The source of truth for E2E is the business commit milestone** or an equivalent durable completion record.

## 13. Testing Metric Correctness

### 13.1. Unit Testing Formulas and Data Rules

Not every test needs a live broker. A unit test validates math and contracts:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class BusinessLatencyMathTest {
    @Test
    void recordsDurationAfterCommit() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Timer timer = Timer.builder("messaging.business.e2e")
                .register(registry);

            long occurredAtMs = 1000L;
            long committedAtMs = 4480L;
            timer.record(
                Duration.ofMillis(committedAtMs - occurredAtMs));

            assertEquals(1L, timer.count());
            assertEquals(3480.0,
                timer.totalTime(TimeUnit.MILLISECONDS), 0.01);
        }
    }
}
~~~

In real tests, wrap calculations in a class with an **injectable `Clock`** to test past/future/stale timestamps without altering the OS clock. Test `System.nanoTime`-based processing Timers with a stopwatch abstraction or wide tolerances rather than asserting exact milliseconds in CI.

### 13.2. Integration Test Matrix Against Real RabbitMQ

| Case | Test Scenario | Key Assertions |
| --- | --- | --- |
| O01 – happy path | Send event with valid `occurredAt`, consumer commits | **One** E2E sample; duration from original event; message ACKed |
| O02 – slow outbox publish | Delay relay before publish | Long E2E **includes outbox lag**; `occurredAt` not reset |
| O03 – slow consumer | Introduce controlled slow DB commit | Both processing Timer and business E2E increase |
| O04 – queue backlog | Keep consumer stopped, publish batch, then start | Age at delivery rises; ready rises before consumer starts |
| O05 – lost ACK | Commit succeeds, drop connection before ACK | Redelivery; duplicate counter increments, E2E **not counted twice** |
| O06 – transient retry | Reject to DLX/TTL then succeed | E2E includes backoff; event ID/timestamp preserved |
| O07 – poison message | Exhaust retries, move to parking | Zero E2E success recorded; terminal failure/parking incremented |
| O08 – missing timestamp | Message lacks custom timestamp | Invalid counter increments, error policy runs; no negative Timer |
| O09 – future timestamp | Producer clock 15 s fast | Invalid/clock skew caught; negative duration not clamped to 0 |
| O10 – wrong timestamp unit | Header holds epoch **seconds** instead of ms | Validation catches overly old event, preventing P99 corruption |
| O11 – unroutable publish | Publisher sends key with no binding | Mandatory return/alert triggered; confirm not assumed complete |
| O12 – stream replay | Reader replays from old offset | No duplicate business success; lag tracked per consumer group |
| O13 – scraper unavailable | Block `/metrics` endpoint in lab | Target-down alert fires; latency not assumed = 0 |
| O14 – high-cardinality labels | Attempt to attach `eventId` tag in small test | Guard/metric filter rejects or detects series explosion |

### 13.3. Minimal Lab Topology

With Spring AMQP, declare one direct exchange and one durable queue:

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ObservabilityTopology {
    @Bean
    Declarables observationQueues() {
        DirectExchange exchange =
            new DirectExchange("orders.events.x", true, false);
        Queue queue = QueueBuilder.durable("inventory.orders.q").build();

        return new Declarables(
            exchange,
            queue,
            BindingBuilder.bind(queue)
                .to(exchange).with("order.created"));
    }
}
~~~

**Before running**, create vhost `obs-lab`, an app account, a test RabbitMQ instance (e.g., Testcontainers), and enable the metrics exporter if measuring broker metrics. Runtime services need only runtime permissions; if the account lacks configure rights, provision topology in a separate step and disable unnecessary auto-declaration.

Cases O06/O07 require adding retry/DLX/parking queues with proper semantics, and **never sharing queues with non-test consumers**. A single-node `RabbitMQContainer` suffices to demonstrate TTL/DLX/redelivery/metrics, but **cannot** prove quorum leader failover or cluster resilience; use a real cluster lab for node-failure tests.

### 13.4. Non-Flaky Asynchronous Timing Tests

**Avoid**:

~~~java
Thread.sleep(1000);
assertEquals(1, metricCounter.count());
~~~

Replace with an observable condition and a finite timeout:

~~~java
await().atMost(java.time.Duration.ofSeconds(15))
    .pollInterval(java.time.Duration.ofMillis(100))
    .untilAsserted(() -> {
        // Verify business completion committed and Timer count updated.
        assertEquals(1L, businessE2eTimer.count());
    });
~~~

The snippet assumes **Awaitility** is on the test classpath and `businessE2eTimer` is injected. **Never** call `basicGet` on the test queue alongside a live listener to probe message age; doing so alters delivery state and invalidates test results.

## 14. Common Mistakes Measuring Message Age and E2E

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using `messages_ready` as latency | Counts have no time units | Record timestamps and Timers/histograms |
| Treating `head_message_timestamp` as broker enqueue time | Publisher-supplied property; may be absent or require paged-in state | Know metric limits; instrument in the application |
| Measuring E2E up to publisher confirm | Broker ACK is not business commit | End at DB commit/downstream outcome |
| Subtracting `nanoTime` across two services | Monotonic clocks share no cross-host epoch | Use synced UTC epoch across hosts |
| Treating AMQP timestamp as milliseconds | AMQP timestamp has second resolution | Use custom header/event timestamp in epoch ms |
| Resetting `occurredAt` on each retry | Artificially shrinks E2E | Keep original event timestamp immutable |
| Recording E2E right when listener receives | Ignores DB/API processing | Record after durable commit |
| Recording multiple success samples on redelivery | Duplicates distort counts and P95 | Idempotent consumer, one completion per `eventId` |
| Using average instead of P99 | Hides tail latency | Histograms and windowed percentiles |
| Averaging P95 across pods | Percentiles are not linearly additive | Sum bucket rates before `histogram_quantile` |
| Relying solely on success samples for SLO | Misses stuck/lost events | Track durable incomplete/deadline misses |
| Treating absent metric as age = 0 | Head timestamp may be missing/unpaged | Separate missing signals from healthy queues |
| Treating ready = 0 as "all done" | May sit in unacked, outbox, unroutable, DLQ, TTL | Verify E2E completion and all queues |
| Mixing stream replay into live SLO | Retained data is legitimately old | Separate traffic mode and track offset lag |
| Putting `eventId`/`orderId` in Prometheus labels | Cardinality explodes RAM/CPU | Keep IDs in logs/traces |
| Using `Thread.sleep` to verify TTL/retries | Schedulers and brokers are not ms-exact | Await observable condition with timeout |
| Enabling observation and summing legacy timers | Double-counts the same operation | Pick one metric mechanism and name clearly |
| Reading bodies via Management `Get messages` in prod | Consumes/ACKs/requeues live data | Use passive metrics and structured logs |

## 15. Self-Guided Labs

### Lab A — Standardizing Timestamps

1. Finalize the contract for `eventId`, `occurredAtEpochMs`, and `app-published-at-ms`.
2. Write the event to the outbox in the same transaction as order creation, never resetting `occurredAt` on relay retries.
3. Publish to `orders.events.x` with AMQP timestamp property and epoch millisecond header.
4. Consumer reads the header, validates units, and calculates event age at delivery.
5. Inject an event timestamp skewed 12 seconds into the future and verify the invalid counter increments without recording a negative duration.

**Pass criterion:** explain the origin of each timestamp and the difference between wall-clock and monotonic durations.

### Lab B — E2E Timer and Prometheus

1. Run `MessagingTimingMetrics` and `TimedInventoryListener` with a synchronously committing mock/lab repository.
2. Send at least 100 eligible events with varied controlled delays (e.g., 100 ms, 500 ms, 2 s) in test infrastructure.
3. Verify `/actuator/prometheus` exposes `messaging_business_e2e_seconds_bucket`, `_count`, and `_sum`.
4. Use `histogram_quantile` to calculate P50, P95, and P99 and compare against test delays.
5. Measure the consumer processing Timer and explain when E2E spikes from queue wait vs. DB slowness.

**Pass criterion:** record exactly one E2E sample per newly committed event, never adding samples on duplicate deliveries.

### Lab C — Incomplete Messages

1. Stop the Inventory consumer in the test environment while continuing to emit Orders events and receive publisher confirms.
2. Observe `messages_ready` grow alongside **business incomplete age** from original event times.
3. Verify the E2E histogram produces **zero new samples** while the consumer is stopped.
4. Set up an alert on overdue event IDs or durable pending counts; confirm it fires even while the histogram is silent.
5. Restart the consumer, verify processing completes, and observe E2E latency including wait time.

**Pass criterion:** never mistake "no latency samples" for "latency dropped to 0."

### Lab D — Retry, DLX, Replay, and Analysis

1. Create an event that intentionally fails twice before succeeding after a retry delay.
2. Keep `eventId`/`occurredAt` unchanged across the DLX; verify E2E captures the entire delay.
3. Send a poison event to parking; verify it **never** appears as an E2E success.
4. Replay the same `eventId` after commit; duplicate counter increments while business side effects do not repeat.
5. If using a stream, start a consumer from an older offset, inspect offset lag, and keep replay metrics separate from live SLOs.
6. Reconstruct the causal timeline of a slow event using traces/`eventId`/logs.

**Pass criterion:** measure business latency accurately across retries and identify lost/duplicate message windows.

### Self-Assessment Questions

1. Why does a publisher confirm ACK not prove Inventory updated its database?
2. Why can `messages_ready=0` happen while users are still waiting for data?
3. Where does `head_message_timestamp` come from, and what are its limitations?
4. When a producer retries after 10 minutes, should it preserve or reset `occurredAt`?
5. What unit does the AMQP 0-9-1 `timestamp` property use?
6. Why can't you subtract `System.nanoTime()` between producer and consumer on two hosts?
7. If zero success samples arrive because consumers died, how does the P95 dashboard behave, and what alert catches it?
8. How do you properly compute P95 aggregated across multiple pods?
9. Should a 30-second retry queue TTL count toward business E2E, and when is a separate SLO needed?
10. Why is `eventId` used for idempotency/logs yet **not** as a Prometheus label?

## 16. References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue ready/unacked, publish/deliver rates, node alarms, preferring passive metrics.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, `/metrics`, `/metrics/detailed`, metric families, overhead, and dashboard guidance.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues`, `head_message_timestamp`, and limitations when messages are not paged-in.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): timestamp as an application-provided property, message IDs, publisher confirms, and returns.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): boundaries between broker confirmation and consumer processing.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiration, and non-millisecond expiration precision.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `x-death` reasons, retry/DLX, and dead-letter failures.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): publisher confirms, delivery limits, delayed deliveries, leader, and majority.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only log, retention, and offset semantics.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): `RabbitTemplate` and listener observations, tracing, batch limitations.
- [Spring AMQP — Micrometer Observation Metrics/Spans](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): observation metric names and span attributes.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `publishPercentileHistogram`, buckets, server-side percentiles, and SLO boundaries.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration, count, time units, and monotonic timing.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): `histogram_quantile`, SLAs, and aggregating percentiles.
- [OpenTelemetry — Semantic Conventions for Messaging](https://opentelemetry.io/docs/specs/semconv/messaging/): spans, context propagation, and attributes for messaging operations.

> **Key takeaway:** **True business latency = result commit time − business occurrence time**, encompassing outbox, network, queue wait, retries, and consumer processing per your defined SLO. Queue depth/`head_message_timestamp` are broker observability signals that **do not** replace the commit milestone. To measure accurately, keep `eventId`/`occurredAt` immutable, synchronize clocks, record histograms post-commit, use P95/P99, and **count overdue incomplete events** so silent failures never slip past.
