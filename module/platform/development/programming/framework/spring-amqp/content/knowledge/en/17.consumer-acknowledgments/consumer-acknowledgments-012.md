# Choosing an ACK Strategy Based on Business Completion Boundaries

## 1. The problem: when is a message truly considered processed?

In a **Spring AMQP** system, `Order Service` sends an event via `RabbitTemplate` to exchange `orders.events`; a binding routes the message into queue `billing.orders`; and `Billing Service`'s `@RabbitListener` method receives it and updates the database. If the RabbitMQ connection drops during processing, the broker must decide whether to redeliver the message.

The crucial question is not merely "where do I call `basicAck`?", but rather:

> **At the moment the broker receives ACK, which business side effects have already completed and been durably persisted?**

If ACK happens **too early**, the message vanishes from the queue while the database never committed. If ACK happens **too late**, a successfully processed message can still be redelivered when the connection drops before the ACK reaches the broker. Therefore, the practical strategy is typically:

- **Never acknowledge a delivery before required work is durably completed.**
- **Accept the possibility of redelivery** after a successful commit when the ACK hasn't reached the broker yet.
- **Design for idempotency** so redeliveries do not duplicate side effects.
- **Classify errors**: transient errors need bounded retries; permanent data errors need reject/quarantine/dead-lettering instead of endless requeuing.

This lesson belongs to the **Consumer Acknowledgments** chapter in the **SPRING_AMQP** module: learning to integrate RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, and operating reliable asynchronous systems. The content links consumer acknowledgements with publisher confirms, retries, DLX, database transactions, and observability.

After this lesson, you will be able to:

1. Accurately distinguish Spring's `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE`.
2. Choose ACK timing aligned with **database commits**, **external calls**, and **payload validation** boundaries.
3. Call `basicAck`, `basicNack`, and `basicReject` on the right channel and delivery tag.
4. Avoid "ACK before commit" bugs and explain why "commit before ACK" can still see duplicates.
5. Design listeners with inbox/idempotency keys, transactions, and retry/DLQs.
6. Test the gaps between receiving a delivery, committing business state, and sending ACK.
7. Read `messages_ready`, `messages_unacknowledged`, and redeliveries to diagnose consumers.

## 2. Delivery model: publish, deliver, process, and ACK are four distinct hops

```mermaid
sequenceDiagram
    participant P as Order Service
    participant X as RabbitMQ Exchange
    participant Q as billing.orders
    participant L as @RabbitListener
    participant DB as Billing Database
    P->>X: RabbitTemplate.convertAndSend(...)
    X->>Q: Route via binding
    X-->>P: Publisher confirm ACK (if enabled)
    Q->>L: basic.deliver + delivery tag
    L->>DB: BEGIN, write business state & idempotency
    DB-->>L: COMMIT succeeded
    L-->>Q: basic.ack (consumer acknowledgement)
    Note over P,DB: Publisher confirm does not replace consumer ACK
```

**Publisher confirm ACK** indicates the broker handled the publish per confirm semantics; it does not mean the consumer updated its database. **Consumer ACK** indicates the consumer confirmed the delivery to the broker; it is not an automatic response to the original HTTP request or business workflow.

When no matching queue exists, publisher returns or alternate exchanges belong to the **routing stage**, whereas consumer ACK/NACK matters only once a message **has been delivered** to a consumer.

### 2.1. Ready, unacknowledged, and delivery tag

| Concept | Meaning | What to remember |
| --- | --- | --- |
| `messages_ready` | Messages sitting in the queue awaiting delivery | Can rise when consumers are offline/slow |
| `messages_unacknowledged` | Messages delivered to consumers for which the broker hasn't received final ACK/NACK | Can rise with slow processing or high prefetch |
| Delivery tag | Delivery identifier on **one AMQP channel** | Must ACK/NACK using **the exact channel that received the delivery** |
| `redelivered` flag | Broker flag indicating the delivery may have been sent earlier | Not a complete deduplication key |
| Message ID / event ID | Application-defined event identity | Use as a stable idempotency key |
| Consumer prefetch | Cap on unacked deliveries the broker pushes to a consumer | Tunes in-flight count; does not replace business timeouts |

For example, `messages_ready=300` and `messages_unacknowledged=40` means 300 messages are waiting and 40 deliveries sit on the consumer side awaiting settlement. That 40 does not mean 40 uncommitted transactions: some deliveries may have already committed yet haven't been ACKed, while others are mid-flight.

### 2.2. ACK is a command to the broker, not a cross-system transaction

RabbitMQ has no visibility into whether a SQL `COMMIT` or payment API call succeeded. Spring can coordinate ACK based on listener callback outcomes, yet **never creates a distributed ACID transaction across the broker and database**.

When an ACK is sent yet the connection drops, the application cannot even be sure whether the broker received the ACK. Thus, "ACK exactly once" and "business side effect exactly once" are two separate concepts.

## 3. Three acknowledgement modes in Spring AMQP

Spring AMQP provides `AcknowledgeMode` on the listener container. Distinguish it from RabbitMQ Java client parameter names.

