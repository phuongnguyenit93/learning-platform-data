# containerFactory, concurrency, ackMode, and messageConverter

## Lesson Objectives

In **Spring AMQP**, the **@RabbitListener** annotation lets an application receive messages from a RabbitMQ queue without interacting directly with low-level consumer APIs. However, an annotated method is only the surface: Spring needs a **listener container** to manage connections/channels, execution threads, data conversion, ACK/NACK, errors, and recovery.

Four key attributes in this lesson of the **Declarative Listeners** chapter:

- **containerFactory**: selects the factory bean that builds the listener container.
- **concurrency**: controls parallel message reception and processing.
- **ackMode**: determines who is responsible for acknowledging messages to the broker.
- **messageConverter**: defines how AMQP Messages (`byte[]`) are converted into Java DTOs/payloads.

In the **SPRING_AMQP** module, these settings work alongside **RabbitTemplate**, **exchanges**, **queues**, **bindings**, publisher confirms, retries, dead-lettering, transactions, and monitoring to create reliable asynchronous systems.

After this lesson, you will be able to:

1. Explain the chain **broker → listener container → converter → method → ACK/NACK**.
2. Configure **SimpleRabbitListenerContainerFactory** and **DirectRabbitListenerContainerFactory**, and understand how they differ.
3. Use **concurrency="2-6"** properly with Simple containers and **concurrency="3"** with Direct containers.
4. Distinguish **AcknowledgeMode.AUTO, MANUAL, and NONE**; know when messages can be lost or redelivered.
5. Configure JSON converters on the factory or override per annotation, and understand type inference.
6. Tune prefetch, handle conversion failures, design retry/DLQ, enforce idempotency, and observe consumers.

## 1. What Components Does a Listener Have?

A simple method:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SimpleOrderListener {
    @RabbitListener(queues = "orders.created")
    public void handle(String payload) {
        System.out.println(payload);
    }
}
~~~

In reality, Spring needs:

1. **@EnableRabbit** or the annotation-driven infrastructure configured by Spring Boot.
2. **RabbitListenerContainerFactory** to create the endpoint's container.
3. **ConnectionFactory** (typically `CachingConnectionFactory`) to supply AMQP connections/channels.
4. The container registers a consumer and receives deliveries from the queue.
5. **MessageConverter** decodes body/metadata into an object for the method.
6. The container applies **ackMode**, error handlers, and retry/recovery.

~~~mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] --> X{"Exchange<br/>orders.events"}
    X -->|"routing key + binding"| Q[("orders.created.work")]
    Q --> C["Listener container<br/>concurrency / prefetch"]
    C --> V["MessageConverter<br/>byte[] → DTO"]
    V --> M["@RabbitListener"]
    M --> D{"Outcome"}
    D -->|"Success"| A["ACK per ackMode"]
    D -->|"Error"| E["Retry / reject / DLQ"]
~~~

**RabbitMQ knows nothing about Java classes or `@RabbitListener` methods.** The broker simply delivers messages over AMQP 0.9.1; Spring's adapter and container map deliveries into Java invocations.

| Component | Role | Easily Confused With |
| --- | --- | --- |
| **ConnectionFactory** | Creates/reuses AMQP connections | Container factory |
| **RabbitListenerContainerFactory** | Configures and creates consumer containers | ConnectionFactory |
| **Listener container** | Receives messages, manages consumers/threads/ACKs | Business method |
| **MessageConverter** | Converts body/metadata into objects | Exchanges and routing keys |
| **RabbitTemplate** | Sends or actively polls messages | Continuously running listener |

## 2. `containerFactory`: Simple or Direct?

The **containerFactory** attribute on `@RabbitListener` is a **Spring bean name**. When omitted, the infrastructure looks for a default factory named **rabbitListenerContainerFactory**; Spring Boot auto-configures a default bean if the application has not declared one.

~~~java
@RabbitListener(
        queues = "orders.created.work",
        containerFactory = "ordersListenerFactory")
public void process(String payload) {
    // ...
}
~~~

### 2.1. `SimpleRabbitListenerContainerFactory`

This factory creates a **SimpleMessageListenerContainer (SMLC)**. SMLC uses container-managed consumer threads and hands deliveries off from the RabbitMQ client to processing threads. It supports either a fixed consumer count or a min/max range that scales with activity.

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
~~~

**Note:** the factory is named **ordersListenerFactory**; endpoints that want to use it must specify this name on the annotation unless you register it as the default factory appropriately.

### 2.2. `DirectRabbitListenerContainerFactory`

