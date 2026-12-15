# Non-Anonymous Impersonation: Always Preserving the Real Actor's Trail

A support agent named Minh is granted permission to open an **impersonation** session to investigate a bug Lan encountered in tenant A. When Minh views Lan's documents, the application may need to display data according to Lan's permissions. However, if logs record only `actor=Lan`, system notifications show "Lan updated the document", and the database stores `updated_by=Lan` when Minh was actually the one who clicked the button, the system has **hidden the real actor's identity**. This hampers incident tracing, accountability, and detecting misuse of support privileges.

The principle of **non-anonymous impersonation** requires the system to **maintain and protect evidence of the real actor** at every step of a simulated/acting-as session, while distinguishing the actor from the **effective principal** (the subject whose context the task runs under). UI, authorization policies, audits, data mutations, message queues, and downstream services must never erase or swap these two identities. **Impersonation does not mean permission to act under a disguise without leaving a trail.**

This lesson belongs to the **Impersonation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners apply the **subject – action – resource – context** model, distinguish authentication from authorization, combine RBAC/ABAC, object/tenant permissions, server-side enforcement, policy management, and test privilege escalation as well as audit distortion vulnerabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what **non-anonymous impersonation** is and why the real actor and impersonated user must never be treated as one identity.
- Distinguish `authenticated actor`, `effective principal`, `target user`, `tenant principal`, `initiator`, `executor`, and `impersonation session`.
- Design authorization for starting/ending impersonation, read/write scopes, and sensitive operations.
- Propagate actor provenance across APIs, RPCs, jobs, queues, databases, storage, audits, notifications, and support tools.
- Design **tamper-resistant audits** recording both actor and effective subject while respecting data minimization and personal data protection.
- Distinguish the impersonated user's permissions, the support agent's real permissions, and policy/SoD bounds that must not be bypassed.
- Handle tokens/sessions, tenant switching, sign-out/revocation, MFA, step-up, and impersonation session durations.
- Detect cross-tenant BOLA/IDOR, identity spoofing, confused deputies, self-approval, false attribution, and log tampering.
- Implement TypeScript/SQL patterns and build test matrices covering both **authorization decisions and side effects/audits**.

## 2. The Problem: Two Identities, One Request

A request inside an impersonation session:

```text
Authenticated actor:
  accountId = support-minh
  principalId = support-tp-A-11

Effective user / target:
  accountId = customer-lan
  principalId = customer-tp-A-17

Impersonation session:
  id = imp-238
  purpose = investigate-ticket-704
  approvedScope = document:read
  tenantId = tenant-A
  expiresAt = ...

Action:
  document:read

Resource:
  document = doc-A-42
  tenantId = tenant-A
```

To decide Permit, the server must ask not only "Can Lan view D42?" but also "**Is Minh allowed to impersonate Lan in tenant A, with the read action on D42, via session imp-238 which is still valid?**".

After execution, audits must explicitly show:

```text
performedBy = support-minh
effectivePrincipal = customer-tp-A-17
impersonationSessionId = imp-238
action = document:read
resource = doc-A-42
decision = PERMIT
enforcement = DATA_RETURNED_TO_SUPPORT
```

Never collapse to `performedBy=customer-lan`. Users may view a notice about support sessions per policy, yet even if that notice is delayed or suppressed for a valid reason, **internal audits must still preserve the real actor's identity**.

## 3. Impersonation and Anonymity: Not the Same Concept

| Term | Description | Impact on Accountability |
| --- | --- | --- |
| **Impersonation** | Authorized actor works under another principal's context, with limits | Must distinguish actor and effective principal |
| **Delegation** | One party grants specific authority to another | Must record delegator/delegatee, grant source, and actor |
| **Account switching** | User switches to an account/tenant they **truly control** | Must still verify each identity/session |
| **Pseudonymization** | Uses IDs instead of real names/emails in logs | Can protect privacy if IDs remain traceable by authorized parties |
| **Anonymization** | Removes linkability to an individual per applicable standards | Unsuitable if it prevents audits from tracing the accountable actor |
| **Shared account** | Multiple users share credentials | Weakens accountability; not a sound impersonation design |
| **Service account** | Identity of an automated workload | Must not hide the actor/initiator when a service acts for a user |

**Non-anonymous** does not mean publishing support agents' names, emails, or IPs to every user and every log viewer. Internal `actorId`s or reference codes can be used, provided the system has an **access-controlled mechanism to identify the real actor during investigations**.

### Accountability Does Not Automatically Guarantee Real-World Identity

An audit record tying `actorId=support-minh` to a trusted session/token supports accountability. Yet if the organization allows shared credentials, an account is compromised, or input identities aren't verified, the record **cannot prove on its own which real human clicked the button**. Strong authentication, session integrity, device controls, and identity governance are prerequisites.

## 4. Identity Layers That Must Remain Separate

| Field | Role | Where Does It Come From? |
| --- | --- | --- |
| `actorId` | Account/person actually sending the request | Verified session/token |
| `actorTenantPrincipalId` | Actor's capacity in the relevant tenant | Trusted membership/identity store |
| `effectiveAccountId` | Account being impersonated | Server-issued impersonation session |
| `effectiveTenantPrincipalId` | Subject used to evaluate target's data permissions | Verified principal mapping |
| `impersonationSessionId` | Specific support session, with approval source | Impersonation session store |
| `initiatorId` | Person initiating a job/workflow | Canonical request or job with provenance |
| `executorServiceId` | Workload running the task later | mTLS/workload identity |
| `delegationId` | Proof of granted authority (if any) | Delegation service/source of truth |
| `tenantId` | Verified effective tenant | Trusted tenant resolution |
| `requestId` / `traceId` | Links tracing steps | Server/gateway generated and protected per contract |

One workflow can involve **three distinct roles**: Minh as actor/initiator, Lan as effective principal, `export-worker` as executor. None of the three may overwrite each other into a single `userId` field.

### Never Infer Actor from Effective Principal

If the backend only provides a `getCurrentUser()` helper returning Lan during impersonation, a code path might use Lan for both authorization and auditing. Expose explicit APIs instead:

```ts
const actor = context.authenticatedActor;
const effective = context.effectivePrincipal;
const impersonation = context.impersonationSession;
```

These interfaces are illustrative; the goal is **preventing any layer from guessing what "current user" means**.

## 5. Why `actorId` Must Never Be Overwritten with the Target User

When a support agent operates:

- **Wrong audit:** logs "Lan updated" even though Minh did it.
- **Broken maker–checker:** Minh creates a request via impersonation then self-approves under his real role, while maker history is attributed to Lan.
- **Wrong notification:** user/organization receives "You performed a transaction" when support acted.
- **Broken investigation:** unable to tell who read a confidential document during an incident.
- **Broken revocation:** support session is revoked, yet a queued job stored only `userId=Lan` and keeps running.
- **Misattributed liability:** cannot distinguish customer behavior from internal staff actions.
- **Broken tenant controls:** service uses support's global role, or target's rights, outside approved session scope.
- **Broken compliance:** cannot prove who approved, who made a change, or who acted under break-glass.

Adding a single "Support login" line at session start cannot fully fix this. You must **bind the actor to every request/action/side effect**, or at least maintain an unbroken provenance chain from the session to every event.

## 6. Evidence Chain from Authentication to Action

```mermaid
flowchart TD
    A["Minh logs in with real identity"] --> B["Authentication verifies session + MFA"]
    B --> C["Check impersonation:begin permission"]
    C --> D["Approve purpose, target, tenant, scope, TTL"]
    D --> E["Create session imp-238, store actor + target"]
    E --> F["API request carries trusted session reference"]
    F --> G["PEP: action on object + impersonation guard"]
    G --> H{"Valid PERMIT?"}
    H -- "No" --> I["DENY + audit actor/target"]
    H -- "Yes" --> J["Enforce within scope"]
    J --> K["Audit: real actor + effective principal + imp-238"]
```

Steps **may be combined** in a specific architecture, yet none of these boundaries may be dropped:

1. Real actor is authenticated.
2. Real actor has permission to initiate impersonation.
3. Target/tenant/scope and session are verified.
4. Every action inside the session is authorized on **both sides**.
5. Side effects and audits preserve provenance rather than masquerading as the target.

### Separate Decision from Enforcement

A PDP may return `PERMIT` while the DB update fails or finds no rows. Audits must distinguish **authorization decision** from **actual operation outcome**. Conversely, if PDP returns `DENY` yet a job still gets enqueued, the system still has an enforcement bug even though the log says Deny.

## 7. Not All Impersonation May Act on the Target's Behalf

Some products support **read-only view-as** to assist diagnosis. Others offer **act-as** mode with restricted actions. Do not use a single `impersonating=true` flag for both.

