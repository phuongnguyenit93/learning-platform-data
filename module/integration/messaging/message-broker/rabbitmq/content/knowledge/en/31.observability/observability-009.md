# Correlating Application Logs with `messageId`, `correlationId`, and Trace Context

## 1. Scenario: A Message Crosses Multiple Services While Logs Break Apart

In a RabbitMQ system, `Order Service` publishes an `OrderCreated` event to an exchange; `Inventory Service` consumes from a queue, updates its database, and emits `InventoryReserved` to `Shipping Service`. Each service runs multiple replicas receiving messages on different threads; sometimes messages retry or route into a dead-letter queue (DLQ). When an operator asks **"Where did order `order-1001` get delayed?"**, three disconnected log lines:

```text
14:01:00 INFO  publish success
14:01:01 INFO  received message
14:03:02 ERROR database timeout
```

are nearly useless: there is no way to tell whether they belong to the same event, whether `publish success` meant the Java call returned or RabbitMQ confirmed with a publisher ACK, or which consumer failed.

To observe asynchronous flows end-to-end, coordinate **three distinct types of identifiers**:

- **`messageId`:** identifies a specific message or, per application contract, a specific logical event.
- **`correlationId`:** links a message to a request, workflow, RPC, or business process spanning multiple messages.
- **Trace context:** propagates distributed tracing context across processes, including `traceId`, `spanId`, and carrier headers such as W3C `traceparent`.

This lesson belongs to the **Observability** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module teaches building asynchronous messaging with exchanges, queues, bindings, routing, and Java/Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. Attaching the right event identity to logs lets you verify **every reliability boundary** instead of guessing from vague log lines.

After this lesson, you will be able to:

1. Distinguish `messageId`, `correlationId`, `traceId`, `spanId`, `deliveryTag`, and publisher `CorrelationData`.
2. Design a **logging contract** spanning publisher, broker, consumer, retry, and DLQ.
3. Attach IDs to RabbitMQ `MessageProperties` and emit structured logs via SLF4J MDC in Spring AMQP.
4. Enable Micrometer Observation/tracing on `RabbitTemplate` and `@RabbitListener`, understanding header propagation.
5. Verify trace continuity across HTTP request → publish → consume → downstream while preventing data leaks.
6. Build a test matrix, dashboard, and runbook for lost confirms, redeliveries, RPC timeouts, and failed messages.

## 2. Identity Map: No Single ID Does Everything

| Name | Proper Scope | Source | On Retry/Forward |
| --- | --- | --- | --- |
| **`messageId`** | Specific logical message/event. | Set by publisher in AMQP properties. | Usually **preserved** when resending the **same event**; new events get new IDs. |
| **`eventId`** | Immutable business-layer ID for idempotency. | Outbox/event producer. | Kept stable across retries, redeliveries, and cross-cluster forwarding. |
| **`correlationId`** | Request, RPC, or multi-event workflow. | Edge request/orchestrator or RPC client. | Per contract: may stay constant across messages belonging to one workflow. |
| **`traceId`** | Distributed trace for a chain of work. | Tracing SDK/observation context. | May propagate via message headers; subject to sampling, lifetime, and tracing policy. |
| **`spanId`** | Single unit of work in a trace (e.g., publish or consumer handling). | Tracing instrumentation. | **Unique** per span; never copy a `spanId` as an event ID. |
| **`traceparent`** | W3C envelope carrying trace context to the next hop. | Tracing propagator. | **Injected/extracted**; never used as a business dedup key. |
| **`deliveryTag`** | Delivery on **one AMQP channel** for ACK/NACK. | Assigned by broker. | Not a global ID; resets per channel/delivery; never use for cross-service correlation. |
| **`CorrelationData.id`** | Single publish attempt tracked by Spring publisher confirms. | Publisher/Spring AMQP. | Can hold a per-attempt ID; **not equivalent** to AMQP `correlationId`. |
| **`redelivered` / `x-death`** | Indicators that a delivery was redelivered or dead-lettered. | RabbitMQ broker per mechanism. | Helpful for retry debugging; does not replace `messageId`/`eventId`. |

Example of one order flowing across multiple events:

| Event | `messageId` / `eventId` | `correlationId` | Relationship |
| --- | --- | --- | --- |
| `OrderCreated` | `evt-101` | `order-flow-77` | Starts workflow. |
| `InventoryReserved` | `evt-102` | `order-flow-77` | **New** event; does not reuse `evt-101`. |
| `PaymentCaptured` | `evt-103` | `order-flow-77` | Same workflow, new message. |
| Retry #2 of `InventoryReserved` | `evt-102` | `order-flow-77` | Same logical event re-emitted. |

**Critical rule:** RabbitMQ **does not auto-generate `messageId` for every message** and **does not deduplicate by `messageId`**. Producers must populate it if required, and consumers must enforce their own idempotency (such as a unique constraint on `(consumer, eventId)`).

### `messageId` and `correlationId` Do Not Have to Be Equal

In request-reply (RPC), a client sets `correlationId` to match an incoming response with its waiting request. In event-driven workflows, many messages share one `correlationId` while each carries a distinct `messageId`. Always assigning both fields the same UUID without a clear reason makes debugging retries, duplicates, and RPC timeouts harder.

### `CorrelationData` in Spring AMQP Is a Separate Tracking Axis

`CorrelationData` maps a broker **publisher confirm** back to a specific `RabbitTemplate` send call. You can assign `CorrelationData.id` as an **attempt ID** while simultaneously setting:

```text
messageId = evt-102                # logical event, stable across retries
correlationId = order-flow-77      # workflow
CorrelationData.id = attempt-3f6   # single publish attempt
traceId = ...                      # created/managed by tracing context
```

A publisher confirm ACK proves only that the broker accepted the publish under confirm semantics—it **does not** prove the message routed to the target queue or that the consumer committed business state. To catch unroutable messages, use mandatory publishing/returns; to verify business completion, track consumer/DB state separately.

## 3. Trace Diagram of an Asynchronous Flow

```mermaid
sequenceDiagram
    participant H as HTTP / API Client
    participant O as Order Service
    participant R as RabbitMQ broker
    participant I as Inventory Service
    participant D as Inventory DB

    H->>O: POST /orders (workflow order-flow-77)
    Note over O: Server span, traceId=T
    O->>R: Publish OrderCreated\nmessageId=evt-101\ncorrelationId=order-flow-77\ntraceparent=...
    R-->>O: Publisher confirm ACK
    Note over O: Broker ACK != consumer completed
    R->>I: Deliver evt-101 (consumer span)
    Note over I: Extract trace context\nlog with evt-101 + order-flow-77 + traceId
    I->>D: Transaction updates inventory
    D-->>I: Commit
    I-->>R: Consumer ACK
```

`messageId` and `correlationId` are RabbitMQ **message properties**, whereas `traceparent` is typically injected into **message headers** by a propagator. The consumer trace is a distinct processing unit, not a continuation of the publisher's HTTP thread. If a job sits queued for hours, some tracing systems use **span links** instead of direct parent-child spans to model the async handoff; exact representation depends on your instrumentation and version semantics.

