# Distinguishing Message Data from Topology Declaration Data in RabbitMQ

## 1. Two Frequently Confused Data Groups

In an asynchronous messaging system with RabbitMQ, **message data** and **topology declaration data** have different roles, usage times, and lifecycles. Understanding this boundary helps you design proper routing paths, build publishers and consumers in Java or Spring AMQP, and avoid errors during service startup, version rollouts, retries, and cluster operations.

Suppose an order service emits an `OrderCreated` event:

- **Message data** describes *which order was just created*, the event ID, JSON payload, AMQP properties, and the routing key used for **that publish**.
- **Topology declaration data** describes the *event-receiving infrastructure*: what type the `orders.events` exchange is, how the `orders.created.q` queue is configured, which binding connects the exchange to the queue, and what settings apply to those resources.

A message travels through topology; a message itself is **not** a command to create an exchange, queue, or binding.

| Question | Message Data | Topology Declaration Data |
|---|---|---|
| What does it describe? | A specific event/command/request to be transmitted. | The resources and forwarding rules inside the broker. |
| When is it used? | When publishing, routing, storing, and delivering each message. | When declaring, verifying, and managing broker resources. |
| Examples | JSON body, `messageId`, `contentType`, headers, routing key. | Exchange type, queue type, durable, auto-delete, binding key, queue arguments. |
| How often does it change? | Can differ with every event. | Typically changes during deployments or architecture updates. |
| Who owns it? | The event-emitting application and inter-service data contracts. | Infrastructure/application bootstrap processes and RabbitMQ admin permissions. |
| Scope | A single publish; content may be copied to multiple queues. | Resources typically belong to a specific **virtual host (vhost)**. |
| When data is wrong | Consumer misreads schema, missing properties, misrouted publish. | No destination, wrong binding, redeclaration error, unexpected queue type. |

## 2. Placing Both Data Groups on One Diagram

```mermaid
flowchart LR
    subgraph CONTROL["Topology — declared resources and rules"]
      X{"Exchange<br/>orders.events<br/>type=topic"}
      Q[("Queue<br/>orders.created.q<br/>type=quorum")]
      X -->|"Binding key:<br/>orders.created"| Q
    end
    P["Publisher"]
    M["Message<br/>body: OrderCreated JSON<br/>properties: messageId, contentType<br/>routing key: orders.created"]
    C["Consumer"]
    P -->|"basic.publish"| M
    M -->|"exchange=orders.events"| X
    Q -->|"delivery"| C
```

When the publisher calls `basic.publish`, the broker takes the **exchange name** and **routing key** from the publish command, then evaluates them against **existing exchanges and bindings**. It does not extract a `binding key` from the JSON payload. The consumer ultimately receives the message body and properties, rather than receiving a topology declaration bundle on each delivery.

In AMQP 0-9-1, operations fall into two conceptual groups:

| Operation Group | AMQP Examples | Effect |
|---|---|---|
| **Topology declaration/management** | `exchange.declare`, `queue.declare`, `queue.bind`, `queue.unbind`, `queue.delete` | Creates, verifies, or modifies resources and links within a vhost. |
| **Message transmission/consumption** | `basic.publish`, `basic.deliver`, `basic.consume`, `basic.ack`, `basic.nack` | Sends, delivers, and acknowledges messages over existing topology. |

`basic.consume` registers consumption at runtime; a **consumer subscription** does not mean declaring a new queue. `basic.ack` acknowledges a message delivery; it does not alter exchange or queue definitions.

## 3. What Does Message Data Consist Of?

### 3.1. Body: Business Payload

