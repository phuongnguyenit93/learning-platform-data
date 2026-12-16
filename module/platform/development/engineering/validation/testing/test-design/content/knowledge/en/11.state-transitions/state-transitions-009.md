# Handling Error, Cancellation, Expiration, and Recovery States

In **VALIDATION_TESTING_TEST_DESIGN**, state transition testing must examine both normal paths and situations where a workflow is interrupted. An order may fail payment, a user may request cancellation, a deadline may expire, or an external service may fail partway through. If a model only describes the happy path, the team will miss critical behaviors such as releasing resources, retrying, partially rolling back, and preventing late events from corrupting data.

Error, cancellation, expiration, and recovery states must be specified with clear rules: which event triggers them, which condition allows the transition, which state is recorded, which side effects occur, and where the system can resume. This lesson uses an order lifecycle as an example to model and design tests for abnormal paths.

## 1. Distinguishing Error, Cancellation, Expiration, and Recovery

These concepts often appear together yet represent different causes and outcomes:

| Concept | Meaning | Example |
|---|---|---|
| Failure | A step cannot complete with the requested outcome | Payment gateway rejects transaction |
| Cancellation | The workflow stops upon a permitted request or policy | Customer cancels order while awaiting payment |
| Expiration | The right or opportunity to act ends upon reaching a timestamp | Order unpaid before deadline |
| Recovery | System brings an interrupted workflow back to an active or valid end state | Retrying a request sent to an external service |
| Compensation | Performing a reverse or alternative business action to handle effects that already occurred | Refunding after cancelling a paid order |

A technical error does not automatically mean the object must enter a terminal state. If the error is retryable, the system can move to a wait-for-retry state and continue. If unrecoverable, the workflow can move to a final failure state. If a business effect already occurred, the system may need compensation before finishing.

Similarly, cancellation and expiration can lead to the same terminal state yet have different causes, actors, timestamps, and policies. Retain cause information if it affects reconciliation, entitlements, notifications, or reporting.

## 2. Error States Are Not Always Business States

Not every error warrants a new state. Determine whether the error describes:

- An **attempt outcome**: e.g., payment request declined.
- A **transient failure**: e.g., external service timed out and can be retried.
- A **persistent workflow condition**: e.g., waiting for retry or permanently failed.
- An **uncertain effect**: e.g., the system received no response and does not yet know whether the external transaction succeeded.

If an attempt fails while the object stays awaiting payment, saving the attempt outcome and letting the user retry per policy may suffice. If the workflow must pause to wait for retry, an intermediate state such as `RETRY_WAIT` may be appropriate.

Create a separate state when that condition:

- Alters permitted actions.
- Has distinct transition rules.
- Needs to be observed by users, operations, or other systems.
- Has its own deadline, handling ownership, or recovery policy.

Do not create separate states for every error message if they do not change lifecycle or handling. Error codes and attempt details can be stored as object attributes or event records.

## 3. Identifying Required States

A model may use the following state groups, depending on the workflow:

| State Group | Purpose | Examples |
|---|---|---|
| Active | Workflow can still proceed | `PENDING_PAYMENT`, `PROCESSING` |
| Waiting for retry | Waiting for conditions or next attempt | `RETRY_WAIT` |
| Pending compensation | Needs to undo or handle effects that already occurred | `COMPENSATION_PENDING` |
| Terminal failure | Cannot continue in the current flow | `FAILED_FINAL` |
| Cancelled | Workflow ended due to accepted cancellation request | `CANCELLED` |
| Expired | Opportunity to continue ended per deadline | `EXPIRED` |
| Completed | Workflow reached desired final outcome | `COMPLETED` |

Not every system needs all these states. Select states according to the product's behavior, policies, and observation points. For example, a search operation needs no cancel/refund lifecycle; a multi-step payment flow may need pending verification or pending compensation states.

### Terminal States vs. Recoverable States

A terminal state is one where normal flows have no continuing transitions. `CANCELLED`, `EXPIRED`, `FAILED_FINAL`, and `COMPLETED` can typically be terminal states in a simple model.

However, a workflow's terminal state does not mean data can never change again. A dispute, refund, or reopening workflow can be a separate lifecycle linked to the original object. Model that supplemental workflow explicitly instead of implicitly allowing a terminal state to jump back to every prior state.

States like `RETRY_WAIT` or `COMPENSATION_PENDING` are usually intermediate states because further actions remain.

