# Auto-Configuration Roles of RabbitTemplate, RabbitAdmin, and Listener Container Factory

In a Spring Boot application connected to RabbitMQ, we often just add the starter, declare connection parameters, create a few queue/exchange/binding beans, and then call `RabbitTemplate` or annotate methods with `@RabbitListener`. Much of the behind-the-scenes work is prepared by **Spring Boot AMQP auto-configuration**: connecting to the broker, creating the message-sending object, providing the topology declaration component, and configuring the factory that creates consumers.

This lesson belongs to the **Setup** chapter of the **SPRING_AMQP** module. The goal is to understand precisely **who creates which bean, what each bean is responsible for, when auto-configuration takes effect, and how to customize it while preserving useful default configuration**. This is the foundation so that lessons on exchanges, queues, bindings, `RabbitTemplate`, `@RabbitListener`, delivery confirmations, retries, dead-lettering, transactions, and observability behave as expected.

After this lesson, you will be able to:

- Explain the distinct roles of `RabbitTemplate`, `RabbitAdmin`, and `RabbitListenerContainerFactory`.
- Trace the flow from `spring.rabbitmq.*` configuration to connection, topology declaration, publishing, and receiving messages.
- Distinguish a listener container **factory** from a running listener container.
- Identify cases where Spring Boot pre-creates beans, backs off when the application defines its own beans, or does not declare queues as expected.
- Build a short message send/receive flow, then customize the listener factory based on load and reliability requirements.

## 1. What Does AMQP Auto-Configuration Handle?

Without auto-configuration, an application would have to manually wire at least a connection factory, a template for sending, an admin for creating queues/exchanges/bindings, and a listener container for reading messages. Spring Boot performs most of that work based on the starter and configuration properties.

```mermaid
flowchart TD
    A["Spring Boot application<br/>spring-boot-starter-amqp"] --> B["RabbitMQ properties<br/>spring.rabbitmq.*"]
    B --> C["Rabbit connection factory"]
    C --> D["RabbitTemplate<br/>publish message"]
    C --> E["AmqpAdmin / RabbitAdmin<br/>declare topology"]
    C --> F["RabbitListenerContainerFactory<br/>create listener containers"]
    E --> G["Exchange · Queue · Binding"]
    D --> H["RabbitMQ broker"]
    G --> H
    F --> I["@RabbitListener methods"]
    I <--> H
```

**Three scopes must be distinguished:**

1. **Application-side object configuration:** Spring Boot creates and configures beans such as `RabbitTemplate` or the listener container factory.
2. **Broker-side infrastructure declaration:** `RabbitAdmin` sends requests to create exchanges, queues, and bindings based on their corresponding definitions.
3. **Runtime message processing:** the producer sends messages via `RabbitTemplate`; the listener container pulls messages from the queue, invokes `@RabbitListener`, and ACKs/NACKs as configured.

Having a `RabbitTemplate` bean does not mean the queue already exists. Having a queue on the broker does not mean a listener is attached. Having `@RabbitListener` does not automatically guarantee queue declaration succeeded. Separating these three layers helps isolate failures.

### 1.1. Components used in Spring Boot

When AMQP dependencies and auto-configuration conditions are satisfied, the application typically has:

| Component | Typical type | Responsibility |
|---|---|---|
| `ConnectionFactory` | `CachingConnectionFactory` | Provides connections/channels for communicating with RabbitMQ |
| `RabbitTemplate` | `RabbitTemplate` | Sends messages and performs RPC-style request/reply when configured |
| `AmqpAdmin` | `RabbitAdmin` | Declares, inspects, or manipulates topology on the broker |
| `RabbitListenerContainerFactory` | Usually `SimpleRabbitListenerContainerFactory` | Creates listener containers according to configuration |
| Listener container | Container created by the factory | Receives deliveries, manages consumer threads and acknowledgements |
| `RabbitListenerEndpointRegistry` | Spring AMQP registry | Manages the lifecycle of containers for `@RabbitListener` methods |