This is the payload that services agree to read and process. With JSON:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:00:00Z",
  "orderId": "ORD-42",
  "customerId": "CUS-8",
  "totalAmount": 250000,
  "currency": "VND"
}
```

`orderId`, `totalAmount`, and `customerId` are **business data**; adding a `couponCode` field or incrementing `schemaVersion` is a message contract change. Changing the payload does not require creating a new exchange unless the system deliberately adopts versioned topology as an architectural choice.

RabbitMQ treats the body as an **opaque byte sequence**; the broker does not validate JSON schemas or understand `totalAmount`. Applications must serialize/deserialize and validate payloads themselves.

### 3.2. AMQP Properties: Per-Message Metadata

Properties help consumers interpret messages or instruct the broker to apply message-specific behavior:

| Property | Typical Meaning | Scope |
|---|---|---|
| `contentType` | Hints at body format, such as `application/json`. | Specific message. |
| `contentEncoding` | Content encoding, if used by the application. | Specific message. |
| `messageId` | ID for tracing or application-level deduplication. | Specific message; RabbitMQ does not automatically deduplicate by this ID. |
| `correlationId` | Links requests and responses or steps across a workflow. | Specific message. |
| `replyTo` | Reply address per request/reply conventions. | Specific message. |
| `timestamp` | Timestamp set by the publisher, not proof of when the broker received it. | Specific message. |
| `type` | Event type name by application convention. | Specific message. |
| `deliveryMode=2` | Requests persistent message handling for supported queue types. | Specific message; does not replace queue durability. |
| `expiration` | **Per-message** TTL, usually represented as a millisecond string. | Specific message. |
| `priority` | Priority level if supported and configured on the queue. | Specific message. |
| `headers` | Key/value pairs such as `schema-version`, `trace-id`. | Specific message; headers exchanges can route using them. |

Do not place access keys, passwords, or sensitive customer data in headers merely for debugging convenience. Headers travel with the message and may be logged or inspected by authorized components.

### 3.3. Publish-Time Attributes: Routing Key and Exchange

When publishing, the application supplies:

```text
exchange   = "orders.events"
routingKey = "orders.created"
mandatory  = true
properties = { messageId: "evt-1001", contentType: "application/json", ... }
body       = JSON bytes
```

A **routing key** is a *publish-time* value used by the exchange to choose target destinations. It differs from a **binding key**, which is a condition declared when linking an exchange to a queue.

- With a **direct exchange**, the message's routing key must match the binding key exactly.
- With a **topic exchange**, the binding key can be a pattern like `orders.*` or `orders.#`; the message still carries a concrete routing key such as `orders.created`.
- With a **fanout exchange**, the routing key does not determine which queues receive the message.
- With a **headers exchange**, the broker evaluates message headers against conditions declared on the binding; the routing key is normally not used for destination selection.

The exchange name in a publish command is a **resource reference**, not data instructing the broker to create that exchange. The broker returns an error if the specified exchange does not exist. Even when the exchange exists, a message may route to zero queues if no binding matches.

### 3.4. Do Not Confuse Delivery Metadata with Business Payload

When a consumer receives a message, it also sees `deliveryTag`, the `redelivered` flag, the source exchange, and the routing key used. This is **per-delivery** metadata provided by the broker in the deliver method:

- `deliveryTag` is meaningful only on the receiving **channel** and is used for ack/nack; it is not a stable business ID.
- `redelivered=true` suggests the message may have been delivered previously, but does not prove business logic succeeded.
- `eventId` in the body or `messageId` is the right choice for designing idempotency.

A message can be redelivered with a new delivery tag after a consumer disconnects. Storing `deliveryTag` in a database for deduplication is therefore scoped incorrectly.

## 4. What Does Topology Declaration Data Consist Of?

Topology is normally set up before publishers send or consumers subscribe. Resources belong to a **vhost** and carry attributes independent of individual messages.

### 4.1. Exchange Declaration

```text
exchange.declare(
  exchange = "orders.events",
  type = "topic",
  durable = true,
  autoDelete = false,
  arguments = {}
)
```

