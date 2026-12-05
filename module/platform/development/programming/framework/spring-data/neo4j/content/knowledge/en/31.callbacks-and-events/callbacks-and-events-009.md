# Designing Retryable Event Processing Without Duplicate Side Effects

In a Spring Data Neo4j application, saving an entity can trigger callbacks, emit domain events, or initiate external work such as sending emails, updating other systems, and publishing messages. When a transaction retries, a message is redelivered, or a worker restarts after a failure, the same business operation may be processed multiple times. If every attempt sends an email, deducts money, or inserts a new record, the system will produce duplicate side effects.

To handle events safely under retries, separate graph mutations from side effects, assign stable identifiers to events, persist events in the same transaction as business data, and design idempotent consumers. For external integrations, a transactional outbox combined with an inbox/idempotency strategy is a practical pattern for achieving at-least-once delivery without duplicating business side effects.

## 1. Why can callbacks and events be invoked multiple times?

Spring Data Neo4j (SDN) callbacks serve steps in the mapping and persistence lifecycle, such as before an entity is bound into the graph or after an entity is read. They are suited for normalizing data, populating derived values, or transforming object state during mapping.

Application events and domain events represent something that happened in the domain, such as `OrderCreated` or `InventoryReserved`. Listeners can react by sending notifications or initiating downstream work.

These mechanisms have distinct lifecycles:

| Mechanism | Timing | Should be used for |
|---|---|---|
| Entity callback such as `BeforeBindCallback` or `AfterConvertCallback` | During mapping/persistence | Normalizing entities, setting derived fields, checking local data |
| Application event | When the application publishes an event | Signaling between components within the same application |
| `@TransactionalEventListener` | At a transaction phase, typically after commit | Reacting after graph changes have committed |
| Transactional outbox | Event is persisted alongside business data | Durable communication with brokers or external systems |

Never assume a callback or listener runs only once. A transaction can roll back and retry; a repository can be invoked again; a listener can receive duplicate messages; a worker can crash mid-flow. Therefore, callbacks must be pure and repeatable, while event handlers require an idempotency strategy.

## 2. Keep entity callbacks pure and repeatable

Persistence callbacks should stay focused on the entity being mapped. For instance, a callback can normalize a product code before binding:

```java
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
public class ProductCodeCallback implements BeforeBindCallback<Product> {

    @Override
    public Product onBeforeBind(Product product) {
        product.setSku(product.getSku().trim().toUpperCase());
        return product;
    }
}
```

Trimming and uppercasing can run repeatedly and still yield the same outcome. This is a crucial callback property: the same input entity yields the same normalized state without creating extra external effects.

Do not send emails, make HTTP calls, publish messages, charge money, or write irreversible business audit logs from `BeforeBindCallback`, `AfterSaveCallback`, or other mapping callbacks. Callbacks may be invoked inside an uncommitted transaction; if the transaction rolls back, external side effects do not automatically roll back with Neo4j.

If you need to notify that an order was created successfully, emit a domain event in the use case and handle it in the appropriate transaction phase. Do not use persistence callbacks as a durable messaging mechanism.

## 3. What does @TransactionalEventListener(AFTER_COMMIT) solve?

By default, Spring application events are handled by listeners as soon as the event is published. If an event is published inside a transaction, a regular listener may run before the transaction commits. If the transaction subsequently rolls back, the listener's side effect has already occurred while the Neo4j data does not exist.

