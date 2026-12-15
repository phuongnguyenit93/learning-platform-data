# Least privilege for users: granting the right permissions, scope, and timing

**Least privilege** for users is the principle that each account is granted only **the permissions genuinely needed to perform an assigned task**, within **the appropriate resource scope** and for **the required time period**. Excess permissions amplify damage when an account is compromised, when an employee makes a mistake, or when an API has an access control vulnerability.

For example: Lan is responsible for editing documents in project A within tenant `T1`. Lan needs to read and edit drafts belonging to the project, but does not need to read private legal contracts, export all customer data, manage tenant members, or modify documents in `T2`. Granting Lan `super_admin` simply "for convenience" creates vast unnecessary privilege.

The lesson **Least privilege for users** belongs to the **Least privilege** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. We apply the **subject – action – resource – context** model to design RBAC, ABAC, object-level, and tenant-scoped permissions, while enforcing checks on the server, governing permission changes, logging audits, and testing for access flaws.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain least privilege at the **user** level, distinguishing **identity authentication**, **granted permissions**, and **authorization decisions**.
2. Define minimum permissions by **action, resource, tenant, time, and contextual conditions**.
3. Design narrow RBAC roles combined with ABAC, object-level permissions, and temporary grants when needed.
4. Describe the lifecycle of granting, approving, reviewing, changing roles, revoking, and handling emergency access.
5. Implement and test server-side authorization decisions to prevent privilege escalation, IDOR/BOLA, and cross-tenant access.

## 2. What does least privilege actually restrict?

An access request can be expressed as:

```text
authorize(subject, action, resource, context, policy) -> ALLOW | DENY
```

Least privilege shapes **how permissions are defined and granted** to a subject, as well as **how policies constrain those permissions at use time**:

| Constraint dimension | Design question | Example for Lan |
| --- | --- | --- |
| **Subject** | Which account needs access? Is the account still active? | Only Lan's authenticated employee account |
| **Action** | Which exact operations does Lan need? | `document:read`, `document:update`; `document:export` not yet needed |
| **Resource** | Which objects may be acted upon? | Drafts in project A assigned to Lan |
| **Tenant/org scope** | Where is the permission valid? | Tenant `T1`, never extending to `T2` |
| **Time** | When does the permission start and end? | Extra export permission valid only during an approved shift |
| **Context/environment** | Which conditions must hold at use time? | Active account, unlocked document, recent MFA verified for sensitive actions |

Therefore, **"fewer permissions" does not simply mean having fewer roles**. A single role like `employee` that permits reading all customers is overly broad. A system with multiple roles that tightly controls actions and resources can be much safer than one sweeping administrative role.

### 2.1. Authentication does not mean authorization

Authentication proves the user's identity; permissions express granted capabilities; authorization evaluates **the current request**. Even with a valid login session and the `document:update` permission, Lan can still be denied when editing someone else's document or a document in another tenant.

```text
Lan logs in successfully     → Authentication: PASS
Lan has document:update T1   → Role permission: YES
Lan edits Binh's DOC-42      → Authorization: DENY (out of scope)
```

**Deny-by-default principle:** if a user has not been granted a specific permission, the permission has expired, required data is missing, or no valid allow policy matches, the server must not execute the protected action.

### 2.2. Least privilege and job needs

The starting point is **the job to be done**, not a catalog of all operations the system supports. For a "draft editing" task, break down: what must be read, what must be edited, whether public sharing/permanent deletion/exporting is needed, which people or tenants the outcome affects, and how long the permission is needed. A permission is added only when there is a valid need and the subject is authorized for that task.

## 3. Example: building user least privilege in a document app

Suppose the application stores documents across multiple tenants, and each document has `tenantId`, `ownerId`, `visibility`, `status`, and `classification`. We choose **tenant-scoped** roles with small baseline permissions:

| Role in tenant | Baseline permissions | Permissions NOT implicitly included |
| --- | --- | --- |
| `viewer` | `document:read` | Edit, export, share, manage members |
| `contributor` | `document:read`, `document:update` | Bulk export, permanent delete, assign roles to others |
| `tenant_admin` | `member:manage` within tenant | Read all private documents, export customer data |

