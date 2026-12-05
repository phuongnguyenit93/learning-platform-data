# Setting messageId, Expiration, and Business Metadata

## 1. Context and lesson objectives

In a **SPRING_AMQP** application integrated with **RabbitMQ**, `RabbitTemplate` can send a `String`, a byte array, or a Java object through an exchange to a queue. However, a body like `"order-123"` does not answer operational questions: which event is being sent, which business request does it belong to, has it expired, which schema version is it, and if the broker redelivered it, was it already processed?

RabbitMQ transports the **body along with message properties and headers**. Spring AMQP lets applications set metadata right before publishing. A consistent metadata design connects the key pieces of asynchronous processing: **routing via exchanges/queues/bindings, publisher confirms, consumer acknowledgements, retries, dead-lettering, transactions/outbox, and system observability**.

This lesson belongs to the **Message Publishing** chapter and focuses on three tasks:

1. **Identifying messages** with `messageId` and distinguishing it from `correlationId`, delivery tag, and trace ID.
2. **Specifying expiration** with the `expiration` property (per-message TTL), distinguishing queue TTL from business deadlines.
3. **Attaching business metadata** using `MessageProperties`, AMQP headers, and `MessagePostProcessor` so producer and consumer share a consistent data contract.

After this lesson, you will be able to write a Spring AMQP publisher that emits messages with IDs, expirations, and metadata; use a listener to inspect them; interpret publisher confirm/return signals accurately; and test expired messages, redeliveries, or contract violations.

## 2. Structure of an AMQP Message in Spring

`org.springframework.amqp.core.Message` consists of two parts:

- **Body (`byte[]`):** the actual payload transmitted, such as a UTF-8 string, JSON, Protobuf, or another binary format.
- **`MessageProperties`:** standard metadata and an application headers map. Spring maps the appropriate properties to AMQP 0-9-1 basic properties.

```mermaid
flowchart LR
    APP["Order Service<br/>Event + metadata"] --> CONV["MessageConverter<br/>body and content type"]
    CONV --> POST["MessagePostProcessor<br/>messageId, expiration, headers"]
    POST --> PUB["RabbitTemplate<br/>basic.publish"]
    PUB --> EX["orders.events<br/>exchange"]
    EX -->|"orders.created"| Q["billing.orders<br/>queue"]
    Q --> LIST["@RabbitListener<br/>reads body and metadata"]
```

Commonly used fields:

| Property | Primary meaning | Example | Notes |
| --- | --- | --- | --- |
| `messageId` | Application-assigned identifier for a message/event | `evt-8cf2...` | Not an automatic RabbitMQ deduplication key |
| `correlationId` | Links multiple messages within a request/workflow | `checkout-492` | Multiple events can share one correlation ID |
| `type` | Identifies the message type | `orders.created` | Does not create bindings or select a Java class by itself |
| `appId` | Identifies the emitting application | `order-service` | Not proof of sender authentication |
| `timestamp` | Timestamp written into the message by the app | `2026-11-26T01:00Z` | Broker does not use this field to start counting TTL |
| `expiration` | Per-message TTL in **milliseconds as a numeric string** | `"60000"` | Applies per queue-residence semantics; not an ISO date |
| `contentType` | Body format | `text/plain`, `application/json` | Must match the actual content |
| `contentEncoding` | Body encoding, often related to charset | `UTF-8` | Does not fix a wrongly encoded body |
| `deliveryMode` | Message storage mode | `PERSISTENT` | Must also consider durability, confirms, and queue type |
| `priority` | Message priority level | `5` | Effective only when the queue supports/configures priority |
| `headers` | Extensible application metadata | `schemaVersion=2` | Use stable keys/types and bound size |

**Routing does not depend on `messageId` or `expiration` by default.** With direct/topic exchanges, the routing key passed to `RabbitTemplate.convertAndSend(exchange, routingKey, ...)` and bindings determine the receiving queue. Headers exchanges are a special case that can evaluate headers per bindings.

### How do message properties differ from business headers?

Standard properties have AMQP-specified names, types, and conventions, such as `messageId`, `correlationId`, `timestamp`, and `expiration`. Application headers like `eventType`, `schemaVersion`, or `tenantCode` are **contracts defined by the development team**; the broker does not automatically turn them into timeout, confirmation, or idempotency policies.

Example of a text-body message:

```text
exchange      = orders.events          # publish target, not in body by default
routingKey    = orders.created
body          = "order-123"
properties:
  contentType = text/plain
  contentEncoding = UTF-8
  messageId   = evt-b8d62e
  correlationId = checkout-71
  type        = orders.created
  timestamp   = 2026-11-26T01:00:00Z
  expiration  = "90000"
headers:
  schemaVersion = 2
  producer      = order-service
  businessExpiresAt = "2026-11-26T01:01:30Z"
```

This is a **conceptual illustration for learning**, not YAML you can send verbatim to RabbitMQ. On publish, `body` is bytes, while properties/headers are mapped according to the protocol by the converter and template.

## 3. `messageId`: message identifier, not automatic deduplication

### 3.1. Which ID should you use?

One business workflow can emit several messages:

```text
Order order-123
  ├─ Event evt-001: orders.created
  ├─ Event evt-002: orders.confirmed
  └─ Event evt-003: orders.shipped
```

In this model:

- `orderId = order-123` identifies the **business entity**; one order has multiple events.
- `messageId/eventId = evt-001` identifies **one logical event**, and should stay stable across publish retries for that exact event.
- `correlationId = checkout-71` ties together activities belonging to one workflow; it can be shared across multiple messages.
- `traceId` (if tracing is used) tracks distributed flows, usually following your organization's telemetry standard.

**Do not use `orderId` as `messageId` for every event of an order** when each distinct event must be processed independently. If any deduplication checks `messageId`, doing so will mistake legitimate distinct events for duplicates.

### 3.2. Does RabbitMQ automatically drop messages with duplicate messageId?

In standard queues over AMQP 0-9-1, RabbitMQ **does not guarantee automatic deduplication solely by `messageId`**. Publishing the same body and same `messageId` twice can still produce **two messages received and processed**. Message ID is metadata that helps applications identify, log, trace, and implement **idempotent consumers**.

Typical scenario:

1. Producer publishes `evt-001`.
2. Broker receives the message, but the connection drops before the publisher receives a confirm.
3. Uncertain whether the first send succeeded, the producer retries with **the same `evt-001`**.
4. The consumer may receive two deliveries carrying the same event ID.
5. The application must check the event ID in its processing-state store, using a unique constraint or appropriate transaction so side effects are not applied twice.

If the producer generates a new UUID **on every retry** of the same event, downstream systems struggle to recognize them as one logical event. Generate the event ID when creating the event/outbox record and reuse it on retries.

### 3.3. Distinguishing common IDs

| ID | Who manages it? | Scope | What is it for? |
| --- | --- | --- | --- |
| `messageId` | Typically set by publisher | One logical message/event | Application-level deduplication, event tracing |
| `correlationId` | Publisher/workflow | Multiple related messages | Pairing request with response, finding related workflow |
| `CorrelationData.id` | Spring AMQP publisher | A publish call tracked for confirms | Correlating publisher confirms with send calls |
| Delivery tag | RabbitMQ channel | **Only on the receiving channel** | `basicAck`/`basicNack` for a specific delivery |
| Trace ID / span ID | Tracing system | One trace or span | Cross-service observability |
| `orderId` / business key | Business application | One aggregate/entity | Identifying the domain object to update |

Do not use delivery tags as business event IDs, and do not treat `CorrelationData.id` as proof that a consumer processed the message. You can **intentionally assign the same value** to `messageId` and `CorrelationData.id` to simplify cross-referencing, though they remain two concepts at different layers.

## 4. Setting `messageId` with `MessagePostProcessor`

### 4.1. Why use MessagePostProcessor?

`RabbitTemplate.convertAndSend(...)` takes a Java payload, uses `MessageConverter` to build body/properties, and can then run a `MessagePostProcessor` to adjust metadata **before publishing**.

```mermaid
sequenceDiagram
    participant S as Order Service
    participant T as RabbitTemplate
    participant C as MessageConverter
    participant P as MessagePostProcessor
    participant B as RabbitMQ
    S->>T: convertAndSend(exchange, key, payload, processor)
    T->>C: toMessage(payload)
    C-->>T: Message(body, properties)
    T->>P: postProcessMessage(Message)
    P-->>T: Message with ID, TTL, headers
    T->>B: basic.publish
    Note over S,B: Returning from the call does not mean broker/consumer finished processing
```

This is a suitable hook for attaching metadata to a specific message. To apply common metadata across all publishes, you can configure an appropriate interceptor or template-level processor; however, avoid accidentally overwriting the ID or content type of an already prepared message.

### 4.2. Java example: stable event ID and metadata

Basic Spring Boot dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

A publisher using `orderId` as a text payload to focus on metadata (JSON examples are covered separately):

```java
package example.messaging;

import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import java.util.Objects;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventsPublisher {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";

    private final RabbitTemplate rabbitTemplate;

    public OrderEventsPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderCreatedEvent event) {
        Objects.requireNonNull(event, "event");

        rabbitTemplate.convertAndSend(
                EXCHANGE,
                ROUTING_KEY,
                event.orderId(),                 // String -> text/plain
                message -> {
                    MessageProperties properties =
                            message.getMessageProperties();

                    // ID created with the event and PRESERVED across retries.
                    properties.setMessageId(event.eventId());
                    properties.setCorrelationId(event.correlationId());
                    properties.setType("orders.created");
                    properties.setAppId("order-service");
                    properties.setTimestamp(Date.from(event.occurredAt()));

                    // Technical expiration: relative TTL at publish time.
                    long ttlMs = Duration.between(
                            Instant.now(), event.expiresAt()).toMillis();
                    if (ttlMs <= 0L) {
                        throw new IllegalArgumentException(
                                "Event already expired: " + event.eventId());
                    }
                    properties.setExpiration(Long.toString(ttlMs));

                    // Business metadata: pass ABSOLUTE deadline.
                    properties.setHeader("eventType", "orders.created");
                    properties.setHeader("schemaVersion", 1);
                    properties.setHeader("businessExpiresAt",
                            event.expiresAt().toString());

                    properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }

    public record OrderCreatedEvent(
            String eventId,
            String orderId,
            String correlationId,
            Instant occurredAt,
            Instant expiresAt) {}
}
```