## 4. State Transition Model for an Order

Suppose the illustrative requirements specify:

- An order is created in `PENDING_PAYMENT`.
- Valid payment moves the order to `PAID`.
- A customer can cancel while the order is pending payment and policy allows.
- If the deadline passes without payment, the order moves to `EXPIRED`.
- Transient errors when calling the payment service can be retried within limits.
- When retry limits are exceeded or an unretryable error occurs, the order is recorded as `FAILED_FINAL` per policy.
- If cancelling a paid order is allowed, the workflow must refund and conclude cancellation only after compensation achieves the contractual outcome.

This is an illustrative model. Post-payment cancellation rights, retry counts, deadlines, retryable error types, and handling of unknown transaction outcomes must be confirmed in product requirements.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: paymentConfirmed [valid]
    PENDING_PAYMENT --> CANCELLED: cancelRequested [cancellationAllowed] / releaseReservation
    PENDING_PAYMENT --> EXPIRED: deadlineReached [unpaid] / releaseReservation
    PENDING_PAYMENT --> RETRY_WAIT: transientPaymentError [retryAllowed] / scheduleRetry
    RETRY_WAIT --> PENDING_PAYMENT: retryDue [attemptsRemain]
    RETRY_WAIT --> FAILED_FINAL: retryLimitReached / recordFailure
    PENDING_PAYMENT --> FAILED_FINAL: permanentPaymentError / recordFailure
    PAID --> FULFILLING: startFulfillment
    FULFILLING --> COMPLETED: fulfillmentSucceeded
    PAID --> COMPENSATION_PENDING: cancelRequested [postPaymentCancellationAllowed] / requestRefund
    COMPENSATION_PENDING --> CANCELLED: refundConfirmed / closeCancellation
    COMPENSATION_PENDING --> COMPENSATION_PENDING: refundTemporarilyFailed / scheduleCompensationRetry
    CANCELLED --> [*]
    EXPIRED --> [*]
    FAILED_FINAL --> [*]
    COMPLETED --> [*]
~~~

The diagram highlights important paths:

- Transient errors can lead to retries.
- Successful retry preparation returns to pending payment to continue confirmation processing.
- Exhausted retries lead to terminal failure.
- Cancellation and expiration release inventory reservations if the order is unpaid.
- Post-payment cancellation requires a compensation workflow; cancelled state is confirmed only after refund confirmation in this example model.

Do not use the diagram as a source for inventing policy. Every arrow must have a supporting requirement or business decision.

## 5. Designing Transitions for Transient and Permanent Errors

A key requirement is classifying errors by recoverability. That an error can be retried does not mean every error should retry.

### Transient Errors

Examples may include:

- Dependent service temporarily unresponsive.
- Connection interrupted.
- Queue or processing component overloaded.
- Rate-limit error with retry guidance.

If requirements allow, the system can:

1. Record the failed attempt.
2. Move to a retry-wait state or schedule a retry.
3. Wait the policy-defined interval.
4. Resend with the same business identifier or appropriate idempotency key.
5. Record the result and continue, or move to terminal failure when limits are exhausted.

### Permanent Errors

Examples may include:

- Data invalid per business rules.
- Account lacks execution permission.
- Transaction declined with a non-retryable reason.
- Object no longer exists or is not in a permitted state.

These errors typically must not be retried automatically because resending the same request will not change the condition. The system must return a result or record an appropriate state per contract.

### Retry Decision Table

| Error Type | Attempts Remaining? | Action |
|---|---|---|
| Transient | Yes | Schedule retry per policy |
| Transient | No | Move to `FAILED_FINAL` or manual handling workflow |
| Permanent | Yes or No | Do not auto-retry; record error and terminate or await permitted action |
| Unknown transaction outcome | Not directly applicable | Reconcile status before resending to avoid duplicate effects |

The last point is crucial: a timeout does not prove a transaction failed. If the request reached the provider yet the response was lost, resending could create a second transaction. The system needs lookup, idempotency, or reconciliation mechanisms per contract before retrying.

## 6. Handling Cancellation Requests

Cancellation is a business request, not merely changing a status label. Before accepting cancellation, the system must check:

- Who has authority to request cancellation?
- Which state is the object currently in?
- Does policy allow cancellation at this stage?
- Are there resources currently held or consumed?
- Are there financial transactions or external effects requiring compensation?
- Does cancellation need confirmation from another system?