One distributed trace links spans for an initial request, but you should not expect every event in a multi-day workflow to belong to **a single trace**. In long workflows, `correlationId`/workflow ID and durable event IDs tie all related logs and traces together.

## 4. Logging Contract: Finding One Message Across All Services

Standardize log field names and meanings across every publisher and consumer:

| Log Field | Example Value | Notes |
| --- | --- | --- |
| `timestamp` | `2026-11-28T08:00:00Z` | UTC/ISO-8601 for cross-region comparison; requires NTP sync. |
| `level`, `logger`, `service` | `INFO`, `OrderPublisher`, `orders-service` | Identifies emitting process/version and component. |
| `event` or `action` | `rabbit.publish.attempt`, `rabbit.consume.completed` | Controlled action names rather than vague free text. |
| `messageId` | `evt-101` | Kept identical across retries of the same logical event. |
| `correlationId` | `order-flow-77` | Groups related requests/workflows. |
| `traceId` / `spanId` | Generated by tracer | Never pull arbitrary headers and pretend they represent an active span. |
| `eventType` / `schemaVersion` | `OrderCreated` / `1` | Aids filtering schema and routing errors. |
| `exchange`, `routingKey`, `queue` | `orders.events.x`, `orders.created`, `orders.created.q` | Separates publish and receive paths. |
| `vhost` / `cluster` | `orders` / `rabbit-a` | Essential in multi-env/multi-cluster setups. |
| `attemptId` / `retryAttempt` | `attempt-3f6` / `2` | Clarify retry counter source (app, broker, Spring Retry). |
| `redelivered`, `errorType`, `durationMs` | `true`, `DatabaseTimeout`, `236` | Keep sensitive exception payloads out of labels. |

**Structured log** example (illustrative values, not from a live system):

```json
{
  "timestamp": "2026-11-28T08:00:00Z",
  "level": "INFO",
  "service": "inventory-service",
  "event": "rabbit.consume.completed",
  "messageId": "evt-101",
  "correlationId": "order-flow-77",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "eventType": "OrderCreated",
  "queue": "orders.created.q",
  "redelivered": false,
  "durationMs": 236
}
```

Never log full message bodies, passwords, Authorization headers, card data, tokens, or PII just to "make tracing easier." When payload inspection is required for failed events, use an access-controlled, redacted quarantine; logs need only IDs, schema metadata, and minimal error classification.

## 5. Enabling Tracing in Spring Boot and Spring AMQP

Examples below use Java 17+, Spring Boot 3.x, Spring AMQP 3.x, RabbitMQ AMQP 0-9-1, and Micrometer Tracing. APIs and configuration properties can change across versions: when upgrading, consult official docs for **your exact Spring Boot/Spring AMQP release** and verify in a test environment.

### 5.1. Dependencies

Maven with Spring Boot parent/BOM version management:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

This stack enables Micrometer Observation/Tracing with a configured OTLP exporter. Adding dependencies **does not automatically** propagate traces across every `RabbitTemplate` or listener: enable observation on the corresponding AMQP components and verify header propagation in practice.

### 5.2. `application.yml` for the Lab

```yaml
spring:
  application:
    name: orders-observability-demo
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true

management:
  tracing:
    sampling:
      probability: 1.0 # Lab only; production typically uses controlled sampling.
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces

logging:
  pattern:
    level: "%5p [traceId=%X{traceId:-}, spanId=%X{spanId:-}, messageId=%X{messageId:-}, correlationId=%X{correlationId:-}]"
```

Inject environment variables from a secret store or controlled test env; **never commit real passwords to Git**. The OTLP endpoint above works only when a collector is listening for HTTP traces at that address; otherwise the app logs warnings when exporting traces. If the collector runs in another container or host, adjust `localhost` to the reachable endpoint.

`management.tracing.sampling.probability = 1.0` captures every trace in the lab, yet increases cost/data volume in production. Always logging `messageId`/`correlationId` lets you search logs even when a trace was sampled out, unexported, or expired.

### 5.3. Enabling Observation Explicitly on Publisher and Listener

Create `src/main/java/example/observability/RabbitObservabilityConfiguration.java`:

```java
package example.observability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitObservabilityConfiguration {
    public static final String EXCHANGE = "obs.orders.events.x";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "obs.orders.created.q";

    @Bean
    DirectExchange observedExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue observedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding observedBinding(Queue observedQueue, DirectExchange observedExchange) {
        return BindingBuilder.bind(observedQueue)
                .to(observedExchange)
                .with(ROUTING_KEY);
    }

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        template.setMandatory(true);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setObservationEnabled(true);
        return factory;
    }
}
```

This creates a **lab-dedicated topology**. `RabbitAdmin` can auto-declare exchanges/queues/bindings if the app holds `configure` permissions and auto-declaration is active. In production, enforce clear topology ownership; runtime accounts holding only `write`/`read` should generally not declare resources. Never grant admin rights to runtime apps merely to run a demo.

Defining a custom `RabbitTemplate` bean to enable `observationEnabled` requires reviewing Boot auto-configured template settings (retries, converters, returns callbacks, etc.) so nothing is accidentally dropped. Where an auto-configured `RabbitTemplate` already exists, prefer enabling observation via a customizer/API instead of replacing the bean. For listeners, `SimpleRabbitListenerContainerFactoryConfigurer` preserves Boot defaults before enabling observation.

**Avoid duplicate instrumentation:** if an OpenTelemetry Java agent or another instrumentation layer already instruments `RabbitTemplate`/listeners, verify the span hierarchy to avoid duplicate spans, extra overhead, or broken parent-child links.

### 5.4. Application Entry Point

```java
package example.observability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ObservabilityDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ObservabilityDemoApplication.class, args);
    }
}
```

The example below uses an HTTP endpoint to start a Spring MVC-instrumented request and then publish to RabbitMQ. Accessing a local broker requires an already provisioned broker, vhost, account, and credentials; enabling tracing **does not provision** them.

## 6. Publisher: Setting `messageId`, `correlationId`, and Meaningful Logs

Create `src/main/java/example/observability/OrderPublisher.java`:

```java
package example.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private static final Logger log = LoggerFactory.getLogger(OrderPublisher.class);
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String workflowId) {
        // Demo: static valid JSON payload containing no sensitive data.
        String eventJson = "{\"eventType\":\"OrderCreated\",\"schemaVersion\":1}";

        try (MDC.MDCCloseable m = MDC.putCloseable("messageId", eventId);
             MDC.MDCCloseable c = MDC.putCloseable("correlationId", workflowId)) {

            log.info("rabbit.publish.attempt exchange={} routingKey={}",
                    RabbitObservabilityConfiguration.EXCHANGE,
                    RabbitObservabilityConfiguration.ROUTING_KEY);

            rabbitTemplate.convertAndSend(
                    RabbitObservabilityConfiguration.EXCHANGE,
                    RabbitObservabilityConfiguration.ROUTING_KEY,
                    eventJson,
                    message -> {
                        MessageProperties props = message.getMessageProperties();
                        props.setMessageId(eventId);
                        props.setCorrelationId(workflowId);
                        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                        props.setHeader("eventType", "OrderCreated");
                        props.setHeader("schemaVersion", 1);
                        return message;
                    });

            // Method returning does not prove consumer receipt or broker confirm.
            log.info("rabbit.publish.send_call_returned");
        }
    }
}
```

