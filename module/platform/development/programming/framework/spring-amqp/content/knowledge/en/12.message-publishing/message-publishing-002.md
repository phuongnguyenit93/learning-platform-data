# Sending with Exchange and Routing Key or Using Defaults

In Spring AMQP, a `RabbitTemplate.convertAndSend(...)` call can pass only a **payload**, pass a **routing key and payload**, or pass the full **exchange, routing key, and payload**. All three forms can successfully send a message, but the **actual destination differs depending on `RabbitTemplate`'s default configuration and the RabbitMQ topology**.

For example, an order service needs to emit an `order.created` event. When using the `orders.events` exchange and the `order.created` routing key, the broker routes based on the exchange's bindings. When using RabbitMQ's **default exchange** (named the empty string `""`), the routing key usually must be the **queue name** itself so the message reaches the right queue. Confusing these two cases causes the send call to run while the consumer receives nothing.

This lesson belongs to the **Message Publishing** chapter of the **SPRING_AMQP** module. We will use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to distinguish the publishing approaches, how to configure defaults, how to verify routing, and how to detect unrouted messages. Publisher confirms, consumer acknowledgements, retries, dead-lettering, and system observability are connected wherever they directly affect the reliability of the publishing step.

## 1. The publisher sends to an exchange; the broker decides the receiving queue

In AMQP 0-9-1, a publish operation has these basic components:

| Component | Example | Role |
|---|---|---|
| `exchange` | `orders.events` | Entry point receiving messages from the publisher; selects queues based on exchange type and bindings. |
| `routingKey` | `order.created` | String sent by the publisher for the exchange to evaluate routing rules. |
| `message` | Body and `MessageProperties` | Payload content, content type, message ID, correlation ID, custom headers, etc. |
| `binding` | `orders.events` → `orders.created.q` with key `order.created` | Rule attaching a queue to an exchange, declared on the broker. |

```mermaid
flowchart LR
    P["Order service<br/>RabbitTemplate"] -->|"exchange=orders.events<br/>routingKey=order.created"| E{"Direct exchange<br/>orders.events"}
    E -->|"binding key=order.created"| Q["Queue<br/>orders.created.q"]
    Q --> C["Order consumer<br/>@RabbitListener"]
```

**Exchange and routing key are parameters of the publish operation**, not two custom headers with the same names. Adding a `routingKey=order.created` header to a message **does not change the routing key passed to `convertAndSend`** when using a direct or topic exchange.

The publisher also does not necessarily know **how many consumers** are active. It hands the message to the broker; the broker routes it to zero, one, or many queues, and consumers read from their queues. A publisher confirm ACK (when confirms are enabled) only confirms that the broker handled the publish; **it does not prove a consumer completed business processing**.

## 2. RabbitTemplate overloads to remember

Spring AMQP has two main API groups:

- `send(...)` accepts an `org.springframework.amqp.core.Message` object that already has **`byte[] body`** and `MessageProperties`.
- `convertAndSend(...)` accepts a **Java object** or payload, converts it into a `Message` via a `MessageConverter`, and sends it. You can also pass a `MessagePostProcessor` to modify the message after conversion and before publishing.

Common overloads:

| Call | Exchange used | Routing key used |
|---|---|---|
| `rabbitTemplate.send(message)` | **Template's** default exchange | **Template's** default routing key |
| `rabbitTemplate.send(routingKey, message)` | Template's default exchange | Passed `routingKey` |
| `rabbitTemplate.send(exchange, routingKey, message)` | Passed `exchange` | Passed `routingKey` |
| `rabbitTemplate.convertAndSend(payload)` | Template's default exchange | Template's default routing key |
| `rabbitTemplate.convertAndSend(routingKey, payload)` | Template's default exchange | Passed `routingKey` |
| `rabbitTemplate.convertAndSend(exchange, routingKey, payload)` | Passed `exchange` | Passed `routingKey` |

**Two layers of "default" to distinguish:**

1. **`RabbitTemplate` defaults:** the `exchange` and `routingKey` properties on the template object. If unconfigured, both are typically the empty string `""`.
2. **RabbitMQ's default exchange:** a special direct exchange **named `""`**, pre-existing in every virtual host, with implicit bindings to every queue by queue name.

