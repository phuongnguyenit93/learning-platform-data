# Identifying Events to Audit

**Identifying events to audit** (*audit event identification*) is the process of selecting which actions and state transitions a system **must durably record as structured evidence** so responsibility can be attributed, misconduct detected, incidents investigated, and policy enforcement verified. Not every log line is an audit event; conversely, critical actions cannot be skipped simply because distributed tracing is enabled.

Within the **Accountability** chapter of the **Secure Design Principles** module, this work connects directly to **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, and pre-implementation architecture decision reviews**. When designing role grants, data exports, payment approvals, or configuration edits, decide **before writing code** which evidence must exist, who emits it, and what happens if it fails to persist.

> **Principle:** audit **the right events, at the right granularity, with the actual outcome**. Logging high volume does not equal good auditing; omitting core events leaves the system unable to explain who did what or what actually occurred.

## Learning Objectives

After this lesson, you can:

1. Define criteria for selecting audit events based on **impact, action privilege, accountability, investigative need, and retention obligations**.
2. Build an **audit event catalog** covering identity, authorization, administration, data access, data lifecycle, business mutations, and distributed systems.
3. Distinguish **attempt**, **decision**, **commit**, **completion**, **denial**, and **failure** so outcomes are never misrecorded.
4. Design event contracts carrying actor, action, resource, tenant, decision, outcome, correlation, and minimal change details.
5. Identify events that **must never be sampled**, events suitable for aggregation, and diagnostic logs not kept as audit trails.
6. Choose event emission points, bind audits to transactions, define error handling rules, and test completeness.

## 1. Why Select Events Methodically?

Suppose a customer-management app logs every HTTP request yet **omits logging when someone changes an employee's role**. After unauthorized data exfiltration, investigators find only `POST /users/17/roles → 200`. It is unclear who made the request, which role was added, whether the command committed, or which policy permitted it. Millions of debug log lines cannot fill that gap.

Conversely, logging every user's full request and response bodies can:

- Unnecessarily collect personal data and authentication secrets.
- Inflate storage, search, and incident-response costs.
- Create another sensitive data store accessible to broad readers.
- Overload the audit collector, risking loss of genuinely critical events.

Thus the question is not "**is logging turned on?**", but rather:

- Which events serve as evidence for **security- or business-significant actions**?
- Which events capture **denied attempts**, even when no data changed?
- Which events prove **final outcomes**, not merely that a request arrived?
- What minimum evidence traces **origin, decision, and consequence** without over-collecting data?

## 2. Distinguishing Audit Events From Other Observability Data

| Information Type | Purpose | Example | Can It Replace Audits? |
|---|---|---|---|
| **Audit event** | Evidence of actions, decisions, and outcomes for accountability | `iam.role.granted`, `data.export.completed` | Can serve as primary source if integrity and completeness hold |
| **Application log** | Diagnose software behavior/errors | `connection pool exhausted` | **No**; usually lacks actor, resource, and outcome |
| **Distributed trace** | Track request paths and latency | `trace_id`, spans from gateway to DB | **No**; commonly sampled, not always tied to commit |
| **Metric** | Aggregate ops/security telemetry | Failed logins, hourly exports | **No**; cannot identify individual actors/resources |
| **Business/domain event** | Notify other systems of business mutations | `InvoiceApproved` | May supply evidence if provenance, authz, and retention are verified |
| **State history** | Track data versions | `status: PENDING → APPROVED` | Insufficient without knowing actor or authorization basis |

One event can serve multiple purposes, yet **auditing contracts** must be explicitly established. For example, routine queue domain events might expire after days, whereas IAM change audit trails require distinct query controls and retention windows.

### 2.1. Auditing "Attempted" Differs From Auditing "Succeeded"

A sensitive command typically passes through these milestones:

```text
REQUEST_RECEIVED
     |
     v
AUTHENTICATED / AUTHENTICATION_FAILED
     |
     v
AUTHORIZATION_PERMITTED / AUTHORIZATION_DENIED
     |
     v
BUSINESS_VALIDATION_PASSED / REJECTED
     |
     v
STATE_COMMITTED / ROLLED_BACK
     |
     v
EXTERNAL_EFFECT_COMPLETED / FAILED / PENDING
```

Not every system needs events for **every step**. Yet if operations must know who tried granting admin roles and who actually received them, evidence must cover both **attempts** and **committed outcomes**. For async job APIs, `job.accepted` does not mean `job.completed`.

## 3. Event Selection Criteria Framework

To avoid gaps or indiscriminate logging, evaluate each action group against these criteria:

| Criterion | Question to Answer | Indicator to Prioritize Auditing |
|---|---|---|
| **Privilege changes** | Can the action add/remove permissions, alter policies, credentials, or trust? | Admin grants, IAM edits, key changes, enabling impersonation |
| **Sensitive data** | Does it bulk-read, export, share, edit, or delete confidential info? | Record exports, backup downloads, data label changes |
| **Business impact** | Does it affect money, legal/contractual status, entitlements, or hard-to-reverse state? | Payment approvals, refunds, beneficiary edits |
| **Trust boundaries** | Do data or permissions cross tenants, orgs, APIs, services, regions, or vendors? | Delegation, partner integrations, outbound data jobs |
| **Intrusion indicators** | Could denied attempts indicate probing, brute force, or escalation? | Login failures, denied API calls, failed admin checks |
| **Resilience** | Could the action impair recovery or erase tracks? | Deleting backups, disabling audits, shortening retention/RTO, editing control plane |
| **Investigative need** | In a future dispute, who needs to prove what? | Who approved, who downloaded, before/after state, who approved exceptions |
| **Applicable obligations** | Are there specific contractual, policy, regulatory, or monitoring commitments? | Sector/regional systems mandating specific trails |

Each action group must map to a **data owner, system owner, and audit/security owner**. Never treat illustrative event lists in this lesson as fixed legal mandates for every organization; obligations must be assessed in context.

### 3.1. Event Priority Tiers

A practical model can classify events into:

| Tier | Interpretation | Enforcement |
|---|---|---|
| **A – Mandatory / critical** | Privileged actions, permission/trust edits, ultra-sensitive data, high impact | Events must persist durably per policy; zero sampling; explicit failure behavior when audit errors occur |
| **B – Policy/context-driven audit** | Medium-risk ops, sensitive data reads, common business mutations | Record per defined purpose/scope and granularity; may aggregate while preserving required accountability |
| **C – Supporting telemetry** | Low-impact technical activity, performance diagnostics | Logs/metrics/traces with tailored sampling and retention; not treated as mandatory audit |

Labels A/B/C are **not an industry standard**; teams may pick different names. "Reading data" can belong in Tier A if touching ultra-sensitive records or bulk downloads, even if "reading public pages" sits in Tier C.

### 3.2. Quick Evaluation Matrix

Ask:

1. Does the action **create, modify, or revoke** a permission, key, policy, or trust config?
2. Does the action **access, move, or destroy** personal or sensitive data?
3. Does the action create **financial, legal, contractual, or hard-to-recover operational impact**?
4. Could the action be abused even when **denied**, requiring forensic records?
5. If no event is logged, is there still a trustworthy way to **attribute responsibility and reconstruct outcomes**?

If answers highlight significant risk, add the action to the audit evaluation catalog and document **why it is mandatory or optional**, rather than leaving choices to individual developer intuition.

## 4. Audit Event Catalog by Category

### 4.1. Authentication, Sessions, and Identity Recovery

| Proposed Event | When Emitted? | Minimum Fields | Reference Priority |
|---|---|---|---|
| `auth.login.succeeded` | Login verified, session created | Subject, client/app, auth method, time, minimized session ref | B |
| `auth.login.failed` | Failed login attempt | Standardized reason code, target account ref if appropriate, minimized origin | B or A by risk |
| `auth.mfa.changed` | MFA factor added/removed or auth conditions edited | Actor, affected subject, change type, outcome | A |
| `auth.password_reset.completed` | Credential reset succeeded | Actor/subject, recovery method, invalidated sessions/tokens | A |
| `auth.account.disabled` | Account locked or disabled | Actor, target, standardized reason, policy, outcome | A |
| `auth.session.revoked` | Session or all user sessions revoked | Actor, target, scope, security epoch / minimized ID | A if high risk |
| `auth.refresh_reuse.detected` | Refresh token reuse/replay detected | Subject/grant ref, detection signal, revocation action | A |

**Never log** passwords, cookies, raw session IDs, access/refresh tokens, OTPs, or recovery codes. High-volume login failures require flood defenses: compact event fields, counters/alerts, and suitable durable recording. Never let attackers fill audit storage via infinite failed logins.

### 4.2. Authorization and Elevated Privileges

| Event | When Emitted? | Extra Context for Explainability |
|---|---|---|
| `iam.role.granted` / `iam.role.revoked` | Role binding changed | Actor, target principal, old/new role, scope, before/after version |
| `iam.policy.updated` | Authorization policy committed | Policy ID/version, approver, affected scope |
| `authz.privileged_action.denied` | Privileged action attempted and denied | Action, resource, principal, decision/policy, safe reason code |
| `iam.service_account.created` | Privileged workload identity created | Workload, environment, scope/owner |
| `iam.impersonation.started` / `ended` | Acting on behalf of someone else began/ended | Real actor, acting-as subject, ticket/reason, expiry, scope |
| `iam.break_glass.activated` | Emergency admin path invoked | Actor, purpose/incident, duration, granted rights, approval if any |
| `iam.privileged_session.ended` | JIT / elevated session terminated | User, resource, removed rights, actual effect |

A PDP `PERMIT` followed by a DB rollback **must never be logged as role granted**. Conversely, `DENY` on high privileges matters even when no data mutated. Audit policies must separate both.

### 4.3. Sensitive Data, Privacy, and Data Lifecycle

