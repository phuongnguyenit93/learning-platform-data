# Measuring Throughput, Latency, and Actual Message Size

## 1. Spring AMQP Performance Must Be Measured at the Right Boundaries

In a system using **Spring AMQP** with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, a publish operation can be fast while **the overall business processing remains slow**. The producer only issues the send command; the broker still has to route, persist data, possibly replicate the queue, and deliver to consumers; the consumer decodes the payload, executes a transaction, sends an ACK, and may retry.

Therefore, the question "How many messages per second can RabbitMQ handle?" needs to be broken down into measurable questions:

- How many messages per second did the producer **attempt to send**?
- How many messages per second did the broker **confirm as published**?
- How many messages were **routed to queues** and how many deliveries were dispatched to consumers?
- How many messages per second did the consumer **successfully complete business logic**, commit to the DB, and ACK?
- How long must users or downstream services wait **from the moment an event occurs until the business state takes effect**?
- How large is an actual message: **serialized body**, headers, metadata, protocol overhead, compressed size, and network load?
- When the arrival rate exceeds the processing rate, **how fast does the backlog grow**, and how does p95/p99 latency change?

This lesson belongs to the **Performance** chapter of the **SPRING_AMQP** module, continuing from configuring RabbitTemplate, @RabbitListener, exchange/queue/binding, publisher confirms, consumer acknowledgments, retry, dead-lettering, transactions, and observability to build asynchronous systems that are **correct and reliable**, not just ones with high benchmark numbers.

### Learning Objectives

After this lesson, you will be able to:

1. Define throughput, latency, queue waiting time, consumer processing time, and payload size **unambiguously**.
2. Use **Micrometer** to record message counts, bytes, latency histograms, and outcomes on Spring AMQP producers and consumers.
3. Observe **RabbitMQ Prometheus metrics** and reconcile them with application, DB, and infrastructure metrics.
4. Calculate arrival rate, departure rate, backlog growth/drain rate, and interpret p50/p95/p99.
5. Measure **actual JSON size after conversion**, instead of using string length or in-memory DTO size.
6. Design load tests with realistic workloads, varying payload sizes, headers, prefetch, concurrency, confirms, retries, and queue types.
7. Recognize the limitations of each measurement, clock skew, synthetic benchmarks, and **coordinated omission**.
8. Make data-driven tuning decisions while preserving ordering, idempotency, and durability contracts.

## 2. Same Flow, Multiple Start and End Points

Consider an order update business flow:

```mermaid
flowchart LR
    A["Order service<br/>creates event"]
    B["Serialize JSON"]
    C["RabbitTemplate<br/>publish"]
    D["RabbitMQ exchange<br/>route + queue"]
    E["@RabbitListener<br/>receive"]
    F["Business service<br/>DB transaction"]
    G["Consumer ACK"]
    A --> B --> C --> D --> E --> F --> G
    D -. "publisher confirm" .-> C
```

Each metric measures a different segment of the flow:

| Metric | Start Point | End Point | Indicates Business Completion? |
|---|---|---|---|
| Producer call duration | Before `convertAndSend`/`send` | Send method returns | **No** |
| Serialization latency | Before DTO serialization | Body bytes obtained | **No** |
| Publisher confirm latency | Before publish | Future/callback receives confirm | **No** |
| Time to delivery | Timestamp before publish | Consumer begins receiving | **Not yet** |
| Consumer processing latency | Before processing in listener | DB commit/service completes | Application processing part only |
| Delivery-to-ACK latency | Broker dispatches delivery | Broker records ACK | Closer, but must understand metric source |
| End-to-end business latency | Business event occurs | Required state commits successfully | **Yes**, if defined properly |
| Queue age/backlog delay | Message enters queue | Message is received for processing | Shows waiting time; not equal to DB time |

**Never use a single latency number without stating its start/end points.** "p99 = 250 ms" is meaningless if you don't know whether it refers to the publisher call, confirm, consumer handler, or end-to-end.

### 2.1. Publisher Confirm Is Not Consumer ACK

- **Publisher confirm ACK**: the broker accepts the publish according to RabbitMQ confirm semantics. If a message is not routed to any queue and `mandatory` is not handled, the producer may still see a **confirm ACK**.
- **Publisher return**: the broker returns an unroutable message when the publisher uses `mandatory` and has returns support enabled; this must be observed separately.
- **Consumer ACK**: the consumer acknowledges the delivery on the appropriate channel after processing it according to its contract.
- **DB commit**: the business transaction has committed, but the consumer ACK may not have reached the broker yet.

Hence `publisher_confirm_acks_per_second` cannot be used as `orders_processed_per_second`. Count processed messages at the **DB commit/idempotency boundary** or business completion boundary.

### 2.2. Defining "One Message" Must Be Consistent

A single `OrderPaid` business event might be published once but routed to three queues. In that case:

```text
1 business event
  -> 1 publish to exchange
  -> 3 queue copies
  -> 3 consumer deliveries
  -> 3 different business projections
```

If a delivery is redelivered three times before succeeding, the broker may record four deliveries while it is still **one unique event**. Measurements must therefore distinguish:

- `publish_attempts`;
- `publish_confirms_ack` / `publish_confirms_nack` / `publish_returns`;
- `deliveries` (may include redeliveries);
- `consumer_attempts` / `consumer_failures`;
- `business_events_committed_unique`;
- `duplicate_events_ignored`.

Name metrics after the **measurement point**, not after expectations.

## 3. Throughput: Units, Formulas, and Interpretation

**Throughput** is the amount of work completed at a boundary per unit of time. For a measurement window of length `T` seconds:

\[
\text{throughput} = \frac{\text{completions within the window}}{T}
\]

It can be expressed in **messages/second**, **unique business events/second**, **bytes/second**, or **transactions/second**.

### 3.1. Example Metrics Over One Minute

Suppose during a steady-state minute:

| Measurement Point | Count in 60 Seconds | Rate |
|---|---:|---:|
| Producer send calls | 60,000 | 1,000 attempt/s |
| Broker confirm ACKs in window | 59,400 | 990 confirm/s |
| RabbitMQ deliveries | 55,200 | 920 delivery/s |
| Successful business transaction commits | 49,800 | 830 commit/s |
| Unique event IDs applied | 49,200 | 820 unique event/s |
| Observed redeliveries | 1,200 | 20 redelivery/s |

These numbers are **illustrative only**, not a RabbitMQ benchmark. You must not take `60,000 - 49,200` and conclude that exactly `10,800` messages were lost: some may still be awaiting confirms, sitting in the queue, in an unacked state, retrying, or routed to multiple destinations. Reconciliation requires the same measurement window, the same queue scope, event IDs, and in-flight state.

### 3.2. Arrival Rate, Departure Rate, and Backlog

For **a single queue without complex additional state transitions**, you can estimate:

\[
\frac{\Delta \text{backlog}}{\Delta t}
\approx \lambda_{\text{queue-in}} - \mu_{\text{queue-out}}
\]

Where:

- `λ`: messages entering the queue per second;
- `μ`: messages leaving the queue after processing/ACK or dropped by corresponding mechanisms per second;
- `backlog`: number of waiting messages or total related state, defined consistently.

