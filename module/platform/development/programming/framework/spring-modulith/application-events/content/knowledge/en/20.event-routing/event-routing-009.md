# Error routing

## Objectives

In a Spring Modulith application, a single application event can be listened to by multiple modules. Each listener performs its own piece of work and can fail for different reasons. If every exception takes the same handling branch, the system struggles to distinguish errors that should be retried, payloads that need quarantine, rejected business outcomes, or incidents requiring operator intervention.

**Error routing** is the practice of selecting the appropriate next handling path based on the context of the event delivery attempt and the error type. A timeout error can be scheduled for retry; an invalid payload needs quarantine; a business rule rejection may produce a result event or trigger compensation; an unclassified error needs to be recorded and alerted on.

After this lesson, you will be able to:

- Distinguish normal application event routing from error routing after a listener fails.
- Build a failure context containing event ID, listener, error category, attempt count, and correlation ID.
- Choose between retry, quarantine/dead-letter, business rejection, or compensation routes.
- Coordinate error routes with the Spring Modulith Event Publication Registry without creating competing retry mechanisms.
- Design idempotent handlers, prevent error loops, and test each route.

## 1. What problem does error routing solve?

Suppose the Orders module publishes `OrderPlaced`. The Inventory module reserves stock, the Payment module initiates payment collection, and the Notification module sends an email. The same event can be handled independently by each listener. When one listener fails, the system needs to know exactly which listener encountered a problem and which work should continue.

For example:

- The Inventory module times out accessing the database. It can be retried after a delay.
- The Payment listener receives an unsupported currency code. Resending the same payload will not help; it needs quarantine and contract/data remediation.
- The Notification module fails to send an email due to an invalid address. It can record the undelivered notification and route into an address-update workflow instead of blocking other listeners.
- The Inventory module determines the product is out of stock. This may be a valid business outcome leading to order cancellation or product substitution, rather than an infrastructure error to retry infinitely.

Error routing sends each case to the right responsible handler. The route must retain the context of the original event so operators or workflows can investigate, retry, replay, or compensate.

### Distinguishing event routing and error routing

Normal event routing decides which listeners or integration targets receive an event. For example, `OrderPlaced` is listened to by the Inventory and Payment modules; an integration event can be forwarded to its corresponding destination.

Error routing occurs only after a processing attempt fails. It decides how to handle the failure of a specific event/listener pair. One `OrderPlaced` event may be processed successfully by Inventory while the Notification listener fails. In that case, only the Notification listener's publication should follow the error route; the entire event should not be treated as a single failed transaction.

Spring application events are normally dispatched to listeners matching the event type and registration conditions. Error routing is an application policy built around each listener's outcome; there is no single universal Spring Modulith annotation that automatically decides whether any error goes to a retry queue, dead-letter queue, or compensation.

## 2. Classifying errors and selecting routes

Before routing, classify errors by root cause and recoverability. The following table provides a starting policy; each module can adjust it according to its SLOs and business rules.

| Error category | Examples | Recommended route |
| --- | --- | --- |
| Transient | Timeouts, connection resets, deadlocks, HTTP 503. | Retry with backoff; keep the publication incomplete until it succeeds or exhausts its budget. |
| Non-retryable with same payload | Malformed schema, missing required ID, unsupported event version. | Quarantine or dead-letter with reason and data for investigation. |
| Business rejection | Order already cancelled, out of stock, insufficient credit limit. | Record the business outcome and emit a follow-up event/command if the workflow requires it. |
| Prolonged dependency outage | Broker or external system stays down beyond the processing deadline. | Circuit breaker, bounded retry, alert; then quarantine awaiting decision. |
| Unknown | New exception, code bug, or unclassified failure. | Bounded retry, log full context, and move to a review queue once threshold is exceeded. |

Avoid classifying strictly by exception class name or HTTP status code. An `IllegalStateException` might indicate a bug requiring investigation; an HTTP 409 response might be a conflict resolvable by reloading state; an HTTP 404 might be bad reference data or a resource not yet created. Meaning depends on the dependency contract and domain rules.

Define exceptions or categories with clear semantics, such as `TransientEventException`, `NonRetryableEventException`, and `BusinessRejectionException`. When the cause cannot be determined, assign `UNKNOWN` with a safe bounded policy. Avoid defaulting every exception to transient or treating every error after three attempts as a permanent data error.

