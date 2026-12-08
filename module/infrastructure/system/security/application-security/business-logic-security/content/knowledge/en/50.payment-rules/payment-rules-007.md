# Payment event audit

In the **Payment Rules** chapter, payment event audit is the ability to explain on solid evidence: who requested an action, which rules the system checked, which evidence was accepted, which obligation the funds were recorded against, and which business effects occurred. A bare `"payment success"` log line is not enough to investigate transaction hijacking, bypassed approvals, duplicate refunds, or shipping goods without collecting sufficient funds.

This lesson uses a hypothetical payment system to design audits tied to business invariants, state machines, object-level authorization, transactions, and idempotency. The term provider refers to a payment service provider in general; state names and event structures in this lesson are illustrative models, not the API contract of any specific provider.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish operational logs, webhook receipts, audit events, payment ledgers, and reconciliation data.
- Design audit records with explicit provenance, causality, data versions, and business decisions.
- Couple audits with transactions so no committed financial change lacks mandatory trails.
- Handle duplicate, late, conflicting, or unmapped events without double-crediting or double-refunding.
- Protect audits against unauthorized modification, cross-tenant reading, and sensitive data leaks.
- Test traceability across a payment sequence under races, timeouts, and mid-step process crashes.

## 2. Audits must answer business questions

Suppose a customer reports being debited twice while their order still shows unpaid. A support agent sees:

```text
10:00:01 payment requested
10:00:03 payment failed
10:00:05 payment success
```

These lines fail to show:

- Were there one or two collection intents?
- Was "failed" a provider decline or merely an HTTP timeout?
- Was "success" a client-reported success, an approved authorization, or an actual capture?
- Did the events share the same receiving account, currency, and pricing version?
- Did a repeated webhook credit funds twice?
- Which order was the collection actually allocated to?
- Which staff member intervened and based on which approval?

Audits must retain enough evidence to reconstruct those relationships. They also help detect policy-bypassing execution paths: such as a capture without an accepted command, a refund missing required approval, or an order unlocked by a transaction from another tenant.

Audits do not replace authorization and invariant checks. Logging an improper action does not make that action valid.

## 3. Distinguish related record types

| Data type | Primary purpose | Should NOT be used in place of |
|---|---|---|
| Operational logs | Diagnosing errors, latency, retries, and service health | Sole proof that funds were recorded |
| Webhook receipt | Recording a message delivery and reception outcome | Deciding that an order has been paid |
| Business inbox | Tracking a received source event as pending or processed | Actual transaction ledger |
| Audit event | Explaining actions, permissions, policies, decisions, and state transitions | The money itself or permission to act |
| Payment ledger | Recording transactions and fund allocations per financial model | Full authentication and approval history |
| Reconciliation data | Comparing internal state with an appropriate external source | Bypassing policy to update orders |

A single capture can be described by multiple webhooks and multiple audit events, yet remain a single collection in the ledger. Counting audit lines containing "success" to compute revenue can double-count money.

Similarly, `webhook received` only means the system accepted the message at a defined durability level. It does not mean `webhook verified`, `capture applied`, or `order released`.

### 3.1. Separate processing state from immutable history

An inbox can have mutable states such as `RECEIVED`, `PROCESSING`, `APPLIED`, `REVIEW_REQUIRED`. These are projections serving job execution.

Audits hold events that occurred, such as `PROVIDER_EVENT_VERIFIED`, `PAYMENT_BINDING_MISMATCH_DETECTED`, `CAPTURE_APPLIED`. Never mutate an old audit event from "unverified" to "verified" and erase trace of the prior stage.

New events can reference old events to supplement or amend them. This does not force every table in the system to be append-only; clearly define which tables hold history and which hold current processing state.

## 4. Lock in the invariants requiring auditability

Before picking logging tools, define what must remain true:

| Invariant | What the audit must help prove |
|---|---|
| Payment actions occur in the right tenant and authorized object | Actor, scope, action permissions, and target object |
| Amount, currency, and receiving account are server-determined | Pricing snapshot, merchant route, and provider binding |
| Each actual capture is recorded once | Financial transaction reference and ledger entry |
| Refunds do not exceed policy budget | Refund obligation, budget reservations, approval, and provider outcome |
| Unknown-outcome operations are not treated as definite failures | Operation ID, timeout, pending state, and subsequent reconciliation |
| Only valid state transitions unlock fulfillment | Before/after state, version, and obligation-satisfaction basis |
| No duplicate effects from retries or event replays | Idempotency scope, source event, and business-effect identifier |
| Manual exceptions do not bypass mandatory rules | Requester, approver, approval scope, and execution-time checks |

