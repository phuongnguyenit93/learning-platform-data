# Refund audit entry: recording verifiable refund decisions and outcomes

## 1. What must a refund audit entry prove?

A **refund audit entry** is a structured record of a significant decision, change, or outcome in the refund lifecycle. It helps explain who did what, under what authority, based on which data and approvals, for which amount, and which outcome the system accepted.

In the Refund Rules chapter, audits are not merely for knowing an endpoint was called. Refunds are operations that can be abused by editing amounts, swapping source transactions, self-approving, duplicate refunding, or ignoring pending items. A `refund success` line lacking transaction identifiers and state semantics is insufficient to investigate those scenarios.

For example, staff approved a 97,200 VND refund, yet the dispatched operation was for 197,200 VND. If the audit records only "approved" and "refunded," the system cannot pinpoint which approved content was altered. A useful audit entry must link the decision to the exact refund plan, revision, amount, and executed source of funds.

The goal of this lesson is to design audit records connected to business invariants, state machines, object-level permissions, transactions, idempotency, and logic attack testing. Audits must reflect business logic that was actually checked; they do not replace performing those checks.

## 2. Distinguishing business audits, source facts, ledgers, and technical logs

| Record type | Question answered | Must not be inferred as |
|---|---|---|
| Refund audit entry | Which decision or change was accepted, who acted, and on what basis? | Every logged request created a monetary effect |
| Provider observation/receipt | What did the provider return or send, via which source? | Authenticated payload is always eligible to update a refund |
| Monetary ledger/effect record | Which monetary effect was verified and recorded? | You can sum every amount field in audits to get total refunded money |
| Security log | Who attempted a denied action, privilege escalation, or payload tampering? | A denied attempt is a succeeded refund |
| Technical log/trace | Where did the request go, what failed, how long did it take, how many retries? | A pre-commit success log proves the transaction committed |
| Audit projection/export | View or copy serving search, operations, and reconciliation | It is always as fresh as the source of truth or authorized to edit business state |

A webhook with a valid signature can still describe a different provider account, a different refund, a different amount, or an old operation. Saving the receipt preserves source facts; accepting `REFUND_SUCCEEDED` requires additional business reconciliation.

Likewise, approval is not cash flow. A worker's message stating it sent a request is not proof the provider refunded the money. These distinctions must appear in event names and audit structures.

## 3. Defining an event vocabulary aligned with the state machine

Name events specifically enough so readers never have to guess which stage "refunded" means.

| Illustrative event | Permitted assertion | Basis to link |
|---|---|---|
| `REFUND_REQUESTED` | Refund request was accepted into the business workflow | Requester, target object, reason, proposed content |
| `REFUND_ASSESSED` | Eligibility conditions and amount were calculated/assessed | Calculation snapshot, allocation, policy version |
| `REFUND_APPROVED` | Authorized person or policy approved specific content | Approval decision, plan revision, permission scope |
| `REFUND_REJECTED` | A request received a rejection decision | Reason and deciding principal/rule |
| `REFUND_RESERVED` | Refund capacity and entitlements were reserved | Reservation, capture, allocation, related balances |
| `REFUND_SUBMISSION_RECORDED` | System recorded a dispatch attempt per dispatch model | Operation, dispatch reference; does not assert refunded |
| `REFUND_OUTCOME_UNKNOWN` | Outcome undetermined after communication failure | Existing operation, error observation, reservation status |
| `REFUND_SUCCEEDED` | Refund effect was verified and applied | Provider refund ID, monetary record, plan, and reservation |
| `REFUND_FAILED_FINAL` | Grounds exist that operation can no longer refund per source contract | Reconciled source outcome and handling decision |
| `REFUND_RESERVATION_RELEASED` | Reserved amount was validly released | Reservation and safe-release grounds |
| `REFUND_RECONCILIATION_REQUIRED` | Discrepancy or fact could not be applied normally | Receipt, discrepancy type, and reconciliation case |

This is an illustrative vocabulary, not mandatory names for every system. Multiple changes may be combined in one atomic decision; in that case, the payload must reflect all related effects completely.

Do not label all stages generically as `REFUND_ISSUED` if users might interpret that as money already refunded. Also never generate a success event merely because an authorized user clicked approve.