## 3. Failure context to preserve

An error route should not receive only an exception message string. It needs an envelope holding enough information to select a policy, locate the original publication, and observe recovery.

Example conceptual structure:

```java
public record EventFailureContext(
        UUID eventId,
        String eventType,
        String listenerId,
        String aggregateId,
        String correlationId,
        String causationId,
        int attempt,
        Instant occurredAt,
        Instant failedAt,
        FailureCategory category,
        String errorCode,
        String errorMessage,
        String payloadReference) {}

public enum FailureCategory {
    TRANSIENT,
    NON_RETRYABLE,
    BUSINESS_REJECTION,
    DEPENDENCY_UNAVAILABLE,
    UNKNOWN
}
```

Meaning of the fields:

- `eventId`: stable identifier of the original event, used to correlate attempts and prevent duplicate processing.
- `eventType`: event type and contract version if applicable.
- `listenerId`: module/listener responsible for the failed processing attempt.
- `aggregateId`: related business entity, helpful when investigating event ordering.
- `correlationId`, `causationId`: links the event to the originating request or causing event.
- `attempt`: processing attempt count following a consistent convention; decide whether the first attempt is 1 or 0.
- `category`, `errorCode`: data used for route selection and metrics.
- `payloadReference`: reference to the durably stored payload; embedding the entire payload in logs or error envelopes is not always necessary.

Do not rely on serialized Java class names to identify event types. Using stable event types and schema versions enables consumers on different versions to still understand the contract. Never put passwords, tokens, payment credentials, or full personal data into the failure context; keep only necessary fields and follow access/retention policies.

## 4. Modeling error routes

An operationally maintainable pattern is routing by category and policy rather than scattering `if/else` chains inside every listener.

```mermaid
flowchart TD
    A[Listener processes application event] --> B{Error occurred?}
    B -->|No| C[Publication completed]
    B -->|Yes| D[Build EventFailureContext]
    D --> E{Classify error}
    E -->|Transient| F[Retry with backoff]
    E -->|Non-retryable| G[Quarantine / Dead-letter]
    E -->|Business rejection| H[Record business outcome]
    E -->|Unknown| I[Bounded retry and alert]
    F --> J{Succeeded?}
    J -->|Yes| C
    J -->|No, budget exhausted| G
    H --> K[Result event / Compensation if needed]
    G --> L[Investigate, fix root cause, controlled replay]
    I --> J
```

### Retry route

The retry route is for recoverable errors. Each retry requires a delay, an attempt cap, or a deadline. Exponential backoff combined with jitter prevents many workers from hammering a dependency simultaneously right after an outage:

\[
  delay_n = \min(delay_{max}, delay_{base} \times 2^{n-1}) + jitter
\]

When a retry succeeds, the listener completes and the publication is marked completed per the registry mechanism. When the budget is exhausted, the event moves to quarantine or a manual handling queue with reason `RETRY_EXHAUSTED` or `DEADLINE_EXCEEDED`.

Only one layer should own the primary retry budget. If the Event Publication Registry resubmits a publication while a separate scheduler also re-dispatches the same event and an HTTP client performs internal retries, actual call counts multiply. Agree on which layer owns retries, which layer only handles brief technical request retries, and how total attempts are counted.

### Quarantine or dead-letter route

Quarantine holds events that cannot proceed automatically, along with their failure context, payload/reference, attempt history, and root cause. A dead-letter queue (DLQ) is typically a messaging-broker concept, whereas a quarantine can be an application-managed store. Their goals overlap but are not identical:

| Mechanism | Scope | Things to note |
| --- | --- | --- |
| Application quarantine | Stores failed event/listener records and handling decisions. | Can integrate directly with the Event Publication Registry and internal ops workflows. |
| Dead-letter queue | Stores messages routed by the broker/consumer to an error destination per transport config. | Requires monitoring queues, permissions, retention, and broker-specific replay procedures. |

Do not push a message to a DLQ and mark/delete the original publication before confirming the error message was durably persisted and remains retrievable. Route transitions need an idempotency key so that if a worker crashes after writing to the DLQ but before updating state, re-execution does not create uncontrolled duplicates.

