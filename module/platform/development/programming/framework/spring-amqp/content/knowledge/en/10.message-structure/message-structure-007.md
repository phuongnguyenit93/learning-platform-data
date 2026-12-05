# Business headers, routing metadata, and broker delivery info

In Spring AMQP, a message does not contain only a **body**. It also includes standard AMQP properties, **business headers** added by the publisher, and details that appear **only when the broker delivers the message to a consumer**. Because all three groups of data are commonly exposed together through Spring's `MessageProperties`, it is easy to confuse **who creates them, what they are used for, and how far they can be trusted**.

For example: an order service emits an `order.created` event. The payload describes the order; the `eventId` header helps the consumer process idempotently; `correlationId` aids request or trace correlation; the **exchange + routing key** pair determines how RabbitMQ routes the message; and `deliveryTag` and `redelivered` only carry meaning after the broker delivers the message. If you lump all of them together under the generic label “message headers”, you risk picking the wrong routing key, acknowledging the wrong delivery, or misusing unstable metadata as a business key.

This lesson belongs to the **Message Structure** chapter of the **SPRING_AMQP** module. We will trace a message from `RabbitTemplate` through an exchange, queue, and binding to `@RabbitListener`; illustrate with Java code and scenarios covering delivery confirmations, retries, dead-lettering, transactions, and observability in a reliable asynchronous processing flow.

## 1. Viewing a message across three layers of information

| Data layer | Example | Supplied by whom? | Primary purpose |
|---|---|---|---|
| **Publisher-set content and properties** | JSON body, `contentType`, `messageId`, `correlationId`, `type`, custom headers `eventId`, `tenantId`, `traceId` | Publisher application and message converter | Describe data, business identification, correlation, and decoding hints |
| **Metadata used for publishing/routing** | Exchange `orders.events`, routing key `order.created`, binding key `order.*`, exchange attributes | Publisher chooses publish target; broker looks up existing bindings | Decide which queues receive a copy of the message |
| **Delivery-time information** | `receivedExchange`, `receivedRoutingKey`, `deliveryTag`, `redelivered`, `consumerTag`, `consumerQueue` | Broker supplies part in `basic.deliver`; Spring listener container adds part | Observe delivery, send ACK/NACK, and diagnose processing |

Not every value in the table is an **AMQP header**. Specifically, `exchange` and `routingKey` at publish time are **`basic.publish` arguments**, not entries inside `BasicProperties.headers`. Likewise, `deliveryTag` belongs to the **delivery on the receiving channel**, not a property sent by the publisher in the original message.

```mermaid
sequenceDiagram
    participant P as Publisher / RabbitTemplate
    participant X as RabbitMQ exchange
    participant Q as RabbitMQ queue
    participant C as Consumer / @RabbitListener
    Note over P: Body + properties + business headers
    P->>X: basic.publish(exchange=orders.events, routingKey=order.created)
    Note over X: Uses binding key order.* for routing
    X->>Q: Store/route message with properties and headers
    Q->>C: basic.deliver + body + properties + delivery metadata
    Note over C: receivedExchange, receivedRoutingKey,<br/>deliveryTag, redelivered, consumerQueue
    C-->>Q: basic.ack / basic.nack (if manual ACK)
```

This diagram illustrates **when each piece of data appears**: the publisher knows the exchange and routing key it chose, yet **does not yet have** a consumer delivery tag; the consumer can read business headers **and** additionally receive metadata for the current delivery.

## 2. Body, AMQP basic properties, and custom headers

A message transmitted over AMQP 0-9-1 has a byte **body** and a set of **basic properties**. Spring AMQP represents them with:

- `org.springframework.amqp.core.Message`: holds `byte[] body` and `MessageProperties`.
- `org.springframework.amqp.core.MessageProperties`: standard properties, custom headers map, plus metadata Spring collects when receiving a message.
- `org.springframework.amqp.core.MessageDeliveryMode`: delivery mode values, such as `PERSISTENT` when requesting appropriate durable storage from the broker.

### 2.1. Standard properties are not custom headers

