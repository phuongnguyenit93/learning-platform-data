# Admin Impersonation — Safe User Session Simulation for Administrators

> **Chapter:** Impersonation  
> **Module:** §SECURITY_AUTHORIZATION_FUNDAMENTALS§  
> **Focus:** Allow support/admin personnel to use another user's context to investigate incidents **without losing the real actor's identity**, without self-escalating privileges, without crossing tenants, and with clear auditing.

A customer reports that user §u18§ in tenant §t1§ cannot see a report. Support agent §admin7§ wants to reproduce §u18§'s experience. A dangerous implementation is letting the frontend send a header:

~~~http
GET /api/reports
X-Impersonate-User: u18
~~~

and having the backend do:

~~~ts
// UNSAFE: user self-determines effective identity.
request.user = await users.findById(
  request.headers["x-impersonate-user"]
);
~~~

A caller could try §X-Impersonate-User: ceo§ or §X-Impersonate-User: global-admin§. Even if only a support role is allowed to set the header, a support admin could still overreach across targets, tenants, actions, or purposes if the server lacks granular policy.

**Admin impersonation** (also called *support impersonation* or *login as user*) is the capability for **an authorized actor** to use a scope-limited session to observe or perform **a permitted subset of actions** within a target user's context. The core requirement is that the system **always stores both the real actor and the target user**, and enforces authorization at **two points: when starting the session and when each request executes**.

This lesson belongs to the §SECURITY_AUTHORIZATION_FUNDAMENTALS§ authorization module: decisions based on **subject – action – resource – context**, combining RBAC/ABAC, object and tenant levels, server-side enforcement, policy management, auditing, and testing access vulnerabilities.

### After this lesson, learners will be able to

- Distinguish admin impersonation from user login, delegation, token exchange, break-glass, and session hijacking.
- Model **authenticated actor**, **target/effective user**, impersonation session, and support scope.
- Design start/stop conditions: dedicated permissions, MFA, case/ticket, and consent/approval when required.
- Protect tokens/sessions from losing actor attribution, audience confusion, replay, and privilege escalation.
- Implement **dual authorization** at PEP/PDP for each action and object, within the exact tenant.
- Block sensitive operations by default: granting permissions, MFA, passwords, API keys, payments, approvals, and data exports.
- Write TypeScript/SQL examples for policy, session state, auditing, and transactions/revocation.
- Test cross-tenant, BOLA, BFLA, confused deputy, nested impersonation, stale cache, and side effects.

## 1. Authentication Differs from Impersonation and Authorization

**Authentication** determines which user actually proved their identity via password, MFA, or another method. In an admin session:

~~~text
authenticatedActor = admin7
selectedTarget = u18
tenant = t1
purpose = case TICKET-123
mode = IMPERSONATION
~~~

§admin7§ **does not become someone logged in with §u18§'s identity**. Simulating a user does not prove that user just confirmed a transaction or completed MFA.

**Authorization** asks:

1. Is §admin7§ allowed to create a support session to simulate §u18§ in §t1§?
2. Once the session exists, is §admin7§ allowed to perform §report.read§ on §report:r7§ in §u18§'s context?
3. Is that action/field denied by impersonation policy?
4. Are the session, actor, target, resource, and membership **still valid** at request time?

Having the §support.impersonation.start§ permission **does not mean having permission to execute all of the target's permissions**.

## 2. Four Concepts That Must Not Be Mixed

| Concept | Meaning | Example |
|---|---|---|
| **Actor** | Real person who authenticated and is accountable | §admin7§ |
| **Target user** | User being simulated | §u18§ |
| **Effective context** | Target's data/permissions used to reproduce experience | u18's features/roles in t1 |
| **Impersonation session** | Specific server-created simulation grant, with scope/expiry | §imp-42§ |

In a normal request:

~~~text
actor = u18
effectiveUser = u18
mode = NORMAL
~~~

In a support request:

~~~text
actor = admin7
effectiveUser = u18
mode = IMPERSONATION
sessionId = imp-42
tenantId = t1
ticketId = TICKET-123
~~~

**Wrong:** Only replacing §request.userId=u18§ without preserving §actorId=admin7§. If so, audits will claim u18 performed the action, SoD conditions can be bypassed, and downstream services will not know this is a support session.

An input to the PDP might use:

~~~text
authenticatedActor = admin7
effectiveSubject = u18
action = report.read
resource = report:r7
mode = IMPERSONATION
context = { tenantId:t1, supportSessionId:imp-42 }
~~~

## 3. How Impersonation Differs from Other Delegation Mechanisms

| Mechanism | Difference |
|---|---|
| **User login** | Actor and subject are identical; real user authenticates |
| **Delegation** | A person/service is delegated specific actions within bounds |
| **Support impersonation** | Support actor observes or performs limited operations as target |
| **Break-glass** | Emergency access with dedicated policy, duration, and audit |
| **Session hijacking/account takeover** | Using or spoofing a session without authority |
| **Shared support account** | Multiple people share one identity, losing traceability |
| **View-as preview** | Simulates UI permissions/features, may not need real data |
| **Service token exchange** | Service receives a delegated token under purposefully designed semantics |

If you only need to know "which buttons u18 sees", you can use **permission simulation or view-as** instead of impersonation on production data. That is usually a lower-privilege solution.

## 4. Threat Model for Admin Impersonation

Assets at risk:

- Customer data and files inside tenants.
- Roles, ACLs, memberships, owner/relationship grants.
- Passwords, MFA, session/refresh tokens, API keys.
- Approvals, payments, transactions, and signatures.
- Actor identity and audit provenance.

Attack paths:

1. Normal user self-injects the §X-Impersonate-User§ header.
2. Legitimate support admin picks a target outside assigned tenants.
3. Attacker who hijacked a support admin session starts impersonation without fresh MFA.
4. Downstream consumer only reads §sub=target§, dropping actor.
5. Support session calls §startImpersonation§ again.
6. Cached ALLOW from target is misused as admin permission.
7. Target is promoted to a higher role while support session is open.
8. Token continues to be used after STOP/REVOKE.
9. REST is protected but GraphQL/workers skip impersonation mode checks.
10. Audit records the action as if performed directly by the target.

**Permission to start a session is only one step; every subsequent read/write must still pass proper authorization.**

## 5. Conditions to Start Impersonation

Use dedicated permissions:

~~~text
support.impersonation.start
support.impersonation.stop
support.impersonation.viewAudit
~~~

Can be scoped further:

~~~text
support.impersonation.startReadOnly
support.impersonation.startLimitedWrite
support.impersonation.approveSensitiveAccess
~~~

A typical start policy:

~~~text
actor.authenticated = true
AND actor.active = true
AND actor.hasPermission("support.impersonation.startReadOnly", tenant)
AND actor.supportTenantAssignment = tenant
AND actor.recentMFA = true
AND target.exists AND target.active
AND target.tenantId = tenant
AND target.privilegeLevel allowed by policy
AND ticket/purpose valid
AND consent/approval valid when required by policy
AND requestedScope <= actorAllowedSupportScope
AND sessionTTL <= maxPolicyTTL
AND noExplicitDeny
~~~

Do not check only §isAdmin=true§ or §role=support§. **Never allow global admins or service accounts as impersonation targets by default**; high-privilege accounts require separate policies and are usually blocked.

If the actor is suspended or loses their tenant assignment, open sessions must become invalid per the defined revocation mechanism.

## 6. Tenant Isolation and Target Objects

Example:

~~~text
admin7: support assignment tenant=t1
u18: member tenant=t1
u30: member tenant=t2
doc42: belongsTo tenant=t1
doc44: belongsTo tenant=t2
~~~

| Request | Expected Outcome |
|---|---|
| admin7 simulates u18 in t1, all conditions met | May PERMIT |
| admin7 simulates u30 in t2 | DENY if lacking t2 assignment |
| admin7 simulates u18 to read doc42 which u18 can access | May PERMIT when in scope |
| admin7 uses t1 session to read doc44 belonging to t2 | DENY |
| admin7 changes §tenantId=t2§ in URL | DENY due to session tenant mismatch |
| admin7 changes §targetUserId§ after session creation | DENY because session target is immutable |

Always load the target's and resource's real tenant from trusted sources. The ID in the URL is only the **requested object**, not proof of access permission.

For users with multi-tenant memberships, sessions must still be **bound to a specific tenant**. Never let a client switch the active tenant of an impersonation session via a query parameter.

## 7. Effective Permissions: Take the Intersection, Not the Union

A safe default model:

~~~text
MayActUnderImpersonation =
  ActorAuthorizedForTargetAndTenant
  AND ImpersonationSessionActive
  AND ActionInSessionScope
  AND ActionAllowedBySupportPolicy
  AND TargetAuthorizedForResourceAndAction
  AND HardConstraintsSatisfied
~~~

In this model, effective permissions are **not**:

~~~text
effectivePermissions =
  actorAdminPermissions UNION targetPermissions
~~~

Example:

~~~text
Target u18: report.read = true, invoice.approve = false
Support admin7: report.read = true, invoice.approve = false

=> report.read may be considered.
=> invoice.approve is DENIED.
~~~

When support needs diagnostic metadata that the target normally cannot view, it should be a separate **§support.readDiagnosticMetadata§** action with its own policy, audit, and field filtering. Do not pretend the target executed an action beyond their own permissions.

Some products have workflows to fix issues on a customer's behalf; use a §support.performApprovedOperation§ action with explicit approval/consent and scope, rather than opening all of the target's write permissions by default.

## 8. Read-Only by Default and Actions That Should Be Blocked

| Action/Data Group | Why Risky? |
|---|---|
| Change password/login email/MFA/recovery | Leads to account takeover |
| Create/view/revoke API keys, refresh tokens | Creates long-lived privileges |
| Change role, membership, owner, ACL | Privilege escalation |
| Invite tenant admin, change support access policy | Alters core controls |
| Payments, billing, bank details | Financial impact |
| Sensitive approve/reject, sign/accept contracts | Forges user intent, violates SoD |
| Bulk export, download secrets or PII | Large-scale data exposure |
| Irreversible deletion, purge audit | Loss of data/evidence |
| Send messages/emails under target's name | Impersonation fraud |
| Start nested impersonation | Can lose actor attribution |

**Read-only does not mean completely safe**: reading personal info, secrets, or restricted records is still sensitive. Output/field-level filtering, tenant checks, and scoped auditing are required—not just blocking POST/PUT/DELETE.

Do not infer action solely from HTTP method. A §POST /search§ can be a query; a poorly designed §GET§ API can cause side effects. Policies must evaluate **action semantics**.

## 9. Flow for Initializing a Support Session

~~~text
1. admin7 logs into the support console and completes MFA.
2. admin7 receives case TICKET-123 regarding tenant t1.
3. admin7 selects u18 and purpose "reproduce report bug".
4. Server resolves target, tenant, support assignment.
5. PIP verifies consent/approval per policy.
6. PDP evaluates support.impersonation.startReadOnly.
7. If PERMIT, server issues session imp-42 with actor, target,
   tenant, purpose, allowlisted actions, expiry, version.
8. UI displays banner "Viewing in context of u18".
9. Every backend request undergoes dual permission verification.
10. Session ends on stop, expiry, revoke, or policy change.
~~~

**Support does not need to know the target's password, TOTP, backup codes, or original cookies.** Use a dedicated support session instead of actually logging in with user credentials.

### Customer Consent and Approval

Requirements vary by contract and data type. A system may require customers to toggle support access on, a user/tenant admin to confirm per ticket, or an internal reviewer to approve sensitive access. A separate emergency workflow can exist if needed.

**Never trust client-sent §consent=true§.** Consent/approval must come from an authoritative source and bind the exact tenant, actor, target, purpose, and validity period.

## 10. Lifecycle, Revocation, and Expiration

~~~mermaid
flowchart TD
  A[Actor requests start] --> B[PDP checks permissions MFA consent scope]
  B --> C{PERMIT?}
  C -- No --> D[DENY + audit]
  C -- Yes --> E[Short-lived ACTIVE session]
  E --> F[Request through PEP]
  F --> G[PDP checks actor target action resource]
  G -- DENY --> H[Block with no side effects]
  G -- PERMIT --> I[Execute within scope]
  I --> J[Audit decision outcome]
  E --> K[STOPPED]
  E --> L[REVOKED]
  E --> M[EXPIRED]
  E --> N[SUSPENDED]
~~~

| State | Meaning | Accept Requests? |
|---|---|---|
| REQUESTED | Waiting for approval if applicable | No |
| ACTIVE | Session issued, within TTL | Only if all current conditions pass |
| STOPPED | Actor actively ended it | No |
| REVOKED | Revoked by security/customer | No |
| EXPIRED | Past deadline | No |
| SUSPENDED | Needs re-review due to role/policy change | No |

Do not rely on cleanup jobs to block expiration; **§now >= expiresAt§ must DENY** even if DB state has not yet updated.

## 11. Session Tokens Preserving Both Actor and Target

An **illustrative JWT payload**, not a signed token:

~~~json
{
  "iss": "https://auth.example.invalid",
  "aud": "support-impersonation-api",
  "sub": "user:u18",
  "act": {"sub": "user:admin7"},
  "jti": "imp-42",
  "tenant_id": "t1",
  "mode": "impersonation",
  "scope": ["report.read", "profile.readLimited"],
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

Systems can also use **server-side opaque session IDs** instead of JWTs, which are often easier to revoke and check state. If using JWT:

- Verify signature/algorithm, issuer, audience, issued/expiry, and token type.
- §sub§ is the effective user **only when consumers understand the actor structure**; do not blindly apply this assumption to every service.
- §act§/actor must be preserved through gateways and downstream services.
- §jti§ binds to server session/denylist or version to support revocation.
- Scope/tenant/mode are server-issued; never accept this JSON from the client as proof.
- Short TTL; **never issue the target's refresh token**.
- Separate audiences: ordinary user APIs must only accept impersonation tokens if they have actor-aware policies.
- Never let a service read only §sub=u18§ and treat u18 as having just authenticated/passed MFA.

**Audience confusion** is a primary hazard: a token meant only for support APIs must never be accepted by APIs for password changes, payments, or contract signing.

## 12. Browser Protection and Session Storage

- Use HTTPS; appropriate §Secure§, §HttpOnly§, and §SameSite§ cookies.
- CSRF protection for state-changing operations; §SameSite§ alone is insufficient across all models.
- Never put bearer tokens in URLs, analytics, referers, or logs.
- Avoid storing long-lived impersonation credentials in §localStorage§.
- Never copy the target's real cookies/sessions.
- Keep impersonation sessions separate from admin sessions and do not widen refresh grants.
- On stop, revoke immediately and return to actor identity.
- Prominent UI banner on **every page** during impersonation, showing target/tenant and an end button.
- Prevent parallel tabs from accidentally causing an admin tab to send requests in the target context.
- Defend against XSS, session fixation, clickjacking, and open redirects in start/stop flows.

**The banner is an operational safety control, not enforcement.** APIs must still enforce authorization if a caller hides the banner, modifies JavaScript, or calls HTTP directly.

## 13. Session Binding, Replay, and Nested Impersonation

A server-side session record should contain:

~~~text
id: imp-42
actorId: admin7
targetId: u18
tenantId: t1
ticketId: TICKET-123
mode: READ_ONLY
allowedActions: ["report.read", "profile.readLimited"]
createdAt: server time
expiresAt: server time + short TTL
state: ACTIVE
policyVersion: impersonation-v4
actorAuthSessionId: admin-session-77
~~~

When a request uses §imp-42§, the server must check actor, target, tenant, and state **from the record**, not from the body. A session cannot switch to another target, expand `allowedActions`, or extend TTL itself.

### Anti-Replay Checks

- Valid signed token or high-entropy unpredictable session ID, never leaked via logs/URLs.
- Expiration and revocation checked on the backend.
- Actor's admin session remains valid per policy.
- Reject token at wrong audiences.
- Session bounded by tenant and actions; rate limiting and inactivity timeout can apply.
- When support permission or consent is revoked, the session is invalidated per consistency requirements.
- Never issue long-lived refresh tokens of the target.

IP or device binding can aid anomaly detection, but **is insufficient as the sole security layer**, because mobile networks/NAT change IPs and attackers may share the same network.

### Disallow Nested Impersonation

~~~text
admin7 -> impersonate u18
u18 context -> startImpersonation u30
u30 context -> invite tenant-admin
~~~

If the start API looks only at effective user §u18§ and forgets mode/actor, uncontrolled identity-chaining can occur.

**Deny by default:** block §startImpersonation§ when the request is already in IMPERSONATION mode. A true multi-tier delegation model requires dedicated policy and provenance, never arising accidentally by reusing user tokens.

## 14. PEP/PDP/PIP/PAP for Impersonated Requests

~~~mermaid
flowchart TD
  A[Support request with impersonation session] --> B[PEP verifies credential/session]
  B --> C[PIP loads actor target tenant and state]
  D[PAP provides support policy and deny list] --> E[PDP checks action/resource]
  C --> E
  E --> F{Final PERMIT?}
  F -- No --> G[Block and audit DENY]
  F -- Yes --> H[PEP checks obligations/filters output]
  H --> I[Repository query with tenant/object guard]
  I --> J[Audit actor + target + outcome]
~~~

Roles:

| Component | Responsibility |
|---|---|
| **PEP** | Intercepts at gateway/controller/service, enforces mode recognition without losing actor |
| **PDP** | Decides whether resource may be accessed under the specific support session |
| **PIP** | Supplies actor role/assignment, target membership, resource tenant, session state, consent |
| **PAP** | Manages permissions, support action allowlist, deny rules, approvals, TTL, policy version |
| **Repository** | Executes tenant/object-scoped queries, applies output filtering |
| **Audit** | Logs actor, target, tenant, action, resource, reason, decision, and outcome |

A session start §PERMIT§ **must not be cached into permission to run every request**. The PEP must check actor/session/resource/action whenever a request actually occurs.

## 15. TypeScript: Impersonation Policy Data

The following example models a **read-only** support session; it does not grant permissions to change passwords, roles, or billing.

~~~ts
type SupportAction =
  | "report.read"
  | "profile.readLimited"
  | "document.read"
  | "document.update"
  | "role.change"
  | "password.reset"
  | "billing.update";

type Actor = {
  id: string;
  active: boolean;
  suspended: boolean;
  supportPermission: boolean;
  supportTenantIds: readonly string[];
};

type Target = {
  id: string;
  active: boolean;
  tenantId: string;
  accountType: "human" | "service";
  privilegeLevel: "normal" | "tenant-admin" | "global-admin";
};

type ImpersonationState =
  | "ACTIVE" | "STOPPED" | "REVOKED"
  | "EXPIRED" | "SUSPENDED";

type ImpersonationSession = {
  id: string;
  actorId: string;
  targetId: string;
  tenantId: string;
  state: ImpersonationState;
  mode: "READ_ONLY" | "LIMITED_WRITE";
  allowedActions: readonly SupportAction[];
  ticketId: string;
  createdAtMs: number;
  expiresAtMs: number;
  policyVersion: string;
  actorSessionId: string;
};

type Resource = {
  id: string;
  tenantId: string;
  type: "report" | "profile" | "document";
  ownerId: string;
  sensitivity: "normal" | "restricted";
};

type Decision = {
  effect: "PERMIT" | "DENY" | "STEP_UP_REQUIRED";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "impersonation-v4";
const MAX_TTL_MS = 15 * 60_000;

const READ_ACTIONS = new Set<SupportAction>([
  "report.read",
  "profile.readLimited",
  "document.read"
]);

function deny(reasonCode: string): Decision {
  return {
    effect: "DENY", reasonCode,
    policyVersion: POLICY_VERSION
  };
}
function permit(reasonCode: string): Decision {
  return {
    effect: "PERMIT", reasonCode,
    policyVersion: POLICY_VERSION
  };
}
~~~

Values for §supportPermission§ and §supportTenantIds§ must come from an authoritative governance system, not unverified user-supplied claims. §READ_ACTIONS§ is an illustrative action registry; production can use a PAP versioned policy.

## 16. TypeScript: Decision to Start Impersonation

~~~ts
type StartContext = {
  nowMs: number;
  actorMfaAtMs: number | null;
  currentMode: "NORMAL" | "IMPERSONATION";
  targetSupportAccessAllowed: boolean;
  ticketValidated: boolean;
  requestedTenantId: string;
  requestedTtlMs: number;
};

const MFA_MAX_AGE_MS = 5 * 60_000;

function freshMfa(
  verifiedAtMs: number | null, nowMs: number
): boolean {
  return verifiedAtMs !== null &&
    Number.isFinite(verifiedAtMs) &&
    Number.isFinite(nowMs) &&
    verifiedAtMs <= nowMs &&
    nowMs - verifiedAtMs <= MFA_MAX_AGE_MS;
}

function decideStartImpersonation(
  actor: Actor,
  target: Target,
  ctx: StartContext
): Decision {
  if (ctx.currentMode !== "NORMAL") {
    return deny("NESTED_IMPERSONATION_DENIED");
  }
  if (!actor.active || actor.suspended ||
      !actor.supportPermission) {
    return deny("SUPPORT_PERMISSION_REQUIRED");
  }
  if (!target.active ||
      target.accountType !== "human" ||
      target.privilegeLevel !== "normal") {
    return deny("TARGET_NOT_ELIGIBLE");
  }
  if (
    target.tenantId !== ctx.requestedTenantId ||
    !actor.supportTenantIds.includes(ctx.requestedTenantId)
  ) {
    return deny("TENANT_SCOPE_MISMATCH");
  }
  if (!ctx.targetSupportAccessAllowed ||
      !ctx.ticketValidated) {
    return deny("SUPPORT_CASE_NOT_AUTHORIZED");
  }
  if (!Number.isFinite(ctx.requestedTtlMs) ||
      ctx.requestedTtlMs <= 0 ||
      ctx.requestedTtlMs > MAX_TTL_MS) {
    return deny("TTL_OUT_OF_POLICY");
  }
  if (!freshMfa(ctx.actorMfaAtMs, ctx.nowMs)) {
    return {
      effect: "STEP_UP_REQUIRED",
      reasonCode: "RECENT_MFA_REQUIRED",
      policyVersion: POLICY_VERSION
    };
  }
  return permit("SUPPORT_START_ALLOWED");
}
~~~

**Key points:** Session creators cannot select service or global admin targets in the sample policy; the actor needs both support permission **and** tenant assignment; sessions cannot be nested; context requires ticket/consent/approval; fresh MFA and bounded TTL are enforced.

**Limitation:** The simplified example gives the target a single tenant, whereas production may have multiple tenant memberships, account classifications, and customer-level support grants. In that case, PIP/ABAC must resolve facts in the proper scope; never relax target checks because the sample model is simple.

## 17. TypeScript: Dual Authorization on Every Request

To implement this, we need two independent decisions:

1. **Actor/session policy:** Does the support admin have permission to continue the session, is the action in scope, and is it not denied by impersonation mode?
2. **Target/object policy:** Is the target allowed to perform that action on the **actual resource** per membership, owner, role, and context?

~~~ts
type RequestContext = {
  nowMs: number;
  authenticatedActorSessionId: string;
  authenticatedActorId: string;
  requestedTenantId: string;
  isTargetAuthorized: boolean;
  isAllowedBySupportDataPolicy: boolean;
};

function decideImpersonatedRead(
  actor: Actor,
  target: Target,
  session: ImpersonationSession,
  resource: Resource,
  action: SupportAction,
  ctx: RequestContext
): Decision {
  if (!actor.active || actor.suspended ||
      !actor.supportPermission) {
    return deny("ACTOR_NOT_AUTHORIZED");
  }
  if (session.state !== "ACTIVE" ||
      session.policyVersion !== POLICY_VERSION ||
      !Number.isFinite(ctx.nowMs) ||
      ctx.nowMs >= session.expiresAtMs) {
    return deny("SESSION_NOT_ACTIVE");
  }
  if (
    session.actorId !== actor.id ||
    ctx.authenticatedActorId !== actor.id ||
    session.actorSessionId !==
      ctx.authenticatedActorSessionId ||
    session.targetId !== target.id
  ) return deny("SESSION_PRINCIPAL_MISMATCH");

  if (!target.active ||
      target.accountType !== "human" ||
      target.privilegeLevel !== "normal") {
    return deny("TARGET_NOT_ELIGIBLE");
  }
  if (
    session.tenantId !== ctx.requestedTenantId ||
    target.tenantId !== session.tenantId ||
    resource.tenantId !== session.tenantId ||
    !actor.supportTenantIds.includes(session.tenantId)
  ) return deny("TENANT_SCOPE_MISMATCH");

  // In this sample, all sessions are READ_ONLY.
  if (session.mode !== "READ_ONLY" ||
      !READ_ACTIONS.has(action) ||
      !session.allowedActions.includes(action)) {
    return deny("IMPERSONATION_ACTION_DENIED");
  }
  if (!ctx.isTargetAuthorized) {
    return deny("TARGET_NOT_AUTHORIZED_ON_RESOURCE");
  }
  if (!ctx.isAllowedBySupportDataPolicy ||
      resource.sensitivity === "restricted") {
    return deny("DATA_CLASSIFICATION_DENIED");
  }

  return permit("IMPERSONATED_READ_ALLOWED");
}
~~~

**Important:** The two Booleans §isTargetAuthorized§ and §isAllowedBySupportDataPolicy§ are **results from an authoritative PDP/PIP**, not client-supplied body/headers. The real service must compute them via permission/object/field checks and current resource sources.

For sensitive actions, §mode=IMPERSONATION§ must be an **explicit DENY condition**, even if the target holds strong permissions. Never reuse decisions when the resource or tenant changes.

### Distinguish Profile from Secrets

If the target is allowed to read a profile, the support session should still receive only §profile.readLimited§ and a safe response projection. Never let fields like §passwordHash§, §apiKey§, or §recoveryCodes§ be returned simply because the ORM includes them.

## 18. Start Endpoint and Stop Endpoint

A pseudocode flow:

~~~ts
async function startSupportImpersonation(request: Request) {
  const actor = request.authenticatedActor;
  if (!actor) return http(401);

  const targetId = parseUserId(request.body.targetUserId);
  const tenantId = parseTenantId(request.body.tenantId);
  const ticketId = parseTicketId(request.body.ticketId);
  if (!targetId || !tenantId || !ticketId) return http(400);

  const [trustedActor, target, caseAccess] =
    await loadSupportStartContext({
      actorId: actor.id,
      targetId,
      tenantId,
      ticketId
    });

  if (!target || !trustedActor) return http(404);

  const decision = decideStartImpersonation(
    trustedActor, target, {
      nowMs: serverClock.now(),
      actorMfaAtMs: request.authenticatedMfaAtMs,
      currentMode: request.securityMode,
      targetSupportAccessAllowed:
        caseAccess.supportConsentApproved,
      ticketValidated: caseAccess.validTicket,
      requestedTenantId: tenantId,
      requestedTtlMs: MAX_TTL_MS
    }
  );
  await auditStartDecision(actor.id, targetId, decision);

  if (decision.effect === "STEP_UP_REQUIRED") {
    return issueActorMfaChallenge();
  }
  if (decision.effect !== "PERMIT") return http(403);

  // Server writes session only if policy still holds.
  const result = await supportSessions.createWithGuard({
    actorId: actor.id,
    actorAuthSessionId: request.authSessionId,
    targetId,
    tenantId,
    ticketId,
    mode: "READ_ONLY",
    allowedActions: [...READ_ACTIONS],
    ttlMs: MAX_TTL_MS
  });

  return result.created
    ? http(201, { sessionId: result.opaqueSessionId })
    : http(409);
}
~~~

The example is pseudocode; §Request§, §http§, §loadSupportStartContext§, and repositories are illustrative interfaces. Returned real tokens/IDs must be protected like credentials, never sent to analytics or logs.

Stop:

~~~ts
async function stopSupportImpersonation(request: Request) {
  const actor = request.authenticatedActor;
  const sessionId = request.supportSessionId;
  if (!actor || !sessionId) return http(401);

  const stopped = await supportSessions.stopOwnedSession({
    sessionId,
    actorId: actor.id,
    actorAuthSessionId: request.authSessionId
  });
  return stopped ? http(204) : http(404);
}
~~~

**Do not let normal users or other admins stop sessions arbitrarily**; the security team can have §support.impersonation.revokeAny§ via a separate action and audit. Never treat an easily guessable §sessionId§ as proof by itself.

## 19. SQL: Storing Impersonation Sessions Safely

An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE support_impersonation_sessions (
  id                  uuid PRIMARY KEY,
  actor_user_id       uuid NOT NULL,
  target_user_id      uuid NOT NULL,
  tenant_id           uuid NOT NULL,
  actor_auth_sid      uuid NOT NULL,
  ticket_id           text NOT NULL,
  mode                text NOT NULL
    CHECK (mode IN ('READ_ONLY', 'LIMITED_WRITE')),
  state               text NOT NULL
    CHECK (state IN (
      'ACTIVE', 'STOPPED', 'REVOKED', 'EXPIRED', 'SUSPENDED'
    )),
  created_at          timestamptz NOT NULL DEFAULT now(),
  expires_at          timestamptz NOT NULL,
  revoked_at          timestamptz NULL,
  policy_version      text NOT NULL,
  allowed_actions     text[] NOT NULL,
  CHECK (actor_user_id <> target_user_id),
  CHECK (created_at < expires_at)
);

CREATE INDEX ix_support_sessions_actor
  ON support_impersonation_sessions (
    tenant_id, actor_user_id, state, expires_at
  );
~~~

This schema is **illustrative**, omitting all tenant-scoped FKs, consent/reviewer provenance, immutable audit logs, hashed token/session secrets, or DB privilege requirements. §allowed_actions§ must come from server policy; clients must never supply an arbitrary string array.

Use high-entropy opaque tokens, preferably storing a hash verifier server-side rather than raw bearer tokens. **Never store the target's password or real session token.**

### Session Must Be Bound to the Actor

A session belonging to §admin7§ must not be transferable simply because someone else obtains §imp-42§. When verifying tokens/sessions, the server must confirm the matching **actor authenticated session** and valid state/tenant.

## 20. SQL: Reading Only Active Sessions Where Actor Remains Authorized

Partial example of guarded read conditions:

~~~sql
-- $1 supportSessionId
-- $2 authenticatedActorId
-- $3 authenticatedActorSessionId
-- $4 tenantId resolved from the resource request
SELECT s.id, s.actor_user_id, s.target_user_id,
       s.tenant_id, s.allowed_actions,
       s.mode, s.policy_version
FROM support_impersonation_sessions AS s
JOIN users AS actor
  ON actor.id = s.actor_user_id
JOIN users AS target
  ON target.id = s.target_user_id
JOIN support_tenant_assignments AS ta
  ON ta.actor_user_id = s.actor_user_id
 AND ta.tenant_id = s.tenant_id
 AND ta.active = TRUE
WHERE s.id = $1
  AND s.actor_user_id = $2
  AND s.actor_auth_sid = $3
  AND s.tenant_id = $4
  AND s.state = 'ACTIVE'
  AND s.expires_at > CURRENT_TIMESTAMP
  AND s.policy_version = 'impersonation-v4'
  AND actor.suspended = FALSE
  AND target.suspended = FALSE
  AND target.account_type = 'human';
~~~

**Not a complete query for PERMIT**: you must still check actor permissions, target membership, consent/support case, action allowlist, resource ownership, and sensitive data via the PDP before querying/writing actual resources.

The query has a tenant guard but **does not automatically solve all races** if support assignment or target state changes in another transaction. For write actions, isolation/recheck near commit is even more critical.

### Conditional Stop/Revoke

~~~sql
-- $1 sessionId, $2 actorId, $3 actorAuthSid
UPDATE support_impersonation_sessions
SET state = 'STOPPED',
    revoked_at = CURRENT_TIMESTAMP
WHERE id = $1
  AND actor_user_id = $2
  AND actor_auth_sid = $3
  AND state = 'ACTIVE'
RETURNING id, state;
~~~

Once a session is STOPPED/REVOKED/EXPIRED, every subsequent request must DENY based on state/time, **without waiting for cleanup jobs**.

## 21. Object-Level and Field-Level Enforcement During Impersonation

A support agent simulates u18 and calls:

~~~http
GET /tenants/t1/documents/doc42
~~~

The PDP must verify:

- Actor §admin7§ has sufficient support permissions in t1.
- Session §imp-42§ is ACTIVE and action §document.read§ is in scope.
- Target §u18§ has permission to read **doc42 specifically** (owner/group/ACL).
- §doc42§ actually belongs to t1; not merely the URL saying t1.
- Classification allows support to read it.
- Output fields are restricted by target read permissions and support policy.
- Never return secrets/internal notes just because the entity has those fields.

If u18 lacks permission on §doc43§, the support admin must not obtain doc43 via default impersonation either, even if support admin has account management permissions.

### BOLA in Impersonation

Test:

~~~text
GET /tenants/t1/documents/doc42 -> PERMIT
GET /tenants/t1/documents/doc43 -> must recheck, likely DENY
GET /tenants/t2/documents/doc44 -> DENY
~~~

Do not cache §isImpersonatedUserAuthorized=true§ keyed only by userId and apply it across all resources.

### Field-Level Filtering

A profile API may return:

~~~json
{
  "displayName": "Nguyen An",
  "timezone": "Asia/Ho_Chi_Minh"
}
~~~

but must never automatically return §passwordHash§, §secretResetToken§, §privateNotes§, or §apiKeys§. Field read and write have separate permissions; a read-only support session must not modify any field just because the frontend has a form.

## 22. SoD, MFA, and Actions Representing User Intent

Impersonation can violate **Separation of Duties** if the system assumes the target is approving things themselves:

~~~text
Invoice inv42.createdBy = admin7
Target u18 is reviewer.
admin7 impersonates u18 -> invoice.approve(inv42).
~~~

If policy looks only at effective user §u18§, it may conclude the approver differs from the maker even though **the real actor is still admin7**.

SoD rules and accountability must evaluate the **real actor**, target, and purpose. For actions like approving, signing, transferring money, deleting, or changing permissions, **the safest approach is to DENY completely in impersonation mode**; if a separate support workflow exists, require independent approval/attestation rather than pretending u18 just expressed consent.

admin7's MFA **must not be treated as MFA performed by u18**. Similarly, a support session does not substitute for the target's agreement on actions requiring user consent or legal attestation.

## 23. Time-of-Check to Time-of-Use and Permission Revocation

A race:

~~~text
T0: admin7 has t1 support permission, starts imp-42.
T1: Security team revokes admin7's support assignment.
T2: admin7 still uses old token to call GET or PATCH.
~~~

If the PEP checks only token §exp§ without updating support assignment/session state, access can outlive policy.

Required:

- Check session state server-side or token version/denylist with a clear revocation SLA.
- Recheck actor permission/tenant assignment and target state per policy.
- Never use expired/stale PERMIT caches, especially after support access was revoked.
- Attach policy version and handle version drift.
- For write commands: transaction/conditional update checking current resource state at write time.
- For long-running jobs: revalidate at execution, never trust an enqueue-time snapshot.

**Short TTLs reduce risk but do not guarantee immediate revocation.** If immediate revocation is needed, there must be a session state/consistency check path meeting that requirement.

## 24. Consent, User Notifications, and Privacy

Impersonation can touch data that users and organizations expect only they see. Therefore access policies must consider **transparency, purpose of access, data minimization, and duration**.

Applicable practices:

1. Tenant owners can enable/disable support impersonation capability.
2. Require customer approval or user consent for specific sessions when contract/policy demands.
3. Display purpose, ticket, support agent, duration, and scope.
4. Send pre- or post-access notifications depending on sensitivity and applicable rules.
5. Limit data on a need-to-know basis; mask/redact sensitive fields.
6. Do not inspect all production data by default just to debug UI.
7. Provide a way for tenants/users to revoke support access if supported by the product.
8. Define audit retention and access controls.
9. Do not take screenshots containing confidential data and upload them to unprotected support systems.
10. Separate support diagnostic traces from personal content as much as possible.

**Consent is not a Boolean chosen by the support admin.** When approval is required, fetch state from a trusted system with approver identity, scope, timestamp, version, and revocability.

Some lawful access scenarios may not require individual consent, but must still comply with contracts and organizational policies. Legal conclusions must rest on concrete context, not feature names.

## 25. Auditing Preserving the Real Actor's Identity

When impersonation is active, audits must answer **who actually did what under whose context**, rather than just logging `userId=u18`.

Example start event:

~~~json
{
  "eventType": "security.impersonation.started",
  "requestId": "req-start-8",
  "actorId": "admin7",
  "targetUserId": "u18",
  "tenantId": "t1",
  "sessionId": "imp-42",
  "ticketId": "TICKET-123",
  "purposeCode": "REPRODUCE_REPORT_ISSUE",
  "policyVersion": "impersonation-v4",
  "mode": "READ_ONLY",
  "decision": "PERMIT",
  "enforcementResult": "SESSION_CREATED"
}
~~~

Example impersonated request:

~~~json
{
  "eventType": "security.impersonated_request",
  "requestId": "req-report-92",
  "actorId": "admin7",
  "effectiveUserId": "u18",
  "impersonationSessionId": "imp-42",
  "tenantId": "t1",
  "action": "report.read",
  "resourceType": "report",
  "resourceId": "r7",
  "decision": "PERMIT",
  "decisionPath": "IMPERSONATION",
  "enforcementResult": "APPLIED",
  "policyVersion": "impersonation-v4"
}
~~~

Distinguish clearly:

- **Start decision:** Is the admin allowed to start a support session?
- **Request decision:** Are admin/target allowed to perform this action on this resource?
- **Enforcement outcome:** Did the repository or actual service return data / make changes?
- **Stop/revoke:** Under which request and when was the session ended?
- **Denied attempts:** Were there attempts at role change, MFA reset, cross-tenant access, restricted documents, or nested impersonation?

A `PERMIT` does not prove a DB read/write succeeded; an HTTP 403 does not prove data wasn't leaked if side effects ran before authorization. Audits must link to execution state and request correlation IDs.

### Do Not Log Secrets

Never log raw cookies/tokens, passwords, one-time codes, API keys, or sensitive response bodies. You can log metadata about field/output classes and filtering outcomes without storing secret values.

Audit logs on support–customer relationships are also sensitive data: tenant/support-scoped view permissions, retention, and integrity protections must be enforced.

## 26. Anomaly Monitoring and Incident Response

Useful signals:

| Signal | Risk to Investigate |
|---|---|
| One admin impersonates many users/tenants sequentially | Data harvesting or out-of-scope support |
| Session lacks valid ticket/consent | Workflow bypassed |
| Repeated attempts targeting admin/service users | Privilege escalation |
| Sessions staying active near expiry or repeatedly renewed | Maintaining access beyond purpose |
| Many DENY requests for roles/passwords/billing | Support session abuse |
| Support staff triggering frequent bulk exports | Large-scale data exfiltration |
| Actor permissions revoked yet session continues accessing | Ineffective revocation |
| Audit lacks actorId while containing effectiveUserId | Loss of accountability |
| Session used from unusual locations/devices | Credential theft or session sharing |
| GraphQL/workers showing requests lacking context | Inconsistent enforcement paths |
| Users reporting activities they did not perform | Audit spoofing or actor/target confusion |

When investigating:

1. Revoke the session and related credentials.
2. Suspend support permissions if necessary.
3. Preserve logs/traces with integrity per incident response procedures.
4. Reconcile actor login, start grant, all requests, and customer consent.
5. Identify resources/fields actually read or modified.
6. Notify relevant parties per process and applicable regulations.
7. Patch bypass paths, re-run negative tests, and review policies.

Never assume IP blocking alone is a complete fix or conclude "no issue" just because logs show a valid admin role.

## 27. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Trust `X-Impersonate-User` from client | Arbitrary target spoofing | Accept only server-issued support sessions |
| Overwrite `request.user` and forget actor | Wrong audit and SoD bypass | Separate actor + effective user |
| Only check admin role at start | Impersonate any tenant/user | Action/tenant/target/purpose policy |
| Union admin + target permissions | Privilege escalation | Explicit intersection/support policy |
| Use impersonation token as normal token | Downstream treats target as real user | Audience/mode/actor-aware validation |
| Mint target's refresh token | Long-lived hard-to-revoke access | Short-lived dedicated session |
| Show banner only, don't block API | UI illusion | Server-side PEP enforcement |
| Grant read-only but return full entity | Excessive data exposure | Response projection/field permissions |
| Block PUT/POST without checking action | GET still causes side effects or leaks | Business-action policy |
| Fail to block nested impersonation | Lost provenance or self-escalation | Deny nested by default |
| Skip resource tenant check | Cross-tenant BOLA | Resource tenant guard |
| Session not bound to actorAuthSession | Bearer can be misused by wrong actor | Session binding and verifier |
| Rely solely on JWT exp for revocation | Support permission lost yet token remains valid | Server-state check/version |
| Cache permissions solely by target | ALLOW misapplied across objects or tenants | Scope-aware invalidation |
| Worker drops actor context | Confused deputy | Structured context, recheck at execution |
| Do not audit denied attempts | Hard to detect abuse | Log decision + outcome + actor/target |
| Real user and support admin share one principal ID | Accountabilities conflated | Separate authenticated/effective identities |
| Do not restrict target privilege level | Impersonating global admin | Target eligibility and deny privileged accounts |
| Upload debug screenshots to insecure places | PII leakage | Masking/redaction and proper-tier storage |
| Consent passed in body as `true` | Support self-declares permission | Verified consent/approval record |

## 28. End-to-End Test Matrix

| Test | Expected Outcome |
|---|---|
| Actor without support permission calls start | DENY |
| Actor has permission but not for target's tenant | DENY |
| Actor is suspended | DENY |
| Actor lacks fresh MFA when policy requires | STEP_UP_REQUIRED, no session created |
| Target inactive/suspended | DENY |
| Target is service account | DENY per sample policy |
| Target is global admin | DENY per sample policy |
| Invalid ticket | DENY |
| Consent/approval revoked | Cannot start/continue per policy |
| Start from within an active impersonation session | DENY nested |
| Client sends spoofed impersonation header | Does not alter actor/target |
| Valid session matching actor/target/tenant | May PERMIT actions in scope |
| Use session from a different admin | DENY |
| Use session with different actorAuthSessionId | DENY |
| Change target ID in body/URL | Does not change session's target |
| Session t1 accesses resource in t2 | DENY |
| Target u18 lacks permission to view doc43 | DENY |
| Target can read doc42 but support scope forbids | DENY |
| Support scope allows report.read and target has permission | PERMIT if remaining conditions pass |
| Action role.change | DENY |
| Action password.reset or mfa.disable | DENY |
| Action billing.update or invoice.approve | DENY per read-only |
| API returns profile | Does not leak secrets/passwordHash/API keys |
| GraphQL resolver reads another user | Same policy, DENY |
| Worker receives context missing actor | Does not execute; audit error |
| Token wrong audience/issuer/signature | DENY |
| Token expired | DENY |
| Session STOPPED | DENY |
| Session REVOKED | DENY |
| Actor permission revoked mid-session | No PERMIT beyond consistency target |
| Target changes role while session open | Re-evaluate per policy |
| Resource changes tenant after previous check | No cross-tenant access |
| Stale session cache after revoke | Cannot continue using |
| Audit normal request | Actor=effective user, mode=NORMAL |
| Audit impersonated request | Actor=admin7, effectiveUser=u18 |
| Audit DENY and DB unchanged | Decision DENY recorded, no side effects |
| Real user logs in concurrently with support session | Two independent sessions/provenances |
| Two support tabs with different targets | No context leak or misdirected request |
| Session ended then browser retries request | DENY |

### Illustrative TypeScript Unit Tests

~~~ts
const now = 1_800_000_000_000;

const actor: Actor = {
  id: "admin7", active: true, suspended: false,
  supportPermission: true,
  supportTenantIds: ["t1"]
};

const target: Target = {
  id: "u18", active: true, tenantId: "t1",
  accountType: "human", privilegeLevel: "normal"
};

const session: ImpersonationSession = {
  id: "imp-42",
  actorId: "admin7", targetId: "u18",
  tenantId: "t1", state: "ACTIVE",
  mode: "READ_ONLY",
  allowedActions: ["report.read", "profile.readLimited"],
  ticketId: "TICKET-123",
  createdAtMs: now - 60_000,
  expiresAtMs: now + 300_000,
  policyVersion: POLICY_VERSION,
  actorSessionId: "admin-session-77"
};

const report: Resource = {
  id: "r7", tenantId: "t1", type: "report",
  ownerId: "u18", sensitivity: "normal"
};

const ctx: RequestContext = {
  nowMs: now,
  authenticatedActorId: "admin7",
  authenticatedActorSessionId: "admin-session-77",
  requestedTenantId: "t1",
  isTargetAuthorized: true,
  isAllowedBySupportDataPolicy: true
};

expect(decideImpersonatedRead(
  actor, target, session, report, "report.read", ctx
).effect).toBe("PERMIT");

expect(decideImpersonatedRead(
  actor, target, session, report, "role.change", ctx
).effect).toBe("DENY");

expect(decideImpersonatedRead(
  actor, target, session,
  { ...report, tenantId: "t2" },
  "report.read", ctx
).effect).toBe("DENY");

expect(decideImpersonatedRead(
  actor, target, { ...session, state: "REVOKED" },
  report, "report.read", ctx
).effect).toBe("DENY");

expect(decideImpersonatedRead(
  actor, target, session, report, "report.read",
  { ...ctx, authenticatedActorId: "other-admin" }
).effect).toBe("DENY");

expect(decideImpersonatedRead(
  actor, target, session, report, "report.read",
  { ...ctx, isTargetAuthorized: false }
).effect).toBe("DENY");
~~~

Unit tests check only the policy function. **Integration tests** must run through middleware, token verification, repositories, GraphQL, queued jobs, caches, output serializers, and audits, confirming zero DB/response side effects or field leaks upon DENY.

## 29. Applied Exercise: Supporting an Incident in a Multi-Tenant SaaS

Suppose:

~~~text
Actor: admin7, support.readOnly@tenant t1, fresh MFA.
Target: u18, regular member in tenant t1, active.
Session: imp-42, actor=admin7, target=u18, tenant=t1,
         state=ACTIVE, 10 minutes remaining TTL,
         actions={report.read, profile.readLimited}.
Resources:
  r7: report in t1, u18 has view permission.
  r8: report in t1, u18 lacks permission.
  r9: report in t2, u18 has no membership in t2.
Other target:
  u30: global admin.
~~~

**Questions:**

1. Should support know u18's password to reproduce the UI?
2. Why must `actor=admin7` be preserved when effectiveSubject is u18?
3. Under imp-42, can `report.read` on r7 be PERMITTED?
4. Can `report.read` on r8 be PERMITTED just because admin7 is a support admin?
5. How is `report.read` on r9 via URL t2 decided?
6. Can admin7 change `targetId=u30` inside the current session?
7. If target u30 is a global admin, should simulation be allowed by default?
8. Is `role.change` on u18 allowed even if target u18 has an admin role somewhere else?
9. If admin7 has not completed fresh MFA, how is start handled?
10. What happens if consent is revoked while the session is ACTIVE?
11. Why is an access token with only `sub=u18` dangerous?
12. Why must the impersonation JWT audience be explicit?
13. Should u18's refresh token be issued to admin7?
14. If user u18 cannot read the `apiKey` field, can support read it?
15. What if the support actor is suspended before a worker processes a queued request?
16. If the session is stopped yet cache still returns PERMIT, how should new requests be handled?
17. Is auditing only `userId=u18` sufficient?
18. If u18 has permission to approve an invoice u18 didn't create, can the support session approve it on their behalf?
19. When is view-as/permission simulation sufficient instead of real impersonation?
20. If support needs write operations to fix customer configuration, how should it be designed?
21. Do DENY requests need auditing?
22. Can IP binding replace all token/session checks?
23. Why must CSRF still be considered even with `SameSite` cookies?
24. Which test proves tenant isolation does not rely solely on the URL?

### Suggested Answers

1. **No**, use a dedicated support session; never obtain customer credentials.
2. To preserve accountability, SoD, support permission checks, and accurate auditing.
3. **Yes**, when actor/session/support scope/target/object are all valid.
4. **No**, target permission on the resource is required.
5. **DENY**, wrong tenant and object scope.
6. **No**, target/tenant are immutably bound to the session.
7. **No** in the sample policy; high-privilege targets must be blocked or have separate policies.
8. **No**; read-only/support deny lists still apply.
9. **STEP_UP_REQUIRED**, do not create a session until re-verified.
10. Revoke/suspend the session or recheck per policy and SLA.
11. Services might mistake u18 for self-authenticating and self-consenting.
12. So downstream knows the token is strictly for impersonation-aware APIs.
13. **No**, do not create long-lived credentials under the target's identity.
14. **No**, output field-level filtering and support scope are required.
15. Worker rechecks actor/session/target at execution time; never trusts an old PERMIT.
16. **DENY** via server-state check/version; fix invalidation.
17. **No**, missing real actor, session, tenant, purpose, and mode.
18. **No** under the sample read-only policy; approval is a sensitive action requiring a dedicated workflow.
19. When you only need to inspect UI permissions/features without accessing real private data.
20. Use support-specific actions with customer authorization/approval, narrow scope, audits, and transactions.
21. **Yes**, with appropriate metadata to detect abuse, without logging secrets.
22. **No**, IPs change easily and do not prove authorization.
23. SameSite does not prevent all CSRF threats; origin/token checks and proper request design are needed.
24. Use a t1 session to access a real object in t2 via both t1 and t2 URLs, confirming DENY and zero metadata leakage.

## 30. Admin Impersonation Implementation Checklist

- [ ] Determine when real impersonation is needed versus when view-as suffices.
- [ ] Store real actor and effective user separately throughout the request lifecycle.
- [ ] Never request or store the target's real credentials/cookies.
- [ ] Manage start/stop/audit/support action permissions separately, deny by default.
- [ ] Require actor authentication, MFA, support assignment, and valid ticket/purpose.
- [ ] Fetch consent/approval from trusted sources when required by policy.
- [ ] Check target eligibility: account type, status, privileged roles, and tenant.
- [ ] Create sessions server-side with immutable actor, target, tenant, purpose, scope, TTL, and version.
- [ ] Impersonation tokens have explicit audience/mode/actor context and never issue target refresh tokens.
- [ ] PEP/PDP performs dual checks of actor support policy and target/object policy on every request.
- [ ] Effective permissions never equal the union of admin and target permissions.
- [ ] Default to read-only; business-action deny lists, not just HTTP method checks.
- [ ] Sensitive password/MFA/API key/role/ownership/billing/approval/export actions blocked or in separate workflows.
- [ ] Tenant isolation and object-level authorization enforced in backend/repositories.
- [ ] Output serializer enforces field-level read permissions and support data policy.
- [ ] Disallow nested impersonation by default.
- [ ] Bind session to actor/auth session; defend against replay, CSRF, XSS, and audience confusion.
- [ ] Expiry/revoke/stop take effect per SLA; never depend on cleanup jobs.
- [ ] Caches/workers recheck actor assignment, target state, session revision, and policy version.
- [ ] Never drop actor context across gateways, GraphQL, gRPC, jobs, or logs.
- [ ] UI always clearly displays mode, target/tenant, purpose, and an exit button.
- [ ] Audit start/stop/revoke, request decisions, and enforcement outcomes including actor + target.
- [ ] Monitoring detects high session volume, cross-tenant attempts, and anomalous sensitive actions.
- [ ] Negative tests for BOLA/BFLA, target spoofing, session hijack, cross-tenant, nested, stale cache, and data exposure.
- [ ] Review privacy, retention, customer notifications, and support policy regularly.

**Takeaway:** **Admin impersonation is not logging in with the customer's account, and it does not give administrators unlimited permissions.** The system must preserve the **real actor** alongside the **target**, bind sessions to **tenant, purpose, duration, and actions**, enforce **two-tier server-side authorization on every request**, block sensitive operations, revoke promptly, and audit thoroughly. Only then can user support avoid becoming a privilege escalation vector or cross-tenant vulnerability.
