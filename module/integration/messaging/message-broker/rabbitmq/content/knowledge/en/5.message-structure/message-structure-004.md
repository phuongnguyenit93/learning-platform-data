# `messageId`, `correlationId`, and Identifiers for Tracing

In a RabbitMQ system, an event may pass through a publisher, an exchange, queues, multiple consumers, a retry mechanism, and a dead-letter queue (DLQ). When a customer reports "I placed an order but never received an email," searching logs by timestamp alone is rarely enough to tell when the message was published, which queue it entered, whether it was redelivered, or which step failed. **Message-attached identifiers** tie those fragments together into an inspectable flow.

This lesson belongs to the **Message Structure** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. The focus is on `messageId`, `correlationId`, business identifiers, and trace context in **AMQP 0-9-1**; how to use them via **RabbitMQ Java Client** and **Spring AMQP**; and their role in publisher confirms, consumer acknowledgements, retries, DLQs, deduplication, and system observability. These attributes serve **information linking and diagnostics**—they do not automatically guarantee that a message is persisted, routed, or processed only once.

## 1. Why Are Multiple Types of Identifiers Needed?

Suppose `Order Service` emits an `order.created` event through RabbitMQ. `Notification Service` consumes the event to send an email, while `Analytics Service` records statistics. When notification fails, the event is retried or sent to a DLQ. At each point, the system needs to answer different questions:

| Question | Useful Identifier |
| --- | --- |
| Which transport message is this on the wire? | **`messageId`** |
| Which business event is this, even across republishes? | **`eventId`** or a stable business key |
| Which request does this reply belong to? | **`correlationId`** |
| Which operations belong to the same cross-service execution flow? | **`traceId`** and **`spanId`** in trace context |
| Which order or job is being referenced? | **`orderId`**, **`jobId`**, or domain business ID |
| On which channel did the broker deliver/redeliver this message? | **`deliveryTag`**, **`redelivered`** flag, and queue info |
| Which publish attempt is this publisher confirm acknowledging? | **publish sequence number** on the channel or client-side correlation object |

No single ID can cleanly substitute for all of these purposes. For example, `orderId` may appear across multiple events such as `order.created`, `order.paid`, and `order.cancelled`; meanwhile, `correlationId` may be shared by several messages belonging to the same request.

~~~mermaid
flowchart LR
    A["HTTP POST /orders<br/>traceId=T"] --> O["Order Service"]
    O -->|"eventId=E<br/>messageId=M1<br/>trace context=T"| X{"Exchange<br/>orders.events"}
    X --> Q1[("notification.q")]
    X --> Q2[("analytics.q")]
    Q1 --> N["Notification Service<br/>traceId=T"]
    Q2 --> S["Analytics Service<br/>traceId=T"]
    N -->|"Failure / dead-letter"| D[("notification.dlq<br/>eventId=E")]
~~~

The diagram shows the same **business event** delivered to two queues. Each consumer can create its own trace span while remaining linked to the trace context of the emit operation. A republish might receive a new `messageId` while preserving `eventId`; the exact rule must be defined by the application.

## 2. AMQP 0-9-1 Message Structure

A message delivered by RabbitMQ to a consumer is typically viewed in three groups of information:

1. **Body (payload):** business content, such as JSON describing an order.
2. **Message properties and headers:** publisher-set metadata, including `messageId`, `correlationId`, `replyTo`, `contentType`, `type`, `timestamp`, `deliveryMode`, and custom headers.
3. **Delivery envelope:** metadata for that specific delivery to the consumer, such as `exchange`, `routingKey`, `deliveryTag`, and `redeliver`/`redelivered`; these fields belong to the delivery rather than the business payload.

Illustrative example:

~~~text
AMQP BasicProperties
  messageId:     "msg-3d0e..."
  correlationId: "req-726b..."
  contentType:   "application/json"
  type:          "order.created"
  headers:
    traceparent: "00-<32 hex>-<16 hex>-01"
    schemaVersion: "1"

