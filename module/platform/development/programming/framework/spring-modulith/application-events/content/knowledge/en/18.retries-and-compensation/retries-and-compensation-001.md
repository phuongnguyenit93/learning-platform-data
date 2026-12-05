# Retry event

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate through business events, reducing direct dependencies and keeping module boundaries clear. When a listener encounters an error, the application needs a way to retry processing without losing the event and without creating unintended duplicate side effects. This is the role of event retry.

This lesson focuses on the lifecycle of delivering an event to a listener, how Spring Modulith records incomplete publications, how to trigger retries, and the conditions for safe retries. Retry handles recoverable technical errors; compensation handles business state that needs to be reversed or adjusted when the original workflow cannot continue.

## 1. Why do listeners need retry?

Suppose the Order module saves an order and publishes an OrderPlaced event. The Inventory module receives the event to reserve stock. The order creation transaction may have committed successfully, but the inventory reservation listener encounters a timeout when calling the inventory service. Relying only on in-memory listener calls means the process could stop before finishing, leaving the application with no way to know which events were not delivered successfully.

Common errors include:

- Dependent services are temporarily unavailable or return network errors.
- Databases, message brokers, or external APIs time out.
- Rate limiting causes calls to be temporarily rejected.
- The application restarts right while the listener is processing.
- The listener has completed part of the work before an error occurs.

Not every error should be retried. Timeouts, connection errors, and HTTP 503 are usually recoverable. Invalid data, business rule violations, or permanently rejected requests require data fixes, manual handling, or compensation. Infinitely retrying an unrecoverable error only increases load and obscures the root cause.

## 2. Publication lifecycle in Spring Modulith

Spring Modulith provides the Event Publication Registry to track the delivery of an event to each transactional listener. The registry stores one publication for each listener that needs to receive the event. When a listener processes successfully, the publication is marked as completed. If the listener fails, the publication remains in an incomplete state so the application can inspect and resubmit it.

For listeners using **@ApplicationModuleListener**, the typical processing flow has the following characteristics:

- The listener is invoked after the transaction that published the event commits.
- Listener processing runs asynchronously.
- The listener executes in its own separate transaction, independent of the transaction that published the event.

As a result, an error in the receiving module does not roll back the already-committed business transaction in the publishing module. The registry can also record incomplete publications for later recovery.

~~~mermaid
flowchart TD
    A["OrderService saves the order"] --> B["Publish OrderPlaced in transaction"]
    B --> C["Registry records publication for listener"]
    C --> D{"Transaction committed?"}
    D -->|No| E["Rollback: publication is rolled back with transaction"]
    D -->|Yes| F["Listener starts processing after commit"]
    F --> G{"Listener succeeded?"}
    G -->|Yes| H["Mark publication completed"]
    G -->|No| I["Publication remains incomplete"]
    I --> J["Retry per application policy"]
    J --> F
~~~

The registry only provides durable tracking when the application uses an implementation that persists publications to an appropriate database, such as Spring Modulith's JDBC or JPA adapter. Dependencies, schema, and transaction manager must be configured to match how the application stores data. If only an in-memory mechanism is used, tracking state can be lost when the process stops; that approach does not satisfy recovery requirements across restarts.

## 3. Publishing events and handling with module listeners

An event should describe a business occurrence that has already happened, carrying enough data for the listener to process without directly accessing internal repositories of the publishing module. It should include a stable identifier to support deduplication.

~~~java
public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

The Order module publishes the event within the same transaction as saving the order:

~~~java
@Service
class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void placeOrder(CreateOrder command) {
        Order order = orders.save(Order.from(command));

        events.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.getId(),
            clock.instant()
        ));
    }
}
~~~

The Inventory module registers a listener to reserve stock:

~~~java
@Component
class ReserveInventoryOnOrderPlaced {

    private final InventoryService inventory;

    ReserveInventoryOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserve(event.orderId(), event.eventId());
    }
}
~~~

Calling **publishEvent** does not mean the listener has finished at that moment. The publishing module only publishes the event within its transaction. The registry tracks the publication, while the listener processes after commit according to the annotation's configuration. Thus, the Order module does not need to call InventoryService directly and does not need to know how stock reservation is implemented.

