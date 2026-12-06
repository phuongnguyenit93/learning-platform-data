# MessagePostProcessor and Managing Properties and Headers

> **Chapter:** Messaging with Spring AMQP  
> **Scope:** RabbitMQ with Java/Spring Boot, modifying message metadata before publishing via `MessagePostProcessor`, reading properties and headers on the consumer, selecting AMQP properties, and testing metadata propagation.

## 1. Problem: A Message Needs More Than Just a Payload

Suppose an order application sends an `orders.created` event to RabbitMQ. The payload represents the business data:

```json
{
  "eventId": "evt-1024",
  "orderId": "ORD-1024",
  "totalAmount": 125000
}
```

Beyond the payload, the system also needs to know who emitted the event, which tenant it belongs to, which schema version is used, what persistence mode to apply, and which request correlates to this message.

Example accompanying metadata:

| Data | Appropriate Placement | Purpose |
| --- | --- | --- |
| `eventId` | Payload and/or AMQP `messageId` | Identify the event, prevent duplicate processing |
| `tenantId` | Controlled custom header | Propagate data partitioning context |
| `schemaVersion` | Payload or custom header | Select schema decoding logic |
| `contentType` | Standard message property | Indicate whether the body carries JSON, text, or binary |
| `deliveryMode` | Standard message property | Request persistent mode where appropriate |
| `correlationId` | Standard message property | Link the message to a processing flow or request |
| `retryAttempt` | Application-managed custom header | Track re-publish count per business policy |

Spring AMQP provides **`MessagePostProcessor`**, an extension point for modifying a `Message` object (containing body bytes and `MessageProperties`) after the message conversion stage and before publishing in the corresponding call paths.

In this lesson, clearly distinguish:

- **Body/payload**: business data converted into bytes.
- **Standard properties**: AMQP-level properties such as content type, delivery mode, message ID, correlation ID, and expiration.
- **Custom headers**: key-value map attached by the application or framework to exchange metadata.
- **Broker-supplied delivery info**: received exchange, received routing key, redelivery flag, and delivery tag. These are not values a producer can spoof by setting headers with matching names.

### Learning Objectives

After this lesson, learners can declare a `MessagePostProcessor`, use it in `RabbitTemplate.convertAndSend`, read metadata inside `@RabbitListener`, distinguish properties from headers, understand special cases like TTL/priority/delivery mode, and verify metadata across the producer → RabbitMQ → consumer path.

## 2. How Is a Spring AMQP Message Structured?

`org.springframework.amqp.core.Message` consists of two main parts:

```java
byte[] body = message.getBody();
MessageProperties properties = message.getMessageProperties();
```

`MessageProperties` holds standard fields, custom headers, and certain receive-side metadata. When sending through RabbitMQ, Spring AMQP maps the relevant fields to AMQP 0-9-1 content headers / BasicProperties.

```mermaid
flowchart LR
    A[Java object / DTO] --> C[MessageConverter]
    C --> M[Spring AMQP Message]
    M --> B[Body bytes]
    M --> P[MessageProperties]
    P --> S[Standard AMQP properties]
    P --> H[Custom headers]
    M --> PP[MessagePostProcessor]
    PP --> R[RabbitTemplate publish]
    R --> X[RabbitMQ exchange]
    X --> Q[(Queue)]
    Q --> L[Consumer / @RabbitListener]
```

With `RabbitTemplate.convertAndSend(...)`, the typical sequence is:

1. Accept a Java object (or `String`, `byte[]`).
2. Use `MessageConverter` to produce a `Message` with body bytes and corresponding content type/type metadata.
3. Run the `MessagePostProcessor` passed to the send call (if provided), allowing modification of properties and headers before the message is sent.
4. Publish to the specified exchange/routing key.
5. The broker routes and delivers the message to the queue/consumer.

