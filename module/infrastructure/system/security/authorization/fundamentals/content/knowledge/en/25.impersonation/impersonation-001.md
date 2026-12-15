# What Is Impersonation? Acting Under Another User's Context While Preserving Actor Accountability

Imagine a customer reports that they cannot see invoice `INV-42` in a SaaS application. A support agent needs to reproduce the customer's UI and **access permissions** to identify the root cause. If the agent logs in using the customer's password, spoofs `userId` in the request, or is granted admin permissions to read all invoices, the system can obscure who actually accessed the data, creating risks of data exposure and privilege escalation.

**Impersonation** (signing in/operating on behalf of another user through a controlled mechanism) is when a system allows **an authenticated actor** to operate within the **context of a target user** for an authorized purpose, typically customer support or operational investigation. The user being "acted as" is the **effective user/target**, while the person performing the action is the **original actor/impersonator**. Both identities **must be preserved and verified**; impersonation must never turn into a session indistinguishable from the legitimate user's own session.

For example, support agent `support:lan` is allowed to **view** the invoice UI of `user:an` in tenant `alpha` for 10 minutes, under an approved ticket. This does not give Lan permission to modify billing details, bulk-export data, read other tenants, or delegate further. Execution permissions are determined by the **impersonation policy** combined with **user An's permissions on the actual resource** and **the specific restrictions of the support session**.

This lesson belongs to the **Impersonation** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The module's goal is authorization based on **subject – action – resource – context**, distinguishing authentication from authorization, practicing RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and access vulnerability testing. The content focuses on the concept of impersonation, trust models, and preventing "authorized impersonation" from turning into out-of-scope access.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **impersonation** and distinguish **actual actor**, **effective user**, **resource owner**, **tenant**, and **session**.
2. Differentiate impersonation from **authentication**, **delegation**, **role assignment**, **admin access**, and **break-glass emergency access**.
3. Describe the checkpoints before starting, while using, and when ending an impersonation session.
4. Design a **two-tier** policy: whether the actor is allowed to impersonate the target, and whether a specific operation is valid within the restricted context.
5. Understand why dual-identity auditing, tenant/action/resource/field/time limits, preventing chained impersonation, and blocking all server-side bypass paths are mandatory.
6. Analyze TypeScript and SQL examples, test matrices, and common BOLA/IDOR scenarios.

## 2. Impersonation Does Not Mean Knowing Someone Else's Password

From an application perspective, legitimate impersonation must be **an access mode granted by policy**, not a trick of logging in with someone else's secret credentials.

Example:

```text
Actual actor:      actor = support:lan
Impersonated user: effectiveUser = user:an
Target tenant:     alpha
Purpose:           handling ticket SUP-481
Scope:             read-only, only permitted UI/objects
Duration:          10 minutes
Session:           imp-session-opaque-id
```

When Lan requests to view `INV-42`, the system must know **who Lan is**, **who An is**, **why Lan is allowed to represent An**, **whether An has permission to view INV-42**, and **whether the support session allows this read action**.

| Concept | Question Answered |
|---|---|
| **Authentication** | Do Lan's credentials prove who the actual actor is? |
| **Authorize impersonation start** | Is Lan allowed to start a session acting as An in the tenant, with this ticket/approval? |
| **Effective user context** | Who is An, which tenant does An belong to, and what permissions does An normally have? |
| **Authorize action under impersonation** | Is the operation Lan is performing allowed by **both** An's permissions and the support session limits? |
| **Audit** | Who actually performed the action, who were they acting as, under which session/ticket, and what was the outcome? |

**A token authenticating Lan does not automatically allow Lan to become An.** Similarly, a client-sent claim or request body `{"userId":"an","impersonate":true}` does not prove a legitimately issued impersonation session.

### Legitimate vs. Unauthorized

- **Legitimate impersonation:** an organizationally authorized mechanism where requests are evaluated by policy, with original actor identity, target, scope, expiration, audit, and revocation capability.
- **Unauthorized impersonation:** modifying user ID/header/cookie oneself, using another person's account, hijacking a token/session, or abusing a "login as" endpoint that lacks authorization checks.

For developers, the critical boundary is **who has the right to work on behalf of someone else and within what scope**, not merely a "View as user" button in the UI.

## 3. Distinguishing Impersonation, Delegation, and Similar Mechanisms

| Mechanism | Identity and Source of Authority | Example Scenario | What Must Not Be Inferred |
|---|---|---|---|
| **Impersonation** | Real actor is authorized to operate under an effective user; preserves **two identities** | Support agent reproduces customer UI | Must not receive all target permissions or hide the actor |
| **Delegated authorization** | Principal/owner grants a subset of permissions to a delegatee, usually via a scoped grant | An lets Binh read R42 for 2 hours | Does not turn Binh into An, does not implicitly grant other permissions |
| **Role assignment** | Assigns a role directly to an actor within a scope | Lan is assigned `support_viewer` at alpha | The role does not prove permission to act as **An specifically** |
| **Normal authentication** | User logs in directly with their own identity | An logs in using their own MFA | There is no second actor |
| **Administrative access** | Admin operates with their own identity and permissions | Admin modifies tenant configuration | Not impersonation; may not reflect customer permissions |
| **Break-glass** | Emergency access under special policy, typically requiring heightened approval/audit | Emergency incident response | Must not be used as an unbounded shortcut to impersonate arbitrarily |

Some products call this feature "view as user", "login as", "assume user", "support session", or "switch user". The name does not determine security; one must verify **whether the actor is stored separately, how actions are restricted, which tenant is in effect, and whether there is authority to end/revoke it**.

### Key Difference from Delegation

In **delegation**, the recipient is typically granted a narrow permission by resource/action without needing a session experience "as someone else". In **impersonation**, the application deliberately computes/renders many behaviors based on the target user to reproduce their experience, so the risks of **identity confusion, permission confusion, and lost audit trails** are higher. The two mechanisms can share scoped-grant infrastructure, but **policy conditions must not be conflated**, nor should every delegated token be treated as a license to impersonate.

## 4. Two Identities Must Coexist Simultaneously

An impersonation session model:

```json
{
  "impersonationSessionId": "imp_opaque_491",
  "actorId": "support:lan",
  "effectiveUserId": "user:an",
  "tenantId": "alpha",
  "purpose": "support-ticket",
  "ticketRef": "SUP-481",
  "allowedActions": ["invoice:read", "invoice:list"],
  "startedAt": "2026-11-28T09:00:00Z",
  "expiresAt": "2026-11-28T09:10:00Z",
  "revokedAt": null
}
```

This is an **illustrative server-side record**, not JSON that a client can submit to become An.