Key points to understand:

- `eventId` must be generated **once** when the business event originates. A publish retry uses the same object/same event ID.
- The payload is a `String`, so the default `SimpleMessageConverter` creates a text body; the processor does not pretend the body is JSON.
- `timestamp` reflects when **the event occurred**, not RabbitMQ's TTL clock.
- `expiration` must be a **numeric millisecond string**, e.g., `"90000"`. Do not put `Instant.toString()` or `"90s"` into this property.
- Header `businessExpiresAt` is an absolute deadline so **the consumer can check validity itself**; it does not make the broker apply a different TTL.
- `MessageDeliveryMode.PERSISTENT` is suitable for important messages alongside durable queues and proper broker design, but **by itself** it does not guarantee zero message loss.
- The processor can throw an exception if the event has already expired before publishing; checking the business deadline at the publisher avoids sending pointless work, though **the consumer must still re-check**.

This example uses a simple text event for clarity; in production, when a payload needs multiple fields, agree on JSON/Avro/Protobuf and a converter that actually supports that format.

### 4.3. Setting MessageProperties with `send()`

When the application already has `byte[]` in the desired format, you can build a `Message` manually:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
props.setContentEncoding("UTF-8");
props.setMessageId("evt-001");
props.setExpiration("45000");
props.setHeader("schemaVersion", 1);

Message message = new Message(
        "order-123".getBytes(StandardCharsets.UTF_8), props);

rabbitTemplate.send("orders.events", "orders.created", message);
```

With `send(Message)`, you are responsible for keeping body/`contentType`/`contentEncoding` aligned. `convertAndSend(Object, processor)` is usually more convenient when you already have an appropriate converter and only need to attach metadata.

## 5. Message expiration: how does TTL work in RabbitMQ?

### 5.1. `expiration` is a message's relative time-to-live

`MessageProperties.setExpiration("60000")` attaches a per-message TTL of **60,000 milliseconds**. When a message stays in a queue past its effective expiration, RabbitMQ can treat it as expired and remove it from the queue, or **dead-letter** it if the queue has a DLX configured and routable.

Semantic notes:

- TTL is **not an absolute timestamp** and is not measured from `MessageProperties.timestamp`.
- Per-message expiration is applied by the broker in the context of a queue after routing; it is not a promise to "immediately delete from everywhere at exactly 60 seconds."
- A message already delivered to a consumer before TTL expires is not automatically revoked mid-processing; **business deadlines must be checked in the handler**.
- Expired messages are normally no longer delivered to consumers as valid messages, though queue eviction and dead-lettering timing can depend on implementation details, especially message ordering and queue type.
- TTL does not replace publisher confirms, processing acknowledgements, or retry mechanisms.

```mermaid
flowchart TD
    P["Publish with expiration = 60000"] --> Q["Message enters queue"]
    Q --> D{"Delivered before TTL expires?"}
    D -->|Yes| C["Consumer processes<br/>must check business deadline"]
    D -->|No, expired| X["Broker handles expiration"]
    X --> DLX{"Queue has valid DLX?"}
    DLX -->|Yes| DLQ["Attempt dead-letter via DLX/binding"]
    DLX -->|No| LOST["Message dropped from queue"]
```

### 5.2. Distinguishing three time concepts

| Concept | Representation | Who uses it? | Meaning |
| --- | --- | --- | --- |
| **Occurrence time (`occurredAt`)** | `Instant` in event, or AMQP `timestamp` | Application/logs/analytics | When the message/event was created |
| **Technical TTL** | `expiration = "60000"`, or queue `message-ttl` | RabbitMQ broker | Maximum duration the message may wait in the queue |
| **Business deadline (`businessExpiresAt`)** | ISO-8601 in body/header (or schema field) | Producer and consumer | Time after which the operation is no longer valid |

Example: a coupon is valid only until 12:00 UTC. The producer sends a message at 11:59:30 UTC, intending a 30-second TTL. If the connection drops and a retry happens at 12:01 UTC while the producer still sets `expiration="30000"`, the message may still sit in the queue despite being **past its business expiration**. Therefore, in the Section 4 example, TTL is computed from **`expiresAt - Instant.now()` at publish time**, and the consumer still checks the absolute deadline.

A consistent design:

1. Persist `eventId` and `businessExpiresAt` in the event/outbox record.
2. When sending or retrying, recompute the remaining TTL from the fixed deadline.
3. If the deadline has already passed, do not publish it as an active task; handle it under expiration rules.
4. On consumption, check the deadline using a reliable clock and business policy, even if the message was delivered before TTL expired.

### 5.3. Queue-wide TTL vs per-message TTL

RabbitMQ supports configuring message TTL at two levels:

- **Per-message TTL:** `MessageProperties.expiration` on individual publishes.
- **Per-queue message TTL:** `message-ttl` policy or `x-message-ttl` queue argument applying to messages in a queue.

When both exist, **the effective lifetime is the lower (stricter) bound**. For example, a 30-second queue policy and a 90-second message expiration mean the message has at most 30 seconds of effective wait time in that queue.

Example RabbitMQ policy on vhost `/`:

```bash
rabbitmqctl set_policy -p / --apply-to queues BILLING_TTL "^billing[.]orders$" '{"message-ttl":30000}'
```

Alternative example using Spring AMQP queue x-arguments:

```java
Queue billingQueue = QueueBuilder.durable("billing.orders")
        .ttl(30_000)
        .build();