For example, if a queue receives about **1,000 message/s** but only completes **830 message/s** during a steady period, the **170 message/s** difference means the backlog can grow by **10,200 messages/minute**, assuming no TTL, drops, dead-lettering, or other flow changes. Verify using `messages_ready`, `messages_unacknowledged`, ingress, and ACK rates for that exact queue.

**Warning:** `messages_ready` and `messages_unacknowledged` are **snapshots**, not throughput. A queue with `ready=0` whose consumers are too slow with a large prefetch can still hold thousands of `unacked` messages.

### 3.3. Byte-Based Rate

Message size affects network/disk throughput:

\[
\text{payload throughput (byte/s)}
= \text{messages/s} \times \text{mean serialized body bytes}
\]

If the rate is **800 message/s** with an average body of **4 KiB**, the total body rate is about **3,200 KiB/s ≈ 3.125 MiB/s** in binary units. This is only **body bytes**, excluding AMQP headers, framing, replication, confirms, TCP/TLS, ACKs, and broker overhead.

A workload of 50,000 message/s × 200 bytes is very different from 5,000 message/s × 200 KiB. Reporting "message/s" without a payload size distribution can be deeply misleading.

## 4. Latency: Beyond the Average

Suppose two systems both have an average latency = 50 ms, but one system has many requests taking 3 seconds. For users and SLAs, **tail latency** is usually more important than the average.

### 4.1. p50, p95, p99

| Percentile | Intuitive Meaning |
|---|---|
| `p50` | Roughly 50% of observations have latency no greater than this value |
| `p95` | Roughly 95% of observations have latency no greater than this value |
| `p99` | Roughly 99% of observations have latency no greater than this value |
| `max` | Maximum value observed in the window (very sensitive to noise) |

Illustrative example:

| Measurement | p50 | p95 | p99 |
|---|---:|---:|---:|
| Publish → confirm | 8 ms | 25 ms | 90 ms |
| Listener business processing | 20 ms | 80 ms | 220 ms |
| Event → DB commit | 55 ms | 250 ms | 1,200 ms |

Do not sum **separate percentiles** to derive an end-to-end percentile. For instance, `p99(confirm) + p99(handler)` is **not** `p99(end-to-end)` due to correlation and differing latency distributions. To obtain end-to-end p99, you must measure end-to-end on each individual event.

### 4.2. Queue Waiting Time Often Dominates p99 Under Saturation

When the producer sends faster than the consumer processes, messages must wait in the queue. Producer confirms may still stay stable because the broker ingests quickly, but **event-to-commit latency rises continuously**.

```mermaid
flowchart TD
    A["Producer arrival rate increases"]
    B["Consumer/DB service rate hits ceiling"]
    C["Queue ready/unacked grows"]
    D["Queue waiting time increases"]
    E["E2E p95/p99 breaches SLO"]
    A --> B --> C --> D --> E
```

Conclusion: **low confirm latency is not enough to prove good end-to-end throughput**. Every report must include queue depth and completion rate.

### 4.3. Monotonic Time and Cross-Host Clocks

There are two measurement modes:

1. **Within the same JVM/process:** use `System.nanoTime()` to measure *duration*. It is a monotonic source for elapsed time differences, not an epoch timestamp.
2. **Between producer and consumer on two machines:** you need timestamps aligned to **wall clock** such as epoch milliseconds, with clocks synchronized via NTP/chrony and clock skew monitored. Never subtract `System.nanoTime()` on the consumer machine from `System.nanoTime()` on the producer machine.

If the producer writes `producedAtEpochMs` and the consumer measures `System.currentTimeMillis() - producedAtEpochMs`, the result can be negative or wrong when clocks drift. In that case, tag it as **clock skew / invalid sample**, synchronize the clocks, or switch to measurements using reliable tracing infrastructure. Event time and processing time also differ: an event may be created minutes before the publisher dispatches it to RabbitMQ.

**For user SLAs**, clearly define whether start is **when the business event occurs** or **when it is published**. These two moments can be far apart when using a transactional outbox/relay.

## 5. What Is the Real Message Size?

A Java DTO does not have a fixed size "on the wire". For example:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        long producedAtEpochMs,
        String note) {}
```

The JSON-serialized body might be:

```json
{
  "eventId": "evt-1001",
  "orderId": "order-77",
  "producedAtEpochMs": 1740000000000,
  "note": "Standard delivery"
}
```

To measure accurately, distinguish:

| Quantity | Example | Where to Measure? |
|---|---|---|
| **Serialized body bytes** | UTF-8 JSON bytes | `Message.getBody().length` after `MessageConverter` |
| AMQP properties and headers | `contentType`, `messageId`, `correlationId`, custom headers | `MessageProperties`; table size requires an explicit measurement method |
| AMQP protocol overhead | Method/header/body frames, framing | Packet capture or measuring total traffic and protocol framing |
| TLS/TCP overhead | TLS records, TCP/IP headers, retries | Appropriate network metrics/capture |
| Disk/replication overhead | Queue writes, quorum replica copies | RabbitMQ and OS storage metrics |
| Decompressed size | Decompressed JSON body | Immediately after decompression with safe bounds |
| Java heap footprint | DTO, byte[], String, listener buffers | JVM profiling; **not equal to body bytes** |

**`String.length()` is not UTF-8 byte length**. Vietnamese characters, emojis, and many Unicode characters have a different byte length than the number of UTF-16 code units in Java. Measure `byte[].length` after serializing with the actual encoder in use.

### 5.1. Why Headers Matter Too

Two messages with the same 512-byte body but different headers:

```text
Message A:
  body = 512 B
  eventId header = 30 B
  trace headers = 80 B

Message B:
  body = 512 B
  30 custom headers, each value 2 KiB long
```

The body size is identical, but **wire traffic and header parsing cost** differ significantly. The `x-death` header can also bloat along retry/dead-letter paths. Do not assume `MessageProperties.getContentLength()`, `body.length`, or `headers.size()` equals the **exact total bytes on the network**.

In a rigorous benchmark, collect in parallel:

- `bodyBytes` histogram after conversion;
- total application header count and size distribution of defined headers;
- actual network traffic per connection or node;
- publish count, replication traffic, disk writes;
- compression ratio and decompression CPU if the workflow uses compression.

### 5.2. Measuring JSON Size with the Actual Configured ObjectMapper

If the application uses a consistent `ObjectMapper` to serialize events, you can measure directly:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class JsonSizeProbe {
    private final ObjectMapper mapper;

    public JsonSizeProbe(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public int bodyBytes(OrderCreatedEvent event) throws Exception {
        byte[] body = mapper.writeValueAsBytes(event);
        return body.length;
    }
}
```

The key is to **use the exact same configuration** as real publishing: field naming, date formatting, custom serializers, null inclusion, polymorphism, encoding, etc. If you test with a default `ObjectMapper` while production uses a differently configured converter, the benchmark byte counts are not representative.

### 5.3. MessagePostProcessor Sees the Body After Conversion

With `RabbitTemplate.convertAndSend`, `MessagePostProcessor` runs after the Spring AMQP `Message` is created by the converter. Thus the callback can measure the body bytes ready to be sent:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        event,
        message -> {
            int bodyBytes = message.getBody().length;
            registry.summary("bench.producer.body.bytes")
                    .record(bodyBytes);
            return message;
        });
