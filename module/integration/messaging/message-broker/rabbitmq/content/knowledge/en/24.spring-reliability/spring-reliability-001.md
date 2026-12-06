# Enabling Correlated Publisher Confirms and Tracking `CorrelationData`

## 1. Problem to Solve

Suppose `Order Service` sends an `OrderCreated` event through RabbitMQ for `Inventory Service` to process. A call to `rabbitTemplate.convertAndSend(...)` completing without throwing an exception is **not sufficient** to conclude that the broker has confirmed the message. The connection may drop after the application writes data to the socket, the broker may reject the publish, or the message may reach an exchange without matching any queue's binding.

**Publisher confirms** allow the broker to send an `ack` or `nack` response for publishes on which the confirm mechanism is enabled. With **correlated publisher confirms**, Spring AMQP associates the confirmation result with each publish attempt through a `CorrelationData` object. This allows the application to know which send attempt was confirmed by the broker, which was rejected, or which has not yet received a result.

This is the opening lesson of the **Reliability in Spring** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, where learners build asynchronous messaging systems with exchanges, queues, bindings, routing, and Java or Spring AMQP; while also practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

After this lesson, you will be able to:

1. Enable `publisher-confirm-type: correlated` in Spring Boot and distinguish it from `publisher-returns`.
2. Attach a dedicated `CorrelationData` to each `RabbitTemplate` publish, receiving results via `ConfirmCallback` or `CorrelationData.getFuture()`.
3. Distinguish between **broker confirm ACK**, **returned message**, and **consumer acknowledgement**.
4. Design the handling flow when the broker returns `nack`, cannot route the message, loses the connection, or has not yet delivered a confirm.
5. Choose a retry strategy, limit the number of publishes awaiting confirmation, and combine an outbox/idempotency when high reliability is required.

## 2. What Does a Publisher Confirm Actually Confirm?

A RabbitMQ send operation can pass through multiple milestones:

```mermaid
sequenceDiagram
    participant P as Order Service / RabbitTemplate
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer

    P->>B: basic.publish(exchange, routingKey, body)
    alt Matching binding exists
        B->>Q: Route message
        B-->>P: Publisher confirm ACK
        Q->>C: Delivery
        C-->>B: Consumer ACK after processing
    else No matching queue, mandatory=true
        B-->>P: basic.return (unroutable)
        B-->>P: Publisher confirm ACK
    end
```

The diagram shows the logical sequence; the exact timing of callback invocation in the application also depends on the client and listener. Different confirmations carry different meanings:

| Signal | Who emits it? | Meaning | What does it NOT prove? |
| --- | --- | --- | --- |
| Publisher **confirm ACK** | RabbitMQ broker sends to publisher. | The broker has handled the publish at the publisher confirms commitment level according to the exchange/queue type and relevant routing status. | That the consumer has received it, committed to the database, or completed processing. |
| Publisher **confirm NACK** | RabbitMQ broker sends to publisher. | The broker could not confirm that publish; the detailed cause may be incomplete. | That the message definitely has never affected any business operation. |
| **Return** (`basic.return`) | Broker sends back to publisher when `mandatory` is used and the message cannot be routed. | The publish reached the exchange, but there is no matching destination queue under the conditions where return applies. | The publish confirm ACK/NACK result. |
| **Consumer ACK** (`basicAck`) | Consumer sends back to broker. | The consumer confirms its delivery according to its processing policy. | That the publisher received confirmation from the consumer or that the system achieved exactly-once delivery. |

**A very common pitfall:** `ACK=true` **does not guarantee that the message reached a queue**. When an exchange exists but the routing key does not match any binding, the broker can still send a confirm ACK. To detect this situation, additionally configure **publisher returns** and set `mandatory=true` for publishes. Without `mandatory`, an unroutable message can be silently dropped by the broker while the publisher only sees a confirm ACK.

Publisher confirms also do not by themselves solve durability for every message: you must consider durable or quorum queues, persistent delivery mode, cluster state, and broker operational policies. Quorum queues and other queue types have confirmation guarantees tied to their own storage mechanisms; you should not infer that a publisher confirm alone guarantees the final business outcome.

## 3. How Do Correlated Confirms Work in Spring?

