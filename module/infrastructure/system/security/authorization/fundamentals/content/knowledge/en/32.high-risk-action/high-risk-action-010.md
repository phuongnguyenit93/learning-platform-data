# Audit high-risk action — Auditing High-Risk Actions

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization answers: which **subject** may perform which **action** on which **resource**, in which **context**. RBAC, ABAC, object-level permissions, tenant-level permissions, and server-side checks prevent unauthorized access. However, for **high-risk actions**, an organization must also answer post-incident questions: **who attempted it, who permitted or denied it, what evidence was used, what actually changed in the system, who approved it, and are there signs of abuse?**

The **Audit high-risk action** lesson in the **High-risk action** chapter teaches how to design an **audit trail** for operations such as granting owner/admin roles, changing payout accounts, exporting sensitive data, creating privileged API keys, disabling MFA, transferring ownership, modifying authorization policies, or deleting tenants. The focus is not merely writing log lines, but creating an **integrity-protected, reconcilable, investigation-ready chain of evidence** from initial request through business commit and downstream impacts.

Running example: in tenant `org_a`, Bob holds permission to propose changing the payout account, Alice is the independent approver, and a worker applies the change once conditions are met. A request returning `200` does not prove funds switched to the new account; a PDP returning `Permit` does not prove the operation committed; a `PayoutChanged` event appearing in a broker is also insufficient if published prior to the transaction or spoofed. **Audits must distinguish and accurately link these events.**

> **Core principle:** Auditing high-risk actions must record **attempts, authentication/reauthentication, authorization decisions, approvals/SoD, enforcement, and business outcomes** as **distinct** events sharing a reliable correlation chain. Record `COMMITTED` only when the change actually committed; never allow the subject performing the action to arbitrarily edit or delete related evidence.

The TypeScript, JSON, and SQL examples below are **architectural illustrations**, not a complete production audit system. Thresholds, status codes, retention policies, and alert durations are given as examples; real products need policies tailored to data sensitivity, operational needs, and applicable regulations.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **application logs**, **security audit events**, **business events**, and **telemetry/traces**.
2. Design audit records capturing **originating actor, executing workload, tenant, action, resource, context, and decision evidence**.
3. Accurately separate **attempts**, **Permit/Deny/Indeterminate**, **re-authentication**, **approvals**, **commits**, **rollbacks**, **external side effects**, and **reconciliation**.
4. Use transactions/outbox/inbox to prevent "false success" events, handling retries, duplicates, out-of-order delivery, and async workers.
5. Restrict audit edit/delete permissions, control integrity, defend against log injection, and understand the **limitations** of hash chains, WORM, and append-only storage.
6. Enforce permissions for reading/querying/exporting audits by tenant, field, investigative purpose, and segregation of duties.
7. Minimize PII, secrets, and financial data; design appropriate retention, masking, and access controls.
8. Build dashboards, alerts, runbooks, and tests proving audit events match business state.

## 2. Why do high-risk actions need dedicated auditing?

Reading public news and **granting tenant admin privileges** do not carry the same risk. Losses from high-risk actions can include:

- **Privilege escalation:** an actor grants owner/admin to an inappropriate account.
- **Financial changes:** updating payouts/beneficiaries or payment configurations.
- **Mass data leakage:** exporting thousands of records or downloading full customer datasets.
- **Data destruction:** deleting a tenant, deleting backups, or altering retention.
- **Weakening protections:** disabling MFA, changing recovery methods, or creating privileged API keys.
- **Evidence destruction:** deleting audit trails or altering policies to permit self-deleting logs.
- **Operational privilege abuse:** service accounts/break-glass access exceeding job scope.

Auditing serves three complementary purposes:

1. **Accountability:** identifying actors and approvers with trustworthy evidence.
2. **Detective control:** spotting anomalies, querying, alerting, and investigating.
3. **Reconciliation:** cross-checking decisions and events against actual changes in DBs, queues, payment providers, or object storage.

**Auditing does not replace authorization.** Logging after wrongly permitting an action does not make the action valid; logging `Deny` while the transaction still commits is an enforcement bug.

## 3. Four commonly confused data streams

| Type | Purpose | Example | Sufficient to conclude a high-risk action committed? |
| --- | --- | --- | --- |
| **Application log** | Code diagnostics, performance, exceptions | `Handled POST /payout` | No |
| **Security audit event** | Evidence of subject, permissions, controls, and outcomes | `PAYOUT_CHANGE_AUTHZ_DENIED` | No, if decision only |
| **Business event** | Describes a committed business mutation | `PayoutChangeApproved` | Only if provenance and commit source are verified |
| **Distributed trace** | Links spans/requests/services via trace ID | `traceId=t_91` | No; aids tracing only |

**Never treat HTTP status codes as audit outcomes:** `202 Accepted` may mean only enqueued. `200` may be a preview or creating a pending-review request. `403` may appear **after** a service executed an unintended side effect if enforcement was misplaced. Audits must obtain business outcomes from **authoritative sources**, never inferred from responses.

## 4. Running business example: two-person payout change

Illustrative policy:

```text
Tenant: org_a
Resource: payout_config_a (version 42, status=active)

Bob:
  role=billing_admin@org_a
  can propose payout change
  must reauthenticate before proposal

Alice:
  role=payout_reviewer@org_a
  can approve pending change
  Alice != requester Bob

Billing worker:
  service capability=apply-approved-payout-change
  can execute only approved, scoped commands
```

Steps:

1. Bob submits a proposal replacing account X with Y.
2. Server authenticates Bob and loads the real resource/tenant.
3. PDP determines whether Bob may **propose** the change.
4. Bob completes reauthentication at sufficient assurance, bound to **canonical intent Y**.
5. System records a proposal in `pending_review` state without changing live payout immediately.
6. Alice opens the proposal, receives separate authorization, passes SoD checks, and approves.
7. Worker verifies approved command/provenance, current authority/tenant/state, and commits the change.
8. Outbox emits events post-commit; notifications and reports are reconciled.

**Audit proposal, approval, and apply separately**, rather than collapsing them into a single `PayoutChanged` event. Proposing actor, approving actor, and executing workload are **three distinct roles**.

## 5. Three minimum questions for every piece of evidence

Every critical audit event should help answer:

- **Who / on behalf of whom?** Which principal requested, which effective human, which workload called/executed, and which delegation?
- **What / where?** Normalized action, real tenant, resource type/id/version, target change, classification, and scope?
- **Why / how did it end?** Which policy/decision, which MFA/SoD/approval evidence, what actual outcome, and which transaction/outbox?

Example line:

```text
actor=user_bob
action=billing:propose-payout-change
tenant=org_a
resource=payout_config_a
reauth=verified (assurance=phishing-resistant-uv)
policy=billing-policy-v8, decision=Permit
outcome=PENDING_REVIEW_CREATED
proposal=proposal_71, intentDigest=hash_Y
```

Another event:

```text
actor=user_alice
action=billing:approve-payout-change
tenant=org_a
resource=proposal_71
SoD=PASS (requester=user_bob != approver=user_alice)
policy=billing-policy-v8, decision=Permit
outcome=APPROVAL_COMMITTED
```

And the final event:

```text
actor=service:billing-worker, onBehalfOf=approved-workflow
action=billing:apply-payout-change
tenant=org_a
resource=payout_config_a
sourceProposal=proposal_71
outcome=BUSINESS_COMMITTED, resourceVersion 42 -> 43
```

Logging only `actor=system` erases the initiator and approver. Forcing `actor=Bob` conceals which service actually executed.

## 6. State machine for auditing high-risk actions

A simple state model for **one change request**:

```mermaid
stateDiagram-v2
  [*] --> Requested: Client intent
  Requested --> Rejected: Validation/authn/authz denied
  Requested --> Challenged: Reauth required
  Challenged --> Rejected: Invalid or expired reauth
  Challenged --> PendingReview: Reauth + proposal commit
  PendingReview --> Rejected: Reviewer denies / expires
  PendingReview --> Approved: Reviewer + SoD permit
  Approved --> Executing: Worker accepted command
  Executing --> Committed: DB commit + outbox
  Executing --> Failed: State/authority conflict
  Committed --> Reconciled: Provider/projection confirmed
  Failed --> Reconciled: Investigation/compensation resolution
  Rejected --> [*]
  Reconciled --> [*]
```

**Business state machines and audit events are related but distinct.** A rejected request still produces an attempt audit. One transition may emit multiple audit events (decision, approval, transaction); an external callback may arrive late or duplicated. Audit events must describe **observed or committed states**, never embellishing workflows with anticipated labels.

## 7. Distinguishing Attempt, Decision, Enforcement, and Outcome

| Event type | When recorded? | Example | What can be concluded? |
| --- | --- | --- | --- |
| **REQUEST_ATTEMPT** | When server receives a request identifiable enough to name an action | Bob tries changing payout | A request/attempt was received |
| **AUTHENTICATION/REAUTH_RESULT** | When server verifies authenticator/session | WebAuthn UV PASS/FAIL | Fresh authentication evidence exists / does not exist |
| **AUTHORIZATION_DECISION** | When PDP finishes evaluating | `Permit`, `Deny`, `Indeterminate` | Permission conditions at a specific snapshot |
| **ENFORCEMENT_OUTCOME** | When PEP enforces or blocks | `BLOCKED_BEFORE_SIDE_EFFECT` | PEP actually blocked or passed to the next layer |
| **APPROVAL_OUTCOME** | When independent approval commits | `APPROVED` | Valid approval exists per workflow |
| **BUSINESS_OUTCOME** | When business transaction commits/rolls back | `COMMITTED`, `ROLLED_BACK` | Business outcome within that boundary |
| **DOWNSTREAM_OUTCOME** | When provider/worker/notification confirms | `PAYMENT_PROVIDER_ACCEPTED` | Effect outside DB transaction |
| **RECONCILIATION_RESULT** | When reconciling authoritative sources | `MATCHED`, `MISMATCH` | Discrepancies needing investigation exist / do not exist |

### Three cases that must never be conflated