For example, an audit recording only `actorRole = ADMIN` does not prove a refund was valid. You need to know what permissions the actor held on the specific payment, what amount was approved, and how much budget remained on that obligation.

## 5. An audit event model sufficient for traceability

### 5.1. Key field groups

| Group | Illustrative fields | Trusted source |
|---|---|---|
| Record identity | `auditEventId`, `schemaVersion`, `eventType` | Server-generated |
| Scope | `tenantId`, `orderId`, `paymentObligationId`, `paymentAttemptId` | Verified internal mapping |
| Principal | `actorId`, `actorType`, `serviceIdentity`, `delegatedGrantId` | Authenticated security context or integration identity |
| Intent | `commandId`, `operationId`, `reasonCode` | Accepted business command |
| Decision | `decision`, `policyVersion`, `failureCode`, `approvalId` | Server evaluation outcome |
| Financial | `amount`, `currency`, `ledgerEntryId`, `financialTransactionId` | Pricing snapshot, ledger, and cross-checked evidence |
| Provider | `provider`, `environment`, `merchantAccountId`, `providerIntentId` | Trusted configuration and binding |
| State | `stateBefore`, `stateAfter`, `versionBefore`, `versionAfter` | Actual data under concurrency control |
| Relationships | `correlationId`, `causationId`, `sourceEventId`, `evidenceRef` | Server-managed links |
| Timing | `occurredAt`, `receivedAt`, `recordedAt`, `appliedAt` | Record source and semantics of each timestamp |

Not every event has every field. A request rejected before finding an order cannot have a reliable `stateBefore`. An unmapped webhook must not assign itself a tenant from metadata just to satisfy a schema.

Use per-event-type schemas or required field groups. Avoid an unstructured JSON blob where different components reuse the same field names with different meanings.

### 5.2. Example event recording a capture

```json
{
  "auditEventId": "audit_1009",
  "schemaVersion": 1,
  "eventType": "CAPTURE_APPLIED",
  "tenantId": "tenant_1",
  "orderId": "ord_4001",
  "paymentObligationId": "obligation_91",
  "paymentAttemptId": "attempt_601",
  "actorType": "PROVIDER_SERVICE",
  "serviceIdentity": "verified-provider-integration",
  "operationId": "capture_op_77",
  "provider": "PROVIDER_A",
  "environment": "LIVE",
  "merchantAccountId": "merchant_12",
  "providerIntentId": "intent_ext_701",
  "financialTransactionId": "capture_ext_801",
  "amount": 480000,
  "currency": "VND",
  "ledgerEntryId": "ledger_2001",
  "stateBefore": "CAPTURE_PENDING",
  "stateAfter": "CAPTURED",
  "versionBefore": 13,
  "versionAfter": 14,
  "sourceEventId": "provider_evt_901",
  "evidenceRef": "evidence_3001",
  "causationId": "audit_1004",
  "correlationId": "flow_5001",
  "recordedAt": "2026-01-15T10:00:05Z"
}
```

The amount in the example uses the representation defined by the integration. Do not assume all currencies or all APIs use the same unit.

This event asserts the capture was applied to the ledger, not merely that a payload containing the word "captured" arrived. Versions are the actual versions of the corresponding payment aggregate; if order changes must be recorded, name the aggregate explicitly or emit a linked event instead of using one ambiguous version pair for multiple objects.

### 5.3. Distinguish the executing actor from the initiator

The customer may initiate payment, a worker sends the capture, and the provider confirms the result. Three steps have three different principals.

Never record the webhook's actor as the customer just because the payment attempt has a `customerId`. Keep `initiatingActorId` in the initial command, then link provider events via `operationId` or `causationId`.

For delegated actions, know who is acting, who or which organization is represented, and which grant was used. A complete actor chain helps detect support staff using privileges out of scope.

## 6. Identifiers and causal relationships

### 6.1. Do not use one ID for every purpose

| Identifier | Scope |
|---|---|
| `requestId` | A single HTTP request or execution |
| `idempotencyKey` | One API intent within a defined scope |
| `operationId` | One stable business effect, e.g., capture or refund |
| `providerEventId` | One event identified by the provider |
| `financialTransactionId` | One actual collection or refund per integration contract |
| `auditEventId` | One audit event recorded in the system |
| `correlationId` | Links steps within the same tracking flow |
| `causationId` | The immediate event or command leading to the current record |

A retry gets a new `requestId` while keeping the old `operationId`. Two provider events with different IDs can refer to the same capture. One capture can lead to a funds-recorded event, an obligation-satisfied event, and a fulfillment-dispatch event.