| Event | When? | Monitored Risk |
|---|---|---|
| `sensitive_record.accessed` | Accessing ultra-sensitive records per defined criteria | Snooping, out-of-scope access |
| `data.bulk_read.performed` | Bulk reads / anomalous volume exceeding policy threshold | Scraping via paginated list APIs |
| `data.export.requested` | Requesting export job/dataset | Who requested, filters, purpose, destination, label |
| `data.export.completed` / `failed` | File actually created or failed | Job ID, row/byte count, status, data class |
| `data.export.downloaded` | File downloaded/delivered per evidence source | Downloading actor, job/file ref, channel, outcome |
| `data.share.external_approved` | Approving share to external org/region | Purpose, recipient, approval ID, scope, expiry |
| `data.classification.changed` | Raising/lowering dataset/field sensitivity | Who changed, before/after label, basis/approval |
| `data.retention.changed` | Changing retention duration or deletion policy | Scope, version, approver |
| `data.bulk_delete.committed` | Bulk deletion committed | Tenant, scope, actual deleted count, job/ref |
| `backup.restored` / `backup.deleted` | Data backup restored or deleted | Operator, backup ID, scope, outcome |

**Note on data reads:** not every SQL query or page view warrants an individual event. Select granularity per data classification and investigative need: some require per-record access events; others suffice with per-dataset-read events carrying scope, purpose, and count. Where regulations mandate per-record trails, aggregation must not erase accountability.

**Note on file downloads:** issuing a signed URL proves **a link was generated**, not that data was downloaded. Auditing actual downloads requires proxy or storage access logs correlated to principal/job; document limits if providers lack reliable signals.

### 4.4. High-Impact Business Mutations

| Event | Timing and Conditions | Before/After Details to Consider |
|---|---|---|
| `payment.destination.changed` | Payout account/recipient edit committed | Minimized identifier, version, approver |
| `expense.approved` / `rejected` | Valid state transition committed | From/to state, owner, actor, policy |
| `payment.refund.committed` | Refund genuinely committed | Reference, amount, currency, authorization |
| `limit.increased` | Transaction/credit limit raised | Before/after values, actor, approval |
| `order.cancelled` | Order cancellation with business impact | Before/after status, standardized reason |
| `contract.terms.changed` | Critical terms modified | Document version, approver |

Avoid putting **entire contract texts or bank account numbers** into audits. Record IDs/versions, changed field names, and references to protected evidence; if before/after values are needed, mask or encrypt per policy.

### 4.5. Control Plane, Configuration, and Protecting Auditing Itself

| Event | Why Needed? |
|---|---|
| `deployment.production.applied` | Know which pipeline/actor changed running code and when |
| `network.policy.changed` | Detect broadened network paths or lost isolation |
| `security.config.changed` | Trace disabled auth, altered TTLs, or relaxed security rules |
| `secret.rotated` / `key.disabled` | Prove secret/key lifecycle without logging secret values |
| `controlplane.privileged_operation.executed` | Trace cluster/cloud resource changes |
| `audit.collection.disabled` / `enabled` | Detect attempts to silence evidence pipelines |
| `audit.retention.changed` / `audit.events.exported` | Protect logs against unauthorized reads or deletion |
| `backup.policy.changed` / `recovery.test.completed` | Attribute recovery edits and restoration changes |
| `incident.break_glass.used` | Reconcile emergency rights and incident actions |

Without privilege separation, one person could edit IAM, delete deployments, silence audits, and wipe backups. Store these events in a reasonably independent domain protected from the actor generating them.

## 5. Creating an Owned Audit Event Catalog

A catalog acts as **a contract among product, security, platform, audit, and data owners**. Each event specifies:

| Column | Content |
|---|---|
| `event_name` | Stable name accurately expressing **what occurred** |
| `business_action` | Underlying action/flow, endpoint, job, or service |
| `trigger_point` | Command receipt, post-PDP, post-DB-commit, or post-external-confirmation |
| `priority` | Organizational risk tier A/B/C; mandatory or optional? |
| `owner` | Team owning the event and accountable for its semantics |
| `required_fields` | Principal, resource, tenant, decision, outcome, correlation, version... |
| `evidence_source` | Trustworthy source establishing outcome |
| `retention_and_access` | Duration, classification, view/export/delete permissions |
| `failure_behavior` | On write failure: reject, persist outbox, or allow telemetry degradation |
| `validation_tests` | Tests proving accuracy, completeness, and zero secret leaks |

Abbreviated example:

| Event | Trigger | Owner | Tier | Evidence Storage Path |
|---|---|---|---|---|
| `iam.role.granted` | After role update commits | Identity Team | A | Durable audit + tamper-protected store |
| `data.export.requested` | Job durably persisted | Data Platform | A/B | Job transaction/outbox |
| `data.export.completed` | File written and confirmed | Export Worker Team | A/B | Job state/outbox |
| `user.profile.viewed` | Specific profile accessed per policy | Customer Service | B | Quota-bounded access events |
| `cache.hit` | Cache serves hit | Platform | C | Optional metrics/traces |

