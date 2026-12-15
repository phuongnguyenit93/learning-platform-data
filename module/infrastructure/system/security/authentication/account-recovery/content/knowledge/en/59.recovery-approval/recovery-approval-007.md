# Approval decision audit — Auditing recovery approval decisions

## 1. What trace must a recovery decision leave behind?

When an administrator approves account recovery, the system may allow a user to reset a password, re-enroll MFA, or register a new passkey after losing authentication methods. That decision directly impacts account access. If a dispute or signs of account takeover emerge later, a single log line reading "recovery succeeded" is not enough to establish what happened.

**Approval decision audit** is recording and protecting the trace of approval decisions so you can explain who decided, what they decided, on what grounds, under what conditions, and how that decision was used.

For `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the trail must connect identity verification, risk evaluation, approval, one-time recovery capability issuance, and session controls. The objective is reconstructing the security decision chain while avoiding turning logs into a storage bin for passwords, tokens, or unnecessary copies of identity documents.

### Opening example

Someone reports losing an MFA device. Two administrators approve the request, the system issues MFA re-enrollment capability, and the real user reports they never submitted that request. Investigators must distinguish:

- Who opened the request, and how was that person authenticated?
- Did both administrators approve the same request version or two different versions?
- Which evidence set did they inspect, and which policy applied?
- Did the actual granted capability match the approved scope?
- When was the capability consumed once, and how were old sessions handled?

If steps share only a single `approved = true` flag, most of the questions above have no reliable answer.

## 2. Distinguish decisions, issued capabilities, and execution outcomes

A recovery flow contains multiple distinct security events:

| Object | Meaning | Must not be inferred directly |
|---|---|---|
| Evidence verification result | A method verified a specific attribute | The entire request has been approved |
| Reviewer decision | An authorized actor approved or rejected a scope | Recovery capability was successfully issued |
| Aggregated approval result | Set of decisions satisfies current policy | The user has completed recovery |
| Issued recovery capability | A restricted, time-bounded capability exists | The capability has been used |
| Consumed recovery capability | An operation used that capability | All session control operations finished |
| Session handling outcome | An action on sessions or credentials ran | The initial requester is guaranteed to be the legitimate owner |

Logs must record the exact event type. Never log `RECOVERY_COMPLETED` right when an administrator clicks approve, because factor re-enrollment may not have happened yet or may fail.

Similarly, a rejected decision, a request needing more evidence, and a technical failure while saving a decision are distinct outcomes. Collapsing all of them into `FAILED` leaves investigators unable to tell whether the system actively blocked the action or simply failed to process it.

## 3. Questions a decision record must answer

A useful record should answer the following groups of questions:

| Group | Questions to explain |
|---|---|
| Principals | Who submitted the request? Which account is affected? Who approved? Which service recorded it? |
| Scope | Which action was proposed? Which action was actually permitted? |
| Grounds | Which evidence set, verification outcomes, and risk evaluation were used? |
| Policy | Which policy version applied? Which mandatory conditions were satisfied? |
| Time | When did the decision occur? Until when is it valid? When was the event stored or received? |
| Consistency | Which request version does the decision bind to? Did anything change afterward? |
| Usage | Which capability did the decision issue? Was it used, expired, or revoked? |
| Limitations | Which data was omitted, expired past retention, or could not be verified? |

Not every answer needs to sit in a single table or single event. Linked records work well as long as identifiers are stable, access permissions are clear, and relationships can be reconstructed when needed.

## 4. Decision record model

An illustrative model:

```text
decisionId
tenantId
accountId
recoveryRequestId
requestVersion
requestedAction
requestedActionDigest
decisionOutcome
approvedScope
reasonCodes
reviewerId
reviewerAuthorityReference
authenticationContextReference
evidenceSetId
evidenceSetVersion
riskAssessmentId
policyId
policyVersion
decidedAt
usableUntil
supersedesDecisionId
recordedByService
recordedAt
```

### Requester differs from reviewer

`accountId` identifies the affected account. The requester, organizational representative, reviewer, and service account recording the event may all be different principals. Never use one `userId` field for all of these roles.

`recordedByService` indicates which component persisted the decision; it does not replace `reviewerId`. If the backend logs "acted by recovery-service" for every vote, the trace cannot identify who actually made the decision.

### Binding decision content

`requestVersion` and `requestedActionDigest` help detect applying an approval to a modified request. Define clearly the canonicalized data used to compute the digest, including privilege-affecting fields such as target account, action type, and delivery destination if that destination is part of approved content.

A digest does not replace the action record or access-control checks. Without preserving canonicalization rules and required reference data per retention policy, a bare hash string cannot explain what the reviewer actually accepted.

### Authority references and authentication context

`reviewerAuthorityReference` can point to a role-check outcome or an appropriate privilege snapshot at decision time. Looking solely at current roles is insufficient to know whether the person held authority when they approved.

`authenticationContextReference` records the outcome of the reviewer's authentication flow—such as completing policy-required step-up authentication. Never log cookies, access tokens, or MFA codes to prove it.

## 5. Structured event example

The example below uses dummy data and describes only one reviewer approving a scope. It does not assert that quorum was met or that capability was issued.

```json
{
  "schemaVersion": 1,
  "eventId": "evt-demo-501",
  "eventType": "RECOVERY_APPROVAL_DECISION_RECORDED",
  "tenantId": "tenant-demo-12",
  "aggregateId": "recovery-demo-742",
  "aggregateSequence": 8,
  "decisionId": "decision-demo-19",
  "requestVersion": 3,
  "subjectAccountId": "account-demo-742",
  "actor": {
    "type": "ADMINISTRATOR",
    "id": "admin-demo-27",
    "authorityReference": "authority-check-demo-91"
  },
  "action": "ALLOW_MFA_REENROLLMENT",
  "outcome": "APPROVED_FOR_SCOPE",
  "approvedScope": ["MFA_REENROLLMENT"],
  "reasonCodes": ["REQUIRED_EVIDENCE_ACCEPTED"],
  "evidenceSetReference": {
    "id": "evidence-set-demo-66",
    "version": 2
  },
  "riskAssessmentId": "risk-demo-54",
  "policyReference": {
    "id": "administrative-recovery",
    "version": "demo-v4"
  },
  "decidedAt": "2026-11-24T03:20:00Z",
  "usableUntil": "2026-11-24T03:35:00Z",
  "recordedAt": "2026-11-24T03:20:01Z",
  "recordedByService": "account-recovery",
  "correlationId": "correlation-demo-33"
}
```

Production systems must explicitly define the semantics and rules for each field rather than copying illustrative IDs or expirations as deployment configuration.

`schemaVersion` tells event consumers how to interpret the structure. `eventId` uniquely identifies a single event; `decisionId` identifies the decision; `correlationId` links the processing journey. These three values serve different purposes and should not be collapsed into one.

`aggregateSequence` represents ordering within one request when the system maintains per-request sequence numbering. It is not a global sequence number across all decisions in the system.

## 6. Recording clear reasons without leaking secrets

A decision recording only `APPROVED` or `REJECTED` is rarely explainable. Use stable, meaningful reason codes paired with appropriate internal descriptions.

Example reason codes:

```text
REQUIRED_EVIDENCE_ACCEPTED
MANDATORY_EVIDENCE_MISSING
EVIDENCE_OUTDATED
MATERIAL_CONFLICT_UNRESOLVED
REVIEWER_NOT_AUTHORIZED
REQUEST_VERSION_CHANGED
ACTION_SCOPE_NOT_ALLOWED
SECURITY_REVIEW_REQUIRED
```

This list is illustrative, not a mandatory set of codes for every service. Code meanings must be versioned so old reports are not misinterpreted under changed definitions.

If a decision has multiple reasons, store the set of codes and pick a primary reason by explicit rule. Never drop a security alert merely because another condition was evaluated first.

Free-form notes can add context, but should not contain identity document details, OTPs, recovery codes, or unnecessary private content. Never use notes as a substitute for the structured evidence record.

External notices and internal audit reasons do not have to match verbatim. Users can receive instructions for additional verification while internal logs record exactly which condition failed. Separating them supports users without revealing abuse-detection details to unverified callers.

## 7. Preventing divergence between decisions and audit trails

A dangerous flaw is persisting approval success first and only then shipping a log line to another service. If the application stops between the two steps, privilege is approved while the audit trail is missing.

Within a shared database model, write in a single transaction:

1. Verify request version, reviewer authority, and current conditions.
2. Insert the decision record with a stable identifier.
3. Update related state using concurrency control.
4. Insert an outbox record describing the decision event.
5. Commit, and only then relay the event from the outbox to the centralized audit store.

```text
Receive approval command
    → verify permissions and context
    → transaction: decision + state change + outbox
    → commit
    → relay forwards event
    → audit store ingests with deduplication
