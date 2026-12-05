# Rollback, Acknowledgement, and Message Requeuing

> **Chapter:** Transactions  
> **Technology:** Spring AMQP, RabbitMQ  
> **Focus:** When a listener fails, how is the AMQP transaction rolled back, who decides `ack`/`reject`, and **where** is the message requeued?

## 1. The Problem: After Rollback, Where Does the Message Go?

An order processing service receives events from RabbitMQ. For each event, the listener writes the order status to a database, may send a follow-up message with `RabbitTemplate`, and then acknowledges processing. An update can fail midway. The system must avoid premature acknowledgement, never drop incomplete requests, and know when to move a failing request to a dead-letter queue (DLQ).

In **Spring AMQP**, `@RabbitListener` can run on a channel supporting AMQP transactions. If processing succeeds, the container acknowledges the delivery and commits the transaction. If processing fails, the container can roll back and then **reject/requeue** or **reject without requeue** according to configuration. However, the two decisions *"roll back"* and *"put back into the queue"* **are not a single action**.

This is also why you must understand the differences between **acknowledgement**, **transaction commit/rollback**, **requeue**, and **redelivery**. They sit at different layers of asynchronous delivery.

After this lesson, you will be able to:

- Explain `channelTransacted`, `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE` in Spring AMQP.
- Trace `ack`, `rollback`, `reject`, `requeue`, and `dead-letter` behavior when a listener succeeds or throws an exception.
- Build an example with exchange, queue, binding, `RabbitTemplate`, `@RabbitListener`, and DLX to observe a message being redelivered.
- Understand why requeuing **does not guarantee strict FIFO order** when there are multiple consumers, prefetch, priorities, or in-flight messages.
- Recognize the limits of AMQP transactions when coordinated with database transactions and design safe retries/idempotency.

## 2. Terms to Distinguish

| Term | Explanation | Who Performs / Decides? |
| --- | --- | --- |
| **Delivery** | An instance of the broker sending a message from a queue to a consumer; carries a channel-scoped `deliveryTag`. | Sent by RabbitMQ, received by consumer. |
| **`basicAck`** | Signals the delivery was processed; the broker can remove the message from the unacknowledged state. | Consumer or Spring listener container. |
| **`basicReject` / `basicNack`** | Signals the delivery was not processed successfully; the `requeue` flag decides whether to return it to the queue. | Consumer or container. |
| **`tx.commit`** | Completes AMQP operations in the channel transaction, including publishes and acks within the transaction. | Client / Spring AMQP sends to RabbitMQ. |
| **`tx.rollback`** | Discards uncommitted AMQP operations on the channel; determining the delivery's fate also involves Spring's reject flow. | Client / Spring AMQP. |
| **Requeue** | Returns an unprocessed message to the queue so it can be delivered again. | Broker, upon nack/reject request or when a consumer disconnects before acking. |
| **Redelivery** | The broker re-sends a message that was previously delivered. The `redelivered=true` flag is a useful signal, not a retry counter. | RabbitMQ. |
| **Dead-letter** | Routes a message rejected with `requeue=false`, expired by TTL, or hitting another dead-letter condition through a DLX (if configured). | RabbitMQ. |

For example, a listener received `order-42` and began writing to the database. If the application crashes before the broker accepts the ack, the message may be redelivered when the channel/connection closes. Conversely, if it acked successfully before the database write finished, the broker may consider the message processed even though the business change failed.

### 2.1. `AUTO` in Spring Is Not RabbitMQ's `autoAck`

`AcknowledgeMode.AUTO` is the common default for Spring listener containers: **the container sends an acknowledgement after the listener finishes processing successfully**. It differs from `AcknowledgeMode.NONE`, which corresponds to the broker treating a delivery as acknowledged immediately upon sending (*RabbitMQ automatic acknowledgement*).

| Spring AMQP mode | Behavior with delivery | Combined with `channelTransacted=true` |
| --- | --- | --- |
| `AUTO` | Container acks when the listener succeeds; if the listener fails, container handles reject/requeue per policy. | **Compatible**: ack commits with the AMQP transaction. |
| `MANUAL` | Listener code must call `Channel.basicAck` / `basicNack` with the right `deliveryTag` on the right channel. | Usable, but the application owns acks and must handle commit/rollback too. |
| `NONE` | Broker treats the delivery as acked immediately when sent; listener does not send acks. | **Incompatible** with `channelTransacted=true`. |

Do not use `NONE` in flows requiring recovery after processing errors, because when the listener fails the broker has already considered the message delivered.

## 3. What Does `channelTransacted` Change?

