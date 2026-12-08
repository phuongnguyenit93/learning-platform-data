# Job Failure Escalation

Within the **Background Jobs** chapter of the **Business Logic Security** module, this lesson focuses on how a system detects when a background job cannot safely continue and routes handling to the right authorized person or mechanism. The goal is to preserve business rules when asynchronous processing encounters errors, rather than simply logging an exception and moving on.

A refund job may have successfully transferred funds yet failed to save the outcome. A permission-revocation job may repeatedly fail while the user retains access. In both cases, decisions to retry, halt, reconcile, or escalate must rest on business impact and available evidence.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish retries, routing to dead-letter queues, failure escalation, and operator handoff.
- Classify failures by retryability, certainty of effects, and risk of violating invariants.
- Design failure-handling states, owners, response deadlines, and incident-closure criteria.
- Prevent retries or remediation actions from duplicating transactions, bypassing approvals, or running with revoked permissions.
- Persist failure states and escalation requests durably, idempotently, and auditably.
- Test stuck jobs, unknown outcomes, stale-worker failure reports, and failures in alerting itself.

## 2. What Does Failure Escalation Mean?

**Job failure escalation** is the process of raising the handling level of a failure when current automated mechanisms are insufficient to continue safely or cannot meet business deadlines. Escalation must create a tracked handling object with clear state, owner, and next steps.

For example, a database connection error may be retried within limits. Yet if an access-revocation job is about to breach an account-protection deadline, the system must escalate even if retry attempts remain.

| Mechanism | Question It Addresses | Limitation |
| --- | --- | --- |
| Retry | Can this execution attempt be safely repeated? | Does not resolve unknown-outcome states or permanent business errors |
| Dead-letter queue (DLQ) | Where should unprocessable messages go so they are not lost? | Does not guarantee someone takes ownership or resolves before deadlines |
| Alerting | Who needs to know there is an issue? | Successful delivery does not guarantee someone picked it up |
| Escalation | When must priority, owner, or handling mode change? | Requires dedicated policies, evidence, and state machines |
| Remediation | What action restores the business to a valid state? | Must check authority, invariants, and deduplication like a business command |

"Escalation" here must never be interpreted as automatically elevating worker privileges. A failed job is not an excuse to bypass authorization, amount limits, or approval steps.

## 3. Technical Failures vs. Business Failures

A worker throwing no exceptions does not mean the business work actually completed. Conversely, an exception after creating an external effect does not prove that effect did not occur.

Examples to distinguish:

- Payment refund API call times out: it may never have been sent, or the receiver may have refunded while the response was lost.
- Order-expiration job finishes without releasing inventory reservations: the process succeeded, yet the order-inventory invariant remains broken.
- Permission-revocation job gets broker ACK: the message was accepted, yet permissions may not yet be revoked.
- Worker stops mid-way through multi-part updates: some objects changed while remaining objects were not processed.
- Job denied because the subject lost permissions: this can be the correct security outcome, not a transient error to retry with a stronger account.

Therefore, `SUCCEEDED` may only be set once evidence satisfies business completion criteria. Writing logs, emitting messages, or returning HTTP success are evidence for individual technical steps, not substitutes for final business proof.

## 4. Invariants to Preserve During Escalation

Before choosing retry counts or alert channels, identify what must never go wrong:

1. A business obligation never creates duplicate effects, even after retries, DLQ replays, or manual intervention.
2. A job with an unknown outcome is never marked "definitely unexecuted" just because a timeout elapsed.
3. Escalation grants no additional execution authority and never waives an approval condition.
4. Every remediation command checks target object, unit/tenant, current state, and active authority.
5. Only the worker owning the current run generation may record outcomes for that run.
6. An actionable failure retains a durable trail until resolved or closed under an authoritative policy.
7. Acknowledging an alert does not mean completing the work; muting notifications does not resolve the incident.
8. Recovery or compensation never deletes effect history and never alters evidence to turn a failure into a success.

These invariants must apply across admin APIs, workers, support tools, and remediation scripts. A "rerun with admin privileges" button can break the entire design if it steps outside these conditions.

## 5. Classifying Failures by Next Decision

Classifying solely by HTTP status codes or exception names is insufficient. You must know **how far the effect got** and **whether the next run is safe**.

