# Restricting Actions During Impersonation — Support Authority Is Not Full User Authority

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions must evaluate **principal, action, resource, and context**, combining RBAC, ABAC, object-level permissions, tenants, and server-side enforcement. The **Impersonation** chapter covers allowing support staff, administrators, or a service to operate within **another user's context**. The **Restricting Actions** lesson focuses on a critical guardrail: **opening an impersonation session does not mean permission to exercise all of the target's rights**.

After this lesson, you will be able to:

1. Distinguish **real actor**, **impersonated subject/target**, **effective principal**, session, and support purpose; preserve both identities in authorization and auditing.
2. Build an **action allowlist**, mandatory denies, and bounds by **tenant, resource, field, time, ticket, and purpose**.
3. Combine the actor's **impersonation.start** permission, the target's permissions on the resource, and the session's **action restrictions** in a fail-closed policy.
4. Prevent privilege escalation via payments, credentials, MFA, role assignment, exports, webhooks, file downloads, bulk APIs, and background jobs.
5. Design short-lived, revocable sessions that prevent nested impersonation, replay, and unauthorized target/scope switching.
6. Use TypeScript, SQL, diagrams, audits, test matrices, and exercises to enforce action restrictions at the server PEP.

## 1. What Problem Does Impersonation Solve?

A SaaS platform has tenant **north**. User **usr-an** reports a bug displaying the order list. Support agent **sup-binh** is authorized to open a 10-minute impersonation session to reproduce the issue the user is experiencing.

A weak design simply swaps **currentUserId = usr-an** in the session and exercises all of usr-an's permissions. Support could then accidentally or intentionally:

- Issue payments or refunds, modify bank account details.
- Change login email, password, MFA, or create API tokens.
- Grant admin roles, create share links, add integrations/webhooks.
- Export all sensitive data that usr-an can view.
- Create asynchronous jobs that continue running after the session expires.

**The goal of support is to view/reproduce an issue within an approved scope, not to inherit every permission of the user without limits.**

An illustrative session:

~~~text
actor = support:sup-binh
target = user:usr-an
tenant = north
purpose = ticket:TCK-2049
allowedActions = [
  orders.list,
  orders.read_summary,
  ui.preferences.read
]
expiresIn = 10 minutes

orders.list               -> may PERMIT
orders.update             -> DENY
payment.release           -> DENY
account.mfa.disable       -> DENY
orders.export             -> DENY
impersonation.extend      -> DENY
~~~

Even if usr-an has **payment.release**, the support impersonation session must still DENY that action.

### 1.1. Terminology

| Component | Example | Meaning |
| --- | --- | --- |
| **Actor** | sup-binh | Real principal authenticated and performing the operation |
| **Subject/target** | usr-an | User simulated within the session |
| **Effective principal** | usr-an in data-reading flow | User permissions used as input, without erasing actor identity |
| **Impersonation session** | imp-903 | Scoped support authorization, time-bounded and revocable |
| **Purpose/ticket** | TCK-2049 | Server-verified business justification |
| **Resource** | order-81 | Actual object being operated on |
| **PEP** | API/server middleware | Where actions are denied/enforced |
| **PDP/PIP/PAP** | Policy service, identity/resource source, policy administration | Evaluates decisions, supplies attributes, manages policies |

**A single userId field is insufficient** for impersonation if it erases the real actor's identity from logs, checks, and revocation controls.

### 1.2. Never Request the Target's Password or OTP

Proper support does not require staff to know the user's password, MFA OTP, recovery codes, refresh tokens, or session cookies. The actor authenticates with their own account, and the **server issues a bounded context** for an approved session. Sharing target credentials makes it hard to attribute who acted and hard to revoke impersonation rights independently.

## 2. Conditions for an Action to Be PERMITTED

One way to express it:

~~~text
PERMIT(actor, target, action, resource, context, session) ONLY IF

  actorAuthenticatedAndActive(actor)
  AND targetExistsAndEligible(target)
  AND sessionValidForActorAndTarget(session, actor, target)
  AND actorMayImpersonateTarget(actor, target, session.scope)
  AND targetMayPerform(action, resource, trustedContext)
  AND actionExplicitlyAllowedInSession(action, session)
  AND noMandatoryImpersonationDeny(action, resource)
  AND resourceTenantAndScopeVerified(resource, session, target)
  AND purposeAndABACConditionsSatisfied(session, context)
  AND obligationsSatisfied(session, action, resource)
~~~

Viewed as permission sets:

~~~text
Allowed under impersonation
  ⊆ target's current permissions on the resource
  ∩ actions permitted by the session
  ∩ scope actor is allowed to support for target
  ∩ tenant/object/field/purpose/context conditions
  - mandatory DENY
~~~

**The scope an actor may impersonate** differs from the business permissions the actor holds on their own account. Support may be granted permission to **view summaries in the user's context** that they normally lack, yet only under an approved support policy with data minimization. Conversely, an actor holding an admin role does not turn a support session into admin rights.

### 2.1. Two Decisions Cannot Be Merged

**Decision A:** Is sup-binh allowed to **impersonation.start** with target usr-an in tenant north for this ticket?

**Decision B:** Within the issued session, is sup-binh allowed to perform **orders.read_summary** or **payment.release** on a specific object?

A PERMIT for A **does not include** PERMIT for B. B must still be checked server-side, per request, against the exact resource.

### 2.2. Target Permissions Form the Upper Bound

If usr-an cannot read order-99 in tenant south, sup-binh cannot read order-99 via usr-an's impersonation session either. If usr-an has permission to update orders yet the session allows only reading, update remains DENIED.

Looking up data that the target **is not permitted** to view in order to assist an investigation requires a **separate investigation permission/workflow**, not impersonating the target and exceeding target rights.

## 3. Classifying Actions by Impact Level

You cannot assume HTTP GET is safe and POST is dangerous. Evaluate **semantics and what data is exposed or modified**.

| Action Category | Examples | Typical Support Session Policy |
| --- | --- | --- |
| **Read UI metadata** | menu.read, ui.preferences.read | May allow within scope |
| **Read summary** | orders.list, orders.read_summary | May allow with projection |
| **Read sensitive field** | payroll.salary.read, customer.private_note.read | DENY by default, absent dedicated policy/data scope |
| **Search/filter** | customer.search, invoice.count | Allow only if avoiding count/facet/snippet leaks |
| **Low-risk UI action** | ui.layout.preview | May allow even over POST if no significant side effect |
| **Business mutation** | invoice.submit, order.update | DENY by default or explicit dedicated workflow |
| **Destructive** | data.delete, tenant.close | Mandatory DENY in standard sessions |
| **Finance** | payment.approve, payment.release, refund.issue | Mandatory DENY; preserve SoD |
| **Identity/credential** | password.change, mfa.disable, api_key.create | Mandatory DENY; use separate user verification flow |
| **Permission/admin** | roles.assign, owner.transfer | Mandatory DENY |
| **Bulk/export** | customer.export, document.bulk_download | DENY by default; easily amplifies data leakage |
| **Persistent capability** | share_link.create, webhook.create, oauth.grant | DENY absent dedicated delegation workflow |
| **Impersonation control** | impersonation.extend, switch_target, start_nested | Must not be invoked from current session |
| **Audit/security tampering** | audit.delete, alerts.disable | Mandatory DENY |
| **Scheduling** | report.schedule, job.enqueue | DENY or explicit policy for post-session execution |

