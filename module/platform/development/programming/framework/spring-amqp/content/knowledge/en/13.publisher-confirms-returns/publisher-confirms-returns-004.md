# ConfirmCallback and CorrelationData for Each Publish Attempt

A Spring Boot application calls `RabbitTemplate.convertAndSend(...)` to emit an `order.created` event. The call returns normally, yet that does not prove RabbitMQ processed the publish, that the message entered the right queue, or that a consumer completed its work. When an application sends thousands of messages concurrently, each send needs a distinct identifier to know **which publish was ACKed by the broker, which was NACKed, which was unroutable, and which has an uncertain outcome**.

Spring AMQP solves producer-side observability using **publisher confirms**, `RabbitTemplate.ConfirmCallback`, and `CorrelationData`. Each publish can carry its own `CorrelationData`; when the broker responds, the application correlates the ACK/NACK back to that specific send. Combining this with publisher returns and the `mandatory` option detects messages that reached an exchange but had no destination queue.

This lesson belongs to the **Confirms and Returns** chapter of the **SPRING_AMQP** module. The examples use RabbitMQ AMQP 0-9-1 with `RabbitTemplate`, `DirectExchange`, queues, bindings, and `@RabbitListener`. The focus is **`ConfirmCallback` and `CorrelationData` for each publish attempt**, while clearly distinguishing publisher confirms from consumer acknowledgements, retries, dead-lettering, transactions, and business consistency.

After this lesson, you will be able to:

1. Correctly read the `confirm(CorrelationData, boolean ack, String cause)` callback.
2. Create a unique `CorrelationData` per send and relate it to event ID and attempt ID.
3. Configure `publisher-confirm-type: correlated`, `publisher-returns`, and `template.mandatory`.
4. Distinguish ACK, NACK, `NO_ROUTE` return, synchronous exceptions, and timeouts.
5. Use `CorrelationData.getFuture()` to track the outcome of a single send; combine return data with confirms.
6. Design publish state, retries, and observability safely under concurrent send calls.
7. Understand why publisher confirms must pair with outbox, idempotency, and consumer ACKs to build reliable asynchronous systems.

## 1. Why Can't We Rely on `convertAndSend` Returning?

In AMQP 0-9-1, sending a message over a connection/channel and the broker processing it are asynchronous steps. When calling:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "order-1001");
```

we only know that the API call did not throw a synchronous error at that instant. The broker may fail after the client starts publishing, the exchange may have no matching binding, or consumers may be paused.

A typical path:

```mermaid
sequenceDiagram
    participant P as Producer / RabbitTemplate
    participant X as RabbitMQ exchange
    participant Q as RabbitMQ queue
    participant C as @RabbitListener
    P->>X: basic.publish(message, routingKey)
    X->>Q: Route if binding matches
    X-->>P: Publisher confirm ACK/NACK
    Q->>C: Deliver message
    C->>C: Business processing
    C-->>Q: Consumer ACK (if successful)
```

The confirmation steps answer **different questions**:

| Mechanism | Source | Meaning |
|---|---|---|
| `convertAndSend(...)` returns | Producer code | API call completed on the application side; does not mean the message entered a queue |
| **Publisher confirm ACK** | Broker → producer | Broker confirmed it processed the publish under applicable broker/queue guarantees |
| **Publisher confirm NACK** | Broker/framework → producer | Publish was not successfully confirmed; `cause` may provide additional detail |
| **Publisher return** | Broker → producer | Message was not routed to a queue under `mandatory`/returns rules |
| **Consumer ACK** | Consumer → broker | Consumer confirmed the delivery was processed per its logic |

**A publisher ACK is not a consumer ACK.** The broker can confirm a publish while the message sits in a queue for hours. A producer cannot use publisher confirms to conclude that an email was sent, inventory was updated, or an invoice was created.

## 2. How Can Confirms, Returns, and Errors Combine?

A direct exchange named `orders.events` has a binding `order.created` to queue `orders.created.q`. Consider these scenarios:

| Situation | Publisher confirm | Publisher return | Interpretation |
|---|---|---|---|
| Exchange exists, binding matches, broker accepts publish | Usually ACK | None | Message was processed by the broker, though consumer processing is not guaranteed |
| Exchange exists, **no** matching queue, `mandatory=true` | Can still ACK | Present, usually `NO_ROUTE` | Broker processed the publish, but message **did not reach a destination queue** |
| Exchange does not exist | May NACK / channel error; check cause | Not a normal `NO_ROUTE` return | Exchange error; broker may close the channel |
| Connection lost before producer receives confirm | No definitive result observed | May not be seen | Broker may have received the message; producer-side state is **unknown** |
| Listener throws an exception after routing | Confirm may already have ACKed | Not a routing error | Handled via consumer retry, reject/NACK, DLQ |

The trickiest point: **`confirm.ack=true` and `returned != null` can appear together for the same publish**. If you only check ACK and mark "delivered to queue", the application will misreport messages that had no destination.

Conversely, `NACK` and `Return` are not two names for the same error. NACK pertains to the broker confirming the publish; return reflects that no route to a queue existed under the requested conditions.

## 3. Enabling Correlated Publisher Confirms in Spring Boot

With Spring Boot using RabbitMQ AMQP 0-9-1, configure:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Three important properties:

- `publisher-confirm-type: correlated` enables per-send correlated confirms so `RabbitTemplate` passes back `CorrelationData` in callbacks or completes futures.
- `publisher-returns: true` enables receiving messages returned by the broker via `ReturnsCallback` and `CorrelationData` when applicable.
- `template.mandatory: true` instructs the broker to return unroutable messages per AMQP semantics; without it, messages with no destination can be dropped without notifying the producer.

**Enabling YAML alone is not enough**: the application must register callbacks, read futures, or both to actually process outcomes, and implement timeout, retry, and state persistence logic.

### 3.1. Choosing the Right Dependency for Your Spring Boot Version

The examples here target **Spring Boot 4.2.x + RabbitMQ AMQP 0-9-1**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
}
```

