# Resubmission

*Resubmitting incomplete event publications in Spring Modulith*

In an application split into multiple modules, a publisher typically emits an application event inside a business transaction, while a listener processes it after that transaction commits. This structure avoids the publishing module calling the receiving module directly. However, a listener can still fail because an external service is temporarily down, a database connection drops, or the application process stops mid-flight.

Spring Modulith provides the **event publication registry** to track the delivery of each event to each transactional listener. When a publication has not been marked completed, the application can **resubmit** that publication so the listener processes it again. This mechanism helps recover reliable event delivery after failures, though each resubmission can still run the listener more than once. Therefore, listeners must be designed to be idempotent, and the retry workflow must be bounded and observable.

## 1. Distinguishing unpublished events from incomplete publications

These two situations require different handling:

| Situation | What happened | Appropriate handling |
|---|---|---|
| Publisher transaction rolled back | Business changes and event publication did not commit | Investigate the origin transaction; there is no committed publication to resubmit |
| Event committed, listener failed | Registry still holds an incomplete publication for that listener | Fix the cause, then resubmit the publication |
| Listener finished, but app stopped before recording completion | Business effect may have occurred; publication state remains incomplete | Resubmit safely using idempotency and deduplication keys |
| Payload no longer compatible or event data invalid | Listener cannot process the event even when called again | Fix data compatibility or handle manually per business workflow |

Resubmission only addresses redelivering a publication already recorded by the registry. It does not recreate events lost prior to commit, roll back the publisher transaction, or automatically fix invalid business data.

## 2. How does the registry track each listener?

For transactional event listeners managed by Spring Modulith, the registry records one publication per listener receiving the event. An event with three listeners can create three separate publications. Thus, two succeeding listeners and one failing listener have independent states; during recovery, only the incomplete publication needs to be resubmitted.

The typical flow proceeds as follows:

1. The publisher emits an event inside a business transaction.
2. The registry records publications for the associated transactional listeners within the same transaction boundary.
3. Once the transaction commits, each listener is invoked according to its configuration. `@ApplicationModuleListener` is a common choice in Spring Modulith for listeners running asynchronously in a separate transaction after commit.
4. When a listener completes successfully, the registry marks the corresponding publication completed.
5. If a listener throws an exception or the process stops before completion state is persisted, the publication remains incomplete and can be queried for resubmission.

Completion state is bound to each event-and-listener pair, rather than a single flag for the whole event. This enables recovering a failed event-delivery branch without replaying branches that already succeeded.

For example, the order module emits `OrderPlaced`. The inventory module processes it successfully, while the notification module hits an email connection error. The registry keeps the notification listener's publication in an incomplete state. After the email service comes back online, the application resubmits that publication; the inventory listener does not need to run again just because the notification listener failed.

## 3. Resubmitting publications with Spring Modulith

Spring Modulith provides `IncompleteEventPublications` to find and resubmit incomplete publications. Resubmission can be scoped by event type or criteria appropriate to operational procedures.

Suppose the application has the following immutable event:

```java
import java.time.Instant;
import java.util.UUID;

public record PaymentCaptured(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
```

