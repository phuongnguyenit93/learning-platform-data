# Declaring Queue, Exchange, and Binding with Spring Beans

> **Chapter:** Spring Boot and topology  
> **Scope:** Spring Boot, Spring AMQP, and RabbitMQ; describing topology using `Queue`, `Exchange`, and `Binding` beans; declaration via `RabbitAdmin`, routing options, and operational notes.

## 1. Why Declare Topology in Spring Boot?

Suppose an order service emits an `orders.created` event. Both the shipping service and the notification service need to receive this event, yet they should be separated into two independent consumption streams. RabbitMQ routes messages through **exchanges**, **bindings**, and **queues**:

- **Exchange** receives messages from producers and uses the exchange type and routing information to decide destination queues.
- **Queue** holds messages waiting for consumers to receive and process them.
- **Binding** links a queue to an exchange, optionally with a binding key or header conditions.
- **Routing key** travels with the message sent by the publisher; how the key is evaluated depends on the exchange type.

```mermaid
flowchart LR
    P[Order Service / Publisher] -->|orders.created| E{Topic Exchange}
    E -->|orders.created| Q1[(shipping.orders.q)]
    E -->|orders.*| Q2[(notification.orders.q)]
    Q1 --> C1[Shipping Consumer]
    Q2 --> C2[Notification Consumer]
```

If queues, exchanges, and bindings are created manually through the RabbitMQ Management UI, one environment may miss a binding or differ in configuration from another. With Spring AMQP, we declare topology as **Spring beans**. When `RabbitAdmin` is enabled and connects to the broker, it sends declaration commands so the broker creates the corresponding resources.

By the end of this lesson, you should be able to write a complete topology configuration, use that topology from a publisher and consumer, distinguish bean names from RabbitMQ resource names, and modify topology without breaking active queues.

## 2. Environment Setup

The application uses Spring Boot with `spring-boot-starter-amqp`. For example, with Maven managing versions via the Spring Boot parent or BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Equivalent in Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

Example `application.yml` configuration for a local environment:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    username: guest
    password: guest
    dynamic: true
