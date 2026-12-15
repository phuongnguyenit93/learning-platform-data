# Time Limits

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **impersonation** (acting on behalf of a user) requires **explicit time limits**, in addition to conditions on subject, action, resource, and tenant.
2. Distinguish **approval validity period**, earliest permitted start time (`not-before`), **absolute impersonation session expiry**, **idle timeout**, access token lifetime, and revocation time.
3. Compute effective validity from the **strictest limit** among policy, approval, support agent's auth session, membership, and token; never let refreshes or continuous activity extend a session indefinitely.
4. Design a **server-side PEP/PDP** that verifies operator, target, tenant, action, resource, audience, MFA, approval/ticket, and time; apply **deny by default**, RBAC, ABAC, object-level checks, and tenant isolation.
5. Write TypeScript examples, audit both actor and target completely, handle revocation, races/TOCTOU, background jobs, and test time-spoofing, stale sessions, and confused deputies.

## 1. Why Must Impersonation Have Time Limits?

In a multi-tenant SaaS platform, a support agent may need to **view the UI in a user's context** to reproduce a bug. This is a **highly sensitive** capability: the support agent can view or perform what the target user is allowed to do **within the approved scope**, excluding actions forbidden by policy.

For example: support operator Mai needs to inspect case **C42** in tenant **North** under user **Lan's** context to resolve a ticket. The ticket is approved for a specific window. The impersonation session should be opened **short-lived**, bound to exact actor – target – tenant – ticket – case – actions, and ended when time runs out or upon revocation.

**Without time limits**, a support session opened last month could keep reading data after the ticket closed, the user left the organization, or the operator lost permissions. A token still having a valid signature does not prove an approved support permission **remains valid**.

```text
Mai (support operator, real actor)
   |
   | Approved Ticket T17
   v
Impersonation session S17
   |  tenant = North
   |  target = user:lan
   |  resource = case:C42
   |  actions = [case:read, case:comment]
   |  maximum 15 minutes, idle timeout 5 minutes
   v
Case API: evaluates permissions before every operation
```

**Core rule:** Impersonation is not "logging in as Lan" by replacing `subjectId` and erasing Mai's trail. The system always maintains **two identities**: the **real actor** and the **effective/target subject**, while bounding authority by **action, resource, tenant, and time**.

## 2. Identities That Must Not Be Mixed

| Component | Example | Role |
| --- | --- | --- |
| **Operator/actor** | `user:mai` | Support staff actually initiating/sending requests |
| **Target/effective user** | `user:lan` | User whose UI/context is being simulated |
| **Approver** | `user:lead` | Person approving support access per workflow |
| **Tenant** | `North` | Organizational boundary holding viewed data |
| **Resource** | `case:C42` | Specific object within scope |
| **Workload/executor** | `service:support-case-worker` | Service processing background tasks if any |
| **Session ID** | `imp-s17` | Server-side reference to the issued session |
| **Ticket/approval** | `T17` / `approval-17` | Justification and approval evidence, time-bounded |

Logs must record **Mai as the actor**, **Lan as the target**, and **North as the tenant**, rather than replacing the entire identity with Lan so support activity looks as if Lan initiated it.

### Impersonation Differs from Delegation

**Delegation** typically means principal A proactively grants B a limited set of rights to act on A's behalf. **Impersonation** in support scenarios often stems from a **privileged workflow**, where the target might not even directly issue a delegation grant. Therefore it requires **support workflows, approvals, least-privilege access, and stricter auditing**. An impersonation session does not implicitly turn into a delegation token transferable to others.

### Impersonation Differs from Authentication

An operator authenticated via IdP is **not sufficient** to start a support session. Authentication identifies Mai; authorization must also answer:

- Does Mai have `impersonation:start` for tenant North, target Lan, and case C42?
- Does the ticket/approval match tenant/user/case, remain unexpired, and have approval from an authorized person?
- Was step-up MFA verified recently enough?
- Is the time window currently open?
- Are actions inside the session restricted, e.g., only `case:read` and `case:comment`, excluding `billing:refund` or `user:change-password`?

## 3. Five Clocks/Deadlines to Distinguish

| Mechanism | Meaning | Example | How to Check |
| --- | --- | --- | --- |
| **Approval not-before** | Cannot activate before this timestamp | `10:00` | `now >= approval.notBefore` |
| **Approval expires-at** | Approval is unusable from this point onward | `10:30` | `now < approval.expiresAt` |
| **Absolute session TTL** | Maximum lifetime measured from start | 15 minutes | `now < session.startedAt + 15m` |
| **Idle timeout** | Limit since last valid accepted activity | 5 minutes | `now - lastActivityAt < 5m` |
| **Access-token TTL** | Lifetime of the current session-representing token | 2 minutes | Token valid, `now < token.exp` |

Also account for **Mai's original auth session expiry**, **Lan's membership expiry**, **Mai's role/permission expiry**, **ticket closure time**, and manual **revocation**. Any of these events can invalidate the session **before** the absolute TTL ends.

**Boundary convention:** At the exact timestamp `expiresAt`, the session is **already expired**. The valid interval is typically **[notBefore, expiresAt)**. Never use `now <= expiresAt`, which grants one extra request right at expiration.

## 4. Illustrative Timeline and Effective Deadline

Assume all timestamps below are **UTC on the server clock**:

| Timestamp | Fact |
| --- | --- |
| 10:00 | Approval T17 becomes valid |
| 10:01 | Mai completes step-up MFA |
| 10:03 | Mai starts impersonation session S17 |
| 10:12 | Mai's original login session expires |
| 10:18 | 15-minute absolute limit measured from 10:03 |
| 10:25 | Lan's membership in North expires |
| 10:30 | Approval T17 expires |

In this example design, **S17's absolute limit is only until 10:12**, because that is the earliest constraint: the operator's auth session expires before the 10:18 session TTL, 10:25 membership, and 10:30 approval.

```text
10:00       10:03           10:12          10:18          10:30
  |-----------|---------------|--------------|--------------|
 Approval  Session        Actor auth      Max 15m      Approval
 opens     starts         expires         would end   expires
              [===========)
              S17 actually expires at 10:12
```

If Mai's last valid activity was at 10:05, the 5-minute idle limit can **expire the session at 10:10**, even though absolute expiry is 10:12. Every new request must check **both**.

### Conceptual Formula

```text
absoluteEnd = min(
    startedAt + policyMaxSessionDuration,
    approval.expiresAt,
    actorAuthSession.expiresAt,
    targetMembership.expiresAt,
    operatorPermission.expiresAt (if applicable)
)

idleEnd = lastAcceptedActivityAt + policyMaxIdleDuration

request PERMIT only when:
    now >= notBefore
    AND now < absoluteEnd
    AND now < idleEnd
    AND now < signedAccessToken.exp
    AND permission / tenant / resource / revocation conditions hold
```

In practice, some facts (e.g., role revocation, ticket status) are **booleans/states** rather than timestamps; they must also be checked and cannot be replaced by `min`.

## 5. Absolute TTL, Idle Timeout, and Token TTL Do Not Substitute for One Another

### Absolute TTL

**15 minutes** is the maximum lifetime of session S17 from start, **not a deadline extended on every request**. A continuously active user must still not be able to stretch a session into hours.

### Idle Timeout

If **5 minutes** pass with no **authenticated and authorized** activity, the session must stop working. Never count `401`/`403` requests, unverified pings, or blind background heartbeats as activity that refreshes idle time.

### Access-Token TTL

An impersonation token may live only **2 minutes**. Token expiry **does not necessarily** mean the server session has ended, yet minting a new token is allowed only if the server session **is still valid** and policy permits it. **Never issue an unbounded refresh token** outliving the absolute TTL.

### Approval TTL

A 30-minute approval **does not grant** a 30-minute impersonation session if policy caps sessions at 15 minutes, nor does it permit extending an old session up to the approval deadline. If an operator needs longer support, **close the session, re-evaluate, and issue a new session** under proper approval workflow, with retry limits and auditing to prevent infinite re-extension.

## 6. Trusted Time Fact Sources

A client might send:

```json
{
  "targetUserId": "user:lan",
  "tenantId": "North",
  "durationMinutes": 480,
  "expiresAt": "2099-01-01T00:00:00Z",
  "mfaVerified": true
}
```

**Never** copy `expiresAt` or `mfaVerified` from the body as authorization inputs. The server must compute TTL bounds from policy and verified facts.

Typical trusted sources:

- **Server/DB clock** synchronized and controlled, UTC timestamps with explicit millisecond/second units.
- **Approval record** in internal storage, with `notBefore/expiresAt/status`, approver, ticket, tenant, actor, target, and scope.
- **Authenticated operator session** verified by IdP/BFF, including session expiry and step-up MFA timestamp.
- **Target membership** and operator permissions from PIP, with expiration/authorization epoch.
- **Impersonation session record** issued by backend, never held in localStorage or frontend as source of truth.

**Never trust:** client machine clock, self-declared HTTP headers, ambiguous-timezone date strings, unverified decoded JWTs, tokens whose `exp` check was skipped, unsynchronized worker clocks, or browser-only session state.