Therefore, **calling `convertAndSend(payload)` alone does not infer a queue name**, an exchange name from a listener, or a binding from message contents. This call depends entirely on the two default values configured on the template.

### 2.1. Watch out for the two-argument overload

```java
// Two arguments: the first String is the ROUTING KEY, not the exchange!
rabbitTemplate.convertAndSend("orders.created.q", "Hello order");

// Three arguments: first String is EXCHANGE, second String is ROUTING KEY.
rabbitTemplate.convertAndSend(
        "orders.events", "order.created", "Hello order");
```

If the template has default exchange `""`, the first call routes via the default exchange to the queue named `orders.created.q`. If the template has been configured with `exchange=orders.events`, the first call **still selects exchange `orders.events`** but uses routing key `orders.created.q`, which may not match binding key `order.created`!

This is a common mistake because `convertAndSend("orders.events", payload)` looks like it passed an exchange name; in fact, that snippet **passes `orders.events` as the routing key**.

## 3. Declaring a topology to practice explicit publishing

Assume the Spring Boot application can connect to RabbitMQ, has the RabbitMQ AMQP 0-9-1 starter matching the Boot version, and has `RabbitAdmin` enabled. For example, place the topology in a package within component scan scope:

```java
package com.example.orders.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return new Queue(QUEUE, true);
    }

    @Bean
    Binding ordersCreatedBinding(Queue ordersCreatedQueue,
                                 DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

Here:

1. `orders.events` is a durable, non-auto-delete **direct exchange**.
2. `orders.created.q` is a durable queue. Declaring a durable queue alone **is not enough** to guarantee messages survive every power loss or broker failure; durability also depends on delivery mode, queue type, and publisher confirms.
3. Binding key `order.created` matches the exact routing key the publisher will send.

Spring beans are only **application-side topology descriptions**. `RabbitAdmin` needs a broker connection to declare the actual exchange, queue, and binding. If a queue or exchange with the same name already exists with incompatible attributes, RabbitMQ may return a `PRECONDITION_FAILED` error; do not resolve that by arbitrarily deleting a queue that holds real data.

### 3.1. Publisher explicitly specifying exchange and routing key

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(String payload) {
        rabbitTemplate.convertAndSend(
                OrderTopology.EXCHANGE,
                OrderTopology.ROUTING_KEY,
                payload);
    }
}
```

In this code, `convertAndSend(exchange, routingKey, payload)` **does not depend on the template's defaults**. The direct exchange matches `order.created` against the binding with that key and routes the message to `orders.created.q`.

A minimal consumer:

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = OrderTopology.QUEUE)
    public void onOrderCreated(String payload) {
        System.out.println("Received order event: " + payload);
    }
}
```

`@RabbitListener` consumes by **queue name** and does not need to repeat the exchange or routing key on the listener method. The example uses a string payload and the common default message converter; when sending DTOs/JSON under a real contract, configure an explicit converter and schema. The listener is ACKed by the container per container configuration; a successful publish call **does not mean** listener business logic has finished.

### 3.2. Sending a Message with body and properties already built

When you need control over body bytes, content type, message ID, or delivery mode, use `send(...)`:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
props.setMessageId("evt-001");
props.setHeader("eventId", "evt-001");
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

// Hardcoded JSON example; real applications use a JSON serializer.
byte[] bytes = "{\"orderId\":1001}".getBytes(StandardCharsets.UTF_8);
Message message = new Message(bytes, props);

rabbitTemplate.send(
        OrderTopology.EXCHANGE, OrderTopology.ROUTING_KEY, message);
```

`send(...)` does not convert an object into a body because you already supplied a complete `Message`. `convertAndSend(...)` uses a converter, so if you pass a DTO while keeping an unsuitable default converter, the body may use Java serialization or fail conversion. For cross-language interoperability, choose JSON/Avro/Protobuf with a consistent versioned contract.

## 4. Using defaults configured on RabbitTemplate

Instead of always passing the exchange and routing key on every call, you can **configure them once on the template**. This fits when a publisher mainly emits the same kind of event along one fixed route.

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersTemplateConfig {

    @Bean("ordersRabbitTemplate")
    RabbitTemplate ordersRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setExchange(OrderTopology.EXCHANGE);
        template.setRoutingKey(OrderTopology.ROUTING_KEY);
        return template;
    }
}
```

With the `ordersRabbitTemplate` bean above, the following calls take the same route for the direct exchange in the example:

```java
// Use both template defaults.
ordersRabbitTemplate.convertAndSend("Order 1001 created");