| Property | Meaning | Notes |
|---|---|---|
| `contentType` | Describes content format, usually `application/json` or `text/plain`. | Only metadata; declaring JSON does not automatically turn malformed data into valid JSON. |
| `contentEncoding` | How bytes encode text, e.g., `UTF-8`. | Consumers must decode consistently. |
| `messageId` | Message identifier explicitly set by the publisher. | RabbitMQ does not enforce uniqueness; choose a stable ID strategy. |
| `correlationId` | Links request–response or multiple steps in a workflow. | Not equivalent to a unique message ID or delivery tag. |
| `replyTo` | Reply address in RPC/request–reply patterns. | Setting this value does not automatically build a complete RPC flow. |
| `type` | Event type, which may carry name/version like `order.created.v1`. | Consumers need a schema contract and version-change handling. |
| `timestamp` | Timestamp placed on the property by the publisher. | Does not prove when the broker received or persisted the message. |
| `deliveryMode` | Typically `PERSISTENT` or `NON_PERSISTENT`. | Persistence is only one part of durability, depending on queue type and broker. |
| `expiration`, `priority` | Per-message TTL and priority level if topology supports them. | Broker enforces per specific configuration; do not assume all queue types behave identically. |

Spring provides matching setters such as `setMessageId(...)`, `setCorrelationId(...)`, `setContentType(...)`, and `setDeliveryMode(...)`. These properties have dedicated slots in the AMQP frame, so there is **no need** to duplicate them into `headers` for the broker or converters to understand them. You may keep an intentional custom header duplicate for legacy integration, but define a clear canonical source of truth.

### 2.2. Application-designed business headers

Custom headers live in the `headers` table of AMQP basic properties. In Spring, use:

```java
MessageProperties properties = message.getMessageProperties();
properties.setHeader("eventId", "evt-2026-001");
properties.setHeader("tenantId", "tenant-a");
properties.setHeader("traceId", "trace-8f1");
```

Appropriate use cases:

| Header | Recommended benefit | Risk if misused |
|---|---|---|
| `eventId` | Deduplication key for **one business event** across multiple deliveries. | If the producer changes the ID on every retry, the consumer cannot deduplicate effectively. |
| `tenantId` | Partition/tenant context, used after authorization checks. | Never trust a self-declared client header as authentication or authorization proof. |
| `traceId` | Correlates logs/traces across services, aligned with tracing instrumentation. | Avoid generating a disconnected trace per retry when the same journey should stay linked. |
| `schemaVersion` | Helps consumers select how to parse the body per version. | Headers do not replace schema validation and data compatibility strategies. |
| `originService` | Identifies the emitter for observability and error analysis. | This is an application-declared label, not a broker-verified identity. |

Reserve the **payload** for primary business data like `orderId`, line items, totals, and status; use custom headers for **processing or transport context** that multiple components inspect. This split is not rigid: `eventId` can appear in both the envelope payload and headers if the system contract specifies it, provided they stay consistent and do not create two conflicting sources of truth.

Custom headers are a **typed value table** in AMQP (strings, numbers, booleans, bytes, nested tables, etc., depending on codec). In Spring AMQP, avoid passing arbitrary complex Java objects as headers unless a supported serialization strategy exists. Avoid oversized headers or storing secrets, tokens, and sensitive personal data; headers travel with every message and increase network, storage, and logging overhead.

## 3. Routing metadata: exchange and routing key are not business headers

When using `RabbitTemplate`:

```java
rabbitTemplate.convertAndSend(
        "orders.events",   // exchange
        "order.created",   // routing key
        messageBody);
```

Spring translates this call into a publish to the **exchange** named `orders.events` with **routing key** `order.created`. The broker evaluates bindings based on exchange type:

| Exchange type | Routes based on | Example |
|---|---|---|
| `direct` | Routing key matches binding key **exactly**. | `order.created` → binding `order.created` |
| `topic` | Dot-delimited word pattern: `*` matches one word, `#` matches zero or more words. | `order.created` → binding `order.*` |
| `fanout` | Delivers to all bound queues, ignoring routing key when choosing destinations. | Broadcast to multiple queues |
| `headers` | Matches **custom message headers** against binding arguments table. | Binding requires header `region=apac` |

With `direct` or `topic`, adding:

```java
message.getMessageProperties().setHeader("routingKey", "order.created");
```

