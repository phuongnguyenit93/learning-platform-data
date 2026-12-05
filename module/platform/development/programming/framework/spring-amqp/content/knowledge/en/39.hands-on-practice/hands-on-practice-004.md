# Verifying Confirms, Returns, and Indeterminate Publish Outcomes

## 1. Practice Problem: How Should You Conclude After Sending a Message?

In **Spring AMQP**, a producer uses `RabbitTemplate` to send events to an **exchange**; RabbitMQ routes messages by **routing key and binding** into a **queue**; and a consumer handles them with `@RabbitListener`. For critical flows such as orders, payments, or shipments, a line of code that throws no exception is **not sufficient proof** that the message reached the right queue or completed the business action.

For example:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created", orderEvent);
// No exception: is it safe to mark DONE?
~~~

The answer is **not yet**. There are at least four distinct outcomes:

1. The broker confirmed the publish with **ACK**; the message was not returned for bad routing.
2. The broker **ACKed yet sent a return** because no queue matched the binding.
3. The broker or framework reported a **NACK/error**, indicating the publish was not confirmed successfully.
4. The client **did not receive a clear result** before its deadline: connection dropped, wait timed out, service crashed, or the callback arrived late. The message **may or may not have reached the broker**.

In case (4), if the producer simply retries with a **new eventId**, the consumer can process it twice. If the producer simply skips it, work can be lost. This lesson builds a repeatable experiment to observe **confirm, return, and unknown outcomes**, plus safe recovery.

~~~text
             Producer / RabbitTemplate
                        |
            publish(exchange, routingKey)
                        |
                        v
                   RabbitMQ
                     /  \
                    /    \
         matching queue?  no matching queue
                |                  |
                v                  v
       route to queue(s)      basic.return (mandatory)
                |                  |
                +--------+---------+
                         |
                    basic.ack
                         |
                   CorrelationData
                     /       \
           getFuture()      getReturned()
               |                  |
               +---------+--------+
                         |
                  PublishOutcome
              (CONFIRMED / RETURNED /
                NACK / UNKNOWN)
                         |
                         v
                    Outbox state
                         |
                 Consumer @RabbitListener
                         |
                   business DB commit
                         |
                   consumer ACK
~~~

**Expected outcome:** run three deterministic cases (ACK without return, ACK with return, NACK/error) and one **indeterminate** case via deadline; record accurate producer states, keep the business ID stable across replays, and verify idempotent consumer handling.

> **Scope:** this covers **RabbitMQ AMQP 0-9-1**, `RabbitTemplate`, and `@RabbitListener`, not generic AMQP 1.0 ProtonJ2. Examples target **Java 17+, Spring Boot 3.5.x, Spring AMQP 3.2.x, RabbitMQ 4.x**. When using Boot 4/Spring AMQP 4, select the matching starters/APIs. Never alter real systems' exchange, queue, and binding definitions to run fault experiments.

## 2. Three Types of "ACK" That Must Never Be Conflated

| Signal | Who Emits It? | What Does It Confirm? | What Does It Not Confirm? |
| --- | --- | --- | --- |
| **Publisher confirm ACK** (`basic.ack` on publisher confirm channel) | RabbitMQ → producer. | Broker confirmed the publish per confirm semantics (for routable messages, accepted by target queues per broker/queue-type guarantees). | **Does not confirm the consumer ran or DB committed**, nor by itself prove the message was not returned. |
| **Publisher return** (`basic.return` when `mandatory=true`) | RabbitMQ → producer. | Publish could not route to any matching queue under mandatory semantics after broker routing evaluation. | **Not** a consumer NACK and not a schema error inside `@RabbitListener`. |
| **Consumer ACK** (`basic.ack` on consumer channel) | Consumer/container → RabbitMQ. | Consumer accepts the delivery so the broker does not redeliver that physical message. | Does not independently confirm async downstream work completed if the app ACKs early. |

**Rule to remember:** a **publisher confirm ACK** can accompany a **publisher return**. In RabbitMQ, when an exchange exists but a mandatory message cannot route to any queue, the broker sends **`basic.return` before `basic.ack`**. Therefore, checking only `confirm.isAck()` and marking `ROUTED` is **wrong**.

### 2.1. Producer-Side Decision Table

| `CorrelationData.getFuture()` | `CorrelationData.getReturned()` | Lesson State | Action |
| --- | --- | --- | --- |
| Completes with `ack=true` | `null` | **CONFIRMED_NO_RETURN** | Record broker publish accepted based on available evidence; **do not mark business DONE yet**. |
| Completes with `ack=true` | Has `ReturnedMessage` | **RETURNED** | Check exchange/binding/routing key/vhost, fix route, then retry in a controlled way. |
| Completes with `ack=false` | Present or absent | **NACK** | Record reason/cause if any, check broker/channel; may still need reconciliation depending on timing and failure. |
| Future errored or incomplete before deadline | No clear outcome yet | **UNKNOWN** | Do not treat as lost; keep in outbox, reconcile, and retry with the same business event ID when safe. |
| `send()` threw exception before/during send | Unclear if bytes hit the socket | **UNKNOWN** or proven local pre-publish error | Separate local validation errors from transport errors; do not assume exception = broker never received it. |

**CONFIRMED_NO_RETURN** is named *cautiously*: with `mandatory` + `publisher-returns` properly configured, it indicates no corresponding mandatory return arrived before confirm. Still, an **alternate exchange**, routing to a different queue, an inactive consumer, queue TTL/DLX, or downstream errors can still cause unexpected business results. Never record `PROCESSED` solely from a confirm.

**NACK** is a negative outcome, not an UNKNOWN state from a timeout. However, if the framework emits a NACK when a channel/connection closes, timeline details may still be insufficient to prove every broker side effect did or did not occur. An **at-least-once + idempotency** design remains essential.

### 2.2. When Does a Publisher Return Not Appear?

Typical cases:

- `mandatory=false` (a common default): the broker may drop unroutable messages silently without returning them.
- `publisher-returns=false` or the template is not configured to handle returns.
- Publishing to a **non-existent exchange**: the broker typically closes the channel with `NOT_FOUND` and **does not send `basic.return`** as in the no-binding case.
- The exchange has an **alternate exchange** and the message is routed there instead; it does not necessarily return to the producer.
- The message actually routed into a queue, and later the consumer threw/nacked/DLQ'd it: that happens **after routing**, not via publisher return.

**Do not confuse publisher return with a dead-letter queue.** A DLQ receives messages when the broker dead-letters a delivery from a queue (reject/no-requeue, TTL, max length, quorum delivery limit, etc.) per configuration. A return happens **during the publish-to-exchange stage**, before any consumer runs.

## 3. Designing the Lab: A Topology That Proves Each State

We create one durable direct exchange and **two queues**:

~~~text
                         Exchange (direct)
                         orders.events.x
                               |
                 +-------------+-------------+
                 |                           |
            key=order.created          key=order.queued
                 |                           |
                 v                           v
           orders.work.q              orders.parked.q
                 |                           |
                 v                           |
           @RabbitListener              NO listener
                 |
            store eventId
~~~

Three test routing keys:

| Publish | Existing Binding | Expected Outcome |
| --- | --- | --- |
| `order.created` | Yes, to `orders.work.q`. | Confirm ACK + no return; listener is invoked. |
| `order.queued` | Yes, to `orders.parked.q`, **no listener**. | Confirm ACK + no return, yet **no business processing**. |
| `order.no-binding` | No binding. | With `mandatory=true`: **return** (typically code 312 `NO_ROUTE`) followed by confirm ACK. |

For a **non-existent exchange**, run a **separate isolated experiment** because the broker closes the channel and can affect other publishes in the same test session.

`orders.events.x` and the queues in this lesson are for lab use only; in real deployments, follow naming conventions and manage permissions and topology via IaC/`RabbitAdmin` per environment.

## 4. Project Setup and Dependencies

### 4.1. Spring Boot 3.5.x / Spring AMQP 3.2.x

A Spring Boot application can use these dependencies (versions managed by the Spring Boot BOM):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-json</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

If using Spring Boot 4.x, the starter for RabbitMQ AMQP 0-9-1 is `spring-boot-starter-rabbitmq`; do not copy Boot 3.x dependencies straight into 4.x without verifying the BOM. `ObjectMapper`/Jackson imports also need updating to match the JSON library line.

### 4.2. Configuring Confirms, Returns, and Mandatory

~~~yaml
# application.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
~~~

**Three essential keys** for these tests:

- `spring.rabbitmq.publisher-confirm-type=correlated`: configures `CachingConnectionFactory.ConfirmType.CORRELATED`, allowing confirms to be correlated back to `CorrelationData`.
- `spring.rabbitmq.publisher-returns=true`: receives publisher returns.
- `spring.rabbitmq.template.mandatory=true`: instructs the broker to return **unroutable** messages.

