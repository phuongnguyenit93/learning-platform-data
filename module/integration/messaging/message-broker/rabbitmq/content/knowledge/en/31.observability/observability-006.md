# Observing Confirm Latency, Returns, and Failed Send Counts in RabbitMQ

A Spring Boot service logging `RabbitTemplate.convertAndSend(...) returned successfully` does not mean the message was durably saved in a queue. AMQP 0-9-1 send calls are normally asynchronous: the application can write bytes to a socket right before losing the connection; the exchange may exist with no bindings; or a quorum queue electing a new leader can delay publisher confirms. If a dashboard only counts send method invocations, operations may see "100% publish success" while downstream consumers never receive all events.

Reliable publisher observability requires combining **publisher confirm latency**, **returned messages (publisher returns)**, **send errors and unknown outcomes**, and **RabbitMQ broker metrics**. This lesson belongs to the **Observability** chapter of the RabbitMQ module, focusing on the Java Client, Spring AMQP, Micrometer, Prometheus, and Grafana. Examples target **AMQP 0-9-1** and reference RabbitMQ 4.x; other protocols have their own settlement/ack mechanics.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Distinguish **publish attempt**, **publisher confirm ACK/NACK**, **mandatory return**, **timeout**, synchronous errors, and **UNKNOWN** outcomes.
- Explain why an **ACK can still arrive after a `basic.return`** and does not prove the message reached the intended queue.
- Define **confirm latency** accurately, measure it with a monotonic clock, and inspect p50/p95/p99 over time windows.
- Use `confirm.select`, publish sequence numbers, callbacks, and `multiple` in the RabbitMQ Java Client to track individual messages awaiting confirmation.
- Use `CorrelationData`, correlated publisher confirms/returns, and `RabbitTemplate` in Spring AMQP.
- Design Micrometer counters, timers/histograms, and gauges with **low-cardinality tags** and zero sensitive-data leakage.
- Read RabbitMQ Prometheus metrics for published, confirmed, unroutable returned, and dropped messages while understanding counter-comparison caveats.
- Build dashboards, PromQL queries, and alerts around latency, return rate, UNKNOWN outcomes, pending confirms, and connection errors.
- Practice bad routing keys, missing exchanges, broker disconnects, nodes under resource alarms, and leader failovers.
- Create runbooks that separate topology issues, queue/quorum issues, network infrastructure, overload, and application bugs.

## 2. Distinguishing Outcomes of a Single Publish

A publisher sends message `eventId=E1` to exchange `orders.events` with routing key `orders.created`. Treat this as **one physical send attempt**; the same logical event E1 may span multiple attempts across retries.

```mermaid
flowchart TD
    S["Publisher: send E1"] --> VALID{"Validate + encode<br/>succeeded?"}
    VALID -->|"No"| LOCAL["Local failure<br/>did not attempt publish"]
    VALID -->|"Yes"| WRITE["AMQP basic.publish"]
    WRITE --> EX{"Exchange exists?"}
    EX -->|"No"| CLOSED["Protocol channel error<br/>channel closed"]
    EX -->|"Yes"| ROUTE{"Queue/alternate route<br/>matches message?"}
    ROUTE -->|"No + mandatory=true"| RET["basic.return<br/>NO_ROUTE"]
    ROUTE -->|"No + mandatory=false"| DROP["Unroutable drop"]
    RET --> ACK1["Publisher confirm ACK<br/>can still happen"]
    DROP --> ACK1
    ROUTE -->|"Yes"| QUEUE["Queue handles publish"]
    QUEUE --> CF{"Confirm reaches publisher?"}
    CF -->|"ACK"| GOOD["Accepted by broker<br/>per queue semantics"]
    CF -->|"NACK"| NACK["Broker NACK"]
    CF -->|"Timeout / link lost"| UNKNOWN["UNKNOWN<br/>broker may have received it"]
```

Publisher confirms are acknowledgements from the **broker to the producer**; consumer acknowledgements confirm that the **consumer processed a delivery**. The two mechanisms are independent. A publisher confirm does not prove the listener ran, the database committed, or the business event finished. <https://www.rabbitmq.com/docs/confirms>

### 2.1. Four Cases That Must Be Distinguished

| Case | `basic.return`? | Publisher Confirm? | Meaning |
| --- | --- | --- | --- |
| Valid exchange, message enters queue | No, if routed cleanly | **ACK** after broker/queue acceptance | Publish accepted by broker under queue semantics |
| Valid exchange, **unroutable**, `mandatory=true` | **Yes**, usually `NO_ROUTE` | **ACK** may still arrive after return | Broker handled publish, yet **no queue matched this route** |
| Valid exchange, unroutable, `mandatory=false` | No | **ACK** may still arrive | Message may be dropped or handled by an alternate exchange; **no return signal** |
| Exchange does not exist | Not via normal NO_ROUTE flow | Channel closed with protocol error; confirm may be missing | **Do not** classify as mandatory return |
| Broker fails internally | Not guaranteed | **NACK** in exceptional cases | Broker declined responsibility for that publish |
| Connection lost or deadline expired | Return/ACK may have happened unseen by client | **Unknown** | Unsure if broker received it; retries may create duplicates |

**Common mistake:** counting `confirmAck == true` immediately as "delivered." An **unroutable** message can still be ACKed by the broker; to verify routing worked, the publisher must enable `mandatory=true`, capture **returned messages**, and verify bindings and/or alternate exchanges.

### 2.2. Confirm Timing Depends on Queue Type

For **persistent** messages sent to a **durable queue**, RabbitMQ waits for corresponding persistence before sending the publisher ACK. For **quorum queues**, the ACK depends on a majority of replicas accepting the message under quorum consensus. Meanwhile, confirming an unroutable message can be very fast because the exchange quickly sees zero matching queues. <https://www.rabbitmq.com/docs/confirms>

Therefore, a low p95 confirm latency **is not automatically good** if most messages are actually being returned or dropped. Always place latency panels alongside **return rate, drop rate, and queue/quorum status**.

## 3. Exact Definitions of Measurements

**One publish attempt** is a single attempt from preparing the publish to receiving an outcome or timing out. A **logical event** is business data such as `eventId=E1`; one event can produce two attempts when the producer misses a confirm and retries.

| Logical Metric | Definition | Collection Layer | Unit |
| --- | --- | --- | --- |
| `publish_attempt_total` | Number of times the app attempted to publish | Producer | Counter |
| `publish_preflight_error_total` | Validation/serialization failures **before publish** | Producer | Counter |
| `publisher_confirm_ack_total` | **Messages** receiving publisher ACK | Producer or broker | Counter |
| `publisher_confirm_nack_total` | Messages receiving publisher NACK | Producer | Counter |
| `publisher_return_total` | Messages returned via `basic.return` | Producer or broker | Counter |
| `publisher_unroutable_dropped_total` | Unroutable messages dropped when non-mandatory | Broker | Counter |
| `publisher_send_exception_total` | Errors during the publish call | Producer | Counter |
| `publisher_confirm_timeout_total` | Messages without outcome before deadline | Producer | Counter |
| `publisher_unknown_outcome_total` | Attempts ending **unknown** from connection loss/timeout | Producer | Counter |
| `publisher_confirm_latency_seconds` | Time from publish start until **receiving ACK/NACK** | Producer | Histogram/timer |
| `publisher_inflight` | Messages currently awaiting confirm | Producer | Gauge |
| `publisher_oldest_inflight_age_seconds` | Age of oldest pending confirm | Producer | Gauge |
| `publisher_retry_total` | Attempts **caused by retries** | Producer | Counter |
| `publisher_routed_success_total` | ACK with no return/route error per contract | Producer | Counter |

The `publisher_*` names in this table are **application-defined instrumentation**, **not built-in RabbitMQ metrics**. RabbitMQ exposes separate broker counters covered in the Prometheus section.

### 3.1. Confirm Latency Formula

```text
send_started_ns  = monotonic_clock_now() immediately before basicPublish
confirmed_ns     = monotonic_clock_now() inside publisher ACK/NACK callback
confirm_latency  = confirmed_ns - send_started_ns
```

Use `System.nanoTime()` in Java for **elapsed duration**; never subtract `System.currentTimeMillis()`, as system wall clocks can jump during NTP sync. Never use the event's `occurredAt` timestamp to measure confirm latency, because that represents **event age**, not publish confirmation delay.

Producer-measured duration encompasses app queuing, client I/O, network RTT, exchange/queue/replication handling, and callback scheduling depending on where timestamps are taken; it is **end-to-end publisher-observed confirm latency**, **not** RabbitMQ's raw fsync/disk latency. To isolate broker vs. network, combine server metrics (disk/network/alarms/quorum) with application timers.

### 3.2. Histograms and Percentiles

At thousands of messages per second, averages conceal long tails. Illustrative example:

| Metric | Hypothetical Value | Interpretation |
| --- | ---: | --- |
| p50 | 12 ms | Half of confirms complete within 12 ms |
| p95 | 80 ms | 95% complete within 80 ms |
| p99 | 450 ms | Slowest 1% experiences high latency |
| max | 2,100 ms | Some attempts are very slow |
| Timeout ≥ 5 s | 40 times/10 min | Investigate pending queue and UNKNOWN states |

