# RabbitAdmin and Automatic Resource Declaration on Connection

## Lesson Objectives

In **SPRING_AMQP**, an application uses `RabbitTemplate` to send messages and `@RabbitListener` to receive messages from RabbitMQ. Before routing messages through exchanges, queues, and bindings, the broker needs those resources to exist. Spring AMQP provides **`AmqpAdmin`** and its **`RabbitAdmin`** implementation to declare resources in Java, while supporting **automatic declaration when the application establishes a connection to RabbitMQ**.

This lesson belongs to the **Resource Declarations** section, focusing on when declaration happens, how Spring Boot creates the admin, what gets auto-declared, and how to control this mechanism. This lays the groundwork for subsequent lessons on designing delivery acknowledgements, retries, dead-lettering, transactions, and system observability without relying on operators manually creating queues.

After this lesson, you will be able to:

- Distinguish **declaring beans in Spring** from **creating actual resources on the RabbitMQ broker**.
- Explain the role of `AmqpAdmin`, `RabbitAdmin`, and the connection-driven auto-declaration lifecycle.
- Declare `Exchange`, `Queue`, and `Binding` as `@Bean`s so the admin automatically builds the topology.
- Control auto-declaration in Spring Boot; know when to call the admin manually.
- Diagnose errors involving wrong queue names, wrong properties, missing connections, or multiple `RabbitAdmin` instances.

## 1. How Does Application Declaration Differ from Broker Declaration?

Consider an order-processing application:

- The producer sends the `order.created` event to the topic exchange `app.orders.events`.
- The exchange routes to the queue `app.billing.orders` via binding key `order.created`.
- The consumer uses `@RabbitListener` to read from `app.billing.orders`.

You can create exchanges, queues, and bindings through the RabbitMQ management UI, deployment scripts, or Spring AMQP declarations. With the last approach, when you write:

```java
@Bean
Queue billingQueue() {
    return QueueBuilder.durable("app.billing.orders").build();
}
```

Spring only has a **`Queue` object in the application context**. The broker does not necessarily have that queue yet, because actually declaring it on RabbitMQ requires an **AMQP connection** and a `queue.declare` command.

```mermaid
flowchart LR
    A["Spring ApplicationContext<br/>Exchange / Queue / Binding beans"] --> B["RabbitAdmin"]
    B -->|"When an AMQP connection exists"| C["RabbitMQ broker"]
    C --> E["Actual exchange"]
    C --> Q["Actual queue"]
    C --> D["Actual binding"]
```

Key points to remember:

| Concept | Where Does It Live? | Function |
|---|---|---|
| `Queue` / `Exchange` / `Binding` bean | Spring application memory | Describes the desired resource and configuration properties. |
| `ConnectionFactory` | Spring application | Creates connections to RabbitMQ, shared by publishers, listeners, and admin. |
| `AmqpAdmin` | Spring AMQP API | Interface for declaring, inspecting, and deleting resources. |
| `RabbitAdmin` | Spring application | `AmqpAdmin` implementation for RabbitMQ; can auto-declare when a connection is established. |
| Actual exchange, queue, binding | RabbitMQ broker | The topology the broker actually uses to route and store messages. |

**Bean name is not necessarily the resource name on the broker.** In the example, `billingQueue` is the default bean name; `app.billing.orders` is the queue name RabbitMQ knows. `@RabbitListener(queues = "app.billing.orders")` references the **queue name on the broker**.

## 2. What Does `RabbitAdmin` Do?

`RabbitAdmin` is Spring AMQP's implementation of `AmqpAdmin`. It uses a `ConnectionFactory` to issue AMQP 0-9-1 protocol declaration commands, including:

- `exchange.declare`: creates an exchange with the desired name, type, and properties.
- `queue.declare`: creates a queue with the desired name and properties.
- `queue.bind`: connects a queue to an exchange with a binding and routing/binding key.

In application code, you can use the general `AmqpAdmin` API:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Queue;
import org.springframework.stereotype.Service;

@Service
public class QueueProvisioner {
    private final AmqpAdmin amqpAdmin;

    public QueueProvisioner(AmqpAdmin amqpAdmin) {
        this.amqpAdmin = amqpAdmin;
    }

