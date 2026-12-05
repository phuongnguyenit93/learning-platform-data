# Reconciling Messages, Business Data, and Abandoned Tasks

## 1. The Problem: A Message Was Sent, but Did the Work Actually Complete?

When integrating **RabbitMQ with Spring AMQP**, we use `RabbitTemplate` to publish, **exchange–queue–binding** topology for routing, `@RabbitListener` to receive and process, publisher confirms to track broker receipt, and retries/DLQs to handle failures. However, even with all of these mechanisms configured, a business workflow can still end up **abandoned**:

- An order was paid, yet the `order.paid` event was never published.
- The event was confirmed by the broker, yet never reached the intended queue due to wrong routing.
- The message reached the consumer; the consumer created a task and crashed before ACK, causing redelivery.
- The consumer ACKed successfully, yet an asynchronous task created afterward got stuck in `RUNNING`.
- The message sat in a DLQ for hours with nobody handling it while the upstream domain still expects an outcome.
- The target service is running normally, yet its data is missing several tasks corresponding to source records.

**End-to-end reliability** is not merely "publish succeeded" or "the queue is empty." It requires verifying that **the expected business state** actually materialized, that there is exactly one business effect per logical identifier, and that unfinished work is detected and safely recovered.

In this lesson, **reconciliation** is the periodic process of comparing **durable records across different points** in the flow, identifying discrepancies, and executing controlled recovery actions.

After this lesson, you will be able to:

1. Identify failure points across the database, `RabbitTemplate`, RabbitMQ, `@RabbitListener`, and background workers.
2. Design **transactional outbox**, **idempotent inbox**, task states, and correlation IDs to provide a basis for reconciliation.
3. Distinguish publisher confirms, publisher returns, consumer ACKs, and **business completion** confirmation.
4. Detect unpublished events, missing business outcomes, DLQ entries, and expired task leases.
5. Build scanning, retry, redrive, and alerting workflows without producing duplicate side effects.

## 2. Defining Completion Criteria by Business Domain

Suppose a system has two services:

- **Order Service** stores payment status. When an order becomes `PAID`, it must emit an `order.paid` event.
- **Fulfillment Service** receives the event and creates a corresponding shipping task.

~~~text
                      ORDER SERVICE (DB A)
                         orders.status=PAID
                                  |
                     same DB transaction
                                  v
                         outbox_events
                                  |
                          outbox dispatcher
                                  |
                                  v
      RabbitTemplate --> exchange orders.events.x
                                  |
                                binding
                                  |
                                  v
                          queue fulfillment.q
                                  |
                                  v
                    @RabbitListener (DB B transaction)
                        +------------------+
                        | consumer_inbox   | <- eventId prevents duplicate handling
                        | fulfillment_task | <- business objective
                        +------------------+
                                  |
                             task worker
                                  |
                         DONE / FAILED / RETRY
                                  |
                                  v
                  Reconciler checks end-to-end
        orders + outbox + inbox + task + DLQ + metrics
~~~

For a paid order, the completion criterion can be: **Fulfillment Service has a created shipping task that eventually reaches a valid terminal state**. This criterion is far more concrete than "RabbitMQ reported confirm" or "the message is no longer in the queue."

Before scheduling reconciliation, clarify:

| Concept | Example | How it is used |
| --- | --- | --- |
| **Source of truth** | Order `PAID` in DB A. | Determines what business action is required. |
| **Dispatch trail** | Outbox record and publish state. | Tracks which messages are ready / sending / broker-confirmed. |
| **Consumption trail** | Inbox storing processed `eventId` in DB B. | Blocks duplicate execution when RabbitMQ redelivers. |
| **Business outcome** | Corresponding `fulfillment_task`. | Shows whether the request succeeded, is running, or failed. |
| **Exceptions to investigate** | DLQ, overdue tasks, data gaps. | Detects and coordinates recovery. |

Some tasks allow **eventual consistency**: the target result appears seconds or minutes after the source commits. Therefore, do not flag every "not yet present" record at creation time; use appropriate **grace periods**, deadlines, and watermarks to avoid false alarms.

## 3. Common Gaps in the Message Lifecycle

A normal flow can pass through:

~~~text
T1: Source DB commits "PAID"
T2: Publisher picks up outbox row
T3: RabbitTemplate publishes
T4: Broker publisher confirm / return (if configured)
T5: Broker routes to queue
T6: Listener receives delivery
T7: Target DB commits inbox + task
T8: Consumer ACKs delivery
T9: Worker executes task, writes DONE
~~~

**Every adjacent pair of milestones carries failure risk.** For example:

| Gap | Incident | Consequence | Detection / recovery mechanism |
| --- | --- | --- | --- |
| T1 → T2 | Publish directly after DB commit and process dies. | Source data exists, message missing. | Outbox written in same transaction; reconcile missing events. |
| T2 → T4 | Producer misses confirm, connection drops. | Unknown whether broker received it. | Retry with same `eventId`; idempotent consumer. |
| T4 → T5 | Broker accepts publish, message unroutable. | Confirm received, target queue may never receive it. | Mandatory + publisher returns; verify topology. |
| T5 → T6 | Consumer paused or backlogged. | Delayed processing, queue grows. | Queue depth, consumer lag, business deadlines. |
| T7 → T8 | Target DB commits, consumer dies before ACK. | Message may be redelivered. | Inbox unique `eventId`; safe idempotent handling. |
| T8 → T9 | Task created, worker never executes or gets stuck. | ACK sent, business work unfinished. | Task table, leases, timeouts, state reconciliation. |
| Any processing step | Message gets dead-lettered. | Unresolved failure. | DLQ monitoring, triage, and controlled redrive. |

You cannot conclude end-to-end completion solely from a **publisher confirm**: confirm primarily indicates the broker handled the publish per confirm rules. **Consumer ACK** only confirms a delivery was handled by the consumer/container under ACK settings; it does not prove every side effect outside the consumer reached a terminal state. A **queue depth of 0** can also occur when every message was ACKed while background tasks are stuck.

## 4. Building the Foundation for Reconciliation: eventId and Transactional Outbox

### 4.1. Every critical business change needs a durable trail

In Order Service, updating the order and inserting the outbox event must reside in **the same database transaction**. If the transaction rolls back, both disappear; if it commits, there is always a trail available to replay.

Illustrative **PostgreSQL** schema:

~~~sql
CREATE TABLE orders (
    order_id         UUID PRIMARY KEY,
    payment_status   VARCHAR(20) NOT NULL,
    paid_at          TIMESTAMPTZ,
    paid_event_id    UUID UNIQUE
);

CREATE TABLE outbox_events (
    event_id         UUID PRIMARY KEY,
    aggregate_type   VARCHAR(50) NOT NULL,
    aggregate_id     UUID NOT NULL,
    event_type       VARCHAR(100) NOT NULL,
    payload_json     TEXT NOT NULL,
    status           VARCHAR(20) NOT NULL,
    attempts         INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner      VARCHAR(100),
    lease_until      TIMESTAMPTZ,
    published_at     TIMESTAMPTZ,
    last_error       TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_outbox_status CHECK
        (status IN ('PENDING', 'SENDING', 'PUBLISHED', 'FAILED'))
);

CREATE INDEX idx_outbox_dispatch
    ON outbox_events (status, next_attempt_at, lease_until);
~~~

Here `paid_event_id` ties **one transition to PAID** to a specific event, aiding reconciliation. If the business allows multiple payments/refunds, store transition history or payment transaction IDs instead of assuming an order only ever has one event.

A source update method can use `@Transactional`:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentApplicationService {
    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;

    public PaymentApplicationService(OrderRepository orderRepository,
                                     OutboxRepository outboxRepository) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public void markPaid(UUID orderId) {
        // Business repository must validate the state transition
        // and avoid creating a new event if the order is already PAID.
        if (!orderRepository.markPaidOnce(orderId)) {
            return;
        }

        UUID eventId = UUID.randomUUID();
        orderRepository.setPaidEventId(orderId, eventId);
        outboxRepository.insertOrderPaid(
                eventId, orderId, Instant.now());
    }
}
~~~

**OrderRepository** and **OutboxRepository** are application classes you implement, not built-in Spring AMQP components. They must share **the same `DataSource`/transaction manager** so order update and outbox insert commit/roll back atomically. `markPaidOnce` must enforce the state check using a conditional update or appropriate lock so two threads cannot both emit events.

**Never publish to RabbitMQ in the middle of a transaction and treat it as an atomic commit**: RabbitMQ and the database do not normally participate in a single distributed transaction. Transactional outbox separates recording a durable trail from when the message is sent.

### 4.2. Never treat a single publish as a reliable terminal state

An outbox row can transition as follows:

~~~text
PENDING --claim lease--> SENDING --confirm ACK, routable--> PUBLISHED
                            |
                            +-- NACK / returned / timeout --> PENDING (retry)
                            |
                            +-- lease expired after crash ----> reclaim
                            |
                            +-- unrecoverable failure --------> FAILED + alert
~~~

To run multiple dispatchers in parallel, **claim batches using an atomic DB operation** with `lease_owner`/`lease_until`, instead of having every instance read the same `PENDING` rows and double-send. PostgreSQL SQL example:

~~~sql
WITH candidates AS (
    SELECT event_id
      FROM outbox_events
     WHERE (status = 'PENDING' AND next_attempt_at <= now())
        OR (status = 'SENDING' AND lease_until < now())
     ORDER BY created_at
     FOR UPDATE SKIP LOCKED
     LIMIT 100
)
UPDATE outbox_events o
   SET status = 'SENDING',
       lease_owner = :worker_token,
       lease_until = now() + interval '30 seconds',
       attempts = attempts + 1
  FROM candidates c
 WHERE o.event_id = c.event_id
RETURNING o.*;
~~~

Commit the claim transaction **before network sends**; never hold database locks while waiting for publisher confirms. `:worker_token` is a **unique identifier per claim round** (not just a hostname), preventing a late callback from updating a row already reclaimed by another worker. When updating state, filter with `event_id = ? AND lease_owner = ? AND status = 'SENDING'`. The query above targets PostgreSQL; other DBMSs use different locking syntax.

**An expired lease does not prove the message was never published.** It only states the prior worker no longer holds a valid processing lease; if publishing succeeded without saving `PUBLISHED` in time, retrying may produce duplicate messages. Therefore keep `eventId` immutable across all attempts.

## 5. Spring AMQP Publisher Confirms, Returns, and Evidence Limits

To observe which step a publish reached, Spring Boot can enable:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

To illustrate the message path, declare the **exchange, queue, binding**, and dead-letter queue with Spring AMQP. A dead-letter queue only receives messages when reject/TTL/dead-letter rules actually trigger; merely declaring a DLX does not cap infinite listener retries.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEventTopology {
    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange("orders.events.x", true, false);
    }

    @Bean
    Queue fulfillmentQueue() {
        return QueueBuilder.durable("fulfillment.q")
                .deadLetterExchange("fulfillment.dead.x")
                .deadLetterRoutingKey("order.paid.failed")
                .build();
    }

    @Bean
    Binding fulfillmentBinding(Queue fulfillmentQueue,
                               DirectExchange ordersEventsExchange) {
        return BindingBuilder.bind(fulfillmentQueue)
                .to(ordersEventsExchange)
                .with("order.paid");
    }

    @Bean
    DirectExchange fulfillmentDeadExchange() {
        return new DirectExchange("fulfillment.dead.x", true, false);
    }

    @Bean
    Queue fulfillmentDeadQueue() {
        return QueueBuilder.durable("fulfillment.dead.q").build();
    }

    @Bean
    Binding fulfillmentDeadBinding(Queue fulfillmentDeadQueue,
                                   DirectExchange fulfillmentDeadExchange) {
        return BindingBuilder.bind(fulfillmentDeadQueue)
                .to(fulfillmentDeadExchange)
                .with("order.paid.failed");
    }
}
~~~

An illustrative dispatcher attaches the same `eventId` to **CorrelationData** and the message:

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OutboxMessagePublisher {
    private final RabbitTemplate rabbitTemplate;
    private final OutboxStatusService statusService;

    public OutboxMessagePublisher(RabbitTemplate rabbitTemplate,
                                  OutboxStatusService statusService) {
        this.rabbitTemplate = rabbitTemplate;
        this.statusService = statusService;
    }

    public void publish(ClaimedEvent event) {
        CorrelationData correlation = new CorrelationData(event.eventId());

        try {
            rabbitTemplate.convertAndSend(
                    "orders.events.x", "order.paid", event.payloadJson(),
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(event.eventId());
                        message.getMessageProperties()
                                .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlation
            );
        } catch (RuntimeException error) {
            statusService.scheduleRetryIfLeaseMatches(
                    event.eventId(), event.leaseToken(),
                    "Publish failed before confirm");
            return;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null || !confirm.isAck()
                    || correlation.getReturned() != null) {
                statusService.scheduleRetryIfLeaseMatches(
                        event.eventId(), event.leaseToken(),
                        "Broker NACK, unroutable or confirm failure");
            } else {
                statusService.markPublishedIfLeaseMatches(
                        event.eventId(), event.leaseToken());
            }
        });
    }
}
~~~

**ClaimedEvent** is a DTO holding `eventId`, `payloadJson`, and `leaseToken`; **OutboxStatusService** is an application service. State-updating methods must open **separate DB transactions** and check the lease condition. This example is simplified for learning; production must log real failure reasons, compute `next_attempt_at` with backoff, bound in-flight confirms, and handle callbacks never arriving before lease expiration.

Key points:

- **Confirm ACK** states the broker accepted/handled the publish per publisher confirms, **not** that a worker processed the business logic.
- **Return** indicates a publish was considered unroutable under `mandatory=true` and publisher returns; a publish can receive **confirm ACK and still be returned**. Check both.
- `CorrelationData.getReturned()` reflects the returned message when return callbacks/correlation are properly configured. Never blindly treat `confirm.isAck()` as success without checking returns.
- `MessageDeliveryMode.PERSISTENT`, durable exchanges/queues, and publisher confirms enhance reliability; still test broker crashes, failover, and your chosen queue type.
- If the callback succeeds while updating the outbox fails, the dispatcher may republish. **Idempotent inbox** is the defense on the receiving side.

Publisher confirms do not cover messages rejected for bad payloads **after** reaching a queue. At that stage, observe the consumer, DLQ, and business state.

## 6. Consumer Saves Inbox and Creates Outcome in the Same Transaction

In Fulfillment Service, design its dedicated DB as follows:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name  VARCHAR(100) NOT NULL,
    event_id       UUID NOT NULL,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE fulfillment_task (
    task_id          UUID PRIMARY KEY,
    source_event_id  UUID NOT NULL UNIQUE,
    order_id         UUID NOT NULL UNIQUE,
    status           VARCHAR(20) NOT NULL,
    attempts         INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner      VARCHAR(100),
    lease_until      TIMESTAMPTZ,
    last_error       TEXT,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_fulfillment_status CHECK
        (status IN ('READY', 'RUNNING', 'DONE', 'FAILED'))
);
~~~

`source_event_id` and `order_id` must have uniqueness matching business rules. If an order is permitted to trigger multiple valid tasks, change the unique key to the exact **business operation ID** to avoid blocking legitimate work.

Processing pattern:

~~~java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class FulfillmentApplicationService {
    private final InboxRepository inboxRepository;
    private final FulfillmentTaskRepository taskRepository;

    public FulfillmentApplicationService(InboxRepository inboxRepository,
                                         FulfillmentTaskRepository taskRepository) {
        this.inboxRepository = inboxRepository;
        this.taskRepository = taskRepository;
    }

    @Transactional
    public void acceptOrderPaid(UUID eventId, UUID orderId) {
        // INSERT ... ON CONFLICT DO NOTHING in PostgreSQL DB.
        // Only the thread whose INSERT succeeds creates the task.
        if (!inboxRepository.insertIfAbsent("fulfillment", eventId)) {
            return;
        }
        taskRepository.insertReadyIfAbsent(eventId, orderId);
    }
}
~~~

At the RabbitMQ layer:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPaidListener {
    private final FulfillmentApplicationService fulfillment;
    private final OrderPaidPayloadDecoder decoder;

    public OrderPaidListener(FulfillmentApplicationService fulfillment,
                             OrderPaidPayloadDecoder decoder) {
        this.fulfillment = fulfillment;
        this.decoder = decoder;
    }

    @RabbitListener(queues = "fulfillment.q")
    public void handle(String payloadJson) {
        OrderPaidPayload event = decoder.decode(payloadJson);
        fulfillment.acceptOrderPaid(
                event.eventId(), event.orderId());
    }
}
~~~

**OrderPaidPayload**, **OrderPaidPayloadDecoder**, and the two repositories are illustrative components to implement per your application's schema/JSON converter. They do not exist in the Spring AMQP library. The example assumes the listener container uses default **AUTO ACK**, so the container acknowledges the message only after the service call finishes and the DB transaction commits.

Failure paths have two cases:

1. **DB rollback before ACK:** message can be retried/redelivered, and the inbox insert also rolls back, preserving the chance to create the task.
2. **DB commit then process dies before ACK:** message is redelivered, the inbox sees `eventId` already exists, and returns without creating a duplicate task.

**Never ACK before the DB transaction completes** if you rely on redelivery to recover from DB write failures. Even so, `@Transactional` alone does not create an atomic transaction across DB and RabbitMQ; outbox/inbox bridge the gaps via **at-least-once** delivery and idempotency.

If the consumer throws an exception on malformed data, infinite default requeue can cause a poison loop. Configure bounded retries and **DLX/DLQ** with clear error-classification rules. Never treat an inbox entry as proof the task finished executing: the inbox only marks **successful ingestion**, while the task table tracks longer-running execution.

## 7. Reconciling Three Categories of Discrepancies

A reconciliation suite should classify by **root cause and missing processing step**, rather than just counting messages.

### 7.1. Missing or unpublished source events

Case: an order has `payment_status='PAID'`, yet `paid_event_id` is null or the event is missing from the outbox.

~~~sql
-- PostgreSQL; 2-minute grace period is an illustrative value.
SELECT o.order_id, o.paid_event_id, o.paid_at
  FROM orders o
  LEFT JOIN outbox_events e
    ON e.event_id = o.paid_event_id
 WHERE o.payment_status = 'PAID'
   AND o.paid_at < now() - interval '2 minutes'
   AND (o.paid_event_id IS NULL OR e.event_id IS NULL);