This factory creates a **DirectMessageListenerContainer (DMLC)**. DMLC invokes the listener directly on the RabbitMQ Java Client's delivery dispatch thread, bringing differences in threading and container features.

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean
DirectRabbitListenerContainerFactory directOrdersFactory(
        ConnectionFactory cf) {
    DirectRabbitListenerContainerFactory factory =
            new DirectRabbitListenerContainerFactory();
    factory.setConnectionFactory(cf);
    factory.setConsumersPerQueue(3);
    factory.setPrefetchCount(20);
    factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
    return factory;
}
~~~

The snippet above is a bean method inside a **@Configuration** class, not a standalone program. Direct is not inherently faster than Simple: handlers blocked for long periods by databases or external APIs can impact delivery threads; proper sizing and load testing are essential.

### 2.3. Container Selection Table

| Criterion | Simple (SMLC) | Direct (DMLC) |
| --- | --- | --- |
| Factory | **SimpleRabbitListenerContainerFactory** | **DirectRabbitListenerContainerFactory** |
| Threading | Via container handoff mechanism | Listener runs on the RabbitMQ client delivery thread |
| Concurrency | **concurrentConsumers**, **maxConcurrentConsumers** | **consumersPerQueue** |
| `@RabbitListener.concurrency` | **"3"** or **"3-6"** | Only a single integer like **"3"** |
| Listening to multiple queues | SMLC consumers can service configured queues | Consumers are calculated **per queue** |
| Autoscaling within min/max range | Supported when conditions are met | Does not support min-max range strings |
| Starting point | Suitable for most business workers | Use when threading/lifecycle requirements are well understood |

**StreamListenerContainer** for native RabbitMQ Streams is a different class; do not blindly apply AMQP 0.9.1 ACK, prefetch, and concurrency semantics to stream containers.

## 3. `concurrency`: Adding Workers Does Not Duplicate Messages

When multiple consumers listen to **one queue**, RabbitMQ distributes deliveries so consumers **compete for work**. It does not deliver a copy to every consumer. When multiple services need every event, create a **separate queue per consumer group** and bind each to the appropriate exchange.

~~~mermaid
flowchart LR
    P["Publisher"] --> X{"orders.events"}
    X --> Q[("orders.created.work")]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
    C1 --> DB[("Order projection DB")]
    C2 --> DB
    C3 --> DB
~~~

### 3.1. Simple Container: Single Number or Range

~~~java
@RabbitListener(
        id = "orders-created-consumer",
        queues = "orders.created.work",
        containerFactory = "ordersListenerFactory",
        concurrency = "3-6")
public void onOrder(String raw) {
    // ...
}
~~~

With **SMLC**, **"3-6"** means:

- **concurrentConsumers=3**: baseline number of consumers.
- **maxConcurrentConsumers=6**: upper bound the container can scale up to.
- The container scales consumers up/down based on load and intervals—**it does not keep 6 consumers running at all times**.
- The **concurrency value on the annotation** overrides the factory's concurrency settings **for this endpoint**.

If set to **"4"**, SMLC runs a fixed level of 4 consumers using single-number syntax. For dynamic scaling, pick an appropriate range and verify your container version's scaling conditions.

### 3.2. Direct Container: An Integer Per Queue

~~~java
@RabbitListener(
        queues = "orders.created.work",
        containerFactory = "directOrdersFactory",
        concurrency = "3")
public void directHandle(String raw) {
    // ...
}
~~~

In DMLC, **"3"** sets **consumersPerQueue=3**. Never use **"3-6"**, because Direct containers do not parse min/max range strings. If a Direct endpoint listens to **2 queues** with **consumersPerQueue=3**, there will be **6 logical consumers** and corresponding channels, assuming all register successfully.

### 3.3. What Does Concurrency Affect?

| Component | When Concurrency Increases |
| --- | --- |
| Broker | More consumers/channels and dispatch work |
| Spring | More processing threads / consumer contexts |
| Database | Potential increase in connection/lock contention |
| External APIs | May hit rate limits sooner |
| Prefetch | Total unacked messages held on the client can grow |
| Ordering | Handlers may finish out of delivery order |
| Idempotency | Must be safe when concurrent consumers touch the same business key |

If the DB pool has only 5 connections, bumping from 5 to 30 consumers can cause threads to stall waiting on the DB, increasing timeouts and unacked counts. **Never pick concurrency solely from messages/second**; measure processing latency, downstream capacity, and target latency.

Spring AMQP supports placeholders/SpEL for `concurrency`, but editing a config file does not immediately update a running container. Manage runtime changes through controlled container/registry updates if needed.

## 4. `ackMode`: AUTO, MANUAL, and NONE

**AcknowledgeMode** governs when RabbitMQ learns a delivery has been processed.

