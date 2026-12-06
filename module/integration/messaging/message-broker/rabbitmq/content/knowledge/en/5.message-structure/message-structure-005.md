# `replyTo`, `timestamp`, `type`, and Contextual Properties in RabbitMQ

## 1. Lesson Objectives and Scenario

In the **Message Structure** chapter, you learned that a RabbitMQ message is more than just a payload. Beyond business content, publishers can send **message properties** and **headers** to help receiving applications understand the message, link processing steps, and reply to the right request.

This lesson focuses on three AMQP 0-9-1 properties:

- **`replyTo`**: the logical address where the sender expects to receive a reply, commonly used in the *request/reply* (RPC) pattern.
- **`timestamp`**: the timestamp attached to the message by the publisher; you must standardize what moment it represents.
- **`type`**: a message/event type label helping the consumer choose how to decode and handle it.

At the same time, you will apply contextual properties such as **`correlationId`**, **`messageId`**, **`appId`**, **`headers`**, **`contentType`**, and **`contentEncoding`** to build asynchronous flows across exchanges, queues, bindings, and routing in Java or Spring AMQP.

After this lesson, you will be able to:

1. Distinguish payload, message properties, application headers, and delivery envelope.
2. Explain the `replyTo` + `correlationId` flow to match responses to the right requests.
3. Explain the origin, resolution, and limitations of `timestamp`.
4. Name `type` stably for events, commands, and responses, and manage schema versions.
5. Design metadata for tracing, idempotency, retries, dead-lettering, and security.
6. Read and write properties in RabbitMQ Java client and Spring AMQP.

**Running example:** `Order Service` emits `order.created.v1`; `Billing Service` consumes it to prepare an invoice. When an application genuinely needs to **ask and receive an answer**—for instance querying invoice status—it can use request/reply with `replyTo` and `correlationId`. Event flows and request/reply flows have distinct characteristics.

> Scope is **AMQP 0-9-1**, commonly used with RabbitMQ Java client and Spring AMQP. AMQP 1.0, MQTT, STOMP, and RabbitMQ Stream Protocol represent metadata differently.

## 2. What Parts Make Up a Message?

Suppose a publisher sends JSON containing:

```json
{
  "orderId": "ORD-2026-1042",
  "totalAmount": 125000,
  "currency": "VND"
}
```

The JSON fields above are the **business payload**. The publisher can also attach:

```text
AMQP BasicProperties
  contentType:     application/json
  contentEncoding: utf-8
  type:            order.created.v1
  messageId:       evt-7d2f...
  correlationId:   flow-91ac...
  timestamp:       2026-11-28T04:00:00Z (transmitted as AMQP timestamp)
  appId:           order-service
  headers:
    traceparent:       00-<trace-id>-<span-id>-01
    schema-version:    1
    causation-id:      cmd-31...
```

At the broker side, transport details such as **exchange**, **routing key**, **delivery tag**, and the **redelivered** flag occupy a different position from payload and properties:

```mermaid
flowchart LR
    P["Publisher"] -->|"exchange + routing key"| X["Exchange"]
    X -->|"binding selects queue"| Q["Queue"]
    Q -->|"delivery envelope<br/>+ BasicProperties + body"| C["Consumer"]
    subgraph MSG["An AMQP Message"]
      H["BasicProperties<br/>type, replyTo, timestamp,<br/>correlationId, messageId..."]
      A["Application headers<br/>traceparent, schema-version..."]
      B["Body bytes<br/>JSON / Protobuf / text..."]
    end
    P -. "attached before publish" .-> MSG
```

| Component | Where Does It Live? | Who Decides It? | What Is It Used For? |
| --- | --- | --- | --- |
| **Body** | Message byte array | Publisher | Carries business data |
| **BasicProperties** | AMQP 0-9-1 content header | Primarily publisher | Describes content, message type, correlation, and timestamp |
| **Application headers** | Field table in `BasicProperties.headers` | Application; certain fields added by broker | Tracing, schema version, custom context |
| **Exchange + routing key** | `basic.publish` parameters; present in delivery envelope on receipt | Chosen by publisher, routed by broker | Determines which queues receive the message |
| **Delivery tag, redelivered, consumer tag** | Delivery envelope / delivery event | Broker | Ack/nack the right delivery, detect redelivery |

