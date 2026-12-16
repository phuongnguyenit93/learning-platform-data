# Using an Outbox When Data Changes Must Be Coupled with Event Publishing

## 1. The Dual-Write Problem

An order placement use case needs to save an order to the database and publish an `OrderPlaced` event to a message broker so inventory, payment, and notifications can continue processing. Two consecutive operations are unsafe:

- Commit the database first, then publish: the process can stop between the two steps; the order exists, but the event is lost.
- Publish first, then commit the database: consumers can receive an event for an order that was never saved.

This is the **dual-write** problem: the database and broker do not share an atomic transaction. **Transactional Outbox** solves this by writing the business change and a pending event record into the **same database transaction**. A separate relay reads the outbox after commit and publishes to the broker.

```mermaid
flowchart TB
    REQUEST["Place order request"]
    UC["PlaceOrder use case"]
    TX["One database transaction"]
    ORDER[("Orders table")]
    OUTBOX[("Outbox table")]
    RELAY["Outbox relay"]
    BROKER[("Message broker")]
    CONSUMERS["Consumers"]
    REQUEST --> UC --> TX
    TX --> ORDER
    TX --> OUTBOX
    OUTBOX --> RELAY --> BROKER --> CONSUMERS
```

If the transaction commits, both the order and the outbox event exist. If it rolls back, neither exists. The relay can retry publishing after a failure without requiring the client to resend the order placement request.

This lesson belongs to the **Events and Long-Running Workflows** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module aims to separate business policies from UI, databases, and frameworks according to the Dependency Rule; and to design entities, use cases, boundaries, adapters, composition roots, and dependency-aware testing so systems remain easy to change.

After this lesson, you will be able to identify dual writes, design output ports that record events alongside aggregates, build a relay with claim/lease/retry, understand at-least-once delivery, and design idempotent consumers.

## 2. What Does the Outbox Guarantee?

| Scenario | Outcome |
| --- | --- |
| Writing order fails | Transaction rolls back; no outbox event |
| Writing outbox fails | Transaction rolls back; order is not committed alone |
| Commit succeeds, relay pauses | Order and pending event remain in the database |
| Publish fails before broker acknowledgement | Relay retries according to policy |
| Broker receives event but relay crashes before marking published | Event may be published again |
| Consumer receives the same event multiple times | Consumer deduplicates using the event ID |

The outbox guarantees atomicity **between the business write and storing the intent to publish**. It does not create an atomic distributed transaction between the database and broker. Because the relay can resend after a crash, the standard model is **at-least-once delivery**. This should not be called end-to-end exactly-once; consumers must tolerate duplicates.

The outbox also does not automatically prevent clients from resending the order command. If a create-order request can be retried after a timeout, the use case needs a separate idempotency key for the command to avoid creating two different orders and two different events.

## 3. Setting Boundaries in Clean Architecture

The Application owns the use cases and output ports:

- `OrderStore` saves the aggregate.
- `OutboxStore` records the event to be published.
- `PlaceOrderUnitOfWork` executes writes within the same transaction.
- `OutboxRelayStore` claims and updates event status.
- `EventPublisher` sends events to the broker.

Database adapters implement the stores and transaction boundary. Message broker adapters implement the publisher. The relay is a background process (driving adapter) that invokes the publish-batch use case. The Application does not import JDBC, JPA, Kafka, RabbitMQ, or Spring transaction APIs. The composition root wires concrete implementations at runtime.

## 4. Saving Aggregate and Outbox Event in the Same Transaction

The examples use Java 17. Each code block corresponds to a file in the package noted in its comment.

### 4.1. Domain and Application Contracts

```java
// example/domain/Order.java
package example.domain;

public record Order(String id, String customerId, long totalMinor) {
    public Order {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()
                || totalMinor <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}
```

```java
// example/application/OrderPlaced.java
package example.application;

import java.time.Instant;

/** Neutral event contract, not a broker DTO. */
public record OrderPlaced(
        String eventId,
        String orderId,
        String customerId,
        long totalMinor,
        Instant occurredAt) {}
```