```

This snippet **only measures body bytes** (and does not automatically capture publisher confirms). It does not measure exact AMQP frames or replication overhead. If the message is compressed or its body modified in another post-processor, ensure the **post-processor order** matches what you intend to measure.

### 5.4. Avoid Checking Size Only to Accidentally Create a "Compression Bomb"

If a producer sends a 2 KiB gzip body that the consumer decompresses into 50 MiB, the message on the broker may look small while the consumer suffers high CPU/memory usage. For compressed payloads, record both **compressed bytes and decompressed bytes**, cap both, measure compression/decompression time, and limit expansion ratios.

## 6. Defining Benchmark Scenarios Representative of the Real System

Testing with repeated 1 KiB ASCII payloads is insufficient if production has PDFs, nested JSON, Unicode, long headers, and business logic calling a DB.

### 6.1. Workload Mix

Hypothetical example of an order processing application:

| Event Type | Share | Expected Body Size | Side Effect |
|---|---:|---|---|
| `OrderCreated` | 55% | 0.5–2 KiB | Insert projection |
| `OrderPaid` | 25% | 1–4 KiB | Update order, write ledger |
| `OrderShipmentUpdated` | 15% | 2–16 KiB | Update + webhook/outbox |
| `OrderDocumentAttached` | 5% | 16–128 KiB | Write metadata, object storage reference |

This is **illustrative data**. In practice, extract a **sanitized size distribution**, preserving proportions, schema versions, header counts, and duplicate/retry rates. Large files should typically be sent as an **object storage reference** rather than stuffing full binaries into messages, depending on the system contract.

Measure at least three suites:

1. **Small:** 512 B–2 KiB, mostly metadata events.
2. **Mixed:** workload simulating the production histogram, including Unicode and trace headers.
3. **Large/edge:** 32 KiB–128 KiB or actual contract thresholds, including typical headers.

### 6.2. Keep Influential Variables Constant

| Variable | Why It Affects the Benchmark |
|---|---|
| RabbitMQ version, queue type | Classic/quorum and versions have different write/replication paths |
| Replication/member placement | Changes disk/network cost and fault tolerance |
| Durable queue/message persistence | Non-durable publishing may be faster but violates business requirements |
| Publisher confirms/mandatory returns | Affects throughput/latency, especially under backpressure |
| Prefetch, consumer concurrency | Determines in-flight volume and concurrent handlers |
| DB/API latency | Often the primary bottleneck, not the broker |
| Payload size/encoding/compression | Impacts CPU, network, and disk |
| VM/container limits | CPU throttling, RAM, file descriptors, and IOPS |
| Routing topology | 1 queue vs multiple queues, fanout, DLX, priority |
| Producer load model | Open-loop vs closed-loop differ; affects tail latency |
| Broker resource alarms | Memory/disk alarms and flow control can slow/block publishers |

**Do not optimize by disabling durability/confirms in a benchmark and comparing it against a production SLA that requires reliable messaging.** Comparisons must preserve reliability requirements.

### 6.3. Measurement Architecture

```mermaid
flowchart LR
    P["Load generator<br/>events + body histogram"]
    T["Spring AMQP Producer<br/>serialize + confirm timer"]
    B["RabbitMQ<br/>queue metrics / Prometheus"]
    C["Spring AMQP Consumer<br/>process timer + event ID"]
    DB["Database<br/>commit count/latency"]
    M["Metrics store / dashboard"]
    P --> T --> B --> C --> DB
    T -.-> M
    B -.-> M
    C -.-> M
    DB -.-> M
```

The load generator **should not contend with the same bottlenecked resources** if avoidable: a producer running inside the same CPU-starved container as the broker can cause numbers to reflect test resource contention rather than broker capacity.

## 7. Micrometer on the Producer: Bytes, Attempts, Publish-to-Confirm

A producer that only measures "called `convertAndSend`" is not enough. When publish confirmation is required, Spring AMQP supports **correlated publisher confirms**.

### 7.1. Configuring Publisher Confirms and Returns

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This configuration allows the producer to attach `CorrelationData` to a publish. When a confirm arrives, `getFuture()` completes with an ACK/NACK result per contract. When a message is **unroutable**, a publisher return is a signal that must be observed separately; **a confirm ACK can still be positive** even when the message is returned.

### 7.2. Producer Example Actively Measuring Real Data

Example using Spring Boot 3.x, Spring AMQP 3.x, Jackson, and Micrometer. `OrderCreatedEvent` from section 5 is an illustrative DTO; the service constructs it with a stable `eventId` and `producedAtEpochMs` when the business event occurs, **without arbitrarily changing ID/timestamp on each retry**.

```java
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class MeasuredOrderPublisher {
    private final RabbitTemplate template;
    private final ObjectMapper mapper;
    private final MeterRegistry metrics;

    public MeasuredOrderPublisher(
            RabbitTemplate template,
            ObjectMapper mapper,
            MeterRegistry metrics) {
        this.template = template;
        this.mapper = mapper;
        this.metrics = metrics;
    }

    public void publish(OrderCreatedEvent event)
            throws JsonProcessingException {

        long serializationStarted = System.nanoTime();
        byte[] body = mapper.writeValueAsBytes(event);
        metrics.timer("bench.producer.serialization")
                .record(System.nanoTime() - serializationStarted,
                        TimeUnit.NANOSECONDS);

        // These are the body bytes after JSON serialization,
        // not the total bytes on the network.
        metrics.summary("bench.producer.body.bytes")
                .record(body.length);

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding("UTF-8");
        properties.setMessageId(event.eventId());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setHeader("x-business-key",
                "order:" + event.orderId());

        Message message = new Message(body, properties);

        CorrelationData correlation =
                new CorrelationData(event.eventId());

        long publishStarted = System.nanoTime();
        correlation.getFuture().whenComplete((confirm, error) -> {
            metrics.timer("bench.publisher.confirm.latency")
                    .record(System.nanoTime() - publishStarted,
                            TimeUnit.NANOSECONDS);

            if (error != null) {
                metrics.counter("bench.publisher.confirm",
                        "outcome", "error").increment();
            } else if (confirm != null && confirm.isAck()) {
                metrics.counter("bench.publisher.confirm",
                        "outcome", "ack").increment();
            } else {
                metrics.counter("bench.publisher.confirm",
                        "outcome", "nack").increment();
            }

            if (correlation.getReturned() != null) {
                metrics.counter("bench.publisher.returns")
                        .increment();
            }
        });

        metrics.counter("bench.publisher.attempts").increment();

        try {
            // Use send(...) when serializing the body manually to know the actual bytes.
            template.send("orders.events", "order.created",
                    message, correlation);
        } catch (AmqpException ex) {
            metrics.counter("bench.publisher.synchronous.errors")
                    .increment();
            throw ex;
        }
    }
}
```

The code intentionally distinguishes:

- `serialization`: Java DTO → JSON bytes;
- `body.bytes`: exact Spring Message body bytes prepared for sending;
- `attempts`: number of times the application invoked publish;
- `confirm.latency`: from before `send` until completion of the publisher confirm;
- `confirm{outcome=ack|nack|error}` and `returns`: broker outcomes across different paths.

**Do not over-extrapolate from this snippet:** asynchronous confirms may not arrive before a timeout or JVM shutdown; this example does **not** implement timeout tracking/cleanup for pending publishes, does not guarantee an outbox table, lacks backpressure on pending confirms, and does not automatically reconcile outstanding publishes. In production, you must add those components and **reconcile returns at the right time** according to your Spring AMQP API/version.

`CorrelationData` must have a stable, unique identity for the publish being reconciled. If one event is sent to multiple destinations, you can use a `correlation ID` that distinguishes **event + destination + attempt**, while keeping the **business eventId** intact for consumer idempotency. Do not use event IDs as per-message metric tags because cardinality will explode.

### 7.3. When to Measure Publish Call Duration?

You can also record how long `template.send(...)` takes to return:

```java
long t0 = System.nanoTime();
template.send(exchange, routingKey, message, correlationData);
metrics.timer("bench.publisher.call.latency")
        .record(System.nanoTime() - t0,
                java.util.concurrent.TimeUnit.NANOSECONDS);
