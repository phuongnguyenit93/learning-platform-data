# @EnableRabbit in Plain Spring and Auto-Configuration in Spring Boot

With Spring AMQP, a method annotated with `@RabbitListener` can become a consumer receiving messages from a RabbitMQ queue. However, **simply placing the annotation on a method is not enough in every type of application**: the framework also needs an annotation processor, a listener container factory, a connection to the broker, and an existing queue.

In **plain Spring** (without Spring Boot), developers typically enable the listener infrastructure with **`@EnableRabbit`** and explicitly declare the required beans. In **Spring Boot**, the `spring-boot-starter-amqp` dependency and auto-configuration mechanism usually provide the connection factory, `RabbitTemplate`, listener container factory, and `@RabbitListener` detection infrastructure out of the box. Understanding this difference helps avoid the "annotation is present, but consumer does not run" issue and makes it easy to decide when manual configuration is needed.

This lesson belongs to the **Declarative Listeners** chapter of the **SPRING_AMQP** module. We will practice integrating RabbitMQ using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; then connect those concepts to acknowledgment, retry, dead-lettering, transactions, and system observability to build reliable asynchronous processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `@EnableRabbit` and the components it does **not** automatically create.
2. Write a working **plain Spring** application with `@RabbitListener` using Java configuration.
3. Write an equivalent example using **Spring Boot auto-configuration** and `application.yml`.
4. Distinguish between `ConnectionFactory`, `RabbitTemplate`, `RabbitAdmin`, `RabbitListenerEndpointRegistry`, and `RabbitListenerContainerFactory`.
5. Customize concurrency, prefetch, acknowledgment, error/requeue behavior, and converters without accidentally bypassing Boot's configuration.
6. Diagnose listeners not receiving messages, incorrect ACKs, undeclared queues, or consumers operating in the wrong mode.

## 2. What Does a `@RabbitListener` Need?

Consider a simple listener:

~~~java
@RabbitListener(queues = "demo.listener.orders")
public void onOrder(String orderId) {
    System.out.println("Received order: " + orderId);
}
~~~

For this method to be invoked, the following components must work together:

~~~mermaid
flowchart TB
    A["Bean with @RabbitListener"] --> B["RabbitListenerAnnotationBeanPostProcessor<br/>reads annotation"]
    B --> R["RabbitListenerEndpointRegistry<br/>manages listener containers"]
    R --> F["RabbitListenerContainerFactory<br/>creates listener container"]
    F --> C["AMQP ConnectionFactory<br/>creates connection/channel"]
    C --> Q["RabbitMQ queue<br/>demo.listener.orders"]
    P["RabbitTemplate<br/>producer"] --> X["Direct exchange<br/>demo.listener.events"]
    X -->|"Binding: order.created"| Q
    Q -->|"Deliver message"| C
~~~

| Component | Responsibility | Key Notes |
|---|---|---|
| `@RabbitListener` | Declares a method/class to receive messages | Not a running consumer by itself; must be registered by the infrastructure |
| `@EnableRabbit` | Activates listener annotation processing in the Spring application context | Does not automatically create a connection to RabbitMQ, queues, or exchanges |
| `RabbitListenerAnnotationBeanPostProcessor` | Detects `@RabbitListener` in beans and creates endpoints | The listener class must be a **Spring-managed bean** |
| `RabbitListenerEndpointRegistry` | Manages the lifecycle of listener containers created from annotations | Can look up a container by listener `id` |
| `RabbitListenerContainerFactory` | Creates the actual container, configuring concurrency, prefetch, ack, converter, etc. | The default factory is usually named `rabbitListenerContainerFactory` |
| `ConnectionFactory` | Creates and manages AMQP connections/channels to the broker | Requires appropriate host, port, credentials, vhost, and TLS |
| `RabbitTemplate` | Sends messages, can handle request/reply | Not a consumer; does not guarantee message processing on its own |
| `RabbitAdmin` / `AmqpAdmin` | Declares Spring-managed exchanges, queues, and bindings | Must be configured if the application is to declare topology automatically |

**Important:** `@EnableRabbit` turns on *the ability to read listener annotations*, while the **listener container factory** determines how the listener runs. An application can connect to RabbitMQ successfully using `RabbitTemplate` and still have **no consumers** if the listener infrastructure is missing or there is no bean containing `@RabbitListener`.

### What Does `@EnableRabbit` Do and Not Do?