```

**These two examples show two ways to configure the same limit policy**; do not set conflicting values without understanding precedence. RabbitMQ policies are usually easier to adjust at runtime, whereas queue x-arguments are fixed at declaration time and can cause `PRECONDITION_FAILED` if the queue already exists with different attributes.

### 5.4. Message TTL differs from queue TTL

Do not confuse `message-ttl`/`x-message-ttl` with queue `expires`/`x-expires`. **Message TTL** limits how long messages wait; **queue expiration** governs the lifecycle of **the queue itself** when unused per RabbitMQ criteria. Deleting a queue can also drop all messages inside it. Choose the right setting for your problem.

### 5.5. TTL is not a precision scheduler

Systems sometimes use a queue with TTL dead-lettering to a target exchange to implement **delayed delivery**. That technique can help with simple retries, but it is not a precise scheduler:

- An expired message may have to wait until it reaches the appropriate position in the queue before being dead-lettered; a later message with a shorter TTL can be blocked behind an earlier message with a longer TTL.
- Throughput, clustering, and queue type influence when the broker acts.
- When dead-lettering, routing, bindings, retry counts, and loops must all be controlled.
- Never use per-message TTL to promise exact wall-clock execution; for strict scheduling, pick a dedicated scheduler/delayed-messaging mechanism and test it on your target broker.

A message arriving in a queue before its deadline but held for a long time by a consumer can still execute **after the deadline**. That is why technical TTL and business deadline checks must work together.

## 6. Business metadata: choosing fields and encoding

Metadata helps consumers decide how to process, log/trace, and evolve data contracts without always decoding the full body.

### 6.1. Fields to consider

| Header / field | Example | Meaning |
| --- | --- | --- |
| `eventType` | `orders.created` | Indicates the event type in the contract |
| `schemaVersion` | `2` | Payload schema version, supporting migrations |
| `sourceService` | `order-service` | Originating service for observability |
| `businessExpiresAt` | `2026-11-26T01:30:00Z` | Absolute business deadline |
| `tenantCode` | `tenant-a` | Logical multi-tenant separation if required by architecture |
| `operationId` | `checkout-71` | Links multiple events of one business operation |
| `attempt` | `1` | Application-level publish/redrive attempt count, if tracked reliably |
| `traceparent` | W3C trace context | Links distributed tracing if supported by org tooling |

**Not everything belongs in headers**. Core business payloads belong in a body with an explicit schema. Headers should stay small, stable, and useful for routing/classification/observability. Keep secrets, tokens, account numbers, or sensitive personal data out of headers, as they often show up in logs, UIs, or DLQs.

### 6.2. Header data types

AMQP field tables support protocol-mapped types such as strings, numbers, booleans, byte arrays, timestamps, and nested arrays/tables depending on client support. When interoperating across languages, stick to **simple, consistent types**:

```java
props.setHeader("eventType", "orders.created");         // String
props.setHeader("schemaVersion", 2);                    // Integer
props.setHeader("isReplay", false);                     // Boolean
props.setHeader("businessExpiresAt",
                "2026-11-26T01:30:00Z");                 // ISO-8601 String
```

Do not put arbitrary Java objects into headers expecting Python/Go apps to read them. Large headers also increase network/memory overhead and can hit broker/client limits. Important data should be governed by a schema rather than Java runtime details.

### 6.3. Business headers vs broker-managed headers

RabbitMQ can append dead-letter info such as `x-death` and other delivery metadata. **Do not store business data in system header names** or forge them. For retries/redrives, use dedicated application headers and verify how the broker/consumer preserves or modifies headers across redeliveries.

**Precedence rules** must also be clear: if `eventType` in a header contradicts the `type` property or a `type` field in the body, the consumer must enforce a consistent rule (such as reject/quarantine). A message "having all headers" can still be invalid at the business level.

## 7. End-to-end Spring Boot example: topology, publish, consume

### 7.1. Connection and publish observability config

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

Here, `publisher-confirm-type: correlated` lets you track publishes via correlation data and confirm callbacks; `publisher-returns` combined with `template.mandatory` detects unroutable publishes per RabbitMQ rules. They **do not extend TTL** or make the broker deduplicate by `messageId`.

The `guest` account is usually restricted to localhost connections by RabbitMQ defaults; real deployments need dedicated users, vhosts, and permissions. Verify property names against your Spring Boot release.

### 7.2. Declaring exchange, queue, binding, and DLX

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "billing.orders";

    public static final String DLX = "orders.dead";
    public static final String DEAD_KEY = "orders.expired";
    public static final String DLQ = "billing.expired.q";

    @Bean
    public Declarables orderResources() {
        DirectExchange primary =
                new DirectExchange(EXCHANGE, true, false);
        DirectExchange deadExchange =
                new DirectExchange(DLX, true, false);

        Queue workQueue = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue deadQueue = QueueBuilder.durable(DLQ).build();

        Binding workBinding = BindingBuilder.bind(workQueue)
                .to(primary).with(ROUTING_KEY);
        Binding deadBinding = BindingBuilder.bind(deadQueue)
                .to(deadExchange).with(DEAD_KEY);

        return new Declarables(
                primary, deadExchange,
                workQueue, deadQueue,
                workBinding, deadBinding);
    }
}
```

