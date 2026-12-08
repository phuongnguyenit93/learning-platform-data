# Chargeback state

Chargeback state describes the handling progress of a payment dispute and its related decisions. If a system trusts client-sent states, skips object-level authorization, or mishandles late-arriving events, a case may be wrongly closed, a response may go unsent, or duplicate refunds may be issued for an actively disputed charge.

In the **Chargeback Rules** chapter, this lesson treats the state machine as a mechanism for enforcing business rules. The emphasis is on business invariants, authorization on the exact transaction, transactions, idempotency, and logic-abuse testing.

The states below are an **illustrative internal model**. Naming, processing steps, deadlines, and monetary effects must be mapped to the integrated payment source's contract; no single diagram applies verbatim to every provider or payment method.

After this lesson, you will be able to:

- Distinguish case lifecycle state, merchant actions, and money movements.
- Identify evidentiary sources permitted to change state.
- Block unauthorized, wrong-object, or stale-data state transitions.
- Handle duplicate, out-of-order events, timeouts, and case reopening.
- Design audits and tests for races across chargebacks, refunds, and fulfillment.

## 1. Identify the exact object and source of truth

### 1.1. Internal complaints do not automatically become chargebacks

A support ticket, refund request, inquiry/request for information, and a dispute recorded by a payment source are distinct objects. They can be linked, but not every complaint should automatically be treated as debited money.

For example:

| Object | What it can tell you | What must not be auto-inferred |
| --- | --- | --- |
| Support ticket | Customer claims non-receipt | Provider has opened a chargeback |
| Integration inquiry / info request | Data needs to be supplied or verified | Merchant has definitely been debited |
| Dispute case | Payment source is handling a dispute | Final outcome reached or debit occurred |
| Balance transaction | A money movement recorded by the source | Entire dispute has concluded |
| Refund operation | Merchant is issuing or issued a refund | Chargeback was definitely canceled |

Each fact must retain the exact meaning given by its source. Do not create a debit merely because a case just opened.

### 1.2. Cases must bind to the exact payment scope

A reliable mapping considers at least:

```text
tenant_id
provider
environment
merchant_account
provider_dispute_id
source_payment_or_capture_reference
```

The server manages relationships between these references and internal orders and captures. Never rely solely on `metadata.orderId` from a payload to confirm a case belongs to an order.

Do not assume "one chargeback per order." An order may have multiple captures, distinct dispute scopes, or source-supported processing cycles. Conversely, a case must never be arbitrarily reassigned to another capture just to make numbers match.

If the source model requires allocating one case across multiple monetary parts, store explicit allocations and verify relationships. Never guess by approximate amount or buyer email.

### 1.3. Distinguish internal management rights from external decision authority

Staff can assign handlers, prepare evidence, or propose accepting a dispute. Those actions do not grant authority to declare that the provider ruled a win or returned funds.

An internal API like the following is dangerous if it directly updates authoritative outcomes:

```http
PATCH /disputes/D-100
Content-Type: application/json

{ "status": "WON" }
```

Instead, expose business-meaningful commands: assign handler, lock evidence snapshot, request response submission, or request acceptance per policy. External outcomes must update from verified evidence.

## 2. Separate state dimensions

### 2.1. Case lifecycle

A minimal normalized state machine might include:

```text
OPEN -> ACTION_REQUIRED -> UNDER_REVIEW -> RESOLVED

Some flows may allow:
OPEN -> UNDER_REVIEW
OPEN / ACTION_REQUIRED -> RESOLVED
```

| Internal state | Illustrative meaning |
| --- | --- |
| `OPEN` | Case confirmed, determining or monitoring handling steps |
| `ACTION_REQUIRED` | Per authoritative source, merchant has an action to take |
| `UNDER_REVIEW` | Case is under review in the source's process |
| `RESOLVED` | Resolution information recorded for the tracked cycle |

