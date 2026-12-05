# Continuation Policies

When an application event is delivered to a listener, processing can fail for many reasons: a dependent service is temporarily unavailable, data is invalid, a programming bug occurs, or an external operation succeeded while the response was lost. How the application reacts determines whether the event will be retried, skipped, paused for investigation, or trigger a compensating business action.

**Continuation policies** define what happens after a failure and the conditions under which the event flow can proceed. A sound policy should be grounded in the error type and business semantics, enforce retry limits, preserve an audit trail of decisions, and guarantee retries do not produce duplicate effects. Never apply the exact same retry rule to every listener.

## 1. Decisions Available When Handling Errors

When a listener fails, an application typically chooses among these paths:

| Decision | When Appropriate | Expected Outcome |
|---|---|---|
| Retry | Transient error and the operation can safely re-run | Retry after a bounded wait interval |
| Skip / acknowledge | Event is no longer needed or business rules permit skipping | Continue flow and persist an audit record of the skipped event |
| Stop / pause | Error compromises correctness or a dependency causes a widespread outage | Pause processing to avoid worsening the situation |
| Quarantine / dead-letter | Event cannot be processed automatically or retry budget is exhausted | Isolate the event along with error details for investigation |
| Compensate | A business step already produced an effect requiring offset | Execute a counteracting business action |
| Reconcile | External operation outcome is unclear due to timeout or lost response | Verify state before retrying or compensating |

These decisions are not interchangeable. Retry addresses recoverable technical errors. Skip is a business decision permitting omission. Quarantine preserves work requiring human intervention. Compensation mutates business state via a counteracting action. Reconciliation clarifies the outcome when the system does not know whether the prior operation succeeded.

## 2. Classify Errors Before Deciding How to Proceed

Classify errors by recoverability and re-execution safety:

| Error Category | Examples | Usually Appropriate Policy |
|---|---|---|
| Transient error | Network timeout, connection reset, HTTP 503, database deadlock | Retry with backoff |
| Rate-limited | HTTP 429, throttling from an external service | Respect `Retry-After`, reduce concurrency, and retry |
| Prolonged dependency outage | Broker or database unavailable for an extended period | Pause/circuit breaker, alert, then recover in a controlled manner |
| Invalid data | Missing required field, unsupported enum, schema-invalid payload | Quarantine or dead-letter |
| Business error | State does not permit transition, entity already cancelled | Skip, wait for condition, or compensate per business rules |
| Programming bug | Unexpected null, violated invariant, mapping bug | Stop or quarantine; fix code before replaying |
| Unknown outcome | Request to external service timed out after it may have executed | Reconcile via idempotency key or status query |

Do not catch every exception and treat it as a transient error. A data error will not vanish by retrying dozens of times. Conversely, ignoring every exception so the listener always exits successfully can silently lose events.

Maintain explicit lists of retryable exceptions, quarantine exceptions, and stop exceptions. For unclassified errors, pick a safe default—typically leaving the publication incomplete or routing to investigation rather than silently acknowledging.

## 3. Policies Must Align with the Listener's Business Semantics

Two listeners may receive the same event yet carry different criticality. A listener updating a dashboard projection can tolerate minutes of delay. A listener issuing a shipping order or recording a payment may need to stop when the outcome is uncertain.

When defining a policy for a listener, answer:

- Must the event be processed, or can it be skipped?
- If processed late, is the business operation still valid?
- Can the listener re-run the same event without creating duplicate effects?
- Might the operation have succeeded in an external system despite the application seeing a timeout?
- Can the event be processed later without violating business ordering?
- Once retries are exhausted, who owns the follow-up?

For example, a search-index update event can be rebuilt from an authoritative source, so it can be quarantined and reprocessed. A payment-recording event must not be skipped merely because the listener failed; it requires retry or transaction-state reconciliation.

Never apply skip merely to shrink a backlog. Skipping must be a business decision with a clear rationale, scope, and audit trail.

## 4. Bounded Retries and Backoff

Retries only suit errors that can self-recover and operations that can safely execute again. Cap attempt counts, wait intervals, and the total duration an event may remain in retry status.

An exponential backoff schedule can use the formula:

d(n) = min(d_max, d_0 × m^(n - 1))

Where `n` is the failure count, `d0` is the initial delay, `m` is the multiplier, and `dmax` is the maximum delay.

Example with 2 seconds initial delay, multiplier 2, and a 5-minute cap:

| Failure Attempt | Base Delay |
|---:|---:|
| 1 | 2 seconds |
| 2 | 4 seconds |
| 3 | 8 seconds |
| 4 | 16 seconds |
| 5 | 32 seconds |
| 6 | 64 seconds |
| 7 onward | Max 300 seconds |

Jitter adds randomness to wait times so multiple instances do not retry in lockstep. When an external service returns `Retry-After`, the policy should respect that timing. Do not use `Thread.sleep` inside a listener to wait for retries, because it ties up threads and loses the schedule if the process stops.

Set both an attempt cap and a deadline. An event can burn through `max attempts` quickly under tight retries, or exceed its business time window before reaching max attempts. Once either limit is hit, move to quarantine or manual review.

## 5. Never Infinitely Retry Permanent Errors

An event with a schema-invalid payload will keep failing even if retried hundreds of times. This is a poison event. If that event sits at the head of a sequential processing stream, it can block subsequent events.

For unrecoverable errors:

1. Record the event ID, listener, error category, and source position.
2. Store the payload or a reference to the payload under security policy.
3. Move the event to quarantine or dead-letter storage.
4. Raise an alert and assign an owner.
5. Fix the data, schema, or logic.
6. Replay the event through a controlled workflow while preserving the original event ID.

Do not delete failed events to clean up a backlog. Retain enough information to investigate and justify any skip or reprocessing decision.

If a consumer needs to keep processing events after a poison event, explicitly verify ordering requirements. Skipping one event can invalidate subsequent events. For per-aggregate state streams, you may need to pause only that aggregate while other aggregates proceed.

## 6. Continue or Pause When Events Arrive Out of Order

Not every listener can process events independently. For example, a projection receiving state changes by aggregate version:

~~~text
Order version 10: CREATED
Order version 11: PAID
Order version 12: SHIPPED
~~~

If version 12 arrives before version 11, the handler can:

- Wait for the missing version if deltas must be applied one by one.
- Re-read the latest snapshot from the authoritative source if the event carries enough data to replace state.
- Park the event in a per-aggregate holding queue.
- Pause processing for that aggregate and alert if state cannot be determined.

Do not continuously retry event version 12 before version 11 arrives without limits or checking the source. That merely generates load and can mask a lost event.

If events are full snapshots, applying a newer version may be valid. If events are deltas, ensure prior versions were applied. Policies must clearly reflect the difference between snapshot events and delta events.

## 7. Exception Handling in Spring Modulith Listeners

For listeners managed by Spring Modulith, publications are tracked to know whether the listener succeeded. Example listener:

~~~java
@Component
class InvoiceProjectionListener {

    private final InvoiceProjectionService service;

    InvoiceProjectionListener(InvoiceProjectionService service) {
        this.service = service;
    }

    @ApplicationModuleListener
    void on(InvoiceIssued event) {
        service.apply(event);
    }
}
~~~

If the service fails and an exception propagates out of the listener, the corresponding publication can remain incomplete for the application to recover per policy. Exact behavior depends on transaction, listener, and Spring Modulith version configuration.

A common mistake is catching the exception and only logging it:

~~~java
@ApplicationModuleListener
void on(InvoiceIssued event) {
    try {
        service.apply(event);
    } catch (RuntimeException ex) {
        log.error("Cannot apply invoice event", ex);
    }
}
~~~

In this example, the listener exits normally after catching the exception. The publication tracker may treat the execution as successful even though business processing did not finish. If automatic retries are desired, let the exception propagate out or transition the event to an explicit, durably persisted error/quarantine state.

If the exception is classified as skippable under business rules, the listener may exit normally after recording the skip decision and full audit trail. Normal exit must mean the event was handled according to policy, not merely to avoid retries.

## 8. Role of the Event Publication Registry

The Spring Modulith Event Publication Registry tracks event publications to listeners. The registry helps the application know whether publications are completed or still incomplete and supports recovering incomplete publications.

The registry does not decide on its own how many times each error type should retry, when to skip, or when compensation is needed. The application needs its own policy to classify errors and orchestrate recovery.

A processing flow might look like:

~~~text
Application event
       |
       v
Publication recorded
       |
       v
Listener processes event
       |
       +---- success ----------------> publication completed
       |
       +---- retryable failure ------> keep incomplete / schedule retry
       |
       +---- permanent failure -----> quarantine / manual review
       |
       +---- business skip ----------> record skip decision / complete
~~~

