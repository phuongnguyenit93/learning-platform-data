# Distinguishing Broker Publish Acceptance from Consumer Processing Completion

## 1. Foundational Question: What Does "Sent Successfully" Mean?

In a **Spring AMQP** application, we often write:

```java
rabbitTemplate.convertAndSend(
    "orders.events",
    "orders.created",
    "order-101"
);
```

If this call does not throw an exception, can we conclude that **the Email Service has sent the email**, **the Payment Service has updated the database**, or at least **the message is sitting in the destination queue**? **No.**

A message crosses multiple independent boundaries:

1. **Application calls the send API:** `RabbitTemplate` creates an AMQP message and publishes it over the RabbitMQ connection.
2. **Broker handles the publish:** RabbitMQ receives and processes the publish, and may emit a **publisher confirm** to the producer.
3. **Broker routes the message:** the exchange looks up destination queues; if the message is unroutable and the publisher requested it, the broker sends **basic.return**.
4. **Consumer processes the delivery:** the broker delivers the message from the queue to a consumer; the consumer acknowledges with a **consumer acknowledgement** once the work is complete according to configuration.

These signals have **different senders, receivers, purposes, and timing**. They do not form a "single ACK" that guarantees the entire business workflow.

This lesson belongs to the **Confirms and Returns** chapter of the **SPRING_AMQP** module, focusing on the relationship between `RabbitTemplate`, exchange, queue, binding, and `@RabbitListener`. Separating these boundaries helps you configure delivery acknowledgements, retries, dead-lettering, transactions, and reliable observability for asynchronous systems.

### Learning Outcomes

After this lesson, you can:

- Explain **publisher confirm ACK/NACK**, **publisher return**, and **consumer ACK/NACK/reject**.
- Determine what each signal **proves and does not prove**.
- Correctly interpret the case of **confirm ACK when no queue receives the message**.
- Configure `publisher-confirm-type: correlated`, `publisher-returns`, and `mandatory` in Spring Boot.
- Use `CorrelationData` to track the confirm/return of each publish attempt.
- Use `@RabbitListener` to observe processing completion, redelivery, and acknowledgement boundaries.
- Design business state, idempotency, and outbox patterns when a publish outcome is uncertain.

## 2. Diagram: One Message, Three Different Feedback Signals

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer / RabbitTemplate
    participant E as RabbitMQ / Exchange
    participant Q as Queue
    participant C as Consumer / @RabbitListener
    P->>E: basic.publish(exchange, routingKey, message)
    E->>Q: Route if binding matches
    opt No destination and mandatory=true
        E-->>P: basic.return (unroutable)
    end
    E-->>P: Publisher confirm ACK/NACK
    Q->>C: basic.deliver
    C->>C: Business processing
    C-->>Q: Consumer basic.ack / basic.nack / basic.reject
```

**The diagram illustrates the roles and does not impose an absolute ordering between publisher confirm and consumer acknowledgement.** A fast consumer may receive/process the message before the producer application observes the confirm callback; events across separate connections/channels do not share a global ordering that the application can rely on as a business guarantee. When a publisher return occurs alongside a confirm, Spring AMQP provides coordination rules so the sender processes the returned message information before completing the corresponding confirm future.

### Core Comparison Table

| Signal | Who sends it? | Who receives it? | What does it tell you? | What it does **not** prove |
| --- | --- | --- | --- | --- |
| **Publisher confirm ACK** | RabbitMQ broker | Publisher | The broker processed/accepted the publish under the confirm and queue type/topology rules | That a consumer received or processed the business work; that the routing key definitely has a destination queue |
| **Publisher confirm NACK** | RabbitMQ broker | Publisher | The broker could not confirm the publish under the confirm mechanism | That the message definitely does not exist anywhere; that retrying will not create duplicates |
| **Publisher return** | RabbitMQ broker | Publisher | A `mandatory` publish could not be routed to a suitable queue | That the broker failed or must send a confirm NACK |
| **Consumer ACK** | Consumer or listener container | RabbitMQ broker | The delivery has been acknowledged by the consumer as configured by the app/container | That the publisher observed a confirm; that side effects are guaranteed by a system-wide transaction |
| **Consumer NACK/REJECT** | Consumer or listener container | RabbitMQ broker | The delivery was rejected, and may be requeued or dead-lettered depending on options | That the publisher was NACKed; that the broker will safely retry indefinitely |

Note that **publisher confirm ACK** and **consumer ACK** both contain the word "ack", yet they belong to **two separate mechanisms**. An application can observe a successful publisher confirm while no consumer is running at all.

## 3. Publisher Confirms: Broker Processing the Publish

### 3.1. Nature of Publisher Confirms

RabbitMQ supports **publisher confirms** as an extension to AMQP 0-9-1. When a publisher enables confirms on a channel, the broker notifies the publisher about publishes processed under broker conditions using:

- **ACK:** the broker confirms the publish.
- **NACK:** the broker declines to confirm the publish, typically associated with a broker-side error or special condition.
- **No confirm within timeout:** the producer **cannot be sure** whether the broker processed the publish; this is an **unknown outcome**, not equivalent to an explicit NACK.

Confirms can arrive asynchronously and are correlated to publishes by sequence/channel. Spring AMQP provides mapping via `CorrelationData` so application code does not have to manually manage channel delivery tag details.

### 3.2. What Does a Confirm ACK Guarantee?

A publisher confirm ACK indicates that the broker accepted/processed the publish according to the confirmation rules applying to the involved queues. For persistent messages routed to durable queues, when the confirm is issued relates to the storage guarantees of the queue type; with quorum queues, consensus/replication plays a key role.

However, an ACK does **not** mean:

- Future infrastructure failures can never cause data loss.
- The message has been delivered to a listener.
- The listener has finished sending an email or writing to the DB.
- The publish was definitely routed to a queue in the **unroutable** case.
- The system has an **end-to-end exactly-once** guarantee.

Reliability must be evaluated together with **durable exchanges/queues**, message delivery mode, queue type (classic/quorum), node count, replication mechanisms, and operational policies.

### 3.3. Confirm ACK When Unroutable

This is a very important scenario:

```text
Producer:
  exchange   = orders.events
  routingKey = orders.unknown

