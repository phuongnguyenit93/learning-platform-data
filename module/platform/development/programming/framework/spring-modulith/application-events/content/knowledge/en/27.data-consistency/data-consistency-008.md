# Designing safe retries

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help modules communicate through event contracts, reducing direct coupling and preserving business boundaries. When a listener or external system fails, retries allow the application to reattempt incomplete work. However, retries are safe only when the application controls duplicate effects, processing order, wait intervals, and publication state.

An uncontrolled retry strategy can create duplicate orders, charge customers multiple times, send repeated notifications, or overload a struggling dependency. Therefore, retries must be designed alongside idempotency, transactions, backoff, attempt limits, and workflows for unrecoverable errors.

## 1. What problem do retries solve?

In an event-driven flow, a business transaction may commit successfully while an event listener fails. For instance, the Orders module records an order as paid and emits OrderPaid. A listener updates a read model or forwards information to another module. If the listener hits a timeout or the database is temporarily unreachable, the incomplete work needs to be retried.

Common failures include:

- Temporary timeouts or connection drops to a database, broker, or API.
- Dependent services returning overload or throttling errors.
- Deadlocks or transaction rollbacks due to contention.
- Process termination mid-way through event processing.
- Consumer receiving an event but failing to complete a side effect.
- Configuration errors, invalid data, or programming bugs that cannot succeed regardless of retries.

Retries fit recoverable errors. They do not fix corrupt data, expired credentials, or code bugs. Before retrying, the application must classify errors and decide which ones can be retried and which should stop or route to manual handling.

## 2. Defining transaction and publication boundaries

For an application event published within a business transaction, understand when listeners run and how publication state is tracked. Synchronous listeners can execute on the publishing flow; post-commit listeners execute only after the publishing transaction commits successfully.

Example business event:

~~~java
public record OrderPaid(
    UUID eventId,
    UUID orderId,
    Instant paidAt,
    BigDecimal amount
) {}
~~~

A post-commit listener can update a read model:

~~~java
@Component
class OrderPaidProjection {

    private final OrderSummaryRepository summaries;

    OrderPaidProjection(OrderSummaryRepository summaries) {
        this.summaries = summaries;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        summaries.markPaid(
            event.orderId(),
            event.paidAt(),
            event.amount()
        );
    }
}
~~~

This is an illustrative listener example; transactions and persistence must be configured according to application requirements. If the listener fails, the application event does not automatically roll back the original business transaction once that transaction has committed. The application needs a mechanism to track and recover publications.

The Spring Modulith Event Publication Registry tracks event delivery to listeners. With proper persistence configuration, the registry stores publication state to identify whether publications are complete or still incomplete. When the listener succeeds, the publication is marked complete; when the listener fails, the publication can remain available for recovery.

The registry does not automatically decide the full retry policy for all failures. The application still must define when to resubmit, which failure types are retried, wait intervals, and retry limits. Also distinguish the registry from an event store: the registry tracks publications and does not by default retain full business event history.

## 3. Classifying errors before retrying

Never catch every exception and retry identically. A straightforward classification:

| Error category | Examples | Suitable policy |
|---|---|---|
| Transient | Timeout, connection reset, deadlock | Retry with backoff |
| Overload/throttling | HTTP 429, HTTP 503, broker unavailable | Bounded retry, honoring Retry-After if present |
| Invalid data | Missing required field, out-of-range value | Stop automatic retries, quarantine or handle via business workflow |
| Permission/configuration | Expired credentials, missing ACL, wrong endpoint | Alert and wait for config fix; retry only if self-healing exists |
| Programming error | Unexpected null, invariant violation | Stop or cap tightly; requires code fix |
| Business conflict | Order already canceled, invalid state transition | Handle per business rules, do not retry endlessly |

A policy can inspect concrete exception types rather than relying on message text. Messages can change across library versions or locales, whereas exception classes and error codes are usually more stable.

Classification example:

~~~java
enum FailureKind {
    TRANSIENT,
    RATE_LIMITED,
    PERMANENT,
    UNKNOWN
}

FailureKind classify(Throwable error) {
    if (error instanceof SocketTimeoutException
            || error instanceof ConnectException
            || error instanceof TransientDataAccessException) {
        return FailureKind.TRANSIENT;
    }

    if (error instanceof RateLimitExceededException) {
        return FailureKind.RATE_LIMITED;
    }

    if (error instanceof InvalidEventException
            || error instanceof BusinessRuleViolationException) {
        return FailureKind.PERMANENT;
    }

    return FailureKind.UNKNOWN;
}
~~~