In this lesson's model, each accepted business change increments `refundVersion` by one and has exactly one corresponding canonical audit entry. If one transaction produces multiple entries, add ordering such as `eventIndex`, or a clearly defined independent audit sequence.

Network send attempts, source observations, and denied access attempts may be stored in separate stores. Do not force them to share the same version sequence as business state changes while still assuming one entry per version.

## 4. Data fields and authoritative sources

| Data group | Illustrative fields | Authoritative source and trust conditions |
|---|---|---|
| Entry identity | `eventId`, `eventType`, `schemaVersion` | Server-generated and schema-validated per contract |
| Scope | `tenantId`, `refundId`, `orderId`, `captureId` | Server-verified relationships, not merely taken from payload |
| Ordering | `refundVersion`, `previousVersion` | Assigned within the aggregate update protocol |
| Principal | `actorType`, `actorId`, delegate if any | Verified authentication context or service identity |
| Approval | `approvalId`, approver, `planRevision`, approved scope | Valid decision for the exact executed content |
| Money & entitlement | `amountMinor`, `currency`, `currencyScale`, allocation/plan reference | Accepted calculation snapshot and original transaction |
| State | `fromState`, `toState`, effect references | State read and updated inside the transaction |
| Source facts | Provider account, operation/refund ID, verification reference | Authenticated and reconciled integration outcome |
| Processing links | `commandId`, `operationId`, `correlationId`, `causationId` | Durable identifiers for tracing the same flow |
| Timing | `recordedAt`, `receivedAt`, `sourceOccurredAt` | Distinguish recording clock, receipt time, and source-reported time |
| Reason | `reasonCode`, bounded notes | Business codes; notes remain untrusted data |

### Do not conflate requester, approver, and executor

A refund may be requested by a customer, prepared by support staff, approved by a manager, and executed by a worker. Audits must preserve all those roles. Do not record the actor of `REFUND_SUCCEEDED` as the customer merely because the customer owns the order, when the actor applying the outcome is the payment-processing service.

If acting on behalf of someone is supported, record both the actual operator and the represented principal, along with the authority basis reference. A client-declared `onBehalfOf` field does not establish delegation authority.

If a user account is later locked or renamed, history must still trace the principal who acted. Avoid designs where deleting an account cascades and wipes audits. Identifying info stored in audits must be limited to policy needs, never arbitrarily duplicating full profile attributes.

## 5. Example entry when a refund transitions from unknown to succeeded

Suppose a 97,200 VND refund was reserved from an original 306,600 VND capture. The worker sent the operation yet lost the response, leaving the refund in `UNKNOWN`. Later, a verified source observation shows the operation succeeded.

```json
{
  "eventId": "audit-rf81-v7",
  "eventType": "REFUND_SUCCEEDED",
  "schemaVersion": 1,
  "tenantId": "tenant-a",
  "refundId": "refund-81",
  "refundVersion": 7,
  "previousVersion": 6,
  "orderId": "order-41",
  "captureId": "capture-12",
  "operationId": "refund-operation-81",
  "commandId": "command-502",
  "actor": {
    "type": "SERVICE",
    "id": "refund-result-processor"
  },
  "approval": {
    "decisionId": "approval-33",
    "approvedBy": "staff-8",
    "planRevision": 3
  },
  "calculation": {
    "snapshotId": "refund-plan-81-r3",
    "policyVersion": "refund-policy-v4",
    "amountMinor": 97200,
    "currency": "VND",
    "currencyScale": 0
  },
  "change": {
    "fromState": "UNKNOWN",
    "toState": "SUCCEEDED",
    "reservationId": "reservation-81",
    "monetaryRecordId": "refund-effect-901"
  },
  "source": {
    "providerAccountId": "merchant-main",
    "providerRefundId": "provider-refund-88",
    "observationId": "receipt-709",
    "verificationReference": "verification-709"
  },
  "sourceOccurredAt": "2026-11-22T03:00:00Z",
  "receivedAt": "2026-11-22T03:02:00Z",
  "recordedAt": "2026-11-22T03:02:01Z"
}
```

Identifiers and timestamps are illustrative data. The entry contains no OTPs, access tokens, card security codes, or full raw webhooks. It links to separately managed evidence and to the authoritative monetary record.

Before this result, 97,200 VND sat in the reserved bucket. Afterward, it moves to the refunded bucket. Remaining new-issuance capacity does not increase just because the reservation settled; nor does it decrease again by both adding succeeded amount and keeping the pending item intact.