In Spring AMQP, `@EnableRabbit` imports the annotation-driven infrastructure to find `@RabbitListener` and register listener endpoints. It does **not** automatically:

- Guess where RabbitMQ is hosted or create login credentials.
- Create queues/exchanges/bindings from the names in `queues = "..."`.
- Provide a `RabbitTemplate` or a JSON converter tailored to the application's needs.
- Decide retry policies, delivery limits, DLX, or idempotency.

If you want to use `@RabbitListener(queues = "orders")` when the queue does not exist yet, you must **declare the queue** on the broker via the application, CLI/Management UI, or another provisioning system. The `queues` attribute is normally just a **name reference**, not a command to create a queue.

## 3. Setting Up RabbitMQ for the Examples

To run the examples yourself, you need a RabbitMQ broker. In a learning environment, you can use Docker:

~~~bash
docker run -d --name rabbitmq-listener-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

- AMQP: `localhost:5672`.
- RabbitMQ Management: `http://localhost:15672`.
- Lab credentials: `lab` / `lab123456`.

If the broker or port is already in use, use your existing broker or change the ports accordingly. These are demonstration credentials for local use only—**do not hardcode real passwords in source code**, do not expose Management to the Internet, and use secrets/TLS/least-privilege permissions in production environments.

We use a common topology to compare the two initialization approaches:

~~~text
RabbitTemplate
  -> Direct exchange: demo.listener.events
  -> Routing key:     order.created
  -> Queue:           demo.listener.orders
  -> @RabbitListener
~~~

**The plain Spring and Spring Boot sections represent two alternative demo applications**: do not start both listeners consuming from the same queue simultaneously if your goal is to compare the output of each application. When listening to the same queue together, they become **competing consumers**, and each message is typically delivered to only one consumer.

## 4. Plain Spring: Explicitly Enabling `@EnableRabbit` and Declaring Infrastructure

### 4.1. Dependencies

In a Maven Spring Framework application without Spring Boot, you need `spring-rabbit` and compatible Spring modules. Example **dependency section** with Spring AMQP versions controlled by your project's BOM/dependency management:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.amqp</groupId>
        <artifactId>spring-rabbit</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-context</artifactId>
    </dependency>
</dependencies>
~~~

If you do not have a BOM/dependency management, you must select **compatible versions** for the libraries above; do not copy an example without `<version>` into an empty Maven project expecting Maven to resolve versions automatically. The APIs presented follow modern Spring AMQP releases (e.g., 3.x on Java 17+) and do not require Spring Boot.

### 4.2. Complete `@Configuration` Declaration

File `PlainRabbitConfig.java`:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class PlainRabbitConfig {

    @Bean
    ConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");
        factory.setPort(5672);
        factory.setUsername("lab");
        factory.setPassword("lab123456");
        return factory;
    }

    @Bean
    RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
        return new RabbitAdmin(connectionFactory);
    }

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        return new RabbitTemplate(connectionFactory);
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(3);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean
    DirectExchange listenerExchange() {
        return new DirectExchange("demo.listener.events", true, false);
    }

    @Bean
    Queue listenerQueue() {
        return QueueBuilder.durable("demo.listener.orders").build();
    }

    @Bean
    Binding listenerBinding(Queue listenerQueue,
                            DirectExchange listenerExchange) {
        return BindingBuilder.bind(listenerQueue)
                .to(listenerExchange)
                .with("order.created");
    }

    @Bean
    PlainOrderListener plainOrderListener() {
        return new PlainOrderListener();
    }
}
~~~

**Explanation of key points:**

1. `@EnableRabbit` activates `@RabbitListener` processing in the context. This is what **plain Spring needs to enable explicitly** if no other configuration already does so.
2. `rabbitConnectionFactory()` configures how to communicate with RabbitMQ; `CachingConnectionFactory` reuses connections/channels for the application.
3. `rabbitListenerContainerFactory()` has the **exact default bean name** so listeners that do not specify `containerFactory` can find it. If you give it a different name, you must specify it on the annotation or use `RabbitListenerConfigurer`.
4. `RabbitAdmin` uses the `ConnectionFactory` to declare exchange, queue, and binding beans on the broker when auto-declare is enabled and a connection is established.
5. `RabbitTemplate` acts as the publisher; it does not create any consumers.
6. `PlainOrderListener` is registered via `@Bean`, because only post-processed **Spring beans** have their listener annotations detected.