The exceptions in this example represent application- or library-specific failure types. Add mappings for your database driver, HTTP client, and Kafka client. For unclassified errors, a safe policy is usually to record and alert rather than retry indefinitely.

## 4. Ensuring idempotency before enabling retries

Retries can cause the same event to be delivered multiple times. This happens when a listener performs a side effect, and then the process crashes before the publication is marked complete. During recovery, the application cannot always tell how far the previous side effect progressed.

Therefore, consumers or listeners must be idempotent: processing the same event again does not alter the business outcome a second time.

An event should have a stable identifier:

~~~java
public record OrderPaid(
    UUID eventId,
    UUID orderId,
    Instant paidAt,
    BigDecimal amount
) {}
~~~

Never generate a new event ID on each retry. Redeliveries must represent the same business occurrence.

An inbox table can record processed events:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The listener records the event ID together with the projection update in a single transaction:

~~~java
@Transactional
void apply(OrderPaid event) {
    boolean firstDelivery = processedEvents.insertIfAbsent(
        "order-summary",
        event.eventId()
    );

    if (!firstDelivery) {
        return;
    }

    summaries.markPaid(
        event.orderId(),
        event.paidAt(),
        event.amount()
    );
}
~~~

`insertIfAbsent` is an application-defined abstraction; it must rely on a unique constraint to handle concurrency. Writing the inbox and updating the projection must share a transaction if using the same database. If the transaction rolls back, both operations roll back. If the event was processed and committed, redeliveries detect that the event ID already exists.

Listener idempotency does not automatically protect external system side effects. When calling payment APIs, email providers, or other services, pass an idempotency key supported by the target service or maintain a separate reconciliation workflow. Never assume an internal database transaction can roll back an HTTP request already executed by an external system.

## 5. Choosing backoff to avoid amplifying load

Backoff is the wait interval between retry attempts. Continuous immediate retries send extra requests to an already overloaded dependency, prolonging outages. Three strategies are common:

| Strategy | Calculation | Characteristics |
|---|---|---|
| Fixed delay | Wait the same interval every time | Simple, suitable for low-volume tasks |
| Linear backoff | Delay grows linearly with failure count | Gradual load growth and predictable |
| Exponential backoff | Delay grows exponentially | Reduces retry frequency during prolonged failures |

Exponential backoff can be calculated as:

d(n) = min(d_max, d_0 × m^(n - 1))

Where n is the failure count, d0 is the initial delay, m is a multiplier greater than 1, and dmax is the upper bound.

For example, starting at 1 second, doubling each time, capped at 60 seconds:

| Failure attempt | Delay |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| 6 | 32 seconds |
| 7 onward | 60 seconds |

When multiple instances retry simultaneously, they can synchronize and resend in lockstep. **Jitter** adds randomness to delays to spread requests out. For instance, with 20% jitter, pick a value between 80% and 120% of the base delay and cap it at the max delay.

~~~java
Duration exponentialDelay(
        int failedAttempts,
        Duration initialDelay,
        Duration maxDelay,
        double multiplier) {

    if (failedAttempts < 1) {
        throw new IllegalArgumentException("failedAttempts must be positive");
    }

    double calculated = initialDelay.toMillis()
        * Math.pow(multiplier, failedAttempts - 1);

    long bounded = Math.min(
        maxDelay.toMillis(),
        (long) calculated
    );

    return Duration.ofMillis(Math.max(1, bounded));
}
~~~

This helper computes the base delay without jitter. In production, validate inputs, guard against overflow, cap attempt counts, and use an injected clock to compute the next retry timestamp. Do not call `Thread.sleep` inside listeners to wait for backoff, because it ties up threads and loses retry schedules if the process stops.

If a service returns `Retry-After`, respect that timestamp. An internal policy can choose the later of the service-requested time and the computed backoff time, subject to defined operational bounds.

## 6. Capping retry attempts and total retry duration

Retries must not continue indefinitely. Establish a retry budget aligned with business needs and SLAs:

- Maximum attempt count.
- Maximum delay between attempts.
- Maximum total duration a publication may stay incomplete.
- Which failure categories are automatically retried.
- Timeout per individual attempt.
- Action when the budget is exhausted.

Attempt count and total retry duration are two distinct limits. With exponential backoff, even a handful of retries can span many minutes or hours. Calculate expected cumulative duration to verify it fits business deadlines.

For example, an order-status update event might retry for a few minutes. An event triggering payment or access provisioning may have a stricter SLA and require earlier alerting. Never reuse one policy across all events when criticality and recovery profiles differ.