| Mode | Who Acknowledges? | When to Use | Primary Risk |
| --- | --- | --- | --- |
| **AUTO** | Spring container ACKs after the handler succeeds | Common default for synchronous handlers | Exceptions can cause requeue; needs retry/DLQ policy |
| **MANUAL** | Application calls **basicAck/basicNack/basicReject** on the `Channel` | Need explicit lifecycle control or certain async flows | Forgetting ACK leaves messages unacked, hitting prefetch limits |
| **NONE** | RabbitMQ treats delivery as ACKed immediately upon dispatch (**broker auto-ack**) | Best-effort where message loss is acceptable | Consumer crash after delivery loses data |

**Spring's AUTO is not RabbitMQ's auto-ack.** In **AUTO**, the container sends `basicAck` after your code returns normally; **NONE** corresponds to broker auto-ack/no-ack.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Listener Container
    participant L as @RabbitListener
    B->>C: deliver message
    C->>L: convert + invoke method
    alt Processing succeeds
        L-->>C: return normally
        C-->>B: basicAck (AUTO)
    else Handler fails
        L--xC: exception
        C-->>B: reject/nack per policy
    end
~~~

### 4.1. AUTO: Simple, Yet Not Exactly-Once

~~~java
@RabbitListener(
        queues = "orders.created.work",
        containerFactory = "ordersListenerFactory",
        ackMode = "AUTO")
public void handle(OrderCreated event) {
    projectionService.applyIdempotently(event);
    // Success and return: container ACKs.
    // RuntimeException: container handles reject/requeue.
}
~~~

**projectionService** is an application-defined business service. If code sends an email or commits to the DB and then the connection drops before ACK, the broker can redeliver the message. The consumer must enforce **idempotency** by `eventId`.

When a handler throws an exception, some default setups have **defaultRequeueRejected=true**. If an error repeats deterministically (poison message), immediate requeuing creates a hot loop. **`factory.setDefaultRequeueRejected(false)`** stops failed messages from being requeued; if the queue has a suitable DLX, the broker dead-letters them.

Do not set **false** thoughtlessly to discard every transient error. For recoverable database/API outages, use **bounded retries with backoff** before routing to a DLQ/error channel.

### 4.2. MANUAL: Application Decides ACK/NACK

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderListener {
    private final OrderProjectionService projectionService;

    public ManualOrderListener(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @RabbitListener(
            queues = "orders.created.manual",
            containerFactory = "ordersListenerFactory",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            projectionService.applyRawIdempotently(message);
        } catch (RuntimeException failure) {
            // Failed message goes to DLQ if the queue has a DLX configured.
            channel.basicNack(tag, false, false);
            return;
        }
        channel.basicAck(tag, false);
    }
}
~~~

This is an illustration; **orders.created.manual** must be declared separately with a DLX if failures should go to a DLQ. **OrderProjectionService** is a business dependency not implemented in this snippet.

- **basicAck(tag, false)** ACKs a single delivery. **multiple=false** avoids accidentally ACKing other deliveries.
- **basicNack(tag, false, false)** NACKs that delivery without requeuing; it moves to a DLX if topology supports it, otherwise it is dropped.
- **basicReject(tag, false)** rejects a single message.
- **deliveryTag** is scoped to **the receiving channel**—it has no meaning as an `eventId` or on a different channel after reconnect.
- If `basicAck` fails after a DB commit, the message can still redeliver: **MANUAL does not create exactly-once semantics**.
- Never ACK/NACK the same delivery twice. Double ACKs trigger protocol errors and close the channel.

The snippet above routes every `RuntimeException` to the failure branch; in production, separate transient from permanent errors and use bounded retries before dead-lettering. **Never use infinite `requeue=true`** for permanently malformed data.

### 4.3. NONE: Broker Auto-Ack

~~~java
@RabbitListener(
        queues = "telemetry.best-effort",
        ackMode = "NONE")
public void onTelemetry(String data) {
    // Accept message loss if the consumer fails after receiving.
}
~~~

With `NONE`, the broker considers the message complete the moment it is delivered, before the handler has even finished. Never choose `NONE` for orders, payments, invoices, inventory updates, or tasks that must complete reliably.

### 4.4. ACK with Async Processing and Transactions

For `@RabbitListener` returning `CompletableFuture`/`Mono` or Kotlin `suspend`, ACKs must follow the asynchronous outcome rather than when the method returns the future. Modern Spring AMQP versions support switching automatically to **MANUAL** for certain async return types, but verify the corresponding API and exception-completion behavior to avoid conflicting manual ACKs.

**channelTransacted=true** is an AMQP channel transaction mechanism; it is not an atomic distributed transaction spanning your database and HTTP services. When DB state and broker events must stay consistent, consider the **transactional outbox**; when consumption can redeliver, rely on idempotency.