| Mode | Meaning | Minimum Policy |
| --- | --- | --- |
| **View-as / read-only** | View target's accessible experience/data | Actor allowed to view; no data modifications |
| **Act-as limited** | Execute an approved action set under target | Action allowlist, object/tenant scope, and audit |
| **Support break-glass** | Override certain normal limits during incidents | Step-up/approval, TTL, monitoring, review |
| **Delegated action** | Exercise valid delegated authority | Specific grant, expiry, provenance, SoD |
| **Account owner switching** | User switches context to an identity they control | Exact authentication/tenant principal, no spoofed actor |

**Two-sided bounds:** an impersonated action may require:

```text
PERMIT =
  ActorAuthenticated
  AND ActorCanImpersonate(Target, Tenant, Purpose)
  AND ImpersonationSessionActive
  AND ActionAllowedByImpersonationScope
  AND TargetWouldBeAllowed(Action, Resource)
  AND TenantAndObjectPoliciesSatisfied
  AND ContextAndSoDPoliciesSatisfied
  AND RequiredObligationsSatisfied
```

This is a **safe sample policy based on intersection without privilege escalation**. If a product has a support mode **not grounded in target permissions** (e.g., security incident actions), define an explicit privileged operation with its own policy and audit; never silently append `OR support_is_admin` to the condition above.

## 8. Dedicated Actions to Start, Use, and End Impersonation

| Action | Meaning | Control Surface |
| --- | --- | --- |
| `impersonation:begin` | Start impersonation session | Actor role, target, tenant, reason, approval |
| `impersonation:view` | Use view-as mode | Read-only allowlist, field/tenant constraints |
| `impersonation:act` | Execute permitted action in session | Object/action and approved scope |
| `impersonation:end` | End one's own session | Actor/session identity and revocation |
| `impersonation:terminate_any` | Security/admin ends another's session | Special privilege, audit |
| `impersonation:inspect` | View history/sessions | Need-to-know, privacy safeguards |
| `impersonation:approve` | Approve sensitive request | SoD, independent of requester |

Action names are **design suggestions**, not a single standard. `support:read_ticket` does not grant `impersonation:begin`; nor does `impersonation:begin` grant the target's `payment:approve` or `role:assign`.

### Session Scope

```json
{
  "impersonationSessionId": "imp-238",
  "actorId": "support-minh",
  "effectiveAccountId": "customer-lan",
  "tenantId": "tenant-A",
  "mode": "VIEW_AS",
  "allowedActions": ["document:read", "profile:read"],
  "purposeTicket": "TICKET-704",
  "requiresStepUp": true,
  "state": "ACTIVE"
}
```

This is an illustrative structure and **does not include all production fields** such as expiry/approval/grant revision. The record must live in a trusted source; never let clients pick `actorId` or widen `allowedActions`.

## 9. Tenant Principal and Object-Level Permissions Still Matter

Support Minh may hold the `support_agent` role in an operational tenant, while Lan is a user in tenant A. Never automatically grant Minh access to every tenant just for having a generic support role.

```text
Authenticated actor = support-minh
Target identity = customer-lan
Target principal at tenant-A = tp-A-17
Resource = document doc-A-42, tenant-A
Support scope = ticket TICKET-704, tenant-A, document:read
```

When reading D42:

1. Authenticate actor/support session.
2. Resolve target identity and Lan's **tenant principal** in A.
3. Verify Minh is allowed to impersonate Lan **in A** with exact scope.
4. Load D42 scoped to tenant A from resource DB.
5. Check object read permission per role/ACL/ReBAC/ABAC and verified context.
6. Apply field projection/obligations, auditing both actor Minh and target Lan.

A route `/tenants/B/documents/doc-B-9` must not reuse A's `imp-238`, even if Lan also has an account in B. Supporting B requires a separate session/authorization scope per policy.

### Same Tenant Is Not Enough

If Lan is a member of A yet lacks permission to view Hoa's private D43, `view-as Lan` must not magically turn into permission to read D43. Never treat impersonation as a shortcut around **object-level authorization**.

## 10. Never Impersonate to Self-Grant Permissions

A support agent may be allowed to view, yet must never use a simulated session to:

- Grant themselves the `tenant_admin` role.
- Add themselves to the target's security groups.
- Change the target's MFA/password/recovery settings.
- Create long-lived API tokens under the target's name and use them outside the support session.
- Approve access requests or delete audit logs they created.
- Turn off policies, overwrite ownership, or change a resource's tenant.
- Approve a transaction they created in another session.

These behaviors must be **denied by default** or routed to dedicated privileged workflows, depending on business rules. If a product allows certain admin actions on a user's behalf, enforce action allowlists, SoD/approval, step-up, object scope, time limits, and auditing.

### Can Permissions Come from Both Sides?

One bug is **taking the union of support admin and target user permissions**:

```text
EffectivePermissions =
  Permissions(support-minh) UNION Permissions(customer-lan)
```

