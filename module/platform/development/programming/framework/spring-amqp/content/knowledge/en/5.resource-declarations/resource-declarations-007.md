# @QueueBinding, @Queue, and @Exchange on Listeners in Spring AMQP

In RabbitMQ, **producers send messages to an exchange**, the exchange uses **bindings** to route messages to one or more **queues**, and consumers read messages from queues. A listener that only knows a queue name does not by itself explain where the queue came from, which exchange it belongs to, or which routing key the binding uses. Spring AMQP allows declaring topology directly on a `@RabbitListener` method using `@QueueBinding`, `@Queue`, and `@Exchange`. That way, the message receiver can also declare the resources it depends on.

This lesson belongs to the **Resource Declarations** chapter of the **SPRING_AMQP** module. It is foundational knowledge when integrating RabbitMQ with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings—from basic routing configuration to designing delivery confirmations, retries, dead-lettering, and reliable asynchronous system observability.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Accurately describe the responsibilities of `@Queue`, `@Exchange`, `@QueueBinding`, and `@RabbitListener`.
- Declare queues, exchanges, and bindings directly on listeners, including direct, topic, fanout, and headers exchanges.
- Distinguish `queues`, `queuesToDeclare`, and `bindings` to choose the right declaration style.
- Understand resource lifecycles, the role of `RabbitAdmin`, and errors when code topology conflicts with existing broker resources.
- Design proper configurations for shared queues, temporary queues, dead-lettering, and multiple instances; verify real message flows instead of checking only that code compiles.

## 2. Separating Four Concepts: Queue, Exchange, Binding, and Listener

~~~mermaid
flowchart LR
    P["OrderPublisher<br/>RabbitTemplate"] -->|"exchange=orders.events<br/>routingKey=order.created"| E["Topic exchange<br/>orders.events"]
    E -->|"Binding key:<br/>order.created"| Q["Durable queue<br/>orders.created.q"]
    Q --> L["@RabbitListener<br/>handleOrderCreated"]
~~~

| Concept | Role in RabbitMQ | Related Annotation |
|---|---|---|
| **Exchange** | Receives messages published by producers and routes them by exchange type | `@Exchange` |
| **Queue** | Holds messages waiting to be processed by consumers | `@Queue` |
| **Binding** | Links a queue to an exchange; may include a routing key or arguments | `@QueueBinding` |
| **Listener** | Container/method pulling deliveries from a queue and running business logic | `@RabbitListener` |

Key takeaway: **a listener consumes from a queue, never directly from an exchange**. `@QueueBinding` describes the queue–exchange relationship, while `@RabbitListener` specifies which method processes deliveries from that queue.

A publish call takes `exchange` and `routingKey` parameters; these are not a queue name. The producer only needs to know the appropriate publish target, while consumers and topology decide where messages are received.

## 3. Complete Example: Declaring Directly on `@RabbitListener`

Suppose the checkout service emits an `OrderCreated` event to topic exchange `orders.events` with routing key `order.created`. A worker needs to receive this event through a durable queue `orders.created.q`.

~~~java
import org.springframework.amqp.core.ExchangeTypes;
import org.springframework.amqp.rabbit.annotation.Exchange;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.QueueBinding;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {

    @RabbitListener(
        bindings = @QueueBinding(
            value = @Queue(
                value = "orders.created.q",
                durable = "true"
            ),
            exchange = @Exchange(
                value = "orders.events",
                type = ExchangeTypes.TOPIC,
                durable = "true"
            ),
            key = "order.created"
        )
    )
    public void handleOrderCreated(String payload) {
        System.out.println("Received: " + payload);
    }
}
~~~

Key parts of the nested annotations:

1. `@Queue(value = "orders.created.q", durable = "true")`: describes a **fixed-name queue**, expected to survive across application lifecycles and broker restarts per the broker's storage capabilities.
2. `@Exchange(value = "orders.events", type = ExchangeTypes.TOPIC, durable = "true")`: describes a **topic exchange** and its durability property.
3. `@QueueBinding(..., key = "order.created")`: links the queue to the exchange via **binding key** `order.created`.
4. `@RabbitListener(bindings = ...)`: registers a listener container receiving messages from the declared queue.

