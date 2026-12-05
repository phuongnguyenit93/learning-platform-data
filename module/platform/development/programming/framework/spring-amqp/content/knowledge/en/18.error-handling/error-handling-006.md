# AmqpRejectAndDontRequeueException to Reject Without Requeueing

## 1. Objectives and Context

In **SPRING_AMQP**, applications use `RabbitTemplate` to send events to a RabbitMQ exchange; the exchange uses routing keys and bindings to deliver messages to queues. On the receiving side, `@RabbitListener` pulls messages from a queue, converts the data, and executes business logic. When a listener fails, a crucial decision arises: **should RabbitMQ redeliver that exact message?**

Some errors are only temporary, such as a disconnected database or a downstream service returning HTTP 503. However, errors such as **malformed payloads, missing required fields, or unsupported event versions** will keep failing repeatedly if the broker simply redelivers the same unchanged message.

Spring AMQP provides the exception:

```java
org.springframework.amqp.AmqpRejectAndDontRequeueException
```

Its name expresses its intent: **reject the message and do not put it back onto the consuming queue**. Within a listener container processing path using appropriate acknowledgements, this exception can result in RabbitMQ receiving `basic.reject` or `basic.nack` with `requeue=false`.

This lesson belongs to the **Error Handling** chapter and focuses on using this exception **with the right semantics**, rather than treating it as a "send straight to DLQ" command or a retry mechanism.

After studying this lesson, you will be able to:

1. Distinguish **requeue**, **retry**, **reject**, **dead-letter**, and **acknowledgement**.
2. Know when to throw `AmqpRejectAndDontRequeueException` inside `@RabbitListener`.
3. Understand the difference between this exception and `defaultRequeueRejected=false`, `ImmediateRequeueAmqpException`, and errors treated as fatal by error handlers.
4. Configure **DLX/DLQ** to retain rejected messages and inspect metadata such as `x-death`.
5. Build a Spring Boot application simulating valid and invalid messages and monitor queue states.
6. Recognize limitations in `AcknowledgeMode.NONE`, `MANUAL`, transactions, retry advice, and cases where errors occur before the listener method executes.

> **Core takeaway:** Throwing `AmqpRejectAndDontRequeueException` means **you do not want the broker to requeue this message at that error-handling step**. It **does not create a DLQ on its own**, does not guarantee every business error is properly classified, and does not prove the message was processed successfully.

## 2. Why Can Infinite Requeueing Harm the System?

Suppose the Order Service sends:

```json
{"orderId":null,"total":100}
```

The `@RabbitListener` consumer requires a non-empty `orderId`, so it throws `IllegalArgumentException`. If the Spring listener container requeues the message on failure and the consumer receives it again immediately, a loop unfolds:

```mermaid
flowchart TD
    Q[("orders.inbox")] --> C["@RabbitListener"]
    C --> V{"orderId valid?"}
    V -->|"Yes"| S["Process and ACK"]
    V -->|"No"| E["Exception"]
    E --> R["Reject / NACK<br/>requeue=true"]
    R --> Q
```

Consequences can include:

- Logs flooded by the same stack trace.
- CPU, network, and channels consumed by a "poison message."
- Valid messages competing for resources with failing messages.
- With multiple consumers, the message bouncing between instances, making error metrics and processing order unpredictable.
- The system appearing "busy" while making zero business progress.

**Requeueing does not alter the body, headers, or business data.** When a failure is definitely caused by unprocessable message content, the solution is **not requeueing it onto the current queue**, then storing/observing/investigating it through an appropriate recovery mechanism.

## 3. Semantics of Reject, NACK, and Requeue

RabbitMQ provides these consumer acknowledgement operations:

| RabbitMQ Java Client Call | Meaning |
|---|---|
| `channel.basicAck(tag, false)` | Confirms a delivery has been processed; the broker does not need to redeliver it. |
| `channel.basicReject(tag, true)` | Rejects **one** delivery and requests requeueing. |
| `channel.basicReject(tag, false)` | Rejects **one** delivery without requeueing. |
| `channel.basicNack(tag, false, true)` | NACKs a delivery and requests requeueing. |
| `channel.basicNack(tag, false, false)` | NACKs a delivery without requeueing. |

`tag` is the delivery's **delivery tag**, valid only within the scope of that consumer channel. The `multiple` flag on `basicNack` selects one or multiple deliveries; in the examples above `multiple=false`.

When `requeue=false`:

1. The broker **does not put the delivery back onto the source queue via the normal requeue path**.
2. If the queue has a **dead-letter exchange** configured and the message qualifies for dead-lettering, the broker attempts to republish the message via the DLX.
3. Without a DLX, or if the dead-letter cannot route to any queue, the message may be **dropped**.
4. With specialized queue/policy features, outcomes can also depend on broker configuration, permissions, and queue type.

```mermaid
flowchart LR
    P["RabbitTemplate"] --> E{"orders.events"}
    E --> Q[("orders.inbox")]
    Q --> L["@RabbitListener"]
    L -->|"Success"| ACK["ACK"]
    L -->|"Permanent error"| REJ["Reject / NACK<br/>requeue=false"]
    REJ --> DLX{"orders.dlx<br/>if configured"}
    DLX --> DLQ[("orders.dead")]
```

**Not requeueing does not equate to being safely saved in a DLQ.** You must configure, test, and monitor the DLX, binding, target queue, and broker permissions.

### 3.1. Requeue Is Not Application-Layer Retry