The event has a stable ID, a clear event type, and sufficient data for consumers to process. Do not include passwords, tokens, or the entire entity graph in the payload. If the contract is used by multiple services, version it intentionally and avoid changing the meaning of published fields.

```java
// example/application/PlaceOrderCommand.java
package example.application;

public record PlaceOrderCommand(String customerId, long totalMinor) {
    public PlaceOrderCommand {
        if (customerId == null || customerId.isBlank() || totalMinor <= 0) {
            throw new IllegalArgumentException("Invalid order placement details");
        }
    }
}
```

```java
// example/application/OrderStore.java
package example.application;

import example.domain.Order;

public interface OrderStore {
    void save(Order order);
}
```

```java
// example/application/OutboxStore.java
package example.application;

public interface OutboxStore {
    void append(OrderPlaced event);
}
```

```java
// example/application/PlaceOrderUnitOfWork.java
package example.application;

import java.util.function.Supplier;

public interface PlaceOrderUnitOfWork {
    String execute(Supplier<String> work);
}
```

`PlaceOrderUnitOfWork` is a narrow contract for this use case; the adapter implements it using a transaction manager. Both stores must participate in the same transaction.

### 4.2. Interactor

```java
// example/application/PlaceOrderInteractor.java
package example.application;

import example.domain.Order;
import java.time.Clock;
import java.util.Objects;
import java.util.UUID;

public final class PlaceOrderInteractor {
    private final OrderStore orders;
    private final OutboxStore outbox;
    private final PlaceOrderUnitOfWork unitOfWork;
    private final Clock clock;

    public PlaceOrderInteractor(
            OrderStore orders,
            OutboxStore outbox,
            PlaceOrderUnitOfWork unitOfWork,
            Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.outbox = Objects.requireNonNull(outbox);
        this.unitOfWork = Objects.requireNonNull(unitOfWork);
        this.clock = Objects.requireNonNull(clock);
    }

    public String execute(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");
        return unitOfWork.execute(() -> {
            String orderId = UUID.randomUUID().toString();
            Order order = new Order(
                    orderId, command.customerId(), command.totalMinor());
            orders.save(order);

            OrderPlaced event = new OrderPlaced(
                    UUID.randomUUID().toString(),
                    order.id(),
                    order.customerId(),
                    order.totalMinor(),
                    clock.instant());
            outbox.append(event);
            return orderId;
        });
    }
}
```

`orders.save()` and `outbox.append()` run inside the same `unitOfWork.execute()`. The adapter must ensure both ports write to the **same database and the same transaction**. If they use two independent databases or transaction managers, this contract does not guarantee atomicity.

### 4.3. Transaction Adapter

Example with Spring `TransactionTemplate`:

```java
// example/adapter/persistence/SpringPlaceOrderUnitOfWork.java
package example.adapter.persistence;

import example.application.PlaceOrderUnitOfWork;
import java.util.Objects;
import java.util.function.Supplier;
import org.springframework.transaction.support.TransactionTemplate;

public final class SpringPlaceOrderUnitOfWork
        implements PlaceOrderUnitOfWork {
    private final TransactionTemplate transactions;

    public SpringPlaceOrderUnitOfWork(TransactionTemplate transactions) {
        this.transactions = Objects.requireNonNull(transactions);
    }

    @Override
    public String execute(Supplier<String> work) {
        return transactions.execute(status -> work.get());
    }
}
```

`OrderStore` and `OutboxStore` must use the same `DataSource`/transaction manager. If using Spring Data/JPA, ensure both repositories join the same transaction rather than opening separate connections/transactions. Do not publish broker messages inside this transaction: the broker will not roll back automatically when the database rolls back, and keeping the transaction open while waiting on the network increases lock hold times.

## 5. Persisting the Outbox with a Durable Schema

A practical schema needs an event ID, aggregate ID, event type, payload, creation timestamp, and delivery status. For relays running concurrently, add lease/claim and retry metadata:

```sql
CREATE TABLE outbox_event (
    event_id          VARCHAR(80) PRIMARY KEY,
    aggregate_id      VARCHAR(80) NOT NULL,
    event_type        VARCHAR(160) NOT NULL,
    payload           JSONB NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at      TIMESTAMPTZ,
    next_attempt_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempts          INTEGER NOT NULL DEFAULT 0,
    lease_owner       VARCHAR(100),
    lease_until       TIMESTAMPTZ,
    dead_lettered_at  TIMESTAMPTZ,
    last_error_code   VARCHAR(100)
);

CREATE INDEX outbox_ready_idx
    ON outbox_event (next_attempt_at, created_at)
    WHERE published_at IS NULL AND dead_lettered_at IS NULL;
```

The example uses PostgreSQL `JSONB`; other databases have equivalent JSON/JSON text types. The adapter converts `OrderPlaced` to JSON using its serializer. The Application knows only the event contract, not Jackson or table structures.

The adapter can use `JdbcTemplate` to join the Spring-managed transaction:

```java
// example/adapter/persistence/JdbcOutboxStore.java
package example.adapter.persistence;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import example.application.OrderPlaced;
import example.application.OutboxStore;
import java.sql.Timestamp;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcOutboxStore implements OutboxStore {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public JdbcOutboxStore(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = Objects.requireNonNull(jdbc);
        this.json = Objects.requireNonNull(json);
    }

    @Override
    public void append(OrderPlaced event) {
        try {
            jdbc.update("""
                    INSERT INTO outbox_event (
                        event_id, aggregate_id, event_type,
                        payload, occurred_at
                    ) VALUES (?, ?, ?, CAST(? AS JSONB), ?)
                    """,
                    event.eventId(),
                    event.orderId(),
                    "OrderPlaced",
                    json.writeValueAsString(event),
                    Timestamp.from(event.occurredAt()));
        } catch (JsonProcessingException ex) {
            // Serialization failure must roll back the business transaction.
            throw new IllegalStateException("Unable to serialize outbox event", ex);
        }
    }
}
```

This is a PostgreSQL adapter because it uses `CAST(? AS JSONB)`. `JdbcTemplate` shares the same transaction manager/`DataSource` with the order repository so the insert joins the open transaction. In a real system, translate write/serialization errors into meaningful adapter/application errors and log internal causes; never return SQL or sensitive payloads to clients.

Do not delete events immediately after publishing if audit/replay is needed. Published rows can be kept for a retention period and then archived/purged per operational policy. Monitor the outbox size and the age of the oldest pending event.

## 6. Relay Reads, Claims, and Publishes

The relay is a background process that triggers an application use case on a schedule or polling loop. It does not hold a database transaction open while calling the broker.

### 6.1. Output Ports for the Relay

```java
// example/application/OutboxMessage.java
package example.application;

import java.time.Instant;

public record OutboxMessage(
        String eventId,
        String aggregateId,
        String eventType,
        String payload,
        Instant occurredAt,
        int attempts) {}
```

```java
// example/application/OutboxRelayStore.java
package example.application;

import java.time.Instant;
import java.util.List;

public interface OutboxRelayStore {
    /** Claims a batch in a short transaction and returns committed leases. */
    List<OutboxMessage> claim(
            String workerId, Instant now, Instant leaseUntil, int limit);
    void markPublished(String eventId, String workerId, Instant publishedAt);
    void scheduleRetry(
            String eventId, String workerId,
            Instant nextAttemptAt, String safeErrorCode);
    void deadLetter(String eventId, String workerId, String safeErrorCode);
}
```

```java
// example/application/EventPublisher.java
package example.application;

public interface EventPublisher {
    /** Returns after the broker confirms receipt of the message. */
    void publish(OutboxMessage message);
}
```

The broker adapter translates Kafka/RabbitMQ/cloud queue exceptions into application errors:

```java
// example/application/RetryablePublishFailure.java
package example.application;

public final class RetryablePublishFailure extends RuntimeException {
    public RetryablePublishFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// example/application/PermanentPublishFailure.java
package example.application;

public final class PermanentPublishFailure extends RuntimeException {
    public PermanentPublishFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Do not let the use case parse broker SDK exceptions. The adapter decides which errors are transient and which are unrecoverable, passing only safe error codes up to the application.

### 6.2. Relay Use Case

```java
// example/application/PublishOutboxBatchInteractor.java
package example.application;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PublishOutboxBatchInteractor {
    private final OutboxRelayStore outbox;
    private final EventPublisher publisher;
    private final Clock clock;
    private final Duration leaseDuration;
    private final Duration initialBackoff;
    private final Duration maxBackoff;
    private final int maxAttempts;

    public PublishOutboxBatchInteractor(
            OutboxRelayStore outbox,
            EventPublisher publisher,
            Clock clock,
            Duration leaseDuration,
            Duration initialBackoff,
            Duration maxBackoff,
            int maxAttempts) {
        this.outbox = Objects.requireNonNull(outbox);
        this.publisher = Objects.requireNonNull(publisher);
        this.clock = Objects.requireNonNull(clock);
        this.leaseDuration = Objects.requireNonNull(leaseDuration);
        this.initialBackoff = Objects.requireNonNull(initialBackoff);
        this.maxBackoff = Objects.requireNonNull(maxBackoff);
        if (leaseDuration.isNegative() || leaseDuration.isZero()
                || initialBackoff.isNegative() || initialBackoff.isZero()
                || maxBackoff.compareTo(initialBackoff) < 0
                || maxAttempts < 1) {
            throw new IllegalArgumentException("Invalid relay policy");
        }
        this.maxAttempts = maxAttempts;
    }

    public int publishBatch(String workerId, int limit) {
        if (workerId == null || workerId.isBlank() || limit < 1) {
            throw new IllegalArgumentException("Invalid worker or batch limit");
        }
        Instant now = clock.instant();
        var messages = outbox.claim(
                workerId, now, now.plus(leaseDuration), limit);
        int published = 0;

        for (OutboxMessage message : messages) {
            try {
                publisher.publish(message);
            } catch (PermanentPublishFailure ex) {
                outbox.deadLetter(
                        message.eventId(), workerId, "PERMANENT_PUBLISH_FAILURE");
                continue;
            } catch (RetryablePublishFailure ex) {
                if (message.attempts() >= maxAttempts) {
                    outbox.deadLetter(
                            message.eventId(), workerId, "MAX_ATTEMPTS_EXCEEDED");
                } else {
                    outbox.scheduleRetry(
                            message.eventId(), workerId,
                            now.plus(backoffFor(message.attempts())),
                            "RETRYABLE_PUBLISH_FAILURE");
                }
                continue;
            }

            // If publish succeeded but marking fails, lease expiry will
            // allow resending; consumers must deduplicate eventId.
            outbox.markPublished(
                    message.eventId(), workerId, clock.instant());
            published++;
        }
        return published;
    }

    private Duration backoffFor(int attempts) {
        Duration delay = initialBackoff;
        for (int i = 1; i < attempts && delay.compareTo(maxBackoff) < 0; i++) {
            if (delay.multipliedBy(2).compareTo(maxBackoff) > 0) {
                return maxBackoff;
            }
            delay = delay.multipliedBy(2);
        }
        return delay.compareTo(maxBackoff) > 0 ? maxBackoff : delay;
    }
}
```

This is a bounded backoff; production typically adds jitter so multiple workers do not retry in lockstep, timeouts for broker calls, metrics, and batch limits. `attempts` is incremented on claim, so the adapter and use case must agree that this represents the current claim attempt number.

Only errors from `publisher.publish()` are classified for retry/dead-letter here. If `markPublished()` fails after the broker has received the event, the exception must surface for operational visibility; the lease will expire and the event may be resent. Never mark as published before broker acknowledgement.

### 6.3. Safe Batch Claiming with Multiple Workers

With PostgreSQL, the adapter can claim a batch in a short transaction using `FOR UPDATE SKIP LOCKED`:

```sql
WITH candidates AS (
    SELECT event_id
    FROM outbox_event
    WHERE published_at IS NULL
      AND dead_lettered_at IS NULL
      AND next_attempt_at <= :now
      AND (lease_until IS NULL OR lease_until < :now)
    ORDER BY created_at, event_id
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event AS event
SET lease_owner = :worker_id,
    lease_until = :lease_until,
    attempts = attempts + 1
FROM candidates
WHERE event.event_id = candidates.event_id
RETURNING event.event_id, event.aggregate_id, event.event_type,
          event.payload, event.occurred_at, event.attempts;
```

The claim transaction commits immediately after the statement. The relay publishes after the transaction finishes; each outcome update is another short transaction. The lease condition allows another worker to take over if the original worker dies.

Placeholders such as `:now`, `:batch_size`, and `:worker_id` are named parameters bound by the adapter (e.g., `NamedParameterJdbcTemplate`); replace with appropriate placeholders if using positional JDBC parameters.

Completion updates must check ownership:

```sql
UPDATE outbox_event
SET published_at = :published_at,
    lease_owner = NULL,
    lease_until = NULL
WHERE event_id = :event_id
  AND lease_owner = :worker_id
  AND published_at IS NULL;
```

If the updated row count is 0, the lease may have expired or another worker may have taken over the event. The adapter must report a stale lease; the old worker must not overwrite the newer state. `scheduleRetry` also needs the `event_id + lease_owner` condition, sets `next_attempt_at`, and clears the lease. `deadLetter` sets `dead_lettered_at` and clears the lease under the same condition.

Example of a retry update with an ownership condition:

```sql
UPDATE outbox_event
SET next_attempt_at = :next_attempt_at,
    last_error_code = :error_code,
    lease_owner = NULL,
    lease_until = NULL
WHERE event_id = :event_id
  AND lease_owner = :worker_id
  AND published_at IS NULL
  AND dead_lettered_at IS NULL;
```

If the row count is 0, the worker has lost its lease and must not overwrite the current state.

Leases must be longer than the expected publish timeout or renewed during long processing. Even so, a slow worker can still publish a duplicate after lease expiry; consumer-side idempotency remains essential.

### 6.4. Retries and Dead-Lettering

- Transient errors (broker timeout, unavailable): increase backoff and retry within limits.
- Unrecoverable errors (unsupported event type, invalid payload): move to dead-letter for investigation.
- Attempts exhausted: retain the event and a safe error code, trigger alerts, and provide a replay procedure after fixing the root cause.

Do not store raw arbitrary exception messages from SDKs if they might contain credentials, internal endpoints, or sensitive data. Use standardized error codes; log redacted details in telemetry.

## 7. Consumers Must Be Idempotent

The relay may publish an event twice if the broker received it but the relay crashed before `markPublished`. Consumers need to store processed event IDs alongside their business updates:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(80) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

The consumer opens a transaction, inserts the inbox marker under the unique key, and only then applies the business change. If the event already exists, skip it as a duplicate. The inbox marker and business write must commit together; otherwise, a crash between the two operations can lose processing or repeat side effects.

If the consumer calls an external API, a database transaction cannot roll back the API call. Use consumer-provided idempotency keys, a second outbox, a saga, or a recoverable protocol.

The broker adapter should pass `eventId` in the message header/envelope so consumers can deduplicate. If per-aggregate ordering is required, use `aggregate_id` as the message key/partition key when supported by the broker; this is part of the integration contract, not logic of the order placement use case.

## 8. Ordering and Operations

Multiple workers may publish events for the same aggregate out of order. If ordering is a business requirement:

- Attach `aggregate_id` and `aggregate_version` to the event.
- Publish using `aggregate_id` as the partition key if the broker supports it.
- Do not claim a later version event while an earlier event for the same aggregate has not been published.
- Have consumers check the version and handle late/duplicate events according to the contract.

Do not assume `created_at` defines an absolute order across concurrent transactions. If ordering matters, use a version/sequence incremented atomically within the aggregate transaction.

Monitor pending/dead-letter event counts, age of the oldest pending event, publish failure/retry rates, latency from commit to broker acknowledgement, duplicate counts, and expired leases. The outbox table needs indexes, retention/archival, batch limits, and alerts; never delete unpublished events.

## 9. Testing

### 9.1. Testing the Use Case Saving Order and Event in the Same Unit of Work

```java
// example/application/PlaceOrderInteractorTest.java — JUnit 5
package example.application;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PlaceOrderInteractorTest {
    @Test
    void savesOrderAndOutboxEventInsideUnitOfWork() {
        AtomicBoolean inTransaction = new AtomicBoolean();
        AtomicBoolean orderSaved = new AtomicBoolean();
        AtomicBoolean eventSaved = new AtomicBoolean();

        OrderStore orders = order -> {
            assertTrue(inTransaction.get());
            orderSaved.set(true);
        };
        OutboxStore outbox = event -> {
            assertTrue(inTransaction.get());
            assertTrue(orderSaved.get());
            assertEquals("C-1", event.customerId());
            eventSaved.set(true);
        };
        PlaceOrderUnitOfWork unitOfWork = work -> {
            inTransaction.set(true);
            try {
                return work.get();
            } finally {
                inTransaction.set(false);
            }
        };
        var useCase = new PlaceOrderInteractor(
                orders, outbox, unitOfWork,
                Clock.fixed(Instant.parse("2026-12-10T10:00:00Z"),
                        ZoneOffset.UTC));

        String id = useCase.execute(new PlaceOrderCommand("C-1", 25_000));

        assertFalse(id.isBlank());
        assertTrue(orderSaved.get());
        assertTrue(eventSaved.get());
    }

    @Test
    void outboxFailurePropagatesToTransactionBoundary() {
        AtomicBoolean rollbackPathObserved = new AtomicBoolean();
        PlaceOrderUnitOfWork unitOfWork = work -> {
            try {
                return work.get();
            } catch (RuntimeException ex) {
                rollbackPathObserved.set(true);
                throw ex;
            }
        };
        var useCase = new PlaceOrderInteractor(
                order -> {},
                event -> { throw new IllegalStateException("outbox unavailable"); },
                unitOfWork,
                Clock.systemUTC());

        assertThrows(IllegalStateException.class,
                () -> useCase.execute(new PlaceOrderCommand("C-1", 25_000)));
        assertTrue(rollbackPathObserved.get());
    }
}
```

A fake unit of work only verifies that the use case calls both ports within the transaction scope and propagates errors outward. It **does not prove a real database rollback**. Integration tests with a real database/transaction manager are required to confirm that when inserting into the outbox fails, the order is not committed either.

### 9.2. Testing Relay Publish, Retry, and Dead-Lettering

```java
// example/application/PublishOutboxBatchInteractorTest.java — JUnit 5
package example.application;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PublishOutboxBatchInteractorTest {
    private final Instant now = Instant.parse("2026-12-10T10:00:00Z");
    private final OutboxMessage message = new OutboxMessage(
            "evt-1", "order-1", "OrderPlaced", "{}", now, 1);

    @Test
    void publishesThenMarksMessage() {
        boolean[] marked = {false};
        OutboxRelayStore store = new RecordingStore(message) {
            @Override
            public void markPublished(String id, String worker, Instant at) {
                marked[0] = true;
            }
        };
        EventPublisher publisher = ignored -> assertFalse(marked[0]);
        assertEquals(1, relay(store, publisher).publishBatch("worker-1", 10));
        assertTrue(marked[0]);
    }

    @Test
    void schedulesRetryForTransientFailure() {
        boolean[] retried = {false};
        OutboxRelayStore store = new RecordingStore(message) {
            @Override
            public void scheduleRetry(
                    String id, String worker, Instant next, String code) {
                retried[0] = true;
                assertEquals("RETRYABLE_PUBLISH_FAILURE", code);
                assertTrue(next.isAfter(now));
            }
        };
        EventPublisher publisher = ignored -> {
            throw new RetryablePublishFailure("broker unavailable", null);
        };
        assertEquals(0, relay(store, publisher).publishBatch("worker-1", 10));
        assertTrue(retried[0]);
    }

    @Test
    void deadLettersPermanentFailure() {
        boolean[] deadLettered = {false};
        OutboxRelayStore store = new RecordingStore(message) {
            @Override
            public void deadLetter(String id, String worker, String code) {
                deadLettered[0] = true;
            }
        };
        EventPublisher publisher = ignored -> {
            throw new PermanentPublishFailure("unsupported event", null);
        };
        assertEquals(0, relay(store, publisher).publishBatch("worker-1", 10));
        assertTrue(deadLettered[0]);
    }

    private PublishOutboxBatchInteractor relay(
            OutboxRelayStore store, EventPublisher publisher) {
        return new PublishOutboxBatchInteractor(
                store, publisher, Clock.fixed(now, ZoneOffset.UTC),
                Duration.ofSeconds(30), Duration.ofSeconds(2),
                Duration.ofMinutes(1), 5);
    }

    private static class RecordingStore implements OutboxRelayStore {
        private final OutboxMessage message;
        RecordingStore(OutboxMessage message) { this.message = message; }
        public List<OutboxMessage> claim(
                String worker, Instant at, Instant leaseUntil, int limit) {
            return List.of(message);
        }
        public void markPublished(String id, String worker, Instant at) {}
        public void scheduleRetry(
                String id, String worker, Instant next, String code) {}
        public void deadLetter(String id, String worker, String code) {}
    }
}
```

The relay tests verify coordination branches. Adapter claim/lease logic and unique constraints require integration tests with a real database, especially when two workers claim concurrently or leases expire.

## 10. Common Design Mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Commit aggregate then publish directly | Crash between steps loses the event | Write aggregate and outbox in the same transaction |
| Publish before database commit | Consumers see data that does not exist | Relay only after commit |
| Publish to broker inside DB transaction | Long locks; broker does not roll back with DB | Commit outbox first, publish outside transaction |
| Mark published before broker acknowledgement | Events can be lost | Mark after broker confirms |
| Treat relay as exactly-once | Crash after publish can produce duplicates | At-least-once + consumer idempotency |
| Dedupe in memory | Unsafe across multiple instances/restarts | Durable unique constraints |
| No lease/claim | Multiple workers send the same row concurrently | Atomic claim, lease owner, and expiry |
| No retry/dead-letter | Failing events get stuck indefinitely | Backoff, max attempts, alerts, and replay |
| Omit aggregate version | Events for the same aggregate can be reordered | Version/sequence and partition strategy |

## 11. Implementation Checklist

1. Do the business write and outbox append share the same database transaction?
2. Does the Application depend only on output ports, keeping serialization and broker SDKs in adapters?
3. Do events have stable IDs, schemas/versions, and minimal payloads?
4. Does the relay claim batches atomically and commit leases before publishing?
5. Does broker publishing occur outside the database transaction?
6. Is `markPublished` called only after acknowledgement and with lease owner verification?
7. Do retries have backoff/jitter, max attempts, and a dead-letter workflow?
8. Do consumers deduplicate event IDs in the same transaction as business updates?
9. Is there an ordering strategy if events for the same aggregate must be sequential?
10. Are metrics, alerts, retention, and integration tests for crash/rollback/concurrency in place?

## 12. Self-Assessment Exercises

**Exercise A — Dual write.** Why do two consecutive calls to save an order and publish an event fail to guarantee consistency?

*Hint:* Two systems do not share a transaction; the process can stop between the two calls or one call can fail.

**Exercise B — Transaction boundary.** Which operations must reside in the same database transaction when placing an order?

*Hint:* Saving the aggregate and appending the outbox record; broker publishing happens after commit via the relay.

**Exercise C — Duplicates.** The broker received an event, but the relay died before marking it published. What must the consumer do?

*Hint:* It may receive the event again; use the event ID as an idempotency key and commit the inbox marker together with the business update.

**Exercise D — Multiple workers.** Why are claim/lease and `SKIP LOCKED` needed?

*Hint:* To prevent workers from claiming the same row simultaneously; leases enable recovery when a worker dies.

## 13. Key Takeaways

**Transactional Outbox binds a business write to the intent to publish using a single database transaction.** The use case saves the aggregate and event through two output ports inside the same unit of work; the relay claims committed events, publishes outside the transaction, and then marks success or schedules a retry.

This design prevents lost events between the database and broker, while accepting duplicates when the relay crashes at an uncertain moment. Therefore, stable event IDs, idempotent consumers, lease/retry/dead-letter mechanisms, ordering control when needed, and integration tests with a real database are essential. The Application holds the business contracts; the database and broker are wired in adapters according to the Dependency Rule.
