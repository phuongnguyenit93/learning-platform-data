# Asynchronous Projections

## What is an asynchronous projection?

A projection is the process of transforming business data or events into a structure optimized for querying. A read model is the data model that the read side uses to answer a specific kind of question. A projection can produce a read model for an order list screen, a revenue summary table, or a delivery status tracking page.

In an architecture using application events, the module writing data emits an event after the business logic commits. A listener receives the event and updates the read model. When the listener runs asynchronously, the write command's transaction does not have to wait for the projection to finish.

For example, Orders confirms an order and emits OrderConfirmed. A listener updates a table dedicated to an admin screen. The order confirmation API can return its result as soon as the business transaction commits, while the read model is updated shortly afterward.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as Orders module
    participant DB as Write database
    participant Registry as Publication Registry
    participant Worker as Async projection listener
    participant ReadDB as Read model database

    Client->>Orders: confirmOrder()
    Orders->>DB: Update order
    Orders->>Registry: Publish OrderConfirmed
    Orders->>DB: Commit
    Orders-->>Client: Confirmation result
    Registry-->>Worker: Dispatch after commit
    Worker->>ReadDB: Update projection
    ReadDB-->>Worker: Commit projection
    Worker-->>Registry: Mark publication complete
~~~

Asynchronous projections introduce **eventual consistency**: after write data commits, the read model may take some additional time before reflecting the change. This is a property that must be designed for and communicated clearly to consumers.

## Why update projections asynchronously?

Decoupling read model updates from write transactions reduces command response times and prevents aggregation queries from slowing down core business operations.

Common benefits:

- **Reduced coupling between write model and read model:** the write module only emits business events; listeners handle how data is represented for querying.
- **Reduced command processing time:** commands do not need to wait for every projection to complete if business logic does not require reading it back immediately.
- **Query optimization:** a read model can combine data from multiple events or multiple modules into a structure suited to a screen.
- **Independent scaling:** projections can be processed by workers or executors with their own resource limits.
- **Resilience:** with transactional listeners and a durably configured publication registry, incomplete publications can be recovered via Spring Modulith's mechanism.

Asynchrony does not automatically make a system faster in every situation. It shifts part of the work to after commit and introduces requirements around lag monitoring, retries, idempotency, and backlog handling.

## Distinguishing command, event, projection, and read model

| Component | Role | Example |
|---|---|---|
| Command | Request to change business state | ConfirmOrder |
| Domain/application event | Records something that happened | OrderConfirmed |
| Projection handler | Transforms events into query data | OrderSummaryProjection |
| Read model | Data optimized for querying | order_summary table |

Commands typically have a synchronous outcome: succeeded, rejected, or failed. Events describe facts recorded after business logic succeeded. Projection handlers consume events and update read structures.

Avoid publishing an event named OrderConfirmationRequested and treating it as proof that an order was confirmed. Events used to update projections must reflect committed state, such as OrderConfirmed.

The read model can reside in the same database as the write model or in a separate database. Separating databases helps optimize read load and access control, but increases synchronization, operational, and error-handling requirements.

## Using asynchronous listeners in Spring Modulith

Spring Modulith provides the @ApplicationModuleListener annotation to declare listeners that process application events after the publishing transaction commits. This annotation combines asynchronous execution, after-commit semantics, and a dedicated transaction for the listener according to framework semantics.

Example event:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    long orderVersion,
    String orderNumber,
    String customerName,
    BigDecimal total,
    Instant occurredAt
) {}
~~~

The publisher emits the event inside the business transaction:

~~~java
@Service
@RequiredArgsConstructor
public class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            order.getId(),
            order.getVersion(),
            order.getNumber(),
            order.getCustomerName(),
            order.getTotal(),
            Instant.now()
        ));
    }
}
~~~

The listener updates the read model:

~~~java
@Component
@RequiredArgsConstructor
public class OrderSummaryProjection {

    private final OrderSummaryRepository summaries;

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        summaries.applyIfNewer(
            event.orderId(),
            event.orderVersion(),
            event.orderNumber(),
            event.customerName(),
            event.total(),
            event.occurredAt()
        );
    }
}
~~~

The code demonstrates responsibility boundaries:

- The publisher updates the write model and emits the event within the same transaction.
- The listener is invoked after the publishing transaction commits.
- The listener executes in its own transaction, so projection errors cannot roll back an already committed order.
- The listener completes successfully only when the read model update finishes within its transaction.

With a plain @TransactionalEventListener(phase = AFTER_COMMIT), the listener is called after commit but does not by default run on an asynchronous executor. It can be paired with an appropriate async mechanism. @ApplicationModuleListener is a convenient choice when you want Spring Modulith's asynchronous and transactional listener semantics.

Configure a bounded executor suited to the load. Never spawn a new thread per event or use an unbounded executor that turns a backlog into resource exhaustion.

## Publisher and listener transactions

The two transactions have different goals:

1. The publisher transaction writes business changes and publishes the event.
2. The Event Publication Registry records the publication for the transactional listener per the framework's mechanism.
3. Only when the publisher commits does the listener become eligible to run.
4. The listener runs in a separate transaction to update the read model.
5. When the listener completes successfully, the registry is notified that the publication is complete.

If the publisher transaction rolls back, the after-commit listener does not process the event as a committed change. If the listener fails, the projection transaction rolls back; the earlier business transaction remains committed.

This is why command failures must be distinguished from projection failures. A user may receive a successful command confirmation while a dashboard updates slowly because a listener is retrying.

The Event Publication Registry tracks the lifecycle of publications for managed listeners. To recover after a process stops, choose an appropriate persistence implementation and transaction configuration. If only in-memory state is used, you cannot rely on the registry to guarantee publications survive a restart.

## Designing a read model for a specific query

Read models should be designed around the questions the application needs to answer. For example, an admin screen needs a list of orders with status, customer name, total amount, and confirmation timestamp. This query may not need to load the full aggregate and complex associations.

An illustrative projection table:

~~~sql
CREATE TABLE order_summary (
    order_id UUID PRIMARY KEY,
    order_number VARCHAR(50) NOT NULL,
    customer_name VARCHAR(200) NOT NULL,
    total_amount DECIMAL(19, 2) NOT NULL,
    status VARCHAR(30) NOT NULL,
    order_version BIGINT NOT NULL,
    confirmed_at TIMESTAMP NULL
);
~~~

The table can add indexes for actual queries, such as status and confirmed_at. Do not add indexes arbitrarily without measuring query plans and write load.

Read models can be updated in two common ways:

- **Snapshot projection:** the event carries enough data to update a read model row.
- **Incremental projection:** the handler applies a small change, such as incrementing total revenue or changing status.

Snapshots are easy to apply when events contain sufficient data and a version. Incremental projections save payload size but are sensitive to duplicates, lost events, or out-of-order delivery; they require gap detection and a data rebuild mechanism.

## What data should an event carry?

An event should contain enough information for the projection to update without calling back into the publishing module on every handling attempt.

An event for an order screen might carry:

- Stable event ID to identify the emission.
- Aggregate ID to locate the read model row.
- Aggregate version or sequence to control ordering.
- Fields needed for the projection.
- Timestamp when the business event occurred.
- Correlation ID or causation ID if tracing is needed.

Do not put full ORM entities or object graphs into events. Payloads should be deliberate, stable data contracts free of unnecessary confidential information.

If an event carries only orderId and the listener queries the write model for current state, consider one issue: an older event might be processed after a newer event. When the listener reads the latest state, the projection may skip intermediate states. That works for projections needing only current state, but not for reports that must record every state transition or compute per event.

If a projection needs history or per-change calculations, the event should include the necessary delta data and version for ordered processing.

## Idempotency: safely handling duplicate events

Asynchronous listeners can receive the same event again during retries or recovery. Projections must be designed to handle repeated deliveries without corrupting data.

For snapshot projections, store the latest applied version and update only when the event version is greater than the current version.

Illustrative SQL example:

~~~sql
INSERT INTO order_summary (
    order_id,
    order_number,
    customer_name,
    total_amount,
    status,
    order_version,
    confirmed_at
)
VALUES (
    :orderId,
    :orderNumber,
    :customerName,
    :total,
    'CONFIRMED',
    :version,
    :occurredAt
)
ON CONFLICT (order_id) DO UPDATE
SET
    order_number = EXCLUDED.order_number,
    customer_name = EXCLUDED.customer_name,
    total_amount = EXCLUDED.total_amount,
    status = EXCLUDED.status,
    order_version = EXCLUDED.order_version,
    confirmed_at = EXCLUDED.confirmed_at