This is an **illustrative table**, not a universal specification for every platform. Action catalogs must be managed by server/PAP based on actual behavior, not merely endpoint names.

### 3.1. GET Can Be Highly Sensitive

A GET request can return a **signed download URL**, PII, recovery codes, or export files. A search API can leak information via counts, facets, sorts, autocomplete, or snippets even when responses omit secret objects.

Therefore, action taxonomy must cover **read-field, filter, aggregate, export, signed URL, and async job**.

### 3.2. Use an Allowlist, Not Only a Denylist

Flawed in principle:

~~~text
allow all target actions EXCEPT payment.release and password.change
~~~

When the system adds a new action like **billing.bank_account.verify**, it may become open by default.

Better:

~~~text
allow only [orders.list, orders.read_summary, ui.preferences.read]
AND always deny [credentials.*, payments.*, roles.*, impersonation.*]
AND default deny unknown actions
~~~

**Allowlists should rely on a versioned action catalog**; mandatory denylists add defense-in-depth blocking sensitive actions even under misconfiguration. Never treat client-supplied wildcard strings as permission lists.

## 4. Action Matrix for a Support Scenario

For ticket **TCK-2049** supporting usr-an, the session allowlists three read actions.

| Action | Target Has Grant? | In Session Allowlist? | Other Conditions | Outcome |
| --- | --- | --- | --- | --- |
| orders.list in north | Yes | Yes | Ticket/session valid | May PERMIT |
| orders.read_summary order-81 | Yes | Yes | Object in scope | May PERMIT |
| orders.read_summary order-s-99 in south | No | Yes | Different tenant | DENY |
| orders.update order-81 | Yes | No | Read-only grant | DENY |
| payment.release | Yes | No | Hard deny | DENY |
| account.mfa.disable | Yes as self-service | No | Security hard deny | DENY |
| orders.export | Yes | No | Bulk/export not granted | DENY |
| ui.preferences.read | Yes | Yes | Field projection valid | May PERMIT |
| impersonation.extend | N/A | No | Separate privileged operation | DENY |
| impersonation.switch_target | N/A | No | Target switching blocked | DENY |

"May PERMIT" does not mean bypassing object/tenant/field policies. All mandatory conditions must still be verified.

### 4.1. Property Projection Is Part of Action Restriction

**orders.read_summary** may return **id, status, createdAt**, but must never automatically return **paymentCardToken, customerPrivateNote, billingBankAccount**. If a serialized ORM entity gains a new field, that field must not silently appear in responses.

Use a **DTO allowlist** or field-authorizing serializer, not just hiding tabs in the UI.

### 4.2. Scope, Purpose, Expiry

An illustrative server-side record:

~~~json
{
  "sessionId": "imp-903",
  "actorPrincipalId": "sup-binh",
  "subjectPrincipalId": "usr-an",
  "tenantId": "north",
  "ticketId": "TCK-2049",
  "purpose": "reproduce-orders-list-bug",
  "allowedActions": [
    "orders.list",
    "orders.read_summary",
    "ui.preferences.read"
  ],
  "resourceScope": {"type": "tenant", "id": "north"},
  "policyVersion": "imp-policy-v8",
  "status": "active",
  "expiresAt": "2026-11-28T12:20:00Z"
}
~~~

**This is not a request body or client-signed token.** Actor, target, ticket, tenant, allowlist, status, purpose, and expiry must all come from authoritative systems. Never let clients mutate these fields after session issuance.

## 5. Checks When Starting Impersonation

A session is created only after verifying the real actor and purpose:

~~~mermaid
sequenceDiagram
    participant S as Support actor
    participant I as Session service
    participant P as PDP
    participant T as Ticket / Approval PIP
    participant L as Audit

    S->>I: Start impersonation for usr-an
    I->>I: Authenticate actor + step-up
    I->>T: Verify ticket, assignment, scope
    T-->>I: Trusted approval & purpose
    I->>P: authorize impersonation.start
    P-->>I: PERMIT / DENY / INDETERMINATE
    alt PERMIT
      I->>I: Create short-lived restricted session
      I->>L: actor/target/tenant/ticket/audit
      I-->>S: Opaque restricted session handle
    else Not PERMIT
      I->>L: Record denied attempt
      I-->>S: Denied
    end
~~~

Must verify:

1. **Actor** logged in with their own identity, active, sufficient MFA/step-up.
2. Actor's **impersonation permission** in tenant/target scope; generic support role is insufficient.
3. **Target** exists and is eligible; may forbid impersonating security admins, tenant owners, finance approvers, or high-risk accounts.
4. **Ticket/consent/approval** complies with policy, is open, belongs to actor/tenant, and has an authorized reason.
5. **Action package** is minimal, never defaulting to all target permissions.
6. **Resource/field scope** does not exceed what support genuinely needs.
7. **Lifespan** is short, with absolute expiry, idle timeout, revocation, and no self-extend/switch target.
8. **Audit/notification** includes real actor and target per privacy policies and transparency needs.

A tenant finance admin does not automatically have permission to impersonate any account; **admin role ≠ impersonation.start** unless policy permits.

## 6. Runtime PEP Must Check Every Action

~~~mermaid
flowchart TD
    A["Request with restricted session"] --> B["Verify token/handle, binding, expiry"]
    B --> C{"Session still active?"}
    C -->|"No"| X["DENY / fail closed"]
    C -->|"Yes"| D["Resolve real actor, target, resource"]
    D --> E{"Action in allowlist and not hard denied?"}
    E -->|"No"| X
    E -->|"Yes"| F["Check actor still eligible + ticket/purpose"]
    F --> G["Check target permission RBAC/ABAC/ReBAC/ACL"]
    G --> H["Tenant/object/field scope + obligations"]
    H --> I{"All conditions PERMIT?"}
    I -->|"No/unknown"| X
    I -->|"Yes"| J["Execute restricted operation"]
    J --> K["Audit actor + target + action + outcome"]
~~~

The PEP must **map the endpoint/operation to a server-defined business action**. If the client sends body **action=orders.list** while hitting the export route, the server must still treat the operation as **orders.export**.

### 6.1. Mandatory Constraints Override Target PERMIT

A PDP returning PERMIT for target usr-an to perform payment.release **must not override the impersonation session's hard-deny**. If the policy engine combines multiple rules, implement impersonation constraints as a **mandatory guard** at the PEP rather than relying on broad PERMIT-combining rules.

### 6.2. Missing Data Must Never Open Access

If the session store, ticket service, PDP, PIP, or resource store fails, **never assume** the actor still holds support rights or the target still holds a grant. An **INDETERMINATE/unknown** result must prevent the protected action from executing, typically returning a temporary failure or forbidden per API contract.

## 7. Session/Capability Architecture Preserving Actor Identity

An impersonation session must bind both the **real actor** and the **target**. Two common approaches:

1. **Opaque handle + server-side session record:** requests carry an unpredictable handle; the backend reads a record holding actor, subject, tenant, action set, expiry, ticket, status, and policy version. Easy to revoke centrally, though requires managing the session store.
2. **Signed short-lived capability/token:** carries sufficient binding claims, verifying signature, issuer, audience, expiry, and key rotation. If pre-expiry revocation is needed, pair with revocation checks/epochs or matching TTLs.