`MessageProperties.setMessageId(...)` and `setCorrelationId(...)` populate AMQP basic properties; depending on instrumentation, W3C headers like `traceparent` are injected separately into `MessageProperties.headers`. **Never manually stuff a random string into `traceparent`**: trace context must be generated and propagated by a properly configured propagator.

`MDC.putCloseable` ensures both correlation keys are cleared when leaving scope; `traceId`/`spanId` are managed by the tracing integration. If a log writer runs on another thread or executor, thread-local MDC **does not follow automatically**: use proper context propagation rather than manual MDC copies without cleanup.

`convertAndSend` finishing means only that the client API call returned (or threw). To assert "broker accepted," observe **publisher confirms** for that publish attempt; to assert "business completed," observe consumer/DB state by correlation.

### 6.1. Triggering a Request for a Parent Trace

Create `src/main/java/example/observability/OrderDemoController.java`:

```java
package example.observability;

import java.util.Map;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/orders")
public class OrderDemoController {
    private final OrderPublisher publisher;

    public OrderDemoController(OrderPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Map<String, String> create() {
        String eventId = UUID.randomUUID().toString();
        String workflowId = UUID.randomUUID().toString();
        publisher.publish(eventId, workflowId);
        return Map.of("eventId", eventId, "correlationId", workflowId);
    }
}
```

The HTTP request creates a fresh event ID and workflow ID so learners can copy both to search logs. For real orders, the workflow ID may originate at an API gateway or saga orchestrator and **must remain unchanged** across subsequent messages in that workflow. This demo **lacks a transactional outbox and DB order persistence**, so do not treat it as promising "HTTP 202 guarantees the event cannot be lost."

## 7. Consumer: Extracting IDs from Message Properties and Setting MDC

Create `src/main/java/example/observability/OrderEventConsumer.java`:

```java
package example.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(OrderEventConsumer.class);

    @RabbitListener(queues = RabbitObservabilityConfiguration.QUEUE)
    public void consume(Message message) {
        MessageProperties props = message.getMessageProperties();
        String messageId = props.getMessageId();
        String correlationId = props.getCorrelationId();

        // Demo: helps spot messages missing metadata without storing null in MDC.
        String safeMessageId =
                messageId == null ? "missing" : messageId;
        String safeCorrelationId =
                correlationId == null ? "missing" : correlationId;

        try (MDC.MDCCloseable m = MDC.putCloseable("messageId", safeMessageId);
             MDC.MDCCloseable c = MDC.putCloseable(
                     "correlationId", safeCorrelationId)) {

            log.info(
                    "rabbit.consume.received queue={} eventType={} redelivered={} payloadBytes={}",
                    RabbitObservabilityConfiguration.QUEUE,
                    props.getHeaders().get("eventType"),
                    props.isRedelivered(),
                    message.getBody().length);

            // Demo logs only; production requires validation,
            // idempotency, DB transaction, and business logic.
            log.info("rabbit.consume.handler_returning");
        }
    }
}
```

In Spring listener container auto-ack mode (`AcknowledgeMode.AUTO`), when the listener method **returns normally**, the container sends the ACK per its lifecycle. Hence `handler_returning` in this log is **not** proof the broker received the consumer ACK. If the handler throws, requeue/reject/dead-letter behavior depends on container settings, retry advice, and error handlers.

In real apps, emit `business.committed` **after the business transaction commits** or against durable DB state rather than logging "processed" upon receipt. On unexpected errors, log `errorType` and route/vhost/queue without printing raw payloads or secrets.

### 7.1. Why Clean Up MDC?

`@RabbitListener` threads are reused for subsequent messages. MDC typically relies on **thread-local state**. If Consumer A sets `messageId=evt-101` without clearing it, logs for `evt-102` on the same thread still carry `evt-101`, causing dangerous **false correlation**.

```java
// ANTI-PATTERN: forgetting to clear MDC.
MDC.put("messageId", messageId);
process(message);
// If process throws, the thread is reused with stale MDC values.
```

Use `try-with-resources` as shown above, or `try/finally` restoring prior values when MDC scopes nest. Clear only **the keys managed by your code**; never call `MDC.clear()` indiscriminately when tracing integration manages `traceId`/`spanId` on the same thread.

### 7.2. What Happens When the Handler Calls `@Async` or an Executor?

MDC and many tracing contexts are thread-bound. If a listener submits work to an executor without propagating context, background logs lose `traceId`, `messageId`, and `correlationId`.

Remediation:

1. Separate **immutable business metadata** (`messageId`/`correlationId`) from thread-local state.
2. Pass that metadata explicitly to workers via strongly typed command/event objects.
3. Use Micrometer/Spring or OpenTelemetry **context propagation** for executors/task decorators.
4. Create a new span for the async work (or link to the source span per semantics) instead of manually copying the prior thread's `spanId`.
5. Close/restore scopes when the task finishes or throws.

Never merely copy a `traceId` string into MDC and claim distributed tracing is propagated: exporters/tracers still require a **valid active span context**.

## 8. How Does W3C Trace Context Cross RabbitMQ?

In HTTP, tracing headers ride on request headers. In AMQP 0-9-1, tracing instrumentation **injects** context into `MessageProperties.headers` on publish and **extracts** it in the listener upon consume.

W3C Trace Context uses a header formatted like:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             |  |                                |                |
          version           trace ID          parent span ID    flags
```

- `traceId` is 16 bytes (32 hex chars), shared across connected spans in a trace.
- `spanId` is 8 bytes (16 hex chars), unique per span; the parent portion of `traceparent` passes caller context to the receiver.
- `trace-flags` includes the sampled bit; it does not override configured sampling logic unilaterally.
- `tracestate` carries vendor tracing state; `baggage` can propagate app metadata but **must have strict security and size controls**.

Whether tracing uses W3C or another format (such as B3) depends on **propagator configuration**. Do not assume all headers are always present; publishers and consumers need matching propagators. When republishing via Shovel, Federation, bridge apps, or converters, verify whether tracing headers survive—never assume intermediaries preserve every header.

### 8.1. Auto-Instrumentation Is Preferred

With `RabbitTemplate.setObservationEnabled(true)` and listener container observation enabled, instrumentation creates publish/receive spans and propagates context via configured propagators. With proper Micrometer Tracing/OpenTelemetry setup, logs inside active spans automatically receive `traceId`/`spanId` in MDC.

Verify an HTTP → RabbitMQ → listener flow with evidence:

1. An HTTP server span is created for the API request.
2. `RabbitTemplate` sends the message with app-set AMQP `messageId`/`correlationId`.
3. The tracing propagator injects headers on publish; in a lab you can inspect **sanitized** metadata.
4. The listener receives the message and opens a consumer observation/span or linked context.
5. Spans export to the same backend/collector with parent/child or span-link relationships **matching your version's semantics**.

If `messageId` appears in listener logs without `traceId`, check whether consumer observation is disabled, a tracing bridge is missing, propagators mismatch, an intermediary stripped headers, or logging patterns omit MDC keys. Never fabricate a random trace ID into MDC as a workaround.

### 8.2. Manual Context Injection/Extraction for Custom Bridges

A bridge bypassing instrumented `RabbitTemplate` or using raw AMQP clients may need to invoke propagators manually. **Use manual propagation only where auto-instrumentation does not cover the path**, avoiding duplicate headers/spans.

Java helper for use with a **properly configured** OpenTelemetry SDK/propagator:

```java
package example.observability;