Spring Rabbit provides the following main components:

| API | Function |
| --- | --- |
| `CachingConnectionFactory` | Manages connections/channels and supports the configured publisher confirm type. |
| `RabbitTemplate` | Sends messages via Spring AMQP; has `ConfirmCallback`, `ReturnsCallback`, and overloads accepting `CorrelationData`. |
| `CorrelationData` | An object attached to **one publish attempt**; contains `id`, `CompletableFuture<Confirm>`, and, in appropriate versions, returned message information. |
| `CorrelationData.Confirm` | Confirm result, indicating `isAck()` and `getReason()`. |
| `ReturnedMessage` | Information about a returned message, including reply code/text, exchange, routing key, and the AMQP message itself. |

In Spring Boot, the commonly used configuration is:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

Conceptually equivalent, when configuring Spring Rabbit manually, `CachingConnectionFactory` must enable `ConfirmType.CORRELATED`; `publisher-returns` and `mandatory` configuration must be handled accordingly.

**Distinguishing the modes:**

- `NONE`: does not enable publisher confirms for this Spring mechanism.
- `SIMPLE`: supports thread-scoped confirmation using `waitForConfirms()`/`waitForConfirmsOrDie()` where appropriate for the Spring API; not the per-message correlation mode used in this lesson.
- `CORRELATED`: allows Spring to associate confirms with each publish attempt's `CorrelationData`, via a callback or future.

Do not create `CorrelationData` only to attach an ID and forget to handle the result: in that case, the application still cannot detect messages not confirmed by the broker.

## 4. Configuring a Spring Boot Application

The examples use Java 17+, Spring Boot 3.x, and Spring AMQP 3.x, along with a RabbitMQ broker supporting AMQP 0-9-1. APIs or configuration paths may change between major versions; check the version in use when applying this to a real project.

### 4.1. Dependency

In a Maven project already using the Spring Boot parent/BOM, add:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Or Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

The starter includes Spring Rabbit, `RabbitTemplate`, and a compatible RabbitMQ Java Client dependency via Spring Boot's dependency management. Do not manually attach an incompatible `amqp-client` version just to enable correlated confirms.

### 4.2. `application.yml`

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
```

The `RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` variables must be provided through the runtime environment or a secret manager. Port `5672` is the standard AMQP listener; if using TLS, configure TLS and the appropriate listener, typically `5671`. In Docker/Kubernetes, `localhost` does not automatically point to the container running RabbitMQ.

`publisher-confirm-type: correlated` enables the correlated confirm processing path; `publisher-returns: true` enables receiving returned messages on Spring's connection factory. To actually receive returns when a message cannot be routed, the publisher must also set **`mandatory=true`** on `RabbitTemplate`. All three conditions should be verified instead of enabling a single property and assuming full reliability.

If using the Boot auto-configured `RabbitTemplate`, you can configure `spring.rabbitmq.template.mandatory: true`. The example below **manually creates a `RabbitTemplate` bean** to attach callbacks, so it calls `template.setMandatory(true)` directly; this also clarifies configuration when a custom template replaces the default bean.

## 5. Complete Example: Tracking Confirms and Returned Messages

We send a string event `order-created:<orderId>` to direct exchange `orders.events.x` with routing key `orders.created`. A queue `orders.created.q` is bound to this key in the lab environment.

```mermaid
flowchart LR
    PUB[OrderPublisher<br/>RabbitTemplate] -->|routing key: orders.created| X{{Direct exchange<br/>orders.events.x}}
    X -->|binding: orders.created| Q[(Durable queue<br/>orders.created.q)]
    X -. unroutable + mandatory .-> RET[ReturnsCallback]
    X -. confirm ACK / NACK .-> CORR[CorrelationData future]