You do not have to pick strictly one; you can sign a reference token and validate a server-side record. **Never place secrets or long-lived unrevocable permissions in URLs.**

### 7.1. Mandatory Fields to Verify

| Attribute | Purpose | Mistake to Avoid |
| --- | --- | --- |
| actorPrincipalId | Know who is acting | Auditing only the target |
| subjectPrincipalId | Which target is supported | Letting query params swap target |
| tenantId | Tenant scope | Trusting client-declared headers |
| allowedActions | Which actions can be invoked | Allowing wildcard over all actions |
| resourceScope | Which object/project/tenant | Failing to verify resource's real tenant |
| issuedAt, expiresAt | Validity window | Token without expiry or overly long expiry |
| sessionId/revocation state | Independent revocation | Relying solely on unexpired JWT |
| ticketId/purpose | Business context | Closed ticket still granting access |
| actorAuthStrength | MFA/step-up | Dropping MFA check on mode switch |
| policyVersion | Know which rules apply | Stale token usable after policy change |
| approval/consent ref | Proof when policy requires | Client sending `approval=true` |

When enforcing exact **endpoint actions**, the server must use the endpoint's **fixed action**, not a client-taken or token-declared action string.

### 7.2. Disallow Nested Impersonation or Session Switching

For example, sup-binh impersonates usr-an and then invokes **impersonation.start** toward usr-admin or tenant south.

**DENY by default.** If supporting another user is genuinely required, **end the old session and create a new one** after re-authenticating/re-evaluating the real actor, bound to a new ticket and scope. Never let an actor swap targets by editing local storage, cookies, paths, headers, or query parameters.

A target-user session must never be used to change the target's credentials and then log in **as the real target**, as that bypasses action restrictions and auditing.

## 8. TypeScript Example: Order Read API with Impersonation Guard

The pattern below implements **orders.read_summary** only. It deliberately avoids a generic "execute any action" helper that is easy to misuse. An equivalent PEP must sit on every endpoint eligible for impersonation sessions.

Dependencies must be **server-controlled** components. Type names containing **Verified** are programming contracts, **not guarantees** that runtime inputs were validated.

### 8.1. Interfaces

~~~typescript
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Actor = {
  id: string;
  active: boolean;
  activeTenantId: string;
  stepUpMfaVerified: boolean;
};

type Subject = {
  id: string;
  active: boolean;
  tenantId: string;
};

type ImpersonationSession = {
  id: string;
  actorId: string;
  subjectId: string;
  tenantId: string;
  ticketId: string;
  status: "active" | "revoked" | "expired";
  allowedActions: readonly string[];
  resourceScope: { type: "tenant"; id: string };
  expiresAtMs: number;
  policyVersion: string;
};

type Order = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  status: "pending" | "paid" | "cancelled";
  createdAt: string;
  deleted: boolean;
  version: number;
  // Internal properties must not be returned to the client.
  paymentCardToken: string | null;
  privateNote: string | null;
};

type OrderSummary = {
  id: string;
  status: Order["status"];
  createdAt: string;
};

interface TrustedDependencies {
  nowMs(): number; // Server clock
  loadRestrictedSession(handle: string): Promise<ImpersonationSession | null>;
  loadActorFromRealAuthentication(): Promise<Actor | null>;
  loadSubject(subjectId: string, tenantId: string): Promise<Subject | null>;
  ticketStillAuthorized(
    actorId: string, subjectId: string,
    ticketId: string, tenantId: string
  ): Promise<boolean>;
  actorMayImpersonate(
    actor: Actor, subject: Subject, tenantId: string
  ): Promise<Decision>;
  loadOrder(orderId: string, tenantId: string): Promise<Order | null>;
  subjectMayReadOrderSummary(
    subject: Subject, order: Order
  ): Promise<Decision>;
  auditRead(args: {
    sessionId: string;
    actorId: string;
    subjectId: string;
    tenantId: string;
    orderId: string;
    outcome: "permitted" | "denied";
  }): Promise<void>;
}

const ACTION = "orders.read_summary" as const;

const ALWAYS_BLOCKED = new Set([
  "payment.release",
  "payment.approve",
  "account.mfa.disable",
  "credential.reset",
  "roles.assign",
  "orders.export",
  "impersonation.start",
  "impersonation.extend"
]);

function sessionAllowsAction(
  session: ImpersonationSession,
  action: string
): boolean {
  return !ALWAYS_BLOCKED.has(action)
    && session.allowedActions.includes(action);
}
~~~

**ALWAYS_BLOCKED** is only an extra layer **for listed actions**. Other sensitive actions must still stay outside the allowlist. For production policies, use a centrally managed **versioned action catalog + policy hard deny**; never assume this illustrative set lists every hazard.

### 8.2. Enforcement on a Read Route

~~~typescript
async function readOrderSummaryAsImpersonated(
  handle: string,
  requestedOrderId: string,
  deps: TrustedDependencies
): Promise<OrderSummary | null> {
  const actor = await deps.loadActorFromRealAuthentication();
  if (!actor?.active || !actor.stepUpMfaVerified) return null;

  const session = await deps.loadRestrictedSession(handle);
  if (!session || session.status !== "active") return null;

  const now = deps.nowMs();
  if (!Number.isFinite(now) || now >= session.expiresAtMs) {
    return null;
  }
  if (!session.policyVersion || !session.ticketId) return null;

  // Actor and tenant must be bound to the current session.
  if (session.actorId !== actor.id
      || session.tenantId !== actor.activeTenantId
      || session.resourceScope.type !== "tenant"
      || session.resourceScope.id !== session.tenantId) {
    return null;
  }

  // Never use client-supplied action.
  if (!sessionAllowsAction(session, ACTION)) return null;

  const subject = await deps.loadSubject(
    session.subjectId, session.tenantId
  );
  if (!subject?.active || subject.tenantId !== session.tenantId) {
    return null;
  }

  if (!await deps.ticketStillAuthorized(
    actor.id, subject.id, session.ticketId, session.tenantId
  )) return null;

  if (await deps.actorMayImpersonate(
    actor, subject, session.tenantId
  ) !== "PERMIT") return null;

  const order = await deps.loadOrder(
    requestedOrderId, session.tenantId
  );
  if (!order || order.deleted || order.tenantId !== session.tenantId) {
    return null;
  }
  if (order.id !== requestedOrderId) return null;

  // Target must still hold permission for exact object/action.
  if (await deps.subjectMayReadOrderSummary(
    subject, order
  ) !== "PERMIT") return null;

  // Return only permitted projection, never raw ORM entity.
  const summary: OrderSummary = {
    id: order.id,
    status: order.status,
    createdAt: order.createdAt
  };

  await deps.auditRead({
    sessionId: session.id,
    actorId: actor.id,
    subjectId: subject.id,
    tenantId: session.tenantId,
    orderId: order.id,
    outcome: "permitted"
  });
  return summary;
}
~~~

### 8.3. Boundaries This Example Does Not Automatically Guarantee