| Component | Used For |
|---|---|
| `actorId` | Verifying **who is actually acting**; checking `support:impersonate` permission and auditing |
| `effectiveUserId` | Computing permissions/visibility that An normally has on each resource |
| `tenantId` | Binding the support session to the verified tenant; blocking cross-tenant access |
| `allowedActions` | Restricting actions beyond the target's permissions; should default to read-only if only view-support is needed |
| `ticketRef`/purpose | Verifying purpose and approval scope; used for audit/governance |
| `expiresAt`/`revokedAt` | Controlling lifecycle, blocking expired or canceled sessions |
| `impersonationSessionId` | Audit correlation and session revocation; an opaque ID does not replace permissions |

A good application model uses separate variable names such as `actor`, `effectiveUser`, and `impersonationContext`. Avoid:

```ts
// WRONG: overwrites actor identity and tricks downstream services into thinking An is calling.
req.user = await loadUser(req.body.targetUserId);
```

If business logic needs an `effectiveSubject` to evaluate permissions, construct it from verified sources, but **preserve the original `actor` and impersonation mode** in query/telemetry context; never make downstream services unable to distinguish the actor from the target.

### Who Is the "Real User" in the Logging System?

If Lan executed `GET /invoices/INV-42`, the event must not log only `userId=an`. Proper logs reflect `actorId=lan`, `effectiveUserId=an`, `mode=impersonation`, `sessionId`, and the accessed action/resource. If An accesses it directly, `mode=normal` and no second impersonation actor is needed.

## 5. When Should Impersonation Be Used and When Should It Be Avoided?

Some legitimate use cases if approved by the organization:

1. **Controlled technical support:** reproducing the screen the customer sees to resolve a ticket.
2. **Authorization bug investigation:** verifying why a user cannot see an object, in read-only mode with auditing.
3. **Isolated environment testing/administration:** "view as role/user" with test data or scoped operational permissions.

Many cases **do not require** real impersonation: one can use test accounts, feature flags, user-consented screenshots, policy simulation mode that does not read real data, or support tools that read only **metadata**. Never use impersonation as a shortcut to access secrets, confirm financial transactions, or bypass customer identity verification steps.

### Cases Requiring Separate Policies

Actions such as changing passwords, enrolling MFA, creating API keys, managing billing, transferring funds, bulk-deleting data, approving, transferring ownership, or exporting PII are highly sensitive. **Do not allow them by default** simply because the effective user has permission when logged in normally. If support operations at that level are genuinely needed, there must be a **dedicated workflow with separate permissions, justification, approval, and audit**, not an implicit expansion of read-only impersonation.

## 6. Two-Tier Policy: Allowed to Impersonate and Allowed Actions While Impersonating

A secure check must pass **two independent gates**:

**Gate A – Starting impersonation:**

```text
CanStartImpersonation(actor, target, tenant, context) when:
  actor is authenticated and not locked
  AND actor has permission support:impersonate in the granted tenant/scope
  AND target is active and is a member of the exact tenant
  AND tenant is active and within support administration scope
  AND ticket/approval is valid per policy
  AND actor recently completed MFA/step-up if required
  AND there is no nested impersonation session
  AND support duration/scope does not exceed policy
```

**Gate B – Using the session to perform an action on an object:**

```text
CanPerform(actor, target, impersonationSession, action, resource) when:
  actor/impersonation session is authenticated, not revoked/expired
  AND actor == impersonationSession.actor
  AND target == impersonationSession.effectiveUser
  AND action is in session's allowedActions and support policy
  AND target has actual permission on resource in the exact tenant
  AND resource.tenant == session.tenant == requestContext.tenant
  AND object-level/field-level/classification/context conditions are satisfied
  AND no overriding Deny or failure to determine permissions
```

Core point: **do not take the union of actor and target permissions**. Lan has a support role while An has an account owner role; if the application merges both permission sets, Lan could gain both support admin and An's owner permissions. A read-only support policy typically evaluates **An's visibility ∩ actions permitted in the impersonation session ∩ data constraints**.

Structurally, an actor having permission to **start support mode** does not mean the actor has business permission `invoice:delete` while acting as the user. Similarly, if An is not allowed to view Bob's invoice, Lan must not be allowed to open that invoice while impersonating An.

### "Start Succeeded" Is Not a License for Every API

A `POST /support/impersonations` API returning success only means **a support session was created per policy**. Endpoints such as `GET /invoices`, `PATCH /invoices`, `POST /exports`, GraphQL, and WebSockets must still properly evaluate action/resource/field permissions. Do not use `if (session.impersonating) return true` in middleware.

## 7. Secure Impersonation Session Issuance Flow

```mermaid
sequenceDiagram
    autonumber
    participant L as Lan / Support client
    participant E as API / PEP
    participant I as PIP / Identity, Tenant, Ticket
    participant D as PDP
    participant S as Impersonation session store
    participant R as Resource API
    L->>E: POST /support/impersonations {targetUserId, tenantId, ticketRef}
    E->>I: Authenticate actor, verify target, membership, scope, approval, MFA
    I-->>E: Attributes from trusted sources
    E->>D: CanStartImpersonation(actor, target, tenant, context)?
    D-->>E: Permit / Deny / StepUpRequired / Indeterminate
    alt Permit
        E->>S: Create opaque session, short TTL, actor + target + tenant + scope
        S-->>E: Session ID + server-verified context
        E-->>L: Support session granted
        L->>R: GET /invoices/INV-42 with valid credentials
        R->>S: Verify session, actor binding, expiry, revocation
        R->>D: Target permission ∩ support scope on INV-42?
        D-->>R: Permit or deny
        R-->>L: Filtered data or safe error
    else Not Permit
        E-->>L: Do not create session
    end
```

**PEP** protects the start endpoint and every subsequent API; **PDP** decides permissions; **PIP** provides actor, target, tenant, ticket/approval, session, and resource attributes from trusted sources; **PAP** manages impersonation policies, support roles, forbidden actions, TTL, and audit requirements.

An impersonation session is **not** a new normal login session for An. The server can use a dedicated session, opaque reference, or signed and verified credential carrying actor/effective user claims. Each approach must still preserve both identities, audience, tenant, expiry, revocation, and action checks. Never give Lan An's refresh token or password to "keep things simple".

## 8. Minimum Requirements for an Impersonation Session

A customer support system can select a policy:

| Attribute | Example | Rule |
|---|---|---|
| `actorId` | `support:lan` | Matches actual credentials on **every request** |
| `targetUserId` | `user:an` | Resolved from identity service; immutable within session |
| `tenantId` | `alpha` | Verified, bound to target and support scope |
| `allowedActions` | `invoice:read`, `invoice:list` | **Allowlist** set, no admin permission wildcards |
| `allowedResources` | Valid resource group per policy | Does not bypass target's object-level checks |
| `ticket/approval` | `SUP-481` approved | Verified at source, not merely accepting a ticket string |
| `authenticatedAt/MFA` | Recent MFA verified for actor | Creates session only if assurance requirements are met |
| `expiresAt` | After 10 minutes | Short and blocked upon expiry; server time |
| `revokedAt` | Revocable immediately | Every request checks state/freshness appropriately |
| `parentImpersonation` | `null` | Disallows **chaining impersonation** inside an impersonation session |
| `policyVersion` | `support-impersonation-v3` | Tracks policy changes, invalidation, and audit |

