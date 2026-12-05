# Identifying Message Loss Windows and Duplicate Handling

An application using **RabbitMQ and Spring AMQP** can write an order successfully, call `RabbitTemplate.convertAndSend()` without throwing an exception, and still have no consumer process the event. Conversely, a consumer can write data successfully and yet, after a restart, receive **the same message a second time**. These two situations do not contradict each other: publishing, routing, storage, delivery, business updates, and acknowledgement are steps **not contained within a single atomic transaction**.

In the **End-to-End Reliability** chapter of the **SPRING_AMQP** module, this lesson focuses on the question:

> From the moment business logic produces an event until the effect of that event is durably stored, which time windows can cause **message loss**, produce an **uncertain outcome**, or cause the application to **process duplicates**?

The solution is to observe the entire message lifecycle and properly coordinate `RabbitTemplate`, publisher confirms/returns, durable exchange–queue–binding topology, `@RabbitListener`, acknowledgement, retries, dead-lettering, database transactions, and idempotency. No single RabbitMQ configuration flag guarantees that every end-to-end step succeeds exactly once.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Trace the path of an event from the **business write transaction** through the producer, broker, and consumer to the **result write transaction**.
2. Identify the windows where an event can be lost or duplicated when a process, broker, or network fails.
3. Distinguish between **publisher confirm**, **publisher return**, **consumer ACK**, and **committed business outcome**.
4. Explain why *at-least-once delivery* guarantees usually come with **duplicate delivery**, and why idempotent processing is mandatory.
5. Design a **transactional outbox** on the event-producing side and **inbox/deduplication** on the processing side.
6. Choose ACK timing, retry/DLQ strategies, idempotency keys, monitoring, and fault-injection test scenarios.
7. Recognize the limitations of these solutions when side effects occur in systems outside the database.

## 2. Distinguishing Three Types of "Success"

In a message flow, separate at least three milestones:

| Milestone | What can be confirmed | What cannot yet be inferred |
| --- | --- | --- |
| **Producer business logic committed** | Source data changes are durable in the source database | That the corresponding event was received by RabbitMQ |
| **Broker confirmed publish** | Broker confirmed handling the publish via publisher confirms | That the message reached the right queue (without checking routing); that the consumer processed it |
| **Consumer committed and ACKed** | Business effect committed if the application ordered steps properly; broker may remove delivery after ACK | That the caller knows for sure no duplicates occurred, or that external side effects outside the DB happened only once |

**Publisher confirm** confirms the publish operation at the broker; **consumer ACK** confirms delivery on the consuming channel. They are two independent mechanisms. Even when both exist, you should not call it an *exactly-once business processing* guarantee if the consumer lacks duplicate-handling logic.

Terms to use consistently:

- **Message loss**: an event that should have been processed no longer has any reliable path leading to its processing.
- **Unknown outcome**: the caller did not receive confirmation and therefore **does not know** whether the other side executed it. If it retries, it may create duplicates.
- **Duplicate delivery**: the same message or the same business event is delivered multiple times.
- **Duplicate effect**: a business side effect is applied multiple times, e.g., deducting inventory twice. Duplicate delivery only causes duplicate effects when the handler is unprotected.
- **Idempotency**: reapplying the same request with the same key yields the same business effect as applying it once.
- **At-least-once**: under suitable operational assumptions and conditions, the system keeps attempting delivery/processing until it succeeds; duplicates may appear. It does not mean data is kept forever under arbitrary TTL, purge, or queue-deletion policies.

## 3. Event Path and Risk Windows

Consider an order system: the Order service writes status `PAID` and emits `OrderPaid`. The Inventory service receives the event to deduct stock and update a projection.

~~~mermaid
flowchart LR
    DB1["DB Order: commit"] --> OB["Producer outbox"]
    OB --> RELAY["Outbox relay"]
    RELAY --> PUB["RabbitTemplate publish"]
    PUB --> EX["RabbitMQ exchange"]
    EX --> Q["Durable queue"]
    Q --> L["@RabbitListener"]
    L --> DB2["DB Inventory: transaction"]
    DB2 --> ACK["Consumer ACK"]
    L -. "Errors exceed threshold" .-> DLQ["DLX / DLQ"]
~~~

The diagram above represents the target architecture. If the application publishes directly after writing to the DB, or ACKs before the DB commits, risk windows immediately appear along the connecting edges.