| Mode | Broker delivery `autoAck` | Who sends ACK/NACK | When appropriate | Primary risk |
| --- | --- | --- | --- | --- |
| **`AUTO`** | `false` | **Spring listener container** per listener outcome and error policy | Ordinary synchronous handlers, DB transactions called at proper boundary | Method returning before side effects finish, or swallowed exceptions |
| **`MANUAL`** | `false` | **Application code** via `Channel.basicAck/basicNack/basicReject` | Need exact control over ACK timing or custom workflows | Forgetting ACK, wrong channel/tag ACK, double ACK, requeue loops |
| **`NONE`** | `true` | Broker treats message as received under automatic acknowledgement; waits for no consumer ACK | Droppable tasks needing no replay; very few critical business contracts fit | Consumer crash after delivery can lose messages |

**Spring's `AUTO` name is misleading:** it does **not** equal `autoAck=true` in the RabbitMQ Java client. In Spring `AUTO`, deliveries still use **manual acknowledgement at the protocol level**, while the container sends ACK for you when the listener completes successfully.

### 3.1. When to pick each mode?

- **Default for synchronous DB-transactional handlers:** start with `AUTO` and put the business transaction inside a synchronously invoked Spring service. The container ACKs after the method returns normally.
- **When you must control ACK/NACK at a custom boundary:** consider `MANUAL`, provided you own **every error path** and channel lifecycle.
- **When losing messages post-delivery is acceptable:** `NONE` trims acknowledgement overhead, yet is unsuitable for payments, orders, inventory updates, or retryable jobs.
- **When handlers use async:** never assume Spring `AUTO` waits for a task fired-and-forgotten into a thread pool. Check your Spring AMQP version's support for asynchronous return types/ack modes and configure accordingly.

In high-reliability systems, well-structured `AUTO` is usually **simpler and less error-prone** than `MANUAL`. Choosing `MANUAL` does not magically make messaging more reliable.

## 4. Rules for choosing ACK by business boundary

A pragmatic approach is listing everything that **must finish** before a message is removed from the queue.

### 4.1. Decision table

| What the listener does | Reliable completion boundary | Suggested strategy |
| --- | --- | --- |
| Reads and logs a droppable telemetry item | Log/buffer received or business tolerates loss | Consider `AUTO`; `NONE` only if loss is genuinely acceptable |
| Writes to one database | **DB transaction COMMIT** | `AUTO` + synchronous `@Transactional` service call |
| Writes two tables in the same database | Both tables commit **in the same DB transaction** | `AUTO` + transactional service; unique inbox key |
| Calls partner HTTP API | Needs durable result, idempotency key, or reconciliation | Never ACK just because you "started the call"; consider persisting job/outbox and ACKing after job commit |
| Sends email or notification | Job durably recorded in outbox/next queue; or retries tolerated with dedup | `AUTO` or `MANUAL` aligned with agreed boundary |
| Decodes invalid payload | Unrecoverable self-contained error | Reject without requeue/DLQ; never retry infinitely |
| Database temporarily unreachable | Business work incomplete | Bounded retry/backoff, then handle failure per policy |
| Receives duplicate of an already-committed event ID | Confirmed processed state in DB | Return normally so container ACKs duplicate |
| Very long-running work | Persist work durably then process in another worker | ACK after durable persistence, not after spawning an in-memory thread |

### 4.2. Three ACK timing choices and their trade-offs

```mermaid
flowchart TD
    D["Broker delivers message"] --> A{"Where is ACK?"}
    A -->|"Before writing business state"| EARLY["Early ACK"]
    EARLY --> LOSS["Crash before DB commit:<br/>risk of losing work"]
    A -->|"After DB commit"| SAFE["Commit first, ACK second"]
    SAFE --> DUP["Crash between commit and ACK:<br/>may redeliver, needs idempotency"]
    A -->|"After non-idempotent external call"| EXT["No broker–API atomicity"]
    EXT --> RECON["Needs idempotency key and reconciliation"]
```

**No single ACK moment eliminates both work loss and duplicate processing** when the broker and database are independent systems. The standard model is **at-least-once delivery + idempotent business processing**.

## 5. Spring Boot configuration and test topology

### 5.1. Dependencies and listener properties

Maven example with Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
```

Here, `acknowledge-mode: auto` is **Spring AUTO**. `default-requeue-rejected: false` causes exceptions reaching final rejection to typically be handled **without requeue**; if the queue has a dead-letter exchange, they can route to the DLQ. This setting **does not automatically create a bounded retry cycle** for transient errors. To retry before rejecting, configure retry advice or retry topology and test thoroughly.

This YAML illustrates **simple listener container** settings. For Direct containers, see `spring.rabbitmq.listener.direct.*`. Default `guest` credentials fit local RabbitMQ only; production uses dedicated credentials and isolated permissions.

### 5.2. Declaring exchange, queue, binding, and DLQ

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "billing.orders";

    public static final String DLX = "orders.dead";
    public static final String DLQ = "billing.orders.dlq";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    Declarables billingResources() {
        DirectExchange primary =
                new DirectExchange(EXCHANGE, true, false);
        DirectExchange deadExchange =
                new DirectExchange(DLX, true, false);

        Queue workQueue = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue deadQueue = QueueBuilder.durable(DLQ).build();

        Binding workBinding = BindingBuilder.bind(workQueue)
                .to(primary)
                .with(ROUTING_KEY);
        Binding deadBinding = BindingBuilder.bind(deadQueue)
                .to(deadExchange)
                .with(DEAD_KEY);

        return new Declarables(
                primary, deadExchange,
                workQueue, deadQueue,
                workBinding, deadBinding);
    }
}
```