**MessagePostProcessor does not replace MessageConverter.** The converter determines how data is encoded or decoded; the processor is primarily suited for adding or adjusting message metadata. A processor can alter the body, but if it modifies bytes, it must ensure `contentType`, `contentEncoding`, and body formatting remain valid.

### How Do Standard Properties Differ from Custom Headers?

| Example | Spring AMQP API | Meaning |
| --- | --- | --- |
| Content type | `setContentType(...)` | Payload format |
| Encoding | `setContentEncoding(...)` | Character encoding or content representation when applicable |
| Persistence | `setDeliveryMode(...)` | Non-persistent/persistent delivery mode |
| Message ID | `setMessageId(...)` | Publisher-assigned message identifier |
| Correlation ID | `setCorrelationId(...)` | Links processing flows or request/reply pairs |
| Expiration | `setExpiration(...)` | Per-message TTL in milliseconds as a numeric string |
| Priority | `setPriority(...)` | Priority level when supported by the queue |
| Custom event type | `setHeader("eventType", ...)` | Application-defined metadata |
| Custom tenant | `setHeader("tenantId", ...)` | Business partitioning metadata |

Headers and properties both travel with the message, yet belong to different AMQP fields. Do not set custom headers named `deliveryMode` or `contentType` instead of calling the standard setters and expect RabbitMQ to interpret them automatically.

## 3. How Does MessagePostProcessor Work?

Core interface:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;

MessagePostProcessor addMetadata = (Message message) -> {
    MessageProperties props = message.getMessageProperties();
    props.setHeader("sourceService", "orders-service");
    return message;
};
```

When using the snippet above in an actual Java file, add `import org.springframework.amqp.core.MessageProperties;`. Its main job is to take a `Message`, process it, and **return the `Message`**. In the example, the body is untouched and only a new header is added.

Key characteristics:

- The processor runs on the `Message` prepared by Spring AMQP for sending; when using `convertAndSend`, conversion has normally occurred beforehand.
- The processor is invoked **for each send call that uses it**. Do not store per-event state in a shared field if the bean is invoked concurrently.
- You can reuse a shared processor bean or create an inline lambda per call to pass dynamic metadata.
- A processor is called again if the application re-publishes; it **does not persist messages, does not retry automatically**, and does not replace publisher confirms.
- There is no need to drop down to RabbitMQ Java Client's `Channel.basicPublish` if your goal is simply modifying properties/headers at the Spring AMQP layer.

### Simplest Approach: Inline Lambda in `convertAndSend`

```java
rabbitTemplate.convertAndSend(
        "app.orders.events",
        "orders.created",
        jsonBody,
        message -> {
            MessageProperties props = message.getMessageProperties();
            props.setMessageId("evt-1024");
            props.setHeader("eventType", "orders.created");
            props.setHeader("schemaVersion", 1);
            return message;
        });
```

This is the `convertAndSend(exchange, routingKey, object, messagePostProcessor)` overload. It attaches metadata only for **that specific publish**, not for all sends executed by `RabbitTemplate`.

## 4. Spring Boot Application Example: Sending a Message with Full Metadata

Assume the application already has `spring-boot-starter-amqp`, a valid RabbitMQ connection, and declared:

- Topic exchange `app.orders.events`.
- Queue `app.orders.created.q`.
- Binding from the exchange to the queue with key `orders.created`.

These can be declared via Spring `Queue`, `TopicExchange`, and `Binding` beans with `RabbitAdmin` as covered in the RabbitMQ topology section.

The producer service below uses a `String` containing valid JSON to keep focus on metadata; for complex JSON, use DTOs and an appropriate JSON message converter.

```java
package com.example.orders.messaging;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private static final String EXCHANGE = "app.orders.events";
    private static final String ROUTING_KEY = "orders.created";

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreatedEvent(
            String jsonBody,
            String eventId,
            String correlationId,
            String tenantId) {

        rabbitTemplate.convertAndSend(
                EXCHANGE,
                ROUTING_KEY,
                jsonBody,
                message -> {
                    MessageProperties props = message.getMessageProperties();

                    // Describe body content: jsonBody must genuinely be UTF-8 JSON.
                    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    props.setContentEncoding(StandardCharsets.UTF_8.name());

                    // Business ID invariant across re-sends of the same event.
                    props.setMessageId(eventId);
                    props.setCorrelationId(correlationId);

                    // Request persistent message when paired with a durable queue.
                    props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

                    // Application-managed custom headers.
                    props.setHeader("eventType", "orders.created");
                    props.setHeader("schemaVersion", 1);
                    props.setHeader("sourceService", "order-service");
                    props.setHeader("tenantId", tenantId);

                    return message;
                });
    }
}
```

Usage example:

```java
orderEventPublisher.publishCreatedEvent(
        "{\"eventId\":\"evt-1024\",\"orderId\":\"ORD-1024\"}",
        "evt-1024",
        "req-778",
        "tenant-a");