| Error Class | Example | Initial Handling | When to Escalate? |
| --- | --- | --- | --- |
| Transient, proven no effect or protected by deduplication | Lock contention, connection drop before dispatch | Bounded retry with backoff | Retry budget exhausted, approaching business deadline, or widespread occurrence |
| Invalid data or business conditions | Order ineligible for refund, out-of-bounds parameter | Stop or record rejected outcome per business model | Responsible person needed to fix data, or signs of attack |
| Insufficient permissions or invalid approval | Subject had permissions revoked before worker ran | Block execution; do not switch to stronger account | Valid restoration request exists or privilege abuse suspected |
| Unknown outcome | Timeout after sending payout command | Reconcile via business identifier before next decision | Status cannot be determined within allowed timeframe |
| Partial execution | Permission granted in one system, not recorded in another | Isolate remainder, reconcile, resume, or compensate per design | Risk of broken invariant or self-recovery insufficient |
| Suspected invariant violation or security signal | Duplicate transaction, unit mismatch, unauthorized recipient change | Block related effect path if policy directs; preserve evidence | Escalate immediately by impact level; do not wait for retries to exhaust |

A target service `5xx` does not guarantee the command did not run. A `4xx` is not necessarily a permanent business outcome either; it can stem from configuration, quotas, or authentication state. Decisions must rely on execution contracts and system-specific evidence.

A legitimate business denial does not always require opening an operations incident either. For example, if policy cancels jobs when the requester loses permissions, the system can record an audited rejection. If the task is a mandatory security obligation, use an appropriate scoped service-authority model rather than relying on an expired user session.

## 6. Setting Thresholds by Impact and Deadlines

Escalation policies should combine multiple signals:

- Impact magnitude: monetary amount, object count, organizational scope, and affected permission types.
- Certainty level: no effect created, effect confirmed, or outcome unknown.
- Age of obligation: elapsed time since initial acceptance, not just since the last retry.
- Recovery budget: attempt count, total duration, cost, and load imposed on dependencies.
- Broken-invariant signals: duplicate effects, conflicting states, or breached limits.
- Blast radius: isolated error versus correlated failures across a shared dependency.

Example policy in a hypothetical system:

| Scenario | Illustrative Condition | Decision |
| --- | --- | --- |
| Routine notification delivery | Transient error, ample useful time remaining | Retry with backoff and jitter within budget |
| Access revocation | Remaining time insufficient for another retry cycle | Escalate early; apply authorized interim containment if available |
| Refund with unknown outcome | Command sent, effect unconfirmed | Reconcile using business key; never create a new refund command arbitrarily |
| Duplicate transaction detected | Evidence of invariant violation | Escalate immediately; halt further effects per policy |
| Shared service outage across jobs | Correlated failures | Open shared incident and link jobs while preserving each obligation's state |

Timeouts and attempt thresholds must be tailored to each business domain. Never adopt "retry three times then send an email" as a blanket policy for both report generation and access revocation.

Original deadlines must never reset on retries, DLQ replays, or worker handoffs. Otherwise, an obligation could be delayed indefinitely without ever hitting escalation thresholds.

## 7. Separate Job State from Incident Handling State

### 7.1. Job State Machine

An illustrative model:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: Worker acquires ownership
    RUNNING --> COMPLETED: Sufficient completion evidence
    RUNNING --> RETRY_WAIT: Safely retryable error
    RETRY_WAIT --> READY: Due and budget remains
    RUNNING --> RECONCILE_PENDING: Outcome unknown
    RUNNING --> ACTION_REQUIRED: Cannot safely continue automatically
    RETRY_WAIT --> ACTION_REQUIRED: Budget exhausted or nearing deadline
    RECONCILE_PENDING --> COMPLETED: Confirmed effect completed
    RECONCILE_PENDING --> RETRY_WAIT: Confirmed safely retryable
    RECONCILE_PENDING --> ACTION_REQUIRED: Authoritative decision needed
    ACTION_REQUIRED --> READY: Authorized remediation command
```

This is a minimal model and does not list every terminal state. Systems may add `REJECTED`, `CANCELLED`, or compensating states. A request to cancel a schedule must never erase obligations to reconcile uncertain external effects.

Tasks in `ACTION_REQUIRED` must stop being automatically picked up by schedulers on the same execution path. If the queue redelivers an old message, the worker must still check current state before acting.

### 7.2. Escalation Case State Machine

An escalation case may progress through:

```text
OPEN -> ACKNOWLEDGED -> INVESTIGATING -> RESOLVED
  |           |               |
  +-----------+---------------+--> escalate tier or reassign owner