WHERE order_summary.order_version < EXCLUDED.order_version;
~~~

This is illustrative PostgreSQL syntax. For other databases, use an equivalent upsert or optimistic update mechanism. The version condition prevents an older event from overwriting a newer snapshot.

If deduplication by event ID is required, add a processed_event table with a unique key. Checking and recording the processed event must occur in the same transaction as the read model update. If recorded before the projection commits, an error can cause the event to be skipped even though the data was never updated.

For incremental projections, storing processed event IDs or sequences is critical. Applying a revenue-incrementing event twice will corrupt the result.

## Ordering and handling out-of-order events

An asynchronous executor can process multiple events concurrently. Even when the publisher emits events in order, listeners can finish in a different order due to processing duration, retries, or system load.

Example:

1. OrderPlaced has version 1.
2. OrderConfirmed has version 2.
3. Both listeners execute in parallel.
4. The version 2 listener finishes first.
5. The version 1 listener finishes later and risks overwriting newer state without version checks.

Ways to handle this:

- Use the aggregate version to reject stale updates.
- Use optimistic locking or conditional update statements.
- Serialize processing per aggregate if business rules require it.
- Use an aggregate-based partition key when externalizing to Kafka.
- For incremental projections, detect missing sequences and place events in a waiting state.

Sharing a Kafka key can keep an aggregate's events on the same partition, but only within the broker stream and per the partitioner. It does not automatically serialize async listeners running inside a Spring Modulith application. If a projection processes internal events using an executor, concurrency control is still needed at the listener or storage layer.

## Eventual consistency and user experience

When a command returns success, the read model may not be updated yet. Queries immediately afterward may return stale state for a brief period.

The application must decide how to handle this based on UX requirements:

- Return command status along with the resource ID so the client knows the business action is confirmed.
- Display a "updating" state for screens backed by projections.
- Allow clients to poll with backoff or receive notifications when the read model has updated.
- If a command needs an immediate read result, return data from the write model or the command response rather than depending on an asynchronous projection.
- Set an SLA for projection lag and alert when thresholds are exceeded.

Avoid using fixed sleeps in APIs to wait for projections. That increases latency without guaranteeing the read model is ready. If a use case genuinely requires consistent read-after-write, design an explicit synchronization mechanism for that use case.

## Projections aggregating from multiple modules

A read model can combine data from multiple sources. For instance, a fulfillment screen needs order status from Orders, payment status from Payments, and shipment details from Shipping.

You can use multiple event handlers updating parts of the same read model, or let each bounded context maintain its own projection and have an API aggregate the data. The choice depends on data ownership and required consistency levels.

When aggregating across multiple modules:

- Do not directly access internal repositories of other modules.
- Communicate via published event contracts.
- Define which module owns each field.
- Design the projection to tolerate events arriving out of sync in time.
- Use versions or clearly defined timestamps; avoid assuming clocks across systems are perfectly synchronized.
- Define how to handle cases where one source temporarily stops emitting events or lags.

A composite read model can temporarily hold data from different points in time. UIs and APIs must understand that composite state can be eventually consistent per source.

## Rebuilding projections

Read models can usually be rebuilt from reliable data sources, but this capability must be designed from the start.

Rebuild sources can include:

- An event log or topic with sufficiently long retention.
- Snapshots of write-model data.
- Exports or archived event stores.
- A dedicated backfill process from the source system.

Not every Event Publication Registry is a complete event store for replaying entire history. The registry tracks listener publication status; once publications complete, records may be purged according to retention policies. Therefore, do not rely on the registry as an infinite history source for rebuilds.

A safe rebuild process typically:

1. Creates a new projection table or namespace.
2. Re-reads source data or event history from a defined checkpoint.
3. Applies events in the appropriate order and version sequence.
4. Monitors counts, errors, and backfill lag.
5. Reconciles results against the data source.
6. Switches queries to the new projection once verified.
7. Retains rollback capability during the transition window if needed.