**Important distinction:** `BasicProperties.type` **does not replace the routing key**. With direct/topic exchanges, the broker routes by **exchange, routing key, and bindings**; setting `type=order.created.v1` does not automatically create bindings or queues. With headers exchanges, keys inside the **headers table** can be used for routing if bindings are configured accordingly.

## 3. Table of Commonly Used Properties

AMQP 0-9-1 defines `BasicProperties` with many optional fields. The Java client represents them with `AMQP.BasicProperties`; Spring AMQP provides `org.springframework.amqp.core.MessageProperties`.

| Property | Typical Role | Key Takeaways |
| --- | --- | --- |
| `replyTo` | Destination to receive response | **Hint only**; RabbitMQ does not generate responses automatically |
| `correlationId` | Pairs request ↔ response or links workflow steps | Publisher and responder must agree on preserving the value |
| `timestamp` | Timestamp attached by producer | Broker does not set or guarantee application clocks by default |
| `type` | Event/command/response type name | Application semantics; does not automatically route across exchanges |
| `messageId` | Identifies a specific message/event | RabbitMQ does not automatically deduplicate based on this field alone |
| `appId` | Source application name for observability | Not proof of authenticated identity |
| `headers` | Extensible fields: trace, schema, tenant, causation | Needs a clear contract, bounded size, and security |
| `contentType` | Body format, e.g., `application/json` | Helps consumer select the right decoder |
| `contentEncoding` | Describes body encoding | Has no automatic transformation effect on arbitrary payloads |
| `deliveryMode` | `1` transient, `2` persistent | Related to durability; does not replace publisher confirms/acks |
| `expiration` | Per-message TTL as a millisecond string | Not a timestamp and not a processing SLA |
| `priority` | Message priority | Effective only per supporting queue capabilities/configuration |
| `userId` | AMQP user identifier property | Subject to broker-side checks per protocol/config; does not replace ACLs |

Beyond standard fields, custom metadata can go into **headers**. Avoid stuffing large business data into headers because they are also transmitted in frames and consume broker resources.

## 4. `replyTo`: Where Does the Sender Want the Reply?

### 4.1. Request/Reply Pattern

For a standard `order.created` event, the publisher simply broadcasts an occurrence; no per-message response is expected. However, an internal API might ask: "Has the invoice for this order been issued yet?" and expect an answer.

In that case, the requester sends a request to the responder's queue and sets:

- `replyTo` = name of the response queue prepared by the requester.
- `correlationId` = unique request ID among pending requests.
- `type` = request type, e.g., `invoice.status.query.v1`.
- `timestamp` = timestamp per application convention.

The responder receives the request, processes it, and then **explicitly publishes** the response to the address in `replyTo`, **copying `correlationId` from the request** onto the response.

```mermaid
sequenceDiagram
    participant R as Requester
    participant B as RabbitMQ
    participant S as Responder
    R->>B: Declare temporary reply queue
    R->>B: basic.consume(reply queue)
    R->>B: Publish request to invoice.query.q<br/>replyTo=amq.gen-...<br/>correlationId=req-842
    B->>S: Deliver request
    S->>S: Look up invoice status
    S->>B: Publish response to replyTo<br/>correlationId=req-842
    S->>B: Ack request after safe processing
    B->>R: Deliver response
    R->>R: Match req-842 with pending request
    R->>B: Ack response
```

**The broker does not inspect `replyTo` to reply automatically.** The responder must read this property and issue a new publish. **Nor does the broker match `correlationId` to resolve a future**: that is handled by an RPC library (if used) or requester code.

### 4.2. Rules for Handling `replyTo` Safely

1. The requester must **prepare the reply destination and consumer before publishing** to reduce the risk of a response arriving before anyone is listening.
2. The responder must validate that `replyTo` exists and is permitted by the contract. Do not blindly publish to arbitrary out-of-scope queues just because a request named that queue.
3. The responder preserves `correlationId`; the requester completes a pending request only if the ID matches.
4. Set a **timeout** per request; handle late or duplicate responses. A timeout **does not mean the responder did not process the request**.
5. When high reliability is required, build durable result mechanisms, idempotency, publisher confirms, and proper acks; temporary reply queues can vanish if the requester disconnects.

