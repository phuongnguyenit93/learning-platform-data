# Designing JSON Data and Avoiding Direct Coupling to Java Classes

> **Chapter:** Message Structure  
> **Lesson:** Designing JSON Data and Avoiding Direct Coupling to Java Classes  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ; exploring exchanges, queues, bindings, routing, publishing/consuming with Java or Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, and operations.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **JSON is a data-exchange format**, whereas Java classes are merely one of many ways to represent data inside an application.
2. Define a stable **message contract**, including event name, schema version, event identifier, occurrence timestamp, and business data.
3. Design JSON with explicit data types without leaking class names, packages, internal Java types, or secrets into messages.
4. Distinguish information belonging in the **JSON payload** from **AMQP message properties/headers**.
5. Use Java and Jackson to map JSON into a dedicated integration DTO, validate it, and handle errors in a controlled manner.
6. Evaluate schema changes for backward/forward compatibility; plan independent producer and consumer upgrades.
7. Recognize the risks of Java native serialization, polymorphic deserialization, or using class names as message identifiers.

## 1. Why Is JSON a Contract, Not a Snapshot of a Java Object?

Suppose the Payment service has a Java entity:

```java
package com.company.payment.internal;

public class PaymentEntity {
    private Long databaseId;
    private OrderEntity order;
    private java.math.BigDecimal amount;
    private PaymentStatus status;
    private java.time.Instant createdAt;
    private String paymentGatewaySecret;
    // getters, setters, ORM relations, metadata...
}
```

A convenient but dangerous approach is passing `PaymentEntity` directly to `objectMapper.writeValueAsBytes(entity)` and sending it through RabbitMQ. The resulting JSON depends on field names, object relations, Jackson configuration, and internal details of the Payment service. Tomorrow, when a developer renames `createdAt`, alters `PaymentStatus`, or adds an ORM field, independent consumers can break even though the business meaning "payment completed" never changed.

An exchanged message should describe **the business event that occurred** and the data consumers actually need, rather than the publisher's entire internal state or class structure.

Example contract:

```json
{
  "eventId": "c63702cf-1d26-4b63-a8de-12142ca89e32",
  "eventType": "payment.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:45:12Z",
  "paymentId": "pay-2048",
  "orderId": "ord-1024",
  "amountMinor": 4990,
  "currency": "USD"
}
```

Consumers written in Java, Python, JavaScript, Go, or any other language understand these exact fields without needing `PaymentEntity` or the publisher's internal JARs.

### 1.1 Four Layers to Keep Separate

| Layer | Example | Who Owns It? |
|---|---|---|
| **Internal domain model** | `PaymentEntity`, `PaymentStatus`, services, ORM relations | Payment service; can be refactored freely for internal needs. |
| **Public message contract** | JSON `payment.completed` version 1, documented field specs | Agreed upon by producer and consumers. |
| **Transport metadata** | AMQP `contentType`, `messageId`, routing key, headers | Integration/transport contract; should not carry internal Java class names. |
| **Consumer model** | `PaymentCompletedV1` DTO, domain types inside Billing service | Receiving service; maps the contract into its own business domain. |

```mermaid
flowchart LR
    D["Payment domain model\nJava entity"] --> M["Intentional mapping"]
    M --> J["JSON contract\npayment.completed v1"]
    J --> P["RabbitMQ exchange / queue"]
    P --> C["Consumer DTO\nJava or another language"]
    C --> B["Billing business logic"]
```

**Core message:** *a message schema is an integration interface between services*. Serializing a Java bean to JSON can be a valid technical step, provided **the serialized bean is a purposefully designed integration DTO/contract**, not an internal entity subject to arbitrary change.

## 2. Designing a Self-Describing JSON Event

Example in an order-processing system: when a payment succeeds, Payment service emits `payment.completed`. Billing or Shipping services can bind separate queues to consume it.

### 2.1 Recommended Fields

| Field | JSON Type | Required? | Meaning and Constraints |
|---|---|---|---|
| `eventId` | string | Yes | UUID identifying **one event**, kept stable across publish retries. |
| `eventType` | string | Yes | Stable business name, e.g., `payment.completed`; never `com.company.PaymentCompletedEvent`. |
| `schemaVersion` | integer | Yes | Contract version used by consumers to pick parser/validation rules. |
| `occurredAt` | string | Yes | Time the event occurred at the producer, ISO 8601/RFC 3339 with timezone, preferring UTC. |
| `paymentId` | string | Yes | Business ID of the transaction; decoupled from internal primary-key types. |
| `orderId` | string | Yes | Business ID of the order; does not force consumers to know `OrderEntity`. |
| `amountMinor` | integer | Yes | Amount in smallest currency minor units; e.g., 4,990 US cents = $49.90. |
| `currency` | string | Yes | Three-letter ISO 4217 currency code, e.g., `USD`. |

**Do not conflate ID types:** `eventId` supports processing idempotency, while `paymentId`/`orderId` identify business entities. A single `paymentId` may be involved in multiple events such as `payment.authorized` and `payment.completed`.