**Do not equate timeout with NACK.** Timeout means **outcome unknown**. If the broker wrote the message while the ACK frame was lost, a producer retry can produce a duplicate message. This requires a stable `eventId`, consumer inbox/idempotency, and/or a producer outbox.

Percentiles must be computed from **histograms over an explicit window**, never by averaging per-instance p95s. In Prometheus, apply `histogram_quantile` to the **summed bucket rates** across all aggregated instances.

## 4. Telemetry Data Model and State Tracking

One event can emit multiple signals. To avoid double-counting or losing track, distinguish **attempt ID** from logical `eventId`.

```mermaid
flowchart LR
  B["Business eventId E1"] --> A1["Attempt #1<br/>seq=17 / channel X"]
  B --> A2["Attempt #2<br/>seq=4 / channel Y"]
  A1 --> T1["Timed out / UNKNOWN"]
  A2 --> T2["ACK + routed"]
  A1 -. "Broker may actually have received it" .-> D["Potential duplicate at consumer"]
  A2 --> D
  D --> I["Consumer inbox<br/>unique eventId=E1"]
```

**Confirm-mode sequence numbers are scoped per channel**, starting at 1, and are not global IDs. When a connection/channel is recreated, sequence numbers restart. In logs/metrics, never use `publishSeqNo` as a unique key across instances/channels. Combine `publisher instance + channel generation + seqNo` for diagnostics, while **never putting those values into Prometheus labels**, which would explode cardinality.

### 4.1. Recommended State Machine

| Signals Received | Attempt Outcome | Counts as "Routed Success"? |
| --- | --- | --- |
| ACK, no return recorded, valid topology | `ACK_ROUTED` | Yes, within broker routing scope |
| `basic.return` followed by ACK | `RETURNED_CONFIRMED` | **No** |
| NACK | `NACKED` | **No** |
| Channel close/protocol error while outstanding | `UNKNOWN_OR_FAILED` | No |
| Deadline expired before confirm | `TIMEOUT_UNKNOWN` | No |
| Validation error before calling publish | `FAILED_BEFORE_SEND` | No |
| Exception inside `basicPublish`, unknown whether frame went out | `SEND_EXCEPTION_UNKNOWN` | No |

If an alternate exchange is attached, a message unroutable on the primary exchange **can be routed successfully by the alternate exchange**, so the absence of a return must be interpreted against the actual routing contract. If the contract requires landing in **one specific queue**, publish signals only verify broker routing ran; add topology checks and queue/consumer monitoring to prove final delivery.

## 5. Signal Collection Architecture

```mermaid
flowchart TB
    APP["Java / Spring Publisher"] -->|"basic.publish"| MQ["RabbitMQ"]
    MQ -->|"basic.ack / basic.nack"| APP
    MQ -->|"basic.return (mandatory)"| APP
    APP --> PM["Micrometer:<br/>counters, timers, gauges"]
    MQ --> BE["rabbitmq_prometheus<br/>broker metrics"]
    PM --> PROM["Prometheus scrape"]
    BE --> PROM
    PROM --> GRAF["Grafana:<br/>latency + errors + routing"]
    PROM --> ALERT["Alertmanager / On-call"]
    APP --> LOG["Structured logs / traces<br/>eventId, exchange, route group"]
    MQ --> BLOG["Broker logs / management"]
    LOG --> RCA["Root cause analysis"]
    BLOG --> RCA
```

Do not collect metrics solely from RabbitMQ: the broker **does not know** when the app began serializing, how slow callbacks are, app deadlines, or the business meaning of `eventId`. Conversely, looking only at app logs hides how many messages entered exchanges/queues, whether the broker hit a memory alarm, or whether a quorum queue lost members.

### 5.1. Naming, Labels, and Cardinality

**Good labels:** `service`, `environment`, `cluster`, `vhost` (if vhost count is managed), `exchange_group`, `outcome` = {ack, returned, nack, unknown}, and `reason_class` from a small normalized enum.

**Keep out of labels:** `eventId`, `orderId`, `correlationId`, dynamic `routingKey` containing customer IDs, `messageId`, arbitrary Java exception messages, temporary `amq.gen-*` queues, full URLs, and broker credentials. Keep those in **access-controlled logs/traces** instead of creating millions of metric time series.

Rule of thumb:

- **Metrics** answer "how many, how slow, rising or falling?"
- **Structured logs** help find "on which exchange did event E1 get returned with `NO_ROUTE`?"
- **Traces** follow producer → queue → consumer with proper propagation and sampling.
- **Broker counters** cross-check infrastructure, not per-event audits or business success.

### 5.2. Failed Sends Are Not a Single Counter

Separate at least:

1. `FAILED_BEFORE_SEND`: never touched RabbitMQ (e.g., JSON serialization/validation failed).
2. `SEND_EXCEPTION_UNKNOWN`: exception during `basicPublish`/`RabbitTemplate`; broker state unclear.
3. `NACKED`: broker explicitly declined the message.
4. `RETURNED_CONFIRMED`: publish ACKed yet **unroutable per contract**.
5. `TIMEOUT_UNKNOWN`/`CONNECTION_LOST_UNKNOWN`: confirm deadline expired or channel died while pending.

A "failed rate" panel can roll up groups 1, 3, and 4, while **UNKNOWN** must remain separate—lumping UNKNOWN into NACK triggers incorrect loss/retry decisions.

## 6. RabbitMQ Broker Metrics: Prometheus and Management UI

RabbitMQ provides `rabbitmq_prometheus` for long-term time series suited for Prometheus scraping. Management UI is handy for quick inspection, never as the sole historical metric store.

### 6.1. Enabling the Plugin on a Lab Broker

```bash
# Run only on an authorized lab RabbitMQ broker/cluster.
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics -s listeners

# Default Prometheus HTTP port is typically 15692.
# Access only from localhost or a protected monitoring network.
curl --fail --silent http://localhost:15692/metrics
```

Example config if changing the port:

```ini
# rabbitmq.conf — lab configuration example only.
prometheus.tcp.port = 15692
```

**Security:** the exporter port reveals vhosts, exchanges, queues, and resource metrics. Never expose it directly to the Internet; use internal networks, TLS/authentication, or monitoring gateways. In multi-node clusters, scrape **each RabbitMQ node** with distinguishing instance/node labels rather than scraping one node as if it represented the whole cluster.

### 6.2. Three Endpoints with Different Scopes

| Endpoint | Behavior | When to Use |
| --- | --- | --- |
| `/metrics` | Exports **aggregated** metrics by default; low cost | Node/cluster overview |
| `/metrics/per-object` | Exports detailed metrics per object; can be very expensive | Only for small scale or urgent need |
| `/metrics/detailed?family=exchange_metrics` | Exports only requested detailed metric families | Tracking exchange published/confirmed/unroutable |

The `/metrics/detailed` endpoint **returns no families by default** unless `family` is supplied. Filter by vhost to lower scrape cost:

```bash
# Test against a RabbitMQ node where exporter access is permitted:
curl --fail --silent \
  'http://localhost:15692/metrics/detailed?family=exchange_metrics&vhost=orders'
```

For vhost `/`, URL-encode the vhost name in the query string. In Prometheus scrape configs, use `params` rather than hand-crafted URLs containing credentials or sensitive data in Git.

### 6.3. Key Broker Counters

RabbitMQ 4.4 Prometheus docs define the `exchange_metrics` family:

| Metric from `/metrics/detailed` | Meaning |
| --- | --- |
| `rabbitmq_detailed_exchange_messages_published_total` | Messages published into the exchange |
| `rabbitmq_detailed_exchange_messages_confirmed_total` | Publishes confirmed by the broker |
| `rabbitmq_detailed_exchange_messages_unroutable_returned_total` | Mandatory messages returned because unroutable |
| `rabbitmq_detailed_exchange_messages_unroutable_dropped_total` | Non-mandatory unroutable messages dropped |

The `channel_metrics` family also includes `rabbitmq_detailed_channel_messages_unconfirmed` for unconfirmed publishes on a channel; `connection_churn_metrics` includes `rabbitmq_detailed_connections_opened_total`, `rabbitmq_detailed_channels_opened_total`, and their corresponding closed counters.

**Avoid wrong inferences from metrics:**

- `confirmed_total` is **not** messages arriving in a specific queue or committed by consumers.
- `unroutable_returned_total` increments only when publishers set **mandatory** and messages are actually returned; a `mandatory=false` app can experience **drops** while returns read 0.
- A single publish can increment **published**, **confirmed**, and **unroutable returned**; the three counters are **not mutually exclusive**.
- Consider exchange → multiple queues: messages **entering queues** can exceed publishes into the exchange due to fan-out; never compare the two counts directly and cry "duplicates."
- Counters reset on broker restarts; use `rate(...)`/`increase(...)` instead of raw differences.
- If Prometheus does not scrape `/metrics/detailed`, `rabbitmq_detailed_*` metrics **will not appear** even if the plugin is enabled.