### 4.3. Regular Reply Queue vs. RabbitMQ Direct Reply-to

There are two common options:

| Reply Approach | Characteristics | Best Suited For |
| --- | --- | --- |
| **Real reply queue** | Requester creates a queue (possibly server-named, exclusive, auto-delete), consumes responses, puts its name in `replyTo` | Easy to observe in labs; requires managing queue lifecycle |
| **RabbitMQ Direct Reply-to** | Fast-reply optimization using special address `amq.rabbitmq.reply-to`, avoiding regular reply queue creation | Short-lived, high-throughput RPC where losing a reply on requester disconnect is acceptable |

**Direct Reply-to** has specific requirements, including consuming with **automatic acknowledgement**, and is tied to the requester's active connection/session. Replies have **at-most-once** delivery characteristics and are not persisted for a requester to reconnect and retrieve later. With Spring AMQP, `RabbitTemplate` can manage Direct Reply-to and reply correlation on your behalf.

**Do not assume every RPC should use Direct Reply-to.** When results are critical and must survive disconnects, replying to a durable queue or using an explicit result event pattern may be more suitable.

## 5. How Do `correlationId`, `messageId`, and `causation-id` Differ?

Three types of IDs are frequently mixed up:

| Identifier | Answers the Question | Typical Lifecycle |
| --- | --- | --- |
| **`messageId`** | "Which specific message/event is this?" | Each emitted event gets a stable ID; used for business deduplication |
| **`correlationId`** | "Which request/workflow does this message belong to?" | Kept consistent across request and response or within a business flow |
| **`causation-id`** (custom header) | "Which message directly triggered this message?" | Points to the `messageId` of the cause that produced the next event |

Example:

```text
HTTP checkout request             correlationId = flow-100
  └─ order.created.v1             messageId     = evt-001
                                  correlationId = flow-100
      └─ invoice.created.v1       messageId     = evt-002
                                  correlationId = flow-100
                                  causation-id  = evt-001
```

If a publisher loses its connection after sending but before receiving a publisher confirm, the application may need to republish **the same event**. To let the consumer deduplicate, **preserve the same `messageId` or `eventId`** on resends rather than generating a new ID on every retry.

**The broker does not guarantee exactly-once delivery by `messageId` or `correlationId`.** Consumers need a deduplication table/unique constraint and proper transactions if business effects must never execute twice.

## 6. `timestamp`: Which Time Is It and How Reliable Is It?

`timestamp` is a standard property of `BasicProperties`. In RabbitMQ Java client, the publisher can set it via `java.util.Date`:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .timestamp(new java.util.Date())
        .build();
