# Choosing Internal Events

In Spring Modulith, application events are a way for a module to announce that a business occurrence has happened, so that interested modules can react without the emitting module calling each receiving module directly. However, not every call between modules should be turned into an event. Choosing internal events at the right time helps reduce dependencies and protect module boundaries; using events in the wrong place can make business flows hard to trace, hard to handle errors in, and hard to determine outcomes for.

**Internal events** are appropriate when the emitting module wants to announce that an event has occurred and does not need to control the details of how other modules react. If the caller needs an immediate result, needs to request a specific action, or must coordinate multiple synchronous steps, a service call or command is usually the clearer choice.

## 1. What is an internal event?

An internal event is a message emitted within the scope of a Spring Modulith application to announce a business occurrence. Events usually describe a fact that has already happened, such as:

- An order has been confirmed.
- Inventory has reserved stock for an item.
- An invoice has been issued.
- An account has been activated.
- A refund request has been approved.

The emitting module is responsible for the business fact and the event contract. Receiving modules register listeners to update read models, create follow-up tasks, or perform reactions within their own responsibility.

For example, the Orders module confirms an order and emits OrderConfirmed. The Inventory module can reserve stock, the Notifications module can prepare a notification, and the Analytics module can update aggregated data. Orders does not need to know which steps each module will perform.

An internal event is still a contract between modules. The fact that the event only travels within a single process does not mean other modules may access internal packages or depend on the emitting module's implementation.

## 2. Start from the communication need

Before creating an event, describe what the module needs to accomplish:

- Does it need to fetch data to return a result for the current request?
- Does it need to ask a module to perform an action?
- Does it need to announce a completed occurrence so interested parties can react on their own?
- Does it need to perform multiple independent side effects after the business transaction succeeds?
- Does it need to communicate with an external system or persist a message for later processing?

The answer determines the appropriate communication style. Do not start by looking for annotations or picking an async mechanism. Start with the business meaning and the outcome requirements.

A useful rule of thumb:

- **Requesting an action:** use a command or service API.
- **Requesting data:** use a query or service API that returns a result.
- **Announcing that something happened:** consider an event.
- **Communicating outside the application:** use an integration event or an externalization adapter with its own contract.

## 3. How do events, commands, and service calls differ?

| Mechanism | Meaning | What does the sender expect? | Dependency relationship |
|---|---|---|---|
| Service call | Invokes a specific operation or query | Usually needs an immediate result or error | Caller knows the callee's API |
| Command | Requests an intentional action | One place is responsible for handling the command | Clear target handler |
| Event | Announces an occurrence that has happened | Does not control how each subscriber reacts | Producer does not need to know the subscriber list |

Examples:

- PlaceOrderCommand requests creating an order.
- `OrderService.placeOrder()` is a direct call to execute order creation logic.
- OrderPlaced is an event indicating that an order has been successfully created.

Do not name an event like an imperative command, such as SendEmailNow or ReserveStockNow, if the actual meaning is requesting a module to perform an action. Those names belong to commands. An event should describe a fact in the past tense or an established state.

A command typically has one handler responsible for deciding the outcome. An event may have zero, one, or many listeners; the producer should not rely on a specific subscriber to complete mandatory logic unless the contract guarantees it.

## 4. When should you choose internal events?

Internal events are usually appropriate in the following situations:

**Multiple modules need to react to the same event.** The emitting module should not depend on the list of receiving modules. For example, OrderConfirmed can be used by Inventory, Notifications, and Analytics.

**Reactions can be decoupled from the main transaction.** After the order is committed, other modules can update projections or initiate their own work. Users do not necessarily have to wait for every reaction to finish.

**The emitting module does not need the listener's result.** If Orders only needs to confirm that the order was saved, it does not need to know whether Notifications sent an email or Analytics updated a dashboard.

**You want to publish a stable business fact.** Events can become contracts that allow other modules to extend behavior without modifying producer code.

**Reactions have separate lifecycles and recovery capabilities.** Listeners can have their own retries, observability, and error handling according to the receiving module's responsibilities.

Events are especially useful when the number of subscribers may grow over time. Adding a new listener does not require modifying the producer, provided the event contract remains suitable and module boundaries are respected.

## 5. When should you not use events?