### 3.1. Failure Analysis Table by Timing

| Window | Incident that can occur | Consequence | Primary mitigation |
| --- | --- | --- | --- |
| **W1 — Source DB commits, not yet published** | Producer crashes or loses connection | **Event lost** even though the order changed | Transactional outbox in the same DB transaction |
| **W2 — Publish called, no confirm yet** | Connection drop or timeout | **Unknown** whether broker received it; resending may duplicate | Persist outbox state, retry with same `eventId`, publisher confirms |
| **W3 — Broker accepts publish but no queue binding exists** | Exchange cannot route | Message may be dropped even though publish was ACKed | `mandatory=true` + publisher returns; verify topology |
| **W4 — Broker/queue has not stored durably** | Broker power loss, mismatched queue/message settings | Loss of messages not protected by expected durability policy | Durable queue, persistent message, publish confirm, and proper queue strategy |
| **W5 — Confirmed, outbox not yet marked sent** | Relay crashes or DB update fails | Outbox re-emits; **duplicate event** | Idempotent consumer; relay can safely resend |
| **W6 — Consumer received, processing unfinished** | Consumer crashes | Message can be redelivered if not ACKed | ACK after processing; bounded retries; do not rely on "receive once" |
| **W7 — ACK before business outcome commits** | DB rolls back after ACK | **Business effect lost** because broker discarded delivery | Do not ACK early; commit before ACK |
| **W8 — Target DB commits, not yet ACKed** | Consumer crashes or ACK is lost | Broker redelivers; **duplicate delivery** | Inbox/dedup in the same DB transaction as side effect |
| **W9 — External side effect called, state not saved** | HTTP timeout or worker crash | Unknown whether external side executed; retry risks **duplicate effect** | Idempotency key honored by target system; reconciliation |
| **W10 — Retry/DLX/DLQ misconfigured** | Message expires via TTL, rejected, DLX missing binding, or DLQ deleted | No useful processing path remains, or retry loops | Retry budget, terminal DLQ, route and broker policy monitoring |

**Crucial point:** "Loss" and "duplication" are often **two sides of the same uncertainty window**. For example, when a publisher does not receive a confirm, if it **does not resend**, it risks loss; if it **resends**, it risks duplication. A reliable design does not try to guess what the broker did, but instead ensures it **can retry** and **handle duplicates safely**.

## 4. Window W1: Writing to DB Then Publishing

This is a common mistake in event-driven architectures:

~~~java
@Transactional
public void markPaid(String orderId) {
    orderRepository.markPaid(orderId);
}

public void handlePayment(String orderId) {
    markPaid(orderId);  // DB commit finishes
    rabbitTemplate.convertAndSend(
            "orders.events", "order.paid", new OrderPaid(orderId));
}
~~~

If the application stops **between the two calls**, the database has saved `PAID` but there is no `OrderPaid`. A later RabbitMQ retry mechanism cannot recover an event that was **never durably recorded**.

Reversing the order — publishing first, then committing the DB — does not solve it either: the event may be emitted and then the DB rolls back, causing consumers to process a change that never succeeded at the source.

### 4.1. Transactional outbox

The standard solution is to write **the business data** and **an outbox record** in **the same database transaction**:

~~~mermaid
sequenceDiagram
    participant A as Order service
    participant DB as Order database
    participant R as Outbox relay
    participant B as RabbitMQ

    A->>DB: BEGIN
    A->>DB: UPDATE orders SET status=PAID
    A->>DB: INSERT outbox_event(eventId, payload, NEW)
    A->>DB: COMMIT
    Note over A,DB: Either both commit, or both roll back
    R->>DB: Read NEW outbox rows
    R->>B: Publish eventId=E42
    B-->>R: Publisher confirm (+ no return)
    R->>DB: Mark PUBLISHED
~~~

Benefit: if the Order DB committed, a corresponding outbox record still exists so the relay can emit it. An outbox **does not completely eliminate duplicates**: the relay may publish successfully and crash before updating `PUBLISHED`. On restart, it will publish the same event again.

### 4.2. Table schema and transaction boundary example

PostgreSQL example:

~~~sql
CREATE TABLE orders (
    order_id      VARCHAR(64) PRIMARY KEY,
    status        VARCHAR(32) NOT NULL,
    version       BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_events (
    event_id      UUID PRIMARY KEY,
    aggregate_id  VARCHAR(64) NOT NULL,
    event_type    VARCHAR(80) NOT NULL,
    payload       JSONB NOT NULL,
    state         VARCHAR(16) NOT NULL DEFAULT 'NEW',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at  TIMESTAMPTZ
);

CREATE INDEX outbox_events_state_created_idx
    ON outbox_events(state, created_at);
~~~

Java pseudo-code illustrating the transactional boundary; `orderRepository` and `outboxRepository` must use **the same database/transaction manager**:

~~~java
public record OrderPaid(
        java.util.UUID eventId,
        String orderId,
        long orderVersion) {}

@Service
public class OrderPaymentService {
    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;

    // Constructor injection omitted for brevity.

    @Transactional
    public void markPaid(String orderId) {
        long version = orderRepository.markPaidAndIncrementVersion(orderId);
        var event = new OrderPaid(
                java.util.UUID.randomUUID(), orderId, version);

        // save() writes JSON payload, eventId, and state=NEW
        // in the same DB transaction as UPDATE orders.
        outboxRepository.save(event);
    }
}
~~~

Using `@Transactional` only matters when both operations genuinely execute inside the same transaction. Two repositories pointing to two different databases will not automatically form an atomic transaction. The outbox record must contain a **stable eventId** so every republish uses **the same identifier**.

### 4.3. The relay must tolerate replays

An outbox relay can use polling or change-data-capture. With polling, multiple instances need a claim/lease mechanism and proper locking (such as `FOR UPDATE SKIP LOCKED` in PostgreSQL) so they do not pick up the same work concurrently. Yet even with proper claiming, the **publish succeeds → mark PUBLISHED** window can still create duplicates.

A simple rule:

1. Read or claim a `NEW` record.
2. Publish using the **original eventId**.
3. Wait for publisher confirm and check return/routing.
4. Only after a valid publish result, update the outbox record to `PUBLISHED`.
5. On timeout, nack, return, or relay crash: keep it eligible for retry. Do not assume "it definitely wasn't sent."

The outbox needs cleanup of published records after a retention period, alerts on stuck records, and a mechanism to release leases when a worker dies.

## 5. Windows W2–W4: Publish, Confirmation, and Routing

### 5.1. What does `convertAndSend()` succeeding mean?

A `RabbitTemplate.convertAndSend()` call that throws no exception **does not by itself prove** that the broker stored the message, routed it to a queue, or that a consumer processed it. The command may have only been handed to the client library or network socket.

To know the publish outcome at the broker level, enable **publisher confirms**. To know when a message published to an exchange **did not route to any queue** when return is expected, enable **publisher returns** and send with the `mandatory` flag.

Spring Boot configuration example:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

- `publisher-confirm-type: correlated` pairs confirm results with each publish that supplies `CorrelationData`.
- `publisher-returns: true` lets the application receive unroutable message info when return conditions apply.
- `template.mandatory: true` instructs the broker to **return** messages that cannot be routed to any queue under mandatory rules; if you only enable returns without mandatory, the application can miss cases with no matching binding.

Publishing to an **existing exchange with no matching binding** can receive a **publisher confirm ACK** while simultaneously being **returned** as unroutable. Hence **confirm ACK does not replace checking for returned messages**.

If the broker has an alternate exchange and the message is routed via the fallback path, seeing no return also does not automatically prove the message entered **the intended business queue**. Verify the topology and monitor the expected queue.

### 5.2. Publisher example correlating with the event

The snippet below illustrates a single publish from an outbox record; `OutboxRow` and `OutboxRepository` are application-implemented persistence types. `RabbitTemplate` needs a JSON message converter to serialize DTOs as JSON.

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class ConfirmedOutboxPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final OutboxRepository outboxRepository;

    public void publishOnce(OutboxRow row, OrderPaid event)
            throws Exception {

        var correlation = new CorrelationData(
                event.eventId().toString());

        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.paid",
                event,
                message -> {
                    var props = message.getMessageProperties();
                    props.setMessageId(event.eventId().toString());
                    props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        // Timeout or exception => uncertain outcome;
        // KEEP event in outbox for safe retry.
        var confirm = correlation.getFuture()
                .get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Broker NACK: " + confirm.getReason());
        }

        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Message published but unroutable");
        }

        // Cannot be executed atomically with broker confirm.
        // If crash happens before/during this statement, event may be re-emitted.
        outboxRepository.markPublished(row.eventId());
    }
}
~~~

