# Attempt auditing

When an application event is delivered to a listener, the same publication can be executed multiple times due to transient errors, mid-flight process stops, or deliberate resubmissions. For reliable operations, the system needs to know which attempt started, which succeeded, which failed, what the cause was, and when the next attempt is scheduled. **Attempt auditing** records that history per publication and listener.

In Spring Modulith, the Event Publication Registry tracks the delivery lifecycle of an application event to a listener: which publications are still incomplete and which have been completed by the listener. The registry is the foundation for detecting and recovering unfinished publications according to the application's configuration and version. Detailed per-execution audit logging is a separate application concern. Do not assume the registry automatically stores full attempt counts, durations, error codes, retry schedules, and compensation history in the format the business needs.

Attempt auditing helps answer specific operational questions:

- Which events are being processed or stuck longer than allowed thresholds?
- How many times has a listener tried, and why did its latest attempt fail?
- When is the next attempt scheduled, and under which policy?
- Was the publication processed successfully, permanently rejected, or awaiting manual intervention?
- Did any compensating action run to reverse partial effects from a previous attempt?

## 1. Distinguishing event, publication, and attempt

These three identifiers serve different roles and must remain stable throughout processing.

| Concept | Meaning | Example |
| --- | --- | --- |
| Event | Business occurrence that happened; identifier does not change on redelivery. | `OrderConfirmed`, `eventId=evt-81` |
| Publication | One delivery of an event to a specific listener. An event can have multiple publications. | `evt-81` delivered to `InventoryListener` and `BillingListener` |
| Attempt | One actual execution of that publication started by a listener. | Attempt 1 timed out, attempt 2 succeeded |

Do not share a single counter across the whole event if the event is delivered to multiple listeners. `InventoryListener` may succeed while `BillingListener` is still retrying. Attempt counts should increment per publication-and-listener pair.

A stable publication key can be constructed from the event ID plus listener identifier, or obtained from a publication identifier accessible through the framework's public API. Do not depend directly on internal keys or table schemas of the Event Publication Registry. If a listener is renamed, maintain a strategy to preserve or map stable identifiers so history before and after deployment can still be correlated.

Useful correlation fields typically include:

- `event_id`: original event identifier, unchanged across all redeliveries.
- `publication_key`: stable identifier of delivering an event to one listener.
- `listener_id`: logical listener name, e.g., `inventory.order-confirmed`.
- `attempt_no`: execution sequence number within that publication.
- `correlation_id`, `causation_id`, `trace_id`: link the event to the originating use case and distributed trace.
- `worker_id`: instance or worker executing the attempt, aiding incident investigation.

## 2. Recording append-only audit history

Audits should be append-only history. When an attempt fails, the system appends a retry event or a new attempt; never mutate a failed record into a successful one. This preserves evidence of what actually happened and lets you reconstruct the timeline during investigations.

A common design stores each audit action as a row. Action types may include:

| Action | When recorded | Required details |
| --- | --- | --- |
| `ATTEMPT_STARTED` | Right before invoking listener logic | attempt number, start timestamp, worker, trace |
| `ATTEMPT_SUCCEEDED` | After the business transaction commits successfully | completion timestamp, duration, outcome |
| `ATTEMPT_FAILED` | When an attempt fails and the error is classified | error type, error code, sanitized message, duration |
| `RETRY_SCHEDULED` | When policy decides to retry | next attempt timestamp, max attempts, reason |
| `RETRY_EXHAUSTED` | When retry budget is exhausted | policy, attempts made, needs-handling status |
| `MANUAL_REPLAY_REQUESTED` | When an operator requests resubmission | requester, reason, ticket ID or approval reference |
| `COMPENSATION_STARTED` / `COMPENSATION_COMPLETED` | When running a compensating action | compensation ID, original action, outcome |

The SQL schema example below is an application-owned design, not Spring Modulith's internal schema:

```sql
CREATE TABLE event_attempt_audit (
    audit_id          UUID PRIMARY KEY,
    idempotency_key   VARCHAR(240) NOT NULL UNIQUE,
    publication_key   VARCHAR(240) NOT NULL,
    event_id          UUID NOT NULL,
    listener_id       VARCHAR(200) NOT NULL,
    attempt_no        INTEGER,
    action            VARCHAR(40) NOT NULL,
    recorded_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    duration_ms       BIGINT,
    error_type        VARCHAR(300),
    error_code        VARCHAR(100),
    error_message     VARCHAR(1000),
    retry_at          TIMESTAMP WITH TIME ZONE,
    correlation_id    VARCHAR(200),
    causation_id      VARCHAR(200),
    trace_id          VARCHAR(100),
    worker_id         VARCHAR(150),
    compensation_id   UUID
);

CREATE INDEX idx_attempt_audit_publication_time
    ON event_attempt_audit (publication_key, recorded_at);

CREATE INDEX idx_attempt_audit_event_time
    ON event_attempt_audit (event_id, recorded_at);
```

