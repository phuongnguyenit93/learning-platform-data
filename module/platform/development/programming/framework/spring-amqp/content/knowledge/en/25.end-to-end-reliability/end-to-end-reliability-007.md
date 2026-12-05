# Outbox Relay with Confirms and Uncertain Publish Status

> **Chapter:** End-to-End Reliability. **Scope:** in **SPRING_AMQP**, applications use `RabbitTemplate` to send messages into RabbitMQ via exchanges, routing keys, queues, and bindings; on the receiving side they use `@RabbitListener`. This lesson focuses on **transactional outbox relays**, **publisher confirms**, **mandatory returns**, **uncertain** publish outcomes on timeout/disconnect, retries, and idempotency.

## 1. Why Is an Outbox Relay Needed?

When creating an order, an application must both write to `orders` in the database and emit an `OrderCreated` event for downstream services to process asynchronously. These two operations belong to **two independent resource systems**. Simply placing `@Transactional` around a method that writes to the DB and sends via `RabbitTemplate` does not turn them into a single atomic transaction.

Error-prone example:

```java
@Transactional("dbTransactionManager")
public void createOrder(Order order) {
    orderRepository.save(order); // DB transaction
    rabbitTemplate.convertAndSend(
        "orders.events", "created", eventJson); // RabbitMQ
}
```

If RabbitMQ accepts the publish and then the database rolls back, consumers may receive an order that does not exist. If the database commits first and the process dies before publishing, the order exists without an event.

| Failure timing | Database | Event in RabbitMQ |
| --- | --- | --- |
| DB rolls back after publishing to broker | Order does not exist | May already have been accepted |
| DB commits then app crashes before publishing | Order exists | Not sent yet |
| Published to broker but confirm ACK is lost | Order exists | **Unknown** whether broker received it |
| Confirm ACK received but outbox DB result update fails | Order exists | Broker received it; relay may resend |

**Transactional outbox** puts both the business data and the event record into **the same DB transaction**. After commit, a separate **relay** reads outbox rows and publishes them to RabbitMQ. This eliminates the gap where "a business row committed without any record of needing to emit an event," though the relay must still handle cases where the publish outcome is lost.

```mermaid
flowchart LR
    API[Order API] --> T[DB transaction]
    T --> O[(orders)]
    T --> OUT[(outbox_events)]
    OUT --> R[Outbox relay]
    R -->|RabbitTemplate + confirm| EX[Exchange]
    EX -->|routing key + binding| Q[Queue]
    Q --> L["@RabbitListener"]
    L --> D[(processed_events / inbox)]
```

**Reliability goal:** committed events in the outbox remain available to resend; messages may be sent **at least once**; consumers use the event ID to prevent duplicate business effects. Never assume a publisher confirm means the consumer has finished processing.

## 2. Four Confirmation Points in the End-to-End Flow

| Milestone | Owning component | Observable evidence |
| --- | --- | --- |
| Business + outbox written atomically | Database | DB commit |
| Broker accepts responsibility for publish | RabbitMQ | **Publisher confirm ACK** |
| Message is routed | Exchange/binding/queue | No mandatory return, with topology honoring the contract |
| Consumer completes business effect | Consumer + database | Business DB commit and consumer ACK |

Distinguish clearly:

- **Publisher confirm (`basic.ack` on confirm channel):** broker confirms the publish from the producer. Spring AMQP correlates this result with the send's `CorrelationData`.
- **Consumer acknowledgement:** consumer confirms the *delivery* received from the queue after finishing processing. This is a different kind of ACK and cannot be inferred from a publisher confirm.
- **Mandatory return (`basic.return`):** broker can return an unroutable message. **Confirm ACK can still arrive after a return** because the exchange processed the publish even though no matching queue was found.

A confirm-ACKed message does not prove the listener ran, and if mandatory returns are ignored, the producer may mark a message successful when it hit an exchange with no matching binding.

## 3. Outbox Table: Must Be Able to Persist Uncertain State

The following example uses PostgreSQL. Each event has an immutable `event_id` across all retries, along with the routing key and payload defined when the event was created.

```sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);

CREATE TABLE outbox_events (
    event_id        UUID PRIMARY KEY,
    aggregate_id    UUID NOT NULL,
    event_type      VARCHAR(100) NOT NULL,
    exchange_name   VARCHAR(255) NOT NULL,
    routing_key     VARCHAR(255) NOT NULL,
    payload_json    TEXT NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_token     UUID,
    lease_until     TIMESTAMPTZ,
    last_error      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at    TIMESTAMPTZ,
    CONSTRAINT outbox_status_check CHECK (
        status IN ('PENDING', 'IN_FLIGHT', 'UNCERTAIN',
                   'PUBLISHED', 'BLOCKED')
    )
);

CREATE INDEX outbox_due_idx
  ON outbox_events (next_attempt_at, created_at)
  WHERE status IN ('PENDING', 'UNCERTAIN');

CREATE INDEX outbox_expired_lease_idx
  ON outbox_events (lease_until)
  WHERE status = 'IN_FLIGHT';
```

| `status` | Meaning | How to proceed |
| --- | --- | --- |
| `PENDING` | No successful confirm yet; awaiting initial send or retry after NACK | Claim when `next_attempt_at` is due |
| `IN_FLIGHT` | Worker claimed it; publish/confirm result not yet saved | Eligible for reclaim after `lease_until` |
| `UNCERTAIN` | Attempted publish but outcome lost/timed out; **broker may have received it** | Retry with same event ID and backoff |
| `PUBLISHED` | Saw confirm ACK, no return, and recorded outcome in DB | Do not retry |
| `BLOCKED` | Unroutable or configuration requires intervention | Fix topology then intentionally replay |

Never set `PUBLISHED` just because `convertAndSend` returned: that is not a broker confirm. Never set `NOT_PUBLISHED` on timeout: not receiving an ACK **does not prove** the broker never received the message. `UNCERTAIN` is a first-class operational state, not a minor log detail.

