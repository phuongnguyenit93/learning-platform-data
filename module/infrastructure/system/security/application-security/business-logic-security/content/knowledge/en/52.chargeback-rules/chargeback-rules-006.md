# Chargeback Notification: Receiving from the Right Source, Updating the Right Case, and Alerting the Right People

## 1. Chargeback Notifications Are Inputs That Must Be Verified

In the Chargeback Rules chapter, a **chargeback notification** refers both to information about a dispute or chargeback event sent by a payment source, and to the alerts the system generates for responsible people to handle. These two directions must be designed separately: receiving a webhook does not mean business state has been applied, and sending an email does not mean the case has been responded to at the provider.

A chargeback involves a dispute process through the payment network, distinct from a proactive refund issued by the merchant. Providers may have many notification types, stages, and balance impacts. Do not treat every fraud warning, information request, or new dispute as a final monetary loss.

For example, suppose a webhook reports a case needing a response for a 1,000,000 VND transaction. If the system immediately records a full loss of funds, issues an extra refund to the customer, and cancels an already delivered order, a single notification has triggered multiple unsubstantiated effects. Conversely, if it merely writes a log without creating tasks and tracking deadlines, the case may miss its response window.

The goal of this lesson is to protect the notification flow using business invariants, state machines, object-level authorization, transactions, idempotency, and logic abuse testing. This lesson does not assume a single universal set of states, deadlines, or fee models across all providers; adapters must interpret events according to the actual integration contract.

## 2. Invariants to Preserve

### 2.1. Right Source and Right Object

- The sender is authenticated according to the mechanism of the corresponding integration account.
- Provider account, environment, dispute, and source transaction are mapped to the correct tenant and business scope.
- Do not use `tenantId`, `orderId`, email recipients, or URLs in the payload as arbitrary access authority.
- A user may only view or handle cases, evidence, and alerts within their permitted scope.

### 2.2. Accurate Decision Semantics

- Source events are distinguished from the case state accepted by the system.
- Case state is distinguished from monetary effects and from delivery/order state.
- Duplicate notifications do not create additional cases, ledger entries, or duplicate tasks for the same business meaning.
- Stale events must not overwrite newer facts simply because they arrive later.
- Having sent an alert does not mean evidence was submitted, accepted by the source, or the dispute was resolved.

### 2.3. Accurate Deadlines and Effects

- Response deadlines come from authoritative source facts and are stored alongside source/revision metadata; do not hardcode a fixed number of days for every case.
- Alerts and tasks are created durably alongside the local decision via appropriate transaction/outbox mechanisms.
- Record monetary effects only when verified financial grounds exist, not inferred solely from notification names.
- Refunds, hold releases, feature locks, or order handling must pass through separate policies rather than bypassing approval steps simply because a chargeback webhook arrived.

## 3. Separating Three Lifecycles Commonly Conflated

| Lifecycle | Illustrative States | Questions Answered |
|---|---|---|
| Event ingestion | Received, verified, applied, quarantined, retryable | How far has the notification been persisted and processed? |
| Chargeback/dispute case | Open, action required, under review, outcome recorded | What action does the case need and what has the source concluded? |
| Internal alerts/tasks | Planned, queued, accepted by channel, delivery unknown, acknowledged | Who was alerted, did the channel accept it, or did an owner acknowledge the task? |

State names are illustrative only. They are not mandatory mappings for every payment API.

```mermaid
flowchart TD
    A[Notification from provider] --> B[Verify and persist receipt]
    B --> C[Reconcile account, dispute, and payment]
    C --> D{Sufficient grounds to apply?}
    D -->|Yes| E[Update case per source state and version]
    D -->|No| F[Retain facts and create reconciliation task]
    E --> G[Apply verified monetary effects if any]
    G --> H[Write audit and outbox in local transaction]
    H --> I[Create alert or task for authorized recipients]
```

A case may open without a verified monetary effect yet. A debit or credit effect may arrive via a different event than the case state transition event. An email may fail even though the case was updated properly. The data model must preserve each of those facts independently.

