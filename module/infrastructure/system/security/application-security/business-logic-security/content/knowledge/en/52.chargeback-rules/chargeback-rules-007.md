# Chargeback Audit History: Audit Trail for Payment Disputes

In the **Chargeback Rules** chapter, audit history is a record capable of reconstructing a dispute: what data arrived, who performed which operation, which permissions and versions a decision relied upon, which evidence was submitted, and which financial effects were recorded. A list of timestamped logs is insufficient if events cannot be linked to the exact case and decision.

This history is also a business security control. If staff can modify trails after bypassing approval, duplicate callbacks record money twice, or the system deletes an error state to create the impression of an on-time submission, the application loses the ability to detect and explain improper behavior.

This lesson focuses on business invariants, state machines, object-level authorization, transactions, idempotency, and logic abuse testing. State names and policies in the examples are illustrative designs; actual event semantics, response rounds, deadlines, and monetary transactions must be mapped to the authoritative source of the integration.

## 1. Objectives and Questions the History Must Answer

After this lesson, you will be able to:

- Distinguish business audits from operational logs, source messages, and monetary ledgers.
- Design events with clear identity, causality, versioning, and timestamps.
- Write state changes alongside audits atomically in transactions without losing external events.
- Handle duplicates, late arrivals, corrections, and replays without repeating business side effects.
- Protect integrity, read permissions, and scoped exportability of the history.

A useful history must be able to answer specific questions:

1. Which tenant, merchant account, environment, and transaction does this dispute belong to?
2. Which staff member prepared, approved, and requested submission of the case file? Which service actually issued the command?
3. Which evidence snapshot did the approver inspect, and did the submitted content match that exact snapshot?
4. What deadline did the system know at decision time? Did the source later modify the deadline?
5. On timeout, did the system retain an unknown state or assume failure and resend?
6. From which sources were the final case outcome and monetary impacts recorded, and were any double-counted?
7. If an adjustment occurred, who authorized it and which original event did the adjustment reference?

Answerability does not come from logging as much as possible. It comes from an event model with sufficient information, accurate linkage, and protection against unauthorized modification.

## 2. Distinguishing Ledgers and Information Sources

| Component | Purpose | Must Not Be Used in Place Of |
|---|---|---|
| Operational logs | Diagnosing errors, latency, and process behavior | Complete business decision history |
| Source message inbox | Recording received events, integration scope, and processing outcomes | Proof that every message was accurate or applied |
| Business audit | Reconstructing actions, decisions, versions, and grounds | A monetary ledger with its own accounting rules |
| Read projection or timeline | Helping users query current status and progression | A source of truth editable at will to alter history |
| Financial ledger | Recording monetary effects per source transactions and chosen rules | Conclusions inferred from every case state change |
| Evidence store | Retaining artifacts, snapshots, and related receipts | Auditing who selected, approved, and submitted them |

For example, a log line `submit completed in 250ms` does not show whether the provider merely accepted an upload or received the formal response. The audit must distinguish those two actions and link the exact operation.

A `CASE_CLOSED` record also does not automatically prove funds were credited. Case outcome and financial movement may be two distinct events. Each ledger must preserve its own semantics and connect via identifiers rather than summing or inferring by display name.

## 3. Threat Model for Audit History

| Scenario | Logic Flaw | Consequence |
|---|---|---|
| Modifying or deleting old events | Audit is an ordinary CRUD table | Conceals bypassed approvals or altered submitted content |
| Writing audit post-commit via separate command | No consistency boundary | State changes while history is missing |
| Writing audit then rolling back business work | Fails to distinguish received, attempted, and succeeded | History claims action succeeded despite no change |
| Redelivered callback | Lacks source identity and business-effect tracking | Double state transition, double alert, or double ledger entry |
| Same event ID at another merchant | Assumes globally unique IDs | Drops valid events or merges onto wrong case |
| Using source timestamps to reorder everything | Mixes occurrence time with system knowledge time | Loses track of what data the system decided upon |
| Replaying to rebuild timeline | Replay also dispatches commands to provider | Resubmits files or reapplies monetary effects |
| Tweaking counters to match dashboard | Projection treated as source of truth | Masks discrepancies and breaks reconciliation |
| Exporting history by case ID alone | Skips tenant and merchant permission checks | Leaks payment, personnel, and evidence data |
| Receiving same event ID with different body | Skips assuming it is a duplicate | Fails to detect conflicting source data |
| Bulk updating actor or snapshot references | Audit references mutable data without versions | Displayed history differs from original decision |
| Dumping full payloads into logs | No data minimization or access control | Investigation trail becomes a secret-leakage source |

Audit history does not prevent every bad action on its own. It helps enforce constraints beforehand, detect discrepancies afterward, and supply evidence for investigation. Business permissions must still be enforced where commands execute.

## 4. Audit History Invariants

### 4.1. Identity and Scope

1. Every event binds to the exact internal case along with provider, provider account, and environment scope.
2. The actor is distinguished from the principal the actor represents and the executing service.
3. Events reference only snapshots, approvals, operations, and transactions validly related to the case.
4. Reading, exporting, and adjusting history each have separate permissions; order-view permission does not automatically grant full audit read access.