import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.MessageProperties;

public final class ManualTracePropagation {
    private ManualTracePropagation() {}

    private static final TextMapSetter<MessageProperties> SETTER =
            (properties, key, value) -> properties.setHeader(key, value);

    private static final TextMapGetter<MessageProperties> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(MessageProperties properties) {
                    return properties.getHeaders().keySet();
                }

                @Override
                public String get(MessageProperties properties, String key) {
                    Object value = properties.getHeaders().get(key);
                    if (value instanceof String s) {
                        return s;
                    }
                    if (value instanceof byte[] bytes) {
                        return new String(bytes, StandardCharsets.UTF_8);
                    }
                    return value == null ? null : value.toString();
                }
            };

    // Call after creating properties and right before publishing.
    public static void inject(OpenTelemetry otel, MessageProperties outgoing) {
        otel.getPropagators().getTextMapPropagator()
                .inject(Context.current(), outgoing, SETTER);
    }

    // Call on receipt to extract parent context for a processing span or link.
    public static Context extract(
            OpenTelemetry otel, MessageProperties incoming) {
        return otel.getPropagators().getTextMapPropagator()
                .extract(Context.current(), incoming, GETTER);
    }
}
```

Save this as `ManualTracePropagation.java` in a Java 17+ project with compatible OpenTelemetry API and Spring AMQP dependencies. Callers must pass a **real configured `OpenTelemetry` instance** (SDK and propagators), not a no-op instance. At publish time call `ManualTracePropagation.inject(otel, properties)`; on receipt call `Context parent = ManualTracePropagation.extract(otel, properties)`. `extract` **only restores context** without creating a consumer span; create a span with appropriate parent/link and close scope/end span in `finally`.

Brief span lifecycle example once `parent` is extracted:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Tracer tracer = otel.getTracer("example.custom-bridge");
Span span = tracer.spanBuilder("bridge.forward")
        .setSpanKind(SpanKind.PRODUCER)
        .setParent(parent)
        .startSpan();
try (Scope scope = span.makeCurrent()) {
    // Publish or process business logic; logs run inside active span.
} catch (Exception error) {
    span.recordException(error);
    throw error;
} finally {
    span.end();
}
```

This too is an **integration snippet**, not a standalone Java file; ensure compatible dependencies and OpenTelemetry APIs. For consumer or linked async work, choose `SpanKind` and parent/link semantics matching your messaging model rather than defaulting to `PRODUCER` everywhere.

### 8.3. Tracing Context Is Never a Business Key

- Traces can be sampled; critical messages must still process cleanly when no trace is exported.
- Retries or follow-on business events may land in different traces; `eventId`/`correlationId` must remain contract-stable.
- `tracestate`/`baggage` can carry sender-supplied data; enforce allowlists, size caps, and exclude secrets from logs.
- Long workflows running over hours can outlive trace retention. Use workflow IDs to join multiple traces when needed.
- Never trust raw incoming `traceparent` headers from untrusted callers as proof of origin or authentication.

## 9. Tracking Publisher Confirms Without Mixing Up IDs

On the publisher side, `rabbit.publish.send_call_returned` does not tell you RabbitMQ accepted the publish. For reliability, attach `CorrelationData` and log the **publish attempt**, while keeping `messageId` immutable for the logical event.

### 9.1. Per-Publish Confirm Future Example

