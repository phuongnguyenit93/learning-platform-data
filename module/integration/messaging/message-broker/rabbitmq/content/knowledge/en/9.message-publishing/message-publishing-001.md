# `basic.publish` and the `exchange`, `routing key`, `properties`, `body` Parameters

In an asynchronous messaging system, a publisher does not directly invoke a Java method on a consumer. The publisher sends a **message** to RabbitMQ; the broker relies on the **exchange**, **routing key**, and **bindings** to select queues, and then consumers receive deliveries from those queues. For AMQP 0-9-1, the fundamental sending operation is **`basic.publish`**.

This lesson belongs to the **Message Publishing** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The content focuses on the exact meaning of each component in a publish call, how to use the RabbitMQ Java Client and Spring AMQP, and what must be added to achieve publisher confirms, unroutable message handling, consumer acknowledgements, retries, dead-lettering, and stable operations.

After this lesson, you will be able to:

- Explain the path from `basic.publish` to exchanges, bindings, queues, and consumers.
- Distinguish **AMQP method** parameters from the **properties/body** accompanying a message.
- Choose exchanges and routing keys suited to `direct`, `topic`, `fanout`, and the default exchange.
- Set `contentType`, `contentEncoding`, `deliveryMode`, `messageId`, headers, and body according to the data contract.
- Use `mandatory` together with publisher confirms/returns to observe publish outcomes; avoid confusing confirms with consumer ACKs.
- Diagnose `404 NOT_FOUND` errors, `NO_ROUTE`, queues not receiving messages, uncertain outcomes, and load limits.

## 1. Where does a publish call actually go?

```mermaid
flowchart LR
    P["Order Service / publisher"] -->|"basic.publish: exchange + routing key"| E["orders.events / topic exchange"]
    E -->|"binding: orders.created"| Q1["billing.orders / queue"]
    E -->|"binding: orders.*"| Q2["audit.orders / queue"]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Audit consumer"]
    E -.->|"unroutable: mandatory return or drop/AE"| U["Branch with no matching queue"]
```

In the diagram, the publisher sends the `orders.created` event to `orders.events`. If two bindings are created as shown above, **both queues can receive a copy of the message**; each queue and its consumer group have their own ACK state. Having two destination queues does not mean two `basic.publish` calls were made.

Roles that must not be confused:

| Component | Role | Not |
| --- | --- | --- |
| **Publisher** | Creates payload, sets metadata, sends to broker | The component that decides which consumer processes it |
| **Exchange** | Selects destination queues based on exchange type and bindings | A message store for consumers to read directly |
| **Routing key** | Routing string attached to publish | A mandatory queue name, except for the special case of the default exchange |
| **Binding** | Rule connecting an exchange to a queue or another exchange | A consumer or an ACK |
| **Queue** | Receives routed messages, stores/delivers according to queue type | Something that parses JSON and validates business schemas on its own |
| **Consumer** | Receives deliveries, processes them, and ACKs/NACKs according to rules | The side that generates publisher confirms |

One message can be routed to **multiple queues**, whereas multiple consumers on the same queue follow a work-sharing model: a delivery is handed to one consumer at a time; if not ACKed or if the connection fails, the message may be redelivered. Therefore, **routing, publish confirmation, and consumer acknowledgement** are three distinct concerns.

## 2. `basic.publish` at the AMQP 0-9-1 level

At the AMQP method level, `basic.publish` carries the main fields:

| Method field | Type/value | Meaning |
| --- | --- | --- |
| `exchange` | Exchange name, can be the empty string `""` | The exchange to which the message is sent |
| `routing-key` | Routing key string | Value used by the exchange to match bindings |
| `mandatory` | Boolean | Asks the broker to **return** a message that is not routed to any queue, according to routing rules |
| `immediate` | Boolean in AMQP 0-9-1 specification | RabbitMQ **does not support** immediate mode; do not use |

**`properties` and `body` are not fields inside the `basic.publish` method frame itself.** They are transmitted in the **content header** and **content body frames** that follow the message. In programming, the RabbitMQ Java Client groups them into the parameters of `basicPublish(...)` for API convenience.

