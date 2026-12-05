# `spring-rabbitmq-client` for RabbitMQ AMQP 1.0 Starting in Spring AMQP 4.0

## 1. Why Did Spring AMQP Add `spring-rabbitmq-client`?

Starting in **Spring AMQP 4.0**, Spring provides the **`org.springframework.amqp:spring-rabbitmq-client`** module so Spring applications can send and receive messages over **AMQP 1.0 on RabbitMQ**. This is an important extension alongside the familiar integration path using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings over **AMQP 0.9.1**.

Two numbers are easy to confuse:

- **Spring AMQP 4.0** is the *Spring library version* introducing the new module.
- **AMQP 1.0** is the *protocol version* used to exchange messages between the client and RabbitMQ. It is not a sequential API upgrade from AMQP 0.9.1.

RabbitMQ **integrates AMQP 1.0 natively starting in RabbitMQ 4.0**. Modern RabbitMQ can serve both AMQP 1.0 and AMQP 0.9.1 on the default port `5672`: both sides negotiate the protocol during connection setup. Therefore, switching clients does not necessarily require renaming queues/exchanges or deploying a second broker. Still, you must check your actual RabbitMQ version, access configuration, queue types, and features in use.

**Lesson objectives:** select the right dependency, create an AMQP 1.0 `Environment` and connection factory, manage topology, publish asynchronously with `RabbitAmqpTemplate`, consume with `@RabbitListener`, understand settlement/retries/dead-lettering, and know how to observe the system when integrating RabbitMQ.

## 2. Choose the Right Library and Protocol

| Need | Primary Spring / Client Library | Common APIs | Key Points |
| --- | --- | --- | --- |
| RabbitMQ project using AMQP **0.9.1** | `spring-rabbit` with RabbitMQ Java client 0.9.1 | `RabbitTemplate`, `RabbitAdmin`, `CachingConnectionFactory` | Widely used API set; publisher confirms and consumer acks are based on AMQP 0.9.1. |
| RabbitMQ with AMQP **1.0**, from **Spring AMQP 4.0** | **`spring-rabbitmq-client`**, built on `com.rabbitmq.client:amqp-client` | `RabbitAmqpTemplate`, `RabbitAmqpAdmin`, `RabbitAmqpListenerContainer` | Dedicated integration for **RabbitMQ** and AMQP 1.0. |
| AMQP **1.0** across multiple broker types, from **Spring AMQP 4.1** | `spring-amqp-client` based on **Qpid ProtonJ2** | `AmqpClient`, `@AmqpListener` | *Multi-broker* AMQP 1.0 client line; a different module from `spring-rabbitmq-client`. |

`spring-rabbitmq-client` and `spring-amqp-client` are not interchangeable, even though both speak AMQP 1.0. If you only connect to RabbitMQ and want familiar Spring Rabbit-style APIs, `spring-rabbitmq-client` is the module to examine. If the application must switch across RabbitMQ, ActiveMQ, or other AMQP 1.0 brokers, evaluate `spring-amqp-client` from Spring AMQP 4.1 onward.

**A dependency-tree detail:** `spring-rabbitmq-client` transitively depends on `spring-rabbit` to reuse certain interfaces, exceptions, and `@RabbitListener` machinery. **Seeing `spring-rabbit` in the dependency tree does not mean `RabbitAmqpTemplate` is running AMQP 0.9.1.** The protocol is determined by the active implementation and connection factory.

## 3. Prerequisites and Dependency Declaration

### 3.1. Compatibility Checks

Before adding the new module:

1. Use **Spring AMQP 4.0+**. The 4.0 line requires **Spring Framework 7.0**; when using Spring Boot, pick a Boot line compatible with Boot-managed Spring versions.
2. Use a **RabbitMQ 4.0+** broker with native AMQP 1.0 and an account/vhost authorized for exchanges, queues, and bindings. RabbitMQ's AMQP 1.0 uses SASL for authentication.
3. Confirm the application only needs AMQP 1.0 for RabbitMQ. This module is **not a generic AMQP 1.0 client** for arbitrary brokers.
4. Confirm topology and error handling fit: exchanges, routing keys, queues, consumer settlement, dead-lettering, and idempotency. Do not assume AMQP 0.9.1 retry/transaction configurations transfer verbatim to AMQP 1.0.