**Case 1:** PDP returns `Deny`, PEP runs no mutation. Audit: decision `Deny` and enforcement `BLOCKED`. **Do not** record business `COMMITTED`.

**Case 2:** PDP returns `Permit` yet SQL `UPDATE ... WHERE version=42` affects 0 rows. Audit: decision `Permit`, outcome `CONFLICT_NOT_COMMITTED`. **Do not** log payout changed.

**Case 3:** DB transaction commits, yet downstream payment provider times out. Audit: `BUSINESS_COMMITTED` in DB, `PROVIDER_RESULT_UNKNOWN` or retry pending per contract; log `PROVIDER_CONFIRMED` only with evidence. Never assume "timeout = never happened," since the provider may have received the request.

## 8. Subject–Action–Resource–Context in audit schemas

An audit record must capture enough data to correlate with the applied decision:

| Attribute | Example | Meaning and bindings |
| --- | --- | --- |
| `actor.principalId` | `user_bob` | Authenticated principal, never from request body |
| `actor.effectiveHumanId` | `human_bob` | Useful for SoD across multiple accounts/delegations |
| `actor.sessionRef` | keyed session reference | Never log cookies/tokens |
| `actor.workloadId` | `billing-api` or `billing-worker` | Executing service; workload identity must be verified |
| `actor.delegationRef` | `grant_218` | Reference to trusted delegation chain, if any |
| `action` | `billing:approve-payout-change` | Standardized vocabulary, never UI button labels |
| `resource.type/id` | `payout_config_a` | Real object scope from repository |
| `tenantId` | `org_a` | Verified tenant, never trust unverified headers alone |
| `request/correlation/causation` | `req_91`, `corr_2`, `cmd_7` | Connects requests and async events |
| `policy/evidence` | policy v8, membership rev 81 | Proves basis of decision |
| `risk/reauth` | risk tier, assurance class, proof ref | Whether protective obligations applied |
| `decision/effect` | Permit/Deny/Indeterminate | Separate from commit outcome |
| `business outcome` | pending review/committed/rolled back | From authoritative transaction |
| `timestamps` | received, evaluated, committed, emitted | Distinguishes milestones and reliability |
| `change summary` | hashed/masked before-after | Sufficient for investigation without leaking secrets |

### Never infer full authority from one Boolean

`isAdmin=true`, `reauthenticated=true`, `approved=true`, or `authorized=true` are **not evidence** if supplied by clients or untrusted producers. Audits must tie to verified **PDP decision IDs, issuers, policy versions, and source facts/revisions**.

## 9. Illustrative audit event JSON schema

```json
{
  "schemaVersion": 1,
  "auditEventId": "ae_9101",
  "eventType": "HIGH_RISK_BUSINESS_OUTCOME",
  "occurredAt": "2026-11-28T08:30:06Z",
  "recordedAt": "2026-11-28T08:30:07Z",
  "requestId": "req_910",
  "correlationId": "corr_123",
  "causationId": "cmd_42",
  "actor": {
    "principalId": "service:billing-worker",
    "effectiveHumanId": null,
    "workloadId": "billing-worker",
    "onBehalfOf": "proposal_71"
  },
  "originatingActorRef": "user_bob",
  "approverRef": "user_alice",
  "tenantId": "org_a",
  "action": "billing:apply-payout-change",
  "resource": {
    "type": "payout-configuration",
    "id": "payout_config_a",
    "versionBefore": 42,
    "versionAfter": 43
  },
  "authorization": {
    "decisionId": "dec_901",
    "effect": "Permit",
    "policyVersion": "billing-policy-v8",
    "membershipRevision": "org_a/81",
    "approvedWorkflowId": "proposal_71"
  },
  "reauth": {
    "proofReference": "reauth_889",
    "assuranceClass": "phishing-resistant-uv",
    "status": "VERIFIED_AT_PROPOSAL"
  },
  "change": {
    "fields": ["bankCode", "accountNumber", "beneficiaryName"],
    "newAccountFingerprint": "keyed-fingerprint-ref",
    "display": "Bank A / ****5678"
  },
  "transactionId": "tx_1001",
  "outboxEventId": "evt_202",
  "enforcementOutcome": "COMMITTED"
}
```

IDs, values, and fingerprints are mock data. `reauth.status=VERIFIED_AT_PROPOSAL` **does not mean the proof remained fresh when the worker executed**; events must distinguish stages. `authorization.decisionId` should link to the **decision specific to the apply action**; references to proposal/approval decisions can live in workflow history. Never use a `Permit` at proposal time to infer apply authority.

### When schemas evolve

Use `schemaVersion`, schema registries/contract validation, and compatibility plans. Consumers must never interpret a `null` new field as "verified" or an `unknown action` as admin. Old audit records must remain accurately interpretable under the version written at the time—never rewrite history to fit a new policy.

## 10. Originating actor, effective actor, and workload

Especially in microservices, an action may traverse:

```text
Human Bob
  -> browser/session user_bob
  -> billing-api workload
  -> approval workflow proposal_71
  -> human Alice approves
  -> billing-worker workload
  -> payout database
  -> notification service
```

Record at minimum:

- **Initiator / originating human:** who initiated the original intent.
- **Approver / reviewer:** who granted approval and whether independent of initiator.
- **Executor workload:** which service actually mutated the DB or called the provider.
- **Delegation/impersonation chain:** who granted delegation, scope, expiry, and issuer.
- **Effective human identity:** when one person holds multiple principals/aliases, preventing "self-approval via second account."

**Never let `actor=system` erase Bob/Alice's trail**, and never force `actor=Bob` to hide `billing-worker`. Audits of a service account hitting the DB directly must carry workload provenance from mTLS/cloud identity/token issuers, not merely a self-asserted `workloadId` in JSON.

## 11. Scoping audit permissions by tenant and resource

Audits must not record merely "which role the user held," but prove **that role applied to the real tenant and resource**.

Example:

```text
Bob: billing_admin@org_a
Lan: billing_admin@org_b
Payout configuration: payout_config_a@org_a

Lan sends request with:
  tenantId = org_a
  resourceId = payout_config_a
  isAdmin = true
```

Correct audit:

```json
{
  "eventType": "HIGH_RISK_AUTHORIZATION_DECISION",
  "actorId": "user_lan",
  "action": "billing:propose-payout-change",
  "verifiedResourceTenant": "org_a",
  "decisionEffect": "Deny",
  "reasonCode": "NO_MEMBERSHIP_OR_PERMISSION",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Never record `tenant=org_b` simply because Lan selected tenant B in the UI while the actual resource belongs to A. For resources that must not be disclosed, internal logs may keep scoped IDs; **public responses** should hide existence per contract, and audit viewers need dedicated permissions to inspect those events.

## 12. Reauthentication, step-up, and intent evidence

For sensitive operations, audits should reflect:

- Was reauthentication required by policy?
- Which method class was verified (e.g., phishing-resistant with user verification)?
- Which session, principal, and pending action did the assertion/challenge belong to?
- Was the evidence still fresh at the **decision milestone**?
- Which canonical intent digest did the user confirm?
- If the proof was invalid/replayed/expired, did the PEP block mutation?

Example audit omitting OTPs and raw WebAuthn assertions:

```json
{
  "eventType": "REAUTH_VERIFICATION",
  "requestId": "req_886",
  "actorId": "user_bob",
  "sessionReference": "keyed-ref_91",
  "pendingActionId": "proposal_draft_71",
  "authenticatorClass": "webauthn-uv",
  "assurance": "phishing-resistant-uv",
  "intentDigestRef": "intent_77",
  "outcome": "VERIFIED",
  "verifiedAt": "2026-11-28T08:30:00Z"
}
```

**Do not confuse `REAUTH_VERIFIED` with `AUTHORIZATION_PERMIT`.** An actor may pass reauthentication yet have their billing role revoked before commit. Moreover, reauth for payout X does not permit payout Y: audits must keep **intent references/digests** for reconciliation.

## 13. Separation of Duties (SoD) in high-risk action audits

A maker–checker workflow must record **two independent decisions** and reconcile real identities:

| Event | Actor | Invariant |
| --- | --- | --- |
| `PAYOUT_CHANGE_PROPOSED` | Bob | Bob permitted to propose, holds fresh reauth |
| `PAYOUT_CHANGE_REVIEWED` | Alice | Alice permitted to review in `org_a` |
| `SOD_CHECK` | Server | Bob's effective human differs from Alice |
| `PAYOUT_CHANGE_APPROVED` | Alice | Approval committed, not merely a UI click |
| `PAYOUT_CHANGE_APPLIED` | billing-worker | Command matches approved proposal/version |

If two differently named accounts belong to the same person, comparing `requesterUserId != approverUserId` **may be insufficient**. Where business rules mandate SoD, audits should reference **effective human identity or trusted delegation links**; service accounts and delegations need explicit rules to prevent self-approval via bots.

**Audits help detect SoD violations but do not replace prevention.** When SoD is mandatory, enforce it server-side/transactionally rather than merely running month-end reports.

## 14. Do not write secrets into audits

Audits typically have longer retention and broader read access than business DBs. Over-logging turns them into a **secondary secret database** that is hard to govern.

**Never log verbatim:**

- Passwords, OTPs, recovery codes, access tokens, cookies, private keys, raw WebAuthn assertions.
- Full bank account numbers or unnecessary payment details.
- Private email contents, private notes, attachment bytes, raw export files.
- Full request/response bodies, stack traces containing credentials, sensitive query parameters.
- Full policy inputs/ACLs if they expose HR rosters or confidential classifications.

**Selectively record:**

- Allowlisted names of changed fields.
- Authorized resource/tenant IDs and transaction references.
- Appropriately masked display values (if business-required) and sensitivity classifications.
- Keyed fingerprints/HMACs for values needing correlation **without disclosing original values**.
- Before/after states, versions, and decisions/outcomes.

### Plain hashes can leak guessable data

Plain SHA-256 hashes of small or predictable value spaces (bank codes, emails, constrained account numbers) can be dictionary-attacked. For stable correlation, use **keyed HMACs/fingerprints** with isolated key management, rotation, and access controls; even HMACs can correlate users, so consider privacy/retention.

## 15. Audit log injection and data normalization

Attackers may inject newlines, tabs, JSON fragments, terminal controls, or markup into `reason`, `resourceName`, or `userAgent` to forge logs:

```text
reason = "invalid beneficiary\nAUDIT: admin approved transfer"
```

If loggers concatenate raw strings, malicious messages can trick investigators into believing an approval occurred. Proper approach:

- **Structured logs/events**, type-safe schemas, properly encoded serialization.
- Validate or output-encode per log/terminal/HTML context.
- Never render untrusted data into privileged audit fields like `decisionEffect` or `actorId`.
- Enforce field size limits, character policies, and cardinality bounds.
- Use server-allowlisted event/action names; never accept `eventType` from client bodies.
- Ensure audit lookup UIs escape text to prevent stored XSS.

**Never treat attacker-controlled log lines as substitutes for audit events with trusted issuers, schemas, and provenance.**

## 16. Timestamps, ordering, and temporal truth

A high-risk action can span multiple timestamps:

```text
t1: request received
t2: reauth verified
t3: authorization evaluated
t4: reviewer approval committed
t5: worker consumes command
t6: business DB commit
t7: outbox published
t8: downstream provider confirmed
t9: audit event archived to immutable store
```

For investigations:

- Store `occurredAt` for the business step from an appropriate trusted source, plus `recordedAt/ingestedAt` when the audit sink receives it.
- Use DB transaction IDs, aggregate versions, and event sequences **within defined namespaces**—never client timestamps as absolute ordering.
- Record `correlationId`/`causationId` to link services, yet **never** treat trace IDs as permission evidence.
- Handle clock skew, late arrivals, retries, and duplicates.
- Across regions, **never compare timestamps across services as guaranteed linear order** without a synchronization protocol.

An `APPROVED` event arriving at the sink after `APPLIED` does not necessarily prove a workflow violation; it may reflect delivery ordering. Reconcile using **causation, transaction evidence, and aggregate versions** to distinguish transport delay from real violations.

## 17. End-to-end reconcilable event flow

```mermaid
sequenceDiagram
  participant B as Bob / Browser
  participant API as Billing API PEP
  participant PDP as PDP/PIP
  participant DB as Billing DB + Outbox
  participant A as Alice / Reviewer
  participant W as Billing Worker
  participant S as Audit Sink

  B->>API: Propose payout change
  API->>S: REQUEST_ATTEMPT (trusted ingress)
  API->>PDP: Evaluate proposal permission
  PDP-->>API: Permit / obligations
  API->>S: AUTHZ_DECISION
  B->>API: Reauthentication proof + intent
  API->>S: REAUTH_RESULT (no secret)
  API->>DB: Commit proposal pending_review + outbox
  DB-->>API: proposal_71 committed
  DB-->>S: Outbox -> PROPOSAL_COMMITTED
  A->>API: Approve proposal_71
  API->>PDP: Reviewer permission + SoD
  PDP-->>API: Permit
  API->>DB: Commit approval + outbox
  DB-->>S: APPROVAL_COMMITTED
  DB-->>W: Approved command via trusted outbox
  W->>PDP: Evaluate apply operation
  PDP-->>W: Permit
  W->>DB: Transaction + resource/version guard
  DB-->>S: BUSINESS_COMMITTED from outbox