```mermaid
sequenceDiagram
    participant P as Publisher / Java Client
    participant R as RabbitMQ
    participant Q as Queue
    participant C as Consumer
    P->>R: basic.publish(exchange, routingKey, mandatory)
    P->>R: Content header: basic properties + body size
    P->>R: Content body frame(s): byte[] payload
    R->>R: Exchange applies bindings
    R->>Q: Routes when matched
    R-->>P: Publisher confirm (if enabled)
    Q->>C: basic.deliver + body + properties
    C-->>R: basic.ack / basic.nack based on processing
```

The diagram shows a logical happy path; it **does not depict every frame** and does not mean the confirm and consumer ACK flows have a one-to-one coupling. On the wire, a large body may be split into multiple frames according to `frame-max`; the frames belonging to **one publish call** still form a single message. After calling the publish API, the client does not automatically receive a "message entered the queue" result unless the corresponding observation mechanisms are enabled and handled.

### Method in RabbitMQ Java Client

A common overload:

```java
// Variables exchange, routingKey, mandatory, props, and body are already prepared.
channel.basicPublish(exchange, routingKey, mandatory, props, body);
```

In the Java API:

- `exchange` and `routingKey` are **routing parameters**.
- `mandatory` specifies how the broker handles a message **with no destination queue after routing**.
- `props` holds **basic properties/headers**; it can be `null` when no metadata is needed, though production should explicitly specify important fields.
- `body` is a **byte array already serialized by the publisher**, not a Java object automatically converted by the broker.

Do not use the legacy `immediate=true` overload to demand direct delivery to an online consumer. RabbitMQ does not support immediate publishing; use appropriate queue types, TTL, back-pressure, and business logic instead of trying to enable an unsupported feature.

## 3. The `exchange` parameter: where to send?

`exchange` is the name of the exchange **within the current AMQP connection's vhost**. The same exchange name in two different vhosts refers to two independent resources.

### 3.1. Sending to a named exchange

Suppose the topology is declared as:

```text
exchange:    orders.events     type=topic
queue:       billing.orders
binding:     orders.events --[orders.created]--> billing.orders
publish:     exchange="orders.events", routingKey="orders.created"
```

`orders.events` must exist, be in the right vhost, have the appropriate exchange type/bindings, and the publisher must have the required permissions. If publishing to a **non-existent exchange**, the broker typically closes the **channel** with error `404 NOT_FOUND`; this is **not** the normal unroutable case handled by `mandatory`.

You cannot infer the exchange name from the queue name. The `orders.events` exchange can route to multiple queues, and one queue can receive messages from multiple exchanges through different bindings.

### 3.2. Default exchange: the empty string name

RabbitMQ provides a **default exchange**, which is a direct exchange identified by the empty name `""`. Each queue created in a vhost has a default binding keyed by the **queue name**. Therefore, you can publish directly to a queue with:

```java
channel.basicPublish(
        "",                 // Default exchange
        "billing.orders",   // Routing key equals the exact queue name
        true,               // mandatory
        properties,
        body);
```

This **does not turn `routingKey` into a "queue name" in all cases**. It only applies to the default binding of the default exchange. When a publisher sends to a named topic/direct/fanout exchange, the routing key is interpreted according to that exchange's bindings.

If the default exchange finds no queue whose name matches the routing key, the message is **unroutable**; with `mandatory=true`, the broker can send `basic.return`. You do not need to and cannot redeclare the default exchange in the usual way.

### 3.3. Avoid arbitrarily declaring exchanges with reserved names

RabbitMQ provides built-in exchanges prefixed with `amq.`; certain names are reserved for the broker. Use clear application names such as `orders.events`, `payments.commands`, or a namespace approved by the operations team, avoiding collisions with names that have special rules.

## 4. `routing key`: one string, multiple interpretations

The routing key is the string sent by the publisher along with the publish command. **The exchange type determines how it is interpreted**:

| Exchange type | Example publish | Example binding | Does the message match? |
| --- | --- | --- | --- |
| **Direct** | `orders.created` | `orders.created` | Yes, exact match |
| **Direct** | `orders.created.eu` | `orders.created` | No |
| **Topic** | `orders.created` | `orders.*` | Yes; `*` matches exactly one dot-separated word |
| **Topic** | `orders.created.eu` | `orders.#` | Yes; `#` matches zero or more words |
| **Topic** | `orders.created.eu` | `orders.*` | No; there are two words after `orders` |
| **Fanout** | Any string | Any binding to a queue | Fanout exchange does not filter by routing key |
| **Headers** | Any string | Binding arguments on headers | Decided by header conditions, not only routing key |
| **Default exchange** | `billing.orders` | Queue named `billing.orders` | Yes, when that queue exists in the vhost |