    public void createReportsQueue() {
        amqpAdmin.declareQueue(new Queue("app.reports.ready", true));
    }
}
```

Calling `declareQueue(...)` is an **imperative declaration**: you instruct the broker to create/verify the queue right when the method executes and connects successfully. If the queue already exists with compatible properties, the declaration is idempotent at the topology level. If properties conflict, the broker rejects it.

However, many applications do not need to call `declareQueue(...)` for every resource. `RabbitAdmin` has a mechanism to inspect resource declaration beans in the context and declare them automatically.

## 3. Connection-Lifecycle Auto-Declaration Mechanism

A common misconception is that **`@Bean Queue` makes the queue appear immediately when the Java object is instantiated**.

For a `RabbitAdmin` with `autoStartup = true`, the typical flow is:

1. Spring Boot creates `ConnectionFactory` and `RabbitAdmin` (if auto-configuration allows it).
2. Spring initializes `Exchange`, `Queue`, `Binding`, or `Declarables` beans.
3. `RabbitAdmin` registers to listen for connection-creation events from `ConnectionFactory`.
4. When `RabbitTemplate`, a listener container, or another component actually needs a connection, a connection is opened to RabbitMQ.
5. `RabbitAdmin` finds matching declarations in the Spring context and sends commands to the broker, typically in the order **exchange → queue → binding**.
6. Once the topology is valid, the application can publish/consume using the corresponding routing and queues.

```mermaid
sequenceDiagram
    participant Spring as Spring Boot
    participant Admin as RabbitAdmin
    participant Factory as ConnectionFactory
    participant Broker as RabbitMQ
    participant App as RabbitTemplate / Listener

    Spring->>Admin: Create admin, register connection listener
    Spring->>Spring: Create Exchange, Queue, Binding beans
    App->>Factory: Request AMQP connection
    Factory->>Broker: Open connection
    Factory-->>Admin: New connection established
    Admin->>Broker: exchange.declare
    Admin->>Broker: queue.declare
    Admin->>Broker: queue.bind
    Broker-->>Admin: Declaration succeeded
    App->>Broker: Publish or consume
```

The diagram depicts the common mechanism; initialization and listener details can depend on configuration and Spring AMQP version. The most important takeaway: **declaring on the broker requires a connection**. If an application only boots its context and no component opens a connection to RabbitMQ, you should not assume the queues have appeared on the broker.

### What triggers a connection?

- A `@RabbitListener` is activated: the listener container needs a connection to register a consumer.
- A call to `RabbitTemplate.convertAndSend(...)`: the template needs a connection to publish.
- The application explicitly calls the `AmqpAdmin` API or operations using `RabbitTemplate`.

Not every message triggers a declaration pass. The admin operates along the connection/initialization lifecycle, while normal publish operations reuse managed connections.

### What happens when a connection drops and is recreated?

`RabbitAdmin` can automatically redeclare the topology when `ConnectionFactory` establishes a new connection, which is useful for temporary queues or after a broker restart. However, **automatic redeclaration does not mean lost data is recovered**. Whether messages in the queue still exist depends on durability/persistence, queue type, broker state, and delivery-guarantee policies.

Do not rely on `RabbitAdmin` as an automatic migration tool for incompatible topology changes.

## 4. How Does Spring Boot Auto-Configure `RabbitAdmin`?

With the `spring-boot-starter-amqp` dependency, Spring Boot normally auto-configures `CachingConnectionFactory`, `RabbitTemplate`, and an `AmqpAdmin` of type `RabbitAdmin` when auto-configuration conditions are met.

Configuration in `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    dynamic: true
```

The `spring.rabbitmq.dynamic` property typically defaults to **`true`** in Spring Boot; it controls whether **Boot automatically creates `AmqpAdmin`**. If the application already defines its own `AmqpAdmin`, Boot usually does not create another default bean.

| Setting | Meaning in Standard Boot Configuration |
|---|---|
| Starter present and `spring.rabbitmq.dynamic=true` | Boot can create `AmqpAdmin` automatically; eligible topology beans are declared when a connection opens. |
| `spring.rabbitmq.dynamic=false` | Boot does not auto-configure `AmqpAdmin` via this dynamic mechanism. A `RabbitAdmin` that you **define yourself** can still operate. |
| Defining your own `RabbitAdmin` bean | Explicitly customize `autoStartup`, choose `ConnectionFactory`, and configure admin settings. |
| `RabbitAdmin.setAutoStartup(false)` | That admin does not run auto-declaration on connection events; you can still invoke imperative admin commands. |

**Distinguish the two switches:** `spring.rabbitmq.dynamic=false` affects **Spring Boot auto-configuration**; `RabbitAdmin.setAutoStartup(false)` affects **the auto-declaration behavior of an admin instance**. Do not treat these two settings as identical.

If an application has multiple `ConnectionFactory` or multiple `AmqpAdmin` beans, Boot's auto-configuration depends on specific bean conditions. In that case, you must specify which admin has authority to declare onto which broker, rather than assuming every admin manages all resources.

## 5. Complete Example: Letting Admin Auto-Create Exchange, Queue, and Binding

This example uses a Spring Boot application with `spring-boot-starter-amqp`, local RabbitMQ running at `localhost:5672`, and connection configuration as in the previous section.

To try with Gradle Groovy DSL, the primary dependency is:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

In Maven, the equivalent dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

The Spring Boot parent/BOM or your project's dependency management system selects compatible versions. If using local RabbitMQ with the `guest/guest` account, the default account should only be used for loopback development.

Create a `MessagingApplication.java` class:

```java
package com.example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class MessagingApplication {
    private static final String EXCHANGE = "app.orders.events";
    private static final String QUEUE = "app.billing.orders";

    public static void main(String[] args) {
        SpringApplication.run(MessagingApplication.class, args);
    }

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingOrdersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingOrdersBinding(
            @Qualifier("billingOrdersQueue") Queue queue,
            @Qualifier("ordersExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created");
    }

    @Bean
    ApplicationRunner sendDemoEvent(RabbitTemplate rabbitTemplate) {
        return args -> rabbitTemplate.convertAndSend(
                EXCHANGE, "order.created", "orderId=42");
    }

    @RabbitListener(queues = QUEUE)
    public void onOrderCreated(String payload) {
        System.out.println("Billing received: " + payload);
    }
}
```

**Explanation:**

1. Three `@Bean` methods describe a **durable topic exchange**, a **durable queue**, and a binding from the exchange to the queue with key `order.created`.
2. Nowhere in the code are `declareExchange`, `declareQueue`, or `declareBinding` called directly.
3. When the listener container starts or `RabbitTemplate` opens a connection, an eligible `RabbitAdmin` declares these beans on RabbitMQ.
4. `sendDemoEvent` sends `orderId=42` through exchange `app.orders.events`. RabbitMQ uses binding key `order.created` to route to `app.billing.orders`.
5. The listener reads from **the broker's queue name**, and the expected output is `Billing received: orderId=42`.

```text
Spring @Bean objects                  RabbitMQ broker
----------------------                ----------------------
TopicExchange ordersExchange   --->   exchange: app.orders.events
Queue billingOrdersQueue       --->   queue:    app.billing.orders
Binding billingOrdersBinding   --->   binding:  order.created

