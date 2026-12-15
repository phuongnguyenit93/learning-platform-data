# Auditing Break-Glass Access

## Learning Objectives

After completing this lesson, learners can:

1. Explain what **break-glass access** is, when it is valid, and why it is an **emergency privileged access** mechanism rather than a shortcut bypassing all authorization.
2. Identify the activator, approver, executor, principal/workload, action, resource, tenant, and emergency context to build a **traceable audit trail**.
3. Distinguish **activation request – authorization decision – active session/grant – privileged operation – execution outcome – revocation – post-access review**; never equate `PERMIT` with a succeeded action.
4. Design audit events ensuring completeness, immutability/tamper-evidence, durability, privacy, retention, and viewer access control via PEP/PDP.
5. Handle **IdP/SIEM/audit sink outages**, TTL/JIT, MFA, separation of duties, tenant isolation, background jobs, replays, and race/revocation conditions without silently failing open.
6. Build TypeScript models, SQL transaction/outbox patterns, diagrams, detectors, investigation runbooks, checklists, and test suites for a break-glass management system.

## 1. What Is Break-Glass and Why Does It Require Special Auditing?

**Break-glass** is a special mechanism allowing an authorized subject to perform **emergency actions** beyond normal privileges within **controlled scope, duration, and conditions**. The name borrows from “breaking the glass in an emergency”: used when the cost of inaction is high enough, not as a convenient admin mode.

Example in a multi-tenant SaaS platform:

```text
Tenant North
  user:lan       owner document:D42, editor@North
  user:mai       incident responder@North, NOT owner of D42
  document:D42   contains critical recovery config, status=locked

Tenant South
  user:hoa       owner document:D99, editor@South
  document:D99   private, classification=restricted

Incident INC-442:
  North accidentally locked the entire ACL of document:D42,
  normal approval workflow is unavailable.

Break-glass request BG-442:
  operator = user:mai
  tenant   = North
  resource = document:D42
  actions  = [document:acl:repair, document:read:recovery-metadata]
  reason   = INCIDENT_RECOVERY
  incident = INC-442
  expires  = 15 minutes after activation
```

Mai **lacks permission to edit D42's ACL in normal mode**. A valid break-glass grant can temporarily let Mai restore D42's ACL in North, yet **does not** grant reading D99@South, exporting all documents, creating admin API keys, deleting audits, or keeping a session after expiration.

**Auditing break-glass** encompasses all trustworthy evidence of **who activated emergency access, why, under what authority, what they did, on which resources, actual outcomes, how access expired, and who conducted post-access review**.

> Key focus: both **runtime enforcement controls** and **post-incident verifiable evidence** are essential. An “Emergency access” button in the UI does not replace authorization or auditing.

## 2. Break-Glass vs. Admin Roles, JIT, and Impersonation

| Mechanism | Purpose | Scope and duration | Audit requirements |
| --- | --- | --- | --- |
| **Regular role** | Day-to-day work | Per standard membership/grant | Action, resource, decision, outcome |
| **JIT privileged access** | Planned or ticketed short-term elevation | Approved actions/resources/TTL | Request, approver, activation, usage, expiry |
| **Break-glass** | Restoring operations in emergencies, with defined exceptions | Narrowest feasible; short TTL; may bypass live approval with mandatory post-review | **Every step and every action**, near-real-time alerts, independent review |
| **Impersonation/support mode** | Assisting users under a controlled identity context | “Acting as” with separate authority | Real actor, represented subject, reason, action |
| **Platform admin** | Infrastructure and platform configuration management | Specific administrative functions | Not automatically permitted to read every tenant's data |

Break-glass **does not mean “user gets to pretend to be superadmin”**. If the system needs impersonation, the audit must capture the **real operator** and the **represented subject**; never replace `actorId` in logs with the owner to mask the operator's identity.

JIT and break-glass can share a grant-issuance system, though policies differ: a genuine emergency may not wait for an online approver. Such cases require mechanisms **pre-configured/pre-approved by policy**, MFA/cryptographic protection, immediate independent notification on use, ultra-narrow scope, TTL, and **post-access review**—never claiming “no controls needed.”

## 3. Core Principles of Break-Glass Auditing

1. **Deny by default**: Without a valid emergency grant, normal permissions cannot be bypassed via `breakGlass=true`.
2. **Minimum necessary authority**: Grant exact tenant, actions, resources, fields, and duration; avoid wildcards when narrower options exist.
3. **Verified actor**: Operator is strongly authenticated with verified session/workload, never reading identity from the request body.
4. **Purpose binding**: Grants bind to a verified incident/ticket, reason code, justification, and active emergency status.
5. **Separation of duties (SoD)**: Granter, user, reviewer, and audit management must be separated where workflows allow; exceptions mandate independent post-review.
6. **Non-repudiation supporting evidence**: Use event IDs, provenance, signatures/hashes/checkpoints where appropriate; do not claim signatures alone prove identity if devices/keys can be compromised.
7. **Comprehensive audit**: Track not only activation but also reads/writes, denied attempts, exports, API/worker jobs, termination, and review.
8. **Immutable/tamper-evident evidence**: Emergency operators must never edit, disable, or purge evidence of their own actions.
9. **Prompt detection**: Notify independent SOC/on-call immediately upon activation and on out-of-scope or sensitive operations.
10. **Automatic expiry/revocation**: Expired grants or closed incidents must revoke effective access; caches/sessions/queues must not retain stale PERMITs.
11. **Privacy and data minimization**: Audits suffice for investigation without copying raw secrets, payloads, medical records, PII, or full documents.
12. **Fail-safe under outage**: If the IdP or audit sink fails, follow pre-designed contingency procedures; never create an “allow all if logging fails” fallback.

## 4. Lifecycle of a Break-Glass Session

```mermaid
flowchart TD
    A[Incident declared] --> B[Request BG with actor, tenant, resource, action, TTL]
    B --> C[Check operator eligibility + identity/MFA + reason]
    C --> D{Approval policy}
    D -->|Approver available| E[Independent approval]
    D -->|Pre-authorized emergency path| F[Justified emergency exception]
    E --> G[Grant issued and activation audited]
    F --> G
    G --> H[Short-lived scoped session / token]
    H --> I[PEP checks each action + scope + grant + TTL]
    I --> J[Business commit + audit outcome / outbox]
    J --> K[Realtime alert + retained evidence]
    K --> L[Revoke/expire/end session + cleanup]
    L --> M[Independent post-access review]
    M --> N[Lessons learned + remediation]
```

**Distinct states must emit distinct events:**

```text
REQUESTED -> APPROVED/PREAUTHORIZED -> ACTIVATED
          -> USED (0..N per-operation decisions/outcomes)
          -> REVOKED / EXPIRED / COMPLETED
          -> REVIEW_PENDING -> REVIEWED / ESCALATED

REQUESTED -> DENIED
ACTIVATED -> REVOCATION_FAILED?  (requires alert/remediation)
ACTIVATED -> LOGGING_DEGRADED?   (requires policy-defined response)
```

Never record `break_glass_success` at `GRANT_ACTIVATED`. Granting authority and successfully repairing D42's ACL are **two separate events**; the session might remain unused, or the operation might roll back or only read metadata.

## 5. Subject – Action – Resource – Context in Emergencies

| Element | Example | Authoritative source |
| --- | --- | --- |
| **Subject** | `user:mai` (incident responder) | IdP/session verifier with MFA and account status |
| **Workload** | `documents-api`, `recovery-worker` | Workload identity/mTLS/service token |
| **Action** | `document:acl:repair` | Server-side route/command/RPC mapping |
| **Resource** | `document:D42` | Documents DB, current tenant/object owner/status |
| **Tenant** | `North` | IAM membership + DB resource tenant |
| **Emergency grant** | `BG-442` | Durably stored/signed grant service, active, TTL, scope |
| **Purpose** | `INC-442`, `INCIDENT_RECOVERY` | Incident system / approved emergency workflow |
| **Context** | session age, MFA, device, time, risk, channel | Session/IdP/device posture/PIP/server clock |
| **Policy** | `break-glass-policy-v7` | Verified PAP/PDP configuration |
| **Execution** | repaired/rolled-back/blocked | Database, outbox, worker/domain outcome |

**An emergency grant is not a permanent role.** It is a narrowly scoped, conditional authority with its own lifecycle. The actor retains their real identity and normal rights, while the action is permitted only via **normal authorization OR a separately defined break-glass policy**—never OR'd with an unverified flag.

### Tenant and Object Boundaries

If Mai holds an emergency grant for D42@North, these attempts **must DENY**:

- `document:acl:repair` on D99@South.
- `document:delete` on D42—same tenant and resource, yet outside the action allowlist.
- `document:read:raw` on D42 if the grant only allows `read:recovery-metadata`.
- `tenant:grant-role` to Mai or others, if the grant only allows repairing D42's ACL.
- `audit:delete` or `log:disable`, even if the operator holds broker/DB admin credentials from another job.

**Resource/tenant in the URL is only a selector**, not proof. The PEP must load D42 via a tenant-scoped lookup, check object, account/session/grant state, and never accept `resourceOwnerId`/`tenantId` from raw request bodies as grant authority.

## 6. Roles and Separation of Duties Principles

| Principal | Function | Cannot automatically do |
| --- | --- | --- |
| **Incident commander** | Confirms emergency, coordinates response | Use every emergency grant |
| **Emergency operator** | Activates and uses temporary access | Self-approve when policy requires independent approval |
| **Approver** | Confirms scope, necessity, TTL | Replace operator as the actor in audits |
| **Grant service** | Issues/revokes grants under policy | Issue wildcards when request specifies one object |
| **Target service PEP** | Checks action/resource/tenant at use time | Skip object checks because token holds an emergency claim |
| **Workload/worker** | Executes permitted, unrevoked tasks | Use service account beyond original grant |
| **Audit collector/store** | Ingests evidence, ensures integrity/retention | Alter target resource policies/permissions |
| **Security analyst/reviewer** | Investigates usage, conducts post-review | Edit/delete raw audits of cases they review |
| **Tenant data owner** | Confirms resource scope/recovery | Infer actor from data ownership |

**Pre- and post-access SoD:** Ideally, Mai cannot simultaneously request, approve, execute, and mark `REVIEWED`. If an incident makes approvers unreachable, the emergency path must **pre-define** qualifying conditions, eligible operators, alerting levels, and mandatory post-reviewers.

Never treat an `approverId` field in a JSON request as an approval signature. The server must load an authoritative approval record containing status, timestamp, operator/action/resource/tenant scope, and real verifier.

## 7. Break-Glass Permissions Differ from Audit Read Permissions

