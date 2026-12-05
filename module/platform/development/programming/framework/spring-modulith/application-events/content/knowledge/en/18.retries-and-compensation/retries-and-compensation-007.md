# Marking permanent failures

## Objectives

When a Spring Modulith module handles an application event, the listener may encounter transient errors or errors that cannot self-heal via retries. If every error is retried infinitely, an event with bad data or a business rule violation can continuously occupy resources, generate noisy logs, and obscure normal events waiting to be processed.

**Marking permanent failures** is the decision to place an event delivery into a terminal state requiring intervention, after the system has classified the error and applied its retry policy. The failure record must still be persisted for investigation, controlled replay, or executing compensating actions.

After this lesson, you can:

- Distinguish transient errors, non-retryable errors, and errors lacking enough information to classify.
- Design terminal/quarantine states for publications or event deliveries.
- Coordinate business state with the Spring Modulith Event Publication Registry.
- Prevent automatic retries of a quarantined event while preserving controlled replay capability.
- Distinguish retry from compensation and test error-handling branches.

## 1. Why is a permanent-failure state needed?

Suppose the Order module emits `OrderPlaced` and the Inventory module receives it to reserve stock. The listener may fail because the Inventory database temporarily loses connectivity. This is a self-healing error: waiting a while and retrying can succeed.

Another scenario is a payload containing a non-existent product SKU, an unsupported schema version, or data violating a business rule. If the listener repeats the same operation with no change to input or configuration, it will likely keep failing. Infinite retries will not make invalid data valid.

An event-delivery policy must answer three questions:

1. Is the error likely to resolve on retry, or does it require changes to data, code, or a business decision?
2. When does the system halt automatic retries and move the event into quarantine?
3. Who can decide to fix data, replay, or compensate, and where is that decision recorded?

Do not treat every error after a number of attempts as permanent in the business sense. Exhausting the retry budget only means the system stops trying automatically and needs review. For instance, a broker disconnected for several hours is still a recoverable infrastructure error, even though the event exceeded its retry threshold. Therefore, the terminal state must clearly record the reason: non-retryable error, processing deadline exceeded, retry budget exhausted, or awaiting operator decision.

## 2. Classifying errors before deciding

Classification should rely on error type, context, and recoverability. Do not rely solely on generic exception names like `RuntimeException` or `DataAccessException`.

| Error group | Examples | Appropriate action |
| --- | --- | --- |
| Transient | Timeout, brief database/broker disconnection, HTTP 503, retryable deadlock. | Retry with backoff and jitter. |
| Non-retryable with the same input | Malformed payload, missing required field, unsupported event version, invalid reference ID. | Quarantine to fix data, upgrade consumer, or handle manually. |
| Business rejection | Order already canceled, current state disallows reservation, customer ineligible. | Record business outcome; emit result event or start compensation workflow if needed. |
| Unclassified | Uncategorized error, new code bug, or unexpected failure. | Retry with a limit, retain full trace, and route to review once budget is exhausted. |

A business rejection is not necessarily a technical failure. If the listener followed the contract properly and determined the request cannot be accepted, that can be a valid business outcome. Model this outcome explicitly rather than turning every rejection into an exception for the system to retry.

A classification policy should be stable and testable. You can use dedicated exception types like `TransientEventException`, `NonRetryableEventException`, and `BusinessRejectionException`, or return a result carrying an explicit error code. Avoid assuming all 4xx errors are permanent or all 5xx errors are transient; their meaning depends on the target system's contract.

## 3. Lifecycle of an event

A simple state model helps distinguish normal processing, retries, and quarantine:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING
    PROCESSING --> COMPLETED: Processing succeeded
    PROCESSING --> RETRY_WAIT: Transient error
    RETRY_WAIT --> PROCESSING: Due and budget remaining
    PROCESSING --> QUARANTINED: Non-retryable error
    RETRY_WAIT --> QUARANTINED: Budget or deadline exhausted
    QUARANTINED --> REPLAY_REQUESTED: Cause fixed and approved
    REPLAY_REQUESTED --> PROCESSING
    QUARANTINED --> COMPENSATION_PENDING: Business compensation needed
    COMPENSATION_PENDING --> COMPENSATED: Compensation succeeded
    COMPENSATION_PENDING --> COMPENSATION_FAILED: Compensation failed