```

A local transaction binds data within that database only. It does not automatically create a transaction across external services. If decisions and recovery capabilities live in independent systems, design protocols and intermediate states for disconnects, retries, and indeterminate outcomes.

### When persistence fails

If the decision record and minimum required trail cannot be persisted durably, the system must not grant a new approval that it cannot explain. Return a technical error or hold the request pending per defined workflow.

The centralized audit store being temporarily unavailable differs from a local transaction failure. If the event already sits durably in the outbox, the relay can retry later; monitor backlogs and operational bounds. Never equate "not yet visible on the dashboard" with "decision was not recorded."

If the client disconnects after the transaction may have committed, do not assume rollback merely because no response arrived. Look up the existing operation or decision using an idempotency key bound to caller and request content before attempting to create a new decision.

Attempts blocked before gaining access to the request also belong in an appropriate security event stream. Never create a successful approval record to represent an unauthorized call.

## 8. Retries, duplicate delivery, and event ordering

An event pipeline may deliver the same event multiple times. The audit store should deduplicate by `eventId` or a well-defined event key rather than recording a new "approval" every time the relay retries.

Distinguish the cases:

| Case | Interpretation |
|---|---|
| Same `eventId`, same content | Redelivery of the same event |
| Same `eventId`, different content | Inconsistency requiring investigation; never silently overwrite |
| Two different decisions on the same request | Two distinct business actions; keep both |
| Retry of an already-succeeded operation | Return recorded state; create no extra decision |
| Same idempotency key, different action | Content conflict; reject per contract |

Never use timestamps as deduplication keys. Two people may approve within the same time unit, while a single event may be redelivered at different times.

Events may arrive at the central store out of order. Use relational IDs, versions, and per-request sequence numbers where available to reconstruct ordering. Never sort purely by receipt time and conclude that a capability was used before it was issued.

## 9. Timestamps and policy versions

A trail typically needs to distinguish:

- `decidedAt`: when the decision was established under backend semantics.
- `recordedAt`: when the record was saved at the source.
- `receivedAt`: when the central store received the event.
- `usableUntil`: deadline for using the decision, if applicable.
- Revocation, issuance, and consumption timestamps: separate lifecycle events.

Store timestamps as absolute instants and render them in the operator's time zone. The browser clock is never the source of decision time. Standardize time sources and timestamp semantics across components.

A batch job may record an expired state later than the actual deadline. In that case, the record must keep the original deadline and the job's detection timestamp; never rewrite history as if validity ended only when the job ran.

To explain the policy applied, storing only a name like `default-policy` is usually insufficient. Store a stable version and retain access to relevant policy content or configuration per retention rules. A policy digest aids comparison only if reference data remains available; it does not describe evaluated conditions by itself.

When reproducing a historical decision, use the dataset and policy version from that point in time to explain history. Evaluating current policy on current data can be a helpful supplemental analysis, but must never be presented as proof that the old decision evaluated new rules.

If data was purged under retention policy, state the reconstruction limits clearly. Never claim full reconstruction based solely on an outcome code and inaccessible references.

## 10. Multiple approvers and condition aggregation

When policy requires two approvers, store each individual decision with reviewer identity, case version, and decision expiration. Then store the aggregation result referencing the exact decisions used to satisfy policy.

Example:

```text
decision-A: admin-A, requestVersion=3, APPROVED_FOR_SCOPE
decision-B: admin-B, requestVersion=3, APPROVED_FOR_SCOPE
approval-set-C: uses [decision-A, decision-B], policy=demo-v4
grant-D: issued from approval-set-C, scope=MFA_REENROLLMENT
```

The aggregation record should show that separation-of-duties conditions were verified rather than storing only `approvalCount = 2`. One person submitting twice must never count as two independent approvers.

If a vote expired, was revoked, or belongs to a different request version, the trail must show why it was excluded from the active approval set. Keeping old vote history does not imply those votes remain valid.

Meeting approver headcount also does not prove the evidence set was valid. Logs show accountability and what reviewers inspected; evidence adequacy remains governed by the review workflow.

## 11. Revocation, corrections, and history integrity

Never mutate an old decision record in place from `APPROVED` to `REJECTED` and erase prior traces. Doing so destroys the ability to tell which decision originally authorized a granted capability.

Instead, append a new event or record representing revocation, supersession, or correction, referencing the prior decision and stating actor, reason, and timestamp. A new decision does not make the prior decision cease to have occurred.

```text
decision-19: approve MFA re-enrollment
revocation-20: revoke decision-19 because evidence is no longer accepted
grant-revocation-21: invalidate recovery capability issued from decision-19
```

Three records describe three related events. Revoking a decision does not prove the derived capability was invalidated; record the result of that invalidation separately.

To reduce the risk of tampering with history, combine append-only permissions, separation of administrative roles, replicas in independent security zones, and tamper-detection mechanisms. Evaluate these measures against the real threat model.

Hash chains or signatures can help detect alterations when designed with proper key management. They do not prevent truncating the tail of history or rewriting the entire chain if an attacker controls both the source and reference anchor. Independent verification anchors or off-site replicas are needed to detect such scenarios.

Integrity also does not prove original content was truthful. An approver can record an inaccurate rationale into an immutable store; source controls and decision-maker accountability remain essential.

## 12. Data minimization and access control

Recovery logs can reveal which accounts are in trouble, which factors were lost, who holds approval power, and how incidents are handled. Even without tokens, they remain sensitive data requiring protection.

Practical principles:

- Record necessary identifiers and references; avoid repeating emails, phone numbers, and document details.
- Never store passwords, OTPs, recovery codes, passkey private keys, cookies, or raw recovery tokens.
- Never assume hashing a short secret makes it safe to log; if the secret is not needed in logs, omit it.
- Separate permission to view decisions from permission to read raw evidence, as not everyone reviewing reports needs sensitive documents.
- Log audit access and exports according to sensitivity.
- Define separate retention periods for events, decisions, verification results, and source documents.

If surrogate identifiers are used to reduce direct personal data, protect mapping tables and consider cross-system linkability. Opaque identifiers do not automatically make data anonymous.

Append-only policies for protecting history do not mean keeping all data forever. Archival, deletion, or access restriction at end of retention must be controlled while never silently interpreting purged data as "no event ever occurred."

## 13. Reconstructing a recovery chain from logs

Suppose a user disputes an MFA change. A review can follow the linkage chain below:

```text
recoveryRequestId
    → request versions
    → referenced evidence sets and verification outcomes
    → each decisionId
    → accepted approval set
    → recoveryGrantId
    → capability-consumption operation
    → authentication factor change
    → session handling outcomes and security notifications