RabbitMQ:
  Exchange orders.events exists.
  No matching binding exists.
  The message is not routed to any queue.

If mandatory=false:
  There may be no basic.return.
  The publisher can still receive a confirm ACK.

If mandatory=true and there is no destination (including fallback routes):
  The broker sends basic.return.
  The publisher can still receive a confirm ACK for the processed publish.
```

Why? **Confirm** answers "how did the broker handle the publish", whereas **return** answers "was there a destination queue that received the message from routing". They are two distinct pieces of information.

### 3.4. Confirm NACK and Connection Loss

A broker NACK is relatively rare compared to an ACK under normal conditions. However, **losing the connection or timing out while waiting for a confirm** is a much more common scenario in system design:

- The client sends a publish.
- The broker may have received and persisted the message.
- The connection drops before the client reads the confirm.
- The client cannot conclude the publish failed merely because it did not see an ACK.

If the publisher **retries immediately**, it may produce two equivalent messages. Therefore, you should use a stable `eventId`/`commandId`, persist publish state, and design idempotent consumers. Publisher confirms are the foundation for **at-least-once publishing**, and do not automatically provide exactly-once delivery.

## 4. Publisher Returns: Detecting Unroutable Messages

### 4.1. When Does RabbitMQ Send basic.return?

In AMQP 0-9-1, a producer publishes to an **exchange** with a **routing key**. The exchange selects queues according to bindings.

When a message cannot be routed to any queue, RabbitMQ only returns the message via `basic.return` when appropriately requested, typically **`mandatory=true`** and there is no path to a destination queue.

```mermaid
flowchart TD
    P["Producer publish<br/>exchange + routing key"] --> E{"Exchange exists?"}
    E -->|"No"| X["Channel error / publish failure<br/>not a normal basic.return"]
    E -->|"Yes"| R{"Destination queue<br/>after routing?"}
    R -->|"Yes"| Q["Route to queue"]
    R -->|"No"| M{"mandatory=true?"}
    M -->|"Yes"| RT["basic.return<br/>unroutable"]
    M -->|"No"| D["Message may be dropped<br/>without return"]
    Q --> A["Publisher confirm based on<br/>publish handling outcome"]
    RT --> A
    D --> A
```

If an exchange has an **alternate exchange** and the alternate exchange successfully routes the message, that fallback route can deliver the message to another queue without triggering a return. When debugging, always inspect **the entire topology**, not just a single primary binding.

### 4.2. Return Is Not a Confirm NACK

| Case | Publisher return | Publisher confirm |
| --- | --- | --- |
| Valid exchange, unmatched routing key, `mandatory=true` | May receive **return** | Usually receives **ACK** |
| Valid exchange, unmatched routing key, `mandatory=false` | Usually **no return** | Can still receive **ACK** |
| Valid exchange, message routed to queue | No unroutable return | Can receive ACK |
| Publish to non-existent exchange | Not a normal return case; channel errors | May cause exception/channel close; do not assume a normal NACK |
| Broker cannot process publish | Not necessarily a return | May NACK or connection/channel error |

**You need both confirms and returns** if your business logic wants to distinguish "the broker accepted the publish" from "the message actually had a destination". Even when you know it was routed to a queue, you still do not know whether a consumer has finished processing it.

### 4.3. One Publish with Multiple Destination Queues

With a topic exchange, a single message may match **three bindings to three queues**. The broker can route a copy of the message to all three. The publisher can receive **one confirm for the publish**, not three corresponding consumer ACKs.

Each queue then has its own consumer and acknowledgement lifecycle:

```text
                    -> notifications.q -> NotificationListener -> ACK