Priorities above are **examples**, not replacements for policy owners. Keep catalogs versioned and updated on new features, permission edits, data-path changes, or investigative requirements.

### 5.1. Workflow From Threat Model to Catalog

1. **List critical assets:** users/privileges, secrets, classified data, system configs, funds, workflows.
2. **List actions per asset:** create, read, grant, modify, export, share, disable, delete, restore, approve.
3. **Evaluate abuse cases:** curious user snooping; compromised admin granting roles; worker faking events; attacker wiping logs.
4. **Define minimum evidence:** to prove or refute each abuse case, identify needed actor, action, target, authority, outcome, and causality.
5. **Select exact trigger:** pre-check attempt, deny decision, DB commit, or external effect—avoid misleading event names.
6. **Assign mandatory tier:** retention, sampling eligibility, sync requirements, and outage handling.
7. **Assign owners and test:** publish catalog, schemas, tests, missing-event alerts, and change workflows.

Never let logging libraries decide which events exist: libraries cannot tell whether `POST /approve` moves money or `GET /export` leaks sensitive datasets.

## 6. Choosing the Right Audit Event Emission Point

**When to emit** matters as much as **what to emit**. Different layers prove different milestones.

| Emission Point | What It Knows | What It Cannot Prove Alone |
|---|---|---|
| Edge / Gateway | Request arrival, initial auth, endpoint, edge outcome | DB commit, record-level authz inside service |
| Auth service / IdP | Login, MFA, token/session issuance/revocation | Actual business action in downstream apps |
| Authorization PDP/PEP | Permit/Deny, policy version, evaluated principal/resource | Final effect if transaction or side effect fails |
| Domain service | Business guards, action, before/after state | Actual storage download if unconfirmed |
| DB transaction / outbox | Committed mutation and commit-coupled event | Post-commit external processing completed |
| Async worker | Each attempt, idempotency, worker side effects | Whether end user really clicked without delegation proof |
| Cloud / storage / provider audit | Object downloads, IAM/control-plane edits, external txs | Full app business policy absent linking context |

### 6.1. One Command, Multiple Outcomes

Data exports may need:

```text
data.export.attempted     -> Caller requested export
data.export.denied        -> Authorization or policy rejected
data.export.job_accepted  -> Job durably persisted, file not created yet
data.export.completed     -> Full-scope file written
data.export.failed        -> Job failed to produce file
data.export.downloaded    -> Actual download proof from delivery path
data.export.expired       -> File expired / revoked per policy
```

Not every export needs every single event; the catalog defines exact obligations. Crucially, **event names and outcomes must never imply completion before completion occurs**.

### 6.2. HTTP 2xx Responses Are Not Standalone Proof

`202 Accepted` indicates a request entered processing under contract; the job may still fail later. `200 OK` can come from an API proxy layer even if an underlying transaction rolled back due to buggy code. Base audits on **authoritative mutation sources**: committed DB state, provider transaction references, or confirmations inside the owning service.

## 7. Minimum Audit Event Schema

Good event contracts separate **initiator**, **executing workload**, **decision**, **mutation**, and **outcome**.

```json
{
  "schema_version": 1,
  "event_id": "evt-8d72",
  "event_name": "iam.role.granted",
  "occurred_at": "2026-12-03T04:40:23.121Z",
  "actor": {
    "type": "human",
    "id": "user:administrator-17",
    "authn_level": "phishing_resistant_mfa"
  },
  "executing_workload": "iam-service",
  "action": "iam.role.grant",
  "resource": {
    "type": "role-binding",
    "id": "binding-73",
    "tenant_id": "alpha",
    "version_before": 3,
    "version_after": 4
  },
  "target": {
    "principal_id": "user:operator-9",
    "role_id": "billing-approver"
  },
  "authorization": {
    "decision": "Permit",
    "decision_id": "dec-41",
    "policy_version": "iam-policy-v8"
  },
  "outcome": "COMMITTED",
  "correlation_id": "corr-9951",
  "causation_id": "cmd-240",
  "source_service": "iam-service",
  "environment": "production"
}
```

This example shows **no tokens**, secrets, Authorization headers, or full user records are needed—just sufficient facts proving a role grant. Production requires unique IDs, managed schema versions, trustworthy timestamps, and actors derived from verified principals.

### 7.1. Commonly Required Fields

| Field | Why Needed? | Notes |
|---|---|---|
| `event_id` | Deduplication and event identity | Not proof of producer authenticity |
| `event_name`/`schema_version` | Clear meaning and contract version | Never silently alter event-name meaning |
| `actor_id`, `actor_type` | Know initiating identity | User, service, or scheduler |
| `executing_workload` | Know executing component | Separate human actors from services |
| `on_behalf_of` if applicable | Explain delegated actions | Accept only from trusted delegation |
| `action`/`resource`/`tenant` | Define scope | Avoid needless cross-tenant IDs |
| `decision`/`policy_version` if applicable | Explain Permit/Deny | Decision differs from commit outcome |
| `outcome`/`reason_code` | Describe what occurred | Standardized codes; never dump exceptions carrying secrets |
| `occurred_at`/`recorded_at` | Check ordering and lag | Monitor clock skew; never trust client clocks alone |
| `correlation_id`/`causation_id` | Link requests and async jobs | Never use as standalone identity proof |