If the audit stores before/after balances to aid investigation, those values must come from the same transactional decision, tagged with scope such as capture and currency. Never read a figure from cache and treat it as an authoritative balance snapshot.

## 6. Audits must bind atomically to local decisions

### 6.1. Two write patterns that easily produce false evidence

```text
UPDATE refund to SUCCEEDED
COMMIT
INSERT audit

Risk: process crashes after commit → succeeded state without audit.
```

```text
INSERT audit REFUND_SUCCEEDED
COMMIT
UPDATE refund and ledger

Risk: update fails → audit asserts an outcome never applied.
```

Within the same database, changes to refund, monetary record, reservation, audit, and outbox should share an appropriate transaction. A local audit append failure within that boundary must fail the transaction, rather than being caught and ignored to let the commit proceed.

This does not mean a local transaction rolls back external money. If the provider already refunded yet the local write fails, funds may still have moved. The system must preserve or re-receive the source fact, then re-apply the same outcome idempotently; never dispatch a new refund to "redo it for complete audit."

### 6.2. General flow

```mermaid
flowchart TD
    A[Observation from response, webhook, or query] --> B[Authenticate and persist receipt per intake protocol]
    B --> C[Reconcile exact refund, funding source, and amount]
    C --> D{Can apply normally?}
    D -->|Yes| E[Transaction: monetary record, reservation, refund, audit, outbox]
    D -->|No| F[Keep facts and create reconciliation case]
    E --> G[Commit]
    G --> H[Emit audit copy from outbox]
    H --> I[Search store or independent audit store]
```

An external audit store being temporarily unreachable need not force rolling back a local decision that already committed its durable audit and outbox together. In that case, monitor the backlog, retry export, and alert on lag per policy. Never mark as exported before the corresponding delivery mechanism finishes.

Conversely, if a design only sends audits to a remote service post-commit without a local durable record or intent, it has an audit-loss window if the process crashes. Log/tracing sampling is also unsuitable to replace complete mandatory business audits.

## 7. Java example: creating an entry from a reconciled outcome

The snippet below illustrates business ports, not a standalone compilable class. The receipt was already durably persisted via the intake protocol; the example shows the happy path for an outcome applicable normally. Monetary record, reservation, refund, audit, and outbox share a local database.

```java
ApplyResult applySuccessfulRefund(ObservationId receiptId) {
    return transactions.required(() -> {
        var receipt = observations.lockVerifiedReceipt(receiptId);
        if (receipt.isApplied()) {
            return receipt.savedApplyResult();
        }

        var refund = refunds.lockByTrustedOperationMapping(
                receipt.verifiedProviderAccount(),
                receipt.operationReference());

        var outcome = reconciliation.requireMatchingSuccessfulRefund(
                receipt, refund);

        var existingEffect = monetaryRecords.findRefundEffect(
                outcome.providerAccount(), outcome.providerRefundId());
        if (existingEffect != null) {
            reconciliation.requireSameBusinessMapping(
                    existingEffect, refund, outcome);
            observations.markAppliedToExistingEffect(receipt, existingEffect);
            return ApplyResult.alreadyApplied(existingEffect.id());
        }

        var before = refund.snapshot();
        var reservation = reservations.lockForRefund(refund.id());
        rules.requireApplicableSuccess(refund, reservation, outcome);

        var effect = monetaryRecords.recordVerifiedRefund(outcome, refund);
        reservations.settleOnce(reservation, effect);
        refund.markSucceeded(Math.incrementExact(before.version()), effect);

        var entry = auditFactory.refundSucceeded(
                before,
                refund.snapshot(),
                effect,
                reservation,
                receipt,
                executionIdentity.currentService(),
                clock.instant());

        refunds.saveWithExpectedVersion(refund, before.version());
        auditEntries.append(entry);
        outbox.appendAuditEntryCreated(entry);

        var result = ApplyResult.applied(effect.id(), entry.eventId());
        observations.markApplied(receipt, result);
        return result;
    });
}
```

Contracts that must be guaranteed on implementation:

- `lockVerifiedReceipt` does not mean merely checking a `verified: true` flag from a request. Source identity and verification status are established by an authorized adapter.
- Mapping to the refund relies on established provider account and operation links, not on an arbitrary tenant/refundId declared in the payload.
- `requireMatchingSuccessfulRefund` verifies effect type, source transaction, amount, currency, and operation link. Mismatches must enter reconciliation preserving the receipt, never deleted or retried into an infinite error loop.
- Monetary records have uniqueness for source effects at the right account/environment scope; not relying solely on webhook ID. Handling unique-constraint contention must sit in the adapter or appropriate transaction protocol.
- The existing-effect branch assumes the prior application committed effect, refund, and audit consistently. If actual data diverges, investigate rather than using the duplicate branch to hide errors.
- `settleOnce` does not credit money again or release extra capacity on duplicate delivery. `saveWithExpectedVersion` checks exactly one object updated and rolls back on conflict.
- `auditFactory` constructs entries from accepted state and evidence. Never deserialize a complete entry from a client or provider payload and append it directly.
- Failure appending audit or outbox rolls back the entire local application; the durable receipt remains for reprocessing, without creating a new refund operation.

If the ledger or refund service lives in another system, do not assume the example's transaction covers them. Define authoritative source events, coordination protocols, and audit write points at each boundary.

## 8. Idempotency and ordering: what to audit when events arrive repeatedly?

### 8.1. Do not create multiple business successes for the same effect

A response, a webhook, and a query may all confirm one provider refund. All three observations may be stored for investigation, yet only one monetary effect and one `REFUND_SUCCEEDED` decision are created for that business application.

```text
Receipt A → provider refund X → effect X → audit success version 7
Receipt B → provider refund X → links to existing effect X
Receipt C → provider refund X → links to existing effect X
```

Do not call all three entries three succeeded refunds and hope readers deduplicate them. Conversely, two different provider refund IDs can be two actual cash flows, even when tied to the same order. Never drop a transaction merely because the order was already marked fully refunded.

Client idempotency, provider idempotency, observation deduplication, and effect deduplication address different boundaries. Audits must link them via references, without merging all IDs into one ambiguous field.

### 8.2. Business version matters more than timestamp for application ordering

With a one-entry-per-change model, you can enforce unique `(tenantId, refundId, refundVersion)`. Same version with a different eventId or content must be a conflict to handle, not automatically treated as a valid duplicate.

Equal timestamps or clock skew do not decide who approved first or who sent later. `sourceOccurredAt` may be much earlier than when the server received it. Read timelines by business version; display timestamps with accurate meaning and never edit recording times to pretend an entry existed earlier.

### 8.3. Audit exports can deliver duplicates

An outbox publisher may send successfully and crash before marking sent. The receiving store must deduplicate by eventId and verify matching content/version. Same eventId with different payload must not silently overwrite.

If a projection receives a version out of order ahead of time, hold it pending or request backfill per protocol. Distinguish "received" from "applied" so a delayed entry waiting for a prior version is not permanently dropped.

## 9. Recording amounts and approvals without creating misleading evidence

### 9.1. A single amount field is insufficient without semantics

Request, approved, reserved, and succeeded events may all carry 97,200 VND without representing four refunded payouts. Amounts must carry meaning per eventType or an explicit monetary-effect field.

Total succeeded refunds should come from authoritative monetary ledger/effect records. Audits link to those records for explanation, rather than replacing them by summing every timeline row.

For partial refunds, preserve calculation snapshot references and refunded item/tax/fee components. For multiple payment sources, record each share by capture, instrument, and currency. Never let one total figure obscure that one part succeeded while another remains unclear.

### 9.2. Approvals must bind to the exact content

Approval entries must show plan revision, amount/currency, entitlements, funding sources, and permitted scope. Execution entries must reference a decision still valid for that exact content.

If the plan changes from 97,200 to 197,200 VND, history must show re-evaluation or re-approval per rules. Never edit an old approval entry to make it look as though it approved the new number.

When applying cumulative thresholds or non-self-approval rules, store references to the verification decision and explanatory facts, such as the evaluated cumulative scope and true identities. A free-text note saying "permissions checked" is insufficient if the decision and executed content cannot be traced.

### 9.3. Unclear outcomes still require accurate language

Timeouts must not be audited as `REFUND_FAILED_FINAL` without conclusive grounds. Exhausting retry budgets also does not authorize recording reservation release.

If success arrives late after `UNKNOWN`, append the succeeded decision linked to the same operation. Never delete the prior unknown entry; it explains why budget was held and why the outcome was recorded late.