```

In AMQP 0-9-1, `timestamp` is encoded on the wire as **Unix time in seconds**, so milliseconds in `Date` are not preserved across the wire. A Java consumer receives the corresponding `Date`. Standardize display and storage in **UTC**, such as ISO-8601 `2026-11-28T04:00:00Z`.

### 6.1. Distinguishing Business Timestamps

A workflow involves multiple distinct points in time:

```text
10:00:00.120  User creates order           occurredAt
10:00:00.450  App publishes event          publishedAt / BasicProperties.timestamp
10:00:00.620  Broker receives and routes   broker processing time
10:00:04.800  Consumer receives            receivedAt
10:00:05.230  Consumer commits business    processedAt
```

Looking only at `BasicProperties.timestamp`, a consumer **cannot know for certain** whether it represents occurrence time, publish time, or broker receipt time. Document the contract explicitly.

A practical contract:

- **`occurredAt` in payload**: when the business event occurred, optionally with millisecond precision.
- **`BasicProperties.timestamp`**: when the producer created/published the message, per contract.
- **`receivedAt`, `processedAt`**: recorded by the consumer in telemetry or the database if needed.

**Do not use `timestamp` as a substitute for TTL or to verify message expiration reliably.** TTL is a separate mechanism, such as `expiration` as a millisecond string or a queue policy. `timestamp` also does not cause RabbitMQ to sort messages chronologically.

### 6.2. Clock and Security Considerations

- Publishers may lack NTP synchronization; `timestamp` can drift relative to broker/consumer clocks.
- Multiple messages share the same second-resolution timestamp; never use it as a unique key.
- Sender-supplied timestamps may be missing, wrong, or spoofed. When measuring SLAs, record **receipt and processing timestamps** on trusted sides.
- If the system requires business ordering, use per-aggregate version/sequence numbers or dedicated ordering mechanisms; `timestamp` alone does not guarantee processing order across queues/consumers.

## 7. `type`: Message Type Identifier, Not a Java Class Name

A publisher might set:

```text
type = order.created.v1
type = invoice.status.query.v1
type = invoice.status.result.v1
```

This is an **application contract**. `type` helps the consumer recognize message semantics; RabbitMQ does not automatically deserialize JSON based on `type`, instantiate Java objects, or route direct/topic exchanges using this field.

A maintainable naming strategy:

1. Use stable business names such as `order.created`, `invoice.issued`, `invoice.status.query`.
2. Include a version for breaking changes: `order.created.v1`, `order.created.v2`.
3. Distinguish **events** (facts that occurred), **commands** (requests to perform work), and **responses** (outcomes) via clear conventions.
4. Set `contentType=application/json` or equivalent to specify how to decode the body.
5. Consumers validate `type`, schema version, and body constraints before executing business logic.

**Avoid setting `type=com.company.internal.OrderCreatedEvent` as a directive for the consumer to load arbitrary Java classes.** Package/class names are implementation details that break on refactoring and encourage unsafe deserialization when input is untrusted.

`routingKey` and `type` may look similar, yet serve distinct roles:

| Field | Example | Function |
| --- | --- | --- |
| `routingKey` | `orders.created` | Used by exchange to select queues via bindings |
| `BasicProperties.type` | `order.created.v1` | Used by consumer to interpret contract type and version |
| `headers.schema-version` | `1` | Version metadata if schema version is tracked separately |
| `contentType` | `application/json` | Specifies payload byte format |

An organization can standardize on identical strings for routing key and type if desired, but **never treat them as the same field**.

## 8. Contextual Properties: What Should Be Transmitted?

### 8.1. Observability and Distributed Tracing

In asynchronous systems, an originating request might travel HTTP → Order Service → RabbitMQ → Billing Service. To stitch the trace together:

- **`traceparent`**: trace context following W3C Trace Context; typically passed in AMQP headers.
- **`tracestate`**: optional vendor-specific context if needed.
- **`correlationId`**: business or request ID for log lookup; may match or differ from trace ID.
- **`messageId` / `causation-id`**: captures causal links between messages and business steps.

Example headers:

```text
traceparent = 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
schema-version = 1
causation-id = evt-001
```

Examples like `schema-version` and `causation-id` are **application headers**, not core attributes generated by RabbitMQ. When a consumer emits downstream messages, apply tracing instrumentation to start a new span and **inject context** into outbound messages.

### 8.2. Retry, Dead-Letter, and Consumer Context

- **`messageId`**: useful for deduplicating redeliveries at the consumer.
- **`correlationId`**: ties retries and outcome events to the same workflow.
- **`timestamp`**: assists latency analysis if time semantics are clear; does not replace consumer-side clocks.
- **`x-death`**: metadata RabbitMQ may attach to headers when a message is **dead-lettered**, recording dead-letter/queue-transition history per broker mechanics.
- **`redelivered`**: flag in the **delivery envelope**, not `BasicProperties.type` or arbitrary `headers`; it only indicates the delivery may be a redelivery, not proof of prior consumer processing.

If retries are implemented by publishing a new message, decide clearly which metadata stays fixed (e.g., business ID, correlation) and which represents **a new send attempt** (e.g., attempt count, publish timestamp). Never blindly trust a client-supplied `x-death` header as genuine broker history.

### 8.3. Multi-Tenancy, Security, and Payload/Header Constraints

You can pass `tenant-id`, `region`, `schema-version`, or `source-service` in headers if agreed upon. However:

- **Never put passwords, access tokens, sensitive personal data, or secret keys in metadata.** Headers can surface in logs, management UIs, dead-letter queues, and observability pipelines.
- **Never treat `appId` or a self-declared `tenant-id` as authorization proof.** RabbitMQ authentication, vhost ACLs, TLS, and consumer-side authorization checks still apply.
- Check **header data types**. AMQP field tables support specific primitives and composite types; arbitrary Java objects cannot be serialized directly.
- Keep metadata concise. Oversized headers consume bandwidth and memory, risk hitting frame limits, and can cause message rejection.
- Standardize required vs. optional fields, missing-field handling, and version bounds; avoid consumers depending on undocumented headers.

**Naming rule:** avoid arbitrarily inventing `x-*` header names that carry special meaning in RabbitMQ/plugins/policies, such as `x-death`. Custom names like `schema-version`, `causation-id`, or a consistent organizational prefix help prevent collisions.

## 9. RabbitMQ Java Client Example: Creating and Reading Metadata

The following example works with RabbitMQ on `localhost:5672` and the `com.rabbitmq:amqp-client` dependency. It publishes an event to a direct exchange, then fetches the message **with manual ack** to inspect its properties.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public class MessageMetadataDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "orders.metadata.demo.q", true, false, false, null);
            channel.queueBind(
                    "orders.metadata.demo.q", "orders.events", "orders.created");

            String eventId = UUID.randomUUID().toString();
            String flowId = "checkout-flow-1042";

            Map<String, Object> headers = new HashMap<>();
            headers.put("schema-version", 1);
            headers.put("causation-id", "cmd-create-order-1042");
            headers.put("source-service", "order-service");

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .deliveryMode(2)  // Persistent message.
                            .messageId(eventId)
                            .correlationId(flowId)
                            .timestamp(Date.from(Instant.now()))
                            .type("order.created.v1")
                            .appId("order-service")
                            .headers(headers)
                            // One-way event: no replyTo needed.
                            .build();

            String json = """
                    {"orderId":"ORD-2026-1042","totalAmount":125000,
                     "currency":"VND"}""";

            channel.confirmSelect();
            channel.basicPublish(
                    "orders.events", "orders.created",
                    properties, json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            GetResponse delivery =
                    channel.basicGet("orders.metadata.demo.q", false);
            if (delivery == null) {
                throw new IllegalStateException("Expected one message");
            }

            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            try {
                AMQP.BasicProperties received = delivery.getProps();
                System.out.println("type = " + received.getType());
                System.out.println("messageId = " + received.getMessageId());
                System.out.println("correlationId = " + received.getCorrelationId());
                System.out.println("timestamp = " + received.getTimestamp());
                System.out.println("appId = " + received.getAppId());
                System.out.println("headers = " + received.getHeaders());
                System.out.println("exchange = "
                        + delivery.getEnvelope().getExchange());
                System.out.println("routingKey = "
                        + delivery.getEnvelope().getRoutingKey());
                System.out.println("body = " + new String(
                        delivery.getBody(), StandardCharsets.UTF_8));

                // In real systems, ack after business state is safely persisted.
                channel.basicAck(deliveryTag, false);
            } catch (Exception ex) {
                // Lab requeues on processing failure.
                channel.basicNack(deliveryTag, false, true);
                throw ex;
            }
        }
    }
}
```