## 5. `messageConverter`: Turning `byte[]` into a DTO

An AMQP `Message` carries a **byte[] body** and **MessageProperties**. For a method to receive **OrderCreated event**, Spring must convert the payload into the expected format.

~~~text
RabbitMQ delivery
    ↓
org.springframework.amqp.core.Message (byte[] + MessageProperties)
    ↓ [1] AMQP MessageConverter
Spring Messaging Message<?> / payload
    ↓ [2] Method argument converter, if needed
@RabbitListener(OrderCreated event)
~~~

Spring AMQP uses a **two-step conversion** for annotated listeners:

1. **AMQP MessageConverter** turns the AMQP message into a Java payload / Spring Messaging message. This is the converter typically configured on the listener factory or annotation.
2. **Method argument conversion** bridges any remaining gap to match the method parameter type using Spring Messaging infrastructure.

Configuring an AMQP `MessageConverter` does not automatically replace the second-step converter.

### 5.1. Common Converters

| Converter | Scope | Key Notes |
| --- | --- | --- |
| **SimpleMessageConverter** | `String`, `byte[]`, Java `Serializable` per policy | Does not parse JSON into DTOs automatically |
| **Jackson2JsonMessageConverter** | JSON DTOs in Spring AMQP 3.x / Jackson 2 | Must align type mapping and content type |
| **JacksonJsonMessageConverter** | JSON DTOs in Spring AMQP 4.x / Jackson 3 | API differs from Jackson 2; do not mix dependencies |
| **ContentTypeDelegatingMessageConverter** | Picks converter based on `contentType` | Requires clear MIME mappings and fallback |
| **Custom converter** | Protobuf/Avro/binary | Must manage format, schemas, and errors |

If a producer sends a JSON body with **contentType=application/json** while the listener uses `SimpleMessageConverter`, the result may arrive as **byte[]** instead of a DTO.

### 5.2. Converter on the Factory

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();
factory.setConnectionFactory(connectionFactory);
factory.setMessageConverter(new Jackson2JsonMessageConverter());
~~~

This is configuration code inside a `@Configuration` method; the converter applies by default to endpoints using this factory.

### 5.3. Converter Per Annotation

Since Spring AMQP 2.3, **@RabbitListener** has a **messageConverter** attribute to specify a **bean name** overriding the factory's converter for that endpoint.

~~~java
@RabbitListener(
        queues = "orders.created.work",
        containerFactory = "ordersListenerFactory",
        messageConverter = "ordersJsonConverter")
public void handle(OrderCreated event) {
    // ...
}
~~~

When different endpoints need different formats, this avoids creating a separate factory solely to swap the converter. **`messageConverter` here is a bean name**, not a MIME type string.

### 5.4. Type Headers and Inferred Types

A Spring JSON producer converter may attach **__TypeId__** to describe the Java type/alias. On a method-level listener with a single concrete payload parameter, Spring AMQP usually infers the target type **from the method parameter itself**, even prioritizing it over the type header. With interfaces, abstract classes, complex generics, or class-level `@RabbitListener`, type selection can behave differently.

Choose **stable aliases**, **schemaVersion**, and **explicit trusted packages**, validate DTOs, and never open entire packages with wildcards just to silence mapping errors. **JSON errors can happen before the method is invoked**, so a `try/catch` inside the method cannot catch conversion exceptions.

## 6. Java Example: Combining All Four Attributes

This example targets **Java 17 + Spring Boot 3.x + Spring AMQP 3.x/Jackson 2**. For Spring AMQP 4.x, swap in the compatible Jackson 3 JSON converter API. Assume the project includes **spring-boot-starter-amqp**, Jackson, RabbitMQ AMQP 0.9.1, and permission to declare resources.

### 6.1. Event DTO

~~~java
package com.example.contracts;

public record OrderCreated(
        String eventId,
        String orderId,
        long totalAmount) {
}
~~~

Example JSON:

~~~json
{
  "eventId": "evt-101",
  "orderId": "ORD-1001",
  "totalAmount": 150000
}
~~~

**eventId** must stay stable across retries of the same event so consumers can deduplicate safely.

### 6.2. Topology: Exchange, Work Queue, and DLQ

~~~java
package com.example.amqp;

import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable("orders.created.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.created.failed")
                .build();
    }

    @Bean
    Queue ordersDlq() {
        return QueueBuilder.durable("orders.created.dlq").build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("ordersWorkQueue") Queue queue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersExchange).with("order.created");
    }

    @Bean
    Binding deadLetterBinding(
            @Qualifier("ordersDlq") Queue queue,
            DirectExchange ordersDlx) {
        return BindingBuilder.bind(queue)
                .to(ordersDlx).with("orders.created.failed");
    }
}
~~~