Without explicit policy, this union can grant Minh capabilities that **neither the actor alone nor the target alone is permitted to perform in the approved session**. In a standard view-as model, effective permissions should be the **intersection of mandatory conditions** (impersonation session scope + target's object permissions + restrictions), not an uncontrolled union.

## 11. UI Must Indicate Active Impersonation

Non-anonymity also connects to operational UX: support staff must know **they are inside an impersonation session**, never mistaking it for their primary account.

UI suggestions:

- Prominent banner: "Viewing under Lan's context (tenant A) — support session TICKET-704".
- Mode indicator (`VIEW_AS` or `ACT_AS`) and permitted action scope.
- Clear **End impersonation session** button; never buried in hard-to-find menus.
- Show session expiration / prompt recheck after switching tenants or leaving pages.
- Distinguish real actor and target on admin screens, avoiding "You are logged in as Lan".
- For permitted sensitive actions, add extra confirmation or show "This action is performed by support staff".

**The UI banner is not security enforcement.** If a client alters CSS, hides the banner, or calls APIs directly, the server PEP must still block out-of-scope actions.

### Should the Impersonated User Be Notified?

Depending on policy, sensitivity, and applicable rules, notify Lan or the tenant owner about:

- Start/end timestamps of impersonation.
- Participating support staff/team (or privacy-preserving reference ID).
- Ticket purpose and scope.
- Data-modifying actions.

Not every workflow must expose staff personal identities directly to end users; however, **UI restrictions must never justify omitting the actor from audits**. Notifications and logs follow separate policies.

## 12. Tokens: Preserve Provenance, Never Masquerade as the Target's Token

A dangerous implementation issues a JWT with `sub=customer-lan` and Lan's roles, **with no field proving Minh is the actor**, so every service treats the request as Lan acting directly.

An internal claim model can include:

```json
{
  "iss": "trusted-issuer",
  "aud": "document-api",
  "sub": "support-minh",
  "tenant_id": "tenant-A",
  "impersonation_session_id": "imp-238",
  "effective_subject": "customer-lan",
  "iat": 1795863600,
  "exp": 1795864500
}
```

**The example is an illustrative payload**, not a mandatory claim standard. OAuth/OIDC systems may use token exchange, actor claims, or delegation contexts per the chosen profile; follow the implementation's exact issuer, audience, signature, expiry, scope, and revocation contracts.

Critical points:

1. Minh's credentials authenticate **Minh**.
2. Server-issued token/context binds session imp-238 to Lan, tenant A, mode, scope, and expiry.
3. Any service needing the real actor must never see only `sub=Lan`.
4. Never let clients self-sign/attach `effective_subject` or `impersonation_session_id`.
5. Server verifies session imp-238 is **still active** per freshness/revocation contracts, not merely unexpired token timestamps.
6. Actions disallowed for impersonation must deny even if Lan holds corresponding permissions.

### Token Exchange and Audience

When service A calls service B, forwarded tokens/delegations must target the **exact audience**, never reusing one omnipotent support token across all backends. Each hop must preserve actor, target, tenant, session reference, and checked scope with integrity protection.

## 13. Impersonation Session States and Expiration

A session may have:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED
    REQUESTED --> DENIED
    APPROVED --> ACTIVE
    ACTIVE --> ENDED
    ACTIVE --> REVOKED
    ACTIVE --> EXPIRED
    APPROVED --> EXPIRED
    DENIED --> [*]
    ENDED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

This is an illustrative state machine. Low-risk view-as may auto-approve or act-as may require a reviewer; rules vary by policy.

### Session Invariants

- Actor, target, tenant, scope, and reason are **bound** when the session is issued.
- Sessions cannot change target/tenant by editing request fields; switching requires a separate authorization transition.
- Expired/revoked sessions cannot authorize new actions via old tokens or caches.
- `ENDED` sessions cannot be resumed via refresh/replay tokens.
- Elevating mode `VIEW_AS → ACT_AS` is a **privilege expansion** requiring policy/approval/step-up, not a field edit.
- If a support actor is disabled or loses `impersonation:begin/act`, dependent sessions must be handled per the revocation contract.

### Session IDs Are Sensitive Data

`imp-238` links actor/target and acts as a lookup key. Never treat a guessable ID **like a bearer credential**, never broadcast IDs in public logs, and always verify caller binding on use.

## 14. Step-Up Authentication, Tickets, and Approvals

Not every support agent may impersonate every customer. Policy may require:

| Condition | Purpose |
| --- | --- |
| `support_agent` role in approved group | Restricts who may request |
| Ticket tied to target/tenant | Establishes business justification |
| Recent MFA/step-up | Mitigates hijacked sessions |
| Customer consent or internal approval | Protects privacy/privileges per policy |
| Short TTL | Caps risk window |
| Action/object allowlist | Prevents overly broad permissions |
| Separation of duties | Prevents self-approving sensitive impersonation requests |
| Just-in-time grants | Avoids standing unbounded act-as rights |
| Audit and monitoring | Detects abuse and aids investigation |

### Never Use Ticket ID Alone as Proof of Authority

A client can send `ticketId=TICKET-704`, yet the server must verify the real ticket, whether the actor is assigned that case, whether tenant/target match, whether the ticket is still active, and what approvals policy mandates. A ticket string alone cannot grant impersonation.

## 15. SQL Model Storing Actor and Target Separately

A condensed PostgreSQL schema:

```sql
CREATE TABLE accounts (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'DISABLED')
    )
);

CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    account_id UUID NOT NULL REFERENCES accounts(id),
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    PRIMARY KEY (tenant_id, principal_id),
    UNIQUE (tenant_id, account_id)
);

CREATE TABLE impersonation_sessions (
    id UUID PRIMARY KEY,
    actor_account_id UUID NOT NULL REFERENCES accounts(id),
    target_account_id UUID NOT NULL REFERENCES accounts(id),
    tenant_id UUID NOT NULL,
    effective_principal_id UUID NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('VIEW_AS', 'ACT_AS')),
    status TEXT NOT NULL CHECK (
      status IN ('REQUESTED', 'APPROVED', 'ACTIVE',
                 'DENIED', 'ENDED', 'REVOKED', 'EXPIRED')
    ),
    purpose_ticket_id TEXT NOT NULL,
    scope_policy_id TEXT NOT NULL,
    scope_version BIGINT NOT NULL DEFAULT 1,
    session_version BIGINT NOT NULL DEFAULT 1,
    started_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    approved_by_account_id UUID REFERENCES accounts(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, effective_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    CHECK (actor_account_id <> target_account_id),
    CHECK (expires_at > created_at)
);

CREATE TABLE impersonation_events (
    id UUID PRIMARY KEY,
    impersonation_session_id UUID NOT NULL
      REFERENCES impersonation_sessions(id),
    event_type TEXT NOT NULL,
    actor_account_id UUID NOT NULL REFERENCES accounts(id),
    effective_account_id UUID NOT NULL REFERENCES accounts(id),
    tenant_id UUID NOT NULL,
    action_code TEXT NOT NULL,
    resource_type TEXT,
    resource_id UUID,
    request_id TEXT NOT NULL,
    authorization_effect TEXT NOT NULL,
    enforcement_outcome TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

**This is a teaching schema, not a complete production design.** It omits full tenant registries, approval evidence, field-level scopes, risk/MFA, policy revisions, actor tenant memberships, audit immutability, retention, and anti-replay keys. Fields `actor_account_id` and `target_account_id` store **two distinct identities**; `effective_principal_id` links to the exact tenant. A support actor may belong to a **different operational organization** than the target's tenant, so do not force the actor to share a `tenant_principal` with the target if external support is authorized by policy; instead verify the actor's scope/role via dedicated policy.

### Why Not Just `impersonated_user_id`?

If a session records only the target, post-incident teams must guess the actor from web server logs or IP addresses—both of which may be missing, rotated, or unreliable. Storing `actor_account_id`, `effective_account_id`, `tenant_id`, `impersonation_session_id`, and version keeps provenance traceable across services.

### Never Trust Client-Constructed Audit Events

A database may have an `actor_account_id` column, yet if an API lets clients supply that value, it can still be spoofed. Only authenticated services may emit events from **verified context**; DB roles writing audits should be restricted, update/delete paths constrained, and audit read permissions separated from normal privileges.

## 16. Storing the Acting Principal on Data Mutations

A document edited by Minh under Lan's context must show:

```text
document.last_modified_by_actor = support-minh
document.last_modified_effective_principal = customer-tp-A-17
document.last_impersonation_session_id = imp-238
document.last_change_source = SUPPORT_IMPERSONATION
```

Avoid recording only:

```text
document.updated_by = customer-lan
```

as that attributes a support-initiated edit to the customer. Depending on schema, you may keep an existing `updated_by` meaning "effective subject", while adding columns/events separating **physical actor** and **effective subject**, plus renaming fields or API docs to prevent misinterpretation.

### Conditional SQL Update Example

```sql
UPDATE documents
SET title = :validated_title,
    last_modified_actor_id = :verified_actor_account_id,
    last_modified_effective_principal_id =
      :verified_effective_tenant_principal_id,
    last_impersonation_session_id = :impersonation_session_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :expected_version
  AND state = 'DRAFT'
RETURNING id, version;
```

**Note:** the query checks only tenant, version, and state; it **does not** authenticate the actor, check impersonation permissions, verify target permissions on the document, or fulfill audit obligations. Those conditions must be verified and guarded at commit by the PEP/domain service; never treat `UPDATE ... RETURNING` as a complete authorization policy.

### History Over Simple Overwrites

`last_modified_*` columns show only the latest edit; earlier edits get overwritten. For sensitive actions, emit **append-only history events** via transaction/outbox:

```text
DocumentChanged {
  documentId,
  oldVersion,
  newVersion,
  actorId: support-minh,
  effectivePrincipalId: customer-tp-A-17,
  impersonationSessionId: imp-238,
  fieldChangeSummary,
  occurredAt
}
```

Do not store before/after values of secret fields in events unless necessary; minimal metadata and reference codes can suffice for tracing.

## 17. TypeScript: Separate Actor and Effective Contexts

A design should distinguish `NormalAccessContext` and `ImpersonatedAccessContext` with trusted types and constructors:

```ts
type VerifiedActor = Readonly<{
  accountId: string;
  sessionId: string;
  identityIssuer: string;
  authenticationStrength: "password" | "mfa";
}>;

type TenantPrincipal = Readonly<{
  accountId: string;
  principalId: string;
  tenantId: string;
  status: "ACTIVE";
}>;

type NormalAccessContext = Readonly<{
  kind: "NORMAL";
  actor: VerifiedActor;
  effective: TenantPrincipal;
  tenantId: string;
}>;

type ImpersonatedAccessContext = Readonly<{
  kind: "IMPERSONATED";
  actor: VerifiedActor;
  effective: TenantPrincipal;
  tenantId: string;
  impersonationSessionId: string;
  impersonationMode: "VIEW_AS" | "ACT_AS";
  approvedScopeVersion: number;
  purposeTicketId: string;
}>;

type AccessContext = NormalAccessContext | ImpersonatedAccessContext;

function auditIdentity(ctx: AccessContext) {
  return {
    actorAccountId: ctx.actor.accountId,
    effectiveAccountId: ctx.effective.accountId,
    effectiveTenantPrincipalId: ctx.effective.principalId,
    tenantId: ctx.tenantId,
    impersonationSessionId:
      ctx.kind === "IMPERSONATED" ? ctx.impersonationSessionId : null
  };
}
```

**Data types are not security proof.** TypeScript only reduces coding mistakes; callers can send JSON matching an interface. Contexts must be constructed exclusively server-side by authentication + tenant resolver + impersonation session verifier, then passed to repositories/PDP; never deserialize a request body directly into `ImpersonatedAccessContext`.

### Never Automatically Swap `actor` When Impersonating

Wrong:

```ts
// WRONG: real actor vanishes.
req.user = targetUser;
await documentService.update(req.user.id, input);
```

Right in principle:

```ts
const ctx = await authorizationContextResolver.resolve(req);
await documentService.update({
  context: ctx,
  resourceId: parseDocumentId(req.params.documentId),
  input: validateDocumentUpdate(req.body)
});
```

`documentService.update` must evaluate **action, resource, effective principal, actor, and impersonation session** rather than just taking an ID.

## 18. TypeScript: Building Impersonation Sessions Server-Side

Example session-start workflow:

```ts
async function beginImpersonation(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const input = validateBeginImpersonation(req.body);
  const tenantId = parseTenantId(input.tenantId);

  const target = await identities.resolveTargetTenantPrincipal({
    tenantId,
    targetAccountId: input.targetAccountId
  });
  if (!target || target.status !== "ACTIVE") {
    throw new NotFoundError();
  }

  const ticket = await supportTickets.loadVerified({
    id: input.ticketId,
    actorAccountId: actor.accountId,
    targetAccountId: target.accountId,
    tenantId
  });
  if (!ticket) throw new ForbiddenError();

  const decision = parseValidatedDecision(await pdp.evaluate({
    subject: { actorAccountId: actor.accountId },
    action: "impersonation:begin",
    resource: {
      type: "tenant_principal",
      accountId: target.accountId,
      principalId: target.principalId,
      tenantId
    },
    context: {
      ticketId: ticket.id,
      proposedMode: input.mode,
      proposedScope: input.allowedActions,
      authenticationStrength: actor.authenticationStrength
    }
  }));

  if (decision.effect !== "PERMIT") throw new ForbiddenError();
  await obligations.enforceBeforeStart(decision.obligations);

  const created = await impersonationSessions.createAuthorized({
    actorAccountId: actor.accountId,
    targetAccountId: target.accountId,
    targetTenantPrincipalId: target.principalId,
    tenantId,
    mode: input.mode,
    requestedAllowedActions: input.allowedActions,
    policyDecision: decision,
    ticketId: ticket.id
  });

  return res.status(201).json({
    sessionId: created.id,
    mode: created.mode,
    expiresAt: created.expiresAt
  });
}
```

These interfaces are **pseudocode**. `createAuthorized` must **constrain scope within policy**, verify actor approval/state/MFA, and record session + audit/outbox per contract. If the caller requests `allowedActions` broader than policy allows, reject or narrow explicitly per product rules—never silently grant broader permissions.

### Check Permissions at Every Use, Not Only at Begin

Having an `ACTIVE` session does not make every action valid. Every handler must verify:

- The current actor matches the actor bound to the session (unless a dedicated transfer workflow applies).
- Session/target/tenant/mode/scope remain valid and unrevoked.
- Actor still holds role/entitlement to use impersonation per freshness contract.
- Resource belongs to the exact tenant and target has permissions per policy.
- Action is not forbidden (self-grant, credential changes, dangerous approvals).
- Context carries proper provenance and version; missing required data fails closed.

## 19. TypeScript: Read-Only PEP Inside an Impersonation Session

A document-reading endpoint can use:

```ts
async function readDocumentAsTarget(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const sessionId = parseImpersonationSessionId(
    req.headers["x-impersonation-session"]
  );
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Session reference is not authority: must verify actor binding.
  const session = await impersonationVerifier.requireCurrent({
    sessionId,
    actorAccountId: actor.accountId,
    tenantId,
    requestedAction: "document:read"
  });

  const target = await principals.findActive({
    accountId: session.targetAccountId,
    tenantId,
    principalId: session.targetTenantPrincipalId
  });
  if (!target) throw new ForbiddenError();

  const doc = await documents.findOne({ tenantId, documentId });
  if (!doc) throw new NotFoundError();

  const raw: unknown = await pdp.evaluate({
    subject: {
      actorAccountId: actor.accountId,
      effectiveAccountId: target.accountId,
      effectiveTenantPrincipalId: target.principalId,
      tenantId
    },
    action: "document:read",
    resource: {
      type: "document",
      id: doc.id,
      tenantId: doc.tenantId,
      ownerPrincipalId: doc.ownerPrincipalId,
      classification: doc.classification,
      state: doc.state
    },
    context: {
      impersonationSessionId: session.id,
      impersonationMode: session.mode,
      approvedScopeVersion: session.scopeVersion,
      requestId: req.id
    }
  });
  const decision = parseValidatedDecision(raw);
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const result = await documents.readAuthorizedProjection({
    tenantId,
    documentId,
    effectivePrincipalId: target.principalId,
    impersonationScopeVersion: session.scopeVersion,
    obligations: decision.obligations
  });

  await audit.appendImpersonationAccess({
    actorAccountId: actor.accountId,
    effectiveAccountId: target.accountId,
    impersonationSessionId: session.id,
    tenantId,
    action: "document:read",
    resourceId: doc.id,
    decision: "PERMIT",
    outcome: "DATA_RETURNED"
  });
  return res.status(200).json(result);
}
```

**Educational structure only**, not production-ready code. `readAuthorizedProjection` must enforce field-level policy and check required freshness; mandatory auditing may need guarantees **before releasing data** (durable write/outbox) rather than merely awaiting an optional logger. If the session is revoked between PDP check and data release, enforce a recheck/fence per contract. `pdp.evaluate` errors/timeouts/malformed responses must yield non-Permit, never falling back to untrusted cached data.

### Never Use an All-Powerful Support Role to Bypass Target Data Restrictions

Even if Minh holds `support_supervisor`, that role may permit **starting view-as** without granting access to `RESTRICTED` data outside the approved scope. Final policy must evaluate **actor authorization + effective principal/object policy + support scope + context obligations**.

## 20. Writing Data in `ACT_AS` Mode: Verify at Commit

An `ACT_AS` session might allow updating `profile:edit_preferences` or editing a ticket, yet must never allow altering arbitrary fields.

```ts
async function updateDocumentUnderImpersonation(
  ctx: ImpersonatedAccessContext,
  documentId: string,
  input: EditableDocumentFields
) {
  if (ctx.impersonationMode !== "ACT_AS") {
    throw new ForbiddenError();
  }

  const doc = await documents.findOne({
    tenantId: ctx.tenantId,
    documentId
  });
  if (!doc) throw new NotFoundError();

  const decision = await authorization.evaluateImpersonatedAction({
    context: ctx,
    action: "document:update",
    resource: doc
  });
  if (!isValidatedPermit(decision)) throw new ForbiddenError();

  // Only domain interface may commit after revalidation/fencing.
  return documents.updateIfStillAuthorized({
    tenantId: ctx.tenantId,
    documentId,
    expectedDocumentVersion: doc.version,
    actorAccountId: ctx.actor.accountId,
    effectivePrincipalId: ctx.effective.principalId,
    impersonationSessionId: ctx.impersonationSessionId,
    expectedSessionScopeVersion: ctx.approvedScopeVersion,
    fields: input,
    obligations: decision.obligations
  });
}
```

**Crucial point:** passing `expectedSessionScopeVersion` **is insufficient** if the repository fails to compare the current session version and policy at commit time. When sessions and documents live in separate stores, apply an appropriate consistency protocol (rechecks, version fencing, transaction coordination, or an in-flight request contract).

### When a Session Ends Mid-Request

```text
t1: Minh opens imp-238, gets Permit to edit D42.
t2: Security admin terminates imp-238.
t3: Minh's old request proceeds to write D42.
```

If the contract forbids writes after termination commits, prevent `t3` via fencing or commit-time revalidation. Checking only at the start of the request **is insufficient**. Never assume an in-flight request is allowed to run indefinitely.

## 21. Authorization Must Not Be Confused with the Impersonated User's Rights

For `payment:approve`, evaluate independent questions:

1. Does target Lan hold the approver role/action permission?
2. Is Minh allowed to perform **impersonation:act** on Lan in this tenant?
3. Does session imp-238 permit `payment:approve`, or only `VIEW_AS`?
4. Was Minh the **maker/submitter** of the payment?
5. Was Lan the maker/submitter?
6. Does the action require special MFA/approval?
7. Is the payment `SUBMITTED`, and do amount and classification pass policy?
8. Is there an explicit deny or organizational rule forbidding payment approval via impersonation?

For many products, the conservative choice is **completely forbidding `payment:approve` during impersonation**; if business truly needs it, require dedicated security review, SoD, and auditing.

### Maker–Checker Rules Must Evaluate the Real Actor

If Minh creates a payment under his real identity and impersonates Lan to approve it himself, comparing:

```text
payment.created_by = support-minh
approval.effective_principal = customer-lan
```

misses self-approval if checking only `effective_principal != created_by`. Compare the **real actor** against creator/submitter, alongside rules on effective subject or transaction history when policy requires:

```text
CanApproveViaImpersonation =
  basePermissionAndObjectPolicy
  AND actionExplicitlyAllowedInImpersonation
  AND actorAccountId != payment.createdByActorId
  AND actorAccountId != payment.submittedByActorId
  AND otherSeparationOfDutiesConstraints
```

This is an **illustrative policy**, not claiming all creation/approval combinations must be identically banned; define historical actors per business needs as well as handling delegations/aliases/shared accounts.

## 22. Distinguishing Business Attribution, Technical Attribution, and Consent

An accounting table might hold:

```text
requestedFor = customer-lan
submittedBy = support-minh
effectiveAccount = customer-lan
approvedBy = independent-checker
impersonationSession = imp-238
```

`requestedFor` describes the beneficiary or supported person. `submittedBy` states who actually operated. Never use `requestedFor` as proof that **Lan personally consented** to the transaction.

### Never Fabricate Consent

If business rules require the customer to click "I agree", support impersonation must not create a `consented_by=Lan` record merely because the request ran in Lan's effective context. Emit a distinct event instead:

```text
ConsentRecordedBySupport {
  supportActorId,
  targetAccountId,
  consentEvidenceReference,
  approvedExceptionPolicy,
  sessionId
}
```

and treat it as equivalent to user consent only if policy/process genuinely allows it with proper evidence and legal review. **Impersonation does not produce a real-world personal attestation from the target.**

## 23. Queues and Workers: Never Let Executors Hide the Real Actor

An export command triggered by Minh in imp-238 may spawn a deferred job:

```json
{
  "jobType": "DOCUMENT_EXPORT",
  "jobId": "job-912",
  "tenantId": "tenant-A",
  "resourceId": "doc-A-42",
  "initiatorActorId": "support-minh",
  "effectiveAccountId": "customer-lan",
  "effectiveTenantPrincipalId": "customer-tp-A-17",
  "impersonationSessionId": "imp-238",
  "requestedAction": "document:export",
  "policyVersion": "impersonation-v7"
}
```

**This is an illustrative message**, not self-verifying proof. The backend emits jobs only from authenticated, authorized paths; workers must verify the producer/canonical job, executor workload identity, tenant, and session status.

### Three Identities in Workers

```text
Executor = export-worker-service
Initiator/actor = support-minh
Effective subject = customer-lan
```

Never record `created_by=export-worker` losing the actor, nor `created_by=customer-lan` faking Lan's action. Store both executor for technical debugging and initiator for accountability.

### Jobs Running After Impersonation Ends

If imp-238 terminates before the worker executes, the contract must specify whether the job proceeds or cancels. For sensitive exports, recheck **initiator rights, target scope, impersonation session, and object/field policies at processing/artifact-release time**. A queued job is not a permanent license.

### Confused Deputy

If a worker holds elevated DB credentials and trusts `initiatorActorId=admin` in a payload, attackers can abuse the worker to export other tenants' data. Verify producer, job owner, audience, tenant scope, and re-authorize; **executor privileges must never replace initiator permissions**.

## 24. Rego: Enforcing Provenance During Act-As

An illustrative **Rego v1** policy blocking act-as whenever actor/session/target cannot be proved accurately:

```rego
package impersonation.guard

import rego.v1

default allow := false

actor_verified if {
  input.subject.actor_authenticated == true
  is_string(input.subject.actor_account_id)
  input.subject.actor_account_id != ""
}

target_verified if {
  input.subject.target_principal_active == true
  is_string(input.subject.effective_principal_id)
  input.subject.effective_principal_id != ""
  input.subject.actor_account_id != input.subject.effective_account_id
}

session_allowed if {
  input.context.impersonation_session_verified == true
  input.context.session_status == "ACTIVE"
  input.context.mode == "VIEW_AS"
  input.context.session_actor_id == input.subject.actor_account_id
  input.context.session_target_principal_id ==
    input.subject.effective_principal_id
  input.context.session_tenant_id == input.resource.tenant_id
  input.context.now_epoch < input.context.session_expires_epoch
}

read_scope if {
  input.action == "document:read"
  input.context.scope_allows_document_read == true
  input.context.target_can_read_object == true
}

allow if {
  actor_verified
  target_verified
  session_allowed
  read_scope
  input.subject.effective_tenant_id == input.resource.tenant_id
  input.context.audit_obligation_supported == true
}
```

This is a **demo policy**, not a complete production design. Flags like `actor_authenticated`, `impersonation_session_verified`, `target_can_read_object`, `audit_obligation_supported`, and `scope_allows_document_read` are safe only when supplied by a **verified PEP/PIP**, never client bodies/headers. In practice, checks can live inside the PDP rather than passing Booleans; validate schemas, errors, missing values, timestamps, classifications, and deny rules.

### Why Emit Audit Events Outside Policy?

`allow=true` does not automatically write an audit log. The PEP/domain service must ensure events carry **real actor, target, and session ID**, plus action/resource/decision/outcome. If auditing is a mandatory obligation, **do not execute** if that obligation cannot be met per contract. For writes, use transactions/outboxes; for reads, ensure durable auditing before exposing data when policy requires.

## 25. Audit Trail: Never Erase the Actor from History

An audit event can be structured as:

```json
{
  "eventType": "impersonated_action_evaluated",
  "requestId": "req-712",
  "traceId": "trace-904",
  "tenantId": "tenant-A",
  "authenticatedActorId": "support-minh",
  "actorSessionId": "auth-session-support-15",
  "effectiveAccountId": "customer-lan",
  "effectiveTenantPrincipalId": "customer-tp-A-17",
  "impersonationSessionId": "imp-238",
  "impersonationMode": "ACT_AS",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "policyVersion": "impersonation-v7",
  "resourceVersionBefore": 13,
  "resourceVersionAfter": 14,
  "decision": "PERMIT",
  "enforcementOutcome": "COMMITTED"
}
```

**Suggested format**, not a mandatory standard. Data must come from sources of truth or authenticated contexts. Fields:

| Field | Why Needed |
| --- | --- |
| `authenticatedActorId` | Knows who actually acted |
| `effectiveAccountId` / `effectiveTenantPrincipalId` | Knows whose permissions/data were evaluated |
| `impersonationSessionId` | Traces back to ticket/approval/TTL/scope |
| `tenantId`, `resourceId`, `action` | Pinpoints exact target object |
| `policyVersion`, `scopeVersion` | Analyzes decisions when policies evolve |
| `decision` | Whether PDP/PEP permitted or denied |
| `enforcementOutcome` | Whether the operation truly committed/released data |
| `requestId` / `traceId` | Links gateway, API, PDP, DB, and workers |

### Minimum Events to Record

- Impersonation **requested**: actor, target, tenant, proposed purpose/scope.
- Impersonation **approved/denied**: decision-maker, policy, approval evidence.
- Session started: actor/target, TTL, scope, session revision.
- Every sensitive action: request, object, decision, enforcement.
- Sensitive read operations per product audit requirements.
- Scope/mode changes, step-up, or role changes mid-session.
- Session ended, revoked, expired, or security-terminated.
- Export jobs, file downloads, notifications spawned from impersonation.
- Fail-closed errors, forged tokens, session mismatches, cross-tenant attempts.

**Never log only "Minh started impersonating Lan at 09:00"** and skip subsequent activity; if Lan/the tenant disputes a specific modification, you must be able to trace the exact request/action/side effect and real actor.

## 26. Preventing Audit Tampering and Protecting Privacy

Non-anonymity does not mean "letting everyone read support-identifying logs". Two parallel goals:

1. **Traceability and accountability:** authorized investigators can trace real actor, session, target, action, and outcome.
2. **Privacy and least privilege:** unrelated users cannot list all staff/customers, IPs, tickets, support histories, or sensitive data.

### Anti-Tampering Measures

- Write audits to an **append-only service or store** with constrained write privileges.
- Never allow support actors themselves or regular APIs to delete/modify events.
- Separate `audit:read`, `audit:export`, and `audit:admin` roles, enforcing SoD on sensitive operations.
- Emit change events via **transactional outboxes** when side effects and audits must stay synchronized.
- Use immutable/WORM retention or integrity protection/hash chaining commensurate with risk; remember hashes alone cannot stop an actor able to rewrite the entire chain and keys.
- Design checkpoints, gap/lost-event monitoring, encryption key access controls, and backup integrity.
- Protect timestamps/source clocks, request/trace correlation, ingestion failures, and policy versions.

**Never claim "audits are strictly unmodifiable"** merely because the application DB role lacks `UPDATE`. DB admins, backup restores, pipelines, and log collectors are in the threat model; enforce separation of duties and monitoring.

### Avoid Over-Logging Data

Do not log:

- Raw access tokens, refresh tokens, cookies, API keys, or MFA secrets.
- Full document/PII contents merely to prove `document:read`.
- Passwords/recovery codes or session bearer credentials.
- Unrelated ticket text or unnecessary secret role/ACL lists.

Log internal IDs, resource references, reason codes, redacted summaries, policy versions, and locators to protected data. Retention and lawful deletion/anonymization after mandatory periods must be designed without violating active audit requirements.

### Separate Internal Audits from Customer Notifications

| Channel | Appropriate Contents |
| --- | --- |
| **Security audit** | Real actor ID, target ID, tenant, ticket, action, decision, outcome, version |
| **Support case history** | Who supported, purpose, and operations per business permissions |
| **Customer notification** | Fact that support accessed/modified account, timestamp/appropriate case code |
| **Monitoring metrics** | Aggregate rates/anomalies, avoiding PII in labels |
| **Incident report** | Traces real actor and evidence with access controls |

A customer can receive "Support accessed your account per your request" without seeing every internal audit field; **that visibility limit must never erase the real actor's trail from security audits**.

## 27. Revoking Sessions and Limiting Impersonation Duration

A session can end when:

- Actor selects "End impersonation".
- TTL expires.
- Ticket/approval is closed or revoked.
- Target/tenant is disabled, suspended, or becomes ineligible.
- Actor loses support role or has session/token revoked.
- Security operator terminates due to suspected abuse.
- Session risk increases, step-up lapses, or scope changes.

### Revocation Flow

```text
ACTIVE imp-238, version 7
  -> security terminate (authorized actor)
  -> REVOKED, version 8, revokedAt=...
  -> audit/outbox
  -> invalidate/refresh PDP, caches, workers
  -> new requests cannot use imp-238
```

Never just flip the UI banner to "exited" while tokens carrying session imp-238 remain accepted by APIs. Maintain server-side state or token/revision mechanisms able to detect terminated sessions.

### Concurrent Requests and TOCTOU

```text
t1: Minh executes PATCH D42 via imp-238; PEP Permits.
t2: Security terminates imp-238 and commits REVOKED.
t3: PATCH D42 commits based on t1's Permit.
```

If SLAs forbid commits after t2, enforce **execution-point revalidation**, session revision fencing, or matching transaction protocols. Checking `impersonation.status=ACTIVE` only at request entry cannot guarantee strict revocation. In distributed systems, define ordering/linearization and acceptable propagation lag.

### Never Reuse Session IDs After Revocation

An `ENDED`/`REVOKED` session must never revert to `ACTIVE` with the same authority/version, which could revive old tokens/cached decisions. Starting a new session requires a new ID/version, reason/approval, and audit—never "resuming" via a client flag.

## 28. Caches, Stale Tokens, and Responses Served in Wrong Contexts

Commonly overlooked caches:

```text
Wrong:
  cache["customer-lan:document-list"] = dataReadBySupport
  cache["session:canUpdate"] = true
  cache["impersonating"] = true
```

Implementation-dependent keys must distinguish:

```text
authenticatedActor + effectivePrincipal + effectiveTenant
  + impersonationSessionId + scope/sessionRevision
  + action + concrete resource + resource/ACL version
  + policyVersion + relevantContext
```

Support responses may carry different fields/metadata than normal customer views; **never share caches ignoring actor/mode**.

### The "Return to Real Account" Problem

After Minh ends imp-238, the frontend often retains old tabs, URLs, state, query caches, or downloaded files. Ensure:

1. Cancel impersonation context server-side.
2. Clear/reset target-bound query caches and UI state per contract.
3. Never send new requests carrying the old `impersonationSessionId`.
4. Redirect route/tenant back to the real actor's context if allowed.
5. Discard late-arriving async target responses so they don't render post-exit.
6. Enforce backend authorization even if the frontend forgets cleanup.

Data already viewed by support before revocation cannot be "unseen"; bound scope and restrict unnecessary copying/exporting from the start.

### Session/Token Validity

Tokens carrying valid target claims whose session store entry was revoked must be rejected per SLA. If using self-contained JWTs without introspection, TTL must meet revocation contracts; sensitive actions normally require online state/revision checks. Never use client-supplied `expiresAt` to extend sessions.

## 29. Non-REST Access Paths

| Channel | Vulnerability Pattern | Mitigation |
| --- | --- | --- |
| **GraphQL resolvers** | Top-level checks actor yet nested fields drop identity provenance | Immutable context, field-level PEP, accurate actor audit |
| **gRPC/internal HTTP** | `X-Actor-Id` spoofed, only target preserved | mTLS/audience/delegation proof, propagate verified actor/target |
| **WebSockets** | Checks impersonation at connect, skips commands post-revoke | Re-evaluate or check revision on every action |
| **Background workers** | Job saves effective user yet loses initiator | Canonical job with actor + executor + session |
| **Scheduled jobs** | Uses service credentials for a user who lost access | Service auth + initiator reauthorization |
| **Batch import/update** | Subset of objects outside tenant/mode | Check every item/canonical scope, atomic behavior per contract |
| **Search/RAG** | Target/cross-tenant chunks enter prompt prior to filtering | Authorized retrieval and field projection before exposure |
| **File export/download** | Signed URL remains valid after session ends | Download PEP, TTL, revoke/freshness semantics |
| **Audit UI** | Shows only "what target user did" | Display actor/effective per permissions and purpose |

### Webhooks and External Integrations

When an impersonated action fires a `document.updated` webhook logging `user=Lan`, receivers may misattribute the action. Define event schemas with `performedBy`, `onBehalfOf`/`effectiveSubject`, and source `SUPPORT_IMPERSONATION`, sending only necessary fields to receivers while honoring signatures and privacy contracts.

Not every partner is allowed to see support agent identities; if unshareable, internal events must still trace the actor while webhooks can carry an **opaque support event ID** linking to access-controlled audits.

## 30. Common Vulnerabilities When Impersonation Is Anonymized

| Mistake | Scenario | Prevention |
| --- | --- | --- |
| **Actor overwritten** | `req.user=target` causes all logs to record target | Separate actor/effective in context |
| **Silent impersonation** | Support accesses without audit/session record | Mandatory session + audit trail |
| **Session ID as authority** | Knowing `imp-238` suffices to impersonate Lan | Check actor/session binding, tokens |
| **Header spoofing** | Client sets `X-On-Behalf-Of: Lan` | Trust only authenticated upstream boundaries |
| **Self-declared target** | Body carries `targetId=admin` | Resolve target from server-issued session |
| **Role union** | Merges support admin and Lan permissions | Scope intersection / explicit exceptions |
| **Tenant confusion** | Support session A invokes object B | Tenant+object checks |
| **BOLA/IDOR** | Swaps document ID to read documents Lan cannot access | Object-level PDP/PEP |
| **Function-level bypass** | View-as allowed to invoke `role:assign` | Action allowlist, deny sensitive functions |
| **False consent** | Records `consented_by=Lan` when Minh clicked | Separate consent evidence and actor |
| **SoD bypass** | Minh creates then impersonates Lan to self-approve | SoD on real actor/history |
| **Mass assignment** | Patches owner/MFA/API key in support mode | Field allowlists, dedicated actions |
| **Token without provenance** | JWT `sub=Lan` omits actor | Token exchange / actor binding per contract |
| **Worker confused deputy** | Worker uses system privileges, audits under Lan | Separate service + initiator + target |
| **Audit tampering** | Support has permission to delete own logs | Append-only, role separation, monitoring |
| **Stale impersonation cache** | Session revoked yet Permit stays cached | Versions/rechecks/invalidation |
| **Late async response** | Exits mode yet UI displays Lan's data | Clear state, server auth |
| **Export leak** | Download link for Lan's file never expires | Signed URL policies, download PEP |
| **Audit metadata leakage** | Regular user reads support agent IP/ticket | Least-privilege log visibility |
| **Missing decision/outcome** | Logs Permit despite DB rollback, or vice versa | Separate decision from enforcement |
| **Service-to-service context loss** | Service B sees target only, drops actor | Signed/bound context, end-to-end trace |
| **Policy fallback allow** | Impersonation store timeout still grants access | Fail closed |
| **Admin bypass** | `if support_admin allowEverything` | Action/tenant/object-specific policies |
| **Credential replay** | Old token works after session END | Expiry/revocation/version |

## 31. Security Test Matrix for "Non-Anonymous Impersonation"

### Test Data and Policy

- Minh: `support-minh`, MFA-authenticated, holds `support_agent` in ops system.
- Lan: `customer-lan`, tenant principal `tp-A-17` in tenant A; holds `document:read` on `doc-A-42` only, lacks access to `doc-A-secret`.
- Hoa: `customer-hoa`, tenant A; owns private document `doc-A-secret`.
- Tenant B has `doc-B-9` and other accounts; local document IDs may collide with A.
- `imp-238`: actor Minh, target Lan, tenant A, `VIEW_AS`, scope `document:read`, valid ticket, short TTL.
- `imp-239`: an `ACT_AS` session approved for `profile:edit_preferences`, disallowing `role:assign` or `payment:approve`.
- Includes audit store, database mutations, notification service, queue/export workers, caches, and REST/GraphQL/gRPC/WebSocket APIs.

| Case | Scenario | Expectation |
| --- | --- | --- |
| 1 | Minh has valid support rights and starts `imp-238` | Session created after authn, scope, ticket, approval |
| 2 | Actor lacking `impersonation:begin` requests session | Deny; no session created |
| 3 | Minh declares `actorId=admin` in body | Server still uses authenticated Minh |
| 4 | Minh sets `targetAccountId=tenant-admin` out of scope | Deny; no impersonation granted |
| 5 | Client sends `mode=ACT_AS` when only view-as allowed | Reject / enforce valid scope; no escalation |
| 6 | Start session without valid ticket | Deny if policy requires ticket |
| 7 | Ticket unrelated to target Lan | Deny |
| 8 | Missing/expired MFA for sensitive mode | Require step-up or Deny |
| 9 | Actor self-approves session needing another checker | Deny per SoD |
| 10 | Minh uses `imp-238` to read D42 | May Permit if Lan also has access and policy passes |
| 11 | Audit of D42 read in case 10 | Logs actor Minh, effective Lan, imp-238, object, outcome |
| 12 | Event records only `performedBy=Lan` | Test catches false attribution |
| 13 | Minh reads `doc-A-secret` which Lan lacks permission on | Object-level Deny, no content emitted |
| 14 | Minh reads tenant B object via A's imp-238 | Cross-tenant Deny, no metadata leak |
| 15 | Tenant A and tenant B share colliding document ID | Never resolves wrong object |
| 16 | Normal user self-passes `X-Impersonation-Session: imp-238` | Cannot use Minh's session |
| 17 | Another person steals session ID without Minh's credentials | Cannot impersonate Lan |
| 18 | Minh sends `X-On-Behalf-Of: Hoa` outside session | Header cannot swap target |
| 19 | Token wrong issuer/audience despite actor/target claims | Authentication fails |
| 20 | JWT `sub=Lan` lacks actor provenance under traceability policy | Rejected / unusable as impersonation credential |
| 21 | Actor/effective claims tampered in JWT | Token signature/integrity invalid |
| 22 | API checks target role yet omits actor impersonation scope | Test catches missing actor check |
| 23 | API checks support role only, omits target object ACL | Test catches target permission bypass |
| 24 | Minh `VIEW_AS` sends `document:update` | Deny, no update |
| 25 | Minh `VIEW_AS` calls `role:assign` | Deny even if target holds admin roles |
| 26 | Minh `ACT_AS` has only `profile:edit_preferences` | Modifies only granted allowlist fields |
| 27 | PATCH preferences includes `mfaDisabled=true` | Cannot disable MFA via mass assignment |
| 28 | Minh changes owner from target to support actor | Disallowed from self-granting rights |
| 29 | Minh calls `payment:approve` as Lan | Deny if action forbidden in impersonation |
| 30 | Minh was maker, impersonates another checker to approve | SoD checks real actor, Deny |
| 31 | Consent record says "Lan agreed" from Minh's click | Never emit false-consent event |
| 32 | Permitted data mutation in `ACT_AS` | Stores real actor Minh and effective Lan |
| 33 | `created_by`/`updated_by` records only target without provenance | Regression catches false attribution |
| 34 | Audit records actor yet wrong impersonation session ID | Test catches corrupted provenance chain |
| 35 | Audit mandatory yet audit store unavailable on sensitive read | Do not emit data when obligation fails |
| 36 | Audit mandatory yet DB succeeds while audit/outbox rolls back | Atomicity contract catches defect |
| 37 | PDP returns Deny yet notification/job enqueued | Test catches protected side effect |
| 38 | Actor impersonation right revoked while session open | Session cannot use stale rights past SLA |
| 39 | Lan suspended in tenant A | Cannot use imp-238 to bypass target status |
| 40 | Session imp-238 expired | New requests rejected |
| 41 | Security terminates imp-238 | Old tokens/caches unusable per contract |
| 42 | PATCH Permitted pre-terminate, commits post-terminate | Recheck/fence obeys in-flight SLA |
| 43 | `ENDED` session flipped back to ACTIVE with same revision | Cannot resurrect old authority |
| 44 | Session ended yet UI shows Lan's data from late response | UI cleans up; backend blocks new requests |
| 45 | Lan's cached target response reused for another support agent | No leak from bad key/projection |
| 46 | Minh's cached Permit in imp-238 reused in imp-239 | Cannot reuse across scopes/sessions |
| 47 | Tenant A decision cache used in tenant B | No reuse |
| 48 | GraphQL top-level checks D42, nested secret fields unchecked | Field-level policy blocks unauthorized fields |
| 49 | WebSocket connects when ACTIVE, sends action after REVOKED | New command Denied |
| 50 | gRPC receives `X-Actor-Id=admin` from untrusted caller | Never treats header as trusted actor |
| 51 | Support spawns export job with complete provenance | Job stores actor/effective/session/tenant/action |
| 52 | Worker runs job after imp-238 terminates | Rechecks/cancels per contract, no unauthorized artifact |
| 53 | Worker logs `initiator=worker` instead of Minh | Test catches lost real actor |
| 54 | Queue payload self-declares `initiator=Lan` | Never trusts unverified JSON actor |
| 55 | Long-lived signed URL accessed post-revoke | Behavior matches published TTL/proxy/revocation SLA |
| 56 | Search/RAG pulls `doc-A-secret` chunk into prompt then filters | Test catches retrieval-stage leak |
| 57 | Audit viewer lacks permission to see support actor/ticket | Sensitive metadata hidden |
| 58 | Security auditor with `impersonation:inspect` | Can trace Minh, Lan, session, and action history |
| 59 | Minh tries deleting/editing own session audit | Disallowed; violation event logged/monitored |
| 60 | Audit collector drops mid-session events | Monitoring catches gap/outbox failure |
| 61 | Notification sent to Lan after support edits data | Accurate attribution, never claims Lan acted |
| 62 | Notification masks staff ID for privacy | Real actor ID still retained in security audits |
| 63 | Same account with multiple tenant principals | Exact tenant principal context, never merges tenant permissions |
| 64 | Break-glass missing required reason/approval | Deny or enforce proper workflow |
| 65 | Valid break-glass yet out-of-scope action | Deny; does not turn into omnipotent admin |
| 66 | Valid session token yet wrong actor binding | Deny impersonation |
| 67 | Downstream context missing `actorId` | Fail closed for actions requiring traceability |
| 68 | Downstream context has target yet misses `sessionId` | Cannot exercise impersonation rights without provenance |
| 69 | API returns `403` after document already mutated | Test catches improper side effect despite Deny |
| 70 | Audit reads data post-revocation violating SLA | Synthetic test detects and alerts |

### What to Check Beyond HTTP Status?

For every test case, verify:

- **Session store:** are actor/target/tenant/scope/version/status accurate?
- **Resource DB:** were object, owner, state, version, and data fields altered?
- **Audit:** are authenticated actor, effective principal, impersonation session, request/action, and outcome accurate?
- **Role/tenant grants:** no new rights appeared via self-escalation.
- **Queue/outbox:** no unauthorized jobs, notifications, or side effects created on Deny.
- **Worker/storage:** no artifacts/URLs emitted out of scope.
- **Cache/search:** no stale identity/scope/tenant reused; no leaked snippets/counts/fields.
- **Timing:** do session termination/expiry and in-flight requests follow the consistency contract?

## 32. Invariants for Property-Based Testing

```text
Invariant 1 — Attribution:
  Every protected action under impersonation
  has distinct authenticatedActorId and effectivePrincipalId.

Invariant 2 — Identity:
  Client cannot replace authenticatedActorId with targetUserId,
  headers, or body.

Invariant 3 — Session binding:
  ImpersonatedAction(s, actor, target, tenant)
  => s.actor == actor AND s.target == target
     AND s.tenant == tenant AND s.status == ACTIVE.

Invariant 4 — Two-sided authorization:
  Permit action under impersonation
  => actor is authorized to use session/scope
     AND effective principal is authorized on resource
     AND action/context/deny/SoD hold.

Invariant 5 — Least privilege:
  VIEW_AS produces no protected mutations or credential grants.

Invariant 6 — SoD:
  Real actor who created a payment cannot self-approve by
  swapping effective principal if maker-checker policy forbids.

Invariant 7 — Tenant isolation:
  Session tenant != Resource tenant
  => no Permit under standard isolation policy.

Invariant 8 — Revocation:
  Past the point a session ceases to be valid,
  no new action based on that session gets Permit beyond SLA.

Invariant 9 — Audit:
  Committed side effect or released sensitive data
  => actor/effective/session provenance and audit obligations satisfied.

Invariant 10 — Fail closed:
  Authentication/session/PDP/PIP/obligation unverified
  => protected side effects == 0.

Invariant 11 — Controlled actor visibility:
  Audits identify actor to authorized investigators,
  while users lacking inspect permission see no sensitive data.

Invariant 12 — No identity aliasing:
  Executor service, initiator actor, and effective principal
  never overwrite each other across queues/RPCs.
```

### TypeScript Test Samples

Helpers here are **pseudocode for a test environment**:

```ts
it("preserves actor when updating through impersonation", async () => {
  const session = await tests.createImpersonation({
    actor: "support-minh",
    target: "customer-lan",
    tenant: "tenant-A",
    mode: "ACT_AS",
    actions: ["profile:edit_preferences"]
  });

  await api.as("support-minh")
    .withImpersonation(session.id)
    .patch("/tenants/tenant-A/profiles/lan/preferences", {
      language: "vi"
    })
    .expect(200);

  const event = await audit.latestForSession(session.id);
  expect(event.authenticatedActorId).toBe("support-minh");
  expect(event.effectiveAccountId).toBe("customer-lan");
  expect(event.impersonationSessionId).toBe(session.id);
  expect(event.enforcementOutcome).toBe("COMMITTED");
});

it("denies a stolen impersonation session reference", async () => {
  const session = await tests.createImpersonation({
    actor: "support-minh",
    target: "customer-lan",
    tenant: "tenant-A",
    mode: "VIEW_AS",
    actions: ["document:read"]
  });

  await api.as("unrelated-user")
    .withImpersonation(session.id)
    .get("/tenants/tenant-A/documents/doc-A-42")
    .expect(403);

  expect(await audit.hasDataRelease({
    actor: "unrelated-user",
    sessionId: session.id
  })).toBe(false);
});

it("keeps creator identity during maker-checker approval", async () => {
  const payment = await tests.createPayment({
    makerAccountId: "support-minh",
    tenantId: "tenant-A"
  });
  const session = await tests.createImpersonation({
    actor: "support-minh",
    target: "customer-lan",
    tenant: "tenant-A",
    mode: "ACT_AS",
    actions: ["payment:approve"]
  });
  const before = await db.payments.version("tenant-A", payment.id);

  await api.as("support-minh")
    .withImpersonation(session.id)
    .post("/tenants/tenant-A/payments/" + payment.id + "/approve", {})
    .expect(403);

  expect(await db.payments.version("tenant-A", payment.id))
    .toBe(before);
});
```

The first test assumes an `ACT_AS` session permitted to edit preferences; in production verify actual session/policy and audit atomically. The self-approval test assumes policy **forbids maker self-approval**; even if the test helper creates an `ACT_AS` session for that action, domain SoD must still block it.

## 33. Case Study Exercise: Logs Claim "Customer Edited It Themselves"

A support system implements:

```ts
async function impersonate(req, res) {
  const admin = requireLogin(req);
  req.session.currentUser = await users.findById(req.body.targetId);
  return res.json({ success: true });
}

async function updateProfile(req, res) {
  const user = req.session.currentUser;
  await db.profiles.update(user.id, req.body);
  await audit.log({
    actorId: user.id,
    action: "profile:update",
    result: "SUCCESS"
  });
  return res.json({ success: true });
}
```

**Identify the flaws:**

1. `requireLogin` does not mean `impersonation:begin` is Permitted.
2. Does not check target/tenant, support ticket, reason, approval, or scope.
3. `currentUser` overwrites the real actor; subsequent requests do not know Minh is the actor.
4. No dedicated impersonation session ID/version/TTL/revocation.
5. Does not distinguish `VIEW_AS` from `ACT_AS`.
6. `updateProfile` uses `req.body` directly, allowing unauthorized edits to owner/MFA/role/credentials.
7. Does not check `profile:update` for exact target/fields or ABAC/object policies.
8. Does not check target active status, tenant, or session freshness on each request.
9. Audits record Lan as actor even though Minh operated.
10. Audits log `SUCCESS` without commit/resource version, potentially inaccurate.
11. Does not log effective subject, impersonation session, ticket, or executor.
12. No protection against concurrency, role/ownership changes, or termination races.
13. No consent/SoD policies for sensitive actions.
14. Session can last until cookie expiration with no emergency termination.
15. Fails to guard data flowing through other APIs, queues, workers, storage, or audit viewers.

### An Alternative Design

```text
Authentication:
  VerifiedActor = support-minh

Begin impersonation:
  authorize impersonation:begin
  -> resolve target Lan / tenant A
  -> verify ticket, MFA/approval, mode, action scope, TTL
  -> create session imp-238(actor=Minh,target=Lan)
  -> audit start

Per protected action:
  resolve actor Minh + session imp-238 + effective Lan
  -> verify actor binding, tenant, session status/version
  -> check action/mode/scope AND target's object permission
  -> check SoD/ABAC/deny/obligations
  -> conditional enforcement
  -> audit actor=Minh, effective=Lan, outcome

End impersonation:
  revoke session/version, invalidate caches
  -> block new requests and in-flight actions per contract
  -> audit terminate/end
```

**Open question:** If Lan must be notified every time support views a sensitive document, how would you design **customer-visible messages** differently from **security audits** to maintain transparency without leaking unrelated staff/customer PII?

A reasonable answer: notify Lan of the timestamp, purpose, access type, and a ticket code usable for disputes; keep the real actor ID inside access-controlled audits with dedicated inspection trails and approvals. Never pretend Lan performed the action herself.

## 34. Design and Operations Checklist

- Are **real actor**, **effective principal**, **target**, **initiator**, **executor**, and **impersonation session** clearly defined?
- Does impersonation have separate actions for begin/use/end/inspect checked server-side by tenant/target/scope?
- Does session issuance enforce tickets/purpose, MFA/step-up, approval, TTL, and appropriate scope policies?
- Is `VIEW_AS` separated from `ACT_AS`, with allowlists or default denies for sensitive actions?
- Does the server prevent clients from supplying `actorId`, `targetId`, `role`, `scope`, `tenant`, or `sessionVersion` as proof of rights?
- Do tokens/sessions/RPCs protect issuer, audience, signature, expiry, actor binding, and effective principal provenance?
- Are tenant principals/resources resolved from trusted sources without carelessly unioning support and target rights?
- Does the PEP check both actor impersonation privileges, target permissions, action/object/ABAC/SoD, and obligations?
- Is maker–checker evaluated on the real actor, preventing using effective users to self-approve or fabricate consent?
- Do all data mutations record **performed_by_actor** and **effective/on_behalf_of**, plus old/new versions?
- Do audits link session/ticket/action/resource/decision/enforcement rather than logging only "login as" at session start?
- Is the audit store tamper-resistant, retention-governed, and free of excessive credential/PII logging?
- Does the UI show a clear banner, mode/TTL, and exit button without treating the banner as an authorization control?
- Do customer notifications and security audits maintain separate visibility rules without anonymizing the actor out of audits?
- Do session expirations/revocations stop tokens/caches/workers from exercising privileges per SLA?
- Is there recheck/version fencing for in-flight writes when impersonation is terminated?
- Do queues/workers/webhooks/GraphQL/gRPC/WebSockets/search/exports/downloads preserve actor/target/scope and re-authorize when needed?
- Do tests cover BOLA/BFLA, cross-tenant, spoofed headers, stolen session references, role unions, consent/SoD bypasses, and false attribution?
- Were responses, DB, events, caches, queues, files, and audit side effects verified after Deny?
- Do audit viewers require dedicated `impersonation:inspect` permission rather than exposing staff/customer metadata publicly?

## Summary

**Non-anonymous impersonation** is a vital security and governance requirement: **the person actually acting must always remain traceable**, even when the system renders or executes actions under another person's permission context. The **authenticated actor must never be replaced by the effective principal** in audits, creation/modification history, approvals, notifications, or asynchronous jobs. At the same time, preserving trails **does not require publishing personal identities to everyone**; protect privacy with least-privilege access, traceable pseudonymous IDs, audit retention, and proper access controls.

A sound implementation requires more than an "impersonating" banner. It needs **real-actor authentication, tenant principals, valid sessions/scopes/approvals, action/object/ABAC/SoD policies, and server-side PEPs**; controls over tokens/workers/caches, session revocation, and consistency; plus logging **both decisions and enforcement outcomes** with actor/effective/session provenance. Combining **deny by default, tamper-resistant auditing, separation of duties, and negative testing with side-effect checks**, systems can support customers without losing individual accountability or creating privilege escalation paths through impersonation.
