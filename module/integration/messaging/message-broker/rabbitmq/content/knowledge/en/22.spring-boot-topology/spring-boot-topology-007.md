# Using Declarables to Organize Topology by Feature

## Lesson Objectives

After completing this lesson, you will be able to:

1. Explain `Declarable`, `Declarables`, and `RabbitAdmin` in Spring AMQP, as well as their relationship to exchanges, queues, and bindings on RabbitMQ.
2. Organize topology configuration into groups **by business feature** (e.g., Orders and Notifications) using `@Bean Declarables` beans.
3. Consistently declare exchanges, queues, bindings, and dead-letter topology; share resource names with `RabbitTemplate` and `@RabbitListener`.
4. Understand auto-declaration timing, reconnect behavior, and the limits of modifying topology through code.
5. Design conditional configuration, manage multiple `RabbitAdmin` instances, and verify external broker topology to avoid cross-feature mix-ups.

This lesson belongs to the **Spring Boot and topology** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module aims to build asynchronous messaging with RabbitMQ, understand exchange–queue–binding–routing, and use Java/Spring AMQP to implement publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and operational requirements. When a project grows to dozens of queues and bindings, scattered individual beans make it hard for developers to tell **which feature owns which resources**. `Declarables` packages related declarations into a clear, meaningful group.

## 1. Three Concept Layers: Resources, Groups, and the Declarant

In RabbitMQ, topology is the collection of resources and routing relationships:

- **Exchange** receives messages from producers and finds matching destinations.
- **Queue** stores messages for consumers; choosing classic/quorum/stream depends on requirements.
- **Binding** links an exchange to a queue or another exchange, with a routing key or pattern.

In Spring AMQP, the corresponding classes are `Exchange` (such as `DirectExchange`, `TopicExchange`, `FanoutExchange`), `Queue`, and `Binding`. They implement the `org.springframework.amqp.core.Declarable` interface, holding the metadata used to declare them on the broker.

`org.springframework.amqp.core.Declarables` is a **container holding multiple `Declarable` objects**. It lets you put a feature's exchange, queue, and binding into **a single Spring bean**:

~~~java
@Bean
Declarables exampleTopology() {
    DirectExchange exchange = new DirectExchange("sample.x", true, false);
    Queue queue = QueueBuilder.durable("sample.q").build();
    Binding binding = BindingBuilder.bind(queue)
        .to(exchange)
        .with("sample.created");
    return new Declarables(exchange, queue, binding);
}
~~~

`RabbitAdmin` (implementing `AmqpAdmin`) scans both standalone `Declarable` beans **and** `Declarables` beans in the `ApplicationContext` to declare resources when connecting to the broker. In Spring Boot with `spring-boot-starter-amqp`, the framework usually auto-creates `AmqpAdmin`; `spring.rabbitmq.dynamic=true` enables this behavior (default is `true`).

~~~mermaid
flowchart TD
    A["Spring Boot ApplicationContext"] --> B["@Bean ordersTopology(): Declarables"]
    A --> C["@Bean notificationsTopology(): Declarables"]
    B --> D["Order exchange, order queue, DLX, DLQ, and bindings"]
    C --> E["Notification exchange, email/SMS queues, and bindings"]
    D --> F["RabbitAdmin"]
    E --> F
    F -->|AMQP 0-9-1 declare| G[("RabbitMQ broker")]
    G --> H["Exchange"]
    G --> I["Queue"]
    G --> J["Binding"]
~~~

Key distinctions:

| Component | Role | Is it an actual resource on the broker? |
| --- | --- | --- |
| `Queue` / `Exchange` / `Binding` | Describes a resource or routing relationship | **Yes**, if declared successfully by an admin. |
| `Declarable` | Interface for objects that can be declared | **No**; it is a Spring API. |
| `Declarables` | Groups multiple declarable objects, convenient per feature | **No**; the broker has no object named "Declarables". |
| `RabbitAdmin` | Sends declare/delete/query commands over a connection | **No**; it is a component inside the Spring application. |
| `@RabbitListener` | Registers a consumer for a queue | **Does not automatically mean** all desired exchanges/bindings are defined. |

**Important:** `Declarables` is **not** a transaction. If one binding declaration fails, RabbitMQ does not automatically roll back exchanges or queues created earlier. Declaration idempotency depends on **matching name, type, and properties/arguments**, not on placing objects inside the same `Declarables`.