This is a **responsibility map**, not a claim that all beans are always present in every project. The actual result depends on the classpath, configuration, application-defined beans, and the Spring Boot/Spring AMQP versions in use.

### 1.2. Common conditions for auto-configuration

Applications usually start with the starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

Spring Boot activates RabbitMQ auto-configuration when the required libraries are on the classpath and the corresponding conditions are met. Default beans typically carry conditions checking that **no application-provided bean exists**, so when you define your own bean of the same type, Boot may back off and skip creating the default one.

Example configuration for local RabbitMQ:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    virtual-host: /
```

These properties describe **how to connect**; they do not define business exchanges or queues. In production environments, supply credentials via secrets, restrict permissions, configure TLS, and operate the broker independently from the application.

> **Note:** Having libraries on the classpath and a `RabbitTemplate` bean only proves that the application side has been initialized. The actual connection to RabbitMQ may only be opened when a bean performs an operation or when a listener starts; the broker might not even be ready at bean initialization time.

## 2. RabbitTemplate: The Application's Message-Sending Gateway

`RabbitTemplate` performs operations to send messages to exchanges, manages acquiring connections/channels from `ConnectionFactory`, and coordinates with message converters. Producers do not need to open sockets manually or handle AMQP frames.

Common APIs:

- `convertAndSend(exchange, routingKey, payload)`: converts an object into a message and publishes it.
- `send(exchange, routingKey, message)`: directly sends a `Message` object that already has a body and properties.
- `receive(...)`: pulls a message from a queue using a polling model, in appropriate cases.
- `convertSendAndReceive(...)`: sends a request and waits for a reply under a request/reply pattern; this is not the default style for asynchronous event processing.

Example of a producer injected with the Boot-created template:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderCreatedPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderCreatedPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                orderId
        );
    }
}
```

A `RabbitTemplate` instance can be reused across calls; in typical applications, let Spring manage its lifecycle and dependency injection instead of creating a new template per request.

### 2.1. What does Boot configure on the template?

Depending on the current version and configuration, auto-configuration or the corresponding configurer may apply:

- The `ConnectionFactory` configured by the application.
- A message converter registered per Spring Boot conventions.
- Template properties such as retry, timeout, and default exchange/routing key if configured.
- Publisher confirm, publisher return, and mandatory options from connection/template settings.

For example, producer-side confirmation settings:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Interpret these signals accurately:** publisher confirms confirm the publish status at the broker under the confirm mechanism; publisher returns let you know when a message cannot find a destination queue under appropriate return conditions; neither mechanism confirms that a consumer has finished business processing. For the application to actually know the outcome, you also need callbacks or APIs to track confirms/returns—just adding YAML properties is not enough.

### 2.2. How to customize the template safely

If you only need to change properties already supported by Boot, prefer configuring `spring.rabbitmq.*`. If you must define your own `RabbitTemplate`, do not accidentally discard all property-based settings.

Example using `RabbitTemplateConfigurer` provided by Spring Boot:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.autoconfigure.amqp.RabbitTemplateConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomTemplateConfiguration {
    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            RabbitTemplateConfigurer configurer) {
        RabbitTemplate template = new RabbitTemplate();
        configurer.configure(template, connectionFactory);
        // Perform additional application-specific customization here if needed.
        return template;
    }
}
```

When you declare your own `RabbitTemplate` bean, Spring Boot generally backs off and uses your bean. The configurer preserves supported settings from Boot's configuration before you add custom behavior. Exact class paths and options should be checked against your actual dependency version.

**Common pitfall:** an application ends up with both a default template and multiple custom templates; injection by type alone can become ambiguous. When multiple beans of the same type exist, disambiguate explicitly with `@Qualifier` or `@Primary` according to intent.

## 3. RabbitAdmin: Declaring Exchanges, Queues, and Bindings

`RabbitAdmin` is an implementation of the `AmqpAdmin` interface. Its primary role is translating infrastructure definitions in the Spring context to the RabbitMQ broker.

Java configuration describing topology:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "notifications.order-created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding notificationBinding(
            Queue notificationQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(notificationQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

When `AmqpAdmin`/`RabbitAdmin` is enabled and detects `Exchange`, `Queue`, and `Binding` beans, Spring AMQP issues the corresponding declarations on the broker when a connection is established and at connection recovery points according to its mechanism.

**These beans are only topology descriptions while inside the Spring context.** The broker is where messages are actually routed and stored. In the example, the `Queue` bean has `durable=true`, yet message durability itself and publish confirmations are separate concerns.

### 3.1. When is RabbitAdmin created?

In common Spring Boot RabbitMQ configurations, `spring.rabbitmq.dynamic` controls creation of the default `AmqpAdmin` bean; when enabled (typically the default), Boot can provide `RabbitAdmin` if bean conditions are met and the application has not replaced it.

```yaml
spring:
  rabbitmq:
    dynamic: true