When `RabbitAdmin` is properly configured and broker permissions allow, Spring declares these resources. If a queue with the same name already exists with different arguments, the broker returns `PRECONDITION_FAILED`; never delete a production queue just to resolve that error.

A DLX **does not perform retries by itself**; it provides a route for dead-lettered messages. Every DLQ needs monitoring policies, retention limits, root-cause analysis, and safe redrive procedures.

### 5.3. Illustrative publisher

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;

    public OrdersPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishCreated(String eventId, String orderId) {
        template.convertAndSend(
                BillingTopology.EXCHANGE,
                BillingTopology.ROUTING_KEY,
                orderId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setType("orders.created");
                    return message;
                });
    }
}
```

`eventId` is created **once when the event originates**, not regenerated on every publish retry. If the producer misses a confirm, it can resend the same event ID; the consumer must deduplicate. Broker publish confirmation **is unrelated to consumer ACK timing**.

## 6. AUTO strategy: ACK after successful database commit

A clean solution for a consumer performing synchronous database work is:

1. The listener receives the message and extracts `eventId`.
2. The listener calls a **separate Spring service bean** annotated with `@Transactional`.
3. The service checks the event ID via a unique constraint and applies business changes **within the same transaction**.
4. The service method returns only after the transaction interceptor commits successfully.
5. The listener returns normally; the Spring container sends **ACK**.
6. If processing fails, the service throws/rolls back; the container handles the exception per retry/requeue policy.

### 6.1. Deduplication inbox and business table

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_requests (
    event_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL,
    status VARCHAR(40) NOT NULL
);
```

Avoid a two-step "`SELECT exists` then process" check because two concurrent consumers can both see it absent. A database `PRIMARY KEY` or unique constraint is the reliable concurrency arbiter.

### 6.2. Transactional service commits before the listener returns

```java
package example.billing;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingProcessor {

    private final JdbcTemplate jdbc;

    public BillingProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
                "INSERT INTO processed_events(consumer_name, event_id) "
                + "VALUES (?, ?) ON CONFLICT DO NOTHING",
                "billing-orders-created", eventId);

        if (inserted == 0) {
            // Event already committed earlier. Skip repeating side effects.
            return;
        }

        jdbc.update(
                "INSERT INTO billing_requests(event_id, order_id, status) "
                + "VALUES (?, ?, ?)",
                eventId, orderId, "PENDING");
    }
}
```

In this example, both the inbox record and billing request live inside **the exact same DB transaction**. If inserting the billing request fails, the transaction rolls back the inbox row too so the next delivery can retry. Once committed, duplicate deliveries hit the conflict and return.

`@Transactional` requires a matching transaction manager/database. Calling from the listener into the `BillingProcessor` bean passes through the Spring proxy; internal **self-invocation** does not trigger `@Transactional` interceptors by default.

### 6.3. Listener in AUTO mode

```java
package example.billing;

import java.nio.charset.StandardCharsets;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingAutoListener {
    private final BillingProcessor processor;

    public BillingAutoListener(BillingProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
            id = "billing-auto-listener",
            queues = "billing.orders")
    public void onOrderCreated(Message message) {
        String eventId =
                message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Payload missing stable identity: do not requeue infinitely.
            throw new AmqpRejectAndDontRequeueException(
                    "Missing eventId/messageId");
        }

        String orderId =
                new String(message.getBody(), StandardCharsets.UTF_8);

        if (orderId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid orderId");
        }

        processor.processOnce(eventId, orderId);
        // Normal return after DB commit: AUTO container will ACK.
    }
}
```

This covers the **success path and permanent data errors**; the example doesn't yet attach a retry interceptor for transient DB errors. With `default-requeue-rejected: false`, a DB exception reaching the container causes immediate reject without requeue / DLQ routing. To retry 3 times before DLQ, configure bounded retries or a retry topology and test failure paths. Never enable infinite requeuing hoping the database eventually recovers.

### 6.4. Why is the service method return a critical boundary?

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant L as BillingAutoListener
    participant S as BillingProcessor @Transactional
    participant DB as Billing DB
    Q->>L: Delivery eventId=evt-101
    L->>S: processOnce(evt-101,...)
    S->>DB: BEGIN + insert inbox/billing
    DB-->>S: COMMIT
    S-->>L: Return
    L-->>Q: Spring container basic.ack
```

If `BillingProcessor.processOnce` throws during SQL or commit, the call never returns normally; the listener skips the success path. The container catches the error to apply configured retry/reject logic.

**Warning:** if the listener catches the error only to log and return normally, `AUTO` may still ACK even though business work failed:

```java
// WRONG if this error means business work did NOT complete:
@RabbitListener(queues = "billing.orders")
public void unsafe(String orderId) {
    try {
        billingApi.call(orderId);
    } catch (Exception ex) {
        logError(ex);      // Only logs and swallows the exception.
    }
    // Spring considers callback successful and may ACK.
}
```

To handle errors without silently losing messages, either **rethrow the exception** or return normally **only after persisting follow-up responsibility durably**, such as an outbox/inbox job.

## 7. The gap between commit and ACK: why is idempotency still required?

A critical scenario:

1. RabbitMQ delivers `evt-101`.
2. Billing transaction writes inbox and billing request, then COMMITS.
3. Container prepares to send `basicAck`.
4. Connection drops before the broker records the ACK.
5. Broker redelivers the message upon detecting closed channel/connection.
6. Billing receives `evt-101` again, hits the inbox conflict, skips side effects, and returns normally.
7. Container ACKs the new delivery.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant L as Billing Listener
    participant DB as Billing DB
    Q->>L: Delivery evt-101 (tag 21)
    L->>DB: BEGIN, insert inbox, update business
    DB-->>L: COMMIT
    L--xQ: basic.ack(tag 21) lost on disconnect
    Q->>L: Redelivery evt-101 (new tag, valid channel)
    L->>DB: INSERT inbox(evt-101)
    DB-->>L: Already exists, do not repeat
    L-->>Q: ACK new delivery
```