```

### 5.1. Declaring Topology for the Local Environment

Create `src/main/java/example/reliability/LocalOrdersTopology.java`:

```java
package example.reliability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local") // Only auto-declare the example topology in the local environment.
public class LocalOrdersTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersBinding(
            @Qualifier("ordersQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }
}
```

In this example, Spring creates the topology descriptor beans when the `local` profile is active. If auto-declaring `RabbitAdmin` is present and a connection is opened, Spring Rabbit can declare the exchange, queue, and binding on the broker. For staging/production, topology and declaration permissions should be managed according to system ownership, avoiding resource creation by an unauthorized service.

### 5.2. Registering a `RabbitTemplate` with Callbacks

Create `src/main/java/example/reliability/RabbitPublisherConfiguration.java`:

```java
package example.reliability;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitPublisherConfiguration {

    @Bean
    public RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);

        template.setConfirmCallback((correlationData, ack, cause) -> {
            String attemptId = correlationData == null
                    ? "<unknown>" : correlationData.getId();

            if (ack) {
                System.out.println("Broker confirmed publish attempt=" + attemptId);
            } else {
                System.err.println("Broker NACK attempt=" + attemptId
                        + ", cause=" + cause);
            }
        });

        template.setReturnsCallback(returned -> {
            String eventId = returned.getMessage()
                    .getMessageProperties().getMessageId();
            System.err.println("Unroutable eventId=" + eventId
                    + ", replyCode=" + returned.getReplyCode()
                    + ", replyText=" + returned.getReplyText()
                    + ", exchange=" + returned.getExchange()
                    + ", routingKey=" + returned.getRoutingKey());
        });

        return template;
    }
}
```

Here `ConnectionFactory` is the **Spring Rabbit** interface (`org.springframework.amqp.rabbit.connection.ConnectionFactory`), not `com.rabbitmq.client.ConnectionFactory`. Spring Boot auto-configures the connection factory based on `application.yml`; because this lesson defines a custom `RabbitTemplate` bean, the application is responsible for wiring converters, retry policies, observations, or other template features if needed. The example sends a `String`, which matches the default converter of a newly instantiated template.

Each `RabbitTemplate` has **one** primary `ConfirmCallback` and **one** primary `ReturnsCallback` registered in this way. When multiple modules need to know the outcome, build a shared publish-state coordinator or use `CorrelationData` futures, avoiding having a later module overwrite an earlier module's callback.

`ConfirmCallback` receives `ack` and `cause` for each confirm matched to a publish; if code sends without providing `CorrelationData`, the correlation parameter may be `null`. `ReturnsCallback` receives the return details and is invoked when the broker returns an unroutable message when `mandatory=true` and returns are supported.

### 5.3. Publisher Attaching `CorrelationData` to Each Send

Create `src/main/java/example/reliability/OrderPublisher.java`:

```java
package example.reliability;