If the client supplies a correlation ID, validate its size and format or map it to an internal ID. That value aids tracing; it does not grant permissions or allow cross-tenant queries.

### 6.2. Provider scopes must be sufficiently explicit

Typical deduplication keys might be:

```text
Source event:
  (provider, environment, accountScope, providerEventId)

Financial transaction:
  (provider, environment, merchantAccountId, financialTransactionId)

API intent:
  (tenantId, actorId, operation, idempotencyKey)
```

Adjust keys to match the uniqueness guarantees the integration actually provides. If multiple object types share one storage space without cross-type ID uniqueness, include the object type.

Do not deduplicate solely by `orderId`: one order can have multiple valid transactions. Also do not deduplicate collections solely by event ID: one transaction can appear across multiple events.

### 6.3. Multiple deliveries do not mean multiple effects

An audit can record that an event was received three times—twice as a duplicate and once applied. Only one ledger entry is created for the actual capture.

If two messages share the same scope and event ID yet differ materially in content, never overwrite the old payload. Preserve evidence of the discrepancy and route for inspection per integration policy. A differing digest may require analysis under the provider contract; the difference alone is not enough to conclude the cause is an attack.

## 7. Auditing across the payment lifecycle

### 7.1. Key recording points

| Stage | Illustrative event | What must be explicitly recorded |
|---|---|---|
| Command accepted | `PAYMENT_COMMAND_ACCEPTED` | Actor, scope, obligation, pricing snapshot, policy |
| Command denied | `PAYMENT_COMMAND_DENIED` | Reason and denied action; no fabricated monetary change |
| Outbound intent persisted | `PROVIDER_OPERATION_SCHEDULED` | Operation ID, amount, currency, merchant, and outbox reference |
| Provider call outcome unknown | `PROVIDER_RESULT_UNKNOWN` | Timeout is not a definite financial failure |
| Message received | `PROVIDER_RECEIPT_RECORDED` | Reception time, source scope, evidence reference |
| Evidence verified | `PROVIDER_EVIDENCE_VERIFIED` | Verification mechanism and matching account/environment scope |
| Binding mismatch | `PAYMENT_BINDING_MISMATCH_DETECTED` | Mismatched fields and disposition; no arbitrary fund allocation |
| Collection recorded | `CAPTURE_APPLIED` | Ledger entry, transaction ID, actual state/version |
| Fulfillment allowed | `PAYMENT_OBLIGATION_SATISFIED` | Conditions met and downstream effect intent |
| Refund budget reserved | `REFUND_RESERVED` | Refund obligation, amount, and approval if any |
| Refund finalized | `REFUND_SUCCEEDED` | Actual refund transaction, ledger, and release of corresponding reservation |
| Reconciliation | `RECONCILIATION_MISMATCH_OPENED` | Compared sources, discrepancy, and handling workflow |

Event names must accurately state what happened. Never record `PAYMENT_FAILED` for every exception, because a network error does not determine whether the provider collected funds.

### 7.2. Evidence flow diagram

```mermaid
flowchart TD
    A[Command from authenticated actor] --> B[Transaction: policy + operation + audit + outbox]
    B --> C[Worker calls provider with stable operation ID]
    C --> D[Provider executes and returns result or webhook]
    D --> E[Durable reception + verification + evidence/inbox]
    E --> F[Transaction: binding + ledger + state + audit + outbox]
    F --> G[Read model and fulfillment per policy]
    H[External source reconciliation] --> I[Detect discrepancy and authorized handling command]
    I --> F
```

Audits appear both when accepting an intent and when applying evidence. The interval between those two steps can be long; it is a state to be modeled, not a gap in which to arbitrarily spawn new operations.

## 8. Couple audits with transactions

### 8.1. Ensure committed changes have mandatory audits

Within a database, the transaction recording a capture should include related updates:

```text
BEGIN
  lock inbox + payment aggregate/obligation per unified protocol
  verify evidence and binding
  insert capture into ledger if absent
  update budget and corresponding state
  write audit for decision and state transition
  write outbox if downstream effects arise
  mark inbox disposition
COMMIT
```

If a mandatory audit cannot be saved, do not commit an internal financial change and hope logs get patched later. When provider evidence has already been durably received, retain it for retry or reconciliation instead of losing track of actual funds.

Sending audits directly to a remote system after commit creates a gap if the process crashes. Save the audit or a durable audit-forwarding intent inside the local transaction, then export to the analytics store via outbox.

### 8.2. Never record success before commit