~~~

With a proper atomic outbox design, this query **usually returns 0 rows**. If rows appear, causes may include legacy data, bad migrations, code writing outside the transaction, manual DB edits, or bugs. Never emit a fresh event without verifying **the source operation identity and current validity**.

Next case: outbox stuck `PENDING` too long, `SENDING` past lease, or `FAILED`. Querying this group is simpler:

~~~sql
SELECT event_id, aggregate_id, status,
       attempts, created_at, lease_until, last_error
  FROM outbox_events
 WHERE (status = 'PENDING'
           AND next_attempt_at < now() - interval '5 minutes')
    OR (status = 'SENDING' AND lease_until < now())
    OR status = 'FAILED'
 ORDER BY created_at
 LIMIT 200;
~~~

Note: `next_attempt_at` may intentionally be in the future due to backoff. Do not raise an "overdue" alert if the retry schedule is still valid; evaluate both **business deadlines** and **attempt policies**.

### 7.2. Broker accepted, but target service lacks outcome

This gap **cannot be resolved from `PUBLISHED` status alone**. Compare source records past their processing grace period against **inbox/tasks in the target DB**, via batch APIs, data exports, or a reconciliation snapshot table.

Example:

~~~text
Order Service (source facts)       Fulfillment Service (derived state)
order_id=O-101, PAID              task(O-101)=DONE           -> matched
order_id=O-102, PAID              task(O-102)=READY          -> waiting, not an error yet
order_id=O-103, PAID              no task(O-103)             -> missing past grace period
order_id=O-104, PAID              task(O-104)=RUNNING long   -> past lease/deadline
~~~

When both sides use **separate databases**, a direct `LEFT JOIN` across two tables in different databases is not directly possible. Safe workflow:

1. Fix a **time watermark** or `eventId` range to check, excluding in-flight updates.
2. Fetch the list of **business operation IDs** from the source system.
3. Query corresponding status from the target service in batches or via a reconciliation snapshot.
4. Classify: **not yet due**, **missing task**, **valid pending task**, **overdue task**, **DONE**, **FAILED**, **data conflict**.
5. Record into a **reconciliation findings** table/log with error code, evidence, detection timestamp, and recovery action.

`PUBLISHED` may be accurate even though the consumer has not run yet; conversely, the consumer may have processed while the outbox missed `PUBLISHED` due to a lost callback. **Always inspect the target service's outcome before deciding to replay an operation with side effects.**

### 7.3. Failed messages, DLQ, and abandoned tasks

The **DLQ** is only one source of evidence. Messages enter a DLQ after exhausting retries, rejecting without requeue, TTL expiry, or other dead-letter conditions. Inspect the reason, `eventId`, payload/version, and business state before replaying. An empty DLQ does not mean zero abandoned tasks.

For tasks in `RUNNING` state, maintain a **lease** to detect workers that stopped heartbeating:

~~~sql
SELECT task_id, order_id, source_event_id,
       attempts, lease_owner, lease_until, updated_at
  FROM fulfillment_task
 WHERE status = 'RUNNING'
   AND lease_until < now()
 ORDER BY lease_until;
~~~

An expired task lease is a **candidate for investigation/recovery**, not proof the previous worker never executed side effects. For example, the worker may have successfully called the shipping carrier and died before saving `DONE`; creating the shipment again could duplicate it.

## 8. Designing Lease-Based Workers to Recover Abandoned Tasks

### 8.1. States and ownership

~~~text
READY --claim--> RUNNING --business success--> DONE
                    |
                    +--transient error--> READY (next_attempt_at + backoff)
                    |
                    +--permanent error / max attempts--> FAILED
                    |
                    +--lease expired--> eligible for reclaim and verification
~~~

A worker must receive a **unique lease token** on each claim. When heartbeating or marking `DONE`, update only if the token still matches; stale worker callbacks must never overwrite work now owned by another instance.

PostgreSQL batch-claim example:

~~~sql
WITH candidates AS (
    SELECT task_id
      FROM fulfillment_task
     WHERE (status = 'READY' AND next_attempt_at <= now())
        OR (status = 'RUNNING' AND lease_until < now())
     ORDER BY next_attempt_at, updated_at
     FOR UPDATE SKIP LOCKED
     LIMIT 50
)
UPDATE fulfillment_task t
   SET status = 'RUNNING',
       lease_owner = :claim_token,
       lease_until = now() + interval '60 seconds',
       attempts = attempts + 1,
       updated_at = now()
  FROM candidates c
 WHERE t.task_id = c.task_id
RETURNING t.*;
~~~

On completion:

~~~sql
UPDATE fulfillment_task
   SET status = 'DONE',
       lease_owner = NULL,
       lease_until = NULL,
       updated_at = now()
 WHERE task_id = :task_id
   AND status = 'RUNNING'
   AND lease_owner = :claim_token;
~~~

If affected rows equal 0, the worker **lost ownership** and must log a concurrency error. This technique is commonly called database-level **fencing**. It blocks stale DB updates yet **does not automatically prevent side effects in external systems**; external services need idempotency keys, status lookup by operation ID, or appropriate compensating workflows.

For long-running jobs, send token-checked lease renewals via heartbeat; leases must outlast normal processing duration while staying short enough to detect dead workers. Use the database clock for time comparisons; avoid relying on skewed per-instance clocks.

### 8.2. Safe recovery

Suppose the shipping task for order `O-104` loses its lease:

1. Reconcile the task: read `source_event_id`, `order_id`, attempt count, and carrier call history.
2. Query the shipping carrier using the **idempotency key** or request ID already used to see whether a shipment was created.
3. If already created, update the task to `DONE` or the next real state; do not call creation again.
4. If verified not created and within retry limits, return the task to `READY` with backoff and a fresh token.
5. If the external outcome is indeterminate, mark `NEEDS_REVIEW` in the orchestration system (extending the schema accordingly if used); avoid blind retries.

Business state can change during retries. For example, a cancelled order must not proceed to create a shipment merely because an old event was redelivered. Workers must **check current business preconditions**, not blindly trust stale payloads.

## 9. Reconciler in Spring Boot: Scan, Classify, Repair with Control

Reconciliation can run on a schedule via Spring Scheduling. Example:

~~~java
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableScheduling
public class ReconciliationSchedulingConfig {
}
~~~

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ReliabilityReconciler {
    private final ReconciliationService service;

    public ReliabilityReconciler(ReconciliationService service) {
        this.service = service;
    }

    @Scheduled(fixedDelayString = "${reconciliation.interval-ms:60000}")
    public void reconcile() {
        // Each method runs in small batches and small transactions.
        // ReconciliationService is implemented by the application.
        service.inspectOutboxStale();
        service.inspectUnmatchedBusinessFacts();
        service.inspectExpiredTaskLeases();
        service.inspectDeadLetters();
    }
}
~~~

`fixedDelay` measures the wait from completion of the prior run **on that instance**; if multiple replicas run the scheduler concurrently, scans can overlap. To prevent duplicate repairs, use **leader election**, leased distributed locks, or ensure every repair action is **idempotent and DB-claimed**. Scanning may run concurrently; state-mutating repairs must withstand concurrency.

Never lump millions of records into one huge transaction. Instead:

- Scan in batches with watermarks using indexes on status/timestamps.
- Separate **detector**, **classifier**, and **repair executor**.
- Persist findings by stable **fingerprint** so alerts do not reopen every minute.
- Record `first_seen_at`, `last_seen_at`, `severity`, `decision`, `resolved_at`, and audit evidence.
- Cap retry/redrive budgets per minute and per service; do not amplify broker/DB incidents during overload.
- Enforce `max_attempts`, business deadlines, and a manual intervention path for indeterminate outcomes.

### Repair mechanisms by discrepancy type

| Finding | First action | Condition for auto-repair | When human review is needed |
| --- | --- | --- | --- |
| Overdue `PENDING` outbox | Check dispatcher and retry schedule. | Due, within attempt cap, valid topology. | Repeated publish NACK/returns, inconsistent source data. |
| Expired lease on `SENDING` outbox | Verify ownership; allow reclaim. | Stable `eventId` and idempotent consumer. | Publish triggers non-idempotent side effects. |
| Source `PAID` missing outbox | Inspect transition history and event ID. | Recoverable with confirmed business operation ID. | Original ID untraceable or complex state changes occurred. |
| Source has event, target lacks task | Check grace period, backlog, DLQ, and inbox. | Safe replay path exists using same `eventId`. | Target has side effects lacking idempotency checks. |
| Expired lease on `RUNNING` task | Inspect external side effects. | Proven not executed or idempotency key supported. | Ambiguous external outcome. |
| Message in DLQ | Classify error/version/schema. | Root cause fixed, bounded redrive, and dedup active. | Poison messages, data corruption, or duplication risk. |

## 10. RabbitMQ Observability: What to Measure?

RabbitMQ management metrics supply vital signals such as queue depth, publish/consume/ACK rates, consumer count, unacked messages, and connection health. Yet those are **infrastructure metrics**, not substitutes for business completion criteria.

