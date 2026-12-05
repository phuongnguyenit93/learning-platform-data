# Configuring Publisher Confirms on the Connection Factory

## 1. Lesson Objectives

In the **SPRING_AMQP** module, an application uses `RabbitTemplate` to emit events to a RabbitMQ exchange. The exchange routes messages according to routing keys and bindings into queues, and `@RabbitListener` receives and processes them asynchronously. The problem is: **returning from a send call without throwing an exception does not prove the broker has accepted responsibility for the message**.

RabbitMQ supports **publisher confirms** to tell the publisher that the broker has handled a publish at the protocol level. Spring AMQP exposes this mechanism to `RabbitTemplate` via **connection factory** configuration, specifically `CachingConnectionFactory`.

This lesson belongs to the **Confirms and Returns** chapter, focusing on **configuring publisher confirms on the connection factory**. Upon completion, you will be able to:

1. Distinguish **publisher confirm**, **publisher return**, and **consumer acknowledgement**.
2. Understand why confirms must be enabled on `CachingConnectionFactory` rather than only registering a callback on the template.
3. Configure `ConfirmType.CORRELATED` via Spring Boot `application.yml` or Java configuration.
4. Attach `CorrelationData` to each send and handle `ack` / `nack` asynchronously.
5. Combine confirms with returns and `mandatory` to detect messages that do not reach a destination queue.
6. Understand the limitations: mid-flight connection loss, duplicate messages from retries, durability, AMQP transactions, and production observability.

> **Core Principle:** A publisher confirm acknowledges **broker-side publish handling**, not that a consumer has finished business processing. If you need to know whether a message **was routed to any queue**, you must also use publisher returns or an appropriate routing check.

## 2. What Problem Do Publisher Confirms Solve?

Take an **Order Service** publishing an `order.created` event for a Billing Service to process:

```mermaid
sequenceDiagram
    participant P as Order Service
    participant T as RabbitTemplate
    participant R as RabbitMQ
    participant Q as billing.orders
    participant C as Billing @RabbitListener

    P->>T: convertAndSend(order.created)
    T->>R: basic.publish
    R->>Q: Route and accept message
    R-->>T: publisher basic.ack
    T-->>P: ConfirmCallback ack=true
    Q-->>C: Deliver message when consumer is ready
    C-->>R: consumer basic.ack
```

The diagram shows the happy path. In practice, **publisher confirms are asynchronous**: the callback can execute after `convertAndSend(...)` has already returned, and not necessarily in the same order as the publish calls.

### 2.1. Without Confirms, What Information Does the Publisher Lack?

Suppose the publisher writes data to the socket, but the broker encounters an error immediately afterward. `convertAndSend(...)` may return while the application still does not know for sure whether the broker received and processed the message. If the application has **no confirmation mechanism**, marking the event as "sent successfully" as soon as the method returns can be premature.

With publisher confirms, RabbitMQ enables **confirm mode on the AMQP channel** and responds with:

- `basic.ack`: the broker confirms the publish was processed per confirm semantics.
- `basic.nack`: the broker could not take responsibility for that publish in a corresponding error condition.

This is a **publisher acknowledgement**. It is not the `basic.ack` that a consumer sends after processing a message. The two acknowledgement types operate on two independent sides.

### 2.2. Confirm Does Not Automatically Mean a Queue Received the Message

Consider publishing to an exchange that **exists**, with a routing key that **matches no bindings**:

```text
Publisher --routingKey=order.unknown--> exchange orders.events
                                             |
                                             +-- no matching queue
                                             |
                                             +-- broker can still confirm ACK
```

RabbitMQ can confirm `ack=true` because the exchange ran routing and determined there were **no destination queues**. When `mandatory=false` and no suitable alternate exchange exists, an unroutable message may be dropped while a publisher looking only at confirms still sees `ack=true`.

Therefore, whenever a requirement states **the message must enter at least one queue**, enable **publisher returns** and `mandatory` alongside confirms.

## 3. Three Mechanisms Frequently Confused