```

If `dynamic: false` is set, the application no longer relies on Boot's default `AmqpAdmin` bean to auto-declare topology. However, that **does not prevent** application code or another component from instantiating its own admin and triggering declarations; inspect the actual beans.

For example, a production system that manages topology via Terraform, deployment scripts, or a separate infrastructure workflow may intentionally prevent the application from auto-declaring topology. All components must then use pre-created exchange/queue names.

### 3.2. "Auto-declare" does not mean "auto-fix mismatches"

Declaring an already-existing queue with incompatible properties (such as queue type, durable flag, or certain arguments) can cause a broker error rather than updating the queue as desired. Topology changes must be managed intentionally.

Points to remember:

- `RabbitTemplate` **does not** automatically create a queue just because you send to an exchange.
- `@RabbitListener(queues = "some.queue")` only references a queue name; if the queue does not exist and is not declared by another mechanism, the listener may fail to start.
- Queues, exchanges, and bindings are typically declared via their corresponding beans, supported topology-declaration annotations, or external infrastructure.
- If auto-declaration is disabled or the broker does not grant the user permission to create topology, the application must ensure broker configuration is ready before listeners consume messages.
- Do not rely on ad-hoc bean changes as a substitute for topology migration procedures in live systems.

To inspect or manipulate topology imperatively, you can inject `AmqpAdmin` and call its APIs, though most Spring Boot applications only need to declare `Queue`/`Exchange`/`Binding` beans and rely on automatic behavior.

## 4. Listener Container Factory: Blueprint for Creating Consumers

`@RabbitListener` is merely a declaration that a method should receive messages. The actual work of receiving messages is performed by a **listener container**. It acquires a connection/channel, registers a consumer, receives deliveries, converts payloads into method parameters, and manages threads and acknowledgements.

**Listener container factory** is the object that creates and configures those containers. The factory itself is **not** an active consumer receiving messages.

```mermaid
flowchart TD
    A["@RabbitListener(queues = ...)"] --> B["RabbitListenerEndpointRegistry"]
    C["rabbitListenerContainerFactory"] --> B
    B --> D["Listener container #1"]
    B --> E["Listener container #2"]
    D --> F["RabbitMQ queue A"]
    E --> G["RabbitMQ queue B"]
    D --> H["Handler method A"]
    E --> I["Handler method B"]
```

Spring Boot usually pre-configures a default factory bean named **`rabbitListenerContainerFactory`**. When `@RabbitListener` does not specify a custom `containerFactory`, the listener mechanism uses this default factory.

Example:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {
    @RabbitListener(queues = OrderTopology.QUEUE)
    public void handle(String orderId) {
        System.out.println("Received order.created for " + orderId);
    }
}
```

With the standard Spring Boot starter and auto-configuration, annotation processing support is enabled so you can use `@RabbitListener`. In plain Spring Framework/Spring AMQP setups without Boot, you must verify that annotation support is enabled, typically via `@EnableRabbit`.

### 4.1. Two common listener container types