In this example, `tenant_admin` manages memberships but **does not automatically gain read access to data content**. This is an illustrative policy choice: another application might require specific support capabilities for admins, which must be granted explicitly and under strict controls.

### 3.1. Per-object authorization

A role only determines **the types of actions eligible for consideration**. Object rules narrow further:

- Someone with `document:read` only reads documents shared within the tenant or documents they have explicit access to.
- Someone with `document:update` only edits **drafts they own** that are not locked.
- `document:export` is a separate sensitive permission, not bundled with `document:read` or `document:update`.
- Users must not set `ownerId` or `tenantId` in a request and have the server use those values as grounds for approval.

| Request | Baseline permission | Object/tenant condition | Result |
| --- | --- | --- | --- |
| Lan is contributor in `T1`, edits own draft in `T1` | Has `document:update` | Met | **ALLOW** |
| Lan edits Binh's private draft in `T1` | Has `document:update` | Not owner | **DENY** |
| Lan edits own draft in `T2`, where Lan is only viewer | Lacks edit permission in `T2` | Out of grant scope | **DENY** |
| Lan exports `T1` document set to send externally | Lacks `document:export` | No need to evaluate sensitive conditions | **DENY** |
| Binh is tenant admin of `T1`, reads Lan's private contract | Lacks data-read permission under example role | Admin has no default content access | **DENY** |

Never assume "if you are the owner, you can do everything." Owners can still lack `export`, `share`, or `delete` permissions or fail business-state conditions.

### 3.2. RBAC and ABAC complement each other

**RBAC** is convenient for granting functional permissions; **ABAC** narrows access by resource and context:

```text
ALLOW document:update WHEN
    subject.authenticated = true
    AND subject.active = true
    AND subject.membership(resource.tenantId).active = true
    AND subject.hasPermission(document:update, resource.tenantId)
    AND resource.ownerId = subject.id
    AND resource.status = draft
    AND resource.locked = false

OTHERWISE DENY
```

In this policy, `document:update` is a necessary condition, **not sufficient on its own**. Requiring owner, tenant, and status to align keeps the permission bounded to **the exact task scope**.

## 4. Temporary permissions: grant only when needed and auto-expire

Rare tasks, such as exporting a report containing sensitive data, should not require a user to hold standing permissions year-round. Use **temporary scoped grants** (*time-bound grants*, often a form of just-in-time access):

1. The user submits a request stating the **purpose**, resource, and time window needed.
2. An authorized approver signs off per policy, potentially requiring MFA or re-authentication.
3. The system creates a grant for a **specific action or resource set**, bound to a tenant and expiration timestamp.
4. The server still checks membership, object-level access, and context conditions on **every invocation**.
5. Once expired or revoked, the grant loses effect and usage is logged appropriately.

Illustrative grant example:

```json
{
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "action": "document:export",
  "resourceId": "DOC-42",
  "notBefore": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-11-28T03:30:00Z",
  "approvedBy": "usr_manager",
  "ticketId": "REQ-1702"
}
```

This is a **record from a trusted authorization store**, not JSON sent by the client to grant itself permissions. Having a `document:export` grant also does not allow exporting a `restricted` document if data-protection policy forbids it, nor can a `T1` grant be used on `T2` documents.

**Crucial distinction:** fresh MFA only increases assurance that the right person is acting; MFA **does not create** the `document:export` permission. Grants and MFA conditions must be evaluated independently.

### 4.1. Emergency access (*break-glass*)

Production incidents may occasionally require emergency privileges outside normal roles. When required by the business, provide a **separate** mechanism: strong authentication, justification/ticket number, minimal possible scope, short lifetime, monitoring, and mandatory post-incident review. Never turn daily user accounts into permanent super admins or allow bypassing policy via a client-supplied header like `emergency=true`.

## 5. User permission management lifecycle

Least privilege is not solely an initial role-design problem. Users switch projects, get promoted, leave the company, or exit a tenant; if old permissions are not revoked, privileges **accumulate over time** (*privilege creep*).

