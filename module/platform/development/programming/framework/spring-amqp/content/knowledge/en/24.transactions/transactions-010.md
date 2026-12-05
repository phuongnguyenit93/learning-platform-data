# Performance Overhead and the Outbox Alternative

An application using **Spring AMQP** often has to do two related things: store business data in a database and emit an event to **RabbitMQ** via `RabbitTemplate` for other `@RabbitListener`s to process asynchronously. For example, when an order is created successfully, the system writes the order to the database and publishes `OrderCreated` so billing, inventory, and email services all receive the update.

At first glance, enabling transactions for both the database and RabbitMQ looks enough to guarantee *either both succeed or both fail*. However, **a RabbitMQ channel transaction is not a distributed XA transaction with the database**, and committing per message carries significant overhead. The **transactional outbox** is an alternative design when the real goal is: *never lose the event corresponding to committed business data*.

This lesson is part of the **Transactions** chapter of the **SPRING_AMQP** module. We will compare the costs of transactions, publisher confirms, and Spring transaction synchronization, then implement an outbox with SQL, `@Transactional`, `RabbitTemplate`, confirms/returns, retries, idempotency, and operational observability. The examples focus on system safety under failures, not merely happy-path execution.

## 1. Three Different Guarantees Often Confused

Before picking a mechanism, separate three questions:

1. **Did RabbitMQ accept the publish?** The broker can confirm publishes via **publisher confirms**. For unroutable messages, combine `mandatory` with **publisher returns**.
2. **Did the database change commit?** A database transaction guarantees atomicity for SQL operations within the *same* database and transaction.
3. **Did the consumer execute the business effect?** A publisher confirm does not prove a consumer received, processed, or ACKed the message. The consumer needs its own processing logic, typically with redelivery and idempotency.

Example:

~~~text
1. DB commit: order #123 was created.
2. RabbitMQ has not received OrderCreated(#123).
3. API returns success to the customer.

=> DB state is valid, yet downstream services know nothing about the event.
~~~

Conversely, if RabbitMQ already received the event while the DB transaction rolled back, downstream services may be notified about an order that does not exist. These two failure directions are the root of the **dual write** problem.

## 2. What Overhead Do RabbitMQ Channel Transactions Have?

AMQP 0-9-1 supports `tx.select`, `tx.commit`, and `tx.rollback` on a **channel**. In Spring AMQP, `RabbitTemplate` exposes `channelTransacted` to use channel transactions when sending messages; listener containers can also be configured with channel transactions.

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitTransactionConfiguration {
    @Bean
    RabbitTemplate transactedRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
~~~

If there is no outer Spring transaction, `RabbitTemplate` may open a local AMQP transaction for its operation. If a Spring transaction is active, committing or rolling back on the AMQP channel can be synchronized with that transaction. **This synchronization does not turn two resources into a single shared atomic transaction**.

### 2.1. Command and Network Round-Trip Overhead

For a synchronous producer, one transaction cycle typically requires the broker to process `tx.commit` and reply; the application must wait to learn the outcome. Committing after *every* publish repeats round-trip latency and broker processing many times. By contrast, publisher confirms let you send **multiple messages awaiting confirmation simultaneously**, then process broker ACKs/NACKs via correlation data. This generally yields better throughput than per-message transaction commits.

| Cost / Property | Channel Transaction | Publisher Confirms |
|---|---|---|
| Mechanism | `tx.select` + publish + `tx.commit`/`tx.rollback` | Publish + broker sends confirm ACK/NACK |
| Must the application wait for the outcome? | Typically waits for commit result | Can track asynchronously, keeping many publishes in flight |
| Overhead with one commit per message | High; extra round-trips / transaction coordination | Usually lower when pipelining many messages |
| Can multiple publishes be batched to reduce overhead? | Yes, though it widens the transaction scope and does not remove the commit wait | Yes, tracking multiple correlation data instances |
| Detects messages *not routed to any queue*? | Not from transactions alone | Requires `mandatory=true` + publisher returns |
| Makes DB + RabbitMQ commit atomically? | **No** | **No** |
| Usable on the same channel as the other mechanism? | **No**: a channel in transaction mode cannot use publisher confirms | **No**: a channel in confirm mode cannot use transactions |

Never quote a universal TPS/latency figure: overhead varies with RTT, queue type, message persistence, number of bindings/queues, broker load, payload size, and commit frequency. Measure on realistic workloads or a production-like model.

### 2.2. Transaction Size, ACKs, and Latency

Larger transactions reduce the number of `tx.commit` round-trips, but increase the number of messages remaining uncommitted or needing reprocessing when an error happens. On consumers, SMLC has `batchSize` affecting ACK/transaction batching when configured accordingly; DMLC has no `batchSize`-based transaction batching. Never treat batch acknowledgment settings as evidence of a **shared transaction with the database**.

Beyond direct overhead, synchronous transactions can make threads calling `RabbitTemplate` block waiting on the broker. During broker issues or slow networks, API/request threads, connection pools, and outer DB transactions can be held longer. Calling RabbitMQ directly inside a SQL transaction holds DB locks even longer.

### 2.3. Semantic Limitations

- `tx.rollback` applies only to AMQP channel operations within the transaction scope; it **does not undo committed SQL**, HTTP calls, or sent emails.
- RabbitMQ transactions do not provide atomic XA/two-phase commit across databases and the broker.
- Connections can drop after the broker processed commit yet before the client receives the reply. The client cannot always conclude "not published" solely from a timeout or disconnect.
- RabbitMQ transactions must not be interpreted as offering full relational database ACID guarantees, especially when multiple queues, consumers, and external results are involved.

**Using channel transactions remains reasonable** when business logic only needs to group AMQP operations on the same channel, traffic is modest, and you understand rollback/redelivery behavior. They do not solve **DB + RabbitMQ** consistency.

## 3. `@Transactional` Plus `channelTransacted` Still Has a Failure Window

Consider:

~~~java
@Transactional
public void createOrder(CreateOrderRequest request) {
    Order order = orderRepository.save(toOrder(request));
    rabbitTemplate.convertAndSend(
            "orders.events.x", "orders.created",
            new OrderCreated(order.getId()));
}
~~~

Suppose `RabbitTemplate` has `channelTransacted=true` and participates in a Spring transaction backed by a database transaction manager. Spring AMQP typically synchronizes the AMQP transaction with the Spring transaction using **best efforts one-phase commit**: the database commits first, followed by committing the associated AMQP resource. This is not an atomic distributed transaction.

~~~mermaid
sequenceDiagram
    participant A as OrderService
    participant D as Database
    participant R as RabbitMQ
    A->>D: INSERT orders
    A->>R: publish OrderCreated (AMQP tx)
    A->>D: COMMIT DB
    D-->>A: Success
    A->>R: COMMIT AMQP
    alt Rabbit commit succeeds
        R-->>A: Commit OK
    else Rabbit commit fails or outcome unknown
        R--xA: Error / connection lost
        Note over A,D: DB committed, cannot roll back
    end
~~~

**Core failure window:** the database commit succeeds while the RabbitMQ commit fails or yields an indeterminate outcome. The order exists, whereas the event may be lost or its arrival at the broker unknown. Reversing publish/commit order merely creates the opposite window: the broker receives the event while the DB rolls back.

This is also why dual writes cannot be solved simply by putting `@Transactional` on a method containing both SQL operations and `RabbitTemplate.convertAndSend`. `@Transactional` by default drives the chosen transaction manager, and each resource has its own commit rules.

## 4. When Only Reliable Publishing Is Needed: Publisher Confirms

If there is no requirement to update a database and publish an event in **one business step**, publisher confirms are usually a lighter choice than AMQP channel transactions.

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public void publish(RabbitTemplate template, byte[] body) throws Exception {
    CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());
    template.convertAndSend(
            "orders.events.x", "orders.created", body, correlation);

    CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);

    if (!confirm.isAck() || correlation.getReturned() != null) {
        throw new IllegalStateException("Publish was not confirmed/routed");
    }
}
~~~