With **Spring Boot 3.x or 4.0–4.1**, the RabbitMQ AMQP 0-9-1 starter is usually:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

In **Spring Boot 4.2**, `spring-boot-starter-amqp` shifted to supporting **generic AMQP 1.0**; to keep `RabbitTemplate` and `@RabbitListener` for RabbitMQ AMQP 0-9-1, use `spring-boot-starter-rabbitmq`. This is a Boot packaging change and does not alter `ConfirmCallback` semantics.

Classes in these examples are imported from `org.springframework.amqp.*`, not generic AMQP 1.0 APIs. When building your project, use the BOM/dependency management of your chosen Boot version.

### 3.2. Requirements for Callbacks to Work

`ConfirmCallback` requires a `RabbitTemplate` backed by a connection factory with confirm type **`CORRELATED`**. If you create your own connection factory or template instead of using Boot auto-configuration, ensure their configuration matches.

Enabling `publisher-confirm-type: simple` is a different mechanism suited to certain scoped operations; it does **not** replace correlated confirms when the goal is tracking per-send outcomes via `CorrelationData`.

Watch out when multiple `RabbitTemplate` beans exist: properties or callbacks set on template A do not guarantee template B has the same configuration. Verify which template is actually injected into your producer.

## 4. ConfirmCallback: Observing ACK/NACK for Each Send

`RabbitTemplate`'s callback has the signature:

```java
void confirm(
        CorrelationData correlationData,
        boolean ack,
        String cause);
```

Meaning:

| Parameter | Explanation |
|---|---|
| `correlationData` | Object attached by the producer; may be `null` if the publish omitted correlation data |
| `ack` | `true` if the broker sent ACK; `false` on NACK or framework-detected confirm failure |
| `cause` | Reason detail if available, typically relevant on NACK; may be `null` |

Example bean registering callbacks on the template:

```java
package com.example.confirm;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public final class PublisherConfirmCallbacks {
    private static final Logger log =
            LoggerFactory.getLogger(PublisherConfirmCallbacks.class);

    public PublisherConfirmCallbacks(RabbitTemplate rabbitTemplate) {
        rabbitTemplate.setConfirmCallback((data, ack, cause) -> {
            String attemptId = data == null
                    ? "unknown" : data.getId();

            if (ack) {
                log.info("BROKER_ACK attemptId={}", attemptId);
            } else {
                log.warn("BROKER_NACK attemptId={} cause={}",
                        attemptId, cause);
            }
        });

        rabbitTemplate.setReturnsCallback(returned -> {
            String attemptId = returned.getMessage()
                    .getMessageProperties().getMessageId();

            log.warn(
                    "PUBLISH_RETURN attemptId={} exchange={} key={} "
                    + "replyCode={} replyText={}",
                    attemptId,
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyCode(),
                    returned.getReplyText());
        });
    }
}
```

The bean above is for **diagnostics and observation**. It only logs; it should not be treated as durable publish state management. To make accurate business decisions, persist send state by attempt ID, accounting for returns, confirms, and timeouts.

**Only one `ConfirmCallback` and one `ReturnsCallback` are supported per `RabbitTemplate`.** Do not let multiple components call `setConfirmCallback(...)` and overwrite one another. A single owner should hold the callback and dispatch notifications to interested components.

### 4.1. Callbacks Do Not Run Synchronously on the HTTP Thread

When calling `convertAndSend(...)`, do not expect `ConfirmCallback` to have executed before the next line of code. Callbacks trigger when asynchronous confirmation results arrive. Multiple publishes may be in flight concurrently, and callback arrival order does not necessarily match business ordering.

Callbacks should perform **fast, thread-safe, non-blocking work**: recording metrics, pushing state into an internal work queue, or handing off to a dedicated worker. Avoid slow database queries, long lock waits, heavy blocking I/O, or sleeping inside the callback.

In modern Spring AMQP, confirm/return callbacks execute on the connection factory's executor; however, that does not make heavy callback work free. Slow callbacks delay confirm processing and increase the backlog of unresolved publishes.