Do not automatically allow every edge in a diagram. Enable only transitions matching actual integration events and actions.

A resolved case should store its outcome separately—such as `FAVORABLE`, `UNFAVORABLE`, or `CLOSED_OTHER`—alongside the source outcome code. Never assume all "closed" states mean the same thing.

### 2.2. Merchant response actions

Preparing or submitting evidence should have its own state:

```text
NOT_STARTED
PREPARING
SUBMISSION_PENDING
SUBMISSION_UNKNOWN
SUBMITTED_CONFIRMED
SUBMISSION_FAILED_FINAL
```

These states are not synonymous with case outcomes:

- `PREPARING` proves nothing about what the provider received.
- `SUBMISSION_PENDING` may mean only that a durable task is queued to send.
- `SUBMISSION_UNKNOWN` means it is unknown whether the submission took effect.
- `SUBMITTED_CONFIRMED` is recorded only upon receipt proof satisfying the integration contract.
- Having submitted a response does not mean the merchant won.

If accepting a dispute is an available action, it also needs its own operation with distinct permissions, state, and result. Clicking "accept" does not by itself prove the source applied it.

### 2.3. Money movements are separate facts

A case can involve different money flows, such as:

```text
DISPUTE_PRINCIPAL_DEBIT
DISPUTE_PRINCIPAL_CREDIT
DISPUTE_FEE_DEBIT
DISPUTE_FEE_CREDIT
```

These are illustrative categories to distinguish principal and fees when provided by the source. Never assume every case has all of these or in the same order.

Store each effect with its source identifier and link to the case. A single `fundsStatus` column struggles to express that principal was debited, principal was credited back, yet the fee remains unadjusted.

A favorable outcome does not auto-create a credit without evidence of that movement. Conversely, a money movement may arrive after the case outcome notification and still must be recorded.

### 2.4. Order and fulfillment states are not replaced

A chargeback does not prove goods were returned, an order was canceled, or a warehouse recovered a parcel. An unfavorable outcome also does not automatically authorize charging the customer again.

Steps like halting delivery, recalling shipments, refunding, or handling receivables must go through their own rules and evidence. Never use a chargeback status assignment to implicitly trigger all those effects.

## 3. Specify state transitions and execution authority

### 3.1. Illustrative decision table

| Transition | Potentially valid source | Critical checks |
| --- | --- | --- |
| Create confirmed case | Verified payment source event or query | Correct merchant, environment, and capture |
| Move to action required | Clearly mapped source state | Action type, cycle, and relevant deadline |
| Start preparing evidence | Authorized user/service | Case still permits action, proper scope |
| Request response submission | Valid internal command | Snapshot, authority, conditions, and idempotency |
| Confirm submitted | Receipt or acceptance-meaningful source state | Exact operation, snapshot, and outcome |
| Update resolution outcome | Evidence from authoritative source | Exact case, cycle, and version if any |
| Record debit/credit | Verified money movement | Effect identifier, amount, currency, and relationship |
| Reopen case | Valid reopen/cycle transition from source | Not confused with stale late event |
| Close internal task | Authorized user/service | Does not alter external outcome or delete pending obligations |

A generic `dispute:write` permission is usually insufficient. You may need to separate `dispute:read`, `dispute:prepare`, `dispute:submit`, and authority to accept or handle policy exceptions.

Scope must consider tenant, merchant account, responsible unit, and case. Read APIs, evidence exports, and result replays also require authorization checks.

### 3.2. Reopening is a conditional transition

You cannot always enforce "resolved is strictly final," because a source model may support reopening or a subsequent cycle. Yet you also must not let any late-arriving `OPEN` event resurrect a case.

A design can store:

```text
case_id
cycle_id or cycle_number when grounded in model
provider_revision if provided by source
local_version
raw_status
normalized_status
outcome
```

Reopen information must be verified against the source and mapping rules. If an event is merely old and arrived late, the case state does not regress.