**All three must be enabled.** Setting `mandatory=true` without enabling returns, or using a factory without confirm support, easily produces misleading test results. If you declare custom `RabbitTemplate` or `CachingConnectionFactory` beans instead of relying on Boot auto-configuration, configure the corresponding properties on the exact beans in use.

`default-requeue-rejected=false` is an example consumer policy: avoid infinite requeues when a listener fails. It **does not configure a DLQ** and does not relate directly to publisher returns; this lab does not intentionally throw listener exceptions.

**Use `guest/guest` only for default local RabbitMQ labs**, never for remote hosts or production. Production requires dedicated accounts, TLS, and least-privilege permissions.

### 4.3. Running Local RabbitMQ (Optional)

When running manually with Docker:

~~~bash
docker run --rm --name spring-amqp-confirm-lab \
  -p 5672:5672 -p 15672:15672 rabbitmq:4.1-management
~~~

The RabbitMQ Management UI is usually at `http://localhost:15672` using the test broker credentials. If RabbitMQ is already running on 5672/15672, choose different ports and update `application.yml`.

**In automated tests**, prefer **Testcontainers** to spin up an isolated broker without depending on local ports or touching production resources. Section 10 demonstrates tests written that way.

## 5. Declaring Exchange, Queues, and Bindings with Spring AMQP

~~~java
// OrderConfirmTopology.java
package example.confirm;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderConfirmTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String WORK_QUEUE = "orders.work.q";
    public static final String PARKED_QUEUE = "orders.parked.q";
    public static final String WORK_KEY = "order.created";
    public static final String PARKED_KEY = "order.queued";
    public static final String MISSING_KEY = "order.no-binding";

    @Bean
    Declarables confirmLabDeclarables() {
        DirectExchange exchange = new DirectExchange(EXCHANGE, true, false);
        Queue work = QueueBuilder.durable(WORK_QUEUE).build();
        Queue parked = QueueBuilder.durable(PARKED_QUEUE).build();
        Binding toWork = BindingBuilder.bind(work)
                .to(exchange).with(WORK_KEY);
        Binding toParked = BindingBuilder.bind(parked)
                .to(exchange).with(PARKED_KEY);
        return new Declarables(exchange, work, parked, toWork, toParked);
    }
}
~~~

`DirectExchange` performs **exact** routing key matching. In this topology there is no binding for `MISSING_KEY`, so publishing with `mandatory` to that key intentionally triggers a publisher return.

**Deployment precondition:** Spring Boot creates `RabbitAdmin` and declares `Declarables` when connecting to the broker. If a queue/exchange already exists with incompatible arguments, RabbitMQ may return `PRECONDITION_FAILED`; never delete real queues to run a lab.

### 5.1. Event DTO and Correlation Conventions

~~~java
// OrderCreated.java
package example.confirm;

public record OrderCreated(
        String eventId,
        String orderId,
        long occurredAtEpochMillis) {
}
~~~

We use **two distinct IDs**:

| ID | Lives In | Meaning | On Retry |
| --- | --- | --- | --- |
| `eventId` | Business payload, `MessageProperties.messageId`, outbox. | Identifies **one business event**. | **Keep unchanged** if it is the same event. |
| `attemptId` | `CorrelationData.id`, logs/outbox attempts. | Identifies **one physical publish attempt**. | **Generate new** for every attempt, even when `eventId` is unchanged. |

For `CorrelationData`, a unique ID per attempt is especially important when returns are enabled so Spring matches `basic.return` to the right publish. Never reuse the same correlation ID for two **concurrently in-flight** publishes just because they share a business `eventId`.

## 6. Building a Publisher That Classifies ACK, RETURNED, NACK, and UNKNOWN

### 6.1. Defining Publish Outcomes

To avoid ambiguity in logs and outbox tables, define a state enum **based on publish evidence** rather than a single generic `success` boolean across all stages:

~~~java
// PublishState.java
package example.confirm;

public enum PublishState {
    CONFIRMED_NO_RETURN,
    RETURNED,
    NACK,
    UNKNOWN
}
~~~

~~~java
// PublishResult.java
package example.confirm;

public record PublishResult(
        String eventId,
        String attemptId,
        PublishState state,
        String detail) {
}
~~~

~~~java
// PublishAttempt.java
package example.confirm;

import java.util.concurrent.CompletableFuture;

public record PublishAttempt(
        String eventId,
        String attemptId,
        CompletableFuture<PublishResult> completion) {
}
~~~

`PublishAttempt` retains the future **so late outcomes arriving after a deadline can still be captured**. A wait timing out **must never delete the business event** from the outbox or cancel an in-flight publish.

### 6.2. Publisher Using Per-Attempt CorrelationData

~~~java
// ConfirmAwarePublisher.java
package example.confirm;

import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmAwarePublisher {
    private final RabbitTemplate template;
    private final ObjectMapper mapper;

    public ConfirmAwarePublisher(RabbitTemplate template, ObjectMapper mapper) {
        this.template = template;
        this.mapper = mapper;
    }

    public PublishAttempt publish(String routingKey, OrderCreated event)
            throws JsonProcessingException {
        return publish(routingKey, event, UUID.randomUUID().toString());
    }

    // Outbox dispatcher can generate and persist attemptId BEFORE send.
    public PublishAttempt publish(
            String routingKey, OrderCreated event, String attemptId)
            throws JsonProcessingException {

        Objects.requireNonNull(routingKey, "routingKey");
        Objects.requireNonNull(event, "event");
        if (attemptId == null || attemptId.isBlank()) {
            throw new IllegalArgumentException("attemptId is required");
        }
        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new IllegalArgumentException("eventId is required");
        }

        // Local serialization runs BEFORE send.
        // If JSON fails here, no publish attempt has started.
        byte[] json = mapper.writeValueAsBytes(event);

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(event.eventId());

        Message message = new Message(json, props);

        // One eventId can have multiple attempts; correlation ID must be unique.
        // In production, attemptId is persisted before calling this method.
        CorrelationData correlation = new CorrelationData(attemptId);
        CompletableFuture<PublishResult> completion =
                new CompletableFuture<>();

        // Register callback before send so fast confirms are never missed.
        correlation.getFuture().whenComplete((confirm, error) ->
                completion.complete(classify(
                        event.eventId(), attemptId, correlation,
                        confirm, error)));

        try {
            template.send(
                    OrderConfirmTopology.EXCHANGE,
                    routingKey,
                    message,
                    correlation);
        } catch (AmqpException sendError) {
            // Transport/channel errors can occur before or after some bytes
            // reached the broker. Choose UNKNOWN conservatively.
            completion.complete(new PublishResult(
                    event.eventId(),
                    attemptId,
                    PublishState.UNKNOWN,
                    "send_exception:" + sendError.getClass().getSimpleName()));
        }

        return new PublishAttempt(event.eventId(), attemptId, completion);
    }

    static PublishResult classify(
            String eventId,
            String attemptId,
            CorrelationData correlation,
            CorrelationData.Confirm confirm,
            Throwable error) {

        if (error != null || confirm == null) {
            return new PublishResult(
                    eventId, attemptId, PublishState.UNKNOWN,
                    "confirm_future_error_or_missing");
        }

        // Check NACK first. Reason may be empty on a broker NACK.
        if (!confirm.isAck()) {
            return new PublishResult(
                    eventId, attemptId, PublishState.NACK,
                    "confirm_nack:" + String.valueOf(confirm.getReason()));
        }

        ReturnedMessage returned = correlation.getReturned();
        if (returned != null) {
            return new PublishResult(
                    eventId, attemptId, PublishState.RETURNED,
                    "return_code=" + returned.getReplyCode()
                            + ",reason=" + returned.getReplyText()
                            + ",routingKey=" + returned.getRoutingKey());
        }

        return new PublishResult(
                eventId, attemptId, PublishState.CONFIRMED_NO_RETURN,
                "broker_confirm_ack_without_return");
    }
}
~~~

This code **classifies publish outcomes**; it is not a complete transactional outbox producer. In production, the `completion` handler should conditionally update outbox/publish-attempt tables, emit logs and metrics, and avoid long blocking operations inside the callback.

**Subtle details often missed:**

1. **Serialize before send:** `JsonProcessingException` is a local failure, not an `UNKNOWN` outcome from a lost confirm. The app can reject invalid messages before creating an attempt.
2. **Correlation ID differs from event ID:** each publish gets a fresh `attemptId`, while preserving the original `eventId` in the payload and AMQP message properties.
3. **Register callback before send:** handles very fast broker confirms cleanly; attaching after also works since `CompletableFuture` retains completion, yet registering before send clarifies lifecycle order.
4. **Check NACK first:** if confirm reports NACK, never mark success even if a return happens to exist; keep both details in logs when investigating edge cases.
5. **Check return after ACK:** Spring AMQP documentation guarantees `CorrelationData.getReturned()` is populated **before the confirm future completes** when confirms/returns are properly active, so `classify` can inspect both together.
6. **Synchronous send exception:** a transport exception does not always prove the broker received zero bytes; the conservative classification is `UNKNOWN`. Local failures guaranteed not to have sent (validation/serialization) should run before `template.send` and **not** record a publish attempt.
7. **Never log message bodies:** returned messages may carry sensitive payloads; log only reply code, exchange, bounded routing key, and correlation ID—never dump `ReturnedMessage.getMessage()`.