### 4.2. Why Must `correlationData == null` Be Handled?

Not every `RabbitTemplate.convertAndSend(...)` overload accepts `CorrelationData`. If another code path sends a plain message without correlation, the callback will receive `null`. Therefore:

- Never call `data.getId()` before checking `data != null`.
- Standardize producers so every tracked message passes `CorrelationData`.
- Alert or count un-correlated confirms if they indicate an unexpected send path.

## 5. CorrelationData: One Instance Per Publish

`CorrelationData` is the Spring AMQP object that ties broker outcomes back to the original publish call. Basic pattern:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData correlation =
        new CorrelationData("send-attempt-0001");

rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "order-1001",
        correlation);
```

**Each publish needs its own `CorrelationData`** when tracking individual outcomes. If sending 100 messages, create 100 separate instances, attaching one to each message. Never reuse an in-flight `CorrelationData` across concurrent publishes.

### 5.1. Distinguishing Event ID and Attempt ID

A business message may be republished if the first attempt received no confirm. Two identifiers are needed:

| Identifier | Meaning | When retrying |
|---|---|---|
| **Event ID** | Business identity of an event that occurred | **Keep constant** so consumers can deduplicate |
| **Attempt ID** | Identity of a **single publish attempt** | **Generate a new one** per attempt to distinguish ACK/NACK/timeout |
| `CorrelationData.id` | ID linking a confirm to a send call | Should use the attempt ID |
| AMQP `messageId` | Metadata attachable in message properties | Can hold the attempt ID or an agreed identifier |
| `correlationId` in AMQP message properties | Wire metadata, often used for request/reply or tracing | Not synonymous with `CorrelationData.id` |

Example:

```text
eventId     = evt-42      (kept constant across attempts)
attemptId-1 = send-001    (timed out, outcome unknown)
attemptId-2 = send-002    (received broker ACK)

Both attempts may have delivered the same evt-42 event to the broker.
The consumer must recognize eventId to avoid applying business logic twice.
```

**`CorrelationData.id` is not itself an AMQP message header**. It is client-side correlation data inside Spring AMQP. If you want consumers or return callbacks to see a corresponding ID in message properties, explicitly set `messageId`/headers per a clear contract.

### 5.2. `CorrelationData()` Without Passing an ID

Spring AMQP supports the `new CorrelationData()` constructor. In modern APIs, if no ID is supplied, the framework generates a unique ID automatically when needed. However, in applications with outboxes and tracking tables, it is usually better to **pass an explicit ID** to correlate logs, publisher outcomes, and database state.

Never use a shared mutable field such as `currentCorrelationId` to guess which message was confirmed. When multiple threads publish, that variable may already point to another message before the callback runs.

## 6. Complete Spring Boot Example: Per-Send Confirmation

This example sets up the topology, a publisher creating a distinct `CorrelationData` per send, logging callbacks, and a listener handling the valid routing key.

### 6.1. Starting RabbitMQ

Use Docker for a test environment:

```bash
docker run -d --rm --name rabbitmq-confirms-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

Endpoints:

- RabbitMQ AMQP connection: `localhost:5672`.
- Management UI: `http://localhost:15672`.
- Test credentials: `demo` / `demo-local-only`.

Do not use these demo credentials or port exposure in production. Real applications should use dedicated producer/consumer permissions, secrets management, and TLS where appropriate.

Configure `application.yml` as shown in section 3. Place the Java classes under package `com.example.confirm` and use the starter matching your Boot version.

### 6.2. Exchange, Queue, and Binding

Create `RabbitRoutes.java`:

```java
package com.example.confirm;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitRoutes {
    public static final String EXCHANGE = "confirm.orders.direct";
    public static final String QUEUE = "confirm.orders.created.q";
    public static final String KEY = "order.created";

    @Bean
    DirectExchange ordersDirectExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue createdQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding orderCreatedBinding(
            Queue createdQueue,
            DirectExchange ordersDirectExchange) {
        return BindingBuilder.bind(createdQueue)
                .to(ordersDirectExchange)
                .with(KEY);
    }
}
```

Spring Boot and `RabbitAdmin` normally declare these topology beans on the broker upon connecting. An existing exchange and valid binding are prerequisites for observing the confirm ACK **without return** case in this lab.

### 6.3. Per-Attempt Publish Outcome

Create record `PublishOutcome.java`:

```java
package com.example.confirm;

public record PublishOutcome(
        String eventId,
        String attemptId,
        Status status,
        String detail
) {
    public enum Status {
        CONFIRMED_ROUTED,
        RETURNED_UNROUTABLE,
        NACKED,
        UNKNOWN
    }
}
```

Status meanings:

- `CONFIRMED_ROUTED`: broker ACKed and no return was observed under this lab's configuration. It does **not** mean the consumer finished processing.
- `RETURNED_UNROUTABLE`: broker reported the message had no route to a queue under return rules.
- `NACKED`: publisher negative confirmation received.
- `UNKNOWN`: no definitive conclusion due to connection error, missing confirm, or tracking failure; does **not** mean the message definitely wasn't published.