If code logs `CAPTURE_APPLIED` and the transaction rolls back, the audit may assert something that never happened. Writing business audit records inside the same transaction ensures they roll back alongside the ledger and state.

You can still emit operational logs saying "attempting to apply capture," but their naming and data tier must stay distinct from committed events.

### 8.3. Denials and rollbacks need a dedicated recording path

A `COMMAND_DENIED` audit event inserted inside a transaction that then throws an exception and rolls back can vanish with the transaction. Design a dedicated path for recording denial decisions: such as writing a record after the business transaction rolls back, or using a durable reception channel with explicit semantics.

Do not let the denial-recording mechanism accidentally commit business changes that were meant to roll back. Nor record `COMMAND_ACCEPTED` in an independent transaction before knowing the command was atomically accepted.

For invalid-authentication requests or malicious inputs that can arrive at high volume, control size, rate, and security-event logging strategies. Never let logging arbitrary untrusted payloads become a way to fill up the audit store. Applied monetary events and critical approval decisions must never be sampled like debug logs.

### 8.4. Audit failures do not reverse the outside world

If the provider already collected funds, a local audit write failure does not make the collection disappear. The system needs a local operation before the call, a stable provider identifier, and durable evidence/inbox to recover the outcome.

"Do not proceed without audit" applies to accepting new effects and committing internal state. It never permits discarding evidence of an external effect that already occurred.

## 9. Pseudocode for atomic event processing and auditing

The snippet below describes processing capture evidence already verified by the integration mechanism. This is pseudocode, not directly compilable Java. Preparing evidence or querying the provider if needed happens before long transactions, then is cross-checked under a locking protocol.

```java
void applyVerifiedPaymentEvent(VerifiedEvidence evidence) {
    transactions.execute(() -> {
        InboxRecord inbox = inboxRepository.lock(evidence.sourceEventKey());
        if (inbox.hasFinalDisposition()) {
            return;
        }

        ProviderBinding binding = bindings.findByTrustedScope(
                evidence.provider(), evidence.environment(),
                evidence.merchantAccountId(), evidence.intentId());

        if (binding == null) {
            audit.appendUnmatchedEvidence(evidence);
            inbox.markReviewRequired("UNKNOWN_BINDING");
            return;
        }

        PaymentAggregate payment = payments.lock(binding.paymentId());
        PaymentObligation obligation = obligations.lock(payment.obligationId());

        BindingDecision decision = bindingPolicy.evaluate(
                payment, obligation, evidence);
        if (!decision.isAllowed()) {
            audit.appendBindingMismatch(payment, evidence, decision);
            inbox.markReviewRequired(decision.reasonCode());
            return;
        }

        FinancialEntry existing = ledger.findCapture(evidence.financialKey());
        if (existing != null) {
            requireSameFinancialFacts(existing, evidence);
            audit.appendDuplicateEvidence(payment, existing, evidence);
            inbox.markAppliedAsDuplicate(existing.id());
            return;
        }

        evidence.requireActualCapture();
        PaymentState before = payment.snapshotState();

        FinancialEntry capture = ledger.insertCaptureWithUniqueConstraint(
                payment, evidence);
        payment.applyCapture(capture);
        obligations.applyConfirmedFunds(obligation, capture);

        AuditEvent applied = audit.appendCaptureApplied(
                payment, before, capture, evidence);

        fulfillment.evaluateAndRecordReleaseIfAllowed(
                obligation, applied.id());
        inbox.markApplied(capture.id(), applied.id());
    });
}
```

Requirements to uphold during implementation:

- `VerifiedEvidence` must never be constructed solely from a `verified = true` flag in a request. It is the output of server-side origin and data verification flows.
- Binding uses the full provider, environment, and account scope. Never take tenant/order from metadata as a substitute for mapping.
- The mismatch branch still retains evidence and audit for investigation; never allocate a collection to an arbitrary order.
- A conflict in `requireSameFinancialFacts` must lead to recording the discrepancy and proper review handling without losing the initial evidence. That disposition can run in a separate error-handling transaction after rollback.
- The unique constraint on financial transactions is the final defense against races. A preceding `findCapture` is not enough on its own.
- When a unique conflict forces transaction rollback, retry/re-read in a fresh transaction per database behavior. Never continue using a failed transaction.
- Budget transfers, audit, state, and related business outbox entries commit or roll back together within the designed scope.
- Order state may prevent unlocking fulfillment, such as a canceled order. Actual collections still must be recorded and follow-up obligations handled.

If unmapped funds have a separate external-transaction store, observed funds can be recorded there prior to allocation. Separate "observed a collection" from "booked a collection for this obligation" to avoid fabricating facts in an order's ledger.