```

Here:

- `messageId=evt-1024`: kept unchanged for the same event across all retries to support consumer idempotency.
- `correlationId=req-778`: represents the related processing flow; may match or differ from the event ID depending on design.
- `contentType=application/json` and `contentEncoding=UTF-8`: describe how the consumer should read the body bytes.
- `deliveryMode=PERSISTENT`: sets the persistence flag at the message level; does not guarantee end-to-end delivery by itself.
- `schemaVersion=1`: helps the consumer choose how to interpret the payload as schemas evolve.
- `tenantId=tenant-a`: example metadata; the consumer still needs to verify authorization and validity rather than trusting unconditionally.

**Note on JSON:** `convertAndSend` can use the default `SimpleMessageConverter` to encode a `String` as a text body; here we intentionally ensure the string is valid JSON and set the JSON content type. For Java objects, configure a JSON converter (e.g., the Jackson converter matching your Spring AMQP version) to produce consistent body, content type, and type metadata. Do not simply label an object encoded by another mechanism as `application/json`.

## 5. Defining a Reusable MessagePostProcessor Bean

When multiple publishers need to attach the same metadata, you can define a Spring bean:

```java
package com.example.orders.config;

import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessageProcessingConfig {

    @Bean
    public MessagePostProcessor sourceServiceHeaderProcessor() {
        return message -> {
            message.getMessageProperties()
                    .setHeader("sourceService", "order-service");
            return message;
        };
    }
}
```

Using it in the producer class:

```java
@Service
public class SimpleEventPublisher {

    private final RabbitTemplate template;
    private final MessagePostProcessor sourceServiceHeaderProcessor;

    public SimpleEventPublisher(
            RabbitTemplate template,
            @Qualifier("sourceServiceHeaderProcessor")
            MessagePostProcessor sourceServiceHeaderProcessor) {

        this.template = template;
        this.sourceServiceHeaderProcessor = sourceServiceHeaderProcessor;
    }