This example uses `byte[]` to illustrate the API; real applications can set content type, message ID, and persistent delivery mode via a message converter/post-processor. The receiving side needs durable queues, valid exchanges/bindings, and a sound ACK strategy.

**Broker ACK does not mean consumer processed.** Even after a successful confirm, a consumer can die before ACKing and RabbitMQ will redeliver the message. End-to-end designs typically accept **at-least-once** delivery and deduplicate using event IDs. Nor do publisher confirms **persist the pending record** if the process stops before calling publish or after the database committed without emitting the message. That is what an outbox solves.

## 5. What Does a Transactional Outbox Solve?

A **transactional outbox** persists **the business change and a pending event record** within **the same database transaction**. A separate component called a *relay* or *publisher worker* reads the outbox, sends messages through RabbitMQ, waits for confirm/return, and only then marks them published.

~~~mermaid
flowchart LR
    API["API / command"] --> TX["Database transaction"]
    TX --> ORD["orders table"]
    TX --> OUT["outbox_event table"]
    OUT --> REL["Outbox relay"]
    REL --> RT["RabbitTemplate + confirms/returns"]
    RT --> EX["RabbitMQ exchange"]
    EX --> Q["Durable queue"]
    Q --> CON["@RabbitListener"]
    CON --> INB["Inbox / idempotency key"]
    RT -->|"ACK + no return"| SENT["Mark SENT"]
    RT -->|"NACK, return, timeout"| RETRY["Retry later, keep outbox"]
~~~

With this pattern, DB state and publish intent are created together. If the SQL transaction rolls back, **both the order and the outbox row vanish**; if it commits, **both exist durably**. When RabbitMQ is temporarily down, the outbox row stays in the database and can be resent.

In return, the system accepts **eventual consistency**: after the API returns success, there may be a delay before downstream receives the event. The relay must be monitored, and consumers must handle duplicate messages.

### Defining the Guarantee

An outbox provides the foundation for **at-least-once publishing** when the database and relay operate properly, with retry policies, valid broker permissions, and no premature deletion of unsent events. **It does not guarantee exactly-once delivery**: an event can be published more than once. Uniqueness of *business effects* comes from consumer-side idempotency/transactions, not from the publisher attempting to send only once.

## 6. Designing the Outbox Table

PostgreSQL example:

~~~sql
CREATE TABLE outbox_event (
    event_id        UUID PRIMARY KEY,
    aggregate_type  VARCHAR(80) NOT NULL,
    aggregate_id    VARCHAR(120) NOT NULL,
    event_type      VARCHAR(120) NOT NULL,
    payload_json    JSONB NOT NULL,
    status          VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempts        INTEGER NOT NULL DEFAULT 0,
    locked_until    TIMESTAMPTZ,
    claimed_by      VARCHAR(100),
    published_at    TIMESTAMPTZ,
    CONSTRAINT outbox_status_check
        CHECK (status IN ('PENDING', 'CLAIMED', 'SENT'))
);

CREATE INDEX outbox_due_idx
    ON outbox_event (status, next_attempt_at, created_at);

CREATE INDEX outbox_aggregate_idx
    ON outbox_event (aggregate_type, aggregate_id, created_at);
~~~

Each column serves a clear responsibility:

| Column | Purpose |
|---|---|
| `event_id` | Immutable ID for correlation, auditing, and consumer deduplication |
| `aggregate_type` + `aggregate_id` | Identifies which entity owns the event; supports per-aggregate ordering rules |
| `event_type` + `payload_json` | Published data contract; requires schema version management |
| `status` | `PENDING`: unsent; `CLAIMED`: worker holds lease; `SENT`: valid confirm received |
| `next_attempt_at` + `attempts` | Drives backoff retries; prevents unbounded tight-loop sending |
| `claimed_by` + `locked_until` | Prevents multiple relays from processing one row simultaneously; lease expires for recovery if a worker dies |
| `created_at` + `published_at` | Measures commit-to-publish lag, aiding observability and retention cleanup |