## 4. Authenticating Notifications at the Integration Boundary

### 4.1. Verify Per Source Contract, Do Not Invent a Signature Protocol

Webhooks must be verified using mechanisms supported by the provider: signatures over exact payloads, connection identity, or appropriate authentication mechanisms. If signatures are computed over the raw request body, parsing and re-serializing JSON can alter byte sequences and break verification.

Verification keys or configs must belong to the exact endpoint/account/environment. Do not take an arbitrary key identifier from the payload and fetch keys from an untrusted URL. Key rotation needs a defined process and must record necessary verification references without writing secrets to audit logs.

Limits such as body size, content type, and schema help control inputs but do not replace source authentication. IP addresses or event names inside payloads are likewise not proof of authority on their own.

### 4.2. Replay Protection Does Not Replace Business Deduplication

If the protocol includes a signed timestamp, check freshness using that exact timestamp and the protocol's rules. Do not use the case's `sourceOccurredAt` as an arbitrary cutoff to drop all older notifications: a valid business event may be legitimately redelivered after a delay.

Even a single valid webhook delivery can be duplicated. Events must be identified within the proper provider account/environment scope, combined with business-layer mechanisms preventing duplicate effects.

If the same event ID arrives with different content or fingerprint, do not silently overwrite the old receipt. This could be a contract-defined source update needing evaluation or a security conflict needing reconciliation; do not assume it is a harmless duplicate.

### 4.3. Do Not Trust Metadata to Expand Privileges

Metadata or merchant references may assist linking, but the account–payment–tenant relationship must be verified against data created during integration. A webhook signed by account A must not modify account B's transactions merely because the payload contains B's ID.

If additional facts must be queried, call the configured API for the source account and verified IDs. Do not fetch an arbitrary `callbackUrl`, `evidenceUrl`, or endpoint from the payload to retrieve "case details." Doing so can open an unintended outbound network path.

## 5. Persist a Durable Receipt Before Acknowledging Acceptance

The webhook endpoint should separate ingestion from long-running processing. An ingestion contract might be:

```text
Receive body and delivery metadata
  -> check input limits and authenticate source
  -> check minimum structure per supported schema
  -> insert or identify existing receipt via appropriate unique constraint
  -> commit required ingestion data
  -> respond accepted per provider contract
  -> worker processes receipt in background
```

A successful response at this step means the system has taken durable responsibility for processing, not that it has accepted the business conclusion. If the receipt or durable processing intent cannot be saved, do not return success as if everything were safe just to reduce provider retries.

Verified notifications that cannot yet map to a payment need a pending/reconciliation state, investigation reference, and appropriate alert. Do not discard them as unimportant data. Also do not fail indefinitely on a durably stored event that cannot self-heal, if the integration contract allows accepting and handling exceptions out-of-band.

Raw payloads may contain sensitive data. If stored for reconciliation, restrict access, retention, and scope by design. Audit logs typically only need the receipt ID, verification details, and normalized business fields; avoid copying entire webhooks into every log and message.

## 6. Normalizing and Mapping to Internal Cases

### 6.1. Identifiers Within Proper Scope

| Identifier | Scope to Consider | Must Not Be Confused With |
|---|---|---|
| Provider event ID | Provider, account, environment per contract | Chargeback case ID or monetary effect |
| Provider dispute ID | Account/environment and dispute object | Order ID or a brand-new case on every webhook |
| Provider payment/capture ID | Source transaction belonging to verified account | Client-declared ID granting access |
| Financial effect ID | Debit, credit, or fee line confirmed by source | Amount on a status notification |
| Internal case ID | Internal case bound to verified mapping | Read permission for anyone knowing the ID |

A payment may involve multiple events and may have multiple cases/scopes per source contract. Do not place a unique constraint solely on payment ID and assume every subsequent notification duplicates the first case.

In platform or marketplace models, a source transaction may also require attributing responsibility to specific parties. Do not broadcast all data of a payment to every indirectly related tenant.

### 6.2. Internal Envelope After Verification

