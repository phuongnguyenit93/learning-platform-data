# Saga Timeouts

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable Spring Modulith modules to communicate through business events, reducing direct coupling and protecting business boundaries. A saga coordinates a workflow across multiple modules and independent transactions; between steps, the process manager may have to wait for an internal module or an external system to respond. If the response does not arrive on time, the workflow must detect the excessive wait and choose the next action.

A **saga timeout** is the mechanism for determining that a step or an entire workflow has exceeded its allowed time limit. Timeouts help the process manager detect stalled sagas, retry when appropriate, reconcile ambiguous outcomes, or initiate compensation. A timeout is a signal about elapsed wait time; it does not by itself prove that the operation failed on the receiving system.

## 1. Timeouts in a Distributed Workflow

Suppose an order saga executes these steps:

1. Order creates the order and asks Inventory to reserve stock.
2. Inventory responds with `InventoryReserved`.
3. Order asks Payment to capture funds.
4. Payment responds with `PaymentCaptured` or `PaymentFailed`.
5. Order updates its final state.

If Inventory does not respond within 30 seconds, the process manager must decide whether to retry the reservation request, query the reservation status, or fail the step. If Payment does not respond within 2 minutes, the system must check the transaction before issuing another charge command or compensating.

Each step has different characteristics and wait tolerances. Never set a single blanket timeout for the entire saga when dependencies have different SLAs.

| Timeout type | Meaning | Example |
| --- | --- | --- |
| Step timeout | A step did not receive an outcome within its step deadline. | Waiting on `InventoryReserved` for more than 30 seconds. |
| Request timeout | A single call or request dispatch did not receive a timely response. | HTTP call to the payment gateway times out at 5 seconds. |
| Business deadline | Final point by which the entire workflow must reach a business outcome. | Order must be confirmed within 15 minutes. |
| Inactivity timeout | The saga has made no progress over an interval. | No new events for 10 minutes. |
| Retry delay | Wait interval before the next attempt. | Retry after 20 seconds. |

A request timeout is usually shorter than a step timeout because a step may encompass multiple attempts. A business deadline can span multiple steps and does not necessarily equal the sum of request timeouts.

## 2. Deadlines and Timeouts Are Not the Same

A **deadline** is the absolute point in time by which a step or saga must produce an outcome. A **timeout duration** is the wait interval measured from a defined start point. For example, the reservation step starts at 10:00:00 and has a 30-second timeout; the step's deadline is 10:00:30.

Store deadlines as UTC timestamps, such as `Instant`, so they can be compared across instances and after application restarts. Avoid storing deadlines as local date-time strings without a time zone.

A step record may contain:

| Field | Purpose |
| --- | --- |
| `startedAt` | Timestamp when the step began awaiting an outcome. |
| `deadlineAt` | Timestamp when the step is considered overdue if no valid outcome has arrived. |
| `timeoutPolicy` | Policy applied upon expiration, e.g., retry, reconcile, or compensate. |
| `attempt` | Current execution attempt of the step. |
| `timerGeneration` | Timer version to identify stale timeout events. |
| `status` | `REQUESTED`, `WAITING`, `SUCCEEDED`, `FAILED`, `TIMED_OUT`, or `UNKNOWN`. |
| `completedAt` | Timestamp when a valid terminal outcome was received. |

Do not recalculate deadlines from the application startup time. If a saga was created at 10:00 with a deadline of 10:05, a restart at 10:04 must not automatically push the deadline out to 10:09.

## 3. Choosing Timeouts Based on Business Policy

Timeouts must reflect dependency SLAs and the consequences of waiting too long. Values that are too short trigger unnecessary retries and compensations; values that are too long hold resources and business commitments hostage.

When choosing timeouts, consider:

- Normal processing time and variance of the dependency.
- Expected retry count and backoff intervals.
- Business time limits acceptable to users or partners.
- Time required to execute compensation.
- Ability to query transaction status when a response is lost.
- Resource, inventory, or reservation hold limits of the participating module.