### 3.2. Maven and Gradle

The example uses **Spring AMQP 4.0.6** to illustrate declaring a patch release from the 4.0 line. When applying this to a project, pick a supported patch release aligned with your project's BOM/parent:

~~~xml
<!-- pom.xml: project manages the Spring AMQP version itself -->
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbitmq-client</artifactId>
    <version>4.0.6</version>
</dependency>
~~~

~~~groovy
// build.gradle: project manages the Spring AMQP version itself
dependencies {
    implementation 'org.springframework.amqp:spring-rabbitmq-client:4.0.6'
}
~~~

If your project already uses a **compatible Spring Boot dependency management/BOM**, normally omit the dependency version and let the BOM pick matching versions; never mix `spring-rabbitmq-client` 4.x arbitrarily into a Spring Framework 6 / Boot 3.x application.

Some newer Spring Boot releases provide a **dedicated starter for RabbitMQ AMQP 1.0** named `org.springframework.boot:spring-boot-starter-amqp-rabbitmq`. When using the starter, Spring Boot can auto-configure `Environment`, `RabbitAmqpTemplate`, `RabbitAmqpAdmin`, and the listener container factory. Always check the documentation for **your project's exact Boot version** instead of assuming legacy AMQP starter names always map to one protocol. The Boot configuration example below follows property naming from the Spring Boot 4.2 documentation.

## 4. How Do the New Abstractions Work Together?

~~~mermaid
flowchart TD
    APP["Spring application"]
    ENV["com.rabbitmq.client.amqp.Environment"]
    CF["AmqpConnectionFactory / SingleAmqpConnectionFactory"]
    ADM["RabbitAmqpAdmin"]
    TEMPLATE["RabbitAmqpTemplate (async)"]
    LISTENER["RabbitAmqpListenerContainer / @RabbitListener"]
    BROKER["RabbitMQ AMQP 1.0"]
    EXCHANGE["Exchange + binding"]
    QUEUE["Queue"]
    APP --> ENV
    ENV --> CF
    CF --> ADM
    CF --> TEMPLATE
    CF --> LISTENER
    ADM --> BROKER
    TEMPLATE -->|"Publish"| BROKER
    BROKER --> EXCHANGE
    EXCHANGE --> QUEUE
    QUEUE -->|"Delivery"| LISTENER
    LISTENER -->|"Settle: accept / reject / requeue"| BROKER
~~~

| Component | Role |
| --- | --- |
| `Environment` | Entry point of the RabbitMQ AMQP 1.0 Java client: configures shared connection settings, executors, metrics/observation; establishes connections to nodes/clusters. |
| `AmqpConnectionFactory` | Interface in package **`org.springframework.amqp.rabbitmq.client`**. `SingleAmqpConnectionFactory` manages an AMQP 1.0 connection shared by publisher, consumer, and management links. |
| `RabbitAmqpAdmin` | Declares exchanges, queues, and bindings from Spring beans using the AMQP 1.0 client's topology management capabilities. |
| `RabbitAmqpTemplate` | Implementation of `AsyncAmqpTemplate`, providing send/receive and request-reply operations; returns `CompletableFuture`. |
| `RabbitAmqpListenerContainer` | Creates AMQP 1.0 consumers, dispatches messages to listeners, and manages settlement and recovery. |
| `RabbitAmqpListenerContainerFactory` | Factory allowing `@RabbitListener` to construct the proper AMQP 1.0 container. |

**Distinguish the two `ConnectionFactory` types:** `org.springframework.amqp.rabbitmq.client.AmqpConnectionFactory` is for AMQP 1.0 in the new module; `org.springframework.amqp.rabbit.connection.ConnectionFactory` in `spring-rabbit` is for AMQP 0.9.1. Importing the wrong interface causes configuration errors or sends components over the wrong connection path.

## 5. Manual Java Configuration Example

This example describes a Spring AMQP **4.0.x** application connecting to RabbitMQ over **AMQP 1.0**. It assumes RabbitMQ is running at `localhost:5672` and `guest/guest` is permitted in local development. The classes below sit in the same package to share topology constants.