### 4.2. Integrity and Semantics

1. Recorded events must not have their content edited through ordinary business flows. Corrections are represented by new events referencing old records.
2. Every business change requiring audit links to the exact before and after versions or an equivalent basis.
3. Requested, dispatched, accepted, and outcome-finalized actions must be distinguished.
4. Evidence is a versioned reference paired with a content identifier, not merely a URL whose bytes can change.
5. Source events are kept separate from the application's processing conclusions; a valid message does not automatically prove every field inside mapped correctly.

### 4.3. Concurrency and Side Effects

1. For local changes, audit and business state commit together or roll back together.
2. A single source event or logical outcome must not trigger duplicate business effects merely because it is delivered multiple times.
3. Stream write order is deterministic; source chronological order is stored separately so known history is not rewritten.
4. Replaying to build read models must not dispatch outbound commands or re-book money.
5. Gaps, unapplied events, and unreconciled data must remain visible rather than being hidden behind fake success states.

These invariants must drive transaction design, unique keys, authorization, and testing. A boolean field `auditEnabled = true` does not guarantee they are satisfied.

## 5. Model of an Audit Event Sufficient to Reconstruct Decisions

An event may be structured as follows:

```json
{
  "eventId": "audit-event-example",
  "schemaVersion": 1,
  "tenantId": "tenant-T",
  "caseId": "case-example",
  "caseSequence": 12,
  "eventType": "EVIDENCE_SUBMISSION_REQUESTED",
  "providerScope": {
    "providerId": "provider-example",
    "providerAccountId": "merchant-account-example",
    "environment": "LIVE"
  },
  "actor": {
    "subjectId": "operator-example",
    "subjectType": "USER",
    "actingForSubjectId": "merchant-example"
  },
  "operationId": "submission-operation-example",
  "causedByEventId": "approval-event-example",
  "correlationId": "correlation-example",
  "recordedAt": "2026-11-22T03:00:00Z",
  "caseVersionBefore": 7,
  "caseVersionAfter": 8,
  "snapshotId": "snapshot-v3",
  "snapshotDigest": "digest-example",
  "approvalId": "approval-example",
  "policyVersion": "policy-v2",
  "decisionCode": "APPROVED_SNAPSHOT_AND_OPEN_RESPONSE_ROUND"
}
```

Example values only illustrate structure. Events that do not change the case version need not fabricate a change just to fill fields; they can use schemas tailored to their `eventType`.

### 5.1. Identifiers with Distinct Responsibilities

- `eventId`: internal audit record identifier.
- `sourceEventId`: external message identifier within the defined integration scope.
- `operationId`: business operation identifier stable across retries.
- `caseSequence`: write order within the case's stream.
- `correlationId`: groups steps of a flow for tracing.
- `causedByEventId`: indicates causal relationships when clear grounds exist.

Do not use a single `requestId` in place of every identifier. One operation can span multiple HTTP requests, while one request can emit multiple events with different roles.

### 5.2. Actors Must Not Come from Caller-Declared Data

Actors come from authenticated context or verified integration identities. For background jobs, record both the executing service and the original command it carries out; do not spoof the worker's run as a user directly calling at execution time.

When delegation or support operations on behalf of a merchant occur, record the representation relationship alongside its authorization basis. Current display names can change; historical identifiers must still identify principals without relying solely on mutable labels.

## 6. Time and Ordering: Learning Late Is Not Occurring Late

At minimum, distinguish:

| Field | Question Answered |
|---|---|
| `sourceOccurredAt` | When did the source report the event occurred? |
| `sourceSentAt` | If available, when did the source indicate it sent the message? |
| `receivedAt` | When did the system receive the message? |
| `recordedAt` | When was the audit event recorded? |
| `effectiveAt` | By which rule does the decision or adjustment take effect? |
| `caseSequence` | At what position in the stream was the event written? |

Source-reported timestamps are not equally trustworthy across all sources. Store verification status and do not accept client-sent timestamps as proof of completion before a deadline.

Example progression sequence:

| Sequence | System Recorded | Meaning |
|---|---|---|
| 1 | Received dispute-opened notification | Preserves source and initial context |
| 2 | Approved snapshot v3 | Shows exact content the approver reviewed |
| 3 | Accepted submission command | Creates operation and reserves submission turn |
| 4 | Submission timed out | External outcome unknown |
| 5 | Received late acceptance callback | Provider reports acceptance timestamp earlier than callback arrival |
| 6 | Applied reconciliation result | Operation confirmed accepted; no new command issued |

Do not reorder sequence 5 ahead of sequence 4 and erase the record of having been `UNKNOWN`. A secondary source timeline may be displayed, but history must preserve what the system knew at decision time.

`caseSequence` orders events within a single stream and does not establish total ordering across all cases or independent systems. If a decision spans multiple objects, record necessary versions and relationships rather than inferring order from nearby timestamps.