Body (JSON)
  {
    "eventId": "evt-f41a...",
    "orderId": "ORD-1001",
    "occurredAt": "2026-11-28T04:00:00Z"
  }

Delivery envelope (when received by consumer)
  exchange:    "orders.events"
  routingKey:  "order.created"
  deliveryTag: 42
  redelivered: false
~~~

`BasicProperties` is the term and API commonly seen in **RabbitMQ Java Client**. In Spring AMQP, the corresponding fields are represented by `MessageProperties`. Converting JSON into a Java object is a separate step; RabbitMQ does not automatically understand `eventId` or `orderId` inside the body.

### Does RabbitMQ Auto-Generate `messageId` or `correlationId`?

**There is no universal default where the broker assigns `messageId` and `correlationId` to every AMQP 0-9-1 message.** The publisher must set those fields or configure the application/framework to populate them per policy. A message can be validly published with both fields absent.

Furthermore, the broker **does not enforce uniqueness** on `messageId` and **does not automatically deduplicate** messages merely because two messages share the same ID. To use an ID for duplicate prevention, implement idempotency at the application layer or use a dedicated feature providing the required guarantees.

## 3. `messageId`: Identifying the Message

`messageId` is a standard AMQP 0-9-1 property for the sender to name a message. A common practice is assigning a UUID:

~~~text
messageId = "4c9f62c5-98a6-4c40-b5ef-c293a2d6cc77"
~~~

Standardize rules across the system:

- **Generate the ID before publishing**, and record it in publisher logs.
- **Explicit format:** UUID string, ULID, or another identifier meeting uniqueness requirements and header/property transport constraints.
- **Do not use PII or secrets** as `messageId`; prefer random or opaque values.
- **Define ID lifecycle expectations:** whether republishing the same event reuses `messageId` or creates a new one must be specified consistently.
- **Check ID presence before logging or relying on it**, especially when receiving messages from legacy apps or external systems.

### `messageId` and `eventId` Do Not Have to Be Identical

For example, an order-created event persisted in a transactional outbox:

~~~json
{
  "eventId": "evt-7f4c",
  "eventType": "order.created",
  "orderId": "ORD-1001",
  "schemaVersion": 1
}
~~~

`eventId` represents a **specific business event**. When an outbox relay resends because a publisher confirm was lost, it is still event `evt-7f4c`. The application may choose to keep the same `messageId` on retry or generate a new `messageId` for each broker publish attempt. In either approach, a **stable `eventId`** is usually the better key for consumers to avoid applying a business event twice.

If an architecture guarantees **every message is strictly one event** and keeps `messageId` constant across all republishes, `messageId` can be used for deduplication. However, that is a **system contract**, not a default RabbitMQ guarantee.

| Scenario | `eventId` | `messageId` |
| --- | --- | --- |
| First publish of event E | E | M1 |
| Broker redelivers same message due to lost ack | E | Usually still M1 |
| Application creates a new publish attempt to retry E | E | May be M1 or M2, per convention |
| A new business event for the same order | E2 | M3 |

**Note:** RabbitMQ may add/modify certain headers when dead-lettering; an application consuming from a DLQ and republishing may produce different metadata. Do not assume every path and tool preserves `messageId` without verifying.

## 4. `correlationId`: Relating Messages Together

`correlationId` is a publisher-set AMQP property indicating which request or workflow a message relates to. The most common use case is **request/reply**:

1. The client generates a **`requestId` R** and places it in the request's `correlationId`.
2. The client sets `replyTo` so the consumer knows where to send the response.
3. The consumer processes the request, then publishes the reply with `correlationId = R`.
4. The client reads the reply and matches `correlationId` against pending requests.

~~~mermaid
sequenceDiagram
    participant C as Pricing API (requester)
    participant R as RabbitMQ
    participant W as Pricing Worker (replier)
    C->>R: Request correlationId=R-123, replyTo=reply.q
    R->>W: Deliver request R-123
    W->>W: Calculate price
    W->>R: Reply correlationId=R-123
    R->>C: Deliver reply R-123
    C->>C: Match reply with pending request
~~~