`local_version` arbitrates updates within the application; it does not prove which event is newer at the provider. Never use an internal version number to substitute for an unknown source ordering.

### 3.3. Deadlines are managed conditions, not case outcomes

Store deadlines from the appropriate source as explicit timezone-aware instants linked to the relevant action/cycle. If the source updates the deadline, process it with versioning and provenance; never trust client-supplied deadlines.

Criteria for meeting a deadline must map to the integration contract. Clicking a button or queuing a job before the deadline does not prove the response was accepted as required.

When the local clock passes the deadline, mark internal work overdue and trigger urgent handling/reconciliation. Never assign an unfavorable case outcome merely because a job hasn't run yet or a webhook hasn't arrived.

## 4. Invariants that must hold

### 4.1. Exact case, exact capture, exact context

Every impactful update must link to the mapped object in the same scope. A valid event signature cannot fix selecting the wrong merchant, environment, or capture.

The disputed amount may be only part of a capture. Never require it to equal the full capture and discard valid cases as a result. Fees and movements in settlement currency must be separated from transaction principal; never add numbers across different currencies directly.

Changes to case amount or scope must come from an authoritative source and be traced. Never allow clients to edit amounts to bypass controls or force numbers to align.

### 4.2. Never invent financial facts from status labels

The following inferences must be blocked:

```text
OPEN      => definitely debited
SUBMITTED => definitely won
FAVORABLE => definitely credited including fees
RESOLVED  => definitely no reconciliation work left
```

Case state, response state, and ledger state must each update from their own corresponding evidence.

### 4.3. Apply each effect at most once

Event IDs prevent reprocessing the same delivery, yet the same money movement can be reported across multiple channels. Key on the source effect identifier, such as:

```text
(provider, environment, merchant_account, source_balance_transaction_id)
```

If one source transaction contains multiple separable components, the key must include the component or appropriate allocation.

Never make `dispute_id` unique across all cash flows: one case can have distinct debits, credits, and fees. Conversely, changing an event ID must not record the same debit twice.

### 4.4. Stale events do not regress the case, yet may carry unrecorded money facts

A subtle bug is discarding an entire event because the case is resolved. A late event may contain a real money movement not yet recorded.

The processor must evaluate separately:

```text
May case state change?
Is there a new, valid, unapplied monetary effect?
Is there an action outcome to finalize?
```

Not applying a stale status does not mean discarding every fact inside the message. Each dimension has its own rules and deduplication keys.

### 4.5. Never create duplicate refund paths during a dispute

Merchant-initiated refunds and chargebacks are separate flows affecting the same capture. If each flow calculates independently on stale/separate data, the customer may receive duplicate benefits or totals may drift.

Policy may block new refunds on the disputed portion until resolution is determined, or permit a controlled coordinated workflow. If partial refunds remain allowed, identify the monetary portion, claim, and conditions explicitly.

Never use a generic formula like "capture minus all chargeback debits" in place of actual relationships: debits may be provisional, adjusted, include fees, or overlap prior refunds. Distinguish internal limits, money movements, and actual provider-permitted actions.

## 5. Data model supporting the state machine

### 5.1. Cases and normalized states

| Group | Suggested fields | Purpose |
| --- | --- | --- |
| Scope | Tenant, provider, environment, merchant account | Prevent source and authorization mix-ups |
| Mapping | Provider dispute ID, payment/capture reference | Link to exact transaction |
| Progress | Raw status, normalized status, outcome | Preserve source meaning and internal meaning |
| Versioning | Provider revision if any, cycle reference, local version | Handle concurrency and cycles |
| Monetary scope | Disputed principal amount/currency, related allocations | Avoid confusing principal with fees |
| Actions | Required action, deadline, response operation | Track pending work |
| Controls | Reconciliation flag, policy version, assigned team | Halt automation when info is insufficient |
| Timestamps | Source occurred time, observed time, recorded time | Distinguish when it happened vs. when system learned |