With a **topic exchange**, design a stable routing key convention, such as `orders.created`, `orders.cancelled`, `payments.completed`. An extra dot or wrong hierarchy level can prevent messages from reaching the intended queue.

Example:

```text
Exchange orders.events (topic)
  binding orders.created -> billing.orders
  binding orders.*       -> audit.orders
  binding orders.#       -> analytics.orders

Publish "orders.created"
  => billing.orders, audit.orders, analytics.orders

Publish "orders.created.eu"
  => analytics.orders

Publish "payments.completed"
  => no queues via the bindings above
```

**Note:** The table and example assume only the listed bindings exist. Adding new bindings, an alternate exchange, or an exchange-to-exchange layer changes the set of destination queues. Do not inspect only a single binding in isolation when diagnosing "missing" messages.

### Routing keys are not for storing sensitive data

Routing key names can appear in logs, management tools, returned message fields, and operational telemetry. Avoid embedding emails, JWTs, addresses, or tokens in `routingKey`. If partitioning by tenant or ID is needed, consider vhost boundaries, permission policies, and the risk of data linkage/re-identification.

## 5. `properties`: metadata attached to the message

In AMQP 0-9-1, `BasicProperties` contains standard attributes and an application-defined `headers` table. They travel with the message to the consumer (according to broker semantics and supplementary mechanisms); **RabbitMQ does not parse JSON inside the body to populate corresponding properties**.

| Property | Example | Practical role | Limits to remember |
| --- | --- | --- | --- |
| `contentType` | `application/json` | Payload format hint | Does not prove the body is actually valid JSON |
| `contentEncoding` | `UTF-8` | Convention for byte representation | Does not auto-encode/decompress; clients must agree on interpretation |
| `deliveryMode` | `2` | Indicates a persistent message | Must be combined with queue/storage and confirms; does not guarantee exactly-once |
| `messageId` | `evt-123` | Stable ID of an event | The broker does not automatically deduplicate by this ID |
| `correlationId` | Random ID | Links request/reply or tracing | Do not use access tokens/PII as a correlation ID |
| `replyTo` | `reply.billing` | Reply destination address in RPC-style messaging | Consumers only reply if the application is designed to do so |
| `type` | `orders.created` | Application-defined event type | Does not automatically become the routing key |
| `timestamp` | Event timestamp | Time metadata | Does not replace standardized business clocks/timestamps |
| `expiration` | `"30000"` | TTL in milliseconds for RabbitMQ per-message TTL | Not a scheduler guaranteeing delivery after exactly 30 seconds |
| `priority` | `5` | Priority level when supported by queue type/configuration | Does not automatically turn every queue into a priority queue |
| `headers` | `schema-version: 1` | Custom metadata | Do not embed passwords, tokens, or sensitive payloads |

### Example properties for a JSON event

```java
AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .contentEncoding("UTF-8")
        .deliveryMode(2)
        .messageId("evt-123")
        .correlationId("trace-456")
        .type("orders.created")
        .headers(Map.of("schema-version", 1))
        .build();
```

**`messageId` is a business convention.** If a publisher retries an event because it has not received a confirm, it must keep the same event ID across retries so the consumer can detect duplicates. Generating a new message ID **for each attempt** makes deduplication harder.

### `headers` differ from `routingKey` and `contentType`

Application-defined headers such as `schema-version` are not the standard `contentType` field; routing via a **headers exchange** can evaluate certain headers based on binding arguments. For standard direct/topic/fanout exchanges, adding a header like `region=apac` **does not affect routing** unless a specific exchange configuration or plugin uses it.

### `expiration`, priority, and persistent messages

**Per-message TTL** is typically set as a millisecond numeric string, e.g., `expiration("30000")`. It bounds message age under RabbitMQ queue semantics and may lead to expiry/dead-lettering when an appropriate policy exists; it is **not a 30-second delay that automatically republishes**. For delayed processing, design appropriate retry/delay and dead-letter mechanisms.

`deliveryMode=2` is typically used for messages requiring persistent storage; combined with **durable queues**, publisher confirms, and an appropriate queue type, it better meets data-loss prevention goals. **Quorum queues** have their own replication/consensus behavior and overhead; the persistent property alone does not turn a classic queue into a quorum queue.