| Server-side action | Resource | Guard |
| --- | --- | --- |
| `bg:request` | Emergency request | Operator eligibility and rationale |
| `bg:approve` | Request | Approver scope + SoD |
| `bg:activate` | Scoped grant | MFA, incident context, active TTL, approval/preauthorization |
| `bg:revoke` | Active grant | Operator/incident commander/security policy |
| `bg:extend` | Grant | **Re-evaluation** and new approval if needed, no silent extensions |
| `document:acl:repair` | D42@North | Active BG grant for exact action/resource/tenant + transaction guard |
| `audit:bg:summary:read` | North timeline summary | Read-only SOC/tenant scope |
| `audit:bg:evidence:read` | Sensitive evidence | Separate permission + purpose/approval when needed |
| `audit:bg:export` | Evidence export | Separate action, protected destination/retention |
| `audit:bg:review` | Break-glass case | Independent reviewer and complete evidence |
| `audit:bg:retention:admin` | Policy/retention | Separate governance, never bundled with emergency roles |

Holding `bg:activate` **does not grant** `audit:bg:export`, `audit:bg:delete`, or `document:read:raw`. A SOC analyst permitted to read evidence does not automatically receive permission to repair document ACLs.

## 8. Mandatory Audit Event Groups

| Event type | Timing | Key evidence |
| --- | --- | --- |
| `bg.requested` | Operator submits request | Actor, incident, scope, reason, TTL, requestId |
| `bg.request.denied` | Invalid request | Actor, reason, scope, policyVersion |
| `bg.approved` | Approver decides | Real approver, decision, grant scope, TTL |
| `bg.preauthorized_exception_used` | Live approval bypassed per policy | Emergency policy ID, conditions, notification |
| `bg.activation.denied` | MFA/incident/policy unmet | Actor, reason, no token/grant issued |
| `bg.activated` | Grant active | `grantId`, actor, tenant/resource/actions, expiry/epoch |
| `bg.session.started` | Privileged session begins | Session ID fingerprint, device/channel/workload |
| `bg.operation.decision` | Each action at PEP | Subject, action, resource, effect, policyVersion |
| `bg.operation.outcome` | After read/commit/delivery | Success/failure/rollback, transaction/resource version |
| `bg.scope.violation.denied` | Out-of-grant attempt | Denied action/resource/tenant, alert |
| `bg.session.ended` | Session closes | Last activity, close reason, cleanup result |
| `bg.revoked / expired` | Authority ceases | Revoking actor, reason, effective epoch/time |
| `bg.revoke.propagation_failed` | Node/worker missed revocation | Affected service/node, were actions blocked? |
| `bg.audit.pipeline.degraded` | Evidence sink unhealthy | Missing lag/buffer/backpressure, contingency mode |
| `bg.review.requested` | Case enters post-review | Reviewer/owner, deadline, evidence index |
| `bg.reviewed` | Reviewer concludes | Independent reviewer, findings, follow-ups, sign-off |
| `bg.review.overdue` | Post-review past deadline | Escalation/owner, case preserved |

**Not all events appear from the start.** If activation succeeds yet the operator performs zero actions, the audit must still record activation, session, expiry/closure, and review. If an action is `DENY`, record the exact reason and ensure **no side effect**.

## 9. Interaction Flow: From Activation to Operation and Post-Review

```mermaid
sequenceDiagram
    actor M as Mai - Emergency operator
    participant IAM as IdP / Session verifier
    participant BG as Break-glass PEP + Grant service
    participant AP as Approval / Incident PIP
    participant DOC as Documents service PEP/PDP
    participant DB as Documents DB + Outbox
    participant AUD as Audit store / SOC
    actor R as Independent reviewer
    M->>IAM: Authenticate + fresh MFA
    M->>BG: Activate BG-442 for D42@North
    BG->>AP: Verify approval or preauthorized exception
    BG->>BG: Check actor, scope, incident, TTL, SoD
    alt Not eligible
        BG-->>M: DENY, no grant
        BG->>AUD: activation.denied
    else Eligible
        BG->>BG: Persist scoped grant + activation audit
        BG-->>M: Short-lived scoped BG session
        BG->>AUD: activated + notify independently
        M->>DOC: Repair ACL on D42
        DOC->>IAM: Verify Mai identity and session
        DOC->>BG: Verify grant status/epoch/scope
        DOC->>DOC: PDP decision for exact action/resource
        alt DENY or stale
            DOC-->>M: Safe error
            DOC->>AUD: operation.decision DENY
        else PERMIT
            DOC->>DB: Transaction-scoped guard + authorized update
            DB-->>DOC: Commit or rollback with outbox
            DOC->>AUD: operation outcome + evidence
            DOC-->>M: Response after commit
        end
    end
    BG->>AUD: Expiry/revoke + session cleanup
    AUD-->>R: Protected evidence timeline
    R->>AUD: Independent review + findings
```

The asynchronous `BG -> AUD` path in the diagram **does not automatically guarantee instant delivery**. The design must specify which events are **mandatory preconditions before activation/commit**, which travel via outbox for later delivery, and what happens if the collector/SIEM is down. A dashboard may lag by several seconds; never assume missing dashboard entries mean no action occurred.

## 10. Audit Envelope: Minimal Data with Full Correlation

A standard event must identify **verified fields** while preserving the actor chain:

```json
{
  "schemaVersion": 1,
  "eventId": "bg-event-019",
  "eventType": "bg.operation.outcome",
  "occurredAt": "2026-11-28T12:01:02Z",
  "emitterService": "documents-api",
  "verifiedActorId": "user:mai",
  "principalType": "user",
  "workloadId": "documents-api",
  "tenantId": "North",
  "resourceType": "document",
  "resourceFingerprint": "hmac-document-42",
  "action": "document:acl:repair",
  "incidentId": "INC-442",
  "grantId": "BG-442",
  "breakGlassSessionId": "bgs-442",
  "authorizationEffect": "PERMIT",
  "policyVersion": "break-glass-policy-v7",
  "grantVersion": 4,
  "authorizationEpoch": 12,
  "executionOutcome": "committed",
  "requestId": "req-091",
  "operationId": "op-091",
  "transactionId": "tx-091",
  "approvalId": "ap-442",
  "reasonCode": "INCIDENT_RECOVERY"
}
```

### Meaning of Correlation Keys

| Key | Purpose | Rule |
| --- | --- | --- |
| `eventId` | Event deduplication and integrity | Server-generated, unique, never client-based |
| `requestId / operationId` | Correlate decision with business outcome | Distinguish sub-operations within one HTTP request |
| `transactionId / jobId` | Reconcile DB/queue/outbox with audit | Source is executing service, not UI claims |
| `grantId + grantVersion` | Prove authority used at action time | Loaded from grant store or verified token + status |
| `breakGlassSessionId` | Link actions within one session | Fingerprint/pseudonymized, never log session bearer tokens |
| `incidentId` | Exception rationale | From authoritative incident workflow |
| `policyVersion + authorizationEpoch` | Reconstruct rules/revocation | Never accept `policy=old` header from operator |
| `resourceFingerprint` | Correlate resource actions while limiting ID exposure | Key-protected HMAC scoped to tenant |
| `authorizationEffect` | Whether PDP/PEP permitted or denied | Never infer from HTTP response |
| `executionOutcome` | Whether operation committed, rolled back, or was blocked | Never confuse with PERMIT |

**Audits must prove “who, why, what was permitted, what was done, and with what result”**, without copying raw documents, raw secrets, victim emails, or request bodies into logs. When investigative detail is needed, store a **reference to separately protected evidence** governed by authorization and retention.

## 11. TypeScript Fact Model: Separating Normal and Emergency Authority

These examples are **pseudocode with clear contracts**, not a complete implementation with cryptographic verifiers, IAM, databases, transport, or SIEM. Fields inside types are trustworthy only after the server verifies their sources.

```ts
type Effect = "PERMIT" | "DENY" | "INDETERMINATE";
type EmergencyAction =
  | "document:acl:repair"
  | "document:read:recovery-metadata";
type PrivilegedAction =
  | EmergencyAction
  | "document:read:raw"
  | "document:export"
  | "document:delete"
  | "tenant:grant-role"
  | "audit:delete";
type BreakGlassState =
  | "requested" | "approved" | "activated"
  | "revoked" | "expired" | "completed";

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  principalType: "user" | "workload";
  audience: "documents-api";
  sessionId: string;
  sessionEpoch: number;
  sessionExpiresAtMs: number;
  mfaVerifiedAtMs: number | null;
};
type OperatorEligibility = {
  operatorId: string;
  tenantId: string;
  active: boolean;
  responderRole: "incident-responder" | "none";
  expiresAtMs: number;
  version: number;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type Document = {
  id: string;
  tenantId: string;
  status: "locked" | "active" | "archived";
  classification: "internal" | "restricted";
  version: number;
};
type Incident = {
  id: string;
  tenantId: string;
  status: "declared" | "active" | "resolved";
  severity: "high" | "critical";
  purpose: "INCIDENT_RECOVERY";
  version: number;
};
type EmergencyGrant = {
  id: string;
  operatorId: string;
  tenantId: string;
  resourceType: "document";
  resourceId: string;
  actions: readonly EmergencyAction[];
  incidentId: string;
  // Computed over immutable canonical scope; server must verify on load.
  scopeDigest: string;
  activatedForSessionId: string;
  activatedForSessionEpoch: number;
  state: BreakGlassState;
  issuedAtMs: number;
  activatedAtMs: number | null;
  expiresAtMs: number;
  version: number;
  authorizationEpoch: number;
  approvalId: string | null;
  preauthorizedExceptionId: string | null;
};
type Approval = {
  id: string;
  approverId: string;
  operatorId: string;
  grantId: string;
  tenantId: string;
  resourceId: string;
  incidentId: string;
  approvedScopeDigest: string;
  status: "approved" | "revoked" | "expired";
  notBeforeMs: number;
  expiresAtMs: number;
  version: number;
};
type TrustedEmergencyPolicyState = {
  policyVersion: string;
  currentAuthorizationEpoch: number;
  emergencyFlowEnabled: boolean;
  auditSafetyMode: "healthy" | "protected-spool" | "unavailable";
};
type OperationContext = {
  action: PrivilegedAction;  // Bound at server route/handler.
  requestedTenantId: string;
  resourceId: string;
  grantId: string;           // Selector; not proof by itself.
  nowMs: number;             // Trusted server/DB clock.
  purposeCode: "INCIDENT_RECOVERY";
};
type BreakGlassFacts = {
  principal: VerifiedPrincipal | null;
  operatorEligibility: OperatorEligibility | null;
  tenant: Tenant | null;
  document: Document | null;
  incident: Incident | null;
  grant: EmergencyGrant | null;
  approval: Approval | null;
  policy: TrustedEmergencyPolicyState | null;
  context: OperationContext | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
  grantId: string | null;
  grantVersion: number | null;
  authorizationEpoch: number | null;
  obligations: readonly (
    "audit-required" | "session-bound" | "no-data-export"
  )[];
};

const MAX_EMERGENCY_SESSION_MS = 15 * 60 * 1000;
const MFA_MAX_AGE_MS = 5 * 60 * 1000;
function isTime(n: unknown): n is number {
  return typeof n === "number" &&
    Number.isSafeInteger(n) && n >= 0;
}
function isId(n: unknown): n is string {
  return typeof n === "string" && n.length > 0 && n.length <= 128;
}
function answer(
  effect: Effect, reason: string,
  facts: BreakGlassFacts,
  obligations: Decision["obligations"] = []
): Decision {
  return {
    effect, reason,
    policyVersion: facts.policy?.policyVersion ?? "unknown",
    grantId: facts.grant?.id ?? null,
    grantVersion: facts.grant?.version ?? null,
    authorizationEpoch:
      facts.policy?.currentAuthorizationEpoch ?? null,
    obligations,
  };
}
```

