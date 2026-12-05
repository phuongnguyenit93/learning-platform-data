# Outbox Table

In a Spring Modulith application, a module often publishes an application event to notify other modules that a business operation has occurred. Other modules register listeners to react to that event. This organization reduces direct dependencies between modules, but introduces a reliability requirement: if the process stops right after the business transaction commits, the application must have a way to know which listeners have not finished processing.

An outbox table solves the problem of storing the intent to deliver an event alongside business data. Spring Modulith provides the **Event Publication Registry** to track event deliveries to transactional listeners. With relational storage configured, the registry writes publications to the `EVENT_PUBLICATION` table. This is a durable ledger for application event delivery within the application; it is not inherently a message broker or a shared queue across multiple systems.

## 1. Why Store Publications in the Database?

Suppose the `orders` module saves an order and publishes `OrderPlaced` so the `inventory` module reserves stock and the `notifications` module sends a notification. If the application only dispatches events in memory, there is a window vulnerable to event loss:

1. The transaction saving the order has committed.
2. The application is about to invoke the listener or hand the event off to an asynchronous executor.
3. The process stops before the listener finishes processing.

When the application restarts, the order data is still present, but there is no durable record indicating that event delivery work remains unfinished. The listener might never be invoked again.

A common manual approach is to write business data and send a message to a broker in the same flow. These two operations belong to two different resources, so there cannot inherently be a single ACID transaction covering both. If the database commits but sending the message fails, the system loses the message. If the message is sent but the database transaction rolls back, the system may receive a notification about a business operation that does not exist.

The transactional outbox pattern addresses this point by writing an event record into the same database and within the same transaction as the business change. After the transaction commits, another component reads the record and performs event delivery. As a result, business data and the work-tracking record either succeed together or roll back together.

In Spring Modulith, the Event Publication Registry handles publication tracking for transactional application event listeners. When using the registry, the application does not need to create a separate custom status table just to know which listeners have completed an internal publication.

## 2. What Does the `EVENT_PUBLICATION` Table Store?

The registry tracks one publication per **event and listener** pair. If an event has three transactional listeners, the registry can manage three independent publications. This matters because one listener may finish while another is still pending or encounters an error.

Conceptually, a publication row contains the following information:

| Field | Meaning |
| --- | --- |
| Publication ID | Unique identifier of the event delivery to a single listener. |
| Listener ID | Identifier of the listener receiving the event. The registry uses this to determine the target to reprocess. |
| Event type | Java type of the stored event, typically represented by its fully qualified type name. |
| Serialized event | Event content converted into a storable format so it can be restored when needed. |
| Publication date | Timestamp when the publication was registered. |
| Completion date | Timestamp when the listener completed; a missing value indicates the publication has not been marked completed. |

With the relational event publication registry, the default table is usually named `EVENT_PUBLICATION`. The exact table name, data types, column lengths, and column naming depend on the persistence adapter and Spring Modulith version. Check the migration/schema provided by the exact adapter in use before writing SQL that depends on physical structure.

Status can be interpreted in a straightforward way:

- Publication without a `completion date`: the listener has not yet been recorded as completed by the registry. This group needs monitoring and may require reprocessing.
- Publication with a `completion date`: the listener completed that event delivery.
- Publications for different listeners are tracked independently; do not infer that the entire event is finished from the status of just one listener.

The registry can also be configured to move completed publications to an archive rather than keeping them in the active table. Completion and archiving policies should be chosen based on the version, adapter, and auditing requirements of the application.

## 3. Publication Lifecycle and Transactions

A typical flow for an event processed post-commit proceeds as follows:

```mermaid
sequenceDiagram
    participant O as Order module
    participant DB as Database
    participant R as Event Publication Registry
    participant I as Inventory listener

    O->>DB: Save order
    O->>R: Register publication for listener
    Note over O,DB: Same business transaction
    O->>DB: Commit
    DB-->>I: Deliver OrderPlaced after commit
    I->>I: Reserve inventory
    I->>R: Mark publication completed
```

Steps to understand clearly:

1. **The source module publishes the event within the business transaction.** The event should describe something that has happened, such as `OrderPlaced`, rather than requiring the receiving module to call back into the source module to query state.
2. **The registry registers publications for matching transactional listeners.** The publication record participates in the transaction publishing the event. Thus, if the business transaction rolls back, the corresponding publication record is not committed either.
3. **The transaction commits.** Business data and publication information become durable together.
4. **The listener is invoked once the transaction has committed.** With `@ApplicationModuleListener`, Spring Modulith provides a way to declare a listener that runs asynchronously and in its own transaction.
5. **The listener processes successfully.** The registry records the publication as completed. If the listener fails before being marked completed, the publication remains in an incomplete state so it can be considered for reprocessing.

`@ApplicationModuleListener` is a convenient choice for inter-module listeners that need post-commit processing. An ordinary listener without the corresponding transactional mechanism will not automatically have the same publication-tracking guarantees. Therefore, verify the listener's actual annotations and configuration rather than assuming every `@EventListener` is recorded in the registry.

## 4. Example of Publishing and Receiving Events

The example below illustrates an orders module saving an order and publishing `OrderPlaced`. The `Order`, `OrderRepository`, and stock reservation operations are illustrative domain elements; they should be replaced with your application's model.

First, declare an event carrying the data needed by receiving modules:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {
}
```

The source module saves the order and publishes the event within the same transaction:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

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
    public UUID placeOrder(OrderRequest request) {
        Order order = orders.save(Order.create(request));

        events.publishEvent(
                new OrderPlaced(order.getId(), Instant.now()));

        return order.getId();
    }
}
```

The inventory module registers a listener:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    private final InventoryService inventory;

    InventoryOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void reserveInventory(OrderPlaced event) {
        inventory.reserveFor(event.orderId());
    }
}
```

When the relational Event Publication Registry is configured for your persistence stack, Spring Modulith manages publications for this listener. The application must declare the storage starter/adapter matching its version—such as the JPA or JDBC adapter—and ensure the adapter's schema is initialized via migrations or the chosen schema initialization mechanism. Do not manually create a table with the same name as the framework's schema using a guessed structure.

Events should carry immutable data sufficient for the listener to perform its work. Avoid putting JPA-managed entities, lazy proxies, or objects tied to a database session directly into the payload. When an event is serialized for storage, the listener may be invoked again in another process or at a later time; the payload must be restorable independently of the original persistence context.

## 5. Observing Pending Publications

When investigating a listener that did not run or did not finish, the first question is whether any publications remain unmarked as completed. With a default relational schema having the corresponding columns, an illustrative query could be:

```sql
SELECT
    ID,
    LISTENER_ID,
    EVENT_TYPE,
    PUBLICATION_DATE,
    COMPLETION_DATE