import java.util.UUID;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String publishCreated(String eventId, String orderId) {
        // This ID is unique per SEND ATTEMPT; eventId is the stable business ID.
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlationData = new CorrelationData(attemptId);

        correlationData.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.println("Confirm future failed, attempt=" + attemptId
                        + ", error=" + error);
                return;
            }

            if (confirm == null) {
                System.err.println("Confirm result is unavailable: " + attemptId);
                return;
            }

            if (!confirm.isAck()) {
                System.err.println("Publish NACK, attempt=" + attemptId
                        + ", reason=" + confirm.getReason());
                return;
            }

            // With correlated confirms and returns enabled, the returned message
            // (if any) is attached to correlation before the future completes.
            ReturnedMessage returned = correlationData.getReturned();

            if (returned != null) {
                System.err.println("Confirmed but unroutable, attempt="
                        + attemptId + ", routingKey=" + returned.getRoutingKey());
            } else {
                System.out.println("Broker ACK, no return observed, attempt="
                        + attemptId + ", eventId=" + eventId);
            }
        });

        try {
            rabbitTemplate.convertAndSend(
                    LocalOrdersTopology.EXCHANGE,
                    LocalOrdersTopology.ROUTING_KEY,
                    "order-created:" + orderId,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        message.getMessageProperties()
                                .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlationData
            );
        } catch (AmqpException error) {
            // A synchronous error can occur BEFORE an asynchronous confirm arrives.
            System.err.println("Publish failed synchronously, attempt=" + attemptId);
            throw error;
        }

        // Return the correlation ID for tracing; not a success confirmation.
        return attemptId;
    }
}
```

**Why distinguish `eventId` from `attemptId`?** A business event may need to be sent multiple times when the connection is unstable. In that case, `eventId` stays unchanged so the consumer can deduplicate, whereas **each new publish attempt** must have a new `CorrelationData` and `attemptId` to track confirms independently. Never reuse a single `CorrelationData` across multiple publishes.

`CorrelationData.getFuture()` gives each publish its own completion callback without funneling every event into a single global `ConfirmCallback`. In the example, the template callback only logs; the future checks both ACK/NACK and `getReturned()`. **Production code should not trigger two independent retry flows** from both callbacks, as that would cause uncontrolled duplicate sends.

### 5.4. Entry Point and How to Run

Create `src/main/java/example/reliability/ReliabilityDemoApplication.java`:

```java
package example.reliability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ReliabilityDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ReliabilityDemoApplication.class, args);
    }
}
```

Set `SPRING_PROFILES_ACTIVE=local`, prepare the appropriate vhost and RabbitMQ account, and run the application. Explicitly invoke `orderPublisher.publishCreated("evt-101", "order-101")` from an integration test, test endpoint, or controlled local task. **Do not unconditionally publish sample events on service startup**: every deploy/restart would generate another dummy event.

When the broker is running and the `orders.created` binding is active, you may see two asynchronous log lines, for example:

```text
Broker confirmed publish attempt=cd6f... (actual value is a UUID)
Broker ACK, no return observed, attempt=cd6f..., eventId=evt-101
```

The order in which the two logs appear is an implementation detail; do not use log order to infer the exact sequence of steps at the broker. The `publishCreated(...)` call typically returns `attemptId` **before** the asynchronous confirmation arrives. If an API needs to wait for the result, it must wait on the future with a reasonable timeout and return status according to application rules.

## 6. Outcome Matrix: Combining Confirms with Returns

A single message can produce two distinct signals: a confirm and a return. With `mandatory=true`, `publisher-returns=true`, correlated confirms properly configured, and the exchange existing:

| Scenario | Confirm ACK? | Returned message? | Interpretation |
| --- | --- | --- | --- |
| Exchange exists, matching binding, broker confirms publish | Yes | No | The broker confirmed handling the publish; it is still unknown how the consumer processed it. |
| Exchange exists, no queue matches the routing key | May have ACK (typically ACK) | Yes | The broker processed the publish, but the message was unroutable. |
| Broker NACKs because it cannot confirm publish | No, receives NACK | Possibly no | Not eligible to treat the publish as successful. |
| Sent to a non-existent exchange | May trigger channel error/exception; do not assume a fixed confirm result | Not a normal return case | Inspect publish errors, channel state, and broker logs. |
| Connection lost before confirm arrives | May receive no deterministic result | Uncertain | Publish status is **unknown**; retrying risks duplicates. |

Example test for unroutable messages: in a test environment, temporarily change the routing key to `orders.unknown` without creating a matching binding. With the example's direct exchange, `RabbitTemplate` will receive `ReturnedMessage`; the broker may still confirm ACK. This case must be handled as **not delivered to a destination queue**, even though `confirm.isAck()` is `true`.

For correlated confirms in Spring AMQP, `CorrelationData.getReturned()` lets you read the returned message attached to that publish attempt; normally the return is processed before the corresponding confirm future completes. If returns are not enabled, `mandatory=false`, or the producer did not attach correlation data, do not rely on `getReturned()==null` to assert that routing succeeded.

## 7. Tracking Asynchronous State in Real Applications

The example above only uses `System.out` for learning purposes. A system that needs to track publishes should explicitly store **event state** and **per-attempt state**.

```mermaid
stateDiagram-v2
    [*] --> Pending: Event needs publishing
    Pending --> SentAwaitingConfirm: convertAndSend called
    SentAwaitingConfirm --> BrokerConfirmed: ACK and no return
    SentAwaitingConfirm --> Unroutable: basic.return received
    SentAwaitingConfirm --> Nacked: Broker NACK
    SentAwaitingConfirm --> Unknown: Timeout / connection lost
    Nacked --> RetryScheduled: Retry policy
    Unroutable --> NeedsRoutingFix: Check exchange / binding
    Unknown --> RetryScheduled: Retry with idempotency
    RetryScheduled --> SentAwaitingConfirm: New attempt + new CorrelationData
    BrokerConfirmed --> [*]