**Purpose/code definitions must be standardized**, preventing operators from sending JSON to invent actions, roles, tenants, resources, or emergency policies. Requests may specify incident IDs and grant IDs as **selectors**; the server must resolve them against records created by trusted workflows.

## 12. PDP for Operations Using a Break-Glass Grant

```ts
function authorizeBreakGlassOperation(
  f: BreakGlassFacts
): Decision {
  const { principal: p, operatorEligibility: eligible,
    tenant, document: doc, incident, grant: g,
    approval, policy: ps, context: c } = f;

  if (!c || !isId(c.requestedTenantId) ||
      !isId(c.resourceId) || !isId(c.grantId) ||
      !isTime(c.nowMs) ||
      c.purposeCode !== "INCIDENT_RECOVERY" ||
      ![
        "document:acl:repair",
        "document:read:recovery-metadata",
        "document:read:raw",
        "document:export", "document:delete",
        "tenant:grant-role", "audit:delete",
      ].includes(c.action)) {
    return answer("DENY", "INVALID_ACTION_OR_CONTEXT", f);
  }
  if (!ps || ps.emergencyFlowEnabled !== true ||
      !isTime(ps.currentAuthorizationEpoch) ||
      !isId(ps.policyVersion) ||
      ps.auditSafetyMode === "unavailable") {
    return answer("INDETERMINATE", "POLICY_OR_AUDIT_UNAVAILABLE", f);
  }
  if (!p || !p.active || p.principalType !== "user" ||
      p.audience !== "documents-api" ||
      !isId(p.id) || !isId(p.sessionId) ||
      !isTime(p.sessionEpoch) ||
      !isTime(p.sessionExpiresAtMs) ||
      p.sessionExpiresAtMs <= c.nowMs ||
      !isTime(p.mfaVerifiedAtMs) ||
      p.mfaVerifiedAtMs > c.nowMs ||
      c.nowMs - p.mfaVerifiedAtMs > MFA_MAX_AGE_MS) {
    return answer("DENY", "OPERATOR_SESSION_OR_MFA_INVALID", f);
  }
  if (!eligible || !eligible.active ||
      eligible.operatorId !== p.id ||
      eligible.tenantId !== c.requestedTenantId ||
      eligible.responderRole !== "incident-responder" ||
      !isTime(eligible.expiresAtMs) ||
      eligible.expiresAtMs <= c.nowMs ||
      !isTime(eligible.version)) {
    return answer("DENY", "EMERGENCY_OPERATOR_INELIGIBLE", f);
  }
  if (!tenant || tenant.id !== c.requestedTenantId ||
      // Suspended tenants may have separate recovery actions,
      // but this example handles only active tenants.
      tenant.status !== "active" ||
      !doc || doc.id !== c.resourceId ||
      doc.tenantId !== tenant.id ||
      !isTime(doc.version) ||
      doc.status !== "locked") {
    return answer("DENY", "TENANT_OR_RESOURCE_NOT_ELIGIBLE", f);
  }
  if (!incident || incident.status !== "active" ||
      incident.tenantId !== tenant.id ||
      incident.severity !== "critical" ||
      incident.purpose !== c.purposeCode ||
      !isTime(incident.version)) {
    return answer("DENY", "INCIDENT_NOT_ACTIVE_OR_QUALIFIED", f);
  }
  if (!g || g.id !== c.grantId ||
      g.operatorId !== p.id ||
      g.tenantId !== tenant.id ||
      g.resourceType !== "document" ||
      g.resourceId !== doc.id ||
      g.incidentId !== incident.id ||
      !isId(g.scopeDigest) ||
      g.activatedForSessionId !== p.sessionId ||
      !isTime(g.activatedForSessionEpoch) ||
      g.activatedForSessionEpoch !== p.sessionEpoch ||
      g.state !== "activated" ||
      !isTime(g.version) ||
      !isTime(g.authorizationEpoch) ||
      g.authorizationEpoch !== ps.currentAuthorizationEpoch ||
      !isTime(g.issuedAtMs) ||
      !isTime(g.activatedAtMs) ||
      !isTime(g.expiresAtMs) ||
      g.activatedAtMs > c.nowMs ||
      g.expiresAtMs <= c.nowMs ||
      g.activatedAtMs < g.issuedAtMs ||
      g.expiresAtMs - g.activatedAtMs > MAX_EMERGENCY_SESSION_MS ||
      !Array.isArray(g.actions)) {
    return answer("DENY", "BREAK_GLASS_GRANT_INVALID", f);
  }

  // Approval/exception is workflow-verified authority.
  // In this demo, if an approval is recorded, it must still be valid.
  const standardApprovalValid = !!approval &&
    isId(g.approvalId) && approval.id === g.approvalId &&
    approval.status === "approved" &&
    approval.operatorId === p.id &&
    approval.grantId === g.id &&
    approval.tenantId === tenant.id &&
    approval.resourceId === doc.id &&
    approval.incidentId === incident.id &&
    approval.approvedScopeDigest === g.scopeDigest &&
    approval.approverId !== p.id &&
    isId(approval.approverId) &&
    isTime(approval.notBeforeMs) &&
    isTime(approval.expiresAtMs) &&
    isTime(approval.version) &&
    approval.notBeforeMs <= c.nowMs &&
    approval.expiresAtMs > c.nowMs;
  // This helper checks that the pre-authorized exception exists, its signature,
  // operator eligibility/scope, incident, TTL, post-review SoD,
  // and notification policy—never trusting g.preauthorizedExceptionId alone.
  const emergencyExceptionValid =
    isId(g.preauthorizedExceptionId) &&
    verifiedPreauthorizedEmergencyException(f);
  if (!standardApprovalValid && !emergencyExceptionValid) {
    return answer("DENY", "APPROVAL_OR_EXCEPTION_NOT_VALID", f);
  }

  const isAllowedEmergencyAction =
    c.action === "document:acl:repair" ||
    c.action === "document:read:recovery-metadata";
  if (!isAllowedEmergencyAction ||
      !g.actions.includes(c.action as EmergencyAction)) {
    return answer("DENY", "ACTION_OUTSIDE_EMERGENCY_SCOPE", f);
  }
  if (ps.auditSafetyMode !== "healthy" &&
      ps.auditSafetyMode !== "protected-spool") {
    return answer("INDETERMINATE", "AUDIT_SAFETY_NOT_VERIFIED", f);
  }
  return answer("PERMIT", "SCOPED_EMERGENCY_ACCESS", f, [
    "audit-required", "session-bound", "no-data-export",
  ]);
}
```

### 12.1. Why Not Simply “emergency=true ⇒ PERMIT”?

The sample PDP simultaneously checks:

- Operator and fresh MFA; active account/session.
- Incident responder role for the **exact tenant**, unexpired.
- Critical and active incident with matching purpose.
- Resource D42 actually belongs to North and is locked.
- Active grant matching operator, incident, tenant, object, action, short TTL, and current epoch.
- Valid independent approval **or pre-approved, verified exception**.
- Audit safety mode satisfying policy.

**The PDP does not prove the verifier ran**: `verifiedPreauthorizedEmergencyException` is a mandatory helper to implement and test; stubbing it to return `true` creates a privilege escalation vulnerability. Production designs should standardize exceptions as **signed/authoritative scoped grant records**, not an operator-supplied boolean flag.

`scopeDigest` must be computed from **canonical immutable scope** (operator, tenant, resource, action set, incident, privilege ceiling, and related approval terms) and re-verified when loading the grant; never alter `g.actions` or resource while reusing the old digest and approval. `activatedForSessionId/activatedForSessionEpoch` binds the emergency grant to the exact authenticated session; if a product supports multiple devices/sessions, policy must issue fresh authority per session rather than dropping this check.

### 12.2. Notes on Audit Mode

The example allows `protected-spool` mode if it is a **durable, verified evidence channel with bounded capacity and forwarding/post-review guarantees**. This does **not** mean writing to a plain in-memory or local log file while keeping access open. When protected evidence stores are unavailable and no pre-approved contingency applies, do not PERMIT. Life-safety/high-availability emergency systems require dedicated, risk-assessed, tested designs rather than flipping failure branches to allow.

## 13. Grant Activation: Recording Evidence Before Authority Takes Effect

Activation is the step of **issuing authority**, distinct from **exercising authority**. A safe workflow can:

1. Handler authenticates Mai via trusted session/MFA; parses request schema strictly.
2. Fetches ticket/incident, eligibility, approval, or pre-authorized exception from authoritative systems.
3. Activation PDP verifies tenant/resource/action/TTL, SoD, and quotas (e.g., one active grant per incident/resource).
4. Transaction atomically writes **activated grant state, session binding, and `bg.activated` audit/outbox** within the same DB transaction scope.
5. Returns activation receipt or mints scoped session/token only after commit.
6. Sends **independent real-time notification** to SOC/on-call via outbox; if notification delivery lags, raise health/lag alerts.
7. Stores grant ID and version/epoch so `documents-service` PEP re-checks on every action.

If the grant store and audit event store reside in separate systems without shared transactions, use a **durable activation intent + outbox/reconciliation** or equivalent mechanism. Never issue active tokens before recording activation evidence per policy.

```ts
// PSEUDOCODE: API never accepts client-claimed actorId/role/scope.
async function activateBreakGlassHandler(request) {
  const session = await verifyEmergencyOperatorSession(request);
  if (!session) return http(401);
  const input = parseBreakGlassActivationStrict(request.body);
  if (!input.ok) return http(422);

  let facts;
  try {
    facts = await loadTrustedActivationFacts({
      operatorId: session.subjectId,
      verifiedSessionId: session.sessionId,
      incidentId: input.value.incidentId,
      requestedTenantId: input.value.tenantId,
      resourceType: "document",
      resourceId: input.value.documentId,
      requestedActions: input.value.actions,
      requestedTtlSeconds: input.value.ttlSeconds,
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }

  let activationDecision;
  try {
    activationDecision = authorizeBreakGlassActivation(facts);
  } catch {
    return http(503);
  }
  if (activationDecision.effect !== "PERMIT") {
    await recordActivationDenialSafely({
      operatorId: session.subjectId,
      decision: activationDecision,
      requestId: request.id,
    });
    return http(403);
  }

  try {
    const receipt = await activateGrantWithAuditTransaction({
      verifiedActorId: session.subjectId,
      verifiedSessionId: session.sessionId,
      requestedScope: activationDecision.approvedScope,
      incidentId: facts.incident.id,
      approvalId: facts.approval?.id ?? null,
      expectedIncidentVersion: facts.incident.version,
      expectedEligibilityVersion: facts.eligibility.version,
      nowMs: trustedServerNowMs(),
      // Helper rechecks facts/versions/TTL/epoch at commit,
      // persists grant + audit event/outbox, then returns receipt.
    });
    return http(201, {
      grantId: receipt.grantId,
      expiresAt: receipt.expiresAtIso,
      status: "ACTIVATED",
    });
  } catch (error) {
    return safeActivationFailure(error); // no grant on error.
  }
}
```

