# Provisioning Without Audit: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. The Problem: Access Was Granted, Yet Nobody Can Prove Why

In **Identity and Access Management (IAM)**, *provisioning* is establishing identities and access across target systems: creating accounts, assigning groups, granting roles, activating entitlements, setting up service identities, or updating authorization attributes. *Deprovisioning* is stopping or revoking access that is no longer valid, such as disabling accounts, removing roles, or revoking tokens, sessions, or access keys.

**"Provisioning without audit"** is the anti-pattern where a system performs these changes yet **fails to retain trustworthy evidence tracing from business justification and approval decisions to actual target-system state**. An organization may know someone currently holds admin rights, yet cannot answer:

- When the permission was requested, for what purpose, and whether it had an expiration.
- Which person or system initiated the request, who approved it, and under which policy version.
- What command the connector/SCIM sent to the target application and how the target responded.
- Whether the actual permission was applied, modified, revoked, or remains residual.
- When errors or retries occurred, which action was initial and which was a retry.
- Who is accountable for fixing discrepancies when **desired state** diverges from **actual state**.

For example: a system grants `production-admin` to an engineer and logs only `provisioning=success`. When auditors ask whether the person was approved, when the role started, or whether it was removed upon team transfer, the organization has no evidence to answer. A single "success" line does not prove IAM controls work.

This lesson belongs to the **IAM Anti-Patterns** chapter within **Joiner–Mover–Leaver (JML)** identity lifecycle management. It links workforce sources, **IdP**, **SSO**, **SCIM**, **RBAC/ABAC**, service identities, auditing, and the goal of reducing residual access.

After this lesson, you will be able to design an end-to-end audit chain, spot evidence gaps, distinguish technical responses from effective permissions, handle failures/resyncs, protect audit logs, and test to prove grant–revoke workflows are auditable.

## 2. Auditing Provisioning Is More Than Turning On Logging

A useful *audit trail* must link **request → decision → operation → response → verification state**. Ordinary logging might record only HTTP errors, job runtimes, or called function names; it may lack identities, permissions, resources, justification, and outcome proof.

| Concept | Purpose | Sufficient for IAM audit? |
|---|---|---|
| **Application log** | Execution diagnostics, errors, latency | Partial; often lacks business decision links |
| **Authentication log** | Records logins, MFA, SSO, token issuance | Does not explain why the user holds an entitlement |
| **Provisioning operation log** | Records create/modify/delete calls to connectors | Needs request, approval, and target verification added |
| **Access decision log** | Records RBAC/ABAC evaluation results at access time | Valuable, yet does not replace entitlement-change history |
| **Access review record** | Records owner certifying keep/remove decisions | Does not prove decisions applied without execution outcomes |
| **End-to-end audit trail** | Connects who, what, why, when, where, and result | The goal of IAM lifecycle audit design |
| **Reconciliation evidence** | Compares desired vs. actual state; confirms revocation | Essential for catching drift, caches, and connector bugs |

**Auditability** differs from **observability**. Metrics show 99% of provisioning requests ran, traces show which services a request touched, and logs aid debugging. Yet IAM auditing must also explain **who held authority to decide, what effective access exists, and whether target-resource outcomes match policy**.

Not every system yields a single perfect record. Designs can correlate evidence from HR, IGA, IdP, connectors, applications, and SIEM. What matters is **stable correlation keys**, appropriate integrity, and reconstructibility of every change.

## 3. A Scenario: "API Returned Success," Yet Permissions Remain Wrong

Suppose Linh is an operations engineer:

1. **Joiner:** Linh joins the platform team; HR creates a record, IdP creates an identity, and apps receive baseline groups via provisioning.
2. **Temporary request:** Linh needs `prod-operator` for two hours to handle an incident. The shift lead approves, yet the system logs only `ADD_GROUP_SUCCESS` without storing ticket, duration, or approver.
3. **Mover:** Linh transfers to analytics. The old group is not removed because the connector received the change while the app returned a transient error. The workflow still logs "completed."
4. **Leaver:** Linh departs; the IdP is locked, yet a local role and standalone application session remain usable.

An audit-deficient report might look like:

```text
2026-08-04  REQUEST  user=linh       role=prod-operator
2026-08-04  SUCCESS  connector=saas-x  operation=add
2026-10-10  SUCCESS  connector=saas-x  operation=remove
2026-11-01  SUCCESS  idp=disable-user
```

It **does not clarify** whether `SUCCESS` meant queued, HTTP 2xx returned, user lost permissions, or old sessions stopped working.

A more trustworthy tracking sequence:

| Moment | Event | Evidence | Status |
|---|---|---|---|
| Access requested | `GRANT_REQUESTED` | Subject, role, resource, ticket, requester | Received |
| Approved | `GRANT_APPROVED` | Approver, policy version, two-hour limit | Authorized to execute |
| Sent to connector | `PROVISION_SENT` | Correlation ID, target, operation ID | In progress |
| Target responds | `TARGET_ACKNOWLEDGED` | Response code or target task ID | **Unverified** |
| Reconciled | `TARGET_VERIFIED_GRANTED` | Effective role in target application | Grant confirmed |
| Mover | `REVOKE_REQUIRED` | New role, reason, SLA deadline | Must revoke |
| Revoke failed | `REVOKE_FAILED` | Connector error, retry count, owner | Open exception |
| Truly revoked | `TARGET_VERIFIED_REVOKED` | Role, remaining sessions/tokens checked | Complete per criteria |

The difference: **the system separates "requested" from "executed" and "verified effective."** When gaps arise, the audit trail must explicitly record an exception rather than masking it with success.

## 4. Common Gaps When Provisioning Lacks Audit

| Specific anti-pattern | Symptom | Consequence |
|---|---|---|
| Missing requester/approver | Actor shows only as the connector's service account | Cannot prove decision authority |
| Missing request/correlation ID | Each service writes isolated uncorrelated logs | Hard to reconstruct cross-system flows |
| Missing reason and duration | Temporary roles lack tickets or expiry | Temporary access becomes standing privilege |
| Missing before/after state | Only "update user" without what changed | Cannot determine which rights increased/decreased |
| Logging only API responses | HTTP 200/202 treated as effective permission change | Misses async failures, caches, or sessions |
| Never verifying users at targets | IdP groups differ from actual SaaS roles | Residual access after Mover/Leaver |
| Logs stored in ephemeral processes | Pod restarts or job crashes lose events | Loss of change evidence |
| Unprotected logs | Admins can edit or delete evidence | Untrustworthy in investigations |
| Audits logging plaintext passwords/tokens | "Full logging" leaks secrets | Audit store becomes an attack target |
| Unowned exceptions | Revoke fails with nobody accountable | Residual access goes unfixed |
| Unmonitored bypass paths | Admin edits roles directly in console | Target state drifts from IGA workflows |

Good design avoids both extremes: **no logs**, and **dumping full payloads/secrets/PII into logs**. Audits need enough data to explain and verify changes while minimizing unnecessary sensitive exposure.

## 5. Events Requiring Audit at Each Joiner–Mover–Leaver Phase

### 5.1. Joiner — From Authoritative Record to First Access

A new identity typically traverses HR or partner systems, IdP, SSO, and target systems. Audits should capture:

- Event creating or verifying the workforce relationship: source ID, stable person ID, effective timestamp.
- Subject validation outcomes: duplicate matches, missing attributes, identity state.
- Baseline role selection; any exception entitlements requested and who approved them.
- Accounts created in the IdP and apps, target identifiers, and mappings to person ID.
- Assigned groups/roles, policy basis (RBAC/ABAC), and policy version.
- Provisioning commands, responses, and actual permission readback results.

**Auditing user creation without auditing entitlement grants** misses the core risk: a user can be validly created while holding overly broad rights.

### 5.2. Mover — Confirming Both New Grants and Old Removals

When a user changes department, role, or project, record:

- The Mover event and before/after attributes used in policy evaluation.
- Entitlements to **grant**, **keep**, **reduce**, and **revoke**.
- **Separation of Duties (SoD)** conflict check results.
- Approval or automated role basis per change type.
- Direct grants and permissions inherited from groups/roles.
- Evidence of removing old roles at target resources, handling sessions or tokens as needed.

Logging `GROUP_ADDED` without `OLD_GROUP_REMOVED` and target verification leads to **privilege creep** across transfers.

### 5.3. Leaver — Revocation Must Be Provable

Auditing must start from **when the relationship is authorized to terminate**, not merely when a batch job runs. Key milestones:

- Leaver event from a trusted source with explicit time-zone `effectiveAt`.
- IdP identity disabling, SSO state, and appropriate session handling.
- Deactivation via SCIM/provisioning in integrated applications.
- Local accounts, secondary admin principals, direct grants, tokens, API/SSH keys, certificates, and vault/PAM rights.
- Target application permissions reconciled; owned exceptions with deadlines.
- Handover of app/role/workload ownership if the departing person was an owner.

An `idpUser.status=DISABLED` line is **insufficient** when SaaS accounts or standalone tokens stay active. The audit trail must show which systems remain unverified and follow-up remediation status.

### 5.4. Periodic Reviews and Other Lifecycle Events

Beyond JML, audit **access certification** decisions, JIT expirations, owner changes, contract terminations, credential rotations, and security exceptions. These may require provisioning or deprovisioning even when HR emits no new event.

## 6. Architectural Layers Producing an End-to-End Audit Trail