`setDefaultRequeueRejected(false)` is an explicit choice for the lab: when a listener throws an error following the standard rejection path, the message **is not automatically requeued forever**. In a real environment, distinguish between permanent data errors and transient infrastructure errors, and configure appropriate retry/backoff/DLQ; do not copy this setting without considering your business requirements.

### 4.3. Creating the Listener Bean

File `PlainOrderListener.java`:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public class PlainOrderListener {

    @RabbitListener(
            id = "plainOrderListener",
            queues = "demo.listener.orders")
    public void receive(String orderId) {
        System.out.println("[Plain Spring] Received order: " + orderId);
    }
}
~~~

This listener does not need `@Component` because `PlainRabbitConfig` already creates the bean using `@Bean`. If you use component scanning instead, configure `@ComponentScan` and annotate with `@Component`; **do not accidentally create two listener beans consuming the same queue**.

### 4.4. Starting the Context and Publishing a Message

File `PlainRabbitMain.java`:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

public class PlainRabbitMain {
    public static void main(String[] args) throws Exception {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext(
                             PlainRabbitConfig.class)) {

            RabbitTemplate template =
                    context.getBean(RabbitTemplate.class);

            template.convertAndSend(
                    "demo.listener.events",
                    "order.created",
                    "ORD-1001");

            System.out.println("Publish called; press Enter to exit...");
            System.in.read(); // Keep the console application running so the listener can receive.
        }
    }
}
~~~

Once the context initializes successfully and connects to the broker, you will see logs similar to:

~~~text
Publish called; press Enter to exit...
[Plain Spring] Received order: ORD-1001
~~~

**Do not confuse:** `convertAndSend` returning does not mean the broker has confirmed publication or that the listener has processed it successfully. When you need to track publication separately, configure publisher confirms/returns; when you need business-level confirmation, persist business state and handle consumer acks appropriately.

### 4.5. What Happens If Each Part Is Omitted?

| Omitted or Misconfigured | Typical Symptom |
|---|---|
| Missing `@EnableRabbit` in plain Spring | Method has `@RabbitListener` but is not registered by the listener infrastructure |
| Missing `ConnectionFactory` | Listener container has no way to obtain a connection to RabbitMQ |
| Missing default `rabbitListenerContainerFactory` bean | Listeners without an explicit factory cannot find a factory to create containers |
| Missing listener bean / forgot `@ComponentScan` | No annotated Spring bean for the scanner to register |
| Missing queue on the broker and no topology declaration source | Listener may fail to connect/consume from the queue, reporting declaration/not-found errors |
| Missing or wrong binding | Consumer runs but does not receive publications for the desired routing key |
| Missing `RabbitAdmin` in a lab that only declares topology with Spring | Queue/Exchange/Binding beans may never be declared on the broker |

## 5. Spring Boot: Auto-Configuration Creates Most of the Infrastructure

In a typical **Spring Boot** application, you only need the AMQP starter and connection configuration. Spring Boot auto-configures the key components when the dependency is on the classpath and has not been replaced by application-defined beans.

### 5.1. Maven Starter

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Place this dependency in a Spring Boot project whose parent/BOM manages versions. The starter brings in Spring AMQP, the RabbitMQ client, and the essential infrastructure; **you do not need to manually add Spring Framework dependencies** as in the plain Spring section.

### 5.2. `application.yml`

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      type: simple
      simple:
        concurrency: 1
        max-concurrency: 3
        prefetch: 10
        acknowledge-mode: auto
        default-requeue-rejected: false
~~~

By default, Boot provides:

- A `ConnectionFactory` (usually `CachingConnectionFactory`), using `spring.rabbitmq.*` properties.
- A `RabbitTemplate` and the ability to auto-declare AMQP resources via `AmqpAdmin`/`RabbitAdmin` when configuration conditions match.
- A default listener container factory, normally named `rabbitListenerContainerFactory`, configured via `spring.rabbitmq.listener.*` properties.
- `@RabbitListener` detection infrastructure in a Boot application with appropriate AMQP auto-configuration.

**In a standard Boot application using `spring-boot-starter-amqp`, you do not have to add `@EnableRabbit` yourself just to make `@RabbitListener` work.** Boot provides the annotation-driven configuration for this case. Adding `@EnableRabbit` explicitly is usually a valid choice when you want to make the intent clear, but **it does not replace the starter, connection factory, or container factory**. If you exclude auto-configuration or manually override infrastructure configuration, you must verify that the beans still exist.