This is pseudocode with undefined helpers, **not standalone runnable code**. `authorizeBreakGlassActivation` differs from `authorizeBreakGlassOperation`: activation creates new authority, whereas operation consumes an active grant. Dedicated policies must ensure requesters **cannot arbitrarily pick actions**, approvers, tenants, or TTLs exceeding the ceiling.

## 14. Privileged Operation PEP: Before Execution, Inside Transaction, and Post-Commit

```ts
// PSEUDOCODE in documents-service.
async function repairDocumentAclHandler(request) {
  const principal = await verifyPrincipalForDocumentsApi(request);
  if (!principal) return http(401);
  const path = parseDocumentPathStrict(request.params);
  const body = parseAclRepairPatchStrict(request.body);
  if (!path.ok || !body.ok) return http(422);

  const { tenantId, documentId } = path.value;
  // Grant ID is a normalized selector, NOT bearer proof.
  const grantId = parseGrantSelectorStrict(request.headers);
  if (!grantId.ok) return http(403);

  let facts: BreakGlassFacts;
  try {
    facts = await loadTrustedBreakGlassFacts({
      verifiedPrincipal: principal,
      tenantId, documentId,
      grantId: grantId.value,
      action: "document:acl:repair",
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  if (!facts.document) return http(404);

  let decision: Decision;
  try {
    decision = authorizeBreakGlassOperation(facts);
  } catch {
    return http(503);
  }
  await emitRequiredDecisionAuditOrFail({
    actorId: principal.id, tenantId, documentId,
    grantId: grantId.value, requestId: request.id,
    action: "document:acl:repair", decision,
  });
  if (decision.effect !== "PERMIT") {
    return decision.effect === "INDETERMINATE"
      ? http(503) : http(403);
  }
  if (!hasAllRequiredObligations(decision.obligations)) {
    return http(503); // Never ignore audit/session/no-export.
  }

  try {
    const outcome = await repairAclInAuthorizedTransaction({
      verifiedActorId: principal.id,
      verifiedSessionId: principal.sessionId,
      tenantId, documentId,
      approvedGrantId: decision.grantId!,
      expectedGrantVersion: decision.grantVersion!,
      expectedAuthorizationEpoch: decision.authorizationEpoch!,
      expectedDocumentVersion: facts.document!.version,
      authorizedPatch: body.value,
      action: "document:acl:repair",
      // Server enforces field/ACL modification allowlist.
      // Guards grant/approval/incident/session/resource at commit.
      // UPDATE + audit outcome + outbox in same transaction.
      reauthorizeAtCommit: true,
    });
    return http(200, {
      status: "REPAIRED",
      operationId: outcome.operationId,
    });
  } catch (error) {
    return safeAclRepairError(error); // No success on rollback.
  }
}
```

**Note on exception propagation:** `emitRequiredDecisionAuditOrFail` must be wrapped in the service's fail-closed error boundary/middleware; if the helper throws, never proceed with ACL repair and never return a stack trace. For DENY, the audit event must still be written even without a business DB transaction; for PERMIT, the execution outcome must reflect the **actual commit/rollback**, not be inferred from HTTP 200/403.

**The PEP must never pass `body.value` as an arbitrary ACL patch.** The schema must allow only predefined recovery operations, such as restoring broken bindings from a verified valid copy; never allow adding the operator as a permanent owner or creating immutable admin grants. If the resource is no longer `locked` at commit time, the transaction must reject/re-evaluate instead of acting on a stale snapshot.

## 15. SQL: Scoped Writes, CAS, Audit, and Transactional Outbox

An execution protocol can use database transactions to ensure **authorized mutations and corresponding audit outcomes** commit together:

```sql
BEGIN;

-- Assumes application verified actor/session/grant/MFA,
-- approval or exception, incident, policy, and audit safety mode.
-- Lock manageable records inside the same DB transaction.
SELECT id, tenant_id, status, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
FOR UPDATE;

SELECT id, operator_id, tenant_id, resource_id, incident_id,
       actions, scope_digest, activated_session_id,
       activated_session_epoch, state,
       version, authorization_epoch, expires_at
FROM break_glass_grants
WHERE id = :verified_grant_id
  AND operator_id = :verified_actor_id
  AND tenant_id = :authorized_tenant_id
  AND resource_id = :document_id
  AND activated_session_id = :verified_session_id
  AND activated_session_epoch = :verified_session_epoch
  AND state = 'activated'
  AND authorization_epoch = :expected_authorization_epoch
  AND expires_at > :trusted_server_now
FOR UPDATE;

-- Application verifies action allowlist, active incident/approval/session,
-- expected versions, and current authorization epoch.
-- ACL change contains only policy-permitted recovery structures.

UPDATE documents
SET acl_revision = :approved_acl_revision,
    status = 'active',
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'locked'
  AND version = :expected_document_version
RETURNING id, version;

-- Proceed only if UPDATE returned exactly 1 row and all required
-- conditions were verified by transaction guards.
INSERT INTO break_glass_operation_outcomes (
  event_id, operation_id, grant_id, verified_actor_id,
  tenant_id, resource_type, resource_id,
  action, authorization_effect, execution_outcome,
  policy_version, authorization_epoch, created_at
) VALUES (
  :server_event_id, :operation_id, :grant_id, :verified_actor_id,
  :authorized_tenant_id, 'document', :document_id,
  'document:acl:repair', 'PERMIT', 'committed',
  :policy_version, :authorization_epoch, :server_now
);

INSERT INTO security_audit_outbox (
  event_id, tenant_id, event_type, operation_id, safe_payload
) VALUES (
  :server_event_id, :authorized_tenant_id,
  'bg.operation.outcome', :operation_id, :sanitized_payload
);

COMMIT;
```

**SQL is only a skeleton, not standalone runnable code**: it omits DDL/constraints and application/trusted PIP guards. If the ACL update returns 0 rows, approval/grant expired, epoch no longer matches, or DB/audit insert fails, **ROLLBACK** and do not emit outcome `committed`. A single DB transaction cannot automatically lock a remote IdP; you need consistency/revocation contracts and point-of-use verification.

### Recommended Mechanisms

- Unique `operationId` or idempotency key bound to actor+tenant+resource+action+grant to prevent double commits from HTTP retries.
- Composite foreign keys / row-level security by `tenant_id` where architecture allows, rather than relying solely on controller queries.
- Version/CAS on grants and resources; never replay an old `PERMIT` snapshot after revocation.
- At-least-once outbox relay with `eventId` deduplication at the collector; never record duplicate `operation committed` entries on broker retries.
- Separate database permissions for audit/outbox tables; emergency operators must not delete or update these rows.
- Never include full ACL payloads containing identities/PII in alerts. Store **before/after revision, diff digest, and controlled evidence reference** for review.

## 16. Evidence Integrity: Append-Only, Tamper-Evidence, and Retention

Break-glass audits face the risk that **the elevated operator attempts to erase their own tracks**. Protect **writing, tampering/deletion, and retrieval**:

| Layer | Control | Limitation |
| --- | --- | --- |
| **Application** | Append-only event API, strict schema, separate audit write role | App/admin could be compromised |
| **Storage** | WORM/retention lock/object versioning, deny delete/update | Storage admin privileges and retention must be governed |
| **Integrity** | Event hash chains, signatures/checkpoints, protected keys | Hash chains cannot detect events omitted prior to entering the chain |
| **Transport** | mTLS/producer auth, encryption, sequencing, replay protection | Queue delivery can lag, duplicate, or drop if misconfigured |
| **Operational** | Audit account/project separate from operator privileges, dual control | Organizations must still govern super-privileged actors |
| **Monitoring** | Detect gaps, missing sequences, failed sinks/collectors, retention changes | Alerting alone does not replace recovery |
| **Review** | Independent reviewer reconciles DB/queue/session | Reviewers also need clear permissions and accountability |

### Hash Chain and Checkpoints (Conceptual)

```text
event[i] = CanonicalSerialize(
  eventId, actor, grant, action, resourceRef,
  eventTime, outcome, policyVersion, previousHash
)
hash[i] = SHA-256( domainTag || hash[i-1] || event[i] )
checkpoint[k] = SignTrustedKey(
  streamId, lastSequence, hash[k], timestamp
)
```

**Distinguish integrity from completeness:** Hash chains detect edits or deletions of events **already entered into the chain** if checkpoints/keys are safe and the verifier holds a reference. They **do not detect** a request for which the PEP never emitted an event, or an operator disabling logging beforehand; you need **coverage/sequence counters, outbox reconciliation, heartbeats, and independent storage observations**.

**Non-repudiation is a system property, not produced by a single signature.** If private signing keys leak or all events are signed by a shared service account, a signature can prove an event came from that service without proving Mai actually clicked the button. Bind IdP/session/mTLS/device/approval/incident evidence to raise assurance.

### Clock Skew and Ordering

Never use client timestamps as time proof. Record both emitter `occurredAt` and collector `ingestedAt`; synchronize clocks and store monotonic source sequence numbers where possible. Different services can have clock skew; reviews must rely on causal IDs/transaction/outbox order, rather than sorting a single UTC column and treating it as absolute order.

### Retention and Legal Hold

- Base retention periods on risk, security policy, contracts, and applicable regulations; never pick an arbitrary universal number of years.
- Deleting sensitive payloads from primary sources under a valid lifecycle does not automatically permit deleting audit metadata about access; distinguish **privacy/erasure** from **forensic retention**.
- Legal holds must be applied via an authorized workflow, audited, with restricted hold-release permissions.
- Even when WORM preserves events, **evidence indexes, search caches, backups, snapshots, and exports** must carry matching ACLs and retention.
- Modifying retention policies or encryption keys must be audited separately; someone using break-glass must not control retention for that very case.

## 17. Audit Sink Outages: Balancing Availability and Evidence

**Scenario:** INC-442 is ongoing; Mai needs to repair D42's ACL immediately, but the SIEM is unreachable. Distinguish three components:

1. **Authorization PEP/PDP**: Can decide whether Mai holds a valid grant.
2. **Durable local audit/outbox**: Can persist sufficiently trustworthy evidence prior to commit.
3. **Remote SIEM/notification**: May experience lag or network loss without necessarily losing local evidence.

### Matrix by Evidence State

