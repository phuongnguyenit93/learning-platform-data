# Events Carrying Too Much Data

Events carrying too much data is an anti-pattern where a publisher puts nearly an entire entity, request, or object graph into the payload, even though most listeners only need a few pieces of information to react to the event. Large payloads increase inter-module coupling, serialization/deserialization overhead, storage size, and transmission cost; they can also expose sensitive data and cause consumers to act on a stale snapshot without realizing it.

In Spring Modulith, application events enable modules to communicate through business contracts. `@ApplicationModuleListener` allows receiving modules to process events asynchronously after commit; the Event Publication Registry tracks publications to transactional listeners. These mechanisms do not automatically make payloads lean or safe. Event design requires choosing only the data consumers need, preserving the meaning at publish time, and limiting what crosses module boundaries.

## 1. Recognizing the anti-pattern

An event typically becomes bloated when the publisher:

- Passes an entire JPA entity or aggregate into the event constructor.
- Serializes a full request DTO from a REST API, including UI-only fields.
- Attaches an entire object graph such as customer, address, payment, shipment, audit history, and attachment lists.
- Adds fields "just in case another consumer needs them" without a concrete use case.
- Uses a single shared event for all consumers with a payload that is a superset of every need.
- Embeds file contents, images, PDFs, or binary data directly in the event.
- Includes tokens, credentials, personal data, or payment details in the payload.

For example, the Order module publishes `OrderPlaced` with the full order object, customer profile, address, status history, payment data, and product images. Meanwhile, the Inventory listener only needs the order ID and line items; the Notification listener only needs the order ID and a few permitted display details.

```java
// Anti-pattern: event carries an entity graph and unrelated data.
public record OrderPlaced(
        Order order,
        Customer customer,
        Payment payment,
        List<Shipment> shipments,
        List<AuditEntry> history,
        byte[] invoicePdf
) {}
```

This event does not clearly express the contract that consumers are allowed to use. It forces listeners to understand the internal structure of multiple aggregates/entities and can drag along lazy relationships, persistence proxies, or sensitive data.

## 2. Why large payloads are harmful

| Consequence | Cause | Impact |
| --- | --- | --- |
| Increased coupling | Consumers depend on many fields and internal entity structures. | Changes in the source module can break many listeners. |
| High processing cost | Serializing, deserializing, copying, and allocating large objects. | CPU, heap, GC, and latency increase. |
| Bloated storage | Payloads are retained in the publication store, broker, retry store, DLQ, or archive depending on configuration. | Increases disk usage, backup size, and operational cost. |
| Data leakage | Events contain more fields than a consumer is authorized to access. | Expands blast radius if logs, brokers, or consumers are compromised. |
| Stale data | Large snapshots can become outdated before a listener processes them. | Consumers overwrite newer data or make decisions based on outdated state. |
| Hard to version | Many fields and nested objects create more contract breakage points. | Migrations and replays become complex. |
| Infrastructure limits | Brokers, HTTP bridges, or serializers enforce message size limits. | Publishing fails, requires chunking, or forces uncontrolled config bumps. |
| Hard to test | Fixtures must build many unrelated objects and relationships. | Tests become tied to implementation details and hard to read. |

Large payloads are not always wrong. A snapshot event may legitimately need substantial data to accurately reconstruct state at the time of occurrence. The problem arises when data is included merely for convenience, without a specific consumer, or without clear bounds on purpose, access control, and retention.

## 3. Events are business contracts, not database dumps

An event should describe something that has happened and carry enough information for consumers to fulfill their defined responsibilities. An event should not be an aggregate dump or an endpoint DTO.

Example of a lean event:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        Instant occurredAt,
        List<OrderLinePlaced> lines
) {}