Auto-configuration classes and conditions evolve across Spring Boot versions. The most reliable approach is to inspect the **actual beans**, dependencies, configuration, and logs of your project's version, rather than assuming every application with "Boot" in its name has AMQP enabled.

### 5.3. Minimal Complete Boot Application

File `BootRabbitApplication.java`:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class BootRabbitApplication {
    public static void main(String[] args) {
        SpringApplication.run(BootRabbitApplication.class, args);
    }

    @Bean
    DirectExchange bootListenerExchange() {
        return new DirectExchange("demo.listener.events", true, false);
    }

    @Bean
    Queue bootListenerQueue() {
        return QueueBuilder.durable("demo.listener.orders").build();
    }

    @Bean
    Binding bootListenerBinding(Queue bootListenerQueue,
                                DirectExchange bootListenerExchange) {
        return BindingBuilder.bind(bootListenerQueue)
                .to(bootListenerExchange)
                .with("order.created");
    }

    @Bean
    CommandLineRunner demoPublisher(RabbitTemplate rabbitTemplate) {
        return args -> rabbitTemplate.convertAndSend(
                "demo.listener.events",
                "order.created",
                "ORD-BOOT-1001");
    }
}
~~~

File `BootOrderListener.java` (placed in a package scanned by `@SpringBootApplication`):

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BootOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(BootOrderListener.class);

    @RabbitListener(
            id = "bootOrderListener",
            queues = "demo.listener.orders")
    public void receive(String orderId) {
        log.info("[Spring Boot] Received order: {}", orderId);
    }
}
~~~

**There is no `@EnableRabbit` or manually declared `RabbitTemplate`, `ConnectionFactory`, or `rabbitListenerContainerFactory` beans** in this minimal Boot example: that is the exact point to observe. However, the exchange, queue, and binding are still declared **explicitly** so the broker knows where to route messages. Spring Boot does not automatically turn every queue name in an annotation into a complete topology.

On a normal startup, `CommandLineRunner` publishes a sample order, and the listener can receive and log it. **Every restart of this demo application publishes a new event.** For real business evaluation, generate distinct event IDs and use publisher confirms, idempotency, and proper transaction states.

## 6. Comparing Plain Spring and Spring Boot

| Aspect | Plain Spring | Spring Boot with AMQP Starter |
|---|---|---|
| Enabling `@RabbitListener` | Typically add `@EnableRabbit` | Usually set up by AMQP auto-configuration infrastructure |
| `ConnectionFactory` | Manually create bean and assign broker credentials | Boot creates it from `spring.rabbitmq.*` if no replacement bean exists |
| `RabbitTemplate` | Manually create bean | Boot usually creates it out of the box |
| Default listener factory | Manually create `rabbitListenerContainerFactory` or use `RabbitListenerConfigurer` | Boot usually creates it out of the box and applies listener properties |
| Concurrency/prefetch/ack config | Java setters on container factory | `application.yml` or Boot customizer/factory |
| Exchange/queue/binding | Manually declare or provision on broker | **Still must** declare/provision; Boot can auto-declare corresponding beans |
| Custom converter | Manually attach to producer and listener | Can register a `MessageConverter` bean and let Boot configurer apply it when appropriate |
| Low-level control | Explicit and flexible, but more boilerplate | Less code; requires understanding auto-configuration and override conditions |

**Choose plain Spring** when the application does not use Boot or needs direct control over the framework. **Choose Spring Boot** when the project already uses Boot and wants to reduce boilerplate and unify environment configuration. There is no technical benefit to manually rewriting every configuration bean in a Boot application unless there is a specific requirement.

## 7. When Do You Need a Custom Listener Container Factory in Boot?

Auto-configuration does not prevent deep customization. For example, an important queue might need `prefetch=5`, two consumers, and custom settings, while other listeners continue using the default configuration.

With Spring Boot 3.x, you can leverage **`SimpleRabbitListenerContainerFactoryConfigurer`** to inherit Boot's properties and then selectively override them:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SpecializedListenerConfig {

    @Bean("importantOrdersFactory")
    SimpleRabbitListenerContainerFactory importantOrdersFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        // Inherit Boot settings: converter, error handler, retry, prefetch, etc.
        configurer.configure(factory, connectionFactory);

        // Custom overrides for the important listener:
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(5);
        return factory;
    }
}
~~~

Using it on the listener:

~~~java
@RabbitListener(
        id = "importantOrders",
        queues = "demo.listener.orders",
        containerFactory = "importantOrdersFactory")
public void receiveImportant(String orderId) {
    // Process according to the business contract.
}
~~~

**This is an alternative to the previous listener**, not a recommendation to add a second listener reading the `demo.listener.orders` queue in the same demo. If both listeners run, they **compete** for messages; every order will not automatically go to both listeners.

The `configurer.configure(...)` method is important: if you instantiate `new SimpleRabbitListenerContainerFactory()` yourself and only set the connection factory, **the properties and converter configured by Boot may not be carried over**. Depending on the case, you can use a customizer to tweak an existing factory instead of creating a new factory.

### `containerFactory` and the Default Bean Name

| Listener Declaration | Selected Factory |
|---|---|
| `@RabbitListener(queues = "demo.listener.orders")` | Default factory, usually the bean named `rabbitListenerContainerFactory` |
| `@RabbitListener(queues = "...", containerFactory = "importantOrdersFactory")` | The `importantOrdersFactory` bean |
| Configured via `RabbitListenerConfigurer` | Can replace the default factory or configure the endpoint registrar |

When a listener does not behave as expected, verify **which factory is actually selected** before tweaking `spring.rabbitmq.listener.simple.*`. In particular, if you switch `spring.rabbitmq.listener.type=direct`, Boot uses a different container factory type and separate property group (`listener.direct.*`), so do not expect `listener.simple.*` settings to have the same effect.

## 8. Queue Declaration: `queues`, `queuesToDeclare`, and `bindings`

This is the difference between **referencing a queue** and **declaring topology**.

### 8.1. Only Referencing an Existing Queue

~~~java
@RabbitListener(queues = "demo.listener.orders")
public void receive(String orderId) {
    // Queue must exist on the broker or be declared through another mechanism.
}
~~~

`queues` does not automatically declare `demo.listener.orders`.

### 8.2. Letting the Listener Declare a Simple Queue

Spring AMQP supports `queuesToDeclare`:

~~~java
@RabbitListener(
        queuesToDeclare = @org.springframework.amqp.rabbit.annotation.Queue(
                value = "demo.listener.simple", durable = "true"))
public void onSimple(String text) {
    // Example illustrating a queue declared by an annotation.
}
~~~

`queuesToDeclare` supports declaring a queue; with RabbitMQ's default exchange, a queue automatically has a default binding using the queue name as the routing key. If your business logic requires a **custom direct/topic exchange**, declare the corresponding binding via a Java `@Bean` or the `bindings` attribute—do not assume creating a queue automatically binds it to every exchange.

### 8.3. Declaring Exchange + Queue + Binding via Annotations

~~~java
import org.springframework.amqp.rabbit.annotation.Exchange;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.QueueBinding;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(bindings = @QueueBinding(
        value = @Queue(value = "demo.listener.annotated", durable = "true"),
        exchange = @Exchange(
                value = "demo.listener.annotated.events",
                type = "direct",
                durable = "true"),
        key = "order.created"))
public void onAnnotated(String orderId) {
    // Endpoint accompanied by topology described by the annotation.
}
~~~

**Do not mix these three examples in the same demo unless you intend to create extra queues.** They demonstrate different declaration approaches. If a queue already exists with different arguments/durability, an incompatible redeclaration will cause RabbitMQ to return an error (such as `PRECONDITION_FAILED inequivalent arg`); never delete a production queue to "fix" the error without a migration plan.

## 9. Acknowledgment: Spring `AUTO` Differs from RabbitMQ Auto-Ack

A running listener is not enough; you need to decide **when the broker gets ACKed**.

| Spring AMQP Mode | Practical Meaning | When to Use? |
|---|---|---|
| `AcknowledgeMode.AUTO` | Container ACKs after the listener finishes successfully, handling exceptions per configuration | Common choice for business consumers |
| `AcknowledgeMode.MANUAL` | Application explicitly calls `basicAck/basicNack/basicReject` on the channel | When precise control over timing and ACK decisions is needed |
| `AcknowledgeMode.NONE` | RabbitMQ `autoAck`: broker treats the message as ACKed upon delivery, without waiting for listener outcome | Only when message loss is acceptable if a consumer fails |

**Spring `AUTO` is not RabbitMQ `autoAck=true`.** With `AUTO`, if the listener throws an exception, the container does not treat the message as successful and applies retry/requeue/reject rules. With `NONE`, the broker does not keep the delivery awaiting ACK, so messages can be lost if the consumer crashes mid-processing.

