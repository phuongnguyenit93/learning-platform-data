# Event Design Checklist

## Objective

Application events are a key mechanism for Spring Modulith modules to notify one another about business changes. Well-designed events enable emitting and receiving modules to communicate through clear contracts, reduce direct dependencies, and preserve data ownership boundaries. Events designed with unclear semantics, ambiguous payloads, or undisciplined delivery can cause duplicate side effects, circular dependencies, backlogs, and difficulties when evolving versions.

This lesson brings together an **event design checklist** that you can use when creating a new event, reviewing a pull request, externalizing an event to a broker, or evaluating a production event flow. The checklist covers the lifecycle from business meaning, producer/consumer, transactions, payload, reliability, and security to testing and operations.

After this lesson, you will be able to:

- Determine whether an event is truly the right communication mechanism.
- Clarify the producer owner, consumers, and business semantics.
- Design payloads, metadata, versioning, and transaction boundaries.
- Choose delivery, ordering, idempotency, retry, and recovery policies.
- Protect data and keep contracts compatible as the system evolves.
- Review events using a verifiable checklist and document design decisions.

## 1. Start from the Business Need

Before creating an event class, identify the problem the event needs to solve. Do not emit an event just to avoid a method call or because the system already has a broker.

### Guiding Questions

- Did a business event occur that another module needs to know about?
- Should consumers react independently, or does the producer need an immediate result to continue the use case?
- Could modules communicate more clearly via a public API or command?
- Is asynchronous processing, fan-out, or integration with an external system needed?
- If a consumer is temporarily down, does the event need to be stored and processed later?
- Who owns the business state and the final decision?

Events are appropriate when the producer announces a fact and consumers can react without the producer knowing the consumers' implementations. If the producer needs a synchronous result to decide whether to proceed, an application API or command-response may be more appropriate.

### Event, Command, and Query

| Message | Meaning | Example |
| --- | --- | --- |
| Command | Requests an owner to perform an action. | `ReserveInventory`, `CapturePayment`. |
| Event | Announces a fact that has happened. | `InventoryReserved`, `PaymentCaptured`. |
| Query | Requests current data. | `GetOrderDetails`, `FindAvailableStock`. |

Event names should describe something that has happened, typically in the past tense. `OrderPlaced` expresses that an order has been created; `PlaceOrder` is a request to create an order. Distinguishing them properly prevents consumers from mistaking a pending request for a completed outcome.

## 2. Ownership and Module Boundary Checklist

Every event needs a clear producer owner. The owner is responsible for the meaning, emission conditions, and contract; consumers own how they react within their own data scope.

### Producer Must Define

- [ ] Which module and component is authorized to emit the event?
- [ ] Which use case or domain transition creates the event?
- [ ] Which module owns the related aggregate/data?
- [ ] Who reviews changes to the payload and version?
- [ ] Is the event emitted from multiple use cases; if so, are the semantics identical?
- [ ] Is there a distinction between internal events and integration events?

### Consumers Must Define

- [ ] Which listeners/modules/services consume the event?
- [ ] What does each consumer use the event for?
- [ ] Does the consumer update data owned by itself?
- [ ] Does the consumer emit subsequent events?
- [ ] Are there event flow cycles or feedback loops?
- [ ] Which consumers require ordered processing or can run concurrently?

### Boundary Principles

A module should not access another module's internal repositories or entities just because it receives an event. Consumers use public contracts to decide behavior; the module that owns the data is responsible for validating and executing transitions.

Example with an order placement flow:

| Module | Owned Data | Related Events |
| --- | --- | --- |
| Orders | Order state | Emits `OrderPlaced`, receives reservation/payment outcomes. |
| Inventory | Stock and reservations | Receives `OrderPlaced`, emits `InventoryReserved` or `InventoryRejected`. |
| Payments | Payment transactions | Receives payment requests, emits `PaymentCaptured` or `PaymentRejected`. |
| Shipping | Shipments and delivery status | Receives shipping requests, emits `ShipmentCreated` or `ShipmentFailed`. |

Do not let multiple modules independently decide the authoritative state of one aggregate. If a multi-step workflow needs orchestration, consider a process manager/saga with explicit state.

## 3. Semantics and Trigger Checklist

The event contract must answer "what happened?" accurately. A readable name is not enough if the author and consumer interpret it differently.

