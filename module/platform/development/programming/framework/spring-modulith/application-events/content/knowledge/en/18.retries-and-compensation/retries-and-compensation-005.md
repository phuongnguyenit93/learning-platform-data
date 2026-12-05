# Dead-letter event

In a modular architecture, application events allow a module to publish business events without knowing which modules will handle them. This organization reduces direct coupling and keeps business boundaries clear. Still, after an event is published, a listener can fail due to an external service outage, invalid data, a programming bug, or a business condition that no longer holds.

If the system merely logs and ignores the error, it can lose part of the work that needs to finish. If it retries infinitely, a failing event can consume resources and continuously raise errors. **Dead-letter event** handling is the practice of moving a publication that has exhausted automatic retries into an audited quarantine area, so a human or a controlled workflow can decide what to do next.

In Spring Modulith, distinguish two parts: the Event Publication Registry tracks delivery of an application event to each listener; the dead-letter policy is designed additionally by the application to quarantine, inspect, replay, or compensate unprocessable publications. The registry provides a durable foundation for tracking and retrying, but does not automatically turn every error into a dead-letter queue with complete business policies.

## 1. Distinguishing event, publication, and dead letter

An application event represents an occurrence that has already happened in the business domain. For example, the Order module emits an OrderPaid event after payment confirmation. The Inventory module may receive the event to prepare shipment; the Accounting module may receive the same event to record revenue.

When an event has multiple listeners, the system must track delivery to each listener separately. Hence, one event can produce multiple publications. One listener finishing does not mean all other listeners have finished as well.

| Concept | Meaning | Example |
|---|---|---|
| Application event | Business event emitted by a module | OrderPaid |
| Event publication | One delivery of an event to a specific listener | OrderPaid sent to ShippingListener |
| Incomplete publication | Publication not yet confirmed as completed | ShippingListener fails calling shipping service |
| Retry | Re-executing a publication that still has a chance to succeed | Retrying after the shipping service recovers |
| Dead letter | Record quarantining a publication that exhausted attempts or hit an unrecoverable error | ShippingListener's OrderPaid moved to quarantine |
| Compensation | Business action to address consequences of a completed step | Refunding when the order can no longer be processed |

A dead letter is tied to a **specific publication and listener**, not necessarily to the entire event. If the Inventory module succeeded while the Accounting module failed, do not replay work for the Inventory module just because Accounting's publication is still failing.

A dead-letter record must hold enough information to identify the failed work, diagnose the cause, and decide on recovery. The record typically includes event ID, event type, target listener, payload or payload reference, attempt count, first and most recent failure timestamps, error type, error message, processing status, and correlation ID.

## 2. Processing flow from publication to dead letter

For listeners tracked by Spring Modulith, the Event Publication Registry records the publication and tracks completion state. When the listener completes successfully, the publication is marked completed. When the listener throws an exception, the publication remains incomplete and can be considered for retry.

Overview flow:

~~~mermaid
flowchart TD
    A["Module publishes event in transaction"] --> B["Registry records publication"]
    B --> C["Transaction commits"]
    C --> D["Listener processes event"]
    D -->|Success| E["Publication completes"]
    D -->|Failure| F["Publication remains incomplete"]
    F --> G{"Transient error and attempts remaining?"}
    G -->|Yes| H["Wait until retry time"]
    H --> D
    G -->|No| I["Save dead-letter record"]
    I --> J["Investigate and fix root cause"]
    J --> K{"Resolution"}
    K -->|Controlled replay| D
    K -->|Business compensation| L["Execute compensation"]
    K -->|Controlled closure| M["Record decision and audit"]
~~~

A key point is that the publishing transaction and the handling transaction typically have different lifecycles. With post-commit listeners, the initial business transaction has already committed before the listener runs. Thus, a listener failure does not automatically undo the transaction that created the event. The system needs a registry and recovery policy to track the remaining work.