### Manual ACK Listener Example

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import com.rabbitmq.client.Channel;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(ManualOrderListener.class);

    @RabbitListener(
            queues = "demo.listener.manual",
            ackMode = "MANUAL")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        if (orderId.isBlank()) {
            // Do not requeue invalid data messages.
            channel.basicReject(tag, false);
            return;
        }

        // In production: invoke idempotent processing and commit appropriately.
        log.info("Processed orderId={}", orderId);
        channel.basicAck(tag, false);
    }
}
~~~

To run this standalone example, **you need to declare the `demo.listener.manual` queue on the broker** or change `queues` to a lab queue you already created, and **do not run another `AUTO` listener consuming the same queue if you want to test MANUAL behavior in isolation**.

**Critically important:** `deliveryTag` is only valid on **the channel that delivered that message**. ACKing on the wrong channel or ACKing twice can cause RabbitMQ to close the channel with an `unknown delivery tag` error. When using `MANUAL`, you must define complete ACK/NACK paths for success, data errors, and transient errors; the snippet above only illustrates the valid branch and the empty-data reject branch.

### How Do Retry and DLQ Interact?

If a listener throws an exception or NACKs:

- `requeue=true` can cause the message to be redelivered, with the `redelivered` flag possibly set to `true`; infinite requeuing can create a hot loop.
- `requeue=false`, on a queue with a suitable DLX/binding, can dead-letter the message to a DLQ; without an appropriate DLX route, the message may be dropped.
- When an application uses a retry interceptor/backoff, you must cap the number of attempts and classify errors before returning the final decision.

**Publisher confirms** on `RabbitTemplate` only confirm publication on the producer side; **consumer ACK** on a listener is a separate acknowledgment. Do not equate a broker ACK to the publisher with the order having been processed in the database, and do not expect `@EnableRabbit` to enable publisher confirms automatically.

## 10. Converters and Listener Parameter Types

A listener receiving a `String` can work out of the box with the default converter. When a producer sends a JSON object and the listener receives a record/DTO, you must ensure the converter and message contract match.