**does not cause the broker to change the routing key**. It is merely a custom header named `routingKey`, not the `basic.publish` argument. Conversely, with a **headers exchange**, the broker can route using custom headers, but that is a **different exchange type** with explicitly configured binding arguments (such as `x-match`).

### 3.1. Same message, multiple receiving queues

A single publish to an exchange can be routed to **multiple queues** depending on bindings. Each queue gets an independent delivery copy; consumer A's delivery tag has nothing to do with consumer B's delivery tag. The publisher confirm for that publish is also **distinct** from consumer acknowledgements on those queues.

When no binding matches, the message may be dropped, returned to the publisher if `mandatory` and publisher returns are enabled, or routed to an alternate exchange if configured. **A publisher confirm ACK does not mean a consumer received the message.** To catch unroutable messages, monitor `ReturnsCallback` and configure publish settings properly.

### 3.2. Received routing key can differ from the original publish key

If a message passes through a dead-letter exchange (DLX), the broker may republish it under a new routing key per `x-dead-letter-routing-key`. Consequently, `receivedRoutingKey` on a **later delivery** reflects the routing key the broker used for the current delivery; do not assume it is always the original routing key sent by the producer. When tracing paths through a DLX, combine delivery metadata with dead-letter metadata like `x-death` and publisher logs.

## 4. Spring AMQP example: declaring topology to observe messages

Suppose the broker has a topic exchange `orders.events` and queue `orders.audit.q`. The binding `order.*` routes `order.created` or `order.cancelled` into the queue, while routing key `payment.captured` will not match.

```java
package com.example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessageTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.audit.q";
    public static final String BINDING_KEY = "order.*";

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersAuditQueue() {
        return new Queue(QUEUE, true);
    }

    @Bean
    Binding ordersAuditBinding(Queue ordersAuditQueue,
                               TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersAuditQueue)
                .to(ordersExchange)
                .with(BINDING_KEY);
    }
}
```

Spring Boot with the RabbitMQ starter and auto-configured `RabbitAdmin` will generally declare these beans once connected. This demo uses a **topic exchange** and durable queue; if an exchange/queue with the same name but different attributes already exists on the broker, RabbitMQ can return `PRECONDITION_FAILED`. For experiments, use dedicated resource names or keep declarations consistent.

## 5. Publisher: setting headers and properties intentionally

This publisher sends a **byte[] containing UTF-8 JSON**, using a `MessagePostProcessor` to attach properties and headers after the converter creates the `Message` and before sending.

```java
package com.example.messaging;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    // jsonUtf8 must be produced by a JSON serializer with schema/encoding validated.
    public void publishCreated(String eventId, String tenantId,
                               String traceId, byte[] jsonUtf8) {
        rabbitTemplate.convertAndSend(
                MessageTopology.EXCHANGE,
                "order.created",                 // Routing metadata
                jsonUtf8,
                message -> {
                    MessageProperties properties = message.getMessageProperties();
                    properties.setMessageId(eventId);         // Basic property
                    properties.setCorrelationId(traceId);    // Basic property
                    properties.setType("order.created.v1");  // Basic property
                    properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    properties.setContentEncoding("UTF-8");
                    properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

                    properties.setHeader("eventId", eventId);     // Custom header
                    properties.setHeader("tenantId", tenantId);   // Custom header
                    properties.setHeader("traceId", traceId);     // Custom header
                    properties.setHeader("schemaVersion", 1);     // Custom header
                    return message;
                });
    }
}
```

**Key points to observe:**

1. `"order.created"` is the **routing key argument to `convertAndSend`**. It does not need to be, and should not be, “replaced” by a custom header.
2. `setMessageId(eventId)`, `setCorrelationId(traceId)`, and `setType(...)` set **standard AMQP properties**. Only `setHeader(...)` creates **custom headers**.
3. `setContentType(application/json)` describes the payload. The code accepts `jsonUtf8` produced by a reliable JSON serializer (such as Jackson), **never building JSON via string concatenation**. The caller is responsible for validating schema and ensuring the bytes are genuine UTF-8 JSON.
4. `PERSISTENT` does not guarantee end-to-end durability on its own. Combine it with durable queues / appropriate queue types, publisher confirms, and error handling.
5. Uniqueness of `messageId` / `eventId` is **managed by the application**; the broker does not automatically enforce uniqueness or deduplicate on either value.