In AMQP 0-9-1, a transactional channel uses `tx.select`, `tx.commit`, and `tx.rollback`. Setting `channelTransacted=true` instructs Spring AMQP to use a transactional channel for send/receive operations on that channel. Whether commit or rollback occurs depends on the call outcome or the active transaction context.

```mermaid
flowchart TD
    Q[("work.queue")] --> D["Broker sends a delivery"]
    D --> L["@RabbitListener processes"]
    L --> E{"Listener succeeds?"}
    E -->|"Yes"| A["Spring handles acknowledgement"]
    A --> C["Commit AMQP transaction"]
    E -->|"No"| R["Rollback AMQP transaction"]
    R --> P{"Requeue?"}
    P -->|"Yes"| B["Return to queue, await redelivery"]
    P -->|"No"| X["Dead-letter via DLX or discard"]
```

The diagram describes the **logical outcome**. At execution level, Spring must pair rollback with rejecting the delivery, especially when synchronizing with a Spring transaction. **AMQP rollback must not be mistaken for a promise that RabbitMQ will automatically restore the message to its exact original slot.**

When `channelTransacted=false` (default), the container can still `ack` or `reject` according to the acknowledgement mode, but **there is no AMQP transaction** to roll back publish/ack operations. When configuring an external `PlatformTransactionManager` (e.g., JDBC) without enabling `channelTransacted`, the database transaction can still roll back while AMQP operations have already been confirmed independently.

### 3.1. Transactions on `RabbitTemplate`

```java
RabbitTemplate template = new RabbitTemplate(connectionFactory);
template.setChannelTransacted(true);
template.convertAndSend("demo.tx.exchange", "task", "order-42");
```

If no external Spring transaction is active, `RabbitTemplate` typically completes a local AMQP transaction for this send call. When the send method runs inside a synchronized Spring transaction and `channelTransacted=true`, Spring AMQP can defer committing/rolling back the AMQP channel until the outer transaction completes.

**Do not confuse transactions with publisher confirms:** An AMQP channel in transaction mode **cannot simultaneously be in confirm mode**. Transactions and publisher confirms are distinct delivery-assurance mechanisms; `tx.select` and `confirm.select` cannot both be enabled on the same channel.

## 4. Failing Listener: Rollback, Reject, and Requeue Are Three Separate Concerns

Suppose message `A` is delivered to a listener with `channelTransacted=true` and `AcknowledgeMode.AUTO`.

**Success case:** The listener returns normally. The container completes the acknowledgement along with the AMQP transaction; the broker marks the message processed and removes it from unacknowledged deliveries.

**Failure case:** The listener throws an exception and the AMQP transaction rolls back. To settle the received delivery, Spring must also execute the appropriate reject action. By default `defaultRequeueRejected=true`, so ordinary business exceptions can cause the message to be requeued and redelivered. If you do not want requeuing, configure `defaultRequeueRejected=false` or throw `AmqpRejectAndDontRequeueException`.

| Scenario | Transaction / Ack Logic | Message Outcome |
| --- | --- | --- |
| Listener succeeds | Ack and commit. | Considered processed. |
| Listener throws normal exception, `defaultRequeueRejected=true` | Rollback, reject with requeue. | May redeliver continuously if the error persists. |
| Listener throws normal exception, `defaultRequeueRejected=false` | Rollback, reject without requeue. | Routes via DLX if valid; discarded if no DLX. |
| Listener throws `AmqpRejectAndDontRequeueException` | Requests no requeue, even when `defaultRequeueRejected=true`. | Dead-lettered or discarded. |
| Listener throws `ImmediateRequeueAmqpException` | Requests requeue, even when the default config is no requeue. | Returns to queue and can be redelivered. |
| Channel closes with unacked deliveries | Broker detects deliveries were not finished. | Typically requeues unacked deliveries automatically. |

For message conversion errors occurring **before** entering listener code, the default `ConditionalRejectingErrorHandler` may treat the error as fatal and reject without requeue, even when `defaultRequeueRejected=true`. Thus, distinguish malformed payloads from transient errors when investigating "missing" messages.

With an external transaction manager, modern Spring AMQP also applies standard requeue logic when the transaction rolls back. The compatibility property `alwaysRequeueWithTxManagerRollback=true` can force requeue on transaction manager rollback; only use it if you truly need that behavior and understand the infinite-retry risk.

## 5. Practice: Observing Rollback and Redelivery

This example uses Spring Boot with `spring-boot-starter-amqp` and a running RabbitMQ broker. Configure three parts: exchange/queue/bindings, the transactional listener container, and the publisher. All settings are written in Java Config for visibility; there is no need to create queues manually in the UI.