// Use the default exchange, but pass the routing key explicitly.
ordersRabbitTemplate.convertAndSend(
        "order.created", "Order 1002 created");

// Pass both exchange and routing key, ignoring defaults.
ordersRabbitTemplate.convertAndSend(
        "orders.events", "order.created", "Order 1003 created");
```

**Do not drop `OrdersTemplateConfig` verbatim into an application with multiple templates without verifying which bean gets injected.** When you need both Boot's default template and a dedicated template, use the bean name and `@Qualifier("ordersRabbitTemplate")` to pick the exact one. This is an **alternative** way of structuring the publisher compared to injecting the default template in Section 3.

### 4.1. Configuring defaults via Spring Boot properties

When using the Spring Boot auto-configured `RabbitTemplate`, you can set defaults via application properties (standard Spring Boot syntax for the RabbitMQ template):

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    template:
      exchange: orders.events
      routing-key: order.created
```

With this configuration, `rabbitTemplate.convertAndSend(payload)` publishes to `orders.events` with routing key `order.created`. When calling the overload with an explicit routing key, the passed routing key **overrides the default routing key for that call**; when using the three-argument overload, both passed values are used.

If the application **creates a `RabbitTemplate` bean manually** using `new RabbitTemplate(connectionFactory)`, configure `setExchange` / `setRoutingKey` yourself as shown above or apply the appropriate customizer. Do not assume that every YAML property is automatically applied by Boot to a template you constructed manually.

### 4.2. Why do defaults carry risk too?

A template shared across multiple message-emitting services may have defaults configured that cause a two-argument call to unexpectedly go to a different exchange:

```java
// ordersRabbitTemplate has default exchange = "orders.events".
ordersRabbitTemplate.convertAndSend(
        "orders.created.q", "Hello");
```

The snippet above **does not send directly to queue `orders.created.q`**. It publishes to `orders.events` with routing key `orders.created.q`. If the direct exchange only has binding key `order.created`, the message will **not match** and may reach no queue. When an application publishes to multiple routes, passing both exchange and routing key explicitly usually keeps code clearer and avoids implicit configuration coupling.

## 5. RabbitMQ's default exchange: sending by queue name

RabbitMQ provides a **default exchange** of type `direct`, named the **empty string `""`**. This exchange exists by default in every virtual host. When a queue is created, RabbitMQ sets up an **implicit binding** from the default exchange to the queue with a binding key equal to the **queue name**.

```mermaid
flowchart LR
    P["RabbitTemplate"] -->|"exchange=&quot;&quot;<br/>routingKey=orders.created.q"| DE{"Default exchange<br/>empty name"}
    DE -->|"implicit binding<br/>queue name"| Q["Queue<br/>orders.created.q"]
    Q --> C["@RabbitListener"]
```

You do not need to declare this exchange or add bindings for it. Given queue `orders.created.q` already exists in the right virtual host, both calls below publish to the queue via the default exchange:

```java
// Safe regardless of template defaults: explicitly specify empty exchange.
rabbitTemplate.convertAndSend(
        "", "orders.created.q", "Hello direct-to-queue");

// Equivalent only when RabbitTemplate's DEFAULT exchange is "".
rabbitTemplate.convertAndSend(
        "orders.created.q", "Hello via template default exchange");
```

If the template has defaults `exchange=""` and `routingKey="orders.created.q"`, you can even call:

```java
rabbitTemplate.convertAndSend("Hello using two template defaults");
```

However, if you just created an unconfigured `RabbitTemplate`, the defaults are normally **empty exchange, empty routing key**. In that case:

```java
// exchange="" and routingKey="" if nothing is configured:
rabbitTemplate.convertAndSend("Where will this go?");
```

That call **does not automatically find a `@RabbitListener` queue**. The default exchange only routes if a queue exists whose name matches the routing key. Since queues normally do **not** have an empty-string name, the message can become **unroutable**. Without `mandatory` and publisher returns enabled, the publisher may not notice that no queue received it; even with publisher confirms enabled, the broker can still ACK the publish.

### 5.1. Default exchange does not imply default routing key

