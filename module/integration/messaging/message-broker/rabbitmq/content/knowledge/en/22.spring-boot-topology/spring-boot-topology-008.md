# RabbitAdmin and Automatic Resource Declaration Timing

## 1. Lesson Objectives and Problem Statement

When programming RabbitMQ with Spring Boot, you can declare `Queue`, `TopicExchange`, and `Binding` as Spring beans, start the application, and see those resources appear in the RabbitMQ Management UI. What easily causes confusion is that **Spring creating beans in the JVM** and **RabbitMQ creating exchanges/queues/bindings on the broker** are two separate actions that do not necessarily happen at the same time.

`RabbitAdmin` is the Spring Rabbit component that executes topology declaration commands against RabbitMQ. Understanding *when* `RabbitAdmin` runs matters when an application starts before the broker, when multiple services declare the same queue, or when upgrading a queue from classic to quorum.

In the **Spring Boot and topology** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, this lesson bridges Spring AMQP configuration with exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, and the operational and security topics that follow.

After this lesson, you will be able to:

1. Explain the job of `RabbitAdmin` and the difference between **defining a bean** and **declaring a resource on the broker**.
2. Identify the event that typically triggers automatic declaration: **a RabbitMQ connection being created via `CachingConnectionFactory`**.
3. Define topology using `@Bean`, verify the result, and call `RabbitAdmin.initialize()` when explicit control over declaration is needed.
4. Distinguish `spring.rabbitmq.dynamic`, `RabbitAdmin.autoStartup`, `Declarable.shouldDeclare`, and `explicitDeclarationsOnly`.
5. Diagnose duplicate declarations, `PRECONDITION_FAILED` errors, missing configuration permissions, and cases where resources only appear after the app begins sending/receiving messages.

## 2. What Is `RabbitAdmin`?

`org.springframework.amqp.rabbit.core.RabbitAdmin` is an implementation of the `AmqpAdmin` interface in Spring AMQP/Spring Rabbit. It uses a Spring `ConnectionFactory` to open a channel and send AMQP commands to the RabbitMQ broker, such as:

| Broker operation | Pure Java Client | Spring Rabbit |
| --- | --- | --- |
| Declare exchange | `channel.exchangeDeclare(...)` | `RabbitAdmin.declareExchange(...)` or automatically from `Exchange` beans |
| Declare queue | `channel.queueDeclare(...)` | `RabbitAdmin.declareQueue(...)` or automatically from `Queue` beans |
| Create binding | `channel.queueBind(...)` | `RabbitAdmin.declareBinding(...)` or automatically from `Binding` beans |
| Delete resources | `exchangeDelete`, `queueDelete`, `queueUnbind` | Corresponding delete/unbind methods on `AmqpAdmin` |

`RabbitAdmin` is not a message broker, does not buffer all messages in application memory, and does not replace `RabbitTemplate` or listener containers. Its primary role is **topology management over an AMQP connection**. Specifically:

- `RabbitTemplate` is typically responsible for **publishing** and request/reply operations.
- `@RabbitListener` and listener containers are responsible for **consuming** and managing consumer lifecycles.
- `RabbitAdmin` is responsible for **declaring/deleting/querying** supported resources.
- The RabbitMQ broker is the actual source that **holds the state** of exchanges, queues, bindings, and policies.

A Spring Boot project normally uses `spring-boot-starter-amqp`, pulling in Spring Rabbit and the RabbitMQ Java Client. When auto-configuration conditions are met, Boot creates `RabbitAdmin` to support topology declaration.

## 3. When Are Beans Created, and When Is Topology Declared?

Consider the typical flow when `spring.rabbitmq.dynamic=true`, Spring has `RabbitAdmin` with `autoStartup` enabled, and `CachingConnectionFactory` is used:

```mermaid
sequenceDiagram
    participant Boot as Spring Boot
    participant Ctx as Spring Context
    participant Admin as RabbitAdmin
    participant CF as CachingConnectionFactory
    participant Broker as RabbitMQ broker

    Boot->>Ctx: Register Exchange / Queue / Binding beans
    Boot->>Ctx: Create RabbitAdmin and ConnectionFactory
    Note over Ctx,Broker: Having beans does not mean broker resources exist yet
    Ctx->>CF: RabbitTemplate or listener requests a connection
    CF->>Broker: Open AMQP connection
    CF->>Admin: Notify of new connection
    Admin->>Ctx: Locate Declarables to declare
    Admin->>Broker: exchange.declare
    Admin->>Broker: queue.declare
    Admin->>Broker: queue.bind
    Broker-->>Admin: Declaration result or error
    CF-->>Ctx: Connection ready for publish/consume
```