### 6.3. Why Not Just Use ConfirmCallback?

You can also register:

~~~java
template.setConfirmCallback((correlation, ack, cause) -> {
    // Invoked when the producer receives a publisher confirm.
});
template.setReturnsCallback(returned -> {
    // Invoked when a mandatory message is unroutable.
});
~~~

These APIs are valid, but **each `RabbitTemplate` supports only one `ConfirmCallback` and one `ReturnsCallback`**. Multiple modules calling setters can overwrite each other. For per-publish correlation, `CorrelationData.getFuture()` + `getReturned()` is usually cleaner, while template-level callbacks can serve centralized logging/metrics if coordinated properly.

**Do not do heavy work or block for tens of seconds in a return callback.** Spring AMQP guarantees the return is attached to `CorrelationData` before the confirm provided the return callback completes within the documented window (**60 seconds** in Spring AMQP 3.2). A slow callback hinders observability and can delay confirms.

### 6.4. Waiting with a Deadline Without Canceling the Underlying Future

In CLIs/tests, we can wait for a bounded duration:

~~~java
// PublishOutcomeWaiter.java
package example.confirm;

import java.time.Duration;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PublishOutcomeWaiter {
    private PublishOutcomeWaiter() {
    }

    public static PublishResult await(
            PublishAttempt attempt, Duration deadline) {
        try {
            return attempt.completion().get(
                    deadline.toMillis(), TimeUnit.MILLISECONDS);
        } catch (TimeoutException timeout) {
            return unknown(attempt, "deadline_elapsed");
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return unknown(attempt, "waiting_thread_interrupted");
        } catch (ExecutionException | CancellationException error) {
            return unknown(attempt, "completion_failed");
        }
    }

    private static PublishResult unknown(
            PublishAttempt attempt, String reason) {
        return new PublishResult(
                attempt.eventId(),
                attempt.attemptId(),
                PublishState.UNKNOWN,
                reason);
    }
}
~~~

**Advantage of `Future.get(timeout)`:** when the deadline elapses, it **does not cancel or complete** `attempt.completion()`. If the confirm arrives later, the future still resolves to its final outcome—essential for reconciliation. Using `CompletableFuture.orTimeout(...)` **directly on the root future** completes it with a timeout exception and **loses the ability to capture a late confirm** through that future.

`await` **blocks the calling thread** and is only for demos/CLIs/tests or dispatchers with an explicit thread budget. On HTTP reactive/event-loop threads, never block the request thread; use a non-blocking stage and a separate scheduled deadline while persisting `UNKNOWN` durably.

**An `UNKNOWN` result describes what was known at the deadline**, not proof that the publish failed or the queue lost the message.

## 7. Consumer Probe and Proving Where Publisher Confirm Stops

We add a listener to prove **publishing and consumer processing are two separate stages**:

~~~java
// OrderListenerProbe.java
package example.confirm;

import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListenerProbe {
    private final ObjectMapper mapper;
    private final BlockingQueue<String> observedEventIds =
            new LinkedBlockingQueue<>();

    public OrderListenerProbe(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(
        id = "confirmedOrdersListener",
        queues = OrderConfirmTopology.WORK_QUEUE
    )
    public void onOrderCreated(Message message) throws IOException {
        OrderCreated order = mapper.readValue(
                message.getBody(), OrderCreated.class);
        observedEventIds.offer(order.eventId());
    }

    public String awaitEvent(Duration timeout) throws InterruptedException {
        return observedEventIds.poll(
                timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
~~~

`LinkedBlockingQueue` here is **purely a test observation probe**. It does not replace a database transaction and provides no durable idempotency; once the listener returns, the container typically ACKs the delivery, even though `observedEventIds` vanishes on restart.

**Do not use this prototype in production to claim "order completed".** In real flows, the listener must validate, record `eventId` in an inbox inside the business transaction, and ensure side effects commit before ACK (or use an equivalent recovery workflow).

### 7.1. Spring Boot Application

~~~java
// ConfirmLabApplication.java
package example.confirm;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@EnableRabbit
public class ConfirmLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfirmLabApplication.class, args);
    }
}
~~~

Place the Java classes in package `example.confirm` as noted and configure Maven/Gradle as a standard Spring Boot application. `OrderConfirmTopology` is scanned and declared by `RabbitAdmin` when auto-configuration and permissions allow.

## 8. Hands-On Experiments: Four Distinct Outcomes

### 8.1. Case A — Confirm ACK Without Return

~~~java
OrderCreated event = new OrderCreated(
        "evt-created-1001", "ORDER-1001", System.currentTimeMillis());

PublishAttempt attempt =
        publisher.publish(OrderConfirmTopology.WORK_KEY, event);
PublishResult outcome =
        PublishOutcomeWaiter.await(attempt, Duration.ofSeconds(10));

System.out.println(outcome);
~~~

Expected:

~~~text
state=CONFIRMED_NO_RETURN
detail=broker_confirm_ack_without_return
~~~

Then verify the listener:

~~~java
String consumed = probe.awaitEvent(Duration.ofSeconds(10));
assert "evt-created-1001".equals(consumed);
~~~

**Explanation:** the producer confirm shows the broker accepted the publish; the listener test proves a consumer method received the event. Without waiting on the listener, you **cannot conclude** the consumer ran based solely on the confirm.

### 8.2. Case B — Confirm ACK With Publisher Return

~~~java
OrderCreated event = new OrderCreated(
        "evt-unroutable-1002", "ORDER-1002", System.currentTimeMillis());

PublishAttempt attempt =
        publisher.publish(OrderConfirmTopology.MISSING_KEY, event);
PublishResult outcome =
        PublishOutcomeWaiter.await(attempt, Duration.ofSeconds(10));

System.out.println(outcome);
~~~

Expected:

~~~text
state=RETURNED
detail=return_code=312,reason=NO_ROUTE,routingKey=order.no-binding
~~~

RabbitMQ still normally sends a **publisher confirm ACK**, because the exchange processed the publish and found no route; however, `mandatory=true` causes the broker to return the message, and Spring populates `ReturnedMessage` on `CorrelationData` before the ACK future completes.

**Verification:** no queue holds this message; this is a routing failure, **not a listener failure**. If an alternate exchange is configured, the outcome may differ because the AE may route the message instead.

### 8.3. Case C — Confirm ACK With No Listener

~~~java
OrderCreated event = new OrderCreated(
        "evt-parked-1003", "ORDER-1003", System.currentTimeMillis());
PublishAttempt attempt =
        publisher.publish(OrderConfirmTopology.PARKED_KEY, event);
PublishResult outcome =
        PublishOutcomeWaiter.await(attempt, Duration.ofSeconds(10));
~~~

Expected: `CONFIRMED_NO_RETURN`. However, `orders.parked.q` has no `@RabbitListener`, so the event simply **sits in the queue** waiting for a consumer. This directly proves **publisher confirm is not consumer ACK**.

You can check `messages_ready` increasing in RabbitMQ Management. On a dedicated demo broker, you can receive it manually:

~~~java
Message queued = rabbitTemplate.receive(
        OrderConfirmTopology.PARKED_QUEUE, 5000);
assert queued != null;
~~~

`RabbitTemplate.receive` **consumes/ACKs the message per mode**, so **run this only on test queues**; never poll a production queue just to "peek" and accidentally remove deliveries.

### 8.4. Case D — Indeterminate Outcome Before Deadline

Do **not** rely on timing a broker crash to make a stable unit test for this case, because confirm timing depends on CPU/network scheduling. Instead, simulate an incomplete future to verify the **classification rule**:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<PublishResult> pending = new CompletableFuture<>();
PublishAttempt attempt = new PublishAttempt(
        "evt-unknown-1004", "attempt-1004", pending);

PublishResult byDeadline =
        PublishOutcomeWaiter.await(attempt, Duration.ofMillis(20));

assert byDeadline.state() == PublishState.UNKNOWN;
assert !pending.isDone();

// After the deadline, late evidence may still arrive:
pending.complete(new PublishResult(
        "evt-unknown-1004", "attempt-1004",
        PublishState.CONFIRMED_NO_RETURN, "late_confirm"));
assert pending.join().state() == PublishState.CONFIRMED_NO_RETURN;
~~~

Case D tests **unknown-handling logic** deterministically. In reality, broker restarts, channel shutdowns, network partitions, application overload, or overly tight deadlines can prevent the caller from seeing an outcome even when the broker received the message.

**Do not `Thread.sleep` and kill RabbitMQ across every test just to "force UNKNOWN"**: race conditions are non-deterministic and destabilize other tests. Controlled chaos testing in Section 12 examines real disconnect recovery behavior.

## 9. Testcontainers: Verifying Routing/Confirm/Return Against a Real Broker

Pure Java unit tests do not prove RabbitMQ actually sent `basic.return` before `basic.ack`. To verify that, run integration tests with **RabbitMQ Testcontainers** and **Spring Boot `@ServiceConnection`**.

### 9.1. Complete Integration Test

~~~java
// ConfirmLabIntegrationTest.java
package example.confirm;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    classes = ConfirmLabApplication.class,
    properties = {
        "spring.rabbitmq.publisher-confirm-type=correlated",
        "spring.rabbitmq.publisher-returns=true",
        "spring.rabbitmq.template.mandatory=true"
    }
)
class ConfirmLabIntegrationTest {

