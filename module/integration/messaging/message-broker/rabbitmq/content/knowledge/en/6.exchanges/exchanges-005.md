# Topic Exchange and Segment-Based Routing Key Structure

## Learning Objectives

After this lesson, you will be able to:

- Explain how a **topic exchange** routes AMQP 0-9-1 messages using a **routing key** and a **binding key**.
- Distinguish the `*` rule (exactly one segment) from `#` (zero or more segments), including commonly confused edge cases.
- Design hierarchical routing keys, such as `commerce.order.created.v1`, so services select events to receive without depending on body content.
- Build exchanges, queues, and bindings yourself with **RabbitMQ Java Client** or **Spring AMQP**; explain distribution results across multiple queues.
- Check unroutable messages, avoid overly broad bindings, and prevent routing key changes that break compatibility.

## 1. Problem Statement: Different Services Care About Different Events

Suppose an e-commerce system uses RabbitMQ as a message broker between services:

- **Order Service** emits order creation, cancellation, and completion events.
- **Billing Service** only needs order creation events to generate invoices.
- **Notification Service** needs all order status changes belonging to a given contract version.
- **Analytics Service** needs business events across multiple domains.

If the publisher sends messages directly to each application address, Order Service must know which services exist and is impacted whenever a consumer is added or changed.

With RabbitMQ, the publisher sends **one message to an exchange**, e.g., `lab.events`, with routing key `commerce.order.created.v1`. RabbitMQ evaluates the **bindings** between the exchange and queues to decide which queues receive the message. Services read from their own queues at their own pace.

A **topic exchange** fits this scenario because it routes based on **multi-segment patterns**, allowing consumers to subscribe to one exact event type, a group of events, or an entire business domain.

## 2. How Does a Topic Exchange Work?

### 2.1. Distinguishing Four Components

| Component | Created or Used By | Function |
|---|---|---|
| **Topic exchange** | Declared in RabbitMQ with type `topic` | Receives messages and matches routing keys against binding keys |
| **Routing key** | Provided by the publisher when publishing | A concrete string, e.g., `commerce.order.created.v1` |
| **Binding key / pattern** | Person configuring the binding between exchange and queue | Patterns such as `commerce.order.*.v1` or `commerce.#` |
| **Queue** | Where consumers pull messages from | Holds routed messages per configuration and storage capability |

The publisher **does not send directly to consumers**. It sends to the exchange along with a routing key. The exchange decides whether the message enters one or more queues based on bindings.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"routing key: commerce.order.created.v1"| E{"Topic exchange<br/>lab.events"}
    E -->|"commerce.order.created.v1"| B[("lab.billing")]
    E -->|"commerce.order.*.v1"| N[("lab.notifications")]
    E -->|"commerce.#"| A[("lab.analytics")]
    B --> BC["Billing consumer"]
    N --> NC["Notification consumer"]
    A --> AC["Analytics consumer"]
```

In this example, the same message matches **three bindings** and is placed into **three different queues**. Each queue can have its own consumers and processing policies.

**Do not confuse two models:**

1. **Multiple queues bound:** a single publish can place a message into each matching queue; this is how independent business systems receive the same event.
2. **Multiple consumers on the same queue:** consumers typically compete for messages to share load; not every consumer receives a copy.

If the **same queue** has multiple bindings that all match one publish, RabbitMQ normally **routes only one copy of that publish into that queue**. This rule does not eliminate duplicate risks when publishers resend or consumers receive redeliveries.

### 2.2. How Does Topic Exchange Differ from Direct and Fanout?

| Exchange Type | Routing Principle | Example |
|---|---|---|
| **Direct** | Publisher routing key matches binding key **exactly** | Receives only `commerce.order.created.v1` |
| **Topic** | Matches segments and wildcards `*`, `#` in binding key | Receives `commerce.order.*.v1` |
| **Fanout** | Distributes to all bound queues, ignoring routing key | Every bound queue receives it |
| **Headers** | Evaluates conditions on AMQP headers instead of routing key | Routes by configured header groups |