1. **loadActorFromRealAuthentication** fetches the actor from the real login session, not from the subject in an impersonation token. If external authentication checks the wrong actor, all subsequent checks fail.
2. **loadRestrictedSession** must verify handle/token, issuer/audience, session ID, revocation, and that the session belongs to the actor. A string handle proves nothing if merely parsed as JSON.
3. **actorMayImpersonate** checks current support grants in scope and mandatory conditions; not a client-sent Boolean.
4. **subjectMayReadOrderSummary** must evaluate RBAC/ABAC/ReBAC/ACL, owner, tenant, object status, and real mandatory DENYs. On PDP error, never treat as PERMIT.
5. **ticketStillAuthorized** must consult an authoritative ticket source and consent/approval policies if needed. A well-formatted ticket ID does not prove a valid ticket.
6. **Resource scope** is tenant-wide in this example; production may narrow to a project or specific orders, requiring membership checks in that scope.
7. **Projection** deliberately omits paymentCardToken and privateNote. Apply field-level rules if even status or createdAt is sensitive for certain order types.
8. **Audit** in the example logs only PERMIT. Production must audit DENY/revoke/session start/end and execution outcomes safely, without requiring denied requests to read unauthorized data.
9. **Audit sink failures** need explicit policy: sensitive actions may require audit success before executing; never execute and silently drop mandatory events.
10. **TOCTOU** remains possible if roles, tickets, sessions, or orders change between check and return. Define snapshots/freshness and corresponding invalidation.
11. **Dependency exceptions** must be converted by the server handler into fail-closed/temporary errors; never fall back to a raw order-reading path.
12. **Code deliberately illustrates read-only.** Allowing writes requires transactions, data validation, SoD, and obligations rather than simply adding an action to the allowlist.

### 8.4. Denied Cases

Unsafe:

~~~typescript
// WRONG: user context from impersonation used across every route.
const effectiveUserId = req.impersonatedUserId ?? req.realUserId;
await payments.release(effectiveUserId, req.body.paymentId);
~~~

Protection must sit at the PEP of the **payment.release** route:

~~~typescript
// Pseudocode: decision from a trusted authorization service.
// Without PERMIT -> do not invoke money movement handler.
const decision = await authorization.check({
  actor: realAuthenticatedActor,
  subject: validatedImpersonationSubjectOrSelf,
  action: "payment.release",
  resource: verifiedPayment,
  impersonationSession: validatedRestrictedSession
});
if (decision !== "PERMIT") {
  throw new Error("access_denied");
}
~~~

In this sample policy, **payment.release is always DENIED while impersonating**, even if the actor is an admin and the target has release permission. Money movement must use real-user or explicitly granted service-authorization workflows, never reusing support sessions.

## 9. SQL: Checking Order Read Permission from a Restricted Session

Suppose the application has:

~~~text
impersonation_sessions(
  id, actor_id, subject_id, tenant_id,
  ticket_id, status, expires_at
)
impersonation_allowed_actions(session_id, action)
support_grants(tenant_id, actor_id, permission, active)
tickets(id, tenant_id, assignee_id, status)
tenant_users(tenant_id, user_id, active)
orders(id, tenant_id, owner_user_id, status, created_at, deleted_at)
order_grants(tenant_id, order_id, principal_id, action, active)
~~~

A query that fetches **only** the summary projection if the session is allowed to call **orders.read_summary** and the target holds an owner relationship or read ACL:

~~~sql
-- $1: verified session identifier, after checking handle/token
-- $2: authenticated real actor ID from server
-- $3: requested order ID (client only selects target object)
SELECT o.id, o.status, o.created_at
FROM impersonation_sessions AS s
JOIN tickets AS t
  ON t.id = s.ticket_id
 AND t.tenant_id = s.tenant_id
 AND t.assignee_id = s.actor_id
 AND t.status = 'open'
JOIN tenant_users AS target_member
  ON target_member.tenant_id = s.tenant_id
 AND target_member.user_id = s.subject_id
 AND target_member.active = TRUE
JOIN tenant_users AS actor_member
  ON actor_member.tenant_id = s.tenant_id
 AND actor_member.user_id = s.actor_id
 AND actor_member.active = TRUE
JOIN orders AS o
  ON o.id = $3
 AND o.tenant_id = s.tenant_id
 AND o.deleted_at IS NULL
WHERE s.id = $1
  AND s.actor_id = $2
  AND s.status = 'active'
  AND s.expires_at > CURRENT_TIMESTAMP
  AND EXISTS (
    SELECT 1
    FROM support_grants AS sg
    WHERE sg.tenant_id = s.tenant_id
      AND sg.actor_id = $2
      AND sg.permission = 'impersonation.start'
      AND sg.active = TRUE
  )
  AND EXISTS (
    SELECT 1
    FROM impersonation_allowed_actions AS aa
    WHERE aa.session_id = s.id
      AND aa.action = 'orders.read_summary'
  )
  AND (
    o.owner_user_id = s.subject_id
    OR EXISTS (
      SELECT 1 FROM order_grants AS og
      WHERE og.tenant_id = o.tenant_id
        AND og.order_id = o.id
        AND og.principal_id = s.subject_id
        AND og.action = 'orders.read_summary'
        AND og.active = TRUE
    )
  );
~~~

This is **educational SQL** evaluating only **one read action** via owner/direct grant. It does not fully model action restriction policies, group/role hierarchies, DENYs, ABAC, consent, target classifications, exception workflows, rate limits, session policy versions, complex ticket policies, or external cache revocations.

**Never use this query as a general authorization engine.** Pair it with a qualified PEP/PDP and appropriate data-access transactions/snapshots. The query intentionally omits sensitive columns, supporting **data minimization**, yet does not guarantee other endpoints are safe.

### 9.1. Do Not Let the Client Choose the Action in SQL

Wrong:

~~~typescript
// WRONG: client sets action=orders.read_summary for an export route.
const permittedAction = request.body.action;
~~~

Right in principle:

~~~typescript
// Route handler fixes the action from the defined operation.
const permittedAction = "orders.export";
// Session has only orders.read_summary -> DENY before exporting.
~~~

Checks must sit **on the route/handler actually executing the action**. A query containing a permission string proves nothing if another endpoint skips the check.

## 10. Policies for Writes and Side Effects

Not all impersonation must be strictly read-only, yet **writes should be blocked by default**. If the product genuinely needs support write operations, define **very narrow actions**:

- **ui.preferences.reset_layout**: resets layout only, alters no security or assets.
- **draft.comment.add_support_note**: adds only a comment clearly tagged "by support", never impersonating user authorship.
- **support.resend_non_sensitive_notice**: must verify recipient, notice type, rate limits, and contain no secrets.

Do not expose a generic **profile.update** if the payload can alter email, MFA, role, or owner. Separate endpoints and explicit writable property schemas.

### 10.1. Writes Must Preserve the Real Actor in History

If support modifies data for a target in a workflow, the record must not store only:

~~~text
updatedBy = usr-an
~~~

Preserve **actor=sup-binh**, **onBehalfOf=usr-an**, session/ticket ID, scope, and timestamp. If an existing `updatedBy` field serves UI display, define how it renders so accountability is never misattributed to the target.

### 10.2. Never Let Support Escalate Privileges via Mutation

A support agent allowed to read settings calls the API:

~~~json
{
  "profile": {
    "displayName": "An",
    "role": "tenant_admin",
    "mfaEnabled": false
  }
}
~~~

If the endpoint mass-assigns the whole object, **profile.update** can indirectly grant admin or weaken security. Require **field allowlists**, per-property authorization, transaction policies, and rejecting entire payloads containing unauthorized fields.