| Stage | Required action | Risk if skipped |
| --- | --- | --- |
| **Joiner** | Create account; grant baseline permissions by function and verified tenant | Broad unnecessary permissions from day one |
| **Access request** | Specify action, scope, justification, expiration; authorized approver reviews | Habit-based granting or ownerless permissions |
| **Mover** | Grant permissions for new task, **revoke permissions from old task** | Stale permissions linger after team transfers |
| **Periodic review** | Business owner confirms list of users, permissions, tenants, and resources | Nobody catches redundant roles/grants |
| **Leaver** | Deactivate account, memberships, sessions, and temporary grants per policy | Departed users retain data access |

Example: Yesterday Lan worked on project A; today she transfers to project B. If you only **add** permissions for B without revoking A, after several transfers Lan will hold very broad access. Good design treats **revocation** as a mandatory part of role/job transitions.

### 5.1. Separating requester, approver, and executor

For sensitive permissions, apply **separation of duties (SoD)**: users must not self-approve special privilege grants. Someone managing members should not necessarily be allowed to grant `tenant_admin` or `billing:approve` to themselves; permission changes must rely on trusted delegation and approval rules.

For example, in a financial system, the creator of an invoice might be barred from approving that same invoice, even if they hold the `approver` role in the tenant. SoD is a **per-action and per-object relationship rule**, complementing minimum permission sets.

### 5.2. Revocation must affect active sessions

A user may hold a **valid token** even after their role or membership has been revoked. Therefore, never treat claims inside a long-lived token as permanent truth. Depending on architecture, combine:

- Current membership/grant lookups on the server, with explicit TTL/cache and invalidation controls.
- Appropriate access token lifetimes; session invalidation or token revocation mechanisms when needed.
- Permission re-evaluation for sensitive operations and when re-downloading previously generated derived artifacts.
- Concurrency controls: permissions revoked or objects changing state between check and update.

No single TTL fits every system; acceptable revocation latency must be determined by the sensitivity of the data and operations.

## 6. Server-side enforcement architecture

UI visibility can improve user experience, yet **hiding buttons in the UI is not a security control**. Every read, edit, export, share, and bulk API must enforce permission checks on the server.

```mermaid
flowchart TD
    A[User sends request] --> B[Authentication middleware]
    B --> C{Valid principal?}
    C -->|No| D[401 / reject]
    C -->|Yes| E[PEP: identify requested action and tenant]
    E --> F[PIP: fetch trusted membership, grant, and resource]
    F --> G[PDP: evaluate least-privilege policy]
    G --> H{ALLOW?}
    H -->|No / error| I[Do not execute and write audit log]
    H -->|Yes| J[Server executes within permitted scope]
    J --> K[Audit / concurrency checks]
```

**PEP** (Policy Enforcement Point) intercepts and enforces decisions. **PDP** (Policy Decision Point) evaluates policies. **PIP** (Policy Information Point) supplies trusted attributes; **PAP** (Policy Administration Point) manages and publishes policies. These components can live within the same API or as separate services, provided responsibilities remain clear.

For multi-tenant applications, querying by `documentId` alone and checking `role=editor` is insufficient. Scope data to the tenant from trusted membership and still evaluate object-level authorization before returning content. A `tenantId` in the URL only indicates **which tenant the user wants to access**, not that the user belongs to it.

## 7. TypeScript example: user least-privilege decision

The example below builds a document policy showing how a small baseline role combines with an export grant bound to the **exact document, exact tenant, and active validity window**. `subject`, memberships, grants, and `resource` are assumed to come from trusted server sources. The code focuses on **decision logic**, omitting token verification and permission storage.