`@TransactionalEventListener` binds a listener to a transaction phase. With `TransactionPhase.AFTER_COMMIT`, the listener is invoked only after the transaction commits successfully:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String customerEmail) {
}
```

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public Order create(CreateOrder command) {
        Order order = orders.save(Order.from(command));

        events.publishEvent(new OrderCreatedEvent(
                command.commandId() + ":order-created",
                order.getOrderId(),
                order.getCustomerEmail()));

        return order;
    }
}
```

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderNotificationListener {

    private final MailGateway mailGateway;

    public OrderNotificationListener(MailGateway mailGateway) {
        this.mailGateway = mailGateway;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreatedEvent event) {
        mailGateway.sendOrderConfirmation(
                event.customerEmail(),
                event.orderId());
    }
}
```

If the transaction rolls back, the `AFTER_COMMIT` listener is not invoked. If no transaction is active, a transactional listener does not run by default; `fallbackExecution = true` can change this behavior, but requires careful consideration because the event is then no longer protected by a transaction phase.

If the listener needs to write additional Neo4j data after commit, open a new transaction for that write, such as with `@Transactional(propagation = Propagation.REQUIRES_NEW)` on a service invoked through a Spring proxy. The original transaction has already committed; writes occurring after commit cannot rely on it to commit more changes.

### AFTER_COMMIT is not a durable queue

`@TransactionalEventListener(AFTER_COMMIT)` solves ordering: side effects begin only after commit. It does not guarantee the event is persisted for reprocessing if the process stops right after commit before the listener completes. A synchronous listener can throw an error after data has committed; that error cannot roll back the already-finished transaction. Asynchronous listeners also lack built-in durable retries.

Consequently, `AFTER_COMMIT` is suitable for in-application secondary tasks when event loss is acceptable or another recovery mechanism exists. For critical emails, payments, message brokers, or integrations requiring durable delivery, use an outbox.

## 4. Transactional outbox: persisting events alongside business data

An outbox bridges the gap between two operations that cannot commit atomically together: writing data to Neo4j and publishing a message to a broker.

Instead of publishing directly during the transaction, the application writes an outbox node in the same transaction as the business change. A separate worker reads unsent events, publishes them to the broker, and marks them sent only after broker acknowledgment.

```mermaid
flowchart TD
    A[Create order command] --> B[Neo4j transaction]
    B --> C[Save Order]
    B --> D[Save OutboxEvent]
    C --> E{Commit?}
    D --> E
    E -->|Rollback| F[Neither Order nor OutboxEvent exists]
    E -->|Commit| G[Outbox worker reads PENDING]
    G --> H[Publish message]
    H --> I[Broker acknowledges]
    I --> J[Mark PUBLISHED]
    J --> K[Consumer handles idempotently]
```

If the order-creation transaction rolls back, the outbox event rolls back too. If the transaction commits, the event remains in the graph so the worker can deliver it even after an application restart.

### OutboxEvent node model

Events can be stored as standalone nodes:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("OutboxEvent")
public class OutboxEvent {

    @Id
    private String eventId;

    private String eventType;
    private String aggregateId;
    private String payloadJson;
    private String status;
    private int attempts;
    private Instant createdAt;
    private Instant nextAttemptAt;
    private Instant publishedAt;
    private String lastError;

    protected OutboxEvent() {
    }

    public OutboxEvent(String eventId,
                       String eventType,
                       String aggregateId,
                       String payloadJson,
                       Instant now) {
        this.eventId = eventId;
        this.eventType = eventType;
        this.aggregateId = aggregateId;
        this.payloadJson = payloadJson;
        this.status = "PENDING";
        this.attempts = 0;
        this.createdAt = now;
        this.nextAttemptAt = now;
    }

    public String getEventId() { return eventId; }
    public String getEventType() { return eventType; }
    public String getAggregateId() { return aggregateId; }
    public String getPayloadJson() { return payloadJson; }
}
```

`payloadJson` is a serialized JSON string. Neo4j properties do not directly store arbitrary nested maps; if you need structured payloads, serialize to a string or model separate flat properties. Do not store secrets such as tokens or sensitive payment details in the outbox if the worker does not need them.

Create a uniqueness constraint so each event ID has at most one outbox record:

```cypher
CREATE CONSTRAINT outbox_event_id IF NOT EXISTS
FOR (e:OutboxEvent)
REQUIRE e.eventId IS UNIQUE;
```

### Writing Order and OutboxEvent in the same transaction

```java
import java.time.Instant;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreatedPayload(String orderId, String customerEmail) {
}

@Service
public class OrderCommandService {

    private final OrderRepository orders;
    private final OutboxEventRepository outbox;
    private final ObjectMapper objectMapper;

    public OrderCommandService(OrderRepository orders,
                               OutboxEventRepository outbox,
                               ObjectMapper objectMapper) {
        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public Order create(CreateOrder command) {
        Order order = orders.save(Order.from(command));

        String eventId = command.commandId() + ":order-created";
        String payload = serialize(new OrderCreatedPayload(
                order.getOrderId(),
                order.getCustomerEmail()));

        outbox.save(new OutboxEvent(
                eventId,
                "OrderCreated",
                order.getOrderId(),
                payload,
                Instant.now()));

        return order;
    }

    private String serialize(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize outbox event", ex);
        }
    }
}
```