- [ ] Describe the event in one clear business sentence.
- [ ] Determine whether the event represents a request, decision, or completed result.
- [ ] Document preconditions and emission criteria.
- [ ] State explicitly what the event does not mean.
- [ ] Specify whether the event is emitted once per transition or can be re-emitted.
- [ ] Distinguish the business occurrence timestamp from the publish/receive timestamps.
- [ ] Do not emit an event merely because an entity was saved if no new business transition occurred.

Example:

> `OrderPlaced` is emitted when the PlaceOrder use case completes validation, persists the PLACED status, and the order creation transaction commits successfully. The event does not assert that inventory has been reserved or payment has completed.

This description tells consumers that Inventory can start reserving stock upon receiving the event, but must not treat the order as paid.

## 4. Transaction and Publish Timing Checklist

The transaction boundary determines whether an event reflects committed data or merely an in-flight intent.

- [ ] Does the producer run inside a transaction?
- [ ] Where in the use case is the event published?
- [ ] Do listeners process synchronously or asynchronously?
- [ ] Do listeners run after commit?
- [ ] What happens when the publisher transaction rolls back?
- [ ] Are publications tracked by the Event Publication Registry?
- [ ] Does externalization use an outbox or an equivalent durable mechanism?
- [ ] Are commit, rollback, and crash windows tested?

### Example in Spring Modulith

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(PlaceOrder command) {
        Order order = Order.place(command);
        orders.save(order);
        events.publishEvent(OrderPlaced.from(order));
        return order.getId();
    }
}
```

The publisher emits the event inside a transaction. Listeners are configured according to the desired semantics, such as `@ApplicationModuleListener` for asynchronous post-commit module handling. Verify the behavior of the Spring Modulith version in use and the application's transaction manager; do not infer that every listener runs in the same publisher transaction.

### Distinguishing Mechanism Responsibilities

| Mechanism | Role |
| --- | --- |
| `ApplicationEventPublisher` | Emits application events within the Spring application context. |
| `@ApplicationModuleListener` | Declares a module listener with Spring Modulith's asynchronous/post-commit processing model. |
| `@TransactionalEventListener` | Binds a listener to a Spring transaction phase. |
| Event Publication Registry | Tracks publications to managed listeners and their completion state. |
| Outbox | Stores messages to externalize in the same business transaction for a dispatcher to send later. |

These mechanisms can be combined, but they do not replace each other. The Event Publication Registry is not by default an event store retaining full business history; neither does a broker replace the producer's database transaction.

## 5. Payload and Contract Checklist

The payload should be minimal yet sufficient for consumers to carry out their responsibilities. Do not send the entire aggregate just for consumers to hunt for the fields they need.

- [ ] Has a stable event type/name and clear description.
- [ ] Has a unique `eventId` per event.
- [ ] Has an aggregate/business key if consumers need to identify the object.
- [ ] Has an aggregate version/sequence if change ordering matters.
- [ ] Fields have clear types, required/optional status, and nullability.
- [ ] Timestamps have clear formats/timezones and semantics.
- [ ] Money, quantities, and units of measure have clear precision/units.
- [ ] Enums have rules for handling unknown values.
- [ ] Does not expose internal entities, lazy proxies, or internal object graphs.
- [ ] Does not contain credentials, tokens, private keys, or unnecessary sensitive data.

### DTO Example

```java
public record OrderPlacedV1(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        String currency,
        long totalAmountMinor) {}