public record OrderLinePlaced(
        UUID productId,
        int quantity
) {}
```

This event carries the identifier, version, and line-item data needed for the Inventory listener to reserve stock. It does not carry addresses, tokens, audit history, product images, or the Customer entity.

Before adding a field, answer:

1. Which consumer needs this field?
2. What decision or update does the consumer use this field for?
3. Is the field part of the event at publish time, or is it data that can be queried later?
4. Can an ID/reference be used instead of the full object?
5. Does the field expand data access permissions or create retention risks?
6. If the field is omitted, can the consumer fulfill its responsibility using another public contract?

If you cannot identify a specific consumer and purpose, do not add a field to an event just as a precaution.

## 4. Choosing data based on event semantics

Two needs are frequently confused:

- A consumer needs to know *what happened* at the time the event was created.
- A consumer needs to know the *current state* of an object when it begins processing.

These two needs are not the same. If an event represents a historical fact, the payload should hold the values needed to interpret that fact at the time it occurred. If a consumer needs current state, it can query the public API of the data-owning module using a reference.

For example, `OrderPlaced` may carry the unit price and quantity at order placement time if Billing needs to calculate based on the finalized snapshot. You should not pass only `orderId` and query the current price if product prices can change afterward. Conversely, an email notification listener may only need `orderId` and `customerReference`, then call a protected API to fetch current contact details.

| Need | Suitable data |
| --- | --- |
| Reconstruct fact at publish time | Minimal snapshot of immutable values required by business logic. |
| Read latest state | Aggregate ID/reference and public API/query. |
| Preserve change order | Aggregate ID along with aggregate version/sequence. |
| Prevent duplicate processing | Stable event ID. |
| Trace flows | Correlation ID/causation ID at the necessary metadata level. |
| Handle large files | Object reference with dedicated access control, checksum, and metadata. |

## 5. Replacing entities with explicit event DTOs

Do not publish JPA entities directly. Entities often contain bidirectional relationships, lazy proxies, persistence fields, mutable state, and internal data. Serializing an entity can accidentally load additional relationships or alter the payload whenever the database schema changes.

Instead, create a dedicated event record/DTO:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        BigDecimal totalAmount,
        String currency,
        Instant occurredAt
) {}
```

The publisher maps from the aggregate to the event contract:

```java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public ConfirmOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                order.getVersion(),
                order.getTotalAmount(),
                order.getCurrency(),
                clock.instant()
        ));
    }
}
```

An event DTO establishes a clear boundary: consumers see only the published fields. When an entity gains new relationships or internal fields, the contract does not silently bloat. When the contract changes, that change is deliberately reviewed and versioned.

## 6. Avoiding sensitive and unnecessary data

The larger the payload, the wider the data exposure surface. Events can pass through multiple listeners, publication persistence, brokers, retry stores, DLQs, logs, traces, and backups. Data such as passwords, access tokens, refresh tokens, private keys, session cookies, or CVVs should not be placed in events.

For personal or financial information, pass only the fields truly required by authorized consumers. References/tokens can be used instead of raw values, though a reference can still be identifying data if the system can link it back.

For example, instead of sending email and shipping address in every event:

```java
public record ShipmentRequested(
        UUID eventId,
        UUID orderId,
        UUID deliveryProfileReference,
        Instant requestedAt
) {}
```

The Shipping module uses its own service identity to call an API and fetch the permitted shipping details. The API must authenticate the consumer, check purpose-based authorization, and record an audit trail. Knowing `deliveryProfileReference` does not imply permission to read the underlying data.

If business rules require the exact address finalized at order placement time, the event may contain an approved minimal snapshot instead of querying current state. That decision should be explicitly documented in the contract.

## 7. Using references instead of object graphs

References keep events small and reduce coupling to the data-owning module's internal structure. A good reference is usually a stable ID or opaque reference, not a URL containing credentials or a long-lived signed URL.

| Passing full objects | Passing references |
| --- | --- |
| Consumers receive unnecessary fields as well. | Consumers only see the required identifier. |
| Payloads can go stale and are hard to version. | Consumers query data via current contract or requested snapshot/version. |
| Increases storage size and exposure scope. | Smaller payload; access control is enforced at the API. |
| Consumers depend on source object structure. | Consumers depend on public APIs and authorization policies. |

References have a trade-off: consumers must call another API, and the data may have changed since the event was published. If an exact snapshot is required, pass a minimal set of fields or a version reference so the consumer retrieves the exact version. Do not use references to avoid making a decision about consistency.

## 8. Splitting events by consumer purpose when needed

An event should not become a superset of every requirement just because it has multiple listeners. However, you should also not create a separate event for each listener if they all react to the same fact and use the same contract.

Distinguish between:

- **Domain event:** describes a fact within the domain, published by the source module for relevant internal modules.
- **Integration event:** a contract designed to cross process or organizational boundaries.
- **Projection event/snapshot:** carries selected data to build a specific read model.

For example, `OrderConfirmed` is a domain event with order ID, version, total amount, and currency. When sending to a shipping partner, create an integration event `ShipmentRequested` containing only permitted shipping data. Do not add email, payment details, and audit history to `OrderConfirmed` just because an integration consumer might want them.

If two consumers require very different data levels or access permissions, consider specialized events or API references. Ensure specialized events still reflect a clear fact/contract with an owner and a versioning policy.

## 9. Handling large payloads such as files and binary data