Minimal outbox repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface OutboxEventRepository
        extends Neo4jRepository<OutboxEvent, String> {
}
```

`OrderRepository` and `OutboxEventRepository` must share the same Neo4j `Driver` and transaction manager so both `save` calls participate in the same transaction. If serialization fails or saving the outbox fails, the transaction rolls back the order as well. In the example, `commandId` is generated at the request boundary and stays constant across all retries; do not generate a fresh random event ID on each retry of the same command.

Command idempotency and event idempotency are two distinct layers. If a client resends the same command, the system also needs a lock/constraint on `commandId` or a request idempotency key so it does not create a second order before creating the outbox entry.

## 5. Outbox publisher worker and bounded retries

The worker reads due events, sends messages to the broker, and marks `PUBLISHED` only after receiving successful acknowledgment. Never mark an event sent before publishing; if the process crashes between the two operations, the event disappears from the queue even though the broker never received it.

Single-event dispatch flow:

```java
public void dispatch(OutboxEvent event) {
    try {
        broker.publish(
                event.getEventId(),
                event.getEventType(),
                event.getPayloadJson());

        outboxWriter.markPublished(event.getEventId(), Instant.now());
    } catch (TransientBrokerException ex) {
        outboxWriter.scheduleRetry(
                event.getEventId(),
                nextAttempt(event),
                ex.getMessage());
    }
}
```

This is an orchestration outline; `broker.publish` must wait for broker acknowledgment according to the actual API. `markPublished` and `scheduleRetry` should run in separate short Neo4j transactions, without holding a database transaction open while waiting on the network.

Common statuses:

| Status | Meaning |
|---|---|
| `PENDING` | Waiting to be published |
| `PROCESSING` | Claimed by a worker, with a lease if multiple workers are supported |
| `PUBLISHED` | Broker acknowledged receipt of the message |
| `FAILED` | Exceeded retry policy; requires dead-letter handling or intervention |

When running multiple workers or multiple application instances, do not simply read `PENDING` and process without a claiming mechanism. Two workers could pick up the same event. Claim atomically via transaction/lease, set `leaseUntil`, verify the worker owns the claim before updating, and allow reclaiming expired leases. Claim designs must be tested under concurrency on the target Neo4j version; do not assume a `MATCH ... LIMIT` query automatically provides `SKIP LOCKED` semantics like some relational databases.

### Backoff and dead-lettering

Do not retry in a tight loop without pause. Use exponential backoff with jitter:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

Duration nextAttempt(int attempts) {
    long baseSeconds = 2L;
    long maxSeconds = 15 * 60L;
    long exponential = Math.min(maxSeconds,
            baseSeconds * (1L << Math.min(attempts, 20)));
    long jitter = ThreadLocalRandom.current().nextLong(0, 4);
    return Duration.ofSeconds(exponential + jitter);
}
```

After a maximum number of attempts, transition the event to `FAILED` or a dead-letter store for investigation. Classify errors: transient failures like timeouts or network glitches can be retried; invalid data or incompatible schemas require fixing payloads or consumers and should not retry indefinitely.

## 6. Why can an outbox still publish duplicates?

An outbox ensures an event is not lost between Neo4j commit and when a worker begins sending. However, it cannot commit atomically with the broker inside an ordinary transaction.

Suppose a worker executes:

1. Sends event `E-100` to the broker.
2. Broker acknowledges receipt.
3. Process crashes before updating the outbox to `PUBLISHED`.
4. Worker restarts, sees the event is still `PENDING`, and resends `E-100`.

This is duplicate delivery. Hence an outbox typically provides at-least-once semantics. Every retry must reuse the same `eventId`; consumers rely on that ID to skip duplicate processing. Never generate a new event ID per publish attempt.

Do not claim a system has exactly-once side effects merely because it uses an outbox. Exactly-once across Neo4j, a broker, and external systems requires a very different distributed protocol; practical designs usually combine at-least-once delivery with idempotent processing.

## 7. Inbox pattern: preventing duplicate event processing

Consumers can record processed event IDs in an inbox. Create a uniqueness constraint:

```cypher
CREATE CONSTRAINT inbox_event_id IF NOT EXISTS
FOR (i:InboxEvent)
REQUIRE i.eventId IS UNIQUE;
```

For consumers updating the same Neo4j database, recording the inbox entry and applying business changes must occur in the same transaction. You can use `MERGE` with a per-delivery token so only the transaction that creates the inbox node proceeds:

```cypher
MATCH (o:Order {orderId: $orderId})
MERGE (i:InboxEvent {eventId: $eventId})
ON CREATE SET i.claimToken = $claimToken,
              i.receivedAt = datetime()
WITH o, i
WHERE i.claimToken = $claimToken
SET o.status = 'CONFIRMED'
REMOVE i.claimToken
RETURN o.orderId AS orderId;
```

`claimToken` is a fresh UUID per consumer message delivery. With a uniqueness constraint on `eventId`, the first delivery creates the inbox node and performs the update in the same transaction; when the transaction commits, the token is removed while the inbox event remains. When a message is redelivered, `MERGE` matches the existing inbox node, does not set the new token, therefore fails the `WHERE` filter and does not update the order again.

If the business operation fails, the entire transaction rolls back, including creating the inbox node; the broker can redeliver the message. This is why the inbox record and the business update must share the same transaction. Inspect empty results to distinguish whether the event was already processed or the order does not exist; those two cases may require different metrics or logs.

If the consumer updates an external system outside Neo4j, a Neo4j inbox cannot atomically commit alongside side effects in that system. Use an idempotency key supported by the target API, an inbox/outbox in the target system, or a reconciliation process. Do not rely on checking an inbox and then calling an external API as if those two steps were atomic.

## 8. Idempotency for external side effects

For emails, payments, or HTTP APIs, derive a stable idempotency key from the event ID:

```java
paymentGateway.capture(
        paymentRequest,
        event.eventId());
```

If the payment provider supports idempotency keys, multiple requests with the same key are processed by the provider as a single logical request. Reuse the exact same key across every retry; do not generate a new UUID on each attempt.

For email providers without idempotency support, you can persist a delivery record keyed by `eventId` to avoid duplicates from internal retries, though a crash window still remains between when the provider accepts the email and when the application marks it sent. Absolute zero-duplicate guarantees are impossible if the provider offers neither idempotency nor status lookup. Consider providers with idempotency keys, webhooks/receipts, or reconciliation jobs.

For irreversible side effects, distinguish:

- **Idempotent operation:** calling multiple times with the same key yields the same logical outcome.
- **Deduplication:** recognizing an already-processed event ID and skipping subsequent attempts.
- **Compensation:** executing a compensating business action when an already-executed side effect cannot be rolled back.

These three techniques complement one another rather than replacing one another.

## 9. How should callbacks, domain events, and outbox work together?

A typical processing flow:

1. Service receives a command and checks the idempotency key.
2. Inside a Neo4j transaction, save the aggregate and outbox event with a stable event ID.
3. Transaction commits; business data and outbox persist together.
4. Worker reads the outbox and publishes the message; marks `PUBLISHED` only after broker acknowledgment.
5. Consumer receives the message, checks the inbox/event ID, and applies changes in the target transaction.
6. On redelivery, the consumer recognizes the previously seen event and skips already-completed side effects.
7. On transient errors, retry with backoff; if retries are exhausted, move to dead-letter for investigation.

Entity callbacks perform only local, safely repeatable transformations. `@TransactionalEventListener(AFTER_COMMIT)` may wake up a worker or update non-critical caches, while the outbox remains the durable source of truth for crash recovery.

## 10. Common errors

| Mistake | Consequence | Resolution |
|---|---|---|
| Sending emails in `BeforeBindCallback` or `AfterSaveCallback` | Emails may be sent even if the transaction rolls back or callback re-runs | Keep callbacks pure; emit events/outbox in the service |
| Using a plain `@EventListener` for events inside a transaction | Listener may run before commit | Use `@TransactionalEventListener(AFTER_COMMIT)` or an outbox |
| Assuming `AFTER_COMMIT` is a durable queue | Process crash after commit can lose work | Write outbox in the same transaction |
| Publishing and marking `PUBLISHED` before broker acknowledgment | Messages can be lost if publishing fails | Wait for acknowledgment before marking |
| Publishing succeeds but process crashes before marking | Broker receives duplicate messages on retry | Keep event IDs stable and make consumers idempotent |
| Generating a new UUID on every retry | Deduplication fails to recognize the same event | Derive a stable ID from the originating command/event |
| Calling `existsById()` before writing inbox | Two concurrent consumers can both see it as non-existent | Use uniqueness constraints and atomic claim/merge |
| Writing inbox in a different transaction from business updates | Can mark processed even if side effects roll back | Write inbox and business state in the same transaction |
| Retrying fixed data errors indefinitely | Queue backs up and generates continuous load | Classify errors, bound retries, and dead-letter |
| Holding Neo4j transaction open while calling broker | Long locks, higher contention, and no distributed transaction | Publish outside the transaction; update status in short transactions |
| Assuming outbox provides exactly-once delivery | A duplicate window still exists after broker acknowledgment | Design for at-least-once + idempotent consumers |