RabbitTemplate --order.created--> app.orders.events
                                     |
                                     v
                             app.billing.orders
                                     |
                                     v
                            @RabbitListener
```

To observe resource creation, you can open RabbitMQ Management (usually `http://localhost:15672` if using a management image with port 15672 published). Check the name, type, durable property, and binding of each resource.

If the queue already has a consumer, the test message may be consumed immediately; seeing `Ready = 0` in the UI does not mean the queue was not created or publishing failed.

## 6. Imperative Declaration and `initialize()`

Auto-declaration suits static topologies described via Spring beans. When you need to create resources conditionally at runtime, you can call methods on `AmqpAdmin`:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;

public class ReportTopologyProvisioner {
    private final AmqpAdmin admin;

    public ReportTopologyProvisioner(AmqpAdmin admin) {
        this.admin = admin;
    }

    public void declareNow() {
        DirectExchange exchange =
                new DirectExchange("app.reports.direct", true, false);
        Queue queue = new Queue("app.reports.ready", true);
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with("report.ready");

        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(binding);
    }
}
```

Declaration order matters when operating manually: the exchange and queue must exist before the binding is created. Unlike auto-declared beans, local objects inside `declareNow()` **are not automatically discovered by the admin in the Spring context**; they are only sent to the broker when `declareNow()` is invoked.

With a specific `RabbitAdmin`, the `initialize()` method can instruct the admin to run the declaration process for the topology beans it manages. For example:

```java
import org.springframework.amqp.rabbit.core.RabbitAdmin;

// Use when you want to explicitly run the admin's declaration pass.
rabbitAdmin.initialize();
```

You do not need to call `initialize()` after every publish. It is useful in certain administrative workflows or when you explicitly control declaration timing. When the broker is unreachable or the topology conflicts, declaration commands can still fail; `initialize()` is not a mechanism that "self-heals" every connection error.

## 7. `Declarables`: Grouping a Set of Resources

When a feature involves multiple related exchanges, queues, and bindings, Spring AMQP provides `Declarables` to group definitions into a single bean.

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
public class AuditTopologyConfiguration {
    @Bean
    Declarables auditTopology() {
        TopicExchange exchange =
                new TopicExchange("app.audit.events", true, false);
        Queue queue = QueueBuilder.durable("app.audit.order-events").build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with("order.#");

        return new Declarables(exchange, queue, binding);
    }
}
```