```

This state machine describes only the **publisher side**. After `BrokerConfirmed`, the consumer may still fail to receive or fail to process the message; if business logic requires confirmation of final processing, design a separate feedback channel or result event.

### Correlation IDs and Event IDs

| Field | Example | Purpose |
| --- | --- | --- |
| `eventId` | `evt-101` | Logical identifier of an event, preserved across retries and enabling consumer idempotency. |
| `CorrelationData.id` | New UUID per attempt | Matches a specific publish attempt with its confirm/return. |
| AMQP `messageId` | `evt-101` | Places the business ID into message properties for tracing on the consumer and in return callbacks. |
| `routingKey` | `orders.created` | Routes the message at the broker. |
| `timestamp` / attempt count | Timestamp/counter in DB or logs | Supports backoff, alerting, and expiration handling. |

To track state across process restarts, state must live in durable storage; an in-memory `ConcurrentHashMap<String, CorrelationData>` is only suitable for transient tracking and can be lost when the process stops. Completed, timed-out, or canceled entries must be cleaned up to prevent memory leaks.

### Waiting on the Future Is Possible, but Do Not Block Every Publisher

The following snippet illustrates **waiting for confirmation of a single publish** when a problem requires a synchronous result:

```java
CorrelationData correlationData = new CorrelationData("attempt-123");
rabbitTemplate.convertAndSend("orders.events.x", "orders.created",
        "order-created:order-101", correlationData);

CorrelationData.Confirm result =
        correlationData.getFuture().get(15, java.util.concurrent.TimeUnit.SECONDS);