```

`ACKNOWLEDGED` only confirms someone took ownership. It does not turn the job into `COMPLETED` and does not pause subsequent SLA timers.

`RESOLVED` must tie to an evidenced conclusion: completed, validly denied per policy, validly compensated, or explicitly transitioned to another approved tracking obligation. Merely silencing alerts during investigation does not resolve the case.

Multiple jobs may link to one shared incident. Closing the shared incident must not automatically mark child jobs succeeded; each job still needs its own business outcome.

## 8. Minimal Data Needed to Handle Failures

A job record must hold enough context to make decisions without guessing from log strings:

```yaml
# Illustrative data model, not a pre-built module configuration.
jobId: job-614
operationId: refund-208
tenantId: tenant-17
jobType: REFUND_PAYMENT
state: RECONCILE_PENDING
attemptCount: 2
firstAcceptedAt: 2026-11-22T03:00:00Z
businessDeadlineAt: 2026-11-22T03:20:00Z
executionGeneration: 7
lastFailure:
  category: EXTERNAL_OUTCOME_UNKNOWN
  safeCode: PROVIDER_RESPONSE_TIMEOUT
  occurredAt: 2026-11-22T03:02:00Z
  attemptId: attempt-902
  externalRequestKey: refund-208
escalation:
  caseId: case-491
  level: HIGH
  ownerGroup: payment-operations
  status: OPEN
  nextReviewAt: 2026-11-22T03:05:00Z