    @Container
    @ServiceConnection
    static RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Autowired
    ConfirmAwarePublisher publisher;

    @Autowired
    OrderListenerProbe probe;

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Test
    void matchingBindingConfirmsAndListenerReceives() throws Exception {
        OrderCreated event = new OrderCreated(
                "evt-ok-2001", "ORDER-2001", System.currentTimeMillis());

        PublishAttempt attempt =
                publisher.publish(OrderConfirmTopology.WORK_KEY, event);
        PublishResult result =
                PublishOutcomeWaiter.await(attempt, Duration.ofSeconds(10));

        assertEquals(PublishState.CONFIRMED_NO_RETURN, result.state());
        assertEquals(event.eventId(),
                probe.awaitEvent(Duration.ofSeconds(10)));
    }

    @Test
    void missingBindingGetsReturnEvenWhenPublisherIsAcked()
            throws Exception {

        OrderCreated event = new OrderCreated(
                "evt-return-2002", "ORDER-2002",
                System.currentTimeMillis());
        PublishAttempt attempt =
                publisher.publish(OrderConfirmTopology.MISSING_KEY, event);

        PublishResult result =
                PublishOutcomeWaiter.await(attempt, Duration.ofSeconds(10));

        assertEquals(PublishState.RETURNED, result.state());
        assertTrue(result.detail().contains("return_code=312"));
        assertTrue(result.detail().contains("order.no-binding"));
    }

    @Test
    void acceptedByQueueDoesNotMeanBusinessListenerRan()
            throws Exception {

        OrderCreated event = new OrderCreated(
                "evt-parked-2003", "ORDER-2003",
                System.currentTimeMillis());
        PublishAttempt attempt =
                publisher.publish(OrderConfirmTopology.PARKED_KEY, event);

        PublishResult result =
                PublishOutcomeWaiter.await(attempt, Duration.ofSeconds(10));

        assertEquals(PublishState.CONFIRMED_NO_RETURN, result.state());

        // Parked queue has no business @RabbitListener.
        // Test polls explicitly to confirm the broker stored the message.
        Message stored = rabbitTemplate.receive(
                OrderConfirmTopology.PARKED_QUEUE, 5_000);
        assertNotNull(stored);
        assertEquals(event.eventId(),
                stored.getMessageProperties().getMessageId());
    }
}
~~~

**Requirements:** Docker/Testcontainers available; Spring Boot 3.1+ provides `spring-boot-testcontainers` and `@ServiceConnection`. Classes from Sections 5–7 live in `example.confirm` so `@SpringBootApplication` scans them; `src/test/java` contains only tests. Testcontainers injects the RabbitMQ container connection details automatically, avoiding hardcoded port 5672.

**Why is this more reliable than `Thread.sleep`?** Waits use **bounded confirm futures** and **timed listener queue polls**. Tests never guess whether the broker takes 100 ms or how many milliseconds the consumer needs to start.

**If the `RETURNED` test produces `CONFIRMED_NO_RETURN`:** check:

- `spring.rabbitmq.publisher-returns` is enabled on the **actual injected `CachingConnectionFactory`**.
- `mandatory=true` is set on the **actual `RabbitTemplate` calling `send`**.
- `CorrelationData.id` is unique per attempt.
- `orders.events.x` is indeed a direct exchange with **no `order.no-binding` binding**.
- Whether the exchange has an alternate exchange routing the message instead.
- Whether a custom `RabbitTemplate` bean bypassed Boot's `template.mandatory` property.

If a test shows `CONFIRMED_NO_RETURN` yet no listener event arrives: inspect queue/binding/consumer, converter, and `@RabbitListener` startup errors; do not blame publisher confirms.

### 9.2. Dedicated UNKNOWN Test: Without Requiring a Broker Crash

~~~java
// PublishOutcomeWaiterTest.java
package example.confirm;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PublishOutcomeWaiterTest {

    @Test
    void noConfirmBeforeDeadlineIsUnknownNotNack() {
        CompletableFuture<PublishResult> actual =
                new CompletableFuture<>();
        PublishAttempt attempt =
                new PublishAttempt("evt-3001", "attempt-A", actual);

        PublishResult snapshot =
                PublishOutcomeWaiter.await(attempt, Duration.ofMillis(20));

        assertEquals(PublishState.UNKNOWN, snapshot.state());
        assertFalse(actual.isDone());

        // An ACK may still arrive LATE after the caller recorded UNKNOWN.
        actual.complete(new PublishResult(
                "evt-3001", "attempt-A",
                PublishState.CONFIRMED_NO_RETURN, "late-ack"));

        assertEquals(PublishState.CONFIRMED_NO_RETURN,
                actual.join().state());
    }
}
~~~

**Significance:** the application's deadline and the broker's confirm **do not share the same clock**. A caller may record `UNKNOWN` while the broker already accepted the message and is sending an ACK, or the ACK arrives afterward. When backed by a database/outbox, update late evidence **by `attemptId`** using valid state transitions.

### 9.3. Dedicated NACK Classifier Test

Real broker NACKs are not easy to trigger deterministically; they usually stem from internal errors or channel failures. **Do not create destructive network faults just to test a single `if (!confirm.isAck())` branch**. Use a unit test:

~~~java
// ConfirmAwarePublisherClassificationTest.java
package example.confirm;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.connection.CorrelationData;

import static org.junit.jupiter.api.Assertions.*;

class ConfirmAwarePublisherClassificationTest {

    @Test
    void brokerNackIsNotSuccess() {
        CorrelationData correlation = new CorrelationData("attempt-B");
        CorrelationData.Confirm simulatedNack =
                new CorrelationData.Confirm(false, "simulated-failure");

        PublishResult result = ConfirmAwarePublisher.classify(
                "evt-3002", "attempt-B", correlation,
                simulatedNack, null);

        assertEquals(PublishState.NACK, result.state());
        assertTrue(result.detail().contains("simulated-failure"));
    }

    @Test
    void futureExceptionDoesNotProveMessageWasLost() {
        PublishResult result = ConfirmAwarePublisher.classify(
                "evt-3003",
                "attempt-C",
                new CorrelationData("attempt-C"),
                null,
                new IllegalStateException("connection interrupted"));

        assertEquals(PublishState.UNKNOWN, result.state());
    }
}
~~~

This NACK test **simulates the callback** to validate application logic; it **does not prove RabbitMQ NACKs on every error**. The publisher return test in Section 9.1 tests the real broker.

### 9.4. Non-Existent Exchange Case: Isolated Experiment

Publishing to a **non-existent exchange** differs from publishing to an existing exchange without a binding:

~~~java
// Run ONLY in a dedicated BROKER TEST; do not run inside a test suite
// testing other publishes unless channel lifecycle is isolated.
CorrelationData correlation = new CorrelationData("attempt-missing-ex");
rabbitTemplate.send(
        "orders.exchange.does-not-exist",
        OrderConfirmTopology.WORK_KEY,
        new Message("test".getBytes(java.nio.charset.StandardCharsets.UTF_8)),
        correlation);
~~~

RabbitMQ raises a **channel exception**, typically `404 NOT_FOUND`, and closes the channel; **there is no `basic.return` for a missing exchange**. Depending on timing, `send` may throw an exception, or the correlation future receives a framework-generated NACK/error; **do not assert a single rigid Java exception type across all versions**.

In the main lab, `ConfirmAwarePublisher` fixes the exchange name to `orders.events.x`, so this check must use `RabbitTemplate` directly or add a **test-only helper method**. After triggering the channel error, allow connection/container recovery to complete and inspect broker logs before running further cases.

### 9.5. Lab Outcome Matrix

| Scenario | Broker | Confirm | Return | Conclusion |
| --- | --- | --- | --- | --- |
| Route `order.created` to work queue | Valid exchange + binding | ACK | None | `CONFIRMED_NO_RETURN`; test listener receives event. |
| Route `order.queued` to consumerless queue | Valid exchange + binding | ACK | None | `CONFIRMED_NO_RETURN`, **business logic not executed yet**. |
| Route `order.no-binding` | Exchange exists, no binding | ACK common | **Yes**, typically 312 NO_ROUTE | `RETURNED`. |
| Non-existent exchange | Channel error | Possible framework error/NACK | **None** | Investigate channel error; do not confuse with return. |
| Caller waits 20 ms, future pending | Unknown | Not received | Insufficient data | **UNKNOWN** at deadline. |
| Framework returns NACK | Usually publish/channel error | NACK | May have related return metadata | **NACK**, do not mark success. |
| Consumer fails after broker ACK | Broker routed message | ACK | None | Producer success **does not mean consumer success**. |

