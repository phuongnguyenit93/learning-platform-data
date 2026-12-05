# Storing Publications in Spring Modulith

When a module publishes an application event to notify another module, calling `publishEvent()` only starts the event delivery process. The listener may run after the business transaction has committed, run asynchronously, or fail due to issues with the database, an external service, or the application process. If the application keeps processing state only in memory, a restart can lose track of unfinished listeners. Spring Modulith solves this tracking problem with the **Event Publication Registry**: the registry records the publication to be delivered to each listener and updates its status when the listener completes.

In the `SPRING_MODULITH_APPLICATION_EVENTS` module, storing publications is part of organizing inter-module communication. The goal is to maintain clear business boundaries, reduce direct coupling between publishers and listeners, and retain sufficiently reliable data to detect and recover incomplete event deliveries.

## 1. Distinguishing Event, Publication, and Listener

These three concepts are closely related but have distinct meanings:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event** | A business event emitted by a publisher, describing what happened | `OrderCompleted` |
| **Listener** | A component registered to receive and handle a given event type | Inventory module updates committed stock |
| **Publication** | A single delivery of a specific event to a specific listener | Delivering `OrderCompleted` with `eventId` to the inventory update listener |

An event may interest multiple listeners. Therefore, the registry tracks publications per listener. If the `OrderCompleted` event is delivered to both an inventory listener and a billing listener, the completion statuses of the two publications are independent: the inventory listener succeeding does not mean the billing listener also succeeded.

A publication is also not synonymous with a business event log. An event describes what occurred; a publication records the delivery progress of that event to a listener. The registry does not replace business history that the application needs to store for auditing, lookup, or reporting.

## 2. Lifecycle of a Publication

For listeners with transaction boundaries, Spring Modulith coordinates event publishing and the registry along an observable lifecycle:

1. **The publisher emits an event inside a business transaction.** The source module updates aggregate state and calls `ApplicationEventPublisher.publishEvent()`.
2. **The registry records pending publications.** Each eligible transactional listener gets its own publication. With a properly configured persistent repository, the publication record is durably saved within the event-publishing transaction context.
3. **The listener is invoked at the appropriate phase.** A listener using `@TransactionalEventListener` can process post-commit. `@ApplicationModuleListener` is Spring Modulith's convenient option for module-boundary listeners and supports post-commit processing according to the annotation's configuration.
4. **The registry marks completion.** When the listener finishes successfully, the corresponding publication is marked completed.
5. **Unfinished publications are retained.** If the listener throws an exception or the process stops before the registry records completion, the publication remains incomplete so it can be observed and reprocessed.

The key point is that the registry tracks each delivery individually. For instance, if an event has three listeners and only the third fails, the two completed publications keep their completed status; the third publication remains the item requiring attention.

```mermaid
flowchart TD
    A[Business transaction] --> B[Publisher emits application event]
    B --> C[Registry creates publication per listener]
    C --> D[Transaction commits]
    D --> E[Listener processes event]
    E --> F{Processing succeeded?}
    F -->|Yes| G[Mark publication completed]
    F -->|No or process stops| H[Keep publication incomplete]
    H --> I[Observe and perform appropriate retry]
    I --> E
```

### Why Does Commit Timing Matter?

Suppose the orders module saves status `COMPLETED` and publishes `OrderCompleted`. The inventory module should react only to a committed order. If a listener ran before commit and the source transaction subsequently rolled back, the inventory module could update state based on a change that never became official data.

`@TransactionalEventListener` binds execution timing to the transaction, commonly `TransactionPhase.AFTER_COMMIT`. Spring Modulith provides `@ApplicationModuleListener` to declare listeners in a way suited for inter-module communication. When using post-commit listeners, keep in mind that the source transaction has already ended; if the listener needs to write data, it must have its own processing transaction per application configuration.

If an event is published outside an active transaction, transaction-bound listeners may not be invoked by default. Therefore, events representing business changes must be emitted from the transaction that owns those changes. Do not rely on the registry to turn an out-of-transaction event publish call into an atomic business transaction.