if (!result.isAck()) {
    throw new IllegalStateException("Broker NACK: " + result.getReason());
}
if (correlationData.getReturned() != null) {
    throw new IllegalStateException("Message was returned as unroutable");
}
```

The example assumes `RabbitTemplate` has correlated confirms and mandatory/returns enabled, as configured earlier. You must handle `TimeoutException`, `ExecutionException`, and `InterruptedException` (and restore the interrupt flag when appropriate). When waiting times out, the outcome is **unknown**, not proof that the broker did not receive the message. Blocking on every send reduces throughput; with high publish rates, prefer asynchronous callbacks/futures, monitor the number of in-flight messages awaiting confirm, and bound concurrent work.

## 8. Common Mistakes and How to Handle Them

### 8.1. Enabling Confirms Without Passing `CorrelationData`

When calling `convertAndSend(exchange, key, payload)` without passing `CorrelationData`, a `ConfirmCallback` may still be invoked under a suitable configuration, but the application lacks a caller-supplied correlation object, making it hard to match confirms to specific events. When you need **per-message** tracking, use the overload accepting `CorrelationData` with a unique ID per attempt.

### 8.2. Confusing Publisher ACK with Consumer Processing

A publisher ACK is a confirmation at the **broker**. If a consumer finishes updating the database and loses the connection before `basicAck`, the message may be redelivered. Therefore, operations such as payment, inventory updates, or email sending must be designed for idempotency using `eventId` or a business key. Publisher confirms, consumer acknowledgements, and idempotency are three complementary layers.

### 8.3. Not Enabling `mandatory` and Returns

If an exchange exists but has no matching binding, the broker can confirm ACK for the publish and then discard the message. When routing to at least one queue is mandatory, combine correlated confirms, returns, and `mandatory=true`, and check **both** `confirm` **and** `CorrelationData.getReturned()` or the `ReturnsCallback` event.

### 8.4. Registering Callbacks Multiple Times on the Same Template

A single `RabbitTemplate` has only one primary registration slot for each callback type. Two modules calling `setConfirmCallback(...)` on the same template can overwrite each other's logic. Centralize state handling in one component and use correlation futures so each request knows its own outcome. Do not register a new callback before each publish.

### 8.5. Retrying Immediately After an Ambiguous Timeout

If the broker actually stored the message but the ACK was lost on the way back to the publisher, retrying will send a duplicate. Keep the **logical `eventId`** unchanged, use a new `CorrelationData` for the next attempt, and make the consumer idempotent. When zero event loss is required despite database transactions and publishes occurring separately, use a **transactional outbox** or an appropriate durable resend mechanism.

### 8.6. Increasing Throughput with Unbounded Sends

If hundreds of thousands of publishes are fired while confirms arrive slowly, the number of in-flight futures/messages and correlation memory usage can grow rapidly. Bound the number of pending publishes (e.g., via a semaphore or bounded queue), alert on confirm wait times, measure ACK/NACK/returned rates, and apply backpressure. Limit values must be derived from load testing and broker capacity, not a fixed number across all systems.

## 9. Testing Procedure in an Isolated Environment

| Test Case | Action | Expected Observation |
| --- | --- | --- |
| **T1 — Valid route** | Send `orders.created` when the exchange and binding exist. | Correlation future completes with ACK, no return; the queue receives the message. |
| **T2 — Unroutable** | Send `orders.unknown` to an existing exchange with no matching binding. | `ReturnedMessage` arrives when mandatory/returns are enabled; the broker typically still ACKs. |
| **T3 — Non-existent exchange** | Send to an invalid exchange name in the test vhost. | Observe broker/channel error/exception; do not assume `basic.return` will occur by default. |
| **T4 — Broker unavailable** | Run the publisher while the broker is stopped. | Connection or publish error; synchronous errors and connection retry behavior must be handled. |
| **T5 — Connection lost awaiting confirm** | Use fault injection / disconnect the test vhost/broker. | The attempt outcome may be unknown; do not assert the message failed solely due to timeout. |
| **T6 — Retry with same eventId** | Resend a test event with a new attempt ID. | The consumer detects duplicates by eventId; each attempt gets its own confirm. |

Do not intentionally break connections or delete queues containing data on shared or production brokers. For T2, inspect both `ReturnsCallback` logs and the future of that exact `CorrelationData`; you may observe **both a return and a confirm ACK for the same publish**, which is completely valid.

Useful metrics/logs: `eventId`, `attemptId`, exchange/routing key, time from publish to confirm, in-flight count, confirm NACK rate, returned message count, ambiguous timeouts, and retry count. Never log passwords, URIs containing secrets, or sensitive payloads.

## 10. Production Design Checklist

- Enable `publisher-confirm-type: correlated`; enable returns and `mandatory` if unroutable messages must be detected.
- Use a `CorrelationData` with a unique ID for **each attempt**; link it to a stable business `eventId`.
- Do not treat `convertAndSend()` returning normally as broker confirmation.
- Do not treat a confirm ACK as consumer completion or guaranteed routing without checking for returns.
- Catch synchronous exceptions on publish; handle confirm NACKs, returns, and timeouts along three distinct paths.
- If the outcome is unknown due to connection loss/timeout, retry with backoff and idempotency; for strict guarantees, use an outbox or durable send state.
- Bound the number of in-flight publishes awaiting confirmation; measure latency and broker metrics.
- Ensure topology, queue durability/quorum settings, routing, user/vhost permissions, and TLS match each environment.
- Design consumer acknowledgements, retries, and dead-lettering independently of publisher confirms to avoid loops or data loss on handler failures.

## 11. Self-Assessment Questions

1. Why is `RabbitTemplate.convertAndSend()` not throwing an exception insufficient to consider a message confirmed by RabbitMQ?
2. How does `ConfirmType.CORRELATED` differ from `ConfirmType.SIMPLE` for per-publish tracking needs?
3. Should `CorrelationData.id` represent a business event or a specific attempt? How should these IDs change on retry?
4. Why can `confirm.isAck() == true` still be accompanied by a `ReturnedMessage`?
5. If a publisher times out waiting for a confirm, can you conclude that the broker never received the message? Why?
6. Why are publisher confirms, consumer acks, and idempotency all needed in an order-update workflow?
7. When sending continuously while the broker confirms slowly, what quantity must be bounded to prevent exhausting memory?
8. If two independent modules both call `setConfirmCallback` on the same `RabbitTemplate`, what can happen?

**Completion criteria:** You can configure Spring Boot with **correlated publisher confirms**, attach a dedicated `CorrelationData` per publish attempt, read ACK/NACK results via `ConfirmCallback` or the future, detect returned messages when unroutable, and clearly describe strategies for synchronous errors, asynchronous errors, timeouts, and safe retries. This forms the foundation for more reliable messaging patterns with Spring AMQP and RabbitMQ.