| Mechanism | Notification direction | Question answered | What it does NOT assert |
|---|---|---|---|
| **Publisher confirm** | RabbitMQ → Publisher | Did the broker accept or decline responsibility for the publish? | Did the consumer complete business processing? |
| **Publisher return** | RabbitMQ → Publisher | Was a `mandatory` message returned because it could not be routed to a queue? | Was the message processed by a consumer? |
| **Consumer acknowledgement** | Consumer → RabbitMQ | Was the delivery to the consumer acked/nacked/rejected per its acknowledge mode? | Did the publisher receive a confirm? |

Never use the `ack` flag in a confirm callback to infer that `@RabbitListener` has executed. Likewise, a message may be confirmed **before** a consumer begins processing it.

### 3.1. Key Scenarios

| Publish state | Publisher confirm | Publisher return when `mandatory` + returns enabled | Interpretation |
|---|---|---|---|
| Exchange exists, binding matches queue, broker accepts publish | Usually `ack=true` | None | Broker confirmed publish processing and the message was routed. |
| Exchange exists, no destination queue, no alternate exchange | May be `ack=true` | **Present**, if fully configured | Broker processed an unroutable publish; confirm does not replace return. |
| Exchange does not exist | Channel closed by broker with error | **Not** a `NO_ROUTE` style return | Must handle channel exception; confirm status may fail or be unknown. |
| Connection lost before or during publish | May throw exception or receive no confirm | Not guaranteed | Publish state may be **unknown**; requires timeout and reconciliation. |
| Consumer receives message but fails processing | Earlier confirm can still be `ack=true` | Unrelated | Retries, requeues, dead-lettering, and consumer acks are consumer-side concerns. |

If an exchange has an **alternate exchange**, a message that misses primary bindings but routes successfully via the alternate exchange **will not necessarily be returned**. Returns only detect cases where a `mandatory` message cannot be routed to a suitable destination under broker rules.

## 4. At Which Layer Are Publisher Confirms Enabled?

In Spring AMQP, `RabbitTemplate` uses a **`ConnectionFactory`** to obtain AMQP connections/channels. In Spring Boot, the common factory is **`CachingConnectionFactory`**, which supports publisher confirms and returns.

```mermaid
flowchart TB
    CFG["Spring Boot application.yml<br/>publisher-confirm-type: correlated"] --> FACTORY["CachingConnectionFactory<br/>ConfirmType.CORRELATED"]
    FACTORY --> CHANNEL["Publisher Channel<br/>confirm mode"]
    T["RabbitTemplate<br/>CorrelationData + ConfirmCallback"] --> FACTORY
    CHANNEL --> BROKER[("RabbitMQ broker")]
    BROKER -->|"basic.ack / basic.nack"| CHANNEL
    CHANNEL -->|"CorrelationData → callback/future"| T
```

**Two parts must match:**

1. **Connection factory** is configured for publisher confirms, e.g., `setPublisherConfirmType(ConfirmType.CORRELATED)`.
2. **RabbitTemplate** registers a callback or passes `CorrelationData` to receive and correlate confirms with specific publishes.

If you only call `rabbitTemplate.setConfirmCallback(...)` while the factory **does not enable confirms**, the callback will have no confirms to handle. If the factory enables confirms without any callback or future being observed, the broker can still send confirmations, yet the application has no business logic to handle the results.

### 4.1. `ConfirmType` Modes

| Confirm type | Meaning | Typical usage |
|---|---|---|
| `NONE` | Disables publisher confirms on the factory. | Only when the application accepts not tracking broker confirmations. |
| `SIMPLE` | Supports waiting directly for confirms via channel-scoped operations. | Synchronous publish flows or small tests using `waitForConfirms` where supported by the API/version. |
| `CORRELATED` | Supports publisher confirms **correlated** to individual publishes. | Suitable for most Spring AMQP apps needing callbacks/futures and tracking in-flight messages. |

The examples in this lesson use **`CORRELATED`**, as it most cleanly supports observing the status of **each publish** without blocking the calling thread after every send.

Do not enable `ConfirmType.SIMPLE` and `ConfirmType.CORRELATED` simultaneously on the same factory; they are **mutually exclusive configuration choices**. The enum values map to `none`, `simple`, and `correlated` in Spring Boot properties.