Do not embed images, PDFs, videos, or large blobs directly into application events. Binary payloads increase heap usage, serialization cost, transmission time, publication store size, and the risk of exceeding broker limits.

Instead, store the file in object storage or an appropriate document store, then publish a reference and minimal metadata:

```java
public record DocumentReady(
        UUID eventId,
        UUID documentId,
        String objectKey,
        String mediaType,
        long sizeBytes,
        String sha256,
        Instant createdAt
) {}
```

`objectKey` should not be a public URL or contain credentials. Consumers use a service identity to fetch the file through an authorized API/storage gateway. `sha256` enables integrity verification; `sizeBytes` and `mediaType` allow consumers to decide how to handle it before downloading.

The file storage and event publishing flow must handle consistency. If the file is saved but the source transaction rolls back, an orphan object can remain. If the event commits before the upload finishes, consumers receive an inaccessible reference. You can use upload states, an outbox, cleanup jobs, and a readiness confirmation step before publishing `DocumentReady`.

For very large files, consider streaming/chunking over a dedicated protocol. Do not split a file into thousands of small application events if the event bus is not designed as a data transfer channel.

## 10. Keeping events immutable and avoiding mutable data

Events should be immutable facts. If a publisher emits a mutable collection and continues modifying that collection, listeners may observe different contents depending on when they execute. With asynchronous listeners, this risk is especially likely if the payload holds references to mutable objects.