**Do not rely on key order:** JSON objects make no contract guaranteeing key ordering. Consumers should read fields by name.

**Do not put secrets into payloads:** never send passwords, API keys, payment tokens, full card numbers, or unnecessary personal data. Queues, DLQs, logs, backups, and admin tools may store or display payloads.

### 2.2 Event vs. Command

- **Event** states a fact that already happened: `payment.completed`. The producer does not mandate what a specific consumer must do; multiple services can subscribe via separate queues.
- **Command** expresses a request: `payment.capture.requested`. Usually one component role is responsible for executing it, even if multiple workers compete on one queue.

Message names must reflect business semantics. `SendPaymentDto` or `PaymentJavaMessage` are poor event names because they expose class or technical artifacts.

### 2.3 JSON Is Data, Not a Carrier of Java Types

Examples to avoid:

```json
{
  "@class": "com.company.payment.internal.PaymentEntity",
  "paymentStatus": "com.company.payment.internal.PaymentStatus.COMPLETED",
  "hibernateLazyInitializer": {},
  "order": {
    "@class": "com.company.order.OrderEntity",
    "id": 1024
  }
}
```

The problem is not merely verbose JSON. Embedding class names couples services to shared packages/classes and library versions; enabling polymorphic deserialization from untrusted class names also introduces security vulnerabilities.

**Right design:** `eventType` is a **contract-managed business identifier**, `schemaVersion` is the structural version; each consumer decides how to map it to its own local classes.

## 3. Rules for Consistent Data Representation

### 3.1 Strings, Numbers, and Booleans

JSON has only basic types: `string`, `number`, `boolean`, `null`, `object`, and `array`. It has no `long`, `BigDecimal`, `UUID`, `LocalDateTime`, or `Java enum` type.

| Business Data | Recommended Representation | Why? |
|---|---|---|
| Business ID | String, e.g., `"ord-1024"` | Preserves leading zeros; avoids coupling to Java `Long` vs. UUID. |
| UUID | Standard string format | Easy to validate and consume across languages. |
| Small counts | JSON integer | Simple arithmetic within shared precision limits. |
| Money | Integer in minor units **or** contracted decimal string | Avoids floating-point rounding errors on currency. |
| Absolute timestamps | ISO 8601 string with timezone, e.g., `2026-11-28T03:45:12Z` | Avoids timezone-less `LocalDateTime`; portable across platforms. |
| Stable statuses | String code, e.g., `"completed"` | Decouples governed contract values from Java enum refactoring. |
| Yes/No flags | JSON boolean `true`/`false` | Do not send `"true"` as a string when schema expects boolean. |

**Precision note:** JavaScript uses `Number`, whose exact integer limit is `2^53−1`. If IDs or minor-unit amounts could exceed this limit, use a contracted decimal string or large-integer/decimal representation supported by both sides. Never assume Java `long` is automatically safe across every JSON consumer.

**Currency note:** different currencies have different decimal places. When using `amountMinor`, explicitly define it as the minor unit for the given `currency` and standardize conversion rules; never assume every currency has two decimal places.

### 3.2 Null, Absent Fields, and Empty Values

These three payloads can mean different things:

```json
{"paymentId": "pay-2048"}
```

```json
{"paymentId": "pay-2048", "failureReason": null}
```

```json
{"paymentId": "pay-2048", "failureReason": ""}
```

Rules must be documented explicitly in the contract:

- **Absent field:** may be optional or not yet emitted by an older producer.
- **`null`:** means "no value" if permitted by schema; not automatically identical to absent.
- **Empty string:** a string value of zero length, often invalid for required IDs.

Avoid letting Java silently coerce `null` into primitive `0`/`false` and treating it as valid input. When validating required fields, use wrappers like `Long`/`Boolean` in DTOs, check `null` and constraints after deserialization, or use a JSON Schema validator.

### 3.3 Nested Arrays and Objects

Nested objects make sense when they represent a genuine business concept. Example:

```json
{
  "eventType": "payment.completed",
  "schemaVersion": 1,
  "paymentId": "pay-2048",
  "amount": {
    "minorUnits": 4990,
    "currency": "USD"
  }
}
```

If you adopt nested structures, keep them consistent across versions and document inner fields. Never serialize an ORM object graph with circular references, lazy proxies, or accidental Jackson-visible fields.

### 3.4 Encoding and Payload Size

For integration JSON, use **UTF-8**, setting AMQP `contentType=application/json` and `contentEncoding=UTF-8` on publish. Consumers read bytes as UTF-8/JSON via Jackson; never rely on the host's default charset.

Avoid embedding large files, images, or binary blobs inside JSON as Base64 when you can pass a URL/object key with explicit access control and lifecycle management. Large payloads increase network traffic, memory pressure, quorum queue replication overhead, and processing latency.

## 4. How Does JSON Payload Differ from AMQP Properties and Routing Key?

RabbitMQ stores message bodies as bytes. Over AMQP 0-9-1, the publisher also sends message **properties** and a **routing key** on `basic.publish`.