With a properly configured `RabbitAdmin` and declaration permissions, Spring can create these resources on the broker. A DLX **attempts to route** expired messages from the source queue to `billing.expired.q`; it does **not** guarantee dead-lettering succeeds across every failure or configuration. If a queue with the same name already exists with different arguments, declaration may fail with `PRECONDITION_FAILED`; manage migrations intentionally.

### 7.3. Sending an event and attaching CorrelationData

The Section 4 example showed attaching metadata to `MessageProperties`. To track confirms per event ID, pass a producer-created `CorrelationData`:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;

// eventId was persisted when the event originated; reuse on retries.
CorrelationData confirmId = new CorrelationData(event.eventId());

rabbitTemplate.convertAndSend(
        OrderMessagingTopology.EXCHANGE,
        OrderMessagingTopology.ROUTING_KEY,
        event.orderId(),
        message -> {
            message.getMessageProperties().setMessageId(event.eventId());
            message.getMessageProperties()
                    .setCorrelationId(event.correlationId());
            message.getMessageProperties().setType("orders.created");
            message.getMessageProperties().setHeader("schemaVersion", 1);
            return message;
        },
        confirmId);
```

This snippet is a **dedicated send variation** illustrating the overloaded API; when the app also needs TTL and other metadata, combine the processor from Section 4 into the same call. `CorrelationData.id` is used by Spring to correlate confirms; `messageId` is an AMQP property delivered to the consumer. You may assign the same `event.eventId()` value to both, but do not conflate the scopes of the two APIs.

### 7.4. Observing publisher confirms/returns

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublishTelemetry {
    public PublishTelemetry(RabbitTemplate template) {
        template.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation != null ? correlation.getId() : "unknown";
            if (ack) {
                System.out.println("Confirmed publish: " + id);
            } else {
                System.err.println(
                        "Publish NACK: " + id + ", cause=" + cause);
            }
        });

        template.setReturnsCallback(returned -> {
            System.err.println(
                    "Unroutable: key=" + returned.getRoutingKey()
                    + ", reply=" + returned.getReplyText());
        });
    }
}
```

This illustrative code assumes a single component registers callbacks on the template. In production, use a logger/metrics with correlation IDs, prevent multiple components from overwriting each other's callbacks, and persist outcomes into durable outbox state if needed.

**Signals have distinct meanings:**

- **Publisher confirm ACK:** the broker handled the publish per confirm semantics; the message might still be in the queue, already fetched by a consumer, or already expired. It does not prove business processing succeeded.
- **Publisher return:** a `mandatory` message could not be routed to any queue; not used to detect messages expiring after entering a queue.
- **Consumer ACK:** the delivery was confirmed by the consumer within the receiving channel. It does not automatically report processing results back to the publisher.
- **Expired/dead-lettered:** a queue-lifecycle event; it does not retroactively reverse a previously sent publisher confirm.

### 7.5. Reading metadata in @RabbitListener

Example listener receiving the raw `Message` to inspect exact properties/headers:

```java
package example.messaging;

import java.nio.charset.StandardCharsets;
import java.time.Instant;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingEventsListener {
    @RabbitListener(queues = OrderMessagingTopology.QUEUE)
    public void onCreated(Message message) {
        MessageProperties props = message.getMessageProperties();

        String eventId = props.getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing messageId");
        }

        Object header = props.getHeaders().get("businessExpiresAt");
        if (!(header instanceof String deadlineText)) {
            throw new IllegalArgumentException("Invalid business deadline");
        }

        Instant deadline = Instant.parse(deadlineText);
        if (!Instant.now().isBefore(deadline)) {
            // Per business policy: record as expired, skip processing,
            // or route to a dedicated monitoring flow.
            return;
        }

        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Real code needs transaction/idempotency by eventId:
        // 1. Record processed eventId using a unique constraint.
        // 2. Update order/billing only if this is the first time.
        System.out.println("Handle " + eventId + " for " + orderId);
    }
}
```

This listener uses Spring's `AUTO` acknowledge mode per `application.yml`: **returning normally** counts as successful processing and the container will ack. Hence, an expired `businessExpiresAt` requires an **explicit business rule**: accept skipping and ack, save an audit record, or move to another flow. If you want to dead-letter a message due to an expired business deadline, simply `return`ing won't do it; choose an appropriate reject/nack/recoverer mechanism.

The example does not fully implement transactional deduplication; the comments describe the mandatory step for systems with critical side effects. In practice, keep recording the event ID and applying business updates in the **same appropriate DB transaction**; separating them creates a crash window.

