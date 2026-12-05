# Selecting Events for Externalization

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow modules to communicate without directly depending on each other. When an event is externalized, it crosses the application boundary so an external system or service can receive and react to it. Deciding which events to externalize therefore defines which parts of the domain model become an integration contract that other systems can rely on.

Not every application event should be sent outside. Externalize events that express a business fact meaningful to an external consumer, have a sufficiently stable data contract, and can be processed asynchronously. Events intended purely for internal coordination, containing unnecessary sensitive data, or lacking a specific consumer should remain inside the application.

## 1. Understanding externalized events properly

An application event is a notification scoped to the application. A module can emit an event for other modules to react without the publisher knowing which listeners will receive it. When externalizing, the application converts a selected event into a message that crosses a process or organizational boundary, typically via a message broker or an integration adapter.

Three types of information must be distinguished:

| Type | Purpose | Scope |
|---|---|---|
| Domain event | Records something meaningful that happened in the domain | The business model of the owning module or bounded context |
| Internal application event | Coordinates work between components or modules within the same application | Current application boundary |
| Integration event | Publishes a business fact as a contract for external consumers | External services, applications, or integration partners |

A domain event may serve as the source for creating an integration event, but the two concepts do not necessarily have to be the same class. Internal models often contain data types, property names, and rules meaningful only to the domain-owning module. Integration events need to be designed for independent consumers, with clear semantics and their own compatibility lifecycle.

For example, the Orders module might emit internal events when order state changes. The inventory and billing systems only need to know that the order was confirmed. An integration event can publish the **OrderConfirmed** fact with the order ID, confirmation timestamp, and the properties those consumers actually require.

Externalizing an event means committing to maintain a contract with consumers. When the event name, payload structure, or semantics change, consumers can be impacted even if they do not live in the same repository.

## 2. Start from consumers and business needs

Before marking an event for externalization, identify who will receive it and what they need to do afterward. Do not start with the question "which events can be sent to the broker?"; start with "which systems need to know which business facts?".

For each expected consumer, answer:

- Which module, service, application, or partner does the consumer belong to?
- Which business fact does the consumer need to react to?
- Can the consumer's task be performed asynchronously?
- What data does the consumer need to process without querying the internal database directly?
- If the same event is delivered again, can the consumer recognize it and handle it safely?
- Does the consumer require events in a specific order, or can it process them independently?
- Who owns the contract and communicates changes to consumers?

An event with multiple independent consumers usually has clear externalization value. However, the number of consumers is not the sole criterion. Even a single consumer may warrant an integration event if it sits outside the deployment or ownership boundary of the publishing module.

Examples:

| Business event | External consumer | Initial decision |
|---|---|---|
| Order confirmed | Inventory, billing, business analytics | Usually externalize |
| Invoice issued | Accounting, e-invoice gateway | Usually externalize |
| Shipping address normalized | No consumer needs it yet | Keep internal until needed |
| In-app cache refreshed | Only components within the same application | Do not externalize |
| Internal risk score recalculated | Used only by the risk module | Keep internal |
| Payment needs to be requested | Payment gateway receiving a directive | Usually a command/message requesting action, not an integration event describing a past fact |

Identifying concrete consumers helps scope the payload and prevents publishing data simply because it happens to be available on an internal event.

## 3. Event selection criteria

### 3.1. The event expresses a business fact that has occurred

Integration events should describe what has happened, typically phrased in the past tense: an order was confirmed, a payment was captured, an invoice was issued.

The event should have semantics independent of internal implementation. Consumers need to understand what the event states without reading the publisher's source code.

Prefer:

- **OrderConfirmed**: the order passed the confirmation step.
- **PaymentCaptured**: the payment has been collected.
- **InvoiceIssued**: the invoice has been issued.

Think carefully before using generic names like **EntityUpdated**, **StatusChanged**, or **ProcessFinished**. Consumers will struggle to tell which change is meaningful, what the before and after states were, and whether the event represents a business commitment or merely a technical change.