### Cancelling Before Irreversible Effects

For example, the order is unpaid and stock is reserved. If cancellation is valid, the system can:

- Move the order to `CANCELLED`.
- Release the reserved stock quantity.
- Prevent late payment confirmation from reverting the order to `PAID` in the normal flow.
- Emit a cancellation event if the contract requires.

Effects must occur the exact right number of times. If cancellation is requested twice, the system must not release stock twice or generate two business events outside policy.

### Cancelling After Effects Have Occurred

If the order is already paid or handed over to a carrier, cancellation may require:

- Creating a refund request.
- Cancelling or recalling the waybill.
- Releasing stock if goods have not yet shipped.
- Waiting for external service confirmation.
- Recording compensation results or routing to manual handling.

In this case, `CANCELLED` may be recorded only after mandatory compensation conditions pass. If cancellation cannot complete immediately, an intermediate state such as `CANCELLATION_PENDING` or `COMPENSATION_PENDING` accurately reflects the condition.

Do not assume every post-payment transaction can be refunded or every waybill can be cancelled. Those conditions depend on policy and providers.

## 7. Handling Expiration and Late Events

Expiration occurs when a specified timestamp or deadline is reached. The model must clarify:

- Start timestamp for measuring duration.
- Duration and units.
- Time zone or time standard.
- Whether the deadline is inclusive of the exact boundary timestamp.
- Which event counts as arriving on time.
- Effects upon expiration.

For example, an order is created at 10:00 with a 15-minute payment window. Clarify whether confirmation at 10:15:00 counts as on time or expired, and which timestamp is compared: provider transaction time, system receipt time, or event processing time.

### Events Arriving After Deadline

A payment webhook may arrive after the order has expired. Policies might include:

- Rejecting the late payment and requesting a refund.
- Reconciling the transaction and restoring the order if still eligible.
- Holding the order in manual review.
- Recording payment without continuing fulfillment.

These are distinct business choices. Expected test results may be finalized only after policy is confirmed.

### Testing Around the Deadline

For deadline T, choose timestamps:

- Right before T.
- Exactly at T.
- Right after T.

Specific timestamps must match the precision supported by the system. Use a controllable clock or time-injection mechanism if available, avoiding reliance on real-time waits that make tests flaky.

## 8. Error Recovery and Safe Retries

Recovery must preserve object consistency and side effects. A retry workflow must define:

- Which error types are retried.
- Maximum number of attempts.
- Interval between attempts and backoff growth strategy.
- When retries stop.
- How previously processed requests are recognized.
- Actions when attempts are exhausted.
- How operators resume handling if automatic recovery fails.

### Backoff and Retry Limits

If many requests retry immediately at once, external systems can stay overloaded. Policies may use growing wait intervals (backoff) and attempt caps. Tests must check timing rules per configuration, without depending on real-world random intervals if the system uses jitter. Check value ranges or use controlled clocks/random sources.

### Idempotency

A retry action must avoid creating duplicate business effects. If the contract supports idempotency keys:

- Same key and same request must follow the duplicate-result response policy.
- Same key with a different payload must exhibit defined behavior.
- New requests with new keys must be distinguished from old retry requests.
- Effects like charging, reserving stock, creating orders, or sending notifications must occur the exact right number of times.

Tests should resend the same request, send concurrently, and simulate timeout after the receiver processed it but before the sender received the response.

### Reconciling When Outcomes Are Unknown

If it is unknown whether an external service completed a transaction, do not treat timeout as proof of failure. Recovery workflows should query by reference ID, idempotency key, or published reconciliation mechanisms. Tests must verify the system does not create a second effect while the old transaction's status remains undetermined.

## 9. Compensation When a Workflow Partially Executed

In multi-step workflows, some effects may have already occurred before a later step fails. Technical rollback is not always feasible, especially when effects were already sent to external systems.

**Compensation** is a business action aimed at reversing or mitigating the effect of a completed step. Examples:

| Effect That Occurred | Possible Compensating Action |
|---|---|
| Stock reserved | Release stock |
| Payment collected | Create refund request |
| Waybill created | Request waybill cancellation/recall |
| Temporary access granted | Revoke access |
| Task sent to external system | Send cancellation or adjustment request per contract |

Compensation does not necessarily delete old history. Retaining the original transaction and recording the compensating transaction is usually required for auditing, reconciliation, and traceability.

