# `@JmsListener` and `DefaultJmsListenerContainerFactory`

> **Chapter:** Spring JMS  
> **Context:** Apache ActiveMQ Classic and Artemis in Java/Spring applications. This lesson focuses strictly on the registration, configuration, and operation of **listener containers** managed by Spring. The main examples use **Spring Boot 3.x / Spring Framework 6 / `jakarta.jms`** with an **Artemis** broker; the end of the lesson outlines compatibility boundaries when using **ActiveMQ Classic**.

A plain JMS program typically creates `Connection`, `Session`, and `MessageConsumer` manually, calls `setMessageListener()`, and manages open/close lifecycles itself. With Spring JMS, we write:

```java
@JmsListener(destination = "orders.in", containerFactory = "ordersListenerFactory")
public void receive(String payload) {
    orderService.process(payload);
}
```

However, **the annotation does not directly open a TCP connection or set up transactions**. Spring reads the `@JmsListener` metadata, creates an endpoint, and uses a `JmsListenerContainerFactory` to build a **MessageListenerContainer**. The container owns the consumer, session, threads, lifecycle, and commit/rollback behavior per its configuration. Therefore, to know whether a message will be redelivered when the handler fails, you must inspect the **factory and transaction configuration**, not just the annotated method.

## 1. How `@JmsListener` Becomes an Active Consumer

```mermaid
flowchart TD
    A["Bean with @JmsListener"] --> B["@EnableJms + annotation processor"]
    B --> E["JmsListenerEndpoint<br/>id, destination, selector, handler"]
    E --> F["JmsListenerContainerFactory<br/>selected via containerFactory"]
    F --> C["DefaultMessageListenerContainer"]
    CF["jakarta.jms.ConnectionFactory<br/>Artemis / Classic-compatible"] --> C
    C --> S["JMS Connection / Session / Consumer<br/>managed by Spring"]
    S <--> Q["Broker queue / subscription"]
    S --> H["Adapter converts JMS message<br/>into method arguments"]
    H --> M["@JmsListener(payload) method"]
    M --> T["Container: commit / rollback / error handling"]
```

In the example, `ordersListenerFactory` is the **factory bean name**; it is neither the queue nor the consumer bean. `DefaultJmsListenerContainerFactory` is the configuration/builder; the container built from that factory for each endpoint is what actually runs.

### 1.1. Responsibilities of Each Layer

| Component | Responsibility | What it does NOT do |
|---|---|---|
| `@EnableJms` | Activates infrastructure for processing listener annotations. | Does not create queues or broker servers. |
| `@JmsListener` | Declares endpoint metadata: destination, id, selector, concurrency, factory, etc. | Does not decide ack/rollback on its own when code throws an exception. |
| `DefaultJmsListenerContainerFactory` | Configures how `DefaultMessageListenerContainer` is built: connection factory, consumer count, transactions, error handler, recovery… | Not a running consumer or message store. |
| `DefaultMessageListenerContainer` | Manages session/consumer, receives messages, invokes handler, handles errors and lifecycle. | Does not automatically make non-JMS database operations atomic with JMS. |
| `JmsListenerEndpointRegistry` | Looks up containers by listener id to start/stop them at runtime. | Does not change broker routing or retention. |
| `JmsTemplate` | Imperative JMS send/receive operations from application code. | Not the asynchronous receive mechanism behind `@JmsListener`. |

### 1.2. What Happens at Application Startup?

1. Spring creates configuration beans and scans Spring-managed beans for `@JmsListener`.
2. Creates a corresponding endpoint; resolves the factory via `containerFactory`. If omitted, Spring looks for a default bean typically named **`jmsListenerContainerFactory`**.
3. The factory creates a `DefaultMessageListenerContainer` and applies its configuration.
4. The container registers with the registry/lifecycle; when auto-started, it sets up consumers and starts the provider receive loop.
5. Incoming JMS messages are converted by the adapter to match the handler's parameters; completion or errors flow through the container's transaction and error-handling logic.

**Never attach `@JmsListener` to an object instantiated manually with `new` expecting Spring to scan it.** The method must live on a Spring-managed bean; calling the method directly within Java code is also not a JMS receive.

## 2. `@JmsListener`: Choosing the Right Destination, ID, and Factory

A queue-receiving endpoint is defined as follows:

```java
@Component
public class OrderListener {
    @JmsListener(
        id = "ordersConsumer",
        destination = "orders.in",
        containerFactory = "ordersListenerFactory")
    public void onOrder(String payload) {
        // Spring converts JMS TextMessage to String via the configured converter.
        System.out.println("Received " + payload);
    }
}
```