This is an **illustrative flow pattern**, not a standalone compilable class: you still need constructors, repositories, DTOs, topology, converter, and retry handling. In high-throughput applications, instead of blocking a thread waiting for each confirm, you can handle confirms asynchronously and track outcomes via `CorrelationData`; still preserve the rule **only mark PUBLISHED after valid proof of publishing**.

Notes:

- `CorrelationData.id` serves publisher-side confirm correlation; `messageId` and `eventId` identify the message/business event. They may share the same value, but **they are not the same mechanism**.
- `confirm.getFuture().get(...)` timing out means the **final outcome is unknown**; do not conclude the broker rejected it.
- With standard RabbitMQ and Spring AMQP, return information is populated before the confirm completes. Configure `mandatory`, publisher returns, and test by removing a binding in a test environment.
- Broker confirmation that a message was accepted **does not guarantee** the consumer will ACK it later, and does not replace verifying queue/message durability.

### 5.3. Durable queues and persistent messages

A minimal setup for business messages to consider:

~~~java
@Bean
DirectExchange ordersEventsExchange() {
    return new DirectExchange("orders.events", true, false);
}

@Bean
Queue ordersPaidQueue() {
    return QueueBuilder.durable("orders.paid.queue")
            .deadLetterExchange("orders.dlx")
            .deadLetterRoutingKey("orders.paid.failed")
            .build();
}

@Bean
Binding ordersPaidBinding(
        Queue ordersPaidQueue,
        DirectExchange ordersEventsExchange) {
    return BindingBuilder.bind(ordersPaidQueue)
            .to(ordersEventsExchange)
            .with("order.paid");
}
~~~

- **Durable** exchanges and queues survive broker restarts according to the resource type's policy.
- Messages should be published with **persistent** delivery mode when durable storage is required.
- Publisher confirms tell the producer that the broker handled the publish per the guarantees of the broker/queue type.
- Choose the queue type, replication, data policies, and operations suited to your recovery objectives; durable + persistent **does not replace backups or infrastructure fault-tolerant design**.

Messages can still be removed by TTL, queue limits, purge, queue deletion, consumer rejection, or misconfigured dead-lettering. "Entered the queue" does not mean "guaranteed to be processed by business logic"; you must consider both retention and processing policies.

## 6. Windows W6–W8: ACK Before or After Commit?

RabbitMQ can redeliver a message when a consumer dies or the channel closes **before the broker receives the corresponding ACK**, provided the message remains in the queue and delivery rules allow it. Receiving it again does not mean it is a new event.

### 6.1. Wrong order: early ACK before writing to DB

~~~text
Consumer receives E42
    ↓
basicAck(E42)                 ← broker may remove delivery
    ↓
UPDATE inventory              ← DB error / process crash
    ↓
No E42 left to retry          ← business effect lost
~~~

This happens easily when using **RabbitMQ auto-ack** or a misplaced manual ACK. Distinguish Spring AMQP's acknowledgement modes:

| Mode | Meaning |
| --- | --- |
| `AcknowledgeMode.NONE` | Broker treats the delivery as ACKed upon dispatch; the application cannot rely on incomplete processing to receive it again |
| `AcknowledgeMode.AUTO` | **Spring listener container** sends ACK when the listener completes normally; errors are handled by the container/error handler |
| `AcknowledgeMode.MANUAL` | Application code explicitly calls `basicAck`, `basicNack`, or `basicReject` |

**Common confusion:** Spring AMQP's `AcknowledgeMode.AUTO` is **not the same** as `autoAck=true` in the RabbitMQ Java client. AUTO still lets the container decide whether to ACK based on the listener's execution result.

### 6.2. Safer order: commit DB then let container ACK

~~~text
Consumer receives E42
    ↓
BEGIN DB transaction
    ↓
Apply business logic + record processed key
    ↓
COMMIT DB
    ↓
Listener returns normally
    ↓
Container sends consumer ACK
~~~

If the process dies **after DB commit but before ACK**, the message can be redelivered. Thus reordering ACK alone is **still not enough**; the DB transaction must have a mechanism to **prevent duplicate processing**.