## 6. `body`: actual data sent as `byte[]`

RabbitMQ does not accept Java POJOs directly over the wire. The application must **serialize** objects into bytes, and the consumer deserializes them according to the contract. Both sides must agree on:

- Format: JSON, plain text, Avro, Protobuf, or custom binary.
- Charset: e.g., UTF-8 for JSON; do not rely on the JVM default charset.
- Schema/version: event name, required fields, types, null/default values, and upgrade strategy.
- Limits: body size, JSON depth, decompressed payload size, downstream memory.
- Security: minimizing PII/secrets, TLS, permissions, logging/tracing, and DLQ.

JSON example:

```json
{
  "eventId": "evt-123",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:10:00Z",
  "data": {
    "orderId": "O-1001",
    "totalMinor": 259900,
    "currency": "VND"
  }
}
```

The publisher uses Jackson `ObjectMapper.writeValueAsBytes(...)` or an appropriate serializer, or explicitly calls `getBytes(StandardCharsets.UTF_8)` if it already has valid JSON. **Setting `contentType=application/json` does not make an arbitrary string valid JSON**. If encrypting or compressing, update the contract and metadata so the consumer decodes in the right order.

Avoid:

```java
byte[] body = object.toString().getBytes(); // Might not be JSON; implicit charset.
```

Use a tested serializer, check size before publishing, and **do not log the entire body** when sensitive data is present. For large payloads, store the file/object in appropriate storage and send a **reference + checksum + access control** instead of pushing the entire content through the queue.

## 7. `mandatory` and behavior when there is no destination queue

This is a common point of confusion when first using `basic.publish`: **the existence of an exchange does not mean any queue received the message**.

Suppose a publisher sends `payments.completed` to the topic exchange `orders.events`, but the bindings only accept `orders.#`.

| Scenario | Routing outcome | What the publisher may observe |
| --- | --- | --- |
| At least one destination queue | Message is routed into queues per broker rules | Publisher confirms if enabled; no `basic.return` for unroutable |
| No destination queue, `mandatory=false` | Message may be dropped if no alternate path exists | Publish may still be confirmed successfully by the broker; no error raised to caller by default |
| No destination queue, `mandatory=true` | Broker returns the message to the publisher via `basic.return` | Return listener/callback receives code, text, routing data, properties, and body |
| Exchange name does not exist | Invalid publish command | Broker usually closes the channel with `404 NOT_FOUND`, not a normal `NO_ROUTE` return |
| Exchange configured with alternate exchange (AE) | Broker may try routing via AE | Whether a return occurs depends on whether the message is ultimately routed to a queue via AE |

A typical return carries a code such as `312 NO_ROUTE` when the message finds no destination queue. **`basic.return` is not a publisher `basic.nack`**: an unroutable publish can receive a **return** and still be sent a **publisher confirm ACK** by the broker. Therefore, when the requirement is "the message was definitely routed to a queue," evaluate both **returns** and **confirms**.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Exchange
    P->>E: basic.publish(mandatory=true, unmatched key)
    E->>E: No queue receives it
    E-->>P: basic.return(312 NO_ROUTE, properties, body)
    E-->>P: basic.ack publisher confirm if enabled and handled successfully
```

The diagram shows the sequence of relevant messages on the publisher channel for the illustrative case; real code must register callbacks before publishing and handle results asynchronously. **Do not treat a confirm ACK as confirmation that a consumer has read the message.**

## 8. RabbitMQ Java Client example: publishing JSON with confirm and return

The snippet below creates a demo topology with a queue receiving `orders.created`, then sends a UTF-8 JSON message. The example uses the RabbitMQ Java Client; run it in a test vhost with appropriate permissions. Exchange/queue names and credentials must be adjusted for real use.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public class ReliableBasicPublishDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // In real systems: configure vhost, dedicated user, and appropriate TLS.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "billing.orders", true, false, false, null);
            channel.queueBind(
                    "billing.orders", "orders.events", "orders.created");

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener((replyCode, replyText, returnedExchange,
                                       returnedKey, returnedProps, returnedBody) -> {
                returned.set(true);
                // Log only non-sensitive metadata; do not print returnedBody.
                System.err.println("Unroutable publish: " + replyCode
                        + " " + replyText + " exchange=" + returnedExchange
                        + " routingKey=" + returnedKey);
            });

            channel.confirmSelect(); // Enable publisher confirms for the channel.

            String json = """
                    {"eventId":"evt-123","eventType":"orders.created",
                     "data":{"orderId":"O-1001"}}
                    """;
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("evt-123")
                    .type("orders.created")
                    .headers(Map.of("schema-version", 1))
                    .build();

            channel.basicPublish(
                    "orders.events", "orders.created", true, props, body);

            channel.waitForConfirmsOrDie(5000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publish confirmed but no queue received the message");
            }
            System.out.println("Broker confirmed a routed publish");
        }
    }
}
```