```

However, this is only **client call duration**, not broker confirm. A call that returns quickly without a confirm yet is still a publish with an **unknown** outcome. Do not replace the confirm timer with the call timer.

## 8. Micrometer on the Consumer: Processing, Duplicates, and E2E

When a listener receives a message, measure **processing duration until service completion**, while recording the outcome. If the consumer uses `AcknowledgeMode.AUTO`, the container usually sends the ACK after the listener **returns successfully**, not before the service commits.

### 8.1. Listener Timing with System.nanoTime()

```java
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MeasuredOrderListener {
    private final ObjectMapper mapper;
    private final OrderProjectionService service;
    private final MeterRegistry metrics;

    public MeasuredOrderListener(
            ObjectMapper mapper,
            OrderProjectionService service,
            MeterRegistry metrics) {
        this.mapper = mapper;
        this.service = service;
        this.metrics = metrics;
    }

    @RabbitListener(queues = "orders.bench",
            containerFactory = "benchListenerFactory")
    public void onMessage(Message message)
            throws JsonProcessingException {

        metrics.counter("bench.consumer.deliveries").increment();
        metrics.summary("bench.consumer.body.bytes")
                .record(message.getBody().length);

        if (message.getMessageProperties().isRedelivered()) {
            metrics.counter("bench.consumer.redeliveries")
                    .increment();
        }

        long started = System.nanoTime();
        String outcome = "failure";
        try {
            OrderCreatedEvent event = mapper.readValue(
                    message.getBody(), OrderCreatedEvent.class);

            // The service requires a transaction and idempotency.
            // true = a new event was actually applied.
            boolean applied = service.applyOnceAndCommit(event);

            outcome = applied ? "applied" : "duplicate";
            metrics.counter("bench.consumer.business.events",
                    "outcome", outcome).increment();

            long clockDelta = System.currentTimeMillis()
                    - event.producedAtEpochMs();

            if (clockDelta >= 0 && clockDelta < 86_400_000L) {
                metrics.timer("bench.order.event_to_commit")
                        .record(clockDelta, TimeUnit.MILLISECONDS);
            } else {
                // Clock skew or event too old: requires a separate metric.
                metrics.counter("bench.order.invalid_time_sample")
                        .increment();
            }
        } finally {
            metrics.timer("bench.consumer.processing",
                    "outcome", outcome)
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);
        }
    }
}
```

The example requires `OrderProjectionService.applyOnceAndCommit(event)` to be **an application-implemented service** that completes its transaction before returning. If it throws, the listener rethrows so the container handles it according to the retry/reject policy. `outcome=failure` captures both parser errors and DB errors in this example, and can be expanded into **low-cardinality** error groups.

**Important note on metric naming:** `event_to_commit` in the snippet is measured **right after the service returns from commit**, plus a tiny overhead to record the metric. It does **not** measure when the broker receives the consumer ACK, because the ACK is typically performed by the container after the listener returns. Do not name it "end-to-end ACK latency".

`event.producedAtEpochMs()` in the example is assumed to be generated at the source; if producer and consumer clocks are on different hosts, clock-skewed samples may be inaccurate. In rigorous studies, use synchronized clocks and validate sample quality, or add consumer-receive timestamps and correlated tracing. The 24-hour cap in the example is a **sample filtering convention**, not a RabbitMQ property; do not use it to silently hide overdue events.

### 8.2. Illustrative Concurrency and Prefetch Configuration

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BenchListenerConfig {

    @Bean("benchListenerFactory")
    SimpleRabbitListenerContainerFactory benchListenerFactory(
            ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);

        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        return factory;
    }
}
```

A listener container with four active consumers and prefetch 20 can hold roughly **up to 80 unacknowledged deliveries under corresponding QoS conditions**. This is an **approximate upper window**, not a guarantee that exactly 80 jobs run concurrently. When concurrency is greater than one, completion order of messages on a single queue can differ from broker delivery order; **do not increase concurrency arbitrarily if the business logic requires per-key ordering**.

### 8.3. Measure Successful Commits, Not Just Callback Invocations

A listener invoked 1,000 times might include 100 redeliveries and 20 DB errors. If you report throughput from `deliveries`, the numbers are inflated. To measure **unique business completion**:

- Count inside the service after the transaction commits successfully, or update counters under a consistent contract.
- Distinguish `applied` from `duplicate`, `failed`, and `invalid`.
- If the metric callback runs after commit and the process crashes before incrementing, the counter may undercount; for absolute reconciliation use **DB state/outbox/inbox** as the source of truth.
- Cross-check against RabbitMQ ACK/deliver metrics, accepting the non-atomic window between DB commit and ACK.

## 9. Configuring Spring AMQP and Micrometer Observation

In compatible Spring Boot/Spring AMQP versions, observation can be enabled for producers and listeners. Common configuration example for Spring Boot 3.x branches:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        bench.publisher.confirm.latency: true
        bench.consumer.processing: true
        bench.order.event_to_commit: true

spring:
  rabbitmq:
    template:
      observation-enabled: true
    listener:
      simple:
        observation-enabled: true
```

This configuration assumes a **Micrometer Registry/Prometheus** and compatible dependencies; `micrometer-registry-prometheus` along with actuator are typically required when exporting metrics. Property names/behavior may differ across Boot versions, so verify on your exact application version.

**Avoid double counting:** Built-in Spring AMQP observation may record spans/timers for send/receive; the `bench.*` metrics in this lesson are **custom application measurements** with their own start/end boundaries. When building dashboards, do not sum them together as if all were independent events.

### 9.1. Histograms Instead of Only Observing Averages

If you want per-service p95/p99 in Prometheus/Grafana, configure **histogram buckets** aligned with your SLO instead of just taking averages. Micrometer `Timer` supports `publishPercentileHistogram()` or distribution via configuration properties:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

Timer confirmTimer = Timer.builder(
        "bench.publisher.confirm.latency")
        .description("Publish-to-confirm duration")
        .publishPercentileHistogram()
        .register(meterRegistry);
```