The admin can inspect the `Declarable` objects inside `Declarables` and declare them as if they were standalone beans. `Declarables` keeps a topology group clearly structured; it **does not create an atomic transaction** across declare operations. If the last command fails, earlier declarations may already exist on the broker.

## 8. Controlling Auto-Declaration per Resource

Not every `Queue`/`Exchange`/`Binding` bean has to be auto-declared by an admin. These types support configuration through the `Declarable` interface, such as `setShouldDeclare(false)`.

```java
@Bean
Queue externallyManagedQueue() {
    Queue queue = QueueBuilder.durable("external.billing.orders").build();
    queue.setShouldDeclare(false);
    return queue;
}
```

The queue above is still described in the Spring context, yet the admin will **not auto-declare it**. This approach fits when a queue is managed by infrastructure platform tooling and the application is only permitted to read from or write to an existing resource.

With **multiple `RabbitAdmin` instances**, each bound to a connection/broker or virtual host, topology ownership must be partitioned. You can:

- Explicitly assign a `ConnectionFactory` to each `RabbitAdmin`.
- Restrict which admins are allowed to declare each `Declarable` using `setAdminsThatShouldDeclare(...)` when appropriate.
- Avoid letting every admin unintentionally auto-declare all resources onto multiple brokers.

Example of defining an admin manually for a configured connection factory:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitAdminConfiguration {
    @Bean
    RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);
        admin.setAutoStartup(true);
        return admin;
    }
}
```

**This is a customization option**, not a bean you are required to define manually in every Spring Boot app. If Boot already auto-configures an appropriate `AmqpAdmin`, you only need to declare your topology beans. If you create an admin yourself, verify no other configuration accidentally creates a competing admin.

### Temporary resources and redeclaration

Queue `durable`, `exclusive`, and `auto-delete` flags have distinct meanings:

| Property | Impact |
|---|---|
| `durable=true` | Queue definition can survive broker restarts. Insufficient to guarantee messages are safely persisted. |
| `exclusive=true` | Queue can only be used by the owning connection and is deleted when that connection closes. |
| `autoDelete=true` | Broker may delete the queue when the last consumer unsubscribes, if the queue has had a consumer. |
| `arguments` | Additional settings such as TTL, dead-letter exchange, or queue type (broker-dependent). |

`RabbitAdmin` supports automatic redeclaration after a new connection is established, especially useful for temporary resources. Even so, when using exclusive or auto-delete queues, you must design consumer recovery, queue creation timing, and permissions accordingly.

## 9. Common Errors When Declaring Resources

### 9.1. Bean exists, yet queue does not appear

Check in order:

1. Has the application actually opened a RabbitMQ connection? If no publisher or listener uses the broker, auto-declaration may not have run yet.
2. Is `spring.rabbitmq.dynamic` enabled so Boot creates an admin? Is there a custom `RabbitAdmin` bean configured by the app?
3. Does `RabbitAdmin` have `autoStartup` enabled?
4. Was the `Queue` bean actually created in the application context (e.g., disabled by `@Profile` or `@ConditionalOnProperty`)?
5. Does the resource have `setShouldDeclare(false)` or is it restricted to another admin?
6. Are you looking at the right RabbitMQ **host**, **virtual host**, and broker instance?

Typically, when starting out with `RabbitAdmin`, enable appropriate logging to inspect broker declarations and startup errors:

```yaml
logging:
  level:
    org.springframework.amqp.rabbit.core.RabbitAdmin: DEBUG
