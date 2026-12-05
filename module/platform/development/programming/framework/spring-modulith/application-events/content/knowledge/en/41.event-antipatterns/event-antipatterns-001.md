# Events for Every Operation

Application events help Spring Modulith modules announce that a business fact has occurred without directly calling every consumer. However, turning every operation into an event is an anti-pattern. If every read, write, field update, or method call publishes an event, the system produces more messages without necessarily adding business value. It becomes hard to tell which module owns responsibility, consumers have to deal with excessive detail, and tracing a workflow grows complex.

Events should be used when a domain-meaningful fact has occurred and other components may need to react independently. Commands are used to request an action. Queries are used to read data. Method calls within the same module remain the right choice for internal implementation steps. Choosing the right communication mechanism keeps module boundaries clear and reduces unnecessary asynchronous flows.

## 1. What is the anti-pattern?

"Events for every operation" occurs when a team publishes events for nearly every application activity, regardless of whether that activity has business meaning. Examples include:

- Publishing `OrderEntityLoaded` every time a repository reads an order.
- Publishing `OrderFieldChanged` for each updated field, including technical fields.
- Publishing `OrderSaveStarted`, `OrderSaveFinished`, and `OrderRepositoryCalled` for ordinary CRUD flows.
- Using an event to ask another module to immediately perform an action that requires a synchronous result.
- Creating a separate event for every internal method just to avoid a direct method call.
- Publishing events for intermediate changes that have not been committed or have not become a business fact.

These events increase the number of contracts to maintain, multiply listeners, and introduce extra failure points. A simple operation can emit a chain of events that is hard to trace, while consumers do not know which event represents the actual business outcome.

## 2. Distinguishing commands, events, and internal calls

These communication mechanisms serve different roles:

| Mechanism | Meaning | Question it answers | Example |
| --- | --- | --- | --- |
| Method call | One component asks another component in the same execution flow to do work. | "Run this step and return the result to me." | `inventory.reserve(orderId)` |
| Command | An intentional request for an owning component to handle. | "Perform this action." | `ReserveInventory` |
| Event | A fact that has occurred and is announced to interested consumers. | "What happened?" | `InventoryReserved` |
| Query | A request to retrieve data without intending to change state. | "What is the current data?" | `FindAvailableInventory` |

Example order placement flow:

```text
PlaceOrder (command)
    -> OrderManagement validates and saves the order
    -> OrderPlaced (event)
    -> Inventory listener reserves stock
    -> Notification listener sends confirmation
```

`PlaceOrder` requests creating an order. `OrderPlaced` is published only when the order has actually been created successfully within the business transaction. `ReserveInventory`, if an explicitly targeted request is needed, is a command; `InventoryReserved` is the fact published after stock reservation succeeds.

Do not use events to replace method calls or commands just because events appear to make modules more loosely coupled. If the caller needs the result immediately to decide the next step, an API or command with an explicit response is usually more appropriate.

## 3. Signs that events are being overused

Several observable signs in a codebase:

- Event names end in `Started`, `Called`, `Loaded`, `Saved`, or `Updated` without describing a clear domain fact.
- Every repository method or setter publishes an event.
- An event has only a single listener, and that listener is always invoked as a mandatory, synchronous step in every flow.
- Consumers have to call back to the producer to ask what an event means or reload the entire state because the payload is too sparse.
- A simple business operation produces multiple intermediate events with no independent consumers.
- Listeners publish follow-up events merely to call back into the source module or forward a method call.
- Operators struggle to tell which events represent business outcomes and which are just logs or technical notifications.
- Tests have to wait on multiple meaningless events to verify a simple use case.

Not every sign proves a bad design. An event with a single consumer can still be meaningful if the consumer belongs to another module and the producer does not need to know about it. Conversely, having multiple listeners does not make an event right if it only describes a technical change with no domain value.

## 4. Why publishing events for every operation is harmful