### Business rejection route

A rejected business condition can be a valid outcome. For example, the Inventory module returns `InventoryUnavailable`; the Orders module decides to cancel the order or ask the customer to choose a substitute item. Express this as an explicit business result or event rather than throwing a technical exception and retrying.

If the rejection means earlier steps must be undone, route to a compensation workflow. Compensation is a new business action with its own ID and state; it is not deleting the failed event.

### Unknown error route

Unclassified errors should be logged with full context, retried within a safe bound, and alerted on once thresholds are breached. This category demands attention because it may hide a new bug or an unexpected contract change. Never silently drop unknown errors to protect throughput; events must remain inspectable and recoverable.

## 5. Integrating with the Spring Modulith Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications of application events to managed listeners. The registry records publications and listener completion; incomplete publications can be queried and resubmitted via application-configured mechanisms.

Error routing must make the relationship between the registry and the failure handler explicit:

1. For transient errors, the listener lets the exception propagate. The publication remains incomplete so retry/resubmission policies can re-attempt it.
2. For non-retryable errors where the application chooses quarantine, the listener finishes only after the failure record has been durably persisted. The registry can record the listener as complete because responsibility has been handed off to the quarantine workflow.
3. The failure record must still reflect that the event failed. A completed publication status does not imply business success.
4. If persisting the failure record fails, the exception must propagate so the publication retains a chance to recover; never swallow storage errors.

The example below illustrates an application-defined error route. The interfaces `FailureClassifier`, `EventFailureRouter`, and `FailureRecorder` are application abstractions, not built-in Spring Modulith APIs.

```java
@Component
class InventoryOnOrderPlaced {

    private final InventoryProcessor processor;
    private final FailureClassifier classifier;
    private final EventFailureRouter failureRouter;

    InventoryOnOrderPlaced(
            InventoryProcessor processor,
            FailureClassifier classifier,
            EventFailureRouter failureRouter) {
        this.processor = processor;
        this.classifier = classifier;
        this.failureRouter = failureRouter;
    }

    @ApplicationModuleListener
    void reserveItems(OrderPlaced event) {
        try {
            processor.reserve(event);
        } catch (RuntimeException exception) {
            EventFailureContext context = classifier.classify(
                    event, "inventory-reservation", exception);

            FailureRoute route = failureRouter.route(context);
            if (route == FailureRoute.RETRY) {
                throw exception;
            }
            // QUARANTINE or BUSINESS_REJECTION is only returned
            // after persisting the outcome durably.
        }
    }
}
```

A router can pick routes by category:

```java
public enum FailureRoute {
    RETRY,
    QUARANTINE,
    BUSINESS_REJECTION
}

@Component
class EventFailureRouter {

    private final FailureRecorder recorder;
    private final BusinessFailureHandler businessHandler;

    EventFailureRouter(
            FailureRecorder recorder,
            BusinessFailureHandler businessHandler) {
        this.recorder = recorder;
        this.businessHandler = businessHandler;
    }

    FailureRoute route(EventFailureContext context) {
        return switch (context.category()) {
            case TRANSIENT, DEPENDENCY_UNAVAILABLE, UNKNOWN ->
                    FailureRoute.RETRY;
            case NON_RETRYABLE -> {
                recorder.quarantine(context);
                yield FailureRoute.QUARANTINE;
            }
            case BUSINESS_REJECTION -> {
                businessHandler.recordRejection(context);
                yield FailureRoute.BUSINESS_REJECTION;
            }
        };
    }
}
```

This is a skeleton example illustrating routing decisions; a production implementation must define attempt counting, context creation, transaction handling, and exception handling for the Java/Spring version in use. For `UNKNOWN` errors, practical policies normally enforce bounded retries rather than throwing indefinitely. Once the budget is exhausted, the router moves to quarantine with category/reason `RETRY_EXHAUSTED`.

### Transaction boundaries when persisting failure records

A failure record must be durable before the listener returns on the quarantine route. If persisting the record participates in a transaction that rolls back due to an exception, the record may roll back too and the registry will have no proof that the failure was handed off.