### 5.1. Defining Topology and AMQP 1.0 Beans

~~~java
import com.rabbitmq.client.amqp.Environment;
import com.rabbitmq.client.amqp.impl.AmqpEnvironmentBuilder;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.RabbitListenerAnnotationBeanPostProcessor;
import org.springframework.amqp.rabbitmq.client.AmqpConnectionFactory;
import org.springframework.amqp.rabbitmq.client.RabbitAmqpAdmin;
import org.springframework.amqp.rabbitmq.client.RabbitAmqpTemplate;
import org.springframework.amqp.rabbitmq.client.SingleAmqpConnectionFactory;
import org.springframework.amqp.rabbitmq.client.config.RabbitAmqpListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DemoTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    Environment rabbitAmqpEnvironment() {
        return new AmqpEnvironmentBuilder()
                .connectionSettings()
                .uri("amqp://guest:guest@localhost:5672/%2f")
                .environmentBuilder()
                .build();
    }

    @Bean
    AmqpConnectionFactory amqp10ConnectionFactory(Environment rabbitAmqpEnvironment) {
        return new SingleAmqpConnectionFactory(rabbitAmqpEnvironment);
    }

    @Bean
    RabbitAmqpAdmin amqp10Admin(AmqpConnectionFactory amqp10ConnectionFactory) {
        return new RabbitAmqpAdmin(amqp10ConnectionFactory);
    }

    @Bean
    RabbitAmqpTemplate amqp10Template(AmqpConnectionFactory amqp10ConnectionFactory) {
        return new RabbitAmqpTemplate(amqp10ConnectionFactory);
    }

    @Bean(RabbitListenerAnnotationBeanPostProcessor.DEFAULT_RABBIT_LISTENER_CONTAINER_FACTORY_BEAN_NAME)
    RabbitAmqpListenerContainerFactory rabbitListenerContainerFactory(
            AmqpConnectionFactory amqp10ConnectionFactory) {
        return new RabbitAmqpListenerContainerFactory(amqp10ConnectionFactory);
    }

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
~~~

Here:

- `Environment` manages the native RabbitMQ AMQP 1.0 client settings; `%2f` in the URI is the URL-encoded default vhost `/`.
- `SingleAmqpConnectionFactory` creates and manages the AMQP 1.0 connection. Producers and consumers use links on this connection rather than AMQP 0.9.1's `com.rabbitmq.client.Channel`.
- `RabbitAmqpAdmin` scans `Exchange`/`Queue`/`Binding` beans at startup to declare topology. In this example, the direct exchange routes `order.created` to `orders.created.q`.
- The container factory bean uses the exact **default bean name** looked up by `@RabbitListener`. Without declaring a factory or matching auto-configuration, the annotation may lack an AMQP 1.0 container to use.

This is **manual** configuration, useful for seeing clearly how components wire together. With Spring Boot auto-configuration enabled, you usually do not need to redefine these infrastructure beans manually.

### 5.2. Publishing via `RabbitAmqpTemplate`

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.rabbitmq.client.RabbitAmqpTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitAmqpTemplate template;

    public OrderEventPublisher(RabbitAmqpTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> publishOrderCreated(String orderId) {
        return template.convertAndSend(
                DemoTopology.EXCHANGE,
                DemoTopology.ROUTING_KEY,
                orderId
        );
    }
}
~~~

The immediate difference from the familiar `RabbitTemplate`: `RabbitAmqpTemplate.convertAndSend(...)` returns **`CompletableFuture<Boolean>`** to track the asynchronous publish outcome. Never ignore this future in business flows that need to know whether sending succeeded. Example on the caller side:

~~~java
publisher.publishOrderCreated("ORD-1001")
        .whenComplete((accepted, error) -> {
            if (error != null) {
                // Log error, mark send status as needing reconciliation.
            } else if (Boolean.TRUE.equals(accepted)) {
                // Publish confirmed by broker; consumer has not necessarily processed it yet.
            } else {
                // Broker did not confirm publish success.
            }
        });
~~~