Do not use events merely to avoid a method call. The following cases should usually keep a service call or command:

- The caller needs a return value to immediately decide the next step.
- The caller needs to know whether the operation succeeded or failed before returning a response.
- Two steps must succeed together or roll back together in one transaction.
- An operation has a single target handler and clear action-request semantics.
- The business flow requires strict control ordering across steps.
- The event merely wraps a synchronous call without adding meaningful boundaries or extensibility.

For example, if Checkout needs to ask Pricing to calculate the total amount before confirming an order, calling the Pricing API is clearer than emitting PriceRequested and waiting for a PriceCalculated event to come back in the same request. The latter creates a complex asynchronous workflow when the actual need is simply a query.

If a module must ensure Inventory has successfully reserved stock before confirming an order, do not emit OrderConfirmed and assume the Inventory listener will run immediately. Design a command/workflow with an explicit outcome, or model an asynchronous process with states and compensation if the business allows it.

## 6. Distinguish internal events from integration events

Internal events serve communication between modules within the same application. Integration events are contracts published to external systems or independent consumers.

| Criterion | Internal event | Integration event |
|---|---|---|
| Scope | Within the Modulith application | Over a broker/API to other systems |
| Consumers | Internal modules and listeners | External services, applications, or partners |
| Contract | May align with application models, but must stay stable across modules | Requires stricter versioning and compatibility |
| Transport | Spring application event | Kafka, message broker, or integration protocol |
| Security | Follows module boundaries and application access controls | Requires ACLs, authentication, data classification |
| Lifecycle | Typically moves with the application release lifecycle | Producer and consumers can deploy independently |

Do not put internal entities or persistence objects into integration events. When an event needs to be externalized, map intentionally from the internal business event to an external contract. This ensures internal changes do not automatically break partner systems.

Spring Modulith supports externalization for events configured accordingly, such as through metadata like Externalized. Do not mark every internal event as externalized. Only publish externally when there is an integration need and the owner, schema, version, data, and delivery policy have been defined.

## 7. Which module should own the event?

The module that owns the business fact should own the event contract describing that fact. If Orders decides that an order has been confirmed, OrderConfirmed belongs to the Orders contract. Other modules can consume the event through the published API.

Some principles:

- Place the event in the API package or named interface published by the owning module.
- Listeners of a receiving module reside inside the receiving module.
- The producer does not import listener implementations.
- Consumers do not access the producer's repositories or internal entities.
- Only publish the data necessary for subscribers to understand the event.
- Do not place shared events in an arbitrary common package without a module clearly owning the contract.

If multiple modules redefine the same event independently, semantics can gradually drift. Have a single source of truth for the contract with an owner. Consumers can build their own internal models from the published event, but they should not copy and alter the event's meaning.

## 8. Designing internal event payloads

The payload should contain enough data for listeners to fulfill their responsibilities without directly accessing the emitting module's internals. However, do not turn the event into a copy of the entire aggregate.

Example:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    long aggregateVersion,
    BigDecimal totalAmount,
    String currency
) {}
~~~

Commonly useful fields:

- A stable event ID for deduplication and investigation.
- An aggregate ID to identify the business object.
- Occurred-at timestamp to know when the event happened.
- Aggregate version or sequence if stale or out-of-order events must be detected.
- Business values needed by subscribers.
- Correlation/causation metadata if workflows need to be linked.

Avoid putting JPA entities, lazy proxies, repositories, services, or objects with circular references into the payload. Events should be immutable, easy to serialize when needed, and independent of persistence context state.

If a listener needs more detailed data, it can call the public query API of the module owning that data. Consider the trade-off: snapshot events reduce calls and help consumers process independently; ID-only events keep payloads small, but listeners must query the source and may observe state that has changed since the event occurred.

## 9. Choosing snapshot events vs. identifier-only events

There are two common design styles:

| Payload style | Advantages | Trade-offs |
|---|---|---|
| Snapshot containing fields needed at emission time | Listener processes using the event's data, less dependent on re-querying | Larger payload and requires schema management |
| Event containing ID and minimal metadata | Compact contract, avoids duplicating much data | Listener must query source module and may read newer state |