**Conclusion:** committing before ACK prevents losing uncommitted work, yet does not eliminate duplicates. Deduplication is the **application's** responsibility via stable event IDs, constraints/transactions, and side-effect guards.

### 7.1. The `redelivered` flag cannot replace an inbox

The broker marks a delivery `redelivered=true` on redelivery. Yet if the **publisher resends the same event** after a timeout, two independent messages can both arrive with `redelivered=false`.

Never write logic like:

```java
// WRONG: cannot infer non-duplicate from the redelivered flag alone.
if (!message.getMessageProperties().isRedelivered()) {
    performPayment();
}
```

Deduplication keys must follow the **logical event/operation ID**, never the broker's delivery flag. The `redelivered` flag helps diagnostics, not complete deduplication.

## 8. MANUAL: deciding ACK, NACK, and reject yourself

`MANUAL` helps when explicit control over settlement timing is needed—such as ACKing only after a specialized workflow completes or handing off to another durable store. In exchange, the application must handle every delivery path completely.

### 8.1. Configuring MANUAL for a dedicated listener

To demonstrate alongside the AUTO listener, use **a different queue** (e.g., `billing.manual.orders`) rather than attaching two competing consumers to `billing.orders` and confusing ack-mode differences.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

This is an **alternative** to section 5's `acknowledge-mode: auto` when all simple listeners share this factory. When only one listener needs MANUAL, supporting Spring AMQP versions allow `@RabbitListener(ackMode = "MANUAL")` or a dedicated listener container factory; check your actual version.

### 8.2. Example ACK/NACK based on processing outcome

```java
package example.billing;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

import com.rabbitmq.client.Channel;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingManualListener {
    private final BillingProcessor processor;

    public BillingManualListener(BillingProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
            id = "billing-manual-listener",
            queues = "billing.manual.orders",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Permanent data error: reject without requeue.
            channel.basicReject(tag, false);
            return;
        }

        String orderId =
                new String(message.getBody(), StandardCharsets.UTF_8);
        if (orderId.isBlank()) {
            channel.basicReject(tag, false);
            return;
        }

        try {
            // processOnce finishes DB COMMIT before returning.
            processor.processOnce(eventId, orderId);
            channel.basicAck(tag, false);
        } catch (RuntimeException ex) {
            // Illustrates transient error branch; not yet a complete retry policy.
            channel.basicNack(tag, false, true);
            // Already NACKed: log/record metrics appropriately; do not ACK this tag.
        }
    }
}
```

Here, `basicNack(tag, false, true)` requests **immediate requeue** on runtime error; if the error persists, the message loops forever. **Never use this verbatim in production** without bounded retries, delayed retries, or DLQ/quarantine. Real implementations classify transient DB errors, permanent formatting errors, and authorization errors, recording metrics/logs for each decision.

Additional note: if `basicAck` or `basicNack` itself throws `IOException` due to connection/channel loss, the application cannot know whether the broker received the command. That is a protocol failure path; never try ACKing on a new channel with the old delivery tag.

### 8.3. Meanings of RabbitMQ Java client parameters

| Method | Meaning | Caveat |
| --- | --- | --- |
| `channel.basicAck(tag, false)` | ACKs strictly the delivery with that tag | Generally safest when processing per message |
| `channel.basicAck(tag, true)` | ACKs multiple unacked deliveries with tags **up to and including** this tag on the same channel | Easy to ACK other messages prematurely under parallel processing |
| `channel.basicNack(tag, false, true)` | NACKs one delivery and requests requeue | Can create a tight hot loop if unbounded |
| `channel.basicNack(tag, false, false)` | NACKs one delivery without requeue | Can dead-letter if valid DLX exists; otherwise discarded |
| `channel.basicReject(tag, true)` | Rejects one delivery and requeues | No `multiple` parameter |
| `channel.basicReject(tag, false)` | Rejects one delivery without requeue | Can route to DLX |
| `channel.basicRecover(true)` | Asks broker to redeliver unacked deliveries on the channel | Never use as a substitute for business retry policies |

**Delivery tags belong to the channel that delivered the message.** Never call `RabbitTemplate.execute(channel -> channel.basicAck(tag,...))` to ACK a message received by another `@RabbitListener` if it isn't that consumer's channel. Wrong tag/channel or double ACK can raise `PRECONDITION_FAILED - unknown delivery tag` and close the channel.

### 8.4. Why does `multiple=true` demand extreme care?

Suppose a channel delivered tags `11`, `12`, and `13` and the app runs them in parallel:

- Tag `13` finishes first.
- Tags `11` and `12` are still running.
- Calling `basicAck(13, true)` tells the broker all unacked deliveries **up to tag 13** are settled, including `11` and `12`.

If the process crashes while `11`/`12` are still incomplete, those messages were prematurely ACKed. When individual messages can complete out of order, prefer `multiple=false` and never share a raw `Channel` across threads.

### 8.5. Never forget to ACK in MANUAL mode

A MANUAL method returning normally **without ACKing/NACKing** leaves the delivery unacknowledged as long as the channel stays open. Once prefetch is exhausted, the broker stops sending more deliveries to that consumer—an issue easily mistaken for "RabbitMQ stopped sending messages."

Account exhaustively for every branch: valid data, permanent errors, transient errors, duplicates, exceptions from ACK/NACK calls, shutdowns, timeouts, and async branches if present.

## 9. NONE: auto-acknowledging at delivery and message-loss risk

`AcknowledgeMode.NONE` is Spring's mode matching **RabbitMQ automatic acknowledgement** (`autoAck=true`): the broker never waits for the application to send an ACK.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: none
```

Example:

1. Broker sends delivery over consumer's connection.
2. Delivery counts as acknowledged under auto-ack.
3. Consumer starts updating the database.
4. Application crashes before commit.

The queue no longer holds responsibility to redeliver that message. This is the risk of **losing work** when a consumer dies after delivery.

`NONE` can fit telemetry or events needing no replay guarantee, where losing occasional messages is acceptable to the business. Even then, assess bursts, flow control, memory pressure, and producer/consumer balance. For payments or order updates, **never choose NONE merely for higher throughput** without evaluating loss risk.

## 10. Business errors: retry, requeue, and dead-lettering

### 10.1. Do not treat every exception identically

Choose actions based on recoverability:

| Error type | Example | Suggested strategy |
| --- | --- | --- |
| Transient error | Database down, network timeout, API 503 | Retry with backoff and attempt cap; then route to error handling |
| Permanent payload error | Missing eventId, unsupported schema, wrong field type | Reject without requeue; store in quarantine/DLQ for investigation |
| Already-committed duplicate event | Inbox primary key already exists | Return normally and ACK duplicate |
| Unexecutable business error | Invalid order, already canceled state | Business decision: ACK with audit or reject/quarantine; no blind retries |
| Broker/channel loss | ACK/NACK unsent or outcome uncertain | Rely on recovery/redelivery and idempotency; never use old tag on new channel |
| External side effect with uncertain state | Charge API succeeded yet response timed out | Provider idempotency key + reconciliation |

**Requeue is not a backoff retry schedule.** With `basicNack(requeue=true)`, messages redeliver right away, creating hot error loops. A proper retry mechanism requires delays, retry budgets, error classification, and observability.

### 10.2. AUTO and requeue-controlling exceptions

In Spring AMQP, applications can throw purposeful exceptions:

- `AmqpRejectAndDontRequeueException`: rejects delivery without requeue; fits marking unrecoverable errors under matching settings.
- `ImmediateRequeueAmqpException`: in supporting container contexts, forces requeue even if defaults disable requeue; use sparingly with loop protection.
- Other exceptions: handled by listener container / retry interceptor / error handler per configuration, including `defaultRequeueRejected`.

**Never assume every conversion error enters the listener method.** Message converters or argument resolvers can throw before the handler runs. Default Spring AMQP error handlers classify certain errors as fatal; specifics vary by release/config. Test that error path in integration tests, especially with DLX queues.

### 10.3. Bounded retry configuration example

One option is a listener retry interceptor with backoff and an appropriate recoverer. Pseudocode illustrating the mechanics:

```text
on listener exception:
  if transient:
    retry within a bounded budget (e.g., 3 attempts)
    apply backoff as appropriate
    if still failing -> reject without requeue or send to DLQ
  if non-recoverable:
    reject without requeue / quarantine early
  if duplicate already committed:
    return normally -> ACK
```

If using `spring.rabbitmq.listener.simple.retry.*` or an advice chain, verify the exact **retry state and recoverer** for your Spring Boot/Spring AMQP version. An in-memory retry interceptor holds the delivery throughout wait periods; for long delays, a TTL/DLX retry queue or scheduler/outbox often fits better.

### 10.4. Dead-letter exchange does not replace error handling

When the broker receives `basicReject(tag,false)` or `basicNack(tag,false,false)`, the message can dead-letter if the queue has a valid DLX and binding. Without a valid DLX, the message may be dropped.

A DLQ needs:

1. Working target exchange, queue, and binding.
2. Retention/storage policies and queue-depth alerts.
3. Diagnostic metadata (event ID, exception category, `x-death` when present).
4. A **post-fix redrive process** that avoids endless DLX/retry loops.
5. Idempotency, since redriven messages can still duplicate already-completed side effects.

Moving a message to a DLQ does not mean the business issue is resolved; it merely routes the problem to an operational queue.

## 11. Database transactions, AMQP transactions, and ACK boundaries

### 11.1. Spring `@Transactional` does not create a distributed transaction

`BillingProcessor`'s `@Transactional` uses a database transaction manager. The Spring listener container uses an AMQP channel and sends ACKs per the RabbitMQ protocol. These are **two systems with separate commits**.

| Operation | Where is the guarantee? |
| --- | --- |
| DB `COMMIT` | Data committed inside the DB transaction |
| `basicAck` to broker | Broker removes delivery from unacked per protocol |
| `channelTransacted=true` / AMQP transaction | Broker-side channel transaction per AMQP capabilities; not automatically XA with DB |
| Publisher confirms | Broker confirms publish on publish channel |
| Inbox unique key | Prevents reprocessing the same logical event within transaction/business key scope |

Spring AMQP can participate in transaction synchronization in certain setups, yet does not automatically achieve **atomic exactly-once across DB and RabbitMQ**. For consistency between DB updates and event publishing, the transactional outbox pattern is a practical choice.

### 11.2. Why never ACK before DB `COMMIT`?

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant D as Database
    B->>C: Delivery
    C-->>B: ACK immediately upon receipt
    C->>D: BEGIN
    C-xD: Crash/rollback before COMMIT
    Note over B,D: Delivery may already be removed while business work never committed
```

