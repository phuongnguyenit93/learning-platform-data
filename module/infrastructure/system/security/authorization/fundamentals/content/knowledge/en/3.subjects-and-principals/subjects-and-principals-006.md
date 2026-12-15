# Impersonated Subject — Represented Subjects in Authorization

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what an **impersonated subject** is and distinguish **the actual operating party (actor)** from **the party on whose behalf the system is acting (effective subject)**.
2. Differentiate controlled impersonation from normal login, delegation, and unauthorized identity spoofing.
3. Describe how to evaluate permissions using **subject, action, resource, and context** during an impersonation session, combining RBAC, ABAC, object-level, and tenant permissions.
4. Design server-side checks that never exceed the permissions of the actor, the represented user, or the impersonation session scope.
5. Design audit trails and test against spoofing, privilege escalation, cross-tenant access, and execution of sensitive operations.

## 1. Who Is the Impersonated Subject?

In authorization, an **impersonated subject** is the **target identity used as the effective subject** when another person or service performs actions on behalf of that identity. This feature is commonly called *impersonation*, *act as*, or *switch user*.

Example in a multi-tenant customer support application:

- Support agent **An** logs in with An's own account to reproduce a display issue experienced by customer **Bình**.
- The system allows An to open a time-limited **impersonation session for Bình** to view tickets Bình is permitted to see.
- When reading ticket `TK-42`, the **actor** is An, while the **effective subject** used to evaluate ticket read permissions may be Bình.
- The server must still retain proof that **An is the actual requester**. Actions must never be recorded as if Bình logged in and performed them directly.

Core distinction: **the impersonated subject is not the party that proved ownership of the current login session**. It is an identity that an authenticated actor is permitted to represent under an explicit policy.

### Easily Confused Concepts

| Concept | Meaning in the Scenario Above | What Permissions Can It Grant? |
| --- | --- | --- |
| **Authenticated principal** | Identity holding authentication proof in the current session: **An** | Proves who is actually connected; checks permission to start/use impersonation |
| **Actor / original subject** | Party actually initiating the operation: **An** | Checks whether *act as* is allowed; attached to audit logs |
| **Impersonated / effective subject** | Identity on whose behalf the action runs: **Bình** | Evaluates Bình's business permissions on the ticket |
| **Action** | `ticket.read` | Identifies the exact requested operation |
| **Resource** | Ticket `TK-42` belonging to tenant `T-A` | Identifies the object and scope to protect |
| **Context** | Unexpired impersonation session, matching tenant, approved request, valid step-up authentication | Constrains time, purpose, scope, and allowed conditions |

The term **principal** usually refers to the authenticated entity, though naming conventions vary across libraries and protocols. A token passed downstream to a service might carry Bình's effective identity; therefore, the design must **preserve the original actor identity separately** across the entire service chain rather than relying on an ambiguous `userId` field to guess who actually performed the action.

### How Does Impersonation Differ from Delegation?

| Mechanism | Nature | What Must Be Checked |
| --- | --- | --- |
| Normal login | An acts as An | Policies for An |
| **Approved impersonation** | An is allowed to act *as Bình* within a defined scope | An's *act as* permission **and** Bình's business permissions **and** session scope |
| **Delegation / on-behalf-of** | Bình actively or via workflow grants An/a service a delegated set of permissions | Delegation proof, scope, expiration, and policies for all parties |
| Unauthorized spoofing | An claims to be Bình by tampering with headers/tokens/IDs or hijacking a session | Must be denied; this is an authentication or authorization vulnerability |

Terminology overlaps in practice: some platforms call a delegation flow impersonation or vice versa. What matters is the **defined trust model and authorization conditions**, not just API names.

## 2. Why Do Systems Need an Impersonated Subject?

Legitimate use cases include:

- **Technical support:** reproducing user experiences and investigating permission or UI display bugs.
- **Workflow-authorized assisted operations:** staff with approval performing a limited action when a customer cannot complete it themselves.
- **Controlled administrative workflows:** administrators verifying policies from another member's perspective within an organization.
- **Services acting on behalf of users:** a job or service using delegated representation with explicit scope to carry out an authorized task.