```

This DTO represents an external event contract. `totalAmountMinor` uses an integer instead of floating point; the contract must explicitly specify how minor units are interpreted per `currency`.

### JSON Envelope Example

```json
{
  "eventType": "com.example.orders.order-placed",
  "schemaVersion": 1,
  "eventId": "f29fdfb4-0f4c-49f9-9e9d-6ec61f64dba8",
  "occurredAt": "2026-11-25T08:30:00Z",
  "producer": "orders",
  "correlationId": "6e0a6c4b-54f6-4a74-a1c0-4b98b1c39d60",
  "payload": {
    "orderId": "7b2f42b0-80a0-4f3c-87c5-93a8d64b1a2e",
    "aggregateVersion": 1,
    "currency": "VND",
    "totalAmountMinor": 125000
  }
}
```

This is an illustrative application-defined envelope, not a default Spring Modulith format. If part of the metadata resides in broker headers, documentation must specify the authoritative source and mapping rules.

## 6. Metadata and Traceability Checklist

Metadata helps correlate workflow steps and investigate delayed, duplicate, or out-of-order events.

| Metadata | Purpose | Notes |
| --- | --- | --- |
| `eventId` | Identifies the event | Keep stable when retrying the same event. |
| `correlationId` | Correlates activities within a workflow | Can be generated from the initial request/process. |
| `causationId` | Identifies the event/command that directly caused the current event | Useful when reconstructing causal chains. |
| `aggregateId` | Identifies the aggregate | Used as a key when partitioning by aggregate is needed. |
| `aggregateVersion` | Identifies the state version | Detects stale events or version gaps. |
| `eventType` | Identifies the event kind | Must be stable and properly namespaced. |
| `schemaVersion` | Selects schema/mapper | Have a single authoritative version source. |
| `occurredAt` | Business occurrence time | Do not conflate with `publishedAt` or `receivedAt`. |

Do not include sensitive payloads in traces. Avoid using event ID, aggregate ID, or correlation ID as unbounded-cardinality metric labels; use controlled logs/traces to look up individual events.

## 7. Delivery and Reliability Checklist

The design must specify the semantics under which events are delivered and how the system recovers when a process or dependency fails.

- [ ] Define actual delivery semantics: at-most-once, at-least-once, or transport-specific guarantees.
- [ ] Are consumers idempotent when receiving the same event multiple times?
- [ ] Are there inboxes/unique constraints for critical side effects?
- [ ] Is there a retry policy with attempt count, backoff, jitter, and deadline?
- [ ] Distinguish transient errors from permanent errors.
- [ ] Are DLQ/quarantine and replay procedures in place?
- [ ] Are incomplete publications handled after restarts?
- [ ] Are queue/concurrency limits and backpressure configured?
- [ ] Is behavior defined when the broker or database is unavailable?

### Idempotency

Events may be redelivered after crashes or retries. Consumers should record processed events in the same transaction as business changes:

```text
BEGIN TRANSACTION
  insert inbox(listener_id, event_id) -- unique constraint
  update business state
  insert next event into outbox (if needed)