### 7.6. Lesson from an event received before expiration but processed after expiration

Suppose a message has `expiration="60000"` and the listener receives it at second 10, but a payment API call takes 2 minutes. The broker does not cancel an already-delivered task when TTL expires at second 60. The consumer must check the deadline **before committing** business side effects, or enforce timeouts in the processing layer. Therefore, `businessExpiresAt` must not live only as a broker TTL—it must also be checked inside the business handler.

## 8. Expiration and dead-lettering: understanding the exact path

```mermaid
flowchart TD
    PUB["Publisher sends message"] --> ROUTE{"Can exchange route?"}
    ROUTE -->|No| RET["Publisher return / alternate exchange<br/>per topology"]
    ROUTE -->|Yes| Q["Queue holds message"]
    Q --> DEC{"Delivered before TTL expires?"}
    DEC -->|Yes| C["Listener processes and ACKs/NACKs"]
    DEC -->|No| EX["Expired in queue"]
    EX --> DLX{"Has dead-letter exchange?"}
    DLX -->|Yes, routable| DEAD["DLQ for investigation"]
    DLX -->|No| DROP["Message dropped"]
```

### TTL is not retry

A queue with TTL and a DLX can be one building block of **delayed retry**, but you still need:

- Rules separating transient errors from unrecoverable errors.
- Maximum attempt counts, backoff, and processing time limits.
- A mechanism to vary or preserve `eventId` so deduplication and retry history remain clear.
- Prevention of **dead-letter cycles** between the main queue and retry queue.
- Tracking `x-death`/broker metadata and event IDs when reading from the DLQ.

When dead-lettering, RabbitMQ may modify certain message properties/headers (for instance, handling `expiration` to prevent repeating TTL loops at the destination). **Do not assume per-message expiration and all broker metadata remain completely unchanged after each dead-letter hop.** Store business deadlines explicitly in application payload/headers and verify them independently.

### TTL is not an HTTP request timeout

An API request with a 5-second timeout and a message with a 90-second TTL are two separate limits. Once the HTTP client has timed out, a consumer can still process an event arriving later. To decide whether to cancel work, business logic needs a durable policy backed by `operationId`, request state, and `businessExpiresAt`; RabbitMQ does not automatically know the HTTP request is no longer relevant.

## 9. When to use properties, headers, or body?

| Data to transmit | Where to put it | Reason |
| --- | --- | --- |
| Logical message/event ID | `messageId` and optionally a field in the event envelope | Clear tracing/dedup; self-contained payload when archived or forwarded |
| Request/workflow ID | `correlationId` (and optionally trace headers) | Links publishes and consumes |
| Content format | `contentType`, `contentEncoding` | Lets converters decode the body properly |
| Wait TTL in RabbitMQ | `expiration` or queue TTL policy | Broker enforces queue lifecycle |
| Absolute business deadline | Body field or `businessExpiresAt` header | Consumer checks at every stage |
| Schema version | Header or `schemaVersion` field | Producer/consumer share version understanding; designate one authoritative source |
| Sensitive customer data | Protected/encrypted body with strict permissions | Avoid exposure in headers/logs |
| Exchange/routing key | Publish arguments and bindings | Message metadata does not replace bindings unless using a matching routing mechanism |
| Delivery tag | Assigned by broker on consume | Never set by publisher; only used to ack on the right channel |
| Publish confirmation | `CorrelationData`/publisher confirm | Cannot be replaced by a self-written `published=true` header |

**A metadata field can be intentionally duplicated in multiple places** (such as event ID in both header and body) for multi-client compatibility. If you do so, designate one primary source of truth and validate they do not conflict; never assume two copies stay synced on their own.

### Why not use `timestamp` for the broker to compute deadlines?

`MessageProperties.timestamp` is purely a time metadata property, typically used for observability or aiding business logic. RabbitMQ does not subtract `timestamp` from `expiration` as an "absolute deadline." `expiration` expresses relative TTL; the application computes remaining time itself when an absolute deadline is needed.

## 10. Common errors and diagnostics

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Messages with duplicate `messageId` still processed twice | RabbitMQ does not auto-deduplicate by ID | Unique constraint/idempotent handler, outbox, and stable event ID |
| Publish retries keep generating new message IDs | ID generated inside every call without persisting event identity | Generate ID from event/outbox record and reuse it |
| Publisher confirm ACK yet consumer receives nothing | Message may be unroutable, already expired, queued, or listener failing | Check returns, bindings, queue depth, TTL, and consumer errors |
| `expiration="2026-..."` or `"30s"` causes an error | TTL requires a numeric millisecond string | Set `"30000"`; put ISO deadlines in a header/body |
| Expired message still visible in dashboard | Broker may evict/dead-letter based on queue position and type, not always instantaneously | Distinguish ready/unacked, check effective TTL, message position, and queue type |
| Message delivered before expiration but processed after deadline | TTL does not abort in-flight processing | Check business deadline in consumer and before commit |
| DLQ has no expired messages | Mismatched DLX/binding, different policy, or message not yet eligible for eviction | Check effective TTL, DLX route, logs, and broker version |
| `schemaVersion` header missing or wrong type | Producer/consumer contract mismatch | Validate on receive and reject/quarantine appropriately |
| `contentType` says JSON but body is Java serialization/text | Processor overwrote converter metadata wrongly | Set content type matching actual body; use the right JSON converter |
| Metadata leaks across messages | Reusing mutable `MessageProperties` or sharing messages unsafely | Build/process metadata per publish; never share mutable instances across threads |
| Handler returns when deadline passed yet DLQ was desired | AUTO ack triggers upon normal method return | Add explicit reject/recoverer/dead-letter branch instead of plain return |
| Changed TTL but see no effect | Queue x-arguments/policy precedence, wrong vhost/pattern, or per-message not set | Check effective policy/arguments and received metadata |