The code uses **Java text blocks (Java 15+)**; on older Java versions, replace `"""..."""` with a standard JSON string. The `addReturnListener` API and confirm configuration must match the RabbitMQ Java Client version in use.

**Key takeaways from the example:**

1. `exchangeDeclare` and `queueDeclare` here only create the demo topology. In production, topology can be managed centrally, with the publisher only publishing/verifying provisioned queues.
2. `channel.confirmSelect()` enables confirms **before** publishing. `waitForConfirmsOrDie` only demonstrates simple synchronous waiting and is unsuitable for high throughput because it waits per batch/publish.
3. `mandatory=true` asks the broker to return the message if it ultimately fails to route to a queue, and the return listener receives that information. Without handling returns, an invalid publish can still be marked as "successful."
4. `deliveryMode(2)`, durable queues, and confirms are part of broker-side guarantees; **they do not prove the Billing consumer committed to its DB**.
5. `messageId("evt-123")` is illustrative. For production retries, keep the ID **stable per event**, not randomly regenerated on every resend.
6. A network failure can leave the producer **uncertain of the outcome** even if the broker already received the message. Do not equate "no confirm received" with "the message was definitely not sent."

### Publishing to the default exchange with Java Client

When you genuinely want to route by exact queue name:

```java
channel.basicPublish(
        "",               // Default exchange
        "billing.orders", // Routing key == queue name
        true,
        props,
        body);
```

If the queue does not exist yet, `mandatory=true` helps the producer observe that the message is unroutable; it **does not auto-create the queue**. Distinguish **topology declaration** errors from **missing binding** errors.

## 9. Spring AMQP: `send` and `convertAndSend`

Spring AMQP commonly uses `RabbitTemplate`. Two API groups are worth distinguishing:

- `send(exchange, routingKey, Message)`: sends **already-constructed `byte[]` body and `MessageProperties`**; suitable when the publisher directly controls exact data and metadata.
- `convertAndSend(exchange, routingKey, Object)`: uses a `MessageConverter` to turn an object into a `Message` before publishing; the resulting `contentType`, headers, and format depend on the converter.

### 9.1. Declaring exchange, queue, and binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderPublishingTopology {
    @Bean
    TopicExchange orderEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.orders").build();
    }

    @Bean
    Binding billingOrdersBinding(Queue billingQueue, TopicExchange orderEvents) {
        return BindingBuilder.bind(billingQueue)
                .to(orderEvents)
                .with("orders.created");
    }
}
```

When `RabbitAdmin` or an appropriate auto-declaration mechanism is enabled, Spring uses these beans to declare the topology. If multiple services declare resources with the same name but different `durable`/type/arguments, RabbitMQ may return `406 PRECONDITION_FAILED` and close the channel. Define clear **topology ownership**, and do not treat `basic.publish` as a queue declaration operation.

### 9.2. Publisher explicitly building bytes and properties

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String validatedJson, String eventId) {
        byte[] bytes = validatedJson.getBytes(StandardCharsets.UTF_8);

        Message message = MessageBuilder.withBody(bytes)
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .setHeader("schema-version", 1)
                .build();

        rabbitTemplate.send(
                "orders.events", "orders.created",
                message, new CorrelationData(eventId));
    }
}
```

The `validatedJson` parameter here must be JSON already serialized/validated by the application. `RabbitTemplate.send(...)` sends the provided bytes; it **does not re-parse JSON to guarantee schema correctness**. `CorrelationData` helps the application correlate confirm callbacks with a publish; it does not automatically deduplicate or replace storing event/outbox state.

### 9.3. Configuring confirms, returns, and mandatory

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This is a common Spring Boot property example; cross-check against the Spring Boot/Spring AMQP version in use. In production, add user/vhost/TLS/secrets and appropriate network policies.