One design uses a dedicated service that writes the failure record in a separate transaction, such as `REQUIRES_NEW`, once the listener decides to handle the error via quarantine. Verify proxy/transaction boundaries to ensure a fresh transaction actually opens. If the failure-record transaction fails, the exception must propagate out. Never apply `REQUIRES_NEW` mechanically to every side effect; understand commit ordering and the risk of writing an error record while the original business transaction rolls back.

`@ApplicationModuleListener` normally executes asynchronously and after commit according to its Spring Modulith semantics. Design listeners around their actual transaction boundary rather than assuming they run synchronously inside the publisher's transaction. Configure persistent storage for the Event Publication Registry when recovery across restarts is needed. Resubmission APIs and incomplete-publication filtering depend on the library version; check the exact Spring Modulith version used by your application when configuring.

## 6. Designing policies per event and listener

Not every listener should share the same policy. Sending an email may tolerate hours of delay; reserving stock may need to finish within minutes; updating a ledger carries stricter controls and audit requirements.

A policy can be keyed by attributes such as:

- Event type and schema version.
- Receiving listener/module.
- Failure category and error code.
- Retry budget, backoff, and deadline.
- Terminal route when the budget is exhausted.
- Owning team and alert severity.

Example policy table:

| Event/listener | Failure | Policy |
| --- | --- | --- |
| `OrderPlaced` / Inventory | Database timeout | Short retry, then quarantine and alert the Inventory team. |
| `OrderPlaced` / Notification | Email provider unavailable | Longer retry; do not block Inventory/Payment listeners. |
| `OrderPlaced` / Payment | Currency unsupported | Quarantine, high-priority alert, require contract/data fix. |
| `InventoryUnavailable` / Order | Insufficient stock | Handle as business rejection; decide cancellation or substitution per business rules. |

Policies should be managed centrally or declared explicitly per module, versioned, and tested. Avoid turning listener names or exception names into queue names automatically; route keys must be stable, observable, and avoid leaking internal details.

## 7. Preventing loops and handling duplicates

An error-routing system can emit secondary events, such as `EventProcessingFailed`. If the listener handling that failure event also fails and emits a new `EventProcessingFailed`, the system enters an infinite loop.

To prevent loops:

- Never use the same failing listener/handler to process its own failure-notification events.
- Cap routing depth; when an error handler itself fails, emit minimal logs/metrics and fall back to a safe mechanism.
- Attach `causationId` pointing to the original event and preserve `correlationId` throughout the workflow.
- Tag failure-notification event types so routers do not apply the same error policy recursively.
- Use stable idempotency keys for quarantine writes, DLQ sends, and notification publishing.

A failure can be processed multiple times due to retries or crashes. The failure recorder should upsert by a key like `(event_id, listener_id)`, with a separate attempts table storing history if needed. When forwarding to a DLQ, use the original event ID as a deduplication key if supported by the broker. Consumers receiving failure notifications must also be idempotent.

When multiple listeners receive the same application event, status and attempt counts must be tracked per listener. The Inventory listener finishing does not imply the Payment listener finished. Do not set a global `event.failed=true` flag if it erases per-publication state.

## 8. Observing and operating error routes

Error routing must show operators which route an event is in and why. Track:

- Event counts and age in each route: retry pending, quarantine, DLQ, business rejection, and compensation.
- Error rates by event type, listener, module, failure category, and error code.
- Average/max attempts, retry success rate, and time from initial failure to recovery.
- Incomplete publication count in the Event Publication Registry and age of the oldest publication.
- Failed route transitions, failed failure-record writes, and deduplicated duplicates.
- Events awaiting human intervention, time from quarantine to resolution, and replay success rate.

Logs and traces should include `event_id`, `listener_id`, `aggregate_id`, `correlation_id`, `causation_id`, `attempt`, `failure_category`, and the selected route. Avoid logging full payloads or secrets. Dashboards should let operators navigate from event ID to publication registry, failure record, retry history, and final outcome.

Set alerts by business impact: age of a stock-reservation event breaching its deadline, incomplete payment publications, sudden DLQ spikes, or quarantined items unresolved past SLA. Looking only at aggregate error totals can hide a small batch of critical stuck events.

Operational runbooks should specify who owns each route, when replay is permitted, when compensation is needed, and who is authorized to discard an event. Every manual decision needs a recorded reason and audit trail. Payloads and failure contexts need retention policies matching investigative needs, privacy rules, and storage capacity.