### Increasing coupling through contracts

Every event is a contract that producers and consumers must understand. When an event exposes internal details such as `OrderFieldChanged`, consumers can start depending on field names, entity structure, or storage layout. Producers become hard to refactor because any internal change can turn into a contract change.

### Increasing the number of asynchronous flows

Every listener adds an execution point, transaction, retry path, and potential point of failure. When a simple operation emits many events, the system must manage more publications, increasing backlog and observability overhead.

### Making ordering and consistency harder to guarantee

Event listeners may run after commit and asynchronously. If every field change creates an event, consumers can receive changes out of order or only partially when an error occurs. Consumers end up reconstructing intermediate states that the domain never intended to publish.

### Complicating duplicate and retry handling

A high volume of events increases the number of publications that may be redelivered. If each event triggers side effects, consumers must implement idempotency and versioning for many unnecessary fine-grained flows.

### Making observability and testing harder

Logs, traces, metrics, and tests have to handle more events. A test for creating an order might have to wait for `OrderCreated`, `OrderSaved`, `OrderStatusChanged`, `OrderAuditUpdated`, and `OrderRepositoryCompleted` when it only needs to verify a single `OrderPlaced` fact.

### Creating disproportionate operational cost

Event registries, brokers, topics, schemas, retention, retries, and DLTs all carry cost. Increasing the number of events increases storage volume, consumer count, access permissions, and deployment scenarios to manage.

## 5. Only publish events for business-meaningful facts

An appropriate event usually answers these questions:

1. Has something meaningful in the domain happened?
2. Could another module or external system be independently interested in this fact?
3. Can consumers react based on a stable contract without knowing the producer's internal details?
4. Does the fact have a clear boundary, a clear point in time, and the data needed to interpret it?
5. Even if there is no consumer today, does the event still have domain meaning or reasonable extensibility?

Examples of meaningful events:

| Event | Fact described |
| --- | --- |
| `OrderPlaced` | An order has been placed and accepted. |
| `PaymentCaptured` | A payment has been successfully captured. |
| `ShipmentDispatched` | Goods have been handed over to the carrier. |
| `SubscriptionCancelled` | A subscription has been validly cancelled. |
| `InventoryReserved` | Stock quantity has been reserved for a specific request. |

Examples that generally should not be published as domain events:

| Name | Why it is unsuitable |
| --- | --- |
| `OrderEntityLoaded` | Internal data-reading detail, not a business fact. |
| `OrderRepositorySaved` | Exposes persistence implementation. |
| `OrderNameFieldSet` | Changing a single field does not necessarily have independent meaning. |
| `OrderHandlerStarted` | Technical execution milestone; belongs in logs/traces. |
| `OrderMapperInvoked` | Implementation detail that should not become a contract. |

Technical milestones can still be observed through logs, metrics, or traces. There is no need to turn every observation point into an application event.

## 6. Anti-pattern example: turning every CRUD step into an event

Suppose the `orders` module has a use case for changing a shipping address. An overly granular design might publish an event at every step:

```java
@Transactional
public void changeShippingAddress(UUID orderId, Address address) {
    events.publishEvent(new OrderChangeStarted(orderId));

    Order order = orders.findById(orderId).orElseThrow();
    events.publishEvent(new OrderLoaded(orderId));

    order.setShippingAddress(address);
    events.publishEvent(new OrderAddressFieldChanged(orderId, address));

    orders.save(order);
    events.publishEvent(new OrderSaved(orderId));
    events.publishEvent(new OrderChangeFinished(orderId));
}
```

These events describe implementation progress; not all of them are facts that other modules need. Consumers can inadvertently depend on repository load/save sequencing and entity structure.

A clearer design:

```java
@Transactional
public void changeShippingAddress(UUID orderId, Address address) {
    Order order = orders.findById(orderId).orElseThrow();
    order.changeShippingAddress(address);
    orders.save(order);

    events.publishEvent(new OrderShippingAddressChanged(
            order.getId(),
            order.getShippingAddress(),
            order.getVersion()));
}
```