In production, persist status alongside timestamps, error details, attempt counts, and retry metadata in durable storage rather than keeping records solely in memory.

### 6.4. Publisher Returning a Future per Message

Create `ConfirmedOrderPublisher.java`:

```java
package com.example.confirm;

import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CompletableFuture<PublishOutcome> publish(
            String eventId, String routingKey) {

        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);
        CompletableFuture<PublishOutcome> outcome =
                new CompletableFuture<>();

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                outcome.complete(new PublishOutcome(
                        eventId, attemptId,
                        PublishOutcome.Status.UNKNOWN,
                        String.valueOf(error)));
                return;
            }

            // Return is read from the exact attempt's correlation.
            ReturnedMessage returned = correlation.getReturned();

            if (!confirm.ack()) {
                outcome.complete(new PublishOutcome(
                        eventId, attemptId,
                        PublishOutcome.Status.NACKED,
                        confirm.reason()));
            } else if (returned != null) {
                outcome.complete(new PublishOutcome(
                        eventId, attemptId,
                        PublishOutcome.Status.RETURNED_UNROUTABLE,
                        returned.getReplyText()));
            } else {
                outcome.complete(new PublishOutcome(
                        eventId, attemptId,
                        PublishOutcome.Status.CONFIRMED_ROUTED,
                        "Broker ACK, no return observed"));
            }
        });

        try {
            rabbitTemplate.convertAndSend(
                    RabbitRoutes.EXCHANGE,
                    routingKey,
                    eventId,
                    message -> {
                        // Message ID in AMQP properties, for return tracing.
                        message.getMessageProperties()
                                .setMessageId(attemptId);
                        message.getMessageProperties()
                                .setHeader("event-id", eventId);
                        return message;
                    },
                    correlation);
        } catch (AmqpException sendError) {
            // Even a synchronous error does not prove the broker
            // never received the message if failure occurred mid-send.
            outcome.complete(new PublishOutcome(
                    eventId, attemptId,
                    PublishOutcome.Status.UNKNOWN,
                    sendError.getMessage()));
        }

        return outcome;
    }
}
```

This is an **asynchronous** example: `publish(...)` returns a `CompletableFuture<PublishOutcome>` that may complete after the send call returns. Callers must consume the future result rather than ignoring it and claiming publish success.

**API Note:** in Spring AMQP 4.x, `CorrelationData.getFuture()` returns `CompletableFuture<CorrelationData.Confirm>`; `Confirm` is a record with `ack()` and `reason()`; returned messages are retrieved via `CorrelationData.getReturned()`. Older articles may use `isAck()`, `getReason()`, or `getReturn()`; always check the API for the exact version you are compiling against.

### 6.5. Listener Reading Messages

Create `OrderListener.java`:

```java
package com.example.confirm;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    @RabbitListener(queues = RabbitRoutes.QUEUE)
    public void handle(String eventId) {
        System.out.println("Consumer received eventId=" + eventId);
    }
}
```

The listener receives `String` messages arriving on the matching routing key. In Spring's standard `AUTO` acknowledgement mode, the container ACKs once the handler method succeeds.

The listener running and logging **does not participate in computing `PublishOutcome` on the producer**. The publisher confirms one leg with the broker; the consumer acknowledges a separate leg.

### 6.6. Running Two Sends to Compare

Create `ConfirmDemoApplication.java`:

```java
package com.example.confirm;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ConfirmDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfirmDemoApplication.class, args);
    }

    @Bean
    CommandLineRunner publishTwoEvents(
            ConfirmedOrderPublisher publisher) {
        return args -> {
            publisher.publish("evt-100", "order.created")
                    .thenAccept(result -> System.out.println(
                            "FIRST: " + result));

            publisher.publish("evt-101", "order.unknown")
                    .thenAccept(result -> System.out.println(
                            "SECOND: " + result));
        };
    }
}
```

The two publishes have **two distinct attempt IDs**, despite using the same `RabbitTemplate` and exchange.

Expected behavior when RabbitMQ/topology is ready:

| Attempt | Routing key | Expected signals |
|---|---|---|
| Attempt 1 | `order.created` | Confirm ACK, no return, outcome `CONFIRMED_ROUTED`; listener receives `evt-100` |
| Attempt 2 | `order.unknown` | Broker returns `NO_ROUTE` and can still confirm ACK, outcome `RETURNED_UNROUTABLE`; listener does not receive `evt-101` |

Callback and future logs may appear out of `FIRST`/`SECOND` order. Business ordering and error handling must never depend on console log ordering.

If `template.mandatory` or `publisher-returns` is disabled, the send with the bad routing key can still be ACKed without the application observing a return. That is why **all three** configuration properties must be verified.

## 7. ConfirmCallback vs. CorrelationData.getFuture(): How Should They Be Used?

Both APIs support confirmation tracking, with different strengths.