**There is no mandatory 10-minute expiration rule for every application.** This is a design example; organizations choose TTL, step-up, approval, and consent conditions based on data, risk level, and regulatory requirements. For objects containing PII/PHI or sensitive transactions, a separate workflow may be required or impersonation disallowed altogether.

### To What Extent Must Consent, Ticket, or Approval Be Verified?

Not every case has the same form of consent. Some products let customers **directly consent** to support viewing their screen; some systems rely on **internal tickets/approvals**; emergency access uses **break-glass** mode. The common rule is that **the basis for use must be permitted by policy and have verifiable evidence**, not a support agent typing `reason="urgent"` and getting access.

If approval is required, data from the workflow must bind **actor, target, tenant, scope, expiration, approved status, and approver**. A real ticket that does not designate An or is already closed does not automatically allow Lan to impersonate An.

## 9. TypeScript: Policy for Starting a Session and Performing Actions on Behalf of Target

This example implements a **read-only support policy**. The system fetches actor, target, ticket, session, and invoice from PIP/server; client input is used only to **request** the target. A post-start request may view an invoice only if **An is permitted to view** that invoice and **the support session also permits the read action**.

```ts
type Action = "invoice:list" | "invoice:read" | "invoice:update";
type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

type SupportActor = {
  id: string;
  active: boolean;
  // Computed from authoritative support roles/grants per tenant.
  supportTenantIds: string[];
  mfaVerifiedAtMs?: number;
};

type TargetUser = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  permissionsByTenant: Record<string, Action[]>;
  clearance: "standard" | "restricted";
};

type SupportApproval = {
  id: string;
  actorId: string;
  targetUserId: string;
  tenantId: string;
  approved: boolean;
  revoked: boolean;
  validUntilMs: number;
};

type ImpersonationSession = {
  id: string;
  actorId: string;
  targetUserId: string;
  tenantId: string;
  approvalId: string;
  allowedActions: readonly Action[];
  startedAtMs: number;
  expiresAtMs: number;
  revoked: boolean;
  parentImpersonationId: null;
};

type Invoice = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedWithUserIds: string[];
  classification: "normal" | "restricted";
  status: "draft" | "paid";
};

const MAX_IMPERSONATION_MS = 10 * 60_000;
const MAX_START_MFA_AGE_MS = 5 * 60_000;
const SUPPORT_READ_ACTIONS: readonly Action[] = ["invoice:list", "invoice:read"];
const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const permit = (reason: string): Decision => ({ effect: "Permit", reason });

function hasRecentMfa(actor: SupportActor, nowMs: number): boolean {
  const at = actor.mfaVerifiedAtMs;
  return typeof at === "number" && Number.isFinite(at) &&
    Number.isFinite(nowMs) && at <= nowMs &&
    nowMs - at <= MAX_START_MFA_AGE_MS;
}

function authorizeStartImpersonation(
  actor: SupportActor,
  target: TargetUser,
  tenantId: string,
  approval: SupportApproval,
  nowMs: number,
  alreadyImpersonating: boolean,
): Decision {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(approval.validUntilMs))
    return deny("invalid_time");
  if (!actor.active || !target.active || alreadyImpersonating ||
      actor.id === target.id)
    return deny("invalid_actor_target_or_nested_session");
  if (!actor.supportTenantIds.includes(tenantId) ||
      !target.memberTenantIds.includes(tenantId))
    return deny("tenant_or_support_scope");
  if (!approval.approved || approval.revoked ||
      approval.actorId !== actor.id ||
      approval.targetUserId !== target.id ||
      approval.tenantId !== tenantId ||
      nowMs >= approval.validUntilMs)
    return deny("approval_not_valid_for_scope");
  if (!hasRecentMfa(actor, nowMs))
    return deny("actor_step_up_required");
  return permit("start_read_only_impersonation");
}

function authorizeImpersonatedInvoiceRead(
  actor: SupportActor,
  target: TargetUser,
  session: ImpersonationSession,
  approval: SupportApproval,
  invoice: Invoice,
  action: Action,
  nowMs: number,
): Decision {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(session.startedAtMs) ||
      !Number.isFinite(session.expiresAtMs) ||
      session.startedAtMs > nowMs ||
      nowMs >= session.expiresAtMs ||
      session.expiresAtMs - session.startedAtMs > MAX_IMPERSONATION_MS ||
      session.revoked || session.parentImpersonationId !== null)
    return deny("impersonation_session_not_effective");

  if (!actor.active || !target.active ||
      session.actorId !== actor.id ||
      session.targetUserId !== target.id ||
      !actor.supportTenantIds.includes(session.tenantId) ||
      !target.memberTenantIds.includes(session.tenantId))
    return deny("actor_target_or_membership_changed");

  // Source approval can also expire or be revoked before the session.
  if (session.approvalId !== approval.id ||
      approval.actorId !== actor.id ||
      approval.targetUserId !== target.id ||
      approval.tenantId !== session.tenantId ||
      !approval.approved || approval.revoked ||
      !Number.isFinite(approval.validUntilMs) ||
      nowMs >= approval.validUntilMs)
    return deny("support_approval_revoked_or_expired");

  // Disallow write actions, even if the target has update permission.
  if (!SUPPORT_READ_ACTIONS.includes(action) ||
      !session.allowedActions.includes(action))
    return deny("action_outside_impersonation_scope");

  const targetPermissions = target.permissionsByTenant[session.tenantId];
  if (!Array.isArray(targetPermissions))
    return { effect: "Indeterminate", reason: "target_entitlement_unavailable" };
  if (!targetPermissions.includes(action))
    return deny("effective_user_lacks_action");

  if (invoice.tenantId !== session.tenantId)
    return deny("resource_tenant_mismatch");
  const targetHasObjectGrant =
    invoice.ownerId === target.id ||
    invoice.sharedWithUserIds.includes(target.id);
  if (!targetHasObjectGrant)
    return deny("effective_user_lacks_object_access");
  if (invoice.classification === "restricted" &&
      target.clearance !== "restricted")
    return deny("effective_user_clearance_insufficient");

  return permit("impersonated_read_allowed");
}
```

### Meaning and Limitations of the Example