```

Meaning of states:

- `PENDING`: the event has been recorded and is waiting for a listener or worker to process it.
- `PROCESSING`: a worker is processing the event; if there is a claim/lease, the state must be tied to an ownership expiration.
- `RETRY_WAIT`: the previous run failed due to a recoverable error; the event has a scheduled next retry time.
- `COMPLETED`: the listener has fulfilled its assigned responsibility.
- `QUARANTINED`: the system stopped automatic retries; the event and cause are persisted for review.
- `REPLAY_REQUESTED`: reprocessing has been requested after fixing the root cause and verifying prior side effects.
- `COMPENSATION_PENDING`, `COMPENSATED`, `COMPENSATION_FAILED`: track business compensation actions.

This is an application-level state model. An implementation may use fewer states or separate publication state, quarantine state, and compensation state into distinct tables. The key is never using a single status value to represent multiple different meanings.

## 4. Recording failure traces and terminal decisions

A quarantine record should answer: which event failed, which listener handled it, what the error was, how many attempts ran, why automatic retries stopped, and who decided the next step. Conceptual schema example:

```sql
CREATE TABLE event_failure (
    id                  UUID PRIMARY KEY,
    event_id            UUID NOT NULL,
    listener_id         VARCHAR(200) NOT NULL,
    event_type          VARCHAR(200) NOT NULL,
    failure_status      VARCHAR(30) NOT NULL,
    failure_category    VARCHAR(40) NOT NULL,
    error_code          VARCHAR(120),
    error_message       TEXT,
    attempts            INTEGER NOT NULL,
    first_failed_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    last_failed_at      TIMESTAMP WITH TIME ZONE NOT NULL,
    quarantined_at      TIMESTAMP WITH TIME ZONE,
    resolution          VARCHAR(40),
    resolved_by         VARCHAR(160),
    resolved_at         TIMESTAMP WITH TIME ZONE,
    resolution_note     TEXT,
    UNIQUE (event_id, listener_id)
);
```

An actual schema may store payloads in a separate table or reference the stored publication/outbox record. If storing payloads directly, cap size, protect sensitive data, and set a retention policy. `error_message` should be sanitized so it contains no tokens, passwords, or unnecessary personal data.

Key fields:

| Field | Meaning |
| --- | --- |
| `event_id`, `listener_id` | Identifies the event and specific consumer; one event may be processed independently by multiple listeners. |
| `failure_status` | Status such as `QUARANTINED`, `REPLAY_REQUESTED`, or compensation states. |
| `failure_category`, `error_code` | Cause classification for filtering and reporting. |
| `attempts` | Total executions or retries performed under a consistent definition. |
| `first_failed_at`, `last_failed_at` | Timestamps of the first and latest failures. |
| `quarantined_at` | Timestamp when the system decided to halt automatic retries. |
| `resolution`, `resolved_by`, `resolved_at` | Final resolution approach and the person/process that made the decision. |

A unique constraint on `(event_id, listener_id)` lets you update the same failure record instead of creating scattered rows per retry. If full per-attempt history is required, add an `event_failure_attempt` table with one row per attempt; do not overwrite and lose old traces.

### When should a failure be marked permanent?

Transition to `QUARANTINED` when encountering an error clearly identified as non-retryable with the same payload, or when an event exceeds its configured attempt count or deadline. The decision must record:

- Classification code and specific cause.
- Attempt count, last failure timestamp, and applied policy.
- Consumer/schema version and relevant listener if applicable.
- Correlation identifiers such as `event_id`, `correlation_id`, `aggregate_id`.
- Next handling direction: data fix, consumer upgrade, replay, approved discard, or compensation.

For unclassified errors, transition to a needs-review state after exhausting the retry budget rather than labeling them `NON_RETRYABLE` without evidence. Stopping automatic execution is an operational decision; the underlying cause may still be an infrastructure fault.

## 5. Integrating with the Spring Modulith Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications of application events to framework-managed listeners. The registry stores publication records and listener completion; incomplete listener publications can be located and resubmitted per the configured mechanism.

The key distinction is between **listener publication status** and **business processing status**. The registry tells you whether the listener finished its handler call or the publication remains incomplete. It does not by itself replace your domain's full error classification, quarantine reason, replay approval, or compensation state model.

Example listener classifying errors:

```java
@Component
class InventoryOnOrderPlaced {