```ts
type Role = "viewer" | "contributor" | "tenant_admin";
type Action = "document:read" | "document:update" | "document:export";

type Membership = Readonly<{
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type TemporaryGrant = Readonly<{
  action: "document:export";
  tenantId: string;
  resourceId: string;
  notBeforeMs: number;
  expiresAtMs: number;
  approvedBy: string;
}>;

type User = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly Membership[];
  temporaryGrants: readonly TemporaryGrant[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
}>;

type Context = Readonly<{
  nowMs: number; // From server clock
  lastMfaAtMs: number | null; // From verified session/IdP
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

const roleActions: Record<Role, readonly Action[]> = {
  viewer: ["document:read"],
  contributor: ["document:read", "document:update"],
  tenant_admin: [], // Membership administration uses a separate policy.
};

function authorizeDocumentForUser(
  subject: User | null,
  action: Action,
  resource: Document,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!subject || !subject.active) return deny("INVALID_USER");

  const membership = subject.memberships.find(
    m => m.active && m.tenantId === resource.tenantId,
  );
  if (!membership) return deny("NO_TENANT_MEMBERSHIP");
  if (resource.status === "archived") return deny("ARCHIVED_RESOURCE");

  const canReadByRole = roleActions[membership.role]?.includes("document:read") ?? false;
  const readableObject = resource.visibility === "tenant" ||
    resource.ownerId === subject.id;
  if (!canReadByRole || !readableObject) return deny("NO_OBJECT_READ_ACCESS");

  if (action === "document:read") return { effect: "ALLOW" };

  if (action === "document:update") {
    if (!roleActions[membership.role]?.includes("document:update")) {
      return deny("UPDATE_NOT_GRANTED");
    }
    if (resource.ownerId !== subject.id) return deny("NOT_OWNER");
    if (resource.status !== "draft" || resource.locked) {
      return deny("NOT_EDITABLE");
    }
    return { effect: "ALLOW" };
  }

  if (action === "document:export") {
    // Export is not part of viewer/contributor baseline permissions.
    if (resource.classification !== "standard") {
      return deny("RESTRICTED_EXPORT");
    }

    const now = context.nowMs;
    if (!Number.isFinite(now)) return deny("INVALID_CLOCK");

    const hasScopedGrant = subject.temporaryGrants.some(grant =>
      grant.action === "document:export" &&
      grant.tenantId === resource.tenantId &&
      grant.resourceId === resource.id &&
      grant.approvedBy.length > 0 &&
      Number.isFinite(grant.notBeforeMs) &&
      Number.isFinite(grant.expiresAtMs) &&
      now >= grant.notBeforeMs && now < grant.expiresAtMs
    );
    if (!hasScopedGrant) return deny("NO_ACTIVE_EXPORT_GRANT");

    // Example requires MFA completed within the last 10 minutes.
    const mfaAge = context.lastMfaAtMs === null
      ? NaN
      : now - context.lastMfaAtMs;
    if (!Number.isFinite(mfaAge) || mfaAge < 0 || mfaAge > 10 * 60_000) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION"); // Also validated at runtime boundaries.
}
```

Here, `tenant_admin` can manage memberships via a **separate policy**, yet holds no document read/export rights from this role table. A user with a temporary export grant must still hold **current read access to the document**, the matching tenant, a non-restricted document, and fresh MFA. This demonstrates combining least-privilege baseline permissions with time-bound elevated grants.

Example:

```ts
const now = Date.parse("2026-11-28T03:15:00Z");
const lan: User = {
  id: "lan",
  active: true,
  memberships: [{ tenantId: "T1", role: "contributor", active: true }],
  temporaryGrants: [{
    action: "document:export",
    tenantId: "T1", resourceId: "DOC-42",
    notBeforeMs: Date.parse("2026-11-28T03:00:00Z"),
    expiresAtMs: Date.parse("2026-11-28T03:30:00Z"),
    approvedBy: "manager_1",
  }],
};

const doc: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false,
};

authorizeDocumentForUser(lan, "document:update", doc, {
  nowMs: now, lastMfaAtMs: null,
});
// ALLOW: baseline edit right, owner, matching tenant, unlocked draft.

authorizeDocumentForUser(lan, "document:export", doc, {
  nowMs: now, lastMfaAtMs: now - 3 * 60_000,
});
// ALLOW: exact valid grant, not expired, MFA 3 minutes ago.

authorizeDocumentForUser(lan, "document:export", { ...doc, id: "DOC-99" }, {
  nowMs: now, lastMfaAtMs: now - 3 * 60_000,
});
// DENY: grant is only for DOC-42.
```

**Limitations of the example:** Having `approvedBy` alone does not prove a valid approver; grant issuance must verify the approver, prevent self-approval, and log the event. The server must validate data at runtime because TypeScript types do not verify JSON from a DB, cache, or network. Moreover, in systems allowing multiple memberships per user in a single tenant, policy must clearly specify how roles combine; never arbitrarily grab the first role and infer permissions.