**Units and timezones:** JWT NumericDate is normally in **seconds**, whereas JavaScript `Date.now()` is in **milliseconds**. Mixing them up by 1,000x can allow expired tokens for ages. Store UTC epochs with consistent types/units, convert at boundaries, and test exact boundary values.

**Clock skew:** Across multiple nodes, enforce NTP/DB clock sync and measured skew bounds; never arbitrarily "add 10 minutes" to hide drift. Allowing a few seconds of leeway in token verification (if accepted by policy) **must never silently extend the server-side deadline of impersonation authority**.

## 7. Session Start and End Workflow

```mermaid
flowchart TD
    A[Operator authenticated + step-up MFA] --> B[Request impersonation for target in tenant, case]
    B --> C[PEP loads approval/ticket and principals]
    C --> D[PDP: action, tenant, target, scope, not-before, expiry]
    D --> E{PERMIT?}
    E -->|No| X[DENY + audit attempt; no session created]
    E -->|Yes| F[Transaction: short-TTL session + audit + outbox]
    F --> G[Issue short-lived token bound to sessionId/audience]
    G --> H[Request in impersonation context]
    H --> I[Verify token + session/approval/permission server-side]
    I --> J{Within all deadlines, scope, and permissions?}
    J -->|No| K[DENY; revoke/expire if needed; audit]
    J -->|Yes| L[Execute permitted action/field/object]
    L --> M[Atomic update lastAcceptedActivityAt within bounds]
    M --> H
    H --> N[Operator stops / timeout / admin revokes]
    N --> O[End session + invalidate token/lease + audit]
```

**Can expire at any moment:** between requests, while a tab sits open, when a ticket closes, when the operator loses permissions, or when the target is disabled. The UI should reflect state and halt interactions, but the **backend** is the final decision point.

## 8. Approvals, Tickets, and MFA Have Separate Lifetimes

A trustworthy **approval** must bind precisely:

| Field | Example | Guarantee |
| --- | --- | --- |
| `approvalId` / `ticketId` | `ap-17` / `T17` | Traces justification and workflow |
| `operatorId` | `user:mai` | Prevents another operator reusing the approval |
| `targetUserId` | `user:lan` | Prevents changing target post-approval |
| `tenantId` | `North` | Prevents using North approval for South |
| `caseId` | `C42` | Restricts to exact object scope |
| `allowedActions` | `case:read, case:comment` | Excludes password, billing, role, export |
| `approvedBy` | `user:lead` | Enforces separation of duties if required by policy |
| `notBefore, expiresAt` | Server-stored window | Blocks early or post-expiry use |
| `status, version` | `approved, 4` | Detects revocation/approval changes |

**Step-up MFA** proves the actor recently completed heightened authentication per IdP; it **does not replace** approval. For instance, require MFA within **5 minutes of session start**, and policy can require fresh MFA again for sensitive actions. Never accept `mfaPassed=true` from the client.

**Approval is not a blank check.** If an approver permits viewing C42 yet the operator submits `caseId=C99`, the backend must still block it at the object-level PDP. An approval canceled mid-session must cause subsequent requests to be denied.

## 9. Permissions Inside Impersonation Must Also Be Scoped

A short TTL cannot save an overly broad session. The example design permits:

- **Only tenant North**.
- **Only target Lan**.
- **Only case C42**.
- **Only actions `case:read` and `case:comment`**.
- **Only service/audience `case-api`**.
- **Forbidden from changing passwords, MFA, roles, billing, owners, bulk-exporting data, creating API keys, approving transfers, deleting tenants, or forwarding permissions**.

Even for `case:read`, field projection may return only `id/title/summary`, excluding secrets or fields irrelevant to support. For `case:comment`, the server must mark the comment "support operator acting for target" instead of forging a comment authored directly by Lan.

**Effective authority = intersection** of approved impersonation permissions, current target permissions, support policy, role/tenant/object, field, and context. If the target can no longer view C42, the operator cannot borrow the support session to keep reading, unless an explicit **separate** override workflow is authorized and fully audited.

## 10. Never Use Impersonation to Bypass Other Boundaries

| Bypass | Why Dangerous | Defense |
| --- | --- | --- |
| Use operator's `role=admin` to read whole tenant | Mixes technical privileges with target rights | Verify both operator support scope and target/object permissions |
| Client alters `X-Impersonate-User` | Arbitrary "login as" | Reject unsigned/non-server-session-bound headers |
| North session called against South | Cross-tenant | Bind tenant and verify PIP membership in exact tenant |
| C42 session reads C99 | BOLA/IDOR | Bind resource ID, query scoped by tenant and object |
| `case:read` used to invoke `case:export-all` | BFLA | Server-side action allowlist |
| Post comment as if Lan wrote it | Loses provenance/repudiation | Audit actor + effective subject, show proper attribution |
| Use expired session via GraphQL/gRPC/workers | Entry point missing PEP | Central enforcement across all entry points |
| Token unexpired yet approval revoked | Stale privileges | Check session and approval/revocation epoch |

**An impersonation session ID is not authority by itself.** Knowing `imp-s17` does not automatically grant permission to start, extend, use, or read the session's audit logs; the server must verify token/actor, tenant, action, and session record.

## 11. Illustrative Data Contracts in TypeScript

The following example models a support session with **15-minute maximum**, **5-minute idle timeout**, and **2-minute max access token**, allowing only `case:read` and `case:comment`. This is **educational pseudocode**: real IdP, session/token verifiers, DB, transactions, audits, cache invalidation, and HTTP must be implemented in a real system.

### 11.1. Subjects, Tenant, Approval, and Objects

```ts
type Effect = "PERMIT" | "DENY";
type SupportAction = "case:read" | "case:comment";
type SessionStatus = "active" | "revoked" | "ended" | "expired";
type ApprovalStatus = "approved" | "revoked" | "expired";

type SupportActor = {
  id: string;
  accountActive: boolean;
  supportPermissionActive: boolean; // From authoritative IAM/PIP.
  permissionExpiresAtMs: number;
};
type ActorAuthSession = {
  actorId: string;
  active: boolean;
  expiresAtMs: number;
  verifiedMfaAtMs: number | null;
};
type TargetUser = {
  id: string;
  accountActive: boolean;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type TargetMembership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  expiresAtMs: number;
};
type CaseResource = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  readerUserIds: string[];
  commenterUserIds: string[];
  status: "open" | "closed";
  version: number;
};
type SupportApproval = {
  id: string;
  operatorId: string;
  targetUserId: string;
  tenantId: string;
  caseId: string;
  approvedById: string;
  ticketId: string;
  ticketStatus: "open" | "closed";
  allowedActions: SupportAction[];
  status: ApprovalStatus;
  notBeforeMs: number;
  expiresAtMs: number;
  version: number;
};
type ImpersonationSession = {
  id: string;
  actorId: string;
  targetUserId: string;
  tenantId: string;
  caseId: string;
  approvalId: string;
  approvalVersion: number;
  allowedActions: SupportAction[];
  audience: "case-api";
  startedAtMs: number;
  absoluteEndMs: number;
  lastActivityAtMs: number;
  status: SessionStatus;
  securityEpoch: number; // Bumped when session is revoked/invalidated.
};
type VerifiedTokenProof = {
  sessionId: string;
  actorId: string;
  targetUserId: string;
  tenantId: string;
  audience: string;
  tokenType: "impersonation-access";
  issuedAtMs: number;
  expiresAtMs: number;
  securityEpoch: number;
};
type TrustedRequestContext = {
  verifiedActorId: string;
  tenantId: string;
  targetUserId: string;
  caseId: string;
  action: string;
  audience: string;  // Determined by API/service, never body.
  nowMs: number;     // Server time.
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
  absoluteEndMs?: number; // Present only on issuance PERMIT.
};

const POLICY_VERSION = "support-impersonation-time-v1";
const MAX_SESSION_MS = 15 * 60_000;
const MAX_IDLE_MS = 5 * 60_000;
const MAX_TOKEN_MS = 2 * 60_000;
const MFA_MAX_AGE_MS = 5 * 60_000;
const ALLOWED_ACTIONS: readonly SupportAction[] = [
  "case:read", "case:comment",
];

const outcome = (
  effect: Effect, reason: string, absoluteEndMs?: number
): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION, absoluteEndMs,
});

function validTime(n: unknown): n is number {
  return typeof n === "number" &&
    Number.isSafeInteger(n) && n >= 0;
}
function recentMfa(n: number | null, nowMs: number): boolean {
  return validTime(n) && n <= nowMs &&
    nowMs - n <= MFA_MAX_AGE_MS;
}
function isAllowedAction(x: unknown): x is SupportAction {
  return x === "case:read" || x === "case:comment";
}
function validActionSet(a: unknown): a is SupportAction[] {
  return Array.isArray(a) && a.length >= 1 &&
    a.length <= ALLOWED_ACTIONS.length &&
    a.every(isAllowedAction) && new Set(a).size === a.length;
}
```