Example with **Spring Boot 3.x / Spring AMQP 3.x / Jackson 2**:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerJsonConfig {

    @Bean
    MessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

When Boot creates `RabbitTemplate` and the listener factory via configurers, it can apply the corresponding converter bean. **If you manually instantiate the factory or template**, you must make sure the converter is set in the right place; having a converter bean in the context is **not enough** if your custom bean ignores it.

With **plain Spring**, for example:

~~~java
Jackson2JsonMessageConverter json =
        new Jackson2JsonMessageConverter();

rabbitTemplate.setMessageConverter(json);
listenerContainerFactory.setMessageConverter(json);
~~~

The snippet above illustrates calling setters on the **actual objects configured as beans** (it is not a standalone runnable Java file). If you move to a framework version using Jackson 3, choose the JSON converter and mapper API compatible with that version, and do not mix imports between the two lines.

**Relation to listener infrastructure:** `@EnableRabbit` only enables detection of `@RabbitListener`, whereas converting bytes into a `String`, record, or DTO is the responsibility of the **message converter**. If a listener is not receiving data properly, check `content_type`, the converter, the Java type, and the JSON contract before changing concurrency.

## 11. Observing Listener Behavior

### 11.1. Checking RabbitMQ Management

Open `http://localhost:15672`, select **Queues and Streams** (or **Queues** depending on the version), and inspect the `demo.listener.orders` queue:

| Metric | Interpretation | Diagnostic Hints |
|---|---|---|
| `Consumers` | Number of consumers registered on the queue | 0 may indicate the listener is not running, wrong queue/vhost, or connection failure |
| `Ready` | Messages waiting to be delivered | Continuously rising when consumers cannot keep up |
| `Unacked` | Messages delivered but not yet ACKed | Persistently rising when the listener is slow, forgets to ACK, or prefetch is too large |
| Publish/deliver/ack rate | Rate at which messages are published, delivered, and acknowledged | Operational metrics only; do not prove business transactions succeeded |
| Connections / Channels | Open AMQP connections and channels | Helps diagnose reconnects, failed channels, and concurrency scaling |

With a very fast listener, a snapshot of `Ready=0, Unacked=0` may simply reflect that the message was received and ACKed before the UI refreshed. Use logs containing `eventId`/`orderId`, listener ID, consumer tag, and timestamp to trace the flow accurately.

### 11.2. Inspecting the Listener Registry by `id`

The annotation-driven infrastructure creates containers inside `RabbitListenerEndpointRegistry`. Inside a Spring-managed bean, you can inspect them:

~~~java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.stereotype.Component;

@Component
public class ListenerRegistryInspector {

    public ListenerRegistryInspector(RabbitListenerEndpointRegistry registry) {
        // Lookups should be performed after the context has started.
        this.registry = registry;
    }

    private final RabbitListenerEndpointRegistry registry;

    public boolean ordersListenerRunning() {
        MessageListenerContainer container =
                registry.getListenerContainer("bootOrderListener");
        return container != null && container.isRunning();
    }
}
~~~

Containers generated by `@RabbitListener` are typically managed through the registry rather than always appearing as standalone container beans. The listener `id` enables looking up the exact container; it is **not** a message ID, delivery tag, or broker-assigned consumer tag.

When you need to start/stop a listener operationally, the registry provides lifecycle management APIs; be careful with in-flight messages and shutdown/ack behavior. Do not casually use start/stop as a workaround for routing or data errors.

### 11.3. Metrics and Alerting

In production, you can combine Spring Boot Actuator/Micrometer (when enabled and properly configured), application logs, and RabbitMQ Management. Useful metrics include:

- Actual consumer count, queue depth, unacked count, deliver/ack rates.
- Listener processing time, exception rate, retries, dead-lettered message count.
- Connection/channel churn, authentication failures, startup/recovery errors.
- Latency from event creation to business processing, tracked using `eventId` or correlation/trace IDs.

`@EnableRabbit` does not automatically build dashboards or ensure all metrics are enabled; verify your project versions, dependencies, configuration, and actual observability stack.

## 12. Common Issues and Troubleshooting

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `@RabbitListener` present, but no consumers in plain Spring | Missing `@EnableRabbit`, listener bean not registered | Add `@EnableRabbit`; use `@Bean` or proper `@ComponentScan` |
| Spring Boot has starter, but no listener created | Auto-configuration excluded/overridden; class outside component scan package | Check dependencies, factory/registry beans, and `@SpringBootApplication` package |
| Error: missing `rabbitListenerContainerFactory` | Default factory does not exist or has a different name | Create bean with default name, or specify `containerFactory` |
| Connection refused or authentication failure | Broker not running, wrong host/port/user/vhost/TLS | Check broker and `spring.rabbitmq.*` configuration |
| Listener repeatedly reports queue not found | Queue does not exist, or exists under a different vhost | Declare valid queue/binding or fix the queue name/vhost |
| `PRECONDITION_FAILED inequivalent arg` | Queue/exchange already exists with different arguments, durability, or type | Align configuration, plan a migration; do not arbitrarily delete data |
| Consumer count is visible, but events are not received | Wrong exchange/routing key/binding, or another consumer is taking them | Inspect bindings, Ready/Unacked, and competing consumers |
| Listener partially processes, then message is redelivered | Failure occurred before consumer ACK, or channel/connection dropped | Design idempotency, business transactions, and sensible retries |
| Messages continuously redelivered | Tight requeue loop or persistent exceptions | Bounded retries, backoff, DLQ; fix root cause |
| System reports `unknown delivery tag` | Manual ACK on wrong channel/tag, or double ACK | Check `MANUAL` vs `AUTO`; never use a tag from another channel |
| JSON DTO fails to parse | Factory uses default converter, content type/type mismatch | Configure JSON converter on the right factory; verify schema |
| Changing Boot properties has no effect on listener | Listener uses a custom factory without configurer, or uses `direct` instead of `simple` | Identify the actual factory and corresponding property group |
| Increasing concurrency does not improve throughput | Slow broker/DB, inappropriate prefetch, locks, or backpressure | Measure latency, DB pool, queue rates, and actual consumer count |

**Suggested troubleshooting order:** verify broker connectivity → check exchange/queue/binding → confirm listener bean is Spring-managed → confirm annotation-driven infrastructure and container factory → inspect Consumers/Ready/Unacked → check ack/retry and converter errors. This prevents tuning concurrency when the real issue is simply a misspelled queue name.

## 13. Hands-On Exercises

### Exercise A — Toggle `@EnableRabbit` in Plain Spring

Run `PlainRabbitMain` and capture the listener logs. In a separate lab copy, remove `@EnableRabbit` from `PlainRabbitConfig` and observe whether the listener infrastructure registers a consumer. Then restore the annotation and explain its role. **Do not test on a production application**.

### Exercise B — Spring Boot Without Writing `@EnableRabbit`

Run `BootRabbitApplication` with the starter and `application.yml` as shown in the lesson. Observe `Consumers` on `demo.listener.orders` and the `BootOrderListener` logs. Add `@EnableRabbit` to the Boot app to verify why that annotation does not replace the factory, connection, or topology.

### Exercise C — Custom Factory and Inheriting Boot Configuration

Create `importantOrdersFactory` using `SimpleRabbitListenerContainerFactoryConfigurer`, and assign it to the existing listener instead of running an extra listener on the same queue. Adjust `prefetch` and concurrency; check the actual consumer count in Management. Compare this with global property configuration.

### Exercise D — AUTO, MANUAL, and Business Errors

Create a separate lab queue for `ManualOrderListener`. Send valid, empty, and transient-error messages. Predict when `Ready`, `Unacked`, and the DLQ will change. Design your own retry/backoff policy and requeue limit; do not use infinite NACK requeuing.

### Exercise E — Wrong Routing Key

Publish an event to `demo.listener.events` using the routing key `order.unknown`. Inspect the exchange bindings and queue outcome. If the producer needs to know that a message was not routed to any queue, you must add **publisher returns/mandatory** and publisher confirms; listener configuration alone does not solve this issue.

## 14. Self-Check Questions

**Question 1.** In plain Spring, does `@EnableRabbit` automatically create a connection to RabbitMQ and a queue named `orders`?

**Answer:** No. It activates the `@RabbitListener` processing infrastructure; the `ConnectionFactory`, container factory, broker, and topology must be provided separately.

**Question 2.** Spring Boot has `spring-boot-starter-amqp`, `@RabbitListener`, and `application.yml`. Is it strictly necessary to manually create a `SimpleRabbitListenerContainerFactory`?

**Answer:** No, under normal auto-configuration. Boot typically creates the default factory and applies `spring.rabbitmq.listener.*` settings.

**Question 3.** In plain Spring, if a listener does not specify `containerFactory`, what factory bean name does it look for by default?

**Answer:** `rabbitListenerContainerFactory`, unless the application has configured a different default factory resolution mechanism.

**Question 4.** Why does a listener with `queues = "orders"` still fail with queue not found?

**Answer:** `queues` references the queue to consume from; it does not automatically declare the queue. The queue must be created on the right broker/vhost with appropriate bindings to receive publications.

**Question 5.** Is Spring `AcknowledgeMode.AUTO` equivalent to `autoAck=true` in the RabbitMQ client?

**Answer:** No. Spring `AUTO` normally ACKs after the listener succeeds; `NONE` is what corresponds to the broker not waiting for consumer ACKs.

**Question 6.** Why shouldn't you create a custom Boot factory using only `new SimpleRabbitListenerContainerFactory()` and `setConnectionFactory(...)`?

**Answer:** You risk losing converters, prefetch, error/retry settings, and other Boot customizations. To inherit Boot's configuration, use `SimpleRabbitListenerContainerFactoryConfigurer` and then override the properties you need.

**Question 7.** Two listeners both consume from `demo.listener.orders`. Is every event guaranteed to be received by both?

**Answer:** No. The two listeners are **competing consumers** on the same queue. If each processing group needs a copy of the event, create separate queues with appropriate bindings.

## 15. Key Takeaways

- **Plain Spring:** use `@EnableRabbit` to activate `@RabbitListener`, while manually configuring `ConnectionFactory`, `RabbitListenerContainerFactory`, `RabbitTemplate`, `RabbitAdmin`, and topology as needed.
- **Spring Boot:** `spring-boot-starter-amqp` normally provides the annotation-driven infrastructure, connection factory, template, and listener factory via auto-configuration; manual `@EnableRabbit` is usually unnecessary in standard configurations.
- **Intentional customization:** verify which factory a listener uses; in Boot, consider `SimpleRabbitListenerContainerFactoryConfigurer` to inherit properties instead of creating an under-configured factory.
- **A running listener does not guarantee reliable delivery:** you still need proper exchange/queue/binding setup, consumer ACKs, publisher confirms/returns, bounded retries, dead-lettering, idempotency, transactions/outbox, and system observability.