    public void publish(String jsonBody) {
        template.convertAndSend(
                "app.orders.events",
                "orders.created",
                jsonBody,
                sourceServiceHeaderProcessor);
    }
}
```

The usage snippet above requires imports for `RabbitTemplate`, `MessagePostProcessor`, `Qualifier`, and `Service`. A shared processor bean helps standardize static fields such as `sourceService` or protocol version. **Dynamic** per-request values like event ID, tenant ID, or trace ID should not be stored in an instance field shared across threads; pass them into a per-call lambda or supply them through a properly managed context.

### Per-Send Processor or Global Processor?

| Option | Scope | Best Suited When |
| --- | --- | --- |
| Lambda in `convertAndSend` | Single send call only | Event ID, correlation ID, tenant, per-message TTL |
| `MessagePostProcessor` bean passed to call | Send calls that opt into that bean | Shared source header, common protocol version |
| Before-publish post-processor configured on `RabbitTemplate` | Messages sent by that template through the applicable publish path | Common metadata standardization, compression, template-wide policy |

`RabbitTemplate` supports configuring before-publish post-processors; this is appropriate when you genuinely want logic to run across many sends through the same template. Check library version, processor ordering, and interaction with `MessageConverter`; in particular, avoid overwriting `contentType`, `messageId`, or critical headers already explicitly set by individual producers.

If an application emits many event types, a **global processor** should only perform actions valid for every message. A policy specific to `orders.created` should not be placed in a processor affecting RPC or binary messages as well.

## 6. Important Standard Properties

### 6.1. Content Type and Content Encoding

```java
MessageProperties props = message.getMessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
```

`contentType` can be `application/json`, `text/plain`, `application/octet-stream`, or another appropriate media type. `contentEncoding` describes how to read bytes when needed. Consumers, message converters, or integrators may rely on these properties to decode the payload.

Do not guess the content type; if the body contains bytes of a different protocol and we label it JSON, the consumer will fail or misinterpret it. If a processor is used to **compress** the body, the consumer must understand the encoding and perform matching decompression; setting a header alone does not make RabbitMQ decompress automatically.

### 6.2. Delivery Mode: Persistent vs. Non-Persistent

```java
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
// Or when data loss is acceptable per business policy:
// props.setDeliveryMode(MessageDeliveryMode.NON_PERSISTENT);
```

In Spring AMQP, `MessageProperties` typically defaults to `PERSISTENT` for newly created messages; nevertheless, verify your converter and business requirements before relying on defaults.

To increase reliability, combine:

1. Properly declared exchanges and queues, especially queues matching durability requirements.
2. Messages marked with persistent delivery mode where needed.
3. Publisher confirms so the producer receives proof the broker accepted responsibility.
4. Consumer acknowledgements after processing, with idempotency in case messages are redelivered.

Persistent **does not mean** the producer can never lose a message under any circumstance; a message marked persistent might still fail to reach the broker or fail to be confirmed.

### 6.3. Message ID and Correlation ID

```java
props.setMessageId("evt-1024");
props.setCorrelationId("req-778");
```

- `messageId` typically identifies the message/event and assists duplicate detection.
- `correlationId` links processing steps or correlates responses to requests in request/reply patterns.

RabbitMQ **does not automatically deduplicate messages** simply because `messageId` is identical. The consumer must implement real idempotency, such as a `processed_events` table with a unique key. When re-sending an event, keep `messageId` unchanged; do not generate a new ID on every retry.

### 6.4. Priority

```java
props.setPriority(5);
```

Priority only takes effect when **the queue supports priority** and is configured accordingly, typically via `x-max-priority` on classic queues. You cannot simply attach a priority to a message and expect any arbitrary queue to prioritize it. Delivery order is also affected by queued backlog, prefetch, consumer count, and queue type.

### 6.5. Per-Message Expiration/TTL

```java
props.setExpiration("30000"); // 30,000 ms = 30 seconds
```

`expiration` is a **numeric string representing milliseconds**, not an ISO timestamp or seconds count. When a message expires, the broker may discard or dead-letter it depending on queue configuration. Per-message TTL is subject to broker TTL rules and can interact with queue-level TTL.

TTL is **not a precise message delivery scheduler** and does not by itself form a complete retry mechanism. Some systems use TTL + DLX for delayed retries, but topology and policies must be carefully designed to prevent infinite re-routing loops.

### 6.6. Type, App ID, Reply-To, and Timestamp

```java
props.setType("orders.created");
props.setAppId("order-service");
props.setReplyTo("app.orders.responses.q");
props.setTimestamp(new java.util.Date());
```

These fields are standard metadata. `replyTo` is commonly used for request/reply; in one-way events there is no need to set it if nothing awaits a response. An application-set timestamp is not automatically the broker receipt time or actual business occurrence time, so clarify its meaning when analyzing logs and data.

## 7. Designing Safe and Consistent Custom Headers

Headers are key-value pairs managed via `MessageProperties`:

```java
props.setHeader("eventType", "orders.created");
props.setHeader("schemaVersion", 2);
props.setHeader("sourceService", "order-service");
props.setHeader("tenantId", "tenant-a");
```

Reading headers:

```java
Object rawVersion = props.getHeaders().get("schemaVersion");
Object rawTenant = props.getHeaders().get("tenantId");