```

`operationId` represents the stable business obligation. `attemptId` represents one execution run. Separating these two identifiers enables tracing multiple attempts without treating each attempt as a new refund.

`executionGeneration` or a fencing token helps reject reports from workers that lost ownership. It works only when update targets validate it atomically. An incrementing field sitting in a message unchecked does not stop an old worker from overwriting results.

Alongside identifiers and timestamps, store the authorization basis suited to the task type. User-delegated tasks require checking delegation validity at execution time per policy. Tasks fulfilling system obligations require tightly scoped service authority. Never copy user session tokens into queues and treat them as indefinitely valid rights.

## 9. Durably Persisting Failures and Escalation Requests

A common design mistake:

```java
// Wrong example: gap between state update and notification.
jobRepository.markActionRequired(jobId);
notificationClient.sendAlert(jobId);
```

If the process stops after the first line, the job may never be alerted. If the alert fires first and state fails to save, operators see an alert mismatched with stored data.

When job states and escalation cases share a database, use transactions paired with an outbox. The pseudocode below illustrates the protocol only; repositories, constraints, and clock sources must be implemented for your actual database.

```java
FailureDecision recordFailure(TrustedWorker worker, FailureReport report) {
    requireAuthenticatedWorker(worker);
    ValidatedFailure evidence = validateFailureEvidence(report);

    return transaction.run(() -> {
        Job job = jobs.lockForUpdate(report.jobId());
        Instant now = databaseClock.currentInstant();

        // Atomically verify owner, generation, lease, and state.
        job.requireCurrentExecution(
            worker.id(), report.attemptId(), report.generation(), now
        );

        // Never use raw exceptions or retryable flags from user payloads.
        FailureDecision decision = policy.decide(job, evidence, now);
        failures.appendAttemptEvidence(job, evidence, now);
        job.applyFailureDecision(decision, now);

        if (decision.requiresEscalation()) {
            // At most one open case for the job and current handling cycle.
            EscalationCase incident = cases.openOrUpdate(job, decision, now);
            outbox.appendUnique(
                incident.id(), incident.notificationRevision(),
                "JOB_ESCALATION_REQUIRED"
            );
        }

        audit.appendFailureDecision(worker, job, decision, now);
        return decision;
    });
}
```

Conditions to clarify:

- Run ownership includes worker, `attemptId`, generation, unexpired lease, and a state allowing failure reporting. Checking `jobId` alone is insufficient.
- Reclaim, lease-expiration, and job-completion flows must obey the same locking or conditional-update protocol.
- Database unique constraints must prevent two open cases for the same chosen scope. Checking "insert if absent" via queries fails under concurrent transactions.
- Notification event keys must distinguish valid escalation tiers or revisions. Deduplication must not accidentally suppress the next escalation-tier alert.
- Failures writing the outbox, case, or audit inside the transaction must roll back related changes under this model.
- Sending notifications happens post-commit via a retrying outbox publisher; never hold transactions open to call notification services.

Outbox messages may be delivered multiple times. Receivers need proper deduplication while the central record accurately reflects the open case, assigned owner, and next review timestamp.

If a report from a stale worker is rejected, do not conclude from that rejection that no external effect occurred. That evidence may still need saving via a separate audit channel for reconciliation, without letting the stale worker arbitrarily overwrite current job outcomes.

## 10. Detecting Jobs That Do Not Report Failures

Not every failure passes through an exception handler. Workers can be killed, deadlock threads, or never receive messages.

Independent monitoring is needed to detect:

- Claimed jobs not progressing toward completion criteria in reasonable time.
- Expired leases, orphaned runs lacking valid owners, or missed update heartbeats.
- Jobs queued too long even without failed runs.
- `RECONCILE_PENDING` or `ACTION_REQUIRED` states without an owner or past review deadlines.
- Backlogged outboxes or notification channels, or open cases left unacknowledged.
- Final business criteria unmet even while workers still send heartbeats.

Heartbeats prove only that a process is alive at some level. A worker can emit steady heartbeats while looping infinitely on the same step. For long jobs, monitor meaningful progress, milestones, or per-stage maximum durations.

Watchdogs must also update states via atomic protocols. When a watchdog tries to mark a lease expired right as the worker completes, only one valid transition may win. Never let a watchdog overwrite `COMPLETED` with a failure based on stale reads.

Detection needs appropriate independence. If the alert emitter uses the same broken queue, build backlog checks or pre-designed fallback channels; never equate "called send function" with "alert arrived."

## 11. Handling Uncertain External Outcomes

This is where error handling most easily turns into a business logic violation.

Example:

1. Worker sends a refund using business key `refund-208`.
2. Provider receives and executes the refund.
3. Response is lost; worker times out.
4. If the system generates `refund-209` and sends it as a new command, the customer may be refunded twice.

Safe handling depends on the receiver's contract:

- Preserve the same obligation identifier and idempotency key for the same effect.
- Query status or reconcile via stable identifiers if the target service supports it.
- Verify the receiver's key retention period and deduplication guarantees; never assume infinite validity.
- Never infer "not executed" from an absent result if the target system has visibility lag or settlement windows.
- Escalate when status cannot be determined reliably within allowed timeframes.

A transactional outbox ensures intent and events commit together in the local database. It does not turn the local transaction and external effect into one atomic commit, nor guarantee the external effect runs once.

When compensation is required, compensation is a new business operation with its own conditions and authority. Never delete old transactions or manually flip statuses to succeeded to erase unknown outcomes.

## 12. Manual Remediation Remains a Business Command

Operational UIs should expose actions with explicit business semantics, such as:

- Request reconciliation under the same obligation identifier.
- Rerun a step after verifying conditions and deduplication mechanisms.
- Record an external outcome verified with evidence.
- Execute a compensating action via an approved workflow.
- Cancel unexecuted portions if policy permits and uncertain effects are resolved.

Every action must check:

1. **Object-level permissions:** which organizational units, obligation types, and limits may this operator handle?
2. **State and version:** is the job still in a permitted state, or did someone else already handle it?
3. **Approval:** does changing prices, adjusting amounts, or bypassing a rule require an independent approver?
4. **Idempotency:** does clicking twice or resending after a disconnect create a second effect?
5. **Deadlines:** does the action still fit the obligation and current business conditions?
6. **Evidence:** are the reason, operator, approver, and verification outcome durably persisted?

Editing payloads and replaying must be treated as a new command or an amended version requiring re-approval. Never carry over old approval evidence after changing amounts, recipients, or object scope.

Never allow a bare "mark as succeeded" button without evidence criteria. If recording an externally verified outcome is needed, use a dedicated authorized action referencing evidence with explicit state-transition constraints.

## 13. Preventing Abuse of Escalation Mechanisms

### 13.1. Alert Flooding to Mask a Critical Failure

An abuser can submit requests causing the system to spawn thousands of invalid jobs. If every job fires an urgent alert, operations teams can miss a stuck access-revocation job.

Classify input errors, curb creation of invalid jobs, apply source-based rate limits, and aggregate correlated failures. However, notification rate limiting must never drop unhandled cases or hide a major invariant violation.

### 13.2. Using Retries to Bypass Approvals or Limits

A failure must never reset consumed limits without knowing actual effects. Escalating to operations also grants no implicit permission to edit amounts, swap recipients, or skip approval steps.

Retry budgets should bind to stable obligations and appropriate timeframes. DLQ replays or worker switches must not mint a fresh infinite budget for the same obligation.

### 13.3. Controlling Handling via Error Content

Job names, notes, and portions of error messages may contain user-controlled data. Never parse strings like "critical," "retryable," or "approved" out of those fields to decide severity, actions, or permissions.

Use structured error codes, evidence from trusted adapters, and server-side policies. Encode error text appropriately for UI display; never execute commands embedded in logs or alert bodies.

### 13.4. Data Leakage Through Alerts and Handling Consoles

Alerts may carry safe identifiers, obligation types, deadlines, and links to access-controlled cases. Avoid putting tokens, secrets, payment details, or full sensitive payloads into channels viewed by broad audiences.

Knowing `caseId` or `jobId` does not grant permission to read the case. APIs for viewing, claiming, remediating, and closing cases must all check unit and object scope.

## 14. Running Scenario: A Timed-Out Refund

Suppose job `job-614` processes refund obligation `refund-208` for `tenant-17`.

1. Worker claims the run with the current `attemptId` and generation. It verifies business rules, authority, and deduplication locks before the effect point.
2. Worker sends the command to the provider, then times out. The adapter determines the request may have arrived, classifying it `EXTERNAL_OUTCOME_UNKNOWN`.
3. System moves the job to `RECONCILE_PENDING`, storing run evidence and a reconciliation schedule. If policy requires immediate escalation, the case and outbox commit in the same transaction.
4. A reconciliation task queries using `refund-208`. If the provider does not yet expose sufficiently certain status, the system keeps the outcome unknown.
5. Near the deadline or beyond allowed reconciliation time, the case escalates and routes to the payment operations team. Claiming the case does not create a new refund command.
6. An operator verifies the transaction completed. A controlled recording command updates the job result and stores the evidence reference; no second payout is sent.
7. Only once business completion conditions are confirmed and related obligations handled is the case resolved.

If reliable evidence shows the command never created an effect and business conditions still hold, the system may allow retries per the deduplication contract. If duplicate refunds are detected, route into invariant-violation handling and appropriate compensation rather than treating reconciliation as succeeded and immediately closing the case.

## 15. Testing Failure Scenarios and Logic Attacks

Tests must inspect business state, effect counts, limits, cases, and durable events. Checking alert counts or exception counts alone does not prove correctness.

| Scenario | Result to Prove |
| --- | --- |
| Transient error within budget | Retries per policy without escalating permissions or changing obligation |
| Non-retryable business error | Does not loop infinitely; denies or escalates per policy |
| Approaching deadline with retries remaining | Escalates by deadline, not purely by attempt count |
| Timeout after receiver executed | Creates no second effect; routes through reconciliation |
| Receiver query visibility lag | Does not conclude unexecuted solely from an absent lookup result |
| Message redelivered after `ACTION_REQUIRED` | Does not automatically re-run stopped path |
| Two workers concurrently report failure | One valid transition; no unintended duplicate cases or events |
| Stale worker reports failure after generation bump | Does not overwrite newer state; evidence handled via proper channel |
| Worker dies before reporting failure | Watchdog detects stuck obligation and triggers handling |
| Heartbeats continue without progress | Detects business deadline or stage timeout |
| Watchdog races job completion | Does not overwrite completed result with stale data |
| Outbox write fails | Related transaction does not commit an escalation state missing its event |
| Process crashes after commit, before alert send | Outbox publisher can still dispatch from durable data |
| Notification channel broken or unacknowledged | Case stays open with backlog tracking and escalation path |
| Operator acknowledges without resolving | Does not auto-close case or mark job succeeded |
| User from another unit guesses `jobId` or `caseId` | Cannot read or modify out-of-authority cases |
| Remediation action submitted twice | One effect; consistent receipt subject to read permissions |
| DLQ replay after altering amount | Cannot reuse old approval for modified payload |
| Closing parent incident with unknown child jobs | Does not drop child jobs' reconciliation obligations |
| Flood of failing jobs from abusive data | Does not drop or indefinitely delay critical alerts |

For concurrency tests, use synchronization points to force exact orderings of lease acquisition, lease expiration, generation bumps, failure reports, and commits. For deadlines, use controllable clocks to test before, at, and after thresholds. Never rely on arbitrary sleeps to assume races do not exist.

For external integrations, separately simulate "effect created but response lost" and "no effect created." If tests only inject generic timeouts and always let retries succeed, they miss the single biggest duplicate-refund risk.

## 16. Decisions to Finalize Before Production

A concrete escalation design must answer:

1. What are the business completion criteria for each job type, and what evidence confirms them?
2. Which errors are retryable, which require reconciliation, and which require immediate escalation?
3. Where are original deadlines, retry budgets, and impact thresholds stored and enforced?
4. Who owns cases, who backs them up when unacknowledged, and when must tiers escalate?
5. What detects stalled jobs, dead workers, or live heartbeats making no progress?
6. Are failure states, escalation cases, and notification requests persisted atomically?
7. How are stale workers, stale messages, and duplicate manual actions blocked from creating extra effects?
8. What may remediators do on each object, and which actions require separate approval?
9. What criteria allow resolving a case while preserving unfinished obligations?
10. When the escalation mechanism itself fails, how does the system detect and continue handling it?

Failure escalation keeps the system accountable for business obligations when automation is no longer safe enough. Its value lies in halting dangerous paths accurately, preserving proper evidence, and driving next decisions within defined authority boundaries.