Producer -> Exchange
                    -> analytics.q     -> AnalyticsListener     -> ACK
                    -> audit.q         -> AuditListener         -> error / not ACKed
```

A publisher that receives a confirm ACK **cannot infer** that all three listeners succeeded. If the business requirement is "all three services have completed", you need an **application-level status tracking mechanism** (outcome events, status DB, saga/workflow, etc.), rather than relying on publisher confirms.

## 5. Consumer Acknowledgement: How Far Has Delivery Been Processed?

### 5.1. Lifecycle from Queue to Consumer

The broker transfers messages from a queue to a consumer. With AMQP 0-9-1 manual acknowledgement, a consumer can use:

- `basic.ack` to acknowledge a delivery.
- `basic.nack` with `requeue=true/false`.
- `basic.reject` to reject a delivery.

In Spring AMQP, `@RabbitListener` typically runs inside a listener container that manages consumers, message conversion, and acknowledgement.

Example:

```java
@RabbitListener(queues = "orders.work.q")
public void onMessage(String orderId) {
    processOrder(orderId);   // Must finish processing before returning.
}
```

In **`AcknowledgeMode.AUTO`**, the Spring listener container normally **ACKs after the handler method completes successfully**. If the listener throws an exception, the container may reject/nack, requeue, or route the message to a dead-letter flow according to configuration.

**Spring's `AUTO` is not RabbitMQ's `autoAck=true`:** the names look similar, but their semantics are different.

### 5.2. Three Acknowledge Modes in Spring Listener Containers

| Spring listener acknowledge mode | Who acknowledges? | Consequence |
| --- | --- | --- |
| **AUTO** | Listener container ACKs after successful processing or rejects/nacks per error rules | Usually sensible for basic `@RabbitListener` methods |
| **MANUAL** | Consumer code explicitly calls ACK/NACK/REJECT via `Channel` | Fine-grained control, while taking responsibility for not forgetting to ACK |
| **NONE** | Consumer uses RabbitMQ's auto-ack mechanism | Message is considered delivered without waiting for business completion; increases risk of lost work if consumer crashes |

**AUTO** avoids manual delivery-tag boilerplate, but does **not** create an automatic transaction with a DB or email provider. If a method returns normally after **swallowing an exception**, the framework may ACK even though the business work did not succeed.

### 5.3. When a Consumer Encounters an Error

Suppose a listener writes to a DB:

```java
@RabbitListener(queues = "payments.capture.q")
public void capturePayment(String paymentId) {
    paymentService.capture(paymentId);
}
```

Possible outcomes:

| Situation | Consumer outcome | Related publisher confirm? |
| --- | --- | --- |
| Processing succeeds and container sends ACK | Queue completes the delivery | **Does not change** the confirm already sent to the publisher |
| Exception before updating DB | May requeue, retry, or go to DLQ depending on config | Does not cause the broker to send a publisher NACK back to the original publisher |
| DB commit succeeds but connection drops before ACK | May be redelivered, leading to duplicate processing | Publisher may have received confirm ACK long ago |
| Malformed JSON, conversion error before invoking method | Container error handler processes it | Publisher confirm does not validate consumer schema/logic |
| Consumer is not running | Message may remain ready in the queue | Publisher can still receive a confirm ACK |

### 5.4. ACK Does Not Mean Business Work Completed Across All Systems

If a listener simply calls an external API and receives "202 Accepted", the listener's ACK only proves that the method completed according to **the application's definition of success**. It does not guarantee that the external service completed the final work.

Similarly, if a handler processes asynchronously and returns before work finishes, you need to design the listener lifecycle or asynchronous return handling and error handling properly; do not treat ACK as an end-to-end completion state.

**Business boundaries** must be explicitly defined: "command received", "DB persisted", "notification sent", or "payment workflow completed".

## 6. Decision Matrix: How the Three Signals Work Together

Suppose a producer sends `OrderCreated`:

| Situation | Confirm | Return | Consumer | Safe conclusion |
| --- | --- | --- | --- | --- |
| Exchange exists, queue has binding, listener processes fine | ACK | None | ACK | Broker processed publish; listener completed per current logic |
| Exchange exists, wrong routing key, `mandatory=true` | Usually ACK | Present | No delivery | **Unroutable**, do not mark as delivered to destination |
| Exchange exists, wrong routing key, `mandatory=false` | May ACK | None | No delivery | Confirm ACK is **insufficient** to prove successful routing |
| Exchange does not exist | Channel error; do not assume a normal NACK | Not a normal basic.return | No delivery | Topology/publish error must be handled |
| Queue has message but no consumer | ACK may occur | None | No ACK yet | Message is waiting; business processing not finished |
| Consumer errors and requeues | ACK may already have been sent earlier | None | NACK/requeue/redelivery | Publisher does not receive "consumer failed" via confirms |
| Consumer writes DB then crashes before ACK | ACK may already have been sent earlier | None | No ACK yet; redelivery possible | Idempotency required |
| Producer loses connection while awaiting confirm | ACK/NACK unknown | May not be observed | May or may not have processed | **Unknown outcome**, avoid blind retry |
| Message routed to 2 queues, only 1 consumer finishes | One confirm for the publish | None if destination queues exist | One ACK, one unacked | Application-level tracking needed if waiting for both |

These signals may be logged at different times, and **this table does not imply all states are observable from a single application**. The publisher does not directly know whether a consumer has ACKed unless the system adds a business-status feedback channel.

## 7. Spring Boot Configuration: Correlated Confirms + Returns

### 7.1. Prerequisites

This example uses:

- Java 17+.
- Spring Boot with `spring-boot-starter-amqp`.
- RabbitMQ running at `localhost:5672`, Management UI at `http://localhost:15672`.
- A direct exchange `orders.events`, queue `orders.created.q`, and binding key `orders.created`.