```mermaid
flowchart TD
    HR[HR / contract source] --> EVT[JML event with sourceEventId]
    EVT --> IGA[IGA / lifecycle orchestrator]
    REQ[Access request / ticket] --> IGA
    OWNER[Manager / resource owner / risk reviewer] --> IGA
    IGA --> POLICY[RBAC / ABAC / SoD / expiry]
    POLICY --> DECISION[Decision and operation ID]
    DECISION --> IDP[IdP / groups / accounts]
    IDP --> SSO[SSO / MFA / sessions]
    DECISION --> SCIM[SCIM / API connectors]
    DECISION --> PAM[PAM / PIM / privileged access]
    SCIM --> TARGET[SaaS / cloud / DB / apps]
    PAM --> TARGET
    IDP --> TARGET
    TARGET --> RECON[Reconcile actual vs desired]
    RECON --> IGA
    EVT --> EVIDENCE[Audit pipeline / event store]
    IGA --> EVIDENCE
    POLICY --> EVIDENCE
    IDP --> EVIDENCE
    SCIM --> EVIDENCE
    PAM --> EVIDENCE
    RECON --> EVIDENCE
    TARGET --> EVIDENCE
    EVIDENCE --> SIEM[Monitoring / investigation / audit]
```

Each system has distinct accountability:

| Component | Appropriate evidence | What not to assume |
|---|---|---|
| **HR/contract source** | Employment relationship, roles, JML effective timestamps | HR knows every SaaS account |
| **IGA/lifecycle orchestrator** | Requests, reasons, approvals, workflow state, deadlines | Workflow completion means target rights are right |
| **IdP/SSO** | Accounts, groups, authentication, IdP sessions, MFA | SSO controls all standalone sessions/tokens |
| **SCIM/API connectors** | Commands sent, response codes, task IDs, retries/failures | HTTP 2xx proves user lost access |
| **RBAC/ABAC policy engine** | Entitlement basis, attributes, policy version, decision | Decisions are always enforced accurately and promptly at target |
| **PAM/PIM** | Activations, approvals, privileged sessions, expirations | Eligible roles or old sessions definitely ended |
| **Applications/resources** | Actual accounts/roles, direct grants, sessions, tokens, action logs | Target shares IdP schema and semantics |
| **Reconciliation** | Desired/actual state, drift, grant/revoke verification | Single snapshot catches all out-of-band changes |
| **Audit store/SIEM** | Correlation, alerting, log preservation | Can fabricate missing upstream evidence |

**A SIEM cannot fix audit gaps merely by collecting larger volumes of logs.** If upstream systems omit request IDs, approvers, or actual entitlement state, fix instrumentation and data contracts at the source.

## 7. Designing Audit Events: Minimum Questions to Answer

A well-structured event should answer:

1. **Who?** Subject receiving access, requester, approver, and executing service principal (which may differ).
2. **What?** Create user, assign role, remove group, disable account, revoke token, change ABAC condition, or rotate secret.
3. **Where?** Tenant, environment, application, resource, role/entitlement ID, and target account.
4. **Why?** Source event, ticket, business justification, policy version, JML type, or incident.
5. **When?** Business effective timestamp, command dispatch, response, and target verification timestamps.
6. **In what chain?** Cross-service correlation ID, operation ID, unique event ID, causation link, or retry attempt ID.
7. **With what outcome?** Requested, approved, sent, acknowledged, verified, rejected, failed, retrying, or exception.
8. **Who owns next steps?** System owner, exception handler, SLA, and deadline.

### Separating IDs to Avoid Conflating Events

| ID | Meaning |
|---|---|
| `sourceEventId` | Event identifier from HR/contract or origin source |
| `correlationId` | Links all actions belonging to one workflow/request |
| `eventId` | Unique identifier for a single audit record |
| `operationId` | Logical change to execute, e.g., "remove role X from user Y on target Z" |
| `attemptId` | Each dispatch/retry attempt of an operation to a connector |
| `causationId` | Which event directly triggered the current event |
| `targetRequestId` | ID returned by the target system to correlate its own audit logs |

One `operationId` may have multiple `attemptId`s due to retries while still representing **one logical change goal**. Distinct `eventId`s per record enable deduplication under asynchronous delivery.

### Sample JSON Audit Event

This is an **illustrative internal schema**, not a mandatory structure of SCIM or any IAM vendor:

```json
{
  "eventId": "evt-20317",
  "eventType": "ENTITLEMENT_REVOKE_VERIFIED",
  "eventVersion": 1,
  "occurredAt": "2026-11-01T10:02:31Z",
  "recordedAt": "2026-11-01T10:02:33Z",
  "source": "iam-reconciliation",
  "sourceEventId": "hr-mover-881",
  "correlationId": "jml-881-mover",
  "causationId": "evt-20309",
  "operationId": "op-remove-crm-export-881",
  "attemptId": "attempt-03",
  "subject": {
    "personId": "person:881",
    "targetAccountId": "crm-user:584"
  },
  "actor": {
    "type": "WORKLOAD",
    "id": "svc:iam-reconciler"
  },
  "resource": {
    "system": "customer-crm",
    "entitlementId": "customer-export"
  },
  "reason": "ROLE_CHANGED",
  "policyVersion": "access-policy-v12",
  "decisionRef": "approval-448",
  "expectedState": "ABSENT",
  "observedState": "ABSENT",
  "outcome": "VERIFIED",
  "verificationMethod": "TARGET_ROLE_READBACK",
  "targetRequestId": "crm-change-924",
  "ownerId": "team:crm-operations"
}
```