When the budget is exhausted, move the publication to a state requiring intervention, record the final error, and fire an alert. Never delete incomplete publications just to shrink backlog metrics. Operators must be able to inspect event ID, listener, attempt count, failure category, and failure timestamps.

## 7. Persisting retry state durably

If retry schedules exist only in memory, they are lost when the process restarts. For work that must survive restarts, retry state must be persisted durably.

A retry record can include:

| Field | Meaning |
|---|---|
| publication_id | Identifier of the tracked publication |
| listener_id | Listener receiving the event |
| failed_attempts | Recorded number of failed attempts |
| next_attempt_at | Earliest timestamp allowed for next retry |
| last_error_code | Most recent error code |
| last_error_message | Summarized error details |
| state | PENDING, EXHAUSTED, or MANUAL_REVIEW |
| lease_until | Expiration of worker processing lease |
| updated_at | Timestamp when state was updated |

A periodic coordinator can query due publications, claim them using a lease or lock, and resubmit them:

~~~text
Retry scheduler
      |
      v
Find due publications
      |
      v
Claim with lease
      |
      v
Check status and failure policy
      |
      +---- budget exhausted ---> MANUAL_REVIEW + alert
      |
      v
Resubmit publication
      |
      v
Listener processes event
      |
      +---- success -----------> Registry marks complete
      |
      +---- failure -----------> Record attempt and next backoff
~~~

Design claiming so multiple instances cannot resubmit the same publication concurrently. Leases must have an expiration so another instance can take over if a worker dies. If the listener runs asynchronously, returning from resubmit does not mean event processing succeeded; track the actual publication state.

The Event Publication Registry provides publication state under Spring Modulith mechanics. Add a separate retry table only when the application needs to store policies or metadata the registry does not provide. Avoid creating two conflicting sources of truth; treat the registry as the event-delivery state source while the coordinator uses retry metadata to schedule resubmissions.

## 8. Preventing concurrent retries and retry storms

In multi-instance deployments, multiple workers can see the same publication become due. Without a claim mechanism, multiple instances may re-emit the same event simultaneously.

Common safeguards:

- Claim records inside a short transaction using row locks or atomic updates.
- Use time-bounded leases with a worker owner ID.
- Limit concurrency globally or per dependency.
- Cap the number of publications processed per batch.
- Apply jitter to spread retry timestamps.
- Use circuit breakers or pause mechanisms when a dependency is experiencing widespread failure.
- Ensure leases expire or are released when a worker crashes.

Circuit breakers and retries play complementary roles. Retries reattempt an operation after failure; circuit breakers temporarily block new requests to a dependency with high error rates. Combining both reduces load during prolonged outages, provided there is a half-open state or recovery probe so the system resumes automatically.

Never retry all due publications in an unbounded loop. Drain large backlogs at a rate dependencies and consumers can absorb. If retries starve fresh events, isolate recovery into separate workers or dedicated resource budgets.

## 9. Preserving ordering and handling poison events

Retries can alter processing order. Suppose an aggregate emits events with versions 10, 11, and 12. Event 10 fails while events 11 and 12 are applied. When event 10 is retried later, the projection could regress or enter an invalid state.

When ordering is mandatory:

- Partition work by aggregate ID or business key.
- Track aggregate version or sequence.
- Hold later events while an earlier event remains incomplete if business rules require sequential processing.
- Design handlers to detect missing versions or stale events.
- Define a poison-event policy so one bad event does not block an entire stream forever.

A poison event is an event that fails repeatedly due to invalid payloads, incompatible schemas, or unrecoverable business errors. Retrying a poison event endlessly wastes resources and can block subsequent events for the same aggregate.

After the configured attempt limit, move the event to quarantine or a dead-letter queue/topic, store its payload and metadata, and alert the owner. Continue processing subsequent events only if business rules allow it. For strict-ordering streams, pause the affected aggregate or partition until the failing event is resolved; never silently drop it.

## 10. Producer-side and consumer-side retries

Distinguish retries across boundaries:

| Where retry happens | Failure handled | Tracking mechanism |
|---|---|---|
| Application listener | Listener fails to process event | Event Publication Registry and recovery policy |
| Externalization producer | Failed to send event to broker or endpoint | Publication state, producer acknowledgement, and retries |
| Kafka producer client | Transient send failures during producer retries | Producer config, delivery timeout, and send result |
| Kafka consumer | Consumer fails to process record | Consumer retry policy, offsets, and DLT |
| Downstream API | External system unresponsive or returning errors | Client retries, idempotency key, and timeout |