The following example shows facts normalized by an adapter, not a universal webhook schema for a specific provider. Fields inside `verifiedSource` must be populated by a trusted integration layer, never client-supplied flags.

```json
{
  "receiptId": "receipt-cb-71",
  "sourceEventId": "provider-event-901",
  "normalizedType": "DISPUTE_ACTION_REQUIRED",
  "verifiedSource": {
    "providerAccountId": "merchant-main",
    "environment": "production",
    "verificationReference": "verification-901"
  },
  "providerDisputeId": "dispute-28",
  "providerPaymentId": "payment-16",
  "sourceRevision": "revision-4",
  "disputedPrincipal": {
    "amountMinor": 400000,
    "currency": "VND"
  },
  "responseDueAt": "2026-11-30T08:00:00Z",
  "financialEffectReference": null,
  "sourceOccurredAt": "2026-11-22T03:00:00Z",
  "receivedAt": "2026-11-22T03:02:00Z"
}
```

Amounts, revisions, and timestamps are illustrative data only. Having a `disputedPrincipal` of 400,000 VND and no financial effect reference does not mean the system may automatically record a 400,000 VND debit. It indicates the case scope reported by the source, whereas monetary effects require corresponding grounds.

Not every source provides ordered revisions or identical deadline representations. When absent, adapters must use appropriate query/reconciliation capabilities and state transition rules; do not naively compare revision strings or timestamps assuming canonical ordering.

## 7. Applying Case, Audit, and Outbox Within a Consistency Boundary

The following Java snippet illustrates business ports, not a standalone compilable class. The example assumes receipts, cases, local monetary effect records, restrictions, audits, and outbox share the same database. Network queries needed to enrich source facts must live in a separate preparation protocol rather than holding a transaction open waiting on the provider.

```java
ProcessResult processChargebackNotification(ReceiptId receiptId) {
    return transactions.required(() -> {
        var receipt = inbox.lockVerifiedReceipt(receiptId);
        if (receipt.hasFinalProcessingResult()) {
            return receipt.savedResult();
        }

        var mapping = mappings.resolveVerifiedPayment(receipt);
        if (!mapping.isResolved()) {
            var result = ProcessResult.needsReview("PAYMENT_MAPPING_REQUIRED");
            inbox.quarantine(receipt, result);
            outbox.appendMappingReviewAlert(receipt.referenceOnly());
            return result;
        }

        var dispute = disputes.lockOrCreateBySourceIdentity(
                mapping.tenantId(),
                receipt.verifiedProviderAccount(),
                receipt.providerDisputeId());

        var assessment = reconciliation.assess(dispute, mapping, receipt);
        if (assessment.needsManualReview()) {
            var result = ProcessResult.needsReview(assessment.reasonCode());
            inbox.quarantine(receipt, result);
            outbox.appendReconciliationTask(dispute.id(), receipt.id());
            return result;
        }

        var moneyDelta = financialEffects.applyVerifiedEffectsOnce(
                assessment.verifiedFinancialObservations());
        var caseChange = caseRules.planCurrentStateChange(dispute, assessment);
        if (caseChange.isApplicable()) {
            disputes.applyWithExpectedVersion(dispute, caseChange);
        }

        var restrictionChange = riskPolicies.recomputeRestrictions(
                dispute, assessment, moneyDelta);
        var audit = auditFactory.appliedObservation(
                receipt, dispute, caseChange, moneyDelta, restrictionChange);
        auditEntries.append(audit);

        var messages = notificationPolicies.planForCurrentCase(
                dispute, caseChange, moneyDelta, restrictionChange);
        outbox.appendUniqueMessages(messages);

        var result = ProcessResult.applied(dispute.id(), audit.eventId());
        inbox.markApplied(receipt, result);
        return result;
    });
}
```

Conditions that must be ensured:

- `lockVerifiedReceipt` selects only records that passed verification; type names or `verified` flags do not create security boundaries on their own.
- `lockOrCreateBySourceIdentity` enforces unique constraints and handles real concurrency rather than unprotected SELECT-then-INSERT.
- The case is created/read within the verified mapping scope; payloads do not self-select tenants.
- `applyWithExpectedVersion` verifies the update succeeded and rolls back on conflict. Every case update path must follow the same protocol.
- Financial facts and case states are evaluated separately: a stale case event may still carry a reference to an unrecorded monetary effect.
- `applyVerifiedEffectsOnce` uses properly scoped source effect identifiers and does not book money solely from event names or case amounts.
- The quarantine branch retains the receipt and creates a durable task. Once additional grounds arrive, a review workflow can reintroduce the receipt into controlled processing; do not alter source records to pretend the initial mapping was right.
- Failures writing case, audit, restriction, or outbox within the chosen local scope must roll back that application attempt. The durably saved receipt remains eligible for reprocessing.

If the ledger or risk service resides in another system, use explicit events/coordination protocols. Local transactions cannot span effects in independent services.

## 8. Chargeback State Is Not Monetary Arithmetic

Suppose the original capture collected 1,000,000 VND and the case has a disputed principal of 400,000 VND:

```text
Notification that case requires response:
    update task and deadline per source
    do not infer a debit entry yet

Source confirms 400,000 VND debit balance effect:
    record that exact source effect once

Notification that case concluded unfavorably:
    update case outcome
    do not debit an additional 400,000 VND if it remains the same already-recorded effect
```

If credits, hold reversals, or related fees follow later, record each source-confirmed effect with its own identifier and currency. Do not assume a favorable outcome always refunds all fees or always produces identical cash flows across all contracts.

Similarly, do not directly add a disputed amount in transaction currency with fees or settlement entries in another currency. Store units, currencies, effect types, and conversion rules if conversion actually occurs.

### Coordinating with Refunds and Holds

A new case may trigger a policy-based restriction or hold to prevent overlapping monetary actions. A policy hold is not lost funds. When actual debit facts arrive, transition or recalculate holds under rules that avoid double-counting the same risk twice.

An in-flight refund may also have refunded or be about to refund funds. Do not automatically issue another refund upon receiving a chargeback notification, nor release an unresolved refund reservation solely to make balances look tidy. Reconcile the original transaction, refunds, and chargeback effects within the relevant scope.

If an actual monetary effect arrives contradicting local expectations, preserve the source truth and create a handling record. Do not drop transactions or mutate original captures just to force a balance formula to hold.

Capture, delivery, and refund history must remain intact. A new case is not a reason to rewrite an order's entire history as "never paid" or automatically cancel a completed order.

## 9. Duplicate Events, Out-of-Order Delivery, and Subsequent Rounds

### 9.1. Multiple Identifier Layers, Multiple Duplicate Types

| Phenomenon | Handling Approach |
|---|---|
| Same event ID and same content within source scope | Return saved ingestion/processing result, do not recreate effects |
| Two different event IDs describing the same case state | Record necessary observations; execute new changes or alerts only when meaningful |
| Two notifications referencing the same financial effect | Ledger deduplicates by effect identifier, not solely by event ID |
| Same ID with conflicting content | Preserve evidence and route to contract-based evaluation, do not silently overwrite |
| Old case enters a new round per source | Recognize phase/revision/round if present; do not assume all post-closure updates are invalid |

Uniqueness by event ID does not prevent two differently-ID'd messages from creating two tickets or two ledger entries for one effect. Conversely, uniqueness by payment ID can drop another legitimate case.

### 9.2. Do Not Use Arrival Time as Overwrite Authority

If the provider supports ordered sequences/revisions, verify them within the contract-defined object scope. Otherwise, query canonical state, reconcile existing facts, and apply permitted transitions.

A stale notification delivered after a newer conclusion may be stored as an observation without reverting the case to an old state. However, do not discard accompanying financial references simply because the state-update branch was deemed stale.

Reopening a closed case or entering subsequent steps must follow actual source capabilities. Do not hardcode "CLOSED never changes again" across all systems, nor allow arbitrary new payloads to reopen cases unchecked.

### 9.3. Concurrent Workers Applying Updates