### Testing Compensation

Tests must verify:

- Compensation triggers only when required conditions hold.
- Compensation references the right original effect.
- Compensation is not executed twice when events are resent.
- If compensation temporarily fails, the workflow keeps an appropriate pending state.
- When compensation finishes, final state and balances/resources reflect the right outcome.
- If compensation cannot complete automatically, the system logs it for manual handling and does not report false success.

## 10. Handling Duplicate, Out-of-Order, and Competing Events

Events can arrive repeatedly or out of generation order. Models and tests must consider:

- **Duplicate events:** `cancelRequested` or `paymentConfirmed` sent multiple times.
- **Out-of-order events:** `paymentConfirmed` arriving after `EXPIRED`, or delivery confirmation arriving before shipment dispatch record.
- **Competing events:** cancellation and payment occurring nearly simultaneously.
- **Late events:** response from an old attempt arriving after a new attempt already succeeded.

For each case, determine the arbitration rule. For instance, when cancellation and payment compete, the valid outcome may depend on commit order or confirmation timestamps defined by the authoritative system. Do not pick "first event wins" on your own unless architecture or business rules state so.

Concurrency tests must verify:

- Only one valid outcome is recorded.
- No conflicting side effects occur, such as both refunding and continuing delivery.
- Final state is consistent with related transactions and resources.
- Stale events do not overwrite newer results.
- Evidence includes correlation IDs or transaction IDs for reconciliation.

## 11. Designing Test Cases for Abnormal Paths

Each test must define initial state, events, guards, target state, side effects, and evidence.

### Example: Transient Error Followed by Successful Retry

~~~text
ID: TC-REC-001
Objective: Order can continue after transient payment error
Initial state:
  - Order ORD-REC-001 is in PENDING_PAYMENT.
  - Retry attempts remain per policy.
Events:
  - paymentServiceTimeout.
  - Then retryDue and paymentConfirmed.
Expected result:
  - First error is recorded.
  - Order enters RETRY_WAIT or equivalent state per model.
  - Retry executes per policy.
  - Upon valid confirmation, order transitions to PAID.
  - Exactly one payment transaction is recorded.
Evidence:
  - Order status and attempt history.
  - Transaction ID via business channel.
  - Emitted events per contract.
~~~

### Example: Expiration and Inventory Release

~~~text
ID: TC-REC-002
Objective: Unpaid order expires accurately at deadline
Initial state:
  - Order ORD-REC-002 is in PENDING_PAYMENT.
  - 2 units of SKU-A are reserved for the order.
  - Test clock is controlled at deadline.
Event:
  - deadlineReached.
Expected result:
  - Order transitions to EXPIRED.
  - Both units of SKU-A are released exactly once.
  - No payment transaction created.
  - Late payment confirmation handled per late-event policy.
Evidence:
  - Order status.
  - Available inventory count.
  - Transaction and event history.
~~~

### Example: Post-Payment Cancellation Requiring Compensation

~~~text
ID: TC-REC-003
Objective: Do not confirm cancellation before refund conditions pass
Initial state:
  - Order ORD-REC-003 is in PAID.
  - Payment transaction PAY-REC-003 has been recorded.
  - Policy allows post-payment cancellation requests.
Events:
  - cancelRequested.
  - refundConfirmed from payment service.
Expected result:
  - Cancellation request initiates compensation workflow.
  - Before refund confirmation, order stays in pending compensation state.
  - After refund confirmation, order transitions to CANCELLED.
  - Refund references the exact original transaction and is recorded only once.
Evidence:
  - Order status and cancellation request.
  - Refund transaction.
  - Original transaction reference ID and confirmation event.
~~~

States and policies in the examples are illustrative assumptions. Actual tests must use approved states, event names, deadlines, and retry rules.

## 12. Coverage Criteria for Error and Recovery States

Do not measure only the number of states traversed. For abnormal paths, consider multiple coverage layers:

| Criterion | What to Verify |
|---|---|
| State coverage | Every important error, waiting, cancelled, expired, and terminal state has been reached |
| Transition coverage | Every important valid transition has been executed |
| Invalid transition coverage | Invalid events in current state are handled properly |
| Guard coverage | Both passing and failing guards are tested |
| Transition-pair coverage | Consecutive transition pairs, especially error → retry → success/failure |
| Recovery path coverage | Tests exist for successful recovery, exhausted retries, and compensation |
| Side-effect coverage | Resources, transactions, and notifications are created, released, or compensated the exact right number of times |
| Race-condition coverage | Critical competing events yield consistent outcomes |