## 10. Write permissions, read permissions, and bypass paths

### 10.1. Do not let audits become a refund execution API

An endpoint taking arbitrary `eventType`, `approvedBy`, `toState`, and `amount` and updating the refund from the entry is a dangerous bypass. Business commands must be authenticated and checked for permissions and invariants first; audits are the output of that decision.

Staff with case-view permissions do not automatically have approval permissions. Users with approval permissions cannot automatically edit an old entry or swap funding sources. Manual operations and exceptions require separate permissions, reasons, and grounds.

At the storage layer, regular application accounts may be restricted to appending audits via controlled paths, disallowing routine UPDATE/DELETE. However, forbidding entry edits alone is insufficient: protect refund and ledger update paths too, otherwise privileged actors can change state while skipping audits.

### 10.2. Reading strictly by tenant and object

Every timeline query, export, search, and evidence download must enforce permission scopes before returning data. Knowing `refundId` or `eventId` does not grant permission to read audits.

A customer-facing projection may redact staff identities, internal reasons, or risk signals. Filtering responses must not alter the source entry. Internal exports must also never skip tenant checks merely because the caller holds a support role.

### 10.3. Notes have no authority as decisions

Text saying "manager approved" in a user note is just text without a verified approval record. Never infer authority from free-form strings.

Notes must be size-bounded, rendered safely by context, and prevented from forging log structure via control characters. Avoid logging entire requests just to have more info, as they may hold secrets or unnecessary personal data.

## 11. Append-only, integrity proofs, and evidence limits

Immutability must be described relative to the threat model: can APIs edit it, what privileges does the application account hold, what can database admins do, and who controls backups or anchor stores.

A digest or hash chain can aid tamper detection:

```text
canonicalEntry = serializeCanonical(
    chainId, tenantId, refundId, refundVersion,
    eventId, eventType, schemaVersion,
    actor, decisionReferences, moneyReferences,
    stateChange, recordedAt, sourceReferences
)

entryDigest[n] = HASH(domainTag || entryDigest[n-1] || canonicalEntry[n])
```

Canonicalization must specify encoding, field ordering, representations of money/time/nulls, and data delimiters. Fields holding the digest itself must not create a self-referential cycle. Persist algorithm version and serialization contract so old entries remain verifiable later.

A hash stored alongside data does not stop someone able to edit both entry and hash. HMACs or signatures improve tamper detection when keys are properly managed, yet do not prove the original decision valid if a component authorized to sign produced false data.

A self-consistent chain is also incomplete proof: trailing entries could be truncated alongside the local head. Detecting that requires trusted version/digest checkpoints in an independent control domain and checking chain completeness. Batch anchoring protects only up to the anchored checkpoint; newer entries retain an unanchored gap externally.

These mechanisms complement authorization, transactions, idempotency, and backups. Never use signatures as an excuse to accept wrong-tenant requests, nor use hash chains as proof money arrived from a provider.

## 12. Corrections, recovery, and storing sensitive data

### 12.1. Correcting via a new record

If a decision recorded a wrong reason or needs business adjustment, append an authorized correction entry linked to the affected entry. Distinguish description fixes from monetary changes: adding a note must never turn into a new refund operation.

If missing audits are discovered after an incident, reconcile monetary ledger, receipts, outbox, backups, and external sources. Recovered records must show recovery source and recovery time; never backdate `recordedAt` to make them look as if they existed intact from the start.

Do not create an extra ordinary `REFUND_SUCCEEDED` merely to patch missing data without verifying whether the effect was already recorded. Distinguish original entries, recovery evidence, and post-incident adjustment decisions.

### 12.2. Data minimization from the schema level

Audits are commonly replicated to search stores, backups, and reconciliation systems. Therefore, never write card security codes, credentials, access tokens, authentication data, or unnecessary payout account details into entries.

Store references to access-controlled, retention-governed evidence instead. Record verification type, key identifier, or appropriate verification reference without storing secrets used for verification.

Masking, deletion, or de-identification policies must be designed alongside integrity and storage mechanisms. Editing hashed payloads breaks tamper checks; never silently recompute hashes and claim no edits occurred. Backups and anchor stores also require access scopes, retention, and recoverability matched to their purpose.

### 12.3. Tracking exports and re-readability