if (rawVersion instanceof Integer version) {
    // Select compatible schema reader.
}
```

`MessageProperties.getHeaders()` is a map holding metadata that can have varying value types. Do not assume every header is a `String`. Across different clients/languages, values may be represented differently (e.g., numeric types, `byte[]`, AMQP table values, or client-specific string types), so applications should standardize data types and check types before casting.

### Recommended Header Conventions

| Header | Type | Convention |
| --- | --- | --- |
| `eventType` | String | Stable event name, e.g., `orders.created` |
| `schemaVersion` | Integer | Positive integer; increment on incompatible changes |
| `sourceService` | String | Name of the emitting application |
| `tenantId` | String | Only use after proper context authentication/verification |
| `traceId` | String | Correlate logs/traces; does not replace message ID |
| `retryAttempt` | Integer | Application-managed re-publish count |

Important principles:

- Header names must be **stable and case-sensitive**; avoid mismatches where the producer uses `tenantId` while the consumer reads `tenantID`.
- Prefer simple AMQP 0-9-1 compatible values: strings, numbers, booleans, bytes, or validated structures. Do not stuff arbitrary Java objects and expect non-Java consumers to decode them.
- Never put secrets, tokens, passwords, or unnecessary sensitive data in headers; metadata often appears in logs, traces, and intermediaries.
- Avoid oversized headers: they consume resources, inflate message size, and may exceed broker-configured limits.
- Do not let untrusted input overwrite headers tied to security, routing, or access control.
- Do not manually overwrite internal framework/message converter headers such as `__TypeId__` when using Jackson type mapping unless you fully understand compatibility/security implications.
- Headers like `x-death` are attached by the broker when dead-lettering; do not spoof them to manipulate retries. For **application-driven** re-publishes, use a separate header like `retryAttempt` if needed and increment it consistently.

### Headers Are Not the Sole Source of Truth

For example, `tenantId` in a message can help a consumer locate the right data partition, yet the consumer must decide whether to trust that publisher and connection path. In multi-tenant environments, verify identity at the business boundary, publish permissions, vhost, and user permissions; do not treat the presence of a `tenantId` header as proof the sender is authorized for that tenant.

## 8. Receiving and Reading Metadata on the Consumer

A direct approach is accepting `org.springframework.amqp.core.Message` in `@RabbitListener`:

```java
package com.example.orders.messaging;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(queues = "app.orders.created.q")
    public void handle(Message message) {
        MessageProperties props = message.getMessageProperties();

        String eventId = props.getMessageId();
        String correlationId = props.getCorrelationId();

        Object eventType = props.getHeaders().get("eventType");
        Object schemaVersion = props.getHeaders().get("schemaVersion");
        Object tenantId = props.getHeaders().get("tenantId");

        String body = new String(message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
                "event=%s correlation=%s type=%s schema=%s tenant=%s body=%s%n",
                eventId, correlationId, eventType, schemaVersion, tenantId, body);
    }
}
```

The snippet demonstrates reading, **not production handling**: you must validate schema/tenant, avoid logging PII, and handle idempotency and business errors. Only decode as UTF-8 after verifying compatible content type/encoding; if the body is binary or compressed, apply the corresponding decoding step.

In many cases, `@Payload` and `@Header` keep consumer code cleaner:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(queues = "app.orders.created.q")
public void onCreated(
        @Payload String body,
        @Header("eventType") String eventType,
        @Header("schemaVersion") Integer schemaVersion) {

    System.out.printf("type=%s schema=%d payload=%s%n",
            eventType, schemaVersion, body);
}
```