### Minimum checks when a message appears to "vanish"

1. Check **exchange**, **routing key**, bindings, alternate exchange, or publisher returns: did the message route to any queue?
2. Check publisher **confirm ACK/NACK/timeout**; distinguish broker-level success from business-level success.
3. Check `messages_ready`, `messages_unacknowledged`, consumer count, retry/DLQ, and effective queue TTL.
4. Check message `expiration` and `businessExpiresAt` header; do not confuse broker expiration with business expiration.
5. Cross-reference `messageId` across publisher, consumer, outbox, and DLQ logs; distinguish redelivery of the same ID from a new business message.
6. Verify whether the event committed its side effect using durable data; a "received" log does not prove a successful commit.

## 11. Ensuring reliability and privacy when using metadata

### 11.1. `messageId` combined with outbox and idempotency

A suitable architecture when Order Service must update its DB and reliably emit an event:

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction<br/>Order + Outbox(eventId)"]
    TX --> PUB["Outbox publisher<br/>RabbitTemplate + confirms"]
    PUB --> BROKER["RabbitMQ<br/>Exchange -> Queue"]
    BROKER --> CON["Billing consumer<br/>idempotency by eventId"]
    CON --> DB["Billing DB<br/>unique eventId + side effect"]
```

The producer stores the event/outbox record in the same transaction that updates the order. A worker fetches unsent events, publishes with `messageId=eventId`, and uses publisher confirms to mark status. If the publisher crashes right after the broker receives the message but before the outbox row is marked, it may publish again; the consumer prevents duplicate processing via a unique key tied to the event ID.

This is an **at-least-once with idempotent processing** pattern, not a promise of end-to-end exactly-once without complete data constraints and error handling.

### 11.2. Metadata is not security proof

`appId`, `type`, `sourceService`, or `tenantCode` set by the publisher **do not authenticate producer identity**. Use TLS, RabbitMQ credentials/vhosts and permissions, control who can publish/consume, and authenticate/authorize at the application layer when required.

Do not log full headers/bodies if they contain sensitive data, especially in fallback queues, DLQs, and observability dashboards. Investigate first using event ID, event type, and deadline; access payloads only with proper authorization.

### 11.3. Headers require a versioned contract

When evolving a schema from `schemaVersion=1` to `2`:

- The producer explicitly specifies event type, version, and body format.
- Consumers support active versions during rollout per the compatibility plan.
- When encountering an unsupported version, reject/quarantine or route to another handler; retrying an incompatible payload indefinitely rarely helps.
- Business deadlines should use a standard format such as `Instant.toString()` (UTC ISO-8601) with clear timezone and clock discipline.

## 12. Testing and hands-on labs

### 12.1. Testing metadata in unit tests without a broker

You can build a `Message` with `SimpleMessageConverter` and invoke the processor directly; the goal is to verify properties **before publishing**:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.support.converter.SimpleMessageConverter;

class MetadataTest {
    @Test
    void messageIdAndExpirationAreSet() {
        Message original = new SimpleMessageConverter()
                .toMessage("order-123", new MessageProperties());

        MessagePostProcessor processor = message -> {
            message.getMessageProperties().setMessageId("evt-001");
            message.getMessageProperties().setExpiration("60000");
            message.getMessageProperties().setHeader("schemaVersion", 2);
            return message;
        };

        Message result = processor.postProcessMessage(original);
        MessageProperties props = result.getMessageProperties();

        assertEquals("evt-001", props.getMessageId());
        assertEquals("60000", props.getExpiration());
        assertEquals(2, props.getHeaders().get("schemaVersion"));
    }
}
```

This test proves **metadata is attached to `Message`**, not that the broker enforces TTL, DLX, or publisher confirms. Verifying those behaviors requires integration tests against a real RabbitMQ broker.

### 12.2. Lab 1: tracing messageId and correlationId

1. Create event `evt-001` for order `order-123` with correlation ID `checkout-71` and a future business deadline.
2. Send it via `RabbitTemplate.convertAndSend` using the processor from Section 4.
3. Receive it in `@RabbitListener(Message message)` and log `messageId` and `correlationId`.
4. Resend **the same event ID** as a retry. Confirm the broker can deliver twice; then add a unique constraint/idempotency in the consumer and observe the side effect commits only once.
5. Send another event `evt-002` with the same `orderId` but a different business event type; verify deduplication keys off the true event identity.

### 12.3. Lab 2: verifying TTL and DLX

On a test broker, use queue `billing.orders` with the DLX from Section 7:

1. Pause the consumer so messages stay in the queue.
2. Send a message with `expiration="3000"` and a future `businessExpiresAt`.
3. Observe the message in the source queue, then check `billing.expired.q` after the broker handles expiration/dead-lettering. Transition timing may not be millisecond-exact.
4. Send a message without `expiration`; observe the effect of queue-level `message-ttl` if configured.
5. Send a message with `expiration="30000"` to a queue with a 5-second TTL policy; verify the **stricter** limit applies.
6. Inspect metadata after dead-lettering: do not assume the `expiration` property stays unchanged; check broker-provided death metadata if needed.

**Only run labs in local/test environments where you have permission to modify topology.** Changing TTL on a production queue can affect live messages.

### 12.4. Lab 3: business deadline vs TTL

1. Send a message with a 90-second technical TTL and only 10 seconds remaining on the business deadline.
2. Let the consumer receive the message after 2 seconds, but simulate 15 seconds of processing time.
3. Check the deadline before committing data: the business operation must obey the organization's expiration rule even though the broker delivered a valid message at receive time.
4. Resubmit the event after the deadline; the producer recomputes `Duration.between(now, expiresAt)` and decides not to publish it as valid work.
5. Observe that broker TTL cannot replace business-deadline checks inside the consumer.

### 12.5. Verification scenario table

| Scenario | What does the publisher do? | What can broker/consumer do? | What to verify |
| --- | --- | --- | --- |
| New message ID | Sets `evt-001` | Routes and processes message | ID appears in logs and payload contract |
| Retry same event | Resends `evt-001` | May deliver duplicate | Idempotency blocks duplicate side effects |
| No matching queue | Publishes with mandatory | Returns or routes to AE per topology | Do not confuse routing errors with TTL |
| TTL expires while ready | `expiration="3000"` | Broker drops/dead-letters when conditions match | DLX/binding, metrics, expiration delay |
| Consumer receives before deadline, commits after | Header `businessExpiresAt` | Consumer decides | Check deadline at business boundary |
| Confirm ACK then message expires | Tracks confirms | Message may expire afterward | Confirm does not guarantee consumer processing |
| Wrong `schemaVersion` header | Sends unsupported version | Conversion/validation fails | Reject/quarantine; no infinite retry |

## 13. Pre-production design checklist

- [ ] `messageId` identifies **one logical event**, generated once and kept stable across retries.
- [ ] `correlationId` has clear workflow semantics; kept distinct from delivery tags and confirm correlation data.
- [ ] Producer sets `contentType` and `contentEncoding` matching the body.
- [ ] `expiration` uses **milliseconds as a string**, never an absolute timestamp.
- [ ] Unified policy for queue-level TTL and per-message TTL; clear understanding of which bound applies.
- [ ] Business deadline is stored in absolute form and verified by the consumer before critical side effects.
- [ ] Business metadata has explicit names, types, `schemaVersion`, validation rules, and size limits.
- [ ] Do not store arbitrary metadata in broker-managed headers.
- [ ] Publisher confirms and returns/alternate exchanges enabled where appropriate; never confuse confirm ACK with completed processing.
- [ ] Consumer is idempotent by `eventId` and has retry/dead-letter handling for transient errors and invalid data.
- [ ] DLX/DLQ properly declared; retention, observability, and safe redrive policies in place.
- [ ] Tested TTL, broker restarts, duplicate events, and schema transitions on a test broker.

## 14. Self-assessment questions

1. Why can `messageId=orderId` break deduplication when a single order emits multiple distinct events?
2. Is it true that RabbitMQ automatically discards duplicate messages if they share the same `messageId`? If not, how should the consumer be designed?
3. How do `messageId`, `correlationId`, `CorrelationData.id`, and delivery tag differ in scope and role?
4. What duration does `MessageProperties.setExpiration("60000")` represent? Does `setTimestamp(...)` make the broker start counting TTL from that date?
5. If a queue TTL policy = 15 seconds and a message has `expiration` = 90 seconds, which limit takes effect?
6. A message is delivered to a consumer at second 5 and processing runs until second 80, while TTL is 60 seconds. Does RabbitMQ abort the running task automatically? Where should you check the business deadline?
7. Why does a publisher confirm ACK not mean the message reached the consumer, and why is a publisher return not a signal that a message just expired?
8. An event is dead-lettered due to TTL expiration and then republished: should you assume the old `expiration` is always preserved?
9. If the converter produces `text/plain` but a processor changes it to `application/json` while the body remains a plain text ID, what error might a JSON consumer hit?
10. How do you combine a fixed `messageId`, transactional outbox, and consumer unique constraint to prevent processing the same event twice after a publisher disconnect?

**Key takeaway:** `messageId` identifies a **logical event** but does not deduplicate on its own; `expiration` is a **relative technical TTL in RabbitMQ**, not an absolute business deadline; metadata in `MessageProperties` and headers aligns producer and consumer contracts. Use `MessagePostProcessor` to attach accurate IDs, TTLs, and metadata before publishing, then pair them with publisher confirms, ACK/NACK, idempotency, retries, dead-lettering, and operational observability so asynchronous behavior remains explainable and controllable.
