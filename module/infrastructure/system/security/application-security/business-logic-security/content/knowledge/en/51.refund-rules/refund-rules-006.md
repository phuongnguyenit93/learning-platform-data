# Refund timing

In the **Refund Rules** chapter, time is part of business execution authority: customers may submit refund requests within one defined window, staff must complete approval before another milestone, and workers may only dispatch a refund command while it remains valid. If milestones are conflated, users can backdate requests past deadlines, retries can spawn new refunds, or slow jobs can refund money after an instruction was revoked.

This lesson uses a hypothetical commerce system to protect timing rules with business invariants, state machines, object-level permissions, transactions, idempotency, and schedule testing. Time intervals in the examples are illustrative policies, not legal regulations or specific payment provider deadlines.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish request-submission windows, refund-eligibility moments, approval deadlines, provider dispatch windows, and when recipients actually see funds.
- Identify authoritative time sources, start anchors, exact-deadline boundary rules, and policy versions to persist.
- Preserve rights of validly accepted requests without bypassing subsequent execution conditions.
- Block races among refunding, instruction cancellation, approval expiration, and concurrent flows sharing refund budgets.
- Handle timeouts, retries, and late callbacks without releasing budget or creating duplicate refunds.
- Design controlled time tests instead of relying on wall-clock time or `sleep`.

## 2. Refund timing is not a single refundAt column

A refund chain involves multiple distinct events:

```text
Payment is captured
  -> goods are delivered
  -> customer opens refund request
  -> returned goods or evidence is confirmed
  -> staff approves refund obligation
  -> system reserves budget and creates instruction
  -> worker sends instruction to provider
  -> provider confirms outcome
  -> recipient can use funds per payment rail
```

These events do not necessarily occur together. A request may be accepted on time yet processed past the window; a provider may have executed even if the application timed out; a "refund accepted" response does not prove money has appeared in the recipient's account.

| Milestone | Business question |
|---|---|
| `capturedAt` | Are there collected funds eligible for refund consideration? |
| `eligibilityAnchorAt` | Which event starts the request-intake window? |
| `caseAcceptedAt` | When was the request accepted by the system under timing rules? |
| `caseDeadlineAt` | When does the right to initiate a request expire under this policy? |
| `evidenceDeadlineAt` | If applicable, by when must sufficient evidence be provided? |
| `approvedAt` | When was the refund obligation or instruction approved? |
| `approvalExpiresAt` | Is the execution approval still valid to begin the effect? |
| `scheduledAt` | When does the system plan to start execution? |
| `providerLatestSubmitAt` | Does the integration impose a final cutoff for sending this operation type? |
| `submittedAt` | When did the application send or record sending per integration semantics? |
| `providerCompletedAt` | Which event did the provider confirm complete, and at what time? |
| `customerPromiseDueAt` | Which operational commitment must be tracked for the customer? |

Not every system has all milestones. Every milestone present in the model must have a clear source and meaning; never use one timestamp to answer all questions.

## 3. Designing a concrete timing policy

### 3.1. Illustrative policy

Choose the following rules for this lesson:

- Return-based refund requests may only be opened after a verified delivery event.
- The request-opening window lasts **14 periods of 24 hours** from the accepted delivery anchor, with an exclusive upper bound.
- The backend evaluates deadlines at `decisionTime` obtained from the chosen server time source after locking the target object.
- Timely requests may sit awaiting evidence or return inspection; they are not yet treated as approved refunds.
- Evidence verification may complete after `caseDeadlineAt` without turning the original request into a late submission. If an evidence deadline exists, that is a separate milestone fixed for the case.
- Create a refund instruction only when evidence, permissions, approval, and budget are all satisfied.
- Execution approvals may have their own expiration. An unsent instruction expiring does not automatically erase a recognized obligation; re-approval or workflow handling is required.
- Once an operation may have reached the provider, never release budget solely due to expiration, lost lease, or timeout.

This is one concrete product choice. Another product might evaluate durable intake time rather than decision time, or use a different start anchor; do not mix options within the same flow without explicit explanation.

### 3.2. Expressions clear enough to test

Under the illustrative policy:

```text
caseDeadlineAt = eligibilityAnchorAt + Duration.ofDays(14)

timelyNewCase = eligibilityAnchorAt <= decisionTime
            AND decisionTime < caseDeadlineAt
```

In this expression, 14 days means 14 times 24 hours. It does not automatically mean 14 local calendar days or 14 business days.

A timely case only satisfies the timing condition to open the workflow. Executing a refund requires additional conditions:

```text
mayCreateRefundInstruction = actorMayActOnCase
                         AND caseWasAcceptedUnderApplicablePolicy
                         AND requiredEvidenceIsSatisfied
                         AND currentExecutionApprovalIsValid
                         AND refundBudgetIsAvailable
                         AND paymentAndProviderRulesAllowExecution
```

Do not collapse everything into `now < deadline && isAdmin`. Staff authority does not make budget valid or turn an unknown-outcome transaction into unexecuted.

### 3.3. Example of a timely request inspected after the deadline

```text
Verified delivery anchor:   2026-04-03T03:00:00Z
Case opening deadline:      2026-04-17T03:00:00Z
Case accepted:              2026-04-16T10:00:00Z
Evidence verified:          2026-04-18T04:00:00Z
```

The case was opened inside the window. When verifying evidence on the 18th, do not re-run the "open new case before the 17th" condition and reject the existing case. Instead, check state, any evidence deadline, the finalized policy, and the corresponding execution conditions.

Conversely, simply sending a self-declared `requestedAt = 2026-04-16` body on the 18th does not prove the case was accepted on time.

## 4. Time sources and start-anchor data

### 4.1. Do not let clients dictate the past

Clients must not establish decisive fields themselves:

```json
{
  "requestedAt": "<caller self-declared timestamp>",
  "deliveredAt": "<self-declared delivery anchor>",
  "deadlineAt": "<self-chosen deadline>",
  "approvedAt": "<self-declared approval time>",
  "forceEligible": true
}
```

Some client-sent fields may help explanation, yet must be marked as declared content and never replace authoritative time sources.

Derive delivery or return-receiving anchors from verified events mapped to the exact order, shipment, or line item. Do not use an unauthenticated callback or arbitrary metadata to extend the refund window.

### 4.2. Distinguishing event occurrence time from event receipt time

A delivery message may arrive late. Policy must decide whether to use:

- Actual delivery time per accepted evidence.
- Time the system confirmed delivery.
- Or another clearly defined milestone.

Do not pick whichever milestone is most favorable per request. Store provenance—event source, identifier, version, and receipt timestamp—to explain how the deadline was calculated.

If the original anchor is corrected, do not silently recompute and erase an already-accepted case. Record the change and assess impact per policy, especially when the prior decision relied on wrong data.

### 4.3. Decision time must match the system's promise

In the example, a request forced to wait for a lock past the deadline may be rejected even if it reached the server before the deadline. That is a consequence of choosing `decisionTime` after locking.

If the product wants to guarantee "reaching the system before the deadline is enough," it needs a durable, authenticated intake point with deduplication identifiers and trusted server time. A load balancer timestamp or client header does not satisfy that requirement on its own.

For database or framework APIs used to read time, verify whether they return time at call time or transaction start time. Do not name a function `now()` and assume it always reflects time after waiting for locks.

### 4.4. Precision and clocks

Choose consistent storage and comparison precision, such as milliseconds. If the application compares nanoseconds while the database rounds to another unit, boundary behavior may disagree with tests.

Services must standardize time sources and monitor clock skew appropriately. Never use UI remaining-time displays as authorization evidence. Countdowns are merely estimates; the backend decides on authoritative data.

## 5. Durations, calendar days, and business days

These three expressions differ:

| Rule | Interpretation |
|---|---|
| 14 times 24 hours | Add a fixed duration to an instant |
| End of the 14th day in policy timezone | Compute using local date, cutoff time, and defined timezone |
| 14 business days | Use managed working calendars, holidays, and counting rules |

If choosing local calendar days, handle date rollovers, day lengths, and offset changes per supported timezone rules. Do not assume every calendar day everywhere equals 24 hours.

If choosing business days, define whether the start day counts, daily cutoff time, and which holiday calendar applies. The phrase "within three business days" is insufficient to write an exact addition without those definitions.

Store:

```text
timingPolicyVersion
eligibilityAnchorAt
anchorSourceRef
policyTimeZone, if policy depends on timezone
businessCalendarVersion, if business calendar applies
computedDeadlineAt
deadlineBoundaryRule
```

Persisting the finalized deadline prevents re-interpreting old orders with new configuration. If changes are allowed to apply retroactively, that must be a separate versioned and audited decision.

## 6. Business invariants on refund timing