Pre-auth events lack verified subjects; e.g., failed logins prior to authentication may hold only **claimed subject or minimized signals**, never recorded as "verified user actually did this." Event schemas must support representing **unauthenticated actors** to prevent false attribution.

## 8. Rules Separating Attempt, Decision, and Outcome

Illustrative states:

| Attribute | Sample Value | Meaning |
|---|---|---|
| `phase=ATTEMPT` | `action.attempted` | Caller submitted request, undecided |
| `decision=DENY` | `authz.action.denied` | Policy rejected; no DB write required |
| `decision=PERMIT` | `authz.action.permitted` | Policy allowed; side effect not yet guaranteed |
| `outcome=COMMITTED` | `resource.changed` | Mutation committed in source system |
| `outcome=FAILED` | `job.failed` | Did not complete; include safe reason code |
| `outcome=PENDING_CONFIRMATION` | `payment.sent_to_provider` | No external confirmation yet |
| `outcome=COMPLETED` | `payment.provider_confirmed` | Trustworthy external confirmation received |

Define an **event state machine** or paired events for long-running workflows. Never reuse the exact same `event_id` across distinct retry attempts; each attempt can carry its own ID alongside `command_id` and `job_id`, while the business effect occurs only once.

### 8.1. Denied Events Can Be Crucial

Auditing denials helps catch:

- Unauthorized access probes against sensitive datasets or other tenants.
- Unprivileged attempts to escalate roles.
- Usage of revoked tokens/certificates or wrong audiences on sensitive endpoints.
- Repeated blocked edits to policies, backups, or audits.
- Operations blocked by business state, such as refunding an already-cancelled order.

For high-volume bot denials, enforce **load shedding, controlled aggregation, alerts, and risk-based retention**. Never let "log unlimited failed logins" trigger DoS—yet never sample mandatory individual denials when the audit contract mandates keeping every one.

## 9. Classifying Events by Detail Level and Privacy

Never turn audits into full database mirrors. Granularity should answer **audit questions** with minimal data.

| Action Type | Useful Evidence Level | Avoid Logging |
|---|---|---|
| Role change | Actor, target principal, before/after role/scope, decision, commit | Raw JWTs, secrets, full user profiles |
| Sensitive record view | Actor, resource ID, purpose, timestamp, data class | Copying full record contents |
| Data export | Dataset, normalized filters, classification, row count, approved destination, job ID | Raw CSVs, presigned URLs, per-row PII if unneeded |
| Password change | Account ref, reset method, outcome, revoked sessions | Old/new passwords, reset tokens |
| Amount edit | Record, necessary before/after values, currency, approval | Unrelated sensitive payment fields |
| Bulk delete | Committed count, scope/tenant, batch ID, outcome | Full payloads of deleted rows inside audit logs |
| Secret change | Secret ID, action, version, outcome | Secret values, private keys |
| Audit access | Who searched/exported audits, case/scope, outcome | Re-logging full investigative payloads |

Enforce **field allowlists** instead of serializing full requests:

```typescript
// Pseudocode: only schema-permitted fields pass into audits.
function buildRoleGrantAudit(principal, binding, decision, commandId) {
  return {
    event_name: "iam.role.granted",
    actor_id: principal.id, // server-verified principal
    actor_type: principal.type,
    target_id: binding.principalId,
    role_id: binding.roleId,
    tenant_id: binding.tenantId,
    resource_id: binding.id,
    outcome: "COMMITTED",
    decision_id: decision.id,
    policy_version: decision.policyVersion,
    causation_id: commandId
  };
}
```

**Never** accept `principal`, `decision`, or `binding` unverified from caller JSON. If user-supplied fields like `reason` appear, enforce length limits, format encoding, redaction, and injection defenses to prevent fake log lines.

### 9.1. Classifying Audit Data Itself

Audits link identities, actions, resources, origin addresses, and internal state. Therefore:

- Classify audit stores at the sensitivity of the most sensitive data they carry.
- Encrypt in transit/at rest per requirements with segregated IAM for read, write, and retention admin.
- Define retention, erasure, and investigative holds per policy and obligations.
- Govern audit exports and audit searches/exports of sensitive logs.
- Watch for re-identifiable hashes or metadata; plain hashes never guarantee anonymity.

## 10. Embedding the Event Catalog in Code and Reviews

A catalog sitting in a spreadsheet quickly drifts from code as teams add endpoints. Express event metadata as configuration or schema contracts.