    private final InventoryProcessor processor;
    private final EventFailureRecorder failures;

    InventoryOnOrderPlaced(
            InventoryProcessor processor,
            EventFailureRecorder failures) {
        this.processor = processor;
        this.failures = failures;
    }

    @ApplicationModuleListener
    void reserveItems(OrderPlaced event) {
        try {
            processor.reserve(event);
        } catch (NonRetryableEventException exception) {
            // Return only after the quarantine record is durably persisted.
            failures.quarantine(event, "inventory-reservation", exception);
        }
        // Transient or unclassified errors continue to be thrown.
    }
}
```

```java
@Service
class EventFailureRecorder {

    private final EventFailureRepository repository;

    EventFailureRecorder(EventFailureRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void quarantine(
            OrderPlaced event,
            String listenerId,
            NonRetryableEventException exception) {
        repository.upsertQuarantined(
                event.eventId(),
                listenerId,
                "OrderPlaced",
                "NON_RETRYABLE",
                exception.getCode(),
                exception.getMessage());
    }
}
```

The example illustrates one strategy: the listener catches an error identified as non-retryable, writes a durable quarantine record, and then completes cleanly to hand off responsibility to the failure-handling workflow. Once the listener returns normally, the registry can mark the publication completed. At this point, the quarantine record must still hold its own business failure status; never interpret publication completion as business success.

For transient or unclassified errors, the listener should let the exception propagate so the publication/retry mechanism recognizes the run did not finish. If writing the quarantine record fails, the storage exception must also propagate; never swallow exceptions and allow the publication to be considered handed off.

If the application chooses to keep the publication incomplete in the registry while awaiting handling, ensure the resubmission mechanism does not repeatedly invoke a quarantined event. You can apply resubmission filters, a dedicated retry schedule, or an orchestration workflow driven by failure records. Specific APIs and configurations depend on the Spring Modulith version; use the API matching the project version when implementing.

### Do not mark completion to hide errors

Mark a listener completed only after it has finished its responsibility, including durable handoff to quarantine if that is the designed policy. Never update status to success simply to remove an event from the incomplete list. Without a durable failure record, the system loses the ability to explain why the event was not processed.

The Event Publication Registry should be configured with an appropriate durable store when recovery across restarts is required. Monitor incomplete publications, publication age, and resubmissions. Do not assume all listeners share the same retry policy; listeners handling different business domains may need different budgets and resolutions.

## 6. Bounded retries before quarantine

Retries suit errors capable of self-recovery. A common policy is exponential backoff with jitter:

\[
  delay_n = \min(delay_{max}, delay_{base} \times 2^{n-1}) + jitter
\]

For example, the system retries after around 2 seconds, 4 seconds, 8 seconds, scaling up to a 5-minute cap. Actual numbers should reflect dependency latency and business SLOs. Jitter prevents many workers from retrying in unison after the same incident.

The policy should bound at least one of the following:

- Maximum number of attempts.
- Total elapsed time since the first failure.
- Business deadline after which the event is no longer valuable to process.
- Consecutive failure threshold or dependency circuit breaker.

When the limit is reached, move the event to quarantine with a reason like `RETRY_EXHAUSTED` or `DEADLINE_EXCEEDED`. These reasons differ from `NON_RETRYABLE_INPUT`: the event may still be valid, but the dependency did not recover in time. Operators can decide to replay once the system stabilizes.

Do not nest retries uncontrollably. If an HTTP client retries 3 times, the listener retries 5 times, and a job scheduler retries 5 times, a single event can generate far more requests than intended. Designate one layer as primary owner of the retry budget and account for total calls across layers.

## 7. Replaying after quarantine

Replay is a request to reprocess a quarantined event. Replay only after the root cause is fixed—for instance, reference data corrected, consumer upgraded to support a new schema version, or dependency restored.

A controlled replay workflow:

1. Locate the event by `event_id`, listener, error type, and quarantine timestamp.
2. Inspect the original payload, attempt history, and side effects that occurred before failing.
3. Confirm the root cause is fixed and which consumer version will process the replay.
4. Record the requester, reason, timestamp, and replay scope.
5. Transition status to `REPLAY_REQUESTED`, then enqueue for processing under a defined retry policy.
6. Track the result and maintain the link to the original failure record.

Do not generate a new `event_id` merely to replay the same event; keeping the original ID lets idempotent consumers detect duplicate deliveries. If the business actually creates a brand-new action after fixing data, publish a new event with a new ID and link it to the original event via correlation/causation IDs.

Replay does not mean erasing failure history. Retain replay counts, approver, handling notes, and outcomes. If the event already executed partial side effects before failing, verify real-world state before re-running to avoid charging money, reserving stock, or sending notifications twice.

## 8. When is compensation needed?

Retry tries to complete the original action. Compensation is a new business action designed to bring the system to an acceptable state when a multi-step workflow has partially executed and cannot proceed as planned.

Order placement example:

- Payment was successfully captured.
- The Inventory module cannot reserve stock because the product is out of stock.
- Retrying stock reservation cannot solve an out-of-stock condition.
- Business rules decide to cancel the order and refund payment.

In this situation, issuing a refund is compensation. Do not merely flip the original event to `COMPLETED` or delete it from the registry to close the workflow. Emit a compensating command/event with its own identifier, track execution state, and ensure the refund operation is idempotent.

```mermaid
sequenceDiagram
    participant O as Order module
    participant P as Payment module
    participant I as Inventory module
    participant R as Failure handler