```

At each link, check whether account and tenant IDs are consistent, versions match, and actual actions stayed within permitted scope. Never infer that two records are related solely because their timestamps are close.

Illustrative sequence:

| Timestamp | Event | Question to verify |
|---|---|---|
| 10:00 | Create request version 1 | Who submitted, and what action was proposed? |
| 10:08 | Add evidence, create version 2 | Which version do verification results bind to? |
| 10:12 | Reviewer A approves | Held authority and matched scope? |
| 10:16 | Reviewer B approves | Same version and sufficiently independent? |
| 10:17 | Issue MFA re-enrollment capability | References exact valid decision set? |
| 10:19 | Capability consumed | Exactly one operation and matching action? |
| 10:20 | Handle old sessions | Which outcomes succeeded, and which are still pending? |

If an event is missing from the central store, cross-check the source decision store, operation store, and outbox state within authorized scope before concluding the operation never happened. Absence in an asynchronously lagging store is not proof an action never occurred.

Historical analysis must be read-only or side-effect-free simulation. Never replay capability issuance, MFA enrollment, or session revocation endpoints merely to "reproduce" an old decision.

## 14. Monitoring trail quality and detecting anomalies

Useful operational metrics include:

- Decisions missing policy, evidence, or reviewer identity references.
- Recovery capabilities lacking a valid source decision set.
- Decisions used out of scope, after revocation, or on a different request version.
- Retry counts and duplicate events, especially same ID with differing payloads.
- Event delivery lag, outbox backlog size, and ingestion failures.
- Unusual concentration of approvals by reviewer, tenant, or action type.

A high approval rate or short review duration does not prove misconduct by itself. Metrics are signals for contextual investigation, not automatic verdicts about users or staff.

Do not optimize workflows solely for approval speed or approval rate. If operational targets push reviewers to skip reason codes, evidence versions, or mandatory checks, a numerically complete trail can still reflect an unsafe process.

## 15. Design scenarios requiring clarity

The table below describes intended behavior to clarify the mechanisms, not results of executed system tests:

| Scenario | Required behavior |
|---|---|
| Decision-persistence transaction fails | Do not report approval success or issue capability from an unsaved decision |
| Commit succeeds but response is lost | Look up operation by retry key; create no extra vote |
| Event relay redelivers | Destination recognizes same event and does not duplicate business actions |
| Same `eventId` with different payload | Record inconsistency and investigate; never auto-overwrite |
| Two reviewers on two request versions | Do not treat as a valid approval set for the current version |
| Admin changes roles after approving | Retain data proving authority at decision time and re-check validity per policy on use |
| Decision revoked after capability issued | Preserve history; track revocation of derived capability separately |
| Events arrive out of order | Reconstruct via relational IDs and versions, not receipt time alone |
| Source documents passed retention | State remaining data and explanation limits clearly |
| Token or OTP appears in logs | Handle as sensitive-data incident and fix logging paths properly |

Core mistakes to avoid include storing only the final outcome, confusing the affected account with the reviewer, inferring historical state from current state, and treating log integrity as proof that the original decision was necessarily right.

A solid approval audit trail connects grounds, authority, policy, scope, and capability usage outcomes. It explains password, MFA, and passkey recovery actions without turning logs into a secret store, and enables spotting where a workflow was altered, bypassed, or misexecuted.