A message in the work queue rejected with **requeue=false** is routed by the broker to **orders.created.dlq**. In production, consider using a **RabbitMQ policy** for DLX instead of hardcoding every argument so operations can update routing cleanly.

### 6.3. Converter and Factory

~~~java
package com.example.amqp;

import com.example.contracts.OrderCreated;
import java.util.Map;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class OrdersListenerConfig {
    @Bean
    DefaultClassMapper ordersClassMapper() {
        DefaultClassMapper mapper = new DefaultClassMapper();
        mapper.setIdClassMapping(
                Map.of("order.created.v1", OrderCreated.class));
        mapper.setTrustedPackages("com.example.contracts");
        return mapper; // Spring performs lifecycle initialization.
    }

    @Bean
    Jackson2JsonMessageConverter ordersJsonConverter(
            DefaultClassMapper ordersClassMapper) {
        Jackson2JsonMessageConverter converter =
                new Jackson2JsonMessageConverter();
        converter.setClassMapper(ordersClassMapper);
        return converter;
    }

    @Bean
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory cf,
            Jackson2JsonMessageConverter ordersJsonConverter) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setMessageConverter(ordersJsonConverter);
        return factory;
    }
}
~~~

`ClassMapper` uses **order.created.v1** instead of coupling messages to Java package names. **Trusted packages** must constrain deserialization to the contract DTOs expected by the application.

### 6.4. Producer Using the Same Contract

~~~java
package com.example.amqp;

import com.example.contracts.OrderCreated;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;

    public OrdersPublisher(ConnectionFactory cf,
                           Jackson2JsonMessageConverter converter) {
        template = new RabbitTemplate(cf);
        template.setMessageConverter(converter);
    }

    public void publish(OrderCreated event) {
        template.convertAndSend(
                "orders.events",
                "order.created",
                event,
                message -> {
                    message.getMessageProperties().setMessageId(event.eventId());
                    message.getMessageProperties().setHeader("schemaVersion", 1);
                    return message;
                });
    }
}
~~~

This example creates `RabbitTemplate` inline to highlight the converter; production apps normally configure a centralized `RabbitTemplate` bean. **Publisher confirms/returns** must be configured separately to track publish outcomes, and a **transactional outbox** helps bridge the gap between database commits and publishing.

### 6.5. Listener Using All Four Attributes

~~~java
package com.example.amqp;

import com.example.contracts.OrderCreated;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderProjectionService service;

    public OrderCreatedListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "orders-created-consumer",
            queues = "orders.created.work",
            containerFactory = "ordersListenerFactory",
            concurrency = "3-6",
            ackMode = "AUTO",
            messageConverter = "ordersJsonConverter")
    public void handle(OrderCreated event) {
        service.applyIdempotently(event);
    }
}
~~~

**OrderProjectionService** is an application-supplied business dependency. The **applyIdempotently** method must validate the event, commit business changes, and deduplicate by `eventId` before returning.

| Attribute | Value | Effect |
| --- | --- | --- |
| **queues** | `orders.created.work` | Queue already declared |
| **containerFactory** | `ordersListenerFactory` | Selects the Simple factory |
| **concurrency** | `"3-6"` | Overrides factory's 2–6 range to 3–6 |
| **ackMode** | `"AUTO"` | Overrides factory's `acknowledgeMode` if different |
| **messageConverter** | `ordersJsonConverter` | Picks the converter bean for this listener |
| **id** | `orders-created-consumer` | Used to monitor and manage the endpoint |

In this example, **ackMode** and **messageConverter** intentionally repeat the factory values to demonstrate annotation attributes; an application does not have to repeat them in both places.

## 7. Spring Boot `application.yml`: Global Configuration

When using Spring Boot's auto-configured factory, a clean configuration for a Simple listener looks like:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 3s
~~~

**guest/guest** is only for local RabbitMQ in a learning setup; production requires dedicated users, secrets, and TLS per security requirements.

- **listener.type=simple** picks the container type Boot auto-configures.
- **simple.concurrency/max-concurrency** sets baseline/maximum consumers.
- **prefetch** caps how many unacked deliveries can queue up on a consumer.
- **acknowledge-mode=auto** lets the container ACK upon successful handling.
- **default-requeue-rejected=false** prevents endless default requeuing of unrecoverable errors.
- **retry** here is listener retry, **distinct** from `RabbitTemplate` retry on the publisher side.

**Warning:** when you manually define a `SimpleRabbitListenerContainerFactory` bean like in Section 6, Spring Boot properties may **not be automatically applied to that bean**. Either configure all properties manually or use Spring Boot's **SimpleRabbitListenerContainerFactoryConfigurer**:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;