Once the broker receives the ACK, a subsequent connection loss will not redeliver that delivery. ACKing before commit creates risk of **losing work**.

### 11.3. Why does committing before ACK produce at-least-once?

When commit succeeds yet the ACK is lost, the broker can redeliver. Thanks to the inbox transaction/unique key, the consumer recognizes the duplicate and ACKs without repeating side effects. This forms the foundation of **at-least-once + idempotency**.

Do not label this "RabbitMQ exactly-once." The broker may still deliver multiple times, while application code controls business effects to achieve **effectively-once within the designed scope**—such as a single billing row per event ID.

### 11.4. When processing involves two databases or external APIs

Suppose a consumer wants to call a payment gateway after receiving an event:

- If calling the API **before saving DB state**, a crash can charge the card without your system recording it.
- If ACKing before the gateway responds, a consumer crash can skip charging altogether.
- If the API times out, you don't know whether the gateway executed the charge.

Common design pattern:

1. Receive the event, write a **durable command/job** to the database in the same transaction as the inbox.
2. After `COMMIT`, the listener can ACK because responsibility was safely handed off to the job/outbox.
3. A separate worker calls the gateway using a **stable idempotency key** tied to the business operation.
4. Record the outcome, with retry policies and reconciliation for uncertain states.

**ACKing after persisting a durable job** differs from ACKing after the gateway actually succeeded: they are two distinct completion contracts. Define whichever matches your system's SLA and ownership.

## 12. Async handlers: why fire-and-forget triggers premature AUTO ACK

Anti-pattern:

```java
@RabbitListener(queues = "billing.orders")
public void onMessage(String orderId) {
    CompletableFuture.runAsync(() -> chargePayment(orderId));
    // Method returns as soon as the task is scheduled!
}
```

When the listener container runs synchronous callbacks in `AUTO`, returning normally makes the container ACK before `chargePayment` finishes. If the task fails afterward, it cannot "recall" the already-sent ACK.

Safer alternatives:

- Persist a job to a durable store inside a transaction and return; let another worker execute the job.
- Use an **asynchronous listener return type** (`CompletableFuture`, `Mono`, or a type supported by your Spring AMQP version) with appropriate ack behavior/mode, testing release specifics and error flows carefully.
- In specialized MANUAL designs, manage the channel and ACK on the exact channel when the task finishes, never sharing a raw channel carelessly across threads and avoiding callback completions outside clear ownership boundaries.

Several Spring AMQP releases support asynchronous `@RabbitListener` return types with matching acknowledgement settings. **Never treat the fire-and-forget snippet above as enabling async acknowledgement.** When using async, integration-test success, exceptions, shutdown, and connection recovery.

## 13. Prefetch, concurrency, and delivery hold times

### 13.1. Prefetch is not ACK

`prefetch` caps how many **unacknowledged** deliveries the broker grants per consumer/channel scope. Setting prefetch `20` does not mean Spring ACKs every 20 messages or waits for 20 business ops to finish; it is solely an in-flight limit.

Trade-offs:

- High prefetch can raise throughput when messages are tiny and handlers stable, yet widens in-flight loss/redelivery exposure on disconnect.
- High prefetch can let one consumer hoard messages while peers sit idle, especially with slow handlers.
- Low prefetch is easier to reason about for heavy payloads, slow work, or fairness.
- Higher concurrency parallelizes work, yet each consumer needs connection/channel/DB capacity and business logic must be concurrency-safe.

### 13.2. Estimating in-flight deliveries

With `concurrency=4` and `prefetch=20`, roughly **80 unacked deliveries** can be in flight under matching conditions (exact behavior depends on container type and prefetch settings). This is not an exact guarantee at every instant.

When handlers write to a database, holding many unacked deliveries also increases pressure on DB connection pools, memory, and shutdown times.

### 13.3. MANUAL and the "stalled consumer"

A manual consumer that reaches prefetch without ACKing/NACKing stops receiving further deliveries. Symptoms:

- Queue shows ready messages.
- `messages_unacknowledged` climbs and plateaus at a high level.
- Listener CPU stays low despite growing backlog.
- Listener method has a return branch missing ACK, or awaits a task that never completes.

Inspect exception paths and log delivery tags/channels rather than blindly raising prefetch. Raising prefetch only masks the bug briefly while stranding even more unacknowledged messages.