- **`id`** is the logical name of the *listener container* in the registry. Using a stable name helps operators start/stop the exact endpoint.
- **`destination`** is the JMS destination name. In this example it is the queue `orders.in`, not a method or bean name.
- **`containerFactory`** is the bean name of the configured factory. If omitted, the annotation uses the default factory; do not assume custom settings on another bean name will apply.
- **`String payload`** is converted by Spring from a `TextMessage` using the standard message converter. JSON payloads do not automatically deserialize into POJOs without a matching converter configured.

### 2.1. Selectors vs. Filtering Inside the Handler

```java
@JmsListener(
    id = "priorityOrders",
    destination = "orders.in",
    containerFactory = "ordersListenerFactory",
    selector = "priorityType = 'HIGH'")
public void highPriorityOnly(String payload) {
    processHighPriority(payload);
}
```

`processHighPriority` is an illustrative business method. Selectors use **JMS selector syntax over message properties**, not JSON body parsing. The producer must attach the property, for example:

```java
jmsTemplate.convertAndSend("orders.in", "order-203", message -> {
    message.setStringProperty("priorityType", "HIGH");
    return message;
});
```

If two listeners consume from **the same queue**, they can compete for messages matching the selector. A selector does not turn a queue into a fan-out topic; design separate subscription queues if each service must receive an independent copy.

### 2.2. Overriding Concurrency for One Endpoint

```java
@JmsListener(
    id = "bulkOrders",
    destination = "orders.in",
    containerFactory = "ordersListenerFactory",
    concurrency = "1-3")
public void processBulk(String payload) {
    processOrder(payload);
}
```

The string `"1-3"` bounds concurrency for **this endpoint** on a supporting container, overriding the factory's default. Do not deploy `ordersConsumer`, `priorityOrders`, and `bulkOrders` simultaneously in one lab expecting all three to receive every message: reading the same queue turns them into competing consumers and makes results harder to verify.

### 2.3. Method Parameters and Conversion

Spring can map `TextMessage` to `String`, inject `@Payload`, and expose JMS headers/properties as Spring Message headers. For example:

```java
@JmsListener(destination = "orders.in",
             containerFactory = "ordersListenerFactory")
public void receive(
        @Payload String payload,
        @Header(name = JmsHeaders.MESSAGE_ID, required = false)
        String jmsMessageId) {
    log.info("id={} payload={}", jmsMessageId, payload);
}
```

The corresponding imports are `org.springframework.messaging.handler.annotation.Payload`, `org.springframework.messaging.handler.annotation.Header`, and `org.springframework.jms.support.JmsHeaders`. For custom POJOs and JSON, you must configure an appropriate `MessageConverter` (typically a JSON converter), data/metadata types, and an error strategy for conversion failures. **Conversion errors occur before the handler method is invoked**, yet still count as a failure of the listener delivery; session transaction/exception settings determine redelivery.

## 3. `DefaultJmsListenerContainerFactory`: A Configuration Bean, Not the Listener

Direct declaration example:

```java
@Configuration
@EnableJms
public class ListenerConfiguration {
    @Bean("ordersListenerFactory")
    public DefaultJmsListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setPubSubDomain(false);          // Queue, not Topic.
        factory.setConcurrency("2-4");         // 2 core, max 4 consumers.
        factory.setSessionTransacted(true);    // Local JMS transaction.
        factory.setReceiveTimeout(1000L);      // Poll timeout, milliseconds.
        factory.setRecoveryInterval(5000L);    // Recovery delay after failure.
        factory.setErrorHandler(error ->
                LoggerFactory.getLogger(ListenerConfiguration.class)
                        .error("JMS listener failure", error));
        return factory;
    }
}
```

Add the imports `jakarta.jms.ConnectionFactory`, `org.springframework.context.annotation.Bean`, `org.springframework.context.annotation.Configuration`, `org.springframework.jms.annotation.EnableJms`, `org.springframework.jms.config.DefaultJmsListenerContainerFactory`, and `org.slf4j.LoggerFactory`. This is **plain Spring JMS Java configuration**; Section 6 provides a complete runnable Spring Boot 3 project.

**Understand each property's mechanics before changing it:**

| Setting | Meaning | Common Pitfall / Limitation |
|---|---|---|
| `setConnectionFactory(...)` | Selects the Jakarta JMS provider to create connections. | A Classic factory using `javax.jms` cannot be wired into Spring JMS 6 `jakarta.jms`. |
| `setPubSubDomain(false)` | Consumes in the **queue** domain. | Does not turn an Artemis address with the wrong routing type into a valid queue. |
| `setConcurrency("2-4")` | Minimum and maximum concurrent consumers; container can scale up/down under load. | Does not guarantee completion order across multiple consumers. |
| `setSessionTransacted(true)` | Container uses JMS session transactions for receive/ack. | Does **not** create a distributed transaction with a database or HTTP call. |
| `setReceiveTimeout(1000L)` | Wait time of the receive loop when no message is available. | Not a timeout on business code inside the listener method. |
| `setRecoveryInterval(5000L)` | Delay before the container attempts recovery after setup/connection failure. | Not the per-message redelivery delay on the broker. |
| `setErrorHandler(...)` | Receives exceptions reported from listener/container execution for logging/alerting. | **Not** where you decide rollback or commit; never swallow exceptions thinking the handler takes over. |