With a suitable container and converter, the listener method can accept `String`, a POJO, or `Message`. In this example, the publisher can send a string via `RabbitTemplate.convertAndSend`; deserializing JSON into a POJO requires configuring a matching message converter and is not decided by `@QueueBinding`.

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
            "orders.events",
            "order.created",
            "OrderCreated:" + orderId
        );
    }
}
~~~

If the exchange, queue, and binding have been declared successfully in **the same virtual host**, the message in the producer example will reach queue `orders.created.q`. If the binding is missing or a non-matching routing key is used, the listener method will not receive that message.

## 4. What Does Each Annotation Configure?

### 4.1. `@Queue`: name, durability, exclusivity, and deletion timing

Common parameters:

| Property | Example | Explanation |
|---|---|---|
| `value` | `"orders.created.q"` | Queue name; should be fixed for business queues that need monitoring |
| `durable` | `"true"` | Broker retains queue definition across restarts, depending on broker operation |
| `exclusive` | `"false"` | Whether other connections may use the queue or only the declaring connection |
| `autoDelete` | `"false"` | Whether the broker deletes the queue automatically per RabbitMQ auto-delete conditions |
| `arguments` | `@Argument(name = "...", value = "...")` | Advanced parameters such as TTL, DLX, max priority, queue type |

Boolean annotation attributes are written as **strings**, such as `durable = "true"`. This is Spring AMQP's annotation syntax, not direct Java boolean passing. Explicitly declare attributes important to resource lifecycles instead of guessing defaults when reading code or upgrading versions.

**A durable queue does not mean every message is durable.** Message durability also depends on delivery mode, RabbitMQ storage/replication policies, publisher confirms, and system failures. A durable queue is only one part of reliability design.

If you omit a name on `@Queue`, e.g., `value = @Queue`, Spring AMQP can create an **anonymous queue** with an auto-generated name that is non-durable, exclusive, and auto-delete. This is useful for per-instance temporary subscriptions; it is unsuitable if a stable message backlog must remain after the service disconnects.

### 4.2. `@Exchange`: name and routing rules

~~~java
@Exchange(
    value = "orders.events",
    type = ExchangeTypes.TOPIC,
    durable = "true",
    autoDelete = "false"
)
~~~

| Property | Meaning |
|---|---|
| `value` | Exchange name on the broker |
| `type` | Exchange type: direct, topic, fanout, headers... |
| `durable` | Whether the exchange definition should survive restarts |
| `autoDelete` | Allows the broker to delete the exchange when auto-delete conditions are met |
| `arguments` | Extended arguments if supported by the exchange type/plugin |

An exchange **does not store messages for consumers to read directly**. It decides how messages are routed to queues. Do not confuse a durable exchange with messages being stored durably.

### 4.3. `@QueueBinding`: connecting two resources

~~~java
@QueueBinding(
    value = @Queue(value = "orders.created.q", durable = "true"),
    exchange = @Exchange(
        value = "orders.events",
        type = ExchangeTypes.TOPIC
    ),
    key = "order.created"
)
~~~

Here:

- `value` describes the **queue** in the binding.
- `exchange` describes the **exchange**.
- `key` is the **binding key**, interpreted by RabbitMQ according to the exchange type.
- `arguments` (if used) are parameters of the **binding**, distinct from `arguments` inside `@Queue` or `@Exchange`.

These annotations describe RabbitMQ resources. They do not handle business error handling, acknowledgements, or listener retries.

## 5. `@RabbitListener`: `queues`, `queuesToDeclare`, or `bindings`?

Spring AMQP offers three common ways to specify target queues. Choose based on who owns the topology and what level of declaration is needed.