A variant is using `JacksonJsonMessageConverter` (if configured on both template and listener) to serialize an event DTO or envelope. In that case the converter manages body and content type, while `MessagePostProcessor` remains the right hook for attaching business headers. **Pick one stable convention** for header names, types, and schema management.

## 6. Consumer: information that appears upon receiving a delivery

When RabbitMQ delivers a message, `basic.deliver` supplies fields such as consumer tag, delivery tag, redelivered flag, exchange, and routing key; basic properties, the headers table, and body arrive in the same delivery. The Spring listener container captures these values and exposes them via `MessageProperties`. Some fields on `MessageProperties` (such as the subscribed queue name) are **populated by the Spring container**, rather than `basic.deliver` fields that a publisher could spoof.

| Spring reader method | Primary source | Meaning on receive |
|---|---|---|
| `getReceivedExchange()` | Exchange in delivery info from broker | Exchange from which the message was delivered in the **current delivery** |
| `getReceivedRoutingKey()` | Routing key in delivery info from broker | Routing key recorded by the broker for this delivery |
| `getDeliveryTag()` | Broker-assigned on the **receiving channel** | Number used when the consumer explicitly ACKs/NACKs a delivery on that exact channel |
| `isRedelivered()` | Redelivered flag from broker | Broker marks that the delivery may have been sent earlier; does not prove whether business logic already processed it |
| `getConsumerTag()` | Consumer tag assigned on consumer registration | Identifies the consumer subscription receiving the message |
| `getConsumerQueue()` | Populated by Spring listener container from subscribed queue | Queue from which the listener consumed the message |
| `getHeaders()` | Custom headers from properties; may be added/updated by broker in some flows | Business context, tracing, dead-letter history, etc., depending on header |
| `getMessageId()` / `getCorrelationId()` | Set by publisher in basic properties, forwarded by broker | **Application-defined** identifier/correlation, not a broker delivery ID |

**Distinguishing origins:** `getReceivedExchange()` and `getReceivedRoutingKey()` reflect info **received from the broker**. `getConsumerQueue()` is known by the listener container because the container subscribed to that queue. `getMessageId()` is a **publisher-emitted** property; it does not change simply because a message is redelivered. Receive-time fields may be unset if you construct a `Message` manually in unit tests rather than going through a real broker and listener.

### 6.1. Reading the full message in @RabbitListener

```java
package com.example.messaging;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderAuditConsumer {

    @RabbitListener(queues = MessageTopology.QUEUE)
    public void onMessage(Message message) {
        MessageProperties properties = message.getMessageProperties();
        String body = new String(message.getBody(), StandardCharsets.UTF_8);

        // Set by publisher: standard properties and custom headers.
        String messageId = properties.getMessageId();
        String correlationId = properties.getCorrelationId();
        Object eventId = properties.getHeaders().get("eventId");
        Object tenantId = properties.getHeaders().get("tenantId");

        // Provided by broker / Spring listener for the current delivery.
        String receivedExchange = properties.getReceivedExchange();
        String receivedRoutingKey = properties.getReceivedRoutingKey();
        String consumerQueue = properties.getConsumerQueue();
        String consumerTag = properties.getConsumerTag();
        long deliveryTag = properties.getDeliveryTag();
        boolean redelivered = properties.isRedelivered();

        System.out.printf(
                "messageId=%s correlationId=%s eventId=%s tenant=%s%n" +
                "exchange=%s routingKey=%s queue=%s consumerTag=%s%n" +
                "deliveryTag=%d redelivered=%s body=%s%n",
                messageId, correlationId, eventId, tenantId,
                receivedExchange, receivedRoutingKey, consumerQueue, consumerTag,
                deliveryTag, redelivered, body);
    }
}
```

This snippet accepts `Message` so learners can see both body and properties without a message converter or DTO mapping hiding where each field comes from. In production code, **validate header presence and type** before using them in business logic; for example, an `eventId` header sent by another publisher could be missing or not a `String`. When receiving JSON, use a JSON library and validate the schema instead of trusting `contentType=application/json`.