`occurredAt` and `recordedAt` can differ due to queues, networks, or clocks. Preserve explicit UTC/offsets during analysis; **never alter historical timestamps** to hide latency. If a target offers no readback or session revocation, `outcome` must reflect actual proof level rather than falsely asserting `VERIFIED`.

## 8. How to Record "Before/After" Without Leaking Sensitive Data

Audits often need to show what permissions changed, yet must avoid logging full user objects, all HR fields, or verbatim tokens. Example:

```json
{
  "eventType": "GROUP_MEMBERSHIP_CHANGED",
  "subjectId": "person:881",
  "target": "idp:main",
  "change": {
    "field": "groupMembership",
    "removed": ["group:prod-operator"],
    "added": ["group:analytics-reader"]
  },
  "policyVersion": "rbac-v12",
  "outcome": "APPLIED_PENDING_VERIFICATION"
}
```

Principles:

- Record **stable IDs**, action types, and the minimum delta needed to reconstruct decisions.
- Never log passwords, access/refresh tokens, private keys, cookies, MFA recovery codes, or verbatim secrets.
- Minimize personal data: omit national IDs, addresses, health details, and irrelevant attribute values.
- If sensitive values must be compared, use controlled change markers like secret versions, credential IDs, or properly designed safe fingerprints; **never assume unsalted hashes are safe for all data**.
- Separate permission to view **audit metadata** from permission to view payloads containing personal data; enforce access checks on both queries and exports.
- Define retention periods and deletion mechanisms per security, privacy, and legal policies.

For **ABAC**, store the policy version and permitted decision attributes—such as `projectMembership=inactive`—instead of snapshotting entire HR profiles. Balance decision context against data minimization.

## 9. Workflow States: Never Equate Dispatch With Outcome

A provisioning/deprovisioning workflow can track states:

| State | Meaning | Considered complete at target? |
|---|---|---|
| `REQUESTED` | Request submitted for processing | No |
| `AUTHORIZED` | Passed policy/approval | No |
| `QUEUED` | Operation persisted in durable queue | No |
| `SENT` | Command dispatched to connector or API | No |
| `TARGET_ACKNOWLEDGED` | Target responded confirming receipt/processing | **Not necessarily** |
| `TARGET_APPLIED_UNVERIFIED` | Applied response received, not yet reconciled | Insufficient for controls requiring proof |
| `VERIFIED_GRANTED` | Target confirmed desired entitlement is present | Yes, within test criteria |
| `VERIFIED_REVOKED` | Target confirmed removed entitlement is gone | Yes, within test criteria |
| `FAILED_RETRYABLE` | Transient error requiring retry | No |
| `EXCEPTION_OPEN` | Unverifiable; requires owner/escalation | No |
| `NOT_APPLICABLE` | Confirmed target holds no relevant account/access | No action needed |

An HTTP `202 Accepted` typically means only that the request was queued for later processing; even `200 OK` requires checking endpoint semantics and eventual consistency. For high-privilege revocations, also reconcile sessions, tokens, or permission caches if those paths can stay active.

Never leave `EXCEPTION_OPEN` silent indefinitely. Each exception needs a target, reason, owner, SLA deadline, attempt evidence, and escalation route.

## 10. Asynchronous Events, Retries, and Audit Consistency

Cross-system provisioning is not a single ACID transaction. Common failure modes include:

- HR delivers the same Leaver event multiple times.
- A connector times out after the target **already applied** the change, triggering a retry.
- An API returns success while reconciliation discovers sync failed.
- A service crashes right after calling the API before writing its success log.
- Two Mover events arrive out of order or collide with an access request.
- Manual SaaS console edits create drift from desired state.

### 10.1. Idempotency and Correlation

Every logical change should carry a durable `operationId` so retries do not create duplicate users or grants. Targets may support idempotency keys; if not, the orchestrator must inspect before/after state and handle the specific operation safely. **Never assume every provisioning API has idempotent semantics.**

All attempts—including retries and failures—must link to the same operation. Discarding error logs and keeping only the final success blinds auditors to how long the user held wrong permissions or how long connectors were broken.

### 10.2. Transactional Outbox for Database-Backed State Changes

When a workflow updates state in a relational database, use a **transactional outbox**: write the state change and outbound audit event in the same transaction; an independent publisher reads the outbox and forwards to the message broker/audit pipeline. This prevents committing state while dropping events on a crash.