| Approach | Best when | Things to watch |
|---|---|---|
| `RabbitTemplate.setConfirmCallback(...)` | You want a single template-wide confirm entry point for metrics/logs or coordinating multiple publishers | One callback per template; avoid overwriting, handle `correlationData == null` |
| `CorrelationData.getFuture()` | You want a per-attempt result handle tied to pending state | One `CorrelationData` per send; avoid holding pending futures indefinitely |
| `RabbitTemplate.setReturnsCallback(...)` | You want centralized logging or handling for returned messages | Only one callback per template; return does not mean NACK |
| `CorrelationData.getReturned()` | You want to pair returns directly with their confirm future/correlation | Requires returns/mandatory enabled and unique correlation |

You can register a global callback **while also** using per-send futures to classify outcomes. However, if both places update the database or trigger retries, you risk executing actions twice. Designate **one single place responsible for deciding final state**, with other hooks only observing or forwarding data.

### 7.1. When Does the Future Complete?

When the broker sends a publisher confirm, Spring completes the corresponding future. An application can use:

```java
CorrelationData data = new CorrelationData("attempt-123");

rabbitTemplate.convertAndSend(
        "confirm.orders.direct",
        "order.created",
        "evt-123",
        data);

data.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        System.err.println("No confirmed outcome: " + error);
    } else {
        System.out.println("brokerAck=" + confirm.ack()
                + " cause=" + confirm.reason());
    }
});
```

`whenComplete(...)` does not block the calling thread. If you need to wait explicitly, use `get(timeout, unit)` or `orTimeout(...)` with an appropriate timeout. Understand that **timeouts are application-side**: they only mean the app did not receive an outcome in time, not that the broker definitely did not persist the message.

### 7.2. Ordering of Return and Confirm

In modern Spring AMQP, when correlated confirms and returns are both enabled, `CorrelationData` can hold the returned message. Spring ensures the return is attached to the correlation **before the confirm future completes**, when a message is returned under supported settings.

Therefore, the reliable check pattern is **waiting for the future to complete and then reading `correlation.getReturned()`** as in section 6.4. Never read `getReturned()` immediately after `convertAndSend(...)` and conclude `null` means the message was routed.

With global callbacks, Spring dispatches the return callback before the confirm callback per framework design; the documentation also notes timeout limits if a return callback blocks too long. This further reinforces keeping callbacks fast and avoiding sleeps or arbitrary shared-state reads.

### 7.3. CorrelationData Is Not a Message Store

`CorrelationData` and its futures live only in producer process memory. If the JVM dies after the broker received a message but before the confirm arrived, in-memory state cannot recover accurately.

For important events, maintain:

- A durable business record of the event (typically via an outbox).
- A stable Event ID across retries.
- Distinct Attempt IDs to correlate each send's confirm.
- States such as pending, confirmed, failed/returned, retry-scheduled, plus error details.
- A verification/retry sweep after application restarts.

## 8. Failure Cases to Test Explicitly

### 8.1. Routing Key Matches No Binding

Keep existing exchange `confirm.orders.direct` and publish with `order.unknown`. With `mandatory=true` and returns active, the message enters no queue and triggers a return. The confirm can still be ACK.

**Correct conclusion:** ACK confirms the broker processed the publish; return proves there was no destination queue. Never run `if (ack) markSuccess()` before checking for a returned message.

### 8.2. Non-Existent Exchange

Intentionally publish to `confirm.orders.missing` in an isolated test call:

```java
CorrelationData data = new CorrelationData("attempt-missing-exchange");
rabbitTemplate.convertAndSend(
        "confirm.orders.missing",
        "order.created",
        "evt-missing",
        data);
```

A non-existent exchange can lead to a channel error, confirm NACK, or framework-detected failure depending on timing. Do not expect a `NO_ROUTE` publisher return, because the return case above applies to a **valid exchange with no matching queue route**.

**Correct conclusion:** distinguish a wrong exchange name from a wrong routing key using broker logs, channel shutdowns, and confirm/cause.

### 8.3. Connection Lost Before Receiving Confirm

The producer sends an event, then the network drops before the result arrives. Two important possibilities exist:

1. The broker never accepted the publish.
2. The broker processed the publish, but the confirm never reached the producer.

The application cannot tell them apart solely from "no ACK received". Therefore, **never mark the message as never sent**; use `UNKNOWN`/`PENDING`, controlled retries, and idempotent consumers.

### 8.4. Callback Received ACK, Yet Consumer Has Not Processed

Stop the listener, publish with a valid routing key. The producer can still receive a confirm ACK while the message sits ready in the queue. Only when the listener starts again does the consumer process it.

This test clearly shows that publisher confirms belong to the broker boundary, not downstream business completion.

### 8.5. Un-deserializable Message

Change the listener to expect JSON/DTOs, but send a malformed body. The broker can still ACK the publish once routed; the consumer will fail during message conversion. Listener retries, DLQs, and error handlers must handle this separately. `ConfirmCallback` does not report consumer deserialization errors.

## 9. High-Reliability Publish State Thinking