If a required header is missing or cannot be converted to the target type, the framework may fail when invoking the listener. For legacy producers lacking headers, establish explicit versioning/default policies or mark headers optional where appropriate instead of assuming all historical events carry new metadata.

### Standard Properties and Actual Receive Metadata

Upon delivery, Spring AMQP populates `MessageProperties` with broker-supplied metadata:

```java
String exchange = props.getReceivedExchange();
String routingKey = props.getReceivedRoutingKey();
long deliveryTag = props.getDeliveryTag();
```

`receivedExchange` and `receivedRoutingKey` reflect the path through which the message arrived, while `deliveryTag` is scoped to the channel for acknowledgement. These are **not custom headers** set by the producer via `setHeader(...)`. Never use `deliveryTag` as a system-wide business ID: it is meaningful only for a delivery on a single channel and is unstable across redeliveries.

## 9. Distinguishing Publish Properties from RabbitTemplate/Broker Options

Some features are easily mistaken for things `MessagePostProcessor` can solve, when they belong to other components.

| Requirement | Proper Configuration Place | Why |
| --- | --- | --- |
| Attach `messageId`, `contentType`, custom headers | `MessagePostProcessor` / `MessageProperties` | These are message-level metadata |
| Choose exchange/routing key on publish | `RabbitTemplate.convertAndSend(...)` arguments | This is the routing destination |
| Detect unroutable messages | `mandatory` flag and publisher returns | Returns are broker responses, not headers |
| Know the broker accepted the publish | Publisher confirms | Confirms are emitted by the broker, not inferred from delivery mode |
| Configure durable/quorum queues, DLX, prefetch | Queue/binding/policy, listener container | Resource or consumer configuration |
| Re-send messages after disconnect/crash | Application-side durable outbox/queue, retry | Processors do not retain publish history |
| Prevent double event processing | Consumer idempotency | Message ID is just an identifier; the broker does not auto-deduplicate |

Example configuration supporting reliable publishing in Spring Boot:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This configuration only **enables receiving** confirms/returns along the relevant path. The application still must implement confirm/return callbacks, retain unconfirmed messages, and organize proper retries.

### Do Not Confuse `expiration` with Automatic Retry

If a processor sets:

```java
props.setExpiration("60000");
props.setHeader("retryAttempt", 1);
```

that **does not automatically create a retry after 60 seconds**. TTL makes the message eligible to expire under broker rules; actual retry requires DLX + proper routing, an appropriate delayed mechanism, or active application scheduling and re-publishing.

## 10. MessagePostProcessor in Retry and Idempotency Workflows

For a critical event, a sound workflow looks like:

```mermaid
flowchart TD
    A[Business transaction] --> O[Outbox stores eventId, payload, and metadata]
    O --> P[Publisher fetches unsent events]
    P --> M[MessagePostProcessor attaches metadata]
    M --> R[RabbitTemplate publish]
    R --> C{Publisher confirm + valid routing?}
    C -->|Yes| S[Mark outbox SENT]
    C -->|No / unknown| T[Keep event and schedule retry]
    T --> P
    S --> U[Consumer receives message]
    U --> D{eventId already processed?}
    D -->|Yes| K[Do not repeat side effects]
    D -->|No| B[Process and record eventId atomically]
```

An event must have a stable `eventId` generated **once before saving to the outbox**. For example, a processor calling `UUID.randomUUID()` on every publish attempt would assign a fresh ID during retries, undermining duplicate detection.

`retryAttempt` is operational policy information, not a new identity. If the same outbox event is re-published, you can increment the attempt count on the outbox record and pass it in a custom header while keeping `messageId` constant for the consumer.

Example processor reading metadata from a persisted record:

```java
public MessagePostProcessor metadataFor(OutboxEvent event) {
    return message -> {
        MessageProperties p = message.getMessageProperties();
        p.setMessageId(event.eventId());
        p.setCorrelationId(event.correlationId());
        p.setHeader("eventType", event.eventType());
        p.setHeader("schemaVersion", event.schemaVersion());
        p.setHeader("retryAttempt", event.attemptCount());
        return message;
    };
}
```

`OutboxEvent` in the example is an application-defined type; the snippet illustrates the API rather than a standalone runnable class. The saved event ID and payload must remain immutable across re-publishes; if policy allows updating attempt metadata, clearly document which values stay constant and which change on retry.

**Guarantee boundary:** `MessagePostProcessor` enriches metadata; it does not make publishing atomic with a database transaction. If the publisher loses connectivity right after the broker accepts the message but before the confirm arrives, retrying can produce a duplicate and the consumer requires idempotency.

## 11. Testing the Processor and Metadata Propagation

### Unit Testing the Processor

Simply constructing a local `Message` lets you verify that the processor sets properties/headers accurately:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.core.MessageProperties;

class MessageMetadataTest {

    @Test
    void addsMetadataWithoutChangingBody() {
        byte[] body = "{\"orderId\":\"ORD-1024\"}"
                .getBytes(StandardCharsets.UTF_8);

        Message original = new Message(body, new MessageProperties());

        MessagePostProcessor processor = message -> {
            MessageProperties props = message.getMessageProperties();
            props.setMessageId("evt-1024");
            props.setHeader("schemaVersion", 2);
            props.setHeader("sourceService", "order-service");
            return message;
        };

        Message processed = processor.postProcessMessage(original);

        assertEquals("evt-1024",
                processed.getMessageProperties().getMessageId());
        assertEquals(2,
                processed.getMessageProperties()
                        .getHeaders().get("schemaVersion"));
        assertEquals("order-service",
                processed.getMessageProperties()
                        .getHeaders().get("sourceService"));
        assertEquals(
                new String(body, StandardCharsets.UTF_8),
                new String(processed.getBody(), StandardCharsets.UTF_8));
    }
}
```

This tests metadata manipulation logic; it **does not verify** type conversion compatibility or sending/receiving over a live RabbitMQ broker. It can run with JUnit 5 per the project's test dependencies.

### Integration Testing Through RabbitMQ

With a test broker and dedicated queue, run the following steps:

1. Create the exchange/queue/binding and start the Spring Boot application.
2. Have the producer publish `orders.created` with `eventId=evt-1024`, `schemaVersion=2`, `sourceService=order-service`, and JSON content type.
3. Have the consumer receive via `@RabbitListener(Message message)` and verify `messageId`, `contentType`, `getHeaders()`, and body.
4. Publish another message with `schemaVersion=3`; verify the processor does not accidentally retain data from the previous message.
5. Produce a message missing a required header and verify the consumer reports an error or handles legacy schema compatibility per chosen policy.
6. Re-send an event with the same `messageId` and verify the consumer applies the side effect only once when idempotency is in place.
7. If using `expiration`, observe expiration behavior with an appropriate queue setup; do not treat waiting an exact number of milliseconds as proof the broker delivers messages on a schedule.

You can open the RabbitMQ Management UI to inspect queues and counters. To inspect exact message headers/properties, log them in a controlled consumer or retrieve messages from a **test queue**; avoid pulling messages from production queues where it could disrupt active consumption.

### Expected Verification Matrix

| Check | Correct Result |
| --- | --- |
| JSON body | Preserves the exact bytes/format sent by the producer |
| `messageId` | Matches the event ID assigned prior to publish |
| `correlationId` | Retains the corresponding request context |
| `contentType` | Accurately reflects the body format |
| `schemaVersion` | Has a consistent, readable value type |
| `sourceService` | Not wrongly overwritten by another producer |
| Retry of same event | Preserves the original event ID |
| Duplicate | Produces no duplicate business effects on the consumer |

## 12. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Setting `contentType=application/json` when body is not JSON | Consumer fails decoding | Use the right converter and ensure metadata matches body |
| Setting header `deliveryMode` instead of property | Broker ignores persistence intent | Call `setDeliveryMode(...)` |
| Setting `priority` on a non-priority queue | Expected prioritization does not happen | Check queue configuration and priority limits |
| Using `expiration` as a precise job scheduler | Message not delivered at expected time | Choose an appropriate scheduler/delayed delivery mechanism |
| Generating a new `messageId` on each retry | Consumer struggles to detect duplicates | Generate event ID at event creation and keep it constant |
| Casting every header to `String` | Type errors on the consumer | Agree on AMQP types and validate on read |
| Writing `tenantId` from unauthenticated requests | Risk of processing wrong data partition | Populate header from authenticated identity |
| Overwriting converter-managed headers | Breaks type mapping/deserialization | Respect framework metadata and converter config |
| Using shared mutable fields in a singleton processor | Headers leak across concurrent requests | Keep processor stateless or pass per-send data |
| Assuming processor handles retries after network loss | Lost messages without storage/confirm | Outbox + publisher confirms + retry |
| Treating delivery tag as a message ID | Unstable ID across deliveries | Use a dedicated event ID/message ID |
| Packing large metadata into headers | Increases overhead and may exceed broker limits | Keep only essential metadata; put large data in payload/storage |

## 13. Applied Exercise

**Scenario:** `inventory-service` needs to receive `orders.created` events from `order-service`. Each message carries schema version, tenant, event ID, and correlation ID. When the order service loses connectivity to RabbitMQ, the publisher must be able to re-send older events; the consumer must never deduct inventory twice.

**Requirements:**

1. Write a `MessagePostProcessor` to attach `messageId`, `correlationId`, `contentType`, `schemaVersion`, and `tenantId` to the JSON message.
2. Define a producer method using `RabbitTemplate.convertAndSend(exchange, routingKey, payload, processor)`.
3. Write a `@RabbitListener` accepting `Message`, reading headers, and validating that the event has required fields.
4. Ensure `messageId` is generated from the business/outbox source prior to sending and preserved on retry.
5. Write a unit test verifying the processor does not mutate the body and an integration test verifying the consumer observes all metadata.
6. Send the same `messageId` twice and verify the idempotency mechanism prevents deducting inventory twice.

**Self-check questions:**

1. What is the difference between `MessageConverter` and `MessagePostProcessor`?
2. When should you use an inline lambda per `convertAndSend` call vs. a shared processor bean?
3. Do `messageId` and `correlationId` have to be identical? What distinct purposes do they serve?
4. Why doesn't `deliveryMode=PERSISTENT` by itself guarantee zero message loss?
5. Does setting `retryAttempt=3` in a header make the broker automatically retry the message three times?
6. Which APIs let the consumer distinguish standard properties from custom headers?
7. What happens if the consumer expects `Integer schemaVersion` but the publisher sends a non-convertible String?
8. How should metadata like `x-death` and `__TypeId__` be handled so contracts between broker, converter, and application are not broken?

## 14. Takeaway

`MessagePostProcessor` is Spring AMQP's mechanism to **adjust a message after conversion and before publishing** in the call paths that use it. Standard properties like `contentType`, `messageId`, `correlationId`, `deliveryMode`, and `expiration` must be set via their dedicated APIs; custom metadata is attached via `setHeader(...)`.

A sound design maintains a **clear metadata contract** between producer and consumer, avoids overly complex header types, separates dynamic per-send values from shared processors, keeps event IDs stable on retry, and never confuses setting properties with delivery guarantees. In production RabbitMQ applications, combine these techniques with proper topology, publisher confirms, consumer acknowledgements, dead-lettering, retries, and security aligned with business requirements.

## References

- [Spring AMQP Reference — Message](https://docs.spring.io/spring-amqp/reference/amqp/message.html)
- [Spring AMQP Reference — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP Reference — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP Reference — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