You can use Spring Modulith's incomplete-publication management API, such as the **IncompleteEventPublications** abstraction, to query or resubmit old incomplete publications. A successful resubmit call only means redelivery was requested; with asynchronous listeners, do not treat it as proof that business work completed.

When per-attempt policies are needed, the application should also store retry state such as failure count, next attempt timestamp, error category, and quarantine state. The registry holds publication state; a retry coordinator decides which publications are eligible for resubmission right now.

The registry requires appropriate persistence if the application must recover publications across restarts. It is not a full event store and does not replace business history storage.

## 9. Decoupling Retry Policy from Listeners

Listeners should focus on business logic. Retry policies, backoff, limits, and quarantine should be orchestrated in a separate layer so they can be applied consistently and tested independently.

A retry-state structure can store:

| Field | Meaning |
|---|---|
| `publication_id` | Identifier of the tracked publication |
| `listener_id` | Listener to execute |
| `failed_attempts` | Count of recorded failures |
| `next_attempt_at` | Earliest eligible retry time |
| `last_error_type` | Latest error category |
| `last_error_message` | Summarized error details |
| `state` | `PENDING`, `EXHAUSTED`, `QUARANTINED`, or `MANUAL_REVIEW` |
| `lease_until` | Expiration of a worker's processing lease |

A retry coordinator periodically selects due publications, claims them via lease or lock, re-checks registry status, and classifies the error. If still retryable, the coordinator resubmits. Once budget is exhausted, it transitions to quarantine/manual review and alerts.

Never mark a publication complete merely because the coordinator called resubmit. The registry must still record the actual outcome from the listener. If the process stops after claiming but before resubmitting, the lease expires so another worker can pick it up.

## 10. Controlled Skipping

Skipping is the decision not to re-run an event and to let the flow continue. It is safe only when the business confirms the event is no longer needed or its effect was achieved another way.

Valid skip scenarios include:

- The event is an update older than the current version and policy permits ignoring it.
- The consumer received an event outside the scope it cares about.
- An event was superseded by a newer snapshot that has already been applied.
- Business rules confirm the action is no longer valid and the final outcome is already recorded.

Before skipping, verify the event does not carry unexecuted side effects. Record event ID, listener, reason, deciding person or policy, and timestamp. For critical events such as payments, inventory, or permissions, skipping requires an explicit approval or reconciliation workflow.

Do not use skip to bypass technical errors simply because retries are enlarging a backlog. Fix the dependency, rate-limit traffic, or move events to quarantine to preserve recoverability.

## 11. Quarantine, Dead-Letter, and Replay

Quarantine holds events that cannot be processed automatically for investigation. A quarantine record should include:

- Event ID and publication ID.
- Event name, listener, and module.
- Payload or a safe payload reference.
- Error category and summarized error details.
- Attempt count and timestamp of the latest failure.
- Correlation ID, trace ID, and source position if available.
- Resolution status, owner, and final decision.

For Kafka consumers, a dead-letter topic can retain failed records along with source topic/partition/offset, key, and necessary headers. For internal Spring Modulith listeners, a quarantine table or dedicated error-management workflow can be used. Do not confuse dead-letter topics with the Event Publication Registry; they track different parts of the processing flow.

Replays must preserve the original event ID so consumers can deduplicate redeliveries. Record which user or job requested the replay, the reason, timestamp, and handler version used. If a payload must be corrected, do not silently overwrite the original event's contents; save an audited correction or emit a new business event.

## 12. Compensation and Reconciliation

Retry is not the answer to every failure. If one business step produced an effect in an external system while the next step failed, compensation may be needed.

For instance, an order workflow reserved a slot successfully but failed to complete payment. After verifying payment did not succeed, the business can issue a command to release the reservation. This is a compensating action, not a retry of the reservation event.

When a request to an external service times out, it is unknown whether the operation succeeded. Before retrying or compensating, reconcile using the idempotency key, transaction reference, or a status query against the target system. If the operation already succeeded, retrying can duplicate effects; compensating can undo a valid transaction.

Each compensation needs its own event or command, idempotency, status, and audit trail. Never run compensation automatically just because retries ran out; business rules must dictate which actions are permitted.

## 13. For Kafka Consumers: Continuation and Offset Commits

Kafka adds an offset decision. If a consumer commits an offset before business processing finishes, the record can be lost from the pipeline after a restart. If processing completes before committing the offset, the record may be redelivered.