**Key observations:**

1. `AMQP.BasicProperties.Builder` sets standard properties, while `headers(Map)` sets custom metadata.
2. `routingKey` is a parameter to `basicPublish`; it is not derived from `type`.
3. `timestamp` is set by the publisher, not auto-populated by RabbitMQ.
4. `replyTo` is omitted because this is an **event**, not a request needing a response.
5. `messageId` and `correlationId` are application data; the broker does not automatically deduplicate or enforce ordering using these two IDs.
6. Publisher confirm and consumer ack are two independent stages. Running them in the same lab process does not turn them into a single signal.

**Re-run note:** The code declares a durable queue with a fixed name and does not purge old data. If the queue holds messages from an earlier run, `basicGet` may read an older message first. During practice, use a clean dedicated lab queue or verify `messageId` against the value you just published.

## 10. Request/Reply Example Using `replyTo` and `correlationId`

This is the **core** example for `replyTo`. The requester emits `invoice.status.query.v1` to `invoice.status.requests.q`, creates a temporary reply queue, and waits for a response with the exact correlation ID.

### 10.1. Requester: Prepare Reply Queue, Publish, and Await Response

Assume `factory` is a configured `ConnectionFactory`. Each requester creates a response queue:

```java
try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {

    String replyQueue = channel.queueDeclare(
            "", false, true, true, null).getQueue();
    String requestId = UUID.randomUUID().toString();

    CompletableFuture<String> response = new CompletableFuture<>();

    String consumerTag = channel.basicConsume(
            replyQueue, false,
            (tag, delivery) -> {
                String receivedId = delivery.getProperties().getCorrelationId();
                try {
                    if (requestId.equals(receivedId)) {
                        response.complete(new String(
                                delivery.getBody(), StandardCharsets.UTF_8));
                    } else {
                        // Response does not match pending request: log/investigate.
                        System.err.println("Unexpected correlationId: " + receivedId);
                    }
                } finally {
                    channel.basicAck(
                            delivery.getEnvelope().getDeliveryTag(), false);
                }
            },
            tag -> {});

    AMQP.BasicProperties requestProperties =
            new AMQP.BasicProperties.Builder()
                    .replyTo(replyQueue)
                    .correlationId(requestId)
                    .messageId(UUID.randomUUID().toString())
                    .type("invoice.status.query.v1")
                    .contentType("text/plain")
                    .contentEncoding("utf-8")
                    .timestamp(new Date())
                    .build();

    channel.basicPublish(
            "", "invoice.status.requests.q",
            requestProperties,
            "ORD-2026-1042".getBytes(StandardCharsets.UTF_8));

    try {
        String result = response.get(10, TimeUnit.SECONDS);
        System.out.println("Invoice status: " + result);
    } finally {
        channel.basicCancel(consumerTag);
    }
}
```