| Approach | Effect | Suitable When |
|---|---|---|
| `@RabbitListener(queues = "orders.created.q")` | Listener **references a named queue**; this expression itself does not declare queues/exchanges/bindings | Queue is pre-declared by `@Bean`, infrastructure, or another service |
| `@RabbitListener(queuesToDeclare = @Queue(...))` | Provides a queue definition to register for declaration | Only a queue is needed or publishing goes through the default exchange |
| `@RabbitListener(bindings = @QueueBinding(...))` | Declares the entire queue, exchange, and binding relationship in the annotation | The listener owns or explicitly advertises its message route |

Example consuming from an existing queue:

~~~java
@RabbitListener(queues = "billing.payment.q")
public void processPayment(String body) {
    // Handle payment event.
}
~~~

Example declaring a queue and receiving via the default exchange:

~~~java
@RabbitListener(
    queuesToDeclare = @Queue(
        value = "notification.simple.q",
        durable = "true"
    )
)
public void receiveNotification(String body) {
    // Handle notification.
}
~~~

RabbitMQ has a **default exchange** (empty name, special direct exchange) that automatically binds to every queue by the queue's own name. Thus, in the `queuesToDeclare` example, a producer can publish to the empty exchange with routing key `notification.simple.q`, provided the queue already exists. If a custom topic/fanout exchange is required, declare a separate binding via `@QueueBinding` or another mechanism.

You do not need to supply `queues`, `queuesToDeclare`, and `bindings` simultaneously on one listener to "make sure it works"; pick one strategy matching your topology. In systems using IaC or independent resource provisioning, `queues` usually separates declaration responsibility from consumption responsibility cleanly.

## 6. Routing for Each Exchange Type

### 6.1. Direct exchange: key must match

~~~java
@RabbitListener(bindings = @QueueBinding(
    value = @Queue(value = "payment.authorized.q", durable = "true"),
    exchange = @Exchange(
        value = "payments.direct",
        type = ExchangeTypes.DIRECT,
        durable = "true"
    ),
    key = "payment.authorized"
))
public void onAuthorized(String body) {
    // ...
}
~~~

With a **direct exchange**, messages with routing key `payment.authorized` match this queue's binding; `payment.failed` does not match without a corresponding binding.

### 6.2. Topic exchange: wildcard support

~~~java
@RabbitListener(bindings = @QueueBinding(
    value = @Queue(value = "orders.audit.q", durable = "true"),
    exchange = @Exchange(
        value = "orders.events",
        type = ExchangeTypes.TOPIC,
        durable = "true"
    ),
    key = { "order.created", "order.cancelled", "shipment.#" }
))
public void auditOrderEvents(String body) {
    // ...
}
~~~

In a **topic exchange**, `*` represents exactly one dot-separated segment; `#` represents zero or more segments. With binding `shipment.#`, messages `shipment.created`, `shipment.vn.delivered`, and `shipment` can all match. The two keys `order.created` and `order.cancelled` create corresponding bindings for the same queue.

Point to remember: wildcards in binding keys have meaning for **topic exchanges**; do not expect a direct exchange to automatically interpret wildcards with topic semantics.

### 6.3. Fanout exchange: ignores routing key

~~~java
@RabbitListener(bindings = @QueueBinding(
    value = @Queue,
    exchange = @Exchange(
        value = "alerts.broadcast",
        type = ExchangeTypes.FANOUT,
        durable = "true"
    )
))
public void receiveBroadcast(String body) {
    // ...
}
~~~

Unnamed `@Queue` here creates a temporary queue for the listener; each instance can receive its own queue. **Fanout** copies routing to all bound queues without using routing keys. Suitable for temporary subscribers receiving broadcast notifications while running.

However, if every service replica creates its own temporary queue, **every replica can process the same event**. This differs from multiple replicas listening on **one fixed-name queue**, where deliveries are distributed across consumers on that queue. If business logic requires processing only once per consumer group, choose an appropriate shared queue rather than creating an anonymous queue per replica.

### 6.4. Headers exchange: matching application headers

~~~java
import org.springframework.amqp.rabbit.annotation.Argument;