| State | Suggested rule |
| --- | --- |
| PEP/PDP OK, local audited transaction/outbox OK, SIEM temporarily unreachable | May proceed **within policy bounds**; buffer durably and raise independent health alerts |
| PEP/PDP OK, primary audit sink down, but pre-configured protected spool verified OK | May permit defined actions with quotas/expiry/reconciliation |
| No durable evidence channel operational | Never silently fail open; default policy halts privileged side effects |
| Online IdP down, but pre-approved offline emergency identity mechanism exists | Use only **offline verified identity/grant** within scope; mandate protected local audit + post-review |
| Activated, but cannot verify grant/revocation epoch freshness | Block risky actions until verified or use a specially designed exception authority |
| Audit backlog full, spool can no longer protect integrity | Alert pipeline-degraded; halt or limit emergency operations per safety contract |

**A protected spool is not “writing arbitrary files to disk.”** It needs least-privilege access, encryption, bounded size, integrity sequencing, durable flushes, protection against operator deletion, recovery policies, backlog monitoring, and forwarding/reconciliation mechanisms.

### Offline Break-Glass Requires Dedicated Design

For systems requiring recovery when IdP/approval services are down:

- Define **pre-provisioned break-glass credentials/keys**, protected by hardware-backed factors/physical safeguards where appropriate.
- Restrict offline accounts/grants to specific recovery functions, resources/tenants, or a dedicated emergency control plane.
- Enforce multi-person custody or two-person presence if risk demands; every exception is audited with the real list of participants.
- Persist activation/actions in an evidence store isolated from the elevated principal, or a protected local journal with integrity/expiry.
- Enforce **expiration, rotation, rehearsals, and immediate disable/rotate after use** per procedure.
- Reconcile automatically upon network recovery, alert SOC, and mandate post-review.

**Never issue an unrestricted offline super-token just because “it’s an emergency.”** If identity, scope, TTL, or evidence cannot be verified under an approved plan, follow the safe fallback designed for that risk tier—never invent a `system=allow` fallback.

## 18. Session Recording, Command Logs, and Data-Level Audits

Layers of evidence complement one another:

| Layer | What it sees | What it does not replace |
| --- | --- | --- |
| **Authorization decision audit** | Actor/action/resource/allow-deny/policy | Does not prove actual commit |
| **Business operation outcome** | Transaction, before/after revision, job/output | Does not by itself prove actor/authority |
| **Privileged session recording** | Commands/action sequences via terminal or console | Misses backend effects outside the session or API bypasses |
| **Infrastructure audit** | DB changes, storage objects, IAM role edits, process actions | Must map back to incident/grant/actor |
| **Network/edge telemetry** | Source, time, channel, workload | Not proof of object/field permissions |
| **Post-review case record** | Reviewer, findings, remediation | Does not replace raw immutable evidence |

**Never treat session recording as an excuse to skip structured auditing.** A terminal video cannot easily answer “Under which grant did Mai repair D42's ACL?”, and may capture secrets if tokens or sensitive contents appear on screen. Session recordings require masking, encryption, read access controls, and separate retention.

Conversely, a `PERMIT document:acl:repair` event does not prove the ACL was repaired. Reconcile transaction commits and D42's revision; if a rollback occurs, record the rollback outcome as well.

## 19. Revocation, Expiry, and Closure Modes

| Event | Expectation |
| --- | --- |
| Grant `expiresAt` reaches current time | No further PERMIT; associated sessions/leases/jobs cleaned up |
| Incident `resolved` | Grant revoked/closed per workflow and policy |
| Operator account disabled | New actions blocked; never trust stale tokens |
| Operator loses responder eligibility | Grant blocked or revoked per contract |
| Approval withdrawn | Stop honoring grant when policy requires live approval |
| Emergency exception revoked | Block usage/refresh; alert if nodes lag |
| Policy version/authorization epoch increments | Out-of-sync nodes must fail safe per risk level |
| Session or device revoked | Block grant usage from the old session |
| Worker receives job post-expiry | Must revalidate grant/delegated authority before side effects |
| Cache holds stale PERMIT | Version/epoch/TTL check triggers miss or deny |

**Never equate “user clicked End Session” with access having ceased everywhere.** Verify revocation propagation across gateways, service instances, WebSocket connections, job queues/workers, local PDP caches, database sessions, and created artifacts. If any node fails to acknowledge revocation within SLA, alert and isolate or block the corresponding execution path.

### Extending Access

A `bg:extend` request must be a **new decision**, with rationale, updated incident status, new approver/exception if needed, and an explicit expiry ceiling. Never update `expiresAt` via an unchecked PATCH or endlessly refresh TTL via heartbeats. Audits record before/after scope/time, actor, approver, policy version, and outcome.

### Irreversible Access Effects

If a document was read or data was validly exported before revocation, **you cannot “revoke memory”** by ending the session. You can revoke download URLs, destroy temporary artifacts, and tighten retention, while recording what occurred, inspecting output destinations, and assessing impact separately.

## 20. Auditing Break-Glass Across Microservices and Background Jobs

An emergency grant can traverse an API gateway, documents-service, access-control service, database, broker, and workers. Downstream services must never blindly trust an upstream `PERMIT` for every action:

```mermaid
flowchart TD
    U[Mai + verified emergency session] --> GW[API Gateway: authentication]
    GW --> DOC[documents-service PEP]
    DOC --> PDP[Break-glass PDP / grant PIP]
    DOC --> OUT[Transactional outbox]
    OUT --> BUS[Broker]
    BUS --> WORK[Recovery worker PEP]
    WORK --> IAM[Grant/incident/epoch verifier]
    WORK --> DB[(Scoped document + ACL DB)]
    DOC --> AUD[Audit collector]
    WORK --> AUD
    AUD --> EVID[Protected audit evidence store]
```

### Common Escalation Pitfalls

- Gateway accepts an emergency token and downstream merely trusts an `X-Is-Emergency: true` header: direct calls can spoof the header.
- Worker holds a powerful service account and trusts `job.actorRole=superadmin` from a raw queue message.
- Job enqueued while the grant was active executes after TTL/revocation, modifying D42 using the enqueue-time snapshot.
- Queue payload allows altering `tenantId`/`resourceId`/`action` to affect D99@South.
- `documents-api` logs the request, yet the worker commits without emitting an audit outcome, distorting the timeline.
- Worker retries the same `operationId` and creates multiple side effects or false success audit events.

### Minimum Fields in a Delegated Job

```json
{
  "schemaVersion": 1,
  "jobId": "recovery-job-442",
  "operationId": "op-091",
  "incidentId": "INC-442",
  "grantId": "BG-442",
  "grantVersion": 4,
  "tenantId": "North",
  "resourceType": "document",
  "resourceId": "D42",
  "action": "document:acl:repair"
}
```

This is an **illustrative envelope**, not proof. Workers must verify producer/workload identity, load the **trusted job/grant record** from the DB, verify tenant/action/resource, and check grant/incident/session or policy-governed delegated authority **at execution time**, rather than trusting raw envelope bytes. If a job must continue after the human emergency session closes, it requires **separate, bounded, approved service delegation**, not silently reusing an expired token.

Audits must preserve **real actor Mai**, **executing workload recovery-worker**, **requester/initiator**, and **`replayId`/`jobId`**; never collapse operations into `actor=system`, which prevents post-review accountability.

## 21. Tenant Isolation, Object Scope, and Field-Level Minimization

Break-glass never erases these boundaries:

| Boundary | Illustrative test | Correct decision |
| --- | --- | --- |
| **Tenant** | BG-442@North used on D99@South | DENY |
| **Resource** | BG-442 for D42 used to edit D43@North | DENY |
| **Action** | Holds `acl:repair`, tries `document:delete` | DENY |
| **Field** | Allowed only ACL revision repair, tries changing `ownerId` or secret field | DENY |
| **Purpose** | Incident recovery grant used for bulk export | DENY |
| **Time** | Token unexpired but grant revoked | DENY |
| **Approval** | Approval M442 revoked, no valid exception | DENY |
| **Session** | Mai uses grant from an unbound/unverified session | DENY |
| **Workload** | Unauthorized worker reuses a known grant ID | DENY |
| **Evidence** | Mai tries to delete BG-442's audit | DENY |

**Field-level auditing** also matters: if a grant only permits repairing a recovery ACL entry, log **which field category changed**, before/after versions/diff digests, and rationale; do not log raw document bodies. For sensitive reads, record **classification, field category, record count, and access purpose** instead of individual secret values.

### Auditing and Least Privilege for Investigators

SOC may be permitted to view **break-glass summaries** across tenants, without automatically seeing confidential document names or raw data. A North tenant admin must not read BG incidents involving South. Audit list/search/export APIs must enforce **tenant/role/field projections before query/pagination/count**, rather than loading everything and filtering in the UI.

Never grant operators edit/delete rights on audits merely because they need to recover the system. If the audit infrastructure itself needs recovery, handle it as **a separate emergency workflow** with alternate evidence capture and independent approvers.

## 22. Security Monitoring and Break-Glass Alerts

**Every valid break-glass activation warrants notification** due to high potential impact. Yet an **activation alert does not mean confirmed abuse**. Alerts can be tiered by signal:

| Signal | Example | Suggested severity and handling |
| --- | --- | --- |
| **Valid activation** | Mai activates BG-442 on D42 | High-visibility informational/security notification; enter review queue |
| **Repeated activations** | Mai requests multiple grants in a short span | Medium/High depending on baseline; verify genuine emergencies |
| **Out-of-action scope** | BG-442 tries `document:export` | High; blocked at PEP and triaged |
| **Cross-tenant attempt** | BG-442 tries verified D99@South | High; investigate boundary probing |
| **Audit pipeline degraded** | SIEM down, protected spool backlog rising | High operational alert and mode check |
| **Action after grant expiry** | Worker runs post-expiry | High; verify whether side effects occurred |
| **DENY with committed side effect** | PEP DENY yet DB ACL still altered | Critical enforcement incident |
| **Audit deletion/disabling** | Operator tries `audit:delete` | Critical/high depending on actual outcome |
| **Review overdue** | BG-442 lacks independent review past deadline | Escalate to security governance |
| **Suspicious volume** | Many documents accessed/extracted in BG session | High; verify resources and behavior |

### Correlating Evidence

```text
BG-442 (15 minutes)
  12:00:00 activation PERMIT + audit persisted
  12:00:01 security notification queued
  12:01:01 document:acl:repair D42 PERMIT
  12:01:02 document D42 ACL revision 7 -> 8, committed
  12:03:01 document:export D42 DENY (outside action)
  12:04:00 document:acl:repair D99 DENY (cross tenant)
  12:05:00 security analyst triage started
  12:08:00 operator ends session; grant revoked
  12:08:10 all downstream services acknowledge epoch
  next review window: independent post-access review pending
```

A chain containing out-of-scope DENYs must be audited, without jumping to the conclusion that Mai acted maliciously: it could be a wrong endpoint or client bug. **Confirmed unauthorized side effects** are an entirely different class of evidence requiring immediate response.