**Source facts:** `SupportActor` comes from IAM/PIP, `ActorAuthSession` from verified session/IdP, `TargetMembership` and `CaseResource` from business systems, `SupportApproval` from approval workflow, and `ImpersonationSession` from server-managed DB. Clients must never fabricate objects matching TypeScript interfaces to pass policy.

### 11.2. Checking Target Permissions on Exact Case

```ts
function canTargetUseCase(
  target: TargetUser | null,
  resource: CaseResource | null,
  action: SupportAction,
  tenantId: string
): boolean {
  if (!target || target.accountActive !== true ||
      typeof target.id !== "string" || !target.id ||
      !resource || typeof resource.id !== "string" || !resource.id ||
      resource.tenantId !== tenantId ||
      resource.status !== "open" ||
      !Array.isArray(resource.readerUserIds) ||
      !Array.isArray(resource.commenterUserIds) ||
      !resource.readerUserIds.every(id => typeof id === "string") ||
      !resource.commenterUserIds.every(id => typeof id === "string") ||
      !validTime(resource.version)) return false;

  const isOwner = resource.ownerUserId === target.id;
  if (action === "case:read") {
    return isOwner || resource.readerUserIds.includes(target.id);
  }
  if (action === "case:comment") {
    return isOwner || resource.commenterUserIds.includes(target.id);
  }
  return false;
}
```

**Do not use Mai's support role to bypass Lan's permissions on C42.** If target Lan lacks `case:read` on C42, impersonation does not grant it. Some products have separate support overrides, but those must be distinct workflows/PDP actions, never implicitly enabled inside the function above.

## 12. Start PDP: Determining the Earliest Limit

### 12.1. Facts for Session Creation

```ts
type StartFacts = {
  actor: SupportActor | null;
  actorAuthSession: ActorAuthSession | null;
  target: TargetUser | null;
  targetMembership: TargetMembership | null;
  tenant: Tenant | null;
  caseResource: CaseResource | null;
  approval: SupportApproval | null;
  context: TrustedRequestContext | null;
};
```

### 12.2. Session Issuance Decision

```ts
function authorizeImpersonationStart(f: StartFacts): Decision {
  const { actor, actorAuthSession: auth, target,
    targetMembership: member, tenant, caseResource: resource,
    approval: ap, context: c } = f;

  if (!c || c.action !== "impersonation:start" ||
      c.audience !== "case-api" ||
      !validTime(c.nowMs) ||
      typeof c.tenantId !== "string" || !c.tenantId ||
      typeof c.targetUserId !== "string" || !c.targetUserId ||
      typeof c.caseId !== "string" || !c.caseId) {
    return outcome("DENY", "INVALID_START_CONTEXT");
  }
  if (!actor || actor.accountActive !== true ||
      actor.supportPermissionActive !== true ||
      typeof actor.id !== "string" || !actor.id ||
      c.verifiedActorId !== actor.id ||
      !validTime(actor.permissionExpiresAtMs) ||
      actor.permissionExpiresAtMs <= c.nowMs) {
    return outcome("DENY", "OPERATOR_NOT_AUTHORIZED");
  }
  if (!auth || auth.actorId !== actor.id ||
      auth.active !== true ||
      !validTime(auth.expiresAtMs) ||
      auth.expiresAtMs <= c.nowMs ||
      !recentMfa(auth.verifiedMfaAtMs, c.nowMs)) {
    return outcome("DENY", "VALID_OPERATOR_SESSION_AND_MFA_REQUIRED");
  }
  if (!tenant || tenant.id !== c.tenantId ||
      tenant.status !== "active" ||
      !target || target.accountActive !== true ||
      target.id !== c.targetUserId ||
      target.id === actor.id ||
      !member || member.active !== true ||
      member.subjectId !== target.id ||
      member.tenantId !== tenant.id ||
      !validTime(member.expiresAtMs) ||
      member.expiresAtMs <= c.nowMs) {
    return outcome("DENY", "TARGET_OR_TENANT_INVALID");
  }
  if (!resource || resource.id !== c.caseId ||
      !canTargetUseCase(target, resource, "case:read", tenant.id)) {
    return outcome("DENY", "TARGET_HAS_NO_CASE_ACCESS");
  }
  if (!ap || ap.status !== "approved" ||
      ap.ticketStatus !== "open" ||
      typeof ap.id !== "string" || !ap.id ||
      ap.operatorId !== actor.id ||
      ap.targetUserId !== target.id ||
      ap.tenantId !== tenant.id ||
      ap.caseId !== resource.id ||
      typeof ap.ticketId !== "string" || !ap.ticketId ||
      !ap.approvedById || ap.approvedById === actor.id ||
      !validActionSet(ap.allowedActions) ||
      !ap.allowedActions.includes("case:read") ||
      !validTime(ap.version) ||
      !validTime(ap.notBeforeMs) ||
      !validTime(ap.expiresAtMs) ||
      ap.notBeforeMs > c.nowMs ||
      ap.expiresAtMs <= c.nowMs ||
      ap.expiresAtMs <= ap.notBeforeMs) {
    return outcome("DENY", "APPROVAL_NOT_VALID_NOW");
  }

  // Do not extend via requested duration in body.
  // All limits come from trusted sources.
  const policyEnd = c.nowMs + MAX_SESSION_MS;
  if (!validTime(policyEnd)) {
    return outcome("DENY", "TIME_OVERFLOW");
  }
  const absoluteEndMs = Math.min(
    policyEnd,
    ap.expiresAtMs,
    auth.expiresAtMs,
    member.expiresAtMs,
    actor.permissionExpiresAtMs
  );
  if (absoluteEndMs <= c.nowMs) {
    return outcome("DENY", "NO_REMAINING_TIME");
  }
  return outcome("PERMIT", "MAY_START_SCOPED_SESSION", absoluteEndMs);
}
```

**Why `Math.min`?** If approval ends at 10:30, actor session at 10:12, and policy TTL at 10:18, then **10:12** is the final limit. Even if the operator submits `durationMinutes=480`, the outcome cannot exceed this limit.

**Code sample limitations:** It enforces that approver differs from actor per **separation of duties (SoD)**; a real product must also verify the approver is authorized to approve this ticket/tenant type. `ap.status==="approved"` is trustworthy only if the record is created/controlled by an authoritative PAP/workflow. If support roles have separate expiries or device/location conditions exist, include them in `StartFacts`/PDP.

## 13. Per-Request PDP: Absolute, Idle, Token, and Scope

### 13.1. Facts for Session Use

```ts
type UseFacts = {
  actor: SupportActor | null;
  actorAuthSession: ActorAuthSession | null;
  target: TargetUser | null;
  targetMembership: TargetMembership | null;
  tenant: Tenant | null;
  caseResource: CaseResource | null;
  approval: SupportApproval | null;
  session: ImpersonationSession | null;
  token: VerifiedTokenProof | null; // Signature/issuer/aud already verified.
  context: TrustedRequestContext | null;
};
```

### 13.2. Session Use Decision