If the projection is updated concurrently during a rebuild, define a checkpoint and a strategy for newly arriving events to avoid gaps or double application. You can use controlled dual-writes to the new projection or start the rebuild from a snapshot with an offset/checkpoint.

## Retries and projection error handling

Projection errors typically include:

| Error type | Example | Handling approach |
|---|---|---|
| Transient error | Read model database connection lost | Retry with backoff |
| Data error | Event missing required field | Record error and investigate contract |
| Ordering error | Missing or late version | Wait for missing event or backfill |
| Programming error | Wrong mapping or violated invariant | Fix handler, controlled replay |
| Resource error | Executor or connection pool overloaded | Limit concurrency and drain backlog |

With @ApplicationModuleListener, an exception inside the listener transaction fails that transaction and leaves the publication uncompleted. Retry or resubmission behavior depends on Event Publication Registry configuration, event resubmission settings, and the Spring Modulith version. Establish and test the actual recovery policy; do not assume every error retries continuously or has broker-like default backoff.

Never ignore projection errors by catching exceptions, logging them, and returning normally. If the handler fails to update the read model, the publication may be marked complete and the system loses track of pending work. If an error is deemed unrecoverable, explicitly route it to an error-handling flow or quarantine mechanism.

## Testing asynchronous projections

Testing must cover data, transactions, duplicates, ordering, and lag:

| Case | What to confirm |
|---|---|
| Publisher commits | Projection listener is invoked after commit |
| Publisher rolls back | No projection is created for uncommitted changes |
| Listener succeeds | Read model reflects the event |
| Listener fails | Projection transaction rolls back and publication remains recoverable as configured |
| Duplicate event | Read model does not have the effect applied twice |
| Out-of-order event | Version guard prevents stale snapshots from overwriting |
| Missing event | System detects the gap or has a backfill workflow |
| Overloaded executor | Backlog and lag are observed |
| Rebuild | New projection reconciles accurately with the source |

For asynchronous listeners, tests must not assume the projection is updated immediately when the command returns. Use Awaitility or a bounded wait mechanism for the data condition to reach the expected state. Avoid fixed Thread.sleep.

Verify test transaction behavior. A test wrapped in an uncommitted transaction can prevent after-commit listeners from triggering. Commit the transaction in the test or use an appropriate test setup matching production semantics.

## Observing projection lag and health

Asynchronous projections need dedicated metrics. Useful indicators:

- Number of pending or incomplete publications.
- Age of the oldest publication.
- Time from when an event occurred until the read model is updated.
- Count of listener errors and resubmissions.
- Executor backlog and queue wait time.
- Rate of events deduplicated or skipped due to stale versions.
- Count of events with missing sequences or waiting on gaps.
- Rebuild/backfill duration and error rate.

Use event ID, aggregate ID, and correlation ID in logs or traces to investigate individual flows. Avoid using high-cardinality IDs as metric labels.

When a projection slows down, check in order whether the publisher is committing and recording publications, whether the executor has a backlog, whether listeners are failing, whether the read model database is slow, and whether any event is retrying repeatedly. A "command succeeded" metric alone is not enough to assess projection health.

## Asynchronous projection design workflow

When adding a new read model, determine:

1. Which query needs optimization and who owns the read model?
2. Which event accurately reflects the committed business change?
3. Does the event carry sufficient data, event ID, and aggregate version for safe updates?
4. Should the listener run with @ApplicationModuleListener or another async mechanism?
5. Does the Publication Registry have appropriate persistence and recovery policies?
6. Is the projection idempotent and protected against out-of-order events?
7. How will users experience eventual consistency?
8. Are there a data source and checkpoints for rebuilding the projection?
9. How are projection lag, backlog, retries, and errors observed?

Asynchronous projections let the write model focus on business logic while the read model focuses on queries. When events are emitted after commit, listeners run in separate transactions, and projections enforce idempotency and version guards, the system can tolerate controlled lag while keeping read data consistent with designed rules.

## References

- Spring Modulith Reference — Working with Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Spring Framework Reference — Transaction-bound Events: https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html
- Spring Data JPA Reference — Locking: https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html