Illustrative examples:

| Step | Per-attempt timeout | Max attempts | Action upon expiration |
| --- | --- | --- | --- |
| Reserve inventory | 10 seconds | 3 | Check reservation; if absent then retry, if uncertain then investigate. |
| Charge payment | 8 seconds | Per gateway policy | Query transaction via idempotency key before deciding how to proceed. |
| Confirm shipment | 60 seconds | 2 | Transition to `REQUIRES_ATTENTION` if partner status is unknown. |

These numbers are examples only. Actual values must be decided from service contracts and business requirements, not copied directly from this table.

## 4. A Timeout Does Not Equal Failure

This is the most important rule when designing saga timeouts. A timeout only tells you that the process manager did not receive an outcome before the deadline. It does not prove that the target system failed to perform the action.

For example, Payment succeeded in charging the customer, but the response was lost on the network. The process manager times out and detects `PaymentTimedOut`. If it immediately sends a new charge command with a different key, the customer may be charged twice. If it immediately marks payment failed and releases inventory, the system may end up with funds collected for a cancelled order.

Therefore, a step's outcome may require these states:

| State | Meaning |
| --- | --- |
| `WAITING` | Request sent and awaiting outcome. |
| `SUCCEEDED` | Valid success confirmation received. |
| `FAILED` | Clear failure confirmation received per contract. |
| `TIMED_OUT` | Deadline passed without confirmed business outcome. |
| `UNKNOWN` | Reconciliation attempted, but unclear whether target system executed the action. |
| `REQUIRES_ATTENTION` | Cannot resolve safely automatically; requires human or reconciliation workflow. |

When a payment step times out, query status using `paymentTransactionId` or the idempotency key. If the provider confirms funds were captured, proceed along the success branch. If it confirms no charge occurred, you can retry with the same key or switch to compensation per policy. If status remains unclear, keep the saga in a reconciliation state rather than guessing.

## 5. Ways to Detect Timeouts

Saga timeouts usually require a mechanism to wake the process manager when a deadline arrives. Common approaches include:

| Approach | How it works | Suitable when |
| --- | --- | --- |
| Scheduled scanner | Periodic job queries steps whose deadline has passed. | Simple implementation storing deadlines in the database. |
| Durable delayed message | System sends a message scheduled for future delivery. | Messaging infrastructure supports durable delayed delivery. |
| Dedicated scheduler | Scheduler manages timers and emits timeout events when due. | Many timers exist and centralized management is needed. |
| Workflow engine | Workflow tool manages timers, state, and retries. | Long workflows with many branches or complex orchestration needs. |

In-memory timers like `ScheduledExecutorService` can be useful for short-lived tasks inside one process, but are insufficient as the source of truth for durable sagas. Timers are lost on process restarts, and multiple instances may schedule duplicate timers for the same saga. If you use an in-memory scheduler, you must recover timers from persisted deadlines.

## 6. Using a Scheduled Scanner with Database-Persisted Deadlines

A straightforward approach is storing `deadlineAt` in the saga step table. A periodic task finds waiting steps whose deadline has passed and emits a timeout signal. The following example illustrates structure only; the repository must use batch-limited queries and appropriate claim/locking mechanisms:

~~~java
@Component
@RequiredArgsConstructor
class SagaTimeoutScanner {

    private final SagaTimeoutService timeouts;

    @Scheduled(fixedDelayString = "\${saga.timeout.scan-delay:1000}")
    void scan() {
        timeouts.processExpiredSteps();
    }
}
~~~

The service fetches expired steps and publishes events:

~~~java
@Service
@RequiredArgsConstructor
class SagaTimeoutService {

    private final SagaStepRepository steps;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    @Transactional
    public void processExpiredSteps() {
        Instant now = clock.instant();

        for (SagaStep step : steps.findExpiredForUpdate(now)) {
            if (!step.isWaiting()) {
                continue;
            }

            step.markTimeoutSignalled();
            events.publishEvent(new SagaStepTimedOut(
                step.getSagaId(),
                step.getStepId(),
                step.getTimerGeneration(),
                now
            ));
        }
    }
}
~~~