COMMIT
```

If inserting into the inbox hits a duplicate key, the consumer can conclude the event was already processed according to policy. This is more durable than an in-memory `Set`, which is lost on restart and not shared across instances.

### Retry and Quarantine

Retries are only suitable for recoverable errors. Data/schema or authorization errors usually require fixing the root cause before retrying. When the retry budget is exhausted, move the event to quarantine/DLQ along with the event ID, correlation, error, and diagnostic context; do not store secrets in failure records.

Do not retry indefinitely, as doing so can amplify overload and hide contract errors.

## 8. Ordering and Event Flow Checklist

Do not assume events are processed in publish order. You must determine which ordering has business significance and the scope within which it must be guaranteed.

- [ ] Is global ordering required, or only per-aggregate ordering?
- [ ] Does the event have an appropriate aggregate ID and version?
- [ ] Does the broker partition/queue key preserve the required ordering?
- [ ] Does asynchronous consumer dispatch alter completion order?
- [ ] How do consumers handle stale events, duplicates, and version gaps?
- [ ] Does the event flow have cycles or ping-pong feedback loops?
- [ ] Does the workflow have clear terminal states and timeouts?

For example, Kafka can preserve record order within the same partition, but if a consumer hands records off to a thread pool for parallel processing, side effects can still complete out of order. If ordering by `orderId` is mandatory, key by aggregate and keep processing sequential per key or check versions in the consumer.

### Preventing Circular Dependencies

Draw an event flow graph showing producers, consumers, and downstream events. Identify the module owning each state and emit events only on new transitions. For multi-step workflows, use a process manager/saga with explicit state, steps, retry budgets, and terminal states. `ApplicationModules.verify()` helps check certain dependency rules in source code, but does not replace runtime event graph analysis.

## 9. Security and Privacy Checklist

Events are often retained in brokers, logs, archives, or analytics systems longer than the original request. Payloads must be treated as data with their own lifecycle.

- [ ] The payload contains only data consumers truly need.
- [ ] Personal, financial, and sensitive data are classified.
- [ ] Do not send passwords, tokens, API keys, or private keys in events/headers.
- [ ] TLS/mTLS, authentication, and authorization are defined at the transport layer.
- [ ] Producers only have permission to publish to required destinations.
- [ ] Consumers only have permission to read required topics/queues.
- [ ] Appropriate retention, archiving, and deletion policies exist.
- [ ] Logs/traces redact sensitive data.
- [ ] Rules exist for handling data during replay or when routed to DLQs.

Credentials for Kafka, RabbitMQ, Schema Registry, or databases must be provisioned via a secret manager/workload identity according to platform policy. Events are not a channel for passing credentials between modules.

## 10. Versioning and Compatibility Checklist

Event contracts can remain in use by consumers for a long time. Both structural and semantic changes must be evaluated for compatibility.

- [ ] Clear event type and schema version exist.
- [ ] There is a single authoritative version source across payload, header, schema registry, and topic.
- [ ] Can older consumers read new payloads?
- [ ] Can newer consumers read old payloads?
- [ ] Does the change alter units, timezones, enums, or business meaning?
- [ ] Are payload fixtures available for all still-supported versions?
- [ ] Are upcasters/adapters available if historical replay is needed?
- [ ] Is there a consumer inventory and owner sign-off before breaking changes?
- [ ] Are a deprecation window and retirement criteria defined for old versions?

### Expand-Migrate-Contract Strategy

1. **Expand:** deploy consumers capable of reading both V1 and V2 while the producer still emits V1.
2. **Migrate:** switch the producer to V2 or perform controlled dual-publishing; monitor consumers and side effects.
3. **Contract:** retire V1 when no consumers need it anymore and the retention/replay window has elapsed.

Do not dual-publish if consumers could process the same business event twice without clear identity/deduplication.

## 11. Testing Checklist

Tests should verify contracts across multiple layers, from producer logic to transport and consumers.

| Test Type | Question to Answer |
| --- | --- |
| Producer unit test | Does a valid use case emit the right event/payload? |
| Module test | Does Spring Modulith wire listeners correctly within module boundaries? |
| Transaction test | Do commit/rollback produce the expected behavior? |
| Serialization test | Does payload round-trip preserve types, units, and timestamps? |
| Contract test | Can consumers read all supported versions? |
| Broker integration test | Do routing, ack, redelivery, partitions, and DLQ behave properly? |
| Failure test | Are retries, duplicates, restarts, and dependency outages handled safely? |
| Architecture test | Do module dependencies comply with boundary rules? |

For asynchronous listeners, wait for completion conditions using `Scenario`, latches, futures, or Awaitility with timeouts. Avoid `Thread.sleep()`, as tests easily become flaky depending on machine/CI speed.

For real brokers, use Testcontainers or an appropriate integration environment to verify Kafka/RabbitMQ-dependent semantics. Mocks/fakes are suitable for mapping logic and policies, but do not prove broker protocol, acknowledgment, or routing behavior.

## 12. Observability and Operations Checklist

An event needs sufficient trails for operators to pinpoint where it was emitted, delivered, processed, and completed.

- [ ] Logs/traces include event ID, correlation ID, causation ID, and event type.
- [ ] Producer/consumer/module identity and aggregate version are included when needed.
- [ ] Metrics exist for publish rate, completion rate, and error rate.
- [ ] Latency histograms exist per listener or event flow.
- [ ] Incomplete publications and oldest publication age are tracked.
- [ ] Executor queues, rejected tasks, and consumer lag are monitored.
- [ ] Retries, duplicates, DLQ/quarantine, and event age are tracked.
- [ ] Dashboards/runbooks and on-call owners are assigned.
- [ ] Alerts exist based on SLOs, backlog age, and dependency health.

Metric names can follow conventions such as `event_published_total`, `event_listener_completed_total`, `event_listener_failed_total`, or `event_publication_incomplete`. These are naming suggestions; do not assume all metrics are provided automatically by Spring Modulith. Instrument using your application's Micrometer/observability stack.

## 13. Example Review of a New Event

Suppose the Orders module wants to emit `OrderPlaced`. A reviewer can walk through these steps:

1. **Purpose:** Inventory needs to know an order was created to start stock reservation; analytics needs to update reporting data.
2. **Owner:** Orders owns order state and decides when to emit the event.
3. **Semantics:** The event only means the order committed in PLACED status.
4. **Payload:** Includes event ID, order ID, aggregate version, occurredAt, currency, total amount, and minimal line items.
5. **Transaction:** The event is emitted inside a transaction; module listeners process per configured after-commit semantics.
6. **Delivery:** Consumers accept at-least-once and use event ID for idempotency.
7. **Ordering:** Events for the same order use order ID as the key if the broker supports partitioning; consumers still check versions.
8. **Security:** Do not include sensitive payment details or credentials in the payload.
9. **Compatibility:** The V1 contract has a schema and fixtures; breaking changes require creating a new version with a migration plan.
10. **Testing/operations:** Has producer/module/contract tests, completion metrics, retries, and a DLQ runbook.

If an item lacks an answer, the reviewer records the owner and action required before publishing the event.

## 14. Event Decision Record Template

For important or externalized events, record a short decision record to capture design rationale:

```yaml
event: OrderPlaced
owner: orders
meaning: The order was validly created and the transaction committed.
producer:
  component: OrderApplicationService.place
  transaction: order creation transaction