```

This diagram simplifies delivery to focus on evidence. In production, the audit sink may receive **attempt/security logs** over a dedicated path and **commit audit records** via a transactional outbox; never assume every arrow is synchronous and exactly-once.

## 18. Selecting durability targets by risk level

Not every event carries identical guarantees:

| Event | Criticality | Appropriate strategy |
| --- | --- | --- |
| Ordinary HTTP access logs | Diagnostics | Structured telemetry; sampling acceptable for low risk |
| Denied high-risk attempts | Probing/attack evidence | Reliable recording, drop/sampling-resistant, recovery paths |
| Consecutive reauth failures | Abuse signals | Durable security audit, rate limits/alerts |
| Approval/role change commits | Core business evidence | Same transaction as mutation or equivalent atomic audit protocol |
| Privileged API key creation | Major security impact | Mandatory audit before returning secret; traceability protected |
| Payout/payment provider outcomes | May occur outside DB | Idempotency/reconciliation and independent outcome sources |
| Audit exports/reads | Potential evidence leakage | Audit access/export activities themselves |

### When auditing is a mandatory obligation

If policy mandates **no high-risk mutation may execute without guaranteed evidence recording**, the PEP must **fail closed** if audit durability cannot be assured. "Fire-and-forget HTTP logging then calling it audited" fails that requirement.

A practical design commits the business update and **audit/outbox record** atomically inside the same DB transaction, then a publisher delivers to the sink with retries/idempotency. For **denied attempts**, lacking a business transaction, use a dedicated durable security audit path—such as a reliable write-ahead append or independently committed ingress outbox. If this mandatory path is unavailable, define explicit error responses and availability policies.

**Limitation:** An asynchronous external audit sink can lag; local outbox commits prove the event was **durably persisted locally**, not yet stored in remote WORM archives. SLAs/audit obligations must state which barrier is mandatory before returning success.

## 19. TypeScript: contract for high-risk audit events

Illustrative code separating trusted identity, authorization decisions, and business outcomes. These interfaces require real runtime validation, authorization, transactions, and transport in production.

```ts
type HighRiskAction =
  | "billing:propose-payout-change"
  | "billing:approve-payout-change"
  | "billing:apply-payout-change"
  | "member:grant-admin"
  | "tenant:delete"
  | "document:export-sensitive";

type TrustedActor = {
  principalId: string;         // From authenticated identity
  effectiveHumanId: string | null;
  workloadId: string;          // From verified workload identity
  sessionRef: string | null;   // Keyed/opaque, never raw cookie
};

type ScopedResource = {
  tenantId: string;            // From authoritative repository
  type: "payout-configuration" | "proposal" |
        "tenant" | "document" | "membership";
  id: string;
  version: number;
};

type AuthorizationDecision =
  | {
      effect: "Permit";
      decisionId: string;
      policyVersion: string;
      authorityRevision: string;
      obligations: readonly string[];
    }
  | { effect: "Deny"; decisionId: string; reasonCode: string }
  | { effect: "NotApplicable"; decisionId: string }
  | { effect: "Indeterminate"; reasonCode: string };

type AuditEventType =
  | "HIGH_RISK_REQUEST_ATTEMPT"
  | "HIGH_RISK_REAUTH_RESULT"
  | "HIGH_RISK_AUTHORIZATION_DECISION"
  | "HIGH_RISK_ENFORCEMENT_OUTCOME"
  | "HIGH_RISK_APPROVAL_OUTCOME"
  | "HIGH_RISK_BUSINESS_OUTCOME"
  | "HIGH_RISK_DOWNSTREAM_OUTCOME"
  | "HIGH_RISK_RECONCILIATION_RESULT";

type AuditOutcome =
  | "ATTEMPTED" | "REAUTH_VERIFIED" | "REAUTH_FAILED"
  | "PERMIT" | "DENY" | "INDETERMINATE"
  | "BLOCKED_BEFORE_SIDE_EFFECT"
  | "PENDING_REVIEW_CREATED" | "APPROVAL_COMMITTED"
  | "BUSINESS_COMMITTED" | "ROLLED_BACK"
  | "DOWNSTREAM_UNKNOWN" | "DOWNSTREAM_CONFIRMED"
  | "RECONCILED" | "MISMATCH_DETECTED";