```mermaid
flowchart TD
    P["Payment service"] -->|"basic.publish(exchange='payments.events', routingKey='payment.completed')"| E{"Topic exchange"}
    E -->|"binding key='payment.completed'"| Q[("billing.payments.q")]
    Q --> C["Billing consumer"]
    M["AMQP properties:\ncontentType=application/json\ncontentEncoding=UTF-8\nmessageId=eventId\ndeliveryMode=2"] -.-> P
    J["JSON body:\neventType, schemaVersion,\neventId, occurredAt,\npaymentId, orderId, amountMinor, currency"] -.-> P
```

| Location | Example Data | Function |
|---|---|---|
| Publish **routing key** | `payment.completed` | Used in exchange–binding routing; RabbitMQ does not open JSON to route on this key. |
| **AMQP `contentType`** | `application/json` | Media type hint for consumers; **does not validate schema**. |
| **AMQP `contentEncoding`** | `UTF-8` | Describes body character encoding. |
| **AMQP `messageId`** | Matches `eventId` in payload | Helps trace and deduplicate using a unified identifier. |
| **AMQP `correlationId`** | Task/flow ID | Links the event to a request or workflow, if applicable. |
| **AMQP `deliveryMode`** | `2` (persistent) | Requests persistent storage per AMQP/queue semantics. |
| **Custom headers** | `traceparent` or governed schema codes | Contract metadata; never insert Java FQCNs or serialized classes. |
| **JSON body** | Business fields of `payment.completed` | Data every consumer must interpret according to schema. |

**Key design decision:** repeating `eventId` in JSON and `messageId` helps tracing, provided the contract enforces **both values must match**; keep the ID identical on retries of the same event. `routing key` and `eventType` should also align semantically, without relying on the broker to verify equality.

**Publisher confirm does not validate payloads:** the broker can ACK a publish even if JSON violates the schema, because the broker simply receives bytes and routes/stores them. Validating before publish and after consume belongs to the application/contract layer.

## 5. Defining a Contract with JSON Schema

Instead of sharing a single sample JSON and hoping teams infer every constraint, publish an **explicit schema**. Example JSON Schema draft 2020-12 for `payment.completed` v1:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.org/events/payment.completed.v1.schema.json",
  "title": "PaymentCompletedV1",
  "description": "Payment completed event contract",
  "type": "object",
  "required": [
    "eventId",
    "eventType",
    "schemaVersion",
    "occurredAt",
    "paymentId",
    "orderId",
    "amountMinor",
    "currency"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "format": "uuid"
    },
    "eventType": {
      "type": "string",
      "const": "payment.completed"
    },
    "schemaVersion": {
      "type": "integer",
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "paymentId": {
      "type": "string",
      "minLength": 1
    },
    "orderId": {
      "type": "string",
      "minLength": 1
    },
    "amountMinor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "pattern": "^[A-Z]{3}$"
    }
  },
  "additionalProperties": true
}
```

`additionalProperties: true` is an **intentional compatibility policy**: v1 consumers can ignore newly added optional fields without failing on unfamiliar properties. That does not mean any arbitrary data passes; required fields still undergo validation, and every new field must be documented.

**Two notes when using JSON Schema:**

1. `format: uuid` and `format: date-time` may be treated purely as annotations by some validators; enable format assertion or validate values explicitly if malformed formats must be rejected.
2. Schema verifies structure and syntactic constraints; **business logic** such as "amount must match transaction" or "`paymentId` already processed" still belongs in the application layer.

The URL `schemas.example.org` in `$id` is an **illustrative URI**, not a live endpoint to fetch. In real projects, use the schema location managed and versioned by your team.

## 6. Using Dedicated Message DTOs Instead of Domain Entities

A clear implementation using Java 17 and Jackson creates a DTO/record holding strictly the contracted fields. Below, the DTO **does not import** JPA/Hibernate entities and **does not embed** Java package metadata in JSON.

### 6.1 DTO and Codec

```java
package demo.contract;

public record PaymentCompletedV1(
        String eventId,
        String eventType,
        Integer schemaVersion,
        String occurredAt,
        String paymentId,
        String orderId,
        Long amountMinor,
        String currency
) {}
```

This record represents **contract v1** without forcing every consumer to share the same JAR. A Python consumer can read the JSON and validate the schema without knowing anything about `PaymentCompletedV1`. If multiple Java services share a contract library, version that library independently of domain models and avoid requiring synchronized deployments.

```java
package demo.contract;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.time.Instant;
import java.util.UUID;