## 3. Using Application Module Listener and Event Publication Registry

Spring Modulith provides the **@ApplicationModuleListener** annotation to declare listeners at module boundaries. This annotation is designed for asynchronous processing in a separate transaction after the event-publishing transaction commits. Listeners can focus on the receiving module's behavior without forcing the publishing module to call the receiving module directly.

For example, the Order module publishes an event:

~~~java
public record OrderPaid(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

The Shipping module receives the event:

~~~java
@Component
class ShippingEventListener {

    private final ShippingService shippingService;

    ShippingEventListener(ShippingService shippingService) {
        this.shippingService = shippingService;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        shippingService.prepareShipment(
            event.orderId(),
            event.eventId()
        );
    }
}
~~~

The event ID should remain stable throughout the replay lifecycle. The listener can use this ID as an idempotency key to detect an event that was already processed earlier. This is necessary because retries can deliver the same event again after the listener has already executed part of its side effects.

The Event Publication Registry stores publication state for managed listeners. In environments requiring recovery after an unexpected process stop, use an implementation with durable storage matching the application's infrastructure, such as JDBC, JPA, or MongoDB. An in-memory-only registry is insufficient to ensure publication state survives a process stop.

Spring Modulith provides the **IncompleteEventPublications** API to find and resubmit incomplete publications. This API can be used in an administrative action or a scheduled recovery process. The following example illustrates selecting a specific event's publication for replay; extracting the event ID and filtering listeners must match the application's event types and Spring Modulith version.

~~~java
@Component
class PublicationRecovery {

    private final IncompleteEventPublications publications;

    PublicationRecovery(IncompleteEventPublications publications) {
        this.publications = publications;
    }

    void retryOrderPaid(UUID eventId) {
        publications.resubmitIncompletePublications(publication ->
            publication.getEvent() instanceof OrderPaid event
                && event.eventId().equals(eventId)
        );
    }
}
~~~

Calling resubmit only asks Spring Modulith to redeliver matching publications. It does not by itself define maximum attempts, wait durations, error classification, or dead-letter approval workflows. Those policies must be managed separately by the application. Check the API for your exact Spring Modulith version when integrating, as method details may vary between versions.

## 4. Designing a retry policy

Not every exception should be handled the same way. Before retrying, classify errors by their ability to self-recover.

| Error group | Examples | Handling approach |
|---|---|---|
| Transient | Timeout, HTTP 503, intermittent database connection | Retry after a wait interval |
| Fixable via config or operations | Expired credentials, misconfigured target service | Pause, alert, retry after fixing configuration |
| Invalid data | Missing required field, malformed payload | Quarantine for inspection or data correction |
| Business rule violation | Order already canceled, state disallows shipment | Verify rules; may need compensation or controlled closure |
| Programming bug | Unexpected null, data conversion error | Quarantine after appropriate threshold and fix software |

For transient errors, use progressive backoff. For instance, attempts may be spaced at 10 seconds, 30 seconds, 2 minutes, 10 minutes, and then 30 minutes. Actual timings should reflect target service characteristics and business urgency. Add jitter so multiple publications do not retry at the exact same instant.

A retry policy must clearly define:

- Maximum attempts per error type or listener group.
- Wait intervals between attempts and earliest allowed next attempt time.
- Conditions for pausing when a target service is experiencing a widespread outage.
- How to record attempt counts and the cause of each failure.
- When to move a publication into quarantine.
- Who or which process is authorized to request a replay.

Do not increase attempt counts infinitely. A malformed payload will keep failing even if resent thousands of times. Infinite retries can also put heavy load on the target service and slow down publications that could succeed.

If attempt limits are needed, persist retry state durably keyed by event ID and listener ID. Do not infer attempt counts solely from log counts or process restarts. Each attempt should have a traceable record with start time, outcome, and corresponding error.

## 5. Building the dead-letter quarantine

The dead-letter area stores publications that are no longer automatically retried. It can be implemented as a table in the application's database or a dedicated store. The design should support querying by event ID, listener, status, and failure timestamp.

Conceptual data structure example:

~~~text
DeadLetterRecord
- id: UUID
- eventId: UUID
- eventType: String
- listenerId: String
- payload: JSON or payloadReference
- attempts: Integer
- firstFailedAt: Instant
- lastFailedAt: Instant
- nextActionAt: Instant or null
- exceptionType: String
- errorMessage: String
- correlationId: String
- status: NEW | INVESTIGATING | REPLAY_REQUESTED | RESOLVED | COMPENSATED
- createdAt: Instant
- updatedAt: Instant
~~~

Include a unique constraint on the event ID and listener ID pair if each publication has only one active dead-letter record. If you need history across multiple quarantine transitions, separate the current record from an attempt history table.

The transition to dead letter must ensure the quarantine record is durably persisted before the original publication is removed from the incomplete list or treated as closed. If saving the dead-letter record fails, the original publication must remain recoverable. When both pieces of data live in the same database, a single transaction can coordinate saving the record and updating status. If they reside in different systems, design safely repeatable operations and reconciliation to handle cases where one side succeeds and the other fails.

Do not store only an exception string. Keep the event ID, event type, target listener, and enough data to reproduce the scenario. However, payloads may contain personal data, payment details, or operational secrets. Store only necessary fields, encrypt sensitive data, restrict access permissions, and set an appropriate retention period.

## 6. Replay and compensation

When handling a dead letter, operators must determine the root cause before replaying. Typical steps include:

1. Look up the event ID, target listener, attempt count, and latest error.
2. Determine whether the error stems from infrastructure, data, schema changes, or business rules.
3. Fix the root cause, such as restoring the target service or correcting data via a controlled process.
4. Check whether the listener supports idempotency and the payload remains compatible with the current version.
5. Request replay for the exact publication needing handling, recording the requester, timestamp, and reason.
6. Confirm the publication completes or transition to an explained terminal state.

Do not replay an entire event to all modules if only one listener failed. Replay must preserve the original event ID so the listener can recognize duplicate deliveries. If the payload schema changed, provide a transformation or backward-compatibility step before replaying.

Dead letter is also not synonymous with compensation. Replay tries to complete the original work. Compensation creates a new business action to bring the system to an acceptable state when the old work cannot or should not continue.

For example, after OrderPaid is published, the Shipping module cannot create a shipment because the address is invalid. If the customer can update the address, fixing the data and replaying is appropriate. If the order has already been canceled and can no longer be shipped, the system may need to issue a refund or release reserved stock. These actions are compensation driven by business rules, not deleting a publication to hide an error.

Every replay, discard, or compensation operation must have an audit trail. A dead letter should only be marked RESOLVED when there is evidence the work was processed or a recorded business decision exists. Do not delete error data before preserving enough information for reconciliation.

## 7. Ensuring idempotency when listeners are re-invoked

Retries introduce the possibility that the same event is delivered multiple times. Listeners must tolerate this situation, even if a previous run already created a side effect before the process stopped and before the publication was marked completed.

A common approach is saving the processed event ID within the same transaction as the business update:

~~~java
@Transactional
public void prepareShipment(UUID orderId, UUID eventId) {
    if (!processedEventRepository.registerIfAbsent(eventId)) {
        return;
    }

    shipmentRepository.createFor(orderId);
}
~~~

The repository should perform an atomic registration operation on an event ID with a unique constraint. Registration and the business update must belong to the same transaction; if creating the shipment fails, the transaction rolls back the registered marker too. The example above only fits when the business operation and the processed marker can commit in the same database. If the listener calls an external service, a single database transaction cannot roll back remote side effects. In that case, pass the event ID as an idempotency key to the target service if supported, or use a separate reconciliation workflow.

Do not use a processed flag committed before the side effect completes. If the process stops after writing the flag but before creating the shipment, the next retry could skip the missing work. The idempotency marker and the business update must be coordinated within one consistent boundary.

## 8. Observability and operations

A dead-letter flow is only useful when operations teams can see which publications are delayed, which listener is failing, and what causes are recurring. Monitor at least the following metrics:

- Current count of incomplete publications, broken down by listener or receiving module.
- Age of the oldest incomplete publication.
- Retry counts and retry success rate.
- New dead-letter records per time interval.
- Time from event publication to publication completion.
- Successful replays, failed replays, and executed compensations.

Structured logs should contain event ID, event type, listener ID, correlation ID, attempt number, exception type, and next retry timestamp. Avoid logging full payloads. A dashboard can group by receiving module to quickly spot a listener producing many incomplete publications.

Alert when publication age exceeds business thresholds, dead letters spike, or retries continuously fail. A publication delayed by a few seconds may be acceptable for background tasks; a publication tied to payment confirmation may require earlier alerting.

Operational procedures should specify who can view payloads, who can trigger replays, who can discard, and who approves compensation. These actions must be logged to prevent multiple people from replaying the same publication simultaneously or making conflicting decisions.

## 9. Testing retry and dead-letter flows

Test with the application's real publication storage implementation in integration tests. Key scenarios include:

- When the listener succeeds, the publication is marked completed.
- When the listener throws an exception, the publication remains identifiable as incomplete.
- Resubmitting the specific publication causes the listener to be invoked again.
- Transient errors are retried according to configured wait times.
- Once attempt limits are exhausted, a dead-letter record is saved with the exact event ID and listener.
- If saving the dead-letter record fails, the original publication remains recoverable.
- Replay does not produce duplicate side effects when the listener already processed the event previously.
- For events with multiple listeners, only the failing publication is replayed.
- Process restarts do not lose durably persisted publication state.
- Replay and compensation produce traceable audit records.

Beyond happy-path tests, test crash-between-steps scenarios: the listener created the side effect but did not complete the publication; the dead-letter record was saved but updating the original publication did not finish; or the target service returns an error during replay. These scenarios test safe repeatability and reconcilability of the design.

## 10. Common design mistakes

**Treating the Event Publication Registry as a complete dead-letter queue.** The registry tracks publications and supports finding or resubmitting incomplete publications. Attempt limits, error classification, dead-letter persistence, replay approval, and compensation still need to be defined by the application.

**Catching exceptions and returning normally in the listener.** If a listener swallows an error and returns as if processing succeeded, the registry may mark the publication completed even though the side effect never occurred. Only catch exceptions when full fallback handling is implemented and the outcome state is explicitly managed.

**Retrying infinitely at the same interval.** This can overload the target service and keep bad data stuck forever. Use backoff, attempt caps, and a quarantine area.

**Marking a publication finished before persisting the dead letter.** If saving the dead letter fails after the publication is removed from recovery, work can be lost. Ensure durable write ordering and have a reconciliation mechanism.

**Replaying every listener of an event.** This can repeat side effects already completed in other modules. Select the exact publication by listener and event ID.

**Failing to design for idempotency.** A listener can be invoked again after side effects have occurred. Coordinate processing markers with business changes and use idempotency keys for remote calls.

**Using dead letters as a substitute for business decisions.** Quarantine only holds work awaiting review. It does not decide whether to issue a refund, cancel an order, or release inventory. Those decisions must go through business rules and corresponding compensation workflows.

## Conclusion

With Spring Modulith, the Event Publication Registry helps track application event delivery to each listener and retains incomplete publications for recovery. The IncompleteEventPublications API helps locate and resubmit these publications. To build a reliable dead-letter flow, an application needs bounded retry policies, durable quarantine storage, idempotency, an audit trail, operational observability, and clear replay or compensation workflows.

When these pieces work together properly, a failure in one listener neither loses track of work nor forces other modules to repeat completed side effects, while preserving business boundaries between modules.