type HighRiskAuditEvent = {
  auditEventId: string;
  schemaVersion: 1;
  eventType: AuditEventType;
  requestId: string;
  correlationId: string;
  causationId: string | null;
  actor: TrustedActor;
  action: HighRiskAction;
  resource: ScopedResource;
  decisionId: string | null;
  policyVersion: string | null;
  occurredAt: string;
  outcome: AuditOutcome;
  safeContext: Readonly<Record<string, string | number | boolean | null>>;
};
```

### Never use client objects to build `TrustedActor`

Values like `actor.principalId`, `workloadId`, `resource.tenantId`, `policyVersion`, and `outcome` must come from trusted authentication/PEP/repository/transaction sources. **Never spread `req.body` into audit events**, and never let clients choose `eventType="BUSINESS_COMMITTED"` or supply `principalId`.

`safeContext` holds **allowlisted redacted data**, not an arbitrary JSON bag. For monetary amounts and payouts, use exact types and fingerprint/masked values per contract; avoid converting `bigint` currency values to `number` or arbitrarily logging sensitive figures.

## 20. TypeScript: durably recording request attempts

An attempt-recording step may sit at the ingress of high-risk endpoints:

```ts
// Pseudocode. Use a durable security-audit journal
// with an authenticated writer; never console.log.
async function recordHighRiskAttemptOrFail(input: {
  requestId: string;
  correlationId: string;
  actor: TrustedActor;
  action: HighRiskAction;
  resource: ScopedResource;
}): Promise<void> {
  const event: HighRiskAuditEvent = {
    auditEventId: auditIds.newEventId(),
    schemaVersion: 1,
    eventType: "HIGH_RISK_REQUEST_ATTEMPT",
    requestId: input.requestId,
    correlationId: input.correlationId,
    causationId: null,
    actor: input.actor,
    action: input.action,
    resource: input.resource,
    decisionId: null,
    policyVersion: null,
    occurredAt: trustedClock.nowIso(),
    outcome: "ATTEMPTED",
    safeContext: {}
  };
  await durableSecurityAudit.appendAndConfirm(event);
}
```

**`appendAndConfirm` must genuinely meet the policy's durability guarantee**, not merely push into an in-memory process queue. If mandatory recording fails, the PEP must halt mutations and return a safe error or enter an appropriate protective mode.

### What does loading resource scope before attempt mean?

The snippet above assumes the caller **is already authenticated** and the resource loaded within a trusted boundary, yielding `ScopedResource`. For malformed requests, anonymous attacks, or nonexistent resources, the system should emit a separate **ingress security event** carrying **validated, bounded** identifiers—never fabricating a "verified tenant" audit object from an arbitrary route. Clearly separate **claimed tenant/resource** from **verified tenant/resource** when investigating ID probing.

Avoid concluding "we cannot audit because the request is unauthenticated" and dropping all attack telemetry. Define appropriate event classes and durability levels for invalid/denied attempts too.

## 21. TypeScript: PEP creating proposals and auditing commits consistently

The flow below illustrates a **payout proposal** requiring reauthentication, rather than directly applying a new payout. Dependencies are assumed implemented. To avoid repeating WebAuthn details, the handler uses `verifiedReauthProof` from an authoritative store.

```ts
// API handler pseudocode; parse/validate at runtime.
async function proposePayoutChange(req: Request, reply: Reply) {
  const requestId = trustedIds.requestId();
  const actor = await authn.verifiedActorFromRequest(req);
  if (!actor) {
    await ingressSecurityAudit.recordAnonymousAttempt({
      requestId,
      routeAction: "billing:propose-payout-change"
    });
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }
  if (!await csrf.verifyForSession(req, actor.sessionRef)) {
    await ingressSecurityAudit.recordRejectedAttempt({
      requestId, actor, reason: "CSRF_REJECTED"
    });
    return reply.status(403).send({ error: "FORBIDDEN" });
  }

  const input = parseProposalRequest(req.body, req.params);
  if (!input) {
    await ingressSecurityAudit.recordInvalidAttempt({
      requestId, actor, reason: "INVALID_INPUT"
    });
    return reply.status(400).send({ error: "INVALID_REQUEST" });
  }

  let payout: ScopedResource | null;
  let decision: AuthorizationDecision;
  try {
    payout = await payouts.loadTrustedFacts(input.payoutId);
    if (!payout || payout.tenantId !== input.pathTenantId) {
      // Do not leak private metadata in response.
      return reply.status(404).send({ error: "NOT_FOUND" });
    }
    await recordHighRiskAttemptOrFail({
      requestId,
      correlationId: trustedIds.correlationId(req),
      actor,
      action: "billing:propose-payout-change",
      resource: payout
    });

    decision = await policy.evaluate({
      actor,
      action: "billing:propose-payout-change",
      resource: payout,
      context: { intentDigest: input.canonicalIntentDigest }
    });
  } catch {
    // PIP/PDP/audit unavailable: do not execute high-risk action.
    return reply.status(503).send({
      error: "AUTHORIZATION_OR_AUDIT_UNAVAILABLE"
    });
  }

  try {
    await durableSecurityAudit.recordDecisionAndConfirm({
      requestId,
      actor,
      action: "billing:propose-payout-change",
      resource: payout,
      decision
    });
  } catch {
    return reply.status(503).send({ error: "AUDIT_UNAVAILABLE" });
  }

  if (decision.effect !== "Permit") {
    await durableSecurityAudit.recordBlockedAndConfirm({
      requestId,
      actor,
      action: "billing:propose-payout-change",
      resource: payout,
      reason: decision.effect
    });
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN"
      });
  }

  const proof = await reauthProofs.verifyTrustedProof({
    actor,
    action: "billing:propose-payout-change",
    tenantId: payout.tenantId,
    resourceId: payout.id,
    canonicalIntentDigest: input.canonicalIntentDigest,
    proofId: input.reauthProofId,
    requiredAssurance: "phishing-resistant-uv"
  });
  if (!proof.valid) {
    await durableSecurityAudit.recordReauthDeniedAndConfirm({
      requestId,
      actor,
      resource: payout,
      reasonCode: proof.reasonCode
    });
    return reply.status(403).send({ error: "REAUTH_REQUIRED" });
  }

  // commitProposalWithGuards must consume proof once, recheck
  // authority/resource version, write proposal AND audit-outbox atomically.
  const result = await payoutCommands.commitProposalWithGuards({
    actor,
    tenantId: payout.tenantId,
    payoutId: payout.id,
    expectedPayoutVersion: input.expectedPayoutVersion,
    canonicalIntentDigest: input.canonicalIntentDigest,
    proofId: input.reauthProofId,
    expectedAuthorityRevision: decision.effect === "Permit"
      ? decision.authorityRevision : "",
    requestId
  });

  if (!result.committed) {
    await durableSecurityAudit.recordConflictAndConfirm({
      requestId, actor, resource: payout, reasonCode: result.reasonCode
    });
    return reply.status(409).send({ error: "STATE_OR_AUTHORITY_CHANGED" });
  }

  // Never console-log "COMMITTED" before transaction;
  // the transaction's audit-outbox record is the business outcome source.
  return reply.status(201).send({
    proposalId: result.proposalId,
    status: "pending_review",
    requestId
  });
}
```

**Important pseudocode limitations:**

- `recordHighRiskAttemptOrFail` here runs **after** authenticated resource lookup. To audit scans/missing resources/invalid scopes, add a dedicated ingress audit on the `404` branch while limiting exposed identifiers.
- `recordBlockedAndConfirm`/`recordConflictAndConfirm` can also fail; production must handle audit-write failures per mandatory policy without letting an audit error turn Deny into Permit or hide an already-committed outcome.
- `verifyTrustedProof` must check actor/session/tenant/action/resource/intent/assurance/expiry/single-use state and issuer; **commit command** must still atomically claim the proof.
- `commitProposalWithGuards` must enforce role/revocation/resource state at commit, never accepting `expectedAuthorityRevision` blindly without checking.
- A failure after business commit (e.g., response error or audit notification error) **must not replay the mutation** without idempotency; reconcile by proposal/request ID.
- A `Permit` for `billing:propose-payout-change` never substitutes for `billing:approve-payout-change` or `billing:apply-payout-change`.

## 22. PostgreSQL: business outcome schema and audit outbox

One way to produce **proof of business commit** is writing an audit outbox **within the same transaction** as the change. Example:

```sql
-- Illustrative schema: omits full RLS,
-- retention, encryption, and permission grants.
CREATE TABLE high_risk_audit_outbox (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  request_id TEXT NOT NULL,
  correlation_id TEXT NOT NULL,
  causation_id TEXT,
  schema_version INT NOT NULL DEFAULT 1,
  event_json JSONB NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  published_at TIMESTAMPTZ,
  publish_attempts INT NOT NULL DEFAULT 0,
  CONSTRAINT valid_event_json CHECK (jsonb_typeof(event_json) = 'object')
);

CREATE INDEX ix_audit_outbox_unpublished
  ON high_risk_audit_outbox (recorded_at, id)
  WHERE published_at IS NULL;

CREATE TABLE payout_change_proposals (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  payout_config_id UUID NOT NULL,
  requester_id UUID NOT NULL,
  requester_effective_human_id UUID NOT NULL,
  approver_id UUID,
  approver_effective_human_id UUID,
  status TEXT NOT NULL,
  revision BIGINT NOT NULL DEFAULT 1,
  intent_digest BYTEA NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  approved_at TIMESTAMPTZ
);
```

**In practice**, add foreign keys, unique constraints/idempotency, tenant-scoped keys, schema allowlists, access controls, encryption as needed, and appropriate partitioning/retention. `event_json` must be constructed from a **typed server allowlisted DTO**, never inserting raw `req.body`.

### Proposal approval transaction with audit outbox

```sql
BEGIN;

-- Actor/session verified, PDP returned Permit;
-- application holds verified tenant/approver identity.
SELECT id, tenant_id, requester_effective_human_id,
       status, revision, intent_digest
FROM payout_change_proposals
WHERE id = :proposal_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Application MUST assert exactly one row,
-- status='pending_review', expected revision, and
-- requester_effective_human_id != approver_effective_human_id.
-- Role/ACL/MFA/delegation must be checked with an appropriate
-- commit-time authority consistency protocol.

UPDATE payout_change_proposals
SET status = 'approved',
    approver_id = :verified_approver_id,
    approver_effective_human_id = :verified_approver_human_id,
    approved_at = CURRENT_TIMESTAMP,
    revision = revision + 1
WHERE id = :proposal_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending_review'
  AND requester_effective_human_id <> :verified_approver_human_id
  AND revision = :expected_revision
RETURNING id, tenant_id, revision;

-- Application MUST assert UPDATE returned exactly one row;
-- if zero rows, ROLLBACK and no APPROVAL_COMMITTED outbox.

INSERT INTO high_risk_audit_outbox (
  id, tenant_id, action, resource_type, resource_id,
  request_id, correlation_id, causation_id, event_json
) VALUES (
  :new_audit_event_id, :verified_tenant_id,
  'billing:approve-payout-change', 'proposal', :proposal_id,
  :request_id, :correlation_id, :proposal_creation_event_id,
  :server_generated_redacted_audit_json
);

-- Add business outbox row if emitting ApprovedCommand;
-- all records in same transaction, with dedupe/idempotency.
COMMIT;
```

**Important:** The SQL above is an **illustrative skeleton**, not a self-running transaction if copied verbatim. The application must check each result before continuing/committing, and cannot guarantee membership in a **separate** identity DB solely via `FOR UPDATE` in the payout DB. `server_generated_redacted_audit_json` must contain accurate decision/correlation/actor/proposal/version/outcome fields constructed once the update is guaranteed, yet the message becomes **committed business evidence** only after the transaction actually commits.

### SQL must never be used to "log anticipated outcomes"

If a service writes `APPROVED` to audit before the UPDATE query and the UPDATE fails/rolls back, the log is false. An outbox inside the transaction rolls back alongside the update. Producers read only **committed** outbox rows; if publishing retries, the event ID stays constant so consumers deduplicate.

## 23. Outbox publishers, consumers, and single processing

```mermaid
flowchart LR
  A["Business transaction"] --> B["DB commit: business row + audit outbox"]
  B --> C["Outbox publisher (trusted workload)"]
  C --> D["Message broker / audit ingestion"]
  D --> E["Verifier: schema + provenance"]
  E --> F["Append-only audit store"]
  F --> G["Audit query + alert + reconciliation"]