For models with retry loops, full path coverage is usually infeasible because paths can grow infinitely. Bound the retry count and test representative paths, limit-reaching paths, and high-risk transitions.

## 13. Evidence and Traceability

For each test, retain:

- Related requirement IDs and transition IDs.
- Initial state and setup data.
- Events along with sent payloads.
- Occurrence, receipt, and processing timestamps.
- Attempt counts and outcomes per attempt.
- Intermediate and final states.
- Side effects, original transactions, and compensating transactions.
- Correlation ID, order ID, and transaction ID for cross-checking.

A test can PASS on final state while still hiding excessive retries or duplicate notifications. Therefore, for high-risk flows, observe event history and side effects rather than only reading current state.

When rules change, trace from requirements to transitions, test cases, and evidence to determine which tests need updates. Document the active versions of cancellation policy, deadlines, retry limits, and compensation rules.

## 14. Common Mistakes in Modeling and Testing

1. **Treating every error as a terminal state.** Transient errors may require retries or recovery.
2. **Treating timeout as definite failure.** External transactions may have completed while the response was lost.
3. **Retrying every error type.** Permanent business errors usually cannot be fixed by resending the same request.
4. **Leaving retries unbounded.** Workflows may loop infinitely or add overload.
5. **Not testing idempotency.** Resends can create duplicate transactions, orders, or side effects.
6. **Marking cancelled before compensation completes.** Status may report finished while money or resources remain unhandled.
7. **Ignoring late events.** Old events can overwrite newer states or restart a finished workflow.
8. **Not testing race conditions.** Concurrent cancellation and payment can produce conflicting outcomes.
9. **Checking only the final state.** Retry history, resource release, and compensating transactions may be wrong despite a right final state.
10. **Assuming unspecified policies.** Deadlines, cancellation rights, and late-payment handling need confirmed sources.

## 15. Checklist Before Finalizing Models and Tests

- [ ] Transient errors, permanent errors, cancellations, and expirations are distinguished.
- [ ] States are created only where behavioral or handling ownership differences exist.
- [ ] Each transition has source state, event, guard, and target state.
- [ ] Terminal states and recovery paths are defined.
- [ ] Retries have clear error types, limits, and schedules.
- [ ] Timeouts and unknown outcomes are reconciled before resending.
- [ ] Cancellation defines permissions, timing, and side effects to handle.
- [ ] Compensation references the exact original effect and can retry safely.
- [ ] Deadlines specify start time, time zone, precision, and boundary rules.
- [ ] Duplicate, out-of-order, late, and competing events are considered.
- [ ] Tests verify state, data, side effects, and event history.
- [ ] All unclear policies are logged as questions needing confirmation.

## 16. Practice Exercise

An appointment booking workflow has the following illustrative rules:

- New bookings are in `PENDING_CONFIRMATION`.
- Users can cancel before the booking is confirmed.
- If unconfirmed before the deadline, the booking transitions to `EXPIRED` and the time slot is released.
- The confirmation delivery service may fail transiently and is retried up to policy limits.
- If already confirmed yet the user cancels, the system must check cancellation policy and may need to refund a deposit.

Carry out the following:

1. Identify necessary active, waiting, terminal, and compensation states.
2. Draw a state diagram for happy, cancellation, expiration, confirmation-delivery error, and retry flows.
3. Write guards for pre-confirmation cancellation and post-confirmation cancellation.
4. Define handling when a confirmation event arrives after the deadline.
5. Write tests for successful retry, exhausted retries, duplicate events, repeated cancellation, and cancelling while pending refund.
6. Choose evidence to verify the time slot is released and the deposit is handled exactly once.
7. Flag unclear rules needing business owner confirmation.

**Self-assessment criteria:** Each path has clear source state, event, guard, and result; retries create no duplicate effects; cancellation and expiration release resources per policy; compensation is verified; late events do not cause conflicting states; tests trace back to requirements.

Modeling errors, cancellations, expirations, and recovery enables testing system behavior when workflows deviate from the happy path. When states, events, guards, retries, deadlines, and compensation are clearly specified, the team can write tests for abnormal paths, verify side effects, and detect consistency bugs before they impact users.