| Field | Meaning |
|---|---|
| `exchange` | Exchange name, unique within a vhost. |
| `type` | Routing algorithm: `direct`, `topic`, `fanout`, `headers`, etc. |
| `durable` | Whether the exchange definition persists across broker restarts. |
| `autoDelete` | Exchange may automatically delete when auto-delete conditions are met. |
| `internal` | When enabled, applications cannot publish directly to it; used for exchange-to-exchange routing. |
| `arguments` | Extended attributes such as `alternate-exchange` when supported. |

An exchange definition **does not store** `orderId`, `eventId`, JSON schemas, or message payloads.

### 4.2. Queue Declaration

```text
queue.declare(
  queue = "orders.created.q",
  durable = true,
  exclusive = false,
  autoDelete = false,
  arguments = { "x-queue-type": "quorum" }
)
```

| Field | Meaning |
|---|---|
| `queue` | Queue name within the vhost. |
| `durable` | Whether the queue definition survives broker restarts; distinct from per-message persistence. |
| `exclusive` | Queue is bound to the declaring connection and deleted when it closes; suited for certain temporary queues. |
| `autoDelete` | Queue may auto-delete once its last consumer disconnects, per broker rules. |
| `x-queue-type` | Queue type, such as `classic` or `quorum` (depending on version/configuration). |
| `x-message-ttl` | Default TTL for messages in the queue, in milliseconds. |
| `x-dead-letter-exchange` | Exchange receiving dead-lettered messages if validly configured. |
| `x-max-length` | Maximum number of messages in the queue when supported by the queue type. |

These are configurations **applied to the queue resource**. For example, `x-message-ttl=60000` applies an expiration rule at the queue level, whereas `expiration="60000"` in AMQP properties is a TTL attached to a specific message. When both are set, the effective expiration follows RabbitMQ's precedence rules; do not treat them as the same field.

**Queue type** is a critical design choice: quorum queues use quorum-based replication, fitting many high-availability scenarios, yet carry different characteristics, limits, and costs than classic queues. You cannot simply change `x-queue-type` in code and expect RabbitMQ to convert an existing queue in place.

### 4.3. Binding Declaration

```text
queue.bind(
  queue = "orders.created.q",
  exchange = "orders.events",
  routingKey = "orders.created"
)
```

A binding is a **rule attaching an exchange to a queue**, existing independently of messages flowing through:

| Element | Example Value | Category |
|---|---|---|
| Bound exchange | `orders.events` | Topology. |
| Target queue | `orders.created.q` | Topology. |
| Binding key | `orders.created` | Topology. |
| Routing key when publishing event A | `orders.created` | Data for publish A. |
| Routing key when publishing event B | `orders.cancelled` | Data for publish B. |

The binding in the example routes only event A to the queue. To also receive `orders.cancelled`, add an appropriate binding or adjust the routing design. **Changing a routing key inside the JSON payload** has no effect if the publisher still calls `basic.publish` with the old routing key.

A headers exchange binding can hold arguments like `x-match=all` and specific header conditions. **The conditions are topology; header values on a message are evaluated at runtime.**

### 4.4. Are Policies, Permissions, and Runtime State Topology?

For precision, divide them into three layers:

1. **Topology declaration:** exchanges, queues, bindings, and their declaration attributes.
2. **Broker administration/configuration:** vhosts, policies, operator policies, users, permissions, TLS, cluster/node configuration. These administer or govern topology but are not message bodies, nor are all of them declared via `queue.declare`.
3. **Runtime state:** `ready`/`unacked` message counts, consumer counts, open connections/channels, queue leaders, and publish/deliver/ack rates. This is live operational state, **not** desired topology definition.

For instance, a policy can supply `dead-letter-exchange`, TTL, or queue length limits for matching queues; configuring via policies is often easier than hardcoding `x-arguments` in application code because supported settings can be adjusted without redeclaring queues. Some attributes, such as an existing queue's type, cannot be switched arbitrarily by policy.

## 5. Java Illustration: Declaring Topology and Publishing Messages Are Separate Tasks