### 3.2. Consumers can act on the published contract

A good event provides enough context for the consumer to decide the next step. The payload does not have to contain the entire entity. It only needs the fields the consumer requires to process or look up permitted data.

For example, the inventory system might need the order ID, line items, quantities, and confirmed shipping address. The analytics system might only need the order ID, total amount, currency, and timestamp. Do not force both consumers to receive a bloated payload just because the publisher has a full object on hand.

If a consumer has to query back into an internal database to make sense of an event, the contract is too tightly coupled to implementation. Provide stable identifiers and a controlled query interface if consumers genuinely need extra data.

### 3.3. The event has a sufficiently stable lifecycle and semantics

An integration event may be retained in a broker, retried, or replayed after the publisher has deployed a new version. Therefore, payloads must remain compatible for as long as events may still be processed.

Externalize business facts with long-term significance. Avoid exposing rapidly changing intermediate states, internal class names, table names, ORM state, or algorithmic details that can change without altering business meaning.

Clearly define:

- When the event is considered to have occurred.
- Which module has authority to assert that fact.
- Whether the event represents a state transition or a snapshot.
- Required fields and the meaning of missing values.
- How long consumers must support older schemas.
- How contract changes are announced and rolled out.

### 3.4. The task suits asynchronous communication

Externalization fits when consumers can process later without the publisher waiting for an immediate result within the same request. If business logic requires an immediate answer to decide whether to proceed, consider a synchronous API or an appropriate command/query.

Do not use events to disguise a mandatory synchronous call. When the publisher immediately needs to know whether the consumer accepted a request, emitting an event and waiting for an indirect reply makes the business flow hard to understand and operate.

### 3.5. Integration value outweighs contract maintenance cost

Every externalized event introduces operational responsibilities: schema management, authorization, retries, idempotency, backlog monitoring, retention, and consumer support. Only publish an event when the benefits of decoupling consumers justify that cost.

## 4. Events that should usually not be externalized

Some events are useful inside the application but should not become integration contracts.

**Internal coordination events.** For example, one module emits a signal so another module in the same application refreshes a projection or updates a cache. If there is no external consumer, externalizing only increases message volume and operational overhead.

**Technical or overly fine-grained events.** Signals like a method ran, an entity was saved, a cache entry was evicted, or an internal step finished are usually tied to implementation. They change frequently and carry little meaning for other systems.

**Events without stable semantics.** Experimental states, temporary processing steps, or intermediate results are not yet business commitments. Publishing them makes consumers depend on details the publisher is not ready to maintain.

**Events carrying sensitive data beyond what is needed.** Do not send full customer profiles, credentials, payment details, or personal data simply because an internal object holds those fields. If a consumer needs a subset, design a minimal payload and controlled access mechanisms.

**Oversized or excessively high-frequency events.** An event containing thousands of records or emitted for every minor edit can strain the broker, increase storage costs, and add consumer latency. Consider batching, sending references, bounded snapshots, or a dedicated data channel.

**Commands disguised as events.** "Request refund" expresses intent to demand an action; "Refund issued" expresses a fact that occurred. The two messages differ in semantics, error handling, and ownership. Do not externalize commands as events merely to reuse the same mechanism.

## 5. Choosing data boundaries for integration events

Once an event is chosen for externalization, design the payload as a public contract. Do not directly serialize ORM entities, aggregates, or internal objects linked across multiple modules.

A payload should typically contain:

| Element | Purpose |
|---|---|
| Stable Event ID | Identifies a single emission and supports deduplication |
| Event type | Indicates the semantic meaning of the message |
| Schema version | Identifies the payload structure consumers must parse |
| Aggregate/business ID | Identifies the related business object |
| Occurred at | Timestamp when the business fact occurred |
| Correlation/causation ID if needed | Links workflows and originating causes |
| Minimal business attributes | Allows consumers to process without depending on internal objects |