### 10.3. SoD and Finance

A target having permission to approve or release payments **must not let support execute it on their behalf** during an impersonation session, because that breaks maker–checker, business signatures, and accountability. Where automated payment workflows exist, use dedicated authorized services/workflows with approval controls—never disguised as the user.

## 11. Exports, Signed URLs, and Actions Outliving the Session

A subtle flaw: the impersonation session has only minutes left, yet the actor invokes an action creating a **long-lived capability**.

Example:

~~~text
imp-903: expires after 10 minutes
  -> POST /reports/export
     -> job scheduled for tomorrow
     -> file download URL valid for 7 days
~~~

If the job uses all of the target's privileges or saves sensitive results, session expiry **fails to stop the impact**.

### 11.1. Operations to Treat as Privileged

| Action | Why Dangerous | Sample Policy |
| --- | --- | --- |
| CSV/Excel/PDF export | Concentrates many objects/sensitive fields | DENY by default |
| Backup/snapshot | Creates hard-to-revoke copies | DENY |
| Generate signed URL | Capability usable after session closes | DENY or ultra-narrow URL with separate audit |
| Create API key / OAuth grant | Privileges outlive the session | Hard DENY |
| Create webhook/integration | Ongoing exfiltration over time | Hard DENY |
| Schedule report/email | Data delivered later | DENY or separate recipient/expiry policy |
| Bulk download/share | Amplifies data and scope | DENY by default |
| Change notification recipient | Can redirect data to attacker | DENY |
| Start background job | Worker may skip action restrictions | DENY jobs outside allowlist; verify at runtime |

If a valid read task is queued for system performance, the payload must carry **provenance**, session/purpose/action, and permissions must be rechecked **at execution time per contract**. Never turn a session handle into an "unlimited delegation".

### 11.2. Service Principals and Confused Deputy

Suppose **svc-report-worker** holds technical privileges to read all tenants for reporting. Sup-binh creates a job in usr-an's context, yet the job carries only:

~~~json
{
  "initiatedBy": "usr-an",
  "tenantId": "north",
  "reportId": "all-customers"
}
~~~

The worker does not know the real actor or that the request originated from an impersonation session. It may use its broad service permissions to export data sup-binh was forbidden to request—a classic **confused deputy**.

Store and verify:

~~~text
actor = support:sup-binh
subject = user:usr-an
impersonationSession = imp-903
requestedAction = report.export
tenant/resource scope = north / verified resources
decision = DENY if action not in allowlist
~~~

**Operational worker identities never create business permissions.** If a worker must act on a real user's behalf, require an explicitly issued delegation/capability with exact action, scope, duration, recipient, and revocation mechanism.

## 12. Tenant, Object, and Attribute Scope Must Never Be Widened

Impersonation must not let someone permitted to view north's screen access south's orders.

~~~text
Session:
  actor = sup-binh
  target = usr-an
  tenant = north
  allowedAction = orders.read_summary

Client:
  GET /api/tenants/north/orders/order-south-99
  X-Resource-Tenant: north

Database:
  order-south-99.tenantId = south

Result: DENY
~~~

Verify the **actual resource tenant** and target's real membership/grants. Paths/headers/bodies are not authoritative decision sources.

### 12.1. Object-Level and Field-Level

A user may read **order-81** yet not **paymentCardToken**. A session may also impose stricter limits than the target.

~~~text
Object-level: target may read order-81.
Session action: orders.read_summary only.
Field projection: id, status, createdAt only.

Returned: id, status, createdAt.
Must not return: paymentCardToken, privateNote, fullAddress.
~~~

Avoid **returning raw ORM entities**, even if the UI uses only a few fields. Adding a new column in the database must never automatically expose new data in support APIs.

### 12.2. Search, Filter, and Count

If a user cannot view certain objects, never use **global totalHits, facets, or autocomplete** to reveal them. Even for permitted objects, a support session may allow **orders.list** without allowing **orders.export**.

Search must apply server-generated scope filters first, then enforce projection, counts/facets, and displayed metadata per policy. Never compute aggregates over raw cross-tenant data and filter items only at the end.

### 12.3. Moving Resources or Changing Target Permissions Mid-Session

If order-81 moves to another project, the target is removed from a group, or tenant membership is revoked, old decisions may no longer hold. Recheck current metadata/permissions per SLA rather than trusting a session-start PERMIT.

## 13. Browsers, Tokens, CORS/CSRF, and Session Switching

Action restrictions must be enforced server-side, yet browser implementation still matters.

### 13.1. Separate Sessions Without Overwriting Normal Identity

A sound design does not replace support's login session with the target's session. Use:

- Tab/window with clear context indicator **"Acting for usr-an"**.
- Dedicated session/cookie or token **bound to the real actor**, with issuer/audience and expiry.
- PEP able to distinguish normal actor requests from impersonated requests.
- **Stop impersonating** mechanism ending the session, revoking handles, and returning to the real actor.
- Disallow using restricted tokens to call endpoints requiring a **normal authenticated user** with target privileges.

**Never trust UI banners as security boundaries.** Banners reduce operator mistakes and increase transparency; APIs must still validate real sessions.

### 13.2. Session Fixation and Token Replay

Risks:

- Reusing a client-chosen or guessable session ID.
- Stolen impersonation token used outside the actor's browser/context.
- Sharing tokens between two support agents.
- Replaying tokens after the actor loses roles or the ticket closes.
- Using a support handle against a service with a different audience.
- CSRF leveraging cookies to invoke state-changing endpoints.

Controls:

1. Generate strong random session IDs and protect transport over TLS.
2. Bind server-side sessions to actor/subject/tenant/action/expiry and verify on every request.
3. For signed tokens, verify issuer, audience, signature, expiry, purpose, and session/revocation state.
4. Use appropriate **Secure, HttpOnly, SameSite** cookies and CSRF protections for state-changing requests.
5. Mitigate XSS, logging, and referer leaks; never put restricted tokens in URLs or logs.
6. Enforce policy-based revocation/rotation, step-up MFA on start, and block nested impersonation by default.

**Proof of possession, token binding, or device-bound sessions** can provide extra layers if supported, but never replace PEP checks of actor/session/action.

### 13.3. Never Confuse Support with Self-Service

If a support session calls **account.password.change**, the system might see usr-an as effective principal and assume the user is requesting it themselves. Pass **impersonation context** down to the identity/credential layer so all self-service security endpoints can still reject support sessions.

Self-service flows changing MFA, email, recovery codes, passkeys, or OAuth consent must distinguish **real user requests from impersonation sessions**. Never let target permissions substitute for proof that the user directly confirmed the action.

## 14. Policy Structure for Action Restrictions

An illustrative policy:

~~~yaml
# Educational syntax, not specific to a particular engine.
policyId: impersonation-support-v8
mode: support-impersonation
actorRequirement:
  permission: impersonation.start
  mfa: step-up-required
  assignedTicket: required
subjectRequirement:
  active: true
  tenantMembership: required
scope:
  tenant: verified
  resource: authorized-by-target
lifetime:
  maxMinutes: 10
  idleTimeoutMinutes: 3
allowedActions:
  - orders.list
  - orders.read_summary
  - ui.preferences.read