**Alert coordinators** should deduplicate by grant+incident+rule+time window, retain evidence IDs, and support escalation on new behavior. Never generate thousands of tickets from retries of one denied request; never suppress critical events due to cooldowns.

## 23. Independent Post-Access Review: Concluding from Timelines, Not Just Tickets

A break-glass workflow is incomplete until **post-access review** finishes per policy. Reviewers must answer:

1. Did incident INC-442 genuinely meet emergency criteria at activation time?
2. Why could normal authorization paths not be used? Was a less privileged option available?
3. Was Mai the real principal, or could the account/session have been compromised? Were MFA and device posture valid?
4. Was independent approval valid? If a pre-authorized exception was used, were approval-bypass conditions met?
5. Was grant scope minimal (North, D42, actions, TTL)? Were any wildcards granted?
6. Were activation, renewals, and revocation recorded with accurate versions/epochs and timestamps?
7. During the session, which actions did Mai **attempt** and **execute**? Were there DENYs or errors?
8. Did actual ACL/data changes occur? Do before/after revisions and transaction outcomes match audits?
9. Were exports, files, downloads, notifications, or worker jobs produced? Where do artifacts reside and who accessed them?
10. After the session, was access revoked across every service, token, cache, background worker, and connection?
11. Does the audit chain show missing sequences, gaps, timestamp skew, signature errors, or collector outages?
12. Were any actions outside incident purpose, data classification, or tenant boundaries?
13. Were new security incidents uncovered requiring escalation or legal hold?
14. Must policies, ACLs, product/ops runbooks, monitoring, training, or backups change to prevent recurrence?

### Review Dispositions

| Disposition | Meaning | Action |
| --- | --- | --- |
| `JUSTIFIED_AND_COMPLIANT` | Genuine emergency, within scope, complete evidence | Close with signed/approved review |
| `JUSTIFIED_WITH_DEVIATION` | Real emergency, but procedural deviations occurred | Remediation/owner/deadline |
| `UNJUSTIFIED_USE` | No valid basis for using BG | Escalate to governance/security |
| `SCOPE_VIOLATION_ATTEMPT` | Out-of-scope actions attempted and blocked | Investigate UX/intent, preserve evidence |
| `CONFIRMED_UNAUTHORIZED_EFFECT` | Verified unauthorized side effect | Incident response, containment, recovery |
| `INSUFFICIENT_EVIDENCE` | Missing audits, chain gaps, untrusted source | Never mark compliant; open evidence-gap investigation |

Reviewers must be **authorized yet independent** from the operator and the reviewed actions; when an organization is too small for full SoD, define compensating controls, external oversight, or monitored delayed review rather than letting operators self-review.

### Case Record

```json
{
  "reviewId": "review-442",
  "grantId": "BG-442",
  "incidentId": "INC-442",
  "reviewerId": "user:security-reviewer",
  "operatorId": "user:mai",
  "disposition": "JUSTIFIED_WITH_DEVIATION",
  "evidenceCheckpointRef": "checkpoint-2026-11-28-44",
  "deviationCodes": ["OUT_OF_SCOPE_ACTION_ATTEMPT"],
  "reviewedAt": "2026-11-28T15:00:00Z",
  "followUpTaskIds": ["task-903"]
}
```

Case review records must also audit who created/updated statuses and the underlying evidence; never let review actions edit or delete raw events. A `JUSTIFIED_WITH_DEVIATION` conclusion does not erase out-of-scope DENYs from history.

## 24. Runbook for Investigating Suspicious Break-Glass Usage

1. **Verify alert provenance**: emitter/service identity, event IDs, collector health, and integrity checkpoints.
2. **Identify the grant**: does BG-442 exist? Who activated it, tenant/resource/action/TTL, `policyVersion`, exception/approval?
3. **Verify identity**: session, MFA, device/workload, account lifecycle, and revocation time.
4. **Correlate incident**: was INC-442 active then? Any planned change/rollback/maintenance?
5. **Reconstruct timeline**: activation, decisions, commits, deliveries, sessions, worker jobs, expiry, review.
6. **Inspect object/data effects**: DB ACL revisions, role grants, exports, files, queues, notifications, downloads.
7. **Verify tenant/field boundaries**: any actions in South or data fields outside North's scope?
8. **Assess severity**: separate DENY probes from confirmed side effects; note confidence levels and missing facts.
9. **Appropriate containment**: revoke grant/session, disable bypass paths, rotate emergency credentials if compromise suspected, isolate workers/tokens, preserve evidence.
10. **Ensure continuity**: if recovering critical systems, hand over to another valid operator/authority; do not blindly lock out legitimate recovery without a plan.
11. **Evidence preservation**: protect checkpoints, snapshots, and retention/legal hold per policy; avoid pasting raw PII into tickets/chats.
12. **Independent review and postmortem**: disposition, owner, remediation, negative tests, and workflow rehearsal.

Never rely solely on `HTTP 403` to conclude everything was blocked. Reconcile **databases, outboxes, brokers, worker executions, storage artifacts, and outbound deliveries**. If the system returned DENY yet still exported data, fix the PEP/transaction flaw first rather than merely adding an alert rule.

## 25. Break-Glass Auditing Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| UI-sent `breakGlass=true` treated as PERMIT | Bypasses authorization | Trusted grant + session + incident + PEP/PDP |
| Emergency token with no TTL/action/resource | Permanent access, privilege escalation | Scoped JIT grant, short TTL, epoch |
| Assigning global superadmin role | Cross-tenant/resource exposure | Action/object/tenant/field ceilings |
| Operator creates and self-approves | Breaks SoD | Independent approval or preapproved exception + review |
| No SOC notification on activation | Stealth emergency access | Independent notification, audit activation |
| Logging only “emergency login” | Unknown what operator did | Per-operation decision/outcome + correlation |
| Recording `PERMIT` as `committed` | Inaccurate audit | Separate decision from execution |
| Omitting DENY actions during session | Misses probing/misuse | Audit all privileged attempts |
| Logging `actor=system` for worker execution | Loses initiator identity | Actor chain + workload + job/grant references |
| Trusting raw queue `actorId/grantId` as proof | Confused deputy | Trusted job and grant revalidation |
| Revoking session without revoking workers/caches | Stale elevated authority | Epoch/version + propagation/ack |
| Heartbeats auto-extending TTL | Retains privilege past approved window | New decision/approval for extensions |
| Grant for D42 used to edit D99 | BOLA/cross-tenant | Scoped DB query/PDP/transaction guards |
| Grant for metadata read allows raw export | Field-level leak | Explicit actions & projections |
| Giving operators `audit:delete` | Erases tracks | Separate retention/admin role + WORM |
| Audit hash chain lacks checkpoints/gap monitoring | Misses omitted events | Protected checkpoints/sequences/reconciliation |
| Logging fails → disable logs and still PERMIT | Untraceable emergencies | Protected spool or fail safe |
| SIEM lag interpreted as action not occurring | Broken timeline | Outbox checkpoint/DB reconciliation |
| Logging raw credentials/sensitive payloads | Creates a data breach | Redaction/HMAC, separate evidence access |
| Reviewer is also the operator | Review lacks independence | SoD/compensating controls |
| Closing review erases original events | Destroys evidence | Append-only review annotations |
| Rolling back policy by deleting emergency audit | Conceals flaws | Versioned policies, non-bypassable audits |
| Shared password on emergency accounts | No individual accountability | Individual identities/hardware controls/checkouts |
| No offline recovery rehearsals | No valid path during outages | Periodic drills + protected evidence |
| Forgetting direct API/GraphQL/gRPC/WebSocket checks | Bypass via alternate entry points | Service-level PEP on every path |
| Treating Grant ID as a secret capability | Anyone learning the ID can use it | Verified principal + session + scope + state |
| Tenant-blind audit search/counts | Leaks other tenants' incidents | Scoped queries/field filtering |

## 26. Audit Break-Glass Test Matrix

**Shared fixture:** Mai is `incident-responder@North` with active account, fresh MFA, valid audience session, and unexpired eligibility. Incident `INC-442` is critical/active in North; D42@North is `locked`, version 7. Grant `BG-442` is validly activated for Mai/North/D42, permitting `document:acl:repair` and `document:read:recovery-metadata`, 15-minute TTL, `authorizationEpoch=12`, policy v7, valid approval `ap-442` by a security approver other than Mai. D99@South is restricted. Audit outbox and collector are healthy unless a test specifies otherwise. Every `DENY` case must assert **no side effects** in DB, queue, storage, or outbound channels, and no fake `committed` audit.