- `actor.supportTenantIds` is the result of **support actor authorization in the tenant** provided by PIP, not a tenant string from the request; it must reflect current permissions. The actor **does not need** to be assigned all business roles of the target.
- `target.permissionsByTenant[session.tenantId]` reflects permissions of the **target in this tenant**. Do not take roles from another tenant or union them with Lan's roles.
- `action` must be determined by the **route/PEP**. A JSON body `{"action":"invoice:read"}` must not replace the fact that the handler is actually executing `invoice:update`.
- `Invoice` is resolved from the database by canonical ID and tenant. `ownerId`/ACL are not taken from the request body. When an invoice is restricted, the target's clearance still applies, though the support policy may enforce stricter rules such as **support cannot view restricted data**.
- The snippet only covers `invoice:read`; a list API must **filter each invoice**, not call the read function with a dummy invoice to grant the whole collection.
- `Indeterminate` is not `Permit`. The PEP must fail closed when entitlements or mandatory sources are missing, time out, or fail schema validation.

**The TypeScript types here describe already-verified data** and do not validate network data automatically. In production, you must runtime-validate `actor`, `target`, `session`, `approval`, `invoice`, and timestamps; verify session/credentials and policy version, tenant active status, and enforce consistent expiry/revocation. If specific resource restrictions beyond the target's permissions are needed, add a resource allowlist to the session and check it in the PDP.

### Should Target Permissions Bypass the Target's MFA Condition?

No. If an action requires **the target's own MFA, user presence, or transaction confirmation by the account owner**, Lan's MFA **does not automatically satisfy** that condition. A read-only support policy should **forbid these actions**, or design a separate approved business workflow so as not to forge the target's intent. Lan's MFA is evidence of the **actor's** assurance, not proof that An just consented or verified a transaction.

## 10. PEP and Session Store: Creating, Using, and Ending Sessions

A handler can use two authentication layers: actual credentials proving Lan, and an **opaque impersonation session reference** identifying a server-issued session bound to Lan/An.

```ts
// Pseudocode: adapters belong to the application/framework and are not standalone.
async function startSupportImpersonation(req: HttpRequest) {
  const actor = await requireVerifiedSupportActor(req);
  await enforceCsrfIfCookieAuthenticated(req);
  const targetId = validateTargetUserId(req.body.targetUserId);
  const requestedTenant = validateTenantId(req.body.tenantId);

  // Ticket and target must be resolved from authoritative sources.
  const target = await identityPip.getTargetUser(targetId);
  const approval = await ticketPip.getApproval(req.body.ticketRef);
  const now = Date.now();
  if (!target || !approval) return genericNotAuthorizedResponse();

  const decision = authorizeStartImpersonation(
    actor, target, requestedTenant, approval, now,
    await sessionStore.hasActiveImpersonation(actor.id),
  );
  await auditSupportStartAttempt({
    actorId: actor.id, targetUserId: target.id,
    tenantId: requestedTenant, decision,
  });
  if (decision.effect !== "Permit") return denyOrStepUp(decision);

  // Must be a conditional write: recheck actor, approval, and target state
  // per chosen consistency; prevent nested or parallel sessions violating policy.
  const issued = await sessionStore.issueScopedSessionConditionally({
    actorId: actor.id, targetUserId: target.id, tenantId: requestedTenant,
    approvalId: approval.id,
    allowedActions: ["invoice:list", "invoice:read"],
    expiresAtMs: Math.min(now + MAX_IMPERSONATION_MS, approval.validUntilMs),
  });
  return issued ? createdScopedSessionResponse(issued) :
    genericNotAuthorizedResponse();
}

async function readInvoiceAsSupport(req: HttpRequest) {
  const actor = await requireVerifiedSupportActor(req);
  const impSession = await sessionStore.requireBoundActiveSession(
    req, actor.id, "reports-or-billing-api",
  );
  const target = await identityPip.getTargetUser(impSession.targetUserId);
  const approval = await ticketPip.getApprovalById(impSession.approvalId);
  const invoice = await invoiceRepo.getInTenant(
    validateInvoiceId(req.params.id), impSession.tenantId,
  );
  if (!target || !approval || !invoice) return genericNotAuthorizedResponse();

  const decision = authorizeImpersonatedInvoiceRead(
    actor, target, impSession, approval, invoice, "invoice:read", Date.now(),
  );
  await auditImpersonatedAction({
    actorId: actor.id, effectiveUserId: target.id,
    tenantId: impSession.tenantId, invoiceId: invoice.id,
    impersonationSessionId: impSession.id, decision,
  });
  if (decision.effect !== "Permit") return denyOrUnavailable(decision);
  return respondWithAllowedInvoiceFields(invoice, target, actor);
}
```

The helpers `requireBoundActiveSession` and `issueScopedSessionConditionally` **must check on the server**, not just read an unverified token or cookie. The actual audience must be determined by the protected API; the string in the pseudocode is a configuration placeholder, not a trusted value from the client.

### Ending the Session

An API like `POST /support/impersonations/:id/end` should:

1. Authenticate the actual actor; allow the actor to end their own session and allow administrators granted separate permission to revoke when needed.
2. Atomically mark the session revoked/ended, increment revision/invalidate appropriate caches.
3. Never re-issue privileged tokens automatically or retain the effective user in the frontend; the UI returns to the actor's normal context.
4. Log an `impersonation.ended` event with actor, target, tenant, timestamp, and reason; never delete historical audit logs.

For requests started before end/revoke, define the effective commitment: recheck the session right before sensitive side effects or reject stale context revisions. Do not treat UI termination as revoked across all workers/downloads if the system lacks an enforcement mechanism.

## 11. Sessions, Tokens, and Preventing Identity Confusion

Several implementation approaches exist depending on architecture:

| Approach | Idea | What Must Be Protected |
|---|---|---|
| **Opaque server-side impersonation session** | Client holds an unpredictable reference; server looks up actor + target + scope | Actor binding, TTL, revocation, preventing session fixation and replay |
| **Access token with explicit actor/effective user semantics** | Authority issues signed claims under an internal profile | Issuer/audience/type/signature/expiry, trusted actor claim, unambiguous scope |
| **Backend support proxy** | Support server calls downstream with verified dual-identity context | Never use broad service permissions as target permissions, preserve context across services |

Do not mint a token with `sub=an` **that drops Lan** and use it as An's real login token across the system. If implementing token exchange/on-behalf-of, follow the exact contract of the authorization server and downstream resource server; an unsigned `act`/`impersonator` field added to JSON is insufficient.

### Session and UI Boundaries

- **Fresh, unpredictable random Session ID**, never reusing a client-chosen session ID; explicit end/revoke capability.
- Appropriate cookies: HTTPS, `Secure`, `HttpOnly`, `SameSite`, minimal scope; if cookies are used to start/end sessions, apply proper CSRF protection.
- UI clearly displays **"You are viewing as An"**, showing tenant, expiration, and an exit button, preventing staff from thinking they are operating under their personal identity.
- Do not mix actor and target data under the same client cache key; do not let an old tab carry a new impersonation context ambiguously.
- When expired or revoked, the server rejects subsequent requests even if the UI has not updated.