## 5. Configuring via Spring Boot `application.yml`

### 5.1. Dependencies

A Spring Boot project uses `spring-boot-starter-amqp`. With Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Let the Spring Boot parent/BOM or Gradle dependency management pick compatible versions instead of pinning an arbitrary `spring-rabbit` version.

### 5.2. Enabling Correlated Confirms

In `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    publisher-confirm-type: correlated
```

The property **`spring.rabbitmq.publisher-confirm-type: correlated`** is the centerpiece of this lesson. With standard auto-configuration, Spring Boot creates a `CachingConnectionFactory` configured with this publisher confirm type, and `RabbitTemplate` uses that factory to publish.

If you only need **publisher confirms**, you can start with the configuration above. However, to know whether a message was **unroutable**, you need to combine it with returns.

### 5.3. Enabling Publisher Returns to Observe Routing

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These three properties serve distinct roles:

| Spring Boot property | Setting | Effect |
|---|---|---|
| `spring.rabbitmq.publisher-confirm-type` | `correlated` | Enables correlated confirms on the connection factory. |
| `spring.rabbitmq.publisher-returns` | `true` | Allows the connection factory to process publisher returns. |
| `spring.rabbitmq.template.mandatory` | `true` | Requests the broker to return unroutable messages when no matching destination queue exists. |

**Enabling `publisher-returns=true` alone is insufficient** if the template does not set `mandatory` (or a mandatory expression does not select that message). Likewise, `mandatory=true` does not replace enabling returns and registering a handler to observe the outcome.

Settings under `spring.rabbitmq.*` are applied by Boot when **Boot owns creating/configuring the corresponding beans**. If you manually instantiate `CachingConnectionFactory` and bypass Boot's configuration, those YAML properties will not automatically apply to your custom bean; see the direct configuration section next.

> `guest/guest` is only for local learning with RabbitMQ, where default policy typically restricts the guest account to loopback connections. Real environments must use dedicated accounts, secrets, and TLS per operational policy.

## 6. Direct Configuration on `CachingConnectionFactory`

When not using Boot auto-configuration or when explicit configuration is required, you can declare the factory directly:

```java
package com.example.confirms;

import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualFactoryConfiguration {

    @Bean
    CachingConnectionFactory connectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");

        factory.setUsername("guest");
        factory.setPassword("guest");
        factory.setVirtualHost("/");

        // Required for RabbitTemplate.ConfirmCallback and CorrelationData.
        factory.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);

        // Added when detecting unroutable messages is desired.
        factory.setPublisherReturns(true);

        return factory;
    }
}
```

This is an **alternative** to letting Spring Boot auto-create the connection factory. **Do not also register `ManualFactoryConfiguration`** in the Boot example from section 5 if you want Boot to manage the factory. An application-declared `ConnectionFactory` bean usually suppresses Boot's default bean.

If you configure the factory manually, you must configure **host, port, virtual host, credentials, SSL, timeouts, and heartbeat** appropriately for your environment. Do not manually instantiate a factory with `localhost` while expecting `spring.rabbitmq.host` in YAML to override that address.

### 6.1. Why Configure on the Factory Rather Than Only on the Template?

Publisher confirms operate at the **AMQP channel** level. For a channel to receive publisher acknowledgements, it must be put into confirm mode via RabbitMQ protocol commands. `CachingConnectionFactory` governs how channels are provisioned and enables this capability. `RabbitTemplate` provides the abstraction for publishing and dispatching callbacks using those properly configured channels.

Spring AMQP may need to hold a channel open long enough to receive pending confirms. Consequently, channel cache size and channel lifecycle also affect resource usage. In production, monitor channel open/close rates and confirm wait times to tune configuration rationally rather than blindly increasing cache sizes.

## 7. Attaching `CorrelationData` and Handling Confirms

### 7.1. Why Is Correlation Needed?

When a publisher sends multiple events concurrently, confirms arrive **asynchronously**. The application needs to know which message an `ack=true` callback belongs to so it can update that message's send status.

