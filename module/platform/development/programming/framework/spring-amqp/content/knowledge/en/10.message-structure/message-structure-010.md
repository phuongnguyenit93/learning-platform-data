# Designing an event envelope and stable identifiers per message

When integrating **RabbitMQ with Spring AMQP**, a message typically passes through several components: the application creates an event, **RabbitTemplate** publishes it to an exchange, the exchange routes it via bindings to queues, and one or more **@RabbitListener** handlers process it. In practice, a publisher may resend after a timeout, the broker may redeliver an unacknowledged message, or a failing message may route to a dead-letter queue. Without a stable identifier, consumers struggle to distinguish a **new event** from a **redelivery of an old event**.

The solution is designing an **event envelope**: a consistent structure wrapping business data that carries the event identifier, event type, contract version, source, timestamp, and tracing context. This lesson belongs to the **Message Structure** chapter and focuses on identifying a **logical event** consistently from producer to consumer.

After this lesson, you will be able to:

1. Distinguish **business payload**, **envelope metadata**, and AMQP wire properties.
2. Choose and preserve a stable **eventId** across retries, redeliveries, dead-lettering, and publisher resends.
3. Distinguish **eventId**, **aggregateId**, **messageId**, **correlationId**, **causationId**, and **deliveryTag**.
4. Write Spring AMQP code to publish and consume JSON envelopes via **RabbitTemplate** and **@RabbitListener**.
5. Apply **idempotency**, transactional outbox, versioning, and logging for reliable asynchronous processing.

## 1. The problem with payloads without an envelope

Consider a publisher sending directly:

~~~json
{
  "orderId": "O-1001",
  "amount": 259000,
  "currency": "VND"
}
~~~

This payload tells the consumer the amount and order ID, yet fails to answer clearly:

- Is this **order.created**, **order.paid**, or another event type?
- Is this a data structure version that the consumer currently supports?
- When the consumer receives the payload a second time, is it a **different order**, a **different event for the same order**, or the **same event resent/redelivered**?
- When did the event occur, and which application emitted it?
- Which request/transaction flow or upstream event produced it for cross-service tracing?

Using **orderId** as the message identifier fails: the same order can legitimately emit multiple events such as **order.created**, **order.paid**, and **order.cancelled**. They all share **orderId**, yet are not the same event.

Generating a **new UUID every time RabbitTemplate retries publishing** causes another failure: one logical event can be mistaken by the consumer for multiple new events, producing duplicate side effects.

**Foundational rule:** the **logical event** identifier must be created when the event is formed, stored with the event, and **kept identical across every republish and redelivery of that same event**.

## 2. What does a practical envelope look like?

A sample JSON envelope for a domain event:

~~~json
{
  "eventId": "e5b8a51a-50fa-4c38-a7d7-67dc9318c7fd",
  "eventType": "order.created",
  "schemaVersion": 1,
  "source": "order-service",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-26T01:15:42Z",
  "correlationId": "1bd738b6-7693-43f8-9c9a-23b51e5eb030",
  "causationId": null,
  "data": {
    "orderId": "O-1001",
    "totalMinor": 259000,
    "currency": "VND"
  }
}
~~~

The envelope consists of **common outer metadata** and a **data** section holding event-specific business fields.

| Field | Role | Design rule |
| --- | --- | --- |
| **eventId** | Identifies **one logical event** | Required, unique per system convention, immutable across retries/redeliveries |
| **eventType** | Event kind, e.g., **order.created** | Use stable names clearly describing what happened |
| **schemaVersion** | Contract version of envelope/payload per convention | Required if consumers must distinguish compatible/incompatible structures |
| **source** | Service or component emitting the event | Stable, helpful for tracing and ownership attribution |
| **aggregateType** | Kind of business entity involved | Domain-dependent; e.g., **Order** |
| **aggregateId** | Business entity identifier | Can repeat across multiple distinct events for the same entity |
| **aggregateVersion** | State version of the aggregate at the time of the event | Optional; helpful for ordering checks and gap detection |
| **occurredAt** | Timestamp when the business event occurred | Use ISO 8601 with explicit timezone, usually UTC |
| **correlationId** | Groups messages belonging to one business flow/request | Can remain identical across multiple distinct events |
| **causationId** | Identifier of the message/event/command that directly triggered this event | Optional; define clearly which ID type it references |
| **data** | Business payload data | Structure tied to eventType and schemaVersion |