```

The `guest` account is usually allowed by RabbitMQ to connect only from localhost. In real environments, use connection details from secrets/environment variables and permissions granted on the right virtual host. In typical Spring Boot configurations, `spring.rabbitmq.dynamic=true` enables automatic creation of an `AmqpAdmin` / `RabbitAdmin` bean to declare topology; if you disable this option or change auto-configuration, verify how resources are declared.

| Object | Where does it live? | Role |
| --- | --- | --- |
| `@Bean Queue` | Spring ApplicationContext | Describes the desired queue |
| Actual queue | RabbitMQ broker inside a virtual host | Stores and delivers messages |
| `@Bean Exchange` | Spring ApplicationContext | Describes the desired exchange |
| Actual exchange | RabbitMQ broker | Receives and routes messages |
| `@Bean Binding` | Spring ApplicationContext | Describes the relationship between an exchange and a queue |
| `RabbitAdmin` | Spring application | Declares resources on RabbitMQ over a connection |

**Core point:** a Java bean does not automatically turn into a queue or exchange on the broker. A component must execute AMQP declarations—such as `RabbitAdmin`—and a valid connection, permissions, and vhost are required.

## 3. Complete Java Configuration: Queue + TopicExchange + Binding

The following example sets up a queue to receive order creation events via a topic exchange. You can place the configuration in `com.example.orders.config.RabbitTopologyConfig`:

```java
package com.example.orders.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class RabbitTopologyConfig {

    public static final String ORDERS_EXCHANGE = "app.orders.events";
    public static final String ORDER_CREATED_QUEUE = "app.orders.created.q";
    public static final String ORDER_CREATED_KEY = "orders.created";

    @Bean
    public Queue orderCreatedQueue() {
        return QueueBuilder.durable(ORDER_CREATED_QUEUE).build();
    }

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange(ORDERS_EXCHANGE, true, false);
    }

    @Bean
    public Binding orderCreatedBinding(
            @Qualifier("orderCreatedQueue") Queue queue,
            @Qualifier("ordersExchange") TopicExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ORDER_CREATED_KEY);
    }
}
```

### Explaining the `Queue` Bean

```java
QueueBuilder.durable("app.orders.created.q").build();
```

This statement creates a queue descriptor named `app.orders.created.q` with `durable=true`, `exclusive=false`, and `autoDelete=false`. A durable queue is designed to survive broker restarts depending on storage capabilities and deployment configuration.

**A durable queue does not by itself guarantee message contents are always persisted:** for reliability requirements, also consider message persistence, publisher confirms, consumer acknowledgements, and retry policies.

### Explaining the `TopicExchange` Bean

```java
new TopicExchange("app.orders.events", true, false);
```

The three parameters are name, `durable`, and `autoDelete`. A topic exchange routes using dot-separated word patterns such as `orders.created`, `orders.paid`, and `orders.cancelled`. For systems emitting many event types, one topic exchange typically reduces the number of separate exchanges needed.

### Explaining the `Binding` Bean

```java
BindingBuilder.bind(queue).to(exchange).with("orders.created");
```

This binding attaches the queue to the topic exchange using the key `orders.created`. When a publisher sends a message with a matching routing key to that exchange, the broker can route the message into this queue.

The `@Qualifier` annotations on `orderCreatedBinding` help Spring inject the exact queue and exchange defined. This is especially necessary when an application has multiple beans of type `Queue` or `TopicExchange`.

### Bean Names and Resource Names Are Not the Same

| In Spring code | On RabbitMQ |
| --- | --- |
| Bean method `orderCreatedQueue()` | Queue `app.orders.created.q` |
| Bean method `ordersExchange()` | Exchange `app.orders.events` |
| Bean method `orderCreatedBinding()` | Binding exchange → queue with key `orders.created` |

Publishers and consumers must use **broker names**, not the `@Bean` method names by default. Putting resource names in constants helps prevent typos.

## 4. Producer and Consumer Using the Declared Topology

With the configuration above and an active connection to RabbitMQ, Spring Boot provides `RabbitTemplate` for sending messages.

```java
package com.example.orders.messaging;

import com.example.orders.config.RabbitTopologyConfig;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(String orderId) {
        String payload = "{\"orderId\":\"" + orderId + "\"}";

        rabbitTemplate.convertAndSend(
                RabbitTopologyConfig.ORDERS_EXCHANGE,
                RabbitTopologyConfig.ORDER_CREATED_KEY,
                payload);
    }
}
```

The example uses a `String` to simplify payload conversion; in production systems, serialize DTOs with a JSON library or message converter instead of concatenating JSON strings manually. Calling `convertAndSend` is not proof that the broker persisted the message. When delivery guarantees are needed, combine publisher confirms, returned messages, and a retry strategy.

A Spring AMQP consumer receives messages from the queue:

```java
package com.example.orders.messaging;

import com.example.orders.config.RabbitTopologyConfig;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {

    @RabbitListener(queues = RabbitTopologyConfig.ORDER_CREATED_QUEUE)
    public void handle(String payload) {
        System.out.println("Received: " + payload);
    }
}
```

`@EnableRabbit` enables detection of `@RabbitListener` in Spring configuration; Spring Boot may already enable listener support automatically via auto-configuration depending on the version and setup.

Execution flow:

1. `RabbitTemplate` publishes to exchange `app.orders.events` with routing key `orders.created`.
2. The exchange matches the key against the `orders.created` binding.
3. The broker routes the message to queue `app.orders.created.q`.
4. The listener container fetches the message from the queue and invokes `handle`.
5. The consumer executes business logic and acknowledges the delivery per the configured acknowledgement mode.

**Publisher confirms** and **consumer acknowledgements** are two separate stages: confirms tell the producer that the broker accepted responsibility; consumer acknowledgements tell the broker that the consumer finished processing a delivery.

## 5. Four Exchange Types and Binding with Spring Beans

### `DirectExchange`: Exact Routing Key Match

```java
@Bean
public DirectExchange paymentsExchange() {
    return new DirectExchange("app.payments.direct", true, false);
}