Do not call `basicAck()` in the middle of a `@Transactional` method and assume the database has committed: in many proxy setups, commit occurs **only after the method returns**. A simple approach in examples is for the listener to call a transactional service, wait for the service to return (DB transaction committed), and then return so the container ACKs.

## 7. Inbox and Idempotency: Turning Duplicate Delivery into Safe Results

To handle duplicates, every business event needs a **stable `eventId`** from creation in the outbox through every retry, republish, and redelivery. Do not generate a new UUID each time the relay resends the same event. Do not use `deliveryTag` as a business identifier: the delivery tag is only meaningful on a RabbitMQ channel.

### 7.1. Two tables updated in the same transaction

PostgreSQL example for an Inventory or projection consumer:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    status   VARCHAR(32) NOT NULL,
    version  BIGINT NOT NULL
);
~~~

The composite primary key `(consumer_name, event_id)` matters because two **different** business consumers may both need to process the same event. One consumer processing it does not mean another consumer should skip it.

### 7.2. Handling duplicates with a unique constraint and transaction

Suppose the client receives a JSON DTO like:

~~~java
public record OrderPaid(
        java.util.UUID eventId,
        String orderId,
        long orderVersion) {}
~~~

The listener calls a transactional service:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPaidListener {

    private final OrderProjectionService service;

    public OrderPaidListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.paid.queue",
            containerFactory = "reliableListenerFactory")
    public void on(OrderPaid event) {
        service.applyOnce(event);
        // Only returns after service has committed successfully.
        // Container sends AUTO ACK after listener succeeds.
    }
}
~~~

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {

    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderPaid event) {
        int inserted = jdbc.update("""
                INSERT INTO processed_events(consumer_name, event_id)
                VALUES (?, ?)
                ON CONFLICT DO NOTHING
                """,
                "order-projection",
                event.eventId());

        if (inserted == 0) {
            // This consumer already committed this event earlier.
            // Do not reapply the side effect.
            return;
        }

        jdbc.update("""
                INSERT INTO order_projection(order_id, status, version)
                VALUES (?, 'PAID', ?)
                ON CONFLICT (order_id) DO UPDATE
                  SET status = EXCLUDED.status,
                      version = EXCLUDED.version
                WHERE order_projection.version < EXCLUDED.version
                """,
                event.orderId(),
                event.orderVersion());
    }
}
~~~

This example assumes both tables live in **the same PostgreSQL database** and `@Transactional` uses the corresponding transaction manager.

**Why is this safe against duplicates?**

1. Consumer A processes event `E42`, inserts `processed_events(E42)`, and updates the projection in **the same transaction**.
2. If commit succeeds but the ACK is lost, RabbitMQ may redeliver `E42`.
3. Consumer B (or A after restart) tries to insert the same key; `ON CONFLICT DO NOTHING` returns 0 inserted rows, so the effect is not applied a second time.
4. If the transaction in step 1 rolls back, both the marker and the projection update roll back; a subsequent redelivery can still process the event.

**Do not use the pattern** "`SELECT` to check if it exists, and if not then `INSERT`" **without a unique constraint**. Two concurrent consumers can both read "does not exist" and both apply the side effect. A unique constraint is the necessary safeguard against race conditions.

The `version` column solves **a different problem**: events can arrive **out of order**. An event with version 6 arriving before version 5 must not be overwritten by the older event. Idempotency by `eventId` only prevents **the same event** from running twice; it does not automatically resolve two **different** events arriving out of order.

### 7.3. What if the side effect is outside the database?

For example, the listener writes `processed_events` and then calls an external payment gateway. These two operations **are not automatically in one atomic database transaction**:

- API call succeeds, process crashes before writing marker: retry may call the API again.
- Marker write succeeds, process crashes before calling API: retry sees the marker and skips, losing the side effect.

To solve this, combine an **idempotency key honored by the target system**, durable task state (outbox/workflow state machine), and status query/reconciliation on timeouts. A plain inbox table **cannot guarantee exactly-once** for external side effects that lack idempotency support.

## 8. Configuring Listener ACK, Bounded Retries, and Terminal DLQ