| Invariant | Typical protection |
|---|---|
| New cases evaluated against exact anchor and policy | Server-computed deadline, verified anchor source |
| Replays do not refresh `caseAcceptedAt` or deadline | Idempotency and case scope identifiers |
| Timely accepted cases are not treated as new due to slow workers | Persist initial decision and separate deadlines |
| Expired approvals cannot start new effects | Time checks and atomic execution claiming |
| Pending cases do not automatically become certain refund obligations | State machine for evidence and approval |
| Possibly dispatched instructions are never lost or arbitrarily released | Operation ID, unknown state, and reconciliation |
| Succeeded refunds plus reserved amounts never exceed permitted limit | Shared ledger and transactions across refund flows |
| Late callbacks are not ignored merely because local deadline passed | Apply financial truth to the exact operation |
| Work expiration does not erase recognized obligations | Separate obligations from execution instructions |

No single `if (now < refundDeadline)` protects the entire chain. Each invariant must bind to a specific decision point and synchronization mechanism.

## 7. Separating refund cases, obligations, and execution instructions

### 7.1. Three objects with different lifetimes

```text
RefundCase
  Request, item scope, timing policy, and evidence.

RefundObligation
  Amount recognized as owed per business decision.

RefundInstruction
  An instruction to execute a refund via a specific method/provider.
```

A timely case may be rejected after evidence inspection. A recognized obligation may need a new instruction if an unsent instruction's approval expires. An instruction that reached the provider may still await verification after a worker lease expires.

Do not share one `expiresAt` column across all three objects. Expiration consequences differ too: stop accepting new cases, request additional evidence, re-approve instructions, or escalate to operations.

### 7.2. Illustrative state machine for cases

```mermaid
stateDiagram-v2
    [*] --> PENDING_EVIDENCE: Open case within window
    PENDING_EVIDENCE --> UNDER_REVIEW: Sufficient evidence to evaluate
    PENDING_EVIDENCE --> REJECTED: Conditions unmet per policy
    UNDER_REVIEW --> APPROVED: Recognize refund obligation
    UNDER_REVIEW --> REJECTED: Rejection decision
    APPROVED --> CLOSED: Obligation handled per policy
```

`APPROVED` does not mean funds have reached the recipient's account. `CLOSED` must have a clear definition, never used to mask a still-outstanding refund obligation.

### 7.3. Illustrative state machine for instructions

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Obligation and valid execution approval exist
    RESERVED --> SUBMISSION_CLAIMED: Atomic claim before calling provider
    RESERVED --> CANCELED_BEFORE_SUBMISSION: Cancelled before claim per policy
    RESERVED --> REVIEW_REQUIRED: Unsent instruction expired or lost conditions
    SUBMISSION_CLAIMED --> SUBMITTED: Evidence provider accepted per integration
    SUBMISSION_CLAIMED --> UNKNOWN: External effect unknown
    SUBMITTED --> SUCCEEDED: Appropriate completion evidence
    SUBMITTED --> UNKNOWN: Needs further reconciliation
    UNKNOWN --> SUCCEEDED: Reconciliation confirms refunded
    UNKNOWN --> FAILED_FINAL: Confirmed final outcome did not execute refund