public final class PaymentEventCodec {
    private static final ObjectMapper JSON = new ObjectMapper()
            // Policy allowing optional fields added within contract v1.
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);

    private PaymentEventCodec() {}

    public static byte[] encode(PaymentCompletedV1 event)
            throws JsonProcessingException {
        validate(event);
        return JSON.writeValueAsBytes(event); // UTF-8 JSON
    }

    public static PaymentCompletedV1 decode(byte[] bytes)
            throws JsonProcessingException {
        PaymentCompletedV1 event =
                JSON.readValue(bytes, PaymentCompletedV1.class);
        validate(event);
        return event;
    }

    public static void validate(PaymentCompletedV1 e) {
        if (e == null) {
            throw new IllegalArgumentException("Missing event");
        }
        if (!"payment.completed".equals(e.eventType())) {
            throw new IllegalArgumentException("Unexpected eventType");
        }
        if (!Integer.valueOf(1).equals(e.schemaVersion())) {
            throw new IllegalArgumentException("Unsupported schemaVersion");
        }
        try {
            UUID.fromString(e.eventId());
            Instant.parse(e.occurredAt());
        } catch (RuntimeException invalid) {
            throw new IllegalArgumentException(
                    "Invalid eventId or occurredAt", invalid);
        }
        if (e.paymentId() == null || e.paymentId().isBlank()
                || e.orderId() == null || e.orderId().isBlank()) {
            throw new IllegalArgumentException("Missing business ID");
        }
        if (e.amountMinor() == null || e.amountMinor() < 0) {
            throw new IllegalArgumentException("Invalid amountMinor");
        }
        if (e.currency() == null
                || !e.currency().matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }
    }
}
```

**Why use `Integer` and `Long` instead of `int`/`long`?** When JSON omits a numeric field, primitives risk silently receiving `0` so missing data goes unnoticed. Wrapper types stay `null`, letting validation reject it. This is one reason message-contract DTOs differ from convenient internal models.

**Example limitation:** `validate` demonstrates checking key constraints; enforcing full JSON Schema requires a proper validator, especially to reject Jackson's automatic type coercion (such as numeric strings becoming numbers) or out-of-bounds numbers.

### 6.2 Mapper Isolating Domain and Contract

Suppose the internal domain holds more fields than the message:

```java
// Domain entity can change structure without altering the JSON contract.
PaymentCompletedV1 toEvent(Payment payment, String eventId) {
    return new PaymentCompletedV1(
            eventId,
            "payment.completed",
            1,
            payment.completedAt().toString(),
            payment.publicPaymentId(),
            payment.publicOrderId(),
            payment.amountInMinorUnits(),
            payment.currencyCode()
    );
}
```

This mapping method acts as the **integration boundary**. When the domain is refactored, only the mapper changes; the JSON schema and consumer contract stay stable as long as business semantics do not change.

Never pass raw `Payment`, JPA entities, objects with lazy proxies, or exception objects straight into a message.

## 7. Java Publisher Example Sending JSON Through RabbitMQ

Assume topology is prepared:

- Topic exchange `payments.events`.
- Queue `billing.payments.q`.
- Binding key `payment.completed` from exchange to queue.
- Producer and consumer share a vhost with appropriate permissions.

The publisher uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) and Jackson `jackson-databind`. `PaymentCompletedV1` and `PaymentEventCodec` are from the previous section.

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import demo.contract.PaymentCompletedV1;
import demo.contract.PaymentEventCodec;

import java.time.Instant;
import java.util.UUID;

public class PaymentPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setUsername("guest");
        factory.setPassword("guest");

        PaymentCompletedV1 event = new PaymentCompletedV1(
                UUID.randomUUID().toString(),
                "payment.completed",
                1,
                Instant.now().toString(),
                "pay-2048",
                "ord-1024",
                4990L,
                "USD"
        );
        byte[] body = PaymentEventCodec.encode(event);

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2) // persistent
                        .messageId(event.eventId())
                        .type(event.eventType()) // stable business name
                        .build();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "payments.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "billing.payments.q", true, false, false, null);
            channel.queueBind(
                    "billing.payments.q", "payments.events",
                    "payment.completed");

            channel.confirmSelect();

            // mandatory=true asks broker to return message if unroutable.
            channel.addReturnListener(returned ->
                    System.err.println("Unroutable message: "
                            + returned.getRoutingKey()));

            channel.basicPublish(
                    "payments.events",
                    "payment.completed",
                    true,
                    properties,
                    body
            );
            channel.waitForConfirmsOrDie(5000);
            System.out.println("Publish confirmed: " + event.eventId());
        }
    }
}
```

**Why use `PaymentEventCodec.encode` instead of serializing an entity?** The producer validates the contract before publishing. Adding an internal `gatewayTransactionDebug` field to the domain entity will not silently change JSON sent to Billing.

**Why distinguish return and confirm?** `waitForConfirmsOrDie` shows the broker processed the publish up to emitting a publisher confirm; when `mandatory=true` and no queue matches, RabbitMQ can send `basic.return` and still ACK the confirm. The example prints returns for observation; **production code must correlate return/confirm outcomes per publish attempt**, record state, and trigger retries/alerts accordingly. A "Publish confirmed" log does not prove a consumer received or processed the message.

**`guest/guest` credentials are strictly a loopback lab example**; the `guest` user is normally restricted to local connections. In real deployments, load host/vhost/user/secret/TLS from environment config with least-privilege permissions.

## 8. Java Consumer Example Reading JSON and Validating Contract