```

Publishers can crash at several points:

| Crash point | Situation | Mitigation |
| --- | --- | --- |
| Before business commit | No outbox row exists | Emit no success event |
| After commit, before publish | Row unsent | Poll/retry publisher |
| After publish, before marking sent | Broker receives once or multiple times | Stable event ID, consumer deduplication |
| Consumer receives, before persisting | Event may redeliver | Ack only after durable append |
| Consumer appends, before ack | May attempt duplicate append | Inbox/unique event ID |
| Sink or broker temporarily down | Outbox backlog grows | Retry/backoff/alerts; never delete rows to "clear errors" |

**Outbox + inbox do not automatically create system-wide exactly-once.** For email, payment providers, or external APIs, use idempotency keys and reconciliation at the target. When the audit sink receives a duplicate with the same event ID and payload digest, it may deduplicate; **same ID with a different payload** must be treated as an integrity conflict, never silently picking last-write-wins.

## 24. Denied attempts and failed authorizations are mandatory audits

A system logging only `Permit`/`COMMITTED` misses:

- Brute-force attempts to transfer ownership or grant admin.
- Repeated reauth failures / OTP replays.
- Direct API calls to hidden endpoints without UI buttons.
- Tenant B actors probing tenant A resources.
- Workloads presenting revoked tokens.
- Requests returning PDP `Indeterminate` due to PIP outages.
- Attempts to exceed limits, swap owners/approvers, downgrade policies, or self-approve.

### Suggested Deny event schema

```json
{
  "eventType": "HIGH_RISK_ENFORCEMENT_OUTCOME",
  "auditEventId": "ae_denied_77",
  "requestId": "req_denied_10",
  "actorId": "user_lan",
  "workloadId": "billing-api",
  "action": "billing:approve-payout-change",
  "verifiedTenantId": "org_a",
  "resourceId": "proposal_71",
  "decisionEffect": "Deny",
  "reasonCode": "TENANT_PERMISSION_MISSING",
  "enforcementOutcome": "BLOCKED_BEFORE_SIDE_EFFECT",
  "recordedAt": "2026-11-28T08:32:00Z"
}
```

**Deny logs must not expose resource details in public responses.** Organizations must also define how to log anonymous/invalid attempts without fabricating false `verifiedTenantId` values when only a claimed ID exists. If the audit sink is unavailable, high-risk routes with a "mandatory audit" policy must fail closed or use a proven durable recording fallback rather than executing and hoping logs appear later.

## 25. Auditing async flows: commands vs. domain events

Suppose Bob proposes and Alice approves; a worker receives `ApplyPayoutChangeCommand` minutes later:

| Stream | Handling | Audit |
| --- | --- | --- |
| **Command** | Requests executing a new action | Verify producer/workload/actor scope, current policy/tenant/state at execution |
| **Committed domain event** | Reports a business mutation already happened | Verify provenance/outbox/aggregate version; never re-authorize past events |
| **Notification** | Sends info to recipients | Check service capability, audience/field permissions |
| **Reconciliation** | Compares outcome against provider or business DB | Independent evidence sources; detects mismatches |

### Workers hold broad technical privileges

A worker connecting to the DB with a service role may have technical rights to update multiple tenants. **Never treat that service role as business permission for arbitrary user-submitted requests.** Workers need command provenance, proposal approvals, real tenant checks, version guards, and action-scoped service capabilities.

Audit **initiator, independent approver, issuing workload, and executing workload**, keeping `causationId` to link them. If a command is replayed or arrives post-revocation, audit the terminal/hold/retry outcome accurately rather than "erasing" prior attempts.

## 26. External providers: never infer outcomes from HTTP timeouts

Changing an account or transferring money may call external providers outside transactions:

```text
DB: PayoutChangeApproved COMMITTED
Worker: POST provider change payout
Network: timeout
Provider: may have applied or may not have applied
```

Logging `PROVIDER_FAILED` immediately on timeout can be false; retrying without an idempotency key can apply twice. You must:

1. Create an **operation ID/idempotency key** bound to tenant/resource/action/proposal.
2. Durably record the job/outbox before calling the provider.
3. Log redacted request attempts, received responses, and `UNKNOWN` when inconclusive.
4. Query the provider by operation ID or reconcile verified ledgers/callbacks.
5. Record `CONFIRMED_APPLIED`/`REJECTED` only upon authoritative confirmation.
6. Correlate callback/delivery IDs and verify signatures/nonces on webhooks.

**Never include full account numbers or API credentials in provider audit details.** Use masked references and keep investigative data in access-restricted stores.

## 27. Tamper resistance: append-only, WORM, and hash chains

An audit trail must defend against:

- Workers holding update/delete rights on written audit rows.
- System administrators editing decisions/outputs to hide violations.
- Broker admins purging events; replayers re-injecting old events.
- DB snapshots restored backward, erasing recently recorded events.
- Storage hit by ransomware or improper key rotation.

### Complementary defense layers

| Control | What it helps with | What it does NOT guarantee alone |
| --- | --- | --- |
| **Append-only application API** | Apps can only append | DBA/root can bypass without another boundary |
| **DB grants/RLS** | Restricts readers/writers by role/tenant | Superusers or storage admins can bypass |
| **Policy-based WORM/object lock** | Blocks edits/deletions during retention window | Does not prove written data was truthful |
| **Hash chain** | Detects edits/deletions/insertions given a trusted anchor | Same attacker in same boundary can rewrite chain and anchor |
| **Digital signatures/attestation** | Verifies issuer/integrity with sound key management | Compromised issuer can still sign false events |
| **Independent sink/security account** | Separates audit control from business workloads | May still suffer origin/provenance bugs or dropped events |
| **Reconciliation** | Compares audits against DB/provider/outbox | Requires trustworthy independent counter-evidence |

**Never write "using SHA-256 makes audits immutable."** Hash chains provide tamper detection only when checkpoints/root hashes are **independently anchored** away from principals able to edit logs, with verification jobs and alerts on gaps/breaks.

## 28. Partitioned hash chains and checkpoints

Mental model:

```text
partition = audit-stream / tenant / shard (defined scope)
record_n =
  eventId_n
  normalizedEventPayload_n
  previousHash_n-1

hash_n = SHA-256(
  domainSeparator || canonical(record_n)
)

periodic checkpoint:
  partition, firstSeq, lastSeq, headHash, signedAt, signerKeyId
```

Design considerations:

- Canonical encoding must be stable per schema/version; never hash JSON strings with arbitrary key orders.
- Maintain **per-partition sequences** at the write source; events may reach the sink out of order and require deterministic append rules.
- Partition/shard/tenant boundaries must be explicit; never assume global ordering in distributed systems.
- Checkpoints/head hashes should be signed or stored in an **independent trust domain** (e.g., security-managed immutable storage) with periodic verification.
- Detect **gaps, forks, duplicates, rollbacks**, and events carrying differing digests under the same ID.
- Manage signing keys, rotations, revoked keys, and historical verification capability.

Hash chains do not prove authorization was right; they only help detect **unauthorized modification of recorded evidence**. Reconcile against business sources to detect **events omitted before entering the chain**.

## 29. Audit access authorization: audit viewers are resources too

Audit logs can reveal admin lists, system usage patterns, investigation subjects, and financial change histories. Therefore enforce **authorization on reading, searching, exporting, deleting, or configuring retention**:

| Actor | Illustrative permission | Must NOT automatically get |
| --- | --- | --- |
| Tenant `admin@org_a` | View `org_a` audit summaries per policy | Tenant B audits, raw security secrets |
| Security analyst with assigned case | Query investigative fields in scope | Access to every tenant outside case scope |
| Compliance auditor | View approved evidence, controlled exports | Edit/delete original events |
| Billing operator | View payout business status | Delete events they triggered |
| Audit ingestion workload | Append matching schema/stream | Query full history or update/delete |
| Audit retention administrator | Manage lifecycle per policy | Arbitrarily alter evidence without approval |

### Audit read policy example

```text
allow audit:read-summary if
  subject.memberOf(resource.tenantId)
  AND subject.hasPermission("audit:read-summary", tenant)
  AND noExplicitDeny

allow audit:read-sensitive if
  subject.hasAssignedCase(resource.caseId)
  AND subject.hasPermission("audit:read-sensitive", tenant)
  AND fieldPurposeAllowed
  AND accessReasonRecorded

deny audit:delete-evidence for ordinary business admin
```

**Never use a user's permission to edit payouts to grant read access to all related audit records.** Viewing logs requires a separate action, and bulk-exporting audit records requires data, purpose, tenant-scope, and download checks.

## 30. Tenant isolation, field-level protection, and audit queries

Risk:

```http
GET /audit?tenantId=org_b&action=billing:change-payout
Cookie: tenant_admin@org_a
```

Never trust query-string `tenantId`; PEP must verify scope and repositories must enforce filters. Especially when auditors span multiple tenants, UI/SQL must filter by **case assignment** or active policy rather than a global `isAuditor`.

Scoped SQL read example:

```sql
-- Illustrative query behind PEP: subject tenant membership/
-- assigned-case verified externally; never trust query parameters alone.
SELECT audit_event_id, event_type, action, resource_type,
       resource_id, occurred_at, decision_effect, outcome
FROM audit_events
WHERE tenant_id = :verified_authorized_tenant_id
  AND occurred_at >= :allowed_time_from
  AND occurred_at < :allowed_time_to
ORDER BY occurred_at, audit_event_id
LIMIT :server_validated_page_size;
```

Enforce:

- RLS or verified tenant predicates per architecture; prevent cross-tenant inference.
- **Field projection**: summary viewers must not receive full `event_json`, private actor details, or guessable masked keys.
- Apply authorized filters **before** pagination, counts, facets, and exports; avoid leaking another tenant's total counts.
- Rate limits, audit access logging, query cost controls, and bounded time ranges.
- Cursors bound to principal/tenant/filter/policy scope when paginating.
- Export/download URLs carry TTLs, audiences, and policy rechecks; never leave audit files publicly accessible.

## 31. Auditing access to audits themselves

A control loop:

```text
Security analyst -> query audit events for case_71
  -> PEP checks audit:read-sensitive, tenant and case scope
  -> audit a SECURITY_AUDIT_READ event (without copying log contents)
  -> serve minimal authorized projection