Run RabbitMQ locally if you do not have one yet:

```bash
docker run -d --name rabbitmq-confirms-demo \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

In a default local environment, you can log into the Management UI with `guest/guest`. For production, use dedicated credentials; RabbitMQ restricts remote connections for the `guest` account, and real credentials should not be stored in source code.

### 7.2. Maven Dependency

Add to `pom.xml` in a properly managed Spring Boot project:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

If using Gradle, the equivalent dependency is:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

### 7.3. application.yml

```yaml
spring:
  application:
    name: confirms-returns-demo
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
```

Explanation of key properties:

| Property | Meaning |
| --- | --- |
| `publisher-confirm-type: correlated` | Enables correlated publisher confirms to map outcomes to each publish via `CorrelationData`. |
| `publisher-returns: true` | Allows the publisher to receive return notifications for unroutable messages. |
| `template.mandatory: true` | Instructs the broker to return messages when they cannot be routed to a queue under `mandatory` semantics. |
| `acknowledge-mode: auto` | The listener container acknowledges deliveries after the handler method succeeds. |

The first three settings are on the **publisher side**, and the last is on the **consumer side**. They do not replace one another.

**If you only enable `publisher-returns=true` while `mandatory=false`**, the broker may drop unroutable messages without sending `basic.return`; enable both when your goal is detecting routing failures.

## 8. Spring Boot Example: Publisher, Topology, Listener

Demo goal: publish once with the **correct routing key** and once with an **invalid routing key**, to observe that a confirm ACK can appear in **both** cases while only one reaches a destination queue.

The Java classes use package `com.example.confirmsdemo`.

### 8.1. Declaring the Direct Exchange, Queue, and Binding

File `RabbitTopology.java`:

```java
package com.example.confirmsdemo;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "orders.created.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(
            Queue ordersQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

`QueueBuilder.durable(...)` declares a durable queue; this is only one piece of reliability. To verify publishing into the right queue, the producer must observe confirms/returns; to process business logic safely, the consumer needs ack/idempotency.

In typical Spring Boot apps, `RabbitAdmin` declares topology beans once a connection is established; if the application lacks permission to declare topology or the broker already has a queue/exchange with the same name but incompatible attributes, provision it beforehand or align the configuration.

### 8.2. Publisher Tracking CorrelationData

File `ConfirmedPublisher.java`:

```java
package com.example.confirmsdemo;

import java.util.UUID;

import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedPublisher {

    private final RabbitTemplate rabbitTemplate;

    public ConfirmedPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String routingKey, String orderId) {
        String publishId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(publishId);

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.printf(
                    "[CONFIRM] id=%s error=%s%n",
                    publishId, error.getMessage()
                );
                return;
            }

            if (!confirm.isAck()) {
                System.err.printf(
                    "[CONFIRM] id=%s NACK reason=%s%n",
                    publishId, confirm.getReason()
                );
                return;
            }

            ReturnedMessage returned = correlation.getReturned();
            if (returned != null) {
                System.err.printf(
                    "[RETURN] id=%s exchange=%s key=%s reply=%s%n",
                    publishId,
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyText()
                );
                System.out.printf(
                    "[CONFIRM] id=%s ACK but UNROUTABLE%n",
                    publishId
                );
                return;
            }

            System.out.printf(
                "[CONFIRM] id=%s ACK and no RETURN observed%n",
                publishId
            );
        });

        rabbitTemplate.convertAndSend(
            RabbitTopology.EXCHANGE,
            routingKey,
            orderId,
            correlation
        );

        System.out.printf(
            "[SENT] id=%s key=%s payload=%s%n",
            publishId, routingKey, orderId
        );
    }
}
```

Example breakdown:

1. `CorrelationData` carries an ID to correlate confirm results to a **specific publish attempt**.
2. `getFuture()` provides the confirm result asynchronously.
3. `confirm.isAck()` describes the broker ACK/NACK for the publish.
4. `correlation.getReturned()` lets you check whether the message was returned as unroutable when returns and mandatory are enabled.
5. If confirm is ACK but `returned != null`, the application must treat this publish as **not having reached the intended queue**, even though the broker processed the publish.
6. If confirm is ACK and `returned == null`, there is basis to treat the publish as not returned under the current topology/mandatory settings, **but do not infer that a consumer has finished processing it**.

In Spring AMQP versions supporting correlated returns, returned message info is populated on `CorrelationData` before its confirm future completes, enabling both outcomes to be handled together for a single publish. Verify the API of the Spring AMQP version you are using if production code depends on this ordering.

**The `[SENT]` line is not proof the broker received it.** Callbacks may appear after or even before the `[SENT]` line is printed, depending on execution speed.

### 8.3. Consumer Demonstrating Post-Processing ACK

File `OrdersListener.java`:

```java
package com.example.confirmsdemo;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {

    @RabbitListener(queues = RabbitTopology.QUEUE)
    public void onOrder(String orderId) {
        System.out.println("[CONSUMER] starting " + orderId);

        // In a real app: check idempotency, update DB, ...
        System.out.println("[CONSUMER] completed " + orderId);
    }
}
```

In `AUTO` mode, when the method finishes normally, the listener container sends a consumer ACK. The `[CONSUMER] completed` log shows the method ran to the end, but **is not the ACK packet itself** and does not guarantee DB or external services committed if business code does not verify it.

### 8.4. Bootstrap Sending Two Messages

File `ConfirmsDemoApplication.java`:

```java
package com.example.confirmsdemo;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ConfirmsDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfirmsDemoApplication.class, args);
    }

    @Bean
    ApplicationRunner demo(ConfirmedPublisher publisher) {
        return args -> {
            publisher.publish("orders.created", "order-101");
            publisher.publish("orders.unknown", "order-102");
        };
    }
}
```

Run:

```bash
./mvnw spring-boot:run
```

On Windows PowerShell:

```powershell
.\mvnw.cmd spring-boot:run
```

The application sends one valid message and one message with no matching binding. With the broker running and the listener subscribed to the queue, we observe asynchronous confirms in the console logs.

**Expected semantic output** (log line order may vary):

```text
[SENT] id=<id-1> key=orders.created payload=order-101
[SENT] id=<id-2> key=orders.unknown payload=order-102

[CONFIRM] id=<id-1> ACK and no RETURN observed
[CONSUMER] starting order-101
[CONSUMER] completed order-101

[RETURN] id=<id-2> exchange=orders.events key=orders.unknown reply=NO_ROUTE
[CONFIRM] id=<id-2> ACK but UNROUTABLE
```

**Do not assume ordering** where `[CONFIRM]` must precede `[CONSUMER]`; confirms and consumer deliveries/acks travel over separate flows/connections. The second publish can be ACKed on the publisher side while **no listener ever receives `order-102`**.

In the RabbitMQ Management UI, inspect exchange `orders.events`, queue `orders.created.q`, and binding key `orders.created`. The queue has no binding for `orders.unknown`, so that publish is returned when `mandatory=true`.

## 9. Using ReturnsCallback for Centralized Observation

Beyond `CorrelationData.getReturned()`, `RabbitTemplate` supports a global callback when the broker returns a message:

```java
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
        "[RETURN CALLBACK] exchange=%s key=%s code=%d text=%s%n",
        returned.getExchange(),
        returned.getRoutingKey(),
        returned.getReplyCode(),
        returned.getReplyText()
    );
});
```