**Topic exchanges do not read the JSON body to route.** If the body has `{"eventType":"order.created"}` while the publisher sets routing key `commerce.payment.failed.v1`, the topic exchange still evaluates the **published routing key**, without rewriting it from `eventType` in JSON.

## 3. Segment-Based Routing Key Structure

### 3.1. Dots Separate Words (*Segments*)

In the topic exchange model, a routing key is a string made of multiple **segments** (*words/segments*) separated by dots `.`.

Example:

```text
commerce.order.created.v1
   │      │      │     │
   │      │      │     └── Data contract version
   │      │      └──────── Action or event type
   │      └─────────────── Entity / business group
   └────────────────────── Business domain
```

This is a **design convention chosen by the application team**, not a mandatory RabbitMQ structure. RabbitMQ only requires the routing key to be a string; topic exchanges use dots to match segments.

Example `<domain>.<entity>.<event>.<schema-version>` convention:

| Routing Key | Meaning |
|---|---|
| `commerce.order.created.v1` | Order created, V1 contract |
| `commerce.order.cancelled.v1` | Order cancelled, V1 contract |
| `commerce.order.paid.v1` | Order paid, V1 |
| `commerce.payment.failed.v1` | Payment failed, V1 |
| `commerce.inventory.reserved.v1` | Inventory reserved, V1 |
| `commerce.order.created.v2` | Order creation event using V2 contract |

When using a four-segment convention, keep the **count and meaning of each segment stable**. If another team sends `commerce.order.payment.failed.v1` with five segments, a four-segment binding `commerce.order.*.v1` will **not match**, even though visually it looks like it belongs to the Order group.

### 3.2. Naming Rules for Maintainability

A consistent convention should be agreed upon across the system:

- Use lowercase with short, stable names like `order`, `payment`, `created`, `cancelled`.
- Each segment carries **one clear meaning**: domain, entity, action, version; do not swap positions when new services emerge.
- Prefer business-meaningful terms over class names, method names, or team names. Service names may change, while business events should remain stable.
- Avoid empty segments (`commerce..created.v1`), extra dots, or characters that obscure segment boundaries.
- Avoid putting emails, phone numbers, tokens, user IDs, or secrets into routing keys: this metadata can appear in logs, tracing, and monitoring systems.
- Avoid embedding per-message changing values (such as a different `orderId` per order) in routing keys unless routing by that specific value is required. Detailed business values belong in the **body** or controlled metadata.
- If versioning is represented, explicitly define the event's **schema version**; do not substitute RabbitMQ version or app deployment version.

In AMQP 0-9-1, the routing key field uses the `shortstr` type with a **255-byte** limit. Keep keys short and stable; the limit is measured in bytes, not visible characters.

## 4. Two Wildcards: `*` and `#`

RabbitMQ topic exchanges use two wildcards **in binding keys**:

- **`*`** matches **exactly one segment**.
- **`#`** matches **zero or more segments**.

Non-wildcard words must match **exactly**, including letter casing.

### 4.1. Wildcard `*`: Exactly One Segment

Binding:

```text
commerce.order.*.v1
```

Following routing keys:

| Routing Key | Matches? | Reason |
|---|---|---|
| `commerce.order.created.v1` | Yes | `*` matches `created` |
| `commerce.order.cancelled.v1` | Yes | `*` matches `cancelled` |
| `commerce.order.paid.v1` | Yes | `*` matches `paid` |
| `commerce.order.created.v2` | No | Final segment differs from `v1` |
| `commerce.order.created.domestic.v1` | No | Has **one extra segment** compared to the pattern |
| `commerce.order.v1` | No | Missing segment at the `*` position |
| `commerce.payment.created.v1` | No | `payment` does not match fixed word `order` |

Do not confuse `*` with "any character sequence, including dots" like filename globs. In RabbitMQ topic exchanges, it matches **one word between dots**.

### 4.2. Wildcard `#`: Zero or More Segments

Binding:

```text
commerce.order.#
```