Source: <https://www.rabbitmq.com/docs/prometheus>.

### 6.4. Sample Prometheus Scrape Config for Detailed Exchange Metrics

```yaml
scrape_configs:
  - job_name: rabbitmq-exchange-detailed
    metrics_path: /metrics/detailed
    params:
      family: [exchange_metrics]
      vhost: [orders]
    static_configs:
      - targets:
          - rabbit-a1.internal:15692
          - rabbit-a2.internal:15692
          - rabbit-a3.internal:15692
```

This is an **illustrative scrape example**, not a production cluster config. Production should use service discovery, network ACLs, cluster labels, and TLS/auth. Avoid turning on every detailed family across tens of thousands of queues/channels unnecessarily; serialization overhead and series counts can be massive.

## 7. Java Client: Tracking Async Confirms Per Sequence

Standard RabbitMQ Java Client sequence:

1. Open a dedicated connection/channel for publishing.
2. Call `channel.confirmSelect()` before publishing.
3. Register a **confirm listener** for ACK/NACK and a **return listener**.
4. Before each publish, grab `channel.getNextPublishSeqNo()` and record start time/`eventId` in a map **keyed by sequence number**.
5. Publish with `mandatory=true` when the contract requires routing to at least one queue.
6. Upon confirm, remove confirmed pending entries, compute duration, and classify outcome.
7. On deadline expiration or channel closure, mark unresolved entries **UNKNOWN** and hand them to bounded recovery.

### 7.1. A Confirm Can ACK Multiple Messages at Once

RabbitMQ sends a `basic.ack` with `deliveryTag=42` and `multiple=true`: this means **every unconfirmed publisher sequence up to and including 42** on **that channel** is ACKed. If code only deletes entry `42`, entries `1..41` leak in the map forever and the inflight gauge climbs falsely.

Conversely, `multiple=false` confirms only that exact sequence. Confirms can arrive out of publish order, so never assume callbacks fire strictly sequentially.

### 7.2. A Publisher Class with Micrometer Telemetry

Java 17+ example using `com.rabbitmq:amqp-client` and `io.micrometer:micrometer-core`. In Spring Boot apps, `MeterRegistry` can be injected from Actuator/Prometheus. The code below demonstrates a **dedicated publisher, single publish caller thread, single channel**; production needs a retry scheduler/outbox and lifecycle-managed shutdown.

**`ObservedPublisher.java`**

```java
package example.rabbitmq.observability;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ObservedPublisher {
    private record Pending(
            String eventId,
            long startedNs,
            AtomicBoolean returned) {}

    private final Channel channel;
    private final MeterRegistry metrics;

    // Sequence numbers apply only within the current channel instance.
    private final ConcurrentNavigableMap<Long, Pending> pending =
            new ConcurrentSkipListMap<>();

    // basic.return does not carry publish sequence number; correlate by
    // unique messageId among currently outstanding messages.
    private final ConcurrentHashMap<String, Pending> byMessageId =
            new ConcurrentHashMap<>();

    public ObservedPublisher(Channel channel, MeterRegistry metrics)
            throws IOException {
        this.channel = channel;
        this.metrics = metrics;

        channel.confirmSelect();
        channel.addConfirmListener(
                (sequence, multiple) -> settle(sequence, multiple, true),
                (sequence, multiple) -> settle(sequence, multiple, false));

        channel.addReturnListener((replyCode, replyText, exchange,
                routingKey, props, body) -> {
            String id = props.getMessageId();
            Pending p = id == null ? null : byMessageId.get(id);
            if (p != null) {
                p.returned().set(true);
            }
            metrics.counter("app.rabbitmq.publisher.returns",
                    "code", Integer.toString(replyCode)).increment();
            // Controlled logging: id, exchange, routing group, replyCode.
            // Never log raw body or credentials here.
        });

        channel.addShutdownListener(cause -> {
            // Broker may have received publishes; remaining entries are UNKNOWN,
            // NEVER classify them as NACK or "definitely lost".
            pending.forEach((seq, p) -> {
                if (pending.remove(seq, p)) {
                    byMessageId.remove(p.eventId(), p);
                    outcome("unknown_channel_closed");
                }
            });
        });

        Gauge.builder("app.rabbitmq.publisher.inflight",
                pending, ConcurrentNavigableMap::size)
                .register(metrics);
    }

    // Call sequentially from ONE publish thread for this channel.
    public synchronized void publish(String eventId,
            String exchange, String routingKey, byte[] body)
            throws IOException {
        if (eventId == null || eventId.isBlank()) {
            metrics.counter("app.rabbitmq.publisher.preflight.errors")
                    .increment();
            throw new IllegalArgumentException("eventId required");
        }

        Pending p = new Pending(
                eventId, System.nanoTime(), new AtomicBoolean());
        if (byMessageId.putIfAbsent(eventId, p) != null) {
            throw new IllegalStateException(
                    "Same eventId already outstanding");
        }

        long sequence = channel.getNextPublishSeqNo();
        pending.put(sequence, p);
        metrics.counter("app.rabbitmq.publisher.attempts").increment();

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        try {
            channel.basicPublish(
                    exchange, routingKey, true, props, body);
        } catch (IOException | RuntimeException e) {
            // Even when API throws, do not assume the frame never reached the broker.
            if (pending.remove(sequence, p)) {
                byMessageId.remove(eventId, p);
                outcome("unknown_send_exception");
            }
            throw e;
        }
    }

    private void settle(long sequence, boolean multiple, boolean ack) {
        if (multiple) {
            while (true) {
                var first = pending.firstEntry();
                if (first == null || first.getKey() > sequence) {
                    break;
                }
                if (pending.remove(first.getKey(), first.getValue())) {
                    complete(first.getValue(), ack);
                }
            }
        } else {
            Pending p = pending.remove(sequence);
            if (p != null) {
                complete(p, ack);
            }
        }
    }

    private void complete(Pending p, boolean ack) {
        byMessageId.remove(p.eventId(), p);
        String state = !ack ? "nack"
                : p.returned().get() ? "returned_confirmed"
                : "ack_routed";

        outcome(state);
        long elapsedNs = System.nanoTime() - p.startedNs();
        Timer.builder("app.rabbitmq.publisher.confirm.latency")
                .tag("outcome", state)
                .publishPercentileHistogram()
                .register(metrics)
                .record(elapsedNs, TimeUnit.NANOSECONDS);
    }

    private void outcome(String state) {
        metrics.counter("app.rabbitmq.publisher.outcomes",
                "outcome", state).increment();
    }
}
```

This code clearly demonstrates three essentials: **ACK/NACK by confirm sequence**, **returns by messageId**, and **timer started right before publish**. `returned_confirmed` is a **routing failure** outcome even though the broker sent a confirm ACK.

### 7.3. Intentional Limitations of This Example

- A `Channel` should not be used concurrently by multiple publisher threads. `synchronized` only protects callers going through **this wrapper instance**, not code holding a raw channel reference and publishing directly.
- `getNextPublishSeqNo()` must be captured **before `basicPublish`** on the same confirm-mode channel. Sequences reset when a channel is replaced.
- `basic.return` lacks the publish sequence number; the example correlates via `messageId` unique among outstanding entries. If concurrent attempts could share the **same `eventId`**, attach a **per-attempt ID in message properties/headers** for unambiguous correlation.
- This snippet reuses `messageId` as correlation ID for simplicity. In production, **logical `eventId`** stays immutable across retries while **`attemptId`** differs per attempt; persist both and pass `attemptId` in a standard internal header.
- `basic.return` is sent before its corresponding confirm under RabbitMQ semantics. Across multiple channels/callbacks, do not mix streams without clear correlation.
- `pending` and `byMessageId` need **bounded capacity**, a timeout sweeper, and outbox/recovery so slow confirms cannot retain entries indefinitely. The code above **does not implement a timeout sweeper**; the gauge merely surfaces buildup.
- Avoid synchronous I/O, DB writes, or retry publishes directly inside confirm/return callbacks; offload work to an executor/bounded queue so the network I/O loop is not blocked.
- If the channel closes, unresolved messages remain **UNKNOWN**; code records the outcome without blindly resending. Implement reconciliation and retries preserving the logical event ID.
- `mandatory=true` does not prove a **specific queue** received the message, especially when alternate exchanges exist. Validate topology and destination business contracts.

### 7.4. What Happens When Returns Are 0 While Broker Dropped > 0?

If a publisher version omits `mandatory=true`, unroutable messages are dropped or alternate-routed **without sending `basic.return`**. Then:

```text
publisher_returns_total   = 0
broker_unroutable_dropped = rising
publisher_confirm_ack     = still rising
```

That is why dashboards must track **both broker counters** and publisher configuration. High ACK rates can hide misrouted keys for a long time.

## 8. Spring Boot/Spring AMQP: Measuring Confirm Latency with `CorrelationData`

