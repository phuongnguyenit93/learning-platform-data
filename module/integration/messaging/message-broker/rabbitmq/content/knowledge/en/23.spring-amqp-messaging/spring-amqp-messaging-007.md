# RabbitListenerContainerFactory and Configuring Listener Groups

When a Spring Boot application consumes RabbitMQ messages using `@RabbitListener`, the Java method contains only the business logic. Behind each listener sits a **message listener container** that maintains broker connections, registers consumers, receives deliveries, invokes the handler method, and manages acknowledgements, errors, and lifecycle. **`RabbitListenerContainerFactory`** is where these containers are created and configured.

A single system might have payment listeners requiring tight bounds on in-flight messages, notification listeners prioritizing high throughput, and audit listeners requiring manual acknowledgements. Each category can use its own dedicated factory. Meanwhile, the **`group`** attribute on `@RabbitListener` allows grouping containers together for coordinated management.

This lesson belongs to the **Messaging with Spring AMQP** chapter of the RabbitMQ module. The scope covers **AMQP 0-9-1 via Spring AMQP**, integrating exchanges, queues, bindings, routing, consumer acknowledgements, retries, dead-lettering, and load control. Examples use **Spring Boot 3.5, Java 17+**; note the starter name and configurer package differences in Spring Boot 4.x.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the roles of `RabbitListenerContainerFactory`, `MessageListenerContainer`, `RabbitListenerEndpointRegistry`, and `@RabbitListener`.
2. Distinguish a **shared factory** from a **container group**; understand that a group is not a RabbitMQ broker consumer group.
3. Create multiple `SimpleRabbitListenerContainerFactory` beans and bind them to specific listeners via `containerFactory`.
4. Configure concurrency, prefetch, acknowledgement mode, retries, and failure handling independently per factory.
5. Choose between `SimpleMessageListenerContainer` and `DirectMessageListenerContainer` based on workload characteristics.
6. Use `id`, `group`, and `RabbitListenerEndpointRegistry` to inspect, pause, or resume individual listeners or listener groups.
7. Measure and tune RabbitMQ load, and verify ACKs, dead-lettering, and graceful shutdown.

## 2. Architecture of Annotation-Driven Consumers

When Spring scans a `@RabbitListener` method, the listener infrastructure looks up a `RabbitListenerContainerFactory` bean to **create a container** for that endpoint. The container runs for the application's lifetime and is what actually communicates with RabbitMQ.

```mermaid
flowchart TD
    S["Spring ApplicationContext"] --> A["@RabbitListener endpoints"]
    S --> F1["paymentsListenerFactory"]
    S --> F2["notificationsListenerFactory"]
    A -->|containerFactory = paymentsListenerFactory| F1
    A -->|containerFactory = notificationsListenerFactory| F2
    F1 --> C1["Container: payments-main"]
    F2 --> C2["Container: notifications-main"]
    C1 --> Q1["Queue: demo.payments"]
    C2 --> Q2["Queue: demo.notifications"]
    C1 -.-> G1["group: payment-listeners"]
    C2 -.-> G2["group: notification-listeners"]
    R["RabbitListenerEndpointRegistry"] --> C1
    R --> C2
```

| Component | Role | When Is It Used? |
|---|---|---|
| `@RabbitListener` | Declares an endpoint: queues, ID, factory, group, and overrides | When annotating handler methods/classes |
| `RabbitListenerContainerFactory` | Interface for creating listener containers for endpoints | When Spring registers listeners |
| `SimpleRabbitListenerContainerFactory` | Builds `SimpleMessageListenerContainer` (SMLC) | When SMLC with custom concurrency and prefetch is needed |
| `DirectRabbitListenerContainerFactory` | Builds `DirectMessageListenerContainer` (DMLC) | When a direct-dispatch model is desired |
| `MessageListenerContainer` | Keeps consumers running, handles deliveries and lifecycle | At runtime |
| `RabbitListenerEndpointRegistry` | Manages annotation-created containers by `id` | When starting/stopping or inspecting containers |
| `@RabbitListener` `group` | Registers a collection bean of containers sharing the group name | When managing a set of listeners together |

**Factory vs. container:** One factory bean can create **multiple containers**, and each `@RabbitListener` normally gets its own container. Mutating factory properties after containers have been created **is not guaranteed** to update already-running containers; configure before endpoint registration or adjust via appropriate runtime APIs.

