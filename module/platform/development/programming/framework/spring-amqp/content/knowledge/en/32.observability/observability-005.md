# Propagating Trace Context, correlationId, and messageId

## 1. The Problem: Tracing a Request Through RabbitMQ

An API receives `POST /orders`, saves the order, and sends an `OrderCreated` event via `RabbitTemplate` to RabbitMQ. An exchange routes the event to queue `orders.created.q`; a `@RabbitListener` in the fulfillment service receives it, saves a shipping task, and publishes a downstream command.

When an error occurs, reading only API logs makes it hard to answer: **which request produced this message**, **which delivery was redelivered**, **which consumer executed the side effect**, and **which message is the reply in a request/reply exchange**? These questions involve three groups of identifiers:

- **Trace context** links execution steps of the same distributed trace across HTTP, RabbitMQ, and downstream services.
- **`correlationId`** links messages or business steps belonging to the same request/workflow; in Spring AMQP RPC it also matches replies to requests.
- **`messageId`** identifies a logical message/event for lookup, investigation, and—when designed properly—deduplication.

This lesson belongs to the **Observability** chapter of the **`SPRING_AMQP`** module, building on `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgements, retries, and dead-lettering. The goal is **propagating context properly across messages** so logs and traces correlate with business behavior without mistaking tracing for delivery guarantees or idempotency.

```mermaid
sequenceDiagram
    participant H as HTTP /orders
    participant P as Orders Service
    participant R as RabbitMQ
    participant C as Fulfillment @RabbitListener
    participant D as Database
    H->>P: POST /orders (trace T)
    P->>D: Save order ORD-42
    P->>R: publish event E1<br/>trace context T, correlationId C1, messageId E1
    R->>C: deliver event E1
    Note over C: Consumer span belongs to trace T
    C->>D: Write fulfillment (idempotent E1)
    C-->>R: ACK after commit
    Note over H,C: Trace and logs link the request together<br/>but ACK/commit remain separate mechanisms
```

## 2. Distinguishing Each Identifier Accurately

| Component | Created/managed by | Scope | Purpose |
| --- | --- | --- | --- |
| `traceId` | Tracing system (Micrometer Tracing/OpenTelemetry/Brave) | One distributed trace | Finds all related spans along an execution path |
| `spanId` | Tracer per span | One specific observed operation | Distinguishes publish, receive, DB, and HTTP within a trace |
| `traceparent` | W3C Trace Context propagator | Metadata across process/message boundaries | Carries trace ID, parent span ID, and trace flags so consumers continue the trace |
| `tracestate` | Propagator/tracing vendor | Metadata across boundaries | Carries extra tracing state; not business payload |
| `baggage` | Configured propagation mechanism | Contextual data crossing multiple services | Passes a few permitted values; **never** use for sensitive data |
| `MessageProperties.messageId` | Application or message converter/custom mechanism | One **logical message/event** | Lookup, reconciliation, and optional dedup by business contract |
| `MessageProperties.correlationId` | Application or RPC infrastructure | A workflow/request or request/reply pair | Correlates related messages |
| `CorrelationData.id` | Publisher client in Spring AMQP | One publish operation under publisher confirms | Matches broker confirm ACK/NACK/return to a send call; **not** business `correlationId` |
| `deliveryTag` | RabbitMQ broker on a consuming channel | **One channel** | Identifies a delivery for consumer `basicAck`/`basicNack` |
| `redelivered` | RabbitMQ when a delivery is sent again | One message delivery | Hints at redelivery; does not prove side effects occurred |

**Most common confusion:** `correlationId` and `messageId` are AMQP message properties; `traceId`/`spanId` are observability context. One message can carry **all three** with no conflict.

Example of one order producing three events:

```text
Workflow correlationId = checkout-req-123

Event OrderCreated: messageId=evt-001
Event PaymentCaptured: messageId=evt-002
Event ShipmentBooked: messageId=evt-003

Traces may include:
 traceId=trace-A for HTTP checkout and nearby publishes;
 traceId=trace-B for a batch/replay restarted days later.