`setConcurrency` and `setReceiveTimeout` govern how `DefaultMessageListenerContainer` organizes its **receive loop**; they do not spawn a new thread per message. A single consumer/session processes sequentially; parallel execution requires multiple independent consumers/sessions.

## 4. Ack, Transactions, and Exceptions: Who Decides Redelivery?

Suppose the container receives message M, converts its body to `String`, and calls `onOrder`. Distinguish three outcomes:

```mermaid
sequenceDiagram
    participant B as Broker queue
    participant C as DefaultMessageListenerContainer
    participant H as @JmsListener handler
    participant DB as Business system
    B-->>C: deliver M
    C->>H: onOrder(payload)
    alt Business processing succeeds
        H->>DB: update business state
        DB-->>H: OK
        H-->>C: return
        C->>B: JMS session.commit()
    else RuntimeException from handler
        H-->>C: throw exception
        C->>B: JMS session.rollback()
        Note over B,C: Message may redeliver<br/>per broker policy
    else JMS transport/commit failure
        C-->>B: commit/receive outcome uncertain
        Note over C,B: Connection recovery;<br/>delivery outcome may be UNKNOWN
    end
```

With **`setSessionTransacted(true)`**, the container manages a **local JMS transaction** around message reception. Normally, when the handler returns, the container commits; when the handler throws an exception, the container rolls back (if the session is still alive). Application code **must not call `message.acknowledge()`, `session.commit()`, or `session.rollback()`**.

### 4.1. Three Handler Patterns and Their Consequences

```java
@JmsListener(destination = "orders.in",
             containerFactory = "ordersListenerFactory")
public void dangerous(String payload) {
    try {
        updateOrder(payload);
    } catch (RemoteServiceUnavailable error) {
        log.error("Business error", error);
        // WRONG if retry is required: normal return => container commits.
    }
}
```

`updateOrder` and `RemoteServiceUnavailable` are illustrative business placeholders. When you want the broker to retry transient errors, the handler must **let the exception propagate out of the method** or signal failure to the transaction manager; merely logging and returning is not enough.

```java
@JmsListener(destination = "orders.in",
             containerFactory = "ordersListenerFactory")
public void retryable(String payload) {
    updateOrder(payload); // Throws RuntimeException on transient failure.
    // Only on normal return does the container proceed to JMS commit.
}
```

For **permanent** payload failures, avoid infinite retries. You can explicitly send a **rejection record** to a quarantine queue within the same local JMS transaction and let the handler complete, or roll back and let the broker's **max delivery attempts + DLQ policy** handle it. Choose one model cleanly: sending a rejection in a separate transaction while also rolling back the original message can produce duplicate error records.

### 4.2. `ErrorHandler` Is Not a Per-Message Retry Mechanism

`factory.setErrorHandler(...)` receives the `Throwable` reported by the container for logging/alerting. **`ErrorHandler` does not fix payloads, move messages to a DLQ, or increment `JMSXDeliveryCount`.** Retry/redelivery behavior stems from:

1. The listener container's session/transaction/ack mode.
2. Whether the handler succeeds, throws an exception, or fails during message conversion.
3. The provider/broker's redelivery and DLQ policy.

If application code catches and **swallows the exception**, `ErrorHandler` may never see anything from that invocation. If `ErrorHandler` throws another exception, do not treat that as a portable way to force broker redelivery; manage exceptions properly at the handler/transaction boundary.

### 4.3. `@Transactional` on a Service Does Not Automatically Create XA

`setSessionTransacted(true)` applies only to the local JMS transaction inside the container. When the handler calls a database via a `@Transactional` service backed by `DataSourceTransactionManager`, the sequence can be:

```text
1. JMS session holds uncommitted message.
2. @Transactional service commits DB successfully.
3. Handler returns to DefaultMessageListenerContainer.
4. Container commits JMS => if connection drops here, outcome is unknown.
5. Broker may redeliver even though DB already wrote.
```

**Never claim "exactly once" just because both layers use transactions.** Across independent resources, you need a business idempotency key, unique constraint / inbox / outbox, or a coordinated transaction manager that truly supports all involved resources. If configuring an external transaction manager on the container, understand which resources it manages; do not stack conflicting strategies.

### 4.4. Why `@Async` Inside a Listener Breaks Ack Semantics