@RabbitListener(bindings = @QueueBinding(
    value = @Queue(value = "orders.vn.mobile.q", durable = "true"),
    exchange = @Exchange(
        value = "orders.by-header",
        type = ExchangeTypes.HEADERS,
        durable = "true"
    ),
    arguments = {
        @Argument(name = "x-match", value = "all"),
        @Argument(name = "region", value = "vn"),
        @Argument(name = "channel", value = "mobile")
    }
))
public void onVietnamMobileOrder(String body) {
    // ...
}
~~~

In a **headers exchange**, `arguments` on `@QueueBinding` defines matching conditions. `x-match = all` requires all declared conditions to match together; `x-match = any` means matching just one condition in the group suffices. `x-match` is a binding argument, **not** a header the producer must attach to the message.

The producer can send:

~~~java
rabbitTemplate.convertAndSend(
    "orders.by-header",
    "",
    "OrderCreated:O-1001",
    message -> {
        message.getMessageProperties().setHeader("region", "vn");
        message.getMessageProperties().setHeader("channel", "mobile");
        return message;
    }
);
~~~

In a headers exchange, the routing key does not participate in standard routing conditions; the `region` and `channel` headers decide the outcome. With direct/topic/fanout exchanges, merely attaching these two headers **does not automatically create** corresponding routing.

## 7. Declaration Lifecycle on the Broker: Annotations Are Only Descriptions

Java annotations are **application metadata**. For exchanges, queues, and bindings to actually exist on RabbitMQ, the application needs a suitable declaration mechanism, typically `RabbitAdmin` (an `AmqpAdmin` implementation) configured by Spring Boot/Spring AMQP and connected to the broker.

~~~mermaid
sequenceDiagram
    participant Boot as Spring application
    participant Ann as @RabbitListener / annotations
    participant Admin as RabbitAdmin / declaration infrastructure
    participant Broker as RabbitMQ broker
    Boot->>Ann: Discover listener
    Ann->>Admin: Register topology declarations
    Admin->>Broker: Declare exchange, queue, binding
    Broker-->>Admin: Success or declaration error
    Boot->>Broker: Start consuming from queue
    Broker-->>Boot: Delivery when messages arrive
~~~

In a Spring Boot project with `spring-boot-starter-amqp`, most basic setup can be auto-configured, yet **automatic declaration** still depends on having an appropriate `AmqpAdmin`, auto-declaration settings, a connection to the broker, and account permissions. If an application disables dynamic declaration, runs with listeners disabled from starting, or manages topology externally, annotations cannot force the broker to auto-create resources.

Important operational considerations:

1. Exchanges, queues, and bindings belong to a specific **virtual host**. The same name in two virtual hosts refers to two separate resources.
2. The application account needs proper permissions to declare and use the topology. Publish/consume permissions do not imply resource-configuration permissions.
3. Resource declaration is generally idempotent **when properties are compatible**. Redeclaring an existing queue name with different durability, exclusivity, auto-delete, or certain arguments may be rejected by RabbitMQ.
4. For multiple replicas to declare the same topology, they must use **the same set of properties**; if replicas run differing configuration versions, the broker may return an error equivalent to `PRECONDITION_FAILED` (inequivalent argument).
5. If a queue is deleted while the application is running, redeclaration behavior depends on admin/container/recovery configuration. Do not rely on "having an annotation means the queue is guaranteed to revive immediately".

### Why can't an existing queue be altered using annotations alone?

For example, queue `orders.created.q` was already created with `durable = false`; you edit the code to `durable = "true"` and restart. The broker can reject the redeclaration because the queue definition is **incompatible**. Editing source code does not equate to a topology migration on the broker.

For queues holding production messages, deleting/recreating can cause data loss or disruption. You need a resource migration plan and controlled traffic/message cutover; never try "deleting the old queue to clear the error" in a live environment.

## 8. Fixed Queues vs. Temporary Queues: Choosing by Business Requirements