Most Java apps use `RabbitTemplate` via Spring AMQP. Since Spring AMQP 2.2+, `CorrelationData.getFuture()` returns a `CompletableFuture<CorrelationData.Confirm>`, tracking per-publish confirms and correlated returns without manually managing sequence maps.

### 8.1. Enabling Confirms, Returns, and Mandatory

**Spring Boot 3.5.x / RabbitMQ AMQP 0-9-1** example:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: observability_lab
    # Username/password via secret/env; never hardcode credentials.
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-service
```

Dependencies typically include `spring-boot-starter-amqp`, `spring-boot-starter-actuator`, and `micrometer-registry-prometheus` under the **Spring Boot 3.x** BOM. On **Spring Boot 4.x**, the RabbitMQ AMQP 0-9-1 starter is `spring-boot-starter-rabbitmq` (do not confuse with AMQP 1.0); `spring.rabbitmq.*` properties still apply for RabbitMQ 0-9-1.

| Property | Effect |
| --- | --- |
| `publisher-confirm-type: correlated` | Enables per-`CorrelationData` confirms rather than simple confirms |
| `publisher-returns: true` | Allows Spring to receive returned messages |
| `template.mandatory: true` | Sets `mandatory` on `RabbitTemplate` publishes |
| `management.endpoints.web.exposure...` | Exposes application metrics via Actuator where permitted |

**Enabling `mandatory` alone is not enough.** You also need `publisher-returns=true` plus callbacks or `CorrelationData.getReturn()` to actually observe returned messages. **Enabling returns alone is also insufficient** if the publisher does not set `mandatory`.

### 8.2. Publisher Example with Outcome Classification and Micrometer

**`OrderEventPublisher.java`** (Spring Boot 3.5.x, Java 17+; `RabbitTemplate` auto-configured with the properties above):

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

@Component
public final class OrderEventPublisher {

    public record PublishResult(String outcome, String reason) {}

    private final RabbitTemplate rabbit;
    private final MeterRegistry metrics;

    public OrderEventPublisher(
            RabbitTemplate rabbit, MeterRegistry metrics) {
        this.rabbit = rabbit;
        this.metrics = metrics;
    }

    // JSON payload has already been serialized/validated.
    public CompletableFuture<PublishResult> publish(
            String eventId, String routingKey, byte[] jsonBody) {

        // CorrelationData ID is the ATTEMPT ID, not logical event ID.
        // Since E1 may be retried, each attempt needs its own correlation.
        CorrelationData correlation = new CorrelationData(
                UUID.randomUUID().toString());

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId); // E1 stays stable across retries.
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        Message message = new Message(jsonBody, props);

        long startedNs = System.nanoTime();
        metrics.counter("app.rabbitmq.publisher.attempts").increment();

        try {
            rabbit.send("orders.events", routingKey, message, correlation);
        } catch (RuntimeException ex) {
            // Exception in send path does not prove the broker never received it.
            metrics.counter("app.rabbitmq.publisher.outcomes",
                    "outcome", "unknown_send_exception").increment();
            return CompletableFuture.completedFuture(
                    new PublishResult(
                            "unknown_send_exception",
                            ex.getClass().getSimpleName()));
        }

        // Deadline is app wait limit; never convert timeout into NACK.
        return correlation.getFuture()
                .orTimeout(10, TimeUnit.SECONDS)
                .handle((confirm, error) -> {
                    String outcome;
                    String reason = "";

                    if (error != null) {
                        outcome = "unknown_timeout_or_channel_close";
                        reason = error.getClass().getSimpleName();
                    } else if (!confirm.isAck()) {
                        outcome = "nack";
                        reason = confirm.getReason() == null
                                ? "" : confirm.getReason();
                    } else if (correlation.getReturn() != null) {
                        outcome = "returned_confirmed";
                        reason = "unroutable";
                    } else {
                        outcome = "ack_routed";
                    }

                    metrics.counter("app.rabbitmq.publisher.outcomes",
                            "outcome", outcome).increment();

                    // Do not add timeouts to confirm latency histogram:
                    // a timeout is a censored observation.
                    if (error == null) {
                        Timer.builder("app.rabbitmq.publisher.confirm.latency")
                                .tag("outcome", outcome)
                                .publishPercentileHistogram()
                                .register(metrics)
                                .record(System.nanoTime() - startedNs,
                                        TimeUnit.NANOSECONDS);
                    }
                    return new PublishResult(outcome, reason);
                });
    }
}
```

**Key notes on `CorrelationData`:**

- `CorrelationData` needs a **per-attempt** ID for reliable return correlation; logical `eventId` remains constant in body/properties.
- With `publisher-confirm-type=correlated` and returns enabled, `correlation.getReturn()` is populated **before** the future resolves with the confirm per Spring AMQP's contract, so after ACK you can inspect `getReturn()` before concluding success.
- When `confirm.isAck()==false`, it is a publish NACK or framework channel-error signal, not a routing return.
- `orTimeout(...)` sets a deadline on the future; **the broker may still ACK past the deadline**. Apps recording UNKNOWN must not mark the event "definitely failed." With an outbox, manage state/reconciliation explicitly without deleting events lacking a safe outcome.
- This minimal example returns `PublishResult` without persisting pending state to a durable store or bounded retry queue. When production cannot lose events on process crash, use a **transactional outbox** to record publish intent and mark sent only after an **ACK with no return**, paired with downstream idempotency.
- In Spring AMQP, `RabbitTemplate` has **template-wide** confirm/return callbacks, one of each type. Registering competing components via `setReturnsCallback` can overwrite telemetry or business logic. Use one owning component or `CorrelationData` as shown above.

### 8.3. Do Not Confuse Spring Auto-Observation with This Metric

Spring Boot/Spring AMQP supports Micrometer Observation/tracing, e.g., `spring.rabbitmq.template.observation-enabled=true` in supported versions. Observation tracks the **`RabbitTemplate.send` call** and span context, but **does not guarantee the span closes at the exact moment the broker publisher confirm arrives**. For true **confirm latency**, correlate and measure up to ACK/NACK as shown above.

If enabling both tracing and custom metrics, avoid naming two differently scoped timers identically. For example:

```text
rabbitmq.template.send.duration        = time spent in send method
app.rabbitmq.publisher.confirm.latency = time waiting for broker confirm
app.rabbitmq.publisher.outcomes        = ACK/RETURN/NACK/UNKNOWN classification
```

These are **illustrative logical names**: verify actual meter names emitted by your Spring Boot/Micrometer version rather than assuming `rabbitmq.template.send.duration` is always produced by the framework.

## 9. PromQL/Grafana: What Belongs on One Dashboard?

A useful dashboard correlates **volume**, **confirmed latency**, **routing failures**, **unknown outcomes**, **broker resources**, and **consumer/business output** over the same time window.

### 9.1. Application-Side PromQL (Micrometer Examples)

These queries assume `ObservedPublisher` or `OrderEventPublisher` above with a Prometheus-compatible `MeterRegistry`:

**Publish attempt rate / second:**

```promql
sum(rate(app_rabbitmq_publisher_attempts_total[5m]))
```

**Publisher ACK-routed rate / second:**

```promql
sum(rate(app_rabbitmq_publisher_outcomes_total{
  outcome="ack_routed"
}[5m]))
```

**Return count and return ratio over 5 minutes:**

```promql
sum(increase(app_rabbitmq_publisher_outcomes_total{
  outcome="returned_confirmed"
}[5m]))
```

```promql
sum(rate(app_rabbitmq_publisher_outcomes_total{
  outcome="returned_confirmed"
}[5m]))
/
clamp_min(sum(rate(app_rabbitmq_publisher_attempts_total[5m])), 1e-9)
```

**NACK or UNKNOWN rate:**

```promql
sum by (outcome) (
  rate(app_rabbitmq_publisher_outcomes_total{
    outcome=~"nack|unknown.*"
  }[5m])
)
```

**Confirm p95 and p99 (computed from histogram):**

```promql
histogram_quantile(
  0.95,
  sum by (le, outcome) (
    rate(app_rabbitmq_publisher_confirm_latency_seconds_bucket[5m])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by (le, outcome) (
    rate(app_rabbitmq_publisher_confirm_latency_seconds_bucket[5m])
  )
)
```

**Outstanding confirms:**

```promql
sum(app_rabbitmq_publisher_inflight)
```

These Prometheus names follow Micrometer's typical dot-to-snake_case conversion, appending `_seconds_bucket` for `Timer` and `_total` for `Counter`. **Verify `/actuator/prometheus` in your environment**: registry naming conventions, prefixes, and tags can vary.

### 9.2. RabbitMQ Broker-Side PromQL

After scraping `/metrics/detailed?family=exchange_metrics`:

```promql
# Publish rate entering exchange (across scraped nodes):
sum by (exchange) (
  rate(rabbitmq_detailed_exchange_messages_published_total[5m])
)
```

```promql
# Broker-confirmed publish rate:
sum by (exchange) (
  rate(rabbitmq_detailed_exchange_messages_confirmed_total[5m])
)
```

```promql
# Returned mandatory message rate:
sum by (exchange) (
  rate(rabbitmq_detailed_exchange_messages_unroutable_returned_total[5m])
)
```