| Routing Key | Matches? | Reason |
|---|---|---|
| `commerce.order` | Yes | `#` matches **0** segments |
| `commerce.order.created` | Yes | `#` matches one segment |
| `commerce.order.created.v1` | Yes | `#` matches two segments |
| `commerce.order.fulfillment.shipped.v1` | Yes | `#` matches many segments |
| `commerce.payment.created.v1` | No | Fixed segment `order` does not match |
| `other.commerce.order.created.v1` | No | Routing key does not start with `commerce.order` |

Often-forgotten detail: **`#` can match zero segments**, so `commerce.order.#` also matches `commerce.order`. If you only want keys with at least one segment afterward, use `commerce.order.*` (for one) or `commerce.order.*.#` (for one or more).

### 4.3. Combining `*` and `#`

| Binding Key | Meaning | Matching Examples |
|---|---|---|
| `commerce.*.created.v1` | Creation event for any single-segment entity | `commerce.order.created.v1` |
| `commerce.order.*.v1` | Any single-segment action for order, V1 only | `commerce.order.cancelled.v1` |
| `commerce.#` | All keys starting with the commerce domain | `commerce.payment.failed.v1` |
| `#.created.v1` | Created V1 event at the end of key | `commerce.order.created.v1`, `created.v1` |
| `commerce.order.*.#` | At least one segment after `commerce.order` | `commerce.order.created`, `commerce.order.created.v2` |
| `#` | Any valid topic routing key | Every event that exchange receives |

**Wildcards belong in binding keys.** Publishers should emit **concrete routing keys** such as `commerce.order.created.v1`, rather than sending a pattern `commerce.order.*.v1` expecting RabbitMQ to expand wildcards.

## 5. Complete Routing Exercise

We declare a `topic` exchange `lab.events` with three queues:

| Queue | Binding Key | Processing Group |
|---|---|---|
| `lab.billing` | `commerce.order.created.v1` | Receives only V1 order creation to issue documents |
| `lab.notifications` | `commerce.order.*.v1` | Receives any V1 order event with exactly one action segment |
| `lab.analytics` | `commerce.#` | Receives every event in the commerce domain |

When the publisher emits different routing keys, predict:

| Published Routing Key | Billing | Notifications | Analytics |
|---|:---:|:---:|:---:|
| `commerce.order.created.v1` | ✓ | ✓ | ✓ |
| `commerce.order.cancelled.v1` | – | ✓ | ✓ |
| `commerce.payment.failed.v1` | – | – | ✓ |
| `commerce.order.created.v2` | – | – | ✓ |
| `commerce.order.fulfillment.shipped.v1` | – | – | ✓ |
| `warehouse.stock.low.v1` | – | – | – |

Explanation:

- Billing uses an **exact binding** so it only receives `commerce.order.created.v1`.
- Notifications uses `*` so it neither receives V2 nor keys with the extra `fulfillment` segment.
- Analytics uses `commerce.#` so it receives every event starting with `commerce`, regardless of trailing segment count.
- Key `warehouse.stock.low.v1` matches none of the example bindings. If the exchange has no other bindings and no alternate exchange configured, the message is **unroutable** and goes to no queue.

If one queue binds both `commerce.order.created.v1` and `commerce.order.*.v1`, a message with key `commerce.order.created.v1` is placed in that queue **only once per publish**. However, if the publisher publishes twice or a message is redelivered, consumers can still receive duplicates.

## 6. RabbitMQ Java Client Hands-On

The example uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), a RabbitMQ node with an AMQP 0-9-1 listener on `localhost:5672`, and vhost `rabbitmq_lab`.

In the lab account setup, user `lab_student` has permissions on resources prefixed with `lab.`. Therefore all exchange and queue names below start with `lab.`. The `RABBITMQ_PASSWORD` environment variable holds the password to avoid hardcoding secrets.