| Criterion | Named durable queue | Anonymous temporary queue |
|---|---|---|
| `@Queue` example | `@Queue(value = "orders.created.q", durable = "true")` | `@Queue` |
| Name | Fixed by topology contract | Typically auto-generated |
| Lifecycle | Suits processing work even when consumers are temporarily absent | Suits subscribing while an instance is active |
| Multiple replicas listening | Compete to consume from **the same queue** | Typically **each instance gets its own queue** |
| Fanout broadcast | Each subscriber group should have its own stable queue if backlog is needed | Each instance can receive a copy while online |
| When to use | Order fulfillment, payment, notification tasks needing retry/backlog | Debug subscribers, temporary sessions, events not needing offline retention |

For example: three replicas of `order-worker` all listening on queue `orders.created.q` distribute load across one work stream. Conversely, if three replicas use anonymous `@Queue` attached to a fanout exchange, each replica can receive the same event—suitable for broadcasts, yet risking unintended duplicate business processing.

Note: A durable queue still depends on how messages are published, broker configuration, and application safeguards. `durable = "true"` does not create an exactly-once guarantee.

## 9. `@Argument`: Configuring TTL, Dead-Lettering, and Header Bindings

The `@Argument` annotation passes arguments at **three different levels**:

| Where Declared | Argument Example | Purpose |
|---|---|---|
| `@Queue(arguments = ...)` | `x-message-ttl`, `x-dead-letter-exchange` | Queue properties/policies |
| `@Exchange(arguments = ...)` | Extended exchange/plugin parameters | Exchange parameters |
| `@QueueBinding(arguments = ...)` | `x-match`, `region` header | Binding condition parameters, especially headers exchanges |

### Example of a queue with message TTL and dead-letter exchange

~~~java
import org.springframework.amqp.rabbit.annotation.Argument;

@RabbitListener(bindings = @QueueBinding(
    value = @Queue(
        value = "orders.processing.q",
        durable = "true",
        arguments = {
            @Argument(
                name = "x-message-ttl",
                value = "60000",
                type = "java.lang.Integer"
            ),
            @Argument(
                name = "x-dead-letter-exchange",
                value = "orders.dlx"
            )
        }
    ),
    exchange = @Exchange(
        value = "orders.events",
        type = ExchangeTypes.TOPIC,
        durable = "true"
    ),
    key = "order.created"
))
public void handleOrder(String payload) {
    // ...
}
~~~

Notes you must not overlook:

- `x-message-ttl = 60000` caps message age in **this queue** in milliseconds. It is not a timeout on the listener method.
- `type = "java.lang.Integer"` expresses the TTL value in the numeric type the broker expects. Sending TTL as a string with the wrong field-table type may cause broker rejection or unexpected behavior.
- `x-dead-letter-exchange = "orders.dlx"` only **specifies the dead-letter target**. For messages to actually reach a DLQ, the `orders.dlx` exchange and corresponding queue/binding must exist along with required permissions.
- Expired messages, rejected/nacked messages, or messages exceeding queue limits can be dead-lettered per RabbitMQ rules and actual configuration. `@RabbitListener` does not automatically create retry delays, backoff, or guarantee failed messages enter the DLQ.
- If a listener consumes a message before TTL expires, TTL does not "delay processing" of the message. A queue meant for **delayed retry via TTL/DLX** typically **should not have a listener consuming directly on the retry queue itself**; retry topology is a separate design.

For operational parameters that may change, consider **RabbitMQ policies** instead of hardcoding every `x-argument` in annotations. Some queue properties must be decided at creation time and cannot be changed via policy; check the RabbitMQ documentation for your exact version. Changing TTL/DLX directly on an existing queue can cause declaration conflicts.

## 10. Must the Entire Topology Live Inside Listeners?

No. Spring AMQP also supports Java `@Bean` definitions for `Queue`, `Exchange`, and `Binding`, or managing RabbitMQ resources with separate infrastructure tooling. For example:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderTopology {

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q").build();
    }

    @Bean
    Binding ordersBinding(Queue ordersCreatedQueue,
                          TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange)
                .with("order.created");
    }
}
~~~