`idempotency_key` prevents the same audit action from being recorded twice when an audit write call is retried. For instance, this key can be formed from `publication_key`, `attempt_no`, and `action`. If one action can legitimately produce multiple records, add a sequence number or unique identifier to the key.

You do not necessarily need to put the entire event payload into the audit table. Usually, identifiers, event type, and correlation keys are enough to look up the original data under proper access permissions. Storing payloads, stack traces, or raw error messages can expose personal data, tokens, payment details, or operational secrets.

## 3. Lifecycle of an attempt

An attempt can be described by the following flow:

```mermaid
flowchart TD
    A[Incomplete publication] --> B[Create ATTEMPT_STARTED]
    B --> C[Run listener in transaction]
    C --> D{Transaction committed?}
    D -->|Yes| E[Record ATTEMPT_SUCCEEDED]
    D -->|No| F[Record ATTEMPT_FAILED and classify error]
    F --> G{Retryable?}
    G -->|Yes| I[Schedule RETRY_SCHEDULED]
    I --> A
    G -->|No| J[Record RETRY_EXHAUSTED or needs intervention]
```

A key point is that **the listener returning normally** and **the business transaction committing** are not always the same instant. If the audit records success as soon as the method returns, yet the transaction subsequently rolls back, history will falsely report success. For transactional listeners, write `ATTEMPT_SUCCEEDED` inside the same business transaction or after commit confirmation.

An attempt having only `ATTEMPT_STARTED` with no outcome may indicate the process crashed, timed out, or transaction commit was never confirmed. Do not assume on your own whether it failed or succeeded. A reconciliation process can find attempts started too long ago, compare them with publication state and leases, and append an action such as `ATTEMPT_ABANDONED` or spawn the next attempt per recovery policy.

## 4. Coordinating with the Event Publication Registry

In Spring Modulith, you can declare listeners following the module model:

```java
@Component
public class InventoryEventListener {

    private final AuditedAttemptExecutor attempts;
    private final InventoryService inventory;

    public InventoryEventListener(
            AuditedAttemptExecutor attempts,
            InventoryService inventory) {
        this.attempts = attempts;
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        attempts.execute(
                EventDelivery.of(
                        event.eventId(),
                        "inventory.order-confirmed"
                ),
                () -> inventory.reserveFor(event.orderId())
        );
    }
}
```

`EventDelivery`, `AuditedAttemptExecutor`, and the audit ports in the example are application-defined abstractions. `@ApplicationModuleListener` declares a listener following Spring Modulith conventions; the registry tracks the corresponding publication. Whenever the listener actually executes, the executor creates a new attempt audit record for that publication.

The two data layers answer two different questions:

| Component | Question answered |
| --- | --- |
| Event Publication Registry | Has the listener completed the publication? Which publications remain unfinished and need recovery? |
| Application attempt audit | When did each execution happen, on which worker, how long did it take, what failed, and how were retries scheduled? |

When checking or recovering publications, use the public API of the Event Publication Registry and operational mechanisms supported by your Spring Modulith version. Do not update registry tables directly to force completion or delete failed publications. Nor does the audit table replace the registry: a mis-timed `ATTEMPT_SUCCEEDED` row cannot on its own make the registry complete a publication.

If a listener catches an exception and returns normally, the framework may view that invocation as completed even though business logic did not succeed. Therefore, when you want the registry to recognize a failure and retain the publication for recovery, write the audit record and propagate the error back to the listener invocation mechanism. Convert an error into a successful return only when the business domain explicitly decides that error is handled as a valid outcome.

## 5. Ensuring audits survive commits and rollbacks

Audits often reside in the same database as business data, but not every audit record should participate in the same transaction. Clearly decide which records must survive a rollback.

One viable organization is:

1. Write `ATTEMPT_STARTED` in an independent transaction and commit before running the listener. If the listener rolls back, the start trace remains.
2. Write `ATTEMPT_SUCCEEDED` inside the business transaction when all changes are ready to commit. If the transaction rolls back, the success record rolls back too.
3. When the listener fails, write `ATTEMPT_FAILED` in an independent transaction and rethrow the exception so the business transaction rolls back and the publication stays incomplete.
4. Write `RETRY_SCHEDULED` along with the retry decision, including `retry_at` and reason. If retry schedules are managed by a separate scheduler, the audit must link to that schedule record.