```java
@JmsListener(destination = "orders.in",
             containerFactory = "ordersListenerFactory")
public void unsafeAsync(String payload) {
    executor.submit(() -> updateOrder(payload));
    // Method returns immediately => container may commit before the task finishes.
}
```

If the process crashes after the method returns but before the submitted task completes, the JMS message may already be committed. Never offload work fire-and-forget expecting the JMS container to wait. Process synchronously inside the callback, or design an **explicit durable handoff** with the ack/commit boundary placed appropriately.

## 5. Concurrency, Lifecycle, and Recovery

### 5.1. One Queue with Multiple Consumers Is Not Fan-Out

With `setConcurrency("2-4")`, the container can create **multiple independent JMS consumers/sessions** on the same queue. The broker distributes messages across consumers according to dispatch/prefetch rules; each consumer does not receive the entire queue like a topic subscriber.

Consequences:

- Two messages can be processed concurrently and finish **out of send order**.
- Slow processing on one worker does not necessarily block other workers, provided downstream capacity suffices.
- When one consumer rolls back, another consumer may receive the next delivery.
- Prefetch/consumer windows can skew distribution; raising max concurrency does not guarantee linear throughput scaling.
- Concurrency limits should match database connection pools, downstream HTTP capacity, CPU, memory, and duplicate-handling readiness.

If business logic requires strict ordering per `orderId` or `accountId`, evaluate **message groups**, key-based partitioning, or business-level serialization; `concurrency="1-4"` does not preserve completion order.

### 5.2. Registry and Container Lifecycle

When the annotation sets `id="ordersConsumer"`, you can look up its container:

```java
@Component
public class ListenerAdmin {
    private final JmsListenerEndpointRegistry registry;

    public ListenerAdmin(JmsListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pause() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersConsumer");
        if (container == null) {
            throw new IllegalStateException("Listener id does not exist");
        }
        container.stop();
    }

    public void resume() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersConsumer");
        if (container == null) {
            throw new IllegalStateException("Listener id does not exist");
        }
        container.start();
    }
}
```

Import `org.springframework.jms.config.JmsListenerEndpointRegistry`, `org.springframework.jms.listener.MessageListenerContainer`, and `org.springframework.stereotype.Component`. Stopping the container **stops receiving further messages**; it does not purge the queue or move the backlog to a DLQ. When using stop/start in production, coordinate with readiness checks, shutdown timeouts, and safe handling of in-flight transactions.

### 5.3. Recovery Interval vs. Redelivery Delay

| Situation | Mechanism Involved | What to Configure |
|---|---|---|
| Broker restarts, TCP connection drops | `DefaultMessageListenerContainer` tries to recover connection/consumers per `recoveryInterval` or backoff. | Provider/client resources, retry interval, readiness, and alerts. |
| Handler throws business error, JMS transaction rolls back | Broker/client controls redelivery; delay and max attempts live in that policy. | `max-delivery-attempts`/`redelivery-delay` (Artemis) or Classic redelivery policy. |
| Message TTL expires before processing | Broker expiry policy. | TTL, expiry address/queue; unrelated to recovery interval. |
| Container stopped by operational command | `stop()` and Spring lifecycle. | Wait for running handlers; avoid closing resources abruptly from business threads. |

**`setRecoveryInterval(5000)` does not mean every poison message is retried every five seconds.** It governs **container/consumer recovery after connection or setup failures**, not broker message-redelivery policy.

### 5.4. Spring Boot Auto-Configured Factory vs. Custom Factory

In Spring Boot, when JMS libraries are on the classpath, Boot typically auto-creates `ConnectionFactory`, `JmsTemplate`, and the default listener factory from properties. When you declare your own `ordersListenerFactory` bean as in Section 3, **the options you set on that bean are the primary source of configuration**; do not assume all `spring.jms.listener.*` properties automatically apply to a custom bean.

If you want to inherit Boot's defaults and override only a few settings, inject Boot's `DefaultJmsListenerContainerFactoryConfigurer`:

```java
@Bean("ordersListenerFactory")
DefaultJmsListenerContainerFactory ordersListenerFactory(
        ConnectionFactory connectionFactory,
        DefaultJmsListenerContainerFactoryConfigurer configurer) {
    DefaultJmsListenerContainerFactory factory =
            new DefaultJmsListenerContainerFactory();
    configurer.configure(factory, connectionFactory);
    factory.setSessionTransacted(true);
    factory.setConcurrency("2-4");
    return factory;
}
```

Import `org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer`. **Pick one of the two approaches** (direct configuration or using the configurer) rather than defining two beans with the same name. When the application defines a custom transaction manager, verify which transaction manager the configurer attaches; never assume local JMS transactions and JTA share identical semantics.

## 6. Complete Lab: Spring Boot 3 + Artemis + `@JmsListener`