In Prometheus, histograms can be aggregated across multiple instances using appropriate queries such as `histogram_quantile` over bucket rates. **Do not average per-instance p99 values** to derive system-wide p99; percentiles are not additive like counts/sums.

### 9.2. Keep Tag Cardinality Low

Good tags to use:

```text
queue=orders.bench
event_type=OrderCreated
outcome=applied|duplicate|failure
region=vn|sg
```

Avoid:

```text
event_id=evt-100000123
order_id=order-983425
payload_hash=...
trace_id=...
```

Tags with millions of distinct values bloat Prometheus/metrics backends, increasing CPU, memory, and storage costs. Detailed IDs belong in **sampled and data-controlled traces/logs**, not as time-series labels.

## 10. Collecting RabbitMQ Metrics at the Broker

RabbitMQ provides a Prometheus plugin and management/observability mechanisms to expose node, queue, channel, connection, and consumer state. In a lab environment with administrative privileges:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
```

The Prometheus endpoint is typically `http://broker:15692/metrics` (depending on configuration and network setup). Do not expose metrics endpoints containing sensitive metadata to the public Internet; configure access per security policy.

For RabbitMQ, monitor **metric groups**, as exact metric names and granularity can vary by plugin, version, and scrape mode:

| Group | What to Look For |
|---|---|
| Queue depth | Messages ready, unacknowledged, total |
| Message rates | Publish, deliver/get, ACK, redeliver, reject |
| Publisher result | Publish confirms and returned/unroutable, if instrumentation provides them |
| Consumer | Consumer count, consumer capacity/utilization if available |
| Resources | Memory, disk free, alarms, file descriptors, sockets |
| Node/connection | Node up, connections/channels, blocked publishers, reconnects |
| Quorum queue | Leader, member placement, quorum availability, replication-related pressure |
| Storage/network | Disk I/O, network bytes, TCP retransmits, CPU pressure |

**Never use a single `queue_messages_ready=0` metric to conclude consumers have finished business work.** Messages can be `unacked` or routed to multiple queues. Similarly, do not use the ACK rate as unique business completion when consumers receive duplicates or business logic returns "duplicate: already applied".

### 10.1. Minimum Dashboard

```text
Row 1: Publish attempts/s | Confirm ACK/s | Business commits/s
Row 2: Queue ready       | Queue unacked | Queue waiting age
Row 3: Confirm p50/p95/p99 | Handler p50/p95/p99 | E2E p50/p95/p99
Row 4: Body bytes p50/p95/p99 | Network byte/s | Disk IOPS
Row 5: Redelivery/s | Retry/s | DLQ/s | Consumer errors/s
Row 6: CPU/Garbage Collection | DB pool | Broker memory/disk alarms
```

Ensure all charts share the same **time window** and units. Mistakes happen easily if chart A uses a 1-minute rate while chart B uses a 5-minute average and you compare them in a single bottleneck assessment.

### 10.2. Interpreting a Symptom

Suppose:

- Publisher confirm p99 stays low.
- Queue `ready` grows rapidly.
- Consumer unique commits/s do not increase even as producer rate rises.
- DB CPU and transaction duration increase.

The bottleneck is very likely in the consumer/DB or concurrency configuration, **not necessarily in RabbitMQ publishing**. Tuning producer threads further can worsen backlog and end-to-end p99.

Another symptom: low consumer CPU, high queue `ready`, low `unacked`; this could mean missing consumers, container subscription errors, routing issues, tiny prefetch, or blocked workers. Correlate metrics and logs rather than concluding from a single chart.

## 11. Performance Testing: Open-Loop vs. Closed-Loop

Two load generation models can yield very different results:

### 11.1. Open-Loop / Fixed Arrival Rate

The load generator dispatches on a schedule **without waiting** for previous events to complete—for example 500, 800, 1,000, 1,200 message/s. This approximates systems with independent incoming load, revealing backlog buildup, queue age, and tail latency when capacity is exceeded.

However, the load generator must measure when it **fails to meet its schedule** (missed sends), or report reduced workload due to blocked generator threads. Otherwise, the benchmark suffers from **coordinated omission**: the test inadvertently stops sending when the system slows down, failing to record latencies that should have occurred.

### 11.2. Closed-Loop / Fixed Concurrency

The load generator maintains N concurrent operations: each operation finishes before starting the next. This fits certain request-response paths or loop-controlled benchmarks, but when the system slows down, **the arrival rate drops automatically**.

Therefore:

- **Closed-loop** can make throughput/latency look "good" at saturation because the generator throttles itself.
- **Open-loop** lets you observe queue growth and SLO breaches, but requires a sufficiently powerful generator and mechanisms to measure scheduled vs. actual arrivals.
- Reports must explicitly state which model was used; never compare numbers from the two models as if conditions were identical.

### 11.3. Set Adequate Measurement Duration

A benchmark session typically includes:

1. **Warm-up:** stabilize JVM JIT, caches, and connections/channels.
2. **Steady-state:** measure over a window long enough for p99 to have sufficient samples, avoiding measuring only the initial seconds.
3. **Ramp:** step arrival rate across multiple levels, not just one value.
4. **Drain:** stop the producer but keep measuring how long the queue takes to process the remaining backlog.
5. **Recovery:** test reconnects, broker failover, or slow DB to observe behavior under faults.
6. **Cooldown/cleanup:** clear test queues and data, resetting conditions for the next run.

Lab example: 60-second warm-up; 3–5 minutes measurement per level; drain until `ready` and `unacked` return to expected levels; repeat 3 times per configuration. These are **practical recommendations**, not a fixed standard. For p99.9 and low message/s workloads, larger durations/sample counts are needed.

## 12. How RabbitMQ PerfTest and Application Benchmarks Differ

RabbitMQ provides the **PerfTest** tool to generate publish/consume load and measure broker message path capacity. Example CLI command (check `--help` for your PerfTest version):

```bash
rabbitmq-perf-test \
  --uri amqp://localhost:5672 \
  --queue orders.bench \
  --producers 2 \
  --consumers 4 \
  --size 1024 \
  --rate 1000 \
  --time 120
```

Flags and execution methods may vary by PerfTest packaging and version. The command above simply illustrates the test structure: **two producers**, **four consumers**, **1 KiB synthetic body**, **target rate 1,000/s**, assumed duration 120 seconds. Run `rabbitmq-perf-test --help` or check documentation for the installed artifact before running verbatim.

**PerfTest does not replace a Spring AMQP business benchmark.** It helps isolate broker/network bottlenecks from the cost of JSON, Micrometer, DB, HTTP calls, idempotency, and business exception/retry logic.

| Tool | Good For | Cannot Measure |
|---|---|---|
| RabbitMQ PerfTest | Broker path, queue type, network, publisher/consumer load, sample payload sizes | Real service logic, DB transactions, and idempotency |
| JUnit/JMH microbenchmark | Serialization, small in-JVM mapping | Broker network, queue waiting, and end-to-end |
| Spring application load test | Real payloads, listeners, DB, confirm/ACK | Not always easy to isolate broker performance |
| RabbitMQ Prometheus + Micrometer | Continuous operational data, SLO trends, resources | Does not replace controlled experiments |
| Distributed tracing | Per-event samples, cross-service path | Sampling and clock skew can cause gaps |