```promql
# Dropped unroutable message rate when mandatory=false:
sum by (exchange) (
  rate(rabbitmq_detailed_exchange_messages_unroutable_dropped_total[5m])
)
```

In real PromQL, `exchange`/`vhost`/`cluster` labels depend on scrape targets/relabelling and exporter version; verify actual series before copying dashboards. **Never sum metrics already aggregated per node as if each node held a distinct share of a cluster total**: inspect endpoint/label semantics to avoid double-counting.

### 9.3. Never Naively Subtract Published − Confirmed to Count Lost Messages

Suppose in 1 minute:

```text
published = 10,000
confirmed =  9,980
returned  =     25
dropped   =      0
```

You cannot conclude "20 messages were lost":

- Some publisher confirms may still be **in-flight** and arrive in the next minute.
- `returned` can overlap **inside** `confirmed`, rather than forming a disjoint set to add/subtract mechanically.
- Broker and producer counters capture events at different moments, with independent resets and scrape intervals.
- Messages can fan out to **multiple queues**, and consumer lag can persist after confirms.

To detect **lost logical events**, audit `eventId`s sent/confirmed/consumed or inspect outbox/inbox tables alongside queues/DLQs/replays. Counters are monitoring and investigative signals, not a per-event reconciliation ledger.

## 10. Designing Alerts and SLOs for Publishers

No single p99 or rate threshold fits every RabbitMQ deployment. A cross-AZ quorum queue with disk persistence and high publish volume has a different latency profile from a small classic lab queue. Set thresholds from **business SLAs**, benchmark baselines, and error budgets.

| Signal | **Hypothetical Lab-Testing** Threshold | Severity | Action |
| --- | --- | --- | --- |
| Return rate | `> 0` for business exchanges forbidding unroutable over 5 min | High | Inspect routing keys, bindings, topology, `mandatory` |
| Unroutable dropped | `> 0` over 5 min | High | Check publishers missing `mandatory` and alternate exchanges |
| NACK rate | `> 0` sustained | High | Inspect broker errors, queue/quorum, and node logs |
| UNKNOWN/timeout | `> 10` attempts/5 min | High | Check connections, publisher confirms, outbox/retries |
| p99 confirm latency | `> 500 ms` for 10 min | Investigation warning | Compare baseline, disk, quorum, network, workload |
| Inflight confirms | `> 1,000` / instance sustained | Warning | Inspect pending age, callbacks, publisher throughput |
| Connection/channel churn | Abnormal rise over baseline | Warning | Connection pools, reconnect storms, channel leaks |
| Broker resource alarm | Any unrecovered real alarm | High | Inspect memory/disk and flow control |

**These table numbers are not universal RabbitMQ SLO recommendations.** On a payment system, a single mandatory return may warrant immediate paging; on a topic exchange where unsubscribed events are intentionally ignored, return alerts may not apply.

### 10.1. Example Prometheus Alerting Rules

```yaml
groups:
  - name: rabbitmq-publisher-observability
    rules:
      - alert: OrderPublisherUnroutable
        expr: |
          sum(rate(app_rabbitmq_publisher_outcomes_total{
            outcome="returned_confirmed"
          }[5m])) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Publisher returning unroutable messages"

      - alert: OrderPublisherUnknownOutcomes
        expr: |
          sum(increase(app_rabbitmq_publisher_outcomes_total{
            outcome=~"unknown.*"
          }[5m])) > 10
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Multiple publish attempts have unknown outcomes"
```

These are **syntax templates**: in production, filter/group by `service`/`cluster`/`environment` labels so one high-volume service does not mask or mix with another. Alerts need runbook links, owners/teams, silence rules, and alert-storm safeguards.

### 10.2. Alerting When Traffic Disappears?

`rate(return_total) == 0` does not mean the system is healthy: the publisher might be **unable to send anything at all**. Add:

- Publisher attempt rate abnormally below expected workload.
- Rising outbox pending count and **oldest unsent event age**.
- Zero confirms arriving while inflight climbs.
- End-to-end synthetic probes or canary transactions where appropriate.
- Falling consumer/business throughput even if the broker reports confirms.

A strong operational dashboard catches both **error spikes** and **abnormal silence**.

## 11. Diagnosing Slow Confirms: Pinpointing the Bottleneck

Publisher confirm latency is the sum of sequential stages:

```mermaid
flowchart LR
    APP["App encode / scheduling"] --> SOCKET["Client channel + TCP/TLS"]
    SOCKET --> ROUTE["Exchange routing"]
    ROUTE --> Q["Queue leader / storage"]
    Q --> REPL["Quorum replication or disk"]
    REPL --> ACK["Broker ACK"]
    ACK --> CALLBACK["Client callback thread"]
```

Do not tweak publisher batch sizes or timeouts just because p99 spiked once. First check for **returns/UNKNOWNs**, then inspect broker and consumers.

### 11.1. Symptom-to-Cause Matrix

| Symptom | Common Causes | Additional Signals | Priority Action |
| --- | --- | --- | --- |
| Many ACKs, rising returns | Wrong routing key, missing binding, or deleted queue | `NO_ROUTE`, broker unroutable returned | Verify exchange, queue, bindings, and `mandatory` |
| Many ACKs, broker dropped rising, return = 0 | `mandatory=false` | Broker unroutable dropped | Fix returns config; evaluate alternate exchange |
| `basicPublish` throws, channel closes | Nonexistent exchange, `PRECONDITION_FAILED`, or I/O | Broker channel exception/log | Never reuse closed channel; fix topology |
| Abnormal NACKs | Broker internal failure handling publish | NACK callback, server logs | Inspect queue/node/cluster; retain event for retry |
| Confirm latency rising while returns steady | Disk/fsync, quorum replication, network, flow control | Disk I/O, quorum member lag, resource alarms | Inspect node metrics and topology |
| Inflight rising, confirm rate dropping | Broker congestion, fast publisher, network stall, blocked callback | Rising pending age, network RTT | Apply backpressure, cap outstanding, inspect link |
| Timeouts rising during broker failover | Leader election / reconnects | Channel shutdown, connection churn | Allow recovery, bounded retry by event ID |
| p99 rising while p50 normal | Tail latency from disk batches, one slow AZ, hot node | Per-node metrics/latency breakdown | Inspect specific node/queue type |
| Low ACKs while consumer backlog large | Slow consumers do not directly govern confirms | Ready/unacked rising; publishes still ACK | Separate producer acceptance from consumer processing |
| Callback metrics silent after deploy | Confirm mode disabled or callback missing | Attempts rising, outstanding rising, zero confirms | Check `confirm.select`, Spring correlated config |
| Return metric 0 yet users miss events | Non-mandatory drop, wrong exchange, consumer failure | Broker dropped, DLQ, audit IDs | Reconstruct end-to-end flow |

### 11.2. Ordered Investigation Workflow

1. **Bound the timeframe**: when did it start, which instance/service/exchange/vhost?
2. **Verify attempt volume**: are messages actually being sent, or did the producer stall pre-publish?
3. **Inspect outcome breakdown**: `ACK_ROUTED`, `RETURNED_CONFIRMED`, `NACKED`, and `UNKNOWN`.
4. **Check latency percentiles and inflight**: is p95/p99 climbing, and what is the oldest pending age?
5. **Cross-check broker metrics**: exchange published/confirmed/returned/dropped, node disk/RAM alarms, queue/quorum health.
6. **Verify topology**: does the exchange exist; do type/routing keys/bindings/alternate exchanges match?
7. **Inspect client**: reconnects, channel churn, TLS/DNS, cache/pool, timeouts, and callback executor.
8. **Inspect consumer/DLQ** if broker accepted publishes: did business commits succeed?
9. **Isolate event IDs** via logs/audits and plan idempotent retries/replays.
10. **Verify post-fix**: did confirm p99, UNKNOWN rate, return count, and business delivery recover?

### 11.3. Why Do Disk, Quorum, and Node Alarms Raise Latency?

Publisher confirms on persistent messages routed to durable queues reflect broker persistence progress; quorum queues require majority consensus. When disks saturate, nodes run short on I/O, inter-node replication lags, or leader elections occur, confirms arrive late or miss app deadlines. <https://www.rabbitmq.com/docs/confirms>

RabbitMQ uses **memory/disk alarms** and connection blocking to protect resource-constrained nodes. Once a connection is blocked, clients slow dramatically, hit write timeouts, or fail; track blocked/unblocked events and disk/memory metrics instead of merely raising app timeouts. <https://www.rabbitmq.com/docs/alarms>

Never induce a disk alarm in production to reproduce issues; use a lab broker or an isolated fault-injection environment with safe recovery.

## 12. Testing Telemetry with Controlled Scenarios

The labs below use an **isolated** broker/vhost, never touching live queues. Run RabbitMQ via Testcontainers or a dedicated lab broker. The goal is **verifying observability signals**, not merely sending test traffic.

### 12.1. Preparing Topology

Assume vhost `observability_lab` has one topic exchange and one queue:

```java
// Run with a Channel on the lab broker, vhost observability_lab.
channel.exchangeDeclare("orders.events", "topic", true);
channel.queueDeclare("orders.events.received", true, false, false, null);
channel.queueBind("orders.events.received",
        "orders.events", "orders.created");
```

Configure a **dedicated publisher channel** with `confirmSelect` and a return listener, or use the Spring Boot properties from Section 8. When inspecting queue depth, temporarily **keep consumers stopped** so messages stay queued, then clean up the lab queue afterward.

### 12.2. Case A — Successful Routed Publish

1. Publish JSON with routing key `orders.created` and `mandatory=true`.
2. Enable publisher confirms; wait for ACK with a finite deadline.
3. Assert **zero returns** for the attempt; verify the broker queue holds the message with matching ID.
4. Confirm `publish_attempt_total` incremented by 1, `ack_routed` by 1, and `returned_confirmed` stayed unchanged.
5. Verify the confirm latency histogram recorded an ACK sample.

### 12.3. Case B — Exchange Exists Without Matching Binding

1. Keep exchange `orders.events` and publish with `routingKey=orders.not-matched`.
2. Set `mandatory=true` with a registered return listener.
3. **Expected:** `basic.return` (`NO_ROUTE`) arrives, followed potentially by a publisher **ACK**.
4. Record **one** `returned_confirmed` outcome, never `ack_routed`.
5. Broker metric `rabbitmq_detailed_exchange_messages_unroutable_returned_total` increments when scraped properly.
6. This test proves **ACK does not equal routed**.

**Illustrative Spring AMQP JUnit 5 test** (requires Testcontainers broker and pre-declared topology):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

@SpringBootTest
class UnroutableConfirmIT {
    private final RabbitTemplate template;

    @Autowired
    UnroutableConfirmIT(RabbitTemplate template) {
        this.template = template;
    }

    @Test
    void mandatoryUnroutableIsReturnedButCanBeAcked()
            throws Exception {
        // RabbitMQ Testcontainers, existing exchange, and mandatory returns
        // must be configured in the test ApplicationContext beforehand.
        CorrelationData cd = new CorrelationData(
                UUID.randomUUID().toString());
        template.convertAndSend(
                "orders.events", "orders.unmatched",
                "sample", cd);

        var confirm = cd.getFuture().get(10, TimeUnit.SECONDS);
        assertTrue(confirm.isAck());
        assertNotNull(cd.getReturn(), "Expected basic.return for NO_ROUTE");
        assertEquals("NO_ROUTE", cd.getReturn().getReplyText());
    }
}
```

**Prerequisites:** `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`, exchange exists, and route matches no queue or alternate exchange. `@SpringBootTest` and `@Autowired` handle injection, while the test still requires configuring RabbitMQ Testcontainers or a lab broker and topology fixtures.

### 12.4. Case C — Non-Mandatory Publish Dropped

1. Publish with routing key `orders.unmatched` and **`mandatory=false`**.
2. The broker may still send a confirm ACK without any return.
3. App metrics classifying by ACK alone **fail to catch the drop**, whereas broker `rabbitmq_detailed_exchange_messages_unroutable_dropped_total` rises.
4. Restore `mandatory=true` and verify production has return handling wherever guaranteed routing is required.

### 12.5. Case D — Nonexistent Exchange

1. Publish to `exchange=orders.missing` with `mandatory=true` on a **dedicated lab channel**.
2. **Expected:** Broker raises a `NOT_FOUND` channel error and closes the channel.
3. Count channel shutdown/protocol errors and mark pending confirms `UNKNOWN_OR_FAILED` per observed outcome; **do not** assume a `NO_ROUTE` return occurred.
4. **Never reuse the closed channel**; open a new channel after fixing the exchange/bindings.

### 12.6. Case E — Broker Timeout / Connection Lost

1. Publish a persistent message with an `eventId` to the test queue.
2. Inject a network fault or stop the broker **after publishing begins but before confirm arrives** (lab only, never production).
3. Record exact state: did ACK, NACK, or **UNKNOWN** occur before link loss?
4. On UNKNOWN, **do not declare the message lost**. Restart the broker, reconcile queue/audit IDs, and if retrying, keep the same `eventId` with consumer deduplication.
5. Verify `unknown_*` counters and pending gauges; after recovery, ensure no orphaned pending entries leak forever.

### 12.7. Case F — Confirm Latency Spiking Under Load

1. Establish a baseline with one publisher, a durable queue, and batches of persistent messages.
2. Increase publish rate/batch size **within safe bounds** or vary queue type in the lab; never exhaust disk space.
3. Capture histograms, confirm throughput, inflight counts, and broker disk I/O / quorum metrics.
4. Compare p50/p95/p99 for per-message sequential `waitForConfirmsOrDie` vs. async confirms/batching; **waiting synchronously per message** sharply limits throughput.
5. Verify you never treat high ACK rates as proof that consumers processed events.

### 12.8. Expected Test Matrix

| Scenario | `ACK` | `RETURN` | Channel Closed | Primary Outcome |
| --- | :---: | :---: | :---: | --- |
| Valid exchange + matching queue | Yes | No | No | `ack_routed` |
| Valid exchange + no route + mandatory | Possible/Yes per broker | **Yes** | No | `returned_confirmed` |
| Valid exchange + no route + non-mandatory | Possible/Yes | No | No | Broker `unroutable_dropped` |
| Nonexistent exchange | No normal confirm expected | No | **Yes** | `unknown/channel_error` |
| Link lost before confirm | Unknown | Unknown | Possible | `unknown` |
| Quorum leader failover | Delayed/timeout possible | No if routed | Possible | Tail latency and retries |

Verify every scenario with **logs + app metrics + broker metrics + queue state**, never a single assertion on the send call.

## 13. Retries and UNKNOWN Outcomes: Counting Accurately and Retrying Safely

In distributed messaging, **receiving no confirm** leaves at least two possibilities: the broker never persisted the message, or the broker persisted it and the ACK frame failed to reach the publisher. If an app **drops the message** assuming it was sent, business data is lost. If it **resends without idempotency**, duplicates execute.

### 13.1. State Model for One Logical Event

```mermaid
flowchart TD
    NEW["Outbox/event E1: PENDING"] --> SEND["Attempt #1 publish"]
    SEND --> CF{"ACK + no return?"}
    CF -->|"Yes"| SENT["MARK SENT<br/>after broker confirm"]
    CF -->|"Return"| ROUTE["Routing failure<br/>repair topology / quarantine"]
    CF -->|"NACK"| RETRY["Retryable failure<br/>backoff + limit"]
    CF -->|"Timeout/lost connection"| UNCERTAIN["UNKNOWN<br/>broker may have received"]
    UNCERTAIN --> RECON["Reconcile / retry<br/>keep same eventId E1"]
    RETRY --> SEND2["Attempt #2"]
    RECON --> SEND2
    SEND2 --> CF2{"ACK + route?"}
    CF2 -->|"Yes"| SENT
    CF2 -->|"No"| RETRY
    SENT --> INBOX["Consumer idempotency<br/>unique E1"]
```

**One logical event `E1` can spawn multiple attempts.** Maintain two metric tiers:

| Tier | Key | Metrics |
| --- | --- | --- |
| Attempt | Unique `attemptId` per send | attempts/ACK/return/NACK/timeout/latency |
| Logical event | `eventId` stable across retries | pending/confirmed/failed permanently, oldest event age, retry count |

A system retrying 3 times per event while reporting only `publish_success_total=1` conceals a high error rate. Conversely, broker publish rates include **all 3 attempts** even though only one logical event needs processing.

### 13.2. Strategy Per Failure Type

| Outcome | Application Action | Retry? |
| --- | --- | --- |
| `FAILED_BEFORE_SEND` | Fix data/serializer; quarantine invalid payload | Never blindly retry bad payloads |
| `RETURNED_CONFIRMED` | Inspect exchange/bindings/routing; fix topology or business bug | Only after routing is fixed |
| `NACKED` | Investigate broker; bounded retry with backoff | Possibly after broker stabilizes |
| `SEND_EXCEPTION_UNKNOWN` | Reconcile `eventId` and retry idempotently | Yes, per at-least-once policy |
| `TIMEOUT_UNKNOWN` | Keep outbox pending, wait briefly for late confirm/reconnect, reconcile | Possibly; accept duplicates |
| `ACK_ROUTED` | Mark publish intent fulfilled per contract | Do not retry the same attempt |

When a publisher receives a confirm ACK yet the consumer keeps failing, that is a **separate flow**: handle retries/DLQs on the consumer side. Never have the producer endlessly republish the same event just because a downstream business table has not updated yet; that triggers duplicate storms.

### 13.3. Why Cap Inflight Publishes?

If publish rate is 5,000 messages/s while the broker confirms only 4,000 messages/s, pending grows by **1,000 messages/s**. After 60 seconds, 60,000 pending entries hold `eventId`/payload/timestamp data in RAM.

A resilient publisher needs:

- Bounded outstanding messages via semaphore, bounded work queue, or batching window.
- **Backpressure** onto upstream producers or pausing dispatch while persisting to outbox when the cap is hit.
- Tracking both `publisher_inflight` and **oldest pending age**. Low pending count means little if one entry has been stuck for minutes.
- Deadlines and a sweeper cleaning pending entries cleanly: time out to UNKNOWN without emitting double terminal metrics when a late callback arrives.
- A fresh **channel generation** on reconnect so stale confirm sequence numbers never collide with new channels.
- Exponential backoff + jitter on retries and circuit breakers during broker/resource alarms.

Never retain large message bodies in the pending map just for logging. With a durable outbox, store `eventId`/attempt metadata so callbacks reference stored records while keeping heap bounded.

## 14. Runbook When Dashboards Alert

### 14.1. Useful Broker Inspection Commands

```bash
# On a RabbitMQ node with operator permissions:
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels name user vhost connection

