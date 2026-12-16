# Recording Domain Events Without Letting Entities Know About the Message Broker

## Objectives

After this lesson, learners will be able to:

- Distinguish domain events from broker messages.
- Create events from aggregate business behavior using pure data types.
- Persist aggregate state and outbox records in the same transaction.
- Publish events after commit using a relay adapter, without calling the broker from entities.
- Handle duplicate message delivery with idempotent consumers and test this boundary.

## 1. A Domain Event Is a Business Event That Has Occurred

A domain event expresses a fact in the domain: an order has been placed, an account has been locked, or a registration has been confirmed. It answers **what happened**, not how the system sends the information.

Example:

- Domain event: OrderPlaced — an order has been placed.
- Broker message: JSON payload sent to the topic orders.v1.
- Transport metadata: partition, offset, delivery tag, retry count.

An entity can create a domain event without needing to know about Kafka, RabbitMQ, topics, queues, JSON serializers, or credentials. Those details belong to adapters.

Do not emit an event merely because a method was called. An event must reflect **an accepted business transition**. If an order is rejected due to out-of-stock items, do not create OrderPlaced.

## 2. Pure Events and Aggregates

A domain event is an immutable type carrying the data needed to understand the event at the time it occurred. Do not embed ORM entities, HTTP requests, broker headers, or SDK objects in an event.

~~~java
// domain/DomainEvent.java
package example.domain;

import java.time.Instant;

public interface DomainEvent {
    String eventId();
    Instant occurredAt();
}
~~~

~~~java
// domain/OrderPlaced.java
package example.domain;

import java.time.Instant;

public record OrderPlaced(
    String eventId,
    String orderId,
    String customerId,
    long totalMinor,
    String currency,
    Instant occurredAt
) implements DomainEvent {
    public OrderPlaced {
        if (eventId == null || eventId.isBlank()
            || orderId == null || orderId.isBlank()
            || customerId == null || customerId.isBlank()
            || totalMinor <= 0 || currency == null || currency.isBlank()
            || occurredAt == null) {
            throw new IllegalArgumentException("INVALID_ORDER_PLACED_EVENT");
        }
    }
}
~~~

~~~java
// domain/Order.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public final class Order {
    public enum Status { DRAFT, PLACED, CANCELLED }

    private final String id;
    private final String customerId;
    private final long totalMinor;
    private final String currency;
    private Status status;

    public Order(
        String id, String customerId,
        long totalMinor, String currency
    ) {
        if (id == null || id.isBlank()
            || customerId == null || customerId.isBlank()
            || totalMinor <= 0 || currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        this.id = id;
        this.customerId = customerId;
        this.totalMinor = totalMinor;
        this.currency = currency;
        this.status = Status.DRAFT;
    }

    public OrderPlaced place(String eventId, Instant now) {
        if (status != Status.DRAFT) {
            throw new IllegalStateException("ORDER_NOT_DRAFT");
        }
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("EVENT_ID_REQUIRED");
        }
        Objects.requireNonNull(now);
        status = Status.PLACED;
        return new OrderPlaced(
            eventId, id, customerId, totalMinor, currency, now
        );
    }

    public String id() { return id; }
    public String customerId() { return customerId; }
    public long totalMinor() { return totalMinor; }
    public String currency() { return currency; }
    public Status status() { return status; }
}
~~~

The aggregate creates OrderPlaced only after checking its state and transitioning to PLACED. The event contains a snapshot of the necessary data, not a reference to the mutating Order.

The Event ID and timestamp are passed in from the application via pure dependencies (an ID source and Clock). The entity does not call UUID.randomUUID(), read the system clock, or access a container; as a result, tests can deterministically specify IDs and timestamps.

## 3. Atomically Saving Aggregate and Event

If a use case saves the order to the database and then calls the broker directly, the two systems do not share a transaction:

1. The database commit succeeds.
2. The broker temporarily goes down.
3. The use case fails before publishing.
4. The order exists, but the event is lost.

If it publishes first and the database rolls back, consumers may receive an event for an order that was never committed.

**Transactional outbox** closes this gap: save the aggregate and the outbox record in the same database transaction. An independent worker reads the outbox and sends messages after commit.

~~~mermaid
flowchart LR
    UC["PlaceOrder use case"] --> PORT["OrderPersistence port"]
    PORT --> TX["DB transaction"]
    TX --> ORD[("orders table")]
    TX --> OUT[("outbox table")]
    RELAY["Outbox relay adapter"] --> OUT
    RELAY --> BROKER[("Message broker")]
    BROKER --> CONSUMER["Consumer adapter"]
~~~

~~~java
// application/OrderPersistence.java
package example.application;

import example.domain.DomainEvent;
import example.domain.Order;