Best practice is to **combine them**: PerfTest establishes the broker baseline, application benchmarks reflect real SLAs, and metrics/tracing explain bottlenecks.

## 13. Prefetch and Concurrency: Measure Instead of Guessing

### 13.1. Prefetch Affects In-Flight Volume and Load Distribution

In Spring AMQP with `SimpleRabbitListenerContainerFactory`:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 4
        max-concurrency: 4
        prefetch: 20
        acknowledge-mode: auto
```

One consumer with prefetch 20 can hold a window of unacknowledged deliveries; four consumers amount to an approximate limit of `4 × 20 = 80` unacknowledged deliveries in a common setup. Actual numbers depend on broker QoS, consumer state, and timing.

| Prefetch | Concurrency | Approximate In-Flight Window | Risk to Measure |
|---:|---:|---:|---|
| 1 | 1 | 1 | Idle time during round-trip/handler latency, low throughput |
| 10 | 4 | 40 | Balances throughput against consumer buffering |
| 50 | 4 | 200 | Higher memory/unacked, messages may distribute unevenly |
| 100 | 16 | 1,600 | DB pool and thread counts easily overloaded |

These numbers are **estimates of receive allowance**, not the number of messages executing on CPU simultaneously.

### 13.2. Increasing Concurrency Can Degrade Performance

Raising `concurrency=4` to 32 does not guarantee an 8x throughput increase:

- If the DB pool only has 10 connections, 32 listener threads may spend more time waiting for the DB.
- If the queue requires **per-aggregate ordering**, multiple consumers can cause events for the same aggregate to finish out of order.
- If message bodies are large, more in-flight messages increase heap/GC pressure.
- If the broker hits quorum queue replica I/O bottlenecks, adding consumers will not fix disk write limits.
- If downstream rate-limits requests, higher concurrency triggers more retries/429s and **lowers** throughput.

Use a controlled **sweep**:

```text
Same workload, durability, broker, DB, and payload distribution
1. concurrency=1,  prefetch=1
2. concurrency=2,  prefetch=10
3. concurrency=4,  prefetch=20
4. concurrency=8,  prefetch=20
5. concurrency=8,  prefetch=50
```

Record **unique commits/s**, end-to-end p95/p99, queue age, DB pool wait, CPU/GC, and redeliveries. Choose the point that meets SLOs with safety headroom, not just peak throughput.

### 13.3. ACKs and Batching

Spring AMQP lets you tune consumer acknowledgments and certain batching strategies per container. However, delayed ACKs or large batches can:

- Increase unacknowledged message counts and resource hold times.
- Force many deliveries to be redelivered if a consumer crashes.
- Increase latency for a message waiting for a batch to complete.
- Shift the trade-off between throughput and replay scope after failures.

If high throughput is needed, test batching **within durability, idempotency, and ordering constraints**. Do not assume "fewer ACKs" is always better for business SLAs.

## 14. Applying Little’s Law to Sanity-Check Metrics

In a **stable** system, on average:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of work items **inside the measured system**;
- `λ`: average throughput through the system, jobs/s;
- `W`: average time a work item spends in the system, seconds.

For example, if real throughput is `800/s` and average time from queue entry to processing completion is `0.05s`, there are on average about `40` work items within that measured boundary.

**Important limitations:**

- Only apply the formula to a consistently defined boundary (queue + consumer vs. entire pipeline).
- During unbounded backlog growth, the system is **unstable**; do not take a snapshot and apply the formula as steady state.
- Little’s Law describes **averages**, not p99 directly.
- If you measure `ready` while `W` includes `unacked` processing time, the boundaries do not match.
- With multi-queue fanout, "one event" can produce multiple deliveries; do not mix event and delivery units.

The formula is a **sanity check** for reports, not a substitute for measurement.

## 15. Choosing SLOs and Identifying Saturation Points

SLOs should combine at least three dimensions:

1. **Completion throughput:** e.g., process at least 800 **unique order events/s**.
2. **End-to-end latency:** e.g., p99 from event creation to DB commit **at most 2 seconds** under target load.
3. **Backlog/recovery:** e.g., when the producer stops, the test queue must **drain within 5 minutes**; after a restart, zero events are lost and only redeliveries handled by idempotency occur.

All values above are **illustrative SLOs**, not standard RabbitMQ SLOs. Choose targets based on your system's real requirements.

### 15.1. Throughput Knee / Breakdown Point

As arrival rate increases in steps, you typically observe:

```text
Low load:
  throughput scales with arrival rate, p99 stays flat

Near saturation:
  throughput grows slowly, p99 begins rising sharply

Beyond capacity:
  throughput barely increases, queue depth and p99 climb

Resource crisis:
  GC, disk alarms, DB pool waits, or retries spike
  throughput may drop
```

**Meaningful capacity** is the highest load point that still satisfies **all SLOs** with headroom, not a 10-second messages/s spike.

### 15.2. Do Not Derive TPS from a Few-Second Test

A 30-second burst can be absorbed into RabbitMQ queues before consumers finish processing it. Reporting 20,000 message/s from the producer over 30 seconds and claiming the system sustainably processes 20,000 event/s **confuses broker buffering with business capacity**.

Use steady-state windows or measure **drain time** and final backlog size. Also measure whether backlog continues growing when load is sustained.

## 16. How Retry, Dead-Letter, and Idempotency Affect Performance

Performance cannot be separated from reliability:

| Mechanism | Impact on Metrics |
|---|---|
| Publisher retry | Attempts/s may exceed unique events/s |
| Consumer redelivery | Deliveries/s may exceed unique commits/s |
| Retry with backoff | Increases E2E latency; prevents hot-loops and reduces downstream load |
| Dead-letter | Source queue backlog may drop, but business work is not complete |
| Quorum replication | Adds disk/network cost while improving fault tolerance |
| DB idempotency | Adds unique check/transaction cost; measure its latency |
| Transactional outbox | Adds a DB write/relay step; prevents missing events on crash |
| Compression | Reduces network bytes, increases compression/decompression CPU |
| Consumer batching | Can raise throughput but enlarges retry units and tail latency |

### 16.1. Do Not Count DLQ as Success

If 1,000 messages are received, 900 commit, 50 are duplicates, and 50 go to the DLQ:

- The broker may report 1,000 deliveries and corresponding ACK/reject outcomes.
- Business logic actually applied **900 new events**.
- 50 duplicates were handled safely but **did not increase unique business work**.
- 50 DLQ messages are **incomplete** and require a recovery workflow.

Dashboards must include DLQ/retry and unique event counters, not just total ACKs.

### 16.2. Testing Failover and Recovery Latency

When a consumer dies between DB commit and ACK:

- The broker may redeliver the message.
- Unique commit throughput dips temporarily and then recovers.
- E2E p99 may spike.
- Duplicate rate increases.
- Idempotency prevents duplicate side effects, at the cost of DB queries/locks.

Benchmarking an "error-free" system misses critical operational paths. Include controlled tests for **consumer loss, broker node loss, DB timeouts, and low disk** to measure recovery and degradation.

## 17. An End-to-End Practical Benchmark Plan

### 17.1. Lab Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BenchmarkTopology {

    @Bean
    DirectExchange benchmarkExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue benchmarkQueue() {
        return QueueBuilder.durable("orders.bench").build();
    }

    @Bean
    Binding benchmarkBinding(
            Queue benchmarkQueue,
            DirectExchange benchmarkExchange) {
        return BindingBuilder.bind(benchmarkQueue)
                .to(benchmarkExchange)
                .with("order.created");
    }
}
```