Examples use the RabbitMQ Java Client (`com.rabbitmq:amqp-client`) and AMQP 0-9-1. Exchange and queue setup is shown in a bootstrap program; the publisher program merely references existing topology. Use RabbitMQ and Java Client versions that support the quorum queue type used.

### 5.1. Declaring Topology

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class DeclareOrderTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "orders.events", BuiltinExchangeType.TOPIC, true
            );
            channel.queueDeclare(
                "orders.created.q",
                true, false, false,
                Map.of("x-queue-type", "quorum")
            );
            channel.queueBind(
                "orders.created.q", "orders.events", "orders.created"
            );
        }
    }
}
```

Calling `exchangeDeclare`, `queueDeclare`, and `queueBind` exchanges **topology declaration data** with the broker. They do not create an `OrderCreated` event or enqueue any message. When re-run with equivalent definitions, declarations are generally idempotent. If a queue already exists with non-equivalent attributes, the broker may close the channel with `PRECONDITION_FAILED` (typically code 406).

### 5.2. Publishing a Message

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public class PublishOrderCreated {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String json = """
            {"eventId":"evt-1001","eventType":"OrderCreated",
             "schemaVersion":1,"orderId":"ORD-42"}
            """;

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
            .contentType("application/json")
            .messageId("evt-1001")
            .type("OrderCreated")
            .headers(Map.of("schema-version", 1))
            .deliveryMode(2) // persistent message
            .build();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish(
                "orders.events", "orders.created", true,
                properties, json.getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5000);
        }
    }
}
```

In `basicPublish`, `"orders.events"` and `"orders.created"` are **send parameters**, while `properties` and `json` are message metadata/body. The publisher declares no exchange, queue, or binding in this snippet. The `mandatory=true` flag lets the broker return `basic.return` if unroutable; **this example does not register a return listener**, so real applications must add a listener and handle returned messages. A publisher confirm only indicates the broker accepted responsibility per confirm semantics; it does not mean the consumer finished processing or that the message necessarily reached the intended business queue.

Separating these two snippets prevents the misconception that *sending a message automatically creates a queue*. RabbitMQ requires matching topology to exist; whether it is declared during deployment, at app startup, or by infrastructure administration depends on the organization.

## 6. Spring AMQP Illustration: Topology Beans vs. Messages Sent via RabbitTemplate

In Spring AMQP, `Declarables` represents resources to be declared by `RabbitAdmin`, while `RabbitTemplate` sends messages:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRabbitConfiguration {
    @Bean
    public Declarables orderTopology() {
        TopicExchange exchange =
            new TopicExchange("orders.events", true, false);
        Queue queue =
            QueueBuilder.durable("orders.created.q").quorum().build();
        Binding binding = BindingBuilder
            .bind(queue).to(exchange).with("orders.created");
        return new Declarables(exchange, queue, binding);
    }
}
```

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendCreatedEvent(String json, String eventId) {
        rabbitTemplate.convertAndSend(
            "orders.events", "orders.created", json,
            message -> {
                message.getMessageProperties()
                    .setContentType("application/json");
                message.getMessageProperties().setMessageId(eventId);
                return message;
            }
        );
    }
}
```

The `TopicExchange`, `Queue`, and `Binding` objects hold **topology definition data**. The `json` string, `eventId`, and `Message` properties hold **message data**. With appropriate Spring configuration, `RabbitAdmin` can auto-declare topology beans when establishing a connection; if deployment pipelines manage topology centrally, adjust auto-declaration accordingly for consistency.

The `RabbitTemplate` snippet only illustrates separating the two data layers. Reliable production publishing requires configuring and handling publisher confirms, returned messages, retries, and idempotency. Also configure a JSON converter when passing Java objects instead of JSON strings; do not confuse default Java object serialization with JSON.

## 7. Most Commonly Confused Pairs