## 10. Timing, ordering, and state machines

### 10.1. An event has multiple timestamps

| Field | Meaning |
|---|---|
| `occurredAt` | Time the event occurred per the source, with provenance recorded |
| `receivedAt` | Time the system received the message |
| `verifiedAt` | Time evidence verification completed |
| `recordedAt` | Time the audit was written in the system |
| `appliedAt` | Time the business change was applied per defined convention |

Store timestamps in a consistent convention, such as UTC, and format to appropriate timezones when reading. Never use client-declared timestamps to prove a payment occurred before a deadline.

Provider times also have their own semantics and can differ from reception order. Latency can be measured using observation times, without assuming all clocks are strictly synchronized.

### 10.2. Later-arriving events are not automatically newer

Example:

```text
Provider creates event E1: processing
Provider creates event E2: capture succeeded
Application receives E2 first, records CAPTURED
Application receives E1 later
```

The audit records both observations, while the state machine does not regress from `CAPTURED` back to `PROCESSING` just because E1 arrived late. If E1 is ignored for state-update purposes, record a disposition explaining why.

Captures, refunds, and disputes are separate events. Never rewrite a capture audit as "did not happen" when a refund occurs later; record a new refund event and link it to the corresponding collection.

### 10.3. Per-aggregate ordering is more reliable than sorting timestamps

Record an atomically incremented `aggregateVersion` or `streamSequence` under the payment aggregate's lock. It reflects the committed order of changes within that scope.

You do not need to assume a single global total order across all tenants and providers. Use causal relationships, ledger references, and versions to stitch related streams together. Sorting solely by timestamp easily creates false narratives when clocks drift or events arrive late.

## 11. Tamper resistance and defining guarantee boundaries

### 11.1. Append-only starts with access control

Foundational measures:

- Separate audit-append privileges from report-read privileges and data-administration privileges.
- Do not grant update/delete privileges on audits to application accounts unless explicitly controlled and required.
- Every amendment creates a new event linked to the original record, with actor and reason.
- Protect audit export paths, backups, and operational tools at the same level as the primary write path.
- Monitor privileged access and related configuration changes.

A table without an edit API is not necessarily immutable: privileged database accounts can still alter data. Explicitly state against whom and within what scope guarantees hold.

### 11.2. Hash chains provide tamper detection when paired with trust anchors

An optional per-stream design:

```text
hash_i = H(
  encode(streamId, sequence_i, previousHash_i, canonicalEvent_i)
)
```

`encode` must be unambiguous; canonical representation and schema version must be defined. Do not concatenate strings arbitrarily and expect systems to interpret them identically.

Writing sequences and hashes must synchronize with appends so two transactions never pick the same position. The hash field itself must not be fed back into the input computing itself.

If someone with database modification privileges can also recompute the whole chain, a hash chain stored in the same database does not suffice to prove original history. Independent checkpoints, signatures/HMAC with proper key management, or storage with tamper-resistant controls suited to system requirements are needed.

Even if the chain is untampered, it does not prove input data was genuine. Provider verification, authorization, and binding checks remain separate layers.

### 11.3. Never let amendments erase financial history

If an audit recorded the wrong display reason, append an amendment event. If the ledger misallocated funds, use an adjustment workflow or corresponding journal entries per the designed model.

Never edit `orderId` on an old capture and erase prior links. That can let one collection be used twice and destroy explainability of who changed the obligation.

## 12. Data protection and audit read permissions

### 12.1. Do not turn audits into a secret store

Never log directly:

- API keys, access tokens, session cookies, or payment client secrets.
- Sensitive authentication data of payment instruments.
- Entire unbounded payloads merely because they came from a provider.
- Addresses, phone numbers, or payer details unnecessary for audit questions.

Use internal IDs, reason codes, and references to controlled evidence. Free-text reasons must have length bounds and be labeled as user- or staff-entered content, not system conclusions.

Structured logging prevents newline characters in a reason from forging a fake line like `approved by admin`. Audit UIs must render strings as data and encode appropriately for the display context.

### 12.2. Raw evidence and filtered audits are two storage tiers

If raw bodies must be retained for investigation or verifying integration mechanisms, store them in a protected store with restricted access and retention limits per defined requirements. The primary audit references `evidenceRef` instead of duplicating bodies into every event.

Digests of raw bodies can be recorded to detect discrepancies, but:

- A digest does not authenticate the source or prove the payload is business-valid.
- The digest of a raw body differs from the digest of filtered or canonicalized JSON; name them clearly.
- If raw evidence expires, document the limits of re-verification accurately.
- Never assume digests or correlation IDs are public data.