The consumer needs no knowledge of the publisher's Java package. It only needs the event contract and maps into its own DTO.

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import demo.contract.PaymentCompletedV1;
import demo.contract.PaymentEventCodec;

public class PaymentConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setUsername("guest");
        factory.setPassword("guest");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.basicQos(10);

            channel.basicConsume(
                    "billing.payments.q",
                    false, // manual ACK
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();

                        PaymentCompletedV1 event;
                        try {
                            String contentType =
                                    delivery.getProperties().getContentType();
                            if (!"application/json".equalsIgnoreCase(contentType)) {
                                throw new IllegalArgumentException(
                                        "Expected application/json");
                            }
                            event = PaymentEventCodec.decode(delivery.getBody());

                        } catch (JsonProcessingException
                                 | IllegalArgumentException invalid) {
                            System.err.println(
                                    "Invalid message contract: "
                                            + invalid.getMessage());
                            // Broken schema is a permanent error:
                            // false = do not requeue immediately; route to DLX if present.
                            channel.basicReject(deliveryTag, false);
                            return;
                        }

                        // Demo: replace with real transaction/idempotency.
                        // ACK only after business processing succeeds.
                        System.out.println(
                                "Billing payment " + event.paymentId()
                                        + " from order " + event.orderId());
                        channel.basicAck(deliveryTag, false);

                    },
                    tag -> System.out.println("Consumer canceled: " + tag));

            System.out.println("Waiting for JSON events; press Enter to stop.");
            System.in.read();
        }
    }
}
```

**Why does the consumer validate again even if the publisher validated?** A queue can receive messages from multiple publishers/versions, older messages may remain from before a new validator rolled out, or metadata may be wrong. The consumer is its own trust boundary.

**Operational caution:** if business processing throws an exception after decoding, this illustrative callback **does not yet** implement a comprehensive retry policy. In real systems, catch and classify processing errors, ACK only upon success, send unrecoverable errors to a DLQ, and route transient errors through bounded backoff retries. If the process/channel closes prior to ACK, RabbitMQ may redeliver; the consumer must be idempotent by `eventId`.

**DLQ depends on broker configuration:** `basicReject(deliveryTag, false)` only forwards a message to a dead-letter exchange **if the queue has an appropriate DLX configured**; otherwise, the message may be dropped. Never assume the system automatically retains failed copies.

## 9. Using Spring AMQP While Preserving Contract Boundaries

Spring AMQP reduces connection/consumer boilerplate, yet payload contract control remains essential. Two common patterns:

### 9.1 Sending Validated JSON Bytes

```java
byte[] payload = PaymentEventCodec.encode(event);

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
props.setMessageId(event.eventId());

rabbitTemplate.send(
        "payments.events",
        "payment.completed",
        new Message(payload, props));