If multiple concurrent requests share a reply queue, `correlationId` lets the requester distinguish responses. A reply arriving late after timeout will not necessarily still have a waiting request to receive the result.

### `correlationId` Is Not `traceId`

A `correlationId` can be used to **group logs** for a business flow, yet it does not fully replace distributed tracing standards. In an OpenTelemetry system, **`traceId`** identifies a trace and **`spanId`** identifies an individual operation within that trace; trace context also carries sampling information and parent–child relationships.

| Attribute | Primary Function | Typical Scope |
| --- | --- | --- |
| `messageId` | Identifies a message | Message or publish attempt per convention |
| `correlationId` | Pairs request/reply or groups related messages | An interaction/request |
| `eventId` | Identifies a business event for safe repeat handling | Event lifecycle |
| `traceId` | Links spans across services | A distributed trace |
| `spanId` | Identifies an individual span | One operation within a trace |
| `orderId` / `jobId` | Points to a domain business entity | Order/job lifecycle |

Not every system needs all six fields. However, collapsing all of them into a single `id` string makes failure analysis and duplicate control ambiguous.

## 5. `traceId`, `spanId`, and W3C Trace Context

In distributed tracing, an HTTP request may create a span at the API Gateway, then continue through `Order Service`, the RabbitMQ publisher, and consumers. When **trace context is propagated**, observability tools can stitch these operations into a single journey.

A standard way to propagate context is the **W3C Trace Context** headers:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate:  <optional, if present>
~~~

In `traceparent`, the 32-hex-character part is the **trace ID** and the 16-hex-character part is the **parent span ID**; the trailing part holds flags. Values must be generated by the actual tracing system. **Do not hardcode a static `traceparent` into production messages**, as doing so merges unrelated requests into one bogus trace.

In RabbitMQ AMQP 0-9-1, these values are typically carried via the message's **application headers**. The publisher uses a tracing SDK or instrumentation to **inject** the current context, and the consumer **extracts** it from the received message to start a processing span. Do not fabricate a fake `traceId` and assume you have full distributed tracing.

### When One Event Has Multiple Consumers

When an exchange routes to multiple queues, each consumer is an independent processing branch. The tracing system may represent the relationship via parent/child spans or **span links** depending on instrumentation and workload semantics; the key is that metadata must be **transmitted with the message** and the consumer must create a span in the right context. When traces break at the consume step, inspect instrumentation and header propagation before blaming RabbitMQ routing.

**Security:** never place access tokens, session IDs, emails, phone numbers, or sensitive information into `correlationId`, `messageId`, or trace headers. These IDs frequently appear in logs, dashboards, DLQs, and external observability systems.

## 6. Java Client Example: Attaching IDs on Publish

Example using **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Assume exchange **`orders.events`** already exists in the connection's vhost. This snippet illustrates a publisher that can reuse a connection/channel in an appropriate scope; required imports are listed in full.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public class IdentifiedEventPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // In practice, eventId should come from the persisted event/outbox.
        String eventId = UUID.randomUUID().toString();
        String messageId = UUID.randomUUID().toString();
        String orderId = "ORD-1001";
        String traceparent = System.getenv("TRACEPARENT"); // May be absent

        Map<String, Object> headers = new HashMap<>();
        headers.put("schemaVersion", 1);
        headers.put("eventId", eventId);
        if (traceparent != null && !traceparent.isBlank()) {
            // Propagation demo only: tracing SDK should inject a valid value.
            headers.put("traceparent", traceparent);
        }

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
            .messageId(messageId)
            .correlationId(orderId)  // Illustrative convention grouping by order
            .type("order.created")
            .contentType("application/json")
            .contentEncoding("utf-8")
            .timestamp(Date.from(Instant.now()))
            .deliveryMode(2)         // Persistent message (requires matching queue)
            .headers(headers)
            .build();

        String json = "{\"eventId\":\"" + eventId + "\","
            + "\"orderId\":\"" + orderId + "\"}";
        byte[] body = json.getBytes(StandardCharsets.UTF_8);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicPublish(
                "orders.events", "order.created", properties, body
            );
            System.out.printf(
                "published messageId=%s eventId=%s orderId=%s%n",
                messageId, eventId, orderId
            );
        }
    }
}
~~~