This call snippet sits **inside a method holding a `publisher` variable** of type `OrderEventPublisher`. The future outcome reflects the send operation through the AMQP 1.0 client; **it does not mean `@RabbitListener` has successfully updated the database**. For high-reliability requirements, design timeouts, logs carrying event IDs, and reconciliation for uncertain send states.

`RabbitAmqpTemplate` still works with `org.springframework.amqp.core.Message`/`MessageProperties` abstractions and `MessageConverter`. Clients can send strings as above or DTOs with an appropriate converter configured. When sending JSON DTOs, configure consistent converters on both sides and establish a schema compatibility strategy.

### 5.3. Receiving via `@RabbitListener`

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {

    @RabbitListener(queues = DemoTopology.QUEUE)
    public void onOrderCreated(String orderId) {
        System.out.println("Processing OrderCreated event: " + orderId);
        // In practice: check duplicate event ID, update DB, handle errors.
    }
}
~~~

`onOrderCreated` keeps the familiar annotation. However, thanks to the configured container factory, underneath it runs a **RabbitMQ AMQP 1.0 consumer** instead of an AMQP 0.9.1 consumer. If an application uses both protocols simultaneously, specify `containerFactory` explicitly on each listener to prevent selecting the wrong one.

## 6. Quick Configuration with Spring Boot Using the AMQP 1.0 Starter

In **Spring Boot 4.2**, documentation describes three separate starters: `spring-boot-starter-amqp-rabbitmq` for RabbitMQ AMQP 1.0; `spring-boot-starter-rabbitmq` for RabbitMQ AMQP 0.9.1; and `spring-boot-starter-amqp` for multi-broker AMQP 1.0. Gradle example for RabbitMQ AMQP 1.0:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp-rabbitmq'
}
~~~

Example `application.yml`:

~~~yaml
spring:
  amqp:
    rabbitmq:
      host: localhost
      port: 5672
      username: guest
      password: guest
      template:
        exchange: orders.events
        routing-key: order.created
        default-receive-queue: orders.created.q
~~~

In this Boot setup, `RabbitAmqpTemplate`, `RabbitAmqpAdmin`, and the container factory beans can be auto-configured; the application must still ensure the required exchanges, queues, and bindings are declared. Note that `spring.amqp.rabbitmq.*` **differs** from `spring.rabbitmq.*` used by RabbitMQ AMQP 0.9.1. For Spring AMQP 4.0 projects on other Boot releases, check starter availability and property names in the **exact Boot version's** documentation, or use the Java configuration from Section 5.

Security note: `guest/guest` is only appropriate for local demos. In production environments, create dedicated users, vhosts, and permissions; use a secrets store and TLS/SSL bundles matching your deployment setup.

## 7. Delivery Confirmation on AMQP 1.0: Settlement Instead of `basic.ack`

A major protocol-level difference is that AMQP 1.0 uses **message settlement/disposition**. Do not copy AMQP 0.9.1's `channel.basicAck(deliveryTag, ...)` into an AMQP 1.0 listener.

| Aspect | RabbitMQ AMQP 0.9.1 | RabbitMQ AMQP 1.0 with Spring AMQP |
| --- | --- | --- |
| Send | `RabbitTemplate`, optionally configured with publisher confirms/returns. | `RabbitAmqpTemplate` and `CompletableFuture` tracking publish results. |
| Receive | Listener container using AMQP 0.9.1 deliveries/channels. | `RabbitAmqpListenerContainer` receiving over an AMQP 1.0 consumer link. |
| Success | Consumer ACK (e.g., `basic.ack`). | **Accept/settle** delivery. |
| Unprocessable | Reject/NACK; optionally requeue. | Settlement with **REJECT/REQUEUE** outcomes and matching broker mechanics. |
| Flow control | Usually discussed in terms of channels and prefetch. | AMQP 1.0 uses links and **consumer credit**. |

By default, the container can auto-settle after the listener completes. If you need manual outcome control, configure `autoSettle=false` (corresponding to `AcknowledgeMode.MANUAL` semantics) and settle via `org.springframework.amqp.core.AmqpAcknowledgment` or `com.rabbitmq.client.amqp.Consumer.Context`.

Listener example illustrating manual settlement:

~~~java
import org.springframework.amqp.core.AmqpAcknowledgment;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualSettlementConsumer {

    @RabbitListener(
            queues = DemoTopology.QUEUE,
            ackMode = "#{T(org.springframework.amqp.core.AcknowledgeMode).MANUAL}",
            id = "manualAmqp10Consumer")
    public void process(String orderId, AmqpAcknowledgment acknowledgment) {
        if (orderId.isBlank()) {
            // Payload error that cannot be fixed by redelivery.
            acknowledgment.acknowledge(AmqpAcknowledgment.Status.REJECT);
            return;
        }

        try {
            // Replace with an idempotent business operation.
            System.out.println("Processed: " + orderId);
            acknowledgment.acknowledge(); // ACCEPT
        } catch (IllegalStateException temporaryFailure) {
            // Use only when a bounded retry / dead-letter policy is in place.
            acknowledgment.acknowledge(AmqpAcknowledgment.Status.REQUEUE);
        }
    }
}
~~~

**Do not run `OrderCreatedConsumer` and `ManualSettlementConsumer` on the same queue during a test when observing how a specific listener behaves:** the two listeners will compete for deliveries. When testing Section 7, temporarily disable `OrderCreatedConsumer` from Section 5.3 or use a separate queue.

`AmqpAcknowledgment.Status.REJECT` rejects the delivery; `REQUEUE` requests redelivery; `acknowledge()` accepts the delivery. Whether a rejected message goes to a dead-letter destination or is discarded depends on queue/DLX policies. Unbounded requeueing can cause a tight infinite loop on unrecoverable errors.

## 8. Retries, Dead-Lettering, and Transactions: What Must Still Be Designed

AMQP 1.0 handles delivery exchange and settlement; **it does not automatically make business state changes exactly-once**.

| Failure Point | Possible Consequence | Mitigation |
| --- | --- | --- |
| Publisher receives an error or future timeout | Uncertain whether the broker accepted the message. | Record event ID, send status, and reconcile; avoid spawning uncontrolled duplicate events on retry. |
| Wrong exchange/binding/routing key | Message misses the target queue or publish fails. | Verify topology, user permissions, future outcomes, and broker logs. |
| Listener stops before settlement | Message may be redelivered. | Make handlers **idempotent**. |
| Handler fails transiently | Need retries without spinning in a tight loop. | Bounded retries with appropriate backoff/TTL/delay; monitor redelivery counts. |
| Handler fails permanently | Retrying will not help. | Reject, route to a DLQ when configured, and capture enough metadata for investigation. |
| DB commit succeeds but settlement is lost | Message can arrive again. | Use unique event IDs and deduplicate inside the DB transaction. |
| DB write succeeds before publish runs | Business change exists without an event. | Consider a **transactional outbox** to save the DB record and event in one DB transaction. |

**Idempotency example:** Event `evt-1001` requests issuing an invoice. The listener creates the invoice but loses its connection before accepting. The broker may redeliver `evt-1001`; the listener must detect that this ID was already processed and avoid creating a second invoice. Use a processed-events table with a unique constraint and record it within the same transaction as the business change whenever possible.

**Do not assume transaction equivalence:** RabbitMQ AMQP 0.9.1 channel transactions, database transactions, and publisher `CompletableFuture`s are completely distinct mechanisms. Switching to `spring-rabbitmq-client` does not create a distributed transaction between your DB and RabbitMQ. When publishing must commit atomically with DB state, consider an outbox; when an event must be applied at most once, use idempotency.

## 9. Observing Behavior and Hands-On Testing

Depending on your infrastructure, inspect the RabbitMQ Management UI, application logs, metrics, and native RabbitMQ AMQP 1.0 client tracing/observations. Key operational questions:

- Which events is the producer creating, to which exchange/routing key, and do futures succeed, fail, or time out?
- Do the exchange, binding, and queue exist in the same vhost with client permissions?
- Are **ready** and **unacknowledged** message counts rising due to missing consumers or slow listeners?
- Are listeners receiving the right messages, experiencing repeated redeliveries, or driving up DLQ volume?
- Can operators trace the same `eventId` from the business DB through publish, consume, settlement, and DLQ?

### Testing Procedure