Never turn an unrecognized raw status into a convenient state like resolved. Preserve the source value, flag for mapping/reconciliation, and restrict automation that depends on understood states.

Storing the mapper version explains why a given source code was interpreted under a specific rule. Updating a mapper or running a backfill must not recreate already-existing money effects.

### 5.2. Response operations and evidence snapshots

A response submission operation should bind to:

```text
operation_id
case_id + cycle_reference
action_type
case_version_at_request
evidence_snapshot_id + evidence_revision
evidence_fingerprint
initiated_by + executed_by
idempotency_key + request_fingerprint
provider_request_reference / receipt_reference if any
execution_state
```

Evidence must be factual, grounded content. Record source, supplier, and appropriate version to know which package was submitted; never edit documents post-submission to make a prior package look different.

If attachments can be replaced at the same path, storing just the path is insufficient. Use immutable objects, content hashes, and re-verification at send time per storage architecture.

Every document must be checked for permissions and case relationship. An operator handling case A does not implicitly gain read access to tenant B's attachments by swapping an object ID.

### 5.3. Money effects and tracking balances

Each movement should store source identifier, case, component type, amount, currency, and a clearly specified sign convention.

If principal is in transaction currency while fees or settlement are in another currency, store each quantity separately along with conversion basis if any. Never use client-sent FX rates to make an internal ledger appear balanced.

A case-tracking ledger does not prove money reached a bank account or is available for payout. Those conclusions require settlement data and rules.

Risk holds or claims used to block refunds are internal control objects. Never record them as real provider debits.

## 6. Response commands: save intent first, confirm later

### 6.1. Illustrative ingestion flow

The following is **pseudocode**, not runnable Java APIs:

```text
requestEvidenceSubmission(context, command, idempotencyKey):
    actor = authenticate(context)
    case = resolveAndAuthorizeCase(actor, command.caseId)
    fingerprint = canonicalCommandFingerprint(
        case,
        command.cycle,
        command.evidenceSnapshot,
        command.action
    )

    response = transaction:
        request = claimIdempotency(
            actor.scope,
            idempotencyKey,
            fingerprint
        )

        if request.alreadyExists:
            require request.fingerprint == fingerprint
            require actor may read request.operation
            return request.savedResponse

        lockedCase = lockCase(case.id)
        snapshot = lockAndValidateEvidenceSnapshot(command.snapshotId)

        require lockedCase.localVersion == command.expectedCaseVersion
        require command.cycle matches current case cycle
        require actor may submit for this scope
        require current action is permitted by mapped state and policy
        require deadline gate is satisfied for this action
        require no incompatible unresolved action exists
        require snapshot belongs to this case and is complete
        require snapshot content is immutable for this submission

        operation = createSubmissionOperation(
            state = SUBMISSION_PENDING,
            case = lockedCase,
            snapshot = snapshot,
            actor = actor
        )

        appendAudit(SUBMISSION_REQUESTED, operation)
        appendOutbox(EXECUTE_DISPUTE_ACTION, operation.id)
        response = pendingSubmissionResponse(operation)
        saveIdempotentResponse(request, response)

    return response after successful commit
```

At this point, the case has not turned into under review or a favorable outcome. The system simply holds a durably recorded operation ready for execution.

Checks against copied state must consider freshness by design. If fresh info is needed from the provider, fetch evidence outside long transactions, then verify local versions before applying. The provider remains the authority on whether the command is accepted at execution time.

### 6.2. Do not alter snapshot while an operation is pending

If a user edits evidence after creating an operation, create a new revision and handle it per action rules. The old operation keeps pointing to the old snapshot, never reading the "latest version" when the worker runs.

Resending the same key with a different snapshot or case must raise a conflict. Resending the same intent after a lost response must return the old operation.

Do not place a case-wide unique constraint across all actions: the source may permit multiple valid operations across different steps or cycles. Keys must bind to intent, action type, and scope.