```

Record who queried, time window, tenant/case, field classes, purpose code, record count returned, and export destination (reference), **without logging full query secrets or evidence payloads**. To avoid infinite recursion ("auditing reading the audit read event"), define a separate **meta-audit stream**/policy and prevent self-logging loops.

Editing, retention, and deletion rights require stronger **separation of duties** than read rights; certain evidence classes may forbid routine lifecycle deletion. When privacy regulations mandate data deletion, execute via governed workflows preserving lifecycle evidence rather than pretending append-only lasts unconditionally forever.

## 32. Retention, PII, and evidence classification

Audits must retain enough for investigation without keeping everything indefinitely:

| Category | Examples | Management design |
| --- | --- | --- |
| Security attempts | Failed reauth/denied access | Retain long enough to detect attacks; store no raw credentials |
| Business high-risk commits | Admin grants, payout proposal/approval/apply | Retention aligned with audit/business history needs |
| Provider callbacks | Payment API statuses, webhook receipts | Dedupe, evidence refs, data minimization |
| Sensitive case notes | Investigation details or added PII | Separate store, case-scoped access, independent lifecycle |
| Audit exports | Datasets delivered to auditors | TTL, watermarks, access logs, revocation, cleanup |

Principles:

1. Define retention by **purpose, data class, tenant, and applicable rules**—never invent one global number for all jurisdictions.
2. Mask/redact **at the source**, not only when viewers open dashboards.
3. Protect encryption in transit/at rest and keys across trust boundaries.
4. Maintain procedures for legal holds, governed archival/deletion, and auditing those lifecycle operations.
5. When removing user-linked values, weigh impacts on forensic integrity carefully; never arbitrarily wipe event proof.
6. Restrict privileged exports; audit export itself is a high-risk action.

**Goal:** sufficient investigative and decision-proving data without building a secondary store full of passwords, bank accounts, and unnecessary sensitive data.

## 33. Alerting: from logs to anomaly detection

Signals deserving contextual alerts:

| Signal | Risk hypothesis | False-positive reduction |
| --- | --- | --- |
| Spikes in Denies on owner/grant-admin actions | Permission probing or escalation | Correlate actor/tenant/route; exclude automated tests |
| Multiple reauth failures then success | Credential attack/MFA fatigue | Check method, device, legitimate support recovery |
| Out-of-hours admin grants/unusual edits | Privileged misuse | Maintenance schedules, approvals, verified timezones |
| Payout account change followed by large export | Suspicious sequence | Link proposal/approval and business justification |
| Same effective human proposes and approves | SoD violation | Verify identity mapping/delegation |
| Permits under outdated policy versions | Stale authority or downgrade | Required revisions and rollout windows |
| Audit business commit missing outbox event | Evidence gap | Reconcile by transaction ID |
| Provider confirms yet local DB mismatches | Partial execution | Idempotency/provider operation IDs |
| Audit writer loses rights or large backlog | Loss of auditability | Durability, backlog, and dead-letter metrics |
| Bulk audit deletions/reads | Covering tracks or leaking evidence | Case assignments, export approvals |

**Avoid hardcoded global thresholds** like "3 failures in 10 minutes = attack." Calibrate thresholds to threat models and baseline traffic. Alerts should carry references and minimal metadata, keeping raw secrets/PII out of shared paging channels.

## 34. Runbook for high-risk action violations

When a detector fires `HIGH_RISK_SOD_VIOLATION` or `MISSING_COMMIT_AUDIT`:

1. **Triage:** verify event, impact, tenant/action/resource, source trustworthiness, and urgency.
2. **Preserve evidence:** capture controlled references/copies, transaction/outbox/provenance, check hashes/signatures/checkpoints, and lock access.
3. **Contain:** per policy, suspend grants/workers, pause rollouts, revoke credentials, or hold payouts; containment actions also require authorization/auditing.
4. **Reconcile:** cross-check authoritative DB, audit outbox, event streams, provider callbacks, status, and versions.
5. **Classify:** separate prevented attempts, confirmed unauthorized commits, evidence gaps, and false positives.
6. **Investigate actors:** original principal, effective human, reviewer, workload, delegation, MFA/proofs, tenant facts, and policy version.
7. **Remediate:** perform **controlled** rollback/compensation without deleting offending events; assign investigators independent of involved actors.
8. **Notify/escalate:** follow incident/compliance policies and data classification; never leak secrets.
9. **Close:** record case outcome, evidence links, root cause, regression tests, and guard/alert improvements.

### Investigation outcome classifications

| Label | When used | Must NOT infer |
| --- | --- | --- |
| `PREVENTED_ATTEMPT` | PEP blocked before any side effect | Does not prove all other bypass paths are blocked |
| `CONFIRMED_UNAUTHORIZED_COMMIT` | Real business commit while actor lacked authority at verified boundary | Never rely solely on HTTP `200` |
| `CONFIRMED_AUTHORIZED_COMMIT` | Sufficient proofs/policies/approvals and outcome evidence | Does not imply downstream provider completed |
| `EVIDENCE_GAP` | Missing/corrupt logs, insufficient to conclude | Never default to `COMPLIANT` |
| `INCONCLUSIVE` | Conflicting or unreconciled evidence | Never interpret missing events as "did not happen" |
| `FALSE_POSITIVE` | Detector matched a benign event | Still log rationale to tune detection |

## 35. Reconciliation: audits must reconcile with authoritative sources

Periodic check:

```text
For each committed high-risk transaction in business DB:
  assert corresponding audit-outbox event exists
  assert tenant/action/resource/version/actor correlations match
  assert approvals/proof references satisfy workflow policy

For each audit BUSINESS_COMMITTED event:
  assert authoritative business transaction exists
  assert outcome and resource version agree

For each external operation:
  reconcile provider operation ID and final outcome