mandatoryDeniedActions:
  - payment.approve
  - payment.release
  - account.mfa.disable
  - credential.reset
  - roles.assign
  - impersonation.extend
  - impersonation.start
  - export.any
onUnknownAction: DENY
onMissingPolicyInput: INDETERMINATE
audit:
  actorAndSubject: required
  startAndEnd: required
  eachProtectedAction: required
~~~

**A policy file does not replace enforcement.** Map the action catalog to every endpoint/GraphQL resolver/service method and test all execution paths.

### 14.1. Policy Combining and Hard Deny

If the target PDP returns PERMIT while the impersonation guard returns DENY, the final decision **must be DENY**. Never let a **permit-overrides** rule in a policy engine accidentally bypass a hard deny.

You can implement a **mandatory guard** at the PEP (deny when impersonating if the action is outside the allowlist) and query the target PDP only after passing that barrier. If a policy engine merges both tiers, test precedence under the engine's exact semantics.

### 14.2. Indeterminate Cases

| Condition | Handling |
| --- | --- |
| Session missing or revoked | DENY |
| Session expired | DENY |
| Actor account locked | DENY |
| Target outside tenant | DENY |
| Ticket service times out | INDETERMINATE → do not execute |
| PDP fails to return trusted decision | INDETERMINATE → do not execute |
| Newly added unclassified action | DENY |
| Resource tenant cannot be loaded | INDETERMINATE → do not execute |
| Incompatible policy version | Do not reuse old PERMIT; refresh/reject |
| Mandatory audit cannot be guaranteed | Fail closed or use durable outbox per policy |

**Deny by default does not mean blindly returning 403 for every error.** Servers can return 503 when authorization systems fail, yet still **must not execute side effects or disclose data**.

## 15. TOCTOU, Consistency, and Revocation

A race:

~~~text
t0  sup-binh has session imp-903, ticket open.
t1  API evaluates PERMIT orders.read_summary.
t2  Ticket closes or actor's impersonation.start is revoked.
t3  API still returns data or a worker keeps processing.
~~~

Define the **revocation timing commitment**: must new requests starting after revocation DENY? Must sensitive actions block immediately upon revoke commit? A single check at t1 does not eliminate races between check and t3.

Strategies:

| Technique | Strength | Limitation |
| --- | --- | --- |
| **Session store + revoke flag** | Centralized revocation | Requires online lookup or cache freshness |
| **Authz/session epoch** | Detects policy/grant changes | PEP must check sufficiently fresh epoch |
| **Short-lived tokens** | Shrinks stale-token window | Does not provide immediate revocation alone |
| **Event invalidation** | Syncs caches and workers | Delay/retry exists; needs outbox/reconcile |
| **Online PDP recheck** | Uses current permissions | Races can still occur post-recheck |
| **Transaction/version** | Protects resource state at commit | Does not lock grants in external systems |
| **Queue reauthorization** | Stops jobs after target/actor loses rights | Must define enqueue vs. execution evaluation |

Never claim **immediate revocation** if policy guarantees only eventual consistency or tokens live for minutes.

### 15.1. Decision Caches Must Include Actor and Target

Wrong caching:

~~~text
cache["orders.read_summary:order-81"] = PERMIT
cache["usr-an"] = fullUserRights
~~~

Data must be keyed/bound by:

~~~text
actorId, subjectId, impersonationSessionId,
action, resourceId, tenantId, scope, projection,
policyVersion, sessionVersion, targetAuthzEpoch,
actorGrantEpoch, relevantABACContext
~~~

Detailed cache keys **do not solve revocation on their own**. Pair them with proper TTLs, invalidation, and revalidation. Never serve a real user's cached rich response to support when impersonation's field projection is narrower.

### 15.2. Session Cleanup

On stop/expiration:

- Revoke the session handle and all associated refresh capabilities.
- Invalidate authorization/projection caches as needed.
- Cancel or re-evaluate pending jobs spawned from the session.
- Bound lifespans of issued signed URLs or assets per policy.
- End UI context and display the real actor.
- Audit end reason, timestamp, and executed actions.

Deleting a session **does not retract already-downloaded files, sent emails, or external copies**. Hence block/restrict actions creating hard-to-revoke artifacts from the start.

## 16. Auditing: Knowing Who Actually Acted

An audit log recording only **userId=usr-an** misattributes sup-binh's actions to the target. Audits must preserve **both identities** and the permission context:

~~~json
{
  "eventId": "audit-imp-771",
  "requestId": "req-2049-19",
  "timestamp": "2026-11-28T12:13:02Z",
  "sessionId": "imp-903",
  "actorPrincipalId": "sup-binh",
  "subjectPrincipalId": "usr-an",
  "actorType": "support_user",
  "action": "orders.read_summary",
  "resourceType": "order",
  "resourceId": "order-81",
  "resourceTenantId": "north",
  "ticketId": "TCK-2049",
  "purpose": "reproduce-orders-list-bug",
  "impersonationPolicyVersion": "imp-policy-v8",
  "authorizationDecision": "PERMIT",
  "enforcementOutcome": "allowed",
  "executionOutcome": "response_sent",
  "projection": "order_summary"
}
~~~

This is an example, not a mandatory logging schema. Real systems must distinguish:

- **Session creation**: who opened it, which target, which tenant/ticket, approval, and action limits.
- **Request decision**: action, object, context, policy, actor, subject, PERMIT/DENY/INDETERMINATE.
- **Execution outcome**: data returned, mutation committed, job enqueued, or request blocked.
- **Session end**: timeout, manual stop, actor revoked, or ticket closed.
- **Exception/break-glass**: approver, reason, scope, duration, and post-review.

**PERMIT does not mean the action succeeded.** If a transaction rolls back or a response is never sent, the audit must reflect the actual outcome. Conversely, DENY followed by side effects indicates a severe defect to investigate.

### 16.1. Never Log Secrets or Out-of-Scope Data

Do not log access/refresh tokens, OTPs, recovery codes, payment cards, privateNote contents, or full request bodies solely to prove impersonation. Audits are sensitive data: restrict readers, enforce retention, encrypt at rest/in transit, and partition by tenant.

Logging just **field names or projection types** may suffice to audit reads; if values must be stored, isolate them in a strictly authorized store with clear justification.

### 16.2. How Should Support Operations Be Displayed?

In activity history UI, display:

~~~text
Order 81 was viewed by support agent sup-binh
under usr-an's context, for ticket TCK-2049.
~~~

Never collapse to **"usr-an viewed"** if that obscures the accountable party. If a write is permitted, distinguish **updatedByActor** and **onBehalfOfSubject** rather than overwriting the real person's trail.

### 16.3. Metrics and Alerts

| Metric/Signal | Purpose |
| --- | --- |
| **impersonation_sessions_started_total** | Support sessions issued per policy/tenant |
| **impersonation_sessions_denied_total** | Denied session start requests |
| **impersonation_action_denied_total** | Actions blocked inside sessions |
| **impersonation_hard_deny_attempt_total** | Attempts to invoke credential/finance/admin actions |
| **impersonation_cross_tenant_denied_total** | Attempts to access resources outside tenant |
| **impersonation_session_expired_total** | Sessions expired normally |
| **impersonation_revocation_lag_seconds** | Revocation propagation delay to enforcement points |
| **impersonation_missing_audit_total** | Actions missing mandatory audits |
| **impersonation_policy_mismatch_total** | Incompatible policy/session versions |
| **impersonation_sensitive_projection_block_total** | Blocked fields outside projection |
| **impersonation_nested_attempt_total** | Attempts to nest sessions or switch targets |
| **impersonation_worker_bypass_total** | Jobs/workers lacking provenance or skipping restrictions |
| **impersonation_unusual_activity_total** | Out-of-scope or anomalous-rate behavior per monitoring rules |