```text
BEGIN DATABASE TRANSACTION
  UPDATE access_requests
     SET state = 'AUTHORIZED'
   WHERE request_id = :requestId;

  INSERT INTO audit_outbox (
      event_id, correlation_id, event_type, payload, created_at
  ) VALUES (
      :eventId, :correlationId, 'GRANT_AUTHORIZED', :redactedPayload, :now
  );
COMMIT

Outbox publisher:
  - read unforwarded records
  - deliver to audit/event pipeline
  - mark forwarded after proper acknowledgment
  - retry on failure; consumers deduplicate by eventId
```

This is **pseudocode**, not runnable SQL. An outbox guarantees consistency only **within the local database**; it does not create atomic transactions across HR, IdP, SCIM, and SaaS. Downstream receivers must still handle duplicates, disconnects, and uncertain states.

### 10.3. Audit Before and After Target Mutations

Before invoking a grant/revoke API, durably persist the request and `PROVISION_DISPATCHED` event. After the response, record status and target IDs. If it is uncertain whether the target applied the change, mark the state **uncertain/reconciliation required**—never invent "success." Target reconciliation confirms the outcome.

### 10.4. Do Not Depend on Non-Existent Global Ordering

In distributed systems, events may arrive out of absolute chronological order. Use `correlationId`, `causationId`, object versions, or per-principal/per-target sequences where supported. Clock synchronization aids analysis, yet never replaces version checks under concurrent updates.

## 11. SCIM and Connectors: Auditing Both Sides

SCIM manages users and groups according to operations the application implements. Example user-disable request:

```http
PATCH /scim/v2/Users/281
Content-Type: application/scim+json
Authorization: Bearer <token-placeholder>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

Payload is illustrative and the token is a placeholder. Audits must record **target user ID, the `active` modification, correlation ID, and outcome**, never the bearer token. Depending on the app, `active=false` may block new logins without killing active sessions, API keys, or local permissions. Connector audits and target verification must therefore complement each other.

When applications lack SCIM or endpoints to inspect all entitlements:

- Create owned manual tasks or custom connectors recording the operator and evidence.
- Define SLA deadlines and verification confidence levels.
- Document residual risk from uncheckable sessions, tokens, or local roles.
- Plan API/provisioning integration or compensating controls for legacy systems.

**Never log `VERIFIED_REVOKED` when the system lacks a real way to verify access ceased.** Record an unverified status and an owned exception instead.

## 12. RBAC/ABAC, SoD, and Auditing Authorization Decisions

Most permissions should not be granted merely because a user asked. The authorization engine must verify:

1. Valid, active identity for the user or workload.
2. Role/entitlement matches current role baseline or an approved exception request.
3. Resource scope, environment, and ABAC conditions align.
4. No SoD conflicts or policy-violating self-approvals.
5. Application/data owner approval where required.
6. Time bounds or JIT/PAM/PIM controls for high privileges.

Audits should record **evaluated rules, policy version, minimally allowed inputs, and decision outcome**. When role mappings change later, historical decisions must remain reconstructible under the policy version active at grant time.

Example denial event:

```json
{
  "eventType": "ACCESS_REQUEST_DENIED",
  "subjectId": "person:881",
  "resourceId": "finance:payments",
  "entitlementId": "payment-approver",
  "decision": "DENY",
  "reasonCode": "SOD_CONFLICT",
  "policyVersion": "sod-rules-v6",
  "requestId": "REQ-6221",
  "decisionActor": "svc:policy-engine"
}
```

This is not a full product log. Sensitive workforce/device attributes should be persisted only when needed under strict access controls.

## 13. Service Accounts and Non-Human Identities: Who Authorized Machine Access?

In modern environments, a large share of provisioning targets **workload identities**: service accounts, service principals, managed identities, CI jobs, Kubernetes service accounts, and API tokens. These are non-human, yet still demand auditing.

Anti-pattern example: an engineer creates a pipeline service principal, attaches `subscription-owner`, saves the secret in CI, and leaves the team. Without owners and audits, nobody knows who escalated privileges, why, where it is used, or whether credentials were revoked.

For workloads, audit:

- `workloadId`, host system, environment, associated repository, or deployment.
- Business owner, technical owner, creator, and permission approver.
- Entitlements, scope, role/policy version, validity window, or review cycle.
- Trust relations for OIDC federation/managed identities: issuer, subject/audience, and trust constraints.
- Credential issuance/rotation/revocation by identifier or version—**never plaintext secret values**.
- Permitted workload actions, credential issuance sources, and target activity audits.
- Owner handovers on staff Mover/Leaver; revoke personal access without blindly deleting live production workloads.

**Short-lived credentials do not solve underlying permission auditing.** A workload can keep minting new tokens if trust and roles are overly broad; audit both **eligibility to mint credentials** and **effective token permissions**.

## 14. Security Audit Design: Preservation, Scoping, and Monitoring

### 14.1. Protecting Integrity

People authorized to assign roles must not automatically have rights to edit or delete audit trails of their own actions. Based on risk, use append-only storage, properly configured immutable/WORM storage, write-once policies, separation of duties, and alerts on logging config changes.

"Immutable" depends on **actual platform capabilities and configuration**, not naming a bucket "immutable." Verify who can modify policies, remove retention locks, stop collectors, or delete logs before forwarding.

### 14.2. Pipeline Availability and Reliability

Audit pipelines face backlogs, network drops, full disks, or attacks. Implement durable queues, retries, deduplication, backups, drop alerts, maximum acceptable lag, and recovery tests. For sensitive privileged actions, policy must specify **whether grants proceed when audits fail to record**; often operations should deny or route through governed break-glass paths to avoid untraceable changes.

**Fail-closed** designs must balance availability and emergency recovery; never lock out outage recovery because an external audit sink is down. Break-glass mechanisms require alternate logs/evidence, alerting, and post-incident review.

### 14.3. Minimizing and Protecting Personal Data

Audits frequently include users, roles, and activities. Enforce query authorization, encryption in transit/at rest, key management, retention policies, export controls, and applicable legal checks. Never treat audit logs as a secondary HR database.

### 14.4. Detecting Disabled Logging or Tampered Audit Paths

Alert when active connectors emit zero events, audit exporters stop, agents lose write permissions, log retention shrinks, or target-app feeds go dark. **Zero events** is not **zero changes**; monitor source completeness continuously.

## 15. Reconciling Desired State vs. Actual State

Audit trails capture only workflow-driven changes. If someone edits permissions directly in a cloud console or SaaS app, IAM may have no `GRANT_REQUESTED` event. An independent loop is therefore required:

1. Compute **desired entitlements** from HR/IGA/IdP and policies.
2. Read **actual entitlements** and effective permissions from apps/cloud/DB/PAM.
3. Compare to find **missing grants, unexpected grants, lingering access, and unmapped accounts**.
4. Correlate differences with lifecycle events, valid requests, or out-of-band actions.
5. Open findings with owners, sensitivity, deadlines, evidence, and remediation actions.
6. Re-query targets after remediation to confirm resolution.

Example:

```text
Person: person:881
Target: customer-crm
Desired entitlement: customer-read
Actual entitlements: customer-read, customer-export
Drift: unexpected customer-export
Owner: crm-data-owner
Action: revoke unexpected grant
Verification: target readback + session/token assessment
```

One subject can hold the same permission via multiple paths: direct groups, nested groups, inherited roles, and direct grants. Reconciliation must inspect **effective access**, not merely whether one specific group was removed.

## 16. SQL Queries to Detect Audit Gaps

Assume illustrative tables `iam_operations`, `audit_events`, `target_grants`, `people`, and `approvals`. SQL uses PostgreSQL-like syntax; table/column names are **not a standard schema**.

### 16.1. Operations Lacking Decision/Approval Events

```sql
SELECT o.operation_id, o.subject_id, o.entitlement_id,
       o.target_system, o.created_at