**Points to distinguish:**

- `messageId` and `correlationId` in `BasicProperties` are **AMQP metadata**, not the exchange name or routing key.
- Header `eventId` can help middleware or logging without decoding the body. If present in both body and header, keep them consistent.
- `correlationId(orderId)` here is merely an **illustrative convention linking messages about the same order**. In request/reply systems, `correlationId` is typically set to the **`requestId`** rather than an order ID.
- `deliveryMode(2)` marks a persistent message but **does not guarantee safe persistence by itself** without proper queue configuration and publisher confirms.
- The snippet **does not enable publisher confirms yet**; `basicPublish` returning does not mean the consumer processed it or the broker durably confirmed it. The lesson on publisher confirms covers that aspect.

In real applications, generate the ID when recording the event (for example, in a **transactional outbox**) and pass that ID to publish. If every retry generates a new `eventId`, the consumer cannot recognize it as the same event.

## 7. Java Client Example: Reading IDs at the Consumer

To read metadata of a delivery, a `DeliverCallback` accesses `Delivery.getProperties()` and `Delivery.getEnvelope()`. Example:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

// Assume channel was created from a connection to the right vhost.
boolean autoAck = false;
DeliverCallback callback = (consumerTag, delivery) -> {
    String messageId = delivery.getProperties().getMessageId();
    String correlationId = delivery.getProperties().getCorrelationId();
    Object eventId = delivery.getProperties().getHeaders() == null
        ? null : delivery.getProperties().getHeaders().get("eventId");
    Object traceparent = delivery.getProperties().getHeaders() == null
        ? null : delivery.getProperties().getHeaders().get("traceparent");
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();

    try {
        System.out.printf(
            "messageId=%s correlationId=%s eventId=%s traceparent=%s redelivered=%s%n",
            messageId, correlationId, eventId,
            traceparent, delivery.getEnvelope().isRedeliver()
        );

        // Business processing + idempotency check here.
        processBusiness(delivery.getBody()); // Pseudocode: implement yourself
        channel.basicAck(deliveryTag, false);
    } catch (Exception ex) {
        // Illustrative example: avoid immediate requeue to prevent infinite retries.
        // Requires proper DLX/DLQ configuration or a bounded retry strategy.
        channel.basicNack(deliveryTag, false, false);
    }
};
channel.basicConsume("orders.notification", autoAck, callback, tag -> {});
~~~

**Illustrative consumer pattern:** `processBusiness` is a business method you define yourself. For production, ensure ack/nack and thread/channel handling comply with your library, and properly control exceptions, retries, and DLQs. Specifically, without an appropriate DLX, `basicNack(..., requeue=false)` may discard the message.

`deliveryTag` is meaningful only **within one channel and one delivery**. If the connection/channel reopens or the message is redelivered, `deliveryTag` may differ; **never use `deliveryTag` as an idempotency key**. The `redelivered` flag aids diagnostics but is insufficient to determine whether business side effects already occurred.

## 8. Spring AMQP: Setting and Reading Message Properties

In Spring AMQP, `RabbitTemplate` lets you pass a `MessagePostProcessor` to attach properties prior to publishing:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import java.util.UUID;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(String orderId, String eventId) {
        String messageId = UUID.randomUUID().toString();
        rabbitTemplate.convertAndSend(
            "orders.events",
            "order.created",
            orderId,
            message -> {
                var properties = message.getMessageProperties();
                properties.setMessageId(messageId);
                properties.setCorrelationId(orderId);
                properties.setType("order.created");
                properties.setHeader("eventId", eventId);
                properties.setHeader("schemaVersion", 1);
                // Tracing SDK can inject traceparent/tracestate here.
                return message;
            }
        );
    }
}
~~~

The example uses a string payload `orderId` for brevity. For JSON messages, configure an appropriate converter and schema/version instead of relying on consumers to guess byte array types. `RabbitTemplate` does not automatically generate a retry-stable `eventId` for you.