## 11. Testing retries and idempotency

Tests should simulate crash points and duplicate message deliveries, not just the happy path.

| Scenario | Expectation |
|---|---|
| Order-creation transaction rolls back | Neither `Order` nor `OutboxEvent` exists |
| Transaction commits | Exactly one `Order` and one event for that event ID exist |
| Worker publish hits transient error | Event remains pending retry with a new `nextAttemptAt` |
| Broker receives message but worker crashes before marking `PUBLISHED` | Event can be republished with the same event ID |
| Consumer receives the same event twice | Business state changes only once |
| Consumer errors before commit | Both inbox and business update roll back; message can be retried |
| Exceeds max retry count | Event transitions to `FAILED`/dead-letter with diagnostic details |

Example testing an idempotent consumer by delivering the same event twice:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class ConsumerIdempotencyTest {

    @Autowired Consumer consumer;
    @Autowired ReactiveOrderRepository orderRepository;
    @Autowired ReactiveInboxEventRepository inboxRepository;

    @Test
    void processesSameEventOnlyOnce() {
        OrderCreatedEvent event = new OrderCreatedEvent(
                "CMD-901:order-created",
                "O-901",
                "customer@example.test");

        StepVerifier.create(consumer.handle(event).then(consumer.handle(event)))
                .verifyComplete();

        StepVerifier.create(orderRepository.findById("O-901"))
                .assertNext(order -> assertThat(order.getStatus()).isEqualTo("CONFIRMED"))
                .verifyComplete();

        StepVerifier.create(inboxRepository.countByEventId(event.eventId()))
                .expectNext(1L)
                .verifyComplete();
    }
}
```

This snippet illustrates a reactive consumer; if using imperative repositories, write the corresponding test for the return types. Beyond final state, verify the invocation count on fake gateways or brokers to confirm side effects are not repeated within the scope controlled by the application.

For external APIs, use stubs that support idempotency keys and simulate timeouts after the target has processed the request but before the client receives the response. This scenario readily exposes bugs where retries generate new keys.

## 12. Practice exercises

Build an order-creation and notification flow:

1. Create a uniqueness constraint on `OutboxEvent.eventId`.
2. Create a `@Transactional` service saving `Order` and `OutboxEvent` in the same transaction.
3. Use `commandId` as the basis for generating a stable event ID.
4. Build a worker reading `PENDING` events, publishing them, and marking `PUBLISHED` only after broker acknowledgment.
5. Simulate a crash after broker receipt but before updating outbox status; verify the message can be redelivered.
6. Create `InboxEvent` with a uniqueness constraint and process messages in the same transaction as business mutations.
7. Send the same event twice and verify the consumer updates business state only once.
8. Add exponential backoff, jitter, max retry limits, and dead-letter status.
9. Write tests for rollback, retries, duplicate delivery, and failures after an external API has already executed the side effect.

After this exercise, be able to explain why `AFTER_COMMIT` does not replace an outbox, why an outbox can still deliver duplicate messages, how inbox/idempotency keys prevent duplicate business effects, and the limits of exactly-once guarantees when calling external systems.

## Conclusion

To handle events safely under retries, keep entity callbacks pure and repeatable, use `@TransactionalEventListener(AFTER_COMMIT)` when you only need post-commit reactions, and use a transactional outbox when events must be stored durably. Assign stable event IDs, publish with at-least-once semantics, wait for broker acknowledgment before marking sent, record consumer inboxes in the same transaction as business mutations, and enforce idempotency keys or reconciliation for external APIs. Bounded retries, backoff, and dead-lettering help the system recover without duplicating side effects.

## References

- [Spring Framework – Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Data Neo4j – Lifecycle Events](https://docs.spring.io/spring-data/neo4j/reference/lifecycle-events.html)
- [Spring Data Commons – Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html)
- [Martin Fowler – Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html)
- [Idempotent Consumer pattern](https://microservices.io/post/microservices/patterns/2020/10/16/idempotent-consumer.html)