### 6.1. Declaring Topic Exchange, Bindings, and Publishing

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class TopicExchangeLab {
    private static final String EXCHANGE = "lab.events";
    private static final String ROUTING_KEY = "commerce.order.created.v1";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare("lab.billing", true, false, false, null);
            channel.queueDeclare("lab.notifications", true, false, false, null);
            channel.queueDeclare("lab.analytics", true, false, false, null);

            channel.queueBind(
                    "lab.billing", EXCHANGE, "commerce.order.created.v1");
            channel.queueBind(
                    "lab.notifications", EXCHANGE, "commerce.order.*.v1");
            channel.queueBind(
                    "lab.analytics", EXCHANGE, "commerce.#");

            // Observe mandatory publish when there is no route.
            channel.addReturnListener((replyCode, replyText, exchange,
                    routingKey, properties, body) -> {
                System.err.println(
                        "Unroutable: " + routingKey + " (" + replyText + ")");
            });

            byte[] body = (
                    "{\"eventId\":\"evt-1001\","
                    + "\"orderId\":\"ord-9001\","
                    + "\"schemaVersion\":1}"
            ).getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-1001")
                            .deliveryMode(2)
                            .build();

            channel.confirmSelect();
            channel.basicPublish(
                    EXCHANGE, ROUTING_KEY, true, properties, body);
            channel.waitForConfirmsOrDie(5_000);

            System.out.println("Broker confirmed publish of " + ROUTING_KEY);
        }
    }
}
```

Key lines:

1. `exchangeDeclare(..., TOPIC, true)` declares a durable **topic** exchange.
2. `queueDeclare` declares three separate queues; each queue owns its own consumption process and backlog.
3. `queueBind` sets the **binding pattern**. RabbitMQ matches these patterns against `ROUTING_KEY` when the publisher sends.
4. `basicPublish(EXCHANGE, ROUTING_KEY, true, ...)` publishes to the exchange with the **mandatory** flag enabled to request a return when it cannot be routed to any queue.
5. `addReturnListener` receives returned messages when unroutable. In real systems, handle returned outcomes reliably.
6. `confirmSelect` and `waitForConfirmsOrDie` illustrate **publisher confirms**. Confirms **do not replace** observing returned messages to detect misrouting, and **do not prove the consumer succeeded in business processing**.

In the example, routing key `commerce.order.created.v1` matches all three bindings, so the broker puts the message in all three queues. To test the **unroutable** case, change the published routing key to `warehouse.stock.low.v1` in a lab run; the return callback will show the difference.

**Environment note:** if Java runs in another Docker container, `localhost` is the Java container itself, not RabbitMQ. Replace the hostname with the RabbitMQ service name reachable over the appropriate internal network.

### 6.2. Verifying Queues and Bindings from RabbitMQ

If the RabbitMQ container in the lab is named `rabbitmq-lab`, run:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name destination_kind routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
```

Expected results after the initial publish when **no consumers are reading**:

- Exchange `lab.events` has type `topic`.
- There are three bindings from `lab.events` to `lab.billing`, `lab.notifications`, and `lab.analytics`.
- Each queue should have one `ready` message. If the environment had older messages, actual counts may be higher; if consumers are running, counts may drop quickly.

You can also open RabbitMQ Management (if the management plugin is enabled) to view exchange types, bindings, routing keys, and messages in queues. **Management does not explain body schema contracts on its own**; analyzing JSON still requires tools or applications that understand the payload.

### 6.3. Required Permissions

The lab user must have appropriate permissions to:

- **Configure** exchanges and queues if the program declares topology itself.
- **Write** to the exchange to publish.
- **Read** from queues to consume, along with permissions required for binding operations.

If an application only needs to publish, it is usually best to have infrastructure declare topology beforehand and grant the publisher **only the permissions it needs**. Granting exchange access does not inherently enforce per-routing-key policies; RabbitMQ also offers **topic permissions** that can be configured to restrict routing keys on topic exchanges when finer control is required.

## 7. Equivalent Configuration in Spring AMQP

Spring AMQP lets you define exchanges, queues, and bindings as beans, then publish with `RabbitTemplate` and consume with `@RabbitListener`.