```

This snippet represents the body of a Spring service that already has a `RabbitTemplate` bean and imports `org.springframework.amqp.core.Message` and `MessageProperties`. By sending bytes, the producer actively controls the JSON and avoids forcing the consumer to know the producer's DTO class.

### 9.2 Receiving Messages as Bytes and Parsing per Contract

```java
@RabbitListener(queues = "billing.payments.q")
public void onPayment(Message message) throws Exception {
    PaymentCompletedV1 event =
            PaymentEventCodec.decode(message.getBody());

    // Invoke idempotent business logic; listener container ACKs
    // per configured acknowledge mode / error handler.
    billingService.applyPayment(event);
}
```

This assumes `billingService` and a configured Spring AMQP listener container. In `AUTO` mode, the container normally ACKs upon normal listener completion; requeue/reject behavior on error depends on container and error handler setup. To route schema-invalid messages to a DLQ, configure retry/reject behavior appropriately; **never catch exceptions and simply return**, as the framework would ACK the bad message.

### 9.3 Avoiding Java Class-Type Headers Across Services

Some Java/Spring message converters use type headers such as `__TypeId__` to map JSON onto classes. Class-type metadata may be convenient inside a single application, yet in multi-service integration **never force consumers to know the producer's Java package/class names**.

Alternatives:

- Parse explicitly by `eventType`/`schemaVersion` into the consumer's own DTO; or
- Configure type mapping with **stable business aliases** (e.g., `payment.completed.v1`), mapping aliases to local classes at the consumer; or
- Separate message types into contract-defined queues/handlers without enabling polymorphic deserialization from untrusted class names.

Never configure overly broad trusted packages or enable Jackson default typing on data arriving from an untrusted broker. Validate the event contract before mapping into domain objects authorized to execute sensitive operations.

## 10. Schema Evolution Over Time

Two independent services cannot always deploy simultaneously. Therefore, a message contract needs **compatibility rules** and an upgrade plan.

### 10.1 Two Compatibility Directions

- **Backward compatibility (new consumer reads old data):** after deployment, a v2 consumer still handles v1 messages remaining in queues/DLQs or retries.
- **Forward compatibility (old consumer reads new data):** a new producer emits messages with added fields, while an old consumer still understands the fields it needs and ignores unrecognized ones (when permitted).

In a RabbitMQ system, both directions matter greatly because queues can hold messages from multiple eras, consumers deploy in rolling waves, and DLQs may be replayed days later.

### 10.2 Change Matrix

| Change | Assessment | Recommended Approach |
|---|---|---|
| Add an **optional** field with clear meaning and sensible default | Often compatible if old consumers ignore unknown fields. | Document, contract-test, do not require old consumers to read it immediately. |
| Add a **required** field to the same version | Likely breaks new consumers reading old messages. | Keep optional during transition or create a new version. |
| Rename/remove an existing required field | Breaks old contract. | Create a new version; support side-by-side or run planned migration. |
| Change type from string to number or vice versa | Can break parsers or lose precision. | Create a new version; avoid relying on implicit coercion. |
| Change `amountMinor` unit from cents to major unit | **Semantic breaking change** despite integer type remaining unchanged. | Bump schema/version and give the field an unambiguous name. |
| Add a new status value | Can break consumers with closed enums. | Specify fallback for unknown values or bump version if consumers fail. |
| Change timestamp timezone/format | Can break parsers and time calculations. | Stick to ISO 8601 with timezone; bump version if change is required. |
| Rename internal Java package/class | Must not affect JSON contract. | Update internal mapper/DTO only; keep `eventType` and schema intact. |
| Change exchange/routing key routing | Can prevent messages from reaching existing queues. | Update bindings, roll out in parallel, and monitor unroutables. |

### 10.3 Example Adding an Optional Field

A later producer version might add `paymentMethod`:

```json
{
  "eventId": "c63702cf-1d26-4b63-a8de-12142ca89e32",
  "eventType": "payment.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:45:12Z",
  "paymentId": "pay-2048",
  "orderId": "ord-1024",
  "amountMinor": 4990,
  "currency": "USD",
  "paymentMethod": "card"
}
```

If the contract specifies new fields are optional and old consumers ignore unknown fields, the new producer and old consumer can operate together. This is **compatible evolution within v1**. Teams should still maintain a changelog or schema revision, as `schemaVersion=1` alone does not convey the full history of compatible additions.

If `amountMinor` must become an incompatible structured object, create **v2** with a new definition:

```json
{
  "eventType": "payment.completed",
  "schemaVersion": 2,
  "amount": {
    "decimal": "49.90",
    "currency": "USD"
  }
}
```

The snippet above illustrates **only the changed fields**, not a complete event. In practice, v2 still requires `eventId`, `occurredAt`, `paymentId`, `orderId`, and full v2 schema fields. Consumers need v1/v2 handlers or adapters translating both versions into an internal processing model.

### 10.4 Zero-Downtime Upgrade Strategy

1. **Publish the new contract and sample fixtures** before publishers emit new data.
2. **Upgrade consumers first** so they handle both old and new schemas; inspect messages waiting in queues/DLQs.
3. **Upgrade producers** once consumers are ready; monitor live schema versions and parse error rates.
4. Maintain a compatibility window for backlog messages, retries, or DLQ replays.
5. Retire support for the old version only with evidence that no old messages remain to be processed and all parties finished migration.

In multi-team environments, governing contracts through a repository or schema registry with reviews, changelogs, and CI checks prevents accidental changes. **Never silently modify a published contract** simply because one team refactored a Java class.

## 11. Handling Invalid JSON, Unsupported Versions, and Redeliveries

Never assume every deserialization/validation exception is a transient network glitch. Immediately retrying a schema-invalid message will not fix the JSON.

```mermaid
flowchart TD
    A["Consumer receives bytes"] --> B{"Valid content type / UTF-8 / JSON?"}
    B -->|"No"| Q["Reject requeue=false\nConfigured DLQ/quarantine"]
    B -->|"Yes"| C{"eventType and schemaVersion supported?"}
    C -->|"No"| Q
    C -->|"Yes"| D{"Fields + business constraints valid?"}
    D -->|"No"| Q
    D -->|"Yes"| E{"Idempotent processing succeeded?"}
    E -->|"Yes"| F["basic.ack"]
    E -->|"Transient error"| R["Bounded retry with backoff"]
    E -->|"Permanent business error"| Q
```

### 11.1 Error Classification

| Error | Example | Typical Handling |
|---|---|---|
| **Unparseable JSON** | Missing brace, malformed JSON | Log safe error code/ID if readable, route to DLQ or quarantine; do not requeue-loop. |
| **Schema invalid** | Missing `paymentId`, `amountMinor=-1` | Reject with `requeue=false` if DLX exists; notify producer to fix contract. |
| **Unsupported version** | `schemaVersion=9` when consumer knows only v1/v2 | Quarantine/DLQ and alert on deployment incompatibility. |
| **Permanent business error** | Invalid ID per domain rules | Per business policy: quarantine, record reason, reconcile. |
| **Transient infrastructure error** | Database timeout or downstream HTTP `503` | Bounded retry with backoff; avoid spinning on the queue. |
| **Already-processed event** | `eventId` previously committed | Succeed idempotently and ACK without duplicating side effects. |

**DLX warning:** dead-lettering occurs only when the queue has an appropriate dead-letter exchange configured. Otherwise, `basicReject(..., false)` may discard the message. DLQs need retention policies, access control, depth monitoring, and safe replay procedures.

### 11.2 Idempotency Rules

RabbitMQ provides confirmations between broker and clients, yet does not guarantee business logic executes only once. A consumer might commit to the DB and crash before ACK; the message may then be redelivered.

Example workflow:

```text
Receive eventId=E123
  -> begin transaction
  -> attempt insert E123 into processed_events with unique constraint
  -> if E123 already exists: skip side effects, complete transaction
  -> if first time: apply business update, commit
  -> after commit: basic.ack