consumers:
  - module: inventory
    purpose: Start stock reservation
  - service: order-analytics
    purpose: Update analytics data
contract:
  version: 1
  schema: contracts/orders/order-placed/v1/schema.json
  delivery: at-least-once
  idempotency: eventId
  ordering: per-order aggregate key/version
security:
  classification: internal-business-data
  secretsIncluded: false
operations:
  retryPolicy: bounded-backoff
  deadLetter: orders.events.dlq
```

This is an illustrative template. Values such as destination, classification, retry policy, and schema path must be validated against the real environment; do not copy a template into production configuration without review.

## 15. Signals to Halt Review

Do not publish an event while any of the following issues remain:

- Module owner or event meaning is undefined.
- The event name is actually a command without a designated handling owner.
- The payload contains internal entities or sensitive data without justification.
- Transaction/commit semantics are unclear.
- Consumers can produce duplicate side effects without idempotency.
- An event cycle exists without a state machine or termination condition.
- A breaking change lacks a migration/compatibility plan.
- There is no way to observe publications, listener failures, or backlogs.
- Credentials or broker permissions are overly broad.
- No tests prove critical contract guarantees.

These issues require an owner and concrete remediation plan before the event enters production flows.

## 16. Consolidated Pre-Release Checklist

### Business and Ownership

- [ ] The event represents a fact that has happened.
- [ ] Producer owner, consumers, and purpose are clearly documented.
- [ ] Trigger, preconditions, and transaction boundaries are defined.
- [ ] Each aggregate/state has an authoritative owner.
- [ ] The event flow does not create unintended cycles.

### Contract and Data

- [ ] Event type, version, and schema source of truth are defined.
- [ ] Payload is minimal, with clear types/units/nullability/semantics.
- [ ] Event ID, correlation/causation, and aggregate version are included when needed.
- [ ] Timestamp and ordering semantics are clear.
- [ ] Internal implementations or secrets are not exposed.

### Reliability and Transport

- [ ] Delivery semantics, idempotency, and retries are defined.
- [ ] DLQ/quarantine/replay policies exist.
- [ ] Bounded concurrency/queues and backpressure are appropriate.
- [ ] Broker routing, keys, serializers, and ACLs are verified if externalized.
- [ ] Plans exist to handle restarts, duplicates, and dependency outages.

### Security and Lifecycle

- [ ] Data classification, retention, and access permissions are clear.
- [ ] Credentials come from a secret manager/workload identity.
- [ ] Compatibility, deprecation, and migration plans exist.
- [ ] Consumer inventory and owners are updated.

### Testing and Operations

- [ ] Appropriate unit/module/contract/integration tests exist.
- [ ] Tests cover commit/rollback, duplicates, retries, and ordering when needed.
- [ ] Metrics, logs/traces, dashboards, alerts, and runbooks exist.
- [ ] An owner is accountable after deployment.

## 17. Adopting the Checklist in the Development Team

To make the checklist part of the workflow rather than a disconnected reference document:

1. When proposing a new event, the producer owner describes the business fact and what consumers need to know.
2. Design the contract alongside module boundaries, transactions, and delivery semantics.
3. Review payload, metadata, security, and versioning with consumer/platform owners.
4. Write tests proving the producer, listener, and contract before merging.
5. Add catalog entries, schema references, dashboards, and runbooks.
6. When changing an event, assess consumer impact and execute a controlled migration.
7. After deployment, monitor throughput, latency, backlog, retries, and incomplete publications.
8. Periodically review events with no remaining consumers, old contracts, and unnecessary broker permissions.

The event design checklist is not meant to force every event into the same level of complexity. Simple internal events may require less metadata and infrastructure than critical integration events. What must stay consistent is that business meaning, ownership, transactions, contracts, and error handling match the event's impact. When these decisions are clearly documented and tested, application events help Spring Modulith modules communicate independently while keeping correctness and long-term operations under control.