The consumer reads metadata using `org.springframework.amqp.core.Message`:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventConsumer {
    @RabbitListener(queues = "orders.notification")
    public void handle(Message message) {
        MessageProperties p = message.getMessageProperties();
        String messageId = p.getMessageId();
        String correlationId = p.getCorrelationId();
        Object eventId = p.getHeaders().get("eventId");
        Object traceparent = p.getHeaders().get("traceparent");

        System.out.printf(
            "messageId=%s correlationId=%s eventId=%s traceparent=%s%n",
            messageId, correlationId, eventId, traceparent
        );
        // Validate IDs, check idempotency, then process business logic.
        // Throw an exception if processing fails so the container handles it per policy.
    }
}
~~~

In a listener container configured with acknowledgement mode **AUTO**, Spring AMQP normally acks after the listener completes successfully; if the listener throws an exception, retry/reject/requeue behavior depends on configuration. **Logging `messageId` or `correlationId` does not replace consumer acknowledgement.**

### Spring `CorrelationData` Differs from AMQP `correlationId`

Despite similar names, they operate at two different levels:

- **`MessageProperties.correlationId`:** a property transmitted **inside the AMQP message**, typically used to pair request/reply or link a business flow.
- **Spring AMQP `CorrelationData`:** a **publisher-side** object helping the application match publisher confirm results (and optionally return info) to a publish attempt; it is not automatically the `correlationId` field in AMQP `BasicProperties`.

Example when correlated publisher confirms are enabled on `RabbitTemplate`:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import java.util.UUID;

String publishAttemptId = UUID.randomUUID().toString();
CorrelationData data = new CorrelationData(publishAttemptId);

rabbitTemplate.convertAndSend(
    "orders.events", "order.created", "ORD-1001", data
);

// Depending on Spring AMQP version, use CorrelationData's callback/future
// to receive the publisher confirm and match it with publishAttemptId.
~~~

`publishAttemptId` tracks a single **publish attempt**. If a given application uses the same string for `messageId`/`correlationId`, that is an **explicit convention**, not something the framework always synchronizes automatically.

## 9. Request/Reply: Correlating Responses to the Right Request

At the AMQP 0-9-1 level, the standard RPC pattern has the publisher set both `replyTo` and `correlationId`. The consumer replies to the `replyTo` destination and **copies `correlationId` from request to reply**.

~~~java
// Request publisher (illustrating BasicProperties):
String requestId = UUID.randomUUID().toString();
AMQP.BasicProperties requestProps = new AMQP.BasicProperties.Builder()
    .messageId(UUID.randomUUID().toString())
    .correlationId(requestId)
    .replyTo("pricing.reply.q")
    .build();

channel.basicPublish(
    "pricing.requests", "calculate.price",
    requestProps, requestBody
);

// Replier side, after processing the request:
AMQP.BasicProperties replyProps = new AMQP.BasicProperties.Builder()
    .messageId(UUID.randomUUID().toString())
    .correlationId(request.getProperties().getCorrelationId())
    .build();
channel.basicPublish(
    "", request.getProperties().getReplyTo(),
    replyProps, replyBody
);
~~~

This snippet is a **core example**: `request`, `requestBody`, `replyBody`, and `channel` are supplied by the application program; reply queue `pricing.reply.q` must exist and the route must be valid. Production code must handle expired requests, late replies, nonexistent queues, reply publish permissions, retries, and idempotency.

Another approach is RabbitMQ's **direct reply-to** (commonly named `amq.rabbitmq.reply-to`), which avoids creating a standard application-managed reply queue. This option has specific characteristics and limitations; request and reply correlation must still be handled at the application/framework level.

**Spring AMQP** provides `RabbitTemplate.convertSendAndReceive(...)` to support request/reply, managing correlation/reply setup in a way compatible with its version and configuration. When using this API, avoid arbitrarily overwriting the template-managed correlation ID, as doing so can break reply matching.

## 10. Tracing Message Flows in Logs