```text
Publish order-101  + CorrelationData("order-101/attempt-1")
Publish order-102  + CorrelationData("order-102/attempt-1")
Publish order-103  + CorrelationData("order-103/attempt-1")
                            |
                            v
                     RabbitMQ broker
                            |
             +--------------+--------------+
             |              |              |
            ACK            NACK            ACK
             |              |              |
        correlation      correlation     correlation
          order-103       order-102        order-101
```

Callback order does not necessarily match publish order. `CorrelationData` links each confirmation back to a specific send call.

**Use a unique ID for each publish attempt** (such as a UUID or business event ID + attempt ID). If an event is retried, keep the **business event ID** for business deduplication and use the **attempt ID** to distinguish individual publish attempts.

### 7.2. Registering Callbacks on `RabbitTemplate`

Example configuring a `RabbitTemplate` that uses the `ConnectionFactory` provided by Spring Boot or the application:

```java
package com.example.confirms;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfirmTemplateConfiguration {

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);

        // Required so unroutable messages can be returned.
        template.setMandatory(true);

        template.setConfirmCallback((correlationData, ack, cause) -> {
            String publishId = correlationData != null
                    ? correlationData.getId() : "(unknown)";

            if (ack) {
                System.out.printf(
                        "BROKER CONFIRM ACK: publishId=%s%n", publishId);
            } else {
                System.err.printf(
                        "BROKER CONFIRM NACK: publishId=%s cause=%s%n",
                        publishId, cause);
            }
        });

        template.setReturnsCallback(returned -> {
            // Do not log full body in systems holding sensitive data.
            System.err.printf(
                    "RETURN: exchange=%s routingKey=%s code=%d reason=%s%n",
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyCode(),
                    returned.getReplyText());
        });

        return template;
    }
}
```

In this example, the injected `ConnectionFactory` is the bean already configured with **publisher confirms/returns**. With the Spring Boot YAML from section 5, Boot builds a `CORRELATED` factory; this `RabbitTemplate` bean adds callbacks and `mandatory`.

**Do not register callbacks haphazardly across multiple components**: a `RabbitTemplate` supports one `ConfirmCallback` and one `ReturnsCallback` at a time. When multiple components need outcomes, build a single publish tracker/dispatcher to notify interested services.

### 7.3. Publisher Sending Messages with Correlation

```java
package com.example.confirms;

import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    public static final String EXCHANGE = "demo.confirm.events";

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String publish(String routingKey, String payload) {
        String publishId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(publishId);

        rabbitTemplate.convertAndSend(
                EXCHANGE, routingKey, payload, correlation);

        // This is a tracking ID; not yet a broker confirm outcome.
        return publishId;
    }
}
```

`convertAndSend(exchange, routingKey, payload, correlationData)` is a `RabbitTemplate` overload. The returned `publishId` lets the caller match against confirmation results, and is **not** a broker "business processing receipt".

`CorrelationData` holds correlation metadata on the publisher side; this ID itself **does not automatically become the AMQP `messageId`** or a business header inside the message. If the consumer also needs the event ID for idempotency, place it in `MessageProperties.messageId` or an explicit application header using a consistent convention.

### 7.4. How to Handle ack/nack When Receiving a Confirm

`ack=true` means the broker sent a confirmation for the publish on the confirm channel. Some messages can be **returned as unroutable** while still receiving an ACK. Therefore, never mark a message **ROUTED** solely from `ack=true`.

With `ack=false`, the broker or framework reports that the publish was not successfully confirmed. `cause` may include an error description, though **it is not always present**; do not build workflows assuming the error string is always populated.

A sample state model:

| Application state | When applied |
|---|---|
| `PENDING` | Publish requested, awaiting result. |
| `CONFIRMED` | Confirm ACK received and no routing return error observed per routing requirements. |
| `RETURNED` | Broker returned the message because no queue matched the `mandatory` publish. |
| `NACKED` | Publisher confirm NACK received. |
| `UNKNOWN` | Connection lost or timeout expired before a clear outcome arrived. |