Case locks or optimistic locking protect local decisions; unique constraints protect receipts, source identities, and financial effects. Workers losing a conflict must re-read/re-evaluate per protocol rather than stripping version conditions to force an update.

External side effects such as creating tickets or sending notifications use an outbox and stable notification identifiers. Reprocessing the same receipt must not spawn an extra refund command or an independent handling task.

## 10. Deadlines and Reminders Are Versioned Business Data

Actionable notifications must store the source response deadline, timezone/offset or required original time representation, normalized timestamp, data source, and revision. Do not compute a generic deadline using `receivedAt + N days` when the source contract provides a meaningful deadline.

The system may set an earlier internal milestone for preparation:

```text
providerDueAt = authoritative deadline from source
internalReviewBy = providerDueAt - policy preparation buffer
```

Internal milestones must not overwrite the source deadline or mislead readers into thinking the provider changed the due date. When the source adjusts the deadline, record the change, recalculate tasks, and evaluate canceling/updating unsent reminders.

A deduplication key for notifications can bind to:

```text
caseId + notificationType + deadlineRevision + reminderSlot + recipientGroup
```

`reminderSlot` distinguishes reminders permitted by policy. Using only `caseId` can suppress all valid reminders after the first. Generating a fresh ID on every retry can flood recipients indefinitely.

Before dispatching a scheduled reminder, re-read the current case and deadline. The case may already have been handled or the deadline changed. Previously sent notifications cannot be treated as automatically retracted merely because local database state changed; retain history and send corrections if policy requires.

If an event arrives near or past the deadline, do not silently alter `recordedAt` or the deadline to make time appear remaining. Assign appropriate priority/exception handling while preserving accurate timestamps for source reporting, receipt, and processing start.

## 11. Alert Recipients, Content, and Access Control

### 11.1. Select Recipients from Authoritative Configuration

Internal recipients are typically determined from tenant, owning team, case assignment, and escalation policy. Do not take email addresses or webhook lists from the source payload and automatically send case data there.

Notifications to customers, partners, or merchants belong to a separate flow from internal alerts. What information is disclosed, when, and to whom must be governed by policy. An actionable notification does not authorize exposing full risk reasons or third-party evidence.

If an assignee's permissions change or they leave the team, replaying notifications or opening links must still verify current permissions. An address once on a recipient list does not implicitly retain permanent read access.

### 11.2. Actionable Content Without Secrets

An internal alert may include a case reference, scoped order/payment reference, required action state, normalized deadline, priority, and a link to an authenticated screen.

Avoid putting card data, tokens, raw webhooks, full evidence packages, or public URLs containing sensitive info into emails/push notifications. Links opening cases must verify permissions in the application; knowing a URL does not replace authorization.

Reason codes should map to appropriate descriptions. Free-form notes from customers or sources must not be injected as raw HTML or instructions to operators. Templates should separate source facts, system explanations, and permitted actions.

### 11.3. Being Alerted Does Not Mean Response Duties Are Complete

States to distinguish include notification planned, queued, accepted by channel, unknown delivery outcome, owner acknowledged task, and source confirmed receipt of response/evidence.

An email provider accepting a message does not prove the recipient read it. An owner clicking "viewed" also does not prove evidence was successfully submitted. The case state machine must rely on actual evidence of each step.

## 12. Retries and Failures When Dispatching Alerts

The outbox holds alert intents alongside the local case decision. A publisher may deliver successfully and crash before marking complete, so recipients may see duplicate messages.

For channels supporting idempotency or ticket creation by unique external reference, use a durable notification/command ID for the same intent. For channels lacking equivalent guarantees, track delivery results, unknown states, and appropriate resend policies; do not claim guaranteed exactly-once delivery merely because a local lock exists.

Backoff, budgets, and channel rate limits prevent alert storms. Retrying the same intent must not arbitrarily alter the case, deadline, or recipient scope. If business content changes, create a new revision/notification per rules rather than rewriting history of sent messages.

If a channel suffers a prolonged outage, the case-handling task must still exist in the canonical source. Channels may fail over or escalate per policy, keeping an audit trail of that decision. Do not mark a case handled just to close a notification delivery error.