`payload_json` should hold **everything downstream needs**, while weighing sensitive data and message size. You can add `schema_version`, `trace_id`, or `tenant_id` if business rules require. Never mutate event contents after the DB commits; if data changes, emit a new event.

## 7. Writing Business Data and Outbox in One SQL Transaction

The crux of the outbox pattern is **never calling RabbitMQ inside this transaction**. The transaction writes only to **one database**:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;

    public OrderApplicationService(
            OrderRepository orderRepository,
            OutboxRepository outboxRepository) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public UUID createOrder(CreateOrderRequest request) {
        UUID orderId = UUID.randomUUID();
        orderRepository.insert(orderId, request);  // Same DataSource/DB.

        UUID eventId = UUID.randomUUID();
        String payload = """
            {"eventId":"%s","orderId":"%s","type":"OrderCreated"}
            """.formatted(eventId, orderId);

        outboxRepository.insertPending(
                eventId, "Order", orderId.toString(),
                "OrderCreated", payload);

        return orderId; // Commit SQL after method finishes successfully.
    }
}
~~~

`OrderRepository` and `OutboxRepository` are illustrative interfaces for SQL operations; their implementations must use **the same database transaction** (same transaction manager/DataSource). If they accidentally touch two independent databases, the atomicity guarantee above no longer holds.

For production data, use the application's JSON serializer instead of manual string formatting, include schema versions, and ensure proper escaping. `@Transactional` does not promise publishing has happened; the API only guarantees the order and the outbox row committed together.

## 8. Relay Publishing the Outbox via RabbitTemplate

### 8.1. Claiming a Batch of Rows in a Short Transaction

When running multiple relay workers, do not let all of them read and send the same row. With PostgreSQL, claim a batch using `FOR UPDATE SKIP LOCKED` in **a short transaction**:

~~~sql
WITH due AS (
    SELECT event_id
    FROM outbox_event
    WHERE (status = 'PENDING' AND next_attempt_at <= now())
       OR (status = 'CLAIMED' AND locked_until < now())
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE outbox_event AS o
SET status = 'CLAIMED',
    claimed_by = :worker_id,
    locked_until = now() + interval '60 seconds',
    attempts = o.attempts + 1
FROM due
WHERE o.event_id = due.event_id
RETURNING o.*;
~~~

After **committing the claim transaction**, the relay sends messages to RabbitMQ outside any DB transaction; never hold row locks across network waits. If a worker dies, `locked_until` expires and another worker can reclaim the row. Note: if publish duration exceeds the lease, two workers can still emit the same event. Leases reduce contention—they **do not eliminate duplicates**.

`FOR UPDATE SKIP LOCKED` is PostgreSQL syntax; for MySQL or other databases, adjust the SQL and verify isolation levels. When per-aggregate event order must be preserved, `SKIP LOCKED` across multiple workers can **reorder publishes**; design partitioning/sequencing and constrain concurrency per aggregate.

### 8.2. Sending, Waiting for Confirm/Return, Marking SENT

Producer configuration:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Code snippet illustrating operations for **one claimed outbox row**:

~~~java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OutboxPublisher {
    private final RabbitTemplate template;
    private final OutboxRepository repository;

    public OutboxPublisher(
            RabbitTemplate template, OutboxRepository repository) {
        this.template = template;
        this.repository = repository;
    }

    public void publishClaimed(OutboxEvent event, String workerId) {
        try {
            MessageProperties properties = new MessageProperties();
            properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
            properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            properties.setMessageId(event.eventId().toString());
            properties.setHeader("eventId", event.eventId().toString());
            properties.setHeader("eventType", event.eventType());

            Message message = new Message(
                    event.payloadJson().getBytes(java.nio.charset.StandardCharsets.UTF_8),
                    properties);

            CorrelationData correlation =
                    new CorrelationData(event.eventId().toString());
            template.send(
                    "orders.events.x",
                    "orders.created",
                    message,
                    correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(10, TimeUnit.SECONDS);

            // RabbitMQ can still ACK an unroutable publish!
            if (!confirm.isAck() || correlation.getReturned() != null) {
                throw new IllegalStateException(
                        "Broker NACK or unroutable message");
            }

            // Separate SQL update, conditional on worker still owning the claim.
            repository.markSentIfClaimed(
                    event.eventId(), workerId);

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            repository.scheduleRetryIfClaimed(
                    event.eventId(), workerId, "interrupted");
        } catch (Exception ex) {
            repository.scheduleRetryIfClaimed(
                    event.eventId(), workerId, ex.getClass().getSimpleName());
        }
    }
}
~~~

Assume `OutboxEvent` exposes `eventId()`, `eventType()`, and `payloadJson()`; the repository provides the two conditional update methods. This example focuses on operation ordering and error handling, while scheduling/claiming belongs in a separate worker (e.g., `@Scheduled`) so polling cadence is easy to tune.

**Repository requirements:**

- `markSentIfClaimed(id, workerId)` transitions to `SENT` only if the row is still `CLAIMED` and `claimed_by` matches the worker, while recording `published_at`.
- `scheduleRetryIfClaimed` resets to `PENDING`, computes `next_attempt_at` with jittered exponential backoff, and saves error details; if the DB update fails, the lease expires naturally so another worker can retry.
- Never delete an outbox row before receiving a valid confirm. If the broker ACK arrives yet the `markSent` SQL fails, the event will be **republished**, so consumers need deduplication.
- Without returns + mandatory configured, a message **with no binding to any queue** can still receive a broker confirm ACK. Deciding `SENT` solely from confirms skips routing verification.

These sample classes form parts of a Spring Boot design; the application must supply the schema, repository, and concrete executor/scheduler setup. **Do not enable `channelTransacted` on a publisher channel using publisher confirms**.

### 8.3. Retries, Limits, and Quarantine

If the broker stops working, the outbox buffers events instead of forcing order-creation requests to wait on the broker. The relay needs backoff and attempt limits per operational policy; after repeated failures, transition to a `FAILED` state or equivalent error control and alert. If adding `FAILED`, update the schema check constraint accordingly.

On the receiving side, the consumer can also fail due to data errors. There, use bounded retries and a dead-letter/quarantine queue. **Outbox retries on the publisher and DLQ retries on the consumer are two distinct lifecycles**; a broker-confirmed message does not imply the consumer ACKed it.

## 9. Why Does an Outbox Still Need an Idempotent Consumer?

These scenarios are very common:

1. The broker receives the event, but the connection drops before the relay sees the confirm. The relay retries after a timeout.
2. The broker confirm succeeds, but the database fails to record `SENT`. The relay resends once the lease expires.
3. The broker delivers the message to a consumer; the consumer commits its DB update successfully, then dies before ACKing. RabbitMQ redelivers after the connection closes.

Therefore, **`eventId`** must stay identical on every resend of the same event. The consumer records "already processed this event ID" in **the same database transaction** as the business effect:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class OrderCreatedConsumer {
    private final ProcessedEventRepository inbox;
    private final InvoiceRepository invoices;

    public OrderCreatedConsumer(
            ProcessedEventRepository inbox, InvoiceRepository invoices) {
        this.inbox = inbox;
        this.invoices = invoices;
    }

    @Transactional
    @RabbitListener(queues = "invoices.orders-created.q")
    public void onEvent(OrderCreated event) {
        // INSERT ... ON CONFLICT DO NOTHING; returns false if event already handled.
        if (!inbox.insertIfAbsent("invoice-service", event.eventId())) {
            return;
        }
        invoices.createForOrder(event.orderId());
    }
}
~~~

This example assumes a JSON converter deserializes the body into `OrderCreated` and the container defaults to `AUTO` acknowledgment. In the standard setup, Spring completes the method's DB transaction before the listener adapter marks processing complete. If the DB rolls back, the exception must keep propagating out of the method so the broker handles NACK/retry per configuration.

To prevent race conditions, `insertIfAbsent` relies on a **unique constraint** on `processed_event`; writing the invoice and inserting into the inbox must share **the same DB transaction**. If calling an external API is required, pass `eventId` as an idempotency key if the API supports it, or design another outbox for that side effect. DB-only deduplication does not automatically guarantee an HTTP call never repeats.

## 10. Failure Matrix: What Is Guaranteed?

| Failure Timing | Channel Transaction Paired with DB | Transactional Outbox |
|---|---|---|
| Failure before DB commit | Can roll back SQL; still depends on publish/AMQP tx state | Rolls back both order and outbox row |
| DB committed, RabbitMQ has not received event | Risk of losing the event if AMQP commit fails | Outbox remains; relay will attempt publishing |
| RabbitMQ unreachable for several minutes | Request threads may block or fail if publishing inline | API can still commit DB; outbox backlog grows and relay retries later |
| Broker ACKs publish, SQL mark-sent fails | No durable outbox record for controlled replay | May duplicate publish; stable `eventId` enables deduplication |
| Message has no target queue | Standalone transaction/confirm does not verify routing | Mandatory returns detect it; not marked `SENT` |
| Consumer dies after DB commit but before ACK | Redelivery still possible | Redelivery still possible; inbox/idempotency handles it |
| Relay process dies between claim and publish | No relay mechanism in direct-send model | Lease expires; another worker continues |
| Multiple events for the same aggregate | Depends on publish and commit order | Must design ordering; multiple workers can reorder |

An outbox does not make failures disappear. It **turns a hard-to-recover data-loss window into a durable queue inside the database**, where it can be retried, monitored, and investigated. In exchange, it introduces database cost and asynchronous lag.

## 11. Comparing Performance and Operational Overhead

| Criterion | AMQP Transaction + Direct Publish | Direct Publisher Confirms | Transactional Outbox + Confirms |
|---|---|---|---|
| Request-path overhead | May wait for RabbitMQ transaction commit | May wait for confirm, depending on sync/async | Adds SQL INSERT into outbox in the same DB transaction |
| RabbitMQ overhead | `tx.select`/`tx.commit`, commit latency | Confirms across multiple in-flight publishes | Same confirm overhead as regular publisher, handled by relay |
| Database overhead | No extra tables required | No extra tables required | Adds outbox table, indexes, scan/claim, updates, archival cleanup |
| Time from DB commit to event | Near-instant when broker is healthy, with dual-write window | Near-instant when sent directly, still has dual-write window | Lag from polling/CDC and relay load |
| Broker outage during request | Can fail or slow down requests | Requires external storage for durable retries | Event is committed in DB, sent when broker recovers |
| Duplicate possibility | Yes | Yes | **Yes**; idempotent design is mandatory |
| DB + event guarantee | Not atomic across two resources | Not atomic across two resources | Atomic between DB state and **outbox row**; eventual publish is at-least-once |
| System complexity | Fewer components but subtle failure corners | Fewer components, requires confirm tracking | Requires relay, schema, retries, cleanup, metrics, and runbooks |

### Polling and CDC

There are two common ways to turn outbox rows into RabbitMQ messages:

- **Polling relay:** a worker periodically claims `PENDING` rows, publishes, waits for confirms, and marks `SENT`. Simple to build with Spring Boot/`@Scheduled` and `JdbcTemplate`/JPA, though it adds recurring queries and requires tuning indexes, batch sizes, intervals, and leases.
- **Change Data Capture (CDC):** a system tails the database change log and forwards events. It can reduce polling load and react quickly, yet adds infrastructure, connector configuration, offset/restart operations, and duplicate/ordering concerns. CDC must also preserve event IDs and ensure reliable publishing to RabbitMQ.

Choose polling when scale and latency permit and you want a simple implementation inside an existing Spring service. Consider CDC when event volume is high, polling strains the DB, or you are building a shared event stream for multiple services. **CDC does not turn the entire pipeline into exactly-once**.

### Reducing Outbox Overhead Under Growing Load

1. Claim in moderate batches, bounding concurrent events and in-flight confirms.
2. Index status/`next_attempt_at`; never full-scan the table or hold SQL transactions open while waiting on the broker.
3. Store right-sized payloads with explicit schemas; split or compress large payloads only if truly necessary.
4. Purge/partition `SENT` rows per approved retention; **never purge `PENDING` rows merely because they are old**.
5. Use jittered backoff so relays do not stampede the broker with a publish storm upon recovery.
6. Keep `eventId` immutable and trace logs/metrics across database, exchange, queue, and consumer.

## 12. Pre-Production Testing

| Scenario | How to Simulate | Expected Outcome |
|---|---|---|
| Business rollback | Throw exception before SQL commit | Neither order nor outbox row exists |
| DB commit succeeds | Create a valid order | Both order and `PENDING` event exist before relay runs |
| RabbitMQ temporarily down | Stop broker before relay runs | Row stays un-`SENT`; no event lost |
| Publish without binding | Intentionally configure wrong routing key | Publisher return fires; row is not marked `SENT` |
| Broker NACK | Simulate publish failure | Row retries with backoff; failure metric increments |
| Disconnect after publish | Disconnect client while awaiting confirm | Relay may resend; same `eventId`; consumer deduplicates |
| SQL error after confirm | Make `markSent` throw an error | Row is resent upon recovery; business effect executes only once |
| Worker dies after claim | Stop relay while row is `CLAIMED` | Lease expires; another worker claims it |
| Two relays contend for same row | Run parallel workers | Claim uses locks/leases; duplicates on lease expiry are tolerated |
| Consumer dies before ACK | Stop consumer after DB commit | RabbitMQ redelivers; inbox unique key blocks duplicate effect |
| Multiple events per aggregate | Publish with multiple workers and delays | Verify ordering; apply sequencing/partitioning if required |
| Sustained backlog | Stop relay then restart | Outbox lag drains without overwhelming broker; backlog alert fires |

Beyond functional tests, measure **API p50/p95/p99 latency**, database commit duration, publish/confirm round-trip time, broker throughput, `outbox pending count`, age of the oldest unpublished row, `publish lag = published_at - created_at`, retry rates, and consumer duplicate rates. Compare approaches under identical message size, queue type, prefetch, connection count, and database load; never compare TPS across mismatched environments.

## 13. Choosing a Solution by Problem

- **Only publishing messages, no shared business DB commit:** use `RabbitTemplate` with publisher confirms/returns, durable topology, and appropriate retries/idempotency. An outbox is not strictly needed.
- **Need local AMQP transactions on one channel, moderate throughput:** `channelTransacted` can fit, provided you accept commit latency and semantic limits.
- **Updating DB and requiring a corresponding event:** use a **transactional outbox** to commit business data and publish intent in the same SQL transaction; the relay handles delivery to RabbitMQ.
- **Consumer-to-database processing path:** handle duplicates via inbox/idempotency and finish the DB transaction before ACKing. An outbox helps when the consumer must also emit *downstream events* tied to the DB change it just wrote.
- **Strict per-entity ordering required:** add sequencing/partitioning and single-stream publishing rules per aggregate; neither an outbox nor multiple relays guarantee ordering on their own.

**Summary:** RabbitMQ transactions coordinate operations on an AMQP channel but incur commit overhead and cannot atomically merge with a database via `@Transactional` alone. Publisher confirms are cheaper for standalone publishes, yet leave the dual-write failure window open. A **transactional outbox** trades a DB table, a relay, and asynchronous lag for durable event state aligned with business commits. Pair publisher confirms + returns, bounded retries, backlog monitoring, and idempotent consumers so a Spring AMQP system recovers safely from disconnects, crashes, and redeliveries.