Support needs do not imply every operation of the target account is permitted. For example, a support agent may be allowed to view Bình's ticket UI, yet **must not** change passwords, generate API tokens, delete data, transfer funds, grant admin roles, or view sensitive secrets merely because they are in *act as* mode.

A safe design is to **define an allowlist of operations permitted during an impersonation session** and deny all actions outside that list. Privileged operations—especially irreversible ones or those creating new permissions—should have separate policies or require additional approval workflows.

## 3. Decision Formula During an Impersonation Session

For a direct request, the system evaluates:

~~~text
authorize(subject, action, resource, context) -> Permit / Deny
~~~

With impersonation, at least **two decision layers** are needed, plus session boundaries:

~~~text
1. Is actor permitted to impersonate target in this context?
2. Is target permitted to perform action on this resource?
3. Does the impersonation session permit this action/resource/context?

Final Permit = (1) AND (2) AND (3)
~~~

This condition is an **intersection** model suited for constrained support flows. Some products use different *delegated rights* models, but such exceptions must be expressed as separately approved and tested policies; never automatically take the **union** of An's and Bình's permission sets.

### Concrete Example

Suppose:

- **An** has role `support_agent` and `active` membership in tenant `T-A`.
- **Bình** is an `active` user in `T-A`, owner of ticket `TK-42`.
- There is an approved support case `CASE-19`; An has completed step-up authentication.
- The impersonation session for Bình allows only `ticket.read` on **normal tickets** in `T-A`, valid for 15 minutes.

| An's Request in Impersonation Session | Decision | Explanation |
| --- | --- | --- |
| Read `TK-42` owned by Bình, tenant `T-A`, normal classification | **Permit** | Valid actor, Bình can read it, and session scope permits it |
| Update `TK-42` | **Deny** | Scope only includes `ticket.read` |
| Read `TK-99` belonging to tenant `T-B` | **Deny** | Exceeds tenant scope |
| Read `TK-77` owned by someone else that Bình cannot view | **Deny** | Target lacks permission on the resource |
| Read Bình's sensitive ticket | **Deny** | Resource classification is outside session scope |
| Read `TK-42` after session expiration | **Deny** | Context is no longer satisfied |
| Perform `user.role.grant` | **Deny** | Not in the allowed actions list |

Even if An holds broad administrative permissions, an “act as Bình” session must still be bounded by the session's policy. Conversely, if Bình has permission to view a ticket but An is not authorized to open an impersonation session, the decision must also be **Deny**.

### Do Not Collapse Both Identities into One `userId`

A useful request context model:

~~~json
{
  "authenticatedActorId": "user-an",
  "effectiveSubjectId": "user-binh",
  "impersonationSessionId": "imp-7f2",
  "tenantId": "T-A",
  "action": "ticket.read",
  "resourceId": "TK-42"
}
~~~

This represents **internal context after server verification**, **not** JSON that a client may self-assert to gain access. Only `resourceId` or an opaque session identifier may come from the request; identities, scope, and approval status must come from the login session and trusted storage.

## 4. Lifecycle of a Secure Impersonation Session

~~~mermaid
flowchart TD
    A["Actor logs in with real account"] --> B["Request to impersonate target"]
    B --> C["Check role, tenant, reason, approval, and step-up"]
    C --> D{"Allowed to start?"}
    D -->|No| E["Deny and audit"]
    D -->|Yes| F["Server creates short-lived scoped session"]
    F --> G["Actor calls API with session identifier"]
    G --> H["Server verifies actor, target, TTL, revocation, and scope"]
    H --> I["Resolve resource and check effective subject permissions"]
    I --> J{"Final Permit?"}
    J -->|No| E
    J -->|Yes| K["Execute action within allowed scope"]
    K --> L["Audit actor + target + resource + result"]
    L --> M["End/expire/revoke session"]
~~~

### Step 1 — Starting the Session

The server authenticates the **actual actor** and checks permission to start an impersonation session. An example policy might require:

1. Actor is an active support agent in the **exact tenant**.
2. Target exists, is active, and belongs to the approved tenant.
3. There is a support ticket with a clear purpose, an active status permitting work, and appropriate approval.
4. Actor recently completed step-up authentication if risk requires it.
5. Scope covers only `ticket.read`, tenant `T-A`, normal-classification resources, with a short expiration.