### 6.3. Accepting a dispute requires separate authority

Someone permitted to draft or submit evidence is not automatically permitted to accept a dispute or waive response. If policy requires independent approval, the approval must bind to the specific case, cycle, monetary scope, and action.

Never let a flag like `forceClose=true` bypass this path. "Closing an internal task" must also remain distinct from "submitting an acceptance decision to the provider."

Two opposing actions—such as submitting a response and accepting the same case—must be arbitrated within the scope required by policy and integration. If one action was sent and its outcome is unknown, never open a conflicting action merely due to timeout.

### 6.4. Workers and unknown outcomes

Workers read the immutable operation, send the exact action, and use appropriate provider deduplication mechanisms.

If the integration supports idempotency, the key must be stable for the same operation. Without equivalent deduplication guarantees, you need receipt lookup, status polling, or exception workflows; a local lock never makes an external request execute-once.

| Observed result | Handling |
| --- | --- |
| Meaningful receipt confirmation | Record action confirmed per evidence and integration contract |
| Processing-only acknowledgment | Keep pending, continue monitoring |
| Timeout or lost response | Record unknown until final outcome; look up same operation |
| Verified final rejection | Record action failure, preserve case facts, and open next handling |
| Payload mismatches case/action | Keep evidence, block wrong update, and reconcile |

Never treat every HTTP `2xx` as a valid package submission. Never treat every network error as unsent.

When an action is unknown near the deadline, escalate investigation and verification per workflow. Never mark a fake submitted status just to clear overdue task metrics.

## 7. Event ingestion and per-dimension updates

### 7.1. Verify before acting

An ingestion pipeline should include:

1. Verifying source per integration contract over the raw data required.
2. Checking provider, environment, and merchant account of the endpoint/event.
3. Looking up server-managed case and capture mappings.
4. Checking event type, cycle, version if present, and relevant fields.
5. Separating case info, action outcomes, and money effects.
6. Applying each part under its respective state machine and deduplication key.

A valid event may not contain info for every dimension. For example, a case-open notification need not carry a balance transaction. You can record the case as open while leaving financials in an unpopulated state.

Conversely, an out-of-scope event must never update a case or ledger merely because signature verification passed.

### 7.2. Inbox and processing transaction

The pseudocode below illustrates the case where relevant data resides in the same database:

```text
ingestVerifiedEvent(event):
    persist durable inbox with scoped event uniqueness
    acknowledge only after durable acceptance

processInboxEvent(inboxId):
    event = loadVerifiedInbox(inboxId)
    binding = resolveTrustedCaseAndPaymentBinding(event)

    transaction:
        case = lockCase(binding.caseId)
        require binding still matches expected source context

        caseUpdate = assessCaseTransition(case, event.caseFacts)
        actionUpdate = assessActionResult(case, event.actionFacts)
        moneyFacts = validateFinancialFacts(event.moneyFacts)

        if caseUpdate.isAuthoritativeAndAllowed:
            applyCaseTransition(caseUpdate)
        else if caseUpdate.needsReconciliation:
            flagCaseForReconciliation()

        applyActionResultIdempotently(actionUpdate)

        for fact in moneyFacts:
            recordSourceFinancialEffectIfAbsent(fact)

        appendAuditForAppliedDecisions()
        appendOutboxForFollowUpWork()
        markInboxProcessed()
```

If cases and ledgers live in separate services, each service requires local transactions, outbox/inbox, and appropriate reconciliation. Never assume one local transaction atomically commits two databases.

You may acknowledge ingestion prior to business processing if the inbox is durable and recoverable. Never acknowledge success while keeping the event only in memory.

### 7.3. Two deduplication layers

The delivery layer can use:

```text
UNIQUE (provider, environment, merchant_account, event_id)
```

The effect layer must bind to the source fact:

```text
UNIQUE (source_context, source_financial_effect_id, component_if_needed)
UNIQUE (internal_action_operation_id, confirmed_effect_type)
```

Redelivering the same event will not rerun it. The same effect arriving via another event or API response also will not apply a second time.

If the same source identifier arrives with conflicting payload changes, do not automatically add it as a new effect. Distinguish bugs, contract-defined amendments, and separate adjustment movements with their own identifiers.

### 7.4. Out-of-order events and conflicting facts

If the source provides meaningful case revisions, use them in the right scope. An older revision event must never overwrite a newer lifecycle state.

Without sufficiently reliable ordering, never use arrival time or arbitrary timestamps as a "latest wins" rule. You may need to query current status, keep an uncertainty flag, or escalate to exception handling.

When a case is resolved, a stale open event can be ignored in the lifecycle dimension, yet an accompanying new credit must still be checked and recorded if valid and absent.

A real reopen requires source backing, recorded as a controlled state/cycle transition. Never reuse snapshots or operations from the prior cycle.

## 8. Coordinating with refunds and other workflows

### 8.1. Blocking conflicts on the same monetary scope

Suppose a refund is under review right as a chargeback is recorded. A control design can place a hold on the relevant capture segment and require investigation before permitting new refunds.

The refund path and the hold-update path must share concurrency control where refund authority is governed. If each service checks an inconsistent replica, both may still proceed.

A hold cannot recall a refund request the provider already received earlier. If a refund is pending/unknown, verify and coordinate with the case; never delete that obligation and pretend the money was never refunded.

### 8.2. Do not automatically issue extra refunds on unfavorable outcomes

An unfavorable outcome may already reflect financial handling at the payment source. Issuing an additional full refund based solely on the outcome label can pay the customer twice on top of the resolved dispute.

Before creating a new money action, determine which amounts already occurred, which are pending, and what remains permitted. Case, refund, and balance transaction data must be reconciled rather than substituting for one another.

### 8.3. Customer statements are not final outcomes

A customer may claim they withdrew the dispute or settled elsewhere. That is a fact you can store for handling, not sufficient proof to mark the case resolved favorable or release all holds.

Wait for or verify authoritative status per workflow. If evidence work can continue while waiting, that work must still obey current deadlines and permissions.

### 8.4. Case state does not automatically alter physical goods

If policy requires halting delivery upon a dispute, issue a fulfillment-stop command with its own state and authorization checks. That command may stay pending or be rejected if already dispatched.

Never increment inventory merely because a case closed, and never mark goods returned without receiving evidence. Money-protection workflows and inventory workflows must link together while preserving each side's ground truth.

## 9. Timeline example: case outcome and money move out of sync

Suppose the original capture is 1,000,000 VND. A 400,000 VND dispute case is confirmed by the source. This example uses one currency and illustrative numbers, without prescribing fee rates for real integrations.

Sign convention in the table: negative reduces the provider-reported merchant balance, positive increases it. Money lines describe only verified and recorded source effects.

| Step | Facts received | Lifecycle / action | New money effects |
| --- | --- | --- | --- |
| 1 | Case requires response | `ACTION_REQUIRED`, unsent | No money facts in received data yet |
| 2 | Balance transactions T1 and F1 | Lifecycle unchanged | T1: principal debit -400,000; F1: fee debit -20,000 |
| 3 | Receipt of package confirmed and corresponding review state | Action confirmed, case `UNDER_REVIEW` per source | Does not auto-create money |
| 4 | Favorable outcome arrives | `RESOLVED`, outcome `FAVORABLE` | No new credit fact yet |
| 5 | Balance transaction T2 | Case outcome retained | T2: principal credit +400,000 |
| 6 | Stale delivery of T1 resent | Does not regress case | No duplicate debit recorded |

After step 4, the system knows the favorable outcome yet lacks grounds to credit the ledger automatically. Reconciliation work may remain, depending on source and policy.