This is an **illustrative application-designed contract**, not a mandatory schema enforced by RabbitMQ or Spring AMQP. You can adopt standards like **CloudEvents** when ecosystem interoperability is needed, provided producer and consumer agree on structure, semantics, and versioning policies.

### Why include both eventId and aggregateId?

~~~text
Aggregate: Order O-1001
    |
    +-- Event A: order.created   eventId = evt-A
    +-- Event B: order.paid      eventId = evt-B
    +-- Event C: order.shipped   eventId = evt-C

aggregateId = O-1001 for all three
eventId differs because these are three distinct logical events
~~~

**aggregateId** answers “which entity does this event relate to?”. **eventId** answers “which specific event is this?”. Consumers must not use aggregateId alone to deduplicate across all event types.

### Why does occurredAt not replace eventId?

Two events can occur very close together or share the same timestamp precision. Clocks across nodes can also drift. **occurredAt** is great for analytics, audits, and latency measurement; it is not a reliable unique identifier. When determining update order on a single aggregate, a monotonically increasing **aggregateVersion** managed by the source system usually carries clearer business meaning than sorting by timestamps.

## 3. Which IDs are easily confused?

RabbitMQ uses **AMQP basic.properties** and delivery attributes. Spring AMQP also exposes **MessageProperties**. Several names sound similar to eventId yet have different lifecycles.

| Name | Created/managed by | Scope and purpose | Suitable as event identifier? |
| --- | --- | --- | --- |
| **eventId** in envelope | Origin application | Fixed for one logical event | **Yes** |
| **messageId** in AMQP properties | Usually set by publisher; broker does not guarantee presence/uniqueness | Transport message metadata | Can be set **equal to eventId** by convention, though not broker-guaranteed |
| **aggregateId / orderId** | Business system | Identifies entity, repeats across multiple events | **No** |
| **correlationId** | Entry point of a business flow or interacting app | Links multiple requests/events/messages | **No** |
| **causationId** | Application emitting a derived event | Links direct causal relationship | **No** |
| **deliveryTag** | Broker per delivery on a **channel** | Used for ACK/NACK on that channel | **No**; can change on redelivery |
| **redelivered** | Broker flag on a delivery | Hints the message may have been delivered earlier | **No**; not a counter or idempotency key |
| **traceId / traceparent** | Distributed tracing system | Correlates spans/services in a trace | **No**; does not replace eventId |

**Example:** two deliveries of the same message may carry **different deliveryTags**; both must carry the **same eventId**. When an application emits two distinct events from one request, the two events have **different eventIds** while potentially sharing the **same correlationId**.

## 4. Lifecycle of a stable eventId

An eventId should be created **once at the moment the application determines a business event occurred**. The ID can use **UUIDv4** or UUIDv7 (if supported by the platform under a unified convention), or another distributed identifier with negligible collision risk. ID generation does not need to be tied to RabbitMQ.

~~~mermaid
flowchart TD
    A["Business logic creates event"] --> B["Generate eventId once<br/>wrap in envelope"]
    B --> C[("Persist event / outbox<br/>immutable eventId")]
    C --> D["Publisher sends via RabbitTemplate"]
    D --> E{"Broker confirm / route"}
    E -->|"Success"| Q[("Queue")]
    E -->|"Timeout or unknown status"| R["Retry publish<br/>reuse existing envelope"]
    R --> D
    Q --> L["@RabbitListener"]
    L -->|"Error before ACK"| RD["Redelivery or dead-letter"]
    RD --> L
    L --> I["Check idempotency<br/>by eventId"]
~~~

Core principles:

1. **Genuinely new event** → generate a new eventId, even for the same aggregateId.
2. **Republishing the same event** due to timeout, uncertain confirm, or dispatcher retry → **keep the original eventId**.
3. **Redelivery** due to missing consumer ACK → **keep the eventId in the body**, because it is still the same business event.
4. **Message sent to DLQ, fixed, and replayed for the same event** → preserve the original eventId so consumers detect duplicate processing; attach separate replay metadata if needed.
5. **Constructing a brand-new compensating/derived business event** → assign a new eventId while recording its relation to the earlier event where appropriate.