The goal is to **observe the container Spring creates from the factory, confirm successful deliveries commit, and confirm handler failures roll back and route to DLQ per broker policy**. We use Java 17, Maven, Spring Boot **3.3.5** (an illustrative version, not a claim of latest), and a **standalone Artemis broker** exposing a JMS/Core acceptor at `tcp://127.0.0.1:61616`.

The lab has three Java source files:

```text
src/main/java/lab/springjms/
  ListenerLabApplication.java
  OrdersListenerConfiguration.java
  OrdersListener.java
src/main/resources/
  application.yml
pom.xml
```

### 6.1. Preparing Topology on Artemis

In `<artemis-instance>/etc/broker.xml`, add `<address-setting>` under the **existing `<address-settings>`**:

```xml
<address-setting match="orders.in">
    <dead-letter-address>lab.DLA</dead-letter-address>
    <redelivery-delay>1000</redelivery-delay>
    <max-delivery-attempts>3</max-delivery-attempts>
</address-setting>
```

And add two addresses/queues **under the existing `<addresses>`**:

```xml
<address name="orders.in">
    <anycast>
        <queue name="orders.in" durable="true"/>
    </anycast>
</address>

<address name="lab.DLA">
    <anycast>
        <queue name="lab.DLQ" durable="true"/>
    </anycast>
</address>
```

These are **snippets**, not a complete `broker.xml`. Use dedicated lab names so you do not touch production queues; never duplicate existing address/queue definitions. Restart the lab broker according to your workflow and check the queue bindings:

| Address | Queue | Routing | Purpose |
|---|---|---|---|
| `orders.in` | `orders.in` | ANYCAST | Order-processing listener. |
| `lab.DLA` | `lab.DLQ` | ANYCAST | Holds messages exceeding delivery limits. |

`max-delivery-attempts=3` belongs to **Artemis broker policy**, not Spring's `setRecoveryInterval(5000)`. When the handler repeatedly rolls back, the broker decides when to move the message to `lab.DLA`. Without an actual queue bound to the dead-letter address, configuring `dead-letter-address` alone is insufficient to retain messages for operators.

### 6.2. Maven: Artemis Starter for Jakarta JMS

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.5</version>
        <relativePath/>
    </parent>

    <groupId>lab.springjms</groupId>
    <artifactId>listener-container-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-artemis</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Spring Boot manages dependency versions via its BOM. `spring-boot-starter-artemis` provides Spring JMS integration and the Artemis client matching the Boot branch; **do not simultaneously add Classic `activemq-client` using `javax.jms`** to this Jakarta example. If using a substantially different Artemis broker release, check client/broker and JDK compatibility before running.

### 6.3. `application.yml`

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61616
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}

logging:
  level:
    lab.springjms: INFO
    org.springframework.jms.listener: INFO
```

Set the `ARTEMIS_USER` and `ARTEMIS_PASSWORD` environment variables matching your authenticated lab broker. Never commit credentials into the repository. `mode: native` requires **a running broker** and does not start an embedded broker. If your broker uses TLS or a different acceptor/hostname, update the URI/properties and security configuration for your environment.

### 6.4. Application: Sample Producer Using `JmsTemplate`

`src/main/java/lab/springjms/ListenerLabApplication.java`:

```java
package lab.springjms;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.jms.core.JmsTemplate;

@SpringBootApplication
public class ListenerLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(ListenerLabApplication.class, args);
    }

    @Bean
    ApplicationRunner demoProducer(JmsTemplate jmsTemplate) {
        return args -> {
            if (!args.containsOption("send-demo")) {
                return;
            }
            // JMS producer sends PERSISTENT by default under standard JMS QoS.
            jmsTemplate.convertAndSend("orders.in", "OK:order-1001");
            jmsTemplate.convertAndSend("orders.in", "FAIL:order-1002");
            System.out.println("Sent two sample messages.");
        };
    }
}
```

Never spawn an infinite producer thread inside `ApplicationRunner`. For real data, always attach a business idempotency key; a producer retry can produce a distinct JMS message for the same business request. In this lab, the two payloads simply differentiate the success and failure branches.

### 6.5. Complete Factory Configuration

`src/main/java/lab/springjms/OrdersListenerConfiguration.java`:

```java
package lab.springjms;