**Group vs. factory:** Listeners in the same `group` can use different factories. Conversely, two listeners sharing a factory can belong to different groups. `group` is a management mechanism inside **Spring ApplicationContext**; it does not create exchanges, queues, partitions, routing, or broker-side consumer groups.

## 3. Choosing SMLC or DMLC?

Spring AMQP provides two main containers for RabbitMQ AMQP 0-9-1:

| Criterion | SMLC: `SimpleMessageListenerContainer` | DMLC: `DirectMessageListenerContainer` |
|---|---|---|
| Listener invocation model | Delivered through an internal queue; consumers have dedicated worker threads | Callback runs on RabbitMQ Java Client dispatch threads |
| Concurrency config | `concurrentConsumers`, `maxConcurrentConsumers` | `consumersPerQueue` |
| Dynamic consumer scaling by load | Scales automatically between min and max | No equivalent autoscale; adjust consumers/queue via API |
| Adding/removing queues at runtime | May need to recycle affected consumers | Can adjust more efficiently without disrupting unaffected queues |
| `consumerBatchEnabled` and batching features | Supported | Does not support all SMLC batching features |
| Best suited for | Most business workloads needing simple configurable scaling | Workloads needing direct dispatch or per-queue consumer management |

**SMLC is not always slower than DMLC**, nor is DMLC always better. Decide based on throughput, latency, queue counts, threading model, batching requirements, and load-test measurements. For straightforward Spring Boot apps, SMLC is typically a sensible default.

In `@RabbitListener(concurrency = "...")`, syntax depends on the container:

- **SMLC**: `"3"` sets a fixed initial consumer count; `"2-6"` sets min/max concurrency.
- **DMLC**: takes a single integer like `"3"` for **consumers per queue**; do not use `"2-6"`.

## 4. How Does Spring Boot Create the Default Factory?

With the RabbitMQ dependency and listener infrastructure enabled, Spring Boot creates a default factory when no custom `RabbitListenerContainerFactory` bean is defined. By convention, the bean is named:

```text
rabbitListenerContainerFactory
```

When writing `@RabbitListener(queues = "demo.payments")` without specifying `containerFactory`, the annotation infrastructure uses this default factory. If you register your own bean with that same name, you replace the default, so ensure the bean is fully configured.

With **Spring Boot 3.5**, use the starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

With **Spring Boot 4.x**, the dedicated starter for RabbitMQ AMQP 0-9-1 is `spring-boot-starter-rabbitmq`. The class name `SimpleRabbitListenerContainerFactoryConfigurer` remains the same, but its package moved from `org.springframework.boot.autoconfigure.amqp` (Boot 3.x) to `org.springframework.boot.rabbitmq.autoconfigure` (Boot 4.x). **Do not import the configurer from the wrong Boot major version package.**

Default configuration in `application.yml`, using environment variables for credentials:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 3
        prefetch: 20
        default-requeue-rejected: false