# On the lab vhost or an authorized observable vhost:
rabbitmqctl list_exchanges -p observability_lab name type durable
rabbitmqctl list_bindings -p observability_lab \
  source_name destination_name routing_key
rabbitmqctl list_queues -p observability_lab \
  name type messages_ready messages_unacknowledged
```

Check Management UI: are Connections `blocked`/`blocking`, is Channel churn spiking, do exchange bindings match routing keys, and do queues/quorums have a healthy leader and members? In multi-node clusters, inspect all relevant nodes—not only the node your UI session happens to hit.

### 14.2. Runbook A — Returns Rising While Confirms Still ACK

1. Extract **`eventId`/`attemptId`** from structured logs and `replyCode`/`replyText` (e.g., `NO_ROUTE`) without printing sensitive payloads.
2. Verify the publisher specifies the right `exchange`, `routingKey`, and `mandatory=true`.
3. Confirm the exchange exists and its type (`direct`, `topic`, `headers`) matches the contract.
4. Inspect queue bindings and headers/routing patterns; was a queue deleted or placed in the wrong vhost?
5. If using an alternate exchange, confirm whether that fallback path is expected.
6. Repair topology via approved change processes; **only replay** messages after verifying the target path works.
7. Watch return rate drop, `ACK_ROUTED` rise, and consumers receive and process new events cleanly.

### 14.3. Runbook B — Confirm p99 Rising, In-Flight Rising

1. Compare p50/p95/p99 by service instance, node, exchange group, and queue type (if instrumented).
2. Inspect broker free disk, fsync/write I/O, resource alarms, network RTT, and quorum members.
3. Check blocked connection events; if the broker raised a memory/disk alarm, relieve pressure/apply backpressure rather than **merely raising timeouts**.
4. Check whether the app invokes sequential `waitForConfirmsOrDie` per message or runs blocking I/O in callbacks.
5. Check channel/connection churn and publisher factory caching; verify it is not opening connections per message.
6. Throttle publisher/bridge concurrency/prefetch if overloading the broker, retaining events in the outbox.
7. Only after establishing a clean baseline, tune batching/inflight/timeouts and re-measure end-to-end business latency.

### 14.4. Runbook C — Sudden Spike in UNKNOWNs

1. Inspect connection exceptions, channel shutdowns, TLS/DNS, broker restarts/failovers, heartbeats, and resource alarm logs.
2. Do not prematurely mark all messages FAILED; **the broker may have received some of them**.
3. Keep unconfirmed events in a replayable store without discarding `eventId`.
4. Wait for broker stabilization; apply exponential backoff retries with a max attempt cap.
5. Ensure downstream consumers enforce inbox/unique constraints to prevent duplicate side effects.
6. Reconcile logical IDs post-incident and confirm pending/outbox counts return to normal.

### 14.5. Observing Blocked/Unblocked Connections

The Java Client supports callbacks when RabbitMQ blocks a publisher due to memory/disk alarms:

```java
import com.rabbitmq.client.BlockedListener;