If the product supports multiple tabs, determine whether impersonation is **per-tab/request token** or **per whole browser session**. If browser-wide, another tab might unexpectedly serve under the target. The solution is explicit per-request impersonation session validation and avoiding mutable global `currentUser`; use generation/version to discard stale responses when switching modes.

## 12. Tenant, Ownership, and Field-Level Permissions While Impersonating

Suppose An belongs to tenant `alpha` and has read permission on INV-42, while Lan has support permissions in `alpha`. Lan **must not** read Bob's invoice `INV-99` just because she is acting as An.

| Condition | Must Verify |
|---|---|
| Actor supports tenant | `support:lan` is authorized to support `alpha` under current scope |
| Target is tenant member | `user:an` is still active in `alpha` |
| Impersonation session bound to tenant | `impSession.tenantId = alpha`, not a self-declared body tenant |
| Actual resource in tenant | `invoice.tenantId = alpha` from database |
| Target's object-level permission | An is owner or has ACL on that specific invoice |
| Field-level and classification | Return only fields An can view **and** support policy allows disclosing |
| Action | Allow read, do not use read to update/export/delete |

Scoped object query:

```sql
SELECT i.id, i.tenant_id, i.owner_id, i.status, i.classification
FROM invoices i
WHERE i.id = :canonicalInvoiceId
  AND i.tenant_id = :verifiedImpersonationTenantId;
```

This only **locates the resource**; target permissions and field policy must still be added. In an example where only the owner can read, the query can further constrain:

```sql
SELECT i.id, i.status
FROM invoices i
WHERE i.id = :canonicalInvoiceId
  AND i.tenant_id = :verifiedImpersonationTenantId
  AND i.owner_id = :verifiedEffectiveUserId;
```

For invoices shared via ACL, use the corresponding ACL predicate rather than dropping the owner condition and returning the entire tenant. Some organizations prohibit support from viewing sensitive data even when the target can view it; in that case, apply a **stricter support field-level policy**, e.g., masking account numbers and never disclosing secrets, OTPs, tokens, or private notes.

### Owning a Resource Differs from Being Allowed to Impersonate the Owner

Lan having `support:impersonate` does not mean Lan becomes the **owner** of An's invoices, customers, or files. When update/delete/transfer are forbidden, the real subject Lan cannot use An's ownership rights to cause side effects. If a privileged task requires An's own confirmation, the program must not treat Lan's action as An's approval.

## 13. Typical Security Risks

| Mistake | Possible Vulnerability | Mitigation |
|---|---|---|
| API allows start with client-supplied `targetUserId`, no support permission check | Any user can impersonate anyone else | PEP authenticates actor and PDP checks support/target/tenant scope |
| Overwrite `req.user` with target and drop actor | Unknown who actually acted; actor permissions can be hidden | Keep actor and effective user as **two immutable identities** |
| `isImpersonating=true` automatically bypasses authorization | Target/object ACL, tenant, classification skipped | Two-tier decision, deny by default at every endpoint |
| Union actor + target roles | Permission union makes Lan stronger than either alone | Restrict actions to the **intersection** of target permissions and support policy |
| Lan can impersonate any tenant via header | Cross-tenant data exposure | Check actor scope, target membership, session tenant, resource tenant |
| Unlimited session duration | Support access persists after ticket closes | Short TTL, approval expiry, revocation/invalidation |
| Session token only has `sub=target` | Downstream treats request as sent by An directly | Verified actor claim/opaque session, separate identities across services |
| Support uses target's password/refresh token | Cannot audit actor, easy account takeover | Never obtain/disclose target credentials; issue dedicated support session |
| Skip CSRF protection when start/end uses cookies | Other websites can trigger mutations on support session | Appropriate POST + CSRF/origin defenses |
| Allow nested impersonation | Lan → An → Binh, ambiguous origin and scope | Non-nested by default, dedicated chain policy if truly needed |
| Target user locked/membership revoked while session stays usable | Access persists beyond revocation commitment | Check target/account/tenant and revocation per freshness |
| Download API only checks file ID or long-lived signed URL | File remains downloadable after support session ends | File/job permission, TTL, check on download when needed |
| GraphQL resolver returns raw object | Unauthorized fields/attachments leaked | Field/object-level checks in resolvers and downstream |
| Tab A's session target changed by Tab B | Support agent operates on wrong person | Per-request session binding, version/generation, and UI banner |
| Support can change target's email, MFA, or API key | Account takeover/credential change | Forbidden in impersonation; recovery via separate workflow |
| Support role revoked but cache still returns `Permit` | Access continues after revocation | Cache keys by actor/target/scope, invalidation/recheck |

### Impersonation Can Become a Confused Deputy

Support service A runs under infrastructure credentials capable of calling any API. Client sends `target=an` and `resource=INV-42`; A calls billing service B with broad service credentials. If B only trusts "A is an internal service" without checking **the real human actor, effective target, support scope, and invoice permissions**, B becomes a *confused deputy*. System trust in the **calling service** does not automatically prove the support agent has permission on the object.

The fix is to pass **server-verified context** or properly scoped/dual-identity credentials and **recheck at the final PEP**. Never blindly forward a frontend-set `X-Acting-As`, even when service A runs on the internal network.

### Risk of Using Impersonation as an "Administer Everything" Feature

A policy `role=support_admin ⇒ allow all` defeats the purpose of impersonation. Support may need to know which document a customer **cannot see**; if support admin always sees everything, the bug cannot be reproduced accurately. Therefore, **never enable admin bypass by default** in impersonation mode. If break-glass is needed, use a distinct action and session type with approval, scope, duration, notifications, and heightened auditing.

## 14. Impersonation Across Secondary APIs, Background Jobs, Exports, and Caches

### REST and GraphQL

While in support mode:

```http
GET   /invoices/INV-42
GET   /invoices?status=paid
POST  /invoices/INV-42/refund
POST  /invoices/export
GET   /customers/C9
```

You cannot protect only `GET /invoices/:id` and leave the remaining routes unprotected. For list, every row needs the **target's** tenant/object ACL conditions in addition to support limits. For `refund` and `export`, the example read-only policy returns **Deny** even if the target has those permissions themselves. For `customers/C9`, that is a different resource/action requiring an explicit allowlist; never extrapolate from "allowed to view invoice" to "allowed to view all PII".

GraphQL aliases, nested relations, fragments, and resolvers also require object/field-level checks. Disabling introspection or hiding UI buttons does not replace enforcing data access when resolvers are invoked directly.

### Background Jobs and Webhooks

A job created during an impersonation session might execute after the session expires. Two policy options must be distinguished:

1. **Disallow jobs while impersonating:** suitable for read-only support sessions; block exports, sending emails, refunds, or asynchronous tasks.
2. **Allow a very narrow job:** require a dedicated grant/authorization for the job's action, tenant/resource/actor/target scope, TTL, and runtime recheck.