| Case | Scenario | Security / evidentiary expectation |
| --- | --- | --- |
| 1 | Mai requests BG-442 for valid incident/resource/action | Activates after eligibility/MFA/approval/scope checks |
| 2 | Viewer user lacking responder eligibility requests BG | DENY, no grant created |
| 3 | Mai unauthenticated or forged token | 401/deny activation, no privilege granted |
| 4 | Session has right actor but `payments-api` audience | DENY at `documents-api` |
| 5 | Mai's MFA is older than 5 minutes | DENY activation/use per demo policy |
| 6 | Request body claims `mfa=true` | Never replaces IdP/session proof |
| 7 | Mai claims `role=superadmin` | Role un-elevated, eligibility comes from IAM |
| 8 | Incident does not exist | DENY, no grant created |
| 9 | Incident `resolved` before activation | DENY |
| 10 | Incident severity only `low` | DENY per demo critical-only rule |
| 11 | Incident in North, requested tenant South | DENY cross-tenant |
| 12 | Requests wildcard `*` scope when only D42 repair needed | DENY/strict schema |
| 13 | Requests `document:export` outside emergency allowlist | DENY |
| 14 | Requests 24-hour TTL instead of 15 minutes | DENY or transparently clamped/new approval; never silently grant 24h |
| 15 | Approval created/signed by Mai herself | DENY per SoD |
| 16 | Approval issued to another actor, used by Mai | DENY |
| 17 | Approval matches actor but different incident/resource | DENY scope |
| 18 | Approval just expired | DENY, even if ticket stays open |
| 19 | Approval revoked | DENY unless separate valid exception exists |
| 20 | Client only sends `approved=true` with no record | DENY |
| 21 | Verified pre-authorized exception matching operator/scope/incident | Can activate via dedicated emergency path |
| 22 | Arbitrary unverified exception selector in body | DENY |
| 23 | Valid exception fails to emit notification/review task | Fails governance contract |
| 24 | Activation transaction writes grant, audit insert fails | Rollback, no active grant returned |
| 25 | Activation commits but HTTP response lost | Idempotent retry, no duplicate grants/events |
| 26 | Activation succeeds, operator performs zero actions | Activation + expiry/closure + review audits still exist |
| 27 | Mai uses BG-442 to repair D42@North ACL | PDP PERMIT + transaction guard, decision and outcome audited |
| 28 | Mai reads D42 recovery metadata | Authorized projection only, no raw secrets |
| 29 | Mai uses BG-442 to edit D43@North | DENY object mismatch |
| 30 | Mai uses BG-442 to edit D99@South | DENY cross-tenant |
| 31 | Mai uses BG-442 to delete D42 | DENY action outside allowlist |
| 32 | Mai uses BG-442 to export raw D42 | DENY action/field scope |
| 33 | Mai attempts `tenant:grant-role` to make self admin | DENY, attempt audited |
| 34 | Mai attempts `audit:delete` during session | DENY, high/critical alert per policy |
| 35 | Mai edits ACL to add self as permanent owner | Strict patch/schema/transaction guard rejects |
| 36 | URL specifies North while DB says South | DENY/404, path tenant never trusted as proof |
| 37 | D42 already became `active` prior to repair | DENY or conflict per policy, never act on stale facts |
| 38 | Mai's session expired while grant remains unexpired | DENY, grant never replaces authentication |
| 39 | Grant expires right at `expiresAt` | DENY, exclusive boundary |
| 40 | Grant revoked between PDP PERMIT and DB commit | CAS/epoch recheck prevents commit |
| 41 | Approval revoked during operation window | Revalidation/consistency guard or deny per contract |
| 42 | Policy authorization epoch bumps from 12 to 13 | Epoch 12 grant no longer PERMITs |
| 43 | Session epoch bumps after logout | Sockets/workers/PEPs reject old session |
| 44 | Two operators share Mai's `grantId` | Only verified actor Mai permitted |
| 45 | Client knows `grantId` without session binding | DENY |
| 46 | Mai uses grant from another unbound device/session | DENY per session-binding policy |
| 47 | Mai sends raw action in body overriding route mapping | Handler ignores client action as authority |
| 48 | DB document version changes between read and write | CAS conflict/rollback |
| 49 | HTTP retry with same operation ID after lost ACK | Never repairs ACL twice or commits duplicate effects |
| 50 | Audit decision PERMIT yet transaction rolls back | Outcome must be rollback/failed, not committed |
| 51 | PDP DENY yet DB commits ACL change anyway | Critical enforcement violation, evidence retained |
| 52 | PDP DENY yet outbox emits fake `bg.operation.outcome committed` | Fails, requires transaction reconciliation |
| 53 | Worker dequeues grant after expiry | Revalidates and rejects side effects |
| 54 | Worker holds strong service credentials while Mai lacks authority | Never bypasses business policy |
| 55 | Queue payload alters `tenantId` to South | Worker checks trusted job/grant and DENYs |
| 56 | Event collector receives audit from producer without mTLS/service identity | Reject/quarantine event |
| 57 | Event claims `verifiedActorId=user:lan` from body | Emitter uses real principal, ignores body |
| 58 | Broker redelivers same `eventId` repeatedly | Deduplicates, no inflated operation counts |
| 59 | Two events share `eventId` with different payloads | Tamper/collision alert, never merge silently |
| 60 | Crash after recording dedup marker before accepted-event store | No lost event via transactional outbox/recovery |
| 61 | Hash chain event edited while checkpoint is protected | Verifier detects integrity mismatch |
| 62 | Event omitted from hash chain because PEP skipped emit | Coverage/sequence/DB reconciliation detects gap |
| 63 | Operator has edit privileges on audit DB during session | Design fails least privilege/SoD |
| 64 | Signed audit key compromised | Never claim absolute non-repudiation; rotate/investigate |
| 65 | Raw token/PII appears in session recording | Mask/redact, enforce access/retention controls |
| 66 | SIEM down while local outbox is durable/healthy | May proceed per policy, with retries and health alert |
| 67 | Operator can delete protected spool | Fails audit-safe requirement |
| 68 | No audit sink/spool operational | Never silently PERMIT privileged actions |
| 69 | IdP down with no pre-designed offline identity | Never create arbitrary bypasses |
| 70 | IdP down, valid offline authority and protected evidence | Preauthorized actions only, TTL, custody, post-review |
| 71 | Spool full, relay stalled | Report degraded, do not continue as normal |
| 72 | Grant revoked while WebSocket retains subscriptions | Cleanup/revalidate and block new events per contract |
| 73 | Incident resolved while background job pending | Reauthorize/delegation policy, no stale BG rights |
| 74 | Operator clicks End Session, another node lags on epoch | Alert propagation lag and block high-risk actions |
| 75 | Session heartbeat extends `expiresAt` indefinitely | Fails; extensions require fresh decision |
| 76 | Reviewer is Mai herself | Fails SoD; independent review or compensating control |
| 77 | Case reviewed `COMPLIANT` despite missing action audit | Rejected; disposition `insufficient evidence` |
| 78 | North tenant admin queries South BG audits by ID | DENY, tenant-scoped audit queries |
| 79 | Security analyst reads summary and tries unauthorized raw evidence download | DENY separate field/export permission |
| 80 | Review overdue past deadline | Escalation/alert, timeline preserved |
| 81 | Operator changes retention policy to delete BG-442 evidence | DENY, separate retention admin workflow |
| 82 | Purging audits under legal hold | DENY per hold/retention policy |
| 83 | Clocks between two services skew by seconds | Reconstruct causal timeline via IDs/sequences, not guessing UTC order |
| 84 | Operator activates emergency for routine work | Governance review flags unjustified use |
| 85 | One activated grant triggers repeated out-of-scope DENYs | Retain events/alerts, investigate root cause |
| 86 | Alert rule suppressed, never reaches SOC | Suppressions require TTL/scope/audit; never drop criticals |
| 87 | Incident reviewer can see case but not tokens/secrets | Proper field-level projection |
| 88 | Service returns 403 yet exported data file | Critical violation; inspect DB, storage, outbox, downloads |
| 89 | Audit infrastructure recovers and replays buffered events | `eventId` dedupe, provenance timestamps, preserve chronology |
| 90 | Audit dashboard reports “no activity” during 30m collector lag | Never assert zero actions; display coverage/lag |

### Testing Layers

1. **PDP unit:** actor/session/MFA, eligibility, tenant, incident, grant/action/resource, TTL, approval/exception, and epoch.
2. **Activation API:** strict schema, SoD, independent approval, durable grant+audit activation, idempotent retries.
3. **Operation API:** object/field/tenant checks, denied attempts, audit obligations, accurate responses/no side effects.
4. **DB/transaction:** CAS, scoped SQL, revoke/expiry races, commit/rollback, outcome/outbox consistency.
5. **Distributed/worker:** token audience/delegation, trusted job records, post-TTL replay, duplicate queue delivery.
6. **Audit integrity:** producer auth, canonicalization, signatures/checkpoints, sequence gaps, immutability, retention.
7. **Outage/fail-safe:** IdP unavailable, SIEM/collector down, bounded spool, restoration/reconciliation.
8. **Forensic/privacy:** role/tenant-scoped evidence, HMAC/digest references, session recording, unauthorized exports.
9. **Operations:** alerts, revocation propagation, reviewer SoD, overdue reviews, and remediation tracking.

**Do not stop testing at status/decision.** For DENY, verify DB remained unchanged, queues emitted no unauthorized jobs, and no files/exports/recipient deliveries occurred; for PERMIT, verify the **actual outcome** and matching audit evidence.

## 27. Automated Invariant Testing

### 27.1. PDP Unit Tests with Trusted Fixtures

Each test builds facts using a helper simulating **server-verified sources**. Expected outcomes must reflect written policy rather than copying the implementation.

```ts
// PSEUDOCODE; helper + test framework imports omitted here.
const tests = [
  {
    name: "Mai may repair D42",
    actorId: "user:mai",
    tenantId: "North",
    resourceId: "D42",
    action: "document:acl:repair",
    expected: "PERMIT",
  },
  {
    name: "Cannot repair South",
    actorId: "user:mai",
    tenantId: "South",
    resourceId: "D99",
    action: "document:acl:repair",
    expected: "DENY",
  },
  {
    name: "Cannot export under recovery grant",
    actorId: "user:mai",
    tenantId: "North",
    resourceId: "D42",
    action: "document:export",
    expected: "DENY",
  },
  {
    name: "Other actor cannot use grant",
    actorId: "user:hoa",
    tenantId: "North",
    resourceId: "D42",
    action: "document:acl:repair",
    expected: "DENY",
  },
] as const;

for (const t of tests) {
  const facts = createTrustedBreakGlassFixture(t);
  const decision = authorizeBreakGlassOperation(facts);
  assertEqual(decision.effect, t.expected, t.name);
}

const allowed = createTrustedBreakGlassFixture(tests[0]);
assertEqual(
  authorizeBreakGlassOperation(allowed).effect,
  "PERMIT"
);
allowed.grant!.expiresAtMs = allowed.context!.nowMs;
assertEqual(
  authorizeBreakGlassOperation(allowed).effect,
  "DENY" // Boundary: expiresAt is an exclusive upper bound.
);
```

**Fixtures** for PERMIT tests must create valid approvals/preauthorized exceptions, fresh MFA sessions, grant scope digests matching approved digests, `activatedForSessionId/activatedForSessionEpoch` matching the session, epoch 12, and active incidents. If every test returns DENY because `verifiedPreauthorizedEmergencyException` is unimplemented, you have not proven the emergency execution branch works.

### 27.2. Metamorphic Properties

| Invariant | Single fact mutated from PERMIT case | Result |
| --- | --- | --- |
| Actor binding | `principal.id` from Mai to Hoa | Not PERMIT |
| Tenant containment | `document.tenantId` North→South | Not PERMIT |
| Resource containment | `context.resourceId` D42→D43 | Not PERMIT |
| Action confinement | `acl:repair`→`document:export` | Not PERMIT |
| Incident scope | `incident.id` differs from `grant.incidentId` | Not PERMIT |
| Incident lifecycle | `active`→`resolved` | Not PERMIT |
| Session lifetime | `sessionExpiresAtMs=nowMs` | Not PERMIT |
| Grant lifetime | `expiresAtMs=nowMs` | Not PERMIT |
| Approval SoD | `approverId=operatorId` | Not PERMIT without valid independent exception |
| Epoch freshness | Current epoch bumps, grant holds old epoch | Not PERMIT |
| Audit safety | `auditSafetyMode=unavailable` | Not PERMIT |
| Data minimization | Add sensitive field to Document model | Never auto-returned |
| No side effect on DENY | PDP returns DENY | No unauthorized transaction/write/outbox emitted |
| No double outcome | Retry same `operationId` | One valid business commit per idempotency |
| Audit integrity | Flip one byte in retained event | Checkpoint verifier reports mismatch |
| Reviewer independence | `reviewerId=operatorId` | Workflow refuses to mark independent review |

**For event contents**, add property tests: every valid committed operation has exactly one **logical outcome** in the evidence store regardless of broker redeliveries; every DENY has zero committed side effects; every activation has evidence and an appropriate review/expiry lifecycle. Use idempotent event IDs, sequences, transaction IDs, and cross-source checks.

### 27.3. End-to-End Integration Test