This is a **suggested state model**, not an enum provided by Spring AMQP. If you persist send states in a database, perform updates idempotently and account for callbacks running on a different thread than the sending thread.

## 8. Complete Spring Boot Example: Valid and Invalid Routing Keys

This example uses **one direct exchange**, one queue, and one binding. It demonstrates two cases:

- Publishing `order.created`: a matching destination queue exists.
- Publishing `order.unknown`: the exchange exists, but **no binding matches**, so a publisher return can occur while the publisher confirm can still ACK.

### 8.1. Declaring the Topology

File `ConfirmTopology.java`:

```java
package com.example.confirms;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfirmTopology {

    public static final String EXCHANGE = "demo.confirm.events";
    public static final String QUEUE = "demo.confirm.orders";

    @Bean
    DirectExchange confirmExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue confirmQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding confirmBinding(
            @Qualifier("confirmQueue") Queue queue,
            @Qualifier("confirmExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created");
    }
}
```

The exchange, queue, and binding beans are declared on RabbitMQ by Spring AMQP's `RabbitAdmin` when a connection is established. Ensure the broker is running, the user has declare permissions, and `spring.rabbitmq.dynamic` is not disabled if relying on Boot's admin.

File `OrderConsumer.java`:

```java
package com.example.confirms;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = ConfirmTopology.QUEUE)
    public void handle(String payload) {
        System.out.println("CONSUMER RECEIVED: " + payload);
    }
}
```

The consumer is only used to observe the successful routing path. **The consumer logging output does not participate in the publisher confirm mechanism**.

### 8.2. Running a One-Shot Test on Startup

File `ConfirmApplication.java`:

```java
package com.example.confirms;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class ConfirmApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfirmApplication.class, args);
    }

    @Bean
    ApplicationRunner demo(OrderEventPublisher publisher) {
        return args -> {
            publisher.publish("order.created", "orderId=101");
            publisher.publish("order.unknown", "orderId=102");
        };
    }
}
```

To run, use `application.yml` from section 5.3 together with `ConfirmTemplateConfiguration`, and **do not** simultaneously enable `ManualFactoryConfiguration` from section 6.

If you do not have RabbitMQ running locally, you can spin up a local broker with Docker:

```bash
docker run -d --name rabbitmq-confirm-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Start Spring Boot with the Maven/Gradle wrapper:

```bash
./mvnw spring-boot:run
# Or:
./gradlew bootRun
```

Output **may** look similar to:

```text
CONSUMER RECEIVED: orderId=101
BROKER CONFIRM ACK: publishId=...
RETURN: exchange=demo.confirm.events routingKey=order.unknown code=312 reason=NO_ROUTE
BROKER CONFIRM ACK: publishId=...
```

**Do not rely on log ordering**: confirm, return, and consumer callbacks can execute on different threads. `NO_ROUTE` typically has reply code `312` in AMQP 0-9-1, though production logging should read it from `ReturnedMessage` rather than hard-coding it.

The key takeaway is that **the `order.unknown` message was RETURNED yet still received a CONFIRM ACK**. This clearly proves that enabling publisher confirms **does not replace** publisher returns.

### 8.3. Inspecting Results in RabbitMQ Management

Open the Management UI at `http://localhost:15672` (if port-mapped) and verify:

1. Exchange `demo.confirm.events` is `direct` and has binding key `order.created`.
2. Queue `demo.confirm.orders` exists and the listener has a registered consumer.
3. `order.created` was routed to the queue; `order.unknown` did not match this binding.
4. `Ready` message count may be 0 because the consumer already consumed the message.
5. Check publisher channel/connection counts, callback logs, and publish errors.

If the broker already has resources with the same name but different type/arguments, `RabbitAdmin` may report `PRECONDITION_FAILED`; use dedicated test resource names and never delete production queues just to make an example run.

## 9. Waiting for a Single Publish's Confirm via `CorrelationData.getFuture()`

Callbacks suit asynchronous publish flows, yet sometimes an application needs to wait for the **confirm outcome of a specific message** (e.g., in tests, operational tasks, or rare synchronous actions).