```

Use `eventId` as the deduplication key in the appropriate scope; resending the same event must keep the same `eventId`. Never generate a fresh event ID on each retry of the same event, or consumers cannot recognize duplicates.

### 11.3 Consistency When Publishing from a DB Transaction

If a producer updates a DB and then publishes JSON to RabbitMQ, a crash between the two operations can leave the DB committed without the event published. **Transactional outbox** fits well here: persist the JSON event or event construction data in an outbox table within the same DB transaction, then have a worker publish with confirms and mark sent. Publishes may duplicate, so consumer idempotency remains necessary.

A Java-independent JSON contract lets outbox records survive internal refactoring while supporting long-term auditing and replay.

## 12. Pre-Deployment Contract Verification Process

A practice lab can rely on **fixed JSON fixtures** and unit tests on both sides without requiring a running RabbitMQ broker.

### 12.1 Recommended Fixture Suite

| Fixture | Content | Expected Outcome |
|---|---|---|
| `valid-v1.json` | All fields from the opening example | Passes JSON Schema and business validation. |
| `valid-v1-extra-field.json` | V1 plus optional `paymentMethod` | Compatible v1 consumer still reads it. |
| `missing-event-id.json` | Missing `eventId` | Reject contract prior to business logic. |
| `wrong-amount-type.json` | `"amountMinor": "4990"` instead of JSON number | Schema validation must reject; avoid uncontrolled Jackson coercion. |
| `invalid-time.json` | `occurredAt` missing timezone or invalid format | Reject on format check. |
| `unsupported-version.json` | `schemaVersion=9` | Quarantine/unsupported version, never requeue forever. |
| `unknown-event-type.json` | `eventType="payment.fake"` | Reject against allowed events list. |
| `duplicate-event-id.json` | Same `eventId` previously processed | No duplicate side effects; consumer ACKs after idempotency check. |

### 12.2 Contract Tests Between Producer and Consumer

Minimum checks:

1. **Producer:** emitted output matches JSON schema; contains no `@class`, internal `__TypeId__`, or sensitive fields; `eventId` matches `messageId` per convention.
2. **Consumer:** parses valid fixtures across all supported versions; handles unknown optional fields and missing required fields per published policy.
3. **Compatibility:** new producer output is readable by still-supported old consumers; new consumers process old messages still sitting in backlogs/DLQs.
4. **Routing:** routing key/exchange/bindings direct messages to the right queues; JSON contents do not substitute for exchange config.
5. **Reliability:** verify idempotency, post-commit ACK, publish confirms/returns, and configured DLQ/retry paths.

Simple check in Java:

```java
PaymentCompletedV1 original = new PaymentCompletedV1(
        "c63702cf-1d26-4b63-a8de-12142ca89e32",
        "payment.completed",
        1,
        "2026-11-28T03:45:12Z",
        "pay-2048",
        "ord-1024",
        4990L,
        "USD"
);

byte[] json = PaymentEventCodec.encode(original);
PaymentCompletedV1 restored = PaymentEventCodec.decode(json);

// In JUnit:
assertEquals(original, restored);
assertFalse(new String(json, StandardCharsets.UTF_8)
        .contains("com.company.payment.internal"));
