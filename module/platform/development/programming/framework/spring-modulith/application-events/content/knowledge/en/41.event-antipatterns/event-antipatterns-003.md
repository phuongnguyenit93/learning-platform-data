# Events Coupled to Entities

In Spring Modulith, application events are communication contracts between modules. A common anti-pattern is publishing a JPA entity directly as an event, or letting an event hold references to an entity and its relationships. This makes listeners depend on the persistence model, can trigger lazy loading outside a transaction, exposes internal module structure, and produces payloads that are difficult to serialize.

An event should describe a business occurrence using immutable data with clear meaning for consumers. Typically, create a dedicated event DTO containing identifiers, version, and necessary values; do not use a Hibernate-managed entity as a communication contract.

## 1. Anti-pattern: publishing a JPA entity directly

For example, the Orders module loads an order, changes its state, and publishes the entity itself:

~~~java
@Transactional
public void confirm(UUID orderId) {
    Order order = orders.findRequired(orderId);
    order.confirm();

    events.publishEvent(order);
}
~~~

A listener receives the entity and reads its associations:

~~~java
@ApplicationModuleListener
void on(Order order) {
    String customerEmail = order.getCustomer().getEmail();
    var lines = order.getLines();
    // Update projection or call another service.
}
~~~

The code looks short, yet it turns the `Order` entity into a contract between publisher and listener. The listener learns the persistence class, association names, how Hibernate loads relationships, and the table structure of the Orders module. When the entity changes for storage reasons, consumers may have to change even if the business logic has not changed.

## 2. Why entity-coupled events are dangerous

### 2.1. Lazy loading and the persistence context

JPA commonly loads associations lazily. When a listener runs asynchronously after the publishing transaction commits, the original persistence context may already be closed. Accessing `order.getCustomer()` or `order.getLines()` can then throw `LazyInitializationException`.

Even when the listener runs in its own transaction, an entity passed through an event can still be a detached object or a proxy bound to an old persistence context. Accessing associations can fail or trigger unexpected queries.

### 2.2. Hidden queries and N+1

A listener processing a list of events might touch each lazy association. What initially looks like a single query ends up firing many more queries for customer, lines, product, or address. As data grows, the listener slows down, holds connections longer, and builds up a backlog.

### 2.3. Reference cycles and hard-to-serialize payloads

Entities often have bidirectional relationships—for example, `Order` references `Customer`, and `Customer` has a list of `Order`s. Serializers can hit reference cycles, generate huge payloads, or require special Jackson configuration. Hibernate proxies and persistent collections may also fail to serialize in the format consumers expect.

### 2.4. Entities are mutable state

An entity can continue changing within a transaction or be unexpectedly mutated by a listener. An event should represent a fact that occurred at a point in time; if the payload holds a reference to a mutable object, the event's meaning becomes unclear and hard to reproduce on retry.

### 2.5. Module boundary leakage

Entities reflect the storage model and internal rules of their owning module. Consumers should not depend on entity classes, associations, or internal repositories of another module. If the entity changes, consuming modules are dragged along, losing the decoupling benefit of application events.

### 2.6. Data and security risks

Entities may contain fields not meant for consumers, such as personal details, payment data, internal notes, or persistence-specific attributes. Publishing the whole entity easily leaks unnecessary data into logs, brokers, retry topics, or external systems.

## 3. Event DTOs describe business events

Define a dedicated type for the event. For example, `OrderConfirmed` describes that an order has been confirmed, not how the `Order` entity is stored:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        UUID customerId,
        BigDecimal totalAmount,
        String currency) {
}
~~~

Records express immutability at the reference level: components cannot be reassigned after creation. Use immutable value types such as `UUID`, `Instant`, `String`, `BigDecimal`, and immutable value objects. For collections, create an immutable copy such as `List.copyOf(lines)`; do not put Hibernate's `PersistentCollection` into an event.

An event should carry enough data for consumers to perform their responsibilities, without carrying the entire aggregate graph. Include only fields that are necessary, meaningful, and permitted to cross module boundaries.

## 4. Creating events from aggregates inside the transaction

The publisher can extract the required values from the aggregate while the persistence context is still valid, then construct the event DTO:

~~~java
import java.time.Clock;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findRequired(orderId);
        order.confirm();

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.id(),
                order.version(),
                clock.instant(),
                order.customerId(),
                order.totalAmount(),
                order.currency()));
    }
}
~~~