Required additional imports: `com.rabbitmq.client.*`, `java.nio.charset.StandardCharsets`, `java.util.Date`, `java.util.UUID`, `java.util.concurrent.CompletableFuture`, `java.util.concurrent.TimeUnit`. The example uses a server-named, exclusive, auto-delete queue; a temporary response queue **is not meant for durable result storage**. A responder must be running and `invoice.status.requests.q` must already be declared (e.g., `queueDeclare("invoice.status.requests.q", true, false, false, null)` by the responder service).

### 10.2. Responder: Read Request and Explicitly Publish Response

A responder handling a delivery can use the following logic. `requestChannel` is the channel that received the message, `replyChannel` is a publishing channel **with confirms enabled**, both created and lifecycle-managed:

```java
String replyTo = request.getProperties().getReplyTo();
String correlationId = request.getProperties().getCorrelationId();

if (replyTo == null || replyTo.isBlank() ||
    correlationId == null || correlationId.isBlank()) {
    // Out-of-contract request: reject and route to DLQ if configured.
    requestChannel.basicReject(
            request.getEnvelope().getDeliveryTag(), false);
    return;
}

// Verify replyTo is within allowed reply destinations.
// This is only a requester-supplied value, not a trusted permission.

String status = "ISSUED"; // Example: business lookup result.

AMQP.BasicProperties responseProperties =
        new AMQP.BasicProperties.Builder()
                .correlationId(correlationId) // Copy from request.
                .type("invoice.status.result.v1")
                .contentType("text/plain")
                .contentEncoding("utf-8")
                .timestamp(new Date())
                .build();

replyChannel.basicPublish(
        "", replyTo, responseProperties,
        status.getBytes(StandardCharsets.UTF_8));

// In production: handle confirms/returns, failures, and deduplication
// before deciding to ack the request.
requestChannel.basicAck(
        request.getEnvelope().getDeliveryTag(), false);
```

**Two implementation notes:** (1) The responder snippet is the *delivery handler body*, not a standalone runnable program. (2) Returning from `basicPublish()` **does not prove** the response was routed or stored successfully. For reliable requirements, handle `mandatory`/returns, publisher confirms, consumer acknowledgements, and business state before acking the request. The simplified snippet illustrates metadata flow only.

### 10.3. When to Avoid RPC Over a Message Broker?

If Order Service only needs to publish "an order was created," emit a one-way event and let consumers process asynchronously. Using request/reply for every task forces the requester to wait on timeouts, couples it to responder latency and availability, and undermines the decoupling advantages of asynchronous architecture.

When a response is truly required, include **timeouts, bounded retries, correlation IDs, idempotency, and handling for late replies**. A response arriving after the requester closed its queue is a normal case to anticipate.