When a producer emits many events concurrently, callback logs alone are not enough to manage business workflows. A minimal state machine could look like:

```mermaid
flowchart TD
    A["READY<br/>event ready to send"] --> B["PENDING_CONFIRM<br/>new attemptId"]
    B -->|"Broker ACK; no return"| C["CONFIRMED_ROUTED"]
    B -->|"Publisher return present"| D["UNROUTABLE"]
    B -->|"NACK"| E["FAILED_ATTEMPT"]
    B -->|"Timeout / disconnect"| F["UNKNOWN"]
    D --> G["Fix topology / routing key<br/>or route to investigation"]
    E --> H["Retry with backoff,<br/>new attemptId"]
    F --> H
    H --> B
```

This diagram is a **suggested state design**, not built-in automatic Spring AMQP behavior. In systems with strict auditability, persist states in a database within appropriate transactions and run a sweeper for stale pending/unknown records.

### 9.1. State Transition Table

| Signal | Suggested state | Action |
|---|---|---|
| Preparing publish | `PENDING_CONFIRM` | Persist `eventId`, `attemptId`, deadline |
| Confirm ACK, no return | `CONFIRMED_ROUTED` | Record broker accepted publish; do not mark consumer complete |
| Return `NO_ROUTE` | `UNROUTABLE` | Check exchange/bindings; pause retries if config isn't fixed |
| Confirm NACK | `FAILED_ATTEMPT` | Record reason, apply backoff and bounded retry |
| No confirm before deadline | `UNKNOWN` | Keep event ID, retry safely without duplicate side effects |
| Consumer business ACK | Consumer-side state | Update processing result separately; do not mix with publisher confirm |

Never handle `UNROUTABLE` by infinitely retrying with **the same broken exchange/routing key**, because the root cause will not heal itself. For NACKs or timeouts, avoid aggressive retries that overload a struggling broker.

### 9.2. Why Is a Unique Attempt ID Needed?

Suppose event `evt-42` is sent twice:

```text
evt-42 / attempt-001 → timeout
evt-42 / attempt-002 → broker ACK
evt-42 / attempt-001 → late confirm arrives (or stale data recovered)

Rules to uphold:
- eventId = evt-42 for both sends
- attemptId differs per send
- only one business update for evt-42 on the consumer
- confirm recording must match the exact attemptId
```

If you only store a `lastPublishSucceeded` flag or reuse the same `CorrelationData` across attempts, a late callback can corrupt state. Separating the two IDs handles races across attempts.

## 10. Concurrency and Thread-Safe Callback Handling

`RabbitTemplate` is normally a singleton bean serving multiple publishing threads through `CachingConnectionFactory`. That does not make custom producer state automatically thread-safe.

Common pitfalls:

- Storing `currentCorrelationData` in a singleton field and overwriting it on the next request.
- Calling `setConfirmCallback(...)` on every send, overwriting the previous callback.
- Using a plain `HashMap` for pending attempts across multiple threads without synchronization.
- Reusing one `CorrelationData` across a publish loop.
- Inserting into a map without eviction on success, timeout, or restart.
- Blocking callbacks on slow database calls, stalling confirm processing.

If you need an in-memory pending map to correlate results:

```java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, PendingPublish> pending =
        new ConcurrentHashMap<>();
```

`ConcurrentHashMap` only makes map operations thread-safe; it **does not replace** an outbox or durable storage. On application restart, the map is lost. Enforce deadlines, cleanup sweeps, memory limits, and conditional state updates to handle late confirms.

### 10.1. Fast Callbacks and Avoiding Duplicate State Transitions

If both `ConfirmCallback` and `correlation.getFuture().whenComplete(...)` are registered, both can observe the **same** outcome. Do not let both trigger retries independently, or one NACK could spawn two new attempts.

A clean separation of concerns:

- Use `ConfirmCallback`/`ReturnsCallback` for standardized metrics and logging.
- Use per-`CorrelationData` futures to compute `PublishOutcome` and invoke a single state-management service.
- Have the state service validate transitions using `eventId`/`attemptId` so only one component schedules retries.

Alternatively, a single centralized callback can drive state transitions if every producer reliably attaches correlation data and the callback has access to the required state store.

### 10.2. Channel Cache and In-Flight Confirms

Publisher confirms are tied to AMQP channels. Modern Spring AMQP manages channels with outstanding confirms so they are not prematurely returned to the cache and closed by unrelated operations.

If `CachingConnectionFactory`'s cache size is too small, a high-load app may churn channels rapidly. Monitor channel count, open/close rates, pending confirms, and confirm latency; tune cache size, concurrency limits, and broker resources from measurements. Do not manually open/close raw `Channel` objects per message to bypass the template.

## 11. Publisher Confirms Do Not Replace Outbox, Transactions, or Consumer ACKs

For example, Order Service must insert an order into PostgreSQL and emit `order.created`:

```text
INSERT INTO orders (...)           -- database operation
RabbitTemplate.convertAndSend(...) -- RabbitMQ operation
```