**Never generate a UUID inside the publisher's retry method** if that method can be re-invoked for the same event. Have the publisher accept an **envelope that already carries eventId** or read the intact envelope from an outbox.

### Retries do not always originate from the consumer

- **Publisher retry:** the publisher is unsure whether the broker received the message and resends; two identical messages may appear in the queue.
- **Consumer redelivery:** the consumer processed it but lost connection before ACK; the old message can be delivered again.
- **Application retry:** the listener retries processing logic or routes to a retry queue; still the same logical event.
- **Business retry:** the user genuinely performs a new business action. This may create a new event even if fields like orderId match.

Distinguishing these retry types helps pick the right **eventId** and **idempotency key**.

## 5. Event envelope and AMQP message properties

A message sent via Spring AMQP has a **body** (bytes) and **MessageProperties**. You can place the JSON envelope in the body and mirror key metadata onto AMQP properties so routers, management tools, and consumers can inspect them easily.

~~~text
AMQP message
├── properties
│   ├── contentType: application/json
│   ├── contentEncoding: UTF-8
│   ├── messageId: e5b8a51a-...
│   ├── type: order.created
│   ├── correlationId: 1bd738b6-...
│   ├── deliveryMode: persistent
│   └── headers: {schema_version: 1}
└── body (JSON bytes)
    ├── eventId: e5b8a51a-...
    ├── eventType: order.created
    ├── schemaVersion: 1
    ├── aggregateId: O-1001
    └── data: {...}
~~~

| AMQP property | Suggested usage | Notes |
| --- | --- | --- |
| **contentType** | **application/json** | Indicates body format; does not guarantee valid JSON |
| **contentEncoding** | **UTF-8** | Helpful when encoding/decoding bytes |
| **messageId** | Set equal to **eventId** if all publishers follow the convention | Optional field; broker neither generates UUIDs nor deduplicates |
| **type** | Set equal to **eventType** | Can aid dispatching/observability |
| **correlationId** | Copy the envelope's correlationId | For correlation, not a deduplication key |
| **headers** | **schema_version**, trace context, or technical metadata | Avoid placing secrets or sensitive personal data |
| **deliveryMode** | **PERSISTENT** with durable queues when durability is required | Does not replace publisher confirms or HA queue design |
| **timestamp** | Can record publish time | Not necessarily identical to business **occurredAt** |
| **replyTo** | Fits request/reply | Unnecessary for one-way domain events |

In the example contract, **body eventId is the canonical identity**. Setting AMQP **messageId=eventId** is an application convention for uniform observability. Consumers can assert the two match; on mismatch, follow invalid-data policy instead of arbitrarily picking one.

A routing key like **order.created** often mirrors eventType, yet **routing key is a routing rule**, not an event's unique identity. An event published to a fanout or topic exchange can land in multiple queues with the **same eventId**.

## 6. Spring AMQP Hands-on: defining and publishing a JSON envelope

The example below uses **Java 17, Spring Boot 3.x, Spring AMQP, and Jackson**. For other Spring Boot/Spring AMQP lines, check the matching dependencies and Jackson auto-configuration. Because we explicitly serialize JSON bytes ourselves, this code **does not depend** on JSON MessageConverter class renames across Spring AMQP versions.

Reference Gradle dependencies:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.boot:spring-boot-starter-json")
}
~~~

If using the PostgreSQL idempotency section later in this lesson, also add **spring-boot-starter-jdbc** and the corresponding database driver.

Local broker connection via **application.yml** (adjust values for your environment):

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
~~~

These credentials are strictly illustrative for a local lab environment. In deployed systems, manage passwords via environment variables or a secret manager.

### 6.1. Defining the envelope with a Java record

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;

public record EventEnvelope(
        String eventId,
        String eventType,
        int schemaVersion,
        String source,
        String aggregateType,
        String aggregateId,
        Long aggregateVersion,
        Instant occurredAt,
        String correlationId,
        String causationId,
        JsonNode data
) {}
~~~