Do not store a boolean `impersonating=true` in a queue and let a worker use a full-privilege service account. An outbound event/webhook sent under the target's name could be interpreted by another system as An's **own** consent; if genuinely needed, the event must reflect the actor and support context per contract or not be emitted during impersonation.

### Exports, Files, and Signed URLs

Even when GET is allowed, an export can pull thousands of rows and sensitive fields. Hence `invoice:export` needs separate permission and must not be inferred from `invoice:read`. A generated file is a **new resource**: APIs to create the file, view the job, download the file, and share links require corresponding checks. When a support session ends, an already-issued signed URL may remain valid until expiry; immediate revocation requires controls at download/object storage.

### Caches Separating Actor, Target, and Tenant

Do not cache `invoice:INV-42` responses by ID alone. A directly logged-in user and a support agent impersonating that user may be allowed to see **different fields**. Cache keys or validation layers must consider:

| Cache | Must Ensure |
|---|---|
| Data/record | Tenant, canonical resource ID, version/ACL |
| Authorization decision | Actor, effective user, impersonation mode, tenant, action, resource, support policy version, approval/session state |
| Response JSON | Field visibility, actor/target/tenant/session scope, or always re-run projection |
| Session/approval | TTL, revocation/invalidation, and actor binding |
| Frontend | Keyed by tenant + target + impersonation mode; reset on end/switch |

Do not use a `Permit` cached while Lan was impersonating An as Lan's permission in normal mode, or when Lan switches to impersonating Binh. Caches must respect when support roles, memberships, owners, tickets/approvals, and sessions are revoked.

## 15. Privacy Protection and Dual-Identity Auditing

An impersonation flow can access highly sensitive information. Access governance is **not only technical permission**: consider purpose of use, restrictions on who can be supported, notification/consent per policy, and data that must strictly never be shown to staff.

### Audit Must Distinguish Three Event Types

1. **Start:** who requested, which target, tenant, reason/ticket/approval, policy version, duration, authorization result, and actual session creation result.
2. **Use:** each time the actor accesses a resource/action, effective user, session ID, tenant, `Permit/Deny/Indeterminate` decision, permitted field groups, business outcome.
3. **End/Revoke:** which actor or administrator ended it, when, why, and which caches/tokens/jobs were invalidated per design.

Audit example:

```json
{
  "eventType": "impersonation.resource_access",
  "requestId": "req-6492",
  "actorId": "support:lan",
  "effectiveUserId": "user:an",
  "impersonationSessionId": "imp_opaque_491",
  "tenantId": "alpha",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "ticketRef": "SUP-481",
  "policyVersion": "support-impersonation-v3",
  "decision": "Permit",
  "operationOutcome": "response_sent"
}
```

Do not log passwords, cookies, bearer tokens, access/refresh tokens, OTPs, API secrets, full invoices, or sensitive field contents. Tickets may contain personal information; audits should log **references**, and only authorized personnel may view contents. For high-requirement systems, apply log access controls, tamper-resistant storage, retention policies, and anomaly monitoring for support behavior.

### Notifications and Transparent Experience

The support UI should show a clear mode label, the target being supported, tenant, expiration, and how to exit. Depending on product policy, customers can be notified when a session starts/ends or asked to confirm. Never assume an `impersonation.started` event actually occurred if the DB commit creating the session failed: **decision** and **operation outcome** are two different pieces of evidence.

### Who May View Impersonation History?

Support agents may view their own session history within their job scope; security teams may investigate system-wide under dedicated permissions; customers may view sessions accessing their account depending on product and regulations. **Do not open `GET /impersonation-sessions/:id` to every employee just for knowing the session ID.** Session records and audit logs are also resources requiring RBAC/ABAC/object-level authorization.

## 16. SQL and Consistency When Creating, Looking Up, and Revoking Sessions

In a system storing session state in PostgreSQL, the following **illustrative** schema can be used:

```sql
CREATE TABLE support_impersonation_sessions (
  id              UUID PRIMARY KEY,
  actor_id        TEXT NOT NULL,
  target_user_id  TEXT NOT NULL,
  tenant_id       TEXT NOT NULL,
  approval_id     TEXT NOT NULL,
  allowed_actions TEXT[] NOT NULL,
  started_at      TIMESTAMPTZ NOT NULL,
  expires_at      TIMESTAMPTZ NOT NULL,
  revoked_at      TIMESTAMPTZ,
  policy_version  TEXT NOT NULL,
  CHECK (actor_id <> target_user_id),
  CHECK (expires_at > started_at)
);

CREATE INDEX support_impersonation_actor_idx
ON support_impersonation_sessions (actor_id, tenant_id, expires_at);
```

This is only an instructional structure: a real system needs foreign keys/namespaced canonical identifiers, secure session credential mechanisms, expiration limits, approval sources, consistency when actor/target are disabled, concurrency controls, and proper append-only auditing. **A session record ID is not itself proof of login**; if using an opaque bearer token, generate a sufficiently random secret, protect issuance/transmission/storage (e.g., storing only a proper digest), and bind/verify it against actor credentials.

Look up the session after **authenticating the actor and validating the session reference**:

```sql
SELECT id, actor_id, target_user_id, tenant_id,
       approval_id, allowed_actions, started_at, expires_at,
       revoked_at, policy_version
FROM support_impersonation_sessions
WHERE id = :verifiedSessionId
  AND actor_id = :verifiedActorId
  AND tenant_id = :verifiedTenantId
  AND revoked_at IS NULL
  AND started_at <= CURRENT_TIMESTAMP
  AND expires_at > CURRENT_TIMESTAMP;
```

This `SELECT` only proves **the session exists and basic bindings hold**; it does not replace checking actor role, ticket approval, target membership, target permissions, object/field rules, and classification on every request per the freshness commitment.

Revoking a session by the actor themselves:

```sql
UPDATE support_impersonation_sessions
SET revoked_at = CURRENT_TIMESTAMP
WHERE id = :verifiedSessionId
  AND actor_id = :verifiedActorId
  AND revoked_at IS NULL
RETURNING id, actor_id, target_user_id, tenant_id, revoked_at;
```

If security teams or the target are allowed to revoke sessions, a **separate authorization action** and corresponding predicate are required rather than arbitrarily dropping `actor_id`. The revoke endpoint must prevent IDOR: one support agent must not be able to end or read metadata of another agent's session without authorization.

### Races and Time-of-Check to Time-of-Use

```text
T1: PDP confirms support session is valid and invoice belongs to An.
T2: Ticket approval is revoked or invoice changes owner.
T3: API prepares to export file / issue refund based on stale Permit.
```

Under a **read-only** policy, T3 must be blocked first because export/refund actions are out of scope. For side-effecting features permitted via special workflows, recheck owner/version state, approval/session, and permissions at the point of execution per chosen consistency, or use transactions/conditional writes when data shares a source. A transaction in service A **is not automatically atomic** with ticket revocation in service B.