**Core point:** Spring creates topology descriptor beans while building the application context. `RabbitAdmin` normally declares them **when a new connection is opened** through the `CachingConnectionFactory` it manages—usually when `RabbitTemplate`, a listener container, or another component needs a connection. Therefore, **never assume that finishing `@Bean` creation means exchanges/queues already exist on the broker**.

Three common scenarios:

1. **Application does not publish, does not consume, and has not opened a connection:** Topology beans exist in the Spring Context, yet `RabbitAdmin` may not have sent any declare commands.
2. **Application has `@RabbitListener`:** The listener container usually establishes a connection at startup; that first connection can trigger `RabbitAdmin` to declare resources. Queue verification or declaration behavior also depends on the listener container type and its configuration.
3. **Application calls `RabbitTemplate.convertAndSend(...)`:** If no connection exists yet, the template triggers connection creation; `RabbitAdmin` can declare topology before publishing proceeds. If matching exchanges/queues/bindings already exist, the broker normally accepts repeated declarations with identical attributes.

`RabbitAdmin` can also redeclare when a connection is re-established after an interruption. This is **different from a controller that continuously diffs and reconciles every topology drift**: it does not mean Spring will upgrade queue types, delete old resources, or migrate messages between queues.

## 4. Complete Spring Boot Example: Declaring Exchange, Queue, and Binding

Suppose an application sends order events to exchange `orders.events.x`, routed by key `orders.created` to queue `orders.created.q`.

```mermaid
flowchart LR
    P[Order Publisher<br/>RabbitTemplate] -->|orders.created| E{{Topic Exchange<br/>orders.events.x}}
    E -->|binding: orders.created| Q[(Durable Queue<br/>orders.created.q)]
    Q --> C[Order Consumer]
    A[RabbitAdmin] -. declare .-> E
    A -. declare .-> Q
    A -. bind .-> Q
```

### 4.1. Dependencies