Choose a snapshot when the event's meaning is tied to values at the time it occurred. For example, OrderPaid should carry the paid amount and currency if listeners need to record that exact transaction.

Choose an ID when listeners need the current state or large payloads are unnecessary. However, you must provide a query API with clear boundaries and accept that queried data may already have changed.

Do not apply a single rule to every event. The key question is what subscribers need to know to react accurately to the published fact.

## 10. Choosing synchronous vs. asynchronous

Events can be processed synchronously on the emitting thread or asynchronously via a configured executor/listener.

| Processing style | Appropriate when | Impact |
|---|---|---|
| Synchronous | Short reactions, must finish in the same call flow, and time coupling is acceptable | Producer can be affected by listener duration and exceptions |
| After-commit, asynchronous | Reactions do not need to be in the request and should only run when the source transaction succeeds | Introduces latency, requires monitoring and recovery |
| Externalized via broker | Independent consumers or external systems need to receive the event | Adds transport boundary, serialization, and operations |

Do not choose async just for speed. Async changes semantics: callers do not receive direct results, errors happen after the request ends, and data may update with delay. Corresponding states, retries, idempotency, and observability are required.

With Spring Modulith, `@ApplicationModuleListener` is commonly used for listeners that run after commit and asynchronously according to framework semantics. Understand the transaction configuration, executor, and framework version in use. Do not assume every `@EventListener` has the same behavior.

## 11. Tying events to business transactions

An event such as OrderConfirmed should only be treated as a fact that occurred after the order-confirmation transaction commits successfully. If the transaction rolls back while a listener has already produced side effects, the system might send notifications or reserve stock for an order that does not exist.

With after-commit listeners, the high-level flow is:

~~~text
Begin transaction
       |
       v
Update order state
       |
       v
Publish OrderConfirmed
       |
       v
Commit transaction
       |
       v
Invoke after-commit listener
       |
       v
Update projection / trigger follow-up
~~~

If the transaction rolls back, after-commit listeners must not perform side effects as if the event had committed. Tests should cover both commit and rollback paths.

Do not confuse publishing an event in the application context with persisting an event durably. If recovery across restarts or delivery to a broker is required, you must understand the publication registry, outbox, or externalization adapter in use.

## 12. Error handling and listener resilience

When a listener fails, you must decide whether the error is retryable, permanent, or a business error that can be ignored. For listeners tracked by Spring Modulith via the Event Publication Registry, incomplete publications can be identified and recovered through an appropriate mechanism.

Some principles:

- Do not catch an exception and merely log it if the publication needs to be marked failed for retry.
- Listeners must be idempotent because resubmission can cause the same event to be processed again.
- Retries should have bounds, backoff, and alerts when budgets are exhausted.
- Invalid payload or schema errors need quarantine/dead-letter handling per policy.
- If an external operation has an indeterminate outcome, reconcile before retrying or compensating.
- Record an audit trail for skip or compensation decisions.

The Event Publication Registry tracks publications to listeners; it does not by itself replace an event store or the application's entire retry policy. When events have important side effects, design persistence and operational procedures explicitly.

## 13. Avoiding hard-to-control event chains

Events help reduce direct dependencies, but they can create confusing business flows if listeners emit further events without discipline.

Example of a chain:

~~~text
OrderConfirmed
      |
      v
InventoryReserved
      |
      v
PaymentRequested
      |
      v
PaymentCaptured
      |
      v
ShipmentCreated
~~~

This chain can be valid if it models an asynchronous workflow with explicit states, timeouts, and compensation. However, if each listener emits the next event without an orchestrating owner, understanding the whole process and handling failures becomes much harder.

When a workflow has multiple mandatory steps, branching conditions, timeouts, or compensation, consider a process manager/saga or an orchestrating application service. Events can signal the result of each step; they do not need to replace the place that manages workflow state.

Name events after facts that have already happened and emit them only after the module owning that fact confirms the state. Avoid emitting speculative or intent-based events as though the action has already completed.

## 14. Preserving module boundaries with published contracts

A consumer should only depend on the event contract published by the emitting module. Do not import classes in internal packages, entities, or repositories of another module.

If Spring Modulith detects that module A depends on an internal type of module B, treat that as a signal to review the design. Module B may need to publish the event type via a named interface, or the consumer may need to use a different API.