| Term | How It Works | Does It Keep the Message in Flight? |
|---|---|---|
| **Method/advice retry** | Application re-invokes logic multiple times before ending a single delivery | Typically still inside one unacked delivery |
| **Broker requeue** | Consumer NACKs/rejects with `requeue=true` so broker makes message available for delivery again | Old delivery ends; next delivery may go to a different consumer |
| **Dead-letter** | Broker reroutes message via DLX when triggered, such as reject without requeue | Message moves to another routing flow |
| **Application republish** | Consumer/recoverer publishes **a new message** (usually with new metadata) | A brand-new publish operation, carrying duplicate risk |

Thus, choosing "do not requeue" **does not forbid the application from retrying beforehand** or a DLQ system from replaying later. It only decides how to handle the **current delivery** on the source queue.

## 4. How Does `AmqpRejectAndDontRequeueException` Work?

In a listener container using consumer acknowledgements, Spring AMQP handles exceptions from the listener and decides whether to ACK/NACK/reject the message. When it detects an appropriate `AmqpRejectAndDontRequeueException` in the error chain, the container understands the message **must not be requeued**.

A minimal example:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceListener {

    @RabbitListener(queues = "invoices.inbox", ackMode = "AUTO")
    public void receive(String payload) {
        if (payload == null || payload.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invoice payload is empty");
        }

        System.out.println("Process invoice: " + payload);
    }
}
```

In this case, if:

- The listener container uses **`AcknowledgeMode.AUTO`**,
- The listener method receives the message,
- The exception escapes the method without being swallowed,

then the container can reject/NACK the message with **`requeue=false`**, even if the container's default property is `defaultRequeueRejected=true`.

This is a **flow-control exception for error handling**, not an exception representing a specific infrastructure failure. Throw it when the application **has determined the failure should not be retried with the same message on that queue**.

### 4.1. Constructors Preserving the Cause

When you need to preserve the original business exception for debugging:

```java
try {
    validateInvoice(payload);
} catch (InvalidInvoiceException ex) {
    throw new AmqpRejectAndDontRequeueException(
            "Permanent invoice validation error", ex);
}
```

This example assumes `InvalidInvoiceException` and `validateInvoice(...)` are existing business components in the project. Preserving the cause lets logs separate the **reject signal** from the **root error**. However, never include sensitive full payloads inside the exception message.

### 4.2. Avoid "Throw It for Every Error"

**Do not do this:**

```java
try {
    billingService.charge(orderId);
} catch (Exception ex) {
    throw new AmqpRejectAndDontRequeueException(
            "Any error is permanent", ex);
}
```

This code collapses **temporary network glitches**, **database deadlocks**, **timeouts**, and **permanent data errors** into the exact same reject-without-requeue decision. As a result, messages may be dead-lettered prematurely or dropped before getting a chance to succeed.

Instead, classify explicitly:

```java
try {
    OrderEvent event = parseAndValidate(payload);
    orderService.apply(event);
} catch (InvalidOrderEventException ex) {
    throw new AmqpRejectAndDontRequeueException(
            "Invalid order event", ex);
}
// Timeout/database errors are not caught here;
// they are handled by the container's dedicated retry/error policy.
```

These two snippets are **in-method illustrations**, assuming `OrderEvent`, `InvalidOrderEventException`, `parseAndValidate`, and `orderService` already exist. The goal is maintaining clear error-classification boundaries rather than presenting a complete Java class.

## 5. How Does `defaultRequeueRejected` Differ from This Exception?

`SimpleRabbitListenerContainerFactory` or a listener container has the **`defaultRequeueRejected`** property. It sets the **default** decision when a listener fails and no more specific requeue directive applies.

Spring Boot example:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: true
```

When set to `true`, most listener exceptions on the default path cause the message to be **requeued** (apart from special exceptions and error-handling policies). When set to `false`, the container tends to **reject without requeueing** for ordinary errors.

| Setting | Decision Scope | Best Suited When |
|---|---|---|
| `defaultRequeueRejected=true` | Default for many listener container errors | You want errors retried via broker, while still controlling poison messages |
| `defaultRequeueRejected=false` | Default reject without requeue on container | Bounded retries/recoverer and DLQ already cover remaining failures |
| Throw `AmqpRejectAndDontRequeueException` | Explicit decision for **a specific failure case** | Malformed payload or permanent business failure |
| Throw `ImmediateRequeueAmqpException` | Requests requeue along supported error paths | A well-defined case needing immediate requeue, not fixing bugs via infinite loops |

**Rule of thumb:** `AmqpRejectAndDontRequeueException` is a **specific** signal, whereas `defaultRequeueRejected` is a **fallback policy**. Do not use the exception as a replacement for all container error configuration.

### 5.1. Can Be Configured in Java Configuration

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerPolicyConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory orderListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer bootConfigurer) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        bootConfigurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(true);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

When using this factory, the listener must reference the right bean:

```java
@RabbitListener(
        queues = "orders.inbox",
        containerFactory = "orderListenerFactory")
public void receive(String payload) {
    // ...
}
```

Do not just set `spring.rabbitmq.listener.simple.*` and assume every listener using a custom factory automatically inherits all properties. Use `SimpleRabbitListenerContainerFactoryConfigurer` as above or verify your application's factory setup mechanism.

### 5.2. Which Errors Can Be Rejected Without Throwing This Exception?

Spring AMQP commonly uses **`ConditionalRejectingErrorHandler`** inside listener containers. With **`DefaultExceptionStrategy`**, certain errors are treated as **fatal**, such as conversion/type-mismatch errors or inability to invoke the listener method. Depending on version and context, the error handler can convert them into a **do-not-requeue** decision to avoid looping on unfixable data.