Use records and defensive copies:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        List<OrderLinePlaced> lines
) {
    public OrderPlaced {
        lines = List.copyOf(lines);
    }
}
```

Elements inside collections should also be immutable. `List.copyOf` only creates an unmodifiable collection; if the elements are mutable objects, consumers can still see mutations to those objects. Use immutable value objects/records for nested data.

## 11. Limiting payload size and depth

Set deliberate limits on:

- Maximum number of elements in collections.
- Object graph depth.
- String and metadata field sizes.
- Total serialized bytes.
- File reference metadata size.
- Number of events emitted for a single business operation.

Do not pick an arbitrary threshold and apply it blindly to every event. Determine limits based on transport, serializer, database, broker, SLOs, and memory consumption. Even for internal events that are not serialized, payloads still incur heap and GC costs; for persisted/externalized publications, account for serialized size as well.

You can measure serialized size in tests or adapter metrics, while avoiding logging full payloads for debugging. If limits are exceeded, consider shrinking the contract, splitting the business flow into meaningful events, or moving large data to object storage.

## 12. Impact on the Event Publication Registry

The Event Publication Registry tracks publications to transactional listeners. Depending on the persistence adapter and configuration, event data may be serialized and stored alongside publication state. Consequently, oversized payloads can increase database size, backup volume, read/write times, and cleanup cost.

Do not assume the registry only stores an event ID and tiny metadata. Verify the persistence adapter and serialization behavior in your application version. Also do not assume every application event is persisted durably if the application has not configured a corresponding persistent registry.

Key principles:

- Keep events small before publishing.
- Do not use the registry as a file store or historical event store.
- Monitor volume and age of incomplete publications.
- Set retention/cleanup aligned with recovery capabilities.
- Do not modify internal tables directly to strip large payloads or mark publications as completed.

## 13. Impact on brokers and retries

When events are externalized, large payloads increase network throughput, disk usage, replication traffic, and consumer deserialization time. Brokers may enforce message size limits; raising those limits solely to accommodate bloated events can put pressure on the entire cluster.

During retries or redeliveries, the same large payload may be read and transmitted repeatedly. DLQs also retain payloads, increasing storage usage and expanding data access scope. With file-reference events, retries only transmit small metadata; consumers download the file only when actually needed and according to their permissions.

If broker message sizes approach limits, inspect serializer framing, headers, and compression. Compression reduces bytes on the wire in some cases, but does not eliminate coupling, decompression overhead, heap usage, or sensitive data exposure. Do not treat compression as a payload design solution.

## 14. Consistency and data changing between publish and consume

Snapshot payloads and references create two different semantics:

- Snapshots preserve values as of the time the event occurred.
- References allow consumers to fetch data as of the time of processing.

Suppose `OrderPlaced` is published when a product's price is 100. A listener runs a few minutes later when the current price is 120. If the listener calculates an invoice from the current pricing API, it may use the wrong price compared to the finalized transaction. In this case, the event must carry the price and currency at order placement time or reference an immutable snapshot/version.

Conversely, a notification listener may need the customer's current display name, making an API lookup by reference appropriate. Contracts must clearly document whether consumers read snapshot state or current state.

Do not pass the entire object to avoid stale data; choose one of the two semantics and pass the exact amount of data needed to implement it.

## 15. Versioning when shrinking or splitting payloads

Removing a field from an event can be a breaking change if consumers are using that field. Shrinking a payload should be executed as a planned contract change:

1. Inventory consumers and the fields currently in use.
2. Publish a replacement API/reference or specialized event.
3. Update consumers so they no longer depend on the legacy field.
4. Optionally keep the old field during a transition period if the contract permits.
5. Monitor consumer versions and deserialization errors.
6. Remove the field after all consumers and retry/replay windows have been cleared.

If you change semantics or remove a required field, bump the schema version or create a new event type according to your versioning policy. Do not silently drop fields and wait for consumers to fail in production.

## 16. Testing event payloads

Tests should verify that events contain the exact data needed and do not carry unintended object graphs:

1. Events contain only fields belonging to the published contract.
2. No JPA entities, Hibernate proxies, or lazy collections appear in the payload.
3. No passwords, tokens, credentials, CVVs, or unnecessary personal data are present.
4. Collections are reasonably bounded and nested value objects are immutable.
5. Snapshots preserve the exact values at the time the business event occurred.
6. References point to protected APIs/resources and consumers hold appropriate permissions.
7. Large payloads/files use object storage references and checksums.
8. Serialization/deserialization preserves semantics and schema version.
9. Serialized size stays within defined limits.
10. Retries/replays do not require a new event ID or cause duplicate side effects.

Example unit test capturing an event:

```java
@Test
void publishesMinimalOrderPlacedEvent() {
    UUID orderId = UUID.randomUUID();
    Order order = orderWithTwoLines(orderId);

    when(orders.findById(orderId)).thenReturn(Optional.of(order));

    service.place(orderId);

    ArgumentCaptor<OrderPlaced> captor =
            ArgumentCaptor.forClass(OrderPlaced.class);
    verify(events).publishEvent(captor.capture());

    OrderPlaced event = captor.getValue();
    assertThat(event.orderId()).isEqualTo(orderId);
    assertThat(event.lines()).hasSize(2);
    assertThat(event.lines()).allSatisfy(line -> {
        assertThat(line.productId()).isNotNull();
        assertThat(line.quantity()).isPositive();
    });
}
```

This test illustrates contract verification at the publisher level. You can add contract tests for serializers and integration tests for brokers when events are externalized. There is no need to assert the absence of every other field via reflection when contract tests/record types already make the schema explicit; focus on verifying the payload and behavior consumers rely on.

## 17. Observing payload size and quality

Metrics to monitor:

- Serialized payload size by event type.
- Count of events exceeding warning thresholds.
- Serialization/deserialization duration.
- Publication persistence size or registry table size depending on adapter.
- Broker message size, throughput, and consumer processing latency.
- Deserialization error rates and payload-related retries.

Metric tags should only use low-cardinality dimensions such as event type, schema version, and outcome. Do not use event ID, order ID, or customer ID as metric tags. Do not log full payloads to measure size; measure byte counts at the serializer/adapter and record only necessary metadata.

When payload size spikes after a deployment, check schema changes, nested relationships, collection growth, and serializer configuration. Compare p50/p95/p99 percentiles rather than looking only at averages, because a subset of events may contain unusually large collections.

## 18. Checklist for designing lean events

- [ ] Events describe a clear business fact.
- [ ] Every field has a concrete consumer and specific purpose.
- [ ] Full entities, request DTOs, or object graphs are not passed.
- [ ] Explicit choice between a publish-time snapshot and a reference to current state.
- [ ] Essential event ID, aggregate ID/version, and timestamp are preserved.
- [ ] Only minimal, immutable value objects are carried.
- [ ] Credentials and unnecessary sensitive data are excluded from payloads.
- [ ] Authorized APIs/references are used for additional queried data.
- [ ] Large files/blobs live in object storage; events carry only metadata/references.
- [ ] Limits are defined for collections, depth, and serialized size.
- [ ] Specialized events are created when consumers have distinct purposes or permissions.
- [ ] Contract changes are versioned and backward compatibility for older messages is maintained when needed.
- [ ] Payloads, serialization, size, and retry side effects are tested.
- [ ] Payload size is observed without logging sensitive data.

Events carrying too much data blur module boundaries, increase operational costs, and widen security exposure. In Spring Modulith, lean event DTOs allow publishers to announce accurate business facts, listeners to depend only on the contracts they need, and the Event Publication Registry/broker to store payloads at a reasonable size. Choose snapshots when consumers need the truth at publish time, use references when current state is needed, keep large files out of messages, and test contracts so every event carries only purposeful data.