These are two separate systems. If the DB commits and the publish fails, the order exists without an emitted event. If the publish succeeds and the DB rolls back, consumers receive an event for a non-existent order.

A **transactional outbox** closes this gap on the producer side by saving the order **and** an outbox event row within the same database transaction:

```mermaid
flowchart LR
    A["Order Service"] --> B[("DB transaction<br/>orders + outbox")]
    B --> C["Outbox publisher"]
    C --> D["RabbitTemplate<br/>CorrelationData attemptId"]
    D --> E{"RabbitMQ exchange"}
    E --> F[("Queue")]
    F --> G["Idempotent consumer"]
    C <-->|"Confirm / return status"| D
```

The outbox publisher tracks `CorrelationData` and confirm/return outcomes. When results are uncertain, it can retry with the **same event ID** and a **new attempt ID**. The consumer uses idempotency via the stable event ID and appropriate DB constraints to avoid creating duplicate invoices, double-deducting inventory, or repeating non-repeatable actions.

RabbitMQ channel transactions do not create an atomic distributed transaction spanning the database. Publisher confirms and outbox are complementary layers; do not describe them as absolute exactly-once guarantees.

### 11.1. Consumer ACKs and Retries Belong to Another Lifecycle

Once a message enters a queue, a listener may:

1. Process successfully and ACK.
2. Hit a transient error and perform bounded retries.
3. Hit a permanent error, reject/NACK, and dead-letter if DLX/DLQ is configured.
4. Persist data successfully but lose connection before ACKing, causing redelivery.

All four can occur **after** the producer already received a publisher confirm ACK. Consumer idempotency, DLQs, retries, and monitoring must be engineered on the consumer side rather than expected from `ConfirmCallback`.

## 12. Monitoring, Alerting, and Diagnostics

An application might publish steadily while callbacks are failing silently, or all messages are being returned due to misrouting. Monitor these metrics:

| Group | Metric | Signal |
|---|---|---|
| Publisher | Publish attempts/sec | Is the producer emitting events as expected? |
| Confirm | ACK/NACK counts and NACK rate | Is the broker confirming publishes successfully? |
| Latency | Time from publish to confirm | Network, disk, broker, or callback bottleneck? |
| Pending | Pending attempts, oldest unconfirmed age | Lost callbacks, timeouts, or backlog? |
| Return | `NO_ROUTE` count by exchange/routing key | Broken topology or routing keys? |
| Connection | Channel shutdowns, reconnects, heartbeat errors | Broker/network instability causing `UNKNOWN`? |
| Queue | Ready, unacked, publish/deliver/ACK rates | Are routed messages being processed in time? |
| Dead-letter | DLQ depth, retry/redelivery rates | Consumer conversion or business logic failures? |
| Tracing | `eventId`, `attemptId`, `correlationId` | Can an event be traced across send attempts? |

Never log raw payloads containing sensitive data inside `ConfirmCallback` or `ReturnsCallback`. For returned messages, logging exchange, routing key, reply code, event/attempt ID, and a hash or schema version suffices for most investigations.

### 12.1. Diagnosing Root Causes by Signal

| Symptom | Check first |
|---|---|
| Confirm ACK yet queue has no messages | Was there a `NO_ROUTE` return? Did a consumer already consume it? |
| Sudden spike in returns | Exchange names, routing keys, bindings, vhosts, topology changes |
| Confirm NACKs | Broker/network/channel errors, `cause`, resource alarms |
| Many timeouts yet broker still receives messages | Lost confirms on disconnect, stalled callback executor, outbox retries |
| Publisher normal yet consumer idle | Listener container state, consumer count, queue bindings, ACK/exceptions |
| Duplicate messages | Producer retries after `UNKNOWN` or consumer redeliveries; check idempotency |
| Null `CorrelationData` in `ConfirmCallback` | Which code path published without correlation? |
| Pending count not dropping | Uncompleted futures, callback exceptions, missing cleanup or timeout handling |

## 13. Common Mistakes

| Mistake | Correct understanding |
|---|---|
| "`convertAndSend` returned, so the broker safely persisted it." | Send call and publisher confirm are two distinct milestones |
| "`ack=true` means the message reached a queue." | You must also check publisher returns when an exchange has no matching binding |
| "`ack=true` means the consumer finished processing." | Consumer ACK is a separate mechanism |
| "Create a new `RabbitTemplate` per send." | Typically use one template and a distinct `CorrelationData` per attempt |
| "Register a new `ConfirmCallback` for every message." | Each template supports one callback; use correlation to distinguish sends |
| "`CorrelationData.id` automatically appears in AMQP headers." | Explicitly set headers/`messageId` if needed on the wire |
| "Reuse one `CorrelationData` across all retries." | Create a fresh correlation per attempt; keep the event ID constant |
| "No confirm received means definitely unpublished." | Outcome may be unknown; retries must be deduplicated |
| "Return and NACK are the same error." | Return is unroutable; NACK is a negative publisher confirm |
| "Increasing retries fixes a wrong routing key." | Fix the exchange/binding/routing key or escalate for investigation |
| "`ConfirmCallback` completes the database transaction." | Requires an outbox or dedicated consistency design |
| "Publisher confirms equal exactly-once." | Duplicate publishes and redeliveries can still occur |