In Spring, independent audit operations can be implemented on a separate bean using `REQUIRES_NEW` propagation; the success write can join the current business transaction. Invoke through a Spring-managed bean so the transaction proxy takes effect. When using `REQUIRES_NEW`, account for connection pool sizing because the outer transaction may hold one connection while the audit transaction needs another.

The example below illustrates responsibility boundaries; repository methods and error classification are application implementation details:

```java
@Component
public class AuditedAttemptExecutor {

    private final AttemptAuditWriter audit;
    private final Clock clock;

    public AuditedAttemptExecutor(
            AttemptAuditWriter audit,
            Clock clock) {
        this.audit = audit;
        this.clock = clock;
    }

    public void execute(EventDelivery delivery, Runnable work) {
        AttemptHandle attempt = audit.startInNewTransaction(
                delivery,
                clock.instant()
        );

        Instant startedAt = attempt.startedAt();
        try {
            work.run();

            // Write inside the current listener transaction. The success record
            // commits only if the business transaction commits.
            audit.succeedInCurrentTransaction(
                    attempt,
                    Duration.between(startedAt, clock.instant())
            );
        } catch (RuntimeException exception) {
            // Write independently so the failure trace survives after the outer transaction rolls back.
            try {
                audit.failInNewTransaction(
                        attempt,
                        ErrorDescriptor.from(exception),
                        Duration.between(startedAt, clock.instant())
                );
            } catch (RuntimeException auditFailure) {
                // Keep the business exception as the primary error; the system must log/alert
                // auditFailure via a configured fallback channel.
                exception.addSuppressed(auditFailure);
            }
            throw exception;
        }
    }
}
```

This is an example of splitting transactions, not a built-in Spring Modulith API. `startInNewTransaction` and `failInNewTransaction` must reside on a separate transactional bean; `succeedInCurrentTransaction` participates in the listener transaction. If an error happens after the method returns but during commit, the attempt may be left with only `ATTEMPT_STARTED`; reconciliation processes must detect this case. For side effects outside the database, idempotency keys or outbox/inbox patterns are required because database transactions cannot automatically roll back HTTP calls or sent messages.

If the audit store is unavailable, define an explicit policy: whether to let the listener continue, keep the publication incomplete for retry, or fall back to secondary logging. Never silently drop audit failures and report business success when audit rules require complete history.

## 6. Classifying errors and scheduling retries

Not every error should be retried. The policy must distinguish transient errors, data/contract errors, and exhausted retry budgets.

| Error group | Examples | Handling approach |
| --- | --- | --- |
| Transient | Timeout, brief connection drop, broker or dependent service temporarily down | Record `ATTEMPT_FAILED`, compute backoff, and schedule retry. |
| Fixable after data repair | Payload missing required field, referenced business entity does not yet exist | Record error code, route to handling queue or request data fix; retry once conditions hold. |
| Permanent per contract | Unsupported event type, unreadable payload version | Record needs-intervention state; do not retry infinitely. |
| Retry budget exhausted | Reached attempt cap or exceeded maximum time | Record `RETRY_EXHAUSTED`, alert, and request operational decision. |

A retry policy typically includes maximum attempts, base backoff, maximum backoff, jitter, overall deadline, and retryable error groups. For instance, exponential backoff can grow wait intervals exponentially, yet must cap at a maximum and add jitter so multiple publications do not retry at the exact same instant.

Each scheduling action should record:

- the attempt that just failed and its error classification;
- `retry_at` computed from a consistent clock;
- name or version of the retry policy;
- attempts taken and maximum attempts;
- the component responsible for triggering the next attempt.

Designate a single owner for retries in each flow. If the listener, Spring Retry, scheduler, and registry resubmission all retry without coordination, actual executions can multiply unexpectedly. When multiple retry layers are unavoidable, add `retry_layer` to distinguish listener-level retries from HTTP client or message broker retries.

When a publication is resubmitted via the registry or another coordinator, the executor must assign the next `attempt_no`. Do not create a new event ID just to represent a retry; a new event ID makes it harder for consumers to recognize duplicate messages and breaks links to the original history.

## 7. Auditing compensating actions

Retry and compensation are two different types of actions. Retry re-executes the same work because the previous run did not reach the desired outcome. Compensation executes a new business action to reverse or offset an effect that already occurred.

For example, a listener reserved inventory stock, but the payment recording step failed. If the system decides to cancel the order and release reserved stock, releasing stock is compensation; it is not a second attempt of `OrderConfirmed`.

Each compensation should have its own identifier and link to the original event, publication, or action:

| Field | Meaning |
| --- | --- |
| `compensation_id` | Stable identifier of the compensation request. |
| `caused_by_event_id` | Event that led to the processing chain requiring compensation. |
| `original_attempt_no` | Attempt that produced the effect needing compensation. |
| `compensation_type` | Action name, e.g., `ReleaseInventoryReservation`. |
| `status` | `REQUESTED`, `STARTED`, `COMPLETED`, or `FAILED`. |
| `reason` | Business justification and decision to execute compensation. |

Record `COMPENSATION_STARTED`, `COMPENSATION_COMPLETED`, or `COMPENSATION_FAILED` as distinct actions. If compensation fails and requires retries, create attempts for that compensation itself, potentially using `compensation_id` as the publication key of the compensation flow. Never overwrite the original attempt as successful: history must show both the initial failure and the subsequent recovery.

Compensation must also be idempotent. If an inventory release command is delivered twice, the system must not release more stock than was reserved. Use idempotency keys, data constraints, or business state guards to protect the operation.

## 8. Querying and observing history

With a custom audit table, you can query a publication's timeline as follows:

```sql
SELECT recorded_at,
       attempt_no,
       action,
       duration_ms,
       error_type,
       error_code,
       retry_at,
       worker_id,
       compensation_id
FROM event_attempt_audit
WHERE publication_key = :publication_key
ORDER BY recorded_at, audit_id;
```

Queries looking for attempts started long ago without an outcome must match start actions with terminal actions by `publication_key` and `attempt_no`. Do not conclude a worker is still running solely from an old `ATTEMPT_STARTED` row; the worker may have crashed or its lease may have expired.

Useful metrics for dashboards and alerts:

- counts of publications pending, processing, failing, and retry-exhausted;
- attempt counts by listener, event type, error group, and retry layer;
- first-attempt success rate and post-retry success rate;
- latency from event creation to successful listener commit;
- age of the oldest incomplete publication;
- counts of pending, failed, or overdue compensations;
- counts of attempts missing terminal actions and failed audit writes.

Logs should share `event_id`, `publication_key`, `attempt_no`, `listener_id`, and `trace_id` to correlate with traces and logs from dependent services. Avoid using event ID or correlation ID as high-cardinality metric labels; those identifiers belong in log and trace lookups rather than metric labels.

## 9. Testing attempt auditing

Tests should verify both audit history and publication state, especially across transaction boundaries:

1. When the listener starts, the audit records `ATTEMPT_STARTED` with the right publication key and attempt number.
2. When business logic commits, the audit has `ATTEMPT_SUCCEEDED` and a valid duration.
3. When the listener throws an exception, `ATTEMPT_FAILED` persists after the business transaction rolls back.
4. When commit fails after the method returns, the audit leaves no false success record; the unfinished attempt is detected for reconciliation.
5. When the same publication is redelivered, `attempt_no` increments and `event_id` stays unchanged.
6. When the same audit action is submitted twice, `idempotency_key` prevents duplicate rows.
7. On permanent errors or exhausted retry budgets, no new retries are scheduled outside policy.
8. When a retry succeeds, history still retains earlier failed attempts.
9. When compensation runs, `compensation_id` links accurately to the original effect and carries its own status.
10. When the audit store is temporarily unavailable, listener behavior follows the chosen fallback policy and does not swallow the original exception.

Integration tests with a real transaction manager and database are valuable for verifying `REQUIRES_NEW`, rollbacks, and unique constraints. Spring Modulith listener tests must confirm publications are only marked completed when the listener succeeds under application configuration. Do not rely solely on mocks to conclude that transaction boundaries work properly.

## 10. Implementation checklist

- [ ] Distinguish event ID, publication key, listener ID, and attempt number.
- [ ] An event delivered to multiple listeners maintains independent attempt histories.
- [ ] Audits record append-only history with idempotency keys.
- [ ] Success records are confirmed only after the business transaction commits.
- [ ] Failure records survive rollbacks if audit rules require them.
- [ ] Listeners propagate errors back to the framework when a publication genuinely fails.
- [ ] Retries include error classification, backoff, jitter, deadlines, and attempt limits.
- [ ] Explicitly designate the retry owner and distinguish retry layers.
- [ ] Compensations have their own identifiers, statuses, and attempt histories.
- [ ] Reconcile abandoned attempts, alert on backlogs, and track latency metrics.
- [ ] Protect audit data, restrict access permissions, and enforce a retention policy.

Attempt auditing creates a reliable timeline for every application event delivery. By accurately linking events, publications, listeners, attempts, and compensations—and recording outcomes across transaction boundaries—operations teams can understand why a publication got stuck, which retries ran, and how far recovery actions have progressed. The Event Publication Registry continues managing Spring Modulith's publication delivery state, while application auditing supplies the historical detail needed to investigate and improve reliability.