Encrypting evidence does not replace authorization. Decryption tools, keys, backups, and exports also require access control.

### 12.3. Read, export, and resolve permissions are distinct actions

| Illustrative permission | Scope |
|---|---|
| `payment.audit.read` | View audits for authorized payments |
| `payment.audit.export` | Export datasets within assigned scope and conditions |
| `payment.evidence.read` | Access detailed evidence when needed |
| `payment.reconcile.resolve` | Submit discrepancy resolution commands; does not bypass approval |
| `payment.override.approve` | Approve exceptions within policy-allowed scope |

Audit queries must bind tenant from the security context and enforce object-level permissions. Holding a `correlationId`, `providerIntentId`, or evidence URL does not grant a user permission to read the entire flow.

Reading or exporting highly sensitive data may also require access auditing. Never include raw evidence in general reports just because a viewer has permission to see payment status.

## 13. When audits or processing systems fail

### 13.1. Acknowledge only to the durability level actually achieved

If a webhook success response means "durably received for processing," the inbox/evidence must genuinely be persisted or placed on an appropriate durable queue before responding.

Finishing ledger processing inside the webhook request is not mandatory if the architecture uses workers. However, never respond "payment applied" while holding data only in RAM.

Provider retry behavior, retention windows, and replay capabilities depend on the integration contract. Do not assume the provider will keep retrying forever until the application recovers. Reconciliation and backlog detection are required.

### 13.2. Distinguish mandatory audit channels from auxiliary logs

An analytics store or dashboard temporarily going down need not block payments if audits are persisted durably locally with a re-export path. Conversely, if a transaction cannot save mandatory trails alongside the change, never treat a temporary log line as sufficient to commit.

Design this dependency level before incidents happen. A temporary fallback option must never silently turn into an invariant bypass.

### 13.3. Recovery is not replaying every side effect

Rebuilding a read model from audits does not mean re-calling the provider for every `CAPTURE_REQUESTED` event. A historical event states what was accepted or occurred; it does not grant a new collection authority.

Separate projection rebuild mode from command/outbox execution mechanisms. When replaying to recover work, use the same operation ID, check current state, and rely on provider deduplication or reconciliation accordingly.

## 14. Reconciliation using audits and ledgers

### 14.1. Layers that must be compared

A reconciliation flow can check:

```text
Provider transaction
    <-> internal provider binding
    <-> ledger entry
    <-> payment obligation allocation
    <-> order state / fulfillment release
    <-> audit evidence and decision
```

Never treat a single external file or report as the source of truth for every concept. For example, capture and settlement are two different milestones; compare matching transaction types, account scopes, and time semantics.

Useful discrepancies to detect:

- Provider captured, but not yet recorded or mapped internally.
- Ledger has a collection lacking appropriate evidence or binding.
- One capture allocated across multiple obligations outside policy.
- Refund exists at provider while local remains `UNKNOWN`.
- Order unlocked with insufficient amount or unmet conditions.
- State changed without corresponding mandatory audit.

### 14.2. Discrepancies must create an auditable workflow

When a discrepancy is detected, record `reconciliationCaseId`, discrepancy type, evidence, data versions, and involved objects. Resolution commands require permissions, policy checks, and approval if required.

Approvals must bind to the relevant payment, amount, action, and version. An approval for refund A cannot be used to refund transaction B; material data changes require re-verification.

Close the case with a new event describing the resolution and ledger/action references. Never delete old discrepancies to make reports look clean.

### 14.3. Do not count audit events to infer money

For example, a `480.000 VND` collection has:

```text
1 PAYMENT_COMMAND_ACCEPTED
1 PROVIDER_OPERATION_SCHEDULED
3 PROVIDER_RECEIPT_RECORDED
2 DUPLICATE_EVIDENCE_OBSERVED
1 CAPTURE_APPLIED
1 PAYMENT_OBLIGATION_SATISFIED
```

Total funds collected remain one `480.000 VND` transaction per the reconciled ledger. Events describe different perspectives of the same flow, not independent sums of money.

## 15. Example investigation of an event sequence

Suppose order `ord_4001` needs to collect `480.000 VND`:

1. An authorized actor sends a payment command. The transaction creates `attempt_601`, reserves budget, and writes audit plus outbox for `capture_op_77` per flow policy.
2. Worker calls the provider. Provider processes successfully, but the response is lost. Local records an unknown outcome; it does not create `capture_op_78` to retry arbitrarily.
3. Provider sends event E1 confirming capture C1. System receives, verifies, matches binding, and writes ledger L1 plus audit A1.
4. Another event E2 with a different ID also describes C1. System records duplicate evidence, links L1, and adds no extra funds.
5. Stale state event E0 arrives late. Audit logs the disposition; state machine does not regress from captured to processing.
6. Staff inspects the order using granted read permissions. They see the chain of operations, evidence, ledger, and policy without needing secrets or direct state edits.