A `RabbitTemplate` can be configured with callbacks:

```java
// Attach callbacks during RabbitTemplate configuration, before publishing begins.
rabbitTemplate.setConfirmCallback((correlationData, ack, cause) -> {
    // Match ack/nack against eventId/outbox and handle the outcome.
    // Do not treat this ack as consumer processing completion.
});

rabbitTemplate.setReturnsCallback(returned -> {
    // returned.getReplyCode(), getReplyText(), getExchange(), getRoutingKey()
    // Message may contain a sensitive body: do not dump returned.getMessage().
    // Flag routing error; inspect exchange, binding, vhost, and permissions.
});
```

These callbacks must be wired onto the **exact `RabbitTemplate` instance** used by the application and managed in a thread-safe manner with proper error/asynchronous handling. If per-event guarantees are needed, store send/outbox state durably and match confirm/return outcomes by correlation ID; **do not merely log and treat the business operation as complete**.

With `convertAndSend`, select `Jackson2JsonMessageConverter` or an appropriate converter for your library/version and DTOs, then verify the actual bytes and metadata received by the consumer. Do not expect the default converter to always produce UTF-8 JSON just because the object is a POJO.

## 10. Publisher confirms, consumer acknowledgements, and retries: three distinct layers

| Mechanism | Signal direction | What question does it answer? | What does it NOT answer? |
| --- | --- | --- | --- |
| `basic.publish` | Publisher → broker | Did the publisher issue the send command onto the channel? | Did the broker definitely receive/store/route it? |
| `basic.return` | Broker → publisher when `mandatory` and unroutable | Was there a case where the message reached no destination queue? | Whether a consumer has processed it |
| Publisher `basic.ack`/`basic.nack` (confirm mode) | Broker → publisher | Did the broker confirm/fail the publish per RabbitMQ semantics? | Consumer's business transaction |
| Consumer `basic.deliver` | Broker → consumer | Was a delivery sent to a consumer? | Whether the business logic committed |
| Consumer `basic.ack` | Consumer → broker | Was the delivery on that queue/channel acknowledged as processed? | Where the publisher is or whether other queues ACKed |
| Consumer `basic.nack`/`basic.reject` | Consumer → broker | Did the consumer reject and choose whether to requeue? | That the message is always saved to a DLQ if no DLX is configured |

### Uncertain outcome scenario

Suppose `Order Service` calls `basic.publish` and the broker receives the event, but **TCP drops before the confirm returns to the client**. The publisher only knows it **has not observed a confirm**; it cannot conclude for sure that the message was not stored. If the application immediately retries with a new event ID, Billing may create the invoice twice.

A reliable design typically includes:

1. **Stable Event ID** and clear payload contract.
2. **Outbox** to record events to emit in the same transaction as business data, after which a publisher reads and publishes them.
3. **Publisher confirms/returns** to record confirmed states, routing failures, and uncertain outcomes.
4. **Bounded retries with backoff**, avoiding tight loops when broker/network or permissions fail.
5. **Idempotent consumers**, recording processed event markers in the same business transaction and ACKing after required results commit.
6. **DLX/DLQ** for unprocessable failures, clearly configured per queue; protecting DLQ data and replay procedures.

None of these mechanisms **alone creates end-to-end exactly-once** between RabbitMQ and the consumer's database. When the application reuses the event ID and enforces idempotency properly, the risk of duplicate side effects drops significantly.

## 11. Common errors with `basic.publish`

| Symptom | Cause worth checking | Resolution steps |
| --- | --- | --- |
| `404 NOT_FOUND - no exchange ...` | Publishing to a non-existent exchange or wrong vhost/name | Check exchange name, vhost, provisioning, and creation timing; open a new channel after fixing |
| `406 PRECONDITION_FAILED` on app startup | Redeclaring queue/exchange with different attributes | Compare topology and declaration code; do not retry infinitely |
| Publisher sees no exception, but queue is empty | Unmatched binding, wrong routing key, or fast consumer ACK | Check topology, mandatory returns, publish/deliver/ack metrics |
| `basic.return(312 NO_ROUTE)` | Exchange exists, but cannot route to any queue | Check bindings, routing key, alternate exchange, and vhost |
| Confirm ACK succeeds, yet business logic does not run | Confirm is not consumer ACK; message may be unroutable | Inspect returns and the consumer/DLQ flow |
| Publishing blocked/abnormally slow | Broker memory/disk alarm or connection blocked/flow control | Check alarms, backlog, queue policies, throughput, resource limits |
| JSON payload fails to parse | `body` or `contentType/contentEncoding` mismatches contract | Check serializer, UTF-8, schema version, compression, and byte limits |
| Consumer processes duplicate events | Publisher retried without confirm or delivery was redelivered | Stable event ID, idempotent consumer, ACK at the right time |
| Message lands in DLQ | Queue/consumer error such as reject, TTL, delivery limit | Read DLX policy and cause; do not blame every DLQ entry on publish |
| Publish fails after failover | Connection/channel lost, queue or quorum not yet ready | Check reconnect, topology, quorum majority, reconcile uncertain publishes |