```ts
function authorizeImpersonationUse(f: UseFacts): Decision {
  const { actor, actorAuthSession: auth, target,
    targetMembership: member, tenant,
    caseResource: resource, approval: ap,
    session: s, token: t, context: c } = f;

  if (!c || !validTime(c.nowMs) ||
      !isAllowedAction(c.action) ||
      c.audience !== "case-api" ||
      typeof c.tenantId !== "string" || !c.tenantId) {
    return outcome("DENY", "UNSUPPORTED_ACTION_OR_CONTEXT");
  }
  if (!s || s.status !== "active" ||
      typeof s.id !== "string" || !s.id ||
      s.actorId !== c.verifiedActorId ||
      s.tenantId !== c.tenantId ||
      s.targetUserId !== c.targetUserId ||
      s.caseId !== c.caseId ||
      s.audience !== c.audience ||
      !validActionSet(s.allowedActions) ||
      !s.allowedActions.includes(c.action) ||
      !validTime(s.securityEpoch)) {
    return outcome("DENY", "SESSION_OR_SCOPE_INVALID");
  }
  if (!validTime(s.startedAtMs) ||
      !validTime(s.absoluteEndMs) ||
      !validTime(s.lastActivityAtMs) ||
      s.startedAtMs > c.nowMs ||
      s.absoluteEndMs <= c.nowMs ||
      s.absoluteEndMs <= s.startedAtMs ||
      s.absoluteEndMs - s.startedAtMs > MAX_SESSION_MS ||
      s.lastActivityAtMs < s.startedAtMs ||
      s.lastActivityAtMs > c.nowMs ||
      c.nowMs - s.lastActivityAtMs >= MAX_IDLE_MS) {
    return outcome("DENY", "ABSOLUTE_OR_IDLE_TIMEOUT");
  }
  if (!t || t.tokenType !== "impersonation-access" ||
      t.sessionId !== s.id ||
      t.actorId !== s.actorId ||
      t.targetUserId !== s.targetUserId ||
      t.tenantId !== s.tenantId ||
      t.audience !== s.audience ||
      t.securityEpoch !== s.securityEpoch ||
      !validTime(t.issuedAtMs) ||
      !validTime(t.expiresAtMs) ||
      t.issuedAtMs < s.startedAtMs ||
      t.issuedAtMs > c.nowMs ||
      t.expiresAtMs <= c.nowMs ||
      t.expiresAtMs <= t.issuedAtMs ||
      t.expiresAtMs - t.issuedAtMs > MAX_TOKEN_MS ||
      t.expiresAtMs > s.absoluteEndMs) {
    return outcome("DENY", "TOKEN_INVALID_OR_EXPIRED");
  }
  if (!actor || actor.accountActive !== true ||
      actor.supportPermissionActive !== true ||
      actor.id !== s.actorId ||
      !validTime(actor.permissionExpiresAtMs) ||
      actor.permissionExpiresAtMs <= c.nowMs ||
      !auth || auth.actorId !== actor.id ||
      auth.active !== true ||
      !validTime(auth.expiresAtMs) ||
      auth.expiresAtMs <= c.nowMs) {
    return outcome("DENY", "OPERATOR_AUTHORITY_EXPIRED");
  }
  if (!tenant || tenant.id !== s.tenantId ||
      tenant.status !== "active" ||
      !target || target.accountActive !== true ||
      target.id !== s.targetUserId ||
      !member || member.active !== true ||
      member.subjectId !== target.id ||
      member.tenantId !== tenant.id ||
      !validTime(member.expiresAtMs) ||
      member.expiresAtMs <= c.nowMs ||
      !resource || resource.id !== s.caseId ||
      !canTargetUseCase(target, resource, c.action, tenant.id)) {
    return outcome("DENY", "TARGET_OR_OBJECT_ACCESS_LOST");
  }
  if (!ap || ap.id !== s.approvalId ||
      ap.version !== s.approvalVersion ||
      ap.status !== "approved" ||
      ap.ticketStatus !== "open" ||
      ap.operatorId !== actor.id ||
      ap.targetUserId !== target.id ||
      ap.tenantId !== tenant.id ||
      ap.caseId !== resource.id ||
      !validActionSet(ap.allowedActions) ||
      !ap.allowedActions.includes(c.action) ||
      !s.allowedActions.every(a => ap.allowedActions.includes(a)) ||
      !validTime(ap.notBeforeMs) ||
      !validTime(ap.expiresAtMs) ||
      c.nowMs < ap.notBeforeMs ||
      c.nowMs >= ap.expiresAtMs) {
    return outcome("DENY", "APPROVAL_OR_TICKET_NOT_VALID");
  }
  return outcome("PERMIT", "SCOPED_IMPERSONATION_USE_ALLOWED");
}
```

**Explanation:** `token` was **cryptographically verified by the PEP**; `t.expiresAtMs` in code is an already-verified timestamp, never taken from an unverified JWT. The PDP confirms the token, server-side session, and approval bind the exact same actor – target – tenant – case – audience – security epoch; checks time **on every request**; and evaluates current actor and target permissions on C42.

**MFA at use-time:** The example requires recent MFA **at start**, without forcing the operator to complete MFA before every single request. This suits a short session up to 15 minutes with an active actorAuth. If a sensitive action requires fresh step-up, policy must check `verifiedMfaAtMs` at that action; never infer it from `impersonation:start` having returned `PERMIT`.

**Guarantee boundary:** A pure PDP evaluates a snapshot. To prevent revocation or idle timeout occurring **after PDP yet before data is returned/written**, PEP/data access needs transactional guards, version/epoch checks, and designed effective points. Never claim pure code above solves every race.

## 14. Start-Session PEP: Only After a `PERMIT` Decision

API example:

```http
POST /tenants/North/support/impersonations
Authorization: Bearer <verified-operator-session>
Content-Type: application/json

{"targetUserId":"user:lan","caseId":"C42","approvalId":"ap-17"}
```

The client **must not** submit `actorId`, `isSupportAdmin`, `expiresAt`, `idleTimeout`, `allowedActions`, `approvalStatus`, or `mfaVerifiedAt` to override the source of truth.

```ts
// PSEUDOCODE: session, ID, HTTP, DB, and token APIs require real implementation.
async function startImpersonationHandler(request) {
  const operatorSession = await verifyOperatorSession(request);
  if (!operatorSession) return http(401);

  const path = parseSupportTenantPathStrict(request.params);
  const input = parseStartImpersonationBodyStrict(request.body);
  if (!path.ok || !input.ok) return http(422);
  const { tenantId } = path.value;
  const { targetUserId, caseId, approvalId } = input.value;
  const action = "impersonation:start";
  const nowMs = trustedServerNowMs();

  let actor: SupportActor | null;
  let actorAuthSession: ActorAuthSession | null;
  let target: TargetUser | null;
  let targetMembership: TargetMembership | null;
  let tenant: Tenant | null;
  let caseResource: CaseResource | null;
  let approval: SupportApproval | null;

  try {
    actor = await pip.loadSupportActor(operatorSession.subjectId);
    actorAuthSession = await pip.loadVerifiedOperatorAuthSession(
      operatorSession.sessionId
    );
    target = await pip.loadTargetUser(targetUserId);
    targetMembership = await pip.loadTargetMembership(
      targetUserId, tenantId
    );
    tenant = await db.tenants.findById(tenantId);
    caseResource = await db.cases.findFirst({
      where: { id: caseId, tenantId },
    });
    approval = await approvalStore.loadById({
      id: approvalId, tenantId,
    });
  } catch {
    auditSecurityDependencyFailure({
      operatorId: operatorSession.subjectId, action,
    });
    return http(503);
  }

  const facts: StartFacts = {
    actor, actorAuthSession, target, targetMembership,
    tenant, caseResource, approval,
    context: {
      verifiedActorId: operatorSession.subjectId,
      tenantId, targetUserId, caseId, action,
      audience: "case-api", nowMs,
    },
  };

  let policy: Decision;
  try {
    policy = authorizeImpersonationStart(facts);
  } catch {
    return http(503); // PDP exception creates no session.
  }
  if (policy.effect !== "PERMIT" ||
      !validTime(policy.absoluteEndMs)) {
    auditImpersonationAttemptDenied({
      operatorId: operatorSession.subjectId,
      tenantId, targetUserId, caseId,
      reason: policy.reason,
    });
    return http(403);
  }

  // Session issuance and audit/outbox sit in the same transaction.
  // Helper revalidates approval/membership/ticket/resource/clock
  // at commit, limits concurrent sessions, and prevents duplicate retries.
  let created;
  try {
    created = await createImpersonationSessionTransactionally({
      actorId: operatorSession.subjectId,
      targetUserId, tenantId, caseId,
      approvalId,
      expectedApprovalVersion: approval!.version,
      expectedCaseVersion: caseResource!.version,
      allowedActions: approval!.allowedActions,
      audience: "case-api",
      startedAtMs: nowMs,
      absoluteEndMs: policy.absoluteEndMs,
      lastActivityAtMs: nowMs,
      securityEpoch: 1,
      status: "active",
      policyVersion: policy.policyVersion,
      requestId: trustedRequestId(request),
    });
  } catch (error) {
    auditImpersonationIssueFailureSafely(error);
    return safeImpersonationStartError(error);
  }

  // Mint access token only after session commits.
  // Exp cannot exceed session deadline or MAX_TOKEN_MS.
  try {
    const tokenExpiryMs = Math.min(
      trustedServerNowMs() + MAX_TOKEN_MS,
      created.absoluteEndMs
    );
    if (tokenExpiryMs <= trustedServerNowMs()) {
      throw new Error("SESSION_ALREADY_EXPIRED");
    }
    const accessToken = await issueBoundImpersonationAccessToken({
      sessionId: created.id,
      actorId: created.actorId,
      targetUserId: created.targetUserId,
      tenantId: created.tenantId,
      audience: "case-api",
      tokenType: "impersonation-access",
      securityEpoch: created.securityEpoch,
      expiresAtMs: tokenExpiryMs,
    });
    return http(201, {
      sessionId: created.id,
      expiresAtMs: created.absoluteEndMs,
      accessToken, // Delivered over secure channel, protected from logs/caches.
    });
  } catch (error) {
    // Token issuance failed post-commit: must attempt to revoke session
    // and alert if revoke also fails. Never return a fake 201.
    await revokeUnusableSessionAndAlert(created.id, error);
    return http(503);
  }
}
```

**What must be implemented for real:**

- `createImpersonationSessionTransactionally` must **lock or revalidate** approval, ticket, support permission, actor/target status, case ownership/ACL, and commit-time clock per the consistency contract; never trust an old PDP snapshot to create a session after the ticket closed.
- `absoluteEndMs` saved at creation **must never increase** during token refresh, activity updates, retries, or approval changes. If a new session is needed, rerun the entire `start` flow.
- When commit time is later than initial `nowMs`, the helper must **recompute the maximum bound from commit time** and never issue a session longer than policy; if the deadline already passed, roll back.
- Events `impersonation.started` and outbox messages must emit only when the session-creating transaction actually commits. A post-commit token-issuance failure needs **dedicated revocation/alerting**, never fabricating a `start failed before commit` event.
- APIs can use secure cookies or tokens over TLS and safe client storage depending on architecture; never put tokens in URLs, logs, analytics, referrers, or uncontrolled cross-origin web storage.