Example of an order contract:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    int schemaVersion,
    BigDecimal total,
    String currency
) {}
~~~

This payload provides identifiers, a timestamp, and the total amount. If the inventory system needs line items, add a line-item structure with a stable schema or provide a controlled query interface. Do not place the entire `Order` object containing ORM relationships, internal details, or unrelated data into the message.

### Keep contracts free of internal models

Avoid fields such as:

- Java class names or internal package names used as business identifiers.
- ORM state, lazy proxies, or persistence metadata.
- Database IDs that only make sense within one deployment environment.
- Entire automatically serialized object graphs.
- Internal enum values without consumer rules for handling newly introduced values.

Business identifiers must remain stable across environments and over time. If an event carries a reference code, clearly define its uniqueness scope.

## 6. Protecting data and publishing permissions

Externalization expands data access scope. Before publishing, classify each field by its intended use and authorized consumers.

Principles to apply:

- Only send fields required by identified consumers.
- Never send passwords, tokens, secrets, card details, or authentication data.
- Minimize personal data; if only a customer identifier is needed, send the customer ID rather than the full profile.
- When sensitive attributes are necessary, establish business justification, access permissions, retention periods, and appropriate encryption.
- Restrict topic, queue, or destination permissions by producer and consumer.
- Do not write full sensitive payloads to logs, traces, or dashboards.
- Define message retention periods and deletion procedures according to data policies.

Remember that messages may persist in brokers, backups, dead-letter queues, and consumer logs. Deleting a record in the publisher's database does not mean data has been removed across the entire delivery pipeline.

## 7. Deciding emission timing and delivery guarantees

An integration event should reflect committed business state. For example, **OrderConfirmed** must not be interpreted by consumers as a confirmed order if the transaction updating the order can still roll back.

With Spring Modulith, a publisher can emit an application event inside the business transaction; the publication registry and externalization configuration must ensure publications are recorded within the appropriate transaction boundary. After the transaction commits, the externalization mechanism forwards the event to the configured target. Exact configuration depends on the Spring Modulith version and the application's transport adapter.

An illustration of marking an event for externalization:

~~~java
import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    int schemaVersion
) {}
~~~

The publisher emits the event inside the business workflow:

~~~java
@Service
class ConfirmOrder {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    ConfirmOrder(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm();

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            Instant.now(),
            1
        ));
    }
}
~~~

This example shows the event being published within the order update transaction and marked as an externalized event. The **orders** target is illustrative only; corresponding transport and destination configuration is still required in the application. The annotation does not create a broker or replace connection, security, and retry configuration.

Do not conclude that calling publish event means the consumer has received and successfully processed the event. Distinguish these milestones:

1. Publisher creates the application event.
2. Publication is recorded inside the transaction per registry configuration.
3. Business transaction commits.
4. Externalizer sends the message to the transport.
5. Broker acknowledges receipt under configured durability guarantees.
6. Consumer receives and processes the message.
7. Consumer persists processing outcome.

These milestones can fail independently. The publication registry, retries, and observability help detect and recover incomplete steps; they do not turn the entire chain into an atomic distributed transaction.

## 8. Choosing routing strategies and event grouping

Routing should reflect business boundaries and ownership. Do not create a single catch-all topic for all event types if consumers require different access permissions, retention, or processing throughput.

You can group events by:

- **Owning domain:** orders, payments, invoices, inventory.
- **Consumer purpose:** fulfillment, accounting, analytics.
- **Sensitivity level:** public integration data vs. restricted data.
- **Load and ordering:** events needing per-aggregate ordering may require a matching partition key.
- **Contract lifecycle:** grouping events with similar release schedules and compatibility policies.

Do not mechanically create a separate destination per class. Too many topics/queues increase configuration, ACLs, alerts, and operational overhead. Conversely, do not lump unrelated events into one channel if doing so forces consumers to read irrelevant data or receive overly broad permissions.