Examples:

- Malformed JSON or converter unable to turn body into DTO.
- Listener parameter incompatible with the converted payload.
- Handler selection or invocation failure before business logic begins.

Do not equate "every `IllegalArgumentException` is fatal" or "every exception requeues": **the exact fatal list and cause traversal depend on version and configuration**. Business exceptions thrown by your method should generally not be classified purely by class name without checking the active error handler.

## 6. Distinguishing Permanent vs. Transient Errors

Before throwing `AmqpRejectAndDontRequeueException`, verify whether the message has any chance of succeeding **if redelivered unchanged**.

| Scenario | Typical Error Type | Preferred Handling |
|---|---|---|
| Syntactically invalid JSON/XML | Permanent for the same body | Reject without requeue; save to DLQ or error store for investigation |
| Missing required `orderId` field | Permanent unless producer fixes message | Reject without requeue, alert producer/schema owner |
| Unsupported `eventVersion` | Permanent under current consumer version | Reject/quarantine and handle schema compatibility |
| ID outside valid range | Possibly permanent | Validate contract; reject in a controlled way |
| Database timeout | Usually transient | Bounded retry, backoff, circuit breaker |
| HTTP 503 from payment service | Usually transient | Retry per SLA and idempotency |
| Database deadlock | Possibly transient | Bounded retry and observability |
| Business key not yet ready due to out-of-order event | Business-dependent | Delayed/bounded retry or reconciliation, do not blindly reject |
| New business rule no longer accepts legacy events | Depends on migration capability | Quarantine/DLQ, verify contract version and business rules |

**Do not use a catch-all to reject every failure.** For certain "record not found" errors, the message may simply have arrived earlier than related data; rejecting immediately can drop the event from the main processing flow.

### 6.1. Classification Must Rest on Recoverability

A practical rule:

1. **Can retrying without changing the payload fix it?** If yes, consider bounded retries.
2. **Definitely unfixable while body/headers remain unchanged?** If yes, use `AmqpRejectAndDontRequeueException` or equivalent permanent-error handling.
3. **Uncertain about the error state?** Log thorough metadata, apply bounded retries with backoff, and keep a fallback path so messages are not lost.
4. **Did side effects already happen before the error?** Check idempotency and transaction boundaries before retrying or republishing.

## 7. Combining with Dead-Letter Exchange and Dead-Letter Queue

RabbitMQ can route a message rejected with `requeue=false` to the queue's **dead-letter exchange (DLX)**. The DLX routes the message to one or more queues based on routing key and bindings.

**DLX is an exchange**, while **DLQ is a queue receiving dead-letters**. They are not the same concept: declaring a DLQ without a matching DLX/binding is not enough.

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant E as orders.events
    participant Q as orders.inbox
    participant C as @RabbitListener
    participant X as orders.dlx
    participant D as orders.dead

    P->>E: Publish order.created
    E->>Q: Route message
    Q->>C: Deliver message
    C--xC: Detect permanent error
    C->>Q: basic.reject / basic.nack (requeue=false)
    Q->>X: Dead-letter message
    X->>D: Route via DLQ binding
```

### 7.1. Two Ways to Configure a DLX

**Method 1 — RabbitMQ Policy:** Use a broker-side policy to apply a DLX across matching queues, convenient when operations need to change routing without redeclaring queues with different arguments.

Illustrative CLI example on a test broker:

```bash
rabbitmqctl set_policy DLX-ORDERS '^orders\.inbox$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"order.rejected"}' \
  --apply-to queues
```

Policy name, regular expression, permissions, and CLI support depend on your RabbitMQ environment. The command assumes exchange `orders.dlx` and the target queue/binding already exist. In production, policies should be managed via infrastructure-as-code rather than manual commands.

**Method 2 — Queue Arguments:** Use `QueueBuilder` for demos or queues explicitly managed by a single application:

```java
Queue queue = QueueBuilder.durable("orders.inbox")
        .deadLetterExchange("orders.dlx")
        .deadLetterRoutingKey("order.rejected")
        .build();
```

This sets the equivalent of `x-dead-letter-exchange` and `x-dead-letter-routing-key` in the queue declaration. **If the queue already exists with different arguments**, redeclaring may fail with `PRECONDITION_FAILED`. Never delete a queue holding live data just to push through a DLX change; plan a migration or use a broker policy.

### 7.2. When There Is No DLX

Suppose code throws:

```java
throw new AmqpRejectAndDontRequeueException(
        "Invalid payload");