### Writing order + outbox in the same DB transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCreationService {
    private final JdbcTemplate jdbc;

    OrderCreationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(transactionManager = "dbTransactionManager")
    public UUID create(UUID orderId, String eventJson) {
        UUID eventId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO orders (order_id, status) VALUES (?, ?)",
            orderId, "CREATED");
        jdbc.update("""
            INSERT INTO outbox_events
              (event_id, aggregate_id, event_type,
               exchange_name, routing_key, payload_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            eventId, orderId, "OrderCreated",
            "orders.events", "created", eventJson);
        return eventId;
    }
}
```

Here `dbTransactionManager` must manage the exact `DataSource` used by `JdbcTemplate`, and the method must be called through a Spring transaction proxy. Publishing is left to the relay **after the DB commits**. If inserting the order or outbox row fails, the transaction rolls back both. If the process crashes after DB commit, the event still exists for the relay to send.

## 4. Claiming Rows and Bounding Ownership Across Multiple Relays

Multiple replicas can run the relay simultaneously. If all three `SELECT` `PENDING` rows and publish them, an event can be sent multiple times even without network errors. The relay must claim rows in a **short transaction** before publishing:

```sql
-- PostgreSQL; :token is a fresh UUID per claim round.
-- :batch_size must be bounded.
WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE
      (status IN ('PENDING', 'UNCERTAIN')
       AND next_attempt_at <= now())
      OR
      (status = 'IN_FLIGHT' AND lease_until < now())
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE outbox_events AS o
SET status        = 'IN_FLIGHT',
    lease_token   = :token,
    lease_until   = now() + INTERVAL '30 seconds',
    attempt_count = o.attempt_count + 1
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.event_id, o.event_type, o.exchange_name,
          o.routing_key, o.payload_json, o.attempt_count;
```

Immediately after this statement, **commit the claim transaction**. Do not hold DB row locks while waiting on the network or confirms. `FOR UPDATE SKIP LOCKED` lets workers skip rows currently locked by another worker during the claim step.

A **lease** is a time-bounded guarantee: if a worker dies, expired `IN_FLIGHT` rows get reclaimed. However, the old worker may have already published before dying, so leases **do not** guarantee once-only publishing.

A **fencing token** prevents an old worker from overwriting the results of a newer claim round:

```sql
UPDATE outbox_events
SET status = 'PUBLISHED',
    published_at = now(),
    lease_token = NULL,
    lease_until = NULL,
    last_error = NULL
WHERE event_id = :event_id
  AND status = 'IN_FLIGHT'
  AND lease_token = :token;
```

If the update affects **0 rows**, the worker must treat itself as no longer owning the row and log for investigation; it must not overwrite another worker's state. The token only *fences database updates*; it cannot prevent two publishes that already reached the broker.

Choose a lease longer than the worst-case expected processing time, or renew leases during long confirm waits. With a batch of 20 messages waiting up to 10 seconds sequentially per message, total wait time can reach ~200 seconds: the 30-second lease in the SQL **is illustrative only** and insufficient for sequential waiting of that size. You must shrink the batch, increase/renew the lease, or switch to asynchronous confirms with bounded in-flight count.

## 5. Publisher Confirms + Mandatory Returns: Must Check Both

Spring Boot supports enabling correlated confirms and returns:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

- `publisher-confirm-type: correlated` enables confirms and attaches outcomes to each send.
- `publisher-returns: true` lets Spring receive messages returned by the broker when unroutable.
- `mandatory: true` tells the broker to return messages that match no valid queue under routing rules.

In modern Spring AMQP, `CorrelationData.getFuture()` returns `CompletableFuture<CorrelationData.Confirm>`. If `basic.return` occurs, Spring populates `CorrelationData.getReturned()` **before the confirm future completes**. These two mechanisms complement each other; `Confirm.isAck()==true` alone is not enough to mark an event as routed to a queue.

| Observed outcome | Accurate interpretation | Relay state |
| --- | --- | --- |
| Confirm **ACK** and no return | Broker accepted message per confirm, routed per mandatory semantics | `PUBLISHED` once DB update succeeds |
| `basic.return`, usually followed by confirm ACK | Message was not routed to any queue per mandatory semantics | `BLOCKED` and topology alert |
| Confirm **NACK** | Broker reports it could not take responsibility for publish | `PENDING` for backoff retry |
| Timeout waiting for confirm | **Unknown** whether broker received it | `UNCERTAIN` |
| Connection/channel error during or after send | **May be unknown** whether broker received it | `UNCERTAIN` |
| Confirm ACK, but DB update to `PUBLISHED` fails | Broker received it; outbox has not recorded success | Row may be resent after lease expires |

Some topologies use an **alternate exchange** or route to a different queue than expected; in that case "no return" **does not guarantee** the message entered the intended business queue. Observe topology, bindings, and routing contracts. Publisher confirms also **do not** confirm consumer processing succeeded.

> The Java example below uses `CorrelationData.getReturned()` from Spring AMQP 2.3.3+ and `CompletableFuture`-typed futures from Spring AMQP 3.x/4.x. Some older 2.x versions use a different future type. Check your actual library version before copying.

## 6. Sending via `RabbitTemplate` and Waiting for Confirm per Attempt

First define the data read from an outbox row. Note that **`eventId` is the stable event ID**, while each publish attempt receives its own correlation ID:

```java
import java.util.UUID;

public record OutboxEvent(
    UUID eventId,
    String eventType,
    String exchange,
    String routingKey,
    String payloadJson
) {}
```

```java
public enum PublishOutcome {
    CONFIRMED_ROUTED, UNROUTABLE, NACK, UNCERTAIN
}

public record PublishResult(PublishOutcome outcome, String detail) {}
```

Publisher example awaiting confirm with a 10-second timeout; each call publishes one event. The imports and classes target Spring AMQP 3.x/4.x:

```java
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OutboxPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OutboxPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public PublishResult publish(OutboxEvent event) {
        // Unique correlation ID for THIS send attempt, not the event ID.
        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        try {
            rabbitTemplate.convertAndSend(
                event.exchange(), event.routingKey(), event.payloadJson(),
                message -> {
                    MessageProperties props = message.getMessageProperties();
                    props.setMessageId(event.eventId().toString());
                    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    props.setHeader("eventType", event.eventType());
                    return message;
                },
                correlation);

            CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

            // If returned, the broker reported the message was unroutable.
            // Return can arrive before confirm ACK.
            if (correlation.getReturned() != null) {
                return new PublishResult(
                    PublishOutcome.UNROUTABLE,
                    correlation.getReturned().getReplyText());
            }

            if (confirm.isAck()) {
                return new PublishResult(
                    PublishOutcome.CONFIRMED_ROUTED, "Broker ACK");
            }
            return new PublishResult(
                PublishOutcome.NACK, String.valueOf(confirm.getReason()));

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return new PublishResult(
                PublishOutcome.UNCERTAIN, "Interrupted while waiting");
        } catch (TimeoutException | ExecutionException | AmqpException ex) {
            // If confirm is lost, never infer the broker did not receive it.
            return new PublishResult(
                PublishOutcome.UNCERTAIN, ex.toString());
        }
    }
}
```

This snippet intentionally uses **synchronous waiting** to make the logic clear. When high throughput is needed, send multiple in-flight publishes and handle confirms asynchronously (section 10). Production prerequisites: `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true` apply to that exact `RabbitTemplate`; RabbitMQ has matching exchange/routing; payload is genuinely valid JSON.

**Two IDs that must not be conflated:**

- `MessageProperties.messageId = event.eventId`: **immutable** business ID across retries; consumers use it to deduplicate.
- `CorrelationData.id`: correlation ID for **one publish attempt**, freshly generated per send; helps Spring match the right ACK/return without confusing retry attempts.

Never enable `channelTransacted=true` on a publisher-confirms channel. RabbitMQ does not allow the same channel to be in both transaction mode (`tx.select`) and confirm mode (`confirm.select`). Transactional outbox uses a **DB transaction** when writing rows; the relay uses **publisher confirms** for broker acknowledgement.

### Why must ACK confirm and return be evaluated together?

Suppose a producer publishes to `orders.events` with routing key `created`, yet queue `inventory.orders` has no binding. With `mandatory=true`, the broker can emit `basic.return` with `NO_ROUTE`, and **then** emit a publisher confirm ACK. If code only checks `confirm.isAck()`, the relay could mark `PUBLISHED` even though the event reached no queue.

Conversely, the broker can confirm ACK before any consumer is actually running. ACK states that the broker **took responsibility for the publish**, not that "business logic finished." For persistent messages routed to durable queues, ACK timing depends on durable persistence; for quorum queues, the broker waits for quorum replicas to accept/confirm. Never equate this event with a consumer HTTP 200 or downstream DB commit.

## 7. Relay: Short Claim, Publish, Then Persist Outcome in a Separate Transaction

```mermaid
sequenceDiagram
    participant R as Outbox relay
    participant DB as Outbox database
    participant MQ as RabbitMQ
    R->>DB: Claim batch (DB transaction)
    DB-->>R: IN_FLIGHT + lease_token
    R->>MQ: Publish event + attempt correlation
    alt Confirm ACK, no return
        MQ-->>R: ACK
        R->>DB: PUBLISHED (token must match)
    else Return: unroutable
        MQ-->>R: basic.return + confirm
        R->>DB: BLOCKED + reason
    else Confirm NACK
        MQ-->>R: NACK
        R->>DB: PENDING + backoff
    else Timeout or disconnect
        Note over R,MQ: Broker outcome unknown
        R->>DB: UNCERTAIN + backoff
    end
```

A relay coordinator can use `@Scheduled`; the repository keeps transactions short during claim and result persistence:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelay {
    private final OutboxStore store;
    private final OutboxPublisher publisher;

    public OutboxRelay(OutboxStore store, OutboxPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelay = 1000)
    public void flush() {
        UUID leaseToken = UUID.randomUUID();
        List<OutboxEvent> events = store.claimBatch(leaseToken, 20);
        for (OutboxEvent event : events) {
            PublishResult result = publisher.publish(event);
            store.recordResult(event.eventId(), leaseToken, result);
        }
    }
}
```

```java
import java.util.List;
import java.util.UUID;

interface OutboxStore {
    // Short DB transaction to claim, using SQL in section 4.
    List<OutboxEvent> claimBatch(UUID leaseToken, int batchSize);

    // Short DB transaction to finalize, conditioned on lease_token.
    void recordResult(
        UUID eventId, UUID leaseToken, PublishResult result);
}
```

**This is an educational skeleton:** implement `OutboxStore` with `JdbcTemplate`/JPA and configure `@EnableScheduling`, `DataSource`, and RabbitMQ topology to run standalone. When using a proxy-based DB transaction manager, place transactions on **public methods of the repository/service bean**, not around the entire `flush()`. Never hold DB locks while awaiting confirm futures.

Results translate into DB updates with `WHERE event_id=:eventId AND status='IN_FLIGHT' AND lease_token=:leaseToken`:

| `PublishOutcome` | Finalization action |
| --- | --- |
| `CONFIRMED_ROUTED` | `status=PUBLISHED`, `published_at=now()`, clear lease/error |
| `UNROUTABLE` | `status=BLOCKED`, record reason, alert, and clear lease |
| `NACK` | `status=PENDING`, `next_attempt_at=now()+backoff`, and clear lease |
| `UNCERTAIN` | `status=UNCERTAIN`, `next_attempt_at=now()+backoff`, and clear lease |

Check updated row count: if **0**, the lease expired or another worker claimed it; do not overwrite state. If updating to `PUBLISHED` fails after the broker confirmed, the row remains `IN_FLIGHT` and will later be reclaimed: **duplicates are a possible outcome**, which must be handled on the consumer side.

### Backoff, leases, and bounded retries

Avoid immediate thundering retries when the broker is slow:

```text
delay = min(maxDelay, baseDelay * 2^(attemptCount - 1)) + randomJitter
Example: baseDelay=2s, maxDelay=5m, jitter=0..1000ms.
```

Cap the exponent to prevent integer overflow; persist `next_attempt_at` durably in the DB. When an event exceeds retry caps or breaches SLAs, trigger alerts and route to deliberate investigation/replay; never silently delete `UNCERTAIN` events. Bound in-flight publishes, batch sizes, heap usage, and executors. Graceful shutdown should stop new claims and wait a reasonable interval for in-flight attempts; remaining `IN_FLIGHT` rows will be reclaimed after lease expiration.

**Warning about the example values:** with a batch of 20 waiting sequentially up to 10 seconds per event, total time can hit 200 seconds; the 30-second lease in section 4 **is insufficient**. In real deployments, **shrink the batch**, renew or extend the lease for the worst-case timeout, or use asynchronous publisher confirms with fencing tokens and bounded work. Do not copy these two numbers verbatim into production.

## 8. Uncertain Publish Status and Potential Duplicates

A common scenario: the relay sends `event_id=E42`, the broker records it, and the connection drops before the confirm ACK returns to the client.

```mermaid
sequenceDiagram
    participant DB as Outbox DB
    participant R as Relay
    participant MQ as RabbitMQ
    R->>DB: Claim E42 (IN_FLIGHT)
    R->>MQ: Publish E42
    MQ->>MQ: Store and route E42
    MQ--xR: Confirm ACK lost
    R->>DB: UNCERTAIN, retry after backoff
    R->>MQ: Republish E42 (same messageId)
    MQ-->>R: Confirm ACK
    R->>DB: PUBLISHED
```

The broker may now hold two messages with `event_id=E42`. No `RabbitTemplate` API can definitively verify "the timed-out publish never reached the broker." To preserve reliability, you must retry with the same event ID and deduplicate at the consumer.

| Response after timeout | Consequence |
| --- | --- |
| Mark `PUBLISHED` just because `send` was called | Can **lose the event** if the broker never received it |
| Delete the outbox row assuming publish failed | Loses the chance to retry when broker missed it |
| Generate a new `eventId` per retry | Turns one logical event into multiple distinct events, breaking dedup |
| **Save `UNCERTAIN`, retry same `eventId` with backoff** | Accepts duplicates to avoid losing events |

Symmetrical case: the broker ACKs, and the relay tries to mark `PUBLISHED` but the DB fails before committing. After the lease expires, the row is resent even though the broker already accepted the previous attempt. If the application crashes between claim and publish, the relay only sees `IN_FLIGHT` expire and cannot tell what the prior attempt did.

**`PUBLISHED` status is only a producer → broker milestone.** It does not prove the consumer applied the business logic. If end-to-end completion confirmation is needed (e.g., inventory was deducted), design a response event, workflow state, or result check at the receiving system.

## 9. Idempotent Consumer: Same Event ID Produces Only One Side Effect

When the producer retries or the broker redelivers, `@RabbitListener` can receive two messages with the same event ID. For database side effects, create an **inbox/dedup table** with a unique key:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

The consumer processes the inbox marker and business logic inside **the same DB transaction**:

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
class InventoryEventConsumer {
    private final JdbcTemplate jdbc;

    InventoryEventConsumer(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @RabbitListener(queues = "inventory.orders")
    @Transactional(transactionManager = "dbTransactionManager")
    public void onOrderCreated(
            String payload,
            @Header(AmqpHeaders.MESSAGE_ID) String messageId) {
        UUID eventId = UUID.fromString(messageId);
        int inserted = jdbc.update("""
            INSERT INTO processed_events (consumer_name, event_id)
            VALUES (?, ?) ON CONFLICT DO NOTHING
            """, "inventory-service", eventId);

        if (inserted == 0) {
            return; // Already processed; listener succeeds, safe to ACK.
        }

        // Example: business operation must use the SAME datasource/transaction.
        // inventoryService.reserve(payload);
        // If an exception is thrown, both business update and inbox marker roll back.
    }
}
```

This snippet needs real business logic added in the same transaction; it does not produce a side effect on its own. `@Transactional` must genuinely be active on the listener bean, and the listener container must ACK **after the DB commit succeeds**; never swallow exceptions and return normally. If the DB commits and the RabbitMQ connection breaks before consumer ACK, the next delivery sees the duplicate event ID and skips the already-completed business work.

If the side effect is an HTTP payment call or sending an email **in another system**, a DB transaction cannot roll back that external effect. Downstream must support an idempotency key derived from the event ID, or you must design an appropriate workflow/saga. A short TTL on dedup keys may be insufficient if replays happen days later.

## 10. Scaling the Relay and Observing the System

Waiting on `correlation.getFuture().get(...)` per event is easy to understand but can throttle relay throughput. When high throughput is required:

- Send multiple events **awaiting confirms concurrently** while keeping a fixed cap so the heap cannot grow unboundedly. Create a separate `CorrelationData` per attempt and map attempt ID to `eventId` + lease token.
- Use `CompletableFuture.whenComplete(...)` to receive results, then hand off DB updates to a **bounded executor**; never run JDBC or long blocking work directly on the client's callback thread.
- Do not assume confirm order matches publish order; the broker can ACK different publishes out of order.
- Tune confirm timeouts to broker load, RTT/heartbeat, and SLAs. Overly short timeouts create excessive `UNCERTAIN` states and unnecessary duplicates.
- With multiple replicas, bound claim batches, use lease renewal and fencing tokens; if a lease expires while an attempt is still in flight, tolerate possible duplicates and monitor their frequency.

Essential metrics:

| Signal | Operational meaning |
| --- | --- |
| Count of `PENDING`/`IN_FLIGHT`/`UNCERTAIN`/`BLOCKED` | Backlog, stuck relay, lost confirms, or routing errors? |
| Age of oldest unpublished event (max/p95) | Is event dispatch latency exceeding SLA? |
| Confirm ACK/NACK/timeout and return rates | Distinguish broker accepts, rejections, unroutable, and unknown |
| Attempt counts, expired leases, 0-row updates | Retry storm or worker leases too short? |
| RabbitMQ queue ready/unacked, consumer ACK, DLQ | Are sent messages continuing through processing? |
| Consumer duplicate rate | Level of relay retries/redeliveries across the pipeline |

Alert when `BLOCKED` is non-zero, `UNCERTAIN` spikes, oldest outbox age breaches SLA, or retries climb while confirmed ACKs do not. Record `eventId`/attempt correlation IDs in logs and traces; avoid using per-event unique IDs as high-cardinality metric tags.

## 11. Hands-On Testing of Every Failure Window

Prepare PostgreSQL, RabbitMQ with exchange `orders.events`, a binding from routing key `created` to queue `inventory.orders`, a Spring Boot app with publisher confirms/returns/mandatory enabled, and a listener with a dedup table. You can use `RabbitAdmin` or Spring `DirectExchange`, `Queue`, and `Binding` beans to set up topology. For all tests, operate only in an **isolated** environment—never delete or break production bindings.

| Test | Simulated scenario | What to verify |
| --- | --- | --- |
| A — DB rollback | Throw exception after inserting order + outbox, before commit | Neither order row nor outbox row remains |
| B — Relay crashes after claim | Claim row then stop relay before publish | Row stays `IN_FLIGHT`; reclaimed and sent after lease expires |
| C — Confirm ACK | Publish to valid exchange/binding | No return, confirm ACK received, DB finalized as `PUBLISHED` |
| D — Return despite ACK | Use routing key with no binding, keep `mandatory=true` | `basic.return`, confirm may still ACK, row becomes `BLOCKED` |
| E — Broker NACK | Use mock/fault injection to simulate confirm NACK | Row returns to `PENDING`, retries with backoff |
| F — Uncertain timeout | Inject timeout / drop confirm path after publish | Row becomes `UNCERTAIN`; retries **same event ID** |
| G — ACK then DB error | Let broker confirm ACK, then fail `recordResult` | Row can be reclaimed; consumer executes side effect only once |
| H — Consumer crashes before ACK | Consumer commits business DB then disconnects before ACK | Broker redelivery; inbox marker blocks duplicate processing |
| I — Two relays claim concurrently | Run two instances against one outbox table | Never claim the same row while lease is valid; after lease expiration, duplicates can still occur |
| J — No consumer | Keep queue/binding, stop listener | Producer still gets confirm ACK; event waits for consumer |

To evaluate tests G/H accurately, **count actual business side effects** (e.g., one inventory deduction) instead of only counting messages in the queue. Two messages with the same ID producing one side effect is the **correct** outcome of an at-least-once system with idempotency.

When testing real NACKs or lost ACKs, exact network failure timing is hard to control; using fault injection or a test double at the publisher layer lets the relay's decision branches be verified repeatably.

### Self-Check Questions

1. Why can `@Transactional("dbTransactionManager")` not simultaneously commit a RabbitMQ publish?
2. When `Confirm.isAck()==true` but `CorrelationData.getReturned()!=null`, may the row be marked `PUBLISHED`? Why or why not?
3. Does a timeout after calling `convertAndSend` prove the broker never received the event?
4. Why must `eventId` stay stable while `CorrelationData.id` should differ per attempt?
5. In what case do `FOR UPDATE SKIP LOCKED` and lease tokens reduce duplicates, and why can duplicates **still** be published?
6. The relay marks `PUBLISHED`, yet the consumer has not ACKed: which layer completed and which layer is still pending?
7. When using an alternate exchange, does "no return received" prove the event reached **the intended target queue**?
8. If a consumer uses a dedup table but calls a payment API outside the DB transaction, what risk remains?

## 12. Checklist for Shipping an Outbox Relay to Production

| Item | What to verify |
| --- | --- |
| DB atomicity | Business record and outbox event commit/roll back together in one DB transaction |
| Event identity | `event_id` immutable, unique, with clear schema version/routing contract |
| Relay ownership | Short claim transaction, leases, fencing tokens, and lease-expiration policy |
| Publisher config | Correlated confirms, returns, mandatory, and matching durable route/persistent messages |
| Result classification | Distinguish ACK + no return, return, NACK, and timeout/connection failure |
| UNCERTAIN state | Never guess message was lost; retain row to retry with same event ID |
| Backoff and bounded load | DB-scheduled retries, jitter, bounded batch/lease/executor limits |
| Persisting outcome | Token-conditioned update, separate transaction, log on 0 rows or DB error |
| Consumer safety | Dedup in same transaction as business side effect; ACK after success |
| Recoverability | Alerts, manual replay, audit trail, crash testing between steps |

## 13. Official References

- [Spring AMQP — AmqpTemplate / RabbitTemplate: Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, mandatory, confirm future, and returned messages.
- [Spring AMQP — CorrelationData API](https://docs.spring.io/spring-amqp/docs/3.1.0/api/org/springframework/amqp/rabbit/connection/CorrelationData.html): `getFuture()`, `getReturned()`, and return-before-confirm guarantees.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory returns, broker confirms, and message durability.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network loss, resending unconfirmed publishes, and duplicates.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): error/timeout handling, routing, confirms, and connection failure limits.
- [Spring AMQP — Async Annotation-driven Endpoint](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener` and ack configuration.
- [PostgreSQL — SELECT: SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html): selecting and locking rows across multiple workers.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): DB transaction boundaries and Spring proxies.

**Key takeaway:** an outbox ensures **committed DB events can still be sent by a relay**. Publisher confirms and mandatory returns reveal whether the broker accepted and routed the message. Yet on timeouts, lost confirms, or failed DB result updates, publish status is **unknown or unsaved**: retain the event, retry with **the same event ID**, and design **idempotent** consumers to achieve end-to-end reliability.