@Bean
SimpleRabbitListenerContainerFactory ordersListenerFactory(
        SimpleRabbitListenerContainerFactoryConfigurer configurer,
        ConnectionFactory connectionFactory,
        Jackson2JsonMessageConverter ordersJsonConverter) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    configurer.configure(factory, connectionFactory);
    factory.setMessageConverter(ordersJsonConverter);
    return factory;
}
~~~

This is an **alternative** to the factory bean in Section 6—do not declare both with the same bean name. This example uses Spring Boot 3.x APIs; check the API docs for other Boot generations.

For a Boot auto-configured Direct container:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 3
        prefetch: 20
        acknowledge-mode: auto
~~~

On a Direct container, **`@RabbitListener(concurrency="3")`** is the right syntax; do not pass a `"3-6"` min-max range as with Simple.

## 8. Precedence Order and Override Scope

~~~text
Boot application.yml (if using auto-configuration)
                   |
                   v
RabbitListenerContainerFactory bean
    |-- ConnectionFactory
    |-- concurrency / prefetch
    |-- acknowledgeMode
    +-- MessageConverter
                   |
                   v
@RabbitListener endpoint
    |-- containerFactory selects a specific factory
    |-- concurrency overrides for this endpoint
    |-- ackMode overrides for this endpoint
    +-- messageConverter overrides for this endpoint
                   |
                   v
Registered listener container
~~~

| Same Setting in Two Places | Effective Value Typically Used |
| --- | --- |
| Factory SMLC 2–6, annotation **concurrency="3-6"** | 3–6 range for the endpoint |
| Factory AUTO, annotation **ackMode="MANUAL"** | Manual ACK for the endpoint |
| Factory Simple converter, annotation **messageConverter="ordersJsonConverter"** | Endpoint's JSON converter |
| Factory prefetch=20, annotation has no prefetch | Prefetch=20 |
| No `containerFactory` specified | Default registered factory, usually `rabbitListenerContainerFactory` |

**Not every container property can be overridden on the annotation.** When listener groups require distinct prefetch counts or error handlers, configure separate factories or an appropriate container customizer.

## 9. Conversion Errors, Retry, Dead-Lettering, and Idempotency

A message can fail **before the listener method is ever called**, for example due to malformed JSON or a type header pointing to an untrusted class.

~~~mermaid
flowchart TD
    Q[("orders.created.work")] --> C["MessageConverter"]
    C --> V{"Deserialization valid?"}
    V -->|"No"| E["Conversion failure<br/>before @RabbitListener"]
    V -->|"Yes"| H["@RabbitListener handler"]
    H --> R{"Business logic succeeds?"}
    R -->|"Yes"| A["ACK (AUTO)"]
    R -->|"No"| X["Bounded retry / reject"]
    E --> X
    X --> DLQ[("DLQ / error queue")]
~~~

**`try/catch` inside `@RabbitListener` cannot catch converter errors that occur before the method runs.** Handle them at the **listener container / error handler** layer, optionally combining retry interceptors, recoverers, and dead-letter topology.

### 9.1. Distinguishing Transient Errors from Permanent Errors

| Error | Classification | Handling |
| --- | --- | --- |
| Malformed JSON syntax | Permanent | Reject/DLQ, fix producer/schema |
| Untrusted type header | Permanent | Reject, raise security/contract alert |
| Unsupported `schemaVersion` | Permanent for current code | Quarantine and handle during upgrade |
| Temporary database outage | Transient | Bounded retry with backoff, then error channel |
| External API timeout | Usually transient, though outcome may be uncertain | Retry with idempotency key; reconcile if needed |
| Broker connection drop | Infrastructure | Container recovery, handle possible redelivery |
| Duplicate publish from producer | Not a converter error | Idempotent consumer by `eventId` |

**defaultRequeueRejected=true** can trigger hot loops on poison messages. **defaultRequeueRejected=false** stops default requeuing, yet does not create delayed retries automatically. Design retry policies by error category.

### 9.2. Consumer ACK Does Not Guarantee Exactly-Once

~~~text
T0  Consumer receives OrderCreated(eventId=e-101)
T1  DB transaction commits successfully
T2  Connection drops before ACK reaches RabbitMQ
T3  RabbitMQ redelivers e-101
T4  Consumer must recognize e-101 was already processed
~~~

Use a `processed_events(consumer_name, event_id)` table with a unique constraint, inserted inside the same DB transaction as the business update. If an external API (such as email or payment) does not join the DB transaction, consider a notification outbox, idempotency keys, or reconciliation mechanisms.