### 7.1. Integrating the decision into an endpoint

A document-read endpoint can operate as follows (pseudocode using application repository/middleware interfaces):

```ts
app.get("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    const subject = await membershipService.loadVerifiedUser(req.auth.userId);
    const tenantId = req.params.tenantId; // Requested target, not proof of permission.
    const resource = await documents.findWithinTenant(tenantId, req.params.id);
    if (!resource) return res.sendStatus(404);

    const decision = authorizeDocumentForUser(
      subject,
      "document:read", // Action set by endpoint, never from body.
      resource,
      { nowMs: Date.now(), lastMfaAtMs: req.auth.verifiedMfaAtMs },
    );
    await auditDecision(req.auth.userId, resource.id, decision);
    if (decision.effect !== "ALLOW") return res.sendStatus(403);

    return res.json(toAuthorizedDocumentView(resource));
  });
```

In production, queries should be scoped after checking valid tenant membership where appropriate for the architecture; for sensitive resources, the API can also return `404` when unauthorized to minimize leaking document existence. `toAuthorizedDocumentView` returns only the fields the user is allowed to view. Do not enforce only on single-item endpoints: lists, searches, exports, download URLs, and background jobs must uphold the exact same boundaries.

When updating data, permission checks and DB writes must handle **time-of-check to time-of-use (TOCTOU)**: if a document is locked or permissions are revoked between the two steps, use appropriate transactions, conditional updates, or version checks.

## 8. Mistakes that leave users with more permissions than needed

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Making everyone `admin` by default for easy support | Over-broad access from day one | Minimal baseline roles; individual approval for elevated permissions |
| Using `*:*` or wildcards that expand to all new actions | New actions are granted unintentionally | Explicit action allowlists, reviewed when adding features |
| Roles not bound to a tenant | Users in `T1` access `T2` | Require tenant scope on memberships and grants |
| `read` permission grants access to any ID | IDOR/BOLA | Check ownership, sharing relationships, and object-level authorization |
| Bundling `view`, `export`, `share`, `delete` into one group | Read-only users can exfiltrate or delete data | Split actions by task and risk level |
| Keeping old permissions after changing teams | Privilege creep | Revoke old permissions on job changes, run periodic reviews |
| Trusting JWT roles until long expiration despite revocation | Old permissions continue working | Token/session lifecycle, current lookups, cache invalidation |
| Letting users self-approve/grant sensitive rights | Self-elevation | SoD, independent approval, and actor checks on grant operations |
| Hiding UI buttons without API checks | Direct calls still modify data | Server-side PEP authorization on all sensitive paths |
| Bypassing policies completely in emergencies | Uncontrolled, hard to trace | Bounded break-glass with expiration and audit |

A sound granting policy evaluates both **permissions granted at account creation** and **paths to accumulate or self-escalate permissions later**. For example, a user holding `member:manage` must not be allowed to set `role=tenant_admin` on themselves if policy prohibits it.

## 9. Auditing, reviewing, and measuring least-privilege effectiveness

To operate least privilege, administrators need to know **who holds what permission, where, approved by whom, and whether it is still needed**. An access decision audit event can contain:

```json
{
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "action": "document:export",
  "resourceId": "DOC-42",
  "decision": "DENY",
  "reason": "NO_ACTIVE_EXPORT_GRANT",
  "policyVersion": "documents-least-privilege-v2",
  "requestId": "req_721"
}
```

Beyond access audits, **granting, modifying, extending, approving, and revoking** permissions also need an audit trail: requester, approver, purpose, object/tenant, validity window, and timestamp. Never log tokens, passwords, session cookies, secrets, or unnecessary personal data.

Operational metrics to track include:

- Number of accounts with high-privilege roles and the proportion with clear business justification.
- Number of expired temporary grants still accepted by the system (target: **0**).
- Time elapsed from leaving a tenant or changing roles until old permissions cease to work.
- Rate of long-unused permissions reviewed and revoked **after verifying they are no longer needed**.
- Count of policy denials for cross-tenant access, unauthorized object read/edit, or self-elevation attempts.

Metrics are signals to inspect and improve, **not absolute proof** that every permission is right-sized. An infrequently used permission may still be necessary for emergency duties; revocation decisions require a business owner and a suitable re-grant path.