Method illustrating addition to `OrderPublisher` above (requires the class's imports and `RabbitTemplate`):

```java
import java.util.UUID;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.slf4j.MDC;

public void publishWithConfirm(String eventId, String workflowId) {
    String attemptId = UUID.randomUUID().toString();
    CorrelationData attempt = new CorrelationData(attemptId);

    try {
        rabbitTemplate.convertAndSend(
                RabbitObservabilityConfiguration.EXCHANGE,
                RabbitObservabilityConfiguration.ROUTING_KEY,
                "{\"eventType\":\"OrderCreated\"}",
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setCorrelationId(workflowId);
                    return message;
                },
                attempt);
    } catch (AmqpException sendFailure) {
        // Synchronous failure right during the send operation.
        log.error(
                "rabbit.publish.send_failed messageId={} correlationId={} attemptId={} errorType={}",
                eventId, workflowId, attemptId,
                sendFailure.getClass().getSimpleName());
        return;
    }

    attempt.getFuture().whenComplete((confirm, failure) -> {
        // Callback may run on another thread: caller MDC does not follow automatically.
        try (MDC.MDCCloseable m = MDC.putCloseable("messageId", eventId);
             MDC.MDCCloseable c = MDC.putCloseable("correlationId", workflowId)) {
            if (failure != null) {
                log.warn("rabbit.publish.confirm_failed attemptId={} errorType={}",
                        attemptId, failure.getClass().getSimpleName());
            } else if (confirm != null && confirm.isAck()) {
                boolean unroutable = attempt.getReturned() != null;
                log.info("rabbit.publish.confirm_ack attemptId={} unroutable={}",
                        attemptId, unroutable);
            } else {
                log.warn("rabbit.publish.confirm_nack attemptId={}", attemptId);
            }
        }
    });
}
```

Note that this method is an **API illustration snippet**, not a standalone compilable file:

- `spring.rabbitmq.publisher-confirm-type=correlated` must be enabled on a `ConnectionFactory` supporting correlated confirms.
- `publisher-returns=true` and `mandatory=true` are required to catch unroutable messages via returned messages with proper callback/`CorrelationData` integration.
- A broker **confirm ACK** does not rule out `unroutable=true`. Confirm shows the exchange/broker processed the publish, whereas returned message reports no queue route matched under mandatory semantics.
- `attempt.getFuture()` completing does not prove a consumer received or ACKed the message. Timeouts or connection drops yield **unknown publish outcomes**; never jump to "the broker never got it."
- Log a **distinct `attemptId`** when retrying the same `eventId` to count attempts; never use `attemptId` as the consumer business ID.
- This demo method only logs outcomes and omits durable outbox, bounded inflight confirms, retry controllers, and confirm-recovery flows required in production.

### 9.2. Investigative Log Table for One Publish Flow

| Action | `messageId` | `correlationId` | `attemptId` | Meaning |
| --- | --- | --- | --- | --- |
| `rabbit.publish.attempt` | `evt-101` | `flow-77` | `att-1` | Application begins send. |
| `rabbit.publish.confirm_timeout` | `evt-101` | `flow-77` | `att-1` | **Outcome uncertain** for attempt 1. |
| `rabbit.publish.attempt` | `evt-101` | `flow-77` | `att-2` | Retry for the same logical event. |
| `rabbit.publish.confirm_ack` | `evt-101` | `flow-77` | `att-2` | Broker confirmed attempt 2. |
| `rabbit.consume.received` | `evt-101` | `flow-77` | Optional | Destination may see one or two deliveries. |

If attempt 1 actually persisted while the confirm was lost, the retry delivers a duplicate. Consumers must guard side effects via `eventId`/`messageId` and a durable idempotency store; **distributed tracing does not replace deduplication**.

## 10. Retries, Redeliveries, and Dead-Lettering: Keep the Same Event, Label the Attempt

RabbitMQ/Spring AMQP involves several distinct retry layers. Logs must separate them:

1. **In-listener Spring Retry:** can re-invoke the handler multiple times within **one AMQP delivery**; the broker may never have redelivered.
2. **Broker redelivery:** previous delivery was unACKed when channel/connection closed or message was requeued; `redelivered` may be set.
3. **TTL/DLX retry queue:** message dead-lettered through one or more queues; broker may append `x-death`.
4. **Application republish:** app constructs a new AMQP message for retry or DLQ; failing to copy properties/headers drops `messageId`/trace context.

| Retry Layer | IDs to Preserve | Observable Attributes | Common Mistake |
| --- | --- | --- | --- |
| Internal handler retry | Same logical `eventId` and workflow ID. | App attempt index from retry context. | Treating `x-death` as method call count. |
| Broker redelivery | Same logical `eventId` (if set by publisher). | Delivery `redelivered`; channel/consumer may change. | Using `deliveryTag` as a global message ID. |
| DLX move to retry/DLQ | Preserves IDs if transfer preserves properties; **verify**. | `x-death`, queue/routing shifts, and present headers. | Assuming every plugin/bridge preserves all tracing headers. |
| Application republish | Keep logical event ID; mint **new attempt ID**. | New producer span and confirm; log causation/retry metadata. | Generating a brand-new event ID for the same business event. |

### 10.1. Illustrative Logs for a Poison Message

```text
service=orders-consumer event=rabbit.consume.received
  messageId=evt-501 correlationId=flow-88
  redelivered=false queue=orders.created.q

service=orders-consumer event=rabbit.consume.failed
  messageId=evt-501 correlationId=flow-88
  errorType=InvalidSchema retryAttempt=1

service=orders-consumer event=rabbit.consume.failed
  messageId=evt-501 correlationId=flow-88
  errorType=InvalidSchema retryAttempt=2

service=orders-observer event=rabbit.dlq.observed
  messageId=evt-501 correlationId=flow-88
  queue=orders.failed.q deathReason=rejected
```

These are **illustrative logs**: `retryAttempt` and `deathReason` must be extracted explicitly by adapters/app code—do not assume Spring AMQP populates them in MDC automatically. RabbitMQ's `x-death` list records dead-letter hops and is not equivalent to Spring Retry attempt counts.

### 10.2. Where Can Traces Break Across DLQs?

When the broker dead-letters directly, message properties/headers generally ride along; when an **application** catches an error and constructs a new message to republish, tracing headers can be dropped or altered. Certain plugins/bridges also transform headers.

Therefore:

- When **retrying the same logical event**, preserve `eventId`/`messageId` and workflow `correlationId` per contract.
- When starting a **new processing attempt**, instrumentation can open a new span; never copy an old attempt's `spanId` onto the new span.
- When trace continuity breaks across multi-hour delays, query by `correlationId`/event IDs to join separate traces and consider span links.
- Never stitch broken traces by inventing random headers; use valid propagators and contexts.
- Monitor DLQs by **`messageId` + queue + death reason + time**, not queue depth alone.

### 10.3. Never Log "ACK Completed" Too Early

With manual acknowledgement, `channel.basicAck(deliveryTag, false)` sends an ACK frame for that delivery on that channel, where `deliveryTag` is meaningful only on that channel. Logging "ack_success" before calling `basicAck` is wrong; even after `basicAck` returns, the client has no publisher-confirm-style broker ACK confirming receipt of that ACK. Name the log `rabbit.consume.ack_requested` or clearly state the local checkpoint.

With `AcknowledgeMode.AUTO`, a log at the end of the listener method still runs **before the container sends the ACK**. To confirm business completion, check the DB transaction and durable state; to verify delivery settlement, pair with broker `messages_ready`/`messages_unacknowledged` and consumer error metrics.

## 11. RPC and Request-Reply: `correlationId` Matches Responses

In the RabbitMQ RPC pattern, a client sends a request carrying `replyTo` and `correlationId`; the reply returns the matching correlation ID so the client pairs it with the right pending request. The reply's `messageId` is normally different from the request's.

```mermaid
sequenceDiagram
    participant C as RPC Client
    participant R as RabbitMQ
    participant S as RPC Server
    C->>R: Request messageId=req-101\ncorrelationId=rpc-77\nreplyTo=reply.q
    R->>S: Deliver request
    S-->>R: Reply messageId=rep-102\ncorrelationId=rpc-77
    R-->>C: Deliver reply
    Note over C: Match pending[rpc-77]\nresponse correlation must match
```

Illustrative pending map:

```java
ConcurrentMap<String, CompletableFuture<String>> pending =
        new ConcurrentHashMap<>();

String correlationId = UUID.randomUUID().toString();
CompletableFuture<String> result = new CompletableFuture<>();
pending.put(correlationId, result);
try {
    // Send request with properties.correlationId = correlationId.
    sendRpcRequest(correlationId);
    String reply = result.get(5, TimeUnit.SECONDS);
    // Log messageId, correlationId, traceId (if any), and outcome.
} finally {
    pending.remove(correlationId, result);
}
```

This is a **Java pseudocode snippet** requiring imports, `sendRpcRequest`, and an app reply listener. The reply callback must read `correlationId` from the reply, look up the matching future, and complete it. Logging `rpc.timeout correlationId=...` does not prove the server never ran the request; a late reply may arrive afterward, requiring timeout policies, cleanup, and idempotency.

With Spring `RabbitTemplate.convertSendAndReceive(...)` or a reply listener container, leverage Spring's version-appropriate correlation/reply handling instead of hand-rolling a pending map unnecessarily. If your app already uses `correlationId` for a business workflow while `RabbitTemplate` needs its own internal ID for RPC matching, define an explicit mapping/header so they do not collide.

## 12. Querying Logs by Event, Workflow, or Trace

Three queries serve distinct questions:

| Question | Search First By | Then |
| --- | --- | --- |
| "Where did `evt-101` go?" | `messageId=evt-101` or `eventId=evt-101`. | Inspect publish attempts, confirms, receives, retries, DLQ, and DB outcome. |
| "Where is order workflow `flow-77`?" | `correlationId=flow-77`. | List **multiple message IDs** and traces inside the workflow. |
| "Which span slowed down this HTTP request?" | `traceId=<trace-id>`. | Inspect spans in the trace backend; cross-check message IDs and broker metrics. |
| "Why is the queue backed up?" | `queue`, `cluster`, `eventType`, time window. | Ready/unacked metrics, consumer lag, error rates, and sample IDs. |

**Pseudocode** query examples for any log platform:

```text
service in ("orders-service", "inventory-service")
AND messageId = "evt-101"
ORDER BY timestamp ASC

correlationId = "flow-77"
AND timestamp BETWEEN incident_start AND incident_end

traceId = "4bf92f3577b34da6a3ce929d0e0e4736"
```

These are not exact PromQL, LogQL, or SQL syntax; translate them to ELK/OpenSearch, Loki, Datadog, or your platform's query language. When aligning logs with traces, ensure clocks are synchronized so timelines line up; minor clock skew across hosts can still shift ordering slightly.

### 12.1. An Investigation Timeline Should Cover Every Boundary

```text
T0  HTTP accepted                correlationId=flow-77
T1  Event persisted to outbox    messageId=evt-101
T2  Publish attempt started      attemptId=att-1
T3  Broker confirm ACK           attemptId=att-1
T4  Consumer received            messageId=evt-101
T5  DB transaction committed     messageId=evt-101
T6  Listener method completed    messageId=evt-101
T7  Optional new event emitted   messageId=evt-102, same workflow
```

These milestones represent the **target observability model**; a simplified demo without an outbox will not emit `outbox.persisted`. T3 does not prove T5; T6 does not guarantee the broker received the consumer ACK; and during network faults, some milestones may be absent even when work succeeded.

## 13. Combining Logs, Traces, and Metrics Instead of One Source Alone

| Data Type | Best Answers | Caveats |
| --- | --- | --- |
| **Logs with IDs** | Which steps did a specific message hit? What error occurred? | Reliable only with a consistent contract and zero data leakage. |
| **Distributed traces** | Which spans spent time? Where did propagation break? | Sampling, span links, and retention can leave incomplete traces. |
| **Broker/consumer metrics** | Are backlog, throughput, redeliveries, confirm latency, or alarms rising? | Aggregate metrics contain no history of a single event ID. |
| **Business state/outbox ledger** | Was the order actually committed/accepted/transitioned? | Source of truth for business outcomes; does not replace logs/metrics. |

A minimal dashboard should display:

- Publish attempt rate, publisher confirm ACK/NACK/timeout rates, and confirm latency p95/p99.
- Consumer receive/processing rate, failure/retry rates, and duration p95/p99.
- Queue `messages_ready`/`messages_unacknowledged`, plus oldest pending event age if instrumented by the app.
- DLQ growth, redeliveries, poison message counts, and failed replay jobs.
- CPU, memory, disk alarms, connections/channels, and cluster/quorum health.
- Rate of messages missing `messageId`/`correlationId` and missing expected tracing headers.
- End-to-end business latency, e.g., from event creation to `InventoryReserved` commit.

Exact metric names and dimensions depend on RabbitMQ Prometheus plugin, Micrometer Observation, Spring AMQP version, and custom instrumentation. **Never assume** every metric above is exposed out of the box with those exact names. Metrics like **oldest business event age** and **missing correlation ID rate** normally come from the application or a ledger.

### 13.1. Avoiding the Cardinality Trap

Metric labels such as `eventId`, `messageId`, `correlationId`, or `traceId` grow **unboundedly**. Attaching per-message IDs to Prometheus counter/histogram labels spikes memory, storage cost, and query latency.

Prefer:

```text
# Example dimensions with bounded cardinality:
rabbit_consume_failed_total{
  service="inventory",
  queue="orders.created.q",
  errorClass="InvalidSchema",
  environment="staging"
}

# Not recommended for metrics:
rabbit_consume_failed_total{messageId="evt-<unique-per-message>"}
```

Metric names above are illustrative; implementations vary. **Individual IDs belong in logs/traces**, not as labels on every metric sample. Even labels like `queue`/`routingKey` explode cardinality if created dynamically per request or tenant—bound them by design.

### 13.2. Pivoting from Metrics to Logs and Traces

Suppose an alert reports rising `consumer_error_rate` on `orders.created.q`. Workflow:

1. Extract the time window, queue, service, and `errorType` from metrics.
2. Filter consumer logs for that queue/window and grab a sample `messageId`.
3. Search all logs for that `messageId` across publisher, consumer, retry, and DLQ; also pull `correlationId`.
4. Open the corresponding `traceId` if retained; inspect spans and per-hop timing.
5. Verify business/outbox ledger state and queue health rather than relying on one red span alone.
6. Correlate config changes, deployments, routing edits, or secret rotations around that timestamp.

## 14. Data Safety, Trace Sampling, and Retention

Correlation IDs are not secrets in every system, yet they can **indirectly leak sensitive data** if constructed from emails, phone numbers, account numbers, or customer identifiers. Prefer UUIDs/ULIDs or sensitivity-reviewed business IDs; never embed payloads/PII inside `correlationId`.

| Risk | Anti-Pattern | Recommendation |
| --- | --- | --- |
| Passwords/AMQP URIs in logs | Logging `ConnectionFactory`, `amqp://user:pass@host`, or full env dumps. | Redact credentials; keep secrets out of structured logs/span attributes. |
| PII in payloads | Logging full `Message.getBody()` on consumer errors. | Log only event type, ID, byte length, schema/error code; quarantine payloads with ACLs. |
| Oversized trace baggage | Placing email/tokens in `baggage` forwarded across clusters. | Allowlist keys, cap sizes, forbid secrets/PII, enforce trust boundaries. |
| Trace context spoofing | Trusting incoming trace headers as caller authentication. | Enforce auth/authz at protocol/API layers; trace IDs are observability only. |
| Unvalidated IDs | Oversized `messageId` or control characters injected into logs. | Enforce length caps, sanitize/escape logs, flag invalid metadata. |
| Log flooding | INFO on every retry or message at hundreds of thousands of events/s. | Choose log levels carefully, sample thoughtfully, log errors/transitions. |
| Short trace retention | Workflows span 24 hours while traces expire in a few hours. | Use `correlationId` and durable state to bridge traces; size retention properly. |
| Metric label explosion | Attaching `eventId` to every label. | Keep cardinality bounded; look up IDs via logs/traces. |

### Sampling Must Not Break Investigation

Sampling `10%` of traces does **not** mean 90% of messages lack `messageId`. Application logs for important events still carry IDs even when spans are sampled out. Never confuse **"no trace found"** with **"message was never processed."**

For auditable systems, never rely solely on sampled traces: keep a durable business state table, outbox/processed-event store, or access-controlled audit log with appropriate retention.

### Never Muddle Log Semantics for Convenience

- `rabbit.publish.send_call_returned`: client call finished, **not yet confirmed**.
- `rabbit.publish.confirm_ack`: broker confirmed the publish, not consumer commit.
- `rabbit.consume.received`: consumer received delivery, not yet processed.
- `rabbit.business.committed`: business DB transaction committed per contract.
- `rabbit.consume.handler_returning`: method about to return, not broker-confirmed ACK.
- `rabbit.dlq.observed`: observer saw the event in the DLQ, not resolved.

Clear technical event names prevent SREs from building dashboards or alerts on false assumptions.

## 15. Diagnosing Common Correlation Bugs

| Symptom | Causes to Check | Remediation |
| --- | --- | --- |
| Consumer log lacks `messageId` | Publisher omitted AMQP property; converter/bridge stripped it. | Verify producer properties and preservation on republish. |
| `messageId` changes on each retry | App generates a new UUID per send attempt for the same event. | Mint ID at outbox/event creation; keep immutable on retry. |
| Different event types share `messageId` | Reusing prior event ID for a follow-on event. | Mint a new `eventId`; link via `correlationId`/`causationId`. |
| `correlationId` always empty | Caller failed to initialize workflow/RPC correlation. | Define ID creation boundary and propagation contract. |
| `traceId` present at publisher, missing at consumer | Listener observation off, stripped headers, mismatched propagator, converter overwrite. | Inspect `traceparent` and runtime instrumentation in lab. |
| Consumer gets a new `traceId` on every retry | New async context/republish or span policy changed. | Search by `messageId`, use span links/propagation rather than forcing one long tree. |
| Logs of unrelated messages share `messageId` | MDC leak across reused listener/executor threads. | Use `try-with-resources`/`finally`; add thread-reuse tests. |
| `traceId` in logs yet missing in trace backend | Sampling/exporter/collector error or unflushed spans. | Inspect exporter, endpoint, sampling, and retention. |
| Log has `traceId` yet business DB state is wrong | Traces record spans executed, not data invariants. | Inspect DB transactions, ACKs, retries, DLQs, and event IDs. |
| Publisher logs "success" while queue stays empty | Logged send call only; mandatory returns or wrong exchange/binding. | Check confirms/returns and topology. |
| `CorrelationData.id` matches `correlationId`, causing wrong ACK logs | Per-attempt callback state collided across concurrent publishes. | Use unique `CorrelationData` per attempt; log both `attemptId` and logical `eventId`. |
| RPC reply arrives after caller timed out | Client removed pending future or server responded late. | Match `correlationId`, enforce deadline cleanup and idempotency. |
| Message in DLQ lacks matching trace | Properties dropped, sampled out, or republish skipped propagation. | Search by `messageId`/`correlationId`; inspect every hop. |
| Dashboard slow due to excessive time series | Random IDs added as metric tags. | Remove high-cardinality labels; move IDs to logs/traces. |
| Logs leak sensitive data once tracing turns on | Baggage, raw payloads, or broad header auto-logging. | Redact, allowlist, and tighten access/retention. |

### 5-Step Process When a Message "Goes Missing"

1. **Start with `eventId`/`messageId`** recorded in the outbox or returned by the API. If unavailable, use workflow `correlationId` and time window.
2. Check publish attempts, confirm ACK/NACK/timeouts, and mandatory returns; separate broker acceptance from routing.
3. Check receive logs on the right queue and vhost, inspecting redeliveries, retries, exceptions, and terminal DLQ moves.
4. Open the matching trace from logs to inspect spans; if broken, inspect context propagation or join traces via workflow ID.
5. Verify DB/outbox state and final business status. If still missing, inspect broker metrics/topology/network—never conclude "RabbitMQ deleted the message" without proof.

## 16. Correlation and Distributed Tracing Test Matrix

Use a dedicated test RabbitMQ instance via Testcontainers or a local container. Never run forced disconnects, schema faults, or collector outages against production. Use unique `eventId`s and finite timeouts rather than fixed `Thread.sleep`.

| Case | Action | What to Prove |
| --- | --- | --- |
| **T1 — Normal publish** | Create `evt-101` and `flow-77`; send to validly routed exchange. | Consumer properties carry both IDs; logs match. |
| **T2 — Trace HTTP → RabbitMQ** | Call `POST /demo/orders` with observation enabled. | Publisher/consumer logs share linked trace context; backend shows spans per config. |
| **T3 — Trace export disabled** | Stop collector or lower sampling in lab. | Messages still process; `messageId`/`correlationId` remain searchable in logs. |
| **T4 — Publisher confirm** | Publish with dedicated `CorrelationData`. | Log attempt ID and confirm outcome; never label confirm ACK as consumer completed. |
| **T5 — Unroutable** | Use unmatched routing key with `mandatory` + returns. | Separate returned message from publisher confirm; record exact outcome. |
| **T6 — Replay same event** | Resend `evt-101` after publisher timeout. | Same logical ID, distinct attempt IDs; consumer blocks duplicate side effects. |
| **T7 — Redelivery** | In lab, close consumer connection before ACK. | Logs retain correct event ID with `redelivered`; never treat `deliveryTag` as global ID. |
| **T8 — Spring Retry** | Handler fails transiently before succeeding. | App retry attempts counted separately; not inferred from `x-death`. |
| **T9 — Terminal DLQ** | Route poison event through bounded retry/DLX. | Contract `messageId`/workflow ID appears in DLQ observer logs; no infinite loop. |
| **T10 — Bridge republish** | App reads from A and republishes to B. | Trace headers inspected/re-injected as needed; logical event ID unchanged. |
| **T11 — Async executor** | Listener offloads work to a thread pool. | Context propagation works; MDC does not leak into the next event. |
| **T12 — RPC timeout** | Server replies past client deadline. | Logs track correlation ID, pending map cleans up, no mismatched responses. |
| **T13 — Sampling** | Lower trace export probability. | Missing trace is never interpreted as missing message; logs/state remain queryable. |
| **T14 — Security** | Send synthetic payload looking like secret/PII. | Zero raw bodies/credentials logged; trace baggage filtered. |
| **T15 — Metric cardinality** | Send many distinct event IDs. | Zero new Prometheus time series created per event ID. |
| **T16 — Multi-instance** | Run two consumers on the same test queue. | Every delivery logs its own `messageId`; no cross-contamination on thread reuse. |
| **T17 — Missing metadata** | Send message intentionally lacking `messageId`. | Consumer flags `missing`/invalid per policy instead of inheriting prior message's ID. |
| **T18 — Long workflow** | Emit two events in `flow-77` at different times. | May span two trace IDs yet remain queryable via workflow `correlationId`. |

### 16.1. Unit Testing MDC Lifecycle

JUnit 5 example verifying an app-managed key clears upon leaving scope:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class MdcScopeTest {
    @Test
    void shouldRemoveMessageIdAfterScope() {
        MDC.remove("messageId");
        try (MDC.MDCCloseable scope =
                MDC.putCloseable("messageId", "evt-test-101")) {
            assertEquals("evt-test-101", MDC.get("messageId"));
        }
        assertNull(MDC.get("messageId"));
    }
}
```

This verifies basic MDC scoping, not integration tracing headers across RabbitMQ threads. If outer code already set the same key, **restore the previous value** rather than unconditionally clearing it depending on scope nesting.

### 16.2. From Broker to Business Result: Awaiting Conditions

A reliable integration test awaits an observable outcome for the **exact event ID**:

```java
String eventId = UUID.randomUUID().toString();
String workflowId = UUID.randomUUID().toString();
publisher.publish(eventId, workflowId);

await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(processedEventRepository.existsByEventId(eventId))
                        .isTrue());