Never implement `POST /impersonate?userId=...` such that any logged-in user can pick an arbitrary account. The initiation API must check *who is allowed to impersonate whom, for what purpose, and within what scope*.

### Step 2 — Preserving the Original Identity

The server issues a **dedicated impersonation session/credential** or stores session state server-side, immutably bound to the actor, target, tenant, scope, expiration timestamp, and approval workflow ID. Tokens should be signed/verified, restricted by *audience* and intended usage; if using opaque session IDs, state and revocation must be checked against trusted storage.

Never use Bình's password, never share Bình's real login access token, and never arbitrarily overwrite the `sub` claim while dropping the original actor. If the system uses token exchange/on-behalf-of flows, ensure claims express **both the actor and the effective subject** in a supported format and bind scopes strictly to the right services.

### Step 3 — Checking Permissions on Every Request

For each request within the session:

- Verify the authenticated login principal is still the actor issued the session.
- Check that the impersonation session is neither expired nor revoked and has not altered actor, target, tenant, or scope.
- Load current membership/status of actor and target per policy freshness requirements.
- Resolve the resource from server-side data; verify actual owner and tenant relationships.
- Evaluate business permissions of the **effective subject** against action/resource/context.
- Evaluate the session scope and specific restrictions; **deny by default** if any required condition is missing.

**Never check permissions only at session creation time.** Bình's permissions, tenant status, resource attributes, or An's permissions may change while the session is still valid.

### Step 4 — Ending and Revoking

Users must have a clear **Exit impersonation** action. The UI should prominently display “Acting on behalf of Bình,” the real actor, and the relevant tenant to prevent accidental actions. The server must support explicit session termination, revocation when the ticket closes, approval is canceled, or actor/target loses access, as well as automatic TTL expiration.

Merely changing a UI badge or clearing JavaScript state **is not enough** to revoke a session that remains valid on the server.

## 5. TypeScript Example: Two-Layer Server-Side Authorization

This is a simplified example for a ticket support product. The policy intentionally **allows reading only normal tickets owned by the target**, with an actor who is a support agent in the right tenant and an approved session. Database access and HTTP session verification functions are shown afterward.

~~~ts
type Actor = { id: string; authenticated: boolean };
type Target = { id: string; status: "active" | "disabled" };

type Membership = {
  userId: string;
  tenantId: string;
  role: "support_agent" | "member" | "admin";
  status: "active" | "suspended";
};

type Ticket = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "sensitive";
};

type ImpersonationSession = {
  id: string;
  actorId: string;
  targetId: string;
  tenantId: string;
  approvedCaseId: string;
  approved: boolean;
  revoked: boolean;
  expiresAtMs: number;
  allowedActions: readonly string[];
};

type Decision =
  | { effect: "Permit"; policy: string }
  | { effect: "Deny"; reason: string };

type ImpersonationRequest = {
  actor: Actor;
  target: Target;
  actorMembership: Membership | null;
  targetMembership: Membership | null;
  session: ImpersonationSession;
  action: string;
  resource: Ticket;
  nowMs: number; // Server-provided timestamp.
};

function authorizeImpersonatedTicketRead(
  input: ImpersonationRequest
): Decision {
  const {
    actor, target, actorMembership, targetMembership,
    session, action, resource, nowMs
  } = input;
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });

  // Layer 1: Can the actor use this impersonation session?
  if (!actor.authenticated || actor.id !== session.actorId) {
    return deny("INVALID_ACTOR");
  }
  if (session.targetId !== target.id ||
      !session.approved || !session.approvedCaseId ||
      session.revoked || nowMs >= session.expiresAtMs) {
    return deny("INVALID_IMPERSONATION_SESSION");
  }
  if (!actorMembership ||
      actorMembership.userId !== actor.id ||
      actorMembership.tenantId !== session.tenantId ||
      actorMembership.status !== "active" ||
      actorMembership.role !== "support_agent") {
    return deny("ACTOR_CANNOT_IMPERSONATE");
  }

  // Layer 2: Does the session permit this exact action/resource/tenant?
  if (action !== "ticket.read" ||
      !session.allowedActions.includes(action)) {
    return deny("ACTION_OUT_OF_SCOPE");
  }
  if (resource.tenantId !== session.tenantId ||
      resource.classification !== "normal") {
    return deny("RESOURCE_OUT_OF_SCOPE");
  }

  // Layer 3: Can the effective subject read this ticket?
  if (target.status !== "active" ||
      !targetMembership ||
      targetMembership.userId !== target.id ||
      targetMembership.tenantId !== resource.tenantId ||
      targetMembership.status !== "active") {
    return deny("TARGET_HAS_NO_ACCESS");
  }
  if (resource.ownerId !== target.id) {
    return deny("TARGET_NOT_OWNER");
  }

  return { effect: "Permit", policy: "support.impersonated-ticket-read.v1" };
}
~~~