```

The diagram does not list every provider scenario. Use `FAILED_FINAL` only when evidence and the integration contract suffice to conclude it; isolated HTTP errors or timeouts do not carry that meaning.

## 8. Transaction when accepting a request on time

### 8.1. Choosing a provable decision point

In the example, opening a case executes inside one transaction:

1. Lock the target object or refund scope under review.
2. Check permissions by tenant, order, and item scope.
3. Resolve replays or existing cases before evaluating a new case.
4. Obtain `decisionTime` per chosen source and semantics.
5. Load suitably versioned policy and anchor.
6. Check window and state.
7. Write case, timing decision, idempotency, audit, and outbox if applicable.

If the transaction rolls back, no case was accepted. Do not write a separate log saying "opened on time" and use it as evidence in place of committed data.

### 8.2. Pseudocode for opening a refund case

This is pseudocode illustrating check ordering, not directly compilable Java:

```java
RefundCaseReply openRefundCase(
        AuthenticatedActor actor,
        OrderId orderId,
        OpenRefundCaseCommand command,
        String idempotencyKey) {

    validateAllowedFieldsAndLimits(command, idempotencyKey);

    return transactions.execute(() -> {
        Order order = orders.lockByTenantAndId(actor.tenantId(), orderId)
                .orElseThrow(this::notFound);
        authorization.requireCanRequestRefund(actor, order);

        RequestScope scope = scopeFor(actor, "OPEN_REFUND_CASE", idempotencyKey);
        Fingerprint fingerprint = fingerprintOf(orderId, command);

        StoredRequest previous = idempotency.find(scope);
        if (previous != null) {
            requireSameFingerprint(previous, fingerprint);
            return previous.originalReplyOrProcessingReply();
        }
        idempotency.claimWithUniqueConstraint(scope, fingerprint);

        RefundScope refundScope = scopes.resolveAndValidate(order, command.items());
        RefundCase existing = cases.findCaseForSameAcceptedRequestScope(refundScope);
        if (existing != null) {
            RefundCaseReply reply = replyForExistingCase(existing);
            idempotency.complete(scope, reply);
            return reply;
        }

        order.requireVersion(command.expectedOrderVersion());
        TimingPolicy policy = policies.forRefundScope(order, refundScope);
        VerifiedAnchor anchor = anchors.loadForScope(order, refundScope);
        Instant decisionTime = databaseClock.currentDecisionTime();

        policy.requireMayOpenCase(order, refundScope, anchor, decisionTime);

        RefundCase created = cases.createPendingEvidence(
                refundScope, policy.snapshot(), anchor,
                decisionTime, policy.computeCaseDeadline(anchor));

        audit.recordCaseAccepted(actor, created);
        outbox.appendCaseOpenedIfNeeded(created);

        RefundCaseReply reply = accepted(created.id());
        idempotency.complete(scope, reply);
        return reply;
    });
}
```

Details to clarify when implementing:

- `resolveAndValidate` disallows line items from other orders, negative quantities, duplicate lines, or already-processed item portions reused outside policy.
- Case scope must reflect partial cancellation/refund models; do not assume only one case per order for all needs.
- Requests with different reasons or scopes must not silently overwrite an old case. Contracts may return the existing case or report an appropriate conflict.
- Unique constraints or business locks prevent two requests from both accepting a scope where duplicates are disallowed.
- Locking only the order suffices only if all parties modifying related data respect the same protocol. Protect anchors, scopes, or dependent versions per actual model.
- If a unique conflict aborts the transaction, roll back and re-read per database protocol; never continue a broken transaction.

## 9. Retries must not regenerate time

### 9.1. Same intent preserves the original decision

Suppose a case was accepted at `02:59:59Z`, deadline is `03:00:00Z`, yet the response was lost. The client retries with the same key at `03:01:00Z`.

After verifying current permissions and fingerprint, the server returns the saved result. Do not evaluate this as a new late request, and do not create a new case with `caseAcceptedAt = 03:01:00Z`.

The idempotency response can be the initial response. Clients read the status endpoint to see which step the current case has reached. Document that contract clearly.

### 9.2. New keys do not restart the window

Users may intentionally send a new key each time, change the reason, or close/reopen requests. Deadlines still rely on the anchor and policy of the original scope, unless a genuinely new business flow is defined.

Do not calculate `caseDeadlineAt = now + 14 days` every time a user opens the screen or retries. Also do not let repeated delivery events generate a new anchor to extend the deadline.

### 9.3. Awaiting evidence does not mean waiting forever by default

If policy has `evidenceDeadlineAt`, persist that milestone when finalizing and define extension authority. Retrying or re-uploading the same evidence does not automatically refresh the deadline.

Upon expiration, transition the case per defined rules and record the decision. Do not assume every case opened on time must be refunded even if evidence conditions were never met.

## 10. From approved obligation to provider dispatch time

### 10.1. Check current conditions without erasing past decisions

When approving execution, the backend must check:

- The case was accepted under the appropriate policy and has no terminal decision disallowing execution.
- Mandatory evidence is confirmed and not altered out of process.
- The approver has permission for the payment/case and does not violate separation-of-duties conditions if policy requires them.
- Amount, currency, refund method, and original payment account are determined server-side.
- Prior or in-flight refunds are accounted for in the budget.
- Approval and provider conditions remain suitable for creating an instruction.

This checks new execution conditions, rather than intentionally re-running the old case-opening window against a new `now`.

### 10.2. Execution claiming and approval expiration must contend atomically

A claim operation may use row locking or a conditional update. The SQL below is illustrative only:

```sql
UPDATE refund_instruction
SET state = 'SUBMISSION_CLAIMED',
    claimed_at = :trusted_decision_time,
    execution_version = execution_version + 1
WHERE tenant_id = :trusted_tenant_id
  AND id = :instruction_id
  AND state = 'RESERVED'
  AND approval_expires_at > :trusted_decision_time
  AND version = :expected_version;