Good logs help answer: **which message**, **which event**, **which step**, **which trace**, and **what outcome**. Structured logging helps:

~~~json
{
  "timestamp": "2026-11-28T04:10:15Z",
  "service": "notification-service",
  "operation": "consume.order-created",
  "vhost": "orders-prod",
  "queue": "orders.notification",
  "messageId": "msg-6b42",
  "eventId": "evt-7f4c",
  "correlationId": "req-726b",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "orderId": "ORD-1001",
  "attempt": 2,
  "result": "retry-scheduled"
}
~~~

This is an **example application log format**, not a log structure automatically emitted by RabbitMQ. The `attempt` field must be tracked/maintained by your retry system; do not infer it accurately from the `redelivered` flag or a `deliveryTag`.

### Key Points to Record

| Processing Point | What to Log or Measure |
| --- | --- |
| Publisher prepares message | `eventId`, `messageId`, event type, exchange, routing key, vhost |
| Broker confirm/return | Confirm/return outcome, corresponding publish attempt ID |
| Consumer receives message | Queue, `messageId`, `eventId`, `correlationId`, trace context, receive time |
| Consumer finishes processing | Processing duration, success/failure, IDs, schema version |
| Retry | Stable ID, app-managed attempt count, classified error, next retry time |
| DLQ | Original queue, dead-letter reason if present, dead-letter count, IDs for investigation |
| Manual replay | Original ID and replay ID, operator/workflow, outcome |

To investigate across multiple deployments, also record **service name**, **environment**, **version/build**, **vhost**, **queue**, **exchange**, and **routing key**. A queue named `orders.notification` may exist in multiple vhosts; recording only the queue name is insufficient.

### Do Not Assign Full Business Semantics to Broker Logs

RabbitMQ knows exchanges, queues, message properties, and deliveries, yet **does not inherently know** "the order is paid," "the email was sent," or "this event is a business duplicate." Those conclusions must come from consumers, databases, tracing systems, and defined data contracts.

## 11. Tracing Across Retries, DLQ, and Republish

A message may follow this sequence:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant E as orders.events
    participant Q as notification.q
    participant C as Consumer
    participant D as notification.dlq
    P->>E: Publish eventId=E1, messageId=M1
    E->>Q: Route E1
    Q->>C: Deliver E1 (attempt 1)
    C-->>Q: Nack per retry policy
    Q->>C: May redeliver E1
    C-->>Q: Reject/dead-letter after limit
    Q->>D: Dead-letter E1
    Note over D: Inspect IDs and root cause before replay
~~~

When RabbitMQ dead-letters a message, some metadata may change and headers such as `x-death` may be added/updated to record dead-letter history. This header aids investigation, but **should not be treated as a universal business retry counter for all retry mechanisms**: retries implemented by publishing new messages, TTL+DLX, or topology changes can behave differently.

If a tool reads from a DLQ and republishes the event to the original exchange:

- Keep the **original `eventId`** when still processing the same business event.
- Keep or regenerate `messageId` per convention; if generating a new one, log both **`originalMessageId`** and **`replayMessageId`** to link the two transport deliveries.
- Record the replay reason and attempt count; verify idempotency and schema version.
- Do not assume an old request/reply `correlationId` still has a waiting requester. The original request may already have timed out.
- Create a new tracing span or appropriate span link for your observability system rather than endlessly stretching an already finished trace.

When choosing **quorum queues** or competing consumers, these identifiers become even more valuable because messages may be redelivered after node failures, lost connections, or consumer crashes. Increasing queue durability **does not remove the need for idempotency**.

## 12. Identifiers and Duplicate Handling (Idempotency)

RabbitMQ is typically used with an **at-least-once delivery** model when publishers and consumers apply confirms and acknowledgements properly. A message can arrive multiple times—for example, when a consumer commits data successfully but loses its connection before acking.

If a consumer merely checks `messageId` and then calls a payment service before recording the check, two concurrent deliveries can still execute the same business operation. **Combine ID checking with data updates atomically**, or use locks/constraints appropriate to the business operation.

Example processed-events tracking table in PostgreSQL:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