After step 5, the sum of listed chargeback effects is:

```text
-400,000 - 20,000 + 400,000 = -20,000
```

That does not mean fees are guaranteed never to be adjusted. It simply means no fee credit fact exists in the example yet. If a valid fee adjustment arrives later, record a separate effect under its source identifier.

This sum is also not the merchant's full account balance: it sums only the listed dispute lines, excluding other captures, payouts, or adjustments.

### Stale open event arrives after outcome

If a stale event reporting `OPEN` arrives after step 5, do not flip the case back to open merely because it is the latest delivery.

If the late event carries an unknown money effect, process the money part by its own identifier and evidence. Never apply a "case resolved so drop whole event" rule that loses data.

### A real reopen occurs

If the source confirms reopening or moving to a new cycle per integration model, store the evidence and transition state under control. Re-evaluate tasks, deadlines, holds, and relevant permissions.

Never auto-resubmit the old package or recreate old debits. A new cycle does not erase effects already recorded in the prior cycle.

## 10. Audit and operational reconciliation

### 10.1. Record decisions alongside evidence

Audit of a change should link:

| Group | Required information |
| --- | --- |
| Target | Tenant, merchant, environment, case, source payment/capture |
| Decision | Before/after state, outcome, cycle, local version |
| Source | Event/query/command, source reference, revision if any |
| Subject | Initiator, executing service, approver if required |
| Action | Operation, evidence snapshot, receipt, and outcome |
| Money | Balance transaction, component, amount, currency, sign/direction |
| Causation | Correlation ID, causation ID, related outbox/inbox |
| Policy | Mapper and policy version used |

Distinguish submission requests from submission results, customer-supplied claims from source facts, and internal tasks from external case state.

Rejected operations or duplicate commands can be logged for investigation, yet must never count as successful state transitions.

### 10.2. Protect evidence and read scope

Change history and used snapshots must be protected from arbitrary edits/deletes via application accounts. Correcting mistakes requires a new action, reason, and link to the old record.

Permissions to read evidence, download attachments, and export must follow tenant, case, and role scope. Knowing an object ID must never suffice to fetch another unit's transaction data.

Store only information needed for handling and explanation. Never put tokens, event-signing secrets, or unnecessary sensitive payment data into audits. Notes and descriptions must be treated as data when displayed, never becoming executable content.

### 10.3. Checks that should exist

- Cases with an unmapped raw status currently triggering outcome-dependent automation.
- Cases needing action with no responsible person or task.
- Submissions stuck pending/unknown too long or near deadline without proper confirmation.
- Resolved cases with unreconciled actions or money effects; this is pending work, not automatically bad data.
- Same source effect recorded multiple times, or same ID with conflicting payloads.
- Cases with money movements not bound to the exact capture, or vice versa.
- New refunds slipping through while a policy hold is active.
- Favorable outcomes used to auto-create credits or release shipping outside policy.
- Submitted evidence content mismatching operation snapshot.
- Accept/submit tasks or support actions exceeding permission scope.

When reconciling, align merchant scope, environment, currency, and data cutoff. Replicas or reports may lag; verify before manually altering primary source state.

A missing response does not prove an action did not occur. A balance transaction not yet appearing in a projection also does not prove money did not move. Conclusions must rest on sufficiently trustworthy sources.

### 10.4. Error handling must not hide the truth

If a mapping was wrong, keep the source code and decision history, fix the rule under control, and reconcile affected cases. Never overwrite all history to make it look like the system always understood properly.

If a response task was missed, record the true situation and go through remediation. Never fake a submitted status or alter old deadlines to make reports look cleaner.

If money moved unexpectedly, record the exact fact and open business handling. Never alter outcomes to force a case to match a balance.

## 11. Testing logic abuse cases

Every test case must inspect lifecycle, outcome, action, ledger, hold, permissions, and audit. A successful HTTP status is insufficient to verify all invariants.