Track which entries were exported, which version projections have reached, and whether gaps or conflicting payloads occurred. Turning off search systems must not lose the local audit source; conversely, having a local source is insufficient if data expired locally before mandatory copies were saved per policy.

Schema evolution must preserve how old entries are interpreted. Do not change the meaning of `amountMinor` or `eventType` under the same `schemaVersion` and let current readers re-interpret the past under new rules.

## 13. Testing audit correctness and abuse scenarios

| Scenario | Setup and action | Outcome to prove |
|---|---|---|
| Happy path | Apply properly reconciled refund | Monetary record, reservation, refund, and entry commit together with full basis links |
| Approval is not money | Approved but not yet dispatched/refunded | No entry asserting money was refunded |
| Spoofed actor | Send admin actorId/approvedBy in request | Canonical actor and approver come from verified identity/decision |
| Cross-access | Swap tenant, refundId, or eventId on read/export | No unauthorized timeline, amounts, or evidence leaked |
| Post-approval plan edit | Edit amount, source, or entitlement | Execution entry cannot use wrong-revision approval; history unedited |
| Audit insert failure | Inject failure after ledger write before local audit append | Entire local application rolls back; receipt remains for reprocessing |
| Externally refunded funds | Provider completes refund yet local transaction fails | Recovers from same facts/operation, no new refund sent to patch audit |
| Outbox failure | Make outbox insert fail inside transaction | Does not commit new state without designed export intent |
| Export store down | Local commit succeeds while external store unreachable | Entry and outbox stay durable, backlog monitored and safely resent |
| Duplicate messages | Publisher redelivers same event multiple times | One entry in projection; same ID with differing payload detected |
| Multiple observations same money | Response, webhook, and query all report refund X | Multiple receipts may exist, yet one effect and one business success transition |
| Two real cash flows | Two distinct provider refund IDs relate to one order | Both stored and reconciled, neither dropped just because refund/order succeeded |
| Timeout | Unknown whether source refunded | Semantically accurate UNKNOWN entry, no false final failure or fake release |
| Late outcome | UNKNOWN then receives verified success | Appends new outcome, preserves unknown history and same operation |
| Concurrency | Two workers apply same outcome simultaneously | Unique/lock/version preserves one effect and one success entry |
| Version conflict | Same refundVersion with different content | Blocked or conflicted, never silently overwritten |
| Wrong time ordering | Equal timestamps or early/late source-reported times | Application order follows business version, timestamps kept distinct |
| Edit/delete entry | Use API or regular application account | Blocked by configured permission controls; no arbitrary admin bypass |
| Tail truncation | Delete entries and local head in test environment | Independent checkpoint detects missing anchored part; unanchored bound identified |
| Data leak | Send request with credentials or sensitive info | Entry/log/export stores no secrets outside allowed schema |
| Recovery and old schema reads | Restore backup or use newer reader | Links, versions, recovery source, and old entry semantics remain verifiable |

Tests must inspect actual persisted data, not merely HTTP responses or one log line. For rollbacks, inject faults right between ledger, reservation, refund, audit, and outbox. For race conditions, use synchronization points so workers actually hit outcome application simultaneously.

Export tests must also cover successful sends where the publisher crashed before marking sent, as that is a natural source of duplicate messages. Recovery tests must distinguish rebuilding a projection from establishing evidence for a lost original audit entry.

## 14. Reading a refund audit trail for investigation

An authoritative timeline should be retrieved within a permission-checked tenant and refund scope. Illustrative query pattern:

```sql
SELECT refund_version,
       event_type,
       recorded_at,
       actor_type,
       actor_id,
       operation_id,
       monetary_record_id
FROM refund_audit
WHERE tenant_id = :authorized_tenant_id
  AND refund_id = :authorized_refund_id
ORDER BY refund_version;
```

Parameters must be bound and permission scopes determined server-side. This illustrative query omits pagination, projections, or snapshot-isolation checks of a specific system.

During investigation, sequentially cross-check requested content, calculated plan, revision-matched approval, reservation, dispatched operation, and verified monetary effect. Locate where amount, source, principal, or state diverged, while also checking unapplied receipts and export gaps.

Conclusions should pinpoint which facts are primary sources, which decisions committed, and which parts require reconciliation or were recovered. A trustworthy refund audit entry must enable explaining all of this without guessing from generic success log lines.
