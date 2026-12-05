# Record Lifecycle

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate via business events, reducing direct coupling and protecting module boundaries. Publishers emit events; listeners react to events, typically after the business transaction has committed. The **Event Publication Registry** adds tracking for delivering each event to each transactional listener so the application knows which listeners finished processing and which still require recovery.

Understanding a publication record's lifecycle accurately is the foundation for configuring retries, testing, and observing reliable event delivery. Distinguish the business event from the publication record: the event describes what happened in the business domain, whereas the publication record describes delivering that event to one specific listener.

## 1. Event, Listener, and Publication Record

For example, when an order is confirmed, the Order module publishes the business event **OrderConfirmed**. The Inventory module can listen to reserve stock; the Notification module can listen to send a notification. The publisher simply emits the event without directly calling services in the receiving modules.

If there are two matching transactional listeners, the registry tracks two separate deliveries. One listener may complete while the other fails. Thus, one event can correspond to multiple publication records, and each record's status is managed independently.

| Concept | Meaning |
| --- | --- |
| Application event | Business event published by a publisher, such as **OrderConfirmed**. |
| Listener | Component receiving and handling the event, such as Inventory's listener. |
| Publication record | Record tracking the delivery of one event to one identified listener. |
| Incomplete publication | Record not yet marked completed; may need retry or investigation. |
| Completed publication | Record marked completed after the listener succeeded. |

The registry focuses on transactional event listeners tracked by Spring Modulith, such as listeners using **@TransactionalEventListener** or **@ApplicationModuleListener**. A method using only a plain **@EventListener** does not automatically carry the same publication-tracking semantics. When recoverability is needed, choose the right listener type from the start.

A publication record typically carries enough information to identify the event, target listener, publication timestamp, and completion timestamp. Exact storage details depend on the implementation and Spring Modulith version; do not infer table structures or column names from API-level concepts.

## 2. Steps in the Lifecycle

### Step 1: Publisher Publishes the Event

The publisher typically emits the event inside the transaction updating business state. For instance, when confirming an order, the Order module updates the order and then publishes **OrderConfirmed**. Publishing the event does not mean listeners have finished running.

### Step 2: Registry Records Each Target Recipient

When an event matches multiple transactional listeners, the registry creates one publication per listener. Separating by listener helps the system identify exactly which target succeeded and which remains unfinished.

In a transactional flow, publications must be durably persisted alongside the proper transaction boundary. If the business transaction rolls back, the application must not leave behind a committed publication causing a listener to process a business change that never committed. Use a persistent store integrated with the application's transaction manager and test rollback behavior on your real setup.

### Step 3: Listener Invoked After Commit

With listeners in the **AFTER_COMMIT** phase, Spring only invokes the handler after the event-emitting transaction commits. This avoids receiving modules processing an event for a business change that subsequently rolled back.

**@ApplicationModuleListener** is Spring Modulith's convenient choice for inter-module communication: this annotation combines a transactional listener with asynchronous processing and a separate transaction for listener execution. If using **@TransactionalEventListener** directly, declare the appropriate phase, such as **TransactionPhase.AFTER_COMMIT**, and configure a transaction for processing if business logic requires one.

### Step 4: Listener Completes and Publication Is Marked

When the handler succeeds, the registry marks the corresponding publication completed. From that point on, the record no longer belongs to the set of publications awaiting recovery. If an event has multiple listeners, listener A completing does not automatically complete listener B's publication.

For listeners with their own transaction, an execution counts as successful once the listener's business work commits cleanly. If the handler throws an exception or the handler's transaction rolls back, the publication must remain incomplete so it can be reprocessed.

### Step 5: Errors or Process Stops Leave Incomplete Publications

If a listener throws an exception, the server stops, or the process terminates before the registry persists completion, the publication can remain in incomplete state. That signals the recovery mechanism that this delivery has not yet been confirmed complete.

An incomplete publication does not by itself prove the handler never produced any effect. For instance, the handler might successfully call a payment service and then stop before recording completion. When the event is redelivered, the external effect could run a second time. Therefore, retries must pair with idempotent design.

## 3. Illustrating the Publish and Processing Flow

The example below shows a publisher emitting an event in a transaction and another module's listener handling it after commit. Imports and repository access are omitted to focus on the event lifecycle.