```yaml
events:
  iam.role.granted:
    owner: identity-team
    priority: A
    trigger: after_transaction_commit
    mandatory: true
    fields:
      - event_id
      - actor_id
      - target_principal_id
      - role_id
      - resource_scope
      - decision_id
      - outcome
      - correlation_id
    raw_payload_allowed: false
  data.export.completed:
    owner: data-platform
    priority: A
    trigger: artifact_ready
    mandatory: true
    fields:
      - event_id
      - actor_id
      - executing_workload
      - job_id
      - dataset_id
      - tenant_id
      - row_count
      - outcome
    raw_payload_allowed: false
```

This is an **example manifest**, not an existing project config file. Priorities and field lists require data-owner and security-team approval.

Feature reviews should ask:

1. Which **actions** does the feature add on data/resources?
2. Under the threat model, which forbidden actions might users or workloads **attempt**?
3. Does it change privileges, share data, bulk-export, adjust finances, delete backups, or relax security?
4. Which audit queries resolve complaints: "Who changed it?" "Did it succeed?" "When?" "Why was it allowed?"
5. Are events emitted where **real proof exists**, or merely in HTTP middleware?
6. Do regression tests confirm events survive transaction errors, retries, and producer crashes?

Adding a sensitive API **without updating the event catalog and tests** should block release review.

## 11. Defense in Depth When Emitting and Storing Events

Audit events are **inputs to the audit system** and can be forged. Never blindly trust `event_name` sent by arbitrary producers.

```mermaid
flowchart LR
    U["User / Client"] --> G["Gateway + Authentication"]
    G --> S["Domain Service + Authorization"]
    S --> DB[("Business DB + Audit Outbox")]
    DB --> P["Trusted Publisher"]
    P --> C["Authenticated Audit Collector"]
    C --> A[("Protected Audit Store")]
    A --> Q["Read-only Audit Search / RBAC"]
    Q --> I["Investigator"]
    A --> V["Integrity / Gap Verification"]
    V --> K["Independent Checkpoint"]
```

| Boundary | What to Verify |
|---|---|
| Client → Gateway | Never trust actor, tenant, role, or correlation as authority |
| Gateway → Domain service | Correct token audience, trusted principal; action/resource checked in owning service |
| Service → DB/outbox | Committed-action audits share transaction; errors/denials use dedicated path |
| Publisher → Collector | Workload identity, TLS/mTLS where appropriate, schema, allowed producer, size bounds |
| Collector → Store | Append-only, deduplicate, protect retention/integrity, check gaps and write errors |
| Store → Investigator | Authorize reads by scope, tenant, case, and sensitivity; audit queries |

### 11.1. Outbox for Changes Mandating Auditing

When mutations update DB state and require commit proof, a typical pattern:

```sql
BEGIN;

UPDATE role_bindings
SET role_id = :new_role_id,
    version = version + 1
WHERE id = :binding_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version;

-- If UPDATE did not affect exactly one row: ROLLBACK.
-- Only after confirming valid update:
INSERT INTO audit_outbox
  (event_id, event_name, actor_id, resource_id, resource_version,
   decision_id, outcome, occurred_at)
VALUES
  (:event_id, 'iam.role.granted', :verified_actor_id,
   :binding_id, :next_version, :decision_id,
   'COMMITTED', CURRENT_TIMESTAMP);

COMMIT;
```

This SQL is **illustrative**, not standalone code: apps must check affected row counts, role/scope validity, authorization, transactions, and dedup/idempotency. Critically, a mandatory outbox write failure must roll back the transaction, **never committing privileged mutations while silently dropping audits**.

Publishers ship events post-commit, retry collector errors, and consumers handle duplicates idempotently. While pending dispatch, monitor **backlog/lag** and enforce limits when backlogs saturate. A durable outbox does not mean the event has reached the final audit store yet.

### 11.2. Denied Events and Failed Attempts

Denied commands typically **commit no business transaction**; emit denials along a separate protected audit path. Never insert a denial inside a transaction about to roll back and assume it persists. Under high denial floods, apply bounded throttling/aggregation while retaining mandatory per-policy evidence.

## 12. When Is Sampling or Aggregation Acceptable?

One sampling rule never fits all events.

| Data Type | Reference Strategy | Critical Conditions |
|---|---|---|
| Tier A IAM/key/backup/control-plane changes | Log every event, zero sampling | Durable persistence, gap checks, defined failure response |
| Tier A sensitive exports/deletes/approvals | Log every decision/commit requiring proof | Separate job accepted/completed; protect provenance |
| Tier B sensitive data access | Log per access or aggregate per policy | Never destroy required individual accountability |
| High-volume login failures / denials | Combine critical events, counters, windowed aggregation | Stop floods crashing audits; keep enough investigative detail |
| Tier C cache hits, timings, heartbeats | Metrics, sampled traces/logs | Never represent sampled data as complete audits |

Never treat **fewer log lines** as good event selection. Aggregation requires documented time windows, grouping keys, sources, counts, loss bounds, and reconciliation. For mandatory Tier A events, transport batching must still preserve **every individual traceable event** rather than collapsing them into a counter.

## 13. Special Considerations in Multi-Tenant and Distributed Systems

### 13.1. Tenants and Delegation