public interface OrderPersistence {
    // Contract: aggregate and event are committed in the same transaction.
    void saveAndEnqueue(Order order, DomainEvent event);
}
~~~

The port expresses the postcondition the use case requires. The implementation in the persistence adapter can write to orders and outbox in the same JDBC/JPA transaction. The application knows nothing about table names, JSON schemas, brokers, or how the relay operates.

~~~java
// adapter/persistence/TransactionalOrderPersistence.java
// Illustrative example: both DAOs must share the same DataSource/transaction manager.
@Transactional
public void saveAndEnqueue(Order order, DomainEvent event) {
    orderRows.insert(
        order.id(), order.customerId(), order.totalMinor(),
        order.currency(), order.status().name()
    );
    outboxRows.insert(
        event.eventId(), eventTypes.externalName(event),
        1, serializer.serialize(event)
    );
}
~~~

This is adapter code; transaction annotations, DAOs, and serializers must not be moved into domain/application. If the outbox insert fails, the exception must roll back the order insert as well. In a real implementation, map event types using a managed registry/schema rather than relying on Java class names.

## 4. Use Case Creates the Event, Does Not Publish It

~~~java
// application/PlaceOrder.java
package example.application;

import example.domain.Order;
import java.time.Clock;
import java.util.Objects;

public final class PlaceOrder {
    private final OrderPersistence persistence;
    private final EventIdSource eventIds;
    private final Clock clock;

    public PlaceOrder(
        OrderPersistence persistence, EventIdSource eventIds, Clock clock
    ) {
        this.persistence = Objects.requireNonNull(persistence);
        this.eventIds = Objects.requireNonNull(eventIds);
        this.clock = Objects.requireNonNull(clock);
    }

    public void execute(PlaceOrderCommand command) {
        Order order = new Order(
            command.orderId(), command.customerId(),
            command.totalMinor(), command.currency()
        );
        var event = order.place(eventIds.nextId(), clock.instant());
        persistence.saveAndEnqueue(order, event);
    }
}
~~~

~~~java
// application/PlaceOrderCommand.java
package example.application;

public record PlaceOrderCommand(
    String orderId, String customerId,
    long totalMinor, String currency
) {}
~~~

~~~java
// application/EventIdSource.java
package example.application;

public interface EventIdSource {
    String nextId();
}
~~~

PlaceOrderCommand is a pure application input DTO. The use case calls a single output port with the aggregate and the event. It does not inject KafkaTemplate, RabbitTemplate, or ApplicationEventPublisher.

The saveAndEnqueue contract must be genuinely atomic. If the adapter writes the aggregate and then writes the outbox in two separate transactions, the design still has an event-loss gap. Integration tests need to verify that both roll back when either operation fails.

## 5. Outbox Relay and Message Mapping Live in Adapters

An outbox row typically stores a stable event ID, event type, serialized payload, creation timestamp, attempt count, and delivery status. The serializer and broker schema belong to the adapter; the domain event remains a pure type.

The relay performs:

1. Claims a batch of outbox rows using a lock/lease so multiple workers do not process them simultaneously.
2. Converts domain event data into a message envelope and publishes it.
3. Upon broker acknowledgement, marks the row as sent.
4. On transient errors, schedules a retry with backoff; on permanent errors, moves it to an intervention/dead-letter state.

~~~java
// Adapter pseudocode, not domain code.
var rows = outbox.claimBatch(workerId, leaseDuration);
for (var row : rows) {
    try {
        broker.publish(
            row.eventId(),
            row.destination(),
            serializer.toMessage(row)
        );
        outbox.markPublished(row.eventId());
    } catch (TransientBrokerFailure ex) {
        outbox.scheduleRetry(
            row.eventId(), retryPolicy.nextAttempt(row.attempts())
        );
    }
}
~~~

The relay may publish successfully and then crash before marking the row as sent. The next run will publish the same event ID again. Therefore, the outbox typically provides **at-least-once delivery**, not automatic exactly-once guarantees.

The message envelope can contain the event ID, event type, schema version, occurredAt, and payload. Do not use a broker offset as the business event ID: an offset belongs to a specific partition/topic and changes across publishes.

## 6. Consumers Must Handle Duplicate Messages Safely

The broker may redeliver a message when a consumer has processed it without ACKing, or when a worker restarts. Consumers should use the event ID as a deduplication key. The inbox record and projection/business state changes must be committed in the same local transaction.

~~~java
// application/OrderProjection.java
package example.application;

public interface OrderProjection {
    // Atomically: if eventId was already processed, do not apply again;
    // otherwise, update projection and record inbox marker in the same transaction.
    boolean applyPlacedOnce(String eventId, String orderId, String customerId);
}
~~~

~~~java
// adapter/messaging/OrderPlacedMessage.java
package example.adapter.messaging;