The example in section 7 used `containerFactory = "reliableListenerFactory"`. In Spring AMQP, you can configure the factory so that a listener is only considered successful after processing finishes; errors are retried a bounded number of times; if errors persist, the message moves to a terminal DLQ.

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ReliableListenerConfig {

    @Bean
    SimpleRabbitListenerContainerFactory reliableListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter converter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(converter);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)        // includes initial attempt
                        .backOffOptions(500, 2.0, 2_000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());

        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
~~~

The source queue needs `x-dead-letter-exchange`, `x-dead-letter-routing-key`, and a binding to a **terminal DLQ**:

~~~java
@Bean
DirectExchange ordersDlx() {
    return new DirectExchange("orders.dlx", true, false);
}

@Bean
Queue ordersPaidDlq() {
    // Do not route DLX back to the source queue.
    return QueueBuilder.durable("orders.paid.dlq").build();
}

@Bean
Binding ordersPaidDlqBinding(
        Queue ordersPaidDlq,
        DirectExchange ordersDlx) {
    return BindingBuilder.bind(ordersPaidDlq)
            .to(ordersDlx)
            .with("orders.paid.failed");
}
~~~

Notes on retries:

- `maxAttempts(3)` covers the first attempt and retries **within a single listener cycle**. It does not replace a durable retry counter across multiple consumer crashes/requeues.
- Do not keep retrying **unrecoverable** errors such as malformed schema or missing required fields. You can send them straight to the DLQ for investigation.
- For prolonged transient errors (a DB outage lasting several minutes), retrying tightly inside the listener can exhaust threads. You need a backoff/delay queue policy or a bounded retry schedule.
- **DLQ is not an absolute guarantee** if the DLX/binding/destination queue is misconfigured or fails. Dead-lettering from a classic queue can have a loss window; quorum queues support *at-least-once* dead-lettering under the appropriate configuration/conditions. Verify this capability on your deployed RabbitMQ version and monitor how many messages actually arrive in the DLQ.
- The broker handles ACKs per **delivery/channel**, while idempotency handles **business events**. Both layers are needed.

In the example, if the database transaction fails, the listener throws an exception; the container does not send a success ACK and sends the message through retry/reject. When the transaction commits, the listener returns; an AUTO ACK is sent. Crashing right between commit and ACK causes redelivery, but the unique constraint on `processed_events` prevents duplicate writes.

## 9. Assurance Matrix: Which Single Setting Is Not Enough?

| Mechanism | Solves well | Does not solve |
| --- | --- | --- |
| Durable queue + persistent message | Reduces risk of losing messages already accepted by broker | Events lost before publish; routing errors; consumer side effects |
| Publisher confirms | Observing whether broker confirmed the publish | Whether message reached the right queue (without checking returns); whether consumer processed it |
| Mandatory + publisher returns | Detecting unroutable messages in return scenarios | Consumer crashing after receive; whether message payload is valid |
| Transactional outbox | Source DB commits but event not yet published | Relay re-emission creating duplicates; consumer idempotency |
| Consumer ACK after DB commit | Avoiding early ACK before business result is saved | Crash after commit before ACK causing redelivery |
| Inbox + unique constraint + same DB transaction | One event not applying DB side effects more than once | External system side effects; different events arriving out of order |
| Version/sequence guard | Older events not overwriting newer state | Duplicate effects in external services lacking idempotency |
| Bounded retry + DLQ | Failed messages have an investigation/replay path | Misrouted DLQ; permanent processing failure if unoperated |
| Monitoring + reconciliation | Detecting stuck events, drift, and recovering | Does not automatically create cross-system atomicity |

Therefore, a more accurate statement than "RabbitMQ guarantees exactly-once processing" is:

> A system can target **at-least-once delivery** for a specific flow while designing **idempotent business effects** wherever results are stored. This guarantee rests on assumptions about durable storage, retention, routing, retries, and acceptable error bounds.

## 10. Observing the Entire Path of an Event

An event should carry a **consistent identifier** from creation in the outbox to consumer logs:

~~~json
{
  "eventId": "e4f84f2a-68a1-4f8c-8a65-b4d7f5d6c073",
  "eventType": "OrderPaid",
  "orderId": "ORD-1024",
  "orderVersion": 7,
  "occurredAt": "2026-11-26T02:00:00Z"
}
~~~

These fields are **example data**, not broker-generated headers. `eventId` should be a stable ID in the payload, and can also be placed in `messageId` for easier tracing. `orderVersion` helps handle ordering. In systems with multiple business consumers, each consumer has its own namespace for processing keys.