`OrderShippingAddressChanged` is an event if changing the address is a business fact that consumers care about, such as a shipping module updating delivery details or a business audit module recording the change. If there is no independent consumer and the change is purely an internal step, publishing an event may not be needed at all.

Saving an entity does not automatically mean you must publish `OrderSaved`. Publish events based on domain behavior, not individual persistence operations.

## 7. Anti-pattern example: using events as remote method calls

A common flow is publishing a `CalculateShippingCost` event and then waiting for a listener to return `ShippingCostCalculated` before continuing order creation. If the caller needs the result immediately and there is no asynchronous workflow, this may be an API call unnecessarily turned into an event.

```java
// Design prone to unnecessary complexity if the caller always needs an immediate response.
events.publishEvent(new CalculateShippingCost(orderId));
// Then waiting for a response event to continue the same request.
```

If a module needs to calculate fees and must have the result before creating the order, call the pricing module's public API or an appropriate domain service:

```java
ShippingQuote quote = shippingPricing.calculateQuote(request);
Order order = orderManagement.placeOrder(command, quote);
```

An event is more appropriate when the calculation or reaction can happen independently after a fact has occurred, and the caller does not need that result to complete the current transaction.

There are genuine asynchronous workflows that require commands/messages and correlated responses. In those cases, explicitly design command IDs, correlation IDs, workflow state, timeouts, and compensation. Do not pretend it is an ordinary domain event.

## 8. Do not publish events for uncommitted intermediate states

If the source transaction rolls back, an event describing a fact that never actually happened should not be processed by consumers as a completed change. In Spring Modulith, listeners that need to run after commit can use `@ApplicationModuleListener`.

```java
@Transactional
public UUID placeOrder(PlaceOrder command) {
    Order order = orders.save(Order.create(command));
    events.publishEvent(new OrderPlaced(order.getId(), order.getVersion()));
    return order.getId();
}

@ApplicationModuleListener
void on(OrderPlaced event) {
    inventory.reserveFor(event.orderId());
}
```

Illustrative example: the event is published inside the source transaction, and the listener is processed after commit according to `@ApplicationModuleListener` semantics. If the source transaction rolls back, the publication registered in that transaction does not become committed work for the listener to process.

Do not publish `OrderPlaced` right when command handling starts and only later check inventory or business conditions. Only publish a fact when the conditions required to declare that fact have been satisfied.

## 9. Choosing the right granularity for events

An event should not be so broad that consumers cannot tell what changed, nor so fine-grained that every field creates a separate contract.

Example with orders:

| Change | Appropriate event when independently meaningful |
| --- | --- |
| Order is created | `OrderPlaced` |
| Shipping address changes | `OrderShippingAddressChanged` |
| Payment is captured | `PaymentCaptured` |
| Order is cancelled | `OrderCancelled` |
| Internal note field changes | Likely an internal change only; no event needed. |
| `updated_at` column is updated | Not an independent business fact. |

Choose granularity based on consumers and domain meaning. If a generic `OrderUpdated` event forces consumers to reload the entire order to guess what changed, the event may be too broad. If every field has its own event with no independent consumer, the events may be too fine-grained.

An event can carry enough of a snapshot for consumers to react without accessing internal entities. However, do not include the entire aggregate in the payload if consumers only need a few stable fields.

## 10. Do not turn events into log/audit notifications for every line of code

Business auditing and technical logging have different goals:

- Logs record execution milestones, exceptions, latency, traces, and diagnostic information.
- Audit records capture who performed what action, when, and what data changed according to compliance/auditing requirements.
- Domain events describe business facts that consumers can react to.

There is no need to publish application events for `RepositoryMethodEntered` or `MapperCompleted` just to get logs. Use structured logging and tracing to observe technical steps. If auditing is needed, design audit records with appropriate retention, access controls, and integrity.