@Bean
public Queue paymentCompletedQueue() {
    return QueueBuilder.durable("app.payments.completed.q").build();
}

@Bean
public Binding paymentCompletedBinding(
        @Qualifier("paymentCompletedQueue") Queue queue,
        @Qualifier("paymentsExchange") DirectExchange exchange) {

    return BindingBuilder.bind(queue).to(exchange).with("payments.completed");
}
```

The exchange-type snippets below are **supplementary configuration fragments**; add the corresponding imports from `org.springframework.amqp.core` and place them in a `@Configuration` class when using them. With a direct exchange, the routing key must match the binding key exactly.

### `TopicExchange`: `*` and `#` Patterns

Topic exchanges typically use routing keys composed of dot-separated words:

- `*` matches **exactly one word**.
- `#` matches **zero or more words**.

| Binding key | `orders.created` | `orders.paid` | `orders.created.eu` | `orders` |
| --- | --- | --- | --- | --- |
| `orders.created` | Yes | No | No | No |
| `orders.*` | Yes | Yes | No | No |
| `orders.#` | Yes | Yes | Yes | Yes |
| `#.created` | Yes | No | No | No |

For example, to have a queue receive all `orders.<action>` events with exactly two segments:

```java
@Bean
public Queue notificationsQueue() {
    return QueueBuilder.durable("app.notifications.orders.q").build();
}

@Bean
public Binding notificationsBinding(
        @Qualifier("notificationsQueue") Queue queue,
        @Qualifier("ordersExchange") TopicExchange exchange) {

    return BindingBuilder.bind(queue).to(exchange).with("orders.*");
}
```

A single message can be routed to multiple queues when multiple bindings match. This is how multiple services receive the same event while consuming independently.

### `FanoutExchange`: Broadcast to Bound Queues

```java
@Bean
public FanoutExchange systemEventsExchange() {
    return new FanoutExchange("app.system.broadcast", true, false);
}

@Bean
public Queue auditQueue() {
    return QueueBuilder.durable("app.system.audit.q").build();
}

@Bean
public Binding auditBinding(
        @Qualifier("auditQueue") Queue queue,
        @Qualifier("systemEventsExchange") FanoutExchange exchange) {

    return BindingBuilder.bind(queue).to(exchange);
}
```

A fanout exchange **ignores the routing key when choosing destination queues**. Therefore `BindingBuilder` has no `with(routingKey)` step for a fanout binding.

### `HeadersExchange`: Matching Message Headers

```java
@Bean
public HeadersExchange documentsExchange() {
    return new HeadersExchange("app.documents.headers", true, false);
}

@Bean
public Queue jsonDocumentsQueue() {
    return QueueBuilder.durable("app.documents.json.q").build();
}

@Bean
public Binding jsonDocumentsBinding(
        @Qualifier("jsonDocumentsQueue") Queue queue,
        @Qualifier("documentsExchange") HeadersExchange exchange) {

    return BindingBuilder.bind(queue)
            .to(exchange)
            .where("format").matches("json");
}
```

With a headers exchange, the publisher must set the `format=json` header in message properties for the binding above to match. A routing key cannot substitute for the header requirement.

| Exchange | Spring AMQP class | How queues are selected |
| --- | --- | --- |
| Direct | `DirectExchange` | Routing key = binding key |
| Topic | `TopicExchange` | Pattern match supporting `*` and `#` |
| Fanout | `FanoutExchange` | Every queue bound to the exchange |
| Headers | `HeadersExchange` | Conditions evaluated on message headers |

## 6. Declaring Multiple Resources with `Declarables`