## 17. Impersonation Test Matrix

Suppose tenant `alpha` has An (target) and Lan (support); Lan is only allowed to support `alpha`, has recent MFA, and ticket `SUP-481` is approved for An. An has `invoice:read` on INV-42, no permission on Bob's INV-99. Tenant `beta` has INV-B7. The impersonation session only allows `invoice:list` and `invoice:read` for 10 minutes.

| ID | Scenario | Expected Result |
|---|---|---|
| I01 | Lan has alpha support scope, approved ticket, recent MFA, active target | Starts valid read-only session |
| I02 | Lan reads An's INV-42 via unexpired session | `Permit`, returns only support-permitted fields |
| I03 | Regular user without `support:impersonate` tries to start session | Denied before creating session |
| I04 | Lan requests impersonating a user belonging to beta | Denied due to support scope/target tenant mismatch |
| I05 | Lan alters `targetUserId` in request body after getting session | Does not change effective user of issued session |
| I06 | Client sends `X-Acting-As: an` without valid credential/session | Disallows access to An's resources |
| I07 | Another actor uses Lan's session ID | Denied due to actor binding |
| I08 | Impersonation session passes `expiresAt` or is revoked | No `Permit` |
| I09 | Lan tries impersonating An → An continues impersonating Binh | Nested session denied per policy |
| I10 | Ticket exists but only approves another actor or target | Denied; ticket ID alone is insufficient |
| I11 | Ticket has expired or been revoked | Active session loses access per policy |
| I12 | Lan has stale MFA when starting session | Step-up required / denied, session not committed |
| I13 | User An is locked or removed from alpha membership | Requests in session blocked per freshness commitment |
| I14 | Lan's support permission is revoked after start | New decisions do not unconditionally rely on old session |
| I15 | An loses `invoice:read` even if still owner per stale data | Cannot read invoice with revoked permission |
| I16 | Lan tries calling `PATCH /invoices/INV-42` | `Deny`, DB unchanged |
| I17 | Lan tries changing An's password, MFA, or creating API key | Sensitive action blocked, not treated as An acting |
| I18 | Lan tries reading Bob's INV-99 in alpha | `Deny` per An's object-level permissions |
| I19 | Lan tries reading INV-B7 in beta during alpha session | `Deny` and no beta metadata leaked |
| I20 | Restricted invoice where An lacks sufficient clearance | `Deny` even while impersonation session is unexpired |
| I21 | An can read PII fields but support policy forbids PII | Do not return PII to Lan |
| I22 | Client changes `role`/`ownerId`/`tenantId` in header/body | Does not escalate privileges or alter trusted resource |
| I23 | Two browser tabs switch between normal/impersonation modes | Do not mix effective user/cache/responses across modes |
| I24 | Open GraphQL nested attachment of INV-42 | Check child object/field permissions, do not blindly inherit |
| I25 | List/filter/count returns records outside An's scope | Do not leak out-of-scope rows or metadata |
| I26 | Start impersonation via cookie without valid CSRF protection | Mutation blocked by CSRF policy |
| I27 | Worker receives job from expired session with read-only scope | Does not perform export/refund based on impersonation boolean |
| I28 | Signed URL issued before revoke | Behavior follows TTL/revocation model; do not assume instant revoke |
| I29 | PDP/PIP or approval service times out | Fail closed, do not use stale cached `Permit` |
| I30 | DB schema missing owner/tenant/classification | Do not default missing fields to permissive access |
| I31 | Request starts before session ends, writes after end | Does not execute side effect under policy-expired Permit |
| I32 | Normal support admin tries break-glass without approval | Cannot bypass via same impersonation endpoint |
| I33 | Audit records only `effectiveUserId=An`, omitting Lan | Test fails; must preserve actor/target |
| I34 | GET status/metadata of another session knowing session ID | Prevent IDOR on session resource |
| I35 | Policy version changes mid-session, newly forbidding action | Do not use old permissions violating invalidation strategy |
| I36 | Support impersonates An in alpha while An has admin role in beta | Do not use beta role or union actor roles |

For tests to be meaningful, assert that **no side effects occur** when the decision is not `Permit`: no DB updates, no emails sent, no jobs created, no signed URLs or target tokens issued. For permitted cases, verify exact response fields, tenant bounds, and actor/effective user audit records. Checking only status code `403` without inspecting underlying data can miss bugs.

### End-to-End Integration Testing Flow

1. Log in as a real support account with `alpha` scope; create an approval bound to actor/target/ticket.
2. Start the session; confirm the DB holds **both IDs** (actor and target), with TTL and allowedActions computed server-side and impossible for the client to inflate.
3. Read an invoice the target can access, an unauthorized invoice in the same tenant, and an invoice in another tenant; compare actual response bodies.
4. Attempt update/export APIs, GraphQL, jobs, downloads, and session refresh; verify no path bypasses PEP.
5. Revoke the ticket, session, or support role; verify new requests do not get `Permit` per commitment, including response caches/CDN and workers.
6. Reconcile audit events `started`, `access`, and `ended`, separating outcome from decision; verify no secrets are logged.

## 18. TypeScript Unit Tests: Reading Only In-Scope Target Data

The tests below use the types/functions from Section 9 and Jest/Vitest `expect` syntax. They test **pure policy logic** and do not prove that PEP verified sessions/tokens, PIP used authoritative sources, or DB queries respected tenant boundaries.