```

This is a diagnostic configuration; avoid leaving overly broad DEBUG logging enabled in production if it produces large logs or exposes unnecessary metadata.

### 9.2. Queue already exists, yet declaration fails

Suppose the broker already has the queue `app.billing.orders` created with `durable=false`. In code, you change it to:

```java
@Bean
Queue billingOrdersQueue() {
    return QueueBuilder.durable("app.billing.orders").build();
}
```

If the queue name is the same but actual properties are incompatible, the broker may return `PRECONDITION_FAILED - inequivalent arg ...`. In AMQP, declaring a queue/exchange **does not arbitrarily update properties** of an existing resource.

The resolution is to inspect the running topology state, assess data and consumer impact, and execute a planned resource migration. **Do not delete a queue holding messages just to let the application start.** Similarly, changing an exchange from `direct` to `topic` under the same name can cause conflicts.

### 9.3. Exchange and queue declared successfully, yet binding is missing

Possible causes:

- No `Binding` bean was created or the bean sits outside component scan scope.
- The binding references the wrong **exchange/queue name**, or depends on a resource not yet declared.
- The admin lacks permission to create bindings due to user permissions on the virtual host.
- An earlier declaration error prevented the pass from completing.

Example of valid code for a topic exchange:

```java
@Bean
Binding billingOrdersBinding(
        @Qualifier("billingOrdersQueue") Queue queue,
        @Qualifier("ordersExchange") TopicExchange exchange) {
    return BindingBuilder.bind(queue).to(exchange).with("order.created");
}
```

Here `order.created` is the **binding key**, not a queue name. When publishing, `RabbitTemplate` must send to the right exchange with a matching routing key.

### 9.4. Misconceptions about reliability

| Statement | What to Understand |
|---|---|
| "RabbitAdmin declared the queue, so messages are guaranteed not to be lost." | Admin handles **topology**. Message durability requires considering publisher confirms, persistent messages, queue type, and broker health. |
| "Listener finished running, meaning RabbitAdmin acknowledged the message." | Consumer acknowledgement belongs to the listener container's delivery mechanism, **not RabbitAdmin**. |
| "Enabling auto-declare will automatically create DLQ and retries for every queue." | Only explicitly declared or configured resources appear; retry/DLX require separate policies. |
| "You can modify any queue property by changing the bean and restarting." | The broker only accepts **compatible** redeclarations; conflicting changes require migration. |
| "The app hasn't opened a connection yet, but all `@Bean Queue`s exist on the broker." | Java beans and broker resources are two separate stages. |

## 10. Hands-On Verification of Auto-Declaration

Try with a RabbitMQ environment dedicated to learning:

1. Start RabbitMQ. If using Docker, you can run:

   ```bash
   docker run -d --name rabbitmq-admin-lab \
     -p 5672:5672 -p 15672:15672 \
     rabbitmq:4-management
   ```

2. Run the application from **section 5** and inspect the logs. Because the listener/container opens a connection, `RabbitAdmin` can automatically create the topology.
3. Open RabbitMQ Management and inspect exchange `app.orders.events`, queue `app.billing.orders`, and binding `order.created`.
4. Change the routing key when publishing to `order.shipped` while keeping binding `order.created`; observe that the listener does not receive this message. This proves the binding participates in routing—merely having an auto-created queue is not enough.
5. Set `spring.rabbitmq.dynamic=false` **in a fresh lab environment without a custom admin**, then run again after ensuring the lab topology has been safely removed. Observe that Boot no longer auto-creates an admin via the dynamic property. If the broker still has exchanges/queues from an earlier run, they may remain; do not mistake their presence as proof that auto-declaration ran.
6. Re-enable `spring.rabbitmq.dynamic=true` and verify that on first connection open, resources can be declared again.

### Self-Check Questions

**Question 1.** `@Bean Queue` exists in the Spring context, but the broker is not running yet. Does the queue exist on the broker?

**Answer:** You cannot conclude it exists. The bean is only an in-app definition; if the broker did not already have the queue, Spring cannot create the actual resource yet because it cannot connect.

**Question 2.** Does `RabbitAdmin` automatically place a message into a dead-letter queue after a listener throws an exception?

**Answer:** No. RabbitAdmin handles declarations; reject/requeue and dead-lettering are determined by consumer acknowledgements, listener configuration, and broker policies.

**Question 3.** When Spring Boot has `spring.rabbitmq.dynamic=false`, we manually declare `@Bean RabbitAdmin` with `autoStartup=true`. Could auto-declaration still happen?

**Answer:** Yes. `dynamic=false` prevents Boot from creating the default admin; it does not disable a `RabbitAdmin` created and configured by the application itself.

**Question 4.** A queue currently has `durable=false` on the broker. Changing the bean to `durable=true` and restarting will automatically upgrade that queue, right?

**Answer:** No. The broker usually rejects redeclarations with incompatible properties. You must design a controlled topology change.

## Key Takeaways

- **`@Bean Exchange` / `Queue` / `Binding` describe topology**; `RabbitAdmin` is what sends declaration commands so the broker creates actual resources.
- Auto-declaration is normally tied to **connection creation events**, not the moment you write or instantiate Java beans.
- Spring Boot normally auto-creates `AmqpAdmin` when the starter is present and `spring.rabbitmq.dynamic=true`. `RabbitAdmin.setAutoStartup(false)` is a different setting on the admin itself.
- `AmqpAdmin` supports imperative declarations; `Declarables` groups topology beans; `setShouldDeclare(false)` and admin selection help control scope.
- Redeclaring with **compatible** configuration is generally safe; **conflicting** configuration causes errors and requires migration.
- RabbitAdmin manages **resources**, while asynchronous processing reliability requires combining routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, and real-world monitoring.