~~~java
public record OrderConfirmed(UUID orderId, Instant occurredAt) {}
~~~

~~~java
@Service
@RequiredArgsConstructor
class OrderService {

    private final ApplicationEventPublisher events;

    @Transactional
    public void confirm(UUID orderId) {
        // Load order and update status inside current transaction.
        // orderRepository.markConfirmed(orderId);

        events.publishEvent(new OrderConfirmed(orderId, Instant.now()));
    }
}
~~~

~~~java
@Component
@RequiredArgsConstructor
class ReserveInventoryOnOrderConfirmed {

    private final InventoryService inventory;

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserveFor(event.orderId());
    }
}
~~~

In the example, Order does not need to know how Inventory implements stock reservation. Only once the order-confirmation transaction commits does the listener run under **@ApplicationModuleListener** mechanics. The registry tracks the publication to that listener and marks completion when processing succeeds.

High-level flow:

~~~mermaid
sequenceDiagram
    participant O as OrderService
    participant E as Spring event dispatch
    participant R as Event Publication Registry
    participant DB as Persistent store
    participant I as Inventory listener

    O->>E: publish OrderConfirmed
    E->>R: Record publication for listener
    R->>DB: Persist incomplete publication
    O->>DB: Commit business transaction
    E-->>I: Invoke listener after commit
    I->>I: Execute Inventory business logic
    alt Processing succeeds
        I->>R: Confirm publication completed
        R->>DB: Persist completion
    else Exception or process stops
        Note over R,DB: Publication remains incomplete
    end
~~~

The diagram illustrates the lifecycle semantics; internal call ordering details and transaction coordination depend on the storage adapter and application configuration.

## 4. Reading Publication Status

From an operational perspective, records can be classified into the following states. **Processing** in the table is an observational state of the handler, not necessarily a status value persisted in its own column across every implementation.

| Observed Status | Indicator | Appropriate Action |
| --- | --- | --- |
| Incomplete / pending | No completion info present. | Track record age, identify listener and why it hasn't processed. |
| Processing | Listener is currently executing; record may still appear incomplete until done. | Monitor processing duration and listener errors. |
| Completed | Registry recorded successful processing. | Move record into configured retention or cleanup policy. |
| Prolonged incomplete | Record remains unfinished past operational threshold. | Investigate, fix cause, then retry under control. |

Do not count only total records. A small number of very old incomplete records can deserve more attention than many fresh records created in the last few seconds. Inspect count, oldest record age, target listener, and publication time together.

## 5. Recovery and Retries

The Event Publication Registry lets the application locate incomplete publications and resend them per recovery policy. Depending on version and configuration, the app can automatically resend outstanding publications on startup or actively drive resubmission through the registry. Check the APIs and properties of your running Spring Modulith version before putting that choice into deployment config.

A safe recovery procedure typically includes:

1. Query incomplete publications and identify target listener, event, and publication time.
2. Distinguish transient errors from data errors or unrecoverable business failures.
3. Restore the failing dependency, then resubmit publications within the selected scope.
4. Confirm records transition to completed and verify business effects occurred only once.
5. Alert or escalate to manual handling if a publication keeps failing past the retry threshold.

Do not retry continuously at high rates while a dependency is down. The application should enforce retry limits, increasing wait intervals, or suitable backoff, while ensuring one failing listener does not obscure the health of other listeners. Policies such as backoff, attempt caps, and handling permanently failed events must be designed per business needs; never assume the registry provides all of those policies automatically.

Delete or purge completed publications only under a defined retention policy. Never delete incomplete records just to tidy a table: that erases the trail of an unconfirmed delivery and can strip the application of recovery capability.

## 6. Why Listeners Must Be Idempotent

The registry helps detect and recover incomplete publications, yet creates no exactly-once guarantee for every listener effect. There is a critical time window between when the handler produces an effect and when completion is persisted. If the process stops in that window, the system can redeliver the same event.

Design idempotent listeners so repeated processing never corrupts business state:

- Attach a stable identifier to events and use it as a deduplication key.
- For database changes, use a unique constraint or an inbox/deduplication table updated inside the same transaction as the business change.
- For external APIs, pass an idempotency key if supported by the provider.
- Before applying an effect, inspect current business state to check whether the operation was already applied.
- Never use event receipt timestamp as a unique key since retries of the same event have different processing timestamps.

For example, if a listener reserves stock by creating a reservation, tie the operation to **orderId** or event ID. When the event is redelivered, the listener sees the reservation already exists and finishes cleanly without creating a second reservation.

Idempotency does not replace transaction handling. Database changes belonging to one business action should commit atomically in the listener's transaction. For effects outside the database, you need an idempotency key or a separate reconciliation process.

## 7. Durable Storage and Data Compatibility

Recoverability after restart depends on where publications live. An in-memory-only registry cannot retain incomplete state across process loss. In environments requiring reliable event delivery, use a persistent store suited to your app's data platform, such as JDBC, JPA, or MongoDB adapters supported by the Spring Modulith ecosystem.

The store must be configured alongside the transaction manager and tested under commit, rollback, listener failure, and restart conditions. Also define retention for completed records to balance investigability and storage growth. Incomplete records must be kept until an explicit recovery or manual resolution decision is made.

Publications can contain serialized event data. Thus changing event classes, packages, type names, or payload structures can affect leftover old records. When deploying a new version, account for publications created by the previous version: preserve old payload readability during the transition window, drain backlogs before removing old types, or provide a compatible conversion strategy. Never assume all old publications vanish simply because the app was newly deployed.

## 8. Testing the Publication Lifecycle

Unit tests for handlers are helpful for testing business logic, yet insufficient to prove the registry and transactions coordinate properly. Write integration tests using persistence configuration similar to production.

Cases to verify:

| Case | What to Verify |
| --- | --- |
| Transaction commit | Post-commit listener runs and corresponding publication is marked completed. |
| Transaction rollback | **AFTER_COMMIT** listener does not process a rolled-back change; publication state is not left inconsistent. |
| Multiple listeners | Each listener has independent publication state; one succeeding listener does not mask another's failure. |
| Listener throws exception | Publication is not confirmed completed and can be found in the incomplete set. |
| Resubmit | After fixing the issue and resending, listener finishes; business effect is not duplicated. |
| Restart | Incomplete publications persist across application restart with a persistent store. |

In retry tests, intentionally simulate a case where the handler produces a partial effect and then fails. This uncovers non-idempotent listeners, which are easily missed if tests only throw an exception on the first line.

## 9. Production Observability

The registry supplies data to build per-listener and per-event observability. Useful metrics include incomplete publication count, oldest publication age, publication-to-completion duration, retry count, listener failure rate, and resubmitted publication count. Set alerts when backlogs grow continuously or when a publication exceeds business age thresholds.

Publisher and listener logs should carry event ID, listener ID, correlation ID, and appropriate business keys. That lets operators trace an event from its originating transaction to every target recipient. Avoid logging full payloads or sensitive data; log only the identifiers needed for lookup.

When investigating an incomplete publication, check in order: which event and listener are involved; when the record was created; whether the originating transaction committed; whether the listener was invoked; which step failed; whether business effects may have partially executed; and whether the next retry is safe. This structured investigation avoids blindly resubmitting listeners with external side effects.

## 10. Design Checklist

- Publisher emits events after establishing which business changes belong to the transaction.
- Tracked listeners use appropriate transactional listeners, typically **@ApplicationModuleListener** or **@TransactionalEventListener**.
- Publication registry uses a persistent store and transaction manager compatible with durability requirements.
- Success is confirmed only after listener processing finishes within its transaction.
- Listeners are idempotent to tolerate redelivery after errors or crashes.
- Recovery is bounded, with backlog observability and handling for unrecoverable errors.
- Completed records have a retention policy; incomplete records are never deleted arbitrarily.
- Integration tests cover commit, rollback, multiple listeners, failures, retries, and restarts.
- Event payloads have a compatibility strategy when upgrading the application while publications remain pending.

The publication record lifecycle creates an explicit trail for delivering application events between modules: records are created per listener, confirmed on successful processing, and retained when recovery is needed. Combining a durable registry, idempotent listeners, controlled retries, transaction testing, and backlog observability makes application-event communication more reliable while keeping modules loosely coupled.