In a project already configured with the Spring Boot parent/BOM, add the dependency to `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Or in Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

The example omits an explicit starter version because it assumes the project uses Spring Boot's dependency management. `RabbitAdmin`, `RabbitTemplate`, `Queue`, `Exchange`, and `Binding` belong to Spring AMQP/Spring Rabbit; `Channel` belongs to the lower-level RabbitMQ Java Client.

### 4.2. Connection Configuration

In `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: true
```

Environment variables `RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` must be supplied when running the application. Only use `localhost` if the broker is reachable from the **same environment where the app runs**; Docker/Kubernetes containers usually need a hostname/Service DNS. Port `5672` is for standard AMQP, `5671` is typically for AMQP over TLS if configured on the broker; the HTTP management port `15672` is not an AMQP port.

`dynamic: true` allows Spring Boot to **auto-create an `AmqpAdmin`/`RabbitAdmin` bean when auto-configuration conditions are met**. This is the typical default. It does not guarantee the broker is ready, does not grant user permissions, and does not mean RabbitMQ will modify attributes of existing resources.

### 4.3. Declaring Topology with `@Bean`

Create `src/main/java/example/rabbit/OrdersTopology.java`:

```java
package example.rabbit;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersCreatedBinding(
            @Qualifier("ordersQueue") Queue ordersQueue,
            @Qualifier("ordersExchange") TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

The resulting objects are **Spring beans describing topology**:

- `ordersExchange`: durable topic exchange (`durable=true`), non-auto-delete.
- `ordersQueue`: durable queue, without custom TTL/DLX/queue type in this example.
- `ordersCreatedBinding`: binding between the queue and exchange using routing key `orders.created`.

When `RabbitAdmin` auto-declares topology, it finds the corresponding beans in the context and sends AMQP commands in the appropriate order: exchanges, queues, then bindings. Configuring a durable queue **only governs queue lifecycle** and does not by itself guarantee each published message has the required durability or broker confirmation; that is the responsibility of delivery mode, publisher confirms, and broker configuration.

### 4.4. Starting the Application and Triggering a Connection to Observe

Create `src/main/java/example/rabbit/RabbitAdminDemoApplication.java`:

```java
package example.rabbit;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class RabbitAdminDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(RabbitAdminDemoApplication.class, args);
    }

    // For lab environments only:
    // perform a RabbitTemplate operation to trigger opening a connection.
    @Bean
    ApplicationRunner sendDemoMessage(RabbitTemplate template) {
        return args -> {
            template.convertAndSend(
                    OrdersTopology.EXCHANGE,
                    OrdersTopology.ROUTING_KEY,
                    "order-1001"
            );
            System.out.println("Sent demo message");
        };
    }
}
```

Under normal configuration, `RabbitTemplate` needs a connection to publish, the connection is created via `CachingConnectionFactory`, and `RabbitAdmin` is notified and declares the topology beans. Next, the demo sends `order-1001` to the newly declared exchange. Verify via the RabbitMQ Management UI or CLI commands that the exchange, queue, and binding appeared and the queue can receive the message (if no other consumer picks it up).

**Note:** This `ApplicationRunner` **sends a new message on every application startup**; remove the demo runner after verification to avoid generating fake order events in real environments. If the broker is down, the account lacks permissions, or declaration conflicts occur, the application may throw an exception while opening the connection/declaring/publishing.

## 5. Four Ways to Control Declaration Behavior

### 5.1. `spring.rabbitmq.dynamic`: Letting Boot Create `RabbitAdmin`

```yaml
spring:
  rabbitmq:
    dynamic: false
```

With standard Spring Boot auto-configuration, `dynamic: false` means Boot **does not auto-create an `AmqpAdmin` bean for the application**. This is appropriate when topology is managed by infrastructure. However, if code manually declares a `RabbitAdmin`, calls `AmqpAdmin.declare...()`, or uses a listener configuration with its own declaration mechanism, changing this property alone **cannot guarantee all declare operations are disabled**.

### 5.2. `RabbitAdmin.setAutoStartup(false)`: Disabling Auto-Declare on Connection Listener

If you want a `RabbitAdmin` for manual use without auto-declaring every time a new connection opens, register the bean yourself:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitAdminConfig {
    @Bean
    RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);
        admin.setAutoStartup(false);
        return admin;
    }
}
```

When the application defines its own `RabbitAdmin` bean, Boot normally does not create the default `AmqpAdmin` bean. `setAutoStartup(false)` stops `RabbitAdmin` from automatically registering its connection-triggered declaration hook; **topology beans still remain in the context**. You can call `rabbitAdmin.initialize()` at a chosen moment to declare eligible beans:

```java
// Invoke from a controlled initialization phase,
// after the broker is ready and the account has declaration permissions.
rabbitAdmin.initialize();
```

Or declare a specific resource via `rabbitAdmin.declareQueue(queue)`, `declareExchange(exchange)`, or `declareBinding(binding)`. Manual operations hit the broker **immediately when called** (and may throw exceptions), independent of whether any automatic listeners are running.

> If listener containers and container-level `autoDeclare` are enabled, the container may invoke `RabbitAdmin.initialize()` in certain situations such as detecting a missing queue. Therefore, full control over declaration requires reviewing **both `RabbitAdmin` and listener container settings**, not just setting `autoStartup=false`.

### 5.3. `shouldDeclare`: Choosing Which Beans Are Auto-Declared

A `Queue`, `Exchange`, or `Binding` implementing `Declarable` can be marked to opt out of automatic declaration:

```java
@Bean
public Queue externalOrdersQueue() {
    Queue queue = QueueBuilder.durable("orders.external.q").build();
    queue.setShouldDeclare(false);
    return queue;
}
```

Keeping the bean in the Spring Context can still be useful for dependency injection, referencing the queue name, or documenting topology, while `RabbitAdmin` skips it when scanning eligible declarables. This neither deletes an existing queue on RabbitMQ nor creates the queue if it does not yet exist.

### 5.4. `explicitDeclarationsOnly` and `adminsThatShouldDeclare`: Separating Ownership

A system may connect to multiple brokers/vhosts, each with its own `RabbitAdmin`. If multiple admins scan all topology beans, they may try to declare resources on the wrong broker or across multiple vhosts. You can bind specific declarables to a specific admin:

```java
// Assumes the app already defines reportingConnectionFactory as a Spring ConnectionFactory.
@Bean
RabbitAdmin reportingAdmin(
        @Qualifier("reportingConnectionFactory") ConnectionFactory factory) {
    RabbitAdmin admin = new RabbitAdmin(factory);
    admin.setExplicitDeclarationsOnly(true);
    return admin;
}