Internal events do not mean every module should read every event. Only modules with a business reason should register listeners. Avoid using a generic event like EntityChanged and letting many consumers query and guess what changed.

Contracts should have an owner, semantics, payload, version, and change rules. When adding fields or changing meaning, evaluate existing consumers and pending publication records.

## 15. Example of publishing and receiving events in Spring Modulith

The Orders module emits an event after confirming an order:

~~~java
@Service
class OrderConfirmationService {

    private final ApplicationEventPublisher events;

    OrderConfirmationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void confirm(Order order) {
        order.confirm();

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            order.getId(),
            Instant.now(),
            order.getVersion(),
            order.getTotalAmount(),
            order.getCurrency()
        ));
    }
}
~~~

The Notifications module registers a listener:

~~~java
@Component
class OrderNotificationListener {

    private final NotificationService notifications;

    OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.prepareOrderConfirmation(event.orderId());
    }
}
~~~

Illustrative example. In a real application, the event ID should be generated deterministically or stored alongside the transaction/outbox if deduplication across restarts is required. Do not pass the Order entity into the listener; the payload carries only the required contract.

If Notifications needs to send an email to an external system, the listener can write a durable notification job/outbox record for a worker to send later. Do not keep the listener's transaction open while calling an email service or waiting on the network.

## 16. Testing the decision to use events

Tests should verify both contract and semantics:

1. The module emits the event properly when the business fact is established.
2. A transaction rollback does not trigger after-commit listeners.
3. The listener receives the expected payload and does not access the producer's internal packages.
4. The listener is not invoked if the event is not emitted.
5. Multiple listeners can react independently against the contract.
6. Listener failures are not swallowed if the publication requires retries.
7. Redelivery does not produce duplicate side effects.
8. Consumers do not assume global ordering when the event has no ordering guarantee.
9. Payload changes remain compatible with existing listeners.
10. Spring Modulith structural checks detect no unintended dependencies on internal packages.

Use unit tests to verify handler logic and integration tests to verify transactions, event publication, and listener wiring. For asynchronous listeners, await the final condition with a finite timeout; do not assert immediately after publishing if work is not yet complete.

## 17. Decision checklist

Before choosing an internal event, answer these questions:

- Is this a business occurrence that already happened, or just a request for an action?
- Does the emitting module need a synchronous result from the receiver?
- Could one or multiple subscribers be interested?
- Can the reactions be decoupled from the main transaction?
- Is the event emitted after the business state commits?
- Does the emitting module own and publish a clear contract?
- Does the payload contain sufficient data without exposing internal implementation?
- Can the listener handle repeated processing safely?
- Is there a policy for errors, retries, pending publications, and observability?
- Is the event strictly internal, or does it actually need externalization?
- If the workflow has multiple mandatory steps, is a process manager or saga needed?

If the answers show that the caller needs to drive an action and receive an immediate result, use a service/command. If the goal is to publish a fact for independent modules to react to, an internal event is the appropriate choice.

## 18. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using events instead of every service call | Control flow becomes hidden and outcomes are hard to know | Use events for notifications, services/commands for requests |
| Events with imperative names | Unclear whether something happened or was only requested | Name after business facts |
| Producer depending on specific listeners | Loses decoupling benefits | Publish a contract and let subscribers register independently |
| Payload containing entities or repositories | Leaks implementation and is hard to serialize | Use immutable event DTOs |
| Listeners reading internal packages | Violates module boundaries | Use published event/query APIs |
| Async without retries/idempotency | Failures can drop reactions or duplicate side effects | Design recovery and deduplication |
| Emitting events before transaction establishment | Listeners may react to rolled-back data | Use appropriate after-commit semantics |
| Using events as a workflow engine | Reaction chains are hard to trace and lack an owner | Use a process manager/saga when orchestration is needed |
| Externalizing every internal event | External contracts become tied to internal models | Create dedicated integration events when needed |

Choosing internal events is a decision about boundaries and communication semantics, not merely a technical choice between an annotation and a method call. When events accurately express business facts, have clear owners, carry stable payloads, and have listeners designed for failures and redelivery, Spring Modulith can scale cross-module reactions while keeping the architecture understandable and operable.