### 5.1. Topology: Work Queue and Dead-Letter Queue

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class TxDemoConfig {
    public static final String WORK_EXCHANGE = "demo.tx.exchange";
    public static final String WORK_QUEUE = "demo.tx.work";
    public static final String DEAD_EXCHANGE = "demo.tx.dead.exchange";
    public static final String DEAD_QUEUE = "demo.tx.dead";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(WORK_EXCHANGE);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DEAD_EXCHANGE);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey("dead")
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding workBinding() {
        return BindingBuilder.bind(workQueue())
                .to(workExchange()).with("task");
    }

    @Bean
    Binding deadBinding() {
        return BindingBuilder.bind(deadQueue())
                .to(deadExchange()).with("dead");
    }

    @Bean("txListenerFactory")
    SimpleRabbitListenerContainerFactory txListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setChannelTransacted(true);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(true);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setBatchSize(1);
        return factory;
    }

    @Bean("txDemoTemplate")
    RabbitTemplate txDemoTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

`setConcurrentConsumers(1)` and `setPrefetchCount(1)` make testing easier to follow because only one delivery is handled at a time in the demo consumer. They **do not prove** transactions always preserve ordering in multi-consumer systems. `setBatchSize(1)` keeps one message per commit cycle in `SimpleMessageListenerContainer`; increasing batch size can group multiple acknowledgements/messages into a single transaction and alter the rollback scope.

In production, RabbitMQ recommends managing DLXs via policies when flexible changes are needed. A pre-existing queue with the same name and differing arguments will be rejected on redeclaration by the broker; test on clean demo queues.

### 5.2. A Message Failing Once and Succeeding on Redelivery

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TxDemoListener {
    private final AtomicInteger firstMessageAttempts = new AtomicInteger();

    @RabbitListener(
            queues = TxDemoConfig.WORK_QUEUE,
            containerFactory = "txListenerFactory")
    public void process(Message message) {
        String body = new String(message.getBody(), StandardCharsets.UTF_8);
        boolean redelivered = message.getMessageProperties().isRedelivered();

        System.out.printf("received=%s, redelivered=%s%n", body, redelivered);

        if ("A-FAIL-ONCE".equals(body)
                && firstMessageAttempts.getAndIncrement() == 0) {
            throw new IllegalStateException("Transient demo failure for A");
        }

        System.out.println("processed=" + body);
    }
}
```

`AtomicInteger` is only a tool to simulate a one-time error **within a single process**; it resets on application restart and is not a durable retry counter. The example is meant to observe redelivery, not to simulate a real database transaction.

With `defaultRequeueRejected=true`, the first receipt of A may log `redelivered=false` and throw an exception; the container rolls back AMQP and executes reject/requeue. On the next receipt, the broker typically delivers the message with `redelivered=true`; the listener succeeds and the container acks/commits. If the message had never been delivered before, the flag would be `false`. The `redelivered` flag **does not indicate which attempt number it is** and does not prove all prior side effects rolled back.

### 5.3. Sending A, B, C to Observe Ordering

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class TxDemoPublisher {
    private final RabbitTemplate template;

    public TxDemoPublisher(
            @Qualifier("txDemoTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public void sendSample() {
        template.convertAndSend(TxDemoConfig.WORK_EXCHANGE, "task", "A-FAIL-ONCE");
        template.convertAndSend(TxDemoConfig.WORK_EXCHANGE, "task", "B");
        template.convertAndSend(TxDemoConfig.WORK_EXCHANGE, "task", "C");
    }
}
```

To run this, call `TxDemoPublisher.sendSample()` once via a test endpoint, a dedicated `CommandLineRunner`, or a bean-invocation tool in the demo environment. If the listener is already running, the broker may deliver A immediately upon publish, before B and C even reach the queue. To observe a clear backlog, pause the listener, publish A, B, and C, and then resume the listener.

A log **might** look like this with one consumer and prefetch 1:

```text
received=A-FAIL-ONCE, redelivered=false
... listener throws; transaction rolled back; message requeued ...
received=A-FAIL-ONCE, redelivered=true
processed=A-FAIL-ONCE
received=B, redelivered=false
processed=B
received=C, redelivered=false
processed=C
```

The order above is a **typical** outcome, not a guarantee that RabbitMQ will always redeliver A before B. If you change `factory.setDefaultRequeueRejected(false)` and rerun on an empty queue, failing A is **rejected without requeue** and can appear in `demo.tx.dead` via the DLX; B and C continue processing. Use a fresh message or restart the demo when changing policies to reset the test counter.