```

`guest/guest` is intended only for default local brokers; production requires dedicated accounts, proper permissions, and secure secrets. `spring.rabbitmq.listener.simple.*` properties configure **Boot's auto-configured simple factory**; for custom factories, invoke `SimpleRabbitListenerContainerFactoryConfigurer.configure(...)` first and then override only the properties that need to differ.

> **Important note on ACK:** `acknowledge-mode: auto` in Spring AMQP means **the container automatically ACKs after the listener succeeds**. This is **not** RabbitMQ Java Client's `basicConsume(autoAck=true)`. The `none` mode is what tells the broker to consider messages acknowledged upon delivery without waiting for business processing.

## 5. Creating Multiple RabbitListenerContainerFactory Beans per Business Group

Our example system has three message types:

1. **Payment:** must protect the database from excessive concurrent work, keep `prefetch` low, and route permanent failures to a DLQ.
2. **Notification:** fast operations tolerating higher prefetch; also routed to a DLQ on failure.
3. **Audit:** prefers manual acknowledgement after idempotent ledger writes.

A clean setup creates **three dedicated factories plus a default factory**. Use `SimpleRabbitListenerContainerFactoryConfigurer` to inherit Spring Boot's shared settings (converters, Boot-supported observation/retry properties), then override workload-specific parameters.

Create `RabbitListenerFactories.java` for **Spring Boot 3.5**:

```java
package example.messaging;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitListenerFactories {

    @Bean("rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory defaultListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        return factory;
    }

    @Bean("paymentsListenerFactory")
    SimpleRabbitListenerContainerFactory paymentsListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("notificationsListenerFactory")
    SimpleRabbitListenerContainerFactory notificationsListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(50);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("auditListenerFactory")
    SimpleRabbitListenerContainerFactory auditListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        return factory;
    }
}
```

In **Spring Boot 4.x**, simply change the configurer import to:

```java
import org.springframework.boot.rabbitmq.autoconfigure.SimpleRabbitListenerContainerFactoryConfigurer;
```

The bean names `paymentsListenerFactory`, `notificationsListenerFactory`, and `auditListenerFactory` must match the `containerFactory` value on `@RabbitListener` verbatim.

**Distinguish three configuration layers:** the connection factory handles broker connectivity; the listener container factory controls how consumers run; topology beans or `RabbitAdmin` handle exchanges/queues/bindings. Changing concurrency/prefetch **never declares additional queues**.

## 6. Declaring Topology, Bindings, and DLQs for the Example

To observe the exact outcome when messages are rejected, we declare direct exchange `demo.events`, DLX `demo.dead`, three work queues, and three dead-letter queues:

```mermaid
flowchart LR
    P["RabbitTemplate"] --> E["demo.events (direct)"]
    E -->|"payments.created"| Q1["demo.payments"]
    E -->|"notifications.send"| Q2["demo.notifications"]
    E -->|"audit.recorded"| Q3["demo.audit"]
    Q1 -->|"reject / no requeue"| X["demo.dead (direct)"]
    Q2 -->|"reject / no requeue"| X
    Q3 -->|"reject / no requeue"| X
    X --> D1["demo.payments.dlq"]
    X --> D2["demo.notifications.dlq"]
    X --> D3["demo.audit.dlq"]
```

The Java configuration below uses `QueueBuilder` and `BindingBuilder`. To keep the lab self-contained, no extra plugins are required:

```java
package example.messaging;