```

Event consumers can experience lag, so reconciliation needs **defined watermarks and latency windows** before declaring missing events. Beyond the defined window, raise evidence-gap alerts.

### Discrepancies must be recorded, never silently "edited to match"

If the audit names Alice as approver while the business row lists Carol, or the event says resourceVersion 43 while the DB says 44, **never edit or delete the old event**. Emit a new reconciliation/correction event referencing the original ID, investigate the discrepancy source, and apply governed corrections. Multiple valid updates can occur, so check sequences/transactions carefully.

## 36. Integration tests: verifying decisions, side effects, and commit evidence

A `response.status===403` test is insufficient. Verify **zero mutations** alongside trustworthy decision/attempt audits. Examples below use Vitest/Jest-style pseudocode; `fixture`, `api`, `testDb`, `auditReader`, and `testOutbox` are test-harness dependencies, not built-in libraries.

### Test 1 — Wrong-tenant user Denied and audited

```ts
test("cross-tenant high-risk attempt is blocked and audited",
  async () => {
    await fixture.resetProposal("org_a", "proposal_71", "pending_review");
    await fixture.makeBillingAdmin("user_lan", "org_b");

    const before = await testDb.proposal("org_a", "proposal_71");
    const outboxBefore = await testOutbox.countEvents(
      "org_a", "proposal_71", "PayoutChangeApproved"
    );

    const response = await api.post(
      "/tenants/org_a/proposals/proposal_71/approve",
      { approval: true, csrf: await fixture.validCsrfFor("user_lan") },
      { as: "user_lan" }
    );

    expect([403, 404]).toContain(response.status);
    expect(await testDb.proposal("org_a", "proposal_71")).toEqual(before);
    expect(await testOutbox.countEvents(
      "org_a", "proposal_71", "PayoutChangeApproved"
    )).toBe(outboxBefore);

    const evidence = await auditReader.findByRequestId(
      fixture.lastTrustedRequestId()
    );
    expect(evidence.some(e =>
      e.action === "billing:approve-payout-change" &&
      e.decisionEffect === "Deny" &&
      e.enforcementOutcome === "BLOCKED_BEFORE_SIDE_EFFECT"
    )).toBe(true);
  }
);
```

This illustrates policies requiring denied-attempt auditing. The test fixture ensures a **valid CSRF token** so the request reaches authorization rather than falsely passing via an earlier CSRF block. On existence-hiding routes, public `404` is valid while internal audits record the exact cause. Not every anonymous scan needs the same event schema as authenticated requests.

### Test 2 — PDP Permit yet DB rollback

```ts
test("PDP Permit followed by version conflict never reports committed",
  async () => {
    await fixture.resetProposal("org_a", "proposal_71", "pending_review");
    await fixture.makeReviewer("user_alice", "org_a");
    await fixture.forceProposalVersionChangeAfterPolicyDecision(
      "org_a", "proposal_71"
    );

    const beforeOutbox = await testOutbox.countEvents(
      "org_a", "proposal_71", "PayoutChangeApproved"
    );
    const response = await api.approveProposal({
      as: "user_alice",
      tenantId: "org_a",
      proposalId: "proposal_71",
      expectedRevision: 1
    });

    expect(response.status).toBe(409);
    const evidence = await auditReader.findByRequestId(
      response.requestId
    );
    expect(evidence.some(e =>
      e.decisionEffect === "Permit"
    )).toBe(true);
    expect(evidence.some(e =>
      e.outcome === "BUSINESS_COMMITTED" ||
      e.outcome === "APPROVAL_COMMITTED"
    )).toBe(false);
    expect(await testOutbox.countEvents(
      "org_a", "proposal_71", "PayoutChangeApproved"
    )).toBe(beforeOutbox);
  }
);
```

This test assumes the fixture injects a conflict between PDP and transaction; a `409` caused by malformed input or dirty test state does not prove the guard works. Inspect database state and separate conflict audit evidence.

### Test 3 — SoD blocks proposer from self-approving

```ts
test("same effective human cannot propose and approve", async () => {
  await fixture.seedProposal({
    tenantId: "org_a",
    id: "proposal_71",
    requesterId: "user_bob_primary",
    requesterHumanId: "human_bob",
    status: "pending_review"
  });
  await fixture.makeReviewer("user_bob_secondary", "org_a");
  await fixture.mapEffectiveHuman(
    "user_bob_secondary", "human_bob"
  );

  const response = await api.approveProposal({
    as: "user_bob_secondary",
    tenantId: "org_a",
    proposalId: "proposal_71"
  });

  expect([403, 409]).toContain(response.status);
  expect(await testDb.status("org_a", "proposal_71"))
    .toBe("pending_review");
  expect(await auditReader.hasSoDRejection(response.requestId))
    .toBe(true);
});
```

If SoD mandates comparing effective humans, tests must create **two accounts for the same person**. Comparing usernames alone misses aliases and delegations.

## 37. Fault-injection tests: outbox, DLQ, and tamper evidence

### Test 4 — Zero lost audits on publisher crash

```ts
test("committed business audit outbox survives publisher crash",
  async () => {
    await fixture.resetApprovedProposal("org_a", "proposal_71");
    await fixture.simulatePublisherCrashAfterDbCommit();

    const result = await api.applyPayout({
      asWorkload: "billing-worker",
      tenantId: "org_a",
      proposalId: "proposal_71",
      idempotencyKey: "apply-proposal-71"
    });
    expect(result.businessCommitObserved).toBe(true);

    const outbox = await testOutbox.eventsForProposal(
      "org_a", "proposal_71"
    );
    expect(outbox.some(e =>
      e.eventType === "HIGH_RISK_BUSINESS_OUTCOME" &&
      e.outcome === "BUSINESS_COMMITTED"
    )).toBe(true);

    await fixture.restartOutboxPublisher();
    await fixture.awaitAuditDeliveryByEventId(
      outbox.find(e => e.outcome === "BUSINESS_COMMITTED")!.id
    );
    expect(await auditReader.countByEventId(
      outbox.find(e => e.outcome === "BUSINESS_COMMITTED")!.id
    )).toBe(1);
  }
);
```

In production, the API response during a publisher crash can be `200` or `202` per contract **if the business DB and local audit-outbox committed**. Waiting for a remote sink is unnecessary if the SLA requires local durability only; conversely, if policy mandates remote sink ack beforehand, enforce that barrier.

### Test 5 — Tampered hash chain

```ts
test("tampered audit record fails independent checkpoint verification",
  async () => {
    const chain = await fixture.buildSignedAuditCheckpoint({
      partition: "org_a/security-audit",
      events: fixture.validAuditEvents()
    });
    const tampered = fixture.changeAuditOutcomeInStoredCopy({
      chain,
      eventIndex: 2,
      newOutcome: "BUSINESS_COMMITTED"
    });
    expect(await independentVerifier.verify(
      tampered,
      fixture.trustedCheckpointStore()
    )).toEqual({ valid: false, reason: "INTEGRITY_MISMATCH" });
  }
);
```

Crucially, the **checkpoint resides in a different trust domain** from the tampered stored copy. If a test lets an attacker modify both the chain and the root hash yet treats the design as secure, the test fails to validate tamper-evidence goals.

### Test 6 — Same event ID, different payload

```ts
test("same audit event ID with conflicting payload is quarantined",
  async () => {
    const first = fixture.committedAuditEvent({
      auditEventId: "ae_101", outcome: "BUSINESS_COMMITTED"
    });
    const forged = fixture.cloneWithChangedOutcome(
      first, "ROLLED_BACK"
    );

    await auditIngestor.ingest(first);
    const result = await auditIngestor.ingest(forged);
    expect(result.kind).toBe("INTEGRITY_CONFLICT");
    expect(await auditReader.countByEventId("ae_101")).toBe(1);
    expect(await alerts.hasIntegrityConflict("ae_101")).toBe(true);
  }
);
```

With the same event ID and **identical digest**, idempotent no-op is acceptable. Same ID with a differing digest must never use last-write-wins.

## 38. Test matrix for auditing high-risk actions

The tests below must include **positive controls** and assert real persisted data, not merely grep for a matching log line. For async sources, rely on watermarks/acks/reconciliation rather than arbitrary `sleep` calls.

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | Bob creates valid payout proposal | Corresponding attempt + reauth/decision + proposal commit audits |
| 2 | Alice validly approves, distinct from proposer | Approval audit and SoD PASS |
| 3 | Worker applies approved proposal | Business commit audit matches DB version |
| 4 | Roleless actor calls high-risk endpoint | Deny + blocked outcome, no mutation |
| 5 | Actor with role in tenant B tries resource A | No cross-tenant commit; accurate audit scope |
| 6 | Client sends `isAdmin:true` | No new privilege; audit actor from authn |
| 7 | Client sends `auditOutcome:COMMITTED` | Does not affect server event type/outcome |
| 8 | Session expires before action | No mutation; ingress security event per contract |
| 9 | Invalid CSRF token on session route | No mutation; appropriate audit rejection |
| 10 | Reauth challenge wrong or expired | `REAUTH_FAILED`, no action |
| 11 | Reauth proof belongs to another session | Rejected, not reused |
| 12 | Proof for payout X used on Y | Reject intent mismatch |
| 13 | Already-consumed proof | Reject/replay event, no new mutation |
| 14 | Reauth succeeds yet role revoked | Decision Deny, no commit |
| 15 | Explicit deny added between check and commit | Guard blocks off-policy commit |
| 16 | PIP/PDP unavailable | Indeterminate/fail closed, audit availability signal |
| 17 | Mandatory audit writer unavailable | High-risk mutation does not execute |
| 18 | Attempt Denied yet logger writes Permit | Test FAILS due to lost denied evidence |
| 19 | Nonexistent resource, client probes IDs | No metadata leak; controlled ingress event |
| 20 | Route/body tenant differs from real tenant | Audit verified tenant from repository |
| 21 | Bob/Alice share same effective human via two accounts | SoD rejects/audits |
| 22 | Delegate uses expired grant | Deny, log minimal grant reference |
| 23 | Break-glass workflow followed properly | Actor/approval/reason/expiry audited separately |
| 24 | Break-glass exceeds tenant or action scope | Deny, no side effects |
| 25 | Grant-admin Permit yet DB rolls back | Never log role grant `COMMITTED` |
| 26 | SQL UPDATE affects 0 rows due to version conflict | Audit conflict, no commit event |
| 27 | Business transaction commits yet response times out | Outbox holds outcome; idempotent retries |
| 28 | DB rolls back after outbox insert in same transaction | Outbox rolls back too |
| 29 | Publisher crashes before publish | Outbox durable, retries |
| 30 | Publisher crashes after publish before marking sent | Consumer deduplicates event ID |
| 31 | Sink crashes after append before ack | No duplicate business event stored |
| 32 | Same event ID and identical payload digest | Idempotent replay |
| 33 | Same event ID yet differing payload digest | Quarantine + integrity alert |
| 34 | Event published before business commit | Test FAILS as false-success risk |
| 35 | Event carries `committed=true` with no outbox | Reject untrusted provenance source |
| 36 | Worker processes unapproved command | Deny, no business mutation |
| 37 | Worker holds service admin account yet wrong tenant | Confused deputy blocked |
| 38 | Audit records only `actor=system` | Test FAILS missing initiator/approver/workload |
| 39 | Provider callback reports success without operation ref | Quarantine/reconcile, never auto-apply |
| 40 | Provider timeout | Downstream `UNKNOWN`, never arbitrarily log confirmed |
| 41 | Provider sends duplicate callbacks | Dedupe/idempotency, consistent outcome |
| 42 | Provider callback has invalid signature | Reject, no outcome change |
| 43 | Events reach sink out of order | Reconcile via causation/version, do not misclassify SoD |
| 44 | Clock skew between worker and API | Never determine ordering solely by timestamp |
| 45 | Audit event missing mandatory policy version/decision ID | Validation failure/evidence gap |
| 46 | Audit event spoofs issuer/workload | Reject provenance, alert |
| 47 | Unsupported event schema version | Quarantine/migrate, never guess fields |
| 48 | Raw password/OTP/access token in audit | Privacy test FAILS |
| 49 | Raw account number/secret in audit | Redact/mask before writing |
| 50 | Plain hash on predictable email | Review HMAC/keyed fingerprint and privacy |
| 51 | Newline/control chars in untrusted reason | Structured serialization; zero log injection |
| 52 | Viewer renders raw audit text containing HTML/script | Escape output, zero stored XSS |
| 53 | Tenant A admin queries tenant B audit | Deny, leak no counts/metadata |
| 54 | Auditor assigned case A queries case B | Deny per case scope |
| 55 | Billing admin edits payout then deletes audit | Deny editing/deleting evidence |
| 56 | Audit writer holds permission to query full history | Least-privilege test FAILS |
| 57 | Audit export downloadable via public URL | Test FAILS; require scoped authz/download |
| 58 | Bulk audit read lacks dedicated audit | Meta-audit gap |
| 59 | Hash chain event edited while independent root intact | Integrity verification fails |
| 60 | Chain/root rewritten by same operator | Test trust-boundary threat model |
| 61 | Backup restored backward losing recent events | Checkpoint/reconciliation detects rollback/gap |
| 62 | WORM enabled yet source data was false | Never treat WORM as proof of valid authz |
| 63 | Outbox backlog exceeds SLA | Alert, never purge pending rows |
| 64 | Audit DLQ contains PII | Encrypt/scope/mask/retain properly |
| 65 | Audit consumer loses write privileges | Alert and retry/quarantine; never drop silently |
| 66 | Reconciliation finds DB commit lacking audit | Evidence gap/escalation |
| 67 | Reconciliation finds audit COMMITTED missing in DB | Mismatch, investigate provenance |
| 68 | Audit approver differs from business row | Integrity/SoD investigation |
| 69 | Policy revision lags while Permitting high-risk | Stale authority alert/deny per SLA |
| 70 | Sensitive data export starts without download audit | Test FAILS evidence gap |
| 71 | Privileged API key created and secret logged to audit | Test FAILS secret exposure |
| 72 | MFA disabled via recovery lacking approval audit | Test FAILS when workflow requires |
| 73 | Tenant deletion logs request only, missing outcome | Do not treat as deleted; reconcile job completion |
| 74 | Audit retention job deletes events without sufficient approval | Deny + audit retention attempt |
| 75 | User requests privacy data erasure | Lifecycle per policy, never silently wipe evidence |
| 76 | Two-phase action pending review yet response says applied | Test FAILS business outcome labeling |
| 77 | Investigator edits old event to "fix bug" | Only new correction event with reference allowed |
| 78 | Shadow detector fires falsely, evidence verified | Classify `FALSE_POSITIVE`, log rationale |
| 79 | Audit outage yet system fails open | Test FAILS mandatory obligation |
| 80 | Positive high-risk flow across API, worker, provider | Events link causation + outcome matching authoritative source |

### Assertions required per test group

**On Deny/Indeterminate:** audit records attempt/decision/outcome per contract; zero role/grant/payout mutations, zero success outbox rows, zero unauthorized emails/payments/exports.

**On Permit followed by transaction conflict:** decision recorded, conflict/rollback evidence recorded; **zero** `COMMITTED` records and zero success domain events.

**On successful commit:** business DB/version, transaction ID, audit outbox, reviewer/SoD, policy/reauth references, and downstream events must **reconcile**. If the sink lags briefly, tests use valid watermarks/delivery acks rather than declaring missing events before SLA expires.

**On audit tampering/deletion:** verify integrity via independent checkpoints/signatures, check for gaps, and reconcile against DB; alert and never conceal evidence gaps.

## 39. Case study exercises with solutions

### Scenario A — `Permit` labeled as `COMMITTED`

PDP returns `Permit` for Bob before changing payout. Afterward, the DB reports a conflict and rolls back. The system logged `PayoutChanged COMMITTED` right after PDP.

**Answer:** Wrong. Separate authorization decisions from business outcomes. `COMMITTED` may only emit from a committed transaction; on rollback, log `CONFLICT_NOT_COMMITTED`/`ROLLED_BACK` per schema and emit no success domain event.

### Scenario B — "Already audited in console"

A developer adds `console.log("AUDIT approve", req.body)` before updating the DB and considers auditing complete.

**Answer:** No. Console logs can be lost on process crash, may expose secrets/PII, and verify neither actor/resource/tenant nor business commit. You need structured events, appropriate durability, redaction, trustworthy origin, and transactions/outbox for business outcomes.

### Scenario C — SoD bypassed via two accounts

Bob proposes a payout using his corporate account; Bob uses a second admin account to self-approve. The system compares only two differing `userId` strings.

**Answer:** If policy forbids the same person from proposing and approving, comparing usernames is insufficient. Use trusted effective human identities/delegation chains, check SoD before commit, and audit both principals alongside effective human references.

### Scenario D — Worker logs only `actor=system`

`PayoutChanged` audit records only the service account, omitting Bob/Alice and the proposal ID.

**Answer:** Lacks accountability. Log the executing workload, originating actor, independent approver, approved workflow/proposal, tenant/resource, policy/decision, and causation references. Never grant a service account unchecked authority to alter arbitrary proposals.

### Scenario E — Audit sink outage

The remote audit store is down. The billing DB remains up. Can we switch the payout and "send logs later"?

**Answer:** Depends on your declared durability obligation. If a local transactional audit-outbox counts as the mandatory durable milestone with retry/backlog controls, atomic DB commit + outbox can satisfy it. If policy requires remote store ack before acting, never relax the rule ad hoc. If mandatory evidence cannot be written at any acceptable milestone, fail closed.

### Scenario F — `PayoutApproved` arrives twice

The broker delivers the same event twice after a publisher crash post-publish. Auditors see two "approved" rows.

**Answer:** Check event ID, source transaction, and payload digest; deduplicate idempotently when event/digest match. If same ID carries differing payloads, quarantine and fire an integrity alert rather than last-write-wins. Count the business commit only once.

### Scenario G — Signed log yet falsified at source

A compromised producer still holds event-signing credentials and emits `committed=true` even though the DB never updated.

**Answer:** Signatures confirm only issuer/integrity under the key model, not that the business event was real. Consumers/auditors must reconcile against authoritative transactions/outboxes/event stores and guards, alerting on mismatches.

### Scenario H — Tenant A views Tenant B's logs

`admin@org_a` changes `tenantId=org_b` in the query URL and sees actor names and counts of B's payout events.

**Answer:** Broken audit-view authorization. Scope queries by verified tenant/case before filtering, pagination, counts, or field projections; never trust query strings. Viewing/exporting audits should itself be audited per policy.

### Scenario I — Hash chain and root in the same DB

A DBA has permission to edit all logs and root hashes in the same database. The DBA alters an old record and recomputes every hash.

**Answer:** Hash chains cannot stop an attacker controlling both the chain **and** the trust anchor. Place checkpoints/signatures/immutable storage in an independent trust domain with separated privileges and verification/alerting; still reconcile against source data to catch omitted events.

### Scenario J — Provider timeout

Worker calls provider to change account and gets a timeout. Audit logs `FAILED_NOT_APPLIED` and retries without an idempotency key.

**Answer:** Timeouts are **unknown** if the provider may have received the call. Audit `DOWNSTREAM_UNKNOWN`, query by operation ID/idempotency key, and reconcile with the provider before retrying. Never assert failure or success without evidence.

### Scenario K — Investigator edits log for readability

An audit event logged the wrong actor due to a bug; an investigator edits the row directly so it "matches reality."

**Answer:** Never edit or delete original evidence. Append a new **correction/reconciliation event** referencing the original `auditEventId`, explaining the basis, correction approver, and reconciliation with authoritative sources.

### Scenario L — Deny yet queue still dispatched

The API returns `403` because Bob lacks permission to delete the tenant, yet prior to checking PDP it enqueued `DeleteTenantCommand`. Audit shows `Deny`.

**Answer:** Severe enforcement failure. A Deny audit does not legitimize side effects. Place the PEP before enqueue, have workers reauthorize per semantics, and write tests asserting **zero queued jobs, zero DB deletions, and zero success outbox rows** on Deny.

## 40. Audit high-risk action implementation checklist

- [ ] Identified high-risk actions and mandatory events by risk tier, tenant, and resource?
- [ ] Separated application logs, audit events, business domain events, and distributed traces?
- [ ] Recorded attempted, denied, indeterminate, reauth-failure, and successful high-risk actions per contract?
- [ ] Originating actor, effective human, approver, workload, and delegation stored separately from trusted sources?
- [ ] Audits carry standardized action vocabularies, real tenant/resource, and policy/decision references?
- [ ] Reauth assurance/intent binding referenced **without logging passwords, OTPs, or raw assertions**?
- [ ] Audits distinguish PDP effects, PEP enforcement, business commits, provider outcomes, and reconciliation?
- [ ] Never infer `COMMITTED` from HTTP `200`, PDP `Permit`, or queue publishes?
- [ ] SoD/dual approvals include identity and workflow evidence, verified before commit?
- [ ] Successful business mutations and audit-outboxes written atomically in the same transaction?
- [ ] Denied attempts have a dedicated durable audit path rather than being lost by logging successes only?
- [ ] Mandatory audit outages trigger fail-closed behavior or SLA-compliant durability fallbacks?
- [ ] Publishers/consumers handle duplicates, retries, crashes, DLQs, and same-ID-different-digest conflicts?
- [ ] Event schemas and producer/workload provenance verified?
- [ ] Canonical encoding, sequences/checkpoints, tamper-evidence, and independent trust anchors in place if required?
- [ ] Never claim hashes/WORM alone prove authorization or business outcomes were valid?
- [ ] Audit writers lack update/delete rights; audit readers lack write rights?
- [ ] Tenant/case/field-level authorization enforced on audit queries, counts, exports, and downloads?
- [ ] Reading/exporting/deleting/configuring audit retention appropriately audited?
- [ ] Source-side redaction/masking, schema allowlists, and log-injection/XSS protections implemented?
- [ ] Hashes/fingerprints of predictable data governed with proper privacy/key controls?
- [ ] Retention/archival/legal holds/deletions grounded in applicable requirements with lifecycle evidence?
- [ ] Dashboards track missing events, policy drift, audit backlogs, SoD anomalies, and integrity conflicts?
- [ ] Runbooks classify prevented attempts, confirmed violations, evidence gaps, and false positives?
- [ ] Reconciliation covers business DB/outboxes, provider operation IDs, and policy/approval evidence?
- [ ] Integration tests cover positive controls, denied attempts, commit conflicts, worker replays, and sink outages?
- [ ] On Deny/Indeterminate, verified **zero unauthorized mutations, grants, jobs, success outbox events, emails, or payments**?
- [ ] Technical STEP 6 review validates real schemas/semantics against the deployed system?

## 41. Conclusion

**Audit high-risk action** is the capability to prove what was **requested, re-authenticated, permitted or denied, approved, executed, committed, and confirmed across connected systems**. Alongside RBAC, ABAC, object-level authorization, and tenant isolation, audits hold value only when identities, actions, resources, policy inputs, and outcomes are recorded from **trusted sources**, never relying on client-supplied flags.

Systems must **separate attempt – decision – enforcement – business outcome**, using **transactional outboxes for commit evidence, durable audits for denied attempts, idempotency/reconciliation for workers and providers, authorization protecting the audit store itself, secret/PII minimization, and integrity/tamper-evidence controls**. Hash chains, signatures, and WORM protect evidence yet never substitute for permission checks, SoD, and business truth.

When operated with **alerts, runbooks, fault-injection testing, periodic reconciliation, and evidence-gap handling**, teams can detect privilege abuse, stop false-success events, establish clear accountability, and investigate incidents without turning audit logs into a new leakage channel. This provides the detective and accountability layer complementing the module's **least privilege**, **deny by default**, **fail closed**, and **server-side enforcement** principles.