```

Verify exactly one row was updated. Other conditions such as dispatch schedules, provider constraints, and budgets must also be protected in the actual protocol; this SQL alone is not a complete refund engine.

Cancellation or moving expired instructions to review must contend on the same state/version. If a worker claimed first, it must not be treated as an instruction guaranteed not to have dispatched.

### 10.3. Specify up to which step an approval remains valid

Choose the semantics: does approval permit claiming before the deadline, or require another execution point to also occur before the deadline. In the example, it permits accepting dispatch intent before the deadline. Post-claim instructions remain subject to dispatch limits and separate staleness controls.

If a worker stalls long after claiming, do not treat an old approval as an unlimited right to send. You can enforce `latestStartAt` or pre-dispatch checks. When sending is no longer safe, transition appropriately without automatically releasing an unclear effect.

You cannot guarantee the provider receives a request before an absolute timestamp solely by reading a local clock before making an HTTP call. Network latency and external processing must be factored into the design, alongside receipt evidence and near-deadline behavior.

## 11. Refund budget while pending

For a payment and currency, let:

```text
C = total verified captures available for refunding
S = total succeeded refunds
R = total amount reserved for unfinalized refund instructions,
    including unknown-outcome operations

available = C - S - R
S + R <= C
```

Creating a new instruction must simultaneously satisfy the case's recognized amount and remaining budget. All refund flows such as returns, order cancellations, and manual support must share an appropriate limiting mechanism.

Example:

```text
Captured:                           480,000 VND
Succeeded refunds:                   80,000 VND
Instruction in UNKNOWN:             100,000 VND
Unclaimed/unreserved budget:        300,000 VND
```

Do not grant a new `400,000 VND` refund by treating the unknown instruction as expired and adding `100,000 VND` back. The provider may already have refunded that amount.

When a refund succeeds, move the corresponding portion from `R` to `S` in the same transaction; do not both keep it in `R` and add to `S` without closing the reservation. Release per policy only when conclusive evidence confirms no refund occurred.

Local budgets must not be used to hide actual transactions. If a provider is discovered to have refunded unexpectedly or exceeded limits due to another execution path, still record reality and escalate to reconciliation; do not drop callbacks just to make the formula look right.

## 12. Timeouts, leases, and late callbacks

### 12.1. Lease expiration does not mean the provider has not acted

Worker A might send a refund and lose connectivity. A's lease expires, and worker B picks up the job. If B creates a new operation and resends, the customer could receive two refunds.

Leases coordinate local processing rights. They do not revoke requests that already reached the provider and do not prove the effect did not occur.

Retries of the same obligation must preserve identifiers such as `refundOperationId`, amount, currency, and accepted destination method. If the provider supports idempotency, reuse the key per integration contract. If reliable deduplication or lookup is unavailable, escalate to reconciliation instead of blindly resending an unknown-outcome operation.

### 12.2. Do not release budget because a job aged out

A task may be marked expired by a scheduler or moved to a dead-letter queue. That is a job-processing status, not proof the refund failed finally.

If the effect may have been sent, preserve the obligation and appropriate budget, record unknown status, and reconcile. Releasing after failure requires evidence that the operation can no longer produce a refund under the provider contract.

### 12.3. Safe cancellation before dispatch requires a real barrier

If the instruction is still in `RESERVED` and cancellation wins the atomic update before worker claim, the unsent instruction can be cancelled per policy and the reservation handled accordingly.

If an old worker already held execution authority, merely flipping a table flag or letting the lease expire is insufficient. Prove that worker can no longer issue commands under the active protocol. A fencing token protects only the target resource if that side actually validates the token; it does not invalidate an already-sent HTTP request.

### 12.4. Callbacks after deadlines can still be reality

If an authenticated callback reports refund success after `approvalExpiresAt` or `customerPromiseDueAt`, do not ignore it merely because local deadlines passed.

Map to the right operation, cross-check amount/currency/provider scope, deduplicate by actual refund transaction, and update the ledger. Signs of late execution require audit and investigation, yet do not alter the fact that funds moved per evidence.

A stale failure callback must not overwrite confirmed success. If information conflicts, query and reconcile rather than picking whichever message arrived last.

## 13. Payment, provider, and refund-method constraints

### 13.1. Uncaptured funds may require a different business operation

If funds are only authorized, the right operation may be voiding the authorization per integration capabilities, not creating a refund as for captured funds.

Do not assume every provider requires waiting for settlement before refunding, nor assume every freshly captured payment is immediately refundable. Technical conditions and windows must come from the specific integration's contract, modeled as trusted policies or capabilities.

Captures may arrive late after order cancellation. Record the actual collection and create an appropriate handling obligation; do not treat "no money at cancellation time" as proof no refund will ever be needed.

### 13.2. Provider dispatch deadlines differ from customer request rights

A customer may have a validly accepted case while the original method no longer allows dispatching a refund via normal technical rails. Do not automatically conclude the obligation disappeared.

Route to an approved handling workflow with beneficiary verification and duplicate prevention. Do not let customers swap the destination account via a request field and disburse funds unchecked.

If `providerLatestSubmitAt` exists, calculate processing schedules, alerts, and retry caps appropriately. An operational buffer reduces near-cutoff risk, yet is not an absolute guarantee of external receipt time.

### 13.3. Separating provider processing time from customer fund availability

A provider may distinguish command acceptance, processing completion, and other milestones. Display only what evidence actually supports.

For example, `SUBMITTED` can be phrased as "refund request submitted"; `SUCCEEDED` must be defined per integration. Never use this status to claim "money is in your account" if the system lacks data proving that milestone.

Operational commitments or estimates must clearly state their starting anchor and calculation method. If overdue, open support handling and reconciliation; never issue a second refund merely because the customer has not yet seen the money.

## 14. Exception permissions and timing audits

### 14.1. Exceptions do not mean editing the clock

If policy allows staff to accept late cases, use a dedicated permission and command, such as `refund.case.accept_late`. Record the exception decision, actor, reason, approval, and specific scope.

Do not edit `caseAcceptedAt` into the past to pretend the request was on time. Do not edit delivery anchors or policy versions just to pass a check.

Permission to accept a late case does not authorize refunding past collected funds, changing recipients, or bypassing unknown provider states. Those invariants require separate protection.

### 14.2. Data to trace

```text
tenantId, orderId, refundScopeId, refundCaseId
refundObligationId, refundInstructionId, refundOperationId
actorId, actorType, approvalId
timingPolicyVersion, anchorSourceRef, eligibilityAnchorAt
caseAcceptedAt, caseDeadlineAt, evidenceDeadlineAt
approvedAt, approvalExpiresAt, scheduledAt, claimTime
submittedAt, providerCompletedAt, receivedAt, recordedAt
amount, currency, reservationId, providerRefundId
decision, reasonCode, stateBefore, stateAfter, version
```

Not every event carries all fields. Explicitly note each milestone's source and distinguish when the provider says an event occurred from when the application received the message.

Audits must share transactions with critical decisions when within the same data scope, or have an equivalent defined durability mechanism. Do not log secrets, tokens, or full payment instrument data into audits.

## 15. API contracts and user experience

An API flow may separate:

```text
POST /orders/{orderId}/refund-cases
  -> open case and return intake decision