```

If the queue **has no DLX**, the broker may **discard the message** when it is rejected without requeueing. This exception **does not save the message to a database**, **does not send a new publish via `RabbitTemplate`**, and **does not automatically create an error queue**.

If recoverability is needed, design a DLQ, verify permissions and routing, and set backlog alerts, retention, and a workflow to reprocess valid messages once root causes are fixed.

### 7.3. Metadata in Dead-Lettered Messages

RabbitMQ can attach dead-lettering metadata:

- `x-death`: dead-letter history entries, including queue, exchange, reason, and counts as organized/aggregated by the broker.
- Headers like `x-first-death-*` and `x-last-death-*` in corresponding versions/configurations.
- The delivery's routing key toward the DLQ may change if `x-dead-letter-routing-key` is specified.

**Do not treat `x-death.count` as your application-level retry count.** In-process retries prior to NACK may not trigger a broker dead-letter at all. Conversely, a message passing through multiple queues/dead-letters can have metadata more complex than a single counter.

### 7.4. A Note on Dead-Lettering Reliability

Dead-lettering is a republish performed internally by the broker. Its safety guarantees depend on queue type, at-least-once dead-lettering settings/broker limits, and persistence policies. Do not treat "the message hit the DLX" as automatic proof it is safely persisted in a DLQ. For critical systems, **test on the actual queue type** and monitor dead-letter backlogs and routing paths.

## 8. Runnable Spring Boot Example: Good Messages and Poison Messages

Let's build a simple Spring Boot example:

- Publisher uses `RabbitTemplate` to send `String` payloads to the **direct exchange** `demo.reject.events`.
- Queue `demo.reject.orders` receives routing key `order.created`.
- `@RabbitListener` processes messages starting with `ORDER:`; messages starting with `INVALID:` are treated as invalid business format.
- Listener throws `AmqpRejectAndDontRequeueException` when unprocessable.
- Queue configures DLX `demo.reject.dlx` and DLQ `demo.reject.dead`.

**Do not create a retry loop in the demo**: send only a valid message and a permanently invalid message. For transient errors, later sections explain designing bounded retries.

### 8.1. Dependencies and Broker

With Gradle Groovy DSL:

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

Let Spring Boot BOM/dependency management select compatible versions of Spring AMQP, RabbitMQ Java client, and related modules. On another Spring Boot/Spring AMQP version, verify annotation APIs and container factories before copying the example.

If you do not have a local RabbitMQ and Docker is installed:

```bash
docker run -d --name rabbitmq-reject-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

The application uses AMQP port `5672`; RabbitMQ Management runs at `http://localhost:15672`. If a broker is already running, adjust connection settings to avoid port/container conflicts.

`src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: true
        prefetch: 5
```

We intentionally set **`default-requeue-rejected: true`** so you can see that **`AmqpRejectAndDontRequeueException` inside the listener still requests no requeue for explicitly identified errors**. Do not use this configuration as a production policy without bounded retries for transient failures.

The `guest/guest` account is suitable only for local testing under RabbitMQ's default policy; production requires dedicated accounts, TLS, and secret management.

### 8.2. Declaring Exchange, Queue, Binding, and DLQ

File `RejectTopology.java` in package `com.example.rejectdemo`:

```java
package com.example.rejectdemo;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RejectTopology {

    public static final String INPUT_EXCHANGE = "demo.reject.events";
    public static final String INPUT_QUEUE = "demo.reject.orders";
    public static final String INPUT_KEY = "order.created";

    public static final String DLX = "demo.reject.dlx";
    public static final String DEAD_QUEUE = "demo.reject.dead";
    public static final String DEAD_KEY = "order.rejected";

    @Bean
    DirectExchange inputExchange() {
        return new DirectExchange(INPUT_EXCHANGE, true, false);
    }

    @Bean
    Queue inputQueue() {
        return QueueBuilder.durable(INPUT_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Binding inputBinding(
            @Qualifier("inputQueue") Queue queue,
            @Qualifier("inputExchange") DirectExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(INPUT_KEY);
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_KEY);
    }
}
```

In the demo, `QueueBuilder.deadLetterExchange(...)`/`deadLetterRoutingKey(...)` configures the **DLX for the source queue**, and `Binding deadBinding(...)` lets the DLX route messages to `demo.reject.dead`. Without this binding, messages are not guaranteed to enter the DLQ.

Spring Boot normally creates a `RabbitAdmin` to auto-declare these exchange/queue/binding beans once the connection is ready, unless auto-declaration is disabled. The broker user must have declaration permissions. For production, DLX configuration can be moved to RabbitMQ policies for easier management.

### 8.3. Listener Classifying Business Errors

File `OrderEventListener.java`:

```java
package com.example.rejectdemo;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    @RabbitListener(
            queues = RejectTopology.INPUT_QUEUE,
            ackMode = "AUTO")
    public void handle(String payload) {
        if (payload == null || !payload.startsWith("ORDER:")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Unsupported order event format");
        }

        String orderId = payload.substring("ORDER:".length());
        if (orderId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Missing order ID");
        }

        // Simulate successful business processing.
        System.out.println("PROCESSED orderId=" + orderId);
        // AUTO: container sends ACK when the method completes normally.
    }
}
```

For `ORDER:42`, the method returns normally. The container ACKs the message under `AUTO`. For `INVALID:no-id`, the method throws `AmqpRejectAndDontRequeueException`, so despite `defaultRequeueRejected=true`, this message is directed toward **reject without requeue**.

The string-prefix classification here is purely for the lab. Production code should use DTOs, schema validation, versioning, and explicit business exceptions instead of string-prefix conventions.

### 8.4. Publisher Sending Two Messages

File `DemoPublisher.java`:

```java
package com.example.rejectdemo;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoPublisher {

    private final RabbitTemplate rabbitTemplate;

    public DemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishSamples() {
        rabbitTemplate.convertAndSend(
                RejectTopology.INPUT_EXCHANGE,
                RejectTopology.INPUT_KEY,
                "ORDER:42");

        rabbitTemplate.convertAndSend(
                RejectTopology.INPUT_EXCHANGE,
                RejectTopology.INPUT_KEY,
                "INVALID:no-id");
    }
}
```

### 8.5. Spring Boot Application

File `RejectDemoApplication.java`:

```java
package com.example.rejectdemo;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class RejectDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(RejectDemoApplication.class, args);
    }

    @Bean
    ApplicationRunner publishOnce(DemoPublisher publisher) {
        return args -> publisher.publishSamples();
    }
}
```

Run using the project wrapper:

```bash
./mvnw spring-boot:run
# Or:
./gradlew bootRun
```

Expected results:

- Logs contain `PROCESSED orderId=42`.
- Message `ORDER:42` is ACKed by the container and leaves the source queue.
- Message `INVALID:no-id` is rejected without requeueing.
- If DLX and binding are declared properly, `demo.reject.dead` holds one message to inspect.
- The source queue does not continuously redeliver `INVALID:no-id` in a loop.

**Log order and the exact moment the message appears in the Management UI can vary.** If another consumer reads the DLQ or the queue already existed from an earlier experiment, the observed message count may not be exactly one.

### 8.6. Inspecting in RabbitMQ Management

Open `http://localhost:15672` if the Management plugin and port mapping are enabled. Check:

1. Exchange `demo.reject.events` has a binding to `demo.reject.orders` with key `order.created`.
2. Queue `demo.reject.orders` has dead-letter arguments pointing to `demo.reject.dlx` and key `order.rejected`.
3. Exchange `demo.reject.dlx` has a binding to queue `demo.reject.dead` with key `order.rejected`.
4. Queue `demo.reject.dead` holds message `INVALID:no-id` in `Ready` state if no other consumer took it.
5. The message in the DLQ carries dead-letter metadata, such as `x-death` (if provided by your broker version).

Using "Get messages" in the Management UI can alter queue/ack state depending on selected options; use lab queues, never production queues, and note whenever you manually fetch messages.

## 9. What Happens in `NONE`, `AUTO`, and `MANUAL`?

This is where the exact same exception easily produces unexpected results.

| Ack Mode | Who Owns ACK? | What Does Throwing `AmqpRejectAndDontRequeueException` Mean in the Listener? |
|---|---|---|
| `AcknowledgeMode.NONE` | RabbitMQ `autoAck=true`; broker does not wait for consumer ACK | No unacked delivery for the container to reject as in AUTO; **do not rely on the exception to route messages to a DLQ** |
| `AcknowledgeMode.AUTO` | Spring container ACKs/NACKs/rejects based on listener outcome | **Typical case**: exception instructs container to reject without requeueing |
| `AcknowledgeMode.MANUAL` | Application manages `Channel.basicAck/basicNack/basicReject` | Must understand container/error-handler configuration; generally call ACK/NACK/reject explicitly in code rather than assuming throwing handles every branch |

### 9.1. `AUTO` Is a Sensible Starting Point

In `AUTO`, when a listener returns normally, the container handles the ACK. When you want to explicitly mark a failure as "do not requeue," throwing `AmqpRejectAndDontRequeueException` from the method is direct and readable.

Example:

```java
@RabbitListener(queues = "orders.inbox", ackMode = "AUTO")
public void onMessage(String payload) {
    if (isPermanentBadData(payload)) {
        throw new AmqpRejectAndDontRequeueException(
                "Permanent bad input");
    }
    process(payload);
}
```

`isPermanentBadData(...)` and `process(...)` are assumed business methods.

### 9.2. `MANUAL` — Watch `rejectManual` and ACK Ownership

In `MANUAL` mode, application code owns acknowledgements. Spring AMQP has mechanisms in its error handler and `AmqpRejectAndDontRequeueException` to govern handling when unacked; some versions have a constructor taking a **`rejectManual`** flag. Default behavior and how exceptions thrown from handlers or during conversion are processed **depend on your Spring AMQP version and error handler**.

Therefore, when choosing MANUAL, the clearest verifiable pattern is **calling reject/NACK explicitly on the right channel**:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "orders.manual", ackMode = "MANUAL")
public void receive(Message message, Channel channel)
        throws IOException {

    long tag = message.getMessageProperties().getDeliveryTag();

    if (!isValid(message.getBody())) {
        channel.basicReject(tag, false);
        return; // Do not ACK a second time.
    }

    process(message.getBody());
    channel.basicAck(tag, false);
}
```

This illustrative snippet assumes `isValid(...)` and `process(...)` exist; for unexpected errors thrown by `process`, add a dedicated error strategy rather than assuming this example covers every production failure.

**Do not call `basicReject`/`basicAck` and then throw an exception that makes the container handle the same delivery again**, as that can cause double acknowledgement or `unknown delivery tag`. When an ACK/NACK call on the channel fails itself, whether the broker recorded it may be uncertain.

### 9.3. `NONE` — No Unacked Message to Reject

Spring's `NONE` maps to RabbitMQ `autoAck=true`, **not** "Spring auto-ACKs when the listener succeeds." The broker already considers the message delivered without waiting for confirmation. If the listener throws an exception after receiving it, rejecting an unacked delivery without requeue no longer applies as in AUTO/MANUAL.

Never pick `NONE` for critical messages expecting `AmqpRejectAndDontRequeueException` to route failures to a DLQ.

## 10. Conversion Errors Occurring Before the Method Runs

Throwing `AmqpRejectAndDontRequeueException` inside `@RabbitListener` **only runs if the listener was invoked**. Yet many poison messages fail **before** that step:

```mermaid
flowchart TD
    Q[("orders.inbox")] --> D["Listener container receives delivery"]
    D --> C{"Message conversion"}
    C -->|"Success"| H["@RabbitListener"]
    C -->|"Malformed JSON / invalid type"| E["Container error handler"]
    H -->|"Business data error"| X["AmqpRejectAndDontRequeueException"]
    X --> R["Reject without requeue"]
    E --> P["Fatal exception strategy / retry policy"]
    P --> R
    P --> U["Requeue or recover per configuration"]