The listener handling the event can be declared as follows:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentProjectionListener {

    private final PaymentProjection projection;

    PaymentProjectionListener(PaymentProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(PaymentCaptured event) {
        projection.apply(event);
    }
}
```

A recovery component can resubmit publications of `PaymentCaptured`:

```java
import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.stereotype.Component;

@Component
class PaymentPublicationRecovery {

    private final IncompleteEventPublications incompletePublications;

    PaymentPublicationRecovery(
            IncompleteEventPublications incompletePublications) {
        this.incompletePublications = incompletePublications;
    }

    void resubmitPaymentEvents() {
        incompletePublications.resubmitIncompletePublications(
            publication -> publication.getEvent() instanceof PaymentCaptured
        );
    }
}
```

This snippet illustrates selecting publications by event type. In a real application, invoke this operation only after checking the root cause and confirming the scope needing recovery. Exact APIs and publication persistence configuration depend on the Spring Modulith version and storage module in use; verify against your deployed dependencies before integrating.

Do not create a new event by calling the publisher again just to replace resubmission. A new event gets a new identity and publication lifecycle, which can trigger all listeners and produce duplicate business effects. Resubmission uses the incomplete publication already tracked by the registry.

## 4. Designing controlled retries

The registry supplies data on incomplete publications and the resubmission mechanism. The application's retry policy must determine timing, attempt limits, scope, and how to handle persistent errors.

**Classify errors before retrying.** Timeouts, network errors, or temporarily unavailable dependencies are usually retryable. Invalid events, business rule violations, or incompatible payloads need investigation and fixing of the root cause first. Repeatedly resubmitting a permanently failing event only adds load and log noise.

**Use backoff and attempt limits.** For transient errors, progressively increase wait times between attempts, add jitter so multiple instances do not call a service back in unison, and cap automatic attempts. When the limit is exceeded, retain the publication so operators can investigate and decide the next step. The registry does not replace the application's error classification, backoff policy, or manual handling workflow.

**Choose the right scope.** Filter by event type, listener, or necessary business criteria; process in batches if volumes are large. Avoid resubmitting all incomplete publications in a single unbounded operation. With multiple application instances, coordinate retry schedules or locking mechanisms to avoid multiple instances triggering the same recovery batch simultaneously.

**Keep exceptions meaningful.** If a listener catches an exception and swallows it, the framework may treat that invocation as successful and mark the publication completed. Only catch an error when the listener truly handles it or transitions it to an explicitly tracked state; if it cannot be handled, let the error propagate according to the listener's transaction semantics.

## 5. Idempotency protects business effects

Resubmission has at-least-once delivery semantics under failure scenarios. For instance, a listener may call a payment service successfully, yet the process stops before the registry saves completion state. The subsequent resubmission may invoke the listener again. Therefore, never assume an event is processed strictly once.

An idempotent listener produces the same outcome when receiving the same event again. This can be implemented in the following ways:

- Use a stable `eventId` as an idempotency key; persist the applied-event marker with a unique constraint inside the same transaction as business data updates.
- For status updates, inspect current state and transition only when conditions are valid.
- When calling external systems, pass `eventId` as an idempotency key if the target API supports it. If not, design a request log table or an appropriate reconciliation workflow.
- Avoid creating irreversible side effects before deciding how to handle listener re-execution.

For example, a projection update operation can check whether the event has already been recorded:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void apply(PaymentCaptured event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    paymentProjection.updateFor(event.orderId());
    processedEvents.save(new ProcessedEvent(event.eventId()));
}
```

Updating the projection and saving `ProcessedEvent` must happen within the same transaction to prevent committing one change without saving the deduplication marker, or vice versa. For side effects in external systems, a local database transaction cannot guarantee atomicity; use idempotency keys, result-lookup APIs, or reconciliation workflows.

## 6. Observability and operational procedures

A reliable recovery process must show operators which publications are waiting, how long they have waited, and which listeners are failing. At a minimum, monitor:

- Number of incomplete publications, grouped by event type and listener.
- Age of the oldest incomplete publication and count exceeding processing time thresholds.
- Resubmission counts, post-retry completion rate, and recurring errors.
- Most recent error cause, correlation ID, and event ID; avoid logging payloads containing sensitive data.

When troubleshooting an incident, operators should identify the affected listener and event, read the error cause, restore the dependency or fix required data, verify that the listener can re-run safely, and then resubmit a narrow scope. Afterward, inspect publication state and business results in the receiving module. If failures persist, halt automatic retries per policy and move to manual handling.

Do not delete incomplete publications just to clear a monitoring screen. Deleting records can cause the application to lose recovery or reconciliation capability. Only clean up publications according to an established retention policy, once business outcomes and audit requirements permit.

## 7. Testing resubmission

Tests should verify both registry state and business effects. Using a test database compatible with the application's publication store configuration, build the following scenarios:

1. **Listener fails then recovers:** make the listener throw an exception on the first attempt, verify the publication remains incomplete, then resubmit and verify the publication completes.
2. **Multiple listeners, one fails:** verify the succeeding listener's publication stays completed; resubmission only triggers the failing listener.
3. **Resubmitting the same event:** resubmit the same event repeatedly and verify business data changes only once thanks to idempotency.
4. **Publisher rollback:** verify a rolled-back publisher transaction leaves no committed event needing recovery.
5. **Persistent failure:** verify retry-limit policy, alerting, and escalation to manual handling work as expected.

Do not only assert that the resubmit method was called. Tests must verify that the listener actually executes again, the publication transitions to completed upon success, and business effects are not duplicated.

## 8. Key takeaways

- The registry tracks publications per transactional listener; a single event can have both completed and incomplete listeners.
- Resubmission redelivers an existing publication rather than publishing a new business event.
- Retries require error classification, backoff, limits, scope filtering, and observability.
- Listeners must be idempotent because resubmission may repeat side effects that occurred before completion state was recorded.
- Test both the publication lifecycle and business outcomes to prove recoverability.

By combining module-bounded publishers and listeners, post-commit execution, the publication registry, and controlled resubmission workflows, Spring Modulith helps applications recover application event delivery after failures while preserving business consistency.