When you want to group an exchange, queue, and binding belonging to the same business feature into one bean, use `Declarables`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopologyConfig {

    @Bean
    public Declarables billingTopology() {
        DirectExchange exchange =
                new DirectExchange("app.billing.events", true, false);

        Queue queue =
                QueueBuilder.durable("app.billing.settled.q").build();

        Binding binding = BindingBuilder.bind(queue)
                .to(exchange)
                .with("billing.settled");

        return new Declarables(exchange, queue, binding);
    }
}
```

`RabbitAdmin` can collect the resources inside a `Declarables` bean to declare them on the broker. This is an **alternative organizational style** to declaring each queue/exchange/binding as an independent bean; do not duplicate the same resources across both approaches.

This approach suits modules with many related topology items that you want to package together. On the other hand, if components need to inject an individual `Queue` or `Exchange` by bean name, separate beans or another configuration design may be more convenient.

## 7. Durable, Exclusive, and Auto-Delete

| Property | Queue | Exchange |
| --- | --- | --- |
| `durable=true` | Queue is preserved across broker restarts according to the broker's storage mechanism | Exchange is preserved across broker restarts |
| `exclusive=true` | Only the declaring connection can use the queue exclusively; queue is tied to the connection lifecycle | No equivalent exclusive exchange concept |
| `autoDelete=true` | Queue is deleted after the last consumer leaves, once the queue has had at least one consumer | Exchange is deleted when no bindings remain, per auto-delete rules |

Example of a long-lived queue:

```java
Queue durableWorkQueue = QueueBuilder
        .durable("app.orders.work.q")
        .build();
```

Example of a temporary queue for a session:

```java
Queue temporaryQueue = QueueBuilder
        .nonDurable("app.session.reply.q")
        .exclusive()
        .autoDelete()
        .build();
```

In a multi-instance system, **never use a fixed-name exclusive queue for multiple instances to share**. Temporary queues should typically use names generated per connection/session; Spring AMQP also provides `AnonymousQueue` for similar needs. Shared business queues should generally be durable and non-exclusive.

Note: **durable queues** and **persistent messages** are distinct requirements; using a durable queue alone is not sufficient to guarantee zero message loss in every broker failure.

## 8. Extending Topology with DLX and Quorum Queues

### Dead-Letter Exchange and Dead-Letter Queue

A dead-letter exchange (DLX) receives messages that were rejected with `requeue=false`, exceeded TTL, exceeded queue length limits, or met other dead-letter conditions depending on queue type and configuration. A simple diagram:

```mermaid
flowchart LR
    P[Publisher] --> E{orders.events}
    E --> Q[(orders.created.q)]
    Q -->|dead-letter| D{orders.dlx}
    D --> DLQ[(orders.dead.q)]
```

Declaring the DLX and DLQ:

```java
public static final String ORDERS_DLX = "app.orders.dlx";
public static final String ORDERS_DLQ = "app.orders.dead.q";
public static final String ORDERS_DEAD_KEY = "orders.dead";

@Bean
public DirectExchange ordersDlx() {
    return new DirectExchange(ORDERS_DLX, true, false);
}

@Bean
public Queue ordersDeadQueue() {
    return QueueBuilder.durable(ORDERS_DLQ).build();
}