```

For example, suppose a consumer accepts `OrderCreatedEvent` with a JSON converter. When the body is invalid JSON, the converter can throw `MessageConversionException` before `handle(OrderCreatedEvent event)` runs. At that point, code inside:

```java
@RabbitListener(queues = "orders.inbox")
public void handle(OrderCreatedEvent event) {
    // Not invoked if converter fails before invocation step.
}
```

never gets the chance to throw `AmqpRejectAndDontRequeueException`.

### 10.1. `ConditionalRejectingErrorHandler`

Spring AMQP provides `ConditionalRejectingErrorHandler` with a strategy to identify fatal exceptions. In common configurations, conversion failures, argument mapping errors, or failure to invoke the listener method are treated as **unfixable merely by requeueing**.

What to do:

- Inspect **exception types and cause chains** in logs.
- Know **which error handler** the listener container uses, not just the method body.
- Separate failures constructing Java payloads from post-conversion business validation errors.
- Define behavior for messages that have already passed through the DLQ; prevent a DLQ consumer from throwing and looping infinitely.
- If replacing the default error handler, write an integration test for **poison messages**.

Some Spring AMQP releases include special handling for fatal messages carrying `x-death` to prevent toxic dead-letter cycles; verify exact behavior against your version and deployment policy.

## 11. When Should You Combine Retries Before Rejecting?

A reliable strategy usually has two decision tiers:

1. **Bounded retry** when the error is potentially recoverable.
2. **Do not requeue to the source queue** once a permanent error is confirmed or controlled attempts are exhausted, then route to a DLQ/quarantine when appropriate.

```mermaid
flowchart TD
    IN["Receive message"] --> VALID{"Valid schema and business rules?"}
    VALID -->|"No"| R["AmqpRejectAndDontRequeueException"]
    VALID -->|"Yes"| TRY["Execute processing"]
    TRY -->|"Success"| ACK["Container ACK"]
    TRY -->|"Transient error"| RETRY{"Retries remaining?"}
    RETRY -->|"Yes"| WAIT["Backoff / retry policy"]
    WAIT --> TRY
    RETRY -->|"Exhausted"| REC["Recoverer / final decision"]
    REC --> R
    R --> DLX{"DLX configured?"}
    DLX -->|"Yes"| DLQ[("Dead-letter queue")]
    DLX -->|"No"| DROP["Message may be discarded"]
```

### 11.1. Retry Advice Must Not Be Confused with Requeue

When Spring Retry (if integrated) retries the method multiple times **within the same delivery**, the message may remain unacked. Only after retries finish does the error handler/recoverer decide what happens to the delivery.

For systems with bounded retries, Spring AMQP's `RejectAndDontRequeueRecoverer` expresses **after retries fail, reject without requeueing**. Do not confuse it with `RepublishMessageRecoverer`, which **publishes a new message** to a designated exchange/queue upon recovery under different guarantees and conditions.

Depending on version, retry interceptors can be stateless or stateful, backed by retry policies and backoff policies. Retry designs must control side effects, cap attempts, and avoid turning permanent errors into bursts of database or API requests.

### 11.2. Use a DLQ for Investigation, Not Necessarily Automatic Retries

A DLQ can serve to:

- Hold schema-invalid messages so developers can fix the producer.
- Hold messages needing manual reconciliation with business records.
- Store messages that failed after retries to inspect root causes and decide on replay.

**Never automatically replay every DLQ message back to the main queue** without fixing the root cause and setting limits. Uncontrolled replays can create a **main queue → DLQ → main queue** loop.

### 11.3. Do Not ACK Before Determining the Business Outcome

In `AUTO` mode, an error swallowed by code lets the method return normally; the container may **ACK** the message even though business logic failed:

```java
// Anti-pattern prone to losing messages when code only logs and ignores failures.
@RabbitListener(queues = "orders.inbox", ackMode = "AUTO")
public void wrong(String payload) {
    try {
        process(payload);
    } catch (Exception ex) {
        log.error("Failed", ex);
        // Not rethrown: container may ACK.
    }
}
```

Replace with classification logic:

```java
@RabbitListener(queues = "orders.inbox", ackMode = "AUTO")
public void correct(String payload) {
    try {
        process(payload);
    } catch (InvalidOrderEventException ex) {
        throw new AmqpRejectAndDontRequeueException(
                "Invalid event", ex);
    }
    // Other transient errors are handled by retry/error strategy.
}
```

Both snippets assume `process`, `log`, and `InvalidOrderEventException` exist, and are meant to compare error-handling intent—not to run simultaneously as two listeners on one queue.

## 12. When Does Rejecting Without Requeueing Still Risk Data Loss?

Throwing this exception and configuring a DLX do not guarantee **end-to-end exactly-once** or eliminate every data-loss scenario:

| Scenario | Risk | Additional Design Needed |
|---|---|---|
| Queue has no DLX | Message is discarded after reject without requeue | Declare DLX/DLQ or persist errors via a separate mechanism |
| DLX has no matching binding | No DLQ receives dead-letters | Check topology, permissions, routing keys |
| DLQ full or dead-lettering fails | No guarantee the message is retained as expected | Monitor DLX/DLQ, choose suitable queue type/policy |
| Consumer partially succeeds then rejects | Side effect already occurred; replay may duplicate | Transaction boundaries and idempotency |
| Schema error because consumer has not upgraded yet | Prematurely rejecting data a newer version would support | Versioning, quarantine/replay after migration |
| Consumer already ACKed before detecting error | Subsequent exceptions cannot revive an ACKed delivery | Place ACK strictly at completion boundary |
| Connection lost during error handling | Uncertain whether broker received ACK/NACK | Redelivery-safe processing and metrics |

For financial/order events, carry a stable **business event ID** so consumers and replay workflows never repeat side effects. `deliveryTag` is not a business ID: it belongs solely to one consumer channel.

## 13. Observing and Diagnosing Rejected Messages

### 13.1. RabbitMQ Management and CLI

After running the demo, open Management at `http://localhost:15672` and inspect `Ready` and `Unacked` counts on both the source queue and DLQ.