With `ConfirmType.CORRELATED`, `CorrelationData` exposes a future for the result:

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class ConfirmWaitExample {

    private final RabbitTemplate rabbitTemplate;

    public ConfirmWaitExample(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendAndWait(String exchange, String routingKey, String body)
            throws Exception {

        CorrelationData data =
                new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
                exchange, routingKey, body, data);

        CorrelationData.Confirm confirm =
                data.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Broker NACK: " + confirm.getReason());
        }

        // A return can also accompany a confirm ACK.
        if (data.getReturned() != null) {
            throw new IllegalStateException(
                    "Message unroutable: "
                    + data.getReturned().getReplyText());
        }
    }
}
```

**Requirements:** The factory must enable `CORRELATED`; to populate `ReturnedMessage`, returns/mandatory must be configured accordingly. The application must separately handle `TimeoutException`, `InterruptedException`, connection errors, and retry policies; the snippet above only illustrates success/failure semantics.

`getFuture().get(...)` completing successfully only indicates that **the future received a confirm**; it does not guarantee the destination queue has an active consumer or that a handler processed the message. Moreover, if connection is lost before a confirm arrives, **a timeout does not prove the message never reached the broker**. It is an **unknown** state that must be handled carefully.

### 9.1. Why Not Block After Every Publish?

If you send thousands of messages and wait for a confirm round-trip on every single one:

```text
send A → wait confirm A
send B → wait confirm B
send C → wait confirm C
...
```

Throughput can plummet because each publish is serialized by confirmation latency. Typical applications should send **multiple messages concurrently awaiting confirms** and handle results asynchronously with bounded pending capacity rather than blocking after every send.

However, do not retain **unbounded** pending correlation data: enforce timeouts, backpressure, and in-flight caps to avoid exhausting memory or overwhelming the broker.

## 10. `ConfirmType.SIMPLE` and Channel-Scoped Confirm Waits

Beyond `CORRELATED`, Spring AMQP provides `SIMPLE` mode when you need **channel-level** confirmation without correlated callbacks. Using `RabbitTemplate.invoke(...)` with a dedicated channel, you can publish and then call `waitForConfirmsOrDie(...)` inside that scope:

```java
// Example for a factory using ConfirmType.SIMPLE.
rabbitTemplate.invoke(operations -> {
    operations.convertAndSend(
            "demo.confirm.events", "order.created", "orderId=201");

    // Wait for publisher confirms on the channel held inside the invoke scope.
    operations.waitForConfirmsOrDie(10_000);
    return null;
});
```

`waitForConfirmsOrDie(...)` is **not** an arbitrary drop-in replacement for correlated confirms on a regular template. When using scoped operations, check the API and confirm mode of the **Spring AMQP version** in use. Choose `CORRELATED` for tracking individual publishes at the application level, especially with concurrent messaging.

Publisher confirms are **incompatible with transaction mode on the same AMQP channel**: a channel already in confirm mode cannot simultaneously become a transactional channel. Do not try to "increase reliability" by enabling both confirms and AMQP transactions on the same channel; choose the right delivery model instead.

## 11. Failure Scenarios and Practical Handling

### 11.1. Confirm ACK Accompanied by Return

`ack=true` paired with a `ReturnedMessage` or `ReturnsCallback` reporting `NO_ROUTE`. If the requirement is that the message must reach a queue, this is a **routing failure**, not a successful business publish.

Log the exchange, routing key, business event ID, publish attempt ID, reply code, and reason. Verify bindings and topology configuration before auto-retrying, because resending with the same routing key before fixing bindings only repeats the error.

### 11.2. Broker NACK

`ack=false`: mark the publish attempt failed and record the cause if available. Broker NACKs are rarer than unroutable returns; they can indicate an internal broker failure preventing message processing.

**Do not conclude** that every NACK is caused by a bad binding. For misrouting, the usual signal is a **return** (when mandatory) or silent drop (when not mandatory).

### 11.3. Publisher Loses Connection Before Confirm

When a connection closes while a publish is awaiting confirmation, the application may not know whether the broker accepted the message. Example:

```text
Publisher sends event-42 ----->
                               RabbitMQ may have received it
                        X      but connection dropped before ACK