Using **JsonNode** for **data** allows the example to represent multiple eventTypes. In production systems, consumers typically map to concrete DTOs and validate per event type and version.

A factory creating an event when an order is created:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class OrderEventFactory {
    private final ObjectMapper mapper;
    private final Clock clock = Clock.systemUTC();

    public OrderEventFactory(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public EventEnvelope orderCreated(
            String orderId,
            long totalMinor,
            String currency,
            long aggregateVersion,
            String correlationId,
            String causationId) {

        ObjectNode data = mapper.createObjectNode();
        data.put("orderId", orderId);
        data.put("totalMinor", totalMinor);
        data.put("currency", currency);

        return new EventEnvelope(
                UUID.randomUUID().toString(),  // Created exactly once
                "order.created",
                1,
                "order-service",
                "Order",
                orderId,
                aggregateVersion,
                Instant.now(clock),
                correlationId,
                causationId,
                data
        );
    }
}
~~~

**Only call orderCreated when creating a new logical event.** Once you have the EventEnvelope instance, persist it (usually to an outbox) and pass **that exact saved object or JSON** when retrying publishes. Never call the factory again on publish timeouts.

### 6.2. Declaring exchange, queue, and binding

Example of a direct exchange routing **order.created** events to the Billing queue:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class EventTopology {
    public static final String EXCHANGE = "demo.orders.events";
    public static final String QUEUE = "demo.billing.order-created";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange eventsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingBinding(Queue billingQueue,
                           DirectExchange eventsExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(eventsExchange)
                .with(ROUTING_KEY);
    }
}
~~~

In an environment with an active **RabbitAdmin**, these beans can be auto-declared when the connection opens. Publishing a message does not automatically verify exchange/binding existence; topology and RabbitMQ permissions must be provisioned appropriately.

### 6.3. RabbitTemplate sending consistent body and message properties

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.util.Date;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class EnvelopePublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    public EnvelopePublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    public void publish(EventEnvelope event) throws JsonProcessingException {
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(event.eventId());
        properties.setType(event.eventType());
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setTimestamp(Date.from(event.occurredAt()));
        properties.setHeader("schema_version", event.schemaVersion());
        if (event.correlationId() != null) {
            properties.setCorrelationId(event.correlationId());
        }

        byte[] jsonBody = mapper.writeValueAsBytes(event);
        Message message = new Message(jsonBody, properties);

        rabbitTemplate.send(
                EventTopology.EXCHANGE,
                EventTopology.ROUTING_KEY,
                message
        );
    }
}
~~~

Key points:

- **eventId** comes from the envelope and is **never regenerated inside publish(...)**.
- AMQP **messageId** is set to eventId per the application contract.
- **contentType=application/json** declares the body contains JSON.
- **occurredAt** remains inside the body; AMQP timestamp is supplementary metadata.
- **deliveryMode=PERSISTENT** aligns with durability requirements on durable queues, though it does not by itself guarantee end-to-end delivery.
- A single message can be routed by the exchange to multiple queues; every consumer still observes the same **eventId**.

In this example, the publisher receives an **EventEnvelope** supplied by business logic or an outbox. If a publish call fails and needs retry, call **publish(event)** again with the exact same event instead of calling **orderEventFactory.orderCreated(...)** a second time.

## 7. Consumer validating the envelope and preventing duplicate processing

A listener should validate both **contract validity** and **whether eventId was already processed**.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderCreatedListener {
    private final ObjectMapper mapper;
    private final BillingProjectionService projectionService;

    public BillingOrderCreatedListener(
            ObjectMapper mapper,
            BillingProjectionService projectionService) {
        this.mapper = mapper;
        this.projectionService = projectionService;
    }

    @RabbitListener(queues = EventTopology.QUEUE)
    public void onMessage(Message message) throws IOException {
        EventEnvelope event =
                mapper.readValue(message.getBody(), EventEnvelope.class);

        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        if (!"order.created".equals(event.eventType())
                || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported event contract");
        }
        if (event.data() == null
                || !event.data().hasNonNull("orderId")
                || !event.data().hasNonNull("totalMinor")
                || !event.data().hasNonNull("currency")) {
            throw new IllegalArgumentException("Invalid event data");
        }

        String amqpMessageId = message.getMessageProperties().getMessageId();
        if (amqpMessageId != null
                && !amqpMessageId.equals(event.eventId())) {
            throw new IllegalArgumentException("Conflicting message IDs");
        }

        projectionService.applyOnce(event);
    }
}
~~~