If your environment allows running `rabbitmqctl` on the broker:

```bash
rabbitmqctl list_queues -p / name consumers messages_ready messages_unacknowledged
```

To verify a bad message truly got dead-lettered:

1. Check **listener logs** for the rejection reason.
2. Check the **input queue** is no longer redelivering the same message in a loop.
3. Check the **DLX** exists, has the right type, and has a binding to the DLQ.
4. Check the **DLQ** holds the message (assuming no other consumer took it).
5. Inspect dead-letter metadata such as `x-death` and body contents in a test environment.

Do not rely solely on `Ready=0` on the input queue: the message could have been ACKed, taken by a consumer, dead-lettered, or dropped.

### 13.2. Structured Logging

An error event log might contain:

```text
eventId=order-42
queue=demo.reject.orders
receivedRoutingKey=order.created
errorClass=InvalidOrderEventException
errorCategory=PERMANENT
requeueDecision=false
expectedDeadLetterQueue=demo.reject.dead
```

The **`expectedDeadLetterQueue`** field only indicates the **topology's expected target**, not proof the message reached the DLQ. Observe the broker/target queue directly.

Never log full payloads or tokens in headers when messages contain sensitive data. In metrics, avoid using event IDs as high-cardinality unbounded tags.

### 13.3. Suggested Metrics

| Suggested Metric | Purpose |
|---|---|
| `consumer_invalid_message_total` | Count messages identified as invalid data/schema |
| `consumer_reject_no_requeue_total` | Track reject-without-requeue decisions |
| `consumer_transient_failure_total` | Separate transient failures |
| `consumer_retry_exhausted_total` | Track exhausted retries |
| `queue_dead_letter_ready` | Backlog in the DLQ |
| `consumer_processing_duration` | Processing time per delivery |
| `consumer_redelivered_total` | Deliveries marked redelivered by broker |

These names are **suggested observability conventions**, not metrics automatically emitted under these exact names by Spring Boot. Use Micrometer, RabbitMQ dashboards, and event ID tracing to connect reception and recovery milestones.

## 14. Common Issues and How to Fix Them

| Symptom | Likely Cause | Fix |
|---|---|---|
| Throwing `AmqpRejectAndDontRequeueException` yet no message appears in DLQ | Queue lacks DLX, wrong binding/routing key, or missing target queue | Check broker topology, permissions, and DLQ status |
| Message keeps looping continuously | Exception caught/swallowed, method returns normally, or another retry/republish flow is active | Check exception chain, ack mode, retry interceptor, and publish source |
| All database errors go to DLQ | Catch-all throwing ARADRE | Catch only permanent errors; use retry/backoff for transient ones |
| Invalid JSON syntax but `try/catch` inside handler never runs | Conversion failed before method invocation | Configure/check error handler fatal strategy |
| Throwing exception in `NONE` does not dead-letter | Broker already auto-acked delivery | Choose `AUTO`/`MANUAL` when reliable ack/reject is needed |
| `MANUAL` forgets ACK/reject, `Unacked` climbs | Application owns ACK but misses a code branch | Add explicit ACK/NACK/reject; test all error paths |
| `unknown delivery tag` | ACK/NACK on wrong channel or twice for same tag | Ensure a single owner and a single decision per delivery |
| Set `default-requeue-rejected: false` yet an exception still requeues | Special exception, retry advice, or another policy intervened | Check `ImmediateRequeueAmqpException` and container error policy |
| DLQ consumer also fails continuously | Replay/DLQ consumer cannot process payload | Quarantine, cap retries, avoid DLX cycles |
| Message enters DLQ without old routing key | DLX rewrote routing key upon dead-lettering | Carry event ID/original routing key in application contract |
| Message with `x-death` gets dropped in a later pass | Error handler/policy applies special handling to dead-lettered fatals | Inspect `ConditionalRejectingErrorHandler` config and Spring AMQP version |
| Retry resolves error but causes duplicate side effects | Partial work succeeded before retry | Idempotency, transaction boundaries, data reconciliation |
| `channelTransacted` behaves unexpectedly | Channel transactions affect ACK/NACK timing | Test with the actual transaction mode and rollback policy |

### 14.1. Pre-Production Checklist

- [ ] Defined **permanent** vs. **transient** errors without using catch-all rejects.
- [ ] Listener uses an ack mode supporting rejection decisions (**usually AUTO**, or carefully designed MANUAL).
- [ ] Queues have valid DLX/DLQ when messages must be retained, with assigned DLQ monitoring ownership.
- [ ] Verified `defaultRequeueRejected`, retry advice, error handlers, and exception strategies together on the listener container.
- [ ] No infinite requeue/dead-letter/replay loops exist on the main queue.
- [ ] Business event ID, idempotency, schema versioning, and bad-data handling paths are in place.
- [ ] Tested **pre-listener** conversion failures, **in-listener** business errors, and transient infrastructure failures.
- [ ] Tests verify a reject-without-requeue never turns into a successful ACK.
- [ ] Observability covers DLQ backlog, reject counts, and recovery duration.
- [ ] Sensitive message payloads/headers are excluded from logs and metric labels.