| Case | Actual exchange | Actual routing key | Expected outcome |
|---|---|---|---|
| `convertAndSend("", "orders.created.q", payload)` | RabbitMQ default exchange | Queue name `orders.created.q` | Reaches that queue if it exists. |
| `convertAndSend("orders.created.q", payload)` when template exchange is empty | RabbitMQ default exchange | Queue name `orders.created.q` | Reaches that queue if it exists. |
| `convertAndSend("order.created", payload)` when template exchange is empty | RabbitMQ default exchange | `order.created` | Only reaches a queue **named exactly** `order.created`, if one exists. |
| `convertAndSend(payload)` when both template defaults are empty | RabbitMQ default exchange | Empty string | Usually reaches no application queue. |
| `convertAndSend("orders.events", "order.created", payload)` | Exchange `orders.events` | `order.created` | Applies bindings of `orders.events`. |
| `convertAndSend("orders.created.q", payload)` when template exchange is `orders.events` | Exchange `orders.events` | `orders.created.q` | Only reaches a queue if an **exchange binding** matches this key. |

As the table shows, routing key `order.created` is the **event name** in the `orders.events` topology from Section 3, whereas routing key `orders.created.q` is the **queue name** when using the default exchange. The two strings differ because they use **two different routing paths**, even though both may end up in the same queue.

### 5.2. When should you use the default exchange?

Sending via the default exchange works well for **sending directly to a known queue name**, such as simple demos or internal work queues. However, the publisher becomes directly coupled to the queue name and consumption layout.

Sending via an **application-defined exchange** is better when you want to decouple the publisher from queue names, allow multiple consumer groups to have separate queues, change bindings with minimal publisher impact, or use topic/fanout routing to scale the system. Which approach to choose depends on **routing intent and responsibility boundaries**, not on which overload has fewer arguments.

## 6. Routing key semantics vary by exchange type

The exact same value `routingKey="order.created"` is interpreted differently by the broker depending on the **exchange type**:

| Exchange type | Rule | Example |
|---|---|---|
| `direct` | Matches routing key against binding key by **exact string equality**. | `order.created` matches binding `order.created`. |
| `topic` | Routing key consists of dot-separated words; bindings use wildcards `*` (one word) or `#` (zero or more words). | `order.created` matches `order.*` and `order.#`. |
| `fanout` | Broadcasts to all queues bound to the exchange; ignores routing key. | `order.created` or `any.key` has no effect on queue selection. |
| `headers` | Filters based on message headers and binding arguments per headers exchange configuration. | Binding requires header `region=apac`; routing key is typically not the primary criterion. |

Example with a topic exchange:

```java
@Bean
TopicExchange orderTopicExchange() {
    return new TopicExchange("orders.topic", true, false);
}

@Bean
Binding orderEventsBinding(Queue ordersCreatedQueue,
                           TopicExchange orderTopicExchange) {
    return BindingBuilder.bind(ordersCreatedQueue)
            .to(orderTopicExchange)
            .with("order.*");
}
```

This snippet is a **variation for practicing topic exchanges**; import `org.springframework.amqp.core.TopicExchange`, `Binding`, and `BindingBuilder` accordingly. If you keep the same `ordersCreatedQueue` declared in Section 3, that queue can receive messages from both the **direct exchange `orders.events`** and the **topic exchange `orders.topic`** when both bindings are declared.

Publish calls:

```java
// Binding order.* exists -> will reach orders.created.q.
rabbitTemplate.convertAndSend(
        "orders.topic", "order.created", "Created");
rabbitTemplate.convertAndSend(
        "orders.topic", "order.cancelled", "Cancelled");

// order.* does not match three dot-separated words:
rabbitTemplate.convertAndSend(
        "orders.topic", "order.created.v2", "Versioned event");
```

When a message is routed to multiple queues via multiple bindings, **each queue gets its own copy for its consumers**, while consumers on the same queue compete for deliveries. The publisher does not choose which consumer instance processes a message; that is the broker's and listener container's responsibility.

## 7. How do you know whether a message was routed?

A `convertAndSend(...)` call returning without throwing an exception **is not enough to conclude** that the message reached a queue or was processed. There are three distinct outcomes to observe:

| Question | Mechanism | What can be concluded |
|---|---|---|
| Did the broker respond to the publish? | **Publisher confirms** — `ConfirmCallback`, `CorrelationData` | Broker ACKed/NACKed the publish; an ACK **does not prove** the message reached a queue with consumers. |
| Was the message returned because it could not be routed? | **Publisher returns** with `mandatory=true` — `ReturnsCallback` | Message was published to an existing exchange but no matching queue was found via bindings; broker returns payload and error info. |
| Did a consumer confirm a delivery? | **Consumer acknowledgement** — ACK/NACK at listener/container | Status of the **delivery handed to a consumer**; independent of publisher confirm/return. |

### 7.1. Enabling publisher confirms and returns in Spring Boot

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This YAML snippet is **additional configuration** for the connection examples in earlier sections; it does not replace the application's full host, username, password, and vhost configuration. `correlated` lets you correlate publisher confirms with `CorrelationData`. `publisher-returns=true` together with `mandatory=true` notifies the publisher callback when a message cannot be routed to any queue.

The example below illustrates registering callbacks on **a single properly configured template**; do this during application initialization, not per message:

```java
// Set during RabbitTemplate configuration/initialization:
rabbitTemplate.setMandatory(true);
rabbitTemplate.setConfirmCallback((correlation, ack, reason) -> {
    String id = correlation == null ? "unknown" : correlation.getId();
    if (ack) {
        System.out.println("Broker confirm ACK, eventId=" + id);
    } else {
        System.err.println("Broker confirm NACK, eventId=" + id
                + ", reason=" + reason);
    }
});
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.println("Unroutable: exchange=" + returned.getExchange()
            + ", routingKey=" + returned.getRoutingKey()
            + ", reply=" + returned.getReplyText());
});
```

`RabbitTemplate` supports callbacks for confirms and returned messages; if multiple components need notifications, register callbacks centrally in one place and dispatch internal events. Callbacks that only log as in this example **are not** yet a durable retry/reconciliation mechanism.

### 7.2. Attaching a correlation ID to a publish

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;

String eventId = "evt-001";
CorrelationData correlation = new CorrelationData(eventId);
rabbitTemplate.convertAndSend(
        OrderTopology.EXCHANGE,
        OrderTopology.ROUTING_KEY,
        "Order 1001 created",
        correlation);
```

`CorrelationData` helps reconcile **the publish outcome** with an application event. It is not a consumer `deliveryTag`. In a real application, store `eventId` along with event publishing state to handle disconnects, timeouts, or NACKs.

**Important scenario:** sending to an existing exchange `orders.events` with routing key `order.unknown` when only binding key `order.created` exists. The broker can still **confirm ACK** because it processed the publish, while also **returning** the message as unroutable if mandatory/returns are enabled. These two responses do not contradict each other.

If the exchange **does not exist**, the broker can close the channel with a `NOT_FOUND` error. This is a publish error to an invalid target, **different** from the case where the exchange exists but lacks a matching binding; do not expect `ReturnsCallback` to fire as in a normal unroutable message case.

### 7.3. Lost confirms and duplicate publishing risk

If the publisher loses connection after sending but before receiving the confirm, the status may be **unknown**: the broker may or may not have received the message. Therefore, retries should not simply generate a new `eventId` and resend, because the consumer could receive two identical events. Use stable business IDs, reconciliation policies, **idempotent consumers**, and consider the **transactional outbox** pattern if publisher DB writes must stay consistent with message emission.

All template defaults only affect the **message sending path**; they do not automatically enable confirms, retries, transactions, DLXs, or guarantee exactly-once delivery.

## 8. Adding business headers while keeping routing explicit

Sometimes a publisher wants to attach `eventId`, `traceId`, `tenantId`, or a content type so consumers handle messages properly and the system remains traceable. With `convertAndSend`, you can use a `MessagePostProcessor` to modify `MessageProperties`:

```java
import org.springframework.amqp.core.MessageProperties;

String eventId = "evt-2026-002";
String traceId = "trace-abc";

rabbitTemplate.convertAndSend(
        OrderTopology.EXCHANGE,
        OrderTopology.ROUTING_KEY,
        "Order 1002 created",
        message -> {
            MessageProperties props = message.getMessageProperties();
            props.setMessageId(eventId);
            props.setCorrelationId(traceId);
            props.setHeader("eventId", eventId);
            props.setHeader("traceId", traceId);
            return message;
        });