// After opening the publisher connection:
connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) {
        // Record metric/structured log; reason text may vary unpredictably.
        // Use a fixed "blocked" label rather than raw reason text.
        metrics.counter("app.rabbitmq.publisher.connection.events",
                "event", "blocked").increment();
    }

    @Override
    public void handleUnblocked() {
        metrics.counter("app.rabbitmq.publisher.connection.events",
                "event", "unblocked").increment();
    }
});
```

`metrics` is the application's `MeterRegistry`. In real code, method signatures may need `throws IOException` depending on the client interface/version, and callback thread-safety must be verified. These notifications report **connection blocking**, not per-message publisher confirms.

## 15. Anti-Patterns in Publisher Monitoring

### 15.1. Treating Exception-Free `send()` as Success

`basicPublish`/`RabbitTemplate.send` can finish client-side buffering before the broker ever confirms. **Never delete an outbox record** solely because send returned; wait for correlated confirms and check returns.

### 15.2. Counting `basic.return` as a Publisher NACK

A return is a **routing signal**. The broker may still send an ACK for that same message after the return because the exchange handled the publish. Distinguish `returned_confirmed` from `nack`, and avoid double-counting them as two failed messages for one attempt.

### 15.3. Concluding Zero Errors Because `return = 0`

With `mandatory=false`, unroutable messages can be dropped **with zero returns**; the broker records them in its dropped metric. With an alternate exchange, messages take another path without returning. Know your contract and destination topology.

### 15.4. Measuring "Confirm Latency" via API Call Duration

`RabbitTemplate.send` returning does not mean the confirm arrived. Measure `System.nanoTime()` from just before publish until the confirm callback/future completes—never wrap only the synchronous send call and label it confirm latency.

### 15.5. Using Averages Instead of Histograms

A 20 ms average can hide a 2-second p99. Capture histogram percentiles and pending age, breaking down by traffic/quorum type meaningfully without exploding cardinality.

### 15.6. Putting `eventId` in Prometheus Labels

Each event creates a brand-new time series, causing cardinality explosions, RAM pressure, and storage bloat. Keep `eventId`, `orderId`, and dynamic routing keys in controlled logs/traces—**not metric labels**.

### 15.7. Ignoring `multiple` in the Confirm Listener

An ACK with `multiple=true` can settle hundreds of pending publishes at once. Removing only the final sequence number leaks entries in the inflight gauge and triggers false timeouts and duplicate retries.

### 15.8. Sharing One `Channel` Across Publisher Threads

AMQP frames can interleave and corrupt sequence correlation. Use a channel per publisher worker or a managed connection/channel pool rather than sprinkling locks around and hoping it is safe.

### 15.9. Treating Timeout as "Definitely Not Persisted"

Connections can drop **after the broker commits but before the ACK reaches the client**. Retry with stable `eventId`/idempotency instead of minting a new UUID per retry. Never collapse NACK and timeout into one "nack_or_timeout" counter for business decisions.

### 15.10. Running Blocking I/O or Unmonitored Errors in Callbacks

Database writes or HTTP calls inside confirm callbacks stall the callback loop, inflate caller-observed histograms, and build up pending maps. Monitor callback executor saturation/errors and offload work to a bounded executor or outbox-state worker.

### 15.11. Confusing Producer ACK with Consumer/Business ACK

Broker acceptance of a persistent message does not prove the consumer succeeded. Dashboards for critical flows need producer confirms, queue health, consumer ACKs/DLQs, and **business commit audits**.

### 15.12. Double-Counting Metrics on Late Arrivals

An attempt times out to `TIMEOUT_UNKNOWN`, and a late ACK arrives afterward. If both paths increment `attempt_terminal_total` independently, "total outcomes" exceeds total attempts and confuses dashboards. Enforce atomic/idempotent state transitions for outcome metrics, record late confirms separately, and assert the invariant **one terminal outcome per attempt**.

## 16. Production Observability Readiness Checklist

| Item | Passing Criterion |
| --- | --- |
| Confirm mode | Java `confirm.select` or Spring `publisher-confirm-type=correlated` enabled |
| Mandatory returns | `mandatory=true` when contract requires routing, with return handler active |
| Correlation | Every attempt correlates confirms/returns; logical `eventId` stable across retries |
| Latency | Timer measures **up to publisher confirm**, p50/p95/p99 histograms; timeouts excluded |
| Outcome taxonomy | Separates ACK-routed, returned, NACK, send exception, timeout/unknown |
| Inflight | Gauge for pending + oldest pending age; bounded outstanding with backpressure |
| Broker metrics | Prometheus plugin scrapes node metrics and needed detailed exchange metrics |
| Routing | Alerts on returns/drops; exchanges, bindings, and alternate exchanges verified |
| Resource health | Memory/disk alarms, blocked connections, queue/quorum health, node churn |
| App metrics | Prometheus endpoint/registry using low-cardinality labels |
| Logs/traces | Event ID/attempt ID correlated; no raw PII/credentials logged |
| Retries | Bounded retries, backoff/jitter, outbox/inbox, and idempotent consumers |
| Alerting | Workload-specific SLOs, baselines, runbooks, and clear owners |
| CI integration | Tests cover success, return+ACK, dropped, channel error, and timeout UNKNOWN |
| Recovery | Restarts/channel generations do not leak pending maps or double-count metrics |

### 16.1. Minimum Six-Panel Dashboard

1. **Published vs. Confirmed rate** (broker and app, clearly noting scope).
2. **Confirm latency p50/p95/p99** (app histogram, separating at least ACK-routed from return/NACK).
3. **Returned vs. Dropped** (broker detailed exchange counters and app return outcomes).
4. **NACK, UNKNOWN, send exceptions** (classified by outcome, with counts).
5. **Inflight confirms and oldest pending age** (app), paired with reconnect/channel churn.
6. **Queue/quorum, disk/memory alarms, and consumer outcomes** (for business impact).

When an alert fires, the on-call engineer must pivot smoothly from panels to **runbooks and correlated event ID logs**. Knowing a chart turned red without locating the exchange, routing group, or instance means observability is still incomplete.

## 17. Capstone Lab: Observing Publishes from Application to Broker

**Environment:** RabbitMQ 4.x lab, Java 17+, JUnit 5, Spring Boot 3.5.x or direct Java Client, Micrometer/Actuator, and Prometheus/Grafana if available. On Spring Boot 4.x, use the matching AMQP 0-9-1 RabbitMQ starter. Always run labs in **isolated vhosts and queues** without endangering production data.

### Lab A — Establishing Confirm Latency Baseline

1. Create `observability_lab`, exchange `orders.events`, and durable queue `orders.events.received` bound with `orders.created`.
2. Enable confirms/returns/mandatory, `CorrelationData`, and timers.
3. Publish 100–1,000 **synthetic** messages with distinct event IDs and persistent delivery mode where appropriate.
4. Capture attempts, ACK-routed, NACK, returns, UNKNOWN, and p50/p95/p99 latency; verify terminal outcomes match finished attempts.
5. Test classic and quorum queues (if multi-node lab is available) to compare latency; never assume both queue types behave identically.
6. Record baseline alongside publish rate, message size, disk/network conditions, and broker version.

### Lab B — "ACKed Yet Never Reached Queue"

1. Send `orders.unmatched` to a valid exchange with `mandatory=true`.
2. Demonstrate `basic.return` followed potentially by a confirm ACK.
3. Verify `returned_confirmed` increments while **`ack_routed` does not** for that attempt.
4. Verify broker metric `unroutable_returned_total`.
5. Resend with `mandatory=false` on a **separate lab client**, proving the return callback stays silent while broker `unroutable_dropped_total` rises.
6. Conclude why dashboards watching publisher ACKs alone are unsafe.

### Lab C — Nonexistent Exchange

1. Open an isolated test connection/channel with confirm mode enabled.
2. Publish to `orders.no_such_exchange`.
3. Observe RabbitMQ closing the channel with a protocol exception, **without** a mandatory `NO_ROUTE` return.
4. Inspect `send exception`, `channel closed`, and pending UNKNOWN metrics, confirming the closed channel is never reused.
5. Create the exchange, reconnect on a fresh channel, send a valid event, and confirm post-recovery metrics stabilize.

### Lab D — Broker Interruption While Pending

1. Send a batch of persistent messages with fixed event IDs using async confirms and bounded inflight.
2. Stop the RabbitMQ node or simulate a TCP partition **strictly in an isolated lab**; record attempts lacking ACK/NACK.
3. Verify UNKNOWN counters, inflight age, connection errors, and blocked callbacks (if applicable).
4. Restore the broker; reconcile which message IDs reached the queue and which remain unresolved.
5. Retry UNKNOWNs via outbox/retry keeping the **same event ID** rather than minting new logical IDs.
6. Verify the idempotent consumer produces zero duplicate side effects per logical event.

### Lab E — Rising Confirm Latency and Dashboard Reading

1. Capture the Lab A baseline.
2. Increase publish rate/batch size in a controlled way or change queue type/replication factor in the lab without filling disks.
3. Compare confirm latency p50/p95/p99, inflight count, throughput, and broker disk/quorum metrics.
4. Compare async confirms against per-message `waitForConfirmsOrDie`, noting the throughput vs. code-simplicity trade-off.
5. Configure **hypothetical** alert thresholds and verify alerts fire and resolve as metrics shift.
6. Verify that "publish completed" on the app side differs from "consumer business commit."

### Lab F — Operational Drill: Triaging a Simulated Incident

Simulate three separate cases:

- **Case 1:** wrong routing key deployed; returns spike while confirms still ACK → inspect bindings.
- **Case 2:** broker blocked via simulated safe resource alarm or network stall → latency/inflight/UNKNOWN rise → inspect broker alarms/blocked connections.
- **Case 3:** consumer broken and DLQ growing while publisher confirms look normal → separate broker acceptance from business processing.

Each team writes a brief report using this template:

```text
Incident ID: publisher-lab-01
Time window: 10:00–10:15 UTC
Service / environment / exchange: order-service / lab / orders.events
Attempt rate: ...
ACK routed / Returned / NACK / UNKNOWN: ...
Confirm p50 / p95 / p99: ...
Broker routing/disk/quorum/alarms: ...
Consumer/DLQ/business result: ...
Hypothesis and evidence: ...
Recovery action: ...
Event IDs used for reconciliation: ...
Follow-up metrics/alerts: ...
```

**Pass criterion:** learners distinguish **broker acceptance, unroutable, NACK, and unknown outcome**, build dashboards with real percentiles, and prove post-timeout retries cause zero duplicate business side effects.

## 18. Self-Check Questions

1. Why does an exception-free `basicPublish` not prove a queue persisted the message?
2. How do a publisher confirm ACK and a consumer acknowledgement differ?
3. Can a `mandatory=true` publish with no matching route still receive a publisher ACK? Why?
4. How do failures differ between a **nonexistent exchange** and an existing exchange **missing a binding**?
5. How does `mandatory=false` alter return metrics for unroutable messages?
6. Why can a low p95 confirm latency still hide a serious issue?
7. What advantage does `System.nanoTime()` have over system wall-clock timestamps when computing confirm latency?
8. How do quorum queue ACKs depend on Raft members?
9. Is `deliveryTag` in a publisher confirm a global message ID?
10. Which pending entries must a `multiple=true` callback for sequence 42 settle?
11. Why should `eventId`, dynamic routing keys, and raw exception messages stay out of Prometheus labels?
12. Explain the difference between `publish_attempt_total` and the count of **logical events**.
13. How does `CorrelationData` help in Spring AMQP?
14. Which Spring Boot properties enable correlated confirms and returns?
15. Is `CorrelationData.getReturn()` populated before or after the confirm future completes when Spring return correlation is enabled?
16. Why is `RabbitTemplate.send` duration not necessarily confirm latency?
17. Which broker metrics report unroutable messages being **returned** or **dropped**?
18. Why must you never compute `published_total - confirmed_total` and treat the result as lost messages?
19. When a connection drops before confirm, can the producer know for sure the broker rejected the message?
20. Why must retries of an UNKNOWN message preserve the logical `eventId`?
21. When publisher NACKs, returns, and timeouts happen, which states should an outcome table track?
22. When inflight confirmations climb endlessly, what causes should you check and what backpressure applies?
23. How does a broker memory alarm affect publisher connections and confirm latency?
24. If the producer reports 100% ACKs while consumers fail to commit business data, which signals should you inspect?
25. Why must histograms sum bucket rates before calculating service-wide p99?
26. If an attempt times out and a late ACK arrives afterward, should both terminal outcome counters increment?

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm ACK/NACK, `multiple`, return-before-confirm, storage/quorum, ordering, and durability.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher lifecycle, channel errors, unroutable messages, resource alarms, and related metrics.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): plugin, `/metrics`, `/metrics/detailed`, exchange metrics, and efficient scraping.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): broker node, queue metrics, Management API, and production monitoring.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): blocked publishing connections and impact on throughput/safety.
- [RabbitMQ — Connection Blocked Notifications](https://www.rabbitmq.com/docs/connection-blocked): Java Client `BlockedListener`.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `confirmSelect`, `getNextPublishSeqNo`, `addConfirmListener`, and `addReturnListener`.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, correlated publisher confirms/returns, and `CorrelationData`.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, publisher confirms/returns, channel caching, and callback lifecycle.
- [Spring Boot — RabbitMQ AMQP 0-9-1](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configuration and matching starter for Spring Boot 3.x/4.x.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `publisher-confirm-type`, `publisher-returns`, `template.mandatory`, and Observation.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timers, histograms, percentiles, and duration measurement.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): `histogram_quantile` and bucket aggregation.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alerting expressions and `for`.

**Key takeaway:** To verify a RabbitMQ publisher is truly reliable, observe **ACK/NACK + mandatory returns + timeouts/UNKNOWN + confirm latency**—not send API invocation counts alone. Measure elapsed time up to **confirm** in callbacks/futures, correlate every attempt, monitor p95/p99 and pending counts, and reconcile broker `published/confirmed/unroutable` counters with queue, consumer, and business outcomes. Whenever no confirm arrives, **the outcome is uncertain**: keep the event replayable, retry with bounded backoff, and prevent duplicates with a stable identifier.