import jakarta.jms.ConnectionFactory;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
@EnableJms
public class OrdersListenerConfiguration {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersListenerConfiguration.class);

    @Bean("ordersListenerFactory")
    public DefaultJmsListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        // Queue consumer using one local JMS transaction per delivery.
        factory.setPubSubDomain(false);
        factory.setSessionTransacted(true);

        // Minimum 2, scaling up to 4 concurrent consumers.
        factory.setConcurrency("2-4");

        // Poll/connection recovery, NOT redelivery delay.
        factory.setReceiveTimeout(1000L);
        factory.setRecoveryInterval(5000L);

        factory.setErrorHandler(error ->
                log.error("Error while processing JMS listener", error));
        return factory;
    }
}
```

Here we **do not use Boot's configurer** so learners can clearly see every applied property. In a real app sharing Boot default properties, you can choose the `DefaultJmsListenerContainerFactoryConfigurer` variant from Section 5.4; do not declare duplicate beans with the same name.

### 6.6. Success and Failure Handler

`src/main/java/lab/springjms/OrdersListener.java`:

```java
package lab.springjms;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersListener.class);

    @JmsListener(
        id = "ordersConsumer",
        destination = "orders.in",
        containerFactory = "ordersListenerFactory")
    public void handle(String payload) {
        log.info("Received {} on thread={}",
                payload, Thread.currentThread().getName());

        if (payload.startsWith("FAIL:")) {
            // Intentional: exception escapes the handler,
            // container rolls back the local JMS transaction.
            throw new IllegalStateException("Simulated transient failure");
        }
        if (!payload.startsWith("OK:")) {
            throw new IllegalArgumentException(
                    "Unsupported payload: " + payload);
        }
        // Simulates successful business logic. No real database/HTTP call yet.
        log.info("Processed {}", payload);
        // Normal return: container commits the local JMS transaction.
    }
}
```

This experiment **deliberately makes `FAIL:order-1002` fail every time** to observe redelivery/DLQ. It is not a complete permanent-error handling strategy; production systems must classify retryable vs. permanent errors, cap retries, and monitor DLQs for manual intervention or payload correction.

### 6.7. Running and Observing

Before running, confirm Artemis has `orders.in` and `lab.DLA::lab.DLQ`, the broker is running, consume/send permissions are granted, and credential environment variables are set. Run from the Maven directory:

```bash
mvn spring-boot:run "-Dspring-boot.run.arguments=--send-demo"
```

Spring Boot starts the container and `ApplicationRunner` sends both messages. With a clean source queue and no external consumers, the logs will resemble:

```text
Sent two sample messages.
Received OK:order-1001 on thread=...
Processed OK:order-1001
Received FAIL:order-1002 on thread=...
... Error while processing JMS listener ...
Received FAIL:order-1002 on thread=...
... Error while processing JMS listener ...
Received FAIL:order-1002 on thread=...
... Error while processing JMS listener ...
```

Do not expect the exact log line ordering shown above: the factory allows up to four consumers and deliveries may execute concurrently. Key results to verify:

| Message | Handler | Container | Broker |
|---|---|---|---|
| `OK:order-1001` | Returns normally. | Commits local JMS transaction. | Message no longer pending on source queue after commit. |
| `FAIL:order-1002` | Throws `IllegalStateException`. | Rolls back local JMS transaction while session is valid. | Redelivers per policy; once attempts are exhausted, moves from `orders.in` to `lab.DLA`. |

Inspect the Artemis console/management: source queue `orders.in`, DLQ `lab.DLQ` bound to address `lab.DLA`, delivery counts, and error logs. When the broker moves a message to the DLQ, the exact **FQQN** to query that queue is:

```text
lab.DLA::lab.DLQ
```

You can browse it with `JmsTemplate` in an appropriately authorized operational action, for example:

```java
jmsTemplate.browse("lab.DLA::lab.DLQ", (session, browser) -> {
    int count = 0;
    java.util.Enumeration<?> messages = browser.getEnumeration();
    while (messages.hasMoreElements()) {
        jakarta.jms.Message message =
                (jakarta.jms.Message) messages.nextElement();
        count++;
        System.out.println("Dead-letter id=" + message.getJMSMessageID());
    }
    System.out.println("DLQ count observed=" + count);
    return null;
});
```

This is a **snippet used where `JmsTemplate` is already injected**, not a standalone runnable class. JMS `QueueBrowser` does not consume/ack messages, but its enumeration is not an atomic snapshot when concurrent producers/consumers are active. In production, do not print sensitive payloads or blindly replay every dead-letter message.

### 6.8. Testing a Change to Prove the Role of Transactions

On an **isolated lab broker with a clean queue**, change:

```java
factory.setSessionTransacted(false);
```

Then re-run with the same payloads and observe failure behavior. **Do not expect handler exceptions to produce the same redelivery as the transacted configuration.** Specifically, with `DefaultMessageListenerContainer` in `AUTO_ACKNOWLEDGE`, the provider/container can acknowledge the message before listener execution, so a handler exception is not enough to trigger broker redelivery. That is why the main example **deliberately enables transactions**, instead of relying on default ack settings.

Use this modification only to learn the mechanics on test data. In production, never disable transactions to work around poison messages, as doing so risks losing unfinished business work.

## 7. Diagnosing Common `@JmsListener` Failures

| Symptom | First Place to Check | Cause / Fix |
|---|---|---|
| App runs, handler never invoked | `@EnableJms`, component scan, bean holding `@JmsListener`, and whether container is started | Annotation not processed, class is not a Spring bean, listener lacks auto-start, or queue has no matching messages. |
| Startup fails with "no bean named ordersListenerFactory" | `containerFactory` attribute and `@Bean` name. | Factory has a different name, is in an unscanned package, or failed creation. |
| Factory created but broker connection fails | `ConnectionFactory`, endpoint/port/TLS/credentials, broker readiness. | Do not confuse Artemis acceptors with Classic connectors; check container recovery logs. |
| Queue has messages but none processed | Destination name, consume permission, routing, selector, competing consumers. | `@JmsListener` does not create proper queue/server bindings if broker auto-create is disabled. |
| Handler throws exception but message is not redelivered | `sessionTransacted`, acknowledgment mode, and whether handler swallowed the exception | Enable transactions properly; never catch and return normally; check max attempts/DLQ. |
| Error log repeats endlessly | Bad payload, dependency outage, redelivery attempts. | Classify errors, use backoff, max attempts, DLQ; never loop indefinitely inside the method. |
| Increasing concurrency does not raise throughput | DB/HTTP downstream, prefetch, CPU, session/consumer count. | Adding workers does not help when downstream resources are already saturated. |
| After scaling 2–4 consumers, orders process out of order | Messages run concurrently. | Use message groups/partitioning or business locks; concurrency does not guarantee completion order. |
| Container reconnects yet messages stay pending | `recoveryInterval`, consumer count, broker authorization, transactions. | Connection recovery does not fix bad payloads or DLQ policies; check broker resource state too. |
| Message processed twice in DB | DB committed before JMS commit; or producer retried as a new JMS message. | Deduplicate by business key and persist side effects/idempotency atomically in the database. |
| `@Transactional` on service, JMS does not roll back with DB | DB transaction manager is separate from local JMS transaction. | Define system boundaries and coordination/idempotency; do not assume identical annotation names merge transactions. |

### 7.1. Minimum Metrics to Monitor

An application running Spring JMS listeners should export or collect:

- **Listener container state:** running/stopped, recovery count, active consumer count, current concurrency settings.
- **Broker queue:** pending, delivering/in-flight, enqueue/dequeue rates, consumer count, message age.
- **Handler:** throughput, p50/p95/p99 processing latency, exception classes, and business error codes.
- **Reliability:** rollbacks, redelivery count, DLQ depth, session commit failures/unknown outcomes.
- **Downstream:** connection-pool usage, HTTP timeouts, DB transaction duration, and duplicate business keys.

Never monitor only "is the Spring Boot app running": the container may be stuck in recovery, consumers may lack queue permissions, or handlers may hang on an HTTP call while the JVM stays alive.

## 8. Choosing ActiveMQ Classic Instead of Artemis

Spring JMS code at the `@JmsListener`, `DefaultJmsListenerContainerFactory`, and `JmsTemplate` level **stays largely the same conceptually**. What cannot be swapped casually are the **JMS API namespace and client provider**:

| Stack | App Namespace | Provider / Client | What Must Be Audited |
|---|---|---|---|
| **Spring Boot 3 / Spring Framework 6 + Artemis** | `jakarta.jms.*` | `spring-boot-starter-artemis` with Artemis Jakarta client. | Address/queue routing, acceptors, Artemis redelivery policy/expiry/DLQ. |
| **Spring Boot 3 / Spring Framework 6 + ActiveMQ Classic** | `jakarta.jms.*` | `spring-boot-starter-activemq` and Jakarta-compatible Classic client chosen by dependency management. | Broker/client compatibility, OpenWire URI, Classic redelivery policy, `activemq.xml`. |
| **Spring Boot 2 / Spring Framework 5 + ActiveMQ Classic 5.x** | `javax.jms.*` | Classic client on the `javax.jms` line. | Do not copy these package imports verbatim into Spring Framework 6. |

In particular, Classic's **`org.apache.activemq.ActiveMQConnectionFactory`** and Artemis's **`org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`** are **two completely different implementations** despite sharing the same short class name. A Classic `javax.jms.ConnectionFactory` client cannot be injected into a Spring JMS 6 factory expecting `jakarta.jms.ConnectionFactory`. Never work around this with arbitrary casts or imports; pick the matching dependency/provider generation.

For Spring Boot 3 with Classic, starter example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
```