import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingTopology {
    public static final String EVENTS = "demo.events";
    public static final String DLX = "demo.dead";

    @Bean
    DirectExchange eventsExchange() {
        return new DirectExchange(EVENTS, true, false);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue paymentsQueue() {
        return QueueBuilder.durable("demo.payments")
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("payments.failed")
                .build();
    }

    @Bean
    Queue notificationsQueue() {
        return QueueBuilder.durable("demo.notifications")
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("notifications.failed")
                .build();
    }

    @Bean
    Queue auditQueue() {
        return QueueBuilder.durable("demo.audit")
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("audit.failed")
                .build();
    }

    @Bean
    Queue paymentsDlq() {
        return QueueBuilder.durable("demo.payments.dlq").build();
    }

    @Bean
    Queue notificationsDlq() {
        return QueueBuilder.durable("demo.notifications.dlq").build();
    }

    @Bean
    Queue auditDlq() {
        return QueueBuilder.durable("demo.audit.dlq").build();
    }

    @Bean
    Binding paymentsRoute(
            @Qualifier("paymentsQueue") Queue paymentsQueue,
            @Qualifier("eventsExchange") DirectExchange eventsExchange) {
        return BindingBuilder.bind(paymentsQueue)
                .to(eventsExchange).with("payments.created");
    }

    @Bean
    Binding notificationsRoute(
            @Qualifier("notificationsQueue") Queue notificationsQueue,
            @Qualifier("eventsExchange") DirectExchange eventsExchange) {
        return BindingBuilder.bind(notificationsQueue)
                .to(eventsExchange).with("notifications.send");
    }

    @Bean
    Binding auditRoute(
            @Qualifier("auditQueue") Queue auditQueue,
            @Qualifier("eventsExchange") DirectExchange eventsExchange) {
        return BindingBuilder.bind(auditQueue)
                .to(eventsExchange).with("audit.recorded");
    }

    @Bean
    Binding paymentsFailedRoute(
            @Qualifier("paymentsDlq") Queue paymentsDlq,
            @Qualifier("deadExchange") DirectExchange deadExchange) {
        return BindingBuilder.bind(paymentsDlq)
                .to(deadExchange).with("payments.failed");
    }

    @Bean
    Binding notificationsFailedRoute(
            @Qualifier("notificationsDlq") Queue notificationsDlq,
            @Qualifier("deadExchange") DirectExchange deadExchange) {
        return BindingBuilder.bind(notificationsDlq)
                .to(deadExchange).with("notifications.failed");
    }

    @Bean
    Binding auditFailedRoute(
            @Qualifier("auditDlq") Queue auditDlq,
            @Qualifier("deadExchange") DirectExchange deadExchange) {
        return BindingBuilder.bind(auditDlq)
                .to(deadExchange).with("audit.failed");
    }
}
```

The purpose of the DLX here is to **observe failed messages**. In production, DLX/TTL settings are often better managed using **RabbitMQ policies**. Changing hard-coded DLX arguments on an existing queue can cause `RabbitAdmin` to fail with `PRECONDITION_FAILED` due to mismatched queue arguments. Never delete queues holding real data just to re-run a demo.

## 7. Binding Each Listener to the Right Factory and Group

Create `BusinessListeners.java`:

```java
package example.messaging;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class BusinessListeners {

    @RabbitListener(
            id = "payments-main",
            queues = "demo.payments",
            containerFactory = "paymentsListenerFactory",
            group = "payment-listeners")
    public void onPayment(String payload) {
        System.out.println("PAYMENT: " + payload);
        if (payload.startsWith("INVALID:")) {
            throw new IllegalArgumentException("Invalid payment event");
        }
        // Production: validate + idempotent processing + proper transaction.
    }

    @RabbitListener(
            id = "notifications-main",
            queues = "demo.notifications",
            containerFactory = "notificationsListenerFactory",
            group = "notification-listeners")
    public void onNotification(String payload) {
        System.out.println("NOTIFICATION: " + payload);
        if (payload.startsWith("INVALID:")) {
            throw new IllegalArgumentException("Invalid notification");
        }
        // Production: send notification with an idempotency key.
    }

    @RabbitListener(
            id = "audit-main",
            queues = "demo.audit",
            containerFactory = "auditListenerFactory",
            group = "audit-listeners")
    public void onAudit(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

        try {
            if (payload.isBlank() || payload.startsWith("INVALID:")) {
                throw new IllegalArgumentException("Invalid audit event");
            }
            // Production: ACK only after durable audit write,
            // with a unique key preventing duplicates.
            System.out.println("AUDIT STORED: " + payload);
        } catch (IllegalArgumentException badMessage) {
            channel.basicReject(tag, false); // reject; DLX receives message
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

Configuration summary:

| Listener ID | Queue | Factory | Group | ACK | Consumers / Prefetch |
|---|---|---|---|---|---|
| `payments-main` | `demo.payments` | `paymentsListenerFactory` | `payment-listeners` | `AUTO` | 2–4 consumers; prefetch 10 |
| `notifications-main` | `demo.notifications` | `notificationsListenerFactory` | `notification-listeners` | `AUTO` | 1–2 consumers; prefetch 50 |
| `audit-main` | `demo.audit` | `auditListenerFactory` | `audit-listeners` | `MANUAL` | 1 consumer; prefetch 1 |

**Container factory name** drives configuration. **Listener ID** enables looking up a specific container. **Group name** groups containers together for management. Do not mix up the purposes of these three attributes.

### Per-Listener Override Syntax

When two listeners share a factory but need different concurrency, override it on the annotation:

```java
@RabbitListener(
    id = "payments-priority",
    queues = "demo.priority-payments",
    containerFactory = "paymentsListenerFactory",
    group = "payment-listeners",
    concurrency = "1-2",
    autoStartup = "false")
public void onPriorityPayment(String payload) {
    // Queue demo.priority-payments must be provisioned separately.
}
```

With SMLC, `concurrency="1-2"` sets min/max for **this endpoint**, overriding the factory's concurrency at container creation time. `autoStartup="false"` prevents the container from starting automatically at boot while still registering it for registry management. `ackMode="MANUAL"` can also override the factory's mode, provided the listener accepts `Channel` and handles ACK/NACK accurately.

Treat this override snippet as **optional**; do not enable it in the lab unless `demo.priority-payments` has been provisioned.

## 8. Managing Listeners and Groups with RabbitListenerEndpointRegistry

Containers created from `@RabbitListener` are normally **not standalone beans** in `ApplicationContext`. Spring manages them through `RabbitListenerEndpointRegistry`. Each container is looked up by `id`:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerOperations {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerOperations(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void stopOneListener() {
        MessageListenerContainer container =
                registry.getListenerContainer("payments-main");
        if (container == null) {
            throw new IllegalStateException("Unknown listener ID");
        }
        container.stop();
    }

    public void startOneListener() {
        MessageListenerContainer container =
                registry.getListenerContainer("payments-main");
        if (container == null) {
            throw new IllegalStateException("Unknown listener ID");
        }
        container.start();
    }
}
```

To manage all containers in a **group**, Spring registers a bean whose **name matches the group name** and whose type is `Collection<MessageListenerContainer>`. For example:

```java
import java.util.Collection;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;

@Service
public class PaymentGroupOperations {
    private final ApplicationContext applicationContext;

    public PaymentGroupOperations(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void pausePayments() {
        Object group = applicationContext.getBean("payment-listeners");
        for (Object entry : (Collection<?>) group) {
            if (entry instanceof MessageListenerContainer container) {
                container.stop();
            }
        }
    }

    public void resumePayments() {
        Object group = applicationContext.getBean("payment-listeners");
        for (Object entry : (Collection<?>) group) {
            if (entry instanceof MessageListenerContainer container) {
                container.start();
            }
        }
    }
}
```

In the current example, `payment-listeners` holds one container. If another endpoint also specifies `group="payment-listeners"`, both pause and resume together. In real applications, protect these control paths with authorization and audit logging.

**Note:** a group is not a RabbitMQ entity and the broker is unaware of the group name. If two listeners read from the same queue, the broker distributes messages across consumers as **competing consumers**; both will not automatically receive copies from the queue. To fan out to two business groups, create **two separate queues** with appropriate exchange bindings.

### Graceful Stop and In-Flight Messages

`container.stop()` cancels consumers and allows in-flight messages to finish according to container behavior. Under default configuration, Spring attempts to process already-prefetched deliveries before stopping. Depending on version/settings, `forceStop=true` can be used to stop sooner after the current message, requeuing unprocessed prefetched messages. Any deliveries still unacked when a channel/connection closes can be redelivered by the broker.

Do not use `stop()` as a substitute for retry logic or to "clear out" bad data. For temporary throttling, pause a group, monitor queue depth, and ensure consumers are idempotent upon resume.

## 9. Choosing Concurrency, Prefetch, and In-Flight Capacity

A listener container with multiple consumers shares work across the same queue. Each consumer can hold up to its prefetch count in unacked deliveries. Thus approximate maximum in-flight deliveries at one moment is:

```text
approximate in-flight ≈ active consumer count × prefetch per consumer

Payments: 4 consumers × prefetch 10 ≈ 40 unacked deliveries
Notifications: 2 consumers × prefetch 50 ≈ 100 unacked deliveries
Audit: 1 consumer × prefetch 1 ≈ 1 unacked delivery
```

This is an **approximate upper bound on outstanding deliveries** (per consumer), not the number of Java methods running simultaneously. With SMLC, concurrency bounds active consumer/worker threads. A larger prefetch does not increase worker threads.

### When to Lower Prefetch?

- Large messages, to protect application memory.
- Long processing times or resource-heavy side effects.
- Desire for fairer load distribution across consumers.
- Tighter ordering control within a single queue/consumer.
- Using manual ACK and wanting to limit `Unacked` count.

### When to Increase Concurrency?

- Large backlogs of independent messages suitable for parallel execution.
- Downstream databases/APIs can handle the higher load.
- Per-message execution is not so brief that thread/channel overhead dominates.
- Queue type supports sufficient concurrent consumers within ordering and broker constraints.

**Do not blindly raise concurrency when a queue slows down.** If the bottleneck is database connections, an external payment gateway, or a hot key requiring serialization, adding consumers can worsen timeouts, retries, and resource contention.

If business logic demands strict per-aggregate ordering, design partitioning/routing properly instead of putting competing consumers on one queue and expecting side-effect order to stay preserved.

## 10. ACK Modes and Error Policies per Factory

Spring AMQP distinguishes three acknowledgement modes:

| Mode | Who Acknowledges? | Consequence on Listener Error |
|---|---|---|
| `AUTO` | Container ACKs after listener returns cleanly; container rejects/nacks on exception | May requeue or dead-letter depending on configuration |
| `MANUAL` | Application uses the channel to ACK/NACK | Must guarantee each delivery receives exactly one ACK outcome; easy to leak `Unacked` if omitted |
| `NONE` | Broker treats delivery as ACKed on dispatch (RabbitMQ auto-ack) | Messages can be lost from the queue even if the handler fails |

In our example, `paymentsListenerFactory` specifies:

```java
factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
factory.setDefaultRequeueRejected(false);
```

If `onPayment()` throws a regular exception, the container rejects/nacks with `requeue=false`; since the queue has a DLX, the broker routes it to `demo.payments.dlq`. **If the queue lacks a DLX**, the message may be dropped. Disabling requeue avoids hot retry loops, though it is inappropriate if errors are transient—classify errors and apply bounded retries with backoff.

With `auditListenerFactory`, the listener receives `Channel` and `delivery tag`. ACK **after a successful write**, or call `basicReject(tag, false)` on invalid payloads. Acking on the wrong channel or double-acking causes `PRECONDITION_FAILED - unknown delivery tag`.

**Manual ACK is not automatically rescued by Spring on business exceptions:** if a handler throws without ACKing/NACKing, verify container/framework behavior and ensure deliveries never stay stranded in `Unacked`. Explicitly cover success, transient failure, permanent failure, and closed-connection paths.

## 11. Dedicated Retries for One Listener Group

When a listener faces transient errors, attach a retry **advice chain** to a specific factory instead of enabling the same policy across every endpoint. For instance, allowing the payment factory up to three attempts **in-application** before rejecting:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

// After configurer.configure(factory, connectionFactory):
factory.setAdviceChain(
    RetryInterceptorBuilder.stateless()
        .maxAttempts(3)
        .backOffOptions(1_000L, 2.0, 5_000L)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build()
);
```

Place this inside the `paymentsListenerFactory` bean if implementing retries this way. `maxAttempts(3)` **includes the initial attempt**—not three extra retries. Once exhausted, `RejectAndDontRequeueRecoverer` rejects the delivery, and with the DLX from Section 6, the message moves to the DLQ.

If Spring Boot also sets `spring.rabbitmq.listener.simple.retry.enabled=true`, `configurer.configure(...)` may have already installed retry advice. **Do not stack two retry mechanisms** without intentionally calculating total attempts. Configure retries in one place with clear ownership, measure backoff times, and cap attempts so other messages are not starved.

In production systems:

- **Consumer-side retry** fits short transient errors with modest backoff.
- **Delayed retry queues / TTL + DLX** fit longer delays without holding worker threads.
- **DLQs** hold failed messages for inspection or controlled replay.
- **Idempotency** remains mandatory because side effects may succeed while the ACK fails.

Listener retry is **not** the same as publisher confirms or `RabbitTemplate` retries; they protect different failure points.

## 12. Comparing Configuration via application.yml vs. Annotations

Multiple factories are not always necessary. Pick the simplest option that addresses the actual variance:

| Requirement | Option to Consider |
|---|---|
| All listeners share ACK, retry, and concurrency | Single default `rabbitListenerContainerFactory` configured via `spring.rabbitmq.listener.simple.*` |
| One listener only differs in consumer count | `@RabbitListener(concurrency = "2-4")` |
| One listener needs manual ACK | `@RabbitListener(ackMode = "MANUAL")` or dedicated factory |
| A group needs distinct prefetch and retry policy | Dedicated factory referenced via `containerFactory` on each endpoint |
| Need to stop/start multiple listeners together | Use `group` and manage the container collection |
| Need a listener disabled at startup | `autoStartup = "false"`, then start by ID |
| Need to alter multiple properties at runtime | Look up the container via `RabbitListenerEndpointRegistry` and corresponding APIs, or perform controlled restarts |

**Rule of thumb:** factories **reuse configuration**, while groups **reuse operational actions**. Naming a factory and a group identically can confuse readers; use clear names like `paymentsListenerFactory` and `payment-listeners`.

## 13. Hands-On Lab: Running Two AUTO Groups and One MANUAL Group

### Step 1 — Start Local RabbitMQ

```bash
docker run -d --name rabbitmq-spring-listeners-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Open RabbitMQ Management at `http://localhost:15672`. Local brokers default to `guest/guest`. If RabbitMQ is already running on 5672/15672, reuse it or adjust port mappings.

### Step 2 — Create the Spring Boot Project

Use **Spring Boot 3.5, Java 17+** with `spring-boot-starter-amqp`. Add `application.yml` from Section 4 and the three Java classes `RabbitListenerFactories`, `MessagingTopology`, and `BusinessListeners`. Keep them under package `example.messaging`, ensuring the `@SpringBootApplication` main class sits in the same or parent package for component scanning.

Start the app. With default `RabbitAdmin` and sufficient account permissions, topology beans are declared when the first connection opens. Verify the exchanges and six queues in Management UI.

### Step 3 — Send Messages Using RabbitTemplate

Create a lab-only `ApplicationRunner`:

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("listener-lab")
public class SampleMessageSender implements ApplicationRunner {
    private final RabbitTemplate template;

    public SampleMessageSender(RabbitTemplate template) {
        this.template = template;
    }

    @Override
    public void run(ApplicationArguments args) {
        template.convertAndSend("demo.events", "payments.created", "payment-101");
        template.convertAndSend("demo.events", "payments.created",
                "INVALID:missing-currency");
        template.convertAndSend("demo.events", "notifications.send",
                "notify-customer-101");
        template.convertAndSend("demo.events", "audit.recorded", "audit-101");
        template.convertAndSend("demo.events", "audit.recorded", "INVALID:");
    }
}
```

Run with profile `listener-lab` to send sample messages. Ensure topology exists before sending (via admin or provisioning). This is a minimal lab sender; production requires publisher confirms, mandatory returns, and proper retry flows.

### Step 4 — Observe Results

| Message | Listener | Expected Result |
|---|---|---|
| `payment-101` | `payments-main` | Handler completes; container ACKs |
| `INVALID:missing-currency` | `payments-main` | Handler throws; `requeue=false`; routed to `demo.payments.dlq` |
| `notify-customer-101` | `notifications-main` | Handler succeeds |
| `audit-101` | `audit-main` | Handler calls `basicAck` after write |
| `INVALID:` | `audit-main` | Handler calls `basicReject(false)`; routed to `demo.audit.dlq` |

Inspect consumer counts per queue, `Ready`/`Unacked` columns, and messages in the DLQs. Next, try invoking `stopOneListener()` or `pausePayments()` from a protected internal control path; send additional payment messages, observe backlog rising with zero active consumers, then call `startOneListener()`/`resumePayments()` to resume processing.

**Bonus step:** Add a new `@RabbitListener` sharing `group="payment-listeners"` on a different queue; verify `pausePayments()` stops both. Provision the new queue and route before running. Changing `group` without changing `containerFactory` **does not alter** concurrency or ACK settings.

## 14. Monitoring and Managing Load per Listener Group

When separating groups, track metrics across broker, application, and business layers:

| Metric | Source | What to Watch For |
|---|---|---|
| Queue `messages_ready` | RabbitMQ | Backlog growing continuously despite active consumers |
| Queue `messages_unacknowledged` | RabbitMQ | Excessive prefetch, slow handlers, or missing manual ACK |
| Consumer count | RabbitMQ | Actual consumers deviating from expected configuration |
| Listener duration / error count | Micrometer/Actuator or app metrics | Latency and errors broken down by listener ID/group |
| DLQ depth | RabbitMQ | Rising failures, schema mismatch, or broken dependency |
| CPU / heap / thread count | JVM & container | Concurrency exceeding compute capacity |
| Database / API latency | Downstream | Raising concurrency saturating dependencies |

For example, payments might have 4 consumers and prefetch 10 while the DB allows only 5 concurrent queries. `Unacked` can spike while effective throughput stalls. Tune concurrency, prefetch, and connection pools together—never a single knob in isolation.

**Never put dynamic order IDs or customer IDs into group names** used as metric labels; `group` should be a stable config name like `payment-listeners`. For Spring AMQP tracing/observation, record listener ID, queue, and error class with bounded cardinality.

## 15. Common Configuration Mistakes

| Symptom | Possible Cause | Verification / Fix |
|---|---|---|
| `No bean named 'paymentsListenerFactory'` | Typo in `containerFactory`, bean missed by component scan | Compare `@Bean` and `@RabbitListener` names |
| Listener receives no messages | Queue missing, wrong vhost/binding, or container not started | Check queue, routing key, consumer count, registry ID |
| Set `group` but ACK/prefetch didn't change | `group` only collects containers for management | Configure settings on the factory or annotation |
| Sent to exchange but only one of two handlers receives | Two consumers on one queue compete, not fan-out | Create separate queues and bindings per group |
| `Unknown listener ID` from registry | Wrong ID or annotation not registered | Inspect with `getListenerContainerIds()` |
| `concurrency="2-6"` errors on DMLC | DMLC only accepts integer `consumersPerQueue` | Pass an integer, or switch to SMLC |
| Message redelivered endlessly after exception | Default requeue or unbounded retry | Use `defaultRequeueRejected(false)` with DLX or bounded retry |
| Failed message vanishes after reject | Missing DLX or wrong binding to DLQ | Inspect queue arguments/policy, DLX, and bindings |
| Queue accumulates `Unacked` | High prefetch, hung handler, or missing manual ACK | Check tag/channel, timeouts, thread dumps, QoS |
| `PRECONDITION_FAILED - unknown delivery tag` | ACK/NACK on wrong channel or duplicate tag | ACK once on the exact delivery channel |
| Factory updated but running containers unchanged | Containers already created/started prior to mutation | Update containers via API or perform a controlled restart/deploy |
| Calling group does not stop listener | Wrong group name, no containers in group | Verify `@RabbitListener(group=...)` and collection bean |
| After deploy, listener starts then fails with `ACCESS_REFUSED` | Runtime user lacks queue read or admin lacks declare perms | Check per-vhost permissions and topology provisioning |
| Excessive threads/connections | Too many instances × concurrency × channels | Multiply consumers across all instances, not one JVM |
| SMLC stays slow despite higher prefetch | Prefetch does not increase worker threads | Review concurrency and downstream bottlenecks |

## 16. Self-Check Questions

1. When does `RabbitListenerContainerFactory` create a container, and how does it differ from `MessageListenerContainer`?
2. How do `containerFactory` and `group` on `@RabbitListener` differ in purpose?
3. Why might two listeners sharing `group="payment-listeners"` have different prefetch counts?
4. With SMLC, what does `concurrency="2-6"` mean? Why shouldn't you use that same string for DMLC?
5. With 4 consumers and prefetch 10, approximately how many outstanding deliveries can exist at most?
6. Is Spring AMQP's `AcknowledgeMode.AUTO` equivalent to RabbitMQ Java Client `autoAck=true`?
7. With `defaultRequeueRejected(false)` and no DLX configured, what can happen to a failing message?
8. Why do two listeners reading the same queue not behave like two groups each receiving copies?
9. How do you stop only the listener with ID `payments-main` without stopping other listeners?
10. To change retry/prefetch for the entire payment group without affecting notifications, should you change `group` or `paymentsListenerFactory`?
11. Why can automatic infinite immediate retries inside a callback overload RabbitMQ?
12. When upgrading to Spring Boot 4.x, what should you check regarding starters and configurer imports?

**Suggested answers:** (1) the factory creates configured containers for endpoints, while the container runs consumers at runtime; (2) factory provides config, group collects containers for lifecycle actions; (3) they may use different factories; (4) SMLC min/max 2–6, DMLC expects an integer for consumers/queue; (5) around 40; (6) no, AUTO means framework ACK after processing; (7) it can be dropped; (8) queues distribute via competing consumers—separate queues are needed for fan-out; (9) `RabbitListenerEndpointRegistry.getListenerContainer("payments-main").stop()`; (10) factory; (11) hot requeues create tight loops; (12) `spring-boot-starter-amqp`/`spring-boot-starter-rabbitmq` and configurer package names.

## 17. Takeaway

- `RabbitListenerContainerFactory` controls **how containers are built and configured**. You can define multiple factories for different workloads.
- `@RabbitListener(containerFactory="...")` picks the factory, `id` identifies the container, and `group` collects containers for lifecycle operations.
- `RabbitListenerEndpointRegistry` looks up containers by ID; `group` creates a collection bean in the Spring ApplicationContext.
- SMLC uses `concurrentConsumers/maxConcurrentConsumers`; DMLC uses `consumersPerQueue`. Choose based on workload traits and benchmarks.
- Prefetch caps unacked deliveries per consumer; concurrency caps parallel listener execution.
- Spring's `AcknowledgeMode.AUTO` **ACKs after successful processing**; `MANUAL` requires accurate ACK/NACK, and `NONE` maps to broker auto-ack.
- Retries need limits and backoff, coordinated with DLX/DLQ and idempotency. Do not use `group` as a retry, routing, or broker consumer-group mechanism.
- Verify queues, bindings, consumer counts, `Ready/Unacked`, and DLQs after deployment, even when the application starts cleanly.

## References

- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): default bean, `containerFactory`, `concurrency`, and `ackMode`.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry`, listener `id`, `group`, and stopping containers.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC/DMLC differences and threading models.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, concurrency, ACK, requeue, threading, and other attributes.
- [Spring AMQP — Resilience](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry, `AmqpRejectAndDontRequeueException`, and DLX.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): starter, configurer, and Spring AMQP autoconfiguration in Boot 3.5.
- [Spring Boot 4.x — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starter and configurer packages in Boot 4.x.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK semantics and redelivery.