The event is built from business state inside the transaction, yet holds no reference to the entity. With Spring Modulith, listeners using `@ApplicationModuleListener` can process asynchronously after the source transaction commits according to the framework's semantics. The listener receives a payload independent of the publisher's persistence context.

## 5. Listeners process DTOs instead of entities

The consumer depends only on the event contract:

~~~java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderProjectionListener {

    private final OrderProjectionService projection;

    OrderProjectionListener(OrderProjectionService projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projection.apply(
                event.eventId(),
                event.orderId(),
                event.aggregateVersion(),
                event.occurredAt(),
                event.customerId(),
                event.totalAmount(),
                event.currency());
    }
}
~~~

The listener does not need to know that `Order` is an entity, which table stores it, or how `Customer` is mapped. When the Orders module changes JPA relationships while preserving the event contract, the consumer needs no changes.

## 6. When to send an ID vs. when to send a snapshot

There is no rule that every event should contain only an ID. Choose the payload based on business meaning and consumer needs:

| Data style | When to use | Notes |
| --- | --- | --- |
| Aggregate ID only | Consumer needs to look up current state via the data-owning module's API | Retrieved data may have changed since the event was emitted |
| ID and snapshot of required fields | Consumer needs to know the exact values at the time the event occurred | Include only meaningful fields permitted to be shared |
| Small, immutable value objects | Values are part of the business fact, e.g., currency or shipping address at order placement | Ensure stable data types that are serializable |
| Full entity/aggregate graph | Should not be used as an event contract | Causes coupling, lazy loading, large payloads, and storage model leakage |

For example, `OrderConfirmed` should include `totalAmount` at confirmation time if a consumer builds historical reports. If a consumer only needs the current order status, you can send `orderId` and have it call an API published by the Orders module to read the latest data.

Do not send an ID and assume the consumer will see the exact state from when the event occurred. When a listener runs later, the aggregate may already have transitioned from CONFIRMED to CANCELLED. If the consumer needs historical data, the payload must carry a snapshot or a reference to a retrievable immutable version.

## 7. Do not access internal repositories of another module

An event DTO resolves entity coupling, but a consumer can still violate module boundaries by directly injecting an internal repository of the publishing module.

Undesirable example:

~~~java
@Component
class ShippingListener {

    private final OrderJpaRepository orderJpaRepository;

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        Order order = orderJpaRepository.findById(event.orderId())
                .orElseThrow();
        // Uses internal Orders entity.
    }
}
~~~

If the latest state is needed, use an application service or query API explicitly published by the owning module. Consumers depend on public contracts, not repository or entity implementations.

~~~java
import java.util.Optional;
import java.util.UUID;

public interface OrderQuery {
    Optional<OrderDetails> findDetails(UUID orderId);
}
~~~

`OrderDetails` here is a public read model/DTO defined by the Orders module. Consumers can use that API to fetch current data. If a historical snapshot is needed, take the information from the event instead of querying current state.

## 8. Internal events and integration events

Not every internal event needs to become an external contract. You can separate domain/application events used within a module from integration events published to other modules or external systems.

- **Internal events:** serve orchestration within a module; may use internal types if they do not cross boundaries and are not stored/serialized in a way that leaks implementation.
- **Integration events:** public contracts using independent DTOs with versioning, schemas, and compatibility policies.

For events externalized with Spring Modulith, treat the payload as a message contract that can be stored, serialized, retried, and consumed by another application version. Avoid placing JPA entities inside events annotated with `@Externalized`.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmedIntegrationEvent(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        BigDecimal totalAmount,
        String currency) {
}
~~~

This is an example of a dedicated integration contract. You can map from a domain event to an integration event at the module boundary to avoid leaking internal details. `@Externalized` marks an event for externalization; adapters and integration configuration still govern how messages are serialized, routed, and sent.

## 9. Avoiding events that carry entity collections

A variant of this anti-pattern is sending a list of entities or associations:

~~~java
import java.util.List;

public record OrderBatchConfirmed(
        List<Order> orders) {
}
~~~

This payload can carry hundreds of entities, bidirectional relationships, lazy proxies, and Hibernate-managed collections. It makes messages huge, hard to retry, hard to version, and couples consumers to the entire Orders model.

If the business process genuinely confirms multiple orders together, define an explicit contract:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record OrderBatchConfirmed(
        UUID batchId,
        Instant occurredAt,
        List<ConfirmedOrderSummary> orders) {

    public OrderBatchConfirmed {
        orders = List.copyOf(orders);
    }
}