FROM EVENT_PUBLICATION
WHERE COMPLETION_DATE IS NULL
ORDER BY PUBLICATION_DATE;
```

The query above is only an example using common table/column names. Adjust it to the actual schema generated by your project's adapter and version. Do not manually update `COMPLETION_DATE` just to make a row appear completed: doing so can cause the registry to skip work that has not actually finished.

Helpful questions when inspecting the table:

- Are there any incomplete publications older than normal operational thresholds?
- Are publications concentrated on one `LISTENER_ID` or distributed across multiple listeners?
- Is the number of incomplete publications growing continuously or only spiking briefly?
- Does the age of the oldest publication exceed the disruption window acceptable to the business?

In production operations, monitor at least the count of incomplete publications, the age of the oldest publication, and completion rates per listener. Alerting on backlog age and trend is usually more useful than alerting whenever the table has a single incomplete row, since asynchronous listeners normally take a short moment to process.

## 6. Recovery, Retries, and Handling Duplicates

Incomplete publications provide the information the registry uses to recover work. Spring Modulith supports reprocessing incomplete publications via the event publication registry mechanism; automatic behavior on application startup and exact configuration options should be verified against your application's version, adapter, and runtime configuration. In operational design, know clearly which publications are automatically resubmitted, when manual reprocessing needs to be triggered, and how to observe persistent failures.

Retries mean a listener may be invoked more than once for the same business operation. For example, a listener may call a payment service successfully, but the process stops before the registry records the publication as completed. Upon reprocessing, the listener may call the payment service again. Therefore, never rely on the assumption that "a listener runs only once."

Design listener operations to be idempotent: receiving the same event multiple times still produces a single correct business outcome. Common techniques include:

- Using `orderId` or the event ID as a unique business key for the performed operation.
- Placing a unique constraint on records such as reservations or notification deliveries to prevent duplicate results.
- Passing an idempotency key when calling external APIs if the provider supports it.
- Checking the current state before performing a state transition, while keeping the check and update within the appropriate transaction.

Idempotency must also cover external side effects. A separate database transaction inside a listener cannot by itself make an HTTP call to another system atomic with marking a publication completed.

If a publication repeatedly fails, retain enough information for investigation: target listener, event type, publication timestamp, error cause, and attempt count if the application has a mechanism for tracking retry counts. After fixing the root cause, reprocess only through a controlled procedure and ensure the listener is safe for repeated execution. Never delete incomplete publications just to clear a backlog.

## 7. Managing Data Lifecycle in the Table

Completed publications can still consume storage if kept indefinitely. Depending on auditing requirements and registry configuration, the application can delete completed publications or move them to an archive. This policy should answer three questions:

1. How long must completed publication history be retained?
2. Which teams are permitted to query archived data during incident investigations?
3. Is there a retention/cleanup process that guarantees incomplete publications are not accidentally deleted?

Event payloads may contain sensitive business data. Include only fields the listener actually needs in the event, apply appropriate database access permissions, and consider payload retention limits. Long-term event storage also introduces backward-compatibility requirements: if you rename packages, rename classes, or change event structure, older payloads may still need to be deserialized for retries. Have an event versioning strategy or maintain the ability to read old payloads throughout the retention period.

Prefer the schema and indexes provided by the adapter. If backlog queries need optimization, measure against real data and modify the schema according to the adapter's guidelines; avoid altering framework tables directly without migrations and a corresponding upgrade plan.

## 8. Testing Outbox Behavior

Tests should verify both the atomicity of recording publications and listener behavior:

- **Transaction commit:** save an order and publish an event; after commit, the transactional listener's publication is recorded and the listener can process it.
- **Transaction rollback:** if the transaction saving the order rolls back, the publication registered in that transaction must not remain as committed work.
- **Listener failure:** when a listener throws an exception before completing, the publication must not be falsely marked completed.
- **Reprocessing:** after the cause of failure is fixed, the incomplete publication can be reprocessed and business state remains correct when the listener runs repeatedly.
- **Multiple listeners:** the completed state of one listener must not obscure the incomplete publication of another listener.

Note when writing integration tests: a test wrapped in `@Transactional` that ends with a rollback typically does not produce a real commit, so post-commit listeners may not be triggered as expected. Design tests with clear transaction boundaries so that the transaction under test genuinely commits before verifying the listener and publication state.

## 9. When Is a Dedicated Outbox Needed?

The Event Publication Registry is well suited for tracking application event delivery to transactional listeners inside a Spring Modulith application. The registry table represents publication state per listener; its primary goal is to make internal event processing observable and recoverable.

If the requirement is to publish messages to Kafka, RabbitMQ, or an external system with dedicated message contracts, partition keys, retry schedules, dead-letter queues, and independent scale, design that integration explicitly. A dedicated relay or outbox for the message broker may be needed, depending on how events are externalized and what infrastructure guarantees are required. Do not treat the presence of `EVENT_PUBLICATION` as proof that every external message has been acknowledged by the broker.

This boundary helps pick the right tool: use the registry for internal publications managed by Spring Modulith; use appropriate broker integration mechanisms when communicating over messaging infrastructure; and always design listeners/consumers to handle duplicates.

## Design and Operations Checklist

- [ ] The Spring Modulith persistence adapter is declared and the corresponding schema is managed via migrations or appropriate initialization configuration.
- [ ] Listeners requiring publication tracking are declared with a transactional mechanism, such as `@ApplicationModuleListener`.
- [ ] Events carry immutable data, can be serialized/deserialized, and contain enough information for independent listener processing.
- [ ] Events are published inside the business transaction that needs protection.
- [ ] Listeners are idempotent and handle repeated invocations safely.
- [ ] Observability is in place for the count and age of incomplete publications per listener.
- [ ] Policies exist for retries, failure investigation, and retention of completed publications.
- [ ] Integration tests cover commits, rollbacks, listener failures, reprocessing, and multiple listeners.

When these points are met, the publication table becomes a durable trail helping the team detect and recover unfinished event delivery work while keeping inter-module communication loosely coupled.