A tenant A admin must never read tenant B audits merely by holding app admin permissions. Carry trusted tenant/resource scope from emission through storage and queries.

When support acts for a customer:

```json
{
  "event_name": "support.impersonated_access",
  "actor": "support-agent:17",
  "acting_as": "customer:81",
  "delegation_reference": "case:SC-90",
  "tenant_id": "alpha",
  "resource": "customer:81",
  "action": "customer.profile.read",
  "outcome": "PERFORMED"
}
```

Logging only `customer:81` misattributes blame to the customer. Delegation fields are trustworthy only when support rights, expiry, and approval refs are verified server-side.

### 13.2. Message Retries and Event Ordering

A worker receiving the same event twice may log two "attempts" while executing one "business effect" via idempotency. Maintain:

- `command_id`: initiated action.
- `event_id`: emitted business event.
- `job_id`: async task.
- `causation_id`: command/event directly spawning the next step.
- `aggregate_version`: per-object commit order.
- `attempt_id`: individual worker run where needed.

Never infer causality solely from timestamps due to clock skew, retries, and delayed delivery. When third-party confirmations remain pending, record waiting states and emit completion only on valid proof rather than claiming success at send time.

## 14. Integrity, Completeness, and Reconciliation

Every mandatory event requires:

- **Trusted provenance:** only authorized services emit matching event types via authenticated workload identities.
- **Integrity:** storage restricts edit/delete rights; tamper-evident hashes/signatures or immutable logs per threat model.
- **Completeness:** sequences, outbox offsets, gap detection, reconciling business records against expected event counts.
- **Recoverability:** backups, retention, idempotent replay, and query access during production outages.
- **Accuracy:** outcomes reflect real commits/side effects, not merely HTTP success.

**Tamper-evident does not mean uneditable.** Hash chains work only alongside independently protected checkpoints/anchors; a compromised producer can still emit lies from the start. Cross-source reconciliation (DB history, IAM, providers, object storage) adds another defensive layer.

### 14.1. Reconciling Mandatory Events

For example, every committed increment of `role_binding.version` must correspond to an audit event:

```text
Business transaction:
  binding_id = "binding-73"
  version    = 4
  actor_id   = "user:administrator-17"

Required audit event:
  event_name       = "iam.role.granted"
  resource_id      = "binding-73"
  resource_version = 4

Reconciliation:
  missing event for committed binding version? -> alert and investigate
  duplicate event ID? -> dedupe delivery, preserve attempt telemetry
  audit event without matching commit? -> investigate outcome/provenance
```

Establish which source is authoritative for versions and commits; reconciliation should not falsely treat delayed events as fabricated. Define time windows, allowed lag, retry policies, and breach alerts.

## 15. When Auditing Fails: Action-Specific Fail-Safe Behavior

When collectors or storage fill up, systems must know **which events are prerequisites to proceed**:

| Scenario | Recommended Behavior |
|---|---|
| Granting admin roles, rotating keys, deleting backups where durable audit is mandatory | Reject/refuse commit if mandatory evidence cannot persist |
| Critical business mutations with same-tx outbox | May commit once audit intent commits durably; queue/collector ships later |
| Sensitive data exports failing audit obligations | Hold release or block downloads until policy controls succeed |
| High-volume failed logins | Flood protection, rate limits, controlled aggregation; avoid disk/CPU exhaustion |
| Debug logs or sampled traces | May drop/degrade per policy without blocking critical business flows |

When a mandatory outbox saturates, return an infrastructure error rather than pretending the user lacks permissions. Conversely, when audit infrastructure degrades, never **blindly waive all audit checks** just to stay online. Balance policies per action class upfront and test them.

## 16. Scenario Exercise: Customer Record Export Feature

**Context:** a customer support platform lets staff view tickets inside their tenant. A new CSV export feature runs background jobs writing files to object storage and returning short-lived download links. Admins can grant `tickets.export` to colleagues.

Identify **events requiring auditing** to answer:

1. Who granted export permission, to whom, in which tenant, with what approval?
2. Who requested the export? Which columns and rows fell inside approved scope?
3. When was the job accepted, executed, and completed?
4. Who **actually downloaded** the file, via proxy or signed URL?
5. If the job fails and retries three times, how many times was data exported versus attempted?
6. If a tenant A user probes exporting tenant B, is there denial evidence?
7. If audit storage fails while someone tries granting `tickets.export`, does the grant succeed?

### 16.1. One Event Selection Design

| Event | Trigger and Evidence Source | Reference Tier |
|---|---|---|
| `iam.permission.granted` | Committed `tickets.export` grant + approval/scope | A |
| `data.export.attempted` | Authenticated caller requests export, normalized scope | B |
| `data.export.denied` | PEP/PDP denies by role/tenant/purpose | A/B by data |
| `data.export.job_accepted` | Job durably saved before returning `202` | A/B |
| `data.export.completed` | Worker confirms scoped file written to private store | A/B |
| `data.export.failed` | Worker stops without publishing file | B |
| `data.export.downloaded` | Proxy/storage evidence shows file accessed | A/B |
| `data.export.revoked` / `expired` | File or download capability revoked/expired | B |
| `audit.storage.failure_detected` | Audit capacity or write failure detected | A for control plane |