```

Supplement with standalone JSON Schema validation, especially for `strict types`, missing fields, and negative fixtures. A round-trip test using the same DTO alone does not prove the contract works with consumers in another language.

## 13. Common Design Mistakes

| Practice | Risk | Replace With |
|---|---|---|
| Serializing JPA/Hibernate entities directly | Leaks fields, lazy loading, circular references, unintended schema changes | Map to an integration DTO with intentional fields. |
| Sending Java `Serializable`/`ObjectOutputStream` as body | Binary tied to Java, class versions, and deserialization mechanics; security risk | Language-neutral JSON/format with an explicit schema. |
| Putting `@class` or FQCN in JSON/headers | Couples to Java packages; creates deserialization attack surface | Governed `eventType`/schema alias mapped to local classes. |
| Using Java enums directly without governing contract values | Refactoring enum constant names breaks payloads | Stable string codes and unknown-value rules. |
| Using `double` for money | Floating-point precision errors | Integer minor units or decimal strings. |
| Using timezone-less timestamps | Time skew across regions/timezones | ISO 8601 with offset/UTC. |
| Ignoring payload version | Consumer cannot pick parser when schema changes | `schemaVersion` and an evolution strategy. |
| Changing field meaning while keeping name and version | Consumer silently misprocesses despite valid JSON parse | Breaking change with new version/schema. |
| Skipping validation after deserialization | Corrupted data enters business logic directly | Validate structure, types, constraints, and IDs. |
| Infinitely requeueing schema-invalid messages | Poison message clogs queues and wastes resources | DLQ/quarantine, investigation, and controlled replay. |
| ACKing before business commit | Work can be lost if consumer crashes | ACK after successful processing; idempotency for redeliveries. |
| Treating publisher confirm as consumer ACK | False end-to-end reliability assumptions | Separate publish confirms, routing returns, and consumer acknowledgements. |
| Sharing one JAR containing the entire domain model across all services | Deployment coupling, lockstep upgrades | Share schemas/fixtures or small versioned contract libraries. |
| Sending full objects with PII or secrets | Exposure via queues, DLQs, logs, Management UI | Data minimization, permissions, TLS, and retention policies. |

## 14. Applied Exercise

A system has three services: **Payment**, **Billing**, and **Shipping**. Payment uses Java/Spring Boot; Billing uses Java; Shipping may be written in Go. Payment currently serializes and sends `PaymentEntity` directly right after Hibernate saves the transaction.

**Practice tasks:**

1. Propose a `payment.completed` JSON containing at least `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `paymentId`, `orderId`, monetary amount, and currency code.
2. Specify which fields belong to the **contract** and which belong in **AMQP metadata**. Explain why `PaymentEntity.class.getName()` must not be sent.
3. Write a Java record/DTO to receive the payload, a mapper from the domain entity, and validation for required fields.
4. Create two separate queues for Billing and Shipping, bound to a topic exchange with an appropriate routing key. Explain why the two services should not compete on the same queue if both require every event.
5. Try adding an optional `paymentMethod`. Verify whether the old consumer still reads the new message.
6. Suppose you add a required `settlementId` and change money from minor units to a decimal string. Present a plan for v2, migration, DLQ replay, and rollback.
7. Simulate an event redelivered after DB commit succeeded but before ACK reached the broker. Design a deduplication table/unique key using `eventId`.

### Evaluation Hints

A solid solution allows **changing packages, class names, and ORM mappings inside Payment without altering the JSON contract**. Consumers read events independently from JSON and schema, enforce versioning, reject permanently invalid data, and avoid duplicate processing upon redelivery.

## 15. Self-Check Questions

1. Why can directly serializing a Java entity cause a breaking change for consumers even when business meaning is unchanged?
2. Does JSON have native `Long`, `BigDecimal`, or `Instant` types?
3. Why should `eventType` be a stable business name instead of a fully qualified Java class name?
4. How does `eventId` differ from `paymentId`, and when is each ID used?
5. Does `contentType=application/json` mean the broker validated the JSON Schema?
6. Why must you check both unknown fields and missing required fields?
7. Changing `amountMinor` to hold the same numeric scale as major currency units—is that a type breaking change or a semantic breaking change?
8. In what order should producer and consumer upgrade when rolling out schema v2?
9. What happens if a consumer is configured to requeue every schema-invalid message?
10. Does using `Jackson2JsonMessageConverter` mean services must share Java class names?
11. Why are publisher confirm ACK and consumer ACK independent?
12. If the DB transaction succeeds before the consumer ACKs, why are `eventId` and idempotency still necessary?
13. Why should integer safety be checked when JavaScript consumers exist?
14. Why must message contracts be governed like public APIs between services?

**Suggested answers:** (1) Entity fields may change unintentionally. (2) No, only basic JSON types exist. (3) Avoids language/package coupling. (4) Event ID identifies the event/idempotency; payment ID identifies the transaction. (5) No. (6) Supports evolution while catching missing required data. (7) Semantic breaking change. (8) Consumers supporting old/new first, then producers emitting new. (9) Infinite poison-message loop. (10) No; stable aliases or parsing bytes into local DTOs can be used. (11) Broker accepting publish differs from consumer finishing processing. (12) Because redelivery can happen after commit. (13) Exact precision limit of JSON numbers in JavaScript. (14) Because multiple services/versions depend on the schema.

## 16. References

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts) — message body, exchanges, queues, routing, and bindings.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publishing/consuming bytes, `BasicProperties`, and channels.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — ACK/NACK, publisher confirms, and reliability.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — handling failed/unprocessable messages.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, `Message`, converters, listeners, and acknowledge modes.
- [Jackson Documentation](https://github.com/FasterXML/jackson-docs) — `ObjectMapper`, record DTOs, and data binding.
- [JSON Schema](https://json-schema.org/specification) — describing data types, required fields, formats, and schema validation.
- [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259) — language-independent JSON format.

> **Knowledge connection:** RabbitMQ transports **bytes** and routes via exchanges/queues/bindings, while the JSON contract describes the **business meaning** of those bytes. Designing stable schemas, dedicated integration DTOs, versioning, and validation allows Java or Spring AMQP producers and consumers to evolve independently while preserving reliable delivery, retries, dead-lettering, and processing.