Consumers typically choose at-least-once delivery and protect side effects with idempotency. Only commit the offset after the record has been successfully processed or transferred to a durable error sink per policy.

When routing to a dead-letter topic, ensure the record has been written to the DLT before committing the original record's offset. If writing to the DLT fails, do not commit as though the failure were safely persisted.

When using retry topics, understand that moving records to a retry topic can alter observed ordering. If per-aggregate ordering is mandatory, design keys, partitions, and per-partition/aggregate pausing accordingly.

## 14. Configuring Policies per Listener or Event Type

An application can declare policies per listener or event type instead of using one global value. Example application-defined configuration:

~~~yaml
app:
  events:
    error-handling:
      policies:
        invoice-projection:
          max-attempts: 8
          initial-delay: 2s
          max-delay: 5m
          action-on-exhausted: QUARANTINE
        search-index:
          max-attempts: 5
          initial-delay: 1s
          max-delay: 1m
          action-on-exhausted: REBUILD
~~~

The property names in this example are custom application configuration, not default properties automatically provided by Spring Modulith. Validate configuration at startup: `max-attempts` must be positive, `max-delay` must not be less than `initial-delay`, `action-on-exhausted` must belong to the supported list, and every critical listener must have an explicit policy.

A default policy may exist, provided the behavior for undeclared listeners is documented clearly. For events with critical side effects, the default should favor retaining and alerting over silent skipping.

## 15. Observability and Alerting

A policy only works operationally when its decisions and outcomes are visible. Track:

| Metric | Meaning |
|---|---|
| Listener failure count | Listener failures by event type and listener |
| Retry attempts | Number of retry executions |
| Retry success rate | Percentage of events succeeding after retry |
| Incomplete publication count | Volume of incomplete publications |
| Oldest incomplete age | Longest-waiting publication |
| Quarantine/DLT count | Events needing investigation or intervention |
| Skipped event count | Events skipped under policy |
| Compensation count | Triggered compensating actions |
| Processing latency | Time from event emission to completion |

Logs should include event ID, publication ID, listener ID, attempt, error category, next attempt time, policy action, and correlation ID. Never log credentials, tokens, or sensitive payloads.

Alerts should be based on publication age, backlog trends, error rates, and quarantined event counts. A single timeout may self-recover; multiple events failing against the same dependency or publications breaching SLA require investigation.

## 16. Testing Continuation Policies

Tests should verify both policy decisions and final outcomes:

1. Transient errors are retried with backoff without exceeding `max-attempts`.
2. Permanent errors go to quarantine instead of retrying infinitely.
3. Unclassified errors follow the safe default.
4. Listeners do not swallow exceptions when publications need to remain incomplete.
5. Skips write audit records and occur only in permitted cases.
6. Resubmitted publications are not marked complete before the listener succeeds.
7. Process restarts do not lose retry state or quarantine records.
8. Duplicate events do not create duplicate side effects.
9. Out-of-order events are parked, skipped, or processed per the chosen version policy.
10. DLT offsets are committed only after error records are durably persisted.
11. Timeouts with unknown outcomes trigger reconciliation before retry or compensation.
12. Compensations are idempotent and do not execute twice for the same business decision.

Use a fake clock to test retry schedules without waiting in real time. With Spring Modulith, integration tests should assert publication status after both succeeding and failing listeners. With Kafka, verify offsets and DLT behavior using an appropriate broker test.

## 17. Pre-Production Policy Checklist

Before enabling automated error handling in production, confirm:

- Each listener has explicit policies for retry, skip, stop, and quarantine.
- Errors are classified by recoverability and business semantics.
- Retries have `max-attempts`, deadlines, backoff, jitter, and concurrency limits.
- Listeners can safely re-run or enforce idempotency.
- Exceptions are not swallowed when publications need to stay incomplete.
- Event Publication Registry has proper persistence and a resubmission workflow.
- Skips and compensations have audit trails and explicit business conditions.
- Poison events have quarantine storage and a replay workflow.
- Kafka offsets commit only after processing or durable error persistence.
- Metrics, alerts, dashboards, and owners exist for stuck events.
- Tests cover restarts, duplicates, out-of-order delivery, timeouts, and sustained outages.

Continuation policies help a system respond consistently when listeners fail. When errors are classified properly, retries are bounded, skips and compensations are audited, publications are tracked, and unprocessable events are safely quarantined, Spring Modulith modules can keep communicating while safeguarding business correctness.