| Easily Confused | Message Data | Topology Data | Consequence if Confused |
|---|---|---|---|
| Routing key / binding key | `routingKey="orders.created"` on `basic.publish`. | `queueBind(..., "orders.*")` on a topic exchange. | Publish completes, yet no matching queue receives it; not a JSON body bug. |
| Per-message TTL / queue TTL | Property `expiration="30000"`. | Queue argument `x-message-ttl=30000` or corresponding policy. | Placing it in the wrong layer expires all messages or just one unexpectedly. |
| Persistent message / durable queue | `deliveryMode=2`. | `durable=true` when declaring the queue. | Enabling only one is insufficient for restart survival requirements. |
| Headers / headers binding | `headers={"region":"vn"}` on the message. | Binding arguments: `x-match`, `region`. | Routing rule is never configured even though messages carry headers. |
| Message ID / queue name | `messageId="evt-1001"`. | `queue="orders.created.q"`. | Cannot substitute a message ID for a queue name or vice versa. |
| Schema version / queue type | `schemaVersion=2` in JSON/headers. | `x-queue-type="quorum"`. | Upgrading an event contract does not change the queue type. |
| Message retry count / DLX | App-defined ID/attempt count; broker adds dead-letter metadata like `x-death`. | `x-dead-letter-exchange`, DLX binding, retry policy. | Simply setting a “retry” header does not create a retry path. |
| Reply address / queue declaration | Property `replyTo` specifies the reply address. | Reply queue must exist or use supported direct reply-to. | Setting `replyTo` does not create a durable reply queue. |

### Incorrect Examples and Fixes

**Scenario A — JSON was sent, yet no message appears in the queue.**

The publisher sends to `orders.events` with routing key `orders.created.v2`, while the queue is bound only with `orders.created` on a **direct** exchange. Because they do not match, the message never enters the expected queue. **Fix:** update the publisher's routing key to match the contract, or add a new binding if a different event version should be received. Do not change `eventType` inside JSON expecting routing to change.

**Scenario B — Switching a queue to quorum in code causes startup failure.**

Queue `orders.created.q` already exists as classic; code is edited to `x-queue-type=quorum` and calls `queueDeclare` with the same name. RabbitMQ can return `PRECONDITION_FAILED` due to incompatible declaration. **Fix:** plan a queue/topology migration, cut over publisher/consumer traffic, and handle existing backlog per business needs; do not treat editing source code as an in-place conversion command for an existing queue.

**Scenario C — Messages are persistent, yet lost after an outage.**

The publisher sets `deliveryMode=2`, but the queue is non-durable or the publish path omits publisher confirms. This setup fails durability requirements. **Fix:** combine durable topology, message persistence/appropriate queue type, and publish confirms; test recovery against the target failure modes.

**Scenario D — Poison messages do not reach the DLQ.**

The consumer calls `basic.nack(requeue=false)`, yet the queue lacks a valid DLX configuration or the DLX lacks a binding to the DLQ. **Fix:** check **queue, exchange, and binding configuration**; adding `"deadLetterQueue":"..."` inside the JSON payload does not create a dead-letter route.

## 8. Lifecycle, Versioning, and Permissions

### 8.1. Two Different Cadences of Change

**When adding fields to a message**, such as `schemaVersion=2` and `customerSegment`, evaluate backward/forward compatibility, how consumers handle unknown or missing fields, and rollout overlap between publishers and consumers. This is a **data contract** concern.

**When changing topology**, such as replacing a direct exchange with a topic exchange, adding a binding, or migrating a queue from classic to quorum, evaluate impact on publishers, consumers, backlogged messages, permissions, queue policies, rollout order, and rollback. This is an **architecture and deployment** concern.

A safe rollout path typically creates new needed resources/bindings first, deploys compatible consumers, switches publishers in a controlled way, drains backlogs on old queues, and only then removes old configuration. Exact sequencing depends on zero-loss/zero-duplicate requirements, application compatibility, and queue behavior.

### 8.2. Required Permissions Also Differ

RabbitMQ enforces authorization per vhost, usually distinguishing:

- **Configure**: declare or delete resources matching granted permission regexes.
- **Write**: publish to exchanges, plus related operations per RabbitMQ's permission model.
- **Read**: consume from matching queues.

Consequently, a publisher account that only needs to publish **should not** normally hold broad topology-declaration permissions; topology management can use a separate account or mechanism with appropriate privileges. In some bootstrap workflows, applications proactively declare resources and must be granted matching permissions. Use TLS, least-privilege accounts, and proper secret management for credentials.

### 8.3. Exporting Definitions Does Not Export Messages

The RabbitMQ Management API or admin tools can export/import **definitions** such as exchanges, queues, bindings, policies, and users/permissions (depending on scope and tool). This is a resource configuration snapshot, **not a backup of messages waiting in queues**. Exporting definitions does not replace data backups or message recovery strategies. Definition files can also contain sensitive configuration details and should be protected as operational assets.

## 9. Observing and Diagnosing by the Right Data Layer

When inspecting the RabbitMQ Management UI, organize questions by group:

| What to Check | Where to Look | Key Question |
|---|---|---|
| Exchange and type | Exchanges list, exchange details. | Does `orders.events` exist and have type `topic`? |
| Queue and arguments | Queues list, queue details. | Is the queue truly quorum, durable, with the expected DLX? |
| Bindings | Exchange/queue details and bindings list. | Is there a binding key that matches `orders.created`? |
| Message properties/body | Application logs, consumer logs, or controlled inspection tools. | Do `messageId`, `contentType`, and `schemaVersion` match the contract? |
| Message counts | `messages_ready`, `messages_unacknowledged`. | Is the queue waiting to deliver, or did consumers receive without acking? |
| Publish/route/return | Publish rate, returned/unroutable metrics, and app callbacks. | Did the publisher send without any matching route? |
| Permissions and policies | Vhosts/users/permissions/policies. | Can the account declare, publish, or consume the target resource? |

A diagnostic workflow when the publisher reports success yet the consumer receives nothing:

1. **Check namespace:** are publisher and consumer pointing to the expected vhost and broker/cluster?
2. **Check topology:** do the exchange, queue, and binding exist with the right types and settings?
3. **Check the publish:** exchange name, routing key, mandatory returns, and confirms?
4. **Check queue runtime:** are messages `ready`, `unacked`, expired by TTL/limits, or dead-lettered?
5. **Check the consumer:** is it connected, granted read permission, configured with reasonable prefetch, free of deserialization errors, and handling ack/nack and idempotency?

Never treat an empty queue as proof that a message was never published: the message might have been consumed and acked rapidly, routed to a different queue, dead-lettered, or dropped as unroutable. Correlate message metadata, topology, and runtime metrics before concluding.

## 10. Pre-Production Design Checklist

| Area | Must Be Explicitly Decided |
|---|---|
| Message contract | Event types, JSON schema/versioning, unique ID, content type, field semantics, and payload size limits. |
| Publish contract | Exchange name, routing key, mandatory returns, and publisher confirms; handling timeouts and retries. |
| Exchange topology | Exchange type, durability, bindings, and routing conventions. |
| Queue topology | Queue type (classic/quorum), durability, TTL/limits, DLX, and auto-delete/exclusive when needed. |
| Consumer contract | Target queue, ack mode, prefetch, retries, idempotency, and poison-message handling. |
| Ownership | Who declares resources, manages policies, and executes topology migrations? |
| Observability/security | Event ID tracing, ready/unacked metrics, DLQ monitoring, vhosts, permissions, TLS, and secret management. |

**Key takeaway:** body, properties, and routing key describe and control **a single message send**; exchanges, queues, bindings, and arguments define **the receiving resources and rules**. Messages flow *through* existing topology. Designing both layers independently yet compatibly keeps RabbitMQ systems in Java or Spring AMQP reliable across schema changes, consumer scaling, queue transitions, and incident recovery.