The listener then only needs:

~~~java
@RabbitListener(queues = "orders.created.q")
public void handleOrderCreated(String body) {
    // ...
}
~~~

The two approaches are:

- **Nesting declarations on listeners:** less boilerplate for tutorials, standalone modules, or consumers that own their own topology; shows the queue–exchange–binding relationship in one place.
- **Declaring via `@Bean` / IaC / broker management:** easier to centralize topology configuration, share across multiple listeners/services, separate infrastructure concerns from business code, and control migrations.

Avoid creating the same resource in multiple places with conflicting definitions. If mixing annotations and `@Bean`, align names and all queue/exchange properties. If topology is pre-created externally, `@RabbitListener(queues = ...)` is usually enough for the application to consume.

## 11. Real-World Errors and Diagnostics

| Symptom | Possible Causes | Investigation Direction |
|---|---|---|
| Listener receives no messages, producer reports no error | Exchange/routing key/binding mismatch; unroutable message | Check topology in RabbitMQ Management UI; inspect publish exchange and routing key; consider publisher returns/mandatory |
| Application startup fails with `PRECONDITION_FAILED` | Queue/exchange with the same name already exists with different properties | Compare durable, autoDelete, exclusive, type, and arguments against the live broker |
| Queue is not created | Missing/disabled `RabbitAdmin`, missing configure permission, wrong virtual host, or declaration failed | Check auto-configuration, logs, permissions, and connection settings |
| Fanout messages processed by multiple instances simultaneously | Each instance created its own anonymous queue | Use a shared queue if competing consumers are desired; use dedicated queues intentionally if broadcast is desired |
| Message enters queue, yet consumer fails type conversion | Payload/`MessageConverter` mismatch, wrong type header | Check converter, contentType, actual body, and method signature |
| DLX declared, yet DLQ receives no messages | Missing DLQ/binding, or unsuitable DLX policy/permissions | Verify the full dead-letter topology; check broker logs and queue arguments |
| Changed queue parameters in code, yet nothing took effect | Broker resource already exists or redeclaration was rejected | Read declare error; build a migration instead of assuming annotations update in-place |

### A quick verification workflow

1. Open RabbitMQ Management UI in the right **virtual host** and locate the relevant exchange/queue.
2. Confirm exchange type, durable/autoDelete properties, queue arguments, and binding keys.
3. Publish a test message with an explicit exchange/routing key; verify whether the queue receives the message.
4. Monitor listener logs, converter, acknowledgement, and exceptions. If the message sits in the queue yet goes unprocessed, the issue is no longer pure routing.
5. If messages could be unroutable, configure publisher confirms/returns as needed to detect errors instead of relying on `convertAndSend` not throwing an exception.
6. For retry/DLQ, verify the dead-letter path and conditions under which the broker dead-letters; do not treat naming a queue `retry` or `dlq` as an automatic feature.

## 12. Reliability and Operational Considerations

Declaring resources gets messages to **the right place**, yet by itself does not guarantee messages are processed exactly once:

| Goal | Related Configuration | Note |
|---|---|---|
| Correct routing | Exchange type, binding key/arguments, publish routing key | Mismatched routing can prevent messages from reaching queues |
| Surviving restarts | Durable queue/exchange, persistent messages, broker storage configuration | Requires publisher confirms and other guarantees depending on requirements |
| Confirming processing | Listener container ack mode, consumer acknowledgement | Ack is a delivery concern, not handled automatically by `@QueueBinding` |
| Retrying transient errors | Retry interceptor/container, delayed retry topology, or custom mechanism | May cause duplicates; requires idempotency |
| Dead-lettering | DLX/DLQ, policy or `x-dead-letter-exchange`, reject/nack handling | Broker must have target exchange, queue, and matching binding |
| Observability | Queue depth, unacked count, consumer count, publish returns, DLQ | Observe live topology and traffic to catch failures |