A domain event can simultaneously be stored as audit history if the semantics and storage policies fit, but you should not assume every log must become an event or every event is a complete audit record.

## 11. Multiple listeners do not mean every change must be an event

A single event with multiple independent consumers is a natural use case of event-driven design. For example, `OrderPlaced` can be listened to by inventory, billing, notification, and analytics. The producer does not need to know about these listeners.

However, do not create events just so you can say the system is "event-driven." If there are no independent consumers, the event does not represent a meaningful fact, and the caller needs an immediate response, a method call or command may be simpler.

Having a single listener is also not automatically wrong. The listener may live in another module, have an independent lifecycle, or require post-commit processing. What matters is boundaries and semantics, not listener count.

## 12. Impact on the Event Publication Registry and retries

Spring Modulith can track publications to transactional listeners using the Event Publication Registry. Each tracked listener can have its own publication. When the number of events grows because every operation is turned into an event, the registry has to manage more publications, and pending/retry states also increase.

Operational consequences:

- More publication records and higher storage costs.
- More listener executions and transactions.
- More publications that can fail or require resubmission.
- Backlogs that are harder to prioritize when most events merely describe technical operations.
- Difficulty distinguishing critical business failures from failures of low-value events.

Reducing unnecessary events lets the registry focus on facts and reactions that truly matter. For events that are kept, listeners must be idempotent because publications can be reprocessed.

Do not use the registry as an arbitrary queue for every command. The registry tracks event delivery to transactional listeners; it does not replace a command queue, workflow engine, or event store.

## 13. Impact on schemas and compatibility

Every published event can become a contract that consumers must support across multiple application versions. If you publish events for individual fields or persistence details, a database schema change can force the producer to change multiple events and consumers.

To reduce coupling:

- Name events after business facts, not column or entity names.
- Use immutable DTO payloads; do not pass JPA entities.
- Include only fields that consumers need and that have stable meaning.
- Keep event types independent of Java packages and broker topics.
- Version schemas when making incompatible changes.
- Plan for upcasting/replay if historical events need to be read.

Do not bump a schema version just for an internal refactor. Conversely, changing a field's meaning while keeping the same name can still be a breaking change. Contracts must be evaluated by semantics, not just data types.

## 14. Choosing the right communication in Spring Modulith

A few questions help select the right mechanism:

| Need | Common suitable mechanism |
| --- | --- |
| Call logic in the same module and need an immediate result | Internal method call/service. |
| Call another module's API and need an immediate result | Module's public API. |
| Ask another module to perform an action with an explicit target | Command/API or appropriate workflow. |
| Announce a fact that occurred to independent modules | Application event. |
| Process after commit and track publication | `@ApplicationModuleListener` with Event Publication Registry. |
| Send facts to external systems | Event externalization, e.g., `@Externalized` with a configured adapter. |
| Log/trace technical operations | Logging, metrics, and tracing. |
| Store audit history with dedicated requirements | Explicitly designed audit model/store. |

No single mechanism fits all communication. Choose based on response needs, data ownership, transactions, delivery semantics, and consumer independence.

## 15. How to refactor when the system already has too many events

Do not delete events in bulk without inventorying consumers first. An event may have already become an external contract or be used in replay.

A controlled refactoring process:

1. List event types, producers, listeners, external consumers, and the purpose of each event.
2. Classify events into domain facts, integration events, misnamed commands, audits, or telemetry.
3. Identify redundant events, events with no consumers, and events that only describe implementation details.
4. Check which events are externalized, stored historically, or have pending publications.
5. Merge or replace events only when a clear replacement contract exists and consumers have migrated.
6. Use a compatibility window to support old consumers if the wire contract changes.
7. Stop publishing the old event after confirming no consumers or replays still require it.
8. Remove old code and schemas after the compatibility and rollback window expires.