| Type | Corresponding factory | High-level characteristics |
|---|---|---|
| `SimpleMessageListenerContainer` | `SimpleRabbitListenerContainerFactory` | Manages consumers with a simple model supporting concurrency and consumer scaling |
| `DirectMessageListenerContainer` | `DirectRabbitListenerContainerFactory` | Consumers receive deliveries directly on client threads, with dedicated consumer management options |

Depending on the Boot version, the default listener container type is usually `simple` and can be changed via the supported property:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
        acknowledge-mode: auto
```

These `simple.*` properties apply to the **simple** type; if switching to `direct`, you must use the corresponding `spring.rabbitmq.listener.direct.*` properties rather than assuming all settings are identical.

Explanation of the illustrative parameters:

- `concurrency: 2`: starts with two concurrent consumers in the simple model.
- `max-concurrency: 4`: allows scaling up the consumer count per the container's concurrency management behavior.
- `prefetch: 20`: limits the number of unacknowledged deliveries pre-allocated to a consumer via AMQP/QoS; setting it too high can cause uneven distribution or hold many unconfirmed messages.
- `acknowledge-mode: auto`: Spring's listener container automatically ACKs after successful processing and applies error policies when the handler throws an exception.

**Easy to confuse:** Spring's `acknowledge-mode: auto` differs from the broker's *no-ack/autoAck* mode, which treats messages as acknowledged immediately upon delivery. With Spring's `AUTO`, if the handler fails, the outcome depends on retry configuration, error handlers, and requeue/reject policies.

### 4.2. Custom factory for a group of listeners

A system may need two types of consumers: email processing that tolerates high concurrency, and payment processing that limits concurrency/prefetch to avoid overloading the database. Create a named factory and assign it to the listeners that need it.

Example creating a factory named `fastRabbitListenerContainerFactory` using Spring Boot's configurer:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerFactoryConfiguration {
    @Bean("fastRabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory fastRabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        configurer.configure(factory, connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);

        return factory;
    }
}
```

Then select that factory on the listener:

```java
@RabbitListener(
        queues = OrderTopology.QUEUE,
        containerFactory = "fastRabbitListenerContainerFactory")
public void handleOrder(String orderId) {
    System.out.println("Processing order " + orderId);
}
```

This is an illustrative **method snippet** to place inside a Spring bean, such as a `@Component` class. When combining with the listener example above, keep only one listener consuming the same queue if you do not want them competing for messages.

The configurer copies shared settings that Spring Boot knows how to apply, and then you override specific parameters on the new factory. If you instantiate a factory manually and omit `configurer.configure(...)`, you may inadvertently lose message converters, retry settings, acknowledge mode, error handlers, or other options declared in `application.yml`.

A custom factory with a different name **does not necessarily replace** the default factory. Conversely, if you intentionally register a factory named `rabbitListenerContainerFactory`, understand the auto-configuration bean conditions and configure it completely.

### 4.3. Listener container and processing states

For a typical listener, the processing sequence is:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Listener container
    participant L as @RabbitListener
    Q->>C: Deliver message
    C->>L: Invoke handler
    alt Handler succeeds
        L-->>C: Return normally
        C-->>Q: ACK
    else Handler throws exception
        L-->>C: Throw exception
        C-->>Q: Reject/NACK or apply retry/requeue
    end
```

Key states:

- **ACK:** the broker receives confirmation for a delivery and can remove the message from the queue per AMQP semantics.
- **NACK/reject:** the consumer rejects the message; depending on `requeue` and dead-letter policy, the message may be redelivered, dead-lettered, or discarded.
- **Redelivery:** a message is delivered again after a disruption or requeue; consumers must tolerate the possibility that the same event is processed multiple times.
- **Application-side retry:** an interceptor/container can retry the handler; configure attempt counts, backoff intervals, and how exhausted messages are handled.
- **Idempotency:** business logic must avoid applying duplicate effects when handling redeliveries, especially for payments, inventory, and data updates.

A factory defines many message-consumption policies, but **cannot by itself guarantee end-to-end consistency**. Reliable asynchronous processing requires combining publisher confirms, consumer ACKs, bounded retries, DLQs, idempotency, and—when needed—a transactional outbox.

## 5. Complete Example: How Boot Auto-Configures All Three Components

Putting the pieces together, here is the minimal flow to see each role in a Spring Boot application:

1. Spring Boot reads `spring.rabbitmq.*` and configures `ConnectionFactory`.
2. Boot provides `RabbitTemplate` so publishing code can call `convertAndSend(...)`.
3. Boot provides the default `AmqpAdmin` (provided dynamic declaration is enabled).
4. Beans in `OrderTopology` describe the exchange, queue, and binding; `RabbitAdmin` declares them on the broker when needed.
5. Spring processes `@RabbitListener` and uses the listener factory to create a container that consumes messages from the queue.
6. The listener processes the body; the container performs ACKs or error handling as configured.

To test quickly on a machine with Docker, run RabbitMQ Management:

```bash
docker run -d --rm --name rabbitmq-setup-demo -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