public record OrderPlacedMessage(
    String eventId, String orderId, String customerId,
    long totalMinor, String currency, int schemaVersion
) {}
~~~

~~~java
// adapter/messaging/OrderPlacedConsumer.java
package example.adapter.messaging;

import example.application.OrderProjection;

public final class OrderPlacedConsumer {
    private final OrderProjection projection;

    public OrderPlacedConsumer(OrderProjection projection) {
        this.projection = projection;
    }

    public void onMessage(OrderPlacedMessage message) {
        projection.applyPlacedOnce(
            message.eventId(), message.orderId(), message.customerId()
        );
        // ACK only after the processing transaction commits successfully.
    }
}
~~~

OrderPlacedMessage is a transport DTO owned by the adapter; the adapter decodes and validates the schema before calling the application port. A unique constraint on inbox.event_id protects even when two consumers process concurrently. If the projection update fails, the inbox marker must roll back so the broker can redeliver.

If a consumer needs to call an external service (e.g., sending an email), do not mark the inbox complete and then send the email inside the same database transaction assuming the two systems are atomic. Write another outbox record in the consumer transaction; a worker sends the email using a stable idempotency key or the provider's dedup mechanism.

## 7. Event Contracts Must Be Stable

- **Event names in business language:** OrderPlaced, not named after an ORM class or topic name.
- **Minimal payload:** carry only data consumers need; avoid publishing personal/sensitive information if unnecessary.
- **Schema version:** when changing structure, define backward compatibility and how consumers read older versions.
- **Ordering:** brokers guarantee ordering only within a specific scope (typically partition/key); if per-aggregate ordering matters, use aggregate ID as the message key and include a sequence/version.
- **Immutable events:** events describe facts that have occurred; do not mutate old events to reflect new state.
- **Do not emit internal objects:** adapters map domain events to public envelopes, never directly serializing entities or lazy proxies.

An event is a fact that has happened; a command is a request to do something. Do not name an unaccepted request OrderPlaced. If you need to announce an order placement request, that is PlaceOrderRequested and carries different semantics.

## 8. Testing Critical Boundaries

### Domain Test

~~~java
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
@Test
void placingDraftOrderCreatesDomainEvent() {
    var order = new Order("o-1", "c-1", 2500, "VND");

    var event = order.place(
        "evt-1", Instant.parse("2026-12-10T10:00:00Z")
    );

    assertEquals("o-1", event.orderId());
    assertEquals("evt-1", event.eventId());
    assertEquals(Order.Status.PLACED, order.status());
}

@Test
void placingAlreadyPlacedOrderDoesNotCreateAnotherEvent() {
    var order = new Order("o-1", "c-1", 2500, "VND");
    order.place("evt-1", Instant.EPOCH);

    assertThrows(
        IllegalStateException.class,
        () -> order.place("evt-2", Instant.EPOCH)
    );
}
}
~~~

### Application Test

Use a fake OrderPersistence to verify that the use case calls saveAndEnqueue exactly once with the PLACED aggregate and an event sharing the same order ID. When the domain rejects the state transition, the port must not be called.

### Required Integration Tests

| Scenario | Evidence |
| --- | --- |
| Saving aggregate succeeds | Both order and outbox row exist after commit |
| Writing outbox fails | Order rolls back, no half-baked state |
| Relay publishes then crashes before marking | Next run resends the same event ID |
| Consumer receives same event twice | Projection is updated only once |
| Two consumers process concurrently | Inbox unique constraint allows only one application |
| Consumer fails mid-processing | Inbox marker and projection both roll back |

Mock brokers can verify that the adapter calls the right API, but they do not prove delivery guarantees, ACK timing, or real transactions. Use an appropriate database/broker test environment for integration cases.

## 9. Common Design Mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Entity calls KafkaTemplate/RabbitTemplate | Domain depends on broker and has side effects inside entity | Entity returns domain event; adapter publishes message |
| Publishing before database commit | Consumers see events for uncommitted data | Transactional outbox |
| Writing database then publishing directly | Events can be lost when broker fails | Outbox in the same transaction |
| Believing broker exactly-once solves everything | Side effects in databases/providers can still repeat | Inbox/dedup and idempotent side effects |
| Serializing ORM entities directly | Exposes internal schema, lazy loading, and coupling | Map events to versioned message DTOs |
| Using broker offset as event ID | Unstable across topics/partitions | Durable event ID in the outbox |

## Key Takeaways

**Aggregates record domain events; persistence adapters save events alongside state; relay adapters convert events into messages and send them to the broker.** Entities do not know the broker exists. The outbox protects the gap between database commit and publish; inbox/idempotency protects consumers against duplicate delivery.

This design typically provides at-least-once delivery with idempotent business processing. Test rollback, relay redelivery, and consumer deduplication against real infrastructure; do not claim exactly-once based solely on an ACK flag or a database transaction.