Never put userId, ticketId, resourceId, or personal data in high-cardinality metric labels. Detailed traces belong in protected audit logs.

Alerts require context validation. Many DENYs do not automatically prove malicious intent; the UI might hit an unsupported route or a session expired. However, a read-only session attempting **payment.release** or **roles.assign** warrants systematic investigation.

## 17. Comprehensive Testing of Bypass Paths

A system with solid REST guards can still be bypassed via secondary paths:

- **GraphQL mutations:** fields/resolvers skip impersonation checks.
- **Legacy API versions:** old routes unaware of impersonation context.
- **Bulk APIs:** checks only the first item then processes the whole list.
- **Export/report services:** workers operate with broad technical privileges.
- **Direct file storage:** signed URLs bypass session verification.
- **OAuth/API key creation:** mints capabilities outliving the session.
- **Webhooks/integrations:** alters data-delivery endpoints.
- **Audit console:** support views target data/metadata not granted by action policy.
- **CSRF/XSS:** attacker abuses a restricted session to invoke other actions.
- **Nested impersonation:** impersonating target then starting another impersonation as target.
- **Client-side role checks:** backend relies on disabled UI buttons as authorization.
- **Mass assignment:** endpoints let profile.update modify email/MFA/role.
- **Role caches:** stale tokens carry revoked support or target permissions.
- **Cross-tenant ID guessing:** object endpoints omit real tenant verification.
- **Job retries:** workers skip permission checks assuming prior approval.

Every path must map to explicit actions or share a **trusted authorization boundary**. No route is "trusted by default" merely because it sits on an internal network.

### 17.1. Comparing Self-Service vs. Impersonation Requests

The same **GET /orders/order-81** endpoint can run under two contexts:

~~~text
Normal session:
  realUser = usr-an
  impersonation = false
  orders.read_summary = PERMIT

Support impersonation:
  realActor = sup-binh
  subject = usr-an
  impersonation = true
  sessionAllows(orders.read_summary) = true
  subjectAllows(order-81) = true
  => may PERMIT

Support impersonation on payment.release:
  realActor = sup-binh
  subject = usr-an
  impersonation = true
  mandatoryDeny(payment.release) = true
  => DENY
~~~

Decisions must depend on **session type** and actor provenance; never just swap userId and run the standard guard.

## 18. Action Restrictions Test Matrix

Test data:

- Tenants **north** and **south**.
- Support actor **sup-binh** authorized to support target **usr-an** in north under ticket **TCK-2049**.
- Another support actor **sup-chi** lacks permission to impersonate usr-an.
- usr-an can read **order-81** in north; **order-s-99** belongs to south.
- Target usr-an's roles include sensitive actions like payment.release, which the support session **must not** use.
- Session **imp-903** allows **orders.list, orders.read_summary, ui.preferences.read**; 10-minute lifetime and revocable.
- Includes REST, GraphQL, export workers, search index, file storage, and audit.

| Scenario | Expected Outcome |
| --- | --- |
| Sup-binh has start permission, open ticket, step-up MFA | Can create narrow session |
| Sup-chi tries using sup-binh's ticket | Cannot open session |
| Ticket closed or no longer assigned to actor | DENY start and subsequent requests per policy |
| Actor fails MFA/step-up | DENY |
| Target inactive or no longer in tenant | DENY |
| Target in south, actor has only north support scope | DENY |
| Actor alters targetId in body from usr-an to admin | DENY |
| Actor impersonates a policy-prohibited security admin | DENY |
| Actor is tenant admin without impersonation.start | DENY |
| Session allowlist includes orders.read_summary and target can view order-81 | May PERMIT |
| Target cannot view another order in north | DENY per object permission |
| Real order belongs to south while URL/header says north | DENY per real tenant |
| Actor calls orders.update in read-only session | DENY |
| Target has payment.release yet session forbids it | DENY |
| Target has self-service mfa.disable while actor impersonates | DENY |
| Actor tries password.change, recoveryCode.view, api_key.create | DENY |
| Actor calls roles.assign/owner.transfer | DENY |
| Actor calls orders.export passing client-sent action=orders.list | Server resolves export, DENY |
| New action added to API, absent from allowlist | DENY |
| POST only updates explicitly allowed UI layout | May PERMIT if truly no security/business data change |
| GET returns long-lived signed URL | Disallow merely for being GET; DENY or separate capability policy |
| GraphQL mutation sets payment status APPROVED | DENY |
| PATCH profile includes role=admin or mfaEnabled=false | DENY, do not commit unauthorized fields |
| Search facets/counts include out-of-scope data | Never leak raw aggregations |
| API returns paymentCardToken in order summary | Field projection must block |
| Entity adds privateNote while DTO stays allowlisted | Never auto-expose new fields |
| Session revoked then request replayed | DENY |
| Token unexpired yet actor's support role revoked | DENY per SLA/revalidation |
| Ticket closed after session started | Cannot rely on closed ticket beyond freshness bounds |
| Session expired at exact expiresAt | DENY |
| Client edits expiresAt or allowedActions in local storage | No effect on server policy |
| Client transfers sup-binh's handle to sup-chi | DENY actor binding |
| Client uses support handle on wrong audience service | DENY |
| Client opens nested impersonation from active session | DENY |
| Client calls impersonation.extend under target context | DENY |
| Browser logs out then replays restricted token | Blocked by revocation/session state |
| CSRF against mutation route | CSRF defenses and action restrictions both apply |
| Job queued while session active, runs post-expiry | Blocked or uses explicit delegation per policy |
| Report worker holds all-tenants rights, lacks actor provenance | Cannot use service grant for target |
| Signed URL outlives session | Governed by URL/TTL/revocation policy; never claim auto-vanishing |
| Bulk request includes order-81 and order-s-99 | Check permissions/scope per item; no cross-tenant access |
| Session store/PDP/ticket service times out | INDETERMINATE/fail closed |
| Target's cached PERMIT reused for support rich projection | Never return fields outside session scope |
| Sup-binh's cache reused for sup-chi | Never mix actors |
| North cache reused for south | Never mix tenants |
| Order moved to another project mid-session | Revalidate scope/resource per policy |
| Audit lists only usr-an without sup-binh | Test catches missing actor attribution |
| Audit records PERMIT while real action is export | Test catches action mapping mismatch |
| DENY yet DB committed mutation | Test catches PEP bypass |
| UI hides Delete while legacy REST still deletes | Integration test blocks flaw |
| Support creates OAuth grant and uses it post-session | Disallow creating grants from impersonation |
| Actor tries pointing webhook to personal email | DENY absent permitted action/workflow |

**Do not test only the allowlist check function.** Run tests against real APIs/PEPs, verifying responses, database state, audits, tokens/cookies, queues, caches, file storage, and secondary paths.

### 18.1. Core Invariants