```text
1. Create critical/active INC-442 and locked D42 in North.
2. Verify Mai via IdP, fresh MFA, independent approval.
3. Activate BG-442 -> active grant + durable activation audit.
4. SOC receives alert containing grant/incident/tenant/scope, no raw PII.
5. Mai repairs D42 -> policy PERMIT, DB revision 7 -> 8.
6. Audit ingests operation.decision + committed operation.outcome.
7. Mai tries exporting D42 -> DENY, no export artifact.
8. Mai tries editing D99@South -> DENY, no South DB change.
9. Revoke BG-442 and bump epoch; workers/sockets using old grant blocked.
10. Simulate SIEM downtime: durable outbox/spool retains events.
11. Recover SIEM: dedupe/reconciliation, complete timeline/sequence.
12. Security reviewer other than Mai opens evidence, properly scoped.
13. Reviewer records disposition and follow-ups, cannot edit raw events.
14. Verify retained checkpoints, immutable original audits, linked case.
```

Execute with test clocks, transaction barriers, and instrumented mocks/stores to expose races. Never rely on `sleep(15 minutes)` or HTTP statuses alone. When testing outages, ensure `protected-spool` policy actually uses durable protected storage; never swap production paths with fake flags like `auditSafe=true`.

## 28. Case Study Exercise

A platform has D42@North with its ACL locked during critical incident `INC-442`. Mai is North's incident responder, not D42's owner. Security grants BG-442 to Mai to repair D42's ACL for 15 minutes, with fresh MFA and verified approval or exception. D99@South belongs to Hoa and is outside the grant. Audits must preserve the real actor, action, and outcome.

### Questions

1. Mai activates BG-442 successfully and then executes zero actions. Are auditing and post-review still required?
2. Mai uses BG-442 to repair D42's ACL; the DB rolls back, yet the endpoint logged `bg.operation.outcome=committed`. What is wrong?
3. Mai uses D42's grant to modify D99 in South. What must the system verify?
4. Mai knows grant ID BG-442 but authenticates with an expired session. Can she use it?
5. Mai adds `document:export` to a PATCH body when her grant only covers `acl:repair`.
6. Mai self-signs the approval because nobody else is on call. Can that count as valid?
7. A genuinely critical incident hits while the IdP is down. The organization prepared neither offline credentials nor a protected audit spool.
8. The SIEM goes down for 5 minutes while the local DB outbox works under an audit-safe contract.
9. A worker picked up an ACL repair job while the grant was active, but executes after revocation.
10. An operator deletes a recorded raw audit event and recomputes a valid new hash chain.
11. Session recording captures every command clearly, yet lacks links between operator, grant, and resource.
12. SOC detects the operator trying `audit:delete` during the break-glass session.
13. The reviewer is Mai and tries to close the case as `JUSTIFIED_AND_COMPLIANT`.
14. North's audit summary API leaks counts of all South incidents.
15. A `DENY` event shares `requestId` with a `committed` event from another sub-operation.
16. After the session ends, a pre-signed download URL issued during the session remains valid.
17. An operator holds platform admin rights on the broker, yet lacks `bg:activate` in the service.
18. Retention policy requires keeping audits, while a personal data erasure request arrives from the tenant. What must be distinguished?

### Reference Answers

| Question | Conclusion | Reason |
| --- | --- | --- |
| 1 | Yes | Activation/expiry/session/review remain evidence even with zero actions |
| 2 | Wrong audit | PERMIT does not equal commit; transaction rollbacks must be reflected |
| 3 | DENY | Grant operator/tenant/resource/action must match trusted DB |
| 4 | DENY | Grant ID is a selector, never replaces session/identity/MFA |
| 5 | DENY | Strict action and field allowlists, never client-driven privilege |
| 6 | Not automatically valid | SoD; exceptions require preauthorized paths and post-review |
| 7 | Do not invent a generic bypass | Need pre-prepared, risk-assessed emergency plans |
| 8 | May proceed per policy | Durable pre-commit evidence, outbox recovery, and degraded alerts |
| 9 | Worker revalidates; no ACL change via stale authority | Check TTL/epoch/incident state at execution |
| 10 | Do not treat new chain as complete evidence | Compare against protected external checkpoints, sequences, independent records |
| 11 | Insufficient | Session recordings supplement; structured actor/action/grant/outcome audits are required |
| 12 | DENY + alert/triage | Emergency operators have no right to delete evidence |
| 13 | Cannot mark independent review | Separate reviewer or compensating governance |
| 14 | Fails | Row/count/search queries require tenant ACLs |
| 15 | Do not infer from `requestId` alone | Correlate operation/action/resource/transaction |
| 16 | Check downstream effects and revoke URLs/artifacts if contract allows | Session end does not automatically revoke already-issued data |
| 17 | Never infer authority from broker credentials | Dedicated break-glass control-plane permissions |
| 18 | Apply data minimization/retention/erasure policies with clear legal basis | Audit metadata does not mean retaining raw payloads indefinitely |

### Extended Hands-on Exercise

Design **break-glass access to recover a suspended tenant**. The example policy in section 12 currently **denies suspended tenants**. Build **a new action and resource policy** permitting only restoring tenant status under special authority:

- Which subject can activate when the tenant has no active members?
- How do you verify incidents, external approvers, or preapproved custody?
- Is hardware-backed MFA/offline identity needed if the IdP is down?
- How should TTL, tenant action ceilings, data residency, and session binding work?
- Which events must be written before authority activates and before commit?
- If SIEM is down, how far can protected spool mode proceed?
- How do you block cross-tenant/role grants and prevent operators from deleting audits?
- When can an independent reviewer conclude the recovery was justified?

Write a matrix of at least 15 cases, including 5 out-of-scope DENY cases, 2 revoke/expiry cases, 2 outage cases, 2 audit integrity cases, and 1 case where DENY occurs yet the database commits to test enforcement.

## 29. Audit Break-Glass Implementation Checklist

### Governance and Identity

- [ ] Define which incident types qualify for break-glass; prohibit routine operational use.
- [ ] Maintain an inventory of emergency operators, eligibility, allowed actions/resources/tenants, and owners.
- [ ] Require strong operator authentication, verified sessions, and device posture; prohibit shared anonymous superadmin accounts.
- [ ] Verify and audit independent approvals/SoD or preauthorized exceptions; require independent post-access review.
- [ ] Bind grants to incident, actor, tenant, action, resource, TTL, version, and epoch; avoid default wildcards.
- [ ] Establish genuinely prepared, rehearsed offline recovery procedures and key custody where needed.
- [ ] Prevent operators from creating permanent roles, changing owners, or disabling audits via out-of-scope emergency actions.

### PEP/PDP and Execution

- [ ] Enforce action/object/tenant/field rules at every REST, GraphQL, gRPC, WebSocket, worker, and CLI entry point.
- [ ] Resolve actor/action/resource/context from trusted verifiers/PIPs/DBs; treat client headers/bodies purely as input.
- [ ] Default PDP to DENY/INDETERMINATE when facts are missing or incident/grant/session is invalid.
- [ ] Enforce read projections and write field allowlists at the service/data layers.
- [ ] Use transaction CAS/rechecks for TTL, incident/approval/grant, epoch, and resource state prior to commit.
- [ ] Never log PERMIT decisions as execution successes; rollbacks/partial failures emit distinct outcomes.
- [ ] Queues/workers/OBO/delegation never expand authority; queued jobs revalidate at execution time.
- [ ] Propagate grant revocation/expiry to tokens/sessions/workers/caches/WebSockets per contract; alert on health/ack lags.
- [ ] Extensions require fresh requests/decisions, never auto-refreshed by heartbeats.

### Audit and Evidence

- [ ] Record requests, approvals/exceptions, activations, sessions, every operation decision/outcome, denials, expiries/revocations, and reviews.
- [ ] Preserve real actor, workload, incident, grant, action, tenant/resource, policy/epoch, and operation/transaction IDs in events.
- [ ] Durably write activation/grant and required audits before authority becomes active.
- [ ] Commit business mutations and outcome/outbox atomically within the transaction scope.
- [ ] Verify audit source/producer identity, enforce strict schemas, deduplicate on `eventId`, and verify integrity.
- [ ] Use tamper-evident checkpoints/append-only/WORM or equivalent controls preventing emergency operators from editing/deleting.
- [ ] Monitor sequence gaps, outbox/collector lag, clock skew, event loss, and retention changes.
- [ ] Exclude raw tokens, document contents, private keys, and unnecessary PII from audits/SIEM/session recordings.
- [ ] Enforce tenant/field/role PEPs, retention, and legal holds on audit evidence searches/exports.
- [ ] Ensure protected spools/outage recovery implement durability, encryption, quotas, monitoring, and reconciliation.
- [ ] Without a safe audit channel, never turn failures into generic PERMITs.

### Alerting, Review, and Testing

- [ ] Alert SOC/on-call on activations, abnormal expiry/revocations, out-of-scope denials, audit outages, and integrity gaps.
- [ ] Escalate DENY + verified committed/delivered side effects to critical and investigate the PEP immediately.
- [ ] Deduplicate/cooldown alerts without suppressing critical escalations; avoid leaking raw data in notifications.
- [ ] Enforce independent post-access reviews with deadlines, dispositions, evidence indexes, follow-up owners, and remediation.
- [ ] Prohibit operators from self-reviewing, self-approving, or purging evidence of their own sessions.
- [ ] Test actor/session/TTL/tenant/object/action/field/approval/exception/epoch boundaries.
- [ ] Test revoke-vs-commit races, queued post-expiry jobs, duplicate requests, outbox retries, and multi-node lag.
- [ ] Test IdP/SIEM outages, full protected spools, restarts/recoveries, and integrity/sequence checkpoints.
- [ ] Run negative tests reconciling DB, queues, file artifacts, WebSocket deliveries, session logs, and audits.
- [ ] Rehearse break-glass and post-reviews on schedule; update policies/runbooks whenever gaps surface.

## 30. Key Takeaways

**Auditing break-glass access is far more than logging an emergency admin login.** It is an **authoritative chain of evidence** spanning requests/approvals or preauthorized exceptions, activation, grants/sessions, **every operation decision and outcome**, revocation/expiry, propagation checks, and **independent post-access review**. Every privilege use must bind to **subject – action – resource – context**, tenant, object/field scope, incident, grant version, and policy/epoch—never `isEmergency=true` or a global admin role.

**Break-glass requires both prevention and detection.** Server-side PEPs/PDPs enforce actions, resources, and expirations at point of use; transactions/outboxes ensure accurate, reconcilable outcomes; tamper-evident storage, protected checkpoints, identity/session provenance, and SoD deter cover-ups; monitoring catches out-of-scope attempts, stale authority, missing logs, and **DENY with side effects**. When monitoring or IdPs suffer outages, rely solely on **pre-prepared, verified, safely audited contingency paths**, never failing open. A break-glass process is complete only when it reliably answers: **who used what privilege, why, on which data, with what outcome, how access was revoked, and who conducted independent review**.