## 15. Per-Request PEP: Both Token and Session Are Verified

A request while impersonating:

```http
GET /tenants/North/cases/C42
Authorization: Bearer <verified-impersonation-access-token>
```

The PEP does not replace the actor with Lan and call APIs with broad privileges. It **preserves both identities** in internal context, verifies the session, and applies the route's exact action.

```ts
// PSEUDOCODE: token validation, transaction, and projection helpers are illustrative APIs.
async function readCaseWithImpersonation(request) {
  const proof = await verifyBoundImpersonationToken(request);
  // Verify issuer, alg, signature, aud, token type, exp, nbf.
  if (!proof) return http(401);

  const path = parseTenantCasePathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, caseId } = path.value;

  let s: ImpersonationSession | null;
  let ap: SupportApproval | null;
  let actor: SupportActor | null;
  let auth: ActorAuthSession | null;
  let target: TargetUser | null;
  let member: TargetMembership | null;
  let tenant: Tenant | null;
  let resource: CaseResource | null;

  try {
    s = await sessionStore.loadById(proof.sessionId);
    if (!s) return http(401);
    ap = await approvalStore.loadById({
      id: s.approvalId, tenantId: s.tenantId,
    });
    actor = await pip.loadSupportActor(s.actorId);
    auth = await pip.loadVerifiedOperatorAuthSessionByBinding(s.id);
    target = await pip.loadTargetUser(s.targetUserId);
    member = await pip.loadTargetMembership(
      s.targetUserId, s.tenantId
    );
    tenant = await db.tenants.findById(s.tenantId);
    resource = await db.cases.findFirst({
      where: { id: caseId, tenantId },
    });
  } catch {
    return http(503); // Missing facts: fail closed.
  }

  const facts: UseFacts = {
    actor, actorAuthSession: auth,
    target, targetMembership: member,
    tenant, caseResource: resource, approval: ap,
    session: s, token: proof,
    context: {
      verifiedActorId: proof.actorId,
      tenantId, targetUserId: proof.targetUserId,
      caseId,
      action: "case:read", // Route-determined.
      audience: "case-api",
      nowMs: trustedServerNowMs(),
    },
  };

  let policy: Decision;
  try {
    policy = authorizeImpersonationUse(facts);
  } catch {
    return http(503);
  }
  if (policy.effect !== "PERMIT") {
    auditImpersonationDeniedSafely({
      sessionId: proof.sessionId,
      actorId: proof.actorId, targetUserId: proof.targetUserId,
      tenantId, caseId, reason: policy.reason,
    });
    return http(403);
  }

  try {
    // Guard atomically checks ACTIVE session, absolute/idle
    // deadline, securityEpoch, approval, and target object/version.
    // Updates activity only when request is accepted.
    return await readAuthorizedCaseProjectionAndTouchActivity({
      sessionId: s!.id,
      actorId: proof.actorId, targetId: proof.targetUserId,
      tenantId, caseId,
      approvalId: s!.approvalId,
      approvalVersion: s!.approvalVersion,
      securityEpoch: s!.securityEpoch,
      expectedCaseVersion: resource!.version,
      fields: ["id", "title", "summary"],
      maxIdleMs: MAX_IDLE_MS,
    });
  } catch (error) {
    return safeImpersonationReadError(error); // 403/404/409/503.
  }
}
```

**Important:** The helper `readAuthorizedCaseProjectionAndTouchActivity` is a **security contract to implement**, not a trivial DB query. It must recheck session epoch/status/time at the point of read, ACL/field scope, approval/ticket, and revocation conditions per the consistency contract, never updating `lastActivityAtMs` before confirming the request is authorized. If caches/read models have eventual consistency, document revocation bounds and handle according to data sensitivity.

**Activity semantics:** Only **truly valid** requests should count as new activity; if a request gets `PERMIT` yet the data read fails before responding, you may choose not to touch activity for a stricter idle policy. Define that rule consistently and test it.

## 16. Stop, Revoke, and Idle Enforcement at the DB Level

Session termination can result from:

| Cause | Actor/Event | Behavior |
| --- | --- | --- |
| Operator clicks "Stop impersonating" | Mai | Transition active → ended, audit, invalidate token |
| Absolute TTL expires | Expiration policy/worker | No request receives `PERMIT` at/after deadline |
| Idle timeout expires | Checked per request or cleanup job | Cannot resume solely via a new operation |
| Approval/ticket revoked | Approver/workflow | Revoke or `use` check fails closed immediately per contract |
| Operator loses support role / locked | IAM/PIP | Cannot continue even if token hasn't expired |
| Target disabled / loses membership | Identity store | Cannot impersonate an invalid target |
| Security admin force-revokes | Authorized security officer | Bump epoch, audit, and emit invalidation |
| Suspicious activity / risk threshold | Detection/control workflow | Revoke session and force operator re-authentication |

A stop endpoint:

```ts
// PSEUDOCODE: only the owning operator or a security officer
// with explicit permission may end/revoke.
async function endImpersonationSession(request) {
  const operator = await verifyOriginalOperatorIdentity(request);
  if (!operator) return http(401);
  const path = parseSessionIdStrict(request.params);
  if (!path.ok) return http(422);

  try {
    await sessionStore.endTransactionally({
      sessionId: path.value.sessionId,
      verifiedActorId: operator.subjectId,
      action: "impersonation:end",
      // Helper checks exact actor or explicit admin revoke
      // permission; CAS status active, securityEpoch++, audit,
      // and outbox in the same transaction.
    });
    return http(204);
  } catch (error) {
    return safeSessionEndError(error);
  }
}
```

**Never** treat `sessionId` as a capability allowing another user to stop or extend a session. The force-revoke path uses a separate `impersonation:revoke` action requiring security admin/JIT privileges and auditing.

### Illustrative SQL for Time and State Updates

```sql
-- Timestamps are server/DB-sourced, e.g., normalized epoch-ms.
-- Query assumes authentication passed; this is not the complete PDP.
SELECT id, actor_id, target_user_id, tenant_id,
       status, started_at_ms, absolute_end_ms,
       last_activity_at_ms, security_epoch
FROM impersonation_sessions
WHERE id = :session_id
  AND tenant_id = :authorized_tenant_id;

-- CAS activity update only while session remains valid.
UPDATE impersonation_sessions
SET last_activity_at_ms = GREATEST(
  last_activity_at_ms, :trusted_now_ms
)
WHERE id = :session_id
  AND tenant_id = :authorized_tenant_id
  AND actor_id = :verified_actor_id
  AND status = 'active'
  AND security_epoch = :verified_security_epoch
  AND started_at_ms <= :trusted_now_ms
  AND absolute_end_ms > :trusted_now_ms
  AND last_activity_at_ms <= :trusted_now_ms
  AND :trusted_now_ms - last_activity_at_ms < :max_idle_ms
RETURNING id, last_activity_at_ms;
```

**The SQL only illustrates session guards**; it does not check approval, IAM, or case permissions. Perform sensitive data reads and activity updates under a protocol ensuring no data is emitted after an effective revocation. For write operations, add resource transactions/CAS as well. If the update returns **0 rows**, do not proceed as if the session were still active.

**Never extend absolute limit:** The SQL updates only `last_activity_at_ms`; `absolute_end_ms` **does not** change. Revoke should execute `UPDATE ... WHERE status='active'`, increment `security_epoch`, and write audit/outbox in the same transaction. Old access tokens with a mismatched epoch must be rejected.

## 17. Token Expiry, Refresh, and Session Fixation

An impersonation-representing token should have signed/verified attributes:

```json
{
  "typ": "impersonation-access",
  "aud": "case-api",
  "sessionId": "imp-s17",
  "actorId": "user:mai",
  "targetUserId": "user:lan",
  "tenantId": "North",
  "securityEpoch": 1,
  "iat": 1795860000,
  "exp": 1795860120
}
```

This is a **simulated payload example**; `iat`/`exp` are JWT-style epoch seconds, which must be verified server-side and carefully converted to milliseconds. In real products, `jti`, `iss`, device binding, or sender-constrained tokens may fit your threat model. A JWT payload whose fields look valid still carries **no authority** if signature/issuer/audience/type are unverified.

### Is Refresh Allowed?

A design may allow **access token rotation/renewal** during a valid session, but only when:

1. The caller is the verified **real operator** authorized to use the session.
2. The server session is `active`, not absolute/idle expired, and approval/ticket and actor/target permissions remain valid.
3. The new token's expiration **does not exceed** `min(now + 2m, session.absoluteEndMs)`.
4. No arbitrary long-lived refresh token is created, and actor/target/tenant/case/audience do not change.
5. Renewal does not extend `absoluteEndMs` and cannot "revive" an `ended/revoked/expired` session.
6. Token issuance/refresh is audited and rate-limited according to risk.

**Never do sliding absolute extension:** A buggy design resets `absoluteEndMs = now + 15m` on every token refresh. Then an operator can leave a tab open forever, breaking time limits.

### Session Fixation and Token Theft