```ts
const NOW = 1_800_000_000_000;
const actor: SupportActor = {
  id: "support:lan",
  active: true,
  supportTenantIds: ["alpha"],
  mfaVerifiedAtMs: NOW - 60_000,
};
const target: TargetUser = {
  id: "user:an",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["invoice:list", "invoice:read", "invoice:update"],
  },
  clearance: "standard",
};
const approval: SupportApproval = {
  id: "approval-481",
  actorId: "support:lan",
  targetUserId: "user:an",
  tenantId: "alpha",
  approved: true,
  revoked: false,
  validUntilMs: NOW + 9 * 60_000,
};
const session: ImpersonationSession = {
  id: "imp-491", actorId: "support:lan",
  targetUserId: "user:an", tenantId: "alpha",
  approvalId: "approval-481",
  allowedActions: ["invoice:list", "invoice:read"],
  startedAtMs: NOW - 1_000,
  expiresAtMs: NOW + 8 * 60_000,
  revoked: false, parentImpersonationId: null,
};
const invoice: Invoice = {
  id: "INV-42", tenantId: "alpha",
  ownerId: "user:an", sharedWithUserIds: [],
  classification: "normal", status: "paid",
};

expect(authorizeStartImpersonation(
  actor, target, "alpha", approval, NOW, false,
).effect).toBe("Permit");
expect(authorizeStartImpersonation(
  { ...actor, supportTenantIds: ["beta"] },
  target, "alpha", approval, NOW, false,
).effect).toBe("Deny");
expect(authorizeStartImpersonation(
  actor, target, "alpha",
  { ...approval, targetUserId: "user:binh" }, NOW, false,
).effect).toBe("Deny");
expect(authorizeStartImpersonation(
  { ...actor, mfaVerifiedAtMs: NOW - 8 * 60_000 },
  target, "alpha", approval, NOW, false,
).effect).toBe("Deny");
expect(authorizeStartImpersonation(
  actor, target, "alpha", approval, NOW, true,
).effect).toBe("Deny"); // disallow nested session

expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, approval, invoice, "invoice:read", NOW,
).effect).toBe("Permit");

// Even if target has update permission, read-only support session returns Deny.
expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, approval, invoice, "invoice:update", NOW,
).effect).toBe("Deny");

expect(authorizeImpersonatedInvoiceRead(
  { ...actor, id: "support:khac" }, target,
  session, approval, invoice, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, approval,
  { ...invoice, ownerId: "user:binh" }, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, approval,
  { ...invoice, tenantId: "beta" }, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target, { ...session, revoked: true },
  approval, invoice, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, { ...approval, revoked: true },
  invoice, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target,
  { ...session, expiresAtMs: NOW - 1 },
  approval, invoice, "invoice:read", NOW,
).effect).toBe("Deny");

const targetWithoutRead: TargetUser = {
  ...target, permissionsByTenant: { alpha: ["invoice:update"] },
};
expect(authorizeImpersonatedInvoiceRead(
  actor, targetWithoutRead, session, approval,
  invoice, "invoice:read", NOW,
).effect).toBe("Deny");
```

**These tests do not replace integration tests** with two real users, two tenants, write/GraphQL/export endpoints, session issuance, cookies/CSRF, the ticket approval service, caches, jobs, and SQL. In particular, test cases where **the target's permission is revoked while the support session is still valid**, as well as ticket closure and support role revocation between two requests. Positive control tests prevent an implementation that always returns `Deny` from passing all negative tests.

## 19. Case Study Exercise: Investigating a Hidden Invoice

A platform has tenants `north` and `south`. Support agent Hoa has `support:impersonate_read_only` in `north`, and no permissions in `south`. Customer Minh is in `north`, owns invoice `N-42`, and has permission to read it; `N-99` is another customer's private invoice, while `S-42` belongs to `south`.

Ticket `SUP-901` is approved for Hoa to support Minh for 15 minutes, solely to view invoice lists and details. Hoa authenticated MFA in her own session and then requested to impersonate Minh. During work:

1. Hoa calls `GET /invoices/N-42` and `GET /invoices/N-99`.
2. Another person submits `{"targetUserId":"minh","ticketRef":"SUP-901"}` with their own credentials.
3. Hoa tries switching `tenantId=south` and reading `S-42`.
4. Hoa clicks the refund button `POST /invoices/N-42/refund`. Minh can perform refunds himself in a normal account session.
5. Hoa opens a GraphQL query that also returns `invoice.customer.bankAccount`.
6. After 5 minutes, security revokes the ticket. The cache still holds a `Permit` from the previous read.
7. Hoa generates a CSV before the ticket expires and keeps a long-lived signed download URL.
8. Logs currently record `userId=minh` without `actorId=hoa`.

**Analyze:**

1. In this scenario, who is the **actual actor**, who is the **effective user**, who is the **resource owner**, and which tenant is in effect?
2. What conditions are required to start the session? Is the 15-minute duration allowed by the ticket enough to override the policy's maximum duration limit?
3. For N-42, N-99, and S-42, what should the object-level/tenant authorization outcomes be?
4. Why can someone else who knows the ticket ID still not impersonate Minh?
5. Why must the refund action be denied in a read-only session even though Minh can refund on his own?
6. Which permission layers must be applied to the `bankAccount` field and nested relations?
7. What impact do ticket revocation and signed URLs have? How should cache/jobs/storage be designed?
8. What information is missing from the audit to hold Hoa accountable?
9. Write at least **ten test cases**, including positive/negative object access, wrong actor, wrong tenant, expired token, revoked support role, write action, nested field, cache, and end session.

**Hints:** The maximum effective support session duration is the **minimum** of the ticket limit and the policy limit; the actor must match approval, MFA, and support scope. Reading N-42 may be permitted; N-99 and S-42 are denied. Refund is not in allowed actions; nested `bankAccount` has its own field policy and may be prohibited for support. A revoked ticket must affect new decisions per the freshness commitment. Already-issued signed URLs may still work until expiry if supplementary revocation mechanisms are absent. Audits must record **Hoa + Minh + session + ticket + action + resource + outcome**.

## 20. Implementation and Review Checklist

When designing an impersonation feature, check:

1. **Clear purpose:** is real impersonation needed, or is a safer option like test accounts, permission simulation, or non-sensitive metadata sufficient?
2. **Two identities preserved:** actual actor and effective user both appear in request context, policy, and audit; never overwrite actor identity.
3. **Independent start policy:** actor has support permission in the exact tenant, target active, ticket/consent/approval valid, appropriate MFA/step-up.
4. **Server-issued session:** opaque/token with proper audience, bound to tenant, target, action, TTL, non-nested, with end/revocation mechanism.
5. **Constrained usage permissions:** only actions in scope **and** actually permitted for the target on the object; never union actor roles with target roles.
6. **Object/field-level across all endpoints:** REST, list, search, GraphQL, batch, reports, attachments, admin tools, exports/downloads, and webhooks all enforce policy.
7. **Sensitive actions not impersonated by default:** passwords, MFA, API keys, billing, refunds, approvals, ownership transfers, bulk deletes/exports must be forbidden or use dedicated workflows.
8. **Continuous tenant isolation:** actor scope, target membership, impersonation session, and resource tenant must be verified together.
9. **Never use service permissions as user permissions:** every downstream PEP preserves both identities and blocks confused deputies.
10. **Enforced revocation and freshness:** approval, actor role, target permission, session, cache, and jobs adhere to defined TTL/invalidation.
11. **Audit and transparency:** log start/use/end, actor/effective user, ticket, tenant, action, resource, policy version, and operation outcome without logging secrets.
12. **Test both happy paths and attack paths:** wrong actor, wrong target, wrong tenant, forged token, nested, CSRF, concurrent sessions, stale cache, PIP errors, and BOLA/IDOR.

**Takeaway:** **Impersonation is not turning a support agent into the customer.** It is **an authorized and bounded operating mode** in which the system always knows *who is acting* and *under whose context they are viewing*. Actor authentication, authorization to start impersonation, and authorization for each action/resource are **independent checks**. Preserving both identities, bounding tenant/action/field/duration, avoiding permission unions, failing closed, revoking promptly, and auditing thoroughly are the foundation for supporting users without breaking authorization boundaries.