This is a **specific policy example**, not a universal rule that every system limits support to viewing only target-owned tickets. If an application supports ticket sharing, replace the owner check with the target's actual ticket-read policy while preserving actor and session boundaries.

### Handler Resolving Server-Side Data

~~~ts
async function getTicketAsUser(request: Request, ticketId: string) {
  // requireActor, db, and response helpers are illustrative code.
  const actor = await requireActor(request);
  const sessionId = await getImpersonationSessionId(request);
  const session = await db.findImpersonationSession(sessionId);
  if (!session) return forbidden();

  // Never allow client to specify or swap actorId/targetId.
  if (session.actorId !== actor.id) return forbidden();

  const [target, actorMembership, targetMembership, resource] =
    await Promise.all([
      db.findUser(session.targetId),
      db.findMembership(actor.id, session.tenantId),
      db.findMembership(session.targetId, session.tenantId),
      db.findTicketById(ticketId)
    ]);

  if (!target || !resource) return notFound();

  const decision = authorizeImpersonatedTicketRead({
    actor: { id: actor.id, authenticated: true },
    target,
    actorMembership,
    targetMembership,
    session,
    action: "ticket.read",
    resource,
    nowMs: Date.now()
  });

  await recordAuthorizationAudit({
    actorId: actor.id,
    effectiveSubjectId: target.id,
    impersonationSessionId: session.id,
    tenantId: session.tenantId,
    action: "ticket.read",
    resourceId: resource.id,
    decision: decision.effect
  });

  if (decision.effect !== "Permit") return forbidden();
  return ok(toSafeTicketView(resource));
}
~~~

In a real product, `db.findImpersonationSession` must validate the credential/session identifier; `requireActor` must use an identity from a trusted authentication mechanism. Key constraints such as approval, step-up, and scope should be **verified at session creation** and re-checked on use if revocable. For write operations, prevent race conditions (*time-of-check/time-of-use*) using transactions, versioning, or conditional updates. Never take `targetId` or `actorRole` from the body as a basis for granting permissions.

The example returns `forbidden()` for readability; implementations may return `404` to avoid disclosing resource existence. Whichever response is chosen, never leak owner names, tenants, or sensitive policy details to the client on denial.

## 6. Additional Controls for Data, Tenants, and Background Services

### 6.1. Blocking Horizontal and Cross-Tenant Access

In a multi-tenant application, an actor supporting `T-A` must not switch `targetId` to a user in `T-B`. Likewise, even while impersonating Bình in `T-A`, a ticket ID belonging to `T-B` must remain inaccessible. Verify:

~~~text
actorMembership.tenantId == session.tenantId
targetMembership.tenantId == session.tenantId
resource.tenantId == session.tenantId
~~~

All three relationships must rely on trusted data. Never treat a tenant in a URL or an organization name in the UI as evidence.

**Broken Object Level Authorization (BOLA/IDOR)** occurs if the server checks permission only when opening the session and then accepts any `ticketId`. Evaluate target permissions **on every individual object**.

### 6.2. Listings, Search, and Data Exports

If an impersonation session allows `ticket.read`, listing APIs must return only tickets that **the target can read and the session allows**. Apply permission filters before pagination, counting, searching, or exporting. For example, a policy permitting only normal tickets owned by the target:

~~~sql
SELECT t.id, t.subject, t.status
FROM tickets AS t
WHERE t.tenant_id = :verified_session_tenant_id
  AND t.owner_id = :verified_target_user_id
  AND t.classification = 'normal'
ORDER BY t.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

This query illustrates only the object filter; before running it, the server must still verify the actor, target, session, and action. Never write `WHERE tenant_id = :client_tenant_id` or fetch all tickets and filter in the browser.

For exports or background jobs, explicitly establish **who the actor is, who the target is, what scope applies, and who may download the output**. A service account with broad database access must never automatically bypass session constraints. If a job runs after the session expires, policy must decide decisively whether it continues or aborts; for sensitive data, re-evaluate permissions at read/export time.

### 6.3. State-Changing or Privilege-Granting Operations

Endpoints such as `user.changePassword`, `role.grant`, `apiKey.create`, `billing.refund`, or `document.share` need separate policies. Never infer write access from read access, nor allow an actor to use an impersonation session to grant themselves permissions. For irreversible actions, require the account owner to perform them directly or enforce an approval workflow with independent tracking.

### 6.4. Caching and Sequential Sessions

A `Permit` result for actor An impersonating Bình must not be reused for another actor, another target, or another tenant. If decisions are cached, cache keys must include all policy-affecting factors (actor, target, action, resource, tenant, session, policy/permission version) with expiration and invalidation mechanisms. Also define clearly when normal login sessions, impersonation sessions, and support staff sessions are terminated.

## 7. Auditing: Recording Who Actually Did What on Whose Behalf

An audit trail is mandatory in real-world designs because impersonation separates the effective user from the executing user.

An appropriate record may contain:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-4dd",
  "actorId": "user-an",
  "effectiveSubjectId": "user-binh",
  "impersonationSessionId": "imp-7f2",
  "tenantId": "T-A",
  "action": "ticket.read",
  "resourceType": "ticket",
  "resourceId": "TK-42",
  "decision": "Permit",
  "policyId": "support.impersonated-ticket-read.v1",
  "supportCaseId": "CASE-19",
  "time": "2026-11-28T10:00:00Z"
}
~~~

Timestamps and IDs are illustrative. Depending on governance requirements, the system may also log how the actor authenticated, who approved the session, start/end times, and revocation reasons. Never log access tokens, cookies, passwords, OTP codes, or sensitive ticket contents.

Audit logs, incident investigations, and customer accountability must distinguish **“Bình viewed the ticket directly”** from **“An viewed the ticket on behalf of Bình.”** If all events simply log `userId=Bình`, the system loses traceability of support staff actions.

Auditing should cover: **allowed and denied** session creation requests, using the session for reads/writes, policy evaluation errors, session termination, and revocation. Logs should have integrity protections, access controls, and retention periods matching organizational requirements.

## 8. Common Security Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Letting clients pass `X-User-Id` and trusting it as the subject | Arbitrary impersonation, reading others' data | Trust only server-verified authentication and session data |
| Checking the support role only when **starting** impersonation | Revoked permissions continue working inside the session | Check session state and required attributes on every request |
| Ignoring the target's permissions on the resource | Actor sees data the target isn't allowed to view | Combine *act as* check, target permissions, and session scope |
| Using actor permissions **or** target permissions | Privilege escalation from taking the union of two sets | Use strict combined policy with precedence rules and default deny |
| Trusting client-sent `tenantId`/`ownerId` | Bypassing tenant and ownership boundaries | Resolve resource, membership, and relationships server-side |
| Allowing every action inside the session | Password changes, key creation, role grants, or data deletion | Explicit action allowlist and restrictions on sensitive operations |
| Dropping the original actor in tokens/logs | Impossible to identify who performed an operation | Record actor and effective subject separately across services |
| Infinite-lifetime or unrevocable sessions | Abuse of access long after support purpose ended | Short TTL, revocation, session limits, and check-on-use |
| Hiding UI buttons without API enforcement | Direct API calls bypass restrictions | Mandatory server-side enforcement on every endpoint |
| Passing impersonated permissions unchecked to jobs/webhooks | Processing continues after session expiration or outside scope | Bind scope and policies to each background task |