Never let clients choose session IDs; generate high-entropy random IDs, bind identity/audience, manage cookies with `Secure/HttpOnly/SameSite` if cookie-based, apply proper CSRF protection, and prevent XSS and token leakage in URLs/logs. Short TTLs limit how long stolen tokens stay useful, but **do not replace** storage protection, sender binding, replay detection, and revocation.

## 18. Concurrency, TOCTOU, and Multi-Node Clocks

A session can bypass deadlines if the system checks only at the start of a request:

```mermaid
sequenceDiagram
    actor M as Mai / Operator
    participant API as API / PEP
    participant PDP as PDP
    participant S as Session + Approval DB
    participant CASE as Case DB
    participant ADM as Security / Approver
    M->>API: GET C42 at 10:11:59
    API->>S: Load active session S17
    API->>PDP: Check TTL, scope, actor/target
    PDP-->>API: PERMIT snapshot
    ADM->>S: Revoke S17 at 10:12:00
    S-->>ADM: Revoke committed, epoch bumped
    API->>CASE: Read C42 at 10:12:01
    Note over API,CASE: Guard required at read/write/publish point
    CASE-->>API: Return only if consistency contract still permits
```

**TOCTOU**: time-of-check differs from time-of-use. Mitigations depend on architecture:

- For short requests, revalidate session/approval epoch near the query and before serialization, or wrap in a transaction with guaranteed consistency.
- For writes, use conditional updates checking tenant/object/version, session authorization epoch, and commit policy.
- For long streams, break into batches, recheck before each batch, or use short revocable leases; never assume one `PERMIT` covers an hour-long stream.
- Across multiple nodes, pick an **authoritative time source**, sync clocks, and ensure services share identical semantics; **never** treat client/queue timestamps as authoritative.
- When a mandatory dependency times out, treat `INDETERMINATE` as **no PERMIT**, returning an error or controlled retry.

**Race windows cannot be "fixed" by a single `now < exp` check in code.** Document revocation effective points, isolation levels, cache freshness, and data paths outside DB transactions.

## 19. Background Jobs, Long-Running Tasks, and Impersonation TTL

A support operator may click "Export case for debugging" and a worker executes it minutes later. This poses a major risk:

1. The **enqueue API** must verify support/impersonation permissions for the actual action, not merely `jobs:create`.
2. The server-created **job record** stores actor Mai, target Lan, tenant North, case C42, action, approval/session IDs, TTL, field/row scope, and request provenance.
3. The **worker workload identity** needs its own permissions, but must never use service-account rights to bypass the impersonation session's limits.
4. **At execution**, revalidate session/approval/actor/target/resource **per effective contract**; if the session expired, do not run the privileged action just because the job was enqueued earlier.
5. If business rules allow a job to finish after the UI session ends, it must be a **separate background job delegation** with valid scope/TTL and approval, never silently turning an impersonation session into an unbounded grant.
6. Output files and download endpoints require separate authorization and expiration, never public by `jobId`.

```text
10:03  Mai enqueues job J17
10:05  Queue hasn't run yet, session still active
10:10  Idle timeout due to no valid activity
10:12  Worker picks up J17

If J17 relies solely on impersonation S17:
  -> DENY execution (session idle-expired).

If J17 has a separate delegated job authorization:
  -> evaluate policy/TTL of that separate job grant; never PERMIT blindly.
```

**Blind heartbeats must not extend permissions.** If a worker sends pings to keep a support session alive after the operator walked away, that bypasses idle timeout. Background work must use dedicated delegations/leases if allowed.

## 20. Auditing and Monitoring Time Lifecycles

An impersonation session must be **traceable** and **distinguish actor from target**:

| Audit Field | Example | Meaning |
| --- | --- | --- |
| `eventType` | `impersonation.started/used/ended/expired/revoked` | Transition type |
| `actorId` | `user:mai` | Who actually acted |
| `targetUserId` | `user:lan` | Target user context |
| `tenantId` / `resourceId` | North / C42 | Approved scope |
| `sessionId` / `approvalId` / `ticketId` | S17 / ap-17 / T17 | Traces source of authority |
| `approvedById` | `user:lead` | Approver |
| `action` / `audience` | `case:read` / `case-api` | Actual action/service |
| `startedAtMs` / `absoluteEndMs` | Server UTC | Absolute session deadline |
| `lastActivityAtMs` / `idleTimeoutMs` | UTC and 5 minutes | Why session expired early |
| `decision` / `reason` | `DENY: ABSOLUTE_OR_IDLE_TIMEOUT` | Authorization diagnostics |
| `policyVersion` / `securityEpoch` | v1 / 2 | Policy and revocation binding |
| `requestId` / `traceId` / `jobId` | Correlation IDs | Links API, worker, DB |
| `executionOutcome` | `case-summary-returned` / `blocked` | **Actual** result, distinct from `PERMIT` |

Example audit event for a block after idle timeout:

```json
{
  "eventType": "impersonation.request.denied",
  "sessionId": "imp-s17",
  "actorId": "user:mai",
  "targetUserId": "user:lan",
  "tenantId": "North",
  "resourceType": "case",
  "resourceId": "C42",
  "action": "case:read",
  "approvalId": "ap-17",
  "decision": "DENY",
  "reason": "ABSOLUTE_OR_IDLE_TIMEOUT",
  "policyVersion": "support-impersonation-time-v1",
  "executionOutcome": "blocked",
  "requestId": "req-42"
}
```

**Never log** raw access tokens, refresh tokens, session cookies, MFA secrets, approval signing tokens, case contents, or non-audit personal data. Audit reading/exporting also needs tenant/field permissions; never let support operators read others' logs or delete evidence of their own actions.

### Events to Monitor

- Sessions started, denied at start, actually used, stopped, hit absolute TTL, hit idle timeout, revoked.
- Post-expiry requests, repeated token refreshes near deadlines, attempts to use sessions across different tenants/cases.
- Revoked approvals or closed tickets while sessions keep attempting access.
- Concurrent sessions for the same operator–target or many targets in a short span.
- Workers executing post-expiry, tokens used at wrong audiences, PIP/PDP timeouts.
- Abnormal timestamp skew across nodes, clock skew exceeding thresholds, audit/outbox backlogs.

**An audit of `PERMIT` is not an audit of business success.** If the PDP permits yet the DB read fails, `executionOutcome` must reflect failure, never logging "Lan read case" as completed. Critical events like `started`/`revoked` should tie to transactions/outboxes or consistency mechanisms.

## 21. Preventing Time Bypasses: Anti-Patterns and Counterexamples

| Anti-Pattern | What Is Wrong? | Fix |
| --- | --- | --- |
| Client sends `expiresAt` | Client picks year 2099 | Server computes `min(policy, approval, auth, membership)` |
| Countdown shown only on frontend | Backend still accepts expired tokens | Enforce server-side on **every request** |
| `if (user.isSupport) allow` | Support role unbounded by tenant/target/action/time | Require approval + session + resource scope |
| Reuse old session by swapping `targetUserId` | Target-switch privilege escalation | Bind session immutably to actor/target/tenant/case |
| Refresh sets `absoluteEndMs = now + 15m` | Sliding absolute timeout becomes infinite | Immutable absolute deadline |
| 2-minute token TTL yet 1-month refresh token | Extends privileges beyond policy | Renew only while active session precedes absolute/idle deadline |
| Valid JWT `exp` skips approval check | Revoked approval / closed ticket still runs | Check server session/approval/revocation epoch |
| Rely on browser's `Date.now()` | Client alters clock | Trusted server/DB time |
| Compare JWT exp in seconds directly with ms | Expired token treated as valid | Normalize units, boundary tests |
| `now <= expiresAt` | Allows access at exact deadline | Use `now < expiresAt` |
| Heartbeat/polling refreshes idle deadline | Operator leaves desk yet session stays alive | Only valid operations refresh, no blind heartbeats |
| 401/403 updates `lastActivityAt` | Attacker keeps session alive with failed requests | Touch activity **after** authorization |
| Idle-expired session "woken up" by refresh | Resurrects dead privileges | Deny, start new session after approval |
| Grant 5-minute clock skew to every session | Leeway abused as extra TTL | Bounded skew only in token verifier, never widen session deadline |
| Revoke only emits event, doesn't update authoritative state | Slow queue lets permissions persist | DB/session epoch is source of truth |
| Redis caches `PERMIT` without tenant/epoch/time | Reuses stale decision | Scoped key + TTL/invalidation + per-request guards |
| Admin self-impersonates without approval | Bypasses JIT/SoD | Dedicated approval workflow, MFA, and audit |
| Worker queue runs with all-powerful service role | Confused deputy, extends session | Check job OBO + scope/time at execution |
| Bypass REST middleware via GraphQL/gRPC | Alternate path skips TTL check | Shared PEP inside services/handlers |
| Comments saved as if target wrote them | Spoofing and lost provenance | Explicit actor+target attribution and audit |
| Session expired yet export file stays public | Post-deadline data exfiltration | Separate download authorization, TTL, and scope |
| PIP timeout → fallback to cached "isSupportAdmin" | Fails open when permissions unverified | Never PERMIT if critical facts are missing |

### Error Responses