An investigation must answer why E2 did not create a new collection, why E0 did not change state, and which audit shared the transaction with L1. Finding only a correlation ID without finding the ledger/binding leaves the evidence chain incomplete.

## 16. Testing attack and failure scenarios

### 16.1. Scenario matrix

| Scenario | Test method | What to prove |
|---|---|---|
| Spoofed actor | Send `actorId`, `role`, `approved` in body | Audit and authorization use trusted sources |
| Cross-tenant | Query audit/evidence using another tenant's ID | Cannot read or export out of scope |
| Transaction hijacking | Event mentions a different order from mapping | Does not allocate funds by metadata; evidence and review exist |
| Wrong amount/currency | Evidence mismatches obligation | Does not unlock order; discrepancy is not lost |
| Wrong account or environment | Object succeeded in another scope | Does not assign funds to current merchant |
| Unverified webhook | Send payload containing word success | Does not generate `CAPTURE_APPLIED` or ledger from untrusted data |
| Same event received repeatedly | Replay source event | Multiple receipts may appear, but one corresponding effect |
| Different events, same capture | Send E1, E2 both for C1 | One ledger entry; audit links duplicate |
| Same event ID, different content | Materially alter payload | Does not overwrite old evidence; discrepancy inspection flow exists |
| Out-of-order events | Processing arrives after captured | Observation recorded without regressing state |
| Provider timeout | Provider acted, local unknown | Audit records unknown state and old operation ID |
| Crash before commit | Stop mid-way through ledger/audit update | Entire transaction rolls back; inbox remains reprocessable |
| Crash after commit | Stop before acknowledge | Retry does not double-record funds or double-ship |
| Mandatory audit save failure | Force audit insert to fail | Does not commit ledger/state alone without trails |
| Audit export outage | Stop external analytics store | Local trails remain durable with export backlog |
| Denial decision rollback | Throw error in business transaction | No fake accepted record; denied logged via proper separate path |
| Log injection | Reason contains newlines or log-like text | Does not forge events in UI or logs |
| Data leak | Plant sample token/secret in payload | Does not appear in normal audits/read models |
| Unauthorized audit tampering | Try update/delete with application account | Blocked by permission model; appropriate detection exists |
| Rewritten hash chain | Simulate privilege to alter entire stream | Independent checkpoint detects it or guarantee limits are explicitly stated |
| Replay rebuild | Rebuild projections from history | Does not re-call capture/refund as new commands |
| Funds after cancellation | Real event arrives when order closed | Fact recorded; no auto-shipping; follow-up obligation exists |
| Misused approval | Approval from another payment/version | No exception outside approved scope |
| Manual resolution | Staff closes reconciliation case | Has actor, permission, reason, and ledger/action reference |

### 16.2. Testing concurrency with synchronization points

Use barriers or latches so two workers reach the C1 transaction check simultaneously. Do not merely insert `sleep` and hope a race happens.

A test schedule:

```text
1. E1 and E2 are durably accepted; both describe C1.
2. Worker A locks aggregate and prepares to record C1.
3. Worker B must wait under the same protocol or contend on the unique key.
4. A commits ledger + state + audit + inbox disposition.
5. B re-reads existing C1, checks financial facts, and records duplicate evidence.
6. Total collected increases only once; no two effective fulfillment commands exist.
```

Repeat with A rolling back before commit and with A crashing after commit. Check both data outcomes and the audit story: there must be no committed `CAPTURE_APPLIED` for a rolled-back ledger entry.

### 16.3. Invariant-based assertions

Beyond HTTP status, verify:

- Every critical committed ledger/state transition has mandatory audits and exact references.
- No audit asserts success for a rolled-back transaction.
- One actual capture has one recording and valid allocation scope.
- Every durably accepted evidence item has a disposition or remains in a processable backlog.
- Audits state accurate actor, merchant, environment, policy, and version.
- Denied, duplicate, unknown, applied, and review events are not lumped under one generic success/failure label.
- Queries, exports, and evidence access enforce object-level authorization.
- Rebuilds and retries create no new financial effects beyond existing intents.

Do not write an assertion claiming "each payment has only one audit event." A valid flow needs multiple events; what must be deduplicated are business effects and their corresponding applied-event types, not the entire history.

## 17. Operations and alerting