An event is a contract between modules. When changing an event's structure, consider the listeners consuming that contract. Avoid putting JPA entities, repositories, or internal objects with persistence-dependent lifecycles into the payload. A small, immutable, and clearly versioned event is easier to store, replay, and keep compatible.

## 4. Triggering retry from incomplete publications

You can use **IncompleteEventPublications** to ask Spring Modulith to resubmit incomplete publications. The following example provides an operation to retry publications older than a certain duration:

~~~java
@Component
class EventPublicationRetry {

    private final IncompleteEventPublications publications;

    EventPublicationRetry(IncompleteEventPublications publications) {
        this.publications = publications;
    }

    public void retryStalePublications() {
        publications.resubmitIncompletePublicationsOlderThan(
            Duration.ofMinutes(5)
        );
    }
}
~~~

The application can invoke this operation from an operational task, a scheduled job, or a role-restricted administrative flow. The age threshold helps avoid resubmitting publications that were just created or that a listener might still be processing. If you only want to resubmit a specific group of events, the API also supports filtering publications:

~~~java
public void retryOrderPlacedPublications() {
    publications.resubmitIncompletePublications(
        publication -> publication.getEvent() instanceof OrderPlaced
    );
}
~~~

Filtering by event type is a simple example. In a real application, you should also consider the target listener, publication timestamp, workflow state, and failure cause if that information is managed at the application layer. Only trigger retries for publications eligible under the policy.

The Event Publication Registry tracks whether publications are completed or still incomplete. The application still needs to design an appropriate retry policy: wait intervals, maximum attempts, backoff, jitter, halting retries when a dependent service has a widespread outage, and how to route cases exceeding limits to manual handling. Do not run a resubmission job continuously without limits, because a permanently failing listener could be invoked repeatedly in bursts.

A basic policy can be categorized as follows:

| Error type | Handling approach |
|---|---|
| Timeout, connection loss, HTTP 503 | Retry with backoff and jitter |
| HTTP 429 or rate limited | Respect wait duration from service, then retry |
| Missing or malformed data | Stop automatic retry, route to data correction |
| Business rule violation | Record business outcome; consider compensation |
| Retry limit exceeded | Route to manual handling queue or compensation workflow |

Increasing backoff helps reduce load while a dependent service is recovering. Jitter spreads out retry timing across multiple events, avoiding all listeners calling the same service simultaneously. Retry counts and wait durations must align with criticality, business deadlines, and system load capacity.

## 5. Making listeners idempotent for safe retries

An important scenario is when a listener has successfully executed a side effect, but the process stops before the registry can mark the publication as completed. Upon recovery, the same event may be delivered again. Therefore, you cannot assume a listener will run strictly once.

Listeners must be idempotent: receiving the same event multiple times still brings the system to the same business state as processing it once. This can be achieved in the following ways:

1. Attach a unique eventId to the payload and use it as a deduplication key.
2. For internal data changes, record that the event was processed and update business data within the same transaction.
3. Place a unique constraint on eventId in an inbox table or processing tracking table.
4. For external APIs, pass eventId as an idempotency key if supported by the provider.
5. If an external service does not support idempotency keys, persist step-by-step state and reconcile results before resending.

For example, an inbox table can store processed eventIds:

~~~sql
CREATE TABLE processed_event (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

When receiving an event, the listener attempts to insert eventId into this table within the same transaction as the business update. If the key already exists, the listener knows the event was already processed and can exit safely. If the transaction fails, both the processing marker and the business changes roll back together. Exact conflict-handling syntax depends on the database management system.

For calls outside the database transaction, an idempotency key is especially critical. For instance, if a payment gateway receives a refund request but the connection drops before the application gets the response, retrying with a new request could issue two refunds. Using the same idempotency key for all attempts of the same business operation lets the provider recognize it as the same request.

Do not treat the Event Publication Registry as an exactly-once guarantee for all side effects. The registry helps persist state and recover publications; preventing duplicate side effects remains the responsibility of the listener and the downstream system being called.

## 6. Compensation when retry cannot continue

Retry and compensation solve two different problems:

- Retry attempts to perform the same step again when the cause of failure is likely transient.
- Compensation performs a new business action to bring the workflow to an acceptable state when the initial step cannot be completed.

For example: an order has been paid, but stock cannot be reserved after the allowed number of retries. The application can transition the order to a needs-attention state, request a refund, and publish an OrderCompensationRequested event. Issuing a refund is an independent business operation that may need its own retries and must also be idempotent.

A compensation workflow should have the following properties:

- Clear states, such as PENDING, IN_PROGRESS, COMPLETED, and FAILED.
- Its own identifier or idempotency key to prevent compensating twice.
- Recording of reason, timestamp, original event, and completed steps.
- A dedicated retry policy for the compensation action.
- A mechanism to escalate cases that cannot be resolved automatically to operators.

Do not delete incomplete publications just to clean up an error list without understanding the business state. Deleting records can cause the application to lose the ability to replay or reconcile. Only purge data according to a defined retention policy and after the business state has been resolved.

## 7. Observing and operating retries

A retry mechanism is only useful when the operations team knows how it is behaving. At a minimum, monitor:

- Number of incomplete publications, grouped by listener and event type.
- Age of the oldest incomplete publication.
- Retry count, retry success rate, and sustained failure rate.
- Listener processing duration and time from event publication to completion.
- Number of workflows awaiting compensation or manual intervention.

Structured logs should include eventId, orderId or aggregateId, listener name, event type, and error code. Do not log full sensitive payloads. When alerting, provide enough details to query the publication and identify the failing receiving module.

A retry administration screen or operation should allow operators to inspect the event, target listener, publication timestamp, status, and most recent error; selectively trigger targeted retries; and record who performed the action and the outcome. Permissions to retry or delete publications should be restricted, because these actions can re-trigger business side effects.

Also define a retention period for completed publications so registry data does not grow unbounded. Cleanup must keep enough history for investigation and reconciliation. Incomplete publications must be handled through a separate workflow rather than mechanically applying the same policy used for completed publications.

## 8. Testing retry flows

Test with a registry configuration and database close to the deployment environment. A mocked listener that simply throws an exception in a unit test can verify the error-handling branch, but cannot confirm whether publications are durably persisted and recovered after an application restart.

Integration scenarios should include:

1. **Publishing transaction rolls back:** the order is not committed and leaves no committed publication.
2. **Listener fails:** the order creation transaction still commits; the corresponding publication remains incomplete.
3. **Retry succeeds:** after the root cause is removed, resubmit the publication and verify the listener completes.
4. **Application restart:** incomplete publications remain in durable storage and can be resubmitted.
5. **Duplicate event delivery:** sending the same eventId multiple times applies the business side effect only once.
6. **Retries exceed limit:** the workflow transitions to pending or compensation state according to policy.
7. **Compensation fails:** failure of the compensating step is tracked and recovered independently.

When testing retries, assert all three outcomes: business state, publication state, and the actual number of times the side effect occurred. Do not only assert that the listener method was called.

## 9. Adoption workflow

When implementing event retries for a business flow, you can follow this sequence:

1. Identify which events and listeners require resilience; keep event payloads immutable with a stable eventId.
2. Ensure the publication registry uses durable storage and participates in the proper transaction.
3. Use an appropriate listener, typically **@ApplicationModuleListener** for post-commit, asynchronous, separate-transaction processing.
4. Make listeners idempotent before enabling automatic retries.
5. Define retryable error types, backoff, jitter, attempt limits, and processing timeouts.
6. Build compensation branches for cases where the business flow cannot proceed.
7. Add logs, metrics, alerts, and role-restricted operational controls.
8. Test rollback, listener failure, retry, restart, duplicate delivery, and compensation.

Event retry in Spring Modulith combines publication tracking with application-defined recovery policies. When the registry is durably stored, listeners are idempotent, and compensation workflows are clearly managed, modules can communicate through application events while keeping failures that occur after a business transaction commits under control.