POST /refund-cases/{caseId}/evidence
  -> supplement evidence per deadline and permissions

POST /refund-cases/{caseId}/approvals
  -> authorized command to recognize obligation/approve execution

GET /refund-cases/{caseId}
  -> read case, obligation, and viewable processing progress
```

Every endpoint must check tenant and object-level permissions. Knowing `caseId` or `refundOperationId` does not grant read or execute access.

An open-case response might be:

```json
{
  "refundCaseId": "case_701",
  "caseState": "PENDING_EVIDENCE",
  "caseAcceptedAt": "2026-04-16T10:00:00Z",
  "caseDeadlineAt": "2026-04-17T03:00:00Z",
  "refundExecutionState": "NOT_CREATED"
}
```

Do not phrase this as "refunded" merely because the case opened. If returning evidence deadlines or provider progress, use separate fields with clear semantics.

Illustrative business error codes:

- `REFUND_CASE_TOO_EARLY`: start anchor not yet present or window not yet open.
- `REFUND_CASE_DEADLINE_PASSED`: new request missed intake deadline.
- `REFUND_EVIDENCE_REQUIRED`: conditions still missing to evaluate obligation.
- `REFUND_APPROVAL_EXPIRED`: execution re-approval handling required.
- `REFUND_OPERATION_UNRESOLVED`: an operation with possible external effect still exists.
- `REFUND_PROVIDER_WINDOW_UNAVAILABLE`: requested execution rail unavailable.
- `REFUND_BUDGET_CONFLICT`: current budget insufficient.

Errors should help authorized users know the next step without leaking other customers' payment info. Buttons and countdowns aid UX; the backend still checks all rules on direct requests.

## 16. Testing timing attack scenarios

### 16.1. Scenario matrix

| Scenario | Test approach | Outcome to prove |
|---|---|---|
| Before window opens | Open case before valid anchor | Not accepted as timing-eligible |
| Before deadline | Set clock just before cutoff at chosen precision | New case evaluated per boundary rule |
| Exactly at deadline | `decisionTime == caseDeadlineAt` | Rejected in example using exclusive upper bound |
| After deadline | Open new case past deadline | Cannot backdate via request |
| Wrong client clock | Change timezone or device clock | Does not affect backend decision source |
| Spoofed delivery anchor | Send `deliveredAt` or unauthenticated callback | Does not create authoritative anchor |
| Duplicate delivery event | Replay same event | Does not refresh anchor or deadline |
| Waiting for lock past deadline | Request arrives early, evaluated late | Behavior matches published decision-point policy |
| Clock API with different semantics | Transaction starts before deadline, waits for lock past it | Does not accidentally use stale time if policy requires post-lock time |
| Retry after deadline | Replay key committed before deadline | Returns old case after permission check, does not regenerate time |
| New key for same scope | Resubmit after deadline with different key | Does not extend window or accept duplicate |
| Evidence arrives after case deadline | Timely case, verified afterward | Not evaluated as a new case; separate evidence deadline checked if present |
| Evidence deadline expires | Re-upload to refresh timestamp | Does not auto-extend outside policy |
| Policy config changes | Change duration after case opened | Does not silently re-interpret finalized decision |
| Local calendar | Change dates, offsets, or holidays in fixtures | Computed per exact policy type, not mixing durations with business days |
| Expired approval | Worker claims at or after exclusive boundary | Does not start new effect with expired approval |
| Cancel vs claim race | Run cancel and claim concurrently | One transition wins; never both releases budget and allows send |
| Lease expires after send | Stop worker after provider receives | Does not create new operation or release budget due to lease |
| Late callback | Provider success after local deadline | Fact recorded on exact operation, callback not dropped |
| Duplicate/out-of-order callbacks | Deliver repeatedly and out of order | No duplicate refund, no overwriting success with stale state |
| Two refund flows concurrently | Support and case both reserve budget | Refunded plus reserved never exceeds accepted limit |
| Provider window nearly closed | Slow queue, retries near cutoff | Controlled send/review, no false claim of confirmed refund |
| Customer hasn't seen money | Reports delay after provider success | Reconcile and support, never auto-refund a second time |
| Cross-permission | Use another person's case/payment | Cannot read or alter timeline, cannot send refund |
| Manual exception | Staff accepts late case | Authorized and audited, no backdating or breaching money invariants |

### 16.2. Using simulated clocks and calendars

Inject a controllable clock in tests. Never alter production system clocks and never wait 14 real days to test a deadline.

A minimal scenario:

```text
anchor = T0
deadline = T0 + 14 times 24 hours