This example uses the listener container's default ACK mode: Spring typically ACKs when the listener returns cleanly, whereas throwing an exception triggers the container's configured error-handling flow. **Do not treat printing a log line as proof that business work committed**. If business logic touches a database, execute idempotent logic and commit before letting the listener complete/ACK.

### 6.2. Delivery tag is only valid on the receiving channel

`deliveryTag` is not a system-wide message identifier. The broker assigns tags **per channel**; the same tag number can appear on two different channels. When using manual acknowledgement:

```java
// Illustrative inside a listener with the matching Channel:
long tag = message.getMessageProperties().getDeliveryTag();
channel.basicAck(tag, false);
// Or: channel.basicNack(tag, false, true); // request requeue
```

You must ACK/NACK using the **channel that received the delivery**; never pass a delivery tag to a publisher channel, another channel, or store it in a DB to ACK after a process restart. ACKing with the wrong tag or channel can cause the broker to close the channel for an invalid delivery tag. Calling `basicAck(tag, false)` acknowledges a **single delivery**; `multiple=true` acknowledges all deliveries on that channel up through that tag.

In Spring AMQP, you can use `@RabbitListener(ackMode = "MANUAL")` with a `com.rabbitmq.client.Channel` parameter when explicit ACK/NACK is genuinely required. This lesson focuses on message metadata; retry, transaction, redelivery, and ACK behavior must be configured consistently on the listener container.

### 6.3. The redelivered flag is not a retry counter

`isRedelivered() == true` means the broker marked the message as **possibly having been sent to a consumer earlier**, such as when a consumer disconnected with unacked deliveries or NACKed with `requeue=true`. It does not tell you whether the previous attempt **committed to the DB**, nor does it count retry attempts. `false` is not a guarantee that the message has never appeared elsewhere; the publisher may have emitted a duplicate copy with the same eventId.

To prevent duplicate processing, rely on a **stable business ID** and an idempotency mechanism, such as a `processed_events(event_id UNIQUE)` table in the same transaction as business updates. `deliveryTag` and `redelivered` are useful operational signals, but insufficient as deduplication keys or proof of exactly-once processing.

## 7. Broker-added info: dead-lettering and context changes

When a queue has a dead-letter configuration, RabbitMQ can **dead-letter** messages rejected with `requeue=false`, expired via TTL, exceeding queue length, or meeting queue-type-specific conditions. The message is published to the dead-letter exchange and can be routed to another queue.

RabbitMQ records dead-letter history using headers such as:

- `x-death`: list of **dead-letter** entries, typically including queue, exchange, reason, count, and related timestamps. Repeated dead-lettering with the same queue/reason can be aggregated per RabbitMQ rules.
- `x-first-death-queue`, `x-first-death-reason`, `x-first-death-exchange`: context of the first dead-lettering event.
- `x-last-death-queue`, `x-last-death-reason`, `x-last-death-exchange`: context of the most recent dead-lettering event (depending on RabbitMQ version).

Do not treat `x-death` as the number of **consumer processing attempts**: normal requeues or in-app retries do **not necessarily** create a dead-letter entry. In modern RabbitMQ versions, the broker may also strip forged `x-death` headers supplied by publishers on publish; never fabricate or manually set broker-managed headers.

```mermaid
flowchart LR
    P["Publisher<br/>eventId=evt-001"] --> E["orders.events"]
    E --> W["Work queue"]
    W --> C["Consumer"]
    C -->|"NACK requeue=false"| W
    W -->|"dead-letter"| DX["DLX"]
    DX --> DQ["Dead-letter queue"]
    DQ --> DL["DLQ inspector / retry worker"]
    DL -.->|"controlled replay"| E
```

This diagram shows a rejected message routed by the broker through a DLX into a DLQ. When replaying a message back to the main flow, **operators must decide whether to preserve `eventId`**. When retrying the same business event, preserving a stable ID is usually right for idempotency; if genuinely creating a new event, assign a new ID and distinguish its relationship to the original event.

A consumer can inspect `x-death` without assuming its internal type:

```java
MessageProperties properties = message.getMessageProperties();
Object deathHistory = properties.getHeaders().get("x-death");
if (deathHistory != null) {
    System.out.println("Dead-letter history: " + deathHistory);
}
```

For reliable retry pipelines, define bounded attempt limits and explicit DLQs to prevent infinite redelivery loops. The `receivedExchange`/`receivedRoutingKey` values on a message in the DLQ can reflect the **current routing path into the DLQ**, while `x-death` helps investigate earlier history. Never rely solely on `receivedRoutingKey` to deduce the original publisher routing key in a DLX flow.

## 8. Publisher perspective: returns and confirms are not delivery metadata

Publishers have their own feedback signals:

| Signal | Direction | What does it prove? |
|---|---|---|
| Publisher confirm ACK/NACK | Broker → publisher | Broker handling status of the publish call; **does not prove a consumer received or processed it** |
| Publisher return | Broker → publisher when a `mandatory` publish is unroutable | Message was returned because it reached no matching queue; return provides reply code/text, exchange, and routing key |
| Consumer acknowledgement | Consumer → broker | Consumer ACKed/NACKed a **specific delivery** on the receiving channel |

In Spring AMQP, return details are delivered in a `ReturnedMessage` via `RabbitTemplate.ReturnsCallback`; you can inspect `getExchange()`, `getRoutingKey()`, `getReplyCode()`, and `getReplyText()`. This is **metadata of a returned publish**, not `getReceivedRoutingKey()` on a message delivered to a listener.

Standalone returns example (requires proper `publisher-returns` and `mandatory` configuration):

```java
rabbitTemplate.setMandatory(true);
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
            "Unroutable exchange=%s routingKey=%s code=%d reason=%s%n",
            returned.getExchange(),
            returned.getRoutingKey(),
            returned.getReplyCode(),
            returned.getReplyText());
});
```

A publisher can receive a **confirm ACK** even when a message **has no destination queue**, because the broker still confirms it handled the publish. To ensure messages are not silently dropped due to topology mistakes, combine confirms and returns as configured. Send/return/confirm callbacks operate independently from the consumer's `deliveryTag`/`redelivered` metadata.

## 9. Reading headers with @Header and MessageProperties