**Run only in an isolated benchmark environment with its own namespace**; do not create `orders.bench` on a shared broker where it could affect production. With Spring Boot, the `RabbitAdmin` bean can declare the topology when a connection opens; provisioning and replica counts should remain consistent across test runs.

### 17.2. Parameter Matrix

| Run | Payload | Target Rate | Concurrency | Prefetch | Durability |
|---|---|---:|---:|---:|---|
| A | 1 KiB | 200/s | 1 | 1 | Durable + persistent |
| B | 1 KiB | 800/s | 4 | 20 | Same as A |
| C | Mixed production-like | 800/s | 4 | 20 | Same as A |
| D | Mixed | 1,200/s | 4 | 20 | Same as A |
| E | Mixed | 1,200/s | 8 | 20 | Same as A |
| F | 64 KiB | 300/s | 4 | 20 | Same as A |
| G | Mixed + 1% retry | 800/s | 4 | 20 | Same as A |

Keep the broker version/queue type, machine resources, DB, and publisher confirm mode unchanged across runs you want to **compare causally**. When testing a different queue type, mark it as a separate independent variable.

### 17.3. Procedure for Each Run

1. **Clean test queues and database** without affecting other systems; verify an equivalent starting state.
2. Record metadata: RabbitMQ version, Spring AMQP version, JVM, queue type, replicas, resource limits, publish confirm settings, payload schema, consumer settings.
3. Warm up so JIT, TLS/connections, caches, and pools stabilize.
4. Start the producer on an open-loop schedule, recording intended/sent/confirmed counts.
5. Collect Micrometer, RabbitMQ Prometheus, and OS/DB metrics with synchronized timestamps.
6. Sustain load for the measurement window, recording p50/p95/p99, throughput, and queue depth.
7. Stop the producer; continue observing until the queue reaches the defined drain state.
8. Export results, flagging timeouts, negative/skewed latency samples, and redeliveries.
9. Repeat runs at least several times to separate random noise from real improvements.
10. Change only **one group of variables** between directly compared runs, avoiding changing prefetch, concurrency, DB pool, and queue type simultaneously.

### 17.4. Report Template

```text
Run ID: benchmark-2026-11-26-B
Workload: 80% 1KiB JSON, 15% 4KiB, 5% 64KiB
Producer model: open-loop, target 800 events/s
RabbitMQ: cluster 3 nodes, quorum queue 3 members
Publisher confirms: correlated, mandatory returns enabled
Consumer: concurrency=4, prefetch=20, AUTO ack
DB: PostgreSQL, pool=12

Producer:
  attempted/s:
  confirmed ACK/s:
  returned/s:
  body bytes p50/p95/p99:

Consumer:
  deliveries/s:
  unique commits/s:
  duplicates/s:
  processing p50/p95/p99:
  event-to-commit p50/p95/p99:

Broker:
  ready/unacked avg and peak:
  publish/deliver/ack rates:
  network bytes/s:
  disk/CPU/memory alarms:

Reliability:
  redelivery/s:
  retry/s:
  DLQ/s:
  unconfirmed/unknown outcomes:

Result:
  Meets SLO? yes/no
  First bottleneck:
  What changed vs baseline:
  Reproducibility/confidence:
```

The labels in the template are structure only. Reports must **fill in measured numbers**, never using illustrative values from this lesson as benchmark results.

## 18. Interpreting Results and Choosing Optimization Directions

| Signal | Primary Hypothesis | Next Experiment |
|---|---|---|
| High producer CPU, rising serialization p99 | Converter/JSON or large payload | Profile serializer, trim payload, consider leaner schema |
| Fast publish calls, rising confirm p99, broker disk pressure | Slow disk writes/quorum I/O | Measure storage, replication, disk alarms |
| Healthy confirms, growing queue ready, DB pool waiting | Consumer/DB bottleneck | Optimize queries/indexes/transactions, tune concurrency |
| High unacked, low ready, low completion | Handler holding many deliveries | Lower prefetch, measure DB/API latency, inspect threads |
| p99 spikes sharply on slight rate increase | System near saturation | Lower target rate, add headroom, locate bottleneck |
| Large bodies saturate network | Oversized payloads, inefficient serialization | Move to object storage references, test controlled compression |
| High retries/deliveries, low unique commits | Poison messages or idempotency/retry issue | Classify errors, backoff, DLQ, fix root cause |
| More consumers do not raise DB throughput | DB lock contention, small pool, hot keys | Inspect locks, connection pool, partition keys |
| Queue backlog does not drain after producer stops | Inactive consumers or retry loops | Check listener state, DLQ, logs, and broker |
| Negative or anomalous latency samples | Clock skew, misdefined timestamp | Check NTP, timezone, event timestamp |
| CPU/GC increases with prefetch | Many messages held in heap | Lower prefetch, cap message size, profile JVM |
| Good queue throughput but very high event-to-commit | Outbox/queue waiting/downstream delay | Decompose latency, measure age at each stage |

**A change counts as an optimization only if it improves the target on a representative workload** without pushing error rates, durability, ordering, or recovery beyond acceptable limits.

## 19. Common Measurement Mistakes

### 19.1. "Can Send 10,000/s Means Can Process 10,000/s"

No. The producer may simply push messages into the broker faster than consumers can process them. Measure **unique commits/s** and drain time.

### 19.2. "Queue Ready Is 0 So There Is No Backlog"

No. There may be many `unacked` messages, other retry/delay queues, pending outbox relays, or slow DB transactions. Aggregate all components within the SLA boundary.

### 19.3. "Average Latency Is Low So p99 Must Be Fine"

No. Tail percentiles are sensitive to GC, disk flushes, lock contention, and queue waiting. Enable histograms with appropriate buckets and sufficient samples.

### 19.4. "The DTO Body Is Around 1 KiB"

Not necessarily. You must measure **serialized UTF-8 bytes**, check headers, compression, and actual network throughput. Object size in heap is not message size on the wire.

### 19.5. "Maxing Out Prefetch/Concurrency Is Always Fastest"

No. It can increase unacked counts, DB contention, memory usage, and break per-key ordering. Tune based on SLOs and measured data.

### 19.6. "Publisher Confirm ACK Means Business Success"

No. Confirm reflects broker acceptance, return reflects routing, consumer ACK reflects delivery outcome, and DB commit reflects side effects. Each is a distinct milestone.

### 19.7. "A Retry-Free Benchmark Is Representative Enough"

No. Redeliveries, poison messages, DLQ, idempotency, failover, and outbox alter costs. Include realistic error rates or controlled failure-injection tests.

### 19.8. "A p99 Sample from 100 Messages Is Reliable"