| Scenario | Required outcome |
| --- | --- |
| Client sends `status=WON` or `outcome=FAVORABLE` | Authoritative outcome unchanged |
| Staff swaps case ID to another tenant/merchant | Blocked across commands, read APIs, and exports |
| Validly signed event for wrong environment or merchant | Real out-of-scope case untouched |
| Metadata points to another order while payment reference mismatches | Not mapped by arbitrary metadata |
| Partial capture dispute | Modeled with exact scope, not forced to equal full capture |
| Unrecognized raw status | Source value preserved and flagged; never defaulted to resolved |
| Same event delivered multiple times | No duplicate transitions or effects |
| Same debit appears in event with different ID | Single money fact per source identifier |
| Same source effect ID with conflicting payload | Not added as new effect; routed to reconciliation |
| Stale open event arrives after resolved | Case does not regress without reopen evidence |
| Stale lifecycle event carries new valid money fact | Stale lifecycle skipped, missing money fact still recorded |
| Favorable outcome without credit yet | No credit or fee refund auto-recorded |
| Valid source-backed reopen | Cycle updated properly, old debits/credits not reapplied |
| Evidence submission times out then retries | Looks up same operation; never auto-confirms submitted |
| Attachment/snapshot edited after operation created | Operation never silently sends new content |
| Another tenant's attachment attached to package | Blocked by authorization and object relation checks |
| Submit and accept run concurrently | Arbitrated by state machine and unresolved actions |
| Local deadline passed without case outcome | Work flagged properly, never auto-concluded lost |
| Refund unknown when chargeback opens | Refund claim not erased nor baseless replacement created |
| Customer claims dispute withdrawn | Case not auto-closed nor all holds released |
| Unfavorable outcome arrives | No extra refund or new charge auto-created |
| Consumer crashes post-commit pre-ack | Redelivery does not apply twice |
| Outbox write fails when creating operation | Related local changes roll back |
| Fee in different currency from principal | Raw numbers not summed nor conversion faked |
| Internal task closed then money event arrives | Valid event still ingested and reconciled |

Concurrency cases must coordinate workers to the same check-and-update point. Sequential execution does not prove race safety.

Also test valid paths: partial disputes, confirmed responses, post-outcome money events, and source-supported reopens. An overly rigid state machine can block valid transitions, while an overly loose enum lets checks be bypassed.

## 12. Practice exercises

### Exercise 1: Should a resolved case drop stale events?

Case D-1 is `RESOLVED` with outcome `FAVORABLE`. The ledger currently has a 300,000 principal debit and a 10,000 fee debit, with no credit yet. A late-arriving event carries an old raw lifecycle status while also containing a previously unrecorded 300,000 principal credit balance transaction.

Determine how to handle each dimension.

**Suggested solution:** Do not revert the case to the old lifecycle state if it is not a valid reopen. Verify the credit by source, scope, amount, currency, and effect identifier; if valid and absent, record it exactly once. The sum of facts in the exercise is then `-300,000 - 10,000 + 300,000 = -10,000`. Do not invent a fee credit without evidence.

### Exercise 2: What does a pre-deadline timeout tell us?

An evidence submission operation is created before the deadline. The worker calls the provider and times out. Seeing the task still pending, an operator directly sets the case to under review and the action to submitted to close the work item.

Point out what is wrong and propose remediation.

**Suggested solution:** Job creation time and a timeout do not prove the provider received the package as required. The action must remain unknown while lacking a final outcome, and be queried or retried under the same identifier and integration mechanism. Lifecycle updates only with corresponding evidence. Track the deadline, prioritize reconciliation, and record actual evidence; never edit statuses to hide unknown gaps.

Chargeback state is trustworthy when every transition has clear provenance, authority, and preconditions, while money impacts are kept separate per verified fact. Pending, conflicting, or unmapped items must stay visible in the handling workflow rather than being forced into a final state for convenience.