## 15. Self-Check Exercises

### Question 1. Does This Exception Automatically Create a DLQ?

A listener throws:

```java
throw new AmqpRejectAndDontRequeueException(
        "Validation failed");
```

The source queue has no dead-letter exchange. Is the message guaranteed to land in an error queue?

**Answer:** No. The exception requests **not requeueing**, but it does not create a DLX/DLQ. Without a valid broker dead-letter route, the message may be dropped.

### Question 2. Default Requeue Is True—Does the Exception Still Take Effect?

The container sets `defaultRequeueRejected=true`. An `AUTO` listener throws `AmqpRejectAndDontRequeueException` on a bad payload. Will this message be requeued by default?

**Answer:** Along the normal exception-handling path, **no**. This specific exception signals **reject without requeue**, overriding the default requeue intent for that failure.

### Question 3. Distinguishing Permanent vs. Transient Failures

Message A is missing `orderId`; message B is valid, but the database temporarily disconnects. Which case should throw `AmqpRejectAndDontRequeueException`?

**Answer:** Case A is the right fit because **redelivering the same body will never produce an `orderId`**. Case B should usually use bounded retries with backoff and a fallback recovery path if retries are exhausted.

### Question 4. Can This Exception Fix JSON Converter Failures?

A listener declares `@RabbitListener public void handle(OrderCreated event)` and the converter throws before calling the method. Will a `try/catch` inside `handle` run?

**Answer:** No. The error happens before the method is invoked; configure an appropriate **listener container error handler/fatal strategy** and DLX.

### Question 5. Should You Throw This Exception in `NONE` Mode to Move Failed Messages to a DLQ?

**Answer:** No. `NONE` corresponds to RabbitMQ `autoAck=true`, where the broker does not wait for acknowledgements. To reject/requeue based on processing outcomes, use `AUTO` or properly designed `MANUAL`.

### Question 6. Why Not Catch Every Exception and Reject?

**Answer:** Because **transient** errors can succeed on a retry, such as HTTP 503, network timeouts, or database deadlocks. Rejecting immediately wastes recovery opportunities and can flood the DLQ.

### Question 7. Does `requeue=false` Mean Processing Succeeded and ACKed?

**Answer:** No. ACK signals completion per consumer policy, whereas reject/NACK with `requeue=false` signals **refusing the delivery** and not returning it to the source queue. They are opposite outcomes and must never be merged into a single "success" metric.

### Question 8. Application Retries Tried Three Times Before Rejecting. Will `x-death` Always Record Three Entries?

**Answer:** No. Three in-memory retries on the same delivery **do not produce three dead-letter events**. `x-death` tracks broker dead-lettering history under its own rules.

### Question 9. In `MANUAL` Mode, Code Calls `basicReject(tag, false)` and Then Throws `AmqpRejectAndDontRequeueException`. What Is the Risk?

**Answer:** The container/error handler may try to process the already-rejected delivery again, causing **double acknowledgement** or channel errors. Maintain a single owner for each ACK/NACK/reject decision.

### Question 10. Why Test DLX Alongside Exception Unit Tests?

**Answer:** Unit tests prove the listener throws the right exception. Whether the message actually reaches the DLQ depends on **RabbitMQ topology, binding keys, queue arguments/policies, broker state, and container configuration**. Integration tests against a production-like broker are essential.

### Extended Practice Exercises

1. Run the demo with `default-requeue-rejected: true` and verify `INVALID:no-id` is rejected without requeueing and appears in `demo.reject.dead`.
2. In the lab environment, temporarily remove the DLX from a new test queue; send a bad message and observe that **no DLQ is created automatically**.
3. Add a simulated database failure case and configure bounded retries before deciding to reject. Avoid creating a continuous requeue loop.
4. Send malformed JSON to a listener accepting a DTO; verify the exception comes from the **converter** rather than in-method validation.
5. Attach `eventId` and `schemaVersion` in application headers, then verify that metadata is preserved and interpreted properly in the DLQ.
6. Design a safe replay workflow: replay only after fixing the root cause, enforce idempotency, and cap replay attempts.

## 16. References

- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handlers, fatal exceptions, and reject/requeue decisions.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `defaultRequeueRejected`, `AcknowledgeMode`, and related settings.
- [Spring AMQP — Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, error handling, and asynchronous consumption.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.reject`, `basic.nack`, and requeue semantics.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, queue policies, routing keys, and dead-letter triggers.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack` and how RabbitMQ handles the requeue flag.

## Key Takeaways

- **`AmqpRejectAndDontRequeueException`** signals **failures where the exact same message should not be redelivered from the current queue**; in an `AUTO` listener, it directs the container to reject/NACK with `requeue=false`.
- **The exception does not create a DLQ on its own.** Only a valid DLX/binding routes dead-letters to another queue; without it, messages may be discarded.
- **`defaultRequeueRejected`** is the container's default policy; this specific exception overrides that decision for identified failures. Error handlers and fatal strategies also affect errors occurring before the listener runs.
- **Do not apply mechanically to MANUAL or NONE**: MANUAL needs an explicit ACK/NACK owner, while NONE uses broker auto-ack and has no unacked deliveries to reject like AUTO.
- **Classify errors before rejecting**: permanent data errors usually go to DLQ/quarantine; transient infrastructure errors need bounded retries with backoff and idempotency.
- Reliable asynchronous processing requires coordinating **RabbitTemplate, `@RabbitListener`, routing, consumer acknowledgements, retries, dead-lettering, transactions, publisher confirms/returns, and observability**.