Publisher sees no confirm
```

If you retry, the event may be published **twice**. If you do not retry, the event may never be sent. A safer strategy typically includes:

- Assigning a stable **business event ID** per event.
- Recording send state and confirm outcomes in a durable tracking mechanism when event loss is unacceptable.
- Retrying with **backoff and attempt limits**; classify `UNKNOWN` distinctly from `NACKED`.
- Designing **idempotent** consumers keyed by business ID to tolerate duplicate deliveries.
- When DB updates and event emission must align semantically, consider a **transactional outbox** where the publisher confirms after broker acceptance.

**Publisher confirms + retries do not equal end-to-end exactly-once.** They improve publish reliability, but do not eliminate duplicates on their own.

### 11.4. Publisher Confirm ACK, Yet Consumer Does Not Process

Possible causes include:

- The listener is not running; the queue still holds the message.
- The listener failed, causing requeueing or routing to a DLX.
- You are checking a different queue due to a mismatched virtual host or binding.
- The consumer has not acknowledged, or processed it without updating business state.

Inspect **queue depth, unacked messages, consumer count, dead-letter queues, and listener logs**. Publisher callbacks cannot replace these metrics.

### 11.5. Not Receiving Confirm Callbacks

Checklist:

1. Is `spring.rabbitmq.publisher-confirm-type` set to `correlated` (or is the factory configured directly with `ConfirmType.CORRELATED`)?
2. Is `RabbitTemplate` actually using **that exact factory**?
3. Was the callback registered before publishing?
4. Was a distinct `CorrelationData` created and passed to the matching `convertAndSend` overload?
5. Is the broker connected and did the publish actually run, or was an exception thrown before sending?
6. Did the connection/channel close while the confirm was pending?
7. If tracking futures, are timeouts and unknown states handled rather than waiting forever?

### 11.6. Not Receiving Publisher Returns

Verify the full trio:

```text
connectionFactory.publisherReturns = true
rabbitTemplate.mandatory = true
rabbitTemplate.setReturnsCallback(...)
```

Then verify the exchange **exists**, the routing key matches **no** queue, and the message is not routed via an alternate exchange. Publishing to a **non-existent exchange** is not a valid test for `NO_ROUTE` returns, because the broker raises a channel error instead.

## 12. Observability and Production Operations

For a critical publisher, consider tracking these metrics:

| Metric / log | Meaning |
|---|---|
| `publisher_confirm_ack_total` | Number of confirm ACKs received. |
| `publisher_confirm_nack_total` | Number of confirm NACKs received. |
| `publisher_return_total` | Number of mandatory messages returned as unroutable. |
| `publisher_confirm_timeout_total` | Number of attempts with no confirm within the tracking window. |
| `publisher_pending_confirms` | Number of publish attempts currently awaiting confirmation. |
| `publisher_confirm_latency` | Latency from publish to confirm arrival. |
| `publisher_connection_errors_total` | Number of connection/channel errors during publishing. |

These names are **metric naming suggestions**, not claims that Spring Boot/Spring AMQP exports those exact names automatically. Use Micrometer, a custom tracker, or your existing observability stack to standardize names and dimensions.

### 12.1. Structured Logging

A publish event log might contain:

```text
eventId=order-42
publishAttemptId=2c4b...
exchange=demo.confirm.events
routingKey=order.created
confirmStatus=ACK
returned=false
latencyMs=14
```

Avoid logging raw message bodies, credentials, or personal data. Because callbacks execute asynchronously, ensure the correlation tracker is thread-safe and state updates reconcile cleanly with your database or state machine.

### 12.2. Channel Cache and Performance

`CachingConnectionFactory` manages the channel cache. At high publish volumes, if channels open/close rapidly or pending confirms build a backlog, inspect:

- Open channel count in RabbitMQ Management.
- Pending confirms and confirm latency under real load.
- Channel cache size, checkout timeout, and publisher concurrency.
- Connection count, network latency, and broker processing/persistence throughput.

Publisher confirms carry tracking overhead, yet are usually much more practical than using AMQP transactions for every message. For higher throughput, allow a controlled number of in-flight messages and receive confirms asynchronously or in batches, while maintaining backpressure, timeouts, and resource limits.

## 13. Self-Check Exercises

### Question 1. Is Adding Only the Callback Enough?

An application has:

```java
rabbitTemplate.setConfirmCallback((data, ack, cause) -> {
    System.out.println("confirmed=" + ack);
});
```

However, the connection factory has not enabled publisher confirms. Will the callback behave as expected?

**Answer:** No. You must configure the matching publisher confirm type on the **connection factory**, such as `ConfirmType.CORRELATED`, before the template receives correlated confirms.

### Question 2. Does a Confirm ACK Guarantee the Consumer Processed It?

The publisher receives `ack=true`, while the consumer is shut down. Is this a contradiction?

**Answer:** No. The broker can accept a publish into a queue while no consumer is running. Publisher confirms and consumer acknowledgements are two independent mechanisms.

### Question 3. Can Confirm ACK Occur Without Any Matching Queue Binding?

A publisher sends to an existing exchange with a routing key that matches no queues, with `mandatory=false`. Can it receive `ack=true`?

**Answer:** Yes. The broker can confirm that it processed the publish even with no matching queue. To detect unroutable messages, use `mandatory` and returns with proper configuration.

### Question 4. Enabling `publisher-returns=true` with `mandatory=false`

The application expects a return callback for an invalid routing key. What is missing?

**Answer:** `mandatory=true` on `RabbitTemplate` (or a mandatory expression evaluating to true for the message). A `ReturnsCallback` must also be registered to observe the event.

### Question 5. Connection Lost Before Confirm

The publisher receives no confirm before timeout. Can it assert the broker never received the message?

**Answer:** No. The broker may have received it before the connection broke on the return trip. You must manage an **UNKNOWN** state, controlled retries, and idempotent consumers.

### Question 6. Is Reusing the Same `CorrelationData.id` for All Publishes Good?

**Answer:** No. Duplicate IDs make reconciling individual publish attempts difficult or unreliable. Use a unique ID per attempt and a stable business event ID for deduplication.

### Question 7. Can Confirm Mode and Transaction Mode Be Used Together on One Channel?

**Answer:** No. RabbitMQ does not allow the same channel to be in both publisher confirm mode and AMQP transaction mode simultaneously.

### Question 8. If Confirm ACK and RETURN Occur Together, Should It Be Marked Successful?

**Answer:** If the goal is **delivering the message to at least one queue**, no. The return indicates the publish was unroutable; the ACK only indicates the broker processed the publish. Handle the routing error instead of marking event emission complete.

## 14. References

- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): configuring `RabbitTemplate.ConfirmCallback`, `ReturnsCallback`, and `mandatory`.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, publisher confirms, and returns.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): `spring.rabbitmq.publisher-confirm-type`, `publisher-returns`, `template.mandatory`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between publisher confirm/consumer ack, ACK/NACK rules, and durability impact.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable cases, non-existent exchanges, and publisher returns.

## Key Takeaways

- **Enable publisher confirms on `CachingConnectionFactory`**, preferring `ConfirmType.CORRELATED` when asynchronous per-publish tracking is needed.
- In Spring Boot, set `spring.rabbitmq.publisher-confirm-type: correlated`; to detect unroutable messages, also set `publisher-returns: true` and `template.mandatory: true`.
- `RabbitTemplate.ConfirmCallback` receives **`CorrelationData`**, `ack`, and `cause`; `CorrelationData.getFuture()` lets you await confirmation of a specific publish.
- **A confirm ACK does not mean the message reached the right queue or was processed by a consumer**. An unroutable message can be ACKed while also being returned.
- Under timeouts, disconnects, or retries, publish status can be unknown; combine **correlation IDs, a publish tracker, idempotency, backoff, and monitoring**.
- End-to-end reliability further requires **durable topology, persistence, consumer acknowledgements, retries, dead-lettering, transactions/outbox, and operational observability**; no single confirm setting replaces all of those mechanisms.