Spring can bind headers/properties into listener method parameters using `@Header`; this is convenient when only a few fields are needed. Example:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(queues = "orders.audit.q")
public void inspect(
        Message message,
        @Header(name = "eventId", required = false) String eventId,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {
    System.out.println("eventId=" + eventId + ", routingKey=" + routingKey);
}
```

This is an **alternative pattern** to the listener in section 6: do not register two listeners on the same queue simultaneously if your goal is just to log every message, as they will become competing consumers. If a custom header is missing and the parameter has `required=true`, binding will fail; setting `required=false` only avoids binding exceptions when absent and **does not replace business validation**.

For consumers handling DTOs, you can use `@Payload` with a message converter and `@Headers` to access the header map. However, when diagnosing the exact difference between **custom headers**, **standard properties**, and **received metadata**, inspecting `Message.getMessageProperties()` directly is clearer. If using a Jackson JSON converter, ensure producer and consumer agree on payload types, content type, version, and deserialization policy.

## 10. Designing a reliable metadata contract

In environments with multiple producers and consumers, consistent header/property conventions must be documented as part of the **event contract**. Never leave each service guessing the meaning of `messageId`, `correlationId`, or `traceId`.

### 10.1. Distinguishing event ID, correlation, and delivery IDs

| Identifier | Example | Stable across retries/redeliveries? | Suitable as an idempotency key? |
|---|---|---|---|
| `eventId` (business header/payload) | `evt-001` | **Should remain unchanged** for the same business event | **Yes**, if guaranteed by producer and validated/persisted transactionally by consumer |
| `messageId` (standard property) | `evt-001` or another UUID per contract | Publisher's choice; only stable if publisher intentionally preserves it | **Conditionally**, requires consistent ID and retry policies |
| `correlationId` (standard property) | `workflow-7` | Usually spans an entire workflow/request | Usually **no**: multiple distinct events can share one correlation ID |
| `traceId` (custom header/tracing context) | `trace-8f1` | Can be propagated along a trace | **No**: multiple spans/messages share one trace |
| `deliveryTag` (delivery metadata) | `17` on receiving channel | **No**, bound to channel and delivery attempt | **No**; used for ACK/NACK |
| `consumerTag` | `amq.ctag-...` | Not stable across restarts/recovery | **No**; used for consumer observation |

In the publisher example, `correlationId` and `traceId` were set to the same string purely to demonstrate passing correlation context; **this is not a mandatory rule**. In real tracing setups, trace/span context should be managed consistently by propagation instrumentation, while `correlationId` can be a workflow, order, or request ID per contract.

### 10.2. Separating responsibilities by data source

A clean, maintainable contract can specify:

1. **Body:** business data with an explicit schema/version; producer handles serialization.
2. **Business headers:** `eventId`, `tenantId`, `traceId`, `schemaVersion`; supplied by producer and validated by consumer.
3. **Standard properties:** `contentType`, `contentEncoding`, `messageId`, `correlationId`, `deliveryMode`; used per AMQP semantics.
4. **Publish metadata:** exchange + routing key chosen by publisher; broker routing follows topology and exchange type.
5. **Delivery metadata:** `received*`, `deliveryTag`, `redelivered`, `consumer*`; scoped strictly to that delivery and consumer lifecycle.
6. **Broker-managed history:** `x-death` and dead-letter attributes; used for investigation, never as source of truth for business completion.

In particular, do not blindly copy `MessageProperties` **from a received message** when emitting a new event. Doing so can carry forward broker-reserved headers, stale retry state, or metadata meaningful only to the previous consumer. When republishing, build a fresh message carrying only the **intended business context** and set publish metadata deliberately.

### 10.3. Trust boundaries and security

Headers like `tenantId`, `originService`, and `userId` supplied by a producer are not authenticated by RabbitMQ as verified business identities. In multi-tenant systems, restrict who can publish to exchanges/vhosts and validate tenant identity from a trusted context. **Never make authorization decisions solely from custom headers coming from untrusted sources.**

Do not log full sensitive payloads or headers in production. Use event ID, correlation ID, exchange/routing key, and queue names as correlation keys; strip or mask personal data, access tokens, and sensitive fields. Large headers also consume bandwidth and memory on every message.

## 11. Common Pitfalls

| Symptom | Possible cause | How to fix |
|---|---|---|
| Set header `routingKey=order.created` yet queue receives nothing | Using direct/topic exchange; custom header does not replace `basic.publish` routing key | Pass the actual routing key to `RabbitTemplate.convertAndSend(exchange, routingKey, ...)`; check bindings. |
| Consumer sees unexpected `getReceivedRoutingKey()` | Message passed through a DLX or was republished with another routing key | Check DLX, `x-death`, `x-dead-letter-routing-key`, and publisher logs. |
| `messageId` is null on consumer | Publisher/converter did not set this property | Define ID in contract, add validation and policy for non-compliant producers. |
| `getHeader("eventId")` is null or wrong type | Producer omitted it, misspelled name, or sent a different AMQP type | Use standardized names, validate type/value, avoid blind casting. |
| `redelivered=true` yet unsure if DB was updated | Redelivery flag only indicates the broker may have delivered earlier | Look up `eventId` in idempotency/transaction table; never treat the flag as proof of prior completion. |
| Duplicate `deliveryTag` across two consumers | Delivery tags are channel-scoped | ACK/NACK only on the receiving channel; never use tags as global IDs. |
| `x-death` header does not increment on retries | Retries occurred in-app or via plain requeue without dead-lettering | Distinguish local retry/requeue from dead-lettering; use separate retry policies and telemetry. |
| Consumer receives payload yet JSON converter fails | Wrong `contentType`, wrong charset, incompatible DTO/schema, or invalid JSON | Align converter, content type, encoding, and schema; never tweak metadata merely to mask bad data. |
| Publisher confirms ACK yet nobody consumes | Message did not route to any queue or queue has no consumers | Check bindings, `mandatory`/returns, queue ready count, consumers, and ACK handling. |
| Logs contain tokens or private data from headers | Logging entire properties/header map in production | Use an allowlist of loggable fields, mask sensitive values, and cap sizes. |

## 12. Step-by-Step Hands-on Exercises

**Exercise 1 — Trace the origin of each metadata field.** Run the topology and publisher from sections 4–5, then start the consumer from section 6. Send an `order.created` message with `eventId=evt-001` and `tenantId=tenant-a`. Record `getMessageId()`, `getCorrelationId()`, `getHeaders()`, `getReceivedExchange()`, `getReceivedRoutingKey()`, and `getDeliveryTag()`. Classify each value as **publisher property**, **business header**, or **delivery metadata**.

**Exercise 2 — Prove routing key is not a custom header.** Keep the `eventId` custom header and add a custom header named `routingKey=order.created`. In the publish call, change the real routing key to `payment.captured`. With the example's `order.*` topic binding, `orders.audit.q` **will not** receive this message. Restore the real routing key to `order.created` and verify delivery works.

**Exercise 3 — Observe multiple queues.** Add a second queue `orders.analytics.q` bound with `order.*` to the same topic exchange. Send one `order.created` message and verify both queues receive a copy. Compare how `eventId`/`messageId` can be identical across both copies while `deliveryTag` and `consumerTag` belong to separate deliveries/channels.

**Exercise 4 — Redelivery and idempotency.** Create a listener using manual acknowledgement in a test environment. Have it simulate persisting `eventId`, then disconnect before `basicAck` so the broker redelivers when the connection closes. Verify `redelivered` can change and `deliveryTag` is not a deduplication key; use a unique key on `eventId` to prevent a second business write.

**Exercise 5 — Dead-lettering.** Configure a work queue with a dead-letter exchange and DLQ. Reject a message with `requeue=false` and inspect `x-death` on the message arriving in the DLQ. Check `receivedExchange`/`receivedRoutingKey` on the DLQ delivery and compare with the exchange/routing key used by the publisher. Ensure the DLX topology exists in the same virtual host with proper bindings.

**Exercise 6 — Publisher returns.** Enable `mandatory` and `publisher-returns`, send a message with a routing key matching no binding, and observe `ReturnsCallback`. Explain why a return is not a consumer ACK and why a confirm ACK can still arrive.

## 13. Self-Check

1. **Do a publish call's exchange and routing key live in custom headers?** No. They are AMQP publish parameters used by the broker alongside bindings.
2. **Does `setHeader("routingKey", "...")` change the routing key when using a topic exchange?** No. You must pass the real routing key to the publish call.
3. **Are `messageId` and `deliveryTag` equivalent?** No. `messageId` is a publisher-set property; `deliveryTag` is assigned by the broker on a receiving channel.
4. **Is `getConsumerQueue()` a property set by the publisher?** No. The Spring listener container knows which queue it subscribed to and populates this on the received message.
5. **Does `isRedelivered()==true` prove the DB processed the message previously?** No. It is a broker redelivery hint, not a reflection of business transactions.
6. **Does every local retry increment `x-death`?** No. `x-death` records dead-letter history, not a counter of every handler re-execution.
7. **Can a custom `tenantId` header authenticate a tenant on its own?** No. Headers can be supplied by publishers and must be verified through real security/authorization mechanisms.
8. **Does a publisher confirm ACK guarantee the consumer received or processed the message?** No. Publish confirms, consumer ACKs, and routing are separate responsibilities.
9. **What field should reliable deduplication rely on?** A stable business ID such as `eventId` combined with a transaction/idempotency store, after validating data from the source.

**Key takeaway:** Always answer three questions when reading a message: **what did the publisher set** (body, standard properties, business headers), **how did the broker route it** (exchange, routing key, bindings), and **what did the consumer receive in addition** (received metadata, delivery tag, redelivery, dead-letter history). Clearly separating these three layers enables accurate routing, safe error handling, and end-to-end observability in Spring AMQP flows.

### References

- Spring AMQP — [Message Converters and Message Properties](https://docs.spring.io/spring-amqp/reference/amqp/message-properties-converters.html).
- Spring AMQP — [AmqpTemplate and RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html).
- RabbitMQ — [Exchanges](https://www.rabbitmq.com/docs/exchanges).
- RabbitMQ — [Publisher Confirms](https://www.rabbitmq.com/docs/confirms).
- RabbitMQ — [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).