`findExpiredForUpdate` and `markTimeoutSignalled` are illustrative repository/domain methods. In multi-instance environments, the query must ensure a step is claimed by only one worker at a time—for instance, using row locking, optimistic versioning, or lease-based claims. Otherwise, multiple instances may emit duplicate timeout events.

Timeout events should be emitted inside a transaction boundary with an appropriate publication persistence mechanism. For internal transactional listeners, Spring Modulith's Event Publication Registry can track publications and assist recovery per configuration. If the scheduler publishes messages to a broker, an outbox or equivalent mechanism is needed so notifications are not lost between updating the timer and sending the message.

## 7. Timer Generation and Late-Arriving Timeout Events

A common scenario is that a timeout was scheduled, yet the step completed before the deadline. The system may try to cancel the timer, but cancellation cannot always stop a message already in a queue or a timeout event already emitted.

Use `timerGeneration` or `attempt` to distinguish the current timer from obsolete ones. Increment generation each time a step restarts or extends its deadline. The timeout event carries the generation at the time it was created.

Example:

~~~java
public record SagaStepTimedOut(
    UUID sagaId,
    String stepId,
    long timerGeneration,
    Instant detectedAt
) {}
~~~

When receiving a timeout, the process manager applies it only if:

- The saga and step still exist.
- The step is still in a waiting state eligible to time out.
- The event's generation matches the current generation in the database.
- The current deadline has actually passed.
- No valid success or failure outcome has already been committed.

If `PaymentCaptured` already completed the step and incremented the generation, the old timeout event is ignored as stale. The generation mechanism handles both un-cancellable timers and delayed message delivery.

## 8. Race Between Timeouts and Success Outcomes

A timeout event and a success response can arrive almost simultaneously. For example, the scanner emits `PaymentTimedOut` while the `PaymentCaptured` listener is also updating the saga. If both handlers read `WAITING` and write outcomes, the final state may depend on commit order.

The outcome must be decided with an atomic state transition in the database. Use optimistic locking with `@Version`, row locks, or a conditional update statement:

~~~sql
UPDATE saga_step
SET status = 'TIMED_OUT',
    state_version = state_version + 1
WHERE saga_id = :sagaId
  AND step_id = :stepId
  AND status = 'WAITING'
  AND timer_generation = :generation
  AND deadline_at <= :now;
~~~

If the updated row count is 0, the timeout precondition no longer holds: the step may have succeeded, been processed by another worker, or the timer may be stale. The handler must re-read state before deciding the next action.

Similarly, the success handler may transition `WAITING` to `SUCCEEDED` only when generation and transaction identifiers match. If a timeout already transitioned the step to `UNKNOWN` or `REQUIRES_ATTENTION`, the late success response must go through the reconciliation branch. Never let a late event overwrite state unconditionally.

## 9. Timeouts, Retries, and Backoff

A timeout can trigger a retry, but not every timeout should be retried. First determine whether the operation is safe to resend and whether the previous attempt's outcome is known.

A typical policy includes:

1. The current attempt's deadline expires.
2. Query the outcome if the dependency might have performed the side effect.
3. If confirmed not yet executed and the error is transient, schedule the next attempt.
4. Reuse a stable idempotency key for the same business action.
5. Increment attempt and compute a new deadline with backoff.
6. If retry limits or the business deadline are exceeded, transition to compensation or `REQUIRES_ATTENTION`.

Exponential backoff avoids piling load onto a struggling dependency. Add jitter so many sagas do not retry simultaneously. Enforce bounds on total duration, total attempts, and the overall business deadline; unbounded backoff alone can keep a saga alive indefinitely.