Signals to monitor include:

- Payments with state transitions missing mandatory audit or ledger references.
- Spikes in binding errors, unmapped events, or payload differences for the same source ID.
- Operations stuck in unknown state, unprocessed inbox items, delayed audit export outbox.
- Frequent manual overrides or repeated out-of-scope audit access attempts.
- Discrepancies among provider, ledger, obligation, and fulfillment state.
- Attempts to alter/delete audits or modify checkpoints, keys, and retention settings out of process.

Alert thresholds depend on traffic, payment methods, and normal processing times. Do not treat a single timeout or method switch as definitive proof of fraud.

Incident response procedures must define who can view evidence, who can repair mappings via commands, who can approve refunds, and how unfinished obligations are tracked. Retention periods and evidence export procedures must follow the organization's actual requirements; do not assume one generic number fits every system.

## 18. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| Having logs means having audits | Audits require semantics, provenance, authorization, and links to committed data |
| A webhook signature is enough to mark paid | Still must verify binding, amount, currency, merchant, and obligation |
| Unique source event ID means no duplicate money | Multiple source events can describe the same financial transaction |
| Recording accepted early avoids losing traces | Can create fake successes if the business transaction rolls back |
| Timeout means payment failed | Outcome may be unknown; requires operations and reconciliation |
| Payload hash proves the provider sent it | Hashing only aids content comparison; it does not authenticate origin |
| Append-only in code stops every administrator | Requires permissions, privilege controls, and appropriate trust anchors |
| Putting everything in audit helps investigations | Over-collection increases leakage and unnecessary access risks |
| Replaying audits means re-executing payments | Rebuilding projections and executing effects are two separate mechanisms |

## 19. Practice exercises

### Exercise 1: Design an audit schema

A system has multiple tenants and merchant accounts. Captures can be confirmed by webhook or server-to-server queries. Staff may request refunds, but amounts above an internal threshold require another person's approval.

Specify required fields for `CAPTURE_APPLIED`, `REFUND_RESERVED`, `REFUND_SUCCEEDED`, and `COMMAND_DENIED`. Indicate which fields are server-derived, which are caller-declared inputs, and which reference proves approval scope.

Hint: initiator, approver, and confirming provider are not the same actor.

### Exercise 2: Two events for the same collection

E1 and E2 have different event IDs yet both describe capture C1 worth `480.000 VND`. Worker A commits E1 and crashes before responding; E1 is redelivered, while E2 is processed concurrently.

Describe the deduplication keys, transaction boundaries, and audits needed. Explain why counting successful events or deduplicating only E1 is insufficient.

Hint: receipt, source event, financial transaction, and audit event are four distinct scopes.

### Exercise 3: Audit store outage

The remote audit analytics store goes down for 30 minutes. The business database remains operational; a webhook reporting an actual collection just arrived.

Compare two architectures: sending audits solely via HTTP after commit versus persisting audits/outbox durably inside the local transaction. Determine when processing can continue, when it must stay pending, and which data guarantees post-outage recovery.

Hint: neither may you ignore the fact that funds were collected, nor commit a critical change without the trails mandated by design.

## 20. Implementation checklist

- [ ] Audits, webhook receipts, inbox, ledger, and operational logs have distinct semantics.
- [ ] Critical events bind to trusted actor, tenant, order/obligation, provider scope, and policy.
- [ ] Amount, currency, version, and before/after states come from synchronized actual data.
- [ ] Operation IDs, source event IDs, financial transaction IDs, and causal links are present.
- [ ] Event deduplication does not replace capture, refund, or fulfillment deduplication.
- [ ] Mandatory audits and related business updates commit atomically within designed boundaries.
- [ ] Denials, rollbacks, and unknown provider outcomes are recorded with accurate semantics.
- [ ] Unmapped or conflicting evidence remains durable with a handling workflow.
- [ ] Late events do not regress state; amendments do not erase history.
- [ ] Append, read, export, evidence-view, and reconciliation permissions are separately controlled.
- [ ] Tamper-resistance controls fit the threat model with explicit guarantee boundaries.
- [ ] Unnecessary secrets and personal data do not appear in ordinary audits.
- [ ] Recovery/rebuild does not replay financial effects as new commands.
- [ ] Tests cover races, duplicates, timeouts, crashes, audit failures, and cross-tenant access.
- [ ] Reconciliation and alerts cover backlogged obligations, evidence, or operations.

Payment event auditing is valuable when it connects trusted evidence to committed decisions and effects. A good history must explain which funds, belonging to which obligation, were processed under which rule, and why retries or late events never corrupted permissions, amounts, or states.