1. Run a RabbitMQ version supporting AMQP 1.0 and create the user/vhost; start the app with the configuration from Section 5.
2. Confirm exchange `orders.events`, queue `orders.created.q`, and binding `order.created` appear in the RabbitMQ Management UI.
3. Call `OrderEventPublisher.publishOrderCreated("ORD-1001")` from a test flow or trigger endpoint; observe the `CompletableFuture` result and `@RabbitListener` logs.
4. Stop the consumer and publish more events: the queue should retain messages per its configuration; restart the consumer and verify it resumes receiving.
5. Switch to the manual-settlement listener from Section 7; send an empty payload to observe reject behavior, and simulate a transient error to evaluate your requeue policy.
6. Configure DLX/DLQ on the queue with bounded retries; simulate an unrecoverable error and verify the message arrives in the expected DLQ.
7. Send the same `eventId` multiple times to verify business logic does not execute twice; watch metrics and logs to distinguish deliveries from side effects.

For production systems, add alerts on DLQ growth, `ready`/`unacknowledged` queue thresholds, and publish future failures/timeouts.

## 10. Common Misconceptions

**"Having `spring-rabbit` in the dependency tree means AMQP 0.9.1 is still being used?"** No. `spring-rabbitmq-client` pulls in `spring-rabbit` to share certain Spring APIs; `RabbitAmqpTemplate` actually speaks AMQP 1.0.

**"Swapping `RabbitTemplate` for `RabbitAmqpTemplate` is enough?"** Not enough. You must configure an AMQP 1.0 `Environment`, connection factory, admin, and matching listener container factory, and review asynchronous publish handling, settlement, retries, and operations.

**"`spring-rabbitmq-client` works with any AMQP 1.0 broker?"** No. This module targets the RabbitMQ AMQP 1.0 Java client. Starting in Spring AMQP 4.1, a separate `spring-amqp-client` module provides multi-broker AMQP 1.0 support based on Qpid ProtonJ2.

**"Can `@RabbitListener` in AMQP 1.0 inject `com.rabbitmq.client.Channel` and call `basicAck`?"** No. That is an AMQP 0.9.1 API. In AMQP 1.0, settle deliveries via `AmqpAcknowledgment` or `Consumer.Context` when manual control is needed.

**"A successful publish future means the consumer has processed the order?"** No. The publish outcome only reflects delivery to the broker; final business completion must be tracked separately.

**"Does every rejected message appear in the DLQ?"** No. The broker requires an appropriate dead-letter policy or queue configuration; otherwise, rejected messages can be discarded. Always verify the actual behavior of the queue type you use.

## 11. References

- [Spring AMQP 4.0 — RabbitMQ AMQP 1.0 Support](https://docs.spring.io/spring-amqp/reference/4.0/rabbitmq-amqp-client.html): `Environment`, `SingleAmqpConnectionFactory`, `RabbitAmqpAdmin`, `RabbitAmqpTemplate`, `RabbitAmqpListenerContainer`, and manual settlement.
- [Spring AMQP 4.0 — What's New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html): introduction of the new module and major changes in Spring AMQP 4.0.
- [Spring AMQP — Generic AMQP 1.0 Support](https://docs.spring.io/spring-amqp/reference/amqp10-client.html): distinguishing `spring-amqp-client` (from Spring AMQP 4.1) from the RabbitMQ-specific module.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starters and configuration properties for the corresponding Spring Boot line.
- [RabbitMQ — AMQP 1.0](https://www.rabbitmq.com/docs/amqp): native AMQP 1.0 support in RabbitMQ 4.0+ and protocol negotiation.
- [RabbitMQ AMQP 1.0 Java Client](https://rabbitmq.github.io/rabbitmq-amqp-java-client/stable/htmlsingle/): environment configuration, connections, message publishers, consumers, metrics, and observation.

The key takeaway when learning **Spring AMQP** is: `RabbitTemplate` is the familiar path for AMQP 0.9.1; **`RabbitAmqpTemplate`** in **`spring-rabbitmq-client` from 4.0 onward** is the path for **AMQP 1.0 on RabbitMQ**. Even when switching protocols, reliable asynchronous applications still require topology design, delivery confirmation, retries, dead-lettering, idempotency, transactions, and observability as inseparable parts.