Assuming Spring Boot already has the `spring-boot-starter-amqp` dependency, the following beans use the same topology as the Java Client section:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TopicRoutingConfig {
    @Bean
    TopicExchange labTopic() {
        return new TopicExchange("lab.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("lab.billing").build();
    }

    @Bean
    Queue notificationsQueue() {
        return QueueBuilder.durable("lab.notifications").build();
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable("lab.analytics").build();
    }

    @Bean
    Binding billingBinding(@Qualifier("billingQueue") Queue queue,
                           TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("commerce.order.created.v1");
    }

    @Bean
    Binding notificationsBinding(
            @Qualifier("notificationsQueue") Queue queue,
            TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("commerce.order.*.v1");
    }

    @Bean
    Binding analyticsBinding(@Qualifier("analyticsQueue") Queue queue,
                             TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("commerce.#");
    }
}
```

With these beans, Spring AMQP typically uses `RabbitAdmin` to declare topology in RabbitMQ upon connecting when auto-declaration is properly configured/enabled. If an exchange or queue **already exists with different attributes** (e.g., wrong exchange type), RabbitMQ can reject the redeclaration; inspect existing topology rather than just changing code and hoping the broker swaps exchange types automatically.

An illustrative publisher and listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderEventPublisher {
    private final RabbitTemplate template;

    OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publishCreated(String orderId) {
        template.convertAndSend(
                "lab.events", "commerce.order.created.v1", orderId);
    }
}

@Component
class BillingConsumer {
    @RabbitListener(queues = "lab.billing")
    public void handle(String orderId) {
        // Demo uses String payload; real systems need JSON + schema.
        System.out.println("Billing received: " + orderId);
    }
}
```

This final snippet uses **String** to stay focused on routing. In production systems, design content with `eventId`, `orderId`, `schemaVersion` and serialize UTF-8 JSON using an appropriate converter or build a byte body with explicit properties. **An exchange only routes; it does not guarantee valid content.**

### Spring Boot Connection Configuration in the Lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

Only use `lab_student` if that user was actually created and granted permissions. In other environments, use the account, vhost, and hostname provided by your infrastructure, and protect secrets via environment variables or a secret manager.

## 8. Common Routing Mistakes

### 8.1. Confusing `*` and `#`

Suppose binding `commerce.order.*.v1` misses `commerce.order.payment.failed.v1`. The reason is the routing key has **five segments**, whereas the binding only matches **four**.

Do not fix this by changing every binding to `#`. Reconfirm the convention: does each event have a single-segment action, or does the contract allow multi-level hierarchy? Then pick a pattern with a clear scope.

### 8.2. Publisher Changes Routing Key but Forgets the Binding

Producer V1 used `commerce.order.created.v1`. After upgrading the schema, the producer uses `commerce.order.created.v2` while Billing still binds strictly to V1.

Result: Billing **does not receive V2**. This may be intentional to isolate the new contract, or a deployment bug if Billing was expected to handle V2. Update bindings and consumers **under a compatibility plan**, rather than hastily widening patterns.

### 8.3. Overly Broad Binding Sends Wrong Message Types to Consumer

Binding `commerce.order.#` is fine if the consumer can classify and process all events in the order domain. If a consumer only understands `order.created.v1`, a broad binding can send `cancelled`, `paid`, or `v2` into the same queue.

If the consumer tries to parse everything as an order-created DTO, it can hit schema errors, trigger unnecessary retries, or produce wrong side effects. Keep bindings **scoped strictly to the contract the consumer handles**.

### 8.4. Letter Case Mismatch

`commerce.order.created.v1` and `commerce.Order.created.v1` are two different strings. Topic exchanges match segments case-sensitively and do not lowercase them automatically.

### 8.5. No Matching Queue

When publishing to a topic exchange with **no matching binding**, the message may be dropped if no alternate routing mechanism applies. To detect or handle this:

- The publisher can send with `mandatory=true` and register a **publisher return callback** to receive `basic.return` for messages unroutable to any queue.
- An exchange can be configured with an **alternate exchange** to handle messages unroutable under the current topology.
- Monitor publisher confirms, returns, and unroutable metrics; confirms **do not by themselves prove** the message entered the intended application queue.

When using `mandatory`, do not just set the flag to `true` and ignore the callback; unroutable messages can still be silently missed at the application layer if returns are unhandled.

### 8.6. Confusing Exchange Permissions with Queue Permissions

A user with `write` permission on an exchange does not automatically have `read` permission on a queue. Likewise, declare/bind permissions have their own rules. When seeing `ACCESS_REFUSED`, check the vhost, resource, and specific operation; when messages are missing, check **routing** before concluding permissions are broken.

## 9. Designing Evolvable Routing Keys

### 9.1. Data Contract Conventions

For systems with multiple publishers/consumers and independent deployments, maintain documentation clearly specifying:

```text
Pattern         : <domain>.<entity>.<event>.<schemaVersion>
Example         : commerce.order.created.v1
Exchange        : lab.events (type topic)
Payload         : application/json; UTF-8
Required fields : eventId, orderId, schemaVersion
Version         : v1 in routing key corresponds to schemaVersion=1 in body
```

If version appears in both the key and the body, consumers or a validation layer should **verify they are consistent**. RabbitMQ does not compare `v1` in the routing key against `schemaVersion:1` in JSON.

### 9.2. Avoid Uncontrolled Wildcard Expansion on Schema Changes

For example:

| Binding | When Producer Moves to V2 |
|---|---|
| `commerce.order.created.v1` | Does not receive V2; requires planned update |
| `commerce.order.created.*` | **Automatically receives V2**, even if consumer doesn't support it yet |
| `commerce.order.*.v1` | Receives V1 order events; excludes V2 |
| `commerce.order.#` | Can receive many types, including V2 and longer key structures |

Thus, a broad binding is a **consumer-side commitment**: the application must be able to recognize and process all message types accepted by the pattern, including future ones.

For breaking contract changes, one strategy is **upgrading consumers first to read both V1 and V2**, testing against the V1 backlog, and then switching the publisher. Another strategy is **splitting queues/bindings by version** during transition, so each group handles its supported contract.

### 9.3. Do Not Put All Business Logic into the Routing Key

The routing key should only express factors needed for **routing**. Putting too much data in the key causes:

- Hard-to-read patterns prone to misconfiguration.
- Explosive variant growth, reducing observability.
- Exposure risk of sensitive data in logs and admin tools.
- Consumer coupling to volatile data naming.

For example, an order creation event should use key `commerce.order.created.v1`, while `orderId`, `customerId`, shipping address, total amount, and related data live in the body with proper schema and security. If regional routing is needed, add a region segment **only when truly required**, and update all binding patterns to avoid segment count mismatches.

## 10. Reliability, Load Limiting, and Operations

Topic exchanges solve **selecting which queues receive a message**. For a RabbitMQ system to run reliably, several other layers must be designed:

| Goal | Related Mechanism | Limitation |
|---|---|---|
| Publisher knows broker confirmed publish | Publisher confirms | Does not replace returned-message handling or business outcome |
| Consumer finishes work before completing delivery | Consumer acknowledgements | Connection loss before ack can cause message redelivery |
| Avoid duplicate processing on retry/redelivery | Idempotency by `eventId` or business key | RabbitMQ does not implement business idempotency automatically |
| Handle malformed payload / invalid schema | Bounded retries and dead-lettering | DLQ must be configured; do not requeue infinitely |
| Node fault tolerance as required | Queue type/durability/quorum queues | Does not change how topic exchange wildcards work |
| Consumer load limiting | Prefetch, concurrency, queue limits, backpressure | Binding `#` can flood a queue beyond its processing capacity |
| Access isolation | Vhost, user, resource permissions, topic permissions if needed | Does not mean routing key contents are authenticated data |
| Observability and recovery | Metrics, logs, connection/channel recovery, cluster monitoring | Cannot conclude "message processed" just because exchange routed it |

An overly broad binding like `#` can cause a queue to receive **every message on the exchange**. This increases backlog, disk I/O, and messages needing parsing/discarding; when multiple queues receive copies, storage/consumption resources scale with the number of routed queues. Only create bindings matching application needs and monitor ready/unacked counts, publish/deliver/ack rates, and dead-letter queues.

As scale grows, a topic exchange remains just one piece of the architecture: evaluate queue type (classic/quorum), connection/channel counts, resource limits, permissions, and cluster operations. A clean topology designed upfront significantly cuts routing debugging and version rollout costs.

## 11. Self-Check Exercises

### Exercise 1 — Predict Wildcards

Given routing key `commerce.order.created.v1`, determine whether each binding matches:

1. `commerce.order.created.v1`
2. `commerce.order.*.v1`
3. `commerce.*.created.v1`
4. `commerce.order.#`
5. `commerce.order.*`
6. `#.created.v1`
7. `commerce.payment.#`

**Answers:** (1), (2), (3), (4), and (6) match; (5) does not match because it lacks one segment; (7) does not match because it specifies `payment` instead of `order`.

### Exercise 2 — Design Bindings for Three Consumer Groups

Propose bindings for:

- Billing receives only V1 order creation events.
- Notifications receives all V1 order events with exactly one action word.
- Analytics receives all events in the commerce domain.

**Hint:** `commerce.order.created.v1`, `commerce.order.*.v1`, and `commerce.#` respectively. Each group should have its own queue if independent receipt is required.

### Exercise 3 — Explain Missing Events at Consumer

Producer publishes `commerce.order.shipped.v2` while queue `lab.notifications` only binds `commerce.order.*.v1`. Widening the pattern to `commerce.order.*.*` would make the queue receive V2 messages.

**Question:** should the binding be changed immediately?

**Hint:** Only when the consumer already supports the V2 schema and the meaning of `shipped`. Otherwise, upgrade the consumer or separate versions/queues first.

### Exercise 4 — Self-Check with RabbitMQ Management

In the lab vhost, create the topic exchange and three queues from Section 5. Publish `commerce.order.created.v1`, `commerce.payment.failed.v1`, and `warehouse.stock.low.v1` in order. Observe message counts in each queue and compare against the prediction table.

**Hint:** the first message enters all three queues, the second enters only Analytics, and the third enters no queue in the sample topology; if `mandatory` is enabled and returns are handled, the publisher can detect the unroutable case.

### Exercise 5 — One Queue with Two Matching Bindings

Add binding `commerce.order.#` to queue `lab.notifications`, which already has binding `commerce.order.*.v1`. Publish `commerce.order.created.v1` once.

**Question:** how many times is the message routed into `lab.notifications`?

**Answer:** One copy for this publish even though both bindings match. If the application publishes twice or the consumer encounters redelivery, duplicate handling is still required.

## 12. Quick Review Questions

**Question 1.** Does `*` in a topic binding match `created.domestic`?

**Answer:** No, because that is two segments. `*` only matches one segment.

**Question 2.** Does `commerce.order.#` match `commerce.order`?

**Answer:** Yes, because `#` matches zero or more segments.

**Question 3.** Does setting `eventType=order.created` in the JSON body make a topic exchange route by that name?

**Answer:** No. Topic exchanges evaluate the routing key supplied with the publish operation, without reading the JSON body.

**Question 4.** When multiple consumers read the same queue, do all of them receive a copy of every message?

**Answer:** No. Consumers on the same queue typically share deliveries; for independent receipt by groups, separate queues are needed.

**Question 5.** Does a publisher confirm prove the consumer finished processing the message?

**Answer:** No. Confirm only reflects broker acknowledgement of the publish at the corresponding boundary; routing, delivery, and business processing must be checked separately.

**Question 6.** Why can pattern `commerce.order.created.*` be dangerous when adding schema V2?

**Answer:** It receives both V1 and V2 even though the consumer might only understand V1, so compatibility planning and consumer verification are required before widening patterns.

## 13. Summary

A **topic exchange** routes messages using **multi-segment routing keys** and **pattern-based binding keys**. Dots `.` separate segments; `*` matches exactly one segment, while `#` matches zero or more segments. Pattern choice determines which queues receive a message, and does not replace consumer acknowledgements or business logic.

In asynchronous RabbitMQ messaging systems, design a stable routing key convention like `<domain>.<entity>.<event>.<schemaVersion>`, scope bindings strictly to each consumer group, test matching/non-matching edge cases, and manage version changes carefully. Combining clear exchange–queue–binding structures with **Java Client/Spring AMQP**, publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, backpressure, security, and cluster monitoring makes integration flows easier to scale and operate.