public record ConfirmedOrderSummary(
        UUID orderId,
        long aggregateVersion,
        BigDecimal totalAmount,
        String currency) {
}
~~~

Include only the necessary values in the summary. For large batches, consider emitting one event per aggregate or emitting a batch-ready event with `batchId` so consumers fetch the data via a published API.

## 10. Entity changes should not change the event contract

Suppose the `Order` entity is refactored:

- Renaming the `customer` field to `buyer`.
- Extracting `totalAmount` into a `Money` value object.
- Moving the `lines` relationship to a separate table.
- Adding `@OneToMany`, `@ManyToOne`, or changing the fetch strategy.

If the event contains the entity, these persistence changes can cause compile errors or deserialization failures in consumers. With an independent event DTO, the module can change JPA mappings while keeping the existing contract intact.

Change the event DTO only when the business contract actually changes. When that happens, apply planned versioning and migration; do not let database schema changes automatically dictate event versions.

## 11. Idempotency and event snapshots

Event DTOs should include a stable `eventId`, aggregate ID, and version when consumers need to detect duplicates or out-of-order delivery. A listener can record processed events in the same transaction as updating its projection:

~~~java
@Transactional
public void apply(OrderConfirmed event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    projectionRepository.upsert(OrderSummary.from(event));
    processedEvents.save(new ProcessedEvent(event.eventId()));
}
~~~

This example assumes the duplicate check, projection update, and processed-event write occur in the same transaction; a unique constraint on `eventId` must guard against concurrent executions. If the listener calls an external API, the database transaction cannot roll back the remote side effect; an idempotency key is required on the target system.

Snapshots in events also require clear semantics. `totalAmount` is the amount at confirmation time, not the current amount if the order is adjusted later. Field names and event documentation should clearly specify the point in time, unit, currency, and meaning.

## 12. Testing to prevent entity-coupled events

Tests should prove that the event contract is independent of entities:

1. Publish the event and verify the listener receives a DTO with the expected data.
2. Close the persistence context or process the listener asynchronously to verify the payload requires no lazy loading.
3. Serialize and deserialize the event DTO to verify the contract can be stored or externalized.
4. Change fetch strategies or entity mappings in test fixtures and verify the event contract remains unchanged.
5. Verify the event contains no entities, Hibernate proxies, or persistent collections.
6. Verify consumers only use public APIs/DTOs and do not inject internal repositories of the publishing module.
7. Deliver the same event multiple times and verify idempotency.
8. Verify the payload contains no sensitive fields or data beyond consumer needs.

Serialization tests should use the actual serializer/converter from the integration path when events are externalized. Testing a Java record with a default `ObjectMapper` is not enough to prove the production adapter generates the expected wire contract.

## 13. Safe event design checklist

Before publishing an event, verify:

- The event describes a business fact that occurred, not a persistence entity.
- The payload uses DTOs/records and immutable values.
- It contains no JPA entities, Hibernate proxies, or persistent collections.
- It does not rely on lazy loading or the publisher's persistence context.
- It contains only fields consumers actually need and are authorized to receive.
- It includes event ID, aggregate ID/version, and timestamp when required by business logic.
- Snapshots and ID references have clear semantics.
- Consumers do not access internal repositories of the publishing module.
- Integration events have stable contracts/versions.
- Retries, replays, and serialization do not depend on Hibernate state.

## 14. Mistakes to avoid

- Publishing an entity directly with `events.publishEvent(order)`.
- Letting listeners read lazy associations after the source transaction ends.
- Setting `EAGER` on every relationship just so listeners can read the entity.
- Serializing an entity graph with Jackson annotations to mask cycles instead of designing an event contract.
- Putting a large collection of entities inside a single event.
- Using another module's entity class in a listener signature.
- Sending only an ID when consumers need a historical snapshot from when the event occurred.
- Sending excessive sensitive fields simply because the entity already holds them.
- Treating JPA mapping changes as event contract changes.

## Conclusion

Events coupled to entities are an anti-pattern because they tie communication contracts to persistence models, introduce lazy loading, serialization, and mutable-state risks, and violate module boundaries. In Spring Modulith, construct immutable event DTOs from the necessary business data inside the transaction so listeners process payloads independently of JPA. Choose between IDs and snapshots based on event semantics, use public APIs when current state is needed, and keep integration events stable through versioning. That way, entities can evolve inside a module while consumers continue operating against a clear contract.