@Bean
public Binding ordersDeadBinding(
        @Qualifier("ordersDeadQueue") Queue queue,
        @Qualifier("ordersDlx") DirectExchange exchange) {

    return BindingBuilder.bind(queue).to(exchange).with(ORDERS_DEAD_KEY);
}
```

Then **replace** the `orderCreatedQueue()` bean definition with:

```java
@Bean
public Queue orderCreatedQueue() {
    return QueueBuilder.durable(ORDER_CREATED_QUEUE)
            .deadLetterExchange(ORDERS_DLX)
            .deadLetterRoutingKey(ORDERS_DEAD_KEY)
            .build();
}
```

Do not define two `@Bean` methods declaring the same queue with different arguments. RabbitMQ can reject redeclaration if the queue already exists with incompatible key arguments. For DLX settings that change operationally, RabbitMQ **policies** are often more flexible than hardcoding queue arguments; you still need the target exchange, binding, and appropriate vhost permissions.

### Quorum Queues

If the queue requires quorum-based replication and fault tolerance, declare it when creating the queue:

```java
@Bean
public Queue orderCreatedQueue() {
    return QueueBuilder.durable(ORDER_CREATED_QUEUE)
            .quorum()
            .build();
}
```

`quorum()` is Spring AMQP's syntax to set `x-queue-type=quorum`. This is an **alternative definition**, not something added alongside the original classic queue bean. Quorum queues require RabbitMQ and a cluster meeting deployment prerequisites. You cannot convert an existing classic queue to quorum simply by editing the bean and restarting the application; you must plan creating a new queue and migrating data/traffic.

## 9. When Does `RabbitAdmin` Declare Resources?

`RabbitAdmin` locates beans of type `Queue`, `Exchange`, `Binding`, as well as declarations inside `Declarables`, and sends the corresponding declare commands over a connection. In a typical Spring AMQP setup, declaration can happen when the connection is first opened; merely instantiating beans in the Spring `ApplicationContext` does not prove the topology exists on the broker.

```mermaid
sequenceDiagram
    participant S as Spring Context
    participant A as RabbitAdmin
    participant B as RabbitMQ
    S->>S: Create topology @Beans
    Note over A,B: Connection to broker is established
    A->>B: exchange.declare
    B-->>A: exchange.declare-ok
    A->>B: queue.declare
    B-->>A: queue.declare-ok
    A->>B: queue.bind
    B-->>A: queue.bind-ok
    Note over B: Topology available
```

Normally Spring Boot auto-creates a `RabbitAdmin` wired to `CachingConnectionFactory`. When you need explicit control over declaration and the app does not use the auto-configured bean, you can define:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;

@Bean
public RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
    RabbitAdmin admin = new RabbitAdmin(connectionFactory);
    admin.setAutoStartup(true);
    return admin;
}
```

Only create a custom bean intentionally; do not add a second unnecessary admin. In systems with multiple brokers/vhosts/admins, specify which declarable is managed by which admin to avoid declaring in the wrong place.

When a connection recovers, the admin can redeclare topology. Redeclaring with the same name **and identical attributes** is generally safe. Changing `durable`, `autoDelete`, `x-queue-type`, or incompatible arguments causes RabbitMQ to return `PRECONDITION_FAILED` and close the channel.

## 10. Modifying Topology When Resources Already Exist

Suppose the broker already has queue `app.orders.created.q` with `durable=false`. The application changes its configuration to:

```java
QueueBuilder.durable("app.orders.created.q").build();
```

The new declaration cannot alter the `durable` attribute of the old queue in place. RabbitMQ rejects it because the queue name is the same while the attributes are inequivalent. The same happens for other changes such as queue type or certain queue arguments.

A sound change workflow:

1. **Inspect current state** in the exact vhost: queue type, durable, auto-delete, bindings, arguments, and policies.
2. **Classify the change**: adding a new queue/binding vs. changing an incompatible attribute of an existing resource.
3. **Create a new topology version** when needed, e.g., `app.orders.created.v2.q`, attach bindings, and switch producers/consumers in a controlled way.
4. **Drain remaining messages in the old queue**, ensuring retry logic, ordering, and deduplication fit business requirements.
5. **Remove the old configuration** after all involved services have migrated, no messages remain to process, and the impact has been assessed.

When multiple services share an exchange or queue, establish which service/team owns the configuration. Multiple apps declaring the same exchange with identical parameters can work, but one app changing attributes will affect the others. In production, you can choose to manage topology through independent infrastructure or restrict each app's `configure` permissions.

## 11. Common Errors