For internal events not used externally, refactoring can be simpler, though listeners and tests still need checking. For events already published to a broker, retention, retry topics, DLTs, and historical data must be reviewed before dropping support.

## 16. Balanced design example

The shipping address change use case can be implemented as follows:

```java
public record OrderShippingAddressChanged(
        UUID eventId,
        UUID orderId,
        AddressSnapshot newAddress,
        long aggregateVersion,
        Instant occurredAt) {
}

@Service
class OrderManagementImpl implements OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public void changeShippingAddress(UUID orderId, Address address) {
        Order order = orders.findById(orderId).orElseThrow();
        order.changeShippingAddress(address);
        orders.save(order);

        events.publishEvent(new OrderShippingAddressChanged(
                UUID.randomUUID(),
                order.getId(),
                AddressSnapshot.from(order.getShippingAddress()),
                order.getVersion(),
                Instant.now()));
    }
}

@Component
class ShippingAddressProjection {

    @ApplicationModuleListener
    void on(OrderShippingAddressChanged event) {
        // Update the read model owned by this module.
    }
}
```

This is an illustrative example. Only publish `OrderShippingAddressChanged` if another module genuinely needs to react to this change. If the address is merely updated as an internal detail with no independent consumer, omit the event and keep the operation inside the `orders` module.

When publishing an event, the payload carries only the necessary snapshot, along with an event ID and aggregate version. The listener runs after commit according to `@ApplicationModuleListener` semantics; the consumer needs idempotency and version handling if it can receive duplicates or out-of-order events.

## 17. Review questions before adding an event

Before adding a new event, reviewers can ask:

- What fact that has occurred does the event name describe?
- Is the fact meaningful to the domain, or is it just a technical step?
- Which module owns the fact and contract?
- What do consumers need this information for?
- Can consumers process it independently after commit?
- Does the caller actually need a synchronous result?
- Does the payload carry enough data without exposing internal entities?
- Does the event need to be externalized or stored historically?
- Are appropriate idempotency, ordering, retry, and versioning rules in place?
- Without publishing an event, would a method call or log solve this more simply?

If you cannot clearly answer what fact the event represents or what reaction consumers need, revisit the design before introducing a new contract.

## 18. Common mistakes

- Publishing events for every repository read/write.
- Creating events for individual fields or setters without independent business meaning.
- Using an event to call a module and wait for an immediate result in the same request.
- Publishing events for intermediate states before the transaction commits.
- Naming events after classes, tables, methods, or transport technologies.
- Using events as technical logs or audits without corresponding contract requirements.
- Merging multiple commands into one generic event just to reduce the number of types.
- Assuming one listener means an event is unnecessary or multiple listeners mean an event is always right.
- Ignoring duplicates, retries, ordering, and schema compatibility.
- Removing externalized events without checking consumers, retention, and replay.

## Checklist for avoiding events for every operation

- [ ] Events describe a business fact that has occurred, not a method/repository call.
- [ ] Commands, queries, and events are clearly distinguished.
- [ ] Callers use methods/APIs when a synchronous result is required.
- [ ] Events are published only when there are consumers or clear domain value.
- [ ] Events do not mirror unnecessary per-field/persistence details.
- [ ] Events are published at appropriate transaction boundaries.
- [ ] Payloads are stable contracts and do not contain internal entities.
- [ ] Consumers implement idempotency and version/ordering rules where needed.
- [ ] Logs, metrics, and traces are used for technical milestones instead of publishing events for every step.
- [ ] Externalized events have documented schemas, compatibility, and lifecycles.
- [ ] Refactoring legacy events includes inventorying consumers, pending publications, and historical data.

Application events deliver value when they publish a meaningful business fact and allow consumers to react independently. Keeping events at that boundary helps Spring Modulith maintain loosely coupled modules, reduces the number of publications to operate, and makes contracts easier to understand, test, and evolve.