    O->>P: ChargePayment
    P-->>O: PaymentCharged
    O->>I: ReserveItems
    I-->>R: Permanent failure: OUT_OF_STOCK
    R->>O: RequestOrderCancellation
    O->>P: RefundPayment
    P-->>O: PaymentRefunded
    O->>O: Mark order as CANCELLED
```

Compensation needs the following traits:

- Its own event/command, its own ID, and a link to the original workflow or event.
- Idempotency so retries never issue refunds or release resources multiple times.
- Dedicated states such as `COMPENSATION_PENDING`, `COMPENSATED`, `COMPENSATION_FAILED`.
- Dedicated timeout, retry, and quarantine handling; compensation can also fail.
- Business-defined semantics; not every listener failure has a valid compensating action.

It is not always possible to undo a side effect. An email already sent cannot be unsent; a notification may require sending a correction. Hence, compensation may be a new action restoring business state or communicating the outcome, rather than a technical inverse of the prior operation.

## 9. Observability and operational procedures

Quarantine status is only useful when operations teams can detect and resolve it. Monitor:

- Number of events in `QUARANTINED`, grouped by event type, listener, error code, and failure category.
- Age of the oldest quarantined event and mean time from quarantine to resolution.
- Rates of non-retryable errors, retry-budget exhaustion, and unclassified errors.
- Replay count, replay success rate, and count of events re-quarantined.
- Pending and failed compensations, and compensation completion time.
- Incomplete publications in the Event Publication Registry and age of the oldest publication.

Logs and traces should carry `event_id`, `listener_id`, `aggregate_id`, `correlation_id`, `causation_id`, `attempt`, and `failure_category`. Do not log full payloads or credentials. On dashboards, allow querying by event ID and viewing attempt history alongside resolution decisions.

Operational procedures must specify owning persons/teams per event type, response SLAs, replay approval criteria, and triggers for moving to compensation. Actions to replay or discard events should require a reason and be audited. Access permissions must be restricted because replay can trigger real side effects.

## 10. Testing permanent-failure policies

Tests must prove both technical behavior and business state. Cases to include:

| Scenario | Outcome to verify |
| --- | --- |
| Transient error, later attempt succeeds | Event completes; retry uses backoff. |
| Non-retryable error | Failure record is saved; event moves to quarantine per policy; no further automatic retries. |
| Unclassified error | Bounded retries run; upon budget exhaustion, transitions to needs-review with proper cause. |
| Quarantine persistence fails | Listener is not treated as handed off successfully; error propagates so publication remains recoverable. |
| Listener writes quarantine successfully | Registry can mark listener completed; failure record still reflects business failure. |
| Replay after root cause fixed | Original event is reprocessed in controlled manner; replay history is saved. |
| Duplicate replay delivered | Idempotency prevents repeated side effects. |
| Compensation fails | Compensation state remains tracked with dedicated retry/quarantine. |
| Multiple workers process same failure record | Claiming or optimistic locking prevents concurrent replay/compensation decisions. |

Example test for a listener encountering a non-retryable error:

```java
@Test
void quarantinesNonRetryableEvent() {
    given(processor.reserve(orderPlaced))
            .willThrow(new NonRetryableEventException(
                    "UNKNOWN_PRODUCT", "Product reference is invalid"));

    listener.reserveItems(orderPlaced);

    verify(failureRecorder).quarantine(
            orderPlaced,
            "inventory-reservation",
            any(NonRetryableEventException.class));
}
```

In integration tests, verify that the failure record commits durably before the publication is marked completed. Also test the quarantine-write failure branch to confirm exceptions are not swallowed. When using transactional tests, note that default test transaction rollback can alter commit timing and post-commit listener behavior.

With Spring Modulith, inspect the publication registry across succeeding listener, throwing listener, and quarantine-handoff listener branches. Also test resubmission under real configuration to ensure quarantined events are not unintentionally re-sent by a general retry job.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Retrying every exception infinitely | One bad event ties up resources and floods logs. | Classify errors, cap retries, and use quarantine. |
| Treating exhausted retries as permanent data errors | Hides recoverable infrastructure outages. | Record accurate reasons like `RETRY_EXHAUSTED`; allow review/replay. |
| Catching and ignoring exceptions | Registry may assume listener completed with no error trace left. | Persist durable failure records or let exceptions propagate. |
| Marking publications completed to clear error lists | Loses ability to distinguish completed listeners from business failures. | Separate publication status from business failure status. |
| Replaying before fixing root cause | Event fails repeatedly and creates unnecessary load. | Verify remediation conditions before replaying. |
| Non-idempotent compensation | May refund or release resources multiple times. | Use stable IDs, inbox/outbox, and separate compensation state. |
| Deleting payloads/history on quarantine | Cannot investigate or replay safely. | Configure controlled retention and protect data. |

## 12. Adoption workflow

When implementing permanent-failure marking for a listener in Spring Modulith:

1. Identify the event, listener, and side effects the listener is responsible for.
2. Classify transient errors, non-retryable errors, business rejections, and unclassified errors.
3. Set retry budgets, backoff, deadlines, and quarantine transition conditions.
4. Design failure records to capture event/listener, cause, attempts, and resolution history.
5. Choose how to coordinate with the Event Publication Registry: keep publications incomplete for retry/resubmission, or complete the listener after durable handoff to quarantine.
6. Ensure resubmission does not reprocess quarantined events outside defined policy.
7. Design replay workflows after fixing root causes, and compensation when the business must partially roll back.
8. Test failures at every transaction boundary, duplicates, replays, and compensation; set up dashboards, alerts, and audits.

Marking permanent failures enables the system to stop repeating an operation that can no longer succeed on its own, while preserving complete information for humans or controlled workflows to decide the next step. When publication status, failure status, and compensation status are kept distinct, modules can communicate through application events while maintaining observability and recoverability when event processing fails.