## 10. Testing least privilege for users

Test both the policy function and real endpoints. Hold the user and resource fixed while varying **action, resource, tenant, time, session, and grant**:

| Test case | Condition | Expected outcome |
| --- | --- | --- |
| Exact least privilege | Contributor edits own draft in current tenant | **ALLOW** |
| Viewer attempts edit | Viewer edits their own draft | **DENY** |
| Edit someone else's doc | Contributor has `update` but different owner | **DENY** |
| Locked/published doc | Contributor is owner but doc is no longer an editable draft | **DENY** |
| Switch tenant | Contributor in `T1`, viewer in `T2`, tries to edit `T2` doc | **DENY** |
| Not in tenant | User accesses record in `T3` | **DENY**, no data leaked |
| Export without grant | Has read access but no export grant | **DENY** |
| Grant matches resource | Valid export grant for `DOC-42` and fresh MFA | **ALLOW** if source conditions pass |
| Grant wrong resource | Uses `DOC-42` grant to export `DOC-99` | **DENY** |
| Grant wrong tenant | Uses `T1` grant on `T2` resource | **DENY** |
| Grant not yet active | Current time before `notBefore` | **DENY** |
| Grant at exact expiry | `nowMs === expiresAtMs` | **DENY** |
| Stale MFA | Valid grant but MFA older than 10 minutes or missing | **DENY** |
| Restricted document | Valid grant but `restricted` classification | **DENY** |
| Revoked membership | Valid session but membership deactivated | **DENY** |
| Self-granting | User attempts role elevation or self-approves grant against policy | **DENY** |
| Client-forged fields | Body includes `role=tenant_admin`, `ownerId=lan`, `mfaFresh=true` | Does not alter verified permission data |
| List and bulk APIs | List includes out-of-scope resources | Unauthorized items omitted; forbidden records unmodified |
| Stale token/cached rights | Revoked permission while request carries old token | Stale permission does not outlive committed revocation window |

**Unit tests** verify authorization function logic with fixed inputs. **Integration tests** must run through authentication middleware, membership stores, repositories, APIs, exports, and caches, because a correct policy function can still be bypassed on another endpoint. When adding new actions, roles, or resources, verify that **no unexpected default permissions appear**.

### Scenario exercise

Lan works in tenant `T1` with role `contributor`. At 10:00, Lan has permission to edit draft `A` that she owns. At 10:10, Lan is approved for a `document:export` grant on `A` valid until 10:30, conditioned on fresh MFA and non-restricted status. At 10:20, Lan tries using that grant to export a colleague's document `B`. At 10:31, Lan tries exporting `A` again right after completing MFA. The next day, Lan leaves the project and her `T1` membership is revoked.

**Question:** What is allowed, and what must be denied?

**Answer:** Editing `A` at 10:00 is allowed if the draft is unlocked and other conditions pass. Exporting `A` between 10:10 and before 10:30 is allowed **only if** Lan holds source read access, the scoped grant, and valid MFA. Exporting `B` at 10:20 is denied because the grant is solely for `A`, and Lan may also lack object-level read access. Exporting `A` at 10:31 is denied because the grant expired, even with fresh MFA. After `T1` membership is revoked, requests requiring permissions in that tenant must be denied even if the login session has not expired.

## 11. Key takeaways

- **Least privilege for users** means granting minimal permissions **by task, action, resource, tenant, and duration**, while checking context conditions at use time.
- **Successful login does not imply authorization**: baseline RBAC permissions must be constrained by ABAC, object-level permissions, and tenant boundaries.
- **Separate sensitive operations** such as export, share, delete, and permission administration from routine read/edit access; special permissions should be narrowly scoped, approved, and time-bound.
- **Manage the permission lifecycle** across onboarding, approvals, role transfers, reviews, revocation, and emergency access; prevent privilege creep after job changes.
- **The server must enforce authorization on all access paths** following deny by default; never trust client-asserted roles, owners, tenants, grants, or MFA states.
- **Testing deny cases** is just as important as testing allow cases: wrong IDs, wrong tenants, expired grants, revoked permissions, bulk operations, and self-elevation.