Similarly, producer/consumer transactions are separate from exchange/queue/binding declarations; setting `durable = "true"` does not replace transactions or acknowledgements.

## 13. Exercises with Suggested Answers

### Exercise 1 — Choosing a declaration style

A platform already has queue `invoice.tasks.q` created by Terraform or RabbitMQ scripts. The service only needs to consume from that queue. Should you use `queues`, `queuesToDeclare`, or `bindings`?

**Hint:** `@RabbitListener(queues = "invoice.tasks.q")` to use the existing queue. Configure permissions and verify the queue exists. Do not redeclare resources yourself if the service does not own the topology.

### Exercise 2 — Topic wildcards

The binding key is `order.*`. Determine which routing keys match among `order.created`, `order.vn.created`, `order`, and `shipment.created`.

**Answer:** only `order.created` matches: `*` represents one segment. To match all of `order`, `order.created`, and `order.vn.created`, consider `order.#`.

### Exercise 3 — Per-replica queues

Three instances use anonymous `@Queue` on `alerts.broadcast` (fanout) and all send an email when a message arrives. Why might a user receive three emails? Redesign so the three instances share the load of a single email-sending stream.

**Hint:** Each instance has a different queue, so fanout routes one copy to each queue. Switch to **one fixed-name queue** listened to by all three replicas, paired with business idempotency to prevent duplicate processing from redeliveries.

### Exercise 4 — Modifying a durable queue via annotation

Queue `orders.created.q` exists with `durable = false`. You change the annotation to `durable = "true"` and hit an incompatible declaration error. Should you delete the queue right away?

**Hint:** Do not delete directly in an environment holding data. Inspect broker properties, backlog count, users/producers/consumers, plan a migration to a new queue, and shift traffic in a controlled manner.

### Exercise 5 — Setting TTL for retries

A team declares `orders.retry.q` with a 30-second TTL, yet attaches a listener directly to this very queue. They expect messages to be processed after 30 seconds. Point out the flaw and propose the correct diagram.

**Hint:** The listener may pull messages immediately before TTL expires. For TTL/DLX-based delayed retries, messages need to sit in a retry queue **with no consumer**, and after TTL expires they get dead-lettered back to the main processing exchange/queue. This is one design pattern; check broker capabilities and avoid infinite retries.

### Exercise 6 — Headers exchange

Create a binding `x-match=all`, `region=vn`, `channel=mobile`. Message A has both headers; message B has only `region=vn`. Which message gets routed?

**Answer:** A matches, B does not match. With `x-match=any`, matching conditions differ. Do not use `key = "region.vn"` to replace headers when the exchange type is headers.

## 14. Deployment Checklist

Before shipping `@RabbitListener(bindings = ...)` to an application:

- [ ] Confirm fixed queue name vs. anonymous fits scaling and backlog requirements.
- [ ] Choose the right exchange type and binding keys/arguments; verify routing with real messages.
- [ ] Explicitly specify durable, autoDelete, exclusive, and critical queue arguments.
- [ ] Verify `RabbitAdmin`/declaration mechanism and configure permissions in the right virtual host.
- [ ] Compare topology against existing resources; plan migrations if incompatible properties must change.
- [ ] Ensure producers use the matching exchange, routing key, and payload/converter.
- [ ] Test multiple consumers/replicas to confirm whether messages are load-shared or broadcast.
- [ ] If using DLX, declare and verify the exchange, DLQ, bindings, permissions, and retry policy separately.
- [ ] Verify behavior against the project's actual Spring AMQP/RabbitMQ versions; monitor queue depth, unacked count, and DLQ at runtime.

**Remember:** `@Queue` defines where messages are held, `@Exchange` defines where publishes are received for routing, `@QueueBinding` links a queue to an exchange, and `@RabbitListener` registers a consumer to pull messages from a queue. Mastering these four roles keeps your Spring AMQP topology declarations transparent, prevents routing bugs, and lays the right foundation for acknowledgements, retries, dead-lettering, and reliable operational mechanisms.