Adjust tiers to risk. Every event includes actor, executing workload, tenant, dataset/job ID, decision/outcome, correlation/causation, and timestamp. **Never store CSV contents or raw signed URLs.**

### 16.2. Minimal Test Matrix

| Test Case | Input / Scenario | Audit Expectation |
|---|---|---|
| Successful role grant | Authorized admin grants `tickets.export` | Post-commit event with accurate before/after role and scope |
| Denied role grant | Ordinary user tries granting role | Denial with actor/action, zero committed events |
| Spoofed actor | Body sends `actor_id=admin` | Event uses server-verified principal |
| Cross-tenant export | Tenant A user requests B export | Policy denial, zero B files |
| Public page read | GET public product page | No needless Tier A audit; telemetry may sample |
| Export accepted | API returns `202`, job pending | `job_accepted`, zero `completed` yet |
| Export succeeded | Worker finishes writing object | `completed` with scope, row/byte count, and job ID |
| Export failed | Job crashes mid-way | `failed`, zero false `completed` |
| Actual download | User downloads via proxy | Emits only when download source confirms delivery per definition |
| Signed URL only issued | No object storage GET yet | Optional link-issuance event, **never** `downloaded` |
| Job retry | Message redelivered 3 times | Separates attempts from single valid business effect |
| Audit DB rollback | UPDATE + outbox transaction fails | Zero IAM change lacking mandatory event |
| Audit collector down | Outbox has capacity | Persists durably and ships later; tracks lag |
| Outbox full | Cannot record role-grant audit | Denies privileged role change |
| Log injection | User value carries newline/JSON | Never forges distinct event structure |
| Secret in body | Request carries cookie/token/password | Zero raw credentials in audits |
| Cross-tenant audit read | Investigator A queries B events | Denied, zero B metadata leaked |
| Spoofed producer | Unauthorized workload emits `iam.role.granted` | Collector rejects/flags untrusted source |
| Missing required field | Omits required resource ID or outcome | Schema validation rejects |
| Clock skew | Worker lags and events arrive late | Uses resource version/causation without misordering |
| Committed record missing audit | Role edit committed without event | Reconciliation detects and alerts |
| Retention edit | Admin alters retention policy | Separate audit with clear version/approval |

### 16.3. Architecture Review Questions

- Which **mandatory events currently live only in debug logs**?
- Do any events claim "success" before DB commit or external confirmation?
- Do APIs, background jobs, and admin paths emit **consistent evidence** for the same sensitive action?
- Do actor, tenant, resource, and role originate from authoritative sources or client input?
- How do you prove no time gap lets **committed changes** escape **persisted audits**?
- Can investigations separate a job retried 5 times from 5 actual data exports?
- When audits fail to record, which operations reject, which degrade, and why?
- Is evidence sufficient for attribution without storing secrets or full sensitive payloads?

## 17. Pre-Deployment Checklist

- [ ] Inventory covers sensitive assets and actions: authentication, IAM, secrets, data access/export/delete, transactions, and control plane.
- [ ] Identified which **attempt, deny, permit, commit, async completion, and failure** events are required by risk.
- [ ] Audit catalog specifies event name, trigger, owner, schema, retention, priority, and failure behavior.
- [ ] Mandatory events avoid telemetry sampling; aggregations preserve rules and needed evidence.
- [ ] Emitters observe **actual outcomes**; commit events bind to transactions/outboxes or authoritative proof.
- [ ] Actor, workload, delegation, tenant, and resource come from trusted sources, never client claims.
- [ ] Correlation/causation, job/event IDs, and resource versions link async flows and retries.
- [ ] Audits omit raw tokens, cookies, private keys, passwords, OTPs, presigned URLs, and excess payloads.
- [ ] Schema validation, versioning, field allowlists, injection protection, and size caps enforced.
- [ ] Producers, collectors, storage, and audit search use least-privilege IAM separating edit/delete/retention rights.
- [ ] Monitoring covers lag, backlog, gaps, duplicates, integrity verification, and business-state reconciliation.
- [ ] Fail-safe policies defined per mandatory event tier so audit dependencies never open bypass backdoors.
- [ ] Tested denials, rollbacks, retries, concurrency, multi-tenancy, logging outages, tampering, and recovery.
- [ ] New feature reviews mandate assessing impacts on the audit event catalog.

## Key Takeaways

**Identifying events to audit** is an upfront design decision defining **what must be provable later**. Start from assets, action power, abuse paths, and investigative questions; then choose the exact events, emission points, accurate outcomes, and minimal data needed. Strong auditing does not mean logging every HTTP request—it means **never missing meaningful events, never recording false successes, and never letting trails be easily silenced or altered**. Only when every critical feature carries an event contract, owner, lifecycle protections, and thorough tests does a system achieve genuine accountability in secure design.