```

`correlationId` stays stable across a workflow if the application sets it intentionally; `messageId` differs across **distinct logical events**, yet should stay identical when **resending the same event**. Traces can change across retries, cron jobs, or replays, so **never use trace ID as a durable idempotency key**.

## 3. How Is Trace Context Sent via Headers?

When using **W3C Trace Context**, the producer transmits headers such as:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: <value if used by the propagator>
```

The `traceparent` structure is:

```text
version-trace-id-parent-id-trace-flags
   00    32 hex   16 hex      2 hex
```

In this example, trace ID is `4bf92f...e4736` and parent span ID is `00f067aa0ba902b7`. When the consumer receives the message, tracing instrumentation **extracts** the remote parent and starts a new consumer span. The new span gets a **different span ID** but links into the trace via parent/link relationships defined by the instrumentation.

Not every application uses W3C: Brave can be configured with B3 or another propagation format. Therefore:

1. Standardize and document **one propagation format** across producers and consumers.
2. Inspect actual trace headers on test messages; **never assume `traceparent` always exists** when the app is configured for B3.
3. Let the **Micrometer/OpenTelemetry propagator** inject and extract trace context; avoid hand-crafting `traceparent` strings from business UUIDs.
4. Never use `traceparent` as `correlationId`, and do not overwrite trace headers with an arbitrary `MessagePostProcessor`.

In AMQP 0-9-1, trace context travels in `MessageProperties.headers`. When crossing bridges, dead-lettering, retries, or services in other languages, verify headers are **preserved and typed correctly** rather than checking only the body.

### Is Trace Context Business Data?

**No.** Traces observe a single execution and are subject to sampling, exporter loss, or retention expiry. Systems must still function correctly when trace headers are absent. For messages from a legacy producer without tracing, the consumer should **start a new trace** (if tracing is enabled) and process business logic normally.

## 4. Enabling Micrometer Observation on Both Producer and Consumer

Spring AMQP **3.0 and later** supports Micrometer Observation for `RabbitTemplate` and listener containers. When Observation is enabled and a tracing bridge is configured, Spring creates producer/consumer spans and propagates trace context across messages. Enabling only the producer without the consumer leaves you with send spans but **no linked message-processing spans**.

### 4.1. Dependencies and Configuration for Spring Boot 3.x

Gradle example (letting Spring Boot manage dependency versions):

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // One tracing choice: Micrometer Tracing + OpenTelemetry.
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

An application using Brave/Zipkin requires a different dependency set; **never** enable two tracing bridges accidentally at once. To export traces to a collector in real environments, configure endpoint, TLS, and exporter properties matching your Spring Boot version.

```yaml
spring:
  application:
    name: fulfillment-service
  rabbitmq:
    template:
      observation-enabled: true
    listener:
      simple:
        observation-enabled: true

management:
  tracing:
    sampling:
      probability: 1.0 # Lab only; set by budget in production.
```

These properties apply to **RabbitMQ AMQP 0-9-1** with `RabbitTemplate` and the simple listener container in Boot 3.x. If using `DirectRabbitListenerContainer`, set `spring.rabbitmq.listener.direct.observation-enabled=true`. For **manually constructed** templates/factories, do not assume Boot properties affect custom beans—enable Observation directly on those beans.

**Version note:** In newer Spring Boot versions with separate RabbitMQ AMQP 1.0 modules, property names and client classes differ. This lesson focuses on Spring AMQP 0-9-1; do not copy `spring.rabbitmq.*` settings to an AMQP 1.0 client expecting identical tracing behavior.