## 14. Shutdown and connection loss while messages are processing

### 14.1. Graceful shutdown is best-effort, not an absolute guarantee

On shutdown, the listener container tries to stop accepting new deliveries and give running tasks a chance to finish per configuration. If the timeout expires or the process is killed, unacked deliveries can redeliver after the channel/connection closes.

Balance:

- Longest processing duration and DB/API timeouts.
- In-flight count from `prefetch × concurrency`.
- Orchestrator termination grace period.
- Spring listener container shutdown timeout.
- Handler transaction boundaries and idempotency.

No shutdown timeout value can eliminate redeliveries completely; power failures, crashes, and network partitions can still happen.

### 14.2. Never ACK old deliveries after reconnect

Delivery tags are valid **on the receiving channel**. When a connection drops and a new channel opens, tags from the old channel **cannot be reused** to ACK on the new channel. Letting the broker redeliver and deduplicating via a stable event ID is far safer than trying to "recover" ACKs with stale tags.

### 14.3. Persist event IDs to handle both retries and redeliveries

At least two sources create duplicates:

1. **Publisher retry:** producer missed a confirm and republished the same event.
2. **Consumer redelivery:** consumer didn't ACK or lost ACK, so broker redelivered the message.

One event can be both published twice by the producer and redelivered multiple times to consumers. An inbox key on `(consumerName,eventId)` blocks duplicate side effects in both cases.

## 15. Observing and diagnosing a misbehaving ACK consumer

| Signal | Meaning and questions to ask |
| --- | --- |
| `messages_ready` | Is undelivered backlog growing? Are producers still publishing while consumers stopped? |
| `messages_unacknowledged` | Are too many deliveries awaiting processing or ACK? |
| Publish vs. deliver vs. ack rate | Does ingress outpace processing? Did ACK rate drop suddenly? |
| Consumer count | Are listeners actually connected? Are other instances competing? |
| `redelivered` | Broker may be redelivering; cross-check event IDs |
| Inbox duplicate count | How many logical events repeated and had side effects suppressed? |
| Listener exceptions | Transient DB errors, conversion errors, or business validation? |
| Requeue/retry counts | Is there a hot loop or retry storm? |
| DLQ depth and dead-letter reason | Poison messages rejected, TTL expired, or queue limits exceeded? |
| DB commit vs. ACK timing | Any crash gap between commit and ACK? |
| Channel shutdown errors | Any `unknown delivery tag` or closed channels from bad ACKs? |

### 15.1. Symptoms to distinguish

**Ready rising, unacked near 0:** consumers may not be started, missing consumers, wrong queue, or low throughput; check listener status, consumer count, and bindings.

**Unacked rising and staying high:** slow handlers, hung DB, high prefetch, or missing MANUAL ACK branch. Check processing durations and thread dumps/metrics.

**DLQ growing fast:** permanent payload errors, exhausted retries, or `default-requeue-rejected=false` routing transient errors straight to DLQ. Classify errors before blindly redriving.

**Duplicate side effects despite `redelivered=false`:** producer likely published multiple copies with the same event ID. Check outbox attempts and inbox constraints.

### 15.2. Log by event ID, never use delivery tag as a business ID

Logs should include `eventId`, queue, listener ID, handler duration, DB transaction outcome, retry category, and ACK/NACK status if recorded. Delivery tags help protocol debugging, yet remain scoped to one channel; logging tags alone cannot link events across retries and reconnects.

Never log passwords, tokens, sensitive financial payloads, or full headers unnecessarily.

## 16. Hands-on labs: picking ACK strategies aligned with business boundaries

Run on local/test RabbitMQ—never deliberately trigger channel errors or shut down production brokers.

### Lab A — AUTO and database commit

1. Create `orders.events`, `billing.orders`, binding `orders.created`, and DLQ as in section 5.
2. Use the Spring `AUTO` listener and transactional `BillingProcessor`.
3. Send event `evt-001` with body `order-001`.
4. Verify both `processed_events` and `billing_requests` rows appear after commit.
5. Verify the listener returns normally and the queue no longer holds `evt-001`.
6. Force SQL failure in a test environment and verify both inbox and billing roll back.
7. Observe configured reject/retry/DLQ behavior without assuming one failure auto-retries infinitely.

### Lab B — Commit succeeds yet ACK doesn't reach broker

1. Send event `evt-002`.
2. Ensure the consumer commits the DB, then in the lab simulate losing the ACK/connection at the target moment.
3. If timing the exact race is hard, resend **the same event ID** to verify inbox behavior.
4. Consumer receives the duplicate; `ON CONFLICT DO NOTHING` skips business side effects.
5. Verify only one billing row exists for `evt-002` despite multiple receipts.

### Lab C — MANUAL ACK/NACK

1. Declare a dedicated `billing.manual.orders` queue with a dedicated test binding.
2. Use the MANUAL listener from section 8.
3. Send a valid message with `messageId` and observe `basicAck(tag,false)` after commit.
4. Send a message missing `messageId` and observe `basicReject(tag,false)` and landing in the DLQ if configured.
5. Have the processor throw a transient error; observe `basicNack(tag,false,true)` requeue and recognize the hot-loop risk.
6. Replace the error path with **bounded retry**, then observe the message reaching the DLQ once retry budget exhausts.
7. Intentionally skip ACK in a test queue and observe `messages_unacknowledged` stalling at prefetch.