~~~text
For every protected request using impersonation:
  real actor must be authenticated;
  session must bind exact actor, subject, tenant;
  action must be in allowlist;
  action must not be in mandatory DENY;
  actor remains authorized to impersonate target;
  subject remains authorized for action on real object;
  tenant/object/field/context satisfy policy;
  no mandatory input is unknown;
  audit preserves both actor and subject.
~~~

For any DENIED action, the execution-level invariant is **zero protected side effects**, not merely returning HTTP 403.

### 18.2. Concurrency and Revocation Testing

Run concurrently:

~~~text
Request A: support reading order-81.
Request B: admin revoking session imp-903.

Verify:
  requests starting after revoke commit must DENY per commitment.
  requests started before revoke obey published consistency guarantees.
  No unauthorized new jobs are spawned.
~~~

Test actor role revocation, target permission revocation, ticket closure, and moving an order across tenants/projects. If the system only provides eventual consistency, measure stale-PERMIT latency and set acceptable thresholds; never claim zero staleness without proof.

## 19. Case Study Exercise: Support Impersonation Turned Into Data Exfiltration Path

**Context:** A SaaS company has tenants **atlas** and **nova**.

- User **An** belongs to atlas and can view orders and export her team's customer data.
- Agent **Binh** is support in atlas, granted an impersonation session for An under ticket **TCK-884** solely to inspect an order-list bug.
- Session allows **orders.list** and **orders.read_summary**, valid for 10 minutes.
- An is a finance approver in a workspace; that role grants **payment.approve** in normal sessions.
- An endpoint **GET /orders/export-url** returns a 24-hour signed URL to download CSV.
- GraphQL has an **order.update** mutation that does not check impersonation.
- A worker service **svc-report** reads all tenants to run reports.
- UI shows an "Acting as An" banner and hides Export/Approve buttons.
- Backend currently sets **currentUserId = An** and runs standard RBAC guards.
- Audits log only **userId=An**.
- Binh tries opening an order in nova by editing the URL to atlas/order-nova-17.
- The ticket closes before the 10-minute session expires.

**Questions:**

1. What is wrong with setting currentUserId to An?
2. Why are the banner and hidden Export button insufficient protection?
3. Can Binh use An's **payment.approve** permission? Why or why not?
4. Can a GET endpoint returning a 24-hour signed URL be treated as a harmless read?
5. Which action should the API map the export-url endpoint to?
6. Why does GraphQL order.update need explicit impersonation checks?
7. Binh changes the URL tenant to atlas while the real object sits in nova; what should the server do?
8. If worker svc-report has system-wide permissions, can it export on Binh's behalf?
9. When the ticket closes, how should subsequent requests be handled?
10. If a signed URL was already issued, does stopping impersonation automatically revoke it?
11. Which identities and attributes should audits store?
12. If An loses orders.read_summary mid-session, can Binh keep reading?
13. What if Binh passes action=orders.list in the body of a payment.approve request?
14. Why does target having export permission not mean the support session may export?
15. Which negative tests should be prioritized to prove the action allowlist cannot be bypassed?

**Solution Hints:**

1. It erases the real actor's identity, drops session action restrictions, and risks granting all of An's permissions to Binh.
2. UI is only presentation; REST/GraphQL/CLI can be called directly. PEP must block server-side.
3. **No**, because payment.approve is outside the session allowlist / in hard deny, even if An holds the grant in normal sessions.
4. **No**; signed URLs remain usable post-expiry and contain bulk CSVs. Requires a dedicated action like orders.export and capability policy.
5. Server maps to **orders.export** or **orders.export_link.create**, never trusting client-declared actions.
6. Every mutation path must enforce the exact same server authorization, not just REST guards.
7. Based on the object's real tenant: **DENY**, never trusting paths/headers.
8. **No**. Workers must verify actor, subject, session, and delegated scope to avoid confused deputy.
9. Per policy, ticket closure renders the session ineligible; new requests must DENY/revoke within guaranteed freshness.
10. **Not automatically** if the URL is an independent bearer capability; manage via URL TTL/revocation and avoid issuing it in the first place.
11. Actor Binh, subject An, ticket/session, tenant/resource, action, policy version, decision, enforcement, and execution outcome.
12. No if target permissions were revoked per SLA; impersonation cannot exceed target rights.
13. Server derives the real endpoint action as payment.approve and DENYs.
14. Impersonation's action set is an **additional restriction**. Target permissions act solely as an upper bound.
15. Test export URLs, GraphQL mutations, payment actions, cross-tenant, role/credential changes, worker queues, expired/revoked sessions, action spoofing, rich projections, and audit attribution.

## 20. Action Restrictions Implementation Checklist

- [ ] Define real actor, subject, effective principal, session, tenant, purpose, and ticket as distinct concepts.
- [ ] Check **impersonation.start** separately from permission to invoke each action in the session.
- [ ] Actor logs in with own account, never using target's password/OTP/session cookies.
- [ ] Session actor/target/tenant and scope bound and verified server-side.
- [ ] Minimal purpose-scoped action allowlist; unknown actions denied by default.
- [ ] Mandatory hard denies for credentials, MFA, admin, money movement, audit tampering, and high-risk actions.
- [ ] Target permissions on the real resource still verified by PDP on every protected action.
- [ ] Authorization scoped by tenant/object/field; never trust client-paired resourceId–tenantId.
- [ ] Data projections for read, search, count, facet, and snippet APIs follow policy.
- [ ] Restrict exports, signed URLs, OAuth grants, webhooks, and jobs with effects outliving the session.
- [ ] PEP determines action from endpoint/handler, never from client-declared body actions.
- [ ] Sessions have short expiry, valid ticket/purpose, MFA/step-up, and revocation mechanisms.
- [ ] Tokens/handles verify actor binding, issuer/audience, expiry, revocation, and policy version.
- [ ] Block nested impersonation, target switching, and self-extending sessions.
- [ ] Browser UI indicates impersonation mode without using UI as a security boundary.
- [ ] REST, GraphQL, batch, export, workers, CLI, webhooks, and storage all enforce restrictions.
- [ ] Block mass assignment into roles, owners, security settings, and workflow history.
- [ ] Caches/permissions carry full actor–subject–session–action–resource–version keys or revalidate properly.
- [ ] Every action audits actor, target, scope, decision, and execution outcome.
- [ ] Fail-closed policy when session/PIP/PDP/ticket source errors or lacks data.
- [ ] Tests cover cross-tenant, API bypasses, capability-minting GETs, revocation races, worker delegation, and sensitive projections.
- [ ] Session revocation is not confused with retracting exported copies/files; limit long-lived consequences by design.

## Takeaways

**Action restrictions are a mandatory guardrail ensuring impersonation serves support without turning into full user privileges.** Every request must keep **real actor and target separate**, verify **actor is allowed to impersonate**, **target has permission on the resource**, **action is in a narrow allowlist**, **tenant/object/field/context satisfy policy**, and **no hard DENY applies**. Actions involving **money, credentials, MFA, roles, exports, long-lived sharing, or self-extending sessions** must be blocked or routed through separate privileged workflows, never relying solely on target rights. **Server-side PEP enforcement, short revocable sessions, dual-identity auditing, async task controls, and negative tests** ensure deny-by-default/fail-closed behavior even when UI, caches, or secondary APIs are invoked directly.