```

Setting `messageId`, `correlationId`, or custom headers **does not automatically change the exchange or routing key**. With direct/topic exchanges, the `OrderTopology.ROUTING_KEY` argument passed to the call still governs how the broker matches bindings. When an application uses a **headers exchange**, headers are specifically designed to participate in routing, which is a different exchange/binding configuration.

Do not use `deliveryTag` as a business ID on the publisher side: this value is assigned by the broker per **delivery on a receiving channel** and does not exist at publish time. To reconcile multiple send attempts or redeliveries, use a stable ID such as `eventId` and persist state in your business data.

## 9. Common mistakes when choosing exchange, routing key, and defaults

| Symptom | Common cause | How to fix |
|---|---|---|
| `convertAndSend(payload)` runs but the queue receives nothing | Template has no configured exchange/routing key; both default to empty strings. | Configure `template.exchange`/`template.routing-key` or pass explicit `exchange, routingKey`. |
| `convertAndSend("orders.events", payload)` does not reach the expected queue | Mistook the first parameter of the two-argument overload for the exchange. | Use `convertAndSend("orders.events", "order.created", payload)`. |
| `convertAndSend("orders.created.q", payload)` works in one environment but fails in another | Templates differ in their default exchange. | Use `convertAndSend("", "orders.created.q", payload)` for default exchange; or configure consistent defaults. |
| Publishing to a custom exchange with a queue name as routing key | Direct/topic binding uses `order.created`, not `orders.created.q`. | Inspect actual bindings on the broker and use the matching routing key. |
| `NOT_FOUND - no exchange`, channel closed | Misspelled exchange name, undeclared exchange, or wrong vhost. | Check `RabbitAdmin`, exchange name, virtual host, permissions, and connection timing. |
| `PRECONDITION_FAILED` during topology declaration | A resource with the same name already exists with different exchange type/durable/arguments. | Compare existing configuration; perform controlled migration. |
| Publisher confirms ACK, yet consumer receives nothing | No matching binding, queue has no consumers, or listener throws errors. | Enable mandatory/returns, check queue ready/unacked counts, listener logs, and DLQ. |
| No return even with wrong routing key | `mandatory` or publisher returns not enabled, or message routed to another queue. | Check callback configuration, bindings, and alternate exchange if configured. |
| Message appears in queue but listener fails to decode it | Content type/converter or schema mismatch. | Align serialization contract and converter between publisher and consumer. |
| Resending after timeout records business action twice | Publish outcome unknown; retry creates duplicate message and consumer lacks idempotency. | Keep `eventId` stable, process idempotently, bound retries, and reconcile. |
| Sending to queue via default exchange in wrong vhost | Queue with the same name exists in another vhost or does not exist in the connected vhost. | Verify `ConnectionFactory` and topology in the right virtual host. |

**Be careful with declaration order:** in test examples, `RabbitAdmin` can usually declare topology beans once a connection is established. In systems with multiple independently deployed applications, however, a publisher may start before exchanges/queues/bindings exist. In that case, you need a topology provisioning process, sensible retries, or readiness checks before serving traffic.

## 10. Inspecting in RabbitMQ Management UI

To clearly see both publishing paths reaching the same queue, use a test RabbitMQ broker with the topology from Section 3, then:

1. Open the Management UI, select the right **virtual host**; verify `orders.events` is a direct exchange with binding key `order.created` to `orders.created.q`.
2. Start the `@RabbitListener` consumer and publish `"from-custom-exchange"` via `convertAndSend("orders.events", "order.created", ...)`. Check the receive logs.
3. Publish `"from-default-exchange"` via `convertAndSend("", "orders.created.q", ...)`. Both messages can arrive in the same queue, via two different exchanges.
4. Stop the consumer, repeat two valid publishes, and observe the queue's `messages_ready` count rise; restart the consumer and verify delivery/ack. If the consumer runs quickly, the queue may stay at `ready=0` with no errors.
5. Send with a wrong routing key `order.unknown` to `orders.events`; observe that no message reaches the example queue, while `ReturnsCallback` fires when mandatory/returns are enabled.

In systems with many bindings, read the full binding list: a routing key that is wrong for **the queue you are inspecting** may still match **another queue**. Do not conclude a message was dropped solely because `orders.created.q` did not increase. Likewise, an alternate exchange (if configured) may capture messages that match no binding on the original exchange.

## 11. Practice exercises

**Exercise 1 — Distinguish overloads.** Write three `convertAndSend` calls with one, two, and three arguments. Without changing the topology, set template defaults to: (a) `exchange=""`, `routingKey=""`; (b) `exchange="orders.events"`, `routingKey="order.created"`. Before running, write down the **actual** exchange and routing key for each call, then verify.

**Exercise 2 — Same queue, two exchanges.** Use `orders.created.q` from Section 3. Send message A through `orders.events` with binding key `order.created`, and message B through default exchange `""` with routing key `orders.created.q`. Verify both enter the same queue while the publisher took two different routing paths.

**Exercise 3 — Spot the wrong overload.** Configure the template with default exchange `orders.events`, then try `convertAndSend("orders.created.q", payload)`. Explain why the message does not reach the queue when the binding is only `order.created`; fix it with the right three-argument overload.

**Exercise 4 — Topic exchange.** Declare topic exchange `orders.topic` with binding `order.*`. Publish with routing keys `order.created`, `order.cancelled`, and `order.created.v2`. Predict that the first two keys match and the third does not, unless another binding exists.

**Exercise 5 — Publisher returns and confirms.** Enable `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true`. Send a message with an unmatched routing key; observe the return and confirm callbacks. Explain why a confirm ACK can occur alongside a return.

**Exercise 6 — Disconnect and resend.** In a test environment, create a fixed `eventId`, emit an event with `CorrelationData`, then simulate the publisher losing connection around confirm time. Observe that the outcome may be unknown and requires retry/idempotency design; do not assume every timeout means the message was never sent.

## 12. Self-check questions

1. **Does `convertAndSend("orders.events", payload)` treat `orders.events` as the exchange?** No. That is the `(routingKey, payload)` overload; the exchange comes from the template's default.
2. **Where does `convertAndSend(payload)` send?** To the default exchange and default routing key **configured on `RabbitTemplate` itself**; if unconfigured, both values are typically `""`.
3. **What is RabbitMQ's default exchange named?** The empty string `""`. It is a direct exchange with an implicit binding to every queue by queue name.
4. **Which routing key is needed to send directly to queue `orders.created.q` via the default exchange?** `orders.created.q`, i.e., **the queue name**, not the event name `order.created`.
5. **Why doesn't `convertAndSend("orders.created.q", payload)` always send directly to the queue?** Because `orders.created.q` is only the routing key; the exchange still comes from the template default.
6. **How do `send(...)` and `convertAndSend(...)` differ?** `send` takes a `Message` already holding body/properties; `convertAndSend` converts an object into a message via a converter before publishing.
7. **Does a `RabbitTemplate` configured with a default exchange force every publish to use that exchange?** No. The three-argument overload still uses the exchange and routing key passed for that specific call.
8. **Does a publisher confirm ACK guarantee a message entered a queue?** No. You must consider bindings, returns/mandatory, and topology.
9. **Is publishing to a non-existent exchange the same as an unroutable message?** No. A non-existent exchange can cause the broker to close the channel with `NOT_FOUND`; unroutable means the exchange exists but no matching queue was found by routing.
10. **What do you need if you want the broker to route by business headers?** Declare a **headers exchange** and appropriate binding arguments; merely placing custom headers on a message when using a direct/topic exchange does not replace the publish routing key.

**Key takeaway:** Intentionally choose **one of the three approaches**: pass explicit `exchange + routingKey`; configure defaults on `RabbitTemplate` and use the shorter overload; or use **RabbitMQ's default exchange `""` with the queue name as the routing key**. Always verify the actual exchange, bindings, and queues. For reliable flows, combine publisher confirms, returns, consumer acknowledgements, and idempotent processing.

### References

- Spring AMQP — [RabbitTemplate and sending messages](https://docs.spring.io/spring-amqp/reference/amqp/template.html).
- Spring AMQP — [Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html).
- RabbitMQ — [Exchanges and the default exchange](https://www.rabbitmq.com/docs/exchanges).
- RabbitMQ — [Publisher Confirms](https://www.rabbitmq.com/docs/confirms).