## 3. What Does the Event Publication Registry Store?

The registry needs enough information to identify which event is being delivered to which listener and what state the publication is in. Conceptually, a record typically contains:

- **Publication identifier:** distinguishes each individual delivery.
- **Listener identifier:** identifies the listener receiving the event.
- **Publication date:** indicates when the publication was created.
- **Serialized event content:** the data required to reconstruct the event during durable storage.
- **Completion date:** populated when the listener succeeds; incomplete publications lack this timestamp.

Table names, column names, and physical layout depend on the storage implementation and Spring Modulith version. Let the corresponding integration manage the schema per your version's documentation, or incorporate the schema into your project's migration workflow if schema management is centralized. Do not treat internal structure as a stable API for business modules to query directly.

`EventPublicationRegistry` is the component coordinating publication registration and completion. `EventPublicationRepository` is the underlying storage abstraction. Separating these two roles lets the application use a repository suited to its data infrastructure without forcing publishers or listeners to know how records are stored.

## 4. Choosing Where to Store Publications

### In-Memory Storage

An in-memory repository is useful for simple experimentation or applications that accept losing tracking state when the process stops. It is not the right choice if publications must be recovered after a restart: data in RAM disappears with the process.

### Durable Database Storage

For applications requiring reliable event delivery, configure a durable storage integration compatible with Spring Modulith and the application's data platform. Spring Modulith provides integrations for options such as JPA, JDBC, and MongoDB; exact dependencies and configuration must match the BOM, Spring Boot version, and Spring Modulith version used by the project.

For example, in an application using JPA, the integration dependency can be declared as follows when your project version provides the corresponding starter:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jpa</artifactId>
</dependency>
```

Manage versions through your project's Spring Modulith BOM rather than picking an unaligned starter version manually. For JDBC or MongoDB, choose the corresponding integration. Only add integrations the application actually uses, and verify that the schema, permissions, and transaction manager work in the deployment environment.

Durable publication storage brings two main benefits:

- Publication state survives application restarts, making it possible to find unfinished deliveries.
- Recording events and publications can join the same business transaction when repositories and transaction configuration are properly integrated. If the transaction rolls back, business data and corresponding publications do not become unintentionally separated.

The second benefit depends on actual configuration. Verify that the repository uses the right database and transaction manager, especially when the application has multiple datasources or multiple transaction managers.

### Enabling Reprocessing of Incomplete Publications on Startup

With a persistent event publication registry, the application can instruct Spring Modulith to republish outstanding publications on startup. A commonly used configuration example:

```yaml
spring:
  modulith:
    events:
      republish-outstanding-events-on-restart: true
```

Verify the property against your application's exact Spring Modulith version. Enabling this mechanism means the application will attempt to redeliver incomplete publications on startup; it does not automatically fix business bugs causing a listener to fail, nor does it establish an exactly-once processing guarantee.

## 5. Publisher and Listener Example

The publisher simply emits a business event carrying the required data. It does not need to know how the inventory or billing module will handle the event.

```java
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant completedAt
) {}
```

```java
@Service
class OrderApplicationService {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderApplicationService(
            ApplicationEventPublisher events,
            OrderRepository orders
    ) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();

        events.publishEvent(new OrderCompleted(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        ));
    }
}
```

A listener in another module depends only on the event contract:

```java
@Component
class InventoryOnOrderCompleted {

    private final InventoryService inventory;