### 4.2. Explicit Java Configuration for Custom Beans

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservedRabbitConfiguration {

    @Bean("observedRabbitTemplate")
    public RabbitTemplate observedRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean("observedListenerFactory")
    public SimpleRabbitListenerContainerFactory observedListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setObservationEnabled(true);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

This example assumes Spring Boot provides a suitable `ObservationRegistry` and a configured tracing bridge. In plain Spring without Boot, you must **provide and register an `ObservationRegistry` and tracing handlers**; calling `setObservationEnabled(true)` when the registry is effectively a no-op will **not generate distributed traces**.

When Observation is enabled, legacy Micrometer Timers automatically collected by AMQP components are replaced by Observation timers. Avoid **double-counting** when updating dashboards or alerts. Certain **batch listener** modes do not create per-batch observations due to ambiguous tracing semantics; verify your listener type before expecting per-message spans.

## 5. Complete Example: Publishing with `messageId`, `correlationId`, and Automatic Tracing

Assume an HTTP request already has an active span from Spring tracing. We send `OrderCreated` to an explicit direct exchange, queue, and binding. `RabbitTemplate` observes the publish and injects trace context via the tracing bridge.

### 5.1. Topology

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservabilityTopology {

    @Bean
    public Declarables orderObservabilityDeclarables() {
        DirectExchange work =
                new DirectExchange("orders.events.x", true, false);
        DirectExchange dead =
                new DirectExchange("orders.dead.x", true, false);
        Queue workQueue = QueueBuilder.durable("orders.created.q")
                .deadLetterExchange("orders.dead.x")
                .deadLetterRoutingKey("orders.failed")
                .build();
        Queue deadQueue =
                QueueBuilder.durable("orders.dead.q").build();

        return new Declarables(
                work,
                dead,
                workQueue,
                deadQueue,
                BindingBuilder.bind(workQueue)
                        .to(work).with("orders.created"),
                BindingBuilder.bind(deadQueue)
                        .to(dead).with("orders.failed")
        );
    }
}
```

`RabbitAdmin` can declare this topology when a connection is established and the beans are managed. Durable exchanges and queues do **not** by themselves make publishing exactly once; if producers need publish guarantees, use publisher confirms/returns and retry/outbox patterns.

### 5.2. Producer Attaches Identifiers Without Manually Writing `traceparent`

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(
            @Qualifier("observedRabbitTemplate")
                    RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String publishCreated(
            String orderId,
            String requestCorrelationId) {
        // Generate eventId when the logical event originates.
        // If resending the same event, MUST reuse the stored ID.
        String eventId = UUID.randomUUID().toString();
        String correlationId = requestCorrelationId != null
                ? requestCorrelationId
                : UUID.randomUUID().toString();

        // Illustrative JSON with orderId already validated at the API.
        // Production should use ObjectMapper with an explicit DTO/schema.
        String json = """
                {"eventId":"%s","orderId":"%s","eventType":"OrderCreated"}
                """.formatted(eventId, orderId);

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("UTF-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(eventId);
        props.setCorrelationId(correlationId);
        props.setHeader("x-event-type", "OrderCreated");

        Message message =
                new Message(json.getBytes(StandardCharsets.UTF_8), props);

        // RabbitTemplate Observation injects propagation headers
        // per the configured propagator/tracer.
        rabbitTemplate.send(
                "orders.events.x", "orders.created", message);
        return eventId;
    }
}
```

This example uses `RabbitTemplate.send` with raw bytes to avoid depending on implicit message conversion. **Warning:** string-interpolating `orderId` directly into JSON is safe only when already validated/escaped; real applications should serialize DTOs with Jackson. In this code, `messageId` is **assigned by the application**—RabbitMQ does not automatically guarantee a unique ID on every message.

In particular, `rabbitTemplate.send(...)` can return before publisher confirmation arrives. When durability guarantees are needed, use `CorrelationData` for publisher confirms, `mandatory`/returns to catch unroutable messages, and a transactional outbox for DB → event consistency. `CorrelationData.id` is for **correlating a send attempt**, and need not match `MessageProperties.correlationId`.

### 5.3. Consumer Reads Identifiers and Preserves Trace via `@RabbitListener`

```java
import java.nio.charset.StandardCharsets;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrderCreatedListener.class);
    private final OrderDedupService dedupService;

    public OrderCreatedListener(OrderDedupService dedupService) {
        this.dedupService = dedupService;
    }

    @RabbitListener(
            id = "orderCreatedWorker",
            queues = "orders.created.q",
            containerFactory = "observedListenerFactory")
    public void receive(Message message) {
        String messageId =
                message.getMessageProperties().getMessageId();
        String correlationId =
                message.getMessageProperties().getCorrelationId();

        if (messageId == null || messageId.isBlank()) {
            throw new IllegalArgumentException("Missing messageId");
        }

        // Do not blindly trust external header values;
        // restrict characters/length before putting into logs.
        String safeCorrelation = safeForLog(correlationId);

        try (MDC.MDCCloseable correlation =
                     MDC.putCloseable("correlationId", safeCorrelation);
             MDC.MDCCloseable event =
                     MDC.putCloseable("eventId", safeForLog(messageId))) {

            String json =
                    new String(message.getBody(), StandardCharsets.UTF_8);
            log.info("Received OrderCreated");

            // Service must record processed eventId in the same transaction
            // as order side effects; do not rely solely on an in-memory check.
            dedupService.applyOnce(messageId, json);
            log.info("OrderCreated committed");
        }
        // AUTO acknowledges after the listener finishes successfully.
        // If the DB transaction throws, the container applies its error policy.
    }

    private static String safeForLog(String raw) {
        if (raw == null || raw.isBlank()) {
            return "unknown";
        }
        if (raw.length() > 128
                || !raw.matches("[A-Za-z0-9_.:-]+")) {
            return "invalid";
        }
        return raw;
    }
}

interface OrderDedupService {
    void applyOnce(String eventId, String json);
}
```

`OrderDedupService` is an illustrative contract to implement: a database transaction inserts the event ID into a unique-constrained inbox table alongside business updates; receiving the same ID again skips repeating side effects. Under default `AcknowledgeMode.AUTO`, the listener returns **after** the service transaction commits; only then does the container ACK the delivery.

**MDC does not create trace context.** MDC only attaches fields to logs on the active thread. Trace ID/span ID are normally injected into MDC by the tracing bridge within a span's scope; `MDC.putCloseable` above adds `correlationId`/`eventId` and **clears them automatically** on scope exit so prior message metadata never leaks to the next message on the same thread.

## 6. Inspecting a Distributed Trace and Logs Properly

Suppose a message carries:

```text
messageId     = evt-001
correlationId = checkout-2026-42
traceparent   = 00-4bf92f3577b34da6a3ce929d0e0e4736-...-01
```

When both producer and consumer enable Observation/tracing, the tracing backend may display:

```text
Trace 4bf92f3577b34da6a3ce929d0e0e4736
  ├── HTTP POST /orders
  │   ├── DB create order
  │   └── spring.rabbit.template (PRODUCER)
  └── spring.rabbit.listener (CONSUMER)
      ├── orders.process (optional business span)
      └── DB save fulfillment
```

This is a **logical diagram**; parent/link relationships between messaging spans and when spans appear depend on instrumentation, sampling, and how producer/consumer run. For messages passing through a retry queue hours later, systems may start a new trace or link history by event ID instead of stretching one trace indefinitely.

Example structured log:

```json
{
  "timestamp": "2026-11-26T03:00:00Z",
  "service": "fulfillment-service",
  "level": "INFO",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "a1b2c3d4e5f60708",
  "correlationId": "checkout-2026-42",
  "eventId": "evt-001",
  "queue": "orders.created.q",
  "operation": "fulfillment.create",
  "result": "committed"
}
```

Avoid logging full message bodies containing payment info, addresses, or personal data. Tracing backends also have retention limits; for long-term reconciliation, store stable business IDs in a database or audit log under proper retention policies.

### Adding a Business Span Without Putting `orderId` in Metric Tags

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class ObservedOrderProcessor {
    private final ObservationRegistry registry;
    private final OrderDedupService dedup;

    public ObservedOrderProcessor(
            ObservationRegistry registry,
            OrderDedupService dedup) {
        this.registry = registry;
        this.dedup = dedup;
    }

    public void process(String eventId, String json) {
        Observation observation =
                Observation.createNotStarted("orders.process", registry)
                        .lowCardinalityKeyValue("operation", "apply-event")
                        .start();
        try (Observation.Scope scope = observation.openScope()) {
            dedup.applyOnce(eventId, json);
        } catch (RuntimeException ex) {
            observation.error(ex);
            throw ex;
        } finally {
            observation.stop();
        }
    }
}
```

This Observation becomes a child span of the listener span **when a valid active observation context exists**. `operation=apply-event` is low-cardinality; never put `eventId`, `correlationId`, `orderId`, or `traceId` into **low-cardinality metric tags**, because distinct values per message explode time series counts. If IDs are genuinely needed on trace spans, consider access- and cost-controlled span attributes and never log PII.

## 7. Propagating correlationId Across Request/Reply

In the RPC pattern (`RabbitTemplate.convertSendAndReceive(...)` paired with a replying listener), AMQP `correlationId` serves a special role:

```mermaid
sequenceDiagram
    participant A as RPC Client
    participant Q as requests.q
    participant B as @RabbitListener server
    participant R as reply-to
    A->>Q: Request + replyTo + correlationId=C123
    Q->>B: Deliver request
    B->>R: Reply + correlationId=C123
    R->>A: Match outstanding request C123
    Note over A,B: Trace context continues across messages<br/>while correlationId matches the reply
```

`RabbitTemplate` manages correlation for request/reply, including generating or recording the correlation needed to match replies. Some configurations may **overwrite or use a different correlation property/header**. Therefore, do not blindly replace `MessageProperties.correlationId` with an HTTP session ID right before an RPC call without checking `RabbitTemplate` settings (`userCorrelationId`, correlation key, and reply handling).

**Recommended separation:**

- Use **AMQP `correlationId`** according to the RPC contract when the framework needs it to match replies.
- When you need business correlation across an entire workflow, use a dedicated application header such as `x-business-correlation-id` or a `workflowId` field in the payload.
- Use **trace context** to link request, processing, and reply spans; never replace `traceId` with RPC `correlationId`.
- When publishing a **reply**, preserve correlation per request/reply rules; do not substitute the reply's `messageId` for correlation.
- Request and reply `messageId` values belong to **two distinct logical messages**; they can have different IDs while sharing the same `workflowId`.

Across Spring AMQP versions, Observation support for reply messages varies. For example, starting in Spring AMQP **4.2**, listener-sent replies receive their own producer observation and propagate trace context when Observation is enabled. When tracing replies on earlier versions, verify with integration tests instead of assuming replies automatically carry spans and `traceparent`.

## 8. Retry, Requeue, and DLQ: Which IDs Stay, How Traces Change?

A message may pass through these stages:

```mermaid
flowchart LR
    P["Producer<br/>eventId=E42"] --> Q["work.q"]
    Q --> C["Consumer attempt 1"]
    C -->|"NACK/requeue"| Q
    C -->|"reject(false)"| DLX["DLX"]
    DLX --> DLQ["dead.q"]
    DLQ --> REPLAY["Manual replay"]
    REPLAY --> Q
```

| Step | `messageId`/event ID | Business correlation | Trace context |
| --- | --- | --- | --- |
| Retry/redelivery of the **same logical delivery** | Keep stable for dedup | Keep stable | Broker may keep original publish headers; consumer gets a new execution span |
| Broker-performed dead-lettering | Usually preserves message identity and adds dead-letter metadata like `x-death` | Can stay unchanged | Trace headers may be forwarded, though do not mistake `x-death` for tracing |
| Application publishes a **retry copy** | Keep event ID **if it is still the same logical event**; track attempt count separately | Keep workflow correlation | May emit a new publish span; do not blindly copy stale `traceparent` |
| Emitting a follow-up business event | **New `messageId`** | Can keep `workflowId` | Current trace context is injected into the new message |
| Manual replay days later | Keep original event ID if replaying the same side effect | Keep business correlation or lineage | New trace with audit/links back to the old trace if needed; do not assume the old trace still exists |

If you build a relay/retry by **copying every received header verbatim and republishing**, old `traceparent`, `tracestate`, or B3 headers from the original publish may **misrepresent the current active span**. Let instrumentation inject context from the active scope; keep business IDs stable while managing retry metadata (attempt count, reason, original queue) cleanly.

**Important dedup note:** RabbitMQ does not generate `messageId` automatically for every message. If the original producer omits an ID, the consumer must rely on another business idempotency key, such as `eventId` in JSON. `deliveryTag` **cannot be used** because it is scoped to a channel and changes on redelivery.

### Publisher Confirm Is Not Consumer ACK

In Spring AMQP:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData confirmCorrelation =
        new CorrelationData("publish-attempt-123");
rabbitTemplate.convertAndSend(
        "orders.events.x",
        "orders.created",
        "event-body",
        confirmCorrelation);
```

Here `CorrelationData.id` **matches the publisher confirm result**. It can differ from `MessageProperties.correlationId` and `messageId`. A publisher confirm ACK means the broker accepted the publish under confirm semantics—**not** that a consumer ACKed or committed to its database.

For unroutable messages, a confirm can still ACK; hence you need `mandatory=true` and returned messages if verifying queue ingress is required. Correlation values only aid **investigation** and signal matching; they do not make delivery durable by themselves.

## 9. Preserving Trace Context Across Thread Hops

Tracing context and MDC are typically stored in a **thread-local scope**. If a listener invokes:

```java
executor.execute(() -> shippingService.bookShipment(orderId));
```

then `shippingService` on the worker thread may have **no current trace/span**, logs lose `traceId`, and downstream publishes start disconnected traces. To solve this, Spring Framework 6.1+ offers `ContextPropagatingTaskDecorator` (with Micrometer Context Propagation):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class TraceContextExecutorConfiguration {

    @Bean("messageWorkExecutor")
    public ThreadPoolTaskExecutor messageWorkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("message-work-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This is a **way to propagate observability context**, not a guarantee that work finished. With `@RabbitListener` `AcknowledgeMode.AUTO`, if the method merely submits a task and returns, the container can **ACK before the task actually completes**. For long-running work, wait synchronously in the listener or use async returns (`CompletableFuture`) with proper acknowledgement/lifecycle handling, and test shutdown/redelivery.

### What to Propagate to `CompletableFuture`, Reactor, or Schedulers?

- `CompletableFuture.supplyAsync(..., executor)` using the context-propagating executor.
- With Reactor, check Reactor context propagation and `spring.reactor.context-propagation` for your Boot version.
- For scheduled jobs starting **without an incoming request**, start a fresh root trace; never retain an old request's scope/trace forever.
- For outbox relays or retries hours later, business `eventId` and `correlationId` are the reliable linking keys; traces can connect via span links or log metadata rather than clinging to a closed `ThreadLocal`.

## 10. Metrics, Logs, and Traces Complement Each Other

Each of the three signals answers a different question:

| Signal | Question answered | Examples |
| --- | --- | --- |
| **Metrics** | How slow or error-prone is the system overall? | `spring.rabbit.listener` timer; `messages_ready` backlog; DLQ size |
| **Logs** | What did one specific execution do, and what was the outcome? | `eventId`, `correlationId`, queue, `redelivered`, error type |
| **Traces** | How do operations across services relate, and where did time go? | HTTP → Rabbit publish → listener → DB/HTTP |

Spring AMQP provides Micrometer Observation metrics such as `spring.rabbit.template` and `spring.rabbit.listener`; when tracing is enabled, they also emit spans per conventions. RabbitMQ broker indicators like consumer count, queue depth, `messages_unacknowledged`, redeliveries, and DLQ still require broker dashboards or metrics exporters—do **not** assume turning on Spring tracing automatically gives full broker metrics.

### Choosing Low-Cardinality Metric Tags

| Controlled tags to use | Avoid putting into metric tags |
| --- | --- |
| `service`, `environment`, `listener.id` | `messageId`, `eventId` |
| Bounded `queue` or exchange names | `correlationId` |
| `outcome` (`success`, `retry`, `dead-letter`) | `traceId`, `spanId` |
| `exception.class` with bounded exception types | `orderId`, `paymentId`, `userId` |
| `routingKey` if values are small and stable | Routing keys containing dynamic tenant/user IDs |

When tagging metrics by queue name, avoid spawning thousands of dynamic uniquely named queues and putting their raw names into tags. Define clear baselines/SLOs: error rate, p95/p99 processing latency, publish/confirm latency, redelivery rate, and message age in queues.

### Recommended Log Structure

A log record for a single delivery should include:

```text
timestamp
service / environment / version
traceId / spanId (when tracing is active with sampling/bridge)
correlationId or workflowId
messageId or eventId
queue / listenerId / redelivered
businessOperation / attempt / outcome
errorCode (if any)
```

Do not log the entire RabbitMQ `Message` if payloads contain sensitive data. External headers can be overly long or contain control characters; sanitize and truncate before logging.

## 11. Checklist for Testing Context Propagation Across RabbitMQ

Before claiming an app "has distributed tracing", verify with **concrete scenarios** in a test environment:

| Code | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Active HTTP span → `RabbitTemplate` publish → listener receives | Producer and consumer spans link under the chosen propagation format |
| T02 | Consumer receives message from legacy producer without trace headers | Listener still processes; tracing may start a new root trace |
| T03 | Producer sets `messageId=E1`, `correlationId=C1` | Consumer reads exact E1/C1 via AMQP properties |
| T04 | Republish the **same logical event** after confirm timeout | Keeps E1; DB inbox creates no duplicate side effects |
| T05 | Consumer commits DB then drops connection before ACK | Redelivery may happen; E1 dedup remains accurate |
| T06 | Message moves to DLX/DLQ | Original ID, `x-death`, and queue can be traced; do not rely on the old trace still being exported |
| T07 | Listener publishes a second event E2 | E2 gets a new `messageId` distinct from E1; workflow correlation can keep C1 |
| T08 | `@Async` or executor inside listener | Context continues on worker thread when task decorator is configured |
| T09 | Low sampling rate enabled | Business logic and correlation IDs still work even when traces are not exported |
| T10 | RPC request/reply | Spring matches replies via correlation; tracing does not alter matching semantics |
| T11 | Batch consumer or native stream | Verify actual Observation support level; do not assume one span per message |
| T12 | Producer uses B3, consumer expects W3C | Detect split traces; standardize propagator |

### A Small Integration Test for `messageId` and `correlationId`

For tests inspecting headers before a real listener consumes them, use a **dedicated test queue** with no background listener subscribed. Assume queue `trace.test.q` exists and is bound to exchange `trace.test.x` with routing key `trace.test`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class AmqpIdentityIT {

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Test
    void preservesBusinessIdsAcrossPublishAndReceive() {
        MessageProperties props = new MessageProperties();
        props.setMessageId("evt-test-123");
        props.setCorrelationId("checkout-test-456");
        props.setContentType("text/plain");

        rabbitTemplate.send("trace.test.x", "trace.test",
                new Message("ok".getBytes(StandardCharsets.UTF_8), props));

        Message received =
                rabbitTemplate.receive("trace.test.q", 10_000L);
        assertNotNull(received);
        assertEquals("evt-test-123",
                received.getMessageProperties().getMessageId());
        assertEquals("checkout-test-456",
                received.getMessageProperties().getCorrelationId());
    }
}
```

The test above **verifies only AMQP message properties**; it does not prove trace context propagated. To test tracing, start an incoming Observation/span during publish, use a tracing exporter/test span handler or an instrumented `@RabbitListener`, and compare the **extracted trace ID at the consumer** with the producer's. When using W3C propagation, you can check for a valid `traceparent` header, but do not hard-code that header name if the system uses B3.

When using publisher confirms in tests, wait for confirmation before concluding a publish reached the broker. `RabbitTemplate.receive` is simple polling and does not substitute for testing consumer listener spans. **Never run tests against a production queue** because `receive()` actively consumes and may ACK deliveries.

## 12. Common Troubleshooting Symptoms

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| Consumer logs lack `traceId` | Observation disabled on listener, missing tracing bridge, missing registry, or lost context | Verify `observation-enabled`, dependencies, and scope/thread |
| Producer has trace but consumer starts a new trace | Mismatched propagator, stripped headers, converter/bridge dropped headers | Inspect headers on a test message; align W3C/B3 |
| Trace appears in backend but missing from logs | Log pattern omits MDC or pipeline filters it | Configure structured logging, trace/span fields, and ingestion |
| Publish span exists but no consume span | Custom listener factory did not enable Observation | Call `setObservationEnabled(true)` on the right factory |
| Consume span appears yet DB did not commit | Trace spans measure execution, not transaction safety | Rely on DB commit/ACK; never infer outcome from a span |
| `messageId` null on many messages | Producer does not set an ID | Require `eventId` in schema or set `messageId` in producer |
| `correlationId` changes unexpectedly in RPC | `RabbitTemplate` manages request/reply correlation | Separate business workflow ID from RPC correlation; check template config |
| Trace breaks after async handoff | Executor does not propagate observations | Add `ContextPropagatingTaskDecorator`; inspect thread boundaries |
| Retries spawn multiple separate traces | Replay lacks active parent or headers were replaced | Link by `eventId`/`workflowId`; use explicit span links/context |
| Metrics time series explosion | Putting `orderId`/`traceId` in labels | Use low-cardinality tags only |
| `traceId` in logs but absent in backend | Sampling/exporter misconfigured or exporter failing | Check sampling, endpoint, network, and exporter logs |
| DLQ fills up yet trace dashboards look fine | Tracing watches application calls, not full broker state | Pair with queue/DLQ metrics, alerts, and business logs |

### When Investigating a "Missing" Message

Follow this order:

1. Look up `eventId`/`messageId` in the outbox or producer logs: **did the intent to publish commit?**
2. Check publisher confirms/returns: **did the exchange and binding route to the queue?**
3. Check backlog, `ready`/`unacked`, consumers, and DLQ: **where is the broker holding it?**
4. Search `correlationId` to gather all events belonging to the workflow.
5. Open the trace (if present) to pinpoint slowness or failures inside each service.
6. Inspect the inbox/DB state to verify whether business side effects committed.

Never invert this order by assuming "no trace means the message was never published." Traces can be dropped by sampling or an unreachable exporter while publishing and processing succeeded.

## 13. Security and Governance of Observability Data

Trace headers cross trust boundaries like any other inbound data. Never let clients inject arbitrary IDs and treat them as authorization keys or trusted idempotency keys without validation.

- `traceparent` must be validated by the propagator; externally supplied identifiers are **not authentication proof**.
- `baggage` can cross many services and appear in headers/logs. **Never** put tokens, passwords, emails, card numbers, or customer content in baggage.
- Client-supplied `correlationId` should enforce length/character limits and may be replaced with an application-issued ID; never trust it for access control.
- `messageId`/`eventId` must follow domain uniqueness and dedup rules; never accept an arbitrary ID as "already paid" without checking DB state.
- Traces, logs, and messages have **different retention lifecycles**. When long-term business evidence is required, use a controlled audit database rather than relying solely on a tracing backend.
- Limit span/attribute volume and sampling rates to avoid overwhelming observability infrastructure under high message throughput.

## 14. Self-Check Questions

1. Distinguish `traceId`, `spanId`, `correlationId`, and `messageId` using an `OrderCreated → PaymentCaptured` example.
2. If a consumer receives the same message again after a lost ACK, why can't `deliveryTag` serve as a dedup key?
3. What does `RabbitTemplate.setObservationEnabled(true)` solve, and why must Observation still be enabled on the listener factory?
4. Why can two services using different propagation formats (W3C/B3) show up as two disconnected traces for the same message?
5. An app configures tracing but publishes inside `CompletableFuture.supplyAsync` using the default executor. Where can the trace break, and how do you fix it?
6. In Spring AMQP request/reply, why can overwriting `MessageProperties.correlationId` with a workflow ID break reply matching?
7. When republishing the same event after a confirm timeout, should you reuse or regenerate `messageId`? When should a new ID be generated?
8. Why shouldn't `eventId` or `traceId` be used as Micrometer metric labels?
9. When the broker dead-letters a message to a DLQ, which metadata should be preserved for investigation? Is the original trace guaranteed to still be exported?
10. Design a test proving producer and consumer share one trace while `messageId` and `correlationId` are preserved independently.
11. If logs show `traceId` but the tracing backend is empty, how should you inspect sampling and the exporter?
12. Walk through tracing a "missing" `OrderPaid` from outbox to publisher confirm, queue/DLQ, and the inbox table.

**Takeaway:** Trace context **links execution spans**, `correlationId` **ties workflows or RPC pairs**, and `messageId` identifies **a logical message/event**. Enable Micrometer Observation on both `RabbitTemplate` and `@RabbitListener` containers, propagate traces via the propagator, keep business IDs stable across retries, protect business invariants with idempotency and ACKs, and combine traces with logs and RabbitMQ metrics for full observability.

### Official References

- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): enabling Observation for `RabbitTemplate`/listener factories, conventions, and batch listener limitations.
- [Spring AMQP — Micrometer Observability Metrics/Spans](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): observation names/tags for templates and listeners.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, exporters, and sampling.
- [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html): context propagation across threads/reactive pipelines.
- [Spring Boot — RabbitMQ Configuration Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.template.observation-enabled` and listener observation.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` formats.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing publisher confirms, delivery acknowledgements, and redeliveries.