For a consumer modifying data **within the same database**, execute in one transaction:

1. Attempt to `INSERT` `(consumer_name, event_id)` guarded by a unique constraint.
2. If the pair already exists, treat the event as already processed per contract and skip duplicate side effects.
3. If the insert succeeds, apply business changes **in the same transaction**.
4. Commit the transaction, and only then ack the message.

Example PostgreSQL idempotency statement:

~~~sql
INSERT INTO processed_events (consumer_name, event_id)
VALUES ('inventory-reserver', 'evt-7f4c')
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

If a row is returned, the application owns the new processing attempt; if not, the event is already recorded as processed. **Never commit the `processed_events` record separately before business work succeeds**: doing so can cause subsequent retries to skip incomplete work. When tasks send emails, call HTTP APIs, or process payments outside a database transaction, design idempotency keys on the target service, use an outbox, or build appropriate compensating workflows.

**Key selection:** an `eventId` stable per business event is usually better than `deliveryTag` and often better than `messageId`. Including `consumer_name` in the key allows independent functions (notification, analytics, inventory) to process the same event for their own purposes.

## 13. Do Identifiers Affect Publisher Confirms and Consumer Acks?

The three mechanisms have distinct scopes:

| Mechanism | Related ID | What Does It Actually Confirm? |
| --- | --- | --- |
| **Publisher confirm** | Sequence number on publishing channel; or Spring-managed `CorrelationData` | Broker confirmed the publish operation per confirm semantics |
| **Consumer acknowledgement** | `deliveryTag` on consumer channel | Consumer informed broker the delivery was handled per app policy |
| **`messageId`/`correlationId`/`eventId`/`traceId`** | Application-managed properties or payload data | Identifies, pairs flows, traces, and guards against duplicates |

`deliveryTag` is scoped to **the consumer's channel**, not a global message ID. `publish sequence number` is scoped to **the publisher's channel**, not `messageId`. A confirm sequence number cannot be used to ack a consumer delivery.

If a publisher times out waiting for confirm, the publish outcome may be **indeterminate**: the broker may have received it while the confirm arrived late or connection dropped. When republishing, preserve `eventId` and design idempotently. When a consumer acks after saving business state but the ack is lost, the message may be redelivered; IDs help detect the repeat processing.

## 14. Which Fields Should a Data Contract Specify?

A practical proposal for events sent through RabbitMQ:

| Field | Recommended Location | Meaning / Rule |
| --- | --- | --- |
| `messageId` | AMQP message property | Set by publisher; define stability across retries |
| `eventId` | Body; optionally repeated in header | Immutable ID of a business event |
| `eventType` | Body or `type` property | Such as `order.created` |
| `schemaVersion` | Body/header | Helps consumers handle schema changes |
| `occurredAt` | Body | Timestamp when business event occurred |
| `orderId`/`jobId` | Body | ID of the domain business entity |
| `correlationId` | AMQP property when needed | Pairs request/reply or links a chain of work |
| `traceparent`/`tracestate` | AMQP headers | Tracing context to continue trace/span |
| `causationId` | Body/header if designed | ID of the event/command that caused the current event |

**`correlationId` and `causationId` are distinct:** correlation groups multiple operations belonging to an interaction; causation describes an "A caused B" relationship. They can coincide in specific cases, but they are not synonymous.

Example event body:

~~~json
{
  "eventId": "evt-7f4c",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:00:00Z",
  "orderId": "ORD-1001",
  "customerReference": "CUST-0042"
}
~~~

Do not dump all order data or customer profiles into every message automatically. Minimize payloads and metadata, and limit sensitive data in headers since they may be stored or exported to multiple observability systems.

## 15. Common Issues and How to Investigate