Register this callback **once in bean configuration**, not on every publish call. For example, when registering in `@Configuration`:

```java
@Bean
RabbitTemplate rabbitTemplate(
        org.springframework.amqp.rabbit.connection.ConnectionFactory factory) {

    RabbitTemplate template = new RabbitTemplate(factory);
    template.setMandatory(true);
    template.setReturnsCallback(returned ->
        System.err.println("Unroutable: " + returned.getRoutingKey())
    );
    return template;
}
```

**Practical configuration note:** When you define your own `RabbitTemplate` bean instead of Spring Boot's auto-configured bean, make sure confirms/returns settings, message converters, and other configurations are all applied. If you do not want to replace the auto-configured bean, you can centralize callbacks via configuration or customizers suited to your Spring Boot version.

A template supports only one `ReturnsCallback` at a time; multiple components needing notifications should dispatch from a centralized callback to services by ID.

**Do not confuse a returns callback with a consumer error handler.** `ReturnsCallback` runs on the publisher side when a message has no destination queue, whereas a listener error handler runs on the consumer side when processing a delivery throws an error.

## 10. Consumer Manual ACK: When Do You Need Direct Control?

For simple use cases, `@RabbitListener` with `AUTO` is usually sufficient. If you need explicit control over when ACK/NACK is sent, Spring AMQP allows using `MANUAL` with the RabbitMQ Java client `Channel`.

Illustrative example:

```java
@RabbitListener(queues = "orders.work.q", ackMode = "MANUAL")
public void handle(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel) throws java.io.IOException {

    long tag = message.getMessageProperties().getDeliveryTag();

    try {
        process(message.getBody());
        channel.basicAck(tag, false);
    } catch (KnownInvalidPayloadException ex) {
        channel.basicReject(tag, false); // Do not requeue; check DLX policy.
    } catch (Exception ex) {
        channel.basicNack(tag, false, true); // Requeue: risk of tight loop.
    }
}
```

This is an **illustrative snippet**, not a standalone runnable class: `process(...)` and `KnownInvalidPayloadException` must be defined in your application. Across Spring AMQP versions, `ackMode = "MANUAL"` on the annotation is supported; it can also be configured on the listener factory for uniform control.

Key points to remember:

- `basicAck(tag, false)` acknowledges the current delivery on that channel.
- `basicReject(tag, false)` does not requeue; the message can go to a DLQ if the queue has a dead-letter exchange configured.
- `basicNack(tag, false, true)` requests requeueing. Doing this indefinitely for a poison message can cause the broker to cycle the message continuously.
- **Do not ACK before essential side effects complete** unless the business accepts the risk of lost work.
- Do not call ACK twice for the same delivery tag; this can cause a channel error.
- If the channel closes before ACK, unacknowledged messages may be redelivered.

Manual ACK does not give publisher confirms any new meaning. It remains a **consumer-side** acknowledgement.

## 11. Retry and Dead-Lettering: What Happens After Consumer NACK?

Suppose the listener is processing `order-101` but the DB is temporarily unreachable:

```mermaid
flowchart TD
    A["Queue: orders.created.q"] --> B["@RabbitListener"]
    B --> C{"Processing succeeded?"}
    C -->|"Yes"| OK["Consumer ACK"]
    C -->|"No, recoverable"| R["Bounded retry<br/>backoff"]
    R --> B
    C -->|"Unprocessable"| N["Reject/NACK requeue=false"]
    N --> D["Dead-letter exchange"]
    D --> Q["Dead-letter queue"]
```

Depending on Spring listener container and broker configuration:

- An exception may cause the delivery to be requeued and redelivered.
- A retry advice can attempt processing several times before rejecting.
- With a DLX configured, messages rejected without requeueing can route to a DLQ.
- Conversion errors before invoking the method may be handled by a listener error handler; `try/catch` inside the method alone does not cover every failure.

**The publisher confirm for the original message is never "flipped to NACK"** just because the listener later fails. Observe retries/DLQ on the consumer side rather than using publisher callbacks as an indicator of business completion.