## 6. Does "Requeue" Mean Putting the Message at the Back of the Queue?

**No.** When a delivery is rejected with `basicReject`/`basicNack` and `requeue=true`, RabbitMQ attempts to return the message to its **original position** in the queue if conditions permit. When other consumers are receiving concurrently, multiple acknowledgements are in flight, or queue state has changed, the message may be placed **near the head of the queue** rather than its exact prior spot.

```text
Initially:               A  B  C  D
                           (A is delivered to consumer 1)

Concurrent processing:   Consumer 1: A (error)
                        Consumer 2: B (success)
                        Consumer 3: C (in progress)

After requeue(A):        A may be near head of queue,
                        yet B was already processed before A succeeded;
                        another consumer may receive D while A is retrying.
```

This has several consequences:

1. **Rollback does not restore the observed processing order.** B may have already written to the database before A succeeds, even though A was published before B.
2. **Requeuing can create a tight loop.** A permanently failing message is repeatedly placed near the head of the queue, consuming resources and delaying messages behind it.
3. **Prefetch and concurrency alter observed order.** High prefetch allows many unacked messages to sit across consumers; asynchronous processing can finish out of receipt order.
4. **TTL, queue priorities, and retry topologies** can also affect which message is delivered next; never treat requeue placement as a business-wide FIFO contract.

If you need strict ordering in a stream, reduce concurrency, consider `prefetch=1`, and scope the data source to one queue; even then, once retries, crashes, or DLXs are involved, design explicit business sequencing/idempotency. For events like `order-v1` and `order-v2`, never let side effects depend purely on broker redelivery order.

### 6.1. Distinguishing `requeue=true` from Republishing to a Retry Queue

| Approach | Behavior | Best-Fit Scenario |
| --- | --- | --- |
| `basicNack(..., requeue=true)` or container reject/requeue | Returns message to original queue; can be redelivered almost immediately. | Very brief transient errors that clear quickly; still needs loop bounds. |
| `requeue=false` with DLX | Broker routes message to the dead-letter exchange; target queue depends on bindings. | Unrecoverable errors or errors needing investigation after retries are exhausted. |
| Retry via TTL queue then DLX back to work queue | Message sits in a wait queue and is re-sent after a configured delay. | Fixed-tier backoff; must control attempt counts, TTLs, and DLX loops. |
| Republish new message with `attempt`/`operationId` | Application decides when to republish, keyed by business ID. | Flexible retry control, adding metadata, and idempotency. |

**Never pair immediate requeue with a permanent error** such as invalid payload data: the listener can be invoked thousands of times and never advance to other messages. For dead-lettering, the queue must declare a valid DLX and routing key; otherwise `requeue=false` can discard the message without saving it in a DLQ.

## 7. With a Database Transaction: Do Both Roll Back Atomically?

A common misconception is that putting `@Transactional` on a listener makes the database and RabbitMQ roll back **atomically** together. In reality:

- `channelTransacted=true` creates a transactional channel to commit/roll back AMQP operations.
- A `PlatformTransactionManager` such as `DataSourceTransactionManager` manages the database transaction.
- Spring AMQP can **synchronize** the AMQP transaction with an external Spring transaction: a DB error rolls back both DB and AMQP; the standard pattern is called *Best Efforts 1 Phase Commit*.
- That synchronization **is not XA/two-phase commit** between RabbitMQ and the database. A gap exists if one side commits while the other fails to commit.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant L as Spring listener
    participant DB as Database

    Q->>L: Deliver event A
    L->>DB: Begin/update inside DB transaction
    DB-->>L: DB commit succeeds
    L->>Q: Commit AMQP transaction/ack
    Note over L,Q: If AMQP commit fails after DB commit, A may redeliver
    Note over L,DB: DB must recognize A was processed to avoid double writes