| Symptom | Common Cause | How to Check or Fix |
| --- | --- | --- |
| Consumer logs lack `messageId` | Publisher did not set property; converter dropped metadata | Check `BasicProperties`/Spring `MessageProperties`; handle missing field |
| One event has multiple `messageId`s | Retry/republish created a new publish attempt | Inspect stable `eventId` and ID-generation policy |
| Reply arrives but matches no request | Reply missing or altered `correlationId`; requester timed out | Check `replyTo`, correlation logic, and request lifecycle |
| Publisher gets confirm yet consumer never processes | Unrouted message, queue backlog, or consumer failure | Check bindings, mandatory/returns, queues, and consumers |
| Trace breaks at RabbitMQ | Missing `traceparent` inject/extract or instrumentation | Check headers and span context at publisher/consumer |
| Consumer produces side effects twice | Redelivery, retries, and lack of idempotency | Use stable `eventId`, unique constraints/business locks |
| Logs confused with another environment | Logged only queue name, missing vhost/cluster | Log broker/vhost/queue/exchange and app version |
| DLQ replay cannot be linked to original logs | ID replaced without recording original ID | Record `originalMessageId`/`eventId` and replay audit trail |
| Personal data exposed in dashboards | Used email/phone as correlation ID | Switch to opaque IDs, filter, and limit log retention |

### Workflow to Investigate a Failed Message

1. Find **`eventId`** or **`messageId`** from producer logs or the outbox database.
2. Identify exchange, routing key, vhost, and publish timestamp; check publisher confirm and publisher return if available.
3. Cross-reference queue, backlog, delivery timestamp, and consumer logs using the same ID.
4. Determine whether it was acked, nacked/requeued, retried, or sent to DLQ; read error reason and dead-letter history if present.
5. If `traceId` exists, open the trace to see which step was slow/failed; remember some spans may be missing if propagation was not configured.
6. If replay is needed, verify the event was not already applied in business state or that the consumer has idempotency, and log the replay decision.

## 16. Mini-Lab: Tracing Two Messages for the Same Event

**Goal:** distinguish a stable event ID from the message ID of each publish attempt.

1. Create an `order.created` event with `eventId = E-1001`, `orderId = ORD-1001`.
2. Publish a message with `messageId = M-1`, `correlationId = REQ-9`, and body containing `eventId = E-1001`.
3. Deliberately simulate a publisher failing to receive confirm (in a lab environment) and republish the **same event** with `messageId = M-2`, `eventId = E-1001`.
4. Have the consumer log `messageId`, `correlationId`, and `eventId`, and process using unique key `(consumer_name, eventId)`.
5. Observe: two transport messages may differ in `messageId`, yet the consumer applies event `E-1001` only once if idempotency works properly.
6. Test request/reply with two distinct `correlationId` values and send replies out of order; verify the requester still matches each reply properly.
7. If tracing is available, enable instrumentation and verify `traceparent` appears in headers and the consumer creates a processing span.

**Never simulate failures in production.** Perform this in a separate lab vhost to avoid impacting real business queues.

## 17. Self-Assessment Questions

1. Does RabbitMQ require every publisher to send `messageId`? Does the broker automatically drop messages with duplicate `messageId`?
2. A business event is republished three times. Which ID should remain constant so consumers process idempotently? Why?
3. How do `correlationId` and `replyTo` work together in RPC over RabbitMQ? What happens if a reply arrives after timeout?
4. Why is `deliveryTag` unsuitable as a global identifier or deduplication key?
5. Is `CorrelationData` in Spring AMQP always equivalent to the message's `correlationId` property?
6. `traceId` appears in publisher logs but is missing at the consumer: what steps should you check?
7. When a message enters a DLQ and is later republished, which IDs should be preserved and logged to trace its origin?
8. If a consumer successfully inserts into `processed_events` but the business operation fails, is the idempotency design correct? How must the transaction be adjusted?

### Key Takeaways

**`messageId` identifies a message, `correlationId` links related messages or pairs request/reply, `eventId` identifies a business event, and `traceId`/`spanId` support distributed tracing.** RabbitMQ AMQP 0-9-1 carries them in message properties, application headers, and the body; applications must set, propagate, and interpret them consistently. These IDs help diagnose failures, handle retries/DLQs, and implement idempotency, but do not replace publisher confirms, consumer acknowledgements, routing guarantees, queue policies, or infrastructure observability and security.