And endpoint configuration:

```yaml
spring:
  activemq:
    broker-url: tcp://127.0.0.1:61616
    user: ${ACTIVEMQ_USER}
    password: ${ACTIVEMQ_PASSWORD}
```

Only **swap the starter and provider configuration** in a compatibility-verified project; never include both starters simultaneously as if they share one `ConnectionFactory`. In Classic, queue/topic configuration, KahaDB, flow control, and redelivery/DLQ belong to the Classic ecosystem; never paste Artemis `address-settings` elements into `activemq.xml`.

## 9. Production Decisions to Finalize

### 9.1. One Factory or Multiple Factories?

A single shared factory works well when endpoints share the same connection, transaction, concurrency, and error-handling requirements. Create **multiple named factories** when real differences exist:

| Endpoint | Characteristics | Suggested Factory |
|---|---|---|
| `orders.in` | Needs post-business ack and idempotency. | `ordersListenerFactory`: transacted, controlled concurrency. |
| `audit.events` | Needs sequential processing and stable latency. | `auditListenerFactory`: low concurrency, appropriate retry/DLQ. |
| `notifications.ephemeral` | Can drop transient errors and process fast. | Separate factory with explicitly approved ack/transaction rules. |

Do not create separate factories just for pretty names; every factory increases the configuration surface that must be tested. Conversely, one shared transacted factory with `concurrency="2-20"` across all workloads can cause ordering bugs and downstream overload.