```

This integration snippet assumes Awaitility, AssertJ, and app repository/publisher beans; it is **not** standalone in a DB-less demo. When `@RabbitListener` runs on another thread/transaction, commit test fixtures before publishing rather than holding uncommitted `@Transactional` test data invisible to the consumer.

That assertion proves the repository recorded the event per application logic—it **does not** independently prove publisher confirm or trace export succeeded. Add separate assertions on the confirm future and spans/headers when testing those.

## 17. End-to-End Walkthrough with the Demo

### Step A — Environment Setup

1. Start a test RabbitMQ broker (Docker or Testcontainers) with a provisioned `vhost` and service account. Lab credentials must allow **declaring topology** plus publishing/consuming; production uses separate owners.
2. Add the Maven/Gradle dependencies from Section 5 and configure `application.yml`.
3. If an OpenTelemetry Collector is running on HTTP OTLP, start it and verify its receiver; without one, logs still work though **backend span delivery cannot be verified**.
4. Run `ObservabilityDemoApplication` on Java 17+ with `RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` supplied securely.

### Step B — Send an Event and Search Logs

From a terminal permitted to call the local API:

```bash
curl --fail --silent --show-error --request POST \
  http://localhost:8080/demo/orders
```

Illustrative response:

```json
{
  "eventId": "a95a75c1-7915-4f8c-8d89-a6a08a1552db",
  "correlationId": "fbe8c8e5-a701-4e1a-ae46-3c9cb6c0bf4b"
}
```

Search logs for both IDs:

- `rabbit.publish.attempt` and `rabbit.publish.send_call_returned` in HTTP/publisher.
- `rabbit.consume.received` and `rabbit.consume.handler_returning` in listener.
- `traceId`/`spanId` in logs when Micrometer Tracing and observation are active with matching sampling.

Timestamps may interleave slightly due to async execution. If using a collector/tracing backend, inspect HTTP/publish/consume spans and propagation links—never assume seeing a `traceId` in text logs proves the exporter succeeded.

### Step C — Experiment with Failure Modes

1. **Wrong routing key:** strictly in the lab, publish with an unbound key and observe returns vs. confirms independently.
2. **Consumer schema error:** send an invalid test message through bounded retry/DLQ and verify `messageId` and `correlationId`.
3. **Connection drop:** disconnect the test consumer while holding unACKed deliveries to verify redelivery and idempotency.
4. **Bridge A → B:** republish the same event to cluster B, verifying business IDs and trace propagation survive serialization.
5. **Thread pool:** offload part of handling to an executor; if trace context drops, add task context propagation and test MDC cleanup.
6. **Sampling:** lower sampling probability and verify event-ID log search still works without complete traces.

### Step D — Reporting Results Without Leaking Data

For each case, record:

| Evidence Field | Example |
| --- | --- |
| `eventId` and `correlationId` | `evt-test-101` / `flow-test-77` |
| Publisher outcome | `attemptId`, confirm ACK/NACK/unknown, returned status |
| Consumer outcome | Queue/vhost, received/redelivery, DB commit, retry/DLQ |
| Trace outcome | `traceId` present? Spans exported? Correct parent/link semantics? |
| Latency | Produce→receive→business commit, p95 across multiple samples |
| Security check | Any secrets/PII logged? Any high-cardinality metric labels? |

Never attach raw environment files, credentials, sensitive payloads, or password-bearing URLs to reports.

## 18. Production Observability Checklist

### Contracts and Instrumentation

- [ ] Publishers set stable `messageId`/logical `eventId` per event and meaningful workflow/RPC `correlationId`.
- [ ] **New** events get new messageIds; retries of the same event keep the original ID.
- [ ] AMQP `MessageProperties` carry IDs before publish; bridges/republishers do not strip them.
- [ ] Micrometer/OpenTelemetry instrumentation enabled on needed producers/consumers with no double instrumentation.
- [ ] Trace propagators aligned across services, including non-Spring clients and Shovel/Federation.
- [ ] Span semantics accurately reflect publish/consume, async tasks, and links; never manually reuse `spanId`.
- [ ] MDC scoped/cleaned properly and propagated across executors where used.
- [ ] Sampling/exporter/collector tested, while business-ID log search works even when traces are unsampled.

### Logging, Metrics, and Reliability

- [ ] Event names distinguish send call, publisher confirm, returned, receive, DB commit, ACK requested, and DLQ observed.
- [ ] Logs include cluster/vhost/queue, event type, error class, and timestamp for timeline reconstruction.
- [ ] Publisher confirms correlate by **attempt ID**, never confused with application correlation IDs.
- [ ] Unknown publish outcomes, retries, durable idempotency, and terminal DLQs handled explicitly.
- [ ] Spring Retry counts, broker redeliveries, and `x-death` interpreted from their true sources.
- [ ] Metrics cover publish/consume rates, confirm latency, DLQ, ready/unacked, resource alarms, and business freshness.
- [ ] High-cardinality IDs **excluded** from metric labels.
- [ ] Alerts link directly to log/trace queries over fixed fields.

### Security and Operations

- [ ] Zero passwords, tokens, AMQP URI credentials, private keys, or raw PII payloads logged.
- [ ] `baggage`, `tracestate`, and message headers validated across trust boundaries.
- [ ] Access controls, retention, redaction, and deletion policies enforced for logs/traces/metrics.
- [ ] CI/staging tests cover missing IDs, retries, DLQs, cross-cluster forwarding, concurrent consumers, and MDC cleanup.
- [ ] SREs have runbooks to trace a message by ID, workflow, and trace, and verify business state.

## 19. Self-Check Questions

1. Does RabbitMQ auto-generate `messageId` for every message? If not, who should set it?
2. Why should `messageId` and `correlationId` not be treated as two names for the same concept?
3. How many logical event IDs and workflow correlation IDs should a workflow with three distinct events use?
4. How does `traceId` differ from `spanId`, and why shouldn't you copy `spanId` when creating a new consumer span?
5. Where is `traceparent` carried in AMQP 0-9-1?
6. Why must publishers and consumers configure compatible tracing propagators?
7. If a trace is sampled out, how can you still locate logs for that event?
8. What does `CorrelationData.id` identify, and must it equal AMQP `correlationId`?
9. Does a broker confirm ACK prove the message reached the target queue or the consumer committed to the DB?
10. If a publisher loses a confirm and retries the same `eventId`, why does the consumer still need idempotency?
11. With Spring `@RabbitListener`, why doesn't a log at the end of the method mean the broker received the ACK?
12. Which bug does `MDC.putCloseable` prevent when listener threads are reused?
13. Why can an `@Async` task lose `traceId` even when the caller listener had a trace?
14. What events do `redelivered` and `x-death` reflect, and can they count every Spring Retry attempt?
15. When an app republishes into a retry queue, which fields are easily lost if creating a fresh message without copying properties/headers?
16. Which field must match an overdue RPC reply arriving after timeout so the wrong future is not completed?
17. Why might a long-running workflow span multiple traces while keeping one business `correlationId`?
18. Why doesn't a `traceId` in logs guarantee the trace backend stored the span?
19. Why shouldn't `messageId`/`traceId` become labels on every Prometheus metric?
20. When investigating a message missing from consumer logs, which boundaries must you check before blaming RabbitMQ for losing it?

**Completion criteria:** learners accurately assign and preserve `messageId`, `correlationId`, and logical `eventId` in Java/Spring AMQP; use MDC and Micrometer/OpenTelemetry trace context to link logs across publisher, broker, and consumer; distinguish publisher confirms, ACKs, and business outcomes; trace cleanly across retries/redeliveries/DLQ/RPC; and combine logs, traces, and metrics without creating high-cardinality labels or leaking sensitive data. Observability succeeds only when you can trace from **one event ID across every technical boundary to actual business state**—not merely when a dashboard displays spans or queue depth equals zero.