## 9. Testing error routing

Tests should verify both the selected route and the final state of publications and failure records.

| Scenario | What to verify |
| --- | --- |
| Listener succeeds | No failure record created; publication completes. |
| Transient failure | Retry route chosen; exception propagates so retry mechanism detects it. |
| Non-retryable failure | Quarantine is durably persisted; no further automatic retries under the same policy. |
| Business rejection | Business outcome recorded or result event published exactly once. |
| Failure recorder cannot persist | Listener does not swallow error; publication remains recoverable. |
| Retry budget exhausted | Moves to quarantine with `RETRY_EXHAUSTED` and appropriate alert. |
| Two listeners receive same event | Publication and failure states are tracked independently. |
| Error notification fails | Does not create an infinite error-notification loop. |
| DLQ write succeeds but worker dies before state update | Re-execution does not create uncontrolled duplicates. |
| Replay after fix | Original event is reprocessed under updated policy; prior history stays intact. |

Example unit tests for the policy router:

```java
@Test
void routesTransientFailureToRetry() {
    EventFailureContext context = contextWith(FailureCategory.TRANSIENT);

    FailureRoute route = router.route(context);

    assertThat(route).isEqualTo(FailureRoute.RETRY);
    verifyNoInteractions(failureRecorder, businessFailureHandler);
}

@Test
void persistsNonRetryableFailureBeforeReturningQuarantine() {
    EventFailureContext context = contextWith(FailureCategory.NON_RETRYABLE);

    FailureRoute route = router.route(context);

    assertThat(route).isEqualTo(FailureRoute.QUARANTINE);
    verify(failureRecorder).quarantine(context);
}
```

Unit tests verify policy selection; integration tests must verify transactions, the registry, and durability. With `@ApplicationModuleListener`, note that listeners run asynchronously and after commit; tests defaulting to transactional rollback may not trigger the listener as expected. Use explicit transaction commits or invoke the publisher/service from an independent transaction. Test resubmission using the application's actual registry configuration to confirm quarantined publications are not retried unintentionally.

## 10. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one generic route for every exception | Data errors retry infinitely or transient errors get dropped. | Classify errors and declare policies per listener. |
| Treating the whole application event as failed when one listener fails | Already completed listeners get re-executed unnecessarily. | Track publications per individual listener. |
| Retrying via both the registry and a separate scheduler | Multiplies deliveries, duplicates, and downstream load. | Designate one retry owner; coordinate attempts/deadlines. |
| Swallowing exceptions after logging | Registry may mark the listener complete despite no durable handling. | Return normally only after completion or durable handoff; otherwise throw. |
| Error handler re-emits its own error events | Creates an error-notification loop. | Separate handlers, cap routing depth, and use a fallback. |
| Forwarding to DLQ without preserving original IDs | Difficult to deduplicate and trace. | Preserve event ID, correlation ID, and causation ID. |
| Unowned quarantine | Failed events pile up with nobody resolving them. | Assign owners, SLAs, dashboards, and replay runbooks. |

## 11. Adoption workflow

When implementing error routing for a Spring Modulith module:

1. Inventory events and listeners; identify side effects, deadlines, and criticality of each listener.
2. Define a FailureContext with event ID, listener ID, attempt count, category, error code, and correlation metadata.
3. Classify errors and define policies for retry, quarantine/DLQ, business rejection, and compensation.
4. Choose the primary retry mechanism; define how it coordinates with the Event Publication Registry and resubmission.
5. Ensure writing failure records or sending to DLQ is durable and idempotent before returning from a listener on a terminal route.
6. Separate publication status from failure status and compensation status.
7. Prevent error-notification loops, control duplicates, and preserve ordering when business rules require it.
8. Test every route, transaction boundary, retry exhaustion, replay, and multi-listener case.
9. Establish dashboards, alerts, owners, retention, and audit logging for operational decisions.

Error routing directs every failed event execution onto a recovery path suited to its root cause and the listener's responsibility. When clear policies are combined with the Event Publication Registry, durable state, and observability, Spring Modulith modules can continue communicating via application events while handling failures in an explainable and recoverable way.