Do not stack retries at every layer without calculating the combined multiplier. For example, 5 listener retries, 5 Kafka producer retries, and 5 HTTP client retries can amplify request volume far beyond expectations. Define an end-to-end retry budget or explicitly document each layer's budget.

Kafka producer idempotence limits duplicates caused by internal producer retries under Kafka semantics. It does not replace consumer idempotency or guarantee that an external side effect happens only once. Likewise, the Event Publication Registry tracks listener publications but does not replace consumer offsets or an inbox in receiving systems.

## 11. Combining retries with compensation

Retries fit operations that failed due to transient errors and can be safely reattempted. Compensation fits when a completed business step produced an effect that must be undone or offset by another business action.

For example, the system successfully reserves stock, and then the payment service is temporarily unresponsive. First, retry the payment request using the same idempotency key. If the business deadline expires and the order must be canceled, emit an event releasing the reservation. That is compensation because it mutates business state to offset the earlier step.

Never trigger compensation solely on a single timeout. The target service may have succeeded while the response was lost. Reconcile status by transaction ID or idempotency key before deciding whether to retry or compensate.

A workflow can follow:

1. Retry transient failures within the retry budget.
2. Query external service status when the outcome is uncertain.
3. If incomplete and time remains, continue retrying.
4. If the business deadline expires or progress is impossible, execute compensation per defined rules.
5. Audit both retries and compensations.

## 12. Observing retries and supporting operations

Retries should be monitored as a first-class operational flow. Track:

| Metric | Meaning |
|---|---|
| Incomplete publication count | Number of incomplete publications |
| Oldest incomplete age | Age of the oldest pending publication |
| Retry attempts by listener | Which listeners fail most frequently |
| Retry success rate | Recovery rate after retries |
| Exhausted count | Publications that exhausted their budget |
| Retry delay distribution | Actual observed retry delays |
| Dependency error rate | Which dependencies are causing failures |
| Queue/backlog size | Work waiting to be processed |
| Poison event count | Events needing quarantine or intervention |

Logs should include event ID, publication ID, listener ID, aggregate ID/version, current attempt, next attempt time, failure kind, and correlation ID. Log stack traces where appropriate, but avoid duplicating full stack traces at every layer. Never log credentials, tokens, or sensitive payloads.

Base alerts on publication age, error rates, and steadily growing backlogs rather than single isolated failures. For critical events, alert when incomplete publications exceed SLA thresholds or transition to MANUAL_REVIEW.

## 13. Testing safe retries

A test suite must prove retries recover from errors without duplicating side effects:

1. Transient failure on first attempt, success on retry; publication eventually marks complete.
2. Permanent errors are not retried indefinitely.
3. Backoff increases per policy and never exceeds max delay.
4. Jitter stays within configured bounds.
5. Exhausting retry budget transitions the publication to intervention status and triggers an alert.
6. Delivering the same event multiple times does not repeat business mutations.
7. Process stops after a side effect but before registry completion; redelivery remains idempotent.
8. Multiple workers see a due publication, yet only one claims it.
9. Lease expires after a worker crash and another worker takes over.
10. Out-of-order event versions are detected according to policy.
11. Poison events are quarantined or isolated to the intended scope.
12. Restarts do not lose retry state when state is durably persisted.

Use a fake `Clock` to test `nextAttemptAt` without waiting real wall-clock time. For jitter, inject a randomness source so tests remain deterministic. Integration tests should verify transactions, Event Publication Registry, adapters, and real side effects at the appropriate level.

## 14. Pre-production checklist before enabling retries

Before enabling retries for listeners or externalization flows, confirm:

- Which failures are classified as transient vs. permanent.
- Whether listeners are idempotent and event IDs remain stable across retries.
- How internal and external side effects are guarded by transactions or idempotency keys.
- Whether retry budget, timeout, backoff, jitter, and max delay match SLAs.
- Whether publication state and retry schedules are persisted durably.
- Whether multiple instances can contend to claim the same publication.
- How event ordering and aggregate versions are handled.
- How poison events are quarantined, alerted on, and replayed.
- Whether retries could overload dependencies or starve new events.
- Whether metrics, logs, dashboards, owners, and runbooks are ready.

Designing safe retries starts from assuming events can be redelivered and side effects may already have occurred before a failure was recorded. By classifying failures, preserving stable event IDs, protecting listeners with idempotency, applying bounded backoff, persisting retry state durably, and handling poison events cleanly, Spring Modulith modules can recover from failures while protecting business data consistency.