No. High percentiles require sufficient observations and sound statistical methods. With too few messages, p99 is nearly one of the largest single observations and fluctuates wildly; report sample size, measurement window, and variance across multiple runs.

## 20. Verifiable Hands-On Exercises

### Exercise 1 — Distinguish Three Kinds of Throughput

Use a dedicated test broker and send 60,000 messages in one minute. Collect `attempts`, confirms, deliveries, successful commits, and redeliveries. Demonstrate why attempts/s cannot serve as a business throughput KPI.

**Deliverable:** a table of rates at each boundary, discrepancies, and an explanation of in-flight messages.

### Exercise 2 — Measure Exact Body Bytes After JSON Conversion

Create an `OrderCreatedEvent` with Vietnamese notes, emojis, ASCII, and a long field. Compare `String.length()`, `getBytes(UTF_8).length`, `mapper.writeValueAsBytes`, and `Message.getBody().length`.

**Result:** a body bytes histogram explaining why Unicode and JSON configuration affect size.

### Exercise 3 — Capture Publisher Confirm Latency

Enable `correlated` confirms and returns. Use `CorrelationData.getFuture()` to measure publish-to-confirm latency. Send to both a valid routing key and an unbound routing key. Record ACK/NACK and returns **separately**.

**Result:** observe that a confirm ACK can accompany a returned message.

### Exercise 4 — Consumer p50/p95/p99

Add a Micrometer `Timer` inside the listener and simulate processing samples with varying latencies. Plot a histogram or compute percentiles over a sufficiently large sample. Compare average vs. p99 and explain tail latency.

**Result:** report the exact start/end points of the timer.

### Exercise 5 — Prefetch × Concurrency

Test prefetch 1, 10, 20, 50 with concurrency 1, 4, 8 in sequence. Keep DB and payload constant. Measure ready/unacked, unique throughput, p99, and heap.

**Result:** select the configuration that meets SLOs, not merely the highest throughput.

### Exercise 6 — Compare Small, Mixed, and Large Messages

Design three workloads: 1 KiB, production-like mixture, and 64 KiB. Keep the same target message/s if the broker sustains it. Record body bytes/s, network bytes/s, memory, disk, and p99.

**Result:** explain why message/s throughput alone is insufficient to compare workloads.

### Exercise 7 — Intentionally Build a Backlog

Generate open-loop load at 1,000 message/s while consumers only process around 700–800/s. Measure ready and unacked growth. Stop the producer after 2 minutes and measure drain time.

**Result:** reconcile the arrival/departure delta with backlog growth rate, noting limits from retries/drops.

### Exercise 8 — Coordinated Omission

Compare a closed-loop generator with 10 concurrent operations against an open-loop generator targeting 1,000/s while consumer/DB stalls for 2 seconds. Record target rate, actual rate, missed schedules, and p99.

**Result:** show why closed-loop can report less severe latency by throttling itself when the system slows down.

### Exercise 9 — Retries and Duplicates Distorting KPIs

Simulate 2% transient failures with retry backoff and occasional crash redeliveries. Measure deliveries/s, unique commits/s, and duplicates/s.

**Result:** a dashboard separating real business work from retry attempts.

### Exercise 10 — Broker Resource Limits

On a test broker, constrain CPU or disk IOPS while keeping producer and consumer at baseline. Observe confirm p99, disk/network metrics, queue depth, and throughput.

**Result:** distinguish a broker bottleneck from a DB or JVM bottleneck.

### Exercise 11 — End-to-End Latency Across Two JVMs

Deploy producer and consumer on two hosts, sending `producedAtEpochMs` and event ID. Synchronize clocks, measure event-to-commit latency, and check for negative samples. Repeat while intentionally introducing clock skew in the lab.

**Result:** explain why `System.nanoTime()` must never be subtracted across two different machines.

### Exercise 12 — Build a Decision-Ready Benchmark Report

Complete the `benchmark report` template in section 17 for three runs: baseline, tuned, and fault-injection. All must include SLOs, workload mix, queue type, confirms, p95/p99, unique throughput, body bytes, and backlog/drain time.

**Result:** evidence-backed tuning recommendations clearly stating trade-offs in durability, ordering, and recovery.

## 21. Self-Check Questions

1. How do producer attempts/s, publisher confirms/s, deliveries/s, and unique commits/s differ?
2. Does a publisher confirm ACK prove the consumer committed to the DB? What if the message is unroutable?
3. Why shouldn't `messages_ready` be used as throughput?
4. If a queue has `ready=0` but `unacked=500`, what might be happening?
5. What is p99, and why shouldn't you report only the average?
6. Can you add `p99(confirm)` and `p99(consumer)` to get end-to-end p99?
7. When should you use `System.nanoTime()`, and when should you use epoch milliseconds?
8. Why must you not subtract `System.nanoTime()` across two different JVMs?
9. Does `String.length()` give the UTF-8 size on the wire?
10. What is the difference between body bytes, AMQP header bytes, network bytes, and disk replication bytes?
11. If the producer generates 2,000 message/s but the consumer only commits 1,200 unique/s, what happens under sustained load?
12. Does raising prefetch from 10 to 100 always improve throughput?
13. With multiple consumers, why can concurrency affect per-key ordering?
14. What measurement error does a closed-loop load test easily hide when the system slows down?
15. Why doesn't RabbitMQ PerfTest replace an application benchmark with DB transactions?
16. Under what conditions can Little’s Law be applied? Does it directly yield p99?
17. Which metric labels create high cardinality, and why should they be avoided?
18. Why must retries, DLQ, and duplicates be counted separately when reporting business throughput?
19. Does a 10-second benchmark with a growing backlog prove sustainable capacity?
20. What signals indicate that the DB, rather than the RabbitMQ broker, is the bottleneck?

## Key Takeaways

- **Measure at the right boundaries:** producer call, broker confirm, queue delivery, consumer handling, DB commit, and consumer ACK are distinct milestones.
- **Business throughput** must count **unique successful completions/s**, while tracking retries, redeliveries, DLQ, and backlog; measuring publish/s alone can misrepresent serving capacity.
- **Latency** requires clear start/end definitions, p50/p95/p99 measurement, and distinguishing in-process monotonic clocks from cross-host wall clocks; never sum separate percentiles.
- **Actual message size** must measure the **serialized** body, headers, and relevant overhead; body bytes do not equal wire bytes or RAM bytes.
- **Controlled benchmarks** require representative workloads, steady-state windows, queue drain, failure modes, broker and application metrics, and comparisons with identical durability and topology.
- **Optimizations must not break correctness:** prefetch, concurrency, batching, compression, and queue type should only change when SLOs, ordering, idempotency, and fault recovery remain intact.
- In **Spring AMQP**, combine Micrometer, publisher confirms/returns, RabbitMQ Prometheus, consumer transactions, retry/DLQ, and payload size data to make engineering decisions based on measurements rather than guesswork.

## References

- [Spring AMQP — RabbitTemplate and RabbitMQ Support](https://docs.spring.io/spring-amqp/reference/amqp.html)
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Performance Testing](https://www.rabbitmq.com/docs/perf-test)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Little’s Law — Queueing Theory (MIT OpenCourseWare)](https://ocw.mit.edu/)