Useful metrics:

| Metric | Situation detected |
| --- | --- |
| `outbox_pending_total` and max outbox age | Events committed in DB but not yet published |
| `publish_confirm_nack_total`, `publish_confirm_timeout_total` | Broker rejections or unknown publish outcomes |
| `publisher_return_total` by exchange/routing key | Unroutable publishes, wrong bindings |
| `queue_ready`, `queue_unacked`, publish/deliver/ACK rates | Backlog, slow consumers, in-flight messages |
| `redelivered_total` or redelivery rate | Crashes, late ACKs, retry loops, or consumer instability |
| `duplicate_suppressed_total` by consumer | Inbox prevented duplicate events |
| `processing_failed_total` by error type | Transient errors and poison messages |
| `dlq_ready` and max DLQ age | Failed messages not yet investigated/replayed |
| `projection_lag` or source/target data drift | Detecting missing events via business reconciliation |

**Do not monitor queue depth alone.** An empty queue can mean consumers finished processing, or it can mean publishes were unroutable or consumers ACKed early. To pinpoint a specific event, you need a trace across **outbox → publish confirm/return → queue → handler → DB commit → ACK**.

A helpful log snippet:

~~~text
eventId=E42 orderId=ORD-1024 stage=outbox_created
eventId=E42 stage=publish_confirmed exchange=orders.events key=order.paid
eventId=E42 stage=consumer_received queue=orders.paid.queue redelivered=false
eventId=E42 stage=projection_committed consumer=order-projection
eventId=E42 stage=ack_requested
~~~

Application logs do not prove the broker definitely received the ACK; event/log names should reflect **what actually just happened**. Never log full payloads containing sensitive data. Whenever event loss is suspected, the system should reconcile business state (e.g., order is PAID but projection does not reflect that version yet) rather than relying solely on logs.

## 11. Testing Faults at the Exact Windows

A reliable design must be verified via *failure injection*, not just happy-path tests. In a test environment, inject **one failure point at a time**, and inspect `eventId` along with DB/broker state after recovery.

### Scenario A — crash after DB commit, before publish

1. Invoke business logic that writes the Order and outbox in one transaction.
2. Stop the relay before it picks up the record.
3. Verify the Order committed and the outbox row remains in `NEW` state.
4. Restart the relay; the event must be published and processed by the consumer.

**Expectation:** no event lost due to W1.

### Scenario B — publish succeeds, relay crashes before marking published

1. Publish event `E42` through RabbitMQ and observe a valid confirm.
2. Intentionally stop the relay before it updates `PUBLISHED`.
3. Start the relay so it publishes `E42` a second time.
4. Verify the consumer may receive the duplicate, but the DB side effect is applied only once.

**Expectation:** duplicate delivery may occur, **no duplicate effect**.

### Scenario C — publish to an exchange with no binding

1. In the test environment, temporarily remove the binding matching `order.paid`.
2. Send a message with `mandatory=true` and returns enabled.
3. Verify a returned message or appropriate routing-failure signal appears; the relay **does not** mark the event `PUBLISHED`.
4. Restore the binding and retry.

**Expectation:** confirm ACK (if received) does not mask the routing error.

### Scenario D — consumer crashes before DB commit

1. Receive `E42`.
2. Trigger an exception/rollback inside the processing transaction.
3. Ensure neither an inbox marker nor a partial projection is committed.
4. Redeliver/retry; the event can still be processed successfully.

**Expectation:** do not ACK a rolled-back transaction as successful.

### Scenario E — DB commit succeeds, ACK does not reach broker

1. Let the service process and commit `E42`.
2. Stop the consumer before the container completes the ACK, or simulate an equivalent redelivery.
3. Restart.
4. Verify `processed_events` detects the duplicate and the projection is not applied a second time.

**Expectation:** event may redeliver, but side effects are idempotent.

### Scenario F — two consumers receive duplicates concurrently

1. Emit two messages with the same `eventId`.
2. Let two consumers process them in parallel.
3. Check the unique constraint in the DB.
4. Verify exactly one transaction applies the side effect, while the other skips or waits and hits the conflict result.

**Expectation:** no race condition where "both see it as unprocessed."

### Scenario G — events arrive out of order