### Example Policy to Avoid Infinite Requeueing

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        default-requeue-rejected: false
```

This configuration causes exceptions to be rejected without requeueing in applicable handler paths (except for specialized exceptions/rules). If you want to retain failed messages for investigation, **you must create a DLX, binding, and DLQ**. Setting `default-requeue-rejected=false` without a DLX can drop messages, so do not copy this straight into production without building an error-handling path.

## 12. Designing Business States by Boundary

A publish state model might look like:

| Application state | Entry condition | Appropriate action |
| --- | --- | --- |
| `PENDING` | Event created in the system, awaiting publish | Store in outbox or producer work queue |
| `PUBLISHING` | Sent via client, awaiting confirm | Wait for confirm within a bounded timeout |
| `BROKER_CONFIRMED` | Confirm ACK and no unroutable return observed per policy | Record that the broker accepted the publish |
| `UNROUTABLE` | Returned message received | Fix routing/topology, alert, redirect handling |
| `PUBLISH_REJECTED` | Confirm NACK received | Apply retry/backoff and investigate broker |
| `UNKNOWN` | Connection lost or timeout awaiting confirm | Reconcile, retry carefully with deduplication |
| `BUSINESS_COMPLETED` | Confirmed complete by the **consumer or application workflow** itself | Record business state independently of publisher confirm |

**Do not infer `BUSINESS_COMPLETED` from `BROKER_CONFIRMED`.** If the producer truly needs to know that the Email Service sent the email, you need an **outcome event, RPC with an explicit contract, business callback, status DB, or saga/workflow**.

### Example: Why Idempotency Is Needed

```text
T0 Producer sends OrderCreated(eventId=evt-101)
T1 RabbitMQ receives, routes, and stores it
T2 Producer loses connection before seeing the confirm
T3 Producer retries with the same eventId=evt-101
T4 Consumer receives two equivalent deliveries
T5 Consumer checks DB: evt-101 already processed? If yes, skip side effects
```

If a consumer blindly assumes "the broker confirmed it so there won't be duplicates", an order may be processed twice. One approach is creating a unique constraint on `eventId`/`commandId` in the DB, updating state in the same transaction as transactional side effects, and handling redeliveries using that key.

### Transactional Outbox

When a producer creates an order in the DB and then publishes an event, `@Transactional` on a Java service **does not automatically turn a DB transaction and a RabbitMQ publish into an atomic distributed transaction**.

An outbox pattern typically consists of:

1. In the same DB transaction, save the order and an outbox record with a unique `eventId`.
2. A publisher reads the outbox and uses `RabbitTemplate` to send the message.
3. Track confirms/returns; mark publish complete or retry according to the outcome.
4. Consumers handle messages idempotently because the publisher may resend when outcomes are uncertain.

The outbox strengthens the link between **producer DB changes** and **event emission**. It does not itself confirm that downstream consumers have finished business processing.

## 13. Four Essential Experiments to Distinguish the Three Signal Types

### Experiment A — Publish with Valid Key, Active Consumer

1. Run RabbitMQ and the demo app from section 8.
2. Send `orders.created` and observe `[CONFIRM] ACK`.
3. Observe `[CONSUMER] completed`.
4. In the Management UI, inspect consumer count and queue delivery/ack rates.

**Takeaway:** Publisher and consumer have separate signals. Both logs appear in a normal complete flow, yet the publisher does not receive the consumer ACK via its confirm callback.

### Experiment B — Publish with Invalid Key, mandatory=true

1. Keep exchange `orders.events` and queue `orders.created.q` with binding `orders.created`.
2. Send `orders.unknown`.
3. Observe `[RETURN]` and `[CONFIRM] ACK but UNROUTABLE`.
4. No `@RabbitListener` receives this message.

**Takeaway:** This directly demonstrates that **confirm ACK does not mean successful routing**, let alone consumer completion.

### Experiment C — Consumer Error, Publisher Still Gets Confirm

1. In a separate lab setup, create a listener that conditionally throws an exception for `order-101`.
2. Configure bounded retry and a DLX/DLQ before testing to avoid a tight requeue loop.
3. Send `orders.created` and observe the publisher confirm ACK.
4. Observe the exception/retry/DLQ on the consumer side.

**Takeaway:** Consumer errors occur **after the publish boundary**. The broker does not send a publisher NACK back simply because listener business logic failed.

### Experiment D — Lost Confirm or Connection

1. In a test environment, publish a message with a fixed `eventId`.
2. Simulate dropping the publisher connection while waiting for the confirm.
3. Record an **UNKNOWN** state instead of assuming failure.
4. Resend with the same `eventId` and verify the consumer's idempotency logic.

**Takeaway:** Over an unreliable connection, the producer must tolerate potential duplicates. Do not run this fault injection in production without a data-management plan.

## 14. Observability and Metrics to Separate

A dashboard with only a "publish success count" is not enough. Separate your metric groups:

| Group | Example metrics/logs | Questions answered |
| --- | --- | --- |
| **Publisher attempts** | `convertAndSend` count, synchronous errors, correlation ID | How many times did the app attempt to send? |
| **Publisher confirm** | ACK/NACK counts, confirm latency, timeout/unknown | How did the broker respond to publishes? |
| **Publisher returns** | Unroutable count, exchange, routing key, reply code/text | Did any message fail to enter a destination queue? |
| **Queue** | Ready, Unacked, queue depth, message age, consumer count | Are messages waiting, in flight, or building a backlog? |
| **Consumer** | Delivery count, ACK/NACK, redelivery, retry, DLQ | How were deliveries processed or unable to be processed? |
| **Business** | Order status, payment ID, email sent, event ID | Has the final business work completed? |

Use the `CorrelationData` ID to correlate a **publisher attempt** with its confirm/return, and a **business event ID** in the body/header to correlate retries, consumer processing, and business logs. The two IDs serve different purposes:

- **`publishAttemptId`:** may change on each send attempt.
- **`eventId`:** should remain stable across retries of the same business event.

When monitoring, do not log entire message bodies if they contain PII or secrets. Keep only necessary metadata such as event ID, routing key, queue, outcome, elapsed time, and exception type.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`convertAndSend` didn't throw, so the broker saved it and the consumer processed it." | Returning from the call is only a client API milestone; confirms, returns, and consumer/business signals are separate. |
| "A publisher confirm ACK proves a queue received the message." | An ACK can occur even for unroutable messages. |
| "Setting `publisher-returns=true` means you always get unroutables back." | Appropriate `mandatory` settings, topology, and callback/returned-message handling are required. |
| "If a message is returned, the publisher must receive a NACK." | Returns and confirms are independent; an unroutable message can still get a confirm ACK. |
| "A consumer throwing an exception turns the publisher confirm into a NACK." | Publisher confirms do not reflect consumer business processing outcomes. |
| "A consumer ACK means the system-wide DB transaction definitely committed." | ACK confirms delivery per container/app logic; DB boundaries must be managed separately. |
| "Not receiving a confirm before timeout proves the message wasn't published." | The outcome may be unknown due to a connection failure. |
| "Quorum queues eliminate duplicates because the broker confirmed durable storage." | Redeliveries/retries can still produce duplicates; idempotency is required. |
| "One publish to 3 queues produces 3 publisher confirms." | Confirm is tied to the publish; each consumer/queue has its own delivery lifecycle. |
| "A DLQ ensures the producer knows the consumer failed." | DLQ serves broker/consumer error handling; if the producer needs to know, add a business status channel. |

## 16. Self-Check Questions

**1. A publisher sends a message to a valid exchange, but the routing key matches no bindings. Can it receive a confirm ACK?**

Yes. If `mandatory=true` under appropriate conditions, it can also receive a **basic.return** indicating it was unroutable.

**2. A producer receives a confirm ACK, then the consumer throws an exception. Does the broker revoke the confirm ACK?**

No. The two mechanisms are independent; the consumer side handles the error via ack/nack, retry, or dead-lettering per configuration.

**3. A consumer wrote to the DB but lost connection before ACKing. What can happen?**

The broker may redeliver the message; protect side effects with idempotency and appropriate DB transactions.

**4. Why might a publisher not see a confirm even though the broker received the message?**

The connection/channel dropped or the result arrived late before the client observed it; this is an **unknown** state, not a confirmed failure.

**5. If an event must be processed by three services, can you wait for a single publisher confirm to mark the workflow complete?**

No. Track business outcomes across the three services via a workflow, outcome events, or an appropriate status store.

**6. Why do you need to configure both `publisher-returns` and `mandatory`?**

Returns are only useful for detecting unroutables when the broker is instructed to return them and the client registers to receive them; enabling only one flag may not produce the full expected behavior.

## 17. Conclusion and Key Takeaways

This can be summarized in one formula:

```text
RabbitTemplate.convertAndSend(...)
    ≠ Broker publisher confirm ACK
    ≠ Message routed to a queue
    ≠ Consumer delivery/ACK
    ≠ End-to-end business completion

Publisher confirm → how did the broker handle the publish?
Publisher return  → was a mandatory message unroutable?
Consumer ACK      → did the consumer acknowledge the delivery?
Business result   → how far did the actual business work complete?
```

In Spring AMQP, use `RabbitTemplate` with `CorrelationData`, correlated publisher confirms, and returns to observe the **producer–broker boundary**. Use `@RabbitListener` with acknowledge/retry/DLQ to manage the **broker–consumer boundary**. Use transactions/outbox, idempotency, and outcome events or DB status to protect the **business boundary**.

Refusing to **conflate these three boundaries** is the foundation for building reliable asynchronous systems with RabbitMQ.

### Official Documentation

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Receiving Messages / Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring Boot — RabbitMQ Auto-configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