## 14. Practical Exercises

### Exercise 1 — Decoding Outcomes

A publish has `ack=true`, `cause=null`, and `CorrelationData.getReturned()` contains `replyText=NO_ROUTE`. Determine the publish state and explain why it must not be marked "delivered to queue".

### Exercise 2 — Distinguishing IDs

Order Service emits `evt-900` with attempt `send-001`, which times out; it then resends the same event with attempt `send-002` and receives ACK. What should `CorrelationData.id`, `messageId`, and `eventId` be on each send? How does the consumer avoid processing twice?

### Exercise 3 — Callbacks Under High Load

A producer sends 10,000 messages through a singleton `RabbitTemplate`. A developer stores `CorrelationData currentData` in a singleton field and reads it inside `ConfirmCallback`. Why can IDs get mixed up? Fix the design to use per-send correlation data.

### Exercise 4 — Wrong Exchange vs. Wrong Routing Key

Publish to a non-existent exchange; then publish to an existing exchange with a non-matching routing key. Observe confirms, returns, channel errors, and queues. How can the two scenarios be diagnosed differently?

### Exercise 5 — Futures and Timeouts

Use `CorrelationData.getFuture()` to wait up to 5 seconds for a confirm in a lab. If 5 seconds elapse, what state should you store? Should you delete the outbox event? Why or why not?

### Exercise 6 — Confirms vs. Consumer Processing

Stop the listener, publish a message with a valid binding, and observe the publisher ACK. Then restart the listener. Explain what the producer knows and does not know at the moment the publisher confirm arrives.

### Exercise 7 — Outbox Design

Design an outbox table with `event_id`, `payload`, `status`, `attempt_id`, `attempt_count`, and `next_retry_at`. Write pseudocode for state transitions on confirm ACK, return, NACK, or missed confirm before deadline. Propose a way to prevent late callbacks from rolling state backward.

### Exercise 8 — Production Monitoring

Queues still hold messages while the producer reports rising `NO_ROUTE` rates. Which metrics and logs should you collect to pinpoint where messages went? Distinguish routing failures from consumer failures and propose appropriate alerts.

## 15. Version-Specific References

- [Spring AMQP — AmqpTemplate, correlated publisher confirms and returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `ConfirmCallback`, `ReturnsCallback`, `CorrelationData.getFuture()`, and return/confirm ordering contracts.
- [Spring AMQP 4.0 API — CorrelationData](https://docs.spring.io/spring-amqp/docs/4.0.0/api/org/springframework/amqp/rabbit/connection/CorrelationData.html): `getId()`, `getFuture()`, `getReturned()`.
- [Spring AMQP 4.0 API — CorrelationData.Confirm](https://docs.spring.io/spring-amqp/docs/4.0.0/api/org/springframework/amqp/rabbit/connection/CorrelationData.Confirm.html): `ack()` and `reason()` record accessors.
- [Spring AMQP 4.0 API — ReturnedMessage](https://docs.spring.io/spring-amqp/docs/4.0.0/api/org/springframework/amqp/core/ReturnedMessage.html): reply code, reply text, routing key, and exchange.
- [Spring Boot 4.2 — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): choosing the right RabbitMQ AMQP 0-9-1 starter.
- [Spring Boot 4.2 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes): starter renaming changes.
- [RabbitMQ — Publisher Confirms](https://www.rabbitmq.com/docs/confirms): nature of broker publish confirmations and differences from consumer acknowledgements.

## 16. Key Takeaways

- **`ConfirmCallback`** receives `CorrelationData`, `ack`, and `cause`, letting the producer identify **which send attempt** the broker outcome belongs to.
- **Unique `CorrelationData` per attempt** accurately pairs ACK/NACK under concurrent publishing. Use a **stable event ID** for business identity and a **new attempt ID** per retry.
- Configure `publisher-confirm-type: correlated` for per-message confirms; add `publisher-returns: true` and `template.mandatory: true` when unroutable message detection is required.
- **Publisher confirm ACK and return can happen together**. To verify whether a message lacked a destination queue, inspect returns rather than relying solely on ACK.
- **`CorrelationData.getFuture()`** tracks each publish and exposes returned messages within the same correlation; a timeout indicates an **uncertain** state, not proof the broker never received the message.
- **Callbacks are asynchronous observation hooks**. Never block them for long, never re-register them on every send, and never retain unbounded pending state in RAM.
- **End-to-end reliability** also requires consumer ACKs, retries/DLQ, outbox, idempotency, database transactions, and metrics. Publisher confirms only address the producer ↔ broker leg.

By tracking **ACK/NACK, returns, and uncertain states** per `CorrelationData`, a Spring AMQP application can make accurate retry decisions, troubleshoot routing failures, and prevent lost or duplicate event processing in asynchronous systems.