### Lab D — ACK before commit anti-pattern

1. In a test environment, run a mock handler that ACKs before updating the DB.
2. Intentionally fail the DB update after ACK.
3. Observe there is no automatic redelivery of **that already-ACKed delivery**.
4. Contrast with AUTO + transactional service, where the exception throws before container ACK.
5. Document conclusions on **work loss** and why post-commit boundaries matter.

### Lab E — Graceful shutdown and redelivery

1. Build a test handler with bounded slow work and publish several stable event IDs.
2. Trigger shutdown while `messages_unacknowledged` remain.
3. Observe completed tasks, received ACKs, and tasks redelivered when the listener restarts.
4. Verify the inbox prevents duplicate side effects.
5. Adjust prefetch/concurrency sensibly and record in-flight delivery counts.

### Expected outcomes summary table

| Scenario | When is ACK sent? | On crash? | Required protection |
| --- | --- | --- | --- |
| AUTO + DB transaction | After listener/service returns normally post-commit | May redeliver if ACK hadn't arrived | Inbox unique key, idempotency |
| MANUAL + `basicAck` post-commit | Sent by app code post-commit | May redeliver if ACK lost | ACK right channel/tag, idempotency |
| NONE | Does not wait for ACK post-processing | Can lose message after delivery | Use only when loss is acceptable |
| ACK before commit | Before durable business state | Can lose work | **Avoid this design** |
| Permanent payload error | Never ACK success; reject without requeue per policy | DLQ/quarantine if validly configured | Validation, DLX, redrive |
| Transient DB error | Not ACKed as success | Retry/redelivery per policy | Backoff, retry budget, alerts |
| External API timeout after side effect | Business outcome uncertain | Retry can duplicate side effect | Provider idempotency key, reconciliation |

## 17. Pre-production checklist

- [ ] Defined the **business completion boundary** for every event type before choosing an ACK mode.
- [ ] For synchronous DB-writing handlers, prefer `AUTO` + Spring-proxied transactional service where appropriate.
- [ ] Never ACK before required side effects commit or are durably handed off.
- [ ] Consumer uses stable idempotency keys and unique constraints strong enough to block concurrent-delivery races.
- [ ] System tolerates redelivery after DB commit if an ACK is lost.
- [ ] If using MANUAL, verified **every branch** settles via ACK/NACK/reject exactly once on the right channel/tag.
- [ ] Avoided `basicAck(multiple=true)` whenever deliveries can complete out of order.
- [ ] Avoided `NONE` for tasks requiring recovery after consumer crash.
- [ ] Avoided infinite `requeue=true` on payload errors or prolonged dependency outages.
- [ ] Configured bounded retry/backoff and DLX/DLQ/quarantine for matching error classes.
- [ ] Configured policy for conversion errors occurring before the listener method runs.
- [ ] For external non-DB API side effects, added idempotency keys/reconciliation or durable job boundaries.
- [ ] Async handlers never ACK merely for scheduling an in-memory task.
- [ ] Prefetch/concurrency sized for DB capacity, processing time, and shutdown budgets.
- [ ] Metrics cover ready/unacked, ack/requeue rates, inbox duplicates, DLQ, and transaction failures.
- [ ] Tested happy path, DB rollback, publisher retries, consumer redelivery, shutdown, and broker disconnects.

## 18. Self-check questions

1. Why is Spring's `AcknowledgeMode.AUTO` not synonymous with broker `autoAck=true`?
2. If a listener calls a `@Transactional` service and returns normally, when does Spring typically send ACK?
3. Why can ACKing before a database commit lose work on a process crash?
4. When the DB commits yet the broker hasn't received ACK, why can the message be redelivered?
5. Why is checking the `redelivered` flag insufficient to stop duplicates from publisher retries?
6. Which delivery tag and channel must MANUAL mode use when calling `basicAck`?
7. What bug can `basicAck(tag,true)` cause when a channel processes multiple deliveries in parallel?
8. What is the difference between `basicNack(tag,false,true)` and `basicNack(tag,false,false)`?
9. Why doesn't `basicReject(requeue=false)` guarantee a message reaches a DLQ if DLX/binding is missing?
10. Does `default-requeue-rejected=false` automatically retry three times during a database outage? What else is needed?
11. If a listener catches an exception, logs it, and returns normally, what may Spring AUTO do?
12. A listener calls `CompletableFuture.runAsync(...)` and returns: why is there a risk of premature ACK?
13. What possibilities does `messages_unacknowledged` climbing to prefetch and stalling indicate?
14. When calling a payment gateway, why is a single DB transaction insufficient to prevent double charging?
15. When three pods consume the same queue, is per-pod in-memory idempotency enough?
16. How would you write an integration test verifying **DB commit before consumer ACK** and proving duplicates cause no extra side effects?

**Key takeaway:** **Your ACK strategy must follow business completion boundaries, not merely whether a method finished running.** For database transactions, commit before ACKing and use an inbox/idempotency store to survive redeliveries. Spring `AUTO` fits well-structured synchronous processing; `MANUAL` serves per-delivery control provided you cover every error branch; `NONE` fits only when the business tolerates message loss. Combine publisher confirms, bounded retry/backoff, dead-lettering, transactions, and consumer observability to build reliable asynchronous processing with Spring AMQP.