Retrying a request and retrying event delivery are distinct concerns. The Event Publication Registry tracks event delivery to internal transactional listeners; saga business retry policies belong in step state and the process manager. Never use a `completed` publication state to conclude that an external dependency succeeded.

## 10. Timeouts and Compensation

When a step expires, the process manager must evaluate commitments already made before choosing compensation. If an earlier step reserved inventory while payment outcome is uncertain, do not immediately release inventory if doing so could leave an order paid without a reservation.

A decision flow could be:

| Reconciliation outcome | Next action |
| --- | --- |
| Dependency confirms success | Continue forward step or handle corresponding outcome event. |
| Dependency confirms not executed | Retry with same idempotency key or compensate per policy. |
| Dependency confirms explicit failure | Compensate completed steps if business rules require. |
| Dependency outcome uncertain | Keep `UNKNOWN`/`REQUIRES_ATTENTION` state and continue reconciliation. |

Once compensation is decided, persist `COMPENSATING` state and emit compensation requests inside an appropriate transaction. Track each compensation step separately; move to `COMPENSATED` only once all mandatory actions finish. Timeouts on compensation steps themselves also require their own deadlines, retries, and escalation procedures.

## 11. Whole-Saga Timeouts and Business Deadlines

Beyond per-step timeouts, a saga may have an overall deadline. For example, a customer has only 15 minutes to complete checkout. An overall deadline prevents a saga from dragging on indefinitely even if individual steps occasionally respond.

When the business deadline arrives, the process manager checks individual step states and existing commitments. If all steps have completed, the stale overall timeout must be ignored. If waiting on a dependency, it can switch to an expiration branch, compensation, or intervention depending on business rules.

Do not automatically cancel every saga solely because the overall deadline passed. A payment transaction may have finished while the confirmation webhook was delayed; an order may have already shipped even if notice arrived late. Reconcile systems with side effects before choosing a terminal outcome.

Distinguish business deadlines from technical SLAs. An SLA may measure Payment response latency; a business deadline determines whether the order is still permitted to proceed. Those two thresholds can lead to different actions.

## 12. Persistence, Recovery, and Multiple Instances

Timeouts must continue working across restarts. Persist `deadlineAt`, `status`, `attempt`, `generation`, and policy in durable storage. When the application restarts, the scanner or scheduler reads overdue steps and resumes processing.

In multi-instance environments, prevent multiple instances from processing the same timeout simultaneously. Options include:

- Claim rows using `SELECT ... FOR UPDATE` inside a short transaction.
- Use optimistic locking and accept only one successful update.
- Lease-based claims with `lockedUntil` so another worker can take over if an instance dies.
- Use a distributed scheduler or durable delayed messaging with deduplication.

Never hold database locks while making HTTP calls or waiting on external systems. Claim work in a short transaction, execute the external call outside the transaction, and persist the outcome in a new transaction. When guaranteeing event emission after state updates, use transactional event publication or an appropriate outbox.

Spring Modulith's Event Publication Registry supports tracking publications to transactional listeners and recovering incomplete publications. The registry is not a timer store and does not automatically fire timeouts when deadlines expire. The process manager or scheduler must still manage deadlines and saga state.

## 13. Clocks and Time Accuracy

Instances can experience clock skew. If one instance calculates a deadline using a fast clock and another checks it with a slow clock, timeouts may fire early or late.

Helpful practices:

- Synchronize server clocks using NTP or a standard time service.
- Store timestamps as UTC/`Instant`.
- Use one consistent time source for deadline checks, such as database time in claim queries.
- Inject `Clock` into application logic so tests do not depend on wall-clock time.
- Do not rely solely on client or external event timestamps as proof of timeout timing.
- Allow appropriate tolerance windows when SLAs do not require millisecond precision.

For short-lived timeouts within a single request, a monotonic clock can measure elapsed duration without being affected by system clock adjustments. For saga deadlines persisted across restarts, use `Instant`/UTC; never persist monotonic clock values.

## 14. Testing Saga Timeouts