```

`RabbitTransactionManager` is a transaction manager **for RabbitMQ resources only**; it does not automatically create distributed transactions for JDBC. Even when using proper transaction synchronization, never promise "exactly once" for a change spanning a DB + message broker.

**Safe design:** assign a `messageId` or `operationId`, record processed IDs in the same DB transaction as the business update, and handle redeliveries idempotently. When you must emit events after DB writes without losing events, evaluate **transactional outbox**: write the outbox record and business data in one DB transaction, then have a separate publisher send to RabbitMQ and handle publisher confirms. Outboxes also require deduplication because events can be published more than once.

One pitfall to avoid: catching an exception in the listener and only calling `log.error(...)` **without rethrowing**. When the method returns normally, the container may treat it as a success and ack/commit, even though business processing did not complete.

## 8. Observing and Diagnosing on RabbitMQ

With the demo topology above, inspect the RabbitMQ Management UI or metrics:

| Signal | Possible Meaning | What Else to Check |
| --- | --- | --- |
| `messages_unacknowledged` rising | Consumers received messages but have not acked/committed yet. | Slow listener processing, prefetch, transaction size, stalled consumers. |
| `redelivered=true` | The broker delivered the message earlier and is delivering it again. | Exception, nack/requeue, crash, or connection loss? Not an attempt count. |
| Message appears in DLQ with `x-death` reason `rejected` | Message was rejected without requeue and dead-lettered. | DLX configuration, routing key, error source, and retry count. |
| High publish rate but low ack rate | Ingress exceeds completion/commit rate. | DB latency, transaction size, concurrency, throughput. |
| Same `operationId` processed twice | Possible redelivery or duplicate emission from producer. | Check idempotency ledger, publisher retries, and commit timing. |

In application logs, record at least `messageId`/`operationId`, queue, `redelivered`, start/end timestamps, DB result, and exception. Avoid relying solely on `redelivered` to count attempts: with quorum queues, the broker may expose additional delivery count metadata depending on queue type and config, yet business attempt counts should still be tracked by the application when accuracy matters.

## 9. Common Mistakes and Fixes

| Misconception | Correct Understanding |
| --- | --- |
| "`@RabbitListener` runs with RabbitMQ auto-ack on delivery." | Spring's `AcknowledgeMode.AUTO` acks **after the listener finishes**; `NONE` is broker autoAck. |
| "Rolling back the transaction definitely puts the message at the back of the queue." | Requeue tries to restore the old position or places it near the head; no back-of-queue or ordering guarantee exists. |
| "Enabling `@Transactional` makes RabbitMQ and JDBC commit atomically." | Requires AMQP transaction configuration and synchronization; Best Efforts 1 Phase Commit is not XA. |
| "Any listener exception goes to the DLQ." | By default many exceptions requeue; only rejecting without requeue plus a valid DLX routes to the DLQ. |
| "`defaultRequeueRejected=false` moves every failing message to the DLQ." | If no DLX exists or the binding is wrong, the message can be discarded. |
| "`redelivered=false` proves the message was never processed." | That is delivery metadata; it does not verify database side-effect state. |
| "Enable publisher confirms on a transactional channel for extra safety." | `confirm.select` and `tx.select` cannot share a single channel. |
| "You can call `basicAck` from any thread or channel." | A delivery tag is valid only on **the channel that received it**; acking on the wrong channel closes it with a protocol error. |

## 10. Configuration Selection Guide

| Requirement | Design Direction | Notes |
| --- | --- | --- |
| Roll back AMQP operations in a listener, avoid acking before work finishes | `channelTransacted=true`, `AcknowledgeMode.AUTO`; explicitly set `defaultRequeueRejected`. | Transactions add round-trip cost; measure actual throughput. |
| Permanent business error | Reject without requeue, DLX + DLQ for investigation. | Must declare DLX/binding to avoid dropping data. |
| Transient error needing retries | Bounded retries with backoff, then dead-letter when attempts are exhausted. | Never allow infinite tight requeues or queue stalls. |
| Sync DB + message processing | External DB transaction combined with proper AMQP config; idempotent business logic. | Not XA; accept possible redelivery after DB commit. |
| Strict business ordering required | Limit parallelism and design sequencing by business key. | Rollbacks, requeues, DLXs, and multiple consumers can alter execution order. |

## 11. Summary

In Spring AMQP, **rollback** discards uncommitted AMQP operations, **acknowledgement** confirms a delivery, and **requeue** determines whether a failed message returns to the queue for another delivery. With `@RabbitListener` and `channelTransacted=true`, errors can trigger rollback and reject/requeue; `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, and `ImmediateRequeueAmqpException` control requeue behavior. RabbitMQ tries to place requeued messages near their original spot, yet **does not guarantee processing order** in systems with concurrency or redelivery. When coordinating RabbitMQ with a database, idempotency, bounded retries, DLQs, and transaction observability are essential because transaction synchronization is not an atomic distributed commit.

### References

- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, external transactions, delivery rollback, requeue, and Best Efforts 1 Phase Commit.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `defaultRequeueRejected`, exceptions controlling requeue, and retry/recoverers.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode`, `prefetchCount`, `batchSize`, concurrency.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack/nack, requeue, redelivery, transactional channels, and publisher confirms.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): on requeue, messages are placed back in their original position if possible or near the head of the queue.