### 9.2. Anti-Patterns to Avoid

```java
@JmsListener(destination = "orders.in")
public void handler(String payload) {
    try {
        writeDatabase(payload);
    } catch (Exception problem) {
        log.error("Failed", problem);
        // Swallowing the error and returning => container may commit the message.
    }
}
```

Never have a `@JmsListener` spawn background work and return before that work finishes. Never manually call `Session.commit()` on a container-owned session. Never set `max-delivery-attempts` to infinite just to keep poison messages in the source queue; design a DLQ and triage workflow.

### 9.3. When Using Topics and Durable Subscriptions

`factory.setPubSubDomain(true)` switches **the container's JMS destination domain to topic**; it does not create durable subscriptions, set subscription/client IDs, or make all consumers receive offline backlogs. For durable topics, explicitly design `clientId`, `subscription`, durable/shared subscriptions, and corresponding provider/broker settings; high concurrency on a durable subscription carries JMS/provider-specific constraints. Never copy `setConcurrency("2-4")` from a queue onto a durable topic without testing it.

## 10. Scenario-Based Self-Check

**1.** An annotation has only `@JmsListener(destination="orders.in")`. Will `ordersListenerFactory` be used automatically?

**No.** Without `containerFactory`, Spring uses the default factory name (typically `jmsListenerContainerFactory`). Name the default bean accordingly or specify `containerFactory="ordersListenerFactory"`.

**2.** A handler calls a REST API, fails, logs the error, and returns. In a factory with `sessionTransacted=true`, will the broker redeliver the message?

**Not necessarily, and usually no.** The container sees the method finish normally and may commit the JMS transaction. You must throw an exception or establish explicit failure handling.

**3.** `recoveryInterval=5000` is configured. Does that mean a rolled-back message is redelivered after 5 seconds?

**No.** That is the container's recovery interval for connection/setup failures. Per-message delay belongs to the broker/client redelivery policy.

**4.** `@JmsListener(concurrency="2-4")` is placed on a queue. Do two consumers both receive every message?

**No.** They compete on the queue; a message is normally delivered to one consumer at a time, though it may be redelivered if uncommitted/unacked.

**5.** A Spring handler calls a `@Transactional` service that commits to the DB, then the container's JMS commit fails. Can it reprocess without checking DB state?

**No.** DB commit and JMS commit are separate boundaries unless coordinated by a distributed transaction. Use an idempotency key and reconciliation; never assume a commit failure means no side effect occurred.

**6.** Spring Boot 3 uses `jakarta.jms`, while the classpath has a legacy Classic `javax.jms` client. Can you fix it by importing both?

**No.** The two API hierarchies are not type-compatible. Choose a Jakarta-compatible client and starter matching Spring JMS 6, or use the Spring Framework 5 / Boot 2 stack if `javax` is mandatory.

## 11. Key Takeaways

**`@JmsListener` declares *what the listener receives and which method handles it*; `DefaultJmsListenerContainerFactory` governs *how the container receives*.** When receiving messages, Spring manages connections/sessions/consumers, concurrency, transactions, errors, and lifecycle. For work queues needing retry, a core setup is **`setSessionTransacted(true)`**, letting transient errors escape the handler, configuring broker redelivery/DLQ policies, and enforcing business idempotency.

When deploying with ActiveMQ Classic or Artemis, always verify **the right Jakarta/Javax namespace, ConnectionFactory, queue/routing topology, and transaction boundaries**. A concise annotation does not produce reliability automatically; it shifts lifecycle management from manual code into a container whose configuration and behavior must still be verified.