| Symptom | Possible cause | Check / resolution |
| --- | --- | --- |
| Spring created beans, Management UI shows no queue | Connection not opened yet, no active `RabbitAdmin`, or wrong vhost | Check `RabbitAdmin` logs, connection, `spring.rabbitmq.dynamic`, vhost |
| `PRECONDITION_FAILED - inequivalent arg` | Resource with the same name already has different properties | Inspect actual broker properties; match them or plan a migration |
| `NOT_FOUND - no exchange` when publishing | Wrong exchange name or exchange missing | Check declaration config and publisher exchange name |
| Messages do not reach the queue | Missing/wrong binding, routing key mismatch | Check bindings and routing key |
| `ACCESS_REFUSED` during declare | Account lacks permission to configure resources in vhost | Grant `configure` permission matching the resource naming pattern |
| Listener does not receive messages | Wrong queue name, listener not enabled, consumer error, or no messages routed to queue | Check listener container, bindings, consumer, and logs |
| Exclusive queue conflict | Two connections/instances sharing an exclusive queue | Use separate temporary queues or remove exclusive if sharing is needed |
| Topology differs from expectation after restart | Broker policies or multiple apps managing the same resource | Inspect effective arguments, policies, and configuration owner |

Two common misconceptions:

- **Creating a queue does not mean it is bound to a custom exchange.** RabbitMQ has a default exchange with its own queue-name routing, but when using `app.orders.events`, you still must configure a binding to that exchange.
- **Multiple consumers on the same queue do not each receive every message.** They typically compete for deliveries from the same queue; if two services must both see an event, use **two independent queues** bound to the exchange.

## 12. Hands-On Verification and Testing

You can use a local RabbitMQ instance with AMQP on `localhost:5672` and the Management UI at `http://localhost:15672`.

1. Start the broker, run Spring Boot with `RabbitTopologyConfig`, and make sure the application connects.
2. Open the Management UI in the right vhost, verify exchange `app.orders.events` has type **topic**, queue `app.orders.created.q` exists, and binding key is `orders.created`.
3. Call `publishOrderCreated("ORD-1001")` from an API or an application entry point you created; observe the consumer receiving the payload.
4. Send with routing key `orders.paid` while no matching binding exists; verify `app.orders.created.q` does not receive that message.
5. Add `notificationsQueue` and binding `orders.*`. Send `orders.created` again and verify both independent queues can receive the event.
6. Restart the application without modifying bean definitions; verify redeclaration causes no errors or duplicate resources.
7. In a lab environment, try changing `durable` on the existing queue; observe the `PRECONDITION_FAILED` error, then restore the original configuration.

Acceptance criteria: exchange, queue, and binding names in the app match actual broker resources, routing behaves properly, and redeclaring with identical attributes causes no conflicts.

### Self-Check Questions

1. How does a `Queue` bean differ from an actual queue in RabbitMQ?
2. Which component in Spring AMQP is responsible for declaring topology to the broker?
3. Why might `@RabbitListener(queues = "orderCreatedQueue")` be wrong even though Spring has a bean method named `orderCreatedQueue`?
4. Does binding `orders.*` match `orders.created.eu`? Compare with `orders.#`.
5. Why do two services needing the same event normally have two separate queues?
6. When changing a classic queue to quorum or changing `durable` in source code, what can happen if the old queue still exists?
7. When should you use `Declarables` instead of individual `@Bean` definitions?
8. Why is a durable queue not enough by itself to claim the entire system cannot lose messages?

## 13. Key Takeaways

**`Queue` + `Exchange` + `Binding`** form the trio describing message flow in RabbitMQ, while **`RabbitAdmin`** translates Spring bean declarations into real broker resources. Spring Boot and Spring AMQP let you store topology configuration alongside source code, making changes easy to track and reproduce across environments.

Choose the right exchange type for your routing, keep resource names consistent, understand durable/exclusive/auto-delete lifecycles, and plan ahead when changing properties of existing queues. Once topology is stable, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and connection security are the next building blocks for reliable operation.

## References

- [Spring AMQP Reference — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP Reference — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring Boot Reference — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