Add the `spring-boot-starter-amqp` starter and connection configuration as in section 1, and place `OrderTopology`, `OrderCreatedPublisher`, and `OrderNotificationListener` in a package scanned by Spring Boot. Example controller to trigger the publisher:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoPublishController {
    private final OrderCreatedPublisher publisher;

    public DemoPublishController(OrderCreatedPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/demo/orders/{id}/created")
    public ResponseEntity<Void> publish(@PathVariable String id) {
        publisher.publish(id);
        return ResponseEntity.accepted().build();
    }
}
```

This exercise requires adding `spring-boot-starter-web` if you want to use a REST controller. If you only want to test messaging, you can invoke `OrderCreatedPublisher.publish(...)` from a `CommandLineRunner` or an appropriate test without adding HTTP.

Once the application starts, send a request:

```bash
curl -X POST http://localhost:8080/demo/orders/order-42/created
```

Expected behavior:

- The producer publishes the string `order-42` to the `orders.events` exchange with routing key `order.created`.
- The broker routes the message to `notifications.order-created.q` via the binding.
- The listener receives it and prints `Received order.created for order-42`.
- At `http://localhost:15672`, log in with the demo credentials configured earlier and inspect the exchange, queue, and binding.

The HTTP `202 Accepted` response **only reflects that the demo controller completed the publish call at that moment**. It does not certify that RabbitMQ confirmed persisting the message or that the consumer finished processing it. Stronger business guarantees require adding publisher confirms/returns, status tracking, and error handling.

### 5.1. Checking which beans actually exist at runtime

A simple way to inspect while learning is creating a short diagnostic bean (not necessarily kept in production):

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.ApplicationContext;

@Configuration
public class RabbitBeansProbe {
    @Bean
    CommandLineRunner inspectRabbitBeans(
            ApplicationContext context,
            RabbitTemplate rabbitTemplate,
            ObjectProvider<AmqpAdmin> admin,
            RabbitListenerEndpointRegistry registry) {
        return args -> {
            System.out.println("RabbitTemplate: "
                    + rabbitTemplate.getClass().getSimpleName());
            System.out.println("AmqpAdmin available: "
                    + (admin.getIfAvailable() != null));
            System.out.println("Default listener factory exists: "
                    + context.containsBean("rabbitListenerContainerFactory"));
            System.out.println("Registered listener containers: "
                    + registry.getListenerContainers().size());
        };
    }
}
```

If the application has multiple `AmqpAdmin` beans, `getIfAvailable()` may fail due to non-unique bean resolution; in that case inspect the list of bean names or use a qualifier. The example above is for simple configurations and helps reveal the difference between **an existing factory** and **registered containers for listeners**.

When Spring Boot Actuator is enabled, the auto-configuration conditions endpoint (if configured to allow access) and debug condition logs can help explain why a default bean was or was not created. Do not expose sensitive diagnostic endpoints publicly in production.

## 6. When Should You Intervene in Auto-Configuration?

Real-world scenarios and appropriate approaches:

| Need | Approach |
|---|---|
| One broker connection, one template, a few listeners | Keep auto-configuration and configure via `application.yml` |
| Change publisher timeout/confirms | Prefer `spring.rabbitmq.*` and handle confirm/return results |
| Need a unified JSON message format | Declare an appropriate message converter and verify both producer and listener |
| A consumer group needs custom prefetch/concurrency | Create a named listener factory using Boot's configurer and select it with `containerFactory` |
| Topology managed by infrastructure team | Control auto-declare explicitly and ensure exchanges/queues exist before use |
| Multiple brokers/connections | Define specific `ConnectionFactory`, template/factory/admin beans, wired explicitly via qualifiers |
| Need bounded retries and dead-lettering | Configure retry/error handling along with DLX/DLQ and test failure branches |

With multiple connection factories, do not assume Boot can automatically pick the right one everywhere. Producers, `RabbitAdmin`, and listener factories must all point to the intended broker/vhost; mismatched connections can cause the symptom "queue was created, yet the listener cannot find it."

### 6.1. Distinguishing configuration errors from business/runtime errors

| Symptom | What to check first |
|---|---|
| Cannot inject `RabbitTemplate` | Starter/classpath, auto-config conditions, custom beans, multiple beans |
| Listener reports queue does not exist | RabbitAdmin/dynamic, topology declarations, broker/vhost, and access permissions |
| Queue has messages but listener does not receive | Whether listener is scanned, selected factory, container running state, consumer count |
| Publish returns normally but message never reaches queue | Exchange/routing key/binding, publisher returns, mandatory |
| Message redelivered repeatedly | Handler exceptions, ACK/NACK, requeue, retry, and idempotency |
| Changing YAML does not change concurrency | Whether factory uses simple or direct type, and whether custom factory uses configurer |
| Queue declaration fails on startup | Queue name collision with different properties/arguments, declare permissions, queue type |
| Broker slow or backlog growing | Queue depth, unacked count, prefetch, throughput, connections, and resource limits |

## 7. Practice Exercises

**Exercise 1 — Verify auto-configuration.** Start the example without manually defining `RabbitTemplate`, `RabbitAdmin`, or `rabbitListenerContainerFactory`. Use the diagnostic snippet to check whether those beans exist. Observe what happens when setting `spring.rabbitmq.dynamic: false`; explain why an exchange/queue left over from a previous run can make the test misleading.

**Exercise 2 — Default factory vs. custom factory.** Create `fastRabbitListenerContainerFactory` as in the example, apply it to a listener, and change `prefetch`. Observe the unacknowledged message count when the handler is intentionally slow. Try reducing concurrency and describe the impact on throughput.

**Exercise 3 — Separate routing errors from consumer errors.** Send a message to a routing key with no matching binding, then send a message with a valid binding where the consumer intentionally throws an exception. How do both produce different signals? Which confirmation mechanisms distinguish them?

**Exercise 4 — Topology declaration permissions.** Suppose the application's RabbitMQ account only has read/write permissions and lacks configure permission on queues/exchanges. Propose a deployment workflow so `RabbitAdmin` does not throw errors while listeners still work.

**Exercise 5 — Reliability thinking.** A listener finishes updating the database but loses the connection before ACKing. Explain why changing the listener factory or enabling retries is not enough to guarantee exactly-once processing; propose using an event ID and idempotency.

## 8. Core Takeaways

Three components perform three distinct jobs:

- **`RabbitTemplate`:** *producer* side — acquires connections/channels and sends messages.
- **`RabbitAdmin`:** *topology* side — declares exchanges, queues, and bindings when enabled and permitted.
- **`RabbitListenerContainerFactory`:** *consumer setup* side — creates the containers that run `@RabbitListener` methods; the container itself is what receives and acknowledges messages.

Spring Boot auto-configures connections and foundational beans so the application can focus on business logic. Yet **auto-configuration does not replace messaging design**: routing keys must match bindings; queues must exist; consumers must have proper retry/ACK settings; producers need appropriate confirmation mechanisms; and business data needs idempotency and, when required, an outbox. Understanding these three components tells you exactly where to adjust configuration when a Spring AMQP system does not behave as expected.