## 11. Spring AMQP: Setting and Reading Properties

Spring AMQP provides `MessageProperties` and `MessagePostProcessor` to attach metadata when using `RabbitTemplate`.

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

import java.util.Date;
import java.util.UUID;

@Service
class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publishOrderCreated(String json, String flowId) {
        String eventId = UUID.randomUUID().toString();

        rabbitTemplate.convertAndSend(
                "orders.events", "orders.created", json,
                message -> {
                    MessageProperties props = message.getMessageProperties();
                    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    props.setContentEncoding("utf-8");
                    props.setType("order.created.v1");
                    props.setTimestamp(new Date());
                    props.setMessageId(eventId);
                    props.setCorrelationId(flowId);
                    props.setAppId("order-service");
                    props.setHeader("schema-version", 1);
                    props.setHeader("source-service", "order-service");
                    return message;
                });
    }
}

@Component
class OrderAuditConsumer {
    @RabbitListener(queues = "orders.audit.q")
    public void receive(Message message) {
        MessageProperties props = message.getMessageProperties();
        System.out.println("type = " + props.getType());
        System.out.println("timestamp = " + props.getTimestamp());
        System.out.println("messageId = " + props.getMessageId());
        System.out.println("correlationId = " + props.getCorrelationId());
        System.out.println("headers = " + props.getHeaders());

        // Production: check contentType, validate JSON, persist data,
        // and let listener container ack per configuration.
    }
}
```

Here, **`OrderEventPublisher` is an event publisher**, so it does not set `replyTo`. `convertAndSend` returning normally does not mean the consumer has processed it, and publisher confirms must be configured separately if required by business guarantees.

Spring AMQP supports request/reply via `RabbitTemplate.convertSendAndReceive(...)`. When using this API, Spring typically manages `replyTo`, the response consumer, and the corresponding `correlationId`. Avoid overwriting internal correlation fields without reviewing `RabbitTemplate`'s contract and reply-container setup.

```java
Object response = rabbitTemplate.convertSendAndReceive(
        "invoice.requests", "invoice.status.query", "ORD-2026-1042");