FROM iam_operations o
LEFT JOIN audit_events e
  ON e.operation_id = o.operation_id
 AND e.event_type IN ('GRANT_AUTHORIZED', 'REVOKE_AUTHORIZED')
WHERE o.state IN ('SENT', 'TARGET_ACKNOWLEDGED', 'COMPLETED')
  AND e.event_id IS NULL;
```

These are **candidate audit gaps**, though baseline rights may be auto-granted by policy without manual approvers. Verifiable decision events or policy bases are still required in place of manual `GRANT_AUTHORIZED`.

### 16.2. Dispatched Commands Lacking Target Verification

```sql
SELECT o.operation_id, o.target_system, o.subject_id,
       o.entitlement_id, o.state, o.last_attempt_at
FROM iam_operations o
WHERE o.state IN ('SENT', 'TARGET_ACKNOWLEDGED',
                  'TARGET_APPLIED_UNVERIFIED')
  AND o.last_attempt_at < CURRENT_TIMESTAMP - INTERVAL '15 minutes';
```

Fifteen minutes is an illustrative alert threshold. Calibrate by SLA, target consistency model, and risk; do not assume failure if an application legitimately processes asynchronously.

### 16.3. Leaver Accounts Retaining Active Grants

```sql
SELECT p.person_id, p.terminated_at,
       g.target_system, g.entitlement_id, g.observed_at
FROM people p
JOIN target_grants g ON g.person_id = p.person_id
WHERE p.employment_status = 'TERMINATED'
  AND p.terminated_at <= CURRENT_TIMESTAMP
  AND g.actual_state = 'ACTIVE';
```

Results require immediate **Leaver** handling rather than waiting for periodic reviews. Verify actual-state freshness, accurate account links, and token/session coverage.

### 16.4. Active Permissions Lacking Corresponding Grant Audits

```sql
SELECT g.subject_id, g.target_system, g.entitlement_id, g.observed_at
FROM target_grants g
LEFT JOIN iam_operations o
  ON o.subject_id = g.subject_id
 AND o.target_system = g.target_system
 AND o.entitlement_id = g.entitlement_id
 AND o.action = 'GRANT'
WHERE g.actual_state = 'ACTIVE'
  AND o.operation_id IS NULL;