@Bean
Queue reportingQueue() {
    Queue queue = QueueBuilder.durable("reporting.jobs.q").build();
    queue.setAdminsThatShouldDeclare("reportingAdmin");
    return queue;
}
```

Here `ConnectionFactory` is **`org.springframework.amqp.rabbit.connection.ConnectionFactory`**, not the native `com.rabbitmq.client.ConnectionFactory`; `@Qualifier` is `org.springframework.beans.factory.annotation.Qualifier`. `reportingConnectionFactory` must be configured separately beforehand. This snippet illustrates admin scoping, not a complete standalone runnable application.

`explicitDeclarationsOnly=true` tells that admin to declare only declarables **explicitly assigned to it**, helping govern topology per connection. If another admin is active without a similar restriction, inspect it too; assigning one admin to a queue does not automatically stop other admins from declaring that queue under their own configuration.

### Quick Comparison Table

| Mechanism | Scope of effect | When to use |
| --- | --- | --- |
| `spring.rabbitmq.dynamic=false` | Prevents Boot from auto-configuring the default admin under normal conditions. | External infrastructure owns the topology. |
| `admin.setAutoStartup(false)` | Disables automatic declaration when new connections are opened via that admin. | Want controlled manual declaration. |
| `declarable.setShouldDeclare(false)` | Excludes a specific bean when `RabbitAdmin` scans declarables automatically. | Bean only references a pre-existing or external resource. |
| `admin.setExplicitDeclarationsOnly(true)` | Only declares beans explicitly assigned to that admin. | Multi-broker / multi-vhost / multi-admin setups. |
| `admin.initialize()` | Instructs the admin to declare eligible beans **immediately when called**. | Explicit declaration after broker readiness. |
| `admin.declareQueue(...)` and related methods | Directly declares the passed resource. | Programmatic provisioning or explicit admin action. |

## 6. Connection Interruptions: Does `RabbitAdmin` Redeclare Automatically?

With standard auto-configuration, when `CachingConnectionFactory` opens a new connection after a network glitch or broker restart, its connection listener can invoke `RabbitAdmin.initialize()` and redeclare topology from the beans still in the context.

This is helpful if the broker restarted or a resource was lost, but note the limitations:

- Exchanges/queues/bindings may **already exist**; redeclaring with identical names and compatible attributes is generally repeatable.
- Differing queue/exchange parameters can cause the broker to reject with `PRECONDITION_FAILED` and close the channel involved.
- `RabbitAdmin` **does not migrate messages** from an old queue to a new queue, does not convert a classic queue to a quorum queue in place, and does not configure clustering or guarantee the broker has reached quorum.
- If an auto-delete or exclusive queue no longer exists, redeclaration also depends on which application and connection own that queue and RabbitMQ's lifecycle rules.
- Listener containers have their own consumer recovery mechanisms; auto-declaring topology does not mean messages were processed successfully or automatically acknowledged.

Spring manages connection, channel, listener, and recovery lifecycles at the framework level. When using Spring Rabbit, avoid adding custom native channel management outside the framework without fully understanding its caching/recovery behavior. Under heavy traffic, monitor broker readiness time, connection/channel counts, reconnection retries, and memory/disk alarms.

## 7. Mismatch Between Bean Config and Existing Topology: `PRECONDITION_FAILED`

This is a frequent operational scenario. Initially the broker has the queue:

```java
QueueBuilder.durable("orders.created.q").build();
```

Later, a new deployment changes the definition to:

```java
QueueBuilder.durable("orders.created.q")
        .quorum()
        .build();