If consumers require per-order ordering, choose a partition key based on the order ID and verify the transport's ordering guarantees. Global ordering across all events is usually expensive and unnecessary. Timestamps likewise do not replace an explicit ordering mechanism or business version.

## 9. Contract versioning

Consumers may upgrade more slowly than publishers. Therefore, payload changes must be evaluated for compatibility.

Changes that are generally lower risk when consumers are designed appropriately:

- Adding optional fields with explicit defaults.
- Adding metadata that older consumers can ignore.
- Extending enums when consumers have fallback handling for unrecognized values.

Changes that risk breaking consumers:

- Renaming or removing fields currently in use.
- Changing data types or units of measurement.
- Changing a field's semantics while keeping the same name.
- Changing the event's meaning or emission conditions.
- Switching from snapshots to deltas without explicit announcement.
- Changing timezone, currency, or null handling conventions.

When incompatible changes are necessary, publish a new versioned contract or new event type, support a transition period, and plan deprecation of the old contract. Do not rely on Java class names as the sole versioning strategy when consumers are independent of the codebase.

For currency, units of measure, and timestamps, state conventions explicitly. For instance, monetary amounts need a currency; timestamps should include a timezone/offset or follow UTC; quantities need units specified. A syntactically valid payload can still cause business errors if semantics are ambiguous.

## 10. Retries, idempotency, and consumer error handling

Messages may be redelivered when the publisher misses an acknowledgement, transport experiences transient disruption, or a consumer fails after receiving a message. Therefore, consumers should assume the same event can arrive multiple times.

A consumer can record processed event IDs with a unique constraint in the same transaction as its business state change:

~~~java
@Transactional
public void handle(OrderConfirmed event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    inventory.reserveFor(event.orderId());
    processedEvents.save(new ProcessedEvent(event.eventId()));
}
~~~

This is a conceptual example. In production implementations, checking and inserting the event ID must be protected against concurrent processing, typically via a database unique constraint and appropriate conflict handling. If the consumer calls an external API, use an idempotency key if the target service supports it.

Classify errors carefully:

- Transient errors such as timeouts, broker disconnects, or downstream overload: retry with backoff.
- Invalid data or schema errors: infinite retries generally will not resolve them; quarantine and investigate.
- Non-recoverable business errors: route to an exception workflow or appropriate dead-letter destination.
- Configuration and permission errors: raise clear alerts and avoid aggressive retries that amplify load.

Retries need bounded attempts, backoff intervals, and a policy after limits are exceeded. When replaying messages from a dead-letter queue, preserve the event ID and sufficient metadata for tracing.

## 11. Observing the externalization pipeline

An event marked externalized that has not reached consumers is a delivery issue that must be visible. Monitor publisher, transport, and consumer sides alike.

| Metric | What to detect |
|---|---|
| Incomplete externalized publications | Events waiting or stuck at the publisher |
| Age of oldest incomplete publication | Unusual increase in delivery delay |
| Send error and retry rates | Transport or destination configuration problems |
| Broker backlog, throughput, and dead-letters | Transport capacity and health |
| Error rate by event type/consumer | Contract or processing logic defects |
| Latency from occurredAt to consumer processedAt | End-to-end event propagation time |
| Duplicate events and idempotency skips | Redelivery frequency and deduplication effectiveness |

Use event ID, correlation ID, causation ID, and consumer name to correlate logs, metrics, and traces. Avoid logging full payloads if payloads contain sensitive data. Alerts should trigger on oldest publication age, backlog growth rate, and error rates rather than total message count alone.

## 12. Decision workflow before externalizing

Use the following workflow for each event type:

1. **Define the business fact:** write one sentence describing precisely what happened and the conditions under which it is considered complete.
2. **Identify consumers:** name which systems or teams need to know that fact and their actions.
3. **Check scope:** if only internal components need the event, keep it as an internal application event.
4. **Design the contract:** select event type, identifiers, timestamp, schema version, and minimal fields.
5. **Review data:** strip sensitive or unnecessary fields; define access controls and retention.
6. **Choose destinations:** group events by domain, consumer, load, and operational policy.
7. **Define delivery guarantees:** transaction boundaries, publication registry, retries, idempotency, ordering, and dead-letter handling.
8. **Align lifecycle:** assign an owner, compatibility rules, change notification process, and deprecation plan.
9. **Verify with consumers:** confirm consumers understand semantics, handle duplicates, and handle old/new schemas.
10. **Enable observability:** monitor publications, transport, backlogs, errors, and latency post-deployment.

Summary decision diagram:

~~~mermaid
flowchart TD
    A[Application event emitted] --> B{External consumers exist?}
    B -- No --> C[Keep event internal]
    B -- Yes --> D{Expresses stable business fact?}
    D -- No --> E[Redesign semantics or keep internal]
    D -- Yes --> F{Consumer can process asynchronously?}
    F -- No --> G[Consider synchronous API or command]
    F -- Yes --> H[Review payload and sensitive data]
    H --> I{Minimal and safe contract?}
    I -- No --> J[Trim or protect payload]
    I -- Yes --> K[Choose destination and delivery policy]
    K --> L[Externalize and monitor]
~~~

## 13. Decision example: order confirmed

Suppose the Orders module emits an event after an order is confirmed. The system has three consumers: Inventory prepares stock, Billing issues an invoice, and Analytics updates metrics.

The event worth externalizing is **OrderConfirmed**, because it represents a business commitment all three consumers need to know about. The contract may include:

- event ID and order ID;
- confirmation timestamp;
- line items including product ID and quantity if Inventory needs them;
- total amount and currency if Billing or Analytics needs them;
- schema version and correlation ID when tracing is required.

Fields such as internal notes, login credentials, full change history, ORM state, or payment card details do not belong in this contract.

If Inventory only needs the order ID and has a controlled order query API, the payload may carry just the identifier. If Inventory cannot query the Orders system, the event must supply sufficient data for processing. This is a contract decision driven by consumer needs, not by whichever object happens to be convenient to serialize.

Another event such as **OrderValidationStepCompleted** may only serve an internal workflow. If no external consumer needs that technical step, do not externalize it. If a new integration need arises later, create or map to an integration event with appropriate semantics rather than exposing the raw internal event as-is.

## 14. Review checklist

Before enabling externalization for an event, confirm:

- [ ] At least one external consumer is clearly identified.
- [ ] The event describes a business fact that occurred, not a directive requesting an action.
- [ ] The module owning the data is responsible for emitting the event.
- [ ] Event name and semantics are clear enough for consumers to understand independently.
- [ ] The payload includes identifiers, timestamp, and minimal required business fields.
- [ ] The payload does not depend on ORM entities, internal packages, or locally scoped IDs.
- [ ] Sensitive data has been removed or protected with appropriate safeguards and permissions.
- [ ] Destinations, access permissions, and retention are defined.
- [ ] Transaction boundaries and publication registry are properly configured.
- [ ] Consumers implement idempotency and error/retry policies.
- [ ] Versioning and schema compatibility rules are established.
- [ ] Metrics, logs, and alerts exist for incomplete publications, backlogs, and dead-letters.

## 15. Selection principles

Externalize an event when it publishes a stable business fact that an external consumer genuinely needs to know and can process asynchronously. Design integration events as independent contracts carrying only necessary data, with clear ownership and compatibility policies.

Keep events internal when they only coordinate components within the application, reflect technical details, or lack stable semantics. When boundaries and contracts are chosen well, Spring Modulith helps connect application events to externalization mechanisms, while the publication registry, retries, idempotency, and observability ensure reliable delivery across system boundaries.