    InventoryOnOrderCompleted(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        inventory.confirmOrder(event.orderId());
    }
}
```

In this example, the publisher emits the event inside the transaction updating the order. The listener is declared with `@ApplicationModuleListener`; Spring Modulith can track the publication for that transactional listener. When the listener completes, the registry updates the corresponding publication. If processing fails, the incomplete publication can be observed and republished according to configured mechanisms.

`eventId` in the example is a business identifier useful for idempotency and tracing. The registry's publication identifier and the event identifier inside the payload serve two different purposes: one event can have multiple publications, each tied to one listener. Do not conflate these two identifiers.

## 6. Retries and Handling Incomplete Publications

An incomplete publication can occur for several reasons: the listener threw an exception, the database was temporarily unavailable, an external service timed out, or the process stopped after the listener performed partial work. Recovery should depend on the specific cause.

An operational procedure should include these steps:

1. Identify the incomplete publication, event type, listener, and publication timestamp.
2. Inspect corresponding logs or traces to determine why the listener failed.
3. Fix the root cause, such as restoring a dependent service or correcting invalid input data.
4. Republish the publication using mechanisms supported by Spring Modulith or operational tooling provided by the application.
5. Verify that the listener succeeded and the registry recorded the publication as completed.

Spring Modulith provides APIs for working with incomplete publications, including the `IncompleteEventPublications` abstraction. You can use this API to build operational views or controlled recovery workflows. Specific method calls should follow the Javadoc of the version in use; do not manually update or delete registry records via SQL to force a completed status.

### Retry Does Not Mean Exactly-Once

Suppose a listener successfully sent a request to a payment service, but the process stopped before the registry recorded the publication as completed. After restart, the publication may be re-sent. The payment service could then receive the same request a second time.

Therefore, listeners should be designed to be idempotent: processing the same event repeatedly produces no unintended extra business effects. A common approach is storing the processed `eventId` in the same transaction as internal data updates:

```java
@Transactional
public void confirm(OrderCompleted event) {
    if (processedEventRepository.existsById(event.eventId())) {
        return;
    }

    inventoryRepository.confirmOrder(event.orderId());
    processedEventRepository.save(
            new ProcessedEvent(event.eventId())
    );
}
```

The example above illustrates the idea; ensure checking and recording `eventId` have a unique constraint so two concurrent executions cannot both pass the check. For external system side effects, use an idempotency key supported by that system or an appropriate reconciliation workflow. Saving `eventId` only after calling an external service does not by itself create atomicity between the two systems.

Do not retry indefinitely for a publication that always fails due to invalid data. Rate-limit retries, separate recoverable errors from errors needing intervention, and establish manual handling procedures where necessary.

## 7. Publication Registry and Transactional Outbox

The Event Publication Registry and Transactional Outbox share a common idea: both persist enough state so message delivery does not depend solely on a single process's memory. However, their scopes of use differ.

| Mechanism | Focus | Typical target |
| --- | --- | --- |
| Event Publication Registry | Track publications of application events to transactional listeners inside the application | Listeners in Spring Modulith modules |
| Transactional Outbox | Store outbound messages in the same business transaction, followed by a forwarding process | Message brokers or external systems |

The registry can support a listener that forwards events to a broker: the listener sends the outbound message and completes the publication once the send is confirmed per broker protocol. Even so, there is a window between the broker receiving the message and the registry recording listener completion. If the process stops inside that window, the send may repeat. External consumers still need idempotency or deduplication mechanisms.

If the requirement is storing a message queue for multiple independent processes to forward to a broker, evaluate a Transactional Outbox and broker capabilities. Do not assume the Event Publication Registry is a general-purpose distributed queue with leases, load distribution, or an exactly-once guarantee for all side effects.

## 8. Testing Publication Storage

Testing listeners in isolation verifies business logic, but is not enough to prove the registry stores and recovers publications properly. With durable storage integrations, include integration tests using the same repository type and transaction manager as the production environment.

Important scenarios include:

- **Successful commit:** publish an event inside a transaction, verify the publication is created and the listener is called in the expected phase.
- **Listener completion:** verify the publication transitions to completed after the listener finishes successfully.
- **Listener failure:** make the listener throw a controlled exception, verify the publication remains incomplete and can be found via the appropriate API.
- **Restart:** with a persistent store, verify incomplete publications remain after recreating the application context or test process.
- **Retry:** republish after fixing the error, verify final state and confirm business side effects are not duplicated.
- **Rollback:** roll back the business transaction and verify no orphaned publication remains for the uncommitted change, within the guarantees of the chosen transaction configuration.
- **Multiple listeners:** verify each publication's status is tracked independently.

When testing with `@ApplicationModuleTest` or Spring Boot integration tests, respect module boundaries and use real transactions when verifying durability. A test using only an in-memory repository does not prove that a JPA, JDBC, or MongoDB configuration can recover data after a restart.

## 9. Observability and Operations

The registry provides data on event delivery status, yet the application still needs to turn that data into clear operational signals. Useful metrics and details include:

- Count of incomplete publications, broken down by listener and event type.
- Age of the oldest incomplete publication; a publication lingering too long usually warrants investigation.
- Event emission time, listener start time, and completion time if the application records these milestones.
- Exceptions, correlation IDs, and event identifiers in logs or traces.
- Outcome of each recovery attempt so operators know whether a publication was resolved or is still failing.

Alert when the incomplete publication count spikes unusually or when a publication exceeds expected processing duration thresholds. A consistently slow listener may indicate an upstream/downstream dependency issue; a fixed cluster of failing events may point to a schema change or incompatible data.

Do not log full event payloads if payloads contain sensitive data. Prefer logging event ID, event type, listener, and correlation ID. The registry must store enough data for recovery; logs and metrics should expose only what is necessary for observability.

Completed publications may be retained longer than strictly required operationally to assist investigations. However, establish a retention policy suited to database capacity and auditing requirements. Clean up only completed publications using supported APIs or integration mechanisms; strictly avoid deleting incomplete publications just to lower alert counts.

## 10. Common Design Mistakes

| Mistake | Consequence | How to address |
| --- | --- | --- |
| Using only in-memory storage for flows needing recovery | Publications are lost when the process stops | Configure a persistent repository |
| Publishing events outside a transaction for business changes | Business state and publications can drift out of sync | Publish events inside the transaction owning the change |
| Treating retries as exactly-once processing | Side effects can execute multiple times | Design idempotent listeners |
| Using events containing full entities or large object graphs | Payloads are hard to serialize and brittle across model changes | Use immutable, compact events carrying needed identifiers/data |
| Renaming listeners or event structures without considering stored data | Old publications may be hard to reconstruct or route | Manage event and listener compatibility across upgrades |
| Deleting failed publications via SQL | Loses track of unfinished deliveries and hides bugs | Investigate and recover via operational APIs |
| Treating the registry as a distributed message broker | Wrong expectations about load distribution and delivery guarantees | Choose an Outbox/broker when an external queue is needed |

In particular, events can remain in the database across multiple deployments. When changing class names, packages, field types, or serialization formats, consider the ability to read old events back. You may need compatible constructors or serializers, a data migration strategy, or controlled drainage of older publications before removing corresponding code.

## 11. Adoption Workflow in a Module

When introducing publication storage into a business flow, you can implement in the following order:

1. Identify the event representing a business occurrence and which module owns the event-publishing transaction.
2. Declare an immutable event with an identifier containing only data needed by consumers.
3. Publish the event inside the business transaction via `ApplicationEventPublisher`.
4. Declare an appropriate transactional listener, commonly using `@ApplicationModuleListener` for inter-module communication.
5. Choose a persistent storage integration matching the database and configure the transaction manager.
6. Configure recovery of incomplete publications on restart if operational requirements call for it.
7. Ensure listeners are idempotent and define how long-lived failures are handled.
8. Write integration tests for commits, rollbacks, listener failures, restarts, and retries.
9. Monitor incomplete publications, their age, and recovery outcomes in production.

Publication storage enables Spring Modulith to make application event delivery observable and recoverable. Combining in-transaction event publishing, post-commit listener execution, a persistent Event Publication Registry, and idempotent logic allows modules to communicate via events with higher reliability while preserving independent business boundaries. This mechanism establishes a foundation for dependable event delivery; final quality still depends on transaction configuration, payload compatibility, and how each listener handles retries.