1. Publish version 7 before version 6 for the same `orderId`.
2. Consumer processes both.
3. Verify the projection retains version 7.

**Expectation:** idempotency combined with a version guard prevents both duplicate processing and overwrites by older events.

### Scenario H — DLQ and replay

1. Publish a reproducibly failing message.
2. Let retries exhaust their budget.
3. Verify the message reaches the intended terminal DLQ via exchange, routing key, and binding.
4. After fixing the root cause, replay at a controlled rate with the **original eventId** and observe duplicate suppression.

**Expectation:** no infinite retry loop and no loss of diagnostic capability.

## 12. Investigation Procedure When an Event Is "Lost" or "Ran Twice"

Work through the questions below in order, always using **eventId**:

1. **Is there a committed business record?** If yes without an outbox row, review transaction boundaries or event-creation code.
2. **What state is the outbox row in?** Remaining `NEW` for a long time may indicate a broken relay; `PUBLISHED` only reflects a publish outcome verified under policy.
3. **Did the broker confirm?** On timeout, the state is **unknown** and requires a safe retry.
4. **Was there a publisher return?** Check exchange, routing key, binding, vhost, alternate exchange, and permissions.
5. **Did the message reach the right queue?** Read queue metrics, DLQ, delivery/redelivery counts; check TTL, max length, and dead-letter routing.
6. **Did the listener start processing?** Correlate consumer logs by `eventId`; distinguish not delivered from delivered-but-failed.
7. **Did the target DB commit?** Inspect both the dedup marker and the business row in the same transaction. If the marker exists but the side effect is missing, inspect transaction boundaries or external non-DB effects.
8. **Could the ACK have been lost?** If the message redelivers after commit, this is a case idempotency must handle.
9. **Was data updated out of order?** Compare aggregate version, business timestamps, and event application rules.
10. **Is reconciliation/replay needed?** Only replay from a durable source with the same `eventId` and rate control; do not multiply duplicates before fixing the root cause.

A sound investigation method must distinguish between **not yet published**, **published but unrouted**, **in queue but unprocessed**, **processed but un-ACKed**, and **duplicate processed and blocked**. Looking only at ACK status or a single exception is rarely enough.

## 13. Pre-Production Design Checklist

- [ ] Business change and outbox write happen in **the same DB transaction**, or an equivalent verified mechanism.
- [ ] Every event has a stable `eventId` across all retries, relays, and replays.
- [ ] Exchanges, queues, bindings, and routing keys are tested; queues and messages have appropriate durability settings.
- [ ] Publisher confirms and returns are properly enabled; mandatory routing and alternate exchanges are understood.
- [ ] Relay preserves `unknown` status on timeout and marks published only after confirmation; multiple relays do not double-claim uncontrollably.
- [ ] Listener uses an appropriate acknowledgement mode and succeeds only after the DB transaction has committed.
- [ ] Consumer has an inbox marker with a unique constraint in **the same transaction** as business updates.
- [ ] A version/sequence guard exists if multiple events for the same aggregate can arrive out of order.
- [ ] External side effects outside the database use an idempotency key actually honored by the receiver and have reconciliation.
- [ ] Retries are bounded, permanent errors go to a terminal DLQ, and the dead-letter path has been tested.
- [ ] Metrics cover outbox age, timeouts/returns, redeliveries, dedup, DLQ, and data synchronization lag.
- [ ] Crash windows before/after publish, before/after DB commit, and before/after ACK have been tested.

## 14. Summary

In **SPRING_AMQP** systems, two risks usually travel together: **message loss when one step commits before the next step executes**, and **duplicate processing when a step succeeds before its success confirmation reaches the requester**.

The reliable architectural pattern is **transactional outbox → publish with confirms/returns → durable RabbitMQ topology → listener processing via DB transaction and inbox/idempotency → ACK after commit → bounded retry/DLQ → monitoring and reconciliation**. There is no assumption that "a message arrives only once"; instead, every uncertain boundary is handled with **durable persistence, safe retries, and protection against duplicate side effects**.

The most important takeaway: identify the **exact failure window and possible outcomes at each boundary**, then verify by deliberately injecting crashes, timeouts, missing bindings, and redeliveries. Only then does end-to-end reliability stop being a generic claim about RabbitMQ and become an explainable, measurable, and testable property of your real business flow.