**Do not confuse `channel.close` with `connection.close`.** Publishing to a non-existent exchange can close the channel (`404`), while other channels on the same connection can still operate. Losing TCP/TLS or a broker node stopping disconnects all channels on that connection. Once a channel is closed, do not retry publishing on that same channel; open a new one after resolving the root cause.

## 12. Monitoring the message publishing path and troubleshooting

On a RabbitMQ node with CLI and appropriate permissions, the following commands help observe resources and state:

```bash
# View exchanges / exchange types in the default vhost.
rabbitmqctl list_exchanges -p / name type durable

# Inspect source exchange, destination queue, and routing key in bindings.
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Check whether queues exist, backlog, and consumers.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Observe connections when publishers hit network/flow control errors.
rabbitmqctl list_connections name state channels

# Node/cluster health.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Column names/CLI flags may vary by RabbitMQ release. In production, observe **publish rate**, **return rate**, confirm latency/nacks, queue ingress, `messages_ready`, `messages_unacknowledged`, consumer count, memory/disk alarms, and connection state using an appropriate metrics system (Management/Prometheus if available).

### Publisher-to-consumer runbook

1. **Capture publish context safely:** event ID, exchange, routing key, vhost, body size, content type, send timestamp, and error code. Do not dump tokens, PII, or the entire body.
2. **Verify exchange existence:** exact name, type, publish permissions, and vhost. If `404`, fix the resource before retrying.
3. **Walk bindings:** for direct/topic/fanout, compute exactly which routing keys match and which queues should receive. For E2E bindings, trace to the final queue.
4. **Classify return/confirm:** return indicates unroutable, confirm reflects broker handling; do not rely on only one of them.
5. **Inspect queue/consumer:** is the queue accumulating messages, are consumers online, are prefetch/ACK configured properly, is DLX active, did messages expire?
6. **Check node and queue health:** disk/memory alarms, network/TLS, quorum majority, reconnects, and message storage capability.
7. **Run a safe end-to-end test:** send a message with a unique event ID in a test environment or controlled flow; verify destination queue, return/confirm, and consumer ACK. Do not send sensitive payloads to an under-privileged test queue.

### Diagnosing a routing key against actual bindings

Suppose `orders.events` is a topic exchange:

```text
binding -> billing.orders   key=orders.created
binding -> audit.orders     key=orders.*
binding -> analytics.orders key=orders.#
```

When publishing `orders.created.eu`, only `analytics.orders` matches in this topology. If Billing reports missing events, ask: **does Billing's requirement actually include regional events (`orders.created.eu`)?** If so, change the routing/binding contract in a controlled manner; **adding more Billing consumers will not fix a mismatched binding**.

## 13. Security, load limits, and safe operations

**Publisher security:**

- Use a dedicated RabbitMQ account with appropriate `write` permission on the exchange, and topology declaration permission only when the application genuinely owns those resources.
- Use TLS with certificate and hostname verification, manage credentials via the environment's secret mechanism; never hardcode passwords in code/logs.
- Put only necessary data in the body; avoid tokens/PII in routing keys, headers, `correlationId`, or `messageId`.
- When content must remain confidential from transport intermediaries, use application-level payload encryption with proper key management; TLS only protects configured network hops.

**Load limits:**

- Limit payload size, concurrent publishes, and messages awaiting confirm; avoid unbounded retention in producer memory.
- Handle `connection.blocked`/flow control when broker memory or disk alarms fire; a publish call that does not fail immediately does not mean the broker is not overloaded.
- Use batching or asynchronous confirms when high throughput is needed and supported by the library, while maintaining the mapping between confirm sequence and event ID.
- Choose the right queue type (classic/quorum), message TTL/length policies, consumer prefetch, retry/DLX, and downstream capacity to prevent unbounded backlog growth.

**Cluster operations:**

- A client connection attaches to one RabbitMQ node at a time. That node going down drops the connection; reconnecting to another node does not guarantee whether unconfirmed messages failed or were stored.
- Quorum queues require a majority of members available to sustain quorum operations; a successful AMQP connection does not guarantee every quorum queue is currently able to serve.
- Publisher confirms and message persistence must be evaluated alongside cluster state, rather than assuming three nodes automatically mean every message has three replicas.

## 14. Step-by-step hands-on labs

**Lab 1 — Successful publish through a topic exchange**

1. Create a topic exchange `orders.events` and durable queue `billing.orders` in the lab vhost.
2. Bind `billing.orders` with key `orders.created`.
3. Publish UTF-8 JSON with `exchange=orders.events`, `routingKey=orders.created`, `contentType=application/json`, `deliveryMode=2`.
4. Enable confirms and handle returns; verify broker acceptance/routing via observed signals.
5. Create a consumer to receive the message and ACK only after validating/persisting the result; monitor `ready` and `unacknowledged`.

**Lab 2 — Unmatched routing key**

1. Keep the binding accepting only `orders.created`.
2. Publish `orders.cancelled` with `mandatory=true` and a return listener.
3. Observe `basic.return`; distinguish it from publisher confirm ACK.
4. Add an appropriate binding and retry; verify the queue receives the message.

**Lab 3 — Non-existent exchange**

1. On a **dedicated test** channel, publish to `orders.missing`.
2. Observe channel shutdown/`404 NOT_FOUND` on the broker and client.
3. Fix the exchange name or create the right exchange before opening a new channel; do not repeat the failing operation on the closed channel.

**Lab 4 — Uncertain outcome on connection loss**

Simulate a scenario where the publisher sends a message but does not observe a confirm due to network interruption. Design an event/outbox status table, keep `eventId` fixed on retry, and prove the idempotent consumer does not create duplicate invoices. This is a business test and **cannot be proven correct merely by counting confirm callbacks**.

## 15. Self-check questions

1. In AMQP 0-9-1, what method fields does `basic.publish` carry? In which parts of the message are `properties` and `body` transmitted?
2. Why can `exchange=""` route by queue name, while `exchange="orders.events"` does not require `routingKey` to equal the queue name?
3. With a topic exchange, how do `orders.*` and `orders.#` differ when given `orders.created.eu`?
4. If a message enters an existing topic exchange with no matching binding, what happens with `mandatory=false` and `mandatory=true`?
5. Why can `basic.return(312 NO_ROUTE)` and a publisher confirm ACK both appear for the same publish?
6. Does `deliveryMode=2` by itself guarantee the message is stored and processed exactly once by a consumer?
7. Why does `contentType=application/json` not turn `body` into JSON, and why does `messageId` not automatically deduplicate?
8. In Spring AMQP, how does `send` differ from `convertAndSend`? How do converters affect metadata/payload?
9. If publishing to a non-existent exchange causes the broker to close the channel, can you keep publishing on that channel?
10. Is losing a confirm after sending proof that the broker did not receive the message? What must producer/consumer design include to retry safely?
11. How do publisher confirms, consumer ACKs, and DLX address different stages?
12. When memory/disk alarms rise or a quorum queue lacks a majority of members, how can `basic.publish` be affected?

## 16. Remember

**`basic.publish` sends a message to the exchange selected by `exchange`, provides a `routing key` for routing rules, carries `properties` describing metadata, and carries `body` as application-serialized bytes.** Each exchange binding can deliver the message to one or more queues; queues and consumers handle delivery/ACK in subsequent steps. `mandatory` with `basic.return` helps detect missing destination queues; publisher confirms verify broker publish handling; **neither replaces consumer ACK or business transaction outcomes**.

To publish messages reliably with the RabbitMQ Java Client or Spring AMQP, manage topology and vhosts clearly, standardize content type/encoding/schema, use confirms + returns, keep event IDs stable on retries, make consumers idempotent, and monitor queues/clusters. Properly distinguishing **sending**, **routing**, **storing/delivering**, and **completing processing** is the foundation of a reliable asynchronous messaging system.