| Situation | Appropriate Response |
| --- | --- |
| Missing actor/auth token | `401`, disallow impersonation |
| Invalid input id/timestamp/body | `400`/`422` |
| Insufficient approval or permission | `403` (or `404` to prevent resource enumeration) |
| Expired session/token | `401`/`403` per contract, no silent extension |
| Tenant/case nonexistent or wrong scope | `404` or deny per anti-enumeration policy |
| Version/epoch changed mid-execution | Conflict/re-evaluate; never return unauthorized data |
| PIP/PDP or authoritative clock unavailable | `503`/safe failure, **never fail open** |

Never return error bodies leaking internal approvals, out-of-tenant case info, session tokens, or granular details aiding authorization mapping. Detailed technical reasons belong in protected audit logs.

## 22. "Time Limits" Test Matrix

**Fixture:** Mai is an active support operator with `impersonation:start` until 10:40 UTC, passed MFA at 10:01, original login session expires 10:12. Approval `ap-17` was approved by a lead other than Mai, open 10:00 to 10:30 UTC, ticket T17 open, restricted to user Lan/tenant North/case C42, actions `case:read, case:comment`. Lan is active with North membership until 10:25 and can read/comment C42. Impersonation session S17 starts at 10:03, **absoluteEnd=10:12**, **5-minute** idle timeout, max **2-minute** short tokens. Unless a case alters a specific field, all principals and resources are valid, clock is server UTC.

| Case | Scenario | Expectation |
| --- | --- | --- |
| 1 | Mai starts at 10:03, valid approval and MFA | May `PERMIT`; session ends no later than 10:12 |
| 2 | Mai requests reading C42 at 10:04, valid token and last activity 10:03 | `PERMIT` if all scope/permissions hold |
| 3 | Request at exact 10:12:00 | `DENY` due to absolute expiry |
| 4 | Request at 10:12:01 | `DENY`; no auto-extension |
| 5 | Last activity 10:05, no requests until 10:10:00 | `DENY` due to idle timeout |
| 6 | Last activity 10:05, valid request at 10:09:59 | May `PERMIT`, updates lastActivity only |
| 7 | Mai acts continuously until 10:12 | Still `DENY` from absoluteEnd |
| 8 | Approval `notBefore=10:00`, Mai requests start at 09:59:59 | `DENY`, no early use |
| 9 | Approval expires at exact 10:30, requests start at 10:30 | `DENY` |
| 10 | Operator auth session expires at 10:04 | Session starting 10:03 ends no later than 10:04 |
| 11 | Lan's membership expires at 10:06 | Ends no later than 10:06 |
| 12 | Mai's support permission expires at 10:05 | Ends no later than 10:05 |
| 13 | Body sends `durationMinutes=480` | Parser rejects/ignores; never exceeds 15 minutes |
| 14 | Body `expiresAt=2099-01-01` | Client-declared expiry ignored |
| 15 | Body `mfaVerified=true` yet IdP has no MFA record | `DENY` |
| 16 | Mai's MFA is 10 minutes old at start | `DENY` per 5-minute MFA requirement |
| 17 | MFA timestamp in the future | `DENY` |
| 18 | Mai's actor account locked | `DENY` start/use |
| 19 | Mai's support role revoked after start | `DENY` use even if token unexpired |
| 20 | Operator auth session logged out/revoked | `DENY` use per policy |
| 21 | Lan disabled after start | `DENY` use |
| 22 | Lan loses North membership | `DENY` use |
| 23 | Case C42 moves tenant to South | `DENY`, no cross-tenant leak |
| 24 | Mai changes path from C42 to C99 | `DENY` if session binds only C42 |
| 25 | Mai changes path North to South | `DENY` even with operator support role |
| 26 | Mai swaps `targetUserId=Hoa` in token/body | Target unchanged; signature/session binding blocks |
| 27 | Another user knows `sessionId=imp-s17` | Cannot impersonate via ID alone |
| 28 | Mai uses impersonation token against `admin-api` | `DENY` due to audience |
| 29 | Token type is normal user token, not impersonation | Cannot pass impersonation routes |
| 30 | Token `exp` in the past | `DENY` even if DB session active |
| 31 | Token `exp` after session.absoluteEnd | `DENY` |
| 32 | Token has 30-minute TTL, policy allows 2 minutes | `DENY` |
| 33 | Unverified-signature JWT with plausible claims | Never passed to PDP as trusted facts |
| 34 | JWT timestamp in seconds read as ms or vice versa | Test catches it, never accepts expired token |
| 35 | Node clocks skew 3 minutes, leeway configured 5 minutes | Cannot add 5 minutes to session absolute TTL |
| 36 | Approval `status=revoked` post-start | `DENY` use |
| 37 | Ticket T17 closes before session TTL expires | `DENY` use |
| 38 | Approval version bumped/re-scoped while session active | `DENY` if bound to old version |
| 39 | Operator self-approves own approval | `DENY` start per SoD policy |
| 40 | Approval matches target yet wrong caseId | `DENY` start/use |
| 41 | Approval includes `billing:refund` outside allowlist | `DENY` start, never opens forbidden action |
| 42 | Session allows only `case:read` yet requests `case:comment` | `DENY` even if target can comment |
| 43 | Target loses read permission on C42 | `DENY` despite strong operator support role |
| 44 | 403 request still updates `lastActivityAt` | Fails; rejected requests must not keep session alive |
| 45 | Heartbeat auto-extends idle after operator leaves desk | Fails; timeout must not be bypassed |
| 46 | Refresh token after absoluteEnd | `DENY`, cannot resurrect S17 |
| 47 | Refresh token pre-end yet resets `absoluteEnd=now+15m` | Fails; absoluteEnd is immutable |
| 48 | Refresh within session yet new token `exp` exceeds absoluteEnd | `DENY`/issuance blocked |
| 49 | S17 revoked, epoch bumped, old token still has `exp` | `DENY` due to epoch mismatch |
| 50 | Admin force-revokes without `impersonation:revoke` | `DENY`, cannot alter another's session |
| 51 | PIP/approval store times out | No `PERMIT`, fail closed |
| 52 | PEP returns `403` yet DB returned data prior to check | Fails; inspect side effects and response |
| 53 | Worker executes J17 after idle expiry | Cannot use old impersonation session as authority |
| 54 | GraphQL/gRPC reads C42 without checking TTL like REST | Fails; service-level PEP must enforce |
| 55 | Mai's cached `PERMIT` reused for another operator | Fails; cache key includes actor/session/epoch/time |
| 56 | Mai clicks Stop, then submits request from old tab | `DENY` use |
| 57 | Two concurrent requests update lastActivity | Atomic update, deadline never extended |
| 58 | Revoke occurs between PDP PERMIT and DB read | Guard blocks per consistency contract |
| 59 | Open 100 concurrent operator–target sessions to evade expiry | Concurrency/rate limits, no bypassing TTL/approval |
| 60 | Audit records only Lan acting, omitting Mai | Fails; must distinguish actor and target |
| 61 | Session expired yet support export file remains public | Fails; artifacts/downloads require separate permissions and TTL |
| 62 | Audit `started` write fails after session insert | Roll back per mandatory audit contract; no orphaned active session |

**Test boundaries:** Cases 4–7 must issue **tokens expiring suitably for the request time** so outcomes are truly driven by idle/absolute TTL; avoid using a token that expired earlier and falsely concluding session timeout was tested. Similarly, when testing role revocation or tenant mismatch, hold other time constraints valid to isolate the exact cause.

### Required Test Layers

1. **Unit PDP start:** distinct actor/target, MFA, support role, approval TTL, actor auth TTL, membership TTL, ticket, action/tenant/case.
2. **Unit PDP use:** session/token/actor/target/audience binding, token TTL, absolute TTL, idle TTL, action, ACL, and approval revision.
3. **API integration:** body injection of expiry/actor, cross-tenant/case paths, normal vs. impersonation token, refresh/stale session.
4. **DB/concurrency:** atomic session issuance + audit/outbox, CAS idle touch, epoch revoke, parallel requests, commit-time races.
5. **Failure injection:** PIP/approval/IdP/time source unavailable, network timeout, post-commit token issue failure, event relay redelivery.
6. **Cross-path:** REST, GraphQL, gRPC, WebSockets, workers, exports/downloads, caches, search, notifications.
7. **Audit/privacy:** operator/target attribution, per-tenant history, no secret logging, reconciling expired/revoked sessions.

**Pass criteria are not merely HTTP status.** A request returning `403` that still updated a comment, sent an email, or leaked a summary into cache fails. Inspect **DB state, session records, audit/outbox, response bodies, files/jobs, and side effects** per contract.

## 23. Automating Time Testing

### 23.1. Use a Controlled Simulated Clock

Do not write integration tests using `sleep(15 minutes)` per scenario. Use clock abstractions and time travel in **test environments** to verify exact boundaries, while production time always comes from trusted server/DB sources.