**Publisher confirms** verify sending; **consumer ACKs** verify delivery settlement; **idempotency** protects business state. None of the three substitutes for another.

## 10. Prefetch, Concurrency, and Throughput

Combining **prefetch** and consumer count controls how many **unacked** messages reside on the application side.

| Configuration | Active Consumers | Prefetch / Consumer | Potential Unacked (Illustrative) |
| --- | ---: | ---: | ---: |
| Fixed SMLC 2 | 2 | 10 | ~20 |
| Range SMLC 2–6, currently at 4 | 4 | 20 | ~80 |
| DMLC on 2 queues, 3 consumers/queue | 6 | 20 | ~120 |

These are rough estimates from consumer count and QoS in simple setups, not guaranteed broker numbers at every instant. Batching, transactions, and global QoS options affect actual behavior.

**Lower prefetch** when messages are large, handlers are slow, or uneven distribution must be minimized. **Increase concurrency** only when DB pools, CPU, external APIs, and the broker have headroom. If business ordering matters, high concurrency and high prefetch can let events for the same aggregate finish out of order; use `orderId`/versions/partitions or key-based serialization where required.

### Quick Back-of-the-Envelope Calculation

Suppose a handler takes roughly **200 ms** per event. One ideal synchronous consumer handles about **5 events/second** before overhead. To approach **40 events/second**, you might need around **8 consumers**, **provided** the DB/API can sustain that parallelism. This is only an initial estimate; measure P95 latency, queue lag, and failure rates to tune properly.

## 11. Observing and Controlling Listeners

Assign an **id** to each endpoint so you can look it up via **RabbitListenerEndpointRegistry**:

~~~java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerOperator {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerOperator(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pauseOrderListener() {
        var container =
                registry.getListenerContainer("orders-created-consumer");
        if (container != null) {
            container.stop();
        }
    }
}
~~~

Only expose pause/start controls to authorized operators—never let public APIs arbitrarily control consumers.

| Metric / Signal | What to Watch |
| --- | --- |
| **Consumers per queue** | Actual count vs. concurrency; SMLC max does not always stay active |
| **Queue ready** | Undelivered backlog |
| **Queue unacked** | Delivered but unacknowledged messages, often due to prefetch/slow handlers |
| **Deliver/ACK rate** | Consumption and confirmation throughput |
| **Redelivery rate** | Reconnects, exceptions, or retry loops |
| **DLQ depth** | Unhandled failed message count |
| **Conversion errors** | Bad JSON/content type/type mapper issues |
| **Handler latency P95/P99** | DB/API/CPU bottlenecks |
| **Channel/connection count** | Client/broker resource usage |
| **Duplicate event count** | Important to track alongside publisher retries and consumer redeliveries |

Log `eventId`, `correlationId`, routing key, and queue name in logs/traces where appropriate. Never log full messages containing sensitive data.

## 12. Common Configuration Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Listener does not run | `@RabbitListener` infrastructure not enabled, missing queue, or misconfigured factory | Check `@EnableRabbit`/Boot, beans, topology, startup errors |
| Custom factory is ignored | Wrong **containerFactory** bean name | Verify bean name on annotation |
| Using `"3-6"` with DMLC | DMLC only accepts an integer `consumersPerQueue` | Use `"3"` or switch to Simple |
| SMLC does not scale immediately to max | Dynamic scaling depends on active/idle thresholds | Monitor consumer count over time |
| Message goes to only one of two listeners | Both listeners consume the same queue | Create separate queues/bindings for fanout |
| MANUAL never ACKs | Code missed an ACK/NACK branch | Audit all return paths and unacked count |
| AUTO returns normally despite DB failure | Code swallowed the exception | Propagate exceptions or handle retries explicitly |
| NONE loses data on crash | Broker auto-acks immediately upon dispatch | Switch to AUTO/MANUAL for critical business work |
| JSON arrives as `byte[]` | Factory uses `SimpleMessageConverter` | Set JSON converter on factory or annotation |
| DTO fails to resolve | Wrong type headers, aliases, or trusted packages | Align contract and allowlist |
| Conversion error never enters method | Error happens prior to method invocation | Configure container error handler, retry/recoverer/DLQ |
| Failed message loops endlessly | Default requeue with no backoff | Bounded retries, reject/DLQ |
| Boot properties are ignored | Custom factory bypassed Boot configurer | Configure properties directly or use the configurer |
| Higher concurrency lowers throughput | DB pool or external API is already saturated | Measure dependency bottlenecks and cap consumers |
| Events processed twice | Lost ACK or producer retry | Enforce idempotency by `eventId` |

### Diagnostic Workflow

1. Verify whether the listener uses **Simple or Direct container**, which factory bean, and which queue.
2. Check **concurrency** on the annotation/factory/Boot config and actual consumer count on the broker.
3. Check **ackMode**: who sends ACK/NACK, and could any branch skip confirmation?
4. Check the active converter, `contentType`, charset, type headers, and DTO.
5. Cross-check **Ready, Unacked, Consumer count, Deliver/ACK rate** against exceptions, DB latency, and the DLQ.
6. Test changes one at a time in a test environment rather than raising every limit at once.

## 13. Hands-On Exercises

### Exercise 1 — Default Factory vs. Custom Factory

Declare `@RabbitListener` without specifying `containerFactory` and observe the default factory. Create an **ordersListenerFactory** bean with a custom prefetch, point the annotation to it, and explain why the bean name governs factory selection.

### Exercise 2 — Simple Concurrency

Use **concurrency="2-6"** and publish 2,000 messages to a handler with simulated latency. Measure active consumer count, queue ready, unacked, and ACK rate over time. Why doesn't the max count appear immediately?

### Exercise 3 — Direct Concurrency

Switch to DMLC, set **consumersPerQueue=3** and annotation **concurrency="3"**. Explain why **"3-6"** is invalid here. If the same endpoint listens to two queues, how many logical consumers are created?

### Exercise 4 — Comparing AUTO, MANUAL, and NONE

Use three separate test queues, running both success cases and intentional exceptions. With `MANUAL`, inspect `deliveryTag`, `basicAck`, and `basicNack`. With `AUTO`, observe ACKs on normal return and exception handling. With `NONE`, simulate a consumer crash right after broker delivery.

### Exercise 5 — Converter Override

Send `OrderCreated` JSON with `contentType` `application/json`. Create one listener using `SimpleMessageConverter` and another using **ordersJsonConverter** on two separate queues. Observe the received payload type; then test overriding with **messageConverter="ordersJsonConverter"**.

### Exercise 6 — Poison Messages and DLQ

Send malformed JSON or an unsupported `schemaVersion`. Verify the error handler intercepts the error before the listener method runs, prevents hot requeuing, and routes the message to the DLQ per config. Distinguish permanent errors from transient DB errors that require retries.

### Exercise 7 — Concurrency, Prefetch, and DB Pool

Set a DB pool max of 5 connections, a simulated 200 ms handler, and 10,000 queued messages. Compare 2/5/15 consumers and prefetch 5/20/100. Record throughput, P95 latency, unacked count, and DB pool wait times; choose a configuration based on measurements.

### Exercise 8 — Lost ACK and Deduplication

Have the producer send the same `eventId` twice after a confirm timeout; add a case where the listener commits to the DB and loses connection before ACK. Record `processed_events` in the same business transaction to prove one `eventId` produces only one valid effect within the consumer group.

### Self-Assessment Questions

1. What bean is `containerFactory`, and is it the same as `ConnectionFactory`?
2. How does SMLC interpret `"2-5"`? Does DMLC support that string format?
3. How many consumers does DMLC create when listening to three queues with `consumersPerQueue=2`?
4. Why is Spring `AUTO` different from RabbitMQ auto-ack?
5. What symptom occurs if `MANUAL` forgets to ACK/NACK?
6. Does `basicNack(tag,false,false)` put a message into a DLQ if the queue has no DLX?
7. Which takes precedence if converters are configured on both the annotation and the factory?
8. At which layer must pre-method deserialization errors be handled?
9. Why can a DB commit followed by a lost ACK lead to duplicate processing?
10. Why might increasing concurrency fail to raise throughput when the DB pool is small?
11. What distinct purposes do publisher confirms, consumer ACKs, and idempotency serve?
12. Why should you monitor queue ready, unacked, and DLQ depth together?

## 14. References

- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@EnableRabbit`, default factory, annotation `concurrency`/`ackMode`.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): Simple vs. Direct containers.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): min/max scaling, `consumersPerQueue`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `ackMode`, prefetch, requeue, transactions.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): two-step conversion, `messageConverter` annotation override.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `SimpleMessageConverter` and JSON.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async ACK and exceptions.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configured factory and listener properties.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, redelivery, and confirms.

---

**Key takeaway:** **containerFactory** chooses how Spring creates and runs consumers; **concurrency** sets parallelism for Simple or Direct containers; **ackMode** defines ACK/NACK responsibility; **messageConverter** turns `byte[]` into Java DTOs. Annotations can override `concurrency`, `ackMode`, and `messageConverter` **per endpoint**, provided you select the right bean and understand the container type. For reliable workloads, always design **prefetch, retry/DLQ, idempotency, publisher confirms, and ready/unacked observability** alongside these four attributes.