## 2. Structuring by Feature

Suppose an e-commerce application has two features:

1. **Orders** processes `order.created` events on `shop.orders.events.x`, stores them in `shop.orders.projection.q`, and routes dead-lettered messages to `shop.orders.failed.q`.
2. **Notifications** receives email and SMS requests via `shop.notifications.commands.x`, with two queues `shop.notifications.email.q` and `shop.notifications.sms.q`.

Each feature gets **one configuration class** and **one `Declarables` bean**:

~~~text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrdersTopologyConfig.java
│   ├── OrderEventPublisher.java
│   └── OrderProjectionListener.java
└── notifications/
    ├── NotificationsTopologyConfig.java
    └── EmailNotificationListener.java
~~~

Routing diagram:

~~~mermaid
flowchart LR
    P1["Order publisher"] --> OX{"shop.orders.events.x<br/>topic"}
    OX -->|"order.created"| OQ[("shop.orders.projection.q<br/>quorum")]
    OQ -->|dead-letter| DLX{"shop.orders.dlx<br/>direct"}
    DLX -->|"order.failed"| DLQ[("shop.orders.failed.q")]
    P2["Notification sender"] --> NX{"shop.notifications.commands.x<br/>direct"}
    NX -->|"notification.email"| EQ[("shop.notifications.email.q")]
    NX -->|"notification.sms"| SQ[("shop.notifications.sms.q")]
~~~

**Ownership principle:** a feature is consistently responsible for its exchange/queue names, bindings, durability, queue type, and dead-letter routing. When resources are shared across multiple applications, clearly designate the **topology contract owner** instead of letting every service declare different attribute sets for the same queue name.

## 3. Preparing Spring Boot

Use JDK 17+ and a Spring Boot project supporting AMQP 0-9-1 with the starter:

~~~xml
<!-- In pom.xml, version managed by Spring Boot BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Example `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    dynamic: true   # Boot creates AmqpAdmin to declare topology; default is true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
~~~

The `guest/guest` account is only for local labs; in deployed environments, provide credentials via a secret manager/environment variables and appropriate `configure`, `write`, `read` permissions on the vhost. The following Java snippets use Spring AMQP 3.x as a typical API; when upgrading major versions, check the exact Spring API in use.

The application needs a standard Spring Boot entry point:

~~~java
@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

If both topology classes sit inside packages component-scanned by `ShopApplication`, Spring automatically registers the `Declarables` beans. You do not need to create a new `RabbitAdmin` just to declare these two groups when using a single broker and default auto-configuration.

## 4. Orders Topology Group: Exchange, Quorum Queue, DLX, and Binding

Create `orders/OrdersTopologyConfig.java`:

~~~java
package com.example.shop.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersTopologyConfig {

    public static final String EVENTS_EXCHANGE = "shop.orders.events.x";
    public static final String CREATED_KEY = "order.created";
    public static final String PROJECTION_QUEUE = "shop.orders.projection.q";

    public static final String DLX = "shop.orders.dlx";
    public static final String FAILED_KEY = "order.failed";
    public static final String FAILED_QUEUE = "shop.orders.failed.q";

    @Bean
    public Declarables ordersTopology() {
        TopicExchange events = new TopicExchange(
            EVENTS_EXCHANGE, true, false
        );
        DirectExchange deadLetterExchange = new DirectExchange(
            DLX, true, false
        );

        // Quorum queue for durable message storage; dead-lettered messages
        // will be routed to the DLX using routing key order.failed.
        Queue projection = QueueBuilder
            .durable(PROJECTION_QUEUE)
            .quorum()
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey(FAILED_KEY)
            .build();

        Queue failed = QueueBuilder
            .durable(FAILED_QUEUE)
            .quorum()
            .build();

        Binding createdBinding = BindingBuilder
            .bind(projection)
            .to(events)
            .with(CREATED_KEY);

        Binding failedBinding = BindingBuilder
            .bind(failed)
            .to(deadLetterExchange)
            .with(FAILED_KEY);

        return new Declarables(
            events,
            deadLetterExchange,
            projection,
            failed,
            createdBinding,
            failedBinding
        );
    }
}
~~~

Key details to understand accurately:

- `TopicExchange` matches routing keys by pattern; `order.created` here is a specific key. When you need to receive both `order.created` and `order.cancelled`, you can bind `order.*` per the business contract, but avoid overly broad wildcards that cause a queue to receive out-of-scope events.
- `QueueBuilder.durable(...).quorum()` declares a **quorum** queue rather than defaulting to classic. RabbitMQ must support this queue type and have matching node configuration; you cannot convert an existing classic queue into a quorum queue just by editing code.
- `deadLetterExchange(DLX)` and `deadLetterRoutingKey(FAILED_KEY)` attach arguments to the **source queue**. They do not make messages fail by themselves; messages only go to the DLX when a dead-letter condition occurs (e.g., reject/nack without requeue, TTL, queue length limit, or delivery limit on a quorum queue).
- `shop.orders.failed.q` is a failure parking queue for inspection and remediation. It **does not automatically retry** after a few seconds, and in production you must define clear inspection, reprocessing, or parking procedures.
- This is **one Spring bean** holding **six** `Declarable` objects. `RabbitAdmin` declares the exchanges/queues/bindings over AMQP once connected. Declaring multiple objects does not increase message count or create multiple consumers.

If the broker already has `shop.orders.projection.q` with a different type or arguments, RabbitMQ may return `PRECONDITION_FAILED`. Do not enable `ignoreDeclarationExceptions` to hide incompatibility; create a topology migration plan or a new queue with a matching name/contract.

## 5. Notifications Group: Multiple Queues Within One Feature

Create `notifications/NotificationsTopologyConfig.java`:

~~~java
package com.example.shop.notifications;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class NotificationsTopologyConfig {

    public static final String EXCHANGE = "shop.notifications.commands.x";
    public static final String EMAIL_KEY = "notification.email";
    public static final String SMS_KEY = "notification.sms";
    public static final String EMAIL_QUEUE = "shop.notifications.email.q";
    public static final String SMS_QUEUE = "shop.notifications.sms.q";

    @Bean
    public Declarables notificationsTopology() {
        DirectExchange exchange = new DirectExchange(
            EXCHANGE, true, false
        );
        Queue email = QueueBuilder.durable(EMAIL_QUEUE).quorum().build();
        Queue sms = QueueBuilder.durable(SMS_QUEUE).quorum().build();

        Binding emailBinding = BindingBuilder
            .bind(email)
            .to(exchange)
            .with(EMAIL_KEY);
        Binding smsBinding = BindingBuilder
            .bind(sms)
            .to(exchange)
            .with(SMS_KEY);

        return new Declarables(
            exchange,
            email,
            sms,
            emailBinding,
            smsBinding
        );
    }
}
~~~

Grouping summary for the example:

| `Declarables` bean | Exchange | Queue | Binding | Feature |
| --- | --- | --- | --- | --- |
| `ordersTopology` | `shop.orders.events.x` and `shop.orders.dlx` | `shop.orders.projection.q`, `shop.orders.failed.q` | `order.created`, `order.failed` | Order processing and failure tracking |
| `notificationsTopology` | `shop.notifications.commands.x` | `shop.notifications.email.q`, `shop.notifications.sms.q` | `notification.email`, `notification.sms` | Separating email and SMS delivery requests |

If Notifications later adds push notifications, only the **Notifications group** needs changes (adding a queue + binding and its listener). The Orders configuration remains untouched. When each feature becomes an independent microservice, you can move its entire topology class to the owning service after agreeing on shared resource governance.

## 6. Linking Topology to Message Publishing and Consuming Code

### Publisher Using Exchange/Routing Key Constants

Create `orders/OrderEventPublisher.java`:

~~~java
package com.example.shop.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void created(String orderId) {
        rabbitTemplate.convertAndSend(
            OrdersTopologyConfig.EVENTS_EXCHANGE,
            OrdersTopologyConfig.CREATED_KEY,
            orderId
        );
    }
}
~~~

### Consumer Referencing the Exact Queue Name

Create `orders/OrderProjectionListener.java`:

~~~java
package com.example.shop.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    @RabbitListener(queues = OrdersTopologyConfig.PROJECTION_QUEUE)
    public void onOrderCreated(String orderId) {
        // Demo: if handler succeeds, the Spring container ACKs the message
        // per acknowledge-mode=auto.
        System.out.println("Order projection received: " + orderId);
    }
}
~~~

Similarly, the email consumer simply uses `NotificationsTopologyConfig.EMAIL_QUEUE`. The publisher sends email commands to `NotificationsTopologyConfig.EXCHANGE` with routing key `NotificationsTopologyConfig.EMAIL_KEY`.

**Two important boundaries:**

1. `Declarables` defines **topology**; `RabbitTemplate`/`@RabbitListener` defines **send/receive flows**. Declaring a queue does not create a consumer; creating a listener does not mean the full topology is defined if the queue name is not declared appropriately.
2. `rabbitTemplate.convertAndSend(...)` sends the message, **but does not prove the broker confirmed durable persistence or the consumer processed it**. When high reliability is needed, configure publisher confirms and returns, track `CorrelationData`, and design idempotency/outbox and consumer error handling separately. Correct topology is only the first condition.

In the example, the body is the string `orderId` to avoid serialization dependencies. For real JSON events, define a schema/version and configure an appropriate message converter rather than treating default Java serialization as a cross-service contract.

## 7. When Does `RabbitAdmin` Declare the `Declarables`?

Workflow:

~~~mermaid
sequenceDiagram
    participant Spring as Spring Boot
    participant A as RabbitAdmin
    participant B as RabbitMQ broker
    Spring->>Spring: Create ordersTopology and notificationsTopology beans
    Spring->>A: ApplicationContext contains Declarables
    Note over A,B: When ConnectionFactory opens a connection
    A->>B: exchange.declare
    A->>B: queue.declare
    A->>B: queue.bind
    B-->>A: Declare-ok or error
    Spring->>B: RabbitTemplate publish / @RabbitListener consume
~~~

Key behaviors to remember:

- Auto-declaration by `RabbitAdmin` is usually **lazy**: it happens when a connection is opened, not immediately when the `@Bean` method returns. In an app with `@RabbitListener`, the listener container typically opens a connection at startup and triggers this step.
- When the application opens a new connection after a failure, the admin can **redeclare** topology known in the context. For durable queues/exchanges with consistent attributes, repeated declarations are valid; this is not a mechanism for migrating queue data automatically.
- `RabbitAdmin` detects both standalone `Queue`/`Exchange`/`Binding` beans and objects inside `Declarables` beans. Do not create **the same resource via two separate declarations** in the same application.
- Do not replace `Declarables` with `@Bean List<Queue>` or `@Bean Collection<Declarable>` expecting Spring to guess: the legacy collection scanning mechanism was disabled by default because it could pick up unrelated collection beans. Use `Declarables` as the intentional API.
- Items inside `Declarables` are objects inside the container. If another method needs a queue for `SimpleMessageListenerContainer`, you can call `getDeclarablesByType(Queue.class)` on the feature's bean, or reference the queue name using the defined constant.

### Is Editing Topology Safe Across Restarts?

| Change in code | On deploy / reconnect | Important note |
| --- | --- | --- |
| Add a new queue and new binding with unique names | `RabbitAdmin` can declare the additions | Check permissions and ensure consumers are ready. |
| Redeclare with same name and arguments | Usually valid/idempotent | Does not delete existing messages. |
| Change `durable`, `exclusive`, `autoDelete`, queue type, or `x-arguments` on an existing queue | Usually fails with `PRECONDITION_FAILED` | Design a migration / new queue and move consumers carefully. |
| Remove a queue from Java config | `RabbitAdmin` stops auto-declaring that queue from the bean | **Does not delete** the existing queue on the broker. |
| Change binding routing key | Declares the new binding | The old binding on the broker may still exist; manage its removal explicitly. |
| Disable an entire feature via feature flag | Topology/consumer beans may not be created | Existing durable resources on the broker are not automatically deleted. |

In production, treat topology changes as **versioned contracts with a migration process**, especially for quorum queues, DLX, TTL, policies, and routing keys used by multiple services.

## 8. Using `Declarables` with Environments and Feature Flags

Suppose the Notifications feature is only enabled in certain deployments. Add a condition to **the entire topology group**:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
    prefix = "features.notifications",
    name = "enabled",
    havingValue = "true",
    matchIfMissing = true
)
public class NotificationsTopologyConfig {
    // Same notificationsTopology() bean as in Section 5.
}
~~~

~~~yaml
features:
  notifications:
    enabled: false
~~~

This illustrates **adding an annotation** to the class in Section 5, not creating a duplicate class with the same name. When the flag is `false`, the `notificationsTopology` bean is absent from the context, so the admin does not receive this group's declarations.

**Keep consumers synchronized:** if you disable topology via a flag while `EmailNotificationListener` is still component-scanned and starts against a non-existent queue, the listener may wait for the queue or fail depending on configuration. Apply matching conditions to the associated listeners/producers, or designate a single owner for topology creation. `@Profile` can be applied similarly if a group is only used in `dev`/`test`.

**Feature flags do not clean up resources:** when `notificationsTopology` is turned off in a later deploy, durable queues already existing in RabbitMQ remain. Deleting them requires a separate administrative action after accounting for unprocessed messages and dependent services.

### Selectively Externalizing Resource Names

In multi-environment setups, you can prefix names by vhost or application name, such as `dev.shop.orders.projection.q`. However, if a producer sends to a different name than the consumer listens on, declaration may still succeed while routing fails. Centralize names in a configuration contract class, versioned together between the exchange-owning app and event-consuming apps.

## 9. Multiple Brokers or Multiple `RabbitAdmin` Instances

When an app connects to **one RabbitMQ cluster** using one `ConnectionFactory`, the simple approach in earlier sections usually suffices. When there are **multiple brokers/clusters** or multiple `RabbitAdmin` beans, you must specify who is allowed to declare each resource.

By default, a `RabbitAdmin` can declare all `Declarable` objects in the context when auto-startup is enabled. `Declarables` **only groups objects**; it does not automatically bind a group's resources to a specific admin.

For example, suppose a `RabbitAdmin` bean named `auditAdmin` has already been created from the audit broker's `ConnectionFactory`. In a separate `@Configuration`:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
Declarables auditTopology(@Qualifier("auditAdmin") RabbitAdmin admin) {
    DirectExchange exchange = new DirectExchange(
        "shop.audit.x", true, false);
    Queue queue = QueueBuilder.durable("shop.audit.events.q").build();
    Binding binding = BindingBuilder.bind(queue)
        .to(exchange)
        .with("audit.event");

    for (Declarable resource :
            new Declarable[] {exchange, queue, binding}) {
        resource.setAdminsThatShouldDeclare(admin);
    }

    return new Declarables(exchange, queue, binding);
}
~~~

The snippet above is an **illustrative method placed inside a `@Configuration`**, assuming `auditAdmin` already exists; it is not a standalone runnable Java file. You can also set `admin.setExplicitDeclarationsOnly(true)` on `auditAdmin` so it only declares resources explicitly assigned to it.

Watch **the remaining admins** as well: if they retain unrestricted scanning of all resources and have mismatched configuration, topology may appear on an unintended broker. In multi-broker designs, assign every related `Declarable` (exchange, queue, **and binding**) to its proper owner, set `explicitDeclarationsOnly` on each admin as needed, and configure `RabbitTemplate` and listener containers to use the right connection factory.

## 10. Common Errors and How to Handle Them

| Symptom | Causes worth checking | Resolution |
| --- | --- | --- |
| `Declarables` bean exists in Spring, but broker shows no queue | No connection to RabbitMQ yet, `AmqpAdmin` missing or disabled | Check `spring.rabbitmq.dynamic`, connection factory, connection logs, and `RabbitAdmin`. |
| `PRECONDITION_FAILED - inequivalent arg` | Queue/exchange with the same name exists with different type/properties | Compare `durable`, queue type, and arguments; plan a migration instead of ignoring the error. |
| Listener reports queue does not exist | Topology config outside component scan, conditional bean skipped, or declaration failed | Check beans and bindings in Management UI/CLI, `configure` permissions, and startup logs. |
| Publish does not enter queue | Routing key mismatches binding, wrong exchange/vhost, or publisher sent before topology was ready | Cross-check exchange type, binding key, queue, and publisher routing key. |
| Rejected messages do not reach DLQ | Missing DLX/binding, queue lacks dead-letter configuration, or message was requeued | Check `x-dead-letter-exchange`, `x-dead-letter-routing-key`, and nack/requeue policy. |
| Duplicate logical queues created | A feature declares in both `Declarables` and `@RabbitListener(bindings=...)`, or multiple services own it differently | Designate a single authoritative configuration source; align names and arguments. |
| Code changed, yet old queue still exists | `RabbitAdmin` is not a cleanup/migration tool | Plan queue deletion/migration after checking messages and consumers. |
| Topology declared on wrong broker | Multiple `RabbitAdmin` beans all scan `Declarable` beans | Use `setAdminsThatShouldDeclare` and `explicitDeclarationsOnly` where appropriate. |
| Consumer repeatedly reprocesses failing messages | `Declarables` does not define retry/ack; listener may requeue errors by default | Configure retry policy, DLX/parking, and idempotent processing separately. |

### Inspecting Directly on RabbitMQ

In a lab environment, after the application opens a connection, you can run:

~~~bash
# Exchanges by feature, type, and durability
rabbitmqctl list_exchanges -p / name type durable

# Queues by name, durability, and arguments
rabbitmqctl list_queues -p / name durable arguments

# Actual routing relationships between exchanges and queues
rabbitmqctl list_bindings -p / source_name destination_name routing_key
~~~

Expected output should include:

- `shop.orders.events.x` (topic), `shop.orders.dlx` (direct), and `shop.notifications.commands.x` (direct).
- `shop.orders.projection.q`, `shop.orders.failed.q`, `shop.notifications.email.q`, `shop.notifications.sms.q`.
- Bindings `order.created` to projection, `order.failed` to DLQ, `notification.email` to the email queue, and `notification.sms` to the SMS queue.
- The projection queue has `x-queue-type=quorum` and dead-letter arguments; the other queues have `x-queue-type=quorum` per the example.

Do not rely solely on the "Spring started" log: when auto-declaration fails or the app connects to the wrong vhost, the application may start partially while still missing the topology needed for messaging flows.

## 11. Hands-On Exercises

1. Create an application with the `spring-boot-starter-amqp` dependency, add `OrdersTopologyConfig` and `NotificationsTopologyConfig`, and start a lab RabbitMQ broker.
2. Run the application; use the CLI/Management UI to confirm **three exchanges**, **four queues**, and **four bindings** are declared accurately.
3. Call `OrderEventPublisher.created("order-1001")` from a lab entry point (such as a `CommandLineRunner`). Confirm `OrderProjectionListener` receives `order-1001`; if confirms are configured, cross-check the publisher confirm as well.
4. Send a command to `shop.notifications.commands.x` with routing key `notification.email`. Confirm only the email queue receives it; try `notification.sms` to verify the other queue.
5. Set `features.notifications.enabled=false` **and disable that feature's listeners**. Deploy against a fresh lab vhost to observe that only the Orders group is declared. Do not expect queues already present in the old vhost to vanish automatically.
6. Try changing `PROJECTION_QUEUE` to a new name in **another test vhost**, then deploy to observe creating a new queue and updating the listener. Never change `x-queue-type` on a production queue holding live data just to test.
7. Write a topology ownership table: feature, exchange/queue names, routing keys, queue types, DLX, consumers, and enable/disable conditions. Explain who owns migration when another service wants to share an exchange.

**Completion criteria:** articulate why `Declarables` is used instead of scattered beans, list the exact resources of each feature, explain how `RabbitAdmin` declares them and the limits of automatic topology updates, and verify actual routing on RabbitMQ.

## 12. References

- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, builder API, declaration conditions, and error handling.
- [Spring AMQP 3.2 – Declaring Collections of Exchanges, Queues, and Bindings](https://docs.spring.io/spring-amqp/reference/3.2/amqp/broker-configuration.html#declaring-collections-of-exchanges-queues-and-bindings): `Declarables` bean holding multiple exchanges/queues/bindings.
- [Spring Boot – Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.dynamic` and connection/listener properties.
- [Spring AMQP – Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `autoDeclare`, `RabbitAdmin`, and handling missing queues.
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges) and [Queues](https://www.rabbitmq.com/docs/queues): routing, declarations, and broker constraints.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter causes, routing, and operational notes.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability requirements, replication, and operational conditions.

> **Remember:** `Declarables` is a way to **organize topology declarations by feature in Spring**, whereas `RabbitAdmin` is the component that sends declaration commands to RabbitMQ. Grouping properly simplifies ownership management, routing audits, adding features, and operations; durability, retries, publisher confirms, and migrations still require explicit design at their respective layers.