```ts
// PSEUDOCODE: fixtures/assert and clock provided by test framework.
const t0 = 1_795_860_000_000; // Example UTC timestamp, ms.
const base = makeValidUseFacts({
  nowMs: t0 + 4 * 60_000,
  startedAtMs: t0,
  absoluteEndMs: t0 + 15 * 60_000,
  lastActivityAtMs: t0 + 4 * 60_000,
  tokenExpiresAtMs: t0 + 6 * 60_000,
  approvalExpiresAtMs: t0 + 30 * 60_000,
  actorSessionExpiresAtMs: t0 + 30 * 60_000,
});

const within = cloneFacts(base);
within.context!.nowMs = t0 + 5 * 60_000;
assertEqual(authorizeImpersonationUse(within).effect, "PERMIT");

const atAbsoluteEnd = cloneFacts(base);
atAbsoluteEnd.context!.nowMs = t0 + 15 * 60_000;
// Keep idle valid to test the absolute expiry branch specifically.
atAbsoluteEnd.session!.lastActivityAtMs = t0 + 14 * 60_000;
// A properly scoped token expires no later than the session;
// PDP checks session absolute deadline before token checks.
atAbsoluteEnd.token!.expiresAtMs = t0 + 15 * 60_000;
atAbsoluteEnd.token!.issuedAtMs = t0 + 14 * 60_000;
const boundary = authorizeImpersonationUse(atAbsoluteEnd);
assertEqual(boundary.effect, "DENY");
assertEqual(boundary.reason, "ABSOLUTE_OR_IDLE_TIMEOUT");
```

The code above only illustrates **how to structure an oracle**. When testing at absolute expiry, adjust other constraints (idle, actor auth, target membership, approval) to remain valid. A scope-compliant token **cannot have `exp` later than session absolute expiry**, so at the deadline the token is also expired; the sample PDP deliberately checks the session deadline **before** the token to isolate and assert `ABSOLUTE_OR_IDLE_TIMEOUT`. If idle had already expired before the deadline, the test still yields `DENY` without proving the absolute branch was verified properly.

### 23.2. Boundary Value Matrix

For any deadline `T`, test:

| Timestamp | Expectation under `[start, end)` Semantics |
| --- | --- |
| `T - 1 ms` | May `PERMIT` if all other conditions hold |
| `T` | `DENY` |
| `T + 1 ms` | `DENY` |
| Non-safe-integer timestamp | `DENY`/reject |
| Negative, null, NaN, Infinity timestamp | `DENY`/reject |
| Seconds timestamp passed as ms | Test detects it, never widens permissions |
| Timestamp in future relative to server time | `DENY` |

Repeat this pattern separately for **approval.notBefore**, **approval.expiresAt**, **session.absoluteEnd**, **idleEnd**, **token.exp**, **actor permission expiry**, and **membership expiry**.

### 23.3. Property-Based and Metamorphic Tests

- **No absolute extension:** Across any sequence of valid operations/token refreshes, `session.absoluteEndMs` never increases.
- **Monotonicity in time:** Holding other state constant, once a request expires past absolute TTL, no later timestamp ever `PERMIT`s.
- **Idle cannot resurrect:** Past `lastActivityAt + 5m`, pings/refreshes/403s cannot reactivate the session.
- **Identity binding:** Changing actor, target, tenant, case, audience, or security epoch never creates access.
- **Revocation overrides tokens:** `session.status=revoked` or `approval.status=revoked` never `PERMIT`s, even if token `exp` remains valid.
- **Narrowing limits:** If an approval/membership/operator limit shrinks, subsequently created sessions never get a later deadline.
- **No privilege escalation:** Support role does not override target object/field permissions; valid time never opens extra actions.
- **Fail closed:** Missing/unverified/mistyped mandatory facts or dependency errors never return `PERMIT`.

Fuzzers can mutate timestamps near `Number.MAX_SAFE_INTEGER`, positive/negative skew, epoch versions, idle-touch races, concurrent refreshes, duplicate JSON keys, token types/audiences, and multi-request bursts on one session. Avoid enabling simulated clocks in production code paths or mutating real tenant state in tests.

## 24. Case Study Exercise

Mai is an authenticated support operator approved by a lead to impersonate Lan in tenant North for case C42. Approval is valid 10:00–10:30 UTC. Mai starts session S17 at **10:03**, max policy **15 minutes**, idle timeout **5 minutes**, max per-token lifetime **2 minutes**; Mai's auth session expires at **10:12**, support permission lasts until 10:40, and Lan's membership until 10:25. Every case read requires matching actor/target/tenant/action.

Answer:

1. At what time is S17's absolute deadline? Why not 10:18 or 10:30?
2. Mai sends a valid request at 10:05. With no other valid activity, what happens if Mai calls again at exact 10:10?
3. Mai works continuously to avoid idle timeout, then calls at 10:12:00.
4. The first token expires at 10:05 while the session remains valid. Can a new token be issued? What must be checked?
5. Mai sends request body `{"expiresAt":"2099-01-01","mfaVerified":true}`.
6. Mai changes path `/tenants/North/cases/C42` to `/tenants/South/cases/C99` while the token is valid.
7. The lead revokes approval at 10:07 while a worker already received a job created at 10:06; the worker runs at 10:09.
8. The browser automatically calls `GET /health` every 30 seconds to keep `lastActivityAtMs` fresh.
9. A GraphQL API accepts session S17 after expiry because only REST middleware checks TTL.
10. Audits record only `user:lan` as the actor for comments Mai created while impersonating.

**Reference Answers:**

| Question | Conclusion | Reason |
| --- | --- | --- |
| 1 | **10:12 UTC** | `min(10:18, 10:30, 10:12, 10:25, 10:40) = 10:12` |
| 2 | **`DENY` at 10:10** | Idle timeout equals exact 5 minutes; condition is `now < idleEnd` |
| 3 | **`DENY`** | Absolute TTL capped by actor auth expiry at 10:12 |
| 4 | Yes, **only** if session, approval, actor/target remain valid and new token ends no later than deadline | Token TTL does not extend session |
| 5 | Distrust; reject forbidden fields or ignore per strict schema, still fetch MFA from IdP | Client cannot self-grant time/permissions |
| 6 | `DENY` | Token/session bind North, C42, and exact target/action |
| 7 | Disallow running under old impersonation; revalidate at execute, or require dedicated job grant | Approval revocation must take effect per contract |
| 8 | Blind pings must not refresh activity | Idle timeout measures valid operator operations |
| 9 | Bypass vulnerability | PEP/guards must cover every entry point |
| 10 | Broken audit | Must record Mai as actor, Lan as target, and clear attribution |

**Extended practice:** Add a policy "maximum two concurrent impersonation sessions per operator; cannot open a new session for the same target if one is active; switching targets requires new approval". Define constraints/locks at session creation, handling two concurrent start requests, and auditing denied attempts.

## 25. Secure Implementation Checklist

- [ ] Dedicated `impersonation:start/use/end/revoke` permissions; never rely on global `isAdmin`.
- [ ] Always keep **real actor, target, tenant, resource, action, and audience** separate.
- [ ] Approval/ticket verified server-side, with approver, scope, status, `notBefore`, and `expiresAt`.
- [ ] Step-up MFA confirmed by IdP; MFA timestamp checked at the appropriate step.
- [ ] Session `absoluteEnd` computed from the **earliest limit**, stored immutably.
- [ ] Idle timeout driven by **valid authorized operations**; pings/401/403 do not refresh.
- [ ] Short-lived access tokens verifying issuer/signature/aud/type/exp and bound to session/epoch.
- [ ] Refresh never revives expired/revoked sessions and never extends absolute TTL.
- [ ] Every request checks session, approval, support permission, target membership, object/field, and server clock.
- [ ] Protects against cross-tenant/BOLA/BFLA; sensitive actions and owner/role/billing/password remain closed.
- [ ] Explicit UTC/epoch-ms configuration; JWT epoch-seconds converted accurately; exact boundaries tested.
- [ ] PIP/PDP failures **fail closed**, never falling back to superadmin or stale cached permits.
- [ ] Revocation increments epoch / updates authoritative state, invalidates caches/tokens, and audits.
- [ ] Transactions/CAS or consistency protocols coordinate PDP, reads/writes, and activity touch.
- [ ] Workers/queues rely only on trusted job records and revalidate per time contract.
- [ ] Audit actor and target separately across start/use/end/expire/revoke, decision/outcome, and policy version.
- [ ] Never log tokens, MFA, or raw case data; restrict read access to session history.
- [ ] Negative integration tests inspect DB/response/cache/outbox/jobs, not just HTTP status.

## 26. Takeaways

**Impersonation time limits are part of the authorization decision, not a UI countdown timer.** Support sessions must be bounded by the **earliest deadline** among policy, approval, operator permissions, authentication session, and membership; every request must also pass **idle timeout, token expiry, revocation state, tenant, action, and object-level permissions**. A validly signed token does not prove the approval or server session remains valid. **Server-enforced PEP/PDP** must distinguish **real actor from target**, rely on trusted clocks/timestamps, maintain immutable absolute TTLs, prevent heartbeats/refreshes from extending sessions indefinitely, handle races/revocation, and audit thoroughly. Effective testing isolates timestamps **before – at – after deadlines** while ensuring zero **unauthorized data or side effects** across REST, GraphQL, gRPC, workers, and exports.