if (response == null) {
    throw new IllegalStateException(
            "No reply received before the configured timeout");
}
```

On the responder side, a `@RabbitListener` returning a value can be turned into a reply by Spring when the request includes an appropriate `replyTo` and the listener adapter is configured to support replies. To guarantee retry, ack, and reply-sending semantics, understand transaction boundaries and how the container handles exceptions. Never treat returning a value from a listener as an exactly-once guarantee.

## 12. Common Design Mistakes

| Situation | Why Is It Wrong or Risky? | Right Approach |
| --- | --- | --- |
| Setting `replyTo` and expecting RabbitMQ to reply automatically | Broker only transports messages; it does not run responder logic | Responder must explicitly publish to the reply destination |
| Requester reads any response on reply queue and takes the first one | May consume a response for another request or a late reply | Use `correlationId`, pending-request map, and timeout |
| Using `correlationId` as a unique ID for every event | Multiple events can share the same flow | Use separate `messageId`/event ID, correlation ID for the flow |
| Assuming the broker sets `timestamp` automatically | Clients usually supply the timestamp | Document timestamp conventions in the contract; record receipt time separately |
| Relying on `timestamp` to order consumers | Clocks can drift; timestamp has one-second resolution | Design version/sequence numbers or ordered processing |
| Using `type` instead of routing key | Direct/topic exchanges do not automatically route by `BasicProperties.type` | Choose proper exchange and routing key; inspect `type` at consumer |
| Using `appId` or `tenant-id` as authorization proof | Metadata fields can be self-declared by clients | Use RabbitMQ authentication, ACLs/vhosts, and business authorization checks |
| Putting tokens or large payloads in headers | Risk of data exposure; inflates frame/log size | Pass only necessary, non-sensitive context |
| Not defining a schema version | Old consumers break easily when producer changes JSON | Define versioning and compatibility contract |
| Not handling RPC timeouts or duplicate replies | Can hang forever, mismatch replies, or double-process | Timeouts, correlation IDs, idempotency, late-reply metrics |
| Treating `redelivered=true` as proof of DB write | Flag only reflects broker redelivery | Consumer must check business state/deduplication separately |
| Treating publisher confirm as consumer processing confirmation | Confirm only applies to publishing to the broker | Separate publisher confirm, delivery ack, and business response |

## 13. Scenario Exercises and Solutions

### Scenario A: Two Concurrent Requests

A requester creates a single reply queue and sends two requests with IDs `req-1` and `req-2`. The response for `req-2` arrives first.

**Question:** Can the requester distinguish the two responses using `replyTo` alone?

**Answer:** No. Both responses arrive at the same queue. The requester needs `correlationId` and a pending-requests map to pair each response properly; response arrival order does not have to match send order.

### Scenario B: Order-Created Event Without `replyTo`

Order Service emits `order.created.v1` with `messageId`, `timestamp`, and `correlationId`, but no `replyTo`.

**Question:** Is this a malformed message?

**Answer:** No. `replyTo` is optional; one-way events usually do not expect per-event replies. If Billing Service needs to announce an outcome, it can emit a separate outcome event.

### Scenario C: Two Messages with Identical `timestamp`

Two publishers create events within the same second, sharing the same `timestamp` but having distinct `messageId`s.

**Question:** Can a consumer use `timestamp` to deduplicate?

**Answer:** No. AMQP timestamps have one-second resolution and are not unique keys. Use event IDs and idempotency; when ordering is needed, use sequence/version numbers.

### Scenario D: Renaming a Java Class Without Changing the Contract

The producer renames `OrderCreatedEvent` to `NewOrderEvent`; the JSON body and contract `type=order.created.v1` remain unchanged.

**Question:** Must consumers update alongside it?

**Answer:** No. If `type` and schema are stable, Java class names are internal implementation details of the producer. When making incompatible schema changes, use an explicit versioning strategy.

### Scenario E: RPC Times Out After Responder Already Processed

The requester waits 3 seconds and times out; the responder takes 4 seconds and sends the response afterward. The requester retries the request.

**Question:** Could two business side effects occur?

**Answer:** Yes. A timeout does not prove the first request never ran. The responder must handle requests idempotently by request ID/business key, and the system must handle late replies and bounded retries.

### Scenario F: Subscriber Receives Event with `type=order.created.v2`

The consumer currently understands only schema `order.created.v1`.

**Question:** Should the consumer guess how to read v2 and ack it anyway if no technical exception happens?

**Answer:** No. Validate version before processing, upgrade the consumer, or route the message to an error/dead-letter path per deployment strategy. Acking an improperly processed message destroys the chance to recover.

## 14. Metadata Design Checklist Before Production

| Decision | Default Recommendation | When to Adjust |
| --- | --- | --- |
| Event ID | Unique `messageId` kept stable across publish retries | When transforming a message into a new event, generate a new ID and attach causation |
| Correlation | Workflow ID; preserved across request/response | When business flow and tracing lifecycles differ |
| Reply destination | Present only on requests genuinely needing a reply | Durable reply queue vs. Direct Reply-to depending on result guarantees |
| Timestamps | Explicitly define `timestamp` as publish time; include `occurredAt` in payload if needed | When SLAs/audits require high precision |
| Message type | `domain.action.vN` in `type` | When consumers must support multiple schemas |
| Format | `contentType` and encoding matching body | When using Protobuf/Avro or changing encodings |
| Tracing | Consistent `traceparent`, `correlationId`, `causation-id` | When trust boundaries require stripping/filtering metadata |
| Security | Never put secrets in headers; enforce ACLs and validation | Stricter rules for multi-tenant/cross-domain boundaries |
| Retry/DLQ | Stable IDs, timeouts, and duplicate handling | When publish retries create new messages or dead-letter repeatedly |

## Key Takeaways

**`replyTo` states where replies are desired; `correlationId` pairs requests and responses; `timestamp` is a producer-supplied time; `type` describes message semantics.** Fields like `messageId`, `appId`, `contentType`, and `headers` add readability, observability, and business linking.

Metadata is effective when backed by a **consistent contract** between publisher and consumer. It does not replace exchange/binding routing, publisher confirms, consumer acknowledgements, idempotency, retries/dead-lettering, quorum queue durability, or RabbitMQ security and load limits.

### References

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — RPC Tutorial with Java](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Direct Reply-to](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Message TTL](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