```

These may reflect **out-of-band grants**, legacy data, or missing mappings rather than guaranteed unauthorized access. Investigate owners, grant sources, role inheritance, and policies before revoking.

### 16.5. Revoke Decisions Lacking Verified Revocation

```sql
SELECT o.operation_id, o.subject_id, o.target_system,
       o.entitlement_id, o.state
FROM iam_operations o
WHERE o.action = 'REVOKE'
  AND o.state NOT IN ('VERIFIED_REVOKED', 'NOT_APPLICABLE')
  AND o.created_at < CURRENT_TIMESTAMP - INTERVAL '30 minutes';
```

The time threshold is illustrative. High privileges demand tight deadlines and escalation; slow targets require owned exceptions with compensating controls.

## 17. Alerting and Metrics: Audits Must Drive Action

High-value alerts include:

- High-privilege grants lacking traceable decision/approval/policy basis.
- Target roles appearing without valid operations or granted out-of-band.
- Overdue revocations or targets showing active permissions post-Leaver/Mover.
- Workflows marked `COMPLETED` without `TARGET_VERIFIED_*` on high-risk targets.
- Self-approvals or SoD conflicts lacking independent reviewers.
- Connectors emitting no events, stopped audit exporters, or abnormal retry spikes.
- High denial rates, sudden policy edits, or roles expanded outside change windows.
- High-privilege service accounts lacking owners or owned by departed creators.

KPIs should separate **coverage, evidence quality, and revocation effectiveness**:

| KPI | Interpretation |
|---|---|
| **Audit coverage** | % of IAM actions and target systems emitting mandatory audit fields |
| **Traceability rate** | % of grants/revokes linked to source event, decision, operation, and outcome |
| **Verified completion rate** | % of reconcilable operations reaching target-verified status |
| **Unattributed change count** | Target changes unlinked to valid requests or policy sources |
| **Revocation latency** | Time from revocation trigger until target effective permissions cease |
| **Audit pipeline delay/loss** | Lag, backlogs, dropped events, or abnormally silent log sources |
| **Exception age** | Age and overdue rate of provisioning/reconciliation exceptions |
| **Sensitive logging findings** | Audit/log instances leaking tokens, secrets, or excess PII |

An increase in "unattributed changes" after onboarding a new connector often reflects **better visibility**, not necessarily sudden malicious activity. Interpret metrics alongside inventory scope and data quality.

## 18. Testing: Proving Audits Work Even on Failure Paths

Testing only a happy-path user creation is insufficient. Build controlled test cases:

| Test case | What to prove |
|---|---|
| Joiner user + baseline role | HR source → policy decision → connector → target fully traceable |
| Sensitive role needing approval | Approver/SoD, justification, duration, and policy version recorded |
| Mover removing old role | Revoke operation and actual state confirm permission removal |
| Leaver with local/SCIM accounts | Every target has outcome; unverified ones open exceptions |
| Connector returns `202 Accepted` | Workflow does not mark verified before target applies change |
| API timeout after target mutated | Idempotent retry, all attempts audited, no duplicate grants |
| Service crashes after committing state | Outbox/queue events still forward or get recovered |
| Duplicate and out-of-order HR events | Version/correlation rules prevent erroneous re-granting |
| Admin edits role directly in SaaS | Reconciliation opens owned finding with audit evidence |
| Audit sink temporarily unavailable | Alerts, retries, or policy actions trigger without silent loss |
| Proving token/session revocation | Verification matches platform capability, not merely group removal |
| Inspecting logs for secrets/PII | No plaintext credentials or unnecessary attributes |
| Service owner is a Leaver | Owner handed over, personal rights revoked, workload unbroken |

**Test inputs** should use test identities and test credentials—never a departed employee's real account outside authorized procedures. For apps unable to expose effective permissions, document confidence limits, compensating controls, and upgrade backlogs.

## 19. Implementation Roadmap from "Zero Audit"

### Phase 1 — Inventory Permission-Change Entry Points

Catalog HR sources, IdP, SSO, IGA, SCIM, cloud, databases, SaaS, PAM, and service identities. Identify every API, job, script, or manual task able to create, edit, or remove access—not only paths run by the IAM team.

### Phase 2 — Unify Data Model and Correlation

Standardize stable person/workload IDs, resource/entitlement IDs, operation IDs, request IDs, event IDs, and policy versions. Standardize `REQUESTED → AUTHORIZED → SENT → ACKNOWLEDGED → VERIFIED` plus failure/exception states with clear semantics.

### Phase 3 — Start With High-Risk Privileges

Prioritize IAM/cloud admins, production, sensitive data access, secret-creation rights, and third-party access. Mandate justifications, authorized approvals, appropriate TTL/JIT, and target evidence.

### Phase 4 — Harden Durability and Reliability

Add transactional outboxes or durable event pipelines, retries, and deduplication; route logs to protected, access-controlled, monitored storage. Verify completeness, event loss, lag, and clock/identity-mapping reliability.

### Phase 5 — Reconcile Target State

Implement actual-state queries, drift detection, and out-of-band grant checks. For manual-only targets, require owned tickets with evidence and integration plans. Never report "100% audited" while unmonitored paths remain.

### Phase 6 — Connect to JML and Access Reviews

Test Joiner, Mover, Leaver, rehire, contractor end, and owner changes. Link access review campaigns to grant removals and target verification; convert discovered gaps into owned backlog items.

### Phase 7 — Continuous Operations

Monitor KPIs and audit-pipeline alerts, periodically audit log read/delete permissions, and run provisioning incident drills. Periodically sample high-risk entitlements end-to-end: **who requested, who approved, which policy applied, what changed, how the target responded, and current effective access**.

## 20. Acceptance Checklist

- [ ] Every grant/revoke request carries durable IDs and explicit subject and resource.
- [ ] Business basis, policy decision, owner/approval when needed, and suitable duration exist.
- [ ] Full auditing covers Joiner, Mover, Leaver, and reviews—not just SSO logins.
- [ ] IdP, SCIM/connectors, PAM/PIM, and targets correlate via operation/correlation IDs or trusted mappings.
- [ ] Clear distinction between sent, target acknowledged, target applied, and target verified.
- [ ] Retries/timeouts never duplicate grants or erase failure trails.
- [ ] Reconciliation covers direct grants, nested groups, local roles, and tokens/sessions by risk tier.
- [ ] Out-of-band changes trigger detection and investigation workflows.
- [ ] Workloads, service principals, contractors, and exceptions have owners and lifecycles.
- [ ] Audit logs exclude plaintext secrets/tokens and excessive personal data.
- [ ] Audit pipelines are protected and monitored for availability, access, integrity, and retention.
- [ ] Every unverified exception has an owner, deadline, escalation, and remediation path.
- [ ] End-to-end test evidence covers grants and Mover/Leaver revocations.

## 21. Self-Check Scenarios

**Scenario A.** The IdP logs "user created," and the SaaS app also has the user. The company claims Joiner auditing is complete. What is missing?

**Answer:** Identity verification source, granted roles/entitlements, justification/approval, operation/correlation IDs, effective target permissions, and any exceptions. Logging user creation alone is insufficient.

**Scenario B.** SCIM PATCH returns HTTP 200 and the system logs `REVOKE_SUCCESS`. The user still holds an old app session. What is the accurate conclusion?

**Answer:** The command succeeded per API semantics, yet did not prove all access paths ceased working. Sessions/tokens and target permissions must be verified per policy.

**Scenario C.** A Leaver event arrives twice and the connector sends two identical requests. Audits show two `SENT` events. Is this always a security bug?

**Answer:** Not necessarily: event delivery may be at-least-once. Maintain stable operation IDs, idempotent handling, separate attempt records, and verify no erroneous permission state resulted.

**Scenario D.** A developer grants `admin` directly in the cloud console, bypassing IGA. The audit pipeline ingests only IGA logs. How is this detected?

**Answer:** Ingest cloud/application audits and run desired-vs-actual reconciliation; raise findings for changes lacking valid approval basis.

**Scenario E.** Operations wants to log full HTTP provisioning payloads, including bearer tokens, to simplify debugging. Should this be allowed?

**Answer:** No. Redact credentials and minimize personal data; store metadata, IDs, required changed attributes, status, and safe request IDs.

**Scenario F.** A revoke API times out, yet a follow-up query shows the role is gone. Should the timeout record be deleted to make dashboards look cleaner?

**Answer:** No. Keep the timeout, retry attempts, reconciliation outcome, and verification timestamp; audits must faithfully reflect reality.

**Scenario G.** A service account retains high rights after its creator departs. IAM plans to delete the account immediately to close the finding. Is that safe?

**Answer:** Evaluate owner, workload, and dependencies first; revoke personal rights, hand over the workload, and reduce/rotate credentials appropriately. If abuse or urgent risk exists, follow incident response.

**Scenario H.** An organization logs 100% of requests, yet 25% of SaaS outcomes cannot be verified. Can it claim complete provisioning auditing?

**Answer:** No. Request logging coverage does not equal end-to-end auditability. Surface unverified zones, owners, residual risks, and connector/reconciliation improvement plans.

## Conclusion

**Provisioning without audit is an IAM anti-pattern because the organization cannot prove a permission was granted or revoked for the right person, reason, policy, and time.** A trustworthy identity governance system connects **JML sources → requests and decisions → IdP/SSO/SCIM/PAM → actual target state → audit evidence** using stable identifiers and correlation keys. RBAC/ABAC, access reviews, service accounts, and Leaver workflows genuinely curb residual access only when decisions are **enforced, reconciled, and verifiably recorded**. Audits must be thorough yet privacy-conscious, integrity-protected, and alert on pipeline gaps; the ultimate goal is explaining and proving every access change, including failures.