Publisher or consumer failures must never trigger a new refund, re-book a chargeback amount, or alter case outcomes. Delivering alerts and applying financial effects are distinct operations.

## 13. Testing Chargeback Notifications Against Invariants

| Scenario | Setup and Action | Outcome to Prove |
|---|---|---|
| Standard flow | Verified event, valid mapping and facts | Case, audit, and alert intent persisted consistently |
| Invalid signature | Alter raw body, account, or auth data | Case/money not applied; appropriate rejection handling |
| Spoofed tenant | Structurally valid payload declaring another tenant | Mapping from source/canonical transaction determines scope |
| Wrong environment/account | Same reference across different scopes | Cases, payments, or monetary effects not mixed |
| Duplicate event | Resend same event multiple times | No duplicate cases, ledger effects, or independent tickets |
| Two IDs same effect | Two distinct events referencing one financial effect | Monetary effect booked only once by source identifier |
| Same ID different body | Modify payload keeping same event ID | Old receipt not overwritten, facts kept and conflict flagged |
| Missing mapping | Unmapped payment or invalid reference | Receipt quarantined/pending review; not misapplied to pass |
| Out-of-order events | Older action-required arrives after newer outcome | State not downgraded by arrival order; facts still evaluated independently |
| Subsequent case round | Source reports valid new round/revision | Handled per contract, not blocked solely because local closed case |
| Alert without money yet | Notification only signals action required | No debit or refund auto-created from case amount |
| Fees and currencies | Principal, fees, or settlement use different semantics/currencies | Not directly summed or double-deducted for same effect |
| Pending refund | Case arrives while refund outcome unknown | No extra refund or unsubstantiated reservation release |
| Mid-step local failure | Induce failure writing audit/outbox after case update | Transaction rolls back cleanly; receipt remains reprocessable |
| Competing workers | Two workers process same case/event concurrently | Unique/lock/version keeps decision accurate, no duplicate side effects |
| Deadline changed | Source updates due date after reminders scheduled | Source timestamp and revision clear; unsent reminders re-evaluated |
| Late-arriving event | Notification received near/past deadline | Accurate timestamps preserved, escalated/flagged, history unaltered |
| Malicious recipient | Payload contains external email or URL | Not used as delivery target or arbitrary fetch endpoint |
| Recipient permission change | Former assignee loses access | Cannot access case/evidence; recipients evaluated per current policy |
| Notification channel failure | Delivered then lost response or publisher crash | Retried under same intent; case/money untouched to fix delivery error |
| Malicious notes | Source content contains HTML or misleading instructions | Rendered safely, not turned into directives or verified facts |
| Cross-tenant export/search | Support role searches another tenant's case | All read/export paths enforce object-level authorization |

Tests must inspect receipts, cases, monetary records, restrictions, audits, outbox entries, and tasks/notifications at mock channels; checking the webhook response alone is insufficient.

For race conditions, use synchronization points so two workers genuinely meet inside the update region. For lost alert delivery responses, the mock channel must actually receive the message before inducing a timeout. For deadlines, use a controllable clock and verify both source facts and internal milestones.

## 14. Audit and Tracing a Suspicious Notification

Audit records should link provider account/environment, event/receipt, dispute, payment/capture, tenant, case version, financial effect if any, restriction decision, and notification ID. Record the verification source, timestamps, deadline revision, and reason for quarantine or application.

Monitor unprocessed receipts, mapping errors, conflicting events, cases nearing deadline without an owner, outbox backlogs, failing delivery channels, and notifications sent without corresponding handling tasks. HTTP webhook acceptance metrics do not indicate whether cases were acted on in time.

During investigation, trace from the verified source to transaction mapping, case decision, independent monetary effects, and alert recipients. Identify which steps committed, which remain pending, which details were only source-reported, and which grounds were accepted by the system. A properly handled chargeback notification produces that explanatory chain without becoming a shortcut for refunds, state overrides, or unauthorized data disclosure.