clock = deadline - one stored precision unit
  -> open case A, commits successfully

clock = deadline
  -> replay A's key: receives old result
  -> open new case on unused scope: rejected per policy

clock = deadline + one day
  -> verify A's evidence: evaluates A's state and evidence deadline,
     does not run new-case-opening check in its place
```

For business-day calendars, create fixtures for holidays, daily cutoffs, and supported timezones. Verify stored deadlines are not unintentionally re-interpreted when calendar versions change.

### 16.3. Controlling concurrent schedules

Use barriers/latches so the worker and cancel command hit the claim step together:

```text
Schedule A - Cancel before claim:
  1. Cancel wins transition RESERVED -> CANCELED_BEFORE_SUBMISSION.
  2. Worker conditional update fails.
  3. No provider request dispatched for that instruction.

Schedule B - Claim before cancel:
  1. Worker wins RESERVED -> SUBMISSION_CLAIMED.
  2. Cancel can no longer be treated as guaranteed unsent.
  3. Budget not arbitrarily released; outcome coordinated per protocol.
```

Add a simulated provider with pause points before receiving requests, after executing, and before returning responses. Restart workers and deliver callbacks after the scheduler marked the job aged-out to test recovery paths.

### 16.4. Assertions must check money and timing decisions

Beyond HTTP status, verify:

- Anchor, deadline, policy version, and `caseAcceptedAt` were finalized accurately.
- Retries do not increase case count or refresh timelines outside rules.
- An item scope and obligation are not reused twice.
- Instructions are claimed under defined valid-approval conditions.
- No new provider operation is created solely due to timeout or lease expiration.
- Ledger and budget remain accurate before/after duplicate, late, or conflicting callbacks.
- Pending case, recognized obligation, submitted instruction, and refunded money remain distinct.
- Audits explain exceptions, expirations, and recovery decisions.

HTTP call counts may exceed one during a safe retry. What must be proven is that identifiers remain stable and actual refund effects are not doubled.

## 17. Monitoring processing times and backlogs

Useful metrics include:

- Cases nearing evidence deadlines or sitting in review too long.
- Recognized obligations lacking a valid instruction.
- Approvals about to expire before scheduled dispatch.
- Instructions nearing provider cutoffs without processing.
- `UNKNOWN` operations, callback inboxes, or outbox backlogs.
- Gaps between dispatch time, provider confirmation, and customer response milestones.
- Count of late cases accepted via exception and anchor edits.

Every alert should point to a specific obligation and operation. Never treat an "overdue" alert as a command to auto-create a replacement refund.

During prolonged incidents, operational runbooks must distinguish guaranteed unsent, sent, outcome unknown, and succeeded. Staff use authorized commands, approvals, and corresponding audits; never edit timestamps directly to push records back into a sendable state.

## 18. Misconceptions to avoid

| Misconception | Correct understanding |
|---|---|
| There is only one deadline for refunds | Case-opening, evidence, approval, provider dispatch, and SLA commitments differ |
| Sending a request before the deadline guarantees acceptance | Depends on the defined and proven intake/decision point |
| Retries after the deadline must always be rejected | Replays of committed intents return old results after permission checks |
| Opening a case on time guarantees getting refunded | Must still satisfy evidence, permissions, obligation, and budget |
| Approval expiring makes the refund owed disappear | The instruction may need re-approval; obligations have their own lifecycle |
| Lease or job expiration proves nothing was sent | Provider may already have received or executed it |
| Timeout means the refund failed | Outcome may be unknown; keep identifiers and reconcile |
| Provider success means customer definitely sees the money | Conclude only per milestones supported by integration evidence |
| Admins can backdate to grant an exception | Exceptions require separate commands and audits, never falsifying history |

## 19. Practice exercises

### Exercise 1: Defining timing milestones

A product allows opening cases within 14 local calendar days from delivery confirmation, with an end-of-day cutoff. Timely cases have seven days to supplement evidence. After approval, the execution instruction is valid for 30 minutes before claim.

Identify anchor source, timezone, day-counting method, boundary rules, and data to store. Explain why this policy cannot be implemented with a single `14 * 24 hours` addition.

Hint: the numbers are exercise assumptions, not universal deadlines for all systems.

### Exercise 2: Retry after deadline

Case A commits one precision unit before the deadline, yet the client loses the response. Two minutes later, the client retries with the same key; another request uses a new key for the same scope.

Describe authorization, idempotency, business constraints, and the timeline to return. Address the case of a differing payload and the case where the actor had permissions revoked.

Hint: the timely decision is preserved, yet current read permissions must still be checked.

### Exercise 3: Provider refunded but worker crashed

Instruction `refund_op_1` is executed by the provider. The worker crashes before saving the outcome; its lease expires, approval also expires, and the customer reports not seeing the money.

Identify the states to keep, which budget must not be released, how to reconcile, and behavior when a late success callback arrives. Explain why creating `refund_op_2` to "retry faster" is unsafe.

Hint: local expiration cannot undo an effect that already occurred externally.

## 20. Implementation checklist

- [ ] Case-opening authority, refund obligation, and execution instruction are distinct.
- [ ] Anchor, time source, decision point, and exact-deadline boundary rules are clearly defined.
- [ ] Fixed durations, calendar days, and business days are not conflated.
- [ ] Policy version, anchor source, and finalized deadlines are persisted for traceability.
- [ ] Clients never dictate timestamps, deadlines, approval states, or budgets.
- [ ] Permissions by tenant, order, payment, and item scope are enforced on every command.
- [ ] Replays preserve the initial decision; new keys or duplicate events do not refresh windows.
- [ ] Evidence and approvals have separate timing conditions without erasing timely case history.
- [ ] Instruction claiming, cancellation, and expiration contend via the same lock/version protocol.
- [ ] Timeouts, expired leases, and aged-out jobs never auto-release budget or spawn new operations.
- [ ] Late callbacks are reconciled, deduplicated, and ledgered according to financial reality.
- [ ] Provider conditions and customer-facing milestones have accurate semantics.
- [ ] Exceptions are authorized and audited; never backdated to pass checks.
- [ ] Tests cover deadline boundaries, races, retries, clocks, calendars, and crashed processes.
- [ ] Backlog alerts lead to reconciliation or controlled business commands.

Refund timing is protected when the system preserves the exact meaning of each milestone: when a request is accepted, when an obligation is recognized, when an effect may be initiated, and when an outcome is verified. The passage of time can change authority to initiate new operations, yet must never erase history, create duplicate payouts, or drop unresolved obligations.