| Metric | Accurate interpretation | When to alert |
| --- | --- | --- |
| `outbox_pending_age_seconds` | Age of oldest unpublished event. | Exceeds publish SLA. |
| `outbox_sending_lease_expired_total` | Events abandoned mid-send. | Spikes abnormally or same rows reclaim repeatedly. |
| `publisher_confirm_nack_total` | Broker refused to confirm publish. | Consecutive NACKs or rising rate. |
| `publisher_return_total` | Unroutable publish under mandatory/returns. | Usually investigate immediately as topology may be broken. |
| `queue_ready` / `queue_unacked` | Backlog and deliveries awaiting ACK. | Sustained growth outpacing processing capacity. |
| `dlq_messages` / `dlq_oldest_age` | Unresolved errors. | High-priority messages stuck past threshold. |
| `business_missing_task_total` | Source facts without target outcome past grace period. | Exceeds business threshold or spikes in bursts. |
| `task_lease_expired_total` | Tasks losing worker heartbeat/ownership. | Rising or lingering unrecovered. |
| `business_completion_latency_seconds` | Time from source commit to business outcome. | P95/P99 exceeds SLA, even when queues look empty. |
| `reconciliation_unresolved_age_seconds` | How long discrepancies remain unresolved. | Persists across multiple scan cycles. |

**Never label metrics with `eventId` or `orderId`** due to extreme cardinality. Keep those IDs in logs/traces/audit stores, while metrics use bounded labels like event type, service, error reason, and priority.

Emit structured logs correlated across the chain:

~~~json
{
  "eventId": "e1111111-1111-4111-8111-111111111111",
  "orderId": "o-example",
  "eventType": "order.paid",
  "stage": "FULFILLMENT_TASK",
  "taskStatus": "RUNNING",
  "attempt": 3,
  "leaseExpired": true,
  "reconciliationDecision": "VERIFY_EXTERNAL_SIDE_EFFECT"
}
~~~

This is an example log; do not use the illustrative `orderId` above as a real UUID in code. Filter sensitive fields from payloads, restrict access, and follow system log/audit retention policies.

## 11. Dead-Lettering, Retries, and Redrive Without Loops

When a listener throws an error, Spring AMQP may requeue depending on container defaults. If a message fails deterministically, immediate requeue creates a **poison loop**. To handle errors with control:

1. Classify **transient** errors (busy DB, network timeouts) vs. **permanent** errors (broken schema, missing required fields).
2. Apply **bounded** retries with proper backoff. Past the threshold, reject without requeue so the broker routes to **DLX/DLQ** if configured.
3. For DLQ entries, inspect `eventId`, error type, and current business state; never assume a DLQ always holds an untouched message.
4. Once the root cause is fixed, perform a **controlled redrive** to a valid exchange/routing key, keeping the **original business event ID** so consumers deduplicate.
5. Record `redrive_attempt`, triggering operator/process, reason, and outcome; pause bulk redrives if failure rates spike.

Note: the `x-death` header helps track dead-letter cycles, yet is not a complete counter of every requeue type; applications need explicit attempt tracking. On replay, do not blindly preserve every stale header/TTL from the old message, or it could immediately fall back into the DLQ.

**Replaying a message** and **re-running a business task** are two different actions. If the inbox already recorded `eventId` and a task is stuck `RUNNING`, republishing the same `eventId` will simply be skipped by the inbox; the right action is recovering the **task**, not forging a new event ID to bypass dedup.

## 12. Example Reconciling a Logically Real Incident

Walk through this illustrative timeline:

~~~text
09:00:00  Order O-105 transitions to PAID, outbox E-105 committed.
09:00:01  Publisher sends E-105; broker confirms ACK.
09:00:02  Listener receives E-105, writes inbox and creates task T-105.
09:00:03  Listener ACKs successfully.
09:00:04  Worker claims T-105, status RUNNING, 60-second lease.
09:00:05  Worker sends create-shipment command to carrier partner.
09:00:06  Partner creates shipment, then worker is killed before saving DONE.
09:01:05  Lease on T-105 expires.
09:02:00  Reconciler detects RUNNING past lease.
~~~

At 09:02, you observe **outbox = PUBLISHED**, **inbox recorded the event**, **RabbitMQ queue depth = 0**, yet **task is still RUNNING**. That is why reconciliation must inspect the business outcome.

If the reconciler blindly issues a new create-shipment call, it could create a duplicate shipment. The proper approach is querying the partner using task `T-105`'s **idempotency key**:

- Partner replies "shipment already created": save shipment ID and mark task complete.
- Partner confirms not created: re-execute using the **same idempotency key**.
- Partner outcome unknown or lookup unsupported: route to manual verification/hold per risk level.

No RabbitMQ transaction or publisher confirm can replace this verification step.

## 13. Integration Testing and Recovery Drill Checklist

Scenarios to test against a real RabbitMQ and database in a test environment:

| Fault-injection scenario | What to observe | Expected safe outcome |
| --- | --- | --- |
| Kill Order Service after DB commit, before publish | Outbox remains `PENDING`. | Dispatcher restarts and emits same `eventId`. |
| Broker accepts publish, producer dies before updating outbox | Outbox not `PUBLISHED`; may republish. | Inbox blocks duplicate task creation. |
| Wrong routing key, no binding | Publisher return (with mandatory on), consumer receives nothing. | Outbox not marked routable-published; alert triggers. |
| Kill consumer after DB commit, before ACK | Message redelivered. | Unique inbox prevents duplicate task creation. |
| Listener fails on bad payload | Bounded retries then DLQ. | No hot loop; diagnostic trail preserved. |
| Kill task worker after side effect, before `DONE` | Task lease expires. | Reconciler verifies external outcome before retrying. |
| Run multiple dispatcher/reconciler instances | Instances contend for same records. | Claim tokens, conditional updates, and idempotency prevent overwrites. |
| Target service offline longer than grace period | Temporary missing tasks, backlog. | Classified accurately as slow/unavailable; avoids infinite duplicate emits. |
| Replay old DLQ messages after schema change | Old payload incompatible. | Versioning/migration handled; redrive only after testing. |

In tests, measure both **how many times a duplicate event ID was received** and **how many real side effects were created**. The goal is one valid side effect per business operation, even when message deliveries occur multiple times. Never claim "exactly-once delivery" simply because an integration test happened not to observe duplicates.

## 14. Hands-On Exercise

**Context:** A system has Order Service emitting `order.paid`, Fulfillment Service creating shipping tasks, and a worker calling an external partner. Illustrative SLAs: events must reach the target service within 2 minutes; tasks must finish within 15 minutes.

**Requirements:**

1. Create `orders` and `outbox_events` tables; mark an order `PAID` and insert the outbox event in one transaction.
2. Write a dispatcher using `RabbitTemplate`, publisher confirms, publisher returns, and `CorrelationData(eventId)`. Mark `PUBLISHED` only when confirm/routing checks pass; test shutting down between publish and state update.
3. Create inbox and task tables in Fulfillment Service. `@RabbitListener` must handle duplicate `eventId` values without creating two tasks.
4. Add a worker with `lease_owner`, `lease_until`, `attempts`, and `next_attempt_at`; ensure two workers cannot both confirm the outcome of the same task in the database.
5. Build a scheduled reconciler scanning overdue outbox rows, missing tasks past grace period, expired leases, and DLQ entries. Each finding needs a **code**, **evidence**, and **recovery decision**.
6. Simulate lost confirms, consumer crashes before ACK, and worker crashes after external side effects. Prove the system recovers without duplicate side effects.
7. Build a dashboard for outbox age, end-to-end completion latency, overdue task leases, DLQ depth, and open reconciliation findings; distinguish infrastructure metrics from business metrics.

### Self-Check Questions

**Question 1.** The RabbitMQ queue is empty and the publisher received confirm ACK. Can you declare all `PAID` orders shipped?

**Answer:** No. An empty queue only reflects current queue state; confirms only cover publishing. You must reconcile source `PAID` orders against task/shipping outcomes in Fulfillment Service.

**Question 2.** An outbox event is `SENDING` and its lease expired. Should you generate a new `eventId` before republishing?

**Answer:** No. The prior publish may have succeeded. Keep the original `eventId` and rely on consumer idempotency to suppress duplicate effects.

**Question 3.** The inbox already contains `eventId` so the listener skips redelivered messages, yet the task is not `DONE`. Should you delete the inbox row to let the listener recreate a task?

**Answer:** Not automatically. The inbox indicates the event was received and persisted; the task has its own lifecycle. Reconcile and recover that task—checking external side effects—rather than breaking the dedup barrier.

**Question 4.** Does an expired task lease prove the old worker never sent data to the external system?

**Answer:** No. The worker may have called the external system successfully and died before recording completion. Verify the outcome using the business operation ID or idempotency key before retrying.

## 15. Key Takeaways

In **Spring AMQP and RabbitMQ** systems, end-to-end reliability requires that **source** data, **outbox/publish** trails, **inbox/consumer** records, **business task** states, and **retry/DLQ** cases can all be reconciled against one another. **Publisher confirms**, **publisher returns**, **consumer ACKs**, and **business completion** are forms of evidence at **different layers**. Combine **transactional outbox**, **idempotent inbox**, **leases and fencing**, **scheduled reconciliation**, metrics/alerts, and controlled recovery workflows to detect, investigate, and repair abandoned tasks.

### References

- [Spring AMQP Reference – Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html).
- [Spring AMQP Reference – Resilience, recovering from errors and broker failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html).
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).