```

The application sends `queue.declare` with **the same name but a different queue type**. RabbitMQ does not turn an existing queue into a quorum queue just via redeclaration. The broker can return `406 PRECONDITION_FAILED` describing the inequivalent property; the channel used for declaration is closed.

Attributes commonly checked on redeclaration include `durable`, `exclusive`, `autoDelete`, `x-queue-type`, and other queue arguments such as dead-letter/TTL; exact equivalence rules and exceptions depend on the RabbitMQ version and active policies.

**Proper resolution:**

1. Read the error from both Spring Rabbit and broker logs to identify the resource name and conflicting attribute.
2. Verify the actual topology in the live vhost, along with any policies or operator policies applied to the queue.
3. If changing queue type or an incompatible structure, create a new queue using a migration strategy: declare a new name, adjust bindings/routing, shift consumer traffic, and handle old backlog in a controlled manner.
4. When managing topology via IaC, agree on a single configuration source and deployment order before multiple services start simultaneously.

`RabbitAdmin.setIgnoreDeclarationExceptions(true)` (or ignoring exceptions on a specific declarable) can let declaration continue past certain errors, but **cannot fix incompatible resources**. Do not use that setting to mask queue type, permission, or production configuration errors.

## 8. Permissions and Who Should Declare Resources?

When `RabbitAdmin` declares exchanges/queues/bindings, the application account needs appropriate **RabbitMQ permissions** on the vhost. `configure`, `write`, and `read` permissions are checked depending on the operation and target object. A user with only publish/consume permissions **lacks declaration permissions**, so sending/receiving may be permitted while `RabbitAdmin` creating queues/exchanges is refused.

Permissions are usually structured around one of three models:

| Model | Who / what declares | Advantages and considerations |
| --- | --- | --- |
| Application self-manages topology | `RabbitAdmin` from the Spring Boot service. | Convenient for demos/dev or service-owned resources; requires matching `configure` permissions. |
| Infrastructure pre-declares | IaC, automation, RabbitMQ administrators. | Easy production governance, versioning/migration; apps only need runtime publish/consume permissions. |
| Split ownership | Publisher owns exchanges; consumer owns its own queues/bindings. | Reduces coupling between services; requires naming, permission, and deployment conventions. |

If infrastructure creates topology beforehand, the application can disable Boot's dynamic admin, avoid unintended redeclaration, and simply publish/consume via `RabbitTemplate`/`@RabbitListener`. However, ensure queues/exchanges/bindings are ready before the service begins work; Spring will not create resources when `RabbitAdmin` is disabled.

For dead-letter exchanges, retry queues, TTL, quorum queues, or load-limiting settings, choose where declarations live according to clear ownership. In particular, broker-side policies can be managed centrally instead of duplicating all parameters across every application.

## 9. Interaction with Listener Containers and `@RabbitListener`

Consumer example:

```java
@Component
class OrderConsumer {
    @RabbitListener(queues = OrdersTopology.QUEUE)
    void handle(String orderId) {
        System.out.println("Received: " + orderId);
    }
}
```

To use this, import `org.springframework.stereotype.Component` and `org.springframework.amqp.rabbit.annotation.RabbitListener`. Place the class under Spring Boot's component scan; the application needs the appropriate listener infrastructure (starter/auto-configuration or `@EnableRabbit` when required).

Points to distinguish:

- `@RabbitListener(queues = "orders.created.q")` **specifies the queue name to consume from**; by itself this usage does not define exchanges and bindings.
- When the listener container starts and opens a connection, `RabbitAdmin` can be triggered as described in Section 3.
- Some Spring Rabbit listener containers have an `autoDeclare` feature that asks `RabbitAdmin` to redeclare declarables if a missing queue is detected. This capability depends on container/config and requires a suitable admin; it is **not a general substitute for proper topology design**.
- If the queue does not exist and there is no permission or admin to declare it, the listener may fail to initialize/consume and retry connecting or report errors depending on configuration; do not assume the service will self-heal in every case.
- `@RabbitListener` acknowledges messages according to the listener container's acknowledgement configuration. This behavior is independent of whether `RabbitAdmin` succeeded in declaring exchanges/queues/bindings.

In a system with many consumers and heavy backlogs, avoid masking problems by endlessly increasing concurrency or prefetch. Watch `ready` and `unacked` message counts, latency, database capacity, and resource alarms to tune properly.

## 10. Preventing Unwanted Redeclarations in Multi-Service Systems

Suppose **Order Service** and **Notification Service** both declare `orders.created.q`, except one uses a classic queue and the other uses a quorum queue. When both services open connections, their `RabbitAdmin` instances send conflicting declaration commands. Even though both run Spring Boot and use `RabbitTemplate`, the error stems from the topology contract on the broker.

Establish beforehand:

1. Who owns exchanges, queues, and bindings; which services are allowed `configure` in the vhost.
2. Which names, queue types, durability, dead-lettering, TTL, arguments, and policies form the shared contract.
3. How many `RabbitAdmin` instances exist; which admin is permitted to declare on which broker/vhost.
4. When deploying a new service, whether topology must be provisioned beforehand or `RabbitAdmin` is allowed to create it on connection open.
5. When migrating a queue, how message draining and consumer cutover are coordinated to avoid losing or duplicating processing.

If multiple admins are truly needed, use `adminsThatShouldDeclare` and `explicitDeclarationsOnly` as in Section 5 to restrict scope. If topology is managed externally, avoid silently creating a `RabbitAdmin` or leaving listener `autoDeclare` enabled without reviewing the consequences.

## 11. Practice Checklist and Observing Results

Run through this in a learning RabbitMQ environment:

1. Prepare the broker, vhost, application account, and declaration permissions. Configure `application.yml` and start the app containing `OrdersTopology`.
2. Turn logging for `org.springframework.amqp.rabbit.core.RabbitAdmin` to an appropriate level when diagnosing, and observe when declare commands execute relative to connection establishment.
3. Run `RabbitAdminDemoApplication` with `ApplicationRunner`: verify exchange `orders.events.x`, queue `orders.created.q`, binding `orders.created`, and the demo message appear in the right vhost.
4. Remove `ApplicationRunner` and run an app with no listeners and no publishes: observe that merely having beans in the context **does not necessarily** create new resources on the broker.
5. Test `spring.rabbitmq.dynamic=false` with **no custom `RabbitAdmin`**, then provision topology manually and verify the application can still publish once the exchange/queue/binding already exist on the broker.
6. In a dedicated test environment, intentionally declare an existing queue with incompatible attributes to observe `PRECONDITION_FAILED`. Restore consistent names/attributes rather than hiding errors with `ignoreDeclarationExceptions`.
7. Check logs again when the broker restarts or connections are re-established; observe declaration events without deleting resources holding real data.

### Common Issues

| Symptom | Likely cause to check | Resolution |
| --- | --- | --- |
| `Queue` bean exists, but Management UI shows no queue | No connection opened yet; no `RabbitAdmin`; `dynamic=false`; declarable excluded. | Check connection open timing, admin, `shouldDeclare`, vhost. |
| Queue appears after the first publish | `RabbitAdmin` declared it when `RabbitTemplate` triggered the first connection. | Normal per lifecycle; if early provisioning is needed, use a controlled declaration step. |
| `ACCESS_REFUSED` during declare | User lacks permission on the vhost or resource. | Check `configure`/`read`/`write` permissions and credentials. |
| `406 PRECONDITION_FAILED` | Same name with different exchange/queue attributes. | Compare existing topology and bean config; design a migration. |
| Service A declares fine, Service B fails | Two admins define different settings or connect to different vhosts/brokers. | Align contracts and ownership; check admin/factory. |
| Resources disappear or listener fails after broker restart | Non-durable, auto-delete/exclusive queue, connection recovery, or failed redeclare. | Check queue durability and lifecycle; inspect admin/container/broker logs. |
| Beans exist, yet routing fails | Missing binding, wrong routing key/exchange, declaration skipped. | Verify topology in the right vhost and check unroutable messages/returns. |

## 12. Self-Check Questions

1. Why can a `@Bean Queue` be created successfully while the RabbitMQ broker still does not have the corresponding queue?
2. Which event usually triggers `RabbitAdmin` auto-declaration in an app using `CachingConnectionFactory`?
3. How do `spring.rabbitmq.dynamic=false` and `rabbitAdmin.setAutoStartup(false)` differ?
4. When infrastructure pre-created a `classic` queue, what happens if the bean is changed to `QueueBuilder.durable(name).quorum()`?
5. In an app with two `RabbitAdmin` beans connecting to two vhosts, how do you ensure queue A is declared only on vhost A?
6. Why doesn't `@RabbitListener(queues = "orders.created.q")` mean the application always has an `orders.created` binding?
7. On broker restart, does `RabbitAdmin` guarantee published messages are confirmed or listeners succeeded in business processing? Why or why not?

**Completion criteria:** explain the two distinct moments—**Spring creating beans** and **`RabbitAdmin` declaring resources on the broker**—implement the `Queue`/`Exchange`/`Binding` example while observing the first connection, configure automatic vs. manual declaration, and identify root causes of common declaration errors. This is the foundation for governing RabbitMQ topology in a controlled way with Spring Boot and Spring AMQP.