Avoid long `Thread.sleep` calls in tests to wait for real timeouts. Injecting `Clock` controls time, and the scanner can be invoked directly or a fake scheduler can be triggered on demand.

Scenarios to test:

| Scenario | What to verify |
| --- | --- |
| Step before deadline | No timeout event is emitted. |
| Step past deadline | Timeout is emitted exactly once via the claim mechanism. |
| Success outcome before deadline | Timer is logically invalidated; stale timeout does not change state. |
| Concurrent timeout and success | Only one valid transition commits; conflicts are handled cleanly. |
| Stale timeout event | Mismatched generation causes the event to be ignored. |
| Dependency executed, response lost | Process manager reconciles before retrying or compensating. |
| Retry | Attempt increments, new deadline is set, and same idempotency key is reused. |
| Retries exhausted | Saga switches to compensation or `REQUIRES_ATTENTION` per policy. |
| Restart | Both future and already-expired deadlines recover accurately. |
| Multiple scheduler instances | One step is not timed out concurrently by multiple workers. |
| Timeout during compensation | Compensation step retries/escalates and never marks `COMPENSATED` prematurely. |
| Business deadline | Only sagas not yet in a valid outcome enter the expiration branch. |

Beyond state, verify side effects: no double charges, no double reservation releases, and no lost follow-up events if the process stops between updating state and emitting the event.

## 15. Observing and Operating Timeouts

Timeouts must be observable by saga, step, and dependency. Counting overall timeouts alone is insufficient to pinpoint which downstream system is causing delays.

Useful metrics:

- Counts of steps waiting, past deadline, `UNKNOWN`, and `REQUIRES_ATTENTION`.
- Age of the oldest overdue step and count of sagas past business deadlines.
- Timeout counts by module, event type, and dependency.
- Rate of timeouts leading to success after retry, compensation, or manual intervention.
- Count of stale timeout events ignored due to generation mismatch.
- Failed claims, lock conflicts, and duplicate timeout emissions.
- Lag from deadline expiration to timeout detection and handling.

Logs and traces should include `sagaId`, `stepId`, `attempt`, `timerGeneration`, `deadlineAt`, `eventId`, business key, and `correlationId`. During investigations, operators need to know when the deadline was calculated, when the timeout fired, what reconciliation returned, and whether the next step committed.

Dashboards should distinguish request timeouts, step timeouts, and business deadlines. Alerts can trigger on overdue saga counts or the age of the oldest overdue saga. For payment, shipping, or resource reservation steps, establish manual reconciliation procedures and audit trails for interventions.

## 16. Saga Timeout Design Checklist

- Every waiting step has a clear deadline and timeout policy.
- Deadlines are persisted durably as UTC timestamps and never recalculated after restarts.
- Timeout duration, retry delay, and business deadline are kept distinct.
- Timeouts are not treated as proof that a dependency did not perform side effects.
- `UNKNOWN` outcomes have a reconciliation flow before retrying or compensating.
- Timeout events carry `sagaId`, `stepId`, and `timerGeneration` to reject stale events.
- Competing timeouts and success outcomes are resolved via atomic state transitions.
- Multi-instance schedulers use safe claim/locking/lease mechanisms.
- Timers are recovered from persistence; in-memory timers are not the source of truth.
- Retries use backoff, jitter where appropriate, attempt bounds, and an overall deadline.
- Compensation has its own deadlines and recovery policy.
- The Event Publication Registry tracks listener publications and does not replace a timer store.
- Integration tests cover races, stale timeouts, restarts, duplicates, and non-repeating side effects.
- Dashboards track timeouts by step, dependency, age, and handling outcome.

Saga timeouts help a process manager detect when a workflow has waited too long and make controlled next decisions. When deadlines are persisted durably, timeout events carry generations, races with success outcomes are resolved atomically, and ambiguous states are reconciled before retrying or compensating, sagas can recover safely across network failures, restarts, and late responses while honoring business commitments.