**Confused deputy** is also a notable risk: a service with broad technical privileges is tricked into using its authority on behalf of an unauthorized actor. For example, an export service able to read all tenants accepts an arbitrary `targetId` and skips checking the impersonation session. Mitigation means checking permissions at business boundaries, attaching verified actor provenance and scope to commands, and never substituting a service's technical privileges for an authorization decision.

## 9. Scenario Exercise and Testing

Consider a ticket system with three tenants: `T-A`, `T-B`, and `T-C`.

**Data:**

- An is an `active` support agent for `T-A`.
- Bình is an `active` member of `T-A`, owning tickets `TK-1` (normal) and `TK-2` (sensitive).
- Chi is an `active` member of `T-A`, owning `TK-3` (normal).
- Dung is an `active` member of `T-B`, owning `TK-4` (normal).
- An holds impersonation session `IMP-1` for Bình: approved, permitting only `ticket.read` for normal resources in `T-A`, unexpired.

| Test Case | Expected | Conditions to Verify |
| --- | --- | --- |
| An reads `TK-1` via `IMP-1` | **Permit** | Valid actor, target owns resource, matching scope and tenant |
| An reads `TK-2` via `IMP-1` | **Deny** | Sensitive ticket is outside scope |
| An reads `TK-3` via `IMP-1` | **Deny** | Bình does not own the ticket |
| An reads `TK-4` via `IMP-1` | **Deny** | Cross-tenant |
| An updates `TK-1` via `IMP-1` | **Deny** | Scope lacks `ticket.update` |
| An swaps `targetId` in request to Chi | **Deny** | Actor cannot change target bound to session |
| Another user uses `IMP-1` to read `TK-1` | **Deny** | Actor does not match session |
| An reads `TK-1` after `IMP-1` expires | **Deny** | Invalid TTL |
| An reads `TK-1` after support membership is suspended | **Deny** | Actor permission no longer valid |
| An reads `TK-1` after Bình is disabled | **Deny** | Target no longer valid |
| An reads `TK-1` after `IMP-1` is revoked | **Deny** | Session no longer valid |

**Practice Questions:**

1. If the detail read API blocks `TK-3` but the list API still returns `TK-3`, which layer is missing controls?
2. If audit logs contain only `userId=Bình`, can the security team identify who actually read `TK-1`? What must be added?
3. If an internal service accepts `X-Effective-User: Bình` from a client and uses its own database privileges to query, where is the vulnerability?
4. If An should be allowed to view a ticket of Chi's that Chi legitimately shared with Bình, how should the design change?
5. If Bình's permissions are revoked while an export job is running, what decision should the system make and when should it check?

**Suggested Answers:**

1. The enforcement point for **list/search** has not applied the same resource conditions; filter by permitted scope before pagination, counting, and returning results.
2. No. Logs must explicitly record **actorId=An**, **effectiveSubjectId=Bình**, session ID, and action/resource/decision details.
3. The client was allowed to control the effective identity without trusted credentials and policy; this can lead to unauthorized impersonation and confused deputy attacks.
4. Define the target's read permission based on **owner or actual sharing relationship** within the tenant; a valid impersonation session and scope for that ticket are still required.
5. A clear mid-flight revocation policy is required: typically stop reading/exporting data beyond current permissions; check at data retrieval and before releasing results, using appropriate synchronization for long-running tasks.

In automated testing, beyond asserting `Permit/Deny`, verify **actual side effects**: denied requests must not read or mutate out-of-scope data; exports must exclude forbidden tickets; audit logs must include both **actor and effective subject**; expired sessions cannot be reused. Include direct API calls bypassing the UI.

## 10. Key Takeaways

**An impersonated subject is a represented identity, not proof that the person acted directly.** A safe impersonation request must keep the **real actor** and **effective subject** separate while answering three questions: **whom the actor is allowed to represent**, **what the target is allowed to do with the resource**, and **what scope the impersonation session permits**. Server-side authorization, tenant and object-level checks, expiration/revocation, auditing, and testing must apply across every access path. Only an **explicit final Permit** allows execution; missing data or failed checks must **deny by default**.