In Spring AMQP, a listener container in **AUTO** acknowledge mode normally ACKs only after the listener method returns normally. If **applyOnce(...)** runs inside a database transaction via another Spring bean, the service transaction must **commit before the listener returns**. If it throws an exception, requeue/retry/dead-letter behavior depends on configuration; never assume invalid messages automatically enter a DLQ.

**Warning on poison messages:** unparseable JSON or a missing eventId will keep failing if infinitely requeued. Classify non-retryable errors, configure bounded retries, and use a dead-letter queue. Never generate a new eventId inside the consumer to “patch” a message missing its identifier, as doing so breaks deduplication.

### 7.1. Deduplicating with a unique constraint in the database

A consumer can hit this failure: DB write commits, RabbitMQ connection drops before ACK, and the broker redelivers the same event. Use a table storing processed events keyed by **consumer name + eventId**.

PostgreSQL example:

~~~sql
CREATE TABLE processed_event (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_order_projection (
    order_id TEXT PRIMARY KEY,
    total_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL
);
~~~

Example service receiving an event and updating the projection **inside the same database transaction**:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingProjectionService {
    private final JdbcTemplate jdbc;

    public BillingProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(EventEnvelope event) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_event (consumer_name, event_id)
                VALUES (?, ?)
                ON CONFLICT DO NOTHING
                """,
                "billing",
                UUID.fromString(event.eventId())
        );

        if (inserted == 0) {
            return; // Already processed this eventId for consumer billing
        }

        String orderId = event.data().get("orderId").asText();
        long totalMinor = event.data().get("totalMinor").asLong();
        String currency = event.data().get("currency").asText();

        jdbc.update(
                """
                INSERT INTO billing_order_projection
                    (order_id, total_minor, currency)
                VALUES (?, ?, ?)
                ON CONFLICT (order_id)
                DO UPDATE SET
                    total_minor = EXCLUDED.total_minor,
                    currency = EXCLUDED.currency
                """,
                orderId, totalMinor, currency
        );
    }
}
~~~

**Transaction guarantee:** if updating the projection fails, the **processed_event** row also rolls back. If the commit succeeds yet the ACK is lost, the redelivery sees **(billing, eventId)** already exists, skips side effects, and returns cleanly so the container can ACK.

This example uses PostgreSQL **ON CONFLICT** syntax; other databases need equivalent SQL. Production systems should also add strict data validation (numeric bounds, currency codes, valid UUID format for eventId), indexes, and handling for other eventTypes per contract.

### 7.2. Why does the key include both consumer_name and eventId?

An **order.created** event can reach both **Billing** and **Analytics** through two queues. Each group must process once independently. If a shared deduplication table used eventId alone, Billing processing first would cause Analytics to falsely treat the event as a duplicate.

~~~text
eventId = evt-001
  |
  +-- billing.queue   -> processed_event("billing", evt-001)
  +-- analytics.queue -> processed_event("analytics", evt-001)
~~~

Each business consumer defines its own idempotency scope. One event can validly be processed by many consumers, while **each consumer processes a given event at most once at its protected side-effect boundary**.

If the side effect calls an **external API** (such as a payment gateway outside the local database), the processed_event table transaction **cannot atomically wrap** the HTTP call. In such cases, use an idempotency key supported by the external API, an outbox for outbound requests, or reconciliation jobs.

## 8. Publisher retries and the transactional outbox

You cannot treat **RabbitTemplate.send(...) returning** as proof that an event reached every queue and was processed. In failure cases (dropped connection, timeout, crash), the publisher receives no clear outcome even though the broker may have already accepted the message.

**Transactional outbox** helps producers preserve the exact same eventId across publish retries:

~~~mermaid
flowchart TD
    U["Create order request"] --> TX["DB transaction"]
    TX --> O[("orders: O-1001")]
    TX --> OB[("outbox: eventId=evt-001<br/>immutable event_json")]
    OB --> D["Outbox dispatcher"]
    D --> RT["RabbitTemplate publish<br/>messageId=evt-001"]
    RT --> R[("RabbitMQ")]
    R -.->|"Confirm or timeout"| D
    D --> S["Mark SENT upon proper confirmation"]
~~~

Steps:

1. Within the **same database transaction**, write the business state change and insert **an outbox record** containing eventId, eventType, and envelope JSON.
2. After commit, the dispatcher reads pending outbox records and publishes via RabbitTemplate.
3. Upon receiving publisher confirm/return with a valid outcome, update the outbox status per policy.
4. If the dispatcher crashes after RabbitMQ accepts the message but before marking SENT, the dispatcher can republish the **exact same JSON with the original eventId**.
5. Consumers deduplicate using their idempotency key.

Outline:

~~~text
BEGIN DATABASE TRANSACTION
  INSERT/UPDATE orders ...
  INSERT INTO outbox(event_id, event_type, event_json, status)
       VALUES (createdEventId, 'order.created', savedJson, 'PENDING')
COMMIT

dispatcher:
  read outbox PENDING
  publish event_json with messageId = event_id
  verify confirm/return according to delivery policy
  mark SENT (or retry later with same event_id and event_json)
~~~

Outbox bridges the gap between DB commit and **reliable resendability**. It does not create *exactly-once delivery* by itself: duplicate publisher sends can still happen. The standard combination is **producer outbox + idempotent consumer**.

**Distinguish two deduplication layers:** a unique constraint on the **business transition** at the producer prevents generating two eventIds for one user action retried at the API boundary; meanwhile, the envelope's **eventId** lets consumers recognize the same event resent or redelivered. If a buggy producer creates two different events for the same action, eventId deduplication on the consumer will not see them as identical.

## 9. Designing correlationId and causationId for tracing

Suppose an order creation request triggers downstream events:

~~~mermaid
flowchart LR
    REQ["HTTP request<br/>correlationId=C-17"] --> A["order.created<br/>eventId=E-1"]
    A --> B["payment.requested<br/>eventId=E-2<br/>causationId=E-1"]
    B --> C["payment.completed<br/>eventId=E-3<br/>causationId=E-2"]
~~~

In this example:

- **eventId** changes across E-1, E-2, and E-3 because they are three distinct events.
- **correlationId=C-17** is propagated throughout to group them into one business flow.
- **causationId** of E-2 references E-1, and E-3's references E-2, reconstructing the immediate causal chain.

If the origin is a command without an eventId, define consistently that causationId references **commandId**; avoid mixing unstandardized ID formats within the same system.

**Tracing differs from business correlation:** W3C **traceparent** and span context support distributed observability across operations. Tracing systems may start new traces/spans or link contexts depending on async boundaries and sampling. Technical tracing does not replace a durably stored **eventId**. When using Spring's Micrometer Observation/Tracing, prefer compatible propagation mechanisms instead of generating random trace IDs on every retry.

## 10. Versioning: events outlive code

Messages can sit in queues, DLQs, or outboxes long before a consumer processes them. Whenever producers change data shapes, explicit versioning rules are needed.

Example **order.created** version 1:

~~~json
{
  "eventType": "order.created",
  "schemaVersion": 1,
  "data": {
    "orderId": "O-1001",
    "totalMinor": 259000,
    "currency": "VND"
  }
}
~~~

Version 2 adds an optional field:

~~~json
{
  "eventType": "order.created",
  "schemaVersion": 2,
  "data": {
    "orderId": "O-1001",
    "totalMinor": 259000,
    "currency": "VND",
    "promotionCode": "WELCOME"
  }
}
~~~

Adding optional fields can preserve compatibility with some consumers, yet never assume every consumer ignores unknown fields. Breaking changes such as altering the meaning of **totalMinor**, changing field types, or removing required fields need a clear upgrade strategy.

| Scenario | Approach to consider |
| --- | --- |
| Adding an optional field | Check whether consumers tolerate unknown fields; provide sensible defaults |
| Changing value meaning or units | Bump schema version or create a new eventType per contract |
| Consumer receives unsupported schemaVersion | Classify as contract error and route to DLQ/parking queue instead of infinite retries |
| Replaying old events | Consumers must still understand historical versions or run an upcaster/adapter |
| Incrementing aggregateVersion | Rely on source-managed sequence numbers, never solely on timestamps |

**An already-emitted eventId never changes just because serializer code was upgraded.** When replaying an existing event from an outbox, preserve the **stored body**. Only assign a new eventId when genuinely creating a new event to represent a distinct business occurrence.

## 11. Events passing through retries and dead-lettering

When a consumer fails, a message may be requeued, sent to a retry queue and back to the main queue, or dead-lettered to a DLQ. Identification rules must remain consistent:

| Step | eventId in envelope | Notes |
| --- | --- | --- |
| First publish | **E-1** | Created at origin |
| Publisher resends due to uncertain confirm | **E-1** | Do not invoke factory to create a new UUID |
| Consumer redelivery after lost ACK | **E-1** | deliveryTag may differ; redelivered is delivery metadata |
| Retry via dedicated retry queue | **E-1** | If application republishes, preserve body identity |
| DLQ receives failing message | **E-1** | Dead-letter metadata like x-death aids diagnostics, does not replace eventId |
| Replay same event from DLQ | **E-1** | Optionally add replayAttempt/replayedAt metadata; do not disguise as a new event |
| New related business occurrence | **E-2** | New eventId; may keep correlationId and record causationId |

In RabbitMQ, the **x-death** header can provide dead-letter reasons and history per broker rules. It is **not** an idempotency key; its structure evolves across dead-letter cycles. If a replay tool modifies messageId, **eventId inside the body** preserves event identity as long as tools respect the contract.

**Anti-pattern to avoid:** having a consumer infinitely requeue a permanently invalid message. Even with a stable eventId, the system still needs bounded retries, backoff, and a DLQ to avoid clogging queues. When a payload is manually repaired to recover corrupted data, document the audit trail and policy defining whether it remains the same logical event.

## 12. Ordering, uniqueness, and practical guarantees

**Random UUIDs do not express business order.** If events must be applied in the sequence of changes to an aggregate, use a source-managed **aggregateVersion** or equivalent business sequence number. Two events can have nearly identical timestamps, one publisher may lag, or multiple producers may send concurrently.

A consumer processing versions of **Order O-1001** should consider:

- **Version equals already-applied version:** likely a duplicate or redundant update; still check eventId.
- **Next expected version:** safe to apply if other invariants hold.
- **Gap in version:** an earlier event may be missing; trigger missing-data handling or wait/replay.
- **Older version:** do not overwrite newer state if projections require ordering.

Depending on business needs, you can partition queues by aggregateId and configure Single Active Consumer to reduce contention. Even SAC, however, does not automatically guarantee exactly-once or strict completion order across arbitrary failures and retries.

### Guarantee comparison table

| Goal | Relevant mechanism | Caveat to keep in mind |
| --- | --- | --- |
| Message published to broker | **Publisher confirms** | Confirm does not prove a consumer finished processing |
| Message routed to queue | **Exchange/binding + publisher returns/mandatory** | Returns only report unroutability in applicable cases |
| Message survives broker restart | **Durable queue + persistent message + suitable queue type** | Requires proper HA design and confirms |
| Consumer processes once despite redelivery | **eventId + dedupe atomically with side effects** | External non-DB side effects need their own idempotency |
| Events applied in business order | **aggregateVersion + routing/consumer policy** | Never rely on timestamps or UUIDs for ordering |
| Replayable after failure | **Outbox, DLQ, durable envelope storage** | Must preserve eventId and version contracts |

## 13. Observing and protecting information in envelopes

When logging publishes and consumes, include:

~~~text
eventId=e5b8a51a-... eventType=order.created schemaVersion=1
aggregateId=O-1001 correlationId=1bd738b6-...
queue=demo.billing.order-created attempt=2 outcome=duplicate_skipped
~~~

On the publisher, log eventId, eventType, target exchange/routing key, and confirm/return status. On the consumer, log eventId, queue, processing outcome / skipped-as-duplicate, error cause, and processing duration.

Operational practices:

1. **Structured logs** carrying eventId and correlationId to stitch together investigations.
2. **Never use per-message unique eventId as a metric label** in Prometheus/Micrometer: cardinality will explode unboundedly. Use bounded labels like eventType, queue, outcome, and service.
3. **Never place passwords, tokens, card numbers, or sensitive PII** in metadata for debugging convenience; enforce data minimization.
4. **Enforce message size limits** and control payloads; oversized payloads consume memory and degrade broker throughput.
5. **Validate eventId before business processing**; never patch invalid data by generating a fresh ID at the consumer.
6. **Monitor Ready/Unacked, DLQ depth, retry counts, confirms/returns**, and correlate logs via actual eventIds.

### Practical verification flow

In the steps below, **E-1** and **E-2** are shorthand for **two distinct valid UUIDs**. When running the PostgreSQL code above, pass eventIds formatted as UUIDs.

1. Create an **order.created** envelope with eventId **E-1** and publish it to the Billing queue. Confirm the listener processes it once.
2. Publish the **exact same envelope E-1 again**; the processed_event key prevents a second side effect.
3. Create another event **order.paid** for the same orderId with eventId **E-2**; the matching consumer processes it as a new event.
4. Make the listener throw an exception before ACK and observe redelivery. On retry, eventId remains **E-1**.
5. Verify the messageId property matches eventId in the body, schemaVersion is supported by the consumer, and logs include correlationId.
6. Test a message missing eventId or carrying an unsupported version; verify error policy routes it to a DLQ/parking queue and **does not** retry infinitely.
7. If using an outbox, simulate the dispatcher publishing successfully yet crashing before marking SENT; the next run must **keep the exact same eventId and event_json**.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using **orderId** instead of eventId | Distinct events for the same order look like duplicates | Assign a dedicated eventId per event |
| Generating a new UUID on every publish retry | One event is treated as multiple new events | Generate ID upfront, persist envelope, and reuse it |
| Relying on **deliveryTag** for deduplication | Tag is only meaningful within a channel/delivery | Use eventId in the body or equivalent contract |
| Assuming RabbitMQ auto-generates **messageId** | Null or uncontrolled duplicate messageIds | Publisher sets it explicitly per convention |
| Using **correlationId** as deduplication key | Distinct events in one workflow get wrongly skipped | Use correlation for tracing, eventId for dedupe |
| Writing processed_event **outside the transaction** updating business data | May mark processed even when side effects roll back | Persist dedupe marker and side effect atomically in the same DB transaction |
| Deduplicating across consumers with a single global key | Independent features block each other | Key by **consumer_name + eventId** |
| Retrying schema-invalid messages forever | Poison messages clog the queue | Validate, bound retries, and route to DLQ |
| Changing schema without versioning | Older consumers misread the contract | Version schemas and manage compatibility |
| Logging entire sensitive payloads | Data leaks and bloated logs | Log essential metadata, mask sensitive data |

## 15. Pre-deployment envelope design checklist

Answer each question clearly:

- Where is **eventId** generated, is it created once, and how is it durably persisted with the event?
- During **publisher retries**, are the exact same body and eventId reused?
- Do eventType, schemaVersion, source, occurredAt, and data have an explicit contract?
- When the same **aggregateId** emits multiple events, do they get distinct eventIds?
- Does the consumer use **(consumer_name, eventId)** or an equivalent idempotency scope?
- Which transaction protects business side effects; do external API calls need separate idempotency keys?
- Do publisher confirms/returns, retries, and dead-lettering preserve logical identity?
- How does the consumer handle **unknown schemaVersion** and missing eventId?
- Is **aggregateVersion** needed to protect business ordering?
- Can eventId/correlationId be searched across logs, traces, and broker info without exploding metric cardinality?

**Final principle:** a new business event gets a **new eventId**, while every **resend or redelivery of that same event** must preserve a **stable eventId**. The envelope provides a versionable data contract, RabbitTemplate and @RabbitListener transport and process it, and **transactional outbox + idempotent consumer** enable the system to withstand retries, timeouts, crashes, and redeliveries. This is the foundation for building reliable asynchronous flows in **Spring AMQP and RabbitMQ**.

### References

- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP – Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [CloudEvents – Specification](https://cloudevents.io/)