**Note:** A NACK/error emitted by the framework after a connection shutdown may lack enough detail to prove the broker's true storage state. When unsure, preserve the event and rely on idempotent replay rather than assuming a NACK or exception guarantees unconditional safe republishing without deduplication.

## 10. UNKNOWN Is a Business State to Manage, Not Just an Exception

### 10.1. Timeline Demonstrating Ambiguity

~~~text
Producer                        Network                       RabbitMQ
   |                               |                              |
   |--- publish evt-5001 --------->|---- message ---------------->|
   |                               |                              |
   |                               |                    queue stores evt-5001
   |                               |                              |
   |<-- connection broken --------X----- confirm ACK -------------|
   |                               |                              |
   | await timeout                 |                              |
   | status = UNKNOWN              |                              |
   |                               |                              |
   |--- retry SAME eventId ------->|---- message ---------------->|
   |                               |                              |
   |                               |                    queue receives again
   |                               |                              |
   v                               v                              v
Consumer may observe two physical deliveries for the same business event
~~~

At timeout, the producer cannot know whether the broker accepted the first message simply from the missing confirm. This is the fundamental **ambiguous outcome** of distributed systems.

### 10.2. Two Opposite Mistakes

**Mistake A: "Timeout means it wasn't sent."**

~~~java
if (timedOut) {
    publishWithNewEventId(); // Risks duplicate business side effects.
}
~~~

**Mistake B: "Calling send means the message is guaranteed delivered."**

~~~java
template.send(...);
outbox.delete(eventId); // Risks losing work if publish actually failed.
~~~

**Proper approach:** persist the business event before publishing, await confirm/return, record state based on evidence, and on `UNKNOWN` retain the event for reconciliation and **retry with the same `eventId`** when policy allows; the consumer must deduplicate `eventId` inside its transaction/idempotency contract.

### 10.3. Never Blindly Overwrite Newer State with Late Callbacks

Example:

~~~text
attempt-A    send evt-5001 --> timeout --> event marked UNKNOWN
attempt-B    retry evt-5001 --> confirm ACK --> event marked PUBLISHED
attempt-A    late NACK callback --------------------> ?
~~~

If attempt-A's callback **overwrites** attempt-B's `PUBLISHED` back to `NACK`, the system records the wrong state. Store one row per attempt and update the outbox via **compare-and-set on `attemptId` + `state_version`**, or derive aggregate state from all attempts without erasing prior evidence.

An idempotent consumer tolerates both attempt-A and attempt-B reaching the broker. Yet the outbox must still enforce retention, retry pacing, and reconciliation to prevent retry storms.

## 11. Completing the Solution with a Transactional Outbox and Idempotent Consumer

### 11.1. Why Is an Outbox Needed Before Calling RabbitTemplate?

Suppose an application updates order state in the database and then publishes:

~~~text
BEGIN DB transaction
UPDATE orders SET state = 'PAID' ...
COMMIT
       |
       +-- process crash --> RabbitTemplate.send() never ran
                            => DB says PAID, event never existed
~~~

Flipping the order to publish before commit does not solve it either: the broker can accept the event while the DB rolls back. **A database transaction and an AMQP publish do not form an atomic distributed transaction just because they run inside the same Java method.**

A **transactional outbox** persists the intent to publish **in the same transaction as the business change**:

~~~text
Order API / domain logic
     |
     +-- DB transaction ----------------------------------+
     |     UPDATE orders                                  |
     |     INSERT outbox_events(eventId, body, route)     |
     |     COMMIT                                         |
     +----------------------------------------------------+
                             |
                   Outbox dispatcher
                             |
                   lease pending event
                   insert publish_attempt
                             |
                      RabbitTemplate
                             |
                 CorrelationData future
                             |
              +--------------+-------------+
              |              |             |
       ACK no return       RETURNED    NACK / UNKNOWN
              |              |             |
       broker accepted   repair route   backoff/reconcile
              |              |             |
              +--------------+-------------+
                             |
                   Consumer idempotent inbox
                             |
                       Business DB commit
~~~

**Never delete the original event just because `send()` returned** or because a wait future timed out. Retain the durable intent until sufficient contract-level evidence exists.

### 11.2. Illustrative SQL Schema

PostgreSQL example:

~~~sql
CREATE TABLE outbox_events (
    event_id          TEXT PRIMARY KEY,
    event_type        TEXT NOT NULL,
    exchange_name     TEXT NOT NULL,
    routing_key       TEXT NOT NULL,
    payload_json      JSONB NOT NULL,
    state             TEXT NOT NULL DEFAULT 'NEW',
    state_version     BIGINT NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE publish_attempts (
    attempt_id        UUID PRIMARY KEY,
    event_id          TEXT NOT NULL REFERENCES outbox_events(event_id),
    state             TEXT NOT NULL DEFAULT 'IN_FLIGHT',
    detail_code       TEXT,
    started_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at        TIMESTAMPTZ
);

CREATE INDEX idx_outbox_events_dispatch
    ON outbox_events (state, created_at);

CREATE INDEX idx_publish_attempts_event
    ON publish_attempts (event_id, started_at);
~~~

`outbox_events` represents **the business event to publish**. `publish_attempts` represents **each physical send attempt**. One event may have multiple attempts, all carrying the same **eventId** in the payload. Timeout/return/NACK details are stored per attempt so late callbacks never erase evidence.

**Security:** `payload_json` is illustrative only. If payloads hold sensitive data, protect the outbox with RBAC, encryption at rest, or application-level encryption per your threat model; do not store raw PII carelessly just because the example is simple.

### 11.3. Allowed State Transitions

| Level | State | Meaning |
| --- | --- | --- |
| Outbox event | `NEW` | Intent committed, not published yet. |
| Publish attempt | `IN_FLIGHT` | Attempt ID persisted, currently sending/awaiting confirm. |
| Publish attempt | `CONFIRMED_NO_RETURN` | Broker confirmed ACK with no corresponding return. |
| Publish attempt | `RETURNED` | Unroutable; fix topology/route/contract. |
| Publish attempt | `NACK` | Publish was not confirmed successfully by the broker. |
| Publish attempt | `UNKNOWN` | No clear outcome within deadline or transport failure. |
| Outbox event | `BROKER_CONFIRMED` | At least one attempt satisfied producer confirm rules; **does not mean consumer processed**. |
| Business/inbox | `PROCESSED` | Consumer committed business processing per contract. |

**Clear separation:** `BROKER_CONFIRMED` and `PROCESSED` are not the same state. If guaranteeing broker acceptance suffices, the outbox may finish at `BROKER_CONFIRMED` after validating confirms/returns; if end-to-end business confirmation is needed, use an **application-level completion event/reconciliation**.

### 11.4. Persisting attemptId Before Sending

**Illustrative algorithm**:

~~~java
// Pseudocode: OutboxDispatcher, not a standalone Java file.
// A worker has already leased an outbox row using a valid transaction/lock.

String attemptId = UUID.randomUUID().toString();

// Small separate transaction: persist attempt before network I/O.
attemptRepository.insertInFlight(attemptId, event.eventId());

// Overload from Section 6 accepts the pre-generated attemptId.
PublishAttempt attempt = publisher.publish(
        routingKey, event, attemptId);

attempt.completion().whenComplete((result, error) -> {
    // Callback may run on another thread.
    // Open a SEPARATE transaction; do not hold DB locks across send.
    PublishResult resolved = error == null
            ? result
            : new PublishResult(event.eventId(), attemptId,
                    PublishState.UNKNOWN, "callback_exception");

    attemptRepository.recordIfInFlight(
            attemptId, resolved.state().name(), resolved.detail());

    // If CONFIRMED_NO_RETURN, update aggregate state via
    // state_version / CAS / event having at least one successful attempt.
    // Never let an older attempt's NACK overwrite an already BROKER_CONFIRMED event.
});
~~~

`attemptRepository` is an application-implemented abstraction. The snippet above conveys **ordering** only; production must handle callback exceptions, database outages, attempt-update retries, bounded outstanding futures, scheduling, and multiple dispatcher replicas.

**A common race condition:** if you call `publisher.publish` **before** inserting the attempt row, the broker can confirm before the database has the row, causing the callback update to miss the attempt. Therefore, in a real outbox design, **persist `attemptId` before sending**. That is why `ConfirmAwarePublisher.publish(..., attemptId)` accepts the caller-supplied attempt ID.

### 11.5. Preventing Uncontrolled Concurrent Publishes by Two Dispatchers

A distributed dispatcher typically:

1. Claims a batch of incomplete outbox rows using a lock/lease, such as `SELECT ... FOR UPDATE SKIP LOCKED` in PostgreSQL.
2. Persists the lease owner/deadline or state and commits, **never holding a DB transaction open while waiting on RabbitMQ confirms**.
3. Generates an attempt ID and persists an `IN_FLIGHT` row durably.
4. Publishes via `RabbitTemplate` and updates the attempt outcome in the callback.
5. If a lease expires with no outcome, marks it `UNKNOWN`; optionally retries **the same `eventId`** with a new attempt ID after backoff.
6. Uses `state_version`/CAS so an old attempt's outcome cannot overwrite a state already proven by a newer attempt.

**Do not assume leases guarantee exactly-once publishing.** A worker can pause after publishing, let its lease expire, and another worker retries—delivering two physical messages to the broker. At-least-once design accepts this possibility and neutralizes duplicates via the inbox/idempotency layer.

### 11.6. Action Table per Outcome

| Outcome | What Outbox/Dispatcher Should Do | Warning |
| --- | --- | --- |
| `CONFIRMED_NO_RETURN` | Record attempt success and mark event `BROKER_CONFIRMED` if contract fits. | Do not mark consumer processed or purge reconciliation records too early. |
| `RETURNED` | Retain event, classify as routing failure; alert on topology/schema; retry **after fixing the route**. | Infinite retries with the same bad key achieve nothing. |
| `NACK` | Record cause; retry with backoff, or investigate broker/channel. | A framework NACK after connection close may still need idempotent replay due to ambiguous timing. |
| `UNKNOWN` | Keep intent, wait grace period/late callback, reconcile, then retry with same `eventId` if needed. | Do not tight-loop replay; apply backoff/jitter and a retry budget. |
| Local serialization/validation error | Mark invalid input, do not publish. | Do not mix un-sent local errors into `UNKNOWN`. |

For payment flows, `BROKER_CONFIRMED` only means the broker accepted the message under confirm rules—it **does not substitute for a payment-processed response/business event**. Define end-to-end SLOs against the target business system's state.

### 11.7. Consumer Inbox / Idempotency

Example schema:

~~~sql
CREATE TABLE processed_order_events (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside the **same database transaction** as the business mutation:

~~~sql
INSERT INTO processed_order_events(consumer_name, event_id)
VALUES ('fulfillment-service', :event_id)
ON CONFLICT DO NOTHING;
~~~

Execute the business side effect only when **one new row was inserted**; on conflict, it was already processed so skip creating a duplicate side effect. If the transaction fails, **both the inbox marker and the business update must roll back**. For external side effects outside the DB (emails, payments, downstream HTTP calls), use matching idempotency keys or workflow/compensation; a unique DB row alone does not make external emails or API calls exactly-once.

**Preserve `eventId` across retries:** `evt-order-1001` stays `evt-order-1001` on the new attempt; only `attemptId` changes. If each retry mints a new `eventId`, the inbox cannot detect duplicates.

## 12. Fault Injection: Disconnections, Late Callbacks, and Indeterminate Outcomes

### 12.1. Why Does Fault Injection Not Produce One Fixed Java Outcome?

Suppose we stop RabbitMQ or sever the network **mid-publish**. The outcome depends on exact timing:

| Failure Timing | Observable Outcome | Meaning |
| --- | --- | --- |
| Before producer opens channel | `AmqpConnectException` or local exception; possibly zero bytes sent. | May prove local send never ran, but inspect actual traces. |
| After producer writes bytes, before RabbitMQ writes queue | Timeout, connection close, framework NACK. | Producer cannot tell what the broker did before the channel closed. |
| After RabbitMQ accepts message, before producer receives confirm | Timeout or lost callback; **broker still holds the message**. | Classic **UNKNOWN** scenario. |
| After producer receives confirm, before outbox DB write | Process crash; database still shows `IN_FLIGHT`. | Requires reconciliation/retry and an idempotent consumer. |
| After consumer commits DB, before consumer ACK | RabbitMQ may redeliver the message. | Producer confirm worked cleanly yet duplicate delivery still occurs. |

Because of these races, **simulating an incomplete future as in Section 9.2** is the reliable way to unit-test **`UNKNOWN` handling**. Real fault injection belongs in integration environments to verify recovery behavior, **not to assert a single fixed transport state on every run**.

### 12.2. Safe Broker-Loss Testing Procedure

Use only the lab's isolated RabbitMQ container:

1. Start the broker, verify exchanges/queues/bindings are ready, and confirm the normal ACK test PASSES.
2. Create a batch of business events with fixed `eventId`s and persist them in the test outbox.
3. Publish multiple events concurrently with correlated confirms; record each `attemptId`/outcome without blocking one publish at a time if testing concurrency.
4. At a deliberate moment, stop/disconnect the **test container** or pause network access to the broker (e.g., Docker Desktop or `docker pause` on the demo container, **never a real environment**).
5. Record outcomes: some ACKs, some exceptions/NACKs, some timeouts/`UNKNOWN`. **Do not assert exact counts per bucket** because scheduling is non-deterministic.
6. Restart/resume the broker; wait for client/container recovery per configuration.
7. Let the dispatcher reconcile events not yet `BROKER_CONFIRMED` and retry with the same `eventId` where needed, minting a new `attemptId` per publish.
8. Inspect queues and consumers. With an inbox keyed by unique `eventId`, verify each business event produces only **one** side effect despite possible duplicate physical deliveries.
9. Reconcile outbox events, publish attempts, processed inbox rows, and terminal failure stores; do not rely solely on queue depth.

With `docker pause`, heartbeats/timeouts take time to fail; a brief pause may not drop confirms. `docker stop` closes TCP sockets and yields different failures. **What you are verifying is the recovery policy**, not a specific error code or millisecond timing.

### 12.3. What Happens When Connections Are Blocked by Resource Alarms

RabbitMQ can **block publisher connections** under memory or disk pressure. While blocked, publishes stall and futures fail to complete before deadlines—not necessarily because of missing exchanges or bindings.

When a surge of `UNKNOWN` outcomes occurs:

- Check RabbitMQ alarms, memory/disk usage, queue backlogs, and connection blocked/unblocked events.
- Never spawn thousands of producer threads just because futures are pending.
- Never trigger aggressive retry storms that pile load onto the broker; apply backpressure, bounded in-flight limits, and exponential backoff.
- Once the broker recovers, check both **late confirms** and pending outbox rows; rely on stable `eventId`s against duplicates.

**Notable detail:** consumers may continue draining some messages while publisher connections are blocked. Do not infer from "producer isn't getting confirms" that the entire broker has stopped processing messages.

## 13. Diagnosing Confirms and Returns When Failures Occur

### 13.1. Quick Inspection Workflow

When a producer reports `send` succeeded yet the consumer receives nothing:

1. **Identify `eventId` + `attemptId`**, exchange, routing key, vhost, timestamp, and app version.
2. Verify `publisher-confirm-type=correlated`, `publisher-returns=true`, and `template.mandatory=true` are active on the exact `RabbitTemplate` bean.
3. Separate **future completion ACK/NACK** from **`CorrelationData.getReturned()`**. Never just grep `ACK` in logs.
4. Check that the exchange exists with the right type; if missing, look for channel errors/`NOT_FOUND`, not `NO_ROUTE` returns.
5. Check the queue and binding matching the routing key and vhost. For topic exchanges, remember `*` matches one segment and `#` matches zero or more; here we use a direct exchange requiring an **exact match**.
6. Inspect RabbitMQ `messages_ready`, `messages_unacknowledged`, consumers, queue type, TTL/DLX, permissions, and resource alarms.
7. If messages sit in the queue unprocessed, investigate `@RabbitListener`/converter/ACK/retry/DLQ—**do not blame publisher confirms**.
8. If the outcome is `UNKNOWN`, inspect the outbox and durable attempts; avoid deleting or unthrottled retries, and watch for late callbacks.
9. Verify the business DB/inbox; when replaying, preserve `eventId` and record a new attempt.
10. Close the incident only after reconciling source work against target **completed or terminal-failure** records, not simply because the queue looks empty.

### 13.2. RabbitMQ CLI Reference

On a test broker/container or admin host with appropriate permissions:

~~~bash
# Exchange and exchange type in the right vhost?
rabbitmqctl list_exchanges -p / name type durable

# Which bindings connect the exchange to queues?
rabbitmqctl list_bindings -p / source_name destination_name routing_key

# Did the queue receive messages? Are consumers attached?
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

# Is the broker blocking publishers due to RAM/disk alarms?
rabbitmq-diagnostics alarms
~~~

Commands above illustrate the default `/` vhost. In real systems, specify the exact vhost; an exchange or queue with the same name in a different vhost **is completely separate**. Output syntax/fields vary slightly across RabbitMQ versions; consult the Management UI and CLI docs as needed.

**Never run `purge_queue`, delete/redeclare production queues, or tweak bindings recklessly just to "prove a return".** Use isolated exchanges/queues in Testcontainers. If a publisher receives a return, fix the topology/route and **republish from the outbox**; adding a binding afterward does not retroactively recover messages returned earlier.

### 13.3. Common Spring AMQP Misconfigurations

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Future never completes | Confirm type NONE/SIMPLE, connection blocked, channel closed, network error, callback deadlock. | Use CORRELATED; inspect factory/logs, pending confirms, and deadlines. |
| ACK yet no return on bad key | `mandatory=false`, returns disabled, AE routed it, or a binding actually exists. | Check effective configuration, bindings, and alternate exchanges. |
| `getReturned()` non-null after confirm ACK | **Normal** for an unroutable mandatory publish. | Classify as `RETURNED`; do not treat as success. |
| `getReturned()` always null even when template callback fires | Duplicate/missing correlation ID, wrong template bean, or interfering callback logic. | Assign unique `attemptId`, verify effective config/callbacks. |
| Sending to non-existent exchange | RabbitMQ closes channel with NOT_FOUND. | Verify exchange/vhost and declare topology before publishing. |
| Confirm ACK yet consumer does not run | Queue has no consumer, listener crashes, schema decode error, or wrong queue. | Check ready/unacked counts, listener logs, and retry policy. |
| UI shows empty queue right after ACK | Consumer ACKed rapidly or queue TTL/DLX moved it, not necessarily a publish bug. | Check consumer metrics, DLQ, and business DB. |
| Publish callback overwrites newer state | Late outcome from an older attempt without `attemptId`/CAS. | Use an attempts table and versioned state transitions. |
| Spike in `UNKNOWN` during broker overload | Memory/disk alarm, blocked connection, too many in-flight publishes. | Apply backpressure, shed load, resolve broker alarms, avoid retry storms. |
| Confirm NACK lacks reason | Broker-generated NACKs do not always include detail text. | Keep correlation/timeline and check broker logs. |
| Custom `RabbitTemplate` ignores returns | Boot properties did not apply to a manually constructed bean. | Configure properties directly or via `RabbitTemplateConfigurer`. |
| Slow callbacks delay confirms | Blocking inside return/confirm callbacks. | Log concisely and offload DB/network work to a bounded executor. |

### 13.4. Do Not Use AMQP Transactions to Mask Differences

RabbitMQ **publisher confirms** and **AMQP channel transactions** are separate mechanisms; on the same AMQP channel, `confirm.select` and `tx.select` cannot simply be combined to make things "safer". `RabbitTemplate.setChannelTransacted(true)` carries different performance and settlement trade-offs and **still does not make a RabbitMQ publish atomic with a business database transaction**.

If your goal is not losing messages when the DB commits and the producer crashes, use a **transactional outbox**. If your goal is knowing whether the broker confirmed a publish, use **publisher confirms**. If your goal is knowing whether a message routed to a matching queue, use **mandatory returns**. Those are three distinct requirements.

### 13.5. Caution with `RabbitTemplate.invoke` / SIMPLE Confirms

Spring AMQP also supports `RabbitTemplate.invoke(...)` with `waitForConfirmsOrDie(...)` on a dedicated channel for scoped batches; `ConfirmType.SIMPLE` fits when you only need a scoped group wait-for-confirms. However, it **does not directly replace per-event/per-attempt correlation and `ReturnedMessage`** provided by correlated confirms in this lesson.

Do not assume turning on multiple confirm mechanisms stacks extra safety. Pick the API matching your design: **CORRELATED + `CorrelationData`** when tracking individual publish outcomes in an outbox, and scoped `waitForConfirms` when designing controlled batch scopes.

## 14. Observing Individual Publish Attempts Without Overloading Metrics

### 14.1. Structured Logging by `eventId` and `attemptId`

Example application log when receiving a confirm/return:

~~~json
{
  "timestamp": "2026-11-26T08:15:00Z",
  "service": "order-service",
  "event": "amqp.publish.outcome",
  "eventType": "order.created",
  "eventId": "evt-created-2001",
  "attemptId": "54b2a0b7-8aa0-42ef-b4ca-a810d496abf1",
  "exchange": "orders.events.x",
  "routingKey": "order.created",
  "result": "CONFIRMED_NO_RETURN",
  "detailCode": "broker_confirm_ack_without_return",
  "elapsedMs": 12,
  "traceId": "trace-example"
}
~~~

This is an **application-defined log format**, not JSON emitted automatically by RabbitMQ. On `RETURNED`, also log sanitized `replyCode` and `replyText`; on `UNKNOWN`, log the deadline and whether a retry was scheduled.

**Never log raw message bodies or `ReturnedMessage.getMessage()`.** Returns often contain **the full message**, which may hold PII, tokens, or financial data. If routing keys include sensitive tenant IDs, mask or alias them per policy. Never write passwords, TLS keys, or credentialed connection URIs into logs.

### 14.2. Recommended Application Metrics

| Recommended Metric | Low-Cardinality Tags | What to Distinguish |
| --- | --- | --- |
| `app_amqp_publish_attempts_total` | `service`, `exchange_alias` | Count of **attempts**, distinct from unique business events. |
| `app_amqp_publish_outcomes_total` | `outcome`, `event_type` | `CONFIRMED_NO_RETURN`, `RETURNED`, `NACK`, `UNKNOWN`. |
| `app_amqp_confirm_latency_seconds` | `exchange_alias`, `outcome` | Time from publish attempt to confirm, not business processing time. |
| `app_amqp_inflight_attempts` | `broker_alias` | Backpressure and awaiting futures. |
| `app_amqp_outbox_pending_age_seconds` | `event_type` | Work not yet broker-confirmed and how long it has waited. |
| `app_amqp_consumer_processed_total` | `consumer_name`, `event_type` | Business events committed at destination. |
| `app_amqp_consumer_duplicates_total` | `consumer_name` | Duplicate event IDs blocked by the inbox. |
| `app_amqp_dlq_oldest_age_seconds` | `queue_group` | Consumer-side failed messages, **not publisher returns**. |

These are **custom metric names**, not all built into Spring Boot Actuator or the RabbitMQ exporter. **Never put `eventId` or `attemptId` in Prometheus/Micrometer tags** due to extreme cardinality; they belong in structured logs, traces, and the outbox database.

### 14.3. Three Dashboards to Separate

1. **Publisher dashboard:** sent attempts, ACK, NACK, returned, unknown, p95/p99 confirm latency, pending confirms, blocked connections.
2. **Broker dashboard:** exchange route rates, queue ready/unacked, bindings, memory/disk alarms, publisher confirms, channel closures.
3. **Business dashboard:** oldest outbox pending age, inbox processed events, duplicate suppressions, terminal failures, end-to-end business latency.

**Never equate "100% publisher ACK" with "100% order fulfillment"**. When a queue has no consumer, every `order.queued` publish in this lab still gets a confirm ACK while business completion remains 0.

## 15. Results Checklist and Required Evidence

After running the lab, fill this table with **actual observed results**:

| Test | eventId | attemptId | Confirm? | Return? | Which Queue Received? | Consumer Processed? | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A — matched key | *record* | *record* | *measure* | *measure* | *measure* | *measure* | *measure* |
| B — no binding | *record* | *record* | *measure* | *measure* | *measure* | *measure* | *measure* |
| C — consumerless queue | *record* | *record* | *measure* | *measure* | *measure* | *measure* | *measure* |
| D — future pending | *record* | *record* | *unclear* | *unclear* | *unclear* | *unclear* | `UNKNOWN` |
| E — missing exchange | *record* | *record* | *measure* | *measure* | *measure* | *measure* | *measure* |
| F — late confirm / retry | *record* | *two attempts* | *measure* | *measure* | *measure* | *measure* | *measure* |

**Never fill "measure" cells with guessed numbers.** Differences in brokers, queue types, versions, networks, and timing make NACK/timeout outcomes non-constant.

### 15.1. Technical Pre-Flight Checklist

- [ ] Using **RabbitMQ AMQP 0-9-1** and matching Spring Boot/Spring AMQP dependencies.
- [ ] Testcontainers broker or demo environment has permissions and declared exchanges/queues/bindings.
- [ ] `publisher-confirm-type=correlated`, `publisher-returns=true`, and `template.mandatory=true` are active on the right template/factory.
- [ ] Each publish uses a **separate `CorrelationData`** with a unique `attemptId`.
- [ ] The same `eventId` is preserved across retries; `attemptId` is never used as the business dedup key.
- [ ] Outcome classification inspects **both `confirm.isAck()` and `correlation.getReturned()`**.
- [ ] Callbacks never block long or perform unbounded work on I/O/executor threads.
- [ ] Wait deadline does not destroy late confirm capture and never deletes outbox rows.
- [ ] Non-existent exchange is distinguished from existing exchange with no matching binding.
- [ ] **Publisher confirm** and **consumer ACK** are tracked and evaluated separately.
- [ ] Tests run against an isolated broker/vhost and never purge/delete production resources.

### 15.2. Pre-Production Reliability Checklist

- [ ] Business events are written using a **transactional outbox** in the source business transaction.
- [ ] Attempts are persisted before publishing with `eventId`/`attemptId`, deadline, and state.
- [ ] Event state updates use versioning/CAS so old callbacks never overwrite newer results.
- [ ] `RETURNED` is treated as a routing incident rather than infinitely retried with the same bad key.
- [ ] `NACK` is classified by cause/broker health and retried with backoff.
- [ ] `UNKNOWN` is persisted, reconciled, and retried with the same business ID per policy.
- [ ] In-flight futures, retry rates, queue backlog, and callback work are bounded.
- [ ] Consumers enforce **inbox/idempotency** inside real business transactions.
- [ ] Consumer failures have bounded retries, DLQ/quarantine, and controlled redrive.
- [ ] Alerts exist for returned/nack/unknown spikes, oldest outbox age, and business completion lag.
- [ ] Auditing and retention protect PII/secrets in payloads, logs, outboxes, and returned messages.

## 16. Extension Exercises

### Exercise 1 — Switching to a Topic Exchange

Replace `DirectExchange` with `TopicExchange`. Use routing key `orders.created.v1.enterprise` and binding `orders.created.v1.*`. Send a key with an extra `region` segment; use publisher returns to prove `*` matches **exactly one** segment. Try binding `orders.created.#` and compare. Use dedicated test queues per pattern to avoid leftover data confusion.

### Exercise 2 — Proving ACK Does Not Mean Processing Succeeded

Create a listener that intentionally throws after the broker confirms the publish. Distinguish:

- Producer: `CONFIRMED_NO_RETURN` because the message entered the queue.
- Consumer: exception, retry, or DLQ per policy.
- Business: incomplete if the DB rolled back.

Do not set `defaultRequeueRejected=true` for an unretried poison message on a shared broker; provision a separate DLX/binding if testing DLQ flow.

### Exercise 3 — Intentionally Missing Binding

Send `order.no-binding` to a valid exchange and verify `ReturnedMessage.replyCode=312` in the lab. Add a binding for that key and send a **new event**; observe no return occurs. Do not expect the previously returned message to be retained by the broker and replayed when the new binding appears.

### Exercise 4 — Testing Two Attempts for One Event

Create an outbox entry with `eventId=evt-repeat-7001`. Publish twice with different `attemptId`s yet the same `eventId`, while the consumer stores an inbox row keyed by `eventId`. Verify two physical deliveries can arrive while the DB records only one side effect. Prove it with a SQL query/constraint, not just by counting `@RabbitListener` invocations.

### Exercise 5 — Replaying `UNKNOWN` After Restart

In a test environment, create an `IN_FLIGHT` attempt and simulate a process crash before the callback updates the DB. When the dispatcher restarts, mark the old attempt `UNKNOWN` after its lease/deadline; send a new attempt with the same `eventId`, observe the confirm, and reconcile with the consumer. You do not need to crash the broker to test outbox state transitions.

### Exercise 6 — Observing Late Callbacks

Add a simulated executor delaying **outbox state persistence** after the callback fires (without delaying actual AMQP protocol/return callback processing). Send two attempts and deliver outcomes in reverse order. Implement CAS so an event already `BROKER_CONFIRMED` cannot be overwritten by an older attempt's `NACK`/`UNKNOWN`.

### Exercise 7 — Non-Existent Exchange Error

In an isolated Testcontainers test, publish to a non-existent exchange. Capture the broker error log, Java exception/correlation future, and channel recovery. Explain why **no `NO_ROUTE` publisher return occurs** and why this must not be confused with a message entering a DLQ.

## 17. Self-Check Questions

**Question 1.** `RabbitTemplate.send()` returns without throwing an exception. Can you immediately mark the outbox event `BROKER_CONFIRMED`?

**Answer:** No. `send()` is an asynchronous publish call; you must await the publisher confirm and inspect returns. Before an outcome arrives, the state is `IN_FLIGHT`, or `UNKNOWN` once the deadline passes.

**Question 2.** The broker sends `basic.return` and then `basic.ack` for the same message. Is that a contradictory error?

**Answer:** No. For an unroutable mandatory publish, the broker sends return before confirm ACK. **ACK does not mean routed**; the application must classify the outcome as `RETURNED`.

**Question 3.** Why is a unique `CorrelationData.id` needed for each attempt?

**Answer:** So Spring correlates each confirm/return to the exact publish attempt without mixing up concurrent in-flight attempts. The business `eventId` must stay identical when retrying the same business event.

**Question 4.** Publishing to `orders.parked.q` with no consumer returns confirm ACK and no return. Is the order finished?

**Answer:** No. The broker stored the message in the queue; `@RabbitListener` has not processed it and the business DB has not committed. Separate broker acceptance from business completion.

**Question 5.** The future has not completed before a 2-second timeout. Can you conclude RabbitMQ never received the message?

**Answer:** No. The confirm may be delayed/lost in transit or the broker may be blocking publishers; `UNKNOWN` merely means insufficient evidence at the deadline.

**Question 6.** When retrying an `UNKNOWN` message, should you generate a new `eventId` or a new `attemptId`?

**Answer:** Keep the **`eventId`** so the consumer stays idempotent, and generate a **new `attemptId`** per publish attempt. Persist each attempt's outcome for reconciliation.

**Question 7.** A producer sends to a non-existent exchange; will RabbitMQ return it with code 312?

**Answer:** No. A missing exchange typically causes a **channel `NOT_FOUND`** error. Code 312 `NO_ROUTE` occurs when the exchange exists yet no queue matches a mandatory publish.

**Question 8.** What is the drawback of calling `CompletableFuture.orTimeout(...)` directly on the correlation future in this lesson?

**Answer:** It completes the root future with a timeout exception, preventing late confirm evidence from resolving through that future. Use `get(timeout)` to take an **`UNKNOWN` snapshot** without destroying the future, or use a separate deadline stage.

**Question 9.** Why do we need two tables, `outbox_events` and `publish_attempts`?

**Answer:** Because one business event may go through multiple physical publish attempts whose outcomes arrive late or out of order. Separating tables preserves history and stops stale callbacks from overwriting newer states.

**Question 10.** A consumer receives the same `eventId` twice; does that mean publisher confirms are broken?

**Answer:** Not necessarily. At-least-once delivery, a lost consumer ACK, a producer retrying `UNKNOWN`, or an outbox dispatcher restart can all cause duplicates. Use an idempotent consumer/inbox and reconcile by business ID.

**Question 11.** Can you reliably detect unroutable messages by watching the DLQ?

**Answer:** Not reliably. Publisher returns occur when an exchange cannot route a message; DLQs capture dead-lettered messages from queues under different rules. Use publisher returns/mandatory to detect unroutable publishes.

**Question 12.** Why shouldn't `CONFIRMED_NO_RETURN` be named `BUSINESS_SUCCESS`?

**Answer:** It is only publish evidence on the producer/broker boundary. The consumer may not have run yet, may fail, or may roll back. Business success requires a durable signal or outcome from the target service.

## 18. Summary

This lab established **evidence-based publish classification** in Spring AMQP:

- **Correlated publisher confirms** tell you whether RabbitMQ sent **ACK/NACK** for a given **attempt's** `CorrelationData`.
- **Mandatory publisher returns** catch **unroutable** messages; an **ACKed publish can still be `RETURNED`**.
- **`UNKNOWN`** represents **no definitive answer before the deadline**—it is not `NACK` and does not prove the broker missed the message.
- **Consumer ACK** and business completion are separate stages and must never be inferred from publisher confirms.

To achieve **reliable at-least-once delivery**, store business events in a **transactional outbox**, persist a **distinct `attemptId` per publish**, keep **`eventId` stable** across retries, enforce an **idempotent inbox** on the consumer, and reconcile end-to-end. When failures occur, inspect exchanges, queues, bindings, publisher returns, confirms, connection alarms, and business state before replaying. This avoids both **silent message loss** and **duplicate side effects** when publish outcomes are uncertain.

### Official References

- [Spring AMQP 3.2 — RabbitTemplate: Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/3.2/amqp/template.html): `mandatory`, `publisherReturns`, `ConfirmCallback`, `ReturnsCallback`, `CorrelationData`, and futures.
- [Spring AMQP 3.2 — Sending Messages](https://docs.spring.io/spring-amqp/reference/3.2/amqp/sending-messages.html): `send/convertAndSend` overloads with `CorrelationData`.
- [Spring AMQP 3.2 — CorrelationData Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/CorrelationData.html): `getFuture()`, `getReturned()`, ID uniqueness.
- [Spring AMQP 3.2 — RabbitTemplate Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): publisher confirm/return APIs.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.publisher-confirm-type` and `publisher-returns`.
- [Spring Boot — Testcontainers and Service Connections](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html): `RabbitMQContainer`, `@ServiceConnection`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm timing, return-before-ACK ordering, and consumer ACK distinctions.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): missing-exchange errors, unroutable mandatory messages, alternate exchanges.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout and routing via bindings.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): blocked publisher connections under resource pressure.
